#!/usr/bin/env bash
# `regla_reescribible(..., primer_bloque=)` y `learnings-migracion --aviso` no cambian de salida.
#
# Por que existe (F1a de arranque rapido): `regla_reescribible` preguntaba, por cada regla del Quick
# Reference, si alguna linea ANTERIOR abre una valla o un bloque HTML (115 719 `re.sub` en una
# memoria grande). Ahora `primer_bloque_abierto` se calcula una vez por fichero y la funcion solo
# compara `primer_bloque < i`. La referencia lenta vive AQUI, dentro de la prueba (copia de la
# funcion de 2.124.0): se compara contra lo que daria el algoritmo anterior, no contra textos fijos.
#   1. Para cada linea de ficheros al azar (vallas, HTML, codigo en linea, CRLF, items sangrados,
#      tablas): referencia = sin `primer_bloque` = con `primer_bloque` precalculado.
#   2. `primer_bloque_abierto(lines) < i` equivale a "alguna de lines[:i] abre bloque".
#   3. `learnings-migracion --aviso` y `--estado` dan el mismo stdout, rc y arbol que con la
#      referencia puesta en lugar de `regla_reescribible`, sobre tres memorias sinteticas.
#
# Uso: test-regla-reescribible.sh   (exit 0 = todo verde; ultima linea `pass=N fail=0`)
# sella-huellas: no (solo prueba; escribe en un temporal)
set -u
BIN="$(cd "$(dirname "$0")" && pwd)"
export BIN
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
# HOME propio: ninguna prueba toca el HOME real.
export HOME="$TMP/home"; mkdir -p "$HOME"
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1

# Referencia lenta: la funcion de 2.124.0 (sin los comentarios largos). `jc` es el modulo cargado.
cat > "$TMP/ref_regla.py" <<'PY'
def regla_reescribible_ref(jc, lines, i, end, primer_bloque=None):
    f = jc.familia(lines[i])
    if not f:
        return "forma"
    if jc.ABRE_BLOQUE.match(jc.CODIGO_EN_LINEA.sub("c", lines[i])):
        return "forma"
    k = i
    while k >= 0 and jc.familia(lines[k]) == f and not jc.interrumpe_parrafo(lines[k]):
        k -= 1
    if k >= 0 and jc.familia(lines[k]) != f and not (jc.en_blanco(lines[k]) or jc.ATX.match(lines[k])):
        return "anterior"
    if i + 1 < end:
        sig = lines[i + 1]
        if not (jc.en_blanco(sig) or jc.ATX.match(sig) or jc.familia(sig) == f):
            return "bloque-multilinea"
    k = i + 1
    while k < len(lines) and jc.en_blanco(lines[k]):
        k += 1
    if k > i + 1 and k < len(lines) and lines[k][:1] in (" ", "\t"):
        return "bloque-multilinea"
    if any(jc.ABRE_BLOQUE.search(jc.CODIGO_EN_LINEA.sub("c", x)) for x in lines[:i]):
        return "codigo-antes"
    return None
PY

# Corre learnings-migracion con la referencia en lugar de regla_reescribible (ignora primer_bloque).
cat > "$TMP/lm_ref.py" <<'PY'
import importlib.util, os, sys
BIN = os.environ["BIN"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BIN)
sys.dont_write_bytecode = True
from ref_regla import regla_reescribible_ref
spec = importlib.util.spec_from_file_location("lm", os.path.join(BIN, "learnings-migracion.py"))
lm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lm)
jc = lm.compactador()
jc.regla_reescribible = lambda lines, i, end, primer_bloque=None: regla_reescribible_ref(jc, lines, i, end)
sys.argv = ["learnings-migracion.py"] + sys.argv[1:]
sys.exit(lm.main())
PY

python3 - "$TMP" <<'PY'
import importlib.util, json, os, random, shutil, subprocess, sys

for _f in (sys.stdout, sys.stderr):
    if hasattr(_f, "reconfigure"):
        _f.reconfigure(encoding="utf-8", newline="\n")

BIN = os.environ["BIN"]
TMP = sys.argv[1]
sys.path.insert(0, TMP)
sys.path.insert(0, BIN)
sys.dont_write_bytecode = True
from ref_regla import regla_reescribible_ref
spec = importlib.util.spec_from_file_location("jc", os.path.join(BIN, "journal-compact.py"))
jc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(jc)

PASS = FAIL = 0


def ok(nombre):
    global PASS
    PASS += 1
    print("  ok   " + nombre)


def bad(nombre, detalle=""):
    global FAIL
    FAIL += 1
    print("  FALLA " + nombre)
    if detalle:
        print("       " + str(detalle)[:700].replace("\n", "\n       "))


def check(nombre, real, esperado):
    if real == esperado:
        ok(nombre)
    else:
        bad(nombre, "esperado: %r\n       real:     %r" % (esperado, real))


rng = random.Random(20261220)

# ---------------------------------------------------------------- 1. lineas al azar
POOL = [
    "# Titulo", "## Quick Reference", "## Otra seccion", "", "", "   ", "\t", "texto suelto de parrafo",
    "- regla uno", "- regla dos con `codigo` en linea", "* regla con asterisco", "1. regla numerada",
    "2. otra numerada", "10. diez", "- ", "-sin espacio", "- - -", "***", "  - sangrada", "\t- con tab",
    "    codigo sangrado", "> cita", "> - cita con item", "| a | b |", "|---|---|",
    "```", "```bash", "~~~", "~~~~ py", "- ```", "- > ~~~", "1. ```", "texto con ``` a mitad",
    "- regla con `` ``` `` dentro", "- regla con `<div>` dentro", "`<b>` al inicio", "- ````bash)",
    "<div>", "<!-- comentario -->", "  <p>html sangrado</p>", "- regla <!-- regla: t#1 -->", ">   <i>",
    "- regla con marca <!-- regla: tema#3 -->", "continuacion de la regla", "   - sublista",
    "```x```", "``` y ``` fin", "> ```y``` z", "`` ``` ``", "<`a`>",   # la valla dentro de codigo en linea no abre
]


def fichero():
    n = rng.randint(3, 45)
    # al principio pocas lineas que abren bloque, para que no todo sea "codigo-antes"
    pesos = [(l, 1 if l.startswith(("```", "~~~", "<", "  <", ">   <", "- ```", "1. ```", "- >", "- ````")) else 4)
             for l in POOL]
    lineas = rng.choices([l for l, _ in pesos], weights=[w for _, w in pesos], k=n)
    if rng.random() < 0.3:
        lineas = [l + "\r" for l in lineas]
    return lineas


malos, motivos = [], {}
for n in range(1500):
    lines = fichero()
    pb = jc.primer_bloque_abierto(lines)
    for i in range(len(lines)):
        for end in {i + 1, len(lines), min(len(lines), i + 3)}:
            ref = regla_reescribible_ref(jc, lines, i, end)
            a = jc.regla_reescribible(lines, i, end)
            b = jc.regla_reescribible(lines, i, end, primer_bloque=pb)
            motivos[ref] = motivos.get(ref, 0) + 1
            if not (ref == a == b):
                malos.append((lines, i, end, ref, a, b))
check("regla_reescribible = referencia, sin y con primer_bloque, en 1 500 ficheros al azar", malos[:1], [])
# Contra la prueba vacia: tienen que salir TODOS los resultados posibles.
check("salieron todos los motivos (incluido None y codigo-antes)",
      sorted(k for k in motivos if k is not None) + ([None] if None in motivos else []),
      ["anterior", "bloque-multilinea", "codigo-antes", "forma", None])
check("hubo mas de 500 reglas reescribibles y mas de 500 con codigo-antes",
      (motivos.get(None, 0) > 500, motivos.get("codigo-antes", 0) > 500), (True, True))

# ---------------------------------------------------------------- 2. primer_bloque_abierto
malos = []
for n in range(1500):
    lines = fichero()
    pb = jc.primer_bloque_abierto(lines)
    for i in range(len(lines) + 1):
        lento = any(jc.ABRE_BLOQUE.search(jc.CODIGO_EN_LINEA.sub("c", x)) for x in lines[:i])
        if (pb < i) != lento:
            malos.append((lines, i, pb, lento))
check("primer_bloque_abierto(lines) < i = 'alguna de lines[:i] abre bloque'", malos[:1], [])
check("primer_bloque_abierto de lista vacia", jc.primer_bloque_abierto([]), 0)
check("primer_bloque_abierto sin bloques = len", jc.primer_bloque_abierto(["- a", "- b"]), 2)
# primer_bloque se pasa por fuera: la funcion no lo recalcula ni lo toca
check("primer_bloque=0 fuerza codigo-antes", jc.regla_reescribible(["- a", "", "- b"], 2, 3, primer_bloque=0), "codigo-antes")
check("primer_bloque=len no lo fuerza", jc.regla_reescribible(["- a", "", "- b"], 2, 3, primer_bloque=3), None)

# ---------------------------------------------------------------- 3. learnings-migracion, de punta a punta
def regla_qr(n, texto, marca=None):
    return "%d. **%s** — texto de la regla %d%s" % (n, texto, n, (" <!-- regla: %s -->" % marca) if marca else "")


def memoria(nombre, extra_antes="", extra_dentro="", crlf=False):
    mem = os.path.join(TMP, nombre, "memory")
    os.makedirs(os.path.join(mem, "learnings"), exist_ok=True)
    qr = []
    for n in range(1, 41):
        marca = ("tema#%d" % n) if n % 3 == 0 and n <= 30 else ("ninguna" if n % 7 == 0 else None)
        qr.append(regla_qr(n, "Regla %d" % n, marca))
        if extra_dentro and n == 20:
            qr.append(extra_dentro)
    cuerpo = ["---", "type: index", "---", "# Learnings Index", "", "## Topic Files", "| Topic | File | When |",
              "|---|---|---|", "| Tema | [[learnings/tema]] | x |", ""]
    cuerpo += extra_antes.split("\n") if extra_antes else []
    cuerpo += ["## Quick Reference — Most Critical Rules", ""] + qr + ["", "## Related", "- [[_pendientes]]", ""]
    txt = "\n".join(cuerpo)
    if crlf:
        txt = txt.replace("\n", "\r\n")
    with open(os.path.join(mem, "_learnings.md"), "w", encoding="utf-8", newline="") as fh:
        fh.write(txt)
    with open(os.path.join(mem, "_pendientes.md"), "w", encoding="utf-8", newline="") as fh:
        fh.write("---\ntype: index\n---\n# Pendientes\n\n## Alta prioridad\n\n## Related\n")
    tema = ["---", "type: learnings", "topic: tema", "---", "# Tema", "", "## Rules", ""]
    for n in range(1, 31):
        tema.append("%d. **Regla %d** — texto de la regla %d con disparadores: cuando haga algo %d." % (n, n, n, n))
    with open(os.path.join(mem, "learnings", "tema.md"), "w", encoding="utf-8", newline="") as fh:
        fh.write("\n".join(tema) + "\n")
    return mem


def arbol(d):
    out = {}
    for r, _ds, fs in os.walk(d):
        for f in fs:
            p = os.path.join(r, f)
            with open(p, "rb") as fh:
                out[os.path.relpath(p, d)] = fh.read()
    return out


def correr(script_args, mem, referencia):
    """stdout, stderr, rc y arbol tras correr el script, sobre una copia propia de `mem`."""
    copia = mem + (".ref" if referencia else ".nuevo")
    shutil.rmtree(copia, ignore_errors=True)
    shutil.copytree(mem, copia)
    cmd = ([sys.executable, os.path.join(TMP, "lm_ref.py")] if referencia
           else [sys.executable, os.path.join(BIN, "learnings-migracion.py")])
    p = subprocess.run(cmd + ["--memory-dir", copia] + script_args, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, env=dict(os.environ, BIN=BIN))
    sal = p.stdout.decode("utf-8", "replace")
    err = p.stderr.decode("utf-8", "replace").replace(copia, "<mem>")
    return sal.replace(copia, "<mem>"), err, p.returncode, arbol(copia)


CASOS = [
    ("sin bloques", {}),
    ("valla antes del Quick Reference", {"extra_antes": "```\ncodigo suelto\n```\n"}),
    ("HTML antes del Quick Reference", {"extra_antes": "<div>\nhtml\n</div>\n"}),
    ("valla en medio del Quick Reference", {"extra_dentro": "```\n- 21. dentro\n```"}),
    ("codigo en linea con < antes", {"extra_antes": "Texto con `<b>` y ``` a mitad\n"}),
    ("CRLF", {"crlf": True}),
]
avisos_con_texto = 0
bloqueadas_vistas = set()
for k_caso, (etiqueta, kw) in enumerate(CASOS):
    mem = memoria("m%d" % k_caso, **kw)
    for modo in (["--aviso"], ["--estado"]):
        n = correr(modo, mem, False)
        r = correr(modo, mem, True)
        check("%s, %s: stdout, stderr, rc y arbol = con la referencia" % (etiqueta, modo[0]), n, r)
        if modo[0] == "--aviso" and n[0].strip():
            avisos_con_texto += 1
        if modo[0] == "--estado":
            try:
                for b in json.loads(n[0]).get("sin_enlace_bloqueadas", []):
                    bloqueadas_vistas.add(b["motivo"])
            except ValueError:
                bad(etiqueta + ": --estado no dio JSON", n[0][:200])
# Un `--aviso` mudo por una excepcion tragada daria "igual" contra otro mudo: tiene que haber texto.
check("al menos 4 de los 6 casos dieron un aviso con texto", avisos_con_texto >= 4, True)
check("--estado vio reglas bloqueadas por 'codigo-antes' (el camino que cambia)",
      "codigo-antes" in bloqueadas_vistas, True)

print()
print("pass=%d fail=%d" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
PY
