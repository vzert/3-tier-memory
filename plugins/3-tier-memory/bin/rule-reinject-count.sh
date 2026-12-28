#!/bin/bash

# Salida de python en UTF-8 SIEMPRE. Ver bin/recall.sh para la medicion original (CI 2026-09-12).
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8

# sella-huellas: no (hook de conteo: solo escribe su propio archivo de estado, fuera de memory/)
# 3-tier-memory plugin: PostToolUse hook (matcher "", todas las tools) — contador de tool calls
# para la reinyeccion periodica de reglas criticas (v2.26.0, plan [[plans/plan-rule-reinjection]]).
#
# SOLO CUENTA. NO IMPRIME NADA UTIL A PROPOSITO: un PostToolUse que imprime texto plano y sale 0
# no llega al agente (medido con `claude -p`, ver bin/journal-guard.sh y
# bin/bash-journal-nudge.sh — el mismo hallazgo que obligo a bash-journal-nudge.sh a separar
# "detectar" de "entregar"). La entrega real la hace bin/rule-reinject-nudge.sh en el siguiente
# UserPromptSubmit, el mismo canal que ya usa bin/recall.sh.
#
# Estado por SESION, no por proyecto: dos sesiones concurrentes en el mismo proyecto no deben
# compartir contador (la misma razon de fondo que motivo el journal de eventos). El archivo vive
# en el STATE_DIR per-maquina que ya usa context-nudge.sh, fuera de memory/, nunca se commitea.
#
# Limite aceptado: tool calls PARALELOS dentro de un mismo turno pueden pisarse este incremento
# (dos procesos, mismo archivo, sin lock). Peor caso: el aviso llega un poco tarde o temprano.
# Nunca corrompe memory/ (este archivo no vive ahi). No se agrega locking por proporcionalidad.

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

# Solo cuenta si hay un sistema de memoria de verdad (mismo criterio que los demas hooks).
_encoded
if [ ! -f "$MEMORY_PROJECT_DIR/memory/_pendientes.md" ] \
   && [ ! -f "$HOME/.claude/projects/$ENCODED/memory/_pendientes.md" ]; then
  exit 0
fi

INTERVAL="${THREET_RULE_REINJECT_INTERVAL:-25}"
case "$INTERVAL" in
  ''|*[!0-9]*) exit 0 ;;   # no numerico -> no cuenta (fail-safe, nunca truena)
esac
[ "$INTERVAL" -le 0 ] && exit 0   # 0 = desactivado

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

STATE_DIR="$HOME/.claude/projects/$ENCODED"
[ -d "$STATE_DIR" ] || mkdir -p "$STATE_DIR" 2>/dev/null
# Un id que ya es seguro (todo UUID) se usa tal cual, sin fork; uno con otros caracteres sigue
# pasando por el mismo tr de antes (tr cuenta bytes y bash caracteres: no son intercambiables). LC_ALL=C: el tr de macOS
# cuenta caracteres en UTF-8, y el nombre del archivo dependia del locale (2.137.1).
case "$SESSION_ID" in
  *[!ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-]*)
    SAFE_ID=$(printf '%s' "$SESSION_ID" | LC_ALL=C tr -c 'A-Za-z0-9_-' '-') ;;
  *) SAFE_ID="$SESSION_ID" ;;
esac
STATEFILE="$STATE_DIR/.rule-reinject-$SAFE_ID"

# En un grupo: ver rule-reinject-nudge.sh (el < se abre antes que el 2>/dev/null).
{ read -r COUNT DELIVERED < "$STATEFILE"; } 2>/dev/null
case "$COUNT" in ''|*[!0-9]*) COUNT=0 ;; esac
case "$DELIVERED" in ''|*[!0-9]*) DELIVERED=0 ;; esac

COUNT=$((COUNT + 1))
{ printf '%s %s\n' "$COUNT" "$DELIVERED" > "$STATEFILE"; } 2>/dev/null

exit 0
