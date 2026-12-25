#!/usr/bin/env python3
"""hooks_paired.py --orig PLUGIN --new PLUGIN --mem DIR [--target LISTA] [--reps 15] [...]

Cronometraje INTERCALADO original/nuevo: en cada ronda corre el mismo objetivo en las dos variantes seguidas (y alterna
quien va primero), de modo que la carga de la maquina (otros agentes, 10-20 de load) afecta por igual a las dos. Solo
las cifras de una misma pasada intercalada se comparan entre si.

  --target LISTA   casos separados por coma (ver `ident.py --list`): session-start, scan-count, scan-dry, scan-apply,
                   compact, compact-quiet, compact-drift, migracion-aviso, repair-dualwrite, ... Defecto: session-start
  --script NAME    en vez de --target, un script suelto de bin/ (con --args "{MEM} --count"; {MEM} = memory/)
  --reps N         rondas medidas (defecto 15); --warmup N rondas previas sin medir (defecto 2)
  --cold           borra las cachés declaradas (benchlib.CACHES_DECLARADAS, o --cache GLOB) de la variante nueva antes
                   de cada pasada: mide el camino frio. Sin --cold se mide en caliente (estado estable, como produccion)
  --events N       eventos sinteticos por ronda en .journal/pending/ (solo casos compact*)
  --env K=V / --env-new K=V   variable para las dos variantes / solo la nueva (p.ej. THREET_SCAN_CACHE=0)
  --lock FILE      flock en FILE alrededor de cada par de pasadas (se suelta entre pares)
  --out FILE       agrega una linea JSON por objetivo y variante
Cada variante trabaja en su propia copia de --mem (la original NO se toca), partiendo de un arranque ya hecho
(comandos instalados). Mediana, p90, minimo y CPU (user+sys de los hijos) de cada una, y la razon nuevo/orig."""
import argparse
import datetime
import fnmatch
import json
import os
import shlex
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import benchlib as bl  # noqa: E402


class Variante(object):
    def __init__(self, tag, plugin, base, root, extra_env, hoy):
        self.tag, self.plugin, self.hoy = tag, plugin, hoy
        self.proj = base + "/" + tag + "/proj"
        self.home = base + "/" + tag + "/home"
        self.tmp = base + "/" + tag + "/tmp"
        self.mem = self.proj + "/memory"
        self.extra = extra_env
        bl.copy_tree(root, self.proj)
        os.makedirs(self.home, exist_ok=True)
        os.makedirs(self.tmp, exist_ok=True)
        os.makedirs(bl.state_dir(self.home, self.proj), exist_ok=True)
        self.env = bl.clean_env(self.home, plugin, self.proj, self.tmp, extra_env)
        # estado estable: un arranque con la propia variante (comandos instalados, puente escrito)
        bl.run_proc(bl.case_argv("session-start", plugin, self.mem), self.env, self.proj, bl.session_payload(self.proj, self.home))

    def limpiar_caches(self, globs):
        n = 0
        for raiz in (self.proj, self.home):
            for d, dirs, files in os.walk(raiz):
                dirs[:] = [x for x in dirs if x != ".git"]
                for f in files:
                    if any(fnmatch.fnmatch(f, g) for g in globs):
                        os.unlink(os.path.join(d, f))
                        n += 1
        return n

    def correr(self, caso, n_ev, ronda):
        tipo, script, cargs, ev_def, fuente = bl.CASES[caso]
        if (n_ev if n_ev is not None else ev_def):
            bl.gen_events(self.mem, n_ev if n_ev is not None else ev_def, seed=100 + ronda, hoy=self.hoy)
        stdin = bl.session_payload(self.proj, self.home, fuente) if tipo == "hook" else b""
        if tipo == "hook":
            bl.preparar_hook(self.home, self.proj, fuente)   # el mismo estado en cada ronda (p. ej. una entrega pendiente)
        ms, cpu, rc, out, err = bl.run_proc(bl.case_argv(caso, self.plugin, self.mem), self.env, self.proj, stdin)
        return ms, cpu, rc, len(out)


def resumen(v):
    return dict(n=len(v), med=statistics.median(v), p90=bl.pct(v, 90), min=min(v))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--orig", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--mem", required=True)
    ap.add_argument("--target", default="session-start")
    ap.add_argument("--script")
    ap.add_argument("--args", default="{MEM}")
    ap.add_argument("--reps", type=int, default=15)
    ap.add_argument("--warmup", type=int, default=2)
    ap.add_argument("--cold", action="store_true")
    ap.add_argument("--cache", action="append", default=[])
    ap.add_argument("--events", type=int, default=None)
    ap.add_argument("--env", action="append", default=[])
    ap.add_argument("--env-new", action="append", default=[])
    ap.add_argument("--lock")
    ap.add_argument("--out")
    ap.add_argument("--label", help="etiqueta de la memoria en la salida (defecto: nombre de la carpeta)")
    ap.add_argument("--hoy", default=datetime.date.today().isoformat(), help="fecha de los eventos que genera (AAAA-MM-DD)")
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    orig, new = bl.check_plugin(a.orig), bl.check_plugin(a.new)
    root, _mem = bl.find_project_root(a.mem)
    etiqueta = a.label or os.path.basename(root.rstrip("/"))
    if a.script:
        nombre = "script:" + a.script
        bl.CASES[nombre] = ("py", a.script, shlex.split(a.args), 0, None)
        objetivos = [nombre]
    else:
        objetivos = a.target.split(",")
        for t in objetivos:
            if t not in bl.CASES:
                raise SystemExit("objetivo desconocido: %s (ver ident.py --list)" % t)
    env_both = dict(x.split("=", 1) for x in a.env)
    env_new = dict(env_both, **dict(x.split("=", 1) for x in a.env_new))
    globs = tuple(a.cache) or bl.CACHES_DECLARADAS
    base = os.path.join(bl.bench_dir(a.keep), "paired")
    vo = Variante("orig", orig, base, root, env_both, a.hoy)
    vn = Variante("new", new, base, root, env_new, a.hoy)
    lk = bl.Candado(a.lock)
    print("%-24s %-6s %24s %24s %8s" % ("objetivo", "mem", "orig med/p90 ms (cpu)", "nuevo med/p90 ms (cpu)", "nuevo/orig"))
    for t in objetivos:
        W = {"orig": [], "new": []}
        C = {"orig": [], "new": []}
        rcs = {"orig": None, "new": None}
        for i in range(a.warmup + a.reps):
            orden = (vo, vn) if i % 2 == 0 else (vn, vo)
            lk.tomar()
            try:
                for v in orden:
                    if a.cold and v is vn:
                        vn.limpiar_caches(globs)
                    ms, cpu, rc, nb = v.correr(t, a.events, i)
                    rcs[v.tag] = rc
                    if i >= a.warmup:
                        W[v.tag].append(ms)
                        C[v.tag].append(cpu)
            finally:
                lk.soltar()
        so, sn = resumen(W["orig"]), resumen(W["new"])
        co, cn = statistics.median(C["orig"]), statistics.median(C["new"])
        print("%-24s %-6s %10.0f /%6.0f (%5.0f) %10.0f /%6.0f (%5.0f) %7.2fx%s" % (
            t, etiqueta, so["med"], so["p90"], co, sn["med"], sn["p90"], cn, sn["med"] / so["med"] if so["med"] else 0.0,
            "" if rcs["orig"] == rcs["new"] == 0 else "  rc orig=%s nuevo=%s" % (rcs["orig"], rcs["new"])), flush=True)
        if a.out:
            with open(a.out, "a", encoding="utf-8", newline="\n") as fh:
                for tag, s, c in (("orig", so, co), ("new", sn, cn)):
                    fh.write(json.dumps(dict(target=t, mem=etiqueta, variant=tag, n=s["n"], wall_med=round(s["med"], 1), wall_p90=round(s["p90"], 1),
                                             wall_min=round(s["min"], 1), cpu_med=round(c, 1), cold=a.cold)) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
