#!/usr/bin/env python3
"""
3-tier-memory plugin: pone al dia el puente YA instalado (p-6ba77d2ea4). Lo corre session-start.sh.

Por que existe: desde 2.63.47 el puente nuevo manda `/status-3t` + `grep` en vez de leer los
indices Tier 2 enteros (crecen sin limite: 206 KB y 371 KB medidos). Los puentes ya instalados
siguen diciendo "Read `memory/_pendientes.md`" y "Read `memory/_learnings.md`", y el agente los lee
enteros al arrancar cada sesion.

Que toca: SOLO el par de lineas exacto de la plantilla vieja, juntas y en este orden, bajo
`## At session start`:
  1. Read `memory/_pendientes.md` — open action items
  2. Read `memory/_learnings.md` — consult before making changes
Un puente que la persona edito (otro texto en esas lineas, un par separado, una sola linea, otro
idioma) NO se toca ni se avisa: no hay forma segura de saber que quiso decir. Medido en 35 puentes
reales: 27 llevan el par exacto, el resto tiene lineas propias.

Idempotente: con el texto nuevo ya puesto no escribe. Escribe con ficheros temporales + rename y
deja una copia `MEMORY.md.pre-2.64.2` la primera vez. Fail-open: ante cualquier error sale 0 sin
tocar nada (el hook de arranque no puede romperse por esto).

2.138.0 anade una segunda sustitucion, independiente de la primera: la linea exacta de la plantilla
vieja bajo `## Checkpoint`
  Use /checkpoint-3t to save progress. It will update session log, extract pendientes, update indexes, and git commit.
pasa a decir cuando NO ofrecer /checkpoint-3t (origen: en otra instalacion muchas respuestas
terminaban ofreciendo "¿Corro /checkpoint-3t?" a mitad de la sesion; decision d224).
Misma regla: solo la linea exacta, una vez; una editada a mano no se toca. Su copia es
`MEMORY.md.pre-2.138.0`.

Imprime `ACTUALIZADO` si reescribio, y debajo una linea `SUST <etiqueta> <copia>` por sustitucion
aplicada (`tier2`, `partida` o `checkpoint`), nada en cualquier otro caso. Con --dry-run solo imprime
`ACTUALIZARIA`.

Uso:  update-puente.py RUTA/MEMORY.md [--dry-run] [--partida]
"""
# sella-huellas: no (reescribe el puente de auto-memoria, que no es un indice con huellas)
import os
import sys

for _flujo in (sys.stdout, sys.stderr):
    if hasattr(_flujo, "reconfigure"):
        _flujo.reconfigure(encoding="utf-8")

VIEJO = (
    "1. Read `memory/_pendientes.md` — open action items\n"
    "2. Read `memory/_learnings.md` — consult before making changes\n"
)
NUEVO = (
    "1. Run `/status-3t` — counts of open action items, plus the ones due. Do NOT read "
    "`memory/_pendientes.md` or `memory/_learnings.md` whole: they grow without limit\n"
    "2. Look things up with `grep -i \"<term>\" memory/_pendientes.md memory/_learnings.md` "
    "— consult before making changes\n"
)
COPIA = "MEMORY.md.pre-2.64.2"
# 2.134.0 (plan-learnings-subindices): en una memoria PARTIDA el Quick Reference y la tabla viven en
# memory/_learnings/, y el grep de NUEVO no los ve. Con --partida (session-start lo pasa si existe
# _learnings/quick-reference.md) la linea 2 busca tambien ahi. Solo en memorias partidas: en las demas
# el puente no cambia. Mismas reglas que arriba: el par exacto, nada mas, y copia la primera vez.
NUEVO_PARTIDA = (
    "1. Run `/status-3t` — counts of open action items, plus the ones due. Do NOT read "
    "`memory/_pendientes.md` or `memory/_learnings.md` whole: they grow without limit\n"
    "2. Look things up with `grep -i \"<term>\" memory/_pendientes.md memory/_learnings.md "
    "memory/_learnings/*.md 2>/dev/null` — consult before making changes\n"
)
COPIA_PARTIDA = "MEMORY.md.pre-2.134.0"
VIEJO_CK = ("Use /checkpoint-3t to save progress. It will update session log, extract pendientes, "
            "update indexes, and git commit.\n")
NUEVO_CK = ("Use /checkpoint-3t to save progress when the user asks for it or is leaving. Do not offer it "
            "at the end of every task, nor while work remains without a checked blocker (waiting on another "
            "person or team, waiting for time to pass, a production approval not given, a permission already "
            "denied). It updates the session log, extracts pendientes, updates indexes, and commits.\n")
COPIA_CK = "MEMORY.md.pre-2.138.0"


def sustituciones(texto, partida):
    """(viejo, nuevo, copia, etiqueta) que se aplican a este puente. Cada una solo si su texto exacto
    esta una vez. La etiqueta sale en stdout para que session-start.sh diga que cambio y que copia
    dejo: `tier2` (el par viejo de Tier 2), `partida` (el par ya nuevo, en una memoria partida) y
    `checkpoint` (la linea vieja de ## Checkpoint, 2.138.0)."""
    out = []
    if texto.count(VIEJO) == 1:
        out.append((VIEJO, NUEVO_PARTIDA if partida else NUEVO, COPIA, "tier2"))
    elif partida and texto.count(NUEVO) == 1:
        out.append((NUEVO, NUEVO_PARTIDA, COPIA_PARTIDA, "partida"))
    if texto.count(VIEJO_CK) == 1:
        out.append((VIEJO_CK, NUEVO_CK, COPIA_CK, "checkpoint"))
    return out


def main():
    args = [a for a in sys.argv[1:] if a not in ("--dry-run", "--partida")]
    dry = "--dry-run" in sys.argv[1:]
    partida = "--partida" in sys.argv[1:]
    if len(args) != 1:
        print("uso: update-puente.py RUTA/MEMORY.md [--dry-run] [--partida]", file=sys.stderr)
        return 2
    path = args[0]
    try:
        # newline="" conserva los fin de linea tal cual: un puente con CRLF no casa y no se toca.
        with open(path, encoding="utf-8", newline="") as fh:
            texto = fh.read()
        aplicables = sustituciones(texto, partida)
        if not aplicables:
            return 0
        if dry:
            print("ACTUALIZARIA")
            return 0
        nuevo = texto
        for v, n, c, e in aplicables:
            copia = os.path.join(os.path.dirname(path), c)
            if not os.path.exists(copia):
                with open(copia, "w", encoding="utf-8", newline="") as fh:
                    fh.write(texto)
            nuevo = nuevo.replace(v, n)
        tmp = path + ".tmp-%d" % os.getpid()
        with open(tmp, "w", encoding="utf-8", newline="") as fh:
            fh.write(nuevo)
        os.replace(tmp, path)
        # Primera linea: la marca de siempre (ACTUALIZADO, o ACTUALIZADO-PARTIDA si solo se paso un
        # puente ya nuevo a la forma partida). Debajo, una linea SUST por sustitucion aplicada.
        etiquetas = [e for _, _, _, e in aplicables]
        print("ACTUALIZADO-PARTIDA" if etiquetas == ["partida"] else "ACTUALIZADO")
        for v, n, c, e in aplicables:
            print("SUST %s %s" % (e, c))
    except Exception as exc:  # fail-open: el arranque no se rompe por el puente
        print("update-puente: %s" % exc, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
