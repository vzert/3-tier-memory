"""Copia corta de una suite larga: solo la seccion del aserto que una mutacion tiene que tumbar.

Por que existe: test-checkpoint-close-guard.sh tarda ~87 s y la corren 85 mutaciones; casi todos sus
asertos estan al final (medido el 2026-12-22: era mas de la mitad del CI). Lo usa mutation-check.sh con
las suites de RECORTA. La suite no se edita ni se parte: la copia se arma al vuelo.

Uso: recorta-suite.py <carpeta del plugin> <suite> <aserto, ERE de grep> <carpeta de cache>
Imprime la ruta de la copia, o nada si no hay ninguna que valga (entonces, la suite entera).

Seccion = desde un `echo "== ...` hasta el siguiente. La copia lleva el preambulo, las funciones y
asignaciones simples de las secciones que salta, la seccion del aserto y, si no basta, las 1, 2 o 4 de
antes. Vale solo si SIN MUTAR sale verde y con el aserto en una linea ok: asi, lo que caiga despues en
ella cae por la mutacion. Y si la mutacion no cae en la copia, mutation-check corre la suite entera: un
aserto no se da por vacuo por culpa del recorte.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

try:
    import fcntl
except ImportError:      # Windows: sin candado, dos tandas pueden hacer el mismo control
    fcntl = None

BASH = shutil.which("bash") or "bash"
PREVIAS = (0, 1, 2, 4)


def corre(orden, **kw):
    return subprocess.run(orden, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **kw)


def casa(patron, texto):
    return subprocess.run(["grep", "-qiE", "--", patron], input=texto.encode("utf-8")).returncode == 0


def instrucciones(lineas):
    """Rangos (i, j) de instrucciones enteras. Lo dice `bash -n`: sin error y sin aviso de heredoc abierto."""
    salida, i = [], 0
    while i < len(lineas):
        j = i
        while True:
            r = corre([BASH, "-n"], input=("\n".join(lineas[i:j + 1]) + "\n").encode("utf-8"))
            if r.returncode == 0 and not r.stdout:
                break
            j += 1
            if j == len(lineas):
                return []
        salida.append((i, j))
        i = j + 1
    return salida


def conserva(t):
    """Una funcion o una asignacion sin sustitucion de comando: definen, no hacen nada."""
    if re.match(r"\w+\(\) *\{", t):
        return True
    return bool(re.match(r"(export )?[A-Za-z_]\w*=", t)) and "$(" not in t and "`" not in t


def copia(lineas, ins, titulos, k, previas):
    desde = titulos[max(0, k - previas)]
    hasta = titulos[k + 1] if k + 1 < len(titulos) else len(lineas)
    trozos = ["\n".join(lineas[:titulos[0]])]
    for i, j in ins:
        t = "\n".join(lineas[i:j + 1])
        if titulos[0] <= i < desde and conserva(t):
            trozos.append(t)
    trozos.append("\n".join(lineas[desde:hasta]))
    trozos += ['echo "pass=$pass fail=$fail"', '[ "$fail" -eq 0 ]', ""]
    return "\n".join(trozos)


def control(plugin, suite, texto, aserto):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        for sub in ("bin", "templates", "commands"):
            if os.path.isdir(os.path.join(plugin, sub)):
                shutil.copytree(os.path.join(plugin, sub), os.path.join(d, sub))
        p = os.path.join(d, "bin", suite)
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(texto)
        r = corre([BASH, p], cwd=os.path.join(d, "bin"), stdin=subprocess.DEVNULL)
    out = r.stdout.decode("utf-8", "replace")
    oks = "\n".join(l for l in out.splitlines() if re.match(r" *ok ", l))
    return r.returncode == 0 and casa(aserto, oks)


def busca(plugin, suite, aserto, cache):
    with open(os.path.join(plugin, "bin", suite), encoding="utf-8") as fh:
        lineas = fh.read().split("\n")
    ficha = os.path.join(cache, suite + ".json")
    if os.path.exists(ficha):
        with open(ficha, encoding="utf-8") as fh:
            ins = json.load(fh)
    else:
        ins = instrucciones(lineas)
        with open(f"{ficha}.{os.getpid()}", "w", encoding="utf-8") as fh:
            json.dump(ins, fh)
        os.replace(f"{ficha}.{os.getpid()}", ficha)   # otra tanda puede estar leyendola
    titulos = [i for i, _ in ins if lineas[i].startswith('echo "== ')]
    if not titulos:
        return ""
    # La seccion: la primera con una instruccion chk cuyo texto casa con el aserto. Un aserto con el
    # nombre en una variable no se encuentra asi, y va a la suite entera.
    k = None
    for i, j in ins:
        t = "\n".join(lineas[i:j + 1])
        if i > titulos[0] and "chk " in t and casa(aserto, t.replace("\\", "")):
            k = max(n for n, x in enumerate(titulos) if x < i)
            break
    if k is None:
        return ""
    for previas in PREVIAS:
        texto = copia(lineas, ins, titulos, k, previas)
        if control(plugin, suite, texto, aserto):
            p = os.path.join(cache, f"{k}-{previas}-{suite}")
            with open(p, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(texto)
            return p.replace(os.sep, "/")
    return ""


def main():
    plugin, suite, aserto, cache = sys.argv[1:5]
    os.makedirs(cache, exist_ok=True)
    # La respuesta se guarda por aserto: dos tandas con el mismo no repiten el control.
    clave = os.path.join(cache, hashlib.sha1((suite + "\0" + aserto).encode("utf-8")).hexdigest())
    with open(clave + ".candado", "w") as c:
        if fcntl:
            fcntl.flock(c, fcntl.LOCK_EX)
        if not os.path.exists(clave):
            r = busca(plugin, suite, aserto, cache)
            with open(clave, "w", encoding="utf-8") as fh:
                fh.write(r)
        with open(clave, encoding="utf-8") as fh:
            print(fh.read())


if __name__ == "__main__":
    main()
