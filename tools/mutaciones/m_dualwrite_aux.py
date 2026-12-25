import io, sys
# 2.130.0 (#96): repair-dualwrite se salta las tablas auxiliares del mensual. Cada mutacion apaga una
# pieza y su aserto de test-monthly-rows.sh (seccion 11) tiene que caer.
# Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF (regla 322).
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    # una tabla sin separador no tiene cabecera: no se toma por auxiliar
    "aux-sin-separador": [("if j - i > 1 and jc.is_separator(lines[i + 1]) and len(", "if j - i > 1 and len(")],
    # el corte es una cabecera de menos de 4 columnas; con mas, la tabla de pendientes pasaria por auxiliar
    "aux-umbral": [("len(jc.split_cells(lines[i])) < 4:", "len(jc.split_cells(lines[i])) < 9:")],
    # unaligned_rows y broken_pipe_rows se saltan las filas auxiliares
    "aux-unaligned-las-lee": [('if not t.startswith("|") or jc.is_separator(line) or i in aux:', 'if not t.startswith("|") or jc.is_separator(line):')],
    "aux-pipes-las-lee": [('if not s.startswith("|") or jc.is_separator(line) or i in aux:', 'if not s.startswith("|") or jc.is_separator(line):')],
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
