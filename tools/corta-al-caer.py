"""Corre una suite y la para en cuanto cae el aserto esperado. Lo usa tools/mutation-check.sh.

Por que existe: cada mutacion corria su suite ENTERA aunque su aserto cayera al principio. Medido el
2026-12-22: 735 casos, 20 500 s de suites en serie, el 90 % del CI. La unica pregunta de un caso es si
SU aserto cae: cuando sale su linea FALLA, lo que falta por correr no cambia la respuesta.

Uso: corta-al-caer.py <aserto, ERE de grep> <comando...>
Imprime lo mismo que el comando (stdout y stderr juntos). Si corta, sale 1. Si no, sale con el rc del
comando: una suite que no cae sigue corriendo entera y se ve igual que antes. MUT_ENTERA=1 no corta.

Al cortar no se mira el rc que habria tenido la suite. Una suite que imprime FALLA y sale 0 la caza
tools/run-tests.sh, que exige rc 0 Y un resumen con cero fallos.
"""
import os
import re
import shutil
import signal
import subprocess
import sys

POSIX = os.name == "posix"
CANDIDATA = re.compile(rb"FAIL|FALLA", re.I)


def casa(linea, aserto):
    # El mismo grep con que mutation-check.sh juzga la salida: un `re` de Python no es un ERE.
    r = subprocess.run(["grep", "-qiE", "(FAIL|FALLA).*" + aserto], input=linea)
    return r.returncode == 0


def senal(p, s):
    try:
        os.killpg(p.pid, s) if POSIX else p.kill()
    except (ProcessLookupError, PermissionError):
        pass


def main():
    aserto, orden = sys.argv[1], sys.argv[2:]
    # En Windows CreateProcess busca antes en System32 y da con el bash de WSL.
    orden[0] = shutil.which(orden[0]) or orden[0]
    p = subprocess.Popen(orden, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         start_new_session=POSIX)
    # Grupo propio: Ctrl-C o el kill de quien nos lanzo ya no llegan solos a la suite.
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda n, _: (senal(p, signal.SIGTERM), sys.exit(128 + n)))
    for linea in p.stdout:
        sys.stdout.buffer.write(linea)
        sys.stdout.buffer.flush()
        if not os.environ.get("MUT_ENTERA") and CANDIDATA.search(linea) and casa(linea, aserto):
            # TERM primero: la suite corre su trap y borra su temporal.
            senal(p, signal.SIGTERM)
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                pass
            if POSIX:
                senal(p, signal.SIGKILL)
            return 1
    rc = p.wait()
    return rc if rc >= 0 else 128 - rc


if __name__ == "__main__":
    sys.exit(main())
