#!/bin/bash
# Prueba del «tomado por» (2.88.0, C1 de plans/plan-tomado-por): bin/tomado-por.sh + bin/tomados.py.
#
# Los casos 3, 7, 12 y 13 son los choques y relevos medidos el 2026-12-05 (395 sesiones de esta
# maquina), reconstruidos como secuencias de eventos de hook en el orden en que pasaron. Ids,
# nombres de ventana y rutas son inventados: el repo es publico. Lo que reproduce cada uno:
# - 3 (daño): B tomo el pendiente (update) y A llego despues por su snippet. A recibe el aviso de
#   llegada; B, en su siguiente herramienta, «te lo tomaron» (B fue la que luego borro).
# - 7: dos `pendiente.update` sobre el mismo id con segundos de diferencia; el primer update de B
#   fallo y ese no marca. Avisadas las dos.
# - 12: las dos lo recibieron por prompt; B estuvo 3 h quieta con el pane abierto (vida por pid).
# - 13 (relevo): B lo resolvio y no cerro; A lo recibe 16 h despues con el pane de B abierto ->
#   aviso cierto. Si B no tiene archivo de pid y lleva >2 h quieta, no cuenta como viva.
# Y ademas: 8 procesos a la vez, falla abierto, lo que no marca, sesion muerta y session.add.
set -u
BIN="$(cd "$(dirname "$0")" && pwd)"
T=$(mktemp -d)
# El pid vivo va FUERA de la tabla de trabajos de esta shell: con `sleep 600 &` el bash 3.2 de macOS
# imprimia «Terminated: 15 sleep 600» al matarlo en el trap de salida, DESPUES de RESULTADO, y
# run-tests lo leia como «sin linea de resumen» (platforms en main tras 2.88.0, 2.105.0).
VIVO=$(sh -c 'sleep 600 >/dev/null 2>&1 & echo $!')
trap 'kill $VIVO 2>/dev/null; rm -rf "$T"' EXIT
sh -c 'exit 0' & MUERTO=$!; wait $MUERTO 2>/dev/null
pass=0; fail=0
# En Windows Python escribe CRLF y `$(…)` deja el `\r` pegado (2.83.0, test-tarea-principal). Los
# ayudantes de esta prueba comparan lo que imprime python3, asi que aqui python3 sale sin `\r`. El
# hook no pasa por esta funcion: corre en su propio bash con el python3 real.
python3() { command python3 "$@" | tr -d '\r'; return "${PIPESTATUS[0]}"; }
chk() { if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "  ok  $1"; else fail=$((fail+1)); echo "  FALLA $1: esperaba '$2', salio '$3'"; fi; }
# chk_pid: aserto que necesita la vida por pid. En Windows tomados.py no la mira (os.kill(pid, 0)
# alli no sirve para mirar) y usa solo la actividad: el aserto se SALTA y se cuenta, no se da por bueno.
skip=0
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) WIN=1 ;; *) WIN=0 ;; esac
chk_pid() { if [ "$WIN" = 1 ]; then skip=$((skip+1)); echo "  SKIP $1 (Windows: sin vida por pid)"; else chk "$@"; fi; }
tiene() { case "$2" in *"$3"*) echo si ;; *) echo no ;; esac; }

export HOME="$T/home"
P="$T/proyecto"
ENC=$(echo "$P" | sed 's/[^A-Za-z0-9]/-/g')
MARCAS="$HOME/.claude/projects/$ENC/.tomados.json"
armar() {
  rm -rf "$HOME" "$P"; mkdir -p "$P/memory" "$HOME/.claude/sessions" "$HOME/.claude/projects/$ENC"
  printf '# Pendientes\n' > "$P/memory/_pendientes.md"
}
# pid SESION PID NOMBRE: el archivo de Claude Code que dice que la sesion esta abierta en ese pid.
pid() { printf '{"pid":%s,"sessionId":"%s","name":"%s"}' "$2" "$1" "$3" > "$HOME/.claude/sessions/$2$RANDOM.json"; }
# tx SESION [SEGUNDOS_DE_ANTIGUEDAD]: su transcript, con esa antiguedad de mtime.
tx() { local f="$T/tx-$1.jsonl"; echo '{}' > "$f"; [ -n "${2:-}" ] && python3 -c "import os,sys,time;t=time.time()-int(sys.argv[2]);os.utime(sys.argv[1],(t,t))" "$f" "$2"; echo "$f"; }
AHORA=$(python3 -c 'import time;print(int(time.time()))')
# corre SESION SEGUNDOS JSON_EXTRA: un evento del hook a la hora AHORA+SEGUNDOS.
corre() {
  local js
  js=$(python3 -c "
import json,sys
d=json.loads(sys.argv[3]); d.update(session_id=sys.argv[1], cwd=sys.argv[2], transcript_path=sys.argv[4])
print(json.dumps(d))" "$1" "$P" "$3" "$T/tx-$1.jsonl")
  printf '%s' "$js" | THREET_TOMADOS_AHORA=$((AHORA + $2)) CLAUDE_PROJECT_DIR="$P" bash "$BIN/tomado-por.sh"
}
# El texto va por stdin, no como argumento: Git Bash convierte un argumento que empieza por «/» en una
# ruta de Windows antes de pasarlo a python3, y «/checkpoint-3t» no llegaba como tal (platforms en main
# tras 2.88.0, 2.105.0). Un prompt real llega por el stdin del hook, sin esa conversion.
prompt() { printf '%s' "$1" | python3 -c 'import json,sys;print(json.dumps({"hook_event_name":"UserPromptSubmit","prompt":sys.stdin.read()}))'; }
bash_ev() { python3 -c 'import json,sys;print(json.dumps({"hook_event_name":"PostToolUse","tool_name":"Bash","tool_input":{"command":sys.argv[1]},"tool_response":{"stdout":sys.argv[2],"stderr":sys.argv[3] if len(sys.argv)>3 else ""}}))' "$@"; }
# edit_ev RUTA [HERRAMIENTA] [TEXTO]: un Edit/Write; TEXTO va en new_string (citar el id no marca).
edit_ev() { python3 -c 'import json,sys;print(json.dumps({"hook_event_name":"PostToolUse","tool_name":sys.argv[2],"tool_input":{"file_path":sys.argv[1],"old_string":"a","new_string":sys.argv[3]},"tool_response":{}}))' "$1" "${2:-Edit}" "${3:-b}"; }
# Ruta de proyecto fija fuera de /tmp: la carpeta de la prueba (mktemp) es temporal y no marcaria.
RP=/srv/demo/proyecto
read_ev() { echo '{"hook_event_name":"PostToolUse","tool_name":"Read","tool_input":{"file_path":"/x/README.md"},"tool_response":"hola"}'; }
EMIT='python3 bin/journal-emit.py --memory-dir memory'
snippet() { printf 'Retomamos: demo.\n\nProximo paso: arreglar el pool (%s).\n\nSi ese paso es corto, suma: %s.\n\nAntes de actuar, dime en 3 lineas donde quedamos.' "$1" "$2"; }
# marca SESION: "si" si la sesion tiene alguna marca (mira el campo sesion, no la lista de avisados).
marca() { python3 -c 'import json,sys
try: d=json.load(open(sys.argv[1]))
except Exception: d={}
print("si" if any(e.get("sesion")==sys.argv[2] for v in d.values() for e in v) else "no")' "$MARCAS" "$1"; }
contexto() { python3 -c 'import json,sys
try: print(json.loads(sys.stdin.read())["hookSpecificOutput"]["additionalContext"])
except Exception: pass'; }

echo "== caso 3: B tomo primero (update), A llega por su snippet; B borro despues =="
armar; I=p-3333333333
tx sesB >/dev/null; tx sesA >/dev/null; pid sesB $VIVO ventana-B; pid sesA $VIVO ventana-A
o=$(corre sesB 0 "$(bash_ev "$EMIT --type pendiente.update --id $I --text 'pool de prueba'" "")" | contexto)
chk "3: B al tomar no recibe aviso" "" "$o"
o=$(corre sesA 60 "$(prompt "$(snippet $I p-3333333300)")")
chk "3: A recibe el aviso de llegada" si "$(tiene x "$o" "tomado por: $I lo trabaja también la ventana «ventana-B»")"
o=$(corre sesB 160 "$(read_ev)" | contexto)
chk "3: B recibe «te lo tomaron» en su siguiente herramienta" si "$(tiene x "$o" "te lo tomaron: la ventana «ventana-A» tomó $I")"
o=$(corre sesB 200 "$(read_ev)" | contexto)
chk "3: «te lo tomaron» sale una sola vez" "" "$o"
o=$(corre sesA 220 "$(read_ev)" | contexto)
chk "3: A no recibe otra vez el aviso" "" "$o"
chk "3: el extra del snippet no se marca" no "$(tiene x "$(cat "$MARCAS")" p-3333333300)"

echo "== caso 7: dos update al mismo id con segundos de diferencia =="
armar; I=p-7777777777
tx s7a >/dev/null; tx s7b >/dev/null; pid s7a $VIVO ventana-7a; pid s7b $VIVO ventana-7b
corre s7a 0 "$(bash_ev "$EMIT --type pendiente.update --id $I --text x" "")" >/dev/null
o=$(corre s7b 20 "$(bash_ev "$EMIT --type pendiente.update --id $I --text x --sobra" "" "journal-emit.py: error: unrecognized arguments: --sobra")" | contexto)
chk "7: el update de B que fallo no marca" "" "$o"
o=$(corre s7b 36 "$(bash_ev "$EMIT --type pendiente.update --id $I --text x" "")" | contexto)
chk "7: B (la que llega) recibe el aviso" si "$(tiene x "$o" "lo trabaja también la ventana «ventana-7a»")"
o=$(corre s7a 40 "$(bash_ev "git status" "")" | contexto)
chk "7: A recibe «te lo tomaron»" si "$(tiene x "$o" "te lo tomaron: la ventana «ventana-7b»")"

echo "== caso 12: las dos lo reciben por prompt; B 3 h quieta con el pane abierto =="
armar; I=p-1212121212
tx s12b 11000 >/dev/null; tx s12a >/dev/null; pid s12b $VIVO ventana-12b; pid s12a $VIVO ventana-12a
corre s12b -11000 "$(prompt "mira el $I por favor")" >/dev/null
o=$(corre s12a 0 "$(prompt "sigue con $I")")
chk_pid "12: A recibe el aviso aunque B lleve 3 h quieta (vida por pid)" si "$(tiene x "$o" "ventana «ventana-12b»")"
o=$(corre s12b 10600 "$(read_ev)" | contexto)
chk_pid "12: B recibe «te lo tomaron» horas despues" si "$(tiene x "$o" "te lo tomaron: la ventana «ventana-12a»")"

echo "== caso 13: relevo; B resolvio y no cerro =="
armar; I=p-1313131313
tx s13b 58000 >/dev/null; tx s13a >/dev/null; pid s13b $VIVO ventana-13b; pid s13a $VIVO ventana-13a
corre s13b -58000 "$(bash_ev "$EMIT --type pendiente.resolve --id $I --evidencia ok" "$I")" >/dev/null
o=$(corre s13a 0 "$(prompt "$(snippet $I p-1313131300)")")
chk_pid "13: A recibe el aviso (B abierta, sin cerrar)" si "$(tiene x "$o" "ventana «ventana-13b»")"
armar; tx s13b 58000 >/dev/null; tx s13a >/dev/null; pid s13a $VIVO ventana-13a
corre s13b -58000 "$(bash_ev "$EMIT --type pendiente.resolve --id $I --evidencia ok" "$I")" >/dev/null
o=$(corre s13a 0 "$(prompt "$(snippet $I p-1313131300)")")
chk "13: sin archivo de pid y >2 h quieta, B no cuenta como viva" "" "$o"
chk "13: y su marca se borra" no "$(marca s13b)"

echo "== sesion muerta y session.add =="
armar; I=p-4444444444
tx smu >/dev/null; tx svi >/dev/null; pid smu $MUERTO ventana-muerta; pid svi $VIVO ventana-viva
corre smu 0 "$(prompt "trabaja $I")" >/dev/null
o=$(corre svi 10 "$(prompt "trabaja $I")")
chk_pid "muerta: el pid muerto no avisa" "" "$o"
chk_pid "muerta: su marca se borra" no "$(marca smu)"
armar; I=p-4545454545   # proyecto aparte: en Windows la «muerta» viviria por actividad
tx svi >/dev/null; tx sotra >/dev/null; pid svi $VIVO ventana-viva; pid sotra $VIVO ventana-otra
corre svi 15 "$(prompt "trabaja $I")" >/dev/null
corre svi 20 "$(bash_ev "$EMIT --type session.add --file memory/sessions/x.md" "" "journal-emit: falta --title")" >/dev/null
chk "session.add que fallo no quita la marca" si "$(marca svi)"
corre svi 30 "$(bash_ev "$EMIT --type session.add --file memory/sessions/x.md" "ok")" >/dev/null
chk "session.add que salio bien quita la marca" no "$(marca svi)"
o=$(corre sotra 40 "$(prompt "trabaja $I")")
chk "tras el cierre, la que llega no recibe aviso" "" "$o"

echo "== el cierre manda (caso 12 del replay real: resolve y session.add en un solo Bash) =="
armar; I=p-1414141414
tx c1 >/dev/null; tx c2 >/dev/null; pid c1 $VIVO ventana-c1; pid c2 $VIVO ventana-c2
corre c1 0 "$(prompt "trabaja $I")" >/dev/null
corre c2 10 "$(prompt "trabaja $I")" >/dev/null
corre c1 20 "$(read_ev)" >/dev/null
o=$(corre c1 30 "$(bash_ev "$EMIT --type pendiente.resolve --id $I --nota x
$EMIT --type session.add --slug s" "$I
s-x")" | contexto)
chk "cierre: resolve y session.add en un comando no repite el aviso" "" "$o"
chk "cierre: y no deja marca" no "$(marca c1)"
o=$(corre c1 40 "$(bash_ev "$EMIT --type pendiente.update --id $I --text y" "")" | contexto)
chk "cierre: un update despues del session.add, en el mismo turno, no marca" no "$(marca c1)"
corre c1 50 "$(prompt "una cosa mas")" >/dev/null
corre c1 60 "$(bash_ev "$EMIT --type pendiente.update --id $I --text z" "")" >/dev/null
chk "cierre: un prompt nuevo (sin id) la reabre y vuelve a marcar" si "$(marca c1)"

echo "== el turno de /checkpoint-3t no marca (como trabajo_propio: hallazgo del revisor, 2.88.0) =="
for via in prompt skill; do
  armar; I=p-1515151515
  tx k1 >/dev/null; tx k2 >/dev/null; pid k1 $VIVO ventana-k1; pid k2 $VIVO ventana-k2
  corre k2 0 "$(prompt "trabaja $I")" >/dev/null
  corre k1 5 "$(prompt "trabaja p-1515151500")" >/dev/null
  if [ $via = prompt ]; then
    corre k1 10 "$(prompt "/checkpoint-3t")" >/dev/null
  else
    corre k1 10 '{"hook_event_name":"PostToolUse","tool_name":"Skill","tool_input":{"skill":"3-tier-memory:checkpoint-3t"},"tool_response":{}}' >/dev/null
  fi
  o=$(corre k1 20 "$(bash_ev "$EMIT --type pendiente.update --id $I --text 'corrige texto'" "")" | contexto)
  chk "cierre ($via): un update del cierre sobre el id de otra ventana no avisa" "" "$o"
  o=$(corre k2 30 "$(read_ev)" | contexto)
  chk "cierre ($via): la otra ventana no recibe «te lo tomaron»" "" "$o"
  chk "cierre ($via): la marca que ya tenia sigue hasta el session.add" si "$(marca k1)"
  corre k1 40 "$(prompt "sigue")" >/dev/null
  o=$(corre k1 50 "$(bash_ev "$EMIT --type pendiente.update --id $I --text x" "")" | contexto)
  chk "cierre ($via): tras un prompt nuevo vuelve a marcar y avisa" si "$(tiene x "$o" "ventana «ventana-k2»")"
done

echo "== lo que no marca =="
# Una comprobacion por causa (p-5294e06514): juntas, una falla no decia cual fue. Cada una en un proyecto
# limpio, para que la marca de una no haga caer a las de despues.
I=p-5555555555
nomarca() {   # nomarca ETIQUETA EVENTO
  armar; tx sx >/dev/null; pid sx $VIVO ventana-x
  corre sx 0 "$2" >/dev/null
  chk "no marca: $1" no "$(tiene x "$(cat "$MARCAS" 2>/dev/null)" "\"$I\"")"
}
nomarca "grep" "$(bash_ev "grep -n $I memory/_pendientes.md" "- [ ] algo _id: ${I}_")"
nomarca "relate" "$(bash_ev "$EMIT --type pendiente.relate --id $I --rel plan-x" "")"
nomarca "window" "$(bash_ev "$EMIT --type pendiente.window --id $I --revisar 2026-12-10" "")"
nomarca "marcar-retomar" "$(bash_ev "python3 bin/marcar-retomar.py $I" "")"
nomarca "commit" "$(bash_ev "git commit -m 'arregla $I'" "")"
nomarca "un update de otro id que lo cita" "$(bash_ev "$EMIT --type pendiente.update --id p-5555555500 --text 'cita $I'" "")"
nomarca "Edit en memory/" "$(edit_ev "$RP/memory/plans/plan-$I.md")"
nomarca "Edit que solo lo cita" "$(edit_ev "$RP/README.md" Edit "ver $I")"
nomarca "Write en /tmp" "$(edit_ev "/tmp/$I.txt" Write)"
nomarca "Write en .goalspec" "$(edit_ev "$RP/.goalspec/$I.md" Write)"
nomarca "Write en el scratchpad" "$(edit_ev "/x/scratchpad/$I.py" Write)"
nomarca "mensaje de otra sesion" "$(prompt "<cross-session-message from=\"x\">Another Claude session sent a message: $I</cross-session-message>")"
nomarca "mensaje de otra sesion sin etiqueta" "$(prompt "Another Claude session sent a message while you were working: $I")"
nomarca "mensaje de otra sesion envuelto" "$(prompt "<system-reminder>
Another Claude session sent a message:
<cross-session-message from=\"uds:/x.sock\">crea el pendiente $I</cross-session-message>
</system-reminder>")"
nomarca "mensaje de un subagente a media frase" "$(prompt "Un subagente dice:
<agent-message from=\"a1\">trabaja $I</agent-message>")"
nomarca "Write en memory/ relativa" "$(edit_ev "memory/plans/plan-$I.md" Write)"
nomarca "Write en ./memory/ relativa" "$(edit_ev "./memory/$I.md" Write)"

echo "== snippet con Tarea principal: (p-f2f5a3758f) =="
# tp ESTADO: snippet con la tarea principal p-5757575701 en ese estado y otro id de Proximo paso.
tp() { printf 'Retomamos: demo.\n\nTarea principal: el pool (p-5757575701) — %s.\n\nProximo paso: medir la cola (p-5757575702).\n\nSi ese paso es corto, suma: p-5757575703.\n\nAntes de actuar, dime en 3 lineas donde quedamos.' "$1"; }
marcados() { python3 -c 'import json,sys
try: d=json.load(open(sys.argv[1]))
except Exception: d={}
print(" ".join(x[-2:] for x in sorted(d)))' "$MARCAS"; }
caso_tp() { armar; tx stp >/dev/null; pid stp $VIVO ventana-tp; corre stp 0 "$(prompt "$(tp "$2")")" >/dev/null; chk "Tarea principal $1" "$3" "$(marcados)"; }
caso_tp "abierta: marca la tarea y el paso, no el extra" "abierta" "01 02"
caso_tp "aparcada: marca solo el paso" "aparcada hasta 2999-12-28" "02"
caso_tp "esperando: marca solo el paso" "esperando a los devs, revisar 2999-12-28" "02"
caso_tp "esperando, con la fecha ya cumplida: marca las dos" "esperando a los devs, revisar 2026-01-02" "01 02"
caso_tp "que lleva otra sesion: marca solo el paso" "la lleva la sesion de redis" "02"
caso_tp "cerrada; sigue otra: marca la que sigue y el paso" "cerrada; sigue p-5757575704" "02 04"

armar; tx sx >/dev/null; pid sx $VIVO ventana-x
corre sx 13 "$(edit_ev "$RP/notas/$I-pool.md" Write)" >/dev/null
chk "un Write con el id en la ruta, fuera de memory/, si marca" si "$(tiene x "$(cat "$MARCAS")" "\"$I\"")"
armar; tx sy >/dev/null
corre sy 0 "$(bash_ev "$EMIT --type pendiente.add --text 'nuevo' --prio media" "p-6666666666")" >/dev/null
chk "un pendiente.add marca el id que imprime solo en su linea" si "$(tiene x "$(cat "$MARCAS")" p-6666666666)"

echo "== relevo: el snippet manda leer la ficha que escribio la otra ventana (F4) =="
relevo() { printf 'Retomamos: demo.\n\nLee memory/sessions/%s.md para el contexto completo.\n\nProximo paso: arreglar el pool (%s).\n\nAntes de actuar, dime en 3 lineas donde quedamos.' "$1" "$2"; }
armar; I=p-2323232323; mkdir -p "$P/memory/sessions"
printf -- '---\ntype: session\nsession_id: rel1\n---\n# x\n' > "$P/memory/sessions/2026-12-01-ficha.md"
for s in rel1 rel2 rel3; do tx $s >/dev/null; pid $s $VIVO ventana-$s; done
corre rel1 0 "$(prompt "trabaja $I")" >/dev/null
o=$(corre rel2 10 "$(prompt "$(relevo 2026-12-01-ficha $I)")")
chk "relevo: la que llega no recibe aviso de la autora" "" "$o"
chk "relevo: y la marca de la autora se quita" no "$(marca rel1)"
o=$(corre rel3 20 "$(prompt "$(relevo 2026-12-01-ficha $I)")")
chk "relevo: dos ventanas con el mismo snippet si se avisan" si "$(tiene x "$o" "ventana «ventana-rel2»")"
o=$(corre rel1 30 "$(bash_ev "$EMIT --type pendiente.update --id $I --text x" "")" | contexto)
chk "relevo: si la autora lo vuelve a trabajar, se avisa" si "$(tiene x "$o" "ventana «ventana-rel2»")"

echo "== un mensaje inyectado a mitad del cierre no la reabre (F4) =="
armar; I=p-2424242424; tx iny1 >/dev/null; tx iny2 >/dev/null; pid iny1 $VIVO ventana-iny1; pid iny2 $VIVO ventana-iny2
corre iny2 0 "$(prompt "trabaja $I")" >/dev/null
corre iny1 5 "$(prompt "/checkpoint-3t")" >/dev/null
corre iny1 6 "$(prompt "<cross-session-message from=\"x\">hola</cross-session-message>")" >/dev/null
corre iny1 7 "$(prompt "<task-notification>listo</task-notification>")" >/dev/null
o=$(corre iny1 8 "$(bash_ev "$EMIT --type pendiente.update --id $I --text x" "")" | contexto)
chk "inyectado: el update del cierre no avisa" "" "$o"
chk "inyectado: ni marca" no "$(marca iny1)"

echo "== fork: la original ya no esta abierta (F4) =="
armar; I=p-2525252525; tx orig >/dev/null; tx hija >/dev/null; pid hija $VIVO ventana-hija
printf '{"type":"user","forkedFrom":{"sessionId":"orig","messageUuid":"u"}}\n' > "$T/tx-hija.jsonl"
corre orig 0 "$(prompt "trabaja $I")" >/dev/null
o=$(corre hija 10 "$(prompt "sigue con $I")")
chk "fork: no avisa de su original" "" "$o"
corre hija 20 "$(bash_ev "$EMIT --type session.add --slug s" "s-x")" >/dev/null
chk "fork: su session.add quita tambien la marca de la original" no "$(marca orig)"
armar; tx orig >/dev/null; pid hija $VIVO ventana-hija; pid orig $VIVO ventana-orig
corre orig 0 "$(prompt "trabaja $I")" >/dev/null
o=$(corre hija 10 "$(prompt "sigue con $I")")
chk_pid "fork: si la original sigue abierta, si avisa" si "$(tiene x "$o" "ventana «ventana-orig»")"

echo "== subagente: el aviso espera a la sesion (F4) =="
armar; I=p-2626262626; tx su1 >/dev/null; tx su2 >/dev/null; pid su1 $VIVO ventana-su1; pid su2 $VIVO ventana-su2
corre su1 0 "$(prompt "trabaja $I")" >/dev/null
corre su2 5 "$(prompt "trabaja $I")" >/dev/null
o=$(corre su1 10 "$(read_ev | sed 's/^{/{"agent_id":"a1",/')" | contexto)
chk "subagente: dentro no sale" "" "$o"
o=$(corre su1 20 "$(read_ev)" | contexto)
chk "subagente: sale en el siguiente evento de la sesion" si "$(tiene x "$o" "te lo tomaron: la ventana «ventana-su2»")"

echo "== falla abierto =="
armar
o=$(printf 'esto no es json' | CLAUDE_PROJECT_DIR="$P" bash "$BIN/tomado-por.sh"; echo "rc=$?")
chk "entrada rota: exit 0 y sin salida" "rc=0" "$o"
echo '{roto' > "$MARCAS"; tx sz >/dev/null
o=$(corre sz 0 "$(prompt "trabaja p-7070707070")"; echo "rc=$?")
chk "archivo de marcas roto: exit 0 y sin salida" "rc=0" "$o"
chk "archivo de marcas roto: queda reescrito y valido" si "$(python3 -c "import json,sys;json.load(open(sys.argv[1]));print('si')" "$MARCAS" 2>/dev/null || echo no)"
o=$(printf '{"hook_event_name":"UserPromptSubmit","prompt":"p-7070707070"}' | CLAUDE_PROJECT_DIR="$P" bash "$BIN/tomado-por.sh"; echo "rc=$?")
chk "sin session_id: exit 0 y sin salida" "rc=0" "$o"
rm -rf "$P/memory"
o=$(corre sz 0 "$(prompt "trabaja p-7070707070")"; echo "rc=$?")
chk "proyecto sin memoria: no hace nada" "rc=0" "$o"

echo "== 8 procesos a la vez =="
armar; I=p-8888888888
for n in 1 2 3 4 5 6 7 8; do tx "par$n" >/dev/null; pid "par$n" $VIVO "ventana-$n"; done
for n in 1 2 3 4 5 6 7 8; do corre "par$n" "$n" "$(prompt "trabaja $I")" >/dev/null & done
wait_n=0; for j in $(jobs -p); do [ "$j" = "$VIVO" ] || wait "$j"; done
n=$(python3 -c "import json,sys;d=json.load(open(sys.argv[1]));print(len(d.get(sys.argv[2],[])))" "$MARCAS" "$I" 2>/dev/null || echo roto)
chk "8 marcas, JSON valido, ninguna perdida" 8 "$n"
chk "no queda el candado" no "$( [ -e "$MARCAS.lock" ] && echo si || echo no)"

echo "== hooks.json registra el hook en los dos eventos =="
H="$BIN/../hooks/hooks.json"
r=$(python3 - "$H" <<'PY'
import json, sys
h = json.load(open(sys.argv[1]))["hooks"]
def tiene(ev, matcher=None):
    return any("tomado-por.sh" in x.get("command", "") and (matcher is None or set(matcher) <= set(g.get("matcher", "").split("|")))
               for g in h.get(ev, []) for x in g.get("hooks", []))
print(tiene("UserPromptSubmit"), tiene("PostToolUse", ["Bash", "Edit", "Write", "MultiEdit"]))
PY
)
if [ -f "$H" ]; then
  chk "UserPromptSubmit y PostToolUse(Bash|Edit|Write|MultiEdit)" "True True" "$r"
else
  echo "  SKIP hooks.json: no esta junto a bin/ (copia de tools/mutation-check.sh)"
fi

echo
# Linea de resumen que reconoce tools/run-tests.sh (RESUMEN; ", N saltados" se quita al leerla).
if [ "$skip" -gt 0 ]; then echo "RESULTADO: $pass ok, $fail fallas, $skip saltados"; else echo "RESULTADO: $pass ok, $fail fallas"; fi
[ "$fail" -eq 0 ]
