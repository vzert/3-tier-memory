import io, sys
# F2a (2.133.0): rule-reinject-count.sh y rule-reinject-nudge.sh leen session_id sin python y codifican
# la carpeta sin sed. Cada mutacion rompe una pieza y su aserto de test-rule-reinject.sh tiene que caer.
#
# Uso: m_reinject_f2a.py <fichero> <mutacion>
# Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF (regla 322).
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
ANCLA = '''if [[ "${_HOOK_INPUT:0:512}" =~ ^\\{[[:space:]]*\\"session_id\\"'''
M = {
    # Sin el ancla ^\{ un session_id anidado antes de la clave de verdad gana.
    "sin-ancla": [(ANCLA, '''if [[ "${_HOOK_INPUT:0:512}" =~ \\"session_id\\"''')],
    # Sin la caida al python, un JSON que no empieza por session_id deja de contar.
    "sin-caida": [('''  SESSION_ID=$(printf '%s' "$_HOOK_INPUT" | python3 -c "import json,sys;print(json.load(sys.stdin).get('session_id',''))" 2>/dev/null)''',
                   '''  SESSION_ID=""''')],
    # Siempre por bash: con en_US.UTF-8 una ruta con acentos da otra carpeta que el sed de antes.
    "enc-siempre-bash": [('''  if [ "$_chars" = "$_bytes" ]; then''', '''  if true; then''')],
    # Id sin tr: un id con barra o espacio da otro nombre de archivo.
    "safe-crudo": [('''    SAFE_ID=$(printf '%s' "$SESSION_ID" | LC_ALL=C tr -c 'A-Za-z0-9_-' '-') ;;''', '''    SAFE_ID="$SESSION_ID" ;;''')],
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
