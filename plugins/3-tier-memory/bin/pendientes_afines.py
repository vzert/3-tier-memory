#!/usr/bin/env python3
"""
3-tier-memory plugin (2.55.0, 2.56.0): pendientes AFINES al `Proximo paso:` de una ficha.

Por que existe: hasta 2.54 el snippet `Como retomar` llevaba un solo item. Un Media que la sesion
dejaba junto a un Alta no volvia a ningun snippet salvo que venciera su `_revisar` (medido sobre
las 8 ultimas fichas de este repo y de otro proyecto: p-f667380493, p-95d33b9363, p-b0b80cfb23 y
p-564b0bdc82 no volvieron nunca). Y un Alta corta no traia nada con que completar la sesion.

Que hace (desde 2.70.0): devuelve hasta 2 pendientes abiertos Alta o Media del hilo PROPIO de la
sesion (ver hilo(): lo que nacio en ella, el paso que recibio, lo que trabajo y los pendientes de
los planes que edito), fuera del `Proximo paso`. Hasta 2.69.x los tomaba de los anclas que cita el
`Proximo paso:` y de sus ligados por `_relacionado:` en cualquier direccion o por plan compartido;
ese arrastre le pasaba a una sesion pendientes de otro hilo (auditoria de otro proyecto,
2026-11-10/11).

Nunca devuelve uno con `_bloqueado:` (salvo que su `_revisar` ya paso, 2.63.32), uno con
`_revisar` futuro (ya tiene su recordatorio de calendario), uno que vence hoy (lo muestra la capa 🔔 de print-pendiente-opcional.py), uno cuyo
texto nombra una fecha ISO posterior a hoy (ver `fecha_futura`) ni uno que ya cita el `Proximo
paso:`. Orden: Alta antes que Media; dentro, el `_creado` mas viejo primero (el que mas tiempo
lleva esperando); a igual fecha, la fila mas arriba. Todo lo demas sale de campos estructurados
(regla 216). En particular NO decide si el paso es "corto": eso no esta en ningun campo, asi que
la linea lo deja dicho como condicion para quien retoma ("si ese paso es corto").

La excepcion de la fecha (2.56.0) es un chequeo de FORMATO, no de significado: una fecha
`AAAA-MM-DD` posterior a hoy en el texto. Caso real (otro proyecto, 2026-10-13): la linea sumo
un pendiente Alta, "revision a 24 h desde el 2026-10-14", sin `_revisar`; el agente que retomo no
pudo hacerlo ese dia. El campo `_revisar` sigue siendo la via principal (Step 3b lo exige); esto
es la red para cuando falta.

Lo usa print-como-retomar.py (la linea `Si ese paso es corto, suma…` dentro del snippet).

Uso directo:  pendientes_afines.py SESSION_FILE [--hoy YYYY-MM-DD]   (las lineas del snippet)
              pendientes_afines.py SESSION_FILE --hilo [--hoy …]   (el hilo en orden, Step 8)

2.57.0: la linea de afines sale del HILO entero (ver "El hilo", mas abajo), no solo de
`_relacionado` al paso, y lleva debajo `quedan N en el hilo: <ids>`.
"""
# sella-huellas: no (solo lee _pendientes.md y la ficha; no escribe nada)
import datetime
import os
import re
import sys

for _flujo in (sys.stdout, sys.stderr):
    if hasattr(_flujo, "reconfigure"):
        _flujo.reconfigure(encoding="utf-8")

PRIORIDAD = {"Alta": 0, "Media": 1}
MAX_AFINES = 2
TEXTO_MAX = 90
ID = re.compile(r"_id:\s*(p-[0-9a-f]{10})(?![0-9a-f])")
ID_CUALQUIERA = re.compile(r"(?<![0-9A-Za-z-])p-[0-9a-f]{10}(?![0-9a-f])")
PLAN_CUALQUIERA = re.compile(r"(?<![0-9A-Za-z-])plan-[A-Za-z0-9][A-Za-z0-9._-]*")
# La hora es opcional (2.123.0) y aqui no cuenta: este script trabaja por dia.
REVISAR = re.compile(r"_revisar:\s*(\d{4}-\d{2}-\d{2})(?: \d{2}:\d{2})?_")
CREADO = re.compile(r"_creado:\s*(\d{4}-\d{2}-\d{2})_")
BLOQUEADO = re.compile(r"—\s*_bloqueado:")
ORIGEN = re.compile(r"_origen:\s*\[\[sessions/([^\]|]+)")
RELACIONADO = re.compile(r"—\s*_relacionado:\s*([^—]*?)_?\s*(?=—|$)")
METADATO = re.compile(r"\s+—\s+_[a-z]+:")
# Una fecha ISO suelta: no la de un slug (`2026-10-14-algo`, `backup_2026-10-14_x`) ni parte de
# un numero mayor. La `T` de un timestamp (`2026-10-14T09:00Z`) si cuenta.
FECHA_ISO = re.compile(r"(?<![\w-])(\d{4}-\d{2}-\d{2})(?![\d_])(?![A-SU-Za-z])(?!-[0-9A-Za-z])")
# El final de un rango ("del 2026-10-01 al 2026-10-14") cuyo inicio ya llego: la ventana esta
# abierta hoy, no es una espera.
INICIO_RANGO = re.compile(r"(\d{4}-\d{2}-\d{2})\s*(?:al|a|hasta|–|—|-)\s*$", re.I)
# Un plazo ("antes del 2026-12-01") se puede cumplir hoy: no es una espera.
PLAZO = re.compile(r"(?:antes\s+del?|a\s+m[aá]s\s+tardar(?:\s+el)?|vence(?:\s+el)?|"
                   r"l[ií]mite:?|plazo:?|deadline:?)\s*$", re.I)


def fecha_futura(texto, hoy):
    """La primera fecha `AAAA-MM-DD` de `texto` posterior a `hoy` que no es un plazo, o None.

    Es la red de 2.56.0 para el trabajo que espera una fecha y no trae `_revisar`. La usan la
    linea de afines (excluye el pendiente) y checkpoint-audit.py (`snippet.proximo_paso`). No ve
    fechas escritas de otra forma ("manana", "14-oct", "tras la revision"): esas siguen
    dependiendo de que el pendiente nazca con `--revisar` o `_bloqueado:`, salvo las dos formas
    de `espera_uso` (2.71.0: "los proximos dias", medir la version recien publicada)."""
    texto = texto or ""
    for m in FECHA_ISO.finditer(texto):
        f = m.group(1)
        antes = texto[max(0, m.start() - 25):m.start()]
        rango = INICIO_RANGO.search(antes)
        if f > hoy and not PLAZO.search(antes) and not (rango and rango.group(1) <= hoy):
            return f
    return None


# La espera de uso real (2.71.0, decision del usuario del 2026-11-12). `fecha_futura` solo ve una
# fecha `AAAA-MM-DD`; la regla 216 dejaba dicho que una espera sin fecha ISO dependia de
# `--revisar`. Caso real (este repo, cierre de 2.70.0 del 2026-11-11): el paso fue "medir con las
# fichas y transcripciones de los proximos dias cuantos choques quedan con 2.70.0", el pendiente
# nacio sin `--revisar`, la auditoria dio HECHO y la sesion siguiente no tenia ni un cierre con
# 2.70.0 que medir. Dos formas, las dos de FORMATO:
#   - tiempo: el paso espera que pasen dias o se junten datos ("los proximos dias", "tras unos
#     dias", "cuando haya cierres").
#   - version recien publicada: el paso pide medir u observar una version `X.Y.Z` que la misma
#     ficha publico (su titulo, o una linea de `## Cambios realizados` que la nombra como version,
#     bump, CHANGELOG, release o publicada). Eso necesita sesiones que arranquen con ella instalada.
# No cuenta lo que la sesion siguiente si puede hacer sola: "tras /reload-plugins", "tras
# reiniciar", "en una sesion nueva" (la sesion siguiente ya es una sesion nueva), ni la prueba
# montada a proposito (PRUEBA_MONTADA). "en 30 dias" tampoco: casi siempre es el rango de los
# datos ("sin fichas en 30 dias"), no una espera (4 de 6 aciertos de tiempo en las fichas reales).
ESPERA_TIEMPO = re.compile(
    r"\bproxim[oa]s\s+(?:\S+\s+)?(?:dias|semanas|cierres|sesiones)\b"
    r"|\bdentro\s+de\s+(?:unos|unas|varios|varias|algunos|algunas|\d+)\s+(?:dias|semanas)\b"
    r"|\b(?:tras|despues\s+de|luego\s+de)\s+(?:unos|unas|varios|varias|algunos|algunas|\d+)\s+"
    r"(?:dias|semanas|cierres|sesiones)\b"
    r"|\b(?:\d+|unos|varios|algunos)\s+dias\s+de\s+(?:uso|datos)\b"
    r"|\bcuando\s+(?:haya|existan|se\s+acumulen|lleguen)\s+(?:\S+\s+){0,2}?"
    r"(?:datos|cierres|sesiones|fichas|transcripciones)\b"
    r"|\b(?:acumular|juntar|reunir)\s+(?:\S+\s+){0,2}?(?:datos|cierres|sesiones|fichas)\b",
    re.I)
VERSION = re.compile(r"(?<![\w.])(\d+\.\d+\.\d+)(?![\w.]*\d)")
# El verbo y la version en la misma clausula (sin `;` ni `—` entre ellos, a menos de 200
# caracteres): "medir con datos de X; en paralelo, adaptar a 2.52.1" no mide 2.52.1.
MIDE_VERSION = re.compile(
    r"\b(?:medir|observar|contar|vigilar|monitorear)\b[^;—]{0,200}?(?<![\w.])(\d+\.\d+\.\d+)(?![\w.]*\d)",
    re.I)
SESION_NUEVA = re.compile(
    r"\btras\s+(?:/reload-plugins|recargar|reiniciar|/plugin)\b|\ben\s+una\s+sesion\s+(?:\S+\s+)?nueva\b",
    re.I)
# Una prueba montada a proposito (un banco, un repo desechable, una suite plantada) se hace ya: no
# espera a que otro use la version. Medido en las fichas reales: 4 de 12 casos de version eran eso.
PRUEBA_MONTADA = re.compile(
    r"\b(?:banco|desechable|sandbox|plantar|plantad[oa]|simular|simulad[oa]|fixture|de\s+prueba)\b", re.I)
PUBLICA_VERSION = re.compile(r"\b(?:version|bump|changelog|release|publicad[oa]|tag)\b", re.I)


def versiones_publicadas(ficha_texto):
    """Las versiones `X.Y.Z` que la ficha dice haber publicado: las de su titulo `# …` y las de una
    linea de `## Cambios realizados` que la nombra como version, bump, CHANGELOG, release o tag."""
    t = _sin_tildes(ficha_texto or "")
    out = set()
    m = re.search(r"^# (.+)$", t, re.M)
    if m:
        out |= set(VERSION.findall(m.group(1)))
    c = re.search(r"^## Cambios realizados[^\n]*\n(.*?)(?=^## |\Z)", t, re.M | re.S)
    if c:
        for l in c.group(1).splitlines():
            if PUBLICA_VERSION.search(l):
                out |= set(VERSION.findall(l))
    return out


def espera_uso(paso, ficha_texto=""):
    """Por que `paso` espera uso real o tiempo y no se puede hacer en la sesion siguiente, o None.

    Red de FORMATO (ver ESPERA_TIEMPO). La usa checkpoint-audit.py (`snippet.proximo_paso`, SALTADO
    desde DESDE_ESPERA_USO) y journal-emit.py (aviso al nacer un pendiente sin `--revisar`).
    `ficha_texto=None` es "no hay ficha todavia" (un `pendiente.add` que corre antes de que exista
    la ficha de su `--origen`, como el del caso real): entonces cualquier version que el texto mida
    cuenta, y el motivo lo dice como pregunta. Solo journal-emit, que solo avisa, la llama asi."""
    p = _sin_tildes(paso or "")
    if SESION_NUEVA.search(p):
        return None
    m = ESPERA_TIEMPO.search(p)
    if m:
        return f"espera que pase el tiempo o se junten datos (\"{m.group(0).strip()}\")"
    if not PRUEBA_MONTADA.search(p):
        medidas = set(MIDE_VERSION.findall(p))
        if ficha_texto is None:
            if medidas:
                return (f"mide u observa {', '.join(sorted(medidas))}: si es la version que publica "
                        "esta sesion, hacen falta sesiones que arranquen con ella instalada")
            return None
        nuevas = sorted(medidas & versiones_publicadas(ficha_texto))
        if nuevas:
            return (f"mide u observa {', '.join(nuevas)}, que publico esta misma sesion: hacen falta "
                    "sesiones que arranquen con esa version instalada")
    return None


# El marco del `Proximo paso` (2.60.0, p-88a7cc28c2 + p-3d1c7ab131, research
# hilo-pendientes-relacionados-medicion, Anexo 2). Redes de FORMATO, no juicio: lo que avisan es un
# POR-DISENO que el hook de cierre pone en la revision, nunca un SALTADO (decision del usuario del
# 2026-10-14). La via principal de una espera sigue siendo `_bloqueado:` (regla 216).
# Una espera escrita solo en el texto: el paso depende de que otro decida, responda o actue.
# Medido en 163 snippets con respuesta util (de 211): 27 % de problema contra 8 % de un paso
# limpio. Se busca sin tildes.
# `decidir con el usuario` dejo de ser senal en 2.62.11: es la forma que Step 8 pide para el paso que
# pone delante una decision del usuario, y el aviso le decia al agente que lo bloqueara, que es justo
# como el snippet salio `Ninguno` en proyecto-vps (p-9a2f3e5c68). `decidir con <otro>` sigue siendo
# senal: puede ser un tercero, y el aviso ya dice que una decision del usuario no es espera. Un
# `usuario` con apellido (`usuario externo`, `usuario final`, `usuario-final`, `usuario del
# cliente`) es un tercero y sigue avisando. Un complemento que no nombra a otro (`usuario de la
# tienda`, `del equipo`, `usuario finalmente`) no lo vuelve tercero (p-c501ad10c6): `de/del` solo
# avisa cuando lo sigue cliente, proveedor, tercero u otr(o/a), directamente o tras un articulo
# (`usuario de la otra empresa`, `de los clientes`; p-c0e7c422cb), y `final` solo como palabra entera.
ESPERA_AJENA = re.compile(
    r"\bsi\s+(?:\S+\s+){1,2}(?:lo\s+|la\s+)?(?:decide|aprueba|autoriza|confirma|acepta|quiere|da el ok)\b"
    r"|\bdecidir\s+con\s+(?!(?:el\s+)?usuario\b(?!\s*-|\s+(?:extern|final\b|ajen|client|del?\s+(?:(?:la|el|los|las)\s+)?(?:client|proveedor|tercer|otr))))\S+"
    r"|\b(?:pedir(?:le)?|solicitar)\s+(?:el\s+|su\s+)?(?:permiso|autorizacion|aprobacion|ok|visto bueno)\b"
    r"|\b(?:cuando|en cuanto|una vez que|hasta que|despues de que)\s+(?:\S+\s+){1,3}?"
    r"(?:responda|conteste|apruebe|decida|autorice|confirme|actualice|publique)\b"
    r"|\besperar\s+(?:a\s+|la\s+|el\s+|que\s+|su\s+)?(?:respuesta|decision|aprobacion|confirmacion|"
    r"autorizacion|visto bueno|ok)\b"
    r"|\brevisar\s+si\s+(?:\S+\s+){1,3}?(?:respondio|contesto|actuo|actualizo|aprobo|decidio)\b",
    re.I)
# Una lista "(1)… (2)…" o "(a)… (b)…" dentro del paso: varias tareas o comprobaciones previas.
ITEM_LISTA = re.compile(r"\((?:[1-9]|[a-e])\)")
# "ver tambien p-…" es una referencia, no un segundo objetivo (asi se conto en el Anexo 2).
VER_TAMBIEN = re.compile(r"\bver\s+tambi[eé]n\b.*", re.I | re.S)
ID_P = re.compile(r"\bp-[0-9a-f]{10}\b")
LARGO_AVISO = 600


def _sin_tildes(s):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def senales_marco(paso):
    """Las senales del marco que trae el texto de un `Proximo paso` (sin su etiqueta), en orden.

    Cada una es una cadena para el aviso. Vacia = el paso no trae ninguna. Es formato: un paso que
    espera a alguien con otras palabras no sale, y uno que nombra una espera ya resuelta si."""
    paso = (paso or "").strip()
    out = []
    m = ESPERA_AJENA.search(_sin_tildes(paso))
    if m:
        out.append(f"espera una decision o accion de fuera de la sesion (\"{m.group(0).strip()}\"): "
                   "si es asi, el pendiente lleva `_bloqueado:` y no va en el paso; una decision "
                   "del usuario no es espera: escribe el paso como `decidir con el usuario <que>`")
    ids = sorted(set(ID_P.findall(VER_TAMBIEN.sub("", paso))))
    if len(ids) >= 2:
        out.append(f"junta {len(ids)} pendientes ({', '.join(ids)}): un paso es un objetivo; el "
                   "resto del hilo va en la linea de extras")
    if len(set(ITEM_LISTA.findall(paso))) >= 2:
        out.append("trae una lista (1)… (2)…: varias tareas o comprobaciones previas; las "
                   "comprobaciones van a `## Estado` de la ficha")
    if len(paso) > LARGO_AVISO:
        out.append(f"mide {len(paso)} caracteres (guia: unos 300): el porque y el estado van a la "
                   "ficha, no al paso")
    return out


def seccion_retomar(ficha_texto):
    """El cuerpo de `## Como retomar`, o "" si la ficha no la tiene."""
    m = re.search(r"^## Como retomar[^\n]*\n(.*?)(?=^## |\Z)", ficha_texto, re.M | re.S)
    return m.group(1) if m else ""


def proximo_paso(ficha_texto):
    """La linea `Proximo paso:` de `## Como retomar`, o None."""
    for l in seccion_retomar(ficha_texto).splitlines():
        s = l.strip().strip("*").strip().lower()
        if s.startswith(("proximo paso:", "próximo paso:")):
            return l
    return None


def lecturas_plan(cita):
    """Todas las lecturas de una cita `plan-…` sacada de prosa o de una celda, la mas larga primero.

    Un slug valido puede terminar en `.`, `-` o `_` (journal-emit lo acepta), y una cita puede
    llevar `.md` y despues el punto de la frase. Ningun regex sabe donde acaba el slug, asi que se
    generan TODAS las lecturas que salen de aplicar, en cualquier orden y hasta agotarlas, dos
    recortes: quitar un signo final y quitar un `.md` final. `plan-a-.md.` da `plan-a-.md.`,
    `plan-a-.md`, `plan-a-` y `plan-a`. La usan esta linea de afines y
    plan-siguiente-hermano.py: una sola definicion (2.55.0; dos copias distintas de esta logica
    dieron tres rondas de adversario seguidas)."""
    vistas, cola = [], [cita]
    while cola:
        v = cola.pop(0)
        if v in vistas or len(v) <= len("plan-") or not v.startswith("plan-"):
            continue
        vistas.append(v)
        if v[-1] in "._-":
            cola.append(v[:-1])
        if v.endswith(".md"):
            cola.append(v[:-3])
    return sorted(vistas, key=len, reverse=True)


def canonica(cita):
    """La lectura mas corta de `lecturas_plan` (sin signos ni `.md` finales), o None."""
    lect = lecturas_plan(cita)
    return lect[-1] if lect else None


def anclas(linea):
    """(ids, planes) que cita la linea. Un `plan-x.md` cuenta como `plan-x`.

    Un slug valido puede terminar en `-`, `.` o `_` (journal-emit lo acepta), y en prosa un `.`
    final suele ser el punto de la frase: se toman las DOS lecturas. Un ancla de mas solo casa
    con un pendiente que cite exactamente ese valor, asi que sobra sin dano."""
    if not linea:
        return set(), set()
    planes = set()
    for p in PLAN_CUALQUIERA.findall(linea):
        planes.update(lecturas_plan(p))
    return set(ID_CUALQUIERA.findall(linea)), planes


def pendientes(path):
    """[{id, texto, prio, creado, revisar, bloqueado, rel, origen, fila}] de las lineas `- [ ]`."""
    out, prio = [], None
    with open(path, encoding="utf-8") as fh:
        for n, l in enumerate(fh):
            s = l.strip()
            m_h = re.match(r"^##\s+(alta|media|baja)\b", s, re.I)
            if m_h:
                prio = m_h.group(1).capitalize()
                continue
            if s.startswith("## "):
                prio = None
                continue
            if not s.startswith("- [ ]"):
                continue
            m_id = ID.search(s)
            if not m_id:
                continue
            m_rel = RELACIONADO.search(s)
            rel = {x.strip() for x in m_rel.group(1).split(",") if x.strip()} if m_rel else set()
            rev, cre, ori = REVISAR.search(s), CREADO.search(s), ORIGEN.search(s)
            out.append({"id": m_id.group(1), "texto": METADATO.split(s[5:].strip(), 1)[0].strip(),
                        "prio": prio, "creado": cre.group(1) if cre else "9999-99-99",
                        "revisar": rev.group(1) if rev else None,
                        "bloqueado": bool(BLOQUEADO.search(s)), "rel": rel,
                        "origen": ori.group(1).strip() if ori else None, "fila": n})
    return out


# --- El hilo (2.57.0, p-b282a8cfc4) -----------------------------------------------------------
# Decidido por el usuario el 2026-10-13 sobre la medicion de research/hilo-pendientes-relacionados-
# medicion: la linea de afines de 2.55.0 dependia solo de `_relacionado`, y ese campo estaba en 3 de
# 617 pendientes. Lo que se perdia no era el paso: era el paso recibido que no se cerraba (se caia
# del snippet siguiente y no volvia, 8 casos), los hermanos que se separaban (61 de 119 sesiones) y
# las Bajas (57-73 % nunca volvian). Las cinco piezas:
#   (1) liga al nacer: journal-emit `pendiente.add` liga cada pendiente nuevo a los ids del
#       `Proximo paso` que la sesion recibio (`paso_recibido_de`), sin criterio del agente; y
#       (2.66.1) si el paso que la sesion ESCRIBE es uno de sus pendientes nuevos, marcar-retomar.py
#       liga a el los demas nuevos de la sesion que no tengan
#       `_relacionado` (Step 8a2);
#   (2) hilo = el trabajo PROPIO de la sesion (2.70.0, ver hilo()): lo que nacio en ella, el
#       paso que recibio, lo que trabajo y los pendientes de los planes que edito. Hasta 2.69.x
#       entraban tambien lo heredado no tocado, el paso que la ficha escribe y los vecinos por
#       `_relacionado`, y eso le pasaba a una sesion pendientes de otro hilo;
#   (3) orden: prioridad; en empate el nuevo antes que el resto (sin la prioridad "saltado 2+
#       sesiones", que se quito en 2.70.0);
#   (4) el paso recibido que no se cerro sigue en el hilo;
#   (5) hasta 2 extras (Alta > Media > Baja; la Baja solo cuando no queda Alta ni Media) y una linea
#       `quedan N en el hilo: <ids>` con el resto.
# Lo que la sesion recibio y lo que trabajo NO se lee aqui de la transcripcion: se lee del sello que
# stamp-hilo.py deja en el frontmatter de la ficha (`hilo_paso`, `hilo_trabajados`, `hilo_planes`). El hook de
# cierre vuelve a correr print-como-retomar.py en otro entorno; si esto leyera la transcripcion, su
# salida podria no ser la del Step 8b.

PRIORIDAD_HILO = {"Alta": 0, "Media": 1, "Baja": 2}
EXTRAS_PREFIJO = "Si ese paso es corto, suma"
QUEDAN = re.compile(r"^quedan\s+\d+\s+en\s+el\s+hilo\b", re.I)
# Las etiquetas del snippet de Step 8a. Un campo va desde su etiqueta hasta la siguiente o hasta
# una linea en blanco: los snippets viejos parten el `Proximo paso` en varias lineas (medido: 4 de
# los 10 pasos "mas cortos" eran cortes si se leia solo la primera).
ETIQUETA = re.compile(r"^\s*\**\s*(retomamos:|tarea principal:|lee\s|pr[oó]ximo paso:|"
                      r"pr[oó]xima acci[oó]n:|no repitas:|terminas cuando:|antes de actuar|"
                      r"si ese paso es corto|quedan\s+\d+\s+en\s+el\s+hilo|"
                      # F5 entrega 2: el prompt del recordatorio de calendario (Step 8c) lleva
                      # `Tarea principal:` seguida de `Contexto:` y `Comprueba: … Despues: p-…`;
                      # sin cortar ahi, los ids de `Comprueba` entraban en `hilo_paso`.
                      r"contexto:|comprueba:)", re.I)
LEE_FICHA = re.compile(r"memory/sessions/([^\s`)\]]+?)\.md")

# --- El cierre de una linea (F5 del plan de hilos, entrega 1) ---------------------------------
# Diseno [[research/diseno-cierre-hilos-f3]] §3.3, aprobado por el usuario el 2026-12-02: si hoy no hay
# nada que hacer, `## Como retomar` es UNA linea sin bloque que empieza por el estado del hilo.
# Hasta F5 la unica forma era `Ninguno — …`, y `Ninguno` escondia trabajo aparcado (H1). Las cuatro
# formas son estas; `Ninguno` queda solo para el hilo cerrado. Las lee checkpoint-audit.py (las
# guardias del colapso); print-como-retomar.py imprime cualquier linea sin bloque igual, asi que no
# la necesita. Se compara sin tildes, sin mayusculas y con los espacios colapsados.
FORMAS_UNA_LINEA = (("ninguno", "ninguno"), ("aparcado hasta ", "aparcado"),
                    ("esperando a ", "esperando"), ("lo lleva otra sesion", "otra_sesion"))
# Lo que cada forma tiene que llevar, ademas de su palabra (§3.3 del diseno). Sin esto, `Aparcado
# hasta mañana` o `Lo lleva otra sesión` sin la ficha pasaban por buenas (adversario externo de F5):
#   aparcado    -> la fecha de vuelta, `AAAA-MM-DD`, justo tras `hasta`;
#   esperando   -> la fecha en que mirar si ya llego: `revisar AAAA-MM-DD` (otra fecha, p. ej. la de
#                  envio, no dice cuando volver);
#   otra_sesion -> la ficha de esa sesion, `[[sessions/<ficha>]]`, con nombre.
# Y una etiqueta del snippet escondida debajo cuenta tambien tras una vineta o un numero
# (`- Proximo paso: …`, `1. Proximo paso: …`). Adversario externo de F5, rondas 1 y 2.
FECHA_TRAS_HASTA = re.compile(r"^aparcado hasta \d{4}-\d{2}-\d{2}(?![\d])")
FECHA_REVISAR = re.compile(r"\brevisar:? \d{4}-\d{2}-\d{2}(?![\d])")
FICHA_SESION = re.compile(r"\[\[sessions/[^\]\s|]+")
VINETA = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
# F5 entrega 2 (p-891d36d7bd): el texto de la plantilla sin rellenar (`<quién>`, `<hilo>`,
# `[[sessions/<ficha>]]`, `AAAA-MM-DD`). `Lo lleva otra sesión — … en [[sessions/<ficha>]]` pasaba
# FICHA_SESION y la linea salia por buena sin nombrar a nadie.
# Marcadores de plantilla (Step 8a, 8c, §3.3 del diseno): cualquier `<…>` de varias palabras (el
# HTML no lleva espacios sin `=` ni comillas) y los de una palabra que usan las plantillas. Una lista
# cerrada de una sola palabra, no cualquier `<palabra>`: `<head>` en un snippet real no es plantilla
# (revisor r1 de 2.79.0); y no solo esa lista: `<lo que falte decir en media linea>` (revisor r2).
# test-tarea-principal.sh saca los marcadores de la plantilla y comprueba que todos casan.
PLANTILLA = re.compile(r"<[a-záéíóúñ][a-záéíóúñ0-9-]*(?: [a-záéíóúñ0-9-]+)+>|"
                       r"<(?:qui[eé]n|hilo|tarea|id|ids|ficha|qu[eé]|estado|plan|n|fecha|slug|recibido|"
                       r"proyecto|nombre|motivo|padre|mes|basename|x)>|\bAAAA-MM-DD\b", re.I)


def forma_una_linea(seccion):
    """La forma del cierre de una linea (`ninguno`, `aparcado`, `esperando`, `otra_sesion`), o None
    si la seccion `## Como retomar` tiene bloque de codigo, esta vacia, empieza por otra cosa, le
    falta el dato de su forma (fecha, ficha), o esconde debajo otra etiqueta del snippet (un
    `Proximo paso:` en la segunda linea no es una linea de estado: es un paso sin bloque)."""
    s = (seccion or "").strip()
    if not s or "```" in s:
        return None
    if any(ETIQUETA.match(VINETA.sub("", l)) for l in s.splitlines()[1:]):
        return None
    crudo = s
    if PLANTILLA.search(crudo):
        return None
    s = " ".join(_sin_tildes(s.replace("*", "")).lower().split())
    for prefijo, forma in FORMAS_UNA_LINEA:
        if not s.startswith(prefijo):
            continue
        if forma == "aparcado" and not FECHA_TRAS_HASTA.match(s):
            return None
        if forma == "esperando" and not FECHA_REVISAR.search(s):
            return None
        if forma == "otra_sesion" and not FICHA_SESION.search(crudo):
            return None
        return forma
    return None


def campo(snippet, inicio):
    """El texto del campo cuya etiqueta empieza por `inicio` (minusculas), o None."""
    lineas = (snippet or "").splitlines()
    for i, l in enumerate(lineas):
        s = l.strip().strip("*").strip().lower()
        if not s.startswith(inicio):
            continue
        out = [l.strip()]
        for sig in lineas[i + 1:]:
            if not sig.strip() or ETIQUETA.match(sig):
                break
            out.append(sig.strip())
        return " ".join(out)
    return None


SIGUE = re.compile(r"\bcerrad[oa]s?\b[^\n]*?\bsigue\b", re.I)
CERRADA = re.compile(r"\bcerrad[oa]s?\b", re.I)


def tarea_viva(linea):
    """La parte de `Tarea principal:` que nombra el trabajo abierto. Con el estado `cerrada; sigue
    <id>` (diseno de F3 §3.1) el id de antes de `sigue` ya se cerro: el hilo sigue en el de despues.
    Solo con `cerrada`/`cerrado` delante: un `sigue aparcada …` no corta nada. Si tras ese `sigue`
    no hay ningun id ni plan, la linea entera (no se pierde el ancla)."""
    if not linea:
        return linea
    partes = SIGUE.split(linea)
    if len(partes) > 1:
        ids, planes = anclas(partes[-1])
        if ids or planes:
            return partes[-1]
    return linea


def recibido(snippet):
    """Lo que trae un snippet `Retomamos:`: {paso, hoy, recibidos, heredados, retoma}.

    paso      = ids `p-…` y `plan-…` (canonicos) de la TAREA PRINCIPAL: la linea `Tarea principal:`
                si cita alguno (F5, diseno de F3 §3.1); si no, el `Proximo paso` (o `Proxima
                accion`), como hasta 2.74.x;
    hoy       = con `Tarea principal:`, los ids del `Proximo paso` (lo hacible hoy, que puede ser
                otra cosa: caso 3 del diseno). Sin ella, []: el paso ya es la tarea principal;
    recibidos = paso + hoy, sin repetir: todo lo que la sesion recibio como trabajo;
    heredados = ids `p-…` de la tarea principal, de la linea de extras y de `quedan N en el hilo`;
    retoma    = el slug de la ficha que el snippet manda leer (la sesion que lo escribio); lo usa
                stamp-hilo.py para leer los `hilo_saltos` de esa ficha."""
    paso = campo(snippet, "proximo paso:") or campo(snippet, "próximo paso:") \
        or campo(snippet, "proxima accion:") or campo(snippet, "próxima acción:")
    if paso is None:
        # El prompt de un recordatorio de calendario (Step 8c) no trae `Proximo paso:`: su id va en
        # `Retomamos: … _id: p-…_`. Sin esto la sesion quedaba sin sello y su hilo solo tenia lo que
        # nacia en ella (caso real de otro proyecto, 2026-10-15). Solo esa
        # linea: las de abajo (`Contexto:`, `Comprueba: … Despues: <otro id>`) no son etiquetas del
        # snippet y `campo` las juntaria.
        paso = next((l for l in (snippet or "").splitlines()
                     if l.strip().strip("*").strip().lower().startswith("retomamos:")), None)
    ids_paso, planes = anclas(paso)
    hoy = []
    # F5: el `Proximo paso` es lo de hoy y puede no ser la tarea principal (caso 3 del diseno de F3:
    # sellarlo como paso recibido repetia H2 en el sello). Un `Tarea principal:` sin ids no cambia
    # nada: no hay de donde anclar el hilo.
    ids_tp, planes_tp = anclas(tarea_viva(campo(snippet, "tarea principal:")))
    if ids_tp or planes_tp:
        hoy = sorted(ids_paso) + sorted({canonica(x) for x in planes if canonica(x)})
        ids_paso, planes = ids_tp, planes_tp
    planes_c = sorted({canonica(x) for x in planes if canonica(x)})
    heredados = set(ids_paso)
    for inicio in ("si ese paso es corto", "quedan"):
        heredados |= anclas(campo(snippet, inicio))[0]
    m = LEE_FICHA.search(snippet or "")
    paso_l = sorted(ids_paso) + planes_c
    # Caso 2 del diseno: la tarea principal ES el paso de hoy. Lo que ya esta en `paso` no se repite
    # en `hoy`, asi que ese snippet se sella igual que uno sin `Tarea principal:`.
    hoy = [x for x in hoy if x not in paso_l]
    return {"paso": paso_l, "hoy": hoy, "recibidos": paso_l + hoy,
            "heredados": sorted(heredados), "retoma": m.group(1) if m else None}


def frontmatter(texto):
    """{clave: valor} del frontmatter `---` de una ficha ({} si no tiene)."""
    if not (texto or "").startswith("---"):
        return {}
    fin = texto.find("\n---", 3)
    if fin == -1:
        return {}
    out = {}
    for l in texto[3:fin].splitlines():
        if ":" in l and not l.startswith((" ", "\t")):
            k, v = l.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def lista(valor):
    return [x.strip() for x in (valor or "").split(",") if x.strip()]


def saltos(valor):
    """`p-a=1, p-b=2` → {p-a: 1, p-b: 2}."""
    out = {}
    for x in lista(valor):
        k, _, n = x.partition("=")
        if n.strip().isdigit():
            out[k.strip()] = int(n)
    return out


def sello(ficha_texto):
    """El sello de stamp-hilo.py: (paso, heredados, saltos). Vacio si la ficha no lo tiene."""
    fm = frontmatter(ficha_texto)
    return lista(fm.get("hilo_paso")), lista(fm.get("hilo_heredados")), saltos(fm.get("hilo_saltos"))


def recibidos_sello(ficha_texto):
    """Todo lo que la sesion recibio segun su sello: `hilo_paso` (la tarea principal) y, desde F5,
    `hilo_hoy` (el `Proximo paso` recibido cuando era otra cosa), sin repetir. Lo usan los que
    preguntan "¿esto lo recibio la sesion?" (el hilo, marcar-retomar, snippet-vigente, el audit)."""
    fm = frontmatter(ficha_texto)
    paso = lista(fm.get("hilo_paso"))
    return paso + [x for x in lista(fm.get("hilo_hoy")) if x not in paso]


def hacible(p, hoy):
    """Se puede hacer en la sesion siguiente: sin `_revisar` de hoy o futuro (tiene su
    recordatorio), sin una fecha `AAAA-MM-DD` futura en el texto, y sin `_bloqueado` salvo que su
    `_revisar` ya haya pasado (2.63.32): entonces el paso es mirar si ya llego lo que esperaba. Un
    bloqueado sin `_revisar` (anterior a 2.63.32) sigue fuera."""
    if p["prio"] not in PRIORIDAD_HILO:
        return False
    if p["bloqueado"] and not (p["revisar"] and p["revisar"] < hoy):
        return False
    if p["revisar"] and p["revisar"] >= hoy:
        return False
    return not fecha_futura(p["texto"], hoy)


def hilo(ficha_texto, pend_path, slug=None, hoy=None):
    """Los pendientes hacibles del hilo PROPIO de la ficha, en el orden de la regla (3). [] sin datos.

    Desde 2.70.0 (decision del usuario del 2026-11-11, auditoria de otro proyecto del 2026-11-10/11)
    el hilo es solo el trabajo de la sesion:
      - lo que nacio en ella (`_origen` = la ficha);
      - el `Proximo paso` que recibio en su snippet (`hilo_paso`): era su tarea, aunque sus
        comandos no nombren el id (medido: 2 de 2 continuaciones reales no lo nombraban);
      - lo que trabajo (`hilo_trabajados`, de stamp-hilo.py: lo creo, lo pidio el usuario, lo
        corrigio o cerro, o edito fuera de memory/ un archivo cuya ruta lo nombra y no es temporal
        (.goalspec/, scratchpad, el temp del sistema), fuera del cierre);
      - los pendientes de los planes que edito (`hilo_planes`) o que recibio como paso.
    Ya NO entran: el paso que la propia ficha escribe (hacia circular el chequeo: un paso ajeno
    quedaba "en el hilo" por estar escrito), los extras y `quedan N` heredados que la sesion no
    toco, los vecinos por `_relacionado` y los planes de cualquier pieza ligada. Tampoco hay
    prioridad para el heredado "saltado 2+ sesiones": en el caso real hizo que una sesion de
    secretos de n8n propusiera como paso rotar llaves IAM, que nunca toco, y dos ventanas
    terminaron sobre el mismo pendiente."""
    hoy = hoy or datetime.date.today().isoformat()
    if not os.path.isfile(pend_path):
        return []
    todos = pendientes(pend_path)
    # F5: tambien `hilo_hoy`, el `Proximo paso` recibido junto a una `Tarea principal:` distinta.
    paso_rec = recibidos_sello(ficha_texto)
    _heredados = sello(ficha_texto)[1]  # no entran (2.70.0); la mutacion hilo-con-heredados los suma
    fm = frontmatter(ficha_texto)
    trabajados = set(lista(fm.get("hilo_trabajados")))
    nuevos = {p["id"] for p in todos if slug and p["origen"] == slug}
    miembros = nuevos | trabajados | {x for x in paso_rec if x.startswith("p-")}
    planes = set(lista(fm.get("hilo_planes"))) | {x for x in paso_rec if x.startswith("plan-")}
    planes = {canonica(x) or x for x in planes}
    if planes:
        for p in todos:
            if {canonica(x) or x for x in p["rel"] if x.startswith("plan-")} & planes:
                miembros.add(p["id"])

    out = [p for p in todos if p["id"] in miembros and hacible(p, hoy)]
    for p in out:
        # 1 = nuevo, 2 = del hilo sin ser nuevo (lo lee checkpoint-audit.py). El 0 ("heredado
        # saltado 2+ sesiones") ya no sale desde 2.70.0.
        p["grupo"] = 1 if p["id"] in nuevos else 2
    out.sort(key=lambda p: (PRIORIDAD_HILO[p["prio"]], p["grupo"], p["creado"], p["fila"]))
    return out


# --- La tarea principal (F5 del plan de hilos, entrega 2) --------------------------------------
# Diseno [[research/diseno-cierre-hilos-f3]] §2, §3.1 y §6, aprobado por el usuario el 2026-12-02: la
# tarea principal es el HILO anclado en el paso recibido (`hilo_paso`). El cierre la nombra siempre
# salvo con el hilo cerrado, con su estado; lo hacible hoy va aparte en `Proximo paso`. Estas
# funciones son puras (reciben la lista de pendientes, no la leen): las usa checkpoint-audit.py
# (`snippet.tarea_principal`, que bloquea) y el replay del criterio de cierre de F5, que les pasa el
# estado de los pendientes en la fecha de cada cierre (reconstruido del journal), no el de hoy.
ESTADO_CON_FECHA = re.compile(r"\baparcad[oa]s? hasta \d{4}-\d{2}-\d{2}|\besperando\b.*?\brevisar:? "
                              r"\d{4}-\d{2}-\d{2}|\bla lleva\b|\blo lleva otra sesion\b", re.I)
FECHA_DE_LINEA = re.compile(r"^aparcado hasta (\d{4}-\d{2}-\d{2})|\brevisar:? (\d{4}-\d{2}-\d{2})")


def miembros_abiertos(ficha_texto, todos, slug=None, amplio=False):
    """Los pendientes ABIERTOS del hilo de la ficha, en cualquier estado (con fecha, bloqueados,
    hacibles): mismos miembros que hilo() pero sin el filtro de hacible(), porque una tarea aparcada
    sigue siendo del hilo. `todos` = la lista de pendientes() (o la del replay, con el estado de la
    fecha). Con `amplio`, tambien los que citan en `_relacionado` un pendiente recibido (§2 del
    diseno: «por `_relacionado` o paraguas»; 2.70.0 lo saco de hilo(), asi que se mide aparte)."""
    recibidos = set(recibidos_sello(ficha_texto))
    fm = frontmatter(ficha_texto)
    ids_rec = {x for x in recibidos if x.startswith("p-")}
    planes_rec = {canonica(x) or x for x in recibidos if x.startswith("plan-")}
    planes_rec |= {canonica(x) or x for x in lista(fm.get("hilo_planes"))}
    propios = ids_rec | set(lista(fm.get("hilo_trabajados")))
    out = []
    for p in todos:
        planes_p = {canonica(x) or x for x in p["rel"] if x.startswith("plan-")}
        es = (p["id"] in propios or (slug is not None and p["origen"] == slug)
              or bool(planes_p & planes_rec) or (amplio and bool(p["rel"] & ids_rec)))
        if es:
            out.append(p)
    return out


def vuelta(p, hoy):
    """Cuando vuelve un pendiente abierto: ('hoy', hoy) si es hacible; ('esperando', revisar) si esta
    bloqueado; ('aparcado', fecha) si tiene `_revisar` futuro o una fecha futura en el texto."""
    if hacible(p, hoy):
        return "hoy", hoy
    if p["bloqueado"]:
        return "esperando", p["revisar"]
    return "aparcado", p["revisar"] if p["revisar"] and p["revisar"] >= hoy else fecha_futura(p["texto"], hoy)


def estado_hilo(ficha_texto, todos, slug=None, hoy=None, amplio=False):
    """{abiertos, forma, fecha, id, empates}: la forma que toca al cierre segun el estado del hilo.
    forma = `ninguno` (nada abierto del hilo), `hoy` (algo hacible: va un bloque), o la del hijo que
    vuelve antes (regla 6 de §3.1): `aparcado` / `esperando`, con su fecha y su id.
    empates (2.87.0, d93): las formas (`aparcado`/`esperando`) de todos los hijos que vuelven esa
    misma fecha. Con un aparcado y un esperando el mismo dia las dos son ciertas y las dos valen; hasta
    2.86 solo valia la primera por orden alfabetico (p-30c927d042)."""
    hoy = hoy or datetime.date.today().isoformat()
    abiertos = miembros_abiertos(ficha_texto, todos, slug, amplio)
    if not abiertos:
        return {"abiertos": [], "forma": "ninguno", "fecha": None, "id": None, "empates": set()}
    vueltas = sorted(((vuelta(p, hoy), p["id"]) for p in abiertos),
                     key=lambda v: (v[0][0] != "hoy", v[0][1] or "9999-99-99", v[0][0]))
    (forma, fecha), pid = vueltas[0]
    empates = {f for (f, d), _ in vueltas if fecha and d == fecha and f in ("aparcado", "esperando")}
    return {"abiertos": [p["id"] for p in abiertos], "forma": forma, "fecha": fecha, "id": pid,
            "empates": empates}


def revisar_tarea_principal(seccion, ficha_texto, todos, slug=None, hoy=None):
    """(estado, detalle, lineas, corrige) del cierre frente a la tarea principal (§6 del diseno).
    estado = `ok`, `bloquea` o `no_aplica`. Mecanico sobre ids y fechas: nunca compara palabras."""
    hoy = hoy or datetime.date.today().isoformat()
    sec = seccion or ""
    paso_sellado = sello(ficha_texto)[0]
    ids_rec = {x for x in paso_sellado if x.startswith("p-")}
    planes_rec = {canonica(x) or x for x in paso_sellado if x.startswith("plan-")}
    objetivo = frontmatter(ficha_texto).get("hilo_objetivo")
    if not (ids_rec or planes_rec or objetivo):
        return "no_aplica", "la sesion no recibio paso ni guarda su primera orden", [], ""
    eh = estado_hilo(ficha_texto, todos, slug, hoy)
    del_hilo = set(eh["abiertos"]) | ids_rec
    hilo_abierto = bool(eh["abiertos"]) or bool(planes_rec)
    sugerida = {"ninguno": "`Ninguno — <hilo> cerrado: …`",
                "hoy": "un bloque con `Tarea principal:` y el `Proximo paso` de hoy",
                "aparcado": f"`Aparcado hasta {eh['fecha']} — <hilo>: <tarea> ({eh['id']})`",
                "esperando": f"`Esperando a <quien> (revisar {eh['fecha']}) — <hilo>: <tarea> ({eh['id']})`"
                }[eh["forma"]]
    cita = lambda ids, planes: bool(ids & ids_rec) or bool({canonica(x) or x for x in planes} & planes_rec)
    if "```" not in sec:
        forma = forma_una_linea(sec)
        if forma is None or not (ids_rec or planes_rec):
            return "no_aplica", "no es una linea de estado, o no hay paso recibido con id", [], ""
        if forma == "ninguno":
            if eh["abiertos"]:
                return ("bloquea", f"`Ninguno` con {len(eh['abiertos'])} pendiente(s) abierto(s) del hilo",
                        eh["abiertos"], f"el hilo no esta cerrado: escribe {sugerida}")
            return "ok", "`Ninguno` con el hilo cerrado", [], ""
        ids_l, planes_l = anclas(sec)
        if not (cita(ids_l, planes_l) or ids_l & del_hilo):
            return ("bloquea", "la linea de estado no nombra la tarea principal",
                    [f"recibio {', '.join(sorted(ids_rec | planes_rec))}"],
                    "cita el paso recibido, o `<recibido> cerrado; sigue <id>` con el pendiente del hilo que sigue")
        if forma in ("aparcado", "esperando") and eh["forma"] in ("aparcado", "esperando") and eh["fecha"]:
            plano = " ".join(_sin_tildes(sec.replace("*", "")).lower().split())
            m = FECHA_DE_LINEA.search(plano)
            fecha_l = m and (m.group(1) or m.group(2))
            if forma not in (eh["empates"] or {eh["forma"]}) or fecha_l != eh["fecha"]:
                return ("bloquea", "la linea de estado no lleva el estado del hijo que vuelve antes",
                        [f"vuelve antes {eh['id']}: {eh['forma']} {eh['fecha']}; la linea dice {forma} {fecha_l}"],
                        f"empieza por {sugerida}")
        return "ok", f"linea de estado `{forma}` que nombra la tarea principal", [], ""
    tp = campo(sec, "tarea principal:")
    if tp is None:
        if (ids_rec or planes_rec) and not hilo_abierto:
            return "ok", "sin `Tarea principal:` con el hilo cerrado", [], ""
        return ("bloquea", "el bloque no lleva `Tarea principal:` y el hilo sigue abierto",
                eh["abiertos"] or [f"hilo_objetivo: {objetivo}"],
                "anade `Tarea principal: <que> (<id>) — <estado>` (Step 8a)")
    if PLANTILLA.search(tp):
        return ("bloquea", "`Tarea principal:` trae el texto de la plantilla sin rellenar", [tp],
                "rellena que, id y estado")
    if not (ids_rec or planes_rec):
        return "ok", "`Tarea principal:` presente (sesion sin paso con id)", [], ""
    ids_tp, planes_tp = anclas(tp)
    if not cita(ids_tp, planes_tp):
        return ("bloquea", "`Tarea principal:` no cita el paso recibido (H2: otro trabajo subio a su lugar)",
                [f"recibio {', '.join(sorted(ids_rec | planes_rec))}; la linea cita "
                 f"{', '.join(sorted(ids_tp | planes_tp)) or 'nada'}"],
                "la tarea principal es el paso recibido: citalo, o `<recibido> cerrada; sigue <id del hilo>`")
    viva = tarea_viva(tp)
    if viva is not tp:
        ids_v = anclas(viva)[0]
        # El que sigue puede ser el paraguas o un pendiente ligado por `_relacionado` al recibido
        # (§2 del diseno): aqui vale el hilo amplio. La regla 4 (`Ninguno`) usa el estricto.
        sigue_ok = {p["id"] for p in miembros_abiertos(ficha_texto, todos, slug, amplio=True)} | ids_rec
        if ids_v and not ids_v & sigue_ok:
            return ("bloquea", "`cerrada; sigue <id>` apunta a un pendiente que no es del hilo",
                    [f"sigue {', '.join(sorted(ids_v))}; del hilo: {', '.join(sorted(del_hilo)) or 'nada'}"],
                    "el id tras `sigue` tiene que ser un pendiente abierto del hilo")
    # 2.87.0 (d94, p-ab7bf93ed0): `<recibido> cerrada.` sin un `sigue <id>` valido, con el recibido
    # cerrado y otro hijo del hilo (estricto, como `Ninguno`) abierto, deja el hilo vivo sin nombre.
    # Solo con un recibido `p-`: es el que se puede ver cerrado en _pendientes.md. Con un plan como
    # recibido, `cerrada` suele hablar de una fase (revisor r1 de 2.87.0) y la regla no aplica.
    otros = [x for x in eh["abiertos"] if x not in ids_rec]
    if (viva is tp and ids_rec and otros and not ids_rec & set(eh["abiertos"])
            and CERRADA.search(_sin_tildes(tp))):
        return ("bloquea", "`cerrada` sin `sigue <id>` y el hilo sigue abierto",
                [f"abiertos del hilo: {', '.join(otros)}"],
                f"`<recibido> cerrada; sigue <tarea> ({eh['id'] if eh['id'] in otros else otros[0]})`")
    # `ver también p-…` es una referencia, no otro objetivo (VER_TAMBIEN; revisor r1 de 2.79.0).
    ids_pp, planes_pp = anclas(VER_TAMBIEN.sub("", campo(sec, "proximo paso:") or campo(sec, "próximo paso:") or ""))
    # 2.125.0: un plan del paso no es «otra cosa» si el paso cita un pendiente que la tarea principal
    # ya cita: es el plan de ese pendiente (4 falsos bloqueos reales, research/tarea-principal-uso-real).
    otros_planes = set() if ids_pp & ids_tp else (
        {canonica(x) or x for x in planes_pp} - {canonica(x) or x for x in planes_tp})
    otra = (ids_pp - ids_tp) or otros_planes
    if otra and not ESTADO_CON_FECHA.search(_sin_tildes(tp)):
        return ("bloquea", "el `Proximo paso` cita otra cosa y la tarea principal no lleva estado con fecha",
                [tp], "pon su estado: `aparcada hasta AAAA-MM-DD`, `esperando a <quien>, revisar "
                      "AAAA-MM-DD` o `la lleva <sesion>`")
    return "ok", "`Tarea principal:` cita el paso recibido", [], ""


PASTED = re.compile(r"</?pasted_content[^>]*>")
RUIDO = re.compile(r"<(system-reminder|local-command-caveat|command-name|command-message|"
                   r"command-args|local-command-stdout)>.*?</\1>", re.S)
# 2.66.1: el argumento de un comando. `/goalspec:interview Retomamos: …` llega como
# `<command-args>Retomamos: …</command-args>` y RUIDO lo borraba: la sesion quedaba sin sello y sin
# liga al nacer (caso real de otro proyecto, 2026-10-26).
ARGS_COMANDO = re.compile(r"<command-args>(.*?)</command-args>", re.S)


def _texto_usuario(contenido):
    if isinstance(contenido, str):
        return contenido
    if isinstance(contenido, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in contenido):
            return ""
        return "\n".join(b.get("text", "") for b in contenido
                         if isinstance(b, dict) and b.get("type") == "text")
    return ""


def snippet_de_transcripcion(ruta):
    """El snippet `Retomamos:` con el que arranco una sesion, o None.

    Es el PRIMER mensaje de usuario con texto (sin los avisos del harness, sin `isMeta`, sin
    resultados de herramientas). Si ese no empieza por `Retomamos:` (o por `Proyecto: …` seguido de
    `Retomamos:`, ver abajo), la sesion no retomo nada: no
    se busca un `Retomamos:` mas abajo (seria un snippet pegado para otra cosa). El envoltorio
    `<pasted_content …>` se quita: asi llega un snippet pegado como bloque. Un comando cuyo
    argumento empieza por `Retomamos:` (`/goalspec:interview Retomamos: …`) cuenta como el snippet
    (2.66.1). Una linea `Proyecto: …` justo delante de `Retomamos:` (el prompt del recordatorio de
    calendario) tambien: se devuelve desde `Retomamos:` (p-4f193d27aa)."""
    import json
    try:
        fh = open(ruta, encoding="utf-8", errors="replace")
    except OSError:
        return None
    with fh:
        for linea in fh:
            try:
                d = json.loads(linea)
            except ValueError:
                continue
            # Una linea que no es un objeto, o con `message` que no lo es, se salta como una que no
            # parsea (p-3f22a1cba1: tumbaba stamp-hilo.py con AttributeError).
            if not isinstance(d, dict) or not isinstance(d.get("message"), dict):
                continue
            if d.get("type") != "user" or d.get("isMeta"):
                continue
            crudo = _texto_usuario(d["message"].get("content"))
            # Un comando cuyo argumento es el snippet cuenta como el snippet. Uno con otro
            # argumento (o sin el) se salta como antes.
            m_args = ARGS_COMANDO.search(crudo)
            if m_args and _desde_retomamos(PASTED.sub("", m_args.group(1)).strip()):
                return _desde_retomamos(PASTED.sub("", m_args.group(1)).strip())
            texto = RUIDO.sub("", crudo)
            texto = PASTED.sub("", texto).strip()
            if not texto:
                continue
            return _desde_retomamos(texto)
    return None


def _desde_retomamos(texto):
    """`texto` si empieza por `Retomamos:`; si empieza por una linea `Proyecto: …` seguida de
    `Retomamos:`, el texto desde `Retomamos:`; si no, None. p-4f193d27aa: dos sesiones reales
    de otro proyecto abrieron con el prompt del recordatorio de calendario (`Proyecto:` delante)
    y quedaron sin `hilo_paso`."""
    if texto.startswith("Retomamos:"):
        return texto
    m = PROYECTO_RETOMAMOS.match(texto)
    return texto[m.end() - len("Retomamos:"):] if m else None


# F4 del plan de hilos (p-50866d76cb): la primera orden de la sesion, para `hilo_objetivo`.
COMANDO = re.compile(r"<command-name>\s*(/[^<\s]+)\s*</command-name>")
PEER = re.compile(r"<cross-session-message\b[^>]*>(.*?)(?:</cross-session-message>|\Z)", re.S)
# El id de un mensaje de bandeja: AAAA-MM-DD-<cuenta>-<8 hex> (memory/comms/<id>.md).
ID_BANDEJA = re.compile(r"\b(\d{4}-\d\d-\d\d-[A-Za-z0-9_]+(?:-[A-Za-z0-9_]+)*-[0-9a-f]{8})\b")
# El enlace a un mensaje de bandeja termina en `/m/<id>` (sin fijar el dominio).
URL_BANDEJA = re.compile(r"/m/\d{4}-\d\d-\d\d-[A-Za-z0-9_-]+-[0-9a-f]{8}\b")
PROYECTO_RETOMAMOS = re.compile(r"Proyecto:[^\n]*\n\s*Retomamos:")
# Al principio de linea, o tras el numero de linea que pone la herramienta Read (`     3→`).
TEMA_BANDEJA = re.compile(r"^(?:[ \t]*\d+\u2192)?bandeja_tema:[ \t]*(\S.*?)[ \t]*$", re.M)
# El tema en la misma linea que el id, en un listado: `<id> | bandeja_tema: X | ...`.
TEMA_EN_LINEA = re.compile(r"bandeja_tema:[ \t]*([^|\s]+)")
# Lo que puede ir entre la mencion del id y su tema: lineas de frontmatter (`---`, `bandeja_*:`,
# con el numero de linea de Read delante) y vacias. Prosa o un separador `===` en medio dicen que el
# tema es de otro archivo.
LINEA_DE_CABECERA = re.compile(r"^(?:[ \t]*\d+\u2192)?[ \t]*(?:---+|bandeja_\w+:[^\n]*)?[ \t]*$")
# Lo que puede seguir al id en una mencion que es cabecera de su archivo: `.md`, `:`, `=`, `-`.
RESTO_DE_CABECERA = re.compile(r"^(?:\.md)?[ \t:=\-]*$")
# Una linea que empieza un campo `bandeja_*:` (con el numero de linea de Read delante).
CAMPO_BANDEJA = re.compile(r"(?:[ \t]*\d+\u2192)?[ \t]*bandeja_\w+:")
# Un archivo de bandeja nombrado en un tool_use: `<id>.md`, o `<id>*.md` (un `ls` con comodin).
ID_MD = re.compile(r"\b(\d{4}-\d\d-\d\d-[A-Za-z0-9_]+(?:-[A-Za-z0-9_]+)*-[0-9a-f]{8})\*?\.md\b")
LARGO_OBJETIVO = 200


def _en_campo(txt, pos):
    """Si la mencion en `pos` va dentro de un campo `bandeja_*:` (el `bandeja_responde_a: <id>.md`
    de OTRO mensaje): no es la cabecera del archivo del id, y el tema que sigue es de ese otro."""
    ini = txt.rfind("\n", 0, pos) + 1
    return bool(CAMPO_BANDEJA.match(txt, ini, pos))


def _tema_tras_id(txt, ident, con_frontmatter=True):
    """El `bandeja_tema` que sigue a una mencion de `ident` en `txt`: en su misma linea
    (`<id> | bandeja_tema: X`, un listado) o, con `con_frontmatter`, al principio de una linea
    posterior cuando la mencion es una cabecera (`<ruta>/<id>.md`, `=== <id>`: tras el id solo
    `.md`, `:`, `=`, `-` o espacios; no dentro de un campo `bandeja_*:`) y entre las dos solo hay
    `LINEA_DE_CABECERA`. Una mencion
    en prosa, una linea de prosa o un separador (`=====`, `=== <otro id>`) en medio dicen que el
    tema es de otro mensaje (medido contra el tema real de 1359 ids: 6 errores asi)."""
    for mi in re.finditer(re.escape(ident), txt):
        fin = txt.find("\n", mi.end())
        resto = txt[mi.end():] if fin == -1 else txt[mi.end():fin]
        m = TEMA_EN_LINEA.search(resto)
        if m:
            if all(o.group(1) == ident for o in ID_BANDEJA.finditer(resto, 0, m.start())):
                return m.group(1)
            continue
        if not con_frontmatter or not RESTO_DE_CABECERA.match(resto) or _en_campo(txt, mi.start()):
            continue
        m = TEMA_BANDEJA.search(txt, mi.end())
        if m and all(LINEA_DE_CABECERA.match(x) for x in txt[mi.end():m.start()].split("\n")[1:]):
            return m.group(1)
    return None


def _tema_bandeja(lineas, ident):
    """El `bandeja_tema` del mensaje `ident`, si la sesion leyo su archivo. Mejor esfuerzo: None si
    no lo leyo o no se sabe cual de los temas leidos es el suyo. En un tool_result vale:
      - el tema que sigue al id en el propio texto (`_tema_tras_id`); el de un frontmatter, solo
        si el tool_use no nombra archivos `<id>.md` de bandeja o menciona `ident` (si solo nombra
        otros, el frontmatter es de ellos y el id salio de otra orden), o
      - si el tool_use que lo pidio nombra N archivos `<id>.md` (un `cat` por SSH, un Read) y el
        resultado trae exactamente N temas, todos al principio de linea, el que ocupa el lugar de
        `ident` entre esos archivos (p-bc86e28041: 8 de 19 sesiones reales lo traian asi y
        salian sin tema). Si no cuadran (un archivo sin tema, un listado) no adivina."""
    import json
    usos = {}
    for linea in lineas:
        if ident not in linea and "bandeja_" not in linea:
            continue
        try:
            d = json.loads(linea)
        except ValueError:
            continue
        msg = d.get("message") if isinstance(d, dict) else None
        c = msg.get("content") if isinstance(msg, dict) else None
        for b in c if isinstance(c, list) else []:
            if not isinstance(b, dict):
                continue
            if b.get("type") == "tool_use":
                if b.get("id"):
                    entrada = json.dumps(b.get("input"), ensure_ascii=False)
                    usos[b["id"]] = (list(dict.fromkeys(ID_MD.findall(entrada))), ident in entrada)
                continue
            if b.get("type") != "tool_result":
                continue
            txt = b.get("content")
            if isinstance(txt, list):
                txt = "\n".join(x.get("text", "") for x in txt if isinstance(x, dict))
            if not isinstance(txt, str) or "bandeja_tema" not in txt:
                continue
            nombrados, lo_nombra = usos.get(b.get("tool_use_id")) or ([], False)
            tema = _tema_tras_id(txt, ident, con_frontmatter=not nombrados or lo_nombra)
            if tema:
                return tema
            if ident in nombrados:
                temas = [m.group(1) for m in TEMA_BANDEJA.finditer(txt)]
                if len(temas) == len(nombrados) == txt.count("bandeja_tema:"):
                    return temas[nombrados.index(ident)]
    return None


def _forma_bandeja(texto, resto):
    m = ID_BANDEJA.search(texto)
    if not m:
        return ("bandeja", "bandeja: " + texto)
    tema = _tema_bandeja(resto, m.group(1))
    return ("bandeja", f"bandeja: {tema} ({m.group(1)})" if tema else f"bandeja: {m.group(1)}")


def primera_orden(ruta):
    """La primera orden de la sesion como (forma, texto), o None si arranco con `Retomamos:` o con
    `Proyecto: …` + `Retomamos:` (ahi manda `hilo_paso`) o no hay orden. Tabla de §5 del diseno de F3 (aprobada 2026-12-02):

      libre          el primer mensaje del humano (sin avisos del harness ni envoltorio de pegado)
      comando        `/x <texto>`: el texto del argumento
      mantenimiento  `/x-3t` sin argumento: el comando. Otro comando sin argumento se salta (la
                     orden viene detras); si no hay mas, queda el comando
      bandeja        un mensaje con el id de un mensaje de bandeja y la palabra o su enlace
                     (`/m/<id>`), o `/bandeja`:
                     «bandeja: <tema> (<id>)», «bandeja: <id>» o «bandeja: <orden>»
      agente         un mensaje de otra sesion (`origin.kind == "peer"`, que llega con `isMeta`):
                     «de <remitente>: <pedido>». Un hand-back de subagente no cuenta.

    Se saltan: `isMeta` que no es de otra sesion, resultados de herramientas, `task-notification`
    y los comandos locales (`/clear`, `/mcp`): Claude Code los anota tras un `local-command-caveat`
    (medido en un proyecto del usuario: los 8 locales lo traen, los 154 del plugin no)."""
    import json
    try:
        with open(ruta, encoding="utf-8", errors="replace") as fh:
            lineas = fh.readlines()
    except OSError:
        return None
    caveat, respaldo = False, None
    for n, linea in enumerate(lineas):
        try:
            d = json.loads(linea)
        except ValueError:
            continue
        if not isinstance(d, dict) or d.get("type") != "user" or not isinstance(d.get("message"), dict):
            continue
        crudo = _texto_usuario(d["message"].get("content"))
        origen = d.get("origin") if isinstance(d.get("origin"), dict) else {}
        if origen.get("kind") == "peer":
            if origen.get("handback"):
                continue
            m = PEER.search(crudo)
            cuerpo = m.group(1) if m else (origen.get("body") or "")
            de = origen.get("name") or origen.get("from") or "otra sesion"
            if cuerpo.strip():
                return ("agente", f"de {de}: {cuerpo}")
            continue
        if d.get("isMeta"):
            caveat = caveat or "<local-command-caveat>" in crudo
            continue
        if not crudo.strip() or origen.get("kind") == "task-notification" or "<task-notification>" in crudo:
            continue
        local, caveat = caveat, False
        m_cmd = COMANDO.search(crudo)
        if m_cmd:
            if local or "<local-command-caveat>" in crudo:
                continue
            m_args = ARGS_COMANDO.search(crudo)
            args = PASTED.sub("", m_args.group(1)).strip() if m_args else ""
            if _desde_retomamos(args):
                return None
            if m_cmd.group(1).lstrip("/").split(":")[0] == "bandeja":
                return _forma_bandeja(args or m_cmd.group(1), lineas[n + 1:])
            if args:
                return ("comando", args)
            # Sin texto: un comando de mantenimiento del plugin (`/triage-3t`) es la orden. Otro
            # (`/goalspec:interview` solo) espera la orden en el mensaje siguiente; si no llega,
            # queda el comando.
            if m_cmd.group(1).endswith("-3t"):
                return ("mantenimiento", m_cmd.group(1))
            respaldo = respaldo or ("mantenimiento", m_cmd.group(1))
            continue
        texto = PASTED.sub("", RUIDO.sub("", crudo)).strip()
        if not texto:
            continue
        # Un snippet con una linea `Proyecto: …` delante sigue siendo un `Retomamos:` (manda el
        # sello, que lo lee con `_desde_retomamos` desde 2.74.4).
        if texto.startswith("Retomamos:") or PROYECTO_RETOMAMOS.match(texto):
            return None
        if ID_BANDEJA.search(texto) and ("bandeja" in texto.lower() or URL_BANDEJA.search(texto)):
            return _forma_bandeja(texto, lineas[n + 1:])
        return ("libre", texto)
    return respaldo


def valor_objetivo(texto):
    """`texto` como valor de `hilo_objetivo`: una linea, espacios colapsados, recortado a
    LARGO_OBJETIVO y entre comillas dobles (JSON, que YAML lee igual). Una linea `---` del mensaje
    no puede cortar el frontmatter, y `: ` o `#` no lo rompen para un lector YAML."""
    import json
    # Un surrogate suelto (`\ud800`) tumbaba la escritura de la ficha y, con ella, `hilo_trabajados`.
    linea = " ".join(texto.encode("utf-8", "replace").decode("utf-8").split())
    if len(linea) > LARGO_OBJETIVO:
        linea = linea[:LARGO_OBJETIVO - 1].rstrip() + "…"
    return json.dumps(linea, ensure_ascii=False)


def transcripcion_de(session_id, dirs_proyecto=(), projects_root=None):
    """La ruta del `.jsonl` de `session_id`, o None. Mira primero el directorio de cada proyecto
    (codificado como Claude Code: todo lo que no es alfanumerico pasa a `-`) y luego
    `<projects_root>/*/<id>.jsonl` si es unico (un id en dos proyectos no identifica nada)."""
    import glob
    if not session_id or not re.match(r"^[0-9A-Za-z-]{8,64}$", session_id):
        return None
    root = projects_root or os.path.join(os.path.expanduser("~"), ".claude", "projects")
    for d in dirs_proyecto:
        if d:
            r = os.path.join(root, re.sub(r"[^A-Za-z0-9]", "-", d), session_id + ".jsonl")
            if os.path.isfile(r):
                return r
    hits = glob.glob(os.path.join(glob.escape(root), "*", glob.escape(session_id) + ".jsonl"))
    return hits[0] if len(hits) == 1 else None


ESCRIBE = ("Write", "Edit", "MultiEdit")
_ESCRITURAS = None


def _escritas_por_bash(comando):
    """escrituras_bash.escritas_por_bash, cargado la primera vez que hace falta."""
    global _ESCRITURAS
    if _ESCRITURAS is None:
        import importlib.util
        ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "escrituras_bash.py")
        spec = importlib.util.spec_from_file_location("escrituras_bash", ruta)
        _ESCRITURAS = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_ESCRITURAS)
    return _ESCRITURAS.escritas_por_bash(comando)


def _bash_no_escribio(bloque):
    """Si este `tool_result` dice que el Bash no llego a escribir: el usuario lo rechazo (un comando
    que si corrio y salio mal empieza por `Exit code`) o su Python se cayo (un `open(p, "x")` sobre la
    ficha de otra sesion da FileExistsError)."""
    c = bloque.get("content")
    if isinstance(c, list):
        c = "\n".join(str(x.get("text") or "") for x in c if isinstance(x, dict))
    c = str(c or "")
    return "Traceback (most recent call last)" in c or \
        bool(bloque.get("is_error")) and not c.lstrip().startswith("Exit code")


def escribio_la_ficha(transcripcion, nombre):
    """Si la transcripcion tiene una herramienta que ESCRIBIO `sessions/<nombre>`: Write, Edit o
    MultiEdit con ese `file_path`, o un Bash que redirige (`>`, `>>`, `tee`) a esa ruta. Leerla no
    cuenta: la sesion que retoma lee la ficha anterior, y esa es justo la ajena.

    2.130.0 (p-35c3a70dee): tambien un Bash con la ruta en una variable (`F=…/$SL.md; cat > "$F"`) o
    que la crea desde Python (`open(p, "w")` sin haberla leido): escrituras_bash.py. Ahi se mira el
    resultado, si ya esta: uno rechazado o caido no cuenta. Puede no estar, porque el mismo comando
    que escribe la ficha puede llamar a stamp-hilo.py."""
    import json
    # `sessions/` tiene que ser un componente entero de la ruta: `not-sessions/<nombre>` no es la
    # ficha (adversario externo, ronda 3 de 2.57.0).
    redir = re.compile(r"(?:>{1,2}|\btee\s+(?:-a\s+)?)\s*['\"]?(?:[^\s'\"]*/)?sessions/"
                       + re.escape(nombre) + r"(?![\w.-])")
    try:
        fh = open(transcripcion, encoding="utf-8", errors="replace")
    except OSError:
        return False
    por_variable = set()    # ids de los Bash que la escriben por una variable o desde Python
    with fh:
        for linea in fh:
            # `cat > memory/sessions/$SL.md` no lleva el nombre entero.
            if nombre not in linea and not ("sessions" in linea and '"Bash"' in linea) \
                    and not (por_variable and "tool_result" in linea):
                continue
            try:
                d = json.loads(linea)
            except ValueError:
                continue
            if not (isinstance(d, dict) and isinstance(d.get("message"), dict)):
                continue
            if d.get("type") == "user" and por_variable:
                for b in d["message"].get("content") or []:
                    if isinstance(b, dict) and b.get("type") == "tool_result" and _bash_no_escribio(b):
                        por_variable.discard(b.get("tool_use_id"))
            if d.get("type") != "assistant":
                continue
            for b in d["message"].get("content") or []:
                if not isinstance(b, dict) or b.get("type") != "tool_use":
                    continue
                inp = b.get("input") or {}
                if not isinstance(inp, dict):
                    continue
                ruta = str(inp.get("file_path") or "").replace("\\", "/")
                if b.get("name") in ESCRIBE and (ruta == "sessions/" + nombre
                                                 or ruta.endswith("/sessions/" + nombre)):
                    return True
                # Las barras invertidas de una ruta de Windows valen como `/`, igual que en `file_path`
                # (p-3f22a1cba1).
                if b.get("name") == "Bash" and redir.search(
                        str(inp.get("command") or "").replace("\\", "/")):
                    return True
                if b.get("name") == "Bash" and "sessions" in str(inp.get("command") or "") and any(
                        r == "sessions/" + nombre or r.endswith("/sessions/" + nombre)
                        for r in _escritas_por_bash(str(inp["command"]))):
                    por_variable.add(str(b.get("id") or ""))
    return bool(por_variable)


def creo_la_ficha(transcripcion, nombre):
    """Si la transcripcion tiene un `Write` (la herramienta que CREA el fichero) sobre
    `sessions/<nombre>` QUE SE APLICO: su `tool_result` existe y no trae `is_error`. Mas estrecha
    que `escribio_la_ficha`: un Edit, un MultiEdit o una redireccion de Bash no cuentan, y tampoco
    un Write que fallo ("File has not been read yet": justo lo que pasa al escribir sobre la ficha
    de otra sesion) o que el usuario rechazo. Existe para el sello de `session_id` (2.72.0): ahi la
    evidencia decide un sello sobre una ficha cuya fecha no es la local, y un Edit primero, y un
    Write fallido despues, bastaban para sellar la ficha de otra sesion (revisor independiente,
    tres rondas). Falla cerrado: sin resultado legible, no cuenta."""
    import json
    try:
        fh = open(transcripcion, encoding="utf-8", errors="replace")
    except OSError:
        return False
    pedidos = set()   # ids de los Write sobre esa ficha, a la espera de su resultado
    with fh:
        for linea in fh:
            if nombre not in linea and not (pedidos and "tool_result" in linea):
                continue
            try:
                d = json.loads(linea)
                tipo = d.get("type")
                bloques = d["message"].get("content")
            except (ValueError, AttributeError, KeyError, TypeError, RecursionError):
                continue
            if tipo not in ("assistant", "user") or not isinstance(bloques, list):
                continue
            for b in bloques:
                if not isinstance(b, dict):
                    continue
                if tipo == "assistant" and b.get("type") == "tool_use" and b.get("name") == "Write":
                    inp = b.get("input")
                    ruta = str(inp.get("file_path") or "").replace("\\", "/") if isinstance(inp, dict) else ""
                    if (ruta == "sessions/" + nombre or ruta.endswith("/sessions/" + nombre)) \
                            and isinstance(b.get("id"), str) and b["id"]:
                        pedidos.add(b["id"])
                elif tipo == "user" and b.get("type") == "tool_result" \
                        and isinstance(b.get("tool_use_id"), str) \
                        and b.get("tool_use_id") in pedidos and not b.get("is_error"):
                    return True
    return False


def ficha_de_la_sesion(ficha_path, transcripcion, session_id):
    """Si la ficha es de la sesion de esa transcripcion: no esta sellada con OTRO `session_id`, su
    fecha (la del nombre) cae dentro de las fechas de la transcripcion, con un dia de margen (los
    `timestamp` son UTC), y la transcripcion la ESCRIBIO (`escribio_la_ficha`; sin esto, una ficha
    del mismo dia de otra sesion pasaba: adversario externo, ronda 2 de 2.57.0). Falla cerrado.

    Existe para que un `pendiente.add` con `--origen` de OTRA sesion (`/backfill-3t` reconstruye
    pendientes de fichas viejas, una prueba crea fichas de mentira) no herede el snippet de la
    sesion de Claude Code donde corre."""
    if not (ficha_path and transcripcion and os.path.isfile(ficha_path)):
        return False
    with open(ficha_path, encoding="utf-8", errors="replace") as fh:
        sello_sid = frontmatter(fh.read()).get("session_id")
    if sello_sid and sello_sid != session_id:
        return False
    m = re.match(r"(\d{4}-\d{2}-\d{2})", os.path.basename(ficha_path))
    if not m:
        return False
    import json
    fechas = []
    try:
        with open(transcripcion, encoding="utf-8", errors="replace") as fh:
            for linea in fh:
                try:
                    ts = str(json.loads(linea).get("timestamp") or "")
                except (ValueError, AttributeError):
                    continue
                if re.match(r"\d{4}-\d{2}-\d{2}", ts):
                    fechas.append(ts[:10])
    except OSError:
        return False
    if not fechas:
        return False
    try:
        f = datetime.date.fromisoformat(m.group(1))
        a = datetime.date.fromisoformat(min(fechas)) - datetime.timedelta(days=1)
        b = datetime.date.fromisoformat(max(fechas)) + datetime.timedelta(days=1)
    except ValueError:
        return False
    return a <= f <= b and escribio_la_ficha(transcripcion, os.path.basename(ficha_path))


def paso_recibido_de(ficha_path=None, transcripcion=None):
    """Los ids de la tarea principal que la sesion recibio (pieza 1): su `Tarea principal:` si el
    snippet la traia (F5), si no su `Proximo paso`. Primero el sello de la ficha (`hilo_paso`, si
    stamp-hilo.py ya corrio); si no, la transcripcion. [] si nada."""
    if ficha_path and os.path.isfile(ficha_path):
        with open(ficha_path, encoding="utf-8", errors="replace") as fh:
            fm = frontmatter(fh.read())
        if "hilo_paso" in fm:
            return lista(fm["hilo_paso"])
    snip = snippet_de_transcripcion(transcripcion) if transcripcion else None
    return recibido(snip)["paso"] if snip else []


# --- Que puede ser extra (2.61.0) ---------------------------------------------------------------
# Medido sobre 22 sesiones que recibieron la linea de extras (35 extras, 2026-10-13..15, medicion
# local del autor, no publicada): los 7 que se cerraron eran tareas de codigo o de doc; los 11 que
# esperaban un OK, una decision, una prueba en vivo o una sesion real no cerraron ninguno y dieron 5
# de las 7 fricciones (el usuario pregunta que es, o el agente los reporta como "no avanzaron"). Y en
# 3 snippets la linea sugeria un id que el `Terminas cuando` del MISMO snippet mandaba a otra sesion.
# Decidido por el usuario el 2026-10-15: esos salen de la linea de extras y van a `quedan N`. No salen
# del hilo: `checkpoint-audit.py` (`snippet.hilo`) sigue viendo el mismo orden. Sobre esa muestra el
# filtro, con el texto que cada pendiente tenia en la fecha de su sesion, saca 9 de 35: 3 de las 7
# fricciones y 1 de los 7 cerrados (uno que el `No repitas` de su snippet mandaba a otro PR); las
# otras 4 fricciones este filtro no las ve.
#
# Una prueba que solo puede pasar en uso real: en vivo, en una supervision o un cierre real, en una
# sesion nueva, tras reiniciar o recargar plugins. Se busca sin tildes.
# El verbo va pegado (hasta 3 palabras) a "en vivo"/"en … real": con mas holgura casaba texto que
# cuenta algo ya hecho ("sin verificar saldo (…) — verificado en vivo"). Calibrado contra los 1423
# pendientes abiertos de 7 proyectos el 2026-10-15 (deja fuera 52).
EN_VIVO = re.compile(
    r"\b(?:confirmar|verificar|probar|comprobar|medir|validar)\s+(?:\S+\s+){0,3}?"
    r"(?:en\s+vivo|en\s+uso\s+real|en\s+(?:una?|el|la)\s+(?:\S+\s+){0,2}?real\b|"
    r"en\s+una\s+sesion\s+(?:\S+\s+)?nueva)"
    r"|\btras\s+(?:reiniciar|recargar|/reload-plugins)\b"
    r"|\ben\s+(?:el|la)\s+(?:proxim[oa]|siguiente)\s+(?:\S+\s+){1,2}?real\b",
    re.I)
# Espera un OK o una decision de otro. Tiene que nombrar el OK o a quien decide: `ESPERA_AJENA` (del
# marco del paso) sobre el texto de un pendiente casaba "si se quiere", "decidir con datos" o "si
# GitHub lo acepta", trabajo que el agente si puede hacer. "OK del usuario para el <fecha>" ya dado
# no cuenta: la fecha la cubre `fecha_futura`.
ESPERA_OK = re.compile(
    r"\b(?:falta|faltan|espera|esperan|esperar|requiere|necesita|pendiente\s+de)\s+"
    r"(?:el\s+|su\s+|un\s+|una\s+|la\s+)?(?:ok|visto\s+bueno|aprobacion|autorizacion|decision)\b"
    r"|\b(?:si|cuando|hasta\s+que|una\s+vez\s+que)\s+(?:victor|el\s+usuario|user)\s+(?:lo\s+|la\s+)?"
    r"(?:decide|decida|aprueba|apruebe|autoriza|autorice|quiere|confirma|confirme)\b"
    r"|\b(?:cuando|hasta\s+que)\s+se\s+(?:decida|apruebe|autorice|publique)\b"
    r"|\bdecidir\s+con\s+(?:victor|el\s+usuario)\b"
    r"|\ba\s+la\s+espera\s+de\s+(?:la\s+|el\s+|su\s+)?(?:ok|aprobacion|autorizacion|decision|respuesta|visto\s+bueno)\b"
    r"|\bdepende\s+de\s+que\s+(?:victor|el\s+usuario|user)\s+(?:lo\s+|la\s+)?"
    r"(?:decida|apruebe|autorice|responda|confirme)\b"
    r"|\b(?:pedir(?:le)?|solicitar)\s+(?:el\s+|su\s+)?(?:ok|permiso|autorizacion|aprobacion|visto\s+bueno)\b"
    # "decision de <nombre>" a secas casi siempre cita una ya tomada ("por decision de <nombre> del …").
    r"|\bdecision\s+(?:de\s+)?victor\s+pendiente\b|\bpide\s+(?:la\s+|una\s+)?decision\b",
    re.I)


def bloque_retomar(ficha_texto):
    """El texto de `## Como retomar` (fence incluido), o ''."""
    m = re.search(r"^## Como retomar[^\n]*\n(.*?)(?=^## |\Z)", ficha_texto or "", re.M | re.S)
    return m.group(1) if m else ""


def citados_fuera_del_paso(ficha_texto):
    """Los ids `p-…` que el snippet de la ficha cita en `Terminas cuando` o `No repitas`. El agente
    que cierra ya les dio un papel ("va aparte", "va en la siguiente supervision"): sugerirlos como
    extra contradice al mismo snippet."""
    bloque = bloque_retomar(ficha_texto)
    ids = set()
    for inicio in ("terminas cuando:", "no repitas:"):
        ids |= anclas(campo(bloque, inicio))[0]
    return ids


def motivo_no_extra(p, citados=frozenset()):
    """Por que un pendiente del hilo no va en la linea de extras, o None si puede ir."""
    if p["id"] in citados:
        return "citado en Terminas cuando o No repitas"
    t = _sin_tildes(p["texto"])
    if EN_VIVO.search(t):
        return "prueba en uso real"
    if ESPERA_OK.search(t):
        return "espera un OK o una decision"
    return None


def extras_y_quedan(ficha_texto, pend_path, slug=None, hoy=None):
    """(extras, quedan): hasta MAX_AFINES del hilo fuera del paso que se pueden sumar en la misma
    sesion (`motivo_no_extra`), y el resto, en el orden del hilo."""
    ids_pp = anclas(proximo_paso(ficha_texto))[0]
    resto = [p for p in hilo(ficha_texto, pend_path, slug, hoy) if p["id"] not in ids_pp]
    citados = citados_fuera_del_paso(ficha_texto)
    elegibles = [p for p in resto if not motivo_no_extra(p, citados)]
    altas_medias = [p for p in elegibles if p["prio"] in PRIORIDAD]
    extras = (altas_medias or elegibles)[:MAX_AFINES]
    vistos = {p["id"] for p in extras}
    return extras, [p for p in resto if p["id"] not in vistos]


def afines(ficha_texto, pend_path, hoy=None, slug=None):
    """Los extras del hilo (la linea `Si ese paso es corto…`). Se queda el nombre de 2.55.0."""
    return extras_y_quedan(ficha_texto, pend_path, slug, hoy)[0]


def corto(texto):
    t = " ".join(texto.split())
    return t if len(t) <= TEXTO_MAX else t[:TEXTO_MAX - 1].rstrip() + "…"


def linea_snippet(ficha_texto, pend_path, hoy=None, slug=None):
    """Las lineas que print-como-retomar.py mete en el snippet (extras y `quedan N en el hilo`),
    separadas por una linea en blanco, o None si el hilo no tiene nada fuera del paso."""
    extras, quedan = extras_y_quedan(ficha_texto, pend_path, slug, hoy)
    lineas = []
    if extras:
        partes = [f"{p['id']} ({p['prio']}) — {corto(p['texto'])}" for p in extras]
        lineas.append(EXTRAS_PREFIJO + " en la misma sesion: " + "; ".join(partes) + ".")
    if quedan:
        lineas.append(f"quedan {len(quedan)} en el hilo: " + ", ".join(p["id"] for p in quedan) + ".")
    return "\n\n".join(lineas) or None


def main():
    args = sys.argv[1:]
    hoy = None
    if "--hoy" in args:
        i = args.index("--hoy")
        hoy = args[i + 1]
        del args[i:i + 2]
    ver_hilo = "--hilo" in args
    args = [a for a in args if a != "--hilo"]
    if len(args) != 1:
        print("uso: pendientes_afines.py SESSION_FILE [--hilo] [--hoy YYYY-MM-DD]", file=sys.stderr)
        return 2
    ficha = os.path.abspath(args[0])
    memory_dir = os.path.dirname(os.path.dirname(ficha))
    with open(ficha, encoding="utf-8") as fh:
        texto = fh.read()
    slug = os.path.splitext(os.path.basename(ficha))[0]
    pend = os.path.join(memory_dir, "_pendientes.md")
    if ver_hilo:
        # Step 8, casos 2-3: el primero es el `Proximo paso`.
        # Desde 2.61.0 dice tambien cual no ira en la linea de extras y por que: el agente que
        # escribe el snippet ve antes de cerrar que un id de su `Terminas cuando` sale a `quedan N`.
        etiqueta = {1: "nuevo", 2: "del hilo"}
        citados = citados_fuera_del_paso(texto)
        for p in hilo(texto, pend, slug, hoy):
            motivo = motivo_no_extra(p, citados)
            fuera = f" [no va de extra: {motivo}]" if motivo else ""
            print(f"{p['id']} ({p['prio']}, {etiqueta[p['grupo']]}){fuera} — {corto(p['texto'])}")
        return 0
    l = linea_snippet(texto, pend, hoy, slug)
    if l:
        print(l)
    return 0


if __name__ == "__main__":
    sys.exit(main())
