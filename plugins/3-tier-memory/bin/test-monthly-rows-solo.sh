#!/usr/bin/env bash
# `monthly_rows(solo=pid)` y `_colkey` con cache dan lo mismo que la lectura lenta de antes.
#
# Por que existe (F1a de arranque rapido): cada evento `pendiente.*` reparseaba todas las filas de
# todos los mensuales (`find_monthly_row`, `fila_mensual_que_cita`). Ahora `solo=pid` salta las
# filas cuya LINEA no contiene el id, y `_colkey` guarda su resultado y solo recorre con
# `unicodedata.combining` los tramos no ASCII. Las dos cosas suponen algo que aqui se comprueba:
#   - el id que busca el llamante esta siempre en la linea de su fila (las celdas son tramos
#     literales de la linea), con filas raras: id en otra columna, dos ids, ids que son prefijo de
#     otro, filas partidas en dos lineas, CRLF, tabuladores, espacios duros, `\|`, filas de 8 celdas;
#   - `_colkey` no cambia de valor para ningun caracter.
# La referencia lenta vive AQUI, dentro de la prueba (copia del codigo de 2.124.0): no se compara
# contra textos fijos sino contra lo que daria el algoritmo anterior sobre las mismas entradas.
#
# Uso: test-monthly-rows-solo.sh   (exit 0 = todo verde; ultima linea `pass=N fail=0`)
# sella-huellas: no (solo prueba; escribe en un temporal)
set -u
BIN="$(cd "$(dirname "$0")" && pwd)"
export BIN
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
# HOME propio: ninguna prueba toca el HOME real.
export HOME="$TMP/home"; mkdir -p "$HOME"
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1

python3 - "$TMP" <<'PY'
import datetime, importlib.util, os, random, re, sys, unicodedata

for _f in (sys.stdout, sys.stderr):
    if hasattr(_f, "reconfigure"):
        _f.reconfigure(encoding="utf-8", newline="\n")

BIN = os.environ["BIN"]
TMP = sys.argv[1]
sys.path.insert(0, BIN)
sys.dont_write_bytecode = True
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
        print("       " + str(detalle)[:600].replace("\n", "\n       "))


def check(nombre, real, esperado):
    if real == esperado:
        ok(nombre)
    else:
        bad(nombre, "esperado: %r\n       real:     %r" % (esperado, real))


# ---------------------------------------------------------------- referencia lenta (2.124.0)
def colkey_ref(cell):
    t = unicodedata.normalize("NFD", (cell or "").strip().lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", t).strip()


def monthly_rows_ref(lines):
    """El `monthly_rows` de antes, con el `_colkey` de antes (header_map lo usa tambien)."""
    guardado = jc._colkey
    jc._colkey = colkey_ref
    try:
        hmap = jc.header_map(lines)
        out = []
        for i, line in enumerate(lines):
            s = line.strip()
            if not s.startswith("|") or jc.is_separator(line):
                continue
            keys = [jc._colkey(c) for c in jc.split_cells(line)]
            if keys and all(k in jc._COL_ALIAS for k in keys):
                continue
            cells, cmap = jc.align_row(line, hmap)
            if cells is None:
                continue
            out.append((i, cells, cmap))
        return out
    finally:
        jc._colkey = guardado


def find_ref(mem, pid):
    d = os.path.join(mem, "pendientes")
    if not os.path.isdir(d):
        return None
    for fn in sorted(os.listdir(d), reverse=True):
        if not re.match(r"^\d{4}-\d{2}\.md$", fn):
            continue
        path = os.path.join(d, fn)
        lines = jc.read_lines(path)
        for i, cells, cmap in monthly_rows_ref(lines):
            ids = jc.MID_RE.findall(cells[jc.COL_TEXT])
            if ids and ids[-1] == pid:
                return path, lines, i, cells, cmap
    return None


def cita_ref(mem, pid):
    d = os.path.join(mem, "pendientes")
    if not os.path.isdir(d):
        return None
    for fn in sorted(os.listdir(d)):
        if re.match(r"^\d{4}-\d{2}\.md$", fn):
            for _i, cells, _c in monthly_rows_ref(jc.read_lines(os.path.join(d, fn))):
                if pid in jc.MID_RE.findall(cells[jc.COL_TEXT]):
                    return fn
    return None


# ---------------------------------------------------------------- 1. _colkey, todos los caracteres
rng = random.Random(20261220)
malos = []
for cp in list(range(0x1F000)) + list(range(0xE0000, 0xE0200)):
    if 0xD800 <= cp <= 0xDFFF:
        continue
    c = chr(cp)
    for s in (c, "A" + c + "b ", c + "\u0301" + c):
        if jc._colkey(s) != colkey_ref(s):
            malos.append((s, jc._colkey(s), colkey_ref(s)))
            break
check("_colkey = original para cada caracter hasta U+1EFFF y U+E0000-E01FF (frio, y con la cache ya llena)", malos[:3], [])
# segunda pasada: ahora con la cache llena y pasado su tope (50 000 entradas)
malos = [s for s in ("Sesi\u00f3n resoluci\u00f3n", "SESIO\u0301N", "\u0130\u0131", "\uff23reado", "  Item\t\u00a0")
         if jc._colkey(s) != colkey_ref(s)]
check("_colkey = original con la cache llena", malos, [])
check("_colkey(None) y vacio", (jc._colkey(None), jc._colkey("")), ("", ""))
pool = ["a", "B", " ", "\t", "\u00a0", "\u00e9", "e\u0301", "\u0130", "\u212a", "\u017f", "\u0301", "\u200b",
        "\uff21", "n\u0303", "|", "#", "\u00f1", "\u2028", "z"]
malos = []
for _ in range(20000):
    s = "".join(rng.choice(pool) for _ in range(rng.randint(0, 9)))
    if jc._colkey(s) != colkey_ref(s):
        malos.append((s, jc._colkey(s), colkey_ref(s)))
check("_colkey = original en 20 000 cadenas al azar con marcas combinantes, espacios duros y mayusculas raras",
      malos[:3], [])

# ---------------------------------------------------------------- 2. memoria sintetica con filas raras
def nuevo_id(vistos):
    while True:
        x = "p-" + "".join(rng.choice("0123456789abcdef") for _ in range(10))
        if x not in vistos:
            vistos.add(x)
            return x


vistos = set()
IDS = [nuevo_id(vistos) for _ in range(60)]
# familias de ids que se parecen: uno es prefijo del otro (a nivel de cadena, no de MID_RE)
base = nuevo_id(vistos)
PARECIDOS = [base, base[:-1] + ("0" if base[-1] != "0" else "1")]
PREFIJOS = [base[:-1], base[:-2], "p-", "_id: " + base]

CABECERAS = {
    "siete": "| # | Pendiente | Prioridad | Creado | Origen | Resuelto | Sesion resolucion |\n|---|---|---|---|---|---|---|",
    "cinco": "| Pendiente | Prioridad | Creado | Origen | Resuelto |\n|---|---|---|---|---|",
    "acentos": "| # | Pendiente | Prioridad | Creado | Origen | Resuelto | Sesi\u00f3n resoluci\u00f3n |\n|---|---|---|---|---|---|---|",
    "nfd": "| # | PENDIENTE | Prioridad | Creado | Origen | Resuelto | Sesio\u0301n resolucio\u0301n |\n|---|---|---|---|---|---|---|",
    "ninguna": "| a | b | c | d | e | f | g |\n|---|---|---|---|---|---|---|",
}


def filas_de(pid, otro):
    """Variantes de fila para `pid`; `otro` es otro id que la fila puede citar."""
    # fechas relativas a hoy (regla 424): ninguna fecha fija que caduque
    f = (datetime.date.today() - datetime.timedelta(days=rng.randint(1, 28))).isoformat()
    return [
        "| %d | Texto con tilde \u00e1 _id: %s_ | Alta | %s | [[sessions/x]] | | |" % (rng.randint(1, 99), pid, f),
        "| Sin numero _id: %s_ | Media | %s | [[sessions/y]] | |" % (pid, f),
        "| Sin numero y 6 celdas _id: %s_ | Baja | %s | [[sessions/y]] | | |" % (pid, f),
        # el id en OTRA columna: el llamante mira solo la celda de texto
        "| 3 | Texto sin id | Alta | %s | origen %s | | |" % (f, pid),
        "| 4 | Texto _id: %s_ | Alta | %s | cita %s | | |" % (otro, f, pid),
        # dos ids en la celda de texto: vale el ultimo para find, cualquiera para cita
        "| 5 | Cita a %s y a _id: %s_ _id: %s_ | Alta | %s | x | | |" % (otro, otro, pid, f),
        "| 6 | Propio _id: %s_ y despues cita _id: %s_ | Alta | %s | x | | |" % (pid, otro, f),
        "| 7 | Mismo id dos veces _id: %s_ _id: %s_ | Alta | %s | x | | |" % (pid, pid, f),
        "| 8 | Sin espacio _id:%s_ | Alta | %s | x | | |" % (pid, f),
        "| 9 | Muchos espacios _id:    %s_ | Alta | %s | x | | |" % (pid, f),
        "| 10 | Tab\t y NBSP\u00a0 _id: %s_ | Alta | %s | x | | |" % (pid, f),
        "| 11 | Barra \\| escapada _id: %s_ | Alta | %s | x | | |" % (pid, f),
        "| 12 | Pipe | crudo (8 celdas) _id: %s_ | Alta | %s | x | | |" % (pid, f),
        "| 13 | Fila CRLF _id: %s_ | Alta | %s | x | | |\r" % (pid, f),
        "|14|Sin espacios _id: %s_|Alta|%s|x|||" % (pid, f),
        "  | 15 | Sangrada _id: %s_ | Alta | %s | x | | |  " % (pid, f),
        "| 16 | Mayuscula _id: %s_ | Alta | %s | x | | |" % (pid.upper(), f),
        "| 17 | Fecha mala _id: %s_ | Alta | ayer | x | | |" % pid,
        # `_revisar` con hora (2.123.0) y sin ella, antes y despues del id, y en otra celda
        "| 20 | Con hora _revisar: 9999-12-31 09:30_ _id: %s_ | Alta | %s | x | | |" % (pid, f),
        "| 21 | Con hora y luego id \u2014 _revisar: 9999-12-31 23:59_ _id: %s_ | Alta | %s | x | | |" % (pid, f),
        "| 22 | Id y luego hora _id: %s_ \u2014 _revisar: 9999-12-31 00:00_ | Alta | %s | x | | |" % (pid, f),
        "| 23 | Sin hora \u2014 _revisar: 9999-12-31_ _id: %s_ | Alta | %s | x | | |" % (pid, f),
        "| 24 | Hora en la celda de origen _id: %s_ | Alta | %s | _revisar: 9999-12-31 10:00_ | | |" % (pid, f),
        "- nota fuera de tabla _id: %s_" % pid,
        "| Pendiente | Prioridad | Creado | Origen |",        # fila que parece cabecera
        "| 18 | \uff2a\uff2f _id: %s_ | Alta | %s | \u00f1 | | |" % (pid, f),
    ]


def armar_mes(cab, ids_mes, crlf=False):
    out = ["---", "type: pendientes-archive", "---", "# Pendientes", "", CABECERAS[cab]]
    for k, pid in enumerate(ids_mes):
        otro = rng.choice(IDS + PARECIDOS)
        fs = filas_de(pid, otro)
        out.append(fs[k % len(fs)] if rng.random() < 0.5 else rng.choice(fs))
        if rng.random() < 0.1:
            # fila partida en dos lineas: el id queda en la segunda, que no es una fila
            out.append("| 19 | Texto partido")
            out.append("  y sigue _id: %s_ | Alta | 9999-12-31 | x | | |" % pid)
        if rng.random() < 0.1:
            out.append("")
        if rng.random() < 0.05:
            out.append("|---|---|---|---|---|")
    out += ["", "## Related", "- [[_pendientes]]", ""]
    txt = "\n".join(out)
    if crlf:
        txt = txt.replace("\r\n", "\n").replace("\n", "\r\n")
    return txt


def escribir(mem, nombre, txt):
    os.makedirs(os.path.join(mem, "pendientes"), exist_ok=True)
    with open(os.path.join(mem, "pendientes", nombre), "w", encoding="utf-8", newline="") as fh:
        fh.write(txt)


def comparar_memoria(etiqueta, mem, ids_consulta):
    """find/cita/monthly_rows nuevos contra los de referencia, para cada id."""
    malos_find, malos_cita, malos_rows, malos_solo = [], [], [], []
    encontrados = citados = 0
    d = os.path.join(mem, "pendientes")
    meses = [f for f in sorted(os.listdir(d)) if re.match(r"^\d{4}-\d{2}\.md$", f)]
    contenido = {f: jc.read_lines(os.path.join(d, f)) for f in meses}
    for f, lines in contenido.items():
        if jc.monthly_rows(lines) != monthly_rows_ref(lines):
            malos_rows.append(f)
    for pid in ids_consulta:
        a, b = jc.find_monthly_row(mem, pid), find_ref(mem, pid)
        if a != b:
            malos_find.append((pid, a, b))
        if b is not None:
            encontrados += 1
        c, e = jc.fila_mensual_que_cita(mem, pid), cita_ref(mem, pid)
        if c != e:
            malos_cita.append((pid, c, e))
        if e is not None:
            citados += 1
        for f, lines in contenido.items():
            esperado = [r for r in monthly_rows_ref(lines) if pid in lines[r[0]]]
            if jc.monthly_rows(lines, solo=pid) != esperado:
                malos_solo.append((f, pid))
    check(etiqueta + ": monthly_rows sin solo = referencia", malos_rows, [])
    check(etiqueta + ": monthly_rows(solo=pid) = filas de la referencia cuya linea lleva el id", malos_solo[:3], [])
    check(etiqueta + ": find_monthly_row = referencia", malos_find[:2], [])
    check(etiqueta + ": fila_mensual_que_cita = referencia", malos_cita[:2], [])
    return encontrados, citados


mem = os.path.join(TMP, "mem")
todos = list(IDS)
resto = list(IDS)
for nombre, cab, crlf in (("2026-05.md", "siete", False), ("2026-06.md", "cinco", False),
                          ("2026-07.md", "acentos", False), ("2026-08.md", "nfd", True),
                          ("2026-09.md", "ninguna", False), ("2026-10.md", "siete", True)):
    parte, resto = resto[:10], resto[10:]
    escribir(mem, nombre, armar_mes(cab, parte, crlf))
# un mensual con el id repetido en dos meses (find gana el mas reciente, cita el mas antiguo)
escribir(mem, "2026-04.md", armar_mes("siete", IDS[:3] + PARECIDOS))
escribir(mem, "no-es-mensual.md", armar_mes("siete", IDS[:5]))
consultas = IDS + PARECIDOS + PREFIJOS + [nuevo_id(vistos) for _ in range(5)] + ["", "p-xx"]
hits, cits = comparar_memoria("memoria con filas raras", mem, consultas)
# Contra el vacio: si ninguna consulta encontrara nada, las igualdades de arriba no probarian nada.
check("la memoria sintetica tiene filas que find encuentra (no es una prueba vacia)", hits >= 20, True)
check("la memoria sintetica tiene filas que cita encuentra", cits >= 20, True)

# ---------------------------------------------------------------- 3. el supuesto, fila por fila
# Para toda fila alineable y todo id que MID_RE saca de su celda de texto, el id esta en la LINEA.
malos = []
total = 0
for f in sorted(os.listdir(os.path.join(mem, "pendientes"))):
    lines = jc.read_lines(os.path.join(mem, "pendientes", f))
    for i, cells, _cmap in monthly_rows_ref(lines):
        for x in jc.MID_RE.findall(cells[jc.COL_TEXT]):
            total += 1
            if x not in lines[i]:
                malos.append((f, i, x))
check("todo id de la celda de texto esta en la linea de su fila", malos[:3], [])
check("hubo ids que comprobar", total >= 20, True)

# ---------------------------------------------------------------- 4. al azar: muchas memorias chicas
malos = []
hallados = 0
for n in range(150):
    m2 = os.path.join(TMP, "az", str(n))
    ids_n = [nuevo_id(vistos) for _ in range(rng.randint(1, 12))]
    for k in range(rng.randint(1, 3)):
        escribir(m2, "2026-%02d.md" % (k + 1),
                 armar_mes(rng.choice(sorted(CABECERAS)), ids_n, crlf=rng.random() < 0.3))
    for pid in ids_n + [nuevo_id(vistos)]:
        a, b = jc.find_monthly_row(m2, pid), find_ref(m2, pid)
        c, e = jc.fila_mensual_que_cita(m2, pid), cita_ref(m2, pid)
        hallados += (b is not None)
        if a != b or c != e:
            malos.append((n, pid))
check("150 memorias al azar: find y cita = referencia", malos[:3], [])
check("las memorias al azar tuvieron aciertos", hallados >= 100, True)

# ---------------------------------------------------------------- 5. en memoria, sin archivos
lineas = ["| # | Pendiente | Prioridad | Creado | Origen | Resuelto | Sesion resolucion |", "|---|---|---|---|---|---|---|",
          "| 1 | A _id: %s_ | Alta | 9999-12-31 | x | | |\r" % IDS[0],
          "| 2 | B _id: %s_ | Alta | 9999-12-31 | x | | |" % IDS[1]]
check("solo=pid devuelve la fila con CR final", [r[0] for r in jc.monthly_rows(lineas, solo=IDS[0])], [2])
check("solo=None devuelve todas", [r[0] for r in jc.monthly_rows(lineas)], [2, 3])
check("solo que no aparece en ninguna linea devuelve vacio", jc.monthly_rows(lineas, solo="p-0000000000"), [])

print()
print("pass=%d fail=%d" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
PY
