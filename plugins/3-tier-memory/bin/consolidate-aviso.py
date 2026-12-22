#!/usr/bin/env python3
"""
3-tier-memory plugin: cuando toca consolidar (F6 del plan de ciclo de vida de learnings, 2.50.0).

`/consolidate-3t` casi no se usaba (H12: 0 marcadores de retirada en un corpus de 400 reglas): la
consolidacion dependia de que alguien se acordara. Este script lo dice solo, con tres senales:

  - crecimiento: un topic tiene 15 reglas o mas desde la ultima /consolidate-3t. La ultima la
    guarda `memory/.consolidate-state.json` (lo escribe --guardar-estado, que corre
    /consolidate-3t al final). Se cuenta por el NUMERO mas alto del topic, no por las reglas vivas:
    retirar una regla no puede esconder el crecimiento. Un topic sin numeradas cuenta sus vinetas.
    Sin estado (nunca se consolido) el punto de partida es 0: decision del usuario, 2026-10-06 — un
    corpus grande que nunca se consolido es justo el caso que el aviso existe para cubrir;
  - H11: una regla viva cuyo TITULO dice que corrige a otra ("Corrige regla 217: …",
    "Correccion de la regla 5: …", "CORREGIDO el …"). Corregir anadiendo deja las dos reglas en el
    recall; lo correcto es learning.update de la original (learning.patch si la original va a
    cuarentena por anterior, bloque-multilinea o codigo-antes) y learning.retire de la correctora. Se
    mira solo el titulo (`**…**` al principio) y solo esas formas: ante la duda no avisa, porque
    juzgar la prosa del cuerpo es el juicio semantico que este repo ya no hace en un hook;
  - pares fuertes: dos reglas vivas del mismo topic con parecido >= UMBRAL de learning_vecinos (el
    de F3, Dice-IDF). Es O(n^2) por topic, asi que va en --json y --pares, nunca en --aviso.
    Desde 2.75.0 un par con un lado de menos de MIN_PALABRAS palabras distintas va aparte, a
    `cortos`: en un topic de vinetas o de pasos, "Embed 1 -> index 0" contra "Embed 2 -> index 1"
    daba parecido 1.0 (medido en un proyecto real: 2 duplicados de 71 pares; 26 de los falsos
    tenian 5 palabras o menos por lado, y los 2 duplicados 15 o mas). Un par corto cuyos dos lados
    tienen las MISMAS palabras, numeros incluidos, si es un duplicado y sigue en `pares`: una regla
    corta repetida no se esconde. El corte va DESPUES de puntuar: quitar candidatas antes
    cambiaria el IDF del topic y con el el resto de pares. Tampoco sale un par que alguien ya juzgo
    como no duplicado (--descartar, 2.75.0): se guarda por la huella del texto de cada lado, asi
    que si uno de los dos cambia, el par vuelve a salir.

Modos (uno por llamada):
  --aviso            una linea para el arranque de sesion, o nada. Sale 0 siempre; cualquier fallo
                     es silencio (un aviso no puede tumbar el arranque).
  --json             las tres senales en JSON (para /audit-3t).
  --pares            solo los pares fuertes en JSON (para /consolidate-3t paso 0.5).
  --guardar-estado   escribe memory/.consolidate-state.json con el numero mas alto de cada topic.
  --descartar ID...  (con --nota) registra en memory/.consolidate-descartes.json que esos pares de
                     --pares se juzgaron y no son duplicados. Un id que no esta entre los pares de
                     hoy aborta sin escribir nada; tambien si otra llamada tiene el candado.

Sin dependencias (I4).
"""
# sella-huellas: no (lee los topic files; solo escribe .consolidate-state.json y
# .consolidate-descartes.json, que no son indices)
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from datetime import date

for _flujo in (sys.stdout, sys.stderr):
    if hasattr(_flujo, "reconfigure"):
        _flujo.reconfigure(encoding="utf-8")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import learning_marks  # noqa: E402
import learning_vecinos  # noqa: E402

CRECIMIENTO = 15
ESTADO = ".consolidate-state.json"
DESCARTES = ".consolidate-descartes.json"
MIN_PALABRAS = 6
CANDADO_ESPERA = 5      # segundos que --descartar espera el candado de su fichero
CANDADO_VIEJO = 60      # un candado mas viejo que esto es de un proceso muerto: se quita
_PALABRA = re.compile(r"\w+")
# Los mismos ficheros que salta el recall (build-recall-index.py, EXCLUDE_NAME_RE).
_ARCHIVADO = re.compile(r"(\.bak(-|$)|\.zip$|\.archived\.md$|(^|-)archived-)", re.IGNORECASE)
_TITULO = re.compile(r"^\*\*(.+?)\*\*")
_CORRIGE = re.compile(r"^(?:corrige|correcci[oó]n\s+de)\s+(?:la\s+)?regla\s+#?\d+\b", re.IGNORECASE)
_CORREGIDO = re.compile(r"^CORREGIDO\b")


def topics(mem):
    """[(topic, contenido)] de memory/learnings/*.md, sin archivados, en orden de nombre."""
    d = os.path.join(mem, "learnings")
    out = []
    try:
        nombres = sorted(os.listdir(d))
    except OSError:
        return out
    for n in nombres:
        if not n.endswith(".md") or n.startswith(".") or _ARCHIVADO.search(n):
            continue
        p = os.path.join(d, n)
        if not os.path.isfile(p):
            continue
        with open(p, encoding="utf-8", errors="replace") as fh:
            out.append((n[:-3], fh.read()))
    return out


def cuerpo(contenido):
    """El topic hasta su `## Related`: lo de despues son enlaces, no reglas. reglas_de() lee el
    fichero entero (como el recall), y en un topic de vinetas contaba las de `## Related`."""
    lineas = (contenido or "").splitlines()
    fin = next((i for i, l in enumerate(lineas) if l.strip().startswith("## Related")), len(lineas))
    return "\n".join(lineas[:fin])


def reglas(contenido):
    """[(etiqueta, numero|None, texto)] del cuerpo. Una vineta no tiene numero: su etiqueta es
    `v<k>`, su orden entre las vinetas del cuerpo, para que dos vinetas de un par se distingan.
    Un numero que se repite (dos listas que reinician en el mismo fichero) lleva su aparicion:
    `6`, luego `6(2)`. Sin eso salia el par "#6 contra #6" y el texto de un lado tapaba al otro."""
    out, k, vistos = [], 0, {}
    for num, t in learning_vecinos.reglas_de(cuerpo(contenido)):
        if num is None:
            k += 1
            out.append((f"v{k}", None, t))
        else:
            vistos[num] = vistos.get(num, 0) + 1
            out.append((str(num) if vistos[num] == 1 else f"{num}({vistos[num]})", num, t))
    return out


def tamano(contenido):
    """El numero mas alto del topic; sin numeradas, cuantas vinetas. Retiradas incluidas."""
    reglas_ = reglas(contenido)
    nums = [n for _, n, _ in reglas_ if n is not None]
    return max(nums) if nums else len(reglas_)


def es_h11(texto):
    m = _TITULO.match(learning_marks.sin_marca(texto or "").strip())
    if not m:
        return False
    t = m.group(1).strip()
    return bool(_CORRIGE.match(t) or _CORREGIDO.match(t))


def leer_estado(mem):
    """{topic: n} de la ultima consolidacion, o {} si no hay estado usable (= desde 0)."""
    try:
        with open(os.path.join(mem, ESTADO), encoding="utf-8") as fh:
            e = json.load(fh)
    except (OSError, ValueError):
        return {}
    t = e.get("topics") if isinstance(e, dict) else None
    if not isinstance(t, dict):
        return {}
    return {k: v for k, v in t.items()
            if isinstance(k, str) and isinstance(v, int) and not isinstance(v, bool) and v >= 0}


def huella(texto):
    """Huella del texto de una regla: sin marca de retirada y con los espacios (CRLF incluido)
    colapsados, para que reformatear no reabra un par ya juzgado y cambiar una palabra si."""
    t = " ".join(learning_marks.sin_marca(texto or "").split())
    return hashlib.sha256(t.encode("utf-8")).hexdigest()[:16]


def par_id(topic, ta, tb):
    """Id estable de un par: el topic y las huellas de los dos lados, sin orden."""
    a, b = sorted((huella(ta), huella(tb)))
    return hashlib.sha256(f"{topic}\n{a}\n{b}".encode("utf-8")).hexdigest()[:12]


def palabras(texto):
    return len(set(learning_vecinos._tokenize(learning_marks.sin_marca(texto or ""))))


def mismas_palabras(ta, tb):
    """Los dos lados dicen lo mismo, palabra por palabra y con sus numeros. "Embed 1 -> index 0"
    contra "Embed 2 -> index 1" no (cambian los numeros); una regla corta copiada dos veces, si."""
    def ws(t):
        return set(_PALABRA.findall(learning_marks.sin_marca(t or "").lower()))
    return ws(ta) == ws(tb)


def leer_descartes(mem):
    """{id: entrada} de los pares ya juzgados como no duplicados, o {} si el fichero falta o esta
    roto: entonces los pares vuelven a salir, que es el lado seguro."""
    try:
        with open(os.path.join(mem, DESCARTES), encoding="utf-8") as fh:
            e = json.load(fh)
    except (OSError, ValueError):
        return {}
    d = e.get("pares") if isinstance(e, dict) else None
    if not isinstance(d, dict):
        return {}
    return {k: v for k, v in d.items() if isinstance(k, str) and isinstance(v, dict)}


def senales(mem, con_pares, descartes=None):
    estado = leer_estado(mem)
    if descartes is None:
        descartes = leer_descartes(mem)
    crec, h11, pares, lista_cortos = [], [], [], []
    descartados = 0
    for topic, contenido in topics(mem):
        n = tamano(contenido)
        delta = n - estado.get(topic, 0)
        if delta >= CRECIMIENTO:
            crec.append({"topic": topic, "reglas": n, "desde": estado.get(topic, 0), "crecio": delta})
        vivas = [(e, t) for e, _n, t in reglas(contenido)
                 if not learning_marks.regla_retirada(t)]
        for e, t in vivas:
            if es_h11(t):
                h11.append({"topic": topic, "regla": e, "titulo": learning_vecinos.titulo(t)})
        if con_pares:
            cand = [(f"{topic}#{e}", t) for e, t in vivas]
            texto = dict(cand)
            for s, a, b in learning_vecinos.pares(cand):
                ta, tb = texto[a], texto[b]
                pid = par_id(topic, ta, tb)
                par = {"id": pid, "topic": topic, "a": a, "b": b, "parecido": round(s, 3),
                       "titulo_a": learning_vecinos.titulo(ta),
                       "titulo_b": learning_vecinos.titulo(tb)}
                corto = min(palabras(ta), palabras(tb)) < MIN_PALABRAS
                if corto and not mismas_palabras(ta, tb):
                    lista_cortos.append(par)
                    continue
                if pid in descartes:
                    descartados += 1
                    continue
                pares.append(par)
    crec.sort(key=lambda x: -x["crecio"])
    return {"crecimiento": crec, "h11": h11, "pares": pares, "umbral_crecimiento": CRECIMIENTO,
            "umbral_pares": learning_vecinos.UMBRAL, "con_estado": bool(estado),
            "pares_cortos": len(lista_cortos), "cortos": lista_cortos,
            "pares_descartados": descartados,
            "min_palabras": MIN_PALABRAS}


def linea_aviso(s):
    partes = []
    c = s["crecimiento"]
    if c:
        t = c[0]
        cola = f" (y {len(c) - 1} topic{'s' if len(c) > 2 else ''} mas)" if len(c) > 1 else ""
        desde = "desde la ultima /consolidate-3t" if s["con_estado"] else "y nunca se consolido"
        partes.append(f"learnings/{t['topic']}.md crecio {t['crecio']} reglas {desde}{cola}")
    h = s["h11"]
    if h:
        ids = ", ".join(f"{x['topic']}#{x['regla']}" for x in h[:3]) + (" …" if len(h) > 3 else "")
        partes.append(f"{len(h)} regla{'s' if len(h) > 1 else ''} que corrige{'n' if len(h) > 1 else ''} "
                      f"a otra sigue{'n' if len(h) > 1 else ''} viva{'s' if len(h) > 1 else ''} ({ids})")
    if not partes:
        return ""
    return "CONSOLIDAR: " + "; ".join(partes) + ". Corre /consolidate-3t."


def escribir_json(mem, nombre, datos):
    fd, tmp = tempfile.mkstemp(prefix=nombre[:-len(".json")] + ".", suffix=".tmp", dir=mem)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(datos, fh, ensure_ascii=False, indent=2, sort_keys=True)
            fh.write("\n")
        os.replace(tmp, os.path.join(mem, nombre))
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def tomar_candado(mem):
    """Candado de .consolidate-descartes.json con mkdir (atomico en las tres plataformas, como el
    de action_match.py). Dos --descartar a la vez leian el mismo fichero y el ultimo os.replace
    borraba lo del otro. Devuelve la ruta del candado, o None si no lo consiguio a tiempo."""
    lock = os.path.join(mem, DESCARTES + ".lock")
    fin = time.monotonic() + CANDADO_ESPERA
    while True:
        try:
            os.mkdir(lock)
            return lock
        except FileExistsError:
            try:
                if time.time() - os.stat(lock).st_mtime > CANDADO_VIEJO:
                    os.rmdir(lock)
                    continue
            except OSError:
                pass
        if time.monotonic() > fin:
            return None
        time.sleep(0.05)


def descartar(mem, ids, nota):
    """Registra los pares `ids` (de --pares de hoy) como juzgados y no duplicados. Todo o nada:
    un id que no esta entre los pares de hoy aborta sin escribir. Devuelve [(id, entrada)]."""
    hoy = {p["id"]: p for p in senales(mem, con_pares=True, descartes={})["pares"]}
    faltan = [i for i in ids if i not in hoy]
    if faltan:
        raise ValueError("no son pares de hoy (corre --pares y copia el id): " + ", ".join(faltan))
    lock = tomar_candado(mem)
    if lock is None:
        raise ValueError(f"otra llamada tiene el candado {DESCARTES}.lock; reintenta en unos "
                         f"segundos (se quita solo si tiene mas de {CANDADO_VIEJO} s)")
    try:
        previos = leer_descartes(mem)
        nuevos = []
        for i in dict.fromkeys(ids):
            p = hoy[i]
            entrada = {"topic": p["topic"], "a": p["a"], "b": p["b"], "titulo_a": p["titulo_a"],
                       "titulo_b": p["titulo_b"], "fecha": date.today().isoformat(), "nota": nota}
            previos[i] = entrada
            nuevos.append((i, entrada))
        escribir_json(mem, DESCARTES, {"pares": previos})
    finally:
        try:
            os.rmdir(lock)
        except OSError:
            pass
    return nuevos


def guardar_estado(mem):
    datos = {"fecha": date.today().isoformat(),
             "topics": {t: tamano(c) for t, c in topics(mem)}}
    fd, tmp = tempfile.mkstemp(prefix=".consolidate-state.", suffix=".tmp", dir=mem)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(datos, fh, ensure_ascii=False, indent=2, sort_keys=True)
            fh.write("\n")
        os.replace(tmp, os.path.join(mem, ESTADO))
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return datos


def main():
    ap = argparse.ArgumentParser(description="Senales de que toca /consolidate-3t.")
    ap.add_argument("--memory-dir", required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--aviso", action="store_true")
    g.add_argument("--json", action="store_true")
    g.add_argument("--pares", action="store_true")
    g.add_argument("--guardar-estado", dest="guardar", action="store_true")
    g.add_argument("--descartar", nargs="+", metavar="ID")
    ap.add_argument("--nota", help="con --descartar: por que no son duplicados")
    a = ap.parse_args()
    if a.descartar and not (a.nota or "").strip():
        ap.error("--descartar pide --nota: el motivo es lo que hace revisable la decision")
    if a.nota and not a.descartar:
        ap.error("--nota solo va con --descartar")
    mem = a.memory_dir
    if a.aviso:
        try:
            if os.path.isdir(mem):
                l = linea_aviso(senales(mem, con_pares=False))
                if l:
                    print(l)
        except Exception:
            pass
        return 0
    if not os.path.isdir(mem):
        sys.exit(f"consolidate-aviso: no existe {mem}")
    if a.guardar:
        d = guardar_estado(mem)
        print(f"consolidate-aviso: estado guardado ({len(d['topics'])} topics, {d['fecha']})")
        return 0
    if a.descartar:
        try:
            nuevos = descartar(mem, a.descartar, a.nota.strip())
        except ValueError as e:
            sys.exit(f"consolidate-aviso: {e}. No se escribio nada.")
        for i, e in nuevos:
            print(f"consolidate-aviso: descartado {i} ({e['topic']}: {e['a']} / {e['b']})")
        return 0
    s = senales(mem, con_pares=True)
    if a.pares:
        s = {k: s[k] for k in ("pares", "umbral_pares", "pares_cortos", "cortos",
                               "pares_descartados", "min_palabras")}
    print(json.dumps(s, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
