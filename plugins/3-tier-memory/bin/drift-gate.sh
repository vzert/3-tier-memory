#!/bin/bash
# sella-huellas: no (compuerta de solo lectura; el sellado real lo hace journal-compact.py
# --check-drift, invocado desde aqui, que ya declara el suyo)
# Compuerta barata + disparo de `journal-compact.py --check-drift`, usada por
# bin/journal-drift-nudge.sh (UserPromptSubmit, v2.24.0) — la entrega REAL del aviso.
#
# HASTA 2.24.1 tambien la llamaba bin/bash-journal-nudge.sh en su PostToolUse de Bash. Se quito:
# ese PostToolUse corre en el MISMO turno que la escritura a mano, antes de que exista el turno
# siguiente donde journal-drift-nudge.sh entrega de verdad — y `--check-drift` resella la linea
# base al detectar. Ganaba la carrera y se comia el aviso sin que nadie lo viera. Ver la nota
# grande en bash-journal-nudge.sh y bin/test-drift-nudge.sh para la prueba del orden real.
#
# Sigue siendo un fichero aparte (no inline en journal-drift-nudge.sh) porque session-start.sh
# tiene su propia llamada a --check-drift con su propia compuerta (SessionStart, no PostToolUse:
# no comparte el problema de entrega) y separar deteccion barata de disparo evita una tercera
# copia si algun dia hace falta.
#
# Uso: `source drift-gate.sh` y luego `drift_gate_check "$MEMORY_DIR" "$(dirname "$0")"`.
# Imprime lo que `--check-drift` imprima (puede ser nada) y no hace nada mas — el llamador decide
# que hacer con la salida; journal-drift-nudge.sh la deja pasar a stdout y hace `exit 0` despues.
# 0 = nada que mirar (huellas legibles, mismo conjunto, ningun indice con mtime >= el sello).
# 1 = hay que correr --check-drift. Ante cualquier duda, 1.
_drift_gate_quieto() {
  local FP="$1" MEM="$2"; shift 2
  local linea clave claves="|" nh=0 ult="" primera=1 coma_ok=1
  # Forma exacta de json.dump(indent=1, sort_keys=True): "{", ' "clave": "<64 hex>",' ..., "}".
  # Un `{}` valido (todo borrado y resellado) tambien vale: el conteo de abajo decide.
  { while IFS= read -r linea || [ -n "$linea" ]; do
    if [ "$primera" = 1 ]; then
      primera=0
      [ "$linea" = "{}" ] && { ult="}"; continue; }
      [ "$linea" = "{" ] || return 1
      continue
    fi
    [ "$ult" = "}" ] && return 1                       # algo despues del cierre
    if [ "$linea" = "}" ]; then ult="}"; continue; fi
    [ "$coma_ok" = 1 ] || return 1                     # la clave anterior no llevaba coma y no era la ultima
    if [[ "$linea" =~ ^\ \"([^\"\\]+)\":\ \"[0123456789abcdef]{64}\"(,?)$ ]]; then
      clave="${BASH_REMATCH[1]}"
      [ -n "${BASH_REMATCH[2]}" ] || coma_ok=0
      case "$claves" in *"|$clave|"*) return 1 ;; esac   # clave repetida: no es lo que escribe json.dump
      claves="$claves$clave|"; nh=$((nh + 1)); ult="clave"
    else
      return 1
    fi
  done < "$FP"; } 2>/dev/null   # en un grupo: el < se abre antes que el 2>/dev/null (ver rule-reinject-nudge.sh)
  [ "$ult" = "}" ] || return 1                         # truncado o vacio
  [ "$primera" = 0 ] || return 1
  # La ultima clave no lleva coma; si la lleva, el JSON es invalido.
  [ "$nh" -eq 0 ] || [ "$coma_ok" = 0 ] || return 1
  [ "$nh" -eq "$#" ] || return 1
  local rel
  for rel in "$@"; do
    case "$claves" in *"|$rel|"*) ;; *) return 1 ;; esac
  done
  # mtimes: UNA llamada a stat con el nombre, para no depender del orden ni de un archivo que falte.
  local out
  local -a rutas=("$FP")
  for rel in "$@"; do rutas+=("$MEM/$rel"); done
  out=$(stat -c '%Y %n' "${rutas[@]}" 2>/dev/null)
  case "${out%%[!0-9]*}" in '') out=$(stat -f '%m %N' "${rutas[@]}" 2>/dev/null) ;; esac
  local FPM="" m nombre
  while IFS= read -r linea; do
    m="${linea%% *}"; nombre="${linea#* }"
    case "$m" in ''|*[!0-9]*) continue ;; esac
    [ "$nombre" = "$FP" ] && { FPM="$m"; continue; }
  done <<< "$out"
  case "$FPM" in ''|*[!0-9]*) return 1 ;; esac         # sin mtime del sello: mirar
  while IFS= read -r linea; do
    m="${linea%% *}"; nombre="${linea#* }"
    case "$m" in ''|*[!0-9]*) continue ;; esac         # sin mtime: se salta, como antes
    [ "$nombre" = "$FP" ] && continue
    [ "$m" -ge "$FPM" ] && return 1
  done <<< "$out"
  return 0
}

drift_gate_check() {
  local MEMORY_DIR="$1" BINDIR="$2"
  local FP="$MEMORY_DIR/.journal/fingerprints.json"
  [ -f "$FP" ] || return 0
  # 2.133.0 (F2b del plan de rendimiento): la compuerta mira EL MISMO conjunto que sella el
  # compactador (`indices_protegidos` de journal-compact.py: los 5 indices fijos que existen y
  # pendientes/AAAA-MM.md), no `_*.md` + `pendientes/2*.md`. MEDIDO en la memoria real mas grande
  # (2026-12-21): 15 archivos en el glob viejo contra 13 huellas, porque `_efficacy-notes.md` y
  # `pendientes/2026-05-archived-trackA.md` no son indices; el conteo nunca cuadraba y la compuerta
  # lanzaba `--check-drift` en CADA mensaje (387 ms y 82 procesos en la copia XL).
  #   - Conjunto de claves de fingerprints.json = conjunto protegido, o se dispara. Cubre el indice
  #     borrado (huella sin archivo) y el indice nuevo sin sellar (archivo sin huella).
  #   - fingerprints.json se lee sin python. Lo escribe `json.dump(indent=1, sort_keys=True)`: una
  #     clave por linea. Cualquier otra forma (truncado, vacio, JSON invalido, CRLF, otro valor que un
  #     sha256) dispara: la compuerta falla hacia mirar, nunca hacia callar (p-a81f782ab4).
  #   - Un solo `stat` para todos los archivos (antes uno por archivo). Se conserva la exigencia de
  #     salida entera y la comparacion `>=`: `find -newer` exige marca ESTRICTAMENTE posterior y en un
  #     sistema con mtime de 1 s una escritura en el mismo segundo que el sellado empata. GNU se prueba
  #     primero (BSD no tiene `-c`); historia completa: bash-journal-nudge.sh, ronda 6.
  local -a _P=()
  local _n _f
  for _n in _pendientes.md _learnings.md _session-index.md _plans-index.md _research-index.md; do
    [ -f "$MEMORY_DIR/$_n" ] && _P+=("$_n")
  done
  # Sub-indices de una memoria partida (plan-learnings-subindices), en el orden de indices_protegidos.
  for _n in _learnings/quick-reference.md _learnings/topics.md; do
    [ -f "$MEMORY_DIR/$_n" ] && _P+=("$_n")
  done
  for _f in "$MEMORY_DIR"/pendientes/[0123456789][0123456789][0123456789][0123456789]-[0123456789][0123456789].md; do
    [ -f "$_f" ] && _P+=("pendientes/${_f##*/}")
  done
  # ${_P[@]+...}: un arreglo vacio bajo `set -u` es "unbound variable" en el bash 3.2 de macOS.
  _drift_gate_quieto "$FP" "$MEMORY_DIR" ${_P[@]+"${_P[@]}"} && return 0
  # `HUMAN-EVENT: <slug>` (p-bd9a53b794) es un rotulo interno para session-start.sh; se filtra
  # aqui por la misma razon que en recall.sh — journal-drift-nudge.sh (el unico llamante real)
  # pasa esta salida cruda a UserPromptSubmit, solo agente, y el rotulo no tiene a donde escalar.
  python3 "$BINDIR/journal-compact.py" --memory-dir "$MEMORY_DIR" --check-drift 2>/dev/null | grep -v '^HUMAN-EVENT: '
  return 0
}
