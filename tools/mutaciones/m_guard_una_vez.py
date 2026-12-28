import io, sys
# F2 del plan de hilos (2.73.0) en checkpoint-close-guard.sh: el checkpoint se mira una vez
# (p-c42ead8e3d, p-66dd0052b6) y el trabajo posterior se avisa una vez por checkpoint (H6). Cada
# mutacion rompe una pieza y su aserto en test-checkpoint-close-guard.sh tiene que caer.
#
# Uso: m_guard_una_vez.py <fichero> <mutacion>
# Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF (regla 322).
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    "sin-corte": [
        ("if disparo and any(stop_final(r) for r in recs[ult_disparo + 1:]):", "if False:")],
    "final-con-errores": [
        ('return r.get("type") == "system" and r.get("subtype") == "stop_hook_summary" and not r.get("hookErrors")',
         'return r.get("type") == "system" and r.get("subtype") == "stop_hook_summary"')],
    "sin-aviso": [
        ("        hablo = bool(aviso_trabajo_posterior())", "        pass")],
    "aviso-repite": [
        ("if cierre is None or any(_avisado(r) for r in recs[ck + 1:]):", "if cierre is None:")],
    "marca-en-skill": [
        ('return txt.lstrip().startswith("Stop hook feedback") and MARCA_H6 in txt', "return MARCA_H6 in txt")],
    "fallido-cuenta": [
        ("aplicados = [tid for tid in usos if tid in con_result and tid not in fallidos]",
         "aplicados = [tid for tid in usos if tid in con_result]")],
    "ficha-no-tapa": [
        ("for tid in aplicados[ultima_ficha + 1:] if es_trabajo", "for tid in aplicados if es_trabajo")],
    "heredoc-sin-quitar": [
        ("                              _HEREDOC.sub(lambda m: m.group(1), cmd))", "                              cmd)")],
    "heredoc-come-apertura": [
        ("_HEREDOC.sub(lambda m: m.group(1), cmd)", '_HEREDOC.sub("\\n", cmd)')],
    "comillas-sin-quitar": [
        ("""        shell = _COMILLAS.sub(lambda m: "/tmp/x" if re.match(r"['\\"](?:/private)?/tmp/", m.group(0)) else "''",""",
         "        shell = (lambda f, t: t)(None,")],
    "comillas-sin-tmp": [
        ("""lambda m: "/tmp/x" if re.match(r"['\\"](?:/private)?/tmp/", m.group(0)) else "''",""", """"''",""")],
    "curl-cruza-tuberia": [
        (r"\bcurl\b[^\n|;&]*\s(?:-d", r"\bcurl\b[^\n]*\s(?:-d")],
    "codigo-sin-mirar": [
        ("or _CAMBIO_CODIGO.search(cmd))", ")")],
    "memoria-cuenta": [
        ("""if re.search(r"journal-(?:emit|compact)\\.py|(?:^|[\\s/\\"'=])memory/", sin_msg):""", "if False:")],
    "mensaje-git-excluye": [
        ("sin_msg = _MENSAJE_GIT.sub(\" \", cmd)", "sin_msg = cmd.replace(\"journal-compact\", \"journal-compact.py\")")],
    "goalspec-cuenta": [
        (r"(?:\.goalspec|scratchpad)(?:", r"(?:scratchpad)(?:")],
    "frontera-pendientes": [
        ("            if inicio + _k <= FRONTERA:", "            if False:")],
    "reentrante-repite": [
        ("if disparo and any(stop_final(r) for r in recs[ult_disparo + 1:]):",
         "if disparo and not reentrante and any(stop_final(r) for r in recs[ult_disparo + 1:]):")],
    "primer-checkpoint": [
        ("    ck = cks[-1]", "    ck = cks[0]")],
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
