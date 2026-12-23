import io, sys
# F2b (2.132.0): drift-gate.sh compara el conjunto que sella el compactador, lee fingerprints.json sin
# python y hace un solo stat. Cada mutacion rompe una pieza y su aserto de test-drift-nudge.sh cae.
#
# Uso: m_drift_gate_f2b.py <fichero> <mutacion>
# Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF (regla 322).
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    # El glob viejo: los archivos que no son indices vuelven a descuadrar el conteo.
    "glob-viejo": [('''  for _n in _pendientes.md _learnings.md _session-index.md _plans-index.md _research-index.md; do''',
                    '''  for _n in $(cd "$MEMORY_DIR" && ls _*.md 2>/dev/null); do''')],
    # Sin el conteo: una huella de un indice borrado no se ve.
    "sin-conteo": [('''  [ "$nh" -eq "$#" ] || return 1''', '''  :''')],
    # Sin la pertenencia: un indice nuevo que reemplaza a uno borrado (mismo conteo) no se ve.
    "sin-pertenencia": [('''    case "$claves" in *"|$rel|"*) ;; *) return 1 ;; esac''', '''    :''')],
    # Sin mtime: una escritura a mano no se ve.
    "sin-mtime": [('''    [ "$m" -ge "$FPM" ] && return 1''', '''    :''')],
    # Estricto en vez de mayor o igual: el empate del mismo segundo no se ve.
    "mtime-estricto": [('''    [ "$m" -ge "$FPM" ] && return 1''', '''    [ "$m" -gt "$FPM" ] && return 1''')],
    # Acepta cualquier linea: una linea basura no dispara.
    "acepta-basura": [('''      return 1
    fi
  done < "$FP"; }''', '''      :
    fi
  done < "$FP"; }''')],
    # Sin exigir el cierre: un archivo sin "}" final no dispara.
    "sin-cierre": [('''  [ "$ult" = "}" ] || return 1                         # truncado o vacio''', '''  :''')],
    # Cualquier valor como huella: un valor que no es sha256 no dispara.
    "hash-cualquiera": [('''\\"[0123456789abcdef]{64}\\"(,?)$''', '''\\"[^\\"]*\\"(,?)$''')],
    # Sin la caida a BSD: en macOS stat -c no existe y no habria mtime (aqui no discrimina; ver la lista).
    # Arreglo vacio bajo set -u.
    "arreglo-crudo": [('''${_P[@]+"${_P[@]}"}''', '''"${_P[@]}"''')],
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
