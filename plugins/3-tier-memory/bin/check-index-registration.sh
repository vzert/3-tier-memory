#!/bin/bash
# sella-huellas: no (hook de solo lectura: compara y avisa)
# 3-tier-memory plugin: PostToolUse hook (Write|Edit)
# Detects files written to memory/ subdirectories that aren't registered in their index

# Carpeta del script sin fork de dirname (2.131.0, F2f). Sin barra en $0 es ".", como dirname.
case "$0" in */*) _BIN="${0%/*}"; _BIN="${_BIN:-/}" ;; *) _BIN=. ;; esac
source "$_BIN/resolve-project-dir.sh"
INPUT="$_HOOK_INPUT"
# F2f (2.131.0): sin `memory` en el JSON crudo, la ruta no puede caer en memory/ y jq sobra (+7 ms
# en cada Write/Edit). Un `\u` en el JSON puede esconder letras escapadas: entonces se decide con jq,
# como antes. `\/` no esconde nada: la palabra `memory` sigue a la vista.
case "$INPUT" in
  *memory*|*'\u'*) ;;
  *) exit 0 ;;
esac
FILE_PATH=$(echo "$INPUT" | jq -r '.tool_input.file_path // empty')

# Exit if no file path or not in a memory directory
[ -z "$FILE_PATH" ] && exit 0
[[ "$FILE_PATH" != *"/memory/"* ]] && exit 0

# Detect memory directory
if [ -f "$MEMORY_PROJECT_DIR/memory/MEMORY.md" ]; then
  MEMORY_DIR="$MEMORY_PROJECT_DIR/memory"
elif [ -d "$HOME/.claude/projects" ]; then
  ENCODED=$(echo "$CLAUDE_PROJECT_DIR" | sed 's/[^A-Za-z0-9]/-/g')
  AUTO_DIR="$HOME/.claude/projects/$ENCODED/memory"
  if [ -f "$AUTO_DIR/MEMORY.md" ]; then
    MEMORY_DIR="$AUTO_DIR"
  fi
fi

[ -z "$MEMORY_DIR" ] && exit 0

BASENAME=$(basename "$FILE_PATH" .md)
INDEX_FILE=""

if [[ "$FILE_PATH" == *"memory/plans/"* ]]; then
  INDEX_FILE="$MEMORY_DIR/_plans-index.md"
elif [[ "$FILE_PATH" == *"memory/research/"* ]]; then
  INDEX_FILE="$MEMORY_DIR/_research-index.md"
elif [[ "$FILE_PATH" == *"memory/sessions/"* ]]; then
  INDEX_FILE="$MEMORY_DIR/_session-index.md"
elif [[ "$FILE_PATH" == *"memory/learnings/"* ]]; then
  INDEX_FILE="$MEMORY_DIR/_learnings.md"
elif [[ "$FILE_PATH" == *"memory/pendientes/"* ]]; then
  INDEX_FILE="$MEMORY_DIR/_pendientes.md"
fi

# Memoria partida (plan-learnings-subindices): la fila del topic vive en _learnings/topics.md.
EXTRA_FILE=""
[ "$INDEX_FILE" = "$MEMORY_DIR/_learnings.md" ] && [ -f "$MEMORY_DIR/_learnings/topics.md" ] && EXTRA_FILE="$MEMORY_DIR/_learnings/topics.md"
if [ -n "$INDEX_FILE" ] && [ -n "$BASENAME" ]; then
  if ! grep -q "$BASENAME" "$INDEX_FILE" ${EXTRA_FILE:+"$EXTRA_FILE"} 2>/dev/null; then
    echo "Archivo '$BASENAME' creado en memory/ pero NO registrado en $(basename "$INDEX_FILE"). Registrarlo ahora."
  fi
fi

exit 0
