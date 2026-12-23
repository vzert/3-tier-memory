import io, sys
# 2.132.0 (F6, H5): aviso TRIAGE. Cada mutacion apaga una pieza y su aserto de test-triage-aviso.sh
# tiene que caer. Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF (regla 322).
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    # triage-aviso.py
    "dias-incluye-14": [("avisa = (dias > DIAS_TRIAGE and", "avisa = (dias >= DIAS_TRIAGE and")],
    "min-estricto": [("cuenta >= MIN_SIN_TOCAR", "cuenta > MIN_SIN_TOCAR")],
    "treinta-justos": [("if max(d for _, d in fechas) < limite:", "if max(d for _, d in fechas) <= limite:")],
    "sin-una-al-dia": [('and marca.get("dia") != hoy.isoformat())', ")")],
    "marca-sin-flag": [("        if a.marcar:", "        if True:")],
    "estado-ignorado": [("referencia = ultimo or inicio or hoy", "referencia = inicio or hoy")],
    "sin-inicio": [('        marca["inicio"] = hoy.isoformat()', "        pass")],
    # session-start.sh
    "arranque-sin-persona": [('_pendientes.md" ] && hay_persona; then', '_pendientes.md" ]; then')],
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
