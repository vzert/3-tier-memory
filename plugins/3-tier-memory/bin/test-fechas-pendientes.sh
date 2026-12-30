#!/bin/bash
# Prueba de fechas-pendientes.py: la fecha de lo que /triage-3t deja abierto (2.145.0).
#
# Lo que defiende:
#   1. --ids reparte por el dia habil menos cargado del rango de su prioridad, cuenta lo que ya vence
#      cada dia y lo que asigna en la misma llamada, y da antes el dia al mas viejo;
#   2. no toca el que ya vuelve solo (`_revisar` futuro o `_retomar`); una fecha de hoy o pasada no
#      cuenta; un bloqueado va a hoy+5;
#   3. --cerca se corre al siguiente dia habil con sitio, nunca hacia atras; --fija no se mueve y avisa;
#   4. con el rango lleno sigue hacia adelante; --tope y --evitar mandan;
#   5. --comprobar sale 1 y nombra los abiertos sin fecha; los cerrados no cuentan;
#   6. entradas malas salen con error; nunca escribe en la memoria;
#   7. de punta a punta con los eventos reales, tambien en un `corregir` (update + window).
set -u
BIN="$(cd "$(dirname "$0")" && pwd)"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
pass=0; fail=0
chk() { if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "  ok  $1"; else fail=$((fail+1)); echo "  FALLA $1: esperaba '$2', salio '$3'"; fi; }
has() { if printf '%s' "$2" | grep -qF -- "$3"; then pass=$((pass+1)); echo "  ok  $1"; else fail=$((fail+1)); echo "  FALLA $1: no encontre '$3' en '$2'"; fi; }
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8
unset MEMORY_DIR CLAUDE_CODE_SESSION_ID

M="$T/memory"
# Lunes. Alta: 2027-03-04 (jue) a 2027-03-15 (lun). Media: 2027-03-16 a 2027-03-31.
HOY=2027-03-01
# memoria ALTA MEDIA: las lineas de cada seccion.
memoria() { rm -rf "$M"; mkdir -p "$M/pendientes"
  printf '# Pendientes\n\n## Alta prioridad\n\n%s\n\n## Media prioridad\n\n%s\n\n## Baja prioridad\n' "$1" "$2" > "$M/_pendientes.md"; }
# item N CREADO [COLA]
item() { printf -- '- [ ] Item %s — _creado: %s_ — _id: p-%010d_%s\n' "$1" "$2" "$1" "${3:+ — $3}"; }
# llenos DIA N: N items que ya vencen ese dia
llenos() { local i=1; while [ "$i" -le "$2" ]; do printf -- '- [ ] Otro — _creado: 2027-01-01_ — _revisar: %s_\n' "$1"; i=$((i+1)); done; }
f() { python3 "$BIN/fechas-pendientes.py" --memory-dir "$M" --hoy "$HOY" "$@" 2>&1 | tr -d '\r'; }
rc() { python3 "$BIN/fechas-pendientes.py" --memory-dir "$M" --hoy "$HOY" "$@" >/dev/null 2>&1; echo $?; }
# de ID: la fecha que la salida $O propone para ese item
de() { printf '%s\n' "$O" | sed -n "s/^  p-$(printf '%010d' "$1")  [A-Za-z]*  *\([0-9-]*\( [0-9][0-9]:[0-9][0-9]\)\{0,1\}\)  .*/\1/p"; }

echo "== 1. reparto =="
memoria "$(item 1 2027-02-02; item 2 2027-02-01; llenos 2027-03-04 2; llenos "2027-03-05 10:30" 1)" "$(item 3 2027-01-01)"
O=$(f --ids p-0000000001 p-0000000002 p-0000000003)
chk "el mas viejo, el primer dia vacio (la hora tambien cuenta como carga)" "2027-03-08" "$(de 2)"
chk "el siguiente no repite dia" "2027-03-09" "$(de 1)"
chk "Media va en su rango" "2027-03-16" "$(de 3)"
memoria "$(item 1 2027-02-01; item 2 2027-02-02; item 3 2027-02-03; for d in 04 05 08 09 10 11 12 15; do llenos 2027-03-$d 3; done)" ""
O=$(f --ids p-0000000001 p-0000000002 p-0000000003)
chk "con carga igual, uno por dia" "2027-03-04 2027-03-05 2027-03-08" "$(de 1) $(de 2) $(de 3)"

echo "== 2. los que ya vuelven solos, y los bloqueados =="
memoria "$(item 1 2027-02-01 '_revisar: 2027-03-20_'; item 2 2027-02-01 '_retomar: 2027-02-20 sessions/x_'; item 3 2027-02-01 "_revisar: ${HOY}_"; item 4 2027-02-01 '_bloqueado: infra_')" ""
O=$(f --ids p-0000000001 p-0000000002 p-0000000003 p-0000000004 p-00000000ff)
has "_revisar futuro: se queda" "$O" "p-0000000001  se queda como esta: _revisar 2027-03-20"
has "_retomar: se queda" "$O" "p-0000000002  se queda como esta: tiene _retomar"
chk "fecha de hoy: recibe otra" "2027-03-04" "$(de 3)"
chk "bloqueado: hoy+5 es sabado, pasa al lunes" "2027-03-08" "$(de 4)"
has "uno que no esta abierto se dice" "$O" "p-00000000ff  no esta abierto"

echo "== 3. --cerca y --fija =="
memoria "$(item 1 2027-02-01; item 2 2027-02-01; item 3 2027-02-01; item 4 2027-02-01 '_revisar: 2027-03-10_'; llenos 2027-03-10 10; llenos 2027-03-11 9)" ""
O=$(f --cerca p-0000000001=2027-03-10 p-0000000002=2027-03-10 --fija "p-0000000003=2027-03-10 09:30")
chk "--cerca: al dia siguiente con sitio" "2027-03-11" "$(de 1)"
chk "--cerca: el segundo ya no cabe ahi" "2027-03-12" "$(de 2)"
chk "--fija no se mueve y conserva la hora" "2027-03-10 09:30" "$(de 3)"
has "--fija avisa de la carga" "$O" "⚠ dia cargado"
has "dice por que lo movio" "$O" "movida: 2027-03-10 ya tiene"
memoria "$(item 4 2027-02-01 '_revisar: 2027-03-10_'; llenos 2027-03-10 9)" ""
O=$(f --cerca p-0000000004=2027-03-10)
chk "el que ya estaba ese dia no se cuenta a si mismo" "2027-03-10" "$(de 4)"

echo "== 4. rango lleno, --tope y --evitar =="
memoria "$(item 1 2027-02-01; for d in 04 05 08 09 10 11 12 15; do llenos 2027-03-$d 2; done)" ""
O=$(f --tope 2 --ids p-0000000001); chk "rango lleno: sigue adelante" "2027-03-16" "$(de 1)"
O=$(f --ids p-0000000001); chk "con el tope de siempre cabe en el rango" "2027-03-04" "$(de 1)"
O=$(f --evitar 2027-03-04 --ids p-0000000001); chk "--evitar salta el dia" "2027-03-05" "$(de 1)"

echo "== 4b. --prioridad: reparte con la nueva (2.146.0) =="
memoria "" "$(item 1 2027-02-01; item 2 2027-02-01)"
O=$(f --ids p-0000000001 p-0000000002 --prioridad p-0000000001=Alta)
chk "el que sube a Alta va al rango de Alta" "2027-03-04" "$(de 1)"
chk "el otro sigue en el de Media" "2027-03-16" "$(de 2)"
chk "prioridad que no existe" "1" "$(rc --ids p-0000000001 --prioridad p-0000000001=Urgente)"
chk "prioridad de un id que no se fecha" "1" "$(rc --ids p-0000000001 --prioridad p-0000000002=Alta)"

echo "== 5. --comprobar =="
memoria "$(item 1 2027-02-01; item 2 2027-02-01 '_revisar: 2027-03-20_'; item 3 2027-02-01 '_revisar: 2027-02-20_')" ""
O=$(f --comprobar p-0000000001 p-0000000002 p-0000000003 p-00000000ff)
has "cuenta" "$O" "abiertos: 3 de 4 · sin fecha: 2"
has "nombra el que no tiene" "$O" "p-0000000001  Alta  sin _revisar"
has "y el que la tiene pasada" "$O" "p-0000000003  Alta  su fecha ya llego (2027-02-20)"
chk "sale 1" "1" "$(rc --comprobar p-0000000001)"
chk "sale 0 si no falta ninguno" "0" "$(rc --comprobar p-0000000002 p-00000000ff)"

echo "== 6. entradas malas, y no escribe =="
ANTES=$(cat "$M/_pendientes.md")
chk "fecha irreal" "1" "$(rc --cerca p-0000000001=2027-02-30)"
chk "fecha pasada" "1" "$(rc --fija p-0000000001=2027-02-20)"
chk "hora irreal" "1" "$(rc --fija 'p-0000000001=2027-03-20 25:00')"
chk "id en dos listas" "1" "$(rc --ids p-0000000001 --cerca p-0000000001=2027-03-20)"
chk "id sin forma" "1" "$(rc --ids sin-id-0123456789)"
chk "sin nada que hacer" "1" "$(rc)"
chk "la memoria sigue igual" "$ANTES" "$(cat "$M/_pendientes.md")"
chk "y sin journal" "no" "$([ -d "$M/.journal" ] && echo si || echo no)"

echo "== 7. de punta a punta: window, y update + window =="
rm -rf "$M"; mkdir -p "$M/pendientes"
printf '# Pendientes\n\n## Alta prioridad\n\n## Media prioridad\n\n## Baja prioridad\n' > "$M/_pendientes.md"
E() { python3 "$BIN/journal-emit.py" --memory-dir "$M" "$@" 2>/dev/null | tr -d '\r'; }
C() { python3 "$BIN/journal-compact.py" --memory-dir "$M" 2>&1 | tr -d '\r'; }
A=$(E --type pendiente.add --text "uno que sigue abierto" --prioridad Media --origen "[[sessions/2026-01-01-y]]" --creado 2026-01-01)
B=$(E --type pendiente.add --text "otro con texto falso" --prioridad Media --origen "[[sessions/2026-01-01-y]]" --creado 2026-01-02)
C >/dev/null
real() { python3 "$BIN/fechas-pendientes.py" --memory-dir "$M" "$@" | tr -d '\r'; }
O=$(real --ids "$A" "$B")
fa=$(printf '%s\n' "$O" | sed -n "s/^  $A  [A-Za-z]*  *\([0-9-]*\)  .*/\1/p"); fb=$(printf '%s\n' "$O" | sed -n "s/^  $B  [A-Za-z]*  *\([0-9-]*\)  .*/\1/p")
E --type pendiente.window --id "$A" --revisar "$fa" >/dev/null
E --type pendiente.update --id "$B" --text "otro con el texto bueno" --prioridad Alta >/dev/null
E --type pendiente.window --id "$B" --revisar "$fb" >/dev/null
has "sin cuarentena" "$(C)" "quarantined=0"
has "el corregido lleva texto y fecha" "$(grep "$B" "$M/_pendientes.md")" "_revisar: ${fb}_"
has "y el texto nuevo" "$(grep "$B" "$M/_pendientes.md")" "otro con el texto bueno"
has "comprobar: nada sin fecha" "$(real --comprobar "$A" "$B")" "sin fecha: 0"

echo
echo "RESULT: pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
