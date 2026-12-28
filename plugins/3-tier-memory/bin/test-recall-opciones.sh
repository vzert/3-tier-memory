#!/bin/bash
# Prueba de THREET_RECALL_PIE=corto y THREET_RECALL_K (2.137.0; bin/recall.sh y bin/recall_rank.py).
# Apagadas por defecto: aqui se prueba que apagadas no cambian nada, que el pie corto no cambia que
# reglas salen, y que K recorta la lista sin reordenarla, con deduplicacion y sin ella.
#
# sella-huellas: no (trabaja sobre memorias temporales)
set -u
BIN="$(cd "$(dirname "$0")" && pwd)"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
export HOME="$T/home"; mkdir -p "$HOME/.claude/projects"
unset THREET_RECALL_DEDUP THREET_RECALL_PIE THREET_RECALL_K
pass=0; fail=0
chk() { if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "  ok  $1"; else fail=$((fail+1)); echo "  FALLA $1: esperaba '$2', salio '$3'"; fi; }

P="$T/proj"; M="$P/memory"; mkdir -p "$M/sessions" "$M/learnings"
{ printf -- '---\ntype: index\n---\n# Pendientes\n\n## Media prioridad\n\n'
  for i in 1 2 3 4 5; do printf -- '- [ ] Pintar fachada azul numero %s — _creado: 2026-12-01_ — _id: p-000000000%s_\n' "$i" "$i"; done
} > "$M/_pendientes.md"
printf -- '---\ntype: index\n---\n# Learnings\n\n## Quick Reference\n\n1. **x** — y\n' > "$M/_learnings.md"
{ printf -- '---\ntype: learning\n---\n# Gate\n\n## Reglas\n\n'
  for i in 1 2 3 4 5 6; do printf '%s. **Revisar el compactador caso %s** — el journal y su indice van juntos.\n' "$i" "$i"; done
} > "$M/learnings/gate.md"

recall() {   # $1 = sesion, $2 = prompt -> salida de recall.sh
  python3 -c "import json,sys;print(json.dumps({'session_id':sys.argv[2],'cwd':sys.argv[1],'hook_event_name':'UserPromptSubmit','prompt':sys.argv[3]},separators=(',',':')))" "$P" "$1" "$2" \
    | CLAUDE_PROJECT_DIR="$P" bash "$BIN/recall.sh" 2>/dev/null | tr -d '\r'
}
items() { printf '%s\n' "$1" | grep '^  - \[' || true; }
cuenta() { printf '%s\n' "$1" | grep -c -- "$2" || true; }
Q="revisa el compactador del journal y su indice"; QP="pintar la fachada azul"

echo "== apagadas: la salida de siempre =="
A=$(recall s1 "$Q")
chk "salen 4 reglas, cada una con su ancla" "4 4" "$(cuenta "$A" '^  - \[regla\]') $(cuenta "$A" '^      ↳')"
chk "y la orden entera al final" 1 "$(cuenta "$A" 'type learning.retire')"
for v in largo 1 CORTO; do chk "PIE=$v: igual que apagada" "$A" "$(THREET_RECALL_PIE=$v recall s1 "$Q")"; done
for v in 0 4 5 -1 dos; do chk "K=$v: igual que apagada" "$A" "$(THREET_RECALL_K=$v recall s1 "$Q")"; done

echo "== pie corto =="
C=$(THREET_RECALL_PIE=corto recall s1 "$Q")
chk "corto: ningun renglon con el ancla" 0 "$(cuenta "$C" '↳')"
chk "corto: las mismas reglas, en su orden" "$(items "$A")" "$(items "$C")"
chk "corto: una sola linea de pie, la ultima, que manda a /save-learning" "1 1" "$(cuenta "$C" '/save-learning') $(printf '%s\n' "$C" | tail -n 1 | grep -c '/save-learning')"
chk "corto: sin la orden entera" 0 "$(cuenta "$C" 'journal-emit.py')"
CP=$(THREET_RECALL_PIE=corto recall s1 "$QP")
chk "corto sin reglas: hay pendientes en la salida (no es vacua)" 4 "$(cuenta "$CP" '^  - \[pendiente\]')"
chk "corto sin reglas: sin pie" 0 "$(cuenta "$CP" '/save-learning')"

echo "== cuantas salen =="
for v in 1 2 3; do
  chk "K=$v: salen las $v primeras" "$(items "$A" | head -n "$v")" "$(items "$(THREET_RECALL_K=$v recall s1 "$Q")")"
done
D=$(THREET_RECALL_DEDUP=2 THREET_RECALL_K=2 recall s2 "$Q")
chk "K=2 con dedup: salen las 2 primeras" "$(items "$A" | head -n 2)" "$(items "$D")"
chk "K=2 con dedup, otra vez: nada, no entran la tercera y la cuarta" "" "$(THREET_RECALL_DEDUP=2 THREET_RECALL_K=2 recall s2 "$Q")"

echo "== /save-learning explica el retiro al que manda el pie corto =="
chk "la plantilla trae la orden learning.retire" 1 "$(grep -c -- '--type learning.retire --topic' "$BIN/../templates/save-learning.md")"

echo
echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
