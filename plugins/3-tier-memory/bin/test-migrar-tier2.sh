#!/bin/bash
# Prueba de migrar-tier2.py (p-206fd62e68, propuesta f): mueve a Tier 3 el texto largo YA escrito
# en _pendientes.md, _learnings.md y _research-index.md sin perder detalle.
#
#  1. Dry-run: lista cada linea larga con su estado y destino, y no escribe nada (huella de todo
#     memory/ igual antes y despues).
#  2. --apply con eventos sin compactar: se niega y no escribe.
#  3. --apply: los tres indices quedan sin lineas largas salvo las no-migrables listadas; cada texto
#     largo (normalizado) esta en su destino Tier 3; ids intactos; repair-dualwrite sin quejas.
#  4. Sub-vinetas (dos niveles) y prosa tras los metadatos van al detalle del pendiente padre.
#  5. Respaldo en .journal/migrar-tier2/; un segundo --apply no cambia nada.
#  6. El journal sigue funcionando: update conserva el detalle, resolve cierra la fila, learning.add
#     numera bien con la seccion movida al final del topic.
#  7. Un pendiente sin _id deja de ser no-migrable tras pendiente.adopt.
#  8. --aviso (2.68.0): cuenta lo movible sin escribir, calla tras migrar y con lo que no se podra
#     mover sin intervenir (sin _id, sin destino), sale 0 sin memoria; session-start.sh lleva la
#     linea MIGRAR-TIER2 a los dos canales y no en Paperclip.
# 10. Una linea de _learnings.md sin enlace (2.78.0): el dry-run imprime la orden learning.patch
#     que se lo pone; el emisor la acepta, tras compactar la linea se migra y nada queda fuera de
#     banda (sin --reseal).
# 11. El destino de una linea de _learnings.md es su enlace propio `- [T](learnings/x.md)`; si no
#     lo trae, el [[...]] final en una lista y el primero en una fila de tabla (2.109.0).
# 12. Parrafos de secciones fechadas, filas de tabla sin enlace y --destinos (2.110.0): una tabla sin
#     fila |---| no pega su primera fila como etiqueta; el TSV se arma con lo que imprime el
#     dry-run; errores del TSV salen 2 sin escribir; la segunda pasada queda en 0. (La 9 comprueba
#     que una tabla CON |---| sigue llevando la etiqueta de su columna.)
# 13. Los bloques de Step 0, 1 y 3 de /migrar-tier2-3t, ejecutados tal cual: borran una lista
#     vieja, pasan --destinos y aplican.
#
# Uso: test-migrar-tier2.sh (exit 0 = todo verde). Resumen final: "pass=N fail=M".
set -u
BIN="$(cd "$(dirname "$0")" && pwd)"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
pass=0; fail=0
chk() { if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "  ok  $1"; else fail=$((fail+1)); echo "  FALLA $1: esperaba '$2', salio '$3'"; fi; }
unset CLAUDE_CODE_SESSION_ID CLAUDE_PROJECT_DIR

M="$T/m"; mkdir -p "$M/pendientes" "$M/learnings" "$M/research"
emit() { python3 "$BIN/journal-emit.py" --memory-dir "$M" "$@"; }
compact() { python3 "$BIN/journal-compact.py" --memory-dir "$M" --quiet >/dev/null 2>&1; }
migrar() { python3 "$BIN/migrar-tier2.py" "$M" "$@"; }
# sha256 por Python: el Git Bash del runner windows-latest no trae `shasum` (corrida
# 40520030467), y ahi las dos llamadas daban "" y un
# "no escribe nada" pasaba comparando vacio con vacio.
huella() { python3 - "$M" <<'EOF'
import hashlib, os, sys
h = hashlib.sha256()
for raiz, dirs, ficheros in os.walk(sys.argv[1]):
    dirs[:] = sorted(d for d in dirs if d != ".journal")
    for f in sorted(ficheros):
        p = os.path.join(raiz, f)
        h.update(os.path.relpath(p, sys.argv[1]).replace(os.sep, "/").encode() + b"\0")
        h.update(open(p, "rb").read())
print(h.hexdigest())
EOF
}
largas() { python3 "$BIN/print-tier2-tamano.py" "$M" | grep "^$1 " | sed 's/.*largas=\([0-9]*\).*/\1/'; }
fila() { cat "$M"/pendientes/*.md | grep -- "_id: $1_"; }
linea() { grep -- "_id: $1_" "$M/_pendientes.md"; }
largo() { python3 -c "import sys; print(sys.argv[1] + ' ' + ' '.join('palabra%d' % i for i in range(int(sys.argv[2]))) + ' FIN-' + sys.argv[1])" "$@"; }
ORI="[[sessions/2026-10-27-x]]"

printf -- '---\ntype: index\n---\n# Pendientes\n\n## Alta prioridad\n\n## Media prioridad\n\n## Baja prioridad\n' > "$M/_pendientes.md"
# P1: nacio por journal sin --titulo (como todo lo anterior a 2.63.47): linea larga y fila mensual.
P1_TXT="Pendiente uno con | barra y — raya $(largo P1 140)"
P1=$(emit --type pendiente.add --text "$P1_TXT" --prioridad Alta --origen "$ORI" 2>/dev/null)
P_CORTO=$(emit --type pendiente.add --text "Pendiente corto" --prioridad Alta --origen "$ORI" 2>/dev/null)
compact
# Sub-vinetas de P1 (primer y segundo nivel), escritas a mano como en los proyectos medidos.
SUB1=$(largo SUB1 130); SUB2=$(largo SUB2 130)
python3 - "$M/_pendientes.md" "$P1" "$SUB1" "$SUB2" <<'EOF'
import sys
p, pid, s1, s2 = sys.argv[1:]
L = open(p, encoding="utf-8").read().split("\n")
i = next(k for k, l in enumerate(L) if f"_id: {pid}_" in l)
L[i + 1:i + 1] = [f"  - {s1}", f"    - {s2}"]
open(p, "w", encoding="utf-8").write("\n".join(L))
EOF
# P2: a mano, con id y _creado pero SIN fila mensual, y con prosa DESPUES de los metadatos.
P2=p-00000000a2; PROSA=$(largo PROSA 120)
P2_TXT=$(largo P2 60)
# P3: sin _id (no-migrable hasta pendiente.adopt).
P3_TXT=$(largo P3 140)
python3 - "$M/_pendientes.md" "$P2" "$P2_TXT" "$PROSA" "$P3_TXT" <<'EOF'
import sys
p, pid, t2, prosa, t3 = sys.argv[1:]
s = open(p, encoding="utf-8").read().replace(
    "## Media prioridad\n",
    f"## Media prioridad\n\n- [ ] {t2} — _origen: [[sessions/2026-09-01-y]]_ — _creado: 2026-09-01_"
    f" — _id: {pid}_ **Nota suelta** {prosa} — _revisar: 2026-12-01_\n"
    f"- [ ] {t3} — _origen: [[sessions/2026-09-01-y]]_ — _creado: 2026-09-01_\n")
open(p, "w", encoding="utf-8").write(s)
EOF

# Learnings: fila de Topic Files cuyo fichero YA tiene el texto; QR enlazado a una regla que NO lo
# tiene; QR sin enlace (no-migrable).
TOPIC_TXT="**Regla larga del topic** — $(largo TOPIC 130)"
QR_TXT="**Quick ref larga** — $(largo QR 130)"
QR_SIN=$(largo QRSIN 130)
printf -- '---\ntype: learning\n---\n# Regla A\n\n%s\n' "$TOPIC_TXT" > "$M/learnings/regla-a.md"
printf -- '---\ntype: learning\n---\n# Topic\n\n## Reglas\n\n1. **Regla uno** — corta.\n\n## Related\n\n- [[_learnings]]\n' > "$M/learnings/topic.md"
cat > "$M/_learnings.md" <<EOF
---
type: index
---
# Learnings Index

## Topic Files

| Topic | File | When to consult |
|---|---|---|
| $TOPIC_TXT | [[learnings/regla-a]] | antes de X |
| Topic | [[learnings/topic]] | siempre |

## Quick Reference

1. $QR_TXT <!-- regla: topic#1 -->
2. $QR_SIN
3. **Corta** — nada que mover <!-- regla: topic#1 -->
EOF

# Research: fila con dos celdas largas (una con \| escapado) y fila sin enlace (no-migrable).
RT=$(largo RTEMA 40); RN="paso \| con barra $(largo RNEXT 120)"; RSIN=$(largo RSIN 140)
printf -- '---\ntype: research\n---\n# R1\n\nCuerpo.\n' > "$M/research/r1.md"
cat > "$M/_research-index.md" <<EOF
---
type: index
---
# Research Index

## Active Research

| Tema | Next step | Origen | Archivo |
|---|---|---|---|
| $RT | $RN | [[sessions/2026-10-27-x]] | [[research/r1]] |
| $RSIN | algo | - | (inline) |

## Completed Research

| Tema | Resultado | Archivo |
|---|---|---|
EOF
compact

echo "== 1. dry-run =="
H0=$(huella)
OUT=$(migrar)
echo "$OUT" | sed 's/^/     /' | cut -c1-150
chk "dry-run: no escribe nada" "$H0" "$(huella)"
chk "dry-run: 10 candidatos, 7 migrables" "1" "$(echo "$OUT" | grep -c 'candidatos=10 migrables=7 no_migrables=3 \[dry-run')"
chk "dry-run: P1 se mueve a su mensual" "1" "$(echo "$OUT" | grep -c "_pendientes.md:.* mueve -> pendientes/$(date +%Y-%m).md")"
chk "dry-run: P2 sin fila mensual crea una" "1" "$(echo "$OUT" | grep -c 'mueve -> pendientes/2026-09.md (fila nueva)')"
chk "dry-run: las dos sub-vinetas van a P1" "2" "$(echo "$OUT" | grep -c "vineta de $P1")"
chk "dry-run: P3 sin _id es no-migrable" "1" "$(echo "$OUT" | grep -c 'no-migrable: sin _id')"
chk "dry-run: la fila de Topic Files solo se acorta" "1" "$(echo "$OUT" | grep -c 'acorta (Tier 3 ya lo tiene) -> learnings/regla-a.md')"
chk "dry-run: el QR enlazado se mueve a su topic" "1" "$(echo "$OUT" | grep -c 'mueve -> learnings/topic.md')"
chk "dry-run: QR y research sin enlace son no-migrables" "2" "$(echo "$OUT" | grep -c 'no-migrable: no apunta')"
A=$(migrar --aviso); rc=$?
chk "aviso: rc=0" "0" "$rc"
chk "aviso: cuenta los 7 movibles (no P3 sin _id ni las lineas sin enlace)" "1" "$(echo "$A" | grep -c '^MIGRAR-TIER2: 7 linea(s) de mas de 800 caracteres.*/migrar-tier2-3t')"
chk "aviso: no escribe nada" "$H0" "$(huella)"
chk "aviso: el umbral del texto sigue a --largas" "1" "$(migrar --aviso --largas 900 | grep -c '^MIGRAR-TIER2: .* de mas de 900 caracteres')"

echo "== 2. --apply con eventos sin compactar =="
emit --type pendiente.window --id "$P_CORTO" --revisar 2026-12-31 >/dev/null 2>&1
migrar --apply >/dev/null 2>"$T/err"; rc=$?
chk "se niega (rc=1)" "1" "$rc"
chk "dice que compacte antes" "1" "$(grep -c 'sin compactar' "$T/err")"
chk "no escribe nada" "$H0" "$(huella)"
compact

echo "== 3. --apply =="
OUT=$(migrar --apply 2>&1); rc=$?
echo "$OUT" | tail -1 | sed 's/^/     /'
chk "--apply: rc=0" "0" "$rc"
chk "--apply: 7 aplicados, 0 errores" "1" "$(echo "$OUT" | grep -c 'aplicados=7 errores=0')"
chk "aviso tras --apply: calla (lo que queda no es movible)" "" "$(migrar --aviso)"
chk "_pendientes.md: queda solo la linea larga de P3 (sin _id)" "1" "$(largas _pendientes.md)"
chk "_learnings.md: queda solo el QR sin enlace" "1" "$(largas _learnings.md)"
chk "_research-index.md: queda solo la fila sin enlace" "1" "$(largas _research-index.md)"
chk "P1: mismo id, titulo y _actualizado en Tier 2" "1" "$(linea "$P1" | grep -c "^- \[ \] Pendiente uno .*…  *— _origen: .*_id: ${P1}_ — _actualizado: $(date +%F)_$")"
chk "P1: la fila mensual lleva el detalle entero" "1" "$(fila "$P1" | grep -c "— detalle: Pendiente uno con \\\\| barra y — raya .*FIN-P1 — .*FIN-SUB1 — .*FIN-SUB2 _id: ${P1}_")"
chk "sub-vinetas: quedan con su titulo y sangria" "2" "$(grep -cE '^  (  )?- (SUB1|SUB2) palabra0 .*…$' "$M/_pendientes.md")"
chk "P2: Tier 2 sin la prosa suelta, con todos sus metadatos" "1" "$(linea "$P2" | grep -v PROSA | grep -c "_creado: 2026-09-01_ — _id: ${P2}_ — _revisar: 2026-12-01_ — _actualizado:")"
chk "P2: fila nueva en 2026-09 con texto y prosa" "1" "$(grep -c "FIN-P2 \*\*Nota suelta\*\* PROSA .*FIN-PROSA _id: ${P2}_ | Media | 2026-09-01 | \[\[sessions/2026-09-01-y\]\]" "$M/pendientes/2026-09.md")"
python3 - "$BIN" "$M" "$P1_TXT" "$SUB1" "$SUB2" "$P2_TXT" "$PROSA" "$TOPIC_TXT" "$QR_TXT" "$RT" "$RN" > "$T/v" <<'EOF'
import sys, glob, importlib.util as u
b, m = sys.argv[1:3]
s = u.spec_from_file_location("mt", b + "/migrar-tier2.py"); mt = u.module_from_spec(s); s.loader.exec_module(mt)
n = lambda ps: mt.normalizar(" ".join(open(p, encoding="utf-8").read() for p in ps))
mens = n(glob.glob(m + "/pendientes/*.md"))
t = sys.argv[3:]
casos = [(x, mens) for x in t[:5]] + [(t[5], n([m + "/learnings/regla-a.md"])),
         (t[6], n([m + "/learnings/topic.md"]))] + [(x, n([m + "/research/r1.md"])) for x in t[7:]]
print(sum(mt.normalizar(x) in d for x, d in casos), len(casos))
EOF
chk "sin perder detalle: los 9 textos largos estan en Tier 3" "9 9" "$(cat "$T/v")"
chk "regla-a.md (ya lo tenia): no se toca" "0" "$(grep -c 'Texto movido' "$M/learnings/regla-a.md")"
chk "topic.md: el QR va como cita al final, tras Related" "1" "$(awk '/^## Related/{r=1} r && /^> \*\*Quick ref larga/' "$M/learnings/topic.md" | wc -l | tr -d ' ')"
chk "research: las dos celdas se acortan y van etiquetadas" "2" "$(grep -cE '^> \*\*(Tema|Next step):\*\* ' "$M/research/r1.md")"
# Las rutas van por argv: dentro del codigo de -c MSYS no las convierte y Windows no las abre.
chk "research: el \\| escapado no parte la fila" "4" "$(python3 -c "
import sys,importlib.util as u;s=u.spec_from_file_location('jc',sys.argv[1]);jc=u.module_from_spec(s);s.loader.exec_module(jc)
print(len(jc.split_cells([l for l in open(sys.argv[2]) if 'research/r1' in l][0])))" "$BIN/journal-compact.py" "$M/_research-index.md")"
R=$(python3 "$BIN/repair-dualwrite.py" "$M" 2>&1)
chk "repair-dualwrite: sin filas que anadir ni ids inventados ni barras rotas" "1" "$(echo "$R" | grep -c 'rows_added=0 pipes_broken=0.* ids_invented=0')"

echo "== 5. respaldo e idempotencia =="
chk "respaldo de _pendientes.md antes de escribir" "1" "$(ls "$M"/.journal/migrar-tier2/*/_pendientes.md.pre-migrar 2>/dev/null | wc -l | tr -d ' ')"
chk "el respaldo es el original (P1 entero)" "1" "$(grep -c 'FIN-P1' "$M"/.journal/migrar-tier2/*/_pendientes.md.pre-migrar)"
chk "el respaldo no deja ningun .md" "0" "$(find "$M/.journal/migrar-tier2" -name '*.md' | wc -l | tr -d ' ')"
git -C "$T" init -q 2>/dev/null
chk "el respaldo queda fuera de git" "0" "$(git -C "$T" status --porcelain --untracked-files=all 2>/dev/null | grep -c 'migrar-tier2/')"
H1=$(huella)
chk "segundo --apply: nada que aplicar" "1" "$(migrar --apply | grep -c 'migrables=0 .*nada que aplicar')"
chk "segundo --apply: no cambia nada" "$H1" "$(huella)"

echo "== 6. el journal sigue funcionando =="
emit --type pendiente.update --id "$P1" --text "Titulo nuevo de P1" >/dev/null 2>&1; compact
chk "update: Tier 3 conserva el detalle" "1" "$(fila "$P1" | grep -c 'Titulo nuevo de P1 — detalle: .*FIN-SUB2')"
emit --type pendiente.resolve --id "$P2" --estado resolved >/dev/null 2>&1; compact
chk "resolve: P2 sale de Tier 2" "0" "$(grep -c "_id: ${P2}_" "$M/_pendientes.md")"
chk "resolve: su fila mensual queda cerrada" "1" "$(grep "_id: ${P2}_" "$M/pendientes/2026-09.md" | grep -c "| $(date +%F) |")"
emit --type learning.add --topic topic --text "**Regla dos** — nueva tras migrar" --decision nueva >/dev/null 2>&1; compact
chk "learning.add: numera 2 antes de Related" "1" "$(awk '/^## Related/{exit} /^2\. \*\*Regla dos/' "$M/learnings/topic.md" | wc -l | tr -d ' ')"
emit --type research.upsert --slug r1 --tema "$RT" --status active --next-step "paso nuevo" >/dev/null 2>&1; compact
chk "research.upsert: encuentra la fila acortada por su enlace (una sola)" "1" "$(grep -c 'research/r1' "$M/_research-index.md")"
chk "research.upsert: actualiza su Next step" "1" "$(grep 'research/r1' "$M/_research-index.md" | grep -c '| paso nuevo |')"
emit --type research.upsert --slug r1 --tema "$RT" --status completed --resultado "hecho" >/dev/null 2>&1; compact
chk "research completed: una fila, en Completed, con el tema corto" "1" "$(awk '/^## Completed/{c=1} c && /research\/r1/' "$M/_research-index.md" | grep -c '^| RTEMA palabra0 .*… | hecho |')"
chk "research completed: ninguna fila queda en Active" "1" "$(grep -c 'research/r1' "$M/_research-index.md")"
emit --type learning.add --topic regla-a --text "**Regla x** — tras migrar" --decision nueva >/dev/null 2>&1; compact
chk "learning.add en un topic con fila acortada: no duplica la fila" "1" "$(grep -c '\[\[learnings/regla-a\]\]' "$M/_learnings.md")"

echo "== 7. tras adoptar, P3 ya se migra =="
P3=$(emit --type pendiente.adopt --text-prefix "P3 palabra0" 2>/dev/null); compact
OUT=$(migrar --apply 2>&1)
chk "P3 adoptado se aplica" "1" "$(echo "$OUT" | grep -c 'aplicados=1 errores=0')"
chk "_pendientes.md: sin lineas largas" "0" "$(largas _pendientes.md)"
chk "P3: detalle en Tier 3" "1" "$(fila "$P3" | grep -c 'detalle: P3 palabra0 .*FIN-P3')"

chk "aviso tras adoptar y migrar P3: calla" "" "$(migrar --aviso)"

echo "== 8. --aviso sin memoria y en session-start.sh =="
E=$(python3 "$BIN/migrar-tier2.py" "$T/no-existe" --aviso 2>&1); rc=$?
chk "aviso sin memoria: exit 0 y nada" "0 " "$rc $E"
E=$(python3 "$BIN/migrar-tier2.py" "$M" --aviso --apply 2>&1); rc=$?
chk "--aviso con --apply: error de uso (rc=2)" "2" "$rc"
# --aviso con un --destinos mal formado (p-d55711dd7d): antes se ignoraba en silencio. Ahora dice
# por stderr lo mismo que el plan, y sigue saliendo 0 (un aviso no tumba el arranque).
printf 'una sola columna sin tab\n' > "$T/dest-malo.tsv"
E=$(python3 "$BIN/migrar-tier2.py" "$M" --aviso --destinos "$T/dest-malo.tsv" 2>&1 >/dev/null); rc=$?
chk "--aviso con --destinos mal formado: rc=0 y diagnostico por stderr" "0 1" "$rc $(echo "$E" | grep -c '^migrar-tier2: --destinos: .*dest-malo.tsv:1: se esperaba')"
E=$(python3 "$BIN/migrar-tier2.py" "$M" --aviso --destinos "$T/dest-no-existe.tsv" 2>&1 >/dev/null); rc=$?
chk "--aviso con --destinos que no existe: rc=0 y diagnostico por stderr" "0 1" "$rc $(echo "$E" | grep -c '^migrar-tier2: --destinos: ')"
E=$(python3 "$BIN/migrar-tier2.py" "$T/no-existe" --aviso --destinos "$T/dest-malo.tsv" 2>&1 >/dev/null); rc=$?
chk "--aviso sin memoria y --destinos mal formado: rc=0 y diagnostico por stderr" "0 1" "$rc $(echo "$E" | grep -c '^migrar-tier2: --destinos: .*dest-malo.tsv:1: se esperaba')"
printf '# solo comentarios\n\n' > "$T/dest-vacio.tsv"
E=$(python3 "$BIN/migrar-tier2.py" "$M" --aviso --destinos "$T/dest-vacio.tsv" 2>&1 >/dev/null); rc=$?
chk "--aviso con --destinos bien formado: rc=0 y stderr vacio" "0 " "$rc $E"
# Lo que el plan descarta y el aviso no debe contar (medido en copias de 3 proyectos reales: el aviso
# seguia encendido tras migrar): mes sin tabla, sin fila y sin _creado, learning que no es fila ni lista.
MQ="$T/mq"; mkdir -p "$MQ/pendientes" "$MQ/learnings"
printf '# 2026-08\n\nsin tabla\n' > "$MQ/pendientes/2026-08.md"
printf '# t\n' > "$MQ/learnings/t.md"
printf -- '# P\n\n## Alta prioridad\n\n- [ ] %s — _creado: 2026-08-01_ — _id: p-00000000c1_\n- [ ] %s — _id: p-00000000c2_\n' "$(largo MS 140)" "$(largo SF 140)" > "$MQ/_pendientes.md"
printf -- '# L\n\n%s [[learnings/t]]\n' "$(largo NL 140)" > "$MQ/_learnings.md"
chk "dry-run de ese corpus: 0 migrables" "1" "$(python3 "$BIN/migrar-tier2.py" "$MQ" | grep -c 'candidatos=3 migrables=0')"
chk "aviso: calla con mes sin tabla, sin fila ni _creado, y learning que no es fila ni lista" "" "$(python3 "$BIN/migrar-tier2.py" "$MQ" --aviso)"
# Un U+2028 dentro de una linea larga: el plan no parte ahi, el aviso tampoco debe.
python3 - "$MQ/_pendientes.md" "$(largo LS 140)" <<'PYEOF'
import sys
open(sys.argv[1], "a", encoding="utf-8").write(f"- [ ] {sys.argv[2][:400]}\u2028{sys.argv[2][400:]} — _creado: 2026-10-01_ — _id: p-00000000c3_\n")
PYEOF
chk "U+2028 en una linea larga: el plan la cuenta movible" "1" "$(python3 "$BIN/migrar-tier2.py" "$MQ" | grep -c 'candidatos=4 migrables=1')"
chk "U+2028 en una linea larga: el aviso tambien" "1" "$(python3 "$BIN/migrar-tier2.py" "$MQ" --aviso | grep -c '^MIGRAR-TIER2: 1 linea')"
# Dos ramas mas que el aviso descarta (p-c82b911c23), cada una en su corpus: un learning que apunta a
# un fichero que no existe, y una sub-vineta larga cuyo padre no tiene _id.
MX="$T/mx"; mkdir -p "$MX/learnings"
printf -- '# L\n\n- %s [[learnings/no-existe]]\n' "$(largo NX 140)" > "$MX/_learnings.md"
chk "aviso: calla con un learning cuyo destino no existe" "" "$(python3 "$BIN/migrar-tier2.py" "$MX" --aviso)"
MV="$T/mv"; mkdir -p "$MV/pendientes"
printf -- '# P\n\n## Alta prioridad\n\n- [ ] padre corto sin id — _creado: 2026-09-01_\n  - %s\n' "$(largo SV 140)" > "$MV/_pendientes.md"
chk "aviso: calla con una sub-vineta cuyo padre no tiene _id" "" "$(python3 "$BIN/migrar-tier2.py" "$MV" --aviso)"
P="$T/proj"; MP="$P/memory"; mkdir -p "$MP"
printf -- '---\ntype: index\n---\n# Pendientes\n\n## Alta prioridad\n\n- [ ] %s — _creado: 2026-09-01_ — _id: p-00000000b1_\n' "$(largo SS 140)" > "$MP/_pendientes.md"
correr() { printf '%s' "{\"cwd\":\"$P\",\"source\":\"startup\",\"hook_event_name\":\"SessionStart\"}" \
  | env "$@" CLAUDE_PROJECT_DIR="$P" CLAUDE_PLUGIN_ROOT="$(cd "$BIN/.." && pwd)" SKIP_CMD_INSTALL=1 HOME="$T/home" bash "$BIN/session-start.sh" 2>/dev/null; }
campo() { python3 -c 'import json,sys; d=json.load(sys.stdin); print(d.get("hookSpecificOutput",{}).get("additionalContext","") if sys.argv[1]=="a" else d.get("systemMessage",""))' "$1"; }
S=$(correr X=1)
chk "session-start: la linea al agente" "1" "$(printf '%s' "$S" | campo a | grep -c '^MIGRAR-TIER2: 1 linea(s)')"
chk "session-start: la linea a la persona" "1" "$(printf '%s' "$S" | campo h | grep -c '^MIGRAR-TIER2: 1 linea(s)')"
S=$(correr PAPERCLIP_RUN_ID=run-1)
chk "session-start en Paperclip: sin linea" "0" "$(printf '%s' "$S" | grep -c 'MIGRAR-TIER2')"

echo "== 9. enlace con .md (p-cafb3ae9f1) =="
# [[learnings/t.md]] y [[research/r.md]]: medido en un proyecto real, se buscaban como t.md.md.
MD="$T/md"; mkdir -p "$MD/learnings" "$MD/research"
printf -- '---\ntype: learning\n---\n# T\n\n## Related\n\n- [[_learnings]]\n' > "$MD/learnings/t.md"
printf -- '---\ntype: research\n---\n# R\n\nCuerpo.\n' > "$MD/research/r.md"
printf -- '# L\n\n## Quick Reference\n\n- %s [[learnings/t.md]]\n' "$(largo QM 140)" > "$MD/_learnings.md"
printf -- '# R\n\n## Active\n\n| Tema | Doc |\n|---|---|\n| %s | [[research/r.md]] |\n' "$(largo RM 140)" > "$MD/_research-index.md"
OUT=$(python3 "$BIN/migrar-tier2.py" "$MD")
chk "enlace con .md: ningun destino .md.md" "0" "$(echo "$OUT" | grep -c '\.md\.md')"
chk "enlace con .md: el QR se mueve a learnings/t.md" "1" "$(echo "$OUT" | grep -c 'mueve -> learnings/t.md | ')"
chk "enlace con .md: la fila de research se mueve a research/r.md" "1" "$(echo "$OUT" | grep -c 'mueve -> research/r.md | ')"
python3 "$BIN/migrar-tier2.py" "$MD" --apply >/dev/null 2>&1
chk "enlace con .md: --apply lleva el texto a learnings/t.md" "1" "$(grep -c 'FIN-QM' "$MD/learnings/t.md")"
chk "enlace con .md: --apply lleva el texto a research/r.md" "1" "$(grep -c 'FIN-RM' "$MD/research/r.md")"
# Tabla CON fila |---|: la celda movida sigue llevando el nombre de su columna como etiqueta (el
# arreglo de la seccion 11 no apaga el caso bueno).
chk "tabla con cabecera: la celda movida lleva su etiqueta" "1" "$(grep -c '^> \*\*Tema:\*\* RM palabra0' "$MD/research/r.md")"

echo "== 10. linea sin enlace: el dry-run da la orden learning.patch y tras ella se migra (2.78.0) =="
# Hueco #2 de otra sesion (p-f559de70c1): para mover 8 lineas legacy sin enlace hubo que editar
# _learnings.md a mano y resellar. Ahora el dry-run imprime la orden que les pone el enlace, la
# orden pasa por el journal y no deja nada fuera de banda.
LG="$T/lg"; mkdir -p "$LG/learnings"
printf -- '---\ntype: learning\n---\n# T\n\n## Related\n\n- [[_learnings]]\n' > "$LG/learnings/t.md"
printf -- '# L\n\n## Quick Reference\n\n1. **QR sin enlace** — %s\n\n## Despliegue\n\n- **Legacy sin enlace** — %s\n- **Otra** — corta\n\n## Related\n' \
  "$(largo QL 140)" "$(largo LG 140)" > "$LG/_learnings.md"
drift() { python3 "$BIN/journal-compact.py" --memory-dir "$LG" --check-drift 2>&1 | grep -c 'FUERA DEL JOURNAL'; }
python3 "$BIN/journal-compact.py" --memory-dir "$LG" --quiet >/dev/null 2>&1
OUT=$(python3 "$BIN/migrar-tier2.py" "$LG")
chk "sin enlace: dos no-migrables" "2" "$(echo "$OUT" | grep -c 'no-migrable: no apunta')"
chk "sin enlace: dos ordenes, una por linea" "2" "$(echo "$OUT" | grep -c '^    enlazala (cambia <topic>): ')"
chk "la del Quick Reference usa --quickref-prefix" "1" "$(echo "$OUT" | grep '^    enlazala' | grep -c -- "--quickref-prefix 'QR sin enlace")"
chk "la legacy usa --seccion Despliegue" "1" "$(echo "$OUT" | grep '^    enlazala' | grep -c -- "--seccion Despliegue --match-prefix 'Legacy sin enlace")"
chk "la plantilla agrupa igual (la orden no lleva ' no-migrable:')" "0" "$(echo "$OUT" | grep '^    enlazala' | grep -c ' no-migrable:')"
# Se elige por la linea, no por el selector: una orden sin --seccion tiene que caer aqui, no
# dejar ORDEN vacia y pasar con `eval ""`.
ORDEN=$(echo "$OUT" | grep '^    enlazala' | grep -- 'Legacy sin enlace' | sed 's/^    enlazala (cambia <topic>): //; s/<topic>/t/')
eval "${ORDEN:-false}" >/dev/null 2>"$T/err"; rc=$?
chk "la orden impresa la acepta el emisor (rc=0)" "0|" "$rc|$(cat "$T/err")"
python3 "$BIN/journal-compact.py" --memory-dir "$LG" --quiet >/dev/null 2>&1
chk "la linea legacy ya apunta a learnings/t" "1" "$(grep -c '^- \*\*Legacy sin enlace\*\* — .*FIN-LG \[\[learnings/t\]\]$' "$LG/_learnings.md")"
chk "nada fuera de banda (sin --reseal)" "0" "$(drift)"
OUT=$(python3 "$BIN/migrar-tier2.py" "$LG")
chk "ahora la legacy se mueve a learnings/t.md" "1" "$(echo "$OUT" | grep -c '_learnings.md:9 mueve -> learnings/t.md')"
python3 "$BIN/migrar-tier2.py" "$LG" --apply >/dev/null 2>&1
chk "--apply lleva su texto a learnings/t.md" "1" "$(grep -c 'FIN-LG' "$LG/learnings/t.md")"
chk "tras --apply, nada fuera de banda" "0" "$(drift)"
printf -- '- a mano\n' >> "$LG/_learnings.md"
chk "control: una edicion a mano si sale fuera de banda" "1" "$(drift)"

# 11. Destino por el enlace propio (2.109.0, bug medido en otro proyecto): destino_de() tomaba el primer
#     [[...]] de la linea y nunca miraba el `- [Titulo](learnings/x.md)` con que abre. (a) enlace
#     propio + [[otro]] de paso: iba a otro.md; (b) solo enlace propio: no-migrable; (c) punto del
#     Quick Reference que cita de paso y termina en "Ver [[tema]]": iba al de paso. Control: en una
#     fila de tabla sigue mandando la primera celda-enlace.
MP="$T/mp"; mkdir -p "$MP/learnings"
for t in propia otro solo paso tema fila ancla punto largo; do
  printf -- '---\ntype: learning\n---\n# %s\n\n## Related\n\n- [[_learnings]]\n' "$t" > "$MP/learnings/$t.md"
done
{
  printf -- '# L\n\n## Quick Reference\n\n'
  printf -- '8. **Gate que miente**: %s cita de paso [[learnings/paso]]. Ver [[learnings/tema]]\n\n' "$(largo QV 140)"
  printf -- '## Topic Files\n\n| Tema | Fichero | Ver tambien |\n|------|---------|-------------|\n'
  printf -- '| %s | [[learnings/fila]] | [[learnings/paso]] |\n\n' "$(largo FT 140)"
  printf -- '## Reglas\n\n'
  printf -- '- [Propia](learnings/propia.md) — %s como en [[learnings/otro]]\n' "$(largo PO 140)"
  printf -- '- [Solo](learnings/solo.md) — %s\n' "$(largo SO 140)"
  printf -- '- [Ancla](learnings/ancla.md#sec) — %s como en [[learnings/otro]]\n' "$(largo AN 140)"
  printf -- '- [Punto](./learnings/punto.md) — %s como en [[learnings/otro]]\n' "$(largo PU 140)"
  # Titulo de enlace largo con ". " pasado el minimo de corte: titulo() cortaba dentro del enlace.
  printf -- '- [%s. y mas](learnings/largo.md) — %s\n' "$(largo TL 25)" "$(largo LA 140)"
} > "$MP/_learnings.md"
OUT=$(python3 "$BIN/migrar-tier2.py" "$MP")
chk "enlace propio + [[otro]]: va a propia.md" "1" "$(echo "$OUT" | grep -c 'mueve -> learnings/propia.md')"
chk "enlace propio + [[otro]]: nada va a otro.md" "0" "$(echo "$OUT" | grep -c 'learnings/otro.md')"
chk "solo enlace propio: se mueve a solo.md" "1" "$(echo "$OUT" | grep -c 'mueve -> learnings/solo.md')"
chk "Quick Reference: manda el Ver [[tema]] final" "1" "$(echo "$OUT" | grep -c 'mueve -> learnings/tema.md')"
chk "fila de tabla: manda la primera celda-enlace" "1" "$(echo "$OUT" | grep -c 'mueve -> learnings/fila.md')"
chk "enlace propio con #ancla: va a ancla.md" "1" "$(echo "$OUT" | grep -c 'mueve -> learnings/ancla.md')"
chk "enlace propio con ./: va a punto.md" "1" "$(echo "$OUT" | grep -c 'mueve -> learnings/punto.md')"
chk "ningun no-migrable" "0" "$(echo "$OUT" | grep -c 'no-migrable')"
python3 "$BIN/migrar-tier2.py" "$MP" --apply >/dev/null 2>&1
chk "--apply: cada texto en su tema" "1|1|1|1" "$(grep -c FIN-PO "$MP/learnings/propia.md")|$(grep -c FIN-SO "$MP/learnings/solo.md")|$(grep -c FIN-QV "$MP/learnings/tema.md")|$(grep -c FIN-FT "$MP/learnings/fila.md")"
chk "--apply: nada en los citados de paso" "0" "$(cat "$MP/learnings/otro.md" "$MP/learnings/paso.md" | grep -c 'FIN-')"
chk "--apply: la linea acortada conserva el enlace propio" "3" "$(grep -c '^- \[[A-Za-z]*\](learnings/' "$MP/_learnings.md")"
chk "--apply: el titulo largo no parte su enlace" "1" "$(grep -c '^- \[TL .*\](learnings/largo.md)' "$MP/_learnings.md")"
chk "--apply: el texto largo esta en largo.md" "1" "$(grep -c FIN-LA "$MP/learnings/largo.md")"
OUT=$(python3 "$BIN/migrar-tier2.py" "$MP")
chk "segunda pasada: ningun no-migrable" "0" "$(echo "$OUT" | grep -c 'no-migrable')"
echo "== 12. parrafos, tablas sin cabecera y --destinos (2.110.0) =="
# Medido 2026-12-09 en un proyecto real: 59 lineas largas de _learnings.md sin via soportada.
# Filas de tabla sin enlace (learning.patch no ancla tablas) y parrafos de secciones legacy fechadas
# (`**Titulo.** cuerpo`, sin vineta), con o sin enlace. Y la tabla del indice no tiene fila |---|:
# su primera fila es una regla, y 2.89.0 la pegaba entera como etiqueta de cada celda movida.
LD="$T/ld"; mkdir -p "$LD/learnings"
printf -- '---\ntype: learning\n---\n# T\n\nCuerpo.\n\n## Related\n\n- [[_learnings]]\n' > "$LD/learnings/t.md"
# Primero la cabecera sola, sin --destinos: una tabla sin |---| con una fila larga YA enlazada, que
# 2.89.0 migraba con la primera fila de etiqueta.
LH="$T/lh"; mkdir -p "$LH/learnings"
cp "$LD/learnings/t.md" "$LH/learnings/t.md"
printf -- '# L\n\n| **FILA-CERO es otra regla** | [[learnings/t]] |\n| %s | [[learnings/t]] |\n\n## Topic Files\n' "$(largo HQ 140)" > "$LH/_learnings.md"
python3 "$BIN/migrar-tier2.py" "$LH" --apply >/dev/null 2>&1
chk "tabla sin |---|: la celda movida llega a learnings/t.md" "1" "$(grep -c 'FIN-HQ' "$LH/learnings/t.md")"
chk "tabla sin |---|: sin la primera fila como etiqueta" "0" "$(grep -c 'FILA-CERO' "$LH/learnings/t.md")"
chk "tabla sin |---|: la cita empieza por el texto de la celda" "1" "$(grep -c '^> HQ palabra0' "$LH/learnings/t.md")"
{
  printf -- '---\ntype: index\n---\n# Learnings Index\n\nIntro corta.\n\n'
  printf -- '| **FILA-UNO es una regla corta** | [[learnings/t]] |\n'
  printf -- '| %s |\n' "$(largo TP 140)"
  printf -- '| %s | [[learnings/t]] |\n' "$(largo TQ 140)"
  printf -- '\n## Topic Files\n\n- [[learnings/t]]\n\n## Quick Reference\n\n- corta [[learnings/t]]\n\n'
  printf -- '## 2026-10-02 — X-1: seccion fechada\n\n'
  printf -- '**Parrafo sin enlace.** %s\n\n' "$(largo PS 140)"
  printf -- '**Parrafo enlazado.** %s [[learnings/t]] %s\n\n' "$(largo PE 60)" "$(largo PF 80)"
  printf -- '| **Fila en seccion.** %s |\n\n' "$(largo FS 140)"
  printf -- '```\n%s\n```\n\n' "$(largo CO 140)"
  printf -- '## 2026-10-03 — %s\n\nCorta.\n\n## Related\n\n- [[learnings/t]]\n' "$(largo HD 140)"
} > "$LD/_learnings.md"
python3 "$BIN/journal-compact.py" --memory-dir "$LD" --quiet >/dev/null 2>&1
mig() { python3 "$BIN/migrar-tier2.py" "$LD" "$@"; }
OUT=$(mig)
chk "dry-run: 7 candidatos, 2 migrables (fila y parrafo con enlace)" "1" "$(echo "$OUT" | grep -c '^candidatos=7 migrables=2 no_migrables=5 ')"
chk "el parrafo enlazado se mueve aunque el enlace este pasado el corte" "1" "$(echo "$OUT" | grep -c '^_learnings.md:[0-9]* mueve -> learnings/t.md | \*\*Parrafo enlazado')"
chk "tres filas para --destinos (fila sin enlace, parrafo, fila en seccion)" "3" "$(echo "$OUT" | grep -c '^    destino (fila para --destinos, cambia <topic>): ')"
chk "ni el codigo ni el encabezado largo reciben fila" "0" "$(echo "$OUT" | grep '^    destino' | grep -c 'CO palabra\|HD palabra\|## ')"
chk "la plantilla agrupa igual (la fila no lleva ' no-migrable:')" "0" "$(echo "$OUT" | grep '^    destino' | grep -c ' no-migrable:')"
chk "el aviso cuenta lo mismo que el plan (2)" "1" "$(mig --aviso | grep -c '^MIGRAR-TIER2: 2 linea')"
# El TSV se arma con las filas del dry-run, cambiando <topic>.
echo "$OUT" | grep '^    destino' | sed 's/^    destino (fila para --destinos, cambia <topic>): //; s/<topic>$/t/' > "$T/dest.tsv"
chk "cada fila del TSV lleva un TAB" "3" "$(grep -c "$(printf '\t')t$" "$T/dest.tsv")"
# Errores: rc=2 y nada escrito.
H0=$(M="$LD" huella)
sed "s/$(printf '\t')t\$/$(printf '\t')<topic>/" "$T/dest.tsv" > "$T/mal1.tsv"
mig --destinos "$T/mal1.tsv" >/dev/null 2>"$T/err"; rc=$?
chk "--destinos con <topic> sin cambiar: rc=2" "2|1" "$rc|$(grep -c 'cambia <topic>' "$T/err")"
printf '| TP palabra0 palabra1\tno-existe\n' > "$T/mal2.tsv"
mig --destinos "$T/mal2.tsv" >/dev/null 2>"$T/err"; rc=$?
chk "--destinos con topic que no existe: rc=2" "2|1" "$rc|$(grep -c 'no existe learnings/no-existe.md' "$T/err")"
printf '| T\tt\n' > "$T/mal3.tsv"
mig --destinos "$T/mal3.tsv" >/dev/null 2>"$T/err"; rc=$?
chk "--destinos con prefijo demasiado corto: rc=2" "2" "$rc"
printf '**Parrafo\tt\n' > "$T/mal4.tsv"
mig --destinos "$T/mal4.tsv" >/dev/null 2>"$T/err"; rc=$?
chk "--destinos con un prefijo que casa con 2 lineas: rc=2" "2|1" "$rc|$(grep -c 'casa con 2 lineas' "$T/err")"
# --aviso dice lo mismo por stderr y sale 0 (p-d55711dd7d, ronda 2 de codex); el stdout es el aviso.
mig --aviso --destinos "$T/mal4.tsv" >/dev/null 2>"$T/err"; rc=$?
chk "--aviso con un prefijo que casa con 2 lineas: rc=0 y diagnostico" "0|1" "$rc|$(grep -c '^migrar-tier2: --destinos: .*casa con 2 lineas' "$T/err")"
printf 'sin tabulador\n' > "$T/mal5.tsv"
mig --destinos "$T/mal5.tsv" >/dev/null 2>"$T/err"; rc=$?
chk "--destinos sin TAB: rc=2" "2" "$rc"
chk "los errores no escriben nada" "$H0" "$(M="$LD" huella)"
OUT=$(mig --destinos "$T/dest.tsv")
chk "con --destinos: 5 migrables (codigo y encabezado quedan fuera)" "1" "$(echo "$OUT" | grep -c '^candidatos=7 migrables=5 no_migrables=2 ')"
OUT=$(mig --destinos "$T/dest.tsv" --apply 2>&1)
chk "--apply con --destinos: 5 aplicados, 0 errores" "1" "$(echo "$OUT" | grep -c 'aplicados=5 errores=0')"
for f in TP TQ PS PF FS; do
  chk "el texto de $f esta en learnings/t.md" "1" "$(grep -c "FIN-$f" "$LD/learnings/t.md")"
done
chk "tabla sin |---|: ninguna celda movida lleva la primera fila como etiqueta" "0" "$(grep -c 'FILA-UNO' "$LD/learnings/t.md")"
chk "tabla sin |---|: ni 'columna N' como etiqueta" "0" "$(grep -c '^> \*\*columna' "$LD/learnings/t.md")"
chk "la fila sin enlace acortada apunta a learnings/t" "1" "$(grep -c '^| TP palabra0 .* \[\[learnings/t\]\] |$' "$LD/_learnings.md")"
chk "el parrafo sin enlace acortado apunta a learnings/t" "1" "$(grep -c '^\*\*Parrafo sin enlace\.\*\* .* \[\[learnings/t\]\]$' "$LD/_learnings.md")"
chk "el parrafo enlazado acortado conserva su enlace" "1" "$(grep -c '^\*\*Parrafo enlazado\.\*\* .*\[\[learnings/t\]\]' "$LD/_learnings.md")"
chk "el encabezado largo no se toca (ancla de --seccion)" "1" "$(grep -c '^## 2026-10-03 — HD .* FIN-HD$' "$LD/_learnings.md")"
chk "el bloque de codigo no se toca" "1" "$(grep -c '^CO palabra0 .* FIN-CO$' "$LD/_learnings.md")"
OUT=$(mig --destinos "$T/dest.tsv" 2>"$T/err"); rc=$?
chk "segunda pasada con el mismo TSV: rc=0 y 0 migrables" "0|1" "$rc|$(echo "$OUT" | grep -c '^candidatos=2 migrables=0 ')"
chk "segunda pasada: avisa de los prefijos que ya no casan" "3" "$(grep -c 'no casa con ninguna linea larga' "$T/err")"
chk "tras migrar, el aviso calla" "" "$(mig --aviso)"
chk "nada fuera de banda tras --apply" "0" "$(python3 "$BIN/journal-compact.py" --memory-dir "$LD" --check-drift 2>&1 | grep -c 'FUERA DEL JOURNAL')"
# Una linea con TAB (revision externa de 2.110.0): la fila impresa cambiaba el TAB por un espacio y
# casar_destinos no la casaba nunca. Ahora el prefijo es el texto antes del primer TAB.
LT="$T/lt"; mkdir -p "$LT/learnings"
cp "$LD/learnings/t.md" "$LT/learnings/t.md"
# El TAB va pronto: el prefijo que se propone (40 caracteres o mas) lo cruzaria.
printf -- '# L\n\n## 2026-10-04 — X-2: con tab\n\n**Tabulado.**\t%s\n\n## Related\n' \
  "$(largo TB 150)" > "$LT/_learnings.md"
OUT=$(python3 "$BIN/migrar-tier2.py" "$LT")
echo "$OUT" | grep '^    destino' | sed 's/^    destino (fila para --destinos, cambia <topic>): //; s/<topic>$/t/' > "$T/tab.tsv"
chk "linea con TAB: hay fila, y su prefijo no lleva el texto de despues del TAB" "1|0" "$(wc -l < "$T/tab.tsv" | tr -d ' ')|$(grep -c 'TB palabra' "$T/tab.tsv")"
OUT=$(python3 "$BIN/migrar-tier2.py" "$LT" --destinos "$T/tab.tsv" 2>&1)
chk "linea con TAB: la fila impresa casa (1 migrable, sin aviso)" "1|0" "$(echo "$OUT" | grep -c 'candidatos=1 migrables=1 ')|$(echo "$OUT" | grep -c 'no casa')"

echo "== 13. los bloques de /migrar-tier2-3t pasan --destinos (2.110.0) =="
# Revision externa de 2.110.0: el texto de la plantilla pedia --destinos en Step 3, pero su bloque
# llamaba a --apply sin el, y copiado tal cual dejaba las lineas sin migrar. Aqui se ejecutan los
# bloques de Step 0 (solo su rm), Step 1 y Step 3 tal como estan en la plantilla.
TPL="$BIN/../templates/migrar-tier2-3t.md"
bloque() { python3 - "$TPL" "$1" <<'EOF'
import re, sys
s = open(sys.argv[1], encoding="utf-8").read()
i = s.index(sys.argv[2])
m = re.search(r"```bash\n(.*?)```", s[i:], re.S)
print(m.group(1))
EOF
}
LB="$T/lb"; mkdir -p "$LB/learnings" "$T/tmpdir"
cp "$LD/learnings/t.md" "$LB/learnings/t.md"
printf -- '# L\n\n## 2026-10-05 — X-3: plantilla\n\n**Parrafo de plantilla.** %s\n\n## Related\n' "$(largo PL 140)" > "$LB/_learnings.md"
python3 "$BIN/journal-compact.py" --memory-dir "$LB" --quiet >/dev/null 2>&1
corre() { env JBIN="$BIN" MEMORY_DIR="$LB" TMPDIR="$T/tmpdir" bash -c "$1" 2>&1; }
# Una lista vieja en TMPDIR: Step 0 la borra antes de nada (los topics los elige la persona en esta corrida).
printf 'algo viejo\tt\n' > "$T/tmpdir/migrar-tier2-destinos.tsv"
corre "$(bloque '## Step 0' | grep '^rm -f')" >/dev/null
chk "Step 0 borra una lista de --destinos de otra corrida" "no" "$([ -e "$T/tmpdir/migrar-tier2-destinos.tsv" ] && echo si || echo no)"
corre "$(bloque '## Step 1: Dry-run')" >/dev/null
chk "Step 1 sin lista: la linea sale sin destino y con su fila" "1" "$(grep -c '^    destino (fila para --destinos' "$T/tmpdir/migrar-tier2-dry.txt")"
grep '^    destino' "$T/tmpdir/migrar-tier2-dry.txt" | sed 's/^    destino (fila para --destinos, cambia <topic>): //; s/<topic>$/t/' > "$T/tmpdir/migrar-tier2-destinos.tsv"
corre "$(bloque '## Step 1: Dry-run')" >/dev/null
chk "Step 1 con la lista: la linea pasa a mueve" "1" "$(grep -c 'candidatos=1 migrables=1 ' "$T/tmpdir/migrar-tier2-dry.txt")"
OUT=$(corre "$(bloque '## Step 3: Apply')")
chk "Step 3 tal cual: aplica la linea con --destinos" "1" "$(echo "$OUT" | grep -c 'aplicados=1 errores=0')"
chk "Step 3: el texto queda en learnings/t.md" "1" "$(grep -c 'FIN-PL' "$LB/learnings/t.md")"
chk "Step 3: la segunda pasada del bloque queda en 0" "1" "$(echo "$OUT" | grep -c '^candidatos=0 migrables=0 ')"

echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
