import io, sys
# Pie corto y numero de unidades del recall (2.137.0; recall_rank.py y recall.sh).
# Cada mutacion rompe una pieza y su aserto de test-recall-opciones.sh tiene que caer.
#
# Uso: m_recall_opciones.py <fichero> <mutacion>
# Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF (regla 322).
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    # recall_rank.py
    "pie-ignorado": [('    corto = os.environ.get("RECALL_PIE_MODO", "") == "corto"', "    corto = False")],
    "pie-siempre": [("    if con_pie and corto:", "    if corto:")],
    "k-ignorado": [("        top = rank(units or [], prompt, k=k)", "        top = rank(units or [], prompt)")],
    "k-ignorado-dedup": [("        top = rank_dedup(units or [], prompt, modo, ruta, k)", "        top = rank_dedup(units or [], prompt, modo, ruta)")],
    "k-sin-validar": [('    return int(valor) if valor in ("1", "2", "3") else 4', "    return int(valor or 4)")],
    # recall.sh
    "pie-sin-pasar": [('RECALL_PIE_MODO="${THREET_RECALL_PIE:-}"', 'RECALL_PIE_MODO=""')],
    "k-sin-pasar": [('RECALL_K="${THREET_RECALL_K:-}"', 'RECALL_K=""')],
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
