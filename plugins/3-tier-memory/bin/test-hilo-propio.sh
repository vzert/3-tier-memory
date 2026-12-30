#!/bin/bash
# Prueba de 2.70.0: el hilo es solo el trabajo PROPIO de la sesion (decision del usuario del
# 2026-11-11, tras una auditoria de otro proyecto del 2026-11-10/11).
#
# Caso real (ids y textos inventados aqui; el repo es publico): una sesion de secretos de n8n
# arranco con un snippet cuyo paso era el pendiente de secretos y cuyos extras/`quedan N` traian
# otros 9 pendientes, todos "saltados 2 sesiones". La sesion solo trabajo el paso. Su hilo puso
# primero un Alta de rotar llaves IAM que nunca toco (por la prioridad del heredado saltado 2+), y
# lo dejo como `Proximo paso`; otra ventana acabo sobre el mismo pendiente.
#
#  1. hilo(): el extra heredado no tocado ya no entra, aunque lleve 2 saltos; el paso recibido si.
#  2. hilo(): lo trabajado (`hilo_trabajados`) entra; los pendientes de un plan editado
#     (`hilo_planes`) entran; los de otro plan no; el paso que la ficha escribe no se mete solo.
#  3. stamp-hilo.py escribe `hilo_trabajados` y `hilo_planes` desde la transcripcion: recibir un id
#     en los extras no cuenta; un comando fuera del cierre si; editar memory/plans/<plan>.md si. Y
#     los refresca en un re-checkpoint (con el sello ya puesto) y sin `Retomamos:`.
#  4. checkpoint-audit.py (fichas desde 2026-11-11): snippet.paso_no_trabajado es SALTADO con un
#     extra heredado no tocado de paso; HECHO con el paso recibido, con uno creado o con uno de un
#     plan editado. snippet.paso_otra_ventana es SALTADO. Una ficha anterior sigue en POR-DISEÑO.
#  5. print-pendiente-opcional.py: sin ➕ bajo un snippet `ninguno`; el 🔔 dice que no es paso del hilo.
#
# Uso: test-hilo-propio.sh   (exit 0 = todo verde)
set -u
BIN="$(cd "$(dirname "$0")" && pwd)"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
pass=0; fail=0
chk() { if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "  ok  $1"; else fail=$((fail+1)); echo "  FALLA $1: esperaba '$2', salio '$3'"; fi; }
unset CLAUDE_CODE_SESSION_ID CLAUDE_PROJECT_DIR

M="$T/memory"
F=2026-11-11-hoy
P="$T/projects/-tmp-proyecto"
memoria() {
  rm -rf "$M" "$T/projects"; mkdir -p "$M/sessions" "$M/pendientes" "$M/plans" "$P"
  printf -- '---\ntype: index\n---\n# Pendientes\n\n## Alta prioridad\n\n## Media prioridad\n\n## Baja prioridad\n' > "$M/_pendientes.md"
}
# pend PRIO ID TEXTO ORIGEN [COLA]
pend() {
  python3 - "$M/_pendientes.md" "$1" "- [ ] $3 — _origen: [[sessions/$4]]_ — _creado: 2026-10-01_ — _id: $2_${5:-}" <<'PY'
import sys
p, prio, l = sys.argv[1:4]
t = open(p, encoding="utf-8").read()
h = f"## {prio} prioridad\n"
i = t.index(h) + len(h)
j = t.find("\n## ", i)
j = len(t) if j == -1 else j + 1
t = t[:j].rstrip("\n") + "\n" + l + "\n\n" + t[j:]
open(p, "w", encoding="utf-8").write(t)
PY
}
# ficha PASO [FRONTMATTER-EXTRA] [FECHA]
ficha() {
  python3 - "$M/sessions/$F.md" "$1" "${2:-}" "${3:-2026-11-11}" <<'PY'
import sys
p, paso, fm, fecha = sys.argv[1], sys.argv[2], sys.argv[3].replace("\\n", "\n"), sys.argv[4]
t = ("---\ntype: session\ndate: " + fecha + "\n" + (fm + "\n" if fm else "") + "---\n# Demo\n\n"
     "## Contexto\nalgo\n\n## Cambios realizados\nalgo\n\n## Bugs fixed\n- Ninguno\n\n## Plans\n- Ninguno\n\n"
     "## Research\n- Ninguno\n\n## Learnings generados\n- Ninguno\n\n## Pendientes\n- Ninguno\n\n"
     "## Commits\n- `abc1234`\n\n## Como retomar\n\n```\nRetomamos: demo.\n\n"
     "Lee memory/sessions/" + "2026-11-11-hoy.md para el contexto completo.\n\n" + paso +
     "\n\nAntes de actuar, dime en 3 lineas donde quedamos.\n```\n\n## Related\n- [[_pendientes]]\n")
open(p, "w", encoding="utf-8").write(t)
PY
}
# tx RUTA SNIPPET MODO...: transcripcion. El primer mensaje es el snippet (pegado); escribe la ficha
# con Write (como el Step 2). Modos: toca:<id> (pendiente.update fuera del cierre; un Bash que solo
# nombra el id no cuenta como trabajo, regla de paso_ajeno.trabajo_propio), accion:<id> (Bash con el
# id, para la otra ventana), plan:<plan>
# (Edit de memory/plans/<plan>.md), bash:<comando>, alta:<id> (pendiente.add que imprime el id), alta-solape:<nuevo>,<ajeno> (alta cuyo AVISO de solape nombra
# a otro), cierre-update:<id>
# (pendiente.update del id en el turno del /checkpoint-3t). TX_HACE = segundos atras.
tx() {
  python3 - "$@" <<'PY'
import datetime, json, os, sys
ruta, snip, modos = sys.argv[1], sys.argv[2].replace("\\n", "\n"), sys.argv[3:]
# TX_DIA fija el dia de la transcripcion (la guardia de stamp-hilo exige que caiga junto a la fecha
# de la ficha); sin el, la hora real, que la otra ventana (seccion 4) compara con "ahora".
BASE = (datetime.datetime.fromisoformat(os.environ["TX_DIA"] + "T12:00:00+00:00") if os.environ.get("TX_DIA")
        else datetime.datetime.now(datetime.timezone.utc))
TS = (BASE - datetime.timedelta(seconds=int(os.environ.get("TX_HACE", "0")))).isoformat().replace("+00:00", "Z")
r = [{"type": "user", "message": {"role": "user", "content":
      "<pasted_content id=\"ab12\">\n" + snip + "\n</pasted_content id=\"ab12\">"}}]
def bash(cmd, tid, salida=""):
    r.append({"type": "assistant", "message": {"content": [
        {"type": "tool_use", "id": tid, "name": "Bash", "input": {"command": cmd}}]}})
    r.append({"type": "user", "message": {"content": [
        {"type": "tool_result", "tool_use_id": tid, "content": salida}]}})
r.append({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "w0", "name": "Write",
          "input": {"file_path": "/p/memory/sessions/2026-11-11-hoy.md", "content": "x"}}]}})
cierre = []
for n, m in enumerate(modos):
    k, _, v = m.partition(":")
    if k == "toca":
        bash("python3 journal-emit.py --type pendiente.update --id " + v + " --text z", f"t{n}")
    elif k == "accion":
        bash("ssh host 'rotar " + v + "'", f"x{n}")
    elif k == "plan":
        r.append({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": f"e{n}",
                  "name": "Edit", "input": {"file_path": "/p/memory/plans/" + v + ".md",
                                            "old_string": "a", "new_string": "b"}}]}})
    elif k == "bash":   # bash:<comando> tal cual (seccion 3b)
        bash(v, f"b{n}")
    elif k == "emit":   # emit:<comando>@@<salida> (seccion 3c): la salida decide si el evento salio bien
        cmd, _, salida = v.partition("@@")
        bash(cmd, f"m{n}", salida.replace("\\n", "\n"))
    elif k == "alta":
        bash("python3 journal-emit.py --type pendiente.add --text demo", f"a{n}", v)
    elif k == "alta-solape":   # alta-solape:<nuevo>,<ajeno>: el AVISO de solape nombra al ajeno
        nuevo, ajeno = v.split(",")
        bash("python3 journal-emit.py --type pendiente.add --text demo 2>&1", f"a{n}",
             "journal-emit: AVISO — este pendiente cita lo mismo que el pendiente abierto " + ajeno
             + " (enrutador.sh). Si es el mismo trabajo, no lo dupliques.\n" + nuevo + "\n")
    elif k == "cierre-update":
        cierre.append(v)
if cierre:
    r.append({"type": "user", "message": {"role": "user", "content": "<command-name>/checkpoint-3t</command-name>"}})
    for n, v in enumerate(cierre):
        bash("python3 journal-emit.py --type pendiente.update --id " + v + " --text y", f"c{n}")
with open(ruta, "w", encoding="utf-8") as f:
    for x in r:
        x["timestamp"] = TS
        f.write(json.dumps(x) + "\n")
PY
}
hilo() { python3 "$BIN/pendientes_afines.py" "$M/sessions/$F.md" --hilo --hoy 2026-11-11 | cut -d' ' -f1 | tr '\n' ' ' | sed 's/ $//'; }
estado() {   # estado CLAVE [--transcript RUTA] [--hoy D] -> "ESTADO"
  local k="$1"; shift
  python3 "$BIN/checkpoint-audit.py" "$M" --session-file "$M/sessions/$F.md" --no-git --hoy 2026-11-11 \
    --solo-snippet --json "$@" | python3 -c '
import json, sys
x = [h for h in json.load(sys.stdin) if h["clave"] == sys.argv[1]]
print(x[0]["estado"] if x else "ausente")' "$k"
}

# El caso real: paso recibido p-a000000001 (secretos, Alta), extras/quedan con p-a000000002 (llaves
# IAM, Alta) y p-a000000003 (Media), los dos saltados 2 sesiones.
SNIP='Retomamos: secretos de n8n.\n\nLee memory/sessions/2026-11-10-ayer.md para el contexto completo.\n\nProximo paso: migrar el siguiente grupo de secretos (p-a000000001).\n\nSi ese paso es corto, suma en la misma sesion: p-a000000002 (Alta) — rotar llaves IAM.\n\nquedan 1 en el hilo: p-a000000003.\n\nAntes de actuar, dime en 3 lineas donde quedamos.'
SELLO='hilo_paso: p-a000000001\nhilo_heredados: p-a000000001, p-a000000002, p-a000000003\nhilo_saltos: p-a000000002=2, p-a000000003=2'
caso() {
  memoria
  pend Alta p-a000000001 "migrar secretos de n8n a credenciales" 2026-10-29-origen " — _relacionado: plan-consolidacion_"
  pend Alta p-a000000002 "rotar llaves IAM" 2026-10-23-otro
  pend Media p-a000000003 "rotar el secreto de cron" 2026-10-23-otro
  pend Media p-a000000004 "otra pieza del plan de consolidacion" 2026-10-20-otra " — _relacionado: plan-consolidacion_"
  pend Media p-a000000005 "pieza de otro plan" 2026-10-20-otra " — _relacionado: plan-otro_"
}

echo "== 1. hilo(): el extra heredado no tocado no entra, aunque lleve 2 saltos =="
caso; ficha "Proximo paso: rotar llaves IAM (p-a000000002)." "$SELLO"
chk "el hilo es solo el paso recibido, sin el extra heredado saltado 2" "p-a000000001" "$(hilo)"

echo "== 2. hilo(): lo trabajado entra, el plan editado trae sus pendientes, otro plan no =="
caso; ficha "Proximo paso: x." "$SELLO\nhilo_trabajados: p-a000000003\nhilo_planes: plan-consolidacion"
chk "paso recibido, plan editado y trabajado, en orden de prioridad" "p-a000000001 p-a000000003 p-a000000004" "$(hilo)"
caso; ficha "Proximo paso: la pieza de otro plan (p-a000000005)."
chk "sin sello ni trabajo: el paso que la ficha escribe no se mete solo" "" "$(hilo)"
pend Baja p-a000000006 "nacido hoy" 2026-11-11-hoy
chk "lo que nacio en la sesion si" "p-a000000006" "$(hilo)"

echo "== 3. stamp-hilo.py: hilo_trabajados y hilo_planes desde la transcripcion =="
caso; ficha "Proximo paso: x."
TX_DIA=2026-11-11 tx "$T/t.jsonl" "$SNIP" toca:p-a000000003 plan:plan-consolidacion cierre-update:p-a000000002
chk "sella" "sellado=1 motivo=sellada" "$(python3 "$BIN/stamp-hilo.py" "$M/sessions/$F.md" --transcript "$T/t.jsonl" 2>/dev/null)"
FM=$(sed -n '1,/^---$/p' "$M/sessions/$F.md" | sed -n '2,$p')
chk "trabajados: el tocado y el paso recibido; no el extra solo recibido ni el del cierre" "1" "$(printf '%s\n' "$FM" | grep -c '^hilo_trabajados: p-a000000001, p-a000000003$')"
chk "planes: el editado" "1" "$(printf '%s\n' "$FM" | grep -c '^hilo_planes: plan-consolidacion$')"
TX_DIA=2026-11-11 tx "$T/t.jsonl" "$SNIP" toca:p-a000000003 toca:p-a000000005
chk "re-checkpoint con sello puesto: no pisa el sello" "sellado=0 motivo=ya-sellada" "$(python3 "$BIN/stamp-hilo.py" "$M/sessions/$F.md" --transcript "$T/t.jsonl" 2>/dev/null)"
FM=$(sed -n '1,/^---$/p' "$M/sessions/$F.md" | sed -n '2,$p')
chk "pero refresca lo trabajado (una sola linea)" "1|1" "$(printf '%s\n' "$FM" | grep -c '^hilo_trabajados: p-a000000001, p-a000000003, p-a000000005$')|$(printf '%s\n' "$FM" | grep -c '^hilo_trabajados:')"
chk "y los planes (ya no edito ninguno)" "1" "$(printf '%s\n' "$FM" | grep -c '^hilo_planes: *$')"
chk "el sello del arranque sigue" "1" "$(printf '%s\n' "$FM" | grep -c '^hilo_paso: p-a000000001$')"
caso; ficha "Proximo paso: x."
TX_DIA=2026-11-11 tx "$T/n.jsonl" 'arreglemos la pieza p-a000000004' plan:plan-otro
chk "sin Retomamos: no sella el arranque" "sellado=0 motivo=la-sesion-no-arranco-con-Retomamos" "$(python3 "$BIN/stamp-hilo.py" "$M/sessions/$F.md" --transcript "$T/n.jsonl" 2>/dev/null)"
FM=$(sed -n '1,/^---$/p' "$M/sessions/$F.md" | sed -n '2,$p')
chk "pero escribe lo que el usuario pidio y el plan editado" "1|1" "$(printf '%s\n' "$FM" | grep -c '^hilo_trabajados: p-a000000004$')|$(printf '%s\n' "$FM" | grep -c '^hilo_planes: plan-otro$')"

echo "== 3b. hilo_planes: un Bash que solo LEE el plan no lo mete (p-c5754b857b, 2.74.2) =="
# Con `>`/`>>`/`tee`/`cp` el plan cuenta solo si es el destino; con `sed -i`, `.write` o un `open(` de
# escritura el destino no se lee y basta con que lo nombre una orden que no sea de solo lectura.
planes() {  # planes CMD... -> valor de hilo_planes tras sellar una transcripcion con esos Bash
  local a=() c; for c in "$@"; do a+=("bash:$c"); done
  caso; ficha "Proximo paso: x."
  TX_DIA=2026-11-11 tx "$T/b.jsonl" "$SNIP" "${a[@]}"
  python3 "$BIN/stamp-hilo.py" "$M/sessions/$F.md" --transcript "$T/b.jsonl" >/dev/null 2>&1
  sed -n '1,/^---$/p' "$M/sessions/$F.md" | sed -n 's/^hilo_planes: *//p'
}
PL=memory/plans/plan-consolidacion.md
chk "cat plan > /tmp/x: nada" "" "$(planes "cat $PL > /tmp/x")"
chk "grep plan > /tmp/y 2>&1: nada" "" "$(planes "grep -n Estado $PL > /tmp/y 2>&1")"
chk "cat plan | tee /tmp/z: nada" "" "$(planes "cat $PL | tee /tmp/z")"
chk "cp plan /tmp/b (con > en otra parte): nada" "" "$(planes "echo x > /tmp/m; cp $PL /tmp/b")"
chk ">> plan: cuenta" "plan-consolidacion" "$(planes "echo fila >> /p/$PL")"
chk "lee el plan y luego escribe en el: cuenta" "plan-consolidacion" "$(planes "cat $PL > /tmp/y; echo z >> $PL")"
chk "tee -a plan: cuenta" "plan-consolidacion" "$(planes "printf 'a\\n' | tee -a \"/p/$PL\"")"
chk "scp al plan (con > en otra parte): cuenta" "plan-consolidacion" "$(planes "echo x > /tmp/m; scp -q /tmp/p h:ws/$PL && ssh h ls")"
chk "ruta en variable de shell y >> \"\$P\": cuenta" "plan-consolidacion" "$(planes "P=$PL; echo fila >> \"\$P\"")"
chk "ruta en variable de shell que solo se lee: nada" "" "$(planes "P=$PL; cat \"\$P\" > /tmp/x")"
chk "sed -i sobre el plan: cuenta" "plan-consolidacion" "$(planes "sed -i s/a/b/ $PL")"
chk "python con la ruta en una variable: cuenta" "plan-consolidacion" "$(planes "python3 - <<'EOF'
p = '$PL'
s = open(p).read(); open(p, 'w').write(s)
EOF")"
# 2.143.0. Caso real (2026-12-30): el unico Bash que nombraba el plan lo leia con grep, y un `open(` de
# lectura de otro fichero lo metia en el hilo.
chk "open( de lectura de otro fichero y grep del plan: nada" "" "$(planes "python3 - <<'E'
import os
K=[l for l in open(os.path.expanduser('~/.secrets/x.env')) if 'KEY=' in l][0]
E
grep -n 'BRAIN' $PL | cut -c1-300")"
chk "open( de lectura del propio plan: nada" "" "$(planes "python3 -c \"print(open('$PL', encoding='utf-8').read())\"")"
chk "sed -i de otro fichero y grep del plan: nada" "" "$(planes "sed -i s/a/b/ README.md; grep -n x $PL")"
chk "open(otro, 'w') y sed -n del plan: nada" "" "$(planes "python3 - <<'E'
open('README.md', 'w').write('x')
E
sed -n 1,20p $PL")"
chk "la ficha que se escribe cita el plan: nada" "" "$(planes "python3 - <<'E'
p = 'memory/sessions/2026-11-11-x.md'; s = open(p).read()
open(p, 'w').write(s + 'Lee la ficha, y $PL para el resto de las fases.')
E")"
chk "modo por nombre (mode='a'): cuenta" "plan-consolidacion" "$(planes "python3 -c \"print('x', file=open('$PL', mode='a'))\"")"
chk "Path(plan).open('w'): cuenta" "plan-consolidacion" "$(planes "python3 -c \"import pathlib; print('x', file=pathlib.Path('$PL').open('w'))\"")"
chk "modo en una variable: cuenta" "plan-consolidacion" "$(planes "python3 -c \"m = 'w'; print('x', file=open('$PL', m))\"")"
chk "ruta por argumento a un script que escribe: cuenta" "plan-consolidacion" "$(planes "python3 - $PL <<'E'
import sys
p = sys.argv[1]; s = open(p).read(); open(p, 'w').write(s)
E")"
chk "un script creado con cat <<E y corrido con el plan: cuenta" "plan-consolidacion" "$(planes "cat > /tmp/e.py <<'E'
import sys; open(sys.argv[1], 'w').write('x')
E
python3 /tmp/e.py $PL")"
chk "grep -l plan | xargs sed -i: cuenta" "plan-consolidacion" "$(planes "grep -l x $PL | xargs sed -i s/a/b/")"
chk "una copia del plan editada por argumento: cuenta" "plan-consolidacion" "$(planes "scp -q h:$PL /tmp/c.md && python3 - /tmp/c.md <<'E'
import sys; open(sys.argv[1], 'w').write('x')
E")"
chk "escribe otro fichero y el plan lo escribe un ayudante: cuenta" "plan-consolidacion" "$(planes "python3 - <<'E'
import ayuda
open('README.md', 'w').write('x'); ayuda.escribe('$PL')
E")"
chk "comando que no se sabe leer: cuenta" "plan-consolidacion" "$(planes "sed -i 's/a/b/ $PL")"

echo "== 3c. hilo_trabajados: de un update/resolve cuenta su --id si no fallo, no un id citado (p-547f1cfa5d, 2.74.5) =="
trabajados() {  # trabajados MODO... -> valor de hilo_trabajados tras sellar una transcripcion
  caso; ficha "Proximo paso: x."
  TX_DIA=2026-11-11 tx "$T/c.jsonl" "$SNIP" "$@"
  python3 "$BIN/stamp-hilo.py" "$M/sessions/$F.md" --transcript "$T/c.jsonl" >/dev/null 2>&1
  sed -n '1,/^---$/p' "$M/sessions/$F.md" | sed -n 's/^hilo_trabajados: *//p'
}
E="python3 journal-emit.py --memory-dir memory"
# El caso real (2026-12-04): update de otro id que fallo por un argumento de mas y citaba un tercero.
chk "update de otro id que fallo y cita un tercero: ninguno de los dos" "p-a000000001" \
  "$(trabajados "emit:$E --type pendiente.update --id p-a000000004 --text 'ver p-a000000003' --detalle x 2>&1 | tail -3@@journal-emit.py: error: unrecognized arguments: --detalle x")"
chk "update que salio bien y cita un tercero: solo su --id" "p-a000000001, p-a000000004" \
  "$(trabajados "emit:$E --type pendiente.update --id p-a000000004 --text 'ver p-a000000003'@@p-a000000004")"
chk "resolve que fallo (sys.exit de journal-emit): no cuenta" "p-a000000001" \
  "$(trabajados "emit:$E --type pendiente.resolve --id p-a000000004 --estado hecho@@journal-emit: --estado debe ser uno de ('resolved', 'superseded', 'abandoned')")"
chk "update con el stdout a /dev/null y sin error: cuenta" "p-a000000001, p-a000000004" \
  "$(trabajados "emit:$E --type pendiente.update --id p-a000000004 --text z >/dev/null && echo ok@@ok")"
chk "resolve en un bucle (--id \$i): cuentan los ids que imprimio" "p-a000000001, p-a000000004, p-a000000005" \
  "$(trabajados "emit:for i in p-a000000004 p-a000000005; do $E --type pendiente.resolve --id \$i --estado resolved; done@@p-a000000004\\np-a000000005")"
chk "relate de otro id en el mismo comando: su id impreso no cuenta" "p-a000000001, p-a000000004" \
  "$(trabajados "emit:$E --type pendiente.relate --id p-a000000005 --relacionado plan-otro; $E --type pendiente.update --id p-a000000004 --text z@@p-a000000005\\np-a000000004")"

# Adversario externo de 2.74.5 (r3): formas que perdian trabajo o contaban una cita.
chk "--id antes de --type tras un relate: el update cuenta, el relate no" "p-a000000001, p-a000000004" \
  "$(trabajados "emit:$E --id p-a000000005 --type pendiente.relate --relacionado plan-otro; $E --id p-a000000004 --type pendiente.update --text z@@p-a000000005\\np-a000000004")"
chk "resolve en un bucle con los ids de un fichero: cuentan los que imprimio" "p-a000000001, p-a000000004, p-a000000005" \
  "$(trabajados "emit:for i in \$(cat ids.txt); do $E --type pendiente.resolve --id \$i --estado resolved; done@@p-a000000004\\np-a000000005")"
chk "printf de un id citado tras un update: solo el --id" "p-a000000001, p-a000000004" \
  "$(trabajados "emit:$E --type pendiente.update --id p-a000000004 --text 'ver p-a000000003'; printf 'p-a000000003\\\\n'@@p-a000000004\\np-a000000003")"
chk "relate impreso junto a un bucle de resolve: el relate no cuenta" "p-a000000001, p-a000000004" \
  "$(trabajados "emit:$E --type pendiente.relate --id p-a000000005 --relacionado plan-otro; for i in p-a000000004; do $E --type pendiente.resolve --id \$i --estado resolved; done@@p-a000000005\\np-a000000004")"

# Adversario externo de 2.74.5 (r2, sobre 6c14e62): un --id dentro de un texto no es un objetivo, y un
# update que no corre o cuyo fallo se tapa no cuenta sin la linea del id.
chk "--id dentro del --text entre comillas: no es objetivo" "p-a000000001, p-a000000004" \
  "$(trabajados "emit:$E --type pendiente.update --id p-a000000004 --text \"luego --id p-a000000003\"@@p-a000000004")"
chk "--type/--id dentro de un heredoc de python: no son objetivo" "p-a000000001, p-a000000004" \
  "$(trabajados "emit:python3 - <<'EOF'
s = '--type pendiente.resolve --id p-a000000003'
EOF
$E --type pendiente.update --id p-a000000004 --text z@@p-a000000004")"
chk "heredoc a bash: sus ordenes si cuentan" "p-a000000001, p-a000000004" \
  "$(trabajados "emit:bash <<'EOF'
$E --type pendiente.update --id p-a000000004 --text z >/dev/null
EOF@@")"
chk "orden remota entre comillas de ssh: cuenta" "p-a000000001, p-a000000004" \
  "$(trabajados "emit:ssh h 'python3 j.py --type pendiente.resolve --id p-a000000004 --estado resolved >/dev/null'@@")"
chk "false && update: no corre, no cuenta" "p-a000000001" \
  "$(trabajados "emit:false && $E --type pendiente.update --id p-a000000004 --text z@@")"
chk "update 2>/dev/null || true sin la linea del id: no cuenta" "p-a000000001" \
  "$(trabajados "emit:$E --type pendiente.update --id p-a000000004 --text z 2>/dev/null || true@@")"
chk "update || true que imprimio su id: cuenta" "p-a000000001, p-a000000004" \
  "$(trabajados "emit:$E --type pendiente.update --id p-a000000004 --text z || true@@p-a000000004")"

# Codex r3 (sobre 5f73f2d): una orden sin --type que no llama a journal-emit no hereda el tipo anterior.
chk "echo --id tras \$E --id: el echo no hereda el update" "p-a000000001, p-a000000004" \
  "$(trabajados "emit:E=\"$E --type pendiente.update\"; \$E --id p-a000000004 --text z; echo --id p-a000000003@@")"
chk "\${E} sin --type propio: si hereda el update" "p-a000000001, p-a000000004" \
  "$(trabajados "emit:E=\"$E --type pendiente.update\"; \"\${E}\" --id p-a000000004 --text z >/dev/null@@")"

# Adversario de 2.74.5: un learning.add en el mismo Bash imprime "journal-emit: vecinos …" sin fallar.
chk "learning.add con sus vecinos + resolve a /dev/null: el resolve cuenta" "p-a000000001, p-a000000004" \
  "$(trabajados "emit:$E --type learning.add --topic t --text r; $E --type pendiente.resolve --id p-a000000004 --estado resolved >/dev/null 2>&1@@l-topic-t\\njournal-emit: vecinos de la regla nueva en learnings/t.md (parecido Dice-IDF 0-1):\\n  (ninguna regla viva en el topic)")"
# Guardia: ninguna linea que journal-emit imprime a stderr SIN salir (print(..., file=sys.stderr))
# cuenta como fallo. Una linea nueva de aviso que calce con FALLO_EMIT pone esto en rojo.
guardia_avisos() {
  PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python3 - "$BIN" <<'GUARDIA'
import ast, os, sys
sys.path.insert(0, sys.argv[1]); import paso_ajeno as pa
t = ast.parse(open(os.path.join(sys.argv[1], "journal-emit.py"), encoding="utf-8").read())
malas, vistas = [], 0
for n in ast.walk(t):
    if not (isinstance(n, ast.Call) and getattr(n.func, "id", None) == "print" and n.args
            and any(k.arg == "file" for k in n.keywords)):
        continue
    a = n.args[0]
    while isinstance(a, ast.BinOp):
        a = a.left
    if isinstance(a, ast.Constant) and isinstance(a.value, str):
        txt = a.value
    elif isinstance(a, ast.JoinedStr):
        txt = "".join(v.value if isinstance(v, ast.Constant) else "X" for v in a.values)
    else:
        continue
    vistas += 1
    if pa.FALLO_EMIT.search(txt):
        malas.append(str(n.lineno) + ": " + txt[:60])
print("ok" if not malas and vistas >= 10 else "vistas=%d calzan: %s" % (vistas, malas))
GUARDIA
}
chk "ningun print a stderr de journal-emit.py calza con FALLO_EMIT" "ok" "$(guardia_avisos)"

echo "== 4. checkpoint-audit.py: el paso ajeno bloquea desde 2026-11-11 =="
caso; ficha "Proximo paso: rotar llaves IAM (p-a000000002)." "$SELLO"
tx "$P/propia.jsonl" "$SNIP" toca:p-a000000001
chk "extra heredado no tocado de paso: SALTADO" "SALTADO" "$(estado snippet.paso_no_trabajado --transcript "$P/propia.jsonl")"
caso; ficha "Proximo paso: migrar el siguiente grupo (p-a000000001)." "$SELLO"
tx "$P/propia.jsonl" "$SNIP"
chk "el paso recibido, aunque ningun comando lo nombre: HECHO" "HECHO" "$(estado snippet.paso_no_trabajado --transcript "$P/propia.jsonl")"
caso; ficha "Proximo paso: hacer el nuevo (p-a000000009)." "$SELLO"
tx "$P/propia.jsonl" "$SNIP" alta:p-a000000009
chk "uno que la sesion creo: HECHO" "HECHO" "$(estado snippet.paso_no_trabajado --transcript "$P/propia.jsonl")"
caso; ficha "Proximo paso: rotar llaves IAM (p-a000000002)." "$SELLO"
tx "$P/propia.jsonl" "$SNIP" alta-solape:p-a000000009,p-a000000002
chk "el ajeno que solo nombra el AVISO de solape de un alta: SALTADO" "SALTADO" "$(estado snippet.paso_no_trabajado --transcript "$P/propia.jsonl")"
caso; ficha "Proximo paso: hacer el nuevo (p-a000000009)." "$SELLO"
tx "$P/propia.jsonl" "$SNIP" alta-solape:p-a000000009,p-a000000002
chk "el que el alta imprimio, con AVISO de solape: HECHO" "HECHO" "$(estado snippet.paso_no_trabajado --transcript "$P/propia.jsonl")"
caso; ficha "Proximo paso: otra pieza (p-a000000004)." "$SELLO\nhilo_planes: plan-consolidacion"
tx "$P/propia.jsonl" "$SNIP" plan:plan-consolidacion
chk "uno de un plan que la sesion edito: HECHO" "HECHO" "$(estado snippet.paso_no_trabajado --transcript "$P/propia.jsonl")"
caso; ficha "Proximo paso: rotar llaves IAM (p-a000000002)." "$SELLO" 2026-11-10
tx "$P/propia.jsonl" "$SNIP" toca:p-a000000001
chk "ficha anterior al corte: sigue de aviso (POR-DISEÑO) y como antes (lo recibio)" "HECHO" "$(estado snippet.paso_no_trabajado --transcript "$P/propia.jsonl" --hoy 2026-11-10)"
caso; ficha "Proximo paso: migrar el siguiente grupo (p-a000000001)." "$SELLO"
tx "$P/propia.jsonl" "$SNIP"
tx "$P/otra.jsonl" 'sigue con los secretos' accion:p-a000000001
chk "otra ventana viva corrio comandos con el paso: SALTADO" "SALTADO" "$(estado snippet.paso_otra_ventana --transcript "$P/propia.jsonl")"
ficha "Proximo paso: ninguno — lo lleva otra sesion." "$SELLO"
chk "y la salida que pide, ninguno — lo lleva otra sesion, la acepta snippet.hilo (ronda 1 del adversario)" "HECHO" "$(estado snippet.hilo --transcript "$P/propia.jsonl")"
# F5 del plan de hilos: la salida que pide ahora es la linea de estado, sin bloque.
ficha "x" "$SELLO"
python3 -I - "$M/sessions/$F.md" <<'PY'
import re, sys
p = sys.argv[1]; t = open(p, encoding="utf-8").read()
t = re.sub(r"(## Como retomar\n\n)```.*?```", r"\1Lo lleva otra sesión — demo: migrar el siguiente grupo (p-a000000001) en [[sessions/2026-11-11-otra]].", t, flags=re.S)
open(p, "w", encoding="utf-8").write(t)
PY
chk "y la linea de estado que pide desde F5, Lo lleva otra sesion, tambien la acepta snippet.hilo" "HECHO" "$(estado snippet.hilo --transcript "$P/propia.jsonl")"
chk "y snippet.proximo_paso la toma por el caso 5" "HECHO" "$(estado snippet.proximo_paso --transcript "$P/propia.jsonl")"
ficha "Proximo paso: ninguno — no queda trabajo de este hilo." "$SELLO"
rm -f "$P/otra.jsonl"
# F4 de plan-tomado-por: lo que el Step 8a2 avisa (`.tomados.json`) lo acepta tambien snippet.hilo,
# aunque la otra ventana no haya corrido ningun comando con el id (solo lo recibio en un prompt).
tomar() {   # tomar SESION HORAS_ATRAS: marca p-a000000001 para SESION en el HOME de prueba
  HOME="$T/casa" python3 -I - "$BIN" "$M" "$1" "$2" <<'PY'
import json, os, sys, time
sys.path.insert(0, sys.argv[1])
import tomados
r = tomados.ruta_marcas(sys.argv[2]); os.makedirs(os.path.dirname(r), exist_ok=True)
t = time.time() - float(sys.argv[4]) * 3600
json.dump({"p-a000000001": [{"sesion": sys.argv[3], "nombre": "otra", "desde": t, "ultimo": t}]}, open(r, "w"))
PY
}
hilo_tomado() { HOME="$T/casa" estado snippet.hilo --transcript "$P/propia.jsonl"; }
ficha "Proximo paso: ninguno — lo lleva otra sesion." "$SELLO\nsession_id: s-propia"
tomar s-otra 0
chk "marcado por otra ventana viva en .tomados.json: snippet.hilo lo acepta" "HECHO" "$(hilo_tomado)"
tomar s-propia 0
chk "la marca de la propia sesion no libra: SALTADO" "SALTADO" "$(hilo_tomado)"
tomar s-otra 5
chk "la marca de una sesion muerta no libra: SALTADO" "SALTADO" "$(hilo_tomado)"
rm -rf "$T/casa"
ficha "Proximo paso: ninguno — no queda trabajo de este hilo." "$SELLO"
chk "sin la otra ventana, ese ninguno sigue tapando el paso recibido: SALTADO" "SALTADO" "$(estado snippet.hilo --transcript "$P/propia.jsonl")"
caso; ficha "Proximo paso: migrar el siguiente grupo (p-a000000001)." "$SELLO" 2026-11-10
tx "$P/propia.jsonl" "$SNIP"
tx "$P/otra.jsonl" 'sigue con los secretos' accion:p-a000000001
chk "ficha anterior al corte: otra ventana sigue de aviso" "POR-DISEÑO" "$(estado snippet.paso_otra_ventana --transcript "$P/propia.jsonl" --hoy 2026-11-10)"

echo "== 5. print-pendiente-opcional.py: sin ➕; el 🔔 no es paso del hilo =="
caso
pend Media p-a00000000a "vencido de otro plan" 2026-10-01-otra " — _revisar: 2026-10-01_"
python3 - "$M/sessions/$F.md" <<'PY'
import re, sys
p = sys.argv[1]
ficha = ("---\ntype: session\ndate: 2026-11-11\n---\n# Demo\n\n## Pendientes\n- Ninguno\n\n"
         "## Como retomar\n\nNinguno — no queda trabajo de este hilo.\n\n## Related\n- [[_pendientes]]\n")
open(p, "w", encoding="utf-8").write(ficha)
PY
chk "snippet ninguno con un vencido de otro plan: no imprime nada" "" "$(python3 "$BIN/print-pendiente-opcional.py" "$M/sessions/$F.md" --hoy 2026-11-11)"
pend Media p-a00000000b "vence hoy" 2026-10-01-otra " — _revisar: 2026-11-11_"
chk "el 🔔 dice que es recordatorio del proyecto, no paso de este hilo" "1" "$(python3 "$BIN/print-pendiente-opcional.py" "$M/sessions/$F.md" --hoy 2026-11-11 | grep -c '^🔔 Vence hoy — recordatorio del proyecto, no es paso de este hilo')"

echo "RESULT: pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
