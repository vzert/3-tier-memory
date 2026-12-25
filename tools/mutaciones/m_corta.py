import io, sys
# tools/corta-al-caer.py para la suite de una mutacion cuando cae su aserto. Cada mutacion apaga una
# pieza y su aserto de tools/test-mutation-filtro.sh tiene que caer.
#
# Uso: m_corta.py <fichero> <mutacion>
# Patrones de una sola linea; cada sustitucion tiene que calzar EXACTAMENTE una vez, o SIN PROBAR.
M = {
    "no-corta": [('if not os.environ.get("MUT_ENTERA") and', 'if False and')],
    "corta-con-cualquiera": [('    return r.returncode == 0', '    return True')],
    "corta-rc-cero": [('            return 1', '            return 0')],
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
