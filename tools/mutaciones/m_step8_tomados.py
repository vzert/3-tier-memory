import io, sys
# Aviso «tomado por» del Step 8a2 (p-f6e7be7f35): cada mutacion apaga una pieza de
# tomados.consulta / tomados.ruta_marcas / marcar-retomar.avisar_tomados y su aserto de
# test-step8-tomados.sh tiene que caer.
#
# Uso: m_step8_tomados.py <fichero> <mutacion>
# Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF (regla 322).
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    # marcar-retomar.py no llama a la consulta: el cierre nunca avisa
    "no-consulta": [("    avisar_tomados(ids, str(fm.get(\"session_id\") or \"\").strip(), memory_dir)",
                     "    pass")],
    # la marca de la propia sesion que cierra avisa
    "propia-avisa": [("if s == sid or s in cerradas or not viva(otra, sesiones, ahora):",
                      "if s in cerradas or not viva(otra, sesiones, ahora):")],
    # una sesion muerta avisa
    "muerta-avisa": [("if s == sid or s in cerradas or not viva(otra, sesiones, ahora):",
                      "if s == sid or s in cerradas:")],
    # una sesion que ya cerro con session.add avisa
    "cerrada-avisa": [("if s == sid or s in cerradas or not viva(otra, sesiones, ahora):",
                       "if s == sid or not viva(otra, sesiones, ahora):")],
    # el aviso usa el nombre viejo de la marca, no el que la ventana tiene ahora
    "nombre-viejo": [("    return dict(otra, nombre=actual) if actual else otra", "    return otra")],
    # la hora de una marca de otro dia sale sin su fecha
    "hora-sin-dia": [("    return time.strftime(\"%H:%M\" if d[:3] == hoy[:3] else \"%H:%M del %d/%m\", d)",
                      "    return time.strftime(\"%H:%M\", d)")],
    # la original de un fork, ya cerrada, avisa
    "fork-original-avisa": [("                if s == padre:", "                if False:")],
    # sin session_id consulta igual (y la marca propia saldria como de otra)
    "sin-sid-consulta": [("    if not sid or not ids:", "    if not ids:")],
    # modelo B: la ruta no es la que escribe el hook
    "ruta-b-mal": [("    return os.path.join(proyectos, re.sub(r\"[^A-Za-z0-9]\", \"-\", padre), \".tomados.json\")",
                    "    return os.path.join(padre, \".tomados.json\")")],
    # modelo A: la ruta se codifica como si fuera modelo B
    "ruta-a-mal": [("    if os.path.dirname(padre) == proyectos:", "    if False:")],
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
