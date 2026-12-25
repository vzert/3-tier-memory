#!/usr/bin/env python3
"""
3-tier-memory plugin: compactador unico del journal (v2.12.0, Fases 1 y 2).

Aplica los eventos de memory/.journal/pending/ a los indices markdown, en orden de nombre
(= orden de emision), bajo un lock de directorio. Primitiva: mkdir — en POSIX, mkdir(2) es
atomico entre procesos (uno crea, el resto recibe EEXIST). Medido con la prueba de aceptacion
(2026-09-03) en macOS, Linux (python:3.12-slim, kernel 6.8) y Windows (Git Bash en
windows-latest, Python 3.12 nativo, sys.platform win32); en Windows ademas una sonda directa:
16 procesos x 40 rondas compiten por el mismo os.mkdir y siempre gana exactamente 1
(CreateDirectoryW es atomico). flock no existe como CLI en macOS, por eso no se usa. Cada .md
se escribe a tmp + os.replace; el os.replace (tambien el que mueve eventos a applied/ y
quarantine/ y el que sella el lock) se reintenta REPLACE_RETRIES veces ante PermissionError
porque en Windows un antivirus, el indexador u otro compactador pueden tener el archivo abierto
un instante; por la misma razon el lock se borra con rmtree_with_retry (medido: sin reintento
el lock quedaba huerfano en 1 de 5 ensayos en Windows). Cada evento aplicado se mueve a
applied/YYYY-MM/; un evento invalido o cuyo ancla no existe va a quarantine/ con un archivo
.reason al lado (y, desde 2.63.17, uno cuya aplicacion lanza otra excepcion: `error-interno:`, con
los indices que toco restaurados a como estaban antes del evento; ver deshacer_evento). Nunca se pierde un evento en silencio. Excepcion deliberada (2.22.0): un ancla
que el compactador sabe escribir sin mover nada se escribe — si falta el header de prioridad de
un `pendiente.add` (o de un `pendiente.reopen`), se crea y el evento se aplica, porque eso es el
estado normal de una instalacion anterior a 2.12.0 y mandarlo a cuarentena convertia una
migracion mecanica en trabajo para una persona.

Idempotente: re-aplicar un evento ya aplicado es no-op (la linea ya existe / ya no existe).
Deltas anclados, nunca regeneracion: insertar tras el header de prioridad, borrar linea por
id, llenar celda por id. Las ediciones a mano del humano sobreviven.

Fase 2 (sesiones, reglas, planes, research) — mismo principio, anclas de tabla:
  session.add      fila arriba de la tabla '## Sessions' de _session-index.md (clave: slug);
                   si ya existe, rellena status/summary/commit; poda a las 10 mas recientes
                   por la columna Fecha (filas sin fecha valida no se podan).
  learning.add     crea learnings/<topic>.md y su fila en '## Topic Files' si faltan; agrega
                   la regla con numero max+1 (bajo este lock: dos agentes nunca reciben el
                   mismo numero) al final de --section o del ultimo bloque antes de
                   '## Related'; si el archivo solo usa bullets, agrega bullet. --quickref
                   agrega la version corta numerada (max+1) en '## Quick Reference'.
                   Idempotente por texto normalizado. --supersedes N (2.45.0) retira N en el
                   MISMO escrito del topic file (`superada por #M`, M el numero nuevo): o las
                   dos cosas o ninguna.
  learning.retire  (2.45.0) anade `— ⊘ RETIRADA (FECHA, motivo[ por #N| por «P»]): nota` al
                   final de la regla anclada por prefijo, conservando su numero (I1);
                   --quickref-prefix quita esa linea del Quick Reference sin renumerar. --por N
                   tiene que ser una regla viva del mismo topic; un ciclo va a cuarentena.
                   --por-prefijo P (2.91.0) la nombra por el inicio de su texto, para una vineta
                   sin numero: una sola regla, distinta y viva; la marca dice `por #N` si es
                   numerada con numero unico y si no `por «P»`, con P limpio (ref_por_prefijo).
                   Replay = noop. Una regla que rewrite_rule no puede reescribir (2.69.0) recibe
                   la marca solo en su PRIMERA linea, con las guardias de learning.patch.
  learning.patch   (2.69.0) cambia un trozo literal `viejo` por `nuevo` en la PRIMERA linea de la
                   regla anclada por prefijo (--match-prefix en el topic, o --quickref-prefix en el
                   Quick Reference). No pasa por regla_reescribible: es la via para las reglas que
                   update no puede reescribir (anterior, bloque-multilinea, codigo-antes). El
                   trozo tiene que salir UNA vez en el texto de la regla (sin numero ni vineta,
                   marca de retirada ni comentarios); la linea conserva todo lo demas.
  plan.upsert     fila en '## Plans' por [[plans/plan-<slug>]] o, solo filas (inline), por
                   titulo; --promote convierte la UNICA fila (inline) con ese titulo en
                   [[plans/plan-<slug>|T]] si existe plans/plan-<slug>.md; actualiza Status, Sesion, Pendientes, Learnings (Fecha no cambia
                   en updates); poda
                   completed/abandoned/superseded a los 5 mas recientes por Fecha.
                   --parent <slug> anota la celda Status como '<status> (fase de
                   plan-<slug>)' sin ampliar la tabla; la jerarquia real vive en el
                   propio plan (frontmatter/narrativa), no en el indice.
  plan.reopen      (2.37.0) reversa explicita de un cierre: pone la celda Status en active
                   (conserva '(fase de plan-X)') y anota `plan-<slug>` + ts del evento en
                   .journal/reabiertos.log ANTES de tocar el indice. Un plan.upsert que
                   retroceda el status (cerrado -> no cerrado) es noop con WARN, y el replay de
                   un cierre anterior al reopen tambien: reabrir solo se hace con este evento.
                   Fila ya podada (2.62.2): la poda anota `poda-plan-<slug>` en reabiertos.log;
                   un plan.upsert con status no cerrado, sin fila, con ese registro y con el
                   frontmatter de plans/plan-<slug>.md en cerrado es noop con WARN. Para
                   reabrirlo se pone 'status: active' en el frontmatter y se reemite el upsert.
  research.upsert  fila en '## Active Research' o '## Completed Research' por
                   [[research/<slug>]] o Tema; completed la mueve de Active a Completed y un
                   research completado no vuelve a Active (monotono: reabrir es a mano). La celda
                   Archivo de una fila completada lleva `_completado: YYYY-MM-DD_` (fecha del
                   evento); la poda de Completed (5 mas recientes) va por esa fecha, y las filas
                   sin ella (a mano, o anteriores a 2.12.0) nunca se podan — igual que sesiones.
                   Al madurar, la fila de Completed conserva el Tema de la fila de Active (2.38.0):
                   un upsert no corrige el tema, y un `completed` que trajera el viejo desharia un
                   research.rename.
  research.rename  (2.38.0) reescribe SOLO la celda Tema de las filas cuyo Archivo es
                   [[research/<slug>]] (Active y/o Completed). Guardian de actualizacion perdida:
                   la celda tiene que seguir siendo --tema-viejo. Anota `research-<slug>` + ts en
                   .journal/reabiertos.log ANTES de escribir; un rename con ts anterior al ultimo
                   anotado es noop (su replay no deshace uno posterior). Una fila (inline) no se
                   renombra: cuarentena sin-identidad.
  session.amend    (2.40.0) corrige la Fecha (celda 0) y/o el alias (celda 1,
                   [[sessions/<slug>|alias]]) de las filas cuya celda 1 ES el enlace de esa
                   sesion. No poda: la poda por fecha se queda en session.add. Guardian por
                   celda (--fecha-vieja / --sesion-vieja, que el emisor lee de la fila viva) y
                   `session-fecha-<slug>` / `session-alias-<slug>` + ts en
                   .journal/reabiertos.log ANTES de escribir; una celda cuyo ts es anterior o
                   igual al ultimo anotado para ESA celda no se toca.
  Todo indice que se escribe recibe `updated: <hoy>` en su frontmatter.

Lock: memory/.journal/.lock (dir) con acquired_at + owner. TTL 60 s. Un lock vencido lo
reclama exactamente un proceso: el que gana mkdir de .lock-steal re-verifica el TTL y borra.
Portado de bin/lock-tier2-write.sh (0/20 solapes, 1/5 gana el robo).

Uso:
  journal-compact.py [--memory-dir DIR] [--budget SEG] [--log FILE] [--quiet]
    --budget  segundos maximos esperando el lock (default 10; el hook usa 1). Si vence,
              sale 0 sin aplicar: otro compactador tiene el lock y aplicara lo pendiente.
    --log     archivo al que se agregan lineas de traza; escribe `STOLEN` si reclamo un
              lock vencido (contrato de la prueba de aceptacion).
Salida: 0 ok (o lock ocupado); 1 error de entorno. Imprime `JOURNAL applied=N quarantined=N
pending_left=N [rescued=N] [noop=N]` salvo --quiet (en ese caso solo imprime si applied>0,
quarantined>0 o rescued>0). `rescued=N` son eventos que una version anterior mando a cuarentena por
un ancla que esta ya crea sola: se devuelven a pending/ y se aplican en la misma pasada.
`applied` cuenta solo eventos que cambiaron algo; un replay de evento ya aplicado se archiva
y cuenta en `noop`.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import time
import unicodedata
import uuid
from datetime import date

for _flujo in (sys.stdout, sys.stderr):
    if hasattr(_flujo, "reconfigure"):
        _flujo.reconfigure(encoding="utf-8")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import learning_marks  # noqa: E402  (bin/learning_marks.py: el marcador de regla retirada)
import learnings_layout  # noqa: E402  (donde vive cada seccion de _learnings.md: entera o partida)
ruta_qr = learnings_layout.ruta_qr          # archivo del ## Quick Reference
ruta_topics = learnings_layout.ruta_topics  # archivo de la tabla ## Topic Files


def rel_mem(mem, path):
    """Ruta relativa a memory/ con "/", para los motivos de cuarentena. En una memoria entera da
    "_learnings.md", asi que esos textos no cambian."""
    return os.path.relpath(path, mem).replace(os.sep, "/")

STALE_SECONDS = 60
POLL_SECONDS = 0.05
REPLACE_RETRIES = 5  # Windows: antivirus/indexador pueden tener el .md abierto un instante
EOL_DEFAULT = "\n"   # fichero nuevo o sin CRLF: LF, en cualquier sistema operativo
_ESCRITO = {}         # ruta absoluta -> sha256 de lo que atomic_write dejo en ella
# Mientras compact() aplica UN evento: ruta absoluta -> (bytes antes de su primera escritura en el
# evento, o None si no existia; entrada previa de _ESCRITO). Con un error-interno se restaura todo
# (deshacer_evento): el evento va a cuarentena sin dejar escrito ningun indice a medias. None
# fuera de un evento. _ANOTADAS: las (clave, ts) que el evento anoto en reabiertos.log.
# _DIRS_NUEVOS: los directorios que crear_dirs creo porque no existian, del mas alto al mas hondo.
_DESHACER = None
_ANOTADAS = None
_DIRS_NUEVOS = None
MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto",
         "Septiembre", "Octubre", "Noviembre", "Diciembre"]
ID_RE = re.compile(r"_id: (p-[0-9a-f]{10})_")
HEADERS = {"alta": "## Alta prioridad", "media": "## Media prioridad", "baja": "## Baja prioridad"}
# `_actualizado:` la pone `pendiente.update` cuando cambia el TEXTO de un pendiente vivo. Es la
# marca que dice "este `_id:` es el hash con el que nacio, no el del texto de hoy": sin ella,
# `repair-dualwrite.ids_invented` lo contaria como id inventado y `--fix-ids --apply` lo
# renombraria, que es justo la rotura de citas que el evento existe para evitar.
ACTUALIZADO_RE = re.compile(r"\s*—\s*_actualizado: \d{4}-\d{2}-\d{2}_")
# Donde empieza la cola de metadatos de una linea de Tier 2. La cola se conserva VERBATIM en un
# update: contiene `_origen:`/`_creado:`/`_id:`/`_revisar:` y cualquier clave que otro escribiera.
META_START_RE = re.compile(r"\s*—\s*_(?:origen|creado|id|revisar|actualizado|bloqueado|relacionado|retomar):")
SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")   # tambien guarda contra '../'
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
FECHA_ISO_RE = re.compile(r"\d{4}-\d{2}-\d{2}")   # con fullmatch: sin el `\n` final que `$` deja pasar


def fecha_iso(v):
    """La fecha AAAA-MM-DD de un evento, o ValueError. fromisoformat solo no basta: desde Python
    3.11 acepta `20261016` y `2026-W42-5`, y un `creado` asi reventaba en ensure_monthly DESPUES de
    escribir la linea de Tier 2, con el evento atascado en pending/ (2.63.7). En 3.9 los rechazaba."""
    if not (isinstance(v, str) and FECHA_ISO_RE.fullmatch(v)):
        raise ValueError(f"no es AAAA-MM-DD: {v!r}")
    return date.fromisoformat(v)


VENTANA_RE = re.compile(r"(\d{4}-\d{2}-\d{2})(?: (?:[01]\d|2[0-3]):[0-5]\d)?")


def ventana(v):
    """`_revisar` de un evento: AAAA-MM-DD con hora opcional ` HH:MM` (2.123.0), o ValueError. La
    misma forma que journal-emit.ventana_real."""
    m = VENTANA_RE.fullmatch(v) if isinstance(v, str) else None
    if not m:
        raise ValueError(f"no es AAAA-MM-DD[ HH:MM]: {v!r}")
    return fecha_iso(m.group(1))


CELL_SPLIT = re.compile(r"(?<!\\)\|")   # un `\|` dentro de una celda (alias de wikilink) no separa
MAX_SESSIONS = 10
MAX_PLANS_DONE = 5
# Primer token de la celda Status de un plan que lo da por CERRADO. Lo usan la poda y los dos
# guardianes de reversa (2.37.0); una sola tupla para que no puedan discrepar.
PLAN_CERRADO = ("completed", "abandoned", "superseded")
MAX_RESEARCH_DONE = 5
COMPLETADO_RE = re.compile(r"_completado: (\d{4}-\d{2}-\d{2})_")
RESEARCH_STATUS = ("active", "completed")

LOG_FILE = None


def log(msg):
    # Un registro del log es UNA linea. Los mensajes interpolan valores que vienen del EVENTO
    # (el motivo de una cuarentena lleva la prioridad o el id tal como llegaron), y el compactador
    # es su propia frontera de confianza: un evento escrito a mano con un salto de linea dentro
    # partia el registro en dos y lo dejaba sin recuperar por grep. Mismo defecto que `campo_log`
    # cierra en los logs de campos, en el otro escritor de lineas. (Adversario, ronda 4.)
    msg = campo_log(msg)
    if LOG_FILE:
        # newline="\n" tambien en el append: en modo texto, Windows escribiria CRLF y el log
        # quedaria MEZCLADO segun donde corriera cada pasada que le anade lineas.
        with open(LOG_FILE, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(msg + "\n")
    if msg.startswith("WARN"):
        print(msg)  # el agente que corre el checkpoint tiene que verlo, con o sin --log


class Quarantine(Exception):
    """El evento no se puede aplicar de forma segura; va a quarantine/ con este motivo."""


# ----------------------------------------------------------------------------- utilidades
def strip_accents(text):
    return "".join(ch for ch in unicodedata.normalize("NFD", text or "")
                   if unicodedata.category(ch) != "Mn")


def normalize_text(text):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text or "")).strip()


def read_lines(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read().split("\n")


def replace_with_retry(src, dst):
    """os.replace con REPLACE_RETRIES intentos ante PermissionError (Windows: antivirus o
    indexador con el archivo abierto un instante). Entre intentos espera 50, 100, 150 y 200 ms
    (4 esperas para 5 intentos); tras el ultimo fallo propaga sin dormir.
    Otros errores (ENOENT, EXDEV) no se reintentan: no son transitorios."""
    for attempt in range(REPLACE_RETRIES):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if attempt == REPLACE_RETRIES - 1:
                raise
            time.sleep(0.05 * (attempt + 1))


def rmtree_with_retry(path):
    """shutil.rmtree con REPLACE_RETRIES intentos. En Windows borrar un archivo que otro proceso
    tiene abierto da PermissionError (WinError 32): un compactador en espera lee acquired_at cada
    50 ms, asi que el que libera el lock choca con el a menudo. Medido en windows-latest
    (2026-09-03): con un solo intento el lock quedaba huerfano y los demas salian "busy" hasta el
    TTL. En POSIX el primer intento siempre basta. Devuelve True si el directorio ya no existe."""
    for attempt in range(REPLACE_RETRIES):
        shutil.rmtree(path, ignore_errors=True)
        if not os.path.exists(path):
            return True
        time.sleep(0.05 * (attempt + 1))
    return not os.path.exists(path)


def detect_eol(path):
    """Salto de linea que YA usa el fichero, para reescribirlo sin convertirlo.

    Misma regla que normalize-pendientes.py (`"\r\n" in text`) y a proposito: los dos tocan los
    mismos ficheros, y si discreparan cada pasada le daria la vuelta al fichero entero. Un fichero
    nuevo, vacio o sin ningun CRLF sale en LF."""
    try:
        with open(path, "rb") as fh:
            return "\r\n" if b"\r\n" in fh.read() else EOL_DEFAULT
    except OSError:
        return EOL_DEFAULT


def atomic_write(path, lines):
    """Escribe `lines` unidas por el salto de linea del propio fichero, garantizando salto final.

    read_lines parte por "\n", asi que el ultimo elemento de un fichero bien formado es "" — el
    centinela del salto final. Cuando un applier inserta AL FINAL (p. ej. apply_add_index sobre una
    seccion vacia que es la ultima del fichero), ese centinela deja de ser el ultimo y el fichero
    queda sin newline final: lo siguiente que se anada con `>>` se pega a la ultima linea. Medido
    2026-09-11 con un item legacy anadido a mano tras un pendiente.add. Se normaliza aqui, en el
    unico sitio por el que pasan todas las escrituras.

    CONTRATO, en tres partes:

    1. Un fichero que llegue SIN salto final sale CON el. Eso rompe el "byte a byte" para esa
       entrada concreta — a proposito: en `memory/` un fichero sin newline final es el bug, no un
       formato a preservar. (Lo marco el adversario en su ronda 3.)
    2. El salto de linea es el que el fichero YA tenia, no el del sistema operativo. `newline=""`
       apaga la traduccion de Python, que era la que mandaba antes: con el modo texto por defecto,
       este mismo fichero salia LF en macOS y CRLF en Windows. Un CRLF sin salto final no recibia
       "un \n pelado" — se convertia ENTERO a LF (medido 2026-09-11 sobre los bytes, no sobre una
       lectura con universal newlines, que es ciega a esto). Un repositorio compartido entre las dos
       plataformas le daba la vuelta al fichero entero en cada compactacion.
    3. `[]` y `[""]` escriben un fichero de cero bytes. Es la representacion correcta del fichero
       vacio y sobrevive el viaje de vuelta: read_lines("") devuelve [""].

    Un fichero con saltos MEZCLADOS sale con uno solo, el que diga detect_eol."""
    if lines and lines[-1] != "":
        lines = list(lines) + [""]
    eol = detect_eol(path)
    tmp = f"{path}.{os.getpid()}.tmp"
    datos = eol.join(lines)
    ap = os.path.abspath(path)
    if _DESHACER is not None and ap not in _DESHACER:
        try:
            with open(ap, "rb") as fh:
                antes = fh.read()
        except FileNotFoundError:
            antes = None
        _DESHACER[ap] = (antes, _ESCRITO.get(ap))
    try:
        with open(tmp, "w", encoding="utf-8", newline="") as fh:
            fh.write(datos)
        replace_with_retry(tmp, path)
    except BaseException:
        # Un sustituto suelto revienta en fh.write con el temporal ya creado: sin esto quedaba un
        # `<indice>.<pid>.tmp` vacio en memory/ por cada pasada que fallaba.
        try:
            os.remove(tmp)   # el temporal de atomic_write
        except OSError:
            pass
        raise
    # Se apunta el hash de lo que ACABAMOS de escribir. El sellado usa esto en vez de releer el
    # disco, para que una escritura ajena entre la ultima escritura del compactador y su sellado
    # no se cuele en la linea base. Misma razon que el `estado` de --check-drift. (Ronda 7.)
    _ESCRITO[os.path.abspath(path)] = hashlib.sha256(datos.encode("utf-8")).hexdigest()


def crear_dirs(d):
    """os.makedirs que, dentro de un evento, apunta en _DIRS_NUEVOS los directorios que no
    existian. deshacer_evento los borra si siguen vacios: sin esto, un error-interno dejaba en
    memory/ el directorio vacio del fichero nuevo que se habia borrado (p-058a36018c)."""
    nuevos = []
    if _DIRS_NUEVOS is not None:
        p = os.path.abspath(d)
        while not os.path.isdir(p):
            nuevos.append(p)
            padre = os.path.dirname(p)
            if padre == p:
                break
            p = padre
    os.makedirs(d, exist_ok=True)
    if _DIRS_NUEVOS is not None:
        _DIRS_NUEVOS.extend(reversed(nuevos))


def resolve_memory_dir(explicit):
    cand = explicit or os.environ.get("MEMORY_DIR")
    # memhome (2.52.0): en un worktree enlazado de git, la memoria es la del principal.
    import memhome
    if cand:
        return memhome.normaliza(cand)
    proj = memhome.home(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    local = os.path.join(proj, "memory")
    # .journal/ tambien vale como centinela: si alguien borro _pendientes.md, este es justo el
    # momento en que hay que poder decirlo, no el momento de quedarse ciego. (Ronda 6.)
    if os.path.isfile(os.path.join(local, "_pendientes.md")) or os.path.isdir(os.path.join(local, ".journal")):
        return local
    encoded = re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(proj))
    auto = os.path.join(os.path.expanduser("~"), ".claude", "projects", encoded, "memory")
    if os.path.isfile(os.path.join(auto, "_pendientes.md")) or os.path.isdir(os.path.join(auto, ".journal")):
        return auto
    return local


# ----------------------------------------------------------------------------- lock
class Lock:
    def __init__(self, journal, budget):
        self.dir = os.path.join(journal, ".lock")
        self.steal = os.path.join(journal, ".lock-steal")
        self.budget = budget
        self.owner = f"{os.getpid()}-{uuid.uuid4().hex[:8]}"
        self.held = False

    def _write_marker(self, name, value):
        # tmp + replace: un lector concurrente nunca ve el marcador a medio escribir
        # (un acquired_at vacio se leeria como 0 = vencido y provocaria un robo falso).
        tmp = os.path.join(self.dir, f".{name}.{self.owner}.tmp")
        # newline="\n" y encoding explicitos: es un marcador interno, sus bytes no deben depender
        # del sistema operativo ni de la configuracion regional del proceso.
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(value)
        replace_with_retry(tmp, os.path.join(self.dir, name))

    def _stamp(self):
        self._write_marker("owner", self.owner)
        self._write_marker("acquired_at", str(int(time.time())))

    def _acquired_at(self):
        """Epoch de adquisicion; si el marcador aun no existe, la mtime del directorio.

        Entre el mkdir y la escritura del marcador hay una ventana real (medida: 2-3 robos
        del mismo lock en 1 de 4 corridas). La mtime del directorio existe desde el mkdir
        mismo, asi que un lock recien creado nunca parece vencido. None = el directorio ya
        no existe (alguien lo libero): no esta vencido, hay que reintentar el mkdir.
        """
        try:
            with open(os.path.join(self.dir, "acquired_at")) as fh:
                return int(fh.read().strip())
        except (OSError, ValueError):
            pass
        try:
            return int(os.stat(self.dir).st_mtime)
        except OSError:
            return None

    def _is_stale(self):
        at = self._acquired_at()
        return at is not None and (int(time.time()) - at) > STALE_SECONDS

    def acquire(self):
        # memory/.journal/ puede no existir aun (proyecto que adopta v2.12.0 y corre el
        # compactador antes de emitir su primer evento: exactamente Step 3-pre del checkpoint).
        # Sin esto, os.mkdir del lock daba FileNotFoundError → "JOURNAL busy" falso.
        try:
            os.makedirs(os.path.dirname(self.dir), exist_ok=True)
        except OSError:
            return False
        deadline = time.monotonic() + self.budget
        while True:
            try:
                os.mkdir(self.dir)
            except FileExistsError:
                pass
            except OSError:
                return False  # fs de solo lectura, permisos: fail-open, no bloquear
            else:
                self.held = True
                try:
                    self._stamp()
                except OSError:
                    pass  # sin marcador, _acquired_at() usa la mtime del directorio: el lock sigue valido
                return True
            if self._is_stale():
                # Solo un proceso reclama: el que gana el mkdir del steal-gate. Re-verifica
                # el TTL dentro del gate — el lock pudo refrescarse o cambiar de dueno.
                try:
                    os.mkdir(self.steal)
                    try:
                        if self._is_stale():
                            rmtree_with_retry(self.dir)
                            log("STOLEN")
                    finally:
                        try:
                            os.rmdir(self.steal)
                        except OSError:
                            pass
                    continue
                except FileExistsError:
                    pass  # otro esta reclamando; esperar
            if time.monotonic() >= deadline:
                return False
            time.sleep(POLL_SECONDS)

    def refresh(self):
        if self.held:
            try:
                self._write_marker("acquired_at", str(int(time.time())))
            except OSError:
                pass

    def release(self):
        if not self.held:
            return
        try:
            with open(os.path.join(self.dir, "owner")) as fh:
                owner = fh.read().strip()
        except OSError:
            owner = ""
        if owner and owner != self.owner:
            return  # alguien nos robo el lock (TTL vencido): no borrar el suyo
        if not rmtree_with_retry(self.dir):
            log("RELEASE-FAILED")  # quedara huerfano hasta el TTL; lo roba el siguiente
        self.held = False


# ----------------------------------------------------------------------------- _pendientes.md
def find_id_line(lines, pid):
    for i, line in enumerate(lines):
        if line.lstrip().startswith("- [ ]") and f"_id: {pid}_" in line:
            return i
    return None


def line_text(line):
    s = line.strip()[5:].strip()
    return normalize_text(re.sub(r"\s*—\s*_(?:origen|creado|id|revisar|actualizado|bloqueado|relacionado|retomar):[^—]*", "", s))


def header_index(lines, prio):
    key = prio.lower()
    for i, line in enumerate(lines):
        if line.strip().lower().startswith(f"## {key}"):
            return i
    return None


# --- Anclas de prioridad: crearlas es parte de aplicar, no trabajo de una persona ------------
# Hasta 2.21.4 un `pendiente.add` sobre un `_pendientes.md` sin el header de su prioridad iba a
# quarantine/ con `no-anchor`, y el aviso pedia intervencion humana. Es el estado NORMAL de toda
# instalacion anterior a 2.12.0 (medido 2026-09-03: 9 de 38 proyectos locales sin al menos uno de
# los tres headers), y desde 2.12.1 el hook SessionStart ya lo arreglaba solo... salvo en los dos
# casos que se dan justo cuando duele: el plugin se actualiza con la sesion YA abierta (no hay
# otro SessionStart), y dos agentes arrancan a la vez (el normalizador pide el lock con 1 s de
# presupuesto y si no lo consigue no hace nada). Un header que falta es un ancla que el
# compactador sabe escribir; escribirla no pierde ni mueve nada, asi que cuarentenar el evento
# era mandarle a una persona un trabajo mecanico. La cuarentena queda para lo que de verdad
# necesita ojos: JSON roto, colision de id, fecha imposible, ancla borrada a mano.
#
# La politica de DONDE se inserta vive aqui y solo aqui: `normalize-pendientes.py` (hook
# SessionStart) importa estas dos funciones de este modulo. Dos copias de la misma regla es como
# se desincronizan (learning 72).
CANON_PRIOS = [("alta", HEADERS["alta"]), ("media", HEADERS["media"]), ("baja", HEADERS["baja"])]
ANY_HEADER_RE = re.compile(r"^##\s+", re.I)


def section_end(lines, start):
    """Indice de la primera linea `## ` despues de `start` (o len(lines))."""
    for i in range(start + 1, len(lines)):
        if ANY_HEADER_RE.match(lines[i]):
            return i
    return len(lines)


def plan_header_insertions(lines, keys=None):
    """[(indice, header)] a insertar para que existan los headers `keys` (default: los tres).

    Un header que falta va pegado a su vecino canonico: al final de la seccion del que le
    precede en el orden Alta, Media, Baja si existe, y si no, justo antes del que le sigue. Si
    los existentes estan desordenados NO se reordenan. Si no hay ninguno, van justo antes de
    `## Related` (o al final). Ninguna otra seccion se toca: `## Abiertos`, `## Como usar` y lo
    que tenga el usuario se quedan donde estan.
    """
    present = {key: header_index(lines, key) for key, _ in CANON_PRIOS}
    missing = [(key, h) for key, h in CANON_PRIOS
               if present[key] is None and (keys is None or key in keys)]
    if not missing:
        return []
    if all(v is None for v in present.values()):
        rel = header_index(lines, "related")
        at = rel if rel is not None else len(lines)
        return [(at, h) for _, h in missing]
    plan = []
    order = [k for k, _ in CANON_PRIOS]
    for key, h in missing:
        i = order.index(key)
        earlier = [present[k] for k in order[:i] if present[k] is not None]
        later = [present[k] for k in order[i + 1:] if present[k] is not None]
        if earlier:
            at = section_end(lines, max(earlier))
        elif later:
            at = min(later)
        else:
            at = len(lines)
        plan.append((at, h))
    return plan


def insert_headers(lines, plan):
    """Aplica un plan de `plan_header_insertions` y devuelve las lineas nuevas."""
    out = list(lines)
    rank = {h: i for i, (_, h) in enumerate(CANON_PRIOS)}
    # De atras hacia delante para que los indices previos sigan valiendo; a igual indice, primero
    # Baja, luego Media, luego Alta, para que queden en orden canonico.
    for at, h in sorted(plan, key=lambda x: (x[0], rank[x[1]]), reverse=True):
        block = [h, ""]
        if at > 0 and out[at - 1].strip() != "":
            block = ["", h, ""]
        if at < len(out) and out[at].strip() == "":
            block = block[:-1]
        out[at:at] = block
    return out


def ensure_header(lines, prio):
    """(lineas, indice_del_header, creado). Crea el header de `prio` si falta."""
    h = header_index(lines, prio)
    if h is not None:
        return lines, h, False
    key = prio.lower()
    if key not in HEADERS:
        return lines, None, False
    lines = insert_headers(lines, plan_header_insertions(lines, keys={key}))
    return lines, header_index(lines, prio), True


def _cargar_pendiente_id():
    """`journal-emit.pendiente_id`, importado del script vecino: una sola definicion del hash.

    Re-teclearlo aqui seria la tercera copia de la misma formula (journal-emit la define,
    repair-dualwrite la importa por su cuenta), y dos copias de una regla es como se
    desincronizan en silencio — el mismo defecto que ya costo 2.15.0 (learning 150).
    """
    import importlib.util
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "journal-emit.py")
    if not os.path.isfile(path):
        return None
    try:
        spec = importlib.util.spec_from_file_location("je", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.pendiente_id
    except Exception:
        return None


def campo_log(valor):
    """Un campo apto para un log de una linea por registro, con tabuladores de separador.

    Un `\\t` crudo corre el campo de sitio y un `\\n` crudo parte el registro en dos lineas: el
    contenido sigue ahi byte a byte, pero deja de ser recuperable con el `grep` con el que se
    recupera. "Byte-completo" no es "recuperable", y la diferencia solo se ve cuando el texto
    viene de un evento escrito a mano — el compactador es su propia frontera de confianza, asi
    que ese texto SI llega hasta aqui sin pasar por `normalize_text`. (Adversario, ronda 3.)

    Se escapan, no se borran: secuencias literales de dos caracteres que conservan el dato y lo
    dejan en una sola linea. `\\` primero, o desescapar seria ambiguo.

    CR y LF se escapan por separado, y con eso `\\r`, `\\n` y `\\r\\n` ya salen distintos — no hace
    falta un caso propio para CRLF, y tenerlo era un no-op que hacia creer que la distincion la
    compraba el. Mandar los tres al mismo `\\n`, como hacia la primera version, deja el registro
    en una linea pero ya no permite reconstruir el original: media promesa. (Adversario, rondas
    4 y 5; la inyectividad se comprobo con 200.000 cadenas aleatorias sobre {\\, tab, CR, LF}.)
    """
    return (str(valor if valor is not None else "")
            .replace("\\", "\\\\").replace("\t", "\\t")
            .replace("\n", "\\n").replace("\r", "\\r"))


def anotar_add_descartado(mem, p):
    """Guarda entero el `pendiente.add` que se descarta sobre una linea ya corregida.

    Devuelve la ruta relativa donde quedo, o una frase que diga que no se pudo escribir — nunca
    se afirma un destino que no se logro. Igual que `anotar_nota_perdida`, el log sobrevive a un
    `--quiet >/dev/null` (recall.sh corre el compactador asi), que es la diferencia entre "no en
    silencio" y "no en silencio salvo por el camino que mas corre".
    """
    try:
        d = os.path.join(mem, ".journal")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "adds-descartados.log"), "a",
                  encoding="utf-8", newline="\n") as fh:
            campos = [date.today().isoformat(), p.get("id"), p.get("creado"),
                      p.get("origen"), p.get("prioridad"), p.get("text")]
            fh.write("\t".join(campo_log(c) for c in campos) + "\n")
        return ".journal/adds-descartados.log"
    except Exception:
        return "NINGUN SITIO (no se pudo escribir el log)"


def add_es_su_propio_origen(p):
    """¿El id de este `pendiente.add` es el hash de SU PROPIO texto+creado+origen?

    Descarta el evento que simplemente AFIRMA un id sin que su contenido lo produzca. Ojo con lo
    que NO prueba: coherencia no es procedencia. Dos textos distintos pueden dar el mismo id de
    40 bits —un adversario externo construyo el par por fuerza bruta en minutos— y esta funcion
    dice True para los dos. Por eso quien la llama no se limita a descartar el add: lo escribe
    entero en `.journal/adds-descartados.log` primero (ver `anotar_add_descartado`).

    Si no se puede comprobar (journal-emit.py no esta al lado, copia suelta), se responde False:
    el camino conservador es la cuarentena que ya habia, no un descarte apoyado en una
    comprobacion que no llego a correr.
    """
    fn = _cargar_pendiente_id()
    if fn is None:
        return False
    try:
        return fn(p.get("text", ""), p.get("creado", ""), p.get("origen", "")) == p.get("id")
    except Exception:
        return False


def apply_add_index(mem, p):
    path = os.path.join(mem, "_pendientes.md")
    if not os.path.isfile(path):
        raise Quarantine("no-index: _pendientes.md no existe")
    lines = read_lines(path)
    i = find_id_line(lines, p["id"])
    if i is not None:
        if line_text(lines[i]) != normalize_text(p["text"]):
            # Una linea con `_actualizado:` tiene el texto corregido a proposito por un
            # `pendiente.update`, conservando su id. El texto del add ya NO es el de la linea y
            # eso es correcto, no una colision: cuarentenarlo mandaria a una persona el replay
            # normal de un add (dos sesiones emiten el mismo pendiente el mismo dia).
            #
            # La marca SOLA no basta para decidirlo. Es texto en un fichero que cualquiera puede
            # escribir a mano, asi que si fuera suficiente, escribirla convertiria una colision
            # de verdad —dos pendientes distintos bajo el mismo id— en un descarte silencioso del
            # segundo. Lo que se exige ADEMAS es que el evento sea coherente consigo mismo: que
            # su id sea el hash de SU PROPIO texto+creado+origen, o sea, que de verdad sea el
            # add con el que ese id nacio. Un evento forjado no pasa esa comprobacion por mucha
            # marca que lleve la linea. (Adversario externo, ronda 1.)
            if ACTUALIZADO_RE.search(lines[i]) and add_es_su_propio_origen(p):
                # `add_es_su_propio_origen` prueba COHERENCIA, no PROCEDENCIA: un adversario
                # externo construyo por fuerza bruta dos textos distintos que, con el mismo
                # creado y origen, dan el mismo id de 40 bits, y la comprobacion dice True para
                # los dos. O sea que un add que NO es el de nacimiento puede llegar hasta aqui.
                # Distinguirlos es imposible — el texto de nacimiento ya no esta en ningun sitio,
                # justo porque el update lo reemplazo.
                #
                # Asi que lo que se cierra no es la ambiguedad, es la PERDIDA: el evento
                # descartado se escribe entero en un log del journal antes de soltarlo. El caso
                # comun (replay del add de nacimiento) sigue sin molestar a nadie, y el caso raro
                # (una colision real) deja el pendiente recuperable en vez de desaparecer.
                # Mismo patron que `anotar_nota_perdida`. (Adversario externo, ronda 2.)
                destino = anotar_add_descartado(mem, p)
                log(f"WARN add: {p['id']} ya existe con el texto corregido por un "
                    f"pendiente.update — el add se descarta y queda entero en {destino}")
                return False
            raise Quarantine(f"id-collision: {p['id']} ya existe con otro texto")
        return False  # idempotente: ya aplicado
    lines, h, _creado = ensure_header(lines, p["prioridad"])
    if h is None:
        # Guarda, no camino: `validar` ya cuarentena una prioridad no canonica como `malformed`
        # antes de llegar aqui. Se queda para que un llamador futuro no inserte en None.
        raise Quarantine(f"no-anchor: prioridad '{p['prioridad']}' no es Alta, Media ni Baja")
    rev = f" — _revisar: {p['revisar']}_" if p.get("revisar") else ""
    blq = f" — _bloqueado: {p['bloqueado']}_" if p.get("bloqueado") else ""
    rel = f" — _relacionado: {', '.join(p['relacionado'])}_" if p.get("relacionado") else ""
    new = (f"- [ ] {p['text']} — _origen: {p['origen']}_ — _creado: {p['creado']}_ "
           f"— _id: {p['id']}_{rev}{blq}{rel}")
    # Insertar tras el header y su linea en blanco (si la hay): lo nuevo arriba.
    at = h + 1
    if at < len(lines) and lines[at].strip() == "":
        at += 1
    lines.insert(at, new)
    # Seccion vacia: el siguiente es otro header; conservar la linea en blanco entre ambos.
    if at + 1 < len(lines) and lines[at + 1].startswith("## "):
        lines.insert(at + 1, "")
    atomic_write(path, lines)
    return True


def apply_resolve_index(mem, p):
    path = os.path.join(mem, "_pendientes.md")
    if not os.path.isfile(path):
        raise Quarantine("no-index: _pendientes.md no existe")
    lines = read_lines(path)
    i = find_id_line(lines, p["id"])
    if i is None:
        return False  # ya borrada (idempotente) o cerrada a mano
    # ESTE cierre concreto ya se revirtio con un reopen: no se vuelve a aplicar. Sin esta guarda,
    # un replay del resolve original volvia a cerrar un pendiente que alguien habia reabierto a
    # proposito — el reopen devuelve la linea viva y el evento viejo la encuentra otra vez.
    # Deshacer en silencio una decision deliberada del usuario es peor que el hueco que esta
    # version viene a cerrar. Lo encontro un adversario externo. Un cierre NUEVO tiene otro ts y
    # pasa: solo se frena la reaplicacion del que ya se deshizo.
    if fue_revertido(mem, p["id"], p.get("_ts", 0)):
        log(f"WARN resolve: {p['id']} se reabrio despues de este mismo cierre — el evento no se "
            f"reaplica. Si hay que cerrarlo otra vez, emite un pendiente.resolve nuevo.")
        return False
    prefix = normalize_text(p.get("text_prefix") or "")
    if prefix and not line_text(lines[i]).startswith(prefix):
        raise Quarantine(f"prefix-mismatch: la linea {p['id']} no empieza por '{prefix[:40]}'")
    # 2.31.0: se archiva VERBATIM antes de borrar. Hasta aqui `resolve` hacia `del lines[i]` sin
    # guardar nada, asi que `reopen` —que solo mira _caducados.md— devolvia False en silencio sobre
    # un resuelto y un cierre equivocado no tenia vuelta atras por evento. El 2026-09-19 se reabrio
    # uno a mano en tres pasos que solo funcionaron por casualidad, y con journal_strict=1 ni eso.
    # Se archiva la prioridad porque la seccion de la que sale es el unico sitio que la sabe: sin
    # ella, reopen devuelve la linea a la seccion equivocada (mismo fallo que expire ya tuvo).
    archivar_linea(
        resueltos_path(mem), RESUELTOS_HEAD, lines[i].rstrip("\n"), p["id"],
        f"_resuelto: {p.get('fecha') or date.today().isoformat()}_"
        f" — _estado: {p.get('estado') or '?'}_"
        f" — _prio: {seccion_de(lines, i) or '?'}_", p.get("_ts", 0))
    del lines[i]
    # No dejar dos lineas en blanco seguidas donde estaba la borrada.
    # `len(lines) - 1` y no `len(lines)`: read_lines parte por "\n", asi que el ultimo elemento
    # es el centinela del salto final del archivo. Borrarlo deja el fichero sin newline final.
    if 0 < i < len(lines) - 1 and lines[i].strip() == "" and lines[i - 1].strip() == "":
        del lines[i]
    atomic_write(path, lines)
    return True


# ----------------------------------------------------------------------------- pendientes/YYYY-MM.md
def escape_cell(text):
    """Texto apto para una celda de tabla: una linea, `|` suelto escapado (`\\|` ya escrito se respeta).

    Inversa de split_cells/CELL_SPLIT. Sin esto, un `|` del texto parte la fila y la deja
    irresoluble (ver apply_resolve_monthly).
    """
    t = re.sub(r"\s+", " ", normalize_text(text))
    return re.sub(r"(?<!\\)\|", r"\\|", t)


def monthly_path(mem, creado):
    return os.path.join(mem, "pendientes", creado[:7] + ".md")


def anotar_nota_perdida(mem, path, pid, nota):
    """Guarda en disco la nota de cierre que no cabe en una fila sin `Sesion resolucion`.

    El `WARN` solo no basta: `recall.sh` corre el compactador con `--quiet >/dev/null 2>&1`, asi
    que por ese camino la nota se iria sin dejar rastro — "no en silencio" era cierto para el
    checkpoint y falso para ese hook (adversario externo, ronda 1, H4). Esto no reescribe la
    tabla de nadie: deja la nota en un log propio del journal, con su id y su fichero, para que
    se pueda recuperar a mano.
    """
    try:
        d = os.path.join(mem, ".journal")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "notas-sin-columna.log"), "a",
                  encoding="utf-8", newline="\n") as fh:
            campos = [date.today().isoformat(), os.path.basename(path), pid, nota]
            fh.write("\t".join(campo_log(c) for c in campos) + "\n")
        return True
    except Exception:
        return False


def header_issue(lines):
    """Que le pasa a la cabecera de este mensual, o None si esta bien. No la arregla.

    `ensure_monthly` escribe la cabecera canonica de 7 columnas SOLO al crear el fichero, y
    hasta 2.18.0 nadie la volvia a mirar: un mensual con cabecera de 5 columnas convivia
    indefinidamente con filas de 7 que el propio compactador le escribia encima, sin un aviso.
    Medido 2026-09-11 en una instalacion real: `2026-08.md` con 5 columnas — le faltaba
    `Sesion resolucion`, justo la que registra que sesion cerro el item — y `2026-09.md` con 6.
    """
    hmap = header_map(lines)
    if hmap is None:
        return "cabecera ausente o con nombres de columna que no se reconocen"
    if hmap == list(range(7)):
        return None
    faltan = [CANON_COLS[c] for c in range(7) if c not in hmap]
    return f"cabecera de {len(hmap)} columnas; falta(n): {', '.join(faltan)}"


def ensure_monthly(path, ym):
    if os.path.isfile(path):
        lines = read_lines(path)
        problema = header_issue(lines)
        if problema:
            # No se reescribe: cambiar la cabecera de un historial ajeno es una migracion, y se
            # decidio no hacerla desde aqui. Se avisa, con el fichero y que columna falta.
            log(f"WARN monthly: {os.path.basename(path)} — {problema}. Las filas nuevas se "
                f"escriben con las 7 columnas canonicas; revisa la cabecera a mano.")
        return lines
    crear_dirs(os.path.dirname(path))
    y, m = ym.split("-")
    mes = MESES[int(m) - 1] if 1 <= int(m) <= 12 else m
    return [
        "---", "type: pendientes-archive", f"month: {ym}",
        f"created: {date.today().isoformat()}", "---",
        f"# Pendientes — {mes} {y}", "",
        "| # | Pendiente | Prioridad | Creado | Origen | Resuelto | Sesion resolucion |",
        "|---|---|---|---|---|---|---|",
        "", "## Related", "- [[_pendientes]]", "",
    ]


# Columnas canonicas del mensual. El indice es el que usan TODOS los lectores y escritores
# (cells[COL_PRIO] es la prioridad, cells[COL_RESUELTO] la fecha de cierre), sea cual sea la
# forma que la fila tenga EN DISCO. Medido 2026-09-11 en una instalacion real: conviven cuatro
# formas — 7 celdas con numero, 6 con numero (sin `Sesion resolucion`), 6 sin numero y 5 sin
# numero (sin `#` ni `Sesion resolucion`) — porque `ensure_monthly` solo escribe la cabecera
# canonica al CREAR el fichero y nada la valida despues.
COL_NUM, COL_TEXT, COL_PRIO, COL_CREADO, COL_ORIGEN, COL_RESUELTO, COL_SESION = range(7)
CANON_COLS = ["#", "Pendiente", "Prioridad", "Creado", "Origen", "Resuelto", "Sesion resolucion"]
PRIO_CELL = re.compile(r"^(Alta|Media|Baja)$", re.I)
MID_RE = re.compile(r"_id:\s*(p-[0-9a-f]{10})_")
_COL_ALIAS = {"#": 0, "n": 0, "num": 0, "pendiente": 1, "item": 1, "prioridad": 2, "prio": 2,
              "creado": 3, "origen": 4, "resuelto": 5, "sesion resolucion": 6, "sesion": 6}


_COLKEY_CACHE = {}
_NO_ASCII = re.compile(r"[^\x00-\x7f]+")


def _colkey(cell):
    """Nombre de columna comparable: minusculas, sin tildes, espacios colapsados."""
    r = _COLKEY_CACHE.get(cell)
    if r is not None:
        return r
    t = unicodedata.normalize("NFD", (cell or "").strip().lower())
    if not t.isascii():           # un caracter ASCII nunca es combinante: solo se miran los tramos no ASCII
        t = _NO_ASCII.sub(lambda m: "".join(c for c in m.group() if not unicodedata.combining(c)), t)
    r = re.sub(r"\s+", " ", t).strip()
    if len(_COLKEY_CACHE) < 50000:
        _COLKEY_CACHE[cell] = r
    return r


def header_map(lines):
    """[indice canonico de cada columna EN DISCO] leido de la cabecera, o None si no se reconoce.

    Una cabecera corta no tiene columnas *distintas*: tiene las canonicas menos algunas, y es la
    unica fuente que dice CUALES faltan sin adivinar. Se exige que los nombres sean canonicos,
    distintos y en orden creciente; cualquier otra cosa devuelve None y la fila se alinea por su
    forma.
    """
    for line in lines:
        s = line.strip()
        if not s.startswith("|") or is_separator(line):
            continue
        keys = [_colkey(c) for c in split_cells(line)]
        if keys and all(k in _COL_ALIAS for k in keys):
            idx = [_COL_ALIAS[k] for k in keys]
            if len(set(idx)) == len(idx) and idx == sorted(idx):
                return idx
        return None          # la primera fila de tabla no es una cabecera reconocible
    return None


def align_row(line, hmap=None):
    """(cells7, colmap) de una fila de mensual, o (None, motivo) si no se puede alinear.

    `cells7` sale SIEMPRE en orden canonico, asi que quien escribe indexa igual con una fila de
    7, de 6 o de 5 celdas, con numero o sin el. `colmap` dice que columna canonica ocupa cada
    celda en disco, para devolver la fila con SU MISMA forma (ver `render_row`): esto no
    normaliza ni numera nada, que es justo lo que no se quiere hacerle al historial de nadie.

    El ancla es la FECHA de `Creado`, no la prioridad. Una prioridad no canonica (`Media→Alta`,
    escrita a mano) es un problema de VALOR con las columnas en su sitio; exigirla aqui haria
    ilocalizable esa fila y el compactador le escribiria una segunda al lado — el mismo defecto
    que este alineador cierra. Los valores raros se reportan aparte (`odd_value_rows`).

    Donde NO se adivina, y por que. Una fila corta admite mas de una lectura: `| 56 | texto |
    Alta | 2026-07-20 | algo | algo |` puede ser "le falta `Sesion resolucion`" o "le falta
    `Origen`", y la fecha de `Creado` esta en su sitio en las dos. Si se elige mal, un cierre
    escribe la fecha sobre la celda equivocada — o sea que el lector tolerante INTRODUCE la
    perdida de datos que venia a cerrar (adversario externo, ronda 1, H1).
    La cabecera del fichero es lo que rompe el empate, y solo ella:
      - cabecera reconocida y la fila tiene SUS columnas -> mapa exacto;
      - cabecera reconocida y la fila es mas CORTA -> faltan las celdas FINALES, que es lo que
        significa una fila corta en markdown (la tabla la renderiza asi);
      - cabecera reconocida SIN `#` y la fila trae una celda mas, empezando por un numero -> es
        una fila de 7 que el compactador escribio en un fichero de cabecera corta;
      - cabecera NO reconocida -> solo se aceptan las dos formas donde NO falta ninguna columna
        (7 celdas con numero, 6 sin numero). Cualquier otra se devuelve sin alinear, con su
        motivo, y la cuenta `unaligned_rows`.
    """
    raw = split_cells(line)
    n = len(raw)
    if n < 4:
        return None, f"{n} celdas: menos que las cuatro minimas (texto, prioridad, creado, origen)"
    if n > 7:
        return None, f"{n} celdas: mas de 7 (un `|` crudo en el texto parte la fila)"
    numerada = bool(re.match(r"^\s*\d+\s*$", raw[0] or ""))
    cands = []
    if hmap:
        if len(hmap) == n:
            cands.append(list(hmap))
        elif n < len(hmap):
            cands.append(list(hmap[:n]))
        elif numerada and 0 not in hmap and n == len(hmap) + 1:
            cands.append([0] + list(hmap))
    if n == 7 and numerada:
        cands.append(list(range(0, 7)))
    elif n == 6 and not numerada:
        cands.append(list(range(1, 7)))
    for cmap in cands:
        if max(cmap) > 6:
            continue
        cells = [""] * 7
        for pos, col in enumerate(cmap):
            cells[col] = raw[pos]
        if DATE_RE.match(cells[COL_CREADO]):
            return cells, cmap
    if not cands:
        return None, (f"{n} celdas" + (" con numero" if numerada else " sin numero") +
                      ", y la cabecera del fichero no dice que columnas son: la fila admite mas "
                      f"de una lectura y no se adivina")
    return None, (f"{n} celdas y ninguna alineacion deja una fecha en `Creado` "
                  f"(candidatas: {cands})")


def render_row(cells7, cmap):
    """La fila de vuelta con la MISMA forma en disco que tenia. No normaliza ni numera.

    Las dos celdas finales vacias se escriben `| | |` como las escribe `apply_add_monthly`: con
    `join_cells` saldria `|  |  |` y la fila no volveria byte a byte a como nacio.
    """
    return re.sub(r"\|\s+\|\s+\|$", "| | |",
                  "| " + " | ".join(cells7[c] for c in cmap) + " |")


def monthly_rows(lines, solo=None):
    r"""[(indice, cells7, colmap)] de cada fila alineable del mensual, CON o SIN numero.

    La version anterior filtraba por `^\|\s*\d+\s*\|`, asi que una fila sin la columna `#` no
    existia para nadie: `find_monthly_row` no la encontraba, `apply_add_monthly` escribia una
    SEGUNDA fila para el mismo pendiente y `apply_resolve_monthly` dejaba un WARN y perdia la
    fecha de cierre y la sesion que lo cerro. Medido 2026-09-11: 39 filas asi en una instalacion.
    """
    hmap = header_map(lines)
    out = []
    for i, line in enumerate(lines):
        if solo is not None and solo not in line:
            continue                      # el llamante solo quiere filas que citan `solo`
        s = line.strip()
        if not s.startswith("|") or is_separator(line):
            continue
        cs = split_cells(line)
        if cs and all(_colkey(c) in _COL_ALIAS for c in cs):   # perezoso: la 1.a celda de un dato ya no es alias
            continue                      # una fila cuyas celdas son TODAS nombres de columna
                                          # es la cabecera, no un pendiente
        cells, cmap = align_row(line, hmap)
        if cells is None:
            continue
        out.append((i, cells, cmap))
    return out


def table_rows(lines):
    """(indice, celdas) de cada fila NUMERADA de la tabla.

    Deliberadamente solo numeradas: lo unico que queda que la usa es el calculo del numero
    siguiente, que necesita justo las que llevan numero. Para localizar un pendiente por id,
    leer su prioridad o diagnosticar una fila, usar `monthly_rows`, que tambien ve las que no
    lo llevan.
    """
    out = []
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith("|") and re.match(r"^\|\s*\d+\s*\|", s):
            cells = split_cells(line)
            out.append((i, cells))
    return out


def last_table_line(lines):
    last = None
    for i, line in enumerate(lines):
        if line.strip().startswith("|"):
            last = i
    return last


CADUCADOS = "_caducados.md"
CADUCADOS_HEAD = [
    "---",
    "type: pendientes-caducados",
    "---",
    "",
    "# Pendientes caducados",
    "",
    "Items archivados por edad (`expire-pendientes.py`). **No estan resueltos**: dejaron de ser un",
    "compromiso. La linea se guarda verbatim para que `pendiente.reopen` la devuelva intacta.",
    "",
]


def caducados_path(mem):
    return os.path.join(mem, "pendientes", CADUCADOS)


RESUELTOS = "_resueltos.md"
RESUELTOS_HEAD = [
    "---",
    "type: pendientes-resueltos",
    "---",
    "",
    "# Pendientes resueltos",
    "",
    "Items CERRADOS (`pendiente.resolve`). La linea se guarda verbatim para que",
    "`pendiente.reopen` pueda devolverla intacta: hasta 2.31.0 `resolve` la borraba sin archivar,",
    "asi que un cierre equivocado no tenia vuelta atras por evento y habia que rehacerlo a mano.",
    "",
    "Fichero APARTE de `_caducados.md` a proposito: ese lo lee `expire-pendientes.py`, y meter",
    "aqui los resueltos le cambiaria la cuenta de lo que caduco por edad.",
    "",
]


def resueltos_path(mem):
    return os.path.join(mem, "pendientes", RESUELTOS)


REABIERTOS_LOG = "reabiertos.log"


def anotar_reabierto(mem, pid, ev, que="la reapertura"):
    """Registra en `.journal/reabiertos.log` que ESE cierre concreto se revirtio.

    Va en `.journal/` y no como marca dentro de `_resueltos.md`/`_caducados.md` a proposito: esos
    dos ficheros tienen un invariante que su propia bateria defiende — tras un reopen el item vive
    en EXACTAMENTE UN sitio. Dejar ahi una entrada "reabierta" lo rompia (aparecia vivo en el
    indice y archivado a la vez). Esto es contabilidad del journal, no contenido de la memoria, y
    `.journal/` ya guarda otros registros de la misma clase (adds-descartados, notas-sin-columna).

    El segundo campo NO significa lo mismo para las dos clases de clave, y por eso se dice aqui:
    - `p-<10 hex>` (pendientes): el ts del evento de CIERRE que se revirtio. La reversa lo lee de
      la linea archivada, y `fue_revertido` compara por igualdad exacta.
    - `plan-<slug>` (planes, 2.37.0): el ts del propio evento `plan.reopen`. Un plan cerrado no
      guarda en ningun sitio el ts del evento que lo cerro (la fila del indice no lo lleva y los
      planes no se archivan), asi que no hay cierre concreto que anotar. `reaperturas_plan` + el
      guardian de `apply_plan_upsert` comparan por ORDEN: un cierre con ts anterior al reopen es previo a la decision de reabrir.
    - `research-<slug>` (research, 2.38.0): el ts del propio evento `research.rename`. No es una
      reversa sino una correccion, pero tiene el mismo problema de replay: el replay de un rename
      A->B despues de uno B->C devolveria la fila a B. `apply_research_rename` compara por ORDEN
      contra el mayor ts anotado. Mismo fichero porque es la misma contabilidad (id + ts de un
      evento que un replay no debe deshacer).
    - `session-fecha-<slug>` y `session-alias-<slug>` (sesiones, 2.40.0): el ts del propio evento
      `session.amend`, UNA clave por celda corregida, comparado por ORDEN igual que
      `research-<slug>`. Por celda y no por sesion: con una sola clave, un amend de la Fecha con ts
      anterior a un amend del alias ya aplicado se descartaba como replay sin serlo. Las clases de
      clave no pueden chocar entre si (prefijos distintos; `p-` exige 10 hex).
    - `reopen-p-<10 hex>` (pendientes, 2.60.1): el ts del propio evento `pendiente.reopen`.
      `apply_reopen` lo busca por pertenencia: el replay de ese reopen, despues de un cierre NUEVO
      del mismo pendiente, es noop (p-c577d64793). La clave `p-<id>` sigue guardando el ts del
      cierre revertido; son dos significados y por eso dos claves.
    - `promote-<slug>` (planes, `plan.upsert --promote`): el ts del evento que promovio la fila
      (inline) del plan. `promote_inline_row` lo busca por igualdad: el replay de esa promocion,
      cuando la fila ya no esta, sigue como upsert normal en vez de ir a cuarentena.
    - `poda-plan-<slug>` (planes, 2.62.2): el ts del evento cuya escritura podo la fila del plan
      (0 si no traia). Solo cuenta que exista: `apply_plan_upsert` frena un upsert no cerrado sin
      fila si el plan tiene este registro Y su frontmatter dice cerrado (p-fb70d4600d).

    Una linea `clave<TAB>-ts<TAB>fecha` ANULA una anotacion anterior de esa clave y ese ts (2.40.0,
    `desanotar`): se escribe cuando el indice no se pudo escribir despues de anotar. Un compactador
    anterior a 2.40.0 la ignora (su campo no es numerico) y veria la anotacion como viva; solo
    importa si se baja de version con una anulacion de `plan-`/`research-` en el registro.

    `que` solo cambia el motivo de la cuarentena, para que diga que evento no se aplico.
    """
    d = os.path.join(mem, ".journal")
    try:
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, REABIERTOS_LOG), "a",
                  encoding="utf-8", newline="\n") as fh:
            fh.write(f"{campo_log(pid)}\t{campo_log(str(ev))}\t{date.today().isoformat()}\n")
        if _ANOTADAS is not None:
            _ANOTADAS.append((pid, ev))
    except OSError as e:
        # Se CUARENTENA, no se avisa y se sigue. Una version anterior de esto restauraba la linea
        # igual y solo dejaba un WARN: el reopen quedaba hecho pero SIN proteccion, asi que un
        # replay del cierre original lo deshacia — exactamente el fallo que este registro existe
        # para cerrar, reaparecido por la puerta del manejo de errores. (Adversario externo, 2a
        # ronda.) Por eso tambien se llama ANTES de tocar nada: si no se puede proteger la reversa,
        # no se hace la reversa, y no queda a medias.
        #
        # En la practica esta rama casi no se alcanza: si `.journal/` no se puede escribir, el
        # compactador tampoco puede mover sus eventos a `applied/` y no llega hasta aqui.
        raise Quarantine(
            f"no-registro: no se pudo anotar {que} de {pid} en .journal/{REABIERTOS_LOG} "
            f"({e}). El evento NO se aplica: sin ese registro, un replay de un evento anterior "
            f"lo desharia en silencio.")


def desanotar(mem, entradas):
    """Anula en `.journal/reabiertos.log` cada (clave, ts) de `entradas` AGREGANDO una linea
    `clave<TAB>-ts<TAB>fecha`. Devuelve las que NO se pudieron anular ([] = todas anuladas).

    Deshace un `anotar_reabierto` cuya escritura del indice fallo despues. Sin esto, la correccion
    se perdia para siempre y quedaba contada como aplicada: el evento sigue en pending/, pero el
    siguiente compactador ve su propio ts ya anotado y lo archiva como noop (adversario de 2.40.0,
    `chmod 555` sobre memory/).

    Por append y nunca reescribiendo el fichero. Las versiones de 2.40.0 que lo reescribian (en
    sitio, y despues por temporal + rename) abrian fallos que el registro append-only no tenia: el
    truncado lo vaciaba si el proceso moria en medio, el rename le cambiaba los permisos, y un
    registro que admite append pero no rename (`chflags uappnd`) dejaba la anotacion viva.
    Anular usa la MISMA operacion que acaba de funcionar al anotar. `ts_registrados` resta cada
    anulacion de una ocurrencia de ese ts.
    """
    path = os.path.join(mem, ".journal", REABIERTOS_LOG)
    fallidas = []
    for clave, ts in entradas:
        try:
            with open(path, "a", encoding="utf-8", newline="\n") as fh:
                fh.write(f"{campo_log(clave)}\t-{campo_log(str(ts))}\t{date.today().isoformat()}\n")
        except OSError:
            fallidas.append((clave, ts))
            continue
        if _ANOTADAS is not None and (clave, ts) in _ANOTADAS:
            _ANOTADAS.remove((clave, ts))   # ya anulada aqui: deshacer_evento no la anula dos veces
    return fallidas


def deshacer_evento(mem):
    """Devuelve memory/ a como estaba antes del evento en curso: restaura los bytes de cada fichero
    que atomic_write toco (o lo borra si no existia), su entrada de _ESCRITO (el sellado de huellas
    no debe ver deriva), anula en reabiertos.log lo que el evento anoto y borra los directorios que
    el evento creo (crear_dirs), del mas hondo al mas alto, solo si quedaron vacios: os.rmdir, nunca
    un borrado recursivo. Devuelve la lista de lo que NO se pudo deshacer ([] = todo). Los registros de copia (adds-descartados, adopt-colapsados)
    no se tocan: guardan copias, y una de mas no cambia ningun indice."""
    fallos = []
    for ap, (antes, escrito) in (_DESHACER or {}).items():
        try:
            if antes is None:
                if os.path.exists(ap):
                    os.remove(ap)
            else:
                tmp = f"{ap}.{os.getpid()}.tmp"
                try:
                    with open(tmp, "wb") as fh:
                        fh.write(antes)
                    replace_with_retry(tmp, ap)
                except OSError:
                    try:
                        os.remove(tmp)   # una restauracion que falla tampoco deja su temporal
                    except OSError:
                        pass
                    raise
        except OSError as e:
            fallos.append(f"{os.path.relpath(ap, mem)} ({e})")
            continue
        if escrito is None:
            _ESCRITO.pop(ap, None)
        else:
            _ESCRITO[ap] = escrito
    for clave, ts in desanotar(mem, list(_ANOTADAS or [])):
        fallos.append(f".journal/{REABIERTOS_LOG} {clave} {ts}")
    for d in reversed(_DIRS_NUEVOS or []):
        try:
            os.rmdir(d)
        except FileNotFoundError:
            pass
        except OSError as e:
            fallos.append(f"{os.path.relpath(d, mem)}/ ({e})")
    return fallos


def escribir_anotado(mem, anotaciones, path, lines):
    """Anota cada (clave, ts, que) en reabiertos.log y DESPUES escribe el indice; si la escritura
    falla, anula las anotaciones (`desanotar`) y re-lanza: el evento sigue en pending/ y el
    reintento aplica. El orden anotar-antes-de-escribir se mantiene: sin registro no hay
    proteccion frente al replay.

    Si alguna anulacion falla, el evento va a cuarentena `no-registro` nombrando las lineas que
    quedaron vivas, en vez de quedarse en pending/ para archivarse despues como replay sin
    aplicarse (adversario externo de 2.40.0, ronda 2).
    """
    hechas = []
    try:
        for clave, ts, que in anotaciones:
            anotar_reabierto(mem, clave, ts, que=que)
            hechas.append((clave, ts))
        atomic_write(path, lines)
    except BaseException as e:
        vivas = desanotar(mem, hechas) if hechas else []
        if vivas:
            raise Quarantine(
                f"no-registro: fallo la anotacion o la escritura de {os.path.basename(path)} "
                f"({e}) y tampoco se pudo anular en .journal/{REABIERTOS_LOG} la anotacion de "
                f"{', '.join(f'{c} {t}' for c, t in vivas)}. El indice NO cambio. Agrega a ese "
                f"registro una linea '<clave><TAB>-<ts><TAB><fecha>' por cada una (o borra la "
                f"suya) y devuelve este evento a pending/: con la anotacion viva, se archivaria "
                f"como replay sin aplicarse.") from e
        raise


def fue_revertido(mem, pid, ev):
    """True si ESTE cierre concreto (mismo id, mismo ts de evento) ya se revirtio con un reopen.

    Sin esto, un replay del `pendiente.resolve` original volvia a cerrar un pendiente que alguien
    habia reabierto A PROPOSITO: el reopen devuelve la linea viva y el evento viejo la encuentra
    otra vez. Deshacer en silencio una decision deliberada del usuario es peor que cualquier cosa
    que esta version venga a arreglar. Lo encontro un adversario externo; el caso que yo llamaba
    "replay de resolve" solo reproducia el evento con el pendiente AUN cerrado, que es el facil.

    Se compara el ts del evento, no solo el id: un cierre NUEVO despues del reopen es legitimo y
    tiene otro ts, asi que pasa. Solo se frena la reaplicacion del cierre ya revertido.

    Un ts numerico se cuenta con `ts_registrados`, que descuenta las anulaciones (`-ts`): desde que
    apply_reopen escribe con `escribir_anotado`, una escritura fallida del indice anula la
    anotacion, y con `startswith` el cierre seguiria contado como revertido sin haberse reabierto.
    """
    if str(ev).isdigit():
        return int(ev) in ts_registrados(mem, pid)
    path = os.path.join(mem, ".journal", REABIERTOS_LOG)
    if not os.path.isfile(path):
        return False
    clave = f"{campo_log(pid)}\t{campo_log(str(ev))}\t"
    try:
        with open(path, encoding="utf-8") as fh:
            return any(l.startswith(clave) for l in fh)
    except OSError:
        return False


def reaperturas_plan(mem, slug):
    """Los ts de los `plan.reopen` ya aplicados a ese plan (clave `plan-<slug>` del registro)."""
    return ts_registrados(mem, "plan-" + slug)


def ts_registrados(mem, clave_id):
    """Los ts anotados en `.journal/reabiertos.log` para una clave (`plan-<slug>`,
    `research-<slug>`, `session-fecha-<slug>`, `session-alias-<slug>`), descontando las
    anulaciones (`-ts`, ver `desanotar`). Es un multiconjunto: anotar 100, anular -100 y volver a
    anotar 100 en el reintento deja 100 vivo — con una diferencia de conjuntos desapareceria y el
    replay de ese evento ya no seria noop. Solo cuentan los campos numericos. Tambien sirve para
    `p-<id>` (fue_revertido) y `reopen-p-<id>` (apply_reopen): la clave se compara entera hasta
    el tabulador, asi que `p-X` no casa con `reopen-p-X`."""
    path = os.path.join(mem, ".journal", REABIERTOS_LOG)
    if not os.path.isfile(path):
        return []
    clave = f"{campo_log(clave_id)}\t"
    cuenta = {}
    try:
        with open(path, encoding="utf-8") as fh:
            for l in fh:
                if l.startswith(clave):
                    campo = l[len(clave):].split("\t", 1)[0]
                    if campo.isdigit():
                        cuenta[int(campo)] = cuenta.get(int(campo), 0) + 1
                    elif campo[:1] == "-" and campo[1:].isdigit():
                        n = int(campo[1:])
                        cuenta[n] = max(0, cuenta.get(n, 0) - 1)
    except OSError:
        return []
    return [ts for ts, k in cuenta.items() for _ in range(k)]


def entradas_archivadas(path, pid):
    """(lines, [indices]) de las entradas de ese id en un archivo. ([], []) si no hay fichero."""
    if not os.path.isfile(path):
        return [], []
    alines = read_lines(path)
    return alines, [k for k, a in enumerate(alines)
                    if a.lstrip().startswith("- [ ]") and f"_id: {pid}_" in a]


def archivar_linea(path, head, verbatim, pid, marca, ev):
    """Anade `verbatim — marca` al archivo, creandolo si falta. Idempotente por id + evento.

    Mismo ORDEN que expire (primero el destino, despues el origen): un fallo entre las dos
    escrituras deja la linea en los dos sitios, que se ve y se repara, nunca en ninguno.

    La idempotencia se mide por id Y por `_ev:` (el ts del evento que cerro), no solo por id. Con
    id solo, un cierre NUEVO de un pendiente que se habia reabierto no se archivaba —ya habia una
    entrada suya, la vieja, marcada como reabierta— y ese segundo cierre se quedaba sin reversa.
    """
    alines, hits = entradas_archivadas(path, pid)
    if not alines:
        crear_dirs(os.path.dirname(path))
        alines = list(head)
    if any(f"_ev: {ev}_" in alines[k] for k in hits):
        return
    alines.append(f"{verbatim} — {marca} — _ev: {ev}_")
    atomic_write(path, alines)




def apply_expire_index(mem, p):
    """Archiva la linea VERBATIM en pendientes/_caducados.md y la saca de _pendientes.md.

    ORDEN DELIBERADO: primero el destino, despues el origen. Al reves — como estaba — un fallo
    entre las dos escrituras deja la linea en ningun sitio. Asi el peor caso es que quede en los
    dos, que se ve y se repara. (Hallazgo del adversario, 2026-09-11.)"""
    path = os.path.join(mem, "_pendientes.md")
    if not os.path.isfile(path):
        raise Quarantine("no-index: _pendientes.md no existe")
    lines = read_lines(path)
    i = find_id_line(lines, p["id"])
    if i is None:
        return False  # idempotente: ya caducada o cerrada a mano
    verbatim = lines[i].rstrip("\n")
    # El evento trae la linea que el emisor vio; si cambio desde entonces, gana el disco pero
    # se avisa: el texto del archivo es el que el usuario recuperara con reopen.
    if p.get("line") and normalize_text(p["line"]) != normalize_text(verbatim):
        log(f"WARN expire: la linea {p['id']} cambio desde la emision — se archiva la del disco")

    # La prioridad va en la marca: un item legacy no tiene fila mensual de donde deducirla, y sin
    # esto reopen lo devolvia a la seccion equivocada (visto en la primera corrida real).
    #
    # Pasa por `archivar_linea` (2.31.0) en vez de archivar aqui a mano. No es cosmetico: desde que
    # `reopen` MARCA la entrada como reabierta en vez de borrarla, una idempotencia medida solo por
    # id veria esa entrada vieja y se saltaria el archivado de una caducidad NUEVA — la linea se
    # borraria del indice sin quedar guardada en ningun sitio. La clave es id + ts del evento.
    archivar_linea(
        caducados_path(mem), CADUCADOS_HEAD, verbatim, p["id"],
        f"_caducado: {p.get('fecha') or date.today().isoformat()}_"
        f" — _dias: {p.get('dias', '?')}_ — _prio: {p.get('prioridad') or '?'}_",
        p.get("_ts", 0))

    del lines[i]
    # `len(lines) - 1` y no `len(lines)`: read_lines parte por "\n", asi que el ultimo elemento
    # es el centinela del salto final del archivo. Borrarlo deja el fichero sin newline final.
    if 0 < i < len(lines) - 1 and lines[i].strip() == "" and lines[i - 1].strip() == "":
        del lines[i]
    atomic_write(path, lines)
    return True


def apply_expire_monthly(mem, p):
    """Marca la fila mensual como expired. Misma columna que resolve: el ledger no se bifurca."""
    found = find_monthly_row(mem, p["id"])
    if not found:
        log(f"WARN monthly: sin fila con id {p['id']} — caducado sin fila de Tier 3")
        return False
    path, lines, i, cells, cmap = found
    if cells[COL_RESUELTO]:
        return False  # ya cerrado (idempotente)
    cells[COL_RESUELTO] = p.get("fecha") or date.today().isoformat()
    nota = f"expired — sin actividad en {p.get('dias', '?')} dias"
    if COL_SESION in cmap:
        cells[COL_SESION] = nota
    else:
        guardada = anotar_nota_perdida(mem, path, p["id"], nota)
        destino = (".journal/notas-sin-columna.log" if guardada
                   else "NINGUN SITIO (no se pudo escribir el log)")
        log(f"WARN monthly: {os.path.basename(path)} no tiene columna `Sesion resolucion`; "
            f"{p['id']} queda con la fecha y la nota en {destino}: {nota}")
    lines[i] = render_row(cells, cmap)
    atomic_write(path, lines)
    return True


def apply_window(mem, p):
    """Pone o actualiza `_revisar: FECHA_` en la linea de Tier 2, sin tocar el resto.

    Existe para que /triage-3t no tenga que editar `_pendientes.md` a mano: con
    `journal_strict=1` esa edicion la deniega journal-guard.sh, asi que la instruccion manual
    era inaplicable en la configuracion que el propio plugin recomienda. (Adversario 2026-09-11.)"""
    path = os.path.join(mem, "_pendientes.md")
    if not os.path.isfile(path):
        raise Quarantine("no-index: _pendientes.md no existe")
    lines = read_lines(path)
    i = find_id_line(lines, p["id"])
    if i is None:
        log(f"WARN window: no hay linea abierta con id {p['id']}")
        return False
    nueva = REVISAR_CAMPO_RE.sub("", lines[i].rstrip("\n"))
    nueva = f"{nueva} — _revisar: {p['revisar']}_"
    if p.get("quita_retomar") and str(p["revisar"]) > str(p.get("fecha") or "9999-12-31"):
        nueva = RETOMAR_RE.sub("", nueva)   # aparcado: ver apply_block
    if nueva == lines[i]:
        return False                      # idempotente: ya tiene esa ventana
    lines[i] = nueva
    atomic_write(path, lines)
    return True


BLOQUEADO_RE = re.compile(r"\s*—\s*_bloqueado:[^—]*?(?=\s*—|$)")
# Se para antes del espacio de la raya siguiente, como BLOQUEADO_RE: con `[^—]*` se comia ese
# espacio y dejaba `_id: p-X_— _actualizado` (p-2c810e5d71).
RETOMAR_RE = re.compile(r"\s*—\s*_retomar:[^—]*?(?=\s*—|$)")
# Hora opcional (2.123.0). Se captura con la fecha: como texto, "2026-12-18 10:30" > "2026-12-18".
REVISAR_LINEA_RE = re.compile(r"_revisar: (\d{4}-\d{2}-\d{2}(?: \d{2}:\d{2})?)_")
REVISAR_CAMPO_RE = re.compile(r"\s*—\s*_revisar: \d{4}-\d{2}-\d{2}(?: \d{2}:\d{2})?_")
# La misma expresion que journal-emit.py: sessions/<slug> sin espacios, `—` ni `_` final.
FICHA_RETOMAR_RE = re.compile(r"^sessions/[A-Za-z0-9][A-Za-z0-9._-]*(?<!_)$")


def apply_retomar(mem, p):
    """Pone o cambia `_retomar: FECHA sessions/<slug>_` en la linea de Tier 2, sin tocar el resto
    (2.62.8). Lo escribe Step 8 de /checkpoint-3t (marcar-retomar.py) en el pendiente que cita el
    `Proximo paso`, y solo lo lee el mod pendientes. Es un campo aparte de `_revisar` a proposito:
    con `_revisar` = hoy, el 🔔 de 8e de cada cierre del dia sacaba el paso de otra sesion y el hilo
    dejaba de proponerlo (hacible)."""
    path = os.path.join(mem, "_pendientes.md")
    if not os.path.isfile(path):
        raise Quarantine("no-index: _pendientes.md no existe")
    lines = read_lines(path)
    i = find_id_line(lines, p["id"])
    if i is None:
        log(f"WARN retomar: no hay linea abierta con id {p['id']}")
        return False
    if p.get("quitar"):
        # 2.63.42: solo si la marca todavia apunta a esa ficha; si otra sesion ya la movio, se queda.
        m = re.search(r"_retomar:\s*\S+\s+(\S+?)_\s*(?=—|$)", lines[i])
        if not m or m.group(1) != p["ficha"]:
            return False
        lines[i] = RETOMAR_RE.sub("", lines[i].rstrip("\n"))
        atomic_write(path, lines)
        return True
    nueva = RETOMAR_RE.sub("", lines[i].rstrip("\n"))
    nueva = f"{nueva} — _retomar: {p['retomar']} {p['ficha']}_"
    if nueva == lines[i]:
        return False                      # idempotente
    lines[i] = nueva
    atomic_write(path, lines)
    return True


def apply_block(mem, p):
    """Pone, cambia o quita `_bloqueado: QUE_` en la linea de Tier 2 (Step 3a), sin tocar el
    resto. Mismo patron que `apply_window`: sin esto, marcar un pendiente viejo exigia editar
    `_pendientes.md` a mano, cosa que `journal_strict=1` deniega. `bloqueado` vacio = quitarlo."""
    path = os.path.join(mem, "_pendientes.md")
    if not os.path.isfile(path):
        raise Quarantine("no-index: _pendientes.md no existe")
    lines = read_lines(path)
    i = find_id_line(lines, p["id"])
    if i is None:
        log(f"WARN block: no hay linea abierta con id {p['id']}")
        return False
    nueva = BLOQUEADO_RE.sub("", lines[i].rstrip("\n"))
    if not p.get("bloqueado") and p.get("quita_revisar"):
        # 2.63.32: desbloquear quita la fecha de mirar si llego la espera; un `revisar` dado queda
        # como la ventana nueva. Un desbloqueo anterior (sin `quita_revisar`) no toca la ventana.
        nueva = REVISAR_CAMPO_RE.sub("", nueva)
        if p.get("revisar"):
            nueva = f"{nueva} — _revisar: {p['revisar']}_"
    if p.get("bloqueado"):
        nueva = f"{nueva} — _bloqueado: {p['bloqueado']}_"
        # 2.63.32: el bloqueo trae su ventana (`revisar`). Un evento anterior no la trae y se
        # aplica como antes. La ventana por defecto (`revisar_defecto`) no pisa un `_revisar` que
        # la linea ya tenga y no haya vencido el dia del evento; una fecha dada si lo reemplaza.
        rev = p.get("revisar")
        if rev:
            m = REVISAR_LINEA_RE.search(nueva)
            vigente = m and m.group(1) > str(p.get("fecha") or "")
            if not (p.get("revisar_defecto") and vigente):
                nueva = REVISAR_CAMPO_RE.sub("", nueva)
                nueva = f"{nueva} — _revisar: {rev}_"
        # Aparcado: la marca `_retomar` de antes ya no dice la verdad (p-b6bde73d40 y p-54f8fec0dc de
        # otro proyecto: marcados en un cierre y bloqueados despues, quedaron como «toca hoy» sin nada
        # que hacer). `futuro` se mide contra la fecha del evento, no la de hoy, para que un replay de
        # otro dia de la misma linea. Un evento anterior, sin `quita_retomar`, no la toca.
        m = REVISAR_LINEA_RE.search(nueva)
        if p.get("quita_retomar") and m and m.group(1) > str(p.get("fecha") or "9999-12-31"):
            nueva = RETOMAR_RE.sub("", nueva)
    if nueva == lines[i]:
        return False                      # idempotente
    lines[i] = nueva
    atomic_write(path, lines)
    return True


RELACIONADO_RE = re.compile(r"\s*—\s*_relacionado:[^—]*")
# Misma forma que `journal-emit.RELACIONADO_RE`: el compactador es su propia frontera de confianza.
RELACIONADO_VALOR_RE = re.compile(r"^(?:p-[0-9a-f]{10}|plan-[A-Za-z0-9][A-Za-z0-9._-]{0,120})$")


def relacionado_malformado(v):
    """Motivo de cuarentena de un `relacionado` de payload, o None si es una lista valida."""
    if not isinstance(v, list):
        return "'relacionado' no es una lista"
    for x in v:
        if not isinstance(x, str) or not RELACIONADO_VALOR_RE.fullmatch(x):
            return f"'relacionado' con un valor que no es p-<10 hex> ni plan-<slug>: {x!r}"
    return None


def apply_relate(mem, p):
    """Pone (reemplaza) o quita `_relacionado: X, Y_` en la linea de Tier 2 (2.55.0). Mismo patron
    que `apply_block`: ligar un pendiente viejo no obliga a editar `_pendientes.md` a mano.
    `relacionado` vacio = quitarlo."""
    path = os.path.join(mem, "_pendientes.md")
    if not os.path.isfile(path):
        raise Quarantine("no-index: _pendientes.md no existe")
    lines = read_lines(path)
    i = find_id_line(lines, p["id"])
    if i is None:
        log(f"WARN relate: no hay linea abierta con id {p['id']}")
        return False
    nueva = RELACIONADO_RE.sub("", lines[i].rstrip("\n"))
    if p.get("relacionado"):
        nueva = f"{nueva} — _relacionado: {', '.join(p['relacionado'])}_"
    if nueva == lines[i]:
        return False                      # idempotente
    lines[i] = nueva
    atomic_write(path, lines)
    return True



def _emisor():
    """journal-emit.py vecino: `datos_linea`, `linea_adoptada` y `pendiente_id` salen de ALLI.
    Releerlos aqui seria una segunda copia de como se lee una linea y como se hashea, y dos copias
    de una regla se desincronizan en silencio (learning 150). Sin el emisor no se adopta nada."""
    import importlib.util
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "journal-emit.py")
    if not os.path.isfile(path):
        raise Quarantine("no-emitter: falta journal-emit.py junto al compactador; sin el no se "
                         "puede comprobar el id de una adopcion")
    spec = importlib.util.spec_from_file_location("je_adopt", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def anotar_colapsado(mem, pid, linea):
    """Guarda entera una copia que `pendiente.adopt --colapsar` quita. Ruta relativa o None."""
    try:
        d = os.path.join(mem, ".journal")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "adopt-colapsados.log"), "a",
                  encoding="utf-8", newline="\n") as fh:
            fh.write("\t".join(campo_log(c) for c in
                               (date.today().isoformat(), pid, linea)) + "\n")
        return ".journal/adopt-colapsados.log"
    except Exception:
        return None


def apply_adopt(mem, p):
    """Le pone su `_id:` a lineas de Tier 2 que no lo tienen (2.58.0), y su fila de Tier 3.

    Sin id, ningun evento encuentra la linea (find_id_line busca `_id: p-…_`), asi que un
    pendiente escrito a mano o anterior al journal no se podia corregir ni cerrar sin editar
    `_pendientes.md` a mano. Despues de esto, update/resolve/expire/block/relate funcionan.

    Cada linea del evento se casa por su texto VERBATIM, nunca por posicion: es el guardian
    contra la actualizacion perdida. Si la linea ya no esta asi (otra sesion la cambio o la
    cerro), se salta con aviso y no se escribe nada de ella: no hay dato que perder, y un
    `--todas` de mil lineas no se cae entero por una. Lo que si va a cuarentena es un payload
    incoherente: un id que no es el hash canonico de la linea que acompana.
    """
    je = _emisor()
    path = os.path.join(mem, "_pendientes.md")
    if not os.path.isfile(path):
        raise Quarantine("no-index: _pendientes.md no existe")
    lines = read_lines(path)
    colapsar = bool(p.get("colapsar"))
    cambio = False
    para_tier3 = []
    for item in p["lineas"]:
        verb, pid, nuevo = item["line"], item["id"], item.get("creado_nuevo") or ""
        text, creado, origen = je.datos_linea(verb)
        if creado and nuevo:
            raise Quarantine(f"malformed: adopt de {pid} trae creado_nuevo y la linea ya tiene "
                             "_creado")
        r = je.reespaciar_id(verb)
        if r is None and je.id_de_adopcion(verb, nuevo) != pid:
            raise Quarantine(f"malformed: adopt {pid} no es el id canonico de su linea")
        if r is not None and r[1] != pid:
            raise Quarantine(f"malformed: adopt {pid} no es el id que la linea ya lleva ({r[1]})")
        # El texto de la fila es el de la linea YA adoptada: es el que el id hashea (ver
        # journal-emit.id_de_adopcion) y el que la linea mostrara.
        text = je.datos_linea(je.linea_adoptada(verb, pid, nuevo))[0] if r is None else text
        dato = {"id": pid, "text": text, "creado": creado or nuevo, "origen": origen or "—"}
        # Igualdad EXACTA, salvo el `\r` final de un fichero CRLF (read_lines parte por `\n` y
        # el emisor lee en modo texto): un cambio de un espacio tambien es un cambio, y no se
        # adopta lo que el emisor no vio.
        casan = [k for k, ln in enumerate(lines)
                 if je.abierta_sin_id(ln) and ln.rstrip("\r") == verb.rstrip("\r")]
        ya = find_id_line(lines, pid)
        if not casan:
            if ya is None:
                log(f"WARN adopt: la linea de {pid} ya no esta tal cual en _pendientes.md (otra "
                    f"sesion la cambio o la cerro); no se adopta: {verb.strip()[:80]}")
            else:
                para_tier3.append((dato, seccion_de(lines, ya)))   # replay: ya adoptada
            continue
        if ya is not None or len(casan) > 1:
            if not colapsar:
                log(f"WARN adopt: {pid} esta duplicado en _pendientes.md; no se adopta sin "
                    f"--colapsar: {verb.strip()[:80]}")
                continue
            quitar = casan if ya is not None else casan[1:]
            for k in quitar:
                destino = anotar_colapsado(mem, pid, lines[k])
                if destino is None:
                    raise Quarantine(f"no-log: no se pudo guardar la copia de {pid} antes de "
                                     "quitarla; no se quita nada")
            for k in sorted(quitar, reverse=True):
                del lines[k]
                if 0 < k < len(lines) - 1 and lines[k].strip() == "" and lines[k - 1].strip() == "":
                    del lines[k]
            log(f"adopt: {pid} — {len(quitar)} copia(s) quitada(s), guardadas en "
                f".journal/adopt-colapsados.log")
            cambio = True
            if ya is not None:
                para_tier3.append((dato, seccion_de(lines, find_id_line(lines, pid))))
                continue
        k = casan[0]
        r = je.reespaciar_id(lines[k])
        if r:      # `_id:p-…_` mal espaciado: el id se conserva (puede estar citado)
            if r[1] != pid or nuevo:
                raise Quarantine(f"malformed: adopt de una linea con id mal espaciado "
                                 f"{r[1]} trae otro id ({pid}) o un creado nuevo")
            lines[k] = r[0]
        else:
            lines[k] = je.linea_adoptada(lines[k], pid, nuevo)
        if f"_id: {pid}_" not in lines[k] or find_id_line(lines, pid) != k:
            raise Quarantine(f"rebuild-lost-id: la linea adoptada de {pid} no se encuentra por id")
        para_tier3.append((dato, seccion_de(lines, k)))
        cambio = True
    if cambio:
        atomic_write(path, lines)
    # Tier 3 despues de Tier 2, y tambien en el replay: si la pasada murio entre los dos
    # escritos, el replay encuentra la linea ya adoptada y aun asi crea la fila que faltaba.
    for dato, prio in para_tier3:
        if find_monthly_row(mem, dato["id"]):
            continue
        cita = fila_mensual_que_cita(mem, dato["id"])
        if cita:
            # Una fila escrita a mano con este id y DESPUES la cita de otro: find_monthly_row (que
            # toma el ultimo id de la celda, la forma que escriben add y adopt) no la reconoce.
            # Anadir otra daria dos filas del mismo pendiente; no se anade, se avisa.
            log(f"WARN adopt: {dato['id']} ya sale en una fila de {cita} que no termina en su "
                f"id; no se anade otra (revisala a mano: resolve no la encontrara)")
            continue
        if not dato["creado"]:
            log(f"WARN adopt: {dato['id']} no tiene _creado; sin fila de Tier 3 (enrich-memory "
                f"--only creado y luego repair-dualwrite.py la crean)")
            continue
        if prio is None:
            log(f"WARN adopt: {dato['id']} vive fuera de los headers de prioridad; sin fila de "
                f"Tier 3 (repair-dualwrite.py la adopta y la crea)")
            continue
        apply_add_monthly(mem, dict(dato, prioridad=prio.capitalize()))
        cambio = True
    return cambio

def seccion_de(lines, i):
    """Clave de prioridad ('alta'|'media'|'baja') de la seccion donde vive la linea i, o None."""
    for k in range(i, -1, -1):
        s = lines[k].strip().lower()
        if s.startswith("## "):
            return next((key for key in HEADERS if s.startswith(f"## {key}")), None)
    return None


def pendiente_cerrado(mem, pid):
    """'caducado' | 'resuelto' | None, para un id que ya no vive en _pendientes.md.

    `find_id_line` devuelve None por dos razones muy distintas —el pendiente se cerro, o el id
    no existio nunca— y tratarlas igual es lo que convierte un id mal tecleado en un silencio.
    """
    cpath = caducados_path(mem)
    if os.path.isfile(cpath):
        if any(f"_id: {pid}_" in line for line in read_lines(cpath)):
            return "caducado"
    found = find_monthly_row(mem, pid)
    if found and found[3][COL_RESUELTO]:
        return "resuelto"
    return None


def apply_update_index(mem, p):
    """Corrige texto y/o prioridad de la linea VIVA, CONSERVANDO su `_id:`.

    El id de upstream es `sha1(texto+creado+origen)[:10]`, asi que el texto nuevo tiene otro
    hash. Se conserva el viejo a proposito: el id ya esta citado en fichas, en recordatorios y
    en research, y renombrarlo deja esas citas apuntando a nada — el mismo dano que producia el
    unico camino que habia antes (`resolve --superseded` + `add`, que ademas parte la fila
    mensual en dos trabajos donde solo hay uno). La marca `_actualizado:` es lo que le dice a
    `repair-dualwrite` que esa discrepancia id/texto es deliberada.

    La cola de metadatos se conserva VERBATIM: `_origen:`/`_creado:`/`_id:`/`_revisar:` los
    posee el compactador, no el evento. Reconstruirlos desde el payload perderia cualquier clave
    que este fichero todavia no conozca.
    """
    path = os.path.join(mem, "_pendientes.md")
    if not os.path.isfile(path):
        raise Quarantine("no-index: _pendientes.md no existe")
    lines = read_lines(path)
    i = find_id_line(lines, p["id"])
    if i is None:
        donde = pendiente_cerrado(mem, p["id"])
        if donde:
            log(f"WARN update: {p['id']} ya esta {donde} — un update no toca un pendiente "
                f"cerrado. Si hay que reabrirlo es pendiente.reopen, no esto.")
            return False
        raise Quarantine(f"unknown-id: {p['id']} no esta abierto en _pendientes.md ni aparece "
                         "cerrado en el historial (si la linea no lleva `_id:`, adoptala antes: "
                         "journal-emit.py --type pendiente.adopt)")
    linea = lines[i].rstrip("\n")
    nuevo = normalize_text(p.get("text") or "")
    if nuevo:
        # ARREGLO LATERAL DECLARADO (2.31.0). El guardian de prefijo corria ANTES de mirar si la
        # linea ya estaba corregida, y el prefijo se captura en la EMISION (texto viejo). En un
        # replay del mismo evento la linea ya tiene el texto nuevo, asi que el prefijo no casa POR
        # CONSTRUCCION y el replay acababa en cuarentena con un motivo ademas falso ("otra sesion
        # la cambio" — no hubo otra sesion). Medido 2026-09-19: fixture -> update -> compactar ->
        # devolver el evento de applied/ a pending/ -> compactar da `quarantined=1 prefix-mismatch`,
        # contra lo que declara la cabecera de este fichero ("un replay de evento ya aplicado se
        # archiva"). Se mira primero el estado final; el guardian sigue corriendo en todo caso en
        # que la linea NO sea ya el texto nuevo, que es cuando hay algo que guardar.
        ya_corregida = normalize_text(line_text(linea)) == nuevo
        prefix = normalize_text(p.get("text_prefix") or "")
        if not ya_corregida and prefix and not line_text(linea).startswith(prefix):
            raise Quarantine(
                f"prefix-mismatch: la linea {p['id']} ya no empieza por '{prefix[:40]}' — "
                "otra sesion la cambio entre la emision y el compactado")
        m = META_START_RE.search(linea)
        if m is None:
            raise Quarantine(f"no-anchor: la linea {p['id']} no tiene cola de metadatos "
                             "reconocible; no se reescribe a ciegas")
        cola = ACTUALIZADO_RE.sub("", linea[m.start():])
        # La fecha viene del EVENTO, no de hoy: si no, cada replay reescribe la linea y el
        # detector de deriva ve una escritura nueva cada dia.
        cola = f"{cola} — _actualizado: {p['fecha']}_"
        linea = f"- [ ] {nuevo}{cola}"
        # Invariante barata que ataja cualquier fallo de reconstruccion antes de escribirlo:
        # una linea sin su id no la vuelve a encontrar nadie.
        if f"_id: {p['id']}_" not in linea:
            raise Quarantine(f"rebuild-lost-id: la linea reconstruida de {p['id']} perdio su id")

    prio = (p.get("prioridad") or "").strip().capitalize()
    mover = bool(prio) and seccion_de(lines, i) != prio.lower()
    if not mover:
        if linea == lines[i].rstrip("\n"):
            return False                       # idempotente: replay del estado final
        lines[i] = linea
        atomic_write(path, lines)
        return True

    del lines[i]
    # No dejar dos lineas en blanco seguidas donde estaba la que se movio (igual que resolve).
    if 0 < i < len(lines) - 1 and lines[i].strip() == "" and lines[i - 1].strip() == "":
        del lines[i]
    lines, h, _creado = ensure_header(lines, prio)
    if h is None:
        raise Quarantine(f"no-anchor: prioridad '{prio}' no es Alta, Media ni Baja")
    at = h + 1
    if at < len(lines) and lines[at].strip() == "":
        at += 1
    lines.insert(at, linea)
    if at + 1 < len(lines) and lines[at + 1].startswith("## "):
        lines.insert(at + 1, "")
    atomic_write(path, lines)
    return True


def apply_update_monthly(mem, p):
    """Texto y/o prioridad de la fila mensual del MISMO id. No reabre una fila ya resuelta."""
    found = find_monthly_row(mem, p["id"])
    if not found:
        log(f"WARN monthly: sin fila con id {p['id']} — Tier 2 queda corregido y Tier 3 no")
        return False
    path, lines, i, cells, cmap = found
    if cells[COL_RESUELTO]:
        return False                            # cerrada: un update no toca historial cerrado
    nuevas = list(cells)
    if p.get("text"):
        # Misma forma exacta que apply_add_monthly: el `_id:` va AL FINAL de la celda de texto,
        # que es donde find_monthly_row lo busca (toma el ULTIMO `_id:` de la celda).
        # El detalle de un pendiente con titulo (2.63.47) sobrevive a un update de su texto: el
        # update corrige el titulo de Tier 2, no borra lo que solo existe en Tier 3.
        nuevas[COL_TEXT] = (f"{celda_texto(p['text'], detalle_de_celda(cells[COL_TEXT]))} "
                            f"_id: {p['id']}_")
    if p.get("prioridad"):
        nuevas[COL_PRIO] = p["prioridad"]
    if nuevas == cells:
        return False
    lines[i] = render_row(nuevas, cmap)
    atomic_write(path, lines)
    return True


MARCA_CADUCADO_RE = re.compile(
    r"\s+—\s+_caducado: \d{4}-\d{2}-\d{2}_ — _dias: [^_]*_(?: — _prio: [^_]*_)?\s*$")
MARCA_RESUELTO_RE = re.compile(
    r"\s+—\s+_resuelto: \d{4}-\d{2}-\d{2}_ — _estado: [^_]*_(?: — _prio: [^_]*_)?\s*$")


def buscar_archivado(mem, pid):
    """(path, lines, idx, verbatim, prio, origen) del id en CUALQUIERA de los dos archivos.

    Dos archivos porque son dos cosas distintas: `_caducados.md` es "dejo de ser un compromiso"
    (por edad) y `_resueltos.md` es "se cerro". `reopen` revierte los dos, pero la marca que hay
    que quitar y la celda mensual que hay que limpiar no son iguales, asi que el origen viaja con
    el hallazgo en vez de deducirse despues.
    """
    for path, marca_re, origen in ((caducados_path(mem), MARCA_CADUCADO_RE, "caducado"),
                                   (resueltos_path(mem), MARCA_RESUELTO_RE, "resuelto")):
        if not os.path.isfile(path):
            continue
        alines = read_lines(path)
        for k, line in enumerate(alines):
            if not (line.lstrip().startswith("- [ ]") and f"_id: {pid}_" in line):
                continue
            # `_ev:` es contabilidad del journal (la clave de idempotencia del archivado), no parte
            # de la linea del usuario: se quita antes de devolverla, o el reopen la restauraria con
            # un sufijo que nunca tuvo y "byte a byte" dejaria de ser cierto.
            mev = re.search(r"_ev: ([^_]*)_\s*$", line)
            sin_ev = re.sub(r"\s+—\s+_ev: [^_]*_\s*$", "", line)
            mprio = re.search(r"_prio: ([^_]*)_\s*$", sin_ev)
            return (path, alines, k, marca_re.sub("", sin_ev),
                    (mprio.group(1).strip() if mprio else ""), origen,
                    (mev.group(1).strip() if mev else "0"))
    return None


def apply_reopen(mem, p):
    """Reversa de expire Y de resolve: devuelve la linea VERBATIM y limpia la fila mensual."""
    ts = p["_ts"]   # validate garantiza > 0
    # ESTE mismo reopen ya consta con su ts (clave `reopen-<id>`): o es su replay, o una pasada
    # anterior murio a medias. Se decide abajo, con el indice a la vista.
    ya_anotado = ts in ts_registrados(mem, "reopen-" + p["id"])
    hallado = buscar_archivado(mem, p["id"])
    if hallado is None:
        # Hasta 2.31.0 `resolve` no archivaba nada, asi que un pendiente cerrado ANTES de esta
        # version no tiene linea que devolver. Antes esto era un `return False` mudo, que es
        # indistinguible de "ya estaba reabierto": la persona no sabia si habia funcionado ni por
        # que no. Se separan los dos silencios (pendiente p-d949b88e8a).
        donde = pendiente_cerrado(mem, p["id"])
        if donde and find_id_line(read_lines(os.path.join(mem, "_pendientes.md")), p["id"]) \
                is not None:
            # Vive en el indice y no en el archivo, pero la fila mensual sigue cerrada: una pasada
            # anterior murio entre sacar la linea del archivo y limpiar la mensual. El motivo de
            # abajo ("cerrado antes de 2.31.0, usa pendiente.add") seria falso aqui y su consejo
            # duplicaria una linea viva (adversario de 2.60.1, ronda 3).
            # Si ESTE reopen ya consta (`ya_anotado`), esa pasada fue la suya: la clave la escribio
            # la propia operacion, no se deduce del estado. Lo unico que le faltaba es la fila
            # mensual, y se termina aqui (p-c103c7df05). Sin la clave (un compactador anterior a
            # 2.60.1) nada escrito por la operacion dice que la fila cerrada sea suya: cuarentena.
            if ya_anotado:
                limpiar_mensual_reabierto(mem, p["id"], donde)
                return True
            raise Quarantine(
                f"mensual-cerrada: {p['id']} ya vive en _pendientes.md, pero su fila mensual sigue "
                f"{donde}. Una pasada anterior murio antes de limpiarla: vacia a mano las celdas "
                f"Resuelto y Sesion resolucion de esa fila. NO emitas pendiente.add: duplicaria "
                f"la linea viva.")
        if donde:
            raise Quarantine(
                f"no-archivado: {p['id']} figura {donde} pero no hay linea suya en "
                f"pendientes/{RESUELTOS} ni en pendientes/{CADUCADOS}. Se cerro antes de 2.31.0, "
                f"cuando resolve borraba sin archivar: no hay texto verbatim que devolver. "
                f"Reabrelo con un pendiente.add y su --creado original para reproducir el id.")
        return False  # idempotente: ya reabierto, o un id que nunca existio
    cpath, clines, idx, verbatim, prio_archivada, origen, ev_archivado = hallado
    path = os.path.join(mem, "_pendientes.md")
    lines = read_lines(path)
    viva = find_id_line(lines, p["id"]) is not None
    # `reanuda`: este reopen ya anoto como revertido EL MISMO cierre que sigue archivado, o sea una
    # pasada anterior murio entre anotar y escribir el indice (kill, corte, OOM: escribir_anotado
    # solo anula ante una excepcion). Hay que terminarla, no archivarla como replay: eso perdia el
    # reopen dado por aplicado (adversario de 2.60.1, ronda 2; 2.58.0 si lo reabria).
    reanuda = ya_anotado and fue_revertido(mem, p["id"], ev_archivado)
    if ya_anotado and not viva and not reanuda:
        # Replay de este reopen despues de un cierre NUEVO del mismo pendiente: la linea archivada
        # es la de ese cierre, que este reopen no revirtio. Sin esto se reabria en silencio
        # (p-c577d64793). Mismo guardia que apply_plan_reopen.
        return False
    # Comparar por ORDEN con el cierre archivado (su ts va en `_ev:`): un cierre POSTERIOR a este
    # reopen es una decision mas nueva que la de reabrir, y el reopen no la deshace. Cubre tambien
    # el reopen que aplico un compactador anterior a este arreglo (sin clave `reopen-<id>`) y
    # vuelve a entrar despues. `_ev: 0` (o ausente) es un cierre sin ts: no se sabe el orden y
    # el reopen sigue, como antes.
    if ev_archivado.isdigit() and int(ev_archivado) > ts:
        log(f"WARN pendiente.reopen: {p['id']} se cerro DESPUES de este reopen (cierre "
            f"{ev_archivado} > reopen {ts}); no se reabre. Si hay que reabrirlo, emite otro "
            f"pendiente.reopen.")
        return False
    # PRIMERO el registro de la reversa, ANTES de tocar nada. Si no se puede escribir, esto
    # cuarentena y el reopen no ocurre: una reapertura sin registro queda sin proteccion frente al
    # replay del cierre original, o sea deshecha mas tarde y en silencio. Mejor no reabrir que
    # reabrir a medias. (Adversario externo, 2a ronda.) Dos anotaciones: el cierre revertido
    # (`<id>`, lo lee fue_revertido) y el propio reopen (`reopen-<id>`, frena su replay).
    # `escribir_anotado` las anula si la escritura del indice falla, para que el reintento aplique
    # en vez de archivarse como replay.
    anotaciones = [(p["id"], ev_archivado, "la reapertura"),
                   ("reopen-" + p["id"], ts, "la reapertura")]
    # ORDEN, igual que expire pero al reves: primero devolver la linea viva y solo despues
    # quitarla del archivo. El peor caso vuelve a ser "esta en los dos", nunca "en ninguno".
    if viva:
        # Ya vive en el indice: una pasada anterior murio despues de escribirlo y antes de sacar
        # la linea del archivo. No hay escritura que proteger: se completa la limpieza de abajo
        # sin reescribir `_pendientes.md` (su mtime lo lee derivar_creado). Si este reopen ya
        # consta (`ya_anotado`), sus anotaciones las hizo esa pasada y no se repiten; si no, se
        # anotan aqui. (Adversario de 2.60.1: con el noop por `reopen-<id>` antes de mirar el
        # indice, esa pasada muerta nunca se terminaba.)
        if not ya_anotado:
            for clave, ets, que in anotaciones:
                anotar_reabierto(mem, clave, ets, que=que)
    else:
        prio = p.get("prioridad") or prio_archivada
        if prio in ("", "?"):
            prio = ""
        if not prio:
            found = find_monthly_row(mem, p["id"])
            prio = found[3][COL_PRIO] if found else ""
        # Igual que en apply_add_index: si el header no esta, se crea. Sin prioridad conocida
        # (ni en el evento, ni en la linea archivada, ni en la fila mensual) el destino es Media.
        prio_key = prio.lower() if prio and prio.lower() in HEADERS else "media"
        lines, h, _creado = ensure_header(lines, prio_key)
        if h is None:
            raise Quarantine("no-anchor: _pendientes.md sin header de prioridad donde reinsertar")
        at = h + 1
        if at < len(lines) and lines[at].strip() == "":
            at += 1
        lines.insert(at, verbatim)
        if at + 1 < len(lines) and lines[at + 1].startswith("## "):
            lines.insert(at + 1, "")
        # Al reanudar, las anotaciones ya estan vivas: no se repiten (y si la escritura vuelve a
        # fallar no se anulan, porque no son de esta pasada).
        if reanuda:
            atomic_write(path, lines)
        else:
            escribir_anotado(mem, anotaciones, path, lines)

    # Releer antes de borrar: entre medias pudo escribir otro. La entrada SALE del archivo —el
    # invariante que la bateria de expire/reopen defiende es que tras un reopen el item vive en
    # exactamente un sitio—, y el hecho de que este cierre se revirtio queda anotado en
    # `.journal/reabiertos.log`, que es donde va la contabilidad del journal. Eso es lo que impide
    # que un replay del cierre original deshaga el reopen.
    clines = read_lines(cpath)
    for k, line in enumerate(clines):
        if line.lstrip().startswith("- [ ]") and f"_id: {p['id']}_" in line:
            del clines[k]
            atomic_write(cpath, clines)
            break

    limpiar_mensual_reabierto(mem, p["id"], origen)
    return True


def limpiar_mensual_reabierto(mem, pid, origen):
    """Vacia las celdas Resuelto y Sesion resolucion de la fila mensual de un pendiente reabierto.
    Devuelve True si la fila cambio."""
    found = find_monthly_row(mem, pid)
    if not found:
        return False
    mpath, mlines, i, cells, cmap = found
    # Una fila sin columna `Sesion resolucion` no pudo guardar el "expired —...", asi que la
    # marca de caducado es la FECHA: se limpia igual, y no se exige la nota para reabrir.
    # `origen == "resuelto"`: la celda Sesion lleva la nota de cierre (sesion — estado —
    # nota), no "expired", asi que la condicion de expire no la cubria. Ningun evento
    # deshacia estas dos celdas — es literalmente el paso que hubo que hacer a mano el
    # 2026-09-19 al reabrir p-532174ff63 (pendiente p-d949b88e8a).
    if origen == "resuelto" or cells[COL_SESION].startswith("expired") or \
            (COL_SESION not in cmap and cells[COL_RESUELTO]):
        cells[COL_RESUELTO] = ""
        cells[COL_SESION] = ""
        mlines[i] = render_row(cells, cmap)
        atomic_write(mpath, mlines)
        return True
    return False


def find_monthly_row(mem, pid):
    """Busca la fila de ese id en cualquier mensual. (path, lines, idx, cells7, colmap) o None.

    El id se busca en la CELDA DE TEXTO y se toma el ULTIMO `_id:` de esa celda, que es el
    propio: el texto de un pendiente puede citar el id de otro, y buscar `_id: X_` en la linea
    entera devolvia la fila del que lo cita. Antes no se notaba porque la mitad de las filas era
    invisible; al verlas todas, ese falso positivo crece, asi que se cierra aqui.
    """
    d = os.path.join(mem, "pendientes")
    if not os.path.isdir(d):
        return None
    for fn in sorted(os.listdir(d), reverse=True):
        if not re.match(r"^\d{4}-\d{2}\.md$", fn):
            continue
        path = os.path.join(d, fn)
        lines = read_lines(path)
        for i, cells, cmap in monthly_rows(lines, solo=pid):
            ids = MID_RE.findall(cells[COL_TEXT])
            if ids and ids[-1] == pid:
                return path, lines, i, cells, cmap
    return None


def fila_mensual_que_cita(mem, pid):
    """Nombre del mensual con una fila cuya celda de texto lleva `_id: pid_` en CUALQUIER sitio."""
    d = os.path.join(mem, "pendientes")
    if not os.path.isdir(d):
        return None
    for fn in sorted(os.listdir(d)):
        if re.match(r"^\d{4}-\d{2}\.md$", fn):
            for _i, cells, _c in monthly_rows(read_lines(os.path.join(d, fn)), solo=pid):
                if pid in MID_RE.findall(cells[COL_TEXT]):
                    return fn
    return None


# 2.63.47 (p-206fd62e68): un pendiente con titulo lleva en Tier 2 solo el titulo; el texto completo
# vive en la celda de texto de la fila mensual: `<titulo> — detalle: <texto> _id: p-…_`. El `_id:`
# sigue AL FINAL de la celda (find_monthly_row lo busca ahi).
SEP_DETALLE = " — detalle: "


def celda_texto(titulo, detalle=""):
    t = escape_cell(titulo)
    return f"{t}{SEP_DETALLE}{escape_cell(detalle)}" if detalle else t


def detalle_de_celda(celda):
    """El `— detalle: …` de una celda de texto ya escrita (sin su `_id:` final), o ''."""
    sin_id = re.sub(r"\s*_id:\s*p-[0-9a-f]{10}_\s*$", "", celda)
    _, sep, resto = sin_id.partition(SEP_DETALLE)
    return resto if sep else ""


def apply_add_monthly(mem, p):
    found = find_monthly_row(mem, p["id"])
    if found:
        return False
    path = monthly_path(mem, p["creado"])
    lines = ensure_monthly(path, p["creado"][:7])
    nums = [int(c[0]) for _, c in table_rows(lines) if c and c[0].isdigit()]
    n = (max(nums) + 1) if nums else 1
    # cell(): un `|` crudo del texto partiria la fila y la haria irresoluble (ver apply_resolve_monthly).
    row = (f"| {n} | {celda_texto(p['text'], p.get('detalle', ''))} _id: {p['id']}_ "
           f"| {p['prioridad']} | {p['creado']} "
           f"| {p['origen']} | | |")
    at = last_table_line(lines)
    if at is None:
        raise Quarantine(f"no-anchor: {os.path.basename(path)} no tiene tabla")
    lines.insert(at + 1, row)
    atomic_write(path, lines)
    return True


def apply_resolve_monthly(mem, p):
    # Misma guarda que en el indice: si ESTE cierre ya se revirtio con un reopen, no se reaplica.
    # Sin ella el indice quedaba bien (la linea sigue viva) pero la fila mensual volvia a marcarse
    # como resuelta — el pendiente aparecia abierto y cerrado a la vez.
    if fue_revertido(mem, p["id"], p.get("_ts", 0)):
        return False
    found = find_monthly_row(mem, p["id"])
    if not found:
        log(f"WARN monthly: sin fila con id {p['id']} — llenar Resuelto a mano si aplica")
        return False
    path, lines, i, cells, cmap = found
    # Las celdas llegan YA alineadas a las columnas canonicas (ver align_row): con una fila de 5
    # o 6 celdas, indexar en crudo ponia la fecha de cierre sobre `Origen`. Y el alineador usa
    # split_cells, no split("|"): un `|` dentro del texto (`sort \\| uniq -c`) partia la fila en
    # mas de 7 celdas y el pendiente no se podia cerrar nunca, en silencio.
    if cells[COL_RESUELTO]:
        return False  # ya resuelto (idempotente)
    parts = [x for x in (p.get("sesion", ""), p["estado"], p.get("nota", "")) if x]
    cells[COL_RESUELTO] = p.get("fecha") or date.today().isoformat()
    # escape_cell tambien aqui: una nota de cierre con un `|` (`7 filas con | reparadas`) volvia
    # a partir la fila en mas de 7 celdas, justo el defecto que este arreglo cierra del otro lado.
    nota = escape_cell(" — ".join(parts))
    if COL_SESION in cmap:
        cells[COL_SESION] = nota
    elif nota:
        # La fila no tiene donde guardarla. Se escribe la fecha (que si cabe), la nota va al log
        # del journal —que SOBREVIVE a un `--quiet >/dev/null`— y ademas se avisa. Normalizar la
        # fila aqui reescribiria historial ajeno, que es lo que se decidio no hacer.
        guardada = anotar_nota_perdida(mem, path, p["id"], nota)
        destino = (".journal/notas-sin-columna.log" if guardada
                   else "NINGUN SITIO (no se pudo escribir el log)")
        log(f"WARN monthly: {os.path.basename(path)} no tiene columna `Sesion resolucion`; "
            f"{p['id']} cierra con fecha y la nota queda en {destino}: {nota}")
    lines[i] = render_row(cells, cmap)
    atomic_write(path, lines)
    return True



# ----------------------------------------------------------------------------- tablas (Fase 2)
def split_cells(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [c.strip() for c in CELL_SPLIT.split(s)]


def join_cells(cells):
    return "| " + " | ".join(cells) + " |"


def pad(cells, n):
    cells = list(cells)
    while len(cells) < n:
        cells.append("")
    return cells


def is_separator(line):
    return re.match(r"^\|\s*:?-+", line.strip()) is not None


def section_bounds(lines, header):
    """(start, end) del bloque bajo un header `## X`: start = indice del header, end = indice
    del siguiente `## ` (o len). None si el header no existe."""
    start = None
    for i, line in enumerate(lines):
        if line.strip().lower().startswith(header.lower()):
            start = i
            break
    if start is None:
        return None
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if lines[j].startswith("## "):
            end = j
            break
    return start, end


def table_in(lines, start, end):
    """(header_row, sep_row, [filas de datos]) de la primera tabla en [start, end). None si no hay."""
    i = start
    while i + 1 < end:
        if lines[i].strip().startswith("|") and is_separator(lines[i + 1]):
            rows = []
            k = i + 2
            while k < end and lines[k].strip().startswith("|"):
                rows.append(k)
                k += 1
            return i, i + 1, rows
        i += 1
    return None


# Columnas de cada tabla-ancla que `need_table` sabe crear si el header falta DEL TODO. Mismo
# texto que documenta setup-memory.md Step 3 — si un dia difieren, el header nuevo sale con las
# columnas de aqui, no las de ahi, asi que hay que mantenerlos iguales a mano.
TABLE_COLUMNS = {
    "## Sessions": ["Fecha", "Sesion", "Status", "Resumen", "Commit"],
    "## Plans": ["Plan", "Status", "Fecha", "Sesion", "Pendientes", "Learnings"],
    "## Topic Files": ["Topic", "File", "When to consult"],
    "## Active Research": ["Tema", "Next step", "Origen", "Archivo"],
    "## Completed Research": ["Tema", "Resultado", "Archivo"],
}

# fname que need_table recibe para cada header de arriba — RESCATABLE_RE (mas abajo) lo usa para
# generar, sin duplicar el texto a mano, el motivo exacto que este archivo ya no cuarentena.
ANCHOR_FILES = {
    "## Sessions": "_session-index.md",
    "## Plans": "_plans-index.md",
    "## Topic Files": "_learnings.md",
    "## Active Research": "_research-index.md",
    "## Completed Research": "_research-index.md",
}


def find_tables(lines):
    """Todas las tablas markdown del archivo (no solo bajo un header dado).

    [(indice_del_header_de_seccion_o_None, hdr, sep, [filas])]. `indice_del_header_de_seccion` es
    la linea `## ...` que precede a la tabla (saltando lineas en blanco), o None si la tabla no
    esta bajo ningun `## `. Lo usa `need_table` para ADOPTAR una tabla ya existente con otro
    nombre de header, en vez de crear una segunda tabla vacia al lado de la real.
    """
    out = []
    i, n = 0, len(lines)
    while i + 1 < n:
        if lines[i].strip().startswith("|") and is_separator(lines[i + 1]):
            hdr, sep = i, i + 1
            rows = []
            k = sep + 1
            while k < n and lines[k].strip().startswith("|"):
                rows.append(k)
                k += 1
            j = hdr - 1
            while j >= 0 and lines[j].strip() == "":
                j -= 1
            sec_header = j if (j >= 0 and lines[j].startswith("## ")) else None
            out.append((sec_header, hdr, sep, rows))
            i = k
        else:
            i += 1
    return out


def orphan_pipe_rows(lines):
    """Cuenta lineas que empiezan por `|` y NO pertenecen a NINGUNA tabla que `find_tables`
    reconozca (necesita cabecera + fila separadora encima). Medido en 4 instalaciones reales
    (2026-09-14, revision adversarial): 98 filas asi, la mayoria en `proyecto-agentes` — filas de tabla
    sueltas de una version anterior a este formato, sin cabecera ni separador. Son invisibles
    para `find_row_anywhere`, asi que `need_table` las trata como una señal de dano previo, no
    como algo que auto-crear o adoptar pueda ver de forma segura.
    """
    cubiertas = set()
    for _sec, hdr, sep, rows in find_tables(lines):
        cubiertas.add(hdr)
        cubiertas.add(sep)
        cubiertas.update(rows)
    return sum(1 for i, line in enumerate(lines)
               if i not in cubiertas and line.strip().startswith("|"))


def need_table(lines, header, fname):
    sec = section_bounds(lines, header)
    if not sec:
        columns = TABLE_COLUMNS.get(header)
        if columns is None:
            raise Quarantine(f"no-anchor: falta '{header}' en {fname}")
        # Ancla ausente del todo — no un dato roto, un header que nunca se creo (instalacion
        # anterior a este anexo, o generada con otro texto: '## Historial de Sesiones' en vez de
        # '## Sessions'). Mismo criterio que ensure_header() para '## Alta/Media/Baja prioridad'
        # desde 2.22.0: el compactador crea el ancla que falta al aplicar, en vez de mandar el
        # evento a cuarentena.
        #
        # ADOPTAR, no duplicar (hallazgo adversarial 2026-09-14, reproducido contra datos reales
        # de 5 instalaciones): la primera version de este anexo creaba la tabla VACIA al final del
        # archivo cuando el header no aparecia, dejando la tabla vieja (con sus filas) intacta
        # PERO INVISIBLE para el resto de este modulo — `apply_session_add`/`apply_plan_upsert`
        # buscan duplicados SOLO en las filas de la tabla que devuelve `need_table`, asi que un
        # evento para una fila que ya existia en la tabla vieja no la encontraba y la insertaba
        # OTRA VEZ en la tabla nueva: el indice se partia en dos tablas con la misma fila, en
        # silencio. Antes de este anexo eso iba a cuarentena — visible y recuperable —, asi que la
        # version anterior de este mismo cambio dejaba el archivo PEOR que antes de tocarlo.
        #
        # Filas de tabla HUERFANAS (dano previo, no causado por este anexo): lineas que empiezan
        # por `|` pero no pertenecen a NINGUNA tabla que `find_tables` reconozca, porque no tienen
        # cabecera ni separador encima (medido en 4 instalaciones reales: 98 filas asi, la mayoria
        # en proyecto-agentes). Ni adoptar ni crear vacio es seguro aqui: esas filas son INVISIBLES para
        # `find_row_anywhere`, asi que un upsert futuro para una de ellas las duplicaria en
        # silencio. Antes de 2.24.0 esta instalacion no podia recibir NADA sin ancla — el evento
        # se cuarentenaba, visible y recuperable — asi que crear la tabla aqui seria PEOR que antes
        # para un archivo que ya esta danado. Se preserva esa misma seguridad: cuarentena, no
        # adivinar. Hallazgo adversarial, 2026-09-14 (ronda 4, sobre datos reales de proyecto-agentes).
        huerfanas = orphan_pipe_rows(lines)
        if huerfanas:
            raise Quarantine(
                f"no-anchor: falta '{header}' en {fname} y el archivo tiene {huerfanas} fila(s) "
                f"de tabla sin cabecera reconocible (dano previo) — crear o adoptar una tabla aqui "
                f"arriesga duplicar una de esas filas la proxima vez que se actualice. Repara esas "
                f"filas a mano antes de que esto se aplique solo.")

        # Cada uno de estos 5 archivos existe para UN SOLO tipo de tabla (o dos en
        # _research-index.md, distinguibles por su numero de columnas), asi que si hay EXACTAMENTE
        # una tabla en el archivo con el mismo numero de columnas que el ancla canonica, esa tabla
        # ES la tabla real con otro nombre — se renombra su header IN PLACE (o se le antepone el
        # header canonico si no tenia ninguno) y sus filas quedan, intactas, bajo el ancla correcta.
        # Solo cuando hay CERO o MAS DE UNA candidata (ambiguo: no se puede saber cual es, o de
        # verdad no hay ninguna) se crea una tabla vacia nueva, que es el unico caso donde la
        # version anterior de este cambio era correcta.
        candidatas = [t for t in find_tables(lines) if len(split_cells(lines[t[1]])) == len(columns)]
        if not candidatas and header == "## Sessions":
            # Segundo intento, SOLO si no hay ninguna de 5: la forma vieja de 4 columnas (sin
            # Commit), reconocida por los nombres de su cabecera, no solo por el ancho. Sin esto,
            # una tabla de 4 bajo otro titulo quedaba al lado de un `## Sessions` nuevo y vacio, y
            # su fila invisible para find_row_anywhere (limite declarado en 2.31.4). Al adoptarla,
            # heal_session_table le agrega Commit. Por nombre y solo como segundo intento para no
            # cambiar nada de lo que ya adoptaba: _research-index.md distingue sus dos tablas
            # por ancho, asi que alli el filtro sigue siendo estricto.
            candidatas = [t for t in find_tables(lines)
                          if [strip_accents(c).lower() for c in split_cells(lines[t[1]])]
                          == ["fecha", "sesion", "status", "resumen"]]
            if len(candidatas) > 1:
                # Dos o mas tablas viejas: no se sabe cual es la real, y crear una vacia al lado
                # dejaria las filas de todas invisibles — cada session.add de una sesion que ya
                # esta ahi la duplicaria en silencio (ronda 1 de adversario de 2.31.5). Cuarentena:
                # visible y recuperable, el mismo criterio que las filas huerfanas de arriba.
                raise Quarantine(
                    f"no-anchor: falta '{header}' en {fname} y hay {len(candidatas)} tablas con la "
                    f"cabecera vieja de 4 columnas (Fecha | Sesion | Status | Resumen) — no se puede "
                    f"saber cual es la real. Deja una sola bajo '## Sessions' y devuelve este evento "
                    f"de .journal/quarantine/ a .journal/pending/ (no se rescata solo).")
        if len(candidatas) == 1:
            sec_header, hdr, _sep, _rows = candidatas[0]
            if sec_header is not None:
                lines[sec_header] = header
            else:
                lines[hdr:hdr] = [header, ""]
        else:
            if lines and lines[-1].strip() != "":
                lines.append("")
            lines.append(header)
            lines.append("")
            lines.append("| " + " | ".join(columns) + " |")
            lines.append("|" + "|".join("---" for _ in columns) + "|")
        sec = section_bounds(lines, header)
    tab = table_in(lines, *sec)
    if not tab:
        raise Quarantine(f"no-anchor: '{header}' de {fname} no tiene tabla")
    return sec, tab


def plain(cell_text):
    """Texto de celda sin wikilinks ni enfasis, normalizado y en minusculas, para comparar."""
    t = re.sub(r"\[\[([^\]|]*?)(?:\\\|([^\]]*))?\]\]", lambda m: m.group(2) or m.group(1), cell_text)
    t = re.sub(r"\((?:inline|backfill)\)", "", t, flags=re.I)
    return normalize_text(re.sub(r"[*_`]", "", t)).lower()


def bump_updated(lines):
    if lines and lines[0].strip() == "---":
        for i in range(1, min(len(lines), 20)):
            if lines[i].strip() == "---":
                return
            if lines[i].startswith("updated:"):
                lines[i] = f"updated: {date.today().isoformat()}"
                return


def link_re(prefix, slug):
    return re.compile(r"\[\[" + re.escape(prefix + slug) + r"(\\\||\||\]\])")


def find_row_anywhere(lines, ncols, key_re, cell=None):
    """Busca una fila que ya cite `key_re` (un wikilink EXACTO: `[[prefijo-slug]]`) en CUALQUIER
    tabla de `ncols` columnas del archivo — no solo en la que devuelve `need_table`.

    Hallazgo adversarial (2026-09-14): cuando el ancla falta y hay MAS de una tabla candidata del
    mismo ancho (ambiguo), `need_table` crea una tabla vacia nueva en vez de adivinar cual de las
    viejas adoptar — correcto, no se puede saber cual es sin ambiguedad. Pero la busqueda de
    duplicados de `apply_session_add`/`apply_plan_upsert` solo miraba las filas de ESA tabla
    (vacia), asi que una fila que ya vivia en una de las tablas viejas (proyecto-agentes: 70 planes bajo
    '## Active Plans'; proyecto-docs: bajo '## Active/Completed Plans') quedaba invisible y se
    insertaba OTRA VEZ en la nueva — la misma duplicacion silenciosa que el ancla-adopcion (2.24.0,
    misma noche) ya arreglo para el caso de UNA sola candidata. Aqui se cierra para N candidatas:
    la busqueda de duplicados mira TODO el archivo, la insercion de una fila nueva sigue yendo solo
    a la tabla canonica.

    DELIBERADAMENTE sin el fallback por titulo plano (`tplain`) que si usan `apply_plan_upsert`/
    `apply_research_upsert` para un item `--inline` (sin wikilink). Una segunda ronda adversarial
    encontro que ampliar TAMBIEN ese fallback a todo el archivo enganchaba, por coincidencia de
    texto, una tabla ajena del mismo ancho de columnas que no tenia nada que ver (un ejemplo
    construido: una tabla '## Inventory' de 6 columnas con una fila 'Same Title') — pisando una
    celda que no era la del plan/research real. El wikilink es una cita EXACTA de un slug (`p-`,
    `[[plans/plan-<slug>]]`, etc.) y no tiene ese riesgo; el titulo plano si, porque solo depende
    de que el texto coincida. Por eso el fallback por titulo se queda ACOTADO a la tabla canonica
    en cada llamante (ver apply_plan_upsert / apply_research_upsert), como antes de esta ronda.

    `cell`: si se da, el wikilink se busca SOLO en esa celda, no en toda la fila. Hallazgo de
    `/goalspec:adversary` (2.31.4, ronda 2): buscando en la fila, una fila cuyo Resumen CITA la
    sesion (`proyecto-red`: "... completados en [[sessions/<otra>]]") aparece antes que la fila de
    esa sesion, y el update le pisaba Status/Resumen/Commit a la fila equivocada.
    """
    for _sec_header, hdr, _sep, rows in find_tables(lines):
        if len(split_cells(lines[hdr])) != ncols:
            continue
        for i in rows:
            if cell is None:
                hay = lines[i]
            else:
                cells = split_cells(lines[i])
                hay = cells[cell] if len(cells) > cell else ""
            if key_re.search(hay):
                return i
    return None


def delete_rows(lines, idxs):
    for i in sorted(idxs, reverse=True):
        del lines[i]


def check_slug(value, what):
    if not isinstance(value, str) or not SLUG_RE.match(value):
        raise Quarantine(f"malformed: {what} '{value}' no es un slug valido")
    return value


# ----------------------------------------------------------------------------- _session-index.md
def session_alias(slug):
    return slug[11:] if re.match(r"^\d{4}-\d{2}-\d{2}-.+", slug) else slug


# La celda Sesion ENTERA es el wikilink de la sesion (asi la escribe apply_session_add). Anclado a
# la celda, no buscado en la fila: un Resumen que CITA otra sesion no es una fila de esa sesion.
SESSION_CELL_RE = re.compile(r"^\[\[sessions/([^\]|\\]+)(?:\\\|[^\]]*)?\]\]$")


def heal_session_table(lines, hdr, sep, rows):
    """Repara en sitio la tabla `## Sessions` de una instalacion vieja. Devuelve True si cambio algo.

    Caso real (Demo-Ops, 2026-09-21, hallazgo de Codex): la cabecera tenia 4 columnas
    (`Fecha | Sesion | Status | Resumen`, sin `Commit`). `find_row_anywhere(lines, 5, ...)` salta
    toda tabla que no tenga 5, asi que el segundo `session.add` de una sesion (el del commit) nunca
    encontraba la fila del primero e insertaba OTRA. Cada sesion ocupaba dos filas, y la poda de
    `MAX_SESSIONS` (cuenta filas, no sesiones) dejaba el indice en 5 sesiones, no 10.

    1. Cabecera de 4 columnas -> se le agrega `Commit` (y su celda al separador). Solo 4: es la
       unica forma vieja medida; otro ancho no se adivina.
    2. Filas de la MISMA sesion dentro de esta tabla -> una sola, y SOLO si la cabecera ya tiene 5
       columnas (tras el paso 1): otro ancho no es la forma que este bug deja. La sesion se lee de
       la celda Sesion (SESSION_CELL_RE), nunca del resto de la fila. Gana la fila de ARRIBA, celda
       por celda donde no este vacia, y queda en su lugar. No porque la tabla este ordenada por
       fecha (Vecindad no lo esta), sino porque el bug crea cada duplicado insertando en `sep + 1`,
       por encima de TODAS las filas existentes, incluida la anterior de su misma sesion: en un par
       creado asi la de arriba siempre es el evento posterior, sea cual sea el orden del resto.
       Es lo mismo que habria hecho el update que el bug salto. Un grupo con alguna fila de mas de
       5 celdas no se toca.
    """
    changed = False
    if len(split_cells(lines[hdr])) == 4:
        lines[hdr] = join_cells(split_cells(lines[hdr]) + ["Commit"])
        lines[sep] = "|" + "|".join(split_cells(lines[sep]) + ["---"]) + "|"
        changed = True
    if len(split_cells(lines[hdr])) != 5:
        return changed
    groups = {}
    for i in rows:
        cells = split_cells(lines[i])
        m = SESSION_CELL_RE.match(cells[1]) if len(cells) > 1 else None
        if m:
            groups.setdefault(m.group(1), []).append(i)
    drop = []
    for idxs in groups.values():
        if len(idxs) < 2 or any(len(split_cells(lines[i])) > 5 for i in idxs):
            continue
        merged = pad(split_cells(lines[idxs[-1]]), 5)
        for i in reversed(idxs[:-1]):   # de abajo (vieja) hacia arriba (nueva)
            for c, v in enumerate(pad(split_cells(lines[i]), 5)):
                if v:
                    merged[c] = v
        lines[idxs[0]] = join_cells(merged)
        drop.extend(idxs[1:])
    if drop:
        delete_rows(lines, drop)
        changed = True
    return changed


def apply_session_add(mem, p):
    path = os.path.join(mem, "_session-index.md")
    if not os.path.isfile(path):
        raise Quarantine("no-index: _session-index.md no existe")
    lines = read_lines(path)
    orig = list(lines)
    (start, end), (hdr, sep, rows) = need_table(lines, "## Sessions", "_session-index.md")
    if heal_session_table(lines, hdr, sep, rows):
        (start, end), (hdr, sep, rows) = need_table(lines, "## Sessions", "_session-index.md")
    key = link_re("sessions/", p["slug"])
    hit = find_row_anywhere(lines, 5, key, cell=1)
    if hit is not None:
        cells = pad(split_cells(lines[hit]), 5)
        new = list(cells)
        for idx, k in ((2, "status"), (3, "summary"), (4, "commit")):
            if p.get(k):
                new[idx] = p[k]
        lines[hit] = join_cells(new)
    else:
        row = join_cells([p["date"], f"[[sessions/{p['slug']}\\|{session_alias(p['slug'])}]]",
                          p.get("status") or "", p.get("summary") or "", p.get("commit") or ""])
        lines.insert(sep + 1, row)   # la mas nueva arriba
        # Poda: solo filas con Fecha valida compiten; el resto se conserva tal cual.
        _, (hdr, sep, rows) = need_table(lines, "## Sessions", "_session-index.md")
        dated = [(i, split_cells(lines[i])[0]) for i in rows]
        dated = [(i, d) for i, d in dated if DATE_RE.match(d)]
        if len(dated) > MAX_SESSIONS:
            dated.sort(key=lambda x: (x[1], -x[0]), reverse=True)   # misma fecha: la de arriba gana
            delete_rows(lines, [i for i, _ in dated[MAX_SESSIONS:]])
    if lines == orig:
        return False   # la fila entro y la poda la saco en el acto (mas vieja que las 10): noop
    bump_updated(lines)
    atomic_write(path, lines)
    return True


def session_owned_rows(lines, slug):
    """TODAS las filas cuya celda Sesion ES el enlace de esa sesion (`SESSION_CELL_RE`, celda
    entera), en tablas de 5 columnas o en la vieja de 4 (sin Commit). Una fila cuyo Resumen solo
    CITA la sesion no es suya. No para en la primera: una instalacion vieja puede tener la misma
    sesion dos veces (ver `heal_session_table`), y corregir solo una la dejaria con dos fechas."""
    out = []
    for _sec_header, hdr, _sep, rows in find_tables(lines):
        if len(split_cells(lines[hdr])) not in (4, 5):
            continue
        for i in rows:
            cells = split_cells(lines[i])
            m = SESSION_CELL_RE.match(cells[1]) if len(cells) > 1 else None
            if m and m.group(1) == slug:
                out.append(i)
    return out


def apply_session_amend(mem, p):
    """Corrige la Fecha y/o el alias de una sesion en `_session-index.md` (2.40.0, pendiente
    p-fd3d3bdcab). Diseno: CHANGELOG 2.31.0, "2. session.amend".

    Identidad = el slug, que NO cambia (es el nombre del fichero). Ancla = la celda 1 entera
    (`session_owned_rows`). Solo cambian las celdas 0 y 1 de esas filas; las demas conservan su
    contenido (la fila se reescribe con el espaciado de `join_cells`, igual que en session.add). Ni
    `need_table` (que crearia una tabla) ni `heal_session_table` (que fusionaria filas) ni poda: si
    el amend podara, una fecha corregida hacia atras expulsaria la propia fila recien corregida.

    Cada celda (Fecha, Sesion) se guarda por separado, en este orden:
    1. Replay: `session-fecha-<slug>` / `session-alias-<slug>` + ts en `.journal/reabiertos.log`;
       ts anterior o igual al mayor anotado para ESA celda -> la celda no se toca. Por celda y no
       por sesion: dos amends de celdas distintas no se descartan entre si por orden de ts.
    2. Filas duplicadas que no coinciden: las filas de la sesion cuya celda aun no es la nueva
       tienen que decir lo mismo; si no, cuarentena `filas-distintas` (no hay un "valor viejo"
       que comparar). Un session.add de la sesion las fusiona.
    3. Actualizacion perdida: esa celda tiene que seguir siendo `fecha_vieja` / `sesion_vieja`
       (celdas enteras, las lee el emisor de la fila viva); si no, cuarentena `celda-cambiada`.
    Nada se escribe hasta pasar todas las guardas; se anota una linea por celda que cambia y, si la
    escritura falla, las anotaciones se retiran (`escribir_anotado`).
    """
    slug = check_slug(p["slug"], "slug")
    ts = p["_ts"]   # validate garantiza > 0
    campos = []
    if p.get("date"):
        campos.append((0, "Fecha", "fecha", p["date"], p["fecha_vieja"]))
    if p.get("alias"):
        campos.append((1, "Sesion", "alias", f"[[sessions/{slug}\\|{p['alias']}]]",
                       p["sesion_vieja"]))
    vivos = []
    for campo in campos:
        clave = f"session-{campo[2]}-{slug}"
        previos = ts_registrados(mem, clave)
        if previos and ts <= max(previos):
            if ts < max(previos):
                log(f"WARN session.amend de sessions/{slug} (ts {ts}): la celda {campo[1]} ya la "
                    f"corrigio un amend posterior; no se toca, desharia ese. Si de verdad quieres "
                    f"este valor, emite un session.amend nuevo.")
            continue
        vivos.append(campo)
    if not vivos:
        return False
    path = os.path.join(mem, "_session-index.md")
    if not os.path.isfile(path):
        raise Quarantine("no-index: _session-index.md no existe")
    lines = read_lines(path)
    hits = session_owned_rows(lines, slug)
    if not hits:
        raise Quarantine(
            f"no-fila: ninguna fila de _session-index.md tiene [[sessions/{slug}]] como celda "
            f"Sesion. O el slug esta mal, o la poda la quito (session.add guarda las "
            f"{MAX_SESSIONS} mas recientes por Fecha).")
    nuevas = {i: split_cells(lines[i]) for i in hits}
    anotaciones = []
    for c, nombre, que, nuevo, viejo in vivos:
        pendientes = [i for i in hits if nuevas[i][c] != nuevo]
        if not pendientes:
            continue   # esta celda ya tiene el valor nuevo en todas las filas
        actuales = {nuevas[i][c] for i in pendientes}
        if len(actuales) > 1:
            raise Quarantine(
                f"filas-distintas: sessions/{slug} tiene {len(hits)} filas y su celda {nombre} no "
                f"dice lo mismo en todas ({', '.join(sorted(actuales))}); no hay un valor de "
                f"partida unico. Emite un session.add de esa sesion (p. ej. --status con el que ya "
                f"tiene): fusiona las filas duplicadas. Despues, emite el session.amend otra vez.")
        actual = actuales.pop()
        if actual != viejo:
            raise Quarantine(
                f"celda-cambiada: la celda {nombre} de sessions/{slug} ya no dice '{viejo}' sino "
                f"'{actual}' — otro evento la cambio despues de que este se emitiera. No se pisa en "
                f"silencio: si '{nuevo}' sigue siendo lo bueno, emite otro session.amend (el "
                f"emisor toma el valor de hoy).")
        for i in pendientes:
            nuevas[i][c] = nuevo
        anotaciones.append((f"session-{que}-{slug}", ts, "el session.amend"))
    if not anotaciones:
        return False   # idempotente: ya tiene esos valores
    for i in hits:
        if nuevas[i] != split_cells(lines[i]):
            lines[i] = join_cells(nuevas[i])
    bump_updated(lines)
    escribir_anotado(mem, anotaciones, path, lines)
    return True


# ----------------------------------------------------------------------------- learnings
def rule_text(line):
    """(numero|None, texto|None) de una linea de regla numerada o bullet."""
    s = line.strip()
    m = re.match(r"^(\d+)\.\s+(.*)$", s)
    if m:
        return int(m.group(1)), m.group(2)
    m = re.match(r"^[-*]\s+(.*)$", s)
    if m:
        return None, m.group(1)
    return None, None


def body_region(lines):
    """(inicio del cuerpo tras el frontmatter, indice de '## Related' o len). Vive en
    learning_marks.body_region: el recall indexa la misma region (F4, H6)."""
    return learning_marks.body_region(lines)


def insert_at_section_end(lines, start, end, new_line):
    """Inserta new_line al final del bloque [start, end), antes de las lineas en blanco que
    preceden al siguiente header, y garantiza una linea en blanco despues."""
    at = end
    while at - 1 > start and lines[at - 1].strip() == "":
        at -= 1
    if at - 1 == start:            # seccion vacia: dejar una linea en blanco tras el header
        lines.insert(at, "")
        at += 1
    elif not en_blanco(lines[at - 1]) and familia(lines[at - 1]) != familia(new_line):
        # 2.69.0: pegada a un parrafo (o a una vineta de otra familia), una regla `N.` con N != 1 es
        # continuacion de lo de arriba en CommonMark, y rewrite_rule la rechaza despues por
        # `anterior`. La linea en blanco la deja como item. Solo evita casos nuevos: las reglas que
        # ya estan pegadas no se reparan (medido: la linea en blanco solo desbloquea 230 de 923).
        lines.insert(at, "")
        at += 1
    lines.insert(at, new_line)
    if at + 1 < len(lines) and lines[at + 1].strip() != "":
        lines.insert(at + 1, "")
    return at


def reglas_numero(lines, start, end, n):
    """Indices de las reglas numeradas `n.` de lines[start:end]."""
    return [i for i in range(start, end) if rule_text(lines[i])[0] == n]


def es_misma_regla(t, text):
    """La regla `t` ya dice `text`, retirada o no (el marcador no la hace otra regla)."""
    return normalize_text(t) == text or normalize_text(learning_marks.sin_marca(t)) == text


def comprobar_por(lines, start, end, por, propio, donde):
    """Indice de la regla viva `por` que sustituye a la retirada; si no vale, Quarantine.

    `por` tiene que existir una sola vez en el mismo topic y seguir viva: retirar una regla en
    favor de otra ya retirada deja al lector sin regla vigente. Un ciclo (A por B cuando B ya esta
    retirada por A, o una regla por si misma) va a cuarentena `ciclo`."""
    if propio is not None and por == propio:
        raise Quarantine(f"ciclo: en {donde}, la regla #{por} no puede retirarse en favor de si misma")
    hits = reglas_numero(lines, start, end, por)
    if not hits:
        raise Quarantine(f"no-anchor: en {donde} no hay regla #{por} — --por tiene que nombrar una "
                         f"regla viva del mismo topic")
    if len(hits) > 1:
        raise Quarantine(f"ambiguous: en {donde} hay {len(hits)} reglas numeradas #{por} (listas que "
                         f"reinician) — --por no sabe cual es")
    _n, tp = rule_text(lines[hits[0]])
    if learning_marks.regla_retirada(tp):
        if propio is not None and learning_marks.retirada_por(tp) == propio:
            raise Quarantine(f"ciclo: en {donde}, #{por} ya esta retirada en favor de #{propio}; "
                             f"retirar #{propio} por #{por} dejaria las dos sin regla vigente")
        raise Quarantine(f"no-anchor: en {donde}, #{por} ya esta retirada — --por tiene que nombrar "
                         f"la regla que hoy vale")
    return hits[0]


def ref_por_prefijo(pp):
    """El texto de `por «...»` en la marca de una regla retirada en favor de una vineta (2.91.0).

    Es el prefijo con el que se nombro la regla que queda, sin enfasis ni los caracteres que
    cerrarian la marca o abririan un code span (`*_` y comillas invertidas, parentesis, comillas
    angulares, corchetes) y con 80 caracteres como mucho: la marca es `(FECHA, motivo por «...»)` y
    learning_marks la lee hasta el primer `)`."""
    t = normalize_text(re.sub(r"[*_`()«»\[\]]", "", pp or ""))
    return t[:80].rstrip()


def comprobar_por_prefijo(lines, start, end, pp, propio, donde):
    """(indice, numero|None) de la regla viva que nombra --por-prefijo; si no vale, Quarantine.

    La busca como find_rule_anchored busca --match-prefix (plain(): sin enfasis y en minusculas),
    entre las reglas numeradas y las vinetas del mismo topic. Es la via de una regla escrita como
    vineta, que no tiene numero que dar a --por (p-38dff6817d). Tiene que casar una sola regla,
    distinta de la que se retira (`propio` es su indice) y viva."""
    q = plain(pp)
    casan = []
    for i in range(start, end):
        _n, t = rule_text(lines[i])
        if t and q and plain(t).startswith(q):
            casan.append(i)
    if not casan:
        raise Quarantine(f"no-anchor: en {donde} ninguna regla empieza por {pp!r} — --por-prefijo "
                         f"tiene que nombrar una regla viva del mismo topic")
    if casan == [propio]:
        raise Quarantine(f"ciclo: en {donde}, --por-prefijo {pp!r} nombra la misma regla que se "
                         f"retira; una regla no puede retirarse en favor de si misma")
    if len(casan) > 1:
        raise Quarantine(f"ambiguous: en {donde} hay {len(casan)} reglas que empiezan por {pp!r} — "
                         f"--por-prefijo no sabe cual es; alargalo")
    n, t = rule_text(lines[casan[0]])
    viva = not learning_marks.regla_retirada(t)
    if not viva:
        raise Quarantine(f"no-anchor: en {donde}, la regla que empieza por {pp!r} ya esta retirada "
                         f"— --por-prefijo tiene que nombrar la regla que hoy vale")
    return casan[0], n


def quickref_a_quitar(ilines, qp, retirada_ya, fname="_learnings.md"):
    """(s0, s1, indice) de la linea del Quick Reference a quitar, o None si no hay nada que quitar.

    Si la regla del topic ya estaba retirada (replay) y el prefijo no casa, la linea ya se quito:
    no es un error (I3). Si la regla se retira AHORA y el prefijo no casa, es Quarantine, antes de
    escribir nada."""
    sec = section_bounds(ilines, "## Quick Reference")
    if not sec:
        if retirada_ya:
            return None
        raise Quarantine(f"no-anchor: falta '## Quick Reference' en {fname} y se pidio "
                         "--quickref-prefix")
    s0, s1 = sec
    try:
        qi, _ = find_rule_anchored(ilines, s0, s1, qp, "", "'## Quick Reference'")
    except Quarantine:
        if retirada_ya:
            return None
        raise
    motivo = regla_reescribible(ilines, qi, s1)
    if motivo:
        raise Quarantine(f"{motivo}: en '## Quick Reference', {MOTIVOS_REGLA[motivo]}. No se quita "
                         f"una linea que arrastra contenido; quitala a mano y reemite sin "
                         f"--quickref-prefix.")
    return s0, s1, qi


def apply_learning_add(mem, p):
    topic = check_slug(p["topic"], "topic")
    title = p.get("title") or topic
    changed = False
    today = date.today().isoformat()

    tpath = os.path.join(mem, "learnings", topic + ".md")
    if p.get("supersedes") and not os.path.isfile(tpath):
        # Antes de crear nada: o la regla nueva Y la vieja marcada, o ninguna de las dos.
        raise Quarantine(f"no-anchor: learnings/{topic}.md no existe — --supersedes "
                         f"#{p['supersedes']} necesita la regla vieja en ese topic")
    if not os.path.isfile(tpath):
        crear_dirs(os.path.dirname(tpath))
        fm = ["---", "type: learnings", f"topic: {topic}", f"created: {today}",
              f"updated: {today}", "status: active"]
        if p.get("importance"):
            fm.append(f"importance: {p['importance']}")
        fm += [f"last_verified: {today}", "---"]
        atomic_write(tpath, fm + [f"# {title}", "", "## Rules", "", "## Related",
                                  "- [[_learnings|Learnings Index]]", ""])
        changed = True

    ipath = os.path.join(mem, "_learnings.md")
    if not os.path.isfile(ipath):
        raise Quarantine("no-index: _learnings.md no existe")

    # Memoria partida (plan-learnings-subindices): la tabla vive en _learnings/topics.md y el Quick
    # Reference en _learnings/quick-reference.md. Entera: los dos son ipath, como siempre.
    tfpath, qpath = ruta_topics(mem), ruta_qr(mem)

    def asegurar_fila():
        """La fila del topic en '## Topic Files', si falta. True si la escribio."""
        ilines = read_lines(tfpath)
        tkey = link_re("learnings/", topic)
        # Entera: basta un enlace al topic en cualquier parte de _learnings.md. Partida: en cualquiera
        # de sus archivos, para que las dos formas decidan igual.
        otros = [x for x in dict.fromkeys((ipath, qpath)) if x != tfpath and os.path.isfile(x)]
        if any(tkey.search(l) for l in ilines) or any(tkey.search(l) for x in otros for l in read_lines(x)):
            return False
        _, (hdr, sep, rows) = need_table(ilines, "## Topic Files", rel_mem(mem, tfpath))
        at = (rows[-1] + 1) if rows else (sep + 1)
        ilines.insert(at, join_cells([title, f"[[learnings/{topic}]]", p.get("when") or ""]))
        bump_updated(ilines)
        atomic_write(tfpath, ilines)
        return True

    sup = p.get("supersedes")
    if not sup:
        # Con --supersedes la fila se escribe DESPUES de validar: una cuarentena de --supersedes no
        # puede dejar escrito nada (adversario, ronda 1 de F2: la fila se colaba antes).
        changed = asegurar_fila() or changed

    text = normalize_text(p.get("text") or "")
    qp = normalize_text(p.get("quickref_prefix") or "")
    quitar_qr = None
    qr_regla = None   # valor de la marca de enlace de la linea del Quick Reference (2.51.0)
    if text:
        lines = read_lines(tpath)
        start, related = body_region(lines)
        parsed = [rule_text(l) for l in lines[start:related]]
        existe = next((start + k for k, (_, t) in enumerate(parsed)
                       if t and es_misma_regla(t, text)), None)
        nums = [n for n, _ in parsed if n]
        bullets = any(n is None and t for n, t in parsed)
        numbered = bool(nums) or not bullets
        retiro = None
        if sup:
            # --supersedes N (2.45.0): TODO se comprueba antes de escribir, y la regla vieja se
            # marca en el MISMO atomic_write que inserta la nueva: no puede quedar la nueva sin
            # la vieja marcada (ni al reves) por una cuarentena a mitad.
            donde = f"learnings/{topic}.md"
            if existe is not None:
                nuevo_n = rule_text(lines[existe])[0]
            else:
                nuevo_n = (max(nums) + 1 if nums else 1) if numbered else None
            if nuevo_n is None:
                raise Quarantine(f"forma: {donde} usa vinetas sin numero — --supersedes deja "
                                 f"escrito `superada por #M` y la regla nueva no tendria numero")
            hits = reglas_numero(lines, start, related, sup)
            if len(hits) != 1:
                raise Quarantine(
                    f"{'no-anchor' if not hits else 'ambiguous'}: en {donde} hay {len(hits)} "
                    f"reglas numeradas #{sup} — --supersedes necesita exactamente una")
            _n, tv = rule_text(lines[hits[0]])
            if learning_marks.regla_retirada(tv):
                por_r = learning_marks.retirada_por(tv)
                if por_r != nuevo_n:
                    if existe is None and por_r and len(reglas_numero(lines, start, related, por_r)) == 1:
                        # Replay de un supersedes cuya regla nueva (#por_r) se corrigio despues con
                        # learning.update: su texto ya no es el del evento, pero N sigue marcada en
                        # favor de una regla que existe. Mismo criterio que find_rule_anchored:
                        # replay, no cuarentena (I3), y con aviso, porque sin id no se puede
                        # distinguir de un supersedes NUEVO sobre una N ya superada — que tampoco
                        # escribiria nada: N ya no se re-retira (adversario, ronda 1 de F2).
                        log(f"WARN learning.add --supersedes: en {donde}, #{sup} ya esta superada "
                            f"por #{por_r} y ninguna regla dice el texto del evento — se toma como "
                            f"replay y no se escribe nada. Si querias reemplazar otra vez, reemplaza "
                            f"a #{por_r}.")
                        existe = hits[0]               # nada que insertar
                    else:
                        raise Quarantine(f"no-anchor: en {donde}, #{sup} ya esta retirada (no en "
                                         f"favor de #{nuevo_n}) — no se re-retira una regla")
                retirada_ya = True                     # replay: la vieja ya esta marcada por M
            else:
                retirada_ya = False
                motivo = regla_reescribible(lines, hits[0], related)
                if motivo:
                    raise Quarantine(f"{motivo}: en {donde}, {MOTIVOS_REGLA[motivo]}. La regla #{sup} "
                                     f"no se puede marcar, asi que tampoco se escribe la nueva: "
                                     f"corrigela a mano o simplificala a una linea y reemite.")
                retiro = (hits[0], learning_marks.con_marca(tv, learning_marks.marca_canonica(
                    p.get("fecha") or today, "superada", nuevo_n, p.get("nota") or "")))
            if qp:
                quitar_qr = quickref_a_quitar(read_lines(qpath), qp, retirada_ya, rel_mem(mem, qpath))
        if retiro:
            rewrite_rule(lines, retiro[0], related, retiro[1], f"learnings/{topic}.md")
        if existe is None:
            # Los disparadores (F4) van al final de la linea, como comentario HTML: el recall
            # indexa sus frases y no los muestra (learning_marks.disparadores_de).
            disp = (learning_marks.comentario_disparadores(p["disparadores"])
                    if p.get("disparadores") else "")
            new_line = (f"{max(nums) + 1 if nums else 1}. {text}" if numbered else f"- {text}") + disp
            section = p.get("section") or ""
            sec = section_bounds(lines, f"## {section}") if section else None
            if sec and sec[0] < related:
                insert_at_section_end(lines, sec[0], min(sec[1], related), new_line)
            elif section:
                at = related
                while at - 1 > start and lines[at - 1].strip() == "":
                    at -= 1
                lines[at:at] = ["", f"## {section}", "", new_line]
            else:
                insert_at_section_end(lines, start, related, new_line)
        if existe is None or retiro:
            bump_updated(lines)
            atomic_write(tpath, lines)
            changed = True
        # El enlace Quick Reference -> regla (F7, 2.51.0): aqui se sabe topic y numero, despues
        # habria que adivinarlo. Vinetas, y un numero repetido en el topic (`topic#N` seria
        # ambiguo): solo el topic.
        if existe is not None:
            n_regla = rule_text(lines[existe])[0]
        else:
            n_regla = (max(nums) + 1 if nums else 1) if numbered else None
        s2, r2 = body_region(lines)   # despues de insertar: la region crecio
        if n_regla is not None and len(reglas_numero(lines, s2, r2, n_regla)) == 1:
            qr_regla = f"{topic}#{n_regla}"
        else:
            qr_regla = topic
    if sup:
        changed = asegurar_fila() or changed

    q = normalize_text(p.get("quickref") or "")
    if q or quitar_qr:
        ilines = read_lines(qpath)
        qchanged = False
        if quitar_qr:
            # p-da4b39dde0, parte 1 (2.62.1): el indice se calculo ANTES de asegurar_fila, y en una memoria entera la
            # fila nueva entra en el mismo archivo por encima del Quick Reference: con el indice viejo
            # se borraba la linea de arriba de la que tocaba. Se vuelve a buscar sobre lo de hoy (ya
            # se valido arriba, antes de escribir nada, asi que aqui no puede ir a cuarentena nueva).
            quitar_qr = quickref_a_quitar(ilines, qp, retirada_ya, rel_mem(mem, qpath))
        sec = section_bounds(ilines, "## Quick Reference")
        if q and not sec:
            raise Quarantine(f"no-anchor: falta '## Quick Reference' en {rel_mem(mem, qpath)} "
                             "(la regla ya quedo en el topic file; agrega el Quick Ref a mano)")
        # El maximo se toma ANTES de quitar la linea vieja: si era la ultima, la version corta nueva
        # reutilizaria su numero, y un numero no se reutiliza (I1).
        qnums = [n for n, _ in (rule_text(l) for l in ilines[sec[0]:sec[1]]) if n] if sec else []
        if quitar_qr:
            del ilines[quitar_qr[2]]
            qchanged = True
        if q:
            s0, s1 = section_bounds(ilines, "## Quick Reference")
            # Idempotencia sin la marca de enlace: un replay sobre una linea ya marcada no es otra
            # version corta (sin esto, se insertaba una linea duplicada; medido 2026-10-06).
            if not any(t and normalize_text(learning_marks.sin_regla_qr(t)) == q
                       for _, t in (rule_text(l) for l in ilines[s0:s1])):
                marca = learning_marks.comentario_regla_qr(qr_regla) if qr_regla else ""
                insert_at_section_end(ilines, s0, s1, f"{max(qnums) + 1 if qnums else 1}. {q}{marca}")
                qchanged = True
        if qchanged:
            bump_updated(ilines)
            atomic_write(qpath, ilines)
            changed = True
    return changed


def find_rule_anchored(lines, start, end, prefix, nuevo, donde):
    """(indice, ya_corregida) de la regla a reescribir en lines[start:end].

    ORDEN DELIBERADO, al reves que `apply_update_index`: se mira PRIMERO si alguna regla ya ES el
    texto nuevo. Un learning no tiene id, asi que el ancla es el texto de HOY; en un replay del
    mismo evento ese prefijo viejo ya no casa POR CONSTRUCCION, asi que comprobar el prefijo
    primero manda todo replay a cuarentena con un motivo que ademas es falso ("otra sesion la
    cambio"). Medido 2026-09-19 contra `pendiente.update`: fixture -> update -> compactar ->
    devolver el evento de applied/ a pending/ -> compactar da `quarantined=1 prefix-mismatch`,
    contra lo que declara la cabecera de este fichero ("un replay de evento ya aplicado se
    archiva"). Ese orden se corrige alli en esta misma version; aqui nace ya invertido.

    Invertirlo no afloja el guardian: si la regla NO es ya el texto nuevo, el prefijo se comprueba
    igual. Solo cambia el caso en que el estado final ya esta escrito, que es precisamente cuando
    no hay nada que guardar.
    """
    pn = normalize_text(nuevo)
    pp = plain(prefix)
    hits = []
    iguales = []
    candidatas = []
    for i in range(start, end):
        _n, t = rule_text(lines[i])
        if not t:
            continue
        # El PREFIJO se compara con plain(): sin enfasis y en minusculas. Una regla se escribe
        # `**Titulo** — detalle`, asi que exigir el prefijo con sus asteriscos convierte el evento
        # en una trampa de citado y devuelve a la persona al workaround que este evento existe para
        # matar. Medido: 0 colisiones de prefijo a 40 chars entre las 131 reglas del Quick
        # Reference, asi que aflojar el enfasis no crea ambiguedad real.
        if pp and plain(t).startswith(pp):
            hits.append(i)
        # La igualdad se mide EXACTA (normalize_text, no plain): asi un cambio que solo toca el
        # enfasis —ponerle negrita al titulo— sigue siendo un cambio y se aplica. Con plain() se
        # leeria como "ya esta corregida" y se perderia en silencio.
        # Una regla RETIRADA o ENRIQUECIDA cuyo texto sin el marcador ni el comentario de
        # disparadores ya es el nuevo tambien cuenta: learning.update conserva los dos (les vuelve a
        # pegar su sufijo), asi que en su replay la linea es `nuevo + marca + disparadores` y sin
        # esto el replay iria a cuarentena (I3).
        if pn and (normalize_text(t) == pn or normalize_text(learning_marks.sin_marca(t)) == pn):
            iguales.append(i)
        candidatas.append(t)

    # ORDEN DELIBERADO, y el matiz importa. Se resuelve PRIMERO por prefijo, que es el ancla que
    # el emisor eligio, y solo si el prefijo no casa NADA se mira si alguna regla ya es el texto
    # nuevo (ese es el replay: la regla ya se reescribio, asi que su prefijo viejo no puede casar).
    #
    # Una version anterior preguntaba la igualdad ANTES, recorriendo toda la region y devolviendo
    # la primera regla igual al destino. Un adversario externo lo rompio: si OTRA regla del mismo
    # fichero ya contenia ese texto, el evento se declaraba replay y la regla que el prefijo
    # senalaba —la que de verdad estaba vencida— se quedaba sin corregir, en silencio. Perder una
    # correccion legitima es exactamente el fallo que este evento existe para cerrar.
    if len(hits) > 1:
        raise Quarantine(
            f"ambiguous: {len(hits)} reglas de {donde} empiezan por '{prefix[:40]}' — alarga el "
            f"prefijo hasta que sea unico, no hay forma segura de saber cual es la buena")
    if hits:
        # La regla que el prefijo senala: si YA es el texto nuevo, no hay nada que hacer.
        return hits[0], hits[0] in iguales
    if iguales:
        # El prefijo no casa nada Y alguna regla ya es el texto nuevo: se trata como replay. Es lo
        # correcto en el caso normal (la regla ya se reescribio, por eso su prefijo viejo no casa),
        # pero NO es una certeza: si otra sesion cambio la regla entre la emision y el compactado,
        # la que coincide podria ser OTRA y la que el emisor queria corregir quedarse sin tocar.
        # Distinguirlos sin un id es imposible —un learning no lo tiene—, asi que no se puede
        # cerrar; lo que si se puede es que no sea MUDO. (Adversario externo, 2a ronda.)
        log(f"WARN learning.update: en {donde} ninguna regla empieza por '{prefix[:40]}', pero una "
            f"ya dice el texto nuevo — se toma como replay y no se escribe nada. Si esperabas "
            f"corregir otra regla, su texto cambio desde que emitiste: vuelve a mirar y reemite.")
        return iguales[0], True                # replay: ya reescrita, el prefijo viejo no casa
    muestra = " | ".join(c[:50] for c in candidatas[:4]) or "(ninguna)"
    raise Quarantine(
        f"no-anchor: ninguna regla de {donde} empieza por '{prefix[:40]}' y ninguna es ya el "
        f"texto nuevo — no se reescribe una regla a ciegas. Las que hay empiezan por: {muestra}")


# Lo que `rewrite_rule` acepta como "regla de una linea" es una LISTA BLANCA cuya correccion esta
# comprobada contra un parser CommonMark de referencia, no una heuristica de sangrias. La version
# anterior (b_no_mas_adentro_que_a) resolvia bien la pregunta que se hacia —con que anchura de
# tabulador cambia la respuesta— pero esa no era la pregunta: el adversario externo de la ronda
# acotada mostro una regla dentro de un bloque de codigo reescrita, y un oraculo (markdown-it-py,
# tools/oraculo-rewrite-rule.py tal cual) encontro 133 clases de fallo en documentos de 2 a 4 lineas: sangria de 4 tras una linea en
# blanco (es codigo, no una regla), `2. x` tras un parrafo (es continuacion del parrafo), `- - -`
# (es una raya horizontal), `#t` (no es cabecera), un espacio duro contado como sangria. Sobre los
# learnings de 42 proyectos del autor (corpus privado y vivo, medido el 2026-09-21), la version
# 2.31.0 reescribia MAL 167 de las 24268 reglas que aceptaba.
#
# Asi que no se mide sangria en absoluto: solo se reescribe una regla que empieza en la columna 0,
# en un contexto donde CommonMark no deja otra lectura. Lo demas se niega con su motivo. Cuesta el
# 27% de las reglas de ese corpus (0% en este repo) y cero reescrituras malas contra el oraculo:
# en el corpus y en 985849 documentos generados (N3=500000 N4=400000 SEED=19).

REGLA_PLANA = re.compile(r"^(?:([-*])|\d{1,9}\.) (?=\S)")   # columna 0, marcador ASCII + espacio
RAYA = re.compile(r"^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$")  # `- - -` es raya horizontal, no item
ATX = re.compile(r"^#{1,6}(?:[ \t]|$)")                     # `#t` NO es cabecera
# Una valla solo abre bloque al principio de la linea, tras sangria, `>` o marcadores de lista
# (CommonMark 4.5); a mitad de una fila de tabla o de un parrafo es texto (p-f30ff01da5: una fila
# con "````bash)" bloqueaba las 161 reglas del Quick Reference de un proyecto). El HTML, igual que
# antes: `<` tras sangria o `>`.
ABRE_BLOQUE = re.compile(r"^(?:[ \t>]|(?:[-*+]|\d{1,9}[.)])[ \t])*(?:```|~~~)|^[ \t>]*<")
# Codigo en linea (CommonMark 6.1): una tira de n comillas invertidas cerrada por la siguiente tira
# de exactamente n en la misma linea. Lo de dentro no abre bloque. Una tira sin pareja no se toca.
CODIGO_EN_LINEA = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)")


def familia(linea):
    """'-' / '*' / '.' si la linea es un item de lista demostrable en columna 0; None si no."""
    m = REGLA_PLANA.match(linea)
    if not m or RAYA.match(linea):
        return None
    return m.group(1) or "."


def interrumpe_parrafo(linea):
    """Una vineta, o un ordenado que empieza por 1, abre lista aunque siga a un parrafo. `2.` no:
    tras un parrafo es texto de ese parrafo (CommonMark 5.2)."""
    m = REGLA_PLANA.match(linea)
    return bool(m) and (m.group(1) is not None or linea.startswith("1. "))


def en_blanco(linea):
    """En blanco para markdown: solo espacios y tabuladores. Un espacio duro NO deja la linea en
    blanco, y `str.strip()` si lo quitaria."""
    return linea.strip(" \t") == ""


def primer_bloque_abierto(lines):
    """Indice de la primera linea que abre una valla o bloque HTML, o len(lines). Se calcula una
    vez por fichero: `regla_reescribible` solo compara `< i` (por regla seria O(n^2))."""
    for k, x in enumerate(lines):
        if ABRE_BLOQUE.search(CODIGO_EN_LINEA.sub("c", x)):
            return k
    return len(lines)


def regla_reescribible(lines, i, end, primer_bloque=None):
    """None si la linea `i` es, con certeza, un item de lista de UNA linea; si no, el motivo."""
    f = familia(lines[i])
    if not f:
        return "forma"
    # Un item cuyo texto es una valla (`- ````, `- > ~~~`) es un bloque de codigo, no una regla de
    # una linea: reescribirlo cambia la estructura (lo encontro el oraculo con p-f30ff01da5).
    if ABRE_BLOQUE.match(CODIGO_EN_LINEA.sub("c", lines[i])):
        return "forma"
    # Hacia atras: la cadena de items de la misma familia tiene que arrancar en algo que abra lista
    # de verdad (una linea en blanco, una cabecera, el principio, o un item que interrumpe parrafo).
    k = i
    while k >= 0 and familia(lines[k]) == f and not interrumpe_parrafo(lines[k]):
        k -= 1
    if k >= 0 and familia(lines[k]) != f and not (en_blanco(lines[k]) or ATX.match(lines[k])):
        return "anterior"
    # Hacia delante: lo siguiente cierra el item, y tras lineas en blanco nada sangrado lo reabre.
    if i + 1 < end:
        sig = lines[i + 1]
        if not (en_blanco(sig) or ATX.match(sig) or familia(sig) == f):
            return "bloque-multilinea"
    k = i + 1
    while k < len(lines) and en_blanco(lines[k]):
        k += 1
    if k > i + 1 and k < len(lines) and lines[k][:1] in (" ", "\t"):
        return "bloque-multilinea"
    # Una valla o un bloque HTML antes, en CUALQUIER parte del fichero, puede contener la regla.
    # Saber si esta cerrado pide emparejar vallas y los siete finales de HTML: eso es un parser, y
    # la decision (del usuario, 2026-09-21) fue negarse antes que escribir otro a medias.
    # El codigo en linea se cambia por una letra, no se borra: asi no acerca un `<` al inicio.
    # Quitarlo nunca esconde una valla: una valla empieza la linea, y un tramo que la contenga
    # empieza con comillas antes que ella o es la propia valla con comillas detras, que
    # CommonMark (4.5) no deja abrir.
    if primer_bloque is None:
        primer_bloque = primer_bloque_abierto(lines[:i])
    if primer_bloque < i:
        return "codigo-antes"
    return None


MOTIVOS_REGLA = {
    "forma": "la regla no empieza en la columna 0 con '- ', '* ' o 'N. ' y texto (tiene sangria, "
             "un espacio que no es ASCII, es una raya horizontal o su texto abre una valla)",
    "anterior": "la regla sigue a un parrafo y su numero no puede interrumpirlo: en markdown es "
                "continuacion de ese parrafo, no un item",
    "bloque-multilinea": "la regla arrastra contenido (una continuacion, una sublista, una tabla, "
                         "un bloque sangrado tras una linea en blanco)",
    "codigo-antes": "hay un bloque de codigo o HTML antes de la regla en el fichero y no se puede "
                    "saber sin un parser si la regla cae dentro",
}


def rewrite_rule(lines, i, end, nuevo, donde):
    """Reescribe la regla de UNA LINEA que empieza en `i`, conservando numero y vineta.

    SOLO reescribe reglas de una linea. Si la regla arrastra cualquier otra cosa —una continuacion,
    una sublista, una tabla, un bloque de codigo— se cuarentena y no se toca el fichero.

    Por que negarse en vez de intentarlo, que es lo que hacian las dos versiones anteriores: "donde
    acaba una regla en markdown" es un problema sin fondo, y dos adversarios seguidos lo demostraron
    con casos distintos. La primera version reescribia solo la primera linea y dejaba las
    continuaciones viejas colgando bajo el texto nuevo. La segunda sustituia el bloque entero
    decidiendo por sangria, y entonces una sublista indentada la cortaba antes de tiempo; corregido
    eso, un bloque de codigo con una linea que empieza por `- ` dentro volvia a cortarlo, dejando la
    valla de cierre huerfana y el markdown roto — EN SILENCIO, porque no se absorbia ninguna linea y
    el aviso no llegaba a dispararse. Cada arreglo cerraba un caso y abria el siguiente.

    Lo que cierra el problema no es un parser mejor, es el alcance. En ESTE repo, 0 de 247 reglas
    de `memory/learnings/` tienen lineas de continuacion y las 131 del Quick Reference tampoco. Esa
    cifra era de un solo corpus y se uso como si valiera para todos: en los learnings de 42
    proyectos del mismo usuario (2026-09-21) hay continuaciones, sublistas y bloques de codigo, y la
    heuristica de sangrias reescribia mal 167 reglas. Por eso la negativa ya no se decide por
    sangria sino con `regla_reescribible` (ver el comentario sobre ella): el peor resultado posible
    sigue siendo "no lo toco y te digo por que", nunca "te corrompo el fichero sin avisar".

    Que quede claro lo que esto NO afirma: **no es que delimitar un bloque de markdown sea
    imposible**. Con un parser de markdown de verdad se puede, y si algun dia hace falta, ese es el
    camino — no otra heuristica. Se valoro vendorizar uno (2026-09-21) y se descarto por ahora: seria
    la primera dependencia externa del plugin. Si el 27% de negativas pesa en el uso real, la
    decision se revisa con esa dependencia, no reabriendo esta funcion.

    El numero es la identidad publica de un learning: las reglas se citan por numero en fichas de
    sesion, en comentarios del codigo y en los propios learnings (37 citas en `plugins/`, 118
    contando `memory/`; el comando exacto esta en la cabecera de test-learning-update.sh — la
    cifra viaja con su corpus porque una sin el no se pudo reproducir). Renumerar rompe esas citas,
    exactamente el mismo dano que renombrar el `_id:` de un pendiente.

    La VINETA se conserva tal cual (`-` o `*`): `rule_text` acepta las dos y reconstruir siempre
    con `-` reescribia el estilo de un fichero ajeno sin que nadie lo hubiera pedido.
    """
    motivo = regla_reescribible(lines, i, end)
    if motivo:
        raise Quarantine(
            f"{motivo}: en {donde}, {MOTIVOS_REGLA[motivo]}. learning.update solo reescribe una "
            f"regla cuando markdown no deja otra lectura. Para cambiar un trozo de su primera "
            f"linea usa learning.patch --viejo/--nuevo; para retirarla, learning.retire (marca "
            f"solo la primera linea).")
    s = lines[i]                               # columna 0 garantizada: no hay sangria que conservar
    m = re.match(r"^(\d+)\.\s", s)
    cabeza = f"{m.group(1)}. " if m else f"{s[0]} "
    lines[i] = f"{cabeza}{nuevo}"


# --- Primera linea (2.69.0): learning.patch y la marca de learning.retire en reglas bloqueadas ------
#
# rewrite_rule se niega cuando no puede demostrar que la regla es UNA linea (MOTIVOS_REGLA), y en los
# learnings de 25 proyectos del mismo usuario (2026-10-28) eso eran 2419 de 9183 reglas numeradas:
# anterior 923, codigo-antes 965, bloque-multilinea 531. Para ellas no habia via por el journal.
#
# Lo que sigue no necesita saber donde acaba la regla, porque no cambia la estructura de BLOQUES
# (listas, parrafos, codigo, HTML); el formato en linea, como `codigo` en pareja, si puede cambiar. Toca solo
# TEXTO dentro de la primera linea, detras del numero o la vineta, y comprueba despues que la linea
# sigue diciendo lo mismo a sus lectores (numero, familia, marca de retirada, comentarios de
# disparadores y de enlace, comillas invertidas sueltas). El peor caso aceptado: si la regla cae
# dentro de un bloque de codigo, se cambia texto de ese bloque, que sigue siendo el mismo bloque.
# Lo que se rechaza es el caso que rompe el fichero: un salto de linea, una valla, un comentario
# HTML o el simbolo de la marca dentro del trozo. Un parser de markdown (vendorizado) queda para
# cuando esto no baste (decision del usuario, 2026-10-28, d488).

PROHIBIDO_EN_TROZO = ("\n", "\r", "```", "~~~", "<!--", "-->", "⊘")
# Lo que, al principio del texto de un item, abre otro bloque DENTRO de el (CommonMark 5.2: el
# contenido del item se lee como bloques): cita, cabecera, sublista, raya, HTML, valla.
ABRE_BLOQUE_AL_INICIO = re.compile(
    r"^(?:>|#{1,6}(?:[ \t]|$)|[-*+](?:[ \t]|$)|\d{1,9}[.)](?:[ \t]|$)|<|`{3}|~{3}"
    r"|(?:[-*_][ \t]*){3,}$)")


def problema_trozo(s, que):
    """Texto del problema de un trozo de learning.patch (o de la nota de una marca), o None."""
    if not isinstance(s, str):
        return f"{que} no es texto"
    malo = next((x for x in PROHIBIDO_EN_TROZO if x in s), None)
    if malo is not None:
        return (f"{que} lleva {malo!r}: un salto de linea, una valla, un comentario HTML o la marca "
                f"de retirada cambian la estructura del fichero, no solo su texto")
    return None


# El marcador que imprime migrar-tier2 en su orden de enlace (`[[learnings/<topic>]]`, 2.78.0): si
# la orden se corre sin cambiar `<topic>`, el indice queda con un enlace roto (p-ea6b380abe). Se
# mira solo en 'nuevo': un 'viejo' con el marcador es justo lo que arregla un enlace ya roto.
MARCADOR_TOPIC = "[[learnings/<topic>"


def problema_nuevo(s, que):
    """Texto del problema de un 'nuevo' de learning.patch que trae el marcador sin cambiar, o None."""
    if isinstance(s, str) and MARCADOR_TOPIC in s:
        return (f"{que} lleva '[[learnings/<topic>]]' sin cambiar: pon el topic de verdad (el "
                f"nombre de learnings/<topic>.md), o el indice queda con un enlace roto")
    return None


def sueltas(texto):
    """Rachas de comillas invertidas que no cierran ningun code span (learning_marks.code_spans)."""
    spans = learning_marks.code_spans(texto)
    return sum(1 for m in re.finditer(r"`+", texto) if not any(a <= m.start() < b for a, b in spans))


def cuerpo_regla(t):
    """Lo que la regla DICE: su texto sin la marca de enlace del Quick Reference, la marca de
    retirada ni el comentario de disparadores. Es un prefijo de `t` (las tres funciones cortan)."""
    return learning_marks.sin_marca(learning_marks.sin_regla_qr(t))


def con_texto(linea, t_nuevo):
    """La linea con su texto de regla (rule_text) cambiado por `t_nuevo`, sin tocar la sangria, el
    numero o la vineta, ni el espacio del final."""
    s = linea.strip()
    _n, t = rule_text(linea)
    ini = (len(linea) - len(linea.lstrip())) + (len(s) - len(t))
    return linea[:ini] + t_nuevo + linea[ini + len(t):]


def comprobar_primera_linea(vieja, nueva, donde, retira):
    """Quarantine si `nueva` cambia algo mas que el texto de la regla de `vieja`.

    `retira`: la nueva tiene que llevar la marca de retirada y la vieja no. Si no, la marca (o su
    ausencia) tiene que seguir igual."""
    n0, t0 = rule_text(vieja)
    n1, t1 = rule_text(nueva)
    c1 = cuerpo_regla(t1 or "")
    fallo = None
    if t1 is None or n0 != n1 or familia(vieja) != familia(nueva):
        fallo = "el numero o la vineta de la linea cambiarian"
    elif not c1.strip() or c1 != c1.lstrip():
        fallo = "el texto de la regla quedaria vacio o empezaria por un espacio"
    elif ABRE_BLOQUE_AL_INICIO.match(c1) and not ABRE_BLOQUE_AL_INICIO.match(cuerpo_regla(t0 or "")):
        fallo = ("el texto de la regla empezaria por algo que abre otro bloque dentro del item "
                 "(cita, cabecera, sublista, raya, HTML o valla)")
    elif (learning_marks.sufijo_disparadores(t0) != learning_marks.sufijo_disparadores(t1)
          or learning_marks.sufijo_regla_qr(t0) != learning_marks.sufijo_regla_qr(t1)):
        fallo = "el comentario de disparadores o de enlace dejaria de leerse igual"
    elif retira and not (learning_marks.regla_retirada(t1) and not learning_marks.regla_retirada(t0)):
        fallo = "la marca de retirada no se leeria (una comilla invertida la meteria en codigo)"
    elif not retira and learning_marks.sufijo_marca(t0) != learning_marks.sufijo_marca(t1):
        fallo = "la marca de retirada dejaria de leerse igual"
    elif sueltas(t0) != sueltas(t1):
        fallo = "cambia cuantas comillas invertidas quedan sueltas (abriria o cerraria codigo en linea)"
    if fallo:
        raise Quarantine(f"primera-linea: en {donde}, {fallo}. No se escribe nada.")


# learning.patch --seccion (2.78.0, hueco #2 de otra sesion, p-f559de70c1): las secciones legacy de
# _learnings.md ('## <tema>' + vinetas) no tenian evento, y para que migrar-tier2 moviera una linea
# sin enlace hubo que editar el indice a mano y resellar. Estas tres secciones tienen su propia via
# o no llevan reglas: el titulo que EMPIECE por una de ellas se rechaza (section_bounds las busca
# por prefijo, asi que '## Quick Reference (top)' tambien es el Quick Reference).
SECCIONES_SIN_PARCHE = (("quick reference", "es el Quick Reference: va con --quickref-prefix"),
                        ("topic files", "es la tabla de topics, no lleva lineas de regla"),
                        ("related", "solo lleva enlaces, no reglas"))


def titulo_seccion(s):
    """El titulo de `seccion` sin el '## ' de delante ni espacios en los bordes."""
    t = s.strip()
    return t[3:].strip() if t.startswith("## ") else t


def problema_seccion(s):
    """Texto del problema de la `seccion` de learning.patch, o None."""
    if not isinstance(s, str) or not titulo_seccion(s):
        return "'seccion' vacia o no es texto"
    t = titulo_seccion(s)
    if "\n" in t or "\r" in t:
        return "'seccion' lleva un salto de linea"
    for pre, por_que in SECCIONES_SIN_PARCHE:
        if t.lower().startswith(pre):
            return f"la seccion '## {t}' {por_que}"
    return None


def seccion_indice(lines, seccion):
    """(start, end) de la seccion '## <seccion>' de _learnings.md: start = su cabecera, end = la
    siguiente '## ' (o len). El titulo casa ENTERO (sin mayusculas): '## Despliegue' no es
    '## Despliegue avanzado'. Dos cabeceras con el mismo titulo = ambiguous; ninguna = no-anchor."""
    t = titulo_seccion(seccion)
    heads = [i for i, l in enumerate(lines)
             if l.startswith("## ") and l[3:].strip().lower() == t.lower()]
    if not heads:
        raise Quarantine(f"no-anchor: no hay '## {t}' en _learnings.md")
    if len(heads) > 1:
        raise Quarantine(f"ambiguous: {len(heads)} secciones '## {t}' en _learnings.md — no se sabe "
                         f"cual; renombra una o junta las dos antes de parchear")
    s = heads[0]
    e = next((j for j in range(s + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
    return s, e


def localizar_parche(lines, start, end, prefix, viejo, nuevo, donde):
    """(indice, ya_aplicado) de la regla de learning.patch en lines[start:end].

    El ancla es el prefijo del texto de HOY (como learning.update). Antes del guardian se mira si el
    parche ya esta (replay, I3): el texto tiene `nuevo` una vez y `viejo` solo dentro de el. Para que
    las dos lecturas no se confundan, el emisor y validate exigen que `nuevo` no este dentro de
    `viejo`, y aqui se exige que antes de aplicar el texto no tenga `nuevo`."""
    pp = plain(prefix)
    hits, ya = [], []
    for i in range(start, end):
        _n, t = rule_text(lines[i])
        if not t:
            continue
        c = cuerpo_regla(t)
        aplicado = c.count(nuevo) == 1 and c.count(viejo) == nuevo.count(viejo)
        if plain(c).startswith(pp):
            hits.append((i, aplicado))
        elif aplicado and plain(c.replace(nuevo, viejo, 1)).startswith(pp):
            ya.append(i)                       # el parche cambio el propio prefijo: replay
    if len(hits) > 1:
        raise Quarantine(f"ambiguous: {len(hits)} reglas de {donde} empiezan por '{prefix[:40]}' — "
                         f"alarga el prefijo hasta que sea unico")
    if hits:
        i, aplicado = hits[0]
        if aplicado:
            return i, True
        c = cuerpo_regla(rule_text(lines[i])[1])
        if c.count(viejo) != 1 or c.count(nuevo) != 0:
            raise Quarantine(
                f"no-anchor: en {donde}, la regla que empieza por '{prefix[:40]}' tiene {c.count(viejo)} "
                f"veces el trozo viejo y {c.count(nuevo)} el nuevo en su primera linea; learning.patch "
                f"necesita el viejo UNA vez y el nuevo ninguna. Alarga el trozo con texto vecino")
        return i, False
    if len(ya) == 1:
        log(f"replay learning.patch: en {donde} la regla ya tiene el trozo nuevo — no se escribe nada")
        return ya[0], True
    raise Quarantine(f"no-anchor: ninguna regla de {donde} empieza por '{prefix[:40]}'"
                     + (f" ({len(ya)} ya tienen el trozo nuevo: no se sabe cual)" if ya else ""))


def apply_learning_patch(mem, p):
    """Cambia el trozo literal `viejo` por `nuevo` en la primera linea de UNA regla (2.69.0).

    Con `match_prefix`, en learnings/<topic>.md; con `quickref_prefix`, en el '## Quick Reference'
    de _learnings.md; con `seccion` + `match_prefix` (2.78.0), en otra seccion '## <titulo>' de
    _learnings.md (las legacy de vinetas). Ver el comentario de PROHIBIDO_EN_TROZO."""
    viejo, nuevo = p["viejo"], p["nuevo"]
    if p.get("quickref_prefix"):
        if not os.path.isfile(os.path.join(mem, "_learnings.md")):
            raise Quarantine("no-index: _learnings.md no existe")
        path = ruta_qr(mem)                    # partida: _learnings/quick-reference.md
        lines = read_lines(path)
        sec = section_bounds(lines, "## Quick Reference")
        if not sec:
            raise Quarantine(f"no-anchor: falta '## Quick Reference' en {rel_mem(mem, path)}")
        start, end = sec
        prefix, donde = p["quickref_prefix"], "'## Quick Reference'"
    elif p.get("seccion"):
        path = os.path.join(mem, "_learnings.md")
        if not os.path.isfile(path):
            raise Quarantine("no-index: _learnings.md no existe")
        lines = read_lines(path)
        start, end = seccion_indice(lines, p["seccion"])
        prefix, donde = p["match_prefix"], f"'## {titulo_seccion(p['seccion'])}'"
    else:
        topic = check_slug(p["topic"], "topic")
        path = os.path.join(mem, "learnings", topic + ".md")
        donde = f"learnings/{topic}.md"
        if not os.path.isfile(path):
            raise Quarantine(f"no-anchor: {donde} no existe — learning.patch corrige una regla ya escrita")
        lines = read_lines(path)
        start, end = body_region(lines)
        prefix = p["match_prefix"]
    i, ya = localizar_parche(lines, start, end, normalize_text(prefix), viejo, nuevo, donde)
    if ya:
        return False
    _n, t = rule_text(lines[i])
    c = cuerpo_regla(t)
    nueva = con_texto(lines[i], c.replace(viejo, nuevo, 1) + t[len(c):])
    comprobar_primera_linea(lines[i], nueva, donde, retira=False)
    lines[i] = nueva
    bump_updated(lines)
    atomic_write(path, lines)
    return True


def find_topic_row(lines, topic):
    """Fila de '## Topic Files' cuya CELDA DE FICHERO es `[[learnings/<topic>]]`.

    No usa `find_row_anywhere`: ese hace `search` sobre la fila ENTERA, asi que una fila cuya
    columna "When to consult" citara `[[learnings/otro-tema]]` se llevaria el update y reescribiria
    el titulo del tema equivocado. Al insertar (apply_learning_add) eso solo producia un duplicado;
    al REESCRIBIR corrompe una fila ajena, que es otra cosa. Se ancla a la celda. Hallazgo aportado
    por una sesion par que medio el mismo defecto en el otro arbol.
    """
    key = link_re("learnings/", topic)
    for _sec, hdr, _sep, rows in find_tables(lines):
        if len(split_cells(lines[hdr])) != 3:
            continue
        for i in rows:
            cells = pad(split_cells(lines[i]), 3)
            if key.search(cells[1]):
                return i
    return None


def validar_disparadores(p, tipo):
    """'disparadores' (F4), si viene, es una cadena valida; y el texto no trae ya un comentario de
    disparadores pegado (iria detras del marcador de retirada y nadie lo leeria como tal)."""
    d = p.get("disparadores")
    if d not in (None, ""):
        malos = learning_marks.problemas_disparadores(d) if isinstance(d, str) else ["no es texto"]
        if malos:
            raise Quarantine(f"malformed: {tipo} con 'disparadores' invalidos: {'; '.join(malos)}")
    if p.get("text") and learning_marks.sufijo_disparadores(str(p["text"])):
        raise Quarantine(f"malformed: {tipo} con un comentario de disparadores dentro de 'text' — "
                         f"van en 'disparadores' (--disparadores), no pegados al texto")


def apply_learning_update(mem, p):
    """Corrige una regla YA escrita en cualquiera de las tres superficies de un learning.

    Un learning vive en tres sitios y los tres envejecen: el bullet del cuerpo de
    learnings/<topic>.md, la fila de resumen de '## Topic Files' y la regla numerada del
    '## Quick Reference'. `learning.add` solo ANADE, asi que hasta ahora corregir una regla vencida
    obligaba a emitir otra NUEVA que dijera "la anterior no vale": el indice quedaba mal Y anotado,
    y el recall devolvia las dos.

    Cada superficie se ancla por separado y se escribe por separado: corregir el cuerpo no obliga a
    tocar el Quick Reference, que suele llevar una version mas corta de la misma regla.
    """
    topic = check_slug(p["topic"], "topic")
    ipath = os.path.join(mem, "_learnings.md")
    if not os.path.isfile(ipath):
        raise Quarantine("no-index: _learnings.md no existe")
    changed = False

    text = normalize_text(p.get("text") or "")
    disp_nuevo = p.get("disparadores") or ""
    sin_disp = p.get("sin_disparadores") is True
    if text or disp_nuevo or sin_disp:
        tpath = os.path.join(mem, "learnings", topic + ".md")
        if not os.path.isfile(tpath):
            raise Quarantine(f"no-anchor: learnings/{topic}.md no existe — learning.update corrige "
                             f"una regla ya escrita, no la crea (para eso esta learning.add)")
        lines = read_lines(tpath)
        start, related = body_region(lines)
        i, _ya = find_rule_anchored(lines, start, related,
                                    normalize_text(p.get("match_prefix") or ""), text,
                                    f"learnings/{topic}.md")
        _n, viejo = rule_text(lines[i])
        # La linea final es cuerpo + marcador + disparadores, y cada parte se conserva si el evento
        # no trae otra:
        #  - sin --text (2.48.0, F4: enriquecer una regla vieja) el cuerpo es el de hoy;
        #  - corregir el texto de una regla retirada no la resucita: si el texto nuevo no trae el
        #    marcador, se le vuelve a pegar el que tenia (2.45.0). Resucitarla seria otra decision,
        #    y no se toma en silencio dentro de una correccion de redaccion;
        #  - corregir el texto no tira los disparadores (F4, paso 2): se conservan si no llegan otros;
        #    `sin_disparadores` (2.60.2) es la unica forma de quitarlos.
        # Se compara la linea entera: un replay (o un update que no cambia nada) no escribe.
        cuerpo = text or learning_marks.sin_marca(viejo)
        marca = "" if (text and learning_marks.regla_retirada(text)) else learning_marks.sufijo_marca(viejo)
        if sin_disp:
            coment = ""
        elif disp_nuevo:
            coment = learning_marks.comentario_disparadores(disp_nuevo)
        else:
            coment = learning_marks.sufijo_disparadores(viejo)
        final = cuerpo + marca + coment
        if normalize_text(final) != normalize_text(viejo):
            rewrite_rule(lines, i, related, final, f"learnings/{topic}.md")
            bump_updated(lines)
            atomic_write(tpath, lines)
            changed = True

    q = normalize_text(p.get("quickref") or "")
    qregla = (p.get("quickref_regla") or "").strip()
    qpath = ruta_qr(mem)                       # partida: _learnings/quick-reference.md
    if q or qregla:
        ilines = read_lines(qpath)
        sec = section_bounds(ilines, "## Quick Reference")
        if not sec:
            raise Quarantine(f"no-anchor: falta '## Quick Reference' en {rel_mem(mem, qpath)}")
        s0, s1 = sec
        if qregla:
            comprobar_regla_qr(mem, qregla)
        i, _ya = find_rule_anchored(ilines, s0, s1,
                                    normalize_text(p.get("quickref_prefix") or ""), q,
                                    "'## Quick Reference'")
        # Como en el topic file: la linea es texto + marca de enlace, y cada parte se conserva si
        # el evento no trae otra (sin esto, corregir el texto borraba la marca; medido 2026-10-06).
        _n, viejo = rule_text(ilines[i])
        cuerpo = q or learning_marks.sin_regla_qr(viejo)
        marca = (learning_marks.comentario_regla_qr(qregla) if qregla
                 else learning_marks.sufijo_regla_qr(viejo))
        final = cuerpo + marca
        if normalize_text(final) != normalize_text(viejo):
            rewrite_rule(ilines, i, s1, final, "'## Quick Reference'")
            bump_updated(ilines)
            atomic_write(qpath, ilines)
            changed = True

    title = normalize_text(p.get("title") or "")
    when = p.get("when") or ""
    if title or when:
        tfpath = ruta_topics(mem)              # partida: _learnings/topics.md
        ilines = read_lines(tfpath)
        hit = find_topic_row(ilines, topic)
        if hit is None:
            raise Quarantine(f"no-anchor: no hay fila de [[learnings/{topic}]] en '## Topic Files' "
                             f"de {rel_mem(mem, tfpath)}")
        cells = pad(split_cells(ilines[hit]), 3)
        new = list(cells)
        if title:
            new[0] = title
        if when:
            new[2] = when
        if new != cells:
            ilines[hit] = join_cells(new)
            bump_updated(ilines)
            atomic_write(tfpath, ilines)
            changed = True

    lv = p.get("last_verified") or ""
    if lv:
        if set_last_verified(mem, topic, lv):
            changed = True

    return changed


def comprobar_regla_qr(mem, v):
    """Quarantine si la marca `v` no apunta a algo que exista HOY: `<topic>#<N>` exige una sola
    regla numerada N viva en el topic; `<topic>`, el topic file; `ninguna` siempre vale."""
    if v == "ninguna":
        return
    topic, _, n = v.partition("#")
    tpath = os.path.join(mem, "learnings", topic + ".md")
    if not os.path.isfile(tpath):
        raise Quarantine(f"no-anchor: quickref_regla {v!r}: learnings/{topic}.md no existe")
    if not n:
        return
    lines = read_lines(tpath)
    start, related = body_region(lines)
    hits = reglas_numero(lines, start, related, int(n))
    if len(hits) != 1:
        raise Quarantine(f"{'no-anchor' if not hits else 'ambiguous'}: quickref_regla {v!r}: hay "
                         f"{len(hits)} reglas #{n} en learnings/{topic}.md — el enlace necesita una")
    if learning_marks.regla_retirada(rule_text(lines[hits[0]])[1]):
        raise Quarantine(f"no-anchor: quickref_regla {v!r}: la regla #{n} esta retirada — el Quick "
                         f"Reference es verdad vigente; enlaza la que la reemplaza o quita la linea")


def set_last_verified(mem, topic, lv):
    """`last_verified: <lv>` en el frontmatter de learnings/<topic>.md (F6, 2.50.0).

    Es lo que /audit-3t lee para la frescura y lo que /consolidate-3t Step 4 refresca. Hasta 2.49.0
    era una edicion directa, la unica de /consolidate-3t fuera del journal. Solo AVANZA: una fecha
    igual o anterior a la que ya tiene no escribe, asi que un replay (o un evento viejo que llega
    tarde) no la hace retroceder. Sin frontmatter no se inventa uno: cuarentena con motivo.
    La fecha llega validada (forma y calendario) por el validador de learning.update: una sola
    capa, para que su mutacion no quede tapada por una segunda."""
    tpath = os.path.join(mem, "learnings", topic + ".md")
    if not os.path.isfile(tpath):
        raise Quarantine(f"no-anchor: learnings/{topic}.md no existe")
    lines = read_lines(tpath)
    if not lines or lines[0].strip() != "---":
        raise Quarantine(f"no-anchor: learnings/{topic}.md no tiene frontmatter (--- en la linea 1)")
    fin = next((i for i in range(1, min(len(lines), 40)) if lines[i].strip() == "---"), None)
    if fin is None:
        raise Quarantine(f"no-anchor: el frontmatter de learnings/{topic}.md no se cierra")
    for i in range(1, fin):
        m = re.match(r"^last_verified:\s*(.*?)\s*$", lines[i])
        if m:
            viejo = m.group(1).strip().strip("'\"")
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", viejo) and viejo >= lv:
                return False
            lines[i] = f"last_verified: {lv}"
            break
    else:
        lines.insert(fin, f"last_verified: {lv}")
    bump_updated(lines)
    atomic_write(tpath, lines)
    return True


def apply_learning_retire(mem, p):
    """Retira una regla: le anade el marcador al final de SU linea y conserva el numero (2.45.0).

    Retirar no es borrar (I1): las reglas se citan por numero, y la linea vieja explica por que se
    creyo lo que se creyo. Lo que cambia es que ningun lector la sirve como vigente: el recall
    (build-recall-index.py) la salta, y con --quickref-prefix su linea del Quick Reference se QUITA
    — el Quick Reference es "verdad vigente", session-start.sh lo cuenta y rule-reinject-nudge.sh lo
    reinyecta, asi que dejarla marcada seguiria inyectandola. El resto no se renumera.

    Todo se comprueba antes de escribir (prefijo, --por, la linea del Quick Reference), asi que una
    cuarentena no deja el topic marcado con el Quick Reference sin tocar.
    """
    topic = check_slug(p["topic"], "topic")
    donde = f"learnings/{topic}.md"
    tpath = os.path.join(mem, "learnings", topic + ".md")
    if not os.path.isfile(tpath):
        raise Quarantine(f"no-anchor: {donde} no existe — learning.retire marca una regla ya escrita")
    ipath = os.path.join(mem, "_learnings.md")
    lines = read_lines(tpath)
    start, related = body_region(lines)
    numero = p.get("numero")                   # el emisor lo lee al emitir; None si no pudo
    try:
        i, _ = find_rule_anchored(lines, start, related, normalize_text(p.get("match_prefix") or ""),
                                  "", donde)
    except Quarantine:
        # Replay de un retire cuya regla cambio de texto despues (un learning.update posterior):
        # el prefijo de entonces ya no casa, pero la regla #numero existe y YA esta retirada. Sin
        # el numero no se puede distinguir de "el prefijo esta mal", y eso si va a cuarentena.
        h = reglas_numero(lines, start, related, numero) if numero else []
        if len(h) == 1 and learning_marks.regla_retirada(rule_text(lines[h[0]])[1]):
            log(f"replay learning.retire: {donde} #{numero} ya esta retirada; su texto cambio "
                f"despues y el prefijo del evento ya no casa — no se escribe nada")
            return False
        raise
    n, t = rule_text(lines[i])
    if numero and n is not None and n != numero:
        raise Quarantine(f"no-anchor: en {donde} el prefijo senala la regla #{n}, pero al emitir "
                         f"senalaba la #{numero} — otra regla empieza hoy igual; alarga el prefijo "
                         f"y reemite")
    ya = learning_marks.regla_retirada(t)
    por = p.get("por")
    por_prefijo = normalize_text(p.get("por_prefijo") or "")
    ref = ""
    nuevo = None
    if not ya:
        if por:
            comprobar_por(lines, start, related, por, n, donde)
        elif por_prefijo:
            # 2.91.0: la regla que queda, por el inicio de su texto. Si es numerada y su numero es
            # unico, la marca dice `por #N` como con --por (y retirada_por la lee); si es vineta, o
            # su numero se repite en el topic, la marca nombra el prefijo.
            j, nj = comprobar_por_prefijo(lines, start, related, por_prefijo, i, donde)
            if nj is not None and len(reglas_numero(lines, start, related, nj)) == 1:
                por = nj
            else:
                ref = ref_por_prefijo(por_prefijo)
        nuevo = learning_marks.con_marca(t, learning_marks.marca_canonica(
            p.get("fecha") or date.today().isoformat(), p["motivo"], por, p.get("nota") or "",
            ref=ref))
        # 2.69.0: una regla que rewrite_rule no puede reescribir se marca igual, solo en su PRIMERA
        # linea y con las guardias de learning.patch (ver PROHIBIDO_EN_TROZO). Hasta 2.67 iba a
        # cuarentena y la persona tenia que marcarla a mano. Se comprueba antes de escribir nada.
        bloqueo = regla_reescribible(lines, i, related)
        if bloqueo:
            mal = problema_trozo(p.get("nota") or "", "la nota")
            if mal:
                raise Quarantine(f"primera-linea: en {donde}, {mal}. No se escribe nada.")
            linea_marcada = con_texto(lines[i], nuevo)
            comprobar_primera_linea(lines[i], linea_marcada, donde, retira=True)
    qp = normalize_text(p.get("quickref_prefix") or "")
    quitar = None
    ilines = None
    qpath = ruta_qr(mem)                       # partida: _learnings/quick-reference.md
    if qp:
        if not os.path.isfile(ipath):
            raise Quarantine("no-index: _learnings.md no existe")
        ilines = read_lines(qpath)
        quitar = quickref_a_quitar(ilines, qp, ya, rel_mem(mem, qpath))
    changed = False
    if nuevo is not None:
        if bloqueo:
            lines[i] = linea_marcada
            log(f"learning.retire: {donde} #{n} marcada solo en su primera linea ({bloqueo})")
        else:
            rewrite_rule(lines, i, related, nuevo, donde)
        bump_updated(lines)
        atomic_write(tpath, lines)
        changed = True
    if quitar:
        del ilines[quitar[2]]
        bump_updated(ilines)
        atomic_write(qpath, ilines)
        changed = True
    return changed


PARENT_ANNOTATION_RE = re.compile(r"\(fase de plan-([A-Za-z0-9._-]+)\)")


# Wikilink canonico de un plan en la celda 0: la forma que escribe el journal (`\|`) y la de a mano
# (`|`). Una fila asi tiene dueno; find_plan_rows la encuentra por su slug. El slug tiene los
# caracteres y el largo (1-121) de SLUG_RE, y va pegado al cierre como en link_re: un enlace que
# find_plan_rows nunca encontraria (`[[plans/plan-x \|T]]` con espacio, o un slug de 130
# caracteres) tampoco cuenta como dueno (rondas 3 y 4 de adversario).
PLAN_OWNER_RE = re.compile(r"\[\[plans/plan-[A-Za-z0-9][A-Za-z0-9._-]{0,120}(?:\\\||\||\]\])")


def celda_inline(cell):
    """True si la celda Plan es de un plan inline: termina en `(inline)` y NO lleva ningun
    wikilink (`[[`). Es la forma exacta que escribe el journal (`<titulo> (inline)`). Una celda
    mixta (`[[plans/plan-x\\|T]] (inline)`, escrita a mano) es de plan-x. Un solo criterio para
    tomar una fila por titulo, para el guardian de --parent y para reescribir el titulo: con
    criterios distintos, la fila propia mixta perdia su enlace al cambiar de titulo (ronda 6 de
    adversario).

    Cualquier `[[`, no solo el wikilink canonico (PLAN_OWNER_RE): una celda mixta con el enlace en
    otra forma (`[[Plans/plan-x\\|T]] (inline)`) pasaba por inline sin dueno y --promote o un
    upsert --inline se la quitaban a plan-x (ronda 1 de adversario de bd440b2). Esa celda no tiene
    dueno demostrable y va a cuarentena titulo-ambiguo. Coste aceptado: un plan inline cuyo
    titulo lleve `[[` ya no se encuentra por titulo (tambien cuarentena, nunca una escritura
    ajena)."""
    return cell.rstrip().endswith("(inline)") and "[[" not in cell


def plan_sin_archivo(mem, slug):
    """True si no existe NADA en plans/plan-<slug>.md: el plan es (o puede ser) un --inline y
    puede usar el fallback por titulo. Cualquier entrada con ese nombre (tambien un directorio)
    lo bloquea: con isfile, un directorio abria el fallback por titulo de upsert y reopen sobre la
    fila (inline) de otro plan (ronda 2 de adversario de bd440b2). lexists y no exists: un
    enlace simbolico roto tambien es una entrada con ese nombre, y exists lo daba por ausente
    (ronda 3). Ver plan_con_archivo."""
    return not os.path.lexists(os.path.join(mem, "plans", f"plan-{slug}.md"))


def plan_con_archivo(mem, slug):
    """True si plans/plan-<slug>.md es un archivo regular: lo que --promote exige. Un directorio
    con ese nombre no es el archivo del plan (ronda 1 de adversario de bd440b2). No es el negado
    de plan_sin_archivo: un directorio no cumple ninguna de las dos, y las dos salidas van a
    cuarentena."""
    return os.path.isfile(os.path.join(mem, "plans", f"plan-{slug}.md"))


def status_frontmatter_plan(mem, slug):
    """Primer token (en minusculas) de `status:` en el frontmatter de plans/plan-<slug>.md, o "".

    Solo un archivo regular con `---` en la primera linea y su cierre en las 40 siguientes; sin
    eso, o si no se puede leer, "". Lo usa el guardian de la fila podada de apply_plan_upsert."""
    if not plan_con_archivo(mem, slug):
        return ""
    try:
        lines = read_lines(os.path.join(mem, "plans", f"plan-{slug}.md"))
    except (OSError, UnicodeDecodeError):
        return ""
    if not lines or lines[0].strip() != "---":
        return ""
    fin = next((i for i in range(1, min(len(lines), 40)) if lines[i].strip() == "---"), None)
    if fin is None:
        return ""
    for i in range(1, fin):
        m = re.match(r"^status:\s*(.*?)\s*$", lines[i])
        if m:
            v = m.group(1).strip().strip("'\"").lower().split()
            return v[0] if v else ""
    return ""


def inline_title_row(lines, rows, tplain):
    """La fila `(inline)` de `rows` cuyo titulo plano es `tplain`, o None. Es el fallback por
    titulo de plan.upsert y plan.reopen cuando find_plan_rows no encuentra el wikilink del slug.

    SOLO filas `(inline)`, la unica forma sin dueno que escribe el journal. Mas estricto que
    find_research_row, que acepta cualquier fila sin enlace de research. Antes casaba cualquier fila con ese titulo, y un plan.upsert sin fila propia
    le cambiaba el enlace a la fila de OTRO plan titulado igual: ese plan perdia su fila en silencio
    (p-e79c16c7e0). Filtrar solo las filas con `[[plans/` no bastaba (ronda 1 de adversario): un
    enlace escrito a mano en otra forma (`[[Plans/`, `[[ plans/`) o una fila legacy sin enlace
    pueden ser de otro plan. Una fila asi ya no casa por titulo: apply_plan_upsert la manda a
    cuarentena (titulo-ambiguo).

    Los llamantes solo lo usan si no existe nada llamado plans/plan-<slug>.md (plan_sin_archivo),
    traiga el evento --inline o no: un --inline con archivo va a cuarentena inline-con-archivo
    (ronda 4 de adversario de bd440b2). Un plan con archivo que choca con una fila `(inline)` puede ser ese plan
    ya promovido o uno ajeno con el mismo titulo; no se sabe (ronda 3 de adversario). Para
    promoverla, el evento lo afirma con --promote: ver promote_inline_row.

    Una celda con wikilink canonico Y terminada en `(inline)` (escrita a mano) tiene dueno: no se
    toma por titulo (ronda 5 de adversario). Ver celda_inline.

    Limite: una fila `(inline)` solo guarda su titulo. Dos planes inline con el mismo titulo son
    indistinguibles, y el primero en el indice gana."""
    return next((i for i in rows
                 if celda_inline(split_cells(lines[i])[0])
                 and plain(split_cells(lines[i])[0]) == tplain), None)


def promote_inline_row(mem, slug, lines, rows, tplain, title, ts=0):
    """La fila `(inline)` que `plan.upsert --promote` convierte en `[[plans/plan-<slug>\\|T]]`
    (p-236102b948). Sin --promote no hay promocion: el indice de un plan inline que despues recibe
    plans/plan-<slug>.md es IDENTICO al de un plan con archivo que choca con la fila (inline) de
    OTRO plan del mismo titulo (ronda 3 de adversario de p-e79c16c7e0), porque la fila inline no
    guarda el slug. Ninguna regla separa los dos casos; la identidad la pone el evento.

    El flag solo afirma "la fila (inline) titulada T es mia". Lo que se puede comprobar se
    comprueba, y si falla, cuarentena en vez de adivinar:
    - el plan tiene archivo (sin archivo no hay a que promover; sigue siendo inline);
    - hay UNA sola fila inline (celda_inline) con ese titulo en la tabla canonica. Con dos, son
      indistinguibles (limite de inline_title_row) y tomar la primera puede robar la de otro.
    Una fila enlazada a otro plan nunca es candidata: celda_inline la excluye.

    Cada promocion aplicada se anota en `.journal/reabiertos.log` (clave `promote-<slug>`, ts del
    evento) antes de escribir el indice. Si el plan no tiene fila y su titulo no casa ninguna fila
    inline, un ts ya anotado es un replay: devuelve None y el evento sigue como upsert normal.

    Limite declarado, sin test a proposito: con UNA sola fila (inline) titulada T, nada en el
    indice prueba que sea de este plan y no de otro inline con el mismo titulo. Es la afirmacion
    del emisor, igual que el choque inline-inline de inline_title_row."""
    if not plan_con_archivo(mem, slug):
        raise Quarantine(
            f"sin-archivo: --promote de plan-{slug}, pero no existe plans/plan-{slug}.md — crea el "
            f"archivo del plan antes de promover su fila (inline), o emite sin --promote.")
    cands = [i for i in rows
             if celda_inline(split_cells(lines[i])[0])
             and plain(split_cells(lines[i])[0]) == tplain]
    if not cands and ts and ts in ts_registrados(mem, "promote-" + slug):
        # Replay de una promocion YA aplicada cuya fila se fue despues (la poda de cerrados, o a
        # mano): no hay nada que promover. None = upsert normal del plan con archivo, que es lo que
        # un replay de cualquier otro upsert hace (ronda 1 de adversario de bd440b2: iba a
        # cuarentena sin-fila-inline, y un replay no puede ser cuarentena).
        return None
    if not cands:
        raise Quarantine(
            f"sin-fila-inline: --promote de plan-{slug}, pero _plans-index.md no tiene una fila "
            f"'{title} (inline)' — revisa el titulo (tiene que ser el de la fila inline), o emite "
            f"sin --promote si el plan nunca fue inline.")
    if len(cands) > 1:
        raise Quarantine(
            f"titulo-ambiguo: --promote de plan-{slug}, pero _plans-index.md tiene {len(cands)} "
            f"filas '{title} (inline)' y no se sabe cual es de este plan. Pon a mano "
            f"[[plans/plan-{slug}\\|{title}]] en la celda Plan de la suya y reaplica el evento.")
    return cands[0]


def find_plan_rows(lines, slug):
    """TODOS los indices de fila cuya celda 0 es el wikilink `[[plans/plan-<slug>|...]]`, en
    CUALQUIER tabla del archivo — sin el filtro de ancho de columnas de `find_row_anywhere` (que
    exige que la cabecera declare el mismo ancho que la fila real; un `_plans-index.md` de formato
    mixto, cabecera vieja de 4 columnas con filas nuevas de 6 que escribe el journal, rompe ese
    filtro: es el caso real medido en produccion).

    Hallazgo adversarial de quinta ronda (2026-09-14), causa raiz de las rondas 2-4: el codigo
    tenia TRES definiciones distintas de "la fila de este plan" (la resolucion de `hit` para
    actualizar, esta funcion para existencia, `build_parent_map` para el recorrido), y podian
    discrepar. Repro: un evento sin --parent que no encontraba la fila legacy de un plan (por la
    busqueda angosta de antes) insertaba una fila NUEVA en vez de actualizar la vieja, dejando dos
    filas del mismo plan con `--parent` distinto — `build_parent_map` se quedaba con la que fuera
    ULTIMA en el archivo (sin desemparate), que podia ser la obsoleta, y un ciclo real se escribia
    sin cuarentena caminando la arista vieja. Unificar en una sola funcion, usada por las tres
    operaciones (resolver que fila actualizar, decidir si un padre existe, construir el mapa para
    el guard de ciclos), es lo que cierra la clase entera en vez de otro parche puntual.

    Devuelve una LISTA: mas de un indice es una duplicacion real del indice (dos filas del mismo
    plan), no ambiguedad de busqueda — el llamante decide, normalmente rechazando en vez de
    adivinar cual fila es la buena."""
    key = link_re("plans/plan-", slug)
    out = []
    for i, ln in enumerate(lines):
        if not ln.lstrip().startswith("|"):
            continue
        cells = split_cells(ln)
        if cells and key.search(cells[0]):
            out.append(i)
    return out


def build_parent_map(lines):
    """slug -> parent slug de cada fila de planes que ya trae `(fase de plan-<parent>)`. Lee TODO
    el archivo — un ciclo puede involucrar una fila que vive en una tabla vieja, no solo la
    canonica de `## Plans`.

    Devuelve `(mapa, huerfanos, duplicados)`:
    - `huerfanos`: filas con la anotacion pero sin wikilink reconocible en la celda 0 (ni
      `--inline`, que ya no puede tener `--parent`) — tipicamente un indice de formato viejo o
      tocado a mano. Invisibles para este mapa, el mismo agujero que `--inline`: nunca se vuelven
      llave, asi que un ciclo que pasa por ellas no se detecta.
    - `duplicados`: slugs que aparecen con wikilink en MAS de una fila. Ver `find_plan_rows` — es
      la causa raiz medida de la quinta ronda: sin desempate, este mapa se quedaba con la version
      del slug que fuera ultima en el archivo, y esa fila podia tener un `--parent` obsoleto."""
    m = {}
    orphans = []
    first_seen = {}
    duplicates = set()
    for i, ln in enumerate(lines):
        if not ln.lstrip().startswith("|"):
            continue
        cells = split_cells(ln)
        if len(cells) < 2:
            continue
        # La anotacion se busca en TODA la linea, no solo en cells[1]: el compactor siempre la
        # escribe ahi, pero una fila de un formato viejo (columnas en otro orden) puede traerla
        # en otra posicion, y el patron `(fase de plan-…)` es lo bastante distintivo (solo este
        # mecanismo lo escribe) para no arriesgar un falso positivo buscandolo mas ancho.
        parent_m = PARENT_ANNOTATION_RE.search(ln)
        pm = re.search(r"\[\[plans/plan-([A-Za-z0-9._-]+)(?:\\\|[^\]]*)?\]\]", cells[0])
        if pm:
            s = pm.group(1)
            if s in first_seen:
                duplicates.add(s)
            else:
                first_seen[s] = i
            if parent_m:
                m[s] = parent_m.group(1)
        elif parent_m:
            orphans.append((plain(cells[0]) or cells[0].strip(), parent_m.group(1)))
    return m, orphans, duplicates


def parent_row_exists(lines, parent_slug):
    """True si `plan-<parent_slug>` tiene una fila propia (wikilink en la celda 0) en el indice,
    en cualquier tabla. Ahora es un alias fino de `find_plan_rows` — antes buscaba el wikilink en
    la linea entera (no solo la celda 0), lo que aceptaba un padre cuyo wikilink solo aparecia en
    una celda ajena (p.ej. Sesion) de OTRA fila, sin fila propia. Hallazgo adversarial, quinta
    ronda (secundario): escribia una anotacion apuntando a un plan sin fila real."""
    return bool(find_plan_rows(lines, parent_slug))


def would_cycle(parent_map, slug, new_parent):
    """True si asignar `new_parent` como padre de `slug` cierra un ciclo: significa que
    `new_parent` ya es descendiente de `slug` (subiendo desde `new_parent` se vuelve a llegar a
    `slug`). `seen` corta si el mapa YA trae un ciclo ajeno, para no colgarse verificando este."""
    seen = set()
    cur = new_parent
    while cur is not None:
        if cur == slug:
            return True
        if cur in seen:
            return False
        seen.add(cur)
        cur = parent_map.get(cur)
    return False


# ----------------------------------------------------------------------------- _plans-index.md
def apply_plan_upsert(mem, p):
    slug = check_slug(p["slug"], "slug")
    parent = p.get("parent")
    if parent:
        parent = check_slug(parent, "--parent")
    status = p.get("status")
    path = os.path.join(mem, "_plans-index.md")
    if not os.path.isfile(path):
        raise Quarantine("no-index: _plans-index.md no existe")
    lines = read_lines(path)
    orig = list(lines)
    _, (hdr, sep, rows) = need_table(lines, "## Plans", "_plans-index.md")
    tplain = plain(p["title"])
    # find_plan_rows, no find_row_anywhere: esta ultima exige que la tabla contenedora declare el
    # mismo ancho de columnas que la fila real, y un indice de formato mixto (cabecera vieja de 4
    # columnas, filas nuevas de 6) la deja ciega a una fila legacy que SI existe — el evento
    # entonces insertaba una fila duplicada en vez de actualizar la vieja. Hallazgo adversarial,
    # quinta ronda: esa duplicacion es la causa raiz de un ciclo que se escribio sin cuarentena.
    own_rows = find_plan_rows(lines, slug)
    if len(own_rows) > 1:
        raise Quarantine(
            f"parent-cycle: plan-{slug} tiene {len(own_rows)} filas en _plans-index.md — "
            f"unificalas a mano (misma fila, un solo wikilink) antes de escribir mas eventos "
            f"sobre este plan; con mas de una fila no hay forma segura de saber cual es la buena"
        )
    hit = own_rows[0] if own_rows else None
    # --promote solo cuenta si el plan aun no tiene fila propia: en un replay (ya promovido) el
    # evento es un upsert normal sobre su fila enlazada.
    promoting = hit is None and bool(p.get("promote"))
    if promoting:
        hit = promote_inline_row(mem, slug, lines, rows, tplain, p["title"],
                                 int(p.get("_ts") or 0))
        promoting = hit is not None
    if hit is None:
        # Fallback por titulo plano SOLO en la tabla canonica (no en todo el archivo): es para un
        # plan `--inline` (sin wikilink que buscar), y ampliarlo a cualquier tabla del mismo ancho
        # arriesga enganchar una fila ajena por coincidencia de texto. Ver inline_title_row.
        # Solo un plan SIN archivo usa el fallback, traiga --inline o no. Con --inline bastaba el
        # flag, y un plan con plans/plan-<slug>.md (o un enlace roto con ese nombre) tomaba por
        # titulo la fila (inline) de OTRO plan (ronda 4 de adversario de bd440b2). Un --inline con
        # archivo es contradictorio: la salida es --promote.
        if p.get("inline") and not plan_sin_archivo(mem, slug):
            raise Quarantine(
                f"inline-con-archivo: plan.upsert --inline de plan-{slug}, pero existe "
                f"plans/plan-{slug}.md — un plan con archivo no es inline. Si su fila (inline) "
                f"es de este plan, reemite el evento con --promote en vez de --inline; si no, "
                f"emitelo sin --inline.")
        if plan_sin_archivo(mem, slug):
            hit = inline_title_row(lines, rows, tplain)
        if hit is None:
            # Una fila con este titulo sin el wikilink canonico de un plan (legacy escrita a mano,
            # un enlace en otra forma: `[[Plans/`, `[[ plans/`; o una fila `(inline)` cuando este
            # plan tiene archivo) no se sabe de quien es. Tomarla puede robarsela a otro plan; insertar una fila nueva
            # duplica el plan si era suya (check-active-plans.py lo contaba dos veces y
            # repair-plans-index.py no lo veia — ronda 2 de adversario de p-e79c16c7e0). Ninguna
            # de las dos es segura: cuarentena, y que una persona la arregle.
            dudosas = [i for i in rows
                       if plain(split_cells(lines[i])[0]) == tplain
                       and not PLAN_OWNER_RE.search(split_cells(lines[i])[0])]
            if dudosas:
                raise Quarantine(
                    f"titulo-ambiguo: _plans-index.md tiene una fila titulada '{p['title']}' sin "
                    f"wikilink canonico de plan — no se sabe si es de plan-{slug} o de otro plan. "
                    f"Arreglala a mano: si es de plan-{slug}, ponle "
                    f"[[plans/plan-{slug}\\|<titulo>]] en la celda Plan; si es de otro plan, el "
                    f"enlace de ese plan; si es de un plan inline sin archivo, termina la celda en "
                    f"(inline). Luego reaplica el evento. Si es la fila (inline) de plan-{slug} y "
                    f"el plan ya tiene archivo, basta con reemitir el evento con --promote.")
    # Una fila que se promueve deja de ser inline en este mismo evento: lleva enlace, puede tener
    # --parent y su celda 0 se reescribe con el wikilink.
    is_inline_row = (
        not promoting and celda_inline(split_cells(lines[hit])[0])
        if hit is not None else bool(p.get("inline"))
    )
    if hit is not None and status:
        # Guardianes de reversa (2.37.0, pendiente p-014255373e). Van ANTES de las comprobaciones
        # de --parent a proposito: un replay viejo no es un error, y no debe acabar en cuarentena
        # por un ciclo que el indice de hoy ya no tiene — tiene que ser un noop.
        actual = pad(split_cells(lines[hit]), 2)[1].lower().split()
        actual = actual[0] if actual else ""
        entrante = status.lower().split()[0] if status.split() else ""
        if actual in PLAN_CERRADO and entrante not in PLAN_CERRADO:
            # Hasta aqui la celda se sobreescribia sin mirar: un replay de un `--status active`
            # viejo DES-COMPLETABA un plan cerrado, en silencio (medido: applied=1, completed ->
            # active). research hacia lo contrario —prohibia la reversa con un `return False`
            # mudo— y los dos extremos estaban mal. Ahora: noop CON aviso, y reabrir de verdad es
            # un evento aparte, `plan.reopen`, que deja registro. Se descarta el evento entero, no
            # solo la celda: aplicar sus otras celdas mezclaria un estado viejo con uno nuevo.
            # Cerrado -> cerrado (completed -> superseded) no es retroceso y pasa.
            # Con --promote la fila sigue (inline) y plan.reopen ya no la encuentra (el plan tiene
            # archivo, sin fallback por titulo): el orden es promover con el status cerrado y
            # despues reabrir.
            como = (f"promueve primero con --promote --status {actual} y despues reabre con "
                    f"journal-emit.py --type plan.reopen --slug {slug}") if promoting else \
                f"journal-emit.py --type plan.reopen --slug {slug}"
            log(f"WARN plan.upsert: plan-{slug} esta '{actual}' y el evento lo pasaria a "
                f"'{entrante}' — no se aplica (un replay viejo no reabre un plan cerrado). Para "
                f"reabrirlo a proposito: {como}")
            return False
        if entrante in PLAN_CERRADO and actual not in PLAN_CERRADO:
            # El replay del CIERRE que un `plan.reopen` ya revirtio. Sin esto, reabrir era
            # papel mojado: el siguiente replay del cierre viejo lo volvia a cerrar. Un cierre
            # NUEVO tiene ts posterior al reopen y pasa. Un evento sin ts (escrito a mano, emisor
            # anterior a que existiera el campo) pasa con aviso: el peor caso de no saber el orden
            # es no ganar la proteccion, nunca perder una escritura.
            ts = int(p.get("_ts") or 0)
            reab = reaperturas_plan(mem, slug)
            if reab and not ts:
                log(f"WARN plan.upsert: plan-{slug} se reabrio con plan.reopen y este cierre no "
                    f"trae ts — no se puede saber si es anterior; se aplica")
            elif reab and ts < max(reab):
                log(f"WARN plan.upsert: plan-{slug} se reabrio DESPUES de este cierre — el evento "
                    f"no se reaplica. Si hay que cerrarlo otra vez, emite un plan.upsert nuevo.")
                return False
    if hit is None and status and status.split() and status.lower().split()[0] not in PLAN_CERRADO \
            and ts_registrados(mem, f"poda-plan-{slug}"):
        # Fila podada (p-fb70d4600d): la poda de cerrados ya quito la fila, y el guardian de arriba
        # solo mira filas que existen. El replay de un `--status active` viejo la reinsertaba como
        # active (limite declarado en 2.37.0). Hacen falta las dos cosas: el registro de la poda
        # (la fila existio y la poda la quito; sin el, es el primer registro del plan, aunque su
        # archivo ya diga cerrado porque se creo y cerro en el mismo lote) y el frontmatter en un
        # status de cierre (la salida manual: quien reabre a proposito lo pone en active). Sin
        # registro, sin archivo o sin frontmatter, se inserta como siempre.
        fm = status_frontmatter_plan(mem, slug)
        if fm in PLAN_CERRADO:
            log(f"WARN plan.upsert: plan-{slug} no tiene fila (la poda la quito) y su frontmatter "
                f"dice 'status: {fm}' — el evento lo pasaria a '{status.split()[0]}' y no se "
                f"aplica (un replay viejo no reabre un plan cerrado). Para reabrirlo a proposito: "
                f"pon 'status: active' en plans/plan-{slug}.md y reemite este plan.upsert.")
            return False
    if parent:
        # Defensa en profundidad: journal-emit.py ya rechaza parent==slug antes de emitir el
        # evento, pero compact es el limite de confianza real (un evento a mano puede saltarselo)
        # y es el unico lugar que puede ver la cadena completa de padres ya registrados.
        if parent == slug:
            raise Quarantine(f"parent-cycle: plan-{slug} no puede ser su propio padre")
        if is_inline_row:
            # Hallazgo adversarial (2026-09-14): build_parent_map solo indexa filas con wikilink
            # en la celda 0 (`[[plans/plan-<slug>|...]]`); una fila `--inline` no lo tiene y nunca
            # se vuelve llave del mapa. Si a esa fila SI se le asigna --parent, su anotacion queda
            # "huerfana": nadie puede recorrerla hacia arriba, y un ciclo que pasa por ella (X es
            # hijo del inline, el inline es hijo de Y, Y intenta ser hijo de X) se aplica sin
            # cuarentena porque el recorrido se corta ahi como si el inline no tuviera padre.
            # Se comprueba con is_inline_row (la fila REAL, no solo el flag de este evento) porque
            # un plan ya creado --inline puede recibir --parent en un evento posterior que no
            # repite --inline.
            raise Quarantine(
                f"parent-cycle: plan-{slug} es --inline y no puede tener --parent — su fila no "
                f"lleva wikilink, el guardian de ciclos no puede rastrearla como eslabon"
            )
        if not parent_row_exists(lines, parent):
            # Hallazgo adversarial (2026-09-14): --parent no validaba que el destino existiera.
            # Un slug inventado (o un --inline, que nunca lleva wikilink propio) se aceptaba
            # igual: la anotacion se escribia apuntando a un padre que Step 5 nunca podria abrir
            # para hacer el roll-up. La misma comprobacion excluye a los --inline como destino de
            # --parent, sin necesitar una regla aparte: un --inline nunca tiene este wikilink.
            raise Quarantine(
                f"parent-cycle: plan-{parent} no existe en _plans-index.md con su propio "
                f"wikilink — no puede ser padre (si es --inline, tampoco: una fila inline no "
                f"tiene identidad rastreable para el guardian de ciclos)"
            )
        pmap, orphans, duplicates = build_parent_map(lines)
        if orphans:
            # Filas con anotacion de padre pero sin wikilink reconocible (tipicamente un indice
            # de formato viejo, tocado a mano fuera del journal). Son el mismo agujero que un
            # --inline con --parent, pero de datos preexistentes en vez de un evento de hoy:
            # serian invisibles para would_cycle. Se bloquea CUALQUIER --parent nuevo mientras
            # existan, en vez de intentar adivinar si esta fila en particular esta en el camino
            # — la certeza de que no lo esta requeriria el mismo recorrido que no se puede hacer
            # con una fila sin identidad. Mismo criterio que p-31fb97d648 (no emitir plan.upsert
            # en un indice de columnas mixtas hasta unificarlo): aqui queda mecanico, no en prosa.
            nombres = ", ".join(f"'{o[0]}'->plan-{o[1]}" for o in orphans[:3])
            mas = f" (+{len(orphans) - 3} mas)" if len(orphans) > 3 else ""
            raise Quarantine(
                f"parent-cycle: _plans-index.md tiene fila(s) con anotacion de padre sin "
                f"wikilink propio ({nombres}{mas}) — invisibles para el guardian de ciclos. "
                f"Arreglalas (dales wikilink, o confirma que su padre esta bien) antes de "
                f"asignar mas --parent en este indice."
            )
        if duplicates:
            # Defensa en profundidad, ya cerrado en el origen por `own_rows` de arriba (un evento
            # ya no puede CREAR un duplicado del plan que esta escribiendo) — esto cubre un
            # duplicado PREEXISTENTE de OTRO plan (tipicamente `parent`) que quedo del indice antes
            # de este fix. build_parent_map se queda con la version que sea ultima en el archivo
            # sin desempate: es exactamente la ambiguedad que permitio escribir un ciclo real en
            # la quinta ronda adversarial.
            raise Quarantine(
                f"parent-cycle: _plans-index.md tiene fila(s) duplicadas para: "
                f"{', '.join(sorted(duplicates))} — unificalas antes de asignar mas --parent, "
                f"no hay forma segura de saber cual version de esa fila es la buena"
            )
        if would_cycle(pmap, slug, parent):
            raise Quarantine(
                f"parent-cycle: plan-{parent} ya es descendiente de plan-{slug} — "
                f"asignarlo como padre cerraria un ciclo ({slug} -> {parent} -> ... -> {slug})"
            )
    if status and parent:
        status = f"{status} (fase de plan-{parent})"
    if hit is not None:
        cells = pad(split_cells(lines[hit]), 6)
        new = list(cells)
        for idx, k in ((3, "sesion"), (4, "pendientes"), (5, "learnings")):
            if p.get(k):
                new[idx] = p[k]
        if status and not parent:
            # Este evento no trae --parent: si la fila YA tenia "(fase de plan-X)", se preserva.
            # Sin esto, cerrar un hijo con --status completed (Step 5 no pide reafirmar --parent
            # al cerrar) borraba la anotacion en silencio, y con ella el unico insumo de
            # build_parent_map/would_cycle: un ciclo que el guardian rechazaba con la cadena
            # intacta pasaba sin cuarentena en cuanto un eslabon intermedio cerraba. Hallazgo
            # adversarial (2026-09-14), repro: abuelo<-padre<-nieto, cerrar "padre" sin --parent,
            # reintentar abuelo--parent nieto -> aplicado en vez de cuarentena.
            existing_parent = PARENT_ANNOTATION_RE.search(cells[1]) if len(cells) > 1 else None
            if existing_parent:
                status = f"{status} (fase de plan-{existing_parent.group(1)})"
        if status:
            new[1] = status
        # La celda 0 tambien: `--title` se aceptaba y se ignoraba en silencio al actualizar, asi
        # que el indice conservaba el titulo con el que nacio el plan aunque su contenido ya dijera
        # otra cosa. Campo sin lector. Se reconstruye respetando la forma que tenia la celda
        # (enlace o `(inline)`), nunca inventando una nueva. Medido 2026-09-11 sobre
        # plan-pendientes-diferidos-v2.13.0, cuyo titulo nombraba dos mecanismos ya descartados.
        if p.get("title"):
            new[0] = (f"{p['title']} (inline)" if is_inline_row
                      else f"[[plans/plan-{slug}\\|{p['title']}]]")
        if new == cells:
            return False
        lines[hit] = join_cells(new)
    else:
        plan_cell = f"{p['title']} (inline)" if p.get("inline") \
            else f"[[plans/plan-{slug}\\|{p['title']}]]"
        lines.insert(sep + 1, join_cells([plan_cell, status or p["status"], p["date"], p.get("sesion") or "",
                                          p.get("pendientes") or "", p.get("learnings") or ""]))
    _, (hdr, sep, rows) = need_table(lines, "## Plans", "_plans-index.md")
    done = []
    for i in rows:
        c = pad(split_cells(lines[i]), 3)
        st = c[1].lower().split()
        if st and st[0] in PLAN_CERRADO and DATE_RE.match(c[2]):
            done.append((i, c[2]))
    podados = []
    if len(done) > MAX_PLANS_DONE:
        done.sort(key=lambda x: (x[1], -x[0]), reverse=True)
        for i, _ in done[MAX_PLANS_DONE:]:
            pm = re.search(r"\[\[plans/plan-([A-Za-z0-9._-]+)(?:\\\|[^\]]*)?\]\]",
                           split_cells(lines[i])[0])
            if pm:
                podados.append(pm.group(1))
        delete_rows(lines, [i for i, _ in done[MAX_PLANS_DONE:]])
    if lines == orig:
        return False
    bump_updated(lines)
    ts = int(p.get("_ts") or 0)
    anotaciones = []
    if promoting and ts:
        # Anotar ANTES de escribir: sin el registro, el replay de esta promocion despues de que la
        # poda se lleve la fila iria a cuarentena sin-fila-inline (ver promote_inline_row).
        anotaciones.append((f"promote-{slug}", ts, "la promocion"))
    # La poda deja registro (p-fb70d4600d): sin el, "no hay fila" no distingue un plan podado de uno
    # que aun no se registro, y el guardian de la fila podada frenaba el primer upsert de un plan
    # creado y cerrado en el mismo lote (adversario de 2.62.2, ronda 1). Las filas (inline) no
    # tienen slug y no se anotan.
    anotaciones += [(f"poda-plan-{s}", ts, "la poda") for s in podados]
    if anotaciones:
        escribir_anotado(mem, anotaciones, path, lines)
    else:
        atomic_write(path, lines)
    return True



def apply_plan_reopen(mem, p):
    """Reversa explicita de un cierre de plan (2.37.0): `completed|abandoned|superseded` -> active.

    Es la otra mitad del guardian de `apply_plan_upsert`: desde que un upsert ya no puede
    retroceder el status, reabrir tiene que ser un evento con nombre propio, que deja registro en
    `.journal/reabiertos.log` para que el replay del cierre viejo no deshaga la reapertura.
    """
    slug = check_slug(p["slug"], "slug")
    ts = p["_ts"]   # validate garantiza > 0
    # Replay de ESTE mismo reopen: ya consta con su ts. Sin esto, el replay de un reopen viejo
    # reabria un plan que se habia vuelto a cerrar DESPUES — el mismo fallo que este evento viene
    # a cerrar, por la puerta de al lado.
    if ts in reaperturas_plan(mem, slug):
        return False
    path = os.path.join(mem, "_plans-index.md")
    if not os.path.isfile(path):
        raise Quarantine("no-index: _plans-index.md no existe")
    lines = read_lines(path)
    rows = find_plan_rows(lines, slug)
    if len(rows) > 1:
        raise Quarantine(
            f"parent-cycle: plan-{slug} tiene {len(rows)} filas en _plans-index.md — unificalas "
            f"a mano antes de reabrirlo; con mas de una fila no se sabe cual es la buena")
    hit = rows[0] if rows else None
    if hit is None and p.get("title"):
        # Un plan `--inline` no lleva wikilink: se busca por titulo, igual que en el upsert y solo
        # en la tabla canonica. Sin esto, un plan inline cerrado no se podria reabrir nunca, porque
        # el guardian del upsert ya no deja hacerlo con `--status active`.
        _, (_hdr, _sep, trows) = need_table(lines, "## Plans", "_plans-index.md")
        tplain = plain(p["title"])
        # Solo si el plan no tiene archivo: un plan con archivo no es inline, y una fila (inline)
        # con su titulo es de otro plan o de una promocion que no se puede distinguir.
        if plan_sin_archivo(mem, slug):
            hit = inline_title_row(lines, trows, tplain)
    if hit is None:
        raise Quarantine(
            f"no-fila: plan-{slug} no tiene fila en _plans-index.md. O la poda la quito (solo se "
            f"guardan los {MAX_PLANS_DONE} cerrados mas recientes), o es un plan --inline y falta "
            f"--title. Un plan sin fila se vuelve a registrar con plan.upsert --status active, "
            f"despues de poner 'status: active' en el frontmatter de plans/plan-{slug}.md: si el "
            f"frontmatter dice cerrado, ese upsert se toma por un replay viejo y no se aplica.")
    cells = pad(split_cells(lines[hit]), 6)
    st = cells[1].lower().split()
    if not st or st[0] not in PLAN_CERRADO:
        return False  # idempotente: ya esta abierto
    # PRIMERO el registro, ANTES de tocar el indice: si no se puede anotar, anotar_reabierto
    # cuarentena y no se reabre nada. Un reopen sin registro lo deshace el siguiente replay del
    # cierre viejo, en silencio. Mismo orden que apply_reopen de pendientes.
    fase = PARENT_ANNOTATION_RE.search(cells[1])
    cells[1] = f"active {fase.group(0)}" if fase else "active"
    lines[hit] = join_cells(cells)
    bump_updated(lines)
    escribir_anotado(mem, [(f"plan-{slug}", ts, "la reapertura")], path, lines)
    return True


# ----------------------------------------------------------------------------- _research-index.md
ACTIVE_PLACEHOLDER = "<!-- Sin research activo -->"


RESEARCH_OPEN_RE = re.compile(r"^\[\[research/([^\]|\\]+)(?:\\\||\||\]\])")


def research_owners(line):
    """Los slugs de research cuyo wikilink ABRE alguna celda de la fila."""
    return {m.group(1) for c in split_cells(line) for m in [RESEARCH_OPEN_RE.match(c)] if m}


def research_table_is_canonical(header_line):
    """True si la ULTIMA columna de la cabecera se llama Archivo o File: la columna donde el
    compactador escribe el enlace propio (`Tema | ... | Archivo`, y las cabeceras viejas en ingles
    `Topic | ... | File`). Las filas que el compactador inserta en una tabla vieja asi tambien
    llevan el enlace ahi, asi que su ciclo active -> completed sigue funcionando."""
    cells = split_cells(header_line)
    return bool(cells) and strip_accents(cells[-1]).lower() in ("archivo", "file")


def research_row_is_canonical(lines, i):
    """True si la fila `i` vive en una tabla con la cabecera canonica de research."""
    for _sec_header, hdr, _sep, rows in find_tables(lines):
        if i in rows:
            return research_table_is_canonical(lines[hdr])
    return False


def find_research_owned_row(lines, ncols, slug):
    """La fila de ESTE research, en cualquier tabla de `ncols` columnas (mismo motivo que
    find_row_anywhere: con 2+ tablas candidatas, la fila puede vivir en una vieja).

    - Tabla cuya ultima columna es Archivo/File (research_table_is_canonical): solo cuenta esa
      ultima celda, que es donde el compactador escribe el enlace. Una fila que cita el research en
      otra celda no es suya.
    - Cualquier otra tabla (formato viejo: `Topic | File | Resultado`, `Slug | Topic | ...`,
      `... | Key findings`): la busqueda de siempre, el enlace en cualquier parte de la fila. No se
      adivina que celda es el archivo. En cambio esas filas son de SOLO LECTURA: sirven para no
      duplicar, y cualquier cambio que el evento pida sobre ellas va a cuarentena
      (guard_research_legacy_write). Si la tabla ANCLADA es de este tipo, tampoco se inserta en
      ella (guard_research_legacy_insert) ni se poda.

    Por que asi (2.31.5): buscando en toda la fila, un `completed` de X borraba de Active la fila
    que solo citaba a X (proyecto-edge:25 lo tiene vivo), y un update le pisaba celdas. Tres
    reglas por la forma de la fila rompieron, una por ronda de adversario, siempre con una fila
    construida. Aqui ningun error de clasificacion llega a borrar ni a escribir: en la tabla
    con Archivo/File la regla es exacta, y en la otra no se escribe. Medido 2026-09-21 en 12
    instalaciones: las 572 busquedas dan la misma fila que en 2.31.4 salvo proyecto-edge:25
    (el arreglo); 88 caen en tablas con Archivo/File y solo 13 en tablas de solo lectura.
    """
    key = link_re("research/", slug)
    for _sec_header, hdr, _sep, rows in find_tables(lines):
        if len(split_cells(lines[hdr])) != ncols:
            continue
        canon = research_table_is_canonical(lines[hdr])
        for i in rows:
            if canon:
                cells = split_cells(lines[i])
                m = RESEARCH_OPEN_RE.match(cells[-1]) if cells else None
                if m and m.group(1) == slug:
                    return i
            elif key.search(lines[i]):
                return i
    return None


def guard_research_legacy_write(lines, i, que):
    """Cuarentena antes de escribir (o borrar) una fila de research de formato viejo."""
    if research_row_is_canonical(lines, i):
        return
    raise Quarantine(
        f"research-legacy: la fila {i + 1} de _research-index.md esta en una tabla de formato viejo "
        f"(su ultima columna no es Archivo ni File) y el evento pide {que}. El compactador no escribe en "
        f"esas filas: no sabe que celda es cual, y escribir por posicion corrompe la fila (o la de "
        f"otro research que solo cita a este). Hazlo a mano y borra este evento de "
        f".journal/quarantine/ (no se rescata solo).")


def guard_research_legacy_insert(lines, sep, header):
    """Cuarentena antes de insertar en una tabla anclada de research de solo lectura. La fila nueva
    tiene la forma canonica (Tema | ... | Archivo) y en esa tabla quedaria con las columnas
    cruzadas — y ademas su propio `completed` iria despues a cuarentena, porque la fila viviria en
    una tabla de solo lectura (ronda 4 de adversario de 2.31.5)."""
    if research_table_is_canonical(lines[sep - 1]):
        return
    canon = " | ".join(TABLE_COLUMNS[header])
    raise Quarantine(
        f"research-legacy: la tabla de '{header}' en _research-index.md (linea {sep}) no termina en "
        f"Archivo ni File, asi que el compactador no inserta en ella: la fila nueva quedaria con las "
        f"columnas cruzadas. Migra esa tabla a '| {canon} |' (o agrega la fila a mano) y devuelve "
        f"este evento de .journal/quarantine/ a .journal/pending/ (no se rescata solo).")


def find_research_row(lines, header, slug, tplain):
    _, (hdr, sep, rows) = need_table(lines, header, "_research-index.md")
    # En TODO el archivo, no solo `rows`: mismo motivo que apply_session_add/apply_plan_upsert
    # (hallazgo adversarial 2026-09-14) — con 2+ tablas candidatas del mismo ancho, `need_table`
    # crea una nueva y una fila que ya vivia en una vieja quedaba invisible para el duplicado.
    hit = find_research_owned_row(lines, len(TABLE_COLUMNS[header]), slug)
    if hit is None:
        # Fallback por titulo plano SOLO en la tabla canonica: mismo riesgo de colision ajena que
        # en apply_plan_upsert si se ampliara a todo el archivo. Ver find_row_anywhere. Y solo
        # sobre filas SIN dueno (`(inline)`, para lo que existe): una fila que ya pertenece a
        # otro research por su enlace no se toma por coincidir el titulo — un `completed` la
        # borraria de Active (ronda 1 de adversario de 2.31.5).
        hit = next((i for i in rows if plain(split_cells(lines[i])[0]) == tplain
                    and not research_owners(lines[i])), None)
    return sep, rows, hit


def _defuse_completado_mark(text):
    """Rompe cualquier subcadena con la forma literal `_completado: <fecha>_` dentro de `text`,
    quitando el guion bajo inicial (nunca metiendo un espacio, que rompe la identidad `plain()` de
    una fila `(inline)`) y retrocediendo sobre TODOS los guiones bajos contiguos antes del match
    (guiones apilados sobreviven a una sola pasada) — mismo algoritmo verificado en
    `_defuse_completado` de repair-research-index.py (rondas 5-7 de adversario, 2.31.6), aqui para
    el unico otro lugar del codebase que anexa texto ajeno a una fila de research."""
    result = text
    while True:
        m = COMPLETADO_RE.search(result)
        if not m:
            return result
        start = m.start()
        while start > 0 and result[start - 1] == "_":
            start -= 1
        result = result[:start] + "completado: " + m.group(1) + "_" + result[m.end():]


def _archivo_extra(cell, slug):
    """Lo que sigue al enlace propio (o a `(inline)`) en una celda Archivo de una fila CANONICA de
    Active Research: decoracion externa (`[[research/x]] . sesion: ...`) o texto plegado ahi por
    repair-research-index.py (`fold_extra`, 2.31.6) porque es la unica celda que apply_research_
    upsert nunca reescribe por posicion en un update. Vacio si la celda es solo el enlace desnudo.
    Defusado por si trae, de una reapertura a mano, una marca `_completado:` real de una
    maduracion anterior (ver p-115356214b).

    El enlace se reconoce con un ALIAS opcional (`[[research/x\\|alias]]`), no solo el desnudo
    (adversario en Opus, ronda 1 de este ciclo): la forma con alias es la USUAL en instalaciones
    reales y son exactamente las filas que repair-research-index.py migra — un match solo del
    desnudo caia al `else` y duplicaba el enlace COMPLETO (con su alias) en la celda Archivo de la
    fila de Completed."""
    # El cuerpo del alias EXCLUYE `]` del todo (`[^\]]*`, nunca `.*?` ni un lookahead): ronda 2
    # probo perezoso sin restriccion (cruzaba el `]]` de un wikilink AJENO cuando el alias no
    # cerraba, ronda 3) y ronda 3 probo un lookahead que solo bloquea en `[[`/`]]` literal (seguia
    # perdiendo texto ante un `]` suelto seguido, mas adelante, de un `]]` que no es suyo — un span
    # de codigo, un link markdown anidado, un espacio entre corchetes, un `]]` escapado: la misma
    # forma de cadena que un alias legitimo con un `]` en su interior, ningun regex puede
    # distinguirlas (adversario en Opus, ronda 4 de este ciclo, con 4 reproducciones reales
    # distintas). La UNICA garantia real es que el cuerpo del alias nunca consuma NINGUN `]`: si el
    # alias trae uno (legitimo o por un cierre roto, no hay forma de saber cual), el match entero
    # falla y cae al `else`, que conserva la celda COMPLETA — duplica el enlace (visible, se limpia
    # a mano) en vez de arriesgar perder texto (invisible, irrecuperable). Sacrifica el caso donde
    # un alias SI contenia un `]` legitimo (ronda 2, caso 24 original: nunca visto en instalaciones
    # reales, solo barato de cerrar) a cambio de la garantia real que p-115356214b pide: nunca
    # perder datos en silencio al madurar.
    m = re.match(r"^\[\[research/" + re.escape(slug) + r"(?:\\\|[^\]]*)?\]\]", cell)
    if m:
        rest = cell[m.end():].strip()
    elif cell.startswith("(inline)"):
        rest = cell[len("(inline)"):].strip()
    else:
        rest = cell.strip()
    return _defuse_completado_mark(rest) if rest else rest


def apply_research_upsert(mem, p):
    slug = check_slug(p["slug"], "slug")
    path = os.path.join(mem, "_research-index.md")
    if not os.path.isfile(path):
        raise Quarantine("no-index: _research-index.md no existe")
    lines = read_lines(path)
    need_table(lines, "## Active Research", "_research-index.md")
    need_table(lines, "## Completed Research", "_research-index.md")
    tplain = plain(p["tema"])
    archivo = "(inline)" if p.get("inline") else f"[[research/{slug}]]"
    changed = False

    if p["status"] == "active":
        sep, rows, hit = find_research_row(lines, "## Completed Research", slug, tplain)
        if hit is not None:
            return False               # ya maduro: un research no vuelve a Active (monotono;
                                       # reabrir es una edicion a mano). Asi un replay de un
                                       # `active` viejo no deshace el `completed`.
        sep, rows, hit = find_research_row(lines, "## Active Research", slug, tplain)
        if hit is not None:
            cells = pad(split_cells(lines[hit]), 4)
            new = list(cells)
            for idx, k in ((1, "next_step"), (2, "origen")):
                if p.get(k):
                    new[idx] = p[k]
            if new != cells:
                guard_research_legacy_write(lines, hit, "actualizar Next step/Origen")
                lines[hit] = join_cells(new)
                changed = True
        else:
            guard_research_legacy_insert(lines, sep, "## Active Research")
            lines.insert(sep + 1, join_cells([p["tema"], p.get("next_step") or "",
                                              p.get("origen") or "", archivo]))
            changed = True
            # El marcador de "vacia" se inserta justo debajo del separador de SU tabla, asi que tras
            # la fila nueva queda en sep + 2. Solo se borra ese: buscarlo en toda la seccion borraba
            # el de otra tabla, quiza de solo lectura (ronda 6 de adversario de 2.31.5).
            if sep + 2 < len(lines) and lines[sep + 2].strip() == ACTIVE_PLACEHOLDER:
                del lines[sep + 2]
    else:
        sep, rows, hit = find_research_row(lines, "## Active Research", slug, tplain)
        # Lo que la fila vieja de Active traiga en su Archivo MAS ALLA del enlace desnudo (decoracion,
        # o texto plegado ahi por repair-research-index.py) no tiene celda propia en el esquema de
        # Completed (Tema | Resultado | Archivo) y la fila vieja se borra entera abajo: sin esto se
        # pierde en silencio en cada maduracion, incluso sobre una fila nativa nunca tocada por
        # ninguna migracion (p-115356214b, verificado 2.31.6). Next step/Origen SI se pierden aqui
        # a proposito — Completed no tiene esas columnas y no hay donde ponerlos sin ampliar el
        # esquema en toda la base instalada; ver CHANGELOG.
        old_archivo_extra = ""
        # El Tema de la fila NUEVA de Completed sale de la fila de Active cuando la habia (2.38.0).
        # Un upsert nunca corrige el tema (la rama active no toca la celda 0), y aqui tampoco debe:
        # un `completed` emitido por quien aun conoce el tema VIEJO deshacia un research.rename
        # al madurar, porque la fila se reconstruia con `p["tema"]`. Solo sin fila previa en Active
        # (research que nace ya completado) manda el tema del evento.
        tema = p["tema"]
        if hit is not None:            # madura: sale de Active
            guard_research_legacy_write(lines, hit, "sacarla de Active (completed)")
            activa = pad(split_cells(lines[hit]), 4)
            old_archivo_extra = _archivo_extra(activa[3], slug)
            tema = activa[0] or tema
            del lines[hit]
            changed = True
            a0, a1 = section_bounds(lines, "## Active Research")
            tab = table_in(lines, a0, a1)
            # El marcador de "vacia" tambien es una escritura: no va en una tabla de solo lectura
            # (ronda 5 de adversario de 2.31.5).
            if tab and not tab[2] and research_table_is_canonical(lines[tab[0]]):
                lines.insert(tab[1] + 1, ACTIVE_PLACEHOLDER)
        sep, rows, hit = find_research_row(lines, "## Completed Research", slug, tplain)
        fecha = p.get("date") or time.strftime("%Y-%m-%d", time.gmtime(int(p.get("_ts", 0)) / 1e9))
        if hit is not None:
            # Esta rama NO es un replay normal (ese llega con old_archivo_extra vacio: la fila de
            # Active ya no estaba, find_research_row no la encuentra). Es una fila de Completed que
            # YA existia junto a una de Active para el mismo slug — solo alcanzable a mano (research
            # reabierto copiando la fila de vuelta a Active sin borrar la de Completed; "reabrir es
            # una edicion a mano" es una operacion soportada). old_archivo_extra NO se anexa aqui a
            # proposito: un intento de detectar "ya esta" por substring no es fiable (el extra pasa
            # por `_defuse_completado_mark`, que cambia su texto si trae una marca real, asi que ya
            # no calza contra lo que la fila de Completed ya tenia — adversario en Opus, ronda 1 de
            # este ciclo, reproducido con esa forma exacta: duplicaba igual con el guardian puesto).
            # Se pierde en este caso, igual que se perdia SIEMPRE antes de 2.31.7 — mismo limite
            # documentado (p-115356214b), acotado al unico camino donde preservarlo es ambiguo.
            cells = pad(split_cells(lines[hit]), 3)
            new = list(cells)
            if p.get("resultado"):
                new[1] = p["resultado"]
            if not COMPLETADO_RE.search(new[2]):
                # Fila anterior a 2.12.0 (o a mano): recibe la marca con la fecha del evento y
                # desde ahora compite en la poda por fecha.
                new[2] = f"{new[2]} _completado: {fecha}_".strip()
            if new != cells:
                guard_research_legacy_write(lines, hit, "actualizar Resultado/_completado")
                lines[hit] = join_cells(new)
                changed = True
        else:
            guard_research_legacy_insert(lines, sep, "## Completed Research")
            archivo_cell = f"{archivo} {old_archivo_extra}".strip() if old_archivo_extra else archivo
            lines.insert(sep + 1, join_cells([tema, p.get("resultado") or "",
                                              f"{archivo_cell} _completado: {fecha}_"]))
            changed = True
        # Poda por fecha, nunca por posicion: solo compiten las filas con `_completado:`; una fila
        # sin fecha (a mano, o anterior a 2.12.0) se conserva. Asi un `completed` viejo re-aplicado
        # entra con su fecha vieja y es el que sale, no una fila mas nueva del fondo.
        sep, rows, _ = find_research_row(lines, "## Completed Research", slug, tplain)
        dated = []
        if not research_table_is_canonical(lines[sep - 1]):
            rows = []   # tabla de solo lectura: no se poda, y en silencio — el evento no pidio podar,
                        # asi que no hay nada que mandar a cuarentena (ronda 4 de adversario)
        for i in rows:
            m = COMPLETADO_RE.search(lines[i])
            if m:
                dated.append((i, m.group(1)))
        if len(dated) > MAX_RESEARCH_DONE:
            dated.sort(key=lambda x: (x[1], -x[0]), reverse=True)
            delete_rows(lines, [i for i, _ in dated[MAX_RESEARCH_DONE:]])
            changed = True
    if changed:
        bump_updated(lines)
        atomic_write(path, lines)
    return changed


def research_owned_rows(lines, slug):
    """TODAS las filas de este research en tablas del ancho de Active (4) o Completed (3), con la
    misma regla que `find_research_owned_row`: en tabla canonica, el enlace ABRE la ultima celda;
    en tabla vieja, el enlace en cualquier parte (y esa fila es de solo lectura). A diferencia de
    aquella, no para en la primera: un research reabierto a mano vive en las dos tablas, y un
    rename que corrigiera solo una dejaria el mismo research con dos nombres."""
    key = link_re("research/", slug)
    widths = {len(TABLE_COLUMNS["## Active Research"]), len(TABLE_COLUMNS["## Completed Research"])}
    out = []
    for _sec_header, hdr, _sep, rows in find_tables(lines):
        if len(split_cells(lines[hdr])) not in widths:
            continue
        canon = research_table_is_canonical(lines[hdr])
        for i in rows:
            if canon:
                cells = split_cells(lines[i])
                m = RESEARCH_OPEN_RE.match(cells[-1]) if cells else None
                if m and m.group(1) == slug:
                    out.append(i)
            elif key.search(lines[i]):
                out.append(i)
    return out


def apply_research_rename(mem, p):
    """Corrige el Tema de un research (2.38.0, pendiente p-9a59328616). Diseno: CHANGELOG 2.31.0,
    "1. research.rename".

    Identidad = el slug; ancla = la CELDA Archivo (`[[research/<slug>]]` abriendo la ultima celda),
    nunca la fila entera: una fila que solo cita el research no es suya. Solo se escribe la celda
    0; ninguna fila cambia de forma.

    Tres guardas, en este orden:
    1. Replay: `research-<slug>` + ts en `.journal/reabiertos.log`. Un rename con ts anterior o
       igual al mayor anotado es noop. Sin esto, A->B, B->C y el replay de A->B dejaba la fila en
       B: el replay del PROPIO evento de correccion deshacia la correccion posterior (la leccion
       de plan.reopen en 2.37.0). Se anota ANTES de escribir; si no se puede anotar, no se hace.
    2. Actualizacion perdida: la celda tiene que seguir siendo `tema_viejo` (lo rellena el emisor
       desde la fila viva). Dos renames del mismo tema emitidos antes de compactar: el segundo va
       a cuarentena `tema-cambiado` en vez de pisar al primero en silencio.
    3. Fila `(inline)`: no se renombra, cuarentena `sin-identidad`. Su unica identidad es el tema
       plano, que es justo lo que el rename destruye: despues, un upsert con el tema viejo ya no
       casaria nada y crearia una fila duplicada.
    """
    slug = check_slug(p["slug"], "slug")
    ts = p["_ts"]   # validate garantiza > 0
    clave = f"research-{slug}"
    previos = ts_registrados(mem, clave)
    if previos and ts <= max(previos):
        if ts < max(previos):
            log(f"WARN research.rename de research/{slug} (ts {ts}) es anterior al ultimo rename "
                f"aplicado a ese research: no se aplica, desharia el posterior. Si de verdad quieres "
                f"ese tema, emite un research.rename nuevo.")
        return False
    path = os.path.join(mem, "_research-index.md")
    if not os.path.isfile(path):
        raise Quarantine("no-index: _research-index.md no existe")
    lines = read_lines(path)
    nuevo = p["tema"]
    viejo = plain(p["tema_viejo"])
    hits = research_owned_rows(lines, slug)
    if not hits:
        widths = {len(TABLE_COLUMNS["## Active Research"]),
                  len(TABLE_COLUMNS["## Completed Research"])}
        for _sec, hdr, _sep, rows in find_tables(lines):
            if len(split_cells(lines[hdr])) not in widths:
                continue
            for i in rows:
                if not research_owners(lines[i]) and plain(split_cells(lines[i])[0]) == viejo:
                    raise Quarantine(
                        f"sin-identidad: la fila {i + 1} de _research-index.md tiene el tema de "
                        f"research/{slug} pero no su enlace (es (inline), o esta sin fichero). Una "
                        f"fila asi no se renombra: su unica identidad es el tema, y cambiarlo haria "
                        f"que el siguiente research.upsert con el tema viejo creara un duplicado. "
                        f"Dale fichero primero (memory/research/{slug}.md y research.upsert sin "
                        f"--inline, o [[research/{slug}]] en su Archivo) y renombra despues.")
        raise Quarantine(
            f"no-fila: ninguna fila de _research-index.md tiene [[research/{slug}]] en su Archivo "
            f"ni el tema '{p['tema_viejo']}'. O el slug esta mal, o la poda la quito (Completed "
            f"guarda los {MAX_RESEARCH_DONE} mas recientes con fecha).")
    cambios = []
    for i in hits:
        guard_research_legacy_write(lines, i, "renombrar el Tema")
        cells = split_cells(lines[i])
        if cells[0] == nuevo:
            continue
        if plain(cells[0]) != viejo:
            raise Quarantine(
                f"tema-cambiado: la fila {i + 1} de research/{slug} ya no dice "
                f"'{p['tema_viejo']}' sino '{cells[0]}' — otro evento la cambio despues de que "
                f"este se emitiera. No se pisa en silencio: si '{nuevo}' sigue siendo el bueno, "
                f"emite otro research.rename (el emisor toma el tema de hoy).")
        cells[0] = nuevo
        cambios.append((i, join_cells(cells)))
    if not cambios:
        return False   # idempotente: ya tiene ese tema
    # PRIMERO el registro, DESPUES el indice: mismo orden que apply_plan_reopen.
    for i, linea in cambios:
        lines[i] = linea
    bump_updated(lines)
    escribir_anotado(mem, [(clave, ts, "el research.rename")], path, lines)
    return True


# ----------------------------------------------------------------------------- dispatch
def validar_fecha_evento(p, tipo):
    """La fecha del marcador viaja en el evento (un replay escribe la misma); tiene que ser real."""
    f = p.get("fecha")
    if not f:
        return
    try:
        fecha_iso(str(f))
    except (TypeError, ValueError):
        raise Quarantine(f"malformed: {tipo} con fecha {f!r} invalida")


def _validar_retomar_fecha(p):
    """Fecha y ficha de un `pendiente.retomar` que pone la marca (no el que la quita)."""
    ret = str(p.get("retomar", ""))
    try:
        date.fromisoformat(ret)
    except (ValueError, TypeError):
        raise Quarantine("malformed: pendiente.retomar sin 'retomar' con fecha real")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", ret):
        raise Quarantine("malformed: pendiente.retomar sin 'retomar' AAAA-MM-DD")
    if not FICHA_RETOMAR_RE.fullmatch(str(p.get("ficha", ""))):
        raise Quarantine("malformed: pendiente.retomar sin 'ficha' sessions/<slug>")


def validate(ev):
    if not isinstance(ev, dict) or ev.get("v") != 1:
        raise Quarantine("malformed: esquema desconocido (v != 1)")
    t = ev.get("type")
    p = ev.get("payload")
    if not isinstance(p, dict):
        raise Quarantine("malformed: payload ausente")
    # La `fecha` del marcador va en el payload de casi todos los tipos (resolve, expire, reopen,
    # update, window, retomar, adopt, learning.add/retire) y el compactador la escribe tal cual en la
    # fila mensual y en las marcas `_resuelto:`/`_caducado:`. Se valida aqui, para todos: con solo
    # learning.add/retire, un resolve con `fecha` 20261016 escrito a mano llegaba a la celda Resuelto
    # y a una marca que MARCA_RESUELTO_RE no quita (revisor, ciclo 2, ronda 1 de 2.63.7).
    validar_fecha_evento(p, t)
    # Un ts que int() no acepta rompia compact() al archivar el evento (time.gmtime(int(ts))),
    # despues de aplicarlo: el evento se quedaba en pending/ y la pasada moria con traceback, para
    # cualquier tipo de evento (visto en la ronda 2 de adversario de bd440b2). Sin ts sigue valido
    # (0), como siempre; un `ts` PRESENTE tiene que ser un numero entero finito: `null` y
    # `Infinity` (json los acepta) tambien rompian el archivado (ronda 3 de adversario de bd440b2).
    # Y tiene que caber en time.gmtime, que es lo que hace el archivado: 10**30 pasaba int() y
    # rompia despues de escribir el indice (ronda 4). El mismo calculo, aqui, antes de aplicar.
    if "ts" in ev:
        try:
            time.gmtime(int(ev["ts"]) / 1e9)
        except (TypeError, ValueError, OverflowError, OSError):
            raise Quarantine(f"malformed: ts '{ev['ts']}' no es un instante valido")
    if t == "pendiente.add":
        for k in ("id", "text", "prioridad", "origen", "creado"):
            if not p.get(k):
                raise Quarantine(f"malformed: pendiente.add sin '{k}'")
        if p["prioridad"].lower() not in HEADERS:
            raise Quarantine(f"malformed: prioridad '{p['prioridad']}' desconocida")
        # El compactador es su propia frontera de confianza: un evento puede llegar de otro
        # emisor, o escrito a mano. DATE_RE solo valida la forma y `2026-99-99` la pasa, se
        # persiste en la linea y luego revienta a los consumidores. (Adversario, ronda 3.)
        for campo in ("creado", "revisar"):
            v = p.get(campo)
            if not v:
                continue
            try:
                (ventana if campo == "revisar" else fecha_iso)(str(v))
            except (ValueError, TypeError):
                raise Quarantine(f"malformed: pendiente.add con '{campo}' irreal: {v!r}")
        if "—" in str(p.get("bloqueado", "")) or "\n" in str(p.get("bloqueado", "")):
            raise Quarantine("malformed: pendiente.add con '—' o salto de linea en 'bloqueado'")
        if "relacionado" in p:
            motivo = relacionado_malformado(p["relacionado"])
            if motivo:
                raise Quarantine(f"malformed: pendiente.add con {motivo}")
    elif t == "pendiente.resolve":
        for k in ("id", "estado"):
            if not p.get(k):
                raise Quarantine(f"malformed: pendiente.resolve sin '{k}'")
        # El ts del evento viaja al payload: es lo que distingue el REPLAY de este mismo cierre de
        # un cierre NUEVO del mismo pendiente. Sin el, un reopen deliberado se puede deshacer solo
        # (ver `fue_revertido`). Un evento sin ts queda en 0, que nunca casa con un ts real, asi
        # que el peor caso de un emisor viejo es no ganar la proteccion, no perder una escritura.
        p["_ts"] = ev.get("ts", 0)
    elif t == "pendiente.update":
        if not p.get("id"):
            raise Quarantine("malformed: pendiente.update sin 'id'")
        if not p.get("text") and not p.get("prioridad"):
            raise Quarantine("malformed: pendiente.update sin 'text' ni 'prioridad'")
        if p.get("prioridad") and p["prioridad"].lower() not in HEADERS:
            raise Quarantine(f"malformed: prioridad '{p['prioridad']}' desconocida")
        # La fecha se EXIGE y se comprueba que sea real. El compactador es su propia frontera de
        # confianza (learning 106): un evento puede venir de otro emisor o escrito a mano. Sin
        # esto, un evento sin fecha caia en `date.today()` y cada replay reescribia la linea otro
        # dia —el detector de deriva veria una escritura fuera del journal—, y una fecha imposible
        # producia una marca que `ACTUALIZADO_RE` no reconoce y que el replay duplicaba.
        # (Adversario externo, ronda 1.)
        try:
            fecha_iso(str(p.get("fecha", "")))
        except (ValueError, TypeError):
            raise Quarantine("malformed: pendiente.update sin 'fecha' con una fecha real")
    elif t == "pendiente.expire":
        if not p.get("id"):
            raise Quarantine("malformed: pendiente.expire sin 'id'")
        if not str(p.get("dias", "")).isdigit():
            raise Quarantine("malformed: pendiente.expire sin 'dias' numerico")
        p["_ts"] = ev.get("ts", 0)   # misma clave de archivado que resolve: id + ts del evento
    elif t == "pendiente.reopen":
        if not p.get("id"):
            raise Quarantine("malformed: pendiente.reopen sin 'id'")
        # Sin ts, cuarentena, como plan.reopen: el ts es lo unico que distingue el replay de este
        # reopen de uno nuevo. Sin el, el replay de un reopen viejo reabria un pendiente que se
        # habia vuelto a cerrar despues (p-c577d64793). journal-emit siempre lo pone.
        try:
            p["_ts"] = int(ev.get("ts") or 0)
        except (TypeError, ValueError):
            p["_ts"] = 0
        if p["_ts"] <= 0:
            raise Quarantine("malformed: pendiente.reopen sin 'ts' — sin el no se distingue su "
                             "replay de un reopen nuevo; emitelo con journal-emit.py")
    elif t == "pendiente.window":
        if not p.get("id"):
            raise Quarantine("malformed: pendiente.window sin 'id'")
        # DATE_RE solo valida la forma: `2026-99-99` la pasa y luego revienta a los consumidores.
        try:
            ventana(str(p.get("revisar", "")))
        except (ValueError, TypeError):
            raise Quarantine("malformed: pendiente.window sin 'revisar' con fecha real")
    elif t == "pendiente.retomar":
        if not p.get("id"):
            raise Quarantine("malformed: pendiente.retomar sin 'id'")
        # fromisoformat solo no basta: desde Python 3.11 acepta `20261016` y `2026-W42-5`, que el mod
        # no lee (en 3.9 no los acepta; el regex hace igual las dos versiones).
        # fullmatch y no match: con `$`, `sessions/x\n` pasaba y partia la linea de Tier 2.
        if p.get("quitar"):
            # 2.63.42: quitar la marca que la sesion que retomo el snippet ya consumio.
            if not FICHA_RETOMAR_RE.fullmatch(str(p.get("ficha", ""))):
                raise Quarantine("malformed: pendiente.retomar quitar sin 'ficha' sessions/<slug>")
        else:
            _validar_retomar_fecha(p)
    elif t == "pendiente.block":
        if not p.get("id"):
            raise Quarantine("malformed: pendiente.block sin 'id'")
        if "—" in str(p.get("bloqueado", "")) or "\n" in str(p.get("bloqueado", "")):
            raise Quarantine("malformed: pendiente.block con '—' o salto de linea en 'bloqueado'")
        if p.get("revisar"):
            try:
                ventana(str(p["revisar"]))
            except (ValueError, TypeError):
                raise Quarantine("malformed: pendiente.block con 'revisar' sin fecha real")
    elif t == "pendiente.relate":
        if not p.get("id"):
            raise Quarantine("malformed: pendiente.relate sin 'id'")
        motivo = relacionado_malformado(p.get("relacionado", []))
        if motivo:
            raise Quarantine(f"malformed: pendiente.relate con {motivo}")
    elif t == "pendiente.adopt":
        lineas = p.get("lineas")
        if not isinstance(lineas, list) or not lineas:
            raise Quarantine("malformed: pendiente.adopt sin 'lineas'")
        for it in lineas:
            if not isinstance(it, dict):
                raise Quarantine("malformed: pendiente.adopt con una linea que no es objeto")
            ln = it.get("line")
            if not isinstance(ln, str) or "\n" in ln or not ln.lstrip().startswith("- [ ]"):
                raise Quarantine("malformed: pendiente.adopt con 'line' que no es un `- [ ]`")
            if not re.match(r"^p-[0-9a-f]{10}$", str(it.get("id", ""))):
                raise Quarantine(f"malformed: pendiente.adopt con id '{it.get('id')}' invalido")
            c = it.get("creado_nuevo") or ""
            if c:
                try:
                    fecha_iso(str(c))
                except (TypeError, ValueError):
                    raise Quarantine(f"malformed: pendiente.adopt con creado_nuevo {c!r} irreal")
        return t, p
    elif t == "session.add":
        for k in ("slug", "date"):
            if not p.get(k):
                raise Quarantine(f"malformed: session.add sin '{k}'")
        if not (p.get("status") or p.get("summary") or p.get("commit")):
            raise Quarantine("malformed: session.add sin status/summary/commit")
        if not DATE_RE.match(str(p["date"])):
            raise Quarantine(f"malformed: date '{p['date']}' invalida")
        check_slug(p["slug"], "slug")
        return t, p
    elif t == "session.amend":
        if not p.get("slug"):
            raise Quarantine("malformed: session.amend sin 'slug'")
        check_slug(p["slug"], "slug")
        if not (p.get("date") or p.get("alias")):
            raise Quarantine("malformed: session.amend sin 'date' ni 'alias' — nada que corregir")
        # La fecha tiene que ser REAL, no solo tener la forma (learning 106): `2026-99-99` pasa
        # DATE_RE y la poda de session.add la ordenaria como fecha.
        if p.get("date"):
            if not DATE_RE.match(str(p["date"])):
                raise Quarantine(f"malformed: session.amend con date '{p['date']}' invalida")
            try:
                date.fromisoformat(str(p["date"]))
            except ValueError:
                raise Quarantine(f"malformed: session.amend con date irreal: {p['date']!r}")
            # Presente, aunque sea "": una fila con la Fecha vacia tambien se corrige.
            if not isinstance(p.get("fecha_vieja"), str):
                raise Quarantine("malformed: session.amend con 'date' sin 'fecha_vieja' — sin el "
                                 "valor de partida no se detecta una actualizacion perdida")
        # El alias va dentro de `[[sessions/<slug>\|alias]]`: un `|`, `[`, `]` o salto de linea
        # partiria la fila o el wikilink. Se rechaza, no se escapa.
        if p.get("alias"):
            if not isinstance(p["alias"], str) or re.search(r"[|\[\]\n\\]", p["alias"]) \
                    or not p["alias"].strip():
                raise Quarantine("malformed: session.amend con 'alias' vacio o con '|', '[', ']', "
                                 "'\\' o salto de linea")
            if not p.get("sesion_vieja"):
                raise Quarantine("malformed: session.amend con 'alias' sin 'sesion_vieja' — sin "
                                 "el valor de partida no se detecta una actualizacion perdida")
        # Sin ts no se distingue su replay de un amend nuevo: cuarentena, igual que research.rename.
        try:
            p["_ts"] = int(ev.get("ts") or 0)
        except (TypeError, ValueError):
            p["_ts"] = 0
        if p["_ts"] <= 0:
            raise Quarantine("malformed: session.amend sin 'ts' — sin el no se distingue su "
                             "replay de un amend nuevo; emitelo con journal-emit.py")
        return t, p
    elif t == "learning.add":
        if not p.get("topic"):
            raise Quarantine("malformed: learning.add sin 'topic'")
        check_slug(p["topic"], "topic")
        validar_disparadores(p, "learning.add")
        if p.get("supersedes") not in (None, "", 0):
            if not isinstance(p["supersedes"], int) or isinstance(p["supersedes"], bool) \
                    or p["supersedes"] < 1:
                raise Quarantine(f"malformed: learning.add con 'supersedes' {p['supersedes']!r} "
                                 f"— tiene que ser el numero de una regla")
            if not p.get("text"):
                raise Quarantine("malformed: learning.add con 'supersedes' sin 'text'")
            validar_fecha_evento(p, "learning.add")
        elif p.get("quickref_prefix"):
            raise Quarantine("malformed: learning.add con 'quickref_prefix' sin 'supersedes' — "
                             "solo se quita la linea de la regla que se reemplaza")
        return t, p
    elif t == "learning.retire":
        # El compactador es su propia frontera de confianza (learning 106): el emisor ya rechaza
        # esto, pero un evento puede venir escrito a mano o de otro emisor.
        if not p.get("topic"):
            raise Quarantine("malformed: learning.retire sin 'topic'")
        if not p.get("match_prefix"):
            raise Quarantine("malformed: learning.retire sin 'match_prefix' — sin ancla no se sabe "
                             "que regla retirar")
        if p.get("motivo") not in learning_marks.MOTIVOS:
            raise Quarantine(f"malformed: learning.retire con motivo {p.get('motivo')!r}; uno de "
                             f"{learning_marks.MOTIVOS}")
        por = p.get("por")
        if por not in (None, "", 0) and (not isinstance(por, int) or isinstance(por, bool) or por < 1):
            raise Quarantine(f"malformed: learning.retire con 'por' {por!r} — tiene que ser un numero")
        num = p.get("numero")
        if num not in (None, "", 0) and (not isinstance(num, int) or isinstance(num, bool) or num < 1):
            raise Quarantine(f"malformed: learning.retire con 'numero' {num!r} — tiene que ser un numero")
        pp = p.get("por_prefijo")
        if pp not in (None, "") and not isinstance(pp, str):
            raise Quarantine(f"malformed: learning.retire con 'por_prefijo' {pp!r} — tiene que ser texto")
        if por and pp:
            raise Quarantine("malformed: learning.retire con 'por' y 'por_prefijo' a la vez")
        if p["motivo"] == "obsoleta" and (por or pp):
            raise Quarantine("malformed: learning.retire 'obsoleta' no lleva 'por' ni 'por_prefijo' "
                             "(nada la reemplaza)")
        if p["motivo"] != "obsoleta" and not (por or pp):
            raise Quarantine(f"malformed: learning.retire '{p['motivo']}' necesita 'por' o "
                             f"'por_prefijo' (la regla que la reemplaza)")
        validar_fecha_evento(p, "learning.retire")
        check_slug(p["topic"], "topic")
        return t, p
    elif t == "learning.patch":
        # Frontera de confianza propia (learning 106): lo mismo que exige journal-emit.
        mp, qp, sc = p.get("match_prefix"), p.get("quickref_prefix"), p.get("seccion")
        if sc not in (None, ""):
            # --seccion (2.78.0): una linea legacy de _learnings.md, anclada por match_prefix.
            mal = problema_seccion(sc)
            if mal:
                raise Quarantine(f"malformed: learning.patch: {mal}")
            if qp or p.get("topic"):
                raise Quarantine("malformed: learning.patch con 'seccion' y 'topic' o 'quickref_prefix' "
                                 "— 'seccion' busca en _learnings.md, va sola con 'match_prefix'")
            if not mp:
                raise Quarantine("malformed: learning.patch con 'seccion' sin 'match_prefix'")
        else:
            if bool(mp) == bool(qp):
                raise Quarantine("malformed: learning.patch necesita 'match_prefix' (regla del topic) o "
                                 "'quickref_prefix' (linea del Quick Reference), uno de los dos")
            if mp and not p.get("topic"):
                raise Quarantine("malformed: learning.patch con 'match_prefix' sin 'topic'")
        for k in ("viejo", "nuevo"):
            mal = problema_trozo(p.get(k), f"'{k}'")
            if mal:
                raise Quarantine(f"malformed: learning.patch: {mal}")
        if not p["viejo"].strip() or not p["nuevo"].strip():
            raise Quarantine("malformed: learning.patch con 'viejo' o 'nuevo' vacio")
        mal = problema_nuevo(p["nuevo"], "'nuevo'")
        if mal:
            raise Quarantine(f"malformed: learning.patch: {mal}")
        if p["nuevo"] in p["viejo"]:
            raise Quarantine("malformed: learning.patch con 'nuevo' dentro de 'viejo' — no se "
                             "distinguiria el replay del primer cambio; alarga 'nuevo' con texto vecino")
        if mp and not sc:
            check_slug(p["topic"], "topic")
        return t, p
    elif t == "learning.update":
        # El compactador es su propia frontera de confianza (learning 106): journal-emit ya
        # rechaza estos casos, pero un evento puede venir escrito a mano o de otro emisor.
        if not p.get("topic"):
            raise Quarantine("malformed: learning.update sin 'topic'")
        if not (p.get("text") or p.get("quickref") or p.get("title") or p.get("when")
                or p.get("disparadores") or p.get("sin_disparadores") or p.get("last_verified")
                or p.get("quickref_regla")):
            raise Quarantine("malformed: learning.update sin nada que corregir")
        sd = p.get("sin_disparadores")
        if sd is not None and sd is not True:
            raise Quarantine(f"malformed: learning.update sin_disparadores {sd!r} no es true")
        if sd and p.get("disparadores"):
            raise Quarantine("malformed: learning.update con 'disparadores' y 'sin_disparadores' "
                             "a la vez")
        qr = p.get("quickref_regla")
        if qr:
            if not learning_marks.valor_regla_qr_valido(qr):
                raise Quarantine(f"malformed: learning.update quickref_regla {qr!r} no es "
                                 f"<topic>#<N>, <topic> ni ninguna")
            if qr != "ninguna" and qr.split("#")[0] != p["topic"]:
                raise Quarantine(f"malformed: learning.update quickref_regla {qr!r} no es del "
                                 f"topic {p['topic']}")
            if not p.get("quickref_prefix"):
                raise Quarantine("malformed: learning.update con 'quickref_regla' sin "
                                 "'quickref_prefix'")
        lv = p.get("last_verified")
        if lv:
            if not (isinstance(lv, str) and DATE_RE.match(lv)):
                raise Quarantine(f"malformed: learning.update last_verified {lv!r} no es YYYY-MM-DD")
            try:
                date.fromisoformat(lv)
            except ValueError:
                raise Quarantine(f"malformed: learning.update last_verified {lv!r} no es una fecha "
                                 f"del calendario")
        if (p.get("text") or p.get("disparadores") or sd) and not p.get("match_prefix"):
            raise Quarantine("malformed: learning.update con 'text', 'disparadores' o "
                             "'sin_disparadores' sin 'match_prefix' — sin ancla no se sabe que "
                             "regla reescribir")
        validar_disparadores(p, "learning.update")
        if p.get("quickref") and not p.get("quickref_prefix"):
            raise Quarantine("malformed: learning.update con 'quickref' sin 'quickref_prefix'")
        check_slug(p["topic"], "topic")
        return t, p
    elif t == "plan.upsert":
        for k in ("slug", "title", "status", "date"):
            if not p.get(k):
                raise Quarantine(f"malformed: plan.upsert sin '{k}'")
        if not DATE_RE.match(str(p["date"])):
            raise Quarantine(f"malformed: date '{p['date']}' invalida")
        check_slug(p["slug"], "slug")
        # El ts viaja al payload para el guardian de reversa (2.37.0): es lo que dice si este
        # cierre es anterior o posterior a un `plan.reopen` del mismo plan. Se normaliza a int
        # aqui: apply_plan_upsert lo compara y lo anota. Sin ts, 0 (el guardian ya lo trata como
        # "orden desconocido").
        p["_ts"] = max(0, int(ev.get("ts") or 0))   # validado arriba: int() lo acepta
        if p.get("promote") and not p["_ts"]:
            # Una promocion se anota por su ts (promote-<slug>); sin ts no hay registro y su
            # replay tras la poda iria a cuarentena. Igual que plan.reopen: sin ts, no se aplica.
            raise Quarantine("malformed: plan.upsert --promote sin 'ts' valido — sin el no se "
                             "puede anotar la promocion ni distinguir su replay")
        return t, p
    elif t == "plan.reopen":
        if not p.get("slug"):
            raise Quarantine("malformed: plan.reopen sin 'slug'")
        check_slug(p["slug"], "slug")
        # Un reopen SIN ts se cuarentena, no se aplica. El ts es lo unico que distingue el replay
        # de este reopen de uno nuevo: sin el, el replay de un reopen viejo reabria un plan que
        # se habia vuelto a cerrar despues, en silencio (adversario, ronda 1). El cierre sin ts se
        # aplica con aviso porque perder un cierre es peor que no protegerlo; aqui es al reves —
        # una reversa que no se puede proteger no se hace. journal-emit siempre pone el ts, asi
        # que esto solo alcanza a un evento escrito a mano.
        try:
            p["_ts"] = int(ev.get("ts") or 0)
        except (TypeError, ValueError):
            p["_ts"] = 0
        if p["_ts"] <= 0:
            raise Quarantine("malformed: plan.reopen sin 'ts' — sin el no se distingue su replay "
                             "de un reopen nuevo; emitelo con journal-emit.py")
        return t, p
    elif t == "research.upsert":
        for k in ("slug", "tema", "status"):
            if not p.get(k):
                raise Quarantine(f"malformed: research.upsert sin '{k}'")
        if p["status"] not in RESEARCH_STATUS:
            raise Quarantine(f"malformed: status '{p['status']}' de research desconocido")
        if p.get("date") and not DATE_RE.match(str(p["date"])):
            raise Quarantine(f"malformed: date '{p['date']}' invalida")
        p["_ts"] = ev.get("ts", 0)   # respaldo para eventos sin `date` (emisor viejo)
        check_slug(p["slug"], "slug")
        return t, p
    elif t == "research.rename":
        for k in ("slug", "tema", "tema_viejo"):
            if not p.get(k):
                raise Quarantine(f"malformed: research.rename sin '{k}'")
        if "\n" in p["tema"] or re.search(r"(?<!\\)\|", p["tema"]):
            raise Quarantine("malformed: research.rename con salto de linea o '|' sin escapar en "
                             "'tema' — partiria la fila; emitelo con journal-emit.py")
        check_slug(p["slug"], "slug")
        # Sin ts no hay forma de saber si es el replay de un rename viejo: cuarentena, igual que
        # plan.reopen. journal-emit siempre lo pone.
        try:
            p["_ts"] = int(ev.get("ts") or 0)
        except (TypeError, ValueError):
            p["_ts"] = 0
        if p["_ts"] <= 0:
            raise Quarantine("malformed: research.rename sin 'ts' — sin el no se distingue su "
                             "replay de un rename nuevo; emitelo con journal-emit.py")
        return t, p
    else:
        raise Quarantine(f"malformed: tipo '{t}' desconocido")
    if not re.match(r"^p-[0-9a-f]{10}$", str(p["id"])):
        raise Quarantine(f"malformed: id '{p['id']}' invalido")
    return t, p


def apply_event(mem, ev):
    t, p = validate(ev)
    if t == "pendiente.add":
        a = apply_add_index(mem, p)
        b = apply_add_monthly(mem, p)
        return a or b
    if t == "pendiente.resolve":
        a = apply_resolve_index(mem, p)
        b = apply_resolve_monthly(mem, p)
        return a or b
    if t == "pendiente.update":
        a = apply_update_index(mem, p)
        b = apply_update_monthly(mem, p)
        return a or b
    if t == "pendiente.expire":
        a = apply_expire_index(mem, p)
        b = apply_expire_monthly(mem, p)
        return a or b
    if t == "pendiente.reopen":
        return apply_reopen(mem, p)
    if t == "pendiente.window":
        return apply_window(mem, p)
    if t == "pendiente.retomar":
        return apply_retomar(mem, p)
    if t == "pendiente.block":
        return apply_block(mem, p)
    if t == "pendiente.relate":
        return apply_relate(mem, p)
    if t == "pendiente.adopt":
        return apply_adopt(mem, p)
    if t == "session.add":
        return apply_session_add(mem, p)
    if t == "session.amend":
        return apply_session_amend(mem, p)
    if t == "learning.add":
        return apply_learning_add(mem, p)
    if t == "learning.update":
        return apply_learning_update(mem, p)
    if t == "learning.retire":
        return apply_learning_retire(mem, p)
    if t == "learning.patch":
        return apply_learning_patch(mem, p)
    if t == "plan.upsert":
        return apply_plan_upsert(mem, p)
    if t == "plan.reopen":
        return apply_plan_reopen(mem, p)
    if t == "research.rename":
        return apply_research_rename(mem, p)
    return apply_research_upsert(mem, p)


def move_to(src, dest_dir, reason=None):
    os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, os.path.basename(src))
    if os.path.exists(dest):
        dest += f".{uuid.uuid4().hex[:6]}"
    replace_with_retry(src, dest)
    if reason:
        with open(dest + ".reason", "w", encoding="utf-8", newline="\n") as fh:
            fh.write(reason + "\n")


# ------------------------------------------------------- huellas de los indices (v2.13.2)
# journal_strict deniega Edit/Write/MultiEdit sobre los indices, pero el hook es PreToolUse y
# **Bash no esta en su matcher**: un `>>`, un `sed -i` o un heredoc de Python escriben igual.
# No es un descuido de quien lo hace: una sesion en modo auto recibe la instruccion explicita de
# preferir Bash sobre Edit/Write, asi que ahi el guard no se salta a veces — se salta siempre.
# Medido 2026-09-11 sobre el historial JSONL: 96 escrituras a mano a un indice protegido desde que
# el journal es obligatorio (2026-09-02), en 9 proyectos, la ultima ese mismo dia.
#
# Esto NO intenta impedirlo — parsear Bash es adivinar, y un falso positivo bloquea trabajo bueno.
# Compara BYTES: el compactador guarda el sha256 de cada indice al escribirlo, y si en la pasada
# siguiente no coincide, alguien escribio fuera del journal. Exacto, sin falsos positivos, y
# despues del hecho a proposito: el objetivo es que no se acumule en silencio, no bloquear.
INDICES_FIJOS = ("_pendientes.md", "_learnings.md", "_session-index.md",
                 "_plans-index.md", "_research-index.md")
MENSUAL_RE = re.compile(r"^\d{4}-\d{2}\.md$")


def indices_protegidos(mem):
    """Los ficheros que pertenecen al compactador. Mismo conjunto que journal-guard.sh."""
    out = [n for n in INDICES_FIJOS if os.path.isfile(os.path.join(mem, n))]
    # Sub-indices de una memoria partida (plan-learnings-subindices): los escribe el compactador igual.
    out += [r for r in (learnings_layout.QR_REL, learnings_layout.TOPICS_REL) if os.path.isfile(os.path.join(mem, r))]
    d = os.path.join(mem, "pendientes")
    if os.path.isdir(d):
        out += [f"pendientes/{n}" for n in sorted(os.listdir(d)) if MENSUAL_RE.match(n)]
    return out


def huella(path):
    try:
        with open(path, "rb") as fh:
            return hashlib.sha256(fh.read()).hexdigest()
    except OSError:
        return None


def _ruta_huellas(journal):
    return os.path.join(journal, "fingerprints.json")


def estado_huellas(journal):
    """Tri-estado de UNA lectura de fingerprints.json: ('ausente', {}) si el fichero no existe
    (arranque en frio real: nada que proteger todavia); ('corrupta', {}) si existe pero no se
    pudo leer como dict (JSON invalido, o un JSON valido que no es un objeto — danado, NO es
    fiable); ('ok', d) si existe y es un dict valido, SEA O NO VACIO.

    Un `{}` valido NO es corrupcion — scope-out deliberado (2.24.7, hallazgo de codex/GPT-5
    ronda 4 de 2.24.6): es exactamente lo que --check-drift sella legitimamente tras acusar
    BORRADO de TODOS los indices protegidos (ver detectar_fuera_de_banda). Tratar un `{}` valido
    como corrupcion reabriria el falso positivo masivo que las rondas 2/3 de 2.24.6 ya
    descartaron (marcar TODO indice preexistente como "nuevo").

    MODELO DE AMENAZA: esto detecta corrupcion ACCIDENTAL (fichero ilegible o mal formado — disco
    danado, escritura interrumpida a mano, edicion parcial). NO detecta el BORRADO de
    fingerprints.json: ESTA FUNCION solo mira si el fichero existe, asi que para ELLA un borrado
    y un arranque en frio real leen igual ('ausente') — afirmacion acotada al alcance de esta
    funcion, no una auditoria del espacio de senales completo (codex/GPT-5 lo marco en la ronda
    de verificacion de 2.24.7: `.journal/applied/`, `pending/` u `out-of-band.log` con contenido
    previo SI podrian distinguir "esto ya se uso antes" de "instalacion genuinamente nueva" —
    detectarlo asi es heuristico (que umbral de contenido cuenta como "maduro"?) y queda FUERA de
    alcance aqui a proposito, no analizado ni descartado). Tampoco detecta la manipulacion
    DELIBERADA por alguien con permiso de escritura en `.journal/` (quien puede escribir ahi
    puede forjar un fingerprints.json valido-pero-falso, o borrarlo). No sobreclamar
    "manipulacion" fuera de este comentario — es deteccion de corrupcion, no un control de
    acceso."""
    ruta = _ruta_huellas(journal)
    if not os.path.isfile(ruta):
        return "ausente", {}
    try:
        with open(ruta, encoding="utf-8") as fh:
            d = json.load(fh)
    except (OSError, ValueError):
        return "corrupta", {}
    if not isinstance(d, dict):
        return "corrupta", {}
    return "ok", d


def anotar_linea_base_corrupta(journal):
    """Deja rastro con fecha de que fingerprints.json estaba corrupto/ilegible al detectarlo.
    Mismo fichero y formato que anotar_fuera_de_banda, pero una linea propia — NO se mezcla con
    la lista de indices, que rompería 'N indice(s)' de avisar_fuera_de_banda."""
    os.makedirs(journal, exist_ok=True)
    ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    try:
        with open(os.path.join(journal, "out-of-band.log"), "a",
                  encoding="utf-8", newline="\n") as fh:
            fh.write(f"{ts}\tLINEA_BASE_CORRUPTA (fingerprints.json ilegible)\n")
    except OSError:
        pass


def avisar_linea_base_corrupta(journal):
    print(f"⚠ LINEA BASE DE HUELLAS ILEGIBLE: {_ruta_huellas(journal)} existe pero no se pudo "
          "leer como JSON valido (dict).")
    print("  La linea base anterior no es fiable — no se puede comparar contra ella. Se acepta "
          "el estado actual como nueva linea base. Si esto no era lo esperado, revisa el "
          "fichero a mano antes de seguir (o corre --reseal para aceptarlo explicitamente).")
    # Marca persona-worthy (p-bd9a53b794): quien decide que esto llega a la PERSONA (no solo al
    # agente) es este compactador, no el llamante. `HUMAN-EVENT: <slug>` es solo un rotulo — el
    # TEXTO que la persona lee sigue viviendo en session-start.sh (escalar_avisos_humanos(), una
    # tabla slug->mensaje), sin cambiar una palabra. No se movio el texto aqui adentro porque
    # ya aparece, palabra por palabra, en los prints de arriba (o en los de otras funciones que
    # tocan el mismo indice) — duplicarlo como texto literal le rompia a `grep -c` los asertos
    # que cuentan UNA aparicion de "corrupta"/"git pull"/"rm -r --cached" en la salida cruda del
    # compactador (medido: 3 FAILS reales al intentarlo, no una suposicion).
    print("HUMAN-EVENT: linea-base-ilegible")


def leer_huellas(journal):
    _, d = estado_huellas(journal)
    return d


def leer_estado(mem):
    """Hash de cada indice protegido, en UNA lectura. La unidad que se compara Y se sella."""
    return {rel: h for rel in indices_protegidos(mem)
            if (h := huella(os.path.join(mem, rel))) is not None}


def guardar_huellas(mem, journal, estado=None, escritos=None):
    """Re-sella la linea base con `estado`, o releyendo el disco si no se da.

    PASAR `estado` ES LO QUE CIERRA LA VENTANA, y costo dos intentos. La ronda 6 marco que
    --check-drift no tomaba el lock; lo arregle tomandolo. La ronda 7 mostro que no bastaba:
    **una escritura por Bash nunca pide `.journal/.lock`**, asi que tomar el lock no la bloquea ni
    la hace esperar. La ventana real no estaba entre dos `acquire`, sino entre las DOS LECTURAS DE
    BYTES — la de detectar y la de sellar — estuviera el lock libre o tomado. Lo que se sella tiene
    que ser exactamente lo que se comparo: una sola lectura, reusada. Si algo se escribe despues,
    queda FUERA de la linea base y la comprobacion siguiente lo ve.

    `escritos`: rutas que ESTE llamante acaba de escribir de forma legitima, cuando no tiene un
    `estado` YA COMPARADO a mano (el caso de --check-drift/--reseal, arriba). Cada entrada debe
    ser EXACTAMENTE lo que el llamante paso al abrir/escribir el fichero — tipicamente
    `os.path.join(mem, <nombre_de_indice>)`, resuelto con `os.path.abspath()` usando el cwd
    del proceso. Eso es identico a como `indices_protegidos(mem)`/`os.path.join(mem, rel)` se
    resuelven aqui abajo, asi que coincide sin importar si `mem` es absoluto o relativo — SIEMPRE
    que el llamante no cambie de cwd entre construir la ruta y llamar aqui (ninguno de los 4
    llamadores lo hace). Reportado por otra sesion Claude (2026-09-14) y confirmado aqui:
    scan-secrets.py, enrich-memory.py, normalize-pendientes.py y repair-dualwrite.py llaman esto
    tras escribir UN indice, sin `estado`. Antes de `escritos`, `estado is None` releia TODO el
    estado de disco (`leer_estado(mem)`) para la linea base nueva — no solo lo que ESE llamante
    escribio. Una escritura fuera de banda a OTRO indice YA SELLADO en la misma ventana quedaba
    sellada en silencio junto con la escritura legitima, y --check-drift dejaba de verla para
    siempre.

    Con `escritos`, hay DOS casos segun si YA HABIA linea base en esta copia de trabajo
    (`fingerprints.json` — gitignored, por-maquina, ver GITIGNORE_JOURNAL):
      - SIN linea base previa (clon nuevo, o primera vez que corre journal_strict aqui): no hay
        nada que proteger todavia, asi que se sella TODO lo que hay en disco ahora — igual que el
        default sin `escritos`. Sin este caso, CUALQUIER indice preexistente pero nunca sellado
        por ESTA maquina se veia como "nuevo, no lo creo el compactador" en el primer
        --check-drift tras un /checkpoint-3t temprano (normalize-pendientes/enrich-memory/
        repair-dualwrite corren en el Step 3-pre, ANTES de que el compactador mismo establezca
        linea base — camino real, no hipotetico: session-start.sh en `source` de clear/compact, o
        comandos slash bajo Paperclip, dejan `hay_lector()==False`, y ahi --check-drift sale sin
        sellar).
      - CON linea base previa: la nueva parte de la YA SELLADA (`leer_huellas`, no el disco) y
        SOLO los indices en `escritos` toman el hash fresco de disco — un indice SIN sello previo
        que este llamante no escribio se queda FUERA de `d` a proposito, para que la comprobacion
        siguiente lo vea como "nuevo, no lo creo el compactador" (mismo camino que ya usa
        detectar_fuera_de_banda para eso, sin caso especial aqui).

    Tres rondas adversariales sobre este fix (2.24.6), cada una encontro un defecto real en el
    intento anterior, todos ya corregidos: (a) codex/GPT-5 — un `os.path.abspath(p)` a secas no
    resolvia una ruta relativa-a-mem si el cwd no era `mem`; (b) Opus, ronda 1 — el arreglo de (a)
    asumio un contrato (bare relativo a mem) que NINGUN llamador real usa y doblaba el prefijo
    cuando `mem` es relativo — el caso REAL de produccion, via `templates/*.md`
    (`MEMORY_DIR="memory"`); (c) Opus, ronda 2 (delta) — el arreglo de (b), al quitar el
    auto-sellado de "cualquier indice nunca visto", tambien quito el caso de sin-linea-base-previa
    (arriba), volviendo "nuevo" a TODO indice preexistente en un clon nuevo. NO cambia el default
    sin `escritos`: el compactador mismo llama asi a proposito (compact(), re-sellar TODO tras
    aplicar, ver hay_lector()) y ese contrato no se toca.

    2.24.7 (codex/GPT-5, ronda 4 de 2.24.6): `not prev` conflaba "fingerprints.json no existe"
    (cold start real) con "existe pero esta corrupto" (JSON invalido o no-dict). Ahora la rama
    `escritos` distingue las tres marcas de `estado_huellas()` (ver ahi el modelo de amenaza): si
    esta corrupta, esta funcion NO ESCRIBE — deja el fichero corrupto tal cual — y ANOTA de
    inmediato en out-of-band.log, no solo al proximo `compact()`/`--check-drift`. La primera
    version de este fix tambien IMPRIMIA aqui mismo (asumiendo que los 4 llamadores no miran
    hay_lector()); Opus, ronda de verificacion de 2.24.7, probo ese supuesto falso —
    normalize-pendientes.py SI tiene contrato de salida propio con --quiet (session-start.sh:138
    lo invoca asi) — asi que el print se movio a compact()/--check-drift, que ya respetan
    hay_lector()/--quiet. El aviso humano puede entonces esperar a la proxima pasada de esos dos;
    lo que NO puede esperar es el rastro en el log, para que esa proxima pasada tenga algo que
    encontrar."""
    if estado is not None:
        d = dict(estado)
    elif escritos:
        marca, prev = estado_huellas(journal)  # UNA lectura de fingerprints.json
        if marca == "corrupta":
            # No escribe: deja la corrupcion visible en disco. Pero NO basta con eso — hallazgo
            # de codex/GPT-5 en la ronda de verificacion de 2.24.7: si nadie corre compact()/
            # --check-drift despues (p.ej. estos 4 scripts corriendo sueltos, sin sesion de
            # Claude Code detras), el no-op silencioso dejaba la escritura legitima sin sellar
            # PARA SIEMPRE y la corrupcion sin avisar NUNCA. Anotar aqui mismo, de inmediato, no
            # depende de que corra ninguna otra pasada. Pero NO imprimir aqui: esta funcion es
            # compartida por 4 llamadores, y AL MENOS UNO (normalize-pendientes.py) tiene un
            # contrato de salida propio con --quiet que un print incondicional rompe (hallazgo de
            # Opus, ronda de verificacion de 2.24.7 — session-start.sh:138 lo llama con --quiet, y
            # el aviso se colaba igual). El aviso humano vive solo en compact()/--check-drift, que
            # ya respetan hay_lector()/--quiet correctamente.
            anotar_linea_base_corrupta(journal)
            return
        actual = leer_estado(mem)          # UNA lectura de disco, ya con la escritura adentro
        if not prev:
            # Sin linea base previa (fingerprints.json no existe: clon nuevo, o primera vez que
            # se ve journal_strict aqui). Nada que proteger todavia: sellar TODO lo de disco es
            # la unica linea base razonable — ver docstring, caso "SIN linea base previa".
            d = dict(actual)
        else:
            d = dict(prev)
            # Misma resolucion que usan los 4 llamadores para construir `escritos`
            # (os.path.join(mem, nombre), luego abspath sobre el cwd del proceso) — NO una
            # resolucion propia distinta. Doblar el prefijo con os.path.join(mem, p) aqui fue el
            # defecto que rompio el caso real (mem relativo) en un intento anterior de este fix.
            escritos_abs = {os.path.abspath(p) for p in escritos}
            for rel in indices_protegidos(mem):
                if os.path.abspath(os.path.join(mem, rel)) in escritos_abs and rel in actual:
                    d[rel] = actual[rel]
    else:
        d = leer_estado(mem)
    # Para los ficheros que ESTE proceso escribio, vale mas lo que escribio que lo que hay en
    # disco: si alguien los toco despues, esa escritura debe quedar FUERA de la linea base para
    # que la comprobacion siguiente la vea.
    for rel in list(d):
        h = _ESCRITO.get(os.path.abspath(os.path.join(mem, rel)))
        if h:
            d[rel] = h
    os.makedirs(journal, exist_ok=True)
    tmp = f"{_ruta_huellas(journal)}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(d, fh, indent=1, sort_keys=True)
    replace_with_retry(tmp, _ruta_huellas(journal))


def hay_lector():
    """¿Va a leer alguien lo que el compactador avise de deriva fuera de banda?

    AQUI Y NO EN EL LLAMANTE, y costo cinco rondas adversariales aprenderlo. `--check-drift`
    RE-SELLA la linea base al detectar, para que el aviso salga una vez y no en cada sesion. Si
    nadie lee ese aviso, el re-sellado lo borra para siempre: visto una vez, a nadie, y no vuelve.

    DOS consumidores desde p-c28bcb9c55: la rama `--check-drift` de mas abajo, y el aviso de
    fuera-de-banda dentro de `compact()` normal (aplicar pending/). Este ultimo resella SIEMPRE
    al terminar (es su trabajo: dejar sellado lo que acaba de aplicar), asi que si su aviso se
    callara por otra razon —antes lo callaba `--quiet`, el flag que pasan session-start.sh:205 y
    recall.sh:39 al aplicar pending/— la deriva se perdia exactamente igual que aqui abajo.

    En `compact()` el consumo es `hay_lector() or not quiet`, NO `hay_lector()` a secas —lo
    marco un adversario tras el primer intento de este fix. `--check-drift` solo tiene UN
    llamante que pide silencio real (nadie lo llama con un flag equivalente a "no avises
    aunque puedas"), asi que ahi `hay_lector()` solo basta. `compact()` normal tiene DOS clases
    de llamante: session-start.sh/recall.sh, que SI piden `--quiet` (call sin lector, `--quiet`
    debe seguir callando), y los comandos slash (checkpoint-3t, save-learning, triage-3t,
    consolidate-3t, backfill-3t, migrate), que NO piden `--quiet` y corren bajo Paperclip
    (`hay_lector()==False`). Con solo `hay_lector()`, ese segundo grupo se quedaba mudo aunque
    nunca pidio silencio — el mismo defecto que este pendiente arreglaba, reabierto por la otra
    puerta. El OR devuelve ese camino a como estaba sin reabrir el original.

    2.21.4 puso la guarda en `session-start.sh`. El adversario encontro el agujero en una frase:
    **hay DOS llamantes**. `bash-journal-nudge.sh` corria esto en CADA PostToolUse de Bash y no
    sabia nada de quien mira, asi que la deriva se consumia igual por ese lado. Poner la guarda
    tambien alli habria sido la misma forma por tercera vez — la decision pertenece a donde esta
    el EFECTO (el re-sellado), no a cada sitio que llama.

    2.24.1: esa cita ya no aplica tal cual. `bash-journal-nudge.sh` dejo de llamar a esta ruta
    (su PostToolUse resellaba SIEMPRE que hay_lector()==True, que es el caso comun de una sesion
    interactiva, ganando la carrera contra journal-drift-nudge.sh y comiendose el aviso real antes
    de que existiera turno siguiente para entregarlo). La leccion de fondo sigue en pie: hoy hay
    DOS llamantes reales de --check-drift que SI entregan (`session-start.sh` por SessionStart,
    `journal-drift-nudge.sh` por UserPromptSubmit), y la guarda sigue viviendo aqui, no en ellos.

    Dos senales de entorno y una explicita:
      - PAPERCLIP_RUN_ID: agente de Paperclip, no hay pantalla.
      - CLAUDE_CODE_SESSION_ATTENDED=0: corrida no interactiva. Solo el "0" explicito apaga; si
        la variable no existe (CLI mas viejo) se deja pasar, que es el comportamiento de antes.
      - THREET_SIN_LECTOR=1: lo pone el llamante que SABE algo que el entorno no dice — p. ej.
        session-start.sh con `source` de clear/compact, donde hay agente pero no persona.
    """
    if os.environ.get("PAPERCLIP_RUN_ID"):
        return False
    if os.environ.get("CLAUDE_CODE_SESSION_ATTENDED") == "0":
        return False
    if os.environ.get("THREET_SIN_LECTOR") == "1":
        return False
    return True


def detectar_fuera_de_banda(mem, journal, estado=None):
    """Indices cuyo contenido no es el que dejo el compactador la ultima vez.

    Un indice sin huella previa no cuenta: es la primera pasada tras instalar esto, o un fichero
    nuevo. Sellar sin avisar es lo correcto ahi — avisar seria ruido en cada instalacion."""
    prev = leer_huellas(journal)
    if estado is None:
        estado = leer_estado(mem)
    if not prev:
        return []
    ahora = list(estado)
    fuera = []
    for rel in ahora:
        p = prev.get(rel)
        if p is None:
            # Fichero que existe y no estaba sellado. Un mensual NUEVO lo crea el compactador y
            # sella al terminar, asi que verlo aqui significa que lo puso otro. (Ronda 6.)
            fuera.append(f"{rel} (nuevo, no lo creo el compactador)")
            continue
        h = estado.get(rel)
        if h and h != p:
            fuera.append(rel)
    # Y los que DESAPARECIERON. Era el hueco mas grave: borrar _pendientes.md entero no disparaba
    # nada, porque indices_protegidos() solo devuelve los que existen. (Ronda 6.)
    for rel in prev:
        if rel not in ahora:
            fuera.append(f"{rel} (BORRADO)")
    return fuera


def anotar_fuera_de_banda(journal, fuera):
    """Deja rastro con fecha. La linea base se re-sella despues, asi que el aviso sale UNA vez;
    sin este log no quedaria constancia de que paso."""
    if not fuera:
        return
    os.makedirs(journal, exist_ok=True)
    ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    try:
        with open(os.path.join(journal, "out-of-band.log"), "a",
                  encoding="utf-8", newline="\n") as fh:
            for rel in fuera:
                fh.write(f"{ts}\t{rel}\n")
    except OSError:
        pass


def avisar_fuera_de_banda(fuera):
    if not fuera:
        return
    print(f"⚠ FUERA DEL JOURNAL: {len(fuera)} indice(s) cambiaron sin pasar por el compactador: "
          + ", ".join(fuera))
    print("  Los indices los escribe SOLO el compactador (journal_strict). Una edicion a mano "
          "—con Edit/Write o con Bash, que el guard no cubre— se pierde en la siguiente pasada")
    print("  y no deja evento que auditar. Usa bin/journal-emit.py. Queda anotado en "
          ".journal/out-of-band.log; este aviso no se repite.")
    print("  SI ACABAS DE HACER `git pull`/`git checkout`/`git merge`: es esperado y NO es una "
          "edicion a mano. La linea base vive por copia de trabajo (.journal/fingerprints.json no")
    print("  se versiona), asi que los indices que llegan por git no son los que sello ESTA "
          "maquina. Los cambios NO se pierden —son el contenido que acabas de traer, ya "
          "aplicado en la otra copia—; corre "
          "`journal-compact.py --reseal` para aceptarlos como linea base.")
    # Marca persona-worthy (p-bd9a53b794) — mismo motivo y mismo mecanismo que en
    # avisar_linea_base_corrupta(): un rotulo, no el texto (ver esa nota para el porque).
    print("HUMAN-EVENT: fuera-de-banda")


GITIGNORE_JOURNAL = """\
# Lo escribe journal-compact.py cuando falta. Puedes editarlo: no se sobreescribe.
#
# QUE NO SE VERSIONA — estado por copia de trabajo. La deteccion de escrituras fuera del
# journal compara contra lo que sello EL COMPACTADOR DE ESTA MAQUINA, asi que la linea base
# no significa nada en otra. Versionarla ademas da un conflicto de merge garantizado: cambia
# en cada compactacion, y dos maquinas tocan las mismas claves del JSON.
fingerprints.json
# Append de dos maquinas = conflicto que git no sabe fusionar. Y lo que se anoto aqui es lo
# que se toco a mano EN ESTA copia.
out-of-band.log
# Estado vivo de un proceso. Nunca tiene sentido fuera de la maquina que lo tomo.
.lock/
.lock-steal/

# Un evento YA APLICADO no le hace falta a nadie mas: su efecto es la fila del indice, y esa si
# se versiona. Cifra reportada por UNA instalacion (2026-09-12), no un promedio: 628 de 1230
# ficheros del repo (51%), 2.5 MB, 619 de un solo mes. Crece con cada checkpoint y no se poda
# nunca. Lo que se pierde es un rastro que solo se consulta en la maquina que lo genero.
applied/

# QUE SI SE VERSIONA, a proposito: pending/ y quarantine/.
# Las dos hacen falta para APLICAR en la otra maquina, no como rastro:
#   - pending/: un evento emitido y aun sin aplicar llega a la otra maquina y se aplica alli,
#     en vez de perderse. Re-aplicar es no-op (el compactador es idempotente), asi que no
#     duplica nada si ambas lo aplican.
#   - quarantine/: un evento cuya ancla no existia aqui puede existir en la otra copia, y desde
#     2.22.0 el compactador lo rescata alli. Sin versionarlo no hay nada que rescatar.
"""


# sha256 de CADA cuerpo de GITIGNORE_JOURNAL que se llego a publicar y que esta version deja
# atras, con los saltos normalizados a \n. Medido sobre el historial, no de memoria: el literal
# solo ha tenido dos cuerpos desde que existe (`git log -S GITIGNORE_JOURNAL`).
#   9bfbd258...  2.21.0 a 2.22.1 — el bloque que versionaba applied/
#   5a88eb4a...  2.21.3 unicamente — el mismo mas la linea de human-pending.txt, que 2.21.4 quito
# Por que hashes y no el texto entero: la comparacion tiene que ser TODO-O-NADA. Si el fichero
# del usuario coincide entero con algo que publicamos, no lo escribio el: lo escribimos nosotros,
# y actualizarlo es nuestro. Si difiere en un byte, lo toco el, y "su version manda" sigue en pie
# sin ninguna excepcion que razonar.
GITIGNORE_JOURNAL_SUPERADOS = (
    "9bfbd25838599ef37b7c30cd2d6794c9723760a0ab854a550312261f6a1844a8",
    "5a88eb4a7cafae7cc8cb86137322c04550fc34cc9d94de15b09414ff02d65dac",
)


def _migrar_gitignore_journal(path):
    """Actualiza un .journal/.gitignore que escribimos nosotros. Deja intacto el que toco alguien.

    Por que hace falta: `escribir_gitignore_journal` es write-if-absent, asi que una linea nueva
    del bloque NUNCA llegaba a quien ya tenia el fichero — o sea, a todas las instalaciones de
    2.21.0 en adelante, que son justo las que tienen el problema. Un fichero generado si-falta es
    inmutable en la practica, y esa era la deuda (p-a374ff1ece).

    NORMALIZA CRLF ANTES DE COMPARAR, y no es cosmetico: en los repos que versionan `memory/`
    este fichero esta TRACKEADO, asi que en Windows con `core.autocrlf` vuelve del checkout con
    CRLF. Comparando bytes crudos, el compactador no reconoceria su propio bloque y la migracion
    no llegaria jamas a la plataforma donde menos se mira.

    Se publica con `os.replace`, no con `os.link`: aqui SI queremos pisar el destino, y `replace`
    es atomico — o queda el fichero viejo entero, o el nuevo entero, nunca uno a medias."""
    try:
        with open(path, "rb") as fh:
            crudo = fh.read()
    except OSError:
        return False          # no poder leerlo no es motivo para no compactar
    digest = hashlib.sha256(crudo.replace(b"\r\n", b"\n")).hexdigest()
    if digest not in GITIGNORE_JOURNAL_SUPERADOS:
        return False          # o es el de hoy, o lo toco el usuario: en ambos casos, no se toca
    if digest == hashlib.sha256(GITIGNORE_JOURNAL.encode("utf-8")).hexdigest():
        # Cinturon: si una version futura cambia el bloque y se olvida de sacar su hash de la
        # lista, esto evita reescribirlo en cada pasada (y con ello remover el mtime y la deriva).
        return False
    tmp = f"{path}.{os.getpid()}.mig"
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(GITIGNORE_JOURNAL)
            fh.flush()
            os.fsync(fh.fileno())
        # RELEER JUSTO ANTES DE PISAR, y no es paranoia de mas: entre el primer read y el replace
        # hay una escritura con fsync, que puede tardar. Si el usuario guarda su edicion en ese
        # hueco, la perderiamos — y "su version manda" es la propiedad que costo dos rondas
        # adversariales en 2.21.x. Con la escritura ya hecha, lo que queda entre comprobar y
        # publicar son dos syscalls.
        # NO CIERRA LA VENTANA DEL TODO y no se puede: nuestro lock no lo toma el editor del
        # usuario, y POSIX no da un "reemplaza solo si sigue siendo esto". Se reduce, se dice, y
        # el contenido pisado seria un bloque generado por nosotros, no trabajo suyo.
        with open(path, "rb") as fh:
            if hashlib.sha256(fh.read().replace(b"\r\n", b"\n")).hexdigest() != digest:
                _descartar(tmp)
                return False   # cambio bajo nuestros pies: es del usuario, se queda como esta
        os.replace(tmp, path)
    except OSError:
        _descartar(tmp)
        return False
    # SE IMPRIME AUNQUE SEA --quiet, y no es una excepcion caprichosa: la ruta por la que esto
    # le pasa a la gente de verdad es `session-start.sh`, que corre el compactador CON --quiet.
    # Gatearlo aqui era reescribir un fichero del repo del usuario y no decirselo, ni a el ni al
    # agente — y con ello perder el `git rm --cached`, sin el cual su repo queda a medias:
    # ignorado y trackeado a la vez. `--quiet` calla la linea rutinaria de cada pasada; esto
    # ocurre UNA vez en la vida de una instalacion.
    print(f"JOURNAL .gitignore actualizado: {path}")
    print("  applied/ (eventos ya aplicados) pasa a NO versionarse: su efecto ya esta en los "
          "indices, y el directorio crece con cada checkpoint sin podarse nunca.")
    print("  Si ya lo tenias trackeado, anadirlo al .gitignore no lo des-trackea: "
          "`git rm -r --cached memory/.journal/applied` y commit.")
    # Marca persona-worthy (p-bd9a53b794) — mismo mecanismo que avisar_fuera_de_banda() /
    # avisar_linea_base_corrupta() (un rotulo, no el texto). Se imprime SIEMPRE (ver nota de
    # arriba: aun con --quiet), porque el .gitignore cambiado es del repo del usuario y solo una
    # persona puede correr el `git rm --cached` que hace falta despues.
    print("HUMAN-EVENT: gitignore-migrado")
    return True


def escribir_gitignore_journal(journal):
    """Deja claro que de .journal/ es estado local y que es registro compartido.

    SE ESCRIBE SI FALTA: una instalacion existente ya tiene .journal/ creado, asi que colgar
    esto del makedirs inicial dejaria fuera justo a quien le hace falta.

    Y SI YA ESTA, SE ACTUALIZA SOLO CUANDO LO ESCRIBIMOS NOSOTROS (2.23.0): si su contenido
    coincide entero con un bloque que publicamos, es nuestro y la linea nueva le toca; si difiere
    en un byte, lo edito el usuario y su version manda. Ver `_migrar_gitignore_journal`. Antes de
    esto un bloque generado si-falta era inmutable, y una linea nueva no llegaba a nadie.

    Por que hace falta: sin esto el plugin no tenia postura sobre que de `.journal/` es estado
    por copia de trabajo y que es registro compartido, asi que `fingerprints.json` acababa
    versionado y daba conflicto en cada checkpoint desde dos maquinas.

    DOS PROPIEDADES, Y HACEN FALTA LAS DOS. Costo dos rondas adversariales aprender que arreglar
    una rompiendo la otra no es arreglar:
      - EXCLUSIVA: si ya hay un fichero, no se toca. La primera version hacia `if exists` y luego
        `replace`, y en ese hueco cabe la escritura de otro, asi que el compactador pisaba el
        fichero del usuario. (Ronda 1: unsafe.)
      - COMPLETA: nunca se publica un fichero a medias. La segunda version cerro el hueco con
        `O_EXCL` sobre el destino, pero escribia DENTRO del fichero ya publicado: un fallo de E/S
        o una muerte del proceso dejaba un `.gitignore` truncado — y `O_EXCL` lo conserva para
        siempre, porque en la pasada siguiente ve que existe. (Ronda 2: unsafe otra vez, por el
        arreglo de la ronda 1.)
    Se escribe entero en un temporal, se fuerza a disco, y se PUBLICA con `os.link`, que falla si
    el destino existe. El enlace es una sola operacion del sistema de ficheros: o aparece el
    fichero completo, o no aparece nada. Las dos propiedades salen de la misma llamada."""
    path = os.path.join(journal, ".gitignore")
    if os.path.exists(path):
        # Ya existe: no se crea, pero SI se actualiza cuando su contenido es, entero, un bloque
        # que publicamos nosotros. Un fichero con una sola diferencia es del usuario y se respeta.
        return _migrar_gitignore_journal(path)
    try:
        os.makedirs(journal, exist_ok=True)
    except OSError:
        return False          # no poder escribirlo no es motivo para no compactar
    tmp = f"{path}.{os.getpid()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(GITIGNORE_JOURNAL)
            fh.flush()
            os.fsync(fh.fileno())   # los bytes en disco ANTES de que el fichero sea visible
    except OSError:
        _descartar(tmp)
        return False
    try:
        try:
            os.link(tmp, path)
            return True
        except FileExistsError:
            return False      # gano otro, o ya estaba: su version manda
        except (OSError, AttributeError, NotImplementedError):
            # Sin enlaces duros. Pasa en algunos sistemas de ficheros y puede pasar en
            # Windows/MSYS, donde este plugin ya se ha roto antes por suponer POSIX. Se cae a
            # O_EXCL sobre el destino: sigue siendo exclusivo, y la ventana de fichero a medias
            # se reduce a que el proceso MUERA a mitad — un error de E/S se limpia solo, abajo.
            return _gitignore_por_o_excl(path)
    finally:
        _descartar(tmp)


def _descartar(path):
    try:
        os.unlink(path)
    except OSError:
        pass


def _gitignore_por_o_excl(path):
    """Respaldo para sistemas sin enlaces duros. Si la escritura falla, BORRA lo que publico:
    dejar un fichero truncado seria peor que no dejar ninguno, porque O_EXCL lo conserva."""
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    except FileExistsError:
        return False
    except OSError:
        return False
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(GITIGNORE_JOURNAL)
            fh.flush()
            os.fsync(fh.fileno())
        return True
    except OSError:
        _descartar(path)
        return False


# Un evento que la version anterior mando a cuarentena por un ancla que AHORA se crea sola sigue
# ahi para siempre: el hook SessionStart avisa a la persona en cada arranque de un trabajo que ya
# no existe. Actualizar el plugin tiene que limpiar lo que el plugin viejo dejo, o el aviso se
# queda mintiendo hasta que alguien borre el par a mano. Se rescata SOLO el motivo que esta
# version sabe resolver; cualquier otro se queda donde esta.
# Ancla al final (`\s*$`) a proposito: sin ella, un `.reason` que EMPIEZA por un motivo rescatable y
# sigue con otra causa tambien se rescataria. Hoy ningun camino escribe un motivo asi —`move_to`
# guarda exactamente el texto de la Quarantine— pero el motivo es lo UNICO que decide si un evento
# vuelve a aplicarse, y una coincidencia parcial ahi es un evento aplicado por el parecido de su
# prefijo.
# v2.24.0: need_table() ahora crea '## Sessions', '## Plans', '## Topic Files', '## Active
# Research' y '## Completed Research' cuando faltan del todo (mismo criterio que el header de
# prioridad desde 2.22.0) — un evento que una version anterior cuarenteno por esa ausencia se
# rescata igual. El motivo se genera desde TABLE_COLUMNS/ANCHOR_FILES, no se retipea a mano: asi
# no puede desalinearse del texto que need_table() realmente escribe en el .reason.
_ANCHOR_RESCUE_REASONS = [
    re.escape(f"no-anchor: falta '{h}' en {ANCHOR_FILES[h]}") for h in TABLE_COLUMNS
]
RESCATABLE_RE = re.compile(
    r"^(?:no-anchor: (?:falta el header '## (?:Alta|Media|Baja) prioridad'"
    r"|_pendientes\.md sin header de prioridad donde reinsertar)"
    r"|" + "|".join(_ANCHOR_RESCUE_REASONS) + r")\s*$", re.I)


def rescatar_cuarentena(journal):
    """Devuelve a pending/ los eventos cuarentenados por un ancla que ya se crea sola. Cuenta."""
    qdir = os.path.join(journal, "quarantine")
    pending = os.path.join(journal, "pending")
    if not os.path.isdir(qdir):
        return 0
    n = 0
    for name in sorted(os.listdir(qdir)):
        if not name.endswith(".reason"):
            continue
        rpath = os.path.join(qdir, name)
        jpath = rpath[:-len(".reason")]
        if not os.path.isfile(jpath):
            continue
        try:
            with open(rpath, encoding="utf-8") as fh:
                motivo = fh.read().strip()
        except OSError:
            continue
        if not RESCATABLE_RE.match(motivo):
            continue
        try:
            os.makedirs(pending, exist_ok=True)
            replace_with_retry(jpath, os.path.join(pending, os.path.basename(jpath)))
        except OSError:
            continue        # lo reintenta la proxima pasada; nada se pierde
        _descartar(rpath)
        log(f"RESCUED {os.path.basename(jpath)}")
        n += 1
    return n


def es_reciente(path):
    """True si la mtime de `path` esta a menos de STALE_SECONDS de ahora, hacia atras o hacia
    adelante. False si no se puede leer (el archivo ya no esta: que siga el camino de siempre)."""
    try:
        return abs(time.time() - os.path.getmtime(path)) < STALE_SECONDS
    except OSError:
        return False


def limpiar_temporales(pending):
    """Borra los `.<evento>.json.tmp` de pending/ con mas de STALE_SECONDS: los deja un
    journal-emit.py que murio entre escribir el temporal y renombrarlo. Uno reciente puede ser
    un emit en curso y no se toca. Sin esto, un huerfano haria que `ls -A pending/` (fast path de
    session-start.sh y recall.sh) lance el compactador en cada sesion, y se versionaria."""
    if not os.path.isdir(pending):
        return
    for n in os.listdir(pending):
        if not (n.startswith(".") and n.endswith(".json.tmp")):
            continue
        p = os.path.join(pending, n)
        if not es_reciente(p):
            try:
                os.remove(p)
                log(f"TMP-REMOVED {n}")
            except OSError:
                pass


def compact(mem, budget, quiet):
    global _DESHACER, _ANOTADAS, _DIRS_NUEVOS
    journal = os.path.join(mem, ".journal")
    pending = os.path.join(journal, "pending")
    if not os.path.isdir(pending):
        names = []
    else:
        names = sorted(n for n in os.listdir(pending) if n.endswith(".json"))
    # El lock se toma aunque pending/ este vacio: la prueba de robo de lock depende de eso y
    # es barato (un mkdir). El fast-path "no llamar si no hay nada" vive en los hooks.
    lock = Lock(journal, budget)
    if not lock.acquire():
        log("BUSY")
        if not quiet:
            print(f"JOURNAL busy pending_left={len(names)}")
        return 0
    applied = quarantined = noop = rescued = 0
    # Bajo el lock, como toda escritura del compactador. Es O_EXCL, asi que seria seguro fuera
    # de el; va aqui para que no haya una segunda regla sobre que se escribe sin lock.
    escribir_gitignore_journal(journal)
    # Antes de aplicar nada: si un indice no es el que dejo la pasada anterior, alguien escribio
    # fuera del journal. Tiene que ir AQUI — en cuanto el compactador escriba, su propio cambio
    # tapa la diferencia y ya no se puede distinguir.
    # Mismo momento y mismo gate para la linea base CORRUPTA (2.24.7): si no se avisa aqui, el
    # resellado incondicional de compact() (mas abajo) la sobrescribe sin que nadie la vea.
    marca_fp, _ = estado_huellas(journal)
    if marca_fp == "corrupta":
        anotar_linea_base_corrupta(journal)
        if hay_lector() or not quiet:
            avisar_linea_base_corrupta(journal)
    fuera = detectar_fuera_de_banda(mem, journal)
    if fuera:
        anotar_fuera_de_banda(journal, fuera)
        for rel in fuera:
            log(f"OUT-OF-BAND {rel}")
        # OR, no reemplazo (p-c28bcb9c55, corregido tras verificacion adversarial): `not quiet`
        # solo no bastaba porque session-start.sh:205 y recall.sh:39 llaman a compact() normal
        # con --quiet cuando pending/ tiene algo, y ahi el aviso se perdia sin que `quiet` lo
        # pidiera nadie que fuera a leerlo. Pero cambiar el gate a SOLO `hay_lector()` (primera
        # version de este fix) rompia el caso contrario: los comandos slash de checkpoint-3t,
        # save-learning, triage-3t, consolidate-3t, backfill-3t y migrate llaman a compact() SIN
        # --quiet, y bajo un agente de Paperclip hay_lector()==False -- con SOLO hay_lector(), el
        # aviso se callaba tambien ahi, aunque nadie pidio silencio con --quiet. compact() resella
        # SIEMPRE (guardar_huellas, mas abajo), asi que ese silencio no compraba nada: ni persona
        # ni agente lo veian, y la deriva se perdia igual. El OR devuelve ese camino a como
        # estaba (avisa salvo que el llamante pida --quiet Y ademas no haya lector) sin reabrir
        # el original: session-start.sh/recall.sh siguen pidiendo --quiet, asi que sin lector
        # siguen callados.
        if hay_lector() or not quiet:
            avisar_fuera_de_banda(fuera)
    try:
        # Bajo el lock y antes de re-listar: lo rescatado entra en ESTA pasada.
        rescued = rescatar_cuarentena(journal)
        limpiar_temporales(pending)
        # Re-listar bajo lock: entre el listado y el mkdir pudieron entrar eventos.
        names = sorted(n for n in os.listdir(pending) if n.endswith(".json")) \
            if os.path.isdir(pending) else []
        for n in names:
            src = os.path.join(pending, n)
            try:
                with open(src, encoding="utf-8") as fh:
                    ev = json.load(fh)
            except (OSError, ValueError) as e:
                # Un journal-emit.py anterior a 2.63.34 (sigue instalado en otras sesiones) crea el
                # .json y lo escribe despues: leido en ese hueco esta vacio o cortado, y mandarlo a
                # cuarentena perdia el evento (p-4c4f8274a6). Si es reciente se deja en pending/
                # para la pasada siguiente. "Reciente" = STALE_SECONDS, la vida que el lock ya le
                # da a un proceso vivo: un emit que no termino de escribir en ese plazo murio, y su
                # evento va a cuarentena como siempre. Una mtime en el futuro lejano cuenta como
                # vieja, para que nada se quede aqui para siempre. Saltarlo no adelanta a nada que
                # dependa de el: un resolve de este add solo se emite cuando el emit del add
                # devolvio, o sea despues de escribirlo, y este listado es anterior a esta lectura.
                if es_reciente(src):
                    log(f"WAIT {n} ilegible y reciente: {e}")
                    continue
                move_to(src, os.path.join(journal, "quarantine"), f"malformed: {e}")
                quarantined += 1
                log(f"QUARANTINE {n} malformed")
                continue
            _DESHACER, _ANOTADAS, _DIRS_NUEVOS = {}, [], []   # deshacer_evento, solo para un error-interno
            try:
                changed = apply_event(mem, ev)
            except Quarantine as q:
                move_to(src, os.path.join(journal, "quarantine"), str(q))
                quarantined += 1
                log(f"QUARANTINE {n} {q}")
                continue
            except (OSError, UnicodeDecodeError):
                # El fallo es del disco, no del evento: un indice que no se pudo escribir (el
                # reintento de escribir_anotado cuenta con que el evento siga en pending/) o un .md
                # con bytes que no son utf-8, que mandaria a cuarentena cada evento de ese indice.
                # Sigue reventando como antes; arreglado el fichero, la pasada siguiente aplica.
                raise
            except Exception as e:
                # Cualquier otro fallo de apply_event es un evento que validate dejo pasar y que no
                # se puede aplicar (p. ej. un campo de texto que no es cadena, o un sustituto suelto
                # que utf-8 no codifica). Antes se quedaba en pending/ y, como se aplica por orden
                # de nombre, ningun evento de detras se aplicaba nunca (p-ac5a4bb888). El prefijo
                # `error-interno:` no casa con RESCATABLE_RE: nunca vuelve solo a pending/.
                msg = f"{type(e).__name__}: {e}".encode("utf-8", "backslashreplace").decode("utf-8")
                fallos = deshacer_evento(mem)
                nota = (" (los indices que toco se restauraron)" if not fallos else
                        " (NO se pudo restaurar, queda a medias: " + "; ".join(fallos) + ")")
                move_to(src, os.path.join(journal, "quarantine"), f"error-interno: {msg}{nota}")
                quarantined += 1
                log(f"QUARANTINE {n} error-interno {type(e).__name__}")
                continue
            ym =time.strftime("%Y-%m", time.gmtime(int(ev.get("ts", 0)) / 1e9))
            move_to(src, os.path.join(journal, "applied", ym))
            if changed:
                applied += 1
                log(f"APPLIED {n}")
            else:
                noop += 1  # replay de un evento ya aplicado: se archiva, no cuenta como cambio
                log(f"NOOP {n}")
            lock.refresh()
        _DESHACER = _ANOTADAS = _DIRS_NUEVOS = None
        guardar_huellas(mem, journal)   # nueva linea base: lo que deja ESTE compactador
    finally:
        _DESHACER = _ANOTADAS = _DIRS_NUEVOS = None
        lock.release()
    left = len([n for n in os.listdir(pending) if n.endswith(".json")]) \
        if os.path.isdir(pending) else 0
    qdir = os.path.join(journal, "quarantine")
    qtotal = len([n for n in os.listdir(qdir) if n.endswith(".json")]) if os.path.isdir(qdir) else 0
    if not quiet or applied or quarantined or rescued:
        print(f"JOURNAL applied={applied} quarantined={quarantined} pending_left={left}"
              + (f" rescued={rescued}" if rescued else "")
              + (f" noop={noop}" if noop else "")
              + (f" quarantine_total={qtotal}" if qtotal else ""))
    return 0


def main():
    global LOG_FILE
    ap = argparse.ArgumentParser(description="Aplica los eventos pendientes del journal.")
    ap.add_argument("--memory-dir")
    ap.add_argument("--budget", type=float, default=10.0)
    ap.add_argument("--log")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--reseal", action="store_true",
                    help="acepta el estado actual de los indices como la nueva linea base. Para "
                         "DESPUES de una reparacion manual deliberada — p. ej. una fila que "
                         "repair-dualwrite marco 'unrepairable' y hay que rehacer a mano. Sin "
                         "esto, esa reparacion legitima se reportaria como deriva")
    ap.add_argument("--check-drift", action="store_true",
                    help="solo comprueba si algun indice cambio fuera del journal; no aplica "
                         "eventos, no toma el lock, no escribe nada salvo el log de constancia")
    a = ap.parse_args()
    LOG_FILE = a.log
    mem = resolve_memory_dir(a.memory_dir)
    if not os.path.isdir(mem):
        sys.exit(f"journal-compact: no existe el directorio de memoria: {mem}")
    if a.reseal:
        # El unico camino sancionado para una edicion manual. Existe porque /audit-3t dice
        # "rehazla a mano" de una fila que no se puede anclar por forma, y sin esto el sistema se
        # contradecia: te manda editar a mano un fichero cuyo contrato es que no se edita a mano,
        # y luego te denuncia por haberlo hecho.
        journal = os.path.join(mem, ".journal")
        lock = Lock(journal, min(a.budget, 5.0))
        if not lock.acquire():
            sys.exit("journal-compact: el journal esta ocupado; reintenta el --reseal en un momento")
        try:
            estado = leer_estado(mem)
            marca_fp, _ = estado_huellas(journal)  # 2.24.7: reportar si la anterior era corrupta
            antes = detectar_fuera_de_banda(mem, journal, estado)
            guardar_huellas(mem, journal, estado)
        finally:
            lock.release()
        if marca_fp == "corrupta":
            # detectar_fuera_de_banda() no puede comparar contra una linea base corrupta (su
            # propio leer_huellas() la ve como {} -> "sin linea base", `antes` siempre vacio aqui.
            print("resellado: la linea base anterior estaba corrupta o era ilegible; se acepta "
                  "el estado actual como nueva linea base")
        elif antes:
            print(f"resellado: {len(antes)} indice(s) aceptados como linea base nueva: "
                  + ", ".join(antes))
        else:
            print("resellado: ningun indice habia cambiado; la linea base ya estaba al dia")
        sys.exit(0)
    if a.check_drift:
        # Entrada propia porque session-start.sh solo llama al compactador cuando pending/ tiene
        # algo, y la deriva que interesa es justo la de una sesion que NO dejo eventos.
        #
        # NO SE MIRA SI NO HAY QUIEN LO LEA. Esta comprobacion re-sella al detectar; sin lector,
        # ese re-sellado consume la deriva en silencio y no vuelve. La deriva YA ES PERSISTENTE
        # —un hash que no coincide— asi que no hay nada que guardar: basta con no tocarla y la
        # ve la primera sesion que tenga a alguien delante. Sale 0: no es un error, es que no
        # era el momento.
        if not hay_lector():
            sys.exit(0)
        journal = os.path.join(mem, ".journal")
        # SI toma el lock, y lo dijo el adversario en la ronda 6: sin el, esta comprobacion puede
        # leer un indice que un compactador concurrente ACABA de reescribir legitimamente pero
        # todavia no ha sellado (compact() sella al final, dentro del lock). Eso producia un
        # "FUERA DEL JOURNAL" falso y una linea falsa en out-of-band.log — es decir, la afirmacion
        # "exacto, cero falsos positivos" era falsa. Si el lock esta ocupado no se comprueba nada:
        # hay un compactador trabajando y el sellara al terminar.
        # UNA sola adquisicion para detectar, anotar y re-sellar. La primera version lo partia en
        # dos locks y el adversario local (ronda 7) lo reprodujo: una edicion Y que cayera en el
        # hueco entre ambos se ABSORBIA en silencio — `fuera` ya estaba calculado y no la incluia,
        # asi que no salia en el aviso ni en out-of-band.log, pero `guardar_huellas()` hashea el
        # disco en ESE instante y la sellaba como linea base. Sin log, sin aviso, sin evento.
        # Ventana mas angosta que la original, misma clase de perdida.
        lock = Lock(journal, min(a.budget, 2.0))
        if not lock.acquire():
            sys.exit(0)
        try:
            estado = leer_estado(mem)                      # UNA lectura de bytes
            # 2.24.7: si fingerprints.json esta corrupto, avisar ANTES de que el resellado de
            # mas abajo (`not leer_huellas(journal)`, ya lo hacia sin este aviso) lo sobrescriba
            # en silencio con un estado valido — la corrupcion se perderia sin que nadie la viera.
            marca_fp, _ = estado_huellas(journal)
            if marca_fp == "corrupta":
                anotar_linea_base_corrupta(journal)
                avisar_linea_base_corrupta(journal)
            fuera = detectar_fuera_de_banda(mem, journal, estado)
            if fuera:
                anotar_fuera_de_banda(journal, fuera)
                avisar_fuera_de_banda(fuera)
            if fuera or not leer_huellas(journal):
                # ...y se sella ESE MISMO estado, no lo que haya en disco ahora. Lo que se
                # escriba despues queda fuera de la linea base y lo ve la comprobacion siguiente.
                guardar_huellas(mem, journal, estado)
        finally:
            lock.release()
        sys.exit(0)
    sys.exit(compact(mem, a.budget, a.quiet))


if __name__ == "__main__":
    main()
