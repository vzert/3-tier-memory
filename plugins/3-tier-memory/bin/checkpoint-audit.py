#!/usr/bin/env python3
"""
3-tier-memory plugin: audita el PROPIO checkpoint antes de cerrarlo (checkpoint-3t Step 7a) y
dice, sin que nadie pregunte, que pasos quedaron hechos, saltados, a medias o saltados a
proposito.

Por que existe: Step 7 solo pide reportar lo que SI se hizo (rutas, conteos, hashes). Medido en
14 sesiones reales de un usuario del plugin (2026-09-13 a 2026-09-19): en las 14 el usuario
pregunto "falto algo de tu checkpoint?" y en las 14 el agente enumero omisiones reales que su
propio cierre no mencionaba. La informacion existia dentro de la sesion — al preguntarle la
recitaba exacta — pero nunca llegaba sola al usuario. Un usuario normal del plugin no pregunta:
lee el cierre, lo da por completo, y los huecos se acumulan en silencio.

Frecuencia medida de los huecos (sobre 9 respuestas completas):
  8/8  Step 3a: la tabla de reconciliacion de ~200 pendientes, nunca impresa
  5    el plan enlazado sin bloque `## Estado` o sin `plan.upsert` (fila del indice stale)
  3    un aviso de script (`header_issues=1`) repetido tres veces y nunca reportado
  3    pendientes de otras sesiones que vencian ESE DIA, sin mencionar
  3    el snippet `Como retomar` sin los pendientes que la sesion dejo abiertos
  2    Step 8d sin correr
  2    commits locales sin subir, sin avisar

Y un hallazgo que cambia el diseno: al preguntarle, el agente tambien confiesa cosas que el skill
PERMITE (no hacer `git push`, dejar el hash del commit como referencia adelantada — Step 6c lo
ordenaba asi; desde 2.52.0 ese hash lo commitea Step 8f). Sin una referencia fija de que cuenta como omision, la confesion libre produce falsos
positivos y el usuario pierde la senal igual. Por eso hay cuatro estados y no dos, y por eso
`POR-DISENO` es un estado de primera clase.

Esto es la regla 57 de este repo aplicada al cierre: una garantia mecanica no se delega al agente,
se mide deterministamente. Lo que ningun script puede ver (una afirmacion sin dueno, un paso
recortado por tamano) lo pregunta desde 2.42.0 el hook de cierre (`checkpoint-close-guard.sh`), en
un turno aparte, con una lista cerrada: hasta 2.41 era un bloque en prosa de Step 7b que se
contestaba como tramite.

NO repara, NO escribe, NO emite eventos: solo lee `memory/` y el estado de git. Lo que si hace es
imprimir, junto a cada SALTADO que tiene arreglo barato y determinista, el comando exacto que lo
corrige, para que el agente lo ejecute en vez de devolverle el trabajo al usuario.

Modos:
  checkpoint-audit.py <MEMORY_DIR> --session-file <ruta>         bloque para pegar en Step 7
  checkpoint-audit.py <MEMORY_DIR> --session-file <ruta> --count  solo SALTADO+PARCIAL
  ... --repo-root <ruta>   raiz del repo para el chequeo de commits sin subir (default: cwd)
  ... --no-git             omite el chequeo de git (util en pruebas)

Lee tambien, si existe, `<MEMORY_DIR>/.hilos-externos.json` (2.67.0, `snippet.hilo_externo`):
  {"fuentes": [{"nombre": "bandeja", "patron": "<regex; el grupo 1 es el id citado>",
                "leer": "<comando que imprime el hilo completo; {id} = el id>"}]}
El audit usa `nombre` y `patron`, y exige que `leer` exista y lleve `{id}`; lo corre el agente (Step
3-hilos), nunca el audit. Sin el fichero y sin
`## Hilos externos` en la ficha, ese chequeo no existe.
"""
# sella-huellas: no (solo lee memory/ y consulta git; no escribe nada)
import argparse
import collections
import datetime
import glob
import json
import os
import re
import shlex
import subprocess
import sys
import unicodedata

for _flujo in (sys.stdout, sys.stderr):
    if hasattr(_flujo, "reconfigure"):
        _flujo.reconfigure(encoding="utf-8")

HECHO = "HECHO"
SALTADO = "SALTADO"
PARCIAL = "PARCIAL"
DISENO = "POR-DISEÑO"

# Secciones que Step 2 del template declara obligatorias en toda ficha de sesion. Las dos
# condicionales (`## Recordatorios de calendario`, `## Recomendaciones de research sin resolver`)
# NO estan aqui a proposito: Step 8c y 8d las omiten enteras cuando no aplican, y exigirlas
# convertiria un caso legitimo en un falso SALTADO — el error que este script existe para no
# cometer.
SECCIONES_OBLIGATORIAS = [
    "Contexto",
    "Cambios realizados",
    "Bugs fixed",
    "Plans",
    "Research",
    "Learnings generados",
    "Pendientes",
    "Commits",
    "Como retomar",
    "Related",
]

# El cierre `\b` NO sirve aqui: en `_pendientes.md` el id viene entre guiones bajos de cursiva
# (`_id: p-439a5ab2be_`) y `_` es caracter de palabra, asi que `\b` no casa entre `e` y `_`. Medido
# contra la memoria real de un usuario: con `\b` salian 24 de 189 pendientes abiertos, y el
# conteo de Step 3a habria mentido por defecto — justo el fallo silencioso que esto audita.
ID_PENDIENTE = re.compile(r"\bp-[0-9a-f]{10}(?![0-9a-f])")
# El id PROPIO de una linea de _pendientes.md va en su campo `_id:`, al final. Ver la nota en
# pendientes_abiertos() sobre por que el primer `p-…` de la linea no sirve.
CAMPO_ID = re.compile(r"_id:\s*(p-[0-9a-f]{10})(?![0-9a-f])")
WIKILINK_PLAN = re.compile(r"\[\[plans/([^\]|]+?)(?:\|[^\]]*)?\]\]")
WIKILINK_LEARNING = re.compile(r"\[\[learnings/([^\]|]+?)(?:\|[^\]]*)?\]\]")
# La decision de dedup de un learning en la ficha (Step 4, paso 0). `nueva` puede llevar detras el
# numero que le dio el compactador (`nueva (#350)`); las demas citan la regla existente.
DECISION_LEARNING = re.compile(
    r"decision:\s*(nueva|(?:ya existe|corrige|reemplaza|retira)\s+#(\d+))\b", re.IGNORECASE)
WIKILINK_RESEARCH = re.compile(r"\[\[research/([^\]|]+?)(?:\|[^\]]*)?\]\]")
# La hora es opcional (2.123.0) y aqui no cuenta: este script trabaja por dia.
REVISAR = re.compile(r"_revisar:\s*(\d{4}-\d{2}-\d{2})(?: \d{2}:\d{2})?_")
# `_bloqueado: QUE_` (2.33.0): el pendiente espera a algo FUERA de la sesion. Lo escribe el
# compactador desde `--bloqueado-por` (pendiente.add) o `pendiente.block`. Es el campo
# estructurado que hace mecanico el defecto 1 de p-daf3051915 sin clasificar prosa (regla 216).
BLOQUEADO = re.compile(r"—\s*_bloqueado:\s*([^—]+?)_?\s*(?=—|$)")
SEPARADOR_CELDA = re.compile(r"(?<!\\)\|")
RECONCILIACION = re.compile(r"^RECONCILIACION:\s*(\d+)\s+de\s+(\d+)\b", re.M)
FECHA_FRONTMATTER = re.compile(r"^date:\s*(\d{4}-\d{2}-\d{2})\s*$", re.M)
MAS_PENDIENTES = re.compile(r"\+\s*(\d+)\s+m[aá]s", re.I)
LINEA_PENDIENTE = re.compile(r"^-\s*\[[ xX]\]\s")
RELACIONADO_COLA = re.compile(r"—\s*_relacionado:[^—\n]*")
BLOQUE_CALENDARIO = re.compile(r"^###\s+\d{4}-\d{2}-\d{2}\b", re.M)
# El id RESERVADO por un recordatorio de calendario es el de su propia linea `Retomamos:` (Step
# 8c-2, dentro del "Pega esto dentro del evento"), no cualquier id que su Descripcion/Comprueba
# mencionen de paso para dar contexto o decir explicitamente "esto NO es lo que hay que retomar".
# Usar ID_PENDIENTE a secas sobre toda la seccion conto como "duplicado" un id que el propio
# recordatorio citaba solo para excluirlo — falso positivo real, `restos-213-pr220`.
RETOMAMOS_ID_CALENDARIO = re.compile(r"^Retomamos:.*?_id:\s*(p-[0-9a-f]{10})(?![0-9a-f])", re.M)
# La otra forma de reservar un id en `## Recordatorios de calendario` (Step 8c, 2.39.2): el
# pendiente ya tiene recordatorio vivo en otra ficha y aqui solo va su linea de referencia. Cuenta
# igual que un bloque para `pendientes.3a` y `snippet.futuro_duplicado` (un adversario midio que,
# sin esto, la regla nueva dejaba a los dos ciegos); para `calendario.duplicado_entre_fichas` NO es
# un bloque, es justo lo que evita el duplicado.
YA_AGENDADO = re.compile(r"^\s*-\s*(p-[0-9a-f]{10})(?![0-9a-f])\s+ya agendado para\s+(\d{4}-\d{2}-\d{2})\b", re.M)
# Celda Commit que solo PARECE llena: el "Fallback (no JBIN)" de Step 2 escribe `filled in Step 6`
# y la sintaxis de ejemplo de Step 6c es `<short-hash>`. Si Step 6 no la reemplaza, sigue sin hash
# ni N/A. Se marca el relleno CONOCIDO, no se exige una forma: otras instalaciones escriben celdas
# legitimas que una lista blanca (hash o N/A) daria por malas — dos hashes, un "(amend)".
COMMIT_RELLENO = re.compile(r"^\s*$|filled in|<[^>]*hash[^>]*>", re.I)

# Cierre de cada defecto de `## Bugs fixed` (2.34.0, p-272254efc5). Step 2 escribe cada linea de
# primer nivel con UNO de dos campos, decididos al escribirla:
#   `_verificado: <evidencia>_` — el arreglo se comprobo (test, corrida, consulta) en esta sesion;
#   `_pendiente: p-…_`          — no esta cerrado y verificado: su pendiente (Step 3b punto 9).
# Es el mismo patron que `_bloqueado:` (2.33.0): un campo estructurado que el agente decide al
# escribir, no una lectura del texto (regla 216). Sin el, un defecto arreglado "solo con prosa"
# (sesion 5790b9f2) tenia la misma forma que uno verificado y `Proximo paso: ninguno` pasaba.
VERIFICADO = re.compile(r"_verificado:\s*(.*?)_(?=\s|$|[.,;:)\]—])", re.S)
RAZON_GUARDADO = re.compile(r"_razon:\s*(.*?)_(?=\s|$|[.,;:)\]—])", re.S)
# Vacia, o la plantilla copiada sin rellenar: `<…>` o `no se pudo hacer ahora: <motivo>`.
RAZON_VACIA = re.compile(r"(?:no se pudo hacer ahora:?)?\s*(?:<[^>]*>)?", re.I)
PENDIENTE_BUG = re.compile(r"_pendiente:\s*(p-[0-9a-f]{10})(?![0-9a-f])")
DESDE_BUGS_CIERRE = "2026-09-23"
# `bugs.veredicto_break` (2.42.0): desde aqui un `break` del adversario tiene que salir en
# `## Bugs fixed` con cualquier snippet, no solo con `Proximo paso: ninguno` (8-sexies).
DESDE_BUGS_BREAK = "2026-09-30"
# `snippet.proximo_paso` (2.56.0): desde aqui el caso 1 ya no empieza por `Fase actual:` (el estado
# de la fase va en `Retomamos:`); se reconoce por el `plan-<slug>` enlazado que cita la linea.
DESDE_PASO_ACCION = "2026-10-13"
# Desde 2.57.0 (p-b282a8cfc4) el `Proximo paso` de los casos 2-3 es el primero del hilo
# (pendientes_afines.hilo). Las fichas anteriores se escribieron con otra regla.
DESDE_HILO = "2026-10-13"
# Desde 2.60.0 (p-88a7cc28c2) el `Proximo paso` sigue el marco de Step 8 (snippet.marco, aviso).
DESDE_MARCO = "2026-10-14"
# Desde 2.62.11 un snippet `ninguno` con un pendiente `_bloqueado` en la ficha sale como aviso
# (snippet.ninguno_bloqueo): una decision del usuario no es un bloqueo. Incluye el caso real.
DESDE_NINGUNO_BLOQUEO = "2026-10-16"
# Desde 2.63.22 un `Proximo paso` que otra ficha del mismo dia ya deja como el suyo sale como aviso
# (snippet.paso_compartido). Incluye el caso real del 2026-10-20.
DESDE_PASO_COMPARTIDO = "2026-10-20"
# snippet.paso_no_trabajado / paso_otra_ventana (2.63.43; titulo_paso, retirado en 2.79.0): auditoria del 2026-10-22,
# 101 fichas de 4 proyectos. Incluye el caso real (una ficha de otro proyecto del 2026-10-22).
DESDE_PASO_AJENO = "2026-10-22"
# snippet.tarea_principal (F5 entrega 2 del plan de hilos, diseno de F3 §6): bloquea en fichas desde
# la publicacion; las anteriores se escribieron con la plantilla sin `Tarea principal:`.
DESDE_TAREA_PRINCIPAL = "2026-12-07"
# pendientes.hilo_sin_reconciliar (2.64.0): incluye el caso real (2026-10-24).
DESDE_HILO_SIN_RECONCILIAR = "2026-10-24"
# Desde 2.63.33 (p-7fd6a82eaa) un snippet `ninguno` con un plan `active` enlazado en `## Plans` y
# ningun pendiente abierto `_relacionado` a ese plan sale como SALTADO (snippet.ninguno_plan_activo).
# Corte al dia siguiente de la medicion (d284): las fichas de antes no tenian la regla del Step 5.
DESDE_NINGUNO_PLAN = "2026-10-21"
# Desde 2.138.0 la linea `guardado` de `## Candidatos a pendiente` lleva `_razon:` (Step 3b).
DESDE_GUARDADO_RAZON = "2026-12-13"
# Desde 2.63.32 un pendiente `_bloqueado` sin `_revisar` en `## Pendientes` de la ficha es SALTADO
# (pendientes.bloqueado_sin_fecha). Fichas anteriores: ese chequeo no las mide. La otra regla de
# 2.63.32 (espera_viva: un bloqueado con `_revisar` pasado es accionable) no tiene corte: re-auditar
# una ficha vieja cuyo bloqueado ya vencio puede cambiar las guardias de `ninguno` y `Proximo paso`.
DESDE_BLOQUEADO_FECHA = "2026-10-20"
# snippet.hilo_externo (2.67.0): incluye el caso real (2026-10-26).
DESDE_HILOS = "2026-10-26"
# snippet.paso_no_trabajado y snippet.paso_otra_ventana bloquean (SALTADO) desde 2.70.0 (decision del
# usuario del 2026-11-11, tras una auditoria de otro proyecto: dos ventanas sobre el mismo pendiente
# ajeno). Una ficha anterior se re-audita con los avisos de antes (POR-DISENO).
DESDE_PASO_PROPIO = "2026-11-11"
# `snippet.proximo_paso` (2.71.0): un paso que espera uso real o tiempo sin fecha ISO ("los
# proximos dias", medir la version que la ficha publico) es SALTADO, como la fecha futura
# (pendientes_afines.espera_uso; decision del usuario del 2026-11-12). Fichas anteriores no.
DESDE_ESPERA_USO = "2026-11-12"
CONFIG_HILOS_ROTA = ("`.hilos-externos.json` no se pudo leer (JSON o regex invalido, sin `fuentes`, o "
                     "una fuente sin `leer` con `{id}`)")
CONFIG_HILOS_FORMA = ("arregla el fichero: {\"fuentes\": [{\"nombre\": …, \"patron\": <regex con un "
                      "grupo que captura el id>, \"leer\": <comando con {id}>}]}")
# Tercer cierre de un defecto (2.53.0): el usuario decidio en Step 3b no abrirle pendiente.
DESCARTADO_BUG = re.compile(r"_descartado:\s*(.*?)_(?=\s|$|[.,;:)\]—])", re.S)
# `pendientes.candidatos` (2.53.0): desde aqui cada pendiente nuevo sale en `## Candidatos a
# pendiente` con la decision del usuario. Mismo borde aceptado que DESDE_RECONCILIACION.
DESDE_CANDIDATOS = "2026-10-09"
# `hecho` (2.54.0): el usuario eligio `Hacerlo ahora` y el agente lo hizo dentro de Step 3b; la
# linea trae `_verificado: <evidencia>_`, como un defecto cerrado de `## Bugs fixed`.
DECISION_CANDIDATO = re.compile(r"decision:\s*\**\s*(guardado|descartado|sin confirmar|hecho)\b", re.I)
# `pregunta: <encabezado>` (2.54.0): el encabezado del AskUserQuestion (o el `summary` del SendMessage
# al supervisor en una sesion supervisada, 2.62.3) donde el usuario decidio ese
# candidato. El hook de cierre pasa los encabezados que llegaron al usuario y aqui se cruzan.
PREGUNTA_CANDIDATO = re.compile(r"pregunta:\s*([^—]+?)\s*(?:—|$)", re.I)


def norm_encabezado(t):
    return re.sub(r"\s+", " ", t.strip().strip("`*").strip()).casefold()
# 2.35.0: desde esta fecha el snippet `Como retomar` no lleva la linea `Sigue abierto:`.
DESDE_SIN_SIGUE_ABIERTO = "2026-09-23"
BULLET_PRIMER_NIVEL = re.compile(r"^( {0,3})(?:[-*+]|\d+[.)])[ \t]+")
SUB_ITEM = re.compile(r"^\s+(?:[-*+]|\d+[.)])[ \t]+")

# Version en la que `## Pendientes` empezo a llevar la linea `RECONCILIACION:` (Step 3d, 2.28.0).
# Una ficha anterior no pudo escribirla: exigirsela es un falso positivo garantizado en toda
# corrida retroactiva. La comparacion es ESTRICTA a proposito — un checkpoint de hoy ya corre con
# 2.28.0 y debe cumplir. Borde conocido y aceptado: una ficha escrita hoy ANTES de que la
# instalacion recibiera 2.28.0 sale como SALTADO; dura un dia y se explica sola.
DESDE_RECONCILIACION = "2026-09-19"

# Step 8 pone como mucho 3 pendientes en `Sigue abierto` y cierra con `+N mas en _pendientes.md`.
TOPE_SIGUE_ABIERTO = 3


class Hallazgo:
    def __init__(self, estado, clave, detalle, lineas=None, corrige=None):
        self.estado = estado
        self.clave = clave
        self.detalle = detalle
        self.lineas = lineas or []
        self.corrige = corrige


def leer(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def secciones(texto):
    """{nombre de seccion -> cuerpo} para los encabezados `## ` de nivel 2."""
    out = {}
    actual = None
    buf = []
    for linea in texto.splitlines():
        if linea.startswith("## "):
            if actual is not None:
                out[actual] = "\n".join(buf)
            actual = linea[3:].strip()
            buf = []
        elif actual is not None:
            buf.append(linea)
    if actual is not None:
        out[actual] = "\n".join(buf)
    return out


def seccion_por_prefijo(secs, nombre):
    """Busca por prefijo: una ficha real escribe `## Cierre (2026-09-19 05:20Z-06:05Z)` o
    `## Verificación (clon fresco ...)`. Exigir igualdad exacta marcaria como ausente una seccion
    que esta ahi con su parentesis de contexto."""
    nombre_l = nombre.lower()
    for k, v in secs.items():
        if k.lower() == nombre_l or k.lower().startswith(nombre_l + " "):
            return v
    return None


def fuentes_hilos(memory_dir):
    """Fuentes de `<memory>/.hilos-externos.json` (2.67.0): [] si no existe, None si no se lee."""
    p = os.path.join(memory_dir, ".hilos-externos.json")
    if not os.path.isfile(p):
        return []
    try:
        with open(p, encoding="utf-8") as fh:
            datos = json.load(fh)
        fuentes = []
        for f in datos["fuentes"]:
            # Sin `leer` (con `{id}`) el agente no tiene con que leer el hilo completo: config rota.
            if not isinstance(f.get("leer"), str) or "{id}" not in f["leer"]:
                return None
            fuentes.append({"nombre": str(f.get("nombre") or "hilo"), "re": re.compile(f["patron"])})
        return fuentes
    except (OSError, ValueError, KeyError, TypeError, AttributeError, re.error):
        return None


def pendientes_abiertos(memory_dir):
    """[(id, texto, fecha_revisar|None)] de las lineas `- [ ]` de _pendientes.md."""
    path = os.path.join(memory_dir, "_pendientes.md")
    if not os.path.exists(path):
        return []
    out = []
    for linea in leer(path).splitlines():
        s = linea.strip()
        if not s.startswith("- [ ]"):
            continue
        # El id de la linea es SU CAMPO `_id:`, nunca el primer `p-…` que aparezca: un pendiente
        # cuyo TEXTO cita el id de otro (cosa normal — "el fix de p-xxxx sigue pendiente") se
        # llevaba el id citado y perdia el suyo. Medido dogfoodeando: 3 "ids duplicados" en la
        # memoria de este repo eran los tres falsos positivos por esa causa, y el pendiente que
        # los denunciaba se auto-provoco el tercero al citarlos. Con el campo: 96 lineas, 96 ids
        # distintos, cero duplicados.
        m_id = CAMPO_ID.search(s) or ID_PENDIENTE.search(s)   # fallback: lineas anteriores a 2.12.0
        m_rev = REVISAR.search(s)
        ident = m_id.group(1) if (m_id and m_id.re is CAMPO_ID) else (m_id.group(0) if m_id else None)
        out.append((ident, s[5:].strip(), m_rev.group(1) if m_rev else None))
    return out


def bloqueados_abiertos(memory_dir):
    """{id: que-espera} de las lineas `- [ ]` de _pendientes.md que llevan `_bloqueado:`."""
    path = os.path.join(memory_dir, "_pendientes.md")
    if not os.path.exists(path):
        return {}
    out = {}
    for linea in leer(path).splitlines():
        s = linea.strip()
        if not s.startswith("- [ ]"):
            continue
        m_id = CAMPO_ID.search(s)
        m_b = BLOQUEADO.search(s)
        if m_id and m_b:
            out[m_id.group(1)] = m_b.group(1).strip()
    return out


ORIGEN_SESION = re.compile(r"_origen:\s*\[\[(?:\.\./)*sessions/([^\]|#]+?)(?:\.md)?(?:[|#][^\]]*)?\]\]")


def origenes_abiertos(memory_dir):
    """{id: slug de la sesion de origen} de las lineas `- [ ]` de _pendientes.md."""
    path = os.path.join(memory_dir, "_pendientes.md")
    if not os.path.exists(path):
        return {}
    out = {}
    for linea in leer(path).splitlines():
        s = linea.strip()
        m_id, m_o = CAMPO_ID.search(s), ORIGEN_SESION.search(s)
        if s.startswith("- [ ]") and m_id and m_o:
            out[m_id.group(1)] = m_o.group(1)
    return out


# Un defecto de `## Bugs fixed` que nombra al adversario o a su veredicto (bugs.veredicto_break).
# Solo "adversari…"/"adversar…" (adversario, adversary, adversarial): "break" o "veredicto" sueltos
# salen en defectos que no tienen nada que ver (adversario de 2.42.0).
MENCION_ADVERSARIO = re.compile(r"adversar", re.I)


def bullets_bugs(sec_bugs):
    """Items de primer nivel de `## Bugs fixed`, excluido `Ninguno`, como pares (propio, bloque).
    `bloque` = el item con todo lo que cuelga de el; `propio` = solo su texto, hasta el primer
    sub-item. El campo de cierre se busca en `propio`: un hijo con `_verificado:` no puede tapar a
    un padre sin campo (adversario, ronda 2: `- defecto sin campo` + `  - otro _verificado: x_`
    pasaba como un solo defecto verificado)."""
    out, actual, col = [], None, 0
    for l in sec_bugs.splitlines():
        # Primer nivel = marcador de lista de Markdown con 0-3 espacios delante: `-`, `*`, `+` o
        # `1.`/`1)`. Solo `-`/`*` en la columna 0 dejaba pasar en silencio `+ …`, `1. …` y ` - …`
        # (adversario, ronda 1; una ficha real de otra instalacion usa lista numerada aqui). Como
        # en CommonMark, un marcador sangrado hasta la columna del CONTENIDO del item de arriba
        # (2 espacios bajo `- `, 3 bajo `1. `, o un tab) es un hijo.
        l = l.expandtabs(4)
        m = BULLET_PRIMER_NIVEL.match(l)
        if m and (actual is None or len(m.group(1)) < col):
            col = m.end()
            if actual is not None:
                out.append(actual)
            actual = [l, [l]]          # [propio, lineas del bloque]
        elif actual is not None and l.strip():
            if SUB_ITEM.match(l) or len(actual[1]) > len(actual[0].splitlines()):
                actual[1].append(l)    # un sub-item, o cualquier cosa despues de uno
            else:
                actual[0] += "\n" + l
                actual[1].append(l)
    if actual is not None:
        out.append(actual)
    return [(propio, "\n".join(bl)) for propio, bl in out
            if not re.match(r"^ {0,3}(?:[-*+]|\d+[.)])\s+\**\s*ninguno\**\s*\.?\s*$", propio, re.I)]

def ids_historicos(memory_dir):
    """Todos los `p-…` que la memoria registro alguna vez: abiertos y filas mensuales."""
    ids = set()
    for p in [os.path.join(memory_dir, "_pendientes.md")] + \
            sorted(glob.glob(os.path.join(memory_dir, "pendientes", "*.md"))):
        if os.path.exists(p):
            ids |= set(ID_PENDIENTE.findall(leer(p)))
    return ids


def linea_proximo_paso(sec_retomar):
    """La linea `Proximo paso: …` del snippet (sin `**` y con o sin tilde), o None."""
    for l in sec_retomar.splitlines():
        s = l.strip().strip("*").strip()
        low = s.lower()
        for pref in ("proximo paso:", "próximo paso:", "**proximo paso:**", "**próximo paso:**"):
            if low.startswith(pref):
                return s[len(pref):].strip().strip("*").strip()
    return None


# El caso 4 de `<next-step>` se QUITO en 2.33.0 (p-daf3051915, defecto 2): era la salida generica
# que el agente tomaba teniendo trabajo propio sin cerrar (sesion 5790b9f2: "revisar
# _pendientes.md y proponer siguiente prioridad" mientras el defecto hallado en vivo seguia sin
# registrar). Se reconoce cuando la linea EMPIEZA por su texto, no cuando lo contiene: el snippet
# correcto de esa misma sesion citaba la frase entre comillas para explicar el defecto
# ('el caso 4 ("revisar _pendientes.md…") es una salida generica') y contarla ahi era un falso
# positivo sobre el cierre bueno. Una variante que no empiece asi y no cite id la atrapa igual
# el requisito de `_id` de mas abajo.
CASO4_GENERICO = re.compile(r"^\W*(?:revisar\s+`?_pendientes(?:\.md)?`?|proponer\s+(?:la\s+)?siguiente\s+prioridad)",
                            re.I)


def marcados_rezagados(memory_dir):
    path = os.path.join(memory_dir, "_pendientes.md")
    if not os.path.exists(path):
        return []
    return [l.strip() for l in leer(path).splitlines() if l.strip().startswith("- [x]")]


# Marcadores que un `corrige:` de comando puede llevar: solo lo que el audit NO puede saber. Todo
# lo demas va escrito, para que el comando corra tal cual (p-01a16467ad: un `…` literal o un
# argumento de mas hacian salir 2 al script, y el agente lo descubria al ejecutarlo en el cierre).
ANOTACION_FASE = re.compile(r"\s*\(fase de plan-[A-Za-z0-9._-]+\)")
FRONTMATTER_STATUS = re.compile(r"^status:\s*(\S.*?)\s*$", re.M)
TITULO_H1 = re.compile(r"^#\s+(.+?)\s*$", re.M)
COMPACTA = 'python3 "$JBIN/journal-compact.py" --memory-dir "$MEMORY_DIR"'


def frontmatter_status(texto):
    """`status:` del frontmatter (entre los dos `---` iniciales), o None."""
    if not texto.startswith("---"):
        return None
    fin = texto.find("\n---", 3)
    m = FRONTMATTER_STATUS.search(texto[:fin] if fin > 0 else "")
    return m.group(1) if m else None


def titulo_h1(texto):
    m = TITULO_H1.search(texto)
    return m.group(1) if m else None


def corrige_plan_upsert(memory_dir, plan, fila, slug):
    """El `plan.upsert` que deja la fila de `plan` apuntando a esta sesion. Titulo y status salen
    de la fila si existe (sin la anotacion `(fase de plan-X)`: el compactador la conserva, y
    copiarla la duplicaria), si no del plan en disco; un status que no esta en ningun sitio queda
    como `<status>`, nunca inventado."""
    texto = ""
    ruta = os.path.join(memory_dir, "plans", plan + ".md")
    if os.path.exists(ruta):
        texto = leer(ruta)
    titulo = status = None
    if fila:
        alias = re.search(r"\[\[plans/[^\]|]+\|([^\]]+)\]\]", fila[0])
        titulo = alias.group(1).strip() if alias else None
        status = ANOTACION_FASE.sub("", fila[1]).strip() if len(fila) > 1 else None
    titulo = titulo or titulo_h1(texto) or plan
    status = status or frontmatter_status(texto)
    slug_plan = plan[len("plan-"):] if plan.startswith("plan-") else plan
    return ('python3 "$JBIN/journal-emit.py" --type plan.upsert --slug ' + shlex.quote(slug_plan)
            + " --title " + shlex.quote(titulo)
            + " --status " + (shlex.quote(status) if status else "'<status>'")
            + " --sesion " + shlex.quote(f"[[sessions/{slug}]]"))


def titulo_plano(celda):
    """Titulo de una celda de _plans-index.md como lo compara `plain()` del compactador: sin
    wikilink, sin `(inline)`, sin enfasis, en NFC y en minusculas. Sin el NFC, un titulo con la
    misma letra en otra forma Unicode (e + tilde combinada) no chocaba aqui y si en el
    compactador (adversario, ronda 2 de p-01a16467ad)."""
    t = re.sub(r"\[\[([^\]|]*?)(?:\|([^\]]*))?\]\]", lambda m: m.group(2) or m.group(1), celda)
    t = re.sub(r"\((?:inline|backfill)\)", "", t, flags=re.I)
    t = unicodedata.normalize("NFC", re.sub(r"[*_`]", "", t))
    return " ".join(t.split()).lower()


def filas_tabla(path):
    """Filas `| a | b | ... |` de un indice, ya troceadas en celdas."""
    if not os.path.exists(path):
        return []
    filas = []
    for linea in leer(path).splitlines():
        s = linea.strip()
        if not s.startswith("|"):
            continue
        # Partir por `|` a secas rompe toda fila con wikilink de alias: `[[plans/x\|Titulo]]`
        # lleva el `|` ESCAPADO dentro de la celda, y el corte ingenuo la parte en dos, corriendo
        # todas las columnas siguientes una posicion. Asi, la celda `Sesion` de _plans-index.md
        # salia siendo la fecha y el chequeo del plan.upsert daba falso negativo.
        celdas = [c.strip().replace("\\|", "|") for c in SEPARADOR_CELDA.split(s.strip("|"))]
        if all(set(c) <= set("-: ") for c in celdas):   # separador
            continue
        filas.append(celdas)
    return filas


def linea_sigue_abierto(sec_retomar):
    """La linea `Sigue abierto: …` del snippet, o "" si no esta.

    Todo lo del tope se mide SOBRE ESTA LINEA, no sobre el bloque entero: buscar el marcador o
    contar ids en todo `## Como retomar` dejaba pasar tres ids y un `+N mas` correcto escritos en
    cualquier otro renglon (por ejemplo dentro de `No repitas:`), que no es lo que manda Step 8."""
    for l in sec_retomar.splitlines():
        s = l.strip()
        if s.lower().startswith("sigue abierto:"):
            return s
    return ""


def _tope_valido(linea, nombrados, responsabilidad):
    """El tope de Step 8 solo cubre lo omitido si se cumplen las TRES condiciones, y las tres
    medidas sobre la linea `Sigue abierto:`: se nombraron exactamente los 3 del tope, hay marcador
    `+N mas`, y esa N es el numero real de omitidos.

    `responsabilidad` son los pendientes que le tocan a ESTA linea, o sea los abiertos de la
    sesion menos los que ya salen en otra parte del snippet (Step 8 permite que el de
    `Proximo paso` no se repita aqui).

    Sin la aritmetica, `Sigue abierto: +1 mas en _pendientes.md.` — sin nombrar a nadie — tapaba
    diez pendientes abiertos. Y sin acotarlo a la linea, el marcador valia desde cualquier otro
    renglon del bloque. Con varios marcadores se exige que TODOS cuadren, no solo el primero:
    mirar solo el primero dejaba contradicciones sin revisar detras."""
    if not linea:
        return False
    if nombrados != min(TOPE_SIGUE_ABIERTO, responsabilidad):
        return False
    marcadores = MAS_PENDIENTES.findall(linea)
    if not marcadores:
        return False
    return all(int(n) == responsabilidad - nombrados for n in marcadores)


def corre_git(repo_root, *args):
    try:
        r = subprocess.run(["git", "-C", repo_root] + list(args),
                           capture_output=True, text=True, timeout=20, encoding="utf-8", errors="replace")
    except Exception:
        return None
    if r.returncode != 0:
        return None
    return r.stdout.strip()


def _commit_mod():
    """checkpoint-commit.py como modulo: la MISMA definicion de que es propio (ficha + plans/research
    que enlaza) que usa Step 6, para que el audit no mida otra cosa que la que se commitea."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "_cc", os.path.join(os.path.dirname(os.path.abspath(__file__)), "checkpoint-commit.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def plan_activo(memory_dir, slug):
    """True si el plan esta `active`: su fila de _plans-index.md (columna Status) o, sin fila, el
    `status:` de su frontmatter (2.56.0, caso 1 de `snippet.proximo_paso`)."""
    for f in filas_tabla(os.path.join(memory_dir, "_plans-index.md")):
        if f and len(f) > 1 and re.search(r"\[\[plans/" + re.escape(slug) + r"(?:\||\]\])", f[0]):
            return f[1].strip().lower().startswith("active")
    ruta = os.path.join(memory_dir, "plans", slug + ".md")
    m = re.search(r"^status:\s*(\S+)", leer(ruta), re.M) if os.path.exists(ruta) else None
    return bool(m) and m.group(1).lower().startswith("active")


def _paso_ajeno_mod():
    """paso_ajeno.py como modulo (2.63.43): lee los transcripts para snippet.paso_*."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "_pa", os.path.join(os.path.dirname(os.path.abspath(__file__)), "paso_ajeno.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _tomados_por_otra(ids, texto, memory_dir):
    """Los `ids` que otra sesion viva tiene marcados en `.tomados.json` (tomados.ocupantes, la misma
    lectura que el aviso del Step 8a2). La sesion propia sale del `session_id` de la ficha; sin el no
    consulta. Falla abierto: un error devuelve un conjunto vacio."""
    try:
        import tomados
        sid = str(_afines_mod().frontmatter(texto).get("session_id") or "").strip()
        casa = os.environ.get("HOME") or os.path.expanduser("~")
        return {i for i, _ in tomados.ocupantes(ids, sid, tomados.ruta_marcas(memory_dir),
                                                os.path.join(casa, ".claude", "sessions"))}
    except Exception:
        return set()


def _afines_mod():
    """pendientes_afines.py como modulo: la MISMA `fecha_futura` que filtra la linea de afines, para
    que el audit y el snippet no lean la fecha de dos formas (2.56.0)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "_af", os.path.join(os.path.dirname(os.path.abspath(__file__)), "pendientes_afines.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def git_memoria(h, memory_dir, session_file):
    """14b/15 (2.52.0). El repo que se mide es el que CONTIENE memory/ (en un worktree enlazado, el
    principal: memory-home.sh), no el cwd de la sesion.
      git.commit_solo_propio  el ultimo commit que toca la ficha no trae fichas/planes/research de
                              otra sesion (Step 6 con checkpoint-commit.py). Hasta 2.51.0 Step 6 hacia
                              `git add memory/` y barria lo ajeno: en una instalacion real, 19 archivos en un commit.
      git.ficha_sin_commitear lo PROPIO sin commitear al llegar aqui es un Step 6 que no corrio. Lo
                              compartido sucio es el hash de 6c (lo commitea Step 8f). Lo de otras
                              sesiones es suyo: se cuenta y no se toca."""
    try:
        import memhome
        mem = os.path.realpath(memhome.normaliza(memory_dir))
    except Exception:
        mem = os.path.realpath(memory_dir)
    repo = corre_git(mem, "rev-parse", "--show-toplevel")
    if repo is None:
        return
    repo = os.path.realpath(repo)
    if subprocess.run(["git", "-C", mem, "check-ignore", "-q", mem], capture_output=True).returncode == 0:
        h.append(Hallazgo(DISENO, "git.ficha_sin_commitear",
                          "memory/ esta en .gitignore: el checkpoint no commitea memoria"))
        return
    try:
        cc = _commit_mod()
        ficha = os.path.realpath(session_file)
        propias = {os.path.relpath(p, repo).replace(os.sep, "/") for p in [ficha] + cc.enlazados(mem, ficha)}
        por_sesion = tuple(os.path.relpath(os.path.join(mem, d), repo).replace(os.sep, "/") + "/"
                           for d in cc.POR_SESION)
    except Exception:
        return
    rel_ficha = os.path.relpath(ficha, repo).replace(os.sep, "/")

    ultimo = corre_git(repo, "-c", "core.quotePath=false", "log", "-1", "--format=%h", "--", rel_ficha)
    if ultimo:
        nombres = (corre_git(repo, "-c", "core.quotePath=false", "show", "--name-only", "--format=", ultimo) or "").splitlines()
        ajenos = [n for n in nombres if n.startswith(por_sesion) and n not in propias]
        if ajenos:
            h.append(Hallazgo(SALTADO, "git.commit_solo_propio",
                              f"el commit {ultimo} trae {len(ajenos)} archivo(s) de otras sesiones "
                              "(fichas/planes/research que esta ficha no enlaza)", lineas=ajenos[:10],
                              corrige="no lo deshagas sin hablar con el usuario: avisale que commit "
                                      "y que archivos; desde 2.52.0 Step 6 usa checkpoint-commit.py"))
        else:
            h.append(Hallazgo(HECHO, "git.commit_solo_propio",
                              f"el commit {ultimo} solo trae lo de esta sesion y lo compartido"))

    # Sin corre_git: su .strip() se come el espacio de la primera linea (" M ruta") y l[3:] corta mal.
    try:
        st = subprocess.run(["git", "-c", "core.quotePath=false", "-C", repo, "status", "--porcelain", "--untracked-files=all", "--", mem],
                            capture_output=True, text=True, timeout=20, encoding="utf-8", errors="replace")
    except Exception:
        return
    if st.returncode != 0:
        return
    rutas = [l[3:].strip().strip('"') for l in st.stdout.splitlines() if len(l) > 3]
    rutas = [r.split(" -> ")[-1] for r in rutas]
    mias = [r for r in rutas if r in propias]
    ajenas = [r for r in rutas if r.startswith(por_sesion) and r not in propias]
    comp = [r for r in rutas if not r.startswith(por_sesion)]
    if not ultimo:
        h.append(Hallazgo(SALTADO, "git.ficha_sin_commitear",
                          "la ficha no esta en ningun commit: Step 6 no corrio o fallo",
                          corrige="corre Step 6 (checkpoint-commit.py) y vuelve a correr el audit"))
        return
    partes = []
    if mias:
        partes.append(f"{len(mias)} propio(s) con cambios posteriores al commit (el hash de 6c en "
                      "la ficha: entra en Step 8f)")
    if comp:
        partes.append(f"{len(comp)} compartido(s) sin commitear (el hash de 6c: entra en Step 8f)")
    if ajenas:
        partes.append(f"{len(ajenas)} de otras sesiones (los commitea su sesion; no los barras)")
    if partes:
        h.append(Hallazgo(DISENO, "git.ficha_sin_commitear", "; ".join(partes)))
    else:
        h.append(Hallazgo(HECHO, "git.ficha_sin_commitear", "memory/ sin cambios sin commitear"))


def sello_de_sesion(h, session_file, texto, hoy):
    """`ficha.session_id` (2.72.0, plan de hilos H7): la ficha de ESTA sesion quedo sin `session_id`
    habiendo `CLAUDE_CODE_SESSION_ID`. Medido en otro proyecto: 8 fichas de 315 quedaron sin sello
    y el cierre solo lo decia en prosa; sin sello, `stamp-hilo.py`, el hook de cierre y
    `/backfill-3t` tratan la ficha como de nadie.

    Sin la variable no hay hallazgo: no esta documentada y hay modos donde no existe (p-47491788b6).
    Una ficha que esta sesion no escribio tampoco, ni una con fecha a mas de un dia de las fechas
    de la sesion (`ficha_de_la_sesion`): el audit tambien corre sobre fichas viejas, y ahi un
    SALTADO propondria sellar con el id de quien audita. Y si el sello la rechaza, solo sale cuando
    la sesion la creo con un Write aplicado (`creo_la_ficha`, la evidencia del sello): una ficha de
    ayer o de manana que la sesion solo edito es de otra. Limite: una ficha de hoy de OTRA sesion, sin sello, que esta sesion edito, si sale
    SALTADO (la regla de fecha del sello tampoco las distingue)."""
    sid = (os.environ.get("CLAUDE_CODE_SESSION_ID") or "").strip()
    if not sid:
        return
    # El sello se lee como lo lee stamp-session-id.py (admite sangria): con otra lectura, una ficha
    # ya sellada salia "sin sello" aqui y "ya sellada" alli.
    fin = texto.find("\n---", 3) if texto.startswith("---") else -1
    m_sello = re.search(r"^\s*session_id\s*:\s*(\S+)\s*$", texto[:fin + 1] if fin != -1 else "", re.M)
    sello = m_sello.group(1).strip() if m_sello else ""
    if sello == sid:
        h.append(Hallazgo(HECHO, "ficha.session_id", "la ficha lleva el session_id de esta sesion"))
        return
    if sello:
        return   # sellada por otra sesion: no es la ficha de esta (ficha_de_la_sesion, abajo, tambien la rechaza)
    nombre = os.path.basename(session_file)
    sin_comprobar = Hallazgo(
        PARCIAL, "ficha.session_id",
        "la ficha no lleva session_id y no se pudo comprobar si es de esta sesion (no se encontro "
        "la transcripcion de CLAUDE_CODE_SESSION_ID, esta en varios proyectos o no se pudo leer)",
        corrige="ninguno automatico: dilo en Step 7; /backfill-3t la une por evidencia de escritura")
    try:
        af = _afines_mod()
        trans = af.transcripcion_de(sid)
        # La guardia de journal-emit y stamp-hilo: escrita por esta transcripcion y con fecha a un
        # dia como mucho de sus fechas. Una ficha vieja que la sesion edito no pasa.
        propia = bool(trans) and af.ficha_de_la_sesion(session_file, trans, sid)
    except Exception:
        trans, propia = None, False
    if not trans:
        # Sin transcripcion no se sabe de quien es la ficha. Solo se dice para una de hoy, de ayer
        # o de manana (la que se nombro con la fecha UTC), y como PARCIAL: no hay comando.
        m = re.match(r"(\d{4}-\d{2}-\d{2})-", nombre)
        try:
            cerca = bool(m) and abs((datetime.date.fromisoformat(m.group(1))
                                     - datetime.date.fromisoformat(hoy)).days) <= 1
        except ValueError:
            cerca = False
        if cerca:
            h.append(sin_comprobar)
        return
    if not propia:
        return   # no es la ficha de esta sesion (no la escribio, o es de otros dias)
    stamp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stamp-session-id.py")
    base = [stamp, session_file, sid, "--jsonl-dir", os.path.dirname(trans)]
    try:
        r = subprocess.run([sys.executable] + base + ["--dry-run"],
                           capture_output=True, text=True, timeout=60)
        razon = (r.stdout or r.stderr or "").strip().splitlines()[-1:] or ["(sin salida)"]
        sellaria = r.returncode == 0 and "reason=en-seco:sellada" in razon[0]
    except Exception as exc:
        razon, sellaria = [f"no se pudo correr stamp-session-id.py: {exc}"], False
    try:
        creada = af.creo_la_ficha(trans, nombre)
    except Exception:
        creada = False
    if not sellaria and not creada:
        # El sello la rechaza y esta sesion solo la edito: es la ficha de ayer o de manana de otra
        # sesion, no la suya (revisor independiente, ronda 2).
        return
    if sellaria:
        h.append(Hallazgo(SALTADO, "ficha.session_id",
                          "la ficha de esta sesion no lleva session_id y el sello se puede poner",
                          corrige="python3 " + " ".join(shlex.quote(x) for x in base)))
    else:
        h.append(Hallazgo(SALTADO, "ficha.session_id",
                          "la ficha de esta sesion no lleva session_id y el sello la rechaza",
                          razon,
                          corrige="ninguno automatico: no escribas session_id a mano ni renombres "
                                  "la ficha (rompe sus enlaces). Dilo en Step 7 con la razon"))


def avisos_script_en_seco(h, memory_dir, nombre_script, claves_problema):
    """Corre <nombre_script> en seco (sin --apply) contra memory_dir y agrega un Hallazgo con
    cualquier clave de `claves_problema` que salga > 0 en su stdout/stderr.

    Por que existe: `header_unrecognized=1` (repair-plans-index.py, repair-research-index.py) es
    el mismo patron que `header_issues=1` (repair-dualwrite.py) que motivo este archivo entero —
    una tabla que el reparador no pudo migrar sin adivinar (columna ambigua, ej. p-ccc013b53d:
    "Session" sostiene el wikilink real en una instalacion y es solo metadata en otras) se queda
    de solo lectura para siempre, y sin este chequeo el cierre solo la reporta si el agente que
    corrio Step 6 se acuerda de un numero que vio antes en Step 3-pre. No se repara aqui — la
    ambiguedad que produjo `header_unrecognized` es precisamente la que ningun script debe
    adivinar; esto solo garantiza que nadie deje de VERLA."""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    ruta = os.path.join(script_dir, nombre_script)
    etiqueta = nombre_script.replace(".py", "").replace("repair-", "")
    clave_hallazgo = f"avisos.scripts.{etiqueta}"
    if not os.path.exists(ruta):
        return
    try:
        r = subprocess.run([sys.executable, ruta, memory_dir],
                           capture_output=True, text=True, timeout=120)
        salida = (r.stdout or "") + (r.stderr or "")
    except Exception as exc:
        h.append(Hallazgo(SALTADO, clave_hallazgo,
                          f"no se pudo medir {nombre_script} en seco: {exc}"))
        return
    if r.returncode != 0:
        # No confundir "el script crasheo" con "el script no encontro avisos" — ambos dejan
        # `avisos` vacio si solo se mira si las claves conocidas aparecen en la salida (rio abajo),
        # y sin este chequeo un traceback en stderr (encoding, permisos, un bug del propio
        # reparador) se reportaba como `HECHO ... sin avisos`, exactamente el falso negativo que
        # esta funcion existe para evitar (adversario externo, ronda de p-ccc013b53d).
        h.append(Hallazgo(SALTADO, clave_hallazgo,
                          f"{nombre_script} en seco termino con codigo {r.returncode} — no midio "
                          "nada, no asumas 'sin avisos'",
                          [(salida or "(sin salida)").strip()[-500:]]))
        return
    if not salida:
        return
    avisos = []
    for clave in claves_problema:
        m = re.search(clave + r"=(\d+)", salida)
        if m and int(m.group(1)) > 0:
            avisos.append(f"{clave}={m.group(1)}")
    if avisos:
        h.append(Hallazgo(SALTADO, clave_hallazgo,
                          f"{nombre_script} en seco reporta avisos que el cierre debe decir",
                          avisos,
                          corrige="ninguno automatico: son migraciones o ambiguedades que piden "
                                  "criterio humano. Reportalos en Step 7 diciendo que bloquean, no "
                                  "solo el numero"))
    else:
        h.append(Hallazgo(HECHO, clave_hallazgo, f"{nombre_script} en seco: sin avisos"))


def auditar(memory_dir, session_file, repo_root, usar_git, hoy, solo_snippet=False, veredicto_adv=None,
            preguntas_usuario=None, encabezados_usuario=None, transcript=None):
    h = []
    texto = leer(session_file)
    secs = secciones(texto)
    slug = os.path.basename(session_file)
    if slug.endswith(".md"):
        slug = slug[:-3]
    sec_retomar = seccion_por_prefijo(secs, "Como retomar") or ""

    # 1. Secciones obligatorias de la ficha
    faltan = [n for n in SECCIONES_OBLIGATORIAS if seccion_por_prefijo(secs, n) is None]
    if faltan:
        h.append(Hallazgo(SALTADO, "ficha.secciones",
                          f"{len(faltan)} seccion(es) obligatoria(s) sin escribir en la ficha",
                          [f"## {n}" for n in faltan]))
    else:
        h.append(Hallazgo(HECHO, "ficha.secciones",
                          f"{len(SECCIONES_OBLIGATORIAS)}/{len(SECCIONES_OBLIGATORIAS)} "
                          "secciones obligatorias presentes"))

    # 1b. El sello de `session_id` (Step 5c-bis). No es de Step 8: fuera de --solo-snippet.
    if not solo_snippet:
        sello_de_sesion(h, session_file, texto, hoy)

    # 2. Step 3a: reconciliacion. Un pendiente cuenta como REVISADO solo si su id aparece en la
    # seccion donde Step 3d escribe la reconciliacion (`## Pendientes`) o en el bloque de
    # recordatorios de calendario (Step 8c) — NO en cualquier parte del documento.
    #
    # La version anterior buscaba el id en TODO el texto, y eso no medía reconciliacion sino
    # mencion: un adversario construyo una ficha que nombraba de pasada un pendiente vencido hoy
    # en `## Contexto`, con la frase "no se reviso su vencimiento, solo se cito aqui", y el audit
    # devolvia HECHO en 3a y en vencidos — el hueco exacto que este mecanismo existe para romper,
    # blanqueado por el propio instrumento.
    # Y dentro de esas secciones, solo en las LINEAS que reconcilian de verdad:
    #   - en `## Pendientes`, una linea de lista `- [ ]` / `- [x]` (la forma que manda Step 3d);
    #   - en `## Recordatorios de calendario`, solo si la seccion trae al menos un bloque real
    #     (`### YYYY-MM-DD — Titulo`, Step 8c-2), no un id aparcado en prosa.
    # Acotar solo la SECCION no bastaba: un adversario metio dentro de `## Pendientes` la frase
    # "no llegamos a revisar p-9999999999" y el audit devolvio HECHO en 3a, en vencidos y en la
    # linea RECONCILIACION. Mencion sigue sin ser reconciliacion, este la mencion donde este.
    abiertos = pendientes_abiertos(memory_dir)
    _sec_pend_raw = seccion_por_prefijo(secs, "Pendientes") or ""
    _sec_cal = seccion_por_prefijo(secs, "Recordatorios de calendario") or ""
    _lineas_reconcilian = [l for l in _sec_pend_raw.splitlines()
                           if LINEA_PENDIENTE.match(l.strip())]
    if BLOQUE_CALENDARIO.search(_sec_cal) or YA_AGENDADO.search(_sec_cal):
        _lineas_reconcilian.append(_sec_cal)
    # `— _relacionado: p-…_` (2.55.0) nombra OTRO pendiente: copiar la linea de Tier 2 a la ficha
    # no reconcilia a los que cita (adversario externo, 2.55.0).
    ids_en_ficha = set(ID_PENDIENTE.findall("\n".join(
        RELACIONADO_COLA.sub("", l) for l in _lineas_reconcilian)))
    # Contar por id DISTINTO, no por linea: `_pendientes.md` puede traer el mismo id en dos lineas
    # abiertas (defecto de datos, ver la comprobacion `pendientes.duplicados` mas abajo), y contar
    # lineas hacia que R e incluso N mintieran — medido dogfoodeando este mismo checkpoint: la
    # linea declaraba 8 de 95 y el audit exigia 9 de 95 porque un id reconciliado estaba dos veces.
    ids_abiertos = {p[0] for p in abiertos if p[0]}
    revisados = ids_abiertos & ids_en_ficha
    sin_id = [p for p in abiertos if not p[0]]
    total_abiertos = len(ids_abiertos) + len(sin_id)
    sin_revisar = total_abiertos - len(revisados)
    if not abiertos:
        h.append(Hallazgo(HECHO, "pendientes.3a", "no hay pendientes abiertos que reconciliar"))
    elif sin_revisar == 0:
        h.append(Hallazgo(HECHO, "pendientes.3a",
                          f"los {total_abiertos} pendientes abiertos estan reconciliados en la ficha"))
    else:
        # Un pendiente SIN id no se puede casar con la ficha por id: cuenta como sin revisar y se
        # dice aparte, porque el motivo es distinto (linea anterior a 2.12.0, la arregla
        # enrich-memory.py --only id) y callarlo lo haria pasar por revisado.
        extra = f" ({len(sin_id)} sin id, no casables)" if sin_id else ""
        h.append(Hallazgo(PARCIAL, "pendientes.3a",
                          f"{len(revisados)} de {total_abiertos} revisados — "
                          f"{sin_revisar} sin revisar{extra}, barrido completo en /triage-3t"))

    # 2-bis. La linea `RECONCILIACION:` de Step 3a/3d tiene que quedar EN LA FICHA, no solo
    # impresa. Sin esto el contrato "recortarla en silencio ya no es posible" seria falso: el
    # adversario lo marco como la unica afirmacion del cambio sin nada que la sostenga.
    # Mide ademas que los numeros declarados coincidan con los medidos aqui: una linea con
    # numeros inventados pasa el grep pero no este aserto.
    # La linea se busca SOLO en `## Pendientes`: en cualquier otro sitio no es la linea que Step 3d
    # manda escribir, y aceptarla en cualquier parte volveria el chequeo auto-consistente en vez de
    # exigente.
    m_rec = RECONCILIACION.search(_sec_pend_raw)
    fecha_ficha = FECHA_FRONTMATTER.search(texto)
    fecha_ficha = fecha_ficha.group(1) if fecha_ficha else None
    if not abiertos:
        h.append(Hallazgo(HECHO, "pendientes.reconciliacion_linea",
                          "sin pendientes abiertos: la linea no aplica"))
    elif not m_rec and fecha_ficha and fecha_ficha < DESDE_RECONCILIACION:
        # Una ficha anterior a 2.28.0 no pudo escribir una linea que no existia. Marcarla como
        # SALTADO seria un falso positivo en cada corrida retroactiva, y un muro de falsos
        # positivos ciega igual que el silencio.
        h.append(Hallazgo(DISENO, "pendientes.reconciliacion_linea",
                          f"ficha del {fecha_ficha}, anterior a {DESDE_RECONCILIACION}: la linea "
                          "no existia todavia"))
    elif not m_rec:
        h.append(Hallazgo(SALTADO, "pendientes.reconciliacion_linea",
                          "la ficha no lleva la linea RECONCILIACION: de Step 3d",
                          corrige=f"escribe en `## Pendientes`: RECONCILIACION: {len(revisados)} de "
                                  f"{total_abiertos} pendientes abiertos revisados — "
                                  f"{sin_revisar} sin revisar, barrido en /triage-3t"))
    elif (int(m_rec.group(1)), int(m_rec.group(2))) != (len(revisados), total_abiertos):
        h.append(Hallazgo(SALTADO, "pendientes.reconciliacion_linea",
                          f"la linea declara {m_rec.group(1)} de {m_rec.group(2)} y lo medido aqui "
                          f"es {len(revisados)} de {total_abiertos}",
                          corrige="corrige los numeros de la linea; no los escribas de memoria"))
    else:
        h.append(Hallazgo(HECHO, "pendientes.reconciliacion_linea",
                          "la linea esta en la ficha y sus numeros cuadran"))

    # 2-ter. Ids duplicados entre lineas abiertas. Es un defecto de datos que `repair-dualwrite`
    # no mira (cuenta filas de Tier 3 que faltan, no lineas de Tier 2 repetidas), y que ademas
    # falsea cualquier conteo por linea. Salio dogfoodeando: 3 ids con dos lineas abiertas cada uno.
    dup = sorted(i for i, n in collections.Counter(
        p[0] for p in abiertos if p[0]).items() if n > 1)
    if dup:
        h.append(Hallazgo(SALTADO, "pendientes.duplicados",
                          f"{len(dup)} id(s) aparecen en mas de una linea abierta de _pendientes.md",
                          dup,
                          corrige="no se arregla solo: decide cual linea sobrevive y cierra la otra "
                                  "con pendiente.resolve --estado superseded"))
    else:
        h.append(Hallazgo(HECHO, "pendientes.duplicados", "ningun id repetido entre los abiertos"))

    # 3. Pendientes con fecha de revision vencida o de hoy que esta ficha no menciona
    vencidos = [p for p in abiertos
                if p[2] and p[2] <= hoy and (p[0] is None or p[0] not in ids_en_ficha)]
    if vencidos:
        h.append(Hallazgo(SALTADO, "pendientes.vencidos",
                          f"{len(vencidos)} pendiente(s) con revisar<={hoy} que esta ficha no menciona",
                          [f"{p[0] or '(sin id)'} (revisar {p[2]}) — {p[1][:90]}" for p in vencidos]))
    else:
        n_venc = sum(1 for p in abiertos if p[2] and p[2] <= hoy)
        texto_venc = f"{n_venc} con revisar<={hoy}, todos mencionados en la ficha" if n_venc else f"ninguno vence el {hoy} o antes"
        h.append(Hallazgo(HECHO, "pendientes.vencidos", texto_venc))

    # 4/5. Planes enlazados: bloque `## Estado` y fila del indice apuntando a ESTA sesion
    sec_plans = seccion_por_prefijo(secs, "Plans") or ""
    planes = sorted(set(WIKILINK_PLAN.findall(sec_plans)))
    if not planes:
        h.append(Hallazgo(HECHO, "plan.estado", "la ficha no enlaza ningun plan"))
    else:
        sin_estado, ausentes = [], []
        for p in planes:
            ruta = os.path.join(memory_dir, "plans", p + ".md")
            if not os.path.exists(ruta):
                ausentes.append(p)
                continue
            if seccion_por_prefijo(secciones(leer(ruta)), "Estado") is None:
                sin_estado.append(p)
        if ausentes:
            h.append(Hallazgo(SALTADO, "plan.archivo",
                              f"{len(ausentes)} plan(es) enlazado(s) que no existen en disco",
                              [f"plans/{p}.md" for p in ausentes]))
        if sin_estado:
            h.append(Hallazgo(SALTADO, "plan.estado",
                              f"{len(sin_estado)} plan(es) sin el bloque `## Estado` que Step 5 exige",
                              [f"plans/{p}.md" for p in sin_estado],
                              corrige="anade `## Estado` (fase actual / proxima accion / bloqueo / fecha) al plan"))
        if not ausentes and not sin_estado:
            h.append(Hallazgo(HECHO, "plan.estado",
                              f"los {len(planes)} plan(es) enlazado(s) tienen `## Estado`"))

        filas = filas_tabla(os.path.join(memory_dir, "_plans-index.md"))
        # La fila de un plan es la de SU enlace exacto, como `find_plan_rows` del compactador: con
        # la subcadena `[[plans/plan-demo`, la fila de plan-demo-v2 contaba como la de plan-demo,
        # y el corrige (que copia su titulo) acababa reescribiendo la fila del otro plan.
        # Adversario, ronda 1 de p-01a16467ad. Lo mismo para la celda Sesion.
        en_sesion = re.compile(r"\[\[sessions/" + re.escape(slug) + r"(?:\||\]\])")
        stale, ambiguos = [], []
        for p in planes:
            suyas = [f for f in filas
                     if f and re.search(r"\[\[plans/" + re.escape(p) + r"(?:\||\]\])", f[0])]
            fila = suyas[0] if suyas else None
            if len(suyas) > 1:
                stale.append((p, f"{len(suyas)} filas del mismo plan en _plans-index.md", None))
                ambiguos.append(f"{p} tiene {len(suyas)} filas (el compactador manda el evento a "
                                "cuarentena): dejale una")
            elif fila is None:
                stale.append((p, "sin fila en _plans-index.md", None))
                # Sin fila propia, el compactador busca por TITULO: si otra fila tiene el mismo,
                # el evento la reescribe como si fuera de este plan.
                ruta_p = os.path.join(memory_dir, "plans", p + ".md")
                tit = titulo_plano(titulo_h1(leer(ruta_p) if os.path.exists(ruta_p) else "") or p)
                if any(f and titulo_plano(f[0]) == tit for f in filas[1:]):
                    ambiguos.append(f"{p} no tiene fila y otra fila tiene su mismo titulo: el "
                                    "plan.upsert la reescribiria; dale un --title distinto")
            elif len(fila) < 4 or not en_sesion.search(fila[3]):
                stale.append((p, "la fila del indice no apunta a esta sesion", fila))
        if stale:
            comandos = " && ".join([corrige_plan_upsert(memory_dir, p, f, slug)
                                    for p, _, f in stale] + [COMPACTA])
            h.append(Hallazgo(SALTADO, "plan.indice",
                              f"{len(stale)} fila(s) de _plans-index.md sin actualizar "
                              "(falto el evento plan.upsert)",
                              [f"{p} — {m}" for p, m, _ in stale],
                              # Un caso que el comando no puede arreglar sin dano no recibe un
                              # comando para pegar: recibe la decision que falta, en prosa.
                              corrige=("antes de emitir, a mano: " + "; ".join(ambiguos)
                                       + ". Despues, con los valores revisados: " + comandos)
                                      if ambiguos else comandos))
        else:
            h.append(Hallazgo(HECHO, "plan.indice",
                              "la fila de cada plan enlazado apunta a esta sesion"))

    # 5-bis. Un plan mencionado por su RUTA dentro de `## Como retomar` que `## Plans` no enlaza.
    # Medido en `proyecto-vps` (2026-09-22, PR#238): la ficha escribio `## Plans` con "Ninguno —
    # sin cambios al plan desde el checkpoint anterior", y el propio snippet decia en prosa suelta
    # "el trabajo activo real es la Fase 7 pieza 3... ver memory/plans/plan-....md" en vez de usar
    # el caso 1 de `<next-step>` (que lee el `## Estado` de ESE plan y lo habria dado como accion
    # concreta, no generica). Sin el wikilink en `## Plans`, el caso 1 nunca puede aplicar: "sin
    # cambios al plan" no es lo mismo que "el plan no es el contexto de esta sesion", y confundir
    # una cosa con la otra es la misma fuente que la regla 214 de aprendizajes ya nombra (fallo de
    # RELACION, no de PERSISTENCIA). El usuario lo vio en vivo ("no hay un paso siguiente de la fase 7
    # en vez de que me des un prompt generico") y el propio agente lo corrigio en la misma sesion.
    # La membresia NO se mide solo contra `planes` (WIKILINK_PLAN exige `[[plans/…]]` exacto):
    # una ficha real enlaza con `[[../plans/plan-x]]` (ruta relativa desde `sessions/`) y ese
    # wikilink es valido, solo que otra forma — `WIKILINK_PLAN_LAXO` acepta cualquier numero de
    # `../` y compara por SLUG exacto, no por substring (un substring `plans/{p}` en el cuerpo de
    # `## Plans` da un falso NEGATIVO: "sin cambios en plans/plan-x (sigue igual)" en prosa suelta
    # cuenta como "enlazado" sin serlo, y un plan `plan-x-v2` enlazado deja pasar la mencion de
    # `plan-x` por prefijo — las dos formas se probaron en la ronda de adversario de esta sesion).
    #
    # La busqueda de menciones se acota a las lineas `Proximo paso:` y `Lee ` — las UNICAS donde
    # Step 8 declara la ruta de un plan (caso 1, y la extension de la linea `Lee` que Step 8
    # documenta mas abajo) — no a `## Como retomar` completo: un plan citado en `No repitas:`
    # ("el enfoque de memory/plans/plan-x.md ya se descarto") o en `Sigue abierto` no es una
    # afirmacion de "este es el proximo paso", y contarlo ahi disparaba SALTADO sobre una mencion
    # inocua (hallazgo real de la ronda de adversario). Ademas exige que el archivo exista: una
    # ruta rota o de otra convencion (`docs/plans/…`) no es "un plan de este proyecto sin
    # enlazar", es un problema distinto que este check no cubre.
    RUTA_PLAN = re.compile(r"\bmemory/plans/([\w.-]+?)\.md\b")
    # `(?:\.md)?` y `(?:#[^\]|]*)?`: un wikilink real puede traer la extension o un ancla de
    # seccion (`[[plans/x.md]]`, `[[plans/x#Estado]]`) sin dejar de ser el mismo plan `x` — sin
    # esto, ese wikilink SI enlaza pero la comparacion por slug exacto no lo reconocia (hallazgo
    # de la ronda de adversario, cero casos en el corpus real pero reproducible).
    WIKILINK_PLAN_LAXO = re.compile(r"\[\[(?:\.\./)*plans/([^\]|#]+?)(?:\.md)?(?:#[^\]|]*)?"
                                    r"(?:\|[^\]]*)?\]\]")
    # El prefijo se compara sin `**negrita**` y admitiendo la tilde real de "Próximo" — dos
    # fichas del corpus la usan (ninguna nombraba un plan ahi, pero el hueco es real, no
    # hipotetico).
    lineas_plan = "\n".join(l for l in sec_retomar.splitlines()
                            if l.strip().strip("*").lower()
                                .startswith(("proximo paso:", "próximo paso:", "lee ")))
    mencionados = set(RUTA_PLAN.findall(lineas_plan))
    planes_laxo = set(WIKILINK_PLAN_LAXO.findall(sec_plans))
    sin_enlazar = sorted(p for p in mencionados
                         if p not in planes_laxo
                         and os.path.isfile(os.path.join(memory_dir, "plans", p + ".md")))
    if sin_enlazar:
        h.append(Hallazgo(SALTADO, "plan.mencionado_no_enlazado",
                          f"{len(sin_enlazar)} plan(es) que `## Como retomar` nombra por ruta y "
                          "`## Plans` no enlaza",
                          [f"plans/{p}.md" for p in sin_enlazar],
                          corrige="si el plan es el contexto real de esta sesion, enlazalo en "
                                  "`## Plans` con `[[plans/<slug>]]` y deja que el caso 1 de Step "
                                  "8 lea su `## Estado`, en vez de nombrarlo suelto en prosa"))
    else:
        h.append(Hallazgo(HECHO, "plan.mencionado_no_enlazado",
                          "todo plan que el snippet nombra por ruta esta enlazado en `## Plans`"))

    # 6. Learnings: el topico existe en disco y esta indexado en _learnings.md
    sec_learn = seccion_por_prefijo(secs, "Learnings generados") or ""
    topicos = sorted(set(WIKILINK_LEARNING.findall(sec_learn)))
    if not topicos:
        h.append(Hallazgo(HECHO, "learnings.dualwrite", "la ficha no declara learnings"))
    else:
        # La fila del topic puede vivir en _learnings/topics.md si la memoria esta partida
        # (plan-learnings-subindices): se busca en la entrada y en los sub-indices que existan.
        idx = "\n".join(leer(p) for p in (os.path.join(memory_dir, "_learnings.md"),
                                           os.path.join(memory_dir, "_learnings", "topics.md"),
                                           os.path.join(memory_dir, "_learnings", "quick-reference.md"))
                         if os.path.exists(p))
        rotos = []
        for t in topicos:
            if not os.path.exists(os.path.join(memory_dir, "learnings", t + ".md")):
                rotos.append((t, "el archivo del topico no existe"))
            elif ("[[learnings/" + t) not in idx:
                rotos.append((t, "el topico no esta en _learnings.md"))
        if rotos:
            h.append(Hallazgo(SALTADO, "learnings.dualwrite",
                              f"{len(rotos)} topico(s) de learning sin dual write completo",
                              [f"{t} — {m}" for t, m in rotos]))
        else:
            h.append(Hallazgo(HECHO, "learnings.dualwrite",
                              f"los {len(topicos)} topico(s) existen y estan en _learnings.md"))

    # 6b. Cada learning de la ficha lleva su decision de dedup (Step 4, paso 0; 2.47.0). El evento
    # learning.add no deja la sesion en el topic: su session_id solo vive en el evento. Sale, por
    # orden, de --session > CLAUDE_SESSION_ID > THREET_SESSION_ID > CLAUDE_CODE_SESSION_ID (esta
    # desde 2.63.45), y sin ninguna es un id aleatorio por emision. Asi que no se pueden contar los
    # learning.add de ESTA sesion: se mira la ficha. Toda linea con
    # [[learnings/<topic>]] dice `decision: nueva|ya existe #N|corrige #N|reemplaza #N|retira #N`,
    # y la regla #N que cita existe en ese topic. Un titulo de la ficha no se compara con el del
    # topic: se resume a menudo, y exigirlo daria falsos SALTADO.
    malas = []
    for l in sec_learn.splitlines():
        mt = WIKILINK_LEARNING.search(l)
        if not mt:
            continue
        md = DECISION_LEARNING.search(l)
        if not md:
            malas.append(f"{l.strip()[:120]} — sin `decision:` valida")
            continue
        if md.group(2):
            n = int(md.group(2))
            tp = os.path.join(memory_dir, "learnings", mt.group(1) + ".md")
            nums = {int(x) for x in re.findall(r"^\s*(\d+)\.\s", leer(tp), re.M)} \
                if os.path.exists(tp) else set()
            if n not in nums:
                malas.append(f"{l.strip()[:120]} — {mt.group(1)} no tiene regla #{n}")
    if topicos and malas:
        h.append(Hallazgo(SALTADO, "learnings.decision",
                          f"{len(malas)} learning(s) de la ficha sin decision de dedup comprobable",
                          malas,
                          corrige="Step 4, paso 0: decide cada learning contra los vecinos que "
                                  "imprime `journal-emit.py --type learning.add ... --solo-vecinos` "
                                  "y escribe `decision: <nueva|ya existe #N (no emitido)|corrige #N|"
                                  "reemplaza #N|retira #N>` en su linea"))
    elif topicos:
        h.append(Hallazgo(HECHO, "learnings.decision",
                          "cada learning de la ficha lleva su decision de dedup"))

    # 7. Pendientes nuevos de la ficha con su fila mensual (Tier 3)
    sec_pend = seccion_por_prefijo(secs, "Pendientes") or ""
    ids_ficha = sorted(set(ID_PENDIENTE.findall(sec_pend)))
    if not ids_ficha:
        h.append(Hallazgo(HECHO, "pendientes.dualwrite", "la ficha no declara pendientes con id"))
    else:
        # Solo los mensuales YYYY-MM.md, no todo `*.md` del directorio. Ahi viven tambien los dos
        # archivos (`_caducados.md` y, desde 2.31.0, `_resueltos.md`), y con el glob ancho un id
        # que SOLO estuviera archivado contaba como "tiene su fila mensual" — el audit daba por
        # hecho un dual-write que no existe. Era falso ya con _caducados.md; _resueltos.md, que
        # crece en cada cierre, lo volvia el caso normal en vez de la excepcion.
        mensuales = "\n".join(leer(p) for p in sorted(glob.glob(
            os.path.join(memory_dir, "pendientes", "*.md")))
            if re.match(r"^\d{4}-\d{2}\.md$", os.path.basename(p)))
        huerfanos = [i for i in ids_ficha if i not in mensuales]
        if huerfanos:
            h.append(Hallazgo(SALTADO, "pendientes.dualwrite",
                              f"{len(huerfanos)} id(s) de la ficha sin fila en pendientes/YYYY-MM.md",
                              huerfanos,
                              # Step 3-pre: compactar escribe la fila de un pendiente.add sin
                              # aplicar; repair-dualwrite, la de una linea escrita a mano. Solo
                              # compactar dejaba la segunda igual y el re-audit seguia SALTADO.
                              corrige=COMPACTA + ' && python3 "$JBIN/repair-dualwrite.py" '
                                      '"$MEMORY_DIR" --apply --fix-pipes'))
        else:
            h.append(Hallazgo(HECHO, "pendientes.dualwrite",
                              f"los {len(ids_ficha)} id(s) tienen su fila mensual"))

    # 7-bis. Un pendiente nuevo nace solo con el si del usuario (2.53.0). Step 3b ya no emite
    # `pendiente.add` por su cuenta: propone cada candidato en un AskUserQuestion y escribe la
    # decision en `## Candidatos a pendiente`. Con la extraccion automatica los pendientes se
    # acumulaban (154 abiertos aqui, 2026-10-09) aunque la conciliacion cerrara los viejos: el
    # agente abria pendientes para cosas que no los merecian. Se mide la ESTRUCTURA: todo pendiente
    # abierto que nacio en esta sesion (`_origen` = esta ficha) tiene que salir como `guardado` con
    # su id; un `hecho` (2.54.0) trae su `_verificado:`. Limite: el script no ve el transcript; si la pregunta se hizo de verdad lo mide
    # `pendientes.candidatos_pregunta`, que solo emite el hook de cierre (`preguntas_usuario`).
    sec_cand = seccion_por_prefijo(secs, "Candidatos a pendiente")
    if fecha_ficha and fecha_ficha < DESDE_CANDIDATOS:
        h.append(Hallazgo(DISENO, "pendientes.candidatos",
                          f"ficha del {fecha_ficha}, anterior a {DESDE_CANDIDATOS}: los pendientes "
                          "nuevos no pasaban por el usuario"))
    else:
        malos = []
        guardados, decididos, no_guardados = set(), 0, 0
        citados = []   # (encabezado citado o None, inicio de la linea) de cada decision tomada
        # `_descartado:` de `## Bugs fixed`: el tercer cierre de un defecto solo vale si Step 3b lo
        # propuso y el usuario lo descarto. Sin esto, un agente que nunca pregunto cerraba el
        # defecto con `_descartado:` y el audit no veia nada (adversario de 2.53.0, ronda 1).
        n_desc_bugs = sum(1 for _, b in bullets_bugs(seccion_por_prefijo(secs, "Bugs fixed") or "")
                          if DESCARTADO_BUG.search(b))
        origen_c = origenes_abiertos(memory_dir)
        nacidos = sorted(i for i, o in origen_c.items() if o == slug)
        if sec_cand is None:
            # Sin pendientes nacidos aqui ni defectos descartados no hay nada que decidir: una ficha
            # de otro flujo (una que no corre Step 3b) no tiene por que llevar la seccion
            # (adversario externo de 2.53.0). Con algo que decidir, la falta es la omision.
            if nacidos or n_desc_bugs:
                malos.append("la ficha no lleva `## Candidatos a pendiente` (Step 3b) y la sesion "
                             "abrio pendientes o descarto defectos")
        else:
            for l in sec_cand.splitlines():
                s = l.strip()
                if not BULLET_PRIMER_NIVEL.match(l.expandtabs(4)) or \
                        re.match(r"^[-*+]\s+\**\s*ninguno\**\s*\.?\s*$", s, re.I):
                    continue
                m = DECISION_CANDIDATO.search(s)
                if not m:
                    malos.append(f"sin `decision: guardado p-…|hecho|descartado|sin confirmar`: {s[:70]}")
                    continue
                if m.group(1).lower() == "guardado":
                    ids_l = ID_PENDIENTE.findall(s)
                    if not ids_l:
                        malos.append(f"`guardado` sin el id que asigno el journal: {s[:70]}")
                    guardados |= set(ids_l)
                if m.group(1).lower() == "hecho":
                    evid_c = [e.strip() for e in VERIFICADO.findall(s)]
                    if not [e for e in evid_c if e and not re.fullmatch(r"<[^>]*>", e)]:
                        malos.append(f"`hecho` sin `_verificado: <evidencia>_`: {s[:70]}")
                if m.group(1).lower() in ("guardado", "descartado", "hecho"):
                    decididos += 1
                    mp = PREGUNTA_CANDIDATO.search(s)
                    citados.append((norm_encabezado(mp.group(1)) if mp else None, s[:60]))
                if m.group(1).lower() in ("descartado", "sin confirmar"):
                    no_guardados += 1
        if sec_cand is not None:
            historicos_c = ids_historicos(memory_dir)
            for i in sorted(guardados - historicos_c):
                malos.append(f"{i} sale como `guardado` y no existe en la memoria")
            sin_si = [i for i in nacidos if i not in guardados]
            for i in sin_si:
                malos.append(f"{i} nacio en esta sesion y no sale como `guardado` en "
                             "`## Candidatos a pendiente`: se creo sin la decision del usuario")
        if n_desc_bugs > no_guardados:
            malos.append(f"{n_desc_bugs} defecto(s) de `## Bugs fixed` con `_descartado:` y solo "
                         f"{no_guardados} candidato(s) `descartado`/`sin confirmar` en "
                         "`## Candidatos a pendiente`: un defecto se descarta proponiendolo en Step 3b")
        if malos:
            h.append(Hallazgo(SALTADO, "pendientes.candidatos",
                              f"{len(malos)} problema(s) en los pendientes nuevos de la sesion", malos,
                              corrige="Step 3b: pregunta cada candidato con AskUserQuestion (en una "
                                      "sesion supervisada, SendMessage al supervisor) y escribe "
                                      "su decision en `## Candidatos a pendiente` (`hecho` lleva "
                                      "`_verificado: <evidencia>_`). Si es un re-checkpoint y "
                                      "reescribiste la ficha, primero recupera las lineas "
                                      "`guardado` del checkpoint anterior: ese pendiente el "
                                      "usuario ya lo aprobo. Solo un pendiente que el "
                                      "usuario no aprobo se cierra con journal-emit.py --type "
                                      "pendiente.resolve --estado abandoned"))
        else:
            h.append(Hallazgo(HECHO, "pendientes.candidatos",
                              "cada pendiente nuevo de la sesion tiene la decision del usuario"))
        # 7-bis-bis. La razon de guardar (2.138.0). Step 3b recomienda `Hacerlo ahora` por defecto y
        # solo deja guardar con una razon comprobada (un bloqueo valido, la condicion 1 que falla, o
        # que el usuario eligio guardar). Origen: en otra instalacion el agente recomendaba guardar casi
        # siempre y hacer ahora casi nunca (2026-12-13, decision d219). Se mide que la razon este
        # ESCRITA en la linea de un pendiente nacido en esta sesion, no que sea cierta (es texto
        # libre, regla 216): aviso, no bloquea. Desde que `Hacerlo ahora` no se pudo terminar tambien va
        # en `_razon:` (`_razon: no se pudo hacer ahora: <motivo>_`), la misma marca para todo.
        if sec_cand is not None and fecha_ficha and fecha_ficha >= DESDE_GUARDADO_RAZON:
            sin_razon = []
            for l in sec_cand.splitlines():
                s_l = l.strip()
                m_d = DECISION_CANDIDATO.search(s_l)
                if not m_d or m_d.group(1).lower() != "guardado":
                    continue
                if not set(ID_PENDIENTE.findall(s_l)) & set(nacidos):
                    continue
                # Solo cuenta lo que va DESPUES de `decision: guardado`: el texto del candidato es
                # libre y puede citar `_razon:` (adversario externo de 2.138.0).
                cola = s_l[m_d.end():]
                razones = [r.strip() for r in RAZON_GUARDADO.findall(cola)]
                if not [r for r in razones if not RAZON_VACIA.fullmatch(r)]:
                    sin_razon.append(s_l[:90])
            if sin_razon:
                h.append(Hallazgo(DISENO, "pendientes.guardado_sin_razon",
                                  f"{len(sin_razon)} pendiente(s) nuevo(s) guardado(s) sin `_razon:` "
                                  "(aviso, no bloquea)", sin_razon,
                                  corrige="si no tiene un bloqueo valido comprobado (espera a otra "
                                          "persona, espera de tiempo, aprobacion de produccion no "
                                          "dada, permiso ya negado) y cabe en esta sesion, hazlo "
                                          "ahora y cierralo; si lo tiene, anade a su linea `_razon: "
                                          "<el bloqueo y como lo comprobaste>_` (o `el usuario eligio "
                                          "guardar` si recomendaste hacerlo ahora)"))
            else:
                h.append(Hallazgo(HECHO, "pendientes.guardado_sin_razon",
                                  "cada pendiente nuevo guardado trae su razon"))
        # La pregunta de verdad. Solo con el dato del hook de cierre, que cuenta en el transcript
        # los AskUserQuestion de los turnos de /checkpoint-3t de la sesion (desde 2.62.3 tambien los SendMessage
        # al supervisor con su respuesta, p-1d0f012aa9; desde 2.54.1 tambien los de un
        # checkpoint anterior: p-ea8992fa7e) que llegaron al usuario. Una decision `guardado`,
        # `hecho` o `descartado` sin ninguna pregunta la tomo el agente, que es justo lo que 2.53.0 quita.
        # `sin confirmar` (sin pantalla) no necesita pregunta. Desde 2.54.0 compara cuantas: el hook
        # cuenta las preguntas de cada modal y aqui no pueden ser menos que las decisiones. No mide
        # que cada pregunta fuera sobre su candidato: vigila el olvido, no un agente que finge.
        if preguntas_usuario is not None and decididos:
            # Un modal rechazado o cerrado SI es una pregunta hecha: Step 3b manda descartar en ese
            # caso, y el hook ya lo cuenta (adversarios de 2.53.0, ronda 1).
            # 2.54.0: el hook cuenta preguntas, no modales. Step 3b pone un candidato por pregunta,
            # asi que menos preguntas que decisiones = alguna la tomo el agente (0 es el caso extremo).
            # Y cada decision cita el encabezado de SU pregunta: una pregunta ajena a los
            # candidatos ya no cuenta por uno (adversario externo de 2.54.0, ronda 4).
            ligar = []
            if encabezados_usuario is not None:
                # Multiconjunto (p-ea8992fa7e): en un re-checkpoint el hook pasa las preguntas de
                # todos los checkpoints de la sesion y dos pueden compartir encabezado; cada pregunta
                # cubre una decision, no mas.
                llegaron = collections.Counter(norm_encabezado(e) for e in encabezados_usuario
                                               if str(e).strip())
                vistos_c = collections.Counter()
                for enc, ini in citados:
                    if enc is None:
                        ligar.append(f"sin `pregunta: <encabezado>`: {ini}")
                    elif enc not in llegaron:
                        ligar.append(f"cita `pregunta: {enc}`, que no llego al usuario en un checkpoint de la sesion: {ini}")
                    elif vistos_c[enc] >= llegaron[enc]:
                        ligar.append(f"`pregunta: {enc}` ya la cita otra decision: {ini}")
                    vistos_c[enc] += 1
            if preguntas_usuario < decididos or ligar:
                cuantas = "ninguna pregunta" if preguntas_usuario == 0 else \
                    f"{preguntas_usuario} pregunta(s)"
                h.append(Hallazgo(SALTADO, "pendientes.candidatos_pregunta",
                                  f"{decididos} candidato(s) con decision y {cuantas} que hayan "
                                  "llegado al usuario (respondidas o rechazadas por el) en los turnos "
                                  "de checkpoint de la sesion: Step 3b pone un candidato por pregunta", ligar,
                                  corrige="hazle las preguntas de Step 3b con AskUserQuestion, una por "
                                          "candidato, y cita su encabezado en la linea "
                                          "(`pregunta: <encabezado>`); en una sesion supervisada, "
                                          "un SendMessage al supervisor con los candidatos "
                                          "numerados, su respuesta, y `pregunta: <summary>`; si no "
                                          "hay pantalla, la decision es `sin confirmar`"))
            else:
                h.append(Hallazgo(HECHO, "pendientes.candidatos_pregunta",
                                  f"{preguntas_usuario} pregunta(s) al usuario en los turnos de checkpoint de la sesion, "
                                  "respondidas o rechazadas por el"))

    # 8. El snippet de continuidad nombra los pendientes que la sesion deja abiertos
    # Step 8 excluye de `Sigue abierto` todo pendiente con `_revisar` FUTURO respecto a la ficha:
    # ese ya sale con su Titulo/Descripcion completos en `## Recordatorios de calendario` (Step
    # 8c), y repetirlo pone la misma fecha dos veces en el mismo snippet. Exigirlo aqui era un
    # falso positivo — lo reporto otra sesion sobre un caso real y se verifico contra el template
    # (regla de `<pendientes de esta sesion>`, Step 8).
    rev_por_id = {p[0]: p[2] for p in abiertos if p[0]}
    ref = fecha_ficha or hoy
    _bloq_todos = bloqueados_abiertos(memory_dir)

    def espera_viva(i):
        """Bloqueado y su `_revisar` no ha pasado (2.63.32). Con la fecha pasada el paso es mirar si
        ya llego lo que esperaba: accionable, igual que en pendientes_afines.hacible. Lo usan las
        tres guardias de `ninguno` (sigue_abierto, proximo_paso, ninguno_defecto)."""
        return i in _bloq_todos and not (rev_por_id.get(i) and rev_por_id[i] < ref)
    abiertos_ficha = []
    excluidos_por_fecha = []
    for l in sec_pend.splitlines():
        if not l.strip().startswith("- [ ]"):
            continue
        m = ID_PENDIENTE.search(l)
        if not m:
            continue
        rev = rev_por_id.get(m.group(0))
        if rev and rev > ref:
            excluidos_por_fecha.append(m.group(0))
        else:
            abiertos_ficha.append(m.group(0))
    sin_sigue_abierto = bool(fecha_ficha and fecha_ficha >= DESDE_SIN_SIGUE_ABIERTO)
    if sin_sigue_abierto and "<filled in Step 8>" not in sec_retomar:
        # 2.35.0: el snippet ya no lleva `Sigue abierto:` (el usuario, 2026-09-23: el agente solo
        # actua sobre `Proximo paso` y al humano la lista de ids no le da nada que hacer; lo
        # reemplaza el prompt opcional de print-pendiente-opcional.py, Step 8e). Los pendientes
        # propios quedan en `## Pendientes` de la ficha, que el snippet manda leer. Lo que SIGUE
        # valiendo es la guardia del colapso: el caso 5 de una linea no puede tapar un pendiente
        # propio que se puede hacer ya (sin espera viva: `_bloqueado` con `_revisar` sin pasar; sin
        # `_revisar` futuro).
        # Propio = nacido en esta ficha (`_origen`), mismo criterio que snippet.proximo_paso: un
        # vencido de OTRA sesion que Step 3a reconcilio y lista con `- [ ]` (pendientes.vencidos
        # exige mencionarlo) no es trabajo que el colapso tape (p-a9f0514be0).
        _origen = origenes_abiertos(memory_dir)
        accionables_propios = [i for i in abiertos_ficha
                               if not espera_viva(i) and _origen.get(i) == slug]
        if "```" not in sec_retomar and accionables_propios:
            h.append(Hallazgo(SALTADO, "snippet.sigue_abierto",
                              f"bloque `Como retomar` colapsado pero la sesion deja "
                              f"{len(accionables_propios)} pendiente(s) propio(s) que se pueden "
                              "hacer ya",
                              accionables_propios,
                              corrige="escribe el bloque completo con ese pendiente en `Proximo "
                                      "paso:` (caso 2 de Step 8)"))
        else:
            h.append(Hallazgo(HECHO, "snippet.sigue_abierto",
                              f"desde {DESDE_SIN_SIGUE_ABIERTO} el snippet no lleva `Sigue abierto:`; "
                              "los pendientes propios estan en `## Pendientes` de la ficha"))
    elif "<filled in Step 8>" in sec_retomar:
        # Step 7a corre ANTES de Step 8 en el template, asi que aqui la seccion todavia lleva su
        # placeholder. Eso no es una omision — es que el paso no ha llegado. Reportarlo como
        # SALTADO ponia un falso positivo en CADA checkpoint, que es justo el muro de ruido que
        # este auditor existe para no crear. Salio en su primer uso real.
        h.append(Hallazgo(DISENO, "snippet.sigue_abierto",
                          "`## Como retomar` aun trae su placeholder: Step 8 corre despues de "
                          "esta auditoria"))
    elif "```" not in sec_retomar and not abiertos_ficha:
        # Step 8 caso 5: el bloque se colapsa a una linea a proposito cuando no hay continuidad.
        # SOLO vale si la sesion no dejo pendientes PROPIOS abiertos: colapsar el bloque teniendo
        # continuidad propia es precisamente la omision, no el caso permitido. (Lo marco el
        # adversario: la version anterior bendecia como POR-DISENO un hueco real, y el arnes lo
        # afirmaba.)
        h.append(Hallazgo(DISENO, "snippet.sigue_abierto",
                          "bloque `Como retomar` colapsado (Step 8, caso 5) — la sesion no deja "
                          "pendientes propios abiertos"))
    elif "```" not in sec_retomar:
        h.append(Hallazgo(SALTADO, "snippet.sigue_abierto",
                          f"bloque `Como retomar` colapsado pero la sesion deja "
                          f"{len(abiertos_ficha)} pendiente(s) propio(s) abierto(s)",
                          abiertos_ficha,
                          corrige="escribe el bloque completo: el caso 5 de Step 8 solo aplica sin "
                                  "continuidad propia"))
    elif not abiertos_ficha:
        extra = (f" ({len(excluidos_por_fecha)} con `_revisar` futuro van al bloque de calendario)"
                 if excluidos_por_fecha else "")
        h.append(Hallazgo(HECHO, "snippet.sigue_abierto",
                          f"la sesion no deja pendientes que toquen esta linea{extra}"))
    else:
        faltan_snip = [i for i in abiertos_ficha if i not in sec_retomar]
        # El tope se mide sobre la linea `Sigue abierto:`, y solo sobre los pendientes que le
        # TOCAN: Step 8 permite no repetir aqui el que ya va en `Proximo paso`.
        linea_sa = linea_sigue_abierto(sec_retomar)
        nombrados_linea = len([i for i in abiertos_ficha if i in linea_sa])
        cubiertos_fuera = len([i for i in abiertos_ficha
                               if i in sec_retomar and i not in linea_sa])
        responsabilidad = len(abiertos_ficha) - cubiertos_fuera
        if not faltan_snip:
            h.append(Hallazgo(HECHO, "snippet.sigue_abierto",
                              f"el snippet nombra los {len(abiertos_ficha)} pendiente(s) que le tocan"))
        elif _tope_valido(linea_sa, nombrados_linea, responsabilidad):
            # Step 8: maximo 3 nombrados de verdad, y el resto cerrado con `+N mas`, con la N
            # correcta. Se comprueba la ARITMETICA, no la presencia del texto: aceptar el
            # marcador a secas dejaba esconder cualquier numero de pendientes detras de un
            # `+1 mas` inventado, nombrando cero. Lo construyeron los dos adversarios.
            h.append(Hallazgo(DISENO, "snippet.sigue_abierto",
                              f"el snippet nombra los {TOPE_SIGUE_ABIERTO} del tope y cierra con "
                              f"`+{len(faltan_snip)} mas`: el resto queda fuera por la regla de Step 8"))
        else:
            h.append(Hallazgo(SALTADO, "snippet.sigue_abierto",
                              f"{len(faltan_snip)} pendiente(s) abierto(s) que el snippet no nombra "
                              f"ni cubre con el tope de {TOPE_SIGUE_ABIERTO}",
                              faltan_snip,
                              corrige="anade su id a la linea `Sigue abierto:` del bloque Como retomar"))

    # 8-bis. Un id que Step 8c ya reservo para el bloque de calendario (con su Titulo y
    # Descripcion completos, fecha futura) no puede reaparecer en la linea `Sigue abierto:` de
    # `## Como retomar` — esa linea es la lista de lo que "sigue abierto y toca retomar", y listar
    # ahi un id que ya tiene su propio recordatorio con fecha duplica la misma informacion en dos
    # formas. Medido en `proyecto-vps` (2026-09-18/19, dos sesiones reales): el mismo id vencia en
    # el bloque de calendario Y volvia a aparecer en `Sigue abierto` del snippet de hoy. La regla
    # de 2.25.7 ("la escalera de `<next-step>` descarta candidatos con `_revisar` futuro") solo
    # mira que ningun id FALTE de esa linea; el check 8 de arriba hereda esa misma direccion —
    # nunca mira si un id que YA tiene su propio recordatorio se colo de vuelta.
    #
    # Acotado a ESTA linea a proposito, no a todo `## Como retomar`: `Proximo paso` puede citar el
    # mismo id de forma legitima para EXPLICAR por que no hay nada accionable hoy ("Proximo paso:
    # ninguno -- el pendiente de esta sesion queda con fecha futura, ver Recordatorios de
    # calendario", o su variante "nada accionable hoy... ver Recordatorios de calendario") — esa
    # cita es el motivo del caso 5, no una duplicacion. Dos falsos positivos reales de esa forma
    # (`remedicion-goalspec-precondicion-no-cumplida`, `nudge-devs-encendido`) salieron en el
    # barrido de sombra antes de acotar el check a `Sigue abierto:`; distinguir "cita como motivo"
    # de "duplica como accion" en `Proximo paso` pide juicio semantico que Step 8 no debe hacer
    # (regla 216) — sigue sin cubrir mecanicamente ese caso, ver el pendiente que deja esta sesion.
    #
    # Solo cuenta el id de la propia linea `Retomamos:` de cada recordatorio (el que Step 8c-2
    # reservo), no cualquier id que su Descripcion/Comprueba mencionen de paso para dar contexto.
    ids_calendario = set(RETOMAMOS_ID_CALENDARIO.findall(_sec_cal)) if BLOQUE_CALENDARIO.search(_sec_cal) else set()
    ids_calendario |= {pid for pid, _f in YA_AGENDADO.findall(_sec_cal)}
    ids_retomar = set(ID_PENDIENTE.findall(linea_sigue_abierto(sec_retomar)))
    colados = sorted(ids_calendario & ids_retomar)
    if not ids_calendario:
        h.append(Hallazgo(HECHO, "snippet.futuro_duplicado",
                          "sin recordatorios de calendario en esta ficha: no aplica"))
    elif colados:
        h.append(Hallazgo(SALTADO, "snippet.futuro_duplicado",
                          f"{len(colados)} id(s) del bloque de calendario reaparecen en la linea "
                          "`Sigue abierto:`",
                          colados,
                          corrige="quita el id de la linea `Sigue abierto:`: ya tiene su propio "
                                  "recordatorio con fecha en `## Recordatorios de calendario`, no "
                                  "repitas la misma fecha en el bloque de hoy"))
    else:
        h.append(Hallazgo(HECHO, "snippet.futuro_duplicado",
                          "ningun id del bloque de calendario se repite en `Sigue abierto:`"))

    # 8-ter. `Proximo paso:` (2.33.0, p-daf3051915). Los tres defectos de `<next-step>` que la
    # sesion 5790b9f2 cometio en su propio cierre, medidos sobre la LINEA, no sobre el bloque:
    #   (a) caso 4 generico: "revisar _pendientes.md y proponer siguiente prioridad". El caso se
    #       quito del template; su texto literal en esta linea es SALTADO siempre.
    #   (b) sin `_id`: fuera del caso 1 (cita un `plan-<slug>` enlazado en `## Plans`; antes de
    #       DESDE_PASO_ACCION, `Fase actual:` con un plan enlazado) y del
    #       caso 5 (`ninguno — …`), el paso es un pendiente de los casos 2-3, y un pendiente tiene
    #       id. Un paso sin id es trabajo que NUNCA se registro — el mismo hueco que dejo el
    #       defecto hallado en vivo fuera de la escalera. Exigir el id obliga a registrarlo.
    #   (c) no inmediato: un id citado que en `_pendientes.md` trae `_bloqueado:` con su `_revisar`
    #       sin pasar (espera_viva: espera a algo fuera de la sesion) o `_revisar` futuro (ya tiene
    #       su recordatorio de calendario). Un bloqueado con `_revisar` pasado SI es inmediato
    #       (2.63.32): el paso es mirar si ya llego lo que esperaba. La deteccion es SOLO por esos
    #       campos estructurados (regla 216); las redes de formato del texto son (e) y (f).
    #   (d) `ninguno` teniendo trabajo propio: un pendiente de esta ficha abierto, sin espera viva
    #       y sin `_revisar` futuro, es un candidato real de los casos 2-3.
    #   (e) 2.56.0: una fecha `AAAA-MM-DD` posterior a la ficha en la linea (casos 1-3): ese trabajo
    #       es del recordatorio de calendario. Chequeo de FORMATO, compartido con la linea de
    #       afines (pendientes_afines.fecha_futura); y el caso 1 ya no empieza por `Fase actual:`.
    #   (f) 2.71.0 (DESDE_ESPERA_USO): espera uso real o tiempo sin fecha ISO ("los proximos dias",
    #       medir la version que la ficha publico; pendientes_afines.espera_uso). Tambien FORMATO.
    # Una linea que empieza por `ninguno` puede citar ids como MOTIVO ("lo unico propio espera a
    # otra instalacion, p-…") — por eso (b) y (c) no miran esa forma; la mira (d).
    bloqueados = _bloq_todos
    origen_por_id = origenes_abiertos(memory_dir)
    pp = linea_proximo_paso(sec_retomar)
    if seccion_por_prefijo(secs, "Como retomar") is None:
        # Sin la seccion no hay paso que medir; la ausencia ya la marca `ficha.secciones`.
        # Contarla aqui tambien la duplicaba (8 fichas de proyecto-vps, todas sin seccion).
        h.append(Hallazgo(HECHO, "snippet.proximo_paso",
                          "la ficha no tiene `## Como retomar` (lo marca ficha.secciones)"))
    elif "<filled in Step 8>" in sec_retomar:
        h.append(Hallazgo(DISENO, "snippet.proximo_paso",
                          "`## Como retomar` aun trae su placeholder: Step 8 corre despues de "
                          "esta auditoria (el hook de cierre la vuelve a correr)"))
    elif "```" not in sec_retomar and not _afines_mod().forma_una_linea(sec_retomar):
        # Sin fence, la unica forma valida es la linea del caso 5 (Step 8a). Tratar cualquier
        # seccion sin fence como caso 5 dejaba pasar el caso 4 con solo quitarle las comillas
        # triples (adversario externo, ronda 1, sobre una ficha real de proyecto-vps). Desde F5 del
        # plan de hilos la linea empieza por el estado del hilo: `Ninguno`, `Aparcado hasta`,
        # `Esperando a` o `Lo lleva otra sesion` (pendientes_afines.forma_una_linea).
        h.append(Hallazgo(SALTADO, "snippet.proximo_paso",
                          "`## Como retomar` no tiene bloque de codigo y no es la linea del caso 5 "
                          "(`Ninguno — …`, `Aparcado hasta …`, `Esperando a …` o `Lo lleva otra "
                          "sesión — …`)",
                          corrige="escribe el snippet dentro de ``` (Step 8a) o, si hoy no hay nada "
                                  "que hacer, la linea de una sola forma que empieza por el estado "
                                  "del hilo (`Aparcado hasta AAAA-MM-DD — …`, `Esperando a <quien> "
                                  "(revisar AAAA-MM-DD) — …`, `Lo lleva otra sesión — …`, o "
                                  "`Ninguno — <hilo> cerrado: …` si no queda nada del hilo)"))
    elif "```" not in sec_retomar:
        h.append(Hallazgo(HECHO, "snippet.proximo_paso",
                          "bloque colapsado (caso 5): sin `Proximo paso:` que medir"))
    elif pp is None:
        h.append(Hallazgo(SALTADO, "snippet.proximo_paso",
                          "el bloque `Como retomar` no tiene linea `Proximo paso:`",
                          corrige="escribe la linea con el candidato de la escalera de Step 8"))
    else:
        problemas = []
        # "nada accionable hoy — …" es la misma forma del caso 5 con otras palabras (medido en
        # proyecto-vps, `verificar-reaper-y-limpiar-default-herdr`): tratarla como paso sin id era
        # un falso positivo sobre un cierre correcto.
        es_ninguno = pp.lower().startswith(("ninguno", "nada accionable"))
        ids_pp = sorted(set(ID_PENDIENTE.findall(pp)))
        if CASO4_GENERICO.search(pp):
            problemas.append("es el caso 4 generico (\"revisar _pendientes.md y proponer "
                             "siguiente prioridad\"), quitado en 2.33.0: o hay un candidato real "
                             "de los casos 1-3, o es el caso 5 (la linea de estado: `Aparcado hasta …`, "
                             "`Esperando a …`, `Lo lleva otra sesión — …` o `Ninguno — …`)")
        elif not es_ninguno:
            af = _afines_mod()
            # Caso 1: cita un plan enlazado en `## Plans` (2.56.0), o la forma vieja `Fase actual:`
            # en una ficha anterior a DESDE_PASO_ACCION.
            fase_prefijo = pp.lower().startswith("fase actual")
            legado = bool(fecha_ficha) and fecha_ficha < DESDE_PASO_ACCION
            # Desde 2.56.0 el plan citado tiene que estar `active` (su fila de _plans-index.md, o
            # `status:` en su frontmatter): un plan cerrado no tiene `Proxima accion` que seguir.
            activos = {s for s in af.anclas(pp)[1] & planes_laxo
                       if plan_activo(memory_dir, s)}
            es_caso1 = bool(planes_laxo) and (bool(activos) or (fase_prefijo and legado))
            if fase_prefijo and not legado:
                problemas.append("empieza por `Fase actual:`: el estado de la fase ya va en "
                                 "`Retomamos:`; el paso empieza por la accion y cita el "
                                 "`plan-<slug>` (Step 8, caso 1)")
            futura = af.fecha_futura(pp, ref)
            if futura:
                problemas.append(f"nombra una fecha futura ({futura}): eso no se puede hacer en la "
                                 "sesion siguiente. Va en su recordatorio de calendario (pendiente "
                                 "con `--revisar`), y el paso es otro accionable hoy o, si no "
                                 f"queda ninguno, la linea `Aparcado hasta {futura} — <hilo>: …` "
                                 "sin bloque (Step 8, caso 5)")
            if fecha_ficha and fecha_ficha >= DESDE_ESPERA_USO:
                entero_pp = (af.campo(sec_retomar, "proximo paso:")
                             or af.campo(sec_retomar, "próximo paso:") or pp)
                espera = af.espera_uso(entero_pp, texto)
                if espera:
                    problemas.append(f"{espera}: no se puede hacer en la sesion siguiente. Ponle "
                                     "`_revisar` al pendiente (`pendiente.window --revisar "
                                     "<fecha>`, o `--revisar` al crearlo) y el paso es otro "
                                     "accionable hoy o la linea `Aparcado hasta <fecha> — <hilo>: <p-…> se mide desde "
                                     "esa fecha`. "
                                     "Si es un falso positivo (lo hace la sesion siguiente sin "
                                     "esperar a nadie: un banco o repo desechable, \"tras "
                                     "/reload-plugins\", \"en una sesion nueva\"), escribelo asi "
                                     "en el paso")
            if not ids_pp and not es_caso1:
                problemas.append("no cita el `_id` de ningun pendiente: si es trabajo real, "
                                 "proponlo al usuario en Step 3b y, si lo guarda, cita su id; si "
                                 "nada es accionable hoy (o lo descarto), es el caso 5")
            for i in ids_pp:
                if i not in ids_abiertos:
                    # Un id que no esta abierto en `_pendientes.md` no es trabajo registrado: o se
                    # invento, o ya se cerro. Sin esto, citar cualquier `p-…` bastaba para pasar.
                    problemas.append(f"{i} no esta abierto en _pendientes.md: cita el id de un "
                                     "pendiente vivo")
                elif espera_viva(i):
                    problemas.append(f"{i} esta bloqueado (`_bloqueado: {bloqueados[i]}`): "
                                     "espera a algo fuera de la sesion: no va en `Proximo paso` "
                                     "hasta que pase su `_revisar`")
                elif rev_por_id.get(i) and rev_por_id[i] > ref:
                    problemas.append(f"{i} tiene `_revisar: {rev_por_id[i]}` futuro: ya sale en "
                                     "`## Recordatorios de calendario`")
        if es_ninguno:
            # 2.56.0: "nada accionable hasta <fecha>" promete un recordatorio para esa fecha, y
            # ese recordatorio es de un pendiente concreto. Vale si un pendiente ABIERTO con
            # `_revisar: <fecha>` es (a) uno que la linea cita, (b) el `_id` de la linea
            # `Retomamos:` de un bloque `### <fecha>` de esta ficha, o (c) el de una linea
            # `- p-… ya agendado para <fecha>`. Un `_revisar` o un encabezado de la misma fecha
            # sin relacion con el paso no cuenta (adversario externo, ronda 2).
            futura_n = _afines_mod().fecha_futura(pp, ref)
            if futura_n:
                respaldo = set(ids_pp)
                for b in re.split(r"(?m)^(?=###\s)", _sec_cal):
                    if re.match(r"###\s+" + futura_n + r"\b", b):
                        respaldo |= set(RETOMAMOS_ID_CALENDARIO.findall(b))
                respaldo |= {i for i, f in YA_AGENDADO.findall(_sec_cal) if f == futura_n}
                if not any(rev_por_id.get(i) == futura_n for i in respaldo):
                    problemas.append(f"dice que nada se puede hacer hasta {futura_n}, pero no cita "
                                     f"ningun pendiente abierto con `_revisar: {futura_n}` ni hay "
                                     "en la ficha un recordatorio con su `_id` para esa fecha: "
                                     f"registra el trabajo con `--revisar {futura_n}` (Step 3b), "
                                     "citalo en la linea, y deja que Step 8c lo agende")
            # Solo los que SIGUEN abiertos en `_pendientes.md`: uno ya cerrado no es trabajo. En
            # el cierre real son todos; importa al re-auditar una ficha vieja (falso positivo
            # medido en `remedicion-goalspec-precondicion-no-cumplida`).
            # Y solo los que NACIERON en esta sesion (`_origen: [[sessions/<esta ficha>]]`): la
            # seccion `## Pendientes` tambien lista los de otras sesiones que Step 3a reconcilio
            # como still-open, y esos no son "trabajo propio" que el caso 5 tape (medido en
            # proyecto-vps: `verificar-reaper-…` listaba 4 ajenos y salia SALTADO en falso).
            accionables = [i for i in abiertos_ficha
                           if i in ids_abiertos and not espera_viva(i)
                           and origen_por_id.get(i) == slug]
            if accionables:
                problemas.append("dice `ninguno` pero la sesion deja pendiente(s) propio(s) "
                                 "accionables hoy (sin espera viva ni `_revisar` futuro): "
                                 + ", ".join(accionables))
        if problemas:
            h.append(Hallazgo(SALTADO, "snippet.proximo_paso",
                              "`Proximo paso:` no es un paso inmediato y registrado",
                              problemas,
                              corrige="rehaz `Proximo paso:` con la escalera de Step 8 (casos 1-3 "
                                      "o 5); si falta el pendiente, proponlo antes al usuario "
                                      "(Step 3b) y emitelo solo si lo guarda"))
        else:
            h.append(Hallazgo(HECHO, "snippet.proximo_paso",
                              "`Proximo paso:` es caso 1, 5, o un pendiente registrado e inmediato"))

    # 8-ter-bis. El paso es el primero del hilo (2.57.0, p-b282a8cfc4, regla 3 del usuario): el de
    # mayor prioridad; en empate el nuevo antes que el resto (desde 2.70.0 sin la prioridad del
    # heredado "saltado 2+ sesiones", y el hilo es solo el propio). Solo cuenta (prioridad, grupo): entre dos del mismo
    # rango el agente elige. El caso 1 (plan activo citado) va antes que el hilo. Todo sale de
    # campos (el sello, `_origen`, `_relacionado`, `_bloqueado`, `_revisar`), no del texto.
    # El caso 5 colapsado (`Ninguno — …` sin bloque) es el mismo `ninguno` que dentro del bloque y
    # tambien se mide: sin esto, quitar el bloque tapaba un heredado hacible, que la guardia del
    # colapso (snippet.sigue_abierto) no ve porque solo cuenta los propios (p-3f22a1cba1).
    # F5: las cuatro formas de una linea (`Aparcado hasta`, `Esperando a`, `Lo lleva otra sesion`)
    # tambien: un `Aparcado` con un hacible del hilo deja sin paso el trabajo de hoy igual.
    colapsado = ("<filled in Step 8>" not in sec_retomar
                 and bool(_afines_mod().forma_una_linea(sec_retomar)))
    if ((pp is not None and "```" in sec_retomar or colapsado)
            and fecha_ficha and fecha_ficha >= DESDE_HILO):
        af = _afines_mod()
        orden = af.hilo(texto, os.path.join(memory_dir, "_pendientes.md"), slug, ref)
        # 2.70.0: lo que otra ventana viva lleva (paso_ajeno.otras_ventanas) no se exige de paso.
        # Sin esto, `snippet.paso_otra_ventana` (SALTADO desde 2.70.0) pedia `ninguno — lo lleva otra
        # sesion` y este chequeo rechazaba ese `ninguno` porque el pendiente seguia primero en el
        # hilo: el cierre no tenia salida (adversario de 2.70.0, ronda 1).
        if transcript and orden and fecha_ficha >= DESDE_PASO_PROPIO:
            ocupados = {i for i, v in _paso_ajeno_mod().otras_ventanas(
                transcript, [p["id"] for p in orden]).items() if v}
            # Lo que el Step 8a2 avisa como tomado tampoco: 8a2 mira `.tomados.json` (tambien marca
            # un prompt, y no caduca a las 2 h) y `otras_ventanas` no. Medido el 2026-12-27 (F4 de
            # plan-tomado-por): en los 12 cierres con aviso de 8a2 salio este SALTADO, y 4 volvieron
            # a poner de paso lo que ya llevaba otra ventana.
            ocupados |= _tomados_por_otra([p["id"] for p in orden], texto, memory_dir)
            orden = [p for p in orden if p["id"] not in ocupados]
        rango = {p["id"]: (af.PRIORIDAD_HILO[p["prio"]], p["grupo"]) for p in orden}
        # El id del paso es el PRIMERO que cita la linea: un paso es una accion (marco del usuario,
        # 2026-10-13), y nombrar al de mayor rango de pasada ("hacer p-baja, no p-alta") no lo
        # convierte en el paso (adversario externo, ronda 1 de 2.57.0).
        paso = "" if colapsado else pp
        citados = ID_PENDIENTE.findall(paso)[:1]
        caso1 = {s for s in af.anclas(paso)[1] & planes_laxo if plan_activo(memory_dir, s)}
        if caso1:
            h.append(Hallazgo(HECHO, "snippet.hilo", "caso 1 (plan activo): va antes que el hilo"))
        elif not orden:
            h.append(Hallazgo(HECHO, "snippet.hilo", "el hilo no tiene nada que se pueda hacer hoy"))
        else:
            primero = orden[0]
            mejor = min((rango[i] for i in citados if i in rango), default=None)
            if mejor is not None and mejor <= rango[primero["id"]]:
                h.append(Hallazgo(HECHO, "snippet.hilo",
                                  f"`Proximo paso:` es el primero del hilo ({len(orden)} hacibles)"))
            else:
                motivo = {1: "nacido en esta sesion", 2: "del hilo propio"}[primero["grupo"]]
                h.append(Hallazgo(SALTADO, "snippet.hilo",
                                  "el bloque colapsado (`Ninguno`, `Aparcado`, `Esperando` o `Lo "
                                  "lleva otra sesión`) deja sin paso un pendiente hacible del hilo"
                                  if colapsado else
                                  "`Proximo paso:` no es el primero del hilo",
                                  [f"el primero es {primero['id']} ({primero['prio']}, {motivo})"
                                   + ("" if colapsado else
                                      f"; el paso cita primero {citados[0]}" if citados
                                      else "; el paso no cita ningun pendiente del hilo")],
                                  corrige=f"cita {primero['id']} en `Proximo paso:` (Step 8, caso 2: "
                                          "el primero que imprime pendientes_afines.py --hilo)"))

    # 8-ter-ter. El marco del `Proximo paso` (2.60.0, p-88a7cc28c2 + p-3d1c7ab131): una espera de
    # fuera de la sesion escrita solo en el texto, varios pendientes, una lista "(1)… (2)…" o mas
    # de 600 caracteres. Redes de formato (pendientes_afines.senales_marco), asi que el estado es
    # POR-DISENO y nunca SALTADO (decision del usuario, 2026-10-14): checkpoint-close-guard.sh lo
    # pone en la revision del cierre para que el agente rehaga el paso o diga por que se queda.
    # Se lee el campo entero, no solo su primera linea. El caso 5 (`ninguno — …`) no es un paso.
    if pp is not None and "```" in sec_retomar and fecha_ficha and fecha_ficha >= DESDE_MARCO \
            and not pp.lower().startswith(("ninguno", "nada accionable")):
        af = _afines_mod()
        entero = af.campo(sec_retomar, "proximo paso:") or af.campo(sec_retomar, "próximo paso:") or pp
        entero = re.sub(r"^\W*pr[oó]ximo paso:\**\s*", "", entero, flags=re.I)
        senales = af.senales_marco(entero)
        if senales:
            h.append(Hallazgo(DISENO, "snippet.marco",
                              f"`Proximo paso:` trae {len(senales)} senal(es) fuera del marco de "
                              "Step 8 (aviso, no bloquea)",
                              senales,
                              corrige="rehaz el paso como una accion de hoy con su id, o di en la "
                                      "revision del cierre por que se queda asi"))
        else:
            h.append(Hallazgo(HECHO, "snippet.marco", "`Proximo paso:` sin senales fuera del marco"))

    # 8-quinquies. Cada defecto de `## Bugs fixed` declara su cierre (2.34.0, p-272254efc5). La
    # salida que 2.33.0 dejo abierta: un defecto hallado en vivo y "arreglado" solo con prosa
    # tenia la misma forma que uno verificado, no se registraba, y `Proximo paso: ninguno`
    # pasaba todo. Ahora cada linea lleva `_verificado: <evidencia>_` o `_pendiente: p-…_`. Solo
    # se mide el CAMPO (regla 216): un `_verificado:` falso lo pasa — el mismo limite que
    # `_bloqueado:`, documentado en el test. Un defecto que nunca se escribe en la ficha tampoco
    # lo ve: no existe senal estructurada para eso (medido: tools/medir-senal-defecto.py).
    sec_bugs = seccion_por_prefijo(secs, "Bugs fixed") or ""
    bugs = bullets_bugs(sec_bugs)
    # Los `_pendiente:` cuentan para 8-sexies aunque la ficha sea anterior al corte: el corte
    # exime de ESCRIBIR el campo, no ignora el que si se escribio.
    ids_bugs = [i for _, b in bugs for i in PENDIENTE_BUG.findall(b)]
    if fecha_ficha and fecha_ficha < DESDE_BUGS_CIERRE:
        h.append(Hallazgo(DISENO, "bugs.cierre",
                          f"ficha del {fecha_ficha}, anterior a {DESDE_BUGS_CIERRE}: `## Bugs fixed` "
                          "no llevaba `_verificado:`/`_pendiente:`"))
    elif not bugs:
        h.append(Hallazgo(HECHO, "bugs.cierre", "`## Bugs fixed` sin defectos que medir"))
    else:
        historicos = ids_historicos(memory_dir)
        malos = []
        for propio, b in bugs:
            primera = propio.splitlines()[0][:70]
            ids_b = PENDIENTE_BUG.findall(propio)
            evid = [e.strip() for e in VERIFICADO.findall(propio)]
            evid = [e for e in evid if e and not re.fullmatch(r"<[^>]*>", e)]
            desc = [e.strip() for e in DESCARTADO_BUG.findall(propio)]
            desc = [e for e in desc if e and not re.fullmatch(r"<[^>]*>", e)]
            if not ids_b and not evid and not desc:
                malos.append(f"sin `_verificado: <evidencia>_`, `_pendiente: p-…_` ni "
                             f"`_descartado: <decision del usuario>_`: {primera}")
            for i in PENDIENTE_BUG.findall(b):
                if i not in historicos:
                    malos.append(f"{i} no existe en la memoria (ni abierto ni en pendientes/): {primera}")
        if malos:
            h.append(Hallazgo(SALTADO, "bugs.cierre",
                              f"{len(malos)} defecto(s) de `## Bugs fixed` sin cierre declarado",
                              malos,
                              corrige="al final de cada linea: `_verificado: <test o corrida que lo "
                                      "comprobo>_`, o proponlo como candidato en Step 3b punto 9: "
                                      "si el usuario lo guarda, `_pendiente: p-…_`; si lo descarta, "
                                      "`_descartado: <su decision>_`"))
        else:
            h.append(Hallazgo(HECHO, "bugs.cierre",
                              f"los {len(bugs)} defecto(s) de `## Bugs fixed` declaran su cierre"))

    # 8-quinquies-bis. Un `break` del adversario aparece en `## Bugs fixed` (2.42.0). Medido el
    # 2026-09-30: el adversario dio `break autonomy-violations=1`, el agente arreglo el defecto y la
    # ficha no lo nombraba en ninguna parte; 8-sexies no lo vio porque solo mira un snippet
    # `ninguno`, y el snippet tenia un `Proximo paso` real. El veredicto lo pasa el hook de cierre
    # (lo lee del transcript, texto propio y tool_result); Step 7a no lo pasa, y entonces este check
    # no se emite: no puede medir lo que no ve. Mide MENCION, no correccion — el mismo limite que
    # `bugs.cierre` con `_verificado:`: vigila que el defecto no se omita, no que este bien descrito.
    if veredicto_adv == "break" and not (fecha_ficha and fecha_ficha < DESDE_BUGS_BREAK):
        if any(MENCION_ADVERSARIO.search(b) for _, b in bugs):
            h.append(Hallazgo(HECHO, "bugs.veredicto_break",
                              "el ultimo veredicto del adversario es `break` y `## Bugs fixed` lo nombra"))
        else:
            h.append(Hallazgo(SALTADO, "bugs.veredicto_break",
                              "el ultimo veredicto del adversario en la sesion es `break` y "
                              "`## Bugs fixed` no nombra ningun hallazgo del adversario",
                              ["nombralo aunque ya este arreglado: un defecto arreglado sin nombrar "
                               "es un defecto que la siguiente sesion no sabe que existio"],
                              corrige="anade a `## Bugs fixed` cada defecto que marco el adversario, "
                                      "diciendo que lo marco el, con `_verificado: <como se "
                                      "comprobo el arreglo>_`; si sigue abierto, `_pendiente: p-…_` o "
                                      "`_descartado: <decision del usuario>_`"))

    # 8-sexies. `ninguno` no puede tapar un defecto abierto (2.34.0, p-272254efc5). Dos senales,
    # las dos estructuradas: (1) un `_pendiente:` de `## Bugs fixed` que sigue abierto e inmediato
    # (sin espera viva, sin `_revisar` futuro) — cualquier origen: la linea dice que es un defecto
    # de ESTA sesion; (2) el hook de cierre pasa `--veredicto-adversario break` cuando el ultimo
    # veredicto del adversario en el transcript es `break` sin `[GOAL-CLOSE-WAIVED` detras; se
    # levanta citando en `## Bugs fixed` un `_pendiente:` todavia abierto (el defecto quedo
    # registrado). Aplica al caso 5 colapsado y al `Proximo paso: ninguno`/`nada accionable`.
    # F5: las cuatro formas de una linea (pendientes_afines.forma_una_linea). Lo mismo leen
    # `snippet.ninguno_bloqueo` y `snippet.ninguno_plan_activo` (es_ninguno_snip): un `Aparcado
    # hasta …` tampoco puede tapar un defecto abierto, un bloqueo que es una decision o un plan.
    colapsado = bool(_afines_mod().forma_una_linea(sec_retomar))
    es_ninguno_snip = colapsado or bool(pp and pp.lower().startswith(("ninguno", "nada accionable")))
    if "<filled in Step 8>" in sec_retomar or not es_ninguno_snip:
        h.append(Hallazgo(HECHO, "snippet.ninguno_defecto", "el snippet no es `ninguno`: no aplica"))
    else:
        prob = []
        vivos = [i for i in dict.fromkeys(ids_bugs) if i in ids_abiertos]
        inmediatos = [i for i in vivos if not espera_viva(i)
                      and not (rev_por_id.get(i) and rev_por_id[i] > ref)]
        if inmediatos:
            prob.append("`## Bugs fixed` registra defecto(s) abierto(s) e inmediato(s): "
                        + ", ".join(inmediatos))
        descartados_bugs = [b for _, b in bugs if DESCARTADO_BUG.search(b)]
        if veredicto_adv == "break" and not vivos and not descartados_bugs:
            prob.append("el ultimo veredicto del adversario es `break` y ningun `_pendiente:` "
                        "abierto de `## Bugs fixed` lo registra")
        if prob:
            h.append(Hallazgo(SALTADO, "snippet.ninguno_defecto",
                              "el snippet dice `ninguno` con un defecto de la sesion abierto", prob,
                              corrige="si el defecto cabe en esta sesion y no tiene un bloqueo "
                                      "valido, arreglalo ahora (Step 3b, `Hacerlo ahora`); si no, "
                                      "propon el defecto como candidato (Step 3b punto 9); si el "
                                      "usuario lo guarda, citalo con `_pendiente: p-…_` en `## Bugs "
                                      "fixed` y ponlo como `Proximo paso:` si es inmediato; si lo "
                                      "descarta, `_descartado: <su decision>_`"))
        else:
            h.append(Hallazgo(HECHO, "snippet.ninguno_defecto",
                              "`ninguno` sin defecto abierto registrado ni `break` sin cerrar"))

    # 8-sexies-bis. `ninguno` con un pendiente de la ficha `_bloqueado` (2.62.11). Una decision del
    # usuario no es un bloqueo: la toma el en la sesion siguiente, con el agente. Caso real
    # (proyecto-vps, 2026-10-16): `p-9a2f3e5c68` nacio con `--bloqueado-por "decisiones del usuario"`,
    # el bloqueo lo saco de `Proximo paso` y el snippet salio `Ninguno`, con las decisiones
    # escondidas. Quien espera el bloqueo es texto libre y no se clasifica (regla 216), asi que el
    # estado es POR-DISENO: checkpoint-close-guard.sh lo pone en la revision del cierre, que bloquea
    # una vez, y el agente contesta si el bloqueo espera a alguien que no es el usuario. Cuenta todo
    # pendiente listado `- [ ]` en `## Pendientes` de la ficha, no solo los de `_origen` en esta
    # sesion: el del caso real tenia `_origen` en un research.
    if fecha_ficha and fecha_ficha >= DESDE_NINGUNO_BLOQUEO and "<filled in Step 8>" not in sec_retomar:
        bloq_ficha = [i for i in dict.fromkeys(abiertos_ficha) if i in bloqueados]
        if es_ninguno_snip and bloq_ficha:
            h.append(Hallazgo(DISENO, "snippet.ninguno_bloqueo",
                              f"el snippet dice `ninguno` y la ficha deja {len(bloq_ficha)} "
                              "pendiente(s) `_bloqueado` (aviso, no bloquea)",
                              [f"{i} `_bloqueado: {bloqueados[i]}`" for i in bloq_ficha],
                              corrige="si lo que espera es una decision del usuario, no es bloqueo: "
                                      "`journal-emit.py --type pendiente.block --id p-… "
                                      "--desbloquear` y `Proximo paso: decidir con el usuario <que> "
                                      "(p-…)`; si hace falta que el usuario le pida algo a alguien, "
                                      "preguntale si lo pedira el (si: desbloquear y `Proximo paso: "
                                      "pedirle a <quien> <que> (p-…)`; no: queda bloqueado con su "
                                      "`_revisar`); si espera a alguien que no es el usuario, dilo "
                                      "en la revision del cierre"))
        else:
            h.append(Hallazgo(HECHO, "snippet.ninguno_bloqueo",
                              "sin `ninguno` sobre un pendiente `_bloqueado` de la ficha"))

    # 8-sexies-ter. Hilos externos (2.67.0). Un hilo de conversacion que vive fuera de memory/ (una
    # bandeja entre agentes, un PR, un issue, un correo) puede tener mensajes que la sesion no vio:
    # la vista que uso estaba filtrada (por destinatario, por estado) y el cierre dijo `ninguno` o
    # armo un recordatorio sobre una premisa ya desmentida en el mismo hilo. Caso real (2026-10-26):
    # la ficha citaba cuatro mensajes de un hilo de 14; uno nuevo sin atender pedia una decision
    # antes del corte y otro, aceptado por otra cuenta, condicionaba la fecha, y el snippet salio
    # `Ninguno`. Ninguna otra comprobacion mira fuera de memory/. Inerte sin config: solo mide si
    # existe `<memory>/.hilos-externos.json` (patrones que reconocen un hilo citado en la ficha) o
    # si la ficha ya trae `## Hilos externos`. Modelo de amenaza: atrapa la omision (no leer el hilo
    # completo, no listar lo abierto, dejar lo abierto sin dueno); no atrapa una seccion falsa.
    # Todas las secciones `## Hilos externos…`, no la ultima: `secciones()` es un dict por encabezado
    # y una segunda seccion tapaba a la primera (adversario externo, ronda 2).
    cuerpos_h, dentro = [], None
    for linea in texto.splitlines():
        if linea.startswith("## "):
            dentro = norm_encabezado(linea[3:]).startswith("hilos externos")
            if dentro:
                cuerpos_h.append([])
        elif dentro:
            cuerpos_h[-1].append(linea)
    sec_hilos = "\n".join("\n".join(c) for c in cuerpos_h) if cuerpos_h else None
    fuentes = fuentes_hilos(memory_dir)
    config_rota = fuentes is None
    if config_rota:
        fuentes = []
    con_contenido = sec_hilos is not None and any(
        l.strip() and not l.strip().startswith("<") for l in sec_hilos.splitlines())
    mide_hilos = bool(fecha_ficha and fecha_ficha >= DESDE_HILOS
                      and "<filled in Step 8>" not in sec_retomar and (fuentes or con_contenido))
    if config_rota and not mide_hilos:
        # SALTADO, no PARCIAL: el hook de cierre solo bloquea SALTADO, y una config rota apaga el
        # chequeo en silencio (adversario externo, ronda 1). Si la ficha trae la seccion, el error va
        # dentro del hallazgo de abajo: una sola clave, no dos (ronda 3).
        h.append(Hallazgo(SALTADO, "snippet.hilo_externo", CONFIG_HILOS_ROTA,
                          corrige=CONFIG_HILOS_FORMA))
    if mide_hilos:
        sin_hilos = "\n".join(t for n, t in secs.items()
                              if not norm_encabezado(n).startswith("hilos externos"))
        citados = []
        for f in fuentes:
            for m in f["re"].finditer(sin_hilos):
                g = m.group(1) if m.groups() else m.group(0)
                if g and g.strip():
                    citados.append((f["nombre"], g.strip()))
        citados = list(dict.fromkeys(citados))
        prob = [CONFIG_HILOS_ROTA + "; " + CONFIG_HILOS_FORMA] if config_rota else []
        sec_h = sec_hilos or ""
        # Cada bullet de la seccion es un hilo (sin sangria) o un item del hilo (con sangria). La
        # grafia del item no se exige exacta: se quitan vinetas y enfasis y se compara en minusculas.
        # Un item que no es `abierto…` ni `abiertos: ninguno` sale como no reconocido, para que
        # una vineta con otra grafia no deje pasar un abierto sin dueno (adversario, ronda 1:
        # `Abierto:`, `* abierto:`, `**abierto**:` y `abierto` sin dos puntos pasaban como HECHO). Y
        # la palabra `abierto` fuera de un item (una linea sin vineta, una cita, una fila de tabla,
        # pegada a la linea del hilo) sale como no reconocida (ronda 2). Dentro de un nombre con
        # guiones (`pedido-abierto-x`, `pr-abierto`) no es la palabra: bloqueaba sin motivo (2.67.1).
        abierto_suelto = re.compile(r"(?<![\w-])abierto(?![\w-])", re.I)
        hilos, items, n_items = [], [], []
        for l in sec_h.splitlines():
            mb = re.match(r"^(\s*)(?:[-*+•–]|\d+[.)])\s+(.*)", l)
            if not mb:
                if abierto_suelto.search(l):
                    prob.append("`abierto` fuera de un item de `## Hilos externos` (va en su propia "
                                f"vineta con sangria, bajo su hilo): {l.strip()[:120]}")
                continue
            cuerpo = mb.group(2).strip()
            plano = re.sub(r"[*_`]", "", cuerpo).strip().lower()
            if mb.group(1) or plano.startswith("abierto"):
                items.append((plano, cuerpo))
                if n_items:
                    n_items[-1] += 1
            elif plano.rstrip(".") != "ninguno":
                hilos.append(cuerpo)
                n_items.append(0)
                if abierto_suelto.search(plano):
                    prob.append("`abierto` en la linea del hilo (va en su propia vineta con "
                                f"sangria, debajo): {cuerpo[:120]}")
        # Lo citado cuenta como leido solo si sale en la LINEA DE UN HILO (`mensajes: …`), no en un
        # `abierto:` ni en una linea suelta (adversario externo, ronda 1). El id cuenta solo entero:
        # `5` no esta en `PR 15` ni en una fecha `2026-10-05`.
        cabeceras = "\n".join(hilos)
        faltan = [f"{n} `{i}`" for n, i in citados
                  if not re.search(r"(?<![\w-])" + re.escape(i) + r"(?![\w-])", cabeceras)]
        if faltan and sec_hilos is None:
            prob.append("la ficha cita hilo(s) externo(s) y no tiene `## Hilos externos`: "
                        + ", ".join(faltan))
        elif faltan:
            prob.append("ninguna linea de hilo de `## Hilos externos` (`- <fuente> `<hilo>` — leido "
                        "completo …; mensajes: …`) lista lo que la ficha cita: " + ", ".join(faltan))
        if items and not hilos:
            prob.append("`## Hilos externos` tiene items y ninguna linea de hilo con `leido completo`")
        # `leido completo` cuenta seguido de su fecha y sin un `no` delante: `no leido completo` y
        # `"leido completo" es falso` no son la afirmacion (adversario externo, ronda 2). La negacion
        # cuenta en toda la clausula de delante, no solo pegada: `no he leido completo`, `nunca`,
        # `sin`, `no fue` y `no  leido` (dos espacios) daban HECHO (2.67.1). La clausula empieza tras
        # el ultimo `—`, `;`, `,`, `:` o `|`, y la etiqueta entre comillas invertidas no cuenta.
        negacion = re.compile(r"(?<![\w-])(?:no|nunca|sin|jam[aá]s)(?![\w-])", re.I)

        def leido_afirmado(m, l):
            clausula = re.split(r"[—;,:|]", l[:m.start()])[-1]
            return not negacion.search(re.sub(r"`[^`]*`", "", clausula))

        for l, n in zip(hilos, n_items):
            # Entre la frase y la fecha solo palabras de enlace: `leido completo el 2026-10-26`, `el dia`,
            # `a las 22:10` (ronda 3). Cualquier palabra dejaba pasar `leido completo; mensajes: 2026-…`.
            if not any(leido_afirmado(m, l) for m in re.finditer(
                    r"le[ií]do completo\W{0,3}(?:(?:el|la|las|del|al|a|en|hoy|"
                    r"d[ií]a|on|at)\W{1,3}){0,3}\d", l, re.I)):
                prob.append(f"hilo sin `leido completo <fecha>`: {l[:120]}")
            if n == 0:
                prob.append("hilo sin estado de lo abierto (debajo, `abierto: …` por cada cosa o "
                            f"`abiertos: ninguno`): {l[:120]}")
        for plano, cuerpo in items:
            if re.match(r"abiertos\s*:\s*ningun[oa]\b", plano):
                continue
            if not plano.startswith("abierto"):
                prob.append("linea de `## Hilos externos` que no se reconoce (cada item es "
                            f"`abierto: …` o `abiertos: ninguno`): {cuerpo[:120]}")
                continue
            txt = cuerpo
            ids = ID_PENDIENTE.findall(txt)
            # El dueno tiene que decir quien o que: `espera a` sin nombre, `no espera a nadie` y un
            # `_descartado: _` vacio no son dueno (adversario externo, ronda 2).
            espera = re.search(r"(?<!\bno )\bespera a\s+(?!nadie\b|ningun)[^\s—.;,]", txt, re.I)
            desc = DESCARTADO_BUG.search(txt)
            if any(i in ids_abiertos for i in ids) or espera or (desc and desc.group(1).strip()):
                continue
            prob.append(("abierto con pendiente cerrado o inexistente: " if ids else
                         "abierto sin dueno (ni `p-…` vivo, ni `espera a <quien>`, ni "
                         "`_descartado: …_`): ") + txt.strip()[:160])
        if prob:
            h.append(Hallazgo(SALTADO, "snippet.hilo_externo",
                              "un hilo externo que la sesion toco no quedo leido completo o deja "
                              "algo abierto sin dueno", prob,
                              corrige="lee cada hilo COMPLETO con el comando `leer` de "
                                      ".hilos-externos.json (todos los destinatarios y estados, solo "
                                      "lectura) y escribe `## Hilos externos` (Step 3-hilos): lo "
                                      "abierto que toca a esta cuenta va como candidato en Step 3b "
                                      "y su linea cita el `p-…`; lo que espera a otro dice `espera a "
                                      "<quien>`; despues rehace `Como retomar` y el calendario con lo "
                                      "que el hilo dice HOY"))
        else:
            h.append(Hallazgo(HECHO, "snippet.hilo_externo",
                              f"{len(hilos)} hilo(s) externo(s) leido(s) completo(s), lo abierto con dueno"))

    # 8-sexies-quater. Un bloqueado sin fecha (2.63.32). `_bloqueado` saca el pendiente del hilo,
    # de `Proximo paso` y de la caducidad; sin `_revisar` tampoco sale en el recordatorio de
    # calendario, asi que nada lo vuelve a mostrar y "pedirle a X" o "mirar si X ya contesto" se
    # olvida. Caso real (proyecto-vps, 2026-10-20): `p-0940093a1e` bloqueado por "que infra
    # instale el plugin y un dev mande el mensaje", snippet `Ninguno`, y el usuario tuvo que
    # preguntar como se iba a acordar nadie. Medido ese dia: 50 de 54 bloqueados abiertos en 7
    # proyectos, sin `_revisar`. Desde 2.63.32 journal-emit.py pone hoy+5 al bloquear; este
    # chequeo atrapa lo que no paso por ahi (un bloqueado viejo reconciliado, una linea a mano).
    # Mira todo `- [ ]` de `## Pendientes` de la ficha (la ficha lo cita: es de esta sesion
    # decidir su fecha); los demas del indice salen como aviso con el conteo.
    if fecha_ficha and fecha_ficha >= DESDE_BLOQUEADO_FECHA:
        ids_sec = list(dict.fromkeys(m.group(0) for l in sec_pend.splitlines()
                                     if l.strip().startswith("- [ ]")
                                     for m in [ID_PENDIENTE.search(l)] if m))
        sin_fecha = [i for i in ids_sec if i in bloqueados and not rev_por_id.get(i)]
        resto = [i for i in bloqueados if not rev_por_id.get(i) and i not in ids_sec]
        if sin_fecha:
            h.append(Hallazgo(SALTADO, "pendientes.bloqueado_sin_fecha",
                              f"{len(sin_fecha)} pendiente(s) `_bloqueado` de la ficha sin "
                              "`_revisar`: nada los vuelve a mostrar",
                              [f"{i} `_bloqueado: {bloqueados[i]}`" for i in sin_fecha],
                              corrige="ponle la fecha en que hay que mirar si ya llego lo que "
                                      "espera: `journal-emit.py --type pendiente.window --id p-… "
                                      "--revisar AAAA-MM-DD` (la dicha, o hoy+5, regla 2 de Step "
                                      "3b). Si lo que espera es una decision o un comando del "
                                      "usuario, no es bloqueo: `pendiente.block --desbloquear`"))
        elif resto:
            h.append(Hallazgo(DISENO, "pendientes.bloqueado_sin_fecha",
                              f"{len(resto)} pendiente(s) `_bloqueado` del indice sin `_revisar` "
                              "(fuera de esta ficha; aviso, no bloquea)",
                              [f"{i} `_bloqueado: {bloqueados[i]}`" for i in resto[:10]],
                              corrige="fechalos en /triage-3t con `pendiente.window --revisar`"))
        else:
            h.append(Hallazgo(HECHO, "pendientes.bloqueado_sin_fecha",
                              "todo pendiente `_bloqueado` tiene `_revisar`"))

    # 8-sexies-ter. Otra ficha del mismo dia ya deja el mismo `Proximo paso` (2.63.22). Caso real
    # (otro proyecto, 2026-10-20): dos sesiones cerraron con 23 s de diferencia y las dos
    # dejaron el mismo `p-…` como paso; el usuario recibio dos snippets casi iguales para un solo
    # trabajo. Solo se comparan ids del campo `Proximo paso` (sin "ver tambien"), y el estado es
    # POR-DISENO: viaja en la revision del cierre, que ya bloquea una vez, y no suma un rechazo
    # (decision del usuario, d267). La sesion que cierra primero no ve nada; la segunda, si.
    # El `ninguno` se mira con re.match y no copiando la linea de snippet.marco: la mutacion
    # marco-con-ninguno (tools/mutaciones/m_hilo.py) exige que esa linea calce una sola vez.
    if pp is not None and fecha_ficha and fecha_ficha >= DESDE_PASO_COMPARTIDO \
            and "<filled in Step 8>" not in sec_retomar \
            and not re.match(r"(ninguno|nada accionable)", pp, re.I):
        ids_pp = set(ID_PENDIENTE.findall(re.sub(r"\bver\s+tambi[eé]n\b.*", "", pp, flags=re.I)))
        compartido = []
        carpeta = os.path.dirname(os.path.abspath(session_file))
        for otra in sorted(glob.glob(os.path.join(glob.escape(carpeta), fecha_ficha + "-*.md"))):
            if os.path.basename(otra)[:-3] == slug or not ids_pp:
                continue
            pp_otra = linea_proximo_paso(seccion_por_prefijo(secciones(leer(otra)), "Como retomar") or "")
            if not pp_otra:
                continue
            comunes = sorted(ids_pp & set(ID_PENDIENTE.findall(
                re.sub(r"\bver\s+tambi[eé]n\b.*", "", pp_otra, flags=re.I))))
            if comunes:
                compartido.append(f"{', '.join(comunes)} ya es el `Proximo paso` de "
                                  f"memory/sessions/{os.path.basename(otra)}")
        if compartido:
            h.append(Hallazgo(DISENO, "snippet.paso_compartido",
                              f"{len(compartido)} ficha(s) mas de hoy ya dejan el mismo "
                              "`Proximo paso` (aviso, no bloquea)", compartido,
                              corrige="pregunta a esa sesion por SendMessage si sigue con el paso; "
                                      "si lo lleva ella, rehaz tu snippet con otro paso o `Lo lleva "
                                      "otra sesión — <hilo>: <tarea> (<id>) en [[sessions/<ficha>]]`; "
                                      "si lo tomas tu, dilo en la revision del "
                                      "cierre"))
        else:
            h.append(Hallazgo(HECHO, "snippet.paso_compartido",
                              "ninguna otra ficha de hoy deja el mismo `Proximo paso`"))

    # 8-sexies-quinquies. El `Proximo paso` es trabajo de esta sesion (2.63.43). Auditoria del
    # 2026-10-22 (101 fichas, 4 proyectos): en 18 de ~70 snippets con paso, el `p-…` era uno que la
    # sesion no trabajo (heredado, ligado o desbloqueado en el cierre), y en 3 otra ventana viva ya
    # lo llevaba. Caso real: otro proyecto, 2026-10-22, un titulo con un pendiente y un paso con
    # otro, que la sesion solo desbloqueo, ligo "para que entre al hilo del snippet" y marco,
    # mientras otra ventana corria comandos con ese id. Eran POR-DISENO (aviso en la revision del
    # cierre); desde 2.70.0 (DESDE_PASO_PROPIO) paso_no_trabajado y paso_otra_ventana son SALTADO.
    if pp is not None and fecha_ficha and fecha_ficha >= DESDE_PASO_AJENO \
            and "<filled in Step 8>" not in sec_retomar \
            and not re.match(r"(ninguno|nada accionable)", pp, re.I):
        ids_paso = list(dict.fromkeys(ID_PENDIENTE.findall(
            re.sub(r"\bver\s+tambi[eé]n\b.*", "", pp, flags=re.I))))
        # snippet.titulo_paso (2.63.43, aviso) se retiro en F5 entrega 2: con el cierre nuevo el
        # titulo nombra el hilo y el paso puede ser otra cosa (caso 3 del diseno de F3). Lo
        # sustituye snippet.tarea_principal, que bloquea (abajo, 8-sexies-quinquies-ter).
        if transcript and ids_paso:
            pa = _paso_ajeno_mod()
            af_p = _afines_mod()
            bloquea = fecha_ficha >= DESDE_PASO_PROPIO
            nivel = SALTADO if bloquea else DISENO
            nota = "" if bloquea else " (aviso, no bloquea)"
            # 2.70.0: el paso recibido es la tarea de la sesion; los extras y `quedan N` del snippet
            # no (paso_ajeno.trabajo_propio, `paso_recibido`). Del sello si esta; si no, de la
            # transcripcion. Y un id del hilo propio (pendientes_afines.hilo: p. ej. de un plan que
            # la sesion edito) tampoco es ajeno.
            recibido = None
            if bloquea:
                # F5: `hilo_paso` + `hilo_hoy` (con `Tarea principal:` el paso recibido va en hoy).
                sello_paso = af_p.recibidos_sello(texto)
                if sello_paso:
                    recibido = {x for x in sello_paso if x.startswith("p-")}
                else:
                    snip = af_p.snippet_de_transcripcion(transcript)
                    if snip:
                        recibido = {x for x in af_p.recibido(snip)["recibidos"] if x.startswith("p-")}
            propio = pa.trabajo_propio(transcript, ids_paso, recibido)
            del_hilo = set()
            if bloquea and os.path.exists(os.path.join(memory_dir, "_pendientes.md")):
                del_hilo = {p["id"] for p in af_p.hilo(texto, os.path.join(memory_dir, "_pendientes.md"),
                                                       slug, ref)}
            ajenos = [f"{i}: {', '.join(propio[i][1]) or 'no aparece en ningun comando de la sesion'}"
                      for i in ids_paso if propio and not propio[i][0] and i not in del_hilo]
            if propio is None:
                # Transcript ilegible o vacio: falla abierto, sin aviso y sin afirmar que lo trabajo.
                h.append(Hallazgo(HECHO, "snippet.paso_no_trabajado",
                                  "no aplica: el transcript de la sesion no se pudo leer"))
            elif ajenos:
                h.append(Hallazgo(nivel, "snippet.paso_no_trabajado",
                                  f"{len(ajenos)} pendiente(s) del `Proximo paso` que esta sesion no "
                                  "creo, no recibio como paso y no trabajo fuera del cierre" + nota,
                                  ajenos,
                                  corrige="el paso es el trabajo de este hilo: si no lo trabajaste, "
                                          "usa el siguiente de tu hilo (pendientes_afines.py --hilo) o "
                                          "la linea de estado (`Aparcado hasta …`, `Esperando a …`, `Lo "
                                          "lleva otra sesión — …`, o `Ninguno — <hilo> cerrado: …` si "
                                          "no queda nada del hilo); recibirlo en los "
                                          "extras del snippet, ligarlo, desbloquearlo o marcarlo en el "
                                          "cierre no lo hace tuyo"))
            else:
                h.append(Hallazgo(HECHO, "snippet.paso_no_trabajado",
                                  "esta sesion trabajo cada pendiente del `Proximo paso`"))
            otras = pa.otras_ventanas(transcript, ids_paso)
            choques = [f"{i}: {', '.join(v)}" for i, v in otras.items() if v]
            if choques:
                h.append(Hallazgo(nivel, "snippet.paso_otra_ventana",
                                  f"otra sesion del proyecto corrio comandos con {len(choques)} "
                                  "pendiente(s) del `Proximo paso` en las ultimas 2 h y no ha cerrado" + nota,
                                  choques,
                                  corrige="pregunta por SendMessage (ListAgents) si esa ventana lo "
                                          "lleva; si lo lleva, `Lo lleva otra sesión — <hilo>: <tarea> "
                                          "(<id>) en [[sessions/<ficha>]]` o el "
                                          "siguiente de tu hilo"))
            else:
                h.append(Hallazgo(HECHO, "snippet.paso_otra_ventana",
                                  "ninguna otra sesion del proyecto corrio comandos con el paso"))

    # 8-sexies-quinquies-ter. La tarea principal (F5 entrega 2 del plan de hilos, p-891d36d7bd;
    # diseno [[research/diseno-cierre-hilos-f3]] §6, decision 3 del usuario del 2026-12-02: bloquea).
    # Si la ficha recibio un paso (`hilo_paso`) o guarda su primera orden (`hilo_objetivo`), el
    # cierre nombra la tarea principal con su estado: `Tarea principal:` en el bloque, o una linea
    # de estado que la cita y lleva el estado del hijo que vuelve antes. «Ninguno» solo con el hilo
    # cerrado. Mecanico sobre ids y fechas (pendientes_afines.revisar_tarea_principal); el hilo sale
    # del sello, no de lo que dice el propio snippet (regla 476).
    if "<filled in Step 8>" in sec_retomar or seccion_por_prefijo(secs, "Como retomar") is None:
        h.append(Hallazgo(HECHO, "snippet.tarea_principal", "no aplica: sin `## Como retomar` rellenado"))
    elif not (fecha_ficha and fecha_ficha >= DESDE_TAREA_PRINCIPAL):
        h.append(Hallazgo(HECHO, "snippet.tarea_principal",
                          f"no aplica: ficha anterior a {DESDE_TAREA_PRINCIPAL}"))
    else:
        af_t = _afines_mod()
        ruta_t = os.path.join(memory_dir, "_pendientes.md")
        todos_t = af_t.pendientes(ruta_t) if os.path.exists(ruta_t) else []
        est_t, det_t, lin_t, cor_t = af_t.revisar_tarea_principal(sec_retomar, texto, todos_t, slug, ref)
        if est_t == "bloquea":
            h.append(Hallazgo(SALTADO, "snippet.tarea_principal", det_t, lin_t, corrige=cor_t))
        else:
            h.append(Hallazgo(HECHO, "snippet.tarea_principal",
                              det_t if est_t == "ok" else "no aplica: " + det_t))

    # 8-sexies-quinquies-bis. Un plan, handoff o ficha editado cuyos pendientes abiertos nadie
    # reconcilio (2.64.0). Caso real (otro proyecto, 2026-10-24): el 🔔 mostro el texto viejo de un
    # pendiente cuyo hecho (un servidor parchado) ya vivia en otro lado. Aviso POR-DISEÑO, no bloquea;
    # cruza por ids y campos (regla 216), nunca por palabras.
    if transcript and fecha_ficha and fecha_ficha >= DESDE_HILO_SIN_RECONCILIAR \
            and "<filled in Step 8>" not in sec_retomar:
        ruta_pend_b = os.path.join(memory_dir, "_pendientes.md")
        if os.path.exists(ruta_pend_b):
            sin = _paso_ajeno_mod().hilos_sin_reconciliar(
                transcript, _afines_mod().pendientes(ruta_pend_b), session_file)
            if sin:
                h.append(Hallazgo(DISENO, "pendientes.hilo_sin_reconciliar",
                                  f"{len(sin)} plan(es), handoff(s) o ficha(s) editados tienen pendientes "
                                  "abiertos sin reconciliar: la sesion no actualizo ni cerro ninguno del grupo, o la edicion "
                                  "nombra uno que no toco (aviso, no bloquea)",
                                  [f"{g}: {', '.join(ids[:4])}" for g, ids in sin],
                                  corrige="relee cada pendiente contra lo que escribiste: si su texto "
                                          "quedo falso, `journal-emit.py --type pendiente.update`; si ya "
                                          "se hizo, `pendiente.resolve`; si sigue cierto, dilo en la "
                                          "linea 4 de la revision"))
            elif sin is not None:
                h.append(Hallazgo(HECHO, "pendientes.hilo_sin_reconciliar",
                                  "ningun plan, handoff o ficha editado deja pendientes sin reconciliar"))

    # 8-sexies-quater. `ninguno` no puede enterrar un plan `active` (2.63.33, p-7fd6a82eaa). Medido
    # el 2026-10-20 en 54 planes de 4 proyectos: las fases y los disparadores de un plan vivian solo
    # en su prosa, y un cierre `ninguno` con el plan enlazado dejaba a la siguiente sesion sin hilo.
    # Desde aqui el Step 5 emite cada fase abierta como `pendiente.add --relacionado plan-<slug>`.
    # Se mide el CAMPO `_relacionado` de un pendiente abierto (regla 216), nunca la prosa del plan:
    # un plan sin fases abiertas que sigue `active` tambien sale, porque su estado es el defecto.
    if fecha_ficha and fecha_ficha >= DESDE_NINGUNO_PLAN and "<filled in Step 8>" not in sec_retomar \
            and es_ninguno_snip:
        # planes_laxo (el de plan.mencionado_no_enlazado) acepta `../`, `.md` y `#ancla`: el mismo
        # plan escrito de otra forma no puede escapar del chequeo (adversario externo de 2.63.33).
        enlazados = sorted({p[:-3] if p.endswith(".md") else p for p in planes_laxo})
        vivos_plan = [p for p in enlazados if plan_activo(memory_dir, p)]
        ruta_pend = os.path.join(memory_dir, "_pendientes.md")
        ligados = set()
        if vivos_plan and os.path.exists(ruta_pend):
            for pe in _afines_mod().pendientes(ruta_pend):
                ligados |= pe["rel"]
        # `_relacionado` solo admite `plan-<slug>` (journal-emit RELACIONADO_RE): un plan cuyo
        # fichero no empieza por `plan-` (hay planes viejos asi) se liga con `plan-<su nombre>`.
        planes_sin_hilo = [p for p in vivos_plan if p not in ligados and "plan-" + p not in ligados]
        if planes_sin_hilo:
            h.append(Hallazgo(SALTADO, "snippet.ninguno_plan_activo",
                              f"el snippet dice `ninguno` y {len(planes_sin_hilo)} plan(es) `active` de "
                              "`## Plans` no tienen ningun pendiente abierto ligado",
                              [f"plans/{p}.md" for p in planes_sin_hilo],
                              corrige="si una fase abierta cabe en esta sesion y no tiene un "
                                      "bloqueo valido, hazla ahora en vez de guardarla; por cada "
                                      "fase que quede abierta o disparador del plan: `journal-emit.py "
                                      "--type pendiente.add --relacionado plan-<slug> ...` (el nombre "
                                      "del fichero sin `.md`, con `plan-` delante si no lo trae; con "
                                      "`--revisar AAAA-MM-DD` si espera una fecha). Esa fase es el "
                                      "`Proximo paso` solo si esta sesion la trabajo; si no, el "
                                      "snippet se queda en la linea de estado del plan (`Aparcado "
                                      "hasta <fecha> — <plan>: …` o `Esperando a <quien> — <plan>: "
                                      "…`) (2.63.43: "
                                      "rellenar el paso con trabajo ajeno duplico trabajo en la "
                                      "auditoria del 2026-10-22). Si el plan ya no tiene nada "
                                      "abierto, cierralo con `plan.upsert` (status completed)"))
        else:
            h.append(Hallazgo(HECHO, "snippet.ninguno_plan_activo",
                              f"`ninguno` sin plan `active` huerfano ({len(vivos_plan)} activo(s) "
                              "enlazado(s), todos con pendiente ligado)"))
    else:
        h.append(Hallazgo(HECHO, "snippet.ninguno_plan_activo",
                          "no aplica: el snippet no es `ninguno` o la ficha es anterior al corte"))

    # 8-quater. `Sigue abierto:` solo nombra pendientes VIVOS (2.33.1, p-c72a33ae7a). Medido en vivo
    # en la sesion que construyo 2.33.0: tras el checkpoint se resolvio `p-477bb60303` (el push) y
    # el snippet que el usuario ya tenia seguia listandolo como abierto. Hasta aqui solo se miraba
    # que los ids de `Proximo paso:` siguieran abiertos. Se mide sobre la LINEA, igual que 8 y 8-bis.
    linea_sa_viva = linea_sigue_abierto(sec_retomar)
    ids_sa = sorted(set(ID_PENDIENTE.findall(linea_sa_viva)))
    if "<filled in Step 8>" in sec_retomar or not ids_sa:
        h.append(Hallazgo(HECHO, "snippet.ids_vivos",
                          "`Sigue abierto:` no cita ids que medir"))
    else:
        cerrados_sa = [i for i in ids_sa if i not in ids_abiertos]
        if cerrados_sa:
            h.append(Hallazgo(SALTADO, "snippet.ids_vivos",
                              f"{len(cerrados_sa)} id(s) de `Sigue abierto:` ya no estan abiertos en "
                              "_pendientes.md",
                              cerrados_sa,
                              corrige="quita el id de la linea (o cambialo por el pendiente que lo "
                                      "sustituye), vuelve a correr print-como-retomar.py y pega el "
                                      "snippet nuevo en tu respuesta"))
        else:
            h.append(Hallazgo(HECHO, "snippet.ids_vivos",
                              f"los {len(ids_sa)} id(s) de `Sigue abierto:` siguen abiertos"))

    # 9. Research con recomendaciones sin resolver que ESTA ficha enlaza. Desde 2.44.0 no van en el
    # cierre (el usuario, 2026-10-01: no le servian y repetian lo que ya tenia su pendiente). En su
    # lugar, cada recomendacion sin marcar tiene que CITAR un pendiente abierto (`p-…`), que es el
    # que la lleva por las capas del cierre y el calendario; o marcarse `[x]` (declinada). Asi no
    # vuelve el caso del 2026-09-17 (tres recomendaciones sin dueno que nadie recordo).
    sec_res = seccion_por_prefijo(secs, "Research") or ""
    researches = sorted(set(WIKILINK_RESEARCH.findall(sec_res)))
    ids_vivos_reco = {p[0] for p in pendientes_abiertos(memory_dir) if p[0]}
    pendientes_reco = []
    rotos_reco = []
    for r in researches:
        ruta = os.path.join(memory_dir, "research", r + ".md")
        if not os.path.exists(ruta):
            # Un wikilink de research ROTO no es "sin recomendaciones": es que no se pudo mirar, y
            # callarlo da un HECHO falso — el mismo fallo que print-research-recomendaciones.py ya
            # aprendio en 2.27.0. Lo marco el adversario aqui.
            rotos_reco.append((r, "el archivo del research no existe"))
            continue
        cuerpo = seccion_por_prefijo(secciones(leer(ruta)), "Recomendaciones")
        if cuerpo is None:
            continue
        for l in cuerpo.splitlines():
            if not re.match(r"^-\s*\[\s\]\s+", l.strip()):
                continue
            ids = ID_PENDIENTE.findall(l)
            if not ids:
                pendientes_reco.append((r, "sin pendiente que la lleve", l.strip()))
            elif not any(i in ids_vivos_reco for i in ids):
                pendientes_reco.append((r, "su pendiente ya no esta abierto (" + ", ".join(ids) + ")",
                                        l.strip()))
    if not researches:
        h.append(Hallazgo(HECHO, "research.recomendaciones", "la ficha no enlaza ningun research"))
    elif pendientes_reco or rotos_reco:
        detalle = []
        if pendientes_reco:
            detalle.append(f"{len(pendientes_reco)} recomendacion(es) sin marcar sin un pendiente abierto")
        if rotos_reco:
            detalle.append(f"{len(rotos_reco)} con wikilink roto")
        h.append(Hallazgo(SALTADO, "research.recomendaciones",
                          "research enlazado(s): " + ", ".join(detalle),
                          [f"{r} — {m}: {l[:120]}" for r, m, l in pendientes_reco]
                          + [f"{r} — {m}" for r, m in rotos_reco],
                          corrige='python3 "$JBIN/print-research-recomendaciones.py" '
                                  "<SESSION_FILE>   # lista las sin marcar; cada una cita un "
                                  "pendiente abierto (Step 3b) o se marca [x] -- declinado; un "
                                  "wikilink roto se arregla en la ficha"))
    else:
        h.append(Hallazgo(HECHO, "research.recomendaciones",
                          "toda recomendacion sin marcar cita un pendiente abierto"))

    # 10. La ficha tiene fila en _session-index.md
    idx_ses = os.path.join(memory_dir, "_session-index.md")
    if not os.path.exists(idx_ses):
        h.append(Hallazgo(SALTADO, "indice.sesion", "_session-index.md no existe"))
    elif slug in leer(idx_ses):
        h.append(Hallazgo(HECHO, "indice.sesion", "la ficha tiene fila en _session-index.md"))
    else:
        # Step 5b poda el indice a las N sesiones mas recientes. Una ficha vieja SIN fila es esa
        # poda, no un dual write roto: reportarla como SALTADO seria un falso positivo, y un muro
        # de falsos positivos deja al usuario tan ciego como el silencio de hoy.
        n_filas = max(0, len(filas_tabla(idx_ses)) - 1)   # -1 = cabecera
        recientes = sorted(os.path.basename(p)[:-3] for p in
                           glob.glob(os.path.join(memory_dir, "sessions", "*.md")))[-n_filas:]
        if n_filas and slug not in recientes:
            h.append(Hallazgo(DISENO, "indice.sesion",
                              f"ficha fuera de las {n_filas} mas recientes: su fila la podo Step 5b"))
        else:
            h.append(Hallazgo(SALTADO, "indice.sesion",
                              "la ficha no tiene fila en _session-index.md",
                              corrige=('python3 "$JBIN/journal-emit.py" --type session.add --slug '
                                       + shlex.quote(slug) + " --date " + slug[:10]
                                       + (" --status " + shlex.quote(frontmatter_status(texto))
                                          if frontmatter_status(texto) else "")
                                       + " --summary " + shlex.quote(titulo_h1(texto) or slug)
                                       + " && " + COMPACTA)))

    # 10-bis. La celda Commit de ESA fila (2.39.2, p-d1a1ce615f). indice.sesion solo miraba que la
    # fila existiera: dos checkpoints seguidos de este repo (2026-09-24 y 25, memory/ en
    # .gitignore) saltaron Step 6 y dejaron la celda vacia en vez de `N/A` (Step 6d), y el audit
    # dio HECHO. Step 7a corre DESPUES de Step 6, asi que a esa altura la celda ya tiene que traer
    # el hash (6c) o `N/A` (6d): vacia no es un estado intermedio legitimo. Sin columna Commit en
    # la cabecera (indice de otra forma) no se inventa nada: no aplica.
    filas_idx = filas_tabla(idx_ses)
    col_commit = None
    if filas_idx:
        col_commit = next((i for i, c in enumerate(filas_idx[0]) if c.strip().lower() == "commit"), None)
    fila_propia = next((f for f in filas_idx[1:] if any(f"sessions/{slug}" in c for c in f)), None)
    if col_commit is None or fila_propia is None:
        h.append(Hallazgo(HECHO, "indice.commit",
                          "sin columna Commit o sin fila de esta ficha: no aplica (lo cubre indice.sesion)"))
    elif col_commit >= len(fila_propia) or COMMIT_RELLENO.search(fila_propia[col_commit]):
        fecha_ficha = slug[:10]
        h.append(Hallazgo(SALTADO, "indice.commit",
                          "la celda Commit de esta ficha en _session-index.md no trae hash ni N/A: "
                          f"[{fila_propia[col_commit].strip() if col_commit < len(fila_propia) else ''}]",
                          corrige='python3 "$JBIN/journal-emit.py" --type session.add --slug '
                                  f"{shlex.quote(slug)} --date {fecha_ficha} --commit '`<hash>`' && {COMPACTA}"
                                  '   # o --commit "N/A" si Step 6 no comiteo (Step 6d)'))
    else:
        h.append(Hallazgo(HECHO, "indice.commit",
                          f"celda Commit de esta ficha: {fila_propia[col_commit].strip()}"))

    # 10-ter. El mismo pendiente con un recordatorio de calendario VIVO en otra ficha (2.39.2,
    # p-c9410e7764). Caso real (2026-09-25, este repo): p-8472f7f4b7 quedo con un recordatorio para
    # el 26 en la ficha del 24 (viejo: solo cubria 2.39.0) y otro en la del 25. Quien pega los dos
    # en su calendario tiene dos eventos para una tarea, y uno con el alcance equivocado. Solo se
    # vio porque el usuario pregunto. Cuenta la fecha del ENCABEZADO de cada bloque (`### FECHA`,
    # Step 8c-2) y el id de su linea `Retomamos:`; un recordatorio cuya fecha ya paso es historia,
    # no duplicado.
    def _bloques_calendario(texto_seccion):
        """[(fecha, id)] por bloque `### FECHA ...` de una seccion de recordatorios."""
        out = []
        cortes = [m.start() for m in BLOQUE_CALENDARIO.finditer(texto_seccion)] + [len(texto_seccion)]
        for a, b in zip(cortes, cortes[1:]):
            trozo = texto_seccion[a:b]
            fecha = trozo.lstrip("#").strip()[:10]
            for pid in RETOMAMOS_ID_CALENDARIO.findall(trozo):
                out.append((fecha, pid))
        return out

    propios = {pid for fecha, pid in _bloques_calendario(_sec_cal) if fecha >= hoy}
    if not propios:
        h.append(Hallazgo(HECHO, "calendario.duplicado_entre_fichas",
                          "sin recordatorios con fecha futura en esta ficha: no aplica"))
    else:
        repetidos = []
        propia = os.path.abspath(session_file)
        for otra in sorted(glob.glob(os.path.join(memory_dir, "sessions", "*.md"))):
            if os.path.abspath(otra) == propia:
                continue
            sec_otra = seccion_por_prefijo(secciones(leer(otra)), "Recordatorios de calendario") or ""
            for fecha, pid in _bloques_calendario(sec_otra):
                if pid in propios and fecha >= hoy:
                    repetidos.append(f"{pid} tambien en sessions/{os.path.basename(otra)} ({fecha})")
        if repetidos:
            h.append(Hallazgo(SALTADO, "calendario.duplicado_entre_fichas",
                              f"{len(repetidos)} recordatorio(s) de esta ficha ya estan vivos en otra",
                              repetidos,
                              corrige="deja uno solo: reemplaza el bloque de la ficha vieja por una nota "
                                      "que apunte a la nueva (Step 8c-2) y avisa al usuario de que "
                                      "borre el evento viejo si ya lo agendo"))
        else:
            h.append(Hallazgo(HECHO, "calendario.duplicado_entre_fichas",
                              "ningun recordatorio vivo de esta ficha se repite en otra"))

    # 11. Lineas `- [x]` rezagadas en _pendientes.md (el compactador las quita al resolver)
    rezagadas = marcados_rezagados(memory_dir)
    if rezagadas:
        h.append(Hallazgo(SALTADO, "pendientes.marcados",
                          f"{len(rezagadas)} linea(s) `- [x]` rezagada(s) en _pendientes.md",
                          [l[:100] for l in rezagadas[:5]],
                          corrige="emite pendiente.resolve por cada una y compacta; no las borres a mano"))
    else:
        h.append(Hallazgo(HECHO, "pendientes.marcados", "sin lineas `- [x]` rezagadas"))

    # 12. Journal: nada pendiente de aplicar ni en cuarentena
    pend_dir = os.path.join(memory_dir, ".journal", "pending")
    cuar_dir = os.path.join(memory_dir, ".journal", "quarantine")
    n_pend = len(glob.glob(os.path.join(pend_dir, "*.json"))) if os.path.isdir(pend_dir) else 0
    n_cuar = len(glob.glob(os.path.join(cuar_dir, "*"))) if os.path.isdir(cuar_dir) else 0
    if n_pend or n_cuar:
        h.append(Hallazgo(SALTADO, "journal.limpio",
                          f"journal con {n_pend} evento(s) sin aplicar y {n_cuar} en cuarentena",
                          corrige=COMPACTA if n_pend else
                                  "lee memory/.journal/quarantine/*.reason y decide; no se borra solo"))
    else:
        h.append(Hallazgo(HECHO, "journal.limpio", "sin eventos sin aplicar ni en cuarentena"))

    # 13. Avisos de los scripts de Step 3-pre que el cierre suele no reportar.
    # Se vuelven a MEDIR aqui en seco (sin --apply) en vez de confiar en que el agente recuerde lo
    # que imprimieron hace veinte pasos: `header_issues=1` salio tres veces en el corpus medido y
    # nunca llego al usuario. Los tres reparadores de Step 3-pre comparten la misma forma de
    # aviso ("no pude migrar esto sin adivinar, quedo de solo lectura") asi que los tres se miden
    # igual — `repair-plans-index.py` y `repair-research-index.py` faltaban aqui hasta esta
    # version: header_unrecognized=1 en cualquiera de los dos es EXACTAMENTE el mismo patron de
    # hueco que motivo este archivo, solo que en una tabla distinta (ver p-ccc013b53d).
    if solo_snippet:
        # Modo del hook de cierre (checkpoint-close-guard.sh): solo lo que Step 8 escribe. Los
        # reparadores en seco tardan segundos y no dependen del snippet; ya los midio Step 7a.
        return [x for x in h if x.clave.startswith(("snippet.", "bugs.", "pendientes.candidatos",
                                                    "pendientes.bloqueado_sin_fecha",
                                                    "pendientes.hilo_sin_reconciliar"))
                or x.clave == "plan.mencionado_no_enlazado"]
    avisos_script_en_seco(h, memory_dir, "repair-dualwrite.py",
                          ("header_issues", "odd_values", "unaligned_rows", "unrepairable",
                           "ids_invented", "missing_data", "pipes_broken"))
    avisos_script_en_seco(h, memory_dir, "repair-plans-index.py",
                          ("header_unrecognized", "unrepairable_rows", "possible_duplicates"))
    avisos_script_en_seco(h, memory_dir, "repair-research-index.py",
                          ("active_header_unrecognized", "completed_header_unrecognized",
                           "active_unrepairable", "completed_unrepairable",
                           "active_possible_duplicates", "completed_possible_duplicates"))

    # 14/15. Git: lo que el skill NO hace a proposito, dicho como tal y no como falla.
    if usar_git:
        rama = corre_git(repo_root, "rev-parse", "--abbrev-ref", "HEAD")
        if rama is None:
            h.append(Hallazgo(DISENO, "git.sin_subir", "sin repo git; el checkpoint no lo necesita"))
        else:
            cuenta = corre_git(repo_root, "rev-list", "--count", f"origin/{rama}..HEAD")
            if cuenta is None:
                h.append(Hallazgo(DISENO, "git.sin_subir",
                                  f"la rama {rama} no tiene remoto rastreado; nada que subir"))
            elif int(cuenta) > 0:
                h.append(Hallazgo(DISENO, "git.sin_subir",
                                  f"{cuenta} commit(s) local(es) sin subir en {rama} — "
                                  "el checkpoint no hace push por diseno; decide tu si subirlos"))
            else:
                h.append(Hallazgo(HECHO, "git.sin_subir", f"{rama} al dia con su remoto"))

        git_memoria(h, memory_dir, session_file)

    return h


def imprimir(hallazgos):
    orden = {SALTADO: 0, PARCIAL: 1, DISENO: 2, HECHO: 3}
    print("AUDITORIA DEL CHECKPOINT (bin/checkpoint-audit.py) — pega este bloque literal")
    for hh in sorted(hallazgos, key=lambda x: (orden[x.estado], x.clave)):
        print(f"  {hh.estado:<11} {hh.clave:<31} {hh.detalle}")
        for l in hh.lineas:
            print(f"  {'':<11} {'':<31}   - {l}")
        if hh.corrige and hh.estado in (SALTADO, PARCIAL):
            print(f"  {'':<11} {'':<31}   corrige: {hh.corrige}")
    c = {e: sum(1 for x in hallazgos if x.estado == e) for e in (HECHO, PARCIAL, SALTADO, DISENO)}
    print(f"  resumen: hecho={c[HECHO]} parcial={c[PARCIAL]} saltado={c[SALTADO]} "
          f"por-diseno={c[DISENO]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("memory_dir")
    ap.add_argument("--session-file", required=True)
    ap.add_argument("--repo-root", default=None)
    ap.add_argument("--no-git", action="store_true")
    ap.add_argument("--count", action="store_true")
    ap.add_argument("--hoy", default=None, help="fecha YYYY-MM-DD; solo para pruebas")
    ap.add_argument("--solo-snippet", action="store_true",
                    help="solo los checks `snippet.*` (lo que escribe Step 8); lo usa el hook Stop")
    ap.add_argument("--json", action="store_true", help="salida JSON (para el hook Stop)")
    ap.add_argument("--veredicto-adversario", choices=("break", "hold"), default=None,
                    help="ultimo veredicto del adversario en el transcript; lo pasa el hook Stop")
    ap.add_argument("--preguntas-usuario", type=int, default=None,
                    help="preguntas de los AskUserQuestion (y SendMessage respondidos al supervisor, 2.62.3) "
                         "de los turnos de checkpoint de la sesion que llegaron "
                         "al usuario (respondidos o rechazados por el); lo pasa el hook Stop")
    ap.add_argument("--encabezados-usuario", default=None,
                    help="JSON: encabezados de esas preguntas; lo pasa el hook Stop (2.54.0)")
    ap.add_argument("--transcript", default=None,
                    help="transcript de la sesion; lo pasa el hook Stop (2.63.43, snippet.paso_*)")
    args = ap.parse_args()

    if not os.path.isdir(args.memory_dir):
        print(f"⚠ checkpoint-audit.py: no existe el directorio de memoria {args.memory_dir}",
              file=sys.stderr)
        sys.exit(1)
    if not os.path.isfile(args.session_file):
        # Una ficha que no se puede leer NO es "checkpoint limpio": es "no se pudo mirar", y
        # callarlo seria el mismo fallo silencioso que este script existe para romper.
        print(f"⚠ checkpoint-audit.py: no se pudo leer la ficha {args.session_file}",
              file=sys.stderr)
        sys.exit(1)

    hoy = args.hoy or datetime.date.today().isoformat()
    repo_root = args.repo_root or os.getcwd()
    hallazgos = auditar(args.memory_dir, args.session_file, repo_root,
                        not args.no_git and not args.solo_snippet, hoy, args.solo_snippet,
                        args.veredicto_adversario, args.preguntas_usuario,
                        json.loads(args.encabezados_usuario) if args.encabezados_usuario else None,
                        args.transcript)

    if args.count:
        print(sum(1 for x in hallazgos if x.estado in (SALTADO, PARCIAL)))
        return
    if args.json:
        print(json.dumps([{"estado": x.estado, "clave": x.clave, "detalle": x.detalle,
                           "lineas": x.lineas, "corrige": x.corrige} for x in hallazgos],
                         ensure_ascii=False))
        return
    imprimir(hallazgos)


if __name__ == "__main__":
    main()
