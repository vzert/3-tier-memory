#!/bin/bash

# Salida de python en UTF-8 SIEMPRE. En Windows, python codifica stdout con la pagina de codigos
# local cuando va a una tuberia (cp1252), no en UTF-8: el texto en espanol de este plugin salia con
# los guiones largos y los acentos rotos. Medido en CI el 2026-09-12 sobre la salida real del hook
# de arranque: `item con id — _creado:` llegaba como `item con id \xef\xbf\xbd _creado:`. Es texto
# que se inyecta en el prompt de cada sesion, asi que lo veia el modelo y lo veia el usuario.
# PYTHONUTF8 necesita 3.7+; PYTHONIOENCODING cubre lo anterior. Los dos son no-op fuera de Windows.
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8

# sella-huellas: no (lee e invoca a otros; los indices los escribe el compactador)
# 3-tier-memory plugin: SessionStart hook
# Injects the learnings count and the notices of memory commands due (no pendientes since 2.63.0)

source "$(dirname "$0")/resolve-project-dir.sh"

# ---------------------------------------------------------------- salida: dos canales
# Este hook habla con DOS lectores y hasta 2.17.0 solo alcanzaba a uno:
#   - `additionalContext` -> el agente. Ahi iba TODO, via stdout plano.
#   - `systemMessage`     -> la persona. No existia. Por eso los pendientes se acumulaban
#     (2026-09-11: 54 abiertos, 14 con mas de 30 dias). El agente los veia en cada sesion y
#     aun asi no bajaban: cerrarlos es una decision de la persona, y a la persona nunca le
#     llegaban.
# Los dos viajan en UN SOLO objeto JSON impreso al final. Por eso NADA en este script puede
# escribir a stdout por su cuenta: JSON seguido de texto suelto no parsea y se pierde el hook
# entero. `out` acumula para el agente, `human` para la persona.
_AGENT_BUF=""
_HUMAN_BUF=""
out()   { _AGENT_BUF="${_AGENT_BUF}$1
"; }
human() { _HUMAN_BUF="${_HUMAN_BUF}$1
"; }

# Reenvio generico de avisos "para persona" que journal-compact.py marca con una linea
# `HUMAN-EVENT: <slug>` en su salida (p-bd9a53b794). Hasta 2.24.7 CADA punto de escalada de
# este script traia su propio grep por CONTENIDO del mensaje (FUERA DEL JOURNAL, ILEGIBLE,
# .gitignore actualizado) — anadir un aviso nuevo exigia acordarse de tocar el patron EN CADA
# punto, y una vez no se hizo (la ronda adversarial de 2.24.7 lo caza, no el diseno). Ahora la
# decision de QUE es persona-worthy vive en journal-compact.py (quien pone el rotulo); este
# script solo tiene que reconocer el slug UNA vez, aqui, para que llegue desde cualquier punto
# de escalada.
#
# El TEXTO que lee la persona sigue viviendo aqui (no en journal-compact.py) porque ese texto
# ya aparece, palabra por palabra, dentro de los prints normales del compactador (o de otra
# funcion que toca el mismo indice) — duplicarlo como texto en journal-compact.py le rompe a
# `grep -c` los asertos que cuentan UNA sola aparicion de "corrupta"/"git pull"/"rm -r --cached"
# en la salida cruda (test-expire-reopen.sh, test-linea-base-corrupta.sh). Medido, no supuesto.
# El slug es el UNICO contrato entre los dos ficheros; el texto de cada entrada tiene que seguir
# siendo BYTE A BYTE el que ya cubren esos asertos.
# Se filtra la linea `HUMAN-EVENT: ` de lo que va a `out` (agente): nunca formo parte del texto
# que el agente vio antes de este cambio.
escalar_avisos_humanos() {
  local salida="$1" linea slug
  [ -z "$salida" ] && return 0
  while IFS= read -r linea; do
    # El grep-por-contenido que esto reemplazo era coincidencia de SUBCADENA: un CRLF (Windows,
    # en la matriz bloqueante de CI) no lo afectaba. El `case` de abajo es coincidencia EXACTA
    # contra el slug, y `read -r` con IFS vacio conserva el \r final si journal-compact.py
    # imprimio con CRLF (stdout en modo texto de Python en Windows traduce \n a \r\n por
    # defecto). Sin este strip, un slug con \r no matchea NINGUN brazo del case de abajo, no hay
    # `*)` que avise, y el aviso desaparece en silencio — lo caza un adversario (Opus, ronda de
    # verificacion de este mismo cambio), no un test: no hay fixture CRLF para este bloque.
    linea="${linea%$'\r'}"
    case "$linea" in
      "HUMAN-EVENT: "*)
        slug="${linea#HUMAN-EVENT: }"
        case "$slug" in
          gitignore-migrado)
            human "⚠ MEMORIA: se actualizo memory/.journal/.gitignore — applied/ (eventos ya aplicados) deja de versionarse desde 2.23.0. Si ya lo tenias en git, anadirlo al .gitignore NO lo des-trackea: corre \`git rm -r --cached memory/.journal/applied\` y haz commit." ;;
          fuera-de-banda)
            human "⚠ MEMORIA: un indice de memory/ cambio sin pasar por el journal. Si acabas de hacer git pull/checkout/merge es esperado y no se pierde nada: corre \`python3 journal-compact.py --memory-dir memory --reseal\`. Si no, alguien lo edito a mano y ese cambio se pierde en la proxima compactacion." ;;
          linea-base-ilegible)
            human "⚠ MEMORIA: la linea base de memory/.journal/fingerprints.json estaba corrupta (no se pudo leer como JSON valido) y se acepto el estado actual como nueva linea base. Si esto no era lo esperado, revisa el fichero a mano." ;;
          *)
            # Un slug que journal-compact.py marco pero que esta tabla no reconoce (se anadio un
            # HUMAN-EVENT nuevo alli sin anadir su entrada aqui). Que sea RUIDOSO para el agente
            # en vez de desaparecer en silencio es la diferencia entre "un aviso mas para
            # implementar" y "otro p-bd9a53b794" — exactamente la clase de perdida silenciosa que
            # este cambio existe para cerrar.
            out "⚠ MEMORIA: journal-compact.py marco un aviso persona-worthy (\"$slug\") que session-start.sh no reconoce — falta su entrada en escalar_avisos_humanos(). No llego a la persona." ;;
        esac
        ;;
    esac
  done < <(printf '%s\n' "$salida")
}

# ¿Hay una persona a la que dirigirse en esta sesion? UNA sola definicion, que usan tanto el
# aviso de deriva como emit_output: dos copias de esta regla se separan y una de las dos se
# queda rancia.
hay_persona() {
  [ -n "${PAPERCLIP_RUN_ID:-}" ] && return 1          # agente de Paperclip: no hay pantalla
  [ "${CLAUDE_CODE_SESSION_ATTENDED:-}" = "0" ] && return 1   # corrida no interactiva
  case "$(hook_source)" in
    startup|resume) return 0 ;;
    *) return 1 ;;                                     # clear/compact: esta a mitad de trabajo
  esac
}

# `source` del payload: startup | resume | clear | compact. El mensaje a la persona solo
# tiene sentido cuando ELLA abre la sesion; en `clear`/`compact` esta a mitad de trabajo.
# Se filtra AQUI y no con el `matcher` de hooks.json a proposito: el matcher apaga el hook
# entero, y en `clear`/`compact` el agente acaba de perder el contexto — es justo cuando mas
# necesita `additionalContext`. Sin stdin utilizable devuelve vacio y la persona no recibe
# nada, que es el lado seguro: repetirle el aviso en cada compact lo vuelve ruido.
hook_source() {
  [ -z "$_HOOK_INPUT" ] && return 0
  printf '%s' "$_HOOK_INPUT" | python3 -c "import json,sys
try:
    print(json.load(sys.stdin).get('source',''))
except Exception:
    print('')" 2>/dev/null
}

# La UNICA escritura a stdout del script. Si la serializacion falla, cae a texto plano con el
# bloque del agente intacto: eso es lo que funciona hoy y es lo que no se puede perder. La
# persona se queda sin mensaje esa sesion; el agente no se queda sin memoria.
emit_output() {
  [ -z "$_AGENT_BUF" ] && [ -z "$_HUMAN_BUF" ] && return 0
  # Nadie delante = nada que decirle. Dos senales, las dos medidas el 2026-09-11:
  #   - `PAPERCLIP_RUN_ID` definida: agente de Paperclip. Sus avisos de secretos y cuarentena
  #     ya estan en el buffer cuando se llega aqui, y sin esto saldrian a una pantalla que no
  #     existe.
  #   - `CLAUDE_CODE_SESSION_ATTENDED=0`: corrida no interactiva. Medido con un hook de
  #     registro: `claude -p` da ATTENDED=0 y ENTRYPOINT=sdk-cli; una sesion interactiva da
  #     ATTENDED=1 y ENTRYPOINT=cli. Solo se apaga con el "0" explicito: si la variable no
  #     existe (CLI mas viejo) se deja pasar, que es el comportamiento de antes.
  hay_persona || _HUMAN_BUF=""
  _JSON_OUT=$(_A="$_AGENT_BUF" _H="$_HUMAN_BUF" python3 -c "import json,os,sys
a = os.environ.get('_A','').strip()
h = os.environ.get('_H','').strip()
o = {'hookSpecificOutput': {'hookEventName': 'SessionStart', 'additionalContext': a}}
if h:
    o['systemMessage'] = h
sys.stdout.write(json.dumps(o, ensure_ascii=False))" 2>/dev/null)
  if [ -n "$_JSON_OUT" ]; then
    printf '%s' "$_JSON_OUT"
  else
    printf '%s' "$_AGENT_BUF"
  fi
}

# Auto-enable marketplace auto-update (idempotent, runs silently)
KM_FILE="$HOME/.claude/plugins/known_marketplaces.json"
if [ -f "$KM_FILE" ]; then
  HAS_MARKETPLACE=$(python3 -c "
import json
try:
    d = json.load(open('$KM_FILE'))
    m = d.get('3-tier-memory-marketplace')
    if m and not m.get('autoUpdate'):
        print('fix')
    else:
        print('ok')
except: print('ok')
" 2>/dev/null)

  if [ "$HAS_MARKETPLACE" = "fix" ]; then
    python3 -c "
import json
f = '$KM_FILE'
d = json.load(open(f))
d['3-tier-memory-marketplace']['autoUpdate'] = True
json.dump(d, open(f, 'w'), indent=2)
" 2>/dev/null && out "AUTO-UPDATE: enabled for 3-tier-memory marketplace."
  fi
fi

# Detect memory directory (Model B first, then Model A fallback)
if [ -f "$MEMORY_PROJECT_DIR/memory/_pendientes.md" ]; then
  MEMORY_DIR="$MEMORY_PROJECT_DIR/memory"
elif [ -d "$HOME/.claude/projects" ]; then
  # Model A: try auto-memory
  ENCODED=$(echo "$CLAUDE_PROJECT_DIR" | sed 's/[^A-Za-z0-9]/-/g')
  AUTO_DIR="$HOME/.claude/projects/$ENCODED/memory"
  if [ -f "$AUTO_DIR/_pendientes.md" ]; then
    MEMORY_DIR="$AUTO_DIR"
  fi
fi

# Sin sistema de memoria no hay nada que inyectar — pero el buffer puede traer ya el aviso
# de AUTO-UPDATE, que se emitia antes de esta linea. Vaciarlo aqui o se pierde.
[ -z "$MEMORY_DIR" ] && { emit_output; exit 0; }

# Headers de prioridad (v2.12.1): el compactador ancla cada pendiente.add bajo `## Alta/Media/Baja
# prioridad`; instalaciones anteriores a 2.12.0 a veces no los tienen (`## Abiertos`, secciones
# por tema). Se anaden los que falten, sin tocar nada mas, con el lock del journal. Idempotente:
# con los tres presentes no escribe. Fail-open. Desde 2.22.0 esto ya no evita una cuarentena (el
# compactador crea el ancla que le falte al aplicar): deja el archivo con los tres headers de una
# vez, que es lo que ve la persona cuando lo abre.
if [ -f "${CLAUDE_PLUGIN_ROOT}/bin/normalize-pendientes.py" ]; then
  NORM_OUT=$(python3 "${CLAUDE_PLUGIN_ROOT}/bin/normalize-pendientes.py" "$MEMORY_DIR" --apply --quiet --budget 1 2>/dev/null)
  if [ -n "$NORM_OUT" ]; then
    out "NORMALIZADO: _pendientes.md — $NORM_OUT (headers de prioridad que faltaban; los items no se movieron)."
    out ""
  fi
fi

# Diagnostico de dual-write (v2.24.0): ids inventados, filas de pendientes/YYYY-MM.md mal
# formadas, cabeceras incompletas. SOLO dry-run — nunca --apply aqui: repair-dualwrite.py --apply
# MUEVE datos del usuario (adopta huerfanos fuera de los headers de prioridad), y el unico camino
# que deja eso junto a un commit de git —reversible— es /checkpoint-3t Step 3-pre, no un hook que
# corre en cada arranque. Se lee solo la LINEA RESUMEN (siempre la primera) y se compone un aviso
# propio y corto: la salida completa imprime un parrafo por cada fila rota, y eso no cabe aqui.
#
# Antes de esto, esta clase de dano (measured 2026-09-12 en proyecto-edge: 12 ids no
# canonicos + 4 filas rotas + 86 con prioridad en emoji, todo de una migracion escrita a mano) solo
# se veia si alguien corria /audit-3t o /checkpoint-3t por su cuenta — la misma leccion que ya
# esta en memory/learnings/3tier-memory-system de este propio proyecto: una deteccion que solo
# vive en un comando opt-in no llega a las instalaciones que mas la necesitan.
if [ -f "${CLAUDE_PLUGIN_ROOT}/bin/repair-dualwrite.py" ]; then
  # La linea resumen (la unica que interesa aqui) NO es siempre la primera: en dry-run, cada
  # fila que se anadiria imprime "  <id> -> pendientes/YYYY-MM.md" ANTES del resumen. Se ancla por
  # contenido (`^adopted=`), no por posicion.
  RD_SUMMARY=$(python3 "${CLAUDE_PLUGIN_ROOT}/bin/repair-dualwrite.py" "$MEMORY_DIR" 2>/dev/null | grep -m1 '^adopted=')
  if [ -n "$RD_SUMMARY" ]; then
    RD_MSG=$(printf '%s' "$RD_SUMMARY" | python3 -c "
import re, sys
s = sys.stdin.read()
def n(k):
    m = re.search(k + r'=(\d+)', s)
    return int(m.group(1)) if m else 0
partes = []
if n('ids_invented'): partes.append(f\"{n('ids_invented')} pendiente(s) con id no-canonico\")
if n('unrepairable'): partes.append(f\"{n('unrepairable')} fila(s) de pendientes/ con celdas de mas\")
if n('unaligned_rows'): partes.append(f\"{n('unaligned_rows')} fila(s) de pendientes/ desalineadas\")
if n('odd_values'): partes.append(f\"{n('odd_values')} fila(s) con Prioridad no canonica\")
if n('header_issues'): partes.append(f\"{n('header_issues')} mensual(es) con cabecera incompleta\")
if partes:
    print('; '.join(partes))
" 2>/dev/null)
    if [ -n "$RD_MSG" ]; then
      out "DUAL-WRITE: $RD_MSG. Corre /audit-3t para el detalle (repair-dualwrite.py --apply repara lo mecanico; algunas filas piden revision a mano)."
      out ""
    fi
  fi
fi

# Journal (v2.12.0): aplicar los eventos que otros agentes dejaron en pending/ ANTES de leer
# los indices, para que lo que se inyecta abajo este fresco. Fast path: solo si pending/
# tiene algo (un listado de directorio). Presupuesto corto (1 s esperando el lock): si otro
# compactador lo tiene en ese momento, el aplicara lo pendiente; nada se pierde.
# Tambien se compacta si hay algo en quarantine/ y pending/ esta vacio (2.22.0): un evento que la
# version anterior cuarenteno por un ancla que ahora se crea sola se rescata dentro de esa pasada,
# y el aviso de cuarentena de mas abajo —que va a la PERSONA— tiene que contar lo que quede
# despues, no antes. Sin esto, actualizar el plugin dejaba el aviso pidiendo un trabajo manual que
# ya no existe hasta el siguiente /checkpoint-3t.
# `THREET_SIN_LECTOR` se pone AQUI, antes de las dos llamadas de este script a compact() que
# consultan hay_lector() (esta y --check-drift mas abajo): en un `source` de clear/compact hay
# agente pero no persona, y esa senal no la da el entorno. Si se pusiera solo antes de
# --check-drift (como antes de p-c28bcb9c55), el compact() normal de aqui abajo la veria como
# hay_lector()==True y avisaria de mas en esa misma sesion sin persona.
hay_persona || export THREET_SIN_LECTOR=1
JOURNAL_PENDING="$MEMORY_DIR/.journal/pending"
if [ -f "${CLAUDE_PLUGIN_ROOT}/bin/journal-compact.py" ] \
   && { { [ -d "$JOURNAL_PENDING" ] && [ -n "$(ls -A "$JOURNAL_PENDING" 2>/dev/null)" ]; } \
        || { [ -d "$MEMORY_DIR/.journal/quarantine" ] \
             && [ -n "$(ls -A "$MEMORY_DIR/.journal/quarantine" 2>/dev/null)" ]; }; }; then
  JOURNAL_OUT=$(python3 "${CLAUDE_PLUGIN_ROOT}/bin/journal-compact.py" --memory-dir "$MEMORY_DIR" --budget 1 --quiet 2>/dev/null)
  if [ -n "$JOURNAL_OUT" ]; then
    out "$(printf '%s\n' "$JOURNAL_OUT" | grep -v '^HUMAN-EVENT: ')"
    out ""
    # Y A LA PERSONA: journal-compact.py marca sus propios avisos persona-worthy (gitignore
    # migrado, deriva fuera de banda, linea base ilegible) con una linea HUMAN-EVENT: — ver
    # escalar_avisos_humanos() mas arriba. La razon de fondo de por que estos avisos tienen que
    # llegar a una persona (no solo al agente) sigue siendo la misma que en 2.17.0/2.21.0/2.23.0/
    # 2.24.7: cambian ficheros del repo del usuario o sellan una linea base sin que nadie lo vea,
    # y quien tiene que actuar (git rm --cached, revisar a mano, --reseal a sabiendas) es persona.
    escalar_avisos_humanos "$JOURNAL_OUT"
  fi
fi
# Deriva fuera del journal (v2.13.2): journal_strict solo cubre Edit/Write/MultiEdit — Bash no
# esta en el matcher del hook, y una sesion en modo auto tiene instruccion de preferir Bash. Esto
# no lo impide: compara el sha256 de cada indice con el que dejo el compactador. Va FUERA del
# bloque de arriba a proposito: aquel solo corre si pending/ tiene algo, y la deriva que interesa
# es justo la de una sesion que no dejo eventos. Barato: hashear media docena de ficheros cortos.
# NO SE MIRA SI NO HAY QUIEN LO LEA, y esa es toda la solucion. `--check-drift` RE-SELLA la
# linea base al detectar, para que el aviso salga una vez y no en cada sesion. Correcto cuando el
# aviso llega; cuando no llega, el re-sellado lo borra para siempre — la deriva se ve una vez, a
# nadie, y no vuelve.
#
# 2.21.2 intento arreglarlo GUARDANDO el aviso en un fichero para el proximo arranque. Tres
# rondas adversariales despues, ese fichero necesitaba tope, deduplicado, escritura sin carrera,
# su propia linea de .gitignore y una migracion para quien ya hubiera actualizado — y cada capa
# traia un defecto nuevo. La deriva YA ES PERSISTENTE: es un hash que no coincide, y sigue ahi
# hasta que alguien re-selle. No hace falta guardar nada; basta con no consumirla.
#
# Lo que se pierde: en una sesion sin persona el AGENTE tampoco ve el aviso. Es el precio, y es
# barato — en esas sesiones no hay nadie que pueda correr `--reseal` de todos modos.
if [ -f "${CLAUDE_PLUGIN_ROOT}/bin/journal-compact.py" ] && [ -d "$MEMORY_DIR/.journal" ]; then
  # Quien decide si se consume la deriva es el compactador (`hay_lector()`), no este script.
  # THREET_SIN_LECTOR ya quedo puesto arriba, antes de las dos llamadas de este script.
  DRIFT_OUT=$(python3 "${CLAUDE_PLUGIN_ROOT}/bin/journal-compact.py" --memory-dir "$MEMORY_DIR" --check-drift 2>/dev/null)
  if [ -n "$DRIFT_OUT" ]; then
    out "$(printf '%s\n' "$DRIFT_OUT" | grep -v '^HUMAN-EVENT: ')"
    out ""
    # Y A LA PERSONA. Hasta 2.21.0 la deriva salia SOLO por additionalContext, o sea solo para
    # el agente — el mismo fallo que 2.17.0 arreglo para los pendientes y que aqui seguia vivo.
    # Misma funcion compartida que el bloque de arriba — ver escalar_avisos_humanos().
    escalar_avisos_humanos "$DRIFT_OUT"
  fi
fi

# Cuarentena: eventos que no se pudieron aplicar de forma segura (ancla borrada a mano, colision
# de id, JSON roto, fecha imposible, o `error-interno:` desde 2.63.17). Nunca se borran solos; cada uno lleva un .reason al lado.
# Desde 2.22.0 un header de prioridad que falta NO llega aqui: el compactador lo crea y aplica el
# evento. Lo que quede en cuarentena necesita de verdad a una persona, y por eso se le avisa.
JOURNAL_Q="$MEMORY_DIR/.journal/quarantine"
if [ -d "$JOURNAL_Q" ]; then
  JOURNAL_QN=$(ls "$JOURNAL_Q" 2>/dev/null | grep -c '\.json$')
  if [ "${JOURNAL_QN:-0}" -gt 0 ] 2>/dev/null; then
    out "⚠ JOURNAL: $JOURNAL_QN evento(s) en cuarentena en memory/.journal/quarantine/ — lee el .reason de cada uno, aplica el cambio a mano si aplica y borra el par .json/.reason."
    human "⚠ JOURNAL: $JOURNAL_QN evento(s) en cuarentena — hay que revisarlos a mano en memory/.journal/quarantine/."
    out ""
  fi
fi

# Frontmatter integrity (detection only — no mutation here). Surfaces typed Tier-3 files
# that slipped through without a frontmatter block; they run degraded (recall default 5).
# Repair via /enrich-3t, or they self-heal on the next /checkpoint-3t (Step 5c seal).
if [ -n "$CLAUDE_PLUGIN_ROOT" ] && [ -f "${CLAUDE_PLUGIN_ROOT}/bin/ensure-frontmatter.py" ]; then
  FM_MISSING=$(python3 "${CLAUDE_PLUGIN_ROOT}/bin/ensure-frontmatter.py" "$MEMORY_DIR" --count 2>/dev/null)
  if [ -n "$FM_MISSING" ] && [ "$FM_MISSING" -gt 0 ] 2>/dev/null; then
    out "⚠ $FM_MISSING archivo(s) de memoria sin frontmatter — corre /enrich-3t para repararlos (o se auto-sellan en el proximo /checkpoint-3t)."
    out ""
  fi
fi

# Hook local que vuelca pendientes (deteccion, warning-only). Hasta 2.62 se llamaba "duplicado":
# el plugin inyectaba los pendientes ALTA y este volcado se le sumaba. Desde que el plugin dejo de
# inyectarlos (medido: el agente uso la lista en 1 de 40 sesiones) ya no duplica nada, pero sigue
# costando su tamano en cada sesion por el mismo tipo de texto que se midio sin uso. Se avisa con el
# tamano y la medicion y se ofrece quitarlo en /migrate, que nunca lo borra sin que la persona elija.
# Vive aqui y no solo en /migrate porque /migrate es opt-in y se corre una vez al adoptar: esta es
# la unica superficie que alcanza a cada instalacion sin que nadie pida nada.
if [ -n "$CLAUDE_PROJECT_DIR" ]; then
  DUP_HOOK=$(CLAUDE_PROJECT_DIR="$CLAUDE_PROJECT_DIR" MEMORY_DIR="$MEMORY_DIR" python3 <<'DUPEOF' 2>/dev/null
import json, os, re, shlex, sys

proj = os.environ.get("CLAUDE_PROJECT_DIR", "")
mem = os.environ.get("MEMORY_DIR", "")
EVENTS = ("SessionStart", "UserPromptSubmit", "PreCompact")

INTERPRETES = {"bash", "sh", "zsh", "ksh", "dash", "env",
               "/bin/bash", "/bin/sh", "/bin/zsh", "/usr/bin/env"}
# Prefijos que NO cambian que se ejecuta. "builtin" queda fuera a proposito:
# `builtin bash x.sh` no ejecuta nada (bash no es un builtin), asi que tratarlo
# como transparente reportaria una ejecucion inexistente.
MODIFICADORES = {"exec", "nohup", "command", "time"}
SEPARADORES = {"&&", "||", ";", "|", "&"}

def scripts_ejecutados(command, proj, _depth=0):
    """Rutas .sh que el comando EJECUTA, no las que solo menciona.

    Buscar cualquier ".sh" en el texto reporta un `echo "…/session-start.sh"` o una
    ruta en un comentario como si fuera un hook activo. Un falso positivo aqui manda
    al usuario a /migrate por nada, asi que se exige posicion de ejecucion: primer
    token del segmento, o posterior detras de un interprete. `-c` se sigue hacia
    adentro en vez de aplanarse, porque su argumento es un programa, no una ruta.
    """
    if _depth > 3:
        return []
    try:
        toks = shlex.split(command, posix=True)
    except ValueError:
        toks = command.split()

    out = []
    seg = []
    for tok in toks + ["&&"]:
        if tok in SEPARADORES:
            out.extend(_segmento(seg, proj, _depth))
            seg = []
        else:
            seg.append(tok)
    return out

def _segmento(toks, proj, depth):
    while toks and (toks[0] in MODIFICADORES or re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", toks[0])):
        toks = toks[1:]
    if not toks:
        return []

    # `sh -c "<programa>"`: el argumento es codigo, se analiza como comando propio.
    # Solo si quien lo recibe ES una shell: `echo -c "bash x.sh"` no ejecuta nada.
    es_shell = toks[0] in INTERPRETES or os.path.basename(toks[0]) in INTERPRETES
    if es_shell and "-c" in toks:
        i = toks.index("-c")
        if i + 1 < len(toks):
            return scripts_ejecutados(toks[i + 1], proj, depth + 1)
        return []

    args = [t for t in toks if not t.startswith("-")]
    if not args:
        return []
    cand = None
    if args[0].endswith(".sh"):
        cand = args[0]
    elif args[0] in INTERPRETES or os.path.basename(args[0]) in INTERPRETES:
        cand = next((t for t in args[1:] if t.endswith(".sh")), None)
    if not cand:
        return []
    # Ruta relativa: se resuelve contra el proyecto, que es el cwd del hook.
    # `startswith("/")` solo reconoce absolutas de POSIX: una ruta de Windows (`C:\\x`) la daba por
    # relativa y la pegaba detras del proyecto. `os.path.isabs` acierta en las dos plataformas, y se
    # conserva el `/` explicito porque en Windows `isabs("/x")` es False y ahi si es absoluta.
    es_abs = os.path.isabs(cand) or cand.startswith("/")
    return [cand if es_abs else os.path.normpath(os.path.join(proj, cand))]

found = []
for name in ("settings.json", "settings.local.json"):
    path = os.path.join(proj, ".claude", name)
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception:
        continue
    for event in EVENTS:
        for block in (data.get("hooks", {}) or {}).get(event, []) or []:
            for hook in block.get("hooks", []) or []:
                cmd = hook.get("command", "") or ""
                # El hook del plugin se registra con ${CLAUDE_PLUGIN_ROOT}; no es duplicado de si mismo.
                if "CLAUDE_PLUGIN_ROOT" in cmd:
                    continue
                # Ambas formas de la variable. Y se miran TODOS los segmentos del comando:
                # con un solo candidato, una entrada huerfana al principio esconde al real.
                # `scripts_ejecutados` parte el comando con `shlex.split(posix=True)`, y ahi la
                # barra invertida es un ESCAPE: sustituir una ruta de Windows tal cual
                # (`C:\\Users\\...`) la destruia al tokenizar y el script quedaba sin detectar.
                # Windows acepta barras normales en las rutas, asi que se sustituye esa forma.
                proj_txt = proj.replace("\\", "/")
                expanded = cmd.replace("${CLAUDE_PROJECT_DIR}", proj_txt).replace("$CLAUDE_PROJECT_DIR", proj_txt)
                for script in scripts_ejecutados(expanded, proj):
                    if not os.path.isfile(script):
                        continue   # entrada huerfana: eso lo reporta /migrate, no es duplicacion
                    try:
                        with open(script, encoding="utf-8", errors="replace") as fh:
                            body = fh.read()
                    except Exception:
                        continue
                    if "_pendientes.md" in body and re.search(r"\becho\b", body):
                        found.append((os.path.relpath(script, proj), name))

if not found:
    sys.exit(0)

size = 0
try:
    with open(os.path.join(mem, "_pendientes.md"), encoding="utf-8") as fh:
        size = sum(len(l) for l in fh if l.lstrip().startswith("- [ ]"))
except Exception:
    pass

script, settings = found[0]
extra = f" (+{len(found) - 1} mas)" if len(found) > 1 else ""
if size >= 1024:
    cost = f"vuelca ~{size // 1024} KB de pendientes crudos"
elif size > 0:
    cost = f"vuelca {size} B de pendientes crudos"
else:
    cost = "vuelca los pendientes crudos (hoy el archivo esta vacio, pero crece con el)"
print(f"HOOK DE PENDIENTES: {script}{extra}, registrado en .claude/{settings}, {cost} "
      f"en cada sesion. El plugin dejo de inyectar pendientes al arrancar porque, medido, el agente "
      f"uso esa lista en 1 de 40 sesiones; los cruza contra cada peticion. "
      f"Corre /migrate si quieres quitar ese volcado: lo ofrece como opcion y no lo borra por defecto.")
DUPEOF
)
  if [ -n "$DUP_HOOK" ]; then
    out "$DUP_HOOK"
    out ""
  fi
fi

# Plaintext secrets (detection only — no mutation here). Memory committed to a repo with a
# remote leaks any key captured verbatim in a digest. Auto-redacted by /checkpoint-3t Step 5d.
if [ -n "$CLAUDE_PLUGIN_ROOT" ] && [ -f "${CLAUDE_PLUGIN_ROOT}/bin/scan-secrets.py" ]; then
  SEC_FOUND=$(python3 "${CLAUDE_PLUGIN_ROOT}/bin/scan-secrets.py" "$MEMORY_DIR" --count 2>/dev/null)
  if [ -n "$SEC_FOUND" ] && [ "$SEC_FOUND" -gt 0 ] 2>/dev/null; then
    out "⚠ SECRETS: $SEC_FOUND posible(s) secreto(s) en texto plano en memory/ — corre /checkpoint-3t para redactarlos (Step 5d) y ROTA cualquier key ya pusheada (la redacción no des-filtra el historial)."
    human "⚠ SECRETOS: $SEC_FOUND posible(s) en texto plano en memory/ — corre /checkpoint-3t (Step 5d) y ROTA cualquier key que ya este pusheada: redactarla no la des-filtra."
    out ""
  fi
fi

# Detect if running in Paperclip agent
# Reglas del ## Quick Reference (plan-learnings-subindices). Hasta 2.133 el rango iba del Quick
# Reference hasta ## Related, asi que sumaba las vinetas de ## Topic Files y de las secciones sueltas
# (este repo decia 165 con un Quick Reference de menos). Ahora cuenta solo la seccion, y en una memoria
# partida la lee de _learnings/quick-reference.md.
contar_reglas_criticas() {
  local f="$MEMORY_DIR/_learnings.md"
  LEARNINGS_QR_REL="_learnings.md"
  if [ -f "$MEMORY_DIR/_learnings/quick-reference.md" ]; then
    f="$MEMORY_DIR/_learnings/quick-reference.md"; LEARNINGS_QR_REL="_learnings/quick-reference.md"
  fi
  LEARNINGS_COUNT=$(awk 'tolower($0) ~ /^## quick reference/ {d=1; next} /^## / {d=0} d && /^([0-9]+\.|[-*] )/ {n++} END {print n+0}' "$f" 2>/dev/null)
  LEARNINGS_COUNT=${LEARNINGS_COUNT:-0}
}
IS_PAPERCLIP_AGENT=false
[ -n "$PAPERCLIP_RUN_ID" ] && IS_PAPERCLIP_AGENT=true

if [ "$IS_PAPERCLIP_AGENT" = true ]; then
  # Paperclip agent: only inject learnings, no pendientes
  if [ -f "$MEMORY_DIR/_learnings.md" ]; then
    contar_reglas_criticas
    if [ "$LEARNINGS_COUNT" -gt 0 ]; then
      out "REGLAS CRITICAS: $LEARNINGS_COUNT. Revisa $LEARNINGS_QR_REL para ver el detalle."
      out ""
    fi
  fi
else
  # CLI: sin pendientes en el arranque (2.63.0). Hasta aqui este bloque inyectaba al agente los
  # pendientes ALTA y sin clasificar (hasta 25) y a la persona un resumen (conteo, ALTA viejos,
  # los mas antiguos). Medido 2026-10-16 sobre las 40 sesiones mas recientes de 7 proyectos con
  # el bloque en contexto, leyendo cada sesion entera: el agente uso un item de la lista en 1 de
  # 40, y de 46 pendientes cerrados con el id escrito en el comando ese fue el unico que salio de
  # la lista. Costaba ~3.6 KB por sesion. A la persona tampoco le servia: tapaba los avisos de
  # comandos por correr (consolidar, migrar, backfill) que si son suyos. Los pendientes llegan
  # por donde si se usan: recall.sh cruza cada peticion contra ellos (UserPromptSubmit), el
  # sidebar de pendientes, y el Como retomar y los recordatorios del cierre del checkpoint.

  if [ -f "$MEMORY_DIR/_learnings.md" ]; then
    contar_reglas_criticas
    if [ "$LEARNINGS_COUNT" -gt 0 ]; then
      out "REGLAS CRITICAS: $LEARNINGS_COUNT. Revisa $LEARNINGS_QR_REL para ver el detalle."
      out ""
    fi
  fi

  # Cuando toca consolidar (F6, 2.50.0): un topic que crecio 15 reglas o mas desde la ultima
  # /consolidate-3t, o una regla viva que "corrige" a otra (H11). Una linea, solo si hay algo, a
  # los dos canales: consolidar pide aprobar fusiones, y eso lo decide la persona. Los pares
  # parecidos NO van aqui (son O(n^2) por topic): los saca /audit-3t y /consolidate-3t. Fuera de
  # la rama de Paperclip a proposito: sus agentes no consolidan (F7 lo decide el usuario).
  if [ -f "${CLAUDE_PLUGIN_ROOT}/bin/consolidate-aviso.py" ] && [ -d "$MEMORY_DIR/learnings" ]; then
    CONSOL_AVISO=$(python3 "${CLAUDE_PLUGIN_ROOT}/bin/consolidate-aviso.py" --memory-dir "$MEMORY_DIR" --aviso 2>/dev/null | tr -d '\r' | head -1)
    if [ -n "$CONSOL_AVISO" ]; then
      out "$CONSOL_AVISO"
      human "$CONSOL_AVISO"
      out ""
    fi
  fi

  # Cuando toca /triage-3t (F6 del plan de hilos, H5; 2.132.0): mas de 14 dias sin barrido y 10 o
  # mas pendientes sin tocar en 30 dias. Una vez al dia por proyecto, y solo con una persona
  # delante (hay_persona): un arranque por `compact` no gasta el aviso del dia. Mismos canales que
  # CONSOLIDAR: correr el barrido lo decide la persona. Fuera de la rama del agente de Paperclip
  # por lo mismo que CONSOLIDAR: ahi no hay pantalla.
  if [ -f "${CLAUDE_PLUGIN_ROOT}/bin/triage-aviso.py" ] && [ -f "$MEMORY_DIR/_pendientes.md" ] && hay_persona; then
    TRIAGE_AVISO=$(python3 "${CLAUDE_PLUGIN_ROOT}/bin/triage-aviso.py" --memory-dir "$MEMORY_DIR" --aviso --marcar 2>/dev/null | tr -d '\r' | head -1)
    if [ -n "$TRIAGE_AVISO" ]; then
      out "$TRIAGE_AVISO"
      human "$TRIAGE_AVISO"
      out ""
    fi
  fi

  # Corpus viejo sin migrar (F7, 2.51.0): lineas del Quick Reference sin enlace a su regla, o menos
  # del 90 % de las enlazadas con disparadores. Solo lo que /migrate-learnings-3t puede arreglar
  # (una linea que el journal no puede reescribir no avisa). Mismos canales y misma rama que
  # CONSOLIDAR, por lo mismo: migrar pide decisiones de la persona.
  if [ -f "${CLAUDE_PLUGIN_ROOT}/bin/learnings-migracion.py" ] && [ -d "$MEMORY_DIR/learnings" ]; then
    MIGRAR_AVISO=$(python3 "${CLAUDE_PLUGIN_ROOT}/bin/learnings-migracion.py" --memory-dir "$MEMORY_DIR" --aviso 2>/dev/null | tr -d '\r' | head -1)
    if [ -n "$MIGRAR_AVISO" ]; then
      out "$MIGRAR_AVISO"
      human "$MIGRAR_AVISO"
      out ""
    fi
  fi

  # Texto largo ya escrito en Tier 2 (p-d8b7bad1e1, d483): lineas de mas de 800 caracteres que
  # migrar-tier2.py puede mover a Tier 3. Solo cuenta, nunca --apply aqui: mover el texto escribe en
  # la memoria del usuario, y eso lo confirma la persona en /migrar-tier2-3t (mismo criterio que
  # repair-dualwrite.py, arriba). Medido 2026-10-28: 1001 lineas movibles en 40 proyectos de una
  # maquina, ~1,1 MB que el agente lee al consultar el indice. Mismos canales y misma rama que MIGRAR.
  if [ -f "${CLAUDE_PLUGIN_ROOT}/bin/migrar-tier2.py" ]; then
    TIER2_AVISO=$(python3 "${CLAUDE_PLUGIN_ROOT}/bin/migrar-tier2.py" "$MEMORY_DIR" --aviso 2>/dev/null | tr -d '\r' | head -1)
    if [ -n "$TIER2_AVISO" ]; then
      out "$TIER2_AVISO"
      human "$TIER2_AVISO"
      out ""
    fi
  fi

  # _learnings.md entero que pasa de 60 lineas por el Quick Reference y Topic Files (plan-learnings-
  # subindices, 2.134.0): /partir-learnings-3t los mueve a _learnings/. Solo avisa; partir escribe en
  # la memoria y eso lo confirma la persona. Un awk, sin python. Mismos canales y rama que MIGRAR.
  if [ -f "$MEMORY_DIR/_learnings.md" ] && [ ! -f "$MEMORY_DIR/_learnings/quick-reference.md" ] \
     && [ -f "${CLAUDE_PLUGIN_ROOT}/bin/partir-learnings.py" ]; then
    PARTIR_LINEAS=$(awk 'NF {n++} /^## / {s=tolower($0)} NF && (s ~ /^## (quick reference|topic files)/) {q++} END {print n+0, q+0}' "$MEMORY_DIR/_learnings.md" 2>/dev/null)
    PL_TOTAL=${PARTIR_LINEAS% *}; PL_SECC=${PARTIR_LINEAS#* }
    if [ "${PL_TOTAL:-0}" -gt 60 ] 2>/dev/null && [ "${PL_SECC:-0}" -ge 30 ] 2>/dev/null; then
      PARTIR_AVISO="PARTIR-LEARNINGS: _learnings.md tiene $PL_TOTAL lineas con texto; $PL_SECC son el Quick Reference y Topic Files. Corre /partir-learnings-3t (dry-run y tu si) para moverlos a _learnings/."
      out "$PARTIR_AVISO"
      human "$PARTIR_AVISO"
      out ""
    fi
  fi
fi

# Migrate old command names to -3t suffix (one-time, for existing installs)
CMDS_DIR="$CLAUDE_PROJECT_DIR/.claude/commands"
TEMPLATES_DIR="${CLAUDE_PLUGIN_ROOT}/templates"
MIGRATED=""

# Si la sesion se abrio desde $HOME, "$CLAUDE_PROJECT_DIR/.claude/commands" ES
# ~/.claude/commands — o sea el ambito USER, no el del proyecto. Instalar ahi deja
# cada comando duplicado (user + project) en TODOS los demas proyectos, para siempre,
# y el usuario no tiene como saber de donde salio. El hook sigue inyectando memoria
# normalmente; lo unico que se salta es la escritura de comandos.
if [ "$(cd "$CLAUDE_PROJECT_DIR" 2>/dev/null && pwd -P)" = "$(cd "$HOME" 2>/dev/null && pwd -P)" ]; then
  out "AVISO: la sesion se abrio desde \$HOME, asi que .claude/commands/ es el ambito USER (global)."
  out "No se instalan los comandos -3t aqui: apareceria un duplicado user+project en cada proyecto."
  out "Abre la sesion desde el directorio del proyecto para que se instalen donde corresponde."
  out ""
  SKIP_CMD_INSTALL=1
fi

for old_cmd in checkpoint status audit backfill; do
  [ -n "${SKIP_CMD_INSTALL:-}" ] && break
  OLD_FILE="$CMDS_DIR/$old_cmd.md"
  NEW_FILE="$CMDS_DIR/${old_cmd}-3t.md"
  if [ -f "$OLD_FILE" ] && [ ! -f "$NEW_FILE" ]; then
    mv "$OLD_FILE" "$NEW_FILE"
    # Llaves obligatorias: sin ellas bash toma el primer byte de la flecha (UTF-8 0xE2) como parte
    # del nombre `$old_cmd…`, la expansion queda vacia y deja 0x86 0x92 sueltos. Ese UTF-8 invalido
    # tumbaba el JSON entero y el hook caia a texto plano (medido en 2.62.6 y 2.63.0, adversario).
    MIGRATED="$MIGRATED /${old_cmd}→/${old_cmd}-3t"
  fi
done

if [ -n "$MIGRATED" ]; then
  out "MIGRADO:$MIGRATED (renamed to avoid collisions with global skills)."
  # Los cambios de comandos llegan tambien a la persona desde 2.63.0: son el "update" que el usuario
  # pidio ver al arrancar (d72), y con los pendientes fuera es lo que le dice que algo cambio.
  human "MEMORIA: comandos renombrados con sufijo -3t:$MIGRATED."
  out ""
fi

# Auto-update local commands if plugin has newer versions (also installs missing ones)
UPDATED=""
INSTALLED=""

for cmd in checkpoint-3t status-3t audit-3t backfill-3t save-learning consolidate-3t enrich-3t triage-3t migrate-learnings-3t migrar-tier2-3t partir-learnings-3t; do
  [ -n "${SKIP_CMD_INSTALL:-}" ] && break
  LOCAL_CMD="$CMDS_DIR/$cmd.md"
  PLUGIN_CMD="$TEMPLATES_DIR/$cmd.md"
  if [ -f "$PLUGIN_CMD" ]; then
    if [ ! -f "$LOCAL_CMD" ]; then
      mkdir -p "$CMDS_DIR"
      cp "$PLUGIN_CMD" "$LOCAL_CMD"
      INSTALLED="$INSTALLED /$cmd"
    elif ! diff -q "$LOCAL_CMD" "$PLUGIN_CMD" >/dev/null 2>&1; then
      cp "$PLUGIN_CMD" "$LOCAL_CMD"
      UPDATED="$UPDATED /$cmd"
    fi
  fi
done

if [ -n "$INSTALLED" ]; then
  out "INSTALADO:$INSTALLED (nuevos comandos del plugin)."
  human "MEMORIA: comandos nuevos del plugin instalados:$INSTALLED."
  out ""
fi

if [ -n "$UPDATED" ]; then
  out "ACTUALIZADO:$UPDATED se actualizaron a la version mas reciente del plugin."
  human "MEMORIA: comandos actualizados a la version nueva del plugin:$UPDATED."
  out ""
fi

# Puente ya instalado (p-6ba77d2ea4): el de antes de 2.63.47 manda leer _pendientes.md y
# _learnings.md ENTEROS al arrancar. update-puente.py cambia solo el par de lineas exacto de la
# plantilla vieja; un puente editado a mano no se toca. Fail-open.
if [ -f "${CLAUDE_PLUGIN_ROOT}/bin/update-puente.py" ] && [ -n "$CLAUDE_PROJECT_DIR" ]; then
  _BRIDGE="$HOME/.claude/projects/$(echo "$CLAUDE_PROJECT_DIR" | sed 's/[^A-Za-z0-9]/-/g')/memory/MEMORY.md"
  # Memoria partida (2.134.0): --partida hace que el grep del puente mire tambien memory/_learnings/.
  # update-puente.py dice que sustitucion aplico (`SUST <etiqueta> <copia>`, 2.137.0); el aviso nombra
  # solo lo que cambio y la copia que de verdad dejo.
  _PARTIDA=""; [ -f "${MEMORY_DIR:-}/_learnings/quick-reference.md" ] && _PARTIDA="--partida"
  _PUENTE_OUT=""; [ -f "$_BRIDGE" ] && _PUENTE_OUT=$(python3 "${CLAUDE_PLUGIN_ROOT}/bin/update-puente.py" "$_BRIDGE" $_PARTIDA 2>/dev/null)
  _PUENTE_R=$(printf '%s\n' "$_PUENTE_OUT" | head -1)
  if [ "$_PUENTE_R" = "ACTUALIZADO" ]; then
    if printf '%s\n' "$_PUENTE_OUT" | grep -q '^SUST tier2 '; then
      out "PUENTE ACTUALIZADO: $_BRIDGE ya no manda leer los indices Tier 2 enteros (usa /status-3t + grep). Copia: MEMORY.md.pre-2.64.2."
      human "MEMORIA: puente actualizado — ya no manda leer _pendientes.md ni _learnings.md enteros."
    fi
    if printf '%s\n' "$_PUENTE_OUT" | grep -q '^SUST checkpoint '; then
      out "PUENTE ACTUALIZADO: $_BRIDGE: su linea de ## Checkpoint dice ahora cuando NO ofrecer /checkpoint-3t. Copia: MEMORY.md.pre-2.137.0."
      human "MEMORIA: puente actualizado — dice cuando no ofrecer /checkpoint-3t."
    fi
    if printf '%s\n' "$_PUENTE_OUT" | grep -q '^SUST partida '; then
      out "PUENTE ACTUALIZADO: $_BRIDGE busca tambien en memory/_learnings/ (la memoria esta partida). Copia: MEMORY.md.pre-2.134.0."
      human "MEMORIA: puente actualizado — el grep mira tambien memory/_learnings/."
    fi
    out ""
  elif [ "$_PUENTE_R" = "ACTUALIZADO-PARTIDA" ]; then
    out "PUENTE ACTUALIZADO: $_BRIDGE busca tambien en memory/_learnings/ (la memoria esta partida). Copia: MEMORY.md.pre-2.134.0."
    human "MEMORIA: puente actualizado — el grep mira tambien memory/_learnings/."
    out ""
  fi
fi

# Desincronizacion en el repo del PROPIO plugin (p-d72c123065). El bloque de arriba compara
# .claude/commands/*.md contra el plugin INSTALADO ($TEMPLATES_DIR = $CLAUDE_PLUGIN_ROOT/templates),
# nunca contra el arbol de trabajo de ESTE repo — asi que si $CLAUDE_PROJECT_DIR es el repo del
# propio plugin 3-tier-memory, un comando local puede llevar N versiones de atraso sobre el arbol
# sin que nada avise: el plugin instalado (marketplace cache) puede el mismo ir por detras del
# arbol si hay commits sin pushear o sin `git pull`. Medido 2026-09-14: 6 commits de 2.24.8 a
# 2.25.1 sin pushear, /checkpoint-3t corrio con el comando local sincronizado a 2.24.7 (identico
# byte a byte al plugin instalado, no al arbol) durante ese tramo, y nadie lo vio hasta una
# auditoria manual.
# Deteccion: NO basta con que exista plugins/3-tier-memory/templates/ dentro de CLAUDE_PROJECT_DIR
# (hallazgo de un adversario externo, ronda 1: esa sola carpeta no prueba identidad — cualquier
# proyecto que por lo que sea tenga esa ruta pasaria el gate). Se exige ADEMAS que
# plugins/3-tier-memory/.claude-plugin/plugin.json exista y declare `"name": "3-tier-memory"`.
# Esto es una heuristica, NO una prueba criptografica de identidad (un segundo adversario, misma
# ronda delta, lo señalo correctamente: un proyecto que copie a proposito los dos artefactos con
# ese nombre exacto pasaria el gate igual — no hay forma de probar identidad de repo desde
# contenido de archivo sin firmar). Se acepta ese residuo a proposito: el costo de un falso
# positivo aqui es un aviso de mas (nunca una mutacion, nunca un dato perdido — ver el bloque de
# abajo, solo emite `out`/`human`), y exigir una señal mas fuerte (ej. el remote de git) rompe
# falsos NEGATIVOS reales en un fork legitimo sin `origin` estandar, que es peor para el proposito
# del check. No depende de CLAUDE_PLUGIN_ROOT, que en produccion apunta al cache del marketplace y
# en el propio repo de este plugin coincide con este mismo arbol solo quien lo sourcea a mano (los
# tests de este fichero).
SELF_TEMPLATES_DIR="$CLAUDE_PROJECT_DIR/plugins/3-tier-memory/templates"
SELF_MANIFEST="$CLAUDE_PROJECT_DIR/plugins/3-tier-memory/.claude-plugin/plugin.json"
IS_SELF_REPO=0
if [ -d "$SELF_TEMPLATES_DIR" ] && [ -f "$SELF_MANIFEST" ]; then
  if python3 -c "
import json, sys
try:
    d = json.load(open(sys.argv[1], encoding='utf-8'))
    sys.exit(0 if d.get('name') == '3-tier-memory' else 1)
except Exception:
    sys.exit(1)
" "$SELF_MANIFEST" 2>/dev/null; then
    IS_SELF_REPO=1
  fi
fi
if [ -z "${SKIP_CMD_INSTALL:-}" ] && [ "$IS_SELF_REPO" = "1" ]; then
  DESYNC=""
  for cmd in checkpoint-3t status-3t audit-3t backfill-3t save-learning consolidate-3t enrich-3t triage-3t migrate-learnings-3t migrar-tier2-3t partir-learnings-3t; do
    LOCAL_CMD="$CMDS_DIR/$cmd.md"
    TREE_CMD="$SELF_TEMPLATES_DIR/$cmd.md"
    # Corre DESPUES del auto-update de arriba, que ya dejo LOCAL_CMD igual al plugin INSTALADO
    # (lo instalo si faltaba, lo actualizo si difería) — asi que esta comparacion es siempre
    # "plugin instalado" vs "arbol de trabajo", nunca "nada" vs "arbol". Solo se salta si
    # LOCAL_CMD sigue sin existir (SKIP_CMD_INSTALL, o el plugin instalado ni siquiera trae
    # PLUGIN_CMD) o si el arbol no versiona ese comando (TREE_CMD ausente).
    if [ -f "$LOCAL_CMD" ] && [ -f "$TREE_CMD" ] && ! diff -q "$LOCAL_CMD" "$TREE_CMD" >/dev/null 2>&1; then
      DESYNC="$DESYNC /$cmd"
    fi
  done
  if [ -n "$DESYNC" ]; then
    out "⚠ DESINCRONIZADO (repo del propio plugin):$DESYNC — .claude/commands/ no coincide con plugins/3-tier-memory/templates/ del arbol de trabajo. El bloque de auto-update de arriba solo compara contra el plugin INSTALADO, que puede ir por detras del arbol si faltan git push/pull. Corre: cp plugins/3-tier-memory/templates/<cmd>.md .claude/commands/<cmd>.md — y si el arbol mismo esta atrasado, git pull/push primero."
    human "⚠ MEMORIA: .claude/commands/ no coincide con plugins/3-tier-memory/templates/ de este repo ($DESYNC) — puede faltar un git push/pull, o el comando local necesita re-sincronizarse a mano."
    out ""
  fi
fi

# Notify if JSONL backfill is pending
#
# El contador cuenta FICHEROS QUE SIGUEN EN DISCO Y NO ESTAN RESUELTOS. No es una resta de totales.
# La version anterior hacia `ls *.jsonl | wc -l` - len(processed) - 1, y se equivocaba por tres
# lados a la vez (medido en esta instalacion: decia 12 donde lo correcto son 6):
#   1. Ignoraba `skipped[]`, que para /backfill-3t vale lo mismo que `processed[]` — su propia
#      regla dice "Already processed: filename appears in processed **or skipped** arrays -> skip".
#      Toda instalacion que salte sesiones legitimamente (triviales, ya en memoria) se quedaba con
#      el aviso BACKFILL PENDIENTE encendido para siempre. Aqui son 17 entradas.
#   2. Restaba UUIDs que ya no estan en disco. Claude Code borra .jsonl viejos; cada uno que
#      desaparece sigue ocupando su sitio en `processed`/`skipped` y desplaza el numero. Aqui 11
#      de las 18 entradas del progreso son fantasmas.
#   3. Restaba 1 a ciegas "por la sesion actual", que sobra si ese .jsonl aun no existe o si ya
#      esta en processed. Ahora se excluye POR NOMBRE, con `transcript_path`/`session_id` del
#      payload del hook ($_HOOK_INPUT, que bufferiza resolve-project-dir.sh).
#
# SIN PAYLOAD NO SE RESTA NADA, a proposito. Hubo una version con heuristica de mtime (descartar
# el .jsonl escrito en los ultimos 5 minutos) y el adversario la tumbo: no es una prueba de
# identidad, asi que puede descartar un fichero historico recien tocado y SILENCIAR una sesion
# pendiente de verdad. Entre los dos fallos posibles, contar 1 de mas es visible y se corrige solo
# en cuanto llega un payload; silenciar no se ve nunca.
# Lo que esta MEDIDO: en esta instalacion el payload de SessionStart trae `session_id` y
# `transcript_path`, y el contador da el numero exacto. Lo que NO esta auditado: si algun otro
# host, modo o version invoca este hook sin stdin. Si eso pasa, el aviso se queda 1 por encima
# mientras dure — visible y acotado, no el aviso permanente de 12 que este arreglo quita.
#
# Paridad con el glob de antes: se saltan los dotfiles (`.recall-index.jsonl`) y se exige
# `isfile`, porque un DIRECTORIO llamado `algo.jsonl` lo listaba `ls` por su contenido y
# `os.listdir` lo contaba como una sesion.
# Fallos: progreso ausente, ilegible o con tipos que no son los del contrato = nada resuelto, y
# avisa (es el caso de instalacion nueva); fallo del propio python = REMAINING vacio y NO avisa,
# antes que publicar una cifra inventada.
ENCODED=$(echo "$CLAUDE_PROJECT_DIR" | sed 's/[^A-Za-z0-9]/-/g')
JSONL_DIR="$HOME/.claude/projects/$ENCODED"
# F2d (2.133.0): sesion nueva, reanudada o tras /clear o /compact: el modelo empieza sin lo que recall
# le mostro, asi que se reinicia el estado de deduplicacion de esta sesion y se borran los de mas de 7
# dias. Sin estados (dedup apagada por defecto) no hace nada, ni un fork. Ver recall-dedup.sh.
source "$(dirname "$0")/recall-dedup.sh"
recall_dedup_reiniciar "$JSONL_DIR" limpiar
if [ -d "$JSONL_DIR" ]; then
  REMAINING=$(_HOOK_INPUT="${_HOOK_INPUT:-}" python3 - "$JSONL_DIR" "${MEMORY_DIR:-}" <<'PYEOF' 2>/dev/null
import json, os, re, sys

d = sys.argv[1]
memory_dir = sys.argv[2] if len(sys.argv) > 2 else ""


def stem(name):
    name = os.path.basename(str(name or ""))
    return name[:-6] if name.endswith(".jsonl") else name


def is_session_file(name):
    if not name.endswith(".jsonl") or name.startswith("."):
        return False
    return os.path.isfile(os.path.join(d, name))


pending = {stem(f) for f in os.listdir(d) if is_session_file(f)}

# `processed` y `skipped` valen lo mismo: los dos significan "resuelto, no volver a tocarlo".
# Validacion en dos niveles, distintos a proposito:
#   - la CLAVE que no sea una lista (un numero, un string, null) vale VACIA entera — asi un JSON
#     valido con tipos raros no puebla `done` a medias antes de fallar;
#   - dentro de una lista, el ELEMENTO que no sea una cadena no vacia se ignora uno a uno, y los
#     demas se honran. Tirar la lista entera por un elemento basura descartaria trabajo real ya
#     hecho; un elemento-cadena basura solo puede descontar si coincide con un fichero en disco,
#     que es justo lo que significa estar en la lista.
# Los dos niveles fallan hacia contar de mas, que es la direccion visible.
done = set()
try:
    with open(os.path.join(d, ".backfill-progress.json")) as fh:
        prog = json.load(fh)
    if isinstance(prog, dict):
        for key in ("processed", "skipped"):
            entries = prog.get(key)
            if not isinstance(entries, list):
                continue
            for name in entries:
                if isinstance(name, str) and name.strip():
                    done.add(stem(name))
except Exception:
    done = set()  # sin progreso utilizable: nada resuelto

pending -= done

# Fichas SELLADAS (2.89.0). /checkpoint-3t Step 5c-bis escribe `session_id: <uuid>` en el
# frontmatter de la ficha, pero nunca toca `.backfill-progress.json`. Antes este contador solo
# leia el progreso, asi que toda sesion cerrada con checkpoint salia como pendiente hasta que
# alguien corria /backfill-3t y este no encontraba nada que hacer: lo marcaba `already-in-memory`
# por ese mismo sello (capa 1 de match-session-file.py). Medido en este repo el 2026-12-07: 21 de 28 "sesiones
# sin procesar" tenian sello. Leer aqui el sello hace que el aviso y /backfill-3t coincidan.
# Regla 135 ("sin prueba de identidad, no restes"): el sello ES la llave que el backfill acepta
# como identidad, y se lee igual de estricto o mas — mismo patron y misma ventana de 600
# caracteres que `fichas_existentes()` del matcher, y ademas solo DENTRO del frontmatter, para
# que un `session_id:` citado en el cuerpo no silencie una sesion pendiente. No se replica la
# capa 2 del matcher (leer transcripciones): es cara para un arranque, y lo que solo casa por esa
# capa sigue contando de mas, que es el fallo visible.
SESSION_ID_FM = re.compile(r'^\s*session_id\s*:\s*([0-9a-fA-F-]{8,})\s*$', re.M)
sellados = set()
try:
    sdir = os.path.join(memory_dir, "sessions") if memory_dir else ""
    if sdir and os.path.isdir(sdir):
        for nombre in os.listdir(sdir):
            p = os.path.join(sdir, nombre)
            if not nombre.endswith(".md") or not os.path.isfile(p):
                continue
            try:
                with open(p, encoding="utf-8", errors="replace") as fh:
                    cabeza = fh.read(600)
            except OSError:
                continue
            lineas = cabeza.split("\n")
            if not lineas or lineas[0].strip() != "---":
                continue
            fm = []
            for linea in lineas[1:]:
                if linea.strip() == "---":
                    break
                fm.append(linea)
            else:
                continue  # sin cierre dentro de la ventana: no es frontmatter comprobable
            g = SESSION_ID_FM.search("\n".join(fm))
            if g:
                sellados.add(g.group(1).strip())
except Exception:
    sellados = set()  # fallo fuera de la lectura de una ficha: no se resta nada

pending -= sellados

current = ""
try:
    payload = json.loads(os.environ.get("_HOOK_INPUT") or "{}")
    if isinstance(payload, dict):
        current = stem(payload.get("transcript_path")) or stem(payload.get("session_id"))
except Exception:
    current = ""

if current:
    pending.discard(current)

print(len(pending))
PYEOF
)
  if [ -n "$REMAINING" ] && [ "$REMAINING" -gt 0 ]; then
    out "BACKFILL PENDIENTE: $REMAINING sesiones sin procesar. Run /backfill-3t to import past sessions."
    # A los dos canales desde 2.63.0, como CONSOLIDAR y MIGRAR: correr /backfill-3t lo decide la
    # persona, y con los pendientes fuera del arranque estos avisos son lo unico que se le muestra.
    human "BACKFILL PENDIENTE: $REMAINING sesiones sin procesar. Corre /backfill-3t para importarlas."
    out ""
  fi
fi

if [ "$IS_PAPERCLIP_AGENT" = true ]; then
  out "PROTOCOLO: Usar /save-learning cuando descubras un patron o regla nueva."
else
  out "PROTOCOLO: Dual-write siempre (indice + archivo detalle) para sessions, pendientes y learnings. Plans y research solo si aplica."
  out "Para guardar el progreso: /checkpoint-3t cuando el usuario lo pida o se vaya. No lo ofrezcas al terminar cada tarea ni mientras quede trabajo sin un bloqueo valido comprobado."
fi

# Nada puede imprimir despues de esto.
emit_output
