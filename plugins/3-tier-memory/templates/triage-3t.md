---
description: Barrido del backlog de pendientes — leer, decidir y cerrar con evidencia, por lotes
---

# /triage-3t — barrido del backlog

<!-- worktree-memoria (2.52.0) -->
**Git worktrees.** Si esta sesion corre dentro de un worktree enlazado de git, la memoria es la del
worktree PRINCIPAL del repo, no un `memory/` junto a ti (con `memory/` ignorada ni siquiera existe; con
`memory/` versionada es una copia que nadie mas lee). Corre este bloque una vez y, en TODO este
archivo, lee cada `memory/...` como `<MEMORY_DIR impreso>/...`: lecturas, Write/Edit y argumentos de
scripts. Fuera de un worktree imprime `MEMORY_DIR=memory` y nada cambia.

```bash
MEMORY_DIR="memory"
_MH=""; for _c in "${CLAUDE_PLUGIN_ROOT:-}/bin/memory-home.sh" "$PWD/plugins/3-tier-memory/bin/memory-home.sh" "$(find "$HOME/.claude/plugins" -name memory-home.sh -path '*/3-tier-memory/*' 2>/dev/null | sort -V | tail -1)"; do [ -f "$_c" ] && { _MH="$_c"; break; }; done; [ -n "$_MH" ] && _M=$(bash "$_MH" --memory-dir "$PWD") && [ "$_M" != "$PWD/memory" ] && [ -d "$_M" ] && MEMORY_DIR="$_M"   # worktree de git: la memoria del principal (2.52.0)
echo "MEMORY_DIR=$MEMORY_DIR"
```

Sesion dedicada a vaciar el cementerio de pendientes **leyendolos**, no adivinando. El usuario
corre el comando; tu haces el barrido y **el usuario aprueba antes de que se emita nada**.

## Lo que este comando NO hace, y por que

**No cierra nada automaticamente.** Tres mecanismos se midieron en este proyecto y los tres
fallaron, siempre por lo mismo — el item no trae el dato que el cierre necesita:

| mecanismo | resultado medido |
|---|---|
| cerrar por silencio (M2) | precision **8.6%**, 23 cierres de items que pedian consultar un dato |
| ejecutar el comando del item (M6) | cobertura **0 de 78** |
| caducar por edad (N=90) | **29 de 30** seguian **vivos** bajo la rubrica congelada; 19 de 30 solo si se acepta un codigo posterior al resultado |

**Expectativa correcta de un barrido: la mayoria de los items viejos siguen vivos.** Si terminas
cerrando el 80% de un lote, te equivocaste. El backlog de este sistema es trabajo real sin
priorizar, no basura.

## Step 1 — Contexto y lote

**No invoques `bin/resolve-project-dir.sh`**: no imprime nada — solo deja variables puestas para
el hook que lo sourcea. (Desde 2.14.3 ya no se cuelga sin stdin, pero sigue sin servirte de nada
aqui.) Los dos scripts resuelven la ruta solos si omites `--memory-dir`.

```bash
JBIN="${CLAUDE_PLUGIN_ROOT}/bin"
MEMORY_DIR="memory"   # Model B; usa la ruta de Model A si el proyecto no tiene memory/ local
_MH=""; for _c in "${CLAUDE_PLUGIN_ROOT:-}/bin/memory-home.sh" "$PWD/plugins/3-tier-memory/bin/memory-home.sh" "$(find "$HOME/.claude/plugins" -name memory-home.sh -path '*/3-tier-memory/*' 2>/dev/null | sort -V | tail -1)"; do [ -f "$_c" ] && { _MH="$_c"; break; }; done; [ -n "$_MH" ] && _M=$(bash "$_MH" --memory-dir "$PWD") && [ "$_M" != "$PWD/memory" ] && [ -d "$_M" ] && MEMORY_DIR="$_M"   # worktree de git: la memoria del principal (2.52.0)
python3 "$JBIN/journal-compact.py" --memory-dir "$MEMORY_DIR"     # aplicar lo que otros dejaron
python3 "$JBIN/triage-scan.py" --memory-dir "$MEMORY_DIR" --limit 25
```

`triage-scan.py` **no clasifica**: reune la evidencia. Por item da edad, origen, la ventana
`_revisar:` si la tiene, y **que sesiones POSTERIORES hablan del mismo tema**.

Esa ultima columna es la unica que separa *"ya se hizo y nadie lo marco"* de *"sigue vivo y nadie
lo ha tocado"*. Dispara en el **14-26%** de los items (medido en 4 instalaciones), asi que cuando
aparece, vale la pena abrir ese session file. **No es un veredicto**: es un puntero a que leer.

Si el usuario pidio una prioridad o un lote concreto, pasa `--prioridad Alta` o
`--desde FECHA:ID:DIGITO --limit N`. Sin argumentos: los 25 mas viejos.

## Step 2 — Leer cada item y clasificar

Uno por uno. **Prohibido clasificar por patron de texto** (reglas 93 y 102 de
`memory/_learnings.md`: se intento tres veces y un revisor rompio las tres). Para cada item,
**cita la frase literal que decide** — del item, de su sesion de origen, o de una posterior.

Seis destinos:

- **resolved** — el trabajo se hizo. **Exige evidencia citada**: una sesion posterior que lo diga.
  El silencio NO es evidencia (8.6% de precision, medido). Sin cita, no es `resolved`.
- **abandoned** — ya no aplica: el objeto no existe, la decision se supero, el proyecto cambio.
  Cita que lo dejo sin efecto.
- **still-open** — sigue siendo un compromiso. **Es el destino mas comun y no es un fracaso.** Sale
  con fecha (Step 2b).
- **necesita ventana** — es una verificacion con su fecha escrita en prosa (`revisar el 2026-10-01`,
  `target ≤14d`). No se cierra: se le pone el campo. Va al Step 4b.
- **no es un compromiso** — el registro de algo ya hecho, una regla permanente disfrazada de
  pendiente, o un texto cortado a mitad. Lleva a `abandoned` con la nota de por que, y si la regla
  vale la pena, a un learning con `/save-learning`.
- **corregir** — sigue abierto, pero su texto quedo falso (el alcance cambio, cita algo que ya no
  existe) o su prioridad ya no es la real. **Cita la frase que lo hace falso** y escribe el texto o
  la prioridad nuevos en la propuesta: el usuario aprueba el texto exacto, no la idea. Va al Step 4c,
  y sale con fecha igual que un still-open.

Si el texto no alcanza para decidir, es **still-open**. El sesgo va contra cerrar.

## Step 2b — Fecha para todo lo que sigue abierto

**Ningun pendiente del lote queda abierto sin fecha (2.145.0).** El cursor del barrido no vuelve
atras: un pendiente leido, abierto y sin `_revisar` no vuelve a salir. Medido el 2026-12-30 en un
proyecto: 113 pendientes ya barridos y sin fecha, 33 de ellos Alta. Pasa por aqui los `still-open`,
los `corregir` y los `necesita ventana`; el script cuenta cuantos vencen ya cada dia, reparte y no
escribe nada:

```bash
python3 "$JBIN/fechas-pendientes.py" --memory-dir "$MEMORY_DIR" \
  --ids p-xxxxxxxxxx p-yyyyyyyyyy \
  --cerca p-zzzzzzzzzz=2026-10-01 \
  --fija "p-wwwwwwwwww=2026-10-03 09:00"
```

- **`--ids`** — no hay un dia natural. La fecha es **el dia en que se decide si se hace**. El script
  busca el dia habil menos cargado: Alta de 3 a 14 dias, Media de 15 a 30, Baja de 31 a 60. El que ya
  tiene `_revisar` futuro o `_retomar` se queda como esta.
- **`--cerca`** — hay un dia natural, pero puede ser unos dias despues (una medicion, un `target`). Si
  ese dia ya tiene 10 o mas, o no es habil, propone el siguiente con sitio. Nunca uno anterior.
- **`--fija`** — la fecha la impone el trabajo (una ventana, un vencimiento). No se mueve; si el dia
  esta cargado, el script lo avisa y la tabla lo dice.

**Una sola llamada con el lote entero**: las fechas que asigna cuentan para las siguientes, y dos
llamadas antes de emitir no se ven entre si. El limite de 10 se cambia con `--tope N`, y los festivos
se saltan con `--evitar FECHA`.

Un `corregir` que cambia de prioridad se reparte con la **nueva** si se la dices:
`--prioridad p-xxxxxxxxxx=Alta`, ademas de su id en `--ids` (2.146.0). Sin eso usa la que tiene hoy.

**Efecto que hay que decir al usuario si pregunta**: un pendiente con `_revisar` futuro no se propone
como `Proximo paso` ni en el hilo hasta ese dia. El que se vaya a hacer ya, mejor con fecha cercana.

## Step 3 — Tabla al usuario, y esperar

Imprime la propuesta **antes de emitir nada**, con la cita que sostiene cada cierre y la fecha de cada
uno que sigue abierto (la del Step 2b): el usuario aprueba tambien las fechas.

```
BARRIDO — lote 1-25 de 576

  p-xxxxxxxxxx  162d  Alta   -> resolved
      "Probar /migrate en proyecto con Model A"
      evidencia: [[sessions/2026-06-21-scale-consolidation]] "migrate probado en los 3 proyectos"

  p-yyyyyyyyyy  161d  Media  -> still-open  revisar 2026-10-05
      "Test installation en maquina limpia" — nadie lo ha hecho; sigue aplicando

  p-zzzzzzzzzz  108d  Media  -> necesita ventana 2026-10-02  (el 2026-10-01 ya tiene 12)
      "Re-evaluar el floor despues de 3 reactivaciones (target 2026-10-01)"

  p-wwwwwwwwww   95d  Alta   -> corregir  prioridad Media  revisar 2026-10-06
      "Migrar el cron al VPS nuevo" — [[sessions/2026-07-02-vps]] "el VPS viejo sigue, sin fecha"
      texto nuevo: (sin cambio)

RESUMEN: still-open 15 · resolved 4 · abandoned 3 · necesita ventana 2 · corregir 1
```

**Pregunta al usuario si aplica el lote completo, parte, o ninguno.** No emitas sin respuesta.
Si el usuario aprueba con cambios, aplica los cambios, no tu propuesta.

## Step 4 — Emitir lo aprobado

**4a. Cierres** — uno por item aprobado como `resolved` / `abandoned`:

```bash
python3 "$JBIN/journal-emit.py" --type pendiente.resolve --id p-xxxxxxxxxx \
  --estado resolved|abandoned --sesion "[[sessions/DATE-SLUG]]" --nota "<la cita que lo sostiene>"
```

**4b. Fechas** — uno por cada item que sigue abierto, con la fecha que el usuario aprobo:
`necesita ventana`, `still-open` y tambien los `corregir`, ademas de su evento del 4c. No para los que
el Step 2b dejo como estaban: `pendiente.window` con fecha futura les quitaria el `_retomar`.

```bash
python3 "$JBIN/journal-emit.py" --type pendiente.window --id p-xxxxxxxxxx --revisar "YYYY-MM-DD"
```

Si revisar antes de cierta hora no sirve, ponla detras, en hora local: `--revisar "YYYY-MM-DD HH:MM"`.

**4c. Correcciones** — uno por item aprobado como `corregir`, con el texto y la prioridad que el
usuario aprobo en el Step 3 (si cambio alguno, el suyo, no el tuyo):

```bash
python3 "$JBIN/journal-emit.py" --type pendiente.update --id p-xxxxxxxxxx \
  --text "<el texto corregido>" --prioridad Alta
```

Usa esto, **no** `resolve --estado superseded` + `add`. Ese camino cambia el id (el id es
`sha1(texto+creado+origen)`), y el id viejo ya esta citado en fichas de sesion, en recordatorios
y en research: todas esas citas quedan apuntando a un pendiente cerrado, y la fila mensual
aparenta dos trabajos donde solo hay uno con el alcance ajustado. `pendiente.update` conserva el
id, mueve la linea de seccion si cambia la prioridad, y deja `_actualizado: FECHA_` para que
`repair-dualwrite` sepa que ese id es el de nacimiento y no lo renombre.

Cuando lo que cambio es el texto, pasa tambien `--text-prefix "<los primeros caracteres del
texto VIVO>"` si lo leiste hace rato: si otra sesion lo cambio entre medias, el compactador
cuarentena el evento en vez de pisar su correccion. Sin `--text-prefix` el emisor lo toma de la
linea viva en ese instante. Sobre un pendiente ya cerrado o caducado no hace nada (avisa); para
reabrir uno es `pendiente.reopen`.

**Cerraste uno por error: `pendiente.reopen`, no un `add` nuevo.** Desde 2.31.0 `reopen` revierte
tanto un `expire` como un `resolve`: al cerrar, la linea se archiva verbatim (en
`pendientes/_resueltos.md` o en `_caducados.md`), y `reopen` la devuelve BYTE A BYTE a su seccion
de prioridad original, con su id de nacimiento y su cola de metadatos, y limpia las celdas
`Resuelto`/`Sesion resolucion` de la fila mensual.

```bash
python3 "$JBIN/journal-emit.py" --type pendiente.reopen --id p-xxxxxxxxxx
```

Un pendiente cerrado ANTES de 2.31.0 no tiene linea archivada — entonces `resolve` borraba sin
guardar nada. En ese caso `reopen` cuarentena el evento con el motivo `no-archivado` y te dice que
uses `pendiente.add` con el `--creado` original para reproducir el id. No inventa una linea.

**Por evento, nunca editando la linea a mano.** Con `journal_strict=1` en
`memory/.memory-config`, el hook `journal-guard.sh` deniega precisamente ese `Edit` sobre
`memory/_*.md` — o sea que la instruccion manual era inaplicable justo en la configuracion que el
plugin recomienda. **La fecha dice cuando mirarlo, no cuando caduca**: pasada la fecha el item sigue
abierto, y `expire-pendientes.py` solo archiva los ids que le nombras (`--apply --ids p-…`, 2.145.0).
En un `_bloqueado` (2.63.32) la fecha dice cuando mirar si ya llego lo que espera; sin `_revisar` se
fecha aqui (la fecha dicha con `--cerca`, o hoy+5 con `--ids`), o se desbloquea si lo que espera es una
decision o un comando del usuario.

**4d. Compactar**:

```bash
python3 "$JBIN/journal-compact.py" --memory-dir "$MEMORY_DIR"
```

Debe imprimir `quarantined=0`. Si no, abre cada `memory/.journal/quarantine/*.reason` y arreglalo
antes de seguir con el lote siguiente.

**4e. Comprobar que nada quedo sin fecha** — con TODOS los ids del lote, cerrados incluidos:

```bash
python3 "$JBIN/fechas-pendientes.py" --memory-dir "$MEMORY_DIR" --comprobar p-xxxxxxxxxx p-yyyyyyyyyy
```

Debe decir `sin fecha: 0`. Si lista alguno, avisa al usuario con su id y proponle la fecha del Step
2b; si prefiere dejarlo sin fecha, dilo en el reporte del Step 5. Un item sin `_id` no se puede fechar:
adoptalo antes (`pendiente.adopt`, Step 5).

## Step 4b — Registra el barrido

Cuando el compactador del Step 4 imprimio `quarantined=0` en el primer lote, registra que hubo
triage, para que el aviso del arranque (`TRIAGE: N pendientes sin tocar …`) cuente desde hoy:

```bash
[ -f "$JBIN/triage-aviso.py" ] && python3 "$JBIN/triage-aviso.py" --memory-dir "$MEMORY_DIR" --guardar-estado
```

Escribe `memory/.triage-state.json` con la fecha de hoy y sale `triage registrado: AAAA-MM-DD`.
Una vez por sesion basta. Corre aunque el usuario no aprobara ningun cierre: el lote se miro.
No lo corras si no llegaste a mostrar la tabla del Step 3: el aviso callaria sobre un backlog que
nadie reviso.

## Step 5 — Siguiente lote o cierre

`triage-scan.py` imprime el cursor del lote siguiente: **`--desde FECHA:ID:DIGITO`** — el par
`(_creado, _id)` del ultimo item mostrado, no una posicion, mas un digito de control.

**Copialo tal cual, entero, incluido el digito.** Lo que el script hace exactamente, ni mas ni menos:

- **Rechaza** un id con forma invalida.
- **Rechaza** un cursor cuyo digito no cuadre con su id — es decir, una cadena **manglada** al
  copiarla. Eso es todo lo que el digito detecta.
- **NO rechaza** un id que ya no este abierto, y es deliberado: cerrarlo es justo lo que hace el
  barrido. Solo avisa. El corte `(fecha, id)` es exacto aunque ese item ya no exista.
- **NO rechaza** un id inventado con el digito bien calculado. El digito es una sha1 publica del
  propio id, asi que no demuestra procedencia. La ronda 4 afirmo que si, y la 5 lo rompio
  fabricando `2026-01-01:p-deadbeef00:8ae6`.

**Lo unico que protege de verdad contra un id inventado es que los items tengan `_id`
persistente.** Con `_id` no hay id sintetico, no hay renumeracion, y un `p-...` fabricado cae
sobre una clave de orden real o no cae. Si este proyecto tiene items sin `_id`, corre antes:

```bash
python3 "$JBIN/enrich-memory.py" "$MEMORY_DIR"            # dry-run: cuantos recibirian id
python3 "$JBIN/enrich-memory.py" "$MEMORY_DIR" --apply    # escribe
```

Los items sin `_creado` se saltan: el id se deriva de (texto, creado, origen) y sin fecha no hay
identidad. El propio enriquecedor rellena `_creado` en la misma pasada, asi que con `--apply`
suele bastar una.

Con otras sesiones escribiendo la memoria a la vez, o para UN item concreto, usa el evento del
journal en vez del enriquecedor (2.58.0): da el mismo id que el enriquecedor en los items que este
toca, crea la fila de Tier 3 y no pisa a nadie. Ademas adopta los items con sangria, que el
enriquecedor salta.

```bash
python3 "$JBIN/journal-emit.py" --type pendiente.adopt --id sin-id-xxxxxxxxxx   # el de este barrido
python3 "$JBIN/journal-emit.py" --type pendiente.adopt --todas                  # todos los sin id
```

Nunca un `--offset` numerico: al cerrar items del lote la lista se acorta y el offset se saltaria
los que ocupan los huecos. El corte del cursor es **estricto**, asi que ni repite ni salta, tambien
cuando varios items comparten dia; los que no tienen `_creado` van al final y se alcanzan con la
clave `SIN`.

Pregunta al usuario si sigue.

Al terminar la sesion, reporta: cuantos lotes, cuantos cerrados por destino, y **cuantos siguen
abiertos** — esa ultima cifra es la util, porque es el trabajo real que queda. Si alguno del barrido
quedo abierto sin fecha (4e), di cuales.

Si el usuario corre `/checkpoint-3t` despues, el Step 3a no tiene que repetir este trabajo: dile
que el barrido ya reconcilio los items del lote.

## Related
- `memory/plans/plan-pendientes-diferidos-v2.13.0.md` — el plan padre (este comando es su M5)
- `memory/plans/plan-caducidad-por-edad-v2.13.0.md` — por que el cierre automatico no entra
- `bin/expire-pendientes.py` — lista los de fecha pasada y archiva solo los que le nombras
