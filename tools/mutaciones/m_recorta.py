import io, sys
# tools/recorta-suite.py solo da una copia que sin mutar sale verde. La mutacion quita ese control y su
# aserto de tools/test-mutation-filtro.sh tiene que caer.
#
# Uso: m_recorta.py <fichero> <mutacion>
# Patrones de una sola linea; cada sustitucion tiene que calzar EXACTAMENTE una vez, o SIN PROBAR.
M = {
    "sin-control": [('        if control(plugin, suite, texto, aserto):', '        if True:')],
}
p, nombre = sys.argv[1], sys.argv[2]
s = io.open(p, encoding="utf-8", newline="").read()
cuentas = [s.count(viejo) for viejo, _ in M[nombre]]
if cuentas != [1] * len(cuentas):
    print(f"0 sust de {nombre} (cada sustitucion calza {cuentas} veces; se exige 1)")
    sys.exit(0)
for viejo, nuevo in M[nombre]:
    s = s.replace(viejo, nuevo)
io.open(p, "w", encoding="utf-8", newline="").write(s)
print(f"{len(cuentas)} sust de {nombre}")
