# tools/bench — banco de comparación y de tiempos

Para qué sirve: probar que un cambio al plugin da la **misma salida** que la versión anterior (`ident.py`,
`fuzz_secrets.py`) y que es **más rápido** (`hooks_paired.py`), con un comando por medición y sin datos de nadie.
Las memorias reales son privadas y este repo es público: `mkfixture.py` fabrica memorias sintéticas con la forma de
las reales.

Requisitos: `python3` (3.8 o más), `git` (opcional: sin él `mkfixture.py` no crea el repo y `ident.py` funciona igual).
Todo corre sobre copias, con `HOME` propio. Nada toca tu `HOME`, tu `~/.claude` ni la memoria que pasas en `--mem`.

Los scripts fijan UTF-8 por dentro (`python3 -I` ignora `PYTHONUTF8`): funcionan igual con `python3 -I tools/bench/ident.py ...`.

## Variables que se usan abajo

```bash
ORIG=/ruta/al/plugin/de/referencia      # carpeta que tiene bin/ (p. ej. una versión de la caché del plugin)
NEW=plugins/3-tier-memory               # el plugin a comprobar
export THREET_BENCH_DIR=/tmp/threet-bench   # carpeta de trabajo; sin ella se usa un temporal propio que se borra al salir
B=$THREET_BENCH_DIR
LOCK=$B/bench.lock                      # candado para que dos cronometrajes no se pisen (solo tiempos)
```

`THREET_BENCH_DIR` es la única ruta que el banco lee; no hay rutas fijas. `--keep` conserva la carpeta temporal.

## 1. Memorias de prueba (`mkfixture.py`)

```bash
for T in S M L XL; do python3 tools/bench/mkfixture.py $T $B/fx/$T --plugin $ORIG; done
python3 tools/bench/mkfixture.py --list          # parámetros de cada tamaño
```

`SIZE OUT`: `OUT` queda como **raíz de proyecto** (`OUT/memory/...`, más `OUT/.git`). Es lo que se pasa a `--mem`.
Las fechas del contenido son relativas a `--hoy` (defecto: hoy; algunos pendientes llevan `_revisar:` con hora, solo fecha o `9999-12-31`). Con `--hoy AAAA-MM-DD` y el mismo `--seed` salen los mismos bytes: congélala si quieres repetir. `ident.py` y `hooks_paired.py` también aceptan `--hoy` para lo que generan (eventos, pendientes plantados). `--plugin` sella `fingerprints.json` con el compactador de esa versión (si no, el primer
arranque lo escribe). `--events N` deja N eventos en `.journal/pending/`. `--no-git` omite el repo.

| Tamaño | Forma que reproduce | Qué la hace lenta |
|---|---|---|
| S | 4 fichas, 10 pendientes, 1 mensual | nada: camino de referencia |
| M | 256 fichas, 34 k líneas `.md`, 11 mensuales (~550 filas), 2 400 eventos en `applied/` | `_colkey` del compactador |
| L | 940 fichas, 113 k líneas `.md`, 7 mensuales (~1 650 filas), 9 700 eventos en `applied/`, 61 temas | `scan-secrets` (bytes y líneas) |
| XL | 113 k líneas `.md`, 554 temas, `_learnings.md` de ~470 KB (500 filas de Topic Files, 220 del Quick Reference) | `regla_reescribible` (O(n²)) |

Calibración: en las tres piezas que más pesan, un tamaño sintético queda a ±30 % del tiempo de una memoria real de
la misma forma (`scan-secrets --count`, `learnings-migracion --aviso`, `journal-compact` por evento). Si cambias los
parámetros de `SIZES`, repite la comparación antes de fiarte de los tiempos.

## 2. Equivalencia (`ident.py`)

Corre el script original y el nuevo sobre la **misma** copia reiniciada y compara stdout, stderr, código de salida,
todo el árbol (proyecto sin `.git`, HOME y TMPDIR: contenido, modo, enlaces) y qué archivos reescribió cada uno.
Una diferencia imprime el diff del archivo o de la salida.

```bash
python3 tools/bench/ident.py --list                                   # todos los casos
python3 tools/bench/ident.py --orig $ORIG --new $NEW --mem $B/fx/S --plant --twice --warm   # todos los casos, S
python3 tools/bench/ident.py --orig $ORIG --new $NEW --mem $B/fx/XL --plant --twice --warm --case scan-count,scan-dry,scan-apply
python3 tools/bench/ident.py --orig $ORIG --new $NEW --mem $B/fx/L --case session-start --plant --twice --warm
python3 tools/bench/ident.py --orig $ORIG --new $NEW --mem $B/fx/M --case scan-apply --plant --twice --warm \
        --env-new THREET_SCAN_CACHE=0                                 # el interruptor de vuelta atrás da lo de hoy
```

Casos: `scan-count`, `scan-dry`, `scan-apply` (scan-secrets), `compact`, `compact-quiet`, `compact-drift`
(journal-compact), `migracion-aviso` (learnings-migracion --aviso), `repair-dualwrite`, `repair-dualwrite-apply`,
`session-start` (+ `-clear`, `-resume`, `-eventos`; el hook completo por `sh -c`, como `hooks.json`).
Desde 2.129.0 (fase F2), hooks con payload propio: `reinject-*` (rule-reinject-count y -nudge: senuelos,
orden de claves, ids raros), `drift-*` (journal-drift-nudge: archivos que no son indices, indice borrado,
`fingerprints.json` vacio, `{}`, truncado, invalido, CRLF), `recall`, `recall-build` y `recall-rebuild`
(indice de recall; con `--twice` editan en sitio una ficha y un topic con el mtime restaurado) e
`index-reg-*` (check-index-registration). El quinto campo de `benchlib.CASES` es la fuente de
SessionStart (texto) o un dict: `ev`, `extra` (con `{PROJ}`), `sid` (None = sin id), `antes` (claves antes
de session_id), `estado` (contador de rule-reinject), `mem` (operaciones sobre memory/ antes de correr:
`pasado`, `viejo`, `rm`, `toca`, `fp`, `fp-trunc`, `fp-crlf`, `fp-basura`) y `en_sitio`.

- `--plant`: secretos falsos (`ghp_`, `sk-ant-`, JWT, `AKIA`, bloque de clave privada, `password:` partido en dos líneas)
  en fichas, un tema y `_pendientes.md`, y un hueco de escritura doble. Se plantan en la copia inicial, no en `--mem`.
- `--warm`: cada caso corre dos veces seguidas (la segunda es «en caliente»: cachés llenas). Espera 2,3 s antes para
  que ningún archivo sea «racy» (tocado hace menos de 2 s).
- `--twice`: tras la pasada, cambia la memoria (secreto nuevo; secreto en sitio del mismo tamaño y mismo inodo con
  el `mtime` restaurado, como `touch -r`; regla y pendiente nuevos) y corre otra vez. Prueba lo que una caché por
  `mtime`+tamaño dejaría pasar: los dos secretos van en fichas propias que la primera pasada dio por limpias.
- Cachés nuevas declaradas: `benchlib.CACHES_DECLARADAS` (se amplía con `--ignore GLOB`). Solo esos archivos quedan
  fuera de la comparación, y se listan en la salida; cualquier otro archivo nuevo es una diferencia. Si una variante
  ORIGINAL tiene un archivo que coincide con el patrón, avisa.
- Parte de un arranque ya hecho con el original (estado estable). `--cold-start` parte del primer arranque.
- `--events N`: eventos sintéticos para los casos que los usan. `--lock FILE`: `flock` mientras corre cada caso.

Sale 0 si todos los casos son IDENTICO. Para comprobar el banco: `--new` apuntando a una copia del propio `--orig`
da 0 diferencias; una copia con un patrón de `scan-secrets.py` cambiado a mano da DIFIERE con el diff.

## 3. Falsos negativos del prefiltro (`fuzz_secrets.py`)

```bash
python3 tools/bench/fuzz_secrets.py --orig $ORIG --new $NEW --mem $B/fx/L --n 200000 --require-prefilter
```

Semilla fija (`--seed 3`). Falla (rc 1) si `new.puede_tener(texto)` dice «no» y `orig.scan_line` encuentra algo,
por línea, por par de líneas y por archivo, o si `scan_line` cambió. Las 200 000 líneas incluyen Unicode que
`re.IGNORECASE` empareja con ASCII (U+0130, U+0131, U+017F, U+212A).

## 4. Tiempos intercalados (`hooks_paired.py`)

En cada ronda corre el mismo objetivo en la variante original y en la nueva, alternando quién va primero. Cada
variante usa su propia copia de `--mem`, ya «arrancada». Mediana, p90 y CPU (user+sys de los hijos) y la razón
nuevo/orig. **Solo se comparan cifras de una misma pasada**: la carga de la máquina mueve el reloj ±15 %.

```bash
# hook de arranque completo, por tamaño (≥ 15 rondas)
for T in S M L XL; do python3 tools/bench/hooks_paired.py --orig $ORIG --new $NEW --mem $B/fx/$T --target session-start --reps 15 --lock $LOCK; done
# piezas sueltas del arranque
python3 tools/bench/hooks_paired.py --orig $ORIG --new $NEW --mem $B/fx/L --target scan-count,migracion-aviso,compact-quiet,repair-dualwrite --reps 15 --lock $LOCK
# camino frío de la caché nueva (la borra antes de cada pasada) frente al caliente
python3 tools/bench/hooks_paired.py --orig $ORIG --new $NEW --mem $B/fx/L --target scan-count --cold --reps 15 --lock $LOCK
# un script suelto cualquiera de bin/
python3 tools/bench/hooks_paired.py --orig $ORIG --new $NEW --mem $B/fx/M --script ensure-frontmatter.py --args "{MEM} --count"
# compactador con 20 eventos nuevos por ronda
python3 tools/bench/hooks_paired.py --orig $ORIG --new $NEW --mem $B/fx/L --target compact --events 20 --reps 15
```

`--out FILE` agrega una línea JSON por objetivo y variante. `--env K=V` / `--env-new K=V` ponen variables en las dos
variantes o solo en la nueva. El hook corre con el mismo comando que `hooks.json` (`sh -c 'bash "$CLAUDE_PLUGIN_ROOT/bin/session-start.sh"'`).

## Qué no hace (todavía)

Los despachadores de eventos (`equiv.py`) y el checkpoint en un script (`checkpoint_equiv/`) llegan con las fases que
los usan. Este directorio solo trae lo que necesita el arranque rápido.
