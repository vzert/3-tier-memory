#!/bin/bash
# sella-huellas: no (hook de solo lectura)
# 3-tier-memory plugin: PreCompact hook
# Injects urgent checkpoint reminder before context compaction

source "$(dirname "$0")/resolve-project-dir.sh"

# Detect memory directory
if [ -f "$MEMORY_PROJECT_DIR/memory/_pendientes.md" ]; then
  MEMORY_DIR="$MEMORY_PROJECT_DIR/memory"
elif [ -d "$HOME/.claude/projects" ]; then
  ENCODED=$(echo "$CLAUDE_PROJECT_DIR" | sed 's/[^A-Za-z0-9]/-/g')
  AUTO_DIR="$HOME/.claude/projects/$ENCODED/memory"
  if [ -f "$AUTO_DIR/_pendientes.md" ]; then
    MEMORY_DIR="$AUTO_DIR"
  fi
fi

# Exit silently if no memory system found
[ -z "$MEMORY_DIR" ] && exit 0

# F2d (2.133.0): tras compactar el modelo ya no tiene lo mostrado: se reinicia el estado de deduplicacion de recall de esta sesion (ver recall-dedup.sh).
# Sin estado (la dedup viene apagada por defecto) no hace nada.
source "$(dirname "$0")/recall-dedup.sh"
recall_dedup_reiniciar "$HOME/.claude/projects/$(echo "$CLAUDE_PROJECT_DIR" | sed 's/[^A-Za-z0-9]/-/g')"

echo "COMPACTACION INMINENTE — el contexto se resume solo y la sesion sigue: no es razon para cerrar, para proponer /checkpoint-3t ni para dejar trabajo para despues. Sigue con la tarea."
echo "Solo si el usuario pidio guardar o se va: /checkpoint-3t (Step 3b le propone los pendientes nuevos y guarda solo los que apruebe; no edites memory/_pendientes.md a mano)."
