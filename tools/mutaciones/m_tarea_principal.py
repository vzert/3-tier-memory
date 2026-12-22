import io, sys
# F5 del plan de hilos, entrega 2 (snippet.tarea_principal, la plantilla sin rellenar, el prompt del
# calendario). Cada mutacion apaga una pieza y su aserto de test-tarea-principal.sh tiene que caer.
#
# Uso: m_tarea_principal.py <fichero> <mutacion>
# Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF (regla 322).
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    # pendientes_afines.py
    "plantilla-linea": [("    if PLANTILLA.search(crudo):", "    if False:")],
    "etiqueta-sin-comprueba": [('r"contexto:|comprueba:)", re.I)', 'r"contexto:)", re.I)')],
    "tp-ninguno-abierto": [('            if eh["abiertos"]:', "            if False:")],
    "tp-linea-sin-cita": [("        if not (cita(ids_l, planes_l) or ids_l & del_hilo):", "        if False:")],
    "tp-hijo-antes": [('            if forma not in (eh["empates"] or {eh["forma"]}) or fecha_l != eh["fecha"]:', "            if False:")],
    # 2.87.0 (d93): en empate de fecha valen aparcado y esperando; solo los del mismo dia
    "tp-empate-primero": [('            if forma not in (eh["empates"] or {eh["forma"]}) or', '            if forma != eh["forma"] or')],
    "tp-empate-cualquier-fecha": [("if fecha and d == fecha and f in", "if fecha and f in")],
    # 2.87.0 (d94): `cerrada.` sin sigue con otro hijo abierto; no frena con el recibido abierto
    "tp-cerrada-sin-sigue": [("    if (viva is tp and ids_rec and otros", "    if (False and ids_rec and otros")],
    "tp-cerrada-rec-abierto": [("ids_rec and otros and not ids_rec & set(eh[\"abiertos\"])", "ids_rec and otros")],
    "tp-cerrada-plan": [("    if (viva is tp and ids_rec and otros", "    if (viva is tp and otros")],
    "tp-cerrada-mayuscula": [("CERRADA = re.compile(r\"\\bcerrad[oa]s?\\b\", re.I)", "CERRADA = re.compile(r\"\\bcerrad[oa]s?\\b\")")],
    "tp-falta-linea": [("        if (ids_rec or planes_rec) and not hilo_abierto:", "        if True:")],
    "tp-plantilla-bloque": [("    if PLANTILLA.search(tp):", "    if False:")],
    "tp-no-cita": [("    if not cita(ids_tp, planes_tp):", "    if False:")],
    "tp-sigue-fuera": [("        if ids_v and not ids_v & sigue_ok:", "        if False:")],
    "tp-sigue-estricto": [("miembros_abiertos(ficha_texto, todos, slug, amplio=True)} | ids_rec",
                           "miembros_abiertos(ficha_texto, todos, slug, amplio=False)} | ids_rec")],
    # 2.125.0: un plan del paso no es otra cosa si el paso cita un pendiente de la tarea principal
    "tp-plan-mismo-id": [("    otros_planes = set() if ids_pp & ids_tp else (", "    otros_planes = set() if False else (")],
    "tp-plan-siempre": [("    otros_planes = set() if ids_pp & ids_tp else (", "    otros_planes = set() if True else (")],
    "tp-sin-estado-fecha": [("    if otra and not ESTADO_CON_FECHA.search(_sin_tildes(tp)):", "    if False:")],
    "vuelta-orden": [('key=lambda v: (v[0][0] != "hoy", v[0][1] or "9999-99-99", v[0][0]))',
                      'key=lambda v: (v[0][0] != "hoy", v[0][0] == "aparcado", v[0][1] or ""))')],
    "vuelta-bloqueado-aparcado": [('        return "esperando", p["revisar"]', '        return "aparcado", p["revisar"]')],
    "miembro-sin-trabajados": [('    propios = ids_rec | set(lista(fm.get("hilo_trabajados")))', "    propios = ids_rec")],
    "miembro-sin-origen": [('(slug is not None and p["origen"] == slug)', "False")],
    "tp-ver-tambien": [('anclas(VER_TAMBIEN.sub("", campo(sec, "proximo paso:")', 'anclas((lambda x: x)(campo(sec, "proximo paso:")')],
    "plantilla-abierta": [('PLANTILLA = re.compile(r"<[a-záéíóúñ]', 'PLANTILLA = re.compile(r"<[a-z]+>|<[a-záéíóúñ]')],
    "plantilla-sin-varias": [('(?: [a-záéíóúñ0-9-]+)+>|"', '(?: [a-záéíóúñ0-9-]+)+>NUNCA|"')],
    # test-tarea-principal.sh (2.83.0): la salida de marcadores.py sin CRLF en Windows
    "marcadores-crlf": [('sys.stdout.reconfigure(newline="\\n")  # en Windows', 'pass  # en Windows')],
    # checkpoint-audit.py
    "audit-tp-siempre-antes": [("    elif not (fecha_ficha and fecha_ficha >= DESDE_TAREA_PRINCIPAL):", "    elif True:")],
    "audit-tp-aviso": [('            h.append(Hallazgo(SALTADO, "snippet.tarea_principal", det_t, lin_t, corrige=cor_t))',
                        '            h.append(Hallazgo(DISENO, "snippet.tarea_principal", det_t, lin_t, corrige=cor_t))')],
    "audit-tp-sin-corte": [('DESDE_TAREA_PRINCIPAL = "2026-12-07"', 'DESDE_TAREA_PRINCIPAL = "2026-11-01"')],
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
