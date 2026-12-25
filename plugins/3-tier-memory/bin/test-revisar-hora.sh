#!/bin/bash
# `_revisar` con hora opcional: `_revisar: AAAA-MM-DD HH:MM_` (2.123.0). La pide un despertador que
# mira los pendientes cada 15 min. Que tiene que cumplir:
# - el emisor y el compactador la aceptan en add, window y block, la escriben igual y rechazan una
#   hora irreal; la ventana nueva reemplaza a la vieja tenga hora o no (nunca dos `_revisar`);
# - los lectores que trabajan por dia ven el mismo dia que sin la hora. Antes su regex exigia `_` tras
#   la fecha y el pendiente quedaba «sin fecha» en silencio. El caso 4 recorre TODAS las regex de
#   `_revisar:` de bin/ para que un lector nuevo no se quede atras (regla 143).
set -e
BIN="$(cd "$(dirname "$0")" && pwd)"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
pass=0; fail=0
chk() { if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "  ok  $1"; else fail=$((fail+1)); echo "  FALLA $1: esperaba '$2', salio '$3'"; fi; }
M="$T/memory"; D=9999-12-31; O="[[sessions/2026-10-01-origen]]"
emit() { python3 "$BIN/journal-emit.py" --memory-dir "$M" "$@"; }
compact() { python3 "$BIN/journal-compact.py" --memory-dir "$M" --quiet >/dev/null; }
linea() { grep -m1 "_id: $1_" "$M/_pendientes.md" || true; }
cuantos() { linea "$1" | grep -o '_revisar:' | wc -l | tr -d ' '; }
cuarentena() { ls "$M/.journal/quarantine" 2>/dev/null | grep -c '\.json$' | tr -d ' ' || true; }
rechaza() { RC=0; emit "$@" >/dev/null 2>&1 || RC=$?; [ "$RC" -ne 0 ] && echo si || echo no; }
mkdir -p "$M/pendientes" "$M/sessions"
printf -- '---\ntype: index\n---\n# Pendientes\n\n## Alta prioridad\n\n## Media prioridad\n\n## Baja prioridad\n' > "$M/_pendientes.md"
printf -- '# origen\n' > "$M/sessions/2026-10-01-origen.md"

echo "== 1. add, window y block la escriben igual =="
A=$(emit --type pendiente.add --text "mirar la respuesta" --prioridad Alta --origen "$O" --creado 2026-10-01 --revisar "$D 10:30")
compact
chk "add con hora" "1" "$(linea "$A" | grep -c "_revisar: $D 10:30_" || true)"
emit --type pendiente.window --id "$A" --revisar "$D 16:00" >/dev/null; compact
chk "window con hora reemplaza a la de hora" "1 1" "$(linea "$A" | grep -c "_revisar: $D 16:00_" || true) $(cuantos "$A")"
emit --type pendiente.window --id "$A" --revisar "$D" >/dev/null; compact
chk "window sin hora reemplaza a la de hora" "1 1" "$(linea "$A" | grep -c "_revisar: ${D}_" || true) $(cuantos "$A")"
emit --type pendiente.block --id "$A" --bloqueado-por dev --revisar "$D 09:15" >/dev/null; compact
chk "block con hora" "1 1" "$(linea "$A" | grep -c "_revisar: $D 09:15_" || true) $(cuantos "$A")"
emit --type pendiente.block --id "$A" --bloqueado-por "otro dev" >/dev/null 2>&1; compact
chk "block sin fecha conserva la ventana futura con hora" "1 1" "$(linea "$A" | grep -c "_revisar: $D 09:15_" || true) $(cuantos "$A")"
emit --type pendiente.block --id "$A" --desbloquear >/dev/null; compact
chk "desbloquear quita la ventana con hora" "0" "$(cuantos "$A")"
chk "sin cuarentena" "0" "$(cuarentena)"

echo "== 2. una hora irreal no entra =="
for h in "25:00" "10:60" "9:30" "10:30:00"; do
  chk "window rechaza '$h'" "si" "$(rechaza --type pendiente.window --id "$A" --revisar "$D $h")"
done
chk "add rechaza hora irreal" "si" "$(rechaza --type pendiente.add --text x --prioridad Alta --origen "$O" --revisar "$D 24:00")"
chk "block rechaza hora irreal" "si" "$(rechaza --type pendiente.block --id "$A" --bloqueado-por dev --revisar "$D 24:00")"
chk "--creado sigue sin hora" "si" "$(rechaza --type pendiente.add --text y --prioridad Alta --origen "$O" --creado "2026-10-01 10:00")"
chk "_retomar sigue sin hora" "si" "$(rechaza --type pendiente.retomar --id "$A" --retomar "2026-10-01 10:00" --ficha sessions/x)"
emit --type pendiente.window --id "$A" --revisar "$D 10:30" >/dev/null
sed -i.bak "s/$D 10:30/$D 24:30/" "$M"/.journal/pending/*.json; rm -f "$M"/.journal/pending/*.bak
python3 "$BIN/journal-compact.py" --memory-dir "$M" --quiet >/dev/null 2>&1 || true
chk "el compactador tambien la rechaza" "1 0" "$(cuarentena) $(cuantos "$A")"

echo "== 3. los lectores por dia ven el dia =="
HOY=$(python3 -c 'import datetime; print(datetime.date.today().isoformat())')
emit --type pendiente.window --id "$A" --revisar "$HOY 17:00" >/dev/null; compact
chk "alcance: hoy, con su fecha" "1" "$(python3 "$BIN/print-pendientes-alcance.py" "$M" 2>/dev/null | grep -c "$A .*revisar $HOY | hoy" || true)"
AF() { python3 -I - "$BIN" "$M/_pendientes.md" "$A" "$1" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
import pendientes_afines as af
p = [x for x in af.pendientes(sys.argv[2]) if x["id"] == sys.argv[3]][0]
print(p["revisar"], af.hacible(p, sys.argv[4]))
PY
}
chk "hilo: fecha sola y no hacible ese dia" "$HOY False" "$(AF "$HOY")"
chk "hilo: hacible pasada la fecha" "$HOY True" "$(AF 9999-12-30)"
chk "expire: no vencido el mismo dia" "0" "$(python3 "$BIN/expire-pendientes.py" "$M" 2>/dev/null | grep -c "$A" || true)"

echo "== 4. ninguna regex de _revisar de bin/ se salta la hora =="
chk "lectores ciegos a la hora" "" "$(python3 -I - "$BIN" <<'PY'
import glob, os, re, sys
n = 0
for f in sorted(glob.glob(os.path.join(sys.argv[1], "*.py"))):
    for k, l in enumerate(open(f, encoding="utf-8"), 1):
        for lit in re.findall(r're\.(?:compile|search|sub|match)\(r"([^"]*_revisar:[^"]*)"', l):
            if r"\d{4}" not in lit:
                continue
            n += 1
            if not re.search(lit, "x — _revisar: 2026-12-18 10:30_ — _id: p-1_"):
                print(os.path.basename(f), k)
if n < 8:
    print("solo", n, "regex: el barrido no ve los lectores")
PY
)"

echo "== 5. marcar-retomar: la linea de estado con hora =="
emit --type pendiente.block --id "$A" --desbloquear >/dev/null; compact
emit --type pendiente.retomar --id "$A" --retomar "$HOY" --ficha sessions/x >/dev/null; compact
printf -- '---\ntype: session\n---\n# d\n\n## Como retomar\n\nEsperando a dev (revisar %s 10:30) — demo: leer (%s).\n' "$D" "$A" > "$M/sessions/2026-10-02-e.md"
python3 "$BIN/marcar-retomar.py" "$M/sessions/2026-10-02-e.md" >/dev/null
chk "bloquea con la hora y sin _retomar" "1 0" "$(linea "$A" | grep -c "_bloqueado: dev_ — _revisar: $D 10:30_" || true) $(linea "$A" | grep -c '_retomar:' || true)"
chk "segunda pasada: callada" "" "$(python3 "$BIN/marcar-retomar.py" "$M/sessions/2026-10-02-e.md")"

echo "== 6. la linea de estado dice solo el dia y el campo tiene la hora =="
emit --type pendiente.block --id "$A" --desbloquear >/dev/null; compact
emit --type pendiente.window --id "$A" --revisar "$D 10:30" >/dev/null; compact
printf -- '---\ntype: session\n---\n# d\n\n## Como retomar\n\nEsperando a dev (revisar %s) — demo: leer (%s).\n' "$D" "$A" > "$M/sessions/2026-10-03-f.md"
python3 "$BIN/marcar-retomar.py" "$M/sessions/2026-10-03-f.md" >/dev/null
chk "mismo dia: bloquea y conserva la hora" "1" "$(linea "$A" | grep -c "_bloqueado: dev_ — _revisar: $D 10:30_" || true)"
chk "mismo dia, segunda pasada: callada" "" "$(python3 "$BIN/marcar-retomar.py" "$M/sessions/2026-10-03-f.md")"
printf -- '---\ntype: session\n---\n# d\n\n## Como retomar\n\nEsperando a dev (revisar 9999-12-30) — demo: leer (%s).\n' "$A" > "$M/sessions/2026-10-04-g.md"
chk "otro dia: sigue avisando" "1" "$(python3 "$BIN/marcar-retomar.py" "$M/sessions/2026-10-04-g.md" | grep -c 'no se cambia' || true)"

echo "== 7. la ayuda y la plantilla dicen que se puede poner hora =="
chk "journal-emit: add, window y block" "3" "$(grep -c -- '--revisar "YYYY-MM-DD\[ HH:MM\]"' "$BIN/journal-emit.py" || true)"
chk "checkpoint-3t: pendiente.add con hora" "1" "$(grep -c 'origen .*--revisar "YYYY-MM-DD\[ HH:MM\]"' "$BIN/../templates/checkpoint-3t.md" || true)"

echo
echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
