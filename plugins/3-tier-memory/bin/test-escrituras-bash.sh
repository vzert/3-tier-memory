#!/usr/bin/env bash
# 2.130.0 (p-35c3a70dee): stamp-hilo.py sella la ficha que la sesion escribio con la ruta en una
# variable, o que creo desde Python, y sigue sin sellar la que solo leyo.
#
# Uso: test-escrituras-bash.sh      (exit 0 = todo pasa)
# sella-huellas: no (trabaja en un temporal)
set -u
BIN="$(cd "$(dirname "$0")" && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
unset CLAUDE_CODE_SESSION_ID CLAUDE_PROJECT_DIR
export PYTHONIOENCODING=utf-8
python3 - "$BIN" "$T" <<'PY'
import json, os, subprocess, sys
BIN, T = sys.argv[1:]
sys.path.insert(0, BIN)
import pendientes_afines as af
NUEVA, VIEJA = "2026-10-14-hoy", "2026-10-13-ayer"
bien = mal = 0


def chk(que, espera, sale):
    global bien, mal
    if espera == sale:
        bien += 1
        print("  ok ", que)
    else:
        mal += 1
        print(f"  FALLA {que}: esperaba {espera!r}, salio {sale!r}")


def transcripcion(cmd, resultado=None, error=False):
    p = os.path.join(T, "t.jsonl")
    filas = [{"type": "user", "timestamp": "2026-10-14T15:00:00Z", "message": {"role": "user", "content":
              f"Retomamos: demo.\n\nLee memory/sessions/{VIEJA}.md para el contexto completo.\n\nProximo paso: p-aaaaaaaaaa."}},
             {"type": "assistant", "timestamp": "2026-10-14T15:10:00Z", "message": {"content": [
                 {"type": "tool_use", "id": "b1", "name": "Bash", "input": {"command": cmd}}]}}]
    if resultado is not None:
        filas.append({"type": "user", "timestamp": "2026-10-14T15:10:05Z", "message": {"content": [
            {"type": "tool_result", "tool_use_id": "b1", "is_error": error, "content": resultado}]}})
    with open(p, "w", encoding="utf-8") as fh:
        fh.write("".join(json.dumps(x) + "\n" for x in filas))
    return p


def caso(que, cmd, nueva, vieja, **kw):
    """`nueva`/`vieja`: si cada ficha cuenta como escrita por ese comando."""
    t = transcripcion(cmd, **kw)
    chk(que, (nueva, vieja), tuple(af.escribio_la_ficha(t, n + ".md") for n in (NUEVA, VIEJA)))


V = f"M=$PWD/memory; SL={NUEVA}; F=$M/sessions/$SL.md; OLD=$M/sessions/{VIEJA}.md\n"
CUERPO = " <<'E'\n# x\nE\n"
print("== 1. la ruta va en una variable: escribir cuenta ==")
caso("cat > \"$F\"", V + 'cat > "$F"' + CUERPO, True, False)
caso("cat > $F con ${}", V + "cat > ${F}" + CUERPO, True, False)
caso("el slug en variable, la ruta en el destino", f"SL={NUEVA}\ncat > memory/sessions/$SL.md" + CUERPO, True, False)
caso("tee -a \"$F\"", V + 'echo x | tee -a "$F" >/dev/null', True, False)
caso("asignacion con export", f"export S={NUEVA}\ncat > memory/sessions/$S.md" + CUERPO, True, False)
caso("dentro de un if", V + 'if [ ! -e "$F" ]; then cat > "$F"' + CUERPO + "fi", True, False)
caso("dentro de $( )", V + 'R=$(echo x > "$F"; echo ok)', True, False)
caso("tras un commit con heredoc en $( )", V + "git commit -m \"$(cat <<'X'\nit's (a) test\nX\n)\"\ncat > $F" + CUERPO, True, False)
caso("tras un case", V + "case $1 in a) echo 1;; b) echo 2;; esac\ncat > $F" + CUERPO, True, False)
caso("la nueva y la anterior: lee una, escribe la otra", V + 'cat "$OLD"; cat > "$F"' + CUERPO, True, False)
caso("cat $OLD > $F", V + "cat $OLD > $F", True, False)
caso("la variable cambia: vale la ultima", V + "F=$OLD; cat $F; F=$M/sessions/$SL.md; cat > $F" + CUERPO, True, False)

print("== 2. leer no es escribir ==")
caso("cat \"$OLD\" con otra redireccion", V + 'cat "$OLD" > /tmp/x; grep -c a "$F" 2>/dev/null', False, False)
caso("cat < $OLD", V + "cat < $OLD", False, False)
caso("el valor de otra variable no se mezcla", V + "X=/tmp/x; cat $F $OLD > $X", False, False)
caso("[[ $F > $OLD ]] compara", V + "[[ $F > $OLD ]] && echo si", False, False)
caso("comillas simples: no hay variable", V + "echo '> $F'; echo \"a > $F\"", False, False)
caso("un comentario", V + "ls # cat > $F", False, False)
caso("el cuerpo de un heredoc no son comandos", V + "cat > /tmp/x.sh <<'E'\ncat > $OLD\nE\n", False, False)
caso("variable sin valor conocido", "cat > $F" + CUERPO + f"cat memory/sessions/{NUEVA}.md", False, False)
caso("reasignada con condicion: no se sabe", V + '[ -f "$F" ] || F=$OLD\ncat > $F' + CUERPO, False, False)
caso("variable de un bucle: no se sabe", V + "for F in a b; do cat > $F" + CUERPO + "done", False, False)
caso("la de un subshell no sale", V + "(F=$OLD); X=$F; cat > $X" + CUERPO, True, False)
caso("comillas sin cerrar: no se lee nada", V + "cat > $F; echo 'x", False, False)
caso("not-sessions/ no es sessions/", f"SL={NUEVA}; cat > memory/not-sessions/$SL.md" + CUERPO + "ls sessions", False, False)

print("== 3. creada desde Python ==")
PY3 = "python3 - <<'E'\n"
caso("open(p,'w') con la ruta en una variable", V + PY3 + f"p='memory/sessions/{NUEVA}.md'\nopen(p,'w').write('x')\nE\n", True, False)
caso("f-string y os.environ de un export", f"export S={NUEVA}\n" + PY3 + "import os\nS=os.environ['S']\nopen(f'memory/sessions/{S}.md','x').write('x')\nE\n", True, False)
caso("sin export, Python no la ve", f"S={NUEVA}\n" + PY3 + "import os\nS=os.environ['S']\nopen(f'memory/sessions/{S}.md','x').write('x')\nE\n", False, False)
caso("sys.argv", V + "python3 - \"$F\" 7 <<'E'\nimport sys\np,n=sys.argv[1:]\nwith open(p,'w') as fh: fh.write('x')\nE\n", True, False)
caso("Path.write_text", V + PY3 + f"from pathlib import Path\n(Path('memory/sessions')/'{NUEVA}.md').write_text('x')\nE\n", True, False)
caso("python3 -c", V + f"python3 -c \"open('memory/sessions/$SL.md','w').write('x')\"", True, False)
caso("heredoc sin comillas: lo expande el shell", V + "python3 - <<E\nopen('$F','w').write('x')\nE\n", True, False)
caso("crea la nueva y corrige la anterior", V + PY3 + f"open('memory/sessions/{NUEVA}.md','w').write('x')\n"
     f"p='memory/sessions/{VIEJA}.md'; s=open(p).read()\nopen(p,'w').write(s+'y')\nE\n", True, False)
caso("solo la lee", V + PY3 + f"p='memory/sessions/{VIEJA}.md'; s=open(p).read()\nopen('/tmp/x','w').write(s)\nE\n", False, False)
caso("el parametro de una funcion no es la global", V + PY3 + f"p='memory/sessions/{VIEJA}.md'\ndef w(p): open(p,'w').write('x')\nw('/tmp/x')\nE\n", False, False)
caso("un heredoc que no va a Python", V + f"cat > /tmp/x.py <<'E'\nopen('memory/sessions/{NUEVA}.md','w')\nE\n", False, False)

print("== 4. el resultado del comando ==")
W = V + 'cat > "$F"' + CUERPO
caso("salio con codigo 1 despues de escribir", W, True, False, resultado="Exit code 1\nSALTADO", error=True)
caso("el usuario lo rechazo", W, False, False, resultado="The user doesn't want to proceed with this tool use.", error=True)
X = PY3 + f"p='memory/sessions/{VIEJA}.md'\nopen(p,'x').write('x')\nE\n"
caso("open(p,'x') sobre la de otra sesion", X, False, False,
     resultado="Traceback (most recent call last):\nFileExistsError: x\nseguimos")
caso("en curso, sin resultado todavia", W, True, False)

print("== 5. stamp-hilo.py de punta a punta ==")
M = os.path.join(T, "memory", "sessions")
os.makedirs(M)
def sella(cmd, slug):
    f = os.path.join(M, slug + ".md")
    with open(f, "w", encoding="utf-8") as fh:
        fh.write("---\ntype: session\ndate: 2026-10-14\n---\n# x\n")
    r = subprocess.run([sys.executable, os.path.join(BIN, "stamp-hilo.py"), f, "--transcript", transcripcion(cmd)],
                       capture_output=True, text=True, encoding="utf-8")
    return r.stdout.strip(), "hilo_paso: p-aaaaaaaaaa" in open(f, encoding="utf-8").read()
C = V + 'cat "$OLD"; cat > "$F"' + CUERPO
chk("sella la nueva", ("sellado=1 motivo=sellada", True), sella(C, NUEVA))
chk("no sella la anterior, leida en el mismo comando",
    ("sellado=0 motivo=la-ficha-no-es-de-esa-transcripcion", False), sella(C, VIEJA))

print(f"\npass={bien} fail={mal}")
sys.exit(bool(mal))
PY
