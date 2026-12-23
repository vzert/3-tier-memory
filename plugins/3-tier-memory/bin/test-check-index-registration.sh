#!/bin/bash
# Prueba de bin/check-index-registration.sh (PostToolUse Write|Edit): avisa si un archivo nuevo de
# memory/ no esta en su indice. 2.132.0 (F2f): sin `memory` en el JSON crudo sale antes de jq.
# sella-huellas: no (trabaja sobre un proyecto temporal)
set -u
BIN="$(cd "$(dirname "$0")" && pwd)"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
export HOME="$T/home"; mkdir -p "$HOME"
pass=0; fail=0
chk() { if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "  ok  $1"; else fail=$((fail+1)); echo "  FALLA $1: esperaba '$2', salio '$3'"; fi; }
if ! command -v jq >/dev/null 2>&1; then
  echo "  SKIP check-index-registration: sin jq el hook nunca avisa"
  echo; echo "pass=$pass fail=$fail"; exit 0
fi
P="$T/proj"; M="$P/memory"; mkdir -p "$M/sessions"
printf '# Memoria\n' > "$M/MEMORY.md"
printf -- '# Sesiones\n- [[sessions/2026-12-01-registrada]]\n' > "$M/_session-index.md"
hook() {   # $1 = file_path tal cual va en el JSON (puede llevar escapes)
  printf '{"session_id":"s","cwd":"%s","hook_event_name":"PostToolUse","tool_name":"Write","tool_input":{"file_path":"%s","content":"x"}}' "$P" "$1" \
    | CLAUDE_PROJECT_DIR="$P" bash "$BIN/check-index-registration.sh" 2>&1
}
chk "ficha sin registrar: avisa" 1 "$(hook "$M/sessions/2026-12-02-nueva.md" | grep -c 'NO registrado en _session-index.md')"
chk "ficha registrada: calla" "" "$(hook "$M/sessions/2026-12-01-registrada.md")"
chk "archivo fuera de memory/: calla" "" "$(hook "$P/src/app.py")"
SHIM="$T/shim"; mkdir -p "$SHIM"; REALJQ=$(command -v jq)
printf '#!/bin/bash\necho x >> "%s"\nexec "%s" "$@"\n' "$T/jq-llamadas" "$REALJQ" > "$SHIM/jq"; chmod +x "$SHIM/jq"
jq_veces() { : > "$T/jq-llamadas"; PATH="$SHIM:$PATH" hook "$1" >/dev/null; wc -l < "$T/jq-llamadas" | tr -d ' '; }
chk "fuera de memory/: no lanza jq" 0 "$(jq_veces "$P/src/app.py")"
chk "dentro de memory/: si lo lanza" 1 "$(jq_veces "$M/sessions/2026-12-02-nueva.md")"
E="${M%/memory}/\\u006demory/sessions/2026-12-03-escapada.md"
chk "ruta con la m de memory escapada en el JSON: avisa igual que antes" 1 "$(hook "$E" | grep -c 'NO registrado')"
echo; echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
