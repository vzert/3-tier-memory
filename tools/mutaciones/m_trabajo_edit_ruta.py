import io, sys
# hilo_trabajados: un Edit/Write fuera de memory/ cuenta solo si la RUTA nombra el id y no es un temporal
# (2.77.0, p-9a91222f5c). Cada mutacion apaga una pieza de esa rama de paso_ajeno.trabajo_propio y su
# aserto de test-paso-ajeno.sh (seccion 2) tiene que caer.
#
# Uso: m_trabajo_edit_ruta.py <fichero> <mutacion>
# Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF (regla 322).
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    # vuelve la regla de hasta 2.74.5: el id en cualquier parte del input
    "edit-cualquier-cita": [("                        if i in ruta and not en_cierre and not _es_memoria(ruta)",
                             "                        if i in json.dumps(inp, ensure_ascii=False) and not en_cierre and not _es_memoria(ruta)")],
    "edit-temporal-cuenta": [(" and not _es_temporal(ruta):", ":")],
    "edit-nunca": [("                        if i in ruta and not en_cierre and not _es_memoria(ruta)",
                    "                        if False and i in ruta and not en_cierre and not _es_memoria(ruta)")],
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
