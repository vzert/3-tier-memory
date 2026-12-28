#!/usr/bin/env bash
# Prueba de tools/run-tests.sh: una suite que muere a mitad sale FALLA aunque su rc sea 0.
#
# Caso real (p-46153b135b, 2026-10-01): test-checkpoint-close-guard.sh murio en la linea 1028 por un
# echo con ``` sin cerrar, sin imprimir pass=/fail=, y salio con rc=0: con `set -e` y un
# `trap 'rm -rf "$T"' EXIT`, bash 3.2 devuelve el rc del trap en vez del 2 del error de sintaxis.
# En bash 5 puede salir 2; el aserto pide FALLA en los dos casos. La suite "exit 0 a mitad" da rc=0
# en cualquier bash: es la que prueba la regla del resumen en todas las plataformas.
#
# sella-huellas: no (trabaja en un temporal propio)
set -u
RT="${RUN_TESTS:-$(cd "$(dirname "$0")" && pwd)/run-tests.sh}"
MC="${MUTATION_CHECK:-$(cd "$(dirname "$0")" && pwd)/mutation-check.sh}"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
# Candado propio para toda llamada a run-tests.sh de esta prueba. Dentro de una corrida completa el
# candado real lo tiene el runner que lanzo esta prueba: si un `--una` lo pidiera (la mutacion
# una-con-candado de mutation-check), esperaria sin fin. Colgo el CI del PR #35 cinco horas.
export RUN_TESTS_CANDADO="$T/candado-de-las-llamadas"
pass=0; fail=0
chk() { if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "  ok  $1"; else fail=$((fail+1)); echo "  FALLA $1: esperaba '$2', salio '$3'"; fi; }
# veredicto <suite>: la primera palabra de la linea que imprime run-tests.sh (ok / skip / FALLA)
veredicto() { bash "$RT" --una prueba bash "$1" 2>&1 | head -1 | awk '{print $1}'; }

# La forma real: set -e, trap EXIT y un echo con ``` sin cerrar a mitad.
cat > "$T/rota-sintaxis.sh" <<'EOF'
set -e
D=$(mktemp -d); trap 'rm -rf "$D"' EXIT
pass=1; fail=0
echo "  ok  uno"
echo "== el pendiente en una cita (> ```): lo reclama =="
echo "  ok  dos"
echo "pass=$pass fail=$fail"
EOF
cat > "$T/exit-a-mitad.sh" <<'EOF'
echo "  ok  uno"
exit 0
echo "pass=1 fail=0"
EOF
# Un resumen a mitad (el de una sub-prueba) no vale: cuenta el de la ULTIMA linea.
cat > "$T/resumen-a-mitad.sh" <<'EOF'
echo "pass=3 fail=0"
echo "  ok  cuatro"
exit 0
EOF

echo "== una suite que muere a mitad =="
chk "la del error de sintaxis con trap sale FALLA" "FALLA" "$(veredicto "$T/rota-sintaxis.sh")"
chk "la que sale con exit 0 a mitad sale FALLA" "FALLA" "$(veredicto "$T/exit-a-mitad.sh")"
chk "un resumen a mitad no la salva" "FALLA" "$(veredicto "$T/resumen-a-mitad.sh")"
chk "y lo dice: sin linea de resumen" "1" "$(bash "$RT" --una prueba bash "$T/exit-a-mitad.sh" 2>&1 | grep -c 'sin linea de resumen')"
chk "y el rc de run-tests.sh es 1" "1" "$(bash "$RT" --una prueba bash "$T/exit-a-mitad.sh" >/dev/null 2>&1; echo $?)"

# p-5253bc2114: el resumen YA impreso y despues un error de sintaxis, con stderr fuera de la salida.
# En bash 3.2 sale rc=0 con el resumen como ultima linea (si stderr llega, el mensaje del error es la
# ultima y sin_resumen ya lo ve); solo el `bash -n` previo de run-tests.sh lo caza.
cat > "$T/rota-tras-resumen.sh" <<'EOF'
set -e
D=$(mktemp -d); trap 'rm -rf "$D"' EXIT
exec 2>/dev/null
echo "pass=1 fail=0"
echo "== cola (> ```): sin cerrar =="
EOF
echo "== un error de sintaxis DESPUES del resumen =="
chk "error de sintaxis tras el resumen sale FALLA" "FALLA" "$(veredicto "$T/rota-tras-resumen.sh")"
chk "y lo dice: bash -n" "1" "$(bash "$RT" --una prueba bash "$T/rota-tras-resumen.sh" 2>&1 | grep -c 'bash -n: error de sintaxis')"
chk "con el error de bash en la salida" "1" "$(bash "$RT" --una prueba bash "$T/rota-tras-resumen.sh" 2>&1 | grep -q 'rota-tras-resumen.sh: line' && echo 1)"
chk "y el rc de run-tests.sh es 1" "1" "$(bash "$RT" --una prueba bash "$T/rota-tras-resumen.sh" >/dev/null 2>&1; echo $?)"

echo "== las suites que terminan siguen en ok (un formato por familia) =="
n=0
while IFS= read -r ult; do
  n=$((n+1))
  printf 'echo "  ok  algo"\nprintf "%%s\\n" %q\n' "$ult" > "$T/buena$n.sh"
  chk "ok con «${ult}»" "ok" "$(veredicto "$T/buena$n.sh")"
done <<'EOF'
pass=162 fail=0
RESULT pass=48 fail=0
RESULT: pass=23 fail=0
RESULT: PASS
PASS=45 FAIL=0 SKIP=0
PASS 106/106
PASS test-research-row-lookup
TODO VERDE
TODO VERDE (enlaces reales: si)
test-bench: TODO VERDE
RESULTADO: 45 ok, 0 fallas
== resumen: 13 ok, 0 fallas ==
  ---- 26 ok, 0 fallo(s)
OK: ningun fichero trackeado esta excluido por .gitignore
LAS EVALUABLES DISCRIMINAN (de 57)
docs 1240, clases de fallo 0
EOF

echo "== una linea que solo EMPIEZA como un resumen, o con fallos, no vale (adversario, ronda 1) =="
while IFS= read -r ult; do
  n=$((n+1))
  printf 'echo "  ok  algo"\nprintf "%%s\\n" %q\n' "$ult" > "$T/floja$n.sh"
  chk "FALLA con «${ult}» y rc=0" "FALLA" "$(veredicto "$T/floja$n.sh")"
done <<'EOF'
RESULT: 
OK: algo
TODO VERDE de la seccion 3
pass=10 fail=0 extra
pass=3 fail=1
docs 1240, clases de fallo 2
EOF
printf 'printf "pass=1 fail=0\\r\\n"\n' > "$T/crlf.sh"
chk "ok con el resumen en CRLF (Windows)" "ok" "$(veredicto "$T/crlf.sh")"
echo "== un salto solo cuenta sobre un resumen verde (adversario, ronda 3) =="
for ult in "RESULT pass=1 fail=1 skip=2" "not-a-summary skip=2" "SKIP=2" "RESULTADO: 5 ok, 1 fallas, 2 saltados" "texto con 3 saltados" \
           "RESULTADO: 5 ok, 0 fallas, 2 saltados, 1 fallas" "TODO VERDE, 2 saltados y murio" \
           "RESULT pass=1 fail=0 skip=2, 3 saltados"; do
  n=$((n+1)); printf 'printf "%%s\\n" %q\n' "$ult" > "$T/noparcial$n.sh"
  chk "FALLA, no salto: «${ult}»" "FALLA" "$(veredicto "$T/noparcial$n.sh")"
done
printf 'echo "SKIP: sin la herramienta"\n' > "$T/skip.sh"
chk "un SKIP sigue siendo skip" "skip" "$(veredicto "$T/skip.sh")"
printf 'echo "pass=1 fail=1"\nexit 1\n' > "$T/roja.sh"
for ult in "RESULT pass=1 fail=0 skip=3" "RESULT: pass=1 fail=0 skip=10" "PASS=5 FAIL=0 SKIP=2" \
           "RESULTADO: 5 ok, 0 fallas, 2 saltados" "TODO VERDE, 2 saltados (sin enlaces reales)" \
           "pass=1 fail=0 skip=2" "RESULT pass=140 fail=0 skip=4"; do
  n=$((n+1)); printf 'printf "%%s\\n" %q\n' "$ult" > "$T/salto$n.sh"
  chk "un skip=N>0 es salto parcial: «${ult}»" "skip" "$(veredicto "$T/salto$n.sh")"
done
chk "una suite roja sigue siendo FALLA" "FALLA" "$(veredicto "$T/roja.sh")"

# 2026-12-22: TEST_JOBS=N corre N suites a la vez. Mismo veredicto y mismo orden que en serie, y una
# suite que falla no se pierde. Una copia en un repo minimo con cuatro suites; las de tools/ no existen.
echo "== TEST_JOBS: varias suites a la vez =="
RP="$T/repo-par"; mkdir -p "$RP/tools" "$RP/plugins/3-tier-memory/bin" "$T/binp"; cp "$RT" "$RP/tools/run-tests.sh"
printf '#!/bin/sh\nexit 1\n' > "$T/binp/claude"; chmod +x "$T/binp/claude"
for s in a b c d; do printf 'sleep 0.5; echo "pass=1 fail=0"\n' > "$RP/plugins/3-tier-memory/bin/test-$s.sh"; done
printf 'echo "se rompio aqui"; echo "pass=1 fail=1"; exit 1\n' > "$RP/plugins/3-tier-memory/bin/test-b.sh"
printf 'echo "RESULT pass=1 fail=0 skip=3"\n' > "$RP/plugins/3-tier-memory/bin/test-c.sh"
par() { TEST_JOBS="$1" RUN_MUTATION=0 PATH="$T/binp:$PATH" bash "$RP/tools/run-tests.sh" 2>/dev/null | sed -E 's/ +[0-9]+s / /; /^lentas/d; /^bash /d'; }
par 1 > "$T/par1"; par 3 > "$T/par3"
chk "con TEST_JOBS=3 sale lo mismo que en serie" "" "$(diff "$T/par1" "$T/par3")"
chk "TEST_JOBS: la suite rota sale FALLA con su salida" "1" "$(grep -A1 'FALLA test-b' "$T/par3" | grep -c 'se rompio aqui')"
chk "TEST_JOBS: y el resumen la nombra" "1" "$(grep '^HAY FALLOS' "$T/par3" | grep -c 'test-b')"
chk "TEST_JOBS: y el rc es 1" "1" "$(TEST_JOBS=3 RUN_MUTATION=0 PATH="$T/binp:$PATH" bash "$RP/tools/run-tests.sh" >/dev/null 2>&1; echo $?)"

# p-524e2a5bf7: dos corridas completas a la vez dejaban al Mac sin memoria. Una COPIA de run-tests.sh
# en un repo minimo: su unica suite que corre (test-lenta) anota ini/fin en un registro; las demas
# no existen y fallan al instante. RUN_TESTS_CANDADO propio: el candado de la corrida que lanzo esta
# prueba no debe verse. Toda espera tiene tope: un candado roto no cuelga la prueba, sale FALLA.
echo "== candado: una corrida completa por maquina (p-524e2a5bf7) =="
R="$T/repo"; mkdir -p "$R/tools" "$R/plugins/3-tier-memory/bin" "$T/bin"
cp "$RT" "$R/tools/run-tests.sh"
printf '[ -n "${QUIEN:-}" ] && echo "$QUIEN" >> "%s"; echo ini >> "%s"; sleep 1; echo fin >> "%s"; echo "pass=1 fail=0"\n' \
  "$T/orden" "$T/registro" "$T/registro" \
  > "$R/plugins/3-tier-memory/bin/test-lenta.sh"
printf '#!/bin/sh\nexit 1\n' > "$T/bin/claude"; chmod +x "$T/bin/claude"   # sin el CLI real: no tarda
CAND="$T/candado"
# Espacio de pids de esta prueba (vacio sin /proc/self/ns). Un candado que dejo una corrida de hoy lo
# lleva (2.114.0); nsdehoy lo pone en los candados de prueba que imitan a una corrida de esta
# maquina. Sin el, desde dentro de un sandbox (donde corre el revisor externo) un candado no se
# juzga: se espera, y los casos de pid muerto o reusado no se podrian probar ahi.
MIO=$(readlink /proc/self/ns/pid 2>/dev/null)
nsdehoy() { [ -z "$MIO" ] || echo "$MIO" > "$CAND/ns"; }
# termina <pid> <segundos>: 0 si el proceso acaba a tiempo; si no, lo mata y devuelve 1.
termina() {
  local i=0
  while kill -0 "$1" 2>/dev/null; do
    [ "$i" -ge $(( $2 * 5 )) ] && { kill "$1" 2>/dev/null; wait "$1" 2>/dev/null; return 1; }
    sleep 0.2; i=$(( i + 1 ))
  done
  wait "$1" 2>/dev/null; TERMINA_RC=$?; return 0   # rc del proceso, si es hijo de esta prueba
}
# completa <salida> [script]: una corrida completa de la copia (o de [script] de la copia, p. ej.
# mutation-check.sh), en segundo plano; deja su pid en LANZADO. MUTA=1 corre mutation-check dentro,
# TOPE pone RUN_TESTS_CANDADO_TOPE y DUENO el RUN_TESTS_CANDADO_DUENO heredado (vacio = ninguno).
# QUIEN lo anota la suite en $T/orden; PACIENCIA y AVISO son los de la cola y el aviso periodico.
# Desacoplada de esta prueba (doble fork, la adopta init). Medido: con las corridas como hijas de esta
# prueba, quitar la relectura del pid no tumbaba el caso de la carrera (0 de 3); desacopladas, 3 de 3.
# La causa no esta medida (no son zombis: bash recoge a sus hijas). `exec` conserva el pid anotado.
completa() {
  rm -f "$1.pid"
  ( RUN_TESTS_CANDADO="$CAND" RUN_TESTS_CANDADO_ESPERA=0.2 RUN_TESTS_CANDADO_PAUSA="${PAUSA:-}" RUN_MUTATION="${MUTA:-0}" \
      RUN_TESTS_CANDADO_TOPE="${TOPE:-}" RUN_TESTS_CANDADO_DUENO="${DUENO:-}" \
      QUIEN="${QUIEN:-}" RUN_TESTS_COLA_PACIENCIA="${PACIENCIA:-}" RUN_TESTS_CANDADO_AVISO="${AVISO:-}" \
      PATH="$T/bin:$PATH" bash -c 'echo $$ > "$0.pid"; exec bash "$1" >"$0.out" 2>"$0.err"' "$1" "$R/tools/${2:-run-tests.sh}" & )
  local i=0; while [ ! -s "$1.pid" ] && [ "$i" -lt 50 ]; do sleep 0.1; i=$(( i + 1 )); done
  LANZADO=$(cat "$1.pid" 2>/dev/null)
}
# Ocho a la vez, no dos (adversario, ronda 3): con un tercero en cola, el que espera veia morir al
# dueno justo al soltarlo y borraba el candado que otro acababa de tomar. Con dos no se ve.
: > "$T/registro"; pids=""
# PAUSA=0.5 ensancha la ventana entre leer el pid y decidir: sin el sub-candado, el choque sale.
PAUSA=0.5; for i in 1 2 3 4 5 6 7 8; do completa "$T/r$i"; pids="$pids $LANZADO"; done; PAUSA=
rcs=""; for p in $pids; do termina "$p" 120; rcs="$rcs$?"; done
chk "las ocho corridas terminan" "00000000" "$rcs"
chk "una tras otra: ninguna suite empieza antes de que acabe la anterior" \
  "ini fin ini fin ini fin ini fin ini fin ini fin ini fin ini fin" "$(tr '\n' ' ' < "$T/registro" | sed 's/ $//')"
chk "las siete que esperaron lo dicen en stderr" "7" "$(cat "$T"/r?.err | grep -c 'espero a que termine')"
chk "ninguna quito el candado de otra por muerto" "0" "$(cat "$T"/r?.err | grep -c 'ya no existe')"
chk "y suelta el candado al terminar" "no" "$([ -e "$CAND" ] && echo si || echo no)"

# Un candado de una corrida muerta (kill -9) no bloquea para siempre.
bash -c 'exit 0' & muerto=$!; wait "$muerto"
mkdir "$CAND"; echo "$muerto" > "$CAND/pid"; nsdehoy; : > "$T/registro"
completa "$T/c"; c=$LANZADO
chk "con el candado de un pid muerto, la corrida no se queda esperando" "0" "$(termina "$c" 30; echo $?)"
chk "y corre su suite" "ini fin" "$(tr '\n' ' ' < "$T/registro" | sed 's/ $//')"
chk "y avisa que lo quito" "1" "$(grep -c 'ya no existe' "$T/c.err")"

# Adversario, ronda 1: un candado abandonado que no se puede borrar (de otro usuario en un /tmp
# compartido) hacia un bucle sin pausa y sin fin. Ahora sale con error. Se simula con chmod 555,
# solo donde chmod de verdad impide borrar (no en Windows, ni como root).
mkdir "$T/sonda"; : > "$T/sonda/f"; chmod 555 "$T/sonda"
if rm -f "$T/sonda/f" 2>/dev/null; then
  echo "  (sin probar aqui: chmod 555 no impide borrar; no cuenta) candado que no se puede quitar"
else
  bash -c 'exit 0' & muerto=$!; wait "$muerto"
  mkdir "$CAND"; echo "$muerto" > "$CAND/pid"; nsdehoy; chmod 555 "$CAND"
  completa "$T/d"; d=$LANZADO
  chk "un candado abandonado que no se puede quitar no deja un bucle sin fin" "0" "$(termina "$d" 15; echo $?)"
  chk "y sale con error que lo dice" "1" "$(grep -c 'no puedo quitar el candado' "$T/d.err")"
  chk "un solo aviso, no uno por vuelta" "1" "$(grep -c 'quito el candado' "$T/d.err")"
  chmod 755 "$CAND"; rm -rf "$CAND"
fi
chmod 755 "$T/sonda"
# Un pid vivo de otro usuario (kill -0 falla por permiso) no es un candado muerto: no se lo roba.
if [ "$( (export LC_ALL=C; kill -0 1) 2>&1 | grep -c ermitted)" = 1 ]; then
  mkdir "$CAND"; echo 1 > "$CAND/pid"
  completa "$T/e"; e=$LANZADO
  chk "el candado de un pid vivo de otro usuario se respeta: sigue esperando" "1" "$(termina "$e" 4; echo $?)"
  chk "y avisa que espera" "1" "$(grep -c 'espero a que termine' "$T/e.err")"
  rm -rf "$CAND"
else
  echo "  (sin probar aqui: kill -0 1 no falla por permiso; no cuenta) pid vivo de otro usuario"
fi

# Un candado que no se puede crear (padre inexistente, /tmp de solo lectura) colgaba la corrida sin
# decir nada (adversario, ronda 4). Correr sin el dejaba dos suites a la vez (ronda 5): sale con rc 2.
: > "$T/registro"; CAND_BUENO="$CAND"; CAND="$T/no-existe/candado"
completa "$T/f"; f=$LANZADO; CAND="$CAND_BUENO"
chk "un candado que no se puede crear no cuelga la corrida" "0" "$(termina "$f" 30; echo $?)"
chk "y no corre la suite sin candado" "" "$(tr '\n' ' ' < "$T/registro" | sed 's/ $//')"
chk "y dice como apuntarlo con RUN_TESTS_CANDADO" "1" "$(grep -c 'RUN_TESTS_CANDADO=<carpeta>' "$T/f.err")"
RUN_TESTS_CANDADO="$T/no-existe/candado" RUN_TESTS_CANDADO_ESPERA=0.1 bash "$R/tools/run-tests.sh" >/dev/null 2>&1 & h=$!
TERMINA_RC=; termina "$h" 30; chk "y sale con rc 2" "0 2" "$? $TERMINA_RC"

# Un pid 0 en el candado: kill -0 0 sale 0 y la corrida esperaba sin fin (adversario, ronda 5).
mkdir "$CAND"; echo 0 > "$CAND/pid"; nsdehoy; : > "$T/registro"
completa "$T/g"; g=$LANZADO
chk "un candado con pid 0 cuenta como abandonado: no espera sin fin" "0" "$(termina "$g" 30; echo $?)"
chk "y corre su suite" "ini fin" "$(tr '\n' ' ' < "$T/registro" | sed 's/ $//')"
rm -rf "$CAND"

# p-7c1fa85c1e: el pid de una corrida muerta lo reusa otro proceso vivo. El candado guarda la hora de
# arranque de su dueno (`arranque`); si el pid vive con otra hora, no es el dueno: se quita. Sin hora
# guardada (candado de antes de 2.63.6) se espera como siempre. Solo donde run-tests sabe leer la
# hora (`--hora-candado`, la misma funcion con que la escribe).
sleep 60 & reusado=$!
hora=$(bash "$R/tools/run-tests.sh" --hora-candado "$reusado")
if [ -n "$hora" ]; then
  mkdir "$CAND"; echo "$reusado" > "$CAND/pid"; echo "Thu Jan  1 00:00:00 1970" > "$CAND/arranque"; nsdehoy
  : > "$T/registro"; TOPE=10; completa "$T/h"; h=$LANZADO; TOPE=
  chk "un pid reusado por otro proceso vivo (otra hora de arranque) no hace esperar sin fin" "0" "$(termina "$h" 30; echo $?)"
  chk "con el pid reusado, quita el candado y corre su suite" "ini fin" "$(tr '\n' ' ' < "$T/registro" | sed 's/ $//')"
  chk "con el pid reusado, no se agota esperando y avisa que lo quita" "0 1" \
    "$(grep -c 'RUN_TESTS_CANDADO_TOPE' "$T/h.err") $(grep -c 'otro proceso reuso su pid' "$T/h.err")"
  rm -rf "$CAND"
  mkdir "$CAND"; echo "$reusado" > "$CAND/pid"; echo "$hora" > "$CAND/arranque"; nsdehoy; : > "$T/registro"
  completa "$T/i"; i=$LANZADO
  chk "un pid vivo con su misma hora de arranque es el dueno: espera" "1" "$(termina "$i" 4; echo $?)"
  chk "y no corre su suite con el dueno vivo" "" "$(tr '\n' ' ' < "$T/registro" | sed 's/ $//')"
  rm -rf "$CAND"
  # La corrida que toma el candado guarda su propia hora: sin eso, lo de arriba no se activa nunca.
  : > "$T/registro"; completa "$T/j"; j=$LANZADO
  n=0; while [ ! -s "$T/registro" ] && [ "$n" -lt 100 ]; do sleep 0.1; n=$(( n + 1 )); done
  chk "la corrida que toma el candado guarda su hora de arranque" "$(bash "$R/tools/run-tests.sh" --hora-candado "$j")" \
    "$(cat "$CAND/arranque" 2>/dev/null)"
  termina "$j" 30 >/dev/null
  # Quien escribe y quien lee pueden tener otro TZ: con `lstart` en hora local, un lector con otro TZ
  # veia otra hora y robaba el candado de un dueno vivo (adversario, ronda 1).
  mkdir "$CAND"; echo "$reusado" > "$CAND/pid"; : > "$T/registro"
  TZ=Pacific/Kiritimati bash "$R/tools/run-tests.sh" --hora-candado "$reusado" > "$CAND/arranque"
  completa "$T/z"; z=$LANZADO
  chk "un lector con otro TZ que el dueno no le roba el candado: espera" "1" "$(termina "$z" 4; echo $?)"
  [ "$(uname -s)" = Linux ] && [ -r "/proc/$reusado/stat" ] && echo "  SKIP aqui la hora sale de /proc, que no depende del TZ: un lector con otro TZ que el dueno no le roba el candado"
  rm -rf "$CAND"
else
  echo "  (sin probar aqui: run-tests no sabe leer la hora de arranque; no cuenta) pid reusado"
fi
# Git Bash no lee la hora: su /proc se mueve si cambia el reloj, y robaria un candado vivo
# (adversario, ronda 2). Este aserto solo corre ahi; si alguien quita la guarda de Linux, cae.
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*)
  chk "en Git Bash la hora de arranque sale vacia: se espera como antes" "" "$hora" ;;
esac
mkdir "$CAND"; echo "$reusado" > "$CAND/pid"; : > "$T/registro"
completa "$T/k"; k=$LANZADO
chk "un candado sin hora de arranque (de antes de 2.63.6) con su pid vivo: espera" "1" "$(termina "$k" 4; echo $?)"
rm -rf "$CAND"
kill "$reusado" 2>/dev/null; wait "$reusado" 2>/dev/null

# Ruta fija, no del TMPDIR: procesos de la misma maquina con otro TMPDIR no compartian el candado.
chk "el candado no depende de TMPDIR" "/tmp/3tm-run-tests.candado" \
  "$(env -u RUN_TESTS_CANDADO TMPDIR="$T/otro" bash "$R/tools/run-tests.sh" --ruta-candado)"

# --una lo llaman las suites DENTRO de una corrida completa: con el candado tomado no espera.
mkdir "$CAND"; echo "$$" > "$CAND/pid"
RUN_TESTS_CANDADO="$CAND" bash "$R/tools/run-tests.sh" --una prueba bash "$T/skip.sh" >/dev/null 2>&1 & u=$!
chk "--una no toma el candado: no espera a la corrida que lo tiene" "0" "$(termina "$u" 10; echo $?)"
rm -rf "$CAND"

# Cola de turnos (2026-10-28): al soltar, ganaba quien despertara primero. Medido: una corrida espero
# 4 h 42 min y perdio ante otra que llego 59 min despues. El dueno de estas pruebas es un sleep con
# su hora de arranque: vive todo lo que haga falta y no corre nada.
echo "== candado: cola de turnos por orden de llegada =="
# duenofalso <pid>: deja el candado con ese pid y su hora, como lo deja una corrida que lo tomo.
duenofalso() { mkdir -p "$CAND"; bash "$R/tools/run-tests.sh" --hora-candado "$1" > "$CAND/arranque"; nsdehoy; echo "$1" > "$CAND/pid"; }
# turnos: cuantos turnos hay en la cola. espera_turnos <n>: hasta que haya n (tope 10 s).
turnos() { ls "$CAND.cola" 2>/dev/null | wc -l | tr -d ' '; }
espera_turnos() { local i=0; while [ "$(turnos)" -lt "$1" ] && [ "$i" -lt 100 ]; do sleep 0.1; i=$(( i + 1 )); done; }
# turno <pid> <segundos>: la ruta del turno que sacaria ese pid a esa hora (epoch).
turno() { printf '%s/%010d-%010d' "$CAND.cola" "$2" "$1"; }
# turnofalso <pid> <segundos>: ese turno, como lo deja una corrida de hoy de esta maquina: con su hora
# de arranque y su espacio de pids (sin el, dentro de un sandbox un turno no se juzga: se respeta).
turnofalso() {
  local t; t=$(turno "$1" "$2"); mkdir -p "$t"
  bash "$R/tools/run-tests.sh" --hora-candado "$1" > "$t/arranque"
  [ -z "$MIO" ] || echo "$MIO" > "$t/ns"
}
hay() { [ -d "$1" ] && echo si || echo no; }
# espera_texto <fichero> <texto>: hasta que salga (tope 10 s).
espera_texto() { local i=0; while ! grep -q "$2" "$1" 2>/dev/null && [ "$i" -lt 100 ]; do sleep 0.1; i=$(( i + 1 )); done; }
# p-d4a09292da (2026-12-09): el sandbox de codex (bwrap --unshare-pid) comparte /tmp con el
# anfitrion. Dentro, el pid de una corrida viva del anfitrion no existe: `kill -0` lo dio por muerto,
# le quito el candado y dejo escrito su propio pid, 2, que en el anfitrion es kthreadd (vivo, otra
# hora: "reusado"). Dos suites a la vez. Hace falta crear otro espacio de pids sin root: `unshare
# -Urpf` o un bwrap (el del PATH o el que trae codex). Sin ninguno, no se prueba y no cuenta.
echo "== candado: dueno y lector en espacios de pids distintos (p-d4a09292da) =="
# La corrida que toma el candado guarda su espacio de pids: sin eso, lo de abajo no se activa nunca.
if [ -n "$MIO" ]; then
  : > "$T/registro"; completa "$T/ns0"; ns0=$LANZADO
  n=0; while [ ! -s "$T/registro" ] && [ "$n" -lt 100 ]; do sleep 0.1; n=$(( n + 1 )); done
  chk "la corrida que toma el candado guarda su espacio de pids" "$MIO" "$(cat "$CAND/ns" 2>/dev/null)"
  chk "y su latido" "si" "$([ -f "$CAND/latido" ] && echo si || echo no)"
  termina "$ns0" 30 >/dev/null
  rm -rf "$CAND" "$CAND.cola"
else
  echo "  SKIP aqui no hay /proc/self/ns: la corrida que toma el candado guarda su espacio de pids"
fi
# p-63114252e4: el turno de quien espera tambien lo guarda. Y si alguien le borra el turno (una corrida
# de antes de este cambio, desde un sandbox), al volver lo guarda otra vez.
if [ -n "$MIO" ]; then
  sleep 120 & duenot=$!; duenofalso "$duenot"
  completa "$T/t0"; t0=$LANZADO; espera_turnos 1; espera_texto "$T/t0.err" 'espero a que termine'
  chk "la corrida que espera guarda su espacio de pids en su turno" "$MIO" "$(cat "$CAND.cola"/*/ns 2>/dev/null)"
  rm -rf "$CAND.cola"/*; i=0
  while [ ! -s "$(echo "$CAND.cola"/*/arranque)" ] && [ "$i" -lt 50 ]; do sleep 0.1; i=$(( i + 1 )); done
  chk "un turno borrado vuelve con su espacio de pids y su hora" "$MIO $(bash "$R/tools/run-tests.sh" --hora-candado "$t0")" \
    "$(cat "$CAND.cola"/*/ns 2>/dev/null) $(cat "$CAND.cola"/*/arranque 2>/dev/null)"
  kill "$t0" 2>/dev/null; termina "$t0" 10 >/dev/null
  kill "$duenot" 2>/dev/null; wait "$duenot" 2>/dev/null; rm -rf "$CAND" "$CAND.cola"
else
  echo "  SKIP aqui no hay /proc/self/ns: la corrida que espera guarda su espacio de pids en su turno"
  echo "  SKIP aqui no hay /proc/self/ns: un turno borrado vuelve con su espacio de pids y su hora"
fi
# ENPID_NP: igual, pero sin montar un /proc propio (dentro se ve el del anfitrion; codex lo permite).
ENPID=""; ENPID_NP=""
if [ "$(uname -s)" = Linux ]; then
  if unshare -Urpf --kill-child --mount-proc true 2>/dev/null; then
    ENPID="unshare -Urpf --kill-child --mount-proc"; ENPID_NP="unshare -Urpf --kill-child"
  else
    for b in "$(command -v bwrap 2>/dev/null)" \
      "$(ls "$HOME"/.nvm/versions/node/*/lib/node_modules/@openai/codex/node_modules/@openai/codex-linux-*/vendor/*/codex-resources/bwrap 2>/dev/null | head -1)"; do
      [ -n "$b" ] && [ -x "$b" ] && "$b" --unshare-pid --die-with-parent --dev-bind / / --proc /proc true 2>/dev/null \
        && { ENPID="$b --unshare-pid --die-with-parent --dev-bind / / --proc /proc"
             ENPID_NP="$b --unshare-pid --die-with-parent --dev-bind / /"; break; }
    done
  fi
fi
# SKIP con el texto de cada aserto: mutation-check los da por no evaluables aqui, no por vacuos.
if [ -z "$ENPID" ]; then
  echo "  SKIP aqui no puedo crear otro espacio de pids: desde otro espacio de pids no se roba el candado de un dueno vivo"
  echo "  SKIP aqui no puedo crear otro espacio de pids: desde un sandbox no se roba el candado sin ns de un dueno vivo"
  echo "  SKIP aqui no puedo crear otro espacio de pids: desde un sandbox, un latido viejo de otro espacio no quita el candado"
  echo "  SKIP aqui no puedo crear otro espacio de pids: un dueno muerto con kill -9: su latido quita el candado"
  echo "  SKIP aqui no puedo crear otro espacio de pids: una corrida de otro espacio con el mismo pid, al morir esperando, no borra el candado ajeno"
  echo "  SKIP aqui no puedo crear otro espacio de pids: desde un sandbox, el turno vivo de una corrida del anfitrion sigue en la cola"
  echo "  SKIP aqui no puedo crear otro espacio de pids: desde un sandbox, un turno sin ns sigue en la cola"
  echo "  SKIP aqui no puedo crear otro espacio de pids: un turno que el sandbox no ve no lo frena para siempre"
fi
# Los casos 2-4 miran desde el anfitrion: solo valen en el espacio raiz (no dentro del sandbox de un
# revisor, donde la implementacion no ve los otros espacios y espera, que es lo que debe hacer).
if [ -n "$ENPID" ] && [ "$MIO" != "pid:[4026531836]" ]; then
  echo "  SKIP aqui no es el espacio de pids raiz: un dueno vivo dentro de otro espacio de pids se respeta desde el anfitrion"
  echo "  SKIP aqui no es el espacio de pids raiz: el candado de un dueno muerto de otro espacio de pids no bloquea"
  echo "  SKIP aqui no es el espacio de pids raiz: el candado sin ns de un dueno vivo dentro de un sandbox se respeta"
  echo "  SKIP aqui no es el espacio de pids raiz: un dueno vivo en un sandbox con el /proc del anfitrion se respeta"
  echo "  SKIP aqui no es el espacio de pids raiz: el turno vivo de una corrida de un sandbox sigue en la cola del anfitrion"
  echo "  SKIP aqui no es el espacio de pids raiz: el turno de una corrida muerta de un sandbox no frena al anfitrion"
fi
if [ -n "$ENPID" ]; then
  # El pid que tiene dentro una corrida lanzada detras de un bash intermedio (3 con bwrap, 2 con
  # unshare -f). Nunca el 1: el init de un espacio no recibe SIGTERM de fuera sin manejador, y matar a
  # quien espera (caso 1d) no probaria nada.
  PIDDENTRO=$($ENPID bash -c 'bash -c "echo \$\$"; exit 0' 2>/dev/null)
  # enpid <salida> <comando...>: el comando en un espacio de pids nuevo, en segundo plano, con la
  # salida en <salida>.out/.err; su pid (el del lanzador, visto desde aqui) queda en LANZADO.
  # Con setsid: su propio grupo de procesos. Matar solo al lanzador no siempre mata lo de dentro
  # (medido con un bwrap dentro de otro: la corrida seguia y corria su suite despues).
  enpid() {
    local o="$1"; shift
    # ENPID_ENV: variables de mas para esa corrida (VAR=valor, sin espacios).
    RUN_TESTS_CANDADO="$CAND" RUN_TESTS_CANDADO_ESPERA=0.2 RUN_MUTATION=0 PATH="$T/bin:$PATH" \
      env ${ENPID_ENV:-} setsid $ENPID "$@" >"$o.out" 2>"$o.err" &
    LANZADO=$!
  }
  # termina_g <pid> <segundos>: como termina, pero si no acaba mata a todo su grupo.
  termina_g() {
    local i=0
    while kill -0 "$1" 2>/dev/null; do
      [ "$i" -ge $(( $2 * 5 )) ] && { kill -- "-$1" 2>/dev/null; wait "$1" 2>/dev/null; return 1; }
      sleep 0.2; i=$(( i + 1 ))
    done
    wait "$1" 2>/dev/null; return 0
  }
  # 1. El caso real: el dueno vive fuera del sandbox; una corrida dentro no le roba.
  sleep 120 & duenons=$!; duenofalso "$duenons"; echo "$MIO" > "$CAND/ns"
  : > "$T/registro"
  enpid "$T/n1" bash "$R/tools/run-tests.sh"; n1=$LANZADO
  chk "desde otro espacio de pids no se roba el candado de un dueno vivo: espera" "1" "$(termina_g "$n1" 5; echo $?)"
  chk "y no corre su suite con el dueno vivo" "" "$(tr '\n' ' ' < "$T/registro" | sed 's/ $//')"
  chk "y no dice que lo quito" "0" "$(grep -c 'quito el candado' "$T/n1.err")"
  chk "el candado sigue siendo del dueno" "$duenons" "$(cat "$CAND/pid" 2>/dev/null)"
  # 1b. Igual, con un candado de antes de 2.114.0 (sin ns): la suite #123, robada desde codex el
  # 2026-12-11 por la primera version de este arreglo.
  # Sin la cola del caso 1: su lector murio con todo su sandbox y su turno queda. Este lo respetaria mas
  # de los 5 s, y el aserto pasaria tambien con un run-tests que roba (medido: 2 de 3 veces).
  rm -rf "$CAND/ns" "$CAND.cola"; : > "$T/registro"
  enpid "$T/n1b" bash "$R/tools/run-tests.sh"; n1b=$LANZADO
  chk "desde un sandbox no se roba el candado sin ns de un dueno vivo: espera" "1" "$(termina_g "$n1b" 5; echo $?)"
  chk "y no corre su suite con ese candado sin ns" "" "$(tr '\n' ' ' < "$T/registro" | sed 's/ $//')"
  kill "$duenons" 2>/dev/null; wait "$duenons" 2>/dev/null; rm -rf "$CAND" "$CAND.cola"
  # 1c. Desde un sandbox no se ve a un dueno de otro espacio. Ni con su latido parado se quita: un
  # dueno congelado (Ctrl-Z) y uno muerto se ven igual (decision del usuario, d214). Dice como
  # quitarlo a mano. 20 s: la version anterior lo quitaba a los ~11 s (dos miradas de 5 s).
  mkdir "$CAND"; echo "pid:[1]" > "$CAND/ns"; echo "tics 1" > "$CAND/arranque"; echo 2 > "$CAND/pid"
  touch -d "@$(( $(date +%s) - 600 ))" "$CAND/latido"; : > "$T/registro"
  enpid "$T/n1c" bash "$R/tools/run-tests.sh"; n1c=$LANZADO
  chk "desde un sandbox, un latido viejo de otro espacio no quita el candado: espera" "1" "$(termina_g "$n1c" 20; echo $?)"
  chk "y no corre su suite con el latido viejo" "" "$(tr '\n' ' ' < "$T/registro" | sed 's/ $//')"
  chk "y dice como quitarlo a mano" "1" "$(grep -c 'quitalo a mano: rm -rf' "$T/n1c.err")"
  rm -rf "$CAND" "$CAND.cola"
  mkdir "$CAND"; echo "pid:[1]" > "$CAND/ns"; echo "tics 1" > "$CAND/arranque"; echo "$PIDDENTRO" > "$CAND/pid"
  touch "$CAND/latido"; : > "$T/registro"
  enpid "$T/n1d" bash -c 'bash "$0"; exit $?' "$R/tools/run-tests.sh"; n1d=$LANZADO
  # Lo matan mientras espera, a el solo (SIGTERM al bash de dentro: matar al grupo mata tambien al
  # init del espacio y el kernel manda SIGKILL, sin trap). Su pid alli ($PIDDENTRO) es el del candado: al
  # salir no lo borra, porque el candado es de otro espacio (revisor externo, ciclo 2).
  sleep 3
  chk "desde un sandbox, un latido fresco de otro espacio se respeta: espera" "si" "$(kill -0 "$n1d" 2>/dev/null && echo si || echo no)"
  # El bash de dentro: del grupo de ese lanzador (setsid le dio grupo propio), el «bash» cuyo pid en su
  # espacio es $PIDDENTRO, el del candado. Solo «bash» del grupo no basta: tambien lo son las subshells
  # `$(...)` de la corrida, y matar una no corre el trap (dentro de un sandbox la mutacion salia vacua; revisor externo).
  dentro=""
  for p in $(grep -sH '' /proc/[0-9]*/stat | awk -v g="$n1d" '$2 == "(bash)" && $5 == g {sub(/.*:/, "", $1); print $1}'); do
    [ "$(awk '/^NSpid:/ {print $NF}' "/proc/$p/status" 2>/dev/null)" = "$PIDDENTRO" ] && { dentro=$p; break; }
  done
  [ -n "$dentro" ] && kill -TERM "$dentro" 2>/dev/null
  i=0; while [ -n "$dentro" ] && kill -0 "$dentro" 2>/dev/null && [ "$i" -lt 50 ]; do sleep 0.1; i=$(( i + 1 )); done
  chk "una corrida de otro espacio con el mismo pid, al morir esperando, no borra el candado ajeno" "si" \
    "$([ -n "$dentro" ] && [ -f "$CAND/pid" ] && [ "$(cat "$CAND/ns" 2>/dev/null)" = "pid:[1]" ] && echo si || echo no)"
  termina_g "$n1d" 5 >/dev/null
  rm -rf "$CAND" "$CAND.cola"
  # 1e. El dueno muere con kill -9 (su trap no corre) y su latido sigue vivo: el latido lo ve morir y
  # quita el candado, asi un lector dentro de un sandbox no espera a que envejezca (revisor externo,
  # ronda 3 de 2.114.0). Sin esa limpieza, el lector esperaria siempre y aqui se agota a los 15.
  ( RUN_TESTS_CANDADO="$CAND" exec bash "$R/tools/run-tests.sh" --con-candado \
      bash -c 'echo $$ > "$0"; exec sleep 120' "$T/n1e.hijo" >/dev/null 2>&1 ) & n1edueno=$!
  i=0; while { [ ! -s "$CAND/pid" ] || [ ! -f "$CAND/latido" ] || [ ! -s "$T/n1e.hijo" ]; } && [ "$i" -lt 100 ]; do sleep 0.1; i=$(( i + 1 )); done
  kill -9 "$n1edueno" 2>/dev/null; wait "$n1edueno" 2>/dev/null
  kill "$(cat "$T/n1e.hijo" 2>/dev/null)" 2>/dev/null
  : > "$T/registro"
  enpid "$T/n1e" bash "$R/tools/run-tests.sh"; n1e=$LANZADO
  chk "un dueno muerto con kill -9: su latido quita el candado y el sandbox corre sin esperar a que envejezca" "0" "$(termina_g "$n1e" 15; echo $?)"
  chk "y corre su suite tras la muerte del dueno" "ini fin" "$(tr '\n' ' ' < "$T/registro" | sed 's/ $//')"
  rm -rf "$CAND" "$CAND.cola"
  # 1f. La cola (p-63114252e4): una corrida del anfitrion espera su turno y otra, en un sandbox, llega
  # detras. Dentro, el pid de la primera no existe: `kill -0` la daba por muerta y le borraba el turno.
  # El que espera es un sleep con su hora: no vuelve a crear su turno, asi el borrado se ve.
  sleep 120 & duenof=$!; duenofalso "$duenof"
  sleep 120 & cola1=$!; turnofalso "$cola1" 1; tf=$(turno "$cola1" 1)
  enpid "$T/n1f" bash "$R/tools/run-tests.sh"; n1f=$LANZADO
  espera_texto "$T/n1f.err" 'espero a que termine'; sleep 1
  chk "desde un sandbox, el turno vivo de una corrida del anfitrion sigue en la cola" "si" "$(hay "$tf")"
  chk "y el del sandbox va detras" "2" "$(turnos)"
  # Igual con un turno de antes de este cambio, sin ns.
  mkdir -p "$tf"; bash "$R/tools/run-tests.sh" --hora-candado "$cola1" > "$tf/arranque"; rm -f "$tf/ns"; sleep 2
  chk "desde un sandbox, un turno sin ns sigue en la cola" "si" "$(hay "$tf")"
  termina_g "$n1f" 0 >/dev/null; rm -rf "$CAND" "$CAND.cola"
  # 1g. Con el candado libre, un turno que no ve (vivo o muerto, no lo sabe) lo salta tras PACIENCIA
  # vueltas, como a uno parado: no lo borra y no se queda sin fin detras.
  turnofalso "$cola1" 1; : > "$T/registro"
  ENPID_ENV="RUN_TESTS_COLA_PACIENCIA=5" enpid "$T/n1g" bash "$R/tools/run-tests.sh"; n1g=$LANZADO
  chk "un turno que el sandbox no ve no lo frena para siempre" "0 ini fin" \
    "$(termina_g "$n1g" 20; echo $?) $(tr '\n' ' ' < "$T/registro" | sed 's/ $//')"
  chk "y lo salta sin borrarlo" "1 si" "$(grep -c 'no toma el candado libre' "$T/n1g.err") $(hay "$tf")"
  kill "$duenof" "$cola1" 2>/dev/null; wait "$duenof" "$cola1" 2>/dev/null; rm -rf "$CAND" "$CAND.cola"
  if [ "$MIO" = "pid:[4026531836]" ]; then
    # 1h. Al reves: quien espera vive en un sandbox; su pid de dentro, en el anfitrion, es de otro
    # proceso (con otra hora: «reusado») o de nadie. El anfitrion lo busca por su espacio y no le borra el
    # turno. Dos sandboxes: con /proc propio, y con el del anfitrion, donde su hora guardada es la del
    # proceso que aqui tiene ese numero (no se compara, y muerto el sandbox tampoco lo salva).
    # turnodentro.sh <run-tests> <cola> <segundos>: saca su turno y espera, sin volver a crearlo.
    cat > "$T/turnodentro.sh" <<'DENTRO'
t=$(printf '%s/%010d-%010d' "$2" "$3" "$$"); mkdir "$t"
readlink /proc/self/ns/pid > "$t/ns"; bash "$1" --hora-candado $$ > "$t/arranque"; exec sleep 120
DENTRO
    sleep 120 & duenoh=$!; duenofalso "$duenoh"; mkdir -p "$CAND.cola"
    enpid "$T/n1hp" bash -c 'bash "$@"; exit $?' _ "$T/turnodentro.sh" "$R/tools/run-tests.sh" "$CAND.cola" 1; n1hp=$LANZADO
    ENPID_G="$ENPID"; ENPID="$ENPID_NP"
    enpid "$T/n1hs" bash -c 'bash "$@"; exit $?' _ "$T/turnodentro.sh" "$R/tools/run-tests.sh" "$CAND.cola" 2; n1hs=$LANZADO
    ENPID="$ENPID_G"
    i=0; while [ "$(cat "$CAND.cola"/*/arranque 2>/dev/null | wc -l | tr -d ' ')" -lt 2 ] && [ "$i" -lt 50 ]; do sleep 0.1; i=$(( i + 1 )); done
    # hayde <segundos>: si sigue en la cola el turno de esa llegada.
    hayde() { ls "$CAND.cola" 2>/dev/null | grep -q "^$(printf '%010d' "$1")-" && echo si || echo no; }
    completa "$T/n1h"; n1h=$LANZADO; espera_texto "$T/n1h.err" 'espero a que termine'; sleep 1
    chk "el turno vivo de una corrida de un sandbox sigue en la cola del anfitrion" "si" "$(hayde 1)"
    chk "y el de un sandbox con el /proc del anfitrion" "si" "$(hayde 2)"
    # Mueren con todo su sandbox: el anfitrion si lo sabe, y saca sus turnos.
    kill -- "-$n1hp" "-$n1hs" 2>/dev/null; wait "$n1hp" "$n1hs" 2>/dev/null; sleep 1.5
    chk "el turno de una corrida muerta de un sandbox no frena al anfitrion: lo borra" "no no 1" "$(hayde 1) $(hayde 2) $(turnos)"
    kill "$n1h" 2>/dev/null; termina "$n1h" 10 >/dev/null
    kill "$duenoh" 2>/dev/null; wait "$duenoh" 2>/dev/null; rm -rf "$CAND" "$CAND.cola"
    # 2. Al reves: el dueno vive dentro de un sandbox (su pid alli es pequeno); el anfitrion no lo
    # confunde con el proceso que aqui tiene ese numero.
    mkdir "$CAND"
    enpid "$T/n2d" bash -c 'bash "$1" --hora-candado $$ > "$2/arranque"; readlink /proc/self/ns/pid > "$2/ns"; echo $$ > "$2/pid"; exec sleep 120' \
      _ "$R/tools/run-tests.sh" "$CAND"; n2d=$LANZADO
    i=0; while [ ! -s "$CAND/pid" ] && [ "$i" -lt 50 ]; do sleep 0.1; i=$(( i + 1 )); done
    : > "$T/registro"; completa "$T/n2"; n2=$LANZADO
    chk "un dueno vivo dentro de otro espacio de pids se respeta desde el anfitrion: espera" "1" "$(termina "$n2" 5; echo $?)"
    chk "y no corre su suite con ese dueno vivo" "" "$(tr '\n' ' ' < "$T/registro" | sed 's/ $//')"
    chk "y no dice que lo quito" "0" "$(grep -c 'quito el candado' "$T/n2.err")"
    # 3. Ese dueno muere y deja el candado: el anfitrion lo quita, no espera para siempre.
    kill -- "-$n2d" 2>/dev/null; wait "$n2d" 2>/dev/null
    : > "$T/registro"; TOPE=15; completa "$T/n3"; n3=$LANZADO; TOPE=
    chk "el candado de un dueno muerto de otro espacio de pids no bloquea: corre" "0 0" \
      "$(termina "$n3" 30; echo $?) $(grep -c 'RUN_TESTS_CANDADO_TOPE' "$T/n3.err")"
    chk "y corre su suite" "ini fin" "$(tr '\n' ' ' < "$T/registro" | sed 's/ $//')"
    rm -rf "$CAND" "$CAND.cola"
    # 4. Un dueno de antes de 2.114.0 dentro de un sandbox: candado sin ns, con su pid de dentro y su
    # hora. El anfitrion lo reconoce por pid de dentro y hora, no por el numero.
    mkdir "$CAND"
    enpid "$T/n4d" bash -c 'bash "$1" --hora-candado $$ > "$2/arranque"; echo $$ > "$2/pid"; exec sleep 120' \
      _ "$R/tools/run-tests.sh" "$CAND"; n4d=$LANZADO
    i=0; while [ ! -s "$CAND/pid" ] && [ "$i" -lt 50 ]; do sleep 0.1; i=$(( i + 1 )); done
    : > "$T/registro"; completa "$T/n4"; n4=$LANZADO
    chk "el candado sin ns de un dueno vivo dentro de un sandbox se respeta desde el anfitrion: espera" "1" "$(termina "$n4" 5; echo $?)"
    chk "y no corre su suite con ese dueno viejo vivo" "" "$(tr '\n' ' ' < "$T/registro" | sed 's/ $//')"
    kill -- "-$n4d" 2>/dev/null; wait "$n4d" 2>/dev/null; rm -rf "$CAND" "$CAND.cola"
    # 5. Un dueno de hoy en un sandbox SIN /proc propio: su `arranque` sale del /proc del anfitrion,
    # el del proceso que aqui tiene su pid de dentro (kthreadd para el 2). Encontrado por su espacio
    # y su pid de dentro, es el: no se compara la hora (adversario, ronda 3).
    ENPID_G="$ENPID"; ENPID="$ENPID_NP"
    enpid "$T/n5d" bash "$R/tools/run-tests.sh" --con-candado sleep 120; n5d=$LANZADO
    ENPID="$ENPID_G"
    i=0; while [ ! -s "$CAND/pid" ] && [ "$i" -lt 50 ]; do sleep 0.1; i=$(( i + 1 )); done
    : > "$T/registro"; completa "$T/n5"; n5=$LANZADO
    chk "un dueno vivo en un sandbox con el /proc del anfitrion se respeta desde el anfitrion: espera" "1" "$(termina "$n5" 5; echo $?)"
    chk "y no corre su suite con ese dueno vivo sin /proc propio" "" "$(tr '\n' ' ' < "$T/registro" | sed 's/ $//')"
    kill -- "-$n5d" 2>/dev/null; wait "$n5d" 2>/dev/null; rm -rf "$CAND" "$CAND.cola"
  fi
fi

# Seis que llegan una por segundo con el candado tomado; el dueno suelta cuando la sexta ya tiene
# turno. Sin cola gana la que despierta primero: el orden sale al azar (1 en 720).
sleep 120 & dueno1=$!; duenofalso "$dueno1"
: > "$T/registro"; : > "$T/orden"; pids=""
for i in 1 2 3 4 5 6; do QUIEN=w$i completa "$T/w$i"; pids="$pids $LANZADO"; espera_turnos "$i"; sleep 1.1; done
chk "seis que esperan sacan cada una su turno" "6" "$(turnos)"
rm -rf "$CAND"
rcs=""; for p in $pids; do termina "$p" 120; rcs="$rcs$?"; done
chk "las seis de la cola terminan" "000000" "$rcs"
chk "seis que esperan entran en orden de llegada" "w1 w2 w3 w4 w5 w6" "$(tr '\n' ' ' < "$T/orden" | sed 's/ $//')"
chk "la cola tambien deja una tras otra" "ini fin ini fin ini fin ini fin ini fin ini fin" \
  "$(tr '\n' ' ' < "$T/registro" | sed 's/ $//')"
chk "ninguna de la cola dice que perdio el turno" "0" "$(cat "$T"/w?.err | grep -c 'perdi el turno')"
chk "y la cola queda vacia" "0" "$(turnos)"
kill "$dueno1" 2>/dev/null; wait "$dueno1" 2>/dev/null

# Quien toma el candado saca su turno de la cola: la cola es solo de quienes esperan.
: > "$T/registro"; completa "$T/a"; a=$LANZADO
i=0; while ! grep -q ini "$T/registro" && [ "$i" -lt 100 ]; do sleep 0.1; i=$(( i + 1 )); done
chk "el turno sale de la cola al tomar el candado" "0" "$(turnos)"
termina "$a" 30 >/dev/null

# El turno de una corrida muerta (kill -9 en la cola) no frena a las de detras.
bash -c 'exit 0' & muerto=$!; wait "$muerto"
turnofalso "$muerto" 1; : > "$T/registro"
PACIENCIA=1000; completa "$T/x"; x=$LANZADO; PACIENCIA=
chk "el turno de una corrida muerta no frena la cola" "0" "$(termina "$x" 20; echo $?)"
chk "y su turno se borra" "no" "$([ -e "$(turno "$muerto" 1)" ] && echo si || echo no)"

# Un turno vivo delante, pero parado (Ctrl-Z): tras PACIENCIA vueltas con el candado libre, la
# siguiente lo salta. Y no le borra el turno: sigue vivo y con su hora.
sleep 60 & parado=$!; tp=$(turno "$parado" 2)
turnofalso "$parado" 2; : > "$T/registro"
PACIENCIA=5; completa "$T/y"; y=$LANZADO; PACIENCIA=
chk "un turno vivo que no toma el candado libre no frena la cola para siempre" "0" "$(termina "$y" 20; echo $?)"
chk "y dice que salta su turno" "1" "$(grep -c 'no toma el candado libre' "$T/y.err")"
chk "un turno vivo con su hora no se borra" "si" "$([ -d "$tp" ] && echo si || echo no)"
# Lo mismo sin sorteo: con ese turno vivo delante y paciencia de sobra, quien llego despues no toma el
# candado libre. Sin cola lo tomaria al instante. La prueba de las seis depende del sorteo de la
# liberacion: sin cola salio en orden por azar en el CI del PR #89 (2026-10-29), y su mutante cayo
# por otro aserto.
: > "$T/registro"; PACIENCIA=100000; completa "$T/q2"; q2=$LANZADO; PACIENCIA=
sleep 3
chk "con un turno vivo delante, quien llego despues no toma el candado libre" "" \
  "$(tr '\n' ' ' < "$T/registro" | sed 's/ $//')"
kill "$q2" 2>/dev/null; termina "$q2" 10 >/dev/null
# Con dos esperando detras del parado, solo lo salta la siguiente: saltarlo todas a la vez las ponia a
# sortear otra vez (adversario, ronda 1: la que llego despues entro primero, 6 de 6). Sin sorteo: y1
# salta al parado a las 7 vueltas; y2 (paciencia 5) salta solo al parado a las 5 y a y1 a las 10, asi
# que y1 entra antes. Si y2 saltara a todos a las 5, entraria ella primero.
sleep 120 & dueno4=$!; duenofalso "$dueno4"; : > "$T/registro"; : > "$T/orden"
PACIENCIA=7; QUIEN=y1 completa "$T/y1"; y1=$LANZADO; espera_turnos 2; sleep 1.1
PACIENCIA=5; QUIEN=y2 completa "$T/y2"; y2=$LANZADO; espera_turnos 3; PACIENCIA=
rm -rf "$CAND"
termina "$y1" 30 >/dev/null; termina "$y2" 30 >/dev/null
chk "con el primero parado, las de detras siguen en orden de llegada" "y1 y2" "$(tr '\n' ' ' < "$T/orden" | sed 's/ $//')"
kill "$dueno4" 2>/dev/null; wait "$dueno4" 2>/dev/null

# Aviso: con ese turno parado delante (PACIENCIA alta: nunca prueba), el candado pasa de un dueno a
# otro que no tenia turno, como una corrida de antes de la cola que se cuela. Quien espera lo dice, y
# cada AVISO segundos dice cuanto lleva.
sleep 60 & dueno2=$!; sleep 60 & dueno3=$!; duenofalso "$dueno2"
PACIENCIA=100000; AVISO=1; completa "$T/p"; pz=$LANZADO; PACIENCIA=; AVISO=
i=0; while ! grep -q 'espero a que termine' "$T/p.err" 2>/dev/null && [ "$i" -lt 100 ]; do sleep 0.1; i=$(( i + 1 )); done
rm -rf "$CAND"; duenofalso "$dueno3"; sleep 3.5
kill "$pz" 2>/dev/null; termina "$pz" 10 >/dev/null
chk "quien espera dice que perdio el turno ante una que no tenia turno" "1" \
  "$(grep -c "perdi el turno: la corrida pid $dueno3 " "$T/p.err")"
chk "y cada AVISO segundos dice cuanto lleva esperando" "si" \
  "$([ "$(grep -c 'min esperando el candado; lo tiene pid' "$T/p.err")" -ge 2 ] && echo si || echo no)"
# La mataron en la cola (TERM): su turno sale y no frena a las de detras. Queda solo el del parado.
chk "matar a quien espera en la cola saca su turno" "1" "$(turnos)"
kill "$dueno2" "$dueno3" "$parado" 2>/dev/null; wait "$dueno2" "$dueno3" "$parado" 2>/dev/null
rm -rf "$CAND" "$CAND.cola"

# Un turno con su pid reusado por otro proceso vivo (otra hora de arranque) no es de quien lo saco.
sleep 60 & otro=$!
if [ -n "$(bash "$R/tools/run-tests.sh" --hora-candado "$otro")" ]; then
  tr_=$(turno "$otro" 3); turnofalso "$otro" 3; echo "otra hora" > "$tr_/arranque"; : > "$T/registro"
  PACIENCIA=1000; completa "$T/r"; rr=$LANZADO; PACIENCIA=
  chk "un turno con el pid reusado no frena la cola" "0" "$(termina "$rr" 20; echo $?)"
  chk "y se borra" "no" "$([ -e "$tr_" ] && echo si || echo no)"
else
  echo "  SKIP aqui no se lee la hora de arranque: un turno con el pid reusado no frena la cola"
fi
kill "$otro" 2>/dev/null; wait "$otro" 2>/dev/null

# Sin poder sacar turno (la cola es un archivo), espera como antes, sin orden, y lo dice.
rm -rf "$CAND.cola"; : > "$CAND.cola"; : > "$T/registro"
completa "$T/z"; zz=$LANZADO
chk "sin poder sacar turno, la corrida no se cuelga" "0" "$(termina "$zz" 20; echo $?)"
chk "y corre su suite sin turno" "ini fin" "$(tr '\n' ' ' < "$T/registro" | sed 's/ $//')"
chk "y avisa que no tiene turno" "1" "$(grep -c 'no puedo sacar turno' "$T/z.err")"
rm -f "$CAND.cola"

# p-4be2b6ea23: mutation-check.sh lanzado solo toma el mismo candado. Su copia es el mutation-check
# real hasta la marca del candado, y despues un cuerpo que anota mc-ini/mc-fin en el registro (los
# 236 casos de verdad tardan minutos). Todo lo que pueda esperar va con tope (TOPE): una copia rota
# que espera a la corrida que la lanzo no se muere con kill, porque bash espera a su hijo.
echo "== candado: mutation-check.sh lanzado solo (p-4be2b6ea23) =="
sed -n '1,/^# --- hasta aqui el candado/p' "$MC" > "$R/tools/mutation-check.sh"
printf 'echo mc-ini >> "%s"; sleep 1; echo mc-fin >> "%s"; echo "LAS EVALUABLES DISCRIMINAN (de 1)"\n' \
  "$T/registro" "$T/registro" >> "$R/tools/mutation-check.sh"
chk "mutation-check.sh tiene la marca donde se corta su copia" "1" "$(grep -c '^# --- hasta aqui el candado' "$MC")"
chk "la copia lleva el candado de mutation-check" "1" "$(grep -c '^  exec bash tools/run-tests.sh --con-candado' "$R/tools/mutation-check.sh")"
# Tres sueltos y una completa a la vez, no dos (regla: con dos no se ve la carrera de la liberacion).
: > "$T/registro"; pids=""; TOPE=40
for i in 1 2 3; do completa "$T/m$i" mutation-check.sh; pids="$pids $LANZADO"; done
completa "$T/mr"; pids="$pids $LANZADO"; TOPE=
rcs=""; for p in $pids; do termina "$p" 90; rcs="$rcs$?"; done
chk "tres mutation-check sueltos y una corrida completa a la vez terminan" "0000" "$rcs"
chk "tres mutation-check sueltos y una corrida completa: una tras otra" \
  "ini fin ini fin ini fin ini fin" "$(sed 's/^mc-//' "$T/registro" | tr '\n' ' ' | sed 's/ $//')"
chk "los tres mutation-check corren su cuerpo, no la suite completa" "3" "$(grep -c '^mc-ini$' "$T/registro")"
chk "los tres que esperaron lo dicen en stderr" "3" "$(cat "$T"/m[123].err "$T/mr.err" | grep -c 'espero a que termine')"
chk "y sueltan el candado" "no" "$([ -e "$CAND" ] && echo si || echo no)"

# Dentro de una corrida completa, mutation-check no pide el candado que ya tiene su runner.
: > "$T/registro"; MUTA=1; TOPE=10; completa "$T/n"; n=$LANZADO; MUTA=; TOPE=
chk "dentro de una corrida completa no se espera a si mismo: termina" "0" "$(termina "$n" 40; echo $?)"
chk "dentro de una corrida completa no se espera a si mismo: mutation-check sale ok" "1" \
  "$(grep -c '^  ok   mutation-check' "$T/n.out")"
chk "y corre las dos, una tras otra" "mc-ini mc-fin ini fin" "$(tr '\n' ' ' < "$T/registro" | sed 's/ $//')"

# Un RUN_TESTS_CANDADO_DUENO heredado que no es el pid del candado no lo salta: espera.
mkdir "$CAND"; echo "$$" > "$CAND/pid"; : > "$T/registro"
DUENO=1; completa "$T/o" mutation-check.sh; o=$LANZADO; DUENO=
chk "una variable heredada que no casa con el candado no lo salta: espera" "1" "$(termina "$o" 4; echo $?)"
chk "y no corre su cuerpo" "" "$(tr '\n' ' ' < "$T/registro" | sed 's/ $//')"
rm -rf "$CAND"

# Un candado abandonado con el pid de una corrida muerta, y ese mismo pid heredado: no es de nadie.
bash -c 'exit 0' & muerto=$!; wait "$muerto"
mkdir "$CAND"; echo "$muerto" > "$CAND/pid"; nsdehoy; : > "$T/registro"
DUENO=$muerto; completa "$T/q" mutation-check.sh; q=$LANZADO; DUENO=
chk "un dueno heredado que ya murio no vale: toma el candado" "0" "$(termina "$q" 30; echo $?)"
chk "un dueno heredado que ya murio no vale: quita el abandonado y corre" "1 mc-ini mc-fin" \
  "$(grep -c 'ya no existe' "$T/q.err") $(tr '\n' ' ' < "$T/registro" | sed 's/ $//')"

# Un candado con el pid de un proceso vivo ajeno, y ese pid en la variable: no es un antecesor de
# mutation-check, asi que espera en vez de saltarse el candado (adversario externo, ronda 2).
sleep 60 & ajeno=$!
mkdir "$CAND"; echo "$ajeno" > "$CAND/pid"; : > "$T/registro"
DUENO=$ajeno; completa "$T/v" mutation-check.sh; v=$LANZADO; DUENO=
chk "un candado falsificado con un pid vivo ajeno como dueno no lo salta: espera" "1" "$(termina "$v" 4; echo $?)"
chk "y no corre su cuerpo con el falsificado" "" "$(tr '\n' ' ' < "$T/registro" | sed 's/ $//')"
kill "$ajeno" 2>/dev/null; wait "$ajeno" 2>/dev/null; rm -rf "$CAND"

# Relanzado una vez y sin ver aun el candado: sale con error, no se relanza sin fin. Se simula con
# MUT_RELANZADO igual al pid de esta prueba, que es su padre.
: > "$T/registro"
( cd "$T" && MUT_RELANZADO=$$ RUN_TESTS_CANDADO="$CAND" RUN_TESTS_CANDADO_DUENO= RUN_TESTS_CANDADO_TOPE=10 \
    exec bash "$R/tools/mutation-check.sh" >"$T/s.out" 2>"$T/s.err" ) & s=$!
TERMINA_RC=; termina "$s" 20
chk "un relanzado que no ve el candado no se relanza sin fin: sale con rc 2" "0 2" "$? $TERMINA_RC"
chk "y lo dice" "1" "$(grep -c 'no me relanzo otra vez' "$T/s.err")"

echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
