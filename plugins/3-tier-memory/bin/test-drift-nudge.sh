#!/bin/bash
# Prueba de bin/journal-drift-nudge.sh (UserPromptSubmit) — la entrega REAL del aviso de deriva.
#
# Motivo (2026-09-14): un hook PreToolUse/PostToolUse que solo imprime texto plano con exit 0 no
# llega al agente (medido con `claude -p`, ver journal-guard.sh). UserPromptSubmit SI entrega —
# mismo canal que bin/recall.sh, que se ve en cada turno. Este hook corre `journal-compact.py
# --check-drift` (ya existia) en ese canal, en vez de solo en el arranque de la sesion (que solo
# se ve UNA vez y puede llegar despues de que un checkpoint ya resello la linea base).
#
# No prueba que Claude Code entregue additionalContext de verdad: eso ya se midio por separado
# con `claude -p` fuera de este arnes. Prueba que el SCRIPT decide bien: avisa cuando hay deriva,
# calla cuando no, no repite, y comparte la compuerta con bash-journal-nudge.sh sin duplicar logica.
set -e
BIN="$(cd "$(dirname "$0")" && pwd)"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
pass=0; fail=0
chk() { if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "  ok  $1"; else fail=$((fail+1)); echo "  FALLA $1: esperaba '$2', salio '$3'"; fi; }

P="$T/proj"; mkdir -p "$P/memory/pendientes" "$P/memory/.journal"
printf -- '---\ntype: index\n---\n# Pendientes\n\n## Media prioridad\n\n' > "$P/memory/_pendientes.md"

prompt() {   # simula un UserPromptSubmit -> AVISA|callado
  J=$(python3 -c "import json,sys;print(json.dumps({'hook_event_name':'UserPromptSubmit','cwd':sys.argv[1],'prompt':'hola'}))" "$P")
  O=$(printf '%s' "$J" | CLAUDE_PROJECT_DIR="$P" bash "$BIN/journal-drift-nudge.sh" 2>/dev/null)
  [ -n "$O" ] && echo AVISA || echo callado
}

echo "== sella la linea base antes de empezar =="
python3 "$BIN/journal-compact.py" --memory-dir "$P/memory" --check-drift >/dev/null 2>&1

echo "== sin cambios: callado en cada prompt =="
chk "primer prompt sin deriva" callado "$(prompt)"
chk "segundo prompt sin deriva" callado "$(prompt)"

echo "== escritura a mano entre dos prompts: avisa en el SIGUIENTE, no antes =="
printf -- '- [ ] a mano en medio de la sesion\n' >> "$P/memory/_pendientes.md"
chk "el prompt siguiente SI avisa"       AVISA   "$(prompt)"
chk "y no se repite en el prompt de despues" callado "$(prompt)"

echo "== --reseal (reparacion manual deliberada) tambien lo consume aqui =="
printf -- '- [ ] reparacion manual\n' >> "$P/memory/_pendientes.md"
R=$(python3 "$BIN/journal-compact.py" --memory-dir "$P/memory" --reseal 2>&1)
chk "reseal acepta el cambio" "1" "$(printf '%s' "$R" | grep -c 'aceptados como linea base')"
chk "y el prompt siguiente calla" callado "$(prompt)"

echo "== un proyecto sin .journal/ no ve nada (mismo criterio que bash-journal-nudge.sh) =="
Q="$T/sinjournal"; mkdir -p "$Q/memory"
printf -- '# Pendientes\n' > "$Q/memory/_pendientes.md"
J=$(python3 -c "import json,sys;print(json.dumps({'hook_event_name':'UserPromptSubmit','cwd':sys.argv[1],'prompt':'hola'}))" "$Q")
O=$(printf '%s' "$J" | CLAUDE_PROJECT_DIR="$Q" bash "$BIN/journal-drift-nudge.sh" 2>/dev/null)
chk "sin .journal/ -> callado" callado "$([ -n "$O" ] && echo AVISA || echo callado)"

echo "== sin sistema de memoria: no revienta =="
Z="$T/vacio"; mkdir -p "$Z"
J=$(python3 -c "import json,sys;print(json.dumps({'hook_event_name':'UserPromptSubmit','cwd':sys.argv[1],'prompt':'hola'}))" "$Z")
set +e
O=$(printf '%s' "$J" | CLAUDE_PROJECT_DIR="$Z" bash "$BIN/journal-drift-nudge.sh" 2>&1); RC=$?
set -e
chk "exit 0"            "0" "$RC"
chk "sin salida"         ""  "$O"

echo "== bash-journal-nudge.sh (PostToolUse) YA NO comparte esta ruta: 2.24.1 le quito la llamada =="
# Antes (2.13.4-2.24.0) los dos hooks compartian drift-gate.sh. Ganaba SIEMPRE el de PostToolUse
# porque corre en el mismo turno que la escritura, antes de que exista turno siguiente — y
# --check-drift resella al detectar, asi que el aviso real nunca llegaba a nadie. Se prueba lo
# contrario de lo que probaba esta seccion hasta 2.24.0: que ya NO lo sourcea.
chk "bash-journal-nudge.sh YA NO sourcea drift-gate.sh" "0" "$(grep -c 'source.*drift-gate.sh' "$BIN/bash-journal-nudge.sh")"
chk "journal-drift-nudge.sh sourcea drift-gate.sh" "1" "$(grep -c 'source.*drift-gate.sh' "$BIN/journal-drift-nudge.sh")"

echo "== ronda 8: el orden REAL de una sesion — escritura por Bash, su PostToolUse, y el prompt siguiente =="
# Esto es lo que ninguna de las dos suites anteriores ejercitaba: test-drift-nudge.sh nunca corria
# el PostToolUse de Bash, y test-bash-nudge.sh nunca corria journal-drift-nudge.sh despues. Cada
# una probaba su hook aislado. La carrera solo aparece con las DOS, en este orden, sobre el MISMO
# proyecto — que es exactamente como pasa en una sesion real.
W="$T/carrera"; mkdir -p "$W/memory/pendientes" "$W/memory/.journal"
printf -- '---\ntype: index\n---\n# Pendientes\n\n## Media prioridad\n\n' > "$W/memory/_pendientes.md"
python3 "$BIN/journal-compact.py" --memory-dir "$W/memory" --check-drift >/dev/null 2>&1

# 1) Bash escribe un indice a mano.
printf -- '- [ ] a mano, en medio de la sesion\n' >> "$W/memory/_pendientes.md"

# 2) Su PostToolUse corre EN EL MISMO TURNO, antes de que exista un turno siguiente.
JPOST=$(python3 -c "import json,sys;print(json.dumps({'hook_event_name':'PostToolUse','tool_name':'Bash','cwd':sys.argv[1],'tool_input':{'command':'echo x >> memory/_pendientes.md'}}))" "$W")
OPOST=$(printf '%s' "$JPOST" | CLAUDE_PROJECT_DIR="$W" bash "$BIN/bash-journal-nudge.sh" 2>/dev/null)
chk "el PostToolUse de Bash no dice nada (no entrega igual)" "" "$OPOST"

# 3) El prompt SIGUIENTE de la misma sesion dispara journal-drift-nudge.sh (UserPromptSubmit).
JPROMPT=$(python3 -c "import json,sys;print(json.dumps({'hook_event_name':'UserPromptSubmit','cwd':sys.argv[1],'prompt':'hola'}))" "$W")
OPROMPT=$(printf '%s' "$JPROMPT" | CLAUDE_PROJECT_DIR="$W" bash "$BIN/journal-drift-nudge.sh" 2>/dev/null)
chk "el prompt siguiente SI avisa (el PostToolUse no se lo comio)" "1" "$([ -n "$OPROMPT" ] && echo 1 || echo 0)"

# Control: si se repitiera el prompt, ya no deberia avisar (se resello en el paso 3).
JPROMPT2=$(python3 -c "import json,sys;print(json.dumps({'hook_event_name':'UserPromptSubmit','cwd':sys.argv[1],'prompt':'hola de nuevo'}))" "$W")
OPROMPT2=$(printf '%s' "$JPROMPT2" | CLAUDE_PROJECT_DIR="$W" bash "$BIN/journal-drift-nudge.sh" 2>/dev/null)
chk "y no se repite en el prompt de despues" "" "$OPROMPT2"

echo "== F2b: la compuerta mira el mismo conjunto que sella el compactador =="
# Memoria real mas grande (2026-12-21): `_efficacy-notes.md` y `pendientes/2026-05-archived-trackA.md`
# entraban en el glob viejo pero no son indices; el conteo nunca cuadraba y --check-drift corria en cada
# mensaje. Un python3 de mentira en el PATH cuenta las llamadas a --check-drift.
SHIM="$T/shim"; mkdir -p "$SHIM"; LLAM="$T/llamadas"; REALPY=$(command -v python3)
printf '#!/bin/bash\nfor a in "$@"; do [ "$a" = --check-drift ] && echo x >> "%s"; done\nexec "%s" "$@"\n' "$LLAM" "$REALPY" > "$SHIM/python3"
chmod +x "$SHIM/python3"
atrasar() {   # todo memory/ (menos .journal) 60 s antes del sello, como una memoria que nadie toco
  python3 -c "
import os,sys
m=sys.argv[1]; b=os.stat(m+'/.journal/fingerprints.json').st_mtime-60
for r,d,f in os.walk(m):
    d[:]=[x for x in d if x!='.journal']
    for n in f: os.utime(os.path.join(r,n),(b,b))" "$1"
}
nueva() {   # $1 = carpeta; memoria con 3 indices y un mensual, sellada y atrasada
  mkdir -p "$1/memory/pendientes" "$1/memory/.journal"
  printf -- '---\ntype: index\n---\n# Pendientes\n\n## Media prioridad\n\n' > "$1/memory/_pendientes.md"
  printf -- '# Learnings\n' > "$1/memory/_learnings.md"
  printf -- '# Plans\n' > "$1/memory/_plans-index.md"
  printf -- '# 2026-12\n' > "$1/memory/pendientes/2026-12.md"
  python3 "$BIN/journal-compact.py" --memory-dir "$1/memory" --check-drift >/dev/null 2>&1
  atrasar "$1/memory"
}
gate() {   # $1 = carpeta -> "AVISA|callado llamadas=N"
  : > "$LLAM"
  local J O
  J=$(python3 -c "import json,sys;print(json.dumps({'session_id':'s','cwd':sys.argv[1],'prompt':'hola'},separators=(',',':')))" "$1")
  O=$(printf '%s' "$J" | PATH="$SHIM:$PATH" CLAUDE_PROJECT_DIR="$1" bash "$BIN/journal-drift-nudge.sh" 2>/dev/null)
  printf '%s llamadas=%s' "$([ -n "$O" ] && echo AVISA || echo callado)" "$(wc -l < "$LLAM" | tr -d ' ')"
}
G="$T/f2b-base"; nueva "$G"
chk "memoria sellada y quieta: no llama a --check-drift" "callado llamadas=0" "$(gate "$G")"
printf -- '# notas\n' > "$G/memory/_efficacy-notes.md"; printf -- '# viejo\n' > "$G/memory/pendientes/2026-05-archived-trackA.md"; atrasar "$G/memory"
chk "con archivos que no son indices: tampoco llama" "callado llamadas=0" "$(gate "$G")"
printf -- '- [ ] a mano\n' >> "$G/memory/_pendientes.md"
chk "y una escritura a mano en un indice SI avisa" "AVISA llamadas=1" "$(gate "$G")"
G="$T/f2b-borrado"; nueva "$G"; rm "$G/memory/_plans-index.md"
chk "indice sellado borrado: avisa" "AVISA llamadas=1" "$(gate "$G")"
G="$T/f2b-nuevo"; nueva "$G"; printf -- '# Research\n' > "$G/memory/_research-index.md"; atrasar "$G/memory"
chk "indice nuevo sin sellar, con mtime viejo: mira" "llamadas=1" "$(gate "$G" | sed 's/^[a-zA-Z]* //')"
G="$T/f2b-cambio"; nueva "$G"; rm "$G/memory/_plans-index.md"; printf -- '# Research\n' > "$G/memory/_research-index.md"; atrasar "$G/memory"
chk "un indice borrado y otro nuevo, mismo conteo: mira" "llamadas=1" "$(gate "$G" | sed 's/^[a-zA-Z]* //')"
G="$T/f2b-mensual"; nueva "$G"; printf -- '# 2026-11\n' > "$G/memory/pendientes/2026-11.md"; atrasar "$G/memory"
chk "mensual nuevo sin sellar, con mtime viejo: mira" "llamadas=1" "$(gate "$G" | sed 's/^[a-zA-Z]* //')"
G="$T/f2b-empate"; nueva "$G"; python3 -c "import os,sys;s=os.stat(sys.argv[1]).st_mtime;os.utime(sys.argv[2],(s,s))" "$G/memory/.journal/fingerprints.json" "$G/memory/_learnings.md"
chk "mtime igual al del sello: mira, comparacion mayor o igual" "llamadas=1" "$(gate "$G" | sed 's/^[a-zA-Z]* //')"
FPJ=memory/.journal/fingerprints.json
G="$T/f2b-basura"; nueva "$G"; python3 -c "import sys;p=sys.argv[1];b=open(p).read();open(p,'w').write(b.replace('{\n','{\n basura\n',1))" "$G/$FPJ"
JG=$(python3 -c "import json,sys;print(json.dumps({'session_id':'s','cwd':sys.argv[1]},separators=(',',':')))" "$G")
chk "huellas con una linea basura: avisa ILEGIBLE" "1" "$(printf '%s' "$JG" | CLAUDE_PROJECT_DIR="$G" bash "$BIN/journal-drift-nudge.sh" 2>/dev/null | grep -c 'ILEGIBLE')"
G="$T/f2b-sincierre"; nueva "$G"; python3 -c "import sys;p=sys.argv[1];b=open(p,'rb').read();open(p,'wb').write(b[:-1])" "$G/$FPJ"
chk "huellas sin la llave de cierre: mira" "AVISA llamadas=1" "$(gate "$G")"
G="$T/f2b-trunc"; nueva "$G"; python3 -c "import sys;p=sys.argv[1];b=open(p,'rb').read();open(p,'wb').write(b[:60])" "$G/$FPJ"
chk "huellas truncadas: mira" "AVISA llamadas=1" "$(gate "$G")"
G="$T/f2b-vacio"; nueva "$G"; : > "$G/$FPJ"
chk "huellas vacias: mira" "AVISA llamadas=1" "$(gate "$G")"
G="$T/f2b-hash"; nueva "$G"; python3 -c "import sys,re;p=sys.argv[1];b=open(p).read();open(p,'w').write(re.sub(r'\"[0-9a-f]{64}\"','\"x\"',b,count=1))" "$G/$FPJ"
chk "huella que no es sha256: mira" "llamadas=1" "$(gate "$G" | sed 's/^[a-zA-Z]* //')"
G="$T/f2b-crlf"; nueva "$G"; python3 -c "import sys;p=sys.argv[1];b=open(p,'rb').read();open(p,'wb').write(b.replace(b'\n',b'\r\n'))" "$G/$FPJ"
chk "huellas con CRLF: mira, y calla si no hay deriva" "callado llamadas=1" "$(gate "$G")"
G="$T/f2b-llaves"; mkdir -p "$G/memory/.journal"; printf -- '# notas\n' > "$G/memory/_efficacy-notes.md"; printf '{}' > "$G/$FPJ"; atrasar "$G/memory"
chk "{} sin indices: quieto" "callado llamadas=0" "$(gate "$G")"
G="$T/f2b-nounset"; nueva "$G"
chk "la compuerta se puede sourcear bajo set -u, con y sin indices" "0 0" "$(bash -uc 'source "$1/drift-gate.sh"; drift_gate_check "$2/memory" "$1" >/dev/null; echo -n "$? "; drift_gate_check "$3/memory" "$1" >/dev/null; echo -n $?' _ "$BIN" "$G" "$T/f2b-llaves" 2>&1)"
# Solo el bash 3.2 de macOS trata un arreglo vacio como "unbound variable"; desde 4.4 no. Ahi el aserto
# corre igual, pero el arnes de mutaciones lo marca no evaluable (no puede caer aunque se rompa).
if [ "${BASH_VERSINFO[0]}" -gt 4 ] || { [ "${BASH_VERSINFO[0]}" -eq 4 ] && [ "${BASH_VERSINFO[1]}" -ge 4 ]; }; then
  echo "  SKIP la compuerta se puede sourcear bajo set -u, con y sin indices: bash ${BASH_VERSION} acepta un arreglo vacio con set -u"
fi

echo
echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
