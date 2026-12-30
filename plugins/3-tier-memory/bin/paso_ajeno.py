#!/usr/bin/env python3
"""Lee transcripts para dos avisos del snippet de cierre (2.63.43, auditoria de 2026-10-22).

`trabajo_propio(transcript, ids)`: que hizo ESTA sesion con cada `p-…` del `Proximo paso`.
`otras_ventanas(transcript, ids)`: que otras sesiones del mismo proyecto actuaron sobre ellos.

Por que el transcript y no el journal: hasta 2.63.44 el `session_id` de un evento salia de
`--session` o de `CLAUDE_SESSION_ID`/`THREET_SESSION_ID`, y sin ellos era un uuid nuevo en cada
llamada; el cierre no pasa `--session` y Claude Code exporta `CLAUDE_CODE_SESSION_ID`, que esa
funcion no leia (medido en otro proyecto: block, relate y retomar de una misma sesion con 3 ids
distintos). Desde 2.63.45 el orden es `--session` > `CLAUDE_SESSION_ID` > `THREET_SESSION_ID` >
`CLAUDE_CODE_SESSION_ID`, y sin ninguna, un uuid por llamada. Aun asi los eventos ya compactados no
guardan su sesion en el indice.
El transcript si dice que sesion toco un pendiente.

Caso real que mide esto (otro proyecto, 2026-10-22): la sesion solo desbloqueo, ligo y marco un
pendiente ajeno y lo dejo como `Proximo paso`; otra ventana corria comandos con ese id desde 2
minutos antes del snippet.

`hilos_sin_reconciliar(transcript, pendientes, ficha_propia)` (2.64.0): pendientes abiertos ligados a un
plan, handoff o ficha que la sesion edito, cuando la sesion no corrigio ni cerro NINGUNO de ese
grupo (o, desde 2.65.0, el que la edicion nombra y la sesion no toco; ver abajo) (`pendiente.update`/`resolve`, en el cierre o fuera) ni creo uno nuevo que NOMBRE el grupo (su
plan, su handoff o su ficha en el comando; un `pendiente.add` suelto no cuenta). Caso que la motivo (otro
proyecto, 2026-10-24): el hecho que volvia falso un pendiente (un servidor ya parchado) vivio en el
plan y en otra ventana, y el texto del pendiente siguio diciendo lo viejo hasta que un 🔔 lo destapo.
Medido por el revisor: en ese caso la sesion tambien actualizo OTRO pendiente del mismo plan, y hasta
2.64.2 este aviso (que se apaga por grupo en cuanto se toca uno) NO lo disparaba. Desde 2.65.0 un
pendiente del grupo cuyo id aparece en el texto de la edicion (old/new de Edit o MultiEdit; el
comando Bash que escribe el plan, si no nombra tambien una ficha) sale aunque otro del grupo se haya
tocado, salvo que la sesion lo actualizo, cerro o bloqueo. Replay del incidente: 1 id, el que quedo
falso (`tools/replay-aviso-b-id-nombrado.py`). Un Write no aporta ids: reescribe el archivo entero y
nombraria todos (medido: era casi todo el ruido de fichas, sobre todo la ficha que la misma sesion
escribio en un cierre anterior); un plan reescrito con Write solo lo ve la regla de grupo.
Solo cruza por ids y campos (`_relacionado`, `_origen`, la ruta del handoff en el texto), nunca
palabras; no ve un hecho que nadie escribio en un plan/handoff/ficha. Una edicion por Bash cuenta si el
comando nombra `memory/plans/<plan>.md` y trae una forma de escritura (`>`, `tee`, `sed -i`, `open(`,
`.write`): heuristica, y puede avisar de mas con un `cat plan > otro`.

Limite declarado: mira ids, no trabajo. Una ventana que nombro el id hace mas de 2 h y sigue viva
no sale. Una sesion que trabajo un pendiente sin nombrar su id ni
emitir `update`/`resolve` sale como "no lo trabajo" (aviso de mas; desde 2.70.0 bloquea en fichas
desde 2026-11-11, salvo que el id sea el paso recibido o del hilo propio); una ventana que lo
trabaja sin escribir su id en un comando no sale. Solo ve las ventanas del mismo directorio de
transcripts y de los que empiezan por su nombre (worktrees dentro del proyecto). Falla abierto:
un transcript ilegible no produce aviso.
"""
# sella-huellas: no (solo lee transcripts; no escribe nada)
import datetime
import glob
import json
import os
import re
import sys
import time

for _flujo in (sys.stdout, sys.stderr):
    if hasattr(_flujo, "reconfigure"):
        _flujo.reconfigure(encoding="utf-8")

# Eventos que no son trabajo sobre el pendiente: ordenarlo, ligarlo, fecharlo o marcarlo.
MANTENIMIENTO = re.compile(r"--type[\s=]+pendiente\.(relate|block|window|retomar)\b|marcar-retomar\.py")
# Eventos que si lo son: corregir su texto o cerrarlo.
TRABAJO = re.compile(r"--type[\s=]+pendiente\.(update|resolve)\b")
ALTA = re.compile(r"--type[\s=]+pendiente\.add\b")
ID_SOLO = re.compile(r"p-[0-9a-f]{10}")  # la linea de stdout de un alta: solo el id
# 2.74.5 (p-547f1cfa5d): de un `update`/`resolve` cuenta solo el pendiente sobre el que actua, y solo si
# el evento no fallo. `--type` y `--id` de cada llamada a journal-emit, para casar cada `--id` con su tipo.
TIPO_O_ID = re.compile(r"--(type|id)[\s=]+[\"']?([\w.-]+)")
VAR_ID = re.compile(r"--id[\s=]+[\"']?\$")  # --id $i / "${ID}": el id lo dice la salida
# Salida de un journal-emit que fallo: su sys.exit ("journal-emit: <motivo>"), el error de argparse
# ("journal-emit.py: error:"), una excepcion, o el shell que no encontro el comando. Las lineas
# `journal-emit: …` que imprime sin fallar (avisos, y las de learning.add/patch que pueden ir en el
# mismo Bash que un update callado: vecinos, learnings/<topic>.md, "la regla ya tiene", --todas) no
# cuentan; test-hilo-propio.sh 3c lee cada print a stderr de journal-emit.py y exige que no calce aqui.
FALLO_EMIT = re.compile(r"(?m)^(?:journal-emit: (?!AVISO|aviso|ligado|bloqueado sin|DUPLICADO|vecinos "
                        r"|learnings/|la regla ya tiene|--todas sigue sin)"
                        r"|journal-emit\.py: error:|Traceback \(most recent)"
                        r"|[Nn]o such file or directory|command not found")
# Para la regla por id nombrado (2.65.0): bloquear tambien reconcilia el pendiente que se nombra.
BLOQUEO = re.compile(r"--type[\s=]+pendiente\.block\b")
HERRAMIENTAS_ACCION = ("Bash", "Edit", "Write", "MultiEdit", "NotebookEdit")
# Copias de checkpoint-close-guard.sh (TAG_CHECKPOINT, INYECTADO): el guard es un heredoc, no un
# modulo importable.
TAG_CHECKPOINT = re.compile(r"<command-name>/(?:[\w.-]+:)?checkpoint-3t</command-name>")
INYECTADO = re.compile(r"^\s*(?:Another Claude session sent a message|<teammate-message|"
                       r"<task-notification>|\[SYSTEM NOTIFICATION)")


def _registros(ruta):
    try:
        with open(ruta, encoding="utf-8", errors="replace") as f:
            for linea in f:
                try:
                    r = json.loads(linea)
                except ValueError:
                    continue
                if isinstance(r, dict):  # una linea que no es objeto se salta (2.70.0)
                    yield linea, r
    except OSError:
        return


def _bloques(r):
    # Un registro o un `message` que no es objeto se lee como vacio (p-3f22a1cba1; desde 2.70.0
    # stamp-hilo.py pasa por aqui y se caia con AttributeError).
    m = r.get("message") if isinstance(r, dict) else None
    c = m.get("content") if isinstance(m, dict) else None
    if isinstance(c, str):
        return [{"type": "text", "text": c}]
    return [b for b in c or [] if isinstance(b, dict)]


def _texto_tool_result(b):
    c = b.get("content")
    if isinstance(c, str):
        return c
    return " ".join(x.get("text", "") for x in c or [] if isinstance(x, dict))


def _es_memoria(ruta):
    return "/memory/" in (ruta or "").replace("\\", "/")


# Estado de la corrida, no trabajo: el checkpoint de goalspec, el scratchpad de la sesion y el temp del
# sistema (/tmp; en macOS tambien el TMPDIR de mktemp; en Windows el Temp del perfil). Un payload
# o un script de prueba ahi cita ids de pendientes que la sesion no toco.
TEMPORAL = re.compile(r"(?:^|/)\.goalspec/|/scratchpad/|^(?:/private)?/tmp/"
                      r"|^(?:/private)?/var/folders/[^/]+/[^/]+/T/|/AppData/Local/Temp/", re.I)


def _es_temporal(ruta):
    return bool(TEMPORAL.search((ruta or "").replace("\\", "/")))


def _es_resumen(r):
    """El resumen que Claude Code escribe al compactar: llega como `user` sin `isMeta`, pero no lo
    escribio nadie. Cita los pendientes de toda la sesion, asi que no es un pedido, ni abre turno, ni
    es un /checkpoint-3t aunque copie su marca (2.144.0)."""
    return bool(r.get("isCompactSummary"))


def _es_prompt_real(r):
    """Mensaje que abre un turno (misma regla que es_prompt_real de checkpoint-close-guard.sh)."""
    if r.get("type") != "user" or r.get("isMeta") or _es_resumen(r):
        return False
    partes = [b.get("text", "") for b in _bloques(r) if b.get("type") == "text"]
    return bool(partes) and not any(b.get("type") == "tool_result" for b in _bloques(r)) \
        and not INYECTADO.match(partes[0])


def _es_checkpoint(r):
    if _es_resumen(r):
        return False
    if r.get("type") == "user":
        return any(TAG_CHECKPOINT.search(b.get("text", "")) for b in _bloques(r) if b.get("type") == "text")
    return r.get("type") == "assistant" and any(
        b.get("type") == "tool_use" and b.get("name") == "Skill"
        and str((b.get("input") or {}).get("skill", "")).split(":")[-1] == "checkpoint-3t"
        for b in _bloques(r))


HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)(\w+)\1[^\n]*\n")
SHELL_HEREDOC = re.compile(r"\b(?:bash|sh|zsh|ssh)\b[^\n]*$")
# Una orden sin `--type` hereda el del update/resolve anterior solo si llama a journal-emit o empieza por
# una variable (`$E --id X` con `E="… --type pendiente.update"`); `echo --id p-X` no (codex r3).
LLAMA_EMIT = re.compile(r"journal-emit|^\s*(?:(?:do|then|else|time)\s+)*(?:\w+=\S*\s+)*\"?\$\{?\w+")
OPCION_ANTES = re.compile(r"--(?!type\b|id\b)[\w-]+[ \t=]+$")


def _mascara(cmd):
    """Posiciones del comando que son texto y no ordenes: el valor entre comillas de una opcion que no
    es `--type`/`--id` (`--text "… --id p-X"`), y el cuerpo de un heredoc que no va a un shell
    (`python3 - <<'EOF'`). El cuerpo de `bash <<EOF` o `ssh h <<EOF`, y un `ssh h '…'`, si son ordenes."""
    tapado = bytearray(len(cmd))
    for m in HEREDOC.finditer(cmd):
        inicio_linea = cmd.rfind("\n", 0, m.start()) + 1
        if SHELL_HEREDOC.search(cmd[inicio_linea:m.start()]):
            continue
        fin = re.search(r"(?m)^[ \t]*" + re.escape(m.group(2)) + r"[ \t]*$", cmd[m.end():])
        hasta = m.end() + fin.start() if fin else len(cmd)
        tapado[m.end():hasta] = b"\1" * (hasta - m.end())
    comilla, desde, k = None, 0, 0
    while k < len(cmd):
        c = cmd[k]
        if tapado[k]:
            k += 1
            continue
        if comilla:
            if c == "\\" and comilla == '"':
                k += 2
                continue
            if c == comilla:
                if OPCION_ANTES.search(cmd[max(0, desde - 60):desde]):
                    tapado[desde:k] = b"\1" * (k - desde)
                comilla = None
        elif c in "'\"":
            comilla, desde = c, k
        k += 1
    return tapado


def _tramos(cmd):
    """El comando partido en sus ordenes simples: [(texto, inicio, separador antes, separador despues)].
    Corta en `;`, `&&`, `||`, `|` y salto de linea que no van entre comillas. Con comillas sin
    cerrar, el comando entero es un tramo."""
    cortes, comilla, k = [], None, 0   # cortes: (inicio del separador, fin, separador)
    while k < len(cmd):
        c = cmd[k]
        if comilla:
            if c == "\\" and comilla == '"' and k + 1 < len(cmd):
                k += 2
                continue
            if c == comilla:
                comilla = None
        elif c in "'\"":
            comilla = c
        elif cmd.startswith(("&&", "||"), k):
            cortes.append((k, k + 2, cmd[k:k + 2])); k += 2; continue
        elif c in ";|\n":
            cortes.append((k, k + 1, c))
        k += 1
    if comilla:
        return [(cmd, 0, "", "")]
    out, desde, antes = [], 0, ""
    for ini, fin, sep in cortes + [(len(cmd), len(cmd), "")]:
        out.append((cmd[desde:ini], desde, antes, sep))
        desde, antes = fin, sep
    return [t for t in out if t[0].strip()]


def _objetivos(cmd):
    """({id del --id de un update/resolve}, {id del --id de otro tipo}, hay `--id $VAR` en un
    update/resolve, {id de un update/resolve que no corre o cuyo fallo se tapa}). Cada `--id` va con
    el `--type` de su misma orden (`_tramos`), en cualquier orden de opciones; si su orden no trae
    `--type` y llama a journal-emit o empieza por una variable (`E="… --type pendiente.update"; $E --id
    X`), con el `--type` mas cercano que lo precede en el comando, o el primero que lo sigue; si no
    (`echo --id p-X`), su `--id` no es de nadie. Un `--type`/`--id` que es texto (`_mascara`)
    no cuenta. Un `--id $i` (variable o bucle) no aporta un id: ese lo da la salida (`_trabajo_de`).
    Tapado = su orden va tras `false &&` o antes de `|| true`/`|| :`: sin la linea del id no se sabe
    si corrio ni si fallo."""
    tapado = _mascara(cmd)
    marcas = [(m.start(), m.group(1), m.group(2)) for m in TIPO_O_ID.finditer(cmd) if not tapado[m.start()]]
    tipos = [(pos, v) for pos, k, v in marcas if k == "type"]
    trabajo, otros, por_salida, ocultos = set(), set(), False, set()
    tramos = _tramos(cmd)
    for n, (tramo, pos0, sep_antes, sep_despues) in enumerate(tramos):
        propias = [(pos, k, v) for pos, k, v in marcas if pos0 <= pos < pos0 + len(tramo)]
        tipo_tramo = next((v for _, k, v in propias if k == "type"), None)
        oculto = (sep_antes == "&&" and n and tramos[n - 1][0].strip() == "false") or \
                 (sep_despues == "||" and n + 1 < len(tramos) and tramos[n + 1][0].strip() in ("true", ":"))
        for pos, k, v in propias:
            if k != "id":
                continue
            tipo = tipo_tramo
            if tipo is None and not LLAMA_EMIT.search(tramo):
                tipo = ""   # ni --type propio ni llamada a journal-emit: el --id es texto de otra orden
            if tipo is None:
                antes = [t for p_, t in tipos if p_ < pos]
                tipo = antes[-1] if antes else (tipos[0][1] if tipos else "")
            if ID_SOLO.fullmatch(v):
                es_trabajo = bool(TRABAJO.search("--type " + tipo))
                (trabajo if es_trabajo else otros).add(v)
                if es_trabajo and oculto:
                    ocultos.add(v)
        if TRABAJO.search(tramo) and VAR_ID.search(tramo):
            por_salida = True
    return trabajo, otros, por_salida, ocultos


def _trabajo_de(cmd, salida, es_error):
    """(ids sobre los que el update/resolve del comando actuo y salio bien, ids cuyo update/resolve
    fallo). Salio bien = el id es el `--id` literal del evento y journal-emit lo imprimio solo en su
    linea, o la salida no trae un error (el stdout pudo ir a /dev/null) y su orden no tapa el fallo
    (`false &&`, `|| true`); con `--id $VAR` (bucle o variable), cada id que la salida imprime solo
    en su linea. Un id que el comando solo cita (en el --text, en un heredoc de python, en otro
    evento, en un printf sin `--id $VAR`) no cuenta. Caso real (2026-12-04): un `pendiente.update` de
    otro id que fallo por un argumento de mas citaba p-fdfc2fa06c en su texto, y este entro en
    hilo_trabajados sin que la sesion lo tocara. Limites: un fallo tirado sin `|| true`
    (`2>/dev/null; …`) no deja nada que leer y cuenta como exito; con `--id $VAR`, un id que otra
    orden del comando imprime solo en su linea tambien cuenta."""
    trabajo, otros, por_salida, ocultos = _objetivos(cmd)
    impresos = {ln.strip() for ln in salida.splitlines() if ID_SOLO.fullmatch(ln.strip())}
    fallo = es_error or bool(FALLO_EMIT.search(salida))
    ok = {i for i in impresos if i in trabajo or (por_salida and i not in otros)}
    if not fallo:
        ok |= trabajo - ocultos
    return ok, trabajo - ok


def trabajo_propio(transcript, ids, paso_recibido=None):
    """{id: (trabajado: bool, [que hizo])}. Trabajado = lo recibio o lo pidio el usuario, lo creo
    (`pendiente.add` que imprimio el id solo en su linea), o, en un turno que NO corrio /checkpoint-3t, lo corrigio o
    cerro (`update`/`resolve` sobre ESE id y que no fallo, `_trabajo_de`; citarlo en el texto no
    cuenta) o edito fuera de memory/ un archivo cuya RUTA lo nombra (la carpeta o el archivo del
    pendiente; no un temporal: `.goalspec/`, scratchpad, el temp del sistema: `TEMPORAL`). Citar el id en el texto que se
    escribe no cuenta (2.77.0, p-9a91222f5c): medido, 21 de 31 eran menciones de otra tarea. Lo que hace el cierre
    (Step 3a corrige textos, liga, desbloquea, fecha, marca) es ordenar, no trabajar: en el caso
    real la sesion emitio `pendiente.update` sobre el pendiente ajeno en su checkpoint.
    Ligar, desbloquear, fechar, marcar o leer nunca cuentan.

    `paso_recibido` (2.70.0): si la sesion arranco con un snippet `Retomamos:`, el conjunto de ids
    de su `Proximo paso`. Entonces, en ese PRIMER mensaje, solo esos ids cuentan como "lo recibio":
    los de la linea de extras y de `quedan N en el hilo` eran sugerencias, no la tarea de la sesion.
    Caso real (otro proyecto, 2026-11-10): una sesion de secretos de n8n recibio en sus extras un
    pendiente de llaves IAM, no lo toco, y lo dejo como su `Proximo paso`; este aviso lo daba por
    trabajado porque "lo recibio". Lo que el usuario pide despues, en otro mensaje, sigue contando."""
    res = {i: [False, []] for i in ids}
    regs = [r for _, r in _registros(transcript)] if ids and transcript else []
    if not regs:
        return None  # sin transcript legible no se sabe: falla abierto, sin aviso
    turno, cierre = [], set()
    t = 0
    primero = None  # indice del primer mensaje real del usuario (el que trae el snippet)
    for k, r in enumerate(regs):
        if _es_prompt_real(r):
            t += 1
            if primero is None:
                primero = k
        turno.append(t)
        if _es_checkpoint(r):
            cierre.add(t)
    altas = set()
    trabajos = {}  # tool_use_id -> (comando, en_cierre) de un update/resolve: decide su resultado
    for k, r in enumerate(regs):
        linea = json.dumps(r, ensure_ascii=False)
        if not any(i in linea for i in ids) and "pendiente." not in linea \
                and not (trabajos and "tool_result" in linea):
            continue
        en_cierre = turno[k] in cierre
        tipo = r.get("type")
        for b in _bloques(r):
            bt = b.get("type")
            if tipo == "user" and bt == "text":
                for i in ids:
                    if paso_recibido is not None and k == primero and i not in paso_recibido:
                        continue  # vino en los extras o en `quedan N` del snippet: no es la tarea
                    if i in b.get("text", "") and not r.get("isMeta") and not _es_resumen(r):
                        res[i][0] = True
                        res[i][1].append("lo recibio o lo pidio el usuario")
            elif tipo == "user" and bt == "tool_result":
                if b.get("tool_use_id") in trabajos:
                    cmd, en_c = trabajos.pop(b.get("tool_use_id"))
                    hecho, fallido = _trabajo_de(cmd, _texto_tool_result(b), bool(b.get("is_error")))
                    nombre = TRABAJO.search(cmd).group(1)
                    for i in ids:
                        if i in hecho and not en_c:
                            res[i][0] = True
                            res[i][1].append("lo corrigio o cerro (" + nombre + ")")
                        elif i in hecho:
                            res[i][1].append("solo " + nombre + " en el cierre")
                        elif i in fallido:
                            res[i][1].append("su " + nombre + " fallo")
                if b.get("tool_use_id") in altas:
                    # Solo el id que journal-emit imprime solo en su linea de stdout: el resto del
                    # texto (stderr con el AVISO de solape, hooks) nombra pendientes ajenos.
                    # Caso real (un proyecto del usuario, 2026-11-24): el aviso de solape de un alta cito 4
                    # pendientes abiertos y los 4 contaron como "lo creo"; snippet.hilo bloqueo.
                    creados = {ln.strip() for ln in _texto_tool_result(b).splitlines()
                               if ID_SOLO.fullmatch(ln.strip())}
                    for i in ids:
                        if i in creados:
                            res[i][0] = True
                            res[i][1].append("lo creo (pendiente.add)")
            elif tipo == "assistant" and bt == "tool_use":
                inp = b.get("input") or {}
                if b.get("name") == "Bash":
                    cmd = str(inp.get("command", ""))
                    if ALTA.search(cmd):
                        altas.add(b.get("id"))
                    if TRABAJO.search(cmd):
                        trabajos[b.get("id")] = (cmd, en_cierre)   # cuenta al ver su salida
                        continue
                    for i in ids:
                        if i not in cmd:
                            continue
                        if MANTENIMIENTO.search(cmd):
                            m = MANTENIMIENTO.search(cmd)
                            res[i][1].append("solo " + (m.group(1) or "marcar-retomar"))
                elif b.get("name") in HERRAMIENTAS_ACCION:
                    # Solo cuenta si el id va en la RUTA (la carpeta o el archivo del pendiente) y no
                    # es un temporal (2.77.0, p-9a91222f5c): citarlo en el texto es mencionarlo.
                    ruta = str(inp.get("file_path") or inp.get("notebook_path") or "")
                    for i in ids:
                        if i in ruta and not en_cierre and not _es_memoria(ruta) and not _es_temporal(ruta):
                            res[i][0] = True
                            res[i][1].append("edito " + os.path.basename(inp.get("file_path") or "?"))
    return {i: (v[0], list(dict.fromkeys(v[1]))) for i, v in res.items()}


def _epoch(r, defecto):
    ts = r.get("timestamp")
    if not isinstance(ts, str):
        return defecto
    try:
        return datetime.datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return defecto


def _registros_con_ids(ruta, ids, completo=False):
    """Los registros de `ruta` que `otras_ventanas` necesita, sin convertir de JSON el resto (2.136.1).
    Con 46 ventanas activas (640 MB) convertir cada linea tardaba 20-28 s por llamada, y el hook de
    cierre, que llama varias veces, pasaba de sus 60 s: Claude Code lo cortaba y el snippet no se
    pegaba (8 cortes el 2026-12-26). Solo cuentan las lineas con un id, las que nombran
    `checkpoint-3t` y, dentro de un cierre, los mensajes `user` (el que abre turno lo termina). Ids y
    marcas son ASCII: se buscan en bytes."""
    if completo:
        yield from _registros(ruta)
        return
    marca = re.compile(b"|".join(re.escape(i.encode("utf-8")) for i in ids))
    try:
        with open(ruta, "rb") as f:
            cierre = False
            for cruda in f:
                if not (b"checkpoint-3t" in cruda or (cierre and b'"user"' in cruda)
                        or marca.search(cruda)):
                    continue
                linea = cruda.decode("utf-8", errors="replace")
                try:
                    r = json.loads(linea)
                except ValueError:
                    continue
                if not isinstance(r, dict):
                    continue
                # Nombrarlo no basta: la lista de skills de toda sesion trae `checkpoint-3t`.
                if _es_checkpoint(r):
                    cierre = True
                elif cierre and _es_prompt_real(r):
                    cierre = False
                yield linea, r
    except OSError:
        return


def otras_ventanas(transcript, ids, horas=2, ahora=None):
    """{id: [nombre de transcript]} de otras sesiones que, en las ultimas `horas`, corrieron una
    herramienta de accion que nombra el id (Bash en el comando; Edit/Write en la ruta), y no corrieron
    /checkpoint-3t despues: una sesion que ya cerro no lleva el trabajo, el que retome si.
    Con 24 h y sin mirar el cierre (primera version), el adversario lo midio en 12 de 21 fichas
    reales del 2026-10-22, casi todo sesiones anteriores del mismo hilo; la auditoria tenia 3 choques
    reales en 101 fichas. Sin contar el turno de cierre de la otra sesion ni sus ediciones a
    memory/, y repetido sobre 22 cierres reales del 2026-10-22 con el cierre como "ahora": 1, 2 y
    3 h -> 1 (el caso real); 24 h -> 8. Un registro sin `timestamp` toma la hora del fichero."""
    out = {i: [] for i in ids}
    if not ids or not transcript:
        return out
    carpeta = os.path.dirname(os.path.abspath(transcript))
    raiz, base = os.path.dirname(carpeta), os.path.basename(carpeta)
    propio = os.path.basename(transcript)
    repite = ahora is not None  # al repetir un cierre viejo, el corte por hora mira cada registro
    ahora = ahora or time.time()
    candidatos = []
    for d in glob.glob(os.path.join(glob.escape(raiz), glob.escape(base) + "*")):
        if not os.path.isdir(d):
            continue
        for f in glob.glob(os.path.join(glob.escape(d), "*.jsonl")):
            try:
                if os.path.basename(f) == propio or ahora - os.path.getmtime(f) > horas * 3600:
                    continue
            except OSError:
                continue
            candidatos.append(f)
    for f in sorted(candidatos):
        try:
            mtime = os.path.getmtime(f)
        except OSError:
            continue
        vistos = set()
        en_cierre = False
        for linea, r in _registros_con_ids(f, ids, completo=repite):
            if (_epoch(r, None) or 0) > ahora:
                break  # despues del cierre que se mide (solo pasa al repetir un cierre viejo)
            if _es_prompt_real(r):
                en_cierre = False
            if _es_checkpoint(r):
                # Lo que nombro antes de su cierre ya no lo lleva, y su turno de cierre (la ficha,
                # el plan, los eventos) es ordenar, no trabajar (adversario de 2.63.43, ronda 2:
                # la sesion que cerro seguia contando por el Write de su propia ficha).
                vistos = set()
                en_cierre = True
                continue
            if en_cierre or r.get("type") != "assistant" or not any(i in linea for i in ids) \
                    or ahora - _epoch(r, mtime) > horas * 3600:
                continue
            for b in _bloques(r):
                if b.get("type") == "tool_use" and b.get("name") in HERRAMIENTAS_ACCION \
                        and not _es_memoria((b.get("input") or {}).get("file_path")):
                    inp = b.get("input") or {}
                    s = json.dumps(inp, ensure_ascii=False)
                    if "file_path" in inp or "notebook_path" in inp:
                        # La regla de `trabajo_propio` desde 2.77.0 (p-f82fc04951): un Edit/Write solo
                        # cuenta si el id va en la RUTA y no es un temporal; citarlo es mencionarlo.
                        s = str(inp.get("file_path") or inp.get("notebook_path") or "")
                        s = "" if _es_temporal(s) else s
                    vistos |= {i for i in ids if i in s}
        for i in sorted(vistos):
            out[i].append(os.path.basename(f))
    return out


BASH_PLAN = re.compile(r"memory/plans/([\w.-]+)\.md")
ESCRIBE = re.compile(r"(?<![\d&>])>(?![&>]?\s*/dev/null)|\btee\b|sed\s+-i|\bopen\(|\.write")
PLAN_RUTA = re.compile(r"/memory/plans/([^/]+)\.md$")
FICHA_RUTA = re.compile(r"/memory/sessions/([^/]+)\.md$")
EDICION = ("Edit", "Write", "MultiEdit")
BASH_FICHA = re.compile(r"memory/sessions/[\w.-]+\.md")
ID_PEND = re.compile(r"\bp-[0-9a-f]{10}(?![0-9a-f])")


def planes_editados(transcript):
    """Los planes (`plan-…`, el nombre del archivo sin `.md`) cuyo archivo `memory/plans/<plan>.md`
    esta sesion edito con Edit/Write/MultiEdit o con un Bash que lo escribe (la heuristica de
    `hilos_sin_reconciliar`, y desde 2.74.2 con `>`/`>>`/`tee` solo si el plan es el destino: ver
    `_bash_escribe_plan`), en cualquier turno. Es "el plan que la sesion ejecuto" del hilo
    (2.70.0, decision del usuario del 2026-11-11): trabajar una pieza ligada a un plan, o citar el
    plan en `## Plans`, no lo vuelve del hilo; editarlo si. `plan.upsert` no cuenta: el cierre lo
    emite para la fila del indice aunque el plan no cambie. None sin transcript legible."""
    regs = [r for _, r in _registros(transcript)] if transcript else []
    if not regs:
        return None
    out = set()
    for r in regs:
        if r.get("type") != "assistant":
            continue
        for b in _bloques(r):
            if b.get("type") != "tool_use":
                continue
            inp = b.get("input") or {}
            if b.get("name") in EDICION:
                m = PLAN_RUTA.search((inp.get("file_path") or "").replace("\\", "/"))
                if m:
                    out.add(m.group(1))
            elif b.get("name") == "Bash":
                cmd = str(inp.get("command", ""))
                if ESCRIBE.search(cmd):
                    out |= {pl for pl in BASH_PLAN.findall(cmd) if _bash_escribe_plan(cmd, pl)}
    return out


# Formas de escritura cuyo destino no se lee del comando: la ruta puede ir en una variable
# (`p="memory/plans/x.md"; open(p, "w")`) o lejos del verbo. `open(` se mira aparte (`_abre_para_escribir`).
ESCRIBE_SIN_DESTINO = re.compile(r"sed\s+-i|(?<!stdout)(?<!stderr)(?<!stdout\.buffer)\.write")
ABRE = re.compile(r"(?:(\w*)(\.))?\bopen\(")
ABRE_MODULO = ("io", "codecs", "gzip", "bz2", "lzma", "os")   # su primer argumento es la ruta, no el modo
MODO = re.compile(r"""^(?:mode\s*=\s*)?[rbu]?(['"])([rwaxbtU+]{1,4})\1$""")
# Ordenes que solo leen los ficheros que nombran. Fuera a proposito las que imprimen rutas (`ls`, `find`,
# `echo`, `grep -l`): `grep -l x plan | xargs sed -i …` si lo escribe.
LECTORES = ("grep", "egrep", "fgrep", "rg", "cat", "head", "tail", "wc", "cut", "nl", "diff", "stat",
            "less", "more", "md5sum", "sha256sum", "sed", "awk")


def _escrituras():
    """escrituras_bash.py, cargado la primera vez que hace falta."""
    global _ESCRITURAS
    if _ESCRITURAS is None:
        import importlib.util
        ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "escrituras_bash.py")
        spec = importlib.util.spec_from_file_location("escrituras_bash", ruta)
        _ESCRITURAS = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_ESCRITURAS)
    return _ESCRITURAS


_ESCRITURAS = None


def _abre_para_escribir(texto):
    """True si algun `open(` del texto puede escribir: su modo lleva w, a, x o +, o no es un literal
    (`open(p, modo)`), o el parentesis no cierra. Sin modo es lectura."""
    for m in ABRE.finditer(texto):
        args, prof, comilla, k = [""], 1, None, m.end()
        while k < len(texto) and prof:
            c = texto[k]
            if comilla:
                if c == "\\":
                    args[-1] += c
                    k += 1
                    c = texto[k:k + 1]
                elif c == comilla:
                    comilla = None
            elif c in "'\"":
                comilla = c
            elif c in "([{":
                prof += 1
            elif c in ")]}":
                prof -= 1
            elif c == "," and prof == 1:
                args.append("")
                k += 1
                continue
            if prof:
                args[-1] += c
            k += 1
        if prof:
            return True
        args = [a.strip() for a in args]
        # `open(ruta, modo)`; `Path(p).open(modo)` lo lleva primero, `io.open(ruta, modo)` segundo.
        de_path = bool(m.group(2)) and m.group(1) not in ABRE_MODULO
        if de_path and re.match(r"\w+$", args[0]):
            return True
        for n, a in enumerate(args):
            lit = MODO.match(a)
            if lit:
                if (n or de_path) and set(lit.group(2)) & set("wax+"):
                    return True
            elif n == 1 and not re.match(r"\w+\s*=(?!=)", a) and a or re.match(r"mode\s*=", a):
                return True
    return False


def _solo_lee(orden):
    """True si la orden (escrituras_bash._Orden) solo lee los ficheros que nombra."""
    p = orden.palabras
    if not p or orden.cuerpos:      # `cat > x.py <<E`: el cuerpo puede ser el script que escribe
        return False
    cmd, opciones = p[0].rsplit("/", 1)[-1], [a for a in p[1:] if a.startswith("-")]
    if cmd not in LECTORES:
        return False
    cortas = "".join(a[1:] for a in opciones if not a.startswith("--"))
    if cmd in ("sed", "awk"):
        return "i" not in cortas and not any(a.startswith("--in") for a in opciones)
    if cmd in ("grep", "egrep", "fgrep", "rg"):
        return not set(cortas) & set("lL") and not any(a.startswith("--files") for a in opciones)
    return True


def _escribe_sin_destino(cmd, plan):
    """True si el comando trae una escritura cuyo destino no se lee y nombra el plan en una orden que no
    sea de solo lectura ni un script de Python que solo lo cita en el texto que escribe en otro
    fichero (`solo_cita`). De mas, nunca de menos: si el comando no se sabe leer, o la ruta va dentro de
    `${X:-…}`, basta con que lo nombre."""
    ordenes = None
    if not re.search(r"\$\{[^}\n]*memory/plans/", cmd):
        ordenes = _escrituras().ordenes_de(cmd)
    texto = cmd if ordenes is None else "\n".join(o.texto() for o in ordenes
                                              if not _solo_lee(o) and not _escrituras().solo_cita(o, plan + ".md"))
    return bool(re.search(r"memory/plans/" + re.escape(plan) + r"\.md", texto)
                and (ESCRIBE_SIN_DESTINO.search(texto) or _abre_para_escribir(texto)))


def _bash_escribe_plan(cmd, plan):
    """True si el Bash `cmd` escribe `memory/plans/<plan>.md` (2.74.2, p-c5754b857b). Con `>`, `>>`,
    `tee`, o como ultimo argumento de `cp`/`mv`/`scp`/`rsync`, el destino se lee: el plan cuenta solo
    si es ese destino, y `cat plan > /tmp/x` o `grep … plan | tee /tmp/y` (leer el plan) ya no lo
    meten en el hilo. Con `sed -i`, `.write` o un `open(` que no sea de lectura cuenta si lo nombra
    una orden que no sea de solo lectura (2.143.0). Caso real: un `python3 - <<E` que abria un .env para
    leerlo y, en otra linea, `grep … plan | cut` metia en el hilo un plan que la sesion solo leyo."""
    if _escribe_sin_destino(cmd, plan):
        return True
    ruta = r"""['"]?[^\s'"|;&<>]*memory/plans/""" + re.escape(plan) + r"\.md"
    # La ruta guardada en una variable de shell (`P=memory/plans/x.md; echo >> "$P"`): el destino
    # tambien vale como `$P` o `${P}`.
    variables = re.findall(r"\b([A-Za-z_]\w*)=" + ruta, cmd)
    if variables:
        ruta = "(?:" + ruta + "|" + "|".join(
            r"""['"]?\$\{?""" + v + r"\b\}?" for v in variables) + ")"
    return bool(re.search(r"(?<![\d&>])>>?\s*" + ruta, cmd)
                or re.search(r"\btee\b[^|;&\n]*?\s" + ruta, cmd)
                # copia AL plan: el destino es el ultimo argumento (replay: un `scp` al plan del VPS
                # en un comando que escribia otra cosa con `>`).
                or re.search(r"\b(?:cp|mv|scp|rsync|install)\b[^|;&\n]*?\s" + ruta
                             + r"""['"]?\s*(?:$|[|;&\n])""", cmd))


def hilos_sin_reconciliar(transcript, pendientes, ficha_propia=None):
    """[(grupo, [ids])]: por cada plan/handoff/ficha que esta sesion edito y que liga pendientes
    abiertos, los ids si la sesion no actualizo, cerro ni creo ninguno ligado a ese grupo.
    `pendientes` = lista de dicts de pendientes_afines.pendientes (id, texto, rel, origen).
    None si no hay transcript legible (falla abierto)."""
    regs = [r for _, r in _registros(transcript)] if transcript else []
    if not regs:
        return None
    rutas, tocados_ids, bloqueados_ids, altas = [], set(), set(), []
    nombrados = []  # (ruta, ids que nombra el texto de la edicion)
    for r in regs:
        if r.get("type") != "assistant":
            continue
        for b in _bloques(r):
            if b.get("type") != "tool_use":
                continue
            inp = b.get("input") or {}
            if b.get("name") in EDICION:
                ruta = (inp.get("file_path") or "").replace("\\", "/")
                rutas.append(ruta)
                txt = " ".join(str(inp.get(k) or "") for k in ("old_string", "new_string"))
                txt += " ".join(str(e.get("old_string") or "") + " " + str(e.get("new_string") or "")
                                for e in inp.get("edits") or [] if isinstance(e, dict))
                nombrados.append((ruta, set(ID_PEND.findall(txt))))
            elif b.get("name") == "Bash":
                cmd = str(inp.get("command", ""))
                if TRABAJO.search(cmd):
                    tocados_ids |= set(ID_PEND.findall(cmd))
                if BLOQUEO.search(cmd):
                    bloqueados_ids |= set(ID_PEND.findall(cmd))
                if ALTA.search(cmd):
                    altas.append(cmd)
                for pl in BASH_PLAN.findall(cmd):
                    if ESCRIBE.search(cmd) and _bash_escribe_plan(cmd, pl):
                        rutas.append("/memory/plans/" + pl + ".md")
                        if not BASH_FICHA.search(cmd):
                            nombrados.append(("/memory/plans/" + pl + ".md", set(ID_PEND.findall(cmd))))
    grupos, rutas_grupo = {}, {}
    propia = (ficha_propia or "").rsplit("/", 1)[-1]
    propia = propia[:-3] if propia.endswith(".md") else propia
    for ruta in rutas:
        m = PLAN_RUTA.search(ruta)
        if m:
            slug = m.group(1)
            claves = {slug, "plan-" + slug}
            ids = [p["id"] for p in pendientes if claves & set(p.get("rel") or ())]
            grupos.setdefault("plan " + slug, ids)
            rutas_grupo.setdefault(ruta, "plan " + slug)
            continue
        m = FICHA_RUTA.search(ruta)
        if m and m.group(1) != propia:
            ids = [p["id"] for p in pendientes if (p.get("origen") or "").rsplit("/", 1)[-1] == m.group(1)]
            grupos.setdefault("ficha " + m.group(1), ids)
            rutas_grupo.setdefault(ruta, "ficha " + m.group(1))
            continue
        if "/handoffs/" in ruta and ruta.endswith(".md"):
            base = os.path.basename(ruta)
            ids = [p["id"] for p in pendientes if base in (p.get("texto") or "")]
            grupos.setdefault("handoff " + base, ids)
            rutas_grupo.setdefault(ruta, "handoff " + base)
    en_texto = {}
    for ruta, ids_txt in nombrados:
        g = rutas_grupo.get(ruta)
        if g:
            en_texto.setdefault(g, set()).update(ids_txt)
    reconciliados = tocados_ids | bloqueados_ids
    out = []
    for g, ids in grupos.items():
        tipo, _, nombre = g.partition(" ")
        claves = {nombre, "plan-" + nombre} if tipo == "plan" else {nombre}
        nombra = any(k in cmd for cmd in altas for k in claves)
        if ids and not nombra and not (set(ids) & tocados_ids):
            out.append((g, ids))
            continue
        sueltos = [i for i in ids if i in en_texto.get(g, ()) and i not in reconciliados]
        if sueltos:
            out.append((g, sueltos))
    return out
