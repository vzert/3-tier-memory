#!/bin/bash
# Prueba de la deduplicacion de recall por sesion (2.133.0, F2d; bin/recall-dedup.sh y
# bin/recall_rank.py). Apagada por defecto: aqui se prueba que apagada no cambia nada y que encendida
# no repite, nunca pierde una linea nueva, respeta la ventana y se reinicia donde debe.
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
printf -- '---\ntype: index\n---\n# Pendientes\n\n## Media prioridad\n\n' > "$M/_pendientes.md"
for i in 01 02 03 04 05 06 07 08 09; do
  printf -- '- [ ] Revisar compactador journal indice numero %s — _creado: 2026-12-%s_ — _id: p-00000000%s_\n' "$i" "$i" "$i" >> "$M/_pendientes.md"
done
printf -- '---\ntype: index\n---\n# Learnings\n\n## Quick Reference\n\n1. **x** — y\n' > "$M/_learnings.md"
ENC=$(echo "$P" | sed 's/[^A-Za-z0-9]/-/g'); SD="$HOME/.claude/projects/$ENC"

recall() {   # $1 = sesion, $2 = prompt -> salida de recall.sh
  python3 -c "import json,sys;print(json.dumps({'session_id':sys.argv[2],'cwd':sys.argv[1],'hook_event_name':'UserPromptSubmit','prompt':sys.argv[3]},separators=(',',':')))" "$P" "$1" "$2" \
    | CLAUDE_PROJECT_DIR="$P" bash "$BIN/recall.sh" 2>/dev/null
}
lineas() { printf '%s\n' "$1" | grep -c '^  - \[' || true; }
Q="revisa el compactador del journal y su indice"

echo "== apagada: la salida de siempre, sin estado =="
A1=$(recall sA "$Q"); A2=$(recall sA "$Q")
chk "sin la variable: el mismo prompt repite las mismas 4" "4 4" "$(lineas "$A1") $(lineas "$A2")"
chk "y no deja estado" 0 "$(ls -A "$SD" | grep -c '^\.3t-sess-')"
for v in 0 3 si; do
  O=$(THREET_RECALL_DEDUP=$v recall sA "$Q"); O2=$(THREET_RECALL_DEDUP=$v recall sA "$Q")
  chk "THREET_RECALL_DEDUP=$v: igual que apagada" "1 1" "$([ "$O" = "$A1" ] && echo 1 || echo 0) $([ "$O2" = "$A1" ] && echo 1 || echo 0)"
done
chk "y tampoco deja estado" 0 "$(ls -A "$SD" | grep -c '^\.3t-sess-')"

echo "== encendida: quita lo ya mostrado, sin poner otra en su lugar =="
export THREET_RECALL_DEDUP=2
items() { printf '%s\n' "$1" | grep '^  - \[' || true; }
D1=$(recall sB "$Q")
chk "primer prompt: igual que apagada" 1 "$([ "$D1" = "$A1" ] && echo 1 || echo 0)"
D2=$(recall sB "$Q")
chk "el mismo prompt otra vez: no sale nada, ni la cabecera" "" "$D2"
Q2="indice numero 01 02 03 del journal"
A_Q2=$(THREET_RECALL_DEDUP= recall sApagada "$Q2")
D_Q2=$(recall sB "$Q2")
ESPERA=$(items "$A_Q2" | while IFS= read -r l; do printf '%s\n' "$D1" | grep -qxF -- "$l" || printf '%s\n' "$l"; done)
chk "prompt que solapa: salen justo sus 4 de siempre menos las ya vistas, en su orden" "$ESPERA" "$(items "$D_Q2")"
chk "y hay de las dos clases en la prueba (no es vacua)" "1 1" "$([ -n "$ESPERA" ] && echo 1 || echo 0) $([ "$(lineas "$A_Q2")" -gt "$(lineas "$D_Q2")" ] && echo 1 || echo 0)"
chk "ninguna linea sale dos veces en la sesion" 0 "$(printf '%s\n%s\n%s\n' "$D1" "$D2" "$D_Q2" | grep '^  - \[' | sort | uniq -d | wc -l | tr -d ' ')"

echo "== otra sesion no se mezcla =="
chk "sesion C ve sus 4 aunque B ya las vio" 1 "$([ "$(recall sC "$Q")" = "$A1" ] && echo 1 || echo 0)"

echo "== ventana de 20 turnos (THREET_RECALL_DEDUP=1) =="
export THREET_RECALL_DEDUP=1
W1=$(recall sW "$Q")
for i in $(seq 2 20); do recall sW "otra cosa sin relacion $i" >/dev/null; done
W21=$(recall sW "$Q")
chk "turno 21: las del turno 1 vuelven a salir, 20 turnos despues" 1 "$([ "$W21" = "$W1" ] && echo 1 || echo 0)"
chk "turno 22: las del 21 vuelven a callar" "" "$(recall sW "$Q")"
recall sX "$Q" >/dev/null; for i in $(seq 2 19); do recall sX "nada $i" >/dev/null; done
chk "turno 20: las del turno 1 siguen calladas, 19 turnos despues" "" "$(recall sX "$Q")"
export THREET_RECALL_DEDUP=2
recall sY "$Q" >/dev/null; for i in $(seq 2 25); do recall sY "nada $i" >/dev/null; done
chk "sin ventana (=2): ni a los 25 turnos vuelven" "" "$(recall sY "$Q")"

echo "== reinicio: SessionStart, PreCompact y SessionEnd =="
export THREET_RECALL_DEDUP=2
hook() {   # $1 script, $2 sesion
  python3 -c "import json,sys;print(json.dumps({'session_id':sys.argv[2],'cwd':sys.argv[1],'hook_event_name':'x','source':'startup'},separators=(',',':')))" "$P" "$2" \
    | CLAUDE_PROJECT_DIR="$P" bash "$BIN/$1" >/dev/null 2>&1
}
recall sR "$Q" >/dev/null; recall sR "$Q" >/dev/null
chk "antes del reinicio: hay estado" 1 "$([ -f "$SD/.3t-sess-sR" ] && echo 1 || echo 0)"
hook session-start.sh sR
chk "SessionStart borra el estado de su sesion" 0 "$([ -f "$SD/.3t-sess-sR" ] && echo 1 || echo 0)"
chk "y recall vuelve a mostrar las 4 primeras" 1 "$([ "$(recall sR "$Q")" = "$A1" ] && echo 1 || echo 0)"
recall sR "$Q" >/dev/null; hook pre-compact.sh sR
chk "PreCompact borra el estado" 0 "$([ -f "$SD/.3t-sess-sR" ] && echo 1 || echo 0)"
recall sR "$Q" >/dev/null; recall sB "$Q" >/dev/null; hook session-end.sh sR
chk "SessionEnd borra el de su sesion" 0 "$([ -f "$SD/.3t-sess-sR" ] && echo 1 || echo 0)"
chk "y no el de otra" 1 "$([ -f "$SD/.3t-sess-sB" ] && echo 1 || echo 0)"
printf 'turno 1\n' > "$SD/.3t-sess-viejo"; python3 -c "import os,sys,time;t=time.time()-8*86400;os.utime(sys.argv[1],(t,t))" "$SD/.3t-sess-viejo"
hook session-start.sh sNueva
chk "SessionStart borra los de mas de 7 dias" 0 "$([ -f "$SD/.3t-sess-viejo" ] && echo 1 || echo 0)"
chk "y deja los recientes de otras sesiones" 1 "$([ -f "$SD/.3t-sess-sB" ] && echo 1 || echo 0)"

echo "== estado ilegible o sin session_id: no truena =="
printf '\377\376basura\nturno x\nvisto\n' > "$SD/.3t-sess-sZ"
chk "estado basura: muestra las 4 y sale 0" 4 "$(lineas "$(recall sZ "$Q")")"
O=$(printf '{"cwd":"%s","prompt":"%s"}' "$P" "$Q" | CLAUDE_PROJECT_DIR="$P" bash "$BIN/recall.sh" 2>&1)
chk "sin session_id: la salida de siempre" 1 "$([ "$O" = "$A1" ] && echo 1 || echo 0)"

echo
echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
