#!/usr/bin/env python3
"""
3-tier-memory plugin: cuando toca /triage-3t (F6 del plan de hilos, H5; 2.132.0).

El backlog crece sin revision: cada /checkpoint-3t reconcilia ~40 pendientes y el barrido del
resto es /triage-3t, que depende de que alguien se acuerde. Este script lo dice solo, una vez al
dia por proyecto, con una linea:

    TRIAGE: N pendientes sin tocar en 30 dias y el ultimo /triage-3t fue hace D dias (F). ...

Sale si se cumplen las dos:
  - pasaron mas de DIAS_TRIAGE (14) dias desde el ultimo /triage-3t. El ultimo lo guarda
    `memory/.triage-state.json` (lo escribe --guardar-estado, que corre /triage-3t al cerrar un
    lote). Sin ese fichero, el punto de partida es el primer dia que esta maquina vio el proyecto:
    una memoria que ya hacia triage antes de esta version no recibe el aviso al actualizar;
  - hay al menos MIN_SIN_TOCAR (10) pendientes abiertos sin tocar en DIAS_SIN_TOCAR (30) dias.

Sin tocar = abierto, y la fecha mas nueva de su linea (`_creado`,
`_actualizado`, `_retomar`, `_revisar`) tiene mas de 30 dias (un `_revisar` futuro, por eso, nunca cuenta). Limite declarado: un evento que no
deja fecha en la linea (`pendiente.relate`, `pendiente.block` sin `--revisar`) no cuenta como
tocar. Medido el 2026-12-23 en 3 memorias reales contra los eventos del journal: 40 contra 41,
195 contra 195 y 107 contra 107. Leer el journal costaria abrir miles de ficheros en cada arranque.

Una vez al dia: el dia del ultimo aviso, y el primer dia que esta maquina vio el proyecto, van en
`.triage-aviso.json`, en la carpeta de estado del proyecto (la de `tomados.ruta_marcas`), no en
memory/: es estado de esta maquina, no de la memoria.

Modos:
  --aviso [--marcar]   la linea, o nada. Sale 0 siempre; cualquier fallo es silencio. Con
                       --marcar guarda el dia, para no repetirla hoy (session-start.sh la pasa solo
                       cuando hay una persona delante: un arranque por `compact` no la gasta).
  --json               las cifras en JSON.
  --guardar-estado     escribe memory/.triage-state.json con la fecha de hoy.
  --hoy AAAA-MM-DD     solo para pruebas. --estado-dir DIR, igual.
"""
# sella-huellas: no (lee _pendientes.md; solo escribe memory/.triage-state.json y, fuera de
# memory/, .triage-aviso.json: ninguno es un indice)
import argparse
import json
import os
import re
import sys
import tempfile
from datetime import date, timedelta

for _flujo in (sys.stdout, sys.stderr):
    if hasattr(_flujo, "reconfigure"):
        _flujo.reconfigure(encoding="utf-8")

DIAS_TRIAGE = 14
DIAS_SIN_TOCAR = 30
MIN_SIN_TOCAR = 10
ESTADO = ".triage-state.json"
MARCA = ".triage-aviso.json"
FECHA = re.compile(r"_(creado|actualizado|retomar|revisar):\s*(\d{4}-\d{2}-\d{2})")


def sin_tocar(mem, hoy):
    """(abiertos, sin tocar): las lineas `- [ ]` de _pendientes.md."""
    limite = (hoy - timedelta(days=DIAS_SIN_TOCAR)).isoformat()
    abiertos = cuenta = 0
    with open(os.path.join(mem, "_pendientes.md"), encoding="utf-8", errors="replace") as f:
        for linea in f:
            if not linea.startswith("- [ ]"):
                continue
            abiertos += 1
            fechas = FECHA.findall(linea)
            # Un `_revisar` futuro es la fecha mas nueva de su linea: nunca queda vieja.
            if not fechas:
                continue
            if max(d for _, d in fechas) < limite:
                cuenta += 1
    return abiertos, cuenta


def leer_json(ruta):
    try:
        with open(ruta, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def escribir_json(carpeta, nombre, datos):
    os.makedirs(carpeta, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=nombre + ".", suffix=".tmp", dir=carpeta)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            json.dump(datos, f, ensure_ascii=False)
        os.replace(tmp, os.path.join(carpeta, nombre))
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def fecha(s):
    try:
        return date.fromisoformat(s) if isinstance(s, str) else None
    except ValueError:
        return None


def carpeta_estado(mem):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import tomados  # noqa: E402
    return os.path.dirname(tomados.ruta_marcas(mem))


def calcular(mem, hoy, est_dir):
    abiertos, cuenta = sin_tocar(mem, hoy)
    ultimo = fecha(leer_json(os.path.join(mem, ESTADO)).get("ultimo"))
    marca = leer_json(os.path.join(est_dir, MARCA))
    inicio = fecha(marca.get("inicio"))
    referencia = ultimo or inicio or hoy
    dias = (hoy - referencia).days
    avisa = (dias > DIAS_TRIAGE and cuenta >= MIN_SIN_TOCAR
             and marca.get("dia") != hoy.isoformat())
    return {"abiertos": abiertos, "sin_tocar": cuenta, "ultimo": ultimo and ultimo.isoformat(),
            "inicio": inicio and inicio.isoformat(), "dias": dias, "avisa": avisa, "marca": marca}


def linea(r):
    if r["ultimo"]:
        cuando = f"el ultimo /triage-3t fue hace {r['dias']} dias ({r['ultimo']})"
    else:
        cuando = f"no consta ningun /triage-3t en {r['dias']} dias"
    return (f"TRIAGE: {r['sin_tocar']} pendientes sin tocar en {DIAS_SIN_TOCAR} dias y {cuando}. "
            "Corre /triage-3t para revisarlos por lotes.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--memory-dir", required=True)
    modo = ap.add_mutually_exclusive_group(required=True)
    modo.add_argument("--aviso", action="store_true")
    modo.add_argument("--json", action="store_true")
    modo.add_argument("--guardar-estado", action="store_true")
    ap.add_argument("--marcar", action="store_true")
    ap.add_argument("--hoy")
    ap.add_argument("--estado-dir")
    a = ap.parse_args()
    mem = os.path.abspath(a.memory_dir)
    hoy = fecha(a.hoy) if a.hoy else date.today()
    if a.guardar_estado:
        escribir_json(mem, ESTADO, {"ultimo": hoy.isoformat()})
        print(f"triage registrado: {hoy.isoformat()}")
        return 0
    est_dir = a.estado_dir or carpeta_estado(mem)
    r = calcular(mem, hoy, est_dir)
    if a.json:
        print(json.dumps({k: v for k, v in r.items() if k != "marca"}, ensure_ascii=False))
        return 0
    # --aviso: el primer dia que esta maquina ve el proyecto queda como punto de partida.
    marca = dict(r["marca"])
    if not marca.get("inicio"):
        marca["inicio"] = hoy.isoformat()
    if r["avisa"]:
        print(linea(r))
        if a.marcar:
            marca["dia"] = hoy.isoformat()
    if marca != r["marca"]:
        escribir_json(est_dir, MARCA, marca)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        # Un aviso no puede tumbar el arranque: cualquier fallo es silencio (--guardar-estado
        # tambien sale 0, y /triage-3t lo dice si no imprime «triage registrado»).
        sys.exit(0)
