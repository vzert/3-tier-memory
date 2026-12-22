#!/usr/bin/env python3
"""
3-tier-memory plugin: secret scanner + redactor.

Memory artifacts (sessions/, plans/, research/, reference/) are authored by agents
summarizing real work — and that work sometimes includes real API keys, tokens, or
private keys pasted verbatim into the digest. /checkpoint-3t Step 6 runs `git add
memory/` and commits, so in any project where `memory/` is NOT gitignored, those
secrets get committed and (on push) leak to the remote. A redaction RULE in the
checkpoint instructions is not enough — the agent eventually forgets it. This script
is the deterministic guarantee, same philosophy as ensure-frontmatter.py.

Two responsibilities, one pass:
  - DETECT (default / --count): report secret-shaped strings, never failing, never
    echoing the secret itself (matches are masked in output).
  - REDACT (--apply): replace each detected secret VALUE with <REDACTED> in place.
    Used as the gate in /checkpoint-3t Step 6 (redact-then-commit) so a leak is
    prevented, not just reported after the fact.

Detection favours HIGH-CONFIDENCE shapes (known key prefixes, private-key blocks,
JWTs) plus a context-gated generic `key = value` rule that only fires on mixed
alphanumeric values, so plain-English prose isn't shredded. Placeholders already in
the safe form ($VAR, ${VAR}, <REDACTED>, your-key-here, ...) are never touched, which
also makes the script idempotent: re-running --apply is a no-op.

Guarantees:
  - DRY-RUN by default; writes only with --apply. `--count` prints just the number found.
  - Idempotent: <REDACTED> / $VAR / placeholder values are skipped, so re-runs are no-ops.
  - Atomic per-file writes (tmp + pid + os.replace with retry), preserving the file's own
    line endings (`newline=""`). Body is otherwise byte-identical EXCEPT the redacted
    fragment. Until 2026-09-11 the write used text mode, so on Windows every line ending was
    rewritten and "byte-identical" was false.
  - Never prints a secret value — only its type, line number, and a masked fragment.
  - Skips archived content (archive/, *.bak, *.zip, *.archived.md, *-archived-*.md).
  - Speed (F1a): a prefilter skips lines that cannot match (see `puede_tener`) and a cache skips
    files that were already CLEAN. The cache is the one thing that is written without --apply, even
    with --count / dry-run: a file under `~/.claude/projects/<project>/` (the per-project state dir,
    NEVER memory/). It stores only file stats (path, size, mtime, ctime, inode) of clean files,
    never text or secret values. Corrupt or foreign cache = ignored; no state dir or not writable =
    runs without cache. THREET_SCAN_CACHE=0 turns off cache AND prefilter (the full scan of before).
    No cache on Windows: there `st_ctime` is the creation time, so a same-size edit with the mtime
    restored (touch -r, rsync -t) would not change the key. The prefilter still runs.

Usage:
    scan-secrets.py <MEMORY_DIR> [--apply] [--count]

Output: per-finding masked lines + a SUMMARY line; or just an integer with --count.
Exit code 0 always (detection is advisory; the gate reads the SUMMARY/count).
"""
# sella-huellas: si
import os
import re
import sys
import time

# Windows consoles often default to a legacy codepage (e.g. cp1252) that can't
# encode the —/… characters this script prints, raising UnicodeEncodeError.
# Force UTF-8 regardless of the calling shell's locale.
for _flujo in (sys.stdout, sys.stderr):
    if hasattr(_flujo, "reconfigure"):
        _flujo.reconfigure(encoding="utf-8")

EXCLUDE_NAME_RE = re.compile(r"(\.bak(-|$)|\.zip$|\.archived\.md$|(^|-)archived-)", re.IGNORECASE)

# Each entry: (label, compiled_regex, value_group).
# value_group None  -> the whole match is the secret (redact all of it).
# value_group name  -> only that named group is the secret (keep the `key =` prefix).
_RAW = [
    ("AWS access key id",      r"\bAKIA[0-9A-Z]{16}\b", None),
    ("GitHub token",           r"\bgh[pousr]_[A-Za-z0-9]{36,}\b", None),
    ("GitHub fine-grained PAT", r"\bgithub_pat_[A-Za-z0-9_]{22,}\b", None),
    ("OpenAI/Anthropic key",   r"\bsk-(?:ant-|proj-|live_)?[A-Za-z0-9_-]{20,}\b", None),
    ("Google API key",         r"\bAIza[0-9A-Za-z_-]{35,}\b", None),
    ("Slack token",            r"\bxox[baprs]-[0-9A-Za-z-]{10,}\b", None),
    ("Stripe secret key",      r"\b[sr]k_live_[0-9A-Za-z]{20,}\b", None),
    ("Twilio API key",         r"\bSK[0-9a-fA-F]{32}\b", None),
    ("Private key block",      r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----", None),
    ("JWT",                    r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b", None),
    # Context-gated generic assignment: `password: <value>`, `api_key = "<value>"`.
    ("Generic credential",
     r"(?i)\b(?:api[_-]?key|secret(?:[_-]?key)?|access[_-]?token|auth[_-]?token|"
     r"client[_-]?secret|password|passwd|bearer)\b[\"']?\s*[:=]\s*[\"']?"
     r"(?P<val>[A-Za-z0-9_\-+/=.]{16,})",
     "val"),
]
PATTERNS = [(label, re.compile(rx), grp) for label, rx, grp in _RAW]

_PLACEHOLDER_PREFIXES = (
    "your", "example", "changeme", "change-me", "placeholder", "dummy",
    "sample", "fake", "todo", "none", "null", "redacted", "xxxx",
)


def is_excluded(path):
    parts = path.replace("\\", "/").split("/")
    if "archive" in parts:
        return True
    return bool(EXCLUDE_NAME_RE.search(os.path.basename(path)))


def is_placeholder(val):
    """A value that is already safe (env ref, redaction marker, obvious dummy)."""
    v = val.strip().strip("'\"")
    if not v:
        return True
    if v[0] in "$<%{":           # $VAR, ${VAR}, <REDACTED>, %VAR%, {{var}}
        return True
    low = v.lower()
    if "redacted" in low:
        return True
    if any(low == p or low.startswith(p) for p in _PLACEHOLDER_PREFIXES):
        return True
    if set(v) <= set("x*.-_"):   # all-masking strings: xxxxxxxx, ********
        return True
    return False


def looks_like_secret(val, generic):
    """Mixed alphanumeric gate — only enforced for the generic rule, so prose like
    `password: please-rotate-this` (all letters) doesn't get shredded, but real keys
    (mixed alnum) do. Prefix-anchored patterns are already high-confidence."""
    if is_placeholder(val):
        return False
    if not generic:
        return True
    return bool(re.search(r"[A-Za-z]", val)) and bool(re.search(r"\d", val))


def mask(val):
    v = val.strip().strip("'\"")
    return f"{v[:3]}…({len(v)} chars)" if len(v) > 4 else "…"


def scan_line(line):
    """Return (new_line, [(label, masked), ...]) — redacting every real secret."""
    found = []

    def make_repl(label, grp):
        generic = grp is not None

        def repl(m):
            val = m.group(grp) if generic else m.group(0)
            if not looks_like_secret(val, generic):
                return m.group(0)
            found.append((label, mask(val)))
            if generic:
                start, end = m.span(grp)
                return m.group(0)[: start - m.start()] + "<REDACTED>" + m.group(0)[end - m.start():]
            return "<REDACTED>"

        return repl

    new = line
    for label, rx, grp in PATTERNS:
        new = rx.sub(make_repl(label, grp), new)
    return new, found


# --- Prefiltro -------------------------------------------------------------------------------
# Condicion NECESARIA para que un patron case: un literal que el texto tiene que contener. La clave
# es el TEXTO de la regex: si alguien edita un patron, pierde su entrada y el prefiltro se apaga
# entero (se escanea todo), nunca se queda con un literal viejo. Lo mismo para un patron nuevo sin
# entrada. Un patron `(?i)` declara sus literales en minusculas y se busca en `texto.lower()`.
_LITERALES = {
    r"\bAKIA[0-9A-Z]{16}\b": ("AKIA",),
    r"\bgh[pousr]_[A-Za-z0-9]{36,}\b": ("ghp_", "gho_", "ghu_", "ghs_", "ghr_"),
    r"\bgithub_pat_[A-Za-z0-9_]{22,}\b": ("github_pat_",),
    r"\bsk-(?:ant-|proj-|live_)?[A-Za-z0-9_-]{20,}\b": ("sk-",),
    r"\bAIza[0-9A-Za-z_-]{35,}\b": ("AIza",),
    r"\bxox[baprs]-[0-9A-Za-z-]{10,}\b": ("xoxb-", "xoxa-", "xoxp-", "xoxr-", "xoxs-"),
    r"\b[sr]k_live_[0-9A-Za-z]{20,}\b": ("sk_live_", "rk_live_"),
    r"\bSK[0-9a-fA-F]{32}\b": ("SK",),
    r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----": ("PRIVATE KEY-----",),
    r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b": ("eyJ",),
    (r"(?i)\b(?:api[_-]?key|secret(?:[_-]?key)?|access[_-]?token|auth[_-]?token|"
     r"client[_-]?secret|password|passwd|bearer)\b[\"']?\s*[:=]\s*[\"']?"
     r"(?P<val>[A-Za-z0-9_\-+/=.]{16,})"): (
        "apikey", "api_key", "api-key", "secret", "access_token", "access-token", "accesstoken",
        "auth_token", "auth-token", "authtoken", "password", "passwd", "bearer"),
}
# Con IGNORECASE, `re` empareja con una letra ASCII algunos caracteres que no lo son (medido sobre
# todo Unicode en test-scan-secrets-cache.sh: U+0130, U+0131, U+017F, U+212A) y `.lower()` no los
# vuelve ASCII (la i con punto y la s larga, no). Con uno de ellos el prefiltro dice "si".
_RAROS = re.compile("[\u0130\u0131\u017f\u212a]")


def _preparar_literales():
    exactos, minus, completo = [], [], True
    for _label, rx, _grp in PATTERNS:
        lits = _LITERALES.get(rx.pattern)
        if not lits or rx.flags & re.VERBOSE:
            completo = False
        elif rx.flags & re.IGNORECASE:
            minus.extend(l.lower() for l in lits)
        else:
            exactos.extend(lits)
    return tuple(exactos), tuple(minus), completo


_LIT_EXACTOS, _LIT_MINUS, _PREFILTRO_COMPLETO = _preparar_literales()


def puede_tener(texto):
    """False solo si NINGUN patron de PATTERNS puede casar en `texto` (un archivo o una linea)."""
    if not _PREFILTRO_COMPLETO:
        return True
    for lit in _LIT_EXACTOS:
        if lit in texto:
            return True
    if _LIT_MINUS:
        bajo = texto.lower()
        for lit in _LIT_MINUS:
            if lit in bajo:
                return True
        return bool(_RAROS.search(texto))
    return False


# --- Cache de archivos limpios ---------------------------------------------------------------
CACHE_NOMBRE = ".scan-secrets-cache.json"
CACHE_RECIENTE_S = 2.0       # un archivo tocado hace menos que esto no se cachea (el reloj del disco es grueso)
CACHE_MAX_BYTES = 64 * 1024 * 1024


def cache_activa():
    return os.environ.get("THREET_SCAN_CACHE", "").strip().lower() not in ("0", "off", "no", "false")


def dir_estado(memory_dir):
    """El directorio de estado del proyecto: el mismo calculo que `tomados.ruta_marcas` y los hooks
    (`sed 's/[^A-Za-z0-9]/-/g'` sobre la carpeta del proyecto). Nunca memory/. No se crea aqui:
    lo crea recall.sh en el primer prompt, y asi una memoria suelta no deja carpetas de mas."""
    # HOME primero, como `tomados.ruta_marcas` (2.117.0) y los hooks: en Windows `expanduser` ignora
    # HOME y toma USERPROFILE, y las dos rutas no coincidian (2.129.0, platforms rojo sobre 1ef7acb).
    home = os.environ.get("HOME") or os.path.expanduser("~")
    proyectos = os.path.abspath(os.path.join(home, ".claude", "projects"))
    padre = os.path.dirname(os.path.abspath(memory_dir))
    if os.path.dirname(padre) == proyectos:
        return padre
    return os.path.join(proyectos, re.sub(r"[^A-Za-z0-9]", "-", padre))


def firma_codigo():
    """Invalida TODA la cache si cambia este script (un patron, un placeholder, el prefiltro) o el
    Python (las tablas Unicode de IGNORECASE). Sin poder leer el script no hay firma ni cache."""
    import hashlib
    import unicodedata
    h = hashlib.sha256()
    h.update(repr(("scan-secrets-cache", 1, sys.version_info[:2], unicodedata.unidata_version)).encode("utf-8"))
    try:
        with open(os.path.abspath(__file__), "rb") as f:
            h.update(f.read())
    except OSError:
        return None
    return h.hexdigest()


def firma_archivo(st):
    return [st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino]


def es_reciente(st, ahora):
    """Cierto tambien si la fecha esta en el futuro (reloj raro): esos no se cachean."""
    return ahora - max(st.st_mtime, st.st_ctime) < CACHE_RECIENTE_S


def cache_leer(ruta, firma, memoria):
    """Los archivos que salieron limpios la ultima vez. Cualquier cosa rara -> {} (se recalcula)."""
    try:
        if os.path.getsize(ruta) > CACHE_MAX_BYTES:
            return {}
        import json
        with open(ruta, encoding="utf-8") as f:
            d = json.load(f)
        if d["v"] != firma or d["m"] != memoria or not isinstance(d["limpios"], dict):
            return {}
        return d["limpios"]
    except Exception:
        return {}


def cache_escribir(ruta, firma, memoria, limpios):
    """tmp + os.replace: otro proceso lee el anterior o el nuevo entero. Fallar no cambia nada."""
    tmp = f"{ruta}.{os.getpid()}.tmp"
    try:
        import json
        with open(tmp, "w", encoding="utf-8", newline="") as f:
            json.dump({"v": firma, "m": memoria, "limpios": limpios}, f, separators=(",", ":"))
            f.write("\n")
        os.replace(tmp, ruta)
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass


def iter_files(memory_dir):
    for root, dirs, files in os.walk(memory_dir):
        dirs[:] = [d for d in dirs if d != "archive"]
        for fn in files:
            if not fn.endswith(".md"):
                continue
            p = os.path.join(root, fn)
            if is_excluded(p):
                continue
            yield p


REPLACE_RETRIES = 5   # Windows: antivirus/indexador pueden tener el .md abierto un instante


def escribir_preservando(path, content):
    """Escribe `content` con tmp+replace, sin convertir el salto de linea del fichero.

    Cuarta y quinta copias de este patron en el plugin (journal-compact.py, enrich-memory.py y
    normalize-pendientes.py son las otras). Las tres arrastraban los mismos defectos y la ronda 5
    del adversario encontro que este barrido nunca las habia buscado todas:

    1. `path + ".tmp"` fijo: dos procesos a la vez escriben el MISMO temporal y uno pisa al otro.
       El pid los separa.
    2. Modo texto por defecto: Python traduce "\n" al salto del sistema, asi que el fichero salia
       LF en macOS y CRLF en Windows. `newline=""` lo apaga; el contenido manda.
    3. `os.replace` pelado: en Windows un PermissionError transitorio tiraba la pasada entera.

    Y `newline=""` solo no basta: la lectura universal ya se llevo el "\r" antes. Hay que mirar el
    fichero en binario para saber que salto usaba. (Mismo error cometido y corregido aqui mismo.)
    """
    # El sniff va ANTES de escribir, sobre el fichero que todavia tiene el contenido viejo.
    # Hace falta porque la LECTURA es universal (`open(p, encoding="utf-8")` traduce "\r\n" a
    # "\n"), asi que para cuando el contenido llega aqui ya no queda ningun "\r" que respetar:
    # `newline=""` solo evita anadir traduccion, no devuelve la que la lectura se llevo.
    try:
        with open(path, "rb") as f:
            eol = "\r\n" if b"\r\n" in f.read() else "\n"
    except OSError:
        eol = "\n"
    if eol != "\n":
        content = content.replace("\r\n", "\n").replace("\n", eol)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(content)
    for intento in range(REPLACE_RETRIES):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if intento == REPLACE_RETRIES - 1:
                raise
            time.sleep(0.05 * (intento + 1))


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit("usage: scan-secrets.py <MEMORY_DIR> [--apply] [--count]")
    memory_dir = args[0]
    apply = "--apply" in args
    count_only = "--count" in args
    if not os.path.isdir(memory_dir):
        sys.exit(f"not a directory: {memory_dir}")

    total, files_hit, report, written = 0, 0, [], []
    # THREET_SCAN_CACHE=0: ni cache ni prefiltro, el barrido completo de siempre.
    rapido = cache_activa()
    firma = cache_ruta = memoria = None
    previo, limpios = {}, {}
    if rapido:
        firma = firma_codigo()
        carpeta = dir_estado(memory_dir)
        if firma and os.name != "nt" and os.path.isdir(carpeta):
            cache_ruta = os.path.join(carpeta, CACHE_NOMBRE)
            memoria = os.path.realpath(memory_dir)
            previo = cache_leer(cache_ruta, firma, memoria)
    for p in iter_files(memory_dir):
        rel_c = sig = None
        if cache_ruta:
            ahora = time.time()
            try:
                # ANTES de leer: lo que se escriba despues cambia la firma y lo ve la pasada siguiente
                # (igual que sin cache con lo que se escribe despues de leer el archivo).
                st = os.stat(p)
                rel_c = os.path.relpath(p, memory_dir)
                sig = None if es_reciente(st, ahora) else firma_archivo(st)
            except OSError:
                pass
            if sig is not None and previo.get(rel_c) == sig:
                limpios[rel_c] = sig      # salio limpio con esta misma firma
                continue
        try:
            with open(p, encoding="utf-8") as f:
                lines = f.readlines()
        except (UnicodeDecodeError, OSError):
            continue
        # La inmensa mayoria de los .md no trae ningun candidato (ver puede_tener).
        if rapido and not puede_tener("".join(lines)):
            if sig is not None:
                limpios[rel_c] = sig
            continue
        file_findings, changed = [], False
        for i, line in enumerate(lines, 1):
            if rapido and not puede_tener(line):
                continue              # scan_line no puede encontrar nada: new == line y found == []
            new, found = scan_line(line)
            if found:
                file_findings.extend((i, lbl, mk) for lbl, mk in found)
                if new != line:
                    lines[i - 1] = new
                    changed = True
        if not file_findings:
            if sig is not None:
                limpios[rel_c] = sig
            continue
        files_hit += 1
        total += len(file_findings)
        rel = os.path.relpath(p, memory_dir)
        for lineno, lbl, mk in file_findings:
            report.append(f"   ! {rel}:{lineno}  {lbl} — {mk}")
        if apply and changed:
            escribir_preservando(p, "".join(lines))
            written.append(p)

    if cache_ruta and limpios != previo:
        cache_escribir(cache_ruta, firma, memoria, limpios)
    if apply and written:
        # Re-sellar la huella. iter_files() recorre TODO el arbol de memory/ filtrando solo por
        # extension .md, asi que con --apply puede reescribir `_pendientes.md` o un mensual —
        # legitimamente, porque este script es el gate de /checkpoint-3t Step 6 (redact-then-commit).
        # Sin sellar, el detector de deriva acusaba a la herramienta del propio plugin de una
        # edicion manual no auditada, y ademas le decia "usa journal-emit.py", que para una
        # redaccion es un consejo imposible. Lo encontro el adversario local en la ronda 7; era
        # invisible para check-index-writers.py porque nunca nombra un indice como literal.
        #
        # `escritos=written`: sin esto, guardar_huellas(estado=None) resellaba TODOS los indices
        # con su estado ACTUAL de disco — no solo los que este script toco — y una escritura fuera
        # de banda a OTRO indice en la misma ventana quedaba sellada en silencio junto con esta
        # redaccion legitima. Reportado por otra sesion Claude (2026-09-14), verificado con test
        # en test-guardar-huellas-escritos.sh.
        try:
            import importlib.util as _ilu
            _sp = _ilu.spec_from_file_location(
                "jc", os.path.join(os.path.dirname(os.path.abspath(__file__)), "journal-compact.py"))
            _jc = _ilu.module_from_spec(_sp)
            _sp.loader.exec_module(_jc)
            _jc.guardar_huellas(memory_dir, os.path.join(memory_dir, ".journal"), escritos=written)
        except Exception:
            pass
    if count_only:
        print(total)
        return

    mode = "APPLY (redacting)" if apply else "DRY-RUN (no writes)"
    print(f"== scan-secrets: {mode} — {memory_dir} ==")
    print(f"[secrets] findings: {total} across {files_hit} file(s)")
    for line in report:
        print(line)
    if total and not apply:
        print("DRY-RUN only — re-run with --apply to replace each value with <REDACTED>.")
    if total and apply:
        print("Redacted in place. Review the diff and rotate any real key that was committed earlier.")
    verb = "secrets_redacted" if apply else "secrets_found"
    print(f"SUMMARY {verb}={total} files={files_hit}")


if __name__ == "__main__":
    main()
