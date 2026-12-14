#!/bin/bash
# Prueba de F4 del plan de hilos (H3 etapa 1, p-50866d76cb): `stamp-hilo.py` escribe en la ficha
# `hilo_objetivo`, la primera orden de una sesion que NO arranco con `Retomamos:`, segun la tabla
# de primera orden aprobada por el usuario el 2026-12-02 (research diseno-cierre-hilos-f3, §5):
#
#   orden libre                    -> el primer mensaje del humano, en una linea y recortado
#   /comando <texto>               -> el texto del argumento, no el comando
#   /comando Retomamos: …          -> nada: manda `hilo_paso` (el sello de siempre)
#   mensaje de bandeja con su id   -> «bandeja: <tema> (<id>)», o «bandeja: <id>» sin tema
#   comando de mantenimiento solo  -> el comando (`/triage-3t`)
#   comando local (`/clear`)       -> se salta; cuenta el siguiente mensaje
#   mensaje de otra sesion         -> «de <remitente>: <pedido>»
#
# No pisa un valor ya puesto, y un re-checkpoint no lo duplica. El valor va entre comillas dobles
# en UNA linea: un primer mensaje con una linea `---` no puede cortar el frontmatter.
# Fixtures sinteticos: sin ids de sesion, pendientes, dominios ni nombres reales (p-1125570a31).
#
# Uso: test-hilo-objetivo.sh   (exit 0 = todo verde)
set -u
BIN="$(cd "$(dirname "$0")" && pwd)"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
pass=0; fail=0
chk() { if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "  ok  $1"; else fail=$((fail+1)); echo "  FALLA $1: esperaba '$2', salio '$3'"; fi; }
unset CLAUDE_CODE_SESSION_ID CLAUDE_PROJECT_DIR

M="$T/memory"
FICHA="$M/sessions/2026-10-14-hoy.md"

# ficha [FRONTMATTER-EXTRA]: la ficha de la sesion, con un `## Como retomar` cualquiera.
ficha() {
  rm -rf "$M"; mkdir -p "$M/sessions"
  printf -- '---\ntype: index\n---\n# Pendientes\n\n## Alta prioridad\n\n## Media prioridad\n\n## Baja prioridad\n' > "$M/_pendientes.md"
  python3 - "$FICHA" "${1:-}" <<'PY'
import sys
p, fm = sys.argv[1], sys.argv[2].replace("\\n", "\n")
open(p, "w", encoding="utf-8").write(
    "---\ntype: session\ndate: 2026-10-14\n" + (fm + "\n" if fm else "") + "---\n# Demo\n\n"
    "## Contexto\nalgo\n\n## Como retomar\n\n```\nRetomamos: demo.\n\nProximo paso: algo (p-a000000001).\n```\n\n"
    "## Related\n- [[_pendientes]]\n")
PY
}

# trans JSON: la transcripcion. JSON es una lista de mensajes de usuario; cada uno es
# {"t": texto} (mensaje humano), {"meta": texto} (isMeta), {"peer": [remitente, cuerpo]} o
# {"res": texto} (un tool_result), {"res": [tool_use_id, texto]} o {"use": [tool_use_id, input]}
# (un tool_use del agente). Despues de todos, el agente ESCRIBE la ficha con Write.
trans() {
  python3 - "$T/t.jsonl" "$1" <<'PY'
import json, sys
ruta, msgs = sys.argv[1], json.loads(sys.argv[2])
ts = "2026-10-14T15:00:00Z"
with open(ruta, "w", encoding="utf-8") as fh:
    w = lambda d: fh.write(json.dumps(d) + "\n")
    w({"type": "permission-mode", "permissionMode": "auto"})
    for m in msgs:
        if "t" in m:
            w({"type": "user", "message": {"role": "user", "content": m["t"]}, "timestamp": ts})
        elif "meta" in m:
            w({"type": "user", "isMeta": True, "message": {"role": "user", "content": m["meta"]}, "timestamp": ts})
        elif "peer" in m:
            de, cuerpo = m["peer"]
            w({"type": "user", "isMeta": True, "timestamp": ts,
               "origin": {"kind": "peer", "from": "uds:/x.sock", "name": de, "body": cuerpo},
               "message": {"role": "user", "content": "Another Claude session sent a message:\n"
                           f'<cross-session-message from="uds:/x.sock" from-name="{de}" from-mode="prompting">\n'
                           + cuerpo + "\n</cross-session-message>"}})
        elif "handback" in m:
            w({"type": "user", "isMeta": True, "timestamp": ts,
               "origin": {"kind": "peer", "from": "a1", "handback": True, "body": m["handback"]},
               "message": {"role": "user", "content": "Another Claude session sent a message:\n<agent-message from=\"a1\">\n" + m["handback"] + "\n</agent-message>"}})
        elif "use" in m:
            uid, entrada = m["use"]
            w({"type": "assistant", "timestamp": ts, "message": {"content": [
                {"type": "tool_use", "id": uid, "name": "Bash", "input": entrada}]}})
        elif "res" in m:
            uid, txt = m["res"] if isinstance(m["res"], list) else ("t1", m["res"])
            w({"type": "user", "timestamp": ts, "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": uid, "content": txt}]}})
    w({"type": "assistant", "timestamp": "2026-10-14T15:10:00Z", "message": {"content": [
        {"type": "tool_use", "name": "Write", "input": {"file_path": "/p/memory/sessions/2026-10-14-hoy.md", "content": "x"}}]}})
PY
}
stamp() { python3 "$BIN/stamp-hilo.py" "$FICHA" --transcript "$T/t.jsonl" 2>/dev/null; }
# obj: el valor de hilo_objetivo, leido como YAML de comillas dobles (= JSON); vacio si no hay.
# PYTHONIOENCODING en obj y en el chequeo del recorte: en Windows el stdout de python a una tuberia
# sale en cp1252 y el … llegaba como un byte suelto (platforms de 2.74.0).
obj() {
  PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python3 - "$FICHA" <<'PY'
import json, sys
t = open(sys.argv[1], encoding="utf-8").read()
fm = t[3:t.find("\n---", 3)]
ls = [l for l in fm.splitlines() if l.startswith("hilo_objetivo:")]
print("\n".join(json.loads(l.split(":", 1)[1].strip()) for l in ls))
PY
}
nobj() { grep -c '^hilo_objetivo:' "$FICHA"; }
CMD() { printf '<command-message>%s</command-message>\n<command-name>/%s</command-name>\n<command-args>%s</command-args>' "$1" "$1" "$2"; }

echo "== 1. orden libre: el primer mensaje, en una linea =="
ficha; trans "$(python3 -c 'import json; print(json.dumps([{"meta": "<system-reminder>x</system-reminder>"}, {"t": "arregla el webhook   de prueba\nque falla desde ayer"}, {"t": "y otra cosa despues"}]))')"
OUT=$(stamp)
chk "la salida de siempre (stdout no cambia)" "sellado=0 motivo=la-sesion-no-arranco-con-Retomamos" "$OUT"
chk "hilo_objetivo es el primer mensaje, espacios colapsados" "arregla el webhook de prueba que falla desde ayer" "$(obj)"

echo "== 2. comando con texto: el argumento, no el comando =="
ficha; trans "$(python3 -c 'import json,sys; print(json.dumps([{"t": sys.argv[1]}]))' "$(CMD goalspec:interview 'revisa la alerta de memoria del servidor demo')")"
stamp >/dev/null
chk "hilo_objetivo es el argumento del comando" "revisa la alerta de memoria del servidor demo" "$(obj)"

echo "== 3. Retomamos: no escribe hilo_objetivo; sella hilo_paso como siempre =="
ficha; trans "$(python3 -c 'import json; print(json.dumps([{"t": "Retomamos: demo.\n\nProximo paso: seguir con la pieza (p-a000000002)."}]))')"
chk "sella el paso" "sellado=1 motivo=sellada" "$(stamp)"
chk "sin hilo_objetivo" "0" "$(nobj)"
ficha; trans "$(python3 -c 'import json,sys; print(json.dumps([{"t": sys.argv[1]}]))' "$(CMD goalspec:interview 'Retomamos: demo. Proximo paso: x (p-a000000002).')")"
stamp >/dev/null
chk "/comando Retomamos: tampoco" "0" "$(nobj)"

echo "== 4. comando de mantenimiento sin texto: el comando =="
ficha; trans "$(python3 -c 'import json,sys; print(json.dumps([{"t": sys.argv[1]}]))' "$(printf '<command-message>triage-3t</command-message>\n<command-name>/triage-3t</command-name>')")"
stamp >/dev/null
chk "hilo_objetivo es /triage-3t" "/triage-3t" "$(obj)"

ficha; trans "$(python3 -c 'import json,sys; print(json.dumps([{"t": sys.argv[1]}, {"t": sys.argv[2]}]))' "$(printf '<command-message>goalspec:interview</command-message>\n<command-name>/goalspec:interview</command-name>')" "$(CMD goalspec:interview 'revisa el error 524 del cliente demo')")"
stamp >/dev/null
chk "otro comando sin texto se salta: cuenta la orden siguiente" "revisa el error 524 del cliente demo" "$(obj)"
ficha; trans "$(python3 -c 'import json,sys; print(json.dumps([{"t": sys.argv[1]}]))' "$(printf '<command-message>review</command-message>\n<command-name>/review</command-name>')")"
stamp >/dev/null
chk "y si no llega otra, queda el comando" "/review" "$(obj)"

echo "== 5. comando local (/clear) se salta: cuenta el siguiente mensaje =="
ficha; trans "$(python3 -c 'import json,sys; print(json.dumps([{"meta": "<local-command-caveat>Caveat</local-command-caveat>"}, {"t": sys.argv[1]}, {"t": "mide el disco del servidor demo"}]))' "$(CMD clear '')")"
stamp >/dev/null
chk "salta /clear" "mide el disco del servidor demo" "$(obj)"

ficha; trans "$(python3 -c 'import json,sys; print(json.dumps([{"meta": "<local-command-caveat>Caveat</local-command-caveat>"}, {"t": sys.argv[1]}, {"t": "mide el disco del servidor demo"}]))' "$(CMD model 'opus')")"
stamp >/dev/null
chk "un comando local con texto tambien se salta" "mide el disco del servidor demo" "$(obj)"

echo "== 6. mensaje de otra sesion: el pedido y su remitente =="
ficha; trans "$(python3 -c 'import json; print(json.dumps([{"meta": "<system-reminder>nombre</system-reminder>"}, {"peer": ["sesion-demo", "Pedido: un usuario de solo lectura para la tabla demo."]}, {"t": "si, hazlo"}]))')"
stamp >/dev/null
chk "de <remitente>: <pedido>" "de sesion-demo: Pedido: un usuario de solo lectura para la tabla demo." "$(obj)"
ficha; trans "$(python3 -c 'import json; print(json.dumps([{"handback": "[Subagent hand-back] informe"}, {"meta": "<task-notification>x</task-notification>"}, {"t": "<task-notification>\n<task-id>b1</task-id>\n</task-notification>"}, {"t": "revisa el log demo"}]))')"
stamp >/dev/null
chk "un hand-back de subagente o un task-notification no es la primera orden" "revisa el log demo" "$(obj)"

echo "== 7. bandeja: por el id del mensaje, con su tema si la sesion lo leyo =="
ID=2026-10-14-ana-0a1b2c3d
ficha; trans "$(python3 -c 'import json,sys; i=sys.argv[1]; print(json.dumps([{"t": "revisa https://bandeja.ejemplo.invalid/m/"+i+" en bandeja"}, {"res": "-rw-r----- 1 x y 10 Oct 14 /srv/memory/comms/"+i+".md\n---\nbandeja_para: ana\nbandeja_tema: tema-demo\nbandeja_resumen: algo\n---\ncuerpo"}]))' "$ID")"
stamp >/dev/null
chk "bandeja con tema e id: bandeja: <tema> (<id>)" "bandeja: tema-demo ($ID)" "$(obj)"
ficha; trans "$(python3 -c 'import json,sys; print(json.dumps([{"t": "revisa en bandeja "+sys.argv[1]}]))' "$ID")"
stamp >/dev/null
chk "sin tema leido: bandeja: <id>" "bandeja: $ID" "$(obj)"
ficha; trans "$(python3 -c 'import json; print(json.dumps([{"t": "p-a000000003: **Esperando respuesta por bandeja: algo demo** revisar"}]))')"
stamp >/dev/null
chk "la palabra bandeja sin id es orden libre" "p-a000000003: **Esperando respuesta por bandeja: algo demo** revisar" "$(obj)"

ficha; trans "$(python3 -c 'import json,sys; print(json.dumps([{"t": "revisa el buzon https://h.ejemplo.invalid/m/"+sys.argv[1]}]))' "$ID")"
stamp >/dev/null
chk "el enlace /m/<id> sin la palabra bandeja tambien es bandeja" "bandeja: $ID" "$(obj)"

echo "== 7b. bandeja: el tema llega en la respuesta de la herramienta que leyo el mensaje (p-bc86e28041) =="
# Medido en 18 sesiones reales: en 7 el `<id>.md` iba en el tool_use (un `cat` por SSH) y el
# `bandeja_tema` en su tool_result, que no repite el id, o lo repite DESPUES del frontmatter.
OTRO=2026-10-14-ana-9f8e7d6c
# bt CASO: escribe la transcripcion del caso CASO (la orden de bandeja + lo que leyo la sesion).
bt() {
  ficha; trans "$(python3 - "$1" "$ID" "$OTRO" <<'PY'
import json, sys
caso, i, o = sys.argv[1:]
fm = lambda tema: "---\nbandeja_para: ana\nbandeja_tema: " + tema + "\nbandeja_resumen: algo\n---\ncuerpo\n"
orden = {"t": "revisa en bandeja " + i}
cat = lambda *ids: {"command": "ssh h 'cat " + "; echo ===; cat ".join("/srv/memory/comms/" + x + ".md" for x in ids) + "'"}
casos = {
  # el id solo en el tool_use; la respuesta trae dos frontmatter del mismo hilo, mismo tema
  "uso":       [orden, {"use": ["u1", cat(i, o)]}, {"res": ["u1", fm("tema-uso") + "===\n" + fm("tema-uso")]}],
  # la respuesta cita `<id>.md` DESPUES de su frontmatter (el tema va antes del id)
  "antes":     [orden, {"use": ["u1", cat(i)]}, {"res": ["u1", fm("tema-antes") + "ver /srv/memory/comms/" + i + ".md\n"]}],
  # el tool_use arma el nombre con una variable ($f.md): el id sale en la respuesta, en `=== <id>`
  "seccion":   [orden, {"use": ["u1", {"command": "for f in " + o + " " + i + "; do echo \"=== $f\"; cat $D/$f.md; done; grep -m3 ^bandeja_para: $D/" + o + ".md"}]},
                {"res": ["u1", "=== " + o + "\n" + fm("tema-otro") + "=== " + i + "\n" + fm("tema-mio")]}],
  # el tool_use nombra el archivo con comodin (`<id>*.md`) y una linea suelta separa ruta y frontmatter
  "comodin":   [orden, {"use": ["u1", {"command": "ssh h 'f=$(ls /srv/memory/comms/" + i + "*.md); echo RUTA $f; stat -c %U $f; cat $f'"}]},
                {"res": ["u1", "RUTA /srv/memory/comms/" + i + ".md\nana\n" + fm("tema-comodin")]}],
  # lectura con la herramienta Read: cada linea lleva su numero delante
  "read":      [orden, {"use": ["u1", {"file_path": "/srv/memory/comms/" + i + ".md"}]},
                {"res": ["u1", "     1→---\n     2→bandeja_para: ana\n     3→bandeja_tema: tema-read\n     4→---\n"]}],
  # dos archivos con temas distintos: el tema que ocupa el lugar del id entre los archivos leidos
  "orden":     [orden, {"use": ["u1", cat(o, i)]}, {"res": ["u1", fm("tema-otro") + "===\n" + fm("tema-mio")]}],
  # el archivo del id no trae tema y el otro si: los temas no cuadran con los archivos, no adivina
  "falta":     [orden, {"use": ["u1", cat(o, i)]}, {"res": ["u1", fm("tema-otro") + "===\n---\nbandeja_para: ana\n---\n"]}],
  # un listado `<id> | bandeja_tema: X | n` (medido en una sesion real): el de la linea del id
  "listado":   [orden, {"use": ["u1", {"command": "for f in " + o + " " + i + "; do echo \"$f | $(grep -m1 ^bandeja_tema: $f.md)\"; done"}]},
                {"res": ["u1", o + " | bandeja_tema: tema-otro | 5566\n" + i + " | bandeja_tema: tema-mio | 2238\n"]}],
  # el listado precedido por el frontmatter de OTRO archivo (sonda del revisor): manda la linea del id
  "sonda":     [orden, {"use": ["u1", {"command": "for f in " + o + " " + i + "; do echo; done; grep -m5 ^bandeja_tema: " + o + ".md"}]},
                {"res": ["u1", "bandeja_tema: tema-otro\n" + o + " | bandeja_tema: tema-otro\n" + i + " | sin tema\n"]}],
  # el id citado en prosa y debajo el frontmatter de OTRO mensaje (medido: 3 errores reales)
  "prosa":     [orden, {"res": ["u9", "/srv/memory/comms/" + i + ".md\nEs solo una consulta.\n" + fm("tema-del-otro")]}],
  # el id citado en una frase de una lista, justo antes del frontmatter de otro archivo
  "mencion":   [orden, {"res": ["u9", "- comms/" + i + " — el OK del responsable — solo aviso\n" + fm("tema-del-otro")]}],
  # el tool_use nombra OTRO archivo; el id sale de otra orden de la misma llamada (un grep local)
  "nombra":    [orden, {"use": ["u1", {"command": "grep -o comms/x _pendientes.md; ssh h 'grep -m4 ^bandeja_ /srv/memory/comms/" + o + ".md'"}]},
                {"res": ["u1", "comms/" + i + "\n" + fm("tema-del-otro")]}],
  # frontmatter aplanado en la linea del id: el tema es una palabra, no el resto de la linea
  "aplanado":  [orden, {"res": ["u9", i + ".md: bandeja_tema: tema-plano bandeja_agente: demo\n"]}],
  # un tema al principio de linea y otro dentro de una linea: no cuadran con el archivo leido
  "mezcla":    [orden, {"use": ["u1", cat(i)]}, {"res": ["u1", "bandeja_tema: tema-otro\n" + o + " | bandeja_tema: tema-otro\n"]}],
  # un tool_result de OTRA herramienta (que no nombro el id, aunque mencione bandeja_tema) no presta
  # su tema
  "ajeno":     [orden, {"use": ["u1", cat(i)]}, {"res": ["u1", "sin frontmatter\n"]},
                {"use": ["u2", {"command": "grep -A3 bandeja_tema /srv/memory/comms/" + o + ".md"}]},
                {"res": ["u2", fm("tema-ajeno")]}],
  # entre el id y el tema hay otro id de bandeja: el tema es del otro, no de este
  "entre":     [orden, {"res": ["u9", "/srv/memory/comms/" + i + ".md\n/srv/memory/comms/" + o + ".md\n" + fm("tema-del-otro")]}],
  # un separador `=== <otro id>` entre el id y el tema: el tema es del otro
  "separador": [orden, {"res": ["u9", "=== " + i + "\n=== " + o + "\n" + fm("tema-del-otro")]}],
  # bucle sin id literal; el id solo sale en el bandeja_responde_a de OTRO mensaje (sonda del revisor)
  "campo":     [orden, {"use": ["u1", {"command": "for f in $L; do cat $f; done"}]},
                {"res": ["u1", "---\nbandeja_responde_a: " + i + ".md\nbandeja_tema: tema-otro\n---\n"]}],
  # su propio frontmatter cita otro id en bandeja_responde_a ANTES del tema: sigue siendo suyo
  "responde":  [orden, {"res": ["u9", "=== " + i + "\n---\nbandeja_responde_a: " + o + ".md\nbandeja_tema: tema-mio\n---\n"]}],
}
print(json.dumps(casos[caso]))
PY
)"
  stamp >/dev/null
}
bt uso;     chk "id en el tool_use, tema en su tool_result" "bandeja: tema-uso ($ID)" "$(obj)"
bt antes;   chk "tema antes del <id>.md en la misma respuesta" "bandeja: tema-antes ($ID)" "$(obj)"
bt seccion; chk "nombre armado con variable: el tema que sigue a === <id>" "bandeja: tema-mio ($ID)" "$(obj)"
bt comodin; chk "archivo nombrado con comodin <id>*.md" "bandeja: tema-comodin ($ID)" "$(obj)"
bt read;    chk "lectura con Read (lineas numeradas)" "bandeja: tema-read ($ID)" "$(obj)"
bt orden;   chk "dos archivos: el tema del lugar del id" "bandeja: tema-mio ($ID)" "$(obj)"
bt falta;   chk "el archivo del id sin tema: no presta el del otro" "bandeja: $ID" "$(obj)"
bt listado; chk "listado id | bandeja_tema: el de la linea del id" "bandeja: tema-mio ($ID)" "$(obj)"
bt sonda;   chk "listado tras el frontmatter de otro archivo: sin tema" "bandeja: $ID" "$(obj)"
bt prosa;   chk "prosa entre la cabecera del id y el frontmatter: sin tema" "bandeja: $ID" "$(obj)"
bt mencion; chk "id citado en una frase y luego el archivo de otro: sin tema" "bandeja: $ID" "$(obj)"
bt nombra;  chk "el tool_use leyo otro archivo: su frontmatter no es del id" "bandeja: $ID" "$(obj)"
bt aplanado; chk "frontmatter aplanado: el tema es una palabra" "bandeja: tema-plano ($ID)" "$(obj)"
bt mezcla;  chk "temas dentro de una linea que no cuadran: sin tema" "bandeja: $ID" "$(obj)"
bt ajeno;   chk "el tema de otra herramienta no se presta" "bandeja: $ID" "$(obj)"
bt entre;   chk "otro id entre el id y el tema: sin tema" "bandeja: $ID" "$(obj)"
bt separador; chk "separador === <otro id> en medio: sin tema" "bandeja: $ID" "$(obj)"
bt campo;   chk "id solo en el bandeja_responde_a de otro mensaje: sin tema" "bandeja: $ID" "$(obj)"
bt responde; chk "bandeja_responde_a de otro id en su frontmatter: su tema" "bandeja: tema-mio ($ID)" "$(obj)"
ficha; trans "$(python3 -c 'import json; print(json.dumps([{"t": "Proyecto: demo — /ruta/demo\nRetomamos: demo.\n\nProximo paso: algo (p-a000000002)."}]))')"
stamp >/dev/null
chk "un Retomamos: con la linea Proyecto: delante no lleva hilo_objetivo" "0" "$(nobj)"
# Desde 2.74.4 el sello ya acepta ese snippet y stamp-hilo no llega a primera_orden: se mira la
# funcion directa para que su rama `PROYECTO_RETOMAMOS` siga vigilada (mutacion objetivo-sin-proyecto).
chk "primera_orden tambien salta Proyecto: + Retomamos:" "NONE" "$(PYTHONUTF8=1 python3 -c 'import importlib.util,sys
s=importlib.util.spec_from_file_location("pa",sys.argv[1]); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
print(m.primera_orden(sys.argv[2]) or "NONE")' "$BIN/pendientes_afines.py" "$T/t.jsonl")"
ficha; trans "$(python3 -c 'import json,sys; print(json.dumps([{"t": sys.argv[1]}]))' "$(CMD goalspec:interview "Proyecto: demo
Retomamos: demo.

Proximo paso: algo (p-a000000002).")")"
chk "primera_orden: comando con Proyecto: + Retomamos: de argumento no es orden" "NONE" "$(PYTHONUTF8=1 python3 -c 'import importlib.util,sys
s=importlib.util.spec_from_file_location("pa",sys.argv[1]); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
print(m.primera_orden(sys.argv[2]) or "NONE")' "$BIN/pendientes_afines.py" "$T/t.jsonl")"

echo "== 8. no pisa un valor ya puesto; un re-checkpoint no lo duplica =="
ficha 'hilo_objetivo: "el de antes"'; trans '[{"t": "otra orden"}]'
stamp >/dev/null
chk "no pisa" "el de antes" "$(obj)"
ficha; trans '[{"t": "una orden"}]'
stamp >/dev/null; stamp >/dev/null
chk "una sola linea tras dos corridas" "1" "$(nobj)"
chk "y es la misma" "una orden" "$(obj)"

echo "== 9. el valor no rompe el frontmatter: ---, dos puntos, comillas, # y largo =="
ficha; trans "$(python3 -c 'import json; print(json.dumps([{"t": "mira esto:\n---\ntype: otra\n---\nclave: \"valor\" # no es comentario \\\\ fin"}]))')"
stamp >/dev/null
chk "valor en una linea, literal" 'mira esto: --- type: otra --- clave: "valor" # no es comentario \\ fin' "$(obj)"
chk "el frontmatter sigue siendo el de la ficha" "session|2026-10-14|1" "$(python3 - "$FICHA" "$BIN" <<'PY'
import importlib.util, sys
spec = importlib.util.spec_from_file_location("af", sys.argv[2] + "/pendientes_afines.py")
af = importlib.util.module_from_spec(spec); spec.loader.exec_module(af)
t = open(sys.argv[1], encoding="utf-8").read()
fm = af.frontmatter(t)
print(f"{fm.get('type')}|{fm.get('date')}|{t.count('## Como retomar')}")
PY
)"
ficha; trans "$(python3 -c 'import json; print(json.dumps([{"t": "x" * 500}]))')"
stamp >/dev/null
chk "recortado a 200 caracteres con …" "200|…" "$(obj | PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python3 -c 'import sys; v=sys.stdin.read().rstrip("\n"); print(f"{len(v)}|{v[-1]}")')"
ficha; trans "$(python3 -c 'import json; print(json.dumps([{"t": "orden \ud800 rara"}]))')"
OUT=$(python3 "$BIN/stamp-hilo.py" "$FICHA" --transcript "$T/t.jsonl" 2>&1 | tail -1)
chk "un surrogate suelto no tumba el sello" "sellado=0 motivo=la-sesion-no-arranco-con-Retomamos|1|0" "$OUT|$(nobj)|$(ls "$M/sessions" | grep -c stamp-tmp)"
ficha; trans "$(python3 -c 'import json; print(json.dumps([{"peer": ["sesion-demo", "   "]}, {"t": "la orden de verdad"}]))')"
stamp >/dev/null
chk "un mensaje de otra sesion vacio no corta la busqueda" "la orden de verdad" "$(obj)"

echo
echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
