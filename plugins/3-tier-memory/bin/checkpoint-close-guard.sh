#!/bin/bash
# sella-huellas: no (hook de solo lectura: lee el transcript y la ficha, y bloquea o avisa)
# 3-tier-memory plugin: Stop hook — el cierre de /checkpoint-3t tiene que LLEGAR al usuario.
#
# POR QUE EXISTE (2.33.0, p-daf3051915). La sesion 5790b9f2 de este repo cerro su propio
# checkpoint cuatro veces seguidas con defectos que el usuario tuvo que senalar a mano:
#   (3) el recordatorio de calendario quedo persistido en la ficha y la respuesta solo decia
#       "ademas deje un recordatorio... persistido en la ficha" — sin el bloque para copiarlo;
#   (4) el snippet `Como retomar` salio de print-como-retomar.py dentro de un tool result, que el
#       usuario no ve, y la respuesta pego solo el del calendario.
# Step 8b ya lo sabia y lo escribio como limite: "elimina la SUSTITUCION, no la OMISION; eso
# requeriria un hook que audite la respuesta final". Este es ese hook. La instruccion "pega la
# salida del script tal cual" se omitio dos veces en la misma sesion: la prosa no es garantia.
#
# Desde 2.40.0 tambien exige la salida de Step 7a (chequeo 4 de `revisar`): antes lo vigilaba un
# PreToolUse en el commit del checkpoint, que es ANTERIOR al audit y avisaba en falso.
#
# Ademas corre `checkpoint-audit.py --solo-snippet` sobre la ficha: Step 7a corre ANTES de que
# Step 8 escriba el snippet, asi que los checks `snippet.*` (defectos 1 y 2: Proximo paso
# bloqueado por un tercero, caso 4 generico, paso sin `_id`) nunca veian el snippet final en el
# flujo normal. Aqui se miden sobre la ficha tal como quedo al terminar el turno.
#
# CUANDO MIRA. Solo en un turno que cerro (o rehizo) un checkpoint:
#   - invoco /checkpoint-3t (Skill o comando), o
#   - corrio print-como-retomar.py, o
#   - edito con Edit/MultiEdit una ficha de memory/sessions/ tocando `## Como retomar`,
#     `Proximo paso:` o `## Recordatorios de calendario`, o
#   - cerro, caduco o bloqueo un pendiente que cita el `## Como retomar` de una ficha de esta
#     sesion: con `journal-emit.py` en el comando (2.33.1), o con `expire-pendientes.py --apply`,
#     cuyos ids se leen de su linea final `EXPIRE ids:` (2.36.0). Desde 2.136.0 este disparo SOLO
#     cuenta si el turno corrio /checkpoint-3t o ya disparaba por otra causa: al retomar desde su
#     propia ficha, cerrar el `Proximo paso` al terminarlo es lo normal, y bloquear ahi sacaba al
#     agente del trabajo a reparar la ficha (caso real 2026-12-13, decision d226). Fuera de eso deja
#     un aviso de una linea (`systemMessage`, no bloquea) para actualizar la ficha en el proximo
#     /checkpoint-3t. Limite: el `systemMessage` lo ve la persona, no el agente.
# En cualquier otro turno se calla: un Stop que habla en cada turno se aprende a ignorar. Un
# `Write` de ficha NO dispara por si solo (lo hace /backfill-3t con decenas de fichas).
# Desde 2.73.0 (F2 del plan de hilos) mira cada checkpoint UNA vez: si despues del ultimo disparo
# ya hubo un Stop que dejo terminar el turno (`stop_hook_summary` sin `hookErrors`), calla. Antes,
# tras un mensaje de teammate o del supervisor (que no abre turno) volvia a pedir la revision en
# cada Stop (p-c42ead8e3d, p-66dd0052b6).
# Y una excepcion a «se calla» (H6, 2.73.0): si despues de ese cierre hay TRABAJO (Edit/Write fuera
# de memory/, un Bash que cambia algo o un MCP que escribe; ver `es_trabajo`) bloquea una sola vez por checkpoint: pide
# decirle al usuario que la ficha no recoge ese trabajo y actualizarla en un turno propio. La marca MARCA_H6 en `hookErrors` de su propio bloqueo es lo que
# hace que los Stop siguientes callen; un checkpoint nuevo reinicia la cuenta.
#
# QUE CUENTA COMO "EN LA RESPUESTA". Los bloques `text` del assistant desde el ultimo mensaje real
# del usuario, mas `last_assistant_message` (el transcript puede no traer aun el ultimo). NUNCA un
# tool_result: ese es exactamente el defecto (4). Se compara linea a linea, con los espacios
# colapsados, para que un fence ```markdown o un espacio final no cuenten como omision.
#
# QUE HACE. Si falta algo: {"decision":"block","reason":...} — Claude sigue el turno y lo pega.
# Una sola vez: en el Stop reentrante (`stop_hook_active`) ya no bloquea (evita un bucle), avisa
# al usuario con `systemMessage`. Limite conocido: una segunda omision seguida pasa, con aviso.
# Falla abierto en silencio ante cualquier error propio (transcript ilegible, ficha ausente).

source "$(dirname "$0")/resolve-project-dir.sh"

HOOK_INPUT="$_HOOK_INPUT" MEM_PROJ="$MEMORY_PROJECT_DIR" BIN_DIR="$(cd "$(dirname "$0")" && pwd)" python3 - <<'PY'
import json, os, re, shlex, subprocess, sys, time
from datetime import datetime

# El hook tiene 60 s (hooks.json). Si se pasa, Claude Code lo corta y el usuario se queda sin
# snippet y sin aviso: Step 8b espera este hook para pegarlo (2.136.1; 8 cierres cortados el
# 2026-12-26). Los scripts que corre comparten este plazo; el que no termina se nombra en el aviso
# (`sin_tiempo`) y el bloqueo sale igual.
_INICIO_RELOJ = time.monotonic()
PLAZO_S = float(os.environ.get("_GUARD_PLAZO_S") or 40)
sin_tiempo = []


def correr(args, tope, **kw):
    """subprocess.run con lo que queda del plazo (minimo 1 s). Si no alcanza, lo anota y relanza."""
    queda = max(1.0, min(tope, PLAZO_S - (time.monotonic() - _INICIO_RELOJ)))
    try:
        # Los scripts escriben UTF-8; sin encoding, Windows lee cp1252 y truena con los emojis.
        return subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=queda, **kw)
    except subprocess.TimeoutExpired:
        sin_tiempo.append(os.path.basename(args[1]))
        raise


for _f in (sys.stdout, sys.stderr):
    if hasattr(_f, "reconfigure"):
        _f.reconfigure(encoding="utf-8")

BIN = os.environ.get("BIN_DIR", "")
try:
    d = json.loads(os.environ.get("HOOK_INPUT", "") or "{}")
except Exception:
    sys.exit(0)

reentrante = bool(d.get("stop_hook_active"))
lam = d.get("last_assistant_message")
lam = lam if isinstance(lam, str) else ""
cwd = d.get("cwd") or os.getcwd()
tpath = d.get("transcript_path") or ""
if not tpath or not os.path.isfile(tpath):
    sys.exit(0)
TOPE = int(os.environ.get("_GUARD_TOPE_BYTES") or 0) or 256 * 1024 * 1024
try:
    if os.path.getsize(tpath) > TOPE:
        sys.exit(0)
    with open(tpath, encoding="utf-8", errors="replace") as fh:
        recs = []
        for linea in fh:
            linea = linea.strip()
            if not linea:
                continue
            try:
                recs.append(json.loads(linea))
            except Exception:
                continue
except Exception:
    sys.exit(0)


# La etiqueta del comando tecleado: `/checkpoint-3t` o, si llega con espacio de nombres, `/<x>:checkpoint-3t`
# (adversario de 2.42.0: la forma con prefijo no disparaba nada).
TAG_CHECKPOINT = re.compile(r"<command-name>/(?:[\w.-]+:)?checkpoint-3t</command-name>")


# Mensajes que el harness inyecta como `user` a mitad de un turno y que NO son un prompt del
# usuario: un teammate que escribe, una notificacion de tarea en segundo plano. Contarlos como
# inicio de turno dejaba el cierre del checkpoint FUERA del turno mirado y el hook se callaba
# (adversario externo, ronda 1: la forma existe en el propio transcript 5790b9f2).
INYECTADO = re.compile(r"^\s*(?:Another Claude session sent a message|<teammate-message|"
                       r"<task-notification>|\[SYSTEM NOTIFICATION)")


def es_prompt_real(r):
    """Mensaje que abre un turno: lo escribio el usuario (string o bloque `text`), no un
    tool_result, ni una expansion de skill (`isMeta`, que va DENTRO del turno), ni un mensaje
    inyectado por el harness (INYECTADO), ni el resumen de una compactacion (`isCompactSummary`: el
    turno sigue despues de el, 2.144.0)."""
    if r.get("type") != "user" or r.get("isMeta") or r.get("isCompactSummary"):
        return False
    c = (r.get("message") or {}).get("content")
    if isinstance(c, str):
        txt = c
    elif isinstance(c, list):
        partes = [b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text"]
        if not partes:
            return False
        txt = partes[0]
    else:
        return False
    return not INYECTADO.match(txt)


SCRIPT_RETOMAR = "print-como-retomar.py"
_RE_MENCION = re.compile(r"print-como-retomar\.py[\"']?\s+(?:--cierre\s+)?(\"[^\"]+\"|'[^']+'|[^\s;&|]+)")
_RE_PYTHON = re.compile(r"^python(?:3(?:\.\d+)?)?(?:\.exe)?$")
_RE_ASIGNA = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
# Palabras de shell que pueden ir delante del programa de un segmento (`for …; do python3 …`).
_PREFIJOS = {"do", "then", "else", "elif", "if", "while", "until", "!", "time", "exec", "command",
             "nohup", "{"}
# Programas que lanzan a otro (adversario de 2.63.16: `uv run`, `env -i` y `xargs` callaban el guard).
_LANZADORES = {"env", "xargs", "sudo", "nice", "timeout", "nohup", "uv"}


def invocaciones_retomar(cmd):
    """Argumentos de cada invocacion REAL de print-como-retomar.py en un comando de Bash (2.63.16,
    p-1fe14aa592): el script es el programa de un segmento de shell (tras el inicio, `;`, `&&`,
    `||`, `|`, `&`, `(` o un salto de linea), directo o como argumento de python/python3, con
    asignaciones `VAR=…` delante. Una mencion (`git diff … print-como-retomar.py <ficha>`, un grep,
    un `sed -i`, un `echo "python3 …"`) no cuenta: bloqueaba el turno revisando la ficha que venia
    detras. Devuelve una lista con el argumento que sigue al script (sin argumento no cuenta). Un comando que
    shlex no puede partir (comillas sin cerrar) vuelve a la busqueda por mencion: un aviso de mas,
    nunca uno de menos."""
    if SCRIPT_RETOMAR not in cmd:
        return []
    # `$(…)` y las comillas invertidas abren un segmento: `OUT=$(python3 …print-como-retomar.py "$f")`
    # es una invocacion (medido en los transcripts locales, 2026-10-19).
    texto = re.sub(r"\\\r?\n", " ", cmd).replace("$(", " ( ").replace("`", " ( ")
    try:
        lx = shlex.shlex(texto, posix=True, punctuation_chars=";&|()\n")
        lx.whitespace = " \t\r"
        lx.whitespace_split = True
        toks = list(lx)
    except ValueError:
        return [m.group(1).strip("\"'") for m in _RE_MENCION.finditer(cmd)]
    sep = lambda t: t != "" and set(t) <= set(";&|()\n")
    out = []
    i = 0
    while i < len(toks):
        # Delante del script solo puede haber asignaciones, palabras de shell, lanzadores (`env`,
        # `sudo`, `uv run`…), python, opciones (`-x`, `--y=z`) y el valor que sigue a una opcion
        # (`-u nobody`, `-W ignore`), o la duracion de `timeout`. Sin listas de opciones por programa:
        # el adversario de 2.63.16 encontro en tres rondas una opcion con valor que faltaba en ellas.
        # Un programa cualquiera delante (`git`, `sudo cat`, `grep`) corta: es una mencion.
        j, k, tras_opcion = i, None, False
        while j < len(toks) and not sep(toks[j]):
            t = toks[j]
            base = os.path.basename(t.replace("\\", "/"))
            if base == SCRIPT_RETOMAR:
                k = j + 1
                break
            if not (_RE_ASIGNA.match(t) or t in _PREFIJOS or t in _LANZADORES
                    or _RE_PYTHON.match(base)
                    or (t == "run" and j > i and toks[j - 1] == "uv")
                    or t.startswith("-") or tras_opcion
                    or (re.match(r"^\d", t) and "timeout" in toks[i:j])):
                break
            tras_opcion = t.startswith("-") and "=" not in t
            j += 1
        # Sin argumento no es una invocacion: el script exige la ficha. Asi `print-como-retomar.py`
        # entre comillas invertidas en la prosa de un commit no abre un segmento falso.
        # `--cierre` (2.135.0) es el modo del script, no la ficha: la ficha va despues.
        while k is not None and k < len(toks) and toks[k] == "--cierre":
            k += 1
        if k is not None and k < len(toks) and not sep(toks[k]):
            out.append(toks[k])
        while i < len(toks) and not sep(toks[i]):
            i += 1
        while i < len(toks) and sep(toks[i]):
            i += 1
    return out


# Fichas de ESTA sesion, vistas en cualquier turno (no solo en el actual): las que se ESCRIBIERON o
# EDITARON. Una ficha solo impresa con print-como-retomar.py (por ejemplo al leer la de una sesion
# vieja durante un triage) no es de esta sesion salvo que su frontmatter lleve `session_id:` igual al
# de esta sesion (lo sella Step 5c-bis): contarla hacia que resolver un pendiente que esa ficha vieja
# citaba exigiera re-pegar un snippet muerto (adversario, ronda de 2.33.1). Las usa el disparo por
# cambio de estado (abajo).
SID = str(d.get("session_id") or "")
impresas = []
# `\` vale como `/`: en Windows el Write lleva la ruta nativa (p-47b5252196).
SESION_RE_G = re.compile(r"(?:^|[/\\])memory[/\\]sessions[/\\][^/\\]+\.md$")
# Escrituras de ficha en orden: ("ruta", file_path) de un Write/Edit, ("bash", comando) de un Bash. Los
# Bash se resuelven despues de resolver() (abajo), que necesita las asignaciones y el `cd` del comando.
escrituras = []
for r in recs:
    if r.get("type") != "assistant":
        continue
    for b in (r.get("message") or {}).get("content") or []:
        if not isinstance(b, dict) or b.get("type") != "tool_use":
            continue
        inp = b.get("input") or {}
        ruta = inp.get("file_path") or ""
        if b.get("name") in ("Write", "Edit", "MultiEdit") and SESION_RE_G.search(ruta):
            escrituras.append(("ruta", ruta))
        elif b.get("name") == "Bash":
            impresas.extend(a for a in invocaciones_retomar(inp.get("command") or "") if a)
            escrituras.append(("bash", inp.get("command") or ""))

# Ultimo veredicto del adversario de goalspec en TODA la sesion (2.34.0, p-272254efc5). Desde
# 2.42.0 cuenta tambien el que llega en un tool_result (el subagente `goal-adversary` o
# `external-adversary.sh`): medido el 2026-09-30, el agente nunca copio su `break` a su texto, el
# veredicto solo estaba en el tool_result, y la ficha cerro sin nombrar el defecto. La marca va a
# inicio de linea y su palabra tiene que ir seguida de espacio o `]`: la plantilla que repiten el
# skill y el adversario externo (`break|hold ungrounded=<n>…`) no es un veredicto. Un
# `[GOAL-CLOSE-WAIVED` solo cuenta en texto propio: es una declaracion del agente, no del
# adversario. `last_assistant_message` va al final: el transcript puede no traer aun el ultimo turno.
# Limite declarado: un tool_result que imprime a inicio de linea el veredicto de OTRA sesion (un
# `cat` de un transcript viejo) cuenta como de esta. Cuesta un aviso de mas, nunca uno de menos.
VEREDICTO_ADV = re.compile(r"^\[ADVERSARY-VERDICT:\s*(break|hold)(?=[\s\]])|^\[GOAL-CLOSE-WAIVED\b", re.M)
VEREDICTO_TOOL = re.compile(r"^\[ADVERSARY-VERDICT:\s*(break|hold)(?=[\s\]])", re.M)
# Fuera de los bloques ``` : un veredicto citado DENTRO de un fence es un ejemplo, no el marcador
# (adversario, ronda 1: un `break` de ejemplo en un fence bloqueaba el cierre).
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,}).*?^ {0,3}\1[`~]*\s*$", re.M | re.S)
ultimo_veredicto = None


def _texto_resultado(bloque):
    rc = bloque.get("content")
    if isinstance(rc, list):
        rc = "\n".join(x.get("text", "") for x in rc if isinstance(x, dict))
    return rc if isinstance(rc, str) else ""


for r in recs:
    for b in (r.get("message") or {}).get("content") or []:
        if not isinstance(b, dict):
            continue
        if r.get("type") == "assistant" and b.get("type") == "text":
            for m in VEREDICTO_ADV.finditer(FENCE.sub("", b.get("text") or "")):
                ultimo_veredicto = m.group(1) or "hold"
        elif r.get("type") == "user" and b.get("type") == "tool_result":
            for m in VEREDICTO_TOOL.finditer(FENCE.sub("", _texto_resultado(b))):
                ultimo_veredicto = m.group(1)
for m in VEREDICTO_ADV.finditer(FENCE.sub("", lam)):
    ultimo_veredicto = m.group(1) or "hold"

inicio = 0
for i in range(len(recs) - 1, -1, -1):
    if es_prompt_real(recs[i]):
        inicio = i
        break
turno = recs[inicio:]

ids_cambiados = set()  # pendientes cerrados/caducados/bloqueados en este turno
ids_a_ciegas = False   # un expire-pendientes.py --apply cuya salida no se pudo leer (ver abajo)
expiraciones = []      # tool_use_id de cada `expire-pendientes.py --apply` del turno
resultados = {}        # tool_use_id -> texto del tool_result
textos = []            # lo que el usuario vio: bloques text del assistant
disparo = False
por_checkpoint = False # el turno corrio /checkpoint-3t (no solo reimprimio un snippet)
fichas = []            # fichas que el turno CERRO: argumento de print-como-retomar.py o Edit con marca
escritas = []          # fichas escritas con Write (Step 2 del checkpoint, o /backfill-3t)
paso_8b = False        # algun Bash del turno nombro print-como-retomar (tambien en un bucle `$s.py`)
con_variable = False   # print-como-retomar.py recibio la ficha en una variable ("$SESSION_FILE")
preguntas = []         # tool_use_id de cada AskUserQuestion del turno (Step 3b, 2.53.0; 2.54.1: y de los checkpoints anteriores)
n_preg = {}            # tool_use_id -> cuantas preguntas lleva ese modal (2.54.0)
encab = {}             # tool_use_id -> encabezados de sus preguntas (2.54.0)
con_error = set()      # tool_use_id cuyo tool_result vino con is_error
# El texto con que Claude Code devuelve una herramienta que el USUARIO rechazo. Medido el 2026-10-09
# en los transcripts locales: mas de 200 tool_result que empiezan asi (215-219 segun como se cuente), de cualquier herramienta. Un error con
# otro texto (InputValidationError, herramienta no disponible sin pantalla) no llego a nadie.
RECHAZO_USUARIO = re.compile(r"The user doesn't want to proceed with this tool use")
SESION_RE = SESION_RE_G
# Argumento de print-como-retomar.py. Acepta `\`: en Windows resolver() (normpath) deja la ruta con
# barras invertidas.
FICHA_RE = re.compile(r"(?:^|[/\\])sessions[/\\][^/\\]+\.md$")
# F5 del plan de hilos: `Tarea principal:` es una linea del snippet; un Edit que solo la toca tambien
# cambia lo que la sesion siguiente recibe.
MARCAS_EDIT = ("## Como retomar", "Proximo paso:", "Próximo paso:", "Tarea principal:",
               "## Recordatorios de calendario")


_RE_ASIGNACION = re.compile(r"(?:^|[;&|\n(]|\s)(?:export\s+)?([A-Za-z_]\w*)=(\"[^\"]*\"|'[^']*'|[^\s;&|)]*)")


_RE_PWD = re.compile(r"\$\(\s*pwd(?:\s+-[LP])?\s*\)|`\s*pwd(?:\s+-[LP])?\s*`")


def sin_pwd(cmd):
    """`$(pwd)` y su forma con comillas invertidas como `$PWD`, que expandir() si conoce. Antes de
    asignaciones(): su valor se corta en el `)`."""
    return _RE_PWD.sub("${PWD}", cmd)


def asignaciones(cmd):
    """`VAR=valor` del comando, sin comillas; la ultima gana."""
    return {m.group(1): m.group(2)[1:-1] if m.group(2)[:1] in "\"'" and len(m.group(2)) > 1
            else m.group(2) for m in _RE_ASIGNACION.finditer(cmd)}


def expandir(arg, asigna, base):
    """Sustituye `$VAR` y `${VAR}` con las asignaciones del comando y con las tres variables que toda
    shell trae; lo que no se conoce queda. `$PWD` es `base` (el cwd, o el `cd` del comando): desde el
    2026-12-18 los agentes escriben la ficha con `F=$PWD/memory/sessions/…; cat > $F` y sin Write que
    sirviera de respaldo el guard callaba y el snippet no se pegaba (14 de 23 cierres medidos)."""
    asigna = {"PWD": base, "CLAUDE_PROJECT_DIR": cwd, "HOME": os.path.expanduser("~"), **asigna}
    for _ in range(5):
        nuevo = re.sub(r"\$\{(\w+)\}|\$(\w+)",
                       lambda m: asigna.get(m.group(1) or m.group(2), m.group(0)), arg)
        if nuevo == arg:
            break
        arg = nuevo
    return arg


_NATIVAS = {}


def nativa(ruta):
    """En Windows (Git Bash) una ruta POSIX escrita DENTRO de un comando (de unidad, /<letra>/<dir>, o la
    temporal de mktemp) llega tal cual: MSYS solo convierte argumentos y variables de entorno, y el
    Python nativo la resolvia contra
    la unidad actual, no encontraba la ficha y el guard callaba (p-0c334693d4, run 39443101444).
    cygpath -w la pasa a la forma nativa; si falta o falla, la ruta queda como estaba."""
    if os.name != "nt" or not ruta.startswith("/") or ruta.startswith("//"):
        return ruta
    if ruta not in _NATIVAS:
        try:
            p = subprocess.run(["cygpath", "-w", ruta], capture_output=True, text=True, timeout=10)
            _NATIVAS[ruta] = p.stdout.strip() if p.returncode == 0 and p.stdout.strip() else ruta
        except (OSError, subprocess.SubprocessError):
            _NATIVAS[ruta] = ruta
    return _NATIVAS[ruta]


def resolver(ruta, base):
    ruta = os.path.expanduser(ruta)
    if "$" in ruta:
        return None
    ruta = nativa(ruta)
    return ruta if os.path.isabs(ruta) else os.path.normpath(os.path.join(base, ruta))


# El directorio de un `cd` sin comillas termina en `;`, `&`, `|` o `)` (adversario externo de 2.63.40:
# `cd memory; … tee -a sessions/x.md` tomaba `memory;` y el guard callaba). Un `(` delante tambien abre
# el comando: `(cd memory; … tee …)` en un subshell (decision d383).
_RE_CD = re.compile(r"(?:^|[;&|\n(]\s*)cd\s+(\"[^\"]+\"|'[^']+'|[^\s;&|)]+)")
# Destino de `>`, `>>` o `tee [-a]`; no `2>`, `&>` ni `>&` (las formas que mide pendientes_afines.py).
_RE_REDIRIGE = re.compile(r"(?:(?<![<>&\d])>{1,2}(?!&)|\btee\s+(?:-a\s+)?)\s*(\"[^\"]+\"|'[^']+'|[^\s;&|()<>]+)")


def escritas_por_bash(cmd):
    """Fichas sessions/*.md que un comando de Bash escribe con una redireccion o `tee` (p-47b5252196): un
    agente puede escribir la ficha con `cat > … <<EOF` en vez de Write. Expande las variables asignadas
    en el mismo comando y resuelve contra su `cd`; una variable de otra llamada queda sin resolver y no
    cuenta (el estado del shell no pasa de una llamada Bash a otra)."""
    if "sessions" not in cmd:
        return []
    cmd = sin_pwd(cmd)
    m_cd = _RE_CD.search(cmd)
    base = (resolver(m_cd.group(1).strip("\"'"), cwd) or cwd) if m_cd else cwd
    asigna = asignaciones(cmd)
    out = []
    for m in _RE_REDIRIGE.finditer(cmd):
        f = resolver(expandir(m.group(1).strip("\"'"), asigna, base), base)
        if f and SESION_RE_G.search(f):
            out.append(f)
    return out


fichas_sesion = []
for _tipo, _v in escrituras:
    fichas_sesion.extend(escritas_por_bash(_v) if _tipo == "bash" else [_v])


# Sesion supervisada por lookout (p-1d0f012aa9): el supervisor bloquea AskUserQuestion y manda
# preguntar por SendMessage; la respuesta del usuario vuelve por el supervisor. Un SendMessage cuenta
# como pregunta SOLO si va al supervisor que nombra la marca de lookout (abajo) y despues llega
# un mensaje de el: el registro lleva
# `origin.kind == "peer"` con su `from` (un `user` isMeta, o un `attachment` queued_command si llego
# con la sesion ociosa), escrito por el harness, no por el agente. Sin respuesta, con el envio
# fallido, o a un subagente (su informe final no cuenta), no llego a nadie y Step 3b sigue
# exigiendo la pregunta. Encabezado: el `summary`; un mensaje con
# varios candidatos numerados (`1)`, `2.`) cuenta una pregunta por numero.
ENUM_CANDIDATO = re.compile(r"^\s*\(?\d+[.)]\s", re.M)


def _origen_peer(r):
    for o in (r.get("origin"), (r.get("attachment") or {}).get("origin")):
        # El informe final de un subagente tambien llega con `kind == "peer"` y su `from` es el id
        # de la tarea, pero trae `handback`/`senderTaskId`: no es el usuario contestando (adversario
        # de 2.62.3: 27 casos reales de SendMessage a un subagente seguido de su informe).
        if isinstance(o, dict) and o.get("kind") == "peer" and not o.get("handback") \
                and "senderTaskId" not in o:
            return o
    return None


pos_envio = {}         # tool_use_id de cada SendMessage -> su posicion en el transcript
envio_ok = set()       # SendMessage cuyo tool_result dice `"success": true` (el envio salio)
respuestas_peer = []   # (posicion, from, name) de cada mensaje que llego de otra sesion


def _envio_salio(bloque):
    # Un envio que no llega (socket ENOENT/ECONNREFUSED, "No agent named …") vuelve SIN `is_error`,
    # con `{"success":false,…}` en el texto; `is_error` solo lo trae un rechazo de permisos o una
    # llamada mal formada (adversario de 2.62.3: 31 y 6 casos reales). Se exige el `true`: un
    # resultado que no se puede leer no prueba que el mensaje saliera.
    if bloque.get("is_error"):
        return False
    try:
        return json.loads(_texto_resultado(bloque).strip()).get("success") is True
    except Exception:
        return False


for _i, r in enumerate(recs):
    _o = _origen_peer(r)
    if _o:
        respuestas_peer.append((_i, str(_o.get("from") or ""), str(_o.get("name") or "")))
    for b in (r.get("message") or {}).get("content") or []:
        if not isinstance(b, dict):
            continue
        if r.get("type") == "assistant" and b.get("type") == "tool_use" and b.get("name") == "SendMessage":
            pos_envio.setdefault(b.get("id"), _i)
        elif r.get("type") == "user" and b.get("type") == "tool_result" \
                and b.get("tool_use_id") in pos_envio and _envio_salio(b):
            envio_ok.add(b.get("tool_use_id"))
envios_respondidos = set()  # SendMessage con respuesta posterior de su destinatario


def _supervisor_lookout(sid):
    """Direccion y nombre del supervisor, de la marca que lookout escribe para cada sesion que
    supervisa (`$LOOKOUT_STATE_DIR` o ~/.local/state/lookout, `sessions/<session_id>.json`, claves
    `address` y `supervisor`). Solo lectura. Sin marca, o una que no se entiende, devuelve vacio y no
    cuenta ningun SendMessage: cualquier otra sesion par no es quien pasa la decision del usuario
    (adversario externo de 2.62.3). Depende del formato de lookout: si cambia, el fallo es exigir la
    pregunta de mas, que se ve, no dejarla pasar."""
    if not sid or "/" in sid or "\\" in sid or sid.startswith("."):
        return "", ""
    raiz = os.environ.get("LOOKOUT_STATE_DIR") or os.path.join(
        os.path.expanduser("~"), ".local", "state", "lookout")
    try:
        with open(os.path.join(raiz, "sessions", sid + ".json"), encoding="utf-8") as fh:
            marca = json.load(fh)
    except Exception:
        return "", ""
    if not isinstance(marca, dict):
        return "", ""
    # Una clave presente que no es texto (tambien `null`) o que solo trae espacios hace ilegible la
    # marca entera: tomarla por ausente dejaba valer el nombre con una `address` rota (adversario
    # externo, rondas 4 y 5). El texto vacio SI es ausente: lookout escribe `address: ""` cuando no
    # tiene direccion y entonces usa el nombre.
    vals = []
    for k in ("address", "supervisor"):
        v = marca.get(k, "")
        if not isinstance(v, str) or (v and not v.strip()):
            return "", ""
        vals.append(v.strip())
    return tuple(vals)


SUP_DIR, SUP_NOMBRE = _supervisor_lookout(SID)
# A quien se puede escribir: la direccion o el nombre. De quien vale la respuesta: la direccion, que
# es unica; dos sesiones pueden compartir nombre. El nombre solo si la marca no trae direccion.
SUPERVISOR = {v for v in (SUP_DIR, SUP_NOMBRE) if v}
RESPONDE = {SUP_DIR} if SUP_DIR else SUPERVISOR
# `nombre [ref]` es una direccion valida de SendMessage (desambigua dos sesiones con el mismo nombre)
# y la respuesta vuelve con el nombre solo: se compara sin el ` [ref]` (adversario de 2.62.3).
REF_FINAL = re.compile(r"\s+\[[^\]\s]+\]\s*$")


def registrar_envio(b):
    inp = b.get("input") or {}
    a_quien = REF_FINAL.sub("", str(inp.get("to") or "").strip())
    pos = pos_envio.get(b.get("id"))
    if a_quien not in SUPERVISOR or pos is None or b.get("id") not in envio_ok \
            or not isinstance(inp.get("message"), str):
        return
    if not any(p > pos and (de in RESPONDE or (not SUP_DIR and nom in RESPONDE))
               for p, de, nom in respuestas_peer):
        return
    envios_respondidos.add(b.get("id"))
    preguntas.append(b.get("id"))
    enc = str(inp.get("summary") or "").strip() or inp["message"].strip().split("\n")[0]
    n = max(1, len(ENUM_CANDIDATO.findall(inp["message"])))
    n_preg[b.get("id")] = n
    encab[b.get("id")] = [enc] * n


def registrar_pregunta(b):
    preguntas.append(b.get("id"))
    # Un modal lleva hasta 4 preguntas y Step 3b pone un candidato por pregunta: se cuentan
    # las preguntas, no los modales (adversario externo de 2.54.0). Uno sin lista cuenta 1.
    inp = b.get("input") or {}
    qs = inp.get("questions")
    n_preg[b.get("id")] = len(qs) if isinstance(qs, list) and qs else 1
    encab[b.get("id")] = [str(q.get("header") or "") for q in qs if isinstance(q, dict)] \
        if isinstance(qs, list) else []


def es_checkpoint(r):
    """La invocacion de /checkpoint-3t: la llamada `Skill` o el comando tecleado. El resumen de una
    compactacion puede copiar la marca del comando: no lo es."""
    if r.get("isCompactSummary"):
        return False
    c = (r.get("message") or {}).get("content")
    if r.get("type") == "user":
        txt = c if isinstance(c, str) else " ".join(
            b.get("text", "") for b in (c or []) if isinstance(b, dict) and b.get("type") == "text")
        return bool(TAG_CHECKPOINT.search(txt))
    if r.get("type") == "assistant" and isinstance(c, list):
        return any(isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "Skill"
                   and str((b.get("input") or {}).get("skill", "")).split(":")[-1] == "checkpoint-3t"
                   for b in c)
    return False


# Un Stop deja en el transcript `system/stop_hook_summary`. Si el hook bloqueo, trae el reason en
# `hookErrors`; si dejo terminar el turno, `hookErrors` va vacio (df696497, lineas 2794 y 2836). Ese
# resumen vacio es la frontera de F2 (2.73.0): «el turno termino y el usuario lo vio».
def stop_final(r):
    return r.get("type") == "system" and r.get("subtype") == "stop_hook_summary" and not r.get("hookErrors")


FRONTERA = max((i for i, r in enumerate(recs) if stop_final(r)), default=-1)
# Indice (en `recs`) del ultimo registro del turno que disparo la revision (F2/H6, 2.73.0).
ult_disparo = -1
idx_cambio = -1        # el ultimo journal-emit / expire-pendientes que cambia pendientes
for _k, r in enumerate(turno):
    msg = r.get("message") or {}
    c = msg.get("content")
    if r.get("type") == "user":
        for b in c if isinstance(c, list) else []:
            if isinstance(b, dict) and b.get("type") == "tool_result":
                rc = b.get("content")
                if isinstance(rc, list):
                    rc = "\n".join(x.get("text", "") for x in rc if isinstance(x, dict))
                resultados[b.get("tool_use_id")] = rc if isinstance(rc, str) else ""
                if b.get("is_error"):
                    con_error.add(b.get("tool_use_id"))
        # `/checkpoint-3t` tecleado como comando: la marca va en el prompt del usuario.
        txt = c if isinstance(c, str) else " ".join(
            b.get("text", "") for b in (c or []) if isinstance(b, dict) and b.get("type") == "text")
        if TAG_CHECKPOINT.search(txt) and not r.get("isCompactSummary"):
            disparo = por_checkpoint = True
            ult_disparo = inicio + _k
        continue
    if r.get("type") != "assistant" or not isinstance(c, list):
        continue
    for b in c:
        if not isinstance(b, dict):
            continue
        if b.get("type") == "text":
            textos.append(b.get("text") or "")
            continue
        if b.get("type") != "tool_use":
            continue
        nombre = b.get("name") or ""
        inp = b.get("input") or {}
        if nombre == "Skill" and str(inp.get("skill", "")).split(":")[-1] == "checkpoint-3t":
            disparo = por_checkpoint = True
            ult_disparo = inicio + _k
        elif nombre == "AskUserQuestion":
            registrar_pregunta(b)
        elif nombre == "SendMessage" and b.get("id") not in n_preg:
            registrar_envio(b)
        elif nombre == "Bash":
            cmd = inp.get("command") or ""
            # Disparo por CAMBIO DE ESTADO (2.33.1, p-c72a33ae7a): un turno que cierra, caduca o
            # bloquea un pendiente que el `## Como retomar` de una ficha de esta sesion cita deja
            # ese snippet viejo. Medido en vivo: tras el checkpoint de 2.33.0 se resolvio
            # `p-477bb60303` y la respuesta no aviso ni reimprimio el snippet, que seguia
            # listandolo en `Sigue abierto`. Ese turno no corria ni el skill ni el script.
            # Se cuentan TODOS los ids del comando, no solo el que sigue a `--id `: argparse acepta
            # `--id=p-…`, y un `ID=p-…; … --id "$ID"` o un bucle esconden el id detras de una
            # variable (adversario, ronda de 2.33.1: las dos formas pasaban en silencio). El coste
            # es un id citado de paso en `--nota`: si una ficha de esta sesion lo cita, el hook
            # pide revisar el snippet — un aviso de mas, nunca uno de menos.
            # Solo los cambios posteriores a la ultima frontera (F2, 2.73.0): un cierre de pendiente de
            # ANTES de un Stop que dejo terminar el turno ya se miro con ese Stop. Sin esto, cerrar
            # despues un pendiente ajeno volvia a revisar el checkpoint entero (revisor de 2.73.0).
            if inicio + _k <= FRONTERA:
                pass
            elif "journal-emit.py" in cmd and re.search(r"--type[\s=]+[\"']?pendiente\.(?:resolve|expire|block)\b", cmd):
                ids_cambiados.update(re.findall(r"\b(p-[0-9a-f]{10})\b", cmd))
                idx_cambio = inicio + _k
            # expire-pendientes.py --apply caduca llamando a journal-emit.py POR DENTRO: ni el
            # script ni los ids aparecen en el comando (2.36.0, p-2dc733a7c3). Los ids salen de la
            # ultima linea que imprime, `EXPIRE ids: …`, leida del tool_result: es salida del
            # script, no prosa. `--revertir` reabre, no cierra. Se mira CADA invocacion por separado
            # (hasta `;`, `&`, `|` o salto de linea): un `--revertir` en el mismo comando no tapa a
            # un `--apply` (adversario de 2.36.0). Antes se unen las lineas continuadas con `\` al
            # final: un `--apply` en la linea siguiente es la misma invocacion (ronda 2).
            n_apply = sum(1 for s in re.findall(r"expire-pendientes\.py[^;&|\n]*",
                                                re.sub(r"\\\r?\n", " ", cmd))
                          if re.search(r"--apply\b", s) and "--revertir" not in s)
            if n_apply and inicio + _k > FRONTERA:
                expiraciones.append((b.get("id"), n_apply))
                idx_cambio = inicio + _k
            if "print-como-retomar" in cmd:
                paso_8b = True
            cmd = sin_pwd(cmd)
            args_retomar = invocaciones_retomar(cmd)
            if not args_retomar:
                continue
            disparo = True
            ult_disparo = inicio + _k
            base = cwd
            m_cd = _RE_CD.search(cmd)
            if m_cd:
                base = resolver(m_cd.group(1).strip("\"'"), cwd) or cwd
            # TODAS las invocaciones del comando, no la primera: dos `print-como-retomar.py` en
            # una sola llamada Bash dejaban la segunda ficha sin revisar (adversario, ronda 2).
            # Solo una ruta sessions/*.md es una ficha (2.63.3, p-bea9639b92): un
            # `sed -i … print-como-retomar.py pendientes_afines.py` tomaba el .py como ficha y le
            # pedia nombrar el `break` de la sesion en `## Bugs fixed`. Desde 2.63.16 solo cuenta la
            # invocacion real del script, no una mencion (invocaciones_retomar, p-1fe14aa592).
            # Una variable asignada en el mismo comando (`OTRA=memory/sessions/x.md; … "$OTRA"`) se
            # expande antes: el estado del shell no pasa de una llamada Bash a otra, asi que la
            # ficha impresa suele estar escrita ahi. Solo si queda sin resolver, o no existe, vale la
            # ficha de la sesion (abajo): con la ficha de OTRA sesion, un triage revisaba la propia
            # (adversario externo de 2.63.31).
            asigna = asignaciones(cmd)
            for a in args_retomar:
                e = expandir(a, asigna, base) if a else a
                f = resolver(e, base) if e else None
                if f and FICHA_RE.search(f) and ("$" not in a or os.path.isfile(f)):
                    fichas.append(f)
                elif a and "$" in a and (f is None or (FICHA_RE.search(f) and not os.path.isfile(f))):
                    con_variable = True
        elif nombre in ("Edit", "MultiEdit", "Write"):
            ruta = inp.get("file_path") or ""
            if not SESION_RE.search(ruta):
                continue
            nuevo = inp.get("new_string") or inp.get("content") or ""
            for e in inp.get("edits") or []:
                nuevo += "\n" + (e.get("new_string") or "")
            if nombre == "Write":
                if "## Como retomar" in nuevo:
                    escritas.append(resolver(ruta, cwd))
            elif any(mk in nuevo for mk in MARCAS_EDIT):
                disparo = True
                ult_disparo = inicio + _k
                fichas.append(resolver(ruta, cwd))

# Si la linea `EXPIRE ids:` no esta (salida cortada con `| tail`, mandada a /dev/null, el script
# murio a mitad, o el tool_result aun no llego) no se sabe que caduco: se asume cualquier id que cite
# una ficha de esta sesion. Un aviso de mas, nunca uno de menos (el mismo criterio de 2.33.1).
# TODAS las lineas, no la primera: un bucle `for d in …; do expire-pendientes.py --apply; done` es
# una invocacion en el texto y varias lineas en la salida (adversario de 2.36.0: leer solo la
# primera dejaba fuera el id citado y el respaldo no entraba). Menos lineas que invocaciones
# `--apply` en el texto = alguna salida se perdio: a ciegas.
for _tid, _n in expiraciones:
    _lineas = re.findall(r"(?m)^EXPIRE ids: (.*)$", resultados.get(_tid) or "")
    for _l in _lineas:
        ids_cambiados.update(re.findall(r"p-[0-9a-f]{10}", _l))
    if len(_lineas) < _n:
        ids_a_ciegas = True

if lam:
    textos.append(lam)
# Se miden TODAS las fichas que el turno cerro, no solo la ultima: con una sola, una ficha
# ajena escrita despues (un backfill en el mismo turno) tapaba la del checkpoint (adversario
# externo, ronda 1). Un Write suelto solo cuenta si nada mas nombro la ficha: es el caso de un
# /checkpoint-3t que se salto Step 8b entero, y entonces vale la ULTIMA escrita (la de Step 2),
# no todas — /backfill-3t escribe decenas.
def seccion(texto, nombre):
    lineas = texto.splitlines()
    for i, l in enumerate(lineas):
        if l.strip().lower() == "## " + nombre.lower():
            fin = next((j for j in range(i + 1, len(lineas)) if lineas[j].startswith("## ")), len(lineas))
            return "\n".join(lineas[i + 1:fin])
    return None


def de_esta_sesion(ruta):
    """Una ficha impresa cuenta solo si su frontmatter trae `session_id:` igual al de esta sesion."""
    if not SID:
        return False
    try:
        cabeza = open(ruta, encoding="utf-8").read(2000)
    except Exception:
        return False
    m = re.search(r"(?m)^session_id:\s*(\S+)\s*$", cabeza)
    return bool(m and m.group(1) == SID)


aviso_estado = ""
if ids_cambiados or ids_a_ciegas:
    candidatas = [resolver(r, cwd) for r in fichas_sesion]
    candidatas += [f for f in (resolver(r, cwd) for r in impresas) if f and de_esta_sesion(f)]
    viejas, ids_viejos = [], set()
    for f in dict.fromkeys(candidatas):
        if not f or not os.path.isfile(f):
            continue
        try:
            sec = seccion(open(f, encoding="utf-8").read(), "Como retomar") or ""
        except Exception:
            continue
        if any(i in sec for i in ids_cambiados) or (ids_a_ciegas and re.search(r"p-[0-9a-f]{10}", sec)):
            viejas.append(f)
            ids_viejos |= {i for i in ids_cambiados if i in sec}
    if viejas and (por_checkpoint or disparo):
        # En un turno de /checkpoint-3t, o si el turno ya disparaba por otra causa: la ficha entra
        # al cierre, como antes de 2.136.0.
        disparo = True
        ult_disparo = max(ult_disparo, idx_cambio)
        fichas.extend(viejas)
    elif viejas and not any(stop_final(r) for r in recs[idx_cambio + 1:]):
        # Fuera de un turno de /checkpoint-3t (2.136.0, d226): un aviso de una linea, sin bloquear ni
        # pedir la revision del cierre. Una vez por cambio: si despues ya hubo un Stop que dejo
        # terminar el turno, calla.
        nombres = ", ".join(os.path.basename(f) for f in dict.fromkeys(viejas))
        ids = ", ".join(sorted(ids_viejos)) or "un pendiente"
        # Se emite al final, solo si nada mas habla: el aviso de trabajo tras el checkpoint (H6)
        # bloquea y tiene prioridad.
        aviso_estado = (f"memoria: {nombres} cita {ids}, que ya cambiaste de estado (cerrado, "
                        "caducado o bloqueado); actualiza su «Como retomar» en tu proximo /checkpoint-3t.")
fichas = [f for f in fichas if f and os.path.isfile(f)]


# 2.135.0 (sesion f4583cc3 de otro proyecto, 2026-12-09): el agente corrio print-como-retomar.py sobre la
# ficha de TRASPASO de otro hilo (`status: traspaso`, la escribio el mismo para migrar el hilo) solo
# para revisarla; este guardia le exigio pegar ese snippet al final del turno con la cabecera
# «Siguiente sesion», el usuario lo leyo como «este agente termino» y cerro la sesion con su fase 5
# abierta. El snippet de una ficha de traspaso, o de una ficha sellada con el `session_id` de OTRA
# sesion, no es el cierre de esta sesion: no se exige pegarlo. Una ficha sin sello sigue contando
# (no se sabe de quien es: un aviso de mas, nunca uno de menos).
def ajena_o_traspaso(ruta):
    try:
        cabeza = open(ruta, encoding="utf-8").read(2000)
    except Exception:
        return False
    fm = re.match(r"---\s*\n([\s\S]*?)\n---", cabeza)
    if not fm:
        return False
    if re.search(r"(?m)^status:\s*['\"]?traspaso['\"]?\s*$", fm.group(1)):
        return True
    m = re.search(r"(?m)^session_id:\s*(\S+)\s*$", fm.group(1))
    return bool(m and SID and m.group(1) != SID)


fichas = [f for f in fichas if not ajena_o_traspaso(f)]
# Step 8b real (p-e1799cd04c): `python3 "$JBIN/print-como-retomar.py" "$SESSION_FILE"`. resolver() no
# expande la variable y, si la ficha se escribio en un turno anterior (Step 2 antes de una respuesta
# del usuario), el turno de Step 8b quedaba sin ficha y el guard entero callaba (el pendiente cita 9
# turnos reales del 2026-09-28 y la sesion 8ef6459e del 2026-09-29, con "$SF"). Vale la ULTIMA ficha que esta sesion escribio o edito, en cualquier turno,
# y solo si su frontmatter lleva el session_id de esta sesion (lo sella Step 5c-bis antes de Step 8):
# un /backfill-3t escribe fichas de otras sesiones. Desde p-47b5252196, si ninguna lleva ese sello vale
# la ultima SIN sello (ninguna linea `session_id:`) que trae `## Como retomar`: Step 5c-bis pudo no
# correr, y /backfill-3t no escribe esa seccion y sella con el id de la sesion de origen. Un sello
# distinto nunca se toma. Va despues de las selladas: una ficha vieja editada mas tarde no tapa la propia.
def sin_sello_con_retomar(ruta):
    try:
        texto = open(ruta, encoding="utf-8").read()
    except Exception:
        return False
    return not re.search(r"(?m)^session_id:", texto[:2000]) and seccion(texto, "Como retomar") is not None


if con_variable:
    _propias = [f for f in (resolver(r, cwd) for r in reversed(fichas_sesion)) if f and os.path.isfile(f)]
    f = next((f for f in _propias if de_esta_sesion(f)), None) \
        or next((f for f in _propias if sin_sello_con_retomar(f) and not ajena_o_traspaso(f)), None)
    if f:
        fichas.append(f)
if not fichas:
    fichas = [f for f in escritas[-1:] if f and os.path.isfile(f) and not ajena_o_traspaso(f)]
# Un /checkpoint-3t sin ficha reconocida: la plantilla manda NO pegar el snippet hasta que este hook
# pida la revision, asi que callar aqui es dejar al usuario sin el. Pasa si el script corre dentro de un
# bucle (`for s in print-como-retomar …; do python3 $J/$s.py $F`) o si un segundo checkpoint actualiza
# la ficha por Bash sin volver a imprimirla (9 de 23 cierres medidos). La ficha se busca por su sello:
# la mas reciente de memory/sessions/ con el `session_id` de esta sesion. Con el placeholder de Step 8
# todavia puesto, o sin cambios desde que empezo el checkpoint, no se toma: va a la mitad (espera a un
# subagente; dos paradas reales asi en la medicion).
def inicio_checkpoint():
    """Epoch del ultimo /checkpoint-3t, o 0 si el registro no trae fecha."""
    for r in reversed(recs):
        if es_checkpoint(r):
            try:
                return datetime.fromisoformat(str(r.get("timestamp")).replace("Z", "+00:00")).timestamp()
            except ValueError:
                return 0
    return 0


def ficha_por_sello():
    if not SID:
        return None
    desde = inicio_checkpoint()
    vistas = []
    for raiz in dict.fromkeys(x for x in (os.environ.get("MEM_PROJ"), cwd) if x):
        carpeta = os.path.join(raiz, "memory", "sessions")
        try:
            nombres = [n for n in os.listdir(carpeta) if n.endswith(".md")]
        except OSError:
            continue
        for n in nombres:
            f = os.path.join(carpeta, n)
            if de_esta_sesion(f):
                vistas.append(f)
        if vistas:
            break
    for f in sorted(vistas, key=os.path.getmtime, reverse=True):
        if os.path.getmtime(f) < desde:
            return None
        try:
            sec = seccion(open(f, encoding="utf-8").read(), "Como retomar")
        except Exception:
            continue
        return f if sec and sec.strip() and "<filled in Step 8>" not in sec else None
    return None


if por_checkpoint and not fichas:
    _f = ficha_por_sello()
    if _f and not ajena_o_traspaso(_f):
        fichas = [_f]
# ---- F2 del plan de hilos (H6, 2.73.0) ----------------------------------------------------------
# (1) Una vez por checkpoint (p-c42ead8e3d, p-66dd0052b6). Un mensaje inyectado (teammate,
# task-notification, supervisor de lookout) no abre turno (INYECTADO), asi que tras el checkpoint
# cada Stop volvia a ver la invocacion en `turno` y pedia la revision otra vez. Si despues del ultimo
# disparo ya hubo un Stop que dejo terminar el turno, ese checkpoint ya se miro: se calla. Vale
# tambien en el Stop reentrante: el de su propio checkpoint no tiene frontera detras del disparo (su
# Stop anterior bloqueo, con hookErrors), pero el reentrante tras OTRO bloqueo posterior (el aviso de
# trabajo de abajo, u otro hook) repetia la queja del checkpoint viejo (revisor de 2.73.0). Un
# transcript sin `stop_hook_summary` (Claude Code viejo) no cambia: no hay frontera que leer.
if disparo and any(stop_final(r) for r in recs[ult_disparo + 1:]):
    disparo = False

# (2) Trabajo despues del checkpoint (H6). En df696497 el guard bloqueo una vez en el checkpoint y
# callo en los 6 cierres de turno siguientes, con cambios en produccion por medio; el usuario tuvo que
# preguntar «¿falta algo de tu checkpoint?». Avisa UNA vez por checkpoint: el primer Stop no
# reentrante con trabajo despues de que el turno del checkpoint termino. Bloquea (no `systemMessage`)
# porque el bloqueo deja rastro en el transcript (`hookErrors` con MARCA_H6) y es lo que hace que el
# siguiente Stop calle; ademas el que tiene que actualizar la ficha es el agente, no el usuario.
#
# QUE ES TRABAJO (medido el 2026-11-30 sobre 284 sesiones de un proyecto del usuario con checkpoint:
# avisaria en 11; con «cualquier Bash» serian 32, casi todas consultas; con solo Edit/Write, 4, y
# df696497 quedaba fuera porque cambio produccion con heredocs de python):
#   - Edit/Write/MultiEdit/NotebookEdit aplicado (tool_result sin is_error) fuera de `memory/`,
#     `.goalspec/`, `.claude/`, el scratchpad y /tmp;
#   - Bash aplicado que cambia algo: rm/mv/cp/mkdir, `sed -i`, git commit/merge/reset… (no `git push`:
#     publica commits; uno hecho tras el checkpoint ya cuenta por su commit), `tee`,
#     una redireccion `>` fuera de los heredocs, un deploy, `gh pr create|merge`, curl con
#     POST/PUT/PATCH/DELETE, o en el codigo de un heredoc `open(…, 'w')`, `write_text(`,
#     `method='PUT'`, `requests.post(`. Un comando que nombra `memory/` o `journal-` es
#     mantenimiento de la memoria y no cuenta.
#   - una herramienta MCP aplicada que escribe (2.99.0, p-7dfbd3f709): en d5707bc3 siete
#     `chatbase_update_source` cambiaron produccion y el aviso salio solo por un Bash de backup. Se
#     lee el nombre de la herramienta (lo que va tras `mcp__<servidor>__`), partido en palabras por
#     `_`, `-`, `.` y camelCase: decide el PRIMER verbo conocido. Si es de lectura (get, list,
#     search…) no cuenta; si es de escritura (update, create, delete, send…) cuenta. Sin verbo
#     conocido, cuenta `execute_workflow` (correr un flujo) o una entrada con `method: POST|PUT|
#     PATCH|DELETE` que no va a GraphQL (opcion B); si no, no cuenta (`chatbase_chat`). El nombre del
#     servidor no se lee.
# Limites declarados: un script que escribe sin esas formas (un `python3 aplicar.py`) no cuenta; una
# redireccion a un archivo del scratchpad nombrado con variable si cuenta (un aviso de mas).
MARCA_H6 = "3t-aviso-trabajo-posterior"  # unica: «trabajo-tras-checkpoint» ya sale en la plantilla del checkpoint
# La memoria del plugin (no cualquier carpeta `memory`), .goalspec/, el scratchpad, /tmp y el `.claude`
# de la HOME (transcripts, plugins). El `.claude/` de un proyecto si cuenta: ahi hay scripts.
_EXCL_RUTA = re.compile(
    r"(?:^|[/\\])memory[/\\](?:_[^/\\]*|MEMORY\.md|sessions|pendientes|learnings|plans|research|journal|comms|archive)\b"
    r"|(?:^|[/\\])(?:\.goalspec|scratchpad)(?:[/\\]|$)|^(?:/private)?/tmp/")
_HOME_CLAUDE = os.path.join(os.path.expanduser("~"), ".claude") + os.sep
# Quita el CUERPO del heredoc y deja la linea de apertura: `cat <<'EOF' > src/x.js` o
# `python3 - <<'PY' | tee f` llevan ahi su redireccion (df696497, lineas 3081 y 3089).
_HEREDOC = re.compile(r"(<<-?\s*(['\"]?)(\w+)\2[^\n]*\n).*?^[ \t]*\3[ \t]*$", re.S | re.M)
# Cadenas entre comillas: un `>` de SQL, de awk o de jq no es una redireccion.
_COMILLAS = re.compile(r"'[^'\n]*'|\"(?:[^\"\\\n]|\\.)*\"")
_MENSAJE_GIT = re.compile(r"(?:-[am]+|--message)[\s=]+(?:'[^']*'|\"(?:[^\"\\]|\\.)*\")")
_CAMBIO_SHELL = re.compile(
    r"(?:^|[;&|(]\s*|\b(?:do|then|sudo|xargs)\s+)(?:rm|mv|cp|mkdir|rmdir|ln|truncate|touch|chmod|chown)\s"
    r"|\bsed\s+(?:-[A-Za-z]+\s+)*-i"
    r"|\bgit\s+(?:-C\s+\S+\s+)?(?:commit|merge|rebase|reset|tag|am|cherry-pick|revert|rm|mv|restore|apply)\b"
    r"|\btee\b"
    r"|(?<![0-9&>=<-])>>?\s*(?!/dev/null|&|\s*[\"']?(?:/private)?/tmp/)[^\s>&|;]"
    r"|-X\s*[\"']?(?:POST|PUT|PATCH|DELETE)\b|--request[\s=]+[\"']?(?:POST|PUT|PATCH|DELETE)\b"
    r"|\b(?:wrangler|vercel|netlify|flyctl|fly|firebase|serverless|sam)\s+(?:\w+\s+)?deploy\b"
    r"|\bgh\s+(?:pr\s+(?:create|merge|close|edit)|release\s+create|api\s+.*(?:-f|-F|--method|-X)\s)"
    r"|\b(?:npm|pnpm|yarn)\s+(?:publish|install|i|add)\b|\bpip3?\s+install\b"
    r"|\bgit\s+(?:-C\s+\S+\s+)?(?:pull|stash|checkout\s+-b|switch\s+-c|branch\s+-[dDm])\b"
    r"|\bcurl\b[^\n|;&]*\s(?:-d|--data(?:-\w+)?|-F|--form|-T)\s"
    r"|\b(?:scp|rsync)\s",
    re.M)
_CAMBIO_CODIGO = re.compile(
    r"open\([^)\n]*,\s*['\"][wax]|\.write_(?:text|bytes)\(|method\s*=\s*['\"](?:POST|PUT|PATCH|DELETE)"
    r"|requests\.(?:post|put|patch|delete)\(|\bos\.(?:remove|rename|replace|unlink)\(|shutil\.(?:move|copy\w*|rmtree)\("
    # Tambien dentro de comillas (un ssh, un psql -c, un wrangler --command): SQL que escribe en
    # mayusculas y servicios que se reinician o despliegan.
    r"|\b(?:UPDATE\s+\S+\s+SET|INSERT\s+INTO|DELETE\s+FROM|ALTER\s+TABLE|DROP\s+(?:TABLE|INDEX|VIEW)|CREATE\s+(?:TABLE|INDEX|VIEW))\b"
    r"|\bsystemctl\s+(?:restart|start|stop|reload|enable|disable)\b|\bkubectl\s+(?:apply|delete|patch|rollout|scale)\b"
    r"|\bdocker\s+(?:compose\s+(?:up|down|restart)|run|restart|rm|stop|start)\b")


_MCP_LECTURA = frozenset(
    "get list search read query fetch find describe check count view show lookup inspect "
    "preview estimate simulate validate whoami status stats".split())
_MCP_ESCRITURA = frozenset(
    "add append apply archive assign cancel clear create delete deploy disable drop duplicate edit "
    "enable forward import insert label mark merge move patch pin post publish purge push put "
    "register remove rename replace reply reset restore revoke save send set share submit trash "
    "unlabel unpin unshare untrash update upload upsert write".split())


# Opcion B (2.99.0): una herramienta generica sin verbo conocido (`execute` de una API, un `exec`) se
# lee por su entrada: escribe si trae `method: POST|PUT|PATCH|DELETE` y esa peticion no va a GraphQL
# (en la API de Cloudflare la lectura de analitica es un POST a /graphql). Medido el 2026-12-07 en
# transcripciones reales: ~400 `execute`, ~25 % escriben; el resto son GET o POST a GraphQL.
_MCP_METODO = re.compile(r"""\bmethod["']?\s*[:=]\s*["'`](POST|PUT|PATCH|DELETE)["'`]""", re.I)
# Herramientas sin verbo de escritura que siempre cambian algo: correr un flujo de n8n.
_MCP_SIEMPRE = frozenset({"execute_workflow"})


def _textos(v):
    """Los textos de la entrada tal cual: `json.dumps` escaparia las comillas (`\\"POST\\"`)."""
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for k, x in v.items():
            # El metodo como clave (`{"method": "POST"}`, revisor externo r2): se lee como en un texto.
            if isinstance(k, str) and k.lower() == "method" and isinstance(x, str):
                yield f'method: "{x}"'
            else:
                yield from _textos(x)
    elif isinstance(v, (list, tuple)):
        for x in v:
            yield from _textos(x)


def _mcp_escribe(nombre, inp=None):
    partes = nombre.split("__", 2)
    if len(partes) < 3 or partes[0] != "mcp":
        return False
    for p in re.split(r"[_\-.]+|(?<=[a-z0-9])(?=[A-Z])", partes[2]):
        p = p.lower()
        if p in _MCP_LECTURA:
            return False
        if p in _MCP_ESCRITURA:
            return True
    if partes[2].lower() in _MCP_SIEMPRE:
        return True
    texto = "\n".join(_textos(inp))
    for m in _MCP_METODO.finditer(texto):
        if "graphql" not in texto[max(0, m.start() - 120):m.end() + 120].lower():
            return True
    return False


def es_trabajo(nombre, inp):
    if nombre in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        ruta = str(inp.get("file_path") or inp.get("notebook_path") or "")
        return bool(ruta) and not _EXCL_RUTA.search(ruta) and not ruta.startswith(_HOME_CLAUDE)
    if nombre == "Bash":
        cmd = str(inp.get("command") or "")
        # Mantenimiento de la memoria: invoca journal-emit/compact, o nombra `memory/` fuera del
        # mensaje de un commit (un `git commit -m 'arregla journal-compact'` si es trabajo).
        sin_msg = _MENSAJE_GIT.sub(" ", cmd)
        if re.search(r"journal-(?:emit|compact)\.py|(?:^|[\s/\"'=])memory/", sin_msg):
            return False
        # Una cadena entre comillas que empieza por /tmp conserva el prefijo: la redireccion a
        # `"/tmp/x"` sigue fuera (revisor de 2.73.0, ronda 2).
        shell = _COMILLAS.sub(lambda m: "/tmp/x" if re.match(r"['\"](?:/private)?/tmp/", m.group(0)) else "''",
                              _HEREDOC.sub(lambda m: m.group(1), cmd))
        return bool(_CAMBIO_SHELL.search(shell) or _CAMBIO_CODIGO.search(cmd))
    return _mcp_escribe(nombre, inp)


def _avisado(r):
    if r.get("type") == "system" and r.get("subtype") == "stop_hook_summary":
        return any(MARCA_H6 in str(e) for e in (r.get("hookErrors") or []))
    if r.get("type") == "user" and r.get("isMeta"):
        c = (r.get("message") or {}).get("content")
        txt = c if isinstance(c, str) else " ".join(
            b.get("text", "") for b in (c or []) if isinstance(b, dict) and b.get("type") == "text")
        # Solo el bloqueo propio (`Stop hook feedback: …`): la expansion del skill es `isMeta` y puede
        # citar cualquier texto (en df696497 la plantilla llevaba la marca vieja y el aviso no salia).
        return txt.lstrip().startswith("Stop hook feedback") and MARCA_H6 in txt
    return False


def aviso_trabajo_posterior():
    cks = [i for i, r in enumerate(recs) if es_checkpoint(r)]
    if not cks:
        return
    ck = cks[-1]
    cierre = next((i for i in range(ck + 1, len(recs)) if stop_final(recs[i])), None)
    if cierre is None or any(_avisado(r) for r in recs[ck + 1:]):
        return
    usos, fallidos = {}, set()
    for r in recs[cierre + 1:]:
        c = (r.get("message") or {}).get("content")
        for b in c if isinstance(c, list) else []:
            if not isinstance(b, dict):
                continue
            if b.get("type") == "tool_use" and r.get("type") == "assistant":
                usos[b.get("id")] = (b.get("name") or "", b.get("input") or {})
            elif b.get("type") == "tool_result" and b.get("is_error"):
                fallidos.add(b.get("tool_use_id"))
    # Solo con tool_result sin error (regla de F1): un tool_use rechazado o fallido no cambio nada. Uno
    # sin tool_result aun (el ultimo del turno) tampoco cuenta.
    con_result = set()
    for r in recs[cierre + 1:]:
        c = (r.get("message") or {}).get("content")
        for b in c if isinstance(c, list) else []:
            if isinstance(b, dict) and b.get("type") == "tool_result":
                con_result.add(b.get("tool_use_id"))
    # La ficha ya actualizada tapa el trabajo anterior: solo cuenta el trabajo posterior a la ULTIMA
    # escritura aplicada de una ficha (Edit/Write a memory/sessions/) o reimpresion del snippet. Sin
    # esto, un agente que anota el trabajo por su cuenta recibia el aviso en el Stop siguiente.
    aplicados = [tid for tid in usos if tid in con_result and tid not in fallidos]
    ultima_ficha = max((k for k, tid in enumerate(aplicados)
                        if (usos[tid][0] in ("Edit", "Write", "MultiEdit")
                            and SESION_RE_G.search(str(usos[tid][1].get("file_path") or "")))
                        or (usos[tid][0] == "Bash" and invocaciones_retomar(str(usos[tid][1].get("command") or "")))),
                       default=-1)
    hecho = [usos[tid][0] for tid in aplicados[ultima_ficha + 1:] if es_trabajo(*usos[tid])]
    if not hecho:
        return
    propias = [f for f in (resolver(x, cwd) for x in reversed(fichas_sesion)) if f and os.path.isfile(f)]
    ficha = next((f for f in propias if de_esta_sesion(f)), None) or (propias[0] if propias else None)
    nombre = f"`{os.path.basename(ficha)}`" if ficha else "la ficha de esta sesion"
    reason = ("3-tier-memory: hubo trabajo despues del checkpoint (" + ", ".join(dict.fromkeys(hecho))
              + ") y " + nombre + " puede no recogerlo [" + MARCA_H6 + "]. AHORA no actualices la ficha "
              "ni corras /checkpoint-3t: en esta continuacion el guard ya no puede revisar ese cierre. "
              "Di al usuario en una linea que el trabajo posterior falta en la ficha (o por que no hace "
              "falta) y sigue. Cuando cierres ese trabajo, en un turno propio, actualizala con "
              "/checkpoint-3t o editando `## Cambios realizados`, `## Bugs fixed` y `## Como retomar`. "
              "Este aviso sale una sola vez por checkpoint.")
    print(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False))
    return True


if not disparo or not fichas:
    hablo = False
    if not reentrante and not disparo:
        hablo = bool(aviso_trabajo_posterior())
    elif not reentrante and por_checkpoint and paso_8b:
        # Step 8b corrio y ni el comando ni el sello dicen que ficha es: se avisa una vez.
        print(json.dumps({"decision": "block", "reason":
                          "checkpoint-3t: no encuentro la ficha de esta sesion, asi que no puedo revisar el "
                          "cierre y el snippet no esta pegado. Corre `python3 \"" + BIN + "/print-como-retomar.py\" "
                          "--cierre <ruta absoluta de tu ficha>`, sin variables ni bucles, y pega su salida tal cual "
                          "como lo ultimo de tu respuesta."}, ensure_ascii=False))
        hablo = True
    if aviso_estado and not hablo:
        print(json.dumps({"systemMessage": aviso_estado}, ensure_ascii=False))
    sys.exit(0)
fichas = list(dict.fromkeys(fichas))


def plano(s):
    return " ".join(s.split())


visto = plano("\n".join(textos))


def falta(lineas, base=None):
    base = visto if base is None else base
    return [l for l in lineas if plano(l) and plano(l) not in base]


problemas = []
# Desde 2.42.0: commits de la sesion en la ficha (chequeo 5) y la revision cerrada del cierre.
DESDE_REVISION = "2026-09-30"
pedir_revision = False
REVISION_CABECERA = "REVISION DEL CIERRE:"
# El cierre al FINAL (2.43.0). Con la revision de 2.42.0 el snippet, el calendario y el prompt
# opcional salian en el primer cierre y la respuesta a la revision caia debajo: medido en los 4
# cierres reales con revision (2026-09-30), en 2 el snippet quedo enterrado bajo 2.400-4.300
# caracteres y en 1 el agente lo repitio. En un turno de /checkpoint-3t que va a pedir la revision,
# el primer cierre ya no los exige: la revision pide pegarlos como ultimo bloque, y el cierre
# reentrante los mide solo en el texto posterior a `REVISION DEL CIERRE:`.
cierre_final = []   # lo que la revision pide pegar al final (primer cierre)
anexo = []          # lo que falto al final, para mostrarselo al usuario (cierre reentrante)
fence_extra = 0     # lineas de fence fuera del snippet en un cierre por lo demas completo (2.68.1)
# Avisos `snippet.marco` del audit (2.60.0): POR-DISENO, no bloquean por si solos. Viajan dentro de
# la revision del cierre, que ya bloquea una vez, para que el agente rehaga el `Proximo paso` o diga
# por que se queda. Sin esto nadie los leia: Step 8 escribe el snippet despues de Step 7a.
avisos_marco = []
# Avisos `snippet.ninguno_bloqueo` (2.62.11): `Ninguno` con un pendiente `_bloqueado` en la ficha.
# Mismo camino que snippet.marco: viajan en la revision, que bloquea una vez, con la pregunta de si
# el bloqueo espera a alguien que no es el usuario (caso real: proyecto-vps, p-9a2f3e5c68).
avisos_bloqueo = []
# Avisos `snippet.paso_compartido` (2.63.22): otra ficha de hoy ya deja el mismo `Proximo paso`.
# Mismo camino: viajan en la revision y no suman un rechazo (decision del usuario, d267; caso real:
# otro proyecto, 2026-10-20, dos cierres con 23 s de diferencia sobre el mismo `p-…`).
avisos_compartido = []
# Avisos `paso_no_trabajado` y `paso_otra_ventana` (2.63.43): el paso no es
# trabajo de esta sesion, o otra ventana corre comandos con el. Mismo camino, sin rechazo (d414;
# auditoria de 101 fichas del 2026-10-22, caso real: una ficha de otro proyecto). Desde 2.70.0
# paso_no_trabajado y paso_otra_ventana son SALTADO en fichas desde 2026-11-11 y entran como
# problema (rechazo); aqui solo llegan los de fichas anteriores. `snippet.titulo_paso` se retiro en
# 2.79.0: lo sustituye `snippet.tarea_principal`, que es SALTADO y entra como problema.
avisos_ajeno = []
avisos_pendiente = []  # 2.64.0: lineas ⚠ del 🔔 (print-pendiente-opcional.py)
avisos_hilo = []       # 2.64.0: plan/handoff/ficha editado con pendientes sin reconciliar
avisos_prosa = []      # 2.64.0: el texto del turno termina en una pregunta en prosa
presentes = []      # (orden, lineas, texto) de cada bloque del cierre, para medir orden y cola
# Texto tolerado DESPUES del ultimo bloque del cierre: los separadores `───` que imprimen los
# scripts y una linea corta. Mas que eso ya empuja el cierre hacia arriba (adversario de 2.43.0:
# el cierre duplicado y seguido de mas texto pasaba sin aviso).
COLA_MAX = 300
# Capas y emojis del cierre (2.44.0, reglas del usuario del 2026-10-01): cada bloque abre con su emoji
# (🔁 snippet, 🔔/➕ pendiente, 🗓️ calendario) y el snippet va en un fence. Desde este corte el hook
# exige tambien esas cabeceras; en una ficha anterior, la respuesta se escribio con el formato viejo
# y solo se exige el contenido (las cabeceras se quitan y el `🔁 ` delante de la linea del caso 5).
CORTE_CAPAS = "2026-10-01"
EMOJIS = ("🔁", "🔔", "➕", "🗓️", "📋", "↪️")


def pregunta_final(texto):
    """La ultima linea de prosa de `texto` si es una pregunta con `¿…?`; si no, "".
    2.64.0 (incidente real de otro proyecto, 2026-10-24): el mensaje cerro con '¿Cierro p-…?' y
    nadie la contesta: una decision colgada en prosa es un dead handoff. Se mira el texto ANTES de
    los bloques del cierre (🔁 🔔 ➕ 🗓️), fuera de fences, y solo el ultimo parrafo. Es una
    heuristica sobre prosa, no sobre pendientes (regla 216): un `¿…?` citado o retorico da un
    aviso de mas, nunca un bloqueo."""
    sin_fences = re.sub(r"```.*?```", "", texto, flags=re.S)
    lineas = []
    for l in sin_fences.splitlines():
        if any(l.startswith(e) for e in EMOJIS):
            break
        lineas.append(l)
    parrafos = [p.strip() for p in "\n".join(lineas).split("\n\n") if p.strip()]
    if not parrafos:
        return ""
    ult = re.sub(r"[\s*_`>]+$", "", parrafos[-1].splitlines()[-1])
    return ult if ult.endswith("?") and "¿" in ult else ""


SIN_SALIDA = "\0sin-tiempo"  # el script no termino en el plazo: no se sabe si imprime algo


def exigidas(salida, nueva):
    """Las lineas de la salida de un script que la respuesta tiene que traer."""
    out = []
    for l in salida.splitlines():
        if not l.strip() or l.startswith("───") or l.startswith(("Copia y pega esto", "Si tienes tiempo")):
            continue
        if l.startswith("⚠"):
            continue  # aviso informativo (2.64.0): depende del transcript; no se exige pegarlo
        if not nueva:
            if re.fullmatch(r"\s*`{3,}\s*", l):
                continue
            e = next((e for e in EMOJIS if l.startswith(e)), None)
            if e:
                l = l[len(e):].strip()
                if l.endswith(":"):
                    continue
        out.append(l)
    return out
# La cabecera de la revision cuenta solo al INICIO de una linea (admite marcas de markdown delante).
# Con `rfind` sobre todo el texto, la frase citada dentro de un bloque del cierre (el prompt de un
# recordatorio que dice "tras REVISION DEL CIERRE: vienen...") pasaba por la cabecera y el cierre
# entero quedaba "antes de la revision" (adversario externo de 2.44.0, sobre una ficha real).
CABECERA_RE = re.compile(r"(?m)^[ \t#>*_]*" + re.escape(REVISION_CABECERA))


def inicio_revision(t):
    ms = list(CABECERA_RE.finditer(t))
    return ms[-1].start() if ms else -1


cierre_nuevo = False  # alguna ficha del turno es del corte de capas y va en el cierre diferido
_todo = "\n".join(textos)
_j = inicio_revision(_todo)
visto_tras_revision = plano(_todo[_j:]) if _j >= 0 else ""


# `[main 83e6926] asunto` o `[main (root-commit) 83e6926] asunto`: la primera linea de `git commit`.
COMMIT_OUT = re.compile(r"(?m)^\[[^\]\n]*?([0-9a-f]{7,40})\] (.*)$")


def commits_de_la_sesion():
    """(hash, asunto) de cada `git commit` de ESTA sesion entre el checkpoint anterior (el que cerro
    la ficha previa) y la invocacion de ESTE checkpoint. Lo posterior a la invocacion queda fuera:
    ahi va el commit de memoria de Step 6, una referencia adelantada por diseno, se llame como se
    llame (adversario de 2.42.0: filtrar por el asunto `checkpoint:` marcaba un Step 6 con otro
    mensaje). Solo los que siguen en la historia de HEAD del directorio de la sesion: un commit
    reescrito por `--amend` o por un rebase, o hecho en otro repositorio, no se exige. Limites
    declarados: los de otro repositorio no se miran, y un `git commit -q` (o una salida sin la linea
    `[rama hash] asunto`) no deja hash que medir. Sin git, lista vacia."""
    # Una invocacion puede dejar DOS marcas (la etiqueta del comando tecleado y la llamada `Skill`):
    # el checkpoint actual empieza en la PRIMERA marca del turno y el anterior termina en la ultima
    # marca antes del turno (adversario de 2.42.0, ronda 2: con las dos marcas, un commit anterior a
    # la etiqueta quedaba fuera de la ventana).
    cks = [i for i, r in enumerate(recs) if es_checkpoint(r)]
    actual = [i for i in cks if i >= inicio]
    if not actual:
        return []
    previos = [i for i in cks if i < inicio]
    desde = previos[-1] if previos else -1
    cmds, vistos = {}, []
    for r in recs[desde + 1:actual[0]]:
        for b in (r.get("message") or {}).get("content") or []:
            if not isinstance(b, dict):
                continue
            if b.get("type") == "tool_use" and b.get("name") == "Bash":
                cmd = (b.get("input") or {}).get("command") or ""
                if re.search(r"\bgit\b[^\n]*\bcommit\b", cmd):
                    cmds[b.get("id")] = cmd
            elif b.get("type") == "tool_result" and b.get("tool_use_id") in cmds:
                for m in COMMIT_OUT.finditer(_texto_resultado(b)):
                    vistos.append((m.group(1), m.group(2)))
    out = []
    for h, asunto in dict.fromkeys(vistos):
        try:
            rc = subprocess.run(["git", "-C", cwd, "merge-base", "--is-ancestor", h, "HEAD"],
                                capture_output=True, timeout=10).returncode
        except Exception:
            return []
        if rc == 0:
            out.append((h, asunto))
    return out


def revisar(ficha):
    try:
        texto = open(ficha, encoding="utf-8").read()
    except Exception:
        return
    pref = f"[{os.path.basename(ficha)}] " if len(fichas) > 1 else ""
    m_fecha = re.search(r"^date:\s*(\d{4}-\d{2}-\d{2})\s*$", texto, re.M)
    # Turno de /checkpoint-3t con revision: el cierre (snippet, 8e, calendario) va AL FINAL.
    diferido = bool(por_checkpoint and m_fecha and m_fecha.group(1) >= DESDE_REVISION)
    nueva = bool(m_fecha and m_fecha.group(1) >= CORTE_CAPAS)
    global cierre_nuevo
    cierre_nuevo = cierre_nuevo or (nueva and diferido)
    base = visto_tras_revision if (diferido and reentrante) else visto
    donde = "despues de tu revision del cierre" if diferido else "en tu respuesta"

    # Un script sin tiempo (`SIN_SALIDA`): el primer cierre diferido pide su comando igual (el agente
    # lo corre sin este plazo); en los demas no hay con que comparar y no se reclama nada.
    pide_igual = diferido and not reentrante

    def lineas_de(salida):
        if salida == SIN_SALIDA:
            return [SIN_SALIDA] if pide_igual else []
        return exigidas(salida, nueva)

    def reclamar(etiqueta, lineas, texto_original, orden):
        """Lo que falta: en el primer cierre diferido se pide al final; si no, es un problema, y en
        el reentrante diferido ademas se guarda para ensenarselo al usuario."""
        if diferido and not reentrante:
            cierre_final.append((orden, etiqueta))
            return
        if diferido:
            presentes.append((orden, lineas, texto_original))
        n = len(falta(lineas, base))
        problemas.append(pref + f"{etiqueta[0].upper()}{etiqueta[1:]} no esta {donde} ({n} de "
                         f"{len(lineas)} lineas faltan).")
        if diferido:
            anexo.append((orden, texto_original.strip("\n")))

    # 1. El snippet: lo que print-como-retomar.py imprime HOY desde la ficha (la unica fuente de verdad).
    sec = seccion(texto, "Como retomar")
    if sec is not None and "<filled in Step 8>" in sec:
        problemas.append(pref + "`## Como retomar` de la ficha sigue con su placeholder: Step 8 no corrio.")
    elif sec is not None:
        try:
            # Mismo modo que el agente: en un turno de /checkpoint-3t, Step 8b corre con `--cierre`
            # (cabecera «🔁 Siguiente sesion»); fuera de el, sin modo (cabecera de consulta).
            r = correr([sys.executable, os.path.join(BIN, "print-como-retomar.py")]
                       + (["--cierre"] if por_checkpoint else []) + [ficha], 20)
            salida = r.stdout if r.returncode == 0 else ""
        except subprocess.TimeoutExpired:
            salida = SIN_SALIDA
        except Exception:
            salida = ""
        esperado = lineas_de(salida)
        _modo = "--cierre " if por_checkpoint else ""
        cmd = f"`python3 \"{BIN}/print-como-retomar.py\" {_modo}\"{ficha}\"`"
        if esperado and (diferido and not reentrante):
            reclamar(f"la salida de {cmd}", esperado, salida, 1)
        elif esperado and diferido and reentrante and not falta(esperado, base):
            presentes.append((1, esperado, salida))
        elif esperado and falta(esperado, base):
            if diferido:
                reclamar("el snippet `Como retomar`", esperado, salida, 1)
            else:
                n = len(falta(esperado))
                problemas.append(pref +
                    f"El snippet `Como retomar` no esta en tu respuesta ({n} de {len(esperado)} lineas "
                    "faltan). Solo lo viste tu en la salida de una herramienta. Corre "
                    f"`python3 \"$JBIN/print-como-retomar.py\" {_modo}\"{ficha}\"` y pega su salida tal cual.")

    # 1-bis. El bloque de pendiente (Step 8e): lo que print-pendiente-opcional.py imprime AHORA desde
    # `_pendientes.md` — desde 2.44.0, 🔔 el que vence hoy (la capa ➕ se quito en 2.70.0). Se genera
    # en vivo, no se guarda en la ficha, asi que compararlo aqui contra el estado real es lo que evita
    # pegar uno viejo. Solo para fichas desde el corte: una anterior no tenia Step 8e.
    if sec is not None and "<filled in Step 8>" not in sec and m_fecha and m_fecha.group(1) >= "2026-09-23":
        try:
            r = correr([sys.executable, os.path.join(BIN, "print-pendiente-opcional.py"), ficha]
                       + ([] if not tpath else ["--transcript", tpath]), 20)
            salida = r.stdout if r.returncode == 0 else ""
        except subprocess.TimeoutExpired:
            salida = SIN_SALIDA
        except Exception:
            salida = ""
        avisos_pendiente.extend(pref + l.strip() for l in salida.splitlines() if l.startswith("⚠"))
        esperado = lineas_de(salida)
        cmd8e = f"`python3 \"{BIN}/print-pendiente-opcional.py\" \"{ficha}\"`"
        if esperado and (diferido and not reentrante):
            reclamar(f"la salida de {cmd8e}", esperado, salida, 2)
        elif esperado and diferido and falta(esperado, base):
            reclamar("el bloque de pendiente (Step 8e)", esperado, salida, 2)
        elif esperado and diferido:
            presentes.append((2, esperado, salida))
        elif esperado and not diferido and falta(esperado):
            problemas.append(pref +
                f"El bloque de pendiente (Step 8e) no esta en tu respuesta ({len(falta(esperado))} de "
                f"{len(esperado)} lineas faltan). Corre `python3 \"$JBIN/print-pendiente-opcional.py\" "
                f"\"{ficha}\"` y pega su salida tal cual.")

    # 2. Recordatorios de calendario (Step 8c): desde 2.44.0, lo que imprime print-recordatorios.py
    # sobre la ficha — los 2 primeros sin fence y `+N con fecha futura` si hay mas. Antes se
    # comparaba el cuerpo de los bloques de la ficha y el agente los copiaba a mano con su fence.
    # (8d, las recomendaciones de research, ya no van en el cierre desde 2.44.0: cada una sin marcar
    # tiene que citar un pendiente, y checkpoint-audit.py lo mide en `research.recomendaciones`.)
    if seccion(texto, "Recordatorios de calendario"):
        try:
            r = correr([sys.executable, os.path.join(BIN, "print-recordatorios.py"), ficha], 20)
            salida = r.stdout if r.returncode == 0 else ""
        except subprocess.TimeoutExpired:
            salida = SIN_SALIDA
        except Exception:
            salida = ""
        esperado = lineas_de(salida)
        cmd8c = f"`python3 \"{BIN}/print-recordatorios.py\" \"{ficha}\"`"
        if esperado and (diferido and not reentrante):
            reclamar(f"la salida de {cmd8c}", esperado, salida, 3)
        elif esperado and diferido and falta(esperado, base):
            reclamar("los recordatorios de calendario", esperado, salida, 3)
        elif esperado and diferido:
            presentes.append((3, esperado, salida))
        elif esperado and falta(esperado):
            problemas.append(pref +
                f"Los recordatorios de calendario no estan en tu respuesta ({len(falta(esperado))} de "
                f"{len(esperado)} lineas faltan). Corre `python3 \"$JBIN/print-recordatorios.py\" "
                f"\"{ficha}\"` y pega su salida tal cual.")

    # 3. Los checks del snippet sobre la ficha final (Step 7a corrio antes de Step 8). El ultimo
    # veredicto del adversario de TODA la sesion va como argumento: un `break` sin cerrar con
    # `Proximo paso: ninguno` es un defecto hallado en vivo que nadie registro (p-272254efc5).
    memory_dir = os.path.dirname(os.path.dirname(ficha))
    extra = ["--veredicto-adversario", ultimo_veredicto] if ultimo_veredicto else []
    # Step 3b (2.53.0): cuantos AskUserQuestion del turno (y, desde 2.54.1, de los
    # checkpoints anteriores de la sesion) llegaron al usuario: los que volvieron
    # con respuesta, y los que el usuario rechazo (un modal cerrado es una decision: Step 3b lo
    # descarta). Un error con otro texto no llego a nadie (llamada mal formada, sin pantalla) y no
    # cuenta: ahi Step 3b manda `sin confirmar` (adversario de 2.53.0, ronda 3). Tampoco cuenta uno
    # sin tool_result (turno interrumpido). Sin ninguno, una decision `guardado`/`hecho`/`descartado` la
    # tomo el agente. Solo en un turno que corrio /checkpoint-3t.
    if por_checkpoint:
        # Re-checkpoint (p-ea8992fa7e): un segundo /checkpoint-3t que EDITA la ficha deja las
        # decisiones del primero, y esas citan preguntas de SU turno. Contando solo este turno el
        # hook las reclamaba. Se suman las preguntas de todo turno anterior de esta sesion que corrio
        # /checkpoint-3t; las de un turno sin checkpoint siguen sin contar (no son de Step 3b).
        bordes = [i for i, r in enumerate(recs[:inicio]) if es_prompt_real(r)] + [inicio]
        for a_t, b_t in zip([0] + bordes, bordes):
            if a_t >= b_t or not any(es_checkpoint(r) for r in recs[a_t:b_t]):
                continue
            for r in recs[a_t:b_t]:
                for b in (r.get("message") or {}).get("content") or []:
                    if not isinstance(b, dict):
                        continue
                    if r.get("type") == "assistant" and b.get("type") == "tool_use" \
                            and b.get("name") == "AskUserQuestion" and b.get("id") not in n_preg:
                        registrar_pregunta(b)
                    elif r.get("type") == "assistant" and b.get("type") == "tool_use" \
                            and b.get("name") == "SendMessage" and b.get("id") not in n_preg:
                        registrar_envio(b)
                    elif r.get("type") == "user" and b.get("type") == "tool_result" \
                            and b.get("tool_use_id") in n_preg:
                        resultados[b.get("tool_use_id")] = _texto_resultado(b)
                        if b.get("is_error"):
                            con_error.add(b.get("tool_use_id"))
        llegaron = [i for i in preguntas if i in envios_respondidos or i in resultados and
                    (i not in con_error or RECHAZO_USUARIO.search(resultados[i]))]
        respondidas = sum(n_preg.get(i, 1) for i in llegaron)
        extra += ["--preguntas-usuario", str(respondidas)]
        extra += ["--encabezados-usuario",
                  json.dumps([e for i in llegaron for e in encab.get(i, [])], ensure_ascii=False)]
    try:
        r = correr([sys.executable, os.path.join(BIN, "checkpoint-audit.py"), memory_dir,
                    "--session-file", ficha, "--solo-snippet", "--json", "--no-git"] + extra
                   + (["--transcript", tpath] if tpath else []), 60)
        for x in json.loads(r.stdout or "[]"):
            if x.get("estado") == "SALTADO":
                detalle = "; ".join(x.get("lineas") or []) or x.get("detalle", "")
                problemas.append(pref + f"checkpoint-audit.py {x['clave']}: {x['detalle']} — {detalle}")
            elif x.get("clave") == "snippet.marco" and x.get("estado") != "HECHO":
                avisos_marco.extend(pref + l for l in (x.get("lineas") or [x.get("detalle", "")]))
            elif x.get("clave") == "snippet.ninguno_bloqueo" and x.get("estado") != "HECHO":
                avisos_bloqueo.extend(pref + l for l in (x.get("lineas") or [x.get("detalle", "")]))
            elif x.get("clave") == "snippet.paso_compartido" and x.get("estado") != "HECHO":
                avisos_compartido.extend(pref + l for l in (x.get("lineas") or [x.get("detalle", "")]))
            elif x.get("clave") in ("snippet.paso_no_trabajado",
                                    "snippet.paso_otra_ventana") and x.get("estado") != "HECHO":
                avisos_ajeno.extend(pref + x["clave"].split(".")[1] + ": " + l
                                    for l in (x.get("lineas") or [x.get("detalle", "")]))
            elif x.get("clave") == "pendientes.hilo_sin_reconciliar" and x.get("estado") != "HECHO":
                avisos_hilo.extend(pref + l for l in (x.get("lineas") or [x.get("detalle", "")]))
    except Exception:
        pass

    # 4. La salida de Step 7a en la respuesta (2.40.0, p-532174ff63). Hasta 2.39 lo vigilaba
    # `checkpoint-audit-nudge.sh`, un PreToolUse enganchado al commit del checkpoint — y el commit
    # es Step 6, ANTES de Step 7a, que no puede ir antes porque mide ese commit. Medido sobre los
    # transcripts reales de otros proyectos: en 50 de 67 sesiones el primer commit de checkpoint
    # precedia al audit, asi que el aviso saltaba en casi todo checkpoint bien hecho, y ademas
    # avisaba en falso en 41 de 81 commits con una corrida real (el agente armaba la ruta con
    # `JBIN=$(cat ...)`). Aqui se mira al final del turno, cuando el audit ya tuvo que correr, y no
    # se infiere nada del transcript: el hook corre el audit el mismo y exige en la respuesta su
    # linea `resumen:` y la clave de cada paso que HOY sale SALTADO. No compara los numeros del
    # resumen: Step 8 corre despues de 7a y cambia legitimamente los checks del snippet. Solo en un
    # turno que corrio /checkpoint-3t, y solo para fichas desde el corte: una anterior se cerro con
    # el aviso viejo.
    if por_checkpoint and m_fecha and m_fecha.group(1) >= "2026-09-28":
        # Se exige la FORMA de la salida, no subcadenas sueltas: la clave de un SALTADO en una linea
        # `SALTADO  <clave>` y un `saltado=` pegado que no sea menor que los que el audit ve hoy.
        # Con subcadenas bastaba un `resumen: ... saltado=0` escrito a mano y las claves citadas en
        # prosa (adversario de 2.41.0). Limite declarado: no distingue una salida real presentada
        # como "ejemplo" ni una falsificacion linea a linea; esto vigila la omision, como el snippet.
        faltas = []
        m_res = [int(x) for x in re.findall(r"resumen:\s*hecho=\d+\s+parcial=\d+\s+saltado=(\d+)", visto)]
        if not m_res:
            faltas.append("la linea `resumen:`")
        try:
            # Sin CLAUDE_CODE_SESSION_ID (2.72.0): `ficha.session_id` depende de esa variable, y
            # nada garantiza que el hook y el Bash del agente la vean igual. Si el hook la viera y
            # el agente no, pediria en cada cierre un SALTADO que el audit del agente no imprime.
            # Ese hallazgo se ve en la corrida de Step 7a; el hook no lo exige.
            r = correr([sys.executable, os.path.join(BIN, "checkpoint-audit.py"), memory_dir,
                        "--session-file", ficha, "--json", "--no-git"], 60,
                               env={k: v for k, v in os.environ.items()
                                    if k != "CLAUDE_CODE_SESSION_ID"})
            saltados = [x["clave"] for x in json.loads(r.stdout or "[]")
                        if x.get("estado") == "SALTADO" and not x["clave"].startswith("snippet.")]
        except Exception:
            saltados = []
        faltas += [f"`{c}` (SALTADO)" for c in saltados
                   if not re.search(r"SALTADO\s+" + re.escape(c) + r"(?!\S)", visto)]
        if m_res and max(m_res) < len(saltados):
            faltas.append(f"un `resumen:` con saltado>={len(saltados)} (el pegado dice {max(m_res)})")
        if faltas:
            problemas.append(pref +
                "La salida de Step 7a no esta en tu respuesta: falta " + ", ".join(faltas) + ". Corre "
                f"`python3 \"$JBIN/checkpoint-audit.py\" \"{memory_dir}\" --session-file \"{ficha}\" "
                "--repo-root .` y pega su salida tal cual; un SALTADO se arregla o se declara, no se calla.")


    # 5. `## Commits` contra los commits de la sesion (2.42.0). Medido en los cierres que el usuario
    # tuvo que preguntar "¿falto algo?": la ficha listaba 1 de 6 commits, o se paraba en el primero.
    # Se exige el hash (7 caracteres) en cualquier parte de la ficha, no solo en `## Commits`: una
    # ficha que lo cita en `## Cambios realizados` ya lo registra.
    global pedir_revision
    if por_checkpoint and m_fecha and m_fecha.group(1) >= DESDE_REVISION:
        pedir_revision = True
        faltan = [f"`{h[:7]}` {asunto[:70]}" for h, asunto in commits_de_la_sesion()
                  if h[:7] not in texto]
        if faltan:
            problemas.append(pref + "La ficha no nombra " + str(len(faltan)) + " commit(s) de esta "
                             "sesion: " + "; ".join(faltan) + ". Anadelos a `## Commits` (y a "
                             "`## Cambios realizados` si cambian lo que hizo la sesion).")


for _f in fichas:
    revisar(_f)

# Orden, unicidad y cola del cierre (2.43.0, adversario ronda 1). Solo en el cierre reentrante de
# un turno de /checkpoint-3t y solo si todos los bloques estan tras la revision: si falta alguno ya
# hay aviso y anexo. Se mide sobre el texto posterior a `REVISION DEL CIERRE:`: un snippet pegado
# ANTES de la revision (aunque no debia) no cuenta como repeticion, porque pegarlo otra vez al
# final es el unico arreglo posible y lo que importa es que sea lo ultimo.
if reentrante and presentes and not anexo:
    v = visto_tras_revision
    # Se recorre el cierre HACIA ADELANTE, linea a linea y bloque a bloque en su orden, desde el
    # ULTIMO inicio del primer bloque: el fin es donde termina esa lectura, no la ultima aparicion
    # de cada linea (adversario de 2.43.0, ronda 2: con `rfind`, una linea de 8e repetida al final
    # tapaba 500 caracteres de cola). Una linea que no aparece despues de la anterior es desorden.
    bloques = [[plano(l) for l in ls if plano(l)] for _, ls, _ in sorted(presentes, key=lambda x: x[0])]
    bloques = [b for b in bloques if b]
    otros = []
    cursor = v.rfind(bloques[0][0]) if bloques else -1
    for b in bloques:
        for l in b:
            pos = v.find(l, cursor)
            if pos < 0:
                otros.append("no van en el orden snippet, pendiente, calendario")
                break
            cursor = pos + len(l)
        else:
            continue
        break
    snip = [plano(l) for o, ls, _ in presentes if o == 1 for l in ls if plano(l)]
    if snip and v.count(snip[0]) > 1:
        otros.append(f"el snippet sale {v.count(snip[0])} veces despues de la revision")
    if bloques and not otros and len(v) - cursor > COLA_MAX:
        otros.append(f"despues del ultimo bloque siguen {len(v) - cursor} caracteres de texto")
    # Solo el snippet va en color (2.44.0, regla 6 del usuario): desde la ultima cabecera 🔁 tras la
    # revision, los unicos fences permitidos son los dos del snippet (ninguno en el caso 5). Un
    # 🔔 o un 🗓️ envuelto en un fence tambien saldria en color (adversario externo de 2.44.0).
    if cierre_nuevo and not otros:
        crudo = _todo[_j:] if _j >= 0 else ""
        cabs = [m.start() for m in re.finditer(r"(?m)^🔁 ", crudo)]
        if cabs:
            # Tambien dentro de una cita markdown (`> ````): tambien sale en color (adversario
            # externo de 2.44.0, ronda 2).
            fences = len(re.findall(r"(?m)^[ \t>]*(?:`{3,}|~{3,})", crudo[cabs[-1]:]))
            permitidos = 2 if any(o == 1 and "```" in ls for o, ls, _ in presentes) else 0
            if fences > permitidos:
                # Todos los bloques estan, en orden y al final: el cierre ya lo tiene el usuario.
                # Reimprimirlo en el aviso (gris, debajo) entierra el snippet azul que el aviso
                # protege (el usuario, 2026-10-28: el agente envolvia el prompt del 🗓️ en un fence).
                # Una linea, sin anexo (2.68.1).
                fence_extra = fences - permitidos
                problemas.append(f"el cierre esta completo arriba, pero lleva {fence_extra} linea(s) "
                                 "de fence fuera del snippet: solo Retomamos va en color, el "
                                 "pendiente y el calendario van sin fence.")
    if otros:
        problemas.append("El cierre no quedo como lo ultimo y una sola vez: " + "; ".join(otros) + ".")
        anexo = [(o, t.strip("\n")) for o, _, t in presentes]

# La revision cerrada del cierre (2.42.0). Medido en 66 cierres de /checkpoint-3t tras los que
# el usuario pregunto "¿falto algo?": en 62 el MISMO agente, en el MISMO contexto, encontro
# omisiones reales en cuanto se le pregunto; el bloque de autorevision escrito dentro del skill
# (el antiguo Step 7b) se contestaba como tramite. Lo que funcionaba era la pregunta llegando como
# turno nuevo, asi que este hook la hace, una vez, al terminar el turno del checkpoint. Las
# categorias son las que salieron en esos 66 cierres; la lista de lo que NO cuenta es lo que el
# agente confesaba como falla y el skill ordena (el 28 % de lo confesado). "ninguno" es valido en
# cada linea: una lista que empuja a encontrar algo fabrica lo que debe detectar (medido: un
# callejon inventado para llenar la seccion).
REVISION_ITEMS = (
    "Defectos hallados en la sesion (adversario, revisor, test rojo) que no estan en `## Bugs fixed`",
    "Callejones reales (se probo y fallo) que faltan en `## Callejones sin salida`, o uno escrito "
    "que no se probo",
    "Reglas aprendidas que no llegaron a learning (o quedaron solo en otra seccion)",
    "Pendientes: la tabla de reconciliacion de 3a impresa en tu texto y su linea RECONCILIACION al "
    "dia; texto de un pendiente vivo que quedo falso (`pendiente.update`); hallazgos menores o "
    "afirmaciones que no propusiste como candidato en Step 3b",
    "Criterios de cierre que dio el usuario y que no se cumplieron tal como los escribio (dilo, no "
    "los reinterpretes en silencio)",
    "Plan o research que la sesion toco sin `## Estado`, sin su fila al dia o sin upsert",
    "`## Commits` y `## Cambios realizados` contra lo que la sesion hizo, incluido lo posterior al "
    "checkpoint",
    "Avisos de scripts o hooks que viste y no reportaste; pasos que recortaste",
    "El `Proximo paso` del snippet sigue siendo el siguiente paso real",
)
POR_DISENO = ("no publicar los commits (el checkpoint no sube nada); el hash del commit de memoria "
              "como referencia adelantada (lo commitea Step 8f); archivos de otras sesiones sin commitear "
              "(cada sesion commitea lo suyo); el alcance acotado de 3a con su linea RECONCILIACION; "
              "avisos que vienen de otra sesion (`ids_invented`, pendientes ajenos vencidos que no "
              "te toca cerrar); un candidato a learning decidido `ya existe #N` en el paso 0 de "
              "Step 4 (no se emite a proposito); un candidato a pendiente que el usuario "
              "descarto en Step 3b, o que quedo `sin confirmar` sin pantalla; uno que el usuario "
              "eligio `Hacerlo ahora` y quedo `hecho` con su `_verificado:`")


def revision_contestada():
    """El bloque esta en el texto del turno: la cabecera y, despues de ella, una linea por cada
    numero. Mide la FORMA, no el juicio — un bloque de `ninguno` en cada linea lo pasa. Lo que
    fuerza la revision es el turno nuevo, no este chequeo; esto solo avisa al usuario si ni
    siquiera se contesto."""
    resto = "\n".join(textos)
    j = inicio_revision(resto)
    if j < 0:
        return False
    resto = resto[j:]
    for n, etiqueta in enumerate(REVISION_ITEMS, 1):
        m = re.search(rf"(?m)^\s*{n}\.\s*(.*)$", resto)
        if not m:
            return False
        # Una linea que solo repite la etiqueta de la pregunta no es una respuesta (adversario de
        # 2.42.0: pegar las 9 lineas del propio aviso pasaba). Se quita la etiqueta si viene
        # delante y tiene que quedar algo.
        resp = plano(m.group(1).replace("`", ""))
        lab = plano(etiqueta.replace("`", ""))
        if resp.startswith(lab):
            resp = resp[len(lab):].lstrip(" :")
        if not resp:
            return False
    return True


if pedir_revision and reentrante and not revision_contestada():
    problemas.append("No contestaste la revision del cierre (`" + REVISION_CABECERA + "` con sus "
                     + str(len(REVISION_ITEMS)) + " lineas). Preguntale al agente \"¿falto algo de "
                     "tu checkpoint?\" antes de dar el cierre por bueno.")

NOMBRE_AVISO = "3t-revision-cierre-" + (re.sub(r"[^A-Za-z0-9_-]", "-", SID)[:12] or "sin-sesion") + ".md"

def ruta_aviso():
    """(absoluta, relativa al directorio de la sesion) del archivo con el aviso completo (2.59.0).
    Siempre DENTRO del directorio de la sesion (`cwd`): un Read fuera de los directorios de trabajo
    pide permiso, o se niega con `blockReadsOutsideWorkingDirectories` (medido con `claude -p`;
    adversarios de 2.59.0: la primera version lo dejaba junto al transcript, la segunda en el `.git`
    del repo, que queda FUERA cuando la sesion se abrio en una subcarpeta). Si la sesion esta en la
    raiz de un checkout normal va en `.git/`, que git no versiona. Si no (una subcarpeta, o un
    worktree, cuyo git-dir vive fuera), va en el propio `cwd` como `.3t-revision-cierre-<id>.md` y
    el patron se excluye en `info/exclude` (comun a todos los worktrees). Fuera de un repo (o sin
    git instalado) va en el `cwd` con el mismo nombre: no hay commit en que colarse (p-92aa5de144).
    Si git falla por otra cosa (p. ej. `safe.directory`: SI es un repo, pero no se puede excluir el
    archivo), lanza y el aviso vuelve entero."""
    def git(*a):
        return subprocess.run(["git", "-C", cwd, *a], capture_output=True, text=True,
                              timeout=10, check=True, env={**os.environ, "LC_ALL": "C"}).stdout.strip()
    base = os.path.realpath(cwd)
    nombre = NOMBRE_AVISO
    try:
        raiz = os.path.realpath(git("rev-parse", "--show-toplevel"))
    except FileNotFoundError:
        return os.path.join(base, "." + nombre), "." + nombre
    except subprocess.CalledProcessError as e:
        # Solo "no hay repo en ninguna carpeta de arriba". `not a git repository: <ruta>` (un
        # worktree cuyo gitdir ya no existe, o GIT_DIR roto) SI es un repo: respaldo.
        if "not a git repository (or any" not in (e.stderr or ""):
            raise
        return os.path.join(base, "." + nombre), "." + nombre
    gdir = os.path.realpath(git("rev-parse", "--absolute-git-dir"))
    if base == raiz and gdir.startswith(raiz + os.sep):
        return os.path.join(gdir, nombre), os.path.relpath(os.path.join(gdir, nombre), base)
    excl = git("rev-parse", "--git-path", "info/exclude")
    excl = excl if os.path.isabs(excl) else os.path.join(base, excl)
    patron = ".3t-revision-cierre-*.md"   # sin `/`: casa en cualquier carpeta del repo
    try:
        actual = open(excl, encoding="utf-8").read()
    except FileNotFoundError:
        actual = ""
    if patron not in actual.splitlines():
        os.makedirs(os.path.dirname(excl), exist_ok=True)
        with open(excl, "a", encoding="utf-8") as f:
            f.write(("" if not actual or actual.endswith("\n") else "\n") + patron + "\n")
    return os.path.join(base, "." + nombre), "." + nombre


if reentrante and not (pedir_revision and not revision_contestada()):
    # El aviso de 2.59.0 ya se uso (la revision esta contestada, o no se pidio): se borra, para no
    # dejar uno por sesion. Si la revision sigue sin contestar se queda, por si el agente aun lo
    # lee (adversario externo de 2.59.0); el siguiente bloqueo lo reescribe. Tambien el del `cwd`:
    # si se escribio fuera de git y luego hubo `git init`, `ruta_aviso()` ya apunta a `.git/` y el
    # del `cwd` quedaria para siempre, listo para un `git add -A` (adversario externo de 2.60.3).
    for _ruta in (lambda: ruta_aviso()[0], lambda: os.path.join(os.path.realpath(cwd), "." + NOMBRE_AVISO)):
        try:
            os.remove(_ruta())
        except Exception:
            pass

if pedir_revision and not reentrante:
    _q = pregunta_final(lam)
    if _q:
        avisos_prosa.append(_q[-200:])

if not problemas and not (pedir_revision and not reentrante):
    sys.exit(0)

cuerpo = "\n".join(f"- {p}" for p in problemas)
if reentrante and fence_extra and len(problemas) == 1 and not anexo:
    # Solo sobra un fence: una linea, sin anexo, para que el snippet azul siga a la vista (2.68.1).
    msg = "3-tier-memory: " + problemas[0]
    print(json.dumps({"systemMessage": msg}, ensure_ascii=False))
elif reentrante:
    msg = "3-tier-memory: el cierre del checkpoint sigue incompleto tras un aviso:\n" + cuerpo
    if anexo:
        # El agente ya no puede pegarlo (no hay segundo bloqueo): se le ensena al usuario, al final.
        msg += ("\n\nEl cierre no quedo al final de la respuesta. Aqui esta, tal como lo imprimen "
                "los scripts sobre la ficha:\n\n" + "\n\n".join(t for _, t in sorted(anexo, key=lambda x: x[0]) if t))
    print(json.dumps({"systemMessage": msg}, ensure_ascii=False))
else:
    partes = []
    if problemas:
        # «antes de terminar» solo en un turno de /checkpoint-3t: fuera de el, el aviso no cierra la
        # sesion y el agente sigue con su tarea (2.136.0, d226).
        cuando = "antes de terminar" if por_checkpoint else "y luego sigue con tu tarea"
        partes.append("Cierre de /checkpoint-3t incompleto (checkpoint-close-guard.sh). Arreglalo "
                      f"{cuando}; el usuario solo ve tu texto, no la salida de las herramientas:\n"
                      + cuerpo)
    if pedir_revision:
        partes.append(
            "Revision del cierre de /checkpoint-3t (checkpoint-close-guard.sh). Relee la sesion "
            "entera y contesta en tu texto con este bloque. Cada linea lleva `ninguno`, o lo que "
            "falto con una cita del transcript o el comando o la edicion con que ya lo corregiste. "
            "`ninguno` es la respuesta correcta cuando no falta nada: no inventes para llenar. "
            "Corrige ahora lo que puedas; declara lo que no.\n"
            + REVISION_CABECERA + "\n"
            + "\n".join(f"{n}. {t}:" for n, t in enumerate(REVISION_ITEMS, 1))
            + "\nNo cuenta como falta (lo ordena el skill): " + POR_DISENO + ".")
        if sin_tiempo:
            partes.append(
                "Este hook no tuvo tiempo de terminar " + ", ".join(f"`{x}`" for x in dict.fromkeys(sin_tiempo))
                + " (maquina cargada o transcripts muy grandes): lo que ese script revisa quedo sin "
                "revisar. Correlo tu sobre la ficha y arregla lo que salga; dilo en la linea "
                + str(len(REVISION_ITEMS)) + " de la revision.")
        if avisos_marco:
            partes.append(
                "Avisos del marco del `Proximo paso` (checkpoint-audit.py snippet.marco; no bloquean, "
                "son redes de formato y pueden fallar). Para cada uno, rehaz el paso en la ficha y en "
                "el snippet, o di en la linea " + str(len(REVISION_ITEMS)) + " de la revision por que "
                "se queda asi:\n" + "\n".join(f"- {a}" for a in avisos_marco))
        if avisos_bloqueo:
            partes.append(
                "El snippet dice `Ninguno` y la ficha deja pendiente(s) `_bloqueado` "
                "(checkpoint-audit.py snippet.ninguno_bloqueo; no bloquea). ¿El bloqueo espera a "
                "alguien que no es el usuario? Una decision del usuario no es bloqueo: la toma el en "
                "la sesion siguiente, con el agente. Si es eso, desbloquealo (`journal-emit.py --type "
                "pendiente.block --id p-… --desbloquear`) y rehaz el snippet con `Proximo paso: "
                "decidir con el usuario <que> (p-…)`. Si para que se mueva hace falta que el usuario "
                "le pida algo a alguien (2.63.32), preguntale si lo va a pedir el (AskUserQuestion; "
                "en una sesion supervisada, SendMessage al supervisor): si dice que si, desbloquealo "
                "y el paso es `pedirle a <quien> <que> (p-…)`; si ya lo pidio o no le toca, queda "
                "bloqueado con su `_revisar` (sale ese dia en el recordatorio). Si espera a alguien "
                "de fuera, di a quien en la linea " + str(len(REVISION_ITEMS)) + " de la revision:\n"
                + "\n".join(f"- {a}" for a in avisos_bloqueo))
        if avisos_compartido:
            partes.append(
                "Otra sesion de hoy ya deja el mismo `Proximo paso` (checkpoint-audit.py "
                "snippet.paso_compartido; no bloquea). El usuario recibiria dos snippets para un solo "
                "trabajo. Pregunta a esa sesion por SendMessage (ListAgents) si sigue con el paso: si "
                "lo lleva ella, rehaz tu snippet con otro paso o la linea `Lo lleva otra sesión — "
                "<hilo>: <tarea> (<id>) en [[sessions/<ficha>]]`; si lo "
                "tomas tu, dilo en la linea " + str(len(REVISION_ITEMS)) + " de la revision:\n"
                + "\n".join(f"- {a}" for a in avisos_compartido))
        if avisos_ajeno:
            partes.append(
                "El `Proximo paso` puede no ser trabajo de esta sesion (checkpoint-audit.py "
                "paso_no_trabajado / paso_otra_ventana en una ficha anterior "
                "a 2026-11-11; estos no bloquean, leen ids y no trabajo). Quien pegue el snippet hara ese paso: si no es de tu hilo o otra ventana "
                "lo lleva, duplica trabajo. Ligar, desbloquear o marcar un pendiente en el cierre no "
                "lo hace tuyo. Si otra ventana lo nombra, preguntale por SendMessage (ListAgents) si "
                "lo lleva. Rehaz el paso con el siguiente de tu hilo o la linea de estado (`Aparcado "
                "hasta …`, `Esperando a …`, `Lo lleva otra sesión — …`, o `Ninguno — …` si el hilo "
                "quedo cerrado), o di en "
                "la linea " + str(len(REVISION_ITEMS)) + " de la revision por que se queda:\n"
                + "\n".join(f"- {a}" for a in avisos_ajeno))
        if avisos_hilo:
            partes.append(
                "Editaste un plan, handoff o ficha con pendientes abiertos y no actualizaste ninguno, o tu "
                "edicion nombra un pendiente del grupo que no tocaste aunque si tocaste otro "
                "(checkpoint-audit.py pendientes.hilo_sin_reconciliar; no bloquea, cruza por ids). Un "
                "pendiente cuyo hecho ya cambio sigue diciendo lo viejo y mandara a otra sesion a "
                "repetirlo. Relee cada uno: `pendiente.update` si su texto quedo falso, "
                "`pendiente.resolve` si ya se hizo, o di en la linea 4 de la revision por que sigue "
                "cierto:\n" + "\n".join(f"- {a}" for a in avisos_hilo))
        if avisos_prosa:
            partes.append(
                "Tu respuesta termina en una pregunta en prosa (checkpoint-close-guard.sh; no bloquea, "
                "es una heuristica sobre `¿…?`). Nadie la contesta: una decision que nombras y no "
                "preguntas es un dead handoff. Ponla en un AskUserQuestion con una opcion recomendada, "
                "o decide con un default y dilo, o di en la linea " + str(len(REVISION_ITEMS)) +
                " de la revision por que no es una decision del usuario:\n"
                + "\n".join(f"- {a}" for a in avisos_prosa))
        if avisos_pendiente:
            partes.append(
                "El pendiente del 🔔 puede tener el texto viejo (print-pendiente-opcional.py; no "
                "bloquea, lee ids de otras ventanas). Quien lo abra en otra sesion repetiria trabajo "
                "ya hecho. Antes de pegar el 🔔, pregunta a esa ventana por SendMessage (ListAgents) "
                "o mira el estado real; si el texto quedo falso, corrigelo con `pendiente.update` y "
                "di en la linea " + str(len(REVISION_ITEMS)) + " de la revision que hiciste:\n"
                + "\n".join(f"- {a}" for a in avisos_pendiente))
        if cierre_final:
            # Al final y una sola vez: se generan DESPUES de la revision, asi que ya reflejan lo que
            # corregiste en ella, y quedan como lo ultimo que ve el usuario.
            partes.append(
                "Despues del bloque de la revision, termina tu respuesta con el cierre, en este orden, "
                "tal cual lo imprimen, sin resumirlo y sin nada despues. No lo pegues antes de la "
                "revision ni dos veces. No le agregues fences: solo el snippet trae el suyo; el "
                "🔔 y el 🗓️ van sin fence, aunque en la ficha el prompt del evento este dentro de uno "
                "(un fence de mas saca el bloque en color y el aviso lo reclama):\n"
                + "\n".join(f"- {e}" for _, e in sorted(dict.fromkeys(cierre_final), key=lambda x: x[0])))
    completo = "\n\n".join(partes)
    # El aviso completo va a un archivo y el `reason` solo lo senala (2.59.0). Un Stop no tiene
    # campo que separe lo que ve el humano de lo que ve el modelo: `reason` y `additionalContext`
    # salen enteros en la terminal como "Stop hook feedback", y eran ~2.000-2.800 caracteres en
    # cada /checkpoint-3t. El bloqueo se queda en el Stop a proposito: la revision funciona porque
    # llega como turno nuevo (ver arriba, 62 de 66), y entregarla antes, a mitad del turno, es el
    # antiguo Step 7b que se contestaba como tramite. Si no se puede escribir, el aviso entero
    # vuelve a `reason`, como antes: nunca se pierde.
    reason = completo
    try:
        aviso, corto = ruta_aviso()
        with open(aviso, "w", encoding="utf-8") as f:
            f.write(completo)
        n = len(problemas)
        que = [f"{n} problema(s) del cierre"] if n else []
        que += ["la revision del cierre"] if pedir_revision else []
        fin = "antes de terminar." if por_checkpoint else "y luego sigue con tu tarea."
        reason = (f"/checkpoint-3t: falta {' y '.join(que)}. Lee con Read `{aviso}` y haz lo que "
                  f"dice {fin}")
        if len(reason) > 300:
            # Una ruta de proyecto muy larga: la forma relativa a la raiz del repo mantiene el aviso
            # corto (adversario externo de 2.59.0: 469 caracteres con una ruta larga).
            reason = (f"/checkpoint-3t: falta {' y '.join(que)}. Lee con Read `{corto}` (relativa "
                      f"a tu directorio de trabajo) y haz lo que dice {fin}")
    except Exception:
        reason = completo
    print(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False))
sys.exit(0)
PY
exit 0
