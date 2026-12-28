#!/usr/bin/env python3
"""«Tomado por» (C1 de plans/plan-tomado-por, 2.88.0): marca que sesion viva trabaja cada pendiente
y avisa a las dos cuando otra ventana viva del mismo proyecto llega al mismo id.

Por que (medido el 2026-12-05 en 395 sesiones de esta maquina): 3 choques reales entre sesiones
vivas sobre el mismo pendiente. En uno (otro proyecto) la sesion B borro el pool de prueba de
la sesion A sin saber que A lo tenia; la que borro fue la que tomo el pendiente PRIMERO, asi que
avisar solo al que llega no basta (decision d24 del usuario). Este modulo avisa a las dos:
- al que llega: «p-… lo trabaja tambien la ventana <nombre> desde las <hora>»;
- al que ya estaba, una vez por par (id, otra sesion): «te lo tomaron».
Solo avisa, nunca bloquea.

La marca: `~/.claude/projects/<proyecto codificado>/.tomados.json`, fuera de memory/ (local a la
maquina, como el indice de recall), con la forma
`{id: [{sesion, nombre, desde, ultimo, transcript, avisados: [sesion, …]}]}`. La escriben dos
sesiones a la vez, asi que va con un candado (`.tomados.json.lock`, creado con O_EXCL; sin candado
en 2 s no se hace nada) y con escritura atomica (temporal + os.replace).

Que marca (lo mismo que cuenta `paso_ajeno.trabajo_propio`: nada desde el turno de `/checkpoint-3t`,
tecleado o lanzado con Skill, hasta el siguiente prompt):
- UserPromptSubmit: los ids del prompt. En un snippet `Retomamos:`, solo los de la tarea recibida
  (`pendientes_afines.recibido(...)["recibidos"]`): los extras y `quedan N` son sugerencias. Si su
  `Tarea principal:` esta aparcada o esperando (sin fecha, o con una futura) o la lleva otra, solo
  los del `Proximo paso`. Un
  mensaje inyectado (otra sesion, task-notification) no marca.
- PostToolUse Bash: el id de un `pendiente.update`/`resolve` que salio bien (`paso_ajeno._trabajo_de`)
  y el que un `pendiente.add` imprime solo en su linea. Leer, grep, relate, block, window, retomar,
  marcar-retomar o un commit no marcan.
- PostToolUse Edit/Write/MultiEdit/NotebookEdit: el id en la RUTA, fuera de memory/ y fuera de un
  temporal (regla B de 2.77.0, `paso_ajeno._es_temporal`).
- Un `session.add` que salio bien (el cierre) quita las marcas de la sesion, y ninguna herramienta
  la vuelve a marcar hasta su siguiente prompt (`.tomados.cerradas.json`, {sesion: hora}, 48 h).

Viva: si `~/.claude/sessions/*.json` (archivo interno de Claude Code, no documentado) tiene una
entrada con su `sessionId`, la sesion vive si ese `pid` vive. Si no la tiene (o en Windows, donde
`os.kill(pid, 0)` no sirve para mirar), vive si su transcript o su marca se movieron en las
ultimas 2 h. Una marca de una sesion muerta se ignora y se borra.

No avisa (F4, 2.140.0): de la autora de la ficha que el snippet recibido manda leer (es un relevo: su
marca sobre lo recibido se quita, y vuelve si lo trabaja otra vez), ni de la sesion original de un fork que
ya no esta abierta. Un aviso que saldria dentro de un subagente espera al siguiente evento de la sesion.

Limites: no ve otra maquina (el VPS); no ve una sesion que trabaja sin nombrar el id; un pid
reutilizado por otro proceso hace pasar por viva a una sesion muerta; una sesion cerrada sin
`/checkpoint-3t` cuyo archivo de pid ya no existe cuenta como viva hasta 2 h tras su ultimo
movimiento. Falla abierto: cualquier error deja el hook sin salida y con exit 0.
"""
# sella-huellas: no (escribe solo su propio archivo de marcas, fuera de memory/)
import json
import os
import re
import sys
import time

for _flujo in (sys.stdout, sys.stderr):
    if hasattr(_flujo, "reconfigure"):
        _flujo.reconfigure(encoding="utf-8")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paso_ajeno as pa  # noqa: E402

ID_PEND = re.compile(r"\bp-[0-9a-f]{10}(?![0-9a-f])")
SESSION_ADD = re.compile(r"--type[\s=]+[\"']?session\.add\b")
VIDA_ACTIVIDAD = 2 * 3600
ESPERA_CANDADO = 2.0
CANDADO_VIEJO = 10.0
EDICION = ("Edit", "Write", "MultiEdit", "NotebookEdit")


# --- Que marca un evento ------------------------------------------------------------------------

# Mensajes que no teclea el usuario: los de `paso_ajeno.INYECTADO` y el envoltorio de un mensaje de
# otra sesion o de un subagente (en el transcript van con isMeta y `trabajo_propio` tampoco los
# cuenta). El envoltorio se busca en CUALQUIER parte del prompt, no solo al principio: llega dentro de
# un <system-reminder> (revisor externo de 2.88.0, sobre un transcript real de lookout). Si no, un id
# que el supervisor nombra en un mensaje marcaria a esta sesion y avisaria en falso a la otra ventana.
INYECTADO_PROMPT = re.compile(r"^\s*(?:<<autonomous-loop|<system-reminder>)"
                              r"|<cross-session-message\b|<agent-message\b|<teammate-message\b"
                              r"|<task-notification>")


# La `Tarea principal:` que el propio snippet da por parada: hoy se trabaja el `Proximo paso`. F4 del plan
# (2026-12-27): marcarla igual hacia que cada ventana diera por hecho que la otra la llevaba.
# Con una fecha que ya llego (`esperando …, revisar <ayer>`) no esta parada: toca hoy, y se marca.
EN_ESPERA = re.compile(r"\b(?:aparcad[oa]|esperando|l[ao] lleva)\b", re.I)
FECHA = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")


def _parada(tarea, hoy=None):
    fechas = FECHA.findall(tarea)
    return bool(EN_ESPERA.search(tarea)) and not (
        fechas and max(fechas) <= (hoy or time.strftime("%Y-%m-%d")))


def _ids_prompt(prompt, fecha=None):
    if not prompt or _inyectado(prompt):
        return set()
    if "Retomamos:" in prompt:
        try:
            import pendientes_afines as af
            hoy = {i for i in af.recibido(prompt)["hoy"] if ID_PEND.fullmatch(i)}
            if hoy and _parada(af.campo(prompt, "tarea principal:") or "", fecha):
                return hoy
            return {i for i in af.recibido(prompt)["recibidos"] if ID_PEND.fullmatch(i)}
        except Exception:
            return set()
    return set(ID_PEND.findall(prompt))


def _inyectado(prompt):
    return bool(pa.INYECTADO.match(prompt) or INYECTADO_PROMPT.search(prompt))


def _autor_ficha(prompt, memorias):
    """La sesion que escribio la ficha que un snippet `Retomamos:` manda leer (su `session_id`), o "".
    Quien recibe ese snippet la releva: la marca de la autora sobre lo recibido ya no vale. Repetido
    sobre los 122 avisos de F4 (2026-12-27): 10 cumplen esto, los 10 falsos."""
    if "Retomamos:" not in prompt or _inyectado(prompt):
        return ""
    try:
        import pendientes_afines as af
        slug = os.path.basename(af.recibido(prompt)["retoma"] or "")
        for m in memorias if slug else ():
            ruta = os.path.join(m, "sessions", slug + ".md")
            if os.path.isfile(ruta):
                with open(ruta, encoding="utf-8") as f:
                    return str(af.frontmatter(f.read()).get("session_id") or "").strip()
    except Exception:
        pass
    return ""


def _padre_fork(transcript, sesiones):
    """La sesion de la que esta es un fork (`forkedFrom` en sus primeros registros), o "". Solo si la
    original no sigue abierta por su cuenta: entonces si es otra ventana."""
    try:
        with open(transcript, encoding="utf-8", errors="replace") as f:
            for _, linea in zip(range(50), f):
                if '"forkedFrom"' in linea:
                    padre = str((json.loads(linea).get("forkedFrom") or {}).get("sessionId") or "")
                    return "" if padre in sesiones and _pid_vivo(sesiones[padre][0]) else padre
    except Exception:
        pass
    return ""


# El turno de cierre: `/checkpoint-3t` tecleado (el prompt, o su etiqueta <command-name>) o lanzado
# con la herramienta Skill. `trabajo_propio` no cuenta lo que se hace en ese turno (Step 3a corrige
# textos y cierra pendientes ajenos: es ordenar, no trabajar), asi que la marca tampoco.
PROMPT_CIERRE = re.compile(r"^\s*/(?:[\w.-]+:)?checkpoint-3t\b")


def _es_cierre(datos):
    ev = datos.get("hook_event_name")
    if ev == "UserPromptSubmit":
        p = str(datos.get("prompt") or "")
        return bool(PROMPT_CIERRE.match(p) or pa.TAG_CHECKPOINT.search(p))
    if ev == "PostToolUse" and datos.get("tool_name") == "Skill":
        inp = datos.get("tool_input") or {}
        return isinstance(inp, dict) and str(inp.get("skill", "")).split(":")[-1] == "checkpoint-3t"
    return False


def _salida(resp):
    if isinstance(resp, str):
        return resp
    if isinstance(resp, dict):
        return "\n".join(str(resp.get(k) or "") for k in ("stdout", "stderr", "output", "error"))
    if isinstance(resp, list):
        return "\n".join(x.get("text", "") for x in resp if isinstance(x, dict))
    return ""


def eventos(datos):
    """(ids que la sesion trabajo en este evento, quitar sus marcas: bool)."""
    ev = datos.get("hook_event_name")
    if ev == "UserPromptSubmit":
        return _ids_prompt(str(datos.get("prompt") or "")), False
    if ev != "PostToolUse":
        return set(), False
    nombre = datos.get("tool_name")
    inp = datos.get("tool_input") or {}
    if not isinstance(inp, dict):
        return set(), False
    if nombre == "Bash":
        cmd = str(inp.get("command") or "")
        salida = _salida(datos.get("tool_response"))
        es_error = isinstance(datos.get("tool_response"), dict) and bool(
            datos["tool_response"].get("is_error") or datos["tool_response"].get("interrupted"))
        ids = set()
        if pa.TRABAJO.search(cmd):
            hecho, _ = pa._trabajo_de(cmd, salida, es_error)
            ids |= hecho
        if pa.ALTA.search(cmd) and not es_error:
            ids |= {ln.strip() for ln in salida.splitlines() if pa.ID_SOLO.fullmatch(ln.strip())}
        quitar = bool(SESSION_ADD.search(cmd)) and not es_error and not pa.FALLO_EMIT.search(salida)
        return ids, quitar
    if nombre in EDICION:
        ruta = str(inp.get("file_path") or inp.get("notebook_path") or "")
        # Una ruta relativa (`memory/…`) tambien es memoria: `_es_memoria` solo mira `/memory/`.
        if pa._es_memoria(ruta) or ruta.replace("\\", "/").lstrip("./").startswith("memory/") \
                or pa._es_temporal(ruta):
            return set(), False
        return set(ID_PEND.findall(ruta)), False
    return set(), False


# --- Vida ---------------------------------------------------------------------------------------

def leer_sesiones(dir_sesiones):
    """{sessionId: (pid, nombre)} de `~/.claude/sessions/*.json`. {} si no hay o no se lee."""
    out = {}
    try:
        nombres = os.listdir(dir_sesiones)
    except OSError:
        return out
    for n in nombres:
        if not n.endswith(".json"):
            continue
        try:
            with open(os.path.join(dir_sesiones, n), encoding="utf-8") as f:
                d = json.load(f)
            out[str(d["sessionId"])] = (int(d["pid"]), str(d.get("name") or ""))
        except Exception:
            continue
    return out


def _pid_vivo(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def viva(entrada, sesiones, ahora):
    sid = entrada.get("sesion")
    if sid in sesiones and os.name != "nt":
        return _pid_vivo(sesiones[sid][0])
    ultimo = float(entrada.get("ultimo") or 0)
    try:
        ultimo = max(ultimo, os.path.getmtime(entrada.get("transcript") or ""))
    except (OSError, TypeError, ValueError):
        pass
    return ahora - ultimo <= VIDA_ACTIVIDAD


# --- Archivo con candado ------------------------------------------------------------------------

def _con_candado(ruta, fn):
    candado = ruta + ".lock"
    limite = time.time() + ESPERA_CANDADO
    while True:
        try:
            os.close(os.open(candado, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
            break
        except FileExistsError:
            try:
                if time.time() - os.path.getmtime(candado) > CANDADO_VIEJO:
                    os.remove(candado)  # lo dejo un proceso muerto
                    continue
            except OSError:
                pass
            if time.time() > limite:
                return None
            time.sleep(0.02)
        except OSError:
            return None
    try:
        return fn()
    finally:
        try:
            os.remove(candado)
        except OSError:
            pass


def _cargar(ruta):
    try:
        with open(ruta, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {}
    if not isinstance(d, dict):
        return {}
    return {k: [e for e in v if isinstance(e, dict) and e.get("sesion")]
            for k, v in d.items() if isinstance(v, list)}


def _ruta_cerradas(ruta):
    """Sesiones que ya corrieron su `session.add`: {sesion: hora}. Archivo aparte para que
    `.tomados.json` siga siendo solo {id: [marcas]}."""
    return ruta[:-5] + ".cerradas.json" if ruta.endswith(".json") else ruta + ".cerradas"


def _cargar_cerradas(ruta):
    try:
        with open(_ruta_cerradas(ruta), encoding="utf-8") as f:
            d = json.load(f)
        return {str(k): float(v) for k, v in d.items()} if isinstance(d, dict) else {}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def _guardar(ruta, datos):
    tmp = "%s.%d.tmp" % (ruta, os.getpid())
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(tmp, ruta)


# --- Avisos -------------------------------------------------------------------------------------

def _hora(t):
    """`HH:MM`, y con ` del DD/MM` si no es de hoy: medido el 2026-12-27 (F4), 19 de 122 avisos
    nombraban una marca de otro dia y la hora sola parecia de hoy."""
    d = time.localtime(float(t))
    hoy = time.localtime()
    return time.strftime("%H:%M" if d[:3] == hoy[:3] else "%H:%M del %d/%m", d)


def _con_nombre_actual(otra, sesiones):
    """La marca con el nombre que la ventana tiene AHORA. El de la marca es el de cuando la puso, y
    Claude Code renombra la sesion despues (`proyecto-dc` pasa a un titulo): quien preguntaba por el
    nombre viejo no la encontraba y la daba por muerta estando viva (F4, 2026-12-27)."""
    actual = sesiones.get(str(otra.get("sesion")), (0, ""))[1]
    return dict(otra, nombre=actual) if actual else otra


def aviso_llega(i, otra):
    return ("⚠ tomado por: %s lo trabaja también la ventana «%s» desde las %s (último: %s). "
            "Lo que haga ahí es suyo: coordina antes de tocar lo mismo."
            % (i, otra["nombre"], _hora(otra["desde"]), _hora(otra["ultimo"])))


def aviso_tomado(i, otra):
    return ("⚠ te lo tomaron: la ventana «%s» tomó %s a las %s; lo que haga ahí es suyo. "
            "Antes de borrar o sobrescribir algo de %s, comprueba que no es suyo."
            % (otra["nombre"], i, _hora(otra["desde"]), i))


def ruta_marcas(memory_dir, home=None):
    """La `.tomados.json` del proyecto de MEMORY_DIR, la misma que escribe el hook `tomado-por.sh`:
    `~/.claude/projects/<proyecto codificado>/.tomados.json`. En el modelo A la memoria ya vive en
    esa carpeta (su padre es la carpeta del proyecto en ~/.claude/projects); en el modelo B el
    proyecto es el padre de memory/ y se codifica como lo hace el hook (`sed 's/[^A-Za-z0-9]/-/g'`)."""
    # HOME primero, como el hook (`$HOME/.claude/projects`): en Windows `expanduser` lo ignora y toma
    # USERPROFILE (2.117.0, test-step8-tomados rojo en Windows). abspath deja las barras de Windows
    # iguales a las de `padre` (Git Bash pasa HOME como C:/... y abspath da C:\...).
    home = home or os.environ.get("HOME") or os.path.expanduser("~")
    proyectos = os.path.abspath(os.path.join(home, ".claude", "projects"))
    padre = os.path.dirname(os.path.abspath(memory_dir))
    if os.path.dirname(padre) == proyectos:
        return os.path.join(padre, ".tomados.json")
    return os.path.join(proyectos, re.sub(r"[^A-Za-z0-9]", "-", padre), ".tomados.json")


def aviso_paso(i, otra):
    return ("⚠ tomado por: %s, el Proximo paso, lo trabaja la ventana viva «%s» desde las %s "
            "(último: %s). Pregúntale por SendMessage si lo lleva; si lo lleva, rehaz el paso o usa "
            "`Lo lleva otra sesión — …`."
            % (i, otra.get("nombre") or str(otra.get("sesion"))[:8], _hora(otra.get("desde") or 0),
               _hora(otra.get("ultimo") or 0)))


def ocupantes(ids, sid, ruta, dir_sesiones, ahora=None):
    """[(id, marca)] de los `ids` que OTRA sesion viva tiene marcados. Solo lee: no toma el candado
    ni escribe (el archivo se reemplaza entero con os.replace, asi que se lee completo o el
    anterior). Sin `sid` no consulta: sin saber cual es la propia, la marca de la sesion que cierra
    saldria como si fuera de otra. Falla abierto: un error devuelve []. La usan el aviso del Step
    8a2 y `snippet.hilo` de checkpoint-audit.py, para que los dos digan lo mismo."""
    if not sid or not ids:
        return []
    try:
        ahora = ahora if ahora is not None else time.time()
        marcas = _cargar(ruta)
        cerradas = _cargar_cerradas(ruta)
        sesiones = leer_sesiones(dir_sesiones)
        # El transcript de la sesion que cierra vive junto a `.tomados.json`.
        padre = _padre_fork(os.path.join(os.path.dirname(ruta), sid + ".jsonl"), sesiones)
        hay = []
        for i in ids:
            for otra in marcas.get(i, []):
                s = str(otra.get("sesion"))
                if s == sid or s in cerradas or not viva(otra, sesiones, ahora):
                    continue
                if s == padre:
                    continue
                hay.append((i, _con_nombre_actual(otra, sesiones)))
        return hay
    except Exception:
        return []


def consulta(ids, sid, ruta, dir_sesiones, ahora=None):
    """Step 8a2 (p-f6e7be7f35): un aviso por cada marca de `ocupantes` sobre los `ids` del `Proximo
    paso`. Solo avisa; la eleccion del paso no cambia."""
    return [aviso_paso(i, otra) for i, otra in ocupantes(ids, sid, ruta, dir_sesiones, ahora)]


def procesar(datos, ruta, dir_sesiones, ahora=None, memorias=()):
    """Aplica el evento del hook a la marca y devuelve las lineas de aviso para esta sesion."""
    sid = str(datos.get("session_id") or "")
    if not sid:
        return []
    ids, quitar = eventos(datos)
    prompt = str(datos.get("prompt") or "") if datos.get("hook_event_name") == "UserPromptSubmit" else ""
    autora = _autor_ficha(prompt, memorias) if ids else ""
    ahora = ahora if ahora is not None else time.time()

    def paso():
        nonlocal ids
        marcas = _cargar(ruta)
        cerradas = _cargar_cerradas(ruta)
        cierre = _es_cierre(datos)
        # El cierre manda: un resolve en el mismo comando que el session.add (o despues, en el mismo
        # turno) no vuelve a marcar. Caso 12 del replay real: `resolve` y `session.add` en un solo
        # Bash del cierre quitaban la marca y la volvian a poner, y el aviso salia otra vez.
        # Un prompt nuevo de la sesion la reabre: si sigue trabajando, vuelve a marcar.
        # Desde el turno de `/checkpoint-3t` (antes del session.add) tampoco marca, pero las marcas que
        # ya tenia siguen hasta el session.add: como `trabajo_propio`, lo del cierre no cuenta.
        cambia_cerradas = False
        if quitar:
            ids = set()  # el cierre manda
            cerradas[sid] = ahora
            cambia_cerradas = True
        elif cierre:
            ids = set()  # turno de /checkpoint-3t
            cerradas[sid] = ahora
            cambia_cerradas = True
        elif prompt and not _inyectado(prompt) and sid in cerradas:
            # Un mensaje de otra sesion o una task-notification a mitad del cierre no la reabre: lo que
            # hace despues sigue siendo ordenar (F4: 6 avisos falsos de un update del propio cierre).
            del cerradas[sid]
            cambia_cerradas = True
        elif sid in cerradas:
            ids = set()
        for s in [s for s, t in cerradas.items() if ahora - t > 48 * 3600]:
            del cerradas[s]
            cambia_cerradas = True
        if cambia_cerradas:
            _guardar(_ruta_cerradas(ruta), cerradas)
        if not ids and not quitar and not any(e["sesion"] == sid for v in marcas.values() for e in v):
            return []
        sesiones = leer_sesiones(dir_sesiones)
        nombre = (sesiones.get(sid, (0, ""))[1]) or sid[:8]
        padre = _padre_fork(datos.get("transcript_path") or "", sesiones)
        antes = json.dumps(marcas, sort_keys=True)
        # Fuera las marcas de sesiones muertas (la propia esta viva: es la que corre el hook).
        vivas = {}
        for i, lista in marcas.items():
            quedan = [e for e in lista if e["sesion"] == sid or viva(e, sesiones, ahora)]
            if quitar:
                quedan = [e for e in quedan if e["sesion"] not in (sid, padre)]
            if i in ids and autora and autora != sid:
                quedan = [e for e in quedan if e["sesion"] != autora]  # relevo
            if quedan:
                vivas[i] = quedan
        marcas = vivas
        for i in sorted(ids):
            lista = marcas.setdefault(i, [])
            mia = next((e for e in lista if e["sesion"] == sid), None)
            if mia is None:
                lista.append({"sesion": sid, "nombre": nombre, "desde": ahora, "ultimo": ahora,
                              "transcript": datos.get("transcript_path") or "", "avisados": []})
            else:
                mia["ultimo"] = ahora
                mia["nombre"] = nombre
        avisos = []
        # Dentro de un subagente el aviso iria a su transcripcion y la sesion no lo veria: se deja para
        # el siguiente evento de la sesion (`agent_id` solo viene en los hooks de un subagente).
        for i in sorted(marcas) if not datos.get("agent_id") else ():
            mia = next((e for e in marcas[i] if e["sesion"] == sid), None)
            if mia is None:
                continue
            for otra in marcas[i]:
                if otra["sesion"] == sid or otra["sesion"] in mia.get("avisados", []):
                    continue
                if otra["sesion"] == padre:
                    continue
                mia.setdefault("avisados", []).append(otra["sesion"])
                otra = _con_nombre_actual(otra, sesiones)
                if float(otra.get("desde") or 0) <= float(mia.get("desde") or 0):
                    avisos.append(aviso_llega(i, otra))
                else:
                    avisos.append(aviso_tomado(i, otra))
        if json.dumps(marcas, sort_keys=True) != antes:
            _guardar(ruta, marcas)
        return avisos

    return _con_candado(ruta, paso) or []


def main():
    try:
        datos = json.loads(sys.stdin.read() or "{}")
        if not isinstance(datos, dict):
            return
        ruta = sys.argv[1]
        dir_sesiones = sys.argv[2]
        ahora = float(os.environ["THREET_TOMADOS_AHORA"]) if os.environ.get("THREET_TOMADOS_AHORA") else None
        avisos = procesar(datos, ruta, dir_sesiones, ahora, sys.argv[3:])
    except Exception:
        return
    if not avisos:
        return
    texto = "\n".join(avisos)
    if datos.get("hook_event_name") == "PostToolUse":
        # El texto plano de un PostToolUse no llega al modelo; el additionalContext si (learning 298).
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                                 "additionalContext": texto}}, ensure_ascii=False))
    else:
        print(texto)


if __name__ == "__main__":
    main()
