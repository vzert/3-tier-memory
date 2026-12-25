import io, sys
# Sub-indices de _learnings.md (plan-learnings-subindices, 2.134.0). Cada mutacion rompe una pieza y su
# aserto de test-learnings-subindices.sh tiene que caer.
#
# Uso: m_subindices.py <fichero> <mutacion>
# Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF (regla 322).
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    # learnings_layout.py: la deteccion
    "qr-nunca-partido": [("    return os.path.isfile(os.path.join(mem, QR))", "    return False")],
    "topics-nunca-partido": [("    return os.path.isfile(os.path.join(mem, TOPICS))", "    return False")],
    # journal-compact.py
    "fila-en-la-entrada": [("        atomic_write(tfpath, ilines)\n        return True", "        atomic_write(ipath, ilines)\n        return True")],
    "supersedes-indice-viejo": [("            quitar_qr = quickref_a_quitar(ilines, qp, retirada_ya, rel_mem(mem, qpath))\n        sec =",
                                 "            pass\n        sec =")],
    "protegidos-sin-sub": [("    out += [r for r in (learnings_layout.QR_REL, learnings_layout.TOPICS_REL) if os.path.isfile(os.path.join(mem, r))]",
                            "    pass")],
    # journal-guard.sh
    "guard-sin-sub": [('           or re.match(r"^_learnings[/\\\\](?:quick-reference|topics)\\.md$", rel))', "           )")],
    # partir-learnings.py
    "partir-sin-punteros": [('        entrada[at:at] = bloque', '        pass')],
    "juntar-duplica": [("                    if not t or clave_qr(jc, t) in vistos:", "                    if not t:")],
    "juntar-filas-duplica": [("                         and re.search(r\"\\[\\[learnings/([^\\]|#]+)\", l).group(1) not in hay]",
                              "                         ]")],
    # update-puente.py y su llamada en session-start.sh
    # 2.137.0: la rama partida vive en sustituciones() (4 espacios).
    "puente-ignora-partida": [("    elif partida and texto.count(NUEVO) == 1:", "    elif False:")],
    "arranque-sin-partida": [('  _PARTIDA=""; [ -f "${MEMORY_DIR:-}/_learnings/quick-reference.md" ] && _PARTIDA="--partida"', '  _PARTIDA=""')],
    # session-start.sh
    "reglas-hasta-related": [("  LEARNINGS_COUNT=$(awk 'tolower($0) ~ /^## quick reference/ {d=1; next} /^## / {d=0} d && /^([0-9]+\\.|[-*] )/ {n++} END {print n+0}' \"$f\" 2>/dev/null)",
                              "  LEARNINGS_COUNT=$(sed -n '/## Quick Reference/,/## Related/p' \"$f\" 2>/dev/null | grep -cE '^([0-9]+\\.|[-*] )')")],
}

p, nombre = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""
if nombre not in M:
    print(f"0 sust: mutacion desconocida {nombre}")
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
