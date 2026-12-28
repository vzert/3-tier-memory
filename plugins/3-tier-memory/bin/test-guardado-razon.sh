#!/bin/bash
# Prueba de 2.138.0: /checkpoint-3t no empuja a dejar para despues trabajo que cabe en la sesion.
# Origen: en otra instalacion el agente recomendaba guardar casi siempre y hacer ahora casi nunca
# (2026-12-13, decision d219).
#
#  1. checkpoint-audit.py avisa (`pendientes.guardado_sin_razon`, POR-DISEÑO) si un pendiente nacido
#     en la sesion sale `guardado` en `## Candidatos a pendiente` sin `_razon:`.
#  2. Con `_razon: <algo real>_` (tambien `_razon: no se pudo hacer ahora: <motivo>_`): HECHO; un
#     `(no se pudo hacer ahora: …)` suelto, sin el campo, ya no cuenta.
#  3. Un placeholder `_razon: <…>_` no cuenta.
#  4. Un `guardado` de un pendiente que no nacio en la sesion no se mide.
#  5. Fichas anteriores al corte (2026-12-13) no se miden.
#  6. La regla en sus textos: Step 3b, el aviso de contexto y el puente.
#
# Uso: test-guardado-razon.sh (exit 0 = todo verde)
set -u
BIN="$(cd "$(dirname "$0")" && pwd)"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
pass=0; fail=0
chk() { if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "  ok  $1"; else fail=$((fail+1)); echo "  FALLA $1: esperaba '$2', salio '$3'"; fi; }
unset CLAUDE_CODE_SESSION_ID CLAUDE_PROJECT_DIR

M="$T/memory"
SLUG=2026-12-13-demo

# memoria: dos pendientes abiertos, p-1111111111 nacido en esta ficha y p-2222222222 en otra.
memoria() {
  mkdir -p "$M/sessions" "$M/pendientes"
  cat > "$M/_pendientes.md" <<EOF
---
type: index
---
# Pendientes

## Alta prioridad

- [ ] construir el contador — _origen: [[sessions/$SLUG]]_ — _creado: 2026-12-13_ — _id: p-1111111111_

## Media prioridad

- [ ] tarea vieja — _origen: [[sessions/2026-12-01-otra]]_ — _creado: 2026-12-01_ — _id: p-2222222222_

## Baja prioridad
EOF
}
# ficha FECHA CANDIDATOS: la ficha con esa seccion `## Candidatos a pendiente`.
ficha() {
  python3 - "$M/sessions/$SLUG.md" "$1" "$2" <<'PY'
import sys
p, fecha, cand = sys.argv[1], sys.argv[2], sys.argv[3].replace("\\n", "\n")
open(p, "w", encoding="utf-8").write(
    f"---\ntype: session\ndate: {fecha}\n---\n# Demo\n\n## Contexto\nalgo\n\n## Bugs fixed\n- Ninguno\n\n"
    "## Plans\n- Ninguno\n\n## Research\n- Ninguno\n\n## Learnings generados\n- Ninguno\n\n"
    "## Pendientes\n- [ ] construir el contador — `p-1111111111`\n\n"
    f"## Candidatos a pendiente\n{cand}\n\n"
    "## Commits\n- `abc1234`\n\n## Como retomar\n\nNinguno — demo.\n\n## Related\n- [[_pendientes]]\n")
PY
}
audit() { python3 "$BIN/checkpoint-audit.py" "$M" --session-file "$M/sessions/$SLUG.md" --no-git --hoy "${1:-2026-12-13}" 2>&1; }
estado() { python3 "$BIN/checkpoint-audit.py" "$M" --session-file "$M/sessions/$SLUG.md" --no-git --hoy "${1:-2026-12-13}" --json \
  | python3 -c "import json,sys; e=[x['estado'] for x in json.load(sys.stdin) if x['clave']=='pendientes.guardado_sin_razon']; print(e[0] if e else 'ausente')"; }
L='- construir el contador — pregunta: Contador — recomendacion: guardar — decision: guardado `p-1111111111`'

memoria
echo "== 1. guardado sin _razon: aviso =="
ficha 2026-12-13 "$L"
OUT=$(audit)
chk "POR-DISEÑO pendientes.guardado_sin_razon" "1" "$(printf '%s\n' "$OUT" | grep -c 'POR-DISEÑO .*pendientes.guardado_sin_razon')"
chk "no es SALTADO" "0" "$(printf '%s\n' "$OUT" | grep -c 'SALTADO .*pendientes.guardado_sin_razon')"
chk "nombra la linea" "1" "$(printf '%s\n' "$OUT" | grep -c 'construir el contador — pregunta: Contador')"
chk "en --json el estado es POR-DISEÑO" "POR-DISEÑO" "$(estado)"

echo "== 2. con razon real: HECHO; el motivo suelto sin el campo: aviso =="
ficha 2026-12-13 "$L _razon: espera la ventana de despliegue del viernes; lo confirme en el calendario del equipo_"
chk "_razon: real -> HECHO" "HECHO" "$(estado)"
ficha 2026-12-13 "- construir el contador — pregunta: Contador — recomendacion: hacer ahora — decision: guardado \`p-1111111111\` (no se pudo hacer ahora: el clasificador nego el deploy)"
chk "(no se pudo hacer ahora: motivo) sin _razon: -> aviso" "POR-DISEÑO" "$(estado)"
ficha 2026-12-13 "- construir el contador — decision: guardado \`p-1111111111\` _razon: no se pudo hacer ahora: el clasificador nego el deploy_"
chk "_razon: no se pudo hacer ahora: motivo_ -> HECHO" "HECHO" "$(estado)"
ficha 2026-12-13 "$L _razon: el usuario eligio guardar_"
chk "el usuario eligio guardar -> HECHO" "HECHO" "$(estado)"

echo "== 3. placeholder no cuenta =="
ficha 2026-12-13 "$L _razon: <bloqueo valido y como lo comprobaste>_"
chk "_razon: <…>_ -> aviso" "POR-DISEÑO" "$(estado)"
ficha 2026-12-13 "- construir el contador — decision: guardado \`p-1111111111\` _razon: <no se pudo hacer ahora: motivo>_"
chk "_razon: <…>_ con el motivo en placeholder -> aviso" "POR-DISEÑO" "$(estado)"
ficha 2026-12-13 "$L _razon: no se pudo hacer ahora: <motivo>_"
chk "plantilla literal del motivo -> aviso" "POR-DISEÑO" "$(estado)"
ficha 2026-12-13 "$L _razon: no se pudo hacer ahora: el clasificador nego <rama>_"
chk "motivo real que cita algo entre <> -> HECHO" "HECHO" "$(estado)"

ficha 2026-12-13 "- dice _razon: citada_ en su texto — pregunta: Contador — decision: guardado \`p-1111111111\`"
chk "_razon: en el texto del candidato, antes de la decision, no cuenta" "POR-DISEÑO" "$(estado)"
ficha 2026-12-13 "- (no se pudo hacer ahora: citado) en el texto — pregunta: Contador — decision: guardado \`p-1111111111\`"
chk "(no se pudo hacer ahora:) en el texto del candidato no cuenta" "POR-DISEÑO" "$(estado)"

echo "== 4. guardado de un pendiente que no nacio aqui: no se mide =="
ficha 2026-12-13 "$L _razon: x_\n- tarea vieja — pregunta: Vieja — decision: guardado \`p-2222222222\`"
chk "solo el ajeno sin razon -> HECHO" "HECHO" "$(estado)"

echo "== 5. ficha anterior al corte: no se mide =="
ficha 2026-12-12 "$L"
chk "ficha del 2026-12-12 -> ausente" "ausente" "$(estado 2026-12-12)"

echo "== 6. la regla en sus textos =="
TPL="$BIN/../templates/checkpoint-3t.md"
chk "condicion 3 = cabe en esta sesion" "1" "$(grep -c '^3. Cabe en esta sesion: lo puedes construir y probar aqui' "$TPL")"
chk "ya no dice 'Es chico: minutos'" "0" "$(grep -c 'Es chico: minutos' "$TPL")"
chk "condicion 2 apunta a los bloqueos validos" "1" "$(grep -c '^2. No tiene ninguno de los \*\*bloqueos validos\*\*' "$TPL")"
chk "la lista tiene los 4 bloqueos" "4" "$(sed -n '/^\*\*Bloqueos validos/,/^Comprueba el bloqueo/p' "$TPL" | grep -c '^- ')"
chk "Hacerlo ahora es la recomendacion por defecto" "1" "$(grep -c 'es la recomendacion por defecto' "$TPL")"
chk "separa construir de aplicar" "1" "$(grep -c '^cuenta. \*\*Separa construir de aplicar\*\*' "$TPL")"
chk "el ejemplo de linea guardado lleva _razon:" "1" "$(grep -c 'decision: guardado `p-xxxxxxxxxx` _razon:' "$TPL")"
chk "Ninguno vale si se termino lo accionable" "1" "$(grep -c 'sesion termino todo lo accionable' "$TPL")"
chk "aviso de contexto: no ofrecer el checkpoint con trabajo sin bloqueo" "1" "$(grep -c 'no lo ofrezcas mientras quede trabajo' "$BIN/context-nudge.sh")"
chk "aviso de contexto: ya no dice 'considera /checkpoint-3t pronto'" "0" "$(grep -c 'considera /checkpoint-3t pronto' "$BIN/context-nudge.sh")"
for f in setup-memory migrate; do
  chk "puente de $f: regla del bloqueo" "1" "$(grep -c "^- Before leaving work as a pendiente or proposing to end the session" "$BIN/../commands/$f.md")"
done
chk "arranque de sesion: no ofrecer el checkpoint al terminar cada tarea" "1" "$(grep -c 'No lo ofrezcas al terminar cada tarea' "$BIN/session-start.sh")"
chk "arranque de sesion: ya no dice solo 'Usar /checkpoint-3t para guardar progreso.'" "0" "$(grep -c '"Usar /checkpoint-3t para guardar progreso."' "$BIN/session-start.sh")"
chk "aviso de compactacion: no es razon para cerrar ni para proponer el checkpoint" "1" "$(grep -c 'no es razon para cerrar, para proponer /checkpoint-3t ni para dejar trabajo' "$BIN/pre-compact.sh")"
chk "aviso de compactacion: el checkpoint solo si el usuario pidio guardar o se va" "1" "$(grep -c 'Solo si el usuario pidio guardar o se va: /checkpoint-3t' "$BIN/pre-compact.sh")"
chk "aviso de compactacion: ya no invita a asegurar lo hecho con el checkpoint" "0" "$(grep -c 'Si quieres asegurar lo hecho' "$BIN/pre-compact.sh")"
chk "aviso de compactacion: ya no dice 'Ejecuta /checkpoint-3t AHORA'" "0" "$(grep -c 'Ejecuta /checkpoint-3t AHORA' "$BIN/pre-compact.sh")"
chk "la plantilla manda el motivo de no se pudo dentro de _razon:" "1" "$(grep -c 'decision: guardado `p-…` _razon: no se pudo hacer ahora: <motivo>_' "$TPL")"
chk "migrate ya no termina ofreciendo /checkpoint-3t" "0" "$(grep -c 'Next: use /checkpoint-3t to save progress' "$BIN/../commands/migrate.md")"
chk "corrige de ninguno_defecto: hazlo ahora si cabe" "1" "$(grep -c 'si el defecto cabe en esta sesion y no tiene un bloqueo' "$BIN/checkpoint-audit.py")"
chk "corrige de ninguno_plan_activo: hazla ahora si cabe" "1" "$(grep -c 'si una fase abierta cabe en esta sesion y no tiene un' "$BIN/checkpoint-audit.py")"

echo
echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
