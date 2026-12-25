import io, sys
# 2.130.0 (p-35c3a70dee): que ficheros escribe un Bash cuando la ruta va en una variable. Cada
# mutacion apaga una pieza de escrituras_bash.py o de su uso en pendientes_afines.py, y su aserto de
# test-escrituras-bash.sh tiene que caer.
#
# Uso: m_escrituras_bash.py <fichero> <mutacion>
# Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF (regla 322).
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    # pendientes_afines.py
    "sin-variables": [("                    por_variable.add(str(b.get(\"id\") or \"\"))", "                    pass")],
    "sin-resultado": [('b.get("type") == "tool_result" and _bash_no_escribio(b):', 'b.get("type") == "tool_result" and False:')],
    "filtro-nombre-entero": [('if nombre not in linea and not ("sessions" in linea and \'"Bash"\' in linea) \\',
                              "if nombre not in linea and not False \\")],
    # escrituras_bash.py
    "leer-es-escribir": [('elif ">" in op and op != "<>":', 'elif op != "<>":')],
    "heredoc-son-comandos": [("                    self._cuerpos()", "                    pass")],
    "condicional-se-sabe": [("if condicional and previo is not None and previo != valor:", "if False:")],
    "subshell-comparte": [("        self.valores = dict(otro.valores) if otro else {}", "        self.valores = otro.valores if otro else {}")],
    "corchetes-redirigen": [('                if palabra == "[[":', "                if False:")],
    "python-corrige-cuenta": [("return [r for fin, r in v.creadas if not any(l <= fin and base(x) == base(r) for l, x in v.leidas)]",
                               "return [r for fin, r in v.creadas]")],
    "python-ve-lo-no-exportado": [("{k: e.valores[k] for k in e.exportadas if k in e.valores}", "e.valores")],
    "parametro-es-global": [("                self.v[x.arg] = None", "                pass")],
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
