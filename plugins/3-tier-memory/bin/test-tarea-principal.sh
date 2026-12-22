#!/bin/bash
# Prueba de F5 del plan de hilos, entrega 2 (diseno [[research/diseno-cierre-hilos-f3]] §6-§8,
# aprobado por el usuario el 2026-12-02; plan aprobado por el usuario el 2026-12-06, d50):
#
#  1. checkpoint-audit.py `snippet.tarea_principal` BLOQUEA (SALTADO) en fichas desde
#     DESDE_TAREA_PRINCIPAL cuando la ficha recibio un paso (`hilo_paso`) o guarda su primera orden
#     (`hilo_objetivo`) y:
#       - el bloque no lleva `Tarea principal:` con el hilo abierto;
#       - `Tarea principal:` no cita el `hilo_paso` sellado (H2: otro pendiente subio a su lugar);
#       - `cerrada; sigue <id>` apunta a un id que no es del hilo;
#       - `cerrada` sin `sigue <id>` con el recibido cerrado y otro hijo del hilo abierto (2.87.0, d94);
#       - el `Proximo paso` cita otra cosa y la tarea principal no lleva estado con fecha;
#       - la linea de una sola forma dice `Ninguno` con un pendiente abierto del hilo (H1), no nombra
#         la tarea principal, o no lleva el estado y la fecha del hijo que vuelve antes (regla 6;
#         con un aparcado y un esperando en la misma fecha valen los dos, 2.87.0, d93);
#       - `Tarea principal:` trae el texto de la plantilla sin rellenar.
#  2. La linea de estado con el texto de la plantilla (`<quién>`, `[[sessions/<ficha>]]`,
#     `AAAA-MM-DD`) no es una linea de estado (snippet.proximo_paso SALTADO).
#  3. `snippet.titulo_paso` ya no existe (lo sustituye el anterior, §6).
#  4. El prompt del recordatorio de calendario (Step 8c) lleva `Tarea principal:` y
#     pendientes_afines.recibido() sella desde ella sin tragarse `Contexto:` ni `Comprueba:`.
#
# Casos 1 y 2 del diseno: sin cambio salvo la linea nueva (no regresion). Fixtures sinteticos
# (p-1125570a31). Uso: test-tarea-principal.sh   (exit 0 = todo verde)
set -u
BIN="$(cd "$(dirname "$0")" && pwd)"
PLUG="$(cd "$BIN/.." && pwd)"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
pass=0; fail=0
chk() { if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "  ok  $1"; else fail=$((fail+1)); echo "  FALLA $1: esperaba '$2', salio '$3'"; fi; }
unset CLAUDE_CODE_SESSION_ID CLAUDE_PROJECT_DIR
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8

M="$T/memory"
FECHA=2026-12-08
SLUG=$FECHA-demo
REC=p-a1a1a1a1a1    # el paso recibido (hilo_paso)
HOYP=p-b2b2b2b2b2   # otro pendiente del hilo, nacido en la sesion, hacible hoy
HIJO1=p-c3c3c3c3c3  # hijo del hilo que vuelve el 2026-12-10
HIJO2=p-d4d4d4d4d4  # hijo del hilo bloqueado, revisar 2026-12-12
AJENO=p-e5e5e5e5e5  # pendiente abierto de otro hilo

# linea ID TEXTO EXTRA: una linea `- [ ]` de _pendientes.md (EXTRA = metadatos, p. ej. `_revisar: …_ — `)
linea() { printf -- '- [ ] %s — %s_creado: 2026-12-01_ — _id: %s_\n' "$2" "${3:-}" "$1"; }
# memoria LINEAS...: _pendientes.md con esas lineas en Alta.
memoria() {
  rm -rf "$M"; mkdir -p "$M/sessions" "$M/pendientes"
  { printf -- '---\ntype: index\n---\n# Pendientes\n\n## Alta prioridad\n\n'; for l in "$@"; do printf '%s\n' "$l"; done
    printf -- '\n## Media prioridad\n\n## Baja prioridad\n'; } > "$M/_pendientes.md"
}
# ficha RETOMAR [FRONTMATTER] [FECHA]: la ficha con ese `## Como retomar`.
ficha() {
  local f="${3:-$FECHA}"
  python3 - "$M/sessions/$f-demo.md" "$1" "${2:-}" "$f" <<'PY'
import sys
p, r, fm, f = sys.argv[1], sys.argv[2].replace("\\n", "\n"), sys.argv[3].replace("\\n", "\n"), sys.argv[4]
open(p, "w", encoding="utf-8").write(
    "---\ntype: session\ndate: " + f + "\n" + (fm + "\n" if fm else "") + "---\n# Demo\n\n## Contexto\nalgo\n\n"
    "## Bugs fixed\n- Ninguno\n\n## Plans\n- Ninguno\n\n## Research\n- Ninguno\n\n## Learnings generados\n- Ninguno\n\n"
    "## Pendientes\n- Ninguno\n\n## Commits\n- `abc1234`\n\n## Como retomar\n\n" + r + "\n\n## Related\n- [[_pendientes]]\n")
PY
}
audit() { local f="${1:-$FECHA}"; python3 "$BIN/checkpoint-audit.py" "$M" --session-file "$M/sessions/$f-demo.md" --no-git --hoy "$f" --solo-snippet --json 2>/dev/null; }
estado() { audit "${2:-$FECHA}" | python3 -c "import json,sys; print(next((x['estado'] for x in json.load(sys.stdin) if x['clave']==sys.argv[1]), 'NADA'))" "$1"; }
afi() { python3 -c "import importlib.util,sys,json;s=importlib.util.spec_from_file_location('a',sys.argv[1]);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);$2" "$BIN/pendientes_afines.py" "${@:3}"; }
bloque() {  # bloque TAREA PASO: un snippet de bloque; TAREA vacia = sin la linea
  local tp=""; [ -n "$1" ] && tp="Tarea principal: $1\n\n"
  printf '```\nRetomamos: colector demo — sigue.\n\n%sLee memory/sessions/%s.md para el contexto completo.\n\nProximo paso: %s\n\nAntes de actuar, dime en 3 lineas donde quedamos.\n```' "$tp" "$SLUG" "$2"
}
FM_REC="hilo_paso: $REC"
FM_HOY="hilo_paso: $REC\nhilo_trabajados: $HIJO1, $HIJO2"

echo "== caso 1: tarea principal cerrada, hilo cerrado =="
memoria "$(linea $AJENO 'Algo de otro hilo')"
ficha "Ninguno — colector demo cerrado: publicado y avisado." "$FM_REC"
chk "Ninguno con el hilo cerrado pasa" "HECHO" "$(estado snippet.tarea_principal)"
ficha "$(bloque "" "revisar el otro hilo ($AJENO).")" "$FM_REC"
chk "bloque sin Tarea principal con el hilo cerrado pasa" "HECHO" "$(estado snippet.tarea_principal)"

echo "== caso 2: tarea principal abierta y hacible hoy =="
memoria "$(linea $REC 'Publicar el colector demo')"
ficha "$(bloque "colector demo ($REC) — abierta, es el próximo paso." "publicarlo ($REC).")" "$FM_REC"
chk "con Tarea principal que cita el recibido pasa" "HECHO" "$(estado snippet.tarea_principal)"
ficha "$(bloque "" "publicarlo ($REC).")" "$FM_REC"
chk "bloque sin Tarea principal con el hilo abierto bloquea" "SALTADO" "$(estado snippet.tarea_principal)"
# Revisor r1: `ver también p-…` es una referencia, no otro objetivo (VER_TAMBIEN, como el resto del audit).
ficha "$(bloque "colector demo ($REC) — abierta, es el próximo paso." "publicarlo ($REC); ver también $AJENO.")" "$FM_REC"
chk "Proximo paso con ver tambien p-…: pasa" "HECHO" "$(estado snippet.tarea_principal)"
# Revisor r1: texto tecnico entre angulos (`<head>`) no es la plantilla sin rellenar.
ficha "$(bloque "mover el snippet al <head> ($REC) — abierta, es el próximo paso." "publicarlo ($REC).")" "$FM_REC"
chk "Tarea principal con <head>: pasa" "HECHO" "$(estado snippet.tarea_principal)"

echo "== caso 3: tarea principal aparcada con fecha y otra cosa hacible hoy (H2) =="
memoria "$(linea $REC 'Publicar el colector demo' '_revisar: 2026-12-10_ — ')" \
        "$(linea $HOYP 'Avisar si los datos se quedan viejos' "_origen: [[sessions/$SLUG]]_ — ")"
ficha "$(bloque "colector demo ($REC) — aparcada hasta 2026-12-10." "avisar si los datos se quedan viejos ($HOYP).")" "$FM_REC"
chk "Tarea principal aparcada con fecha y paso de hoy aparte: pasa" "HECHO" "$(estado snippet.tarea_principal)"
ficha "$(bloque "avisar de datos viejos ($HOYP) — abierta, es el próximo paso." "avisar si los datos se quedan viejos ($HOYP).")" "$FM_REC"
chk "otro pendiente en el lugar del recibido (H2): bloquea" "SALTADO" "$(estado snippet.tarea_principal)"
ficha "$(bloque "colector demo ($REC) — abierta, es el próximo paso." "avisar si los datos se quedan viejos ($HOYP).")" "$FM_REC"
chk "paso de hoy distinto y tarea sin estado con fecha: bloquea" "SALTADO" "$(estado snippet.tarea_principal)"
ficha "$(bloque "" "avisar si los datos se quedan viejos ($HOYP).")" "$FM_REC"
chk "sin Tarea principal (el cierre real de H2): bloquea" "SALTADO" "$(estado snippet.tarea_principal)"
# 2.125.0: un plan en el Proximo paso no es «otra cosa» si el paso cita un pendiente que la Tarea
# principal ya cita (4 falsos bloqueos medidos el 2026-12-20, research/tarea-principal-uso-real).
ficha "$(bloque "colector demo ($REC) — abierta, es el próximo paso." "publicarlo ($REC, plan-colector-demo).")" "$FM_REC"
chk "Proximo paso con el mismo pendiente y su plan: pasa" "HECHO" "$(estado snippet.tarea_principal)"
ficha "$(bloque "webhooks demo ($REC) — cerrada; sigue avisar ($HOYP)." "avisar si los datos se quedan viejos ($HOYP, plan-colector-demo).")" "$FM_REC"
chk "cerrada; sigue <id> y el paso cita ese id y su plan: pasa" "HECHO" "$(estado snippet.tarea_principal)"
ficha "$(bloque "colector demo ($REC) — abierta, es el próximo paso." "rehacer el plan entero (plan-colector-demo).")" "$FM_REC"
chk "Proximo paso con solo un plan, sin pendiente: bloquea" "SALTADO" "$(estado snippet.tarea_principal)"
ficha "$(bloque "colector demo ($REC) — abierta, es el próximo paso." "avisar ($HOYP, plan-colector-demo).")" "$FM_REC"
chk "Proximo paso con otro pendiente y un plan: bloquea" "SALTADO" "$(estado snippet.tarea_principal)"

echo "== caso 4: tarea principal aparcada y nada hacible hoy (H1) =="
memoria "$(linea $REC 'Publicar el colector demo' '_revisar: 2026-12-10_ — ')"
ficha "Aparcado hasta 2026-12-10 — colector demo: publicarlo ($REC). Hoy no hay nada; el prompt va en el recordatorio de calendario." "$FM_REC"
chk "Aparcado hasta con el recibido: pasa" "HECHO" "$(estado snippet.tarea_principal)"
ficha "Ninguno — todo lo abierto tiene fecha y va en el calendario." "$FM_REC"
chk "Ninguno con el recibido abierto: bloquea" "SALTADO" "$(estado snippet.tarea_principal)"
ficha "Aparcado hasta 2026-12-10 — colector demo: publicarlo. Hoy no hay nada." "$FM_REC"
chk "linea de estado que no nombra la tarea principal: bloquea" "SALTADO" "$(estado snippet.tarea_principal)"
memoria "$(linea $HOYP 'Medir el colector' "_origen: [[sessions/$SLUG]]_ — _revisar: 2026-12-11_ — ")"
ficha "Ninguno — colector demo ($REC) cerrado." "$FM_REC"
chk "Ninguno con un pendiente nacido en la sesion y aparcado: bloquea" "SALTADO" "$(estado snippet.tarea_principal)"
memoria "$(linea $REC 'Publicar el colector demo' '_revisar: 2026-12-10_ — ')"
ficha "Ninguno — todo lo abierto tiene fecha." "$FM_REC" 2026-12-01
chk "ficha anterior al corte: no bloquea" "HECHO" "$(estado snippet.tarea_principal 2026-12-01)"

echo "== caso 5 mixto: el estado es el del hijo que vuelve antes =="
memoria "$(linea $HIJO1 'Vigilar I7' '_revisar: 2026-12-10_ — ')" \
        "$(linea $HIJO2 'I6 espera a dev' '_bloqueado: dev_ — _revisar: 2026-12-12_ — ')"
ficha "Aparcado hasta 2026-12-10 — webhooks demo ($REC) cerrado; sigue vigilar I7 ($HIJO1); I6 espera a dev, revisar 2026-12-12 ($HIJO2)." "$FM_HOY"
chk "estado y fecha del hijo que vuelve antes: pasa" "HECHO" "$(estado snippet.tarea_principal)"
ficha "Esperando a dev (revisar 2026-12-12) — webhooks demo ($REC) cerrado; sigue I6 ($HIJO2) y vigilar I7 ($HIJO1)." "$FM_HOY"
chk "estado de un hijo que vuelve despues: bloquea" "SALTADO" "$(estado snippet.tarea_principal)"
ficha "Ninguno — webhooks demo ($REC) cerrado; lo demas tiene fecha." "$FM_HOY"
chk "Ninguno con hijos abiertos: bloquea" "SALTADO" "$(estado snippet.tarea_principal)"
memoria "$(linea $HIJO2 'I6 espera a dev' '_bloqueado: dev_ — _revisar: 2026-12-12_ — ')"
ficha "Esperando a dev (revisar 2026-12-12) — webhooks demo ($REC) cerrado; sigue I6 ($HIJO2)." "$FM_HOY"
chk "el hijo que vuelve antes esta bloqueado: Esperando a pasa" "HECHO" "$(estado snippet.tarea_principal)"
memoria "$(linea $HIJO1 'Vigilar I7' '_revisar: 2026-12-10_ — ')" "$(linea $AJENO 'Algo de otro hilo')"
ficha "$(bloque "webhooks demo ($REC) cerrada; sigue vigilar I7 ($HIJO1), aparcada hasta 2026-12-10." "revisar otra cosa ($AJENO).")" "$FM_HOY"
chk "cerrada; sigue <id del hilo>: pasa" "HECHO" "$(estado snippet.tarea_principal)"
ficha "$(bloque "webhooks demo ($REC) cerrada; sigue otra cosa ($AJENO), aparcada hasta 2026-12-10." "revisar otra cosa ($AJENO).")" "$FM_HOY"
chk "cerrada; sigue <id de otro hilo>: bloquea" "SALTADO" "$(estado snippet.tarea_principal)"
memoria "$(linea $HIJO1 'Vigilar I7' '_revisar: 2026-12-10_ — ')" "$(linea $AJENO 'El paraguas' "_relacionado: ${REC}_ — ")"
ficha "$(bloque "webhooks demo ($REC) cerrada; sigue el paraguas ($AJENO), aparcada hasta 2026-12-10." "revisar otra cosa ($HIJO1).")" "$FM_HOY"
chk "cerrada; sigue <id ligado al recibido por _relacionado>: pasa" "HECHO" "$(estado snippet.tarea_principal)"

echo "== caso 5 empate: aparcado y esperando vuelven la misma fecha (2.87.0, d93) =="
# Antes de 2.87.0 estado_hilo desempataba por orden alfabetico y solo `Aparcado` pasaba
# (p-30c927d042). Decision del usuario (d93): con la fecha empatada, pasan las dos formas.
memoria "$(linea $HIJO1 'Vigilar I7' '_revisar: 2026-12-10_ — ')" \
        "$(linea $HIJO2 'I6 espera a dev' '_bloqueado: dev_ — _revisar: 2026-12-10_ — ')"
ficha "Aparcado hasta 2026-12-10 — webhooks demo ($REC) cerrado; sigue vigilar I7 ($HIJO1); I6 espera a dev, revisar 2026-12-10 ($HIJO2)." "$FM_HOY"
chk "empate: Aparcado hasta con la fecha comun pasa" "HECHO" "$(estado snippet.tarea_principal)"
ficha "Esperando a dev (revisar 2026-12-10) — webhooks demo ($REC) cerrado; sigue I6 ($HIJO2); vigilar I7 aparcado hasta 2026-12-10 ($HIJO1)." "$FM_HOY"
chk "empate: Esperando a con la fecha comun pasa" "HECHO" "$(estado snippet.tarea_principal)"
ficha "Esperando a dev (revisar 2026-12-12) — webhooks demo ($REC) cerrado; sigue I6 ($HIJO2)." "$FM_HOY"
chk "empate: Esperando a con otra fecha bloquea" "SALTADO" "$(estado snippet.tarea_principal)"
memoria "$(linea $HIJO2 'I6 espera a dev' '_bloqueado: dev_ — _revisar: 2026-12-10_ — ')" \
        "$(linea $HIJO1 'Vigilar I7' '_revisar: 2026-12-10_ — ')"
ficha "Aparcado hasta 2026-12-10 — webhooks demo ($REC) cerrado; sigue vigilar I7 ($HIJO1); I6 espera a dev, revisar 2026-12-10 ($HIJO2)." "$FM_HOY"
chk "empate en otro orden de filas: Aparcado hasta pasa" "HECHO" "$(estado snippet.tarea_principal)"
memoria "$(linea $HIJO1 'Vigilar I7' '_revisar: 2026-12-10_ — ')" \
        "$(linea $HIJO2 'I6 espera a dev' '_bloqueado: dev_ — _revisar: 2026-12-12_ — ')"
ficha "Esperando a dev (revisar 2026-12-10) — webhooks demo ($REC) cerrado; sigue I6 ($HIJO2)." "$FM_HOY"
chk "sin empate: Esperando a con la fecha del aparcado bloquea" "SALTADO" "$(estado snippet.tarea_principal)"

echo "== caso 5 cerrada: 'cerrada.' sin sigue con otro hijo abierto (2.87.0, d94) =="
# Antes de 2.87.0 pasaba y el hilo vivo quedaba sin nombre (p-ab7bf93ed0). Decision del usuario
# (d94): se frena si otro hijo del hilo sigue abierto; con el hilo cerrado, `cerrada.` sola pasa.
memoria "$(linea $HIJO1 'Vigilar I7' '_revisar: 2026-12-10_ — ')"
ficha "$(bloque "webhooks demo ($REC) — cerrada." "revisar el despliegue de webhooks demo.")" "$FM_HOY"
chk "cerrada sin sigue con otro hijo abierto: bloquea" "SALTADO" "$(estado snippet.tarea_principal)"
ficha "$(bloque "webhooks demo ($REC) — cerrada; sigue sin id." "revisar el despliegue de webhooks demo.")" "$FM_HOY"
chk "cerrada; sigue sin id con otro hijo abierto: bloquea" "SALTADO" "$(estado snippet.tarea_principal)"
ficha "$(bloque "webhooks demo ($REC) — cerrada; sigue vigilar I7 ($HIJO1), aparcada hasta 2026-12-10." "revisar el despliegue de webhooks demo.")" "$FM_HOY"
chk "cerrada; sigue <hijo abierto>: pasa" "HECHO" "$(estado snippet.tarea_principal)"
memoria "$(linea $AJENO 'Algo de otro hilo')"
ficha "$(bloque "webhooks demo ($REC) — cerrada." "revisar el despliegue de webhooks demo.")" "$FM_HOY"
chk "cerrada sin sigue con el hilo cerrado: pasa" "HECHO" "$(estado snippet.tarea_principal)"
memoria "$(linea $REC 'Publicar webhooks demo')"
ficha "$(bloque "webhooks demo ($REC) — abierta, es el próximo paso." "publicarlo ($REC).")" "$FM_REC"
chk "abierta (no cerrada) con el recibido abierto: pasa" "HECHO" "$(estado snippet.tarea_principal)"
# Limite: la regla mira si el recibido esta cerrado en _pendientes.md. Con el recibido abierto, un
# `cerrado` que habla de otra cosa no frena (evita el falso bloqueo).
memoria "$(linea $REC 'Publicar webhooks demo')" "$(linea $HIJO1 'Vigilar I7' '_revisar: 2026-12-10_ — ')"
ficha "$(bloque "webhooks demo ($REC) — abierta, es el próximo paso; el ticket viejo quedó cerrado." "publicarlo ($REC).")" "$FM_HOY"
chk "abierta que menciona algo cerrado, con otro hijo abierto: pasa" "HECHO" "$(estado snippet.tarea_principal)"
memoria "$(linea $HIJO1 'Vigilar I7' '_revisar: 2026-12-10_ — ')"
ficha "$(bloque "webhooks demo ($REC) — Cerrado." "revisar el despliegue de webhooks demo.")" "$FM_HOY"
chk "Cerrado (masculino, mayuscula) sin sigue con otro hijo abierto: bloquea" "SALTADO" "$(estado snippet.tarea_principal)"
# Revisor r1 de 2.87.0: con un plan como recibido (sin id `p-`) no hay pendiente que mirar si esta
# cerrado; la regla nueva no aplica y un `cerrada` que habla de una fase no frena.
memoria "$(linea $HIJO1 'Fase 3 del plan demo' '_relacionado: plan-demo_ — ')"
ficha "$(bloque "plan demo (plan-demo) — abierta, es el próximo paso; la fase 2 quedó cerrada." "fase 3 del plan demo (plan-demo).")" "hilo_paso: plan-demo"
chk "plan recibido abierto con una fase cerrada: pasa" "HECHO" "$(estado snippet.tarea_principal)"

echo "== caso 6: lo lleva otra sesion =="
memoria "$(linea $HIJO1 'Grupo siguiente de secretos')"
ficha "Lo lleva otra sesión — secretos demo ($HIJO1): grupo 2 ($REC) cerrado; el siguiente en [[sessions/2026-12-07-otra]]." "hilo_paso: $REC\nhilo_trabajados: $HIJO1"
chk "Lo lleva otra sesion con la ficha: pasa" "HECHO" "$(estado snippet.tarea_principal)"
chk "  (y es una linea de estado)" "HECHO" "$(estado snippet.proximo_paso)"
ficha "Lo lleva otra sesión — <hilo>: <tarea principal> (<id>) en [[sessions/<ficha>]]." "hilo_paso: $REC\nhilo_trabajados: $HIJO1"
chk "Lo lleva otra sesion con la plantilla sin rellenar: no es linea de estado" "SALTADO" "$(estado snippet.proximo_paso)"
ficha "Esperando a <quién> (revisar 2026-12-12) — secretos demo ($HIJO1)." "hilo_paso: $REC\nhilo_trabajados: $HIJO1"
chk "Esperando a <quién>: no es linea de estado" "SALTADO" "$(estado snippet.proximo_paso)"
ficha "Aparcado hasta AAAA-MM-DD — secretos demo ($HIJO1)." "hilo_paso: $REC\nhilo_trabajados: $HIJO1"
chk "Aparcado hasta AAAA-MM-DD: no es linea de estado" "SALTADO" "$(estado snippet.proximo_paso)"
ficha "Aparcado hasta 2026-12-10 — secretos demo: pegar en <head> ($HIJO1)." "hilo_paso: $REC\nhilo_trabajados: $HIJO1"
chk "Aparcado hasta con <head> en el texto sigue siendo linea de estado" "HECHO" "$(estado snippet.proximo_paso)"

echo "== caso 7: sesion sin paso recibido (hilo_objetivo) =="
memoria "$(linea $HOYP 'Quitar el token de las ejecuciones' "_origen: [[sessions/$SLUG]]_ — ")"
ficha "$(bloque "" "quitar el token de las ejecuciones ($HOYP).")" "hilo_objetivo: \"revisar el aviso de dias 0\""
chk "bloque sin Tarea principal con hilo_objetivo: bloquea" "SALTADO" "$(estado snippet.tarea_principal)"
ficha "$(bloque "corregir el aviso de dias 0 — esperando el despliegue que lleva otra sesion." "quitar el token de las ejecuciones ($HOYP).")" "hilo_objetivo: \"revisar el aviso de dias 0\""
chk "con Tarea principal: pasa" "HECHO" "$(estado snippet.tarea_principal)"
ficha "$(bloque "<qué> (<id>) — <estado>." "quitar el token de las ejecuciones ($HOYP).")" "hilo_objetivo: \"revisar el aviso de dias 0\""
chk "Tarea principal con la plantilla sin rellenar: bloquea" "SALTADO" "$(estado snippet.tarea_principal)"
ficha "$(bloque "" "quitar el token de las ejecuciones ($HOYP).")" ""
chk "sin hilo_paso ni hilo_objetivo: no aplica" "HECHO" "$(estado snippet.tarea_principal)"

echo "== PLANTILLA: los marcadores salen de la plantilla, por construccion (revisor r2) =="
# Todo `<…>` de las lineas de estado y de `Tarea principal:` de Step 8 (y los que el revisor vio
# copiables: `<plan>`, `<N>`, `<fecha>`) tiene que casar; el HTML real de un snippet, no.
cat > "$T/marcadores.py" <<'PY'
import importlib.util, re, sys
s = importlib.util.spec_from_file_location("a", sys.argv[1]); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
pref = ("aparcado hasta", "esperando a", "lo lleva otra sesi", "ninguno", "tarea principal:", "<estado>")
ms = {"<plan>", "<N>", "<fecha>"}
for l in open(sys.argv[2], encoding="utf-8").read().splitlines():
    if l.strip().strip("`").strip().lower().startswith(pref):
        ms.update(re.findall(r"<[^<>`]{1,60}>", l))
faltan = sorted(x for x in ms if not m.PLANTILLA.search(x))
html = sum(bool(m.PLANTILLA.search(x)) for x in ["<head>", "<div>", '<a href="x">', "<br/>", "<p-0123456789>"])
sys.stdout.reconfigure(newline="\n")  # en Windows, sin esto sale CRLF y `read` guarda el \r (2.83.0)
print(len(ms), html, " ".join(faltan) or "ninguno")
PY
read -r NMARC NHTML FALTAN < <(python3 "$T/marcadores.py" "$BIN/pendientes_afines.py" "$PLUG/templates/checkpoint-3t-step8.md")
# 2.83.0: en Windows Python escribe CRLF y `read` deja el \r pegado al ultimo campo (platforms de
# c16e78f: «salio 'ninguno\r'»). marcadores.py escribe con newline='\n'; este aserto lo comprueba en
# Linux con un sitecustomize que pone la salida en CRLF, como Windows.
mkdir -p "$T/crlf"; printf 'import sys\nsys.stdout.reconfigure(newline="\\r\\n")\n' > "$T/crlf/sitecustomize.py"
read -r _ _ FALTAN_CRLF < <(PYTHONPATH="$T/crlf" python3 "$T/marcadores.py" "$BIN/pendientes_afines.py" "$PLUG/templates/checkpoint-3t-step8.md")
chk "con salida CRLF (Windows) el ultimo campo no trae \\r" "ninguno" "$FALTAN_CRLF"
chk "todos los marcadores de la plantilla casan" "ninguno" "$FALTAN"
chk "se leyeron al menos 10 marcadores" "1" "$([ "${NMARC:-0}" -ge 10 ] && echo 1 || echo "$NMARC")"
chk "el HTML de un snippet real no es plantilla" "0" "$NHTML"

echo "== snippet.titulo_paso retirado =="
memoria "$(linea $REC 'Publicar el colector demo' '_revisar: 2026-12-10_ — ')" "$(linea $HOYP 'Avisar' "_origen: [[sessions/$SLUG]]_ — ")"
ficha "$(printf '```\nRetomamos: colector demo (%s).\n\nTarea principal: colector demo (%s) — aparcada hasta 2026-12-10.\n\nProximo paso: avisar (%s).\n```' "$REC" "$REC" "$HOYP")" "$FM_REC"
chk "snippet.titulo_paso ya no sale" "NADA" "$(estado snippet.titulo_paso)"

echo "== calendario (Step 8c): el prompt lleva Tarea principal y se sella desde ella =="
grep -q '^Tarea principal: <tarea principal del hilo> (<id>)' "$PLUG/templates/checkpoint-3t-step8.md"
chk "la plantilla del prompt lleva Tarea principal" "0" "$?"
PROMPT="Proyecto: demo — /tmp/demo
Retomamos: vigilar I7 _id: ${HIJO1}_
Tarea principal: webhooks demo ($REC) cerrada; sigue vigilar I7 ($HIJO1)
Contexto: memory/sessions/$SLUG.md
Comprueba: que I7 no fallo; Despues: $AJENO
Si ya no aplica, cierralo con /checkpoint-3t en vez de dejarlo abierto."
chk "recibido() sella la tarea principal, sin los ids de Comprueba" "['$HIJO1']" \
  "$(afi _ "print(m.recibido(sys.argv[2])['paso'])" "$PROMPT")"

PROMPT2="Proyecto: demo — /tmp/demo
Retomamos: vigilar I7 _id: ${HIJO1}_
Tarea principal: webhooks demo ($REC) cerrada; sigue vigilar I7 ($HIJO1)
Comprueba: que I7 no fallo; Despues: $AJENO"
chk "sin Contexto: Comprueba tambien corta la tarea principal" "['$HIJO1']" \
  "$(afi _ "print(m.recibido(sys.argv[2])['paso'])" "$PROMPT2")"

echo
echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
