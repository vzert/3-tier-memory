#!/usr/bin/env python3
"""ident.py --orig PLUGIN --new PLUGIN --mem DIR [--case C,...|all] [--plant] [--twice] [--warm] [...]

Oraculo de equivalencia: corre un script (o session-start.sh completo) del plugin ORIGINAL y del NUEVO sobre la
MISMA copia reiniciada de una memoria, y compara stdout, stderr, codigo de salida y TODO el arbol (proyecto
completo menos .git, HOME y TMPDIR): contenido, modo, enlaces y la lista de archivos que cada corrida reescribio.

  --orig PLUGIN   carpeta del plugin de referencia (la que tiene bin/), p.ej. una version de la cache
  --new PLUGIN    carpeta del plugin a comprobar
  --mem DIR       raiz de proyecto con memory/ dentro (lo que escribe mkfixture.py) o la propia memory/
  --case LISTA    casos separados por coma o `all` (ver --list). Defecto: all
  --plant         planta secretos falsos (ghp_, sk-ant-, JWT, AKIA, bloque privado, `password:` partido en 2
                  lineas, relleno para la edicion en sitio) y deja un hueco de escritura doble
  --warm          corre cada caso dos veces seguidas (la 2.a pasada es "en caliente": caches llenas)
  --twice         tras la pasada, cambia la memoria (secreto nuevo, edicion en sitio del mismo tamano con el mtime
                  restaurado, regla y pendiente nuevos) y corre otra vez. Prueba el camino "en caliente"
  --hoy FECHA     fecha de lo que ident genera (eventos, pendientes plantados). Defecto: hoy; fijala para repetir
  --events N      eventos sinteticos en .journal/pending/ para los casos que los usan (compact, session-start-eventos)
  --ignore GLOB   (repetible) archivo que el cambio declara nuevo y se deja fuera de la comparacion. Se listan
                  aparte, nunca en silencio. Lista de partida: CACHES_DECLARADAS
  --env K=V / --env-new K=V   variable para las dos variantes / solo para la nueva (p.ej. THREET_SCAN_CACHE=0)
  --no-writes     no comparar la lista de archivos reescritos (solo contenido)
  --cold-start    partir del PRIMER arranque (comandos sin instalar). Por defecto parte del estado estable:
                  un arranque del original ya hecho
  --keep          no borrar la carpeta de trabajo al salir (se imprime su ruta)
  --lock FILE     flock en FILE mientras corre cada caso

Carpeta de trabajo: THREET_BENCH_DIR, o un temporal propio. Sale 0 si todos los casos son IDENTICOS.
La memoria de --mem NO se toca: se copia una vez como estado inicial y de ahi se restaura antes de cada variante.
"""
import argparse
import datetime
import difflib
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import benchlib as bl  # noqa: E402

CACHES_DECLARADAS = bl.CACHES_DECLARADAS      # lo unico que se ignora; cualquier otro archivo nuevo es una diferencia
SETTLE = 2.3          # s: una cache por mtime/ctime no guarda archivos tocados hace menos de 2 s ("racy")
MAX_CONTENIDO = 64 * 1024


def log(*a):
    print(*a, flush=True)


# ------------------------------------------------------------------ estado inicial
LIMPIA_NUEVO, LIMPIA_EN_SITIO = "9999-12-31-limpia-a.md", "9999-12-31-limpia-b.md"


def plantar(mem, hoy):
    planta = bl.planta_secretos()
    ses = sorted(f for f in os.listdir(mem + "/sessions") if f.endswith(".md"))
    objetivos = [mem + "/sessions/" + f for f in ses[:6]]
    objetivos.append(mem + "/_pendientes.md")
    tops = sorted(f for f in os.listdir(mem + "/learnings") if f.endswith(".md"))
    if tops:
        objetivos.append(mem + "/learnings/" + tops[0])
    for k, ob in enumerate(objetivos):
        bl.append_text(ob, "\n" + "\n".join(planta[k % len(planta):] + planta[:k % len(planta)]) + "\n")
    # Dos fichas LIMPIAS y propias: `mutar` mete ahi los secretos. Una ficha con hallazgos nunca entra en la cache
    # de scan-secrets, asi que editar una de las de arriba no probaria la cache.
    for f in (LIMPIA_NUEVO, LIMPIA_EN_SITIO):
        bl.append_text(mem + "/sessions/" + f, "---\ntype: session\n---\n# Ficha limpia\n\nnota-relleno: "
                       + bl.RELLENO_EN_SITIO + "\n")
    # hueco de escritura doble: un pendiente con id inventado y otro sin id
    bl.append_text(mem + "/_pendientes.md",
                   "\n- [ ] Pendiente con id inventado — _creado: %s_ — _id: p-0000000zz0_\n- [ ] Otro sin id\n" % hoy)


def mutar(mem, plant, hoy):
    """Cambio entre pasadas. Igual para las dos variantes."""
    ses = sorted(f for f in os.listdir(mem + "/sessions") if f.endswith(".md"))
    bl.append_text(mem + "/sessions/" + ses[0], "\n## Contexto\nTexto nuevo de la ficha para la segunda pasada con palabras distintas.\n")
    tops = sorted(f for f in os.listdir(mem + "/learnings") if f.endswith(".md"))
    if tops:
        bl.append_text(mem + "/learnings/" + tops[0],
                       "\n999. **Regla nueva de prueba** — una regla agregada entre pasadas <!-- disparadores: frases=otra frase de prueba; cmd=git status -->\n")
    bl.append_text(mem + "/_pendientes.md", "\n- [ ] Pendiente nuevo entre pasadas — _creado: %s_ — _id: p-0123456789_\n" % hoy)
    if plant:
        bl.append_text(mem + "/sessions/" + LIMPIA_NUEVO, "\nTOKEN nuevo: ghp_" + "Zz9Yy8Xx7Ww6Vv5Uu4Tt3Ss2Rr1Qq0Pp9Oo8\n")
        # secreto en sitio: mismo tamano, mismo inodo, mtime restaurado (`touch -r`). Solo ctime delata el cambio.
        p = mem + "/sessions/" + LIMPIA_EN_SITIO
        st = os.stat(p)
        with open(p, "rb") as fh:
            b = fh.read()
        b2 = b.replace(bl.RELLENO_EN_SITIO.encode(), bl.TOKEN_EN_SITIO.encode(), 1)
        if len(b2) != len(b) or b2 == b:
            sys.exit("ident: el secreto en sitio no se planto; la prueba de la cache no valdria")
        with open(p, "r+b") as fh:
            fh.write(b2)
        os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))


# ------------------------------------------------------------------ una variante
class Entorno(object):
    def __init__(self, base, proj_src, args, orig):
        self.B = base
        self.proj = base + "/proj"
        self.home = base + "/home"
        self.tmp = base + "/tmp"
        self.pri_proj = base + "/pristine/proj"
        self.pri_home = base + "/pristine/home"
        self.args = args
        self.mem = self.proj + "/memory"
        bl.copy_tree(proj_src, self.pri_proj)
        os.makedirs(bl.state_dir(self.pri_home, self.proj), exist_ok=True)
        pmem = self.pri_proj + "/memory"
        if args.plant:
            plantar(pmem, args.hoy)
        # sella la linea base con el compactador ORIGINAL para que lo plantado no cuente como deriva
        env = bl.clean_env(self.pri_home, orig, self.pri_proj, base + "/tmp-sello")
        os.makedirs(base + "/tmp-sello", exist_ok=True)
        jc = os.path.join(orig, "bin", "journal-compact.py")
        if os.path.exists(jc):
            bl.run_proc([sys.executable, jc, "--memory-dir", pmem, "--reseal"], env, self.pri_proj)
        if not args.cold_start:
            # estado estable: un arranque del ORIGINAL ya hecho (comandos instalados, puente escrito), como en una
            # sesion normal. Se hace en la ruta de trabajo (las rutas salen en los avisos) y se guarda como inicial.
            self.restaurar()
            e = bl.clean_env(self.home, orig, self.proj, self.tmp)
            bl.run_proc(bl.case_argv("session-start", orig, self.mem), e, self.proj, bl.session_payload(self.proj, self.home))
            bl.copy_tree(self.proj, self.pri_proj)
            bl.copy_tree(self.home, self.pri_home)

    def restaurar(self):
        bl.copy_tree(self.pri_proj, self.proj)
        bl.copy_tree(self.pri_home, self.home)
        bl.copy_tree(self.B + "/vacio", self.tmp)
        os.makedirs(bl.state_dir(self.home, self.proj), exist_ok=True)

    def roots(self):
        return [self.proj, self.home, self.tmp]

    def pristino(self, path):
        for raiz, pri in ((self.proj, self.pri_proj), (self.home, self.pri_home)):
            if path.startswith(raiz + os.sep):
                return pri + path[len(raiz):]
        return None


def pasos(args):
    p = ["run"]
    if args.warm:
        p.append("run")
    if args.twice:
        p += ["mutate", "run"]
    return p


def correr_variante(env, tag, plugin, case, args, ignore, extra_env):
    tipo, script, cargs, ev_def, fuente = bl.CASES[case]
    env.restaurar()
    n_ev = (args.events if args.events is not None else ev_def) if ev_def else 0
    if n_ev:
        bl.gen_events(env.mem, n_ev, seed=7, hoy=args.hoy)
    if args.warm or args.twice:
        time.sleep(SETTLE)           # que ningun archivo sea "racy" para la cache en la 1.a pasada
    norm = [plugin.encode(), os.path.realpath(plugin).encode()]
    e = bl.clean_env(env.home, plugin, env.proj, env.tmp, extra_env)
    argv = bl.case_argv(case, plugin, env.mem)
    stdin = bl.session_payload(env.proj, env.home, fuente) if tipo == "hook" else b""
    bl.preparar_hook(env.home, env.proj, fuente)
    dig0, ign, st0 = bl.tree_digest(env.roots(), ignore, with_stat=True)
    res = {"steps": [], "ign": list(ign), "ini": dig0}
    prev_dig, prev_st = dig0, st0
    for k, paso in enumerate(pasos(args)):
        if paso == "mutate":
            mutar(env.mem, args.plant, args.hoy)
            bl.mutar_extra(env.mem, fuente)
            time.sleep(SETTLE)       # lo recien tocado ni se busca en la cache: sin esperar, una cache rota pasaria
            dig, ign, st = bl.tree_digest(env.roots(), ignore, with_stat=True)
            prev_dig, prev_st = dig, st
            continue
        ms, cpu, rc, out, err = bl.run_proc(argv, e, env.proj, stdin)
        for n in norm:
            out, err = out.replace(n, b"<PLUGIN>"), err.replace(n, b"<PLUGIN>")
        dig, ign, st = bl.tree_digest(env.roots(), ignore, with_stat=True)
        cambiados = {}
        if tag == "orig":     # contenido de lo que la corrida cambio, para poder mostrar el diff si la nueva difiere
            for pth, h in dig.items():
                if prev_dig.get(pth) != h and not pth.endswith("/") and not h.startswith(("link:", "err:")):
                    try:
                        if os.path.getsize(pth) <= MAX_CONTENIDO:
                            with open(pth, "rb") as fh:
                                cambiados[pth] = fh.read()
                    except OSError:
                        pass
        res["steps"].append({"paso": paso, "rc": rc, "out": out, "err": err, "ms": ms, "cpu": cpu, "dig": dig,
                             "written": bl.written_files(prev_st, st), "cambiados": cambiados})
        res["ign"] = sorted(set(res["ign"]) | set(ign))
        prev_dig, prev_st = dig, st
    return res


# ------------------------------------------------------------------ comparacion
def difftxt(a, b, n=14):
    la = a.decode("utf-8", "replace").splitlines()
    lb = b.decode("utf-8", "replace").splitlines()
    d = list(difflib.unified_diff(la, lb, "orig", "new", lineterm="", n=1))
    return [x[:200] for x in d[:n]]


def contenido_orig(env, orig_res, k, path):
    for j in range(k, -1, -1):
        if path in orig_res["steps"][j]["cambiados"]:
            return orig_res["steps"][j]["cambiados"][path]
    pri = env.pristino(path)
    if pri and os.path.isfile(pri):
        with open(pri, "rb") as fh:
            return fh.read()
    return None


def comparar(env, o, n, args):
    """Lista de lineas de diferencia (vacia = identico)."""
    notas = []
    if len(o["steps"]) != len(n["steps"]):
        return ["numero de pasos distinto"]
    for k, (so, sn) in enumerate(zip(o["steps"], n["steps"])):
        et = "paso %d (%s)" % (k + 1, so["paso"])
        if so["rc"] != sn["rc"]:
            notas.append("%s: codigo de salida orig=%s nuevo=%s" % (et, so["rc"], sn["rc"]))
        for nombre in ("out", "err"):
            if so[nombre] != sn[nombre]:
                notas.append("%s: %s difiere (orig %d B, nuevo %d B)" % (et, "stdout" if nombre == "out" else "stderr", len(so[nombre]), len(sn[nombre])))
                notas += ["    " + x for x in difftxt(so[nombre], sn[nombre])]
        dif = bl.diff_digest(so["dig"], sn["dig"])
        if dif:
            notas.append("%s: %d archivos distintos en el arbol" % (et, len(dif)))
            for pth in dif[:8]:
                rel = pth.replace(env.B + "/", "")
                a, b = so["dig"].get(pth), sn["dig"].get(pth)
                estado = "solo en orig" if b is None else ("solo en nuevo" if a is None else "contenido o modo distinto")
                notas.append("    %s  [%s]" % (rel, estado))
                if a and b and not pth.endswith("/"):
                    ca = contenido_orig(env, o, k, pth)
                    try:
                        with open(pth, "rb") as fh:
                            cb = fh.read(MAX_CONTENIDO + 1)
                    except OSError:
                        cb = None
                    if ca is not None and cb is not None and len(cb) <= MAX_CONTENIDO:
                        notas += ["      " + x for x in difftxt(ca, cb, 10)]
        if not args.no_writes and so["written"] != sn["written"]:
            wo, wn = set(so["written"]), set(sn["written"])
            notas.append("%s: archivos reescritos distintos: solo orig %s; solo nuevo %s" % (
                et, sorted(x.replace(env.B + "/", "") for x in wo - wn)[:5], sorted(x.replace(env.B + "/", "") for x in wn - wo)[:5]))
    return notas


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--orig")
    ap.add_argument("--new")
    ap.add_argument("--mem")
    ap.add_argument("--case", default="all")
    ap.add_argument("--plant", action="store_true")
    ap.add_argument("--twice", action="store_true")
    ap.add_argument("--warm", action="store_true")
    ap.add_argument("--events", type=int, default=None)
    ap.add_argument("--ignore", action="append", default=[])
    ap.add_argument("--env", action="append", default=[])
    ap.add_argument("--env-new", action="append", default=[])
    ap.add_argument("--no-writes", action="store_true")
    ap.add_argument("--hoy", default=datetime.date.today().isoformat(), help="fecha de los datos que genera ident (AAAA-MM-DD); fijala para repetir")
    ap.add_argument("--cold-start", action="store_true", help="no hacer el arranque previo: parte del primer arranque (comandos sin instalar)")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--lock")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()
    if args.list:
        for c in bl.CASE_ORDER:
            t, s, a, ev, src = bl.CASES[c]
            print("%-24s %s %s %s%s" % (c, s, " ".join(a), "(eventos %d)" % ev if ev else "", " fuente=" + (src if isinstance(src, str) else src.get("ev", "?")) if src else ""))
        return 0
    if not (args.orig and args.new and args.mem):
        ap.error("--orig, --new y --mem son obligatorios")
    orig, new = bl.check_plugin(args.orig), bl.check_plugin(args.new)
    root, _mem = bl.find_project_root(args.mem)
    casos = bl.CASE_ORDER if args.case == "all" else args.case.split(",")
    for c in casos:
        if c not in bl.CASES:
            raise SystemExit("caso desconocido: %s (ver --list)" % c)
    ignore = tuple(CACHES_DECLARADAS) + tuple(args.ignore)
    env_both = dict(x.split("=", 1) for x in args.env)
    env_new = dict(env_both, **dict(x.split("=", 1) for x in args.env_new))
    base = os.path.join(bl.bench_dir(args.keep), "ident")
    os.makedirs(base + "/vacio", exist_ok=True)
    ent = Entorno(base, root, args, orig)
    lk = bl.Candado(args.lock)
    malos = 0
    for caso in casos:
        lk.tomar()
        try:
            o = correr_variante(ent, "orig", orig, caso, args, ignore, env_both)
            n = correr_variante(ent, "new", new, caso, args, ignore, env_new)
        finally:
            lk.soltar()
        notas = comparar(ent, o, n, args)
        so = o["steps"][0]
        nfiles = len([k for k in n["steps"][-1]["dig"] if not k.endswith("/")])
        t_o = " ".join("%.0f" % s["ms"] for s in o["steps"])
        t_n = " ".join("%.0f" % s["ms"] for s in n["steps"])
        ign_n = sorted(set(os.path.basename(x) for x in n["ign"]))
        log("%s %-24s pasos=%d rc=%s stdout=%dB stderr=%dB arbol=%d archivos  ms orig [%s] nuevo [%s]%s" % (
            "IDENTICO" if not notas else "DIFIERE ", caso, len(o["steps"]), so["rc"], len(so["out"]), len(so["err"]), nfiles, t_o, t_n,
            ("  caches ignoradas (nuevo): " + ",".join(ign_n)) if ign_n else ""))
        if o["ign"]:
            log("    AVISO: la variante ORIGINAL tiene archivos que coinciden con --ignore: %s" % sorted(set(os.path.basename(x) for x in o["ign"])))
        for x in notas:
            log("   ", x)
        malos += 1 if notas else 0
    log("RESULTADO: %d caso(s), %d distintos" % (len(casos), malos))
    if args.keep:
        log("carpeta de trabajo conservada: " + base)
    return 1 if malos else 0


if __name__ == "__main__":
    sys.exit(main())
