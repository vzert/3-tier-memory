#!/usr/bin/env python3
"""Replay de paso_ajeno.trabajo_propio: compara dos versiones de paso_ajeno.py sobre las transcripciones
locales de Claude Code y lista los pares (transcripcion, id) que dejan de contar como trabajados o que
entran nuevos. Lo uso 2.74.5 (p-547f1cfa5d) para su cifra del CHANGELOG.

Uso:
  VIEJO="$(mktemp)"; git show origin/main:plugins/3-tier-memory/bin/paso_ajeno.py > "$VIEJO"
  python3 tools/replay-trabajo-propio.py "$VIEJO" plugins/3-tier-memory/bin/paso_ajeno.py \
      [--excluir <prefijo de transcripcion>]... [--raiz ~/.claude/projects]

Que cuenta: por cada transcripcion `<raiz>/*/*.jsonl`, los ids `p-<10 hex>` que aparecen en alguna linea
con `pendiente.update` o `pendiente.resolve`; para cada uno, si cada version lo da por trabajado
(`trabajo_propio(transcript, ids)`, sin paso recibido). `--excluir` salta una transcripcion (la de la
sesion que hizo el cambio: sus ids de prueba no son casos reales). El corpus crece con cada sesion: la
cifra vale con la fecha y hora que imprime la primera linea.
"""
# sella-huellas: no (solo lee transcripciones)
import argparse
import datetime
import glob
import importlib.machinery
import importlib.util
import os
import re


def carga(ruta, nombre):
    # Con un cargador explicito: la ruta de `mktemp` no termina en .py y sin el spec sale None (2.77.0).
    spec = importlib.util.spec_from_file_location(
        nombre, ruta, loader=importlib.machinery.SourceFileLoader(nombre, ruta))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("viejo")
    ap.add_argument("nuevo")
    ap.add_argument("--excluir", action="append", default=[])
    ap.add_argument("--raiz", default=os.path.expanduser("~/.claude/projects"))
    a = ap.parse_args()
    v, n = carga(a.viejo, "pa_viejo"), carga(a.nuevo, "pa_nuevo")
    ficheros = sorted(f for f in glob.glob(os.path.join(a.raiz, "*", "*.jsonl"))
                      if not any(os.path.basename(f).startswith(x) for x in a.excluir))
    antes, perdidos, ganados, desaparecidos = 0, [], [], 0
    for f in ficheros:
        ids = set()
        try:
            with open(f, encoding="utf-8", errors="replace") as fh:
                for linea in fh:
                    if "pendiente.update" in linea or "pendiente.resolve" in linea:
                        ids |= set(re.findall(r"p-[0-9a-f]{10}", linea))
        except FileNotFoundError:  # borrada entre el glob y la lectura (2.77.0): se cuenta, no se cae
            desaparecidos += 1
            continue
        if not ids:
            continue
        ids = sorted(ids)
        rv, rn = v.trabajo_propio(f, ids) or {}, n.trabajo_propio(f, ids) or {}
        for i in ids:
            a_ = rv.get(i, (False, []))[0]
            b_ = rn.get(i, (False, []))[0]
            antes += a_
            etiqueta = (os.path.basename(os.path.dirname(f)), os.path.basename(f)[:8], i)
            if a_ and not b_:
                perdidos.append(etiqueta)
            if b_ and not a_:
                ganados.append(etiqueta)
    ahora = datetime.datetime.now().astimezone().isoformat(timespec="minutes")
    print(f"corpus {ahora}: {len(ficheros)} transcripciones | trabajados antes: {antes} | "
          f"dejan de contar: {len(perdidos)} | nuevos: {len(ganados)} | desaparecidas al leer: {desaparecidos}")
    for p in perdidos:
        print("  -", *p)
    for g in ganados:
        print("  +", *g)


if __name__ == "__main__":
    main()
