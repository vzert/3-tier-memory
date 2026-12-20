import io, sys
# checkpoint-close-guard.sh reconoce la ficha que escribio un Bash (2.124.0). Cada mutacion apaga una
# pieza. Uso: m_guard_ficha.py <fichero> <mutacion>. Cada sustitucion calza EXACTAMENTE una vez.
M = {
    "sin-pwd": ('asigna = {"PWD": base, ', 'asigna = {'),
    "pwd-es-cwd": ('asigna = {"PWD": base, ', 'asigna = {"PWD": cwd, '),
    "sin-dolar-pwd": ('    return _RE_PWD.sub("${PWD}", cmd)', "    return cmd"),
    "sin-sello": ("if por_checkpoint and not fichas:", "if False:"),
    "sin-mtime": ("        if os.path.getmtime(f) < desde:", "        if False:"),
    "con-placeholder": ('if sec and sec.strip() and "<filled in Step 8>" not in sec else None', "if sec else None"),
    "calla-sin-ficha": ("    elif not reentrante and por_checkpoint and paso_8b:", "    elif False:"),
    "bloquea-a-mitad": ("    elif not reentrante and por_checkpoint and paso_8b:",
                        "    elif not reentrante and por_checkpoint:"),
}

p, nombre = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""
if nombre not in M:
    print(f"0 sust: mutacion desconocida {nombre}")
    sys.exit(0)
viejo, nuevo = M[nombre]
s = io.open(p, encoding="utf-8", newline="").read()
if s.count(viejo) != 1:
    print(f"0 sust de {nombre} (calza {s.count(viejo)} veces; se exige 1)")
    sys.exit(0)
io.open(p, "w", encoding="utf-8", newline="").write(s.replace(viejo, nuevo))
print(f"1 sust de {nombre}")
