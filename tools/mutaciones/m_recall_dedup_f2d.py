import io, sys
# F2d (2.133.0): deduplicacion de recall por sesion (recall_rank.py, recall-dedup.sh y sus llamantes).
# Cada mutacion rompe una pieza y su aserto de test-recall-dedup.sh tiene que caer.
#
# Uso: m_recall_dedup_f2d.py <fichero> <mutacion>
# Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF (regla 322).
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    # recall_rank.py
    "ventana-mas-uno": [("        vistos = {k: v for k, v in vistos.items() if turno - v < DEDUP_VENTANA}",
                         "        vistos = {k: v for k, v in vistos.items() if turno - v <= DEDUP_VENTANA}")],
    "sin-filtro": [("    top = [c for c in rank(units, prompt, k=k) if dedup_clave(c[3]) not in vistos]", "    top = rank(units, prompt, k=k)")],
    # Con reposicion (la del prototipo): entra la quinta en lugar de una callada. Medido: no ahorra bytes.
    "con-reposicion": [("    top = [c for c in rank(units, prompt, k=k) if dedup_clave(c[3]) not in vistos]",
                        "    top = [c for c in rank(units, prompt, k=99) if dedup_clave(c[3]) not in vistos][:k]")],
    # recall-dedup.sh
    "sin-sesion": [('  RECALL_DEDUP_ESTADO="$1/.3t-sess-$safe"', '  RECALL_DEDUP_ESTADO="$1/.3t-sess-todas"')],
    "limpia-todo": [("-name '.3t-sess-*' -type f -mtime +7 -exec rm -f {} +", "-name '.3t-sess-*' -type f -exec rm -f {} +")],
    # session-start.sh y pre-compact.sh
    "sin-reinicio-inicio": [('recall_dedup_reiniciar "$JSONL_DIR" limpiar', ":")],
    "sin-reinicio-compact": [("recall_dedup_reiniciar \"$HOME/.claude/projects/$(echo \"$CLAUDE_PROJECT_DIR\" | sed 's/[^A-Za-z0-9]/-/g')\"", ":")],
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
