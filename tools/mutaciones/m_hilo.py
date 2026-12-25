import io, sys
# El hilo de pendientes (2.57.0, p-b282a8cfc4). Cada mutacion apaga una pieza de la regla del usuario
# y su aserto de test-hilo-pendientes.sh tiene que caer: (1) la liga al nacer y su guardia contra
# fichas de otra sesion; el sello (campo partido, snippet pegado, saltos); (2) el salto directo (2.62.0);
# (3) el empate nuevo/heredado y el heredado saltado, y el chequeo del audit; (4) el paso recibido
# en el hilo; (5) la Baja solo sin Alta ni Media, y `quedan N`.
#
# Uso: m_hilo.py <fichero> <mutacion>
# Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF (regla 322).
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    # journal-emit.py
    "liga-sin-auto": [("auto = [x for x in paso_recibido(origen, memory_dir, a.transcript)",
                       "auto = [x for x in []")],
    "liga-sin-guardia": [("if transcript and not af.ficha_de_la_sesion(", "if False and not af.ficha_de_la_sesion(")],
    # 2.63.45 (p-857fadfbd1): el session_id del evento sale de CLAUDE_CODE_SESSION_ID, despues de las
    # dos explicitas.
    "sid-sin-claude-code": [('           or os.environ.get("CLAUDE_CODE_SESSION_ID"))', "           or None)")],
    "sid-claude-code-gana": [('    sid = (os.environ.get("CLAUDE_SESSION_ID") or os.environ.get("THREET_SESSION_ID")',
                              '    sid = (os.environ.get("CLAUDE_CODE_SESSION_ID") or os.environ.get("THREET_SESSION_ID")')],
    # pendientes_afines.py
    "campo-una-linea": [("if not sig.strip() or ETIQUETA.match(sig):", "if True:")],
    "pasted-sin-quitar": [('texto = PASTED.sub("", texto).strip()', "texto = texto.strip()")],
    "guardia-sin-escritura": [("and escribio_la_ficha(transcripcion, os.path.basename(ficha_path))",
                               "and (True or escribio_la_ficha(transcripcion, os.path.basename(ficha_path)))")],
    "ruta-por-sufijo": [('if b.get("name") in ESCRIBE and (ruta == "sessions/" + nombre',
                         'if b.get("name") in ESCRIBE and (ruta.endswith("sessions/" + nombre)')],
    "leer-cuenta-como-escribir": [('ESCRIBE = ("Write", "Edit", "MultiEdit")', 'ESCRIBE = ("Write", "Edit", "MultiEdit", "Read")')],
    # 2.70.0: el hilo es solo el trabajo propio (se quitaron el salto por `_relacionado`, sus
    # guardias de ids cerrados y la prioridad del heredado saltado 2+). Cada pieza nueva, apagada o
    # devuelta a la regla vieja, tumba su aserto de test-hilo-propio.sh o test-hilo-pendientes.sh.
    "hilo-con-heredados": [('miembros = nuevos | trabajados | {x for x in paso_rec if x.startswith("p-")}',
                            'miembros = nuevos | trabajados | set(_heredados) | {x for x in paso_rec if x.startswith("p-")}')],
    "hilo-sin-trabajados": [('trabajados = set(lista(fm.get("hilo_trabajados")))', "trabajados = set()")],
    "hilo-sin-planes": [('planes = set(lista(fm.get("hilo_planes"))) | {x for x in paso_rec if x.startswith("plan-")}',
                         'planes = {x for x in paso_rec if x.startswith("plan-")}')],
    "sello-sin-retomamos": [("    if paso is None:", "    if False:")],
    "hilo-sin-recibido": [('miembros = nuevos | trabajados | {x for x in paso_rec if x.startswith("p-")}',
                           "miembros = nuevos | trabajados")],
    "empate-sin-nuevo": [('p["grupo"] = 1 if p["id"] in nuevos else 2', 'p["grupo"] = 2')],
    "baja-con-alta": [("extras = (altas_medias or elegibles)[:MAX_AFINES]", "extras = elegibles[:MAX_AFINES]")],
    # Que puede ser extra (2.61.0): pendientes_afines.motivo_no_extra y extras_y_quedan.
    "extras-sin-citados": [("citados = citados_fuera_del_paso(ficha_texto)", "citados = set()")],
    "extras-sin-no-repitas": [('for inicio in ("terminas cuando:", "no repitas:"):',
                               'for inicio in ("terminas cuando:",):')],
    "extras-sin-vivo": [("    if EN_VIVO.search(t):", "    if False:")],
    "extras-sin-ok": [("    if ESPERA_OK.search(t):", "    if False:")],
    "extras-vivo-laxo": [(r'r"\b(?:confirmar|verificar|probar|comprobar|medir|validar)\s+(?:\S+\s+){0,3}?"',
                          r'r"\b(?:confirmar|verificar|probar|comprobar|medir|validar)\b[^.;]{0,80}?\b"')],
    "extras-ok-con-ajena": [("    if ESPERA_OK.search(t):", "    if ESPERA_OK.search(t) or ESPERA_AJENA.search(t):")],
    "extras-filtra-quedan": [('return extras, [p for p in resto if p["id"] not in vistos]',
                              'return extras, [p for p in elegibles if p["id"] not in vistos]')],
    "sin-quedan": [("    if quedan:", "    if False:")],
    # stamp-hilo.py
    "sello-sin-guardia": [('if not af.ficha_de_la_sesion(ficha, trans, os.path.splitext(os.path.basename(trans))[0]):',
                           "if False:")],
    "saltos-sin-previo": [("salt = {i: previos.get(i, 0) + 1", "salt = {i: 0 + 1")],
    # print-como-retomar.py
    "print-sin-slug": [("                                        slug=slug)", "                                        slug=None)")],
    # checkpoint-audit.py
    "audit-todos-los-ids": [("citados = ID_PENDIENTE.findall(paso)[:1]", "citados = ID_PENDIENTE.findall(paso)")],
    "audit-sin-hilo": [('if mejor is not None and mejor <= rango[primero["id"]]:', "if True:")],
    # El marco del Proximo paso (2.60.0): pendientes_afines.senales_marco, el audit y el hook.
    "marco-sin-espera": [("m = ESPERA_AJENA.search(_sin_tildes(paso))", "m = None")],
    "marco-sin-ids": [("    if len(ids) >= 2:", "    if len(ids) >= 99:")],
    "marco-con-ver-tambien": [('ids = sorted(set(ID_P.findall(VER_TAMBIEN.sub("", paso))))', "ids = sorted(set(ID_P.findall(paso)))")],
    "marco-sin-lista": [("if len(set(ITEM_LISTA.findall(paso))) >= 2:", "if False:")],
    "marco-sin-largo": [("    if len(paso) > LARGO_AVISO:", "    if False:")],
    "marco-con-tildes": [("m = ESPERA_AJENA.search(_sin_tildes(paso))", "m = ESPERA_AJENA.search(paso)")],
    "marco-primera-linea": [("senales = af.senales_marco(entero)", "senales = af.senales_marco(pp)")],
    "marco-saltado": [('h.append(Hallazgo(DISENO, "snippet.marco",', 'h.append(Hallazgo(SALTADO, "snippet.marco",')],
    "marco-con-ninguno": [('            and not pp.lower().startswith(("ninguno", "nada accionable")):', "            and True:")],
    "guard-sin-marco": [("        if avisos_marco:", "        if False:")],
    # Notas de los revisores de 2.57.0 (p-3f22a1cba1).
    "bash-sin-barras": [('str(inp.get("command") or "").replace("\\\\", "/")):', 'str(inp.get("command") or "")):')],
    "message-no-dict": [('if not isinstance(d, dict) or not isinstance(d.get("message"), dict):', "if False:"),
                        ('if not (isinstance(d, dict) and isinstance(d.get("message"), dict)):', "if False:")],
    "audit-colapsado-sin-hilo": [('    colapsado = ("<filled in Step 8>" not in sec_retomar', '    colapsado = False and ("<filled in Step 8>" not in sec_retomar')],
    # 2.62.11: una decision del usuario no es bloqueo (test-ninguno-bloqueo.sh).
    "audit-sin-ninguno-bloqueo": [("        if es_ninguno_snip and bloq_ficha:", "        if False:")],
    "ninguno-bloqueo-solo-sesion": [("bloq_ficha = [i for i in dict.fromkeys(abiertos_ficha) if i in bloqueados]",
                                     "bloq_ficha = [i for i in dict.fromkeys(abiertos_ficha) if i in bloqueados and i in origenes_abiertos(memory_dir) and origenes_abiertos(memory_dir)[i] == slug]")],
    "marco-decidir-con-usuario": [('r"|\\bdecidir\\s+con\\s+(?!(?:el\\s+)?usuario\\b(?!\\s*-|\\s+(?:extern|final\\b|ajen|client|del?\\s+(?:(?:la|el|los|las)\\s+)?(?:client|proveedor|tercer|otr))))\\S+"', 'r"|\\bdecidir\\s+con\\s+\\S+"')],
    "marco-sin-decidir-con": [('r"|\\bdecidir\\s+con\\s+(?!(?:el\\s+)?usuario\\b(?!\\s*-|\\s+(?:extern|final\\b|ajen|client|del?\\s+(?:(?:la|el|los|las)\\s+)?(?:client|proveedor|tercer|otr))))\\S+"', 'r"|\\bnunca-calza-esto"')],
    "usuario-sin-apellido": [('r"|\\bdecidir\\s+con\\s+(?!(?:el\\s+)?usuario\\b(?!\\s*-|\\s+(?:extern|final\\b|ajen|client|del?\\s+(?:(?:la|el|los|las)\\s+)?(?:client|proveedor|tercer|otr))))\\S+"', 'r"|\\bdecidir\\s+con\\s+(?!(?:el\\s+)?usuario\\b)\\S+"')],
    # p-c501ad10c6: un complemento del usuario ("de la tienda", "finalmente") no lo vuelve tercero.
    "usuario-complemento-tercero": [('r"|\\bdecidir\\s+con\\s+(?!(?:el\\s+)?usuario\\b(?!\\s*-|\\s+(?:extern|final\\b|ajen|client|del?\\s+(?:(?:la|el|los|las)\\s+)?(?:client|proveedor|tercer|otr))))\\S+"', 'r"|\\bdecidir\\s+con\\s+(?!(?:el\\s+)?usuario\\b(?!\\s*-|\\s+(?:extern|final|ajen|client|del?\\s)))\\S+"')],
    # p-c0e7c422cb: un articulo entre de/del y el tercero no lo vuelve el usuario.
    "articulo-tercero": [('r"|\\bdecidir\\s+con\\s+(?!(?:el\\s+)?usuario\\b(?!\\s*-|\\s+(?:extern|final\\b|ajen|client|del?\\s+(?:(?:la|el|los|las)\\s+)?(?:client|proveedor|tercer|otr))))\\S+"', 'r"|\\bdecidir\\s+con\\s+(?!(?:el\\s+)?usuario\\b(?!\\s*-|\\s+(?:extern|final\\b|ajen|client|del?\\s+(?:client|proveedor|tercer|otr))))\\S+"')],
    "guard-sin-bloqueo": [("        if avisos_bloqueo:", "        if False:")],
    # F4 del plan de hilos (p-50866d76cb): `hilo_objetivo`, la primera orden (test-hilo-objetivo.sh).
    "objetivo-pisa": [('        if "hilo_objetivo" not in af.frontmatter(contenido):', "        if True:")],
    "objetivo-sin-peer": [('        if origen.get("kind") == "peer":', "        if False:")],
    "objetivo-handback-cuenta": [('            if origen.get("handback"):', "            if False:")],
    "objetivo-local-cuenta": [('            if local or "<local-command-caveat>" in crudo:', "            if False:")],
    "objetivo-comando-entero": [('                return ("comando", args)', '                return ("comando", m_cmd.group(1) + " " + args)')],
    "objetivo-sin-saltar-comando": [('            if m_cmd.group(1).endswith("-3t"):', "            if True:")],
    "objetivo-sin-proyecto": [("or PROYECTO_RETOMAMOS.match(texto):", "or False:")],
    # p-4f193d27aa: el sello acepta `Proyecto:` delante de `Retomamos:` (test-hilo-hermanos.sh, B3).
    "sello-sin-proyecto": [("    m = PROYECTO_RETOMAMOS.match(texto)", "    m = None")],
    "sello-proyecto-entero": [('    return texto[m.end() - len("Retomamos:"):] if m else None', "    return texto if m else None")],
    "objetivo-comando-sin-proyecto": [("            if _desde_retomamos(args):", '            if args.startswith("Retomamos:"):')],
    "objetivo-bandeja-sin-tema": [("    tema = _tema_bandeja(resto, m.group(1))", "    tema = None")],
    # p-bc86e28041: el tema que llega en la respuesta de la herramienta que leyo el mensaje
    # (test-hilo-objetivo.sh, 7b). Cada pieza apagada tumba su caso.
    "objetivo-bandeja-sin-uso": [("            if ident in nombrados:", "            if False:")],
    "objetivo-bandeja-uso-ajeno": [("            if ident in nombrados:", "            if nombrados:")],
    "objetivo-bandeja-nombrados": [("con_frontmatter=not nombrados or lo_nombra)", "con_frontmatter=True)")],
    "objetivo-bandeja-lo-nombra": [("con_frontmatter=not nombrados or lo_nombra)", "con_frontmatter=not nombrados)")],
    "objetivo-bandeja-comodin": [('[0-9a-f]{8})\\*?\\.md\\b")', '[0-9a-f]{8})\\.md\\b")')],
    "objetivo-bandeja-en-campo": [("or not RESTO_DE_CABECERA.match(resto) or _en_campo(txt, mi.start()):",
                                   "or not RESTO_DE_CABECERA.match(resto):")],
    "objetivo-bandeja-mencion-prosa": [("        if not con_frontmatter or not RESTO_DE_CABECERA.match(resto) or _en_campo(",
                                        "        if not con_frontmatter or _en_campo(")],
    "objetivo-bandeja-orden": [("                    return temas[nombrados.index(ident)]", "                    return temas[0]")],
    "objetivo-bandeja-sin-cuadrar": [('                if len(temas) == len(nombrados) == txt.count("bandeja_tema:"):',
                                      '                if len(temas) == txt.count("bandeja_tema:"):')],
    "objetivo-bandeja-sin-cuenta": [('                if len(temas) == len(nombrados) == txt.count("bandeja_tema:"):',
                                     "                if len(temas) == len(nombrados):")],
    "objetivo-bandeja-con-prosa": [('        if m and all(LINEA_DE_CABECERA.match(x) for x in txt[mi.end():m.start()].split("\\n")[1:]):',
                                   "        if m:")],
    "objetivo-bandeja-separador": [('[ \\t]*(?:---+|bandeja_\\w+:[^\\n]*)?[ \\t]*$")',
                                    '[ \\t]*(?:---+|=+[^\\n]*|bandeja_\\w+:[^\\n]*)?[ \\t]*$")')],
    "objetivo-bandeja-resto-linea": [('TEMA_EN_LINEA = re.compile(r"bandeja_tema:[ \\t]*([^|\\s]+)")',
                                      'TEMA_EN_LINEA = re.compile(r"bandeja_tema:[ \\t]*([^|\\s][^|]*?)[ \\t]*(?:\\||$)")')],
    "objetivo-bandeja-sin-linea": [("        m = TEMA_EN_LINEA.search(resto)", "        m = None")],
    "objetivo-bandeja-solo-md": [("    for mi in re.finditer(re.escape(ident), txt):",
                                  '    for mi in re.finditer(re.escape(ident + ".md"), txt):')],
    "objetivo-bandeja-sin-read": [('TEMA_BANDEJA = re.compile(r"^(?:[ \\t]*\\d+\\u2192)?bandeja_tema:',
                                   'TEMA_BANDEJA = re.compile(r"^bandeja_tema:')],
    "objetivo-bandeja-sin-enlace": [('("bandeja" in texto.lower() or URL_BANDEJA.search(texto))', '("bandeja" in texto.lower())')],
    "objetivo-varias-lineas": [('    linea = " ".join(texto.encode("utf-8", "replace").decode("utf-8").split())', "    linea = texto")],
    "objetivo-surrogate": [('    linea = " ".join(texto.encode("utf-8", "replace").decode("utf-8").split())', '    linea = " ".join(texto.split())')],
    "objetivo-sin-recorte": [("    if len(linea) > LARGO_OBJETIVO:", "    if False:")],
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
