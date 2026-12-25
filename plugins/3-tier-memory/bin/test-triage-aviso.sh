#!/bin/bash
# Prueba de triage-aviso.py y de su linea en session-start.sh (F6 del plan de hilos, H5; 2.132.0).
#
# Lo que defiende:
#   1. la linea sale con mas de 14 dias sin /triage-3t y 10 o mas pendientes sin tocar en 30 dias,
#      y calla con 14 dias o con 9 pendientes;
#   2. sin tocar: un `_revisar` futuro, una fecha reciente en cualquier campo o una linea sin fechas
#      no cuentan; una fecha de 30 dias justos tampoco;
#   3. sin memory/.triage-state.json el punto de partida es el primer dia que la maquina vio el
#      proyecto (calla ese dia y lo apunta); con el estado manda el estado; un estado roto vale
#      como «sin estado» y no rompe nada;
#   4. --marcar la calla el resto del dia; sin --marcar no gasta el dia; al dia siguiente vuelve;
#   5. --guardar-estado (Step 4b de /triage-3t) la calla;
#   6. session-start.sh la lleva a los dos canales en `startup`, una vez al dia; en `compact` no
#      sale ni gasta el dia; con un agente de Paperclip no sale;
#   7. --aviso nunca rompe el arranque: sin _pendientes.md sale 0 y calla.
set -u
BIN="$(cd "$(dirname "$0")" && pwd)"
PLUGIN_ROOT="$(cd "$BIN/.." && pwd)"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
pass=0; fail=0
chk() { if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "  ok  $1"; else fail=$((fail+1)); echo "  FALLA $1: esperaba '$2', salio '$3'"; fi; }
has() { if printf '%s' "$2" | grep -qF -- "$3"; then pass=$((pass+1)); echo "  ok  $1"; else fail=$((fail+1)); echo "  FALLA $1: no encontre '$3' en '$2'"; fi; }
hasnt() { if printf '%s' "$2" | grep -qF -- "$3"; then fail=$((fail+1)); echo "  FALLA $1: no esperaba '$3' en '$2'"; else pass=$((pass+1)); echo "  ok  $1"; fi; }
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8

HOY=2026-12-23
M="$T/memory"; E="$T/estado"
dia() { python3 -c 'import datetime,sys; print((datetime.date.fromisoformat(sys.argv[1])-datetime.timedelta(days=int(sys.argv[2]))).isoformat())' "$HOY" "$1"; }
# memoria N [LINEAS...]: _pendientes.md con N pendientes creados hace 60 dias y las lineas dadas.
memoria() {
  local n="$1"; shift; rm -rf "$M" "$E"; mkdir -p "$M"
  { printf -- '---\ntype: index\n---\n# Pendientes\n\n## Alta prioridad\n\n'
    # Sin `seq`: el de BSD (macOS) cuenta hacia atras con `seq 1 0` y saca dos lineas.
    local i=1; while [ "$i" -le "$n" ]; do printf -- '- [ ] Viejo %s — _creado: %s_ — _id: p-%010d_\n' "$i" "$(dia 60)" "$i"; i=$((i+1)); done
    for l in "$@"; do printf '%s\n' "$l"; done
    printf -- '\n## Media prioridad\n\n## Baja prioridad\n\n## Related\n'; } > "$M/_pendientes.md"
}
inicio() { mkdir -p "$E"; printf '{"inicio": "%s"}' "$(dia "$1")" > "$E/.triage-aviso.json"; }
aviso() { python3 "$BIN/triage-aviso.py" --memory-dir "$M" --aviso --estado-dir "$E" --hoy "${1:-$HOY}" ${2:+"$2"} | tr -d '\r'; }
cuenta() { python3 "$BIN/triage-aviso.py" --memory-dir "$M" --json --estado-dir "$E" --hoy "$HOY" | python3 -c 'import json,sys; print(json.load(sys.stdin)["sin_tocar"])'; }

echo "== 1. umbrales: 15 dias y 10 pendientes avisan; 14 dias o 9 pendientes callan =="
memoria 10; inicio 15
has "10 sin tocar y 15 dias: avisa" "$(aviso)" "TRIAGE: 10 pendientes sin tocar en 30 dias y no consta ningun /triage-3t en 15 dias."
memoria 10; inicio 14
chk "14 dias: calla" "" "$(aviso)"
memoria 9; inicio 15
chk "9 sin tocar: calla" "" "$(aviso)"

echo "== 2. que cuenta como sin tocar =="
memoria 0 \
  "- [ ] Revisar futuro — _creado: $(dia 90)_ — _id: p-a000000001_ — _revisar: $(dia -3)_" \
  "- [ ] Actualizado ayer — _creado: $(dia 90)_ — _id: p-a000000002_ — _actualizado: $(dia 1)_" \
  "- [ ] Retomado hace 5 — _creado: $(dia 90)_ — _id: p-a000000003_ — _retomar: $(dia 5) sessions/x_" \
  "- [ ] Sin fechas — _id: p-a000000004_" \
  "- [ ] Treinta justos — _creado: $(dia 30)_ — _id: p-a000000005_" \
  "- [ ] Treinta y uno — _creado: $(dia 31)_ — _id: p-a000000006_" \
  "- [ ] Revisar vencido viejo — _creado: $(dia 90)_ — _id: p-a000000007_ — _revisar: $(dia 40)_" \
  "- [x] Cerrado viejo — _creado: $(dia 90)_ — _id: p-a000000008_"
chk "solo cuentan el de 31 dias y el revisar vencido viejo" "2" "$(cuenta)"

echo "== 3. punto de partida: estado, primer dia de la maquina, estado roto =="
memoria 12
chk "sin estado ni marca: calla el primer dia" "" "$(aviso)"
chk "y apunta el inicio en la carpeta de estado" "$HOY" "$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["inicio"])' "$E/.triage-aviso.json")"
has "15 dias despues, sin triage: avisa" "$(aviso "$(python3 -c 'import datetime; print((datetime.date(2026,12,23)+datetime.timedelta(days=15)).isoformat())')")" "no consta ningun /triage-3t en 15 dias"
memoria 12; inicio 100
printf '{"ultimo": "%s"}' "$(dia 20)" > "$M/.triage-state.json"
has "con estado de hace 20 dias: avisa con la fecha" "$(aviso)" "el ultimo /triage-3t fue hace 20 dias ($(dia 20))"
printf '{"ultimo": "%s"}' "$(dia 3)" > "$M/.triage-state.json"
chk "con estado de hace 3 dias: calla aunque la maquina lo vea desde hace 100" "" "$(aviso)"
printf '{roto' > "$M/.triage-state.json"
has "estado roto: vale como sin estado (manda el inicio)" "$(aviso)" "no consta ningun /triage-3t en 100 dias"

echo "== 4. una vez al dia =="
memoria 12; inicio 20
has "sin --marcar: avisa" "$(aviso)" "TRIAGE:"
has "sin --marcar no gasta el dia: avisa otra vez" "$(aviso)" "TRIAGE:"
has "con --marcar: avisa" "$(aviso "$HOY" --marcar)" "TRIAGE:"
chk "el mismo dia, otra vez: calla" "" "$(aviso "$HOY" --marcar)"
has "al dia siguiente vuelve" "$(aviso 2026-12-24 --marcar)" "TRIAGE:"

echo "== 5. --guardar-estado la calla =="
memoria 12; inicio 20
has "antes: avisa" "$(aviso)" "TRIAGE:"
G=$(python3 "$BIN/triage-aviso.py" --memory-dir "$M" --guardar-estado --hoy "$HOY")
chk "--guardar-estado lo dice" "triage registrado: $HOY" "$G"
chk "despues: calla" "" "$(aviso)"

echo "== 6. session-start.sh: startup una vez al dia, compact no, Paperclip no =="
P="$T/proj"; rm -rf "$P"; mkdir -p "$P"; M="$P/memory"; memoria 12
H="$T/home"; mkdir -p "$H"
# La carpeta de estado la calcula Python, como el hook: en Windows ve la ruta nativa (C:\\...) y un
# `sed` sobre la ruta POSIX daria otra carpeta (platforms rojo en windows-latest, 2.132.0).
HOME="$H" python3 - "$BIN" "$M" <<'PY'
import json, os, sys
sys.path.insert(0, sys.argv[1])
import tomados
d = os.path.dirname(tomados.ruta_marcas(sys.argv[2])); os.makedirs(d, exist_ok=True)
with open(os.path.join(d, ".triage-aviso.json"), "w", encoding="utf-8", newline="\n") as f:
    json.dump({"inicio": "2026-01-01"}, f)
PY
correr() { local src="$1"; shift; printf '%s' "{\"cwd\":\"$P\",\"source\":\"$src\",\"hook_event_name\":\"SessionStart\"}" \
  | env "$@" HOME="$H" CLAUDE_PROJECT_DIR="$P" CLAUDE_PLUGIN_ROOT="$PLUGIN_ROOT" SKIP_CMD_INSTALL=1 bash "$BIN/session-start.sh" 2>/dev/null; }
campo() { python3 -c 'import json,sys; d=json.load(sys.stdin); print(d.get("hookSpecificOutput",{}).get("additionalContext","") if sys.argv[1]=="a" else d.get("systemMessage",""))' "$1"; }
S=$(correr compact X=1)
hasnt "compact: no hay linea" "$S" "TRIAGE:"
S=$(correr startup PAPERCLIP_RUN_ID=run-1)
hasnt "Paperclip: no hay linea" "$S" "TRIAGE:"
S=$(correr startup X=1)
has "startup tras compact: el compact no gasto el dia (agente)" "$(printf '%s' "$S" | campo a)" "TRIAGE: 12 pendientes sin tocar"
has "persona: la linea" "$(printf '%s' "$S" | campo h)" "TRIAGE: 12 pendientes sin tocar"
S=$(correr startup X=1)
hasnt "segundo startup del dia: calla" "$S" "TRIAGE:"

echo "== 7. nunca rompe =="
rm -rf "$T/vacio"; mkdir -p "$T/vacio"
python3 "$BIN/triage-aviso.py" --memory-dir "$T/vacio" --aviso --estado-dir "$T/e2" >/dev/null 2>&1
chk "sin _pendientes.md: sale 0" "0" "$?"
chk "y calla" "" "$(python3 "$BIN/triage-aviso.py" --memory-dir "$T/vacio" --aviso --estado-dir "$T/e2" 2>&1)"

echo
echo "RESULT: pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
