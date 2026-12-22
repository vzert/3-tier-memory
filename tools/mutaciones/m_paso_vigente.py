import io, sys
# Auditoria de hilos y snippet de retomar (2.63.22). Cada mutacion apaga una pieza y su aserto tiene
# que caer: (1) snippet-vigente.py, el aviso al pegar un snippet viejo (paso cerrado, ficha mas
# nueva, marca `_retomar`, tarjeta del mod); (2) checkpoint-audit.py y checkpoint-close-guard.sh,
# el aviso al cerrar `snippet.paso_compartido`; (3) print-pendiente-opcional.py, el ➕ sin el
# respaldo del Alta mas nuevo (decision del usuario, d265-d266).
#
# Uso: m_paso_vigente.py <fichero> <mutacion>
# Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF (regla 322).
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    # snippet-vigente.py
    "vigente-sin-cerrado": [("            if c:", "            if False:")],
    "vigente-sin-ficha-nueva": [("        nuevas = fichas_nuevas(memory_dir, slug, pid, pa) if slug else []",
                                 "        nuevas = []")],
    "vigente-sin-marca": [("        if (m_ret and m_ret.group(1) not in nuevas", "        if (False")],
    "vigente-sin-tarjeta-mod": [("    m_mod = TARJETA_MOD.match(texto)", "    m_mod = None")],
    # p-4f193d27aa: `Proyecto:` delante de `Retomamos:` (seccion 13c).
    "vigente-sin-proyecto": [("    texto = pa._desde_retomamos(texto) or texto", "    texto = texto")],
    "vigente-comando-sin-proyecto": [("        if _es_snippet(pa._desde_retomamos(arg) or arg):", "        if _es_snippet(arg):")],
    "vigente-mismo-dia-sin-mtime": [("    if fecha_base and otro[:10] == fecha_base:", "    if False:")],
    # p-8a21c08256 / p-c711eabb05: el snippet como argumento de un comando, la marca que apunta a
    # una ficha mas vieja y el filtro rapido con tilde.
    "vigente-sin-comando": [("    m = pa.ARGS_COMANDO.search(prompt) or COMANDO.match(prompt)", "    m = None")],
    "vigente-comando-sin-marca": [("        if _es_snippet(pa._desde_retomamos(arg) or arg):",
                                   "        if True:")],
    "vigente-marca-sin-fecha": [("                and (not slug or posterior(memory_dir, slug, m_ret.group(1)))):",
                                 "                and True):")],
    # 2.74.1: stdin en UTF-8 aunque el hook llame `python3 -I` (Windows leia cp1252).
    "vigente-stdin-sin-utf8": [("for _flujo in (sys.stdin, sys.stdout, sys.stderr):",
                                "for _flujo in (sys.stdout, sys.stderr):")],
    "vigente-sh-sin-tilde": [("*'óximo paso:'*|*'u00f3ximo paso:'*|", "")],
    # checkpoint-audit.py
    "audit-sin-paso-compartido": [("        if compartido:", "        if False:")],
    "audit-compartido-cualquier-dia": [('fecha_ficha + "-*.md"', '"*.md"')],
    # checkpoint-close-guard.sh
    "guard-sin-compartido": [("        if avisos_compartido:", "        if False:")],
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
