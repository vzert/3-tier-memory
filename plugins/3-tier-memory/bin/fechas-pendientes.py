#!/usr/bin/env python3
"""Propone la fecha `_revisar` de los pendientes que /triage-3t deja abiertos (2.145.0).

POR QUE EXISTE
    Un pendiente que el barrido lee y deja abierto sin fecha no vuelve a salir: el cursor de
    triage-scan.py no vuelve atras y lo que recuerda pendientes por dia mira `_revisar` y
    `_retomar`. Pero dar a todos la misma fecha los pierde igual: un dia con 40 no se revisa. Este
    script reparte: cuenta los abiertos que ya vencen cada dia, y tambien las fechas que el mismo va
    asignando en esta llamada.

NO ESCRIBE NADA. Imprime la propuesta; el usuario la aprueba en la tabla de /triage-3t y la fecha
entra por evento (`journal-emit.py --type pendiente.window`).

USO
    fechas-pendientes.py [--memory-dir DIR] --ids p-… p-…        sin dia natural: las reparte
                         [--cerca p-…=AAAA-MM-DD]                con dia natural que puede correrse
                         [--fija "p-…=AAAA-MM-DD[ HH:MM]"]       la fecha la impone el trabajo
                         [--prioridad p-…=Alta]                  la nueva, si el triage la cambia
                         [--evitar AAAA-MM-DD …] [--tope 10]
    fechas-pendientes.py [--memory-dir DIR] --comprobar p-… p-…  cuales siguen abiertos sin fecha

COMO ELIGE
    --ids    el dia habil menos cargado dentro del rango de su prioridad (RANGO); el mas viejo, antes.
             Un `_bloqueado` va cerca de hoy+5, la regla de siempre. El que ya tiene `_revisar`
             futuro o `_retomar` se queda como esta.
    --cerca  ese dia, o el primer dia habil POSTERIOR con sitio. Nunca antes: si hay que esperar a
             que pase algo, mirar antes no sirve.
    --fija   ese dia, sin moverlo; si esta cargado lo avisa.
    Con sitio = menos de --tope pendientes. Si el rango entero esta lleno, sigue hacia adelante.
    Los festivos dependen del pais: pasalos con --evitar.

--comprobar sale 1 si algun id sigue abierto y no tiene `_revisar` futuro ni `_retomar`.
"""
# sella-huellas: no (solo lee _pendientes.md e imprime; las fechas entran por evento)
import argparse
import collections
import os
import re
import sys
from datetime import date, datetime, timedelta

for _flujo in (sys.stdout, sys.stderr):
    if hasattr(_flujo, "reconfigure"):
        _flujo.reconfigure(encoding="utf-8")

TOPE = 10
# Dias desde hoy, los dos incluidos. Los rangos no se pisan: lo urgente se decide antes.
RANGO = {"Alta": (3, 14), "Media": (15, 30), "Baja": (31, 60)}
DIAS_BLOQUEADO = 5
MAX_AVANCE = 365
ID_LINEA = re.compile(r"_id: (p-[0-9a-f]{10})_")
ID = re.compile(r"p-[0-9a-f]{10}\Z")
CREADO = re.compile(r"_creado: (\d{4}-\d{2}-\d{2})")
REVISAR = re.compile(r"—\s*_revisar: (\d{4}-\d{2}-\d{2})(?: \d{2}:\d{2})?_")
RETOMAR = re.compile(r"—\s*_retomar:")
BLOQUEADO = re.compile(r"—\s*_bloqueado:")


def error(msg):
    sys.exit(f"fechas-pendientes: {msg}")


def fecha(s):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        error(f"'{s}' no es una fecha AAAA-MM-DD")
    try:
        return date.fromisoformat(s)
    except ValueError:
        error(f"'{s}' no es una fecha real")


def leer(mem):
    """{id: item} de los abiertos, y cuantos abiertos (con id o sin el) vencen cada dia."""
    ruta = os.path.join(mem, "_pendientes.md")
    if not os.path.isfile(ruta):
        error(f"no existe {ruta}")
    items, carga, prio = {}, collections.Counter(), "Media"
    with open(ruta, encoding="utf-8", errors="replace") as fh:
        for linea in fh:
            h = re.match(r"^##+\s*(.+)", linea)
            if h:
                t = h.group(1).lower()
                prio = next((p for p in RANGO if p.lower() in t), prio)
                continue
            if not linea.lstrip().startswith("- [ ]"):
                continue
            r, i, c = REVISAR.search(linea), ID_LINEA.search(linea), CREADO.search(linea)
            if r:
                carga[r.group(1)] += 1
            if i:
                items[i.group(1)] = {"prio": prio, "creado": c.group(1) if c else "9999-12-31",
                                     "revisar": r.group(1) if r else None,
                                     "retomar": bool(RETOMAR.search(linea)),
                                     "bloqueado": bool(BLOQUEADO.search(linea))}
    return items, carga


def con_fecha(it, hoy):
    """Vuelve a salir solo. Una fecha de hoy o pasada no cuenta: el barrido ya lo miro hoy."""
    return it["retomar"] or (it["revisar"] or "") > hoy.isoformat()


def pares(valores, opcion, hoy, con_hora):
    out = {}
    for v in valores:
        pid, _, f = v.partition("=")
        dia, _, hora = f.strip().partition(" ")
        if hora:
            if not con_hora:
                error(f"{opcion} no admite hora: {v}")
            try:
                datetime.strptime(hora, "%H:%M")
            except ValueError:
                error(f"'{hora}' no es una hora HH:MM")
            if len(hora) != 5:
                error(f"'{hora}' no es una hora HH:MM")
        d = fecha(dia)
        if d <= hoy:
            error(f"{opcion} {pid}: {dia} no es posterior a hoy")
        if pid in out:
            error(f"{pid} esta repetido en {opcion}")
        out[pid] = (d, hora)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--memory-dir", default=os.environ.get("MEMORY_DIR") or "memory")
    ap.add_argument("--ids", nargs="+", action="extend", default=[], metavar="ID")
    ap.add_argument("--cerca", nargs="+", action="extend", default=[], metavar="ID=FECHA")
    ap.add_argument("--fija", nargs="+", action="extend", default=[], metavar="ID=FECHA")
    ap.add_argument("--prioridad", nargs="+", action="extend", default=[], metavar="ID=PRIORIDAD")
    ap.add_argument("--comprobar", nargs="+", action="extend", default=[], metavar="ID")
    ap.add_argument("--evitar", nargs="+", action="extend", default=[], metavar="FECHA")
    ap.add_argument("--tope", type=int, default=TOPE,
                    help=f"pendientes por dia a partir de los que un dia esta cargado ({TOPE})")
    ap.add_argument("--hoy", help="solo para pruebas")
    a = ap.parse_args()
    if a.tope < 1:
        error("--tope tiene que ser 1 o mas")
    hoy = fecha(a.hoy) if a.hoy else date.today()
    import memhome   # en un worktree enlazado, la memoria es la del principal (2.52.0)
    items, carga = leer(memhome.normaliza(a.memory_dir))

    if a.comprobar:
        if a.ids or a.cerca or a.fija or a.prioridad:
            error("--comprobar va solo")
        pedidos = list(dict.fromkeys(a.comprobar))
        for pid in pedidos:
            if not ID.match(pid):
                error(f"'{pid}' no es un id p-<10 hex>; un pendiente sin id se adopta antes "
                      "(journal-emit.py --type pendiente.adopt)")
        abiertos = [p for p in pedidos if p in items]
        faltan = [p for p in abiertos if not con_fecha(items[p], hoy)]
        print(f"abiertos: {len(abiertos)} de {len(pedidos)} · sin fecha: {len(faltan)}")
        for p in faltan:
            r = items[p]["revisar"]
            print(f"  ⚠ {p}  {items[p]['prio']}  " + (f"su fecha ya llego ({r})" if r else "sin _revisar"))
        return 1 if faltan else 0

    fijas = pares(a.fija, "--fija", hoy, True)
    cerca = pares(a.cerca, "--cerca", hoy, False)
    ids = list(dict.fromkeys(a.ids))
    todos = list(fijas) + list(cerca) + ids
    if not todos:
        error("pasa --ids, --cerca, --fija o --comprobar")
    if len(set(todos)) != len(todos):
        error("un mismo id va en una sola de --ids, --cerca y --fija")
    for pid in todos:
        if not ID.match(pid):
            error(f"'{pid}' no es un id p-<10 hex>; un pendiente sin id se adopta antes "
                  "(journal-emit.py --type pendiente.adopt)")
    for v in a.prioridad:
        pid, _, p = v.partition("=")
        if p not in RANGO:
            error(f"--prioridad {v}: tiene que ser p-…=Alta, Media o Baja")
        if pid not in todos:
            error(f"--prioridad {pid}: ese id no va en --ids, --cerca ni --fija")
        if pid in items:
            items[pid]["prio"] = p
    evitar = {fecha(f) for f in a.evitar}

    def habil(d):
        return d.weekday() < 5 and d not in evitar

    def desde(d):
        """El primer dia habil con sitio desde d; si no hay en un ano, el menos cargado."""
        dias = [x for x in (d + timedelta(n) for n in range(MAX_AVANCE + 1)) if habil(x)]
        return next((x for x in dias if carga[x.isoformat()] < a.tope),
                    min(dias, key=lambda x: carga[x.isoformat()], default=d))

    filas, avisos = [], []

    def pon(pid, d, hora, motivo):
        k = d.isoformat()
        antes = carga[k]
        carga[k] += 1
        filas.append((k, pid, f"{k} {hora}".strip(), antes, motivo))

    # Las que cambian de fecha dejan libre el dia que tenian.
    for pid in list(fijas) + list(cerca):
        if pid in items and items[pid]["revisar"]:
            carga[items[pid]["revisar"]] -= 1
    # Primero lo que no se mueve, para que el reparto lo cuente.
    for pid, (d, hora) in fijas.items():
        if pid in items:
            cargado = carga[d.isoformat()] >= a.tope
            pon(pid, d, hora, "fija" + ("  ⚠ dia cargado" if cargado else ""))
    pedidas = {p: d for p, (d, _) in cerca.items() if p in items}
    libres = []
    for pid in ids:
        it = items.get(pid)
        if not it:
            continue
        if con_fecha(it, hoy):
            avisos.append(f"{pid}  se queda como esta: " + ("tiene _retomar" if it["retomar"]
                                                            else f"_revisar {it['revisar']}"))
        elif it["bloqueado"]:
            pedidas[pid] = hoy + timedelta(DIAS_BLOQUEADO)
        else:
            libres.append(pid)
    for pid, d in pedidas.items():
        x = desde(d)
        if x == d:
            motivo = "su dia"
        elif not habil(d):
            motivo = f"movida: {d.isoformat()} no es dia habil"
        else:
            motivo = f"movida: {d.isoformat()} ya tiene {carga[d.isoformat()]}"
        pon(pid, x, "", ("bloqueado, " if items[pid]["bloqueado"] else "") + motivo)
    for prio, (ini, fin) in RANGO.items():
        grupo = sorted((p for p in libres if items[p]["prio"] == prio),
                       key=lambda p: (items[p]["creado"], p))
        rango = [d for d in (hoy + timedelta(n) for n in range(ini, fin + 1)) if habil(d)]
        huecos = []
        for _ in grupo:
            d = min(rango, key=lambda x: (carga[x.isoformat()], x), default=None)
            if d is None or carga[d.isoformat()] >= a.tope:
                d = desde(hoy + timedelta(fin + 1))
            huecos.append((d, carga[d.isoformat()]))
            carga[d.isoformat()] += 1
        for pid, (d, antes) in zip(grupo, sorted(huecos)):
            filas.append((d.isoformat(), pid, d.isoformat(), antes, "dia para decidir si se hace"))

    print(f"hoy {hoy.isoformat()} · un dia esta cargado con {a.tope} o mas · nada escrito")
    for _, pid, f, antes, motivo in sorted(filas):
        print(f"  {pid}  {items[pid]['prio']:5s}  {f}  (ese dia: {antes} + este)  {motivo}")
    for x in avisos:
        print(f"  {x}")
    for pid in todos:
        if pid not in items:
            print(f"  {pid}  no esta abierto: sin propuesta")
    return 0


if __name__ == "__main__":
    sys.exit(main())
