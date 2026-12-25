import io, sys
# F2e (2.133.0): learnings-migracion.py --aviso no calcula consolidate().senales(). La mutacion la
# vuelve a calcular y el aserto de test-learnings-migracion.sh tiene que caer.
#
# Uso: m_migracion_f2e.py <fichero> <mutacion>
# Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF (regla 322).
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    "aviso-calcula": [('    s = {"h11": None, "pares": None} if rapido else consolidate().senales(mem, con_pares=True)',
                       "    s = consolidate().senales(mem, con_pares=not rapido)")],
    "estado-sin-senales": [('    s = {"h11": None, "pares": None} if rapido else consolidate().senales(mem, con_pares=True)',
                            '    s = {"h11": None, "pares": None}')],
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
