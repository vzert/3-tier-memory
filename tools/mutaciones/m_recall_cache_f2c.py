import io, sys
# F2c (2.129.0): cache incremental de build-recall-index.py. Cada mutacion rompe una pieza y su aserto
# de test-recall-cache.sh tiene que caer.
#
# Uso: m_recall_cache_f2c.py <fichero> <mutacion>
# Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF (regla 322).
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    # Clave del prototipo (tamano y mtime): la edicion en sitio con el mtime restaurado no se ve.
    "sin-ctime": [("    return [st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino]",
                   "    return [st.st_size, st.st_mtime_ns, 0, 0]")],
    "ficha-sin-clave": [("            if sig is not None and isinstance(ent, list) and len(ent) == 7 and ent[:4] == sig:",
                         "            if sig is not None and isinstance(ent, list) and len(ent) == 7:")],
    "topic-sin-clave": [('    if isinstance(ent, dict) and ent.get("sig") == sig:', "    if isinstance(ent, dict):")],
    # El memo sin la marca de regla: la misma frase como regla y como pendiente comparte resultado.
    "memo-sin-regla": [('    clave = ("1" if regla else "0") + texto', "    clave = texto")],
    # Firma sin el codigo: un learning_marks.py nuevo reutiliza lo que calculo el viejo.
    "firma-sin-codigo": [("                h.update(f.encode(\"utf-8\") + b\"\\0\" + fh.read())", "                pass")],
    "sin-memoria": [('        if d.get("v") == 1 and d.get("firma") == firma and d.get("mem") == memoria \\',
                     '        if d.get("v") == 1 and d.get("firma") == firma \\')],
    "sin-interruptor": [('    return os.environ.get("THREET_RECALL_CACHE", "").strip().lower() not in ("0", "off", "no", "false")',
                         "    return True")],
    "guarda-recientes": [("    return _AHORA - max(st.st_mtime, st.st_ctime) < CACHE_RECIENTE_S", "    return False")],
}

p, nombre = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""
if nombre not in M:
    print(f"0 sust: mutacion desconocida {nombre}")
    sys.exit(0)
s = io.open(p, encoding="utf-8", newline="").read()
cuentas = [s.count(viejo) for viejo, _ in M[nombre]]
if cuentas != [1] * len(cuentas):
    print(f"0 sust de {nombre} (cada sustitucion calza {cuentas} veces; se exige 1)")
    sys.exit(0)
for viejo, nuevo in M[nombre]:
    s = s.replace(viejo, nuevo)
io.open(p, "w", encoding="utf-8", newline="").write(s)
print(f"{len(cuentas)} sust de {nombre}")
