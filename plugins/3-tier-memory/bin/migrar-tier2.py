#!/usr/bin/env python3
"""
3-tier-memory plugin: mueve a Tier 3 el texto largo YA escrito en los indices Tier 2
(p-206fd62e68, propuesta f).

Por que existe: 2.63.47 dejo de escribir lineas largas nuevas (`pendiente.add --titulo`, avisos de
journal-emit), pero no toco las que ya estaban. Medido 2026-10-27 en 9 proyectos de esta maquina:
`_pendientes.md` con hasta 88 lineas de mas de 800 caracteres, `_learnings.md` con 206 (filas de
'## Topic Files' que llevan la regla entera), `_research-index.md` con 101. El agente que consulta esos
indices lee todo ese texto.

Que hace, por cada linea de mas de --largas caracteres (800, el mismo umbral que
print-tier2-tamano.py) en los tres indices:
  _pendientes.md      `- [ ]` con `_id:`: Tier 2 queda con un titulo (<= 200 caracteres) y
                      `_actualizado:`; el texto entero va a la fila mensual (Tier 3) como
                      `<titulo> — detalle: <texto>`, la forma de 2.63.47. El id NO cambia. Sin
                      fila mensual, la crea (como apply_add_monthly) si la linea trae `_creado:`.
  _learnings.md       fila de tabla, linea numerada, vineta o parrafo de prosa de una seccion `## `
                      (2.110.0; ver parrafos()): la parte larga queda en un titulo.
  _research-index.md  fila de tabla: cada celda de mas de 200 caracteres queda en un titulo.
Destino Tier 3 de learnings y research: el fichero al que la linea ya apunta
(`<!-- regla: topic#N -->`, `[[learnings/x]]`, `[[research/x]]`). Si ese fichero ya contiene el
texto (normalizado), solo se acorta Tier 2. Si no, el texto entero se anade al FINAL del fichero
como cita (`> `) bajo `## Texto movido desde <indice> (FECHA)`: una cita no es regla ni vineta,
asi que no cambia la numeracion de learning.add ni lo que el recall cuenta como regla.

Orden: Tier 3 se escribe y se comprueba ANTES de acortar Tier 2. Si la comprobacion falla, esa
linea no se acorta.

Que NO hace (lo lista como `no-migrable: <motivo>` y no lo toca):
  - un pendiente sin `_id:` (adoptalo antes: journal-emit.py --type pendiente.adopt), sin
    `_creado:` y sin fila mensual, con la fila mensual ya cerrada, o largo solo por sus metadatos;
  - una linea de learnings o research sin fichero Tier 3 al que apunte, o que no existe.
    Para una linea de _learnings.md sin enlace, el dry-run imprime debajo, sangrada, la orden
    `learning.patch` (--quickref-prefix o --seccion) que le anade `[[learnings/<topic>]]` por el
    journal (2.78.0, p-f559de70c1): antes habia que editar el indice a mano y resellar.
    Hay que cambiar `<topic>` antes de correrla: tal cual, el emisor la rechaza (2.84.0).
    Para una fila de tabla o un parrafo (learning.patch no los ancla) imprime en su lugar la fila
    `<prefijo><TAB><topic>` para --destinos (2.110.0).

--destinos TSV (2.110.0): filas `<prefijo><TAB><topic>` que dan destino a lineas largas de
_learnings.md SIN enlace (ver leer_destinos y casar_destinos). La linea acortada lleva
`[[learnings/<topic>]]` en la misma escritura y con el mismo respaldo; una segunda pasada con el
mismo TSV la ve enlazada y corta. Un TSV mal formado (sin TAB, `<topic>` sin cambiar, topic que no
existe, prefijo que casa con dos lineas largas) sale 2 sin escribir nada. Si el corte de un titulo
deja fuera el enlace de la linea, se anade al final: la linea corta no pierde su destino.

Escribe a mano bajo el lock del journal (`.journal/.lock`), como repair-dualwrite.py y
repair-research-index.py, y re-sella las huellas de lo que escribe. Con eventos sin compactar en
`.journal/pending/` no aplica: un `pendiente.update` emitido con el texto viejo caeria en
cuarentena. Antes de escribir copia cada fichero que va a tocar en
`.journal/migrar-tier2/<fecha-hora>/` (como `<nombre>.pre-migrar`, fuera de git).

Sabido y aceptado: en un topic sin `## Related`, la seccion movida queda dentro del cuerpo, y un
learning.add posterior anade su regla debajo de ella (no cambia la numeracion).

Uso:  migrar-tier2.py MEMORY_DIR [--apply | --aviso] [--destinos TSV] [--largas CHARS] [--budget SEG]
Sin --apply es un dry-run: lista una linea por candidato y no escribe nada.
--aviso: una linea para el arranque de sesion (`MIGRAR-TIER2: ...`, /migrar-tier2-3t), o nada. Cuenta
sin abrir pendientes/ (ver contar_aviso) y sale 0 siempre: un aviso no tumba el arranque. Con un
--destinos mal formado lo dice por stderr, igual que el plan, y sigue saliendo 0.
Salida: `<indice>:<linea> <estado> -> <destino> | <titulo propuesto>` y un resumen
`candidatos=N migrables=M no_migrables=K`. Codigos: 0 ok; 1 entorno (sin compactador, lock
ocupado, eventos sin compactar); 2 uso (o --destinos mal formado).
"""
# sella-huellas: si
import argparse
import importlib.util
import os
import re
import shlex
import shutil
import sys
import time
import unicodedata
from datetime import date

for _flujo in (sys.stdout, sys.stderr):
    if hasattr(_flujo, "reconfigure"):
        _flujo.reconfigure(encoding="utf-8")

LIM_TITULO = 200
MIN_CORTE = 60
INDICES = ("_pendientes.md", "_learnings.md", "_research-index.md")
# Memoria partida (plan-learnings-subindices): el Quick Reference y la tabla Topic Files viven en sus
# sub-indices y se tratan igual que _learnings.md (tipo "learnings").
LEARNINGS_SUB = ("_learnings/quick-reference.md", "_learnings/topics.md")


def indices(mem):
    """INDICES con los sub-indices de learnings que existan, justo detras de _learnings.md."""
    out = []
    for n in INDICES:
        out.append(n)
        if n == "_learnings.md":
            out += [s for s in LEARNINGS_SUB if os.path.isfile(os.path.join(mem, s))]
    return out


def es_learnings(nombre):
    return nombre == "_learnings.md" or nombre in LEARNINGS_SUB


def partida(mem):
    return any(os.path.isfile(os.path.join(mem, s)) for s in LEARNINGS_SUB)


def filas_de(filas, lines, largas):
    """Las filas de --destinos cuyo prefijo casa con alguna linea larga de ESTE archivo. En una memoria
    partida cada prefijo vive en uno solo de los archivos de learnings; sin este filtro los otros
    avisarian 'no casa con ninguna linea larga' por una linea que si se va a mover."""
    largas_ = [l.strip() for l in lines if len(l) > largas]
    return [(p, t) for p, t in filas if any(l.startswith(p) for l in largas_)]
ID_RE = re.compile(r"_id:\s*(p-[0-9a-f]{10})_")
CREADO_RE = re.compile(r"_creado:\s*(\d{4}-\d{2}-\d{2})_")
ORIGEN_RE = re.compile(r"_origen:\s*(.*?)_(?=\s*(?:—|$))")
REGLA_RE = re.compile(r"<!--\s*regla:\s*([A-Za-z0-9_.-]+)(?:#\d+)?\s*-->")
LINK_RE = {"learnings": re.compile(r"\[\[learnings/([^\]|#]+)"),
           "research": re.compile(r"\[\[research/([^\]|#]+)")}
# El enlace propio con que abre una linea de indice: `- [Titulo](learnings/x.md) — ...`.
# Acepta `./learnings/x.md` y `learnings/x.md#ancla`: sin eso esas lineas volvian al `[[...]]` de paso.
PROPIO_RE = re.compile(r"^\s*(?:\d+\.|[-*])\s+\[[^\]]*\]\((?:\./)?learnings/([^)#\s]+)(?:#[^)]*)?\)")
# Un enlace markdown `[texto](ruta)`: titulo() no lo parte (2.109.0).
ENLACE_MD_RE = re.compile(r"\[[^\]]*\]\([^)]*\)")
SOLO_ENLACE_RE = re.compile(r"^\s*\[\[[^\]]+\]\]\s*$")
CLAVES_META = "origen|creado|id|revisar|actualizado|bloqueado|relacionado|retomar"
# Un metadato termina en el `_` que va seguido de espacio o fin: `[[sessions/a_b]]` lleva `_` dentro.
SEG_META_RE = re.compile(rf"_(?:{CLAVES_META}):.*?_(?=\s|$)")
# Lo mismo que journal-compact.META_START_RE: --aviso no carga el compactador.
META_RE = re.compile(rf"\s*—\s*_(?:{CLAVES_META}):")
LISTA_RE = re.compile(r"^(\s*(?:\d+\.|[-*])\s+)(.*?)((?:\s*<!--.*?-->)*)\s*$")
# Un parrafo de prosa: el mismo reparto que LISTA_RE, sin marca de lista delante.
PARRAFO_RE = re.compile(r"^()(.*?)((?:\s*<!--.*?-->)*)\s*$")
# Fila separadora de una tabla markdown (`|---|:--:|`): solo con ella la fila de arriba es cabecera.
SEPARADOR_RE = re.compile(r"^\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?\s*$")
# Secciones de _learnings.md donde una linea suelta no es un parrafo de regla.
SECCIONES_SIN_PARRAFO = ("quick reference", "topic files", "related")
TOPIC_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]*$")


def load_compactor(bin_dir):
    path = os.path.join(bin_dir, "journal-compact.py")
    if not os.path.isfile(path):
        return None
    try:
        spec = importlib.util.spec_from_file_location("jc", path)
        jc = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(jc)
        return jc
    except Exception:
        return None


def rel(path, mem):
    """Ruta relativa a la memoria con `/` tambien en Windows: es lo que se imprime."""
    return os.path.relpath(path, mem).replace(os.sep, "/")


def normalizar(texto):
    """Forma de comparar 'este texto ya esta alli': sin enfasis, sin `\\|`, espacios colapsados."""
    t = unicodedata.normalize("NFC", texto).replace("\\|", "|")
    t = re.sub(r"\*\*|`", "", t)
    return re.sub(r"\s+", " ", t).strip().lower()


def titulo(texto, lim=LIM_TITULO):
    """Recorta a <= lim caracteres por un final de frase o de clausula, nunca a mitad de un
    `[[enlace]]` ni de un `[texto](ruta)`, sin dejar `**` o comillas invertidas abiertas ni un `\\` suelto al final (en una
    celda escaparia el `|` que la cierra)."""
    t = texto.strip()
    if len(t) <= lim:
        return t
    corte = t[:lim - 5]
    k = -1
    for sep in (". ", "; ", " — ", ": ", ", "):
        k = corte.rfind(sep)
        if k >= MIN_CORTE:
            break
    if k < MIN_CORTE:
        k = corte.rfind(" ")
    if k >= MIN_CORTE:
        corte = corte[:k]
    # Un corte dentro de `[texto](ruta)` borraba la ruta: la linea perdia su enlace propio y en la
    # pasada siguiente ya no apuntaba a nada. Se conserva el enlace entero aunque pase de `lim`.
    for e in ENLACE_MD_RE.finditer(t):
        if e.start() < len(corte) < e.end():
            corte = t[:e.end()]
            break
    if corte.count("[[") > corte.count("]]"):
        corte = corte[:corte.rfind("[[")]
    corte = corte.rstrip(" \\,;:—-")
    if corte.count("**") % 2:
        corte += "**"
    if corte.count("`") % 2:
        corte += "`"
    return corte + "…"


# ---------------------------------------------------------------- pendientes

def partir_cola(cola):
    """(metadatos, prosa): la cola reescrita solo con sus `— _clave: valor_` (verbatim, en su
    orden) y el texto libre que habia entre ellos. Medido 2026-10-27: en dos proyectos reales la
    prosa vivia DESPUES de los metadatos (`_id: p-…_ **Alcance ampliado …**`, `_nota …_`)."""
    segs = SEG_META_RE.findall(cola)
    # Solo cae la raya que separa un metadato; una raya de la prosa se queda.
    resto = re.sub(r"\s*—\s*\x00", " ", SEG_META_RE.sub("\x00", cola)).replace("\x00", " ")
    prosa = re.sub(r"\s+", " ", resto).strip()
    return "".join(f" — {g}" for g in segs), prosa


def mensual_sin_tabla(jc, path):
    return os.path.isfile(path) and jc.last_table_line(jc.read_lines(path)) is None


def plan_pendientes(jc, mem, lines, largas):
    """[(n_linea, estado, destino, titulo, accion)] de las lineas largas de _pendientes.md."""
    out = []
    for i, linea in enumerate(lines):
        if len(linea) <= largas:
            continue
        s = linea.lstrip()
        if not s.startswith("- [ ]"):
            out.append(plan_subvineta(jc, mem, lines, i, linea))
            continue
        ids = ID_RE.findall(linea)
        if not ids:
            out.append((i, "no-migrable: sin _id (journal-emit.py --type pendiente.adopt)", "-",
                        "", None))
            continue
        pid = ids[-1]
        m = jc.META_START_RE.search(linea)
        if m is None:
            out.append((i, "no-migrable: sin cola de metadatos", "-", "", None))
            continue
        sangria = linea[:len(linea) - len(s)]
        texto = linea[len(sangria) + 5:m.start()].strip()
        cola, prosa = partir_cola(linea[m.start():])
        if prosa:
            texto = f"{texto} {prosa}"
        if f"_id: {pid}_" not in cola:
            out.append((i, "no-migrable: no se reconoce su `_id:` en la cola", "-", "", None))
            continue
        if len(texto) <= LIM_TITULO:
            out.append((i, "no-migrable: el largo esta en los metadatos, no en el texto", "-",
                        "", None))
            continue
        tit = titulo(texto)
        found = jc.find_monthly_row(mem, pid)
        if found:
            path, _l, _i, cells, _c = found
            if cells[jc.COL_RESUELTO]:
                out.append((i, "no-migrable: su fila mensual ya esta cerrada", rel(path, mem),
                            tit, None))
                continue
            destino = rel(path, mem)
            estado = ("acorta (Tier 3 ya lo tiene)"
                      if normalizar(texto) in normalizar(jc.detalle_de_celda(cells[jc.COL_TEXT]))
                      else "mueve")
        else:
            c = CREADO_RE.search(linea)
            if not c:
                out.append((i, "no-migrable: sin fila mensual y sin _creado", "-", tit, None))
                continue
            if mensual_sin_tabla(jc, jc.monthly_path(mem, c.group(1))):
                out.append((i, f"no-migrable: pendientes/{c.group(1)[:7]}.md no tiene tabla "
                               "(repair-dualwrite.py)", "-", tit, None))
                continue
            destino = rel(jc.monthly_path(mem, c.group(1)), mem) + " (fila nueva)"
            estado = "mueve"
        accion = {"pid": pid, "texto": texto, "titulo": tit, "sangria": sangria, "cola": cola}
        out.append((i, estado, destino, tit, accion))
    return out


def padre_de(lines, i):
    """Indice del `- [ ]` del que cuelga la linea i (subiendo por vinetas de menos sangria: una
    vineta de segundo nivel cuelga del pendiente a traves de la de primero), o None."""
    sang = len(lines[i]) - len(lines[i].lstrip())
    for k in range(i - 1, -1, -1):
        l = lines[k]
        if l.startswith("#"):
            return None
        if l.strip() and len(l) - len(l.lstrip()) < sang:
            if l.lstrip().startswith("- [ ]"):
                return k
            if not LISTA_RE.match(l) or sang == 0:
                return None
            sang = len(l) - len(l.lstrip())
    return None


def plan_subvineta(jc, mem, lines, i, linea):
    """Una vineta con sangria bajo un pendiente abierto es detalle suyo: su texto entero va a la
    fila mensual del padre y Tier 2 queda con el titulo. Medido 2026-10-27: 11 de 103 lineas
    largas de un proyecto real eran estas sub-vinetas."""
    m = LISTA_RE.match(linea)
    k = padre_de(lines, i)
    if not m or not m.group(1).startswith((" ", "\t")) or k is None:
        return (i, "no-migrable: no es un pendiente abierto (`- [ ]`) ni una vineta suya", "-",
                "", None)
    pre, cuerpo, comentarios = m.groups()
    padre = lines[k]
    ids = ID_RE.findall(padre)
    if not ids:
        return (i, "no-migrable: su pendiente padre no tiene _id", "-", "", None)
    pid = ids[-1]
    tit = titulo(cuerpo)
    found = jc.find_monthly_row(mem, pid)
    if found:
        if found[3][jc.COL_RESUELTO]:
            return (i, "no-migrable: la fila mensual de su padre ya esta cerrada", "-", tit, None)
        destino = rel(found[0], mem)
        ya = normalizar(cuerpo) in normalizar(jc.detalle_de_celda(found[3][jc.COL_TEXT]))
    else:
        c = CREADO_RE.search(padre)
        mp = jc.META_START_RE.search(padre)
        if not c or mp is None:
            return (i, "no-migrable: su padre no tiene fila mensual ni _creado", "-", tit, None)
        if mensual_sin_tabla(jc, jc.monthly_path(mem, c.group(1))):
            return (i, f"no-migrable: pendientes/{c.group(1)[:7]}.md no tiene tabla "
                       "(repair-dualwrite.py)", "-", tit, None)
        destino = rel(jc.monthly_path(mem, c.group(1)), mem) + " (fila nueva)"
        ya = False
    sp = padre.lstrip()
    mp = jc.META_START_RE.search(padre)
    accion = {"pid": pid, "texto": cuerpo, "titulo": tit, "sub": f"{pre}{tit}{comentarios}",
              "padre_i": k, "padre_titulo": titulo(padre[len(padre) - len(sp) + 5:mp.start()].strip())
              if mp else pid, "cola": padre[mp.start():] if mp else ""}
    return (i, f"{'acorta (Tier 3 ya lo tiene)' if ya else 'mueve'} [vineta de {pid}]", destino,
            tit, accion)


def aplicar_pendiente(jc, mem, lines, i, a, hoy):
    """Escribe el detalle en la fila mensual, lo comprueba y solo entonces acorta Tier 2."""
    pid, texto = a["pid"], a["texto"]
    # La fila mensual lleva el titulo del PENDIENTE; el de una sub-vineta solo va a su linea.
    tit = a.get("padre_titulo") or a["titulo"]
    found = jc.find_monthly_row(mem, pid)
    if found:
        path, mlines, mi, cells, cmap = found
        viejo = jc.detalle_de_celda(cells[jc.COL_TEXT])
        if normalizar(texto) in normalizar(viejo):
            detalle = viejo
        else:
            detalle = f"{viejo} — {texto}" if viejo else texto
        nuevas = list(cells)
        # Una sub-vineta no cambia el titulo que la fila ya tiene.
        fila_tit = (re.sub(r"\s*_id:\s*p-[0-9a-f]{10}_\s*$", "", cells[jc.COL_TEXT])
                    .partition(jc.SEP_DETALLE)[0] if "sub" in a else tit)
        nuevas[jc.COL_TEXT] = f"{jc.celda_texto(fila_tit, detalle)} _id: {pid}_"
        if nuevas != cells:
            mlines[mi] = jc.render_row(nuevas, cmap)
            jc.atomic_write(path, mlines)
    else:
        creado = CREADO_RE.search(a["cola"]).group(1)
        o = ORIGEN_RE.search(a["cola"])
        prio = (jc.seccion_de(lines, a.get("padre_i", i)) or "media").capitalize()
        path = jc.monthly_path(mem, creado)
        jc.apply_add_monthly(mem, {"id": pid, "text": tit, "detalle": texto, "prioridad": prio,
                                   "creado": creado, "origen": o.group(1).strip() if o else ""})
    found = jc.find_monthly_row(mem, pid)
    if not found or normalizar(texto) not in normalizar(
            jc.detalle_de_celda(found[3][jc.COL_TEXT])):
        return None, "ERROR: el detalle no quedo en la fila mensual; Tier 2 no se toca"
    if "sub" in a:
        return (a["sub"], path), None
    cola = jc.ACTUALIZADO_RE.sub("", a["cola"]) + f" — _actualizado: {hoy}_"
    nueva = f"{a['sangria']}- [ ] {tit}{cola}"
    if f"_id: {pid}_" not in nueva:
        return None, "ERROR: la linea reconstruida perdio su id; no se toca"
    return (nueva, path), None


# ------------------------------------------------------ learnings y research

def cabecera_de_tabla(lines, i, jc):
    """Celdas de la cabecera de la tabla donde esta la fila i, o [].

    La primera fila del bloque `|` solo es cabecera si la sigue una fila separadora (`|---|`). Sin
    esa comprobacion, en una tabla sin cabecera (la de Topic Files de _learnings.md, las de secciones
    legacy) la primera fila es una regla, y aplicar_tier3 la pegaba entera como etiqueta
    (`> **<regla ajena>:** texto`) delante de cada celda movida. Medido 2026-12-09 en un proyecto: unas
    330 etiquetas falsas en unos 175 topics tras un solo --apply de 2.89.0."""
    k = i
    while k > 0 and lines[k - 1].lstrip().startswith("|"):
        k -= 1
    if k < i and k + 1 < len(lines) and SEPARADOR_RE.match(lines[k + 1]):
        return jc.split_cells(lines[k])
    return []


def parrafos(lines):
    """Indices de las lineas de _learnings.md que son un parrafo de prosa de una seccion `## `.

    Las secciones legacy fechadas (`## 2026-10-02 — X-123: ...`) guardan sus reglas como parrafos
    (`**Titulo.** cuerpo`), sin vineta. No cuenta: una linea vacia, un encabezado (`#`; un `## `
    largo es el ancla exacta de learning.patch --seccion, y acortarlo rompe eventos ya emitidos), una
    fila de tabla, una cita, un comentario, una linea de lista, una linea sangrada, lo que esta
    dentro de un bloque de codigo, lo que va antes del primer `## ` (frontmatter incluido) y lo de
    Quick Reference, Topic Files y Related. Lo usan el plan y contar_aviso: el aviso cuenta lo
    mismo que el plan migra."""
    out, sec, codigo = set(), None, False
    for i, linea in enumerate(lines):
        s = linea.strip()
        if s.startswith(("```", "~~~")):
            codigo = not codigo
            continue
        if codigo:
            continue
        if linea.startswith("## "):
            sec = linea[3:].strip().lower()
            continue
        if sec is None or sec.startswith(SECCIONES_SIN_PARRAFO):
            continue
        if (not s or linea[:1].isspace() or s.startswith(("#", "|", ">", "<!--"))
                or LISTA_RE.match(linea)):
            continue
        out.add(i)
    return out


def leer_destinos(path, mem):
    """[(prefijo, topic)] del fichero de --destinos, o lanza ValueError con el motivo.

    Formato: una fila por linea, `<prefijo><TAB><topic>`. El prefijo es el comienzo de la linea
    larga de _learnings.md (sin espacios iniciales); el topic, el nombre de learnings/<topic>.md
    (se aceptan `learnings/<topic>` y `.md`). Se ignoran las lineas vacias y las que empiezan por
    `#` (una linea migrable nunca empieza por `#`). Una columna final vacia se tolera."""
    filas, vistos = [], {}
    with open(path, encoding="utf-8") as fh:
        for n, fila in enumerate(fh, 1):
            fila = fila.rstrip("\r\n")
            if not fila.strip() or fila.lstrip().startswith("#"):
                continue
            partes = fila.split("\t")
            while len(partes) > 2 and not partes[-1].strip():
                partes.pop()
            if len(partes) != 2:
                raise ValueError(f"{path}:{n}: se esperaba `<prefijo><TAB><topic>`")
            prefijo, topic = partes[0].strip(), partes[1].strip()
            if topic.startswith("learnings/"):
                topic = topic[len("learnings/"):]
            if topic.endswith(".md"):
                topic = topic[:-3]
            if len(prefijo) < 8:
                raise ValueError(f"{path}:{n}: prefijo demasiado corto (minimo 8 caracteres)")
            if topic == "<topic>":
                raise ValueError(f"{path}:{n}: cambia <topic> por el topic de destino")
            if not TOPIC_RE.match(topic) or ".." in topic:
                raise ValueError(f"{path}:{n}: topic invalido: {topic!r}")
            if not os.path.isfile(os.path.join(mem, "learnings", topic + ".md")):
                raise ValueError(f"{path}:{n}: no existe learnings/{topic}.md")
            if prefijo in vistos and vistos[prefijo][0] != topic:
                raise ValueError(f"{path}:{n}: el prefijo ya tiene otro topic en la linea "
                                 f"{vistos[prefijo][1]}")
            vistos[prefijo] = (topic, n)
            filas.append((prefijo, topic))
    return filas


def casar_destinos(filas, lines, largas):
    """{indice de linea: topic} para las lineas largas de _learnings.md SIN enlace propio.

    Cada prefijo tiene que casar con UNA sola linea larga (si no, ValueError: con dos, no se sabe
    cual mover). Un prefijo que no casa con ninguna no es error: tras un --apply la linea ya es corta
    y lleva su enlace, y la misma lista tiene que poder pasarse otra vez sin fallar. Si la linea ya
    apunta a un fichero, manda su enlace y la fila del TSV se ignora (aviso en stderr)."""
    largas_i = [i for i, linea in enumerate(lines) if len(linea) > largas]
    out, avisos = {}, []
    for prefijo, topic in filas:
        hits = [i for i in largas_i if lines[i].strip().startswith(prefijo)]
        if len(hits) > 1:
            raise ValueError(f"el prefijo {prefijo[:60]!r} casa con {len(hits)} lineas largas "
                             f"({', '.join(str(h + 1) for h in hits[:5])}): alargalo")
        if not hits:
            avisos.append(f"--destinos: {prefijo[:60]!r} no casa con ninguna linea larga (ya "
                          f"migrada?)")
            continue
        i = hits[0]
        if i in out and out[i] != topic:
            raise ValueError(f"la linea {i + 1} tiene dos topics en --destinos")
        propio = destino_de(lines[i], "learnings", None)
        if propio is not None:
            if propio != f"learnings/{topic}.md":
                avisos.append(f"--destinos: la linea {i + 1} ya apunta a {propio}; se ignora "
                              f"{topic}")
            continue
        out[i] = topic
    return out, avisos


def prefijo_unico(lines, i):
    """El comienzo mas corto (40, 60, 80, 120, 200 caracteres o la linea entera) de lines[i] que no
    es el comienzo de ninguna otra linea del indice, cortado en un espacio. Es lo que el dry-run
    propone para --destinos.

    Solo mira el texto antes del primer TAB: un campo del TSV no puede llevar un TAB, y cambiarlo por
    un espacio (como hasta la revision externa de 2.110.0) daba una fila que casar_destinos nunca
    casaba. Si ese trozo no basta para un prefijo unico, no hay fila."""
    s = lines[i].strip().split("\t", 1)[0].rstrip()
    otras = [linea.strip() for k, linea in enumerate(lines) if k != i]
    for largo in (40, 60, 80, 120, 200, len(s)):
        corte = s.rfind(" ", 0, largo + 1) if largo < len(s) else len(s)
        p = s[:corte if corte >= 10 else largo].rstrip()
        if len(p) >= 10 and not any(o.startswith(p) for o in otras):
            return p
    return ""


def destino_de(linea, tipo, mem):
    """Ruta relativa (a memory/) del fichero Tier 3 al que apunta la linea, o None."""
    # `[[learnings/x.md]]` (con extension) apunta al mismo fichero que `[[learnings/x]]`.
    sin_md = lambda s: s[:-3] if s.endswith(".md") else s
    if tipo == "learnings":
        m = REGLA_RE.search(linea)
        if m:
            return f"learnings/{sin_md(m.group(1))}.md"
    # El enlace propio de la linea manda sobre los `[[...]]` que cita de paso (2.109.0, bug medido
    # en otro proyecto: 14 de 63 lineas iban a un tema ajeno y 153 con solo enlace propio no migraban).
    m = PROPIO_RE.match(linea) if tipo == "learnings" else None
    if m:
        return f"learnings/{sin_md(m.group(1).strip())}.md"
    ms = list(LINK_RE[tipo].finditer(linea))
    if not ms:
        return None
    # Fila de tabla: el tema es la primera celda-enlace. Punto de lista: el `[[...]]` final, que es
    # donde lo ponen learning.add y la orden de enlace; los anteriores son citas de paso.
    m = ms[0] if linea.lstrip().startswith("|") else ms[-1]
    return f"{tipo}/{sin_md(m.group(1).strip())}.md"


def plan_tabla_o_lista(jc, mem, lines, largas, tipo, destinos=None):
    """destinos: {indice: topic} de --destinos, solo para _learnings.md. Da destino a una linea sin
    enlace; la linea acortada lleva entonces `[[learnings/<topic>]]`, y un segundo pase la ve ya
    enlazada (y corta)."""
    out = []
    destinos = destinos or {}
    prosa = parrafos(lines) if tipo == "learnings" else set()
    for i, linea in enumerate(lines):
        if len(linea) <= largas:
            continue
        rel = destino_de(linea, tipo, mem)
        if rel is None and i in destinos:
            rel = f"learnings/{destinos[i]}.md"
        if rel is None:
            out.append((i, f"no-migrable: no apunta a ningun fichero de {tipo}/", "-", "", None))
            continue
        if not os.path.isfile(os.path.join(mem, rel)):
            out.append((i, f"no-migrable: {rel} no existe", rel, "", None))
            continue
        piezas = []          # (etiqueta, texto largo, titulo)
        if linea.lstrip().startswith("|"):
            cells = jc.split_cells(linea)
            cab = cabecera_de_tabla(lines, i, jc)
            nuevas = list(cells)
            for c, cel in enumerate(cells):
                if len(cel) > LIM_TITULO and not SOLO_ENLACE_RE.match(cel):
                    nuevas[c] = titulo(cel)
                    # Sin cabecera, sin etiqueta: `columna N` no le dice nada a quien lee el topic.
                    etq = cab[c] if c < len(cab) else (f"columna {c + 1}" if cab else "")
                    piezas.append((etq, cel, nuevas[c]))
            nueva = jc.join_cells(nuevas)
            # La fila acortada sigue apuntando a su fichero: si el enlace iba dentro de una celda
            # recortada (o lo da --destinos), va al final de la ultima celda recortada. No en una
            # celda nueva: en una tabla con cabecera cambiaria el numero de columnas de la fila.
            if piezas and destino_de(nueva, tipo, mem) != rel:
                c = max(k for k, cel in enumerate(cells) if nuevas[k] != cel)
                nuevas[c] = f"{nuevas[c]} [[{rel[:-3]}]]"
                nueva = jc.join_cells(nuevas)
        elif tipo == "learnings":
            m = LISTA_RE.match(linea) or (PARRAFO_RE.match(linea) if i in prosa else None)
            if not m:
                out.append((i, "no-migrable: ni fila de tabla, ni linea de lista, ni parrafo de "
                               "una seccion `## `", rel, "", None))
                continue
            pre, cuerpo, comentarios = m.groups()
            tit = titulo(cuerpo)
            piezas.append(("", cuerpo, tit))
            nueva = f"{pre}{tit}{comentarios}"
            # El enlace puede quedar despues del corte (medido: un parrafo con `[[learnings/x]]` en
            # el caracter 1277 de 2021): sin el, la linea corta pierde su destino.
            if destino_de(nueva, tipo, mem) != rel:
                nueva = f"{pre}{tit} [[{rel[:-3]}]]{comentarios}"
        else:
            out.append((i, "no-migrable: no es fila de tabla", rel, "", None))
            continue
        if not piezas:
            out.append((i, "no-migrable: ninguna celda pasa de 200 caracteres", rel, "", None))
            continue
        try:
            with open(os.path.join(mem, rel), encoding="utf-8", errors="replace") as fh:
                dest = normalizar(fh.read())
        except OSError:
            dest = ""
        faltan = [p for p in piezas if normalizar(p[1]) not in dest]
        estado = "mueve" if faltan else "acorta (Tier 3 ya lo tiene)"
        if len(nueva) > largas:
            estado += f" (sigue larga: {len(nueva)})"
        out.append((i, estado, rel, " / ".join(p[2] for p in piezas),
                    {"rel": rel, "nueva": nueva, "faltan": faltan, "piezas": piezas}))
    return out


def aplicar_tier3(jc, mem, indice, a, hoy):
    """Anade al fichero destino las piezas que no contiene; comprueba que estan todas."""
    path = os.path.join(mem, a["rel"])
    if a["faltan"]:
        lines = jc.read_lines(path)
        while lines and lines[-1].strip() == "":
            lines.pop()
        cab = f"## Texto movido desde {indice} ({hoy})"
        if cab not in lines:
            lines += ["", cab]
        for etiqueta, texto, _t in a["faltan"]:
            lines += ["", f"> {'**' + etiqueta + ':** ' if etiqueta else ''}{texto}"]
        jc.atomic_write(path, lines + [""])
    with open(path, encoding="utf-8", errors="replace") as fh:
        dest = normalizar(fh.read())
    if any(normalizar(p[1]) not in dest for p in a["piezas"]):
        return "ERROR: el texto no quedo en el destino; Tier 2 no se toca"
    return None


def sigue_en_tier3(jc, mem, a):
    if "pid" in a:
        found = jc.find_monthly_row(mem, a["pid"])
        return bool(found) and normalizar(a["texto"]) in normalizar(
            jc.detalle_de_celda(found[3][jc.COL_TEXT]))
    with open(os.path.join(mem, a["rel"]), encoding="utf-8", errors="replace") as fh:
        dest = normalizar(fh.read())
    return all(normalizar(p[1]) in dest for p in a["piezas"])


def orden_enlace(jc, mem, lines, i):
    """La orden de journal-emit que le da a la linea i de _learnings.md el `[[learnings/<topic>]]`
    que le falta para ser migrable, o "" si no se puede armar una que el emisor acepte (2.78.0,
    hueco #2 de otra sesion, p-f559de70c1: antes habia que editar el indice a mano y resellar).

    Selector: `--quickref-prefix` en el Quick Reference, `--seccion` en cualquier otra seccion.
    El prefijo crece hasta ser unico en la seccion y el trozo viejo es el final de la regla, el mas
    corto que sale una sola vez; las dos cosas se comprueban con las funciones del compactador, asi
    que la orden impresa es la que el emisor acepta una vez cambiado `<topic>`, que lo elige la
    persona. Con `<topic>` sin cambiar el emisor la rechaza (2.84.0, p-ea6b380abe): dejaria un
    enlace roto."""
    _n, t = jc.rule_text(lines[i])
    if not t:
        return ""
    k = i
    while k >= 0 and not lines[k].startswith("## "):
        k -= 1
    if k < 0:
        return ""
    sec = lines[k][3:].strip()
    try:
        if sec.lower().startswith("quick reference"):
            start, end = jc.section_bounds(lines, "## Quick Reference")
            selector = ["--quickref-prefix"]
        elif jc.problema_seccion(sec):
            return ""
        else:
            start, end = jc.seccion_indice(lines, sec)
            selector = ["--seccion", sec, "--match-prefix"]
    except (jc.Quarantine, TypeError):
        return ""
    c = jc.cuerpo_regla(t).rstrip()
    nuevo_de = lambda v: f"{v} [[learnings/<topic>]]"
    viejo = next((c[j + 1:] for j in range(len(c) - 1, -1, -1)
                  if c[j].isspace() and len(c) - j > 8 and c.count(c[j + 1:]) == 1
                  and not jc.problema_trozo(c[j + 1:], "--viejo")), None)
    if viejo is None:
        return ""
    for largo in (40, 60, 80, 120, len(c)):
        corte = c.rfind(" ", 0, largo + 1) if largo < len(c) else len(c)
        # Sin `**`: localizar_parche compara el prefijo sin enfasis (plain), y asi se lee mejor.
        prefijo = c[:corte if corte > 0 else largo].replace("**", "").strip()
        if not prefijo:
            continue
        try:
            j, _ya = jc.localizar_parche(lines, start, end, jc.normalize_text(prefijo), viejo,
                                         nuevo_de(viejo), sec)
        except jc.Quarantine:
            continue
        if j != i:
            return ""
        emit = os.path.join(os.path.dirname(os.path.abspath(__file__)), "journal-emit.py")
        partes = ["python3", emit, "--memory-dir", mem, "--type", "learning.patch"] + selector + [
            prefijo, "--viejo", viejo, "--nuevo", nuevo_de(viejo)]
        return " ".join(shlex.quote(x) for x in partes)
    return ""


# ----------------------------------------------------------------------- aviso

def contar_aviso(mem, largas):
    """(lineas, bytes) de las lineas largas que --apply podria mover, para el arranque de sesion.

    El plan entero no cabe ahi: find_monthly_row relee cada pendientes/YYYY-MM.md por pendiente, y
    medido 2026-10-28 en los 8 proyectos con mas texto largo el dry-run tardo de 0,1 a 5,5 s (el hook
    tiene 10 s para todo). Aqui pendientes/ se lee UNA vez: que ids tienen fila y que meses tienen
    tabla. Cuenta lo mismo que el plan salvo una fila mensual ya cerrada, que solo el plan ve (cuenta
    de mas; /migrar-tier2-3t la lista como no-migrable). Lo que nunca se podra mover sin intervenir
    (sin `_id`, sin destino, mes sin tabla, ni fila ni lista) no cuenta: medido en copias de los 8
    proyectos, sin eso el aviso seguia encendido tras migrar en 3 de ellos (2, 26 y 4 lineas)."""
    con_fila, meses = set(), {}
    pdir = os.path.join(mem, "pendientes")
    if os.path.isdir(pdir):
        for f in os.listdir(pdir):
            m = re.match(r"(\d{4}-\d{2})\.md$", f)
            if not m:
                continue
            with open(os.path.join(pdir, f), encoding="utf-8", errors="replace") as fh:
                txt = fh.read()
            meses[m.group(1)] = bool(re.search(r"^\s*\|", txt, re.M))
            con_fila.update(ID_RE.findall(txt))

    def pendiente_movible(linea, texto_largo):
        ids = ID_RE.findall(linea)
        if not ids or not texto_largo:
            return False
        if ids[-1] in con_fila:
            return True
        c = CREADO_RE.search(linea)
        return bool(c) and meses.get(c.group(1)[:7], True)

    n = b = 0
    for nombre in indices(mem):
        path = os.path.join(mem, nombre)
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8", errors="replace") as fh:
            # split("\n") y no splitlines(): este parte tambien en U+2028, \x0c..., y el plan no
            # (jc.read_lines); una linea larga con uno de esos dejaria de contarse.
            lines = fh.read().split("\n")
        prosa = None        # parrafos(lines), solo si hace falta: el aviso corre en el arranque
        for i, linea in enumerate(lines):
            if len(linea) <= largas:
                continue
            if nombre == "_pendientes.md":
                s = linea.lstrip()
                if s.startswith("- [ ]"):
                    # El largo tiene que estar en el texto, no en los metadatos (como plan_pendientes).
                    m = META_RE.search(linea)
                    if m is None:
                        ok = False
                    else:
                        texto = linea[len(linea) - len(s) + 5:m.start()].strip()
                        prosa = partir_cola(linea[m.start():])[1]
                        ok = pendiente_movible(linea, len(f"{texto} {prosa}".strip()) > LIM_TITULO)
                else:
                    m = LISTA_RE.match(linea)
                    k = padre_de(lines, i) if m and m.group(1).startswith((" ", "\t")) else None
                    ok = k is not None and pendiente_movible(lines[k], True)
            else:
                tipo = "learnings" if es_learnings(nombre) else "research"
                rel_ = destino_de(linea, tipo, mem)
                ok = rel_ is not None and os.path.isfile(os.path.join(mem, rel_))
                if ok and linea.lstrip().startswith("|"):
                    celdas = re.split(r"(?<!\\)\|", linea.strip().strip("|"))
                    ok = any(len(c.strip()) > LIM_TITULO and not SOLO_ENLACE_RE.match(c.strip())
                             for c in celdas)
                elif ok:
                    if tipo == "learnings" and prosa is None:
                        prosa = parrafos(lines)
                    ok = tipo == "learnings" and bool(LISTA_RE.match(linea) or i in prosa)
            if ok:
                n += 1
                b += max(0, len(linea.encode("utf-8")) - LIM_TITULO)
    return n, b


def linea_aviso(n, b, largas=800):
    if not n:
        return ""
    kb = f"~{max(1, round(b / 1024))} KB"
    return (f"MIGRAR-TIER2: {n} linea(s) de mas de {largas} caracteres en los indices Tier 2 ({kb} que "
            f"el agente lee al consultar el indice). Corre /migrar-tier2-3t: muestra que moveria a Tier 3 y "
            f"pide tu si antes de escribir.")


# ---------------------------------------------------------------------- main

def respaldar(mem, rutas, carpeta):
    """Copia cada fichero como `<nombre>.pre-migrar`. Sin `.md`: check-wikilinks.py y
    scan-secrets.py recorren memory/ entero, `.journal/` incluido. La carpeta lleva su propio
    `.gitignore` (`*`): en 2 de 3 proyectos medidos `.journal/` se versiona, y un checkpoint
    subiria al repo una copia de cada indice (370 KB el mas grande)."""
    os.makedirs(carpeta, exist_ok=True)
    raiz = os.path.dirname(carpeta)
    gi = os.path.join(raiz, ".gitignore")
    if not os.path.exists(gi):
        with open(gi, "w", encoding="utf-8", newline="") as fh:
            fh.write("# Respaldos de migrar-tier2.py: solo sirven en esta copia de trabajo.\n*\n")
    for r in rutas:
        if os.path.isfile(r):
            d = os.path.join(carpeta, os.path.dirname(os.path.relpath(r, mem)))
            os.makedirs(d, exist_ok=True)
            shutil.copy2(r, os.path.join(d, os.path.basename(r) + ".pre-migrar"))


def main():
    ap = argparse.ArgumentParser(description="Mueve a Tier 3 el texto largo de los indices Tier 2")
    ap.add_argument("memory_dir")
    modo = ap.add_mutually_exclusive_group()
    modo.add_argument("--apply", action="store_true")
    modo.add_argument("--aviso", action="store_true")
    ap.add_argument("--largas", type=int, default=800)
    ap.add_argument("--budget", type=float, default=2.0)
    ap.add_argument("--destinos", metavar="TSV",
                    help="filas `<prefijo><TAB><topic>`: destino de lineas de _learnings.md sin enlace")
    a = ap.parse_args()
    mem = os.path.abspath(a.memory_dir)
    if a.aviso:
        # Un --destinos mal formado no cambia el conteo, pero callarlo escondia el error hasta el
        # plan (p-d55711dd7d): se dice por stderr como en el plan y se sigue con 0. Incluye un
        # prefijo que casa con dos lineas largas (casar_destinos), que el plan rechaza con 2.
        if a.destinos:
            try:
                filas = leer_destinos(a.destinos, mem)
                for nombre_l in [n for n in indices(mem) if es_learnings(n)]:
                    lp = os.path.join(mem, nombre_l)
                    if filas and os.path.isfile(lp):
                        with open(lp, encoding="utf-8", errors="replace") as fh:
                            # split como contar_aviso: no parte en U+2028 (el plan tampoco).
                            ls_ = fh.read().split(chr(10))
                        # Partida: a cada archivo las filas que casan en el (ver filas_de).
                        casar_destinos(filas_de(filas, ls_, a.largas) if partida(mem) else filas, ls_, a.largas)
            except (OSError, ValueError) as e:
                print(f"migrar-tier2: --destinos: {e}", file=sys.stderr)
            except Exception:
                pass
        try:
            if os.path.isdir(mem):
                txt = linea_aviso(*contar_aviso(mem, a.largas), largas=a.largas)
                if txt:
                    print(txt)
        except Exception:
            pass
        return 0
    jc = load_compactor(os.path.dirname(os.path.abspath(__file__)))
    if jc is None:
        print("migrar-tier2: falta journal-compact.py en el mismo bin/", file=sys.stderr)
        return 1
    if not os.path.isdir(mem):
        print(f"migrar-tier2: no existe {mem}", file=sys.stderr)
        return 1
    hoy = date.today().isoformat()
    filas_destinos = []
    if a.destinos:
        try:
            filas_destinos = leer_destinos(a.destinos, mem)
        except (OSError, ValueError) as e:
            print(f"migrar-tier2: --destinos: {e}", file=sys.stderr)
            return 2

    lock = None
    if a.apply:
        pend = os.path.join(mem, ".journal", "pending")
        n = len([f for f in os.listdir(pend) if f.endswith(".json")]) if os.path.isdir(pend) else 0
        if n:
            print(f"migrar-tier2: hay {n} evento(s) sin compactar en .journal/pending/; corre "
                  f"journal-compact.py antes (un pendiente.update con el texto viejo caeria en "
                  f"cuarentena)", file=sys.stderr)
            return 1
        lock = jc.Lock(os.path.join(mem, ".journal"), a.budget)
        if not lock.acquire():
            print("migrar-tier2: el lock del journal esta ocupado; reintenta", file=sys.stderr)
            return 1
    try:
        planes = {}
        for nombre in indices(mem):
            path = os.path.join(mem, nombre)
            if not os.path.isfile(path):
                continue
            lines = jc.read_lines(path)
            if nombre == "_pendientes.md":
                planes[nombre] = (lines, plan_pendientes(jc, mem, lines, a.largas))
            else:
                tipo = "learnings" if es_learnings(nombre) else "research"
                destinos = {}
                if tipo == "learnings" and filas_destinos:
                    try:
                        destinos, avisos = casar_destinos(
                            filas_de(filas_destinos, lines, a.largas) if partida(mem) else filas_destinos,
                            lines, a.largas)
                    except ValueError as e:
                        print(f"migrar-tier2: --destinos: {e}", file=sys.stderr)
                        return 2
                    for av in avisos:
                        print(f"migrar-tier2: {av}", file=sys.stderr)
                planes[nombre] = (lines, plan_tabla_o_lista(jc, mem, lines, a.largas, tipo,
                                                            destinos))

        total = migrables = 0
        for nombre, (lines_, plan) in planes.items():
            for i, estado, destino, tit, accion in plan:
                total += 1
                migrables += accion is not None
                print(f"{nombre}:{i + 1} {estado} -> {destino} | {tit[:160]}")
                if es_learnings(nombre) and estado.startswith("no-migrable: no apunta"):
                    orden = orden_enlace(jc, mem, lines_, i)
                    if orden:
                        # Linea aparte y sangrada: el resumen de la plantilla agrupa por motivo con
                        # `grep ' no-migrable:'` y esta linea no lo lleva.
                        print(f"    enlazala (cambia <topic>): {orden}")
                    elif (lines_[i].lstrip().startswith("|") or LISTA_RE.match(lines_[i])
                          or i in parrafos(lines_)):
                        # Filas de tabla y parrafos: learning.patch no los ancla (rule_text solo ve
                        # listas). La fila para --destinos, con un TAB de verdad entre las dos.
                        p = prefijo_unico(lines_, i)
                        if p:
                            print(f"    destino (fila para --destinos, cambia <topic>): {p}\t<topic>")
        if not a.apply:
            print(f"candidatos={total} migrables={migrables} no_migrables={total - migrables} "
                  f"[dry-run: usa --apply]")
            return 0
        if not migrables:
            print(f"candidatos={total} migrables=0 no_migrables={total} (nada que aplicar)")
            return 0

        # Respaldo de todo lo que se puede tocar, antes de la primera escritura.
        rutas = [os.path.join(mem, n) for n in planes]
        for nombre, (_l, plan) in planes.items():
            for *_x, accion in plan:
                if accion and "rel" in accion:
                    rutas.append(os.path.join(mem, accion["rel"]))
        pdir = os.path.join(mem, "pendientes")
        if os.path.isdir(pdir):
            rutas += [os.path.join(pdir, f) for f in os.listdir(pdir) if f.endswith(".md")]
        carpeta = os.path.join(mem, ".journal", "migrar-tier2", time.strftime("%Y%m%d-%H%M%S"))
        respaldar(mem, sorted(set(rutas)), carpeta)

        escritos, hechos, errores = set(), 0, 0
        for nombre, (lines, plan) in planes.items():
            path = os.path.join(mem, nombre)
            originales = list(lines)
            hechas = []
            for i, _estado, _destino, _tit, accion in plan:
                if accion is None:
                    continue
                try:
                    if nombre == "_pendientes.md":
                        res, err = aplicar_pendiente(jc, mem, lines, i, accion, hoy)
                        if res:
                            lines[i], t3 = res
                            escritos.add(os.path.abspath(t3))
                    else:
                        err = aplicar_tier3(jc, mem, nombre, accion, hoy)
                        if not err:
                            lines[i] = accion["nueva"]
                            escritos.add(os.path.abspath(os.path.join(mem, accion["rel"])))
                except Exception as e:      # una linea rara no deja a medias las demas
                    err = f"ERROR: {type(e).__name__}: {e}; Tier 2 no se toca"
                if err:
                    errores += 1
                    print(f"{nombre}:{i + 1} {err}", file=sys.stderr)
                    continue
                hechas.append((i, accion))
            # Repaso final ANTES de acortar el indice: cada texto sigue en Tier 3 despues de TODAS
            # las escrituras (una posterior al mismo destino, como la sub-vineta que escribe en la
            # fila de su padre, no puede haber borrado una anterior).
            for i, accion in hechas:
                if not sigue_en_tier3(jc, mem, accion):
                    lines[i] = originales[i]
                    errores += 1
                    print(f"{nombre}:{i + 1} ERROR: su texto ya no esta en Tier 3 tras migrar el "
                          f"resto; esta linea no se acorta", file=sys.stderr)
                else:
                    hechos += 1
            if lines != originales:
                jc.atomic_write(path, lines)
                escritos.add(os.path.abspath(path))
        if escritos:
            try:
                jc.guardar_huellas(mem, os.path.join(mem, ".journal"), escritos=sorted(escritos))
            except AttributeError:
                pass
        print(f"candidatos={total} migrables={migrables} no_migrables={total - migrables} "
              f"aplicados={hechos} errores={errores} respaldo={rel(carpeta, mem)}")
        return 1 if errores else 0
    finally:
        if lock is not None:
            lock.release()


if __name__ == "__main__":
    sys.exit(main())
