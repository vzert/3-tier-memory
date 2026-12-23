# sella-huellas: no (solo calcula rutas, no escribe)
"""Donde vive cada seccion de _learnings.md (plan-learnings-subindices, decision de Victor 2026-12-22).

Una memoria puede estar ENTERA (todo en memory/_learnings.md, como siempre) o PARTIDA por seccion:
    memory/_learnings.md                    entrada corta: punteros, secciones sueltas, ## Related
    memory/_learnings/quick-reference.md    ## Quick Reference, igual que antes
    memory/_learnings/topics.md             ## Topic Files, igual que antes
Cada sub-indice se detecta por separado: si existe su archivo, la seccion vive ahi; si no, en
_learnings.md. Asi una memoria a medio partir (o partida por una version futura que solo mueva una
seccion) se lee bien, y una memoria entera no cambia en nada.

Lo usan los lectores y escritores de bin/ (recall, rule-reinject, compactador, migracion, auditoria).
Los scripts de bash (rule-reinject-nudge, session-start, drift-gate) preguntan lo mismo con `[ -f ]`.
"""
import os
import sys

# UTF-8 en los dos flujos, como todo bin/ (test-utf8-streams): este modulo no imprime, pero tambien
# corre suelto (python3 learnings_layout.py) y el detector no distingue.
for _flujo in (sys.stdout, sys.stderr):
    if hasattr(_flujo, "reconfigure"):
        _flujo.reconfigure(encoding="utf-8")

ENTRADA = "_learnings.md"
SUBDIR = "_learnings"
QR = os.path.join(SUBDIR, "quick-reference.md")
TOPICS = os.path.join(SUBDIR, "topics.md")
# Rutas relativas a memory/ con "/" (las que se citan en el indice de recall y en los avisos).
QR_REL = SUBDIR + "/quick-reference.md"
TOPICS_REL = SUBDIR + "/topics.md"


def qr_partido(mem):
    return os.path.isfile(os.path.join(mem, QR))


def topics_partido(mem):
    return os.path.isfile(os.path.join(mem, TOPICS))


def partida(mem):
    """Cierto si alguna seccion vive ya en su sub-indice."""
    return qr_partido(mem) or topics_partido(mem)


def ruta_qr(mem):
    """Archivo donde vive el ## Quick Reference."""
    return os.path.join(mem, QR if qr_partido(mem) else ENTRADA)


def ruta_topics(mem):
    """Archivo donde vive la tabla ## Topic Files."""
    return os.path.join(mem, TOPICS if topics_partido(mem) else ENTRADA)


def rel_qr(mem):
    """La ruta del Quick Reference como la cita el indice de recall: memory/<...>."""
    return "memory/" + (QR_REL if qr_partido(mem) else ENTRADA)


def archivos(mem):
    """Los archivos de learnings de Tier 2 que existen: la entrada y los sub-indices presentes."""
    out = [ENTRADA] if os.path.isfile(os.path.join(mem, ENTRADA)) else []
    for rel, rel_slash in ((QR, QR_REL), (TOPICS, TOPICS_REL)):
        if os.path.isfile(os.path.join(mem, rel)):
            out.append(rel_slash)
    return out
