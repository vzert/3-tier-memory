#!/usr/bin/env bash
# Cada comprobacion editada por portabilidad tiene que FALLAR cuando su codigo se rompe.
#
# Por que existe: el 2026-09-12 se editaron media docena de asertos para que corrieran en Linux y
# en Git Bash —comparar rutas en vez de cadenas, contar CR por bytes en vez de con `grep`, un
# digest portable, un CONTROL reescrito—. Un adversario dio `unfalsified` sobre "no se debilito
# ninguna comprobacion" porque su sandbox no podia mutar nada, y tenia razon en no darlo por bueno:
# un aserto editado que nunca se ha visto fallar no se ha visto funcionar. Dos de las mutaciones de
# la primera pasada no se aplicaron por suposiciones mias sobre el fuente, y de haberme quedado ahi
# habria concluido "vacuo" sobre asertos que si discriminan.
#
# De ahi la regla del arnes: si la suite NO cae, primero se mira si la mutacion llego a aplicarse.
# Cada mutador imprime cuantas sustituciones hizo; CERO significa SIN PROBAR, no aprobado.
#
# Uso:  tools/mutation-check.sh        (exit 0 = todas discriminan)
#       MUT_SOLO='<regex ERE>' tools/mutation-check.sh   solo los casos cuya etiqueta casa
#       (p-3a58571ac9). Sirve para ver caer los casos nuevos sin correr los 440; la corrida completa
#       sigue siendo la que vale antes de un PR. Si no casa con ningun caso, sale con error: un
#       "DISCRIMINAN (de 0)" pareceria verde sin haber probado nada.
#       MUT_PARTE=i/M   solo la parte i (desde 0) de M: el CI reparte los casos entre maquinas.
#       MUT_CLASE=plugin|tools   solo los caso() o solo los caso_tools().
#       MUT_ENTERA=1    corre cada suite entera: ni para al caer su aserto ni usa copias recortadas.
# Entra en el runner, y un arnes que nadie corre se pudre. En serie tardaba 41 min en ubuntu con 236
# casos (2026-10-14; ~2,5 min con 24 el 2026-09-29): el CI lo reparte en varias maquinas
# (MUT_PARTE) y cada suite para al caer su aserto (tools/corta-al-caer.py). Si una mutacion deja de aplicarse porque el fuente cambio, esto se pone ROJO con
# "SIN PROBAR" y hay que actualizar el mutador — no es ruido, es que el arnes dejo de verificar lo
# que dice verificar, que es el fallo que este fichero existe para evitar.
#
# sella-huellas: no (trabaja sobre copias en temporales)
set -u
cd "$(cd "$(dirname "$0")/.." && pwd)" || exit 2
# Una corrida por maquina, con el mismo candado que tools/run-tests.sh (p-4be2b6ea23): lanzado solo,
# junto a otro o junto a una corrida completa, cargaba la maquina igual que dos suites a la vez.
# Solo, se relanza dentro de `run-tests.sh --con-candado`. Dentro de una corrida que ya lo tiene
# (run-tests, o una tanda de abajo) no lo pide: se esperaria a si mismo. Dentro = el pid que exporto
# quien lo tomo es el del candado, y es un antecesor de este proceso. Una variable heredada sola no
# basta: test-run-tests corre copias con su propio candado DENTRO del runner real, y la del runner no
# casa con el de la prueba; un candado abandonado (kill -9) con el pid de una corrida muerta no es de
# nadie; y un candado con el pid de un proceso vivo ajeno, con ese pid en la variable, tampoco
# (adversario externo, ronda 2). Un pid 0 o no numerico no vale (`kill -0 0` sale 0).
# 0 si el pid $1 es un antecesor de este proceso. ppid: /proc/<pid>/ppid en Git Bash (MSYS), donde
# ps no tiene -o; `ps -o ppid=` en macOS y Linux. Si no se puede leer, no es antecesor: se relanza.
es_antecesor() {
  local p=$$ i=0
  while [ "$i" -lt 64 ] && [ "$p" -gt 1 ] 2>/dev/null; do
    [ "$p" = "$1" ] && return 0
    if [ -r "/proc/$p/ppid" ]; then p=$(cat "/proc/$p/ppid" 2>/dev/null)
    else p=$(ps -o ppid= -p "$p" 2>/dev/null | tr -d ' '); fi
    i=$(( i + 1 ))
  done
  return 1
}
if [ "$(cat "$(bash tools/run-tests.sh --ruta-candado)/pid" 2>/dev/null)" != "${RUN_TESTS_CANDADO_DUENO:-ninguno}" ] \
   || ! [ "${RUN_TESTS_CANDADO_DUENO:-0}" -gt 0 ] 2>/dev/null \
   || ! es_antecesor "${RUN_TESTS_CANDADO_DUENO:-}"; then
  # Relanzado una vez (su padre es el run-tests al que se paso) y aun no lo ve: run-tests no lo tomo.
  # Relanzarse otra vez era una cadena sin fin de procesos: con la mutacion sin-candado de run-tests,
  # 1752 en 25 s (adversario, 2.63.1). Sale con error.
  if [ "${MUT_RELANZADO:-}" = "$PPID" ]; then
    echo "ERROR mutation-check: relanzado por run-tests.sh --con-candado y no veo su candado; no me relanzo otra vez." >&2
    exit 2
  fi
  export MUT_RELANZADO=$$
  exec bash tools/run-tests.sh --con-candado bash tools/mutation-check.sh "$@"
fi
# --- hasta aqui el candado: test-run-tests.sh corta aqui su copia de este script ---
# Cada caso copia bin/ en un mktemp: matar el arnes a mitad dejaba esas copias en el temporal del
# sistema (p-292d06c4c0). Dentro de run-tests ya va anidado y no hace nada.
[ -f tools/tmp-propio.sh ] && . tools/tmp-propio.sh && tmp_propio_avisos
SRC="plugins/3-tier-memory/bin"
# Suites largas que se corren recortadas a la seccion de su aserto (tools/recorta-suite.py). La carpeta
# es de toda la corrida: las tandas la heredan y comparten los recortes.
RECORTA="test-checkpoint-close-guard.sh"
[ -n "${RECORTES:-}" ] || { RECORTES=$(mktemp -d); export RECORTES; }
MUT="tools/mutaciones"
CORTA="${CORTA:-$PWD/tools/corta-al-caer.py}"   # para la suite al caer su aserto
case "${MUT_CLASE:-}" in ''|plugin|tools) ;; *) echo "ERROR mutation-check: MUT_CLASE=$MUT_CLASE no es plugin ni tools" >&2; exit 2 ;; esac
PARTE="${MUT_PARTE:-0/1}"
if ! printf '%s' "$PARTE" | grep -qE '^[0-9]+/[1-9][0-9]*$' || [ "${PARTE%/*}" -ge "${PARTE#*/}" ]; then
  echo "ERROR mutation-check: MUT_PARTE=$PARTE no es i/M con i < M" >&2; exit 2
fi
PEND=0; TOTAL=0

# Tandas en paralelo (MUT_JOBS=N). Por que: con 227 casos en serie el arnes paso de ~2,5 min a 41 min
# en ubuntu y 2 h en Windows: era el 90 % del CI (corrida 38614552222, 2026-10-14). Cada caso ya
# trabaja en su propio mktemp, asi que se reparten por turno: la tanda k corre los casos k, k+N...
# Sin MUT_JOBS (o con 1) corre en serie, como siempre. Los titulos de seccion salen una vez por tanda.
JOBS="${MUT_JOBS:-1}"
case "$JOBS" in ''|*[!0-9]*|0) JOBS=1 ;; esac
if [ "$JOBS" -gt 1 ] && [ -z "${MUT_SHARD:-}" ]; then
  W=$(mktemp -d); k=0
  while [ "$k" -lt "$JOBS" ]; do
    # Con MUT_PARTE=i/M, las tandas de esta maquina son las i, i+M, i+2M... de M*JOBS.
    MUT_TANDA=1 MUT_SHARD="$(( k * ${PARTE#*/} + ${PARTE%/*} ))/$(( JOBS * ${PARTE#*/} ))" bash "$0" > "$W/$k" 2>&1 &
    k=$(( k + 1 ))
  done
  wait
  P=0; T=0; k=0; MALAS=0
  while [ "$k" -lt "$JOBS" ]; do
    echo "== tanda $(( k + 1 )) de $JOBS =="
    ult=$(tail -1 "$W/$k" | tr -d '\r')
    sed '$d' "$W/$k"
    # La ultima linea de cada tanda es su resumen. Otra cosa = la tanda murio a mitad: FALLA.
    if n=$(printf '%s' "$ult" | sed -nE 's/^LAS EVALUABLES DISCRIMINAN \(de ([0-9]+)\)$/\1/p') && [ -n "$n" ]; then
      T=$(( T + n ))
    elif printf '%s' "$ult" | grep -qE '^SIN ACLARAR: [0-9]+ de [0-9]+$'; then
      P=$(( P + $(printf '%s' "$ult" | sed -E 's/^SIN ACLARAR: ([0-9]+) de.*/\1/') ))
      T=$(( T + $(printf '%s' "$ult" | sed -E 's/.* de ([0-9]+)$/\1/') ))
    else
      echo "  !! la tanda $(( k + 1 )) no termino con su resumen: «${ult}»"; MALAS=$(( MALAS + 1 ))
    fi
    k=$(( k + 1 ))
  done
  rm -rf "$W"
  echo
  if [ "$MALAS" -gt 0 ]; then echo "TANDAS ROTAS: $MALAS de $JOBS"; exit 1; fi
  if [ "$T" -eq 0 ] && [ -n "${MUT_SOLO:-}" ]; then echo "MUT_SOLO NO CASA CON NINGUN CASO: «${MUT_SOLO}»"; exit 1; fi
  if [ "$T" -eq 0 ]; then echo "NINGUN CASO QUE CORRER"; exit 1; fi
  if [ "$P" -eq 0 ]; then echo "LAS EVALUABLES DISCRIMINAN (de $T)"; else echo "SIN ACLARAR: $P de $T"; fi
  exit $(( P > 0 ))
fi
[ -z "${MUT_PARTE:-}" ] || MUT_SHARD="${MUT_SHARD:-$PARTE}"
IDX=-1
# Dentro de una tanda: 0 si este caso le toca, 1 si es de otra.
mio() {
  IDX=$(( IDX + 1 ))
  [ -z "${MUT_SHARD:-}" ] && return 0
  [ $(( IDX % ${MUT_SHARD#*/} )) -eq "${MUT_SHARD%/*}" ]
}
# 0 si el caso entra en MUT_SOLO (o no hay filtro). Va DESPUES de mio(): el reparto por tandas
# sigue contando todos los casos, asi que el filtro no cambia que tanda corre cada uno.
solo() {
  [ -z "${MUT_SOLO:-}" ] && return 0
  printf '%s\n' "$1" | grep -qE -- "$MUT_SOLO"
}

caso() {  # etiqueta | fichero a mutar | mutador | suite | aserto que DEBE caer | [arg del mutador]
  [ "${MUT_CLASE:-plugin}" = plugin ] || return 0
  mio || return 0
  solo "$1" || return 0
  local et="$1" f="$2" m="$3" suite="$4" espera="$5" arg="${6:-}"
  local D; D=$(mktemp -d)/bin; mkdir -p "$D"; cp "$SRC"/* "$D/" 2>/dev/null
  # templates/ y commands/ junto a bin/, como en el plugin: test-project-dir-fallback.sh recorre el
  # arbol real (seccion H) y sin ellos caia en CADA copia, mutada o no. Con la suite en rojo de
  # base, "NO ... vacuo" no podia salir nunca y solo el filtro de `espera` separaba los casos.
  cp -R "$SRC/../templates" "$SRC/../commands" "$(dirname "$D")/" 2>/dev/null
  # bin/fixtures/ (carpeta): `cp "$SRC"/*` solo copia ficheros, y test-checkpoint-close-guard.sh lee
  # sus transcripts de ahi. Sin ella esa suite caia sin mutar y el control salia "cae" (2.43.0).
  cp -R "$SRC/fixtures" "$D/" 2>/dev/null
  TOTAL=$(( TOTAL + 1 ))
  local n; n=$(python3 "$MUT/$m" "$D/$f" ${arg:+"$arg"} 2>&1)
  case "$n" in
    0\ *) printf '  ?? %-30s LA MUTACION NO SE APLICO (%s) -> SIN PROBAR\n' "$et" "$n"
          PEND=$(( PEND + 1 )); rm -rf "$(dirname "$D")"; return ;;
  esac
  local out rc rec=""
  # Primero la copia corta. Solo se le cree un «cae»: si no cae en ella, decide la suite entera.
  if [ -z "${MUT_ENTERA:-}" ] && [ "$f" != "$suite" ]; then
    case " ${RECORTA:-} " in *" $suite "*)
      rec=$(python3 tools/recorta-suite.py "$SRC/.." "$suite" "$espera" "$RECORTES") ;;
    esac
  fi
  if [ -n "$rec" ] && cp "$rec" "$D/recorte-$suite"; then
    out=$(cd "$D" && python3 "$CORTA" "$espera" bash "$D/recorte-$suite" 2>&1); rc=$?
    rm -f "$D/recorte-$suite"
    printf '%s' "$out" | grep -qiE "(FAIL|FALLA).*${espera}" && [ "$rc" -ne 0 ] || rec=""
  fi
  [ -n "$rec" ] || { out=$(cd "$D" && python3 "$CORTA" "$espera" bash "$D/$suite" 2>&1); rc=$?; }
  # Un aserto SALTADO no es un aserto vacuo: no llego a correr. En Git Bash el caso "sin jq" se
  # salta porque un `bash.exe` con el PATH reducido no encuentra sus DLL, asi que ahi no hay nada
  # que mutar. Confundir "no evaluable aqui" con "no discrimina" seria acusar al aserto de algo
  # que no hizo — el mismo error que este arnes existe para no cometer. (CI, 2026-09-12.)
  # Pero si el aserto cayo (FALLA con su texto), cuenta como caido aunque haya SKIP: un SKIP no tapa
  # un fallo real (p-984862c40d; la misma regla que caso_tools desde 2.63.6).
  if printf '%s' "$out" | grep -qiE "SKIP.*${espera}" \
     && ! printf '%s\n' "$out" | grep -qiE "(FAIL|FALLA).*${espera}"; then
    printf '  -- %-30s no evaluable aqui: %s\n' "$et" \
      "$(printf '%s' "$out" | grep -iE "SKIP.*${espera}" | head -1 | sed 's/^ *//')"
    rm -rf "$(dirname "$D")"; return
  fi
  if [ "$rc" -eq 0 ]; then
    printf '  NO %-30s la suite NO cae (%s) -> el aserto es vacuo\n' "$et" "$n"; PEND=$(( PEND + 1 ))
  elif printf '%s' "$out" | grep -qiE "(FAIL|FALLA).*${espera}"; then
    printf '  ok %-30s cae por «%s» (%s)%s\n' "$et" "$espera" "$n" "${rec:+ [recorte]}"
  else
    printf '  ~~ %-30s cae, pero NO por «%s» (%s)\n' "$et" "$espera" "$n"
    printf '%s' "$out" | grep -iE '^\s*(FAIL|FALLA)' | head -2 | sed 's/^/        /'
    PEND=$(( PEND + 1 ))
  fi
  rm -rf "$(dirname "$D")"
}

# Igual que caso(), pero para un script de tools/ (no de bin/): muta una copia de tools/<f> y corre
# la suite de tools/ con RUN_TESTS (u otra variable, la 7a) apuntando a la copia.
caso_tools() {  # etiqueta | fichero de tools/ | mutador | suite de tools/ | aserto | arg | [variable]
  [ "${MUT_CLASE:-tools}" = tools ] || return 0
  mio || return 0
  solo "$1" || return 0
  local et="$1" f="$2" m="$3" suite="$4" espera="$5" arg="${6:-}" var="${7:-RUN_TESTS}"
  local D; D=$(mktemp -d); cp "tools/$f" "$D/$f"
  TOTAL=$(( TOTAL + 1 ))
  local n; n=$(python3 "$MUT/$m" "$D/$f" ${arg:+"$arg"} 2>&1)
  case "$n" in
    0\ *) printf '  ?? %-30s LA MUTACION NO SE APLICO (%s) -> SIN PROBAR\n' "$et" "$n"
          PEND=$(( PEND + 1 )); rm -rf "$D"; return ;;
  esac
  local out rc; out=$(env "$var=$D/$f" python3 "$CORTA" "$espera" bash "tools/$suite" 2>&1); rc=$?
  # Como en caso(): una linea `SKIP ... <aserto>` dice que ese aserto no se evalua aqui. Faltaba, y en
  # ubuntu la mutacion del TZ (la hora sale de /proc) salia como aserto vacuo (adversario, 2.63.6).
  # Mayusculas y al inicio de la linea: un "skip" dentro de otro aserto no cuenta. Y si el aserto
  # cayo (FALLA con su texto), cuenta como caido aunque haya SKIP: un SKIP no tapa un fallo real
  # (adversario externo, ronda 3).
  if printf '%s\n' "$out" | grep -qE "^ *SKIP .*${espera}" \
     && ! printf '%s' "$out" | grep -qiE "(FAIL|FALLA).*${espera}"; then
    printf '  -- %-30s no evaluable aqui: %s\n' "$et" \
      "$(printf '%s\n' "$out" | grep -E "^ *SKIP .*${espera}" | head -1 | sed 's/^ *//')"
    rm -rf "$D"; return
  fi
  if [ "$rc" -eq 0 ]; then
    printf '  NO %-30s la suite NO cae (%s) -> el aserto es vacuo\n' "$et" "$n"; PEND=$(( PEND + 1 ))
  elif printf '%s' "$out" | grep -qiE "(FAIL|FALLA).*${espera}"; then
    printf '  ok %-30s cae por «%s» (%s)\n' "$et" "$espera" "$n"
  else
    printf '  ~~ %-30s cae, pero NO por «%s» (%s)\n' "$et" "$espera" "$n"
    printf '%s' "$out" | grep -iE '^\s*(FAIL|FALLA)' | head -2 | sed 's/^/        /'
    PEND=$(( PEND + 1 ))
  fi
  rm -rf "$D"
}

echo "Cada comprobacion editada, contra su codigo roto"
caso "check_ruta / norm"        resolve-plugin-bin.sh   m_resolver.py        test-plugin-bin-resolver.sh "la estable gana a la prerelease"
caso "CONTROL del resolutor"    test-plugin-bin-resolver.sh m_control.py     test-plugin-bin-resolver.sh "el patron viejo elegia a ciegas"
caso "canon / cabecera_crlf"    normalize-pendientes.py m_crlf_normalize.py  test-normalize-pendientes.sh "crlf"
caso "cr_lineas (mensual)"      journal-compact.py      m_crlf_compact.py    test-monthly-rows.sh        "lineas CRLF no cambia"
caso "huella / md5"             journal-compact.py      m_compact.py         test-expire-reopen.sh       "byte a byte"
caso "emit atomico (2.63.34)"   journal-emit.py         m_emit_directo.py    test-journal-hueco.sh       "el evento ya era visible"
caso "espera del ilegible"      journal-compact.py      m_compact_espera.py  test-journal-hueco.sh       "reciente: el .json vacio fue a cuarentena"
caso "espera eterna"            journal-compact.py      m_compact_espera.py  test-journal-hueco.sh       "120 s: no fue a cuarentena" viejo
caso "emit sin reintento"       journal-emit.py         m_emit_sin_reintento.py test-journal-hueco.sh    "el emit fallo al perder su temporal"
caso "norm + SYSTEMROOT"        resolve-project-dir.sh  m_projdir.py         test-resolve-project-dir.sh "el respaldo de python3"
caso "publicacion del .gitignore" journal-compact.py    m_gitignore_publicacion.py test-expire-reopen.sh "fichero ENTERO"
caso "deriva sin lector"        journal-compact.py      m_drift_humano.py    test-expire-reopen.sh       "no se consume"
caso "guarda de la migracion"   journal-compact.py      m_gitignore_migracion.py test-expire-reopen.sh    "NO toca el del usuario"
caso "CRLF de la migracion"     journal-compact.py      m_gitignore_crlf.py  test-expire-reopen.sh       "mismo bloque en CRLF"
caso "applied/ fuera del bloque" journal-compact.py     m_gitignore_applied.py test-expire-reopen.sh     "git IGNORA applied"
caso "re-migracion en bucle"    journal-compact.py      m_gitignore_remigra.py test-expire-reopen.sh     "no re-migra"
caso "tupla de superados (2.21.3)" journal-compact.py   m_gitignore_2213.py  test-expire-reopen.sh       "migra el bloque de 2.21.3"
caso "aviso bajo --quiet"       journal-compact.py      m_migracion_quiet.py test-expire-reopen.sh      "con --quiet el aviso"
caso "aviso a la persona"       journal-compact.py      m_migracion_humano.py test-expire-reopen.sh     "canal a la persona"

echo
echo "Cierre al final (2.43.0): el snippet va despues de la revision del cierre"
caso "cierre diferido" checkpoint-close-guard.sh m_cierre_final.py test-checkpoint-close-guard.sh "no reclama el snippet como falta" diferido-apagado
caso "orden tras la revision" checkpoint-close-guard.sh m_cierre_final.py test-checkpoint-close-guard.sh "avisa que el snippet no esta despues de la revision" orden-apagado
caso "anexo al usuario" checkpoint-close-guard.sh m_cierre_final.py test-checkpoint-close-guard.sh "y le ensena el cierre al usuario" sin-anexo
caso "cola tras el cierre" checkpoint-close-guard.sh m_cierre_final.py test-checkpoint-close-guard.sh "reclama la cola" sin-cola
caso "H6 checkpoint ya mirado" checkpoint-close-guard.sh m_guard_una_vez.py test-checkpoint-close-guard.sh "teammate tras el cierre y solo un SendMessage: calla" sin-corte
caso "H6 Stop que bloqueo no cierra" checkpoint-close-guard.sh m_guard_una_vez.py test-checkpoint-close-guard.sh "un mensaje inyectado tras un bloqueo, sin Stop que dejara terminar: sigue revisando" final-con-errores
caso "H6 avisa del trabajo" checkpoint-close-guard.sh m_guard_una_vez.py test-checkpoint-close-guard.sh "primer turno con un cambio: bloquea una vez" sin-aviso
caso "H6 aviso una vez" checkpoint-close-guard.sh m_guard_una_vez.py test-checkpoint-close-guard.sh "turnos siguientes con mas cambios: no repite" aviso-repite
caso "H6 marca solo en el bloqueo" checkpoint-close-guard.sh m_guard_una_vez.py test-checkpoint-close-guard.sh "la marca citada en un isMeta que no es el bloqueo no tapa el aviso" marca-en-skill
caso "H6 tool fallida no cuenta" checkpoint-close-guard.sh m_guard_una_vez.py test-checkpoint-close-guard.sh "un Edit rechazado o fallido: no es trabajo" fallido-cuenta
caso "H6 ficha tapa trabajo previo" checkpoint-close-guard.sh m_guard_una_vez.py test-checkpoint-close-guard.sh "trabajo y despues la ficha actualizada por su cuenta: calla" ficha-no-tapa
caso "H6 heredoc no es shell" checkpoint-close-guard.sh m_guard_una_vez.py test-checkpoint-close-guard.sh "una comparacion dentro de un heredoc de python no es una redireccion" heredoc-sin-quitar
caso "H6 codigo del heredoc" checkpoint-close-guard.sh m_guard_una_vez.py test-checkpoint-close-guard.sh "un heredoc de python que reescribe un archivo: avisa" codigo-sin-mirar
caso "H6 memoria no es trabajo" checkpoint-close-guard.sh m_guard_una_vez.py test-checkpoint-close-guard.sh "journal-emit tras el checkpoint .memoria.: no es trabajo" memoria-cuenta
caso "H6 goalspec no es trabajo" checkpoint-close-guard.sh m_guard_una_vez.py test-checkpoint-close-guard.sh "un Edit en .goalspec/: no es trabajo" goalspec-cuenta
caso "H6 checkpoint nuevo reinicia" checkpoint-close-guard.sh m_guard_una_vez.py test-checkpoint-close-guard.sh "un checkpoint nuevo reinicia el aviso" primer-checkpoint
caso "H6 apertura del heredoc" checkpoint-close-guard.sh m_guard_una_vez.py test-checkpoint-close-guard.sh "heredoc con la redireccion en la linea de apertura: avisa" heredoc-come-apertura
caso "H6 comillas no son shell" checkpoint-close-guard.sh m_guard_una_vez.py test-checkpoint-close-guard.sh "una comparacion > dentro de un SQL entre comillas: no es trabajo" comillas-sin-quitar
caso "H6 mensaje de commit" checkpoint-close-guard.sh m_guard_una_vez.py test-checkpoint-close-guard.sh "un commit cuyo mensaje nombra journal-compact: avisa" mensaje-git-excluye
caso "H6 frontera de pendientes" checkpoint-close-guard.sh m_guard_una_vez.py test-checkpoint-close-guard.sh "pendiente ajeno cerrado tras el cierre: calla" frontera-pendientes
caso "H6 reentrante tras el aviso" checkpoint-close-guard.sh m_guard_una_vez.py test-checkpoint-close-guard.sh "reentrante tras el aviso H6: no repite la queja del checkpoint" reentrante-repite
caso "H6 tmp entre comillas" checkpoint-close-guard.sh m_guard_una_vez.py test-checkpoint-close-guard.sh "redireccion a /tmp entre comillas: no es trabajo" comillas-sin-tmp
caso "H6 curl y tuberias" checkpoint-close-guard.sh m_guard_una_vez.py test-checkpoint-close-guard.sh "curl de solo lectura con tr -d en la tuberia: no es trabajo" curl-cruza-tuberia
echo
echo "Capas y emojis del cierre (2.44.0): cada pieza, apagada, tumba su aserto"
caso "➕ ya no sale (2.70.0)" print-pendiente-opcional.py m_capas_cierre.py test-print-pendiente-opcional.sh "un vencido: nada" capa3-vuelve
caso "🔔 solo _revisar = hoy" print-pendiente-opcional.py m_capas_cierre.py test-print-pendiente-opcional.sh "el que vence hoy" hoy-incluye-vencidos
caso "🔔 uno cada vez" print-pendiente-opcional.py m_capas_cierre.py test-print-pendiente-opcional.sh "uno solo" hoy-sin-tope
caso "razon de guardar: aviso" checkpoint-audit.py m_capas_cierre.py test-guardado-razon.sh "POR-DISEÑO pendientes.guardado_sin_razon" guardado-razon-apagado
caso "razon de guardar: solo nacidos" checkpoint-audit.py m_capas_cierre.py test-guardado-razon.sh "solo el ajeno sin razon" guardado-razon-ajenos
caso "razon de guardar: tras la decision" checkpoint-audit.py m_capas_cierre.py test-guardado-razon.sh "en el texto del candidato, antes de la decision" guardado-razon-toda-la-linea
caso "razon de guardar: placeholder" checkpoint-audit.py m_capas_cierre.py test-guardado-razon.sh "_razon: <…>_ -> aviso" guardado-razon-placeholder
caso "razon de guardar: motivo sin rellenar" checkpoint-audit.py m_capas_cierre.py test-guardado-razon.sh "plantilla literal del motivo -> aviso" guardado-razon-motivo-placeholder
caso "cabecera 🔁 del snippet" print-como-retomar.py m_capas_cierre.py test-print-como-retomar.sh "empieza con la cabecera" sin-cabecera-retomar
caso "🔁 solo con --cierre" print-como-retomar.py m_capas_cierre.py test-print-como-retomar.sh "sin --cierre: cabecera de consulta" cabecera-siempre-cierre
caso "traspaso de OTRO hilo" print-como-retomar.py m_capas_cierre.py test-print-como-retomar.sh "traspaso CON --cierre: sigue siendo de OTRO hilo" traspaso-ignorado
caso "el hook no exige traspasos" checkpoint-close-guard.sh m_capas_cierre.py test-checkpoint-close-guard.sh "incidente f4583cc3" guard-exige-traspaso
caso "estado fuera del checkpoint avisa" checkpoint-close-guard.sh m_capas_cierre.py test-checkpoint-close-guard.sh "turno real fuera del checkpoint: avisa sin bloquear" guard-estado-siempre-bloquea
caso "aviso de estado sale" checkpoint-close-guard.sh m_capas_cierre.py test-checkpoint-close-guard.sh "turno real fuera del checkpoint: avisa sin bloquear" guard-estado-sin-aviso
caso "sin antes de terminar fuera" checkpoint-close-guard.sh m_capas_cierre.py test-checkpoint-close-guard.sh "la plantilla del bloqueo elige el final" guard-antes-de-terminar-siempre
caso "el hook recalcula con --cierre" checkpoint-close-guard.sh m_capas_cierre.py test-checkpoint-close-guard.sh "silencio" guard-sin-modo-cierre
caso "8b sin ficha pide --cierre" checkpoint-close-guard.sh m_capas_cierre.py test-checkpoint-close-guard.sh "8b sin ficha: el comando del bloqueo lleva --cierre" guard-8b-sin-cierre
caso "🗓️ sin fence" print-recordatorios.py m_capas_cierre.py test-print-recordatorios.sh "sin fences" calendario-con-fence
caso "el hook exige el emoji" checkpoint-close-guard.sh m_capas_cierre.py test-checkpoint-close-guard.sh "reclama el snippet sin emoji" emoji-no-exigido
caso "cabecera de la revision" checkpoint-close-guard.sh m_capas_cierre.py test-checkpoint-close-guard.sh "la cita no tapa la cabecera" cabecera-rfind
caso "solo Retomamos en color" checkpoint-close-guard.sh m_capas_cierre.py test-checkpoint-close-guard.sh "reclama el fence fuera del snippet" fences-sin-control
caso "fence dentro de una cita" checkpoint-close-guard.sh m_capas_cierre.py test-checkpoint-close-guard.sh "reclama el fence en la cita" fence-sin-cita
# 2.63.27 (p-091714b9cf): la prueba no depende de la hora. Sin el parche de la fecha, el 8e del fixture
# sale vacio porque el hook y el script vuelven a leer el dia real.
caso "prueba con fecha fija" test-checkpoint-close-guard.sh m_hoy_fijo.py test-checkpoint-close-guard.sh "el fixture trae un 8e con contenido" sin-parche
caso "vencidos mencionados" checkpoint-audit.py m_capas_cierre.py test-checkpoint-audit.sh "vencido mencionado: dice cuantos hay" vencidos-niega
caso "recomendacion con dueno" checkpoint-audit.py m_capas_cierre.py test-checkpoint-audit.sh "avisa del research" reco-sin-dueno-pasa
T=test-pendiente-relacionado.sh
caso "_relacionado en la linea" journal-compact.py m_relacionado.py $T "la linea lleva _relacionado: plan-foo_" linea-sin-campo
caso "relacionado malformado" journal-compact.py m_relacionado.py $T "un relacionado con texto libre va a cuarentena" compact-sin-filtro
caso "pendiente.relate aplica" journal-compact.py m_relacionado.py $T "relate reemplaza la lista" relate-sin-aplicar
caso "afines en el snippet" print-como-retomar.py m_relacionado.py $T "hay linea de afines" snippet-sin-afines
caso "afines sin bloqueados" pendientes_afines.py m_relacionado.py $T "no trae la bloqueada" afines-con-bloqueados
caso "afines sin los de hoy" pendientes_afines.py m_relacionado.py $T "no trae la que vence hoy" afines-con-vence-hoy
caso "afines Alta primero" pendientes_afines.py m_relacionado.py $T "el Alta ligado va primero aunque sea mas nuevo" afines-sin-prioridad
caso "afines tope de 2" pendientes_afines.py m_relacionado.py $T "con 3 elegibles salen solo 2" afines-sin-tope
caso "hermano de la tabla primero" plan-siguiente-hermano.py m_relacionado.py $T "y no desplaza a la fila de la tabla" hermano-fuera-primero
# Fila de plan podada (2.62.2, p-fb70d4600d): el frontmatter del plan frena el replay viejo.
caso "poda sin guardian"   journal-compact.py m_plan_poda.py test-plan-reopen.sh "el replay active NO reinserta la fila" sin-guardian
caso "poda sin comillas"   journal-compact.py m_plan_poda.py test-plan-reopen.sh "frontmatter CRLF, con comillas" sin-comillas
caso "poda solo completed" journal-compact.py m_plan_poda.py test-plan-reopen.sh "abandoned en el frontmatter tambien frena" solo-completed
caso "poda sin registro"   journal-compact.py m_plan_poda.py test-plan-reopen.sh "el replay active NO reinserta la fila" sin-registro-poda
caso "poda sin pedir registro" journal-compact.py m_plan_poda.py test-plan-reopen.sh "conserva fase y fecha de creacion" sin-condicion-registro
# Reopen muerto entre el archivo y la fila mensual (p-c103c7df05): la clave reopen-<id> termina la pasada.
caso "reopen termina la mensual" journal-compact.py m_reopen_mensual.py test-resolve-reopen.sh "la fila mensual vuelve identica" sin-terminar
caso "reopen mensual sin registro" journal-compact.py m_reopen_mensual.py test-resolve-reopen.sh "motivo mensual-cerrada" sin-pedir-registro
T=test-hilo-pendientes.sh
caso "hilo: liga al nacer" journal-emit.py m_hilo.py $T "el evento trae _relacionado al paso recibido, campo en 2 lineas" liga-sin-auto
caso "hilo: liga no hereda en backfill" journal-emit.py m_hilo.py $T "ficha de otra fecha, backfill: no hereda el snippet de la sesion en curso" liga-sin-guardia
caso "hilo: campo en varias lineas" pendientes_afines.py m_hilo.py $T "hilo_paso" campo-una-linea
caso "hilo: snippet pegado como bloque" pendientes_afines.py m_hilo.py $T "sella" pasted-sin-quitar
caso "hilo: sello desde Retomamos" pendientes_afines.py m_hilo.py $T "hilo_paso toma el id de Retomamos:" sello-sin-retomamos
caso "hilo: paso recibido sigue" pendientes_afines.py m_hilo.py $T "p-aaaaaaaaaa vuelve como extra" hilo-sin-recibido
caso "hilo: empate, nuevo primero" pendientes_afines.py m_hilo.py $T "empate Alta/Alta, el paso cita al heredado: SALTADO" empate-sin-nuevo
caso "hilo: sin heredados no tocados (2.70.0)" pendientes_afines.py m_hilo.py test-hilo-propio.sh "el hilo es solo el paso recibido, sin el extra heredado saltado 2" hilo-con-heredados
caso "hilo: lo trabajado entra (2.70.0)" pendientes_afines.py m_hilo.py test-hilo-propio.sh "paso recibido, plan editado y trabajado, en orden de prioridad" hilo-sin-trabajados
caso "hilo: plan editado entra (2.70.0)" pendientes_afines.py m_hilo.py test-hilo-propio.sh "paso recibido, plan editado y trabajado, en orden de prioridad" hilo-sin-planes
caso "hilo: Baja solo sin Alta ni Media" pendientes_afines.py m_hilo.py $T "con una Media fuera del paso, la Baja no entra como extra aunque sobre un hueco" baja-con-alta
caso "hilo: quedan N" pendientes_afines.py m_hilo.py $T "quedan N con el resto, solo ids" sin-quedan
caso "hilo: saltos acumulan" stamp-hilo.py m_hilo.py $T "hilo_saltos: el de ayer mas 1; el paso no cuenta; uno que ya no vino se olvida" saltos-sin-previo
caso "hilo: print ve los nacidos" print-como-retomar.py m_hilo.py $T "quedan N con el resto, solo ids" print-sin-slug
caso "hilo: audit snippet.hilo" checkpoint-audit.py m_hilo.py $T "empate Alta/Alta, el paso cita al heredado: SALTADO" audit-sin-hilo
caso "hilo: sello solo de su sesion" stamp-hilo.py m_hilo.py $T "no sella una ficha de otra fecha" sello-sin-guardia
caso "hilo: el paso es su primer id" checkpoint-audit.py m_hilo.py $T "nombrar al Alta de pasada no lo vuelve el paso: SALTADO" audit-todos-los-ids
caso "hilo: la sesion escribio la ficha" pendientes_afines.py m_hilo.py $T "ficha del mismo dia, sin sello, que la sesion solo leyo: sin liga" guardia-sin-escritura
caso "hilo: sessions/ es un componente entero" pendientes_afines.py m_hilo.py $T "escribir not-sessions/<ficha> no es escribir la ficha" ruta-por-sufijo
caso "hilo: leer no es escribir" pendientes_afines.py m_hilo.py $T "no sella una ficha del mismo dia que la sesion solo leyo" leer-cuenta-como-escribir
TO=test-hilo-objetivo.sh
caso "objetivo: no pisa" stamp-hilo.py m_hilo.py $TO "no pisa" objetivo-pisa
caso "objetivo: otra sesion" pendientes_afines.py m_hilo.py $TO "de <remitente>: <pedido>" objetivo-sin-peer
caso "objetivo: hand-back no cuenta" pendientes_afines.py m_hilo.py $TO "un hand-back de subagente" objetivo-handback-cuenta
caso "objetivo: comando local se salta" pendientes_afines.py m_hilo.py $TO "un comando local con texto tambien se salta" objetivo-local-cuenta
caso "objetivo: el argumento" pendientes_afines.py m_hilo.py $TO "hilo_objetivo es el argumento del comando" objetivo-comando-entero
caso "objetivo: comando sin texto se salta" pendientes_afines.py m_hilo.py $TO "otro comando sin texto se salta" objetivo-sin-saltar-comando
caso "objetivo: Proyecto: + Retomamos:" pendientes_afines.py m_hilo.py $TO "primera_orden tambien salta" objetivo-sin-proyecto
caso "objetivo: tema en la respuesta del tool_use" pendientes_afines.py m_hilo.py $TO "id en el tool_use, tema en su tool_result" objetivo-bandeja-sin-uso
caso "objetivo: tema de otra herramienta" pendientes_afines.py m_hilo.py $TO "el tema de otra herramienta no se presta" objetivo-bandeja-uso-ajeno
caso "objetivo: tema del lugar del id" pendientes_afines.py m_hilo.py $TO "dos archivos: el tema del lugar del id" objetivo-bandeja-orden
caso "objetivo: archivo sin tema no presta" pendientes_afines.py m_hilo.py $TO "el archivo del id sin tema" objetivo-bandeja-sin-cuadrar
caso "objetivo: temas en linea no cuadran" pendientes_afines.py m_hilo.py $TO "temas dentro de una linea que no cuadran" objetivo-bandeja-sin-cuenta
caso "objetivo: tema sin prosa en medio" pendientes_afines.py m_hilo.py $TO "prosa entre la cabecera del id" objetivo-bandeja-con-prosa
caso "objetivo: mencion en un campo bandeja_*" pendientes_afines.py m_hilo.py $TO "id solo en el bandeja_responde_a de otro" objetivo-bandeja-en-campo
caso "objetivo: mencion en prosa no es cabecera" pendientes_afines.py m_hilo.py $TO "id citado en una frase" objetivo-bandeja-mencion-prosa
caso "objetivo: el id en el tool_use deja su frontmatter" pendientes_afines.py m_hilo.py $TO "nombre armado con variable" objetivo-bandeja-lo-nombra
caso "objetivo: archivo con comodin" pendientes_afines.py m_hilo.py $TO "archivo nombrado con comodin" objetivo-bandeja-comodin
caso "objetivo: tool_use que nombra otro archivo" pendientes_afines.py m_hilo.py $TO "el tool_use leyo otro archivo" objetivo-bandeja-nombrados
caso "objetivo: tema en linea es una palabra" pendientes_afines.py m_hilo.py $TO "frontmatter aplanado" objetivo-bandeja-resto-linea
caso "objetivo: listado id | tema" pendientes_afines.py m_hilo.py $TO "listado id . bandeja_tema" objetivo-bandeja-sin-linea
caso "objetivo: tema tras === <id>" pendientes_afines.py m_hilo.py $TO "nombre armado con variable" objetivo-bandeja-solo-md
caso "objetivo: separador corta el tema" pendientes_afines.py m_hilo.py $TO "separador === <otro id> en medio" objetivo-bandeja-separador
caso "objetivo: tema leido con Read" pendientes_afines.py m_hilo.py $TO "lectura con Read" objetivo-bandeja-sin-read
TH=test-hilo-hermanos.sh
caso "sello: Proyecto: + Retomamos:" pendientes_afines.py m_hilo.py $TH "stamp-hilo sella con Proyecto: delante" sello-sin-proyecto
caso "sello: desde Retomamos:" pendientes_afines.py m_hilo.py $TH "devuelve el snippet desde Retomamos:" sello-proyecto-entero
caso "objetivo: comando Proyecto:" pendientes_afines.py m_hilo.py $TO "comando con Proyecto" objetivo-comando-sin-proyecto
caso "objetivo: tema de bandeja" pendientes_afines.py m_hilo.py $TO "bandeja con tema e id" objetivo-bandeja-sin-tema
caso "objetivo: enlace de bandeja" pendientes_afines.py m_hilo.py $TO "el enlace /m/<id>" objetivo-bandeja-sin-enlace
caso "objetivo: una linea" pendientes_afines.py m_hilo.py $TO "valor en una linea" objetivo-varias-lineas
caso "objetivo: surrogate suelto" pendientes_afines.py m_hilo.py $TO "un surrogate suelto no tumba el sello" objetivo-surrogate
caso "objetivo: recorte" pendientes_afines.py m_hilo.py $TO "recortado a 200" objetivo-sin-recorte
# F5 del plan de hilos, entrega 2: snippet.tarea_principal (bloquea), plantilla sin rellenar, calendario.
TT=test-tarea-principal.sh
caso "principal: plantilla en la linea" pendientes_afines.py m_tarea_principal.py $TT "Lo lleva otra sesion con la plantilla sin rellenar" plantilla-linea
caso "principal: calendario corta en Comprueba" pendientes_afines.py m_tarea_principal.py $TT "Comprueba tambien corta la tarea principal" etiqueta-sin-comprueba
caso "principal: Ninguno con hilo abierto" pendientes_afines.py m_tarea_principal.py $TT "Ninguno con el recibido abierto: bloquea" tp-ninguno-abierto
caso "principal: linea que no la nombra" pendientes_afines.py m_tarea_principal.py $TT "linea de estado que no nombra la tarea principal" tp-linea-sin-cita
caso "principal: hijo que vuelve antes" pendientes_afines.py m_tarea_principal.py $TT "estado de un hijo que vuelve despues" tp-hijo-antes
caso "principal: empate aparcado/esperando" pendientes_afines.py m_tarea_principal.py $TT "empate: Esperando a con la fecha comun pasa" tp-empate-primero
caso "principal: empate solo la misma fecha" pendientes_afines.py m_tarea_principal.py $TT "sin empate: Esperando a con la fecha del aparcado bloquea" tp-empate-cualquier-fecha
caso "principal: plan del mismo pendiente" pendientes_afines.py m_tarea_principal.py $TT "Proximo paso con el mismo pendiente y su plan: pasa" tp-plan-mismo-id
caso "principal: plan sin pendiente frena" pendientes_afines.py m_tarea_principal.py $TT "Proximo paso con solo un plan, sin pendiente: bloquea" tp-plan-siempre
caso "principal: cerrada sin sigue" pendientes_afines.py m_tarea_principal.py $TT "cerrada sin sigue con otro hijo abierto: bloquea" tp-cerrada-sin-sigue
caso "principal: cerrada con el recibido abierto" pendientes_afines.py m_tarea_principal.py $TT "abierta que menciona algo cerrado" tp-cerrada-rec-abierto
caso "principal: cerrada con un plan recibido" pendientes_afines.py m_tarea_principal.py $TT "plan recibido abierto con una fase cerrada" tp-cerrada-plan
caso "principal: Cerrado con mayuscula" pendientes_afines.py m_tarea_principal.py $TT "Cerrado .masculino, mayuscula. sin sigue" tp-cerrada-mayuscula
caso "principal: falta la linea" pendientes_afines.py m_tarea_principal.py $TT "bloque sin Tarea principal con el hilo abierto bloquea" tp-falta-linea
caso "principal: plantilla en el bloque" pendientes_afines.py m_tarea_principal.py $TT "Tarea principal con la plantilla sin rellenar: bloquea" tp-plantilla-bloque
caso "principal: no cita el recibido" pendientes_afines.py m_tarea_principal.py $TT "otro pendiente en el lugar del recibido" tp-no-cita
caso "principal: sigue fuera del hilo" pendientes_afines.py m_tarea_principal.py $TT "sigue <id de otro hilo>: bloquea" tp-sigue-fuera
caso "principal: sigue por _relacionado" pendientes_afines.py m_tarea_principal.py $TT "ligado al recibido por _relacionado" tp-sigue-estricto
caso "principal: estado con fecha" pendientes_afines.py m_tarea_principal.py $TT "tarea sin estado con fecha: bloquea" tp-sin-estado-fecha
caso "principal: orden de vuelta" pendientes_afines.py m_tarea_principal.py $TT "estado y fecha del hijo que vuelve antes: pasa" vuelta-orden
caso "principal: bloqueado es espera" pendientes_afines.py m_tarea_principal.py $TT "esta bloqueado: Esperando a pasa" vuelta-bloqueado-aparcado
caso "principal: hilo con trabajados" pendientes_afines.py m_tarea_principal.py $TT "Ninguno con hijos abiertos: bloquea" miembro-sin-trabajados
caso "principal: hilo con los nacidos" pendientes_afines.py m_tarea_principal.py $TT "nacido en la sesion y aparcado: bloquea" miembro-sin-origen
caso "principal: ver tambien no es objetivo" pendientes_afines.py m_tarea_principal.py $TT "Proximo paso con ver tambien p-…: pasa" tp-ver-tambien
caso "principal: plantilla, lista cerrada" pendientes_afines.py m_tarea_principal.py $TT "Tarea principal con <head>: pasa" plantilla-abierta
caso "principal: plantilla de varias palabras" pendientes_afines.py m_tarea_principal.py $TT "todos los marcadores de la plantilla casan" plantilla-sin-varias
caso "principal: salida sin CRLF" test-tarea-principal.sh m_tarea_principal.py $TT "con salida CRLF" marcadores-crlf
caso "principal: corte por fecha" checkpoint-audit.py m_tarea_principal.py $TT "bloque sin Tarea principal con el hilo abierto bloquea" audit-tp-siempre-antes
caso "principal: bloquea, no avisa" checkpoint-audit.py m_tarea_principal.py $TT "bloque sin Tarea principal con el hilo abierto bloquea" audit-tp-aviso
caso "principal: ficha anterior al corte" checkpoint-audit.py m_tarea_principal.py $TT "ficha anterior al corte: no bloquea" audit-tp-sin-corte
# F5 del plan de hilos, entrega 1: la linea de estado y `Tarea principal:`.
TE=test-linea-estado.sh
caso "estado: las cuatro formas" pendientes_afines.py m_linea_estado.py $TE "acepta «Aparcado hasta 2026-»" estado-solo-ninguno
caso "estado: aparcado lleva fecha" pendientes_afines.py m_linea_estado.py $TE "Aparcado sin fecha AAAA-MM-DD: SALTADO" forma-aparcado-sin-fecha
caso "estado: esperando lleva fecha" pendientes_afines.py m_linea_estado.py $TE "Esperando a sin fecha de revisar: SALTADO" forma-esperando-sin-fecha
caso "estado: otra sesion lleva ficha" pendientes_afines.py m_linea_estado.py $TE "Lo lleva otra sesion sin la ficha: SALTADO" forma-otra-sin-ficha
caso "estado: esperando con la fecha de revisar" pendientes_afines.py m_linea_estado.py $TE "Esperando a con una fecha que no es la de revisar: SALTADO" forma-esperando-cualquier-fecha
caso "estado: ficha con nombre" pendientes_afines.py m_linea_estado.py $TE "Lo lleva otra sesion con la ficha vacia: SALTADO" forma-otra-ficha-vacia
caso "estado: paso tras vineta" pendientes_afines.py m_linea_estado.py $TE "un Proximo paso escondido tras una vineta: SALTADO" forma-vineta
caso "estado: sin paso escondido" pendientes_afines.py m_linea_estado.py $TE "una linea de estado con un Proximo paso escondido debajo: SALTADO" forma-etiqueta-escondida
caso "estado: audit acepta la forma" checkpoint-audit.py m_linea_estado.py $TE "acepta «Esperando a proveedo»" audit-forma-solo-ninguno
caso "estado: snippet.hilo la mide" checkpoint-audit.py m_linea_estado.py $TE "«Aparcado hasta 2026-» con un hacible del hilo: snippet.hilo SALTADO" audit-hilo-solo-ninguno
caso "estado: ninguno_defecto la mide" checkpoint-audit.py m_linea_estado.py $TE "Aparcado con un defecto abierto e inmediato: SALTADO" audit-defecto-solo-ninguno
caso "tarea: recibido la lee" pendientes_afines.py m_linea_estado.py $TE "caso 3: paso = tarea principal" recibido-sin-tarea
caso "tarea: cerrada; sigue" pendientes_afines.py m_linea_estado.py $TE "cerrada; sigue <id>: la tarea principal es la que sigue" tarea-viva-entera
caso "tarea: caso 2 sin hoy" pendientes_afines.py m_linea_estado.py $TE "caso 2: tarea principal = paso, hoy vacio" hoy-repite-paso
caso "tarea: etiqueta" pendientes_afines.py m_linea_estado.py $TE "Tarea principal: corta el campo del Proximo paso" etiqueta-sin-tarea
caso "tarea: hilo lee hilo_hoy" pendientes_afines.py m_linea_estado.py $TE "el paso de hoy recibido esta en el hilo" hilo-sin-hoy
caso "tarea: se sella hilo_hoy" stamp-hilo.py m_linea_estado.py $TE "hilo_hoy = el Proximo paso" hoy-no-se-sella
caso "tarea: snippet-vigente lee hilo_hoy" snippet-vigente.py m_linea_estado.py $TE "una ficha posterior que recibio el pendiente en hilo_hoy" vigente-sin-hoy
caso "tarea: el guard dispara" checkpoint-close-guard.sh m_linea_estado.py $TE "un Edit que solo trae Tarea principal: pide la revision" guard-sin-tarea
caso "tarea: marcar-retomar consume hilo_hoy" marcar-retomar.py m_linea_estado.py test-marcar-retomar.sh "A, que llego en hilo_hoy, ya no tiene _retomar" marcar-sin-hoy
caso "hilo: --transcript con guardia" journal-emit.py m_hilo.py $T "--transcript a mano pasa por la misma guardia de fecha" liga-sin-guardia
caso "sid: lee CLAUDE_CODE_SESSION_ID" journal-emit.py m_hilo.py $T "solo CLAUDE_CODE_SESSION_ID: el evento lleva ese id" sid-sin-claude-code
caso "sid: lo explicito gana" journal-emit.py m_hilo.py $T "THREET_SESSION_ID gana a CLAUDE_CODE_SESSION_ID" sid-claude-code-gana
caso "marco: espera del usuario" pendientes_afines.py m_hilo.py $T "espera del usuario sin _bloqueado: POR-DISENO" marco-sin-espera
caso "marco: varios ids" pendientes_afines.py m_hilo.py $T "dos pendientes, el segundo en otra linea del campo: POR-DISENO" marco-sin-ids
caso "marco: ver tambien" pendientes_afines.py m_hilo.py $T "ver tambien no cuenta como segundo objetivo: HECHO" marco-con-ver-tambien
caso "marco: lista" pendientes_afines.py m_hilo.py $T "lista \(1\)… \(2\)…: POR-DISENO" marco-sin-lista
caso "marco: largo" pendientes_afines.py m_hilo.py $T "mas de 600 caracteres: POR-DISENO" marco-sin-largo
caso "marco: sin tildes" pendientes_afines.py m_hilo.py $T "revisar si X respondio \(con tilde\): POR-DISENO" marco-con-tildes
caso "marco: campo entero" checkpoint-audit.py m_hilo.py $T "dos pendientes, el segundo en otra linea del campo: POR-DISENO" marco-primera-linea
caso "marco: aviso, no falta" checkpoint-audit.py m_hilo.py $T "y no lo vuelve SALTADO" marco-saltado
caso "marco: caso 5 fuera" checkpoint-audit.py m_hilo.py $T "caso 5 \(ninguno\): el marco no aplica" marco-con-ninguno
caso "marco: el hook lo pone en la revision" checkpoint-close-guard.sh m_hilo.py test-checkpoint-close-guard.sh "el archivo de la revision trae el bloque de avisos del marco" guard-sin-marco
caso "ficha: solo sessions/*.md"   checkpoint-close-guard.sh m_ficha_sesion.py test-checkpoint-close-guard.sh "invocacion real sobre un archivo que no es ficha" ficha-cualquiera
caso "ficha: variable de Step 8b" checkpoint-close-guard.sh m_ficha_sesion.py test-checkpoint-close-guard.sh "Step 8b con" variable-callada
caso "ficha: variable asignada"  checkpoint-close-guard.sh m_ficha_sesion.py test-checkpoint-close-guard.sh "triage: la ficha asignada" asigna-ignorada
caso "retomar: mencion no dispara"  checkpoint-close-guard.sh m_invocacion_retomar.py test-checkpoint-close-guard.sh "mencion en silencio: git" mencion-cuenta
caso "retomar: python3 cuenta"       checkpoint-close-guard.sh m_invocacion_retomar.py test-checkpoint-close-guard.sh "invocacion real sigue disparando: python3" python-no-cuenta
caso "retomar: valor tras opcion"   checkpoint-close-guard.sh m_invocacion_retomar.py test-checkpoint-close-guard.sh "invocacion real sigue disparando: python3 -W ignore" opcion-sin-valor
caso "ficha: ruta Git Bash"       checkpoint-close-guard.sh m_ficha_sesion.py test-checkpoint-close-guard.sh "ruta Git Bash" sin-nativa
caso "ficha: escrita por Bash"    checkpoint-close-guard.sh m_ficha_sesion.py test-checkpoint-close-guard.sh "forma Bash: la ficha" bash-ignorado
caso "ficha: sin sello"           checkpoint-close-guard.sh m_ficha_sesion.py test-checkpoint-close-guard.sh "forma sin sello: la ficha" sin-sello-ignorado
caso "ficha: sin sello ni retomar" checkpoint-close-guard.sh m_ficha_sesion.py test-checkpoint-close-guard.sh "forma sin sello y sin Como retomar despues" sin-sello-sin-retomar
caso "ficha: barras invertidas"   checkpoint-close-guard.sh m_ficha_sesion.py test-checkpoint-close-guard.sh "forma barras invertidas" barras-solo-slash
caso "ficha: cd dir;"             checkpoint-close-guard.sh m_ficha_sesion.py test-checkpoint-close-guard.sh "tras cd dir;" cd-con-punto-y-coma
caso "ficha: (cd dir; ...)"       checkpoint-close-guard.sh m_ficha_sesion.py test-checkpoint-close-guard.sh "en subshell" cd-sin-subshell
caso "arnes: cygpath en Git Bash"  test-checkpoint-close-guard.sh m_arnes_cygpath.py test-checkpoint-close-guard.sh "arnes Git Bash" sin-cygpath
caso "extras: citado en Terminas" pendientes_afines.py m_hilo.py $T "el citado en Terminas cuando no va de extra" extras-sin-citados
caso "extras: citado en No repitas" pendientes_afines.py m_hilo.py $T "el citado en No repitas no va de extra" extras-sin-no-repitas
caso "extras: prueba en vivo" pendientes_afines.py m_hilo.py $T "pruebas en vivo y esperas de OK fuera: el unico extra es la tarea de codigo" extras-sin-vivo
caso "extras: espera un OK" pendientes_afines.py m_hilo.py $T "pruebas en vivo y esperas de OK fuera: el unico extra es la tarea de codigo" extras-sin-ok
caso "extras: en vivo pegado al verbo" pendientes_afines.py m_hilo.py $T "lo ya verificado y las decisiones del agente siguen siendo extra" extras-vivo-laxo
caso "extras: no ESPERA_AJENA" pendientes_afines.py m_hilo.py $T "lo ya verificado y las decisiones del agente siguen siendo extra" extras-ok-con-ajena
caso "extras: filtrados van a quedan" pendientes_afines.py m_hilo.py $T "las siete van a quedan" extras-filtra-quedan
caso "hilo: Bash con barras invertidas" pendientes_afines.py m_hilo.py $T "Bash con barras invertidas escribe la ficha" bash-sin-barras
caso "hilo: message no-objeto" pendientes_afines.py m_hilo.py $T "message no-objeto: stamp-hilo sella sin traceback" message-no-dict
# 2.130.0 (p-35c3a70dee): la ficha escrita con la ruta en una variable o creada desde Python.
caso "ruta en variable: sin variables" pendientes_afines.py m_escrituras_bash.py test-escrituras-bash.sh "sella la nueva" sin-variables
caso "ruta en variable: rechazado" pendientes_afines.py m_escrituras_bash.py test-escrituras-bash.sh "el usuario lo rechazo" sin-resultado
caso "ruta en variable: nombre partido" pendientes_afines.py m_escrituras_bash.py test-escrituras-bash.sh "el slug en variable, la ruta en el destino" filtro-nombre-entero
caso "ruta en variable: leer con <" escrituras_bash.py m_escrituras_bash.py test-escrituras-bash.sh "cat < .OLD" leer-es-escribir
caso "ruta en variable: cuerpo de heredoc" escrituras_bash.py m_escrituras_bash.py test-escrituras-bash.sh "el cuerpo de un heredoc no son comandos" heredoc-son-comandos
caso "ruta en variable: condicional" escrituras_bash.py m_escrituras_bash.py test-escrituras-bash.sh "reasignada con condicion: no se sabe" condicional-se-sabe
caso "ruta en variable: subshell" escrituras_bash.py m_escrituras_bash.py test-escrituras-bash.sh "la de un subshell no sale" subshell-comparte
caso "ruta en variable: [[ > ]]" escrituras_bash.py m_escrituras_bash.py test-escrituras-bash.sh "compara" corchetes-redirigen
caso "ruta en variable: Python corrige" escrituras_bash.py m_escrituras_bash.py test-escrituras-bash.sh "crea la nueva y corrige la anterior" python-corrige-cuenta
caso "ruta en variable: sin export" escrituras_bash.py m_escrituras_bash.py test-escrituras-bash.sh "sin export, Python no la ve" python-ve-lo-no-exportado
caso "ruta en variable: parametro" escrituras_bash.py m_escrituras_bash.py test-escrituras-bash.sh "el parametro de una funcion no es la global" parametro-es-global
caso "hilo: audit del caso 5 colapsado" checkpoint-audit.py m_hilo.py $T "colapsado con un heredado hacible: SALTADO snippet.hilo" audit-colapsado-sin-hilo
caso "decision del usuario: aviso del audit" checkpoint-audit.py m_hilo.py test-ninguno-bloqueo.sh "POR-DISEÑO snippet.ninguno_bloqueo" audit-sin-ninguno-bloqueo
caso "decision del usuario: origen en research" checkpoint-audit.py m_hilo.py test-ninguno-bloqueo.sh "POR-DISEÑO snippet.ninguno_bloqueo" ninguno-bloqueo-solo-sesion
caso "decision del usuario: el marco la deja" pendientes_afines.py m_hilo.py test-ninguno-bloqueo.sh "decidir con el usuario no es espera ajena" marco-decidir-con-usuario
caso "decision del usuario: un tercero avisa" pendientes_afines.py m_hilo.py test-ninguno-bloqueo.sh "y decidir con un tercero" marco-sin-decidir-con
caso "decision del usuario: usuario externo avisa" pendientes_afines.py m_hilo.py test-ninguno-bloqueo.sh "un usuario con apellido es un tercero" usuario-sin-apellido
caso "decision del usuario: complemento no es tercero" pendientes_afines.py m_hilo.py test-ninguno-bloqueo.sh "un complemento del usuario no lo vuelve tercero" usuario-complemento-tercero
caso "decision del usuario: tercero con articulo" pendientes_afines.py m_hilo.py test-ninguno-bloqueo.sh "un tercero con articulo tras de/del sigue avisando" articulo-tercero
caso "decision del usuario: el hook pregunta" checkpoint-close-guard.sh m_hilo.py test-checkpoint-close-guard.sh "la revision pregunta si el bloqueo espera" guard-sin-bloqueo
# snippet.hilo_externo 2.67.1 (p-d691ef721b): las 11 pruebas de vigilancia de la seccion 7g, cada
# una contra una version rota del arreglo de L1 (negacion en la clausula) o de L2 (abierto suelto).
T=test-hilos-externos.sh
caso "hilo externo: clausula sin cortar" checkpoint-audit.py m_hilo_externo.py $T "una lectura negada y otra afirmada" sin-cortar-clausula
caso "hilo externo: negacion detras"   checkpoint-audit.py m_hilo_externo.py $T "sin negacion 'leido completo 2026-10-26 .no hubo mensajes nuevos.'" linea-entera
caso "hilo externo: etiqueta no tocar" checkpoint-audit.py m_hilo_externo.py $T 'negacion solo dentro de la etiqueta `no tocar`' etiqueta-cuenta
caso "hilo externo: etiqueta sin revisor" checkpoint-audit.py m_hilo_externo.py $T 'negacion solo dentro de la etiqueta `sin revisor`' etiqueta-cuenta
caso "hilo externo: no-tocar con guion" checkpoint-audit.py m_hilo_externo.py $T "negacion solo dentro de la etiqueta no-tocar" neg-con-guiones
caso "hilo externo: ISO vs 26 de octubre" checkpoint-audit.py m_hilo_externo.py $T "sin negacion 'leido completo el 26 de octubre'" fecha-iso
caso "hilo externo: ISO vs 26/10"      checkpoint-audit.py m_hilo_externo.py $T "sin negacion 'leido completo 26/10'" fecha-iso
caso "hilo externo: ISO vs el dia 26"  checkpoint-audit.py m_hilo_externo.py $T "sin negacion 'leido completo el dia 26'" fecha-iso
caso "hilo externo: ISO vs hoy 22:10"  checkpoint-audit.py m_hilo_externo.py $T "sin negacion 'leido completo hoy 22:10'" fecha-iso
caso "hilo externo: abierto en linea suelta" checkpoint-audit.py m_hilo_externo.py $T "abierto suelto en una linea suelta" abierto-suelto-sin-aviso
caso "hilo externo: abierto en linea del hilo" checkpoint-audit.py m_hilo_externo.py $T "abierto suelto en la linea del hilo" abierto-hilo-sin-aviso

echo "Contrato de check-project-dir-fallback.py (2.41.4): cada pieza, rota, tumba su aserto"
caso "verde respaldo" check-project-dir-fallback.py m_contrato_projdir.py test-project-dir-fallback.sh " respaldo: exit 0" r1-sin-quitar-forma
caso "R1 apagada" check-project-dir-fallback.py m_contrato_projdir.py test-project-dir-fallback.sh " encoded: fallos" r1-apagada
caso "forma R1 floja" check-project-dir-fallback.py m_contrato_projdir.py test-project-dir-fallback.sh " llaves: fallos" forma-r1-floja
caso "canonica ignorada" check-project-dir-fallback.py m_contrato_projdir.py test-project-dir-fallback.sh " canonica: exit 0" canonica-ignorada
caso "canonica en cualquier linea" check-project-dir-fallback.py m_contrato_projdir.py test-project-dir-fallback.sh " canonica-no-primera: fallos" canonica-en-cualquier-linea
caso "canonica con comentario" check-project-dir-fallback.py m_contrato_projdir.py test-project-dir-fallback.sh " canonica-con-comentario: fallos" canonica-con-comentario
caso "usos posteriores libres" check-project-dir-fallback.py m_contrato_projdir.py test-project-dir-fallback.sh " despues-de-canonica: fallos" usos-posteriores-libres
caso "\${PROJECT_DIR sin }" check-project-dir-fallback.py m_contrato_projdir.py test-project-dir-fallback.sh " despues-de-canonica: fallos" llave-sin-cerrar
caso "R3 apagada" check-project-dir-fallback.py m_contrato_projdir.py test-project-dir-fallback.sh " comentario-con-dolar: fallos" r3-apagada
caso "R3 sin backtick" check-project-dir-fallback.py m_contrato_projdir.py test-project-dir-fallback.sh " comentario-con-dolar: fallos" r3-sin-backtick
caso "R2 en comentario apagada" check-project-dir-fallback.py m_contrato_projdir.py test-project-dir-fallback.sh " comentario-en-heredoc: fallos" r2-en-comentario-apagada
caso "bloques sin etiqueta fuera" check-project-dir-fallback.py m_contrato_projdir.py test-project-dir-fallback.sh " sin-etiqueta: fallos" sin-etiqueta-fuera
caso "sin bloques" check-project-dir-fallback.py m_contrato_projdir.py test-project-dir-fallback.sh " mkdir: fallos" sin-bloques
caso "strip() en vez de BLANCO" check-project-dir-fallback.py m_contrato_projdir.py test-project-dir-fallback.sh " canonica-tab-vertical: fallos" strip-en-vez-de-blanco
caso "canonica insegura" check-project-dir-fallback.py m_contrato_projdir.py test-project-dir-fallback.sh " canonica en bash" canonica-insegura
caso "R4 apagada" check-project-dir-fallback.py m_contrato_projdir.py test-project-dir-fallback.sh " ifs: fallos" r4-apagada
caso "sin unir lineas" check-project-dir-fallback.py m_contrato_projdir.py test-project-dir-fallback.sh " partido-r1: fallos" sin-unir-lineas
caso "barra par tambien une" check-project-dir-fallback.py m_contrato_projdir.py test-project-dir-fallback.sh " barra-doble: exit 0" barra-par-une
caso "comentario continua" check-project-dir-fallback.py m_contrato_projdir.py test-project-dir-fallback.sh " comentario-no-continua: fallos" comentario-continua
caso "continuada como comentario" check-project-dir-fallback.py m_contrato_projdir.py test-project-dir-fallback.sh " comentario-tras-continuacion: fallos" continuada-como-comentario
caso "open() sin newline=''" check-project-dir-fallback.py m_contrato_projdir.py test-project-dir-fallback.sh " crlf: fallos" sin-newline-vacio
caso "R4 solo IFS" check-project-dir-fallback.py m_contrato_projdir.py test-project-dir-fallback.sh " opciones: fallos" r4-solo-ifs
caso "R4 sin set" check-project-dir-fallback.py m_contrato_projdir.py test-project-dir-fallback.sh " opciones: fallos" r4-sin-set
caso "R4 sin options" check-project-dir-fallback.py m_contrato_projdir.py test-project-dir-fallback.sh " opciones: fallos" r4-sin-options

echo
echo "Escalada a persona (p-667f76a40e): sin el rotulo o sin la llamada, el aviso no llega a systemMessage"
caso "rotulo fuera-de-banda" journal-compact.py m_escalada_humana.py test-expire-reopen.sh "el texto a la persona nombra git pull" rotulo-fuera-de-banda
caso "rotulo linea-base-ilegible" journal-compact.py m_escalada_humana.py test-linea-base-corrupta.sh "SI lo entrega .systemMessage nombra la corrupcion" rotulo-linea-base-ilegible
caso "llamada con JOURNAL_OUT" session-start.sh m_escalada_humana.py test-expire-reopen.sh "el canal a la persona lo lleva" llamada-journal-out
caso "llamada con DRIFT_OUT" session-start.sh m_escalada_humana.py test-expire-reopen.sh "el texto a la persona nombra git pull" llamada-drift-out

echo
echo "learning.retire / --supersedes (2.45.0): cada pieza que retira, valida o lee el marcador"
caso "recall sin filtro"       build-recall-index.py m_learning_retire.py test-learning-retire.sh "la retirada con el marcador nuevo no esta" recall-sin-filtro
caso "--por sin validar"       journal-compact.py m_learning_retire.py test-learning-retire.sh "motivo no-anchor que nombra #99" por-sin-validar
caso "por-prefijo: misma regla" journal-compact.py m_learning_retire.py test-learning-retire.sh "por-prefijo que es la misma regla: ciclo" por-prefijo-sin-propio
caso "por-prefijo: ambiguo"    journal-compact.py m_learning_retire.py test-learning-retire.sh "por-prefijo que casa dos reglas" por-prefijo-sin-unica
caso "por-prefijo: retirada"   journal-compact.py m_learning_retire.py test-learning-retire.sh "por-prefijo a una regla ya retirada" por-prefijo-sin-viva
caso "ciclo sin detectar"      journal-compact.py m_learning_retire.py test-learning-retire.sh "A por B con B retirada por A: ciclo" ciclo-sin-detectar
caso "update pierde la marca"  journal-compact.py m_learning_retire.py test-learning-retire.sh "texto nuevo \+ el mismo marcador" update-pierde-marca
caso "replay de update"        journal-compact.py m_learning_retire.py test-learning-retire.sh "replay del retire y del update" replay-update-retirada
caso "replay de retire"        journal-compact.py m_learning_retire.py test-learning-retire.sh "replay del retire y del update" retire-replay-sin-numero
caso "QR reutiliza numero"     journal-compact.py m_learning_retire.py test-learning-retire.sh "el numero 3 no se reutiliza" qr-reutiliza-numero
caso "supersedes: QR tarde"    journal-compact.py m_learning_retire.py test-learning-retire.sh "ni la nueva ni la marca se escriben" supersedes-qr-tarde
caso "marca en backticks"      learning_marks.py m_learning_retire.py test-learning-retire.sh "entre comillas invertidas sigue viva" marca-en-backticks
caso "cabecera ignorada"       learning_marks.py m_learning_retire.py test-learning-retire.sh "topic con cabecera retirada" cabecera-ignorada
caso "pie siempre"             recall_rank.py m_learning_retire.py test-learning-retire.sh "sin RECALL_PIE no hay pie" pie-siempre
caso "add no ve la retirada"   journal-compact.py m_learning_retire.py test-learning-retire.sh "replay: una sola regla con ese texto" add-no-ve-retirada
caso "supersedes tras update"  journal-compact.py m_learning_retire.py test-learning-retire.sh "replay del supersedes tras corregir la nueva" supersedes-replay-tras-update
caso "fila antes de validar"   journal-compact.py m_learning_retire.py test-learning-retire.sh "_learnings.md intacto" fila-antes-de-validar
caso "indice viejo se sirve"   recall.sh m_learning_retire.py test-learning-retire.sh "el indice viejo se reconstruyo" indice-viejo-sirve

echo
echo "Dedup al emitir de learning.add (2.47.0): vecinos, bloqueo, forma y learnings.decision"
caso "vecinos por stdout"      journal-emit.py m_learning_dedup.py test-learning-dedup.sh "stdout tiene una sola linea" vecinos-por-stdout
caso "sin bloqueo"             journal-emit.py m_learning_dedup.py test-learning-dedup.sh "casi igual sin --decision: rc 1" sin-bloqueo
caso "solo-vecinos escribe"    journal-emit.py m_learning_dedup.py test-learning-dedup.sh "solo-vecinos: ningun evento" solo-vecinos-escribe
T=test-nota-sin-lector.sh
caso "--nota sin lector"        journal-emit.py m_nota_sin_lector.py $T "pendiente.expire con nota texto sale con error" sin-rechazo
caso "--nota en learning.add"   journal-emit.py m_nota_sin_lector.py $T "learning.add sin --supersedes con nota texto sale con error" add-sin-rechazo
caso "--nota por verdad"        journal-emit.py m_nota_sin_lector.py $T "pendiente.add con nota vacia sale con error" nota-por-verdad
caso "--nota lector de mas"     journal-emit.py m_nota_sin_lector.py $T "pendiente.add con nota texto sale con error" lector-de-mas
T=test-flags-sin-lector.sh
caso "flag sin lector"          journal-emit.py m_flags_sin_lector.py $T "pendiente.add --dias rechaza" sin-rechazo
caso "fila con flag de mas"     journal-emit.py m_flags_sin_lector.py $T "pendiente.add --dias rechaza" fila-de-mas
caso "fila con flag de menos"   journal-emit.py m_flags_sin_lector.py $T "pendiente.expire --line pasa con su evento" fila-de-menos
caso "flag comun de mas"        journal-emit.py m_flags_sin_lector.py $T "pendiente.reopen --text rechaza" comunes-de-mas
caso "argv sin abreviaturas"    journal-emit.py m_flags_sin_lector.py $T "abreviado --motiv rechaza" argv-sin-abreviar
caso "argv sin --flag=valor"    journal-emit.py m_flags_sin_lector.py $T "con igual --text=hola rechaza" argv-sin-igual
caso "flag por su valor"        journal-emit.py m_flags_sin_lector.py $T "valor vacio en --prioridad tambien rechaza" por-valor
caso "rama rechaza flag leido"  journal-emit.py m_flags_sin_lector.py $T "pendiente.relate --sin-relacion pasa con su evento" rama-rechaza
T=test-marcar-retomar.sh
caso "--hoy sin forma ancha"    marcar-retomar.py m_marcar_retomar.py $T "marcar-retomar --hoy 20261016 sale 0" sin-forma-ancha
caso "--hoy sin semana ISO"     marcar-retomar.py m_marcar_retomar.py $T "marcar-retomar --hoy 2026-W42-5 sale 0" sin-semana
caso "--hoy guiones sueltos"    marcar-retomar.py m_marcar_retomar.py $T "marcar-retomar --hoy 2026-1016 sale 2" guiones-sueltos
caso "retomar consumido"        marcar-retomar.py m_marcar_retomar.py $T "A ya no tiene _retomar" sin-quitar
caso "quitar sin guardia"       journal-compact.py m_marcar_retomar.py $T "un --quitar con otra ficha tampoco la toca" quitar-sin-guardia
caso "block deja la marca"      journal-compact.py m_marcar_retomar.py $T "block .fecha por defecto.: sin _retomar" block-deja-marca
caso "block pasado la quita"    journal-compact.py m_marcar_retomar.py $T "block con fecha pasada: la marca se queda" block-sin-fecha
caso "block de evento viejo"    journal-compact.py m_marcar_retomar.py $T "un evento anterior .sin quita_retomar. no toca la marca" block-evento-viejo
caso "window deja la marca"     journal-compact.py m_marcar_retomar.py $T "window futura: sin _retomar" window-deja-marca
caso "estado no aparca"         marcar-retomar.py m_marcar_retomar.py $T "bloqueado por quien y con su fecha" estado-no-aparca
caso "estado pisa _revisar"     marcar-retomar.py m_marcar_retomar.py $T "y lo conserva" estado-pisa-revisar
caso "dia contra hora"          marcar-retomar.py m_marcar_retomar.py test-revisar-hora.sh "mismo dia: bloquea y conserva la hora" dia-sin-hora
caso "marca un bloqueado"       marcar-retomar.py m_marcar_retomar.py $T "sin _revisar: sin marca" marca-bloqueado
caso "bloqueado vencido"        marcar-retomar.py m_marcar_retomar.py $T "_revisar pasado: se marca" bloqueado-vencido
T=test-fecha-iso.sh
caso "emisor sin regex de fecha" journal-emit.py m_fecha_iso.py $T "pendiente.add --creado 20261016: error" sin-regex
caso "compactador sin regex"    journal-compact.py m_fecha_iso.py $T "creado ancho: la cuarentena es por la fecha, no error-interno" sin-regex
caso "fecha solo en learning"   journal-compact.py m_fecha_iso.py $T "resolve con fecha ancha: va a cuarentena" sin-fecha-generica
T=test-fecha-ficha.sh; L=m_fecha_ficha.py
caso "fecha de ficha en UTC"      fecha-ficha.py $L $T "A1 fecha local a las 20:00" fecha-utc
caso "plantilla con date -u"      ../templates/checkpoint-3t.md $L $T "B1 cierre a las 20:00" plantilla-date-u
caso "sello sin evidencia"        stamp-session-id.py $L $T "C1 ficha con fecha UTC escrita por la sesion" sello-sin-evidencia
caso "sello: evidencia gratis"    stamp-session-id.py $L $T "C2 ficha con fecha UTC que la sesion no escribio" sello-evidencia-gratis
caso "sello: un Edit basta"       stamp-session-id.py $L $T "C9 ficha con fecha UTC solo editada" sello-edit-vale
caso "audit: un Edit basta"       checkpoint-audit.py $L $T "D12 ficha a un dia que la sesion solo edito" audit-edit-vale
caso "sello: Write fallido vale"  pendientes_afines.py $L $T "C10 ficha con fecha UTC y un Write que fallo" write-fallido-vale
caso "sello en seco escribe"      stamp-session-id.py $L $T "C6 --dry-run" seco-escribe
caso "audit sin ficha.session_id" checkpoint-audit.py $L $T "D1 ficha de la sesion sin sello y con la variable" audit-sin-chequeo
caso "audit sin la variable"      checkpoint-audit.py $L $T "D2 ficha de la sesion sin sello y sin la variable" audit-sin-variable
caso "audit sobre ficha ajena"    checkpoint-audit.py $L $T "D5 ficha ajena del mismo dia" audit-ficha-ajena
caso "audit: comando que no sirve" checkpoint-audit.py $L $T "D7b ficha que el sello rechaza" audit-comando-siempre
caso "fecha: instante sin zona"   fecha-ficha.py $L $T "A8 --ahora sin zona" ahora-sin-zona
caso "fecha: slug con .md"        fecha-ficha.py $L $T "A9 slug con .md" slug-con-md
caso "sello: UTC sin limite"      stamp-session-id.py $L $T "C8 ficha a un dia de la fecha UTC" sello-utc-margen
caso "audit sella al mirar"       checkpoint-audit.py $L $T "D1b la auditoria no sella" audit-sin-seco
caso "audit sobre ficha vieja"    checkpoint-audit.py $L $T "D9 ficha vieja que la sesion edito" audit-ficha-ajena
caso "audit sin transcripcion, vieja" checkpoint-audit.py $L $T "D10b id sin transcripcion, ficha vieja" audit-sin-cerca
caso "audit: comando sin comillas" checkpoint-audit.py $L $T "D3 el comando del hallazgo sella" audit-sin-comillas
caso "hook pasa la variable"      checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "el hook con CLAUDE_CODE_SESSION_ID no exige" hook-con-variable
T=test-error-interno.sh
caso "sin red de error-interno" journal-compact.py m_error_interno.py $T "text=1: el malo va a cuarentena" sin-captura
caso "OSError a cuarentena"     journal-compact.py m_error_interno.py $T "OSError: el evento sigue en pending" captura-oserror
caso "OSError rompe amend"      journal-compact.py m_error_interno.py test-session-amend.sh "el evento sigue en pending" captura-oserror
caso "decode a cuarentena"      journal-compact.py m_error_interno.py $T "UnicodeDecodeError: el evento sigue en pending" captura-decode
caso "error-interno sin deshacer" journal-compact.py m_error_interno.py $T "resolve nota lista: los indices quedan como estaban" sin-deshacer
caso "deshacer sin foto"        journal-compact.py m_error_interno.py $T "resolve nota lista: los indices quedan como estaban" sin-foto
caso "deshacer sin desanotar"   journal-compact.py m_error_interno.py $T "reopen forzado: ninguna anotacion queda viva" sin-desanotar
caso "deshacer sin huella"      journal-compact.py m_error_interno.py $T "resolve nota lista: y no reporta deriva" sin-huella
caso "temporal sin borrar"      journal-compact.py m_error_interno.py $T "atomic_write con sustituto: sin temporales sueltos" sin-borrar-tmp
caso "restaurar deja temporal"  journal-compact.py m_error_interno.py $T "restauracion rota: sin temporales sueltos" restaura-deja-tmp
caso "deshacer sin rmdir"       journal-compact.py m_error_interno.py $T "pendientes/ nuevo: el directorio que creo el evento no queda" sin-borrar-dirs
caso "dirs sin apuntar"         journal-compact.py m_error_interno.py $T "a/b/c nuevos: no queda ninguno" sin-apuntar-dirs
caso "apunta dirs previos"      journal-compact.py m_error_interno.py $T "a previo, b/c nuevos: a sigue" apunta-previos
# 2.63.22: aviso de snippet viejo al pegar, paso compartido al cerrar, ➕ sin el Alta. Cada caso
# nombra su suite (sin $T) para no cambiar la de los casos de arriba ni la de los de abajo.
caso "vigente sin paso cerrado" snippet-vigente.py m_paso_vigente.py test-snippet-vigente.sh "dice cerrado con fecha" vigente-sin-cerrado
caso "vigente sin ficha nueva"  snippet-vigente.py m_paso_vigente.py test-snippet-vigente.sh "nombra la ficha nueva" vigente-sin-ficha-nueva
caso "vigente sin marca"        snippet-vigente.py m_paso_vigente.py test-snippet-vigente.sh "nombra la ficha de la marca" vigente-sin-marca
caso "vigente sin tarjeta mod"  snippet-vigente.py m_paso_vigente.py test-snippet-vigente.sh "avisa por el id de la tarjeta" vigente-sin-tarjeta-mod
caso "vigente mismo dia"        snippet-vigente.py m_paso_vigente.py test-snippet-vigente.sh "sin salida" vigente-mismo-dia-sin-mtime
caso "vigente sin comando"      snippet-vigente.py m_paso_vigente.py test-snippet-vigente.sh "tecleado: /cmd Retomamos" vigente-sin-comando
caso "vigente comando sin marca" snippet-vigente.py m_paso_vigente.py test-snippet-vigente.sh "se lee entero" vigente-comando-sin-marca
caso "vigente marca sin fecha"  snippet-vigente.py m_paso_vigente.py test-snippet-vigente.sh "marca a una ficha mas vieja" vigente-marca-sin-fecha
caso "vigente sin Proyecto:"   snippet-vigente.py m_paso_vigente.py test-snippet-vigente.sh "avisa del id cerrado" vigente-sin-proyecto
caso "vigente comando sin Proyecto:" snippet-vigente.py m_paso_vigente.py test-snippet-vigente.sh "como argumento de un comando" vigente-comando-sin-proyecto
caso "vigente sh sin tilde"     snippet-vigente.sh m_paso_vigente.py test-snippet-vigente.sh "tilde tal cual" vigente-sh-sin-tilde
caso "vigente stdin sin utf8"  snippet-vigente.py m_paso_vigente.py test-snippet-vigente.sh "stdin no UTF-8" vigente-stdin-sin-utf8
caso "cierre sin paso compartido" checkpoint-audit.py m_paso_vigente.py test-paso-compartido.sh "la segunda ficha" audit-sin-paso-compartido
caso "paso compartido otro dia" checkpoint-audit.py m_paso_vigente.py test-paso-compartido.sh "otro dia" audit-compartido-cualquier-dia
caso "guard sin paso compartido" checkpoint-close-guard.sh m_paso_vigente.py test-checkpoint-close-guard.sh "la revision trae el aviso del paso compartido" guard-sin-compartido
# 2.63.43: el Proximo paso no es trabajo de la sesion (auditoria del 2026-10-22).
caso "ajeno: update en el cierre"  paso_ajeno.py m_paso_ajeno.py test-paso-ajeno.sh "paso no trabajado: solo lo ordeno en el cierre" ajeno-cierre-cuenta
caso "ajeno: SendMessage cuenta"   paso_ajeno.py m_paso_ajeno.py test-paso-ajeno.sh "solo un SendMessage" ajeno-mensaje-cuenta
caso "ajeno: comando viejo"        paso_ajeno.py m_paso_ajeno.py test-paso-ajeno.sh "un comando de hace 3 h" ajeno-sin-ventana
caso "ajeno: la otra ya cerro"     paso_ajeno.py m_paso_ajeno.py test-paso-ajeno.sh "la otra sesion cerro despues" ajeno-cierre-no-libera
caso "ajeno: cierre de la otra"    paso_ajeno.py m_paso_ajeno.py test-paso-ajeno.sh "su turno de cierre nombra el id" ajeno-cierre-otra-cuenta
caso "ajeno: memoria de la otra"   paso_ajeno.py m_paso_ajeno.py test-paso-ajeno.sh "solo edita memory/" ajeno-memoria-otra-cuenta
caso "ajeno: otro proyecto"        paso_ajeno.py m_paso_ajeno.py test-paso-ajeno.sh "otro proyecto" ajeno-cualquier-proyecto
caso "ajeno: convierte todo (2.136.1)" paso_ajeno.py m_paso_ajeno.py test-paso-ajeno.sh "2002 lineas, la halla y convierte solo 2" ajeno-convierte-todo
caso "ajeno: el cierre termina (2.136.1)" paso_ajeno.py m_paso_ajeno.py test-paso-ajeno.sh "vuelve a trabajarlo tras cerrar: si cuenta" ajeno-cierre-no-acaba
caso "guard con plazo (2.136.1)" checkpoint-close-guard.sh m_paso_ajeno.py test-checkpoint-close-guard.sh "script lento: dice cual quedo sin revisar" guard-sin-plazo
caso "guard dice lo que no reviso (2.136.1)" checkpoint-close-guard.sh m_paso_ajeno.py test-checkpoint-close-guard.sh "script lento: dice cual quedo sin revisar" guard-calla-sin-tiempo
caso "guard pide el comando lento (2.136.1)" checkpoint-close-guard.sh m_paso_ajeno.py test-checkpoint-close-guard.sh "script lento: pide tambien el comando que no termino" guard-olvida-lento
caso "ajeno: extras no cuentan (2.70.0)" paso_ajeno.py m_paso_ajeno.py test-hilo-propio.sh "extra heredado no tocado de paso: SALTADO" ajeno-extras-cuentan
caso "audit bloquea (2.70.0)"      checkpoint-audit.py m_paso_ajeno.py test-hilo-propio.sh "otra ventana viva corrio comandos con el paso: SALTADO" audit-no-bloquea
caso "audit no exige lo de otra ventana (2.70.0)" checkpoint-audit.py m_paso_ajeno.py test-hilo-propio.sh "y la salida que pide, ninguno — lo lleva otra sesion, la acepta snippet.hilo" hilo-exige-ocupado
caso "audit hilo propio libra (2.70.0)" checkpoint-audit.py m_paso_ajeno.py test-hilo-propio.sh "uno de un plan que la sesion edito: HECHO" audit-hilo-no-libra
caso "audit sin paso no trabajado" checkpoint-audit.py m_paso_ajeno.py test-paso-ajeno.sh "paso no trabajado: solo lo ordeno" audit-sin-paso-no-trabajado
caso "audit ilegible afirma"      checkpoint-audit.py m_paso_ajeno.py test-paso-ajeno.sh "y dice no aplica" audit-ilegible-afirma
caso "audit sin otra ventana"      checkpoint-audit.py m_paso_ajeno.py test-paso-ajeno.sh "otra ventana corre comandos" audit-sin-otra-ventana
caso "guard sin paso ajeno"        checkpoint-close-guard.sh m_paso_ajeno.py test-checkpoint-close-guard.sh "la revision trae el aviso del paso ajeno" guard-sin-ajeno
caso "guard sin transcript"        checkpoint-close-guard.sh m_paso_ajeno.py test-checkpoint-close-guard.sh "la revision trae el aviso del paso ajeno" guard-sin-transcript

# 2.71.0: un Proximo paso que espera uso real o tiempo, sin fecha ISO (cierre de 2.70.0).
caso "espera: tiempo"             pendientes_afines.py m_espera_uso.py test-espera-uso.sh "caso real: 'de los proximos dias'" espera-sin-tiempo
caso "espera: version publicada"  pendientes_afines.py m_espera_uso.py test-espera-uso.sh "version que la ficha publico" espera-sin-version
caso "espera: version ajena"      pendientes_afines.py m_espera_uso.py test-espera-uso.sh "version que NO publico la ficha" espera-cualquier-version
caso "espera: banco cuenta"       pendientes_afines.py m_espera_uso.py test-espera-uso.sh "prueba montada" espera-banco-cuenta
caso "espera: reload cuenta"      pendientes_afines.py m_espera_uso.py test-espera-uso.sh "tras /reload-plugins" espera-reload-cuenta
caso "espera: sin ficha todavia"  pendientes_afines.py m_espera_uso.py test-espera-uso.sh "ficha aun sin escribir" espera-sin-ficha-calla
caso "audit espera bloquea"       checkpoint-audit.py m_espera_uso.py test-espera-uso.sh "caso real: SALTADO" audit-espera-no-bloquea
caso "audit espera corte"         checkpoint-audit.py m_espera_uso.py test-espera-uso.sh "ficha anterior al corte: HECHO como antes" audit-espera-sin-corte
caso "emit avisa espera"          journal-emit.py m_espera_uso.py test-espera-uso.sh "aviso al nacer sin --revisar" emit-sin-aviso
caso "emit calla con revisar"     journal-emit.py m_espera_uso.py test-espera-uso.sh "sin aviso con --revisar" emit-aviso-con-revisar

# 2.74.2: hilo_planes no cuenta un Bash que solo lee el plan (p-c5754b857b).
caso "plan: cualquier mencion"     paso_ajeno.py m_plan_destino.py test-hilo-propio.sh "cat plan > /tmp/x: nada" plan-cualquier-mencion
caso "plan: sin tee"               paso_ajeno.py m_plan_destino.py test-hilo-propio.sh "tee -a plan: cuenta" plan-sin-tee
caso "plan: sin copia"             paso_ajeno.py m_plan_destino.py test-hilo-propio.sh "scp al plan" plan-sin-copia
caso "plan: sin variable"          paso_ajeno.py m_plan_destino.py test-hilo-propio.sh "ruta en variable de shell y >>" plan-sin-variable
caso "plan: sin destino no cuenta" paso_ajeno.py m_plan_destino.py test-hilo-propio.sh "python con la ruta en una variable: cuenta" plan-sin-destino-no-cuenta
# 2.143.0: con `open(`/`sed -i`/`.write`, leer o citar el plan no lo mete.
caso "plan: open de lectura"        paso_ajeno.py m_plan_destino.py test-hilo-propio.sh "de lectura del propio plan: nada" plan-open-lectura
caso "plan: grep cuenta"             paso_ajeno.py m_plan_destino.py test-hilo-propio.sh "sed -i de otro fichero y grep del plan: nada" plan-lector-cuenta
caso "plan: la cita cuenta"          paso_ajeno.py m_plan_destino.py test-hilo-propio.sh "la ficha que se escribe cita el plan: nada" plan-cita-cuenta
caso "plan: modo en variable"        paso_ajeno.py m_plan_destino.py test-hilo-propio.sh "modo en una variable: cuenta" plan-modo-variable
caso "plan: grep -l lee"             paso_ajeno.py m_plan_destino.py test-hilo-propio.sh "grep -l plan | xargs sed -i: cuenta" plan-grep-l-lee
caso "plan: ilegible no cuenta"      paso_ajeno.py m_plan_destino.py test-hilo-propio.sh "comando que no se sabe leer: cuenta" plan-ilegible-no-cuenta
caso "plan: heredoc de un lector"    paso_ajeno.py m_plan_destino.py test-hilo-propio.sh "un script creado con cat <<E y corrido con el plan: cuenta" plan-heredoc-lee
caso "plan: copia editada"           escrituras_bash.py m_plan_destino.py test-hilo-propio.sh "una copia del plan editada por argumento: cuenta" cita-copia-editada
caso "plan: ruta entera"             escrituras_bash.py m_plan_destino.py test-hilo-propio.sh "el plan lo escribe un ayudante: cuenta" cita-ruta-entera
caso "trabajo: cualquier cita"     paso_ajeno.py m_trabajo_id.py test-hilo-propio.sh "update que salio bien y cita un tercero" trabajo-cualquier-cita
caso "trabajo: sin fallo"           paso_ajeno.py m_trabajo_id.py test-hilo-propio.sh "resolve que fallo" trabajo-sin-fallo
caso "trabajo: solo linea del id"   paso_ajeno.py m_trabajo_id.py test-hilo-propio.sh "stdout a /dev/null" trabajo-solo-linea
caso "trabajo: sin ids impresos"    paso_ajeno.py m_trabajo_id.py test-hilo-propio.sh "resolve en un bucle" trabajo-sin-impresos
caso "trabajo: vecinos es fallo"     paso_ajeno.py m_trabajo_id.py test-hilo-propio.sh "learning.add con sus vecinos" trabajo-vecinos-fallo
caso "trabajo: relate impreso"      paso_ajeno.py m_trabajo_id.py test-hilo-propio.sh "relate impreso junto a un bucle" trabajo-relate-impreso
caso "trabajo: sin tramos"          paso_ajeno.py m_trabajo_id.py test-hilo-propio.sh "--id antes de --type" trabajo-sin-tramos
caso "trabajo: sin mascara opcion"  paso_ajeno.py m_trabajo_id.py test-hilo-propio.sh "dentro del --text entre comillas" trabajo-sin-mascara-opcion
caso "trabajo: sin mascara heredoc" paso_ajeno.py m_trabajo_id.py test-hilo-propio.sh "dentro de un heredoc de python" trabajo-sin-mascara-heredoc
caso "trabajo: heredoc shell tapado" paso_ajeno.py m_trabajo_id.py test-hilo-propio.sh "heredoc a bash" trabajo-heredoc-shell-tapado
caso "trabajo: false cuenta"        paso_ajeno.py m_trabajo_id.py test-hilo-propio.sh "false && update" trabajo-false-cuenta
caso "trabajo: or true cuenta"      paso_ajeno.py m_trabajo_id.py test-hilo-propio.sh "|| true sin la linea del id" trabajo-or-true-cuenta
caso "trabajo: echo hereda"        paso_ajeno.py m_trabajo_id.py test-hilo-propio.sh "echo --id tras" trabajo-echo-hereda
caso "trabajo: variable no hereda"  paso_ajeno.py m_trabajo_id.py test-hilo-propio.sh "sin --type propio" trabajo-variable-no-hereda
caso "trabajo: printf cuenta"       paso_ajeno.py m_trabajo_id.py test-hilo-propio.sh "printf de un id citado" trabajo-printf-cuenta
caso "trabajo: sin variable"        paso_ajeno.py m_trabajo_id.py test-hilo-propio.sh "ids de un fichero" trabajo-sin-variable
# 2.77.0 (p-9a91222f5c): un Edit/Write cuenta solo si la ruta nombra el id y no es un temporal.
caso "trabajo: edit cualquier cita" paso_ajeno.py m_trabajo_edit_ruta.py test-paso-ajeno.sh "cita: no cuenta" edit-cualquier-cita
caso "trabajo: edit temporal cuenta" paso_ajeno.py m_trabajo_edit_ruta.py test-paso-ajeno.sh "temporal: no cuenta" edit-temporal-cuenta
caso "trabajo: edit nunca cuenta"   paso_ajeno.py m_trabajo_edit_ruta.py test-paso-ajeno.sh "edita: esperaba" edit-nunca
# 2.88.0 (p-fdfc2fa06c, C1 de plan-tomado-por): marca «tomado por» y avisos a las dos ventanas.
caso "tomado: sin te lo tomaron"    tomados.py m_tomados.py test-tomado-por.sh "3: B recibe «te lo tomaron»" sin-te-lo-tomaron
caso "tomado: avisa siempre"        tomados.py m_tomados.py test-tomado-por.sh "sale una sola vez" avisa-siempre
caso "tomado: vida sin pid"         tomados.py m_tomados.py test-tomado-por.sh "12: A recibe el aviso aunque B lleve 3 h" vida-sin-pid
caso "tomado: muerta sigue viva"    tomados.py m_tomados.py test-tomado-por.sh "muerta: el pid muerto no avisa" muerta-viva
caso "tomado: temporal marca"       tomados.py m_tomados.py test-tomado-por.sh "no marca: Write en /tmp" temporal-marca
caso "tomado: update fallido marca" tomados.py m_tomados.py test-tomado-por.sh "7: el update de B que fallo no marca" update-fallido-marca
caso "tomado: cierre fallido quita" tomados.py m_tomados.py test-tomado-por.sh "session.add que fallo no quita" cierre-fallido-quita
caso "tomado: el cierre remarca"    tomados.py m_tomados.py test-tomado-por.sh "resolve y session.add en un comando no repite" cierre-remarca
caso "tomado: checkpoint marca"     tomados.py m_tomados.py test-tomado-por.sh "un update del cierre sobre el id de otra ventana no avisa" checkpoint-marca
caso "tomado: envuelto marca"       tomados.py m_tomados.py test-tomado-por.sh "no marca: mensaje de un subagente a media frase" envuelto-marca
# p-f6e7be7f35: el Step 8a2 avisa si otra ventana viva tiene marcado el id del Proximo paso.
caso "step8: no consulta"           marcar-retomar.py m_step8_tomados.py test-step8-tomados.sh "1: un aviso" no-consulta
caso "step8: propia avisa"          tomados.py m_step8_tomados.py test-step8-tomados.sh "2: sin aviso" propia-avisa
caso "step8: muerta avisa"          tomados.py m_step8_tomados.py test-step8-tomados.sh "3: sin aviso" muerta-avisa
caso "step8: cerrada avisa"         tomados.py m_step8_tomados.py test-step8-tomados.sh "4: sin aviso" cerrada-avisa
caso "step8: nombre viejo"          tomados.py m_step8_tomados.py test-step8-tomados.sh "1b: nombra la ventana" nombre-viejo
caso "step8: hora sin dia"          tomados.py m_step8_tomados.py test-step8-tomados.sh "1b: la hora lleva su dia" hora-sin-dia
caso "step8: hilo exige lo tomado"  checkpoint-audit.py m_paso_ajeno.py test-hilo-propio.sh "marcado por otra ventana viva en .tomados.json" hilo-exige-tomado
caso "step8: otra cita cuenta"      paso_ajeno.py m_paso_ajeno.py test-paso-ajeno.sh "otra ventana, cita: no cuenta" otras-cita-cuenta
caso "step8: otra temporal cuenta"  paso_ajeno.py m_paso_ajeno.py test-paso-ajeno.sh "otra ventana, temporal: no cuenta" otras-temporal-cuenta
caso "resumen: es pedido"           paso_ajeno.py m_paso_ajeno.py test-paso-ajeno.sh "resumen que cita el id: no cuenta" resumen-es-pedido
caso "resumen: abre turno"          paso_ajeno.py m_paso_ajeno.py test-paso-ajeno.sh "compactar a mitad del cierre no abre turno" resumen-abre-turno
caso "resumen: es cierre"           paso_ajeno.py m_paso_ajeno.py test-paso-ajeno.sh "resumen con la marca del checkpoint: no es un cierre" resumen-es-cierre
caso "resumen: guard abre turno"    checkpoint-close-guard.sh m_paso_ajeno.py test-checkpoint-close-guard.sh "compactar a mitad del cierre: sigue bloqueando" guard-resumen-abre-turno
caso "resumen: guard dispara"       checkpoint-close-guard.sh m_paso_ajeno.py test-checkpoint-close-guard.sh "resumen que copia la marca del comando: silencio" guard-resumen-dispara
caso "step8: sin sid consulta"      tomados.py m_step8_tomados.py test-step8-tomados.sh "7: sin aviso" sin-sid-consulta
caso "step8: ruta B mal"            tomados.py m_step8_tomados.py test-step8-tomados.sh "ruta modelo B" ruta-b-mal
caso "step8: ruta A mal"            tomados.py m_step8_tomados.py test-step8-tomados.sh "ruta modelo A" ruta-a-mal
caso "tomado: memoria relativa"     tomados.py m_tomados.py test-tomado-por.sh "no marca: Write en memory/ relativa" memoria-relativa-marca
caso "tomado: extras marcan"       tomados.py m_tomados.py test-tomado-por.sh "el extra del snippet no se marca" extras-marcan
caso "tomado: aparcada marca"        tomados.py m_tomados.py test-tomado-por.sh "Tarea principal aparcada: marca solo el paso" aparcada-marca
caso "tomado: vencida parada"        tomados.py m_tomados.py test-tomado-por.sh "Tarea principal esperando, con la fecha ya cumplida" vencida-parada
caso "tomado: relevo avisa" tomados.py m_tomados.py test-tomado-por.sh "relevo: la que llega no recibe aviso" relevo-avisa
caso "tomado: inyectado reabre" tomados.py m_tomados.py test-tomado-por.sh "inyectado: el update del cierre no avisa" inyectado-reabre
caso "tomado: fork avisa" tomados.py m_tomados.py test-tomado-por.sh "fork: no avisa de su original" fork-avisa
caso "tomado: fork abierta calla" tomados.py m_tomados.py test-tomado-por.sh "fork: si la original sigue abierta, si avisa" fork-abierta-calla
caso "tomado: fork no quita" tomados.py m_tomados.py test-tomado-por.sh "fork: su session.add quita" fork-no-quita
caso "tomado: subagente avisa" tomados.py m_tomados.py test-tomado-por.sh "subagente: dentro no sale" subagente-avisa
caso "step8: fork original avisa" tomados.py m_step8_tomados.py test-step8-tomados.sh "1c: sin aviso" fork-original-avisa

# 2.64.0: cuatro avisos del pendiente con texto falso (incidente real del 2026-10-24).
caso "aviso sin comprobar hits"    print-pendiente-opcional.py m_avisos_pendiente.py test-aviso-pendiente-otra-ventana.sh "sin otras ventanas" aviso-siempre
caso "guard sin aviso del 🔔"      checkpoint-close-guard.sh m_avisos_pendiente.py test-checkpoint-close-guard.sh "la revision trae el aviso del 🔔" guard-sin-aviso-pendiente
caso "guard sin aviso del hilo"    checkpoint-close-guard.sh m_avisos_pendiente.py test-checkpoint-close-guard.sh "la revision trae el aviso del hilo" guard-sin-aviso-hilo
caso "guard sin aviso de prosa"    checkpoint-close-guard.sh m_avisos_pendiente.py test-checkpoint-close-guard.sh "la revision trae el aviso de la pregunta" guard-sin-aviso-prosa
caso "prosa sin corte de emoji"    checkpoint-close-guard.sh m_avisos_pendiente.py test-checkpoint-close-guard.sh "dentro de un fence o de los bloques" prosa-sin-corte-emoji
caso "prosa sin signo de apertura" checkpoint-close-guard.sh m_avisos_pendiente.py test-checkpoint-close-guard.sh "una pregunta sin" prosa-sin-signo
caso "hilo cuenta el update"       paso_ajeno.py m_avisos_pendiente.py test-aviso-hilo-sin-reconciliar.sh "actualizo un pendiente del grupo" hilo-sin-update
caso "hilo cuenta el alta"         paso_ajeno.py m_avisos_pendiente.py test-aviso-hilo-sin-reconciliar.sh "creo uno nuevo que nombra" hilo-sin-alta
caso "hilo alta suelta"            paso_ajeno.py m_avisos_pendiente.py test-aviso-hilo-sin-reconciliar.sh "pendiente.add suelto no apaga" hilo-alta-suelta
caso "hilo sin Bash"               paso_ajeno.py m_avisos_pendiente.py test-aviso-hilo-sin-reconciliar.sh "plan escrito por Bash" hilo-sin-bash
caso "hilo plan leido"            paso_ajeno.py m_avisos_pendiente.py test-aviso-hilo-sin-reconciliar.sh "un plan leido en un Bash que escribe otro fichero" hilo-plan-leido
caso "hilo y su propia ficha"      paso_ajeno.py m_avisos_pendiente.py test-aviso-hilo-sin-reconciliar.sh "solo edito su propia ficha" hilo-ficha-propia
caso "hilo sin id nombrado"        paso_ajeno.py m_avisos_pendiente.py test-aviso-hilo-sin-reconciliar.sh "plan: el nombrado sale aunque" hilo-sin-id-nombrado
caso "hilo id sin texto del Edit"  paso_ajeno.py m_avisos_pendiente.py test-aviso-hilo-sin-reconciliar.sh "handoff: el nombrado sale aunque" hilo-id-sin-texto-edit
caso "hilo id sin Bash"            paso_ajeno.py m_avisos_pendiente.py test-aviso-hilo-sin-reconciliar.sh "plan escrito por Bash: el nombrado sale" hilo-id-sin-bash
caso "hilo id sin bloqueo"         paso_ajeno.py m_avisos_pendiente.py test-aviso-hilo-sin-reconciliar.sh "el nombrado bloqueado no sale" hilo-id-sin-bloqueo
caso "hilo id con Write"          paso_ajeno.py m_avisos_pendiente.py test-aviso-hilo-sin-reconciliar.sh "un Write del archivo entero" hilo-id-con-write
caso "hilo id Bash con ficha"      paso_ajeno.py m_avisos_pendiente.py test-aviso-hilo-sin-reconciliar.sh "un Bash que escribe el plan y una ficha" hilo-id-bash-ficha
caso "audit sin hilo"              checkpoint-audit.py m_avisos_pendiente.py test-aviso-hilo-sin-reconciliar.sh "plan editado: aviso" audit-sin-hilo
caso "solape sin aviso"            journal-emit.py m_avisos_pendiente.py test-aviso-solape-pendiente.sh "mismo fichero que un pendiente abierto" solape-sin-aviso
caso "solape con plan completado"  journal-emit.py m_avisos_pendiente.py test-aviso-solape-pendiente.sh "un plan completado no avisa" solape-plan-completado
caso "solape sin plan propuesto"   journal-emit.py m_avisos_pendiente.py test-aviso-solape-pendiente.sh "plan propuesto" solape-sin-propuesto
caso "solape con generico"         journal-emit.py m_avisos_pendiente.py test-aviso-solape-pendiente.sh "generico" solape-generico

# 2.63.33: `ninguno` con un plan `active` sin pendiente ligado (p-7fd6a82eaa). Cada caso nombra su
# suite (sin $T), igual que los de 2.63.22.
caso "ninguno plan sin rechazo"  checkpoint-audit.py m_ninguno_plan.py test-ninguno-plan-activo.sh "rechaza y nombra el plan" plan-sin-rechazo
caso "ninguno plan liga prosa"   checkpoint-audit.py m_ninguno_plan.py test-ninguno-plan-activo.sh "la prosa no liga" plan-liga-prosa
caso "ninguno plan cualquiera"   checkpoint-audit.py m_ninguno_plan.py test-ninguno-plan-activo.sh "plan cerrado" plan-cualquier-estado

# 2.65.1: titulo corto en Tier 2 (2.63.47, p-206fd62e68) y puente viejo (2.64.2, p-6ba77d2ea4)
# (p-f324d6604f). Los asertos son los de test-tier2-limites.sh y test-update-puente.sh.
caso "titulo sin tope"             journal-emit.py m_tier2_limites.py test-tier2-limites.sh "titulo de 201 caracteres: rechazado" emit-titulo-sin-tope
caso "titulo vacio pasa"           journal-emit.py m_tier2_limites.py test-tier2-limites.sh "titulo vacio: rechazado" emit-titulo-vacio-pasa
caso "titulo sin detalle en Tier 3" journal-emit.py m_tier2_limites.py test-tier2-limites.sh "la fila lleva titulo y detalle entero" emit-titulo-pierde-detalle
caso "sin aviso de texto largo"    journal-emit.py m_tier2_limites.py test-tier2-limites.sh "avisa por stderr y nombra --titulo" emit-sin-aviso-largo
caso "update pierde el detalle"    journal-compact.py m_tier2_limites.py test-tier2-limites.sh "update: Tier 3 conserva el detalle" compact-update-pierde-detalle
caso "fila mensual sin detalle"    journal-compact.py m_tier2_limites.py test-tier2-limites.sh "la fila lleva titulo y detalle entero" compact-sin-detalle-en-fila
caso "alcance sin recorte"         print-pendientes-alcance.py m_tier2_limites.py test-tier2-limites.sh "el tocado largo sale recortado" alcance-sin-recorte
caso "alcance vencido con hoy"     print-pendientes-alcance.py m_tier2_limites.py test-tier2-limites.sh "sale con motivo hoy, no vencido" alcance-vencido-incluye-hoy
caso "alcance con futuros"         print-pendientes-alcance.py m_tier2_limites.py test-tier2-limites.sh "no imprime el futuro" alcance-imprime-futuros
caso "tamano sin largas"           print-tier2-tamano.py m_tier2_limites.py test-tier2-limites.sh "linea larga: GRANDE" tamano-sin-largas
caso "tamano sin bytes"            print-tier2-tamano.py m_tier2_limites.py test-tier2-limites.sh "fichero sin lineas largas pasa --grande" tamano-sin-bytes
caso "puente casa todo"            update-puente.py m_tier2_limites.py test-update-puente.sh "sin salida" puente-casa-todo
caso "puente sin copia"            update-puente.py m_tier2_limites.py test-update-puente.sh "deja copia identica" puente-sin-copia
caso "puente dry-run escribe"      update-puente.py m_tier2_limites.py test-update-puente.sh "dry-run: no escribe" puente-dry-escribe
caso "puente aviso nombra lo que cambio" session-start.sh m_tier2_limites.py test-update-puente.sh "solo Checkpoint: no dice Tier 2" puente-aviso-siempre-tier2
caso "puente avisa de partida" session-start.sh m_tier2_limites.py test-update-puente.sh "memoria partida" puente-sin-aviso-partida
caso "puente linea de Checkpoint"  update-puente.py m_tier2_limites.py test-update-puente.sh "solo la linea de Checkpoint: ACTUALIZADO" puente-sin-checkpoint
# migrar-tier2.py (2.66.0, p-206fd62e68 propuesta f): el texto largo ya escrito pasa a Tier 3 sin perderse.
caso "migrar dry-run escribe"      migrar-tier2.py m_migrar_tier2.py test-migrar-tier2.sh "dry-run: no escribe nada" dry-escribe
caso "migrar con pending"          migrar-tier2.py m_migrar_tier2.py test-migrar-tier2.sh "se niega \(rc=1\)" sin-negativa-pending
caso "migrar sin respaldo"         migrar-tier2.py m_migrar_tier2.py test-migrar-tier2.sh "respaldo de _pendientes.md antes de escribir" sin-respaldo
caso "migrar no escribe destino"   migrar-tier2.py m_migrar_tier2.py test-migrar-tier2.sh "topic.md: el QR va como cita al final" no-escribe-destino
caso "migrar vineta pisa detalle"  migrar-tier2.py m_migrar_tier2.py test-migrar-tier2.sh "P1: la fila mensual lleva el detalle entero" subvineta-pisa-detalle
caso "migrar pierde prosa"         migrar-tier2.py m_migrar_tier2.py test-migrar-tier2.sh "P2: fila nueva en 2026-09 con texto y prosa" pierde-prosa
caso "migrar titulo sin recorte"   migrar-tier2.py m_migrar_tier2.py test-migrar-tier2.sh "queda solo la linea larga de P3" titulo-sin-recorte
caso "migrar enlace md md"         migrar-tier2.py m_migrar_tier2.py test-migrar-tier2.sh "enlace con .md: ningun destino .md.md" enlace-md-md
caso "migrar aviso sin destino"    migrar-tier2.py m_migrar_tier2.py test-migrar-tier2.sh "aviso: calla con un learning cuyo destino no existe" aviso-destino-inexistente
caso "migrar aviso padre sin id"   migrar-tier2.py m_migrar_tier2.py test-migrar-tier2.sh "aviso: calla con una sub-vineta cuyo padre no tiene _id" aviso-vineta-padre-sin-id
caso "migrar enlace sin orden"     migrar-tier2.py m_migrar_tier2.py test-migrar-tier2.sh "sin enlace: dos ordenes, una por linea" enlace-sin-orden
caso "migrar enlace sin seccion"   migrar-tier2.py m_migrar_tier2.py test-migrar-tier2.sh "la orden impresa la acepta el emisor" enlace-sin-seccion
caso "migrar destino sin propio"   migrar-tier2.py m_migrar_tier2.py test-migrar-tier2.sh "solo enlace propio: se mueve a solo.md" destino-sin-propio
caso "migrar destino primer enlace" migrar-tier2.py m_migrar_tier2.py test-migrar-tier2.sh "Quick Reference: manda el Ver \[\[tema\]\] final" destino-primer-enlace
caso "migrar destino ultimo tabla"  migrar-tier2.py m_migrar_tier2.py test-migrar-tier2.sh "fila de tabla: manda la primera celda-enlace" destino-ultimo-en-tabla
caso "migrar propio ancla punto"    migrar-tier2.py m_migrar_tier2.py test-migrar-tier2.sh "enlace propio con #ancla: va a ancla.md" propio-sin-ancla-ni-punto
caso "migrar titulo parte enlace"   migrar-tier2.py m_migrar_tier2.py test-migrar-tier2.sh "el titulo largo no parte su enlace" titulo-parte-enlace
caso "ninguno plan sin prefijo"  checkpoint-audit.py m_ninguno_plan.py test-ninguno-plan-activo.sh "ligado con plan-<nombre>" plan-sin-prefijo
caso "ninguno plan enlace"       checkpoint-audit.py m_ninguno_plan.py test-ninguno-plan-activo.sh "forma \[\[\.\./plans" plan-enlace-estricto
caso "ninguno plan sin corte"    checkpoint-audit.py m_ninguno_plan.py test-ninguno-plan-activo.sh "antes de 2.63.33" plan-sin-corte
caso "ninguno plan con paso"     checkpoint-audit.py m_ninguno_plan.py test-ninguno-plan-activo.sh "paso real" plan-cualquier-snippet
caso "sin identidad"           journal-emit.py m_learning_dedup.py test-learning-dedup.sh "mismo texto sin --decision: rc 0" sin-identidad
caso "decision fuera"          journal-emit.py m_learning_dedup.py test-learning-dedup.sh "la decision viaja en el payload" decision-fuera-del-payload
caso "reemplaza sin supersedes" journal-emit.py m_learning_dedup.py test-learning-dedup.sh "reemplaza:2 lleva supersedes 2" reemplaza-sin-supersedes
caso "corrige sin citar"       journal-emit.py m_learning_dedup.py test-learning-dedup.sh "corrige la #6 en su sitio" corrige-sin-citar
caso "corrige aceptado"        journal-emit.py m_learning_dedup.py test-learning-dedup.sh "corrige:2: rc 1" corrige-aceptado
caso "retirada es vecina"      learning_vecinos.py m_learning_dedup.py test-learning-dedup.sh "casi igual a una RETIRADA" retirada-es-vecina
caso "medida sobre la nueva"   learning_vecinos.py m_learning_dedup.py test-learning-dedup.sh "la primera vecina es #2" medida-sobre-la-nueva
# Disparadores (2.48.0, F4 del plan de ciclo de vida de learnings): cada pieza tiene su aserto.
caso "disparadores sin peso"    recall_rank.py m_learning_disparadores.py test-learning-disparadores.sh "con peso, la regla de las frases gana" sin-peso
caso "frases sin indexar"       build-recall-index.py m_learning_disparadores.py test-learning-disparadores.sh "palabras solo de las frases encuentran" frases-sin-indexar
caso "comentario a la vista"    build-recall-index.py m_learning_disparadores.py test-learning-disparadores.sh "el texto de la unidad no lleva el comentario" mostrar-comentario
caso "update pierde frases"     journal-compact.py m_learning_disparadores.py test-learning-disparadores.sh "texto nuevo . mismo comentario" update-pierde-disparadores
caso "sin-disparadores ignorado" journal-compact.py m_learning_disparadores.py test-learning-disparadores.sh "regla viva: solo el texto" sin-disparadores-ignorado
caso "compactador sin validar"  journal-compact.py m_learning_disparadores.py test-learning-disparadores.sh "invalido: cuarentena" compactador-sin-validar
caso "marca detras"             learning_marks.py m_learning_disparadores.py test-learning-disparadores.sh "cuerpo . marcador . comentario" marca-detras
caso "acepta guiones"           learning_marks.py m_learning_disparadores.py test-learning-disparadores.sh "commit ..amend" acepta-guiones
caso "QR duplica la regla"      build-recall-index.py m_learning_disparadores.py test-learning-disparadores.sh "titulo de una regla: se salta" qr-duplica
caso "QR sin numeradas"         build-recall-index.py m_learning_disparadores.py test-learning-disparadores.sh "titulo propio: entra" qr-sin-numeradas
caso "sin plegar acentos"     recall_rank.py m_learning_disparadores.py test-learning-disparadores.sh "acentos plegados" sin-plegar
# Recall en el momento de la accion (F5 del plan de ciclo de vida de learnings).
caso "accion sin especificidad" action_match.py m_action_recall.py test-action-recall.sh "orden esperado git#1" sin-especificidad
caso "accion sin ventana"       action_match.py m_action_recall.py test-action-recall.sh "2.a llamada" sin-ventana
caso "freno siempre"            action_match.py m_action_recall.py test-action-recall.sh "con regla-vista sigue frenando" freno-siempre
caso "sin regla-vista"          action_match.py m_action_recall.py test-action-recall.sh "regla-vista en la primera llamada frena" sin-regla-vista
caso "accion sin sudo"          action_match.py m_action_recall.py test-action-recall.sh "sudo git push. deberia casar" sin-sudo
caso "accion sin rtk"           action_match.py m_action_recall.py test-action-recall.sh "rtk git push. deberia casar" sin-rtk
caso "accion sin separadores"   action_match.py m_action_recall.py test-action-recall.sh "cd x && git push" sin-separadores
caso "accion sin palabras shell" action_match.py m_action_recall.py test-action-recall.sh "do git push; done" sin-palabras-shell
caso "accion sin tope chars"    action_match.py m_action_recall.py test-action-recall.sh "tope de 1.500 caracteres" sin-tope-chars
caso "edit frena"               action_match.py m_action_recall.py test-action-recall.sh "aviso, no deny" edit-frena
caso "path sin sufijo"          action_match.py m_action_recall.py test-action-recall.sh "fragmento bin/test" path-sin-sufijo
caso "estado roto habla"        action_match.py m_action_recall.py test-action-recall.sh "estado sin permiso de escritura" estado-sin-guardar-habla
caso "indice con retiradas"     build-recall-index.py m_action_recall.py test-action-recall.sh "el indice incluye la retirada" indice-con-retiradas
caso "aviso por defecto"        action_match.py m_action_recall.py test-action-recall.sh "git commit avisa sin opt-in" aviso-por-defecto
caso "via rapida ignora opt-in" action-recall.sh m_action_recall.py test-action-recall.sh "con opt-in y sin frenos" via-rapida-ignora-optin
caso "stderr del hook"          action-recall.sh m_action_recall.py test-action-recall.sh "action_match roto .error de sintaxis" stderr-del-hook
caso "reenvia salida rota"      action-recall.sh m_action_recall.py test-action-recall.sh "action_match roto .JSON a medias" reenvia-salida-rota
caso "frenos sin contar"        build-recall-index.py m_action_recall.py test-action-recall.sh "el indice real no cuenta 2 frenos" frenos-sin-contar
# Camino del deny (ronda 1 del adversario de F5): cada arreglo con su aserto.
caso "redireccion separa"       action_match.py m_action_recall.py test-action-recall.sh "falso freno .redireccion de entrada" redireccion-separa
caso "sin heredoc"              action_match.py m_action_recall.py test-action-recall.sh "deberia frenar .heredoc y despues el comando" sin-heredoc
caso "comentario no corta"      action_match.py m_action_recall.py test-action-recall.sh "falso freno .comentario con separadores dentro" comentario-no-corta
caso "interprete sin ruta"      action_match.py m_action_recall.py test-action-recall.sh "falso freno .interprete sin ruta" interprete-sin-ruta
caso "sin bash -c"              action_match.py m_action_recall.py test-action-recall.sh "deberia frenar .bash -c" sin-bash-c
caso "sin sustituciones"        action_match.py m_action_recall.py test-action-recall.sh "deberia frenar .sustitucion" sin-sustituciones
caso "descriptor es programa"   action_match.py m_action_recall.py test-action-recall.sh "deberia frenar .redireccion delante" descriptor-es-programa
caso "vista en cualquier parte" action_match.py m_action_recall.py test-action-recall.sh "marcador dentro de un heredoc" vista-en-cualquier-parte
caso "freno truthy"             action_match.py m_action_recall.py test-action-recall.sh "freno:.no. en el indice frena" freno-truthy
caso "estado ilegible vacio"    action_match.py m_action_recall.py test-action-recall.sh "estado ilegible: volvio a frenar" estado-ilegible-vacio
caso "sin session compartida"   action_match.py m_action_recall.py test-action-recall.sh "sin session_id frena" sin-session-compartida
caso "sin lock"                 action_match.py m_action_recall.py test-action-recall.sh "lock de la sesion tomado" sin-lock
caso "lock viejo se queda"      action_match.py m_action_recall.py test-action-recall.sh "lock de hace 60 s" lock-viejo-se-queda
caso "windows sin minusculas"   action_match.py m_action_recall.py test-action-recall.sh "no normaliza Git.exe" windows-sin-minusculas
caso "heredoc solo letras"      action_match.py m_action_recall.py test-action-recall.sh "deberia frenar .heredoc numerico y despues" heredoc-solo-letras
caso "sin sustitucion proceso"  action_match.py m_action_recall.py test-action-recall.sh "deberia frenar .sustitucion de proceso" sin-sustitucion-de-proceso
caso "estado forma laxa"        action_match.py m_action_recall.py test-action-recall.sh "estado con tipos raros" estado-forma-laxa
caso "incierto adivina"         action_match.py m_action_recall.py test-action-recall.sh "heredoc con delimitador raro" incierto-adivina
caso "comillas adivina"         action_match.py m_action_recall.py test-action-recall.sh "comillas sin cerrar" comillas-adivina
caso "heredoc sin frontera"     action_match.py m_action_recall.py test-action-recall.sh "delimitador con comillas pegadas" heredoc-sin-frontera
caso "heredoc en sustitucion"   action_match.py m_action_recall.py test-action-recall.sh "heredoc dentro de una sustitucion" heredoc-en-sustitucion
caso "aritmetica como heredoc"  action_match.py m_action_recall.py test-action-recall.sh "aritmetica con << y despues" aritmetica-como-heredoc
caso "forma sin titulo"        learning_vecinos.py m_learning_dedup.py test-learning-dedup.sh "sin .*Titulo" forma-sin-titulo
caso "negrita impar"           learning_vecinos.py m_learning_dedup.py test-learning-dedup.sh "\*\* impar: rc 1" negrita-impar
caso "comilla impar"           learning_vecinos.py m_learning_dedup.py test-learning-dedup.sh "comilla invertida impar: rc 1" comilla-impar
caso "titulo largo"            learning_vecinos.py m_learning_dedup.py test-learning-dedup.sh "titulo de 201: rc 1" titulo-largo
caso "audit sin decision"      checkpoint-audit.py m_learning_dedup.py test-learning-dedup.sh "sin decision: SALTADO" audit-sin-decision
caso "audit #N inexistente"    checkpoint-audit.py m_learning_dedup.py test-learning-dedup.sh "#99 que no existe: SALTADO" audit-numero-inexistente

echo
echo "F6 (2.50.0): aviso de consolidar y learning.update --last-verified"
caso "umbral 16"               consolidate-aviso.py m_consolidate.py test-consolidate-aviso.sh "15 reglas sin estado: avisa" umbral-16
caso "cuenta vivas"            consolidate-aviso.py m_consolidate.py test-consolidate-aviso.sh "6 retiradas, sigue avisando" cuenta-vivas
caso "estado negativo vale"    consolidate-aviso.py m_consolidate.py test-consolidate-aviso.sh "-3}}': avisa desde 0" negativo-valido
caso "estado bool vale"        consolidate-aviso.py m_consolidate.py test-consolidate-aviso.sh "true}}': avisa desde 0" bool-valido
caso "h11 en el cuerpo"        consolidate-aviso.py m_consolidate.py test-consolidate-aviso.sh "la frase en el cuerpo no avisa" h11-en-cuerpo
caso "h11 sin mayusculas"      consolidate-aviso.py m_consolidate.py test-consolidate-aviso.sh "'Corregido' en minusculas no avisa" h11-insensible
caso "h11 cuenta retiradas"    consolidate-aviso.py m_consolidate.py test-consolidate-aviso.sh "una correctora ya retirada no avisa" h11-cuenta-retiradas
caso "cuenta Related"          consolidate-aviso.py m_consolidate.py test-consolidate-aviso.sh "1 de Related: cuenta 15" cuenta-related
caso "vinetas sin orden"       consolidate-aviso.py m_consolidate.py test-consolidate-aviso.sh "un par de vinetas se nombra" vinetas-sin-orden
caso "archivados cuentan"      consolidate-aviso.py m_consolidate.py test-consolidate-aviso.sh "un .archived.md no cuenta" archivados-cuentan
caso "aviso sin guarda"        consolidate-aviso.py m_consolidate.py test-consolidate-aviso.sh "aviso con un topic ilegible" aviso-sin-guarda
caso "guardar no escribe"      consolidate-aviso.py m_consolidate.py test-consolidate-aviso.sh "estado guardado" guardar-no-escribe
caso "pares cortos salen"      consolidate-aviso.py m_consolidate.py test-consolidate-aviso.sh "fragmentos de 2-3 palabras: 0 pares" sin-corte-cortos
caso "etiqueta repetida"       consolidate-aviso.py m_consolidate.py test-consolidate-aviso.sh "numero repetido: segundo lado" etiqueta-repetida
caso "descarte ignorado"       consolidate-aviso.py m_consolidate.py test-consolidate-aviso.sh "descartado: 0 pares" descarte-ignorado
caso "huella literal"          consolidate-aviso.py m_consolidate.py test-consolidate-aviso.sh "solo espacios distintos: sigue descartado" huella-literal
caso "huella fija"             consolidate-aviso.py m_consolidate.py test-consolidate-aviso.sh "un lado cambio de texto: el par vuelve" huella-fija
caso "descartar parcial"       consolidate-aviso.py m_consolidate.py test-consolidate-aviso.sh "un id ajeno: sale 1" descartar-parcial
caso "corto literal escondido" consolidate-aviso.py m_consolidate.py test-consolidate-aviso.sh "corta repetida con las mismas palabras: sale como par" corto-literal-escondido
caso "mismas palabras sin num" consolidate-aviso.py m_consolidate.py test-consolidate-aviso.sh "fragmentos de 2-3 palabras: 0 pares" mismas-palabras-sin-numeros
caso "cortos sin lista"        consolidate-aviso.py m_consolidate.py test-consolidate-aviso.sh "fragmentos: se listan aparte" cortos-sin-lista
caso "descartar sin candado"   consolidate-aviso.py m_consolidate.py test-consolidate-aviso.sh "candado tomado: sale 1" descartar-sin-candado
caso "descartar sin nota"      consolidate-aviso.py m_consolidate.py test-consolidate-aviso.sh "sin --nota: sale 2" descartar-sin-nota
caso "aviso solo al agente"    session-start.sh   m_consolidate.py test-consolidate-aviso.sh "persona: la linea" aviso-solo-agente
caso "paperclip recibe aviso"  session-start.sh   m_consolidate.py test-consolidate-aviso.sh "Paperclip: no hay linea" paperclip-no-detectado
caso "lv retrocede"            journal-compact.py m_consolidate.py test-learning-update.sh "23b una fecha anterior no retrocede" lv-retrocede
caso "lv fecha sin validar"    journal-compact.py m_consolidate.py test-learning-update.sh "23f fecha mala a mano" lv-fecha-sin-validar
caso "lv inventa frontmatter"  journal-compact.py m_consolidate.py test-learning-update.sh "23g sin frontmatter" lv-inventa-frontmatter
caso "lv ignorado"             journal-compact.py m_consolidate.py test-learning-update.sh "23a sin el campo" lv-ignorado-validador
caso "lv emisor sin validar"   journal-emit.py    m_consolidate.py test-learning-update.sh "23d fecha imposible" lv-emisor-sin-validar
caso "valla en codigo en linea" journal-compact.py m_codigo_en_linea.py test-learning-update.sh "codigo en linea que abre la linea: sin cuarentena" sin-codigo-en-linea
caso "codigo en linea borrado" journal-compact.py m_codigo_en_linea.py test-learning-update.sh "codigo al inicio y luego <: sin cuarentena" codigo-borrado
caso "cierre de otro largo"    journal-compact.py m_codigo_en_linea.py test-learning-update.sh "tira que abre la linea y cierra con otro largo: cuarentena" cierre-de-otro-largo
caso "valla a mitad de linea"  journal-compact.py m_valla_inicio.py test-learning-update.sh "valla sin pareja a mitad de una fila: sin cuarentena" valla-en-cualquier-sitio
caso "valla sin marcador lista" journal-compact.py m_valla_inicio.py test-learning-update.sh "valla dentro de un item: cuarentena" sin-marcadores-de-lista
caso "regla que es una valla"  journal-compact.py m_valla_inicio.py test-learning-update.sh "la regla misma abre una valla" regla-valla-pasa
caso "patch prefijo ambiguo"  journal-compact.py m_learning_patch.py test-learning-patch.sh "prefijo de las dos \(a mano\)" sin-guarda-ambiguous
caso "patch seccion por prefijo" journal-compact.py m_learning_patch.py test-learning-patch.sh "seccion: solo cambia esa linea de esa seccion" seccion-titulo-prefijo
caso "patch seccion sin limite"  journal-compact.py m_learning_patch.py test-learning-patch.sh "seccion: solo cambia esa linea de esa seccion" seccion-todo-el-fichero
caso "patch seccion vetada"      journal-compact.py m_learning_patch.py test-learning-patch.sh "a mano: seccion Quick Reference: cuarentena" seccion-sin-vetadas
caso "patch seccion con topic"   journal-compact.py m_learning_patch.py test-learning-patch.sh "a mano: seccion con topic: cuarentena" seccion-con-topic
caso "patch marcador emisor"     journal-emit.py    m_learning_patch.py test-learning-patch.sh "marcador: --seccion con <topic>" nuevo-marcador-emisor
caso "patch marcador compactador" journal-compact.py m_learning_patch.py test-learning-patch.sh "a mano: nuevo con <topic>: cuarentena" nuevo-marcador-compactador

echo
echo "Enlace Quick Reference -> regla y learnings-migracion.py (2.51.0, F7)"
L=m_learnings_migracion.py; S=test-learnings-migracion.sh
caso "add sin marca"           journal-compact.py $L $S "linea 3 del QR con la marca topic#N" add-sin-marca
caso "replay del add duplica"  journal-compact.py $L $S "replay del add: una sola linea" add-duplica
caso "numero repetido enlaza"  journal-compact.py $L $S "regla con numero repetido: marca el topic" repetido-numera
caso "update borra la marca"   journal-compact.py $L $S "texto nuevo . misma marca" update-borra-marca
caso "destino sin comprobar"   journal-compact.py $L $S "regla que no existe: cuarentena" sin-comprobar-destino
caso "valor sin validar"       journal-compact.py $L $S "compactador: valor malo a mano" compactador-sin-validar
caso "indice con la marca"     build-recall-index.py $L $S "el indice no lleva la marca" indice-con-marca
caso "recordatorio con marca"  rule-reinject-nudge.sh $L $S "el recordatorio no trae la marca" recordatorio-con-marca
caso "aviso cuenta bloqueadas" learnings-migracion.py $L $S "QR tras un comentario HTML: el aviso calla" aviso-cuenta-bloqueadas
caso "aviso no reescribibles"  learnings-migracion.py $L $S "no reescribible . marca rota bloqueada: el aviso calla" aviso-cuenta-no-reescribibles
caso "aviso rotas bloqueadas"  learnings-migracion.py $L $S "no reescribible . marca rota bloqueada: el aviso calla" aviso-cuenta-rotas-bloqueadas
caso "aplicar sin comprobar"   learnings-migracion.py $L $S "regla tras un bloque de codigo: exit 1" aplicar-sin-comprobar
caso "prefijo no unico"        learnings-migracion.py $L $S "y se aplican sin cuarentena" prefijo-no-unico
caso "candidato repetido"      learnings-migracion.py $L $S "el numero repetido no sale como topic#N" candidatos-con-repetidos
caso "decididas ignoradas"     learnings-migracion.py $L $S "decidir: el aviso calla" decididas-ignoradas
caso "migrar solo al agente"   session-start.sh $L $S "persona: la linea" aviso-solo-agente

echo
echo "Candidatos a pendiente decididos por el usuario (2.53.0; Hacerlo ahora 2.54.0)"
L=m_candidatos.py; S=test-checkpoint-audit.sh
caso "pendiente sin guardado"  checkpoint-audit.py $L $S "CA3: pendiente nacido en la sesion" sin-origen
caso "decision sin pregunta"   checkpoint-audit.py $L $S "CP1: decision tomada con 0 preguntas" sin-pregunta
caso "descartado no cierra"    checkpoint-audit.py $L $S "CD1: defecto con _descartado:" descartado-no-cierra
caso "hook sin candidatos"     checkpoint-audit.py $L $S "CP5: --solo-snippet" solo-snippet-sin-candidatos
caso "guard no pasa preguntas" checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "sin AskUserQuestion: reclama" guard-no-pasa
caso "sin resultado cuenta"    checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "un AskUserQuestion sin resultado" guard-sin-resultado-cuenta
caso "error ajeno cuenta"      checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "InputValidationError" guard-error-cuenta
caso "mide sin checkpoint"     checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "solo reimprime el snippet" guard-sin-checkpoint
caso "descartado sin candidato" checkpoint-audit.py $L $S "CB2: _descartado: sin candidato" descartado-sin-candidato
caso "ninguno sin descartado"  checkpoint-audit.py $L $S "CB5: ninguno . break . defecto descartado" ninguno-ignora-descartado
caso "hecho sin evidencia"     checkpoint-audit.py $L $S "CH2: hecho sin _verificado:" hecho-sin-evidencia
caso "hecho evidencia vacia"   checkpoint-audit.py $L $S "CH8: hecho con _verificado: vacio" hecho-evidencia-vacia
caso "cuenta modales"          checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "dos decisiones y un modal con dos preguntas" guard-cuenta-modales
caso "menos preguntas"         checkpoint-audit.py $L $S "CP6: 2 decisiones y 1 pregunta" menos-preguntas-que-decisiones
caso "pregunta sin ligar"      checkpoint-audit.py $L $S "CQ2: un encabezado citado que no llego" pregunta-sin-ligar
caso "pregunta repetida"       checkpoint-audit.py $L $S "CQ5: dos decisiones citan la misma pregunta" pregunta-repetida-pasa
caso "repetida por conjunto"   checkpoint-audit.py $L $S "CQ6: dos decisiones y dos preguntas con el mismo encabezado" repetida-por-conjunto
caso "guard solo este turno"   checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "re-checkpoint editado" guard-solo-este-turno
caso "guard turno sin ckpt"    checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "una pregunta de un turno que no es checkpoint" guard-turno-sin-checkpoint
caso "guard sin encabezados"   checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "una pregunta ajena a los candidatos" guard-sin-encabezados
caso "hecho sin pregunta"      checkpoint-audit.py $L $S "CH5: hecho sin ninguna pregunta" hecho-no-pregunta
caso "hecho no es decision"    checkpoint-audit.py $L $S "CH1: hecho con evidencia" hecho-no-es-decision
caso "peer no cuenta"          checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "SendMessage al supervisor y su respuesta" peer-no-cuenta
caso "peer sin respuesta"      checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "SendMessage sin respuesta" peer-sin-respuesta-cuenta
caso "peer respuesta anterior" checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "ANTERIOR al envio" peer-respuesta-anterior
caso "peer sin cola"           checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "la respuesta llega en cola" peer-sin-cola
caso "peer un numero"          checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "un SendMessage con dos candidatos numerados" peer-un-numero
caso "peer handback cuenta"    checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "un subagente con el nombre del supervisor" peer-handback-cuenta
caso "peer envio fallido"      checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "negado por permisos" peer-error-cuenta
caso "peer fallo sin is_error" checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "un SendMessage que fallo" peer-fallo-sin-is-error
caso "peer teammate cuenta"    checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "un teammate con el nombre del supervisor" peer-team-cuenta
caso "peer cualquier destino"  checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "el envio va a otra sesion" peer-cualquier-destino
caso "peer responde por nombre" checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "la respuesta viene de otra sesion" peer-responde-por-nombre
caso "peer sin ref"            checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "nombre .ref." peer-sin-ref
caso "peer sin marca"          checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "corre. .sin session_id." peer-sin-marca
caso "peer nombre sin dir"     checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "marca sin direccion" peer-nombre-sin-dir
caso "peer marca rota vale"    checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "address que no es texto" peer-marca-rota-vale
caso "peer marca null vale"    checkpoint-close-guard.sh $L test-checkpoint-close-guard.sh "address null" peer-marca-null-vale
caso "ficha sin PWD"            checkpoint-close-guard.sh m_guard_ficha.py test-checkpoint-close-guard.sh "ficha con PWD: bloquea" sin-pwd
caso "ficha PWD es el cwd"      checkpoint-close-guard.sh m_guard_ficha.py test-checkpoint-close-guard.sh "PWD tras un cd" pwd-es-cwd
caso "ficha sin pwd subshell"   checkpoint-close-guard.sh m_guard_ficha.py test-checkpoint-close-guard.sh "ficha con pwd en subshell" sin-dolar-pwd
caso "ficha sin sello"          checkpoint-close-guard.sh m_guard_ficha.py test-checkpoint-close-guard.sh "segundo checkpoint sin reimprimir" sin-sello
caso "ficha sin mtime"          checkpoint-close-guard.sh m_guard_ficha.py test-checkpoint-close-guard.sh "ficha sin cambios desde el checkpoint" sin-mtime
caso "ficha con placeholder"    checkpoint-close-guard.sh m_guard_ficha.py test-checkpoint-close-guard.sh "placeholder de Step 8: calla" con-placeholder
caso "ficha ausente calla"      checkpoint-close-guard.sh m_guard_ficha.py test-checkpoint-close-guard.sh "pide la ruta literal" calla-sin-ficha
caso "ficha ausente a mitad"    checkpoint-close-guard.sh m_guard_ficha.py test-checkpoint-close-guard.sh "checkpoint a la mitad" bloquea-a-mitad

# Filtro de ignoradas de checkpoint-commit.py (issue #11): cada pieza del arreglo con su aserto.
I=m_commit_ignoradas.py; C=test-checkpoint-commit.sh
caso "applied/ versionado aborta"  checkpoint-commit.py $I $C "commitea aunque applied/ tenga archivos versionados" sin-no-index
caso "no-index pierde versionado"  checkpoint-commit.py $I $C "un archivo versionado que casa con un patron sigue entrando" sin-add-n
caso "add -n sin esperar al lock"  checkpoint-commit.py $I $C "con index.lock ajeno: entra el versionado" sin-reintento

# F1a, scan-secrets.py: cada caso rompe una pieza que evita que un secreto quede sin mirar.
SC=m_scan_secrets_cache.py; SCT=test-scan-secrets-cache.sh
caso "scan: sin literal ghr"      scan-secrets.py $SC $SCT "literal necesario: GitHub token" sin-literal-ghr
caso "scan: sin literal slack"    scan-secrets.py $SC $SCT "literal necesario: Slack token" sin-literal-slack
caso "scan: sin raros unicode"    scan-secrets.py $SC $SCT "los caracteres que IGNORECASE empareja con ASCII" sin-raros-unicode
caso "scan: patron sin literal"   scan-secrets.py $SC $SCT "la copia con el patron nuevo" patron-sin-literal-no-apaga
caso "scan: clave sin ctime"      scan-secrets.py $SC $SCT "la edicion con mtime restaurado se ve" sin-ctime
caso "scan: cachea lo reciente"   scan-secrets.py $SC $SCT "reciente.md NO esta en la cache" sin-reciente
caso "scan: firma sin codigo"     scan-secrets.py $SC $SCT "script con un patron mas" firma-sin-codigo
caso "scan: cache otra version"   scan-secrets.py $SC $SCT "firma de otra version: se ignora" cache-otra-version
caso "scan: cache otra memoria"   scan-secrets.py $SC $SCT "memoria distinta: se ignora" cache-otra-memoria
caso "scan: cachea hallazgos"     scan-secrets.py $SC $SCT "NUNCA guarda el archivo con hallazgo" cachea-hallazgos
caso "scan: interruptor ignorado" scan-secrets.py $SC $SCT "=off, =no y =false tambien la apagan" interruptor-ignorado
caso "scan: estado sin HOME"     scan-secrets.py $SC $SCT "con expanduser distinto de HOME" estado-sin-home
# F2a, rule-reinject-count.sh y rule-reinject-nudge.sh: session_id sin python y carpeta sin sed.
RF=m_reinject_f2a.py; RT=test-rule-reinject.sh
caso "reinject: count sin ancla"   rule-reinject-count.sh $RF $RT "anidado antes: cuenta en sesG por la caida al python" sin-ancla
caso "reinject: count sin caida"   rule-reinject-count.sh $RF $RT "5a tool call, intervalo 5: SI entrega" sin-caida
caso "reinject: count enc bash"    rule-reinject-count.sh $RF $RT "ruta con acentos, LC_ALL=en_US.UTF-8: carpeta = sed de ese locale" enc-siempre-bash
caso "reinject: count id crudo"    rule-reinject-count.sh $RF $RT "id raro: normalizado como antes" safe-crudo
caso "reinject: nudge sin caida"   rule-reinject-nudge.sh $RF $RT "5a tool call, intervalo 5: SI entrega" sin-caida
caso "reinject: nudge sin ancla"   rule-reinject-nudge.sh $RF $RT "nudge con anidado antes: entrega a la sesion de verdad" sin-ancla
# F2b, drift-gate.sh: el conjunto que sella el compactador, huellas sin python, un solo stat.
DF=m_drift_gate_f2b.py; DT=test-drift-nudge.sh
caso "drift: glob viejo"        drift-gate.sh $DF $DT "con archivos que no son indices: tampoco llama" glob-viejo
caso "drift: sin conteo"        drift-gate.sh $DF $DT "indice sellado borrado: avisa" sin-conteo
caso "drift: sin pertenencia"   drift-gate.sh $DF $DT "un indice borrado y otro nuevo, mismo conteo: mira" sin-pertenencia
caso "drift: sin mtime"         drift-gate.sh $DF $DT "y una escritura a mano en un indice SI avisa" sin-mtime
caso "drift: mtime estricto"    drift-gate.sh $DF $DT "mtime igual al del sello: mira, comparacion mayor o igual" mtime-estricto
caso "drift: acepta basura"     drift-gate.sh $DF $DT "huellas con una linea basura: avisa ILEGIBLE" acepta-basura
caso "drift: sin cierre"        drift-gate.sh $DF $DT "huellas sin la llave de cierre: mira" sin-cierre
caso "drift: hash cualquiera"   drift-gate.sh $DF $DT "huella que no es sha256: mira" hash-cualquiera
caso "drift: arreglo crudo"     drift-gate.sh $DF $DT "la compuerta se puede sourcear bajo set -u, con y sin indices" arreglo-crudo
# F2c, build-recall-index.py: cache incremental.
RC=m_recall_cache_f2c.py; RCT=test-recall-cache.sh
caso "recall: sin ctime"         build-recall-index.py $RC $RCT "ficha y topic editados en sitio: igual" sin-ctime
caso "recall: ficha sin clave"   build-recall-index.py $RC $RCT "y el texto nuevo de la ficha llega al indice" ficha-sin-clave
caso "recall: topic sin clave"   build-recall-index.py $RC $RCT "topic con regla agregada: igual" topic-sin-clave
caso "recall: memo sin regla"    build-recall-index.py $RC $RCT "segunda pasada .cache llena.: igual" memo-sin-regla
caso "recall: firma sin codigo"  build-recall-index.py $RC $RCT "codigo cambiado .learning_marks.py.: la cache no se usa" firma-sin-codigo
caso "recall: sin memoria"       build-recall-index.py $RC $RCT "otra memoria con el mismo indice: la cache no se usa" sin-memoria
caso "recall: sin interruptor"   build-recall-index.py $RC $RCT "THREET_RECALL_CACHE=0: la cache no se usa" sin-interruptor
caso "recall: guarda recientes"  build-recall-index.py $RC $RCT "la ficha recien tocada no entra en la cache" guarda-recientes
# F2d, deduplicacion de recall por sesion (apagada por defecto).
DD=m_recall_dedup_f2d.py; DDT=test-recall-dedup.sh
caso "dedup: ventana mas uno"    recall_rank.py $DD $DDT "turno 21: las del turno 1 vuelven a salir" ventana-mas-uno
caso "dedup: sin filtro"         recall_rank.py $DD $DDT "el mismo prompt otra vez: no sale nada, ni la cabecera" sin-filtro
caso "dedup: con reposicion"     recall_rank.py $DD $DDT "el mismo prompt otra vez: no sale nada, ni la cabecera" con-reposicion
# Sin caso para el `case 1|2)` de recall.sh: recall_rank.py vuelve a exigir RECALL_DEDUP=1|2, asi que
# romper una sola de las dos guardas no cambia la salida (medido: la mutacion no cae). Es a proposito.
caso "dedup: sin sesion"         recall-dedup.sh $DD $DDT "sesion C ve sus 4 aunque B ya las vio" sin-sesion
caso "dedup: limpia todo"        recall-dedup.sh $DD $DDT "y deja los recientes de otras sesiones" limpia-todo
caso "dedup: sin reinicio inicio" session-start.sh $DD $DDT "SessionStart borra el estado de su sesion" sin-reinicio-inicio
caso "dedup: sin reinicio compact" pre-compact.sh $DD $DDT "PreCompact borra el estado" sin-reinicio-compact
# Pie corto y numero de unidades del recall (2.137.0, apagados por defecto).
RO=m_recall_opciones.py; ROT=test-recall-opciones.sh
caso "recall: pie corto ignorado" recall_rank.py $RO $ROT "corto: ningun renglon con el ancla" pie-ignorado
caso "recall: pie corto siempre"  recall_rank.py $RO $ROT "corto sin reglas: sin pie" pie-siempre
caso "recall: k ignorado"         recall_rank.py $RO $ROT "K=2: salen las 2 primeras" k-ignorado
caso "recall: k ignorado, dedup"  recall_rank.py $RO $ROT "K=2 con dedup: salen las 2 primeras" k-ignorado-dedup
caso "recall: k sin validar"      recall_rank.py $RO $ROT "K=0: igual que apagada" k-sin-validar
caso "recall: pie sin pasar"      recall.sh $RO $ROT "corto: ningun renglon con el ancla" pie-sin-pasar
caso "recall: k sin pasar"        recall.sh $RO $ROT "K=2: salen las 2 primeras" k-sin-pasar
# F2e, learnings-migracion.py --aviso sin senales().
caso "migracion: aviso calcula"   learnings-migracion.py m_migracion_f2e.py test-learnings-migracion.sh "--aviso: no llama a senales" aviso-calcula
caso "migracion: estado sin senales" learnings-migracion.py m_migracion_f2e.py test-learnings-migracion.sh "--estado: si la llama, una vez" estado-sin-senales
# F2f, check-index-registration.sh sin jq fuera de memory/.
caso "index-reg: sin filtro"  check-index-registration.sh m_index_reg_f2f.py test-check-index-registration.sh "fuera de memory/: no lanza jq" sin-filtro
caso "index-reg: sin escape"  check-index-registration.sh m_index_reg_f2f.py test-check-index-registration.sh "ruta con la m de memory escapada en el JSON: avisa igual que antes" sin-escape
# Sub-indices de _learnings.md (plan-learnings-subindices).
SX=m_subindices.py; SXT=test-learnings-subindices.sh
caso "subidx: qr nunca partido"     learnings_layout.py    $SX $SXT "la tercera corregida en quick-reference.md" qr-nunca-partido
caso "subidx: topics nunca partido" learnings_layout.py    $SX $SXT "la fila nueva de beta entro en topics.md" topics-nunca-partido
caso "subidx: fila en la entrada"   journal-compact.py     $SX $SXT "la fila nueva de beta entro en topics.md" fila-en-la-entrada
caso "subidx: supersedes viejo"     journal-compact.py     $SX $SXT "p-da4b39dde0: el supersedes no borra la linea de al lado" supersedes-indice-viejo
caso "subidx: protegidos sin sub"   journal-compact.py     $SX $SXT "una escritura a mano en un sub-indice la ve --check-drift" protegidos-sin-sub
caso "subidx: guard sin sub"        journal-guard.sh       $SX $SXT "journal-guard niega escribir a mano quick-reference.md" guard-sin-sub
caso "subidx: partir sin punteros"  partir-learnings.py    $SX $SXT "la entrada apunta a los dos sub-indices" partir-sin-punteros
caso "subidx: juntar duplica"       partir-learnings.py    $SX $SXT "Primera viva no se duplica" juntar-duplica
caso "subidx: juntar filas duplica" partir-learnings.py    $SX $SXT "alfa sigue una sola vez" juntar-filas-duplica
caso "subidx: reglas hasta related" session-start.sh       $SX $SXT "REGLAS CRITICAS no cuenta las vinetas de una seccion suelta" reglas-hasta-related
caso "subidx: puente ignora partida" update-puente.py   $SX test-update-puente.sh "con --partida: imprime ACTUALIZADO-PARTIDA" puente-ignora-partida
caso "subidx: arranque sin partida" session-start.sh   $SX test-update-puente.sh "arranque, memoria partida: avisa" arranque-sin-partida

# 2.130.0 (#96): repair-dualwrite se salta las tablas auxiliares del mensual (seccion 11).
caso "aux: sin separador"        repair-dualwrite.py m_dualwrite_aux.py test-monthly-rows.sh "una tabla sin separador no se toma por auxiliar" aux-sin-separador
caso "aux: umbral de cabecera"   repair-dualwrite.py m_dualwrite_aux.py test-monthly-rows.sh "solo la fila corta de pendientes es GRAVE" aux-umbral
caso "aux: unaligned las lee"    repair-dualwrite.py m_dualwrite_aux.py test-monthly-rows.sh "solo la fila corta de pendientes es GRAVE" aux-unaligned-las-lee
caso "aux: pipes las lee"        repair-dualwrite.py m_dualwrite_aux.py test-monthly-rows.sh "la fila auxiliar con | crudo no va a unrepairable" aux-pipes-las-lee

# 2.132.0 (F6, H5): aviso TRIAGE al arrancar sesion.
TA=m_triage_aviso.py; TAT=test-triage-aviso.sh
caso "triage: 14 dias avisa"       triage-aviso.py $TA $TAT "14 dias: calla" dias-incluye-14
caso "triage: 10 no basta"         triage-aviso.py $TA $TAT "10 sin tocar y 15 dias: avisa" min-estricto
caso "triage: 30 justos cuentan"   triage-aviso.py $TA $TAT "solo cuentan el de 31 dias" treinta-justos
caso "triage: sin una al dia"      triage-aviso.py $TA $TAT "el mismo dia, otra vez: calla" sin-una-al-dia
caso "triage: marca sin --marcar"  triage-aviso.py $TA $TAT "sin --marcar no gasta el dia" marca-sin-flag
caso "triage: estado ignorado"     triage-aviso.py $TA $TAT "con estado de hace 3 dias: calla" estado-ignorado
caso "triage: sin inicio"          triage-aviso.py $TA $TAT "y apunta el inicio" sin-inicio
caso "triage: compact gasta"       session-start.sh $TA $TAT "compact: no hay linea" arranque-sin-persona

# 2.145.0: fecha para lo que /triage-3t deja abierto, y caducar solo lo que se nombra.
FP=m_fechas_pendientes.py; FPT=test-fechas-pendientes.sh
caso "fechas: dia ya cargado"         fechas-pendientes.py $FP $FPT "el mas viejo, el primer dia vacio" carga-ignora-memoria
caso "fechas: suma el lote"           fechas-pendientes.py $FP $FPT "con carga igual, uno por dia" carga-ignora-lote
caso "fechas: respeta la fecha viva"  fechas-pendientes.py $FP $FPT "_revisar futuro: se queda" pisa-la-fecha-viva
caso "fechas: hoy no es fecha"        fechas-pendientes.py $FP $FPT "fecha de hoy: recibe otra" hoy-cuenta-como-fecha
caso "fechas: bloqueado a hoy+5"      fechas-pendientes.py $FP $FPT "es sabado, pasa al lunes" bloqueado-al-reparto
caso "fechas: cerca con tope"         fechas-pendientes.py $FP $FPT "--cerca: al dia siguiente con sitio" cerca-sin-tope
caso "fechas: fija avisa"             fechas-pendientes.py $FP $FPT "--fija avisa de la carga" fija-sin-aviso
caso "fechas: no se cuenta a si"      fechas-pendientes.py $FP $FPT "el que ya estaba ese dia no se cuenta" se-cuenta-a-si-mismo
caso "fechas: rango lleno"            fechas-pendientes.py $FP $FPT "rango lleno: sigue adelante" rango-lleno-se-queda
caso "fechas: evitar festivo"         fechas-pendientes.py $FP $FPT "--evitar salta el dia" sin-evitar
caso "fechas: fin de semana"          fechas-pendientes.py $FP $FPT "es sabado, pasa al lunes" con-sabados
caso "fechas: comprobar sale 1"       fechas-pendientes.py $FP $FPT "sale 1" comprobar-siempre-0
caso "fechas: prioridad nueva"         fechas-pendientes.py $FP $FPT "el que sube a Alta va al rango de Alta" prioridad-ignorada
caso "expire: --apply sin --ids"    expire-pendientes.py $FP test-expire-reopen.sh "la vencida sigue abierta" apply-sin-ids
caso "expire: --ids no filtra"      expire-pendientes.py $FP test-expire-reopen.sh "una vencida que no se nombra sigue" ids-no-filtra

# F1a, compactador rapido: filas por id, _colkey con cache y primer bloque calculado una vez.
caso "solo: prefijo de linea"   journal-compact.py      m_compact_rapido.py  test-monthly-rows-solo.sh   "monthly_rows.solo=pid. = filas de la referencia" solo-solo-prefijo
caso "solo: exige _id: pid"     journal-compact.py      m_compact_rapido.py  test-monthly-rows-solo.sh   "monthly_rows.solo=pid. = filas de la referencia" solo-exige-forma
caso "find con otro id"         journal-compact.py      m_compact_rapido.py  test-monthly-rows-solo.sh   "find_monthly_row = referencia" find-solo-otro-id
caso "cita con otro id"         journal-compact.py      m_compact_rapido.py  test-monthly-rows-solo.sh   "fila_mensual_que_cita = referencia" cita-solo-otro-id
caso "colkey conserva marcas"   journal-compact.py      m_compact_rapido.py  test-monthly-rows-solo.sh   "_colkey = original para cada caracter" colkey-conserva-marcas
caso "colkey cache por largo"   journal-compact.py      m_compact_rapido.py  test-monthly-rows-solo.sh   "_colkey = original" colkey-cache-por-largo
caso "primer bloque: <= i"      journal-compact.py      m_compact_rapido.py  test-regla-reescribible.sh  "regla_reescribible = referencia" primer-bloque-igual
caso "primer bloque: el ultimo" journal-compact.py      m_compact_rapido.py  test-regla-reescribible.sh  "primer_bloque_abierto" primer-bloque-ultimo
caso "migracion: bloque en 0"   learnings-migracion.py  m_compact_rapido.py  test-regla-reescribible.sh  "stdout, stderr, rc y arbol" migracion-bloque-cero
caso "migracion: bloque seccion" learnings-migracion.py m_compact_rapido.py  test-regla-reescribible.sh  "stdout, stderr, rc y arbol" migracion-bloque-de-seccion

echo
echo "run-tests.sh (p-46153b135b): una suite que sale 0 sin su linea de resumen es FALLA"
# El aserto esperado de sin-resumen-no-exigido es "exit 0 a mitad", no el del trap: en bash 5
# (ubuntu, Git Bash) la suite del trap sale rc=2 y da FALLA con o sin mutacion (CI 37006005796).
caso_tools "rc=0 sin resumen pasa"  run-tests.sh m_run_tests.py test-run-tests.sh "la que sale con exit 0 a mitad" sin-resumen-no-exigido
caso_tools "resumen en cualquier linea" run-tests.sh m_run_tests.py test-run-tests.sh "un resumen a mitad no la salva" resumen-cualquiera
caso_tools "skip=N no es verde" run-tests.sh m_run_tests.py test-run-tests.sh "un skip=N>0 es salto parcial" skip-n-ignorado
caso_tools "salto sin resumen verde" run-tests.sh m_run_tests.py test-run-tests.sh "FALLA, no salto: «RESULT pass=1 fail=1 skip=2»" parcial-sin-resumen
caso_tools "saltados con cola" run-tests.sh m_run_tests.py test-run-tests.sh "FALLA, no salto: «RESULTADO: 5 ok, 0 fallas, 2 saltados, 1 fallas»" saltados-con-cola
caso_tools "skip=N a cero" run-tests.sh m_run_tests.py test-run-tests.sh "un skip=N>0 es salto parcial: «pass=1 fail=0 skip=2»" skip-a-cero
caso_tools "dos cuentas de saltos" run-tests.sh m_run_tests.py test-run-tests.sh "FALLA, no salto: «RESULT pass=1 fail=0 skip=2, 3 saltados»" dos-cuentas
caso_tools "resumen por prefijo" run-tests.sh m_run_tests.py test-run-tests.sh "FALLA con «TODO VERDE de la seccion 3»" resumen-prefijo
caso_tools "sin bash -n previo" run-tests.sh m_run_tests.py test-run-tests.sh "y lo dice: bash -n" sin-bash-n
caso_tools "sin candado"           run-tests.sh m_run_tests.py test-run-tests.sh "una tras otra" sin-candado
caso_tools "candado muerto bloquea" run-tests.sh m_run_tests.py test-run-tests.sh "con el candado de un pid muerto" muerto-bloquea
caso_tools "--una toma el candado" run-tests.sh m_run_tests.py test-run-tests.sh "--una no toma el candado" una-con-candado
caso_tools "no suelta el candado"  run-tests.sh m_run_tests.py test-run-tests.sh "y suelta el candado al terminar" no-suelta
caso_tools "candado sin quitar"     run-tests.sh m_run_tests.py test-run-tests.sh "no se puede quitar no deja un bucle" quita-sin-comprobar
caso_tools "pid ajeno por muerto"  run-tests.sh m_run_tests.py test-run-tests.sh "de otro usuario se respeta" permiso-es-muerto
caso_tools "quita sin releer el pid" run-tests.sh m_run_tests.py test-run-tests.sh "ninguna quito el candado de otra" sin-releer
caso_tools "candado en TMPDIR"     run-tests.sh m_run_tests.py test-run-tests.sh "el candado no depende de TMPDIR" candado-en-tmpdir
caso_tools "candado no creable cuelga" run-tests.sh m_run_tests.py test-run-tests.sh "un candado que no se puede crear no cuelga" no-crea-espera
caso_tools "sin candado corre igual" run-tests.sh m_run_tests.py test-run-tests.sh "y no corre la suite sin candado" no-crea-corre
caso_tools "pid 0 por vivo"        run-tests.sh m_run_tests.py test-run-tests.sh "un candado con pid 0 cuenta como abandonado" pid-cero-vivo
caso_tools "pid reusado espera"     run-tests.sh m_run_tests.py test-run-tests.sh "con el pid reusado, quita el candado y corre su suite" sin-comparar-hora
caso_tools "roba al dueno vivo"     run-tests.sh m_run_tests.py test-run-tests.sh "un pid vivo con su misma hora de arranque es el dueno" hora-siempre-distinta
caso_tools "sin hora es reusado"    run-tests.sh m_run_tests.py test-run-tests.sh "un candado sin hora de arranque" sin-hora-es-reusado
caso_tools "hora en el TZ del lector" run-tests.sh m_run_tests.py test-run-tests.sh "un lector con otro TZ que el dueno no le roba el candado" hora-con-tz-local
caso_tools "no guarda la hora"      run-tests.sh m_run_tests.py test-run-tests.sh "la corrida que toma el candado guarda su hora" sin-escribir-hora
caso_tools "sin --con-candado"     run-tests.sh m_run_tests.py test-run-tests.sh "los tres mutation-check corren su cuerpo" sin-con-candado
# p-d4a09292da: dueno y lector en espacios de pids distintos. Sin un espacio de pids creable (macOS,
# Windows, Linux sin unshare ni bwrap), o fuera del espacio raiz para los que miran desde el
# anfitrion, la seccion imprime SKIP con su aserto.
caso_tools "ns: pid de otro espacio"  run-tests.sh m_run_tests.py test-run-tests.sh "desde otro espacio de pids no se roba el candado" ns-ignorado
caso_tools "ns: sandbox roba"         run-tests.sh m_run_tests.py test-run-tests.sh "desde otro espacio de pids no se roba el candado" ns-sin-raiz-muerto
caso_tools "ns: sin ns como antes"    run-tests.sh m_run_tests.py test-run-tests.sh "desde un sandbox no se roba el candado sin ns" sin-ns-como-antes
caso_tools "ns: dueno viejo anidado"  run-tests.sh m_run_tests.py test-run-tests.sh "el candado sin ns de un dueno vivo dentro de un sandbox se respeta" anidado-viejo-ignorado
caso_tools "ns: muerto bloquea"       run-tests.sh m_run_tests.py test-run-tests.sh "el candado de un dueno muerto de otro espacio de pids no bloquea" ns-muerto-espera
caso_tools "ns: no lo guarda"         run-tests.sh m_run_tests.py test-run-tests.sh "la corrida que toma el candado guarda su espacio de pids" ns-sin-escribir
caso_tools "ns: sin /proc propio"      run-tests.sh m_run_tests.py test-run-tests.sh "un dueno vivo en un sandbox con el /proc del anfitrion se respeta" ns-compara-hora
caso_tools "ns: latido no limpia"      run-tests.sh m_run_tests.py test-run-tests.sh "un dueno muerto con kill -9: su latido quita el candado" latido-no-limpia
caso_tools "ns: sin aviso a mano"     run-tests.sh m_run_tests.py test-run-tests.sh "y dice como quitarlo a mano" sin-aviso-a-mano
caso_tools "ns: suelta sin ns"        run-tests.sh m_run_tests.py test-run-tests.sh "al morir esperando, no borra el candado ajeno" suelta-sin-ns
caso_tools "ns: sin latido"           run-tests.sh m_run_tests.py test-run-tests.sh "y su latido" sin-latido
# p-63114252e4: los turnos de la cola llevan su espacio de pids.
caso_tools "turno ns: no lo guarda" run-tests.sh m_run_tests.py test-run-tests.sh "la corrida que espera guarda su espacio de pids en su turno" turno-ns-sin-escribir
caso_tools "turno ns: ignorado" run-tests.sh m_run_tests.py test-run-tests.sh "desde un sandbox, el turno vivo de una corrida del anfitrion sigue en la cola" turno-ns-ignorado
caso_tools "turno ns: el del candado" run-tests.sh m_run_tests.py test-run-tests.sh "el turno vivo de una corrida de un sandbox sigue en la cola del anfitrion" turno-ns-del-candado
caso_tools "turno ns: muerto frena" run-tests.sh m_run_tests.py test-run-tests.sh "el turno de una corrida muerta de un sandbox no frena al anfitrion" turno-ns-muerto-espera
caso_tools "turno ns: compara hora" run-tests.sh m_run_tests.py test-run-tests.sh "y el de un sandbox con el /proc del anfitrion" turno-ns-compara-hora
caso_tools "turno ns: vuelve vacio" run-tests.sh m_run_tests.py test-run-tests.sh "un turno borrado vuelve con su espacio de pids y su hora" turno-vuelve-vacio
# 2026-10-28: la cola de turnos por orden de llegada y los avisos de quien espera.
caso_tools "cola: sin cola"         run-tests.sh m_run_tests.py test-run-tests.sh "quien llego despues no toma el candado libre" sin-cola
caso_tools "cola: muerto frena"     run-tests.sh m_run_tests.py test-run-tests.sh "el turno de una corrida muerta no frena la cola" turno-muerto-vivo
caso_tools "cola: reusado frena"    run-tests.sh m_run_tests.py test-run-tests.sh "un turno con el pid reusado no frena la cola" turno-reusado-vivo
caso_tools "cola: vivo borrado"     run-tests.sh m_run_tests.py test-run-tests.sh "un turno vivo con su hora no se borra" turno-vivo-borrado
caso_tools "cola: sin paciencia"    run-tests.sh m_run_tests.py test-run-tests.sh "un turno vivo que no toma el candado libre no frena" sin-paciencia
caso_tools "cola: libre sin ceder"  run-tests.sh m_run_tests.py test-run-tests.sh "y dice que salta su turno" libre-sin-ceder
caso_tools "cola: salta a todos"    run-tests.sh m_run_tests.py test-run-tests.sh "con el primero parado, las de detras siguen en orden" salta-todos
caso_tools "cola: turno al tomar"   run-tests.sh m_run_tests.py test-run-tests.sh "el turno sale de la cola al tomar el candado" turno-no-sale-al-tomar
caso_tools "cola: turno al morir"   run-tests.sh m_run_tests.py test-run-tests.sh "matar a quien espera en la cola saca su turno" turno-no-sale-al-morir
caso_tools "cola: sin turno sale"   run-tests.sh m_run_tests.py test-run-tests.sh "y corre su suite sin turno" sin-turno-sale
caso_tools "cola: crea con -p"      run-tests.sh m_run_tests.py test-run-tests.sh "y no corre la suite sin candado" cola-con-p
caso_tools "cola: sin aviso perdido" run-tests.sh m_run_tests.py test-run-tests.sh "quien espera dice que perdio el turno" sin-aviso-perdido
caso_tools "cola: perdido siempre"  run-tests.sh m_run_tests.py test-run-tests.sh "ninguna de la cola dice que perdio el turno" perdido-siempre
caso_tools "cola: sin aviso cada N" run-tests.sh m_run_tests.py test-run-tests.sh "y cada AVISO segundos dice cuanto lleva" sin-aviso-periodico
# p-4be2b6ea23: mutation-check.sh lanzado solo toma el mismo candado.
caso_tools "mutation-check sin candado" mutation-check.sh m_mutation_check.py test-run-tests.sh "tres mutation-check sueltos y una corrida completa" sin-candado MUTATION_CHECK
caso_tools "se espera a si mismo"  mutation-check.sh m_mutation_check.py test-run-tests.sh "dentro de una corrida completa no se espera a si mismo" siempre-pide MUTATION_CHECK
caso_tools "dueno sin mirar el pid" mutation-check.sh m_mutation_check.py test-run-tests.sh "una variable heredada que no casa con el candado no lo salta" solo-la-variable MUTATION_CHECK
caso_tools "dueno muerto vale"     mutation-check.sh m_mutation_check.py test-run-tests.sh "un dueno heredado que ya murio no vale: quita el abandonado" dueno-muerto-vale MUTATION_CHECK
caso_tools "falsificado con pid ajeno" mutation-check.sh m_mutation_check.py test-run-tests.sh "un candado falsificado con un pid vivo ajeno como dueno no lo salta" dueno-muerto-vale MUTATION_CHECK
caso_tools "cualquiera es antecesor" mutation-check.sh m_mutation_check.py test-run-tests.sh "un candado falsificado con un pid vivo ajeno como dueno no lo salta" ascendencia-cualquiera MUTATION_CHECK
# p-984862c40d: un SKIP no tapa un FALLA del mismo aserto, en caso() y en caso_tools().
caso_tools "SKIP tapa FALLA en caso" mutation-check.sh m_mutation_check.py test-mutation-filtro.sh "caso: SKIP y FALLA del mismo aserto" skip-tapa-falla-caso MUTATION_CHECK
caso_tools "SKIP tapa FALLA en tools" mutation-check.sh m_mutation_check.py test-mutation-filtro.sh "caso_tools: SKIP y FALLA del mismo aserto" skip-tapa-falla-tools MUTATION_CHECK
caso_tools "se relanza sin fin"    mutation-check.sh m_mutation_check.py test-run-tests.sh "un relanzado que no ve el candado no se relanza sin fin" relanza-sin-fin MUTATION_CHECK
# p-3a58571ac9: MUT_SOLO filtra por etiqueta.
# 2026-12-22: el corte al caer el aserto y el reparto entre maquinas.
caso_tools "no corta al caer"      corta-al-caer.py m_corta.py test-mutation-filtro.sh "corta: no corre lo que sigue al aserto" no-corta CORTA
caso_tools "corta con otro aserto" corta-al-caer.py m_corta.py test-mutation-filtro.sh "corta: otro FALLA no la para" corta-con-cualquiera CORTA
caso_tools "corta y da rc 0"       corta-al-caer.py m_corta.py test-mutation-filtro.sh "corta: sale 1 al cortar" corta-rc-cero CORTA
caso_tools "TEST_JOBS pierde fallos" run-tests.sh m_run_tests.py test-run-tests.sh "TEST_JOBS: y el rc es 1" par-pierde-fallos
caso_tools "recorte creido al no caer" mutation-check.sh m_mutation_check.py test-mutation-filtro.sh "recorte: si no cae en la copia, decide la suite entera" recorte-decide MUTATION_CHECK
caso_tools "recorte sin control"   recorta-suite.py m_recorta.py test-mutation-filtro.sh "recorte: una seccion que sola no sale verde no vale" sin-control RECORTADOR
caso_tools "parte ignorada"        mutation-check.sh m_mutation_check.py test-mutation-filtro.sh "MUT_PARTE: cada caso corre en una sola parte" parte-ignorada MUTATION_CHECK
caso_tools "MUT_SOLO no filtra"    mutation-check.sh m_mutation_check.py test-mutation-filtro.sh "MUT_SOLO: un caso que no casa no corre" solo-no-filtra MUTATION_CHECK

echo
# En una tanda no: otra tanda puede tener los casos que casan; lo decide el agregador de arriba.
if [ "$TOTAL" -eq 0 ] && [ -n "${MUT_SOLO:-}" ] && [ -z "${MUT_SHARD:-}" ]; then
  echo "MUT_SOLO NO CASA CON NINGUN CASO: «${MUT_SOLO}»"; exit 1
fi
# Una tanda del agregador puede quedar vacia; una corrida suelta (o una parte en serie), no.
if [ "$TOTAL" -eq 0 ] && [ -z "${MUT_TANDA:-}" ]; then echo "NINGUN CASO QUE CORRER"; exit 1; fi
if [ "$PEND" -eq 0 ]; then echo "LAS EVALUABLES DISCRIMINAN (de $TOTAL)"; else echo "SIN ACLARAR: $PEND de $TOTAL"; fi
exit $(( PEND > 0 ))
