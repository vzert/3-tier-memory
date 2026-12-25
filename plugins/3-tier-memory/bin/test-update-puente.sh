#!/bin/bash
# Prueba de 2.64.2 (p-6ba77d2ea4): el puente YA instalado deja de mandar leer los indices Tier 2.
#
#  1. update-puente.py: el par de lineas exacto de la plantilla vieja pasa al texto nuevo
#     (`/status-3t` + `grep`); el resto del puente queda byte a byte igual; deja copia.
#  2. Un puente editado a mano (linea 2 propia, otro idioma, par separado, una sola linea, CRLF)
#     NO se toca: mismo hash, sin copia, sin salida.
#  3. Idempotente (segunda corrida no escribe) y --dry-run no escribe. Fichero que falta: sale 0.
#  4. Extremo a extremo con session-start.sh en una COPIA con HOME falso: el puente viejo del
#     proyecto queda con el texto nuevo y el aviso sale; uno editado a mano no cambia.
#
# Uso: test-update-puente.sh (exit 0 = todo verde). Resumen final: "pass=N fail=M".
set -u
BIN="$(cd "$(dirname "$0")" && pwd)"
PLUGIN_ROOT="$(cd "$BIN/.." && pwd)"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
pass=0; fail=0
chk() { if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "  ok  $1"; else fail=$((fail+1)); echo "  FALLA $1: esperaba '$2', salio '$3'"; fi; }
# sha256 por Python: el Git Bash del runner windows-latest no trae `shasum` (corrida
# 40520030467), y ahi las dos llamadas daban "" y un
# "no cambia nada" pasaba comparando vacio con vacio.
hash_() { python3 -c 'import hashlib,sys; print(hashlib.sha256(sys.stdin.buffer.read()).hexdigest())'; }
hash() { hash_ < "$1"; }
unset CLAUDE_CODE_SESSION_ID CLAUDE_PROJECT_DIR

VIEJO_1='1. Read `memory/_pendientes.md` — open action items'
VIEJO_2='2. Read `memory/_learnings.md` — consult before making changes'
puente() { # $1 = ruta, $2.. = lineas bajo "At session start"
  local p="$1"; shift
  { printf '# Demo — Memory Bridge\n\nThis project uses project-local memory.\n\n## At session start\n'
    printf '%s\n' "$@"
    printf '\n## During execution\n- New learning → `learning.add` event\n\n## Index\n- `memory/_pendientes.md` — open action items\n'
  } > "$p"
}

echo "== 1. puente viejo exacto =="
B="$T/b1.md"; puente "$B" "$VIEJO_1" "$VIEJO_2"
cp "$B" "$T/b1.orig"
O=$(python3 "$BIN/update-puente.py" "$B")
chk "imprime ACTUALIZADO" "ACTUALIZADO" "$(printf '%s\n' "$O" | head -1)"
chk "y dice que sustitucion aplico (2.137.0)" "SUST tier2 MEMORY.md.pre-2.64.2" "$(printf '%s\n' "$O" | sed -n 2p)"
chk "ya no manda hacer Read de _pendientes.md" "0" "$(grep -c '^1\. Read `memory/_pendientes.md`' "$B")"
chk "ya no manda hacer Read de _learnings.md" "0" "$(grep -c '^2\. Read `memory/_learnings.md`' "$B")"
chk "manda /status-3t" "1" "$(grep -c '^1\. Run `/status-3t`.*Do NOT read' "$B")"
chk "manda grep" "1" "$(grep -c '^2\. Look things up with `grep -i' "$B")"
chk "el resto queda igual (lineas de fuera del par)" "$(grep -v '^[12]\. ' "$T/b1.orig" | hash_)" "$(grep -v '^[12]\. ' "$B" | hash_)"
chk "la linea de Index con _pendientes.md sigue" "1" "$(grep -c '^- `memory/_pendientes.md` — open action items$' "$B")"
chk "deja copia identica al original" "$(hash "$T/b1.orig")" "$(hash "$T/MEMORY.md.pre-2.64.2")"
chk "sin ficheros temporales" "0" "$(ls "$T" | grep -c 'tmp-')"

echo "== 3. idempotencia, dry-run, fichero que falta =="
H=$(hash "$B")
O=$(python3 "$BIN/update-puente.py" "$B")
chk "segunda corrida: sin salida" "" "$O"
chk "segunda corrida: mismo hash" "$H" "$(hash "$B")"
D="$T/b3.md"; puente "$D" "$VIEJO_1" "$VIEJO_2"; H=$(hash "$D")
O=$(python3 "$BIN/update-puente.py" "$D" --dry-run)
chk "dry-run: dice ACTUALIZARIA" "ACTUALIZARIA" "$O"
chk "dry-run: no escribe" "$H" "$(hash "$D")"
python3 "$BIN/update-puente.py" "$T/no-existe.md" >/dev/null 2>&1; chk "fichero que falta: sale 0" "0" "$?"
python3 "$BIN/update-puente.py" >/dev/null 2>&1; chk "sin argumento: sale 2" "2" "$?"

echo "== 2. puentes editados a mano: no se tocan =="
caso() { # $1 = nombre, $2.. = lineas
  local n="$1"; shift
  local f="$T/e-$n.md"; puente "$f" "$@"; local h; h=$(hash "$f")
  local o; o=$(python3 "$BIN/update-puente.py" "$f")
  chk "$n: sin salida" "" "$o"
  chk "$n: mismo contenido" "$h" "$(hash "$f")"
}
caso linea2-propia "$VIEJO_1" '2. Read `memory/_learnings.md` — consult before modifying plugin structure'
caso otro-idioma '1. Read `memory/_pendientes.md` — pendientes abiertos' "$VIEJO_2"
caso par-separado "$VIEJO_1" 'Nota mia.' "$VIEJO_2"
caso una-sola-linea "$VIEJO_1"
caso orden-invertido "$VIEJO_2" "$VIEJO_1"
caso ya-nuevo '1. Run `/status-3t` — counts' '2. Look things up with `grep -i "<term>" memory/_pendientes.md`'
CR="$T/e-crlf.md"; puente "$CR" "$VIEJO_1" "$VIEJO_2"; sed -i.bak 's/$/\r/' "$CR"; rm -f "$CR.bak"; H=$(hash "$CR")
O=$(python3 "$BIN/update-puente.py" "$CR")
chk "crlf: sin salida" "" "$O"
chk "crlf: mismo contenido" "$H" "$(hash "$CR")"

echo "== 4. extremo a extremo con session-start.sh (copia, HOME falso) =="
HOME_F="$T/home"; P="$T/proyecto"; mkdir -p "$P/memory/sessions" "$P/memory/.journal/pending"
printf -- '---\ntype: index\n---\n# Pendientes\n\n## Alta prioridad\n\n## Media prioridad\n\n## Baja prioridad\n' > "$P/memory/_pendientes.md"
ENC=$(echo "$P" | sed 's/[^A-Za-z0-9]/-/g')
AUTO="$HOME_F/.claude/projects/$ENC/memory"; mkdir -p "$AUTO"
puente "$AUTO/MEMORY.md" "$VIEJO_1" "$VIEJO_2"
arranque() { printf '%s' "{\"cwd\":\"$P\",\"source\":\"startup\",\"hook_event_name\":\"SessionStart\"}" \
  | HOME="$HOME_F" CLAUDE_PLUGIN_ROOT="$PLUGIN_ROOT" bash "$BIN/session-start.sh" 2>/dev/null; }
arranque > "$T/o1"
chk "el aviso sale" "1" "$(grep -c 'PUENTE ACTUALIZADO' "$T/o1")"
chk "grep: el puente tiene /status-3t" "1" "$(grep -c 'Run `/status-3t`' "$AUTO/MEMORY.md")"
chk "grep: el puente ya no manda Read de los indices" "0" "$(grep -c '^[12]\. Read `memory/_' "$AUTO/MEMORY.md")"
arranque > "$T/o2"
chk "segundo arranque: sin aviso" "0" "$(grep -c 'PUENTE ACTUALIZADO' "$T/o2")"
puente "$AUTO/MEMORY.md" "$VIEJO_1" '2. Read `memory/_learnings.md` — mi linea propia'; H=$(hash "$AUTO/MEMORY.md")
arranque > "$T/o3"
chk "editado a mano: sin aviso" "0" "$(grep -c 'PUENTE ACTUALIZADO' "$T/o3")"
chk "editado a mano: mismo contenido" "$H" "$(hash "$AUTO/MEMORY.md")"
# 2.137.0: un puente que ya tiene /status-3t y solo la linea vieja de ## Checkpoint. El aviso nombra esa
# sustitucion y su copia, no la de 2.64.2 (adversario de 2.137.0: decia «Tier 2» y una copia que no existia).
{ printf '# Demo — Memory Bridge\n\n## At session start\n1. Run `/status-3t` — x\n\n## Checkpoint\n'
  printf '%s\n' 'Use /checkpoint-3t to save progress. It will update session log, extract pendientes, update indexes, and git commit.'; } > "$AUTO/MEMORY.md"
rm -f "$AUTO/MEMORY.md.pre-2.64.2" "$AUTO/MEMORY.md.pre-2.137.0"
arranque > "$T/o4"
chk "solo Checkpoint: el aviso dice la linea de Checkpoint" "1" "$(grep -c 'su linea de ## Checkpoint dice ahora cuando NO ofrecer' "$T/o4")"
chk "solo Checkpoint: no dice Tier 2" "0" "$(grep -c 'ya no manda leer los indices Tier 2' "$T/o4")"
chk "solo Checkpoint: la copia que nombra existe" "si" "$([ -e "$AUTO/MEMORY.md.pre-2.137.0" ] && echo si || echo no)"
chk "solo Checkpoint: sin copia pre-2.64.2" "no" "$([ -e "$AUTO/MEMORY.md.pre-2.64.2" ] && echo si || echo no)"

# 2.137.0 (revisor del merge con main): memoria partida + puente ya nuevo + linea vieja de Checkpoint.
# Salen dos sustituciones (partida y checkpoint) y el arranque tiene que avisar de las DOS.
mkdir -p "$P/memory/_learnings"; printf '# QR\n' > "$P/memory/_learnings/quick-reference.md"
{ printf '# Demo — Memory Bridge\n\n## At session start\n'
  printf '%s\n' "1. Run \`/status-3t\` — counts of open action items, plus the ones due. Do NOT read \`memory/_pendientes.md\` or \`memory/_learnings.md\` whole: they grow without limit"
  printf '%s\n' "2. Look things up with \`grep -i \"<term>\" memory/_pendientes.md memory/_learnings.md\` — consult before making changes"
  printf '\n## Checkpoint\n%s\n' 'Use /checkpoint-3t to save progress. It will update session log, extract pendientes, update indexes, and git commit.'; } > "$AUTO/MEMORY.md"
for c in "$AUTO"/MEMORY.md.pre-*; do [ -e "$c" ] && mv "$c" "$T/"; done
arranque > "$T/o5"
chk "partida + Checkpoint: avisa de la memoria partida" "1" "$(grep -c 'busca tambien en memory/_learnings/' "$T/o5")"
chk "partida + Checkpoint: avisa de la linea de Checkpoint" "1" "$(grep -c 'su linea de ## Checkpoint dice ahora cuando NO ofrecer' "$T/o5")"
chk "partida + Checkpoint: las dos copias existen" "si si" "$([ -e "$AUTO/MEMORY.md.pre-2.134.0" ] && echo si || echo no) $([ -e "$AUTO/MEMORY.md.pre-2.137.0" ] && echo si || echo no)"
mv "$P/memory/_learnings" "$T/_learnings-partida"

echo "== 5. 2.137.0: la linea vieja de ## Checkpoint dice cuando NO ofrecer /checkpoint-3t =="
CK_OLD='Use /checkpoint-3t to save progress. It will update session log, extract pendientes, update indexes, and git commit.'
puente_ck() { # $1 = ruta, $2 = linea bajo "## Checkpoint", $3.. = lineas bajo "At session start"
  local p="$1" ck="$2"; shift 2
  { printf '# Demo — Memory Bridge\n\n## At session start\n'; printf '%s\n' "$@"
    printf '\n## Checkpoint\n%s\n\n## Index\n- x\n' "$ck"; } > "$p"
}
D4="$T/d4"; mkdir -p "$D4"; B="$D4/MEMORY.md"; puente_ck "$B" "$CK_OLD" "1. Run /status-3t"
cp "$B" "$T/b5.orig"
O5=$(python3 "$BIN/update-puente.py" "$B")
chk "solo la linea de Checkpoint: ACTUALIZADO" "ACTUALIZADO" "$(printf '%s\n' "$O5" | head -1)"
chk "  y nombra solo esa sustitucion y su copia" "SUST checkpoint MEMORY.md.pre-2.137.0" "$(printf '%s\n' "$O5" | sed 1d)"
chk "el texto nuevo dice no ofrecerlo al terminar cada tarea" "1" "$(grep -c 'Do not offer it at the end of every task' "$B")"
chk "la linea vieja ya no esta" "0" "$(grep -cF "$CK_OLD" "$B")"
chk "copia pre-2.137.0 con el original" "$(hash "$T/b5.orig")" "$(hash "$D4/MEMORY.md.pre-2.137.0" 2>/dev/null)"
chk "sin copia pre-2.64.2 (esa sustitucion no aplico)" "no" "$([ -e "$D4/MEMORY.md.pre-2.64.2" ] && echo si || echo no)"
chk "el resto del puente igual" "$(grep -vF "$CK_OLD" "$T/b5.orig" | hash_)" "$(grep -v 'Do not offer it at the end of every task' "$B" | hash_)"
chk "segunda corrida: no escribe" "" "$(python3 "$BIN/update-puente.py" "$B")"
D5="$T/d5"; mkdir -p "$D5"; B="$D5/MEMORY.md"; puente_ck "$B" "$CK_OLD" "$VIEJO_1" "$VIEJO_2"
O6=$(python3 "$BIN/update-puente.py" "$B")
chk "las dos sustituciones juntas: ACTUALIZADO" "ACTUALIZADO" "$(printf '%s\n' "$O6" | head -1)"
chk "  nombra las dos" "2" "$(printf '%s\n' "$O6" | grep -c '^SUST ')"
chk "  las dos aplicadas" "1 1" "$(grep -c 'Run `/status-3t`' "$B") $(grep -c 'Do not offer it at the end of every task' "$B")"
chk "  las dos copias" "si si" "$([ -e "$D5/MEMORY.md.pre-2.64.2" ] && echo si || echo no) $([ -e "$D5/MEMORY.md.pre-2.137.0" ] && echo si || echo no)"
D6="$T/d6"; mkdir -p "$D6"; B="$D6/MEMORY.md"; puente_ck "$B" "Use /checkpoint-3t to save progress (mi version)." "1. Run /status-3t"
H=$(hash "$B")
chk "linea de Checkpoint editada a mano: no se toca" "" "$(python3 "$BIN/update-puente.py" "$B")"
chk "  mismo contenido" "$H" "$(hash "$B")"
chk "  sin copia" "no" "$([ -e "$D6/MEMORY.md.pre-2.137.0" ] && echo si || echo no)"
chk "la plantilla de setup-memory lleva el texto nuevo" "1" "$(grep -c 'Do not offer it at the end of every task' "$PLUGIN_ROOT/commands/setup-memory.md")"
chk "y la de migrate" "1" "$(grep -c 'Do not offer it at the end of every task' "$PLUGIN_ROOT/commands/migrate.md")"
chk "el texto nuevo de update-puente es el de la plantilla" "1" "$(python3 -c 'import importlib.util,sys; s=importlib.util.spec_from_file_location("u",sys.argv[1]); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); print(int(m.NUEVO_CK.strip() in open(sys.argv[2],encoding="utf-8").read()))' "$BIN/update-puente.py" "$PLUGIN_ROOT/commands/setup-memory.md")"

echo "== 5. memoria partida (2.134.0): el grep del puente mira tambien memory/_learnings/ =="
NUEVO_1='1. Run `/status-3t` — counts of open action items, plus the ones due. Do NOT read `memory/_pendientes.md` or `memory/_learnings.md` whole: they grow without limit'
NUEVO_2='2. Look things up with `grep -i "<term>" memory/_pendientes.md memory/_learnings.md` — consult before making changes'
G="$T/p1.md"; puente "$G" "$NUEVO_1" "$NUEVO_2"; HG=$(hash "$G")
chk "sin --partida: el puente nuevo no cambia" "" "$(python3 "$BIN/update-puente.py" "$G")"
chk "sin --partida: mismo contenido" "$HG" "$(hash "$G")"
cp "$G" "$T/p1.orig"
OP=$(python3 "$BIN/update-puente.py" "$G" --partida)
chk "con --partida: imprime ACTUALIZADO-PARTIDA" "ACTUALIZADO-PARTIDA" "$(printf '%s\n' "$OP" | head -1)"
chk "  y la sustitucion partida con su copia (2.137.0)" "SUST partida MEMORY.md.pre-2.134.0" "$(printf '%s\n' "$OP" | sed 1d)"
chk "la linea 2 busca en memory/_learnings/" "1" "$(grep -c '^2\. Look things up with `grep -i "<term>" memory/_pendientes.md memory/_learnings.md memory/_learnings/\*.md 2>/dev/null`' "$G")"
chk "la linea 1 no cambia" "1" "$(grep -cxF "$NUEVO_1" "$G")"
chk "el resto queda igual" "$(grep -v '^2\. ' "$T/p1.orig" | hash_)" "$(grep -v '^2\. ' "$G" | hash_)"
chk "copia MEMORY.md.pre-2.134.0 identica al de antes" "$(hash "$T/p1.orig")" "$(hash "$T/MEMORY.md.pre-2.134.0")"
chk "segunda corrida: no escribe" "" "$(python3 "$BIN/update-puente.py" "$G" --partida)"
V="$T/p2.md"; puente "$V" "$VIEJO_1" "$VIEJO_2"
OV=$(python3 "$BIN/update-puente.py" "$V" --partida)
chk "puente viejo con --partida: salta directo al texto partido" "ACTUALIZADO" "$(printf '%s\n' "$OV" | head -1)"
chk "  y nombra la sustitucion tier2 (2.137.0)" "SUST tier2 MEMORY.md.pre-2.64.2" "$(printf '%s\n' "$OV" | sed 1d)"
chk "y su linea 2 busca en memory/_learnings/" "1" "$(grep -c 'memory/_learnings/\*.md' "$V")"
# El comando del puente, tal cual, en una memoria partida y en una entera.
cmd=$(sed -n 's/^2\. Look things up with `\(.*\)` — consult.*/\1/p' "$G" | sed 's/<term>/palabraclave/')
MP="$T/mp"; mkdir -p "$MP/memory/_learnings"; printf -- '# P\n' > "$MP/memory/_pendientes.md"; printf -- '# L\n' > "$MP/memory/_learnings.md"
printf -- '1. **palabraclave** — en el sub-indice\n' > "$MP/memory/_learnings/quick-reference.md"
chk "el grep del puente encuentra lo del sub-indice" "1" "$(cd "$MP" && bash -c "$cmd" | grep -c 'quick-reference.md')"
ME="$T/me"; mkdir -p "$ME/memory"; printf -- '# P\npalabraclave\n' > "$ME/memory/_pendientes.md"; printf -- '# L\n' > "$ME/memory/_learnings.md"
chk "y en una memoria entera no escupe errores" "" "$(cd "$ME" && bash -c "$cmd" 2>&1 >/dev/null)"
# Extremo a extremo: el arranque pasa --partida solo si la memoria esta partida.
puente "$AUTO/MEMORY.md" "$NUEVO_1" "$NUEVO_2"
arranque > "$T/o4"
chk "arranque, memoria entera: el puente nuevo no cambia" "0" "$(grep -c 'memory/_learnings/' "$AUTO/MEMORY.md")"
mkdir -p "$P/memory/_learnings"; printf -- '---\ntype: index\n---\n# QR\n\n## Quick Reference\n\n1. **x** — y\n' > "$P/memory/_learnings/quick-reference.md"
arranque > "$T/o5"
chk "arranque, memoria partida: avisa" "1" "$(grep -c 'busca tambien en memory/_learnings/' "$T/o5")"
chk "arranque, memoria partida: el puente busca en memory/_learnings/" "1" "$(grep -c 'memory/_learnings/\*.md' "$AUTO/MEMORY.md")"

echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
