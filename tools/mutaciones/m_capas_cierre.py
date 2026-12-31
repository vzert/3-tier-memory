import io, sys
# Las capas y los emojis del cierre de /checkpoint-3t (2.44.0). Cada mutacion apaga una pieza y su
# aserto tiene que caer: la capa ➕ solo en el caso 5, la capa 🔔 solo con `_revisar` igual a hoy y
# una sola, el snippet con su cabecera 🔁, el calendario sin fence, el hook exigiendo las cabeceras
# desde el corte, y el audit pidiendo un pendiente a cada recomendacion de research sin marcar.
#
# Uso: m_capas_cierre.py <fichero> <mutacion>
# Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF (regla 322). Excepcion:
# cabecera-siempre-cierre lleva un "\n"; en CRLF calza 0 veces y sale SIN PROBAR, nunca en falso.
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    # checkpoint-audit.py, 2.147.0: con vencidos mencionados no dice que ninguno vence.
    "vencidos-niega": [("todos mencionados en la ficha\" if n_venc else", "todos mencionados en la ficha\" if False else")],
    # print-pendiente-opcional.py
    # 2.70.0: la capa ➕ ya no sale; apagar la salida temprana la vuelve a imprimir (su cabecera).
    "capa3-vuelve": [("    if not hoy_:", "    if False:")],
    "hoy-incluye-vencidos": [
        ("hoy_ = sorted([p for p in vivos if p[4] == hoy],",
         "hoy_ = sorted([p for p in vivos if p[4] and p[4] <= hoy],")],
    "hoy-sin-tope": [
        ("cabecera, elegidos = CABECERA_HOY, hoy_[:1]", "cabecera, elegidos = CABECERA_HOY, hoy_[:2]")],
    # print-como-retomar.py
    "sin-cabecera-retomar": [
        ("        print(cabecera)", "        pass")],
    # 2.135.0 (sesion f4583cc3): «Siguiente sesion» solo con --cierre, traspaso siempre de OTRO hilo.
    "cabecera-siempre-cierre": [("    if cierre:\n        return CABECERA, LINEA_CASO5", "    if True:\n        return CABECERA, LINEA_CASO5")],
    "traspaso-ignorado": [("    if es_traspaso(text):", "    if False:")],
    # checkpoint-close-guard.sh
    "guard-exige-traspaso": [("fichas = [f for f in fichas if not ajena_o_traspaso(f)]", "fichas = list(fichas)")],
    "guard-sin-modo-cierre": [('+ (["--cierre"] if por_checkpoint else []) + [ficha],', '+ [ficha],')],
    # El otro --cierre del hook: el del comando que pide cuando 8b corrio y no reconoce la ficha.
    "guard-8b-sin-cierre": [('"--cierre <ruta absoluta de tu ficha>`', '"<ruta absoluta de tu ficha>`')],
    # print-recordatorios.py
    "calendario-con-fence": [
        ("if not FENCE_LINEA.match(l) and not LEGADO.match(l)]", "if not LEGADO.match(l)]")],
    # checkpoint-close-guard.sh
    "emoji-no-exigido": [
        ("nueva = bool(m_fecha and m_fecha.group(1) >= CORTE_CAPAS)", "nueva = False")],
    "cabecera-rfind": [
        ("_j = inicio_revision(_todo)", "_j = _todo.rfind(REVISION_CABECERA)")],
    "fences-sin-control": [
        ("            if fences > permitidos:", "            if False:")],
    "fence-sin-cita": [
        ('fences = len(re.findall(r"(?m)^[ \\t>]*(?:`{3,}|~{3,})"', 'fences = len(re.findall(r"(?m)^[ \\t]*(?:`{3,}|~{3,})"')],
    # checkpoint-audit.py
    "reco-sin-dueno-pasa": [
        ('pendientes_reco.append((r, "sin pendiente que la lleve", l.strip()))', "pass")],
    # checkpoint-audit.py, 2.138.0: la razon de guardar un pendiente nuevo.
    "guardado-razon-apagado": [("            if sin_razon:", "            if False:")],
    "guardado-razon-ajenos": [("                if not set(ID_PENDIENTE.findall(s_l)) & set(nacidos):", "                if False:")],
    "guardado-razon-toda-la-linea": [("                cola = s_l[m_d.end():]", "                cola = s_l")],
    "guardado-razon-placeholder": [('                if not [r for r in razones if not RAZON_VACIA.fullmatch(r)]:', '                if not [r for r in razones if r]:')],
    "guardado-razon-motivo-placeholder": [('(?:no se pudo hacer ahora:?)?\\s*(?:<[^>]*>)?', '(?:<[^>]*>)?')],
    # checkpoint-close-guard.sh, 2.136.0 (d226): fuera de un /checkpoint-3t, cerrar un pendiente citado avisa.
    "guard-estado-siempre-bloquea": [("    if viejas and (por_checkpoint or disparo):", "    if viejas:")],
    "guard-estado-sin-aviso": [("    if aviso_estado and not hablo:", "    if False:")],
    "guard-antes-de-terminar-siempre": [('        cuando = "antes de terminar" if por_checkpoint else "y luego sigue con tu tarea"',
                                         '        cuando = "antes de terminar"')],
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
