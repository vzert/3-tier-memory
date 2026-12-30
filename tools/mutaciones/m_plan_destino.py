import io, sys
# hilo_planes: un Bash que solo LEE el plan no lo mete (2.74.2, p-c5754b857b). Cada mutacion apaga una
# pieza de paso_ajeno._bash_escribe_plan y su aserto de test-hilo-propio.sh (seccion 3b) tiene que caer.
#
# Uso: m_plan_destino.py <fichero> <mutacion>
# Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF (regla 322).
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    "plan-cualquier-mencion": [("out |= {pl for pl in BASH_PLAN.findall(cmd) if _bash_escribe_plan(cmd, pl)}",
                                "out |= set(BASH_PLAN.findall(cmd))")],
    "plan-sin-tee": [(r'or re.search(r"\btee\b', r'or re.search(r"\bNADA\b')],
    "plan-sin-copia": [(r'r"\b(?:cp|mv|scp|rsync|install)\b', r'r"\b(?:NADA)\b')],
    "plan-sin-variable": [("    if variables:", "    if False:")],
    "plan-sin-destino-no-cuenta": [("    if _escribe_sin_destino(cmd, plan):", "    if False:")],
    # 2.143.0
    "plan-open-lectura": [("or _abre_para_escribir(texto)))", "or 'open(' in texto))")],
    "plan-lector-cuenta": [("if not _solo_lee(o) and not", "if not")],
    "plan-cita-cuenta": [(" and not _escrituras().solo_cita(o, plan + \".md\"))", ")")],
    "plan-modo-variable": [("            elif n == 1 and not", "            elif False and not")],
    "plan-grep-l-lee": [("return not set(cortas) & set(\"lL\") and", "return")],
    "plan-heredoc-lee": [("    if not p or orden.cuerpos:", "    if not p:")],
    "plan-ilegible-no-cuenta": [("    texto = cmd if ordenes is None else", "    texto = '' if ordenes is None else")],
    # escrituras_bash.py
    "cita-copia-editada": [("if orden.script is None or fichero not in orden.script[0]:", "if orden.script is None:")],
    "cita-ruta-entera": [("    if any(fichero in a for a in orden.script[1]) or any(", "    if False and any(")],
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
