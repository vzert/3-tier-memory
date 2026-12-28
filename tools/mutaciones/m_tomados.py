import io, sys
# «tomado por» (2.88.0, C1 de plans/plan-tomado-por): cada mutacion apaga una pieza de bin/tomados.py y
# su aserto de test-tomado-por.sh tiene que caer.
#
# Uso: m_tomados.py <fichero> <mutacion>
# Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF (regla 322).
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    # el que ya estaba nunca se entera (el diseño M, que no cumple d24)
    "sin-te-lo-tomaron": [("                    avisos.append(aviso_tomado(i, otra))",
                           "                    pass")],
    # el aviso se repite en cada evento
    "avisa-siempre": [("if otra[\"sesion\"] == sid or otra[\"sesion\"] in mia.get(\"avisados\", []):",
                       "if otra[\"sesion\"] == sid:")],
    # vida solo por actividad: un pane abierto y quieto cuenta como muerto
    "vida-sin-pid": [("    if sid in sesiones and os.name != \"nt\":", "    if False:")],
    # una marca de una sesion muerta sigue avisando
    "muerta-viva": [("quedan = [e for e in lista if e[\"sesion\"] == sid or viva(e, sesiones, ahora)]",
                     "quedan = list(lista)")],
    # un Edit/Write a un temporal marca
    "temporal-marca": [("                or pa._es_temporal(ruta):", "                or False:")],
    # una ruta relativa memory/… marca (revisor externo de 2.88.0)
    "memoria-relativa-marca": [("ruta.replace(\"\\\\\", \"/\").lstrip(\"./\").startswith(\"memory/\")", "False")],
    # un update que fallo marca
    "update-fallido-marca": [("            hecho, _ = pa._trabajo_de(cmd, salida, es_error)",
                              "            hecho, _ = pa._trabajo_de(cmd, \"\", False)")],
    # un session.add que fallo quita las marcas
    "cierre-fallido-quita": [(" and not es_error and not pa.FALLO_EMIT.search(salida)", "")],
    # el resolve del mismo comando que el session.add vuelve a marcar (caso 12 del replay real)
    "cierre-remarca": [("            ids = set()  # el cierre manda", "            pass")],
    # el turno de /checkpoint-3t marca (lo que el revisor de 2.88.0 encontro contra trabajo_propio)
    "checkpoint-marca": [("        elif cierre:", "        elif False:")],
    # un mensaje de otra sesion o de un subagente que no va al principio del prompt marca (revisor externo)
    "envuelto-marca": [("INYECTADO_PROMPT.search(prompt)", "INYECTADO_PROMPT.match(prompt)")],
    # una `Tarea principal:` aparcada o en espera marca igual que el paso
    "aparcada-marca": [("            if hoy and _parada(af.campo(prompt, \"tarea principal:\") or \"\", fecha):",
                        "            if False:")],
    # una aparcada cuya fecha ya llego se da por parada
    "vencida-parada": [("        fechas and max(fechas) <= (hoy or time.strftime(\"%Y-%m-%d\")))", "        False)")],
    # F4, 2.140.0
    "relevo-avisa": [("            if i in ids and autora and autora != sid:", "            if False:")],
    "inyectado-reabre": [("        elif prompt and not _inyectado(prompt) and sid in cerradas:",
                          "        elif prompt and sid in cerradas:")],
    "fork-avisa": [("                if otra[\"sesion\"] == padre:", "                if False:")],
    "fork-abierta-calla": [("                    return \"\" if padre in sesiones and _pid_vivo(sesiones[padre][0]) else padre",
                            "                    return padre")],
    "fork-no-quita": [("if e[\"sesion\"] not in (sid, padre)]", "if e[\"sesion\"] != sid]")],
    "subagente-avisa": [("        for i in sorted(marcas) if not datos.get(\"agent_id\") else ():",
                         "        for i in sorted(marcas):")],
    # los extras de un snippet marcan
    "extras-marcan": [("            return {i for i in af.recibido(prompt)[\"recibidos\"] if ID_PEND.fullmatch(i)}",
                       "            return set(ID_PEND.findall(prompt))")],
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
