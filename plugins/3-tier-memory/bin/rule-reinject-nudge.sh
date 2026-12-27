#!/bin/bash

# Salida de python en UTF-8 SIEMPRE. Ver bin/recall.sh para la medicion original (CI 2026-09-12).
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8

# sella-huellas: no (hook de solo lectura: lee _learnings.md y su propio archivo de estado)
# 3-tier-memory plugin: UserPromptSubmit hook — entrega real de la reinyeccion periodica de
# reglas criticas (v2.26.0, plan [[plans/plan-rule-reinjection]]).
#
# Por que UserPromptSubmit y no el PostToolUse que cuenta (bin/rule-reinject-count.sh): un hook
# PreToolUse/PostToolUse que imprime texto plano y sale 0 NO llega al agente (medido con
# `claude -p`, ver bin/journal-guard.sh). UserPromptSubmit SI entrega -- mismo canal que ya usan
# bin/recall.sh, bin/context-nudge.sh y bin/journal-drift-nudge.sh.
#
# Fuente del contenido: la seccion "## Quick Reference" de _learnings.md, TAL CUAL (curada a
# mano hoy via /save-learning y /consolidate-3t) -- no un calculo dinamico por `importance`.
# Decision explicita del usuario (2026-09-17): evita una dependencia nueva contra el indice
# derivado de recall.
#
# Ventana ROTATIVA, no la lista completa: mostrar las 40+ reglas en cada disparo seria ruido.
# THREET_RULE_REINJECT_COUNT (default 6) lineas por entrega, el puntero avanza en cada entrega
# asi que una sesion larga termina cubriendo toda la lista en vez de repetir siempre las primeras.
#
# Estado por SESION (mismo archivo que ya incrementa bin/rule-reinject-count.sh): "count
# entregado". Este hook entrega cuando count/INTERVAL > entregado, muestra la ventana en el
# offset `entregado * COUNT mod total_lineas`, y avanza entregado en +1 -- NUNCA salta a
# count/INTERVAL de un salto. Encontrado por el adversario externo (codex, ronda 1,
# 2026-09-17): con INTERVAL=25 y un tramo de 50 tool calls sin prompts nuevos, DUE=2 en la
# primera entrega; saltar a entregado=DUE=2 directamente le hace mostrar la ventana en offset 0
# pero DEJA SIN MOSTRAR NUNCA la ventana en offset=1*COUNT -- la rotacion se salta ventanas
# permanentemente cada vez que se acumula mas de un cruce de intervalo entre dos prompts.
# Avanzando de a uno, un tramo largo simplemente reparte esas entregas pendientes en los
# siguientes prompts (una por turno) hasta ponerse al dia, sin saltarse ninguna ventana.
# Si esos dos hooks corrieran en el mismo instante habria una carrera de lectura entre ellos
# sobre el MISMO archivo -- aceptado por la misma razon que documenta rule-reinject-count.sh:
# nunca corrompe memory/, peor caso es una entrega un poco tarde o temprano.

# Carpeta del script sin fork de dirname (F2a). Sin barra en $0 es ".", como dirname.
case "$0" in */*) _BIN="${0%/*}"; _BIN="${_BIN:-/}" ;; *) _BIN=. ;; esac
source "$_BIN/resolve-project-dir.sh"

# Nombre de la carpeta de estado, = `echo "$CLAUDE_PROJECT_DIR" | sed 's/[^A-Za-z0-9]/-/g'` sin fork (F2a).
# Solo sin fork si la ruta es ASCII o el locale cuenta bytes: MEDIDO (2026-12-21) que con en_US.UTF-8 el
# rango [A-Za-z] de GNU sed acepta letras con acento ("año" queda "año") y bash las cambia por "-". Una
# ruta con acentos sigue por el sed de antes, para que todos los hooks den la misma carpeta.
_encoded() {
  local _p="$CLAUDE_PROJECT_DIR" _chars _bytes _lc="${LC_ALL-__sin_lc_all__}"
  _chars=${#_p}
  LC_ALL=C; _bytes=${#_p}
  if [ "$_lc" = __sin_lc_all__ ]; then unset LC_ALL; else LC_ALL="$_lc"; fi
  if [ "$_chars" = "$_bytes" ]; then
    ENCODED="${_p//[^ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789]/-}"
  else
    ENCODED=$(echo "$_p" | sed 's/[^A-Za-z0-9]/-/g')
  fi
}

if [ -f "$MEMORY_PROJECT_DIR/memory/_pendientes.md" ]; then
  MEMORY_DIR="$MEMORY_PROJECT_DIR/memory"
elif [ -d "$HOME/.claude/projects" ]; then
  _encoded
  AUTO_DIR="$HOME/.claude/projects/$ENCODED/memory"
  [ -f "$AUTO_DIR/_pendientes.md" ] && MEMORY_DIR="$AUTO_DIR"
fi
[ -z "$MEMORY_DIR" ] && exit 0

INTERVAL="${THREET_RULE_REINJECT_INTERVAL:-25}"
case "$INTERVAL" in ''|*[!0-9]*) exit 0 ;; esac
[ "$INTERVAL" -le 0 ] && exit 0

WINDOW_COUNT="${THREET_RULE_REINJECT_COUNT:-6}"
case "$WINDOW_COUNT" in ''|*[!0-9]*) WINDOW_COUNT=6 ;; esac
[ "$WINDOW_COUNT" -le 0 ] && exit 0

# session_id sin python (2.133.0, F2a del plan de rendimiento): python3 -c costaba ~45 ms en el hook
# que mas se dispara (170 k veces en 30 dias). MEDIDO con `claude -p` (2026-12-21): en UserPromptSubmit,
# PreToolUse y PostToolUse el JSON empieza por {"session_id":"...". La expresion va ANCLADA al inicio:
# un "session_id": dentro de tool_input o tool_response no puede ser la primera clave, asi que no engana.
# Si el JSON no empieza asi (otro orden, espacios, escapes), cae al python de antes: nunca deja de contar.
SESSION_ID=""
if [[ "${_HOOK_INPUT:0:512}" =~ ^\{[[:space:]]*\"session_id\"[[:space:]]*:[[:space:]]*\"([^\"\\]+)\" ]]; then
  SESSION_ID="${BASH_REMATCH[1]}"
else
  SESSION_ID=$(printf '%s' "$_HOOK_INPUT" | python3 -c "import json,sys;print(json.load(sys.stdin).get('session_id',''))" 2>/dev/null)
fi
[ -z "$SESSION_ID" ] && exit 0

_encoded
STATE_DIR="$HOME/.claude/projects/$ENCODED"
[ -d "$STATE_DIR" ] || mkdir -p "$STATE_DIR" 2>/dev/null
# Un id que ya es seguro (todo UUID) se usa tal cual, sin fork; uno con otros caracteres sigue
# pasando por el mismo tr de antes (tr cuenta bytes y bash caracteres: no son intercambiables).
case "$SESSION_ID" in
  *[!ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-]*)
    SAFE_ID=$(printf '%s' "$SESSION_ID" | LC_ALL=C tr -c 'A-Za-z0-9_-' '-') ;;
  *) SAFE_ID="$SESSION_ID" ;;
esac
STATEFILE="$STATE_DIR/.rule-reinject-$SAFE_ID"

# En un grupo: `read ... < f 2>/dev/null` abre f ANTES de silenciar stderr, y un archivo de estado
# ausente (directorio sin permiso, p. ej. el sandbox de codex) escupia "No such file" al prompt.
{ read -r COUNT DELIVERED < "$STATEFILE"; } 2>/dev/null
case "$COUNT" in ''|*[!0-9]*) COUNT=0 ;; esac
case "$DELIVERED" in ''|*[!0-9]*) DELIVERED=0 ;; esac

DUE=$((COUNT / INTERVAL))
[ "$DUE" -le "$DELIVERED" ] && exit 0   # nada nuevo que entregar

LEARNINGS_FILE="$MEMORY_DIR/_learnings.md"
# Memoria partida (plan-learnings-subindices): el Quick Reference vive en su sub-indice.
[ -f "$MEMORY_DIR/_learnings/quick-reference.md" ] && LEARNINGS_FILE="$MEMORY_DIR/_learnings/quick-reference.md"
[ -f "$LEARNINGS_FILE" ] || exit 0

OUTPUT=$(LM_DIR="$(cd "$(dirname "$0")" 2>/dev/null && pwd)" LEARNINGS_FILE="$LEARNINGS_FILE" WINDOW_COUNT="$WINDOW_COUNT" OFFSET=$((DELIVERED * WINDOW_COUNT)) python3 <<'PYEOF' 2>/dev/null
import os, re, sys

# La marca de enlace `<!-- regla: ... -->` (2.51.0) no es para el agente: se quita con el mismo
# lector que la escribe. Sin learning_marks a mano, se quita cualquier comentario HTML final.
sys.dont_write_bytecode = True   # sin __pycache__ dentro del plugin instalado
try:
    if not os.environ.get("LM_DIR"):
        raise ImportError("sin LM_DIR")
    sys.path.insert(0, os.environ["LM_DIR"])
    from learning_marks import sin_regla_qr
except Exception:
    def sin_regla_qr(t):
        return re.sub(r"[ \t]*<!--.*?-->[ \t]*$", "", t)

path = os.environ["LEARNINGS_FILE"]
window = int(os.environ["WINDOW_COUNT"])
offset = int(os.environ["OFFSET"])

try:
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()
except OSError:
    raise SystemExit(0)

start = None
for i, l in enumerate(lines):
    if l.strip().lower().startswith("## quick reference"):
        start = i + 1
        break
if start is None:
    raise SystemExit(0)

rules = []
for l in lines[start:]:
    s = l.strip()
    if s.startswith("## "):
        break
    if re.match(r"^\d+\.\s", s):
        rules.append(sin_regla_qr(s))

if not rules:
    raise SystemExit(0)

n = len(rules)
idx = offset % n
picked = [rules[(idx + i) % n] for i in range(min(window, n))]

print("RECORDATORIO PERIÓDICO (3-tier) — reglas críticas del proyecto, para no perderlas de vista "
      "en un tramo largo sin prompts nuevos:")
for r in picked:
    print(f"  - {r}")
PYEOF
)

# Solo actualiza el puntero (y solo imprime) si de verdad hubo algo que mostrar -- si
# _learnings.md no tiene Quick Reference o quedo vacia (memory recien creada, por ejemplo) no
# queremos "gastar" la entrega ni avanzar el offset de una rotacion que nunca se mostro.
if [ -n "$OUTPUT" ]; then
  printf '%s\n' "$OUTPUT"
  { printf '%s %s\n' "$COUNT" "$((DELIVERED + 1))" > "$STATEFILE"; } 2>/dev/null
fi

exit 0
