#!/bin/bash
# Prueba del prefiltro y de la cache de archivos limpios de scan-secrets.py (F1a, p2).
#
# Es un script de seguridad: un secreto que se escapa es peor que un arranque lento. Por eso la
# suite prueba lo que NO debe pasar mas que lo que si:
#   - la cache nunca esconde un secreto nuevo (dos pasadas, edicion en sitio del mismo tamano,
#     mtime restaurado con touch -r / os.utime, archivo tocado hace menos de 2 s);
#   - una cache rota, truncada, vacia, ajena o de otra version se ignora y sale lo mismo;
#   - cada patron de PATTERNS tiene un literal necesario correcto (se generan sus coincidencias
#     minimas y se prueba el prefiltro sobre ellas, con los casos Unicode de re.IGNORECASE);
#   - un patron nuevo sin literal declarado cae al barrido completo;
#   - THREET_SCAN_CACHE=0 deja el barrido de siempre, y 6 corridas a la vez no se pisan.
# HOME propio: la cache vive bajo ~/.claude/projects/<proyecto>/, nunca se toca el HOME real.
# Los "secretos" son inventados y se arman por partes para que ningun escaner del repo los vea.
BIN="$(cd "$(dirname "$0")" && pwd)"
T=$(mktemp -d); trap 'chmod -R u+rwx "$T" 2>/dev/null; rm -rf "$T"' EXIT
export HOME="$T/home"; mkdir -p "$HOME"
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8
unset THREET_SCAN_CACHE
pass=0; fail=0
chk() { if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "  ok  $1"; else fail=$((fail+1)); echo "  FALLA $1: esperaba '$2', salio '$3'"; fi; }
SS="$BIN/scan-secrets.py"

# Secretos inventados, partidos para que ni este archivo los contenga enteros.
A1="AKIA"; AWS="${A1}ABCDEFGHIJKLMNOP"
G1="ghp"; GH="${G1}_aB3dE6gH9jK2mN5pQ8sT1vW4yZ7bC0eF3hJ6"
S1="sk"; SKA="${S1}-ant-Zx9Qm2Lp7Rt4Vb8Nc3Kd6Hf1"
J1="eyJ"; JWT="${J1}hbGciOiJIUzI1NiJ9.${J1}zdWIiOiIxMjM0NTY3ODkwIn0.abcdefghij1234"
PK="-----BEGIN RSA PRIVATE"; PRIV="${PK} KEY-----"
PW1="pass""word"; PWD_="${PW1}: Zx9Qm2Lp7Rt4Vb8Nc3Kd6Hf1"

estado_de() {   # directorio de estado del proyecto cuya memoria es $1 (el calculo de tomados.ruta_marcas)
  printf '%s' "$HOME/.claude/projects/$(printf '%s' "$(dirname "$1")" | sed 's/[^A-Za-z0-9]/-/g')"
}
cache_de() { printf '%s' "$(estado_de "$1")/.scan-secrets-cache.json"; }
nuevo_proyecto() {   # $1 = nombre; crea $T/$1/memory con archivos limpios y el directorio de estado
  local M="$T/$1/memory" i
  mkdir -p "$M/sessions" "$M/learnings" "$M/archive" "$M/plans"
  for i in 1 2 3 4 5 6; do
    printf -- '---\ntype: session\n---\n# Sesion %s\n\nTrabajo normal, sin nada raro. Ruta /usr/bin y el numero 1234567890.\n' "$i" > "$M/sessions/s$i.md"
  done
  printf -- '# Learnings\n\n1. Regla acentuada: ñandú, canción, árbol; İstanbul y ſecretaría sin valor.\n' > "$M/_learnings.md"
  printf -- '# Pendientes\n\n- [ ] item uno\n' > "$M/_pendientes.md"
  printf 'secreto archivado %s\n' "$AWS" > "$M/archive/viejo.md"     # archive/ no se mira
  printf 'secreto en bak %s\n' "$AWS" > "$M/nota.md.bak"            # ni *.bak (ni se lee: no es .md)
  mkdir -p "$(estado_de "$M")"
  printf '%s' "$M"
}
cuenta() { python3 "$SS" "$1" --count 2>/dev/null; }
completo() { python3 "$SS" "$1" 2>&1; echo "rc=$?"; }
sin_cache() { THREET_SCAN_CACHE=0 python3 "$SS" "$1" "${@:2}" 2>&1; echo "rc=$?"; }
claves() {   # los archivos que la cache da por limpios, uno por linea ordenados
  python3 -c 'import json,sys
d=json.load(open(sys.argv[1],encoding="utf-8"))
print("\n".join(sorted(d["limpios"])))' "$1" 2>/dev/null
}
json_ok() { python3 -c 'import json,sys;d=json.load(open(sys.argv[1],encoding="utf-8"));assert isinstance(d["limpios"],dict) and d["v"] and d["m"];print("ok")' "$1" 2>/dev/null || echo "no"; }
modificar() {   # modificar ARCHIVO OFFSET BYTES [restaurar]: edita EN SITIO (mismo tamano, mismo inodo)
  python3 - "$@" <<'PY'
import os, sys
p, off, nuevo = sys.argv[1], int(sys.argv[2]), sys.argv[3].encode("utf-8")
restaurar = len(sys.argv) > 4
st = os.stat(p)
with open(p, "r+b") as f:
    f.seek(off); f.write(nuevo)
if restaurar:                       # lo que hace touch -r / rsync -t: mismo mtime, mismo tamano
    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
PY
}

echo "== el directorio de estado es el de tomados.ruta_marcas (no se inventa otro) =="
M0=$(nuevo_proyecto p0)
M0A="$HOME/.claude/projects/-modelo-a/memory"; mkdir -p "$M0A"
IGUALES=$(python3 - "$BIN" "$SS" "$M0" "$M0A" <<'PY'
import importlib.util, os, sys
sys.path.insert(0, sys.argv[1])
import tomados
sps = importlib.util.spec_from_file_location("ss", sys.argv[2]); ss = importlib.util.module_from_spec(sps); sps.loader.exec_module(ss)
print(" ".join(str(ss.dir_estado(m) == os.path.dirname(tomados.ruta_marcas(m))) for m in sys.argv[3:]))
PY
)
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) CACHE=0 ;; *) CACHE=1 ;; esac
chk "dir_estado() == dirname(tomados.ruta_marcas()), modelo B y modelo A" "True True" "$IGUALES"
# 2.129.0: en Windows `expanduser` ignora HOME y toma USERPROFILE; ruta_marcas lee HOME primero
# (2.117.0) y dir_estado no (platforms rojo sobre 1ef7acb). Aqui se simula: expanduser da otra carpeta.
IGUALES_W=$(python3 - "$BIN" "$SS" "$M0" "$M0A" <<'PY'
import importlib.util, os, sys
os.path.expanduser = lambda p: p.replace("~", "/otra-carpeta-como-userprofile", 1) if p.startswith("~") else p
sys.path.insert(0, sys.argv[1])
import tomados
sps = importlib.util.spec_from_file_location("ss", sys.argv[2]); ss = importlib.util.module_from_spec(sps); sps.loader.exec_module(ss)
print(" ".join(str(ss.dir_estado(m) == os.path.dirname(tomados.ruta_marcas(m))) for m in sys.argv[3:]))
PY
)
chk "con expanduser distinto de HOME (Windows): dir_estado() sigue a ruta_marcas()" "True True" "$IGUALES_W"
if [ "$CACHE" = 0 ]; then
  # Python nativo responde C:\... y aqui la ruta es /tmp/...: no se pueden comparar, y sin cache no se usa.
  echo "  SKIP modelo B: la carpeta es la que usan los hooks (Windows: sin cache a proposito)"
else
chk "modelo B: la carpeta es la que usan los hooks (sed del proyecto)" "$(estado_de "$M0")" "$(python3 -c 'import importlib.util,sys
sp=importlib.util.spec_from_file_location("ss",sys.argv[1]);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);print(m.dir_estado(sys.argv[2]))' "$SS" "$M0")"
fi

echo "== sin directorio de estado: corre igual, sin cache y sin crear carpetas =="
MS="$T/sinestado/memory"; mkdir -p "$MS"; printf 'secreto %s\n' "$AWS" > "$MS/a.md"
sleep 0.1
chk "sin carpeta de estado cuenta 1 igual" "1" "$(cuenta "$MS")"
chk "y no crea ~/.claude/projects/<enc>" "0" "$(ls "$HOME/.claude/projects" | grep -c 'sinestado')"

# En Windows no hay cache (scan-secrets.py: ahi st_ctime es la fecha de creacion y no delata una
# edicion con el mtime restaurado). Lo de la cache se salta; el prefiltro de abajo corre en todas partes.
if [ "$CACHE" = 0 ]; then
  echo "  SKIP cache de archivos limpios (Windows: sin cache a proposito)"
  MW=$(nuevo_proyecto pw); printf 'x %s\n' "$AWS" > "$MW/sessions/a.md"; sleep 2.3
  python3 "$SS" "$MW" --count >/dev/null
  chk "Windows: no se crea archivo de cache" "0" "$(ls -A "$(estado_de "$MW")" | grep -c scan-secrets)"
else
echo "== proyecto base: archivos limpios + uno con secreto viejo, y esperar a que no sean 'recientes' =="
M=$(nuevo_proyecto p1); C=$(cache_de "$M")
printf 'Fallo viejo: %s\n' "$AWS" > "$M/sessions/viejo-con-secreto.md"
printf 'Es el mismo texto de siempre sin nada, pero con relleno para igualar el tamano 0000000000000000\n' > "$M/sessions/igual-tamano.md"
printf 'Otro archivo en el que el valor cambia luego sin cambiar el tamano.: BKIAABCDEFGHIJKLMNOP\n' > "$M/sessions/restaurado.md"
chk "pasada 1 (todo reciente): 1 hallazgo" "1" "$(cuenta "$M")"
chk "con todo recien creado, la cache no guarda NINGUN archivo (menos de 2 s)" "" "$(claves "$C")"
sleep 2.3
chk "pasada 2 (ya viejos): 1 hallazgo, el mismo" "1" "$(cuenta "$M")"
chk "la cache existe y es JSON valido" "ok" "$(json_ok "$C")"
LIMPIOS=$(claves "$C")
chk "guarda los limpios" "1" "$(printf '%s\n' "$LIMPIOS" | grep -c '^sessions/s1.md$')"
chk "NUNCA guarda el archivo con hallazgo" "0" "$(printf '%s\n' "$LIMPIOS" | grep -c 'viejo-con-secreto')"
chk "no mira archive/ ni *.bak (no estan en la cache)" "0" "$(printf '%s\n' "$LIMPIOS" | grep -c 'archive\|bak')"
chk "la cache no contiene texto de ningun secreto" "0" "$(grep -c 'ABCDEFGHIJKLMNOP\|AKIA' "$C")"
chk "ni nada de memory/ cambio: no hay archivos de cache dentro de memory/" "0" "$(find "$M" -name '*cache*' | wc -l | tr -d ' ')"
chk "la cache vive en el directorio de estado" "1" "$(ls -A "$(estado_de "$M")" | grep -c '^\.scan-secrets-cache\.json$')"
SNAP=$(cd "$M" && find . -type f | sort | xargs cksum | cksum)
cuenta "$M" >/dev/null; completo "$M" >/dev/null
chk "--count y en seco no escriben nada en memory/" "$SNAP" "$(cd "$M" && find . -type f | sort | xargs cksum | cksum)"
chk "pasada con cache llena: mismo conteo" "1" "$(cuenta "$M")"
chk "misma salida completa con cache llena que sin cache" "$(sin_cache "$M")" "$(completo "$M")"
CK1=$(cksum < "$C")
cuenta "$M" >/dev/null
chk "si nada cambia, no reescribe la cache" "$CK1" "$(cksum < "$C")"

echo "== dos pasadas con un secreto NUEVO entre ellas =="
printf 'Archivo nuevo: %s\n' "$GH" > "$M/sessions/nuevo.md"
chk "archivo nuevo con secreto: 2 hallazgos" "2" "$(cuenta "$M")"
printf 'Agregado al final de un archivo ya cacheado: %s\n' "$SKA" >> "$M/sessions/s2.md"
chk "secreto agregado a un archivo cacheado: 3 hallazgos" "3" "$(cuenta "$M")"

echo "== edicion EN SITIO del mismo tamano (mismo inodo, mtime nuevo) =="
modificar "$M/sessions/igual-tamano.md" 0 "${AWS}"
chk "el secreto puesto en sitio se ve" "4" "$(cuenta "$M")"

echo "== mtime restaurado (touch -r / rsync -t): mismo tamano, mismo inodo, mismo mtime =="
chk "restaurado.md sigue limpio y se cacheo antes de editarlo" "1" "$(claves "$C" | grep -c '^sessions/restaurado.md$')"
ANTES=$(python3 -c 'import os,sys;st=os.stat(sys.argv[1]);print(st.st_size,st.st_mtime_ns,st.st_ino)' "$M/sessions/restaurado.md")
modificar "$M/sessions/restaurado.md" "$(grep -bo 'BKIA' "$M/sessions/restaurado.md" | cut -d: -f1)" "AKIA" restaurar
DESPUES=$(python3 -c 'import os,sys;st=os.stat(sys.argv[1]);print(st.st_size,st.st_mtime_ns,st.st_ino)' "$M/sessions/restaurado.md")
chk "control: tamano, mtime e inodo quedaron iguales" "$ANTES" "$DESPUES"
# Pasados 2 s el archivo ya no es "reciente": lo unico que lo delata es ctime_ns (cambia solo).
sleep 2.3
chk "la edicion con mtime restaurado se ve (solo cambia ctime_ns)" "5" "$(cuenta "$M")"
# La misma prueba con el touch -r de verdad.
sleep 2.3; cuenta "$M" >/dev/null
printf 'Tambien con touch -r de verdad, mismo tamano en sitio .: BKIAABCDEFGHIJKLMNOP\n' > "$M/sessions/touch-r.md"
sleep 2.3; cuenta "$M" >/dev/null
chk "touch-r.md quedo cacheado limpio" "1" "$(claves "$C" | grep -c '^sessions/touch-r.md$')"
touch -r "$M/sessions/touch-r.md" "$T/ref-mtime"
modificar "$M/sessions/touch-r.md" "$(grep -bo 'BKIA' "$M/sessions/touch-r.md" | cut -d: -f1)" "AKIA"
touch -r "$T/ref-mtime" "$M/sessions/touch-r.md"
chk "touch -r tras editar en sitio: el secreto se ve" "6" "$(cuenta "$M")"

echo "== archivo tocado hace menos de 2 s: no se cachea =="
printf 'Recien escrito y limpio.\n' > "$M/sessions/reciente.md"
cuenta "$M" >/dev/null
chk "reciente.md NO esta en la cache" "0" "$(claves "$C" | grep -c 'reciente.md')"
sleep 2.3; cuenta "$M" >/dev/null
chk "pasados 2 s, reciente.md si" "1" "$(claves "$C" | grep -c 'reciente.md')"

echo "== --apply: redacta, y el archivo redactado no queda como 'limpio' viejo =="
OUT=$(python3 "$SS" "$M" --apply 2>&1); RC=$?
chk "--apply sale 0" "0" "$RC"
chk "--apply redacta los 6" "1" "$(printf '%s' "$OUT" | grep -c 'secrets_redacted=6')"
chk "despues: 0 hallazgos" "0" "$(cuenta "$M")"
chk "y el texto redactado esta en el archivo" "1" "$(grep -c 'REDACTED' "$M/sessions/nuevo.md")"

echo "== cache rota, truncada, vacia o ajena: misma salida, rc 0 y se reescribe bien =="
M2=$(nuevo_proyecto p2); C2=$(cache_de "$M2")
printf 'Con secreto: %s y %s\n' "$AWS" "$JWT" > "$M2/sessions/a.md"
printf '%s\n%s\n' "$PRIV" "$PWD_" > "$M2/sessions/b.md"
sleep 2.3
ESPERADO=$(sin_cache "$M2")
chk "referencia sin cache: 4 hallazgos" "1" "$(printf '%s' "$ESPERADO" | grep -c 'secrets_found=4')"
completo "$M2" >/dev/null     # llena la cache
VALIDA=$(cat "$C2")
chk "con cache llena sale lo mismo" "$ESPERADO" "$(completo "$M2")"
probar() {   # probar ETIQUETA : la cache ya esta puesta como se quiere probar
  chk "$1: misma salida y rc 0" "$ESPERADO" "$(completo "$M2")"
  chk "$1: la cache queda valida otra vez" "ok" "$(json_ok "$C2")"
}
head -c 40 <<<"$VALIDA" > "$C2";                                         probar "truncada"
: > "$C2";                                                               probar "vacia"
head -c 3000 /dev/urandom > "$C2";                                       probar "bytes al azar"
printf '[]' > "$C2";                                                     probar "JSON de otro tipo"
printf '{"v":1}' > "$C2";                                                probar "sin claves"
printf '{"v":"x","m":"y","limpios":5}' > "$C2";                          probar "limpios no es un dict"
python3 -c 'print("["*100000)' > "$C2";                                  probar "anidada hasta desbordar"
printf '%s' "$VALIDA" | sed 's/"v":"[0-9a-f]*"/"v":"de-otra-version"/' > "$C2"; probar "de otra version"
printf '%s' "$VALIDA" | sed 's|"m":"[^"]*"|"m":"/otra/memoria"|' > "$C2"; probar "de otra memoria"
rm -f "$C2"; mkdir "$C2";                                                chk "la ruta de cache es una carpeta: misma salida y rc 0" "$ESPERADO" "$(completo "$M2")"
chk "y no deja temporales" "0" "$(ls -A "$(estado_de "$M2")" | grep -c 'tmp')"
rmdir "$C2"

echo "== control: con la firma valida la cache SI se usa (si no, lo de arriba no prueba nada) =="
completo "$M2" >/dev/null
VAL=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["v"])' "$C2")
MEM=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["m"])' "$C2")
fabricar() {   # fabricar V M: cache que da por limpio el archivo con secreto a.md, con su firma real
  python3 - "$C2" "$M2/sessions/a.md" "$M2" "$1" "$2" <<'PY'
import json, os, sys
ruta, arch, mem, v, m = sys.argv[1:6]
st = os.stat(arch)
rel = os.path.relpath(arch, mem)
json.dump({"v": v, "m": m, "limpios": {rel: [st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino]}},
          open(ruta, "w", encoding="utf-8", newline=""))
PY
}
fabricar "$VAL" "$MEM"
chk "firma y memoria validas: la entrada falsa se honra (a.md no se mira, 2 en vez de 4)" "2" "$(cuenta "$M2")"
fabricar "otra-version" "$MEM"
chk "firma de otra version: se ignora y se ve el secreto" "4" "$(cuenta "$M2")"
fabricar "$VAL" "/otra/memoria"
chk "memoria distinta: se ignora y se ve el secreto" "4" "$(cuenta "$M2")"
fabricar "$VAL" "$MEM"
python3 - "$C2" <<'PY'
import json, sys
d = json.load(open(sys.argv[1])); k = next(iter(d["limpios"])); d["limpios"][k][3] += 1   # otro inodo
json.dump(d, open(sys.argv[1], "w", encoding="utf-8", newline=""))
PY
chk "entrada con el inodo cambiado: se ignora y se ve el secreto" "4" "$(cuenta "$M2")"
fabricar "$VAL" "$MEM"
python3 - "$C2" <<'PY'
import json, sys
d = json.load(open(sys.argv[1])); k = next(iter(d["limpios"])); d["limpios"][k][2] += 1   # otro ctime
json.dump(d, open(sys.argv[1], "w", encoding="utf-8", newline=""))
PY
chk "entrada con el ctime_ns cambiado: se ignora y se ve el secreto" "4" "$(cuenta "$M2")"

echo "== THREET_SCAN_CACHE=0: ni lee, ni escribe, ni prefiltra =="
fabricar "$VAL" "$MEM"
CK2=$(cksum < "$C2")
chk "con cache falsa y =0 sale el barrido completo (4)" "4" "$(THREET_SCAN_CACHE=0 python3 "$SS" "$M2" --count)"
chk "=0 no toca la cache" "$CK2" "$(cksum < "$C2")"
chk "=off, =no y =false tambien la apagan" "4 4 4" "$(env THREET_SCAN_CACHE=off python3 "$SS" "$M2" --count) $(env THREET_SCAN_CACHE=no python3 "$SS" "$M2" --count) $(env THREET_SCAN_CACHE=false python3 "$SS" "$M2" --count)"
rm -f "$C2"
THREET_SCAN_CACHE=0 python3 "$SS" "$M2" --count >/dev/null
chk "=0 no crea la cache" "0" "$(ls -A "$(estado_de "$M2")" | grep -c scan-secrets)"
chk "=0 da la misma salida completa que el barrido de siempre" "$ESPERADO" "$(sin_cache "$M2")"
# Sin la variable otra vez: vuelve a funcionar.
python3 "$SS" "$M2" --count >/dev/null
chk "sin la variable la cache vuelve a crearse" "1" "$(ls -A "$(estado_de "$M2")" | grep -c scan-secrets)"

echo "== un patron nuevo, o editado, sin literal declarado cae al barrido completo =="
M3=$(nuevo_proyecto p3)
printf 'Un token raro: ZZTOK_12345678 y nada mas.\n' > "$M3/sessions/zz.md"
sleep 2.3
chk "con el script de verdad, ZZTOK no es un secreto y la cache lo guarda limpio" "0" "$(cuenta "$M3")"
chk "(zz.md quedo cacheado como limpio)" "1" "$(claves "$(cache_de "$M3")" | grep -c '^sessions/zz.md$')"
CP="$T/copia-bin"; mkdir -p "$CP"
python3 - "$SS" "$CP/scan-secrets.py" <<'PY'
import sys
s = open(sys.argv[1], encoding="utf-8", newline="").read()
viejo = '    ("Generic credential",\n'
assert s.count(viejo) == 1
s = s.replace(viejo, '    ("Token de prueba", r"\\bZZTOK_[0-9]{8}\\b", None),\n' + viejo)
open(sys.argv[2], "w", encoding="utf-8", newline="").write(s)
PY
chk "la copia con el patron nuevo (misma cache llena del otro script): lo encuentra" "1" "$(python3 "$CP/scan-secrets.py" "$M3" --count)"
chk "y con la cache nueva propia tambien (el prefiltro no lo deja sin mirar)" "1" "$(python3 "$CP/scan-secrets.py" "$M3" --count)"
chk "el script original sigue sin verlo (control)" "0" "$(cuenta "$M3")"
# Editar un patron existente: pierde su literal y el prefiltro se apaga entero.
python3 - "$SS" "$CP/scan-secrets.py" <<'PY'
import sys
s = open(sys.argv[1], encoding="utf-8", newline="").read()
viejo = 'r"\\bAKIA[0-9A-Z]{16}\\b", None),'
assert s.count(viejo) == 1
s = s.replace(viejo, 'r"\\bAKIA[0-9A-Z]{15,16}\\b", None),')
open(sys.argv[2], "w", encoding="utf-8", newline="").write(s)
PY
PF=$(python3 - "$CP/scan-secrets.py" <<'PY'
import importlib.util, sys
sp = importlib.util.spec_from_file_location("ss", sys.argv[1]); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
print(m._PREFILTRO_COMPLETO, m.puede_tener("texto sin nada"))
PY
)
chk "patron editado: el prefiltro queda incompleto y dice siempre que si" "False True" "$PF"

echo "== cambiar el script invalida la cache entera (la firma incluye el codigo) =="
M4=$(nuevo_proyecto p4); printf 'Dato: ZZTOK_87654321\n' > "$M4/sessions/zz.md"; sleep 2.3
python3 "$SS" "$M4" --count >/dev/null
chk "script original: 0 y zz.md cacheado" "1" "$(claves "$(cache_de "$M4")" | grep -c zz.md)"
python3 - "$SS" "$CP/scan-secrets.py" <<'PY'
import sys
s = open(sys.argv[1], encoding="utf-8", newline="").read()
# Un patron nuevo CON su literal declarado: el prefiltro lo conoce, asi que solo la firma lo salva.
viejo2 = '    ("Generic credential",\n'
s = s.replace(viejo2, '    ("Token de prueba", r"\\bZZTOK_[0-9]{8}\\b", None),\n' + viejo2)
s = s.replace('_LITERALES = {\n', '_LITERALES = {\n    r"\\bZZTOK_[0-9]{8}\\b": ("ZZTOK_",),\n')
open(sys.argv[2], "w", encoding="utf-8", newline="").write(s)
PY
chk "script con un patron mas (y su literal): ve el archivo que la cache vieja daba por limpio" "1" "$(python3 "$CP/scan-secrets.py" "$M4" --count)"

echo "== 6 corridas a la vez sobre la misma memoria =="
M5=$(nuevo_proyecto p5); C5=$(cache_de "$M5")
printf 'Con secreto: %s\n' "$AWS" > "$M5/sessions/a.md"
sleep 2.3
for i in 1 2 3 4 5 6; do ( python3 "$SS" "$M5" --count > "$T/par$i.out" 2>"$T/par$i.err"; echo $? > "$T/par$i.rc" ) & done
wait
OKS=0; for i in 1 2 3 4 5 6; do [ "$(cat "$T/par$i.out")" = "1" ] && [ "$(cat "$T/par$i.rc")" = "0" ] && [ ! -s "$T/par$i.err" ] && OKS=$((OKS+1)); done
chk "las 6 dieron 1, rc 0 y sin stderr" "6" "$OKS"
chk "la cache quedo valida y sin temporales" "ok 0" "$(json_ok "$C5") $(ls -A "$(estado_de "$M5")" | grep -c tmp)"
chk "y una pasada despues da lo mismo" "1" "$(cuenta "$M5")"

echo "== directorio de estado sin permiso de escritura: corre igual =="
if [ "$(id -u)" = "0" ]; then
  echo "  SKIP carpeta de estado de solo lectura (corriendo como root: chmod no impide escribir)"
else
  M6=$(nuevo_proyecto p6); printf 'Con secreto: %s\n' "$AWS" > "$M6/sessions/a.md"; sleep 2.3
  chmod 555 "$(estado_de "$M6")"
  OUT6=$(python3 "$SS" "$M6" 2>&1); RC6=$?
  chmod 755 "$(estado_de "$M6")"
  chk "sin permiso: rc 0 y el hallazgo sale" "0 1" "$RC6 $(printf '%s' "$OUT6" | grep -c 'secrets_found=1')"
fi

fi

echo "== el prefiltro: cada patron tiene un literal necesario correcto =="
PROOF=$(python3 - "$SS" <<'PY'
import importlib.util, itertools, random, re, sys
try:
    import re._parser as sp
except ImportError:                      # Python < 3.11
    import sre_parse as sp
sps = importlib.util.spec_from_file_location("ss", sys.argv[1]); ss = importlib.util.module_from_spec(sps); sps.loader.exec_module(ss)

CAT = {"CATEGORY_DIGIT": "0", "CATEGORY_SPACE": " ", "CATEGORY_WORD": "a"}
def miembros(av):
    out = []
    for op, a in av:
        n = str(op)
        if n == "LITERAL": out.append(chr(a))
        elif n == "RANGE": out += [chr(a[0]), chr(a[1])]
        elif n == "CATEGORY": out.append(CAT.get(str(a), "a"))
        else: raise ValueError("clase no soportada: " + n)
    vistos = []
    for c in out:
        if c not in vistos: vistos.append(c)
    return vistos[:6]
def expandir(sub):
    """Coincidencias minimas de un patron: cada rama, cada letra de [..] pequenas, repeticiones en su minimo y minimo+1."""
    partes = []
    for op, av in sub:
        n = str(op)
        if n == "LITERAL": partes.append([chr(av)])
        elif n == "AT": partes.append([""])
        elif n == "ANY": partes.append(["a"])
        elif n == "IN": partes.append(miembros(av))
        elif n == "BRANCH": partes.append(sorted({s for rama in av[1] for s in expandir(rama)}))
        elif n == "SUBPATTERN": partes.append(expandir(av[-1]))
        elif n in ("MAX_REPEAT", "MIN_REPEAT"):
            lo, hi, interior = av
            base = expandir(interior)
            cuentas = sorted({lo, min(lo + 1, hi)})
            partes.append(sorted({s * k for s in base for k in cuentas}))
        else: raise ValueError("operacion no soportada: " + n)
    return ["".join(c) for c in itertools.product(*partes)]

fallas = {}
def falla(label, msg):
    fallas.setdefault(label, []).append(msg)

print("PATRONES", len(ss.PATTERNS))
print("COMPLETO", ss._PREFILTRO_COMPLETO)
rnd = random.Random(7)
raros = list(ss._RAROS.pattern.strip("[]"))

for label, rx, grp in ss.PATTERNS:
    lits = ss._LITERALES.get(rx.pattern)
    if not lits:
        falla(label, "sin literal declarado")
        continue
    ignorar = bool(rx.flags & re.IGNORECASE)
    def tiene_su_literal(s):                       # SOLO los literales de este patron
        t = s.lower() if ignorar else s
        return any((l.lower() if ignorar else l) in t for l in lits)
    mins = expandir(sp.parse(rx.pattern))
    n = 0
    for s in mins:
        if not rx.search(s):
            falla(label, "el generador produjo algo que el patron no empareja: %r" % s); continue
        n += 1
        if not tiene_su_literal(s): falla(label, "coincidencia sin ningun literal declarado: %r" % s)
        if not ss.puede_tener(s): falla(label, "puede_tener dice que no a una coincidencia: %r" % s)
        if not ss.puede_tener("linea previa\n" + s + "\nlinea siguiente"): falla(label, "falla dentro de un texto mayor: %r" % s)
    if ignorar:
        # Mayusculas, minusculas, alternadas y los 4 caracteres Unicode que IGNORECASE empareja con ASCII.
        muestra = rnd.sample(mins, min(len(mins), 400))
        for s in muestra:
            vs = {s.upper(), s.lower(), s.swapcase()}
            for i, c in enumerate(s):
                if c.isascii() and c.isalpha():
                    for r in raros:
                        v = s[:i] + r + s[i + 1:]
                        if rx.search(v): vs.add(v)
            for v in vs:
                if not rx.search(v): continue
                n += 1
                if not ss.puede_tener(v): falla(label, "puede_tener dice que no a %r" % v)
    print("N", label, n)
    if n == 0: falla(label, "no se probo ninguna coincidencia")
    # El literal declarado no puede estar vacio ni ser un solo caracter comun: no filtraria nada.
    if any(len(l) < 2 for l in lits): falla(label, "literal demasiado corto")

# Todo Unicode: los caracteres que casan (IGNORECASE) con una letra ASCII de los literales tienen que estar en _RAROS.
letras = sorted({c for l in ss._LIT_MINUS for c in l})
equiv = set()
filtro = re.compile("[" + re.escape("".join(letras)) + "]", re.IGNORECASE)
for cp in range(0x80, 0x110000):
    ch = chr(cp)
    if filtro.fullmatch(ch):
        for l in letras:
            if re.compile(re.escape(l), re.IGNORECASE).fullmatch(ch):
                equiv.add(ch); break
print("EQUIV", " ".join("U+%04X" % ord(c) for c in sorted(equiv)))
faltan = [c for c in equiv if not ss._RAROS.search(c)]
print("EQUIV_FALTAN", len(faltan))
# Y cada uno, puesto dentro de una palabra clave real, la hace emparejar y el prefiltro la deja pasar.
casos = 0
generico = [p[1] for p in ss.PATTERNS if p[1].flags & re.IGNORECASE][0]
for c in sorted(equiv):
    for base in ("password: Zx9Qm2Lp7Rt4Vb8Nc3Kd6Hf1", "api_key = Zx9Qm2Lp7Rt4Vb8Nc3Kd6Hf1", "secret: Zx9Qm2Lp7Rt4Vb8Nc3Kd6Hf1", "bearer Zx9Qm2Lp7Rt4Vb8Nc3Kd6Hf1",
             "passwd=Zx9Qm2Lp7Rt4Vb8Nc3Kd6Hf1", "access_token: Zx9Qm2Lp7Rt4Vb8Nc3Kd6Hf1", "auth-token = Zx9Qm2Lp7Rt4Vb8Nc3Kd6Hf1",
             "client_secret: Zx9Qm2Lp7Rt4Vb8Nc3Kd6Hf1", "apikey: Zx9Qm2Lp7Rt4Vb8Nc3Kd6Hf1", "secret_key: Zx9Qm2Lp7Rt4Vb8Nc3Kd6Hf1"):
        for i, b in enumerate(base[:14]):
            if re.compile(re.escape(b), re.IGNORECASE).fullmatch(c):
                v = base[:i] + c + base[i + 1:]
                if generico.search(v):
                    casos += 1
                    if not ss.puede_tener(v): falla("Unicode", "puede_tener dice que no a %r" % v)
print("UNICODE_CASOS", casos)
if casos == 0: falla("Unicode", "no se probo ningun caso Unicode")

# El prefiltro filtra de verdad (si siempre dijera que si, no serviria de nada) y el interruptor del patron nuevo.
print("FILTRA", ss.puede_tener("Texto normal de una sesion, con acentos: canción, ñandú y numeros 1234567890."))
print("FILTRA_ACENTOS", ss.puede_tener("ñandú árbol canción"))
print("RARO_PASA", ss.puede_tener("İstanbul"))
ss.PATTERNS.append(("nuevo", re.compile(r"\bQQQ_[0-9]{8}\b"), None))
ss._LIT_EXACTOS, ss._LIT_MINUS, ss._PREFILTRO_COMPLETO = ss._preparar_literales()
print("NUEVO_COMPLETO", ss._PREFILTRO_COMPLETO, ss.puede_tener("nada que ver"))
for k, v in sorted(fallas.items()):
    print("FALLAS", k, len(v), "|", v[0][:150])
print("FIN")
PY
)
printf '%s\n' "$PROOF" | grep -E '^(PATRONES|COMPLETO|EQUIV|EQUIV_FALTAN|UNICODE_CASOS|FILTRA|NUEVO_COMPLETO|FALLAS)' | sed 's/^/    /'
chk "la prueba del prefiltro corrio entera" "1" "$(printf '%s\n' "$PROOF" | grep -c '^FIN$')"
chk "11 patrones, todos con literal declarado" "PATRONES 11 COMPLETO True" "$(printf '%s\n' "$PROOF" | grep -E '^(PATRONES|COMPLETO)' | tr '\n' ' ' | sed 's/ $//')"
printf '%s\n' "$PROOF" | grep '^N ' > "$T/n.txt"
python3 - "$SS" > "$T/labels.txt" <<'PY'
import importlib.util, sys
sps = importlib.util.spec_from_file_location("ss", sys.argv[1]); ss = importlib.util.module_from_spec(sps); sps.loader.exec_module(ss)
for label, _, _ in ss.PATTERNS: print(label)
PY
while IFS= read -r LBL; do
  F=$(printf '%s\n' "$PROOF" | grep -c "^FALLAS $LBL ")
  chk "literal necesario: $LBL" "0" "$F"
done < "$T/labels.txt"
chk "todo Unicode: los caracteres que IGNORECASE empareja con ASCII ya estan en _RAROS" "0" "$(printf '%s\n' "$PROOF" | grep '^EQUIV_FALTAN' | cut -d' ' -f2)"
chk "los casos Unicode del prefiltro" "0" "$(printf '%s\n' "$PROOF" | grep -c '^FALLAS Unicode')"
chk "el prefiltro filtra: texto normal da False" "FILTRA False" "$(printf '%s\n' "$PROOF" | grep '^FILTRA ')"
chk "el prefiltro filtra: acentos comunes dan False" "FILTRA_ACENTOS False" "$(printf '%s\n' "$PROOF" | grep '^FILTRA_ACENTOS')"
chk "pero un caracter raro (la I con punto) lo deja pasar" "RARO_PASA True" "$(printf '%s\n' "$PROOF" | grep '^RARO_PASA')"
chk "un patron nuevo sin literal: prefiltro incompleto y dice que si a todo" "NUEVO_COMPLETO False True" "$(printf '%s\n' "$PROOF" | grep '^NUEVO_COMPLETO')"

echo "== la cache se declara bien: toda escritura con newline=, y la linea sella-huellas =="
chk "sella-huellas declarado" "1" "$(grep -c '^# sella-huellas: si' "$SS")"
chk "ninguna escritura de texto sin newline=" "0" "$(python3 - "$SS" <<'PY'
import ast, sys
t = ast.parse(open(sys.argv[1], encoding="utf-8").read()); malas = 0
for n in ast.walk(t):
    if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "open":
        modo = None
        if len(n.args) > 1 and isinstance(n.args[1], ast.Constant): modo = n.args[1].value
        for k in n.keywords:
            if k.arg == "mode" and isinstance(k.value, ast.Constant): modo = k.value.value
        if modo and any(c in str(modo) for c in "wax") and "b" not in str(modo) and not any(k.arg == "newline" for k in n.keywords):
            malas += 1
print(malas)
PY
)"

echo
echo "== resumen: $pass ok, $fail fallas =="
[ "$fail" -eq 0 ]
