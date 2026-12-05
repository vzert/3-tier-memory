import io, sys
# F5 del plan de hilos, entrega 1 (la linea de estado y `Tarea principal:`). Cada mutacion apaga una
# pieza y su aserto de test-linea-estado.sh (o test-marcar-retomar.sh) tiene que caer.
#
# Uso: m_linea_estado.py <fichero> <mutacion>
# Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF (regla 322).
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    # pendientes_afines.py
    "estado-solo-ninguno": [("        if not s.startswith(prefijo):", '        if not s.startswith(prefijo) or forma != "ninguno":')],
    "forma-aparcado-sin-fecha": [('        if forma == "aparcado" and not FECHA_TRAS_HASTA.match(s):', '        if False:')],
    "forma-esperando-sin-fecha": [('        if forma == "esperando" and not FECHA_REVISAR.search(s):', '        if False:')],
    "forma-esperando-cualquier-fecha": [('FECHA_REVISAR = re.compile(r"\\brevisar:? \\d{4}', 'FECHA_REVISAR = re.compile(r"(?:\\brevisar:? )?\\d{4}')],
    "forma-otra-sin-ficha": [('        if forma == "otra_sesion" and not FICHA_SESION.search(crudo):', '        if False:')],
    "forma-otra-ficha-vacia": [('FICHA_SESION = re.compile(r"\\[\\[sessions/[^\\]\\s|]+")', 'FICHA_SESION = re.compile(r"\\[\\[sessions/")')],
    "forma-etiqueta-escondida": [('    if any(ETIQUETA.match(VINETA.sub("", l)) for l in s.splitlines()[1:]):', "    if False:")],
    "forma-vineta": [('    if any(ETIQUETA.match(VINETA.sub("", l)) for l in s.splitlines()[1:]):', '    if any(ETIQUETA.match(l) for l in s.splitlines()[1:]):')],
    "recibido-sin-tarea": [("    if ids_tp or planes_tp:", "    if False:")],
    "tarea-viva-entera": [('    ids_tp, planes_tp = anclas(tarea_viva(campo(snippet, "tarea principal:")))',
                           '    ids_tp, planes_tp = anclas(campo(snippet, "tarea principal:"))')],
    "hoy-repite-paso": [("    hoy = [x for x in hoy if x not in paso_l]", "    hoy = hoy")],
    "etiqueta-sin-tarea": [('ETIQUETA = re.compile(r"^\\s*\\**\\s*(retomamos:|tarea principal:|lee\\s|',
                            'ETIQUETA = re.compile(r"^\\s*\\**\\s*(retomamos:|lee\\s|')],
    "hilo-sin-hoy": [("    paso_rec = recibidos_sello(ficha_texto)", "    paso_rec = sello(ficha_texto)[0]")],
    # stamp-hilo.py
    "hoy-no-se-sella": [('    if rec["hoy"]:', "    if False:")],
    # checkpoint-audit.py
    "audit-forma-solo-ninguno": [('    elif "```" not in sec_retomar and not _afines_mod().forma_una_linea(sec_retomar):',
                                  '    elif "```" not in sec_retomar and _afines_mod().forma_una_linea(sec_retomar) != "ninguno":')],
    "audit-hilo-solo-ninguno": [("                 and bool(_afines_mod().forma_una_linea(sec_retomar)))",
                                 '                 and _afines_mod().forma_una_linea(sec_retomar) == "ninguno")')],
    "audit-defecto-solo-ninguno": [("    colapsado = bool(_afines_mod().forma_una_linea(sec_retomar))",
                                    '    colapsado = _afines_mod().forma_una_linea(sec_retomar) == "ninguno"')],
    # marcar-retomar.py
    "marcar-sin-hoy": [('    consumidos = [i for i in pa.recibidos_sello(texto) if i.startswith("p-")] if retoma else []',
                        '    consumidos = [i for i in pa.lista(fm.get("hilo_paso")) if i.startswith("p-")] if retoma else []')],
    # snippet-vigente.py
    "vigente-sin-hoy": [("        if pid in seccion_retomar(texto) or pid in pa.recibidos_sello(texto):",
                         '        if pid in seccion_retomar(texto) or pid in pa.frontmatter(texto).get("hilo_paso", ""):')],
    # checkpoint-close-guard.sh
    "guard-sin-tarea": [('MARCAS_EDIT = ("## Como retomar", "Proximo paso:", "Próximo paso:", "Tarea principal:",',
                         'MARCAS_EDIT = ("## Como retomar", "Proximo paso:", "Próximo paso:",')],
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
