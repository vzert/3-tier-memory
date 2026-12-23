#!/bin/bash
# Prueba de la cache incremental de bin/build-recall-index.py (2.133.0, F2c del plan de rendimiento).
#
# La cache solo es correcta si el indice sale IGUAL byte a byte que sin ella. Cada caso construye el
# indice con la cache y lo compara con el de THREET_RECALL_CACHE=0 sobre la MISMA memoria. Una cache
# envenenada a mano (texto falso con la clave correcta) prueba cuando se usa y cuando se descarta:
# si el veneno sale en el indice, la cache se uso.
#
# sella-huellas: no (trabaja sobre memorias temporales)
set -u
BIN="$(cd "$(dirname "$0")" && pwd)"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
export HOME="$T/home"; mkdir -p "$HOME"
pass=0; fail=0
chk() { if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "  ok  $1"; else fail=$((fail+1)); echo "  FALLA $1: esperaba '$2', salio '$3'"; fi; }

M="$T/proj/memory"; mkdir -p "$M/sessions" "$M/learnings" "$M/pendientes"
cat > "$M/_pendientes.md" <<'EOF'
---
type: index
---
# Pendientes

## Media prioridad

- [ ] Revisar el compactador del journal — _creado: 2026-12-01_ — _id: p-0000000001_
- [ ] Regla gemela con marca <!-- disparadores: frases=palabra gemela unica -->  — _creado: 2026-12-01_ — _id: p-0000000002_
EOF
cat > "$M/_learnings.md" <<'EOF'
---
type: index
---
# Learnings Index

## Quick Reference

1. **Regla corta** — algo
EOF
cat > "$M/learnings/tema-a.md" <<'EOF'
---
type: learning
importance: 7
---
# Tema A

1. **Primera regla del tema** — el compactador escribe los indices
2. Regla gemela con marca <!-- disparadores: frases=palabra gemela unica -->
EOF
cat > "$M/learnings/tema-b.md" <<'EOF'
---
type: learning
---
# Tema B

1. **Regla del tema b** — recall reconstruye el indice tras cada checkpoint
EOF
for i in 1 2 3; do
  cat > "$M/sessions/2026-12-0$i-ficha-$i.md" <<EOF
---
type: session
importance: 5
---
# Ficha numero $i

## Contexto
Texto de contexto de la ficha $i sobre journal y compactador.

## Cambios
- nada
EOF
done
atrasar() {   # la cache no guarda lo tocado hace menos de 2 s (mtime O ctime: utime tambien mueve el ctime)
  sleep 2.1
}
OUT="$T/estado"; mkdir -p "$OUT"
construir() {   # $1 = sufijo; con cache (por defecto) o THREET_RECALL_CACHE=0 si $2=sin
  if [ "${2:-}" = sin ]; then
    THREET_RECALL_CACHE=0 python3 "$BIN/build-recall-index.py" "$M" "$OUT/sin-$1.jsonl" "$OUT/sin-$1.accion.json" >/dev/null 2>"$OUT/err"
  else
    python3 "$BIN/build-recall-index.py" "$M" "$OUT/idx.jsonl" "$OUT/accion.json" >/dev/null 2>"$OUT/err"
  fi
}
igual() {   # $1 = sufijo -> "igual" si el indice con cache = el de sin cache, y el de accion tambien
  construir "$1" sin
  if cmp -s "$OUT/idx.jsonl" "$OUT/sin-$1.jsonl" && cmp -s "$OUT/accion.json" "$OUT/sin-$1.accion.json"; then echo igual; else echo distinto; fi
}
CACHE="$OUT/idx.jsonl.cache.json"
envenenar() {   # pone VENENO como texto de ficha-$1 en la cache, con su clave intacta
  python3 - "$CACHE" "$1" <<'PY'
import json, sys
p, n = sys.argv[1], sys.argv[2]
d = json.load(open(p, encoding="utf-8"))
k = [x for x in d["s"] if x.endswith("ficha-%s.md" % n)][0]
d["s"][k][4] = "Ficha VENENO. veneno"
json.dump(d, open(p, "w", encoding="utf-8"))
PY
}
tiene_veneno() { grep -c VENENO "$OUT/idx.jsonl" 2>/dev/null || true; }

echo "== indice igual con y sin cache =="
atrasar
construir; chk "primera pasada (cache vacia): igual" igual "$(igual a)"
chk "y deja la cache junto al indice" 1 "$([ -f "$CACHE" ] && echo 1 || echo 0)"
construir; chk "segunda pasada (cache llena): igual" igual "$(igual b)"
python3 -c "import sys;p=sys.argv[1];s=open(p).read();open(p,'w').write(s.replace('## Cambios','Mas contexto nuevo con palabras distintas.\n\n## Cambios'))" "$M/sessions/2026-12-01-ficha-1.md"; atrasar
construir; chk "ficha con texto agregado: igual" igual "$(igual c)"
chk "y el texto nuevo de la ficha llega al indice" 1 "$(grep -c 'palabras distintas' "$OUT/idx.jsonl")"
printf -- '3. **Regla nueva del tema b** — otra\n' >> "$M/learnings/tema-b.md"; atrasar
construir; chk "topic con regla agregada: igual" igual "$(igual d)"
printf -- '- [ ] Pendiente nuevo — _creado: 2026-12-02_ — _id: p-0000000003_\n' >> "$M/_pendientes.md"; atrasar
construir; chk "pendiente agregado: igual" igual "$(igual e)"

echo "== edicion en sitio: mismo tamano, mismo inodo, mtime restaurado (solo ctime la delata) =="
en_sitio() {   # $1 archivo, $2 viejo, $3 nuevo (misma longitud)
  python3 - "$1" "$2" "$3" <<'PY'
import os, sys
p, a, b = sys.argv[1], sys.argv[2].encode(), sys.argv[3].encode()
assert len(a) == len(b)
st = os.stat(p); s = open(p, "rb").read(); assert s.count(a) == 1
open(p, "r+b").write(s.replace(a, b))
os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
PY
}
construir
sleep 2.2   # que el ctime nuevo de abajo no caiga en el mismo tic que el de la pasada anterior
en_sitio "$M/sessions/2026-12-02-ficha-2.md" "journal y compactador" "journal y compactadxr"
en_sitio "$M/learnings/tema-a.md" "escribe los indices" "escribe los indicex"
construir; chk "ficha y topic editados en sitio: igual" igual "$(igual f)"
chk "y el cambio de la ficha llega al indice" 1 "$(grep -c compactadxr "$OUT/idx.jsonl")"
chk "y el del topic tambien" 1 "$(grep -c indicex "$OUT/idx.jsonl")"

echo "== misma frase como regla y como texto normal: la marca de regla es parte de la clave =="
chk "la regla gemela sale sin su marca y el pendiente con ella" igual "$(igual g)"

echo "== cuando se usa la cache y cuando se descarta =="
atrasar; construir; construir
envenenar 3; construir
# En Windows no hay capas por archivo (st_ctime es la fecha de creacion): el veneno no puede salir.
NT=$(python3 -c "import os;print(1 if os.name == 'nt' else 0)")
if [ "$NT" = 1 ]; then echo "  SKIP veneno con la clave correcta: la cache se usa: Windows no cachea por archivo"
else chk "veneno con la clave correcta: la cache se usa" 1 "$(tiene_veneno)"; fi
envenenar 3; THREET_RECALL_CACHE=0 python3 "$BIN/build-recall-index.py" "$M" "$OUT/idx.jsonl" "$OUT/accion.json" >/dev/null 2>&1
chk "THREET_RECALL_CACHE=0: la cache no se usa" 0 "$(tiene_veneno)"
for v in off no false; do
  envenenar 3; THREET_RECALL_CACHE=$v python3 "$BIN/build-recall-index.py" "$M" "$OUT/idx.jsonl" "$OUT/accion.json" >/dev/null 2>&1
  chk "THREET_RECALL_CACHE=$v tambien la apaga" 0 "$(tiene_veneno)"
done
B2="$T/bin2"; cp -R "$BIN" "$B2"
construir; envenenar 3
printf '\n# cambio de codigo\n' >> "$B2/learning_marks.py"
python3 "$B2/build-recall-index.py" "$M" "$OUT/idx.jsonl" "$OUT/accion.json" >/dev/null 2>&1
chk "codigo cambiado (learning_marks.py): la cache no se usa" 0 "$(tiene_veneno)"
construir; envenenar 3
printf '\n# cambio de codigo\n' >> "$B2/recall_rank.py"
python3 "$B2/build-recall-index.py" "$M" "$OUT/idx.jsonl" "$OUT/accion.json" >/dev/null 2>&1
chk "codigo cambiado (recall_rank.py): la cache no se usa" 0 "$(tiene_veneno)"
construir; envenenar 3
# Un enlace: mismos archivos (mismos inodos, la clave casa), otra ruta de memoria. Una COPIA no
# probaria la guarda: sus inodos ya son otros y la clave sola la rechaza.
mkdir -p "$T/otra"; ln -s "$M" "$T/otra/memory"
python3 "$BIN/build-recall-index.py" "$T/otra/memory" "$OUT/idx.jsonl" "$OUT/accion.json" >/dev/null 2>&1
chk "otra memoria con el mismo indice: la cache no se usa" 0 "$(tiene_veneno)"
printf 'esto no es json' > "$CACHE"; construir
chk "cache ilegible: el indice sale igual" igual "$(igual h)"
chk "y sin escribir nada en stderr" "" "$(cat "$OUT/err")"

echo "== lo tocado hace menos de 2 s no se guarda =="
atrasar; construir
printf -- '\nRecien escrito.\n' >> "$M/sessions/2026-12-03-ficha-3.md"
construir
chk "la ficha recien tocada no entra en la cache" 0 "$(python3 -c "import json,sys;d=json.load(open(sys.argv[1]));print(sum(1 for k in d['s'] if k.endswith('ficha-3.md')))" "$CACHE")"
[ "$NT" = 1 ] && echo "  SKIP las otras si: Windows no cachea por archivo" || chk "las otras si" 2 "$(python3 -c "import json,sys;d=json.load(open(sys.argv[1]));print(len(d['s']))" "$CACHE")"
chk "y el indice sale igual" igual "$(igual i)"

echo
echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
