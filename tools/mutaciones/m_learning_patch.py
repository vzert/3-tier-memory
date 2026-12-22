import io, sys
# Guarda ambiguous de localizar_parche (2.69.3, p-effa16d8b6): con dos reglas que empiezan por el
# prefijo, learning.patch va a cuarentena y no escribe nada. La mutacion se queda con la primera
# que casa, y el aserto de la seccion 8 de test-learning-patch.sh tiene que caer.
# --seccion (2.78.0, p-f559de70c1), seccion 9: el titulo casa entero, la busqueda no sale de la
# seccion, Quick Reference/Topic Files/Related se rechazan y 'seccion' no va con 'topic'.
# Marcador <topic> (p-ea6b380abe), seccion 10: un 'nuevo' con '[[learnings/<topic>' se rechaza al
# emitir (mutar journal-emit.py) y al compactar (mutar journal-compact.py).
#
# Uso: m_learning_patch.py <fichero> <mutacion>
# Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF (regla 322).
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    "sin-guarda-ambiguous": [
        ("""        raise Quarantine(f"ambiguous: {len(hits)} reglas de {donde} empiezan por '{prefix[:40]}' — \"""",
         """        hits = hits[:1]; (f"ambiguous: {len(hits)} reglas de {donde} empiezan por '{prefix[:40]}' — \"""")],
    "seccion-titulo-prefijo": [
        ("             if l.startswith(\"## \") and l[3:].strip().lower() == t.lower()]",
         "             if l.startswith(\"## \") and l[3:].strip().lower().startswith(t.lower())]")],
    "seccion-todo-el-fichero": [
        ("        start, end = seccion_indice(lines, p[\"seccion\"])",
         "        start, end = seccion_indice(lines, p[\"seccion\"]); start, end = 0, len(lines)")],
    "seccion-sin-vetadas": [
        ("        if t.lower().startswith(pre):", "        if False and t.lower().startswith(pre):")],
    "seccion-con-topic": [
        ("            if qp or p.get(\"topic\"):", "            if qp:")],
    "nuevo-marcador-emisor": [
        ("        mal = jc.problema_nuevo(a.nuevo, \"--nuevo\")", "        mal = None")],
    "nuevo-marcador-compactador": [
        ("        mal = problema_nuevo(p[\"nuevo\"], \"'nuevo'\")", "        mal = None")],
}

p, nombre = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""
if nombre not in M:
    print(f"0 mutacion desconocida: {nombre}")
    sys.exit(0)
with io.open(p, encoding="utf-8", newline="") as fh:
    s = fh.read()
n = 0
for viejo, nuevo in M[nombre]:
    c = s.count(viejo)
    if c != 1:
        print(f"0 sustituciones (el patron aparece {c} veces)")
        sys.exit(0)
    s = s.replace(viejo, nuevo)
    n += 1
with io.open(p, "w", encoding="utf-8", newline="") as fh:
    fh.write(s)
print(f"{n} sustituciones")
