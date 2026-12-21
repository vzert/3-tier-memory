import io, sys
# Compactador rapido (F1a): journal-compact.py lee las filas mensuales con `monthly_rows(solo=pid)`,
# guarda `_colkey` en una cache y calcula `primer_bloque_abierto` una vez por fichero;
# learnings-migracion.py se lo pasa a `regla_reescribible`. Cada mutacion rompe una de esas piezas
# de forma que la salida CAMBIA (quitar `solo=pid` sin mas no cambia nada: solo hace mas lento) y su
# suite (test-monthly-rows-solo.sh o test-regla-reescribible.sh) tiene que caer.
#
# Uso: m_compact_rapido.py <fichero> <mutacion>
# Patrones de una sola linea, sin "\n": el checkout de Windows trae CRLF (regla 322).
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    # journal-compact.py, filas mensuales
    "solo-solo-prefijo": [
        ('if solo is not None and solo not in line:', 'if solo is not None and solo not in line[:40]:')],
    "solo-exige-forma": [
        ('if solo is not None and solo not in line:',
         'if solo is not None and ("_id: " + solo) not in line:')],
    "find-solo-otro-id": [
        ('monthly_rows(lines, solo=pid)', 'monthly_rows(lines, solo=pid.upper())')],
    "cita-solo-otro-id": [
        ('monthly_rows(read_lines(os.path.join(d, fn)), solo=pid)',
         'monthly_rows(read_lines(os.path.join(d, fn)), solo=pid.upper())')],
    "colkey-conserva-marcas": [
        ('if not t.isascii():', 'if False:')],
    "colkey-cache-por-largo": [
        ('_COLKEY_CACHE.get(cell)', '_COLKEY_CACHE.get(len(cell or ""))'),
        ('_COLKEY_CACHE[cell] = r', '_COLKEY_CACHE[len(cell or "")] = r')],
    # journal-compact.py, primer bloque
    "primer-bloque-igual": [
        ('    if primer_bloque < i:', '    if primer_bloque <= i:')],
    "primer-bloque-ultimo": [
        ('    for k, x in enumerate(lines):', '    for k, x in reversed(list(enumerate(lines))):')],
    # learnings-migracion.py
    "migracion-bloque-cero": [
        ('primer_bloque=pb)', 'primer_bloque=0)')],
    "migracion-bloque-de-seccion": [
        ('pb = jc.primer_bloque_abierto(lineas)', 'pb = jc.primer_bloque_abierto(lineas[s0:])')],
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
