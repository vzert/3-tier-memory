import io, sys
# Snippet con paso ajeno (2.63.43, auditoria de 101 fichas del 2026-10-22). Cada mutacion apaga una
# pieza y su aserto tiene que caer: (1) paso_ajeno.py, que lee el trabajo de la sesion y las otras
# ventanas; (2) checkpoint-audit.py, los avisos paso_no_trabajado / paso_otra_ventana
# (snippet.titulo_paso se retiro en 2.79.0); (3) checkpoint-close-guard.sh, que pasa el transcript y lleva el aviso a la
# revision del cierre.
#
# Uso: m_paso_ajeno.py <fichero> <mutacion>
# Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF (regla 322).
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    # paso_ajeno.py
    "ajeno-cierre-cuenta": [("                        if i in hecho and not en_c:",
                             "                        if i in hecho:")],
    "ajeno-mensaje-cuenta": [('                if b.get("type") == "tool_use" and b.get("name") in HERRAMIENTAS_ACCION \\',
                              '                if b.get("type") == "tool_use" \\')],
    "ajeno-sin-ventana": [("                    or ahora - _epoch(r, mtime) > horas * 3600:",
                           "                    or False:")],
    "ajeno-cierre-no-libera": [("                vistos = set()", "                pass")],
    "ajeno-cierre-otra-cuenta": [("            if en_cierre or r.get(\"type\") != \"assistant\" or not any(i in linea for i in ids) \\",
                                  "            if r.get(\"type\") != \"assistant\" or not any(i in linea for i in ids) \\")],
    "ajeno-memoria-otra-cuenta": [("                        and not _es_memoria((b.get(\"input\") or {}).get(\"file_path\")):",
                                   "                        and True:")],
    "ajeno-cualquier-proyecto": [('glob.escape(base) + "*"', '"*"')],
    # 2.70.0: recibir un id en los extras del snippet no es trabajarlo; el audit bloquea desde
    # DESDE_PASO_PROPIO; un id del hilo propio no es ajeno.
    "ajeno-extras-cuentan": [("                    if paso_recibido is not None and k == primero and i not in paso_recibido:",
                              "                    if False:")],
    "audit-no-bloquea": [("            bloquea = fecha_ficha >= DESDE_PASO_PROPIO", "            bloquea = False")],
    # p-f82fc04951: en otras_ventanas un Edit/Write cuenta solo por su ruta, y no si es un temporal.
    "otras-cita-cuenta": [('                    if "file_path" in inp or "notebook_path" in inp:', "                    if False:")],
    "otras-temporal-cuenta": [('                        s = "" if _es_temporal(s) else s', "                        pass")],
    # F4 de plan-tomado-por: lo que avisa 8a2 no se exige de paso.
    "hilo-exige-tomado": [('            ocupados |= _tomados_por_otra([p["id"] for p in orden], texto, memory_dir)',
                           "            pass")],
    "hilo-exige-ocupado": [('            orden = [p for p in orden if p["id"] not in ocupados]', "            pass")],
    "audit-hilo-no-libra": [("for i in ids_paso if propio and not propio[i][0] and i not in del_hilo]",
                             "for i in ids_paso if propio and not propio[i][0]]")],
    # 2.144.0: el resumen de una compactacion.
    "resumen-es-pedido": [(' and not r.get("isMeta") and not _es_resumen(r):', ' and not r.get("isMeta"):')],
    "resumen-abre-turno": [('r.get("isMeta") or _es_resumen(r):', 'r.get("isMeta"):')],
    "resumen-es-cierre": [("    if _es_resumen(r):", "    if False:")],
    "guard-resumen-abre-turno": [(' or r.get("isMeta") or r.get("isCompactSummary"):', ' or r.get("isMeta"):')],
    "guard-resumen-dispara": [(' and not r.get("isCompactSummary"):', ':')],
    # checkpoint-audit.py
    "audit-sin-paso-no-trabajado": [("            elif ajenos:", "            elif False:")],
    "audit-ilegible-afirma": [("            if propio is None:", "            if False:")],
    "audit-sin-otra-ventana": [("            if choques:", "            if False:")],
    # checkpoint-close-guard.sh
    "guard-sin-ajeno": [("        if avisos_ajeno:", "        if False:")],
    "guard-sin-transcript": [('                   + (["--transcript", tpath] if tpath else []), 60)',
                              "                   + [], 60)")],
    # 2.136.1: el recorrido rapido y el plazo del hook.
    "ajeno-convierte-todo": [("                        or marca.search(cruda)):", "                        or True):")],
    "ajeno-cierre-no-acaba": [("(cierre and b'\"user\"' in cruda)", "False")],
    "guard-sin-plazo": [("    queda = max(1.0, min(tope, PLAZO_S - (time.monotonic() - _INICIO_RELOJ)))", "    queda = tope")],
    "guard-calla-sin-tiempo": [("        if sin_tiempo:", "        if False:")],
    "guard-olvida-lento": [("            return [SIN_SALIDA] if pide_igual else []", "            return []")],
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
