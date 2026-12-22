import io, sys
# F1a (p2): el prefiltro y la cache de scan-secrets.py. Cada mutacion rompe una pieza que protege a
# un secreto de quedar sin mirar, y test-scan-secrets-cache.sh tiene que caer por su aserto.
#
# Uso: m_scan_secrets_cache.py <fichero> <mutacion>
# Cada sustitucion tiene que calzar EXACTAMENTE una vez; si no, imprime 0 -> SIN PROBAR.
M = {
    # 2.129.0: dir_estado lee HOME primero, como tomados.ruta_marcas (Windows: expanduser ignora HOME)
    "estado-sin-home": [('    home = os.environ.get("HOME") or os.path.expanduser("~")', '    home = os.path.expanduser("~")')],
    # Un literal necesario de menos en un patron: una coincidencia (ghr_...) se salta el prefiltro.
    "sin-literal-ghr": [
        ('("ghp_", "gho_", "ghu_", "ghs_", "ghr_"),', '("ghp_", "gho_", "ghu_", "ghs_"),')],
    "sin-literal-slack": [
        ('("xoxb-", "xoxa-", "xoxp-", "xoxr-", "xoxs-"),', '("xoxb-", "xoxa-", "xoxp-", "xoxr-"),')],
    # La I con punto, la i sin punto, la s larga y el signo Kelvin salen de _RAROS.
    "sin-raros-unicode": [
        ('_RAROS = re.compile("[\\u0130\\u0131\\u017f\\u212a]")', '_RAROS = re.compile("[\\u0130\\u0131]")')],
    # Un patron sin literal declarado ya no apaga el prefiltro: queda sin mirar.
    "patron-sin-literal-no-apaga": [
        ("    if not _PREFILTRO_COMPLETO:\n        return True\n", "    if False:\n        return True\n")],
    # La clave de cache pierde ctime_ns: touch -r / rsync -t esconden la edicion.
    "sin-ctime": [
        ("return [st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino]", "return [st.st_size, st.st_mtime_ns, st.st_ino]")],
    # Se cachea un archivo recien tocado.
    "sin-reciente": [
        ("return ahora - max(st.st_mtime, st.st_ctime) < CACHE_RECIENTE_S", "return False")],
    # La firma ya no incluye el codigo del script: cambiar un patron no invalida la cache.
    "firma-sin-codigo": [
        ("            h.update(f.read())\n", "            h.update(b\"\")\n")],
    # Una cache de otra version / de otra memoria se acepta.
    "cache-otra-version": [
        ('if d["v"] != firma or d["m"] != memoria or not', 'if d["m"] != memoria or not')],
    "cache-otra-memoria": [
        ('if d["v"] != firma or d["m"] != memoria or not', 'if d["v"] != firma or not')],
    # Un archivo con hallazgos tambien se guarda como "limpio".
    "cachea-hallazgos": [
        ("        files_hit += 1\n        total += len(file_findings)\n",
         "        files_hit += 1\n        total += len(file_findings)\n        if sig is not None:\n            limpios[rel_c] = sig\n")],
    # THREET_SCAN_CACHE=0 deja de apagar.
    "interruptor-ignorado": [
        ("    rapido = cache_activa()\n", "    rapido = True\n")],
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
