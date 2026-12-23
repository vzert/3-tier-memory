#!/usr/bin/env python3
# sella-huellas: si (escribe _learnings.md y sus sub-indices y resella con guardar_huellas(escritos=...))
"""partir-learnings.py --memory-dir M [--apply] [--budget S]

Parte memory/_learnings.md por seccion (plan-learnings-subindices, decision de Victor 2026-12-22):
    ## Quick Reference  -> memory/_learnings/quick-reference.md
    ## Topic Files      -> memory/_learnings/topics.md
_learnings.md queda como entrada: lo que habia antes de la primera seccion, una seccion `## Partido`
con los dos punteros, las demas secciones en su orden y `## Related`. Las secciones sueltas no se
mueven aqui (eso es /migrar-tier2-3t).

Sin --apply solo dice que haria (dry-run). Con --apply: exige .journal/pending/ vacio, toma el
candado del journal, guarda el _learnings.md de antes en .journal/partir-learnings/<fecha>/, escribe
los archivos y resella las huellas de lo escrito.

Idempotente. En una memoria ya partida, si la entrada vuelve a tener un `## Quick Reference` o un
`## Topic Files` (lo escribe una version del plugin anterior a 2.132 desde otra maquina), sus lineas
se MUEVEN al sub-indice: las filas de Topic Files cuyo topic no esta, y las lineas del Quick Reference
cuyo texto no esta, renumeradas detras de la ultima.

Salida: una linea por accion y un resumen `PARTIR: ...`. Codigos: 0 hecho o nada que hacer, 1 error
(candado ocupado, eventos sin compactar), 2 uso.
"""
import argparse
import importlib.util
import os
import re
import shutil
import sys
import time

_BIN = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _BIN)
sys.dont_write_bytecode = True
import learnings_layout as LL  # noqa: E402

for _flujo in (sys.stdout, sys.stderr):
    if hasattr(_flujo, "reconfigure"):
        _flujo.reconfigure(encoding="utf-8")

LIMITE_ENTRADA = 60      # lineas: el presupuesto de un indice de Tier 2 (templates/audit-3t.md)


def compactador():
    spec = importlib.util.spec_from_file_location("journal_compact", os.path.join(_BIN, "journal-compact.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def seccion(jc, lines, header):
    """(start, end) de la seccion o None. start = la cabecera; end = la siguiente `## `."""
    return jc.section_bounds(lines, header)


def recortar(bloque):
    """Sin lineas vacias al principio ni al final."""
    while bloque and not bloque[0].strip():
        bloque = bloque[1:]
    while bloque and not bloque[-1].strip():
        bloque = bloque[:-1]
    return bloque


def sub_indice(titulo, cabecera, cuerpo):
    return (["---", "type: index", "parent: _learnings", "---", f"# {titulo}", "", cabecera, ""]
            + recortar(cuerpo) + ["", "## Related", "", "- [[_learnings|Learnings Index]]", ""])


def plan_partir(jc, mem):
    """(acciones, nuevos) — nuevos: {ruta relativa: lineas}. Sin escribir nada."""
    ip = os.path.join(mem, LL.ENTRADA)
    lines = jc.read_lines(ip)
    acciones, nuevos = [], {}
    quitar = []        # (start, end) de la entrada que salen
    for header, rel, titulo in (("## Quick Reference", LL.QR_REL, "Learnings — Quick Reference"),
                                ("## Topic Files", LL.TOPICS_REL, "Learnings — Topic Files")):
        sec = seccion(jc, lines, header)
        if not sec:
            continue
        s0, s1 = sec
        cuerpo = lines[s0 + 1:s1]
        destino = os.path.join(mem, rel)
        if not os.path.isfile(destino):
            nuevos[rel] = sub_indice(titulo, lines[s0], cuerpo)
            acciones.append(f"mover {header} ({len(recortar(cuerpo))} lineas) a {rel}")
        else:
            dl = jc.read_lines(destino)
            dsec = seccion(jc, dl, header)
            if not dsec:
                print(f"partir-learnings: {rel} existe pero no tiene {header}; no se toca", file=sys.stderr)
                return None, None
            d0, d1 = dsec
            if header == "## Topic Files":
                hay = {m for l in dl[d0:d1] for m in re.findall(r"\[\[learnings/([^\]|#]+)", l)}
                filas = [l for l in cuerpo if l.lstrip().startswith("|")
                         and re.search(r"\[\[learnings/([^\]|#]+)", l)
                         and re.search(r"\[\[learnings/([^\]|#]+)", l).group(1) not in hay]
                tabla = jc.find_tables(dl[d0:d1])
                fin = d0 + (tabla[0][3][-1] + 1 if tabla and tabla[0][3] else
                            (tabla[0][2] + 1 if tabla else d1 - d0))
                dl[fin:fin] = filas
                acciones.append(f"juntar {len(filas)} fila(s) de {header} de la entrada en {rel}")
            else:
                vistos = {clave_qr(jc, t) for _, t in (jc.rule_text(l) for l in dl[d0:d1]) if t}
                nums = [n for n, _ in (jc.rule_text(l) for l in dl[d0:d1]) if n]
                k = max(nums) if nums else 0
                nuevas = []
                for l in cuerpo:
                    n, t = jc.rule_text(l)
                    if not t or clave_qr(jc, t) in vistos:
                        continue
                    k += 1
                    nuevas.append(f"{k}. {t}" if n is not None else l)
                fin = d1
                while fin - 1 > d0 and not dl[fin - 1].strip():
                    fin -= 1
                dl[fin:fin] = nuevas
                acciones.append(f"juntar {len(nuevas)} linea(s) de {header} de la entrada en {rel}")
            nuevos[rel] = dl
        quitar.append((s0, s1))
    if not quitar:
        return [], {}
    entrada = [l for i, l in enumerate(lines) if not any(a <= i < b for a, b in quitar)]
    if not seccion(jc, entrada, "## Partido"):
        # Antes de la primera seccion que quede (o de ## Related), para que sea lo primero que se lee.
        at = next((i for i, l in enumerate(entrada) if l.startswith("## ")), len(entrada))
        bloque = ["## Partido", "",
                  "Este indice esta partido por seccion (3-tier-memory 2.132 o mas). Lo escribe el compactador:",
                  "", "- Reglas criticas (Quick Reference): [[_learnings/quick-reference]]",
                  "- Tabla de topics (Topic Files): [[_learnings/topics]]", ""]
        entrada[at:at] = bloque
    nuevos[LL.ENTRADA] = entrada
    return acciones, nuevos


def clave_qr(jc, t):
    """Que linea del Quick Reference es: su marca `<!-- regla: T#N -->` si la lleva; si no, su titulo
    en negrita; si no, el texto entero. Por el titulo y no por el texto: una version vieja que copia la
    linea antes de una correccion no es otra regla, y por texto entraria duplicada."""
    import learning_marks
    marca = learning_marks.regla_qr_de(t)
    if marca:
        return "regla:" + marca
    s = learning_marks.sin_regla_qr(t)
    m = re.match(r"^\*\*(.+?)\*\*", s.strip())
    return "titulo:" + jc.normalize_text(m.group(1)).lower() if m else "texto:" + jc.normalize_text(s)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--memory-dir", required=True)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--budget", type=float, default=10.0)
    a = ap.parse_args()
    mem = a.memory_dir
    if not os.path.isfile(os.path.join(mem, LL.ENTRADA)):
        print(f"partir-learnings: no existe {mem}/{LL.ENTRADA}", file=sys.stderr)
        return 2
    jc = compactador()
    lock = None
    if a.apply:
        pend = os.path.join(mem, ".journal", "pending")
        n = len([f for f in os.listdir(pend) if f.endswith(".json")]) if os.path.isdir(pend) else 0
        if n:
            print(f"partir-learnings: hay {n} evento(s) sin compactar en .journal/pending/; corre "
                  f"journal-compact.py antes", file=sys.stderr)
            return 1
        lock = jc.Lock(os.path.join(mem, ".journal"), a.budget)
        if not lock.acquire():
            print("partir-learnings: el lock del journal esta ocupado; reintenta", file=sys.stderr)
            return 1
    try:
        acciones, nuevos = plan_partir(jc, mem)
        if acciones is None:
            return 1
        if not acciones:
            print("PARTIR: nada que hacer (ya partida, o sin Quick Reference ni Topic Files)")
            return 0
        for x in acciones:
            print(x)
        n_entrada = len([l for l in nuevos[LL.ENTRADA] if l.strip()])
        print(f"PARTIR: {len(acciones)} accion(es); la entrada queda en {n_entrada} lineas con texto"
              + ("" if n_entrada <= LIMITE_ENTRADA else
                 f" (mas de {LIMITE_ENTRADA}: el resto son secciones sueltas; muevelas con /migrar-tier2-3t)")
              + ("" if a.apply else ". Dry-run: no se escribio nada (--apply para aplicar)."))
        if not a.apply:
            return 0
        carpeta = os.path.join(mem, ".journal", "partir-learnings", time.strftime("%Y%m%d-%H%M%S"))
        os.makedirs(carpeta, exist_ok=True)
        for rel in nuevos:
            src = os.path.join(mem, rel)
            if os.path.isfile(src):
                os.makedirs(os.path.dirname(os.path.join(carpeta, rel)) or carpeta, exist_ok=True)
                shutil.copy2(src, os.path.join(carpeta, rel))
        escritos = []
        # Primero los sub-indices y al final la entrada: si algo se corta a medias, la seccion queda
        # en los dos sitios (se lee del sub-indice y la proxima pasada la junta), nunca en ninguno.
        for rel in [r for r in nuevos if r != LL.ENTRADA] + [LL.ENTRADA]:
            p = os.path.join(mem, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            jc.atomic_write(p, nuevos[rel])
            escritos.append(os.path.abspath(p))
        try:
            jc.guardar_huellas(mem, os.path.join(mem, ".journal"), escritos=sorted(escritos))
        except OSError as e:
            print(f"partir-learnings: no se pudo resellar las huellas: {e}", file=sys.stderr)
        print(f"PARTIR: aplicado; respaldo en {os.path.relpath(carpeta, mem)}")
        return 0
    finally:
        if lock is not None:
            lock.release()


if __name__ == "__main__":
    sys.exit(main())
