#!/usr/bin/env bash
# Falla si un fichero trackeado del repo nombra un proyecto privado del usuario (p-77b0a5fc34).
#
# El repo es publico. Una entrada del CHANGELOG, un comentario o un fixture que nombra una
# instalacion real queda publicado; despues solo se puede borrar del arbol, no del historial.
#
# La lista de nombres NO va en el repo (seria publicarlos): se lee de NOMBRES_PRIVADOS o, si no
# esta, de $XDG_CONFIG_HOME/3-tier-memory/nombres-privados.txt (sin XDG_CONFIG_HOME, la carpeta
# .config de la cuenta). Un nombre por linea; `#` y lineas vacias
# se ignoran; sin distinguir mayusculas; casa el nombre tambien dentro de otra palabra (`_nombre_`,
# `nombre-c3`), asi que un nombre corto puede dar falsos positivos. Sin lista, la prueba sale SKIP.
#
# Antes de buscar en el repo comprueba que la busqueda funciona: planta el primer nombre en un
# fichero temporal y exige encontrarlo. Si no lo encuentra, falla (un buscador roto no da verde).
set -u
RAIZ=$(cd "$(dirname "$0")/.." && pwd)
CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}"
LISTA="${NOMBRES_PRIVADOS:-$CONFIG/3-tier-memory/nombres-privados.txt}"

if [ ! -s "$LISTA" ]; then
  echo 'SKIP: sin lista de nombres privados (NOMBRES_PRIVADOS o $XDG_CONFIG_HOME/3-tier-memory/nombres-privados.txt)'
  exit 0
fi
case "$(cd "$(dirname "$LISTA")" && pwd)/" in
  "$RAIZ"/*) echo "FALLA: la lista esta dentro del repo ($LISTA); va fuera, o se publica"; echo "pass=0 fail=1"; exit 1 ;;
esac

TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
grep -v -E '^[[:space:]]*(#|$)' "$LISTA" | sed 's/[[:space:]]*$//' > "$TMP/nombres"
if [ ! -s "$TMP/nombres" ]; then
  echo "SKIP: la lista de nombres privados no tiene ningun nombre"
  exit 0
fi

pass=0; fail=0
buscar() {   # $@ = ficheros; imprime fichero:linea de cada coincidencia
  grep -n -I -i -F -f "$TMP/nombres" -- "$@" 2>/dev/null
}

# 1. La busqueda encuentra un nombre plantado (si no, el resto no prueba nada).
primero=$(head -1 "$TMP/nombres")
printf 'texto de relleno\nvisto en _%s_, caso real\n' "$primero" > "$TMP/plantado.md"
if [ "$(buscar "$TMP/plantado.md" | wc -l | tr -d ' ')" = 1 ]; then
  pass=$((pass + 1))
else
  echo "FALLA: la busqueda no encuentra un nombre plantado; el buscador esta roto"
  fail=$((fail + 1))
fi

# 2. Ningun fichero trackeado nombra un proyecto privado.
cd "$RAIZ" || exit 1
git ls-files -z | xargs -0 grep -n -I -i -F -f "$TMP/nombres" -- > "$TMP/hallados" 2>/dev/null
n=$(wc -l < "$TMP/hallados" | tr -d ' ')
if [ "$n" = 0 ]; then
  pass=$((pass + 1))
else
  echo "FALLA: $n linea(s) de ficheros trackeados nombran un proyecto privado:"
  cut -c1-160 "$TMP/hallados" | sed 's/^/  /'
  fail=$((fail + 1))
fi

echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
