import io, sys
# hilo_planes: un Bash que solo LEE el plan no lo mete (2.73.2, p-c5754b857b). Cada mutacion apaga una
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
    "plan-sin-destino-no-cuenta": [("    if ESCRIBE_SIN_DESTINO.search(cmd):", "    if False:")],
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
