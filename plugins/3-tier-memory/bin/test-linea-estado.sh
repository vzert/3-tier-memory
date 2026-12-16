#!/bin/bash
# Prueba de F5 del plan de hilos, entrega 1 (H1 y H2; diseno [[research/diseno-cierre-hilos-f3]],
# aprobado por el usuario el 2026-12-02):
#
#  1. checkpoint-audit.py acepta las cuatro lineas de estado del caso 5 (`Ninguno`, `Aparcado
#     hasta`, `Esperando a`, `Lo lleva otra sesion`) y les aplica las guardias del colapso que hasta
#     2.74.x solo miraban `Ninguno` (snippet.hilo, snippet.sigue_abierto, snippet.ninguno_defecto).
#     Una seccion sin bloque que no empieza por una de las cuatro sigue siendo SALTADO.
#  2. pendientes_afines.recibido(): con `Tarea principal:` el paso recibido es la tarea principal y
#     el `Proximo paso` va aparte (`hoy`). Sin la linea, como hasta 2.74.x.
#  3. stamp-hilo.py sella `hilo_paso` desde `Tarea principal:` y `hilo_hoy` con el `Proximo paso`
#     (caso 3 del diseno: antes sellaba el secundario como paso recibido, H2 en el sello).
#  4. pendientes_afines.hilo() cuenta `hilo_hoy` como recibido: el paso de hoy no se cae del hilo.
#  5. snippet-vigente.py y pendientes-ahora.py leen `hilo_hoy` / la tarea principal.
#  6. print-como-retomar.py imprime las cuatro con la palabra de estado justo tras `🔁 Como retomar: `
#     (lo lee lookout); ya lo hacia: es prueba de no regresion.
#  7. checkpoint-close-guard.sh: un Edit que solo toca `Tarea principal:` dispara la revision.
#
# Contra 2.74.4 salen rojos 1 (tres formas), 2, 3, 4, 5 y 7. Fixtures sinteticos (p-1125570a31).
# Uso: test-linea-estado.sh   (exit 0 = todo verde)
set -u
BIN="$(cd "$(dirname "$0")" && pwd)"
PLUG="$(cd "$BIN/../.." && pwd)"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
pass=0; fail=0
chk() { if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "  ok  $1"; else fail=$((fail+1)); echo "  FALLA $1: esperaba '$2', salio '$3'"; fi; }
unset CLAUDE_CODE_SESSION_ID CLAUDE_PROJECT_DIR
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8

M="$T/memory"
SLUG=2026-11-20-demo
PARK=p-a1a1a1a1a1   # la tarea principal, aparcada hasta el 2026-11-25
HOYP=p-b2b2b2b2b2   # otro pendiente del hilo, hacible hoy

# memoria [hacible]: _pendientes.md con la tarea aparcada y, con `hacible`, uno propio hacible hoy.
memoria() {
  rm -rf "$M"; mkdir -p "$M/sessions" "$M/pendientes"
  {
    printf -- '---\ntype: index\n---\n# Pendientes\n\n## Alta prioridad\n\n'
    printf -- '- [ ] Publicar el colector demo — _origen: [[sessions/%s]]_ — _creado: 2026-11-20_ — _revisar: 2026-11-25_ — _id: %s_\n' "$SLUG" "$PARK"
    [ "${1:-}" = hacible ] && printf -- '- [ ] Avisar si los datos del demo se quedan viejos — _origen: [[sessions/%s]]_ — _creado: 2026-11-20_ — _id: %s_\n' "$SLUG" "$HOYP"
    printf -- '\n## Media prioridad\n\n## Baja prioridad\n'
  } > "$M/_pendientes.md"
}
# ficha RETOMAR [FRONTMATTER] [BUGS]: la ficha con ese `## Como retomar`.
ficha() {
  python3 - "$M/sessions/$SLUG.md" "$1" "${2:-}" "${3:-- Ninguno}" <<'PY'
import sys
p, r, fm, bugs = sys.argv[1], sys.argv[2].replace("\\n", "\n"), sys.argv[3].replace("\\n", "\n"), sys.argv[4]
open(p, "w", encoding="utf-8").write(
    "---\ntype: session\ndate: 2026-11-20\n" + (fm + "\n" if fm else "") + "---\n# Demo\n\n## Contexto\nalgo\n\n"
    "## Bugs fixed\n" + bugs + "\n\n## Plans\n- Ninguno\n\n## Research\n- Ninguno\n\n## Learnings generados\n- Ninguno\n\n"
    "## Pendientes\n- [ ] Publicar el colector demo — `p-a1a1a1a1a1`\n- [ ] Avisar si los datos se quedan viejos — `p-b2b2b2b2b2`\n\n"
    "## Commits\n- `abc1234`\n\n## Como retomar\n\n" + r + "\n\n## Related\n- [[_pendientes]]\n")
PY
}
audit() { python3 "$BIN/checkpoint-audit.py" "$M" --session-file "$M/sessions/$SLUG.md" --no-git --hoy 2026-11-20 --solo-snippet "$@" 2>&1; }
estado() { audit --json | python3 -c "import json,sys; print(next((x['estado'] for x in json.load(sys.stdin) if x['clave']==sys.argv[1]), 'NADA'))" "$1"; }
afi() { python3 -c "import importlib.util,sys,json;s=importlib.util.spec_from_file_location('a',sys.argv[1]);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);$2" "$BIN/pendientes_afines.py" "${@:3}"; }

APARCADO="Aparcado hasta 2026-11-25 — colector demo: publicarlo ($PARK). Hoy no hay nada; el prompt va en el recordatorio de calendario."
ESPERANDO="Esperando a proveedor demo (revisar 2026-11-25) — colector demo: publicarlo ($PARK)."
OTRA="Lo lleva otra sesión — colector demo: publicarlo ($PARK) en [[sessions/2026-11-19-otra]]."
NINGUNO="Ninguno — colector demo cerrado: todo publicado."

echo "== 1. las cuatro lineas de estado son el caso 5 (snippet.proximo_paso HECHO) =="
memoria
for L in "$APARCADO" "$ESPERANDO" "$OTRA" "$NINGUNO"; do
  ficha "$L"
  chk "acepta «${L:0:20}»" "HECHO" "$(estado snippet.proximo_paso)"
done
ficha "lo leva otra sesion — colector demo ($PARK)."
chk "una errata no es una linea de estado: SALTADO" "SALTADO" "$(estado snippet.proximo_paso)"
ficha "Hoy nada que hacer: el colector se publica el 25."
chk "texto sin bloque y sin estado: SALTADO (como antes)" "SALTADO" "$(estado snippet.proximo_paso)"
ficha "**Lo lleva otra sesion** — sin tilde ni mayusculas ($PARK) en [[sessions/2026-11-19-otra]]."
chk "sin tilde y en negrita tambien vale" "HECHO" "$(estado snippet.proximo_paso)"
# Cada forma lleva su dato (§3.3 del diseno; adversario externo de F5): sin el, SALTADO.
ficha "Aparcado hasta mañana — colector demo ($PARK)."
chk "Aparcado sin fecha AAAA-MM-DD: SALTADO" "SALTADO" "$(estado snippet.proximo_paso)"
ficha "Esperando a proveedor demo — colector demo ($PARK)."
chk "Esperando a sin fecha de revisar: SALTADO" "SALTADO" "$(estado snippet.proximo_paso)"
ficha "Lo lleva otra sesión — colector demo ($PARK)."
chk "Lo lleva otra sesion sin la ficha: SALTADO" "SALTADO" "$(estado snippet.proximo_paso)"
ficha "$APARCADO\n\nProximo paso: avisar si los datos se quedan viejos ($HOYP)."
chk "una linea de estado con un Proximo paso escondido debajo: SALTADO" "SALTADO" "$(estado snippet.proximo_paso)"
ficha "$NINGUNO\nProximo paso: avisar si los datos se quedan viejos ($HOYP)."
chk "tambien con Ninguno: un paso sin bloque no es el caso 5" "SALTADO" "$(estado snippet.proximo_paso)"
ficha "$APARCADO\n- Proximo paso: avisar si los datos se quedan viejos ($HOYP)."
chk "un Proximo paso escondido tras una vineta: SALTADO" "SALTADO" "$(estado snippet.proximo_paso)"
ficha "Lo lleva otra sesión — colector demo ($PARK) en [[sessions/]]."
chk "Lo lleva otra sesion con la ficha vacia: SALTADO" "SALTADO" "$(estado snippet.proximo_paso)"
ficha "Esperando a proveedor demo — colector demo ($PARK), enviado 2026-11-20."
chk "Esperando a con una fecha que no es la de revisar: SALTADO" "SALTADO" "$(estado snippet.proximo_paso)"
ficha "Ninguno — colector demo cerrado.\nSe publico en main el 2026-11-20."
chk "Ninguno con una segunda linea de prosa sigue valiendo" "HECHO" "$(estado snippet.proximo_paso)"
ficha "1. Aparcado hasta 2026-11-25 — colector demo ($PARK)."
chk "con un numero delante no: la palabra tiene que ir primera (lookout)" "SALTADO" "$(estado snippet.proximo_paso)"

echo "== 2. una linea de estado no puede tapar trabajo hacible hoy (snippet.hilo, sigue_abierto) =="
memoria hacible
for L in "$APARCADO" "$ESPERANDO" "$OTRA"; do
  ficha "$L" "hilo_paso: $PARK"
  chk "«${L:0:20}» con un hacible del hilo: snippet.hilo SALTADO" "SALTADO" "$(estado snippet.hilo)"
  chk "«${L:0:20}» con un propio hacible: snippet.sigue_abierto SALTADO" "SALTADO" "$(estado snippet.sigue_abierto)"
done

echo "== 3. ni tapar un defecto abierto (snippet.ninguno_defecto) =="
memoria hacible
ficha "$APARCADO" "" "- El demo falla al publicar — _pendiente: $HOYP"
chk "Aparcado con un defecto abierto e inmediato: SALTADO" "SALTADO" "$(estado snippet.ninguno_defecto)"
memoria
ficha "$APARCADO"
chk "Aparcado sin defecto: HECHO" "HECHO" "$(estado snippet.ninguno_defecto)"

echo "== 4. recibido(): la tarea principal es el paso recibido; el Proximo paso va aparte =="
CASO3="Retomamos: colector demo — 26 servidores medidos.

Tarea principal: colector demo ($PARK) — aparcada hasta 2026-11-25.

Lee memory/sessions/2026-11-19-antes.md para el contexto completo.

Proximo paso: avisar si los datos se quedan viejos ($HOYP).

Antes de actuar, dime en 3 lineas donde quedamos."
R='r=m.recibido(sys.argv[2]); print(" ".join(r["paso"]), "|", " ".join(r["hoy"]), "|", " ".join(r["recibidos"]))'
chk "caso 3: paso = tarea principal, hoy = el Proximo paso" "$PARK | $HOYP | $PARK $HOYP" "$(afi x "$R" "$CASO3")"
CASO2="Retomamos: colector demo.

Tarea principal: colector demo ($HOYP) — abierta, es el próximo paso.

Proximo paso: avisar si los datos se quedan viejos ($HOYP)."
chk "caso 2: tarea principal = paso, hoy vacio" "$HOYP |  | $HOYP" "$(afi x "$R" "$CASO2")"
VIEJO="Retomamos: colector demo.

Proximo paso: avisar si los datos se quedan viejos ($HOYP)."
chk "sin Tarea principal: como hasta 2.74.x" "$HOYP |  | $HOYP" "$(afi x "$R" "$VIEJO")"
PEGADO="Retomamos: colector demo.
Tarea principal: colector demo ($PARK) — aparcada hasta 2026-11-25.
Proximo paso: avisar si los datos se quedan viejos ($HOYP)."
chk "sin lineas en blanco, los campos no se mezclan" "$PARK | $HOYP | $PARK $HOYP" "$(afi x "$R" "$PEGADO")"
DESPUES="Retomamos: colector demo.
Proximo paso: avisar si los datos se quedan viejos ($HOYP).
Tarea principal: colector demo ($PARK) — aparcada hasta 2026-11-25."
chk "Tarea principal: despues del Proximo paso, sin linea en blanco: no se lo traga el paso" "$PARK | $HOYP | $PARK $HOYP" "$(afi x "$R" "$DESPUES")"
# campo() es lo que leen snippet.marco y espera_uso del audit: el campo del paso acaba donde empieza
# `Tarea principal:`; si no, el marco veria dos pendientes en el paso.
chk "Tarea principal: corta el campo del Proximo paso" "Proximo paso: avisar si los datos se quedan viejos ($HOYP)." "$(afi x 'print(m.campo(sys.argv[2], "proximo paso:"))' "$DESPUES")"
CAL="Retomamos: publicar el colector demo _id: ${PARK}_
Contexto: memory/sessions/$SLUG.md"
chk "prompt de calendario sin Tarea principal: su _id" "$PARK |  | $PARK" "$(afi x "$R" "$CAL")"
SINID="Retomamos: colector demo.

Tarea principal: el colector demo — aparcada.

Proximo paso: avisar si los datos se quedan viejos ($HOYP)."
chk "Tarea principal sin ids: no cambia nada" "$HOYP |  | $HOYP" "$(afi x "$R" "$SINID")"

CERRADA="Retomamos: colector demo — el envio se cerro; sigue la publicacion.

Tarea principal: envio del colector ($PARK) — cerrada; sigue p-c3c3c3c3c3.

Proximo paso: avisar si los datos se quedan viejos ($HOYP)."
chk "cerrada; sigue <id>: la tarea principal es la que sigue, no la cerrada" "p-c3c3c3c3c3 | $HOYP | p-c3c3c3c3c3 $HOYP" "$(afi x "$R" "$CERRADA")"
SIGUE_SIN_ID="Retomamos: colector demo.

Tarea principal: colector demo ($PARK) — aparcada hasta 2026-11-25; sigue abierta.

Proximo paso: avisar si los datos se quedan viejos ($HOYP)."
SIGUE_OTRO="Retomamos: colector demo.

Tarea principal: colector demo ($PARK) — sigue aparcada hasta 2026-11-25; depende de p-c3c3c3c3c3.

Proximo paso: avisar si los datos se quedan viejos ($HOYP)."
chk "sigue sin cerrada delante no corta: la tarea principal sigue siendo la suya" "$PARK p-c3c3c3c3c3 | $HOYP | $PARK p-c3c3c3c3c3 $HOYP" "$(afi x "$R" "$SIGUE_OTRO")"
chk "un sigue sin id detras no pierde el ancla" "$PARK | $HOYP | $PARK $HOYP" "$(afi x "$R" "$SIGUE_SIN_ID")"
# El aviso de snippet viejo (UserPromptSubmit) no salta por el id ya cerrado de `cerrada; sigue`.
memoria hacible
# El envio ($PARK) esta cerrado: fuera de las casillas abiertas y en la fila mensual.
python3 -I -c 'import sys;p=sys.argv[1];t=open(p,encoding="utf-8").read().splitlines(True);open(p,"w",encoding="utf-8").write("".join(l for l in t if sys.argv[2] not in l))' "$M/_pendientes.md" "$PARK"
printf -- '- [ ] Publicar en main — _creado: 2026-11-21_ — _id: p-c3c3c3c3c3_\n' >> "$M/_pendientes.md"
printf -- '| # | Pendiente | Prioridad | Creado | Origen | Resuelto | Sesion resolucion |\n|---|---|---|---|---|---|---|\n| 1 | Envio — _id: %s_ | Alta | 2026-11-20 | x | 2026-11-21 | demo |\n' "$PARK" > "$M/pendientes/2026-11.md"
AV='import importlib.util,sys
s=importlib.util.spec_from_file_location("v",sys.argv[1]);v=importlib.util.module_from_spec(s);s.loader.exec_module(v)
print(len(v.avisos(sys.argv[3], sys.argv[2])))'
chk "snippet-vigente: cerrada; sigue no avisa del id cerrado" "0" "$(python3 -c "$AV" "$BIN/snippet-vigente.py" "$M" "$CERRADA")"
chk "snippet-vigente: un Proximo paso cerrado si avisa (como antes)" "1" "$(python3 -c "$AV" "$BIN/snippet-vigente.py" "$M" "Retomamos: x.

Proximo paso: hacer $PARK.")"

echo "== 5. stamp-hilo.py sella la tarea principal, no el secundario (caso 3) =="
FICHA="$M/sessions/$SLUG.md"
trans() {
  python3 - "$T/t.jsonl" "$1" "$FICHA" <<'PY'
import json, sys
ruta, primero, ficha = sys.argv[1], sys.argv[2], sys.argv[3]
with open(ruta, "w", encoding="utf-8") as fh:
    w = lambda d: fh.write(json.dumps(d) + "\n")
    w({"type": "user", "message": {"role": "user", "content": primero}, "timestamp": "2026-11-20T15:00:00Z"})
    w({"type": "assistant", "timestamp": "2026-11-20T15:10:00Z", "message": {"content": [
        {"type": "tool_use", "name": "Write", "input": {"file_path": "/p/memory/sessions/2026-11-20-demo.md", "content": "x"}}]}})
PY
}
campo() { sed -n '2,/^---$/p' "$FICHA" | grep "^$1:" | sed "s/^$1: *//"; }
memoria hacible
ficha "$NINGUNO"; trans "$CASO3"
python3 "$BIN/stamp-hilo.py" "$FICHA" --transcript "$T/t.jsonl" >/dev/null 2>&1
chk "hilo_paso = la tarea principal" "$PARK" "$(campo hilo_paso)"
chk "hilo_hoy = el Proximo paso" "$HOYP" "$(campo hilo_hoy)"
chk "el Proximo paso no cuenta como saltado" "" "$(campo hilo_saltos)"
memoria hacible
ficha "$NINGUNO"; trans "$VIEJO"
python3 "$BIN/stamp-hilo.py" "$FICHA" --transcript "$T/t.jsonl" >/dev/null 2>&1
chk "snippet viejo: hilo_paso = el Proximo paso (sin cambio)" "$HOYP" "$(campo hilo_paso)"
chk "snippet viejo: sin hilo_hoy" "0" "$(grep -c '^hilo_hoy:' "$FICHA")"
memoria hacible
ficha "$NINGUNO"; trans "$CASO2"
python3 "$BIN/stamp-hilo.py" "$FICHA" --transcript "$T/t.jsonl" >/dev/null 2>&1
chk "caso 2: sin hilo_hoy (el paso ya es la tarea principal)" "0 $HOYP" "$(grep -c '^hilo_hoy:' "$FICHA") $(campo hilo_paso)"

echo "== 6. hilo(): hilo_hoy es del hilo; la tarea aparcada no es hacible =="
memoria hacible
ficha "$NINGUNO" "hilo_paso: $PARK\nhilo_hoy: $HOYP"
# La ficha es de otra sesion (otro slug): asi lo propio no entra por `_origen`, solo por el sello.
cp "$FICHA" "$M/sessions/2026-11-21-sigue.md"
H='print(" ".join(p["id"] for p in m.hilo(open(sys.argv[2],encoding="utf-8").read(), sys.argv[3], "2026-11-21-sigue", "2026-11-21")))'
chk "el paso de hoy recibido esta en el hilo" "$HOYP" "$(afi x "$H" "$M/sessions/2026-11-21-sigue.md" "$M/_pendientes.md")"
chk "recibidos_sello lee los dos" "$PARK $HOYP" "$(afi x 'print(" ".join(m.recibidos_sello(open(sys.argv[2],encoding="utf-8").read())))' "$M/sessions/2026-11-21-sigue.md")"

echo "== 7. snippet-vigente.py y pendientes-ahora.py =="
SV='import importlib.util,sys
s=importlib.util.spec_from_file_location("v",sys.argv[1]);v=importlib.util.module_from_spec(s);s.loader.exec_module(v)
print(" ".join(v.fichas_nuevas(sys.argv[2],"2026-11-20-demo",sys.argv[3],v._afines())))'
memoria hacible
ficha "$NINGUNO"
python3 - "$M/sessions/2026-11-21-sigue.md" "$HOYP" <<'PY'
import sys
open(sys.argv[1], "w", encoding="utf-8").write(f"---\ntype: session\ndate: 2026-11-21\nhilo_paso: p-a1a1a1a1a1\nhilo_hoy: {sys.argv[2]}\n---\n# x\n\n## Como retomar\n\nNinguno — x.\n")
PY
chk "una ficha posterior que recibio el pendiente en hilo_hoy lo cita" "2026-11-21-sigue" "$(python3 -c "$SV" "$BIN/snippet-vigente.py" "$M" "$HOYP")"
PA='import importlib.util,sys
s=importlib.util.spec_from_file_location("p",sys.argv[1]);p=importlib.util.module_from_spec(s);s.loader.exec_module(p)
s2=importlib.util.spec_from_file_location("a",sys.argv[2]);a=importlib.util.module_from_spec(s2);s2.loader.exec_module(a)
print(" ".join(sorted(p.ids_del_texto(sys.argv[3], a))))'
# El mod pendientes es otro plugin: en la copia de bin/ que usa tools/mutation-check.sh no esta.
if [ -f "$PLUG/pendientes/bin/pendientes-ahora.py" ]; then
  chk "pendientes-ahora: el snippet pone en marcha la tarea principal y el paso" "$PARK $HOYP" "$(python3 -c "$PA" "$PLUG/pendientes/bin/pendientes-ahora.py" "$BIN/pendientes_afines.py" "$CASO3")"
else
  echo "  salta pendientes-ahora: no esta junto a este bin/"
fi

echo "== 8. print-como-retomar.py: la palabra de estado justo tras «🔁 Como retomar: » =="
memoria
for L in "$APARCADO" "$ESPERANDO" "$OTRA" "$NINGUNO"; do
  ficha "$L"
  OUT=$(python3 "$BIN/print-como-retomar.py" --cierre "$FICHA")
  case "$OUT" in "🔁 Como retomar: ${L:0:20}"*) r=si ;; *) r="$OUT" ;; esac
  chk "«${L:0:20}» sale en una linea con su palabra primera" "si" "$r"
done

echo "== 9. el guard de cierre: un Edit que solo toca Tarea principal: dispara la revision =="
# Un turno sin /checkpoint-3t: solo un Edit sobre la ficha y el texto final. Corre el hook de verdad.
guard_edit() {
  local P="$T/proj-guard" ; rm -rf "$P"; mkdir -p "$P/memory/sessions"
  printf -- '---\ntype: index\n---\n# Pendientes\n\n## Alta prioridad\n\n## Media prioridad\n\n## Baja prioridad\n' > "$P/memory/_pendientes.md"
  local FG="$P/memory/sessions/2026-11-20-demo.md"
  printf -- '---\ntype: session\ndate: 2026-11-20\n---\n# Demo\n\n## Contexto\nalgo\n\n## Como retomar\n\nNinguno — demo cerrado.\n\n## Related\n- [[_pendientes]]\n' > "$FG"
  python3 - "$T/g.jsonl" "$FG" "$1" <<'PY'
import json, sys
out, ficha, new = sys.argv[1:4]
R = [{"type": "user", "message": {"role": "user", "content": "ajusta el cierre"}},
     {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "e1", "name": "Edit",
        "input": {"file_path": ficha, "old_string": "a", "new_string": new}}]}},
     {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "e1", "content": "ok"}]}},
     {"type": "assistant", "message": {"content": [{"type": "text", "text": "listo"}]}}]
open(out, "w", encoding="utf-8").write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in R))
PY
  python3 -c 'import json,sys; print(json.dumps({"transcript_path":sys.argv[1],"stop_hook_active":False,"last_assistant_message":"listo","cwd":sys.argv[2]}))' "$T/g.jsonl" "$P" \
    | bash "$BIN/checkpoint-close-guard.sh" 2>/dev/null | grep -c '"decision": "block"' || true
}
chk "un Edit que solo trae Tarea principal: pide la revision" "1" "$(guard_edit "Tarea principal: demo ($PARK) — aparcada hasta 2026-11-25.")"
chk "uno con Proximo paso: tambien (como antes)" "1" "$(guard_edit "Proximo paso: demo ($PARK).")"
chk "uno sin marca del snippet: no" "0" "$(guard_edit "texto sin marca")"

echo
echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
