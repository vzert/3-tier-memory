import io, sys
# hilo_trabajados: de un update/resolve cuenta su --id si no fallo, no un id citado (2.74.5, p-547f1cfa5d).
# Cada mutacion apaga una pieza de paso_ajeno._trabajo_de y su aserto de test-hilo-propio.sh (seccion 3c)
# tiene que caer.
#
# Uso: m_trabajo_id.py <fichero> <mutacion>
# Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF (regla 322).
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    "trabajo-cualquier-cita": [("        ok |= trabajo", "        ok |= trabajo | set(ID_SOLO.findall(cmd))")],
    "trabajo-sin-fallo": [("    fallo = es_error or bool(FALLO_EMIT.search(salida))", "    fallo = es_error")],
    "trabajo-solo-linea": [("        ok |= trabajo", "        pass")],
    "trabajo-sin-impresos": [("    ok = {i for i in impresos if i in trabajo or (por_salida and i not in otros)}", "    ok = set()")],
    "trabajo-sin-tramos": [("    for tramo in _tramos(cmd):", "    for tramo in [cmd]:")],
    "trabajo-printf-cuenta": [("(por_salida and i not in otros)}", "i not in otros}")],
    "trabajo-sin-variable": [("        if TRABAJO.search(tramo) and VAR_ID.search(tramo):", "        if False:")],
    "trabajo-vecinos-fallo": [('|DUPLICADO|vecinos "', '|DUPLICADO|NADA "')],
    "trabajo-relate-impreso": [("(por_salida and i not in otros)}", "por_salida}")],
}

p, nombre = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""
if nombre not in M:
    print(f"0 sust: mutacion desconocida «{nombre}»")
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
