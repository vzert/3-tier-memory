#!/bin/bash
# sella-huellas: no (solo escribe o borra su archivo de estado por sesion, fuera de memory/)
# 3-tier-memory plugin (2.133.0, F2d del plan de rendimiento): estado por sesion de la deduplicacion
# de recall. Lo sourcean recall.sh (para pasar la ruta a recall_rank.py), session-start.sh y
# pre-compact.sh (para reiniciarlo) y session-end.sh (para borrarlo).
#
# QUE HACE LA DEDUP. MEDIDO en 847 sesiones reales (replay offline, corridas-reales §6): el 52 % de
# los bytes de recall son lineas que ya se mostraron antes en la misma sesion. Con la dedup encendida,
# recall_rank.py quita de sus 4 mejores las que ya mostro; no pone otras en su lugar (con reposicion los
# bytes SUBIAN, medido en recall_rank.rank_dedup).
#   THREET_RECALL_DEDUP=1  ventana de 20 turnos: una linea vuelve a salir tras 20 prompts (-23 % en el
#                          replay del plan; -60 % simulado con los prompts de este repo).
#   THREET_RECALL_DEDUP=2  sin ventana: no vuelve hasta el reinicio (-41 %; -64 % simulado).
#   sin la variable, 0 u otro valor: APAGADA, la salida de siempre.
# APAGADA POR DEFECTO: cambia lo que ve el modelo y su efecto en la calidad NO esta medido. Decision 2
# de Victor (2026-12-20): primero un piloto de 14 dias en una cuenta.
#
# El estado (`~/.claude/projects/<proyecto>/.3t-sess-<sesion>`) se reinicia en SessionStart (cualquier
# source) y en PreCompact: tras compactar, el modelo ya no tiene lo que se le mostro. Si PreCompact no
# corriera, la ventana de 20 turnos acota el dano (una linea callada vuelve a salir). Se borra en
# SessionEnd; los de mas de 7 dias (sesiones que murieron sin SessionEnd) los borra el SessionStart.

# THREET_RECALL_DEDUP normalizado: 1, 2 o vacio (apagada).
recall_dedup_modo() {
  case "${THREET_RECALL_DEDUP:-}" in
    1|2) printf '%s' "$THREET_RECALL_DEDUP" ;;
    *) printf '' ;;
  esac
}

# Deja en RECALL_DEDUP_ESTADO la ruta del estado de esta sesion, o vacio si no hay session_id.
# $1 = carpeta de estado del proyecto. Lee session_id como rule-reinject-count.sh (F2a): anclado al
# inicio del JSON, y si no, con python.
recall_dedup_ruta() {
  local sid="" safe
  RECALL_DEDUP_ESTADO=""
  if [[ "${_HOOK_INPUT:0:512}" =~ ^\{[[:space:]]*\"session_id\"[[:space:]]*:[[:space:]]*\"([^\"\\]+)\" ]]; then
    sid="${BASH_REMATCH[1]}"
  else
    sid=$(printf '%s' "${_HOOK_INPUT:-}" | python3 -c "import json,sys;print(json.load(sys.stdin).get('session_id',''))" 2>/dev/null)
  fi
  [ -n "$sid" ] || return 0
  case "$sid" in
    *[!ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-]*)
      safe=$(printf '%s' "$sid" | LC_ALL=C tr -c 'A-Za-z0-9_-' '-') ;;
    *) safe="$sid" ;;
  esac
  RECALL_DEDUP_ESTADO="$1/.3t-sess-$safe"
}

# Borra el estado de esta sesion. $1 = carpeta de estado; $2 = "limpiar" borra tambien los de mas de
# 7 dias. Sin estado no hace nada (ni un fork): con la dedup apagada no existe ninguno.
recall_dedup_reiniciar() {
  recall_dedup_ruta "$1"
  if [ -n "$RECALL_DEDUP_ESTADO" ] && [ -e "$RECALL_DEDUP_ESTADO" ]; then
    rm -f "$RECALL_DEDUP_ESTADO" 2>/dev/null
  fi
  if [ "${2:-}" = limpiar ]; then
    local hay
    for hay in "$1"/.3t-sess-*; do
      [ -e "$hay" ] && { find "$1" -maxdepth 1 -name '.3t-sess-*' -type f -mtime +7 -exec rm -f {} + 2>/dev/null; }
      break
    done
  fi
  return 0
}
