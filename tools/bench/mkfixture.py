#!/usr/bin/env python3
"""mkfixture.py SIZE OUT [--seed N] [--hoy AAAA-MM-DD] [--events N] [--plugin DIR] [--no-git] [--force]

Genera una memoria SINTETICA y determinista (misma semilla, mismos bytes) con la forma de una memoria real de
tamano S, M, L o XL. Todo el texto sale de listas de palabras inventadas: no hay datos de nadie. Las memorias
reales son privadas y este repo es publico; sin este generador nadie podria repetir las mediciones.

Reproduce lo que hace lenta cada pieza del arranque:
  - mensuales (pendientes/AAAA-MM.md) con filas largas y acentos          -> _colkey / monthly_rows del compactador
  - decenas de miles de lineas .md, parte con caracteres no ASCII         -> scan-secrets
  - _learnings.md con un Quick Reference de cientos de lineas (y en XL    -> regla_reescribible / learnings-migracion
    cientos de filas de Topic Files y una seccion de archivo de 400 KB)
  - .journal/applied/AAAA-MM/ con miles de archivos                       -> recorridos de arbol, copias
  - eventos pendientes opcionales (--events N)                            -> journal-compact

OUT queda como RAIZ DE PROYECTO: OUT/memory/... (y OUT/.git si hay git). Pasa OUT a `--mem` de ident.py y de
hooks_paired.py. Las fechas del contenido son relativas a --hoy (defecto: hoy; pasa una fecha para congelarlas). Las fechas de los archivos (mtime) siguen la fecha del documento, como en una memoria con historia:
una cache por mtime ve archivos viejos. Los tamanos son parametros (--list los muestra), no una copia de nadie.
"""
import argparse
import datetime
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import benchlib  # noqa: E402

# n de archivos y lineas por carpeta, filas de mensuales, pendientes abiertos, Quick Reference, eventos aplicados.
# Calibrado contra las cifras medidas de cuatro memorias reales (ver README): lineas .md, filas, archivos.
SIZES = {
    "S": dict(sessions=4, s_lines=(45, 65), topics=3, rules=(6, 10), rule_len=(110, 300), plans=2, p_lines=(25, 40),
              research=1, r_lines=(25, 40), ref=0, ref_lines=(0, 0), months=1, rows=10, row_len=(120, 360),
              open=10, open_len=(110, 280), qr=12, qr_len=(90, 220), topic_rows=0, topic_len=(40, 80), archive_lines=0, archive_len=(0, 0),
              applied=0, extra_h=0, line_len=(40, 140)),
    "M": dict(sessions=256, s_lines=(40, 160), topics=3, rules=(10, 60), rule_len=(150, 520), plans=25, p_lines=(60, 120),
              research=51, r_lines=(40, 100), ref=0, ref_lines=(0, 0), months=11, rows=550, row_len=(200, 520),
              open=197, open_len=(160, 420), qr=168, qr_len=(60, 220), topic_rows=0, topic_len=(40, 80), archive_lines=0, archive_len=(0, 0),
              applied=2400, extra_h=0, line_len=(45, 160)),
    "L": dict(sessions=940, s_lines=(40, 165), topics=61, rules=(6, 26), rule_len=(150, 520), plans=46, p_lines=(60, 120),
              research=110, r_lines=(40, 100), ref=0, ref_lines=(0, 0), months=7, rows=1650, row_len=(340, 800),
              open=421, open_len=(240, 540), qr=150, qr_len=(150, 460), topic_rows=0, topic_len=(40, 80), archive_lines=0, archive_len=(0, 0),
              applied=9700, extra_h=0, line_len=(58, 190)),
    "XL": dict(sessions=503, s_lines=(40, 135), topics=554, rules=(3, 14), rule_len=(150, 520), plans=217, p_lines=(80, 160),
               research=232, r_lines=(60, 140), ref=60, ref_lines=(50, 120), months=10, rows=900, row_len=(10, 320),
               open=53, open_len=(100, 260), qr=220, qr_len=(130, 460), topic_rows=500, topic_len=(340, 800), archive_lines=44, archive_len=(150, 420),
               applied=2700, extra_h=2, line_len=(30, 115)),
}

ACENTO = ("sincronización validación migración configuración versión sesión número método teléfono envío catálogo módulo categoría "
          "región descripción conciliación exportación importación cálculo señal después también según más aquí está rápido máximo "
          "mínimo índice análisis página línea atención excepción operación ejecución producción comparación paginación facturación "
          "almacén canción corrección función revisión decisión instalación").split()
PLANO = ("inventario bodega pedido factura reporte cola tablero registro proveedor cliente lote etiqueta tarea permiso archivo "
         "carpeta servicio cache tabla columna fila indice consulta respuesta limite contador plantilla script prueba error aviso "
         "token clave secreto password task-queue desk-lamp horario ruta estado turno informe balance ticket usuario tienda").split()
VERBO = ("revisar medir validar guardar comparar normalizar reintentar limpiar migrar exportar importar calcular registrar ordenar "
         "filtrar agrupar cerrar abrir publicar retirar duplicar fusionar separar contar leer escribir probar").split()
ADJ = ("viejo nuevo lento rapido vacio repetido parcial completo estable roto pendiente activo propio ajeno largo corto").split()
ADV = ("siempre nunca antes despues a veces de inmediato sin cambios en lote por separado").split()
EXT = ("py sh md json").split()
PRIOS = ("Alta", "Media", "Baja")
MESES = ("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre").split()
HEX = "0123456789abcdef"


class Gen(object):
    def __init__(self, size, seed, hoy):
        self.size = size
        self.p = SIZES[size]
        self.rnd = random.Random("mkfixture:%s:%d" % (size, seed))
        self.hoy = hoy
        self.used_ids = set()

    # ---- texto
    def w(self, acc=0.19):
        r = self.rnd
        return r.choice(ACENTO) if r.random() < acc else r.choice(PLANO)

    def hexs(self, n):
        return "".join(self.rnd.choice(HEX) for _ in range(n))

    def pid(self):
        while True:
            x = "p-" + self.hexs(10)
            if x not in self.used_ids:
                self.used_ids.add(x)
                return x

    def uuid(self):
        h = self.hexs(32)
        return "%s-%s-4%s-8%s-%s" % (h[:8], h[8:12], h[13:16], h[17:20], h[20:32])

    def sentence(self):
        r = self.rnd
        t = r.randint(0, 7)
        if t == 0:
            s = "%s el %s de %s antes de %s la %s" % (r.choice(VERBO), self.w(), self.w(), r.choice(VERBO), self.w())
        elif t == 1:
            s = "el %s %s no coincide con el %s: %s %s y %s el %s" % (self.w(), r.choice(ADJ), self.w(), r.choice(VERBO), self.w(), r.choice(VERBO), self.w())
        elif t == 2:
            s = "si el %s supera %d %s, %s %s %s" % (self.w(), r.randint(2, 900), self.w(), r.choice(VERBO), self.w(), r.choice(ADV))
        elif t == 3:
            s = "`src/%s/%s.%s` %s %s cuando el %s esta %s (medido %d ms)" % (r.choice(PLANO), r.choice(PLANO), r.choice(EXT), r.choice(VERBO),
                                                                             self.w(), self.w(), r.choice(ADJ), r.randint(3, 4000))
        elif t == 4:
            s = "%s %s %s en %d de %d casos (commit %s)" % (r.choice(VERBO).capitalize(), self.w(), r.choice(ADJ), r.randint(1, 60), r.randint(60, 400), self.hexs(7))
        elif t == 5:
            s = "la %s %s depende del %s %s; %s %s" % (self.w(), r.choice(ADJ), self.w(), r.choice(ADJ), r.choice(VERBO), self.w())
        elif t == 6:
            s = "%s el %s %s y %s %s (ver `%s_%s.%s`)" % (r.choice(VERBO), self.w(), r.choice(ADV), r.choice(VERBO), self.w(), r.choice(PLANO), r.choice(PLANO), r.choice(EXT))
        else:
            s = "%s %s: %s el %s %s tras %d %s" % (self.w().capitalize(), r.choice(ADJ), r.choice(VERBO), self.w(), r.choice(ADV), r.randint(2, 30), self.w())
        return s

    def text(self, lo, hi):
        """Frase(s) de entre lo y hi bytes (aprox)."""
        n = self.rnd.randint(lo, hi)
        out = self.sentence()
        while len(out.encode("utf-8")) < n:
            out += (". " if self.rnd.random() < 0.7 else "; ") + self.sentence()
        return out[0].upper() + out[1:]

    def title(self):
        return " ".join([self.w(0.3), self.rnd.choice(ADJ), self.w(0.2)])

    def slug(self, k=3):
        from_ = [self.rnd.choice(PLANO) for _ in range(k)]
        return "-".join(from_).replace("_", "-")

    def date_back(self, dias):
        return self.hoy - datetime.timedelta(days=dias)

    # ---- bloques
    def body(self, nlines, avg=(40, 140)):
        """Lineas de una ficha o plan: cabeceras, vinetas y parrafos."""
        out = []
        r = self.rnd
        secciones = ["Contexto", "Cambios realizados", "Bugs fixed", "Decisiones", "Verificacion", "Pendientes"]
        i = 0
        while len(out) < nlines:
            out.append("## " + secciones[i % len(secciones)])
            out.append("")
            i += 1
            for _ in range(r.randint(3, 9)):
                if len(out) >= nlines:
                    break
                k = r.random()
                if k < 0.62:
                    out.append("- " + self.text(*avg))
                elif k < 0.80:
                    out.append(self.text(*avg))
                elif k < 0.86:
                    out.append("- `%s %s` _verificado: pass=%d fail=0_" % (r.choice(VERBO), self.w(0), r.randint(3, 300)))
                elif k < 0.90:
                    out.append("- id %s en `%s`, sesion %s" % (self.pid(), self.w(0), self.uuid()))
                else:
                    out.append("")
            out.append("")
        return out[:nlines]


def put(path, text, when=None):
    benchlib.write_text(path, text)
    if when is not None:
        ts = when.timestamp() if isinstance(when, datetime.datetime) else when
        os.utime(path, (ts, ts))


def noon(d):
    return datetime.datetime(d.year, d.month, d.day, 12, 0, 0, tzinfo=datetime.timezone.utc)


def build(size, out, seed, hoy, events):
    g = Gen(size, seed, hoy)
    p = g.p
    r = g.rnd
    mem = os.path.join(out, "memory")
    os.makedirs(mem)
    dias_base = noon(g.date_back(3))
    iso = lambda d: d.isoformat()      # noqa: E731

    # ---- fichas (sessions/)
    sess = []
    span = 235
    for k in range(p["sessions"]):
        d = g.date_back(int(span * (p["sessions"] - 1 - k) / max(1, p["sessions"] - 1)) + 1)
        slug = "%s-%s" % (iso(d), g.slug(3))
        while any(s[1] == slug for s in sess):
            slug += "-" + g.hexs(2)
        sess.append((d, slug))
    for d, slug in sess:
        n = r.randint(*p["s_lines"])
        st = r.choice(["completed", "completed", "completed-with-pendientes"])
        head = ["---", "type: session", "date: " + iso(d), "status: " + st, "importance: %d" % r.randint(3, 8), "session_id: " + g.uuid(), "---",
                "# " + g.text(40, 90), ""]
        put(os.path.join(mem, "sessions", slug + ".md"), "\n".join(head + g.body(max(1, n - len(head)), p["line_len"])) + "\n", noon(d))

    # ---- learnings por tema
    topics = []
    for k in range(p["topics"]):
        slug = "tema-%03d-%s" % (k + 1, g.slug(2))
        topics.append((slug, g.title(), r.randint(*p["rules"])))
    # el primero del M y L es el grande, como en una memoria con un tema dominante
    if p["topics"] >= 3 and size in ("M", "L"):
        topics[0] = (topics[0][0], topics[0][1], max(topics[0][2], p["rules"][1] * (3 if size == "M" else 2)))
    for slug, titulo, nr in topics:
        d0 = g.date_back(r.randint(10, 200))
        lines = ["---", "type: learnings", "topic: " + slug, "created: " + iso(d0), "updated: " + iso(g.date_back(r.randint(0, 9))), "status: active",
                 "importance: %d" % r.randint(3, 9), "last_verified: " + iso(d0), "---", "# " + titulo.capitalize(), "", "## Rules"]
        for n in range(1, nr + 1):
            t = "%d. **%s** — %s" % (n, g.text(30, 80).rstrip("."), g.text(*p["rule_len"]))
            if r.random() < 0.25:
                t += " <!-- disparadores: frases=%s %s; cmd=%s -->" % (g.w(0), g.w(0), r.choice(VERBO))
            lines.append(t)
        lines += ["", "## Related", "- [[_learnings|Learnings Index]]"]
        put(os.path.join(mem, "learnings", slug + ".md"), "\n".join(lines) + "\n", noon(g.date_back(r.randint(1, 20))))

    # ---- _learnings.md
    L = ["---", "type: index", "created: " + iso(g.date_back(230)), "updated: " + iso(g.date_back(1)), "status: active", "---", "# Learnings Index", "",
         "Consult BEFORE making changes. Each file contains verified rules from past mistakes.", "", "## Topic Files", "",
         "| Topic | File | When to consult |", "|---|---|---|"]
    nrows = max(p["topic_rows"], len(topics))
    for k in range(nrows):
        if k < len(topics):
            s, t, _n = topics[k]
            L.append("| %s | [[learnings/%s]] | %s |" % (t.capitalize(), s, g.text(*p["topic_len"])))
        else:
            L.append("| %s | [[learnings/%s]] | %s |" % (g.title().capitalize(), "tema-extra-%04d" % k, g.text(*p["topic_len"]).replace("|", "/")))
    L += ["", "## Quick Reference — Most Critical Rules", ""]
    for q in range(1, p["qr"] + 1):
        t = "%d. **%s** — %s" % (q, g.text(25, 70).rstrip("."), g.text(*p["qr_len"]))
        if q <= p["qr"] * 0.8 and topics:
            s, _t, nr = topics[(q - 1) % len(topics)]
            t += " <!-- regla: %s#%d -->" % (s, 1 + (q - 1) // len(topics) % nr)
        L.append(t)
    L += ["", "## Related", "- [[_session-index|Session Index]]", "- [[_pendientes|Pendientes]]", ""]
    for h in range(p["extra_h"]):
        L += ["## Seccion de apoyo %d (%s)" % (h + 1, iso(g.date_back(40 + h))), ""]
        L += ["- " + g.text(120, 400) for _ in range(12)] + [""]
    if p["archive_lines"]:
        L += ["## Archive — eventos historicos movidos del Quick Reference", ""]
        L += ["- %s" % g.text(*p["archive_len"]) for _ in range(p["archive_lines"])]
    put(os.path.join(mem, "_learnings.md"), "\n".join(L) + "\n", noon(g.date_back(1)))

    # ---- plans / research / reference
    plans = []
    for k in range(p["plans"]):
        d = g.date_back(r.randint(2, 220))
        slug = "plan-%s-%d" % (g.slug(2), k)
        st = r.choice(["completed", "completed", "completed", "active", "draft"])
        ses = sess[r.randrange(len(sess))][1]
        head = ["---", "type: plan", "slug: " + slug, "title: " + g.text(30, 80), "status: " + st, "created: " + iso(d), 'sesion: "[[sessions/%s]]"' % ses, "---",
                "# " + g.text(40, 90), ""]
        n = r.randint(*p["p_lines"])
        put(os.path.join(mem, "plans", slug + ".md"), "\n".join(head + g.body(max(1, n - len(head)), p["line_len"])) + "\n", noon(d))
        plans.append((slug, st, d, ses, head[3][7:]))
    res = []
    for k in range(p["research"]):
        d = g.date_back(r.randint(2, 220))
        slug = "inv-%s-%d" % (g.slug(2), k)
        head = ["---", "type: research", "date: " + iso(d), "status: " + r.choice(["completed", "active"]), "---", "# " + g.text(40, 90), ""]
        n = r.randint(*p["r_lines"])
        put(os.path.join(mem, "research", slug + ".md"), "\n".join(head + g.body(max(1, n - len(head)), p["line_len"])) + "\n", noon(d))
        res.append((slug, d))
    for k in range(p["ref"]):
        d = g.date_back(r.randint(2, 220))
        slug = "ref-%s-%d" % (g.slug(2), k)
        head = ["---", "type: reference", "date: " + iso(d), "---", "# " + g.text(40, 90), ""]
        n = r.randint(*p["ref_lines"])
        put(os.path.join(mem, "reference", slug + ".md"), "\n".join(head + g.body(max(1, n - len(head)), p["line_len"])) + "\n", noon(d))

    # ---- indices
    hdr = lambda tipo: ["---", "type: index", "created: " + iso(g.date_back(230)), "updated: " + iso(g.date_back(1)), "status: active", "---"]   # noqa: E731
    S = hdr("s") + ["# Session Index", "", "**Status:** completada | con pendientes", "", "## Sessions", "",
                    "| Fecha | Sesion | Status | Resumen | Commit |", "|---|---|---|---|---|"]
    for d, slug in reversed(sess[-10:]):
        S.append("| %s | [[sessions/%s\\|%s]] | completada | %s | |" % (iso(d), slug, slug[11:], g.text(60, 160)))
    put(os.path.join(mem, "_session-index.md"), "\n".join(S) + "\n", noon(g.date_back(1)))
    P = hdr("p") + ["# Plans Index", "", "Registro de planes ejecutados y en progreso.", "", "## Plans", "",
                    "| Plan | Status | Fecha | Sesion | Pendientes | Learnings |", "|---|---|---|---|---|---|"]
    for slug, st, d, ses, title in sorted(plans, key=lambda x: x[2], reverse=True)[:12]:
        P.append("| [[plans/%s\\|%s]] | %s | %s | [[sessions/%s]] | | |" % (slug, title, st, iso(d), ses))
    put(os.path.join(mem, "_plans-index.md"), "\n".join(P) + "\n", noon(g.date_back(1)))
    R = hdr("r") + ["# Research Index", "", "Investigaciones y exploraciones.", "", "## Active Research", "",
                    "| Tema | Next step | Origen | Archivo |", "|---|---|---|---|"]
    for slug, d in res[:10]:
        R.append("| %s | %s | [[sessions/%s]] | [[research/%s]] |" % (g.text(40, 90), g.text(40, 100), sess[r.randrange(len(sess))][1], slug))
    put(os.path.join(mem, "_research-index.md"), "\n".join(R) + "\n", noon(g.date_back(1)))
    put(os.path.join(mem, "MEMORY.md"), "# Memoria del proyecto de prueba\n\n- [[_pendientes]]\n- [[_learnings]]\n- [[_session-index]]\n", noon(g.date_back(30)))

    # ---- pendientes: cada uno tiene su fila en el mensual del mes en que nacio (escritura doble); los cerrados
    # llevan fecha y sesion de cierre, los abiertos las dos celdas finales vacias.
    mes0 = hoy.year * 12 + hoy.month - 1
    meses = [mes0 - (p["months"] - 1) + k for k in range(p["months"])]
    filas = [[] for _ in meses]                         # por mes: (dia, texto, prio, origen, abierto, id)
    n_open = p["open"]
    n_closed = max(0, p["rows"] - n_open)
    abiertos = []
    for k in range(n_open + n_closed):
        km = min(len(meses) - 1, int(r.random() ** 0.7 * len(meses)))
        y, mo = divmod(meses[km], 12)
        mo += 1
        dia = r.randint(1, 27 if meses[km] != mes0 else max(1, hoy.day))
        abierto = k < n_open
        prio = r.choice(PRIOS)
        if abierto:
            prio = "Alta" if k < max(1, n_open // 10) else ("Media" if k < n_open * 0.5 else "Baja")
        ln = p["open_len"] if abierto else p["row_len"]
        texto = g.text(*ln).replace("|", "/").replace("\n", " ")
        ses = sess[r.randrange(len(sess))][1]
        pid = benchlib.pendiente_id(texto, "%04d-%02d-%02d" % (y, mo, dia), "[[sessions/%s]]" % ses)
        if pid in g.used_ids:                      # colision (casi imposible): texto distinto, id distinto
            texto += " (bis)"
            pid = benchlib.pendiente_id(texto, "%04d-%02d-%02d" % (y, mo, dia), "[[sessions/%s]]" % ses)
        g.used_ids.add(pid)
        spec = (dia, texto, prio, ses, abierto, pid)
        filas[km].append(spec)
        if abierto:
            abiertos.append((km, spec))
    for km, rows_m in enumerate(filas):
        y, mo = divmod(meses[km], 12)
        mo += 1
        nombre = "%04d-%02d" % (y, mo)
        rows_m.sort(key=lambda x: x[0])
        fm = ["---", "type: pendientes-archive", "month: " + nombre, "created: %s-01" % nombre, "---", "# Pendientes — %s %d" % (MESES[mo - 1].capitalize(), y), "",
              "| # | Pendiente | Prioridad | Creado | Origen | Resuelto | Sesion resolucion |", "|---|---|---|---|---|---|---|"]
        for k, (dia, texto, prio, ses, abierto, pid) in enumerate(rows_m, 1):
            creado = "%s-%02d" % (nombre, dia)
            celda = "%s _id: %s_" % (texto, pid)
            if abierto:
                fm.append("| %d | %s | %s | %s | [[sessions/%s]] | | |" % (k, celda, prio, creado, ses))
            elif r.random() < 0.9:
                res_d = "%s-%02d" % (nombre, min(28, dia + r.randint(0, 3)))
                fm.append("| %d | %s | %s | %s | [[sessions/%s]] | %s | [[sessions/%s]] — resolved — %s |" % (
                    k, celda, prio, creado, ses, res_d, ses, g.text(20, 60).replace("|", "/")))
            else:   # fila de 6 celdas, sin numero: la otra forma que el alineador acepta
                res_d = "%s-%02d" % (nombre, min(28, dia + r.randint(0, 3)))
                fm.append("| %s | %s | %s | [[sessions/%s]] | %s | [[sessions/%s]] — resolved |" % (celda, prio, creado, ses, res_d, ses))
        fm += ["", "## Related", "- [[_pendientes|Pendientes (aggregator)]]", "- [[_session-index]]"]
        put(os.path.join(mem, "pendientes", nombre + ".md"), "\n".join(fm) + "\n", noon(datetime.date(y, mo, 28)))
    for nm, ti in (("_resueltos", "Resueltos"), ("_caducados", "Caducados")):
        put(os.path.join(mem, "pendientes", nm + ".md"),
            "---\ntype: pendientes-archive\n---\n# Pendientes %s\n\n| # | Pendiente | Prioridad | Creado | Origen | Resuelto | Sesion resolucion |\n|---|---|---|---|---|---|---|\n" % ti,
            noon(g.date_back(20)))
    secciones = {"Alta": [], "Media": [], "Baja": []}
    for km, (dia, texto, prio, ses, _ab, pid) in abiertos:
        y, mo = divmod(meses[km], 12)
        tail = " — _origen: [[sessions/%s]]_ — _creado: %04d-%02d-%02d_ — _id: %s_" % (ses, y, mo + 1, dia, pid)
        k_rev = r.random()          # ventana de revision: con hora (2.123.0), solo fecha, o sin vencimiento
        if k_rev < 0.06:
            tail += " — _revisar: %s %02d:%02d_" % ((hoy + datetime.timedelta(days=r.randint(1, 30))).isoformat(), r.randint(8, 18), r.choice((0, 15, 30, 45)))
        elif k_rev < 0.10:
            tail += " — _revisar: %s_" % (hoy + datetime.timedelta(days=r.randint(1, 30))).isoformat()
        elif k_rev < 0.11:
            tail += " — _revisar: 9999-12-31_"
        if r.random() < 0.3 and len(abiertos) > 1:
            tail += " — _relacionado: %s_" % abiertos[r.randrange(len(abiertos))][1][5]
        secciones[prio].append("- [ ] %s%s" % (texto, tail))
    Pd = ["---", "type: index", "created: " + iso(g.date_back(230)), "updated: " + iso(g.date_back(1)), "status: active", "---", "# Pendientes", "",
          "Open action items. Check at session start.", ""]
    for prio in ("Alta", "Media", "Baja"):
        Pd += ["## %s prioridad" % prio, ""] + secciones[prio] + [""]
    Pd += ["## Como usar", "", "Cada pendiente lleva su id; el compactador lo mueve al mensual al cerrarse.", "", "## Related", "- [[_session-index]]", ""]
    put(os.path.join(mem, "_pendientes.md"), "\n".join(Pd), noon(g.date_back(1)))

    # ---- journal: applied/ con miles de archivos, .gitignore, pending/ y quarantine/ vacios
    jd = os.path.join(mem, ".journal")
    os.makedirs(os.path.join(jd, "pending"))
    os.makedirs(os.path.join(jd, "quarantine"))
    put(os.path.join(jd, ".gitignore"), "# Estado por copia de trabajo, no se versiona.\nfingerprints.json\nout-of-band.log\n.lock/\n.lock-steal/\napplied/\n", noon(g.date_back(100)))
    base_ts = int(noon(g.date_back(110)).timestamp()) * 10 ** 9
    for k in range(p["applied"]):
        ts = base_ts + k * (100 * 86400 * 10 ** 9 // max(1, p["applied"]))     # repartidos en ~100 dias
        dia = datetime.datetime.fromtimestamp(ts // 10 ** 9, datetime.timezone.utc)
        ym = "%04d-%02d" % (dia.year, dia.month)
        ev = {"v": 1, "type": "pendiente.add", "ts": ts, "session_id": g.uuid(), "agent_id": "bench@synthetic",
              "payload": {"id": g.pid(), "text": g.text(80, 200), "prioridad": r.choice(PRIOS), "origen": "[[sessions/%s]]" % sess[r.randrange(len(sess))][1],
                          "creado": iso(dia.date()), "revisar": "", "detalle": g.text(700, 1500)}}
        nom = "%d-%s-%d-0.json" % (ts, g.uuid(), 10000 + k)
        put(os.path.join(jd, "applied", ym, nom), json.dumps(ev, indent=1, ensure_ascii=False) + "\n", dia.timestamp())
    if events:
        benchlib.gen_events(mem, events, seed=seed, hoy=hoy.isoformat())
        evdir = os.path.join(jd, "pending")
        for f in os.listdir(evdir):
            os.utime(os.path.join(evdir, f), (noon(hoy).timestamp(), noon(hoy).timestamp()))
    return mem


def estadisticas(mem):
    nf = nmd = lineas = nbytes = noascii = 0
    for d, dirs, files in os.walk(mem):
        for f in files:
            nf += 1
            pth = os.path.join(d, f)
            nbytes += os.path.getsize(pth)
            if f.endswith(".md"):
                nmd += 1
                with open(pth, "rb") as fh:
                    for ln in fh:
                        lineas += 1
                        try:
                            ln.decode("ascii")
                        except UnicodeDecodeError:
                            noascii += 1
    return nf, nmd, lineas, noascii, nbytes


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("size", nargs="?", choices=sorted(SIZES), help="S, M, L o XL")
    ap.add_argument("out", nargs="?", help="carpeta de salida (raiz de proyecto); no debe existir o estar vacia")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--hoy", default=datetime.date.today().isoformat(), help="fecha 'de hoy' del documento. Todas las fechas son relativas a ella: congelala (AAAA-MM-DD) para que la salida sea repetible")
    ap.add_argument("--events", type=int, default=0, help="eventos sinteticos en .journal/pending/ (0 = ninguno)")
    ap.add_argument("--plugin", help="plugin cuyo journal-compact.py sella .journal/fingerprints.json (--reseal)")
    ap.add_argument("--no-git", action="store_true", help="no crear el repo git de la raiz")
    ap.add_argument("--force", action="store_true", help="aceptar una carpeta de salida que ya existe y esta vacia")
    ap.add_argument("--list", action="store_true", help="mostrar los parametros de cada tamano y salir")
    a = ap.parse_args()
    if a.list:
        for k in sorted(SIZES, key=lambda x: "SMLXL".index(x[0]) if x in ("S", "M", "L") else 3):
            print(k, json.dumps(SIZES[k], sort_keys=True))
        return 0
    if not a.size or not a.out:
        ap.error("faltan SIZE y OUT")
    out = os.path.abspath(a.out)
    if os.path.exists(out) and (os.listdir(out) if os.path.isdir(out) else True) and not a.force:
        raise SystemExit("OUT ya existe y no esta vacia: %s (no se sobreescribe; usa otra ruta)" % out)
    if os.path.isdir(out) and os.listdir(out):
        raise SystemExit("OUT no esta vacia: %s" % out)
    os.makedirs(out, exist_ok=True)
    hoy = datetime.date.fromisoformat(a.hoy)
    mem = build(a.size, out, a.seed, hoy, a.events)
    if a.plugin:
        plug = benchlib.check_plugin(a.plugin)
        h = tempfile.mkdtemp(prefix="threet-fx-home-")
        try:
            subprocess.run([sys.executable, os.path.join(plug, "bin", "journal-compact.py"), "--memory-dir", mem, "--reseal"],
                           env=benchlib.clean_env(h, plug, out, h), cwd=out, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        finally:
            shutil.rmtree(h, ignore_errors=True)
    if not a.no_git and shutil.which("git"):
        env = dict(os.environ, GIT_AUTHOR_NAME="bench", GIT_AUTHOR_EMAIL="bench@localhost", GIT_COMMITTER_NAME="bench",
                   GIT_COMMITTER_EMAIL="bench@localhost", GIT_AUTHOR_DATE="%sT12:00:00Z" % a.hoy, GIT_COMMITTER_DATE="%sT12:00:00Z" % a.hoy)
        for cmd in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "base"]):
            subprocess.run(["git", "-C", out] + cmd, check=True, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    nf, nmd, lineas, noascii, nbytes = estadisticas(mem)
    print("fixture %s en %s: %d archivos, %d .md, %d lineas .md (%.0f %% con no ASCII), %.1f MB" % (
        a.size, out, nf, nmd, lineas, 100.0 * noascii / max(1, lineas), nbytes / 1e6))
    return 0


if __name__ == "__main__":
    sys.exit(main())
