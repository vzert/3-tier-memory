#!/bin/bash

# Salida de python en UTF-8 SIEMPRE. Ver bin/recall.sh para la medicion original (CI 2026-09-12).
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8

# sella-huellas: no (escribe solo su archivo de marcas, fuera de memory/)
# 3-tier-memory plugin: hook UserPromptSubmit y PostToolUse (Bash|Edit|Write|MultiEdit|NotebookEdit)
# (y Skill, para ver un /checkpoint-3t lanzado por el agente) del «tomado por» (2.88.0, C1 de plans/plan-tomado-por). Marca que sesion viva trabaja cada
# pendiente y avisa a las dos cuando otra ventana viva llega al mismo id. Solo avisa, nunca bloquea.
# La logica y el porque estan en bin/tomados.py.

source "$(dirname "$0")/resolve-project-dir.sh"

# Solo con un sistema de memoria de verdad (mismo criterio que rule-reinject-count.sh).
ENCODED=$(echo "$MEMORY_PROJECT_DIR" | sed 's/[^A-Za-z0-9]/-/g')
if [ ! -f "$MEMORY_PROJECT_DIR/memory/_pendientes.md" ] \
   && [ ! -f "$HOME/.claude/projects/$ENCODED/memory/_pendientes.md" ]; then
  exit 0
fi
MARCAS="$HOME/.claude/projects/$ENCODED/.tomados.json"

# Camino rapido: casi ningun evento nombra un pendiente. Python corre solo si el evento trae un id
# o un session.add o un /checkpoint-3t, o si esta sesion ya tiene una marca (para darle su «te lo tomaron») o ya cerro
# (su prompt siguiente la reabre).
SID=""
[[ "$_HOOK_INPUT" =~ \"session_id\"[[:space:]]*:[[:space:]]*\"([^\"]+)\" ]] && SID="${BASH_REMATCH[1]}"
[ -z "$SID" ] && exit 0
case "$_HOOK_INPUT" in
  *p-[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]*|*session.add*|*checkpoint-3t*) ;;
  *) grep -qsF "\"$SID\"" "$MARCAS" "${MARCAS%.json}.cerradas.json" 2>/dev/null || exit 0 ;;
esac

mkdir -p "$(dirname "$MARCAS")" 2>/dev/null || exit 0
printf '%s' "$_HOOK_INPUT" | python3 -I "$(dirname "$0")/tomados.py" "$MARCAS" "$HOME/.claude/sessions" \
  "$MEMORY_PROJECT_DIR/memory" "$HOME/.claude/projects/$ENCODED/memory" 2>/dev/null
exit 0
