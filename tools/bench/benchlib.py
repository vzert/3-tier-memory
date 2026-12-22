"""Piezas comunes del banco (ident.py, hooks_paired.py, mkfixture.py, fuzz_secrets.py).

Todo corre sobre COPIAS: HOME propio, proyecto propio, ningun dato del usuario. Ninguna ruta es fija:
el directorio de trabajo sale de THREET_BENCH_DIR o, si no esta, de un temporal propio que se borra al salir.
Compatible con python 3.8 (macOS y Git Bash).
"""
import atexit
import fnmatch
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time

try:
    import resource
except ImportError:                      # Windows: sin CPU de hijos, solo reloj
    resource = None
try:
    import fcntl
except ImportError:
    fcntl = None

# Todo lo que sale por stdout/stderr y se compara lleva acentos y guiones largos.
for _f in (sys.stdout, sys.stderr):
    if hasattr(_f, "reconfigure"):
        _f.reconfigure(encoding="utf-8")

_BENCH_DIR = None

# Cachés que los cambios declaran nuevas (nombres de archivo o globs). Es lo unico que ident.py deja fuera de la
# comparacion y lo que hooks_paired.py --cold borra antes de cada pasada de la variante nueva.
CACHES_DECLARADAS = (".3t-cache", ".scan-secrets-cache*", ".scan-cache*", ".arranque-cache*", "*.jsonl.cache.json")


def bench_dir(keep=False):
    """THREET_BENCH_DIR si esta puesta; si no, un temporal propio que se borra al salir (salvo keep)."""
    global _BENCH_DIR
    if _BENCH_DIR:
        return _BENCH_DIR
    d = os.environ.get("THREET_BENCH_DIR")
    if d:
        os.makedirs(d, exist_ok=True)
        _BENCH_DIR = os.path.abspath(d)
    else:
        _BENCH_DIR = tempfile.mkdtemp(prefix="threet-bench-")
        if not keep:
            atexit.register(shutil.rmtree, _BENCH_DIR, True)
    return _BENCH_DIR


# ------------------------------------------------------------------ rutas y entorno
def enc(path):
    """Nombre de carpeta de estado por proyecto que usa Claude Code: todo lo no alfanumerico a '-'."""
    return re.sub(r"[^A-Za-z0-9]", "-", path)


def state_dir(home, proj):
    return os.path.join(home, ".claude", "projects", enc(proj))


def find_project_root(path):
    """--mem puede ser la raiz del proyecto (contiene memory/) o la propia carpeta memory/."""
    path = os.path.abspath(path)
    if os.path.isdir(os.path.join(path, "memory")):
        return path, os.path.join(path, "memory")
    if os.path.isfile(os.path.join(path, "_pendientes.md")) or os.path.isdir(os.path.join(path, "sessions")):
        return os.path.dirname(path), path
    raise SystemExit("--mem: no encuentro memory/ ni una memoria en " + path)


def check_plugin(path):
    path = os.path.abspath(path)
    if not os.path.isdir(os.path.join(path, "bin")):
        raise SystemExit("no es un plugin (falta bin/): " + path)
    return path


def clean_env(home, plugin, proj, tmp, extra=None):
    """Entorno minimo y repetible. Quita THREET_*/CLAUDE_*/PAPERCLIP_* de quien lanza el banco."""
    e = {}
    for k, v in os.environ.items():
        if k.startswith(("THREET_", "CLAUDE_", "PAPERCLIP_", "RECALL_", "ACTION_")):
            continue
        e[k] = v
    e.update(HOME=home, USERPROFILE=home, CLAUDE_PLUGIN_ROOT=plugin, CLAUDE_PROJECT_DIR=proj, TMPDIR=tmp,
             PYTHONUTF8="1", PYTHONIOENCODING="utf-8", LC_ALL=e.get("LC_ALL", "C.UTF-8"),
             GIT_CONFIG_GLOBAL=os.path.join(home, ".gitconfig"), GIT_CONFIG_NOSYSTEM="1")
    if extra:
        e.update(extra)
    return e


# ------------------------------------------------------------------ copias
def copy_tree(src, dst):
    """Copia exacta (conserva mtime, que importa para cualquier cache por mtime). Borra dst antes."""
    if os.path.lexists(dst):
        shutil.rmtree(dst)
    if os.path.isdir(src):
        shutil.copytree(src, dst, symlinks=True)
    else:
        os.makedirs(dst)


def write_text(path, text):
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def append_text(path, text):
    with open(path, "a", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


# ------------------------------------------------------------------ huella del arbol
SKIP_DIRS = {".git", "__pycache__"}
_TS = re.compile(rb"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")


def _ignorada(rel, name, ignore):
    for g in ignore:
        if fnmatch.fnmatch(name, g) or fnmatch.fnmatch(rel, g):
            return True
    return False


def tree_digest(roots, ignore=(), with_stat=False):
    """({ruta: sha256|dir|link:destino|modo}, [archivos ignorados]) de todo lo que cuelga de `roots`.

    `ignore`: globs (sobre el nombre y sobre la ruta relativa a su raiz) de archivos que el cambio declara
    nuevos (cachés). Se listan aparte para que ignorarlos no sea invisible. out-of-band.log lleva la hora
    de cada deteccion (strftime al segundo): se normaliza."""
    out, ign, stats = {}, [], {}
    for root in roots:
        root = os.path.abspath(root)
        for d, dirs, files in os.walk(root):
            dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS)
            for dn in dirs:
                p = os.path.join(d, dn)
                rel = os.path.relpath(p, root)
                if _ignorada(rel, dn, ignore):
                    ign.append(p)
                else:
                    out[p + "/"] = "dir"
            for fn in sorted(files):
                p = os.path.join(d, fn)
                rel = os.path.relpath(p, root)
                if fn.endswith(".pyc"):
                    continue
                if _ignorada(rel, fn, ignore):
                    ign.append(p)
                    continue
                try:
                    if os.path.islink(p):
                        out[p] = "link:" + os.readlink(p)
                        continue
                    with open(p, "rb") as fh:
                        data = fh.read()
                    if fn == "out-of-band.log":
                        data = _TS.sub(b"<TS>", data)
                    out[p] = hashlib.sha256(data).hexdigest() + ":%o" % (os.stat(p).st_mode & 0o777)
                    if with_stat:
                        k = os.lstat(p)
                        stats[p] = (k.st_mtime_ns, k.st_ino)
                except OSError as e:
                    out[p] = "err:" + str(e)
    return (out, ign, stats) if with_stat else (out, ign)


def diff_digest(a, b):
    ks = sorted(set(a) | set(b))
    return [k for k in ks if a.get(k) != b.get(k)]


def written_files(before, after):
    """Archivos nuevos, borrados o reescritos (mtime o inodo distinto), segun las dos instantaneas."""
    ks = set(before) | set(after)
    return sorted(p for p in ks if before.get(p) != after.get(p))


# ------------------------------------------------------------------ ejecucion
def run_proc(argv, env, cwd, stdin=b""):
    """(ms, cpu_ms, rc, stdout, stderr). CPU = user+sys de los hijos."""
    r0 = resource.getrusage(resource.RUSAGE_CHILDREN) if resource else None
    t0 = time.perf_counter()
    p = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, cwd=cwd)
    out, err = p.communicate(stdin)
    t1 = time.perf_counter()
    cpu = 0.0
    if resource:
        r1 = resource.getrusage(resource.RUSAGE_CHILDREN)
        cpu = (r1.ru_utime - r0.ru_utime) + (r1.ru_stime - r0.ru_stime)
    return (t1 - t0) * 1000, cpu * 1000, p.returncode, out, err


SID = "11111111-2222-4333-8444-555555555555"


def session_payload(proj, home, source="startup", sid=SID):
    """Payload del hook. `source` texto = SessionStart con esa fuente. `source` dict = otro evento (casos F2):
    ev (hook_event_name), extra (claves tras las comunes), sid (None = sin session_id), antes (claves que van
    ANTES de session_id, para probar otro orden). Orden por defecto MEDIDO con `claude -p` (2026-12-21):
    session_id primero, JSON compacto, en UserPromptSubmit, PreToolUse y PostToolUse."""
    if isinstance(source, dict):
        sid = source.get("sid", sid)
        d = dict(source.get("antes", {}))
        if sid is not None:
            d["session_id"] = sid
        d.update({"transcript_path": os.path.join(state_dir(home, proj), "%s.jsonl" % sid), "cwd": proj,
                  "permission_mode": "default", "hook_event_name": source.get("ev", "UserPromptSubmit")})
        d.update(source.get("extra", {}))
        # {PROJ} en un valor = la carpeta del proyecto de esta corrida (rutas de tool_input)
        return json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("{PROJ}", proj).replace("{ESC_M}", "\\u006d").encode("utf-8")   # {ESC_M}: una "m" escapada en el JSON
    d = {"session_id": sid, "transcript_path": os.path.join(state_dir(home, proj), sid + ".jsonl"), "cwd": proj,
         "hook_event_name": "SessionStart", "source": source}
    return json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def preparar_hook(home, proj, source):
    """Estado previo de un caso de hook: `estado` = contenido de .rule-reinject-<sid> (contador y entregas);
    `mem` = lista de operaciones sobre memory/ (F2b): ("viejo", rel, texto) escribe con mtime 1 h ANTES del
    sello (un archivo que ya estaba); ("rm", rel); ("fp", bytes) reescribe .journal/fingerprints.json;
    ("fp-trunc", n) lo corta a n bytes; ("fp-crlf",) le pone CRLF."""
    if not isinstance(source, dict):
        return
    mem = os.path.join(proj, "memory")
    fp = os.path.join(mem, ".journal", "fingerprints.json")
    for op in source.get("mem", ()):
        if op[0] == "pasado":
            # mkfixture fecha los mensuales a fin de mes: en diciembre quedan DESPUES del sello y la compuerta
            # de drift dispara siempre, en las dos variantes, sin probar su camino callado. Se llevan 60 s antes.
            base = os.stat(fp).st_mtime
            for raiz, dirs, files in os.walk(mem):
                dirs[:] = [d for d in dirs if d != ".journal"]
                for n in files:
                    p = os.path.join(raiz, n)
                    if os.stat(p).st_mtime >= base:
                        os.utime(p, (base - 60, base - 60))
        elif op[0] == "toca":
            # como tras un checkpoint: un indice recien escrito obliga a recall.sh a reconstruir
            append_text(os.path.join(mem, op[1]), "\n")
        elif op[0] == "viejo":
            p = os.path.join(mem, op[1])
            write_text(p, op[2])
            base = os.stat(fp).st_mtime if os.path.exists(fp) else time.time()
            os.utime(p, (base - 3600, base - 3600))
        elif op[0] == "rm":
            os.unlink(os.path.join(mem, op[1]))
        elif op[0] in ("fp", "fp-trunc", "fp-crlf", "fp-basura"):
            with open(fp, "rb") as fh:
                b = fh.read()
            if op[0] == "fp":
                b = op[1]
            elif op[0] == "fp-trunc":
                b = b[:op[1]]
            elif op[0] == "fp-crlf":
                b = b.replace(b"\n", b"\r\n")
            else:                      # una linea que no es clave entre claves validas: JSON invalido
                b = b.replace(b"{\n", b"{\n basura\n", 1)
            with open(fp, "wb") as fh:
                fh.write(b)
    if source.get("estado") is not None:
        sid = source.get("sid", SID) or ""
        safe = re.sub(rb"[^A-Za-z0-9_-]", b"-", sid.encode("utf-8")).decode("ascii")   # como `tr -c`: por byte
        write_text(os.path.join(state_dir(home, proj), ".rule-reinject-" + safe), source["estado"])


def _flip(c):
    if "a" <= c <= "z":
        return chr(ord("a") + (ord(c) - ord("a") + 1) % 26)
    if "A" <= c <= "Z":
        return chr(ord("A") + (ord(c) - ord("A") + 1) % 26)
    return None


def _en_sitio(path, desde):
    """Cambia UNA letra tras `desde` (mismo tamano, mismo inodo) y restaura el mtime: solo ctime lo delata."""
    st = os.stat(path)
    with open(path, "rb") as fh:
        b = bytearray(fh.read())
    i = b.find(desde.encode("utf-8"))
    if i < 0:
        return False
    i += len(desde)
    while i < len(b):
        n = _flip(chr(b[i])) if b[i] < 128 else None
        if n:
            b[i] = ord(n)
            break
        i += 1
    else:
        return False
    with open(path, "r+b") as fh:
        fh.write(bytes(b))
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))
    return True


def mutar_extra(mem, source):
    """Cambio extra entre pasadas de un caso (F2c): `en_sitio` edita en sitio la 2.a ficha con Contexto y la
    primera regla numerada del 2.o topic (mismo tamano, mtime restaurado). Una cache por mtime+tamano no lo ve."""
    if not (isinstance(source, dict) and source.get("en_sitio")):
        return
    hechos = 0
    ses = sorted(f for f in os.listdir(mem + "/sessions") if f.endswith(".md"))
    con = [f for f in ses if "## Contexto" in open(os.path.join(mem, "sessions", f), encoding="utf-8", errors="replace").read()]
    if len(con) > 1 and _en_sitio(os.path.join(mem, "sessions", con[1]), "## Contexto\n"):
        hechos += 1
    tops = sorted(f for f in os.listdir(mem + "/learnings") if f.endswith(".md")) if os.path.isdir(mem + "/learnings") else []
    for tp in tops[1:]:
        txt = open(os.path.join(mem, "learnings", tp), encoding="utf-8", errors="replace").read()
        m = re.search(r"(?m)^\d+\. \*\*", txt)
        if m and _en_sitio(os.path.join(mem, "learnings", tp), m.group(0)):
            hechos += 1
            break
    if hechos != 2:
        sys.exit("bench: la edicion en sitio no se aplico (%d de 2); la prueba de la cache no valdria" % hechos)


_SENUELO = '{"session_id":"senuelo-no-es-la-sesion"}'
_POST = {"ev": "PostToolUse", "extra": {"tool_name": "Bash", "tool_input": {"command": "echo " + _SENUELO},
                                         "tool_response": {"stdout": _SENUELO * 40, "stderr": ""}, "tool_use_id": "toolu_1"}}
_UPS = {"ev": "UserPromptSubmit", "extra": {"prompt": "revisa el compactador del journal y el indice de recall"}}


# Casos: nombre -> (tipo, script, argumentos con {MEM}, eventos sinteticos por defecto, fuente del hook).
# "py" corre `python3 <plugin>/bin/<script> <args>`; "hook" corre el comando de hooks.json por sh -c.
CASES = {
    "scan-count": ("py", "scan-secrets.py", ["{MEM}", "--count"], 0, None),
    "scan-dry": ("py", "scan-secrets.py", ["{MEM}"], 0, None),
    "scan-apply": ("py", "scan-secrets.py", ["{MEM}", "--apply"], 0, None),
    "compact": ("py", "journal-compact.py", ["--memory-dir", "{MEM}", "--budget", "10"], 30, None),
    "compact-quiet": ("py", "journal-compact.py", ["--memory-dir", "{MEM}", "--budget", "1", "--quiet"], 8, None),
    "compact-drift": ("py", "journal-compact.py", ["--memory-dir", "{MEM}", "--check-drift"], 0, None),
    "migracion-aviso": ("py", "learnings-migracion.py", ["--memory-dir", "{MEM}", "--aviso"], 0, None),
    "repair-dualwrite": ("py", "repair-dualwrite.py", ["{MEM}"], 0, None),
    "repair-dualwrite-apply": ("py", "repair-dualwrite.py", ["{MEM}", "--apply", "--fix-pipes"], 0, None),
    "session-start": ("hook", "session-start.sh", [], 0, "startup"),
    "session-start-clear": ("hook", "session-start.sh", [], 0, "clear"),
    "session-start-resume": ("hook", "session-start.sh", [], 0, "resume"),
    "session-start-eventos": ("hook", "session-start.sh", [], 6, "startup"),
    # F2a: contador y entrega de reglas. Cada paso de --warm/--twice cuenta otra vez sobre el mismo estado.
    "reinject-count": ("hook", "rule-reinject-count.sh", [], 0, _POST),
    "reinject-count-sin-id": ("hook", "rule-reinject-count.sh", [], 0, dict(_POST, sid=None)),
    "reinject-count-raro": ("hook", "rule-reinject-count.sh", [], 0, dict(_POST, sid="sesión/1 x\\y")),
    "reinject-count-orden": ("hook", "rule-reinject-count.sh", [], 0, dict(_POST, antes={"senuelo": _SENUELO, "a": {"session_id": "otra"}})),
    "reinject-nudge": ("hook", "rule-reinject-nudge.sh", [], 0, dict(_UPS, estado="130 0\n")),
    "reinject-nudge-nada": ("hook", "rule-reinject-nudge.sh", [], 0, dict(_UPS, estado="10 0\n")),
    "reinject-nudge-orden": ("hook", "rule-reinject-nudge.sh", [], 0, dict(_UPS, antes={"senuelo": _SENUELO, "a": {"session_id": "otra"}}, estado="80 1\n")),
    # F2b: journal-drift-nudge.sh (compuerta drift-gate.sh). Con --twice, `mutar` escribe a mano en
    # _pendientes.md: la segunda pasada TIENE que avisar en las dos variantes.
    "drift": ("hook", "journal-drift-nudge.sh", [], 0, dict(_UPS, mem=[("pasado",)])),
    "drift-no-indices": ("hook", "journal-drift-nudge.sh", [], 0, dict(_UPS, mem=[("pasado",),
        ("viejo", "_efficacy-notes.md", "# notas\n"), ("viejo", "pendientes/2026-05-archived-trackA.md", "# archivo\n")])),
    "drift-borrado": ("hook", "journal-drift-nudge.sh", [], 0, dict(_UPS, mem=[("pasado",), ("rm", "_research-index.md")])),
    "drift-fp-vacio": ("hook", "journal-drift-nudge.sh", [], 0, dict(_UPS, mem=[("pasado",), ("fp", b"")])),
    "drift-fp-llaves": ("hook", "journal-drift-nudge.sh", [], 0, dict(_UPS, mem=[("pasado",), ("fp", b"{}")])),
    "drift-fp-trunc": ("hook", "journal-drift-nudge.sh", [], 0, dict(_UPS, mem=[("pasado",), ("fp-trunc", 200)])),
    "drift-fp-invalido": ("hook", "journal-drift-nudge.sh", [], 0, dict(_UPS, mem=[("pasado",), ("fp", b'{\n "_pendientes.md": "x"\n}')])),
    # NO estan aqui, a proposito: un fingerprints.json con una linea basura entre claves validas, o sin la "}"
    # final. La compuerta de 2.128 no los veia (el conteo cuadraba) y la nueva si: DIFIEREN por diseno (cierra
    # p-a81f782ab4). Los prueba test-drift-nudge.sh. ("fp-basura",) y ("fp-trunc", -1) siguen disponibles.
    "drift-fp-crlf": ("hook", "journal-drift-nudge.sh", [], 0, dict(_UPS, mem=[("pasado",), ("fp-crlf",)])),
    # F2c: recall con reconstruccion del indice. --twice cambia memoria (reconstruye con la cache llena);
    # `en_sitio` ademas edita en sitio una ficha y un topic con el mtime restaurado.
    "recall": ("hook", "recall.sh", [], 0, dict(_UPS, en_sitio=True)),
    "recall-rebuild": ("hook", "recall.sh", [], 0, dict(_UPS, mem=[("toca", "_pendientes.md")])),
    "recall-build": ("py", "build-recall-index.py", ["{MEM}", "{MEM}/../.recall-prueba/indice.jsonl",
                     "{MEM}/../.recall-prueba/accion.json"], 0, {"en_sitio": True}),
    # F2f: check-index-registration.sh (PostToolUse Write|Edit).
    "index-reg-fuera": ("hook", "check-index-registration.sh", [], 0, {"ev": "PostToolUse", "extra": {
        "tool_name": "Write", "tool_input": {"file_path": "{PROJ}/src/app.py", "content": "x"}}}),
    "index-reg-ficha": ("hook", "check-index-registration.sh", [], 0, {"ev": "PostToolUse", "extra": {
        "tool_name": "Write", "tool_input": {"file_path": "{PROJ}/memory/sessions/9999-12-31-sin-registrar.md", "content": "x"}}}),
    "index-reg-escape": ("hook", "check-index-registration.sh", [], 0, {"ev": "PostToolUse", "extra": {
        "tool_name": "Write", "tool_input": {"file_path": "{PROJ}/{ESC_M}emory/sessions/9999-12-31-escapada.md", "content": "x"}}}),
    "reinject-nudge-raro": ("hook", "rule-reinject-nudge.sh", [], 0, dict(_UPS, sid="sesión/1", estado="60 1\n")),
}
CASE_ORDER = list(CASES)

HOOK_CMD = 'bash "${CLAUDE_PLUGIN_ROOT}/bin/%s"'


def case_argv(case, plugin, mem, script_override=None, args_override=None):
    tipo, script, args, _ev, _src = CASES[case] if case in CASES else ("py", script_override, args_override, 0, None)
    if tipo == "hook":
        return ["/bin/sh", "-c", HOOK_CMD % script]
    return [sys.executable, os.path.join(plugin, "bin", script)] + [a.replace("{MEM}", mem) for a in args]


# ------------------------------------------------------------------ eventos sinteticos del journal
def gen_events(mem, n, seed=1, hoy=None, start_ts=None):
    """Escribe n eventos (esquema v1 de journal-emit.py) en mem/.journal/pending/. Mezcla: 35 % pendiente.add,
    25 % resolve, 10 % update, 10 % session.add, 8 % learning.add, 6 % plan.upsert, 6 % research.upsert.
    resolve/update apuntan a ids abiertos de _pendientes.md sin repetir. Las fechas salen de `hoy` (AAAA-MM-DD; defecto: hoy)
    y los ts parten de mediodia UTC de ese dia: con `hoy` fijo la salida es repetible."""
    import datetime
    hoy_d = datetime.date.fromisoformat(hoy) if hoy else datetime.date.today()
    hoy = hoy_d.isoformat()
    if start_ts is None:
        start_ts = int(datetime.datetime(hoy_d.year, hoy_d.month, hoy_d.day, 12, tzinfo=datetime.timezone.utc).timestamp()) * 10 ** 9
    rnd = random.Random(seed)
    pend = os.path.join(mem, ".journal", "pending")
    os.makedirs(pend, exist_ok=True)
    ids = []
    try:
        with open(os.path.join(mem, "_pendientes.md"), encoding="utf-8", errors="replace") as fh:
            for ln in fh:
                if ln.startswith("- [ ]"):
                    m = re.search(r"_id: (p-[0-9a-f]{10})_", ln)
                    if m:
                        ids.append((m.group(1), ln[6:].split(" — _")[0][:40]))
    except OSError:
        pass
    rnd.shuffle(ids)
    ldir = os.path.join(mem, "learnings")
    topics = sorted(f[:-3] for f in os.listdir(ldir) if f.endswith(".md")) if os.path.isdir(ldir) else []
    sid = "00000000-0000-4000-8000-000000000001"
    ts = start_ts
    words = "journal compactador indice recall pendiente regla topic plan research sesion evento ancla cuarentena hash lock tabla fila celda".split()

    def frase(k=12):
        return " ".join(rnd.choice(words) for _ in range(k))
    kinds = (["add"] * 35 + ["resolve"] * 25 + ["update"] * 10 + ["session"] * 10 + ["learning"] * 8 + ["plan"] * 6 + ["research"] * 6)
    used = 0
    for i in range(n):
        k = rnd.choice(kinds)
        if k == "learning" and not topics:
            k = "add"
        ts += rnd.randint(1000, 5000)
        base = {"v": 1, "ts": ts, "session_id": sid, "agent_id": "bench@synthetic"}
        if k in ("resolve", "update") and used >= len(ids):
            k = "add"
        if k == "add":
            pid = "p-%010x" % rnd.getrandbits(40)
            ev = dict(base, type="pendiente.add", payload={"id": pid, "text": "Pendiente sintetico %d: %s" % (i, frase()),
                      "prioridad": rnd.choice(["Alta", "Media", "Baja"]), "origen": "[[sessions/%s-sintetica]]" % hoy,
                      "creado": hoy, "revisar": ""})
        elif k == "resolve":
            pid, pre = ids[used]
            used += 1
            ev = dict(base, type="pendiente.resolve", payload={"id": pid, "estado": "resolved", "sesion": "[[sessions/%s-sintetica]]" % hoy,
                      "nota": frase(5), "text_prefix": pre, "fecha": hoy})
        elif k == "update":
            pid, pre = ids[used]
            used += 1
            ev = dict(base, type="pendiente.update", payload={"id": pid, "text": "Texto corregido %d: %s" % (i, frase()),
                      "prioridad": "Media", "text_prefix": pre, "fecha": hoy})
        elif k == "session":
            ev = dict(base, type="session.add", payload={"slug": "%s-sint-%d" % ((hoy_d - datetime.timedelta(days=i % 28)).isoformat(), i), "date": (hoy_d - datetime.timedelta(days=i % 28)).isoformat(),
                      "status": "completada", "summary": frase(8), "commit": ""})
        elif k == "learning":
            ev = dict(base, type="learning.add", payload={"topic": rnd.choice(topics), "text": "**Regla sintetica %d** — %s" % (i, frase(14)),
                      "section": "", "quickref": "", "title": "", "when": "", "importance": "", "id": "l-%010x" % rnd.getrandbits(40)})
        elif k == "plan":
            ev = dict(base, type="plan.upsert", payload={"slug": "sint-%d" % (i % 7), "title": "Plan sintetico %d" % (i % 7),
                      "status": rnd.choice(["draft", "active", "testing"]), "date": hoy, "sesion": "[[sessions/%s-sintetica]]" % hoy,
                      "pendientes": "", "learnings": "", "inline": True, "promote": False, "parent": ""})
        else:
            ev = dict(base, type="research.upsert", payload={"slug": "sint-%d" % (i % 7), "tema": "Research sintetico %d" % (i % 7),
                      "status": "active", "date": hoy, "next_step": frase(4), "resultado": "",
                      "origen": "[[sessions/%s-sintetica]]" % hoy, "inline": True})
        name = "%d-%s-%d-%d.json" % (ts, sid, 99999, i)
        with open(os.path.join(pend, name), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(ev, fh, indent=1)
    return n


def pendiente_id(text, creado, origen):
    """Id canonico de un pendiente: sha1(texto normalizado + creado + origen)[:10] (la formula de journal-emit.py).
    Un id que no coincide sale como `ids_invented` en repair-dualwrite y avisa en cada arranque."""
    import hashlib
    import unicodedata

    def norm(t):
        return re.sub(r"\s+", " ", unicodedata.normalize("NFC", t or "")).strip()
    raw = "\n".join([norm(text), (creado or "").strip(), norm(origen)])
    return "p-" + hashlib.sha1(raw.encode("utf-8")).hexdigest()[:10]


# ------------------------------------------------------------------ secretos falsos (formas reales, valores inventados)
# Se arman por partes para que ningun buscador de secretos del repo los tome por reales.
def planta_secretos():
    return ["api_key = \"Zx9Qm2Lp7Rt4Vb8Nc3Kd6Hf1\"",
            "token ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8",
            "clave sk-ant-api03-" + "AbCdEf0123456789XyZw",
            "password:\n  Abcd1234Efgh5678Ijkl",
            "-----BEGIN RSA PRIVATE KEY-----",
            "AKIA" + "ABCDEFGHIJKLMNOP",
            "jwt eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.abcdefghijk1234",
            "secret: $ENV_VAR  password: changeme_please_now_1234"]


# Relleno de 40 bytes que la mutacion en sitio sustituye por un token del mismo largo (ghp_ + 36).
RELLENO_EN_SITIO = "x" * 40
TOKEN_EN_SITIO = "ghp_" + "Qw3Er5Ty7Ui9Op1As3Df5Gh7Jk9Lz1Xc3Vb5"


# ------------------------------------------------------------------ candado y estadistica
class Candado(object):
    """flock exclusivo en un archivo, tomado por tramos cortos para no acaparar la maquina. Sin fcntl: no-op."""

    def __init__(self, ruta, tramo=20.0):
        self.ruta, self.tramo, self.fh, self.t0 = ruta, tramo, None, 0.0

    def tomar(self):
        if not self.ruta or fcntl is None:
            return
        self.fh = open(self.ruta, "a+")
        fcntl.flock(self.fh, fcntl.LOCK_EX)
        self.t0 = time.time()

    def renovar(self):
        if self.fh is not None and time.time() - self.t0 > self.tramo:
            self.soltar()
            time.sleep(0.05)
            self.tomar()

    def soltar(self):
        if self.fh is not None:
            self.fh.close()
            self.fh = None


def pct(a, p):
    a = sorted(a)
    k = (len(a) - 1) * p / 100.0
    f = int(k)
    c = min(f + 1, len(a) - 1)
    return a[f] + (a[c] - a[f]) * (k - f)
