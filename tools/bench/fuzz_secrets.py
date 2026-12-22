#!/usr/bin/env python3
"""fuzz_secrets.py --orig PLUGIN --new PLUGIN [--mem DIR] [--n 200000] [--seed 3] [--require-prefilter]

Dos comprobaciones sobre scan-secrets.py, con semilla fija:
  1. FALSOS NEGATIVOS del prefiltro: si `new.puede_tener(texto)` dice "no", `orig.scan_line` no debe hallar nada
     (por linea, por par de lineas unidas y por archivo entero). Una sola violacion es un secreto que se cuela.
  2. EL DETECTOR NO CAMBIO: `new.scan_line(l)` da lo mismo que `orig.scan_line(l)` en cada linea probada.
Las lineas salen de --mem (todos los .md que recorre iter_files) y de N lineas sinteticas armadas con fragmentos
que cubren cada patron, mayusculas/minusculas y los caracteres Unicode que `re.IGNORECASE` empareja con una letra
ASCII (U+0130, U+0131, U+017F, U+212A). Sale 0 si no hay violaciones ni diferencias.
Sin `puede_tener` en --new solo corre la comprobacion 2 (con --require-prefilter eso es un error, rc 2)."""
import argparse
import importlib.util
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import benchlib as bl  # noqa: E402


def cargar(path, nombre):
    spec = importlib.util.spec_from_file_location(nombre, os.path.join(path, "bin", "scan-secrets.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


FRAG = ["AKIA", "ABCDEFGHIJKLMNOP", "ghp_", "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8", "github_pat_", "sk-", "sk-ant-", "AIza", "xoxb-",
        "1234567890ab", "sk_live_", "rk_live_", "SK", "0123456789abcdef0123456789abcdef", "-----BEGIN RSA PRIVATE KEY-----",
        "-----BEGIN PRIVATE KEY-----", "eyJhbGciOiJIUzI1NiJ9", ".", "eyJzdWIiOiIxMjM0NTY3ODkwIn0", "abcdefghij1234",
        "api_key", "API-KEY", "ApiKey", "apikey", "secret", "SECRET_KEY", "access-token", "ACCESS_TOKEN", "auth_token", "client_secret",
        "password", "PASSWD", "Bearer", "bearer", "=", ":", " ", "'", '"', "\n", "x", "Zx9Qm2Lp7Rt4Vb8Nc3Kd6Hf1",
        "\u017fecret", "API_\u212aEY", "\u0130", "\u0131", "p\u0131ssword", "pass\u017fword", "\u212a", "$ENV", "<REDACTED>", "your-key-here"]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--orig", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--mem", help="memoria cuyas lineas reales se prueban (raiz de proyecto o memory/)")
    ap.add_argument("--n", type=int, default=200000, help="lineas sinteticas")
    ap.add_argument("--seed", type=int, default=3)
    ap.add_argument("--require-prefilter", action="store_true")
    a = ap.parse_args()
    orig = cargar(bl.check_plugin(a.orig), "scan_orig")
    new = cargar(bl.check_plugin(a.new), "scan_new")
    pt = getattr(new, "puede_tener", None)
    if pt is None:
        print("AVISO: --new no tiene puede_tener(): solo se comprueba que scan_line no cambio")
        if a.require_prefilter:
            return 2
    limpio = lambda l: orig.scan_line(l) == (l, [])      # noqa: E731
    stats = {"lineas": 0, "hallazgos": 0, "violaciones": 0, "detector": 0, "archivos": 0}

    def probar(texto, es_multi=False):
        """texto: una linea, varias unidas o un archivo. Cuenta violaciones del prefiltro y cambios del detector."""
        stats["lineas"] += 1
        partes = texto.split("\n")
        hall = False
        for ln in partes:
            r_o = orig.scan_line(ln)
            if r_o != (ln, []):
                hall = True
            if new.scan_line(ln) != r_o:
                stats["detector"] += 1
                print("DETECTOR DISTINTO", repr(ln[:120]))
        if hall:
            stats["hallazgos"] += 1
        if pt is not None and hall and not pt(texto):
            stats["violaciones"] += 1
            print("VIOLACION (prefiltro dice no y el original halla algo):", repr(texto[:160]))

    if a.mem:
        root, mem = bl.find_project_root(a.mem)
        for p in orig.iter_files(mem):
            try:
                with open(p, encoding="utf-8", errors="replace") as fh:
                    contenido = fh.read()
            except OSError:
                continue
            stats["archivos"] += 1
            lineas = contenido.split("\n")
            for ln in lineas:
                probar(ln)
            if pt is not None and not pt(contenido):
                # archivo "limpio" para el prefiltro: ninguna linea puede dar hallazgo
                if any(not limpio(l) for l in lineas):
                    stats["violaciones"] += 1
                    print("VIOLACION de archivo:", p)
        print("lineas reales %d (de %d archivos)" % (stats["lineas"], stats["archivos"]))
    rnd = random.Random(a.seed)
    base = dict(stats)
    for _ in range(a.n):
        line = "".join(rnd.choice(FRAG) for _ in range(rnd.randint(1, 8)))
        probar(line)
    # pares de lineas (el patron `password:` + valor en la linea siguiente)
    for _ in range(max(1, a.n // 10)):
        l1 = "".join(rnd.choice(FRAG) for _ in range(rnd.randint(1, 4)))
        l2 = "".join(rnd.choice(FRAG) for _ in range(rnd.randint(1, 4)))
        probar(l1 + "\n" + l2, True)
    print("lineas sinteticas %d con hallazgo %d violaciones %d (detector distinto: %d)" % (
        stats["lineas"] - base["lineas"], stats["hallazgos"] - base["hallazgos"], stats["violaciones"] - base["violaciones"],
        stats["detector"] - base["detector"]))
    print("RESULTADO: %s (violaciones %d, detector distinto %d)" % (
        "OK" if not stats["violaciones"] and not stats["detector"] else "FALLA", stats["violaciones"], stats["detector"]))
    return 0 if not stats["violaciones"] and not stats["detector"] else 1


if __name__ == "__main__":
    sys.exit(main())
