#!/usr/bin/env bash
# Pruebas de print-como-retomar.py (2.25.6, checkpoint-3t Step 8b): lee el bloque `## Como
# retomar` que Step 8a ya escribio en el session file y lo re-imprime en el formato de terminal
# correcto — para que el agente pegue su stdout en vez de redactar el bloque otra vez.
#
# Caso A es el que un adversario externo encontro roto en produccion (2026-09-15,
# memory/sessions/2026-09-15-repair-plans-index-fase2.md, archivo real de este repo): la forma de
# una linea del caso 5 ("Ninguno — ...") venia envuelta en dos renglones fisicos en el markdown de
# origen, y el script la imprimia partida en dos lineas en vez de colapsada a una.
#
# Uso: test-print-como-retomar.sh   (exit 0 = todo verde)
set -u
BIN="$(cd "$(dirname "$0")" && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
FAIL=0

ok()   { printf '  ok   %s\n' "$1"; }
bad()  { printf '  FAIL %s\n' "$1"; FAIL=1; }
check(){ [ "$2" = "$3" ] && ok "$1" || { bad "$1"; printf '       esperado: %s\n       real:     %s\n' "$3" "$2"; }; }

# Las pruebas A-F miden el cierre de Step 8b, que corre con `--cierre` (2.108.0). La G mide los modos.
correr() { python3 "$BIN/print-como-retomar.py" --cierre "$1"; }

echo "A. forma de una linea ENVUELTA en varios renglones fisicos colapsa a una sola linea"
FA="$TMP/a.md"
cat > "$FA" <<'EOF'
## Como retomar

Ninguno — el plan `plan-x` cerro con sus 4 fases resueltas; no queda trabajo
abierto de este plan.

## Related
EOF
OUTA="$(correr "$FA")"
check "una sola linea de salida" "$(printf '%s\n' "$OUTA" | wc -l | tr -d ' ')" "1"
check "contenido completo, sin partir" "$OUTA" \
  "🔁 Como retomar: Ninguno — el plan \`plan-x\` cerro con sus 4 fases resueltas; no queda trabajo abierto de este plan."

echo "B. forma de una linea SIN envolver (caso comun) sale identica"
FB="$TMP/b.md"
cat > "$FB" <<'EOF'
## Como retomar

Ninguno — sesion de verificacion puntual, no dejo trabajo pendiente.

## Related
EOF
check "linea tal cual" "$(correr "$FB")" "🔁 Como retomar: Ninguno — sesion de verificacion puntual, no dejo trabajo pendiente."

echo "C. bloque fenced completo: cabecera 🔁 y el snippet dentro de un fence (2.44.0), contenido intacto"
FC="$TMP/c.md"
cat > "$FC" <<'EOF'
## Como retomar

```
Retomamos: contexto de prueba.

Lee memory/sessions/X.md para el contexto completo.

Proximo paso: hacer Y.

Antes de actuar, dime en 3 lineas donde quedamos.
```

## Related
EOF
OUTC="$(correr "$FC")"
check "empieza con la cabecera 🔁" "$(printf '%s\n' "$OUTC" | head -1)" "🔁 Siguiente sesión — copia y pega:"
check "abre el fence en la segunda linea" "$(printf '%s\n' "$OUTC" | sed -n 2p)" "\`\`\`"
check "cierra el fence en la ultima" "$(printf '%s\n' "$OUTC" | tail -1)" "\`\`\`"
check "sin separadores ni introduccion" "$(printf '%s\n' "$OUTC" | grep -c '───\|Copia y pega esto')" "0"
check "conserva el contenido del fence" "$(printf '%s\n' "$OUTC" | grep -c 'Retomamos: contexto de prueba.')" "1"

echo "D. placeholder sin llenar (Step 8a no corrio): exit 1, sin stdout"
FD="$TMP/d.md"
cat > "$FD" <<'EOF'
## Como retomar
<filled in Step 8>

## Related
EOF
python3 "$BIN/print-como-retomar.py" --cierre "$FD" >"$TMP/d.out" 2>"$TMP/d.err"; RCD=$?
check "sale con error" "$([ "$RCD" -ne 0 ] && echo si || echo no)" "si"
check "stdout vacio (no imprime el placeholder)" "$([ -s "$TMP/d.out" ] && echo tiene || echo vacio)" "vacio"
check "avisa por stderr" "$(grep -c 'todavia no lleno' "$TMP/d.err")" "1"

echo "E. sin seccion '## Como retomar': exit 1, avisa"
FE="$TMP/e.md"
cat > "$FE" <<'EOF'
## Contexto
algo

## Related
EOF
python3 "$BIN/print-como-retomar.py" --cierre "$FE" >"$TMP/e.out" 2>"$TMP/e.err"; RCE=$?
check "sale con error" "$([ "$RCE" -ne 0 ] && echo si || echo no)" "si"
check "avisa por stderr" "$(grep -c 'no tiene seccion' "$TMP/e.err")" "1"

echo "F. seccion es la ultima del archivo (sin '## ' siguiente, EOF corta la seccion)"
FF="$TMP/f.md"
cat > "$FF" <<'EOF'
## Como retomar

Ninguno — ultima seccion del archivo, sin encabezado despues.
EOF
check "lee hasta EOF sin fallar" "$(correr "$FF")" "🔁 Como retomar: Ninguno — ultima seccion del archivo, sin encabezado despues."

echo "G. cabecera segun el modo (2.108.0, sesion f4583cc3): «Siguiente sesion» solo con --cierre"
sin() { python3 "$BIN/print-como-retomar.py" "$1"; }
check "sin --cierre: cabecera de consulta" "$(sin "$FC" | head -1)" \
  "📋 Prompt de retomar (consulta) — esta sesión sigue abierta:"
check "sin --cierre: el contenido no cambia" "$(sin "$FC" | tail -n +2)" "$(correr "$FC" | tail -n +2)"
check "sin --cierre, una linea: prefijo de consulta" "$(sin "$FB")" \
  "📋 Prompt de retomar (consulta; esta sesión sigue abierta): Ninguno — sesion de verificacion puntual, no dejo trabajo pendiente."
FG="$TMP/g.md"
{ printf -- '---\ntype: session\ndate: 2026-12-09\nstatus: traspaso\n---\n# Traspaso\n\n'; cat "$FC"; } > "$FG"
check "traspaso sin --cierre: prompt de OTRO hilo" "$(sin "$FG" | head -1)" \
  "↪️ Prompt de OTRO hilo (traspaso) — esta sesión sigue abierta, no la cierres:"
check "traspaso CON --cierre: sigue siendo de OTRO hilo" "$(correr "$FG" | head -1)" \
  "↪️ Prompt de OTRO hilo (traspaso) — esta sesión sigue abierta, no la cierres:"
check "ninguna salida de traspaso dice Siguiente sesion" "0" "$( { sin "$FG"; correr "$FG"; } | grep -c 'Siguiente sesión')"
FH="$TMP/h.md"
{ printf -- '---\ntype: session\nstatus: traspaso\n---\n\n## Como retomar\nNinguno — traspaso cerrado.\n'; } > "$FH"
check "traspaso, una linea" "$(sin "$FH")" "↪️ Prompt de OTRO hilo (traspaso; esta sesión sigue abierta, no la cierres): Ninguno — traspaso cerrado."
# Las frases que el supervisor lookout toma como bloque de cierre (retomar.py, HEAD_RE): fuera del
# cierre no pueden salir, ni en bloque ni en una linea.
check "fuera del cierre ninguna salida dice Como retomar ni Siguiente sesion" "0" \
  "$( { sin "$FC"; sin "$FB"; sin "$FG"; sin "$FH"; correr "$FG"; correr "$FH"; } | grep -ciE 'como[[:space:]]+retomar|siguiente[[:space:]]+sesi')"
check "una linea: la palabra de estado sigue justo tras los dos puntos (contrato de lookout)" "Ninguno" \
  "$( { sin "$FB"; sin "$FH"; } | sed -E 's/^[^:]*: ([^ ]+).*/\1/' | sort -u)"
FI="$TMP/i.md"
{ printf -- '---\ntype: session\n---\nTexto que menciona\nstatus: traspaso\nfuera del frontmatter.\n\n'; cat "$FC"; } > "$FI"
check "status: traspaso fuera del frontmatter no cuenta" "$(correr "$FI" | head -1)" "🔁 Siguiente sesión — copia y pega:"
python3 "$BIN/print-como-retomar.py" --cierre >/dev/null 2>&1; check "--cierre sin ficha: uso (rc 2)" "$?" "2"

echo
[ $FAIL -eq 0 ] && echo "TODO VERDE" || echo "HAY FALLOS"
exit $FAIL
