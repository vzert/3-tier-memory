#!/bin/bash
# Prueba del aviso «tomado por» en el Step 8a2 del cierre (p-f6e7be7f35, sobre C1 de 2.88.0).
#
# Que tiene que cumplir, y por que:
# - Cuando el cierre deja como `Proximo paso` un pendiente que OTRA ventana viva del proyecto tiene
#   marcado en `.tomados.json`, `marcar-retomar.py` (8a2) lo avisa con `⚠ tomado por:` y el nombre
#   de esa ventana. Sin esto el snippet manda a la sesion siguiente a un trabajo que ya lleva otra
#   (los 3 choques medidos el 2026-12-05 en plans/plan-tomado-por).
# - No avisa por la marca de la propia sesion que cierra, ni por la de una sesion muerta o ya
#   cerrada con session.add, ni por un id que no esta en el paso (el de «ver tambien»).
# - Solo avisa: la marca `_retomar` del paso y el codigo de salida no cambian. Un `.tomados.json`
#   roto o una ficha sin `session_id` no dan aviso ni error.
# - La ruta es la misma que escribe el hook tomado-por.sh, en el modelo A y en el modelo B.
set -e
BIN="$(cd "$(dirname "$0")" && pwd)"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
pass=0; fail=0
chk() { if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "  ok  $1"; else fail=$((fail+1)); echo "  FALLA $1: esperaba '$2', salio '$3'"; fi; }

export HOME="$T/home"
mkdir -p "$HOME/.claude/sessions"
P="$T/proj"; M="$P/memory"
# En Windows Python ve las rutas en forma nativa (C:\...): Git Bash las convierte al pasarlas como
# argumento o en HOME. El proyecto se codifica asi, como el que ve el hook (cwd nativo), y las rutas
# esperadas de la seccion 8 se comparan en esa forma (cygpath -w). 2.117.0.
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) WIN=1 ;; *) WIN=0 ;; esac
nativa() { if [ "$WIN" = 1 ]; then cygpath -w "$1"; else printf '%s' "$1"; fi; }
ENC=$(nativa "$P" | sed 's/[^A-Za-z0-9]/-/g')
MARCAS="$HOME/.claude/projects/$ENC/.tomados.json"
HOY=2026-12-07
YO=aaaaaaaa-0000-0000-0000-000000000001
OTRA=bbbbbbbb-0000-0000-0000-000000000002
# Un pid vivo (esta misma shell) y uno muerto.
VIVO=$$
MUERTO=999999; while kill -0 "$MUERTO" 2>/dev/null; do MUERTO=$((MUERTO-1)); done

emit() { python3 "$BIN/journal-emit.py" --memory-dir "$M" "$@"; }
marcar() { python3 "$BIN/marcar-retomar.py" "$M/sessions/2026-12-07-cierre.md" --hoy "$HOY"; }

ficha() {  # ficha "session_id" "texto del Proximo paso"
  { printf -- '---\ntype: session\ndate: %s\n' "$HOY"
    [ -n "$1" ] && printf 'session_id: %s\n' "$1"
    printf -- '---\n# demo\n\n## Como retomar\n\n```\nRetomamos: demo.\n\nLee memory/sessions/2026-12-07-cierre.md para el contexto completo.\n\n'
    printf 'Proximo paso: %s\n\nTerminas cuando: la prueba pasa.\n\nAntes de actuar, dime en 3 lineas donde quedamos.\n```\n' "$2"
  } > "$M/sessions/2026-12-07-cierre.md"
}

sesion() {  # sesion SID PID NOMBRE: el archivo de pid que escribe Claude Code
  printf '{"sessionId":"%s","pid":%s,"name":"%s"}\n' "$1" "$2" "$3" > "$HOME/.claude/sessions/$2.json"
}

marca() {  # marca ID SESION NOMBRE [ULTIMO]: una marca como la deja tomados.py
  mkdir -p "$(dirname "$MARCAS")"
  python3 - "$MARCAS" "$1" "$2" "$3" "${4:-}" <<'EOF'
import json, os, sys, time
ruta, i, s, n, ult = sys.argv[1:]
d = json.load(open(ruta)) if os.path.exists(ruta) else {}
t = float(ult) if ult else time.time()
d.setdefault(i, []).append({"sesion": s, "nombre": n, "desde": t, "ultimo": t, "transcript": "",
                            "avisados": []})
json.dump(d, open(ruta, "w"))
EOF
}

fixture() {
  rm -rf "$M" "$HOME/.claude/projects" "$HOME/.claude/sessions"
  mkdir -p "$M/pendientes" "$M/sessions" "$HOME/.claude/sessions"
  printf -- '---\ntype: index\n---\n# Pendientes\n\n## Alta prioridad\n\n## Media prioridad\n\n## Baja prioridad\n' > "$M/_pendientes.md"
  printf -- '# origen\n' > "$M/sessions/2026-12-01-origen.md"
  A=$(emit --type pendiente.add --text "anadir el aviso del paso A" --prioridad Media \
        --origen "[[sessions/2026-12-01-origen]]" --creado 2026-12-01)
  B=$(emit --type pendiente.add --text "medir el paso B" --prioridad Media \
        --origen "[[sessions/2026-12-01-origen]]" --creado 2026-12-01)
  python3 "$BIN/journal-compact.py" --memory-dir "$M" >/dev/null
}

avisos() { printf '%s\n' "$1" | grep -c '⚠ tomado por' || true; }

echo "1. otra ventana viva tiene marcado el id del paso: avisa con su nombre"
fixture; sesion "$OTRA" "$VIVO" "ventana-otra"; marca "$A" "$OTRA" "ventana-otra"
ficha "$YO" "seguir con el aviso ($A)."
set +e; out=$(marcar 2>&1); rc=$?; set -e
chk "1: un aviso" 1 "$(avisos "$out")"
chk "1: nombra la ventana y el id" 1 "$(printf '%s\n' "$out" | grep '⚠ tomado por' | grep -c "$A.*«ventana-otra»")"
chk "1: codigo de salida 0" 0 "$rc"
chk "1: la marca _retomar sigue" 1 "$(grep -m1 "_id: ${A}_" "$M/_pendientes.md" | grep -c "_retomar: $HOY")"

echo "1b. la ventana cambio de nombre despues de marcar, y la marca es de otro dia"
fixture; sesion "$OTRA" "$VIVO" "titulo nuevo"
marca "$A" "$OTRA" "proyecto-dc" "$(python3 -c 'import time; print(time.time() - 3 * 86400)')"
ficha "$YO" "seguir con el aviso ($A)."
if [ "$WIN" = 1 ]; then echo "  salto  1b: en Windows la vida no sale del pid"; else
out=$(marcar 2>&1)
chk "1b: nombra la ventana como se llama ahora" 1 "$(printf '%s\n' "$out" | grep '⚠ tomado por' | grep -c '«titulo nuevo»')"
chk "1b: la hora lleva su dia" 1 "$(printf '%s\n' "$out" | grep '⚠ tomado por' | grep -cE 'desde las [0-9]{2}:[0-9]{2} del [0-9]{2}/[0-9]{2}')"
fi
chk "1b: una marca de hoy no lleva dia" 0 "$(fixture; sesion "$OTRA" "$VIVO" "v"; marca "$A" "$OTRA" "v"; ficha "$YO" "seguir ($A)."; marcar 2>&1 | grep '⚠ tomado por' | grep -c ' del ' || true)"

echo "1c. la otra es la original de este fork, ya cerrada: no avisa"
fixture; marca "$A" "$OTRA" "original"
printf '{"type":"user","forkedFrom":{"sessionId":"%s"}}\n' "$OTRA" > "$(dirname "$MARCAS")/$YO.jsonl"
ficha "$YO" "seguir con el aviso ($A)."
chk "1c: sin aviso" 0 "$(avisos "$(marcar 2>&1)")"

echo "2. la marca es de la propia sesion que cierra: no avisa"
fixture; sesion "$YO" "$VIVO" "yo"; marca "$A" "$YO" "yo"
ficha "$YO" "seguir con el aviso ($A)."
chk "2: sin aviso" 0 "$(avisos "$(marcar 2>&1)")"

echo "3. la otra sesion esta muerta (pid muerto, sin actividad en 2 h): no avisa"
fixture; sesion "$OTRA" "$MUERTO" "muerta"; marca "$A" "$OTRA" "muerta" 1000
ficha "$YO" "seguir con el aviso ($A)."
chk "3: sin aviso" 0 "$(avisos "$(marcar 2>&1)")"

echo "4. la otra sesion ya cerro con session.add: no avisa"
fixture; sesion "$OTRA" "$VIVO" "cerrada"; marca "$A" "$OTRA" "cerrada"
printf '{"%s": %s}\n' "$OTRA" "$(date +%s)" > "${MARCAS%.json}.cerradas.json"
ficha "$YO" "seguir con el aviso ($A)."
chk "4: sin aviso" 0 "$(avisos "$(marcar 2>&1)")"

echo "5. el id marcado va tras «ver tambien», no en el paso: no avisa"
fixture; sesion "$OTRA" "$VIVO" "ventana-otra"; marca "$B" "$OTRA" "ventana-otra"
ficha "$YO" "seguir con el aviso ($A); ver tambien $B."
chk "5: sin aviso" 0 "$(avisos "$(marcar 2>&1)")"

echo "6. .tomados.json roto: sin aviso, sin error, la marca _retomar sigue"
fixture; mkdir -p "$(dirname "$MARCAS")"; printf '{roto' > "$MARCAS"
ficha "$YO" "seguir con el aviso ($A)."
set +e; out=$(marcar 2>&1); rc=$?; set -e
chk "6: sin aviso" 0 "$(avisos "$out")"
chk "6: codigo de salida 0" 0 "$rc"
chk "6: sin traza de python" 0 "$(printf '%s\n' "$out" | grep -c Traceback || true)"
chk "6: la marca _retomar sigue" 1 "$(grep -m1 "_id: ${A}_" "$M/_pendientes.md" | grep -c "_retomar: $HOY")"

echo "7. ficha sin session_id: no consulta (no sabria cual es la marca propia)"
fixture; sesion "$OTRA" "$VIVO" "ventana-otra"; marca "$A" "$OTRA" "ventana-otra"
ficha "" "seguir con el aviso ($A)."
chk "7: sin aviso" 0 "$(avisos "$(marcar 2>&1)")"

echo "8. modelo A: la memoria vive en ~/.claude/projects/<proy>/memory"
chk "ruta modelo A" "$(nativa "$HOME/.claude/projects/-x-y/.tomados.json")" \
  "$(python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import tomados; print(tomados.ruta_marcas(sys.argv[2]))' "$BIN" "$HOME/.claude/projects/-x-y/memory" | tr -d '\r')"
chk "ruta modelo B (la del hook)" "$(nativa "$MARCAS")" \
  "$(python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import tomados; print(tomados.ruta_marcas(sys.argv[2]))' "$BIN" "$M" | tr -d '\r')"

echo "RESULTADO: $pass ok, $fail fallas"
[ "$fail" -eq 0 ]
