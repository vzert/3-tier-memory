#!/usr/bin/env bash
# Prueba del filtro de tools/mutation-check.sh: como decide si un caso cayo, es vacuo o no se evalua aqui.
#
# Por que existe (p-984862c40d): caso() daba un caso por "no evaluable aqui" con cualquier linea SKIP del
# aserto, aunque la misma suite lo tumbara con FALLA: una mutacion que si cae no se contaba. caso_tools() lo
# arreglo en 2.63.6; esta prueba vigila las dos. Saca caso() y caso_tools() del mutation-check.sh real (o del
# que apunte MUTATION_CHECK, para las mutaciones) y las corre contra suites falsas en un temporal.
#
# sella-huellas: no (trabaja en un temporal propio)
set -u
MC="${MUTATION_CHECK:-$(cd "$(dirname "$0")" && pwd)/mutation-check.sh}"
CORTA="${CORTA:-$(cd "$(dirname "$0")" && pwd)/corta-al-caer.py}"; export CORTA
unset MUT_SOLO MUT_CLASE MUT_PARTE MUT_SHARD MUT_ENTERA MUT_JOBS   # las de la corrida que lanza esta prueba
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
pass=0; fail=0
chk() { if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "  ok  $1"; else fail=$((fail+1)); echo "  FALLA $1: esperaba '$2', salio '$3'"; fi; }

sed -n '/^caso() {/,/^}/p; /^caso_tools() {/,/^}/p; /^solo() {/,/^}/p' "$MC" > "$T/funciones.sh"
chk "mutation-check.sh tiene caso(), caso_tools() y solo()" "3" "$(grep -cE '^(caso(_tools)?|solo)\(\) \{' "$T/funciones.sh")"
mkdir -p "$T/src" "$T/tools" "$T/mut"
: > "$T/src/obj.sh"; : > "$T/tools/obj.sh"
# El mutador falso aplica siempre una sustitucion: lo que se mide es el filtro, no la mutacion.
printf 'import sys\nopen(sys.argv[1], "a").write("#\\n")\nprint("1 sust")\n' > "$T/mut/m.py"
# suite <nombre> <rc> <lineas...>: una suite falsa que imprime esas lineas y sale con ese rc.
suite() {
  local n="$1" rc="$2"; shift 2
  { for l in "$@"; do printf 'echo %q\n' "$l"; done; echo "exit $rc"; } > "$T/src/$n.sh"
  cp "$T/src/$n.sh" "$T/tools/$n.sh"
}
suite skip-solo   0 "  ok  otra cosa" "  SKIP aqui no aplica: el aserto X"
suite skip-falla  1 "  SKIP aqui no aplica: el aserto X" "  FALLA el aserto X: esperaba 1, salio 0"
suite falla-solo  1 "  FALLA el aserto X: esperaba 1, salio 0"
suite nada        0 "  ok  el aserto X"
suite skip-minus  0 "  ok  un skip=2 dentro del aserto X"
# veredicto <funcion> <suite>: la marca que imprime la funcion (--, ok, NO, ~~, ??).
veredicto() {
  ( cd "$T" && bash -c '. ./funciones.sh; mio() { return 0; }; SRC=src; MUT=mut; PEND=0; TOTAL=0
      if [ "$1" = caso ]; then caso et obj.sh m.py "$2.sh" "el aserto X"
      else caso_tools et obj.sh m.py "$2.sh" "el aserto X"; fi' _ "$1" "$2" 2>&1 ) | awk 'NF {print $1; exit}'
}
for f in caso caso_tools; do
  echo "== $f =="
  chk "$f: un SKIP del aserto, sin FALLA, no se evalua aqui" "--" "$(veredicto "$f" skip-solo)"
  chk "$f: SKIP y FALLA del mismo aserto: cae, el SKIP no tapa el FALLA" "ok" "$(veredicto "$f" skip-falla)"
  chk "$f: un FALLA del aserto cae" "ok" "$(veredicto "$f" falla-solo)"
  chk "$f: ni SKIP ni FALLA con rc 0: el aserto es vacuo" "NO" "$(veredicto "$f" nada)"
done
chk "caso_tools: un skip en minusculas dentro de otro aserto no es un SKIP" "NO" "$(veredicto caso_tools skip-minus)"

echo "== MUT_SOLO (p-3a58571ac9) =="
# La etiqueta de los casos de veredicto() es "et".
for f in caso caso_tools; do
  chk "MUT_SOLO: $f que casa corre" "ok" "$(MUT_SOLO='^et$' veredicto "$f" falla-solo)"
  chk "MUT_SOLO: un caso que no casa no corre ($f)" "" "$(MUT_SOLO='^otro$' veredicto "$f" falla-solo)"
done
chk "MUT_SOLO vacio: corre todo" "ok" "$(MUT_SOLO='' veredicto caso falla-solo)"

echo "== MUT_SOLO sin casos: el aviso (p-7574026fb5) =="
# Con locale UTF-8, bash 3.2 (macOS) lee el primer byte de » como parte del nombre: "$MUT_SOLO»" pedia la
# variable MUT_SOLO\xc2 y set -u cortaba con «unbound variable» en vez del aviso. Se corre cada aviso del
# script (el del agregador de tandas y el final) con set -u y un locale UTF-8.
LOC=C.UTF-8; [ -n "$(LC_ALL=$LOC locale charmap 2>/dev/null | grep -i utf)" ] || LOC=en_US.UTF-8
grep -oE 'echo "MUT_SOLO NO CASA CON NINGUN CASO[^;]*; exit 1' "$MC" > "$T/aviso.sh"
chk "mutation-check.sh tiene los dos avisos de MUT_SOLO sin casos" "2" "$(grep -c . "$T/aviso.sh")"
n=0
while IFS= read -r l; do
  n=$((n+1))
  out=$(LC_ALL=$LOC MUT_SOLO='^no-existe$' bash -c "set -u; $l" 2>&1); rc=$?
  chk "aviso $n: con locale UTF-8 imprime el aviso" "MUT_SOLO NO CASA CON NINGUN CASO: «^no-existe\$»" "$out"
  chk "aviso $n: sale 1" "1" "$rc"
done < "$T/aviso.sh"

echo "== corta-al-caer.py: para la suite al caer su aserto (2026-12-22) =="
# corta <aserto> <suite>: deja la salida en $T/c.out y el rc en CRC.
corta() { python3 "$CORTA" "$1" bash "$2" > "$T/c.out" 2>&1; CRC=$?; }
printf 'trap "echo limpio > %q" EXIT\necho "  ok  uno"\necho "  FALLA el aserto X: esperaba 1"\nsleep 3\necho siguiente\nexit 7\n' "$T/trap" > "$T/larga.sh"
corta "el aserto X" "$T/larga.sh"
chk "corta: no corre lo que sigue al aserto" "0" "$(grep -c siguiente "$T/c.out")"
chk "corta: la linea FALLA sale" "1" "$(grep -c 'FALLA el aserto X' "$T/c.out")"
chk "corta: sale 1 al cortar" "1" "$CRC"
corta "el aserto Y" "$T/larga.sh"
chk "corta: otro FALLA no la para" "1" "$(grep -c siguiente "$T/c.out")"
chk "corta: sin cortar, el rc es el de la suite" "7" "$CRC"
corta "uno" "$T/larga.sh"
chk "corta: el aserto en una linea ok no la para" "1" "$(grep -c siguiente "$T/c.out")"
MUT_ENTERA=1 corta "el aserto X" "$T/larga.sh"
chk "corta: con MUT_ENTERA corre entera" "1" "$(grep -c siguiente "$T/c.out")"
if [ "$(uname -s)" = Linux ] || [ "$(uname -s)" = Darwin ]; then
  rm -f "$T/trap"; corta "el aserto X" "$T/larga.sh"
  chk "corta: la suite cortada corre su trap" "limpio" "$(cat "$T/trap" 2>/dev/null)"
fi

echo "== recorta-suite.py: solo la seccion del aserto (2026-12-22) =="
RECORTADOR="${RECORTADOR:-$(cd "$(dirname "$0")" && pwd)/recorta-suite.py}"
Q="$T/rec"; mkdir -p "$Q/plugin/bin" "$Q/tools/mutaciones"
cat > "$Q/plugin/bin/test-larga.sh" <<'EOF'
set -e
B="$(cd "$(dirname "$0")" && pwd)"; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
pass=0; fail=0
chk() { if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "  ok  $1"; else fail=$((fail+1)); echo "  FALLA $1"; fi; }
echo "== una =="
lee() {
  cat <<X
$(cat "$B/$1")
X
}
echo corrio-la-una
chk "aserto uno" "bien" "$(lee dato)"
echo "== dos =="
echo hola > "$T/f"
chk "aserto dos" "bien" "$(lee dato)"
echo "== tres =="
chk "aserto tres" "hola" "$(cat "$T/f")"
echo "== cuatro =="
[ "$pass" -ge 3 ] || exit 1
chk "aserto cuatro" "bien" "$(lee dato)"
echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
EOF
echo bien > "$Q/plugin/bin/dato"
# recorta <aserto>: el nombre de la copia (vacio = la suite entera).
recorta() { local r; r=$(python3 "$RECORTADOR" "$Q/plugin" test-larga.sh "$1" "$Q/cache" | tr -d '\r'); [ -z "$r" ] || basename "$r"; }
chk "recorte: la seccion sola, con la funcion definida antes" "1-0-test-larga.sh" "$(recorta 'aserto dos')"
chk "recorte: la copia no corre las secciones de antes" "0" "$(grep -c corrio-la-una "$Q/cache/1-0-test-larga.sh")"
chk "recorte: con la seccion anterior si la necesita" "2-1-test-larga.sh" "$(recorta 'aserto tres')"
chk "recorte: un aserto que no se encuentra va a la suite entera" "" "$(recorta 'aserto que no existe')"
sed -i.bak 's/"\$pass" -ge 3/"$pass" -ge 9/' "$Q/plugin/bin/test-larga.sh"; rm -rf "$Q/cache" "$Q/plugin/bin/test-larga.sh.bak"
chk "recorte: una seccion que sola no sale verde no vale" "" "$(recorta 'aserto cuatro')"
# caso() con una copia corta: si cae en ella, vale; si no, manda la suite entera.
printf 'import sys\nprint(sys.argv[0].replace("tools/recorta-suite.py", "corta.sh"))\n' > "$Q/tools/recorta-suite.py"
cp "$T/funciones.sh" "$Q/"; cp "$T/mut/m.py" "$Q/tools/mutaciones/"; mkdir -p "$Q/src"; cp "$T"/src/*.sh "$Q/src/"
rcaso() { ( cd "$Q" && bash -c '. ./funciones.sh; mio() { return 0; }; SRC=src; MUT=tools/mutaciones; PEND=0; TOTAL=0
  RECORTA=$1.sh; RECORTES=x; caso et obj.sh m.py "$1.sh" "el aserto X"' _ "$1" 2>&1 ) | awk 'NF {print $1, $NF; exit}'; }
printf 'echo "  FALLA el aserto X"; exit 1\n' > "$Q/corta.sh"
chk "recorte: si cae en la copia, vale" "ok [recorte]" "$(rcaso nada)"
chk "recorte: MUT_ENTERA no lo usa" "NO vacuo" "$(MUT_ENTERA=1 rcaso nada)"
printf 'echo "  ok  el aserto X"; exit 0\n' > "$Q/corta.sh"
chk "recorte: si no cae en la copia, decide la suite entera" "ok sust)" "$(rcaso falla-solo)"

echo "== MUT_PARTE y MUT_CLASE: el reparto entre maquinas =="
# El arnes real sin su candado y con siete casos falsos del plugin y dos de tools.
P="$T/mini"; mkdir -p "$P/tools/mutaciones" "$P/plugins/3-tier-memory/bin" "$P/plugins/3-tier-memory/templates" "$P/plugins/3-tier-memory/commands"
cp "$T/mut/m.py" "$P/tools/mutaciones/"
cp "$T/src/obj.sh" "$T/src/falla-solo.sh" "$P/plugins/3-tier-memory/bin/"; cp "$T/src/obj.sh" "$T/src/falla-solo.sh" "$P/tools/"
{ echo 'set -u'; sed -n '/^# --- hasta aqui el candado/,/^echo "Cada comprobacion/p' "$MC"
  for i in 1 2 3 4 5 6 7; do echo "caso c$i obj.sh m.py falla-solo.sh 'el aserto X'"; done
  for i in 1 2; do echo "caso_tools t$i obj.sh m.py falla-solo.sh 'el aserto X'"; done
  tail -8 "$MC"; } > "$P/mc.sh"
mini() { ( cd "$P" && env "$@" bash mc.sh 2>&1 ); }
casos() { awk '$1 == "ok" {print $2}' | sort | tr '\n' ' '; }
TODOS="c1 c2 c3 c4 c5 c6 c7 t1 t2 "
chk "sin MUT_PARTE corren todos" "$TODOS" "$(mini MUT_JOBS=2 | casos)"
chk "MUT_PARTE: cada caso corre en una sola parte (2 tandas)" "$TODOS" \
  "$(for i in 0 1 2; do mini MUT_JOBS=2 MUT_PARTE=$i/3; done | casos)"
chk "MUT_PARTE: cada caso corre en una sola parte (en serie)" "$TODOS" \
  "$(for i in 0 1 2; do mini MUT_PARTE=$i/3; done | casos)"
chk "MUT_CLASE=plugin: solo los caso()" "c1 c2 c3 c4 c5 c6 c7 " "$(mini MUT_JOBS=2 MUT_CLASE=plugin | casos)"
chk "MUT_CLASE=tools: solo los caso_tools()" "t1 t2 " "$(mini MUT_JOBS=2 MUT_CLASE=tools | casos)"
for malo in 3/3 1 a/b 1/0; do
  chk "MUT_PARTE=$malo sale con error" "2" "$(mini MUT_PARTE=$malo >/dev/null; echo $?)"
done
chk "MUT_CLASE desconocida sale con error" "2" "$(mini MUT_CLASE=otra >/dev/null; echo $?)"
sed -i.bak '/^caso/d' "$P/mc.sh"
chk "una corrida sin ningun caso no es verde" "1" "$(mini MUT_JOBS=2 >/dev/null; echo $?)"
chk "una corrida sin ningun caso no es verde (en serie)" "1" "$(mini MUT_CLASE=tools >/dev/null; echo $?)"

echo "== huella-ci.sh: que cambios obligan a repetir un trabajo =="
HU="$(cd "$(dirname "$0")" && pwd)/huella-ci.sh"
if [ -f "$HU" ]; then
  H="$T/hu"; mkdir -p "$H/tools/mutaciones" "$H/plugins/3-tier-memory/bin" "$H/.github/workflows"
  cp "$HU" "$H/tools/"; cp "$MC" "$H/tools/mutation-check.sh"; echo a > "$H/tools/run-tests.sh"
  echo a > "$H/tools/mutaciones/m_run_tests.py"; echo a > "$H/tools/mutaciones/m_del_plugin.py"
  echo a > "$H/plugins/3-tier-memory/bin/x.py"; echo a > "$H/README.md"; echo a > "$H/.github/workflows/tests.yml"
  g() { git -C "$H" -c user.name=x -c user.email=x@x -c commit.gpgsign=false -c core.hooksPath=/dev/null -c core.autocrlf=false "$@" >/dev/null 2>&1; }
  g init; g add -A; g commit -m a
  huellas() { for c in suites plugin tools; do bash "$H/tools/huella-ci.sh" "$c"; done; }
  huellas > "$T/h0"
  # cambia <fichero> <linea>: que huellas cambian al anadir esa linea (y lo deshace).
  cambia() {
    echo "$2" >> "$H/$1"; g add -A; g commit -m b; huellas > "$T/h1"; g reset --hard HEAD~1
    local i=0 c; for c in suites plugin tools; do i=$((i+1)); [ "$(sed -n ${i}p "$T/h0")" = "$(sed -n ${i}p "$T/h1")" ] || printf '%s ' "$c"; done
  }
  chk "las tres huellas salen, y son distintas" "3" "$(grep -E '^[0-9a-f]{40}' "$T/h0" | sort -u | wc -l | tr -d ' ')"
  chk "huella: el README solo repite las suites" "suites " "$(cambia README.md b)"
  chk "huella: un script del plugin no repite los casos de tools" "suites plugin " "$(cambia plugins/3-tier-memory/bin/x.py b)"
  chk "huella: un mutador del plugin, tampoco" "suites plugin " "$(cambia tools/mutaciones/m_del_plugin.py b)"
  chk "huella: un caso nuevo del plugin, tampoco" "suites plugin " "$(cambia tools/mutation-check.sh 'caso "x" a.py m_x.py test-x.sh "y"')"
  chk "huella: un caso_tools nuevo repite todo" "suites plugin tools " "$(cambia tools/mutation-check.sh 'caso_tools "x" run-tests.sh m_run_tests.py test-x.sh "y"')"
  chk "huella: el arnes repite todo" "suites plugin tools " "$(cambia tools/mutation-check.sh 'JOBS=9')"
  chk "huella: el runner repite todo" "suites plugin tools " "$(cambia tools/run-tests.sh b)"
  chk "huella: un mutador de tools repite todo" "suites plugin tools " "$(cambia tools/mutaciones/m_run_tests.py b)"
  chk "huella: el workflow repite todo" "suites plugin tools " "$(cambia .github/workflows/tests.yml b)"
fi

echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
