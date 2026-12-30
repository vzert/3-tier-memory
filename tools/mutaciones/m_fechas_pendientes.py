import io, sys
# 2.145.0: fecha para lo que /triage-3t deja abierto (fechas-pendientes.py) y --apply solo con --ids
# (expire-pendientes.py). Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF
# (regla 322). Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    # fechas-pendientes.py
    "carga-ignora-memoria": [("                carga[r.group(1)] += 1", "                pass")],
    "carga-ignora-lote": [("            carga[d.isoformat()] += 1", "            pass")],
    "pisa-la-fecha-viva": [("        if con_fecha(it, hoy):", "        if False:")],
    "hoy-cuenta-como-fecha": [('(it["revisar"] or "") > hoy.isoformat()', '(it["revisar"] or "") >= hoy.isoformat()')],
    "bloqueado-al-reparto": [('        elif it["bloqueado"]:', "        elif False:")],
    "cerca-sin-tope": [("if carga[x.isoformat()] < a.tope),", "if True),")],
    "fija-sin-aviso": [("            cargado = carga[d.isoformat()] >= a.tope", "            cargado = False")],
    "se-cuenta-a-si-mismo": [('            carga[items[pid]["revisar"]] -= 1', "            pass")],
    "rango-lleno-se-queda": [("            if d is None or carga[d.isoformat()] >= a.tope:", "            if d is None:")],
    "sin-evitar": [("        return d.weekday() < 5 and d not in evitar", "        return d.weekday() < 5")],
    "con-sabados": [("        return d.weekday() < 5 and d not in evitar", "        return d not in evitar")],
    "prioridad-ignorada": [('            items[pid]["prio"] = p', "            pass")],
    "comprobar-siempre-0": [("        return 1 if faltan else 0", "        return 0")],
    # expire-pendientes.py
    "apply-sin-ids": [('    if a.apply and a.modo == "revisar" and not a.ids:', "    if False:")],
    "ids-no-filtra": [("        cands = [c for c in cands if c[0] in a.ids]", "        pass")],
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
