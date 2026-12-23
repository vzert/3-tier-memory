#!/usr/bin/env python3
"""
3-tier-memory plugin: recall index builder.

Flattens the project memory into "recallable units" and writes them as JSONL.
This is a DERIVED cache — regenerable at any time, never the source of truth.
It is consumed by recall.sh (UserPromptSubmit hook) to surface memory relevant
to the user's prompt, using lexical (BM25-lite) scoring × recency × importance.

Usage:
    build-recall-index.py <MEMORY_DIR> <OUTPUT_PATH>

Output: one JSON object per line, each with:
    id, tipo, texto, path, fecha (YYYY-MM-DD|""), importance (0-10), keywords[]

Zero third-party dependencies. Tolerant of legacy files missing new fields.
"""
# sella-huellas: no (escribe recall-index.jsonl, un artefacto generado, no un indice)
import json
import os
import re
import sys
import time

# UTF-8 en stdout Y EN STDERR. La guarda anterior solo cubria stdout, asi que un mensaje de error
# con un caracter no-ASCII —el nombre de un directorio, por ejemplo— seguia saliendo mutilado:
# `no existe /…/memoria\u2014x/_pendientes.md`. Por stdout con una pagina OEM el proceso MUERE;
# por stderr DEGRADA a la forma escapada. Menos grave, igual de falso. Lo encontro un adversario
# externo el 2026-09-12 y se reprodujo aqui.
#
# Se pone en TODOS los .py de bin/, no solo en los que "parecen" imprimir no-ASCII: eso ultimo no
# se puede decidir leyendo el fuente —una variable, un f-string armado antes, una ruta, el mensaje
# de una excepcion— y el detector que lo intentaba fue justo lo que dejo pasar este hueco.
for _flujo in (sys.stdout, sys.stderr):
    if hasattr(_flujo, "reconfigure"):
        _flujo.reconfigure(encoding="utf-8")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import learning_marks  # noqa: E402
import learnings_layout  # noqa: E402  (donde vive cada seccion de _learnings.md)  (bin/learning_marks.py: el marcador de regla retirada)

# Stopwords ES + EN — kept small and high-value; recall is lexical so we only
# need to drop the highest-frequency noise that would pollute IDF.
STOPWORDS = set("""
a al algo alguna algunas alguno algunos ante antes como con contra cual cuando
de del desde donde dos el ella ellas ellos en entre era eran es esa esas ese eso
esos esta estaba estado estar estas este esto estos fue fueron ha hace hacer han
hasta hay la las le les lo los mas me mi mis mucho muy no nos o os otra otras otro
otros para pero poco por porque que quien se sea ser si sin sobre solo son su sus
tan te tiene todo todos tu tus un una uno unos y ya
the a an and or but if then else for to of in on at by with from into is are was
were be been being this that these those it its as not no do does did have has had
will would can could should may might must about over under more most some any all
you your we our they them he she his her how what when where which who why
""".split())

# Tokens of length ≥3, OR length-2 tokens containing a digit (captures
# identifiers like "3t", "v2", version/issue numbers — high-signal).
WORD_RE = re.compile(r"[a-záéíóúüñ0-9]{2,}", re.IGNORECASE)
DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
IMPORTANCE_RE = re.compile(r"^\s*importance\s*:\s*(\d+)", re.IGNORECASE | re.MULTILINE)

# Archived content is excluded from the recall index (and skipped by
# consolidate/audit too). Convention: anything under an `archive/` subtree, or
# files named *.bak / *.bak-* / *.zip / *.archived.md / archived-*.md.
EXCLUDE_NAME_RE = re.compile(r"(\.bak(-|$)|\.zip$|\.archived\.md$|(^|-)archived-)", re.IGNORECASE)


def is_excluded(path):
    """True if a memory file should be ignored (archived / backup / zip)."""
    parts = path.replace("\\", "/").split("/")
    if "archive" in parts:
        return True
    return bool(EXCLUDE_NAME_RE.search(os.path.basename(path)))


# Tabla y no unicodedata.normalize: el texto ya va en minusculas y WORD_RE solo junta letras a-z,
# acentuadas y n; normalize() sobre todo el indice subia la reconstruccion en frio mas de un 20 %.
_PLIEGUE = str.maketrans("áàâäéèêëíìîïóòôöúùûüñç", "aaaaeeeeiiiioooouuuunc")


def _plegar(t):
    """Sin acentos ni dieresis (`revisión` -> `revision`, `ñ` -> `n`), igual en el indice y en el
    prompt (regla 49: builder y scorer tokenizan igual). F4: quien escribe un prompt pone acentos y
    las reglas de este plugin se escriben a menudo sin ellos; sin plegar, `abortó` no casaba con
    `aborto`. Medido sobre las guardas sin disparadores (neutro y local): prompt@4 y fuga iguales."""
    return t.translate(_PLIEGUE)


def tokenize(text):
    """Lowercase, strip accents-insensitive isn't needed; keep ES letters."""
    toks = []
    seen = set()
    for m in WORD_RE.findall(_plegar(text.lower())):
        if m in seen or m in STOPWORDS:
            continue
        if len(m) < 3 and not any(c.isdigit() for c in m):
            continue
        seen.add(m)
        toks.append(m)
    return toks


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except Exception:
        return ""


def frontmatter_importance(content, default=5):
    # Frontmatter is between the first two '---' lines.
    if content.startswith("---"):
        end = content.find("\n---", 3)
        if end != -1:
            fm = content[:end]
            m = IMPORTANCE_RE.search(fm)
            if m:
                try:
                    return max(0, min(10, int(m.group(1))))
                except ValueError:
                    pass
    return default


def truncate(text, n=240):
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


# ---- Cache incremental (2.133.0, F2c del plan de rendimiento) ---------------------------------
# Reconstruir el indice pasa en el primer prompt tras CADA escritura de memoria (cada checkpoint) y
# en L costaba 1,28 s: casi todo era volver a leer y partir fichas y topics que no cambiaron.
# MEDIDO en el prototipo p4: L 1,28 a 0,49 s, M 0,41 a 0,18, XL 0,54 a 0,28. Salida identica byte a
# byte (tools/bench/ident.py, casos recall-*).
#
# Un fichero junto al indice (estado por maquina, nunca en memory/), con cuatro capas:
#   "u": memo de la funcion PURA (texto crudo, regla) -> [texto truncado, palabras, palabras extra de
#        disparadores]. Sin fechas ni stats: no puede quedar vieja mientras no cambie el codigo.
#   "s": por ficha de sessions/, "l": por topic (reglas y fallback), "a": por topic (reglas de
#        accion). Clave = la del archivo: tamano, mtime_ns, ctime_ns e inodo, como la cache de
#        scan-secrets (2.127.0). ctime delata una edicion del mismo tamano con el mtime restaurado.
# Reglas que comparte con scan-secrets: un archivo tocado hace menos de CACHE_RECIENTE_S no se guarda
# (el reloj del disco es grueso); en Windows no hay capas por archivo (alli st_ctime es la fecha de
# creacion), solo "u"; la cache entera se descarta si cambia el codigo (sha256 de este fichero, de
# learning_marks.py y de recall_rank.py, y la version de Python) o la memoria. THREET_RECALL_CACHE=0
# la apaga: el calculo completo de antes.
CACHE_RECIENTE_S = 2.0
_CACHE = {"u": {}, "s": {}, "l": {}, "a": {}}
_USADO = {"u": {}, "s": {}, "l": {}, "a": {}}
_CARGADA = [False]       # la cache del disco se leyo entera y valida (si no, siempre se escribe)
_POR_ARCHIVO = os.name != "nt"
_AHORA = time.time()


def cache_activa():
    return os.environ.get("THREET_RECALL_CACHE", "").strip().lower() not in ("0", "off", "no", "false")


def _firma_constructor():
    import hashlib
    aqui = os.path.dirname(os.path.abspath(__file__))
    h = hashlib.sha256(repr(("recall-cache", 1, sys.version_info[:2])).encode("utf-8"))
    for f in ("build-recall-index.py", "learning_marks.py", "recall_rank.py", "learnings_layout.py"):
        try:
            with open(os.path.join(aqui, f), "rb") as fh:
                h.update(f.encode("utf-8") + b"\0" + fh.read())
        except OSError:
            return None
    return h.hexdigest()


def firma_archivo(st):
    return [st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino]


def es_reciente(st):
    """Cierto tambien si la fecha esta en el futuro (reloj raro): esos no se guardan."""
    return _AHORA - max(st.st_mtime, st.st_ctime) < CACHE_RECIENTE_S


def cache_cargar(ruta, memoria, firma):
    try:
        with open(ruta, encoding="utf-8") as fh:
            d = json.load(fh)
        if d.get("v") == 1 and d.get("firma") == firma and d.get("mem") == memoria \
                and all(isinstance(d.get(k), dict) for k in ("u", "s", "l", "a")):
            for k in ("u", "s", "l", "a"):
                _CACHE[k] = d[k]
            _CARGADA[0] = True
    except Exception:
        pass


def cache_guardar(ruta, memoria, firma):
    # Nada nuevo que guardar (lo comun tras un cambio pequeno): no se reescribe.
    if _CARGADA[0] and _USADO == _CACHE:
        return
    tmp = "%s.%d.tmp" % (ruta, os.getpid())
    try:
        # json.dumps y UNA escritura: json.dump sobre el fichero usa el codificador en Python puro y en L
        # se comia 0,40 s de 0,67 (MEDIDO con cProfile, 2026-12-21); dumps usa el de C.
        txt = json.dumps({"v": 1, "firma": firma, "mem": memoria, "u": _USADO["u"], "s": _USADO["s"],
                          "l": _USADO["l"], "a": _USADO["a"]}, ensure_ascii=False, separators=(",", ":"))
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(txt)
        os.replace(tmp, ruta)
    except Exception:
        try:
            os.unlink(tmp)
        except Exception:
            pass


def _calcular_unidad(texto, regla):
    """[texto mostrado, palabras, palabras extra de disparadores], o [] si la unidad no se indexa."""
    disp = learning_marks.disparadores_de(texto) if regla else None
    t = truncate(learning_marks.sin_disparadores(texto) if regla else texto)
    if not t:
        return []
    kws = tokenize(t)
    if not kws:
        return []
    extra = []
    if disp and disp["frases"]:
        extra = [w for w in tokenize(" ".join(disp["frases"])) if w not in set(kws)]
    return [t, kws, extra]


def add_unit(units, tipo, texto, path, fecha, importance, regla=False):
    # Los disparadores (F4) se leen de la linea ENTERA, antes de truncar: van al final y truncate
    # los cortaria en cualquier regla de mas de 240 caracteres. El texto que se muestra va sin el
    # comentario.
    clave = ("1" if regla else "0") + texto
    hit = _CACHE["u"].get(clave)
    if hit is None:
        hit = _calcular_unidad(texto, regla)
    _USADO["u"][clave] = hit
    if not hit:
        return
    texto, kws, extra = hit
    u = {
        "id": f"{tipo}:{len(units)}",
        "tipo": tipo,
        "texto": texto,
        "path": path,
        "fecha": fecha or "",
        "importance": importance,
        "keywords": kws,
    }
    if regla:
        # Una regla numerada de un topic file (no el fichero entero ni el Quick Reference): es lo
        # unico que learning.retire puede anclar, y recall_rank.py solo le pone pie a esas.
        u["regla"] = True
    if extra:
        u["kw_disparadores"] = extra
    units.append(u)


def titulo_norm(texto):
    """El `**titulo**` de una regla (o su texto si no lo tiene), sin enfasis ni mayusculas."""
    t = learning_marks.sin_marca(texto or "")
    m = re.match(r"^\*\*(.+?)\*\*", t)
    t = m.group(1) if m else t
    return " ".join(re.sub(r"[*_`]", "", t).lower().split())


def _topic_cacheado(path, fn, capa, calcular):
    """Resultado de `calcular()` para un topic file, reutilizado si (mtime_ns, tamano) no cambio."""
    if not _POR_ARCHIVO:
        return calcular()
    try:
        st = os.stat(path)
    except OSError:
        return calcular()
    sig = firma_archivo(st)
    ent = _CACHE[capa].get(fn)
    if isinstance(ent, dict) and ent.get("sig") == sig:
        c = ent
    else:
        c = calcular()
        c["sig"] = sig
    if not es_reciente(st):
        _USADO[capa][fn] = c
    return c


def _analizar_topic(path, rule_re, bullet_re):
    content = read(path)
    if learning_marks.topic_retirado(content):
        return {"ret": True, "imp": 0, "titulos": [], "adds": [], "fallback": None}
    imp = frontmatter_importance(content)
    titulos, adds, found = [], [], False
    for line in content.splitlines():
        m = rule_re.match(line)
        if m:
            found = True       # aunque este retirada: el fichero SI tiene reglas numeradas
            titulos.append(titulo_norm(m.group(1)))
            if not learning_marks.regla_retirada(m.group(1)):
                adds.append(m.group(1))
    fallback = None
    if not found:
        # whole-file fallback (strip frontmatter + headers), sin las vinetas retiradas
        body = re.sub(r"^---.*?---", "", content, count=1, flags=re.DOTALL)
        fallback = "\n".join(l for l in body.splitlines()
                             if not (bullet_re.match(l) and learning_marks.regla_retirada(l)))
    return {"ret": False, "imp": imp, "titulos": titulos, "adds": adds, "fallback": fallback}


def parse_learnings(memory_dir, units):
    """Each numbered rule in learnings/*.md is a unit (high-signal, atomic).
    Falls back to Quick Reference bullets in _learnings.md.

    Una regla RETIRADA (marcador `— ⊘ RETIRADA`/`SUPERSEDED` en su linea, ver learning_marks.py) no
    entra, y un topic file cuya cabecera `# ` lo retira no entra entero. Se mira la LINEA completa,
    antes de truncar: el marcador va al final y `truncate` lo cortaria en una regla larga."""
    ldir = os.path.join(memory_dir, "learnings")
    titulos = set()        # titulos de las reglas numeradas de los topics (ver el Quick Reference)
    rule_re = re.compile(r"^\s*\d+\.\s+(.*)")
    bullet_re = re.compile(r"^\s*[-*]\s+(.*)")
    if os.path.isdir(ldir):
        for fn in sorted(os.listdir(ldir)):
            if not fn.endswith(".md") or is_excluded(fn):
                continue
            path = os.path.join(ldir, fn)
            c = _topic_cacheado(path, fn, "l", lambda p=path: _analizar_topic(p, rule_re, bullet_re))
            if c["ret"]:
                continue
            imp = c["imp"]
            rel = os.path.join("memory", "learnings", fn)
            titulos.update(c["titulos"])
            for texto in c["adds"]:
                add_unit(units, "learning", texto, rel, "", imp, regla=True)
            if c["fallback"] is not None:
                add_unit(units, "learning", c["fallback"], rel, "", imp)

    # Quick Reference de _learnings.md (critical rules, may overlap). Acepta `- ` y, desde F4 (H5),
    # `N. `: el Quick Reference se escribe numerado (learning.add --quickref) y hasta 2.47 no entraba
    # (en una instalacion real: 0 unidades frente a 234 entradas). Una entrada `N. ` cuyo titulo normalizado
    # es el de una regla de un topic se salta: es la version corta de una regla que ya esta en el
    # indice, y devolver las dos gastaria uno de los 4 puestos del recall en la misma regla.
    # Memoria partida (plan-learnings-subindices): el Quick Reference vive en _learnings/quick-reference.md
    # y sus unidades citan esa ruta. Entera: _learnings.md, como siempre.
    qref = read(learnings_layout.ruta_qr(memory_dir))
    rel_qr = learnings_layout.rel_qr(memory_dir)
    section = re.search(r"## Quick Reference(.*?)(\n## |\Z)", qref, re.DOTALL)
    if section:
        for line in section.group(1).splitlines():
            # Sin la marca de enlace (2.51.0): ni se indexa ni se muestra.
            s = learning_marks.sin_regla_qr(line.strip())
            if learning_marks.regla_retirada(s):
                continue
            if s.startswith("- "):
                add_unit(units, "learning", s[2:], rel_qr, "", 8)
                continue
            m = re.match(r"^\d+\.\s+(.*)$", s)
            if m and titulo_norm(m.group(1)) not in titulos:
                add_unit(units, "learning", m.group(1), rel_qr, "", 8)


def parse_sessions(memory_dir, units):
    """Session index rows (resumen) + Contexto block of each session file."""
    idx = read(os.path.join(memory_dir, "_session-index.md"))
    for line in idx.splitlines():
        if line.strip().startswith("|") and "[[" in line:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            d = ""
            for c in cells:
                md = DATE_RE.search(c)
                if md:
                    d = md.group(1)
                    break
            # longest cell is usually the resumen
            resumen = max(cells, key=len) if cells else ""
            add_unit(units, "session", resumen, "memory/_session-index.md", d, 5)

    sdir = os.path.join(memory_dir, "sessions")
    if os.path.isdir(sdir):
        for fn in sorted(os.listdir(sdir)):
            if not fn.endswith(".md") or is_excluded(fn):
                continue
            ruta_f = os.path.join(sdir, fn)
            st = None
            if _POR_ARCHIVO:
                try:
                    st = os.stat(ruta_f)
                except OSError:
                    st = None
            sig = firma_archivo(st) if st is not None else None
            ent = _CACHE["s"].get(fn)
            if sig is not None and isinstance(ent, list) and len(ent) == 7 and ent[:4] == sig:
                text, d, imp = ent[4], ent[5], ent[6]
            else:
                content = read(ruta_f)
                md = DATE_RE.search(fn)
                d = md.group(1) if md else ""
                imp = frontmatter_importance(content)
                ctx = re.search(r"## Contexto(.*?)(\n## |\Z)", content, re.DOTALL)
                title = re.search(r"^#\s+(.*)", content, re.MULTILINE)
                text = (title.group(1) + ". " if title else "") + (
                    ctx.group(1).strip() if ctx else ""
                )
            if sig is not None and not es_reciente(st):
                _USADO["s"][fn] = sig + [text, d, imp]
            add_unit(units, "session", text, os.path.join("memory", "sessions", fn), d, imp)


def parse_pendientes(memory_dir, units):
    content = read(os.path.join(memory_dir, "_pendientes.md"))
    prio_imp = {"alta": 9, "media": 5, "baja": 2}
    current = "media"
    for line in content.splitlines():
        s = line.strip()
        low = s.lower()
        if low.startswith("## alta"):
            current = "alta"
        elif low.startswith("## media"):
            current = "media"
        elif low.startswith("## baja"):
            current = "baja"
        elif low.startswith("## "):
            current = "media"
        elif re.match(r"^- \[ \]", s):
            md = DATE_RE.search(s)
            d = md.group(1) if md else ""
            text = re.sub(r"\s*—\s*_(?:origen|creado|id|revisar|actualizado|bloqueado|relacionado|retomar):[^—]*", "", s[6:]).strip()
            add_unit(units, "pendiente", text, "memory/_pendientes.md", d, prio_imp[current])


def parse_index_rows(memory_dir, fname, tipo, units):
    content = read(os.path.join(memory_dir, fname))
    rel = os.path.join("memory", fname)
    for line in content.splitlines():
        s = line.strip()
        if s.startswith("|") and "[[" in s and "---" not in s:
            cells = [c.strip() for c in s.strip("|").split("|")]
            d = ""
            for c in cells:
                md = DATE_RE.search(c)
                if md:
                    d = md.group(1)
                    break
            text = " ".join(c for c in cells if c)
            add_unit(units, tipo, text, rel, d, 5)


def _reglas_accion_topic(ruta, fn, num_re, recall_rank):
    content = read(ruta)
    out = []
    if learning_marks.topic_retirado(content):
        return out
    topic = fn[:-3]
    for line in content.splitlines():
        m = num_re.match(line)
        if not m or learning_marks.regla_retirada(m.group(2)):
            continue
        d = learning_marks.disparadores_de(m.group(2))
        if not d or not (d["cmd"] or d["path"]):
            continue
        texto = truncate(learning_marks.sin_disparadores(m.group(2)))
        u = {"regla": True, "texto": texto, "path": os.path.join("memory", "learnings", fn)}
        ancla = recall_rank.ancla_retiro(u)
        out.append({"id": f"{topic}#{m.group(1)}", "topic": topic, "n": int(m.group(1)),
                    "texto": texto, "cmd": d["cmd"], "path": d["path"],
                    "freno": bool(d["freno"]), "ancla": ancla[1] if ancla else ""})
    return out


def indice_accion(memory_dir):
    """Reglas vivas con `cmd` o `path` en sus disparadores, para el hook PreToolUse
    action-recall.sh (F5): un fichero pequeno, asi el hook no carga el indice completo en cada
    llamada a una herramienta. Mismo criterio de vivas que parse_learnings (ni retiradas ni topics
    retirados); `texto` es el que muestra el recall de prompt (sin el comentario, truncado)."""
    import recall_rank  # bin/recall_rank.py: el prefijo del pie de retirada (ancla_retiro)
    reglas = []
    ldir = os.path.join(memory_dir, "learnings")
    num_re = re.compile(r"^\s*(\d+)\.\s+(.*)")
    if not os.path.isdir(ldir):
        return reglas
    for fn in sorted(os.listdir(ldir)):
        if not fn.endswith(".md") or is_excluded(fn):
            continue
        ruta = os.path.join(ldir, fn)
        c = _topic_cacheado(ruta, fn, "a", lambda r=ruta, f=fn: {"reglas": _reglas_accion_topic(r, f, num_re, recall_rank)})
        reglas.extend(c["reglas"])
    return reglas


def main():
    if len(sys.argv) < 3:
        sys.exit("usage: build-recall-index.py <MEMORY_DIR> <OUTPUT_PATH> [<ACTION_INDEX_PATH>]")
    memory_dir, out_path = sys.argv[1], sys.argv[2]
    # F5: el indice de accion va junto al de recall (`.action-index.json` en el mismo directorio de
    # estado), salvo que se pida otra ruta (el banco construye varios en un mismo temporal).
    action_path = sys.argv[3] if len(sys.argv) > 3 else \
        os.path.join(os.path.dirname(os.path.abspath(out_path)), ".action-index.json")
    if not os.path.isdir(memory_dir):
        sys.exit(0)

    cache_ruta = out_path + ".cache.json"
    memoria = os.path.abspath(memory_dir)
    firma = _firma_constructor() if cache_activa() else None
    if firma:
        cache_cargar(cache_ruta, memoria, firma)
    units = []
    parse_learnings(memory_dir, units)
    parse_sessions(memory_dir, units)
    parse_pendientes(memory_dir, units)
    parse_index_rows(memory_dir, "_plans-index.md", "plan", units)
    parse_index_rows(memory_dir, "_research-index.md", "research", units)

    tmp = out_path + ".tmp"
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    # newline="\n": el indice es un artefacto generado, no un fichero del usuario. Sin esto el
    # modo texto por defecto lo escribia con CRLF en Windows y LF en macOS, asi que el mismo
    # `memory/` producia dos indices de bytes distintos segun donde corriera.
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        for u in units:
            f.write(json.dumps(u, ensure_ascii=False) + "\n")
    os.replace(tmp, out_path)
    acc = indice_accion(memory_dir)
    with open(action_path + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        # `frenos` va PRIMERO: action-recall.sh lo lee con head para no arrancar python cuando no
        # hay ninguna regla con freno=si y el aviso esta apagado (el caso comun).
        f.write(json.dumps({"frenos": sum(1 for r in acc if r["freno"]), "reglas": acc},
                           ensure_ascii=False) + "\n")
    os.replace(action_path + ".tmp", action_path)
    if firma:
        cache_guardar(cache_ruta, memoria, firma)
    print(len(units))


if __name__ == "__main__":
    main()
