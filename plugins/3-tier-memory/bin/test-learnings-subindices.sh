#!/bin/bash
# Prueba de _learnings.md partido por seccion (plan-learnings-subindices, 2.134.0): partir-learnings.py
# y los lectores y escritores que entienden la forma partida.
#
# La prueba central: la MISMA secuencia de eventos learning.* sobre una memoria entera y sobre su copia
# partida deja el mismo Quick Reference, la misma tabla Topic Files y los mismos topic files. Ademas:
# recall, rule-reinject y REGLAS CRITICAS dan lo mismo en las dos formas; los guardas protegen los
# sub-indices; partir es idempotente y junta lo que una version vieja escriba en la entrada.
#
# sella-huellas: no (trabaja sobre memorias temporales)
set -u
BIN="$(cd "$(dirname "$0")" && pwd)"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
export HOME="$T/home"; mkdir -p "$HOME"
pass=0; fail=0
chk() { if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "  ok  $1"; else fail=$((fail+1)); echo "  FALLA $1: esperaba '$2', salio '$3'"; fi; }

base() {   # $1 = raiz de proyecto; memoria con Topic Files ANTES del Quick Reference (el caso del pendiente)
  local M="$1/memory"; mkdir -p "$M/learnings" "$M/sessions"
  printf -- '---\ntype: index\n---\n# Pendientes\n\n## Media prioridad\n\n## Related\n' > "$M/_pendientes.md"
  cat > "$M/_learnings.md" <<'EOF'
---
type: index
---
# Learnings Index

## Topic Files

| Topic | File | When to consult |
|---|---|---|
| Alfa | [[learnings/alfa]] | al tocar alfa |

## Quick Reference

1. **Primera viva** — no tocar <!-- regla: alfa#1 -->
2. **Corta delta vieja** — de un topic sin fila en Topic Files
3. **Corta de la vieja** — se reemplaza <!-- regla: alfa#2 -->
4. **Tercera viva** — no tocar

## Notas sueltas

- una nota que no es indice

## Related
- [[_pendientes]]
EOF
  cat > "$M/learnings/alfa.md" <<'EOF'
---
type: learnings
topic: alfa
---
# Alfa

## Rules

1. **Primera viva** — detalle de la primera
2. **Regla vieja** — la que se reemplaza
3. **Tercera viva** — detalle de la tercera

## Related
- [[_learnings|Learnings Index]]
EOF
  # delta: topic con regla y linea en el Quick Reference pero SIN fila en Topic Files (p-da4b39dde0)
  printf -- '---\ntype: learnings\ntopic: delta\n---\n# Delta\n\n## Rules\n\n1. **Delta vieja** — la que se reemplaza\n\n## Related\n' > "$M/learnings/delta.md"
  python3 "$BIN/journal-compact.py" --memory-dir "$M" --reseal >/dev/null 2>&1
}
emit() { python3 "$BIN/journal-emit.py" --memory-dir "$1/memory" "${@:2}" >/dev/null 2>"$T/emit.err" || { echo "    (emit fallo: $(head -2 "$T/emit.err"))"; }; }
compact() { python3 "$BIN/journal-compact.py" --memory-dir "$1/memory" 2>&1 | tail -1 | tr -d '\r'; }
seccion() {   # $1 memoria, $2 cabecera -> sus lineas con texto, de donde viva
  local f="$1/_learnings.md"
  case "$2" in
    "## Quick Reference") [ -f "$1/_learnings/quick-reference.md" ] && f="$1/_learnings/quick-reference.md" ;;
    "## Topic Files") [ -f "$1/_learnings/topics.md" ] && f="$1/_learnings/topics.md" ;;
  esac
  awk -v h="$2" 'index($0, h) == 1 {d=1; next} /^## / {d=0} d && NF' "$f"
}

E="$T/entera"; P="$T/partida"
base "$E"; base "$P"

echo "== partir-learnings.py =="
O=$(python3 "$BIN/partir-learnings.py" --memory-dir "$P/memory")
chk "dry-run: dice que mueve las dos secciones" 2 "$(printf '%s\n' "$O" | grep -c '^mover ')"
chk "dry-run: no escribe nada" 0 "$([ -d "$P/memory/_learnings" ] && echo 1 || echo 0)"
O=$(python3 "$BIN/partir-learnings.py" --memory-dir "$P/memory" --apply); RC=$?
chk "apply: sale 0" 0 "$RC"
chk "apply: escribe los dos sub-indices" "1 1" "$([ -f "$P/memory/_learnings/quick-reference.md" ] && echo 1) $([ -f "$P/memory/_learnings/topics.md" ] && echo 1)"
chk "la entrada ya no tiene Quick Reference ni Topic Files" 0 "$(grep -cE '^## (Quick Reference|Topic Files)' "$P/memory/_learnings.md")"
chk "la entrada conserva las secciones sueltas y Related" 2 "$(grep -cE '^## (Notas sueltas|Related)' "$P/memory/_learnings.md")"
chk "la entrada apunta a los dos sub-indices" 2 "$(grep -cE '\[\[_learnings/(quick-reference|topics)\]\]' "$P/memory/_learnings.md")"
chk "deja un respaldo de la entrada" 1 "$(ls "$P/memory/.journal/partir-learnings"/*/_learnings.md 2>/dev/null | wc -l | tr -d ' ')"
chk "el Quick Reference es el mismo" "$(seccion "$E/memory" '## Quick Reference')" "$(seccion "$P/memory" '## Quick Reference')"
chk "la tabla Topic Files es la misma" "$(seccion "$E/memory" '## Topic Files')" "$(seccion "$P/memory" '## Topic Files')"
chk "segunda pasada: nada que hacer" 1 "$(python3 "$BIN/partir-learnings.py" --memory-dir "$P/memory" --apply | grep -c 'nada que hacer')"
chk "las huellas quedan selladas: --check-drift no ve deriva" "" "$(python3 "$BIN/journal-compact.py" --memory-dir "$P/memory" --check-drift 2>&1 | grep -E 'FUERA DEL JOURNAL|ILEGIBLE')"

echo "== la misma secuencia de eventos en las dos formas =="
for R in "$E" "$P"; do
  emit "$R" --type learning.add --topic delta --text "**Delta nueva** — reemplaza a la vieja" --supersedes 1 --quickref "**Delta corta nueva** — reemplaza" --quickref-prefix "Corta delta vieja"
  compact "$R" >/dev/null
  emit "$R" --type learning.add --topic beta --text "**Regla beta** — nueva" --quickref "**Beta corta** — nueva" --title Beta --when "al tocar beta"
  emit "$R" --type learning.add --topic alfa --text "**Regla nueva** — reemplaza a la vieja" --supersedes 2 --quickref "**Corta nueva** — reemplaza" --quickref-prefix "Corta de la vieja"
  emit "$R" --type learning.update --topic alfa --quickref-prefix "Tercera viva" --quickref "**Tercera viva** — texto corregido"
  emit "$R" --type learning.update --topic alfa --title "Alfa renombrado" --when "al tocar alfa, otra vez"
  compact "$R" >/dev/null      # learning.patch se comprueba al emitir contra el archivo de hoy
  emit "$R" --type learning.patch --quickref-prefix "Beta corta" --viejo "nueva" --nuevo "nueva y corregida"
  compact "$R" >/dev/null
  emit "$R" --type learning.retire --topic beta --match-prefix "Regla beta" --motivo obsoleta --quickref-prefix "Beta corta"
  compact "$R" >/dev/null
  emit "$R" --type learning.patch --quickref-prefix "Primera viva" --viejo "no tocar" --nuevo "no tocar nunca"
  compact "$R" >/dev/null
done
chk "learning.patch del Quick Reference llega al sub-indice" 1 "$(grep -c 'no tocar nunca' "$P/memory/_learnings/quick-reference.md")"
chk "sin cuarentenas en la entera" 0 "$(ls "$E/memory/.journal/quarantine" 2>/dev/null | grep -c json)"
chk "sin cuarentenas en la partida" 0 "$(ls "$P/memory/.journal/quarantine" 2>/dev/null | grep -c json)"
chk "Quick Reference igual en las dos formas" "$(seccion "$E/memory" '## Quick Reference')" "$(seccion "$P/memory" '## Quick Reference')"
chk "Topic Files igual en las dos formas" "$(seccion "$E/memory" '## Topic Files')" "$(seccion "$P/memory" '## Topic Files')"
chk "topic files iguales" "" "$(diff -r "$E/memory/learnings" "$P/memory/learnings")"
chk "la entrada partida no recibio nada del Quick Reference" 0 "$(grep -c 'Corta nueva\|Beta corta' "$P/memory/_learnings.md")"
chk "p-da4b39dde0: el supersedes no borra la linea de al lado (entera)" 1 "$(seccion "$E/memory" '## Quick Reference' | grep -c 'Primera viva')"
chk "p-da4b39dde0: y quita la vieja" 0 "$(seccion "$E/memory" '## Quick Reference' | grep -c 'Corta delta vieja')"
chk "p-da4b39dde0: la fila de delta entro" 1 "$(seccion "$E/memory" '## Topic Files' | grep -c 'learnings/delta')"
chk "la fila nueva de beta entro en topics.md" 1 "$(grep -c '\[\[learnings/beta\]\]' "$P/memory/_learnings/topics.md")"
chk "la tercera corregida en quick-reference.md" 1 "$(grep -c 'texto corregido' "$P/memory/_learnings/quick-reference.md")"

echo "== lectores: recall, rule-reinject y REGLAS CRITICAS =="
python3 "$BIN/build-recall-index.py" "$E/memory" "$T/e.jsonl" "$T/e.acc" >/dev/null
python3 "$BIN/build-recall-index.py" "$P/memory" "$T/p.jsonl" "$T/p.acc" >/dev/null
chk "indice de recall igual salvo la ruta del Quick Reference" "" "$(diff <(cat "$T/e.jsonl") <(sed 's#"memory/_learnings/quick-reference.md"#"memory/_learnings.md"#' "$T/p.jsonl"))"
chk "y la partida cita el sub-indice" 1 "$([ "$(grep -c '"memory/_learnings/quick-reference.md"' "$T/p.jsonl")" -gt 0 ] && echo 1 || echo 0)"
nudge() {
  local ENC; ENC=$(echo "$1" | sed 's/[^A-Za-z0-9]/-/g'); mkdir -p "$HOME/.claude/projects/$ENC"
  printf '25 0\n' > "$HOME/.claude/projects/$ENC/.rule-reinject-s"
  printf '{"session_id":"s","cwd":"%s","prompt":"x"}' "$1" | CLAUDE_PROJECT_DIR="$1" THREET_RULE_REINJECT_INTERVAL=25 bash "$BIN/rule-reinject-nudge.sh" 2>/dev/null
}
NE=$(nudge "$E"); NP=$(nudge "$P")
chk "rule-reinject: misma entrega" "$NE" "$NP"
chk "y entrega algo" 1 "$([ -n "$NP" ] && echo 1 || echo 0)"
reglas() { MEMORY_DIR="$1/memory" bash -c "$(sed -n '/^contar_reglas_criticas() {/,/^}/p' "$BIN/session-start.sh"); contar_reglas_criticas; echo \"\$LEARNINGS_COUNT \$LEARNINGS_QR_REL\""; }
chk "REGLAS CRITICAS: mismo numero, en la entera" "4 _learnings.md" "$(reglas "$E")"
chk "REGLAS CRITICAS: mismo numero, en la partida y nombra el sub-indice" "4 _learnings/quick-reference.md" "$(reglas "$P")"
chk "REGLAS CRITICAS no cuenta las vinetas de una seccion suelta" 4 "$(reglas "$E" | cut -d' ' -f1)"

echo "== guardas: los sub-indices estan protegidos =="
guard() {   # $1 ruta -> "deny" si journal_strict lo niega
  printf 'journal_strict=1\n' > "$P/memory/.memory-config"
  printf '{"session_id":"s","cwd":"%s","tool_name":"Write","tool_input":{"file_path":"%s","content":"x"}}' "$P" "$1" \
    | CLAUDE_PROJECT_DIR="$P" bash "$BIN/journal-guard.sh" 2>/dev/null | grep -c '"deny"'
  rm -f "$P/memory/.memory-config"
}
chk "journal-guard niega escribir a mano quick-reference.md" 1 "$(guard "$P/memory/_learnings/quick-reference.md")"
chk "journal-guard niega escribir a mano topics.md" 1 "$(guard "$P/memory/_learnings/topics.md")"
chk "y no niega otro archivo de _learnings/" 0 "$(guard "$P/memory/_learnings/notas.md")"
printf -- '- a mano\n' >> "$P/memory/_learnings/quick-reference.md"
chk "una escritura a mano en un sub-indice la ve --check-drift" 1 "$(python3 "$BIN/journal-compact.py" --memory-dir "$P/memory" --check-drift 2>&1 | grep -c 'FUERA DEL JOURNAL')"

echo "== una version vieja escribe en la entrada: partir lo junta =="
cat >> "$P/memory/_learnings.md" <<'EOF'

## Topic Files

| Topic | File | When to consult |
|---|---|---|
| Gamma | [[learnings/gamma]] | al tocar gamma |
| Alfa renombrado | [[learnings/alfa]] | ya estaba |

## Quick Reference

1. **Gamma corta** — la escribio una version vieja
2. **Primera viva** — no tocar <!-- regla: alfa#1 -->
EOF
O=$(python3 "$BIN/partir-learnings.py" --memory-dir "$P/memory" --apply)
chk "junta las filas que faltan (1 de 2)" 1 "$(printf '%s\n' "$O" | grep -c 'juntar 1 fila')"
chk "y las lineas del Quick Reference que faltan (1 de 2)" 1 "$(printf '%s\n' "$O" | grep -c 'juntar 1 linea')"
chk "gamma entra en topics.md una vez" 1 "$(grep -c '\[\[learnings/gamma\]\]' "$P/memory/_learnings/topics.md")"
chk "alfa sigue una sola vez" 1 "$(grep -c '\[\[learnings/alfa\]\]' "$P/memory/_learnings/topics.md")"
chk "Gamma corta entra renumerada detras de la ultima" 1 "$(grep -cE '^[0-9]+\. \*\*Gamma corta\*\*' "$P/memory/_learnings/quick-reference.md")"
chk "Primera viva no se duplica" 1 "$(grep -c 'Primera viva' "$P/memory/_learnings/quick-reference.md")"
chk "la entrada vuelve a quedar sin las dos secciones" 0 "$(grep -cE '^## (Quick Reference|Topic Files)' "$P/memory/_learnings.md")"

echo
echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
