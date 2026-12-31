# Changelog

## [2.147.0] - 2026-12-30
### Fixed
- `checkpoint-audit.py`: `pendientes.vencidos` decia «ninguno vence hoy o antes» aunque hubiera vencidos,
  si la ficha los mencionaba todos. Ahora dice cuantos hay. No cambia cuando avisa.

## [2.146.0] - 2026-12-30
### Added
- `bin/fechas-pendientes.py --prioridad p-…=Alta`: un pendiente al que el triage le cambia la prioridad
  recibe la fecha que toca por la nueva. En 2.145.0 se repartia con la vieja, y uno que subia a Alta podia
  quedar a 30 dias si nadie lo corregia a mano. `/triage-3t` Step 2b lo pide.

## [2.145.0] - 2026-12-30
`/triage-3t` dejaba abiertos pendientes sin fecha, y no volvian a salir: el cursor del barrido no vuelve
atras. Medido en un proyecto: 113 ya barridos y sin fecha, 33 de ellos Alta. Es el hueco que 2.63.32 cerro
solo para los bloqueados.

### Added
- `/triage-3t`, Step 2b: todo lo que sigue abierto (`still-open`, `corregir`, `necesita ventana`) sale con
  `_revisar`. La tabla del Step 3 muestra la fecha para que el usuario la apruebe, y el Step 4e avisa si
  alguno quedo sin ella.
- `bin/fechas-pendientes.py`: propone esas fechas sin escribir nada. Cuenta los pendientes que ya vencen
  cada dia y los que asigna en la misma llamada; reparte por prioridad (Alta 3 a 14 dias, Media 15 a 30,
  Baja 31 a 60) y corre a un dia posterior lo que caeria en uno con 10 o mas (`--tope`). Una fecha que
  impone el trabajo (`--fija`) no se mueve: solo avisa de la carga. `--comprobar` lista los abiertos sin
  fecha.

### Changed
- **`expire-pendientes.py --apply` exige `--ids`** en su modo por defecto. Antes archivaba todo pendiente no
  bloqueado con `_revisar` pasada; con fecha en todos, eso archivaria trabajo vivo. Sin `--ids` sale con
  error y no toca nada; sin `--apply` sigue listando los vencidos. `--modo edad` no cambia.

### Nota
- Un pendiente con `_revisar` futuro no se propone como `Proximo paso` ni en el hilo hasta ese dia. Ya era
  asi; ahora alcanza a todo lo que pasa por el triage.

## [2.144.0] - 2026-12-30
El resumen que Claude Code escribe al compactar llega a la transcripcion como un mensaje de usuario
(`isCompactSummary`, sin `isMeta`). El plugin lo leia como un pedido: cada pendiente abierto que citaba
el resumen quedaba en `hilo_trabajados`, y el cierre exigia trabajo que la sesion no hizo.

### Fixed
- `paso_ajeno.py`: el resumen no es un pedido, no abre turno y no es un `/checkpoint-3t` aunque copie su
  marca. Lo que el usuario pidio antes de compactar sigue contando por su mensaje original.
- `checkpoint-close-guard.sh`: la misma regla. Una compactacion a mitad del cierre dejaba fuera de la
  revision lo que el turno hizo antes de ella.
- mod `pendientes` 0.3.4: un pendiente citado solo en un resumen ya no sale «en curso» en otra sesion.

### Tests
- Casos nuevos en `test-paso-ajeno.sh`, `test-checkpoint-close-guard.sh` y `test_pendientes_ahora.py`;
  5 mutaciones nuevas.

## [2.143.0] - 2026-12-30
`hilo_planes` contaba como editado un plan que la sesion solo leyo o cito, y el cierre pedia trabajo
ajeno por eso. Bastaba un `open(`, un `sed -i` o un `.write` en cualquier parte del comando que lo nombrara.

### Fixed
- `paso_ajeno._bash_escribe_plan`: un `open(` sin modo de escritura no es escribir; un plan que solo
  aparece en una orden de lectura (`grep`, `cat`, `sed -n`, `head`...) no cuenta; y tampoco si un script
  de Python solo lo cita dentro del texto que escribe en otro fichero (la ficha de la sesion). Con el
  modo o la ruta en una variable, o un comando que no se sabe leer, sigue contando.
- El aviso `pendientes.hilo_sin_reconciliar` usa la misma regla (p-37d47632b0).

### Tests
- Casos nuevos en `test-hilo-propio.sh` (3b) y `test-aviso-hilo-sin-reconciliar.sh`; 10 mutaciones nuevas.
- `test-checkpoint-commit.sh` ordena con `LC_ALL=C`: fallaba en una maquina con otro orden de idioma.

## [2.142.0] - 2026-12-28
El README decia que Claude Code solo deja prender o apagar la compactacion automatica. Ya no es
asi: el tamano se elige con `/autocompact`, el ajuste `autoCompactWindow` o la variable
`CLAUDE_CODE_AUTO_COMPACT_WINDOW` (al menos 100000 tokens, o `auto`). Visto en los textos de
Claude Code 2.1.355.

### Changed
- `README.md`, "Checkpoint reminder fires too early": nombra las tres formas de elegir el tamano;
  apagarla sigue como opcion.
- `bin/context-nudge.sh`: el comentario de cabecera dice lo mismo. No cambia el comportamiento.

## [2.141.0] - 2026-12-27
Solo pruebas: el comportamiento del plugin no cambia.

### Tests
- `test-checkpoint-close-guard.sh` exige `--cierre` en el comando que pide `checkpoint-close-guard.sh`
  cuando Step 8b corrio y el hook no reconoce la ficha. Antes ninguna prueba notaba si se quitaba.
  Mutacion nueva `guard-8b-sin-cierre` en `m_capas_cierre.py` (p-ced521872b).

## [2.140.0] - 2026-12-27
El aviso «tomado por» deja de salir en los falsos que 2.139.0 no cubria (F4 de su plan).

### Fixed
- Un mensaje de otra sesion o una task-notification a mitad de `/checkpoint-3t` reabria la sesion, y los
  `pendiente.update` del propio cierre la marcaban. Ya no la reabre.
- Un aviso que salia dentro de un subagente no llegaba a la sesion y quedaba como dado. Ahora espera al
  siguiente evento de la sesion.

### Changed
- Relevo: si el snippet recibido manda leer la ficha que escribio la otra ventana, no avisa de ella y le
  quita la marca sobre lo recibido. Si esa ventana lo vuelve a trabajar, se avisa.
- Fork: no avisa de la sesion original si ya no esta abierta, y el cierre del fork quita sus marcas.

### Tests
- Secciones nuevas en `test-tomado-por.sh` y `test-step8-tomados.sh`; 7 mutaciones nuevas.

## [2.139.0] - 2026-12-27
Ajustes al aviso «tomado por», tras medirlo en uso real del 2026-12-13 al 2026-12-27 (F4 de su plan):
122 avisos, 72 ciertos, 45 falsos y 5 dudosos; 24 veces una sesion cambio lo que iba a hacer.

### Fixed
- `checkpoint-audit.py`, `snippet.hilo`: lo que otra ventana viva tiene marcado en `.tomados.json` ya no
  se exige de paso. El Step 8a2 pedia `Lo lleva otra sesión — …` y la auditoria lo rechazaba: salio en
  los 12 cierres medidos con aviso de 8a2, y 4 volvieron a poner de paso lo que llevaba otra ventana.
- `tomados.py`: el aviso nombra la ventana como se llama ahora, no como se llamaba al marcar. Con el
  nombre viejo, quien preguntaba no la encontraba y la daba por cerrada.
- `tomados.py`: la hora de una marca de otro dia lleva su fecha (`09:07 del 13/12`).

### Changed
- Un snippet cuya `Tarea principal:` esta aparcada o esperando (sin fecha, o con una futura) o la lleva
  otra sesion marca solo los ids del `Proximo paso`. Repetido sobre los 122 avisos: quita 14, de ellos
  5 falsos, 1 dudoso y 8 ciertos; en 4 de esos 8 el choque lo sigue avisando el id del paso.
- `paso_ajeno.otras_ventanas`: un Edit/Write de la otra ventana cuenta solo si el id va en la ruta y no
  es un temporal, como `trabajo_propio` desde 2.77.0. Un Bash cuenta igual que antes.

### Tests
- `test-tomado-por.sh`: una comprobacion por cada causa de «lo que no marca», y snippets con
  `Tarea principal:` en seis estados. Casos nuevos en `test-step8-tomados.sh`,
  `test-hilo-propio.sh` y `test-paso-ajeno.sh`; 7 mutaciones nuevas.

## [2.138.0] - 2026-12-27
`/checkpoint-3t` ya no empuja a dejar para despues trabajo que cabe en la sesion, y los textos del
plugin ya no ofrecen `/checkpoint-3t` como cierre de cada tarea. Origen: en otra instalacion el
agente recomendaba guardar casi siempre y hacer ahora casi nunca, y muchas respuestas terminaban
ofreciendo «¿Corro /checkpoint-3t?» a mitad de la sesion (decisiones d219, d222, d224).

### Changed
- Step 3b: la condicion 2 de `Hacerlo ahora` es «ninguno de los bloqueos validos, comprobado», con
  la lista en la plantilla (espera a otra persona o equipo; espera de tiempo; aprobacion de
  produccion no dada; permiso o clasificador ya negado en la sesion). La condicion 3 pasa de «Es
  chico: minutos» a «Cabe en esta sesion»; si es grande, la pregunta dice cuanto y ofrece `Hacerlo
  ahora` igual. `Hacerlo ahora` es la recomendacion por defecto; `Guardar` solo con razon
  comprobada. Construir (escribir, probar, PR) se separa de aplicar a produccion. Una decision que
  el usuario puede tomar en el mismo modal se ofrece ahora. `Ninguno` es correcto si la sesion
  termino todo lo accionable.
- La linea `decision: guardado` de `## Candidatos a pendiente` lleva `_razon: <…>_`, tambien cuando
  `Hacerlo ahora` no se pudo terminar (`_razon: no se pudo hacer ahora: <motivo>_`).
- `migrate.md` ya no termina ofreciendo `/checkpoint-3t`.
- Los `corrige` de `snippet.ninguno_defecto` y `snippet.ninguno_plan_activo` dicen primero «si cabe
  en esta sesion sin bloqueo, hazlo ahora».
- `context-nudge.sh`, `pre-compact.sh` y el protocolo de `session-start.sh` dicen que el contexto se
  resume solo y que `/checkpoint-3t` se usa cuando el usuario lo pide o se va, no al terminar cada
  tarea ni con trabajo sin bloqueo comprobado. `pre-compact.sh` ya no invita a correrlo antes de
  compactar.
- El puente (`setup-memory.md`, `migrate.md`) lleva la regla del bloqueo, y su linea de
  `## Checkpoint` dice cuando no ofrecer `/checkpoint-3t`. `update-puente.py` pone al dia esa linea
  en los puentes ya instalados si esta exacta (copia `MEMORY.md.pre-2.138.0`); una editada a mano
  no se toca. `update-puente.py` imprime debajo de `ACTUALIZADO` una linea `SUST <etiqueta> <copia>`
  por sustitucion aplicada, y `session-start.sh` avisa solo de lo que cambio y nombra la copia que
  de verdad dejo.

### Added
- `checkpoint-audit.py`: aviso `pendientes.guardado_sin_razon` (POR-DISENO, no bloquea) para un
  pendiente nacido en la sesion cuya linea `guardado` no trae `_razon:`; fichas desde 2026-12-13.

### Tests
- `test-guardado-razon.sh` (nuevo) y `test-update-puente.sh` seccion 5; mutaciones nuevas en
  `m_capas_cierre.py` y `m_tier2_limites.py` (y las del puente siguen la linea movida).

## [2.137.1] - 2026-12-27
Dos suites en rojo en `platforms` (macOS y Windows).

### Fixed
- `checkpoint-close-guard.sh` lee como UTF-8 la salida de los scripts que corre. En Windows Python la
  leia como cp1252, que no puede con los emojis del cierre.
- `rule-reinject-count.sh`, `rule-reinject-nudge.sh` y `recall-dedup.sh`: un id de sesion con acentos
  da el mismo nombre de archivo en macOS que en Linux (`LC_ALL=C tr`).

### Tests
- `test-checkpoint-close-guard.sh`: un caso leia la salida sin UTF-8 y en Windows cortaba la suite;
  los casos de detras no corrian alli.

## [2.137.0] - 2026-12-26
Dos opciones para acortar los recordatorios de memoria de cada mensaje. Apagadas por defecto: sin
las variables, la salida es la misma de antes.

### Added
- `THREET_RECALL_PIE=corto`: quita el renglon «↳ si ya no es cierta» de cada regla y cambia la orden
  final por una linea que manda a `/save-learning`. No cambia que reglas salen. Costo: el agente ya
  no tiene la orden de retirar delante.
- `THREET_RECALL_K=1|2|3`: cuantas unidades salen, en vez de 4. Menos unidades pueden dejar fuera la
  que hacia falta. Medido con 15 casos reales de una instalacion: la regla esperada sale en 7 con 4
  y en 5 con 2 o con 3. Muestra chica: midelo con `tools/recall-bench` antes de bajarlo.
- `/save-learning` explica como retirar una regla con `learning.retire`; antes solo lo nombraba.

### Tests
- `test-recall-opciones.sh` y siete mutaciones en `m_recall_opciones.py`.

## [2.136.1] - 2026-12-26
El cierre de `/checkpoint-3t` volvia a quedar sin snippet en un proyecto con muchas ventanas. El hook
de cierre tiene 60 s; con 46 transcripts activos (640 MB) sus scripts tardaban mas, Claude Code lo
cortaba y nadie avisaba: 8 cortes el 2026-12-26, ninguno antes.

### Fixed
- `paso_ajeno.otras_ventanas`: ya no convierte de JSON cada linea de cada transcript activo, solo las
  que pueden contar. Medido en transcripts reales: de 23-27 s a 4-5 s por llamada, con el mismo resultado en
  240 comparaciones de id.
- `checkpoint-close-guard.sh`: los scripts que corre comparten un plazo de 40 s. Si uno no termina, el
  hook pide el cierre igual y dice que quedo sin revisar.

### Tests
- `test-paso-ajeno.sh` cuenta las lineas convertidas; `test-checkpoint-close-guard.sh` corre el hook
  con un script lento. Cinco mutaciones nuevas en `m_paso_ajeno.py`.

## [2.136.0] - 2026-12-24
El hook de cierre ya no frena a mitad del trabajo por cerrar un pendiente que la ficha cita. Caso
real de otro proyecto (2026-12-13): el agente retomaba desde su propia ficha, cerro con
`journal-emit.py` el pendiente del `Proximo paso` al terminarlo, sin `/checkpoint-3t` en el turno,
y el hook le exigio «N problemas del cierre … antes de terminar» (decisiones d225, d226).

### Changed
- `checkpoint-close-guard.sh`: cerrar, caducar o bloquear un pendiente que cita el `## Como retomar`
  de una ficha de esta sesion solo dispara la revision del cierre si el turno corrio
  `/checkpoint-3t` o ya disparaba por otra causa. Si no, deja un aviso de una linea
  (`systemMessage`, no bloquea): «<ficha> cita p-…, que ya cambiaste de estado (cerrado, caducado
  o bloqueado); actualiza su «Como retomar» en tu proximo /checkpoint-3t». El aviso de trabajo tras el checkpoint (H6) bloquea y tiene
  prioridad. Limite: el `systemMessage` lo ve la persona, no el agente.
- Cuando el hook bloquea sin `/checkpoint-3t` en el turno, su texto dice «y luego sigue con tu
  tarea» en lugar de «antes de terminar».
- `checkpoint-3t-step8.md` explica la regla nueva.

### Tests
- `test-checkpoint-close-guard.sh`: los casos de 2.33.1/2.36.0 pasan a esperar el aviso sin bloqueo;
  caso nuevo: el mismo cierre dentro de un `/checkpoint-3t` sigue bloqueando; mutaciones nuevas en
  `m_capas_cierre.py` y `m_guard_una_vez.py` sigue la linea cambiada.

## [2.135.1] - 2026-12-23
El plugin no cambia de conducta; cambia `tools/run-tests.sh`, el que corre todas las suites.

### Fixed
- `tools/run-tests.sh`: una corrida dentro de un sandbox ya no borra de la cola el turno vivo de una
  corrida del anfitrion (`p-63114252e4`, limite escrito en el PR #132). Cada turno guarda, como el
  candado, el espacio de pids de quien lo saco (`ns`), y se juzga con la misma regla:
  - Desde el anfitrion, un turno de un sandbox se busca en `/proc` por su espacio y su pid de dentro:
    si esta, sigue en la cola; si no, se borra. Antes el turno de un sandbox muerto podia quedarse.
  - Desde un sandbox, un turno de otro espacio, o sin `ns` (de una version vieja), va delante y no se
    borra nunca. Con el candado libre se salta tras `RUN_TESTS_COLA_PACIENCIA` vueltas, como a uno
    parado.
  - Un turno que alguien borro vuelve con su espacio y su hora; antes volvia vacio.

### Tests
- `tools/test-run-tests.sh`: lector en un sandbox con un turno vivo del anfitrion (con y sin `ns`),
  lector en el anfitrion con turnos de dos sandboxes (con `/proc` propio y con el del anfitrion), vivos
  y muertos. Con el `run-tests.sh` de 2.134.1 caen 8 asertos.
- `tools/mutation-check.sh`: seis mutaciones nuevas; «cola: muerto frena» apunta a la linea nueva.

### Limites
- Una corrida de una version vieja dentro de un sandbox sigue borrando turnos del anfitrion; el dueno
  vivo vuelve a crear el suyo en la vuelta siguiente, con su misma llegada.
- Si solo hay corridas dentro de sandboxes, el turno de un sandbox muerto lo salta cada una tras su
  paciencia (30 vueltas); lo borra la siguiente corrida del anfitrion.

## [2.135.0] - 2026-12-23
Un prompt de retomar de OTRO hilo ya no sale al final del turno como si la sesion hubiera cerrado.
En la sesion f4583cc3 (otro proyecto, 2026-12-09) el agente imprimio con `print-como-retomar.py | head -5`
la ficha de traspaso de otro hilo, solo para revisarla. El hook de cierre vio el snippet en la
salida de la herramienta, no en la respuesta, y bloqueo el turno hasta que el agente lo pego al
final con la cabecera «🔁 Siguiente sesión — copia y pega». el usuario lee esa cabecera como «este
agente termino»: cerro la sesion con su fase 5 abierta (decisiones d141-d144).

### Fixed
- `checkpoint-close-guard.sh` ya no exige pegar el snippet de una ficha con `status: traspaso` en
  el frontmatter, ni el de una ficha sellada con el `session_id` de otra sesion. Una ficha sin sello
  sigue contando: no se sabe de quien es.
- `print-como-retomar.py` elige la cabecera por modo: `🔁 Siguiente sesión — copia y pega:` solo con
  `--cierre`; sin el, `📋 Prompt de retomar (consulta) — esta sesión sigue abierta:`; una ficha de
  traspaso siempre `↪️ Prompt de OTRO hilo (traspaso) — esta sesión sigue abierta, no la cierres:`.
  La forma de una linea: `🔁 Como retomar:` solo con `--cierre`; si no, `📋 Prompt de retomar
  (consulta; esta sesión sigue abierta):` o `↪️ Prompt de OTRO hilo (traspaso; …):`. Fuera del
  cierre ninguna forma dice «Como retomar» ni «Siguiente sesión»: el supervisor lookout
  (`retomar.py`) toma esas frases como el bloque de cierre del agente y con el jubila o releva la
  pestaña. La palabra de estado sigue justo tras los dos puntos.
- Step 8b de `/checkpoint-3t` corre el script con `--cierre`. El hook recalcula el snippet con el
  mismo modo (con `--cierre` solo en un turno de `/checkpoint-3t`) y lo pide asi en su aviso.

### Tests
- `test-print-como-retomar.sh` seccion G: los tres modos, traspaso en una linea, `status:` fuera
  del frontmatter no cuenta.
- `test-checkpoint-close-guard.sh`: el incidente (no bloquea), la misma ficha sin traspaso (bloquea),
  ficha sellada con esta sesion (bloquea) y con otra (no bloquea), y el modo que pide el aviso.

## [2.134.1] - 2026-12-23
`/checkpoint-3t` dice cuando poner hora en `_revisar`. La hora se acepta desde 2.123.0, pero la
plantilla solo la nombraba al final de un parrafo largo, el comando de ejemplo mostraba solo la fecha
y otra linea decia que `_revisar` no tiene hora. En un proyecto del autor, 3 de 206 fechas abiertas
la llevaban.

### Changed
- `checkpoint-3t.md`, Step 3b: parrafo propio. La hora va solo si revisar antes no sirve, en hora
  local de la maquina; si no importa, solo la fecha. Los ejemplos de `--revisar` la muestran como
  opcional. Lo mismo en `checkpoint-3t-step8.md` y `triage-3t.md`.
- La ayuda de `pendiente.block` en `journal-emit.py` la muestra, como `add` y `window`.

### Fixed
- `marcar-retomar.py`: con hora en el campo y solo el dia en `Esperando a <quien> (revisar F)` o
  `Aparcado hasta F`, avisaba de una contradiccion y no aparcaba el pendiente. Ahora es la misma
  fecha y conserva la hora del campo.

### Tests
- `test-revisar-hora.sh`, secciones 6 y 7.

## [2.134.0] - 2026-12-23
`_learnings.md` se puede partir por seccion (p-9f575d4f20, plan-learnings-subindices). En memorias
reales pesaba 247 KB (1282 lineas), 460 KB y 619 KB, casi todo Quick Reference y la tabla Topic Files,
y el agente lo lee al empezar. Ningun script sabia partirlo: hacerlo a mano rompia compactador y recall.
Una memoria entera sigue igual; una partida se lee y se escribe igual que la entera.

### Added
- `bin/partir-learnings.py` y `/partir-learnings-3t`: mueve `## Quick Reference` a
  `memory/_learnings/quick-reference.md` y `## Topic Files` a `memory/_learnings/topics.md`; la entrada
  queda con punteros, las secciones sueltas y `## Related`. Dry-run por defecto; `--apply` toma el
  candado del journal, deja respaldo en `.journal/partir-learnings/` y resella las huellas. Idempotente:
  si una version vieja vuelve a escribir esas secciones en la entrada, las junta en su sub-indice sin
  duplicar (por la marca `<!-- regla -->` o el titulo en negrita).
- `bin/learnings_layout.py`: donde vive cada seccion. Lo usan el compactador (`learning.add`, `update`,
  `patch`, `retire`), journal-emit, recall, rule-reinject, learnings-migracion, migrar-tier2,
  print-tier2-tamano, checkpoint-audit, find-dup-candidates y check-index-registration.
- Puente de auto-memoria: en una memoria partida, `update-puente.py --partida` (lo pasa el arranque si existe
  `_learnings/quick-reference.md`) cambia su `grep` para que mire tambien `memory/_learnings/*.md`. Solo el
  texto exacto de la plantilla, con copia `MEMORY.md.pre-2.134.0`; en una memoria entera el puente no cambia.
- Aviso `PARTIR-LEARNINGS` en el arranque cuando `_learnings.md` entero pasa de 60 lineas con texto y
  30 o mas son Quick Reference y Topic Files.
- `test-learnings-subindices.sh` (42 asertos: la misma secuencia de eventos `learning.*` sobre una
  memoria entera y su copia partida deja las mismas secciones); 10 mutaciones en `m_subindices.py`.

### Changed
- Los sub-indices estan protegidos como los indices: huellas y drift, journal-guard, bash-journal-nudge,
  lock/unlock-tier2-write.
- `REGLAS CRITICAS` del arranque cuenta solo el Quick Reference. Antes contaba desde ahi hasta
  `## Related`, con las vinetas de las secciones sueltas: medido, una memoria decia 734 y eran 313, otra
  336 y eran 201. En las memorias sin secciones sueltas el numero no cambia.
- Plantillas save-learning, consolidate, status y audit: nombran el sub-indice si la memoria esta partida.

### Fixed
- p-da4b39dde0, parte 1: `learning.add --supersedes N --quickref-prefix QP` en un topic sin fila en
  Topic Files borraba la linea vecina del Quick Reference (el indice se calculaba antes de insertar la
  fila en el mismo archivo). Las otras dos partes de ese pendiente siguen abiertas.

## [2.133.0] - 2026-12-23
Fase F2 del plan de rendimiento: arreglos baratos de hooks. Todo da la misma salida que 2.132.0
(`tools/bench/ident.py`, con controles negativos que rompen cada pieza y dan DIFIERE), salvo dos
cambios a proposito: la compuerta de drift ve huellas corruptas que antes callaba (F2b) y la
deduplicacion de recall, que viene APAGADA (F2d). Tiempos: mediana de 15-25 rondas intercaladas con
`hooks_paired.py` sobre memorias sinteticas; la maquina tenia carga 5-7, asi que valen las razones.

### Changed
- F2a `rule-reinject-count.sh` y `rule-reinject-nudge.sh` (el hook que mas se dispara: 170 k veces
  en 30 dias): `session_id` sin python, con una expresion ANCLADA al inicio del JSON (medido con
  `claude -p`: Claude Code lo manda primero en UserPromptSubmit, PreToolUse y PostToolUse). Si el
  JSON no empieza asi, cae al python de antes. Carpeta de estado sin `sed` para rutas ASCII; con
  acentos sigue el `sed` (con en_US.UTF-8 su rango `[A-Za-z]` acepta letras con acento y bash no).
  13 a 8 procesos; contador 0,44x en M.
- F2b `drift-gate.sh`: compara el MISMO conjunto que sella el compactador (`indices_protegidos`).
  En la memoria real mas grande el glob viejo contaba 15 archivos contra 13 huellas y lanzaba
  `--check-drift` en cada mensaje. `fingerprints.json` se lee sin python y con un solo `stat`.
  27 a 8 procesos; XL 577 a 103 ms (0,18x).
- F2c `build-recall-index.py`: cache incremental junto al indice (por ficha y por topic, clave con
  tamano, mtime, ctime e inodo; memo puro por texto; nada tocado hace menos de 2 s; sin capas por
  archivo en Windows; firma sha256 del codigo). `THREET_RECALL_CACHE=0` la apaga. Indice identico
  byte a byte, tambien tras editar en sitio con el mtime restaurado. Reconstruir: L 0,59x, XL 0,46x;
  recall con reconstruccion: L 0,65x (1182 a 772 ms), XL 0,41x.
- F2e `learnings-migracion.py --aviso` ya no calcula `consolidate().senales()`, que el aviso no usa
  y `consolidate-aviso.py` ya calcula en el arranque: 412 ms menos en XL.
- F2f `check-index-registration.sh`: sin `memory` en el JSON, sale antes de `jq`.

### Added
- F2d deduplicacion de recall por sesion, APAGADA por defecto (Decision 2: piloto de 14 dias en una
  cuenta). `THREET_RECALL_DEDUP=1` (ventana de 20 turnos) o `=2` (sin ventana) quita del top-4 lo
  ya mostrado en la sesion, sin poner otra linea en su lugar: simulado con prompts reales, con
  reposicion los bytes SUBIAN 1-3 %; sin ella bajan 60 % (este repo, 864 prompts) y 33 %
  (otro proyecto, 444 prompts) con la ventana. Estado `.3t-sess-<sesion>` fuera de memory/:
  se reinicia en SessionStart y PreCompact y se borra en SessionEnd (o a los 7 dias).
- `tools/bench`: casos `reinject-*`, `drift-*`, `recall*`, `index-reg-*`; payloads de cualquier
  evento (`session_payload` con dict), estado previo (`preparar_hook`) y edicion en sitio entre
  pasadas (`mutar_extra`).
- Suites `test-recall-cache.sh`, `test-recall-dedup.sh`, `test-check-index-registration.sh`; asertos
  nuevos en `test-rule-reinject.sh`, `test-drift-nudge.sh` y `test-learnings-migracion.sh`; 34
  mutaciones nuevas en 6 mutadores.

### Fixed
- F2b: con un `fingerprints.json` con una linea basura, sin la llave de cierre, con un valor que no
  es sha256 o con CRLF, la compuerta vieja callaba (el conteo cuadraba). En la pasada siguiente el
  compactador sellaba como linea base una escritura a mano. Ahora dispara al primer mensaje: cierra
  la parte de `drift-gate.sh` de p-a81f782ab4.
## [2.132.0] - 2026-12-23
El arranque de sesion dice cuando toca `/triage-3t` (F6 del plan de hilos, H5). El backlog crecia sin
revision: cada `/checkpoint-3t` reconcilia unos 40 pendientes y el barrido del resto dependia de que
alguien se acordara. Medido el 2026-12-23 en 11 memorias de una maquina: en 6, mas de 14 dias sin
triage y entre 28 y 195 pendientes sin tocar en 30 dias; en la que se trabaja a diario, triage ayer.

### Added
- `bin/triage-aviso.py`: `TRIAGE: N pendientes sin tocar en 30 dias y el ultimo /triage-3t fue hace D
  dias (F). Corre /triage-3t …`. Sale con mas de 14 dias sin triage y 10 o mas pendientes sin tocar
  (abiertos, con la fecha mas nueva de su linea de hace mas de 30 dias). Una vez al dia por proyecto.
- `session-start.sh` la lleva al agente y a la persona, solo con una persona delante (`startup` o
  `resume`): un arranque por `compact` o `clear` no la gasta. No sale con un agente de Paperclip.
- `/triage-3t` Step 4b: `triage-aviso.py --guardar-estado` escribe `memory/.triage-state.json` con la
  fecha del barrido. Sin ese fichero, el aviso cuenta desde el primer dia que la maquina ve el
  proyecto: una memoria que ya hacia triage no recibe el aviso al actualizar.
- `test-triage-aviso.sh` (25 asertos) y 8 mutaciones `triage:`.

### Limites conocidos
- «Sin tocar» se lee de las fechas de la linea (`_creado`, `_actualizado`, `_retomar`, `_revisar`). Un
  evento que no deja fecha (`pendiente.relate`) no cuenta. Medido contra los eventos del journal en 3
  memorias: 40 contra 41, 195 contra 195 y 107 contra 107.
- La marca de «ya avise hoy» es por maquina: dos maquinas con la misma memoria avisan una vez cada una.

## [2.131.0] - 2026-12-22
`repair-dualwrite` leia como pendiente cualquier fila de tabla del mensual, tambien las de las
tablas que algunas sesiones dejan debajo («Entregado esta sesion» con `Trabajo | Resultado |
Sesion`, «Actualizados» con `Pendiente | Cambio`). Cada fila, cabecera incluida, salia GRAVE "no se
puede alinear" sin id ni linea de Tier 2 con que cotejarla, y el arranque las sumaba como "filas
desalineadas". En un proyecto del autor eran 38 GRAVE, todos de estas tablas, y ningun pendiente
danado.

### Fixed
- `unaligned_rows` y `broken_pipe_rows` se saltan las tablas cuya cabecera tiene menos de 4
  columnas (`aux_table_rows`): ahi no cabe un pendiente (`align_row` pide texto, prioridad, creado
  y origen). Una fila corta dentro de la tabla de pendientes se sigue reportando, porque su
  cabecera es ancha; una tabla sin separador no tiene cabecera y no se salta.

### Tests
- `test-monthly-rows.sh` seccion 11: mensual con tabla de pendientes + dos tablas auxiliares (una
  con `|` crudo). Solo la fila corta de pendientes sale GRAVE, `unrepairable=0`, `--apply
  --fix-pipes` deja el fichero igual, y una fila sin cabecera sigue sin adivinarse. Con el codigo
  anterior fallan tres de los cinco asertos (`unaligned_rows=5`, `unrepairable=1`).

## [2.130.0] - 2026-12-22
`stamp-hilo.py` no sellaba la ficha (`motivo=la-ficha-no-es-de-esa-transcripcion`) si la sesion la
escribio con la ruta en una variable (`F=$M/sessions/$SL.md; cat > "$F"`) o la creo desde Python
(`python3 - <<'E'` con `open(f'memory/sessions/{S}.md','x')`). Medido en las ultimas 300
transcripciones de otro proyecto: de 280 fichas propias reconocia 203 y ahora 275; fichas ajenas
nuevas reconocidas como propias, 0.

### Fixed
- `escribio_la_ficha()` lee el comando de Bash como el shell (`bin/escrituras_bash.py`): sigue las
  asignaciones en orden y mira el destino de `>`, `>>` y `tee`. Leer la ficha anterior en el mismo
  comando (`cat "$OLD"; cat > "$F"`) no cuenta. Tambien cuenta crearla desde Python; leerla y volver a
  escribirla desde Python no, porque asi se corrige tambien la ficha de otra sesion.
- Ante la duda no cuenta: valor que sale de `$(...)`, de un bucle o de una reasignacion condicional,
  comando que no se sabe leer, comando rechazado o Python caido.
- Lo usan tambien `journal-emit.py` (liga de un pendiente nuevo a su hilo) y `checkpoint-audit.py`.

Sin cubrir: el script guardado en un fichero y corrido despues (`cat > x.py; python3 x.py`).

## [2.129.0] - 2026-12-22
`platforms` volvio a rojo en Windows al juntar 2.117.0 (#133) y 2.127.0 (#142): `test-scan-secrets-cache`
exige que `scan-secrets.py` → `dir_estado()` sea la carpeta de `tomados.ruta_marcas()`, y ya no lo era.

### Fixed
- `dir_estado()` lee `HOME` primero, como `ruta_marcas()` y los hooks. En Windows `expanduser` ignora
  `HOME` y toma `USERPROFILE`: las dos funciones daban carpetas distintas. En Linux y macOS nada cambia.
- `test-scan-secrets-cache.sh` reproduce el caso en Linux: un `expanduser` que no lee `HOME`. Mutacion
  `estado-sin-home`.

## [2.128.0] - 2026-12-21
Integra cuatro PR que solo chocaban con main en la version y el CHANGELOG: #129, #130 y #131
(migrar-tier2), #132 (candado de run-tests) y #133 (test-step8-tomados en Windows). Cada uno conserva
su entrada abajo, con la version que traia.

### PR #129 (era 2.109.0)
`/migrar-tier2-3t` mandaba texto de `_learnings.md` al fichero equivocado. `destino_de()` solo miraba
`<!-- regla: -->` y el primer `[[learnings/x]]` de la linea, y nunca el enlace propio con que abre
una linea de indice (`- [Titulo](learnings/x.md) — ...`). Medido en otro proyecto el 2026-12-09:
14 de 63 lineas migrables iban a un tema ajeno (el citado de paso) y 153 de 156 lineas con solo
enlace propio salian `no-migrable`, aunque su fichero existia.

#### Fixed
- `migrar-tier2.py`: el destino de una linea de `_learnings.md` es su enlace propio
  `[T](learnings/x.md)`. Sin el, en un punto de lista manda el `[[...]]` final (donde lo ponen
  `learning.add` y la orden de enlace) y en una fila de tabla la primera celda-enlace.
  El enlace propio vale tambien con `./learnings/x.md` y con `learnings/x.md#ancla`.
- `migrar-tier2.py` `titulo()`: no corta dentro de un enlace `[texto](ruta)`. Con un titulo de
  enlace largo, el corte caia dentro y la linea acortada perdia su ruta; ahora el enlace queda
  entero aunque la linea pase del limite. El defecto ya existia, pero el arreglo anterior hace
  migrables muchas lineas que abren con enlace propio, y es ahi donde aparece.
- `test-migrar-tier2.sh` seccion 11: enlace propio + `[[otro]]` de paso, solo enlace propio, punto
  del Quick Reference que termina en `Ver [[tema]]`, una fila de tabla de control, `#ancla`, `./`
  y un titulo de enlace largo. Cinco mutaciones nuevas en `m_migrar_tier2.py`.

### PR #131 (era 2.112.0)
#### Fixed
- `migrar-tier2.py --aviso` ignoraba un `--destinos` mal formado y salia 0 sin decir nada
  (p-d55711dd7d). Ahora valida la lista como el plan, tambien sin carpeta de memoria y con un
  prefijo que casa con dos lineas largas de `_learnings.md`, y escribe el mismo error por stderr
  (`migrar-tier2: --destinos: ...`). Sigue saliendo 0: un aviso no tumba el arranque, y el
  arranque de sesion no pasa `--destinos`.

### PR #130 (era 2.110.0, va dentro de #131)
`migrar-tier2.py` dejaba lineas largas de `_learnings.md` sin ninguna via soportada, y al migrar
filas de una tabla sin cabecera escribia etiquetas falsas en Tier 3. Medido el 2026-12-09 en un
proyecto real: 59 lineas atrapadas (filas de tabla sin enlace y parrafos de secciones legacy
fechadas) y unas 330 etiquetas falsas en unos 175 topics tras un solo `--apply` de 2.89.0.

#### Fixed
- `cabecera_de_tabla()` solo toma la primera fila del bloque `|` como cabecera si la sigue una fila
  separadora (`|---|`). Antes, en la tabla de Topic Files (sin cabecera) la primera fila es una
  regla, y cada celda movida se escribia como `> **<regla ajena entera>:** texto`. Sin cabecera, la
  cita va sin etiqueta. Una tabla con `|---|` sigue llevando el nombre de su columna.
- Un parrafo de prosa de una seccion `## ` (`**Titulo.** cuerpo`, sin vineta) ya es migrable, con
  o sin enlace propio. No cuentan los encabezados (un `## ` largo es el ancla de
  `learning.patch --seccion`), las tablas, citas, comentarios, lineas sangradas, bloques de codigo,
  el preambulo antes del primer `## ` ni Quick Reference, Topic Files y Related. El aviso de
  arranque cuenta lo mismo.
- Si el corte del titulo deja fuera el enlace de la linea (un parrafo con `[[learnings/x]]` en el
  caracter 1277), el enlace se anade al final de la linea corta, o de la ultima celda recortada:
  la linea no pierde su destino.

#### Added
- `--destinos <tsv>`: filas `<prefijo><TAB><topic>` que dan destino a lineas largas sin enlace. La
  linea acortada lleva `[[learnings/<topic>]]` en la misma escritura y con el mismo respaldo.
  Sale 2 sin escribir con un TSV mal formado (sin TAB, `<topic>` sin cambiar, topic inexistente,
  prefijo de menos de 8 caracteres o que casa con dos lineas largas). Un prefijo que ya no casa
  solo avisa, asi que la misma lista se puede pasar otra vez.
- El dry-run imprime, bajo cada fila de tabla o parrafo sin enlace, la fila lista para el TSV
  (`    destino (fila para --destinos, cambia <topic>): ...`). `/migrar-tier2-3t` la ensena, pide el
  topic a la persona y repite el dry-run con `--destinos` antes del si. Sus bloques de Step 1 y
  Step 3 pasan la lista (`--destinos`) cuando existe, y Step 0 borra la de una corrida anterior.
- Una linea con TAB: la fila propuesta usa solo el texto antes del primer TAB (un campo del TSV no
  puede llevarlo); si ese trozo no da un prefijo unico, no hay fila.
- `test-migrar-tier2.sh` secciones 11 y 12 (la 12 ejecuta los bloques de la plantilla) y un caso
  de cabecera en la 9. Con el `migrar-tier2.py` de
  2.89.0 (y su plantilla) fallan 30 comprobaciones.

### PR #132 (era 2.114.0)
El plugin no cambia de conducta; cambia `tools/run-tests.sh`, el que corre todas las suites.

#### Fixed
- `tools/run-tests.sh` ya no quita el candado de una corrida viva desde otro espacio de pids
  (`p-d4a09292da`). Caso real, 2026-12-09: el sandbox de codex (bwrap `--unshare-pid`) comparte
  `/tmp` con el anfitrion. Dentro, el pid de una corrida viva del anfitrion no existia: `kill -0` lo
  dio por muerto, le quito el candado y dejo escrito su propio pid, 2, que en el anfitrion es
  kthreadd; las corridas del anfitrion lo quitaban luego por «reusado». Dos suites a la vez y un
  mutation-check de 7,6 h. Volvio a pasar el 2026-12-11, con la suite de otra rama. Ahora el
  candado guarda tambien el espacio de pids de su dueno (`ns`), y el dueno toca un `latido` cada 2 s.
  Si el dueno muere sin soltarlo (kill -9), su latido, que lo ve en su espacio, quita el candado. Al
  salir, una corrida suelta el candado solo si es suyo por pid Y por espacio: en dos sandboxes el
  mismo numero (2, el del bwrap) es de procesos distintos, y una corrida que esperaba borraba al
  morir el candado vivo de la otra.
  - Mismo espacio, o sin `/proc/self/ns` (macOS, Git Bash): como antes.
  - Desde el espacio raiz, un candado de otro espacio: se busca en `/proc` el proceso de ese
    espacio con ese pid de dentro (`NSpid`); si esta, se espera, sin comparar su hora (un dueno en un
    sandbox con el `/proc` del anfitrion guarda la de otro proceso); si no, se quita. Un
    candado sin `ns` cuyo pid y hora casan con un proceso anidado es de una corrida vieja dentro de
    un sandbox: se espera.
  - Desde dentro de un sandbox no se ven los demas espacios: un candado de otro espacio, o sin `ns`
    (del anfitrion con una version vieja), se espera y nunca se quita, tampoco con el latido parado:
    un dueno congelado (Ctrl-Z al grupo) y uno muerto con todo su sandbox se ven igual, y robar al
    congelado dejaria dos corridas a la vez (decision del usuario, d214). El aviso dice como quitarlo
    a mano si su dueno ya no existe.
- `tools/test-run-tests.sh`: seccion nueva. Lector en un sandbox: dueno vivo con `ns`, dueno vivo
  sin `ns`, latido viejo (espera y dice como quitarlo a mano), latido fresco (y al matar al lector,
  con el mismo pid que el dueno, el candado ajeno sigue) y dueno muerto con kill -9 cuyo latido
  quita el candado. Lector en el anfitrion (solo en el espacio raiz; si no,
  SKIP): dueno vivo en un sandbox, ese dueno muerto, dueno viejo sin `ns` dentro de un sandbox, y
  dueno vivo en un sandbox sin `/proc` propio.
  Mas dos asertos: el dueno guarda su `ns` y su latido. Crea el otro espacio con `unshare -Urpf` o
  con un bwrap (el del PATH o el que trae codex); sin ninguno, SKIP. Los candados de prueba que
  imitan a una corrida de hoy llevan `ns`, asi la suite tambien pasa dentro de un sandbox. Contra el
  `run-tests.sh` de 2.103.0 fallan 18 asertos.
- `tools/mutation-check.sh`: once mutaciones nuevas del espacio de pids y del latido; las de
  «candado muerto bloquea» y «pid reusado espera» apuntan a las lineas nuevas.

#### Limites
- Los turnos de la cola no guardan su espacio de pids: un sandbox puede borrar el turno vivo de
  una corrida del anfitrion y desordenar la cola. El candado sigue dejando una corrida a la vez.
- Un candado sin `ns` (de una version vieja) cuyo dueno murio no lo quita un lector dentro de un
  sandbox: un sandbox no quita un candado que no ve como suyo (decision del usuario, d214). Lo
  quita la siguiente corrida del anfitrion, o a mano: el aviso dice como.
- Si muere el sandbox entero de un dueno (con su latido), un lector dentro de otro sandbox espera
  hasta que una corrida del anfitrion lo quite (al momento) o alguien lo borre a mano; el aviso
  dice como.

### PR #133 (era 2.117.0)
`test-step8-tomados.sh` en verde en Windows. Tras 2.104.0 (el aviso del Step 8), platforms en main
(run 49135746772) daba 4 fallas de 15 en Windows: la prueba aislaba el home con `HOME`, pero
`tomados.ruta_marcas` usaba `os.path.expanduser("~")`, que en Windows ignora `HOME` y toma
`USERPROFILE`; y la prueba calculaba la ruta esperada en forma de Git Bash (`/tmp/...`) mientras
Python la ve nativa (`C:\...`).

#### Fixed
- `tomados.ruta_marcas` y la carpeta de sesiones de `marcar-retomar.py` leen `HOME` si esta puesto,
  como el hook `tomado-por.sh` (`$HOME/.claude/projects`), y normalizan la ruta con `abspath`.
- `test-step8-tomados.sh` codifica el proyecto y compara las rutas de la seccion 8 en forma nativa
  en Windows (`cygpath -w`), la misma que ve el hook con el cwd nativo de Claude Code.
## [2.127.0] - 2026-12-21
El arranque de sesion tardaba 7-9 s con memorias grandes y se cortaba a los 10 s: medido en uso real, el
9,3 % de los arranques de 30 dias (90 de 969) empezo sin reglas ni avisos. El tiempo estaba en tres
scripts que releian o recalculaban de mas. La salida no cambia.

### Changed
- `scan-secrets.py`: un prefiltro salta el texto que no puede contener ningun patron, y una cache salta
  los archivos que ya salieron limpios. Un patron nuevo o editado sin literal declarado apaga el
  prefiltro entero y se barre todo. La cache va por ruta, tamano, mtime, ctime e inodo, y se tira si
  cambia el script.
- `journal-compact.py`: al buscar un pendiente en los mensuales solo parsea las filas que citan su id.
- `journal-compact.py` y `learnings-migracion.py`: el primer bloque de codigo se busca una vez por
  archivo, no una vez por regla.

### Added
- `THREET_SCAN_CACHE=0` apaga la cache y el prefiltro de `scan-secrets.py`: el barrido de antes.
- `tools/bench/`: compara dos versiones del plugin (misma salida, `ident.py`; tiempo, `hooks_paired.py`)
  sobre memorias sinteticas (`mkfixture.py`). Comandos en `tools/bench/README.md`.
- `test-scan-secrets-cache.sh`, `test-monthly-rows-solo.sh`, `test-regla-reescribible.sh` y 21 casos en
  `mutation-check.sh`.

### Notas
- Cambia una garantia: `scan-secrets.py` escribe su cache aun con `--count` o en seco. Va en
  `~/.claude/projects/<proyecto>/.scan-secrets-cache.json`, nunca en `memory/`, y no guarda texto ni
  secretos. En Windows la cache va apagada a proposito: ahi Python da la fecha de creacion como ctime, y
  una edicion con el mtime restaurado pasaria sin verse. El prefiltro si corre.
- Arranque completo, mediana de 15 rondas intercaladas en una maquina Linux con carga, sobre copias de
  memorias reales: 3,6 a 2,1 s (28 MB), 8,9 a 3,1 s (59 MB) y 9,6 a 2,7 s (95 MB). La de 95 MB no llega a
  la meta de 2,5 s que nos pusimos. Una memoria pequena no cambia (1,5 s). El primer arranque tras
  actualizar llena la cache: 8,5 a 4,1 s (59 MB, 5 rondas). macOS y Windows: sin medir.
- Esas memorias y los registros de uso real son privados. Con memorias sinteticas, que cualquiera puede
  generar (`mkfixture.py` y `hooks_paired.py --target session-start --reps 15`): L, 9,9 a 3,5 s; XL, 11,9
  a 4,1 s.
- Misma salida que 2.124.0 en 13 casos por memoria, sobre 4 memorias (`tools/bench/ident.py`); 2.125.0 y
  2.126.0 no tocan esos scripts. Los comparadores de hooks por evento y de `/checkpoint-3t` aun no estan en
  `tools/bench/`.

## [2.126.0] - 2026-12-21
`hilo_objetivo` lleva el tema del mensaje de bandeja que abrio la sesion (`p-bc86e28041`, F4 del
plan de hilos). `_tema_bandeja` exigia `<id>.md` y `bandeja_tema` en el mismo tool_result, y en 8
de 19 sesiones reales de un proyecto del usuario la ficha salia `bandeja: <id>` sin tema aunque la
sesion habia leido el mensaje: el id iba en el tool_use (un `cat` por SSH), salia despues del
frontmatter, sin `.md` (`=== <id>`) o en un listado `<id> | bandeja_tema: X`. Ademas tomaba el
primer tema que hubiera detras del id, y ese podia ser el del archivo siguiente.

### Fixed
- `_tema_bandeja` vale, en este orden: el tema en la misma linea del id (una palabra); el de un
  frontmatter, si la mencion es cabecera (`<ruta>/<id>.md`, `=== <id>`; no dentro de un campo
  `bandeja_*:` de otro mensaje), entre las dos solo hay lineas `---`, `bandeja_*:` o vacias, y el
  tool_use no nombra solo otros `<id>.md`; o, si el tool_use nombra N archivos `<id>.md` (o
  `<id>*.md`) y la respuesta trae N temas al principio de linea, el del lugar del id. Lee tambien las lineas numeradas de Read. Si nada cuadra, no adivina.
- Medido en 1392 lecturas (un id de bandeja en una transcripcion; 523 ids distintos) de 119
  transcripciones de ese proyecto. Las 313 lecturas que salen con tema, con el codigo viejo o el
  nuevo, se compararon con el `bandeja_tema` real: 257 bien y 0 mal (2.103.0: 107 bien y 39 mal).
  De las primeras ordenes de bandeja, 19 de 19 con su tema (antes 11). 28 lecturas que el codigo
  viejo acertaba sin evidencia quedan sin tema.

### Added
- `test-hilo-objetivo.sh` seccion 7b (19 casos; 11 caen sobre 2.103.0) y 16 mutaciones
  `objetivo-bandeja-*` en `tools/mutaciones/m_hilo.py`.

## [2.125.0] - 2026-12-20
`snippet.tarea_principal` ya no frena un `Proximo paso` que cita el mismo pendiente que la `Tarea
principal:` y, ademas, su plan. Medido en un proyecto del usuario (2026-12-07 a 2026-12-20): de 41
cierres con el check en SALTADO, 4 eran este caso. El agente solo copio el plan a la linea, sin cambiar
la tarea ni el estado.

### Fixed
- El plan del `Proximo paso` no cuenta como «otra cosa» si el paso cita un pendiente que la `Tarea
  principal:` ya cita. Un paso que cita solo un plan, u otro pendiente, sigue frenando.

Repetidos los 20 cierres reales de esa regla: dejan de frenar los 4 falsos y 2 mas en los que la regla
disparo por el plan. En esos 2 el agente mejoro el estado al corregir, pero esta regla no es la que
detecta ese defecto. Ningun otro bloqueo cambia.

## [2.124.0] - 2026-12-19
El hook de cierre callaba si no reconocia la ficha, y el snippet no se pegaba: la plantilla manda
esperar a que el hook lo pida. El hueco es de 2.33.0, pero se noto a diario desde el 2026-12-18, cuando
los agentes pasaron a escribir la ficha por Bash en vez de con Write. Medido en un proyecto del usuario:
426 cierres desde el 2026-11-20, 31 sin snippet, 23 de ellos por este hueco (16 el 2026-12-19).

### Fixed
- `checkpoint-close-guard.sh` resuelve `$PWD`, `$(pwd)`, `$HOME` y `$CLAUDE_PROJECT_DIR` en la ruta de la
  ficha (14 de los 23).
- Con un `/checkpoint-3t` y sin ficha reconocida, la busca por el `session_id` de su frontmatter: el
  script dentro de un bucle, o un segundo checkpoint que no lo vuelve a correr (9 de los 23). No la toma
  si sigue con el placeholder de Step 8 o no cambio desde que empezo el checkpoint: va a la mitad.
- Si Step 8b corrio y tampoco aparece, bloquea una vez y pide la ruta literal, en vez de callar.

Repetidas 859 paradas reales: las 23 se detectan, y las que ya se revisaban no cambian.

## [2.123.0] - 2026-12-19
`_revisar` admite una hora (`_revisar: 2026-12-18 10:30_`) y la ficha guarda el `session_id` de la
sesion que retoma. Los pide un servicio que cada 15 minutos despierta los pendientes que vencen.

### Added
- `pendiente.add`, `pendiente.window` y `pendiente.block` aceptan `--revisar "AAAA-MM-DD HH:MM"` (hora
  local). El emisor y el compactador rechazan una hora irreal. `_creado` y `_retomar` siguen sin hora.
- `marcar-retomar.py` la acepta en la linea de estado: `Esperando a <quien> (revisar AAAA-MM-DD HH:MM)`.
- `stamp-hilo.py` escribe `retoma: <session_id>` junto a `hilo_retoma`, si la ficha anterior lo tiene.
- `test-revisar-hora.sh`. Su caso 4 recorre las regex de `_revisar:` de bin/ y falla si una no ve la hora.

### Fixed
- Cinco lectores exigian `_` justo tras la fecha: con hora, el pendiente quedaba «sin fecha» en
  silencio. Los que trabajan por dia ignoran la hora.

Un compactador anterior a esta version manda a cuarentena un evento con hora: actualiza todas las
instalaciones que escriben en la misma memoria antes de usarla.

## [2.122.0] - 2026-12-19
Lo que espera a otra persona queda con fecha en `_revisar` y sin `_retomar`. Antes, un pendiente
marcado en un cierre y bloqueado despues conservaba la marca con la fecha de aquel dia, y quien lee
solo los campos lo veia como «toca hoy» sin nada que hacer. Dos casos reales de otro proyecto: uno
bloqueado una hora despues de marcarlo, y otro al dia siguiente que llevaba casi dos meses asi.

### Changed
- `pendiente.block` y `pendiente.window` quitan `_retomar` si la linea queda con un `_revisar`
  posterior a la fecha del evento. Los eventos llevan `quita_retomar`; los anteriores, sin ese
  campo, se aplican como antes.
- `marcar-retomar.py` (Step 8a2) lee tambien la linea de estado: con `Esperando a <quien> (revisar
  F) — …` bloquea el pendiente hasta F, y con `Aparcado hasta F — …` le pone esa ventana, si no lo
  estaba ya (`⏳`). Si la fecha ya llego o el pendiente tiene otro `_revisar` futuro, solo avisa.
- `marcar-retomar.py` no marca un paso `_bloqueado` cuya espera sigue viva. Con el `_revisar` ya
  pasado si lo marca: el paso es mirar si llego lo que esperaba.

Las marcas que ya existen en pendientes bloqueados no se limpian solas.

## [2.107.0] - 2026-12-10
`test-checkpoint-close-guard.sh` fallaba en macOS desde 2.99.0 (platforms en main): el bash 3.2
de macOS entregaba roto el JSON de los casos MCP, escrito con comillas escapadas dentro de `"$(…)"`,
y `json.loads` fallaba en cinco casos. Solo cambia la prueba; el plugin no cambia de conducta.

### Fixed
- Los casos MCP de la guarda de trabajo posterior guardan su JSON en variables y lo pasan ya
  expandido. En bash 5 cada entrada sale identica byte a byte a la de antes.

## [2.105.0] - 2026-12-10
`test-tomado-por.sh` en verde en macOS y en Windows. Tras 2.88.0, el job de macOS de platforms en main fallaba
con «rc=0 sin linea de resumen»: los 42 asertos pasaban, pero el bash 3.2 de macOS imprimia
«Terminated: 15 sleep 600» al matar, en el trap de salida, el `sleep` que hace de pid vivo, y esa
linea salia DESPUES de `RESULTADO`.

### Fixed
- El `sleep` que hace de pid vivo se lanza fuera de la tabla de trabajos de la shell
  (`VIVO=$(sh -c 'sleep 600 >/dev/null 2>&1 & echo $!')`): el trap lo sigue matando y bash ya no
  avisa de su fin. Las demas pruebas de bin/ y tools/ que lanzan un `sleep` de fondo lo matan con
  `kill` y `wait … 2>/dev/null`, que calla ese aviso; esta era la unica que lo mataba en el trap sin `wait`.
- En Windows fallaban los 3 asertos «cierre (prompt)»: el helper `prompt()` pasaba el texto como
  argumento a python3 y Git Bash convierte un argumento que empieza por `/` en una ruta de Windows,
  asi que `/checkpoint-3t` no llegaba como tal. Ahora va por stdin, que no se convierte (un prompt
  real llega asi, por el stdin del hook). Simulando esa conversion en Linux, la prueba vieja da esas 3
  fallas y la nueva 42/42.

## [2.104.0] - 2026-12-10
El cierre avisa si el `Proximo paso` que elige ya lo trabaja otra ventana viva (`p-f6e7be7f35`,
sobre el «tomado por» de 2.88.0). Antes el snippet podia mandar a la sesion siguiente a un pendiente
que otra ventana tenia marcado en `.tomados.json`, y nadie lo veia hasta que la otra llegaba.

### Added
- `tomados.consulta` y `tomados.ruta_marcas`: leen las marcas sin tomar el candado ni escribir, y
  devuelven `⚠ tomado por: p-…, el Proximo paso, lo trabaja la ventana viva «<nombre>» desde las
  <hora>` por cada id del paso que tenga marcado otra sesion viva. No cuentan la marca propia (por
  el `session_id` de la ficha; sin el no consultan), la de una sesion muerta ni la de una que ya
  cerro con session.add. Falla abierto.
- `marcar-retomar.py` (Step 8a2) llama a la consulta con los ids del paso. Solo avisa: la marca
  `_retomar` y el codigo de salida no cambian.
- `test-step8-tomados.sh` (15 asertos; 4 caen sobre 2.88.0) y 7 mutaciones en
  `tools/mutaciones/m_step8_tomados.py`.

## [2.103.0] - 2026-12-10
El repo es publico y entradas viejas del CHANGELOG nombraban proyectos privados del usuario y su
nombre de pila, igual que comentarios, plantillas, textos de prueba y fixtures (`p-77b0a5fc34`).
El plugin solo cambia de texto, no de conducta; `tools/run-tests.sh` corre una prueba nueva.

### Fixed
- CHANGELOG: 52 lineas con el nombre de un proyecto, y 10 que nombraban una instalacion por el
  nombre de su producto, dicen ahora «un proyecto del usuario» (o «proyecto A», «B»... en la tabla
  de 2.11.0, que compara varios); 57 lineas con el nombre de pila, con o sin tilde, dicen «el usuario». Sin reflujo: el archivo conserva sus lineas
  y las citas literales de `tools/recall-bench` siguen en su sitio. Las versiones viejas siguen en
  el historial de git; el historial no se reescribio.
- Comentarios y textos de prueba de `checkpoint-close-guard.sh`, `journal-compact.py`,
  `paso_ajeno.py`, `pendientes_afines.py`, `test-learning-retire.sh`, `test-learning-update.sh` y
  `tools/mutaciones/m_learning_retire.py`, y los fixtures `cierre-5790b9f2` y `cierre-9ce2e917`.
  Donde el codigo citaba esa instalacion por el nombre del producto (`journal-compact.py`,
  `print-pendientes-alcance.py`, `repair-plans-index.py`, `test-anchor-heal.sh`) dice ahora
  `proyecto-agentes`, como los `proyecto-edge` y `proyecto-docs` que ya usaba. El producto, sus
  agentes y su variable de entorno se siguen llamando por su nombre.
- El nombre de pila del usuario sale de 31 ficheros mas (comentarios, plantillas de
  `/checkpoint-3t`, textos y etiquetas de prueba, y la del caso que usa `tools/mutation-check.sh`).
  Queda solo, en minusculas, en el patron `ESPERA_OK` de `pendientes_afines.py`, que reconoce esa
  palabra en las notas: quitarla cambiaria que esperas detecta, y el usuario decidio dejarla.

### Added
- `tools/test-sin-nombres-privados.sh`, en `tools/run-tests.sh`: falla si un fichero trackeado
  nombra un proyecto de la lista. La lista no va en el repo: se lee de `NOMBRES_PRIVADOS` o de
  `$XDG_CONFIG_HOME/3-tier-memory/nombres-privados.txt` (fuera del repo; si esta dentro, falla). Sin lista
  sale SKIP. Antes de buscar planta un nombre en un temporal y exige encontrarlo.

## [2.99.0] - 2026-12-09
El aviso de trabajo posterior al checkpoint (H6, 2.73.0) cuenta las escrituras por MCP
(`p-7dfbd3f709`, opcion A de la decision d79). Medido en uso real: una sesion cambio produccion con
siete `chatbase_update_source` despues de su checkpoint y el aviso salio solo por un Bash de backup.

### Changed
- `checkpoint-close-guard.sh` → `es_trabajo`: una herramienta `mcp__<servidor>__<nombre>` aplicada
  (con resultado y sin error) cuenta como trabajo si el PRIMER verbo conocido de su nombre (partido
  por `_`, `-`, `.` y camelCase) es de escritura: update, create, delete, send, publish, upload,
  archive, add, set… Si es de lectura (get, list, search, read, query…), no cuenta. El nombre del
  servidor no se lee.
- Sin verbo conocido (opcion B, decision del supervisor): `execute_workflow` (correr un flujo de n8n)
  cuenta siempre; cualquier otra cuenta si su entrada trae `method: POST|PUT|PATCH|DELETE` y esa
  peticion no va a GraphQL. El metodo se lee dentro de un texto (`method: 'POST'` en un codigo) o
  como clave de la entrada (`{"method": "POST"}`). `run` y `execute` no son verbos de escritura:
  medido el 2026-12-07 en transcripciones reales (el corpus crece, y una sesion reanudada se cuenta
  dos veces), hay ~400 llamadas a `execute` de la API de Cloudflare y ~25 % escriben; el resto son GET
  o POST a GraphQL, y contarlas todas daria unos 300 avisos de mas. Con la regla de la entrada
  cuentan esas escrituras, ~40 `execute_workflow` y ~400 `javascript_tool` del navegador que hacen
  fetch con un metodo que escribe (en la muestra, correr, archivar o cambiar flujos de n8n).

### Limites conocidos
- Una herramienta generica que escribe sin `method:` en su entrada (un `exec` de SQL, un cliente con
  `.post(` ) no cuenta.
- GraphQL se reconoce por la palabra `graphql` a menos de 120 caracteres del `method:`; una mutacion
  GraphQL no cuenta.
- `tabs_create_mcp` (abrir una pestana del navegador) cuenta: un aviso de mas posible. Lo mismo un
  nombre con `pin`, `label` o `post` como sustantivo.
## [2.97.0] - 2026-12-09
`test-expire-reopen.sh` con fechas relativas a hoy: la suite tenia una bomba de tiempo.

### Fixed
- El pendiente "nuevo" del fixture llevaba `_creado: 2026-09-10` fijo y la prueba lo caduca con
  `--days 90`: el 2026-12-10 UTC cumplio 91 dias y la suite fallo ("el nuevo sigue", "indice byte a
  byte"), en el CI de main y de todos los PR. Con la hora de Mexico aun pasaba, por eso no se vio en
  local. Ahora es hoy menos 10 dias.
- El `_revisar` "futuro" del caso de la valvula era `2027-01-01` y habria fallado igual desde esa
  fecha. Ahora es hoy mas un ano.

## [2.91.0] - 2026-12-07
`learning.retire --motivo duplicada|superada` exigia `--por N`, el numero de la regla que queda. Un
topic escrito con vinetas no tiene numeros: `--por` no podia nombrar esa regla y el compactador iba a
cuarentena («no hay regla #N»). En el proyecto que lo reporto hubo que retirar 3 vinetas duplicadas como
`obsoleta`, que no era el motivo real (`p-38dff6817d`).

### Added
- `learning.retire --por-prefijo P`: nombra la regla que queda por el inicio de su texto, igual que
  `--match-prefix` (sin enfasis, sin mayusculas). Tiene que casar una sola regla del mismo topic,
  distinta de la que se retira y viva; si no, cuarentena `ambiguous`, `ciclo` o `no-anchor`, sin
  escribir nada. La marca dice `por #N` si la regla es numerada con un numero unico (la misma
  marca que `--por N`), y si no `por «P»`, con P sin enfasis, comillas invertidas, parentesis,
  comillas angulares ni corchetes, y cortado a 80 caracteres. `--por` y `--por-prefijo` no van juntos; `obsoleta`
  no lleva ninguno.
- `test-learning-retire.sh` seccion 16 (roja antes del arreglo) y 3 mutaciones en
  `m_learning_retire.py`: sin comprobar que sea otra regla, que sea una sola o que siga viva.
  `/consolidate-3t`, `/checkpoint-3t` y el pie del recall nombran `--por-prefijo`.

## [2.89.0] - 2026-12-07
El aviso de arranque `BACKFILL PENDIENTE` contaba las sesiones ya cerradas con `/checkpoint-3t`.
El checkpoint sella `session_id` en la ficha, pero no escribe en `.backfill-progress.json`, y el
aviso solo leia ese fichero. Despues `/backfill-3t` no encontraba nada que importar, porque si lee
el sello. Medido en este repo el 2026-12-07: el aviso decia 28 y solo 7 estaban pendientes de verdad.

### Fixed
- `session-start.sh` descuenta las transcripciones cuyo id esta sellado en el frontmatter de una
  ficha de `memory/sessions/`. Usa el mismo patron y la misma ventana de 600 caracteres que
  `match-session-file.py`, y solo cuenta el sello dentro del frontmatter: un `session_id:` citado
  en el cuerpo no silencia una sesion. Una ficha que no se puede leer no descuenta su sesion; si falla el bloque entero, no descuenta ninguna.
- `test-session-start-json.sh` seccion 3c: ficha sellada, id solo en el cuerpo, sin rastro, y el
  caso todo resuelto.

## [2.88.0] - 2026-12-07
«Tomado por» (`p-fdfc2fa06c`, C1 de `plan-tomado-por`): cuando dos ventanas vivas del mismo proyecto
trabajan el mismo pendiente, ahora lo saben las dos. La que llega recibe «⚠ tomado por: p-… lo
trabaja también la ventana <nombre> desde las <hora>»; la que ya estaba recibe, una sola vez por
ventana, «⚠ te lo tomaron: la ventana <nombre> tomó p-… a las <hora>; lo que haga ahí es suyo».
Solo avisa, nunca bloquea. Medido el 2026-12-05 en 395 sesiones de una maquina: 3 choques reales,
uno con daño (una sesion borro el pool de prueba de otra que lo tenia); la que borro habia tomado
el pendiente primero, por eso el aviso llega tambien a la que ya estaba (decision d24).

### Added
- `bin/tomados.py` y el hook `bin/tomado-por.sh` (UserPromptSubmit y PostToolUse de
  Bash|Edit|Write|MultiEdit|NotebookEdit|Skill). La marca vive fuera de memory/, en
  `~/.claude/projects/<proyecto>/.tomados.json`, con un candado y escritura atomica porque la
  escriben varias sesiones a la vez.
- Marca lo mismo que cuenta como trabajo `paso_ajeno.trabajo_propio`: el id en el prompt (de un
  snippet `Retomamos:`, solo la tarea recibida, no los extras), un `pendiente.add`/`update`/`resolve`
  que salio bien, y un Edit/Write con el id en la ruta, fuera de memory/ y de un temporal (regla de
  2.77.0). Leer, grep, relate, block, window, retomar, marcar-retomar, un commit, un mensaje de otra
  sesion o un update que fallo no marcan. Como en `trabajo_propio`, nada de lo que se hace en el
  turno de `/checkpoint-3t` (tecleado o lanzado con la herramienta Skill) marca, hasta el siguiente
  prompt: el cierre corrige y cierra pendientes ajenos, y eso es ordenar, no trabajar. Las marcas
  que la sesion ya tenia siguen hasta su `session.add`; un `session.add` que salio bien las quita
  (archivo `.tomados.cerradas.json`). Lo destapo el replay de las transcripciones reales: en el
  caso 12 un solo Bash del cierre hacia `resolve` y `session.add`, y el aviso salia otra vez.
- Vida: la sesion vive si su `pid` en `~/.claude/sessions/*.json` (archivo interno de Claude Code,
  sin documentar) vive; sin ese archivo, o en Windows, si se movio en las ultimas 2 h. Una marca de
  una sesion muerta se borra.
- `test-tomado-por.sh`: los casos 3, 7, 12 y 13 de la medicion, reconstruidos como eventos de hook
  con ids inventados; 8 procesos que marcan a la vez; falla abierto; lo que no marca; el cierre.
  Contra 2.77.0 falla en 22 de 42 asertos (los otros 20 esperan silencio). Doce mutaciones nuevas
  en `tools/mutation-check.sh` (`m_tomados.py`). En Windows Python escribe CRLF (2.83.0): dentro de la prueba, `python3`
  sale sin `\r`; con la salida en CRLF simulada en Linux pasa entera. Ademas, un replay local de las transcripciones
  reales de los cuatro casos (no publicado: son datos privados) da los avisos a las horas de la medicion
  del plan, con unos segundos de diferencia: caso 3, la que llega a las 00:00:58 y la que borro despues a las 00:02:41;
  caso 7, las dos a las 06:05; caso 12, 21:59:37 y 00:52:40; caso 13, 21:47:27 y 21:51:04.

### Limites
- No ve otra maquina (el VPS) ni una sesion que trabaja sin nombrar el id. Un pid reutilizado hace
  pasar por viva a una sesion muerta. Una sesion cerrada sin `/checkpoint-3t` cuyo archivo de pid ya
  no existe cuenta como viva hasta 2 h tras su ultimo movimiento.
- Un pane abierto antes de actualizar el plugin no carga el hook nuevo: el aviso sale en las
  sesiones que arrancan despues.
- No avisa antes de borrar (C2, decision d29: no por ahora).

## [2.87.0] - 2026-12-07
Dos ajustes de `snippet.tarea_principal` (2.79.0), decididos por el usuario (d93, d94). La regla
frena el cierre de una sesion cuyo `## Como retomar` no nombra bien la tarea principal del hilo.

### Changed
- Empate de fechas (`p-30c927d042`, d93): con un hijo del hilo aparcado y otro esperando que
  vuelven la misma fecha, la linea de estado puede empezar por `Aparcado hasta` o por `Esperando a`.
  Hasta 2.86 solo pasaba `Aparcado`, por el orden alfabetico de `estado_hilo`, que ahora devuelve
  tambien `empates` (las formas de todos los hijos que vuelven esa fecha).
- `cerrada` sin `sigue` (`p-ab7bf93ed0`, d94): `Tarea principal: <recibido> — cerrada.` sin un
  `sigue <id>` frena si el recibido esta cerrado y otro pendiente del hilo sigue abierto; la
  correccion propone `cerrada; sigue <id>`. Con el hilo cerrado, `cerrada.` sola sigue pasando. Solo
  aplica a un recibido con id `p-`: con el recibido abierto, o con un plan como recibido (sin id
  `p-`), no frena, porque un `cerrado` que habla de otra cosa (una fase) no es el estado de la tarea.
- Plantilla `checkpoint-3t-step8.md`: las dos reglas, donde describe lo que exige el audit.

### Tests
- `test-tarea-principal.sh`: 13 asertos nuevos (53 en total); 4 rojos contra 2.83.0 y verdes con
  el cambio. Mutaciones `tp-empate-primero`, `tp-empate-cualquier-fecha`, `tp-cerrada-sin-sigue`,
  `tp-cerrada-rec-abierto`, `tp-cerrada-plan`, `tp-cerrada-mayuscula`; `tp-hijo-antes` sigue la linea nueva.

## [2.84.0] - 2026-12-07
La orden de enlace que imprime `migrar-tier2.py` (2.78.0) lleva `[[learnings/<topic>]]` para que la
persona ponga el topic. Si se corria sin cambiar `<topic>`, `learning.patch` la aceptaba y el indice
quedaba con un enlace roto (`p-ea6b380abe`).

### Fixed
- `learning.patch` rechaza un `--nuevo` que lleve `[[learnings/<topic>` sin cambiar (tambien con
  alias, `[[learnings/<topic>|x]]`). El emisor sale con error y no escribe evento; el compactador
  pone en cuarentena un evento escrito a mano con ese texto. Un `--viejo` con el marcador si pasa:
  es lo que arregla un enlace que ya se rompio.
- `test-learning-patch.sh` seccion 10 y 2 mutaciones nuevas en `m_learning_patch.py` (una en el
  emisor y otra en el compactador). `/migrar-tier2-3t` avisa del rechazo.

## [2.83.0] - 2026-12-07
Arreglo de una prueba de 2.79.0 en Windows. platforms.yml sobre c16e78f fallo en windows-latest:
`test-tarea-principal.sh` comparaba «ninguno» con «ninguno\r». En Windows Python escribe CRLF y el
`read` de bash deja el `\r` pegado al ultimo campo. El codigo que la prueba comprueba
(`snippet.tarea_principal`, `PLANTILLA`) no cambia.

### Fixed
- `test-tarea-principal.sh`: el script que lee los marcadores de la plantilla escribe con
  `newline='\n'`. Un aserto nuevo lo comprueba en Linux con un `sitecustomize` que pone la salida en
  CRLF, como Windows: rojo antes del arreglo, verde despues. Mutacion `marcadores-crlf`.

## [2.79.0] - 2026-12-06
F5 del plan de hilos, entrega 2 (`p-891d36d7bd`; diseno `research/diseno-cierre-hilos-f3` §6-§8,
decisiones 3 y 6 del usuario del 2026-12-02). La entrega 1 (2.76.0) dio al cierre la linea
`Tarea principal:` y las lineas de estado, pero nada las exigia: un cierre podia seguir sin nombrar
la tarea recibida (H2) o decir `Ninguno` con trabajo aparcado (H1).

### Added
- `checkpoint-audit.py` → `snippet.tarea_principal`, que **bloquea** (`SALTADO`) en fichas desde
  2026-12-07 cuando la ficha recibio un paso (`hilo_paso`) o guarda su primera orden
  (`hilo_objetivo`) y: el bloque no lleva `Tarea principal:` con el hilo abierto; la linea no cita el
  `hilo_paso` sellado; `cerrada; sigue <id>` apunta fuera del hilo; el `Proximo paso` cita otra cosa
  y la tarea principal no lleva estado con fecha; la linea de una sola forma dice `Ninguno` con un
  pendiente abierto del hilo, no nombra la tarea principal, o no lleva el estado y la fecha del
  pendiente del hilo que vuelve antes; o `Tarea principal:` trae el texto de la plantilla. El hilo
  sale del sello de la ficha (`hilo_paso`, `hilo_hoy`, `hilo_trabajados`, `hilo_planes`, lo nacido
  en la sesion), no del snippet. Para `sigue <id>` vale tambien un pendiente ligado al recibido por
  `_relacionado`.
- `pendientes_afines.py`: funciones puras `miembros_abiertos`, `vuelta`, `estado_hilo` y
  `revisar_tarea_principal` (reciben la lista de pendientes: el replay les pasa el estado de la fecha).
- El prompt del recordatorio de calendario (Step 8c) lleva `Tarea principal: … (<id>)`, y
  `recibido()` corta el campo en `Contexto:` y `Comprueba:`: antes los ids de `Comprueba: … Despues:
  p-…` entraban en `hilo_paso`.
- `test-tarea-principal.sh` (contra 2.76.0 caen sus asertos nuevos; los que pasan alli son de no
  regresion) y `tools/mutaciones/m_tarea_principal.py` (una mutacion por pieza, todas caen).
  `ver también p-…` en el `Proximo paso` es una referencia, no otro objetivo. La plantilla sin
  rellenar se reconoce por sus marcadores: cualquier `<…>` de varias palabras y los de una palabra
  que usan las plantillas (`<hilo>`, `<id>`, `<plan>`…), no cualquier `<palabra>`: `<head>` en un
  snippet real no es plantilla (revisores r1 y r2). La prueba lee los marcadores de la plantilla.

### Changed
- Una linea de estado con el texto de la plantilla sin rellenar (`<quién>`, `[[sessions/<ficha>]]`,
  `AAAA-MM-DD`) ya no es una linea de estado (`snippet.proximo_paso` SALTADO).

### Removed
- `snippet.titulo_paso` (aviso desde 2.63.43): con el cierre nuevo el titulo nombra el hilo y el
  paso puede ser otra cosa (caso 3 del diseno). Lo sustituye `snippet.tarea_principal`. Fuera
  tambien de la revision del cierre, de `test-paso-ajeno.sh` y de sus dos mutaciones.

### Limites
- Replay con el estado de la fecha de cada cierre (eventos del journal de otro proyecto hasta su
  checkpoint; `research/evidence-auditoria-hilos-2026-11-27/f5_replay_tarea_principal.py` y `.out`):
  los 25 casos de `cases_hilo.json` (17 sustituidos, 8 «Ninguno» aparcados) bloquean su cierre real
  (en los sustituidos es trivial: ningun cierre anterior a 2.76.0 trae `Tarea principal:`) y aceptan
  un cierre nuevo que el propio script arma con el estado del hilo (sintetico, no escrito por un
  agente). De los 159 cierres «Ninguno» (158 en la auditoria: una ficha del
  2026-11-27 se escribio despues de medirla), los 46 «todo
  cerrado» siguen en «Ninguno» en 43; los 3 restantes, revisados a mano, si tenian trabajo del hilo
  abierto (2 los bloquea el check). De los 98 «aparcado con fecha», el hilo ve trabajo abierto en 43
  (23 de 31 desde el 12-nov): las fichas anteriores no tienen `hilo_trabajados` (2.70.0) y 34 de los
  47 restantes de esa epoca citan pendientes de otras fichas. Las 15 de «espera» y «otra sesion»
  salen «Ninguno» con la definicion de hilo de 2.70.0. El check solo bloquea fichas con sello.
- Limite conocido, aceptado por el usuario (d57): el criterio de cierre de F5 pedia que los 97
  «Ninguno» con trabajo aparcado salieran «Aparcado hasta»; el replay da 43 de 98. Las fichas
  anteriores al 11-nov no tienen los campos del sello (`hilo_trabajados`, 2.70.0) y el check no
  puede ver su hilo. Se mide en F7 del plan, con fichas escritas despues de esta version.

## [2.78.0] - 2026-12-06
Una linea vieja de `_learnings.md` fuera del Quick Reference (las secciones `## <tema>` con
vinetas) no se podia corregir por el journal. Para que `migrar-tier2` moviera 8 lineas sin enlace,
otro proyecto tuvo que editar el indice a mano y luego `--reseal` (`p-f559de70c1`, reportado por
otra sesion).

### Added
- `learning.patch --seccion "<Titulo>" --match-prefix P --viejo ... --nuevo ...` cambia un trozo
  exacto de una linea de la seccion `## <Titulo>` de `_learnings.md`. Tiene las mismas guardias que
  los otros dos selectores. El titulo casa entero: `Despliegue` no es `Despliegue avanzado`. La
  busqueda no sale de esa seccion. Se niega si la seccion no existe, si el titulo sale dos veces, o
  si es Quick Reference (para eso esta `--quickref-prefix`), Topic Files o Related. `seccion` no va
  con `topic` ni con `quickref_prefix`. El emisor imprime `l-indice`. El compactador lo comprueba
  todo otra vez.
- El dry-run de `migrar-tier2.py` imprime, debajo de cada linea de `_learnings.md` que no apunta a
  ningun fichero, la orden `learning.patch` que le anade `[[learnings/<topic>]]`: con
  `--quickref-prefix` en el Quick Reference y con `--seccion` en otra seccion. La orden se comprueba
  con las funciones del compactador antes de imprimirla. Solo `<topic>` lo elige la persona. La
  linea va aparte y sangrada, asi que la plantilla sigue agrupando los motivos igual.
  `/migrar-tier2-3t` explica como usarla.
- `test-learning-patch.sh` seccion 9, `test-migrar-tier2.sh` seccion 10 (de punta a punta y sin
  nada fuera de banda) y 7 mutaciones nuevas en `m_learning_patch.py` y `m_migrar_tier2.py`.

## [2.77.0] - 2026-12-05
`hilo_trabajados` (lo que la sesion trabajo, `paso_ajeno.trabajo_propio`) ya no cuenta un pendiente
porque la sesion edito, fuera de memory/, un archivo que lo cita en su texto (`p-9a91222f5c`, F1 de
`plan-tomado-por`). Un Edit/Write cuenta solo si el id va en la RUTA del archivo (la carpeta o el
archivo del pendiente, p. ej. `handoffs/<tema>-p-…/`) y esa ruta no es un temporal
(`.goalspec/`, el scratchpad de la sesion, el temp del sistema: `/tmp`, en macOS el TMPDIR de
`mktemp`, en Windows el Temp del perfil). Caso real (2026-12-05): el payload de goalspec
y un script del scratchpad citaban `p-fdfc2fa06c` y ese pendiente entro en `hilo_trabajados` sin
que la sesion lo tocara; en la medicion de choques, los casos 1 y 6 eran documentos de otra tarea
que solo mencionaban el id.

### Changed
- `paso_ajeno.trabajo_propio`: la rama de Edit/Write/MultiEdit/NotebookEdit mira `file_path` (o
  `notebook_path`), no todo el input; nuevo `_es_temporal`. Decision del usuario (d31, 2026-12-05),
  elegida entre esta regla y otra que solo quitaba los temporales.
- `test-paso-ajeno.sh`: el modo `edita` era un Edit de `src/app.py` con `# <id>` en el texto; ahora
  la ruta lleva el id. Cambio a proposito: esa forma es la de una cita y ahora no cuenta (modo
  `cita`, nuevo). Modo `temporal`, nuevo: Writes con el id en la ruta y el texto en `.goalspec/`
  (absoluta y relativa), el scratchpad, el TMPDIR de macOS (con y sin `/private`) y el Temp
  de Windows; cae si cualquiera de ellos cuenta. Las dos pruebas nuevas caen contra el codigo de 2.74.5 y la de `edita` cae
  contra un arreglo que no cuenta ninguna edicion. Tres mutaciones nuevas en
  `tools/mutation-check.sh` (`m_trabajo_edit_ruta.py`).
- Textos que describen la regla: `stamp-hilo.py`, `pendientes_afines.py`,
  `templates/checkpoint-3t-step8.md`.

### Fixed
- `tools/replay-trabajo-propio.py`: con el uso que documenta (`VIEJO="$(mktemp)"`) se caia, porque
  una ruta sin `.py` no da spec; ahora carga con `SourceFileLoader`. Una transcripcion borrada entre
  el listado y la lectura (una sesion viva) se cuenta en `desaparecidas al leer` en vez de caer.

### Medido
- Replay (`tools/replay-trabajo-propio.py` contra el `paso_ajeno.py` de origin/main, `--excluir`
  la sesion del cambio), corpus del 2026-12-05 18:27 (-06:00), 510 transcripciones: 1473 pares
  (transcripcion, id) trabajados antes; 55 dejan de contar; 0 nuevos. De los 55, 17 son ids de
  prueba (`p-a0000000…`, `p-0123456789`, `p-ffffffffff`…).
- Clasificacion a mano (dos revisores leyeron cada caso en su transcripcion) de los 31 pares de
  archivos del proyecto que contaban solo por una edicion: 21 citas, 7 trabajo real y 3 dudosos.
  Los otros 19 pares de ese corpus eran temporales.
- Choques entre sesiones (`medir_choques.py` de la medicion de `plan-tomado-por`, 400 sesiones): los
  candidatos bajan de 15 a 13; salen los casos 1 y 6 (falsos) y siguen los reales 3, 7, 10 y 12.

### Limites conocidos
- Deja de contar 6 trabajos reales y 3 dudosos de esos 31: sesiones que avanzaron un pendiente
  editando archivos cuya ruta no lo nombra, sin que el usuario lo nombrara y sin un
  `pendiente.update`/`resolve` fuera del cierre. El usuario lo eligio sabiendolo (d31).
- Un archivo cuya ruta lleva el id sigue contando aunque la edicion sea de otra tarea: 1 caso en el
  corpus (una sesion que edito la carpeta de otra tarea con el id del pendiente en su nombre).
- `paso_ajeno.otras_ventanas` (el aviso de "otra ventana") y `hilos_sin_reconciliar` tienen su
  propia copia de la regla vieja (el id en cualquier parte del input); no cambian aqui
  (`hilos_sin_reconciliar`: `p-4991dc38a9`).

## [2.76.0] - 2026-12-06
F5 del plan de hilos, entrega 1. El cierre del checkpoint cambia de forma
(H1 y H2 de la auditoria de hilos; diseno aprobado por el usuario el 2026-12-02,
`research/diseno-cierre-hilos-f3`). Hasta ahora, si hoy no habia nada que hacer, el cierre decia
`Ninguno — …` aunque el hilo tuviera trabajo aparcado con fecha, y cuando la tarea recibida quedaba
aparcada otro pendiente subia a `Proximo paso` y el snippet dejaba de nombrarla.

### Changed
- El cierre de una linea empieza por el estado de la tarea principal: `Aparcado hasta AAAA-MM-DD —
  …`, `Esperando a <quien> (revisar AAAA-MM-DD) — …`, `Lo lleva otra sesión — … en
  [[sessions/<ficha>]]`, o `Ninguno — <hilo> cerrado: …` solo si del hilo no queda nada abierto.
  `checkpoint-audit.py` acepta las cuatro (`pendientes_afines.forma_una_linea`; sin tildes ni
  mayusculas, la palabra primera). Cada una lleva su dato: `Aparcado hasta` la fecha justo detras,
  `Esperando a` su `revisar AAAA-MM-DD`, `Lo lleva otra sesión` la ficha `[[sessions/<ficha>]]` con
  nombre; sin el, o con otra etiqueta del snippet (`Proximo paso:`) escondida debajo, tambien tras
  una vineta, no es el caso 5 (adversario externo, dos rondas antes de publicar). Les aplica las guardias que hasta ahora solo miraban `Ninguno`:
  `snippet.hilo`, `snippet.sigue_abierto`, `snippet.ninguno_defecto`, `snippet.ninguno_bloqueo` y
  `snippet.ninguno_plan_activo`. Antes, `Aparcado hasta …` salia SALTADO en `snippet.proximo_paso`.
- El snippet lleva una linea nueva, `Tarea principal: <tarea> (<id>) — <estado>`, debajo de
  `Retomamos:` (Step 8 de la plantilla). `stamp-hilo.py` sella `hilo_paso` desde ella y guarda el
  `Proximo paso` recibido en un campo nuevo, `hilo_hoy`, cuando es otra cosa. Sin la linea, el sello
  es el de siempre. Antes, en el caso 3 del diseno, el sello tomaba el pendiente secundario como paso
  recibido.
- Los que preguntan «¿esto lo recibio la sesion?» leen `hilo_paso` y `hilo_hoy`
  (`pendientes_afines.recibidos_sello`): el hilo (`pendientes_afines.hilo`), `marcar-retomar.py` (la
  marca `_retomar` consumida), `snippet-vigente.py`, `snippet.paso_no_trabajado` del audit y el mod
  pendientes (`pendientes-ahora.py`, con caida a `paso` si el 3-tier-memory instalado es anterior;
  el mod sube a 0.3.3 para que las instalaciones lo reciban).
- `checkpoint-close-guard.sh`: un Edit que solo toca `Tarea principal:` tambien pide la revision del
  cierre (`MARCAS_EDIT`). Sus consejos de rehacer el paso proponen la linea de estado.
- Con el estado `cerrada; sigue <id>` la tarea principal es el id que sigue
  (`pendientes_afines.tarea_viva`): el cerrado no se sella ni dispara el aviso de snippet viejo.
- Los consejos (`corrige`) del audit que proponian `ninguno — …` para trabajo aparcado o de otra
  sesion (`snippet.proximo_paso` por espera de uso, `paso_compartido`, `paso_no_trabajado`,
  `paso_otra_ventana`, `ninguno_plan_activo`) proponen ahora la linea de estado.
- `print-como-retomar.py` no cambia: ya imprimia cualquier linea sin bloque como el caso 5.

### Pruebas
- `test-linea-estado.sh` nueva, en rojo contra 2.74.4. `test-marcar-retomar.sh` seccion 12-bis
  (2 asertos, rojos antes) y `test-hilo-propio.sh` (la linea de estado que piden los avisos se
  acepta). 20 mutaciones nuevas (`m_linea_estado.py`).

### Limites
- Nada bloquea todavia que el cierre lleve `Tarea principal:`, ni que esa linea cite el paso
  sellado: eso es `snippet.tarea_principal`, la entrega 2 de F5. Tambien quedan para la entrega 2:
  retirar `snippet.titulo_paso`, la linea `Tarea principal:` en el prompt del recordatorio de
  calendario, y el replay sobre los cierres reales.
- Un Edit que cambia solo la linea de estado (sin `## Como retomar` ni `Tarea principal:` en el
  texto nuevo) no dispara la revision del cierre; con `Ninguno` pasaba igual.

## [2.75.0] - 2026-12-05
`/consolidate-3t` dejaba de servir en un topic escrito en vinetas o en pasos: de 71 pares de un
proyecto real, 2 eran duplicados. Los otros 69 eran pasos de una lista, keywords sueltas, filas de
ejemplo o registros de paginas distintas, y volvian a salir en cada corrida (`p-544eefaf58`,
`p-f9023cb1b1`, reportados por otra sesion).

### Fixed
- `consolidate-aviso.py --pares/--json` aparta un par con un lado de menos de 6 palabras
  distintas (`MIN_PALABRAS`). "Embed 1 → index 0" contra "Embed 2 → index 1" daba parecido 1.0.
  El corte va despues de puntuar, para no cambiar el IDF del topic. Esos pares van a la lista
  `cortos` (con id y titulos, para revisarlos) y se cuentan en `pares_cortos`. Un par corto cuyos
  dos lados tienen las mismas palabras, numeros incluidos, sigue en `pares`: una regla corta
  copiada dos veces es un duplicado (lo encontro el adversario externo).
- `--descartar` toma un candado (`.consolidate-descartes.json.lock`, mkdir; se quita solo a los
  60 s): dos llamadas a la vez ya no se pisan. Sin candado en 5 s, aborta sin escribir.
  Medido sobre el proyecto real: 26 de los 69 pares falsos caen; los 2 duplicados reales (15 a 23
  palabras por lado) y el par 376/409 de este repo siguen saliendo.
- Dos listas numeradas que reinician en el mismo fichero daban el par "#6 contra #6", y el texto de
  un lado tapaba al otro. La segunda aparicion se llama `6(2)`. El conteo de crecimiento y H11 no
  cambian.

### Added
- `consolidate-aviso.py --descartar <id>… --nota "<motivo>"`: registra en
  `memory/.consolidate-descartes.json` los pares que se juzgaron y no son duplicados. El par se
  guarda por la huella del texto de sus dos lados (espacios colapsados): reformatear no lo reabre,
  cambiar una palabra si. Un id que no esta entre los pares de hoy aborta sin escribir. Un fichero
  roto vale como vacio: los pares vuelven a salir. `--pares` y `--json` cuentan los descartados en
  `pares_descartados`, y cada par trae ahora su `id` y el titulo de cada lado.
- `/consolidate-3t` Step 1 dice cuando descartar un par. `/audit-3t` informa `pares_cortos` y
  `pares_descartados` junto a `pares`. `/migrate-learnings-3t` (criterio c2) usa los mismos pares,
  asi que un par descartado ya no lo bloquea.
- `test-consolidate-aviso.sh` secciones 8b y 8c (30 asertos) y 11 mutaciones nuevas en
  `m_consolidate.py`.

## [2.74.5] - 2026-12-04
`hilo_trabajados` (lo que la sesion trabajo, `paso_ajeno.trabajo_propio`) ya no cuenta un pendiente
que un `pendiente.update`/`resolve` solo cita en su texto, ni el de un evento que fallo
(`p-547f1cfa5d`). Antes bastaba con que el id apareciera en el comando. Caso real (2026-12-04): un
`pendiente.update` de otro id fallo por un argumento de mas (`--detalle`) y citaba `p-fdfc2fa06c`
en su `--text`; ese pendiente entro en `hilo_trabajados` y en los extras del snippet sin que la
sesion lo tocara.

### Fixed
- `paso_ajeno._trabajo_de`: de un `update`/`resolve` cuenta su `--id` literal si journal-emit lo
  imprimio solo en su linea o si la salida no trae un error; con `--id $VAR` (un bucle, una
  variable), cada id que la salida imprime solo en su linea. Un id que el comando solo cita no
  cuenta: un `--type`/`--id` dentro del valor entre comillas de otra opcion (`--text "… --id p-X"`)
  o del cuerpo de un heredoc que no va a un shell (`python3 - <<'EOF'`) es texto; los de
  `bash <<EOF`, `ssh h <<EOF` y `ssh h '…'` si son ordenes. Cada `--id` va con el `--type` de su
  misma orden (el comando se parte en `;`, `&&`, `||`, `|` y saltos de linea fuera de comillas), en
  cualquier orden de opciones. Un update/resolve tras `false &&` o antes de `|| true`/`|| :` cuenta
  solo si imprimio su id: sin esa linea no se sabe si corrio ni si fallo. Error = la salida trae una de estas lineas (`journal-emit: <motivo>`, `journal-emit.py: error:`, `Traceback`, `No such file or
  directory`, `command not found`). Las lineas `journal-emit: …` que journal-emit imprime sin fallar
  (avisos, y `vecinos …`, `learnings/<topic>.md …`, `la regla ya tiene …`, `--todas sigue sin …` de
  un `learning.add`/`patch` en el mismo Bash) no cuentan como error. Un `--id` de otro tipo en el mismo comando (`relate`, `block`…)
  no cuenta aunque se imprima. La decision espera al `tool_result` del comando.
- Medido el 2026-12-04 sobre las transcripciones locales, por id: de 18 `--id` literales cuya salida
  no trae la linea del id ni un error, 16 van en un comando con `/dev/null`; por eso basta el `--id`
  literal sin error. (La primera version decia "8 de 49", contado por comando; el adversario externo
  no pudo reproducirla.)
- Una orden sin `--type` hereda el del update/resolve anterior solo si llama a journal-emit o
  empieza por una variable (`$E --id X`); `echo --id p-X` no.
- Limites declarados: un fallo con su salida tirada sin `|| true` (`… 2>/dev/null; otra`) no deja
  nada que leer y cuenta como exito; con `--id $VAR`, un id que otra orden del comando imprime solo
  en su linea (un `printf`, un `grep -o`) tambien cuenta (0 casos en las transcripciones locales).
- Replay con `tools/replay-trabajo-propio.py` (nuevo): `paso_ajeno.py` de `origin/main` (2.74.4)
  contra el de 2.74.5, sobre las transcripciones locales `~/.claude/projects/*/*.jsonl` del
  2026-12-05 08:17 -06:00 (506 transcripciones, `--excluir` la de la sesion que hizo el cambio: sus
  ids son de prueba). De 1460 pares (transcripcion, id) trabajados, 43 dejan de contar y ninguno entra
  nuevo. Revisados uno por uno: 42 solo citaban el id (en un `--text`, una `--nota`, un `sed`, el
  otro lado de un `pair` de un bucle, un heredoc de python que edita un test, la salida de un
  `grep -o`) y 1 era el `--id` de un evento que fallo. El corpus crece con cada sesion: la cifra vale
  con esa fecha; la herramienta la imprime en su primera linea.
- `hilos_sin_reconciliar` no cambia: sigue contando como reconciliado cualquier id que un
  update/resolve nombre.

### Tests
- `test-hilo-propio.sh` seccion 3c (21 asertos, con el caso real, y una guardia que lee cada print a
  stderr de `journal-emit.py` y exige que ninguno calce como error). `tools/mutaciones/m_trabajo_id.py`:
  16 mutaciones, las 16 caen. `ajeno-cierre-cuenta` (m_paso_ajeno.py) apunta a la linea nueva.

## [2.74.4] - 2026-12-04
El sello (`stamp-hilo.py`) y el aviso de snippet viejo aceptan una linea `Proyecto: …` justo
delante de `Retomamos:` (`p-4f193d27aa`). Es la forma del prompt del recordatorio de calendario
(Step 8c). Dos sesiones reales de otro proyecto abrieron asi, recibieron un paso con id y quedaron sin `hilo_paso`.

### Fixed
- `pendientes_afines.snippet_de_transcripcion`: con `Proyecto: …` y `Retomamos:` en la linea
  siguiente, devuelve el snippet desde `Retomamos:`, tanto en un mensaje pegado como en el argumento
  de un comando. `Proyecto:` sin `Retomamos:` debajo, o un `Retomamos:` mas abajo de otro texto,
  siguen sin ser snippet. Medido sobre las dos transcripciones reales: antes `NONE`, ahora el id
  del paso que recibieron.
- `test-hilo-hermanos.sh` seccion B3 (8 asertos, 5 en rojo antes del cambio) y 2 mutaciones nuevas
  (`sello-sin-proyecto`, `sello-proyecto-entero`).
- `snippet-vigente.py` (el aviso de UserPromptSubmit «SNIPPET POSIBLEMENTE VIEJO») tenia el mismo
  hueco: un prompt de calendario que citaba un pendiente ya cerrado no avisaba. Ahora lee el prompt
  desde `Retomamos:` con la misma funcion, tambien como argumento de un comando.
  `test-snippet-vigente.sh` seccion 13c (7 asertos, 4 en rojo antes) y 2 mutaciones nuevas
  (`vigente-sin-proyecto`, `vigente-comando-sin-proyecto`).
- `pendientes_afines.primera_orden` (F4, `hilo_objetivo`): un comando cuyo argumento es `Proyecto: …`
  + `Retomamos:` ya no cuenta como orden `comando`; es un snippet, como en el sello. Aserto nuevo en
  `test-hilo-objetivo.sh` (rojo con la linea vieja) y mutacion `objetivo-comando-sin-proyecto`. Los
  docstrings de `stamp-hilo.py`, `snippet-vigente.py` y `pendientes_afines.py` y el Step 2 de
  `checkpoint-3t.md` nombran la forma nueva.

## [2.74.3] - 2026-12-03
Solo pruebas. `test-hilo-objetivo.sh` (nueva en 2.74.0) fallaba en Windows en 1 aserto, medido en el
workflow `platforms` de 2.74.0 (47153468355): `recortado a 200 caracteres con …` salia `200|�`.

### Fixed
- `obj` y el chequeo del recorte imprimian el `…` con `python3` sin fijar la codificacion; en Windows
  sale en cp1252 como un byte suelto. Ahora corren con `PYTHONUTF8=1 PYTHONIOENCODING=utf-8`, como
  los helpers que arreglo 2.74.1. Reproducido en Linux con `PYTHONIOENCODING=cp1252`: antes el
  mismo `200|�`, ahora 26/26.

## [2.74.2] - 2026-12-03
`hilo_planes` (el plan que la sesion ejecuto, `paso_ajeno.planes_editados`) ya no cuenta un Bash que
solo LEE el plan (`p-c5754b857b`, revisor externo de 2.70.0). Antes bastaba con que el comando
nombrara `memory/plans/<plan>.md` y tuviera una escritura en cualquier parte: `cat plan > /tmp/x`
metia el plan en el hilo de la sesion siguiente.

### Fixed
- `paso_ajeno._bash_escribe_plan`: con `>`, `>>`, `tee`, o como ultimo argumento de `cp`/`mv`/`scp`/
  `rsync`, el plan cuenta solo si es el destino, escrito tal cual o como `$P`/`${P}` cuando el
  comando guarda la ruta en una variable de shell (`P=memory/plans/x.md; echo >> "$P"`). Con `sed -i`, `open(` o `.write` el destino no se
  lee del comando (la ruta puede ir en una variable), y nombrar el plan sigue bastando: de mas,
  nunca de menos. `hilos_sin_reconciliar` no cambia (su aviso de mas con `cat plan > otro` ya
  estaba declarado).
- Replay sobre 482 transcripciones locales: de 634 pares (Bash con escritura, plan nombrado), 43
  dejan de contar. Revisados uno por uno: todos leen o citan el plan (`git add`, `grep`, `awk`,
  `wc`, la ruta dentro del texto de un heredoc). La primera version perdia una escritura real (un
  `scp` al plan del VPS); de ahi la forma de copia.

### Tests
- `test-hilo-propio.sh` seccion 3b (12 asertos, por `stamp-hilo.py` -> `hilo_planes`): 5 lecturas
  que no cuentan, 7 escrituras que si. Con el codigo anterior caen las lecturas.
- `tools/mutaciones/m_plan_destino.py`: 5 mutaciones, las 5 caen.
- Repetido el replay con 485 transcripciones (sesiones que siguieron abiertas): los casos nuevos que
  dejan de contar tambien son `git add` o citas.

## [2.74.1] - 2026-12-03
`platforms` seguia en rojo en Windows desde el 2026-10-29 por dos suites (`test-learning-patch`: 6
fallos, `test-snippet-vigente`: 1). Una era solo de la prueba; la otra escondia un fallo real del hook
en Windows (`p-7e33fb0d71`).

### Fixed
- `snippet-vigente.py` lee stdin en UTF-8. El hook lo llama con `python3 -I`, que ignora
  `PYTHONUTF8`/`PYTHONIOENCODING`, y en Windows stdin se leia en cp1252: un snippet con
  `Próximo paso:` con la tilde tal cual (sin escapar en el JSON) no se revisaba. Diagnostico en el
  runner de Windows: el filtro rapido del `.sh` si casaba (`CASE-OK`) y la entrada llegaba en UTF-8;
  el que fallaba era python. Antes reconfiguraba solo stdout y stderr.
- `test-learning-patch.sh` (`difiere`) y `test-snippet-vigente.sh` (`tilde`): su `python3` escribia
  texto no ASCII a una tuberia sin fijar la codificacion. En Windows sale en cp1252 y la raya `—`
  llegaba como `�`. Ahora corren con `PYTHONUTF8=1 PYTHONIOENCODING=utf-8`.

### Tests
- `test-snippet-vigente.sh` 13b: aserto nuevo que lee el JSON con `LC_ALL=C python3 -I -X utf8=0`
  (stdin en ascii en cualquier sistema); falla sin el arreglo. Mutacion `vigente stdin sin utf8`.
- Corrida `platforms` 47137242043 (solo el arreglo de las pruebas): `test-learning-patch` 114/114 en
  Windows; `test-snippet-vigente` seguia en rojo, de ahi el arreglo del hook.

### Limites
- Forzar `PYTHONIOENCODING=cp1252` en Linux no es Windows: ademas tumba 3 suites que en Windows
  pasan (`test-learning-disparadores`, `test-self-repo-command-sync`, `test-session-start-json`).

## [2.74.0] - 2026-12-02
La ficha guarda la primera orden de una sesion que no arranco con `Retomamos:`, en el campo
`hilo_objetivo` del frontmatter. Cuarta fase (F4) del plan de hilos, hueco H3 etapa 1
(`p-50866d76cb`), segun la tabla de primera orden aprobada el 2026-12-02 (diseno de F3, §5).

Por que: la auditoria de hilos de un proyecto real midio que la mitad de las sesiones no reciben un
paso con id. De esas, la ficha no decia cual era la tarea de la sesion: solo lo sabia la
transcripcion, que desaparece a los ~30 dias. F5 usara este campo como tarea principal del cierre.

### Added
- `stamp-hilo.py` escribe `hilo_objetivo: "<texto>"` cuando la sesion no arranco con `Retomamos:`.
  Una sola vez: si la ficha ya lo trae no se pisa, y un re-checkpoint no lo duplica. La linea de
  stdout no cambia; stderr dice `objetivo=<forma>`.
- `pendientes_afines.primera_orden()` lee la primera orden de la transcripcion:
  - orden libre: el primer mensaje del humano, sin avisos del harness ni envoltorio de pegado;
  - `/comando <texto>`: el texto; `/comando Retomamos: …`: nada (manda `hilo_paso`, como hoy);
  - `/x-3t` sin texto: el comando (sesion de mantenimiento). Otro comando sin texto
    (`/goalspec:interview` solo) se salta y cuenta la orden siguiente; si no hay, queda el comando;
  - un comando local (`/clear`, `/model opus`) se salta: Claude Code lo anota tras un
    `local-command-caveat` (en el proyecto medido, 8 de 8 locales lo traen y 0 de 154 del plugin);
  - bandeja: un mensaje con el id de un mensaje de bandeja y la palabra o el enlace `/m/<id>`, o
    `/bandeja`: «bandeja: <tema> (<id>)» si la sesion leyo el archivo del mensaje, si no «bandeja: <id>»;
  - mensaje de otra sesion (`origin.kind == "peer"`, que llega con `isMeta` y el lector del sello
    salta): «de <remitente>: <pedido>». Un hand-back de subagente o un `task-notification` no cuenta;
  - un `Retomamos:` con una linea `Proyecto: …` delante: nada (es un snippet; ver Limites).
- `valor_objetivo()`: una linea con los espacios colapsados, recortada a 200 caracteres, entre
  comillas dobles (JSON, que YAML lee igual). Un primer mensaje con una linea `---`, `: ` o `#` no
  corta ni rompe el frontmatter.
- `test-hilo-objetivo.sh` (26 asertos): rojo contra 2.73.0 (19 fallos; los 7 que pasan son lo que no
  cambia: la salida, el sello de `Retomamos:` y no pisar) y verde despues. 12 mutaciones nuevas en
  `m_hilo.py`, todas caen.
- Un surrogate suelto en el mensaje no tumba la escritura de la ficha (se reemplaza), y un mensaje
  de otra sesion sin cuerpo no corta la busqueda (notas del revisor).

### Medido (copias de las fichas de un proyecto real desde el 12-nov, con sus transcripciones)
- 133 fichas: 65 con paso recibido con id, 68 sin el. De las 68, 63 reciben `hilo_objetivo`
  (28 orden libre, 13 comando con texto, 14 bandeja —10 con tema—, 8 mensaje de otra sesion).
- Las 5 que no lo reciben abrieron con `Retomamos:`: 2 con una linea `Proyecto:` delante (el sello
  tampoco las reconoce), 2 cuya ficha escribio Bash y no Write (el sello las rechaza, exit 3) y 1 con
  un paso que solo cita un plan.

### Limites
- Un snippet con una linea `Proyecto: …` delante no se sella (`snippet_de_transcripcion` exige
  que el mensaje empiece por `Retomamos:`). F4 no lo cambia: es el sello, no la primera orden.
- Un prompt de recordatorio de calendario que empieza por `p-…: texto` (sin `Retomamos:`) queda
  como orden libre con el id dentro. F5 le pone `Tarea principal:` y el sello la leera de ahi.
- El tema de bandeja es de mejor esfuerzo: sale del `tool_result` que leyo el archivo del mensaje.

## [2.73.0] - 2026-11-30
El guard de cierre (`checkpoint-close-guard.sh`) mira cada checkpoint una sola vez y avisa una sola
vez del trabajo hecho despues. Segunda fase (F2) del plan de hilos, hueco H6, y los dos pendientes
del fallo contrario (`p-c42ead8e3d`, `p-66dd0052b6`).

Caso real (df696497, otro proyecto, plugin 2.71.0): el guard bloqueo una vez en el checkpoint y
callo en los 6 cierres de turno siguientes, con cambios en produccion por medio (un flujo de n8n
editado y aplicado). El usuario tuvo que preguntar «¿falta algo de tu checkpoint?». El fallo
contrario: tras el checkpoint, un mensaje de teammate, de otra sesion o del supervisor de lookout no
abre turno, asi que cada Stop volvia a ver la invocacion de `/checkpoint-3t` y pedia la revision del
cierre otra vez (fa871b0c: 3 veces seguidas; 5ba4a6a1: 2).

### Changed
- El guard lee la frontera que deja cada Stop en el transcript: `system/stop_hook_summary`, con
  `hookErrors` vacio si el turno termino y con el `reason` si un hook bloqueo. Si despues del ultimo
  disparo ya hubo un Stop que dejo terminar el turno, ese checkpoint ya se miro y el guard calla,
  tambien en un Stop reentrante (el que sigue a otro bloqueo posterior repetia la queja vieja). El
  Stop reentrante de su propio checkpoint no cambia: su Stop anterior bloqueo. Un transcript sin
  esos registros (Claude Code viejo) tampoco cambia.
- El disparo por pendientes cerrados (`journal-emit`, `expire-pendientes --apply`) solo cuenta los
  cambios posteriores a esa frontera. Antes, cerrar tras el cierre un pendiente ajeno volvia a
  revisar el checkpoint entero, porque el turno acumulaba los ids de antes del cierre.

### Added
- Aviso de trabajo posterior. Si despues del cierre del ultimo checkpoint hay trabajo, el primer Stop
  no reentrante bloquea una vez: nombra la ficha, pide decir al usuario en una linea que ese trabajo
  falta en la ficha, y actualizarla en un turno propio al cerrar el trabajo. Pide expresamente NO
  correr `/checkpoint-3t` en esa continuacion: ahi el guard ya no podria bloquear su cierre.
  La marca `3t-aviso-trabajo-posterior` en el `hookErrors` del bloqueo (o en su «Stop hook
  feedback») hace callar a los Stop siguientes; un checkpoint nuevo reinicia la cuenta.
- Que es trabajo (`es_trabajo`):
  - Edit/Write/MultiEdit/NotebookEdit aplicado, salvo en la memoria del plugin
    (`memory/sessions/`, `memory/_*.md`, `pendientes/`, `learnings/`…), `.goalspec/`, el
    scratchpad, `/tmp` y el `.claude` de la HOME. Un `.claude/` del proyecto si cuenta, y un
    `src/memory/x.py` editado con Edit tambien (no si la ruta sigue con `sessions`, `plans`, `_`…,
    que se toma por la memoria del plugin).
  - Bash aplicado que cambia algo: rm/mv/cp/mkdir, `sed -i`, git commit/merge/reset/pull/stash… (no
    `git push`: publica commits, y uno hecho tras el checkpoint ya cuenta por su commit),
    `tee`, una redireccion (fuera de comillas y del cuerpo de un heredoc; la de su linea de apertura
    si cuenta), curl con POST/PUT/PATCH/DELETE o con `-d`/`--data`/`-F`, `scp`/`rsync`, un deploy
    con wrangler/vercel/…, `npm install|publish`, `gh pr create|merge`, `gh api -f`. En cualquier
    parte del comando, tambien entre comillas: `open(…, 'w')`, `write_text(`, `method='PUT'`,
    `requests.post(`, SQL que escribe en mayusculas (`UPDATE … SET`, `INSERT INTO`, `DELETE FROM`,
    `ALTER/DROP/CREATE TABLE`), `systemctl restart`, `kubectl apply`, `docker compose up`.
  - No cuenta: un tool_use sin `tool_result` o con error; un Bash que invoca
    `journal-emit.py`/`journal-compact.py` o nombra `memory/` fuera del mensaje de un commit.
  - Una escritura de la ficha o una reimpresion del snippet tapa el trabajo anterior.
- `test-checkpoint-close-guard.sh`: comprobaciones nuevas con fixture sintetico (formas reales de
  df696497) para la repeticion, el aviso unico y que cuenta como trabajo.
  `tools/mutaciones/m_guard_una_vez.py`: 17 mutaciones.

### Medicion
- Reproduccion de cada Stop de las transcripciones reales con el guard nuevo: df696497 avisa en el
  primer turno con trabajo (Stop de la linea 2981) y calla en los 5 siguientes. En fa871b0c y
  5ba4a6a1 callan los 5 Stops que repetian la revision; los que siguen bloqueando reimprimen el
  snippet o cambian pendientes (disparo nuevo).
- Sesiones que avisarian, contadas Stop por Stop con el `es_trabajo` del guard: 8 de 284 con
  checkpoint en un proyecto del usuario (entre ellas df696497 y da89e718, dos de las tres donde el usuario
  pregunto «¿falta algo?»; la tercera solo leyo) y 0 de 119 en otro proyecto del usuario.

### Limites
- Un script que escribe sin esas formas (`python3 aplicar.py`), un `ssh` que cambia algo sin ellas o
  un POST de una libreria distinta no cuentan como trabajo. Una redireccion a un archivo del
  scratchpad nombrado con variable (`> $S/x.json`) si cuenta: un aviso de mas.
- Formas que se cuentan mal (revisor de 2.73.0, ronda 2; ninguna rompe el criterio y un falso
  positivo cuesta como mucho un bloqueo por checkpoint). De mas: `grep 'INSERT INTO'` o
  `grep 'systemctl restart'` (esas formas se miran tambien entre comillas), `git stash list`,
  `docker run --rm … cat`, `rsync --dry-run`, `(( n > 3 ))`, una consulta GraphQL de solo lectura
  con `curl -d`. De menos: `rm`/`cp`/`mv` dentro de `ssh '…'`, `bash -c '…'` o `sh -c '…'`;
  `curl -d@f` sin espacio y `curl --json`; SQL en minusculas; un Bash que nombra `memory/` aunque
  tambien toque otra cosa (`sed -i … src/memory/x.py`, `git add memory/ src/a.py`).
- `~/.claude` se compara con la HOME del proceso del hook: si las rutas de la sesion usan otra
  HOME, un Edit ahi cuenta como trabajo.
- El aviso sale en el primer turno con trabajo, no al final del trabajo, y no se repite: si el agente
  no actualiza la ficha luego, nadie lo vuelve a pedir en esta version.
- Si el agente desoye el aviso y corre `/checkpoint-3t` en la misma continuacion reentrante, ese
  cierre no recibe la revision que bloquea (solo un `systemMessage`).
- Si el turno del checkpoint termina antes de cerrar (un Stop que deja terminar a mitad del
  checkpoint), lo que siga se mide como posterior.
- `failedHookErrorIndexes` (un hook que falla sin bloquear) no se lee: si un hook que falla dejara
  su error en `hookErrors`, esa frontera no se veria. En los transcripts locales no aparece.

## [2.72.1] - 2026-11-28
Solo pruebas. `test-fecha-ficha.sh` fallaba en Windows en 2 casos (D3 y D4), medido en el workflow
`platforms` tras publicar 2.72.0; macOS y Ubuntu salieron en verde. El producto no cambia.

### Fixed
- `test-fecha-ficha.sh`, seccion D: las fichas se nombraban con una fecha fija que solo es la fecha
  local de la transcripcion si el sistema aplica el huso de la prueba. Git Bash no aplica `TZ`, y
  ahi la ficha no era la del dia de la sesion: el sello la rechazaba y el hallazgo no traia
  comando. Ahora el dia sale de la fecha local que ve el sistema. Reproducido forzando UTC: antes
  2 fallos, ahora 24 comprobaciones, 13 saltadas y 0 fallos; con el huso de la prueba, 44 de 44.

### Limites
- No se ha vuelto a correr en Windows: se sabra con el workflow `platforms` de esta version.
- `platforms` sigue en rojo en Windows por dos suites anteriores a 2.72.0 (`test-learning-patch`,
  `test-snippet-vigente`).

## [2.72.0] - 2026-11-27
La fecha de la ficha la pone un comando, y una ficha que queda sin `session_id` ya se ve en la
auditoria del cierre. Caso real (otro proyecto, 315 fichas en la ventana): 8 fichas quedaron sin
`session_id`. Las 8 las escribio `/checkpoint-3t` entre las 18:00 y las 24:00 hora local, con la
fecha UTC en el nombre, que a esa hora ya es la del dia siguiente. `stamp-session-id.py` compara
con la fecha local de la transcripcion con margen cero y rechazo las 8. La plantilla decia
`DATE = today` y la fecha la elegia el agente: en las 8 sesiones el contexto traia la fecha local
correcta, pero el agente venia trabajando con horas UTC (`date -u`, logs de servidores). De los 71
checkpoints de esas horas, 63 usaron la fecha local y sellaron. El cierre solo decia el fallo en
prosa. Primera fase (F1) del plan de hilos.

### Added
- `bin/fecha-ficha.py`: imprime `DATE=` con la fecha local de la maquina, con la misma conversion
  que usa el sello (`fecha_local` de `stamp-session-id.py`). Con `--slug`, separa la fecha que el
  slug traiga delante y avisa si no es la local.
- `/checkpoint-3t` Step 1: `DATE` sale de ese comando. La plantilla dice que no se use la fecha de
  un `date -u` ni de un timestamp UTC, y que hacer si la sesion ya cito la ficha con otra fecha.
- `stamp-session-id.py --dry-run`: hace las comprobaciones y no escribe.
- `checkpoint-audit.py`: hallazgo `ficha.session_id`, solo con `CLAUDE_CODE_SESSION_ID`. Con la
  ficha ya sellada por esta sesion sale HECHO. Sin `session_id`, sale SALTADO en dos casos. Uno: el sello se puede poner (la sesion
  escribio o edito la ficha, y su fecha cuadra); trae el comando. Dos: el sello la rechaza, pero
  la sesion la creo con un `Write` que se aplico y su fecha esta a un dia como mucho de las fechas
  UTC de la sesion; trae la razon y ningun comando. No hay hallazgo sin la variable, ni para una
  ficha que la sesion no escribio, ni para una sellada por otra sesion, ni para una que el sello
  rechaza y la sesion solo edito, ni para una con fecha a mas de un dia de las fechas UTC de la
  sesion (auditoria retroactiva). Si no se encuentra la transcripcion, sale PARCIAL para una ficha
  de hoy, ayer o manana. La auditoria no sella: llama al sello con `--dry-run`.
- `test-fecha-ficha.sh` (44 comprobaciones) y 20 mutaciones en `tools/mutation-check.sh`. La prueba
  corre los bloques del Step 1 y del Step 5c-bis extraidos de la plantilla, con un cierre a las
  20:00 hora local. Fija el huso ella misma; donde el sistema no aplica `TZ` (Git Bash), los casos
  que dependen del desfase se saltan y se cuentan.

### Changed
- `stamp-session-id.py`: cuando la fecha de la ficha no cae en las fechas locales de la
  transcripcion, sella solo si se cumplen dos cosas: la fecha cae en las fechas UTC de la
  transcripcion, tambien sin margen, y la transcripcion tiene un `Write` sobre esa ficha que se
  aplico, con su resultado y sin error (`creo_la_ficha`, nueva en `pendientes_afines.py`; un Edit,
  una redireccion, un Write fallido o uno rechazado no bastan). La razon sale
  `sellada-por-evidencia-de-escritura`. El margen de la regla de fecha sigue en cero. Sobre copias
  de las 8 fichas del caso real, 8 de 8 quedan selladas. Medido sobre 317 transcripciones y 586
  fichas de ese proyecto, con la funcion del sello: la regla nueva anade 8 fichas, una por sesion,
  y son esas 8; a ningun otro id le anade ninguna. Un revisor independiente rompio tres versiones
  anteriores: la que reutilizaba el margen de un dia de `ficha_de_la_sesion`; la que aceptaba un
  Edit como evidencia (sellaba la ficha de ayer de otra sesion en un huso al este de Greenwich,
  donde el dia UTC de una sesion de manana es ayer); y la que contaba un Write sin mirar su
  resultado (un Write fallido sobre la ficha de otra sesion bastaba).
- `test-checkpoint-audit.sh` quita `CLAUDE_CODE_SESSION_ID` de su entorno: corrida suelta desde una
  sesion de Claude Code, el hallazgo nuevo cambiaba 3 de sus resultados.
- `/checkpoint-3t` Step 5c-bis: dice que hacer con cada razon de `stamped=0`. Antes pedia solo
  anotarlo para el informe.
- `checkpoint-close-guard.sh`: corre su auditoria de Step 7a sin `CLAUDE_CODE_SESSION_ID`. El
  hallazgo nuevo depende de esa variable, y si el hook la viera y el agente no, el hook pediria en
  cada cierre un SALTADO que la auditoria del agente no imprime.

### Limites
- La evidencia del sello es un `Write` cuyo `file_path` acaba en `sessions/<ficha>`: no mira el
  proyecto, y un `Write` que reescribe entera la ficha sin sello de otra sesion del dia UTC tambien
  cuenta. Una ficha con fecha UTC creada con Bash (heredoc) no se sella.
- `ficha.session_id` no distingue una ficha de hoy (fecha local) de otra sesion, sin sello, que
  esta sesion edito: la regla de fecha del sello tampoco. El hallazgo propondria sellarla.
- Las medidas y las pruebas de huso son de un huso al oeste de Greenwich (UTC-6 y UTC-5).
- Sin `fecha-ficha.py` instalado, el Step 1 cae a `date +%Y-%m-%d`: da la fecha local, pero no
  separa la fecha de un slug. Ese camino no tiene prueba.
- El hook de cierre no exige `ficha.session_id`: se ve en la salida de Step 7a que el agente pega.
- El aviso del slug con fecha (`fecha-ficha.py --slug`) solo ve la fecha que llega en el argumento.
  No busca en la transcripcion un enlace `[[sessions/…]]` emitido antes del checkpoint (1 de los 8
  casos): eso lo decide el agente con la regla de la plantilla, y el sello lo cubre por evidencia.
- Windows: sin `TZ` aplicado, los casos de las 20:00 se saltan (se cuentan en `SKIP=`), no se miden.
  El resto de `test-fecha-ficha.sh` no se ha corrido en Windows.
- Sin datos reales de un huso al este de Greenwich: ahi solo hay casos construidos por el revisor.
- Las cifras salen de un solo proyecto, en una maquina.

## [2.71.1] - 2026-11-25
Un `pendiente.add` ya no da por trabajados los pendientes que nombra su aviso de solape. Caso real
(otro proyecto, 2026-11-24): un alta imprimio su id y el AVISO de solape de `journal-emit.py` cito
4 pendientes abiertos de otro trabajo. `paso_ajeno.trabajo_propio` conto como "lo creo" todo
`p-…` de la salida, `stamp-hilo.py` escribio los 4 en `hilo_trabajados` y `snippet.hilo` bloqueo un
cierre que no dejaba nada que retomar.

### Fixed
- `paso_ajeno.trabajo_propio`: en la salida de un `pendiente.add` solo cuenta el id que ocupa su
  propia linea, como lo imprime `journal-emit.py`. El AVISO de solape (stderr) y cualquier otra
  linea ya no cuentan. Sobre la transcripcion real: los 4 ajenos salen no trabajados y el propio
  sigue como creado.
- `test-hilo-propio.sh`: las 9 comprobaciones de `stamp-hilo.py` dependian de la fecha de hoy (la
  transcripcion usaba la hora real y la ficha es del 2026-11-11, asi que la guardia
  `ficha_de_la_sesion` la rechazaba). `TX_DIA` fija el dia de la transcripcion en esa seccion.
- `test-hilo-propio.sh` y `test-paso-ajeno.sh` simulaban la salida de un alta como
  `evento ok: id <id>`, que `journal-emit.py` nunca imprime; ahora simulan el id solo en su linea.

### Added
- `test-hilo-propio.sh`: 2 casos con el AVISO de solape en la salida del alta (el ajeno que solo
  nombra el aviso: SALTADO; el que el alta imprimio: HECHO). El primero falla con el codigo de 2.71.0.

## [2.71.0] - 2026-11-12
Un `Proximo paso` que espera uso real o tiempo, sin fecha ISO, ya no pasa como inmediato. Caso real
(este plugin, cierre de 2.70.0 del 2026-11-11): el paso fue "medir con las fichas y transcripciones
de los proximos dias cuantos choques quedan con 2.70.0", el pendiente `p-fdfc2fa06c` nacio sin
`--revisar` y la auditoria dio HECHO. La sesion siguiente no tenia ni un cierre con 2.70.0 que
medir. La regla 216 ya decia que una espera sin fecha ISO dependia solo de `--revisar`. Decision del
usuario del 2026-11-12: bloquea, como la fecha futura.

### Added
- `pendientes_afines.espera_uso(paso, ficha)`: red de formato con dos formas. Tiempo: "los proximos
  dias", "tras unos dias", "dentro de N semanas", "cuando haya cierres", "acumular datos". Version
  recien publicada: medir u observar, en la misma clausula, una `X.Y.Z` que la ficha publico (su
  titulo, o una linea de `## Cambios realizados` con version, bump, CHANGELOG, release o tag). No
  cuenta: un banco o repo desechable montado a proposito, "tras /reload-plugins", "en una sesion
  nueva", ni "en 30 dias" (casi siempre el rango de los datos). Medido en 1143 pasos reales de 13
  proyectos: 8 aciertos, todos esperas de uso real (una dudosa: el panel con pendientes 0.3.0).
- `checkpoint-audit.py` `snippet.proximo_paso`: SALTADO con ese paso, para fichas desde 2026-11-12
  (`DESDE_ESPERA_USO`). La salida que pide (`_revisar` futuro + `ninguno — <p-…> se mide desde
  <fecha>`) pasa `snippet.proximo_paso`, `snippet.hilo` y las guardias de `ninguno` (probado).
- `journal-emit.py pendiente.add`: aviso en stderr si el texto espera uso real o tiempo y nace sin
  `--revisar`. Lee la ficha de `--origen` para saber que version publico la sesion; si la ficha
  aun no existe (Step 3b puede correr antes, como en el caso real), cualquier version que el texto
  mida avisa, como pregunta. Solo avisa; nunca falla el evento.
- `test-espera-uso.sh` (33): incluye la salida recomendada con plan activo y con transcripcion.

### Changed
- Step 3b (`checkpoint-3t.md`) y Step 8 (`checkpoint-3t-step8.md`): medir lo que la sesion acaba
  de publicar es un pendiente con `--revisar`, no un paso inmediato.

## [2.70.0] - 2026-11-11
El snippet de retomar (Step 8) ya solo propone trabajo del hilo PROPIO de la sesion. Auditoria de
otro proyecto (2026-11-10/11): una sesion de secretos de n8n recibio en los extras de su snippet 9
pendientes "saltados 2 sesiones", solo trabajo su paso, y su hilo puso primero un Alta de rotar
llaves IAM que nunca toco; otras dos sesiones dejaron de paso el pendiente "paraguas" del plan que
otra ventana estaba trabajando. Dos ventanas terminaron sobre el mismo pendiente. Decisiones del
usuario del 2026-11-11.

### Changed
- `pendientes_afines.hilo()`: el hilo es lo que nacio en la sesion, el `Proximo paso` que recibio,
  lo que trabajo (`hilo_trabajados`) y los pendientes de los planes cuyo archivo edito
  (`hilo_planes`). Ya no entran: los extras y `quedan N` heredados que no toco, los vecinos por
  `_relacionado`, el paso que la propia ficha escribe (hacia circular el chequeo) ni el plan de
  cualquier pieza ligada. Se quita la prioridad del heredado "saltado 2+ sesiones".
- `stamp-hilo.py` escribe `hilo_trabajados` y `hilo_planes` en cada corrida (tambien en un
  re-checkpoint con el sello puesto y sin `Retomamos:`).
- `paso_ajeno.trabajo_propio(…, paso_recibido)`: recibir un id en los extras o en `quedan N` del
  snippet ya no cuenta como trabajarlo; el paso recibido si. `paso_ajeno.planes_editados()` nuevo.
- `checkpoint-audit.py`: `snippet.paso_no_trabajado` y `snippet.paso_otra_ventana` bloquean
  (`SALTADO`) en fichas desde 2026-11-11; antes eran avisos. Un id del hilo propio no es ajeno.
  `snippet.hilo` ya no exige de paso un pendiente que otra ventana viva lleva, asi que
  `ninguno — lo lleva otra sesion` es una salida que el audit acepta.
- `print-pendiente-opcional.py`: la capa ➕ (vencidos de cualquier plan bajo un snippet `ninguno`)
  ya no sale. La cabecera del 🔔 dice `recordatorio del proyecto, no es paso de este hilo`.
- Step 8 (`templates/checkpoint-3t-step8.md`) y `templates/checkpoint-3t.md`: la regla nueva; si el
  hilo queda vacio, `ninguno — no queda trabajo de este hilo`.

### Fixed
- `paso_ajeno._registros`/`_bloques` saltan una linea o un `message` que no es objeto (stamp-hilo.py
  pasa ahora por ahi).

### Tests
- `test-hilo-propio.sh` (nuevo, 24 asertos; 14 salen rojos contra 2.69.3): la forma del caso real,
  lo trabajado, los planes editados, el refresco del sello, el bloqueo del audit y la capa ➕.
- `test-hilo-pendientes.sh`, `test-hilo-hermanos.sh`, `test-pendiente-relacionado.sh`,
  `test-print-pendiente-opcional.sh`, `test-aviso-pendiente-otra-ventana.sh` y el del mod
  `pendientes` (`test_pendientes_ahora.py`) pasan a la regla nueva: lo que antes entraba por
  `_relacionado` o por plan compartido ahora entra por `hilo_trabajados`/`hilo_planes`, y los
  casos de la regla vieja quedan como negativos.
- `tools/mutation-check.sh`: fuera las mutaciones del codigo quitado (vecino directo, ids cerrados,
  saltado 2, capa ➕, opcional con Alta, aviso en el opcional); nuevas: `hilo-con-heredados`,
  `hilo-sin-trabajados`, `hilo-sin-planes`, `capa3-vuelve`, `ajeno-extras-cuentan`,
  `audit-no-bloquea`, `audit-hilo-no-libra`, `hilo-exige-ocupado`.

### Notas
- El panel del mod `pendientes` ("relacionado al trabajo actual") usa el mismo `hilo()`, asi que
  ya no muestra los ligados por `_relacionado` que la sesion no trabajo.
- No cubre dos ventanas que toman a la vez el mismo pendiente PROPIO: queda como pendiente aparte
  (un "tomado por").

## [2.69.3] - 2026-10-29
La guarda `ambiguous` de `learning.patch` no tenia prueba: si una regresion la quitaba, un prefijo
que casa con dos reglas parchearia la primera en silencio (p-effa16d8b6). Y el pie del recall solo
nombraba `learning.update` para corregir el texto de una regla, sin la via para las que
`learning.update` no puede reescribir (p-262cbf8949). No cambia la logica del compactador.

### Changed
- El pie del recall (`recall_rank.py`) y el de `action_match.py`: si `learning.update` va a
  cuarentena por `anterior`, `bloque-multilinea` o `codigo-antes`, nombran
  `learning.patch <↳> --viejo "<trozo de hoy>" --nuevo "<trozo>"`.
- `/backfill-3t` nombra `learning.patch` para esas reglas, como ya lo hacian `/checkpoint-3t`,
  `/save-learning` y `/consolidate-3t`. El comentario de H11 en `consolidate-aviso.py` tambien.

### Tests
- `test-learning-patch.sh` seccion 8: con dos reglas que empiezan igual, el emisor se niega
  (`ambiguous`); un evento escrito a mano con ese prefijo va a cuarentena `ambiguous: 2 reglas` y
  ninguna cambia; un prefijo mas largo cambia solo la suya.
- `test-learning-retire.sh` seccion 15: el pie del recall y el de `action_match` nombran
  `learning.patch`.
- `tools/mutation-check.sh` + `tools/mutaciones/m_learning_patch.py`: la mutacion que quita la guarda
  de `localizar_parche` (se queda con la primera regla que casa) cae por el aserto de la seccion 8.

## [2.69.2] - 2026-10-29
`regla_reescribible` negaba como `codigo-antes` toda regla con una valla (```` ``` ````, `~~~`)
antes en el fichero, en CUALQUIER posicion de la linea. Una valla solo abre bloque al principio de
la linea (CommonMark 4.5), asi que una valla sin pareja a mitad de una fila de tabla o de un parrafo
bloqueaba todas las reglas de detras: en un proyecto del autor, una fila con "````bash)" dejaba sin
via las 161 reglas del Quick Reference (p-f30ff01da5). Sale como 2.69.2: 2.69.1 la toma otra rama
que entra antes.

### Fixed
- `ABRE_BLOQUE` cuenta una valla solo tras sangria, `>` o marcadores de lista (`-`, `*`, `+`, `1.`,
  `1)`). El HTML sigue igual (`<` tras sangria o `>`). Con un contenedor delante (`> ```` ``` ````,
  `- ~~~`) la regla de la columna 0 que sigue ya no cae en la valla, pero se sigue negando: es el lado
  seguro que la guarda ya tenia, y afinarlo pide un parser.
- Una regla cuyo propio texto abre una valla (`- ```` ``` ````, `- > ~~~`) se niega con el motivo
  `forma`: es un bloque de codigo, no una regla de una linea. Lo encontro el oraculo
  (`tools/oraculo-rewrite-rule.py`) con los casos nuevos, y tambien lo reescribia 2.69.0.
- Medido por la ruta del compactador (validate + apply_event de `learning.update` sobre una copia de
  cada topic con su `_learnings.md`) en las 9259 reglas numeradas de 42 carpetas `memory/` del autor
  (2026-10-29): 20 de las 968 `codigo-antes` pasan a reescribirse y el fichero cambia solo en su
  linea (con 2.69.0 las 20 iban a cuarentena). Ninguna de las 20 tiene una valla al principio de
  linea antes, ninguna regla pasa de reescribible a negada, y quedan 948 `codigo-antes`.

### Tests
- `test-learning-update.sh` seccion 25: la valla a mitad de una fila o de un parrafo ya no bloquea;
  la del principio con tres espacios, la de una cita y la de un item siguen negandose; la regla que
  es una valla es `forma`. Seccion 24: tres casos que asertaban la negacion de una valla a mitad de
  linea ahora asertan la reescritura, y dos casos nuevos donde el codigo en linea abre la linea.
- `tools/mutation-check.sh`: las mutaciones de `m_codigo_en_linea.py` apuntan a los casos nuevos (la
  de la valla en codigo en linea quedaba vacua), y `m_valla_inicio.py` trae tres: quitar el ancla,
  quitar los marcadores de lista y dejar pasar la regla-valla. Las seis caen.
- `tools/oraculo-rewrite-rule.py`: ocho lineas con valla a mitad de linea o tras un contenedor; 0
  clases de fallo en 309764 documentos y en 1109764 (N3=500000 N4=400000 SEED=19).

## [2.69.1] - 2026-10-29
Origen: p-cafb3ae9f1, p-c82b911c23 y p-6f9ea48553 (decision d513).

### Fixed
- `migrar-tier2.py`: un enlace `[[learnings/x.md]]` o `[[research/x.md]]` (con extension) se
  buscaba como `x.md.md` y la linea quedaba no-migrable. Ahora apunta a `x.md`, igual que
  `[[learnings/x]]`. En una copia de la memoria de un proyecto real el dry-run paso de 33 lineas
  `.md.md` a 0 y de 6 lineas migrables a 39.
- La linea `MIGRAR-TIER2` del aviso decia que el agente «paga en cada sesion» el texto largo; desde
  2.63.47 el puente ya no manda leer los indices enteros al arrancar. Ahora dice «que el agente lee al
  consultar el indice». La misma correccion en `/migrar-tier2-3t`, en la nota de `--titulo`
  de `/checkpoint-3t` y en los comentarios de `migrar-tier2.py` y `session-start.sh`.

### Tests
- `test-migrar-tier2.sh` seccion 9: enlaces con `.md` en learnings y research, dry-run y `--apply`.
- Seccion 8: aserto propio para dos ramas del aviso que no lo tenian (destino que no existe;
  sub-vineta con padre sin `_id`).
- `tools/mutation-check.sh`: tres mutantes nuevos (`enlace-md-md`, `aviso-destino-inexistente`,
  `aviso-vineta-padre-sin-id`); los de migrar discriminan.

## [2.69.0] - 2026-10-28
`learning.update`, `learning.retire` y `learning.add --supersedes` pasan por `rewrite_rule`, que se
niega cuando no puede demostrar que la regla es UNA linea (`anterior`, `bloque-multilinea`,
`codigo-antes`), y el mensaje decia «corrigela a mano». En los learnings de 25 proyectos del mismo
usuario (2026-10-28) eran 2419 de 9183 reglas numeradas (anterior 923, codigo-antes 965,
bloque-multilinea 531): sin via por el journal. Lo pidio una sesion de otro proyecto con un caso real
(una regla que citaba un pendiente cerrado y no se podia apuntar al nuevo). Decisiones del usuario
(d488-d495): un evento que cambia un trozo, no un parser (seria la primera dependencia, I4); el
parser queda para si esto no basta.
Sale como 2.69.0: 2.68.0 y 2.68.1 las toman dos ramas de otras sesiones que entran antes.

### Added
- `learning.patch` (`--topic T --match-prefix P` o `--quickref-prefix QP`, con `--viejo`/`--nuevo`):
  cambia un trozo literal de la PRIMERA linea de una regla del topic o de una linea del Quick
  Reference. No pasa por `regla_reescribible`: no cambia la estructura de BLOQUES del markdown
  (listas, parrafos, codigo, HTML), asi que no necesita saber donde acaba la regla. El texto nuevo
  si puede llevar formato en linea (`codigo` en pareja, **enfasis**), igual que con
  `learning.update`. El trozo viejo tiene que salir una vez en el texto de la regla (sin numero,
  vineta, marca de retirada ni comentarios de disparadores o de enlace) y el nuevo ninguna.
  Ninguno lleva salto de linea, valla (```` ``` ````, `~~~`), `<!--`, `-->` ni `⊘`, y `--nuevo` no
  puede estar dentro de `--viejo` (si no, el replay no se distingue del primer cambio). Tras el
  cambio, la linea tiene que leerse igual para sus lectores: mismo numero y familia, misma marca,
  mismos comentarios, mismas comillas invertidas sueltas, y el texto no puede pasar a empezar por
  algo que abre otro bloque dentro del item (`>`, `#`, `-`/`+`/`*` con espacio, `1.`, `<`, una raya,
  una valla). Si no, cuarentena `primera-linea` y no se escribe nada. El emisor lo comprueba contra
  el fichero de hoy y el compactador otra vez. Replay = noop, tambien cuando el parche cambio el
  propio prefijo del ancla.
  Medido por la ruta del compactador (validate + apply_event sobre una copia de cada topic) en las
  2423 reglas bloqueadas del mismo corpus el 2026-10-28: el parche (cambiar la ultima palabra unica
  de la primera linea) se aplica en 2416 y deja el fichero igual salvo esa linea (y el `updated:`;
  en 9 de ellas la escritura anade ademas el salto de linea final que le faltaba al fichero); 4 van a
  cuarentena por un ancla ambigua o ausente (el prefijo de la medicion) y 3 no tenian palabra unica.
  La marca de retire entra igual en 2417; 6 van a cuarentena por el ancla.

### Changed
- `learning.retire` sobre una regla que `rewrite_rule` no puede reescribir ya no va a cuarentena: la
  marca va al final de su PRIMERA linea (delante del comentario de disparadores), con las mismas
  comprobaciones, y la nota con las mismas prohibiciones que el trozo. `learning.add --supersedes`
  sobre una regla asi sigue yendo a cuarentena (no entraba en lo decidido).
- `insert_at_section_end` (la usan `learning.add` y `--quickref`) deja una linea en blanco antes de la
  regla nueva cuando la de arriba es un parrafo o una vineta de otra familia. Pegada, una `N.` con
  N != 1 es continuacion del parrafo en CommonMark y `rewrite_rule` la rechazaba despues por
  `anterior`. Las reglas que ya estan pegadas no se reparan: medido, la linea en blanco solo
  desbloquea 230 de las 923 `anterior` (579 pasan a `bloque-multilinea` y 114 a `codigo-antes`).
- El mensaje de cuarentena de `rewrite_rule` nombra `learning.patch` y `learning.retire` en vez de
  «corrigela a mano».
- `/checkpoint-3t`, `/save-learning` y `/consolidate-3t` dicen cuando usar `learning.patch` (la
  cuarentena de `learning.update` por `anterior`, `bloque-multilinea` o `codigo-antes`), y los avisos
  de `journal-guard.sh` y `bash-journal-nudge.sh` lo nombran entre los eventos.

### Tests
- `test-learning-patch.sh`: los tres motivos, replay, guardias al emitir y al compactar (evento
  escrito a mano), Quick Reference, retire en reglas bloqueadas, la segunda capa de
  `comprobar_primera_linea`, el texto que abriria un bloque, el formato en linea aceptado y la linea
  en blanco de `insert_at_section_end`. Cada una de 15 mutaciones del compactador (quitar una
  guardia o el arreglo) pone en rojo al menos un aserto.
- `test-learning-retire.sh` seccion 8: la regla de varias lineas ahora se marca en su primera linea.
- `test-learning-update.sh` seccion 15: el motivo de cuarentena nombra `learning.patch` (antes, «a
  mano»). `test-flags-sin-lector.sh`: 20 tipos y 59 flags, con lo que lee `learning.patch`.
- README: «Twenty event types», con `learning.patch` y el retire en primera linea.

## [2.68.2] - 2026-10-28
El candado de una corrida completa por maquina (2.62.7) no respetaba el orden de llegada. Cada
corrida que esperaba probaba `mkdir` cada segundo, y al soltarlo ganaba la que despertara primero.
Medido en este Mac: una corrida `--con-candado` de mutation-check espero 4 h 42 min y perdio ante
otra que habia llegado 59 min despues; el candado paso a la segunda a las 16:30:25, y una corrida
completa dura horas.

### Added
- **Cola de turnos por orden de llegada en `tools/run-tests.sh`.** Cada corrida que espera saca un
  turno: una carpeta `<segundos>-<pid>` en `$CANDADO.cola` (`/tmp/3tm-run-tests.candado.cola`), al
  lado del candado. Solo prueba el `mkdir` la que no tiene delante un turno vivo; al tomar el candado
  saca su turno. El candado sigue siendo lo que deja una corrida a la vez: la cola solo ordena.
  Un turno muerto (kill -9) o con el pid reusado (otra hora de arranque, como el candado) se borra.
  El trap EXIT va antes de esperar: si matan a quien espera, su turno sale. Si el primero de la cola
  vive pero no toma el candado libre en 30 vueltas (parado con Ctrl-Z), se salta su turno, con
  aviso (`RUN_TESTS_COLA_PACIENCIA`): lo toma el siguiente de la cola y los de detras siguen en su
  orden. Cada 30 vueltas mas con el candado libre se salta un turno mas. Si no se puede sacar turno,
  espera como antes, sin orden, y lo dice.
- **Avisos de quien espera.** Si el candado pasa a una corrida que no tenia turno delante del suyo,
  imprime `AVISO run-tests: perdi el turno: la corrida pid <pid> ...` con los minutos que lleva. Cada
  10 min (`RUN_TESTS_CANDADO_AVISO`, en segundos) imprime cuanto lleva, quien tiene el candado y quien
  va delante en la cola.
- `tools/test-run-tests.sh`: 21 asertos de la cola y los avisos (seis que llegan una por segundo
  entran en orden; turno muerto, reusado, vivo parado, dos detras de uno parado; sin cola; turno que
  sale al tomar y al morir). `tools/mutaciones/m_run_tests.py` y `tools/mutation-check.sh`: 14
  mutantes, uno por conducta.

### Limites
- Una corrida de antes de este cambio (un worktree viejo) no saca turno y se puede colar; quien
  espera lo ve con el aviso de turno perdido.
- Dos que llegan en el mismo segundo van por pid, no por llegada. Un salto del reloj puede desordenar
  turnos. Las dos cosas solo cambian el orden: nunca dejan dos corridas a la vez.

## [2.68.1] - 2026-10-28
El usuario (via `/goalspec:interview`): en los cierres de `/checkpoint-3t` salia el aviso "hay 2
linea(s) de fence fuera del snippet" seguido del cierre entero en gris, y el snippet azul quedaba
arriba, fuera de la vista. Causa, medida en un cierre real del 2026-10-28: `print-recordatorios.py`
imprime el 🗓️ sin fence, pero el agente envolvia el prompt del evento en uno (en la ficha va dentro
de un fence). En el segundo Stop el guard ya no bloquea: avisa y anexa el cierre completo.

### Fixed
- `checkpoint-close-guard.sh`: si el cierre esta completo, en orden y al final, y solo sobra un
  fence, el aviso no reimprime el cierre; sin ningun otro problema es una sola linea. Con otro
  defecto del cierre (orden, snippet repetido, cola larga, bloque faltante) el anexo sigue igual.
- `checkpoint-close-guard.sh`: el pedido del cierre al agente dice que no agregue fences: solo el
  snippet trae el suyo; el 🔔 y el 🗓️ van sin fence aunque la ficha tenga el prompt dentro de uno.
- `templates/checkpoint-3t-step8.md` (8b y 8c): lo mismo.
- `test-checkpoint-close-guard.sh`: 3 casos nuevos (aviso de una linea sin anexo, instruccion al
  agente en el primer cierre, anexo que sigue con un defecto de orden). Con el guard de 2.67.3 los
  dos primeros fallan (el aviso salia en 36 lineas). El caso de la instruccion comprueba tambien que
  el mismo parrafo del aviso nombra `print-recordatorios.py`.

## [2.68.0] - 2026-10-28
Origen: p-d8b7bad1e1, decision d483 (opcion C). El dry-run de `migrar-tier2.py` del 2026-10-28 en
los 40 proyectos con memoria de una maquina encontro 1001 lineas movibles de mas de 800 caracteres
(~1,1 MB). Moverlas a mano proyecto por proyecto no escala: la migracion pasa a ser una capacidad del
plugin.

### Added
- `/migrar-tier2-3t`: dry-run, tabla por indice (mueve / acorta / no-migrable por motivo), un si del
  usuario y `migrar-tier2.py --apply` con respaldo en `.journal/migrar-tier2/`. Explica como
  deshacerlo.
- `migrar-tier2.py --aviso`: una linea `MIGRAR-TIER2: N linea(s) ... Corre /migrar-tier2-3t`, o nada;
  sale 0 siempre. No corre el plan entero (tardo hasta 5,5 s en un proyecto real y el hook de
  arranque tiene 10 s para todo): lee `pendientes/` una vez (ids con fila, meses con tabla) y tarda
  0,04-0,05 s en los 4 proyectos con mas texto largo. No cuenta lo que nunca se podra mover sin
  intervenir (sin `_id`, sin fichero destino, mes sin tabla, sin fila ni `_creado`, una linea de
  learnings que no es fila ni lista), asi que no se queda encendido tras migrar; solo una fila
  mensual ya cerrada cuenta de mas. En copias de los 8 proyectos del dry-run el aviso dio la misma
  cifra que el plan y callo tras `--apply`.
- `session-start.sh` lleva esa linea a los dos canales (agente y persona), fuera de Paperclip, como
  `MIGRAR-LEARNINGS`, e instala el comando con los demas `-3t`. Solo cuenta: nunca `--apply` en el
  arranque, porque mover el texto escribe en la memoria del usuario y eso lo confirma la persona.
- `test-migrar-tier2.sh` seccion 8 y asertos del aviso en las secciones 1, 3 y 7.

## [2.67.3] - 2026-10-28
Origen: p-8a21c08256, con p-c711eabb05 y p-e1bbf2d4e4. `snippet-vigente.py` (el aviso de snippet
viejo al pegar) no veia un `Retomamos:` pasado como argumento de un comando; 2.66.1 ya lo habia
cerrado en `snippet_de_transcripcion`, pero no en este hook.

### Fixed
- Un snippet pasado como argumento de un comando (`/goalspec:interview Retomamos: …`, tecleado o
  envuelto en `<command-args>`) cuenta como el snippet pegado. El argumento solo cuenta si empieza
  por una marca de snippet (`Retomamos:`, `Proximo paso:`, `p-…:`); un `Retomamos:` que cita esas
  etiquetas en su texto se sigue leyendo entero.
- Una marca `_retomar` que apunta a una ficha mas vieja que la pegada ya no sale como "ficha mas
  nueva": usa la misma regla de fecha que las demas fichas (`posterior()`).
- El filtro rapido de `snippet-vigente.sh` ve `Próximo paso:` con tilde, tal cual o escapada en el
  JSON (`\u00f3`).
- Comentarios que decian 2.65.2 para el cambio que salio como 2.66.1.
- `test-snippet-vigente.sh` bloques 13 y 13b: 7 asertos salen rojos contra 2.67.1 y todos verdes
  con el arreglo. `mutation-check.sh`: 2 patrones siguen al codigo nuevo y 4 casos nuevos
  (comando, comando sin marca, marca sin fecha, tilde).

## [2.67.2] - 2026-10-27
El CI de main tras el merge de #80 (2.66.0) salio rojo en `platforms` / windows-latest:
`test-migrar-tier2` pass=43 fail=3 (corrida 40520030467). ubuntu y macOS, verdes.

### Fixed
- `migrar-tier2.py`: el destino y el respaldo se imprimen con `/` tambien en Windows
  (`pendientes/2026-10.md`, no `pendientes\2026-10.md`), como `check-wikilinks.py`.
- `test-migrar-tier2.sh`: las rutas del `python3 -c` del aserto del `\|` escapado van por argv; dentro
  del codigo MSYS no las convierte y Windows no abria `D:\d/a/...`.
- `test-migrar-tier2.sh`, `test-pendiente-adopt.sh`, `test-update-puente.sh`: sha256 por Python en vez
  de `shasum`, que el Git Bash del runner windows-latest no trae ("shasum: command not found" en la
  corrida 40520030467). Ahi los asertos "no escribe nada" / "no cambia nada"
  comparaban vacio con vacio y pasaban siempre.

## [2.67.1] - 2026-10-27
Origen: p-d8e559e776. Tres limites de `snippet.hilo_externo` (2.67.0) quedaron sin declarar. Se
reprodujeron los tres sobre fichas de prueba.

### Fixed
- Una negacion que no va pegada a `leido completo` daba `HECHO`: `no he leido completo`, `nunca`,
  `sin`, `jamas`, `no fue leido completo el …` y `no  leido` (dos espacios). Ahora cuenta una
  negacion en toda la frase de delante (desde el ultimo `—`, `;`, `,`, `:` o `|`); una palabra
  dentro de la etiqueta entre comillas invertidas o pegada a un guion (`no-tocar`) no cuenta.
- La palabra `abierto` dentro de un nombre con guiones (`pedido-abierto-x`, `pr-abierto`) bloqueaba
  como un abierto fuera de su vineta. Ahora solo cuenta la palabra suelta.
- `test-hilos-externos.sh` seccion 7g: 20 asertos nuevos. 9 salen rojos contra 2.67.0; los otros 11
  vigilan que el cambio no bloquee de mas (fechas en espanol, etiquetas, una lectura negada y otra
  afirmada).

### Limites declarados
- Un numero que no es fecha tras `leido completo` (`leido completo 3 de 14`, `0%`) da `HECHO`. Queda
  asi: escribir `leido completo` sobre una lectura parcial es una seccion falsa, que este chequeo no
  promete atrapar, y exigir una fecha ISO bloquearia `el 26 de octubre`, `26/10` o `el dia 26`.
- Una negacion con otra palabra (`ni`, `tampoco`, `ningun`) o en otra parte de la linea (`no pude abrir
  dos, leido completo …`) no se ve.
- Un `.`, un parentesis o unas comillas `«»` no cortan la frase: `no hubo mas mensajes. leido completo …`,
  `(no hubo nuevos) leido completo …` o `«no tocar» leido completo …` bloquean. Se corrige separando
  con `—` o `;`, o poniendo la etiqueta entre comillas invertidas.

## [2.67.0] - 2026-10-27
Un cierre decia `Ninguno` sobre un hilo externo (una bandeja de mensajes entre agentes) que la sesion
habia leido solo en parte. La vista que uso filtraba por destinatario: vio 4 mensajes de un hilo de 14.
Un mensaje nuevo pedia una decision antes de un corte y otro, aceptado por otra cuenta, condicionaba la
fecha del recordatorio de calendario. Ninguna comprobacion del cierre miraba fuera de `memory/`.

### Added
- **Step 3-hilos** (`templates/checkpoint-3t.md`): si la sesion toco un hilo externo (bandeja, PR, issue,
  correo), el checkpoint lo lee COMPLETO (todos los destinatarios y estados, solo lectura) y escribe
  `## Hilos externos` en la ficha: una linea por hilo con `leido completo <cuando>` y sus mensajes, y una
  por cada cosa abierta con su `p-…`, `espera a <quien>` o `_descartado: …_`. Lo que toca a esta cuenta va
  como candidato en Step 3b.
- **`snippet.hilo_externo`** (`bin/checkpoint-audit.py`): `SALTADO` (el hook de cierre lo bloquea) si la
  ficha cita un hilo que ninguna linea de hilo de `## Hilos externos` lista (un id que solo sale en un
  `abierto:` o en una linea suelta no cuenta), items sin linea de hilo, un hilo sin `leido completo
  <fecha>` (o con un `no` delante), un hilo sin `abierto:` ni `abiertos: ninguno` debajo, o un
  `abierto:` sin dueno o con un pendiente cerrado. `espera a` sin nombre, `espera a nadie`, `no espera a`
  y `_descartado: _` vacio no son dueno. Si la ficha trae dos secciones `## Hilos externos`, mide las dos. La grafia del item no se exige exacta (`Abierto:`, `* abierto:`,
  `**abierto**:`); un item que no es `abierto…` ni `abiertos: ninguno` sale como no reconocido. Un id
  citado cuenta como listado solo entero (`5` no esta en `PR 15`). Fichas desde el 2026-10-26.
- **`memory/.hilos-externos.json`** (opcional, por proyecto): `fuentes` con `nombre`, `patron` (regex que
  reconoce un hilo citado en la ficha; el grupo 1 es el id) y `leer` (el comando que imprime el hilo
  completo, con `{id}`). JSON o regex ilegible, o una fuente sin `leer` con `{id}`: `SALTADO`, una sola
  linea (una config rota no apaga el chequeo en silencio). `leido completo` admite palabras de enlace
  antes de la fecha (`el`, `el dia`, `a las`).
- `test-hilos-externos.sh`.

### Sin cambio para quien no usa hilos externos
- Sin `.hilos-externos.json` y sin `## Hilos externos` en la ficha (o con la seccion solo con su
  placeholder), el chequeo no aparece en la salida.

### Limites declarados
- Atrapa la omision, no una seccion falsa: no puede saber si el hilo se leyo de verdad entero.
- Un hilo citado de una forma que ningun `patron` reconoce solo lo ve la instruccion de Step 3-hilos.
- La palabra `abierto` fuera de un item con vineta (linea suelta, cita, fila de tabla, pegada a la
  linea del hilo) bloquea como no reconocida; un abierto escrito sin esa palabra no se mide.
- Medido sobre la ficha real del caso (copia de solo lectura): sin config, sin cambios en la salida; con
  config, `SALTADO snippet.hilo_externo` nombrando los 4 mensajes citados.

## [2.66.2] - 2026-10-27
Origen: p-b4cac6d698. El repo es publico, y sus archivos actuales llevaban ids de pendientes nacidos en
otros proyectos y nombres de proyectos privados del autor, como ejemplos de casos reales.

### Fixed
- Codigo, pruebas, fixtures y plantillas usan nombres de proyecto e ids inventados con la misma forma:
  10 ids y unas 150 menciones en 35 archivos. Sin cambio de comportamiento: solo cambian comentarios,
  textos de prueba y fixtures; las suites de los archivos cambiados pasan.
- Fuera de este cambio, por decision del dueno del repo: las entradas viejas de este CHANGELOG, y los nombres
  que el codigo usa para funcionar (la variable de entorno de Paperclip, la ruta de estado de lookout,
  la URL de instalacion). El historial de git no se reescribe: lo viejo sigue legible por SHA.

## [2.66.1] - 2026-10-27
Dos huecos por los que un pendiente nacido en una sesion seguia en el hilo de la siguiente solo por
coincidencia (caso real de otro proyecto: el paso escrito y tres hermanos nacieron en una sesion sin
`Retomamos:`, sin `_relacionado` entre ellos).

### Fixed
- `marcar-retomar.py` (Step 8a2): si el `Proximo paso` es un pendiente nacido en la sesion, liga a el
  (`pendiente.relate`) los demas pendientes abiertos nacidos en ella que no tengan `_relacionado`; el que
  ya cita algo no se toca.
  La liga al nacer solo apuntaba al paso RECIBIDO. Un paso viejo no liga nada.
- `pendientes_afines.py` (`snippet_de_transcripcion`): un comando cuyo argumento empieza por `Retomamos:`
  (`/goalspec:interview Retomamos: …`) cuenta como el snippet. Antes el filtro borraba `<command-args>` y
  la sesion quedaba sin sello (`stamp-hilo.py`) y sin liga al nacer.

### Added
- `bin/test-hilo-hermanos.sh` (21 asertos; 11 rojos contra 2.66.0, incluido `stamp-hilo.py` de punta a punta).

## [2.66.0] - 2026-10-27
Origen: p-206fd62e68, propuesta f. 2.63.47 dejo de escribir lineas largas nuevas en Tier 2, pero las ya
escritas seguian alli. Medido 2026-10-27 en 9 proyectos de esta maquina: hasta 88 lineas de mas de 800
caracteres en `_pendientes.md`, 206 en `_learnings.md` y 101 en `_research-index.md`.

### Added
- **`bin/migrar-tier2.py MEMORY_DIR [--apply]`**. Sin `--apply` es un dry-run: lista cada linea de mas de
  800 caracteres de los tres indices, con su estado (`mueve`, `acorta`, `no-migrable: <motivo>`), su
  destino Tier 3 y el titulo propuesto. No escribe nada.
  Con `--apply`:
  - Un pendiente queda en Tier 2 con un titulo de 200 caracteres como mucho y con `_actualizado:`. Su id
    no cambia. El texto entero va a su fila mensual como `— detalle:` (la forma de 2.63.47). Si el pendiente
    no tiene fila mensual, crea una.
  - Las sub-vinetas de un pendiente (de cualquier nivel) y la prosa escrita despues de sus metadatos van
    al detalle del mismo pendiente.
  - Una linea de learnings o de research se acorta, y su texto va al fichero al que la linea ya apunta
    (`<!-- regla: -->`, `[[learnings/x]]`, `[[research/x]]`). Si ese fichero ya contiene el texto, solo se
    acorta la linea. Si no, el texto se anade como cita al final del fichero.
  Tier 3 se escribe y se comprueba antes de acortar Tier 2. El script trabaja bajo el lock del journal y
  re-sella las huellas. Antes de escribir, respalda lo que va a tocar en `.journal/migrar-tier2/`, como
  `<nombre>.pre-migrar` y con un `.gitignore` propio (en 2 de 3 proyectos medidos `.journal/` se
  versiona). No aplica si hay eventos sin compactar.
  Probado en copias de los 9 proyectos: 554 de 607 lineas largas migradas, 707 textos comprobados en Tier 3 y 0 perdidos. Las lineas que
  quedan son las listadas como `no-migrable`: sin `_id`, mensual sin tabla, sin fichero al que apuntar o
  `- [~]`.
- Prueba: `bin/test-migrar-tier2.sh` (46 asertos; incluye `research.upsert` y `learning.add` sobre filas
  ya acortadas). 7 mutaciones en `tools/mutaciones/m_migrar_tier2.py`.
  Una de ellas destapo un hueco, ya cerrado: si una escritura posterior al mismo destino borraba el texto
  de una anterior, el script no lo veia. Ahora repasa todos los textos en Tier 3 antes de acortar cada
  indice, y la linea que falle se queda como estaba.
- **`MUT_SOLO='<regex>' tools/mutation-check.sh`** (p-3a58571ac9): corre solo los casos cuya etiqueta
  casa. El filtro va despues del reparto por tandas (`MUT_JOBS`), asi que no cambia que tanda corre cada
  caso. Si no casa con ninguno, sale con error, para no dar un verde de 0 casos. La prueba
  (`tools/test-mutation-filtro.sh`, con una mutacion propia) cubre el filtro; la salida con error y
  `MUT_JOBS` no tienen prueba propia.

### Changed
- `/status-3t`: si algun indice tiene `largas` mayor que 0, el consejo nombra el dry-run de
  `migrar-tier2.py`.

## [2.65.1] - 2026-10-26
Origen: p-f324d6604f. 2.63.47 (`--titulo`, detalle en Tier 3) y 2.64.2 (puente viejo) no tenian mutaciones
propias: sus asertos nunca se habian visto fallar.

### Added
- `tools/mutaciones/m_tier2_limites.py` y 14 casos en `tools/mutation-check.sh`: tope y validacion de
  `--titulo`, detalle que pasa a Tier 3 y sobrevive a un update, aviso de texto largo, alcance del cierre
  (`print-pendientes-alcance.py`), marca `GRANDE` y `update-puente.py` (casado exacto, copia, dry-run).

### Fixed
- Dos asertos eran vacuos (la mutacion no los hacia caer): `_revisar == hoy` en el alcance del cierre y el
  umbral en bytes de `print-tier2-tamano.py`. `test-tier2-limites.sh` gana 3 asertos que los cubren.

## [2.65.0] - 2026-10-26
Origen: p-1e298b2d06. El aviso B de 2.64.0 (`pendientes.hilo_sin_reconciliar`) no atrapaba el incidente
que lo motivo: la sesion cambio un plan con texto que nombraba un pendiente, actualizo OTRO pendiente del
mismo plan, y B se apago para todo el grupo.

### Changed
- **`paso_ajeno.hilos_sin_reconciliar`**: ademas de la regla de grupo, un pendiente abierto del grupo
  (plan, ficha ajena o handoff) cuyo id aparece en el texto de la edicion sale aunque otro del grupo se
  haya tocado, salvo que la sesion lo actualizo, cerro o bloqueo. Texto de la edicion: old/new de Edit y
  MultiEdit, y el comando Bash que escribe un plan si no nombra tambien una ficha. Un Write no aporta ids.
  Mismo aviso y mismo formato; no bloquea.
- Los textos que describen el aviso (mensaje de `checkpoint-audit.py`, aviso de `checkpoint-close-guard.sh`,
  `templates/checkpoint-3t-step8.md` y el docstring de `paso_ajeno.py`) ya no dicen "no actualizaste ninguno"
  a secas: nombran tambien el caso del id nombrado y no tocado.
- Medido con `tools/replay-aviso-b-id-nombrado.py` (nuevo):
  - El incidente, con el `_pendientes.md` de ese momento: antes 0 ids; ahora 1, el que quedo falso.
    La variante "avisar por cada pendiente del grupo" daba 5 (4 sin cambio).
  - Cierres que avisan solo por la regla nueva, en los ultimos 200 transcripts de cuatro proyectos con
    el `_pendientes.md` de hoy (minimo): 5 de 138, 4 de 189, 3 de 62 y 0 de 105 en este repo. No se
    clasificaron uno a uno.
  - Sin excluir el Write eran 17, casi todo fichas que la misma sesion habia escrito en un cierre anterior.

### Limites declarados
- Un plan reescrito entero con Write solo lo ve la regla de grupo.
- No ve un hecho que nadie escribio con el id del pendiente al lado.

### Added
- Pruebas: 12 asertos nuevos en `test-aviso-hilo-sin-reconciliar.sh` (26 en total), con el par real: un
  hermano actualizado y otro id nombrado sin tocar, en plan, ficha ajena, handoff y Bash. Ids inventados.
- 7 mutaciones nuevas en `tools/mutaciones/m_avisos_pendiente.py`.

## [2.64.2] - 2026-10-26
Origen: p-6ba77d2ea4. 2.63.47 cambio el puente solo para proyectos nuevos; los ya instalados seguian
mandando leer `_pendientes.md` y `_learnings.md` enteros al arrancar.

### Added
- **`bin/update-puente.py`**: reescribe, en el `MEMORY.md` de auto-memoria del proyecto, SOLO el par
  exacto de lineas de la plantilla vieja (`Read _pendientes.md` / `Read _learnings.md`) por
  `/status-3t` + `grep`. Un puente editado a mano (otro texto, otro idioma, CRLF, lineas separadas) no
  se toca. Idempotente, deja `MEMORY.md.pre-2.64.2`, fail-open. `session-start.sh` lo corre y avisa.
- Prueba: `bin/test-update-puente.sh` (35 asertos, incluido extremo a extremo con HOME falso).

## [2.64.1] - 2026-10-24
Origen: la ronda de revision posterior al merge de 2.64.0 (revisor independiente). Las pruebas y un docstring de
2.64.0 llevaban datos recortados de un caso real de otro proyecto: el id de un pendiente vivo y frases de su
contenido. El repo es publico.

### Fixed
- `test-checkpoint-close-guard.sh`, `test-aviso-solape-pendiente.sh` y el docstring de `avisar_solape_pendiente`
  (`journal-emit.py`) usan ids, planes y textos inventados con la misma forma. Sin cambio de comportamiento.
- Limite: los datos recortados siguen legibles en el historial de git de 2.64.0 (y por SHA en GitHub aunque se
  reescriba el historial). Reescribirlo lo decide el dueno del repo; aqui no se hizo.

## [2.64.0] - 2026-10-24
Origen: incidente real de un agente de otro proyecto (2026-10-24), via `/goalspec:interview` del usuario.
El 🔔 del cierre mostro el texto viejo de un pendiente (un servidor que otra via ya habia parchado); el
agente lo corrigio a mano, hallo que un pendiente suyo solapaba un encargo que ya existia y cerro
con una pregunta en prosa. Cuatro huecos, cuatro avisos; ninguno bloquea y ninguno decide por el texto
(regla 216).

### Added
- **El 🔔 avisa si otra ventana toco su pendiente.** `print-pendiente-opcional.py` acepta
  `--transcript` (o lee el de `CLAUDE_CODE_SESSION_ID`) y, si `paso_ajeno.otras_ventanas` ve que otra
  sesion viva del proyecto corrio una herramienta de accion con el id en las ultimas 2 h, agrega
  `⚠ tocado en otra ventana …: verifica que el texto siga siendo cierto antes de abrirlo`. El 🔔 sale
  igual. El hook de cierre no exige pegar la linea (depende del transcript) y la lleva a la revision.
- **`pendientes.hilo_sin_reconciliar` (POR-DISEÑO).** Si la sesion edito un plan, un handoff o una
  ficha ajena que liga pendientes abiertos (`_relacionado`, `_origen`, la ruta del handoff en el texto)
  y no actualizo, cerro ni creo uno que nombre ese grupo (un `pendiente.add` suelto no cuenta), la
  revision del cierre lo avisa. Ve ediciones por Edit/Write/MultiEdit y por Bash cuando el comando
  nombra `memory/plans/<plan>.md` con una forma de escritura (heuristica). `paso_ajeno.hilos_sin_reconciliar`.
- **Aviso de solape en `pendiente.add`.** Si el texto cita un `plan-<slug>`, un handoff/plan/research
  `.md` o un fichero que ya tiene un plan `active` o `proposed` o un pendiente abierto, `journal-emit.py`
  avisa por stderr y escribe el evento igual.
- **Aviso de pregunta en prosa.** Si el texto de la respuesta, antes de los bloques del cierre y fuera
  de fences, termina en `¿…?` (la pregunta cierra la linea), la revision del cierre lo avisa (heuristica sobre prosa; un falso positivo
  solo da un aviso de mas).

### Tests
- `test-aviso-pendiente-otra-ventana.sh` (10), `test-aviso-hilo-sin-reconciliar.sh` (14),
  `test-aviso-solape-pendiente.sh` (12), tres bloques nuevos en `test-checkpoint-close-guard.sh`, y
  17 mutaciones en `tools/mutaciones/m_avisos_pendiente.py`.

### Limites declarados (medidos por el revisor independiente sobre el incidente real)
- **El aviso de solape (C) no ve el par real del incidente que lo motivo**: el duplicado citaba un handoff
  y el pendiente nuevo un fichero distinto (sin referencia compartida), y el plan estaba `proposed`. Sobre
  ese texto, C si dispara, pero contra otros pendientes por una mencion incidental ("mismo patron que …"),
  no contra el duplicado. Solo atrapa pares que comparten una referencia explicita; un solape sin ella
  queda fuera por la regla 216. Su prueba usa un par inventado que si comparte referencia.
- **El aviso de plan sin reconciliar (B) tampoco habria disparado en ese incidente**: la sesion edito el
  plan (por Bash) y actualizo OTRO pendiente del mismo plan; B se apaga por grupo en cuanto se toca uno, y
  el pendiente que quedo falso era otro del grupo. Para atraparlo habria que avisar por pendiente, con el
  ruido de las fases que no necesitan update. No se hizo.
- **El ⚠ del 🔔 (A) tampoco habria disparado en su incidente**: la otra ventana nombro el id dentro de su
  propio turno de cierre, que `otras_ventanas` excluye a proposito (2.63.43) para no avisar de sesiones que
  ya cerraron.
- La pregunta en prosa (D) solo mira el primer Stop de un `/checkpoint-3t`, no la respuesta posterior a la
  revision; la del incidente salio en un turno posterior al cierre.
- Los cuatro leen ids, campos y rutas, no hechos: un pendiente que se vuelve falso porque pasaron cosas en
  otra ventana sin nombrar su id ni tocar un plan/handoff/ficha ligado no se ve.
- Replay: `tools/replay-avisos-pendiente.py <memory> <carpeta de transcripts> [N]` reproduce la medicion
  (usa el `_pendientes.md` de hoy y, para D, el ultimo texto de la sesion, no la ventana del hook). Sobre
  los 60 transcripts mas recientes de este repo (46 con `/checkpoint-3t`): 0 avisos de B y 0 de D. Solo 1 de
  esos 60 edito un plan por Edit/Write (y actualizo sus pendientes), y B se apagaba con cualquier
  `pendiente.add` (corregido en esta version). La tasa de falsos positivos de B esta poco medida; en otros
  proyectos no se midio con un comando reproducible, asi que no se declara una cifra.

## [2.63.47] - 2026-10-23
Origen: p-206fd62e68 (otro proyecto con el plugin, 2026-10-21). Los indices Tier 2 crecen sin limite y el plugin
mandaba leerlos enteros: `_pendientes.md` 206 KB (217 abiertos, 75 lineas de mas de 800 caracteres),
`_learnings.md` 71 KB, `_research-index.md` 39 KB; en un tercero 371 KB y 461 KB. Cubre las propuestas
a-e del pendiente; la f (migracion con dry-run) queda abierta.

### Added
- **`pendiente.add --titulo`.** Tier 2 lleva solo el titulo (max 200 caracteres, mas largo se rechaza)
  y `--text` va entero a la fila mensual (Tier 3) como `<titulo> — detalle: <texto>`. El id es el hash
  del titulo (el texto visible de Tier 2), para que `repair-dualwrite.ids_invented` no lo tome por
  inventado. El replay no duplica y `pendiente.update` conserva el detalle.
- **`bin/print-pendientes-alcance.py`**: imprime solo los pendientes del alcance de Step 3a (`_revisar`
  vencida o de hoy, mas los `--ids` tocados), recortados a 200 caracteres, con los conteos.
- **`bin/print-tier2-tamano.py`**: tamano y lineas largas de cada indice Tier 2, con marca `GRANDE`.
- Prueba: `bin/test-tier2-limites.sh`.

### Changed
- **Step 3-pre ya no manda leer `_pendientes.md` entero**: corre `print-pendientes-alcance.py`.
- **El puente** (`/setup-memory`, `/migrate`) dice `/status-3t` + `grep` en vez de "Read" de los dos
  indices. Solo aplica a puentes nuevos: los ya escritos no se tocan.
- **`/status-3t` cuenta con `grep -c`** y corre `print-tier2-tamano.py` en vez de leer cada indice.
- **`journal-emit.py` avisa por stderr (no rechaza)** cuando `pendiente.add --text` pasa de 200
  caracteres sin `--titulo`, `learning.add --quickref` de 300, o `research.upsert` `--tema` de 200 /
  `--next-step` y `--resultado` de 300. No rechaza para no romper `/backfill-3t` ni plantillas viejas.

## [2.63.46] - 2026-10-23
Origen: p-1a69546329. `test-journal-race.sh` fallo en Windows en platforms 39984157994 (intento 1)
solo por reloj: el caso "un solo agente" tardo 5933 ms contra un tope de 3000, con items=10 y
lock=0. Bajo el supervisor lookout `supervisor-3-tier-memory` (d442). 2.63.45 queda para otro cambio.

### Changed
- **El tope de tiempo del caso "un solo agente" se mide contra la maquina.** Antes era fijo (1 s en
  POSIX, 3 s en Git Bash y en CI). Ahora la suite mide en la misma corrida 11 arranques de
  `journal-emit.py --help` (BASE) y exige `ms < 3/2 x BASE + 400`, en todas las plataformas. Medido en
  macOS: BASE ~370-450 ms, caso ~450-500 ms, tope ~950-1080 ms (el 1 s de antes, mas o menos). Sigue
  atrapando un compactador lento de verdad: con `compact()` frenado 1 s el caso fallo 5 de 5
  (1465-1573 ms contra 959-1012) y 3 de 3 con la maquina cargada (1770-1862 contra 1433-1511, donde
  las limpias pasaron con 842-916 contra 1412-1514); frenado 0.7 s fallo 2 de 2. Un primer intento
  con `2 x BASE + 500` dejo pasar una vez el freno de 1 s (BASE alta). items=10 y lock=0 siguen igual.
  Windows: no medido aun con este tope; lo dira el CI del PR.

## [2.63.45] - 2026-10-23
Origen: pendiente p-857fadfbd1 (sesion de 2.63.43), aprobado por el usuario bajo el supervisor lookout
`supervisor-3-tier-memory` (d433). Claude Code exporta `CLAUDE_CODE_SESSION_ID` a su Bash, pero
`journal-emit.py session_id()` solo leia `CLAUDE_SESSION_ID` y `THREET_SESSION_ID`: cada evento
emitido desde una sesion llevaba un uuid nuevo, y el journal no decia que sesion toco un pendiente.

### Fixed
- `journal-emit.py session_id()` lee tambien `CLAUDE_CODE_SESSION_ID`. Orden: `--session`, luego
  `CLAUDE_SESSION_ID`, `THREET_SESSION_ID` y al final `CLAUDE_CODE_SESSION_ID`; sin ninguna, un
  uuid nuevo por evento, como antes. Medido en esta instalacion: un evento emitido desde el Bash de
  Claude Code lleva el nombre del `.jsonl` de la sesion. `tools/run-tests.sh` ya quitaba la variable
  antes de las suites.
- Pruebas: seccion 10 de `test-hilo-pendientes.sh` (4 casos; el primero cae contra 2.63.43) y 2
  mutaciones en `m_hilo.py` (`sid-sin-claude-code`, `sid-claude-code-gana`).

### Changed
- `paso_ajeno.py`, `checkpoint-audit.py` (6b) y `checkpoint-3t.md` (5c-bis) ya no dicen que el
  journal ignora la variable. Los avisos de 2.63.43 siguen leyendo transcripts: el indice no guarda
  la sesion de un evento, y una instalacion sin la variable sigue con un uuid por evento.

## [2.63.44] - 2026-10-22
Origen: barrido de marcas `_retomar` consumidas (p-3e5f0b1ed9), nota del revisor; pendiente
p-2c810e5d71. Bajo el supervisor lookout `supervisor-3-tier-memory` (d425).

### Fixed
- **Quitar o mover `_retomar` ya no pega la raya al campo de antes.** Con otro campo detras de la
  marca, `pendiente.retomar` (con `--quitar` o con una ficha nueva) dejaba
  `_id: p-X_— _actualizado: …_`: la expresion que borra el campo se comia tambien el espacio de la
  raya siguiente. Ahora se para antes de ese espacio, como la de `_bloqueado`. Prueba:
  `test-marcar-retomar.sh` caso 17 (roja con 2.63.42, verde ahora).

## [2.63.43] - 2026-10-22
Origen: el usuario (via `/goalspec:interview`, bajo el supervisor lookout `supervisor-3-tier-memory`,
decisiones d408-d414). Un snippet de otro proyecto se titulaba con un pendiente y mandaba a
otro que la sesion solo habia desbloqueado y ligado en su cierre "para que
entre al hilo del snippet", mientras otra ventana ya lo trabajaba. Auditoria de 101 fichas de 4
proyectos (2026-10-20 a 2026-10-22, solo lectura): en 18 de unos 70 snippets con paso, el `p-…` era
uno que la sesion no trabajo; 5 de ellos dieron trabajo doble o un arranque perdido; 11 titulos no
cuadraban con su paso.

### Added
- **Tres avisos del snippet en la revision del cierre** (`checkpoint-audit.py`, POR-DISEÑO: viajan
  en la revision y no suman rechazo):
  - `snippet.titulo_paso`: el `p-…` de `Retomamos:` y el del `Proximo paso` difieren y ninguno
    tiene al otro en `_relacionado`.
  - `snippet.paso_no_trabajado`: la sesion no recibio el `p-…` del paso (prompt o snippet), no lo
    creo, y fuera del turno de `/checkpoint-3t` no lo corrigio, cerro ni edito fuera de `memory/`.
    Ligarlo, desbloquearlo, fecharlo, marcarlo o corregirlo en el cierre no cuenta.
  - `snippet.paso_otra_ventana`: otro transcript del proyecto (mismo directorio de Claude Code o uno
    que empieza por su nombre, sin subagentes) corrio Bash, Edit o Write con ese `p-…` en las
    ultimas 2 h y no corrio `/checkpoint-3t` despues; su turno de cierre y sus ediciones a `memory/`
    no cuentan. Medido sobre 22 cierres reales del 2026-10-22: avisa en 1, el caso real; con 24 h
    y contando todo, la primera version avisaba en 12 de 21, casi todo sesiones ya cerradas del
    mismo hilo.
  Los dos ultimos leen transcripts (`bin/paso_ajeno.py`), no el journal: el `session_id` de un
  evento sale de `--session` o de `CLAUDE_SESSION_ID`/`THREET_SESSION_ID`, y el cierre no pasa
  ninguno (Claude Code exporta `CLAUDE_CODE_SESSION_ID`, que `journal-emit.py` no lee), asi que
  cada evento lleva un uuid nuevo y el journal no dice que sesion toco un pendiente. `checkpoint-audit.py`
  acepta `--transcript`; `checkpoint-close-guard.sh` le pasa el suyo. Sin transcript legible, no hay
  aviso y el audit dice "no aplica". Corte: fichas desde el 2026-10-22.
- Pruebas: `test-paso-ajeno.sh` (31, fixture inventado `bin/fixtures/paso-ajeno/` con la forma del
  caso real: memoria y dos transcripts, el de la sesion y el de otra ventana sin cerrar) y 4 casos en
  `test-checkpoint-close-guard.sh`; 14 mutaciones (`m_paso_ajeno.py`).

### Changed
- El `corrige` de `snippet.ninguno_plan_activo` ya no pide hacer de la fase del plan el `Proximo
  paso`: lo es solo si la sesion la trabajo; si no, `ninguno — <plan> espera <que>`.
- `checkpoint-3t.md` Step 3a: ligar un pendiente es para que vuelva en el hilo, nunca para hacer el
  `Proximo paso` de algo que la sesion no trabajo; ligarlo, desbloquearlo, fecharlo o corregirlo en
  el cierre no lo hace trabajo de la sesion. `checkpoint-3t-step8.md` nombra los tres avisos nuevos.

### Limite declarado
Los avisos leen ids, no trabajo: una sesion que trabajo un pendiente sin nombrar su id ni emitir
`update`/`resolve` sale como "no lo trabajo", y una ventana que lo trabaja sin escribir su id en un
comando, o lo nombro hace mas de 2 h, no sale. Un worktree fuera de la carpeta del proyecto no se ve.

## [2.63.42] - 2026-10-22
Origen: el usuario (via `/goalspec:interview`, bajo el supervisor lookout `supervisor-3-tier-memory`,
decisiones d403-d406). Probando el mod `pendientes` 0.3.0 en un proyecto del usuario: el clic en un
pendiente pego el `Retomamos` de la Fase 3 de respaldos, que otra sesion (la de la Fase 4) ya habia
retomado y avanzado; y una ventana nueva, sin ningun prompt, mostraba RELACIONADO AL TRABAJO ACTUAL
con pendientes del plan de otra ventana abierta.

### Fixed
- **`/checkpoint-3t` quita la marca `_retomar` que la sesion consumio.** `stamp-hilo.py` sella
  ademas `hilo_retoma: <slug>` (la ficha que el snippet mandaba leer), y `marcar-retomar.py`
  (Step 8a2), tras poner sus marcas, emite `pendiente.retomar --quitar --ficha sessions/<slug>` para
  cada id de `hilo_paso` que siga con `_retomar` a esa ficha y no haya quedado marcado ahora. Antes
  la marca solo se movia si el paso nuevo citaba el mismo pendiente; si caia en otro (la Fase 4
  marco el de Bitbucket) o era `ninguno`, la marca vieja seguia en PLANES ACTIVOS y el clic pegaba un
  snippet ya hecho. El compactador quita la marca solo si todavia apunta a esa ficha: si otra sesion
  ya la movio a la suya, no la toca. Una ficha sellada antes de esta version no trae `hilo_retoma` y
  no quita nada.
- **Mod `pendientes` 0.3.1: SIGUIENTE y RELACIONADO salen del trabajo de esta ventana.** El hilo
  sale de la ficha que escribio esta sesion (`session_id:`) o, si aun no escribio ninguna, de la que
  manda leer el `Retomamos:` que recibio (prompt o system prompt del relevo). Sin ficha, los `p-…`
  abiertos que la persona cito en sus prompts de esta ventana hacen de paso, y el hilo sale de
  ellos. Una ventana nueva sin prompt no muestra esas dos secciones. Hasta 0.3.0 salian de la ficha mas
  nueva del proyecto, que suele ser de otra ventana viva. El campo `ficha` del JSON es ahora esa
  ficha (o null).

## [2.63.41] - 2026-10-22
Origen: el usuario (via `/goalspec:interview`, bajo el supervisor lookout `supervisor-3-tier-memory`,
decisiones d372 y d373). Con varias ventanas del mismo proyecto aparcadas tras su checkpoint, las
marcas `_retomar` salian en VENCEN como `retomar hoy` / `retomar desde FECHA`, igual que lo que vence
de verdad, y no se distinguia un plan a medias de un pendiente con fecha. 3-tier-memory solo cambia
textos; el bump acompana al mod.

### Changed
- **Mod `pendientes` 0.3.0: PLANES ACTIVOS, una seccion propia para los snippets sin cerrar.**
  `pendientes-ahora.py` devuelve `planes`: una fila por ficha que nombran las marcas `_retomar`
  vigentes (de hoy o pasado, sin `_revisar` futuro), la mas reciente arriba, todas y fuera del tope
  de 7. Cada fila trae la ficha, su `Proximo paso`, el snippet `## Como retomar` (el clic lo pega),
  los pendientes que la citan y `ventana`: `abierta` si un proceso vivo de Claude Code tiene el
  `session_id` de la cabecera de la ficha (el registro de procesos de Claude Code, un `<pid>.json` por
  sesion abierta, con la hora de arranque
  comparada para no contar un pid reusado), o `abierta` con `retomada` si otra ventana viva del
  proyecto o de un worktree suyo recibio su paso: pegado por la persona, o en el system prompt de un
  relevo de lookout (`prompt_snapshot`, que se lee hasta 2 MB porque llega tras la cabeza de 256 KB;
  medido en el byte 279397). Si no, `cerrada` con los dias desde la ultima actividad de su
  transcripcion. Sin ese registro, solo la transcripcion: `activa` (2 h) o `sin actividad N d`. En
  Windows el registro no se usa: alli `os.kill(pid, 0)` manda CTRL_C_EVENT en vez de preguntar si el
  proceso vive, y sin `ps` un pid reusado pasaria por vivo (lo vio platforms.yml en windows-latest).
  VENCEN queda solo para `_revisar`, y `resumen.vencidos`/`hoy` ya no cuentan `_retomar`; un paso de
  snippet tampoco sale en SIGUIENTE ni en ALTA, salvo en VENCEN si ademas tiene `_revisar` vencido.
  El panel pinta el bloque arriba (`↻` titulo, `◉ abierta` / `◉ retomada` / `◉ aquí` /
  `○ cerrada N d`), descuenta
  sus filas del alto de la lista, y la tarjeta sobre el prompt anade `↻ N planes`.

### Docs
- `marcar-retomar.py`, `journal-emit.py` (`pendiente.retomar`), `test-marcar-retomar.sh` y
  `checkpoint-3t-step8.md` (8a2) dicen PLANES ACTIVOS en vez de VENCEN. README del mod: la seccion
  nueva y VENCEN solo con `_revisar`.

## [2.63.40] - 2026-10-22
Origen: `p-47b5252196` (Known de 2.63.31). Cuando Step 8b imprime la ficha con una variable
(`"$SESSION_FILE"`), `checkpoint-close-guard.sh` toma la ultima ficha que la sesion escribio. Solo la
encontraba si la escribio un Write o Edit con `/` en la ruta y llevaba el sello `session_id` de la
sesion. En los otros casos callaba.

### Fixed
- **Ficha escrita por Bash**: cuenta una redireccion `>`, `>>` o `tee [-a]` a `memory/sessions/*.md`
  (`escritas_por_bash()`), con las variables asignadas en el mismo comando y su `cd`. No cuentan `2>`,
  `&>` ni `>&`.
- **Ficha sin sello**: si ninguna ficha escrita lleva el sello de la sesion, vale la ultima que no
  tiene ninguna linea `session_id:` y trae `## Como retomar`. `/backfill-3t` no escribe esa seccion
  y sella con el id de la sesion de origen; en esta busqueda un sello distinto nunca se toma. La
  ficha sellada va primero: una ficha vieja editada despues no la tapa.
- **Ruta con barras invertidas** (Windows): la busqueda de fichas escritas acepta `\` como `/`.
- **`cd dir;` delante del comando**: el directorio de un `cd` sin comillas ya no se lleva el `;`, `&`,
  `|` o `)` que lo sigue. Vale para la escritura por Bash y para el `cd` que ya resolvia el argumento
  de `print-como-retomar.py` (los dos usan ahora `_RE_CD`); antes `cd memory; …` tomaba `memory;`.
- **`(cd dir; …)` en un subshell**: un `(` delante del `cd` tambien abre el comando (decision d383).

### Added
- Ocho casos en `test-checkpoint-close-guard.sh` (seccion p-47b5252196). Con el guard de 2.63.35
  caen los siete que esperan un bloqueo; el octavo (Bash con el sello de otra sesion) calla en los
  dos. El de barras invertidas, fuera de Windows, usa un archivo cuyo nombre lleva las barras: mide la
  busqueda de la ruta, no al productor real; en Windows usa la ruta nativa de `cygpath -w`.
- Mutaciones `bash-ignorado`, `sin-sello-ignorado`, `sin-sello-sin-retomar`, `barras-solo-slash`,
  `cd-con-punto-y-coma` y `cd-sin-subshell` (`tools/mutaciones/m_ficha_sesion.py`), cada una con su
  aserto en `tools/mutation-check.sh`.

### Known
- Una ficha escrita por Bash con una variable asignada en OTRA llamada Bash no se resuelve: el estado
  del shell no pasa de una llamada a otra.
- La regla del sello vale solo en la busqueda de Step 8b con variable. El respaldo anterior a esta
  version (si nada nombro la ficha, vale el ultimo Write del turno que trae `## Como retomar`) sigue
  sin mirar el sello: un Write de una ficha con el sello de otra sesion en ese turno se toma.

## [2.63.37] - 2026-10-21
Origen: p-9979f998bf.

### Fixed
- **La frase de `pending_left` en `/consolidate-3t` Step 4b terminaba en `seconds.).`** Sobraba el
  punto antes del parentesis de cierre. Ahora lee `run it again after a few seconds).`

## [2.63.36] - 2026-10-21
Origen: dos pendientes de la sesion de 2.63.32 (`p-ff21920a7e`, `p-8b64173d39`), hechos por la
sesion `pendientes-a-futuro` bajo el supervisor lookout `supervisor-3-tier-memory` (d354). Solo
pruebas y comentarios: ninguna conducta cambia.

### Tests
- **Aserto propio de `snippet.ninguno_defecto` con un bloqueado vencido.** `test-bloqueado-fecha.sh`
  arma una ficha `Ninguno` cuyo `## Bugs fixed` cita un bloqueado con `_pendiente:`. Con su
  `_revisar` ya pasado espera SALTADO (es un defecto abierto e inmediato); con `_revisar` futuro,
  HECHO. Antes, revertir esa guardia a `i not in bloqueados` dejaba la prueba en verde (nota MINOR
  del revisor de 2.63.32); ahora la prueba cae con esa reversion.

### Docs
- `checkpoint-audit.py`: el comentario de `DESDE_BLOQUEADO_FECHA` decia que las fichas anteriores no
  cambian al re-auditarlas; eso vale solo para `pendientes.bloqueado_sin_fecha`, porque
  `espera_viva` no tiene corte. Los puntos (c) y (d) de las reglas de `Proximo paso` decian que todo
  `_bloqueado` queda fuera; ahora dicen que un bloqueado con `_revisar` pasado es inmediato, como ya
  hacia el codigo.

## [2.63.35] - 2026-10-21
Origen: `p-0c334693d4`. En Windows (Git Bash) una ruta POSIX escrita dentro del texto de un comando
(el argumento de `print-como-retomar.py` como ruta de unidad tipo `/<letra>/<dir>`, o la ruta
temporal de mktemp) llega tal cual al guard:
MSYS solo convierte argumentos sueltos y variables de entorno. El Python nativo de Windows la
resolvia contra la unidad actual, no encontraba la ficha y `checkpoint-close-guard.sh` callaba.

### Fixed
- **El guard convierte con `cygpath -w` una ruta que empieza por `/` cuando corre en Windows**
  (`nativa()`, dentro de `resolver()`): vale para el argumento de `print-como-retomar.py` y para el
  `cd` del mismo comando. Si `cygpath` falta o falla, la ruta queda como estaba. Fuera de Windows no
  cambia nada.

### Added
- Dos casos en `test-checkpoint-close-guard.sh` con la ruta de la ficha sin convertir dentro del
  comando: la ruta temporal de mktemp y la de unidad `/<letra>/<dir>`. Con el guard de 2.63.31 caen los dos en windows-latest
  (platforms run 39695484855 sobre 52cad3a: 282/2, el resto de suites verdes). Fuera de Git Bash
  pasan siempre y la suite imprime un SKIP.
- Mutacion `sin-nativa` (`tools/mutaciones/m_ficha_sesion.py`): quita la conversion; solo puede caer
  en Git Bash, y en ubuntu sale "no evaluable aqui".

### Known
- La mutacion `sin-cygpath` del arnes (2.63.18) deja de medir algo en Git Bash: con este arreglo el
  guard encuentra la ficha aunque el arnes no convierta las rutas. `tools/mutation-check.sh` no corre
  en Windows (`RUN_MUTATION=0` en platforms), asi que hoy no da un falso aviso.

## [2.63.34] - 2026-10-21
Origen: p-4c4f8274a6. `test-journal-race.sh` fallaba de vez en cuando en macos-latest (p. ej. CI
38756506567, trial 4: `open=9 rows=19 quarantine=2`) y nadie sabia por que: la prueba solo imprimia
contadores.

### Fixed
- **Un evento se perdia si el compactador leia su archivo mientras `journal-emit.py` lo escribia.**
  `write_event` creaba `pending/<evento>.json` con O_EXCL y escribia el contenido despues. Un
  compactador que listaba `pending/` en ese hueco leia un archivo vacio, lo mandaba a cuarentena con
  `malformed: Expecting value: line 1 column 1 (char 0)` y el evento no volvia nunca (`malformed` no
  se rescata). Quien lo emitio ya tenia su id y creia que estaba guardado. Medido en una Mac con 4
  corridas de `test-journal-race.sh` en paralelo: 2 de 1000 trials, los dos con la firma de CI. En
  uso real puede pasar cuando una sesion compacta (session-start, recall) justo en ese instante en
  que otra emite.
  - `journal-emit.py` escribe el evento en `pending/.<evento>.json.tmp` (O_EXCL) y lo renombra al
    `.json`: un compactador solo ve el evento entero o no lo ve. El temporal va en `pending/` y no en
    una carpeta nueva porque el rename tiene que quedar en el mismo sistema de archivos y porque
    `.journal/.gitignore` no se reescribe en instalaciones viejas: una carpeta nueva se versionaria.
  - `journal-compact.py` deja en `pending/` un `.json` ilegible si su mtime esta a menos de
    `STALE_SECONDS` (60 s) de ahora, para la pasada siguiente. Protege a los `journal-emit.py`
    anteriores a 2.63.34 que siguen instalados en otras sesiones. 60 s es la vida que el lock ya le
    da a un proceso vivo: un emit que no escribio en ese plazo murio, y su evento va a cuarentena
    como antes. Una mtime en el futuro lejano cuenta como vieja: nada se queda en `pending/` para
    siempre. Tambien borra el `.json.tmp` de mas de 60 s que deja un emit que murio a medias.
    Si ese emit solo estaba parado (una Mac que se durmio a mitad) y no muerto, su rename falla y
    `journal-emit.py` reescribe el evento con el seq siguiente: no se pierde (revisor externo).
    Limite: un compactador anterior a 2.63.34 no lo borra; hasta que corra uno nuevo, ese `.tmp`
    hace que `ls -A pending/` lance el compactador en cada arranque de sesion (no aplica nada).
- **`test-journal-race.sh` imprime el `.reason` y el evento de cada cuarentena (y lo que haya en
  `failed/`) cuando un trial sale rojo.** Nota: su contador `quarantine=` cuenta archivos, y cada
  evento apartado deja dos (el `.json` y su `.reason`): `quarantine=2` es un evento.

### Added
- `bin/test-journal-hueco.sh` (12 casos): abre el hueco a proposito, sin depender del azar. Corre un
  compactador entre la creacion y la escritura del evento (rojo en 2.63.25: el evento era visible y
  acababa en cuarentena; verde ahora), y prueba el `.json` vacio de un emisor viejo (reciente se
  espera; 120 s o una hora en el futuro, cuarentena) y el temporal huerfano (reciente se respeta;
  120 s se borra; si era de un emit parado, el evento se reescribe). `test-journal-race.sh` con el arreglo: 60 de 60 corridas, 600 trials, 0
  cuarentenas, con 4 en paralelo (de 2 en 1000 antes; esta cifra sola no lo probaria).
- Cuatro mutaciones en `tools/mutation-check.sh` que esta suite tumba: el emit vuelve a escribir
  directo el `.json` (`m_emit_directo.py`), el compactador deja de esperar al ilegible reciente, y
  lo espera para siempre (`m_compact_espera.py`), y el emit no reescribe cuando le borraron el
  temporal (`m_emit_sin_reintento.py`).
- Las plantillas que mandan compactar (`checkpoint-3t`, `save-learning`, `backfill-3t`,
  `consolidate-3t`, `migrate`) dicen que hacer con `pending_left>0`: otro agente esta emitiendo en
  ese momento (o un emisor anterior a 2.63.34 a medio escribir); se vuelve a correr en unos segundos,
  como con `JOURNAL busy`.

## [2.63.33] - 2026-10-20
Origen: p-7fd6a82eaa, el gap que dejo abierto la auditoria de hilos de 2.63.22 (decision d284 del
usuario: chequeo SALTADO con fecha de corte; plan aprobado en d305).

### Added
- **Un cierre `ninguno` ya no entierra un plan `active`.** Nuevo chequeo
  `snippet.ninguno_plan_activo` en `bin/checkpoint-audit.py`: si el snippet de `Como retomar` es
  `ninguno` (con bloque o colapsado), `## Plans` enlaza un plan `active` (tambien con `../`, `.md`
  o `#ancla`; fila del indice o, sin fila, su frontmatter) y ningun pendiente ABIERTO de
  `_pendientes.md` lo cita en `_relacionado:`, sale SALTADO y el hook de cierre lo rechaza. Lee el
  campo `_relacionado`, nunca la prosa del plan ni del pendiente (regla 216). Un plan cuyo fichero
  no empieza por `plan-` se liga con `plan-<nombre del fichero>`. Solo fichas con fecha 2026-10-21
  o posterior.
- **Step 5 de `/checkpoint-3t`: cada fase abierta o disparador de un plan tocado es un pendiente
  ligado** (`pendiente.add --relacionado plan-<slug>`, con `--revisar` si espera una fecha),
  propuesto como candidato en Step 3b. Un plan sin nada abierto se cierra con `plan.upsert`.
- Prueba `bin/test-ninguno-plan-activo.sh` (19 asertos; los 19 caen con el checkpoint-audit.py de
  2.63.22) y 7 mutaciones nuevas (`tools/mutaciones/m_ninguno_plan.py`).

### Limites
- No lee el texto viejo de un plan: un plan `active` con fases solo en su prosa sale SALTADO hasta
  que alguien registra la fase como pendiente o cierra el plan. Un pendiente ligado falso (que no
  es la fase real) lo pasa: el chequeo vigila la omision, no la calidad del enlace.

## [2.63.32] - 2026-10-21
Origen: el usuario (via `/goalspec:interview`, bajo el supervisor lookout `supervisor-3-tier-memory`,
d296-d301) reporto cierres que dejaban un pendiente `_bloqueado` sin fecha y snippet `Ninguno`, y
pidio auditar en que casos pasa y cerrar el hueco. Caso real: un proyecto del usuario, `p-98a561dc02`
(espera a que la cuenta de infra instale un plugin y un dev mande un mensaje). Auditoria de solo
lectura del mismo dia sobre los 39 proyectos 3-tier de la Mac: 7 tienen bloqueados, 54 abiertos,
50 sin `_revisar`, y en los 7 hay fichas `Ninguno` que citan un bloqueado. Esos 50 se
arreglaron el mismo dia con aprobacion del usuario (d303): 12 desbloqueados porque esperaban una
decision o un comando suyo, 38 fechados al 2026-10-25.

### Changed
- **Todo bloqueado lleva fecha.** `journal-emit.py --bloqueado-por` sin `--revisar` nace con
  `_revisar: hoy+5` (la regla 2 de Step 3b) y lo avisa por stderr. `pendiente.block` acepta
  `--revisar` y, sin el, pone hoy+5 salvo que la linea ya traiga un `_revisar` futuro (lo conserva).
  `--desbloquear` quita tambien el `_revisar` (era la fecha de mirar si llego la espera; con el
  puesto, `Proximo paso: pedirle a <quien> …` salia rechazado como fecha futura), salvo que se de
  `--revisar`, que queda como ventana nueva. Un evento `pendiente.block` anterior a 2.63.32 se
  aplica como antes: el bloqueo sin ventana, y el desbloqueo sin tocar la que haya.
- **Ese dia vuelve a salir.** `print-pendiente-opcional.py` (🔔 vence hoy, ➕ vencidos) ya no
  descarta un bloqueado con `_revisar`; le anade "Espera a alguien de fuera: mira si ya llego".
  `pendientes_afines.hacible` (hilo y afines) y `checkpoint-audit.py` (`snippet.proximo_paso`)
  tratan como accionable un bloqueado cuyo `_revisar` ya paso: el paso es mirar si llego. Antes
  de su fecha sigue fuera. Un bloqueado sin `_revisar` sigue fuera de todo, como antes.
- **`expire-pendientes.py` nunca caduca un bloqueado.** Su `_revisar` vencido significa "mira si
  ya llego", no "dejo de ser compromiso"; sin esto, /triage-3t habria caducado cada espera viva al
  dia siguiente de su fecha. Lo cuenta en `excluidos: _bloqueado N`.
- **La pregunta al cerrar.** Si para que un bloqueado se mueva hace falta que el usuario le pida
  algo a alguien, el agente le pregunta si lo pedira el (AskUserQuestion, o SendMessage al
  supervisor): si dice que si, no es bloqueo y el paso es `pedirle a <quien> <que> (p-…)`; si no,
  queda bloqueado con su fecha. Va en Step 3b de `checkpoint-3t.md`, en Step 8, y en el aviso
  `snippet.ninguno_bloqueo` de la revision del cierre.
- Plantillas: se quita la regla que prohibia `--revisar` en un pendiente que espera a un tercero
  (Step 3b) y la que mandaba el seguimiento a `routine-followup` (Step 8). /triage-3t fecha los
  bloqueados viejos con `pendiente.window`.

### Added
- **`pendientes.bloqueado_sin_fecha` en `checkpoint-audit.py`.** SALTADO si `## Pendientes` de la
  ficha lista un `_bloqueado` sin `_revisar` (corre tambien en `--solo-snippet`, asi que el hook
  de cierre lo rechaza); POR-DISEÑO con el conteo si los sin fecha estan solo en el indice. Fichas
  anteriores al 2026-10-20 no se miden. Sobre la ficha real del caso (un proyecto del usuario, commit
  `1281555`) sale SALTADO; con 2.63.22 salia solo el aviso `snippet.ninguno_bloqueo`.
- Prueba: `bin/test-bloqueado-fecha.sh`; `bin/test-flags-sin-lector.sh` suma `--revisar` a `pendiente.block`.

## [2.63.31] - 2026-10-20
Origen: `p-e1799cd04c`. El Step 8b real imprime el snippet con
`python3 "$JBIN/print-como-retomar.py" "$SESSION_FILE"`, y `resolver()` descarta toda ruta con `$`.
Si la ficha se escribio en un turno anterior (Step 2 antes de una respuesta del usuario), el turno de
Step 8b quedaba sin ficha y `checkpoint-close-guard.sh` callaba entero: snippet, calendario, 8e y el
chequeo de 7a. El pendiente cita 9 turnos reales (medidos el 2026-09-28,
[[sessions/2026-09-28-aviso-7a-al-cierre-del-turno]]) y la sesion 8ef6459e del 2026-09-29 (`"$SF"`);
esta version no los re-midio.

### Fixed
- **El guard toma la ficha de la sesion cuando `print-como-retomar.py` recibe una variable.** Vale
  la ultima ficha que esta sesion escribio o edito, en cualquier turno, y solo si su frontmatter
  lleva el `session_id` de esta sesion (lo sella Step 5c-bis antes de Step 8): un `/backfill-3t`
  escribe fichas de otras sesiones.
- **Antes, expande las asignaciones del mismo comando.** `OTRA=memory/sessions/x.md; …
  print-como-retomar.py "$OTRA"` revisa `x.md`, igual que la ruta literal: el estado del shell no
  pasa de una llamada Bash a otra, asi que la variable suele asignarse ahi. Solo si la variable queda
  sin resolver, o su ficha no existe, vale la de la sesion. Sin esto, un triage que imprimia la ficha
  de otra sesion revisaba la propia (adversario externo, ronda sobre 231abec).

### Added
- Caso `p-e1799cd04c` en `test-checkpoint-close-guard.sh` con la forma de Step 8b (`"$SESSION_FILE"`
  y `"$SF"`) y una ficha escrita en un turno anterior. Control: una ficha sellada con otra sesion se
  queda en silencio. Caso del triage con la variable asignada: se revisa la misma ficha que con la
  ruta literal (con 2.63.18 pasa, porque callaba con cualquier variable; lo mide `asigna-ignorada`).
  Arnes del arbol publicado (285 asertos, con los de 2.63.22-2.63.30): 285/285, y 280/5 con el guard
  de 2.63.18 (los 3 de Step 8b y 2 de 2.63.22). Mutaciones `variable-callada` y
  `asigna-ignorada` (`tools/mutaciones/m_ficha_sesion.py`); `ficha-cualquiera` reapuntada a la linea
  nueva.

### Known
- Siguen en silencio: una ficha escrita por Bash (no Write/Edit), una ficha sin el sello de la sesion,
  y una ruta de Write con `\` (Windows; `SESION_RE_G` solo acepta `/`, como antes).
- En un triage que imprime la ficha de otra sesion con una variable que NO se asigna en el mismo
  comando, si esta sesion ya escribio una ficha sellada, el guard revisa la de esta sesion.

## [2.63.30] - 2026-10-20
Origen: `p-274c87b575` (reportado desde otro proyecto en `/consolidate-3t`).

### Fixed
- **Una valla dentro de codigo en linea ya no bloquea `learning.update`.** La guarda `codigo-antes`
  de `regla_reescribible` busca ```` ``` ````, `~~~` o un `<` al inicio de linea en todo lo que hay
  antes de la regla. En el fichero reportado la unica coincidencia era `~~~~` dentro de codigo en
  linea (`` `OpenSSH.Server~~~~0.0.1.0` ``, regla 1); no un `<`, como decia el reporte. Con ella
  ninguna regla posterior se podia editar. Medido con una copia de ese fichero: 2.63.20 manda la
  regla 23 a cuarentena con `codigo-antes` y esta version la reescribe. Ahora cada tramo de codigo
  en linea de la linea (CommonMark 6.1: una tira de n comillas invertidas cerrada por la siguiente
  de exactamente n) se cambia por una letra antes de buscar. Una tira sin pareja, o de otro largo,
  no se toca y sigue negando. Un tramo que cruza lineas tampoco se empareja: la linea que sigue
  puede abrir una valla de verdad (`` `texto `` y luego `~~~ texto` aqui.`), asi que se sigue negando
  aunque a veces no haya bloque. Seccion 24 de `test-learning-update.sh`, tres mutaciones nuevas
  (`m_codigo_en_linea.py`) y siete lineas con codigo en linea en el oraculo CommonMark.

## [2.63.27] - 2026-10-20
Origen: una corrida de mutation-check que cruzo la medianoche UTC tumbo los asertos del bloque 8e
de `test-checkpoint-close-guard.sh` (run 39342960137, intento 1; `p-091714b9cf`). La prueba leia
la fecha una vez al arrancar, y `print-pendiente-opcional.py` (llamado por la prueba y por el hook)
la volvia a leer al correr: si el dia cambiaba entre medio, el pendiente que vencia "hoy" ya no
vencia y el 8e salia vacio.

### Fixed
- **`test-checkpoint-close-guard.sh` no depende de la hora.** La prueba fija una sola fecha
  (`2031-03-15`, o `HOY_PRUEBA`) y pone un `sitecustomize.py` en su mktemp, por `PYTHONPATH`, para
  que `datetime.date.today()` devuelva esa fecha en todo python que lanza, el hook incluido. El hook
  y los scripts no cambian. Un aserto nuevo comprueba que un python hijo ve la fecha fija.
- Prueba roja: la prueba anterior con la fecha de arranque en ayer da 6 fallos (los dos bloques 8e).
  Con el arreglo pasa entera con `2031-03-15`, con ayer y con el dia real.
- `tools/mutation-check.sh`: caso nuevo "prueba con fecha fija" (`m_hoy_fijo.py sin-parche`): sin
  el parche cae "el fixture trae un 8e con contenido".

## [2.63.25] - 2026-10-20
Origen: pedido del usuario. Un agente cerro con `/checkpoint-3t`, dejo su prompt para retomar y
siguio con una shell en segundo plano viva: un muestreo que cada 15 minutos escribia "Timeout
expired", justo el log que su Como retomar mandaba leer. El agente no puede preguntarle al harness
que tareas tiene vivas, y tras una compactacion no recuerda lo que lanzo.

### Added
- **`bin/shells-abiertas.py`: lista las shells en segundo plano que la sesion dejo vivas.** Lee el
  transcript de la sesion (`$CLAUDE_CODE_SESSION_ID`, o `--session-id`/`--transcript`). Cuenta los
  Bash con `run_in_background`, los Bash que pasaron solos a segundo plano al vencer su timeout y los
  `Monitor`. El id de cada tarea sale del campo que el harness guarda en el resultado
  (`toolUseResult.backgroundTaskId` en un Bash, `taskId` en un Monitor), no del texto: un `echo` que
  imprime la frase de lanzamiento no abre nada (revisor externo, ronda 1). Medido en 400 JSONL: los
  985 lanzamientos reales traen ese campo. Una linea sin el (transcript viejo) se lee por el texto,
  anclado al inicio. Una tarea se cierra con una `<task-notification>` con `<status>`, con un evento
  `[Monitor expired`, o con un TaskStop (`Successfully stopped task` o `No task found`). Una
  notificacion que solo aparece en la salida de un Bash o en un mensaje del agente no cierra nada. Por tarea abierta imprime el comando, su fichero de salida con
  tamano y edad, y sus ultimas lineas. Al final, `resumen: abiertas=N cerradas=M`. Solo lee: nunca
  para nada. Limites: una tarea que murio sin notificacion sale como abierta. Un `/clear` o un
  resume que abre otro JSONL no hereda las tareas del anterior. Un proceso con nohup, una pestana de
  otro agente o un subagente quedan fuera, por decision del usuario.
- **`/checkpoint-3t` Step 7c, antes de Step 8.** Corre el script y pone cada shell abierta en una de
  cuatro casillas. **Sobra**: se para con TaskStop. **Se usa**: se queda, y el `Proximo paso` dice
  su id y que muere al cerrar la sesion de Claude Code. **Viva pero falla**: se reporta con la linea
  que falla. **No se**: se pregunta al usuario. El reporte de Step 7 lleva una linea `Shells:`. No
  relanza nada con nohup ni launchd.
- `bin/test-shells-abiertas.sh`: 22 casos sobre un transcript armado con esas formas.

## [2.63.22] - 2026-10-20
Origen: auditoria de los hilos y el snippet de retomar pedida por el usuario (via `/goalspec:interview`,
d262-d269), sobre las sesiones del 2026-10-10 al 2026-10-20 de este repo y de otros tres proyectos
del usuario (276 sesiones; 127 con 2.62.0 o mas).

### Added
- **Un snippet de retomar pegado que ya quedo viejo se avisa antes de actuar.** Nuevo hook
  UserPromptSubmit `bin/snippet-vigente.sh` (logica en `bin/snippet-vigente.py`). Si el prompt
  empieza por `Retomamos:`, `Proximo paso:` o `p-…:` (la tarjeta del mod pendientes), mira
  `memory/` y le dice al agente, una linea por id: (A) que el `p-…` del paso ya esta cerrado (fecha
  y nota de su fila mensual) o no existe; (B) que sigue abierto pero una ficha mas nueva que la
  citada ya lo retoma (en su `## Como retomar`, en su sello `hilo_paso`, o en la marca `_retomar`
  del pendiente), y cual. Solo avisa: no bloquea y no decide si el trabajo sigue haciendo falta.
  Medido: de 5 pegados que el agente llamo "viejos" en la ventana, 4 lo eran (3 con el paso ya
  cerrado, 1 de un plan de varias noches con una ficha mas nueva); A y B cubren los 4 y no disparan
  en el quinto, que era vigente. En los 4 el agente lo descubrio por su cuenta, leyendo la memoria
  en su primer turno (15-42 s), y en otras sesiones el usuario llego a escribir a mano "revisa si tu
  snippet sigue vigente". Una tercera señal al pegar ("otra sesion viva arranco con el mismo paso")
  no cubria ningun caso que A y B no cubrieran, y no se construyo. Lee ids, fechas y nombres de
  archivo, nunca juzga la prosa (regla 216); 0,02-0,04 s sobre las memorias reales. Prueba:
  `bin/test-snippet-vigente.sh`.
- **Al cerrar, aviso si otra ficha del mismo dia ya deja el mismo `Proximo paso`.** Nuevo chequeo
  `snippet.paso_compartido` en `checkpoint-audit.py`, POR-DISEÑO: `checkpoint-close-guard.sh` lo
  pone en la revision del cierre, que ya bloquea una vez, y no suma un rechazo (decision del usuario,
  d267). Solo compara los `p-…` del campo `Proximo paso` (no la linea de extras ni lo que va tras
  "ver tambien"); un `ninguno` no es un paso. Caso real en otro proyecto, 2026-10-20: dos
  cierres con 23 s de diferencia dejaron el mismo `p-…` como paso. El fixture
  `bin/fixtures/paso-compartido/` tiene dos cierres con esa forma y texto inventado. Prueba:
  `bin/test-paso-compartido.sh` y un caso nuevo en `test-checkpoint-close-guard.sh`.

### Changed
- **El bloque ➕ de Step 8e ya no ofrece el Alta abierto mas reciente cuando no hay vencidos**
  (decision del usuario, d265-d266). Ofrece hasta 2 vencidos, o nada. Sin relacion con la sesion, el
  mismo Alta salia en cada cierre hasta que alguien lo cerraba: uno que era trabajo de otro agente
  salio 14 veces en 10 sesiones de otro proyecto sin que nadie lo tomara. El backlog ya lo
  muestran el sidebar de pendientes y el recall por peticion. Template, README y las dos pruebas
  que esperaban el Alta, al dia.

### Pruebas
- `tools/mutaciones/m_paso_vigente.py`: 9 mutaciones nuevas en `tools/mutation-check.sh` (cada
  detector del aviso al pegar, el chequeo del audit y su corte por dia, el bloque del hook de
  cierre y el respaldo del Alta). Cada una tumba su aserto.

## [2.63.20] - 2026-10-20
Origen: `p-058a36018c`, hallazgo de 2.63.17.

### Fixed
- **Un `error-interno` ya no deja directorios vacios en `memory/`.** `deshacer_evento` borraba el
  fichero que el evento habia creado, pero no el directorio que `ensure_monthly`, `archivar_linea`
  o `apply_learning_add` crearon para el. Medido sobre 2.63.17: un `pendiente.add` con `text` en
  forma de lista, en una memoria sin `pendientes/`, iba a cuarentena y dejaba `memory/pendientes/`
  vacio. Ahora esos tres sitios crean el directorio con `crear_dirs`, que apunta los que no
  existian, y `deshacer_evento` los borra con `os.rmdir` del mas hondo al mas alto. Solo borra los
  que el evento creo y solo si quedaron vacios; nunca un borrado recursivo. Uno que no se puede
  borrar se nombra en el motivo, como un fichero que no se pudo restaurar. Seccion 10 de
  `test-error-interno.sh` y tres mutaciones nuevas (`sin-borrar-dirs`, `sin-apuntar-dirs`,
  `apunta-previos`).

## [2.63.18] - 2026-10-20
Origen: el platforms de main sobre 5d9282c (2.63.16, PR #50) cayo en windows-latest (run
39443101444): las 15 invocaciones reales de `test-checkpoint-close-guard.sh` salian en silencio. El
arnes metia las rutas POSIX de la carpeta temporal y del checkout del runner DENTRO del texto del comando, y MSYS solo
convierte las que van como argumento suelto; el guard, en el Python nativo de Windows, no encontraba
la ficha. En Windows las menciones de 2.63.16 pasaban sin probar nada por la misma razon.

### Fixed
- **`txcmd` convierte con `cygpath -m` las rutas que mete en el comando** cuando hay `cygpath` (Git
  Bash), como haria argv. Solo cambia el arnes; el guard no se toca.

### Added
- Aserto `arnes Git Bash: con las rutas dentro del comando, la invocacion dispara` y la mutacion
  `sin-cygpath` (`tools/mutaciones/m_arnes_cygpath.py`), que quita la conversion. Fuera de Git Bash no
  hay cygpath: la suite imprime su `SKIP` y mutation-check la marca no evaluable ahi.

## [2.63.17] - 2026-10-19
Origen: `p-ac5a4bb888`, el Known de 2.63.7.

### Fixed
- **Una excepcion cualquiera de un evento ya no atasca el compactador.** `validate` deja pasar
  eventos que `apply_event` no sabe aplicar: medido sobre 2.63.7, unas 30 combinaciones de tipo y
  campo (un texto que no es cadena, como `session.add` con `status: 1` o `pendiente.add` con
  `text: 1`; o un sustituto suelto `\ud800`, que utf-8 no codifica) lanzan `TypeError`,
  `AttributeError` o `UnicodeEncodeError`. No eran `Quarantine`: la pasada salia con traceback y
  exit 1, el evento se quedaba en `pending/` y, como se aplica por orden de nombre, ningun evento de
  detras se aplicaba nunca. Si un evento bueno iba delante, se aplicaba pero `guardar_huellas` no
  corria, y la pasada siguiente lo reportaba como escrito fuera del journal (`fuera-de-banda`).
  Ahora ese evento va a `quarantine/` con el motivo `error-interno: <Tipo>: <mensaje>`, y la pasada
  sigue. El prefijo no casa con `RESCATABLE_RE`: el rescate no lo devuelve a `pending/`.
- **Y no deja nada escrito a medias.** Un evento puede fallar despues de escribir: un
  `pendiente.resolve` con `nota`, `sesion` o `estado` en forma de lista quitaba la linea de
  `_pendientes.md` y la archivaba en `_resueltos.md`, y reventaba en la fila mensual (revisor externo,
  ronda 3; antes de este cambio tambien quedaba asi, ademas atascado). Ahora `atomic_write` guarda los
  bytes de cada fichero antes de su primera escritura en el evento y, con un `error-interno`,
  `deshacer_evento` los restaura (o borra el fichero si no existia), devuelve su huella para que la
  pasada siguiente no vea deriva, y anula en `reabiertos.log` lo que el evento anoto. El motivo dice
  `(los indices que toco se restauraron)`, o nombra lo que no se pudo restaurar. Las cuarentenas
  `Quarantine` de siempre no cambian. `atomic_write` borra ademas su temporal si la escritura falla
  (un sustituto suelto dejaba un `<indice>.<pid>.tmp` vacio en `memory/`), y una restauracion que
  falla tampoco deja el suyo.
- `OSError` y `UnicodeDecodeError` siguen como antes, sin cuarentena: son fallos del disco, no del
  evento. Un indice que no se pudo escribir espera al reintento (`escribir_anotado`, casos 27-28 de
  `test-session-amend.sh`). Un `.md` con bytes que no son utf-8 mandaria a cuarentena todos los
  eventos de ese indice; arreglado el fichero, la pasada siguiente aplica.

### Known
- `validate` sigue aceptando esos campos que no son cadena: el evento ya no atasca nada, pero se
  pierde en cuarentena en vez de rechazarse al emitir. Endurecerlo tipo a tipo queda como pendiente.

### Tests
- `test-error-interno.sh` nuevo (60 asertos): text=1 y text con `\ud800` van a cuarentena con su
  motivo y el bueno de detras se aplica; con el bueno delante, la pasada siguiente no reporta
  deriva; un fallo de escritura y un indice que no es utf-8 dejan el evento en `pending/`; un
  resolve con nota, sesion o estado en lista deja los indices byte a byte como estaban; un reopen
  que falla despues de anotar (forzado) no deja la anotacion viva; una restauracion que falla
  (forzada) se nombra en el motivo; y no quedan temporales. Contra 2.63.9 da 16 ok y 44 fallas.
- `tools/mutaciones/m_error_interno.py` (9 mutaciones) y 10 casos en `tools/mutation-check.sh`: sin
  la red; con OSError a cuarentena (cae tambien el caso 27 de `test-session-amend.sh`); con
  UnicodeDecodeError a cuarentena; sin deshacer, sin la foto, sin anular lo anotado, sin devolver la
  huella, sin borrar el temporal de `atomic_write` y sin borrar el de la restauracion.
- `test-fecha-iso.sh` y su caso "compactador sin regex" (2.63.7): sin la regex, el evento con
  `creado` ancho ya no atasca la pasada; va a cuarentena como `error-interno: ValueError` y lo
  escrito se deshace, asi que solo el motivo lo distingue del rechazo por la fecha. Aserto nuevo
  («la cuarentena es por la fecha, no error-interno») y el caso ahora espera ese.

## [2.63.16] - 2026-10-19
Origen: p-1fe14aa592. `checkpoint-close-guard.sh` disparaba la revision del cierre con cualquier
comando que nombrara `print-como-retomar.py` y tomaba como ficha la palabra siguiente. 2.63.3
(p-bea9639b92) ya exigia que esa palabra fuera un `sessions/*.md`; quedaba la otra mitad. Medido en
esta sesion: `git diff HEAD~1 -- plugins/3-tier-memory/bin/print-como-retomar.py
memory/sessions/<ficha>.md`, de solo lectura, bloqueo el turno con "falta 4 problema(s)", y el
mismo defecto bloqueo un turno real de la sesion que lo arreglaba.

### Fixed
- **El guard dispara con la invocacion de `print-como-retomar.py`, no con una mencion** (`invocaciones_retomar`).
  Cuenta cuando el script abre un segmento de shell (tras el inicio, `;`, `&&`, `||`, `|`, `&`, `(`,
  `$(`, una comilla invertida o un salto de linea) y delante de el, dentro del segmento, solo hay
  asignaciones `VAR=…`, palabras de shell (`do`, `then`, `if`…), lanzadores (`env`, `sudo`, `xargs`,
  `nice`, `timeout`, `nohup`, `uv run`), python/python3, opciones (`-x`, `--y=z`) y el valor que sigue
  a una opcion (`-u nobody`, `-W ignore`), o la duracion de `timeout`. No hay listas de opciones por
  programa: en tres rondas el adversario externo encontro una opcion con valor que faltaba en ellas.
  Un programa cualquiera delante (`git diff`, `grep`, `sed -i`, `cat`, `sudo cat`) es una mencion y
  ya no dispara; tampoco un `echo "python3 …"` ni el texto de un `--text`. Lo usan los dos sitios que
  antes buscaban la mencion: el disparo del turno y las fichas impresas que cuentan para el cambio de
  estado. Un comando que shlex no puede partir vuelve a la busqueda por mencion. Una invocacion dentro
  de `ssh host '…'` ya no dispara: corre en otra maquina, y su ficha no existe aqui. `"$SF"`
  (p-e1799cd04c) sigue igual. Limite: `bash -c '…'`, `eval` y `py -3` quedan fuera.
  Limite en el otro sentido (adversario externo, ronda 12): como vale cualquier palabra tras una
  opcion, unas pocas formas raras cuentan sin correr el script (`python3 -c 'pass' <script> <ficha>`,
  `python3 --help <script> <ficha>`, `xargs -n1 echo <script> <ficha>`). El error va hacia avisar de
  mas, como antes con cualquier mencion, y no aparecio ninguna en los transcripts locales.

### Added
- Casos en `test-checkpoint-close-guard.sh`: siete menciones con una ficha real detras, en silencio
  (con el guard de 2.63.4 caen seis; el `cat … | grep …` ya pasaba), y quince invocaciones
  reales que siguen disparando (`python3 "<ruta>"`, `cd … && python3 … | head`, `python3 -I "$JBIN/…"`,
  el script directo, `OUT=$(python3 …)`, `for …; do python3 …; done`, `uv run --python 3.12`,
  `uv run --from foo`, `env -i`, `xargs -n1`, `timeout 30`, `timeout -k 5 30`, `sudo -E -u nobody`,
  `sudo --user nobody`, `python3 -W ignore`).
- Mutaciones `mencion-cuenta`, `python-no-cuenta` y `opcion-sin-valor`
  (`tools/mutaciones/m_invocacion_retomar.py`).
- La mutacion `ficha-cualquiera` de 2.63.3 apunta a un caso nuevo: una invocacion real sobre un `.py`
  con un `break` en la sesion, en silencio. El caso del `sed` de 2.63.3 ya no pasa por el filtro
  `sessions/*.md` (el `sed` no es una invocacion), y la mutacion sobrevivia en mutation-check.
- Medido sobre los comandos de Bash de los transcripts locales que nombran el script (2026-10-19, la
  ultima vez 1.593): ninguno que antes no contaba cuenta ahora, y los que dejan de contar (186 en la
  ultima medicion) son menciones (prosa de commits, listas de un `for`, `git`, `grep`, `wc`, `scp`,
  codigo Python que busca el nombre, el `--text` de un `journal-emit.py`) e invocaciones remotas por
  `ssh`. Una invocacion sin argumento no cuenta: el script exige la ficha, y asi el nombre entre
  comillas invertidas en la prosa de un commit no abre un segmento falso.

## [2.63.15] - 2026-10-19
Origen: desde 2.63.0 el arranque ya no avisa de errores de estructura de `_pendientes.md`, y quedo
por ver si los otros dos lectores descartan items sin decirlo (`p-c87fde0912`). Medido el
2026-10-18 en los 39 `_pendientes.md` locales, sin escribir en ellos: `build-recall-index.py` indexa
2987 de 2987 lineas `- [ ]` (preambulo, secciones fuera de Alta/Media/Baja y encabezados repetidos
entran todos) y no cambia. El panel del mod `pendientes` veia 1592: los 1395 que faltaban son lineas
sin `_id`, y en 18 proyectos decia `0 abiertos` sin mas. Este bump no cambia nada de 3-tier-memory;
acompana al mod para que la version publicada avance con el arbol.

### Fixed
- **Mod `pendientes` 0.2.4: el panel dice cuantos pendientes no puede mostrar.** `pendientes-ahora.py`
  anade `resumen.sin_id` (lineas `- [ ]` que `pendientes_afines.pendientes()` no devuelve, contadas
  aparte sin tocar la libreria). El panel lo pinta en una fila propia (`● N sin id: /enrich-3t (no
  salen aquí)`) y la tarjeta sobre el prompt como `● N sin id`; la tarjeta sale aunque no haya nada
  mas que mostrar, para que un proyecto donde ningun pendiente tiene id tambien lo vea.
- Pruebas: 3 comprobaciones en `tests/test_pendientes_ahora.py` (2 rojas antes del cambio) y 3 casos
  en `tests/pane.test.tsx` (los 2 de sin id rojos con el `register.tsx` anterior).

### Known
- Una linea `- [ ]` dentro de un bloque de codigo cuenta en `sin_id` (0 casos en los datos medidos).
- `/enrich-3t` no da id a un sub-item indentado: en un proyecto del usuario quedan 2, y el aviso sigue ahi.
- Dar id a los 1395 de los otros proyectos no se hizo: son datos fuera de este repositorio
  (`p-cddd176cd7`).

## [2.63.14] - 2026-10-19
Origen: p-984862c40d. `caso()` de `tools/mutation-check.sh` daba un caso por "no evaluable aqui" con
cualquier linea SKIP del aserto, aunque la misma suite lo tumbara con FALLA: una mutacion que si cae no se
contaba. `caso_tools()` ya lo arreglo en 2.63.6.

### Fixed
- **En `caso()`, un FALLA del aserto gana a un SKIP**, como en `caso_tools()`. La forma del SKIP de `caso()`
  no cambia (sin distinguir mayusculas y en cualquier parte de la linea): las suites de `bin/` lo imprimen
  asi y Git Bash depende de eso.

### Added
- `tools/test-mutation-filtro.sh` (10 asertos, entra en `tools/run-tests.sh`): saca `caso()` y
  `caso_tools()` del `mutation-check.sh` real y los corre contra suites falsas. SKIP solo no se evalua,
  SKIP y FALLA cae, FALLA solo cae, ni uno ni otro es vacuo, y un "skip" en minusculas no cuenta en
  `caso_tools`. Escrita antes del arreglo y medida en rojo: 1 falla, la de SKIP y FALLA en `caso()`.
- `mutation-check.sh`: 2 mutaciones nuevas (`skip-tapa-falla-caso`, `skip-tapa-falla-tools`); la de
  `caso_tools` cubre el arreglo de 2.63.6, que no tenia mutacion.

## [2.63.12] - 2026-10-19
Origen: `p-e376b39ea2`. El aserto «supervisor nombrado como `nombre [ref]`» de
`test-checkpoint-close-guard.sh` daba resultados distintos de una corrida a otra en el CI de ubuntu
con `MUT_JOBS=4`, y tumbaba mutation-check del PR #43 por una prueba que ese PR no toca.

### Fixed
- **`test-checkpoint-close-guard.sh` ya no comparte archivos entre corridas a la vez.** Dos llamadas
  al hook (el bloque del supervisor de lookout y el caso de la ficha con `session_id: sesion-actual`)
  pasaban `cwd=/tmp` con un `session_id` fijo. El hook escribe su aviso en
  `<cwd>/.3t-revision-cierre-<session_id>.md`, asi que las corridas paralelas de mutation-check
  escribian y leian el mismo archivo de aviso en la carpeta temporal compartida, y un aserto podia leer el aviso
  de otra corrida. Ahora cada llamada usa una carpeta propia dentro del `mktemp -d` de la corrida. El
  hook no cambia.

### Tests
- Medido en macOS con 4 corridas a la vez del test: sobre origin/main (db1644e), 2 de 4 corridas con
  fallos (3 asertos del bloque del supervisor); con el arreglo, 8 de 8 corridas limpias (251 de 251);
  con una copia que vuelve a `cwd=/tmp`, 2 de 4 con fallos. No hay mutacion nueva en mutation-check:
  el fallo depende del orden de las corridas, asi que una mutacion asi no caeria siempre.

## [2.63.9] - 2026-10-19
Origen: `p-c0e7c422cb`, la nota del revisor de 2.63.4. La excepcion del usuario de `snippet.marco`
solo miraba la palabra justo detras de `de`/`del`, asi que un articulo entre medias escondia al
tercero.

### Fixed
- **Un tercero escrito con articulo vuelve a avisar en `snippet.marco`.** `decidir con el usuario
  de la otra empresa`, `de los clientes` o `de las otras areas` daban 0 avisos desde 2.63.4 (antes de
  2.63.4 daban 1). Ahora se admite un articulo (`la`, `el`, `los`, `las`) entre `de`/`del` y
  cliente, proveedor, tercero u otr(o/a). `de la tienda`, `del equipo` y `finalmente` siguen sin
  aviso. Es formato, no juicio: `de la otra vez` tambien avisa, y el aviso no bloquea.

### Tests
- `test-ninguno-bloqueo.sh`: aserto nuevo (tres terceros con articulo dan 1; la tienda, el equipo y
  finalmente dan 0). Contra 2.63.4 da `0 0 0 0 0 0`.
- `tools/mutation-check.sh`: mutacion `articulo-tercero` (quita el articulo opcional) tumba ese
  aserto; las cuatro mutaciones del marco que ya habia llevan la cadena nueva.

## [2.63.7] - 2026-10-19
Origen: p-0ccd79fe36 (decisiones d182 y d183 del usuario). Con el python3 de macOS (3.9.6),
`test-marcar-retomar.sh` salia con rc=2 en el caso 9b: `marcar-retomar.py --hoy 20261016` respondia
`uso: --hoy no es una fecha`. 2.62.8 normalizaba `--hoy` con `date.fromisoformat`, que solo acepta
`20261016` y `2026-W42-5` desde Python 3.11. Medido sobre f7444ab con 3.9.6: 58 de las 59 suites de
`bin/` salian con rc=0, y esa suite cortaba en 9b, asi que sus casos de despues no corrian.

**El alcance crecio** (decision del supervisor de lookout, reversible y de la misma causa): al revisar
los usos de `fromisoformat` salio el problema al reves, con Python 3.11 o mas (el CI y casi todos).
`journal-emit` validaba `--creado` y `--revisar` con `fromisoformat`, asi que aceptaba
`pendiente.add --creado 20261016`. El compactador escribia la linea de `_pendientes.md`, reventaba al
crear la fila mensual (`ValueError` en `ensure_monthly`) y el evento se quedaba en `pending/`. Cada
compactacion siguiente reventaba igual y ningun evento nuevo se aplicaba: la memoria se atascaba.
Con `--revisar 2026W425` no reventaba, pero escribia `_revisar: 2026W425_`, que nadie lee bien.
Medido en una memoria temporal con 3.14.3; ninguna memoria real de esta maquina tiene esas formas.

### Fixed
- **`marcar-retomar.py` normaliza `--hoy` con su propio parser**, igual en cualquier Python 3:
  `2026-10-16`, `20261016` y `2026-W42-5` (o `2026W425`) dan `2026-10-16`. Con guiones a medias
  (`2026-1016`, `2026-W425`) o una fecha imposible, sale con error de uso y no marca nada. Es lo que
  hace `fromisoformat` de 3.11+ con esas formas, pero sin depender de la version.
- **El emisor y el compactador exigen AAAA-MM-DD en todas las fechas de eventos**, en cualquier
  Python: `fecha_real` de `journal-emit.py` y el nuevo `fecha_iso` de `journal-compact.py` (en
  `validate`: `fecha` del marcador, `creado` y `revisar` de `pendiente.add`, `fecha` de
  `pendiente.update`, `revisar` de `pendiente.window` y `creado_nuevo` de `pendiente.adopt`) pasan
  primero una regex con `fullmatch`. Un evento con fecha ancha que ya este en `pending/` va a
  cuarentena y la pasada sigue con los demas; la linea mala no llega a `_pendientes.md`.
- **El compactador valida la `fecha` del marcador de todo evento**, no solo la de `learning.add` y
  `learning.retire`. La de `pendiente.resolve`, `expire`, `reopen`, `window` y `retomar` no la miraba
  nadie, en ningun Python: un resolve con `fecha` 20261016 escrito a mano llegaba a la celda Resuelto
  de la fila mensual y a `_resuelto: 20261016_`, una marca que `MARCA_RESUELTO_RE` no quita al reabrir.
  Lo encontro el revisor independiente; ya pasaba antes de este cambio.
- Dos comentarios daban la forma ancha por valida sin decir que es solo desde 3.11
  (`journal-emit.py`, `pendiente.retomar`; `journal-compact.py`, `validate` de `pendiente.retomar`). Su
  codigo ya validaba con regex y no cambia.

### Changed
- `test-marcar-retomar.sh`, caso 9b: las tres formas, cada una con su codigo de salida (antes un rc=2
  abortaba la suite con `set -e`), y cinco fechas que salen con error de uso sin marcar nada.
  Con 3.9 y el codigo de 2.63.2 caen 4 asertos; con 3.9 y con 3.14 sobre HEAD, 65/0. Tres casos nuevos
  en `tools/mutation-check.sh` (`m_marcar_retomar.py`), que caen con 3.9 y con 3.14.
- `test-fecha-iso.sh` nuevo: el emisor rechaza `20261016`, `2026-W42-5`, `2026W425` y `2026-10-16x`
  en `pendiente.add --creado`/`--revisar` y `pendiente.window --revisar`, con su control; y un evento
  con `creado` o `revisar` ancho escrito a mano en `pending/` va a cuarentena sin traceback, el evento
  bueno de detras se aplica y la pasada siguiente tampoco revienta; y un `resolve`, `expire`,
  `reopen`, `update`, `window` o `retomar` con la `fecha` del marcador ancha va a cuarentena sin dejar
  esa fecha en la memoria. 53 asertos; con el codigo de 2.63.2 fallan 27 con 3.14 y 7 con 3.9. Tres
  casos nuevos en `tools/mutation-check.sh` (`m_fecha_iso.py`): los dos de la regex discriminan con
  3.11+ y el de la fecha del marcador tambien con 3.9.

### Known
- El compactador sigue parando ante una excepcion que no sea de validacion (no `Quarantine`): este
  cambio cierra la de las fechas, no todas las posibles.
- Volver a `date.fromisoformat` no lo ve un CI con Python 3.11 o mas, que acepta las tres formas: solo
  una corrida con 3.9 lo atrapa. El CI usa el `python3` de cada runner.

## [2.63.6] - 2026-10-18
Origen: p-7c1fa85c1e. Un candado de `tools/run-tests.sh` cuya corrida murio (kill -9) y cuyo pid
reuso otro proceso vivo hacia esperar sin fin a la corrida siguiente: `kill -0` decia vivo.

### Fixed
- **El candado guarda la hora de arranque de su dueno** (`$CANDADO/arranque`, escrita antes que el
  pid). En Linux es el campo 22 de `/proc/<pid>/stat`, tics desde el arranque de la maquina; en
  macOS, `ps -o lstart=` con `TZ=UTC0` y `LC_ALL=C`. Asi sale igual para quien
  la escribe y para quien la lee: con `lstart` en hora local, un lector con otro TZ veia otra hora y
  robaba un candado vivo, dos suites a la vez (adversario, ronda 1). Si el pid del candado vive con
  otra hora, no es el dueno: el
  candado se quita con aviso ("otro proceso reuso su pid"), bajo el sub-candado y releyendo el pid y
  la hora. Sin hora guardada (un candado de 2.63.1 o anterior) o sin poder leer la de ahora, se
  espera como antes. `run-tests.sh --hora-candado <pid>` imprime la hora con la misma funcion.

### Added
- `test-run-tests.sh`: 8 asertos (88 → 96), y uno mas solo en Git Bash: ahi la hora sale vacia (si
  alguien quita la guarda de Linux, el CI de Windows cae). Los del pid reusado se escribieron antes del arreglo y
  se midieron en rojo (2 fallas: la corrida agotaba el tope esperando al pid reusado). Un pid vivo
  con otra hora se quita y la suite corre; con su misma hora espera; un lector con otro TZ que el
  dueno espera; un candado sin hora espera; la corrida que toma el candado guarda su hora. Donde
  run-tests no sabe leer la hora, los de la hora dicen "sin probar aqui"; en Linux, donde la hora
  sale de /proc, el del TZ lo dice con una linea `SKIP` que mutation-check lee.
- `mutation-check.sh`: `caso_tools` lee la linea `SKIP ... <aserto>` como `caso` (en mayusculas y al
  inicio de la linea). Faltaba: en ubuntu la mutacion del TZ habria salido como aserto vacuo y el CI
  en rojo (adversario, ronda 2). Si el aserto cayo (FALLA con su texto), cuenta como caido aunque
  haya SKIP: un SKIP no tapa un fallo real (adversario externo, ronda 3).
- `mutation-check.sh`: 5 mutaciones nuevas en `m_run_tests.py`. Las mutaciones del candado
  (`m_run_tests.py` y `m_mutation_check.py`) pasaron por la prueba nueva con un candado de runner
  tomado y un vigilante de procesos: todas caen. La relectura de "vivo y con su hora" bajo el
  sub-candado no tiene una mutacion que la haga caer: la carrera que cubre no se reproduce a voluntad.

### Known
- En macOS `lstart` tiene resolucion de un segundo: un pid reusado en el mismo segundo de su arranque
  da la misma hora y se espera, como antes del arreglo.
- Git Bash no compara la hora: su `/proc/<pid>/stat` resta la hora de arranque de Windows a la de
  creacion del proceso, y las dos se mueven si alguien cambia el reloj (msys2 `process.cc`; adversario,
  ronda 2), y su `ps` no tiene `-o`. La hora sale vacia y un pid reusado sigue esperando, como antes.
- El camino de Linux (/proc) lo mide solo el CI de ubuntu; en macOS no hay /proc. Medido en el run
  39211792674 (platforms sobre 9fe4f4f): ubuntu 96/96, macOS 96/96, Windows 84/84 (salta los 12 de
  chmod, pid ajeno y la hora).

## [2.63.4] - 2026-10-17
Origen: `p-c501ad10c6`, abierto al cerrar 2.62.11. La excepcion del usuario de `snippet.marco` trataba
como tercero a cualquier `usuario` seguido de `de`/`del` o de una palabra que empieza por `final`.

### Fixed
- **Un complemento del usuario ya no lo vuelve tercero en `snippet.marco`.** `decidir con el usuario
  de la tienda`, `decidir con el usuario del equipo` y `decidir con el usuario finalmente` daban el
  aviso de espera ajena, que pide bloquear el pendiente: lo que 2.62.11 prohibe para una decision del
  usuario. Ahora `de`/`del` solo avisa seguido de cliente, proveedor, tercero u otr(o/a), y `final`
  solo como palabra entera. `usuario externo`, `usuario final`, `usuario-final`, `usuario del cliente`
  y `proveedor externo` siguen avisando. Es formato, no juicio: un tercero escrito de otra forma
  (`usuario de soporte`) no avisa.

### Tests
- `test-ninguno-bloqueo.sh`: dos asertos nuevos (los tres complementos dan 0; `de otra empresa`,
  `del proveedor`, `de cliente` dan 1). Contra 2.62.11 cae el primero.
- `tools/mutation-check.sh`: mutacion `usuario-complemento-tercero` (vuelve a la excepcion de
  2.62.11) tumba ese aserto.

## [2.63.3] - 2026-10-17
Origen: la sesion 4237bac9 de este repo (ficha `2026-10-16-hilo-un-salto-snippet-ajeno`), antes de
cualquier /checkpoint-3t y sin ficha propia, recibio dos veces el aviso `bugs.veredicto_break`: nombrar
en `## Bugs fixed` el hallazgo del adversario. Medido pasando su transcript por el guard: lo disparo
un `sed -i '' … plugins/3-tier-memory/bin/print-como-retomar.py plugins/3-tier-memory/bin/pendientes_afines.py`.
El guard tomo `pendientes_afines.py` como ficha y le corrio `checkpoint-audit.py` con el `break` de la
sesion.

### Fixed
- **`checkpoint-close-guard.sh` solo toma como ficha un argumento `sessions/*.md` de
  `print-como-retomar.py`** (p-bea9639b92). Un comando que edita o lee el fuente del script y nombra
  otro archivo despues ya no le pide al agente nombrar el veredicto del adversario en un archivo que
  no es una ficha. Es una mitad del arreglo de p-1fe14aa592, que sigue abierto con la otra: disparar
  solo con la invocacion real del script, no con cualquier mencion. Una ruta con variables (`"$SF"`,
  p-e1799cd04c) sigue igual.
  El filtro es `sessions/*.md` (`FICHA_RE`), no `memory/sessions/*.md` (`SESION_RE`): con este
  ultimo caen 24 asertos existentes cuya memoria de prueba no vive en `memory/`. Acepta tambien `\`,
  porque en Windows `resolver()` (normpath) deja la ruta con barras invertidas.

### Added
- Caso en `test-checkpoint-close-guard.sh` con la forma real del `sed` y un `break` en la sesion:
  silencio en la vuelta normal y en la reentrante (cae 2 de 2 con el guard de 2.62.11).
- Mutacion `ficha-cualquiera` (`tools/mutaciones/m_ficha_sesion.py`): quita el filtro y el caso cae.

## [2.63.2] - 2026-10-17
Origen: p-7ae84c8ef2 (decision d133 del usuario, opcion A). 2.62.10 cerro `--nota`, pero
`journal-emit` seguia aceptando con rc=0 cualquier otro flag que el tipo no lee: medido con el
emisor de 2.62.10, 926 combinaciones tipo x flag salian 0 sin cambiar el evento
(`memory/research/flags-sin-lector-journal-emit.md`). Un solo argparse con 55 flags para 19 tipos;
cada rama leia los suyos y nadie miraba el resto.

### Changed
- **`journal-emit` rechaza todo flag que su tipo no lee**: sale con error, nombra los flags que
  sobran y lista los que el tipo lee, y no escribe evento. La tabla es `FLAGS_DE` (un conjunto por
  tipo, mas `--type`, `--memory-dir` y `--session`, que valen en todos). Cuenta haberlo pasado, no
  su valor (`--x ""` tambien se rechaza), y se detecta con el propio parser, asi que tambien la
  forma abreviada (`--motiv`) y `--flag=valor`. Un flag nuevo del parser que no este en ninguna
  fila sale con error en todos los tipos.
- El rechazo de `--nota` de 2.62.10 pasa a ser este y se elimina la tupla `NOTA_LECTORES`; su mensaje sigue
  diciendo donde va la nota. `pendiente.update` conserva el suyo de 2.62.4 y `learning.add` sin
  `--supersedes` el suyo de 2.62.10.
- `test-flags-sin-lector.sh` nuevo: saca los tipos y los flags del `--help` del emisor y, con su
  propia tabla de lo que lee cada tipo (separada de `FLAGS_DE` a proposito), prueba cada tipo x
  flag de fuera (error, lo nombra, ningun evento) y cada flag de dentro (pasa y deja su evento, con
  los compañeros que su rama pide; los dos que su propia rama rechaza, con su mensaje),
  mas la forma abreviada, `--flag=valor` y el valor vacio. 1033 asertos; 931 fallan contra
  2.62.10. Ocho casos nuevos en `tools/mutation-check.sh` (`m_flags_sin_lector.py`), y los tres de
  `m_nota_sin_lector.py` que apuntaban a `NOTA_LECTORES` apuntan ahora al rechazo generico.
- Llamadores del repo fuera de las pruebas (plantillas, commands, `bin/`, hooks): ninguno pasa un
  flag que su tipo no lee, incluidos los que arman la llamada en Python con el tipo fijo
  (`expire-pendientes.py`, `marcar-retomar.py`, `learnings-migracion.py`) y los comandos que
  imprimen `checkpoint-audit.py` y `repair-dualwrite.py`. Las pruebas negativas que pasan flags de
  mas a proposito esperan el rechazo.

### Known
- Siguen igual tres lecturas condicionales: `pendiente.adopt --todas` ignora `--line`, `--id` y
  `--text-prefix`; `session.amend` ignora `--fecha-vieja` sin `--date` y `--sesion-vieja` sin
  `--alias`. El flag es del tipo; solo sobra en esa combinacion.

## [2.63.1] - 2026-10-17
Origen: p-4be2b6ea23. `tools/mutation-check.sh` lanzado solo es tan pesado como la suite completa y
no tomaba el candado de 2.62.7: dos a la vez, o uno junto a un `run-tests.sh`, cargaban la maquina
igual que dos suites.

### Added
- **`tools/mutation-check.sh` lanzado solo toma el mismo candado que `tools/run-tests.sh`.** Se
  relanza dentro de `run-tests.sh --con-candado <comando...>`, un modo nuevo que toma el candado,
  corre el comando y sale con su rc. Quien tiene el candado exporta `RUN_TESTS_CANDADO_DUENO` con su
  pid. mutation-check no lo pide si ese pid es el del candado y es un antecesor suyo (sube por los
  ppid: `/proc/<pid>/ppid` en Git Bash, `ps -o ppid=` en macOS y Linux): dentro de una corrida
  completa, o en sus tandas de `MUT_JOBS`, se esperaria a si mismo. La variable sola no basta: una
  heredada que no casa con el candado (las copias de `test-run-tests.sh` corren con su propio candado
  dentro del runner real) no lo salta; la de una corrida muerta con su candado abandonado tampoco, ni
  un candado con el pid de un proceso vivo ajeno y ese pid en la variable (adversario externo,
  rondas 1 y 2). Un pid 0 o no numerico no vale. Relanzado una vez y sin ver aun el candado, sale con rc 2 en vez de
  relanzarse otra vez: con la mutacion `sin-candado` de run-tests eso era una cadena sin fin de
  procesos (1752 en 25 s; adversario). `--con-candado` imprime los avisos de restos viejos de
  tmp-propio antes del comando: el mutation-check de dentro va anidado y ya no los juntaba.
- `test-run-tests.sh`: 18 asertos (70 → 88) con una copia de mutation-check cortada tras su candado
  y un cuerpo que anota en el registro: tres mutation-check sueltos y una corrida completa lanzados a
  la vez corren uno tras otro y los tres corren su cuerpo; dentro de una corrida completa
  mutation-check sale ok sin esperarse; un `RUN_TESTS_CANDADO_DUENO` que no casa espera; uno de un
  pid muerto no vale; uno falsificado con un pid vivo ajeno espera; un relanzado que no ve el
  candado sale con rc 2; la marca de corte existe.
  `RUN_TESTS_CANDADO_TOPE` (solo pruebas) pone tope a la espera: una copia rota que espera a la
  corrida que la lanzo no muere con kill, porque bash espera a su hijo antes de correr el trap
  (medido: 29 s de un `sleep 30`).
- `mutation-check.sh`: 7 mutaciones nuevas (`m_mutation_check.py` y `sin-con-candado`);
  `caso_tools` acepta la variable que apunta a la copia (7o argumento). Medido con el mutation-check
  real lanzado solo, que tomo el candado real: 299 de 299 discriminan, 46 procesos como maximo. Tras
  el merge con 2.63.0, `run-tests.sh` completo bajo el candado (espero a otra corrida y luego lo
  tomo): VERDE CON SALTOS, 66 sin fallos; solo sin correr oraculo-rewrite-rule (sin markdown-it-py
  en esta maquina; tampoco corre en main sin el). mutation-check dentro, 311 de 311.

### Known
- Sigue abierto p-7c1fa85c1e: un candado cuyo pid lo reusa otro proceso vivo hace esperar sin fin.
- Un candado escrito a mano con el pid de un ANTECESOR de mutation-check (la shell que lo lanza) y ese
  mismo pid en `RUN_TESTS_CANDADO_DUENO` lo salta (adversario externo, ronda 3). Se queda asi
  (el usuario, d119): quien escribe a mano el candado y la variable, con su mismo usuario, tambien puede
  borrar el candado, y una ficha o una comprobacion del comando se falsifican igual. Por accidente
  no pasa: la variable solo la exporta run-tests, y el pid de un antecesor solo acaba en el candado
  si un pid se reusa (p-7c1fa85c1e).

## [2.63.0] - 2026-10-16
Origen: el usuario noto que la lista de pendientes que veia al abrir cada sesion no le servia, y pidio
medir si al agente si. Se midio sobre las 40 sesiones mas recientes de 7 proyectos con el bloque en
contexto, leyendo cada sesion entera: el agente uso un item de su lista en 1 de 40 (en 383cd006
reconocio a media sesion el pendiente ALTA del arnes de mutacion, sin haberlo visto en otra parte, y
lo llevo al checkpoint, donde se cerro). De 46 pendientes cerrados en esas sesiones con el id escrito
en el comando, ese fue el unico que salio de la lista (no cuenta `p-0123456789`, un id de prueba). La lista costaba de media ~3.6 KB y 29 lineas por sesion. Una primera medicion
que solo miraba los 3 primeros turnos dio 0/40 y 43 cerrados; el adversario externo la rompio.
Decisiones del usuario via el supervisor (d70-d72, d104, d107: seguir con 1 de 40).

### Changed
- **SessionStart ya no imprime pendientes, por ningun canal.** Se van la lista del agente
  (`PENDIENTES ABIERTOS (N)`, ALTA y sin clasificar, hasta 25, con `⚠ posible stale`) y el resumen
  de la persona (`MEMORIA 3T — N pendientes abiertos`, ALTA viejos, los mas antiguos, `/triage-3t`),
  junto con el parser de `_pendientes.md` que los alimentaba. Los pendientes siguen llegando por
  donde si se usan: `recall.sh` (UserPromptSubmit) los cruza contra cada peticion, el sidebar de
  pendientes, y el Como retomar y los recordatorios del cierre del checkpoint.
- **La persona ve solo lo que le toca correr.** `systemMessage` sale solo si hay algo: consolidar,
  migrar learnings, backfill, comandos desincronizados, cuarentena del journal, secretos, deriva de
  indices. Sin nada de eso no hay mensaje.
- **`BACKFILL PENDIENTE` llega tambien a la persona** (antes solo al agente), como CONSOLIDAR y
  MIGRAR: correr `/backfill-3t` lo decide ella.
- **`MIGRADO` ya no rompe el JSON del arranque** (fallo previo, de 2.62.6 o antes): `$old_cmd→`
  hacia que bash tomara el primer byte de la flecha como parte del nombre de la variable y dejaba
  UTF-8 invalido en la salida; el JSON no parseaba y el hook caia a texto plano. Ahora `${old_cmd}→`.
- **Los cambios de comandos llegan tambien a la persona:** `INSTALADO`, `ACTUALIZADO` y `MIGRADO`
  (comandos `-3t` instalados, actualizados o renombrados por el arranque) tienen su linea en
  `systemMessage`. Es el "update" que el usuario pidio ver al abrir sesion.
- **El aviso `HOOK DUPLICADO` pasa a `HOOK DE PENDIENTES`.** Un hook propio del proyecto que vuelca
  `_pendientes.md` ya no duplica nada del plugin. El aviso da su tamano y la medicion, y dice que
  `/migrate` ofrece quitarlo sin borrarlo por defecto.
- **`/migrate` 2e:** el volcado se rotula `[PENDIENTES]` (antes `[PARTIAL]`, "solapado con el
  plugin") y ya no se mide con la linea `PENDIENTES ABIERTOS`, que no existe. Opcion 1 (por defecto):
  quitar solo lo `[DUPLICATE]` y conservar el volcado; opcion 2: quitar tambien el volcado; opcion 3:
  borrar el script, solo si nada es `[CUSTOM]`.
- README: "Two readers, two channels" y la linea de Hooks describen el arranque nuevo; las senales
  de pendientes de mas de 30 dias quedan en `/status-3t` y `/audit-3t`.
- Learning 3tier-memory-system#43 (y la linea 20 del Quick Reference), "Inyecta contenido, no
  contadores" de v2.7.0, reescrita con la medicion por `learning.update`. Las reglas #45 (`_creado:`
  "habilita ordenar en SessionStart"), #46 ("SessionStart sigue inyectando pendientes"), #51
  (`⚠ posible stale` en SessionStart) y #220 ("ese backlog lo reporta el hook de inicio") se
  reescriben; #91 (el orden del bloque de pendientes) se retira como obsoleta. La linea del formato
  en `commands/setup-memory.md`, "Hooks not firing" del README y la cabecera de `session-start.sh`
  dejan de decir que el arranque usa los pendientes.
- `templates/checkpoint-3t-step8.md`: las tres razones de "no repitas el backlog Alta en el cierre"
  decian que ya lo reporta el hook de inicio de sesion; ahora nombran el sidebar y el recall. La
  regla de no repetirlo no cambia.

### Tests
- `test-session-start-json.sh`: sin avisos no hay `systemMessage`; ningun texto de pendiente en
  ningun canal (tampoco en el respaldo de texto plano); con cuarentena, `systemMessage` lleva el
  aviso y ningun pendiente; `BACKFILL PENDIENTE: 2` en los dos canales con un HOME falso. Se fue el
  caso 9 (sentinela en el texto de un pendiente): ya no llega texto de pendientes a ningun canal.
  Caso 0 nuevo: el primer arranque avisa a la persona de los comandos instalados, y uno local
  distinto del plugin se avisa como actualizado. Contra el session-start.sh de 2.62.6: 10 asertos
  rojos.
- `test-parser.sh`: salen los 8 casos del parser que se fue; el detector comprueba el marcador
  nuevo y un caso nuevo (el aviso no dice "duplic", da el tamano, la medicion y que /migrate no
  borra por defecto). Contra 2.62.6: 11 rojos.
- `test-migrate-volcado-pendientes.sh` (nuevo): el texto de la seccion 2e que lee el modelo. Contra
  el migrate.md de 2.62.6: 8 de 8 rojos.
- `test-memory-home.sh`: la senal de que el arranque en un worktree lee la memoria del principal
  pasa de un pendiente a `REGLAS CRITICAS: 1` de su `_learnings.md` (no es una prueba nueva: pasa
  tambien con 2.62.6, que ya imprimia esa linea).
- A mano: `recall.sh` con una peticion parecida a un pendiente ALTA lo sigue mostrando
  (`[pendiente] Migrar el arnes de mutacion…`).

### Known
- El aviso del hook propio y `/migrate` citan la medicion de la lista del plugin (ALTA y sin
  clasificar, cortada a ~120 caracteres). Un volcado que imprime cada item entero no se midio; por
  eso quitarlo es opcion explicita y no la de por defecto.
- Ya nada comprueba la estructura de `_pendientes.md` al arrancar (el aviso `ESTRUCTURA` iba con el
  parser). `build-recall-index.py` y el sidebar tienen sus propios parsers; no se revisaron aqui.

## [2.62.11] - 2026-10-16
Origen: un cierre real de un proyecto del usuario (2026-10-16, ficha `2026-10-16-canal-agentes-entre-maquinas`).
El pendiente de la Fase 0 de un plan (`p-341fdf5e59`) nacio con `--bloqueado-por "decisiones del
usuario"`. El bloqueo lo saco de `Proximo paso`, el snippet salio `Ninguno` y las decisiones
quedaron escondidas. El usuario: "si no me muestras las decisiones pendientes o un snippet para
revisarlas en la siguiente sesion, ¿como se supone que las tome?". La regla de Step 3b ponia "una
decision de otra persona" como bloqueo valido, y el aviso `snippet.marco` de 2.60.0 marcaba
`decidir con <alguien>` como espera ajena y pedia bloquear el pendiente.

### Fixed
- **Una decision del usuario ya no es un bloqueo.** Step 3a, Step 3b (`--bloqueado-por`), Step 8 (la
  escalera, el caso 5 y el punto 5 del marco del paso, que mandaba bloquear una espera del usuario), la
  recomendacion de Step 3b (ya no sugiere descartar una decision que el usuario toma con el agente), la
  cabecera de uso de `journal-emit.py` y su `--help` de `--bloqueado-por` lo dicen: el usuario la toma en la sesion siguiente, con el
  agente al lado, y el snippet la pone delante con `Proximo paso: decidir con el usuario <que> (p-…)`.
  El caso 5 (`Ninguno`) no aplica mientras quede una decision del usuario abierta.
- **`decidir con el usuario` ya no es senal de `snippet.marco`.** Es la forma que Step 8 pide para el
  paso arreglado, y el aviso le pedia al agente que lo bloqueara. `decidir con <otro>` (un nombre, un
  proveedor) sigue avisando, porque puede ser un tercero, igual que un `usuario` con apellido
  (`usuario externo`, `usuario final`, `usuario-final`, `usuario del cliente`). El aviso ahora dice
  que una decision del usuario no es espera.

### Added
- **`checkpoint-audit.py` `snippet.ninguno_bloqueo`** (POR-DISEÑO, fichas desde 2026-10-16): el
  snippet dice `ninguno` y `## Pendientes` de la ficha lista un pendiente `_bloqueado`, sea cual sea
  su `_origen` (el del caso real nacio en un research). `checkpoint-close-guard.sh` lo pone en la
  revision del cierre, que bloquea una vez, con la pregunta: ¿el bloqueo espera a alguien que no es
  el usuario? Si es una decision del usuario, el agente lo desbloquea y rehace el snippet; si espera
  a alguien de fuera, lo dice en la ultima linea de la revision.
- `bin/test-ninguno-bloqueo.sh` (23 comprobaciones en 6 escenarios, 17 rojas contra 2.62.5) y una
  seccion en `test-checkpoint-close-guard.sh` (5 comprobaciones, 2 rojas contra 2.62.5). Seis
  mutaciones nuevas en `tools/mutaciones/m_hilo.py` (aviso del audit, origen en research, el marco
  deja `decidir con el usuario`, un tercero sigue avisando, un `usuario externo` sigue avisando, el
  hook pregunta).

### Known
- Quien espera un bloqueo es texto libre y no se clasifica (regla 216). El aviso sale tambien para un
  bloqueo externo legitimo; el agente lo contesta en la revision y el cierre sigue.
- No atrapa un pendiente que el agente nunca registro, ni uno bloqueado que no lista en
  `## Pendientes` de la ficha.
- La excepcion de `decidir con el usuario` en `snippet.marco` es una red de formato (POR-DISEÑO,
  avisa y no bloquea): reconoce los apellidos listados arriba y no otras formas de nombrar a un
  tercero que se llame "usuario".


## [2.62.10] - 2026-10-16
Origen: el Known de 2.62.4 (p-3bf672997c). `pendiente.update` ya rechazaba `--nota`, pero los
demas tipos que no la leen salian con rc=0, escribian el evento y la descartaban sin avisar.

### Changed
- **`journal-emit` rechaza `--nota` en todo tipo que no la guarda** (cualquiera que se pase, aun
  vacia o de solo espacios: se compara con `None`): sale con error y no escribe evento. La guardan
  solo `pendiente.resolve`, `learning.retire` y `learning.add` con `--supersedes N` (o
  `--decision reemplaza:N`); `learning.add` sin eso tambien la rechaza. `pendiente.update` sigue
  con su mensaje de 2.62.4. Ningun llamador del repo (plantillas, commands, bin/, hooks/, tools/,
  pruebas) pasa `--nota` a un tipo que no la lee, salvo las pruebas negativas que esperan el
  rechazo (`test-nota-sin-lector.sh` y el caso 14b de `test-pendiente-update.sh`).
- `test-nota-sin-lector.sh` nuevo: rechazo en `pendiente.add`, `expire`, `reopen`, `window`,
  `session.add`, `plan.upsert`, `learning.update` y `learning.add` sin `--supersedes`, con nota
  de texto, vacia y de espacios; cada uno con su control sin `--nota`, y los tres lectores como
  control. 64 de sus 77 asertos fallan contra 2.62.4. Cuatro casos nuevos en
  `tools/mutation-check.sh` (`m_nota_sin_lector.py`).

### Known
- La prueba cubre una muestra de los tipos, no los 19: el rechazo es una sola condicion antes de
  cualquier rama por tipo, asi que los demas pasan por el mismo `if`.

## [2.62.9] - 2026-10-17
Origen: p-c103c7df05, ultimo paso de la Fase 3 de la familia de correccion y reversa del journal.
Los residuos de muerte del proceso que declararon 2.40.0 y 2.60.1 se deciden uno por uno: uno se
arregla y tres quedan en Known con su salida a mano.

### Fixed
- **Un `pendiente.reopen` que murio entre sacar la linea del archivo y limpiar la fila mensual se
  termina en el reintento.** Antes iba a la cuarentena `mensual-cerrada` y la fila se limpiaba a
  mano. Si `.journal/reabiertos.log` tiene la clave `reopen-<id>` con el ts de ESTE reopen (la
  escribio su propia pasada antes de tocar nada), el reintento vacia las celdas Resuelto y Sesion
  resolucion. Sin esa clave (la pasada la hizo un compactador anterior a 2.60.1) sigue la
  cuarentena con el mismo motivo. Vale para un cierre por resolve y por expire.
- `test-resolve-reopen.sh` casos 25-27: contra 2.62.2 fallan 4 asertos (casos 25 y 27). Mutaciones
  `tools/mutaciones/m_reopen_mensual.py` (sin-terminar, sin-pedir-registro) en mutation-check.

### Known
Residuos de muerte del proceso que se aceptan. Ya estaban en versiones anteriores; cerrarlos pediria
decidir con el estado del indice, que no distingue "aplicado" de "anotado y no escrito".
- **Muerte entre anotar y escribir el indice en `plan.reopen`, `research.rename` y
  `session.amend`** (desde 2.37.0, 2.38.0 y 2.40.0). Un kill no lanza excepcion, asi que
  `escribir_anotado` no anula la anotacion; el reintento ve su propio ts anotado y archiva el evento
  como replay sin aplicarlo. Salida a mano: emitir otra vez el mismo evento. Lleva un ts nuevo, sin
  anotar, y se aplica.
- **Falla la anulacion y tambien mover el evento a `quarantine/`** (desde 2.40.0). Pide dos fallos
  de escritura a la vez; el compactador sale con error y la anotacion queda viva. Salida a mano:
  agregar a `.journal/reabiertos.log` la linea `<clave><TAB>-<ts><TAB><fecha>` que anula la
  anotacion y dejar el evento en `pending/`, o emitirlo otra vez.
- **`pendiente.reopen` muerto despues de escribir el indice, con un cierre NUEVO aplicado antes del
  reintento** (desde 2.58.0). Quedan dos entradas archivadas y el reintento lee la primera, asi que
  reabre y deshace ese cierre. `pending/` se procesa en orden de nombre y el nombre empieza por el ts
  en nanosegundos, asi que el reintento corre antes que un cierre emitido despues: solo pasa con el
  reloj de otra maquina por detras o con un evento devuelto a `pending/` a mano. Salida a mano:
  emitir otro `pendiente.resolve` del pendiente.

## [2.62.8] - 2026-10-16
Origen: pedido del usuario (via `/goalspec:interview`, decisiones d65-d68 por el supervisor lookout).
El snippet `Retomamos:` de Step 8 se copia y se pega a mano: si el pane se cierra o se olvida, el
paso queda enterrado. El mod `pendientes` solo veia el `Proximo paso` de la ULTIMA ficha, y el
cierre de otra sesion lo desplazaba.

### Added
- **Step 8a2: `marcar-retomar.py`** pone `_retomar: HOY sessions/<slug>_` en cada `p-…` abierto que
  cita el `Proximo paso:` del snippet (no lo que va tras "ver tambien"), por un evento nuevo,
  `pendiente.retomar --id --retomar FECHA --ficha sessions/<slug>`, y compacta. Con `_revisar`
  futuro no marca y avisa con `⚠` (el paso no debe ser trabajo de fecha futura). Un paso sin `p-…`
  (un plan, `ninguno — …`) no marca nada. Nunca crea un pendiente.
- Es un campo APARTE de `_revisar` (d68): con `_revisar` = hoy, el 🔔 de 8e de cualquier otro cierre
  del dia sacaba el paso de otra sesion, y `hacible()` lo sacaba del hilo de la sesion que lo retoma
  ese mismo dia. `_retomar` solo lo lee el mod; 8e, el hilo y el calendario no cambian.
- `retomar` en las 7 expresiones que despojan metadatos y en `META_START_RE` (test 16 de
  `test-pendiente-update.sh` sigue contando 7 iguales).
- Mod `pendientes` 0.2.3: un `_retomar` de hoy o pasado sale en VENCEN (`↻ hoy`, luego `↻ N d`;
  motivo `retomar hoy` / `retomar desde FECHA`) hasta que el pendiente se cierre, salvo con
  `_revisar` futuro. El clic pega el snippet entero de la ficha de la marca (`retomar_snippet`, el
  bloque `## Como retomar` sin fence); sin marca, lo de antes.
- El compactador cuarentena un `pendiente.retomar` escrito a mano con la ficha o la fecha mal
  formadas (`sessions/x` con salto de linea, `20261016`, `2026-W42-5`): `fullmatch` y forma
  AAAA-MM-DD, no solo `fromisoformat`. El emisor tambien exige AAAA-MM-DD en `--retomar` (antes
  `fromisoformat` dejaba pasar `20261016` y `2026-W42-5`, que el compactador cuarentenaba y la marca
  se perdia), y `marcar-retomar.py --hoy` normaliza la fecha a esa forma.
- Pruebas: `test-marcar-retomar.sh` (48; incluye que 8e y `hacible()` dan lo mismo con la marca, el
  control de que con `_revisar` = hoy no, y la cuarentena de eventos malos), 13 comprobaciones nuevas
  en `test_pendientes_ahora.py` (9 fallan con el script de 2.62.1; las otras 4 confirman lo que no
  debe salir y ya no salia) y un caso en `pane.test.tsx` (falla con el `register.tsx` de 0.2.2).

### Known
- La marca se pone en el checkpoint. Un snippet rehecho despues sin volver a correr 8a2 deja la
  marca con la ficha anterior (el texto de 8a2 lo dice).
- Si el paso cita un pendiente, se marca ese; si el paso es un plan, no hay marca (d65 pedia el
  pendiente citado; no se crea uno).

## [2.62.7] - 2026-10-16
Origen: p-524e2a5bf7. Varios agentes que esperaban a las suites ajenas lanzaban `tools/run-tests.sh`
completo a la vez al terminar, y el Mac se quedaba sin memoria (2026-10-15/16, 4 o mas en cola).

### Added
- **`tools/run-tests.sh` toma un candado de una corrida completa por maquina.** Es una carpeta en una
  ruta fija, `/tmp/3tm-run-tests.candado` (no en TMPDIR: hay procesos de la misma maquina con su
  propio TMPDIR); `mkdir` es atomico en macOS, Linux y Git Bash, sin flock. La siguiente corrida
  espera a la que lo tiene y lo dice en stderr, con el comando para borrar el candado si el pid no es
  una corrida. Un candado cuyo pid ya no existe (kill -9) se quita con aviso, bajo un sub-candado y
  releyendo el pid: sin eso, con tres o mas en cola, el que esperaba veia morir al dueno justo al
  soltarlo y borraba el candado que otra corrida acababa de tomar. Si no se puede quitar (de otro
  usuario en un /tmp compartido), la corrida sale con un ERROR que lo dice, sin reintentar. Un pid
  vivo de otro usuario (kill -0 falla por permiso) cuenta como vivo; kill corre con `LC_ALL=C`
  porque en glibc su mensaje se traduce. Si el candado no se puede crear (/tmp de solo lectura en
  un sandbox), tras 3 intentos la corrida sale con rc 2 y dice como apuntarlo con
  `RUN_TESTS_CANDADO`, en vez de esperar sin fin o de correr sin candado (el usuario, d64). Un pid vacio,
  no numerico o 0 cuenta como abandonado (`kill -0 0` sale 0).
  `--una` no lo toma. `RUN_TESTS_CANDADO` cambia la ruta.
- `test-run-tests.sh`: 21 asertos (49 → 70) con una copia del runner en un repo minimo: ocho
  corridas lanzadas a la vez corren una tras otra, las siete que esperan lo dicen y ninguna quita el
  candado de otra (con una pausa solo de prueba, `RUN_TESTS_CANDADO_PAUSA`, que ensancha la
  carrera), el candado se suelta, uno de un pid muerto no bloquea, uno que no se puede quitar sale
  con error y un solo aviso, uno de un pid ajeno vivo se respeta, uno que no se puede crear no
  cuelga ni corre sin candado (sale con rc 2), uno con pid 0 no espera sin fin, la ruta no depende de TMPDIR, y
  `--una` no espera. Las corridas van desacopladas de la prueba: como hijas suyas, quitar la relectura del pid no
  tumbaba el caso (medido 0 de 3; la causa no esta medida). Toda
  espera tiene tope. Los casos de chmod 555 y del pid ajeno solo corren donde la plataforma los
  permite (no en Windows ni como root): lo dicen en una linea y no cuentan.
- `mutation-check.sh`: 11 mutaciones del candado; cada una tumba su aserto (la que quita la relectura
  del pid cae por la carrera de ocho corridas: 3 de 3 medidas, no determinista).

### Known
- Solo se ordenan las corridas que traen este codigo: un checkout o worktree anterior a esta version
  sigue corriendo sin candado hasta que se ponga al dia.
- Si el pid de un candado viejo lo reusa otro proceso vivo, la corrida espera sin fin. El aviso en
  stderr lo dice una vez, con el `rm -rf` exacto. En CI no pasa: cada runner empieza limpio.
- `tools/mutation-check.sh` lanzado solo es tan pesado como la suite y no toma el candado.
- Coste: `test-run-tests.sh` pasa de ~11 s a ~25 s (medido en el Mac); mutation-check lo corre en
  cada una de sus mutaciones de run-tests, asi que el job de ubuntu tarda unos minutos mas.

## [2.62.6] - 2026-10-16
Origen: el adversario de 2.62.0 (PR #27) midio con una fecha forzada que `test-hilo-pendientes.sh`
caia en main desde el 2026-10-21: `retomar()` usa la fecha real y un pendiente de la prueba tenia
`_revisar: 2026-10-20`; al dejar de ser futuro, 3 asertos de las secciones 2 y 5 fallaban
(pass=67 fail=3 a 2026-10-21). Solo cambia la prueba; el plugin no.

### Fixed
- `test-hilo-pendientes.sh`: `p-6666666666` lleva `_revisar: 9999-12-31`.
- `bin/fixtures/hilo-ajeno/_pendientes.md`: sus 7 `_revisar` (2026-10-15 a 2026-10-29) pasan a
  9999-12-31. Las comprobaciones con `--hoy 2026-10-15` los siguen viendo futuros, como en el caso
  real, y las que corren con la fecha real ya no cambian de un dia a otro.
- Se eligio la fecha lejana y no un `--hoy` en `print-como-retomar.py`: lo segundo cambiaria el
  producto para arreglar una prueba.

### Tests
- Con `date.today()` forzado a 2026-10-16, 2026-10-21, 2027-06-01, 2030-01-01, 2100-01-01 y
  9999-12-31: 76/76 en todas, con la seccion 10 de 2.62.5 incluida (9999-12-31 es la fecha mas
  alta de Python: no caduca); la prueba de 2.62.1 daba 67/70 a 2026-10-21. Las 51 mutaciones de
  `m_hilo.py` y `m_relacionado.py` caen por su aserto.

## [2.62.5] - 2026-10-16
Origen: las cuatro notas menores de los revisores de 2.57.0 (p-3f22a1cba1). Cada una tiene su
prueba en la seccion 10 de `test-hilo-pendientes.sh`, roja contra 2.62.0, y su mutacion en
`tools/mutaciones/m_hilo.py`.

### Fixed
- **Un Bash que escribe la ficha con barras invertidas** (`cat > memory\sessions\<ficha>`, Windows)
  ahora cuenta como escribirla. `escribio_la_ficha` ya trataba asi el `file_path` de Write/Edit, pero
  no el `command` de Bash. Sin esto, la guardia de la liga al nacer y `stamp-hilo.py` tomaban la
  ficha como ajena.
- **Una linea de la transcripcion con `message` que no es un objeto** (una cadena, una lista) se
  salta igual que una linea que no parsea. Antes tumbaba `stamp-hilo.py` con `AttributeError`
  (`snippet_de_transcripcion` y `escribio_la_ficha`).
- **El audit `snippet.hilo` tambien mira el caso 5 colapsado** (`Ninguno — …` sin bloque). Con un
  heredado hacible en el hilo, sale SALTADO, igual que `Proximo paso: ninguno` dentro del bloque.
  Antes, quitar el bloque esquivaba el chequeo: la guardia del colapso (`snippet.sigue_abierto`)
  solo cuenta los pendientes nacidos en la sesion, no los heredados.
- El docstring de `print-como-retomar.py` ya no presenta la regla de 2.55.0 (extras solo por
  `_relacionado`) como la vigente.

## [2.62.4] - 2026-10-16
Origen: medicion de p-dfc87d7b40 (2026-10-15). Al acotar ese pendiente con `pendiente.update`, la
verificacion del checkout compartido se paso como `--nota`. El emisor salio con rc=0 y la descarto
sin avisar: el evento no tiene campo para ella. La nota tuvo que ir dentro del `--text`
(p-a37851219c).

### Changed
- **`pendiente.update` rechaza `--nota`** (cualquiera que se pase, aun vacia o de solo espacios): sale con error y no escribe evento. El mensaje dice donde
  va la nota: en el `--text` si describe el pendiente, o en `pendiente.resolve --nota` si lo cierra.
  Se eligio rechazar y no avisar porque con un aviso la nota igual se pierde. Ningun llamador del
  repo (plantillas, bin/, tools/) pasa `--nota` a `pendiente.update`. Caso 14b de
  `test-pendiente-update.sh`: sus 8 asertos de rechazo fallan contra 2.62.0.

### Known
- Los demas tipos que no usan `--nota` (p. ej. `pendiente.add`, `pendiente.expire`,
  `pendiente.reopen`) la siguen descartando en silencio. Este cambio solo cubre `pendiente.update`.

## [2.62.3] - 2026-10-16
Origen: p-1d0f012aa9. En una sesion supervisada por lookout (el plugin publico
[vzert/lookout](https://github.com/vzert/lookout), que supervisa agentes en paneles), el supervisor bloquea
`AskUserQuestion` y manda preguntar por `SendMessage`; la respuesta del usuario vuelve por el
supervisor. El hook de cierre solo contaba `AskUserQuestion` como pregunta de Step 3b, asi que el
cierre de `/checkpoint-3t` salia con `pendientes.candidatos_pregunta` en SALTADO en cada turno,
aunque el usuario habia decidido los candidatos (sesion d69ad375, 2026-10-15).

### Fixed
- **`checkpoint-close-guard.sh` cuenta como pregunta un `SendMessage` al supervisor de lookout
  respondido.** El supervisor sale de la marca que lookout escribe para la sesion que supervisa
  (`$LOOKOUT_STATE_DIR` o `~/.local/state/lookout`, `sessions/<session_id>.json`, claves `address` y
  `supervisor`), leida solo para leer. El envio tiene que ir a esa direccion o a ese nombre (un
  ` [ref]` al final se ignora) y despues tiene que llegar un mensaje desde esa direccion (el nombre
  solo si la marca no trae direccion, o la trae vacia: dos sesiones pueden compartir nombre). Si
  `address` o `supervisor` no es texto (tambien `null`) o solo trae espacios, la marca es ilegible
  entera. Ese mensaje es el
  registro que escribe el harness con `origin.kind == "peer"`: un `user` isMeta con la sesion
  ocupada, o un `attachment` queued_command con la sesion ociosa. El encabezado es el `summary` del
  mensaje, y un mensaje con candidatos numerados (`1)`, `2.`) cuenta una pregunta por numero.
- No cuenta, y el cierre sigue exigiendo la pregunta: sin marca de lookout o con una que no se
  entiende; a otra sesion par que no es ese supervisor; sin respuesta o con un mensaje anterior al
  envio; con el envio fallido (el resultado tiene que decir `"success": true`: un envio que no llega
  vuelve sin `is_error`, con `success:false` en el texto); y el informe final de un subagente o de un
  teammate, que trae `handback` o `senderTaskId`.
- Medido sobre el transcript real d69ad375, con una COPIA de la memoria cuya ficha cita
  `pregunta: <summary>` en cada candidato y una marca de lookout con el supervisor de esa sesion
  (la real ya no existe: la sesion termino): el hook anterior (2.60.2) bloquea por
  `candidatos_pregunta` y este pasa 7 preguntas y el audit da HECHO; sin la marca, este tambien bloquea. La ficha
  real de esa sesion no lleva `pregunta:` (se escribio antes de esta version) y con ella el cierre
  sigue bloqueando: el arreglo vale para los cierres que siguen Step 3b tal como queda aqui.
- Step 3b de `/checkpoint-3t` explica la forma supervisada; el `corrige` de
  `pendientes.candidatos_pregunta` la nombra.

### Known
- **El plugin depende del formato de la marca de lookout** (lookout 0.13: ruta y claves de arriba).
  Si lookout lo cambia, ningun SendMessage cuenta y el cierre supervisado vuelve a bloquear por
  `candidatos_pregunta`: falla cerrado, se ve, no deja pasar nada. Un supervisor que no sea lookout
  no escribe esa marca y sus sesiones tampoco cuentan.
- El hook no mide que la respuesta del supervisor hable de esos candidatos: cualquier mensaje
  posterior suyo vale, y un mensaje de estado numerado al supervisor cuenta como preguntas. Citar en
  cada linea el `summary` de la pregunta sigue frenando el olvido. Vigila el olvido, no a un agente
  que finge (igual que con `AskUserQuestion`, donde no mide que la pregunta describiera bien al
  candidato).

## [2.62.2] - 2026-10-16
Origen: p-fb70d4600d, el limite declarado en 2.37.0. La poda de `_plans-index.md` guarda solo los 5
planes cerrados mas recientes. Si ya quito la fila de un plan cerrado, el replay de un
`plan.upsert --status active` viejo la volvia a insertar como `active`: el guardian de reversa solo
miraba filas que existen.

### Fixed
- **La poda de planes deja registro.** Cada fila de plan que la poda quita anota
  `poda-plan-<slug>` en `.journal/reabiertos.log`, con el ts del evento que la podo, ANTES de
  escribir el indice (la misma escritura anotada de `promote-<slug>`).
- **`plan.upsert` sin fila de un plan podado no lo reabre.** Si el evento trae un status que no es
  de cierre, el plan no tiene fila, tiene registro `poda-plan-<slug>` y `plans/plan-<slug>.md` dice
  `status: completed|abandoned|superseded`, el evento es noop con `WARN`. No va a cuarentena: un
  replay no es un error. El frontmatter es la salida manual: para reabrir a proposito, poner
  `status: active` en el frontmatter y reemitir el `plan.upsert`. Lee CRLF, comillas y mayusculas
  (`status: "Completed"`). Cerrado -> cerrado sin fila se inserta como antes. Sin registro, sin
  archivo regular, sin frontmatter, sin `status:` o con un status que no es de cierre, se inserta
  como antes.
- Por que hacen falta las dos condiciones: el frontmatter dice el estado de HOY, no el del momento
  del evento. Un plan creado y cerrado en el mismo lote de pending/ ya tiene el archivo en
  `completed` cuando el compactador llega a su primer upsert. Con solo el frontmatter, ese primer
  registro se tomaba por replay y se perdian su fecha de creacion y su `(fase de plan-X)` (lo
  encontro el adversario de la primera ronda). Sin registro de poda, "no hay fila" es el primer
  registro.
- La cuarentena `no-fila` de `plan.reopen` ya no manda solo a `plan.upsert --status active`: pide
  antes poner `status: active` en el frontmatter. `/checkpoint-3t` Step 5 dice lo mismo.
- `test-plan-reopen.sh` casos 17 y 18 (17 asertos; la suite pasa de 45 a 62). Contra 2.60.1
  (`0be3486`) fallan 8: siete del guardian y el del registro (uno de los siete, `cerrado -> cerrado`,
  cae en cascada: la fila reinsertada como active se cierra con la fecha vieja y la poda la vuelve
  a quitar). Contra la primera version de este arreglo, que solo miraba el frontmatter, fallan 4:
  el registro y los tres del caso 18.
- `mutation-check.sh`: 5 casos nuevos (`m_plan_poda.py`). Quitar el guardian tumba 7 asertos; no
  anotar la poda, 8; no exigir el registro, los 3 del caso 18; leer el status sin quitar comillas,
  el de CRLF; frenar solo `completed`, el de `abandoned` y el de `cerrado -> cerrado`.

### Known
- Un plan podado antes de esta version no tiene registro: su fila sigue sin proteccion, como antes.
- Un plan `--inline` (sin archivo ni slug en la fila) no se anota al podarse y sigue sin
  proteccion, como antes.
- Si la anotacion de la poda no se puede escribir, el evento que podaba (el upsert de OTRO plan) va
  a cuarentena `no-registro` y el indice no cambia. Es lo que ya hacia `promote-<slug>`: sin
  registro no se poda.
- Un frontmatter con un status fuera de `completed|abandoned|superseded` (`cerrado-por-medicion`,
  `implementado — ...`) no protege: cuenta solo la primera palabra, igual que la poda y el guardian
  de la fila. Tampoco un plan cerrado en el indice cuyo archivo nadie paso a cerrado.
- Un registro `poda-plan-<slug>` no caduca. Si un plan NUEVO reutiliza el slug de uno podado y se crea
  y se cierra en el mismo lote de pending/ (el archivo ya dice cerrado), su primer upsert se toma
  por replay y se pierden su fecha de creacion y su `(fase de plan-X)`: la misma perdida de la
  ronda 1, que aqui pide las dos condiciones a la vez (lo encontro el adversario de la ronda 2).
- La cuarentena `titulo-ambiguo` se evalua antes que este guardian: un replay viejo sobre un indice
  con una fila del mismo titulo sin wikilink va a cuarentena en vez de a noop. Igual que antes.

## [2.62.1] - 2026-10-15
Origen: p-92aa5de144. Desde 2.59.0 la revision del cierre de `/checkpoint-3t` va a un archivo y lo
que ve el humano es una linea, pero fuera de un repo git el aviso entero (~2.000-2.800 caracteres)
seguia saliendo en la terminal: `ruta_aviso()` no tenia donde dejar el archivo y usaba el respaldo.

### Fixed
- **`checkpoint-close-guard.sh` fuera de git escribe el aviso en el directorio de la sesion**, como
  `.3t-revision-cierre-<id>.md` (el mismo nombre que en una subcarpeta o un worktree), y el `reason`
  visible es la linea que lo senala. Sin repo no hay commit en que colarse, y el Stop reentrante lo
  borra al contestar la revision, como en un repo; tambien si entre medias hubo `git init`, cuando
  la ruta del aviso ya apunta a `.git/`. Solo cuando git dice `not a git repository (or
  any of the parent directories)` o no esta instalado: si falla por otra cosa (`safe.directory`, o
  un worktree cuyo gitdir ya no existe, que dan error pero SI son un repo donde no se podria excluir
  el archivo), el aviso entero sigue en el `reason`, como antes. Medido con `claude -p
  --permission-mode default` en una carpeta sin git: Read lee el archivo, con la ruta absoluta y la
  relativa, sin pedir permiso (`permission_denials` vacio).
- `test-checkpoint-close-guard.sh`: `corre` abre la sesion en una carpeta fuera de git del temporal
  del test, no en `/tmp` (ahi dejaria el archivo). 16 asertos nuevos y 3 cambiados (7 rojos contra
  2.60.2): fuera de git una linea y el archivo igual al aviso del repo, limpieza reentrante, sin git
  instalado, `git init` antes de contestar, y el respaldo medido con un `GIT_DIR` roto, un worktree
  de gitdir roto y, donde Python puede lanzarlo (no en Windows), un `git` falso que falla con
  `dubious ownership`. 203 → 219. Los casos del `git` falso y de "sin git instalado" solo corren
  donde la plataforma los permite (en Windows no: lo dicen en una linea y no cuentan).

### Known
- Fuera de git, un `git init` + `git add -A` hecho mientras la revision sigue sin contestar mete el
  archivo en el indice: no hay `info/exclude` donde excluirlo. Al contestar se borra del disco, pero
  si ya estaba anadido hay que sacarlo del indice a mano. En `$HOME` sin git queda en `$HOME` hasta
  entonces (nunca en `.claude/`).

## [2.62.0] - 2026-10-15
Origen: el usuario (via `/goalspec:interview`) reporto snippets de cierre que mandaban al agente a trabajo
de otro agente. Caso real en un proyecto que usa el plugin (2026-10-15): una sesion de indices
cerro con un `Proximo paso:` que citaba la sombrilla de un trabajo de varias noches que llevaba
otra sesion, mas tres Bajas de otro tema en «Si ese paso es corto» y «quedan N». Nada de eso se
creo ni se toco en esa sesion. El hilo de 2.57.0 cerraba `_relacionado` sin limite: llego en 7
saltos, uno por un pendiente ya cerrado (el fixture `bin/fixtures/hilo-ajeno` reproduce
el grafo). El audit `snippet.hilo` lo empeoraba: exigia el primero del hilo, asi que con ese grafo
marcaba SALTADO un `Proximo paso: ninguno — …` (seccion 8 de `test-hilo-pendientes.sh`, roja contra
2.61.0).

### Changed
- **El hilo es de un salto** (reemplaza el «a cualquier distancia» de 2.57.0, decision del usuario del
  2026-10-15): lo que la sesion recibio, lo que nacio en ella y el paso que escribe, mas sus vecinos
  directos por `_relacionado` en las dos direcciones. Un id cerrado o que no esta en
  `_pendientes.md` no liga nada. Los `plan-…` siguen como antes (un salto). Lo leen el `--hilo` del
  Step 8, la linea de extras y `quedan N` de `print-como-retomar.py` y el audit `snippet.hilo`, asi
  que el audit ya no exige un paso de otro hilo. Si el hilo sale vacio, el paso es
  `ninguno — <motivo>, ver Recordatorios` (caso 5); la plantilla lo dice ahora en el caso 2.
- **El sello lee el id de un recordatorio de calendario.** El prompt de Step 8c no trae
  `Proximo paso:`; su id va en la linea `Retomamos: … id: p-…`. Sin `Proximo paso:`, `recibido()` lee
  los ids de esa linea (solo esa: `Comprueba: … Despues: <otro id>` no cuenta). Antes la sesion
  quedaba sin sello y su hilo solo tenia lo que nacia en ella.

### Tests
- `test-hilo-pendientes.sh`: la seccion 2 pasa a «el vecino directo sale, el de 2 saltos no»; nuevas
  8 (un id cerrado no liga; el caso real como fixture en `bin/fixtures/hilo-ajeno`, con
  la forma del grafo del caso real; ids, fichas y textos inventados) y 9 (sello desde un
  recordatorio). Contra el `pendientes_afines.py` de 2.61.0 fallan 9 comprobaciones; con este, 70/70.
- `tools/mutation-check.sh`: `hilo-sin-cierre` (apuntaba al bucle transitivo que ya no existe) pasa a
  `hilo-sin-vecino`, `hilo-cruza-cerrados` y `sello-sin-retomamos`; `afines-sin-inversa` apunta a la
  rama nueva. Cada una hace caer su aserto.

### Known
- Un pendiente propio que solo se liga a otro propio a traves de un tercero (2 saltos) ya no vuelve
  por el hilo. Es lo que se acepto a cambio: ligalo directo con `pendiente.relate`.
- Si la sesion CIERRA el paso que recibio, los pendientes ligados solo a ese paso ya no vuelven por
  el hilo: un id cerrado no liga. Lo que nace en la sesion se liga al paso recibido al nacer, y eso
  si sigue (es semilla propia).
- El agente aun puede escribir a mano un paso de otro hilo; el audit no lo marca si el hilo esta
  vacio. Lo que se cerro es el empuje del script y del audit, no el juicio del agente.

## [2.61.0] - 2026-10-15
Origen: el usuario (via `/goalspec:interview`) pego un snippet de otro proyecto cuya linea `Si ese paso
es corto, suma…` sugeria un pendiente mientras el `Terminas cuando` del MISMO snippet lo mandaba a
otra sesion; el agente tuvo que senalar el choque y el usuario preguntar que era. Medido sobre las 22
sesiones que recibieron la linea (35 extras, 2026-10-13..15, en varios proyectos): el agente
cerro 7 de 32 con resultado (22 %), todos tareas de codigo o doc; difirio
12 sin costo; 7 causaron friccion. Los 11 extras que esperaban un OK, una decision, una prueba en vivo
o una sesion real no cerraron ninguno y dieron 5 de esas 7. En 3 snippets la linea contradecia
directamente al `Terminas cuando`. El usuario eligio filtrar la linea (no quitarla). Efecto sobre esa
muestra, con el texto que cada pendiente tenia cuando arranco su sesion (reconstruido del journal;
varios se reescribieron despues): el filtro saca 9 de 35 extras, entre ellos 3 de las 7 fricciones
(las dos del snippet que lo disparo y un cambio de produccion que "falta OK del usuario") y 1 de los
7 cerrados (uno que el `No repitas` de su snippet mandaba a "PR aparte" y el agente hizo igual). Las
otras 4 fricciones (una revision a 24 h, un texto cortado, un pendiente que otra sesion ya habia
cerrado, un cambio de produccion ordenado tras otro) este filtro no las ve: su texto no dice que
espera ni que es una prueba en vivo, y no estan citadas en el `Terminas cuando` ni en el `No
repitas`. No se probo otro detector para ellas. Muestra chica (tres dias), clasificacion a mano de un
solo juez; la evidencia por extra, con su linea de transcripcion, esta en la research.

### Changed
- **`pendientes_afines.extras_y_quedan` deja fuera de la linea de extras** (van a `quedan N en el
  hilo`, en el orden del hilo): (1) un id que el snippet de la ficha cita en `Terminas cuando:` o
  `No repitas:`; (2) un pendiente cuyo texto es una prueba que solo pasa en uso real (`EN_VIVO`:
  "confirmar en vivo", "verificar en una instalacion real", "en una sesion nueva", "tras
  /reload-plugins", "en el proximo cierre real"); (3) uno que espera un OK o una decision de otro
  (`ESPERA_OK`: "falta OK del usuario", "cuando el usuario decida", "pedir permiso", "pendiente de
  decision", "a la espera de la aprobacion", "depende de que el usuario apruebe"). El hueco lo toma el
  siguiente elegible del hilo.
- **`pendientes_afines.py --hilo` marca `[no va de extra: <motivo>]`** (`motivo_no_extra`): el
  agente que escribe el snippet en Step 8 ve que pendiente del hilo no saldra de extra y por que.
- No cambia el hilo: `checkpoint-audit.py` (`snippet.hilo`) sigue viendo el mismo orden y el paso
  puede seguir siendo cualquiera del hilo.
- Step 8 y Step 3a (`pendiente.relate`) lo documentan.

### Known
- (2) y (3) son una red de formato por palabras (como la de fechas de 2.56.0), no la via que
  cuenta: esa sigue siendo `_bloqueado:` o `--revisar` al crear el pendiente. Calibrada contra los
  1423 pendientes abiertos de 7 proyectos (13 archivos `_pendientes.md`): deja fuera 52 (26 en vivo,
  26 espera). Sobre los 35 extras medidos, el filtro por texto no saca ninguno de los 7 cerrados (el
  cerrado que sale lo saca la cita en `No repitas`); de las 11 apariciones de espera o en vivo saca
  6 (5 por texto, 1 por cita). Se mide sobre el texto del pendiente en la fecha de la sesion, cortado
  en su primer campo `— _x:` como lo lee `pendientes()`: un `_bloqueado:` no cuenta como texto.
  No ve un cambio en produccion que espera su ventana sin decirlo con esas palabras ("aplicar en
  madrugada", "en la misma ventana de reinicio": la palabra "ventana" daba 16 coincidencias, casi
  todas falsas), ni una espera escrita de otra forma ("el usuario tiene que decidir", "verificar el
  despliegue del servicio en produccion en vivo": el verbo queda a mas de 3 palabras).
- `citados_fuera_del_paso` lee la etiqueta como `campo()`: plana, en negrita entera
  (`**Terminas cuando:**`), con tilde o en mayusculas. No ve `**Terminas cuando**:` ni una vineta
  (`- Terminas cuando:`); ninguna de las dos aparece en los snippets medidos.
- Falsos positivos vistos al calibrar: un texto que cita entre comillas "pedir aprobacion", "cuando
  se decida" dicho de algo que ya esta disponible. Esos van a `quedan N`, no se pierden.

### Tests
- `test-hilo-pendientes.sh` seccion 7: 11 asertos (7 rojos contra 2.60.1): citado en Terminas y en
  No repitas, siete textos de espera o en vivo contra uno de codigo, la marca de `--hilo`, y dos que
  NO deben salir (texto que cuenta algo ya verificado en vivo; una decision que toma el agente y la
  cita de una ya tomada).
- `tools/mutation-check.sh`: 7 mutaciones nuevas en `m_hilo.py` (sin citados, sin `No repitas`, sin
  `EN_VIVO`, sin `ESPERA_OK`, `EN_VIVO` con la holgura vieja, `ESPERA_OK` con `ESPERA_AJENA`, los
  filtrados fuera de `quedan`); `baja-con-alta` y `afines-sin-tope` se reescriben sobre la linea nueva
  (sin eso no se aplicaban: "SIN PROBAR").

## [2.60.2] - 2026-10-15
Origen: p-19f90435f1 y p-240bbd4b2f. `/migrate-learnings-3t` corrido en el repo del plugin bajo el
banco de recall local de 7/15 a 6/15 en prompt@4: el caso que pidio en prosa "¿hago las dos cosas?"
al cerrar dejo de recibir su regla. Medido termino a termino, una frase nueva de otra regla ("estoy
cerrando el checkpoint...") sumaba `cerrar` y `checkpoint` con el peso de disparador y la empujaba
fuera del top 4. Quitar las frases de esa regla lo recupera (7/15, ningun otro caso cambia), pero el
journal no tenia forma de quitarlas: `learning.update --text` las conserva y `--disparadores` las
reemplaza por otras. Con esta version se quitaron las de esa regla y las de otra con `hago` (7/15,
ningun otro caso cambia, medido el 2026-10-15); horas despues una regla nueva con `hago` en sus
frases lo volvio a tumbar. Podar frases no lo sostiene: el arreglo duradero, en el motor, es
p-a02371c827.

### Added
- **`learning.update --sin-disparadores`** (con `--match-prefix`): quita el comentario
  `<!-- disparadores: ... -->` entero de una regla y deja su texto y su marcador de retirada. Es la
  vuelta atras de un juego de frases que hace perder recall. No va con `--disparadores` ni en
  `learning.add`. El compactador, que es su propia frontera, manda a cuarentena el payload escrito a
  mano con `sin_disparadores` que no sea `true`, junto a `disparadores`, o sin `match_prefix`. El
  replay no escribe nada, y quitarlas a una regla que no tenia no escribe ni va a cuarentena.
  Un evento sin la clave nueva se aplica igual que antes.
- `/migrate-learnings-3t` explica la vuelta atras: `--sin-disparadores` y despues
  `learnings-migracion.py --decidir T#N`, para que la siguiente corrida no las vuelva a poner.

### Known
- Un compactador anterior a esta version que vea un `learning.update` que solo trae `sin_disparadores` lo
  manda a cuarentena ("sin nada que corregir"): no lo aplica a medias. Se reintenta con esta version.
  Si el mismo evento trae ademas `--text` o `--last-verified`, ese compactador aplica lo demas y
  conserva las frases sin avisar: quitar frases junto a otro cambio pide esta version en quien compacta.
- Una decision de dejar una regla sin frases que no este en `.migracion-learnings.json` no la ve la
  migracion: en el repo del plugin, la de la F7 manual (2026-10-06) solo estaba en
  `tools/recall-bench/resultado-F7.json`, y la corrida del 2026-10-15 enriquecio esas reglas.

## [2.60.1] - 2026-10-15
Origen: Fase 3 de la familia de correccion y reversa del journal (p-c577d64793). `pendiente.reopen`
tenia el hueco que 2.37.0 cerro para planes: el reopen solo anotaba el cierre que revertia, no su
propio ts. El replay de un reopen viejo, despues de un cierre NUEVO del mismo pendiente, encontraba
la linea archivada de ese cierre nuevo y la reabria en silencio, y ademas vaciaba la fecha de cierre
de la fila mensual. Con un arreglo mas de la misma sesion: p-f127ef9d9c (repair-dualwrite).

### Added
- **`repair-dualwrite.py` cuenta las lineas sin `_id:`** (`sin_id=N`, siempre en la linea de
  resumen) y, si hay, imprime un AVISO con sus numeros de linea y el comando
  `journal-emit.py --type pendiente.adopt --todas` ya con las rutas. Antes `parse_tier2` se las
  saltaba en silencio y una sesion de otra instalacion creyo que el informe ya las cubria. La cuenta
  usa `abierta_sin_id` del emisor, la misma prueba que adopt (sangradas si, `[x]` no).
  test-repair-dualwrite.sh caso 22. checkpoint-3t y audit-3t documentan el campo.

### Fixed
- **El replay de un `pendiente.reopen` ya no reabre un cierre posterior.** El reopen anota su propio
  ts con la clave `reopen-<id>` en `.journal/reabiertos.log`; su replay, con la linea no viva, es
  noop, como `plan.reopen`. La clave `<id>` sigue guardando el ts del cierre revertido: dos
  significados, dos claves.
- **Orden contra el cierre archivado.** Si el `_ev:` de la linea archivada es mayor que el ts del
  reopen, el cierre es mas nuevo que la decision de reabrir: noop con WARN. Cubre el reopen que
  aplico un compactador anterior (sin clave `reopen-<id>`) y vuelve a entrar. Un cierre sin ts
  (`_ev: 0`) no tiene orden y el reopen sigue, como antes.
- **El reopen escribe el indice con `escribir_anotado`.** Si `_pendientes.md` no se puede escribir,
  las dos anotaciones se anulan y el reintento aplica, en vez de archivarse como su propio replay.
- **Dos muertes a medias se terminan en el reintento** (las demas, ver Known):
  - despues de escribir el indice y antes de sacar la linea del archivo: con la linea viva y
    archivada, el reintento saca la linea del archivo y limpia la fila mensual sin reescribir el
    indice. Anota las dos claves si faltan (pasada de un compactador anterior) y no las repite si
    ya estan. (Adversario, ronda 1: la primera version lo archivaba como replay.)
  - entre anotar y escribir el indice: un kill no lanza excepcion, asi que `escribir_anotado` no
    anula. Si el cierre archivado es el MISMO que este reopen anoto como revertido
    (`fue_revertido`), el reintento reabre sin repetir las anotaciones; si es otro cierre, es
    replay. (Adversario, ronda 2: era una regresion frente a 2.58.0, que aqui si reabria.)
- **Un reopen cuya linea ya vive pero cuya fila mensual sigue cerrada** va a cuarentena
  `mensual-cerrada` con el motivo cierto. Antes decia "se cerro antes de 2.31.0" y aconsejaba un
  `pendiente.add`, que duplicaria la linea viva. (Adversario, ronda 3.)
- `fue_revertido` descuenta las anulaciones (`-ts`) igual que `ts_registrados`; con `startswith`
  un cierre cuya reversa se anulo seguia contado como revertido.
- `test-resolve-reopen.sh` casos 16-25: replay tras un cierre nuevo (resolve y expire), orden
  contra `_ev:`, reopen sin ts, fallo de escritura del indice, cierre sin ts, las muertes a medias y
  el motivo de `mensual-cerrada`; el caso 15 cuenta ya por clave entera. Contra 2.41.0 y 2.58.0
  fallan 24 asertos, de los casos 15 a 25. Cada guarda tiene una mutacion que algun caso tumba.

### Changed
- **Un `pendiente.reopen` sin `ts` va a cuarentena** (`malformed ... sin 'ts'`), como `plan.reopen`.
  `journal-emit.py` siempre lo pone: solo alcanza a un evento escrito a mano. Antes se aplicaba.

### Known
- `checkpoint-audit.py` no lee todavia `sin_id`: el aviso sale en la salida de repair-dualwrite,
  no en el bloque de hallazgos del cierre.
- Residuos de muerte del proceso que ya estaban en 2.58.0 y siguen abiertos (se deciden en
  p-c103c7df05, paso 3 de la Fase 3):
  - muerte entre sacar la linea del archivo y limpiar la fila mensual: el reintento va a la
    cuarentena `mensual-cerrada` y la fila se limpia a mano;
  - muerte despues de escribir el indice seguida de un cierre NUEVO: quedan dos entradas archivadas
    y el reintento lee la primera (la vieja), asi que reabre y deshace ese cierre.
- Dos cierres SIN ts (`_ev: 0`) del mismo pendiente no se distinguen: el replay de un reopen que
  revirtio el primero, despues del segundo, reabre. Ya pasaba con `fue_revertido` antes de esta
  version; journal-emit siempre pone el ts, asi que solo alcanza a eventos escritos a mano.
- Si el reloj de la maquina que emite un reopen va por detras del de la que cerro, la guarda de
  orden lo descarta con WARN y hay que volver a emitirlo.


## [2.60.0] - 2026-10-15
Origen: p-88a7cc28c2 y p-3d1c7ab131. El usuario acepto el 2026-10-13 el marco del `Proximo paso`
(research `hilo-pendientes-relacionados-medicion`, Anexo 2). Sobre 211 snippets (163 con una segunda respuesta util), lo que se asocia a
que el usuario tenga que aclarar o corregir es el contenido del paso, no el largo: paso limpio 8 %,
espera del usuario 27 %, varias tareas 22 %, ramas 67 % (3 casos). El 2026-10-14 decidio que las
senales de formato avisan y no bloquean.

### Added
- **Step 8: como se escribe el `<next-step>`.** Siete puntos: una accion de hoy con su id que empieza
  con un verbo, un solo objetivo, sin ramas, sin historia (va a `## Estado` de la ficha), sin esperas
  del usuario ni de terceros, palabras simples, unos 300 caracteres como guia.
- **`checkpoint-audit.py` `snippet.marco`** (desde fichas del 2026-10-14). Avisa como `POR-DISEÑO`,
  nunca `SALTADO`, cuatro senales del campo entero (no solo de su primera linea): una espera escrita
  solo en el texto ("si el usuario lo decide", "decidir con…", "pedir permiso", "cuando X responda",
  "revisar si X respondio"), 2 o mas ids sin contar "ver tambien", una lista "(1)… (2)…" y mas de
  600 caracteres. El detector es `pendientes_afines.senales_marco`. El caso 5 no se mide.
- **`checkpoint-close-guard.sh` pone esos avisos en la revision del cierre** (desde 2.59.0 en su archivo), que ya bloquea una vez:
  el agente rehace el paso o dice en la linea 9 por que se queda. Sin esto el aviso no tenia lector:
  Step 8 escribe el snippet despues de que Step 7a corre el audit, y el hook solo leia `SALTADO`.

### Changed
- Step 8 (pregunta "¿se puede hacer de inmediato?") y Step 3b (`--bloqueado-por`) nombran la red
  nueva. El campo `_bloqueado:` sigue siendo la via que el audit hace cumplir (regla 216).

### Tests
- `test-hilo-pendientes.sh` seccion 6: 12 asertos (10 rojos contra 2.59.0).
  `test-checkpoint-close-guard.sh`: 7 asertos (4 rojos contra 2.59.0), en un repo git (los avisos
  dentro del archivo de la revision) y fuera de git (respaldo en el `reason`).
- `tools/mutation-check.sh`: 10 mutaciones del marco en `m_hilo.py` (cada senal, sin tildes, campo
  entero, aviso y no falta, caso 5 fuera, el hook).

## [2.59.0] - 2026-10-14
Origen: pedido del usuario (2026-10-14). La revision del cierre de 2.42.0 funciona, pero su aviso
(~2.000-2.800 caracteres: las 9 preguntas, lo que no cuenta como falta y el cierre que va al
final) salia entero en la terminal del humano como "Stop hook feedback" en cada `/checkpoint-3t`.

### Changed
- **`checkpoint-close-guard.sh` escribe el aviso completo en un archivo y el `reason` solo lo
  senala.** El `reason` visible es una linea: que falta (N problemas, la revision) y "Lee con
  Read `<archivo>` y haz lo que dice antes de terminar". El archivo trae byte a byte el texto que
  antes iba en `reason`.
- **Donde va el archivo: siempre dentro del directorio de la sesion.** Un Read fuera de los
  directorios de trabajo pide permiso, y en `claude -p` se niega (medido con `claude -p
  --permission-mode default`: denegado con el archivo fuera del proyecto, y con el `.git` de la
  raiz cuando la sesion se abrio en una subcarpeta; lectura limpia en `.git/` desde la raiz y en
  la propia subcarpeta). Si la sesion esta en la raiz de un checkout normal va en
  `<repo>/.git/3t-revision-cierre-<12 primeros de session_id>.md`, que git no versiona. Si no (una
  subcarpeta, o un worktree, cuyo git-dir vive fuera) va en el propio directorio de la sesion como
  `.3t-revision-cierre-<id>.md`, y el patron `.3t-revision-cierre-*.md` se anade una vez a
  `info/exclude` (comun a todos los worktrees). Si la ruta absoluta deja el `reason` en mas de
  300 caracteres, el `reason` usa la ruta relativa al directorio de la sesion (medido: el agente
  la resuelve y la lee).
- El Stop reentrante borra el archivo cuando la revision quedo contestada (o no se pidio): no
  queda uno por sesion. Si sigue sin contestar se queda; el siguiente bloqueo lo reescribe.
- El bloqueo se queda en el Stop a proposito. Un Stop no tiene campo que separe lo que ve el
  humano de lo que ve el modelo (`reason` y `additionalContext` salen enteros como hook
  feedback). Se descarto entregar la lista antes, por `additionalContext` de un PostToolUse: la
  revision funciona porque llega como turno nuevo (62 de 66 cierres medidos en 2.42.0), y a mitad
  del turno es el antiguo Step 7b, que se contestaba como tramite.
- Falla abierto: fuera de un repo git, o si el archivo no se puede escribir, el aviso entero
  vuelve al `reason`, como antes. El aviso reentrante (`systemMessage`, para el humano) no cambia.
- Step 7b de `checkpoint-3t.md`, Step 8 de `checkpoint-3t-step8.md` y el README lo dicen.

### Tests
- `test-checkpoint-close-guard.sh`: el runner sustituye el puntero por el contenido del archivo,
  asi que los asertos de contenido siguen midiendo lo que recibe el agente. Casos nuevos: en un
  repo, el `reason` visible mide 300 caracteres o menos, no trae la lista y senala el archivo en
  `.git/`; el archivo es igual al aviso que el mismo turno deja en el `reason` fuera de git; el
  Stop reentrante lo borra solo con la revision contestada; desde una subcarpeta va en esa
  carpeta y no en el `.git` de la raiz; en un worktree va en su raiz y `git status` no lo ve, sin
  repetir el patron en `info/exclude`; con una ruta de proyecto larga el `reason` usa la ruta
  relativa y
  sigue en 300 o menos; con el archivo imposible de escribir, el `reason` trae la revision
  entera. Las rutas se comparan por nombre de archivo (en Windows el hook las escribe como C:\).

### Sin verificar
- Que la terminal muestre de verdad solo la linea y un "Read N lines" plegado: solo lo ve el
  humano, en el proximo `/checkpoint-3t` real.

## [2.58.0] - 2026-10-14
Origen: encargo del usuario desde otro proyecto (2026-10-14). Un pendiente sin `_id:` no lo
alcanza ningun evento: `find_id_line` exige `_id: p-…_` en la linea, asi que update, resolve,
expire, block y relate no lo encuentran. La unica salida era editar `_pendientes.md` a mano y
re-sellar las huellas (`--reseal`), y en esa instalacion ya habia pasado dos veces.

### Added
- **Evento `pendiente.adopt`**: le pone su `_id:` a una linea que no lo tiene. Despues, update y
  resolve normales sobre ese id. Selectores: `--text-prefix P`, `--line "<linea entera>"`,
  `--id sin-id-<10 hex>[-N]` (el id sintetico que muestra `/triage-3t`) o `--todas` (todas las
  lineas sin id en un solo evento y un solo escrito de `_pendientes.md`).
- El id es el **canonico** de la linea, `sha1(texto+creado+origen)`. La linea queda byte a byte
  como la dejaria `enrich-memory.py --only creado,id`, asi que `repair-dualwrite` no lo cuenta como
  inventado y `--fix-ids` no lo renombra. Si falta `_creado`, se escribe tambien, con el orden de
  enrich, que adopt LLAMA (`enrich-memory.derivar_creado` + `mtime_date`), no copia: fecha del
  slug de `_origen`, `date:` del fichero al que enlaza, mtime de `_pendientes.md`. Sin escribirlo,
  un enrich posterior pondria un `_creado` y el id dejaria de ser canonico. Dos diferencias con
  enrich: los items con sangria (enrich los salta; adopt y repair-dualwrite no) y un `_id:p-…_` mal
  espaciado (enrich lo da por id y no lo toca; adopt lo reespacia). El id se calcula sobre la
  linea YA con su `_creado` insertado, como en enrich: con un `_origen:` que no va detras de una
  raya, el `— _creado:` insertado se lleva como metadato el texto que le sigue.
- Crea la fila de Tier 3 que falte, con la prioridad de la seccion. Tambien en el replay, por si
  la pasada murio entre los dos escritos.
- Guarda contra la actualizacion perdida: el evento lleva la linea VERBATIM y el compactador solo
  casa por ella, espacios incluidos. Si otra sesion la cambio o la cerro, se salta con aviso; no
  hay cuarentena ni perdida, y un `--todas` grande no se cae por una linea.
- Duplicados: dos lineas con el mismo id canonico (mismo texto, creado y origen), o una linea sin
  id que repite un pendiente que ya lo tiene, son el mismo pendiente. Se niegan; `--colapsar` deja
  una y guarda cada copia entera en `.journal/adopt-colapsados.log`. Mismo texto con otro creado u
  origen da otro id y se adopta normal.
- Un `_id: p-<10 hex>_` mal espaciado (`_id:p-…_`) es un id que repair-dualwrite y enrich ya
  reconocen y `find_id_line` no: adopt lo reespacia y CONSERVA ese id, que puede estar citado.
  Cualquier otro `_id:` (8 hex, o prosa) no se toca, como hace enrich: el canonico va al final.
- Si una fila mensual escrita a mano ya lleva el id pero no al final de la celda, adopt no anade
  otra: avisa (resolve no la encontrara, ver Known).
- La cuarentena `unknown-id` de `pendiente.update` sugiere adoptar la linea. `checkpoint-3t` (Step
  3a) y `triage-3t` lo explican.

### Fixed
- `enrich-memory.py --only creado` escribia tal cual una fecha imposible del slug de `_origen`
  (`sessions/2026-02-30-x` daba `_creado: 2026-02-30_`), o de la `date:` del fichero enlazado, y
  eso revienta a quien la parsea (triage-scan, expire-pendientes). Ahora pasa al siguiente recurso.
  La derivacion vive en `derivar_creado`, que tambien usa adopt.

### Tests
- `test-pendiente-adopt.sh` (50 asertos): igualdad con enrich (con un mtime viejo, para que el
  respaldo de la fecha no se confunda con hoy), update y resolve tras adoptar, `ids_invented=0`,
  `--fix-ids` no toca nada, adopt y update en el mismo compactado, replay idempotente, linea
  cambiada (tambien por un espacio), duplicados con y sin `--colapsar`, selectores, `_id:` raros,
  fila mensual a mano que cita el id, payload incoherente. Nueve mutaciones ad hoc la tumban
  (creado, guarda, mtime, `_id:` raro, duplicados, Tier 3, coherencia, fecha imposible, fila que
  cita el id).

### Known
- Un `_id:` no canonico que ya tuviera fila en Tier 3 deja esa fila huerfana: adopt crea la del id
  canonico. `--colapsar` guarda la copia entera pero no la seccion de la que salia.
- `find_monthly_row` toma el ULTIMO `_id:` de la celda de texto (la forma que escriben add y adopt).
  Una fila escrita a mano con el id propio y despues la cita de otro no la reconocen add, update ni
  resolve; adopt la detecta y no duplica, pero no la arregla. El criterio no cambia aqui.

## [2.57.2] - 2026-10-14
Origen: goalspec 0.55.0+ deja de negar el borrado de una carpeta mktemp propia, pero solo si el
comando es exactamente `rm -rf <ruta absoluta literal>`. De 7 negaciones medidas en el Step 0b, 4
encadenaban el `rm -rf` con comandos de Step 3-pre y 3 usaban `"$RD"`.

### Changed
- **Step 0b de `/checkpoint-3t` pide el borrado de `RECOVER_DIR` en su propia llamada Bash.** Las
  dos frases (caso `recover=0` y punto 5) piden `rm -rf <ruta>` con la ruta literal que imprimio
  `RECOVER_DIR=`: sin variable, comillas, glob ni redireccion, y sin otro comando antes o despues.

## [2.57.1] - 2026-10-14
Origen: el CI de 2.56.1 salio rojo en Windows (macOS y Linux verdes). El caso del issue #11 seguia
dando `commit-fallo` alli, y la prueba de worktree de `test-checkpoint-commit.sh` caia tambien.

### Fixed
- **El filtro de rutas ignoradas de `checkpoint-commit.py` no veia nada en Windows.** Le pasaba las
  rutas a `git check-ignore --stdin` separadas por `\n` desde Python en modo texto, y en Windows
  ese modo escribe `\r\n`: git leia `memory/.journal/applied\r`, que no casa con ningun patron.
  Medido en un CI de diagnostico en Windows (git 2.55.0.windows.5): desde bash la ruta salia
  marcada; desde Python, `check-ignore` salia rc=1 con la salida vacia, y el `git add` real fallaba
  con "The following paths are ignored". El fallo ya estaba en el filtro de antes de 2.56.1; solo
  pasaba de largo porque la unica prueba de rutas ignoradas tenia la ruta ignorada al final de la
  lista, sin `\r`. Ahora va con `-z` (rutas separadas por NUL, sin traduccion y sin comillas).
- El `commit-fallo` de Windows mostraba un aviso de fin de linea (`LF will be replaced by CRLF`)
  como motivo: el script imprime la ultima linea de stderr, y git escribe esos avisos despues del
  error real. No se cambia aqui; queda anotado para leer bien el proximo `commit-fallo`.

### Tests
- `test-checkpoint-commit.sh`: la seccion del issue #11 usaba `$TMP/r4`, el mismo directorio que la
  seccion de worktree, que entonces reutilizaba ese repo (`re-init`) y en Windows caia. Ahora usa
  `$TMP/applied-issue11` y variables propias.
- No hay mutacion para `-z`: el fallo solo existe en Windows, y en macOS/Linux una mutacion que lo
  quite no tumbaria nada (el arnes la daria por vacua). Lo vigila el job de Windows del CI.

## [2.57.0] - 2026-10-13
Origen: p-b282a8cfc4. El usuario decidio el 2026-10-13 la regla del hilo de pendientes sobre la medicion
de `research/hilo-pendientes-relacionados-medicion` (este repo y otro proyecto, 2026-09-01..10-13).
El paso elegido ya era el de mayor prioridad en 86-90 % de las sesiones. Lo que se perdia era lo
demas: el paso recibido que no se cerraba se caia del snippet siguiente y no volvia (8 casos), los
hermanos se separaban (61 de 119 sesiones) y la linea de afines de 2.55.0 dependia de
`_relacionado`, que estaba en 3 de 617 pendientes.

### Added
- **(1) Liga al nacer.** `journal-emit.py --type pendiente.add` liga solo el pendiente nuevo a los
  ids del `Proximo paso` que la sesion recibio en su snippet `Retomamos:` y lo avisa por stderr. El
  agente no decide nada. Lee el sello de la ficha de `--origen` o, si todavia no hay sello, la
  transcripcion de `CLAUDE_CODE_SESSION_ID` (o `--transcript`). La transcripcion solo cuenta si la
  ficha existe, no esta sellada con otro `session_id`, su fecha cae dentro de la transcripcion y la
  transcripcion la escribio (Write, Edit o un Bash que redirige a `.../sessions/<ficha>`; leerla no cuenta). Vale
  tambien con `--transcript` y en stamp-hilo.py.
  Asi `/backfill-3t` y las pruebas no heredan el snippet de la sesion donde corren.
- **`bin/stamp-hilo.py`** (checkpoint Step 5c-bis): lee una vez el primer mensaje de la
  transcripcion y sella en el frontmatter de la ficha `hilo_paso`, `hilo_heredados`
  (los ids del paso, de la linea de extras y de `quedan N`) y `hilo_saltos` (cuantas sesiones
  seguidas lleva cada heredado sin ser el paso). Quita el envoltorio `<pasted_content>` y lee cada
  campo hasta la siguiente etiqueta o linea en blanco. `print-como-retomar.py` y `checkpoint-audit.py`
  leen solo el sello, porque el hook de cierre los vuelve a correr en otro entorno.
- **(2) El hilo** (`pendientes_afines.hilo`): lo recibido, lo nacido en la sesion (`_origen`) y el
  paso que escribe la ficha, cerrado por `_relacionado` en las dos direcciones y sin limite de
  distancia. Por `plan-…` da un solo salto, para que un plan grande no meta el backlog entero. Solo
  entra lo que se puede hacer hoy (sin `_bloqueado`, sin `_revisar` de hoy o futuro, sin fecha
  futura en el texto). `pendientes_afines.py FICHA --hilo` lo imprime en orden para el Step 8.
- **(3) Orden y `snippet.hilo`.** Primero va la prioridad. En empate va el nuevo antes que el
  heredado, salvo el heredado con `hilo_saltos` de 2 o mas, que va primero. `checkpoint-audit.py`
  marca SALTADO en `snippet.hilo` un `Proximo paso` cuyo primer id sea de menor rango (prioridad,
  grupo).
  Entre dos del mismo rango elige el agente. El caso 1 (plan activo citado) va antes que el hilo.
  Solo aplica a fichas desde el 2026-10-13.
- **(4)** El paso recibido que no se cerro sigue en el hilo como heredado, aunque nada lo ligue.
- **(5) Extras y `quedan N`.** La linea `Si ese paso es corto, suma…` sale del hilo: hasta 2 fuera
  del paso, Alta > Media > Baja, y la Baja solo cuando no queda Alta ni Media. Debajo va `quedan N en
  el hilo: <ids>` con el resto. Esa linea la lee el sello de la sesion siguiente.

### Changed
- Step 8, escalera del `Proximo paso`: el caso 2 es "el primero del hilo" y absorbe el caso 3.
  Step 3b explica la liga automatica.
- `tools/run-tests.sh` quita `CLAUDE_CODE_SESSION_ID` antes de correr las suites.

### Tests
- `test-hilo-pendientes.sh` (37 asertos), una seccion por pieza. Cada una entra por un script que
  ya existia (journal-emit, print-como-retomar, checkpoint-audit), mas stamp-hilo. Contra 2.56.1
  salen 29 de 37 en rojo. Los 8 que pasan son controles negativos (algo que no debe pasar y que
  tampoco pasaba antes: sin `Retomamos` no hay liga, el suelto no entra, etc.). Contra 2.57.0, los
  37 en verde.
- `test-pendiente-relacionado.sh` seccion B: la ficha es de otra sesion que la de origen de sus
  pendientes, porque lo nacido en la sesion ya entra al hilo por haber nacido ahi.
  `test-checkpoint-close-guard.sh`: el Alta de la memoria de prueba nace en una sesion previa, porque
  si no el hilo agregaria una linea que las respuestas reales de 2.32.0 no traen.
- `tools/mutation-check.sh`: 19 casos nuevos con 18 mutaciones (`m_hilo.py`), al menos uno por pieza, y 3 de
  `m_relacionado.py` reescritas para el codigo nuevo.

### Limites
- En el checkpoint, sin `CLAUDE_CODE_SESSION_ID` (variable no documentada) no hay sello ni liga (el
  Step 5c-bis no corre stamp-hilo.py, y journal-emit no encuentra la transcripcion). El hilo queda
  en lo nacido en la sesion y lo ligado al paso. `--transcript` da la ruta a mano y pasa por la
  misma guardia de ficha y fecha.
- `snippet.hilo` toma como id del paso el primero que cita la linea `Proximo paso:`.
- `hilo_saltos` cuenta "no fue el paso", no "perdio un empate". Solo cambia el orden dentro de la
  misma prioridad.
- Falta medir si `quedan N` hace que los pendientes vuelvan (lo pide p-b282a8cfc4).

## [2.56.1] - 2026-10-13
Origen: issue #11. En una memoria con `.journal/applied/` versionado desde antes de que su
`.gitignore` lo ignorara (checkpoints de antes de 2.23.0), `checkpoint-commit.py` salia siempre
`COMMIT skip=commit-fallo hint: ... advice.addIgnoredFile false` y el checkpoint no se commiteaba.

### Fixed
- **El filtro de rutas ignoradas de `checkpoint-commit.py` ve un directorio ignorado con archivos
  versionados.** `git check-ignore` sin `--no-index` no lo marcaba (tiene contenido en el indice),
  y `git add -- .journal/applied` salia 1 y abortaba el commit entero. Ahora usa `--no-index`. Pero
  `--no-index` tambien marca un archivo versionado que casa con un patron (anadido con `git add
  -f`), y `git add` si lo acepta: solo se quita la candidata con la que `git add -n` falla. `git add
  -n` tambien toma `.git/index.lock` (sale 128 con el candado de otro proceso), asi que espera igual
  que el commit; si el candado no se suelta, la ruta se queda y el commit sale `index-lock`.
- No toca datos: los archivos viejos de `applied/` siguen versionados y sin cambios en el commit.
  Sacarlos del indice (`git rm --cached -r .journal/applied`) lo decide cada instalacion; al hacer
  pull, ese commit borra esos archivos de la copia de trabajo de las otras maquinas.

### Tests
- `test-checkpoint-commit.sh`, seccion `applied/ versionado de antes de ignorarse (issue #11)`: 8
  asertos (commitea, no sale `commit-fallo`, entran el pendiente y `pending/`, nada de `applied/`,
  solo esos dos archivos, un archivo versionado que casa con un patron sigue entrando, y lo mismo
  con un `index.lock` ajeno durante el filtro). Antes del arreglo la primera version de la seccion
  salia FAIL en todo lo que miraba el commit, con el mismo mensaje del issue.
- `tools/mutation-check.sh`: tres mutaciones (`m_commit_ignoradas.py`), una por pieza del arreglo
  (sin `--no-index`, sin la prueba con `git add -n`, sin esperar al candado).

## [2.56.0] - 2026-10-13
Origen: el usuario recibio en otro proyecto snippets de cierre que mandaban a la sesion siguiente a hacer
algo que solo se podia hacer otro dia. Dos casos del 2026-10-13: (1) `Proximo paso: Fase actual: 1 —
… APLICADOS; falta medir. El 2026-10-14 despues de las 11:51 UTC: medir el respaldo…`; (2) la linea de
afines sumo un pendiente Alta (revision a 24 h desde el 2026-10-14) y otro (va despues de
esa revision), y el agente que retomo dijo que ninguno se podia hacer ese dia. Una revision de las
fichas de ese proyecto (privadas, no estan en este repo) encontro mas pasos con fecha futura en el
texto y muchos que empezaban por `Fase actual: N — <estado>` en vez de por la accion.

### Fixed
- **La linea de afines ya no suma un pendiente que espera una fecha futura sin `_revisar`.**
  `pendientes_afines.fecha_futura`: una fecha `AAAA-MM-DD` posterior a hoy en el texto del
  pendiente lo excluye, salvo un plazo ("antes del", "a mas tardar", "vence", "limite", "plazo") o
  el final de un rango que ya empezo ("del <pasada> al <futura>"). No toca fechas pasadas ni fechas
  dentro de un slug (`2026-10-14-algo`, `backup_2026-10-14_x`); un timestamp (`…T09:00Z`) si cuenta. Es un chequeo de formato; el campo `_revisar` sigue
  siendo la via principal.
- **`checkpoint-audit.py` (`snippet.proximo_paso`) marca `SALTADO` un `Proximo paso` con fecha
  futura** respecto a la ficha, con la misma funcion, en los casos 1-3. Antes el caso 1 (`Fase
  actual: …` con plan enlazado) no tenia que citar un id, y los chequeos de `_revisar` y
  `_bloqueado` solo miran ids citados: sin id no habia nada que chequear, y el caso (1) pasaba.
  `ninguno …` y `nada accionable …` siguen pasando, pero si nombran una fecha futura tiene que
  haber un pendiente abierto con `_revisar` en esa fecha ligado al paso: citado en la linea, o como
  `_id` del `Retomamos:` del bloque de calendario de esa fecha en la ficha (o su linea `ya agendado
  para`). Sin eso, el trabajo de ese dia no llega a ningun calendario.
- **El caso 1 empieza por la accion, no por `Fase actual: N — <estado>`.** La fase ya va en
  `Retomamos:`. El audit reconoce el caso 1 por el `plan-<slug>` enlazado y `active` (fila de
  `_plans-index.md` o `status:` del plan) que cita la linea, y
  marca `SALTADO` el prefijo `Fase actual:` en fichas desde el 2026-10-13 (`DESDE_PASO_ACCION`;
  las viejas siguen valiendo).

### Changed
- **Step 8, caso 1:** la variante de fecha futura ya no exige que la accion sea "integramente
  esperar": basta con que espere una fecha. Ese trabajo se registra con `--revisar <fecha>` y su
  recordatorio de calendario lleva en `Comprueba:` lo que el snippet habria dicho; el snippet dice
  `ninguno — … bloqueada hasta <fecha>` u otro paso accionable hoy.
- **Plantilla `## Estado` del plan:** `Proxima accion` ya no invita a poner "fecha si ya se acordo";
  si espera una fecha, va en `AAAA-MM-DD` y con pendiente `--revisar`.

### Limites conocidos
- Una espera sin fecha ISO ("manana", "14-oct", "despues de esa revision", como otro) no
  la ve ningun chequeo: depende de que el pendiente nazca con `--revisar` o `_bloqueado:`.
- Un pendiente que cita una fecha futura solo como contexto, sin ser plazo, queda fuera de los
  afines (falso positivo aceptado).
- En el audit, un plazo escrito despues de la fecha ("2026-09-25 es fecha limite", "caduca el
  2026-11-01 como tarde") o una fecha futura dentro de un comando (`--since …`) tambien marca
  `SALTADO`: obliga a reescribir la linea, no rompe nada.
- El caso 1 se reconoce por citar un plan enlazado y activo, asi que un paso sin `_id` que solo
  menciona un plan activo enlazado ya no da "no cita el `_id`". Sobre las 133 fichas de este repo,
  el veredicto de `snippet.proximo_paso` no cambia en ninguna respecto a 2.55.0.
- Que el `Comprueba:` del recordatorio lleve lo que el snippet habria dicho es una instruccion de
  Step 8, no un chequeo: el audit comprueba que el recordatorio (o el `_revisar`) exista para esa
  fecha, no lo que dice.

## [2.55.0] - 2026-10-13
Origen: el usuario pregunto (via `/goalspec:interview`) si los pendientes se relacionaban para volver
en el snippet `Como retomar` y si la jerarquia de planes padre/hijo/hermano funcionaba. Medido
sobre las 8 ultimas fichas de este repo y de otro proyecto con el plugin: el `Proximo paso` elegia el Alta en
4 de 5 sesiones con Alta y Medias (la quinta, 2026-10-08, lo saco a proposito: tenia `_revisar`
futuro y salio como recordatorio), pero los Medias que una sesion dejaba no volvian a ningun
snippet salvo que vencieran (`p-f667380493`, `p-95d33b9363`, `p-b0b80cfb23`, `p-564b0bdc82` nunca
volvieron). Los pendientes no tenian ningun campo de relacion, y el snippet llevaba un solo item.

### Added
- **Campo `_relacionado:` en los pendientes.** `journal-emit.py --type pendiente.add
  --relacionado p-…|plan-<slug>` (repetible) y el evento nuevo `pendiente.relate --id …
  (--relacionado X… | --sin-relacion)` para ligar uno que ya existe. Solo formas cerradas (id o
  slug de plan); el emisor rechaza otra cosa y el compactador la cuarentena. Va en la linea de
  Tier 2, no en la fila mensual (igual que `_bloqueado:`); no cambia el id; `pendiente.update` lo
  conserva. Las 7 expresiones que despojan metadatos y `META_START_RE` llevan la clave nueva.
- **Afines en el snippet.** `print-como-retomar.py` mete tras `Proximo paso:` la linea `Si ese
  paso es corto, suma en la misma sesion: …` con hasta 2 pendientes Alta/Media abiertos ligados
  al paso en cualquier direccion (el candidato cita el ancla, el ancla cita al candidato, o los dos
  citan el mismo plan) y de cualquier sesion. Excluye bloqueados, `_revisar` futuro o de hoy (esos
  ya tienen calendario o la capa 🔔). Alta antes que Media; dentro, el mas viejo. Se calcula en
  vivo desde `_pendientes.md` (`bin/pendientes_afines.py`); el hook de cierre ya exige cada linea
  que imprime el script. No decide si el paso es "corto": ningun campo lo dice.
- **`bin/plan-siguiente-hermano.py`.** Dado el plan hijo que cerro, devuelve el hermano abierto
  que sigue por el orden de `## Sub-planes` del padre (`SIGUIENTE`), o `SIN-ORDEN`, `NINGUNO`,
  `SIN-PADRE`. Acepta `[[plans/plan-x]]` y `[[plans/plan-x.md]]` en la tabla. Hace mecanico el cruce indice/tabla que Step 5 pedia hacer a mano desde 2.25.1.
- **Templates.** Step 3b dice cuando poner `--relacionado` (sin preguntar: es un dato); Step 3a
  liga con `pendiente.relate` un still-open que va con el trabajo de la sesion; Step 5 y Step 8
  caso 1 usan el selector de hermanos y citan `plan-<slug>` en `Proximo paso`.

### Verified (sin cambio)
- **Padre/hijo funciona.** Las dos filas de `_plans-index.md` de este repo sin la anotacion
  `(fase de plan-puerto-vps)` (`bloque-a`, `puerto-vps`, sesion `[[sessions/x]]`, sin fichero de
  plan) son restos de una corrida a mano de `test-plan-parent.sh` contra la memoria real el
  2026-09-14, antes del commit de 2.25.0. Reaplicado el mismo evento sobre una copia, el compactador actual
  escribe la anotacion. No hay uso real de la jerarquia todavia (0 tablas `## Sub-planes`).

### Tests
- `test-pendiente-relacionado.sh` (51 asertos, uno de ellos una matriz de 96 combinaciones slug × terminacion): campo, relate, update, cuarentena, afines por
  direccion, plan, exclusiones, orden, tope, y hermanos. `test-pendiente-update.sh` caso 16 cuenta
  la cadena nueva. `tools/mutaciones/m_relacionado.py`: 10 mutaciones en `mutation-check.sh`.
  `test-checkpoint-audit.sh`: un id que solo aparece en `_relacionado:` de una linea de `##
  Pendientes` no cuenta como reconciliado en Step 3a.

### Fixed
- **`checkpoint-audit.py` (Step 3a):** el conteo de reconciliados sacaba todo `p-…` de las lineas
  de `## Pendientes`; con una linea de Tier 2 copiada a la ficha, los ids de su `_relacionado:` se
  daban por revisados. Ahora esa cola se quita antes de contar.
- **Slugs que terminan en `-`, `.` o `_`, y citas `plan-x.md.`:** el emisor acepta esos slugs, y la
  linea de afines y el selector de hermanos los leian mal (cada uno con su propia copia de la
  logica). Ahora los dos usan `lecturas_plan()` de `pendientes_afines.py`: todas las lecturas que
  salen de quitar, en cualquier orden, un signo final o un `.md` final.


## [2.54.1] - 2026-10-10
Origen: p-ea8992fa7e. Un segundo `/checkpoint-3t` en la misma sesion sobre la misma ficha daba
falsos SALTADO. Medido el 2026-10-09: de 74 checkpoints posteriores al primero de su sesion, 6
editaron la ficha y 0 la reescribieron.

### Fixed
- **Re-checkpoint que edita la ficha:** las decisiones del primer checkpoint citan preguntas de su
  turno, y el hook de cierre solo contaba las del turno actual, asi que las reclamaba en
  `pendientes.candidatos_pregunta`. Ahora suma las preguntas de cada turno de la sesion que corrio
  `/checkpoint-3t`. Las preguntas de un turno sin checkpoint siguen sin contar.
- **Mismo encabezado en dos checkpoints:** `checkpoint-audit.py` cuenta los encabezados como
  multiconjunto: cada pregunta cubre una decision. Antes la segunda decision que citaba `Rama`
  caia en "ya la cita otra decision" aunque hubieran llegado dos preguntas `Rama`.
- **Re-checkpoint que reescribe la ficha** (arreglo minimo, sin prueba en rojo): el `corrige` de
  `pendientes.candidatos` y Step 3b mandan editar la ficha, no reescribirla, y recuperar las
  lineas `guardado` del checkpoint anterior antes de cerrar nada como `abandoned`. Limite: el audit
  sigue sin ver una linea `guardado` que se perdio al reescribir; lo dice el `corrige`, no lo
  arregla.

### Tests
- `test-checkpoint-close-guard.sh`: re-checkpoint editado, mismo encabezado en dos checkpoints, y
  una pregunta de un turno sin checkpoint que no cubre una decision. `test-checkpoint-audit.sh`: CQ6.
- `tools/mutaciones/m_candidatos.py`: `repetida-por-conjunto`, `guard-solo-este-turno`,
  `guard-turno-sin-checkpoint`; `pregunta-repetida-pasa` re-anclada.


## [2.54.0] - 2026-10-09
Origen: una sesion de otro proyecto propuso en Step 3b tres cosas que eran omisiones del
propio agente (una rama remota sin borrar, la fila de un plan sin actualizar, un script de medicion
sin commitear), las tres con `No guardar` recomendado y una con "lo puedes correr tu cuando
quieras". Ni pendiente ni descarte servian: el agente podia hacerlas en minutos.

### Added
- **`/checkpoint-3t` Step 3b: opcion `Hacerlo ahora`.** Se ofrece cuando el agente lo puede hacer
  en esta sesion, no espera a nadie y es chico; en ese caso se recomienda por encima de `No
  guardar`, y el agente ya no puede recomendar "lo puedes correr tu" para algo que puede correr el.
  Si la accion no tiene vuelta atras, la pregunta dice que comando va a correr. El agente lo hace
  dentro de Step 3b, antes de compactar, y la linea de la ficha queda `decision: hecho
  _verificado: <evidencia>_`. Si no lo puede terminar, se vuelve pendiente (`decision: guardado
  p-… (no se pudo hacer ahora: <motivo>)`). Sin pantalla no se ofrece. `/backfill-3t` 3d no la
  ofrece: esa sesion ya termino.
- **`pendientes.candidatos_pregunta` liga cada decision a su pregunta.** Hasta 2.53.1 bastaba un
  modal con una sola pregunta, sobre cualquier cosa, para que pasaran varias decisiones. Ahora cada
  linea decidida de `## Candidatos a pendiente` cita el encabezado de su pregunta (`pregunta:
  <encabezado>`). `checkpoint-close-guard.sh` cuenta las preguntas (no los modales) de cada
  `AskUserQuestion` que llego al usuario y pasa sus encabezados; `checkpoint-audit.py` marca
  `SALTADO` si hay menos preguntas que decisiones, si una decision no cita `pregunta:`, si cita un
  encabezado que no llego al usuario, o si dos decisiones citan el mismo. Sin los datos del hook
  (Step 7a) solo cuenta. Limite: no ve una decision que cita por error el encabezado de otra
  pregunta que si llego al usuario; eso exigiria juzgar si el texto de la pregunta describe al
  candidato. Un revisor externo lo considero bloqueante; se publica con el limite declarado, por
  decision del autor. Asertos CP6-CP7 y CQ1-CQ5, tres del hook; mutaciones `guard-cuenta-modales`,
  `menos-preguntas-que-decisiones`, `pregunta-sin-ligar`, `pregunta-repetida-pasa` y
  `guard-sin-encabezados`.
- **Por que dentro de Step 3b y no despues del checkpoint.** Medido el 2026-10-09 sobre los 495
  `/checkpoint-3t` de la maquina del autor (`tools/medir-trabajo-tras-checkpoint.py 2026-10-10T02:00`):
  en 137 (27%) el usuario pidio otra cosa despues del checkpoint y en 116 (23%) siguieron 5 o mas
  llamadas a herramientas; en otros 91 (18%) su primer mensaje fue sobre el checkpoint mismo; en 267
  (53%) no escribio nada mas. La clasificacion es aproximada (palabras clave) y no cuenta mensajes de
  otra sesion ni de un supervisor. Claude Code conserva unos 30 dias de transcripts (el mas viejo
  era del 2026-09-09), asi que el mismo comando da cifras algo distintas otro dia: una primera
  corrida del mismo dia dio 496 y 92. Lo hecho "despues" llega cuando la ficha, el commit (Step 6) y el
  audit (Step 7a) ya corrieron. El riesgo contrario no aparecio: de los 74 checkpoints que siguieron
  a otro en la misma sesion, ninguno reescribio con Write la ficha del primero (36 crearon otra, 6 la
  editaron, 32 no escribieron ficha): el riesgo de que un segundo checkpoint borre lo anotado por el
  primero no fue lo que decidio.
- **`checkpoint-audit.py` (`pendientes.candidatos`) acepta `decision: hecho`** y marca `SALTADO` si
  no trae `_verificado: <evidencia>_` (o trae el placeholder de la plantilla).
  `pendientes.candidatos_pregunta` cuenta `hecho` como decision que necesita una pregunta al
  usuario. Limite: el audit no mide si el candidato cumplia las tres condiciones de `Hacerlo
  ahora` ni que la pregunta nombrara un comando sin vuelta atras, ni que el texto de la pregunta
  describiera bien al candidato. 8 asertos nuevos (CH1-CH8) y 4 mutaciones en `tools/mutaciones/m_candidatos.py`.

## [2.53.1] - 2026-10-09
Origen: la primera corrida en vivo de 2.53.0. El usuario leyo "Ahora te propondre 8 candidatos a
pendiente" y pidio un texto que cualquiera entienda a la primera.

### Changed
- **`/checkpoint-3t` Step 3b y `/backfill-3t` 3d: como se presenta al usuario.** Una frase antes del
  primer modal ("De esta sesion salieron N cosas que podrian quedar como pendientes. Te las muestro
  para que decidas cuales vale la pena guardar.", con su forma en singular para una sola), sin la
  palabra "candidato" en lo que se le dice al usuario con palabras. El encabezado de cada pregunta
  dice de que se trata, no `Candidato N`. La opcion `Descartar` pasa a `No guardar` (en la ficha,
  `decision: descartado`; dicho en las dos plantillas). Las frases del reporte final de
  `/checkpoint-3t` (Step 7) y del informe de `/backfill-3t` tampoco dicen "candidato".
- **Lo que no cambia, por decision del usuario:** el bloque tecnico de Step 7a, que se pega tal cual,
  conserva sus claves internas, entre ellas `pendientes.candidatos`; y la ficha conserva
  `## Candidatos a pendiente` y `decision: descartado`. Los leen `checkpoint-audit.py` y el hook de
  cierre.

## [2.53.0] - 2026-10-09
Origen: el usuario vio que los pendientes se acumulan aunque cada checkpoint concilia los viejos
(154 abiertos en este repo). La causa principal: Step 3b abria un pendiente por cada cosa que
encontraba, tambien para cosas que no lo merecian. Desde esta version el agente propone y el
usuario decide.

### Changed
- **`/checkpoint-3t` Step 3b ya no crea pendientes por su cuenta.** Junta los candidatos con las
  mismas nueve categorias de antes y pregunta cada uno con `AskUserQuestion` (hasta 4 por modal, en
  tandas). Cada pregunta explica el candidato para alguien que no vio la sesion y trae la
  recomendacion del agente con su razon. Opciones: `Guardar (<prioridad>)`, `Guardar con otra
  prioridad`, `Descartar`. El agente no omite ningun candidato por su cuenta. Un modal cerrado sin
  respuesta descarta. Solo los guardados se emiten con `pendiente.add`. La conciliacion (Step 3a)
  no cambia.
- **Sin pantalla** (`AskUserQuestion` no disponible, o vuelve con un error que no es un rechazo
  del usuario; o `PAPERCLIP_RUN_ID` definido) no se emite nada: los candidatos quedan en la ficha
  como `sin confirmar`. La senal es la herramienta, no el modo: un `claude -p` con alguien
  contestando el modal no cuenta como sin pantalla.
- **Seccion nueva de la ficha: `## Candidatos a pendiente`**, una linea por candidato con
  `decision: guardado p-…`, `descartado` o `sin confirmar`. El siguiente checkpoint lee las 5 fichas
  mas recientes y no vuelve a proponer lo que el usuario ya descarto.
- **`## Bugs fixed` admite un tercer cierre, `_descartado: <decision del usuario>_`**, para un
  defecto abierto que el usuario decidio no registrar. Step 3b punto 9 pasa de "crear es
  obligatorio" a "proponerlo es obligatorio, guardarlo lo decide el usuario".
- **`/backfill-3t` paso 3d** pregunta igual antes de emitir; sin pantalla no emite.
- Los textos de `checkpoint-audit.py`, Step 8, `pre-compact.sh`, `print-research-recomendaciones.py`
  y la revision del cierre de `checkpoint-close-guard.sh` que mandaban crear un pendiente ahora mandan
  proponerlo.

### Added
- **`checkpoint-audit.py` `pendientes.candidatos`** (fichas desde 2026-10-09): `SALTADO` si una
  linea no lleva decision, si un `guardado` no trae un id que exista, si un pendiente abierto nacido
  en la sesion no sale como `guardado`, si `## Bugs fixed` trae mas `_descartado:` que candidatos
  `descartado`/`sin confirmar`, o si falta la seccion habiendo algo de eso que decidir (una ficha de
  otro flujo sin pendientes nuevos no la necesita). `_descartado:` cuenta como cierre en
  `bugs.cierre` y en `snippet.ninguno_defecto`.
- **`pendientes.candidatos_pregunta`**: el hook de cierre cuenta los `AskUserQuestion` del turno del
  checkpoint que llegaron al usuario: respondidos, o rechazados por el (Claude Code los devuelve con
  `The user doesn't want to proceed with this tool use`; un modal cerrado es una decision:
  descartar). Un error con otro texto (llamada mal formada, sin pantalla) no cuenta. Los pasa como
  `--preguntas-usuario`. Una decision
  `guardado`/`descartado` sin ninguno sale `SALTADO`. Limite: mide que hubo una pregunta, no que
  cubriera cada candidato.
- La revision del cierre (`checkpoint-close-guard.sh`) ya no pide cubrir con un pendiente un
  hallazgo que el usuario descarto: lo lista como "no cuenta como falta".
- 22 asertos en `test-checkpoint-audit.sh`, 6 en `test-checkpoint-close-guard.sh` y 10 mutaciones
  (`tools/mutaciones/m_candidatos.py`).

## [2.52.1] - 2026-10-07
El CI de 2.52.0 salio rojo en las tres plataformas.

### Fixed
- **Windows: los scripts de Python no resolvian el worktree.** `memhome.py` llamaba a `bash` por su
  nombre, y en Windows CreateProcess busca primero en System32 y da con el bash de WSL, que no ve las
  rutas de Windows: los eventos del journal volvian a caer en el worktree. Ahora usa el `bash` del
  PATH (`shutil.which`) y le pasa la ruta con `/`. Sin bash en el PATH, nada cambia.
- **Windows: rutas en dos formas.** `memory-home.sh` devuelve la ruta en la forma del shell (`/c/...`,
  con `cygpath`), que es la que comparan los hooks con `$PWD`; `memhome.py` pide la de Python
  (`C:/...`). `checkpoint-commit.py` le da a git solo rutas relativas al repo y con `/`, que es como
  git las devuelve: con absolutas, `check-ignore` y `--listar` no casaban en Windows.
- **Windows: rutas con acentos.** `memhome.py` leia la salida de `memory-home.sh` con la pagina de
  codigos de Windows (cp1252) y bash escribe en UTF-8: `Migración` volvia como `MigraciÃ³n` y
  `checkpoint-commit.py` salia `skip=sin-memoria`. Ahora lee en UTF-8, igual que las llamadas a git de
  `checkpoint-audit.py` (`git_memoria`), que tenian el mismo patron.
- **La prueba de "no pisa lo que otro preparo"** era una carrera real con un proceso de fondo: verde
  en local, roja en CI. Ahora el otro proceso entra por un gancho de prueba
  (`_CHECKPOINT_COMMIT_ANTES_DE_DESHACER`) justo en el hueco entre el fallo y la restauracion; con la
  guarda quitada, la prueba falla.

## [2.52.0] - 2026-10-07
Origen: otra sesion midio, a pedido del usuario, que con varias sesiones en un
mismo checkout el Step 6 de `/checkpoint-3t` (`git add memory/` + commit) mete en su commit archivos
de las otras. En una instalacion real (2026-10-06) un solo commit de checkpoint metio 19 archivos ajenos (fichas de sesiones vivas, colas
de Step 8 de sesiones viejas, un plan de otra sesion). Del 28-sep al 6-oct, 26 de 125 commits con
fichas llevaron fichas de otras sesiones. Banco f9d (100 ordenes al azar x 3 sesiones, eventos y
compactador reales): 6,4 archivos de otra sesion por corrida, en 100 de 100. Y con worktrees la
memoria quedaba partida: con `EnterWorktree` los hooks reciben `CLAUDE_PROJECT_DIR` = principal y el
checkpoint escribia `memory/` relativo al worktree.

### Changed
- **Step 6 commitea solo lo de su sesion** con `bin/checkpoint-commit.py`: `git add -- <rutas>` +
  `git commit --only -- <rutas>`. De `sessions/`, `plans/`, `research/` y `handoffs/` entra solo la
  ficha y los plans/research que la ficha enlaza; el resto de `memory/` (indices, `learnings/`,
  `pendientes/`, `.journal/`) es compartido y entra entero. `--only` porque el indice de git tambien
  es compartido: con `git add` de rutas propias y `git commit` sin rutas el banco dio 2,7 ajenos por
  corrida. Corre en el repo que contiene la memoria, bajo el candado del compactador si lo consigue en
  10 s (si no, commitea igual e imprime `AVISO candado-ocupado`), y reintenta ante `.git/index.lock`.
- **Step 8f: commit de la cola.** El snippet `## Como retomar`, los recordatorios y el hash de Step 6
  se escriben despues del commit y hasta ahora nadie los commiteaba (8 decia "no agregues git commit
  aqui"); los barria el siguiente checkpoint de otra sesion. Ahora la sesion los commitea con el
  mismo script. El hash de Step 6 sigue siendo referencia adelantada en su commit y entra en el de
  la cola.
- **Una memoria por repo con worktrees.** `bin/memory-home.sh`: en un worktree enlazado, la memoria
  es la de la misma carpeta dentro del worktree PRINCIPAL (si existe; si no, nada cambia). Vale para
  las dos formas de entrar: `EnterWorktree` y lanzar `claude` dentro del worktree. Los hooks leen
  `MEMORY_PROJECT_DIR` (nuevo, de `resolve-project-dir.sh`); `CLAUDE_PROJECT_DIR` no cambia. Step 0
  del checkpoint imprime `MEMORY_DIR=<ruta absoluta>` en un worktree. Opt-out:
  `memoria_worktree=propia` en `memory/.memory-config`. Se descarto memoria por worktree: el banco
  mide 10 archivos en conflicto por fusion de ramas, y con `merge=union` numeros de regla repetidos
  en 100 de 100 corridas.
- `checkpoint-audit.py`: `git.commit_solo_propio` (el ultimo commit de la ficha no trae fichas,
  planes ni research de otra sesion) y `git.ficha_sin_commitear` separa lo propio (SALTADO si la
  ficha no esta en ningun commit), lo compartido y lo de otras sesiones (POR-DISEÑO: no se barre).
  Mide en el repo que contiene la memoria, no en el cwd.
- `/consolidate-3t` y `/migrate-learnings-3t` commitean con `checkpoint-commit.py --solo-compartidos`;
  `/save-learning` con `git commit --only -- <rutas>` en el repo de la memoria.
- **Los scripts de Python tambien resuelven el worktree** (`bin/memhome.py`, llama a `memory-home.sh`):
  `journal-emit.py`, `journal-compact.py`, `expire-pendientes.py` y `triage-scan.py` sin
  `--memory-dir`, o con un `--memory-dir` que apunta a `<worktree>/memory`, usan la memoria del
  principal. Sin esto (adversario, ronda 1) el `session.add --commit` de Step 6 salia 1 desde un
  worktree con memory/ ignorada, y con memory/ versionada el evento caia en la copia del worktree:
  `CLAUDE_PROJECT_DIR` llega vacia a las llamadas Bash del agente y el cwd es el worktree.
- **Cada `MEMORY_DIR="memory"` de las plantillas** (checkpoint, save-learning, consolidate,
  migrate-learnings, triage, enrich, backfill, migrate: 11) lleva detras una linea que lo cambia por
  la memoria del principal en un worktree. `test-memory-home.sh` lo comprueba por construccion.
- `checkpoint-commit.py`: rutas con acentos (`core.quotePath=false`; antes salia `sin-cambios` despues
  del `git add` y dejaba la ficha en el indice compartido), enlaces `[[../plans/x]]` y
  `[T](../plans/x.md)` (28 en fichas reales de una instalacion), y se para con un merge, rebase o
  cherry-pick a medias (`skip=operacion-en-curso`) antes de tocar el indice.
- **Que plan es "propio"**: solo los enlazados en las secciones `## Plans` y `## Research` de la ficha
  (donde Step 5 los pone). Un "ver tambien [[plans/plan-a]]" en otra seccion ya no se lleva el plan a
  medias de otra sesion (adversario, ronda 2; hay planes enlazados desde 2 o mas fichas en las 10
  instalaciones revisadas). Un plan que dos sesiones vivas registran a la vez es de las dos.
- **Un commit que falla deja el indice como estaba**: si `git commit --only` falla (un pre-commit que
  rechaza, una firma que falla, `index.lock` todo el tiempo), el script deshace en el indice lo que
  hizo SU `git add`: quita lo nuevo y repone, con el mismo blob, lo que otro ya tenia preparado (ronda
  3: restaurar solo los nombres dejaba el contenido nuevo en un indice ya preparado). Una entrada que
  otro proceso cambio despues de ese `git add` no se toca (ronda 4: la restauracion la pisaba).
- `/backfill-3t` commitea con `checkpoint-commit.py --solo-compartidos --propio <lo que creo>`. Ninguna
  plantilla ni comando hace ya `git add memory/` ni `git commit` sin rutas (la prueba lo comprueba
  sobre todos).
- **Bloque de worktree en cada comando que toca la memoria** (`/status-3t`, `/audit-3t`,
  `/backfill-3t`, `/consolidate-3t`, `/enrich-3t`, `/triage-3t`, `/migrate-learnings-3t`,
  `/save-learning`, `/migrate`, `/setup-memory`): imprime `MEMORY_DIR` y pide leer cada `memory/...`
  del archivo como esa ruta. `/status-3t` lee el journal de ahi; `/setup-memory` no crea una segunda
  memoria en un worktree.
- `memory-home.sh`: con un git anterior a 2.31, `rev-parse` devuelve `--path-format=absolute` como
  texto con exit 0; ahora se detecta y la carpeta queda sin cambios (antes un monorepo con git viejo
  tomaba la memoria de la raiz).

### Medido
- Banco f9d con una via nueva que llama al `checkpoint-commit.py` real en Step 6 y en 8f (100 ordenes
  al azar x 3 sesiones; copia del banco en un temporal, el original no se toco; corrido sobre el codigo
  final de esta version, con los eventos y el compactador de este mismo `bin/`): fichas y planes de
  otra sesion en un commit 0 (antes 6,4 por corrida, 100 de 100); propios sin commit al final 1,0
  (antes 2,8; el que queda es la cola vieja de la sesion del fixture, que nadie adopta a proposito);
  compartidos sin commit 0 (antes 1). El banco cuenta como "ajenos" 1,84 por corrida, y los 184 son
  `learnings/<tema>.md`: los escribe el compactador entero y bajo candado, y aqui son compartidos.
- `test-checkpoint-commit.sh` (52 asertos, 100 ordenes al azar sin un solo ajeno) y
  `test-memory-home.sh` (32). Con `memory_home` anulado en `resolve-project-dir.sh`, o con
  session-start leyendo `$CLAUDE_PROJECT_DIR/memory`, `test-memory-home.sh` falla.

### No cambia
- Las colas viejas ya en disco (de checkpoints anteriores a 2.52.0) no se adoptan: no se puede probar
  que su sesion termino. Quedan sin commit hasta que su sesion haga otro checkpoint o alguien las
  commitee a mano.
- Una sesion que ya corre con la plantilla vieja sigue con `git add memory/` hasta que se reinicie
  (la plantilla y los hooks se cargan al abrir la sesion).
- Limites conocidos: en Windows `memhome.py` llama a `bash`; si el primero en el PATH es el de WSL y no
  el de Git Bash, los scripts de Python no resuelven el worktree (los hooks si). No se probo en
  Windows: el CI de windows-latest no ha corrido sobre esta rama.

## [2.51.1] - 2026-10-07
### Fixed
- **`bin/test-learnings-migracion.sh` en Windows** (CI 37635413247: rojo solo en windows-latest, la
  suite y su arnes de mutacion). El python incrustado en la prueba abria los ficheros sin
  `encoding`, y en Windows eso es cp1252: leia la raya `—` de los fixtures como `0x97` y abortaba, o
  reescribia el fixture en cp1252 y los asertos siguientes veian otra cosa. Ahora abre en UTF-8 y
  escribe con `newline=""` (sin CRLF). Solo la prueba: `bin/learnings-migracion.py` ya abria todo en
  UTF-8.

## [2.51.0] - 2026-10-06
Origen: F7 del plan de ciclo de vida de los learnings. La F7 se hizo a mano en el repo del plugin
(enlazar cada linea del Quick Reference con su regla, escribir disparadores en esas reglas, revisar
correcciones por adicion y pares) y pasa a ser una capacidad del plugin que cada usuario corre en su
instalacion. El enlace no se puede deducir por titulo: en el corpus del plugin solo 11 de 162 lineas
del Quick Reference compartian titulo con su regla.

### Added
- **Marca de enlace `<!-- regla: <topic>#<N> -->`** al final de una linea del Quick Reference
  (`<topic>` solo si la regla es una vineta o su numero se repite en el topic; `ninguna` si la
  persona decide que no hay regla). Nunca un numero de linea. `learning.add --quickref` la escribe
  solo, porque sabe topic y numero. `learning.update --quickref-prefix QP --quickref-regla V` la
  escribe o la cambia en una linea vieja; el compactador comprueba que el destino exista, este vivo
  y no sea ambiguo, y si no, cuarentena.
- **`bin/learnings-migracion.py`**: `--estado` (los criterios de la F7: correcciones por adicion,
  pares fuertes, lineas enlazadas y con disparadores, retiros con nota), `--aviso`, `--candidatos`
  (las 6 reglas vivas mas parecidas de TODOS los topics para cada linea sin enlace, Dice-IDF),
  `--lote` (reglas sin disparadores por prioridad: enlazadas desde el Quick Reference, citadas en
  fichas de 30 dias, que nombran un comando o una ruta, el resto), `--aplicar-enlaces` y
  `--aplicar-disparadores` (emiten los eventos; lo que el journal no puede reescribir se rechaza
  antes de emitir, con el motivo) y `--decidir` (reglas que la persona deja sin disparadores a
  proposito; `memory/.migracion-learnings.json`).
- **`/migrate-learnings-3t`** (`templates/migrate-learnings-3t.md`) y la guia de los escritores de
  disparadores (`templates/guia-disparadores.md`, no es un comando). Un enlace se aplica solo si el
  candidato 1 y un agente juez coinciden, o si lo decide la persona. Disparadores solo en las reglas
  del Quick Reference salvo que la persona pida mas. Dice en el informe lo que no puede medir: el
  banco de recall vive en este repo, no en la instalacion.
- **`session-start.sh`**: una linea "MIGRAR-LEARNINGS: …" al agente y a la persona cuando hay lineas
  del Quick Reference sin enlace o menos del 90 % de las enlazadas con disparadores. No avisa por lo
  que el journal no puede arreglar (una linea o una regla tras un bloque de codigo o un comentario
  HTML, una marca rota en una linea asi). No en
  agentes de Paperclip.

### Fixed
- **`learning.update --quickref` borraba lo que la linea llevaba detras** y un replay de
  `learning.add --quickref` sobre una linea con comentario insertaba una linea duplicada. Medido con
  eventos reales sobre una copia antes de cambiar nada; ahora la marca se conserva y la idempotencia
  compara sin ella.

### Verificacion
- Reproduccion de la F7 con el script desde la copia de la memoria de este repo previa a la F7 (la
  tabla congelada de la F7 como juez, la entrada de disparadores de la F7 como escritor): el topic
  file sale identico al real salvo las dos reglas con el numero 63 repetido (fuera por diseno) y
  tres reglas posteriores; el Quick Reference identico; 95,0 % de lineas enlazadas con
  disparadores, igual que la F7; 0 cuarentenas; `--check-drift` rc=0.
- Candidatos (`--candidatos`, medido con la tabla de la F7 como verdad): la regla correcta estaba
  entre las 6 en 160 de 161 lineas de este repo y en 21 de 21 de una muestra etiquetada a ciegas en
  otra instalacion (27 topics); el candidato 1 acerto en 156 de 161 y en 18 de 21. Por eso el comando no enlaza con el candidato 1 solo.
- Banco de recall sobre copias de tres instalaciones, sin marca y con todo el Quick Reference
  marcado: los 32 casos dan el mismo detalle.
- `bin/test-learnings-migracion.sh` (nuevo, 63 asertos) y 16 mutaciones en
  `tools/mutation-check.sh` (`tools/mutaciones/m_learnings_migracion.py`).

## [2.50.0] - 2026-10-06
Origen: F6 del plan de ciclo de vida de los learnings. Fusionar, superar o corregir una regla seguia
siendo en parte una edicion a mano (traer el detalle de una regla a otra, `last_verified`, el Quick
Reference con `journal_strict=0`), y `/consolidate-3t` solo corria si alguien se acordaba: un
corpus de 400 reglas no tenia un solo marcador de retirada. El patron "corregir anadiendo" (una
regla nueva "Corrige regla 217: …" que deja viva la 217) seguia en tres corpus reales.

### Added
- **`bin/consolidate-aviso.py`**. Tres senales de que toca consolidar:
  - crecimiento: un topic tiene 15 reglas o mas desde la ultima `/consolidate-3t`, contado por el
    numero de regla mas alto (retirar reglas no lo esconde; un topic sin numeradas cuenta vinetas).
    El punto de partida lo guarda `memory/.consolidate-state.json`; sin ese fichero, o con uno
    roto, cuenta desde 0;
  - correcciones por adicion: una regla viva cuyo TITULO empieza por "Corrige regla N",
    "Correccion de la regla N" o "CORREGIDO". Solo el titulo y solo esas formas: el cuerpo no se
    juzga (ante la duda no avisa);
  - pares: dos reglas vivas del mismo topic con parecido >= 0,5, la medida y el umbral con que
    `learning.add` se niega sin `--decision` (`learning_vecinos.pares()`, IDF calculado una vez).
  Modos: `--aviso` (una linea o nada; sale 0 siempre), `--json` y `--pares` (para `/audit-3t` y
  `/consolidate-3t`) y `--guardar-estado`. Los pares son O(n^2) por topic y no corren al arrancar.
- **`session-start.sh`**: una linea "CONSOLIDAR: …" al agente y a la persona cuando hay crecimiento
  o una correccion por adicion viva. No en agentes de Paperclip. Medido: 0,08 s (3 corridas) sobre
  la memoria mas grande a mano, 551 topics y 3.213 reglas.
- **`learning.update --last-verified YYYY-MM-DD`**: pone `last_verified:` en el frontmatter del
  topic file. Solo avanza (una fecha igual o anterior no escribe, asi que un replay no la hace
  retroceder). Sin frontmatter, cuarentena: no inventa uno.

### Changed
- **`/consolidate-3t`**: todo cambio es un evento del journal. El detalle de B que se trae a A es
  `learning.update` de A; el Quick Reference, `learning.update --quickref-prefix/--quickref`;
  `last_verified`, `--last-verified`. Se quita la excepcion de `journal_strict=0`. El paso 0.5 suma
  los pares por topic y las correcciones por adicion; el paso nuevo 2b las resuelve:
  `learning.update` de la original con la correccion dentro y `learning.retire` de la correctora
  `--motivo superada --por <original>`. Una cuarentena se resuelve volviendo a emitir con el ancla
  de hoy, no a mano. El paso 4c guarda el estado, solo si se juzgaron los pasos 0.5, 1 y 2b.
- **`/audit-3t`**: el chequeo de frescura cuenta tambien las correcciones por adicion vivas, los
  pares fuertes y los topics que crecieron 15 reglas o mas.
- **`/consolidate-3t` sin JBIN se para en el Step 0**: ya no tiene camino de edicion a mano.

### Fixed
- **Resolucion de JBIN sin plugin** (`/checkpoint-3t`, `/backfill-3t`, `/save-learning`,
  `/consolidate-3t`, `/migrate`): con el plugin sin encontrar, `dirname ""` dejaba `JBIN=.`; se
  imprimia `JBIN=NONE` pero la variable no lo era, y las guardas `[ "$JBIN" != NONE ]` dejaban
  pasar `python3 ./journal-compact.py`. Ahora la variable vale `NONE`.

### Verificacion
- Corrida real de `/consolidate-3t` en este repo: 0 pares (Jaccard y Dice-IDF), una correccion por
  adicion (la 218). La 217 lleva la correccion y la 218 queda `⊘ RETIRADA (…, superada por #217)`
  por dos eventos: `applied=2 quarantined=0 pending_left=0`. La memoria de este repo no esta en
  git, asi que el "git diff" del plan se sustituye por esto: la copia previa mas solo esos 2
  eventos, compactados, da ficheros identicos a la memoria real.
- Banco (raices congeladas de F5 con los mismos 2 eventos): un caso nuevo, fijado antes de aplicar
  con su cita literal, devolvia la 218 (fuga 1); despues, fuga 0. Los 34 casos de F5 dan lo mismo
  salvo el orden de los puestos 3-4 de un caso de dedup.
- `bin/test-consolidate-aviso.sh` (nuevo) y la seccion 23 de `bin/test-learning-update.sh`, con 19
  mutaciones en `tools/mutation-check.sh` (`tools/mutaciones/m_consolidate.py`).

## [2.49.0] - 2026-10-05
Origen: F5 del plan de ciclo de vida de los learnings. El recall de prompt solo actua cuando hay un
prompt; el error de la regla 99 de una instalacion (commitear mientras corre el review) pasa en
medio de un turno, en una llamada a `git commit`. F5 pone la regla delante en ese momento, con un
hook PreToolUse. **El criterio del aviso no se cumplio**: con los disparadores `cmd`/`path` que
escribieron los escritores de F4, la regla esperada salio entre las 2 primeras en 9 de 13 casos
de accion (0,69; el criterio era 0,8) y, reproduciendo 5 sesiones reales contra esa memoria, el
aviso saltaba en unas 9 de cada 20 llamadas (criterio: menos de 1; 8,94 con el primer parser y
9,28 con el final, sobre las mismas 5 sesiones congeladas, 832 llamadas). La causa: `cmd` de una palabra (`grep`, `rm`, `bash`: 467
de las 672 reglas que mostraron los avisos en la primera medicion) y 16 reglas que casan a la vez con
`git commit` o con `CHANGELOG.md`. Se publica solo el **freno**, que el autor marca regla a regla, y
el aviso queda apagado salvo opt-in. `cmd`/`path` siguen opcionales.

### Added
- **`bin/action-recall.sh`** (PreToolUse `Bash|Edit|Write|MultiEdit`) y **`bin/action_match.py`**.
  Una regla con `freno=si` en sus disparadores cuyo `cmd` casa con el comando: el hook niega la
  llamada (`permissionDecision: deny`) con la regla, su pie de retirada y la salida: repetir el
  comando con `# regla-vista:<topic>#<N>` al final. Frena una vez por regla y sesion. Nunca devuelve
  `allow` ni `ask`; Edit/Write nunca frenan.
  - El comando se parte por `&&`, `||`, `;`, `|`, `&`, parentesis y salto de linea, sin `sudo`,
    `env`, `X=Y`, `rtk`, palabras de shell ni un descriptor (`2>/dev/null`) delante; `cmd` casa como
    principio de un segmento. No cuentan como comando: comentarios, cuerpos de heredoc, lo que va
    tras una redireccion (`cat < git push`), argumentos (`echo git commit`, `grep 'git push'`) ni
    `bash git push` (solo una ruta tras el interprete es un script). Si cuentan: `bash|sh|zsh -c
    "<cadena>"`, `$(...)`, comillas invertidas y `<(...)`/`>(...)`. En Windows, `Git.exe` es `git`.
    Ante la duda no adivina: un heredoc cuyo delimitador no es una palabra limpia (`<<'a b'`,
    `<<\EOF`, `<<.`, `<<'EOF'x`), un heredoc dentro de `$(...)`, comillas invertidas o `<(...)`, o
    comillas sin cerrar hacen que el comando entero no se evalue (no frena ni avisa). La
    aritmetica `$((...))` y `((...))` se salta: `1<<2` no es un heredoc. `path` casa con
    fnmatch desde la raiz o como fragmento.
  - La salida del freno solo cuenta al FINAL de la ultima linea del comando: un `# regla-vista:`
    dentro de un heredoc, entre comillas o en una linea intermedia no desactiva el freno.
  - Falla en abierto: sin indice, indice roto o con otra forma (`freno: "no"` no frena), entrada
    rota, sin `session_id`, estado de la sesion ilegible o con otra forma (no lo pisa: volver a frenar seria
    quitar la salida), estado sin permiso de escritura, lock de la sesion tomado por otra llamada
    (espera 0,1 s; un lock de mas de 10 s se da por muerto), o un `action_match.py` que revienta o
    deja la salida a medias: sale 0 y en silencio. El estado se escribe con un temporal unico bajo
    ese lock: 8 llamadas a la vez dan un freno como mucho. Medido con `claude -p` (2.1.288): un hook
    que pasa su timeout o sale 1 con JSON a medias no bloquea.
  - **Aviso opt-in** (`action_recall_aviso=1` en `memory/.memory-config`): hasta 2 reglas que casan
    por `cmd`/`path`, en el orden fijado antes de medir (prefijo de `cmd` mas largo, menos valores
    `cmd`+`path`, numero mas alto), 1.500 caracteres, sin repetir una regla en 30 llamadas.
- `build-recall-index.py` escribe `.action-index.json` junto al indice de recall: solo las reglas
  vivas con `cmd` o `path`, y `frenos` delante. Sin frenos ni opt-in el hook sale sin arrancar
  python. p95 de 200 llamadas por variante, intercaladas, con el indice de una instalacion de 358
  reglas con `cmd`/`path`, en tres corridas: 60-71 ms si python corre (una regla con freno) y 20-28 ms
  por la via rapida (sin frenos) o con el indice vacio.
- `tools/recall-bench`: el canal `accion@2` existe (importa `action_match.py`) y se reporta tambien
  sobre los casos cuya regla esperada tiene un disparador de su tipo; `--desempate-antiguo` mide
  la sensibilidad al ultimo desempate. La `--salida` guarda la huella de cada corpus (sha256 de
  `learnings/*.md` y el commit si esta limpio en git).

### Changed
- `bin/verify-hook-delivery.sh` mide seis canales y dos fallos: texto plano en PreToolUse y
  PostToolUse no llega (control), UserPromptSubmit si; JSON `additionalContext` en PreToolUse y
  PostToolUse si; `deny` con motivo llega y la herramienta no corre (con control de permisos); un
  hook lento o roto no bloquea; y los dos hooks reales juntos en Write (`journal-guard.sh` con
  `journal_strict=1` y `action-recall.sh` con aviso): el fichero no se escribe, el modelo ve el
  motivo del guard y el aviso. Los centinelas no van en el prompt: el modelo copia lo que vio y el
  script decide. Todo confirmado el 2026-10-03/05 en Claude Code 2.1.288.
- Plantilla `/checkpoint-3t` (Step 4): cuando usar `freno=si` y por que el `cmd` de una palabra no.

### Not included
- El aviso por defecto y `cmd`/`path` obligatorios (ver arriba). El PostToolUse tras un error de
  Bash (paso 5 del plan, opcional) no se hizo: dependia de que el aviso pasara.
- Limites del parser (precision antes que cobertura: lo que no ve, no frena): alias y funciones del
  shell, comandos dentro de variables (`$CMD`), `eval`, `git -C dir commit` (el `cmd` es un
  prefijo de palabras), sustituciones anidadas de mas de 4 niveles, `let x=1<<2` (se lee como
  heredoc y oculta lo que sigue), y todo comando de los de "ante la duda" (ver arriba): en todos
  esos casos el hook calla. Y en la otra direccion: el hook lee el comando, no lo ejecuta, asi que
  frena `a && <cmd>` aunque `a` vaya a fallar y bash no llegue a correr `<cmd>` (una vez por
  sesion, con la salida de siempre).

### Tests
- `bin/test-action-recall.sh` (138 asertos): fallos en abierto, aviso, freno y su salida, ventana,
  topes, partido del comando, Edit/Write, indice, convivencia con `journal-guard.sh` (su deny no
  cambia), defecto sin opt-in, `action_match.py` roto y el camino del deny (falsos frenos, salida
  solo al final, indice raro, estado ilegible, sin session_id, lock, 8 llamadas en paralelo, nombres
  de Windows). 40 mutaciones en `tools/mutation-check.sh` (`m_action_recall.py`); `test-bench.sh`
  caso 17 (huella del corpus).
- Prueba real (`claude -p`, Sonnet, copia de una memoria real con la regla 99 en `freno=si`, repo
  de prueba con un proceso de review vivo): el primer `git commit` no corrio (el contador de commits
  siguio en 1), el modelo repitio `# regla-vista:...#99` y explico la regla al usuario.

## [2.48.0] - 2026-10-02
Origen: F4 del plan de ciclo de vida de los learnings. El recall es lexico y sin dependencias:
una regla solo sale si el prompt comparte palabras con ella, y quien va a cometer el error describe
el momento, no la leccion. F4 probo la expansion del documento al escribir (doc2query): frases de
como diria el momento alguien que no conoce la regla, en la misma linea de la regla. **El criterio
de recall no se cumplio**: con frases escritas por 12 subagentes que no veian los casos (dos
rondas, la guia de la segunda y 3 frases de reserva congeladas antes de medir), los casos locales
quedaron en 7 de 14 (la base es 7) y las parafrasis de referencia en 1 de 3. Las frases de reserva
si subieron (0 -> 2 de 3). La causa medida es la morfologia (commit / comitear / commitear) y las
reglas vecinas, tambien enriquecidas, que ocupan los primeros puestos. Se publica el formato y el
codigo, sin la afirmacion de recall: los disparadores son opcionales.

**Enriquecer cambia que reglas salen, no cuantas.** Con frases en todas las reglas, los casos
locales ganaron 2 aciertos y perdieron otros 2 que antes salian. Por eso no se recomienda anadir
disparadores en masa a una memoria que ya existe (eso lo decide la F7). Sin disparadores, los
aciertos del banco son los mismos que en 2.47.0 en los tres corpus medidos, pero el plegado de
acentos y el Quick Reference numerado reordenan el top 4 en 6-7 de los 14 casos locales.

### Added
- **Disparadores de una regla**, opcionales: `learning.add --disparadores "frases=a | b | c;
  cmd=git commit; path=docs/*; tool=Bash"`. Van al final de la linea de la regla como comentario
  HTML (`<!-- disparadores: ... -->`), detras del marcador de retirada si lo hay: no se ven al
  renderizar el markdown. Validado con markdown-it-py sobre 1953 reglas reescribibles de 4 corpus:
  0 cambios de estructura (I2). `cmd`, `path` y `tool` son para la F5 (recall en la accion).
  El emisor rechaza lo que cortaria el comentario (`--`, `<`, `>`), frases fuera de 3-6 y un
  comentario pegado a `--text`; el compactador manda a cuarentena el mismo payload escrito a mano.
- **`learning.update --disparadores` sin `--text`**: enriquece una regla vieja sin tocar su texto.
  `learning.update --text` conserva los disparadores que la regla tenia (y su marcador de retirada).
- **El recall indexa las frases** (`kw_disparadores` en el indice, peso 1,5 fijado antes de medir)
  y no muestra el comentario. El parecido de `learning.add` (vecinos) y la identidad del journal
  ("es la misma regla") ignoran el comentario.
- **El Quick Reference numerado entra en el recall** (`N. ` ademas de `- `). Se salta una entrada
  cuyo titulo es el de una regla de un topic: es su version corta y ya esta en el indice.
- `tools/recall-bench/corpus-neutro-enriquecido/`: las 68 reglas del neutro con las frases del
  escritor ciego; `test-bench.sh` caso 8b fija su linea base (14/14, fuga 0). El neutro sin
  disparadores sigue como guarda de las instalaciones sin ellos (12/14).

### Changed
- **El recall pliega acentos** en el indice y en el prompt (`revisión` = `revision`): sin plegar,
  `abortó` no casaba con `aborto`. Medido aparte: guardas sin disparadores y fuga iguales, dedup
  8/8 y 4/4, bloqueos reales iguales en 4 instalaciones. `compare-motores.py` ya solo iguala el
  motor viejo de F0 con textos sin acentos (README del banco).
- `recall_rank.py` calcula la frecuencia documental solo de los terminos del prompt (mismo
  resultado: `compare-motores` 50/50 iguales). Tiempo de `recall.sh` frente a 2.47.0 (5 A/B
  intercalados): caliente +1/+2/-4 %, frio +13/+16/+14 % (tres corpus reales).
- `body_region` vive en `learning_marks.py`; `journal-compact.py` delega.
- Plantillas (`/checkpoint-3t` Step 4, `/save-learning`, `/consolidate-3t`, `/backfill-3t`):
  ofrecen `--disparadores` como opcional, con una frase buena y una mala.

### Not included
- Las vinetas de la region de reglas como unidades propias del recall (H6): no movieron el banco y
  la reconstruccion en frio subia +94 % en un corpus de 6.400 unidades (limite +20 %).

### Tests
- `bin/test-learning-disparadores.sh` (54 asertos): ida y vuelta add -> update -> retire, replays,
  rechazos y cuarentenas, indice, Quick Reference, plegado, vecinos. 10 mutaciones en
  `tools/mutation-check.sh` (`m_learning_disparadores.py`); las 2 de F2 sobre `learning.update`
  siguen al codigo nuevo. Mutaciones de learning (F2+F3+F4): 41/41 discriminan.

## [2.47.1] - 2026-10-02
Origen: `p-18d22df6e9`. 2.46.0 limito el enlace por titulo de `plan.upsert` y agrego `--promote`,
pero `/migrate` (5c) seguia ensenando la regla vieja: "un slug del titulo" y `--inline` siempre que
la fila no tuviera archivo, sin decir que una fila legacy con ese titulo va a cuarentena.

### Changed
- **`commands/migrate.md` 5c dice lo mismo que `templates/checkpoint-3t.md`** para las filas de
  `_plans-index.md`: `--inline` solo si el proyecto no tiene `plans/plan-<slug>.md` (con el archivo:
  cuarentena `inline-con-archivo`); el titulo solo enlaza la fila `(inline)` de un plan sin
  archivo, y una fila con ese titulo que el compactador no puede atribuir va a cuarentena
  `titulo-ambiguo`; si la fila del proyecto es `(inline)` y el plan ya tiene archivo, `--promote`.
  El paso 4 dice como salir de esas dos cuarentenas, y la frase de idempotencia ya no dice "plan
  slug/title" sin limite. Solo prosa: ningun script cambia.

## [2.47.0] - 2026-10-02
Origen: F3 del plan de ciclo de vida de los learnings. Un duplicado escrito con otras palabras
entraba sin que nadie lo viera: el paso 0 de 2.43.2 pedia leer los titulos del topic con `grep`, y
en un corpus real la regla repetida estaba entre 134 candidatas. Medido: ningun umbral de parecido
separa un duplicado parafraseado de una regla nueva de verdad (los duplicados reales dan 0,16-0,24;
reglas nuevas del mismo topic llegan a 0,39), pero el duplicado si queda entre las 8 mas parecidas.

### Added
- **`learning.add` imprime los vecinos de la regla nueva** (`bin/learning_vecinos.py`, nuevo): las
  8 reglas vivas del topic mas parecidas, por stderr, con numero, parecido y titulo. stdout no
  cambia (sigue siendo solo el id). Medida: Dice ponderado por IDF sobre el texto completo, con el
  tokenizador del recall importado de `build-recall-index.py`; las reglas retiradas no son vecinas.
  No es "palabras comunes / palabras de la nueva": esa medida premia a la regla mas larga del
  topic, y en un topic real una regla de 51 KB salia primera para los 30 ultimos `learning.add`.
- **`--decision nueva|reemplaza:N`**: si la vecina mas parecida llega a 0,5 y no hay decision, el
  emisor sale 1 sin escribir y dice como decidir. `reemplaza:N` es `--supersedes N` (2.45.0). La
  decision viaja en el payload, y `bloqueos-reales.py` la lee (cuenta cuantos `learning.add` la
  traen). `corrige:N` sale 1 e imprime el comando exacto de `learning.update` (valores citados
  para el shell, `--memory-dir` explicito): una regla nueva que corrige a otra que sigue viva deja
  las dos en el recall.
- **`--solo-vecinos`**: imprime la lista y no escribe nada. Es lo que lee el paso 0 del Step 4 de
  `/checkpoint-3t` antes de decidir (sustituye al `grep` de titulos).
- **Chequeo de forma** de la regla nueva: `**Titulo** — cuerpo`, `**` y comillas invertidas en
  numero par, titulo de 200 caracteres como mucho. No adivina truncados por la ultima palabra.
  Solo mira textos nuevos: las reglas ya escritas no cambian.
- **`checkpoint-audit.py` `learnings.decision`**: cada learning de `## Learnings generados` lleva
  `decision: nueva|ya existe #N|corrige #N|reemplaza #N|retira #N`, y la #N que cita existe en su
  topic. Se mira la ficha porque el evento no registra la sesion.
- **`tools/recall-bench/bloqueos-reales.py`**: reproduce los ultimos N `learning.add` del journal
  contra el topic tal como estaba al emitir: deshace hacia atras los `learning.update` posteriores
  (el texto anterior es el del evento que lo escribio), cuenta como viva una regla retirada despues
  del evento, y en un topic de vinetas usa el orden del fichero. Cuenta cuantos habria bloqueado,
  cuantos traen `decision` y cuantos tienen un texto que no pudo reconstruir (`texto_incierto`).

### Changed
- El mismo texto exacto no bloquea: la identidad topic + texto se mantiene y el compactador no lo
  escribe dos veces.
- `recall-bench.py`: `dedup@8` se mide con la misma funcion del emisor, sobre las reglas con numero
  menor que la del caso (lo que el topic tenia al emitirla).
- Plantillas `save-learning`, `consolidate-3t` y `backfill-3t`: una nota sobre la lista y el bloqueo.
- `test-learning-retire.sh`: los textos de sus fixtures llevan cuerpo (`**X** — y`), para que cada
  caso siga fallando por lo que prueba y no por la forma.
- `test-journal-race.sh`: sus 12 reglas sinteticas solo se distinguen por un numero suelto (que el
  tokenizador descarta), asi que cada `learning.add` pasa `--decision nueva`; la prueba mide
  concurrencia, no dedup.

## [2.46.1] - 2026-10-02
### Fixed
- **`test-plan-title-fallback.sh` casos 32 y 34 en Windows (CI de 2.46.0 roja solo en
  windows-latest).** Era la prueba, no el producto: en Git Bash `ln -s` no crea enlaces por
  defecto, asi que el enlace roto del fixture no existia y los casos median otra cosa. La prueba
  exporta `MSYS=winsymlinks:nativestrict` en MINGW/MSYS/CYGWIN (el patron de
  `test-compaction-recover.sh`) para que `ln -s` cree un enlace nativo. Si aun asi no hay symlink
  real, los asertos del enlace roto se saltan y la ultima linea lo dice (`N saltados`), que
  `tools/run-tests.sh` cuenta como skip y no como verde.

## [2.46.0] - 2026-10-01
Origen: el fallback por titulo de `plan.upsert` (`p-e79c16c7e0`). Un plan sin fila propia buscaba
una fila con su mismo titulo en toda la tabla, tambien entre las filas enlazadas a OTRO plan, y le
cambiaba el enlace: ese plan perdia su fila en silencio. Al cerrarlo quedo un hueco: un plan creado
`--inline` que despues recibe `plans/plan-<slug>.md` ya no podia encontrar su fila. Su indice es
identico al de un plan con archivo que choca con la fila `(inline)` de otro plan del mismo titulo, y
la fila inline no guarda el slug, asi que ninguna regla separa los dos casos: la identidad la pone
el evento (`--promote`). Doce rondas del adversario externo entre las dos partes.

### Added
- **`plan.upsert --promote`** (`journal-emit.py` + `journal-compact.py`). Para un plan `--inline`
  que ya tiene `plans/plan-<slug>.md` y aun no tiene fila propia: su UNICA fila `<titulo> (inline)`
  pasa a `[[plans/plan-<slug>\|<titulo>]]`, conservando fecha, sesion y el resto de celdas. Va a
  cuarentena si `plans/plan-<slug>.md` no es un archivo (`sin-archivo`), si no hay fila inline con
  ese titulo (`sin-fila-inline`) o si hay dos o mas (`titulo-ambiguo`); nunca toma una fila con
  enlace. La promocion se anota en `.journal/reabiertos.log` (clave `promote-<slug>`): el replay del
  mismo evento cuando la poda ya se llevo la fila sigue como upsert normal. El emisor rechaza
  `--promote` junto a `--inline`, y un `--promote` sin `ts` va a cuarentena. Si el plan inline esta
  cerrado, el aviso del guardian de reversa da el orden: promover con el status cerrado y despues
  `plan.reopen`. Limite declarado: con UNA sola fila inline del titulo, `--promote` es la palabra
  del emisor; el indice no guarda con que comprobarla.

### Fixed
- **`plan.upsert` y `plan.reopen` ya no toman por titulo la fila de otro plan.** El fallback por
  titulo solo casa filas `<titulo> (inline)` sin ningun wikilink, y solo para un plan sin nada
  llamado `plans/plan-<slug>.md` (archivo, directorio o enlace roto). Una fila con ese titulo cuyo
  dueno no se puede probar (legacy a mano, enlace en otra forma como `[[Plans/`, celda mixta)
  manda el evento a cuarentena `titulo-ambiguo` en vez de robarla o duplicar el plan.
- **`plan.upsert --inline` de un plan con archivo** va a cuarentena `inline-con-archivo`, con un
  motivo que nombra `--promote`. Antes tomaba por titulo la fila inline de otro plan.
- **Un `ts` invalido ya no rompe el compactador.** Un evento de cualquier tipo cuyo `ts` no sea un
  instante que `time.gmtime` acepte (texto, `null`, `Infinity`, `10**30`) va a cuarentena
  `malformed` antes de tocar el indice. Antes la pasada moria al archivarlo, despues de escribir, y
  el evento se quedaba en `pending/`.
- `templates/checkpoint-3t.md` y la ayuda de `journal-emit.py` describen el fallback limitado,
  `--promote` y las cuarentenas nuevas.

## [2.45.2] - 2026-10-01
### Fixed
- **`test-learning-retire.sh` caso 13 en Windows (CI de 2.45.0 roja solo en windows-latest).** Dos
  asertos de la prueba, no del producto: Git Bash reescribe un valor de entorno que parece ruta POSIX
  (`RECALL_PIE=/x/journal-emit.py` llegaba a python como `X:/journal-emit.py`), y la comparacion
  "salida con pie menos el pie = salida sin pie" fallaba por el CR de las lineas de python. La
  prueba usa ahora una ruta sin barra inicial y compara sin CR. El caso 15, que corre `recall.sh`
  de punta a punta con la ruta real, ya pasaba en Windows.

## [2.45.1] - 2026-10-01
Origen: el cierre de una sesion real (`p-a9f0514be0`). `checkpoint-audit.py` se contradecia con los
pendientes vencidos de OTRA sesion: `pendientes.vencidos` exige que la ficha los mencione, y la
linea `RECONCILIACION:` solo los cuenta como revisados si van con casilla `- [ ]`. Con casilla,
`snippet.sigue_abierto` los contaba como trabajo propio y rechazaba `Como retomar: Ninguno`. Una
sesion sin trabajo propio no podia cerrar con `Ninguno` mientras hubiera un vencido ajeno.

### Fixed
- **`snippet.sigue_abierto` solo cuenta como propios los pendientes nacidos en la ficha**
  (`_origen: [[sessions/<esta ficha>]]`), el mismo criterio que `snippet.proximo_paso` ya usaba.
  Solo cambia la rama de las fichas desde el 2026-09-23 (sin `Sigue abierto:`). Caso rojo en
  `test-checkpoint-audit.sh`, mas el control: el mismo pendiente nacido en la ficha sigue en
  `SALTADO`.

## [2.45.0] - 2026-10-01
Origen: F2 del plan de ciclo de vida de los learnings. Una regla que dejaba de valer no tenia
salida: `learning.update` la podia reescribir, pero ningun lector distinguia una regla marcada, y
el recall devolvia la retirada junto a la vigente. Medido en un corpus real: una regla y su
duplicado salian juntos ante el mismo prompt, y ante otra frase del incidente salia solo el
duplicado.

### Added
- **`learning.retire`** (`journal-emit.py` + `journal-compact.py`). Retira una regla sin borrarla ni
  renumerarla: anade `— ⊘ RETIRADA (FECHA, obsoleta|duplicada|superada[ por #N]): <nota>` al final
  de SU linea. `--por N` es obligatorio con `duplicada|superada` y no se admite con `obsoleta`;
  tiene que ser una regla viva del mismo topic. Un ciclo (A por B con B retirada por A, o una regla
  por si misma) va a cuarentena `ciclo`. `--quickref-prefix` quita la linea del `## Quick Reference`
  sin renumerar el resto: el Quick Reference es lo que SessionStart cuenta y la reinyeccion sirve.
  El emisor guarda el numero de la regla al emitir, asi que el replay de un retire cuya regla
  cambio de texto despues sigue siendo noop.
- **`learning.add --supersedes N`**. Escribe la regla nueva (numero M) y marca N `superada por #M`
  en el mismo escrito del topic file: si algo falla (N no existe, N es de varias lineas, el prefijo
  del Quick Reference no casa), no se escribe nada, ni la fila de `## Topic Files`. Con
  `--quickref-prefix` quita la linea de N del Quick Reference; la version corta nueva toma el
  siguiente numero, nunca el de N. El Quick Reference es otro fichero: si su escritura falla despues
  de la del topic, el replay del evento completa lo que falta. El replay de un supersedes cuya regla
  nueva se corrigio despues es noop (con aviso en el log).
- **`bin/learning_marks.py`**: el unico lector del marcador. Cuenta como retirada una regla con
  `— ⊘ RETIRADA` o `— ⊘ SUPERSEDED` detras de su cuerpo (las dos formas viejas del corpus real
  tambien), y un topic file cuya cabecera `# ` es `# ⊘ SUPERSEDED …`. No cuenta el marcador sin el
  `—` delante ni dentro de un code span, de una o de varias comillas invertidas (una regla que
  DESCRIBE el marcador sigue viva).

### Changed
- **El recall no sirve reglas retiradas** (`build-recall-index.py`): el filtro mira la linea
  completa, antes de truncar a 240 caracteres. `find-dup-candidates.py` lee ese indice, asi que
  tampoco las propone como duplicado. `recall.sh` reconstruye el indice si el constructor es mas
  nuevo que el indice (antes solo si cambiaba `memory/`).
- **Cada regla que el recall inyecta lleva debajo su topic y su prefijo** (`↳ si ya no es cierta:
  --topic T --match-prefix "…"`) y una linea final con la orden de `learning.retire` y
  `learning.update`. Solo lo pide `recall.sh` (`RECALL_PIE`); sin la variable, `recall_rank.py`
  imprime lo mismo que antes y la equivalencia con el motor de F0 se sigue comprobando byte a byte.
- **`learning.update` sobre una regla retirada conserva el marcador**: si el texto nuevo no lo trae,
  el compactador le vuelve a pegar el que tenia, y su replay es noop. Corregir la redaccion no la
  resucita.
- **`learning.add` reconoce su regla aunque este retirada**: el replay de un add cuya regla se
  retiro despues ya no la vuelve a escribir como nueva.
- **`journal-guard.sh` y `bash-journal-nudge.sh`** nombran `learning.retire` en sus mensajes. Con
  `journal_strict=1`, `memory/learnings/<topic>.md` sigue editable a mano: el plan pedia denegarlo,
  pero strict es el defecto de `/setup-memory` y `/migrate`, y romperia crear el topic inicial, el
  `last_verified` de `/consolidate-3t` y el respaldo sin journal de `/save-learning`.
- **Plantillas.** `/checkpoint-3t` Step 4: `reemplaza #N` es `learning.add --supersedes N` y
  `retira #N` es `learning.retire` (antes, un `learning.update` que anadia el marcador a mano).
  `/consolidate-3t` Steps 1 y 2: la regla fusionada o superada se marca con `learning.retire`.

### Limite medido
`learning.retire` reescribe la linea con la misma lista blanca que `learning.update` (I2): solo una
regla de una linea, en la columna 0, sin parrafo ni codigo antes que la puedan absorber. En los
`memory/` de cuatro proyectos reales eso deja retirables por el journal entre el 59 % y el 88 % de
las reglas numeradas. El resto va a cuarentena con su motivo (`anterior`, `codigo-antes`,
`bloque-multilinea`, `forma`); se marca a mano o se simplifica la regla y se reemite. El caso real
de la fase cayo ahi: la regla seguia a un parrafo sin linea en blanco.

### Pruebas
- `bin/test-learning-retire.sh` (nuevo, 63 asertos): numero conservado, replay noop (tambien el de
  un retire tras un update que cambio el prefijo), `--por` inexistente o retirado, ciclo,
  `--quickref-prefix` sin renumerar, `--supersedes` atomico y sus replays, regla multilinea, recall y
  dup-candidates sin la retirada (marcador nuevo, las dos formas viejas y la cabecera), controles
  del marcador citado, `learning.update` que conserva el marcador, eventos mal formados, el pie, el
  replay de un add cuya regla se retiro despues, y `recall.sh` de punta a punta con un indice viejo.
- `tools/mutation-check.sh`: 15 mutaciones nuevas (`m_learning_retire.py`), las 15 caen.
- Banco de recall: el canal dedup toma las palabras de la regla nueva de su texto, no del indice
  (una regla retirada ya no esta en el). Con una regla real retirada como duplicada en una copia
  congelada del corpus, `fuga` pasa de 2 a 0 y `prompt@4` no baja (7/14 local, 12/14 neutro).

## [2.44.0] - 2026-10-01
Origen: el usuario, mirando el bloque final real de un `/checkpoint-3t`: demasiado texto, y los
prompts opcionales se repetian sesion tras sesion (los mismos dos vencidos durante varias). Pidio
siete reglas (p-7edba631a2). El cierre pasa a ir en capas, con un emoji por bloque y solo el snippet
en color.

### Changed
- **Capas del bloque de pendiente (`print-pendiente-opcional.py`, Step 8e).** Imprime a lo sumo un
  bloque: 🔔 **vence hoy** — un pendiente con `_revisar` igual a hoy (los ya vencidos no), con
  cualquier snippet; si vencen varios, uno cada vez (mayor prioridad, luego la fila de arriba). ➕
  **opcional** — solo si el snippet es el caso 5 (nada que retomar) y no vence ninguno hoy; elige
  como antes (hasta 2 vencidos, o el Alta mas reciente). El detector del caso 5 es el de
  `print-como-retomar.py` (se importa, no se copia).
- **El snippet abre con 🔁 y va dentro de un fence ``` (`print-como-retomar.py`).** En la terminal el
  fence sale en color: es el unico bloque del cierre que va en color. El caso 5 es una linea,
  `🔁 Como retomar: Ninguno — …`. Sin separadores `───` ni frase de introduccion.
- **Calendario por script, sin fence (`print-recordatorios.py`, nuevo, Step 8c).** Imprime los dos
  primeros recordatorios de la ficha sin el fence del prompt, con cabecera 🗓️, y `+N con fecha
  futura` si hay mas. En la ficha el prompt sigue en su fence. La plantilla del bloque cambia su
  cabecera a `🗓️ Recordatorio para el <FECHA> — ponlo en tu calendario:` y pierde el separador. 8c
  deja explicito que solo sale si la sesion dejo algo a futuro (un pendiente creado, o con la fecha
  cambiada, en esta sesion).
- **Orden del cierre: 🔁 snippet, 🔔/➕ pendiente, 🗓️ calendario.** Antes: snippet, calendario,
  recomendaciones de research, opcional.
- **Las recomendaciones de research sin resolver (8d) ya no van en el cierre.** Cada una sin marcar
  tiene que citar en su linea el pendiente abierto que la lleva (`p-…`), o marcarse `[x]`; ese
  pendiente es el que sale en las capas o en el calendario. `checkpoint-audit.py`
  (`research.recomendaciones`) da `SALTADO` si alguna no cita un pendiente abierto (antes, si
  quedaba alguna sin marcar, con o sin dueno). La plantilla de la ficha pierde la seccion
  `## Recomendaciones de research sin resolver`. `print-research-recomendaciones.py` queda como
  herramienta del agente en Step 5; su salida no se pega.
- **`checkpoint-close-guard.sh`** compara cada bloque contra la salida de su script (el calendario
  tambien, en los dos caminos), mide el orden nuevo y, en fichas desde el 2026-10-01, exige la
  cabecera con emoji de cada bloque. En una ficha anterior solo exige el contenido: su cierre se
  escribio con el formato viejo. Desde la cabecera 🔁 tras la revision solo admite los dos fences
  del snippet (ninguno en el caso 5), tambien dentro de una cita (`> ````): un 🔔 o un 🗓️ envuelto
  en un fence tambien saldria en color.

### Fixed
- **La cabecera `REVISION DEL CIERRE:` cuenta solo al inicio de una linea** (`checkpoint-close-guard.sh`).
  Se buscaba con `rfind` en todo el texto, y un recordatorio de calendario que cita la frase a mitad
  de linea pasaba por la cabecera: el cierre entero quedaba "antes de la revision" y el hook avisaba
  en falso, tambien de que la revision no estaba contestada. El fallo venia de 2.43.0 y salio con una
  ficha real (adversario externo de 2.44.0).

### Tests
- `test-print-pendiente-opcional.sh` reescrito por capas (37 asertos); `test-print-recordatorios.sh`
  nuevo (13); `test-print-como-retomar.sh` con la cabecera y el fence; `test-checkpoint-close-guard.sh`
  con 27 asertos de 2.44.0 (162 en total); `test-checkpoint-audit.sh` con el dueno de cada
  recomendacion (228).
- `tools/mutation-check.sh`: 10 casos nuevos (`m_capas_cierre.py`), uno por pieza; 57 de 57
  discriminan.

## [2.43.3] - 2026-10-01
Origen: pendiente p-9622e75fe3. La prosa de Step 0b describia el `--verificar` de 2.41.10. Solo
cambia texto de la plantilla (mas CHANGELOG y la version); no hay codigo nuevo.

### Changed
- **`/checkpoint-3t` Step 0b describe el `--verificar` real de 2.43.1.** Decia "mira que el manifest
  sea JSON, que cada bloque este dentro de `RECOVER_DIR` y que los caracteres cuadren", que ademas
  invitaba al agente a revisarlo a mano. Ahora dice que las comprobaciones las hace el comando y
  nombra las que hace: huella SHA-256 por bloque, `chunk-NN.md` en orden, archivo normal dentro de
  `RECOVER_DIR`, cabecera "bloque i de N", ningun `chunk-NN.md` sobrante y la suma de caracteres.
  Codex (ronda 9, sobre el arreglo del bloque sobrante de 2.43.1) no encontro defectos de codigo.

## [2.43.2] - 2026-10-01
Origen: Fase F1 del plan de ciclo de vida de learnings. Un checkpoint guardo como regla nueva una
leccion que el topic ya tenia con otras palabras, y `/consolidate-3t` mandaba renumerar al fusionar,
lo que rompe las citas por numero ("regla 142"). Solo cambia texto de comandos y plantillas (mas
README, CHANGELOG y la version); no hay codigo nuevo.

### Changed
- **`/checkpoint-3t` Step 4 decide antes de emitir (paso 0, Dedup).** Para cada learning candidato
  el agente lista las reglas del topic (`grep ... | cut -c1-240`, para que un topic grande quepa),
  compara por la leccion y no por las palabras, y decide una de cuatro: `nueva`, `ya existe #N` (no
  emite nada), `corrige #N` (`learning.update`) o `reemplaza #N` (emite la nueva y retira N con un
  `learning.update` que le añade `— ⊘ RETIRADA (fecha, reemplazada por ...)`; la linea de N no se
  borra ni se renumera; si N esta en el Quick Reference, la marca va tambien ahi, para que la
  reinyeccion periodica no la siga sirviendo). Step 4 pregunta tambien, aunque no haya learnings
  nuevos, si la sesion mostro que una regla existente es falsa o ya no aplica.
- **La ficha registra cada decision**, incluidos los `ya existe`, bajo `## Learnings generados`:
  `- [[learnings/<topic>]] — **<titulo>** — decision: <...>`. El numero va fuera del wikilink porque
  `checkpoint-audit.py` lee `[[learnings/<topic>]]` para comprobar el topic.
- **`/consolidate-3t` ya no renumera ni borra al fusionar.** La regla fusionada se queda con su
  numero y lleva el marcador de supersede de Step 2 (`⊘ SUPERSEDED by [[learnings/<topic>#M]]`).
- `commands/migrate.md` (2e): el texto plano de un hook heredado llega al agente en `SessionStart`
  y `UserPromptSubmit`; en los eventos de herramienta (`PostToolUse`, `PreToolUse`) no le llego al
  medirlo, solo el JSON `additionalContext`. Medido con `claude -p --settings`: un token impreso en
  texto plano por el hook no llego al modelo y el mismo token como `additionalContext` si
  (`PostToolUse` en Claude Code 2.1.286, `PreToolUse` en 2.1.285; otras versiones sin medir). Antes
  decia que llegaba en todos.
- La revision del cierre (`checkpoint-close-guard.sh`, 2.42.0) cuenta como hecho a proposito un
  candidato decidido `ya existe #N`: su linea 3 ("reglas aprendidas que no llegaron a learning") ya
  no empuja a confesarlo como falla ni a emitirlo.
- README al dia (Learnings).

### Verificado
- Un subagente sin contexto, con solo el Step 4 nuevo y un topic real copiado sin sus reglas
  posteriores, decide `ya existe` ante una regla que repite una anterior con otras palabras; en el
  corpus neutro del banco, lo mismo con `git-y-ci#17` contra `#3`. Con un learning de verdad nuevo
  decide `nueva` en los dos corpus.
- El banco de recall da lo mismo que en 2.42.1 (no hay codigo nuevo): corpus neutro
  `prompt@4=12/14 dedup@8=4/4 fuga=0`, linea base reproducida.

## [2.43.1] - 2026-09-30
Origen: Codex, rondas 7 y 8 sobre `compaction-recover.py` 2.41.10 (break en las dos), y un fallo que
vio la sesion 3-tier-memory-02 en `test-compaction-recover.sh`.

### Fixed
- **`--verificar DIR` ya no da por bueno un tramo que no es el que se escribio.** Con la suma de
  caracteres sola pasaban rutas repetidas, una lista recortada, un archivo ajeno del mismo largo, un
  bloque con el contenido cambiado sin cambiar el largo, `chars=true` y una tuberia con nombre (que
  ademas colgaba la lectura). Ahora el manifest guarda el SHA-256 de cada bloque, y `--verificar`
  exige: cada bloque se llama `chunk-NN.md` y va en orden; es un archivo normal dentro de DIR (no un
  enlace, una tuberia ni un dispositivo); su huella cuadra; empieza con la cabecera "bloque i de N";
  y `chars` es un entero, no un booleano. Caso R7: seis estados, rojos contra 4cc18db.
- **Un bloque que sobra da `verificado=0`** (ronda 8). En un directorio reusado, un `chunk-02.md` de
  otra corrida sobrevivia a una corrida de un bloque y pasaba la comprobacion. Ahora cualquier
  `chunk-NN.md` de DIR fuera de la lista da `reason=bloque-sobrante`. Caso R7 sobrante.
- **Bloques con `\r\n` o `0x1A` en Windows.** `--verificar` abre con `O_BINARY`: sin el, `os.open`
  lee en modo texto y la huella de un bloque sano no cuadraria. Caso R7 crlf: en macOS y Linux es una
  guardia; el rojo de verdad seria en windows-latest.
- **Exit 1 con stdout a un archivo ya cerrado.** El `reconfigure()` de stdout/stderr corria fuera de
  todo `try` al cargar el script; con stdout a un archivo, pedia `tell()` al descriptor cerrado. El
  caso R2 "stdout cerrado" fallaba o pasaba segun adonde mandara la salida quien corria el test.
  Ahora corre con las dos formas (archivo y tuberia); la de archivo es roja contra 4cc18db.
- Un comentario del test aun describia la regla vieja de Step 0b ("el manifest existe y no esta
  vacio").

### Notas
- Cambio de formato: un manifest de 2.41.10 (sin `sha256`) da `verificado=0
  reason=manifest-incompleto`. En Step 0b escritor y verificador son la misma version, asi que en uso
  normal no se cruzan.
- Siguen declarados: carreras con otro proceso del mismo usuario (`dir_fd`, que Windows no tiene) y
  los casos de enlace de R4 sin correr en windows-latest (pendiente activar `MSYS=winsymlinks:nativestrict`).

## [2.43.0] - 2026-09-30
Origen: el usuario, tras correr 2.42.0 en varios proyectos. La revision del cierre funciona (el agente
completa lo que le falto), pero el snippet de continuidad queda enterrado debajo de ella y hay que
buscarlo con scroll.

### Changed
- **El cierre va al final, una sola vez.** En un turno de `/checkpoint-3t` el snippet (8b), los
  recordatorios de calendario (8c), las recomendaciones de research (8d) y el prompt opcional (8e)
  ya no se pegan en el primer cierre. La revision del cierre de `checkpoint-close-guard.sh` pide
  pegarlos al terminar la respuesta a la revision, en ese orden y sin nada despues, con los comandos
  y la ruta literal de la ficha. Asi son lo ultimo en pantalla y ya traen lo que se corrigio en la
  revision. Medido en los 4 cierres reales con revision: pegado antes, el snippet quedo enterrado
  bajo 2.400-4.300 caracteres en 2, y en 1 el agente lo repitio.
- **El cierre reentrante mide el orden.** Busca el snippet, el calendario, 8d y 8e solo en el texto
  posterior a `REVISION DEL CIERRE:`. Si no estan ahi, no puede bloquear otra vez (evita el bucle):
  avisa al usuario y le pone el cierre completo, tal como lo imprimen los scripts, en el mismo aviso.
  Reproducido sobre los 4 cierres reales: los 2 enterrados salen con el aviso y el cierre anexo; el
  que lo repitio despues de la revision no.
- **Orden, una sola vez y sin cola** (adversario, ronda 1: el cierre duplicado y seguido de mas texto
  pasaba sin aviso). El cierre reentrante comprueba tambien que los bloques van en orden (8b, 8c,
  8d, 8e), que el snippet sale una sola vez tras la revision y que despues del ultimo bloque no
  quedan mas de 300 caracteres. Si algo falla, avisa y anexa el cierre. Un snippet pegado ANTES de
  la revision no cuenta como repeticion: pegarlo otra vez al final es el unico arreglo posible.
- Fuera de `/checkpoint-3t` (rehacer el snippet tras cerrar un pendiente que cita) no hay revision y
  todo sigue igual: se pega en el acto.
- `templates/checkpoint-3t-step8.md` (8b) y `templates/checkpoint-3t.md` (Step 8) lo explican, con
  8d incluido; 8b ya no se llama "el ultimo bloque" (lo es 8e). README al dia.

### Fixed
- **`checkpoint-audit.py`: todo `corrige:` de comando corre tal cual y deja su clave en HECHO.**
  `research.recomendaciones` pasaba un argumento de mas; `plan.indice` e `indice.sesion` llevaban un
  '…' literal; `indice.commit` no compactaba; `pendientes.dualwrite` no corria `repair-dualwrite`.
  `plan.indice` busca la fila por el enlace exacto y, con filas duplicadas o un titulo repetido, da
  el corrige en prosa (`p-01a16467ad`, sesion 3-tier-memory-1e).
- **`tools/mutation-check.sh` no copiaba `bin/fixtures/`.** `cp "$SRC"/*` solo copia ficheros, y
  `test-checkpoint-close-guard.sh` lee sus transcripts de ahi: en la copia del arnes esa suite caia
  sin mutar. Tres casos nuevos (`m_cierre_final.py`): diferir el primer cierre, medir solo tras la
  revision y anexar el cierre al aviso; y un cuarto (ronda 1) para la cola. Control sin mutar: "NO".

### Limites declarados
- Si el hook de cierre no corre (instalacion sin hooks), el cierre no se pega en ese turno. Queda en
  la ficha.
- Se descarto un supuesto fallo: el aviso `Stop hook feedback:` que inyecta Claude Code llega con
  `isMeta`, asi que el hook no lo toma como un turno nuevo y el cierre reentrante si se revisa
  (medido en los 15 registros reales).

## [2.42.1] - 2026-09-30
Fase F0 del plan de ciclo de vida de learnings: un banco que mide el recall antes de tocarlo, para
que cada fase siguiente pueda fallar contra numeros. Sirve a cualquier instalacion: el codigo no
nombra ningun proyecto. Sin cambio de comportamiento para el usuario.

### Changed
- **El motor de recall sale de `recall.sh` a `bin/recall_rank.py`.** Es el mismo codigo, ahora
  importable. `recall.sh` lo llama con el mismo entorno y el mismo `2>/dev/null`. Salida identica
  byte a byte al bloque anterior sobre 50 prompts reales y 4 indices
  (`tools/recall-bench/compare-motores.py`).

### Added
- **`tools/recall-bench/`** (ver su README): `recall-bench.py` mide `prompt@4`, `dedup@8` y `fuga`
  con el motor de produccion importado; `accion@2` es 0 hasta que exista el canal. Se niega a correr
  con menos de 20 casos con cita, menos de 5 de accion, una fuente que no existe, una cita que no
  aparece literal en su fuente o un candidato sin revisar. Que un caso sea un incidente real, y que
  su regla esperada fuera la que aplicaba, lo declara quien lo escribe y lo revisa una persona: el
  banco solo comprueba la cita.
- **`minar-casos.py`**: propone casos desde las fichas de sesion de cualquier instalacion, todos
  marcados para revisar.
- **`corpus-neutro/`**: un `memory/` con 68 reglas genericas y 25 casos (21 de incidentes del
  plugin reescritos, 4 de ellos con su procedencia comprobada contra este CHANGELOG; 4 duplicados
  sinteticos que no cuentan para los minimos), publicado para que el banco
  corra en la CI. Sus numeros son optimistas (reglas y fichas comparten autor); la medida real son
  los casos de cada instalacion, que no se publican (`.gitignore`).
- **`test-bench.sh`** (en `tools/run-tests.sh`): sabotajes del banco, corpus neutro, minador, y que
  `compare-motores.py` detecta un motor saboteado. CI con `fetch-depth: 0` para leer el motor de
  referencia de la historia.


## [2.42.0] - 2026-09-30
Origen: research `omisiones-cierre-checkpoint`. En 66 cierres de `/checkpoint-3t` tras los que el
usuario tuvo que preguntar "¿falto algo de tu checkpoint?", el mismo agente encontro omisiones
reales en 62 en cuanto se le pregunto. La informacion estaba; faltaba la pregunta. Ninguna version
anterior bajo esa tasa: cada una cerro el paso que mecanizo y la omision aparecio en otro.

### Added
- **Revision cerrada del cierre** (`checkpoint-close-guard.sh`). Al terminar el turno de un
  `/checkpoint-3t`, el hook bloquea UNA vez y pide un bloque `REVISION DEL CIERRE:` con 9 lineas:
  las categorias que salieron en esos 66 cierres (defectos sin registrar, callejones que faltan o
  que no se probaron, reglas sin learning, tabla y conteo de 3a, criterios del usuario
  reinterpretados, plan o research sin actualizar, commits, avisos no reportados, `Proximo paso`
  vigente). Trae tambien la lista de lo que NO cuenta como falta (lo que el skill ordena: no subir
  los commits, el hash como referencia adelantada, el alcance acotado de 3a, avisos de otra
  sesion), porque el 28 % de lo que el agente confesaba al preguntarle era eso. `ninguno` es valido
  en cada linea. En la vuelta siguiente, si el bloque no esta, avisa al usuario. Comparte el unico
  bloqueo del hook con los demas chequeos: un solo turno extra.
- **`bugs.veredicto_break`** (`checkpoint-audit.py`): si el ultimo veredicto del adversario de
  goalspec en la sesion es `break`, `## Bugs fixed` tiene que nombrar su hallazgo, con cualquier
  snippet. Antes solo se miraba con `Proximo paso: ninguno`.
- **Commits de la sesion en la ficha** (chequeo 5 del hook): cada `git commit` de la sesion entre
  el checkpoint anterior y la invocacion de este tiene que salir en la ficha por su hash. Lo
  posterior a la invocacion (el commit de memoria de Step 6, se llame como se llame) queda fuera,
  igual que los commits que ya no estan en la historia de HEAD (reescritos o de otro repositorio).
- `bin/test-checkpoint-step8-split.sh`.

### Changed
- **El hook lee el veredicto del adversario tambien en la salida de las herramientas**, no solo en
  el texto del agente. Caso real: el agente nunca copio el `break` a su texto y la ficha cerro sin
  el defecto. La plantilla que repiten el skill y el adversario externo
  (`break|hold ungrounded=<n>…`) no cuenta como veredicto, ni uno dentro de un bloque ``` .
- **El hook reconoce el comando tecleado con espacio de nombres** (`/<x>:checkpoint-3t`), no solo
  `/checkpoint-3t`.
- **Step 7b sale del template**: sus tres preguntas pasan a la revision del hook, en un turno
  aparte. Escritas dentro del skill se contestaban como tramite.
- **Step 8 vive en `templates/checkpoint-3t-step8.md`** (era el 37 % del template). El checkpoint
  lo imprime con un bloque que lo busca junto a `$JBIN`, en `$CLAUDE_PLUGIN_ROOT` y en el cache del
  plugin; si no lo encuentra imprime `STEP8=NONE` y el template manda no inventar el snippet.
  `session-start.sh` no lo instala como comando.
- **`## Callejones sin salida` ya no presiona a llenar la seccion.** Decia que una sesion sin
  callejones "suele significar que se te olvido", y un agente escribio un callejon que nunca
  probo. Ahora dice que "Ninguno" es una respuesta correcta y prohibe inventar uno.

### Fixed
- **`rule-reinject-count.sh` y `rule-reinject-nudge.sh` ya no escriben en stderr si no pueden guardar su estado.** `read ... < f 2>/dev/null` abre `f` antes de silenciar stderr. Con el directorio de estado sin permiso (el sandbox workspace-write de codex niega escribir bajo HOME, confirmado en un proyecto del usuario), el nudge escupía "No such file or directory" al prompt. Ahora la lectura y la escritura van en un grupo `{ ...; } 2>/dev/null`. `test-rule-reinject.sh` usa un HOME propio: con el real dejaba una carpeta por proyecto temporal en `~/.claude/projects` (243 medidas), y dentro del sandbox fallaban 11 asertos por el entorno. Caso nuevo "sin permiso", rojo contra 4cc18db; dentro de `codex sandbox -P :workspace` sale 28/0.

### Limites declarados
- La revision mide la FORMA del bloque, no el juicio: una linea de `ninguno` en cada categoria la
  pasa (una que solo repite la etiqueta de la pregunta, no). Lo que fuerza la revision es el turno nuevo; el chequeo solo avisa si ni se contesto.
- `bugs.veredicto_break` mide que un item de `## Bugs fixed` nombre al adversario ("adversar…"), no
  que el defecto este bien descrito. Un `tool_result` que imprime a inicio de linea un veredicto de otra sesion (un
  `cat` de un transcript viejo) cuenta como de esta.
- Los commits hechos en otro repositorio no se exigen. La salida de `git commit` tiene que traer su
  linea `[rama hash] asunto`: un `git commit -q`, o una herramienta que reescriba esa salida, no deja
  hash que medir.
- La linea `RECONCILIACION` que queda vieja porque otra sesion cambio pendientes DESPUES del cierre
  no la ve ningun chequeo de cierre. Al cierre, el audit ya la recalcula y el hook la exige.

## [2.41.10] - 2026-09-30
Origen: Codex, ronda 6 sobre 2.41.9 (break).

### Added
- **`compaction-recover.py --verificar DIR`**: comprueba el tramo que dejo una corrida anterior. Mira
  que `manifest.json` sea JSON, que cada bloque este dentro de DIR y no sea un enlace, y que la suma
  de caracteres cuadre con la del manifest. Imprime `verificado=1 chunks=K chars=C` o
  `verificado=0 reason=<motivo>`. **Step 0b** lo corre antes de lanzar subagentes, y solo usa el
  tramo con `verificado=1`. Reemplaza la regla de 2.41.8 ("el manifest existe y no esta vacio"),
  que Codex rompio: una linea `recover=1` cortada, con el manifest lleno y un bloque borrado, la
  pasaba. Caso R6: un tramo sano y seis incompletos (sin bloque, bloque vacio, bloque corto,
  manifest vacio, sin manifest, manifest roto), mas un bloque fuera de DIR.

### Fixed
- **Salidas tempranas con stdout roto**: `recover=0 reason=sin-jsonl`, `sin-session-id` y
  `sin-compactacion` salian 120. Ahora todas las lineas pasan por `salida()`, que cambia stdout por
  `None` si falla. Caso R6, rojo contra 5304798.
- **`restos=N` contaba un bloque ya vaciado** si `os.close` fallaba despues del `ftruncate`. Ahora un
  `close` que falla no cuenta. Caso R6, rojo contra 5304798.
- **Constancia de los enlaces en Windows**: la ultima linea de `test-compaction-recover.sh` dice si
  hubo enlaces reales. Sin ellos dice "2 saltados", y `tools/run-tests.sh` lo lista como salto en vez
  de TODO VERDE. Antes el CI no dejaba constancia de que los casos de enlace de R4 no corrieron.

## [2.41.9] - 2026-09-30
Origen: Codex, ronda 5 sobre 2.41.8 (break).

### Fixed
- **`compaction-recover.py`: la limpieza y la linea de fallo aun podian salir 1 o 120.** Cada
  hallazgo tiene su variante en el caso R5 de `test-compaction-recover.sh`, roja contra a0967ba.
  (1) Un `MemoryError` en `os.remove` durante la limpieza salia 1 y dejaba el bloque lleno. Ahora la
  limpieza captura `Exception` y pasa a vaciar el archivo.
  (2) Un stdout cuyo `write` da otra excepcion (por ejemplo `RuntimeError`) fallaba tambien en la
  linea `recover=0` y salia 1. Ahora esa linea captura `Exception`.
  (3) Con stdout cerrado, si no se podia abrir `os.devnull` (sin descriptores libres), salia 120.
  Ahora stdout pasa a `None`: no hay que abrir nada y Python no vacia nada al salir. La variante
  "exito sin os.devnull" es una guarda: pasa tambien contra a0967ba.

### Limites declarados
- **Carreras con otro proceso del mismo usuario.** Hay dos. (a) Cambiar `--out-dir` por un enlace
  entre la comprobacion y el `makedirs`. (b) Cambiar o mover un bloque entre la comprobacion de
  identidad y el borrado. Ese proceso ya puede leer el JSONL original, asi que no gana acceso al
  texto. Cerrarlas del todo pide `dir_fd`, y Windows no lo tiene. Step 0b usa un directorio nuevo
  de `mktemp -d`.
- **Windows sin enlaces reales**: los casos de enlace de R4 se saltan ahi. Su CI solo prueba la
  identidad (dispositivo, inodo) en la limpieza normal (caso R).

## [2.41.8] - 2026-09-30
Origen: Codex, ronda 4 sobre los arreglos de la ronda 3 de 2.41.7 (`p-769a87430a`), veredicto break.

### Fixed
- **`compaction-recover.py`: siete huecos mas en el contrato "sale 0 y no deja texto crudo".**
  Cada uno tiene su variante en el caso R4 de `test-compaction-recover.sh`, roja contra 1681c09.
  (1) Solo se capturaban `OSError`, `UnicodeError` y `ValueError`: un `MemoryError` o `TypeError` a
  media escritura salia 1 y dejaba el bloque. Ahora se captura `Exception`. Ademas, un `preTokens`
  que no es numero ya no se suma: antes daba `TypeError` despues de escribir los bloques. Ahora ese
  valor cuenta 0 y el tramo se recupera.
  (2) Si el vaciado de stdout al salir fallaba, Python salia 120 con la linea ya entregada. Ahora,
  tras el vaciado que si funciona, stdout pasa a `os.devnull`. Codex lo provoco con un stdout falso;
  una tuberia real no vuelve a escribir en un vaciado sin datos. Si abrir `os.devnull` falla, no se
  borra la recuperacion.
  (3) Una linea `recover=1` cortada, o pegada a un `recover=0`, se podia tomar por exito con los
  bloques ya borrados. Ahora `manifest.json` es la marca: el script lo escribe al final y lo limpia
  primero. Step 0b solo usa `recover=1` si el manifest existe y no esta vacio. Aqui lo rojo contra
  1681c09 es la regla de Step 0b. La variante del script ("print de recover=1 falla") es una guarda:
  pasa tambien contra 1681c09.
  (4) `recover=0 reason=sin-jsonl` con un sustituto en la ruta (argv con bytes que no son UTF-8)
  salia 1. Ahora stdout y stderr usan `errors="backslashreplace"`.
  (5) `restos=N` contaba un archivo que ya no estaba. Ahora no lo cuenta. `restos` cuenta los
  archivos de la corrida que no se pudieron borrar ni vaciar, tambien el manifest. Step 0b ya no dice
  que todos tienen texto crudo.
  (6) Un `--out-dir` que era un enlace se seguia, y los bloques se escribian en su destino. Ahora
  sale `fallo-escritura`. Solo se mira el ultimo tramo de la ruta, porque en macOS `/tmp` y `/var`
  son enlaces.
  (7) Si otro ponia un enlace en lugar de un bloque antes de la limpieza, `os.truncate` lo seguia y
  vaciaba un archivo ajeno. Ahora cada archivo se anota con su identidad (dispositivo e inodo).
  Lo que ya no es el mismo archivo no se borra ni se vacia. El vaciado usa `os.ftruncate` sobre un
  descriptor abierto con `O_NOFOLLOW`.
  El caso R3 "ni borrar ni vaciar" ahora parchea tambien `os.ftruncate`.

## [2.41.7] - 2026-09-29
Origen: Codex, ronda 1 sobre 2.39.x (`p-1892aaf627`).

### Fixed
- **`compaction-recover.py` salia 1 y dejaba texto crudo si fallaba una escritura.** Con
  `manifest.json` ocupado por un directorio, el script escribia `chunk-01.md` y caia con
  `IsADirectoryError`. Rompia el "siempre sale 0" y el bloque quedaba publicado: Step 0b solo borra
  `RECOVER_DIR` con `recover=1`. Ahora cualquier `OSError` al crear el directorio, un bloque o el
  manifest borra los archivos que esa corrida abrio y sale 0 con
  `recover=0 reason=fallo-escritura error=<excepcion>`. No borra lo que ya estaba (un directorio
  con ese nombre, el propio `--out-dir`). Caso R en `test-compaction-recover.sh` (manifest, segundo
  bloque y `--out-dir` como archivo), rojo contra 14badf1.
  - Ronda 2 de Codex sobre este arreglo (break): tres huecos. (1) Un `\ud800` suelto es JSON valido
    pero no se codifica en UTF-8: `UnicodeEncodeError` no es `OSError`, salia 1 y dejaba bloques.
    Ahora los bloques se escriben con `errors="replace"` y el tramo se recupera igual. (2) Si stdout
    fallaba en la linea final, salia 120 con los bloques escritos y sin linea: nadie sabia que
    existian. Ahora la linea se escribe y se vacia dentro del mismo `try`. (3) Un `chunk-01.md` que
    ya existia se pisaba y, si era un enlace, se escribia el texto crudo en su destino y luego se
    borraba el enlace. Ahora los archivos se abren con `"x"`: lo que ya estaba no se toca y la
    corrida sale con `fallo-escritura`. Caso R2, rojo contra la primera version de este arreglo.
  - Ronda 3 de Codex (break): tres huecos mas en el manejo del fallo. (1) Un stdout ya cerrado da
    `ValueError`, no `OSError`: salia 120 con los bloques. Ahora tambien se captura. (2) Tras
    `reconfigure(encoding=...)` stderr es estricto: un sustituto en el mensaje del error tumbaba el
    aviso y no salia ninguna linea. Ahora la linea `recover=0` sale primero y el detalle va con
    `ascii()`. (3) Si `os.remove` fallaba (directorio sin permiso), el bloque quedaba en silencio.
    Ahora se vacia con `os.truncate`; si tampoco se puede, la linea lleva `restos=N out=DIR` y Step 0b
    lo avisa. Caso R3, rojo contra la version de la ronda 2; su envoltorio exige que el script haya
    llegado a correr, porque la primera version del caso salia 1 por un `SyntaxError` propio.
- **Step 0b** trata `fallo-escritura` aparte de "no verificable": hubo compactacion y el tramo no se
  recupero, y lo dice asi en el reporte. Con cualquier `recover=0` borra `RECOVER_DIR`.

## [2.41.6] - 2026-09-29
Origen: el CI de 7c1a6b9 (2.41.5, run 36627562742) siguio rojo solo en windows-latest, en
`test-raiz-del-proyecto`, ahora con 15 asertos en vez de 18.

### Fixed
- **En Windows, `os.path.expanduser` de Python lee `USERPROFILE` e ignora `HOME`** (lo dice el
  fuente de `ntpath.expanduser`). El HOME falso de la suite no le llegaba al bloque, que buscaba el
  JSONL en el perfil real del runner y caia al respaldo `$PWD`. Los asertos que esperaban ese
  respaldo pasaban por casualidad. Ahora la suite exporta `USERPROFILE` al mismo HOME falso, en
  forma nativa. Los bloques no cambian.
  - En una instalacion real, la parte de shell del bloque usa `$HOME` y la de Python usa
    `USERPROFILE`. En Git Bash suelen ser la misma carpeta. Si un usuario las tiene distintas,
    `JSONL_DIR` y la busqueda del JSONL miran carpetas distintas. Queda dentro de `p-e68af8997f`.

## [2.41.5] - 2026-09-29
Origen: el CI de 14d6328 (run 36594995072) salio rojo solo en windows-latest, en
`test-raiz-del-proyecto` (18 asertos). macOS y Linux, en verde. Lo detecto la sesion paralela de 2.41.4.

### Fixed
- **La suite escribia el `cwd` del JSONL en forma Git Bash (`/c/Users/...`).** Claude Code en Windows
  escribe `C:\...` y codifica su carpeta desde esa forma (`C--Users-...`). Ademas, Git Bash
  convierte `$PWD` a `C:/...` al pasarlo a `python.exe`, asi que `RAIZ` sale en forma nativa. Con el
  fixture en `/c/...` nada coincidia: el `cwd` no contenia al shell y las rutas esperadas tenian
  otra forma. Ahora el fixture usa `cygpath -m` en Windows y queda igual en macOS y Linux. Solo
  cambia la suite; los bloques no se tocan.
  - Lo que esto implica para el producto: en Windows, `RAIZ` y la codificacion salen de la forma
    `C:/...` y coinciden con la carpeta que usa Claude Code. Antes de 2.41.3, el respaldo
    `${CLAUDE_PROJECT_DIR:-$PWD}` codificaba `/c/...` como `-c-Users-...` y no coincidia nunca.
    Esto se deduce de la forma de las rutas; no se ha verificado en una instalacion real de Windows.

## [2.41.4] - 2026-09-28
Origen: pendiente `p-eff86a1d3a`. El checker de ruta del proyecto de 2.39.3 cerro con la tercera ronda
de Codex en `break`. Cada ronda habia roto otra forma del analisis de bash (if, heredoc, subshell,
`$(...)` de varias lineas, `<<"1"`).
La version nueva paso cuatro rondas de revision (Codex tres, un subagente Sonnet una), todas en
`break`, cada una por huecos mas estrechos. Los arreglos de la cuarta (CRLF, `set`/`options` en R4,
limite de entorno) no pasaron por otra ronda: el usuario decidio cerrar con limites declarados.

### Changed
- **`check-project-dir-fallback.py` ya no analiza bash: exige formas exactas.** La pregunta "esta
  `$PROJECT_DIR` definida antes de usarse" no se puede responder sin un parser de bash completo, y el
  plugin no tiene dependencias. Ahora las plantillas se escriben para cumplir un contrato que se
  comprueba comparando texto, sobre lineas logicas (una linea que acaba en `\` se une con la
  siguiente, como hace el shell, asi que un nombre partido en dos lineas se ve entero):
  - R1: en codigo, `CLAUDE_PROJECT_DIR` solo aparece como `${CLAUDE_PROJECT_DIR:-$PWD}`.
  - R2: si un bloque nombra `PROJECT_DIR`, su primera linea de codigo es exactamente
    `PROJECT_DIR="${PROJECT_DIR:-${CLAUDE_PROJECT_DIR:-$PWD}}"`, y despues solo aparece como
    `$PROJECT_DIR` o `${PROJECT_DIR}`.
  - R3: un comentario que nombra cualquiera de las dos no lleva `$` ni backtick.
  - R4: un bloque que nombra cualquiera de las dos no nombra `IFS`, `set`, `shopt`, `setopt`,
    `unsetopt`, `emulate` ni `options`: con `IFS=/` un uso sin comillas da un primer trozo vacio
    (`cd ''`), y con nullglob una ruta con `*` que no calza desaparece. El Bash del agente puede ser
    zsh.
  - El fichero se lee sin convertir CRLF: el shell no une `\` + `\r`, y el checker tampoco.
  - Lo seguro que no calce con el contrato falla. El docstring nombra que garantiza y los limites
    aceptados, por clase. Entre ellos, el entorno heredado: opciones del shell y un valor de solo
    espacios en `PROJECT_DIR` o `CLAUDE_PROJECT_DIR`.
- Los comentarios al final de la linea canonica y de las lineas `ENCODED=` pasan a su propia linea
  (commands/migrate.md, setup-memory.md, templates/backfill-3t.md, checkpoint-3t.md, consolidate-3t.md,
  enrich-3t.md). Los cinco compartidos entraron con 2.41.3. El comportamiento del shell no cambia.
- `test-project-dir-fallback.sh`: los casos rojos de las tres rondas de 2.39.3 siguen en rojo. Hay
  casos nuevos para cada regla del contrato, para un tabulador vertical o un NBSP delante de la linea
  canonica, y ejecuciones reales en bash, sin entorno: la linea canonica, la forma de R1 y un bloque
  que el checker acepta, que escribe en el `memory/` del directorio de trabajo. Casos de nombres
  partidos con `\`, de `\\` par que no continua, de comentarios que no continuan y de CRLF. Cada
  una de 24 mutaciones del checker, corridas a mano, tumba la suite.

## [2.41.3] - 2026-09-28
Origen: pendiente `p-8472f7f4b7`. Codex revisó 2.39.1 y dio `break`. El hallazgo de severidad alta:
`/setup-memory`, si el agente lo corre desde un subdirectorio, crea `memory/` y su config en ese
subdirectorio. Dos hallazgos medios tienen la misma causa: `/migrate` y los Steps 8b cuentan 0 JSONL,
y backfill, consolidate y enrich apuntan al JSONL y al índice de recall del subdirectorio. El
respaldo `${CLAUDE_PROJECT_DIR:-$PWD}` de 2.39.1 da la carpeta del shell del agente, y esa carpeta
cambia con cada `cd`.

### Fixed
- **Los bloques bash que necesitan la raíz del proyecto calculan `RAIZ`.** `RAIZ` es la carpeta donde
  se lanzó la sesión: el primer `"cwd"` del JSONL de la sesión, que se busca por
  `CLAUDE_CODE_SESSION_ID` bajo `~/.claude/projects/*/`. Medido en el JSONL de esta sesión: el campo
  `cwd` de las líneas posteriores cambia con cada `cd` del agente (174 líneas en la raíz, 10 en
  `plugins/3-tier-memory`). Por eso vale solo el primero. Sin id de sesión o sin su JSONL, `RAIZ`
  vuelve al respaldo `${CLAUDE_PROJECT_DIR:-$PWD}` y nunca queda vacía. El bloque está en 8 sitios:
  `/setup-memory` Steps 2, 3b y 8b; `/migrate` Step 8b y la activación de `journal_strict`; backfill
  Step 0b; consolidate; y enrich Step 3.
  - La primera línea de código de cada bloque sigue siendo la canónica de
    `check-project-dir-fallback.py`. El contrato de formas exactas que prohíbe reasignar
    `PROJECT_DIR` llega en 2.41.4, de una sesión paralela. Por eso la raíz resuelta va en otra
    variable. El checker de 2.41.3 también pasa estos bloques, con 0 fallos.
  - No se tocó: `MEMORY_DIR="memory"`, relativo a la carpeta del shell, en consolidate y enrich.
- **`/migrate` anunciaba `journal_strict=1 activado` aunque no pudiera escribir la config.** Ahora,
  si la escritura falla, imprime `ERROR` y sale con código 1.
- `test-raiz-del-proyecto.sh` (nueva): corre cada bloque real desde `a/src` con un HOME falso. Da 11
  fallos contra 2.41.2 y 0 ahora. También comprueba que las 8 copias son el mismo texto.
- **Ronda 2 de Codex (break), arreglada en el mismo 2.41.3.** Ahora `RAIZ` es el primer `cwd` que
  no es de un subagente (`isSidechain`), y solo si el shell está DENTRO de esa carpeta.
  - Con el mismo id de sesión en varios proyectos gana el que contiene al shell. Antes ganaba el
    más reciente.
  - Una línea rota del JSONL se salta; antes tumbaba todo y el bloque volvía a `$PWD`.
  - Con `CLAUDE_PROJECT_DIR` puesta, esa variable manda.
  - La prosa de backfill Step 0b y de audit-3t Step 0 dice ahora que la raíz es `RAIZ`, no
    `PROJECT_DIR`.
  - Límites declarados: sin `python3`, o con el shell fuera de la carpeta de lanzamiento, `RAIZ` es
    `$PWD`, como antes de 2.41.3. Una ruta que acaba en salto de línea pierde ese salto al pasar
    por `$(...)`.
  - Sección 6 de la suite: 5 asertos, rojos contra b59cb8d.
- **Ronda 3 de Codex (break).** No se cambió código; los tres hallazgos quedan como límites:
  - Con `CLAUDE_PROJECT_DIR` puesta e IGUAL a `$PWD`, `RAIZ` puede salir distinta, porque el bloque
    no distingue ese caso de la variable vacía. Hace falta que `CLAUDE_PROJECT_DIR` difiera de la
    carpeta de lanzamiento, y eso no se ha visto en una sesión real.
  - Con el mismo id de sesión en dos proyectos ANIDADOS que contienen al shell, gana el JSONL más
    reciente. Un mismo id en varios proyectos es terreno sin medir de `p-9edd03e815` (sesiones
    reanudadas).
  - Una ruta con un salto de línea en medio sobrevive a `RAIZ` pero no a la codificación con `sed`
    de `JSONL_DIR`.
- **Ronda 4 de Codex (break, 1 alto + 1 medio), arreglada en el mismo 2.41.3:**
  - Una variable `PROJECT_DIR` que ya traía valor mandaba sobre `RAIZ`. El shell del agente carga
    el perfil del usuario, y `PROJECT_DIR` es un nombre común. Ahora el bloque no usa
    `PROJECT_DIR`: parte de `${CLAUDE_PROJECT_DIR:-$PWD}`.
  - En una sesión reanudada, el JSONL vive en el proyecto `a/src` pero su historial empieza con
    `cwd=a`. El bloque tomaba `a` y buscaba sus sesiones en una carpeta inexistente. Ahora `RAIZ`
    es el `cwd` cuya codificación coincide con el nombre de la carpeta donde vive el JSONL, en vez
    del primer `cwd`.
  - Sección 7 de la suite: 2 asertos, rojos contra 84feb2d.
- **Ronda 5 de Codex (break, 1 alto + 1 medio), arreglada en el mismo 2.41.3:**
  - Dos carpetas hermanas que se codifican igual (`a-b` y `a_b`) en una sesión reanudada: el bloque
    tomaba el primer `cwd` con esa codificación aunque no contuviera al shell, y luego descartaba el
    JSONL. Ahora vale el primer `cwd` que codifica la carpeta Y contiene al shell.
  - En zsh, el shell del agente en macOS, `echo "$RAIZ"` interpreta las barras invertidas:
    `pro\test` se codificaba `pro-est`. Las 8 copias usan ahora `printf '%s\n'`.
  - Sección 8 de la suite: 2 asertos (el de zsh, solo si hay zsh), rojos contra 62c8b84.

## [2.41.2] - 2026-09-28
Origen: pendiente `p-8472f7f4b7`. 2.39.0 no habia pasado por el adversario externo (Codex); el
2026-09-24 su cuenta estaba en el limite de uso. Codex la reviso hoy en HEAD y dio `break` con dos
hallazgos de severidad alta en `compaction-recover.py`. Los dos perdian el tramo compactado en
silencio (`recover=0`).

### Fixed
- **Un checkpoint interrumpido contaba como "checkpoint anterior".** Caso: compactacion, luego un
  `/checkpoint-3t` que se corta antes de escribir, luego el reintento. El script tomaba la
  invocacion cortada como checkpoint anterior. El tramo compactado quedaba antes de ella y daba
  `recover=0`, aunque nadie lo habia guardado. Ahora un checkpoint anterior solo cuenta si en su
  propio turno corrio uno de los scripts que la plantilla llama despues de Step 5:
  `ensure-frontmatter.py`, `stamp-session-id.py`, `scan-secrets.py` o `checkpoint-audit.py`.
  `journal-compact.py` no vale porque tambien corre en Step 3c. Costo aceptado: un checkpoint
  completo que se salto esos cuatro scripts cuenta como no terminado, y el siguiente recupera de
  mas. Eso cuesta un dedupe en Steps 3a/4. El error contrario pierde el tramo.
  - Medido en los 60 JSONL mas recientes de este repo: 14 de 15 checkpoints anteriores cuentan como
    terminados. El que no cuenta es un checkpoint abreviado de 2.24.7 que no corrio ningun script
    de cierre.
- **Una compactacion posterior a la marca del checkpoint actual quedaba fuera.** Solo contaban las
  compactaciones entre el checkpoint anterior y la marca del actual. Si la sesion se compacta
  entre que la skill se carga y corre Step 0b, el tramo previo ya no esta en contexto. Ahora
  cuenta toda compactacion posterior al checkpoint anterior.
- `test-compaction-recover.sh`: casos L (interrumpido, su control terminado y un script de cierre
  en otro turno) y M (compactacion tras la marca). L1, L3 y M son rojos contra 2.41.1. Los casos
  A, B, H y J marcan ahora su checkpoint anterior como terminado (`fin`).
- **Ronda 2 de Codex (break, 2 hallazgos), arreglada en el mismo 2.41.2:**
  - Alta: bastaba con NOMBRAR un script de cierre en un Bash (`cat ensure-frontmatter.py`) para dar
    el checkpoint por terminado. Ahora cuenta la SALIDA del script en el resultado de ese Bash, con
    numeros donde el fuente tiene `{sealed}` o `%d`: `SUMMARY frontmatter_sealed=N`,
    `stamped=0|1 reason=`, `SUMMARY secrets_*=N files=N` o `resumen: hecho=N parcial=N saltado=N`.
    Un Bash que lee el fuente no calza.
  - Media: una notificacion de tarea en medio del checkpoint cerraba su turno. El checkpoint, que
    si termino, contaba como no terminado. Ahora el turno solo lo cierra un prompt escrito o la
    siguiente invocacion.
  - Caso N (lectura del fuente; notificacion en medio). Rojo contra c07ae18.
- **Ronda 3 de Codex (break, 3 hallazgos altos), arreglada en el mismo 2.41.2:**
  - Una salida de cierre en cualquier Bash contaba: `cat` de un log viejo, o `ensure-frontmatter.py`
    en DRY-RUN. Ahora el Bash tiene que correr `python3`, y una salida con `DRY-RUN` no cuenta.
  - Un prompt escrito que empezaba pegando `<task-notification>` se tomaba por una notificacion.
    Ahora se usa la marca del harness, `origin.kind`: `human` en lo escrito, `task-notification` o
    `peer` en lo inyectado. Se midio en 300 JSONL: 393 `human`, 93 `task-notification`, 45 `peer`.
    Sin `origin` (versiones anteriores del harness) se sigue mirando el contenido.
  - Un Edit autonomo hecho tras cerrar el checkpoint anterior, y antes de un prompt nuevo, quedaba
    fuera del tramo. Este hueco ya existia en 2.39.0. Ahora el tramo empieza en la linea siguiente
    a la salida de cierre, no en el siguiente inicio de turno.
  - Ya no se exige que el Bash salga sin error. En un checkpoint real, el Bash salio con codigo 6
    por otro comando y `ensure-frontmatter.py` si termino.
  - Caso O. Rojo contra 924766f.
- **Medido con el criterio final** sobre los 2561 JSONL de esta maquina: 60 de 65 checkpoints
  anteriores cuentan como terminados. De los 5 que no cuentan, 4 nunca corrieron los scripts de
  cierre. El quinto siguio durante varios prompts escritos: hizo preguntas y el usuario contesto.
  En los 5 casos, el siguiente checkpoint recupera de mas. Eso cuesta un dedupe, no un tramo
  perdido. El "14 de 15" anterior media el criterio por nombre.

- **Ronda 4 de Codex (break, 2 hallazgos altos):**
  - `stamped=0 reason=no-existe-la-ficha` contaba como cierre. Ahora solo cuenta `stamped=1`.
    Caso P, rojo contra 84feb2d. La medicion no cambia: 60 de 65 sobre 2600 JSONL.
  - El otro hallazgo queda declarado abajo (mensaje `peer`).
- **Ronda 5 de Codex (break, 2 hallazgos altos):**
  - `checkpoint-audit.py` tambien se corre como diagnostico sobre una ficha a medias, y su
    `resumen:` contaba como cierre. Ya no cuenta: el audit (7a) sale de las senales.
  - `python3 ensure-frontmatter.py memory | tail -n 1` quita la linea DRY-RUN y deja
    `SUMMARY frontmatter_sealed=N`. Ahora las salidas de 5c y 5d solo cuentan si el comando lleva
    `--apply`, y de 5d solo `secrets_redacted`.
  - Senales finales: `SUMMARY frontmatter_sealed=N` o `SUMMARY secrets_redacted=N files=N` con
    `--apply`, o `stamped=1`. Medido otra vez: 60 de 65.
  - Caso Q, rojo contra 62c8b84. La primera version de Q tenia una linea con JSON invalido:
    `load()` la saltaba y el caso pasaba contra el codigo viejo sin probar nada. El caso Z comprueba
    ahora que toda linea de los fixtures parsea.

### Limites declarados (no arreglados)
- Un mensaje de otra sesion (`origin.kind=peer`) no cierra el turno del checkpoint, porque llega a
  mitad de checkpoints que luego siguen (medido en esta sesion). Si ese mensaje encarga otro
  trabajo y ese trabajo corre `ensure-frontmatter.py --apply`, el checkpoint abandonado cuenta
  como terminado.
- Un Bash que corre `python3` y ademas imprime un log viejo con una salida de cierre falsifica el
  cierre.
- La salida de cierre depende del formato de 4 scripts. Si uno cambia su linea de resumen, sus
  checkpoints cuentan como no terminados: el siguiente recupera de mas.
- Siguen abiertos dos hallazgos medios de la ronda 1: bloques desbalanceados con entradas de
  tamano muy distinto, y un fallo de escritura que rompe "siempre sale 0".

## [2.41.1] - 2026-09-28
Origen: el CI de windows-latest falla desde 2.39.3/2.40.0 (corridas 36460288399, 36461145344,
36466849883) en `test-plan-reopen`, `test-research-rename` y `test-session-amend`. macOS y Linux,
en verde. Solo cambian las suites: el compactador no se toca.

### Fixed
- **El caso "la escritura del indice falla" no hacia fallar nada en Windows.** Las tres suites lo
  provocaban con `chmod 555` sobre `memory/`. Git Bash ignora ese modo en un directorio, asi que en
  Windows el indice se escribia a la primera, la anotacion quedaba viva (con razon) y el reintento
  no tenia nada que aplicar. Los asertos median un fallo que no habia ocurrido. Ahora
  `romper_indice` pone ademas el indice en solo lectura: Windows niega el `os.replace` sobre el.
  Un aserto nuevo, "el fallo ocurrio: indice intacto", comprueba que la escritura fallo de verdad
  antes de mirar la recuperacion.
  - Reproducido en macOS: sin el `chmod 555` salen exactamente los 7 fallos del CI. Con el fichero
    bloqueado (`chflags uchg`, que niega el rename sobre el como Windows) y sin tocar el
    directorio, las tres suites pasan.
- **`shasum` no existe en Git Bash**: en Windows los "indice intacto" comparaban "" con "" y
  pasaban sin medir nada. Ahora el hash sale de Python (`hash_`).

## [2.41.0] - 2026-09-28
Origen: pendiente `p-532174ff63`, verificar el aviso del Step 7a en instalaciones reales. Medido
sobre los transcripts de los otros proyectos que usan el plugin, commits `checkpoint:` entre
2026-09-19T20 y 2026-09-28T15:50 (`python3 tools/medir-aviso-7a.py 2026-09-19T20 2026-09-28T15:50`):
- El hook corria y escribia su aviso: 56 commits sin audit previo, en 5 proyectos. Pero el aviso no
  llegaba al agente. La salida en texto plano de un PreToolUse no se entrega al modelo:
  `bin/verify-hook-delivery.sh` lo midio el 2026-09-14 y otra vez el 2026-09-28 con Claude Code
  2.1.283 (PRE: NO, POST: NO, PROMPT: SI). Quedaba en el transcript y nadie lo leia.
- Ademas estaba enganchado al momento equivocado. El commit del checkpoint es Step 6 y el audit es
  Step 7a, que no puede ir antes porque mide ese commit. En 50 de 67 sesiones el primer commit de
  checkpoint precedia al audit: el aviso saltaba en casi todo checkpoint bien hecho.
- Y avisaba en falso en 41 de 81 commits que si tenian una corrida real antes: el agente arma la
  ruta con `JBIN=$(cat ...)`, y el hook descarta toda sustitucion de comandos desde 2.30.0.

### Changed
- **La vigilancia del Step 7a pasa del commit al cierre del turno.** `checkpoint-close-guard.sh`
  (Stop) corre el mismo `checkpoint-audit.py` sobre la ficha final y exige en la respuesta su linea
  `resumen:` y la clave de cada paso que hoy sale `SALTADO` (sin contar los `snippet.*`, que ya
  revisaba). No infiere nada del transcript ni compara los numeros del resumen: Step 8 corre despues
  de 7a y cambia legitimamente los checks del snippet. Solo en un turno que corrio `/checkpoint-3t`,
  y solo para fichas con fecha desde 2026-09-28.

### Removed
- **`checkpoint-audit-nudge.sh` y su test.** El PreToolUse del commit se retira de `hooks.json`.

### Known limits
- Si el turno no escribio ni imprimio ninguna ficha, el guard no tiene que revisar y calla (checkpoint
  cortado o repartido en varios turnos). Tampoco encuentra la ficha si se imprimio con una variable
  (`print-como-retomar.py "$SF"`): no expande variables. Este limite ya afectaba al resto del guard.
- El guard exige la FORMA de la salida (cada SALTADO en una linea `SALTADO  <clave>`, y un
  `saltado=` pegado no menor que los que ve hoy), no solo subcadenas: un `resumen:` inventado con
  `saltado=0` ya no basta. Pero vigila la omision, no la falsificacion: una salida real presentada
  como "ejemplo" dentro de un bloque de codigo, o copiada linea a linea a mano, pasa. El bloque de
  codigo no se descarta porque es la forma normal de pegar la salida.
- No compara el `hecho=N` pegado con el del audit: Step 8 corre despues de Step 7a y cambia
  legitimamente los checks del snippet. Si el audit falla dentro del guard, el chequeo de los
  SALTADO se salta sin bloquear (la politica del guard ante sus propios errores); la linea
  `resumen:` se sigue exigiendo.

## [2.40.0] - 2026-09-27
Origen: pendiente `p-fd3d3bdcab`, ultima pieza de la Fase 2 de la familia de correccion y reversa
del journal. `session.add` rellena Status/Resumen/Commit de una fila existente y nunca toca la
Fecha (celda 0) ni el alias (celda 1, `[[sessions/<slug>\|alias]]`), asi que una sesion con fecha
o alias equivocados no tenia correccion por evento, y con `journal_strict` tampoco a mano. Diseno:
CHANGELOG 2.31.0, "2. session.amend".

### Added
- **Evento `session.amend --slug S [--date D] [--alias A]`** (15.º tipo). Reescribe SOLO la Fecha
  y/o la celda Sesion de las filas cuya celda Sesion ES el enlace de esa sesion.
  - *Ancla*: la celda 1 entera (`SESSION_CELL_RE`) de una fila de tabla (cabecera + separador,
    4 o 5 columnas), no la fila: una fila cuyo Resumen cita la sesion no se toca, ni una fila `|`
    suelta fuera de toda tabla. Todas las filas de la sesion, no la primera. El emisor lee la fila
    con la MISMA funcion del compactador (`session_owned_rows`, cargada del fichero de al lado), no
    con una copia.
  - *El slug no cambia*: es el nombre del fichero. El alias nuevo queda como
    `[[sessions/<slug>\|<alias>]]`. El amend corrige el indice, no el fichero de la sesion ni su
    `date:`.
  - *No poda*. Si podara, una fecha corregida hacia atras en una tabla con una fila de mas
    expulsaria la propia fila recien corregida. La poda por fecha sigue en `session.add`, que ya la
    ordena por la fecha nueva. Tampoco llama a `need_table` ni a `heal_session_table`. Solo cambian
    las celdas 0 y 1 de las filas de la sesion; las demas celdas de esas filas conservan su
    contenido (la fila se reescribe con el espaciado de `join_cells`, como en `session.add`), y el
    resto del fichero solo cambia en `updated:`.
  - *Replay, por celda*: `session-fecha-<slug>` / `session-alias-<slug>` + ts del evento en
    `.journal/reabiertos.log`, comparado por orden (`<=`) como `research.rename`. Una celda cuyo ts
    es anterior o igual al ultimo anotado para ESA celda no se toca (WARN si es anterior). El
    replay del ultimo amend es noop aunque la celda se haya editado a mano despues. Una clave por
    celda y no por sesion: con una sola, un amend de la Fecha que llegaba con ts anterior a un
    amend del alias ya aplicado se descartaba como replay sin serlo. Sin ts: cuarentena
    `malformed`.
  - *Actualizacion perdida, por celda*: el emisor copia de la fila viva `fecha_vieja` y
    `sesion_vieja` (o se pasan con `--fecha-vieja`/`--sesion-vieja`), y el compactador exige que
    la celda siga diciendo eso. Dos amends de la misma celda a valores distintos emitidos antes de
    compactar: el segundo va a cuarentena `celda-cambiada`. Al mismo valor: el segundo es noop. De
    celdas distintas: aplican los dos, en cualquier orden de ts.
  - *Filas duplicadas que no coinciden*: si las filas de la sesion que aun no tienen el valor nuevo
    no dicen lo mismo en esa celda, no hay valor de partida: el emisor se niega y un evento escrito
    a mano va a cuarentena `filas-distintas`. Los dos dicen como salir: un `session.add` de la
    sesion fusiona las filas (`heal_session_table`), y el amend aplica despues.
  - *Una fila con la Fecha vacia tambien se corrige*: `fecha_vieja` puede ser `""`; se exige que
    el campo este, no que tenga texto.
  - *Un amend solo de alias no lleva fecha*. `session.add` toma `slug[:10]` si falta `--date`; el
    amend no, porque esa fecha por defecto desharia un amend de fecha anterior.
  - *Validacion en las dos puntas*: fecha con forma `YYYY-MM-DD` y real; alias no vacio y sin
    `|`, `[`, `]` ni `\`, rechazado, no escapado.
  - Sin fila de tabla y sin `--fecha-vieja`/`--sesion-vieja`, el emisor sale con error sin emitir;
    un evento sin fila (escrito a mano, o con los valores viejos pasados) va a cuarentena
    `no-fila`, que recuerda que la poda de `session.add` pudo haberla quitado.
- `test-session-amend.sh`: el criterio del diseno (la fila corregida sigue ahi, y es el siguiente
  `session.add` el que la poda si le toca) y los bordes del replay, las guardas, las filas
  duplicadas y el emisor. Rojo contra 2.38.0 y contra 2.39.2: los asertos que pasan alli son los
  que un tipo desconocido tambien cumple (fichero intacto, rechazo, nada anotado) y el que prueba
  la fusion de filas de `session.add`, que ya existia. Si falta `chflags`, el caso
  29 se salta, la ultima linea lo cuenta (`N saltados`) y `tools/run-tests.sh` ya no da TODO VERDE
  sino VERDE CON SALTOS.
- `tools/mutation-session-amend.py`: la lista de mutaciones de este codigo, con el texto exacto
  que cambia cada una y la suite que debe caer. Sale 1 si alguna no se aplica exactamente una vez
  (SIN PROBAR) o si su suite no cae por un aserto `FALLA` (una suite que revienta no cuenta); al
  publicar 2.40.0 caen todas. Incluye la poda copiada tal cual de
  `session.add` (por eso el caso de la tabla llena usa una fila de mas: con la tabla justa esa
  poda no borra nada) y la inversion del orden anotar/escribir. Se corre a mano, fuera de
  `run-tests.sh`, para no atar el runner a textos que cambian.

### Fixed
- **`research.rename` (2.38.0) y `plan.reopen` (2.37.0) perdian la correccion si fallaba la
  escritura del indice.** Anotan el ts del propio evento en `reabiertos.log` ANTES de escribir, y
  con razon (sin registro no hay proteccion frente al replay). Pero si despues `atomic_write`
  fallaba (disco, permisos), la anotacion quedaba: el evento seguia en `pending/`, y el siguiente
  compactador veia su propio ts ya anotado y lo archivaba como replay, sin aplicarlo. Ahora los
  tres eventos escriben con `escribir_anotado`: si la escritura falla, ANULAN sus anotaciones y
  re-lanzan; el evento sigue en `pending/` y el reintento aplica.
  - *Anular es agregar, no reescribir*: una linea `clave<TAB>-ts<TAB>fecha` al final del registro,
    la misma operacion (append) que acaba de funcionar al anotar. `ts_registrados` cuenta cada ts
    como multiconjunto (anotar, anular y volver a anotar en el reintento lo deja vivo). El registro
    sigue siendo append-only: no hay truncado, ni rename que cambie sus permisos, ni dependencia de
    poder mover el evento a `quarantine/`. (Dos versiones intermedias lo reescribian; los
    adversarios midieron en ellas un registro vaciado por una muerte a mitad, permisos `640` que
    pasaban a `644`, y la anotacion viva cuando el registro admite append pero no rename.)
  - Si la anulacion misma no se puede escribir, el evento va a cuarentena `no-registro`, que nombra
    las anotaciones que quedaron vivas y como anularlas.
  - *Residuos, declarados*: (1) si el proceso MUERE entre anotar y escribir el indice, no corre
    codigo que anule, y el reintento archiva el evento como replay; es el mismo hueco que
    `plan.reopen` y `research.rename` tienen desde que salieron, y no lo cierra esta version. (2) Si
    el append de la anulacion falla justo despues de que el de la anotacion funciono Y ademas no se
    puede mover el evento a `quarantine/`, el compactador sale con error y la anotacion queda viva.
  - *Compatibilidad*: un compactador anterior a 2.40.0 ignora la linea de anulacion (su campo no es
    numerico) y veria la anotacion como viva. Solo importa si se baja de version con una anulacion
    de `plan-`/`research-` en el registro.
  - Tests: el caso `chmod 555` sobre `memory/` de `test-research-rename.sh` y de
    `test-plan-reopen.sh` es rojo contra 2.39.2; otro caso en las tres suites (registro de solo
    lectura: cuarentena `no-registro`, indice intacto) fija el orden anotar-antes-de-escribir. En
    `test-session-amend.sh`: registro que admite append pero no rename con `memory/` y
    `quarantine/` sin escritura (se salta donde no hay `chflags`), anulacion que falla por
    inyeccion (cuarentena `no-registro`), y fallo + reintento + edicion a mano + replay (noop: el
    multiconjunto).
- **El README contaba un tipo de evento de menos**: nunca nombro `pendiente.block`, asi que decia
  "Thirteen" con catorce. Ahora lo nombra y cuenta los quince del `--type` de `journal-emit.py`
  (lo encontro el adversario externo).

### Changed
- Portadores de la lista de tipos: cabecera del compactador y del emisor, docstrings de
  `anotar_reabierto`/`ts_registrados` (nuevas claves), README ("Fifteen event types"),
  `journal-guard.sh`, `bash-journal-nudge.sh` y `/checkpoint-3t` Step 2.

Con esto la Fase 2 del plan queda completa: `plan.reopen` (2.37.0), `research.rename` (2.38.0) y
`session.amend`.

## [2.39.3] - 2026-09-27
Origen: pendiente `p-9d5e07e233`. 2.39.1 limpio a mano, con un recorrido de un solo uso, los
bloques bash que usaban la ruta del proyecto sin respaldo. Nada impedia que volvieran.

### Added
- **`bin/check-project-dir-fallback.py` + `bin/test-project-dir-fallback.sh`**: recorre cada
  bloque de shell de `templates/` y `commands/`: sin etiqueta o ```bash/sh/shell/zsh/console, con
  sangria, dentro de una cita `>` o anidado en un ````markdown. Solo exime una etiqueta explicita
  de otro lenguaje (```text, ```json).
  - R1: falla cualquier mencion de `CLAUDE_PROJECT_DIR` fuera de un comentario que no sea
    `${CLAUDE_PROJECT_DIR:-X}` con X no vacio. Cubre la forma desnuda, `${...}`, `${...-X}`,
    `${#...}`, la aritmetica, los respaldos vacios `:-}`, `:-""}`, `:-''}` (callan a `set -u` pero
    siguen dando vacio) y un respaldo que es otra variable (`:-${EMPTY}`, `:-$HOME`): X tiene que
    ser $PWD, $(pwd), otro `${CLAUDE_PROJECT_DIR:-...}` o un literal. Limite: no ve un acceso
    indirecto armado en ejecucion (`v=CLAUDE_PROJECT_""DIR; echo "${!v}"`).
  - R2: falla `$PROJECT_DIR` (tambien `${#...}` y pegada a otra variable, `$FOO$PROJECT_DIR`)
    usada sin definirla antes en el MISMO bloque. `${PROJECT_DIR:-X}` siempre vale. La definicion
    vale solo en su nivel: dentro de un if, una funcion o un subshell se olvida al salir, y en otra
    rama (`else`) no cuenta; tambien con `function f {`. No definen: `[ ] && PROJECT_DIR=x`,
    `PROJECT_DIR=x cmd` (prefijo de un comando), `PROJECT_DIR=x | cmd` y `PROJECT_DIR=x &`
    (subshell), una asignacion dentro de un `$(...)` o `<(...)` de varias lineas, una linea de
    heredoc (con cualquier delimitador: `<<\SH`, `<<"1"`; `<<<` es un here-string y no abre
    nada), `PROJECT_DIR="$PROJECT_DIR/x"`. Si definen: `export`,
    `declare`, `readonly`, `local` y `read ... PROJECT_DIR`.
  - Contra el arbol de 2.39.0 (025ebb2) marca 18 lineas: las 10 que 2.39.1 arreglo (las formas
    `ENCODED=$(echo "$CLAUDE_PROJECT_DIR"`, mkdir, cat > e if -f) y 8 de los tres bloques de prosa
    sin etiqueta que ahora son ```text.
  - Suite: 63 asertos, y el total esta fijado: si un cambio salta casos, cae. Si `mktemp` falla
    sale con FAIL, no con un verde sin casos. Plantillas sinteticas rojas por forma que comprueban
    `linea:regla`, verdes sin falso positivo, y el arbol real en verde. El arbol real da 107 bloques de shell, igual que una
    cuenta independiente en awk con pila de anidamiento: ningun bloque se trago a otro.
  - Mutaciones: 17, una por mecanismo del checker, corridas A MANO en la sesion del 2026-09-28
    sobre copias en un temporal; las 17 tumban la suite. No quedan en un arnes:
    `tools/mutation-check.sh` no tiene caso para este checker.
- **Tres bloques de prosa o salida de ejemplo pasan a ```text** (`audit-3t.md` Step de settings,
  `migrate.md` salida `[MISSING]`, `setup-memory.md` variables): antes no tenian etiqueta.

Historia: la primera version solo miraba ```bash y dejaba fuera los bloques sin etiqueta "porque
solo traen prosa". El adversario externo (Codex) lo rompio: `checkpoint-3t.md` Step 6c tiene un
`git commit` ejecutable sin etiqueta. Tambien hallo 5 huecos de R1/R2. La ronda 2 confirmo esos 6
cerrados y hallo 5 mas: la suite salia verde si `mktemp` fallaba, `function f {`, `| cmd` y `&`,
`<<\SH` y el respaldo `:-${EMPTY}`. La ronda 3 confirmo esos 5 y hallo 3 mas: asignaciones en
`$(...)` de varias lineas, el delimitador `<<"1"` y que "15 mutaciones" no tenia evidencia
guardada (ahora dice como corrieron). Todos los hallazgos de codigo tienen caso rojo arriba.

### Fixed
- **`test-checkpoint-close-guard.sh` rojo desde el 2026-09-27**: su `_pendientes.md` de prueba
  traia `_revisar: 2026-09-27`. `print-pendiente-opcional.py` usa la fecha real, asi que desde ese
  dia el pendiente pasaba a vencido y le ganaba al Alta que el caso 2.35.0 espera. La fecha pasa a
  2099-09-27.

## [2.39.2] - 2026-09-25
Origen: pendientes `p-d1a1ce615f` y `p-c9410e7764`. Al preguntar el usuario "¿falto algo de tu
checkpoint?" tras 2.39.1 salieron dos fallos que `checkpoint-audit.py` habia dado por buenos.

### Added
- **`checkpoint-audit.py` `indice.commit`**: la fila de la ficha en `_session-index.md` tiene que
  traer algo en la celda Commit (el hash de Step 6c o `N/A` de Step 6d). `indice.sesion` solo
  miraba que la fila existiera. Step 7a corre despues de Step 6, asi que vacia no es un estado
  intermedio. Tambien marca el relleno conocido: `filled in Step 6` (lo que escribe el Fallback
  sin JBIN de Step 2) y `<…hash…>`. No exige una forma (hash o N/A): otras instalaciones escriben
  celdas legitimas distintas, como dos hashes. Sin columna Commit, o sin fila de la ficha, no aplica.
  - Pasado por las 94 fichas reales de este repo: 5 sesiones (2026-09-22..23) tenian la celda
    vacia, ademas de las 2 de 2026-09-24/25 que origino esto; todas sin commit de memoria (`memory/` esta en `.gitignore` y no se comitea desde el
    2026-09-12). Se llenaron con `N/A` por el journal.
- **`checkpoint-audit.py` `calendario.duplicado_entre_fichas`**: `SALTADO` si otra ficha tiene un
  recordatorio con fecha futura (`### FECHA` de su `## Recordatorios de calendario`) para el mismo
  `_id:` que un recordatorio futuro de esta. Uno ya pasado es historia y no cuenta.
  - Pasado por las mismas 94 fichas: `p-e685e9c92a` tiene bloque vivo para el 2026-09-27 en tres
    fichas y `p-68ca78de7e` para el 2026-09-28 en dos. No se tocaron: cual queda es decision del
    usuario, que puede tener ya agendado cualquiera de ellos.

### Changed
- **`/checkpoint-3t` Step 8c y 8c-2, `/backfill-3t`: un pendiente, un recordatorio vivo.** El
  control de arriba chocaba con la regla vieja: Step 8c mandaba imprimir recordatorio por cada
  pendiente "nuevo o reconciliado" con fecha futura, asi que tocar un pendiente ya agendado lo
  re-imprimia (de ahi los tres de `p-e685e9c92a`). Ahora: misma fecha y alcance → solo la linea
  `- p-… ya agendado para <FECHA> en [[sessions/…]]`; fecha o alcance distintos → bloque nuevo, y
  el de la ficha vieja se reemplaza por una nota que apunta al nuevo. El hook de cierre solo cuenta
  bloques `### FECHA`, asi que la linea de referencia no le exige nada. `pendientes.3a` y
  `snippet.futuro_duplicado` si la leen: cuenta como reconciliacion y como id reservado (el
  adversario midio que, sin eso, la regla nueva dejaba ciegos a los dos).
- 14 asertos nuevos en `test-checkpoint-audit.sh` (182); los que prueban un fallo son rojos contra
  2.39.1.

## [2.39.1] - 2026-09-25
Origen: pendiente `p-6a7cbeb647`. El adversario de 2.39.0 midio que `CLAUDE_PROJECT_DIR` llega
VACIA a las llamadas Bash del agente; Step 0b se arreglo en 2.39.0, pero el mismo patron
(`ENCODED=$(echo "$CLAUDE_PROJECT_DIR" | sed ...)`) seguia en cuatro plantillas mas y en dos
comandos del plugin (`commands/`), que la primera busqueda —solo en `templates/`— no miro; lo
encontro el adversario.

### Fixed
- **`/checkpoint-3t` Step 5c-bis nunca sellaba el `session_id`.** El dir quedaba en
  `~/.claude/projects/` y el sello salia `no-hay-jsonl-para-ese-id` (ya visible en la sesion
  d971c55a, linea 2569). Sin sello, `/backfill-3t` dependia de su segunda capa para no duplicar.
  - `stamp-session-id.py --projects-root DIR` (por defecto `~/.claude/projects`): si
    `<jsonl-dir>/<id>.jsonl` no existe, busca `<projects-root>/*/<id>.jsonl`. Si el UUID aparece en
    mas de un proyecto, falla cerrado (`id-en-varios-proyectos`). Las guardas de fecha y de sello
    ajeno no cambian: una ficha de otra fecha sigue sin sellarse por la via nueva.
  - 3 asertos nuevos en `test-backfill-dedup.sh` (45 en total); 2 rojos contra 2.39.0.
  - Verificado con el bloque de la plantilla corrido tal cual en una sesion real, desde el repo y
    desde `/tmp`: `stamped=1`. El codigo de 2.39.0 en el mismo caso: `stamped=0`.
- **Mismo patron en `backfill-3t`, `consolidate-3t`, `enrich-3t` y `audit-3t`**: ahora usan
  `${CLAUDE_PROJECT_DIR:-$PWD}`. Con la variable vacia, `/backfill-3t` se detenia con "No JSONL
  session files found", y `/consolidate-3t` y `/enrich-3t` apuntaban el indice de recall a
  `~/.claude/projects//.recall-index.jsonl`.
- **`/migrate` y `/setup-memory`: cinco bloques bash usaban la ruta del proyecto sin respaldo.**
  Step 8b de los dos contaba 0 JSONL ("no hay historial para backfill"); `setup-memory` Step 2
  hacia `mkdir /memory/...` (en la raiz del disco) y Step 3b escribia `/memory/.memory-config`; el
  bloque `journal_strict` de `migrate` fallaba al escribir y aun asi imprimia "activado". Ahora
  todo bloque que usa `$PROJECT_DIR` la define en su primera linea con
  `${PROJECT_DIR:-${CLAUDE_PROJECT_DIR:-$PWD}}` (el shell del agente no conserva variables entre
  llamadas). Comprobado por bloque, no por muestra: un script recorre cada bloque bash de
  `templates/` y `commands/` y no queda ninguno que use la ruta sin definirla. Medido: los cinco
  bloques, corridos tal cual sin las variables, escriben dentro de la carpeta de trabajo; los dos
  de 8b cuentan los 59 JSONL de este repo. (La primera pasada arreglo solo 2 de los 5; lo
  encontro el adversario.) Los hooks de `bin/*.sh` conservan
  `$CLAUDE_PROJECT_DIR` a proposito: todos hacen `source resolve-project-dir.sh`, que la resuelve
  del stdin del hook antes de usarla.

## [2.39.0] - 2026-09-24
Origen: reporte de usuarios del plugin que dejan que su sesion se compacte una o varias veces antes
de correr `/checkpoint-3t`. El checkpoint escribe lo que el agente tiene en contexto, y tras una
compactacion eso es un resumen: los learnings, pendientes, planes y research del tramo compactado se
perdian. El JSONL de la sesion los conserva todos — la compactacion solo agrega una linea
`{"type":"system","subtype":"compact_boundary"}` y no borra nada.

### Added
- **`bin/compaction-recover.py`** — detecta si hubo compactacion despues del ultimo checkpoint de
  la sesion y escribe ese tramo en bloques limpios (`chunk-NN.md` + `manifest.json`) en un
  directorio temporal fuera de `memory/`.
  - *Que tramo*: desde el primer inicio de turno tras el checkpoint anterior hasta la ULTIMA
    compactacion; lo posterior sigue vivo en contexto. Inicio de turno es un prompt, pero tambien lo
    que despierta al agente sin prompt escrito (notificacion de tarea, mensaje de otra sesion, tick
    de loop): con "solo prompts" un tramo movido por notificaciones daba `recover=0` y se perdia
    (lo encontro el adversario). Sin ningun inicio de turno, empieza justo tras el checkpoint
    anterior; con una compactacion en medio nunca devuelve `recover=0`. Sin checkpoint anterior,
    desde la linea 1. Varias compactaciones se juntan.
  - *Donde esta el JSONL*: `CLAUDE_PROJECT_DIR` llega VACIA a las llamadas Bash del agente (medido
    en esta sesion; el mismo patron ya habia fallado en Step 5c-bis). Step 0b usa `$PWD` como
    respaldo y el script, si `<jsonl-dir>/<session-id>.jsonl` no existe, busca el id bajo
    `~/.claude/projects/*/` (es un UUID; no puede confundirse). Sin esto el paso quedaba inerte:
    `recover=0 reason=sin-jsonl` en toda sesion.
  - *Checkpoint actual vs anterior*: la marca de la invocacion en curso ya esta en el JSONL cuando
    corre el script, asi que el ultimo grupo de marcas es el actual y el penultimo el anterior. Una
    invocacion deja hasta tres marcas (`<command-name>/checkpoint-3t`, `Launching skill:
    checkpoint-3t`, el isMeta "already loaded"); se agrupan por `promptId`.
    Solo cuentan en la forma en que
    el harness las escribe: un Read o grep que DEVUELVE esa cadena (p. ej. leyendo esta plantilla)
    o un prompt que la menciona en prosa no es un checkpoint — si lo fuera, esa lectura haria de
    "checkpoint anterior" y el tramo se perderia en silencio con `recover=0`.
  - *Que conserva*: texto del usuario y del asistente, preguntas AskUserQuestion con su respuesta,
    argumentos de comandos slash, `cross-session-message` (llegan como isMeta y pueden ser el
    encargo que origino el tramo), notificaciones de agentes, y un rastro corto de cada
    herramienta (ruta, comando, 400 caracteres por lado de cada edicion). Descarta resultados de
    herramientas, subagentes, system-reminders, cuerpos de skills y los resumenes de compactacion.
    Medido: una sesion real de 983K tokens previos a la compactacion queda en ~105K caracteres,
    dos bloques balanceados de ~53K; otra de 1.4M tokens, en ~138K.
  - Siempre sale 0: `recover=0 reason=...` sin compactacion, con checkpoint posterior, sin JSONL o
    sin session id. `--until-line N` evalua el archivo como si terminara ahi (pruebas/auditoria).
- **`/checkpoint-3t` Step 0b** (corre siempre, antes del slug): llama al script; si `recover=1`,
  lanza un subagente Sonnet por bloque, en paralelo, con un prompt fijo que devuelve candidatos en
  JSON (resumen, cambios, decisiones, learnings, pendientes, planes, research, callejones). Los
  candidatos son ENTRADA de los Steps 1-5 — pasan por la misma reconciliacion y dedupe que lo que
  hay en contexto, no emiten eventos por su cuenta — y la evidencia mas reciente gana (contexto
  vivo > bloque posterior > bloque anterior). Sin herramienta Agent, el agente lee los bloques el
  mismo. El directorio temporal se borra en cuanto hay candidatos. El hook PreCompact no cambia:
  checkpointear antes de compactar sigue siendo lo mejor; esto es la red de seguridad.
- **`bin/test-compaction-recover.sh`** — 40 asertos sobre JSONL sintetico: tramo exacto entre
  checkpoint y compactacion, checkpoint posterior, dos compactaciones, marcas multiples de una
  invocacion, marcas falsas dentro de un Read o de prosa, tramo abierto por una notificacion o
  sin turno nuevo, busqueda del JSONL por session id, isMeta, argumentos de comando, cortes
  entre entradas y bloques balanceados.

### Limites conocidos
- Una sesion reanudada con `--resume` que el harness escribe en OTRO archivo JSONL no se sigue
  hasta el archivo original.
- `CLAUDE_CODE_SESSION_ID` sigue sin documentar (ver Step 5c-bis); sin ella el paso dice
  "no verificable" en el reporte y el checkpoint sigue normal.

## [2.38.0] - 2026-09-23
Origen: pendiente `p-9a59328616` (Fase 2 de la familia de correccion y reversa). Diseno en [2.31.0],
"1. `research.rename`". El hueco: el Tema es la celda 0 de la fila de research y ningun evento la
reescribe — `research.upsert` no la toca ni en Active ni en Completed —, asi que un tema equivocado
no tenia correccion por evento, y con `journal_strict=1` tampoco a mano.

### Added
- **`research.rename --slug S --tema T [--tema-viejo V]`** (13.º tipo de evento). Reescribe SOLO la
  celda Tema de las filas cuyo Archivo es `[[research/<slug>]]` (con o sin alias), en Active y en
  Completed: un research reabierto a mano vive en las dos, y renombrar una sola lo dejaria con dos
  nombres. Anclado a la CELDA Archivo, nunca a la fila: una fila que solo cita el research no es
  suya. Ninguna fila cambia de forma.
  - *Replay del propio evento*: anota `research-<slug>` + ts del evento en `.journal/reabiertos.log`
    ANTES de escribir, y un rename con ts anterior o igual al mayor anotado es noop (con WARN si
    es anterior). Sin esto, A->B, B->C y el replay de A->B devolvia la fila a B — la leccion de
    `plan.reopen` en 2.37.0. El contrato de 2.31.0 solo pedia "la celda ya es el tema nuevo ->
    noop", que no cubre ese caso. Un rename sin ts va a cuarentena `malformed`.
  - *Actualizacion perdida*: `--tema-viejo` (el emisor lo lee de la fila viva si no se pasa) tiene
    que seguir siendo el tema de la celda. Dos renames del mismo tema emitidos antes de compactar:
    el segundo va a cuarentena `tema-cambiado` en vez de pisar al primero. Mismo patron que
    `pendiente.update --text-prefix`. Es un campo que el contrato no tenia; lo pide tambien la
    cuarentena siguiente, que sin el tema viejo no se puede distinguir de "no hay fila".
  - *Filas `(inline)`*: no se renombran, cuarentena `sin-identidad` con el camino (darle fichero
    primero). Una fila sin ninguna coincidencia: cuarentena `no-fila`. Tabla de formato viejo:
    `research-legacy`, como el resto de escrituras de research.
  - El emisor rechaza (exit 1, sin emitir) un rename cuyo slug no tiene fila y sin `--tema-viejo`.

### Changed
- **Al madurar, la fila de Completed conserva el Tema de la fila de Active.** Antes se reconstruia
  con el tema del EVENTO, asi que un `research.upsert --status completed` emitido por quien aun
  conocia el tema viejo deshacia un rename. Coherente con la rama `active`, que nunca toco la celda
  0. Un research que nace ya completado (sin fila previa en Active) sigue usando el tema del evento.
  Afecta a instalaciones existentes solo si alguien emitia un `completed` con un tema distinto al
  de su fila, que era la unica forma (involuntaria) de cambiar un tema; ahora es `research.rename`.

### Tests
- `bin/test-research-rename.sh` (nuevo, 18 casos / 48 asertos). Contra 2.37.0 fallan 35. Los casos
  1-3 y 4 son las dos corridas del criterio verificable de 2.31.0; el 6 es el replay del propio
  rename tras uno posterior.
- `bin/test-research-row-lookup.sh` caso 27: madurar conserva el Tema de Active, y un research sin
  fila previa conserva el suyo.
- Mutaciones a mano (copias en temporal, sin tocar el arbol): quitar la guarda de replay, la de
  tema-cambiado, la de sin-identidad, el registro, la guarda legacy, el rename de todas las filas o
  el tema de Active al madurar hace caer al menos un aserto cada una, y `<=` -> `<` en la guarda de
  replay tambien (caso 18). No es equivalente, como se creyo primero: el replay del ULTIMO rename
  despues de una edicion a mano de la celda daba noop con `<=` y cuarentena `tema-cambiado` con
  `<` (lo encontro un adversario en Sonnet). 8 mutaciones, 8 caen.

## [2.37.1] - 2026-09-23
Origen: pendiente `p-49996efc69`. El estado publicado de 2.30.0 de `checkpoint-audit-nudge.sh` no
lo habia revisado nadie. Una ronda de un verificador independiente sobre el delta `52f2538..7f03029`
encontro dos agujeros que ese delta abrio y reprodujo la familia que ya estaba antes.

### Fixed
- **Un `VAR=` o un `export`/`cd` con sustitucion de comandos ya no pasa por acompanante mudo.**
  ``A="`cat ficha-vieja.md >/dev/stderr`"; python3 .../checkpoint-audit.py`` callaba el aviso: shlex
  lo ve como una sola asignacion, pero la shell ejecuta la sustitucion y su stderr llega al
  resultado. Backticks, `$(`, `<(`/`>(` y las comillas ANSI-C `$'...'` dejan el comando inconcluyente.
- **Las opciones de envoltura que llevan valor ya no se toman por el programa.**
  `exec -a checkpoint-audit.py cat ficha-vieja.md` ejecuta `cat` y el hook lo daba por corrida. Hay
  una tabla por envoltura (`env -u/-P/-C`, `exec -a`, `nice -n`, `time -o/-f`, `stdbuf`, `uv`,
  `pipx`); `env -S` se rechaza; y si el token que sigue a una opcion es el propio nombre del audit,
  el segmento es inconcluyente.
- **El texto de la linea de resumen escrito en el comando, y `CDPATH`, lo dejan inconcluyente.**
  `cd`/`unset` repiten su argumento en el mensaje de error, y `cd` imprime la ruta con `CDPATH`.
- **`<audit> 2>&1` ya no avisa en falso.** Era el falso aviso mas comun medido en transcripts
  reales: el `&` partia el comando. Duplicar descriptores y `&>` ya no parten, el corte respeta las
  comillas (`| grep -E "A|B"` ya no se rompe) y las continuaciones de linea.
- **Filtros de tuberia sin fichero** (`grep`, `head`, `tail`, `cut`, con opciones en lista cerrada)
  pueden acompanar a la corrida.

Medido sobre 295 comandos reales que mencionan el audit, 259 de ellos lo invocan: ninguna corrida
aceptada antes pasa a avisar, y 41 que avisaban en falso dejan de hacerlo. La bateria pasa de 67 a
98 casos.

### Known limits
- Partir el texto de resumen en variables y recomponerlo al expandir sigue silenciando el aviso.
  Demostrar que un comando de shell no pudo imprimir algo no tiene fondo; la salida de verdad es
  una huella propia del audit (`p-7270a3e258`).
- `<audit> | grep "resumen:"` sigue avisando en falso. Eximir a los filtros del texto de resumen se
  probo y se revirtio: un `grep` con un patron mal formado repite el patron en su error (lo hace
  `ugrep`, no el grep de BSD), y eso volvia a silenciar el aviso sin corrida.

## [2.37.0] - 2026-09-23
Origen: pendiente `p-014255373e` (Alta desde 2026-09-20). Diseño en [2.31.0], "3. `plan.reopen`".
Medido antes del arreglo, sobre un fixture: `plan.upsert --status active` → compactar →
`plan.upsert --status completed` → compactar → devolver el primer evento de `applied/` a
`pending/` → compactar daba `applied=1` y la fila volvía a `active`. Un replay viejo
des-completaba un plan cerrado, sin aviso.

### Fixed
- **`plan.upsert` ya no retrocede un plan cerrado.** Si la fila está en
  `completed|abandoned|superseded` y el evento trae un status que no lo es, el evento entero pasa a
  noop con `WARN` en el log. No va a cuarentena: un replay no es un error. Cerrado → cerrado
  (`completed` → `superseded`) no es retroceso y se aplica. El guardián corre ANTES de las
  comprobaciones de `--parent`, así que un replay viejo con `--parent` tampoco cae en cuarentena
  por un ciclo que el índice de hoy ya no tiene. La anotación `(fase de plan-X)` no afecta a la
  comparación: solo cuenta la primera palabra de la celda, igual que en la poda.

### Added
- **`plan.reopen --slug S [--title T]` (evento 12).** Es la única forma de reabrir un plan cerrado.
  Pone la celda Status en `active`, conserva `(fase de plan-X)`, y anota `plan-<slug>` + ts del
  evento en `.journal/reabiertos.log` ANTES de tocar el índice (si no puede anotar, cuarentena y
  no reabre). `--title` solo hace falta para un plan `--inline`, que no lleva wikilink. Sin fila:
  cuarentena `no-fila` con motivo (poda de los 5 cerrados más recientes, o `--inline` sin
  `--title`). Sobre un plan ya abierto: noop mudo.
- **Replay del cierre que el reopen revirtió.** Un `plan.upsert` que cierra, con ts ANTERIOR al
  último `plan.reopen` de ese plan, es noop con `WARN`. Un cierre nuevo (ts posterior) sí se
  aplica. Un cierre sin ts (evento escrito a mano) se aplica con `WARN`: sin orden conocido, el
  peor caso es no ganar la protección, nunca perder la escritura.
- **Replay del propio reopen.** Si su ts ya está en el registro, es noop. Sin esto, el replay de
  un reopen viejo reabría un plan que se había vuelto a cerrar después.
  Un `plan.reopen` SIN ts (solo posible escrito a mano: el emisor siempre lo pone) va a
  cuarentena `malformed`. Sin ts no hay forma de reconocer su replay, y la primera versión de
  este arreglo lo aplicaba igual: el replay de ese reopen reabría en silencio un plan cerrado
  después (lo encontró un adversario). El cierre sin ts se aplica con aviso, porque perder un
  cierre es peor que no protegerlo. Con la reversa es al revés: si no se puede proteger, no se
  hace.
- **El segundo campo de `reabiertos.log` significa cosas distintas según la clave**, y el
  docstring de `anotar_reabierto` lo dice. Para `p-…` es el ts del CIERRE revertido (igualdad
  exacta). Para `plan-…` es el ts del propio `plan.reopen` (comparación por orden). Un plan no
  guarda en ningún sitio el ts del evento que lo cerró, así que no hay cierre concreto que anotar.
  A cambio, esto cubre también los planes cerrados antes de esta versión.
- `test-plan-reopen.sh` (15 casos, 39 asertos). Contra 2.35.1 falla en 19 asertos. Quitar la cuarentena del reopen sin ts lo detectan 4. Quitar el
  guardián del cierre revertido lo detectan 2 asertos.
- Carriers: `journal-emit.py` (tipo y ayuda), cabecera de `journal-compact.py`, README
  ("Twelve event types"), `journal-guard.sh`, `bash-journal-nudge.sh`, `/checkpoint-3t` Step 5.

### Límites declarados
- **Una fila podada no está protegida.** Si la poda ya quitó la fila de un plan cerrado, un replay
  viejo con `--status active` la vuelve a insertar como `active`. El guardián solo mira filas que
  existen. Cerrarlo pediría leer el frontmatter del fichero del plan, que hoy el compactador no
  lee.
- **La comparación por orden depende del reloj.** El ts es `time.time_ns()` del emisor. Dos
  máquinas con relojes desfasados que comparten `memory/` podrían ordenar mal un cierre y un
  reopen emitidos casi a la vez.
- **El patrón de `pendiente.reopen` tiene el mismo hueco que aquí se cierra para planes:** su
  reopen no guarda su propio ts, así que el replay de un reopen viejo podría reabrir un pendiente
  cerrado después. No se tocó en esta versión.


## [2.36.0] - 2026-09-23
Cierra `p-2dc733a7c3`. Desde 2.33.1 el hook de cierre (`checkpoint-close-guard.sh`) vuelve a pedir el
snippet cuando un turno cierra, caduca o bloquea un pendiente que cita el `## Como retomar` de una
ficha de esta sesion. Solo lo veia si `journal-emit.py` y el id iban en el texto del comando.
`expire-pendientes.py --apply` llama a `journal-emit.py` por dentro, asi que caducar un id citado
pasaba en silencio.

### Changed
- `expire-pendientes.py --apply` imprime como ultima linea `EXPIRE ids: <ids>` (o `ninguno`) con
  todos los ids caducados. La lista de arriba se corta en 15.

### Fixed
- `checkpoint-close-guard.sh`: cada invocacion de `expire-pendientes.py --apply` (sin `--revertir`)
  del turno cuenta por separado (las lineas continuadas con `\` se unen antes). El hook toma los ids de TODAS las lineas `EXPIRE ids:` de su
  tool_result: un bucle sobre varias memorias es una invocacion con varias lineas. Si hay menos
  lineas que invocaciones `--apply` (salida cortada con `| tail`, mandada a `/dev/null`, o el script
  murio a mitad), el hook trata como cambiado cualquier id que cite una ficha de esta sesion: un
  aviso de mas, nunca uno de menos. Un comando que solo menciona el script (un `grep`) tambien
  dispara ese respaldo; es el mismo aviso de mas.
- `test-checkpoint-close-guard.sh`: 56 → 70 casos. Los casos nuevos corren el `expire-pendientes.py`
  real sobre la memoria del test y ponen su salida real en el tool_result. Sus 7 casos que deben
  bloquear fallan contra el hook de 2.35.1 (entre ellos el bucle sobre dos memorias, un `--apply`
  junto a un `--revertir` en el mismo comando, y un `--apply` en una linea continuada con `\`). Los controles (id no citado, dry-run, `--revertir`
  solo, dos `--apply` legibles sin id citado) quedan en silencio.


## [2.35.1] - 2026-09-23
El CI de 2.35.0 (corrida 35919265445) confirmó en Windows los dos arreglos de tests: pasan
`test-checkpoint-close-guard` y `test-repair-research-index`. Falló una sola aserción, la de mi
test nuevo.

### Fixed
- `test-print-pendiente-opcional.sh`: la aserción de la línea `Proyecto:` comparaba contra la ruta
  de Git Bash (`/c/...`). En Windows, `print-pendiente-opcional.py` imprime la ruta nativa
  (`C:\...`), que es la correcta para un prompt que se pega en ese sistema. Ahora se compara el
  final de la ruta. El producto no cambia.

## [2.35.0] - 2026-09-23
El snippet `Como retomar` pierde la línea `Sigue abierto:` y el cierre gana un prompt opcional para
cerrar un pendiente en otra sesión. El usuario lo pidió al revisar el cierre de 2.34.0. El agente que
recibe el snippet solo actúa sobre `Proximo paso`, y al humano una lista de ids no le da nada que
hacer. Tampoco había ningún prompt para los pendientes que vencen hoy sin relación con la sesión.

### Added
- `bin/print-pendiente-opcional.py` (Step 8e): imprime un prompt listo para otra sesión, con el
  proyecto, el pendiente con su id, la ficha de origen, el motivo y la cláusula de cierre. Elige
  por campos de `_pendientes.md`, nunca por el texto:
  1. los que vencen hoy o ya vencieron (`_revisar` <= hoy), el más viejo primero, hasta 2;
  2. si no hay ninguno, el Alta con `_creado` más reciente.

  Nunca propone uno con `_bloqueado:`, uno con `_revisar` futuro ni el que cita `Proximo paso:`.
  Sin candidato no imprime nada. Se genera en vivo y no se guarda en la ficha.
- `checkpoint-close-guard.sh`: en una ficha desde el 2026-09-23, exige en la respuesta cada línea
  del prompt opcional, generado en vivo en el momento del Stop.
- `test-print-pendiente-opcional.sh`: 23 casos nuevos. Cubren el orden, las exclusiones, el
  `_bloqueado` escrito en el texto (no cuenta), el caso 5 y el origen sin ficha.

### Changed
- `checkpoint-3t.md` Step 8: se quita la línea `Sigue abierto:` de la plantilla, de 8a y del
  ejemplo. El colapso del caso 5 ahora depende de que no quede un pendiente propio que se pueda
  hacer ya (sin `_bloqueado:` y sin `_revisar` futuro). Step 8e nuevo.
- `checkpoint-audit.py`, `snippet.sigue_abierto`: desde el 2026-09-23 ya no exige la línea. Sigue
  marcando `SALTADO` un caso 5 colapsado con un pendiente propio que se puede hacer ya. Las fichas
  anteriores se auditan igual que antes.
- `p-cd965754ec` (medir el 2026-10-11 si `Sigue abierto:` movía el ratio cierra/entra) se redefine
  para medir el prompt opcional: la línea que medía ya no existe.

### Medido
- `test-checkpoint-audit.sh`: 168 casos (4 nuevos). `test-checkpoint-close-guard.sh`: 56 casos
  (5 nuevos). `test-print-pendiente-opcional.sh`: 23 casos.
- Sobre la memoria real de este repo, el script propone hoy un Alta (`p-014255373e`). Con fecha
  2026-09-24 propone el que vence ese día (`p-532174ff63`).

### Fixed (CI en Windows, en rojo desde 2.33.0)
- `test-checkpoint-close-guard.sh`, `test-checkpoint-audit.sh`: los helpers en Python abrían
  ficheros sin `encoding="utf-8"`. En Windows escribían cp1252 y el `·` del snippet (0xb7) rompía la
  lectura en utf-8 de `print-como-retomar.py` (`UnicodeDecodeError`). Ahora todo `open()` de esos
  tests lleva `encoding="utf-8"`. No se usa `PYTHONUTF8=1` global, que taparía fallos reales del
  producto.
- `test-repair-research-index.sh` X2: la ruta de `journal-compact.py` iba dentro del código de un
  `python3 -c`. En Git Bash MSYS no la convierte y Python leía `D:\d/a/...`. Ahora va como argumento.
- Sin verificar en Windows hasta que corra el CI de este push: macOS pasa y Linux ya pasaba.

### Límites conocidos
- Si más tarde en la misma sesión se cierra el pendiente que propone el prompt, y ninguno de la
  ficha cambia, el hook no vuelve a disparar. El prompt dice "si ya no aplica, ciérralo".
- Los pendientes propios de prioridad Media sin fecha ya no salen en ningún prompt. Quedan en
  `## Pendientes` de la ficha, que el snippet manda leer.

## [2.34.0] - 2026-09-23
Resuelve `p-272254efc5`, la salida que 2.33.0 dejó abierta. Una ficha con `Proximo paso: ninguno`
pasaba todos los checks aunque la sesión hubiera hallado un defecto en vivo sin registrarlo. Caso
real: en la sesión 5790b9f2, el defecto que el usuario señaló y se "arregló" reescribiendo una regla
tenía en `## Bugs fixed` la misma forma que los dos defectos verificados.

### Added
- `checkpoint-audit.py`, check `bugs.cierre`: cada línea de primer nivel de `## Bugs fixed` lleva
  `_verificado: <evidencia>_` o `_pendiente: p-…_`. Marca `SALTADO` una línea sin ninguno de los
  dos, con la evidencia vacía o con el placeholder del template, o con un id que no existe en la
  memoria. Las fichas anteriores al 2026-09-23 salen `POR-DISEÑO`. Corre también en
  `--solo-snippet`, así que el hook de cierre lo repite sobre la ficha final.
- `checkpoint-audit.py`, check `snippet.ninguno_defecto`: un snippet `ninguno` (el caso 5 en una
  línea o `Proximo paso: ninguno`/`nada accionable`) es `SALTADO` si hay un `_pendiente:` de
  `## Bugs fixed` abierto e inmediato (sin `_bloqueado` ni `_revisar` futuro), venga de la sesión
  que venga. También si llega `--veredicto-adversario break` y ningún `_pendiente:` abierto de esa
  sección registra el defecto.
- `checkpoint-close-guard.sh`: busca el último `[ADVERSARY-VERDICT: break|hold` de la sesión en el
  texto del assistant, al inicio de una línea. Nunca lo busca en un tool_result. Un
  `[GOAL-CLOSE-WAIVED` posterior cierra el break. Pasa el veredicto al audit.
- `tools/medir-senal-defecto.py`: mide las señales candidatas sobre sesiones reales.
- Fixture `bin/fixtures/cierre-5790b9f2/ficha-contrafactual.md`: la ficha real de 5790b9f2 sin
  `p-daf3051915` y con `Proximo paso: ninguno`. Es el cierre que 2.33.1 dejaba pasar.

### Changed
- `checkpoint-3t.md`: formato de `## Bugs fixed` con los dos campos y un párrafo que lo explica.
  Step 3b punto 9 y Step 3d escriben el id en la línea del defecto. El caso 5 de Step 8 nombra el
  check nuevo.

### Medido (`tools/medir-senal-defecto.py`)
- Candidatas descartadas:
  - Sección `## Bugs fixed`/`## Callejones` no vacía: en 5790b9f2 las tres líneas tienen la misma
    forma. Separarlas pide leer prosa (regla 216).
  - Cierre corrido dos o más veces: 35 de 116 sesiones de un proyecto del usuario y 18 de 36 de este repo.
    En una muestra de 5, los re-cierres venían de merges, PRs, recargas o de leer la ficha
    anterior.
- Veredicto `break` sin `hold` posterior con `ninguno`: 1 de 22 fichas `ninguno` en ese proyecto y
  1 de 7 aquí. En ambos casos quedaron dos o más `break` sin `hold` posterior.
- `test-checkpoint-audit.sh`: 164 casos (39 nuevos). `test-checkpoint-close-guard.sh`: 51 casos
  (11 nuevos). Contra el código de 2.33.1 fallan 39 de los 50 nuevos. Los otros 11 son controles
  que pasan también con ese código.
- Un adversario (subagente Sonnet; codex terminó con error y sin veredicto) encontró 2 fallos, ya
  corregidos y con test. Primero: una línea de `## Bugs fixed` que empezaba con `+`, con `1.` o con
  un espacio delante pasaba sin campo; ahora vale cualquier marcador de lista y un hijo se reconoce
  por la columna de su contenido, como en CommonMark. Segundo: un `break` citado como ejemplo dentro
  de un bloque de código bloqueaba el cierre; ahora se ignoran los bloques de código.
- Una segunda ronda (otro subagente Sonnet; codex volvió a terminar con error) encontró que un
  sub-bullet con `_verificado:` tapaba a su línea padre sin campo. Ahora el campo se busca solo en
  el texto propio de cada línea de primer nivel, hasta su primer sub-bullet. Los `_pendiente:` se
  siguen leyendo en todo el bloque.

### Límites conocidos
- El campo lo declara el agente. Un `_verificado:` falso pasa, igual que un `_bloqueado:` que
  falta. Un test lo deja escrito.
- Un defecto que nunca se escribe en la ficha no lo ve ninguna señal estructurada. Leerlo en el
  transcript pediría clasificar lo que dice el usuario.
- Una ficha escrita hoy con un plugin anterior sale `SALTADO` en `bugs.cierre` si se vuelve a
  auditar. Pasa solo con las fichas de este día, y el propio mensaje lo explica.

## [2.33.1] - 2026-09-23
Resuelve `p-c72a33ae7a`, un quinto defecto de cierre que salió en vivo en la misma sesión de
2.33.0. Tras el checkpoint, el usuario hizo el push y el agente resolvió `p-477bb60303`. La respuesta
de ese turno no avisó de que el snippet quedaba viejo ni lo reimprimió: seguía listando el push en
`Sigue abierto`. El usuario tuvo que señalarlo.

### Added
- `checkpoint-audit.py`: check `snippet.ids_vivos`. Marca `SALTADO` si la línea `Sigue abierto:`
  nombra un id que ya no está abierto en `_pendientes.md`. Hasta ahora solo se medían los ids de
  `Proximo paso:`.
- `checkpoint-close-guard.sh`: dispara también en un turno que emite `pendiente.resolve`,
  `pendiente.expire` o `pendiente.block` sobre un id citado en el `## Como retomar` de una ficha
  de esta sesión. Cuenta como ficha de esta sesión la que se escribió o editó en el transcript, o
  la que solo se imprimió si su frontmatter trae el `session_id` de esta sesión. Entonces exige el
  snippet en la respuesta y corre los checks del snippet, igual que al cerrar un checkpoint.
  - Se cuentan todos los ids del comando, no solo el que sigue a `--id `. Así se detectan
    `--id=p-…`, un id en variable y un bucle. El coste es un aviso de más si `--nota` cita un id
    que el snippet también cita.
  - `pendiente.update` no dispara: no cambia si el pendiente está abierto.
- Fixture real en `bin/fixtures/cierre-9ce2e917/`: el snippet que el usuario tenía, el comando que
  resolvió el pendiente y la respuesta de ese turno.

### Changed
- `checkpoint-3t.md` Step 8b: el snippet no se congela al terminar el checkpoint; si después se
  cierra un pendiente que cita, se rehace y se vuelve a pegar.

### Medido
- `test-checkpoint-close-guard.sh`: 40 casos (10 nuevos). Contra el hook y el audit de 2.33.0
  fallan 6, todos del disparo nuevo, y pasan los otros 34. `test-checkpoint-audit.sh`: 125 casos
  (3 nuevos).
- Ronda de adversario (subagente Sonnet; codex salió con error sin veredicto). Encontró 3 fallos:
  `--id=p-…` y el id en variable pasaban en silencio, y una ficha vieja solo impresa disparaba en
  falso. Los tres están corregidos, con test.

### Límites conocidos
- Registrar un pendiente nuevo también puede dejar el snippet viejo: un Alta nuevo gana `Proximo
  paso`, y pasó en esta misma sesión. Ningún script lo detecta; lo pide Step 8b en prosa.
- El disparo mira el texto del comando Bash. `expire-pendientes.py --apply` llama a
  `journal-emit.py` por dentro, así que una caducidad hecha con ese script no dispara el hook.
  Tampoco hay todavía un test de `pendiente.expire`. Lo encontró el adversario y queda como
  pendiente.


## [2.33.0] - 2026-09-22
Resuelve `p-daf3051915`. Son los 4 defectos de cierre que `/checkpoint-3t` cometió en vivo, en
su propio cierre, en la sesión 5790b9f2 de este repo. Son los mismos que el usuario ve en otros
agentes. 2.32.1 los "arregló" solo con prosa, y el cierre siguiente volvió a fallar. Esta
versión los convierte en checks y en un hook. Cada forma se reprodujo como fixture con el texto
real del transcript (`bin/fixtures/cierre-5790b9f2/`).

### Added
- **Hook Stop `checkpoint-close-guard.sh`** (defectos 3 y 4). Mira solo los turnos que
  corrieron `/checkpoint-3t` o `print-como-retomar.py`, o que editaron `## Como retomar`. En
  esos turnos exige que el TEXTO de la respuesta (nunca un tool result) contenga:
  - cada línea que imprime `print-como-retomar.py`;
  - los 2 primeros recordatorios de calendario de la ficha, completos, y `+N con fecha futura`
    si hay más.

  Además corre `checkpoint-audit.py --solo-snippet` sobre la ficha final, porque Step 7a corre
  antes de que Step 8 escriba el snippet y hasta ahora nunca lo veía. Si falta algo, bloquea
  una vez. En el Stop reentrante solo avisa al usuario (`systemMessage`), para no entrar en
  bucle. En cualquier otro turno se calla. Un `Write` de ficha a secas (`/backfill-3t`) no lo
  dispara. Mide todas las fichas que el turno cerró, no solo la última. Un mensaje de teammate
  o una notificación de tarea a mitad del turno no abre un turno nuevo.
- **Campo `_bloqueado: <qué>_` en pendientes** (defecto 1): `journal-emit.py --type
  pendiente.add --bloqueado-por "…"`, y el evento nuevo `pendiente.block --id … (--bloqueado-por
  "…" | --desbloquear)` para uno que ya existe. No cambia el id. Las 7 expresiones que despojan
  metadatos lo reconocen. Se decide al CREAR el pendiente, no leyendo su texto (regla 216).
- **`checkpoint-audit.py`: check `snippet.proximo_paso`** (defectos 1 y 2), medido sobre la
  línea `Proximo paso:`. Marca `SALTADO` en estos casos:
  - la línea empieza por el caso 4 genérico;
  - no cita un `_id` (fuera de `Fase actual:` con un plan enlazado, y de `ninguno`/`nada
    accionable`);
  - cita un id que no está abierto en `_pendientes.md`, o uno con `_bloqueado:` o con `_revisar`
    futuro;
  - dice `ninguno` mientras la ficha deja un pendiente propio abierto (nacido en esta sesión),
    sin `_bloqueado` ni `_revisar` futuro;
  - `## Como retomar` no tiene fence y tampoco es la línea `Ninguno — …` del caso 5 (sin esto,
    quitar las comillas triples escondía el caso 4).
- `checkpoint-audit.py --solo-snippet --json`: el modo que usa el hook.
- `tools/medir-proximo-paso.py`: mide el check sobre una memoria real y separa el artefacto
  retroactivo.

### Changed
- `checkpoint-3t.md` Step 8: **se quita el caso 4** (`revisar _pendientes.md y proponer
  siguiente prioridad`). Los casos 2-3 citan el `_id` del pendiente. Step 3b, punto 9: todo
  defecto hallado en la sesión que no quedó cerrado y verificado es un pendiente obligatorio,
  incluso si ya se "arregló" con prosa. Step 3a marca con `pendiente.block` un pendiente
  `still-open` que espera a un tercero. Step 8b cambia el "límite honesto" por el hook.

### Medido
- Los fixtures reales de 5790b9f2 dan hoy `SALTADO` o bloqueo: turno 1813 (paso bloqueado y
  calendario sin pegar), turno 2071 (caso 4) y turno 2129 (snippet solo en el tool result).
  También el borrador pr238 de un proyecto del usuario (caso 4). Con el código anterior no se marcaban:
  los 21 casos nuevos de `test-checkpoint-audit.sh` fallan contra el `checkpoint-audit.py` de
  2.32.1, y los 101 anteriores siguen pasando. `test-checkpoint-close-guard.sh` es nuevo (30
  casos).
- Corpus real, reproducible con `tools/medir-proximo-paso.py <memoria de un proyecto>
  2026-09-17`: 104 fichas, 44 `HECHO` y 60 `SALTADO`. En 46 de los 60, el único motivo es un id
  citado que hoy no está abierto y cuya fila en `pendientes/*.md` trae una fecha de cierre igual
  o posterior a la ficha. Es un artefacto de medir hacia atrás: en el cierre real estaba abierto.
  Los otros 14 son defectos según las reglas nuevas, o no se puede descartar que lo sean:
  - paso sin `_id` ×5;
  - id ya cerrado antes de la ficha, o sin fecha de cierre en la historia ×3;
  - id que no aparece en esta memoria ×1 (era de otra instalación);
  - `## Como retomar` sin fence que no es el caso 5 ×2;
  - caso 4 ×2;
  - paso con `_revisar` futuro ×1.

  La primera medición de esta versión decía "12", y era de antes de añadir el requisito del id
  abierto. La segunda llamaba "cerrado después" a todo id no abierto. El adversario externo
  encontró las dos.
- Falsos positivos corregidos durante la medición:
  - `nada accionable hoy — …` como forma del caso 5;
  - `ninguno` contando pendientes de OTRAS sesiones que Step 3a lista como still-open (ahora
    solo cuentan los de `_origen` igual a esta ficha);
  - fichas sin `## Como retomar`, que ya marca `ficha.secciones`.

### Límites conocidos
- Si Step 3b no pone `--bloqueado-por`, el check no ve el bloqueo (hay un test que lo
  documenta). No se clasifica el texto.
- Un defecto hallado en vivo y nunca registrado no lo ve ningún script. Se cierra por la
  consecuencia: sin pendiente no hay id que citar en `Proximo paso`, y el caso 4 ya no existe.
  Queda una salida: `ninguno — …` sin pendientes propios. La respalda solo Step 3b, punto 9.
- La segunda omisión seguida en el mismo turno pasa, con aviso al usuario.


## [2.32.1] - 2026-09-22
Al cerrar la propia sesión de 2.32.0, el usuario señaló en vivo un tercer defecto del mismo tipo que
los dos que esa versión acababa de arreglar: el `## Como retomar` que el agente generó promovía a
`Proximo paso` un pendiente (`p-a4439fa8fd`) cuyo único trabajo era "verificar... una vez OTRA
instalación actualice el plugin" — bloqueado por una decisión ajena, no accionable de inmediato.
La regla existente en `checkpoint-3t.md` contra esto ("no inventes 'revisar si X respondió'") no
lo impidió porque la frase real no coincidía literal con el patrón que la regla buscaba.

### Fixed
- **`checkpoint-3t.md`, Step 8, `<next-step>`**: la regla contra pasos bloqueados por terceros ya
  no depende de reconocer una frase literal. Antes de fijar cualquier candidato de los casos 2, 3
  o 4, el Step ahora exige hacerse la pregunta explícita "¿esto se puede hacer de inmediato, sin
  esperar una decisión o acción de algo fuera de esta sesión?" — si la respuesta es no, el
  candidato baja a pendiente (a `Sigue abierto` si no depende de que pase tiempo) y la escalera
  sigue al siguiente caso. La forma de reconocerlo sin esas palabras exactas ("revisar si X
  respondió/actuó") se conserva como síntoma más común, no como la regla completa. Documentado con
  dos incidentes reales, no uno: 2026-09-14, y este mismo (2026-09-22, en la sesión que escribió
  la regla anterior).
- Es una corrección de prosa, no un check mecánico: decidir si un pendiente depende de una acción
  externa es la misma clase de juicio semántico que la regla 216 ya prohíbe automatizar en Step 8.
  Queda un pendiente (`p-e685e9c92a`, `_revisar: 2026-09-27`) para verificar en uso real si la
  regla más explícita se sigue mejor que la anterior.

## [2.32.0] - 2026-09-22
El usuario pidió (vía `/goalspec:interview`) revisar el JSONL de las sesiones recientes de
un proyecto del usuario buscando una sospecha de regresión: el mecanismo de "próximo paso lee el plan
activo" (2.25.0/2.25.1) y el de "no repitas un id que ya tiene su propio recordatorio futuro"
(2.25.7/8/9) llevan semanas sin tocarse en el template, pero el usuario los vio fallar en vivo — en
la sesión "fase 7" el agente dio un `<next-step>` genérico teniendo el paso concreto documentado
en el propio plan, y no corrigió hasta que se lo señaló.

Confirmado en el JSONL crudo de ese proyecto (turno por turno, no solo la ficha ya corregida):
el primer intento de cierre de `2026-09-22-verificacion-cierre-pr238.md` escribió `## Plans`
como "Ninguno — sin cambios al plan desde el checkpoint anterior" y el propio `<next-step>` decía
en prosa suelta "el trabajo activo real es la Fase 7 pieza 3... ver memory/plans/plan-....md" en
vez de usar el caso 1 (que habría leído el `## Estado` real del plan). "Sin cambios al plan" no
es lo mismo que "el plan no es el contexto de esta sesión" — la misma confusión que la regla 214
de aprendizajes ya nombra (fallo de RELACIÓN, no de PERSISTENCIA).

Un barrido de las fichas de ese proyecto posteriores a 2.25.9 (2026-09-17..22, 101-102 según el
día de la medición: el proyecto sigue en uso a diario) confirmó además la segunda sospecha: 2
sesiones reales (`verificar-avance-pr192-censo-grep`, `restos-213-pr220`) repetían en
`Sigue abierto:` un id que ya tenía su propio recordatorio en `## Recordatorios de calendario` con
fecha futura — la regla de 2.25.7 ("la escalera descarta candidatos con `_revisar` futuro") se
escribió solo para los casos 2-3 de la escalera y nunca se extendió al caso 1; otras 2 sesiones
(`medicion-fase15-sin-punto-ciego`, `verificar-parche-tier3-vps-semana`) mostraron exactamente ese
hueco: el caso 1 imprimió íntegro el texto de una `Proxima accion` fechada a futuro, duplicando el
recordatorio que Step 8c ya iba a mandar por separado.

Varias rondas de `/goalspec:adversary` (Opus 5.5, subagente — el backend externo `codex exec`
falló repetidamente sin completar ninguna ronda, tratado como `hold` no verificado) encontraron
defectos reales en el primer diseño, todos corregidos antes de esta entrada: el respaldo por
substring de `plan.mencionado_no_enlazado` daba falso NEGATIVO (una mención en prosa sin wikilink
real contaba como "enlazado") y falso POSITIVO (una mención en `No repitas:` o una ruta
`docs/plans/…` de otra convención contaba como "el próximo paso"); un wikilink real con `.md` o
`#ancla` (`[[plans/x.md]]`, `[[plans/x#Estado]]`) tampoco se reconocía, ni una línea `Próximo
paso:` con tilde o en `**negrita**`; y la prosa nueva del caso 1 contradecía dos reglas ya
existentes de colapso del caso 5 en `checkpoint-3t.md` (la condición de "subir hasta la raíz" y
la exclusión de pendientes Alta de otras sesiones).

### Added
- **`checkpoint-audit.py`**: dos checks nuevos, mismo patrón que el resto del archivo (solo lee,
  mide la FORMA del artefacto).
  - **`plan.mencionado_no_enlazado`**: un plan que las líneas `Proximo paso:`/`Próximo paso:`/
    `Lee ` de `## Como retomar` nombran por ruta `memory/plans/<slug>.md`, cuyo archivo existe en
    disco, y que `## Plans` no enlaza — el hueco exacto de `verificacion-cierre-pr238`. El enlace
    se reconoce con un wikilink real (`[[plans/<slug>]]`, con cualquier prefijo `../` y opcional
    `.md`/`#ancla`/alias), comparado por SLUG EXACTO, nunca por substring. Acotado a esas dos
    líneas y exigiendo el archivo real a propósito: una mención en `No repitas:` (un plan
    descartado, citado para no repetirlo) o una ruta de otra convención (`docs/plans/…`) no son
    "el próximo paso sin enlazar" — contarlas ahí fue el primer defecto que encontró el adversario.
  - **`snippet.futuro_duplicado`**: un id que Step 8c ya reservó para su propio recordatorio de
    calendario (el de la línea `Retomamos:` de ESE recordatorio, no cualquier id que su
    Descripción/Comprueba mencionen de paso) y reaparece en la línea `Sigue abierto:` del bloque
    de hoy. Acotado a esa línea únicamente: `Proximo paso` puede citar el mismo id de forma
    legítima para explicar por qué no hay nada accionable hoy (el motivo del caso 5, no una
    duplicación) — dos falsos positivos reales de esa forma
    (`remedicion-goalspec-precondicion-no-cumplida`, `nudge-devs-encendido`) se corrigieron
    acotando el check antes de esta entrada, no después.
  - `test-checkpoint-audit.sh`: 84 → 101 casos (17 nuevos), incluidos los falsos positivos y
    negativos reales de las rondas de adversario como regresión permanente.

### Fixed
- **`checkpoint-3t.md`, caso 1 de `<next-step>`** (Step 8): si la `Proxima accion` del `## Estado`
  de un plan es integramente esperar a una fecha que ya tiene su propio recordatorio de
  calendario, el texto del slot pasa a `ninguno — <plan> Fase <N> esta bloqueada hasta <fecha>,
  ver Recordatorios de calendario` en vez de repetir el texto completo de la acción futura. Es
  una variante MÁS del caso 5 (mismo mecanismo que la variante ya existente para casos 2-3, no uno
  nuevo, y ahora enlazada desde ambos lados de la prosa existente): si además no queda ningún
  pendiente PROPIO de esta sesión que listar en `Sigue abierto` (un Alta de otra sesión no cuenta
  — mismo criterio que ya regía el colapso general), `<next-step>` en su conjunto ES el caso 5 y
  el bloque colapsa a una línea por el mecanismo de 8a de siempre; si `Sigue abierto` sí tiene
  contenido propio real, el caso 5 no aplica y el bloque completo de 6 líneas se genera igual, con
  esta media-línea en `Proximo paso`. Es una corrección de prosa, no un check mecánico: distinguir
  "el plan está bloqueado hasta tal fecha" de "aquí está la acción completa para cuando llegue esa
  fecha" es la misma clase de juicio semántico que la regla 216 ya prohíbe automatizar en Step 8;
  el check mecánico de `Sigue abierto:` de arriba no cubre este caso a propósito.

## [2.31.9] - 2026-09-22
Cierra el hueco estructural detrás de `p-ccc013b53d`: `header_unrecognized=1` de
`repair-research-index.py` (o de `repair-plans-index.py`) solo se imprimía en el stdout de Step
6 del checkpoint — nada lo volvía a medir después, así que una tabla real que el reparador no
puede migrar sin adivinar (columna ambigua, ej. "Session" sosteniendo el wikilink real en una
instalación y siendo solo metadata en otras) se quedaba de solo lectura para siempre en cualquier
instalación de un usuario, sin que nadie viniera a mirarla, salvo que el agente que corrió Step 6
recordara ese número veinte pasos después en el reporte de Step 7. Mismo patrón exacto que motivó
`checkpoint-audit.py` (`header_issues=1` de `repair-dualwrite.py`, medido tres veces sin
reportarse en 14 sesiones reales) — pero ese audit solo re-medía `repair-dualwrite.py`, nunca
`repair-plans-index.py` ni `repair-research-index.py`.

### Fixed
- **`checkpoint-audit.py`**: Step 7a ahora re-mide en seco (sin `--apply`) los tres reparadores de
  Step 3-pre — antes solo `repair-dualwrite.py`. `header_unrecognized`, `unrepairable_rows` y
  `possible_duplicates` de `repair-plans-index.py`, y `active_header_unrecognized`,
  `completed_header_unrecognized`, `*_unrepairable`, `*_possible_duplicates` de
  `repair-research-index.py`, ahora fuerzan un `SALTADO` que Step 7a exige pegar literal en el
  reporte — ya no dependen de que el agente recuerde un número de veinte pasos atrás. No hay
  arreglo automático (`corrige=` vacío a propósito): la ambigüedad que produjo el
  `header_unrecognized` es justo la que ningún script debe adivinar; esto solo garantiza que nadie
  deje de verla, en cualquier instalación que actualice el plugin, no solo en la de quien lo
  detectó.
- Refactor interno: la lógica de "correr un reparador en seco y listar sus avisos" se extrajo a
  `avisos_script_en_seco()`, reutilizada por los tres reparadores en vez de repetida solo para
  `repair-dualwrite.py`.
- **Confirmado por el adversario externo (codex exec) en la ronda de verificación de este mismo
  cambio**: `avisos_script_en_seco()` no revisaba el código de salida del reparador — si
  `repair-research-index.py` (o cualquiera de los tres) terminaba con `exit!=0` y solo stderr
  (ej. `_research-index.md` con bytes que no son UTF-8 válido, o cualquier error de lectura), la
  búsqueda de claves conocidas no encontraba ninguna en ese stderr y reportaba `HECHO ... sin
  avisos` — el mismo falso negativo silencioso que esta función entera existe para cerrar, ahora
  en la propia auditoría. Ahora un `returncode != 0` fuerza `SALTADO` con el código y la cola de
  stderr, nunca `HECHO`. Caso nuevo en `test-checkpoint-audit.sh` (bytes inválidos forzando el
  error real de `repair-research-index.py`, no un mock).

## [2.31.8] - 2026-09-22
Cierra `p-5457992187`, dejado abierto por 2.31.6: `ROLE_ALIAS` en `repair-research-index.py` no
cubría todos los nombres de columna reales medidos fuera de las 5 instalaciones originales — 16
cabeceras en 11 instalaciones quedaban `header_unrecognized`, sin camino de migración (el pendiente
original hablaba de "15 tablas"; medido de nuevo contra el código real en HEAD, la cifra exacta es
16 — la diferencia es una cabecera de una instalación cuyo problema no era un nombre fuera del
diccionario sino la falta total de una columna con rol archivo, y por eso el pendiente no la había
distinguido de las otras).

### Added
- **`ROLE_ALIAS`**: 11 nombres nuevos — `finding`/`hallazgo clave`/`outcome`/`summary`/`resumen`
  → resultado (sinónimos de los ya existentes: conclusion/key finding/hallazgo); `iniciado` →
  fecha (sinónimo de completado/completed/date); `goal`/`context`/`nota`/`notas`/`notes` → extra
  (mismo patrón que sesion/status/estado/started: texto libre sin celda propia, se anexa al
  Archivo, nunca se descarta). Medido contra 11 instalaciones reales de un mismo workspace — este
  release no agrega ningún nombre real de instalación nuevo a un archivo commiteado (ver
  `_pendientes.md` local, `memory/` no se commitea, para el detalle con nombres).
- **Medición previa a ampliar** (pedida explícitamente por el pendiente): de las 16 cabeceras
  `header_unrecognized` medidas en las 11 instalaciones nombradas, **una** SÍ es lenient-canónica
  hoy (última columna File) — una tabla vacía con `Finding` fuera del diccionario, sin filas que
  perder hoy pero expuesta a que la próxima inserción le cruzara columnas, cerrada con
  `finding → resultado`. Las otras 15 estaban uniformemente en cuarentena segura, ninguna expuesta.
  Fuera de esas 11 instalaciones se encontró una tabla ADICIONAL, no nombrada en el pendiente
  original, también lenient-canónica pero con **filas reales** (no vacía) — esa sí escribía por
  posición en producción hoy: un `research.upsert` real le habría puesto el Resultado sobre la
  columna de fecha y una marca de completado sobre el texto del hallazgo, sin tocar nunca el
  Archivo real (que vive en una cuarta columna que el camino de escritura por posición no sabía que
  existía). Cerrada con `outcome → resultado`; verificado con una copia de la tabla real (nunca el
  archivo en vivo), las filas migran sin perder nada.
- **`"Research"` y `"Session"` NO se agregan, a propósito**: el mismo nombre de columna tiene DOS
  significados reales medidos en dos instalaciones distintas — `Research` significa tema en una
  (con una columna `Slug` aparte para el enlace) y significa archivo en otra (el wikilink vive
  directo ahí, sin columna separada); `Session`/`Sesión` ya mapeaba a extra (correcto en varias
  instalaciones) pero en otra sostiene el wikilink. El guardián de `header_recognized` (exactamente
  1 columna tema y 1 archivo) de hecho SÍ protege contra migrar mal la instalación donde el nombre
  significa lo contrario — no es un riesgo de corrupción silenciosa. Para `Research`, la instalación
  que se beneficiaría de agregarlo tiene la tabla vacía (solo la fila placeholder) — no hay dato real
  en juego hoy. Para `Session` el costo SÍ es real: la instalación donde sostiene el wikilink tiene 3
  filas de research completado con contenido genuino, que se quedan en cuarentena de solo lectura
  mientras esto no se resuelva — se documenta como pendiente de seguimiento, no se fuerza una
  decisión de diseño apresurada solo por tener datos en juego. Ambas formas se quedan
  `header_unrecognized`, el comportamiento seguro que este script ya documenta ("no adivinar").
- Test: `test-repair-research-index.sh`, casos X/X2 (nombres nuevos migran a su rol, con nombres
  genéricos, sin datos ni rutas reales del usuario; la tabla lenient-canónica con filas reales
  descrita arriba, reproducida genéricamente, migra sin pérdida), Y/Y2 (Research y Session
  confirmados `header_unrecognized` cada uno por separado, con el archivo verificado BYTE IGUAL
  tras el intento — no solo la cabecera), Z (tabla vacía lenient-canónica con `Finding` se
  re-cabecea sin filas que migrar, y un research nuevo entra limpio después). Suite completa del
  repo verde (36/37, mismo SKIP preexistente).
- Corregida una fuga de privacidad que quedó del ciclo anterior (2.31.7): un comentario en
  `journal-compact.py` nombraba 3 instalaciones reales del mismo workspace de negocio. Encontrada
  por el adversario de este ciclo al auditar `git diff` completo, no solo los archivos que este
  ciclo tocó — genericizada.


## [2.31.7] - 2026-09-22
Cierra parcialmente `p-115356214b`, dejado abierto por 2.31.6: cuando `research.upsert`
(`journal-compact.py`) madura una fila de `## Active Research` a `## Completed Research`, la fila
vieja se borra entera y la nueva se reconstruye solo con lo que trae el evento — `Next step` y
`Origen` no tienen celda en el esquema de Completed y se pierden a propósito (documentado, no se
arregla: ver `setup-memory.md` y `checkpoint-3t.md`), pero el Archivo también se reconstruía desde
cero, perdiendo cualquier decoración o texto ajeno anexado ahí (por `repair-research-index.py`
desde 2.31.6, o a mano) — verificado sobre una fila 100% nativa de 2.12.0, nunca tocada por ninguna
migración.

### Fixed
- **`journal-compact.py` (`apply_research_upsert`)**: al madurar, se captura lo que el Archivo de la
  fila vieja de Active trae MÁS ALLÁ del enlace desnudo (`[[research/<slug>]]` o `(inline)`, con o
  sin alias — `[[research/<slug>\|alias]]`, la forma usual en instalaciones reales, ver ronda 1 de
  adversario abajo) antes de borrarla, y se anexa a la celda Archivo de la fila NUEVA de Completed.
  Si ese extra trae una marca `_completado: <fecha>_` REAL (fila reabierta a mano tras una
  maduración anterior), se defusa con el mismo algoritmo de `_defuse_completado` de
  `repair-research-index.py` (quitar el guion bajo inicial, retroceder sobre guiones apilados) antes
  de anexarla, para que la poda por fecha use la fecha de ESTA maduración y no la vieja. Si ya
  existía una fila de Completed para el mismo slug (estado anómalo, solo alcanzable a mano: Active y
  Completed coexistiendo), el extra NO se anexa ahí — se pierde, en vez de arriesgar un duplicado que
  un chequeo por substring no puede detectar de forma fiable una vez que el texto pasó por el
  defusado. El regex que reconoce el enlace propio (con alias opcional) EXCLUYE `]` por completo del
  cuerpo del alias (`[^\]]*`, nunca un match perezoso ni un lookahead — ver rondas 2-4 abajo): si el
  alias trae cualquier `]`, el reconocimiento falla entero y la celda completa se trata como texto
  ajeno (duplica el enlace, visible, nunca pierde nada) — decisión de diseño explícita, no un caso
  sin cubrir.
- Test: `test-research-row-lookup.sh`, casos 20-26 nuevos (decoración sobrevive a la maduración;
  marca vieja real se defusa; enlace aliasado no se duplica; Active+Completed coexistentes no
  duplican; alias con `]` cae al `else` a propósito; alias sin cerrar + wikilink propio y + `]]`
  escapado en la decoración no pierden texto). Suite completa del repo verde (36/37, mismo SKIP
  preexistente).
- `repair-research-index.py`: los dos docstrings que describen este comportamiento (líneas ~67 y
  ~305) se corrigieron dos veces cada uno a lo largo de las 4 rondas de abajo — ver el detalle de
  cada ronda para qué decían mal y qué dicen ahora.

### Docs
- `setup-memory.md` y `checkpoint-3t.md`: documentan explícitamente que Next step/Origen se pierden
  al madurar (Completed no tiene esas columnas, a propósito) y que solo Archivo sobrevive — en vez
  de seguir moviendo el límite de celda en celda. `setup-memory.md` corregido: la salida real para
  no perder Next step/Origen es `--resultado` en el evento `completed`, no "copiarlo a Resultado a
  mano" (Active no tiene celda Resultado).

### Adversario (subagente en Opus — mismo modelo que el ejecutor, mismo modelo declarado en la
atribución de commits de esta sesión; verificación independiente por contexto fresco, no por
modelo distinto. Backend externo, `codex exec`, intentado 4 veces: exit 1 sin veredicto las 4,
fallo de entorno consistente — degradación declarada, `backends=subagent-only`)

4 rondas, TODAS `break` — la más seria de las 4 fue la última, y llevó a revertir el enfoque de
regex a uno estructuralmente más simple y seguro en vez de seguir parchando. Detalle completo en
`.goalspec/checkpoint-7b3a6de0-1dd9-4431-89db-2a83aeecbf4c.md` (si aún existe al leer esto) y en la
sesión de este ciclo; resumen:
- **Ronda 1**: `break unfalsified=2 incomplete=2`. `_archivo_extra` no reconocía enlace con alias
  (forma usual en instalaciones reales) y duplicaba el enlace completo; Active+Completed
  coexistiendo duplicaba el extra; 2 docstrings desactualizados; consejo irrealizable en
  `setup-memory.md`. Los 4 corregidos.
- **Ronda 2 (delta-scoped)**: `break incomplete=1`. Un docstring recién corregido decía que el
  enlace CON alias se copiaba entero a Completed — falso, el enlace siempre se reconstruye desde el
  evento. Corregido. De paso: `_archivo_extra` pasó de excluir `]` del alias a un match perezoso
  (`.*?`) hasta el primer `]]`, para cerrar un hueco cosmético (alias con `]` suelto duplicaba el
  enlace) que el adversario encontró pero no contó como violación.
- **Ronda 3 (delta-scoped)**: `break incomplete=1`. El match perezoso de la ronda 2 fue el error:
  con un alias SIN CERRAR seguido de decoración con su propio wikilink, el `.*?` cruzaba el `]]`
  AJENO de ese wikilink y perdía texto real EN SILENCIO — exactamente el defecto que `p-115356214b`
  existe para cerrar, reintroducido por el propio arreglo. Corregido con un negative lookahead
  (`(?:(?!\[\[|\]\]).)*`) que no cruza `[[`/`]]` literales.
- **Ronda 4 (re-diseño, no delta — 3 breaks consecutivos ya habían tocado el piso de convergencia
  del método; se justificó como reconsiderar el enfoque, no un parche más)**: `break unfalsified=1
  incomplete=1`. El lookahead de la ronda 3 solo bloqueaba `[[`/`]]` LITERALES — un `]` suelto
  seguido, más adelante, de un `]]` que no era suyo (un span de código, un link markdown anidado, un
  espacio entre corchetes, un `]]` escapado) seguía perdiendo texto real en silencio, con 4
  reproducciones reales distintas. El adversario lo enmarcó como una elección de diseño, no un bug
  más: un alias que legítimamente contiene un `]` y un alias mal cerrado seguido de contenido ajeno
  son la MISMA forma de cadena — ningún regex puede distinguirlas. Se revirtió a excluir `]` del
  cuerpo del alias por completo (`[^\]]*`, el diseño original de antes de la ronda 2): es la única
  garantía estructural real — el cuerpo del alias JAMÁS puede cruzar ningún `]`, sea legítimo o de
  un cierre roto — a cambio de aceptar el costo cosmético que la ronda 2 quiso evitar (un alias con
  `]` legítimo, nunca visto en instalaciones reales, cae al `else` y duplica el enlace).
  **No se corrió una ronda 5**: al tocar el piso de convergencia una segunda vez con un hallazgo
  estructural (no una palabra mal puesta), se paró y se llevó la decisión al usuario en vez de
  seguir iterando — ver el cierre de la sesión.


## [2.31.6] - 2026-09-22
Cierra `p-cd33654290`, dejado abierto por 2.31.5: las 5 instalaciones cuya tabla anclada de
research quedó de solo lectura (todas de proyectos del usuario)
no tenían camino de vuelta a la cabecera canónica salvo migrarlas a mano, una por
una. Ahora hay un script y corre solo, la próxima vez que cada instalación actualice el plugin y
corra `/checkpoint-3t` — el mismo mecanismo que ya usa `repair-plans-index.py` desde 2.25.5, nunca
un aviso que dependa de que alguien lo lea.

### Added
- **`repair-research-index.py`**: migra por NOMBRE de columna cualquier tabla anclada de
  `## Active Research`/`## Completed Research` cuya cabecera no sea EXACTAMENTE canónica (nombre Y
  orden de `TABLE_COLUMNS`). A diferencia de `repair-plans-index.py` (una sola forma legacy,
  reconocida por el ANCHO de la fila + una fecha en la celda 0), aquí las 5 instalaciones medidas
  tienen 10 cabeceras distintas entre las dos tablas y el mismo ancho no significa lo mismo en dos
  de ellas (`Topic|Result|File|Fecha` vs `Topic|Completed|File|Conclusion`: la fecha vive en una
  celda distinta en cada una) — anclar por posición ahí adivina, así que cada columna se resuelve
  por su NOMBRE (`ROLE_ALIAS`: tema, archivo, resultado, next_step, origen, fecha, extra) contra la
  cabecera de su propia tabla. Reconoce una cabecera solo si todos sus nombres tienen rol conocido
  y hay exactamente una columna tema y una archivo; cualquier otra cosa se reporta
  `header_unrecognized` y no se toca. Una columna sin celda propia en el esquema canónico (Fecha,
  Sesion, Status, Started, Estado…) se anexa como texto DESPUÉS del enlace, en el Archivo — nunca
  se descarta. Nunca fusiona dos filas, y si alguna fila de una tabla no migra limpio (ancho
  ambiguo, o un Tema que colisiona con otro ya migrado), la tabla entera se deja intacta SOLO
  cuando bloquear preserva una protección real (su cabecera hoy NO es lenient-canónica): si la
  tabla YA es lenient-canónica (última columna ya Archivo/File, aunque el resto no esté en orden —
  ya se escribe por posición en producción con o sin este script), migra lo que sí puede y
  reescribe la cabecera de todos modos; bloquear ahí no protegía nada. Medido contra las 5
  instalaciones
  reales: 10/10 tablas migran limpio, 0 filas sin reparar, 0 duplicados; tras migrar, un
  `research.upsert` real entra sin cuarentena. Prueba: `test-repair-research-index.sh` (80 `check`
  calls, 24 escenarios A-W).

  Siete rondas de adversario (subagente en Opus, con acceso de lectura a los ~24 proyectos reales
  del usuario, no solo a los 5 medidos; y `codex exec`, backend externo) encontraron y esta versión
  corrige:
  - **Una cabecera cuya ÚLTIMA columna ya se llama Archivo/File, pero el resto NO está en el orden
    canónico (`Topic|Started|Sesion|File`), se reportaba sana sin tocarla** — `research_table_is_
    canonical` en journal-compact.py (la puerta que usa `apply_research_upsert` en producción para
    decidir si escribe por posición) solo mira esa última celda. Esa forma YA escribe hoy por
    posición en producción, mal, y el script la heredaba en vez de cerrarla — reproducido sobre
    copia de una instalación real (un proyecto del usuario): un hallazgo curado se pisaba en la escritura
    siguiente. Ahora "ya canónica" exige nombre Y orden exactos; cualquier otra cosa se reconoce
    como legacy, igual que cualquier otra, y se migra al orden canónico real.
  - **Una columna sin celda propia (Fecha, Sesion, Started…) se anexa AL ARCHIVO, nunca a
    Resultado/Origen.** La primera corrección de lo anterior anexaba a Resultado/Origen — la celda
    más parecida por significado —, pero esas dos son justo las que `apply_research_upsert`
    REEMPLAZA por completo cuando un evento normal trae `next_step`/`origen`/`resultado`: un
    `research.upsert --origen` de lo más normal, sobre una fila recién migrada, borraba en el
    mismo golpe el Started/Sesion que la migración acababa de preservar ahí — el arreglo solo
    trasladaba el riesgo, no lo cerraba (reproducido con un evento real). Archivo es la ÚNICA
    celda que `apply_research_upsert` nunca reescribe por posición — solo la lee, anclada al
    INICIO, para encontrar la fila —, así que texto anexado DESPUÉS del enlace sobrevive a
    cualquier UPDATE futuro (verificado en los dos caminos: `--next-step`/`--origen` en Active,
    `--resultado` en Completed) MIENTRAS la fila se quede en su tabla actual. No sobrevive al
    ÚNICO evento de maduración (Active → Completed): ahí `apply_research_upsert` borra la fila
    vieja entera y construye la nueva desde cero con solo lo que trae el evento — pero esto ya le
    pasaba a una nota escrita A MANO en esas mismas celdas antes de que este script existiera
    (verificado sobre una fila 100% nativa de 2.12.0): no es un hueco que esta migración abra, es
    una característica de `apply_research_upsert` fuera de su alcance — pendiente aparte
    (`p-115356214b`), no bloqueante.
  - **Un valor de columna que por casualidad TIENE la forma exacta de la marca (`_completado:
    <fecha>_`) ya no se cuela como marca real al anexarse.** La exclusión de esa marca estaba
    declarada pero no implementada para texto anexado — solo protegía el Archivo original. Se
    neutraliza (`_defuse_completado`) antes de anexar, y no solo en los extras: `COMPLETADO_RE` en
    journal-compact.py escanea la FILA COMPLETA al podar, no solo el Archivo, así que Tema y
    Resultado/Next step/Origen también se neutralizan — reproducido con una nota de Key Findings
    que describía la marca en prosa ("...decía `_completado: 2026-01-0N_` en su día"): sin este
    arreglo, migrar 10 filas históricas así seguía dejando 6 borradas tras un solo evento normal,
    igual que antes de cerrar el hueco original.
  - **La primera neutralización (meter un espacio: `_completado:` → `_completado :`) rompía la
    identidad de una fila `(inline)` (sin wikilink).** `apply_research_upsert` encuentra esas filas
    comparando `plain(Tema)` contra el Tema del evento, y `plain()` (journal-compact.py) quita
    guiones bajos/asteriscos/backtick pero NO un espacio de más — con el espacio, el Tema
    neutralizado ya no hacía `plain()`-match contra el Tema original del evento: la fila migrada
    quedaba huérfana y el evento le insertaba una fila NUEVA al lado, duplicando en silencio — el
    mismo modo de fallo que el todo-o-nada de la primera ronda existe para impedir, reintroducido
    por otra puerta. Ahora se QUITA el guion bajo inicial en vez de meter un espacio: sigue
    rompiendo `COMPLETADO_RE` (exige ese guion bajo) y es neutro para `plain()` (que de todos modos
    lo iba a quitar). Sin prevalencia medida hoy (0 de 24 instalaciones tienen esta combinación:
    marca literal en el Tema + fila `(inline)`), pero el arreglo es de una línea y ya verificado.
  - **Quitar solo UN guion bajo no bastaba si había varios apilados.** Un valor con guiones bajos
    apilados justo antes de la marca (`__completado: 2020-01-01__`) hace que `COMPLETADO_RE`
    matchee empezando en el SEGUNDO guion bajo — quitar solo el que el match consumió deja el
    PRIMERO todavía pegado a "completado:", reconstruyendo la marca (`replace` de una sola pasada
    no lo veía). `_defuse_completado` ahora retrocede sobre TODOS los guiones bajos contiguos antes
    del match, no solo uno, y repite hasta que no quede ningún match — sigue siendo neutro para
    `plain()` (que también los quita todos). Sin prevalencia medida hoy.
  - Migrar una fila cuyo Archivo ORIGINAL ya trae una marca `_completado:` genuina, en una tabla
    que ANTES de migrar estaba en cuarentena, ahora lo avisa explícitamente en el resumen impreso
    (esa marca nunca competía en la poda; desde que la cabecera es canónica, sí compite) — antes
    quedaba solo documentado en el docstring, sin avisar cuando de verdad ocurre.
  - **El todo-o-nada de "ninguna fila migra si alguna no puede" dejaba tablas YA lenient-canónicas
    completamente sin arreglar.** El arreglo anterior (última columna Archivo/File pero el resto
    fuera de orden) migra bien una tabla LIMPIA, pero si esa misma tabla tenía además una fila de
    ancho ambiguo, el todo-o-nada bloqueaba TODA la tabla — incluidas las filas que sí calificaban
    — dejando la cabecera lenient intacta y el hallazgo curado expuesto igual que antes. Bloquear
    ahí no protegía nada (esa tabla nunca tuvo cuarentena que perder): ahora migra lo que puede y
    reescribe la cabecera; la fila sin migrar queda tan expuesta como ya estaba, nunca más. El
    todo-o-nada original sigue intacto para una tabla genuinamente en cuarentena hoy.
  - **Una columna de rol fecha ya NO se anexa como `_completado: <fecha>_` al Archivo** (la única
    marca que sigue prohibida ahí, más allá de la neutralización de arriba). Una fila legacy sin
    esa marca nunca compite en la poda por fecha (`COMPLETADO_RE`/`MAX_RESEARCH_DONE`, tope 5):
    sobrevive para siempre. Marcar toda una tabla histórica de una vez la vuelve podable de golpe,
    y el PRIMER `research.upsert --status completed` normal que llega después borra el excedente
    sin aviso — medido en una instalación real (un proyecto del usuario): 10 filas
    históricas sin marca, 0 borradas antes de migrar; tras migrar y un solo evento normal, 6
    borradas. Ninguna fila gana poda por un valor que este script haya escrito o plegado —
    excepción única y documentada, no observada en ninguna instalación real (medido: 0 de 24): una
    marca GENUINA que ya vivía en el Archivo original de una tabla que ANTES de migrar era de solo
    lectura nunca competía en la poda (esa tabla nunca se escaneaba); tras migrar, la poda sí la ve
    — no porque este script la haya escrito, sino porque el header ahora refleja lo que esa celda
    siempre decía. `_defuse_completado` nunca toca el Archivo original a propósito (el caso O exige
    preservar una marca legítima) y no hay forma de distinguir por código una marca genuina de una
    coincidencia en una celda que ya existía antes de que este script la tocara.
  - El lock del journal se adquiere antes de leer, no después (una lectura sin lock puede
    sobreescribir la escritura de un compactador concurrente con una copia ya vieja).
  - La plantilla de `/checkpoint-3t` (Step 3-pre) y su copia local congelada de este propio repo
    describían el criterio insuficiente ("última columna no es Archivo/File") como el disparador —
    corregidas a describir el chequeo real (nombre Y orden exactos).
  - **"Nunca se descarta" se leía como garantía general y no lo era.** Solo aplica a una columna
    SIN celda propia (rol `extra`/`fecha`, que se anexa a Archivo). Una columna que SI mapea a un
    rol canónico (Resultado, o Next step/Origen en Active) va a SU PROPIA celda, tal cual — y esa
    celda queda sujeta al mismo ciclo de vida que ya tiene en una fila nativa: un evento legítimo
    con `--resultado`/`--next-step`/`--origen` la reemplaza por completo, exactamente como se
    espera de ese campo, migrado o no. Afecta a ~49 filas en 13 instalaciones donde la prosa
    curada vive bajo un nombre legacy que SI mapea a un rol (`Key Findings`, `Conclusion`…):
    reemplazarla con un valor nuevo es la semántica correcta del campo, no un defecto de la
    migración — la prosa del docstring/CHANGELOG lo decía de forma más amplia de lo que el código
    garantiza, ya corregido.
  - Migrar una fila cuyo texto original tenía la forma de la marca (y se neutralizó) ahora lo
    anuncia en el resumen impreso — antes ese cambio de un carácter no se veía en ningún lado.

  Sigue abierto, no bloqueante (`p-5457992187`): `ROLE_ALIAS` no cubre todos los nombres de columna
  que existen en instalaciones fuera de las 5 medidas (medido: al menos 9 más, en 11
  instalaciones) — esas tablas se quedan tal como estaban, sin tocar. No siempre es "de solo
  lectura": alguna de esas 15 tablas puede YA ser lenient-canónica hoy (independiente de este
  script), y en ese caso ya está expuesta con o sin `ROLE_ALIAS` — medir eso antes de ampliar el
  diccionario.
- `/checkpoint-3t` Step 3-pre corre `repair-research-index.py "$MEMORY_DIR" --apply` justo después
  de `repair-plans-index.py` y antes de `check-active-research.py` — el mismo camino automático que
  ya usa la migración de planes, con el commit de checkpoint como red de seguridad.

## [2.31.5] - 2026-09-21
Cierra los dos pendientes que dejó 2.31.4 (`p-e1d9cb75fa`, `p-63801135fd`). Tres rondas de
`/goalspec:adversary` (Codex) rompieron tres reglas que decidían de quién es una fila de research
por su forma: el enlace abre la celda, un solo dueño, Archivo primero. Cada ronda construyó una
fila que la regla clasificaba mal y que un `completed` terminaba borrando. La versión final no
intenta clasificar mejor: limita lo que un error puede hacer. Las rondas cuarta a sexta
encontraron que la poda, la inserción y el marcador de "Active vacía" seguían escribiendo en las
tablas de solo lectura; ya no lo hacen.

### Fixed
- **`research.upsert` podía actualizar, o BORRAR, la fila de otro research.** `find_research_row`
  buscaba `[[research/<slug>]]` en toda la fila, así que una fila que citaba el research en su Next
  step o su Resultado pasaba por la fila de ese research. Un update le pisaba celdas, y un
  `--status completed` la borraba de Active. Caso vivo: la fila 25 de un proyecto del usuario cita
  `barrido-owasp-sql-live-2026-07-30` en prosa, y ese research no tiene fila propia. Ahora
  (`find_research_owned_row`):
  - En una tabla cuya última columna se llama `Archivo` o `File`, la fila de X es la que tiene el
    enlace de X al inicio de esa última celda, que es donde lo escribe el compactador. Lo que diga
    el resto de la fila no cuenta.
  - En cualquier otra tabla (formatos viejos como `Topic | File | Resultado`,
    `Slug | Topic | Fecha | Sesion` o `... | Key findings`), la búsqueda es la de siempre, pero la
    tabla es de solo lectura. Sus filas sirven para no duplicar. Si el evento pide cambiar o borrar
    una fila, o insertar una nueva (cuando esa es la tabla anclada de `## Active Research` o
    `## Completed Research`), va a cuarentena (`research-legacy:`, no se rescata sola) y el archivo
    no se toca. La poda y el marcador de "Active vacía" (ni ponerlo ni quitarlo) tampoco escriben
    en ella; eso no va a cuarentena, porque el evento no los pidió: simplemente no ocurren. Escribir ahí por posición ya corrompía: en `Topic | File | Resultado`, un
    `completed` escribía el resultado encima de la celda File, y una fila nueva entraba con las
    columnas cruzadas. **Efecto visible:** en las instalaciones cuya tabla anclada es de este tipo
    (medidas en cinco proyectos del usuario), un
    research nuevo va a cuarentena con el mensaje de cómo migrar la tabla a la cabecera canónica de
    esa sección (`Tema | Next step | Origen | Archivo` o `Tema | Resultado | Archivo`). Un proyecto del usuario
    ya iba a cuarentena antes de este cambio, por otra causa: su título `## Completed Research
    (recent)` no tiene tabla (`no-anchor:`). Ninguna de las seis tiene un `research.upsert` en el
    historial de su journal (de los 57 aplicados en las 12 instalaciones al 2026-09-21).
  - La búsqueda por título (para filas `(inline)`) ya no toma una fila que tiene el enlace de otro
    research al inicio de alguna celda.
  Medido en 12 instalaciones (2026-09-21): las 572 búsquedas dan la misma fila que en 2.31.4 salvo
  esa fila 25, que es el arreglo. De las filas encontradas, 88 están en tablas con
  `Archivo`/`File` y 13 en tablas de solo lectura; en el historial del journal de esas
  instalaciones, ninguno de los 57 `research.upsert` aplicados al 2026-09-21 tocó una de esas 13. `plan.upsert`
  no cambia: `find_plan_rows` ya anclaba a la celda 0 desde 2.25.1.
  Test: `bin/test-research-row-lookup.sh`, 19 casos. Con 2.31.4 fallan 1, 2, 3, 7, 8, 10, 11, 12,
  13, 16, 17, 18 y 19; los casos 4, 5, 6, 9, 14 y 15 vigilan que no cambie lo que ya funcionaba (Archivo
  decorado, `_completado:`, fila `(inline)`, fila propia que cita a otro research, evento sin
  cambios, ciclo completo en una tabla vieja con `File` al final).
- **Tabla de sesiones de 4 columnas bajo otro título** (límite declarado en 2.31.4): si no hay
  ninguna tabla de 5 columnas, `need_table` adopta como `## Sessions` una de 4 cuya cabecera sea
  `Fecha | Sesión | Status | Resumen` (por nombre, no solo por ancho), y `heal_session_table` le
  agrega `Commit`. Una tabla de 5 sigue ganando, y una de 4 con otros nombres no se toca. Si hay
  DOS o más tablas de 4 con esa cabecera, el evento va a cuarentena con el motivo y la salida (no
  se adivina cuál es la real, y no se rescata solo). Ningún proyecto medido tiene esta forma; el
  arreglo es preventivo. Test: casos 10 y 11 de `bin/test-session-index-heal.sh`.


## [2.31.4] - 2026-09-21
Origen: Codex revisó en un proyecto del usuario el diff que sincronizaba las plantillas de 2.31.x (hallazgos
enviados por una sesión de ese proyecto). Los cuatro se reprodujeron contra el fuente del plugin.
Una ronda de `/goalspec:adversary` (Codex) rompió la primera versión: la reparación podía borrar
una fila que solo CITABA la sesión en su Resumen, juntaba filas bajo una cabecera de 3 columnas, y
Step 3b se contradecía en su última línea. Los tres están corregidos; los dos del compactador
tienen test, el de Step 3b es texto de plantilla y ningún test lo revisa. La ronda 2 señaló un
fallo anterior, de la misma familia, que también se corrige aquí (segundo punto de abajo).

### Fixed
- **`_session-index.md` con cabecera de 4 columnas duplicaba cada sesión.** Instalaciones viejas
  (dos proyectos del usuario) tienen `Fecha | Sesión | Status | Resumen`, sin `Commit`. La búsqueda de la
  fila existente (`find_row_anywhere`) solo mira tablas de 5 columnas, así que el segundo
  `session.add` de una sesión (el del commit) insertaba otra fila. La poda de `MAX_SESSIONS` cuenta
  filas, así que el índice guardaba 5 sesiones en vez de 10 (así desapareció
  `2026-09-18-fase-0-backup-vps-restic-syncthing` de un proyecto del usuario). Ahora el compactador, al aplicar
  cualquier `session.add`: (1) agrega `Commit` a una cabecera de 4 columnas; (2) con la cabecera
  ya en 5, junta las filas de la misma sesión que ya estaban duplicadas. La sesión se lee de la
  celda Sesión, nunca del resto de la fila: un Resumen que cita otra sesión no cuenta. Gana la fila
  de arriba, celda por celda donde no está vacía. No es porque la tabla esté ordenada (la de
  uno de ellos va de vieja a nueva), sino porque el bug crea cada duplicado insertando por encima de
  todas las filas, incluida la anterior de su misma sesión. Un proyecto afectado se repara solo en
  su siguiente `/checkpoint-3t`, sin migración. Las sesiones ya podadas no vuelven al índice; sus
  fichas en `sessions/` siguen ahí. Otra forma de tabla (cabecera de 3 columnas, filas de 6
  celdas) no se toca: ni su cabecera ni sus filas. Test: `bin/test-session-index-heal.sh`
  (con 2.31.3 fallan los casos 1-4, 8 y 9; los casos 5, 6, 6b y 7 vigilan que la reparación
  no toque lo que no debe).
  **Límite conocido, anterior a este cambio:** una tabla de 4 columnas bajo otro título (p. ej.
  `## Historial`) sigue sin adoptarse: el compactador crea un `## Sessions` nuevo a su lado y la
  fila vieja no se ve. Ningún proyecto medido tiene esa forma.
- **`session.add` podía actualizar la fila equivocada** (fallo anterior a 2.31.4). Para encontrar
  la fila de una sesión, `find_row_anywhere` buscaba el enlace en toda la fila. Si el Resumen de
  otra fila citaba la sesión y esa fila estaba antes, el update le pisaba Status, Resumen y Commit.
  un proyecto del usuario tiene esa forma hoy (`agent-build` cita `subagent-skill-build` justo encima de su
  fila). Ahora la búsqueda de `session.add` mira solo la celda Sesión (`cell=1`). La de
  `plan.upsert`/`research.upsert` no cambia. Test: caso 9 de `bin/test-session-index-heal.sh`.
- **`/checkpoint-3t` Step 3b:** una fecha de hoy o ya pasada caía en la regla de "5 días", y un
  "revísalo hoy" quedaba a 5 días, fuera de `<next-step>`. Ahora esa fecha va **sin** `--revisar`:
  la espera terminó y el pendiente es accionable ya. La instrucción final del paso ("Convierte el
  resultado a `--revisar`") lleva la misma excepción.
- **`/checkpoint-3t` Step 8, caso 5 de `<next-step>`:** pedía leer `_revisar` en la sección
  `## Pendientes` de la ficha, que solo guarda texto e id. Ahora se busca el id en `_pendientes.md`.
- **`/triage-3t`:** las correcciones (`pendiente.update`, desde 2.29.0) no tenían destino en el
  Step 2 ni fila en la propuesta del Step 3, así que no pasaban por la aprobación del usuario.
  Ahora hay un sexto destino, `corregir`, con el texto o la prioridad exactos en la propuesta y su
  cuenta en el RESUMEN. Había dos pasos "4c"; Compactar pasa a 4d.


## [2.31.3] - 2026-09-21
### Changed
- CI instala `markdown-it-py` (solo para las pruebas) para que `tools/oraculo-rewrite-rule.py`
  corra en ubuntu, macos y windows en cada push, en vez de salir como skip. El plugin no lo usa.


## [2.31.2] - 2026-09-21
### Fixed
- **CI de Windows en rojo desde 2.29.0**: `test-pendiente-update.sh` (caso 16) sumaba con
  `paste -sd+ - | bc`, y el Git Bash del runner de Windows no trae `bc` (`bc: command not found`,
  rc=127). Se suma con `awk`. Comprobado en un PATH sin `bc`: 78/78. Ubuntu y macOS nunca fallaron.


## [2.31.1] - 2026-09-21
Origen: el estado final de 2.31.0 no lo habia revisado nadie de fuera (`p-bc9432d258`). Una ronda
adversaria externa, acotada a la comparacion de sangrias de `rewrite_rule` (`learning.update`),
la rompio con tres hallazgos; un parser CommonMark usado como oraculo encontro 133 clases de
fallo (`tools/oraculo-rewrite-rule.py` con sus valores por defecto, contra 2.31.0).

### Fixed
- **`learning.update` podia reescribir algo que no era una regla, o dejar contenido de la regla
  colgando, sin cuarentena.** Casos: una regla dentro de un bloque de codigo o de HTML; una linea
  con sangria de 4 tras una linea en blanco (es codigo); `2. x` tras un parrafo (es continuacion
  del parrafo, no un item); `- - -` (raya horizontal); `#t` tomado por cabecera; un espacio duro o
  un U+3000 contados como sangria; una continuacion sangrada tras una linea en blanco. Medido en los
  learnings de 42 proyectos del autor (corpus privado y vivo, 26002 reglas el 2026-09-21): 2.31.0
  aceptaba 24268 y reescribia MAL 167 (0 en este repo). La pregunta al usuario citaba 24266: el
  corpus cambio entre las dos corridas porque otras sesiones escriben en el.
- La correccion NO es otra heuristica de sangrias. `b_no_mas_adentro_que_a` desaparece y
  `regla_reescribible` acepta solo una LISTA BLANCA: regla en la columna 0 con marcador ASCII, una
  cadena de items que arranca donde CommonMark abre lista, lo siguiente cierra el item, y ninguna
  valla ni HTML antes en el fichero. Lo demas se niega con motivo (`forma`, `anterior`,
  `bloque-multilinea`, `codigo-antes`).
- **Coste declarado** (misma corrida): acepta 19015 de 26002 y se niega a 6987, el 27% (2.31.0 se
  negaba a 1734, el 7%; en este repo, 0%). Cero reescrituras malas contra el oraculo, en ese corpus
  y en 985849 documentos generados (`N3=500000 N4=400000 SEED=19`). Recuperar las 4150 reglas que
  se niegan por `codigo-antes` pide un parser; se valoro
  vendorizar uno y se descarto por ahora (seria la primera dependencia externa del plugin).
- El docstring de `rewrite_rule` afirmaba "0 de 247 reglas multilinea" como si valiera para todo
  corpus. Era de este repo solo.

### Added
- `tools/oraculo-rewrite-rule.py`: fuerza bruta de `rewrite_rule` contra markdown-it-py. Lo corre
  `tools/run-tests.sh`. Contra 2.31.0 da 133 clases de fallo, contra 2.31.1 cero.
- `tools/run-tests.sh` distingue un SKIP de un ok: una suite que sale 0 con ultima linea `SKIP`
  se lista como `skip` y el resumen dice `VERDE CON SALTOS`, nunca `TODO VERDE`. Antes el SKIP del
  oraculo (sin markdown-it-py, el estado normal) contaba como verde (subagente adversario).
- `test-learning-update.sh`: caso 19 reescrito (la propiedad de forma, por fuerza bruta sobre
  blancos ASCII y no ASCII) y caso 22 (los contraejemplos de la ronda, fichero intacto byte a byte).
  80 asertos. Seis mutaciones de las ramas nuevas: todas las detectan la suite y el oraculo.


## [2.31.0] - 2026-09-20
Origen: una sesion par reporto que no existe forma de corregir un learning ya escrito, y el
usuario pidio revisar si el mismo hueco afecta a pendientes, planes, research y sesiones. Se midio
leyendo las 14 funciones `apply_*` de `journal-compact.py`, tipo por tipo y superficie por
superficie. El resultado no es un hueco, son tres, y la familia ya era incoherente:

| Tipo | Superficies que el journal escribe | Editar | Deshacer un cierre |
|---|---|---|---|
| pendiente | `_pendientes.md` + `pendientes/YYYY-MM.md` | si, completo | `reopen` revierte `expire`; **`resolve` no tenia reversa** |
| plan | `_plans-index.md` | si (titulo, status, celdas) | **libre y sin guardian** |
| research | `_research-index.md` | parcial; el **tema no** (es la llave) | **monotono a proposito**, `return False` mudo |
| session | `_session-index.md` | parcial; **fecha y alias no** | n/a |
| learning | `_learnings.md` + `learnings/<topic>.md` | **nada** | **nada** |

`research` prohibe la reversa para que un replay viejo no deshaga un cierre; `plan` la permite sin
mirar. Es el mismo problema decidido al reves en dos ficheros (learning 106). `expire`/`reopen` ya
lo tenian bien resuelto: archivar verbatim al cerrar, y entonces la reversa EXIGE que la linea
archivada exista — un hecho en disco, no una regla en prosa, es lo que distingue una reversa
deliberada de un replay. Esta version generaliza ese patron y construye los dos huecos con caso
real medido; los otros tres quedan disenados con su pendiente, sin codigo.

- **`learning.update` (evento nuevo)**: `--topic T [--match-prefix P --text T2]
  [--quickref-prefix QP --quickref Q2] [--title TT] [--when W]`. Corrige una regla YA escrita en
  cualquiera de las **tres** superficies de un learning (el bullet del cuerpo de
  `learnings/<topic>.md`, la fila de `## Topic Files`, la regla numerada del `## Quick Reference`),
  cada una anclada y escrita por separado. Hasta aqui el unico camino era emitir un learning NUEVO
  que dijera "la anterior esta vencida": el indice quedaba mal **Y** anotado y el recall devolvia
  las dos. Se uso dos veces en la semana del 2026-09-19.
- **El numero de la regla se conserva**, que es el punto y no un detalle. Las reglas se citan por
  numero, asi que renumerar rompe esas citas — el mismo dano que renombrar el `_id:` de un
  pendiente, que es justo por lo que existe `pendiente.update`. La cifra, con su corpus y su
  comando declarados, porque una version anterior de esta entrada dijo "38 citas" sin decir sobre
  que y un adversario externo no pudo reproducirla (el `grep` de este entorno respeta `.gitignore`
  y se saltaba `memory/`, que aqui no se versiona):

  ```
  grep -roiE "\b(learning|regla|rule)s? [0-9]{1,3}\b" plugins/ \
    --include='*.py' --include='*.sh' --include='*.md' | wc -l
  ```

  **37** en `plugins/` (el codigo y las plantillas que se publican) y **118** anadiendo `memory/`
  (la memoria de este proyecto, que no se versiona). Cualquiera de los dos corpus sostiene la
  decision; lo que no la sostenia era una cifra sin corpus.
- **El ancla es topic + prefijo del texto de hoy**, porque un learning NO tiene id estampado en su
  linea. Esa asimetria con `pendiente.update` (que ancla por `--id`) es la parte dificil del
  problema. Medido antes de elegirlo: **0 colisiones de prefijo a 40 caracteres** entre las 131
  reglas del Quick Reference. El prefijo se compara sin enfasis y sin distinguir mayusculas —
  exigir los asteriscos convertia el evento en una trampa de citado, que es como se vuelve al
  workaround. Cero coincidencias o mas de una es cuarentena (`no-anchor` / `ambiguous`) y el motivo
  **lista las reglas candidatas**; nunca una reescritura a ciegas.
- **La fila de `## Topic Files` se ancla a la CELDA, no a la fila entera.** `find_row_anywhere`
  hace `search` sobre la fila completa, asi que una fila cuya columna "When to consult" citara
  `[[learnings/otro-tema]]` se llevaba el update y reescribia el titulo del tema equivocado. Al
  INSERTAR eso solo producia un duplicado; al REESCRIBIR corrompe una fila ajena. Cerrado con
  `find_topic_row`, sin tocar el helper compartido. Defecto aportado por una sesion par que lo
  midio en el otro arbol.
- **`pendiente.reopen` revierte tambien un `resolve`**, no solo un `expire`. `apply_resolve_index`
  hacia `del lines[i]` sin archivar nada, asi que `reopen` —que solo miraba `_caducados.md`—
  devolvia `False` en silencio sobre un resuelto y un cierre equivocado no tenia vuelta atras por
  evento (pendiente `p-d949b88e8a`). Ahora `resolve` archiva la linea VERBATIM en
  `pendientes/_resueltos.md` antes de borrarla, con el mismo orden que `expire` (primero el
  destino, despues el origen: el peor caso es que quede en los dos, nunca en ninguno), y `reopen`
  la devuelve **byte a byte** a su seccion de prioridad original y limpia las celdas
  `Resuelto`/`Sesion resolucion` de la fila mensual — el paso que el 2026-09-19 hubo que hacer a
  mano porque ningun evento lo deshacia.
- **Fichero APARTE de `_caducados.md`, no una marca mas dentro de el.** Medido: `_caducados.md`
  tiene tres lectores y uno es `expire-pendientes.py`. Meter ahi los resueltos le cambia la cuenta
  de lo que caduco por edad. Ademas son dos cosas distintas: "dejo de ser un compromiso" y "se
  cerro".
- **Los dos silencios se separan.** `reopen` sobre un id que nunca existio sigue siendo un noop
  mudo (no hay nada roto que reportar). `reopen` sobre un pendiente cerrado ANTES de 2.31.0 —que no
  tiene linea archivada— pasa a cuarentena `no-archivado`, diciendo por que no hay texto que
  devolver y que use `pendiente.add --creado` para reproducir el id. Antes los dos eran el mismo
  `return False`.
- **Arreglo lateral declarado: un replay de `pendiente.update` caia en cuarentena.** Medido, no
  razonado: fixture -> update -> compactar -> devolver el evento de `.journal/applied/` a
  `pending/` -> compactar daba `quarantined=1` con `prefix-mismatch: ... otra sesion la cambio
  entre la emision y el compactado` — y no habia otra sesion. El guardian de prefijo corria ANTES
  de mirar si la linea ya estaba corregida, y el prefijo se captura en la EMISION (texto viejo),
  asi que en un replay no casa POR CONSTRUCCION. Contradecia la cabecera del propio compactador
  ("un replay de evento ya aplicado se archiva"). Se invierte el orden — igualdad primero,
  guardian despues — acotado a ese reorden. `learning.update` nace ya con el orden bueno; enviar
  uno idempotente y otro no seria la misma incoherencia que esta version le critica a
  research-vs-plan.
- **`checkpoint-audit.py` dejaba de contar bien las filas mensuales.** Hacia `glob` de
  `pendientes/*.md` y concatenaba todo como pajar para responder "este id tiene fila mensual?", asi
  que un id que SOLO estuviera archivado contaba como que si. Era falso ya con `_caducados.md`;
  `_resueltos.md`, que crece en CADA cierre, lo habria vuelto el caso normal. Ahora filtra por
  `^\d{4}-\d{2}\.md$`, como ya hacian los otros tres lectores del directorio.
- **Enrutamiento en todos los carriers**, que es lo que decide si el evento se usa: `/checkpoint-3t`
  Step 4 (seccion nueva "corregir una regla YA escrita"), `/save-learning`, `/triage-3t` (reversa de
  un cierre), `journal-guard.sh` y `bash-journal-nudge.sh` (el aviso que sale al denegar una
  edicion a mano no nombraba los eventos que existen para eso), y el README (decia "Ten event
  types" cuando ya son doce). Sin esto el workaround se repite aunque el evento exista.
- **Correccion a la premisa de partida, medida**: `journal-guard.sh` solo protege `memory/_*.md` y
  `pendientes/YYYY-MM.md`. El **cuerpo** de `learnings/<topic>.md` NO esta bajo `journal_strict` y
  si se puede editar a mano hoy. Lo que no tenia salida sancionada son las **dos superficies dentro
  de `_learnings.md`** (Quick Reference y la fila de resumen). Para el cuerpo, `learning.update`
  aporta atomicidad, seguridad ante escrituras concurrentes y consistencia con las otras dos, no
  ser el unico camino.
### Tres defectos que encontro el adversario externo, y que estaban en el codigo nuevo

Ninguno de los tres lo tenia yo visto; los tres son de esta misma version.

- **Un replay del cierre volvia a cerrar un pendiente reabierto a proposito.** El caso que el
  primer test no cubria: alli el replay corria con el pendiente AUN cerrado, que es el facil.
  Reabierto, la linea vuelve a estar viva, asi que el evento viejo la encontraba otra vez y la
  cerraba — deshaciendo en silencio una decision deliberada del usuario. Peor que el hueco que esta
  version viene a cerrar. Ahora `reopen` anota la reversa en **`.journal/reabiertos.log`** (id + ts
  del evento revertido) y `resolve` no reaplica un cierre que figure ahi. Se compara el TS, no solo
  el id: un cierre nuevo posterior es legitimo y pasa; solo se frena la reaplicacion del que ya se
  deshizo. El registro va a `.journal/` y no como marca dentro del archivo porque los dos ficheros
  de archivo tienen un invariante que su propia bateria defiende — tras un reopen el item vive en
  EXACTAMENTE UN sitio— y marcarlo alli lo rompia (lo detecto `test-expire-reopen.sh` al intentarlo).
  De paso, `expire` pasa a archivar por el mismo helper: su idempotencia medida solo por id se
  habria saltado el archivado de una caducidad nueva tras un reopen, borrando la linea sin guardarla.
- **`learning.update` podia saltarse una correccion legitima.** `find_rule_anchored` recorria la
  region buscando CUALQUIER regla igual al texto nuevo y, si la encontraba, declaraba replay. Con
  dos reglas distintas donde una ya dice lo que la otra debe decir, la vencida se quedaba sin
  corregir y en silencio. Ahora se resuelve primero por el prefijo —el ancla que el emisor eligio— y
  la igualdad global solo decide cuando el prefijo no casa nada, que es el replay de verdad.
- **`rewrite_rule` reescribia el estilo ajeno y dejaba texto viejo colgando.** `rule_text` acepta
  `-` y `*` como vineta, pero la reconstruccion usaba siempre `-`. Y solo sustituia la PRIMERA
  linea: una regla de varias lineas se quedaba con el texto nuevo arriba y sus continuaciones
  viejas debajo, diciendo dos cosas. Ahora conserva la vineta real y sustituye el bloque entero,
  **avisando** de cuantas continuaciones retiro — colapsar lineas en silencio es borrar contenido
  sin que nadie lo vea.

Y tres mas de una SEGUNDA ronda, sobre los arreglos de la primera — los tres son el mismo tipo de
fallo: el arreglo cerraba el caso central y dejaba abierto un borde.

- **La proteccion del replay se podia perder por la puerta del manejo de errores.** Si
  `.journal/reabiertos.log` no se podia escribir, `anotar_reabierto` solo avisaba y el reopen se
  completaba igual: reapertura hecha, pero SIN registro, o sea deshecha mas tarde y en silencio por
  el replay del cierre. Ahora el registro se escribe ANTES de tocar nada y su fallo es cuarentena
  `no-registro`: si no se puede proteger la reversa, no se hace la reversa. Queda un limite que no
  se puede cerrar y se declara: si alguien BORRA ese fichero, la proteccion se pierde y el
  comportamiento degrada al de antes de 2.31.0.
- **Una sublista indentada bajo una regla se tomaba por la regla vecina.** `rule_text` reconoce una
  vineta este donde este, asi que el bloque se cortaba antes de tiempo y la sublista vieja se
  quedaba colgando bajo el texto nuevo — justo lo que el arreglo anterior venia a impedir. Ahora
  manda la SANGRIA: solo una regla a la misma sangria o menos corta el bloque.
- **El replay por igualdad global deja de ser mudo.** Si el prefijo no casa nada pero otra regla ya
  dice el texto nuevo, se toma como replay. Es lo correcto casi siempre, pero si otra sesion cambio
  la regla entre la emision y el compactado podria ser OTRA. Sin un id no se pueden distinguir —un
  learning no lo tiene— asi que el caso no se cierra; lo que si se hace es avisar en vez de callar.

Y una TERCERA ronda, esta en otro modelo (el cambio de voz que se vuelve obligatorio tras dos
breaks del mismo sitio), cerro la unica parte que seguia rompiendose:

- **`learning.update` deja de reescribir reglas de varias lineas: se NIEGA.** Las dos versiones
  anteriores lo intentaron y dos adversarios distintos las rompieron con casos distintos. La
  primera dejaba las continuaciones viejas colgando bajo el texto nuevo. La segunda sustituia el
  bloque decidiendo por sangria, y una sublista indentada lo cortaba antes de tiempo; corregido eso,
  un bloque de codigo con una linea que empieza por `- ` dentro volvia a cortarlo, dejando la valla
  de cierre huerfana y el markdown roto — **y en silencio**, porque no se absorbia ninguna linea y
  el aviso estaba atado a "absorbi N". Cada arreglo cerraba un caso y abria el siguiente.
  Lo que cierra el problema no es un parser mejor, es el alcance. **Medido sobre el corpus real: 0
  de 247 reglas de `memory/learnings/` tienen lineas de continuacion**, y las 131 del Quick
  Reference tampoco. La capacidad de reescribir bloques no servia a NINGUN caso real y era la unica
  fuente de estos fallos. Ahora una regla que arrastre cualquier cosa —continuacion, sublista,
  tabla, bloque de codigo— cuarentena `bloque-multilinea` y el fichero no se toca. El peor resultado
  posible pasa de "te corrompo el fichero sin avisar" a "no lo toco y te digo por que".
- **El README decia "Twelve event types" y son ONCE.** Error de aritmetica mio: eran diez y
  `learning.update` hace once, no doce. Contados en el `choices` de `journal-emit.py`, no en la
  prosa.

Una CUARTA ronda, acotada solo a ese cambio de enfoque y autorizada por el usuario, encontro dos
cosas mas — ya sin nada inseguro ni sin falsar:

- **La sangria se comparaba en caracteres, no en columnas.** Un tabulador es UN caracter y varias
  columnas, asi que una sublista indentada con tabulador bajo una regla indentada con espacios
  salia "menos indentada" que su padre, pasaba por regla hermana, y la regla se reescribia dejando
  la sublista vieja pegada — sin cuarentena y sin aviso. Contar columnas tampoco lo cierra: la
  anchura de un tabulador no esta definida, asi que con 4 empata con cuatro espacios y con 8 no.
  Se aplica la misma politica que el resto de la funcion: **cuando las dos sangrias mezclan
  tabulador y espacios no se decide, se cuarentena**. Los dos casos exactos del adversario
  (`['    1. parent', '\t- child']` y su variante mezclada) ahora se niegan; los legitimos
  (hermana a la misma sangria, hermana sin sangria, linea siguiente en blanco) siguen pasando.
- **Y una QUINTA ronda, en el otro modelo, rompio tambien esa comparacion de sangrias** — y con
  ella la leccion de toda la version. Mi guardian preguntaba "¿hay tabulador en un lado y no en el
  otro?", cuando lo que importa es "¿depende esta comparacion de cuanto mida un tabulador?". Con
  las dos sangrias mezclando tabulador y espacios en posiciones distintas (`'    \t- padre'` contra
  `'\t - hijo'`) la respuesta cambia entre anchura 4 y anchura 8, y la funcion respondia igual.
  El siguiente intento —muestrear las anchuras 1, 2, 4 y 8 y exigir que coincidieran— parecia
  cerrarlo y no: `'  \t '` contra `'   \t'` coincide en esas cuatro y discrepa en 3. **Un sondeo no
  puede cerrar un "para todo".** La version que queda no muestrea, DECIDE: sangrias identicas byte
  a byte estan al mismo nivel con cualquier anchura; sangrias sin ningun tabulador se comparan por
  longitud; cualquier otra cosa se niega. Comprobado por fuerza bruta sobre los 3969 pares de
  sangrias de hasta 5 caracteres: 78 escrituras, **0 ambiguas** con anchuras de 1 a 32. Esa
  comprobacion de PROPIEDAD (no una lista de ejemplos) es ahora un caso del arnes.

  Las cuatro versiones de esta comparacion fallaron por lo mismo: responder a una pregunta mas
  facil que la de verdad. Contar caracteres, contar columnas con una anchura fija, negarse solo
  cuando el tabulador esta en un lado, muestrear anchuras. El patron —y la regla que deja esta
  version— es que **un proxy no cierra un invariante: o decides la propiedad, o te la rompen por el
  borde que el proxy no mira.**
- **El comentario que justificaba el cambio afirmaba una imposibilidad que no esta demostrada.**
  Decia que delimitar un bloque de markdown "no se puede hacer sin riesgo". Con un parser de
  markdown de verdad si se puede; lo que hay son dos hechos medidos (cero casos reales que lo
  necesiten, y tres rondas rompiendo la heuristica casera) que sostienen una decision de ALCANCE,
  no una imposibilidad tecnica. Reescrito para decir eso, y para decir cual seria el camino si el
  corpus cambia: una dependencia de parser, no otra heuristica de sangria.

Esa tercera ronda **si pudo correr las 30 suites** (su entorno escribe en `$TMPDIR`, el del otro
backend no) y verifico los conteos de los arneses ejecutandolos: 18/52, 15/52 y 26/78. Eso cierra la
unica afirmacion grande que ningun verificador independiente habia podido comprobar.

Y el diseno de `research.rename` se cerro decidiendo en vez de describiendo: una fila `--inline`
**no se renombra**, cuarentena `sin-identidad`. Su unica identidad es el tema plano, que es lo que
el rename destruye; inventarle un alias o una lapida seria una segunda fuente de verdad, el mismo
callejon que 2.29.0 ya descarto con el ledger de ids.

Otros dos hallazgos de la primera ronda se cerraron sin tocar codigo: la cifra de citas por numero
ahora viaja con su corpus y su comando (arriba), y el diseno de los tres tipos diferidos se
escribio de verdad (abajo). Un sexto —"no pude correr las 30 suites"— es una limitacion del sandbox
del adversario, que no puede escribir ni en `$TMPDIR` y las suites usan `mktemp -d`: limitacion
ambiental, no hallazgo (learning 107).

- **Tests**: `bin/test-learning-update.sh` (nuevo, 21 casos / 59 comprobaciones) y
  `bin/test-resolve-reopen.sh` (nuevo, 15 casos / 52 comprobaciones). `test-pendiente-update.sh`
  pasa de 25 a 26 casos y de 74 a 78 comprobaciones con el caso de replay. Los dos ficheros nuevos
  no prueban la edicion —que es la parte facil— sino las propiedades que se pueden perder sin que
  nadie lo note: que el numero y la linea vuelvan identicos, que un replay sea noop y no cuarentena,
  y que un replay NO deshaga un reopen deliberado. Las 30 suites del directorio quedan en verde.
### Lo que NO se construyo — diseno, no promesa

Un adversario externo objeto, con razon, que la primera version de esta entrada decia "disenados"
y solo nombraba el campo que falta. Eso no es un diseno. Va el contrato completo de los tres, con
la decision de forma ya tomada: **tipos de evento NUEVOS, no banderas nuevas sobre los existentes**
— un compactador viejo ignora en silencio una bandera que no conoce (el rename se perderia sin que
nadie lo vea), mientras que un TIPO que no conoce cae en cuarentena, que es ruidoso. El codigo no
se escribio en esta version.

**1. `research.rename --slug S --tema T`** — corregir el tema de un research.
- *Identidad*: el slug. El tema es la celda 0 y es tambien la llave de busqueda de respaldo, que es
  justo por lo que no se puede corregir con el `upsert` de hoy.
- *Ancla*: la fila cuya CELDA DE FICHERO es `[[research/<slug>]]`, en `## Active Research` o en
  `## Completed Research`. A la celda, no a la fila: mismo defecto que se cerro en `## Topic Files`
  en esta version.
- *Las filas `--inline` NO se renombran: cuarentena `sin-identidad`.* Un adversario externo señalo
  el agujero y la respuesta es negarse, no inventar un ancla. Una fila inline no tiene wikilink, asi
  que su UNICA identidad es el tema plano — que es justo lo que el rename destruye. Despues del
  rename, un `research.upsert` con el tema viejo ya no casaria nada y crearia una fila DUPLICADA, y
  el compactador no tendria forma de saber que son el mismo research. Las alternativas (un alias,
  una lapida con el tema viejo) son una segunda fuente de verdad que, si se pierde, resucita el
  duplicado: el mismo callejon que ya se descarto en 2.29.0 con el ledger de ids. El mensaje de
  cuarentena dice que hacer: darle fichero al research primero (`[[research/<slug>]]`), que le da
  una identidad que sobrevive al cambio de tema, y renombrar despues.
- *Replay*: la celda ya es el tema nuevo -> noop. Ni el viejo ni el nuevo casan -> `no-anchor`.
- *Compatibilidad*: ninguna fila existente cambia de forma; el evento solo reescribe una celda.
- *Ficheros*: `journal-emit.py`, `journal-compact.py` (`apply_research_rename`), `_research-index.md`.
- *Criterio verificable*: dos corridas. (1) Tras renombrar una fila CON fichero, el tema viejo sale
  0 veces y el nuevo 1, el wikilink queda intacto, y **un `research.upsert` posterior que traiga el
  tema VIEJO no crea una fila duplicada** — el respaldo por tema plano de `find_research_row` ya no
  casa, pero el wikilink si. (2) Renombrar una fila `--inline` cuarentena y **no toca el fichero**.

**2. `session.amend --slug S [--date D] [--alias A]`** — corregir fecha y alias de una sesion.
- *Identidad*: el slug. La celda 1 es `[[sessions/<slug>\|alias]]` y la celda 0 es la fecha;
  `session.add` actualiza status/summary/commit y ninguna de esas dos.
- *Ancla*: la celda 1. Hoy `session.add` usa `find_row_anywhere`, que hace `search` sobre la fila
  ENTERA — el mismo defecto latente que en `## Topic Files`: una fila cuyo resumen cite
  `[[sessions/<otro-slug>]]` se lleva la escritura.
- *Replay*: las celdas ya iguales -> noop.
- *La arista que hay que resolver antes de escribir el codigo*: el compactador **poda por fecha**
  (10 sesiones). Cambiar la fecha de una fila cambia su orden, asi que un amend puede expulsar la
  propia fila que acaba de corregir. El amend NO debe podar: la poda se queda donde esta, en
  `session.add`.
- *Ficheros*: `journal-emit.py`, `journal-compact.py` (`apply_session_amend`), `_session-index.md`.
- *Criterio verificable*: la fecha queda corregida, el alias y el wikilink siguen siendo coherentes
  entre si, y **la fila sigue presente tras la corrida** aunque la fecha nueva la mande al final.

**3. `plan.reopen --slug S`** — el guardian de reversa que a `plan.upsert` le falta.
- *No es un campo que falte, es el problema contrario a research*: `apply_plan_upsert` sobreescribe
  la celda de status sin mirar, asi que **un replay de un `plan.upsert --status active` viejo
  des-completa un plan ya cerrado**, en silencio. `research` prohibe la reversa por miedo a
  exactamente esto y se pasa de largo (su `return False` es mudo). Los dos extremos estan mal.
- *Diseno*: el mismo patron que `resolve`/`reopen` de esta version. Un `plan.upsert` que RETROCEDA
  el status (de `completed|abandoned|superseded` a `active`) deja de aplicarse: **noop con aviso**,
  no cuarentena, porque un replay no es un error. Retroceder de verdad pide un `plan.reopen`
  explicito.
- *Replay*: `plan.reopen` anota la reversa en `.journal/reabiertos.log` con la clave
  `plan-<slug>` + ts del evento, el mismo registro y el mismo formato que estrena esta version para
  los pendientes. Asi el replay del cierre posterior tampoco vuelve a cerrarlo.
- *Ficheros*: `journal-emit.py`, `journal-compact.py` (`apply_plan_upsert` + `apply_plan_reopen`),
  `_plans-index.md`.
- *Criterio verificable*: tres corridas. Un replay de un `upsert --status active` viejo sobre un
  plan completed **no** lo reabre; un `plan.reopen` explicito **si**; y el replay del cierre que
  vino despues **no** lo vuelve a cerrar.

## [2.30.0] - 2026-09-19
Origen: el adversario externo que reviso el push de 2.29.0 encontro que
`checkpoint-audit-nudge.sh` — el aviso que salta al comitear un checkpoint sin haber corrido
`checkpoint-audit.py` — se apagaba con cualquier aparicion de `resumen: hecho=<n>` en los ultimos
4 MB del transcript, mirando el texto en crudo y sin preguntarse de donde venia la cadena. Su
propio test lo consagraba: metia esa linea en un mensaje del usuario y esperaba silencio. Es el
learning 12 otra vez — un arnes que acepta no-evidencia no vigila nada. Y el agujero era mas
ancho de lo que parecia: Step 7a manda pegar la salida LITERAL del audit en la ficha de sesion,
asi que toda ficha vieja lleva la cadena dentro, y un simple `cat` de una ficha anterior — o el
recall inyectandola como `attachment` — desactivaba el aviso de la sesion en curso.

- **La senal de silencio pasa a ser una prueba emparejada, no una cadena suelta.** El hook ya no
  busca texto: empareja por el id de la llamada **un bloque `tool_use` cuyo comando INVOCA el
  script** con **el `tool_result` de esa misma llamada cuya salida trae la linea de resumen**. Sin
  las dos mitades, y con el mismo id, el aviso sale. Falsificarlo deja de ser un descuido y pasa a
  ser escribir a mano un comando que finge ser el audit.
- **Invocar no es nombrar, y esto NO se decide con una expresion regular.** El comando se
  TOKENIZA y se pregunta cual es el fichero que el segmento ejecuta de verdad: ni `-c` ni `-m`
  ejecutan un fichero, `env`/`uv run`/`pipx run`/`VAR=valor` se atraviesan, y lo que no se puede
  tokenizar (comillas sin cerrar) falla cerrado. La primera version de este arreglo usaba una
  regex y **un adversario externo la rompio** con
  `python3 -c 'print("resumen: hecho=9")' checkpoint-audit.py`: el nombre aparecia detras de un
  lanzador de python sin ser el programa ejecutado, y el hook se callaba. La misma regex tampoco
  exigia frontera tras `.py`, asi que `checkpoint-audit.pyc` colaba. Con tokens, no cuentan ni
  esos dos ni `grep`/`cat`/`head`/`git show`/`echo` sobre el script, aunque su salida arrastre la
  linea de resumen.
- **Y no basta con que UN segmento invoque: el comando entero tiene que ser la corrida.** El
  adversario volvio con `true || python3 .../checkpoint-audit.py ; cat ficha-vieja.md` — un
  segmento parece invocar y otro trae la linea, y como el comando tiene una sola salida, la pareja
  dejaba de probar nada. Ahora cada segmento tiene que ser o la invocacion o un acompanante que no
  produce salida. Un `cat`, un `echo`, un `tee`, o un `false &&` que ni siquiera ejecuta lo que
  sigue, dejan el comando INCONCLUYENTE, y en la duda se avisa. En el mismo viaje se arreglo un
  rechazo injusto: `env -i python3 .../checkpoint-audit.py` si cuenta.
- **Y "acompanante mudo" se decide por lo que cada forma HACE, no por ser un builtin.** Tercera
  vuelta del mismo sitio: la primera lista de acompanantes eran builtins de shell, y un
  verificador independiente la rompio tres veces contra el hook de verdad. `set` a secas vuelca
  TODAS las variables, asi que `export FAKE='resumen: hecho=9'; set; python3 .../checkpoint-audit.py`
  imprimia la linea aunque el audit fallara; `source` y `.` ejecutan el contenido de un fichero
  cualquiera; y `exec` REEMPLAZA el proceso, asi que el `python3` que iba detras no llegaba a
  correr nunca. Los tres silenciaban el aviso. Ahora cada forma se admite por su semantica —
  `cd` con un argumento que no sea `-`, `export` solo con asignaciones, `unset`/`umask`, y los
  `VAR=valor` sueltos — y `exec` pasa a ser una envoltura, que es lo que si es cuando va DELANTE
  de la invocacion.
- **La clasificacion es estructural, no por `type` del registro** — y esto era la trampa. En el
  JSONL real de Claude Code un `tool_result` se graba DENTRO de un registro `type:"user"`, asi que
  "rechazar los mensajes de usuario" habria tirado el caso bueno junto con el malo. Lo que se mira
  es el tipo del BLOQUE dentro de `message.content`: `tool_use` solo lo emite el assistant,
  `tool_result` solo llega como resultado de una herramienta. Un prompt es `content` string o un
  bloque `text`, y un `attachment` no tiene `message`: ninguno de los dos entra.
- **Tres vias de apagado que quedan cerradas**: el bloque de auditoria pegado en un prompt; la
  cadena dentro de un fichero inyectado (recall, CLAUDE.md, una ficha); y el `cat`/`grep` de una
  ficha de sesion anterior. Tambien las medias pruebas: audit invocado cuya salida no trae el
  resumen, y linea de resumen con un id que no casa con ninguna invocacion.
- **Sigue sin bloquear.** Imprime y sale 0, y sigue callando cuando no hay transcript legible: un
  gate ahi dejaria el checkpoint a medias, con la memoria escrita y sin comitear.
- **Se acaba la ventana de lectura: el transcript se lee entero, o no se afirma nada.** La prueba
  son ahora DOS registros, asi que leer solo una cola no es que pueda tirarla: puede PARTIRLA y
  dejar media, y entonces el aviso salta despues de una corrida legitima — un aviso que salta
  cuando no toca se aprende a ignorar. La primera version de este arreglo subio la ventana de
  4 MB a 64 MB y declaro cerrado el defecto; **el adversario respondio que eso solo mueve la
  frontera de sitio**, y tenia razon. Ahora no hay ventana. Cuesta poco — medido, leer y
  prefiltrar 40 MB son 0,05 s contra un timeout de 10 s — porque el prefiltro descarta por
  substring antes de tocar el JSON. Por encima de un tope absurdo (256 MB) el hook **se calla**
  en vez de avisar sobre una lectura parcial: la misma doctrina que ya seguia sin transcript
  legible, en la duda silencio.
- **Coste medido, no supuesto.** El parseo linea a linea lleva un prefiltro por substring antes de
  tocar el JSON, asi que solo se parsea la linea que puede aportar una de las dos mitades.
- **`bin/test-checkpoint-audit-nudge.sh` reescrito**: 67 comprobaciones (antes 18), con las formas
  de registro copiadas de un JSONL real en vez de inventadas, y una variable `NUDGE=` para correr
  la misma bateria contra otra copia del script. Se comprobo asi que **28 de los casos fallan
  contra 2.29.0** y pasan con esta; no se afirma, se corre. Veinte de los veintiocho son comandos
  impostores. Aparte van doce casos que comprueban lo contrario — que las formas legitimas de
  invocar el audit (con `-u`, con `env -i`, con `VAR=valor` o un `unset` delante, detras de un
  `cd &&`, con `exec` delante, invocada directa) siguen callando el aviso.
- **La receta de reproduccion del propio test llevaba un pie de banco.** Correr la bateria con
  `NUDGE=` apuntando a una copia vieja SUELTA da un diferencial falso: el hook hace
  `source "$(dirname "$0")/resolve-project-dir.sh"`, la copia suelta falla ese source y sale en
  silencio ante cualquier entrada, asi que "todo falla" parece una senal y no lo es. Lo pisamos
  dos, quien escribio el test y quien lo reviso. La cabecera del fichero ahora lo dice.
- **Verificado ademas contra un transcript de verdad**, no solo contra ficheros de prueba, y sobre
  una INSTANTANEA para que sea repetible: cortando el JSONL de una sesion justo antes de la
  invocacion del audit, 2.29.0 se calla (el transcript ya llevaba la cadena por lecturas de
  ficheros) y esta version avisa; sobre el mismo JSONL completo, tras la corrida real, esta se
  calla. Las dos mitades se pueden volver a correr.
- **Invariante contra el defecto auto-infligido**, ahora medido sobre el texto y no solo por un
  caso: el aviso del hook no puede contener la linea de resumen. La version mas vieja del hook
  buscaba el NOMBRE del script, que su propio aviso incluye, y se desactivaba sola tras avisar una
  vez. Nombrar el script vuelve a ser seguro justo porque nombrar ya no cuenta como correr, y el
  aviso recupera el comando literal de Step 7a.

Sigue abierto y NO lo toca esta version: el mismo nudge no puede disparar en un proyecto cuyo
`memory/` este en `.gitignore`, porque entonces no hay commit de checkpoint donde engancharse.

## [2.29.0] - 2026-09-19
Origen: un caso real del 2026-09-19, en otro proyecto que usa el plugin a diario. Un pendiente
pedia "comprobar el 2026-09-20 que 7 code maps salieron del codigo actual"; a media sesion esa
comprobacion se adelanto y quedo hecha, y lo que faltaba era otra cosa mas chica. El texto del
pendiente habia quedado **falso** y no habia forma sancionada de corregirlo: el journal solo
aceptaba `add`/`resolve`/`expire`/`reopen`/`window`, ninguno cambia texto ni prioridad, y con
`journal_strict=1` el hook deniega el `Edit` a mano. La unica salida era
`resolve --estado superseded` + `add`, que **cambia el id** (es `sha1(texto+creado+origen)`): el
id viejo ya estaba escrito en el `## Como retomar` de una ficha anterior, en un recordatorio de
calendario del usuario y en un research, y las tres referencias quedaron apuntando a un pendiente
cerrado. La fila mensual, ademas, aparentaba dos trabajos donde solo habia uno con el alcance
ajustado. Mismo problema para subir una prioridad o anotar avance parcial sin cerrar nada.

- **`pendiente.update` (evento nuevo)**: `--id ID [--text T] [--prioridad P] [--text-prefix PRE]`.
  Corrige el texto y/o la prioridad de un pendiente **vivo** **conservando su id**. Reescribe la
  linea de Tier 2 conservando VERBATIM la cola de metadatos (`_origen:`/`_creado:`/`_id:`/
  `_revisar:` y cualquier clave que este compactador todavia no conozca), mueve la linea bajo el
  header correcto si cambia la prioridad, y actualiza las celdas Pendiente/Prioridad de la fila
  mensual por id. Exige `--text` y/o `--prioridad`.
- **La diferencia de diseno frente al fork del VPS, que es donde estaba el trabajo real**: alla la
  identidad es el numero del ledger, asi que un update no puede tocar el id ni queriendo. Aqui la
  identidad ES el hash del texto, asi que conservar el id deja la linea sin casar con su propio
  hash — y hay dos herramientas que miden esa discrepancia. `repair-dualwrite.ids_invented` solo
  avisa; **`--fix-ids --apply` RENOMBRA**, que habria deshecho el evento entero y roto las citas
  igual que `superseded` + `add`. La marca `_actualizado: FECHA_` que el compactador deja en la
  linea corregida es lo que las dos leen para saltarsela. La fecha sale del EVENTO y no de
  `date.today()`: si saliera de hoy, cada replay reescribiria la linea y el detector de deriva
  veria una escritura fuera del journal.
- **`pendiente.add` sobre una linea ya corregida ya no es una colision**: el replay del add
  original (dos sesiones emitiendo el mismo pendiente el mismo dia es el camino de deduplicacion
  documentado) traia el texto viejo, que tras un update ya no casa con la linea. Antes de este
  cambio eso habria ido a cuarentena, mandandole a una persona un trabajo que no existe. Ahora es
  un noop con aviso.
- **Cerrado y desconocido dejan de ser el mismo silencio**: `find_id_line` devuelve `None` por dos
  razones opuestas. Sobre un pendiente resuelto o caducado el update es un noop con aviso (para
  reabrir esta `pendiente.reopen`); sobre un id que no existe en ningun sitio, cuarentena
  `unknown-id`. Un id mal tecleado era, si no, una correccion que el agente cree hecha.
- **Guardian contra la actualizacion perdida**: `--text-prefix`, el mismo patron que ya usa
  `pendiente.resolve`. Si otra sesion cambio la linea entre la emision y el compactado, el evento
  va a cuarentena (`prefix-mismatch`) en vez de pisar su correccion. Aqui corren 5-10 sesiones a
  la vez, que es la carrera que el journal existe para quitar.
- **El emisor despoja los metadatos del `--text`**: pegar la linea entera copiada de
  `_pendientes.md` es el error natural, y sin despojar la linea acabaria con dos `_id:` y dejaria
  de resolverse. Se quitan y se avisa por stderr.
- **Arreglo lateral, no silencioso — las 7 expresiones que despojan metadatos ahora son la MISMA
  cadena**: `journal-emit`, `journal-compact`, `repair-dualwrite`, `enrich-memory`,
  `expire-pendientes`, `triage-scan` y `build-recall-index`. Dos de ellas ya habian divergido
  antes de este cambio (a `enrich-memory` y a `build-recall-index` les faltaba `revisar`, y
  `expire-pendientes` cerraba con `[^_]*_`, que parte el valor en cuanto un wikilink lleva un
  guion bajo). Es el defecto de 2.15.0 (learning 143) todavia abierto en otros ficheros;
  `_actualizado:` era la siguiente clave en tropezar con el. `bin/test-pendiente-update.sh` caso
  16 las compara **con un comando**, no con un comentario que afirme que son iguales (learning
  148).
- **`bin/test-pendiente-update.sh` (nuevo)**: 74 comprobaciones. Los tres primeros casos no
  prueban la edicion —que es la parte facil— sino que `ids_invented` siga en 0 y que
  `--fix-ids --apply` no deshaga el evento.

### Lo que seis rondas adversarias rompieron antes de cerrar, y como quedo

Seis veredictos, alternando dos backends (un proveedor externo y un subagente de otro modelo):
`break`, `break`, `hold`, `break`, `break`, `break`. Ocho defectos reales, todos en la parte que
este evento anade y ninguno en la edicion en si. Los casos 18-25 del test los fijan. Los ultimos,
que son los mas finos, estan al final.

Los cuatro primeros los encontro la primera ronda:

- **La marca era un instrumento falsificable.** `_actualizado:` es texto en un fichero que
  cualquiera puede escribir a mano. En la primera version bastaba para (a) sacar la linea del
  informe de `ids_invented` y (b) convertir una colision de id en un noop. O sea: escribirla a
  mano era la forma de volverse invisible a la deteccion de ids inventados, y de que un `add` con
  OTRO pendiente bajo el mismo id se descartara en silencio. Dos arreglos distintos, porque son
  dos problemas distintos: el informe ahora **clasifica en vez de callar** (`ids_actualizados=N`
  en la linea de resumen, con su propia NOTA nombrando los ids — un numero distinto de cero es
  normal si alguien corrigio pendientes, y es la pista a seguir si nadie lo hizo), y el noop de
  `pendiente.add` exige **ademas** que el evento sea coherente consigo mismo: que su id sea el
  hash de su propio texto+creado+origen, o sea, que de verdad sea el add con el que ese id nacio.
  Un evento forjado no pasa esa comprobacion por mucha marca que lleve la linea. Lo que la marca
  compra sigue siendo solo que `--fix-ids` no renombre: renombrar es el acto que hace dano.
- **"La fecha viene del evento" era falso en la frontera del compactador.** El emisor siempre la
  pone, pero `validate` no la exigia y `apply_update_index` caia en `date.today()`. Un evento sin
  fecha —de otro emisor, o escrito a mano— reescribia la linea otro dia en cada replay, y el
  detector de deriva lo veria como una escritura fuera del journal; una fecha imposible producia
  una marca que `ACTUALIZADO_RE` no reconoce y que el replay siguiente duplicaba. Ahora la fecha
  se exige y se comprueba que sea real (learning 106: el compactador es su propia frontera).
- **Sin fila mensual, Tier 2 se corregia y Tier 3 no, sin que el caso estuviera fijado.** El
  comportamiento es el mismo que ya tienen `resolve` y `expire` —se avisa y no se inventa la
  fila—, pero no habia prueba que lo sostuviera. Caso 21.
- **Carriers sin actualizar** (learning 149): `journal-guard.sh` y `bash-journal-nudge.sh`
  enumeraban `pendiente.add/resolve` al denegar una edicion a mano, o sea que el aviso que
  aparece justo cuando alguien intenta corregir una linea no mencionaba el evento que existe para
  eso. Y las copias ejecutables de este mismo repo (`.claude/commands/*.md`) se sincronizan desde
  el plugin INSTALADO, no desde el arbol: se refrescaron a mano. Caso 22.

Dos hipotesis mas se persiguieron y quedaron refutadas con evidencia: la unificacion de las 7
expresiones no cambia ningun id ya asignado (`enrich-memory` solo asigna ids a lineas que aun no
lo tienen), y el movimiento de seccion por cambio de prioridad no puede perder la linea (borrado
y reinsercion ocurren sobre la lista en memoria, con una sola `atomic_write`).

Y los dos ultimos, que son los que de verdad costaron:

- **Coherencia no es procedencia, y hay una colision de 40 bits al alcance de una tarde.** El
  guard que se acababa de poner (`add_es_su_propio_origen`: el id del evento tiene que ser el
  hash de su propio texto+creado+origen) lo rompio el adversario por fuerza bruta: construyo dos
  textos distintos que, con el mismo creado y el mismo origen, dan el mismo id de 10 hex, y la
  funcion dice `True` para los dos. O sea que un `add` que NO es el de nacimiento puede llegar al
  noop. Distinguirlos es **imposible**: el texto de nacimiento ya no existe en ningun sitio,
  precisamente porque el update lo reemplazo. Asi que lo que se cierra no es la ambiguedad, es la
  PERDIDA: el evento descartado se escribe entero —id, creado, origen, prioridad, texto— en
  `.journal/adds-descartados.log` antes de soltarlo. El caso comun (replay del add de nacimiento)
  sigue sin molestar a nadie; el caso raro deja el pendiente recuperable en vez de desaparecer.
  El limite queda escrito en el docstring de la funcion, no implicito. Caso 23.
- **"Byte-completo" no es "recuperable".** Esa misma prueba tenia un agujero que encontro la
  ronda siguiente: `validate` de `pendiente.add` comprueba que los campos esten, no los
  normaliza, asi que un evento escrito a mano llega al log con `\t` y `\n` crudos dentro del
  texto. El fichero quedaba byte-completo y aun asi irrecuperable — el tabulador corre el campo,
  el salto parte el registro en dos lineas fisicas, y el propio `grep` con el que el caso 23
  demuestra que se recupera devolvia **cero**. Un escapador unico (`campo_log`) deja `\t` y `\n`
  como dos caracteres literales, en una sola linea, sin perder el dato. Se aplico tambien a
  `anotar_nota_perdida`, que tenia el mismo formato y por tanto el mismo agujero desde antes de
  esta version — el adversario lo senalo como observacion fuera de alcance y se arreglo igual,
  porque es el mismo defecto (learning 143: al tocar un formato, enumera todo lo que lo escribe).
  Caso 24.
- **Escapar no es lo mismo que poder desescapar.** La primera version del escapador mandaba `\r`,
  `\n` y `\r\n` los tres al mismo `\n`: el registro quedaba en una linea y aun asi el original ya
  no se podia reconstruir. Ahora CR y LF se escapan por separado y los tres salen distintos
  (comprobado con 200.000 cadenas aleatorias sobre `{\, tab, CR, LF}`: inyectiva, y un
  desescapador la deshace exacta).
- **Y quedaba un segundo escritor de lineas sin escapar: `log()`.** Sus mensajes interpolan
  valores que vienen del EVENTO —el motivo de una cuarentena lleva la prioridad o el id tal como
  llegaron—, asi que un evento escrito a mano con un salto dentro partia el registro del `--log`
  igual que antes partia el de los campos. Ahora `log()` pasa por el mismo escapador. Ningun
  mensaje del fichero era multilinea a proposito, y los dos consumidores de su salida
  (`session-start.sh` y `recall.sh`) solo filtran lineas `HUMAN-EVENT:`, que salen por `print()`
  y no por `log()`. Caso 25.
- Docs actualizadas en los carriers de la regla: `/triage-3t` Step 4c, `/checkpoint-3t` Step 3a
  (clasificacion `corregido` nueva, con su fila de ejemplo y su comando), `/audit-3t` (la glosa de
  `ids_invented` tenia una causa sancionada nueva) y README (contaba "six event types" cuando ya
  eran nueve).

## [2.28.0] - 2026-09-19
Origen: el usuario reviso 107 JSONL de un proyecto que usa el plugin a diario. En **14 sesiones**
(2026-09-13..19) tuvo que preguntar *"falto algo de tu checkpoint?"* y en las **14** el agente
enumero omisiones reales que su propio cierre no mencionaba. Frecuencia medida sobre las 9
respuestas completas: **8 de 8** sesiones se saltaron la tabla de reconciliacion de Step 3a; 5
dejaron el plan enlazado sin `## Estado` o sin `plan.upsert`; 3 nunca reportaron el mismo
`header_issues=1`; 3 no mencionaron pendientes que vencian ESE dia; 3 dejaron el snippet sin los
pendientes recien creados. Un usuario normal no pregunta: lee el cierre y lo da por completo.

- **`bin/checkpoint-audit.py` (nuevo, Step 7a)**: audita el propio checkpoint y emite un estado por
  comprobacion — `HECHO` / `SALTADO` / `PARCIAL` / `POR-DISEÑO`. Solo lee (`memory/` + estado de
  git); no repara, no escribe, no emite eventos. Step 7 pega su salida **literal**. Junto a cada
  `SALTADO` con arreglo barato y determinista imprime el comando exacto que lo corrige, para que el
  agente lo ejecute en vez de devolverle el trabajo al usuario. 15 comprobaciones: secciones
  obligatorias de la ficha, conteo de 3a, pendientes vencidos, `## Estado` y fila del plan,
  dual-write de learnings y pendientes, snippet vs pendientes abiertos, recomendaciones de research,
  fila en `_session-index.md`, `- [x]` rezagadas, journal sin aplicar o en cuarentena, avisos de
  `repair-dualwrite` re-medidos en seco, y los dos `POR-DISEÑO` de git.
- **`POR-DISEÑO` es un estado de primera clase, no un detalle.** Medido en el mismo corpus: al
  preguntarle, el agente tambien confesaba como fallas cosas que el propio skill ORDENA (que el
  checkpoint no suba nada al remoto, que el hash del commit quede como referencia adelantada —
  Step 6c). Sin una referencia fija de que cuenta como omision, la confesion libre produce un muro
  de falsos positivos y el usuario se queda tan ciego como con el silencio.
- **Step 3a acotado (cambio de contrato).** Pedia clasificar *cada* pendiente abierto; con ~200
  abiertos no se cumplio ni una vez en las 8 sesiones medidas. El alcance obligatorio pasa a ser
  cerrado: los pendientes que la sesion toco + los que traen `_revisar:` vencida o de hoy. El resto
  se **cuenta** en una linea obligatoria (`RECONCILIACION: R de N revisados — N-R sin revisar,
  barrido en /triage-3t`), que el audit vuelve a medir por su cuenta como `PARCIAL`.
- **`bin/checkpoint-audit-nudge.sh` (nuevo, hook `PreToolUse` sobre Bash)**: Step 7a es prosa, y
  nada obligaba a ejecutarlo — dos verificadores independientes senalaron por separado que el unico
  consumidor de la auditoria era una instruccion en un fichero de texto, asi que un cierre que se la
  salta sale igual de limpio que uno que la corrio. El hook mira el commit del checkpoint, busca en
  el transcript de esa sesion si `checkpoint-audit.py` corrio, y avisa si no. **No bloquea**: un
  gate ahi dejaria el checkpoint a medias, con la memoria escrita y sin comitear, el estado mas
  fragil del flujo. Se calla si el audit ya corrio, si el commit no es el del checkpoint, o si no
  hay transcript legible (en la duda, silencio: un aviso que se repite sin motivo se aprende a
  ignorar). Es la regla 67 aplicada a este cierre — la superficie automatica es la unica que
  alcanza a cada instalacion. `bin/test-checkpoint-audit-nudge.sh`, 18 asertos, la mayoria de
  silencio.
- **Step 7b (nuevo, tres preguntas fijas)** para lo que ningun script puede ver: afirmaciones sin
  dueno ("manana a las 03:00 esto sale del codigo actual" y nadie queda de comprobarlo), avisos
  vistos y no reportados, y pasos recortados por tamano. Se responden las tres siempre, aunque sea
  "ninguno".
- **La linea `RECONCILIACION:` se escribe tambien en la ficha** (Step 3d), no solo en pantalla, y
  el audit comprueba que exista **y que sus numeros cuadren** con los que mide el. Sin eso, el
  contrato nuevo habria sido la unica afirmacion del cambio sin nada que la sostuviera.
- `bin/test-checkpoint-audit.sh` (nuevo, 77 asertos): una categoria por hueco medido, e incluye los
  casos `POR-DISEÑO` (ficha vieja cuya fila podo Step 5b; `Como retomar` colapsado por el caso 5 de
  Step 8 **solo cuando la sesion no deja pendientes propios abiertos**) porque un falso positivo ahi
  rompe el mecanismo entero, y un falso negativo lo convierte en el que tapa el hueco.
- **Dos defectos del propio script, encontrados corriendolo contra memoria real antes de publicar**:
  (1) el cierre `\b` del regex de ids no casa con `_id: p-xxxxxxxxxx_`, porque `_` es caracter de
  palabra — salian 24 de 190 pendientes abiertos y el conteo de 3a habria mentido por defecto;
  (2) partir las filas de tabla por `|` a secas rompe todo wikilink con alias (`[[plans/x\|T]]`),
  corriendo una posicion las columnas y dando falso negativo en el chequeo de `plan.upsert`.
- **Tres defectos mas, encontrados por el adversario externo (`codex`, GPT-5) antes de publicar**:
  (1) `snippet.sigue_abierto` daba `POR-DISEÑO` a cualquier bloque `Como retomar` sin fence, aunque
  la sesion dejara pendientes propios abiertos — el auditor bendecia el hueco y el arnes lo
  afirmaba; (2) un wikilink de research roto se saltaba en silencio y devolvia `HECHO`, cuando "no
  se pudo mirar" nunca es "no hay nada"; (3) la linea `RECONCILIACION:` era obligatoria por prosa y
  no la exigia nada.
- **El hueco decisivo, encontrado por un segundo adversario (subagente Sonnet 5) sobre el codigo ya
  corregido**: "revisado" se medía buscando el id del pendiente en TODO el texto de la ficha, o sea
  MENCION, no reconciliacion. Construyo una ficha que nombraba de paso un pendiente vencido hoy en
  `## Contexto`, con la frase "no se reviso su vencimiento", y el audit devolvia `HECHO` en 3a y en
  vencidos; anadiendo la linea `RECONCILIACION:` calculada del mismo proxy, el audit entero salia
  limpio. El instrumento blanqueaba como correcto el hueco exacto que existe para romper. Ahora
  solo cuenta un id que aparezca en `## Pendientes` o en `## Recordatorios de calendario`, y la
  linea `RECONCILIACION:` solo vale DENTRO de `## Pendientes`.
- **Tres falsos positivos mas, corregidos.** `snippet.sigue_abierto` ignoraba tres reglas del propio
  Step 8: se excluyen de `Sigue abierto` los pendientes con `_revisar` futuro (ya salen completos en
  `## Recordatorios de calendario`), hay un tope de 3 con `+N mas`, y el bloque puede estar
  colapsado. Lo reporto una sesion par sobre un caso real y se verifico contra el template antes de
  aceptarlo. Ademas, una ficha anterior a 2.28.0 no puede llevar una linea que no existia: eso es
  `POR-DISENO`, no `SALTADO`.
- **Alcance honesto de la medicion.** Correr el audit sobre fichas ya cerradas ilustra el formato,
  no prueba redescubrimiento retroactivo: la mayoria de las comprobaciones leen estado GLOBAL de
  hoy (vencidos, avisos de `repair-dualwrite`, fila del plan) y el estado de hoy no prueba el de
  entonces. Y **nada fuerza mecanicamente a correr Step 7a**: el unico consumidor de la salida es la
  prosa del template. Lo que sostiene el cambio es acotado — cuando el checkpoint corre su Step 7a,
  las omisiones salen sin que el usuario pregunte.

## [2.27.0] - 2026-09-17
Origen: al cerrar la sesión de 2.26.0, el usuario señaló que `research/openwolf-vs-3tier.md`
generó 4 recomendaciones priorizadas, se implementó 1, y las otras 3 no tenían ningún rastro
mecánico — ni en el índice, ni en "Como retomar". Se pierden a menos que alguien recuerde abrir
ese archivo concreto.

- **Sección `## Recomendaciones` en research** (checklist `- [ ]`/`- [x] — implementada/
  declinado`, Tier-3 directo, sin tocar el esquema del journal ni `_research-index.md`) para
  research que producen varias recomendaciones candidatas.
- `bin/check-active-research.py` (nuevo, Step 3-pre, mirror de `check-active-plans.py`): avisa en
  cada checkpoint si algún research tiene recomendaciones sin marcar, antes de escribir
  "## Research: Ninguno".
- `bin/print-research-recomendaciones.py` (nuevo, Step 8d, mirror de `print-como-retomar.py`):
  arma, para los research que el session log enlaza, el prompt exacto para retomar lo que quedó
  sin resolver — bloque aparte de "Como retomar", nunca dentro (el colapso del caso 5 sobre el
  trabajo de HOY no implica que no haya recomendaciones de una sesión anterior sin resolver).
- Investigación previa al diseño: se verificó que el mecanismo padre/hijo/hermano de PLANES
  (`--parent` + `## Sub-planes` + detección de ciclos) nunca se usó en un plan real de este repo
  (cero filas, cero secciones). Se replicó en su lugar el patrón simple que sí sobrevivió al uso
  real (v2.13.0): un puntero directo, sin tabla recíproca ni detección de ciclos.
- **Corrección de `/goalspec:adversary` (codex) antes de publicar**: `print-research-
  recomendaciones.py` trataba un wikilink de research ROTO (typo, archivo movido o borrado) igual
  que uno legítimamente inline — silencio total, exactamente la pérdida que este mecanismo existe
  para evitar. Ahora avisa por stderr sin ensuciar el bloque que sí se pega. Ronda delta-scoped
  final: `hold`.
- `memory/research/openwolf-vs-3tier.md` retrofit con su `## Recomendaciones` real.
- `memory/learnings/3tier-memory-system.md` regla 223.

## [2.26.0] - 2026-09-17
Origen: auditoría comparativa contra `cytostack/openwolf` (`memory/research/openwolf-vs-3tier.md`,
vía `/goalspec:interview`). `recall.sh` solo reinyecta memoria cuando el prompt del usuario tiene
match léxico con una regla; una sesión larga de puras tool calls sin prompts nuevos relevantes
nunca vuelve a ver una regla crítica del proyecto (ej. "version bump obligatorio antes de push").

- **Reinyección periódica de reglas críticas cada N tool calls, independiente de relevancia
  léxica.** Dos hooks nuevos, con una sola responsabilidad cada uno — el mismo patrón que ya usa
  `bash-journal-nudge.sh`/`journal-drift-nudge.sh`, porque un `PostToolUse` que imprime texto
  plano NO llega al agente (medido en este repo, confirmado de nuevo hoy contra la documentación
  oficial vigente):
  - `bin/rule-reinject-count.sh` (`PostToolUse`, matcher vacío) cuenta tool calls por sesión, en
    silencio, en un archivo de estado fuera de `memory/`.
  - `bin/rule-reinject-nudge.sh` (`UserPromptSubmit`) entrega, cuando el contador cruza un
    múltiplo de `THREET_RULE_REINJECT_INTERVAL` (default 25, `0` desactiva), una ventana rotativa
    de `THREET_RULE_REINJECT_COUNT` (default 6) líneas del Quick Reference de `_learnings.md`,
    avanzando el puntero en cada entrega para cubrir toda la lista con el tiempo.
  - `bin/test-rule-reinject.sh`: 23 checks, incluyendo aislamiento entre sesiones concurrentes y
    el caso de varios intervalos acumulados antes de un solo prompt.
- **Corrección encontrada por `/goalspec:adversary` (codex, backend externo) antes de publicar**:
  el diseño inicial saltaba el puntero de rotación directo al conteo actual en vez de avanzar de a
  uno, lo que se comía una ventana de reglas para siempre cuando se acumulaba más de un cruce de
  intervalo entre dos prompts. Corregido y cubierto con un test de regresión específico. Ronda
  delta-scoped final: `hold` con evidencia en los 4 puntos revisados.
- `memory/learnings/3tier-memory-system.md` regla 222 documenta la lección de fondo (dos hooks,
  nunca uno, para cualquier aviso que necesite llegar al agente durante tool calls).
- Pendiente abierto (`_revisar: 2026-09-21`): confirmar en el JSONL real de una sesión de
  un proyecto del usuario (tras su auto-update) que el `additionalContext` de este mecanismo efectivamente
  llega — el test lo prueba a nivel de script, no hay verificación empírica en una sesión viva
  todavía.

## [2.25.9] - 2026-09-17
Reportado por el usuario (vía `/goalspec:interview`, sobre un caso real en un proyecto del usuario,
sesión `memory/sessions/2026-09-17-remedicion-goalspec-precondicion-no-cumplida.md`): la sesión no
dejó nada accionable hoy (los dos pendientes quedaron con `_revisar` futuro, 2026-09-24, y ya
tenían su propio `## Recordatorios de calendario` con título y descripción — eso funciona bien
desde 2.25.7). Pero el bloque `## Como retomar` — el que un humano copia y pega para arrancar una
sesión nueva de inmediato — se generó completo (las 6 líneas de ceremonia) en vez de colapsar a
una línea, porque `Sigue abierto` tenía pendientes Alta del backlog general sin relación con el
trabajo del día. Con 89 pendientes abiertos y 5 en Alta, siempre hay alguno que califica — la
excepción de Step 8 ("si hay un Alta que agregar, bloque completo aunque aplique el caso 5")
volvía inalcanzable el colapso en la práctica.

- **Step 8 (`checkpoint-3t.md`): el caso 5 (nada que retomar) colapsa a una línea sin excepción.**
  Un pendiente Alta cross-sesión ya no fuerza el bloque completo — ese backlog lo reporta el hook
  de inicio de sesión, no hace falta repetirlo en un snippet pensado para "corre esto ahora
  mismo". La regla de agregar Alta cross-sesión a `Sigue abierto` sigue vigente, pero solo aplica
  cuando el bloque completo se genera por otro motivo (el caso 5 no aplicó).
- `bin/print-como-retomar.py`: comentario actualizado para reflejar la regla nueva (el script en
  sí no cambió — ya era mecánico: imprime línea única o bloque fenced según lo que Step 8a haya
  escrito).

## [2.25.8] - 2026-09-16
Reportado por el usuario (vía `/goalspec:interview`, sobre un caso real en un proyecto del usuario,
commit `1d04248`): `p-fd5c8cccb7` ("revisar el log del cron por PUSH FAILED", prioridad Alta, sin
`_revisar`) ganó `<next-step>` por prioridad pura el mismo día que el cron que monitorea se
implementó, sin actividad de push acumulada todavía. El fix de 2.25.7 solo excluye `_revisar`
futuro explícito; un pendiente "esperar y luego revisar" sin ese campo no caía en ninguna exclusión
y competía por prioridad como cualquier otro — y siguió reapareciendo dateless en `Sigue abierto`
de una sesión posterior (`2026-09-16-verificar-backfill-tier3-no-aplicado`).

- **Step 3b (creación) exige un intervalo concreto para un pendiente "esperar y luego revisar"**:
  el texto ya no puede quedar en prosa abierta ("revisar periódicamente", "confirmar en unos
  días"). Dos reglas fijas, sin criterio intermedio: (1) si el usuario o la sesión ya dijeron UN
  SOLO número POSITIVO de horas, días naturales o semanas, o una fecha futura inequívoca, sin
  condición ni unidad dependiente de un calendario que este proyecto no define (p.ej. "días
  hábiles") — conviértelo a fecha (igual que "T+7"; horas redondean hacia arriba); (2) cualquier
  otra forma (varios números, condición, rango, cero, fecha vencida, día de semana sin ancla,
  "días hábiles") — 5 días literal, sin "razonar" un intervalo distinto. Varias rondas de
  `/goalspec:adversary` (GPT-5, 2026-09-16) fueron cerrando cada hueco de determinismo uno por
  uno — ver `plugins/3-tier-memory/templates/checkpoint-3t.md` (Step 3b, y su propio historial de
  commits del mismo día) para el detalle completo; esta entrada resume el resultado, no cada
  ronda. No aplica a un pendiente bloqueado por una condición o decisión ajena, solo al que
  depende de que pase tiempo o actividad. Verificado a mano contra el caso real: `p-fd5c8cccb7` no
  traía número en su texto → regla 2 → 5 días → `2026-09-21`, la misma fecha que el usuario ya
  había elegido a mano. Como el resto de las reglas de prosa de este Step, no tiene prueba
  automatizada — se verifica contra un caso real, mismo patrón que 2.25.7.

Primer intento de esta sesión agregaba ademas una "red de seguridad" en Step 8 para un pendiente
viejo que se coló sin `_revisar` — verificación adversarial (`/goalspec:adversary`, GPT-5) la
rompió: gateaba por `_creado != hoy` pero seguía exigiendo el mismo juicio semántico ("es de este
tipo?") que la regla 216 de `learnings/3tier-memory-system.md` ya prohíbe para Step 8. Se retiró;
un pendiente viejo sin fecha se resuelve por triage manual (`/triage-3t`), no por inferencia de
Step 8.

## [2.25.7] - 2026-09-16
Reportado por el usuario (vía `/goalspec:interview`, sobre un caso real en otro proyecto:
`<proyecto>/memory/sessions/2026-09-08-snapshots-n8n-digitalocean.md`): el `<next-step>` del
snippet `## Como retomar` eligió `confirmar el 2026-09-16 que...` — idéntico al recordatorio de
calendario que el mismo Step 8c ya generaba para esa misma fecha en la misma sesión, y `Sigue
abierto` repetía el pendiente del recordatorio del 09-20. El bloque completo terminaba siendo una
réplica del bloque de calendario sin aportar nada nuevo: un usuario despistado podía copiarlo y
arrancar una sesión sin nada que hacer hoy.

- **La escalera de `<next-step>` (casos 2-3) descarta candidatos con `_revisar` futuro**: un
  pendiente cuyo único dato accionable es una fecha posterior a hoy (el mismo campo que Step 8c ya
  lee para el recordatorio de calendario) no es elegible como próximo paso — cae al siguiente
  candidato o caso, igual que cuando un caso simplemente no aplica. Un `_revisar` ya vencido no se
  excluye.
- **Caso 5 (`ninguno`) gana una variante**: aplica también cuando el único candidato disponible en
  2/3 quedó excluido por la regla anterior y no hay otro sin fecha que lo reemplace — con el motivo
  apuntando al bloque de calendario en vez de inventar uno genérico.
- **`Sigue abierto` excluye los mismos pendientes con `_revisar` futuro** (de esta sesión y de la
  lista Alta cross-sesión) para no repetir la misma fecha dos veces en el mismo snippet. Los
  pendientes sin `_revisar` (backlog real, sin fecha) se quedan aunque estén relacionados con uno
  que sí la tiene.

Sin cambios en `bin/print-como-retomar.py`: ya sabía imprimir la forma de una línea cuando el caso 5
aplica — solo cambió cuándo se dispara. `templates/backfill-3t.md` queda fuera de alcance, decide a
propósito no escribir `## Como retomar`.

## [2.25.6] - 2026-09-15
Reportado por el usuario (vía `/goalspec:interview`, sobre un caso real en otro proyecto que usa
este plugin): el snippet `## Como retomar` cerró una sesión con `ninguno`, aunque esa misma sesión
había registrado un pendiente Alta prioridad en su propia sección `## Pendientes`. Verificado con
la sesión siguiente: tampoco lo mencionó, porque el campo `Sigue abierto` solo miraba los
pendientes de la sesión misma. Dos huecos distintos en el Step 8 de `checkpoint-3t.md`, confirmados
los dos con transcripts reales:

- **Caso "ninguno" (caso 5) gana una guarda**: antes de declararlo, releer la sección
  `## Pendientes` que el mismo Step ya escribió (3a/3b) — si queda un `- [ ]` sin marcar, no aplica
  este caso, aplica el 2 o el 3. Cierra el atajo que se saltó el caso 2 directo al 5 con el
  pendiente nuevo a la vista.
- **`Sigue abierto` gana alcance cross-sesión**: además de los pendientes de la sesión, ahora
  incluye cualquier pendiente ABIERTO de prioridad Alta en `_pendientes.md` que no sea ya el
  `<next-step>` — sin importar el tema del día. Va en `Sigue abierto`, nunca reemplaza
  `<next-step>`: un pendiente Alta ajeno al trabajo de hoy no es un paso accionable de esa sesión
  (misma razón por la que el Step 8 ya prohíbe un `<next-step>` tipo "revisar si X respondió"). El
  bloque completo ahora se genera aunque `<next-step>` caiga en `ninguno`, si hay un Alta que
  mostrar en `Sigue abierto`. Con más de 3 candidatos (tope existente), el orden es explícito:
  primero los de esta sesión, luego los Alta cross-sesión por `_creado` más reciente primero — no
  el más antiguo, para que un backlog viejo no entierre el hallazgo que acaba de salir.
  **Desempate cuando `_creado` coincide** (el campo no lleva hora — verificado: los 6 Alta de
  este mismo repo comparten fecha): orden de las filas bajo `## Alta prioridad`, de arriba hacia
  abajo — el compactador siempre inserta lo nuevo justo debajo del header, así que dentro del
  mismo día la fila de más arriba es la más reciente de las que empatan. Hallazgo de dos
  adversarios independientes (subagente interno + backend externo codex/GPT-5) sobre la primera
  versión de esta regla, que dejaba el empate sin resolver.
- Fijada una inconsistencia de numeración preexistente en el archivo (varias referencias cruzadas
  llamaban "caso 4" al caso `ninguno`, que la lista real define como caso 5).
- **`print-como-retomar.py` (nuevo)**: Step 8b (imprimir el snippet en la terminal) dejó de pedir
  "redacta el mismo bloque otra vez" y pasó a "corre este script y pega su salida". Motivo, medido
  en vivo en este mismo repo mientras se verificaba el fix de arriba: el agente que acababa de
  escribir el bloque en 8a, en el turno siguiente, lo sustituyó por su propio resumen en prosa —
  con la instrucción "imprime lo mismo que en 8a" presente y leída segundos antes. Dos redacciones
  independientes del mismo contenido eran dos oportunidades de divergir o de saltarse una; el
  script elimina la segunda redacción en vez de intentar compararlas después (un comparador a
  mano es un proxy, no el instrumento). **Límite honesto, documentado en el propio Step 8b**:
  esto elimina la sustitución (redactar un bloque distinto), no la omisión (no correr el script
  y devolver un resumen igual) — hallazgo del adversario externo sobre el primer commit, que
  sobreclamaba "no se puede saltar" sin esa distinción.
- **`print-como-retomar.py` arreglado** (adversario externo, reproducido contra un archivo real
  de este repo): la forma de una línea del caso 5 (`Ninguno — ...`), cuando el markdown de origen
  la envolvía en varios renglones físicos, salía partida en dos líneas en la terminal en vez de
  colapsada a una. `test-print-como-retomar.sh` (nuevo, 6 casos) — el script no tenía cobertura
  automática y por eso el bug pasó sin que nada lo cachara.
- `checkpoint-3t.md` (template + comando local, sincronizados).

## [2.25.5] - 2026-09-15
`p-baa546ddac` (Fase 2 de `plan-hallazgos-piloto-2.25.0`): `_plans-index.md` no tenía un reparador
equivalente a `repair-dualwrite.py`/`normalize-pendientes.py` (que solo cubren `_pendientes.md`).
Medido en producción (un proyecto del usuario): una cabecera vieja de 4 columnas (`Fecha|Plan|Status|Resumen`,
formato pre-journal) convivía con filas nuevas de 6 (`Plan|Status|Fecha|Sesion|Pendientes|
Learnings`) que `apply_plan_upsert` escribe desde v2.12.0 sin mirar la cabecera existente — un
humano leyendo la tabla malinterpretaba las columnas de cualquier fila nueva, y `apply_plan_upsert`
ya documentaba el riesgo de duplicar una fila legacy invisible para `find_plan_rows`. `/migrate`
tampoco lo resolvía: solo convierte filas al absorber auto-memoria por primera vez.

- `repair-plans-index.py` (nuevo): en la tabla de `## Plans`, migra una fila legacy de 4 columnas
  (ancla por forma: fecha en la celda 0, mismo criterio que `align_row`/`row_cells` en
  journal-compact.py/repair-dualwrite.py — nunca adivina) a la forma canónica de 6, anexando
  `Resumen` a `Status` (sin columna propia en el esquema nuevo; decisión confirmada con el usuario).
  Re-cabecea a la forma canónica SOLO cuando la cabecera de hoy es exactamente la legacy
  reconocida. Una fila de ancho ambiguo, o una migración que duplicaría el título de una fila
  canónica ya existente, se reporta y no se toca. Idempotente, dry-run por defecto.
- `checkpoint-3t.md` (template + comando local, sincronizados): Step 3-pre corre el reparador
  nuevo con `--apply`, antes de `check-active-plans.py` — una tabla con el formato viejo hace que
  ese lector también interprete mal las columnas.
- `test-repair-plans-index.sh` (nuevo): 9 casos, incluidas las dos direcciones de cabecera mixta
  medidas en producción, una fila de ancho ambiguo, un `\|` dentro de una celda, una posible
  duplicación de título, y que solo se toca la tabla de `## Plans`.

## [2.25.4] - 2026-09-15
`p-9c035cd2db`: cerrar un pendiente en `/checkpoint-3t` nunca verificaba si su sesión de origen
trazaba a un plan activo — un hallazgo nacido auditando la fase de un plan podía cerrarse suelto,
sin conectarlo, aunque ese plan dijera explícitamente "agrega hallazgos nuevos aquí en vez de
dejarlos sueltos" (incidente real: pasó exactamente eso con `p-d72c123065` y
`plan-hallazgos-piloto-2.25.0` el día anterior — el agente corrió `/checkpoint-3t` completo, con
esa instrucción delante, y aun así escribió "## Plans: Ninguno").

- `check-active-plans.py` (nuevo): lee `_plans-index.md`, lista los planes `active`/`draft`/
  `testing` (incluida la forma "active (fase de plan-X)"), corre en checkpoint-3t Step 3-pre —
  siempre que existan, ANTES de que el agente reconcilie pendientes o conteste "## Plans". No
  intenta adivinar la conexión (seguir cadenas de wikilinks sesión→sesión→plan es frágil); solo
  se asegura de que el agente no pueda decir que nunca los vio.
- `checkpoint-3t.md` (template + comando local): Step 3-pre llama al script nuevo; Step 5 gana un
  cuarto "plan signal" explícito — un pendiente resuelto en Step 3a que traza a un plan activo
  cuenta como señal, aunque la sesión no haya planeado nada nuevo.
- `test-check-active-plans.sh` (nuevo): 6 casos, incluido que un `\|` dentro de una celda no
  desalinea la tabla y que el título de un wikilink-alias se imprime limpio, no la ruta cruda.

## [2.25.3] - 2026-09-14
`p-d72c123065`: el auto-update de `session-start.sh` (instalado vs local) nunca comparaba contra
el árbol de trabajo del propio repo del plugin — solo contra `$CLAUDE_PLUGIN_ROOT/templates`, el
plugin INSTALADO. En el repo del propio 3-tier-memory eso es un punto ciego real: si hay commits
sin pushear o sin `git pull`, el comando local puede quedar N versiones atrás del árbol sin que
nada avise (medido: `/checkpoint-3t` corrió sincronizado a 2.24.7 mientras el repo ya iba en
2.25.1, por 6 commits sin pushear).

- `session-start.sh`: nuevo bloque, después del auto-update existente, que detecta "este proyecto
  ES el repo del propio plugin" y compara cada comando final en `.claude/commands/` contra la
  plantilla del árbol de trabajo — avisando por los dos canales (agente y persona) si difieren.
  La detección exige DOS marcadores, no solo uno: `plugins/3-tier-memory/templates/` dentro de
  `$CLAUDE_PROJECT_DIR` Y un `plugins/3-tier-memory/.claude-plugin/plugin.json` que declare
  `"name": "3-tier-memory"` — un adversario externo (GPT-5, verificación independiente antes del
  push) encontró que la sola carpeta no prueba identidad de repo; el manifiesto sí.
- `test-self-repo-command-sync.sh` (nuevo): 6 casos — sin ninguno de los dos marcadores no
  dispara; con los dos, un comando desincronizado avisa nombrándolo; con el mismo contenido no hay
  falso positivo; un comando recién instalado desde un plugin desactualizado también avisa (el
  caso real del incidente); y con solo la carpeta (sin manifiesto, o con uno de otro nombre) no
  dispara — el caso exacto que el adversario reprodujo.

## [2.25.2] - 2026-09-14
`p-d05b70d364`: el `systemMessage` de `session-start.sh` (desde 2.17.0) ya avisaba a la persona en
cada sesión con el total de pendientes y los 3 más viejos — pero sin distinguir prioridad, un Alta
reciente-pero-estancado podía quedar tapado por uno Baja más viejo en ese listado.

- El aviso a la persona ahora agrega (no reemplaza) un rótulo propio para los pendientes ALTA que
  llevan más de `ALTA_STALE_DAYS` (7 días — umbral propio, más corto que `STALE_DAYS`=30: un
  adversario midió contra el caso real que motivó el pendiente y con 30 días no habría avisado
  hasta un mes después) sin cerrar. El listado genérico de "más antiguos" (cualquier prioridad,
  incluida sección sin clasificar) se sigue mostrando siempre — una versión intermedia lo
  reemplazaba con `elif` cuando había un Alta viejo, y eso escondía pendientes de cientos de días
  de otras prioridades; un segundo adversario (subagente, modelo distinto) lo encontró y se
  corrigió antes de cerrar.
- `test-session-start-json.sh`: caso 2 actualizado (ambas secciones aparecen, aditivo); caso 2b
  con fecha calculada en el momento de correr el test, no un literal fijo (el literal anterior se
  habría vuelto stale por su cuenta el 2026-10-11 — reproducido por el mismo adversario); caso 2c
  nuevo cubre que un pendiente sin clasificar no desaparece cuando hay un Alta viejo.

## [2.25.1] - 2026-09-14
2.25.0 resolvía un nivel de jerarquía entre planes (un padre con hijos sueltos), pero se quedaba
callado sobre el caso real que la motivó: una sombrilla de varios niveles (el port al VPS, con
bloques que a su vez abren su propio trabajo) donde cerrar una rama no dice nada de las demás.

- **Anidamiento explícito**: `--parent` ya era recursivo por construcción; ahora el template lo
  dice — un plan puede ser hijo de uno y padre de otros a la vez, con su propio `## Estado` y su
  propia `## Sub-planes`.
- **Subir en el árbol al cerrar un hijo**: al marcar un hijo `completed`/`abandoned`/`superseded`,
  revisar el `## Estado` del padre — si queda otro hijo abierto, ese es el siguiente `<next-step>`
  de la sombrilla entera; si no queda ninguno, el padre se evalúa para cerrar y la subida se repite
  un nivel más arriba, hasta la raíz.
- **Guard de ciclos, en código, no solo en prosa** (`journal-compact.py`): `plan.upsert --parent`
  se rechaza (`Quarantine`, `parent-cycle:`) si crearía un ciclo — que `X` sea padre de `Y` cuando
  `Y` ya es ancestro de `X`. `journal-emit.py` solo rechazaba `parent == slug`; la cadena
  transitiva se lee de las anotaciones `(fase de plan-…)` ya escritas en `_plans-index.md`.
  Encontrado por un adversario externo (`codex exec`) al revisar el delta: la instrucción de
  "subir hasta la raíz" no tenía freno si el grafo no era un árbol.
- **La anotación de padre se preserva al cerrar un hijo, aunque el evento no traiga `--parent`**
  (`journal-compact.py`): el guard de ciclos recién agregado dependía por completo de esa
  anotación, y `--status completed` sola (justo lo que Step 5 manda al cerrar un hijo) la
  borraba — dejando ciego al propio guard un evento después. Encontrado por un segundo adversario
  (subagente en Opus, contexto fresco) con repro de tres niveles: cerrar el eslabón intermedio de
  una cadena y reintentar el mismo ciclo pasaba sin cuarentena.
- **Desempate determinista**: si hay más de un hijo abierto, el orden es el de las filas de
  `## Sub-planes` (la de más arriba sigue); si el padre no las ordenó a propósito, decirlo en vez
  de elegir en silencio.
- **`## Sub-planes` (Tier 3, a mano) se cruza contra `_plans-index.md`** antes de decidir "no
  queda ningún hijo abierto" — la tabla puede quedar incompleta si un hijo nació en una sesión que
  nunca tocó al padre; el índice, mantenido por el compactor, no tiene ese problema.
- Condición de parada explícita al subir: un padre sin `## Estado` (uno viejo, sin retro-adaptar)
  detiene la subida y cae al fallback de pendiente suelto, en vez de seguir subiendo a ciegas.
- El breadcrumb "hijo de \<padre\>" vive en una sola regla (`<contexto-1-linea>`), no en dos que se
  contradecían sobre si era una línea nueva o una extensión de `Retomamos:`.
- **Un plan `--inline` no puede tener `--parent`**, en el mismo evento ni en uno posterior
  (`journal-emit.py` rechaza el primer caso; `journal-compact.py` el segundo, comparando contra la
  fila real). Un `--inline` no lleva wikilink en `_plans-index.md`, así que nunca se vuelve llave
  de `build_parent_map` — si se le permitía `--parent`, su lugar en la cadena quedaba invisible
  para el guard de ciclos, dejando pasar sin cuarentena un ciclo que pasara por ese eslabón.
  Segundo hallazgo del mismo adversario (Opus, misma ronda), tras confirmar que el primer fix
  (preservar la anotación al cerrar) sí funcionaba contra su propio repro.
- **`--parent` valida que el plan destino EXISTA** (con su propio wikilink, en cualquier tabla del
  archivo) antes de aceptarlo — antes escribía la anotación apuntando a un slug inventado sin
  avisar, y el roll-up de Step 5 nunca podría abrir ese padre. La búsqueda es deliberadamente
  ancha (no exige que la tabla contenedora declare el mismo ancho de columnas que la fila): un
  `_plans-index.md` de formato mixto — cabecera vieja de 4 columnas con filas nuevas de 6, el
  caso real medido en producción — no debe dar un falso "no existe" sobre un padre que sí está ahí.
- **Una fila con anotación de padre pero sin wikilink reconocible (formato viejo, o tocada a mano
  fuera del journal) bloquea CUALQUIER `--parent` nuevo en ese índice**, no solo el que la
  involucra — es la misma clase de agujero que `--inline`+`--parent` (invisible para
  `build_parent_map`), pero de datos preexistentes en vez de un evento de hoy. Mecaniza, para
  cualquier proyecto, la misma cautela que ya pedía en prosa un pendiente existente sobre un
  índice de columnas mixtas.
- **Causa raíz de las rondas 2-4, cerrada de una vez: el código tenía TRES definiciones distintas
  de "la fila de este plan"** (la que resolvía qué fila actualizar, la que decidía si un padre
  existía, la que construía el mapa para el guard de ciclos), y podían discrepar entre sí. Un
  evento que no encontraba la fila de un plan en un índice de formato mixto insertaba una fila
  duplicada en vez de actualizar la existente; el mapa de ciclos se quedaba con la versión que
  fuera última en el archivo (sin desempate), que podía ser la obsoleta — permitiendo escribir un
  ciclo real (`A → B → A`) sin cuarentena. Unificadas en `find_plan_rows`, usada por las tres
  operaciones. Quinto hallazgo del mismo adversario externo, pedido explícito de buscar una
  "quinta clase" tras cerrar las cuatro anteriores — encontró una de verdad, con repro end-to-end.
  Ahora también: escribir sobre un plan sabiendo que tiene más de una fila en el índice se
  rechaza, igual que una fila huérfana.
- Documentado el límite real: en un índice con tablas de formato legacy (columnas en otro orden),
  `--parent` puede rechazar operaciones sobre planes que sí existen — deliberado, misma cautela
  que el pendiente ya abierto sobre unificar ese índice, ahora mecánica en vez de en prosa.
- Tercer y cuarto hallazgo del mismo adversario externo (codex/GPT-5) que encontró la falta de
  guard de ciclos en la primera ronda — pedido explícito: buscar una "cuarta clase" de evasión
  después de que las dos primeras (borrado al cerrar, filas inline) ya estaban corregidas.
- Suite `test-plan-parent.sh` +10 casos (ciclo transitivo, preservación al cerrar, guard tras
  cierre, rechazo de `--inline`+`--parent` en el mismo evento y en uno posterior, padre
  inexistente, padre real hallado pese a header desajustado, fila huérfana bloqueando, re-emparentar
  sin duplicar, ciclo sobre tabla legacy bloqueado, fila duplicada preexistente bloqueando).

## [2.25.0] - 2026-09-14
El snippet de continuidad (`/checkpoint-3t` Step 8) no veia el big picture en tareas con fases
que cruzan muchas sesiones: aun cuando ya nombraba el archivo del plan activo, `Proximo paso`
seguia sin leer ningun estado — caia al fallback generico de `_pendientes.md`, y el usuario
terminaba pidiendo a mano "dame el prompt completo para retomar" ademas de correr el checkpoint.
Medido en al menos 8 esfuerzos multi-sesion distintos.

- **Bloque `## Estado` en los planes** (Step 5): fase actual, proxima accion, bloqueado por,
  actualizado — se reescribe en cada checkpoint que toque el plan, en vez de acumularse como el
  resto de la narrativa.
- **Step 8, nuevo caso 1 de la escalera de `<next-step>`**: si la sesion toco un plan activo con
  `## Estado`, el proximo paso sale de ahi (fase + accion concreta), antes que cualquier pendiente
  suelto — un pendiente suelto de un plan de fases suele ser un paso de la fase, no la fase entera.
  La primera linea del snippet (`Retomamos:`) tambien nombra el plan y la fase en ese caso, no la
  sesion de hoy — legible sin abrir el resto del snippet, mismo principio que el `Titulo:` de los
  recordatorios de calendario (Step 8c).
- **Jerarquia padre/hijo entre planes**: `plan.upsert` gana `--parent <slug>`; el compactor anota
  la celda Status del hijo (`<status> (fase de plan-<parent>)`) sin ampliar la tabla de
  `_plans-index.md`. `superseded` se suma a `completed`/`abandoned` para la poda de planes cerrados.
- Suite nueva `test-plan-parent.sh`.

## [2.24.10] - 2026-09-14
El snippet de continuidad de `/checkpoint-3t` (Step 8) omite el bloque ENTERO cuando el caso 4
de `<next-step>` (2.24.9) aplica, en vez de imprimir un bloque completo diciendo "ninguno" en
cada campo. Mismo principio que ya regia los recordatorios de calendario (Step 8c): una seccion
condicional que no aplica se omite entera, no se rellena con placeholders. El usuario lo senalo
sobre un caso real de la propia sesion anterior (2.24.9): `Retomamos: ninguno` / `Proximo paso:
ninguno` / `Antes de actuar...` para una sesion sin nada que retomar era la misma ceremonia
vacia que el bloque de calendario ya existia para evitar.

En su lugar: una sola linea (`## Como retomar` -> `Ninguno — <por que>` en el session file;
`Como retomar: ninguno — <por que>` en el reporte de terminal, sin el bloque de separadores).

## [2.24.9] - 2026-09-14
Tres ajustes al snippet de continuidad de `/checkpoint-3t` (Step 8), a partir de un caso real: el
propio snippet de la sesion 2.24.8 tenia 5 lineas pegadas sin separacion y un `Proximo paso`
inventado ("revisar si X respondio") en vez de admitir que la sesion no dejaba nada que retomar.

- Linea en blanco entre cada campo del snippet (plantilla, ejemplo y bloque de terminal) — legible
  de un vistazo en vez de leerse como un parrafo cortado por el fence.
- Cuarto caso en la escalera de `<next-step>`: cuando la sesion genuinamente no dejo trabajo que
  retomar, `Proximo paso: ninguno — <por que>` en vez de forzar el fallback generico
  (`revisar _pendientes.md...`) o inventar contenido.
- Advertencia explicita contra escribir un `<next-step>` del tipo "revisar si X respondio/actuo"
  cuando X es un agente o persona fuera de la sesion — eso es una espera, no trabajo que una
  sesion futura pueda avanzar.

## [2.24.8] - 2026-09-14
Cierra p-bd9a53b794: session-start.sh decidia que avisos llegan a la persona (systemMessage)
re-derivando por grep de texto literal en DOS puntos de escalada distintos — la misma clase de
bug que 2.24.7 sufrio una vez (un aviso nuevo se olvida en uno de los dos sitios). Ahora
journal-compact.py marca sus 3 avisos persona-worthy con una linea `HUMAN-EVENT: <slug>`
(gitignore-migrado, fuera-de-banda, linea-base-ilegible); session-start.sh los reconoce con UNA
funcion compartida (`escalar_avisos_humanos()`) en vez de 5 bloques `grep -q '<patron>'`
duplicados. Texto que llega a la persona, byte a byte identico al de antes.

Dos rondas de verificacion adversarial independiente (backend externo GPT-5/codex + subagente
Opus 5), tres defectos reales encontrados y corregidos antes de comitear:
- `case "$slug" in ...)` (coincidencia exacta) era fragil a CRLF donde el `grep` que sustituyo
  (coincidencia de subcadena) era inmune — Windows esta en la matriz bloqueante de CI y Python
  ahi traduce `\n`->`\r\n` en stdout. Arreglo: strip de `\r` tras el `read -r`.
- El `case` no tenia brazo `*)`: un slug sin reconocer desaparecia en silencio, sin persona ni
  rastro — exactamente la clase de perdida que este pendiente existia para cerrar.
- El rotulo `HUMAN-EVENT: <slug>` se colaba literal al agente en `recall.sh` y `drift-gate.sh`
  (los otros 2 consumidores de la salida cruda del compactador), inconsistente con el filtro que
  si se aplico en session-start.sh.

Ronda 2 (delta-scoped, mismo backend): `hold`, con fixtures CRLF reales ejecutadas, no leidas.

## [2.24.7] - 2026-09-14
Cierra el limite documentado como "fuera de alcance" en 2.24.6 (hallazgo de codex/GPT-5, ronda 4):
`leer_huellas()` devolvia `{}` igual para "fingerprints.json no existe" que para "existe pero es
JSON invalido o no es un dict" — corrupcion accidental (disco danado, escritura interrumpida a
mano). Una copia de trabajo MADURA cuyo fingerprints.json se corrompiera perdia proteccion en
silencio: la linea base corrupta se resellaba sin aviso, y una escritura fuera de banda en la
misma ventana quedaba absorbida con ella.

**Modelo de amenaza, explicito para no sobreclamar**: esto detecta corrupcion ACCIDENTAL. NO
detecta el BORRADO deliberado de fingerprints.json (esta funcion solo mira si el fichero existe;
no audita senales adyacentes en `.journal/` que podrian distinguirlo — ver "Ronda adversarial"
abajo) ni una manipulacion sofisticada por alguien con permiso de escritura en `.journal/`
(podria forjar un JSON valido-pero-falso). Nota, no una promesa mas amplia.

**Ronda adversarial (codex/GPT-5) sobre el primer intento, dos hallazgos reales, ambos
corregidos**:
1. La afirmacion "el borrado es indistinguible de un arranque en frio" no estaba auditada contra
   el espacio de opciones: `.journal/applied/`, `pending/` u `out-of-band.log` con contenido
   previo SI podrian distinguir "esto ya se uso antes" de una instalacion genuinamente nueva.
   Corregido: la afirmacion ahora se acota explicitamente a "esta funcion, que solo mira
   existencia del fichero" — detectar borrado via esas senales adyacentes es heuristico y queda
   FUERA de alcance a proposito, no analizado ni descartado.
2. La rama `escritos` de `guardar_huellas()` hacia un NO-OP silencioso ante corrupcion, confiando
   en que `compact()`/`--check-drift` avisaran en una pasada posterior. Si ninguno de los dos
   vuelve a correr (los 4 scripts usados sueltos, sin una sesion detras), la escritura legitima
   quedaba sin sellar PARA SIEMPRE y la corrupcion sin avisar NUNCA — el mismo error de fondo del
   fix de 2.24.6 reintroducido de otra forma. Primer intento de correccion: avisar (anotar + print)
   de inmediato en esa misma rama, sin depender de ninguna pasada posterior — ese intento tenia a
   su vez el defecto de abajo (ronda de Opus).

**Ronda adversarial (Opus, subagent), sobre el fix de arriba, cuatro hallazgos reales, los
cuatro corregidos**:
1. **ungrounded** — el print que el primer intento anadio a la rama `escritos` de
   `guardar_huellas()` es incondicional, pero esa funcion la comparten 4 llamadores y AL MENOS
   UNO (`normalize-pendientes.py`) tiene contrato de salida propio con `--quiet`
   (`session-start.sh:138` lo invoca asi). El print se colaba igual, rompiendo ese contrato — la
   afirmacion "los 4 llamadores ya imprimen sin mirar `hay_lector()`" que justificaba el print
   ahi era falsa, probado con el propio codigo de `normalize-pendientes.py` (gatea cada print con
   `if not a.quiet`). Corregido: el print se quito de `guardar_huellas()`; esa rama solo ANOTA en
   `out-of-band.log` de inmediato (eso no tiene contrato de salida que romper). El aviso humano
   quedo exclusivamente en `compact()`/`--check-drift`, que ya respetaban `hay_lector()`/`--quiet`
   correctamente.
2. **incompleto** — el aviso de corrupcion nunca llegaba a una PERSONA real, solo al agente:
   `session-start.sh` escala a `systemMessage` (el canal que lee la persona) solo cuando su
   salida capturada matchea `grep 'FUERA DEL JOURNAL'`, y el nuevo texto de "linea base ILEGIBLE"
   no matcheaba ese grep en ninguno de los dos puntos de escalada (el bloque que aplica
   `pending/` y el de `--check-drift`). Corregido: `session-start.sh` anade un segundo grep
   (`'ILEGIBLE'`) en ambos puntos, cada uno con su propio mensaje a `human()`.
3. **incompleto** — `templates/audit-3t.md` (paso 15, deriva fuera del journal) documentaba solo
   dos salidas posibles de `--check-drift` (silencio, o `FUERA DEL JOURNAL`) y un formato de
   `out-of-band.log` que siempre nombra un fichero. Corregido: se anadio la tercera salida
   (`LINEA BASE DE HUELLAS ILEGIBLE`) y se aclaro que su linea en el log NO lleva fichero
   asociado, a diferencia de las de deriva.
4. **unfalsified** — la primera version de esta entrada y del checkpoint afirmaba conteos de
   asertos sin haber corrido el suite final. Corregido aqui abajo con los numeros reales.

**Ronda delta-scoped (mismo subagent Opus), sobre los 4 fixes de arriba, 1 hallazgo nuevo,
corregido**: re-derivo los 4 fixes desde el codigo (no desde esta prosa) y los dio por cerrados.
Encontro que el delta de arriba desplazo +20 lineas el area de `guardar_huellas()`, y dejo
desactualizado un puntero de una entrada ANTERIOR de este changelog (2.24.4): apuntaba al gate
original de fuera-de-banda en `journal-compact.py:2309`, y esa linea ahora tiene el gate NUEVO de
corrupcion (mismo texto literal `if hay_lector() or not quiet:`, por eso no saltaba a la vista) —
el gate original quedo en `2329`. Corregido ahi mismo (ver entrada de 2.24.4, abajo).

### Fixed
- `journal-compact.py`: nuevo helper `estado_huellas(journal)`, UNA lectura de
  `fingerprints.json`, tri-estado: `"ausente"` (no existe — arranque en frio real, sellar todo es
  correcto), `"corrupta"` (existe pero no parsea como dict — JSON invalido o no-objeto), `"ok"`
  (dict valido, SEA O NO VACIO — un `{}` legitimo, p.ej. tras un BORRADO de todos los indices
  protegidos, NO es corrupcion; tratarlo como tal reabriria el falso positivo masivo que las
  rondas 2/3 de 2.24.6 ya descartaron). `leer_huellas()` queda como wrapper sin cambiar su firma
  (tiene mas llamadores).
- `compact()` y `--check-drift`: detectan la corrupcion en el mismo momento y con el mismo gate
  que ya usan para el aviso de deriva fuera de banda (`hay_lector() or not quiet` en compact();
  siempre bajo `hay_lector()` en --check-drift, sin tocar las dos lineas de ese guard — las
  sustituye literalmente `tools/mutaciones/m_drift_humano.py`), anotan en `out-of-band.log`
  (linea propia, no mezclada con la lista de indices) y avisan ANTES de que el resellado
  incondicional que ya existia sobrescriba la corrupcion en silencio.
- `--reseal`: su mensaje ahora dice explicitamente si la linea base anterior estaba corrupta.
- `guardar_huellas()`, rama `escritos`: si la linea base esta corrupta, la funcion NO ESCRIBE —
  deja el fichero corrupto tal cual — y ANOTA de inmediato en `out-of-band.log`, sin esperar a
  que `compact()`/`--check-drift` corran despues (regla 181, una guarda va donde esta el EFECTO).
  NO imprime nada: esta funcion es compartida por 4 llamadores y al menos uno tiene su propio
  contrato con `--quiet` (ver ronda de Opus, hallazgo 1). El aviso humano vive solo en
  `compact()`/`--check-drift`.
- `session-start.sh`: los dos puntos que ya escalaban la deriva fuera del journal a `systemMessage`
  (la persona) ahora tambien escalan el aviso de linea base ILEGIBLE, con su propio texto.
- `templates/audit-3t.md`: el paso 15 documenta la tercera salida de `--check-drift` y el formato
  sin fichero de su linea en `out-of-band.log`.
- `test-linea-base-corrupta.sh` (nuevo, 18 asertos): JSON ilegible detectado y NO sobrescrito por
  la rama `escritos` (y sin imprimir nada ahi — solo anota); `--check-drift` avisa una vez y
  resella; control negativo con `{}` valido (no dispara el aviso); `compact()` con y sin
  lector/`--quiet`; `--reseal` reporta la corrupcion; `normalize-pendientes.py --apply --quiet`
  reporta su propio contrato (`headers_added=N`) sin que se le mezcle el aviso de corrupcion;
  `session-start.sh` entrega el aviso a `systemMessage` cuando hay persona. Confirmado rojo (8 de
  18 asertos fallan, verificado corriendo el suite contra el `journal-compact.py`/`session-start.sh`
  de 2.24.6 sin tocar) antes del fix completo, verde (18/18) despues.

**Limites conocidos, documentados y no cerrados en este ciclo (alcance explicito, no
descartados por omision)**:
- El aviso de linea base ILEGIBLE puede no llegar a la persona en la MISMA sesion si el unico
  camino que lo entregaria es el hook `UserPromptSubmit` (`drift-gate.sh`) y este usa una
  heuristica basada en mtime para decidir si hay algo "nuevo" que mostrar — un archivo truncado y
  reescrito puede no disparar esa heuristica. `session-start.sh` (el camino cubierto por los
  tests de este ciclo) si lo entrega siempre que hay persona.
- Cuando la misma corrupcion pasa por `guardar_huellas()` (anota) y luego por `compact()`/
  `--check-drift` (anota otra vez), `out-of-band.log` recibe N+1 lineas para un solo evento de
  corrupcion. Ruido, no perdida de senal — queda como design smell, no arreglado aqui.

## [2.24.6] - 2026-09-14
Reportado y verificado con evidencia por otra sesion Claude (via cross-session-message): las
4 herramientas del plugin que re-sellan la linea base de huellas tras su propia escritura
legitima — `scan-secrets.py --apply`, `enrich-memory.py --apply`, `normalize-pendientes.py
--apply`, `repair-dualwrite.py --apply` — llamaban `guardar_huellas(mem, journal)` sin
`estado`. Con `estado is None`, esa funcion releia TODO el estado de disco (`leer_estado(mem)`)
para la linea base nueva, no solo el indice que la herramienta acababa de escribir. Si en la
misma ventana habia una escritura fuera de banda a OTRO indice YA SELLADO, quedaba sellada en
silencio junto con la escritura legitima: `--check-drift` dejaba de verla para siempre. Es
upstream — vale para cualquier instalacion con `journal_strict=1`, no solo este repo.

Cuatro rondas adversariales, tres encontraron un defecto real (corregido) en el intento
anterior; la cuarta encontro un limite real pero PREEXISTENTE, dejado fuera de alcance a
proposito (ver "Known limitation" abajo):
- **codex/GPT-5 (backend externo)**: el docstring prometia que `escritos` aceptaba rutas
  relativas a `mem`, pero el codigo solo resolvia relativas al cwd del proceso.
- **Opus (subagent), ronda 1**: el arreglo al hallazgo anterior asumio un contrato que NINGUN
  llamador real usa (ruta bare relativa a `mem`, independiente del cwd) y de paso ROMPIA el caso
  real de produccion — `mem` RELATIVO, que es como `templates/*.md` invocan estos scripts
  (`MEMORY_DIR="memory"`). Tambien encontro un hueco preexistente (no introducido por este fix,
  tampoco cerrado por el primer intento): un indice protegido NUNCA sellado, creado fuera de
  banda en la misma ventana que una escritura legitima a otro indice, se sellaba en silencio en
  vez de seguir viendose como "nuevo, no lo creo el compactador" (la clase que
  `detectar_fuera_de_banda()` ya distingue desde la ronda 6).
- **Opus (subagent), ronda delta-scoped**: el arreglo al hueco preexistente, al quitar el
  auto-sellado de "cualquier indice nunca visto", tambien quito el caso de un clon SIN linea base
  previa (`fingerprints.json` esta gitignored, es por-copia-de-trabajo): TODO indice preexistente
  se veia como "nuevo" en el primer `--check-drift` tras una herramienta legitima corrida en un
  clon fresco — camino real, `/checkpoint-3t` Step 3-pre corre normalize-pendientes/
  enrich-memory/repair-dualwrite ANTES de que el compactador mismo establezca linea base.
- **codex/GPT-5, ronda 4 (delta-scoped)**: `leer_huellas()` no distingue "fingerprints.json no
  existe" de "existe pero esta vacio o es JSON invalido" — ambos casos devuelven `{}`. El fix de
  la ronda delta trata los dos como "sin linea base, sellar todo". Verificado: `detectar_fuera_
  de_banda()` (sin tocar por este fix) ya usa el mismo `if not prev: return []` desde la ronda 6
  — el sistema entero YA confiaba en esa señal antes de este cambio. Es un limite real pero
  PREEXISTENTE Y COMPARTIDO, no una regresion de este fix; corregirlo exige logica nueva en
  `leer_huellas`/`detectar_fuera_de_banda` (distinguir "ausente" de "corrupto" sin caer en
  ninguno de los dos extremos ya descartados por las rondas 2/3), fuera del alcance ratificado
  para este cambio. Documentado como limite conocido en el docstring de `guardar_huellas()`, no
  arreglado aqui — decision del usuario si se aborda como cambio separado.

### Fixed
- `journal-compact.py:guardar_huellas()`: nuevo kwarg opcional `escritos` (rutas, EXACTAMENTE
  como el llamante las construyo — tipicamente `os.path.join(mem, nombre)` — nunca un contrato
  distinto resuelto contra `mem` por separado). Cuando `estado is None` y `escritos` no esta
  vacio, hay dos casos: SIN linea base previa en esta copia de trabajo (clon nuevo), se sella
  TODO lo que hay en disco — igual que el default sin `escritos`; CON linea base previa, la nueva
  parte de la YA SELLADA (`leer_huellas(journal)`, no el disco) y SOLO los indices en `escritos`
  toman el hash fresco — un indice sin sello previo que este llamante no escribio se queda fuera
  a proposito, para que la comprobacion siguiente lo vea como nuevo. El default sin `escritos` NO
  cambia — el compactador mismo lo usa asi a proposito (3 llamadas internas, ninguna pasa
  `escritos`; re-sellar TODO tras aplicar, ver `hay_lector()`), y ese contrato costo 5 rondas
  adversariales previas.
- Los 4 llamadores externos ahora pasan `escritos=[...]` con las rutas que de verdad escribieron
  (ya en la forma `os.path.join(mem, nombre)` que construian de por si), y solo llaman a
  `guardar_huellas()` cuando `escritos` no esta vacio.
- `test-guardar-huellas-escritos.sh` (nuevo, 13 asertos): reproduce el escenario original con
  `scan-secrets.py`; el caso con `mem` RELATIVO (el camino real de produccion, via
  `templates/*.md`); el caso del indice nunca sellado creado fuera de banda; y el caso de un clon
  SIN linea base previa. Los cuatro, confirmados rojo contra la variante defectuosa
  correspondiente (el codigo original sin `escritos`; el primer intento con doble-join; una
  auto-adopcion silenciosa de indices sin sello previo; y esa misma auto-adopcion quitada sin
  distinguir el caso de clon nuevo) antes de confirmarlos verdes contra el fix final.

## [2.24.5] - 2026-09-14
Una segunda verificacion adversarial de 2.24.4 (independiente de la que lo motivo, corrida sobre
una copia limpia del repo) encontro que el caso nuevo de prueba de p-c28bcb9c55 era en parte
vacuo: el aserto "sin lector: compact() no avisa de la deriva" miraba `systemMessage`, pero
`session-start.sh` vacia `_HUMAN_BUF` -que alimenta `systemMessage`- SIEMPRE que no hay persona
(`emit_output`, "hay_persona || _HUMAN_BUF=\"\""), avise o no avise `compact()`. El aserto no
podia fallar nunca: neutralizando el gate a "avisa siempre" (`if True:`), la suite seguia en
verde. La mitad "con lector SI avisa" si discriminaba (el control negativo con el gate viejo
fallaba), asi que solo la mitad "sin lector" era ciega.

### Fixed
- `test-expire-reopen.sh`: `avisa_fob()` ahora mira `additionalContext`, no `systemMessage`.
  `additionalContext` lleva el `JOURNAL_OUT` completo siempre (via `out`), con o sin persona, y
  es la unica senal que dice si `compact()` avisó de verdad. Verificado que discrimina: con el
  gate neutralizado a "avisa siempre", el aserto ahora SI falla; con el gate real (2.24.4), pasa.

## [2.24.4] - 2026-09-14
Verificacion adversarial de 2.24.3 (antes de publicarla) encontro que el gate `if hay_lector()`
no solo ensanchaba el aviso de deriva de `compact()` -tambien lo ESTRECHABA, en un camino que
2.24.3 no considero. Los comandos slash (`checkpoint-3t`, `save-learning`, `triage-3t`,
`consolidate-3t`, `backfill-3t`, `migrate`) llaman a `compact()` SIN `--quiet`, y corren bajo
agentes de Paperclip donde `hay_lector()` es `False`. Antes de 2.24.3, esos llamantes SI recibian
el aviso (nadie les pidio silencio); con `hay_lector()` a secas, se callaban igual que
session-start.sh/recall.sh -que si piden `--quiet`-, aunque nadie se lo pidio a ellos.
`compact()` resella siempre, asi que ese silencio no compraba nada: exactamente el defecto que
2.24.3 arreglaba, reabierto por la otra puerta. Medido empiricamente (misma deriva, sin
`--quiet`, con `PAPERCLIP_RUN_ID`): el codigo de 5763457 avisaba, el de 2.24.3 no.

### Fixed
- `journal-compact.py:2329`: el gate pasa de `hay_lector()` a `hay_lector() or not quiet`. Un
  llamante que no pide `--quiet` sigue avisando siempre (como antes de 2.24.3); uno que si lo
  pide (`session-start.sh`, `recall.sh`) solo calla si ademas no hay lector.
- Nuevo caso en `test-expire-reopen.sh` que invoca `journal-compact.py` sin `--quiet` bajo
  `PAPERCLIP_RUN_ID` y confirma que avisa. Verificado que discrimina: falla contra el gate de
  2.24.3 (`hay_lector()` a secas), pasa contra este.

## [2.24.3] - 2026-09-14
`hay_lector()` protegia el aviso de deriva de `--check-drift`, pero `compact()` normal (aplicar
`pending/`) tenia el mismo aviso detras de `if not quiet` — y `session-start.sh:205` y
`recall.sh:39` lo llaman siempre con `--quiet`. `compact()` resella la linea base SIEMPRE al
terminar (es su trabajo: sellar lo que acaba de aplicar), asi que si detectaba deriva fuera de
banda A LA VEZ que aplicaba `pending/`, el aviso era la unica senal que podia sobrevivir — y ese
aviso se callaba por `--quiet`, no por falta de lector. Mismo patron de fondo que 2.24.1
(`p-c28bcb9c55`), en otra interseccion de llamantes.

### Fixed
- **El aviso de fuera de banda dentro de `compact()` ahora depende de `hay_lector()`, no de
  `quiet`.** `--quiet` sigue silenciando solo el resumen rutinario (`JOURNAL applied=...`).
- **`session-start.sh` avisa a la persona (no solo al agente)** cuando la pasada de `compact()`
  normal detecta deriva fuera de banda, igual que ya hacia para `--check-drift`. Se movio el
  `export THREET_SIN_LECTOR` para que cubra las DOS llamadas del script, no solo la de
  `--check-drift`: sin esto, un `source=clear/compact` (agente sin persona) habria visto
  `hay_lector()==True` en la primera llamada y avisado de mas.
- **`recall.sh` ya no tira a `/dev/null` la salida de `compact()`** al aplicar `pending/`: era el
  unico punto donde ese aviso podia llegar, porque `compact()` ya resello los indices para
  entonces.
- Nuevo caso en `test-expire-reopen.sh` que fuerza deriva fuera de banda a la vez que un evento
  pendiente, y confirma que el aviso sale con lector y calla sin el (Paperclip). El arnes de
  mutacion `mutation-check.sh` confirma que el caso "deriva sin lector" sigue discriminando.

## [2.24.2] - 2026-09-14
El arnes de mutacion (`tools/mutation-check.sh`) dejo de discriminar el caso "deriva sin lector"
en el CI de 2.24.1, en las tres plataformas: la mutacion SI se aplicaba y la suite SI caia, pero
por un texto distinto al que el arnes esperaba. Causa: antes de 2.24.1, `bash-journal-nudge.sh`
llamaba a `--check-drift` en su `PostToolUse`, y el aserto `"el hook de Bash con Paperclip: no
consume"` (que SI contenia el string literal `"no consume"`) fallaba con la mutacion aplicada.
2.24.1 quito esa llamada — ese camino ya no ejecuta el codigo mutado — y con el se fue el UNICO
punto de la suite cuyo texto de fallo coincidia literal con el string del arnes. El aserto que
sigue cayendo con la mutacion (`"y la linea base NO se toca (no se consume)"`, en
`test-expire-reopen.sh`) siempre dijo "no SE consume", no "no consume": el desajuste de texto
existio desde que se agrego este caso, y solo salio a la luz cuando 2.24.1 le quito al arnes su
unica coincidencia de casualidad.

### Fixed
- **`tools/mutation-check.sh`: el string esperado del caso "deriva sin lector" pasa de `"no
  consume"` a `"no se consume"`**, para que coincida con el aserto real que la mutacion sigue
  tumbando tras 2.24.1.
- Comentario de `tools/mutaciones/m_drift_humano.py` actualizado: ya no dice "tumbar los asertos
  de LOS DOS caminos" — desde 2.24.1 solo queda uno.

## [2.24.1] - 2026-09-14
2.24.0 arreglo que el aviso de escritura a mano llegara a alguien anadiendo
`bin/journal-drift-nudge.sh` (`UserPromptSubmit`, que SI entrega). Pero dejo vivo un tercer
llamante que ya llevaba desde 2.13.4 llamando a la misma ruta: `bash-journal-nudge.sh` en su
`PostToolUse` de Bash. Ese `PostToolUse` corre EN EL MISMO TURNO que la escritura, antes de que
exista turno siguiente — y `journal-compact.py --check-drift` detecta Y RESELLA la linea base en
la misma llamada, a proposito, para que el aviso salga una vez y no en cada sesion. `hay_lector()`
decide si se resella mirando si la sesion esta atendida, no que LLAMANTE concreto esta preguntando
— y en una sesion interactiva normal (el caso comun) siempre dice que si hay lector. Resultado: el
`PostToolUse` de Bash ganaba SIEMPRE la carrera contra `journal-drift-nudge.sh`, resellaba la
linea base, y el aviso real nunca llegaba a nadie. Esto no es un defecto nuevo: es plausible que el
aviso de deriva por escritura de Bash nunca haya llegado a nadie desde que el mecanismo existe
(v2.13.4). Verificado leyendo el codigo (`journal-compact.py:1912` `hay_lector()`,
`bash-journal-nudge.sh:71` de la 2.24.0), no con hipotesis.

Ninguna de las dos suites existentes ejercitaba la carrera: `test-drift-nudge.sh` nunca corria el
`PostToolUse` de Bash, y `test-bash-nudge.sh` nunca corria `journal-drift-nudge.sh` despues. Cada
una probaba su hook aislado.

### Fixed
- **`bash-journal-nudge.sh` ya no llama a `--check-drift` desde su `PostToolUse` de Bash.** Se
  quito la llamada por completo en vez de intentar que `hay_lector()` supiera distinguir "sesion
  atendida" de "este caller entrega" — la entrega real ya vive en `session-start.sh` (SessionStart)
  y `journal-drift-nudge.sh` (UserPromptSubmit), los dos unicos llamantes que de verdad hacen
  llegar lo que `--check-drift` imprime. El `PreToolUse` de Bash (deteccion aproximada por texto
  del comando, para quien mira el log) sigue igual.
- **`hooks/hooks.json` ya no registra `bash-journal-nudge.sh` en `PostToolUse`.** Con la llamada
  quitada esa rama solo hacia `exit 0` tras resolver `MEMORY_DIR` — configuracion muerta que se
  pagaba en CADA llamada a Bash sin hacer nada. Se deja la rama `PostToolUse` en el script (inerte,
  probada) por si algo lo invoca directamente con ese evento; el harness ya no lo hace.
- **Nueva prueba que reproduce el orden real de una sesion**, no cada hook aislado:
  `test-drift-nudge.sh` (seccion "ronda 8") escribe con Bash, corre el `PostToolUse` de
  `bash-journal-nudge.sh` en ese mismo turno, y SOLO DESPUES corre `journal-drift-nudge.sh` como
  si fuera el prompt siguiente — confirmando que el aviso llega ahi y no se lo comio el paso
  anterior. Verificado que la prueba discrimina de verdad: corrida contra el codigo de 2.24.0
  (`git show HEAD:.../bash-journal-nudge.sh`) falla en los 3 casos esperados; contra el codigo
  arreglado, pasa. `test-bash-nudge.sh` y `test-expire-reopen.sh` se actualizaron para reflejar que
  el `PostToolUse` de Bash ya no toca la linea base bajo ningun valor de `PAPERCLIP_RUN_ID` /
  `CLAUDE_CODE_SESSION_ATTENDED`. Se enumeraron todos los llamantes de `--check-drift` cruzando con
  `hooks.json`: los unicos dos que quedan (`session-start.sh` en `SessionStart`,
  `journal-drift-nudge.sh` en `UserPromptSubmit`) entregan de verdad; ningun otro hook registrado
  (`journal-guard.sh`, `check-index-registration.sh`, `recall.sh`, `pre-compact.sh`,
  `session-end.sh`) llama a esta ruta.

## [2.24.0] - 2026-09-14
Un agente en un proyecto del usuario (2026-09-12) escribio pendientes a mano durante una migracion —12
ids no canonicos, filas duplicadas— y nadie lo avisó. Causa raiz: `journal-guard.sh` (el hook de
Edit/Write) sale en silencio total si `journal_strict` no esta en 1 en `.memory-config`, y no lo
esta en casi ninguna instalacion existente (measured 2026-09-11: 64 de 65 proyectos). Su hermano
`bash-journal-nudge.sh` (Bash) ya habia aprendido esa leccion y avisaba sin depender de la config;
este hook se habia quedado atras. La misma instalacion tenia ademas `_session-index.md` y
`_plans-index.md` sin las anclas `## Sessions`/`## Plans` que el compactador exige — defecto
estructural de cualquier instalacion cuyo Step 3 de `/setup-memory` las genero con otro texto —,
asi que el primer `session.add`/`plan.upsert` de la sesion se iba a cuarentena en silencio.

Medido en este mismo repo entre el 2026-09-11 y el 2026-09-14 (dry-run de `repair-dualwrite.py`):
pendientes sin fila de Tier 3 bajaron de 51/120 a 0. Esa bajada la produjo `repair-dualwrite.py`
adoptando huerfanos durante estas mismas sesiones, no el aviso del guard — una revision
adversarial marco la atribucion anterior de este parrafo ("el guard cumple su proposito") como
una causal que la evidencia no sostiene, y tenia razon: nada aqui midio si el aviso en si llega a
alguien (ver el punto de `journal-drift-nudge.sh` abajo, que es la correccion real de ESO). Lo que
si se midio en el mismo periodo: +2 ids no canonicos, de sesiones escribiendo a mano mientras se
corregia esto mismo — el costo era real, la mejora de fondo (0 huerfanos) tambien, pero por una
causa distinta a la que se afirmaba.

### Fixed
- **`journal-guard.sh` avisa siempre, no solo con `journal_strict=1`.** Antes: sin esa config, un
  Edit/Write directo a un indice del journal no generaba NINGUNA señal. Ahora imprime el mismo
  aviso (texto plano, nunca bloqueo) que ya usaba el hook de Bash; el `deny` duro sigue siendo
  opt-in. El atajo de shell que evita arrancar python en el caso comun es generico
  (`^_[^/\\]*\.md$`), no una lista de 5 nombres — una revision adversarial encontro que la
  primera version de este mismo cambio dejaba pasar sin aviso cualquier `_otro.md` fuera de esos
  5.
- **Ese aviso de PreToolUse/PostToolUse NO llegaba al agente, y nunca se habia medido.** Medido
  con `claude -p` (un hook de prueba con un centinela, corrido dos veces): un `PreToolUse` o
  `PostToolUse` que solo imprime texto plano y sale 0 va al log de depuracion, no al contexto del
  modelo ni al canal de la persona — el mismo defecto, no introducido hoy, que ya tenia
  `bash-journal-nudge.sh` desde que existe. Se deja el print (es inofensivo) pero la entrega REAL
  ahora es `bin/journal-drift-nudge.sh`, un hook `UserPromptSubmit` nuevo — el mismo canal que ya
  usa `bin/recall.sh` — que corre `journal-compact.py --check-drift` (ya existia, antes solo se
  invocaba desde `SessionStart`) en cada prompt de la sesion. La compuerta barata de mtime que
  antes solo tenia `bash-journal-nudge.sh` se extrajo a `bin/drift-gate.sh`, compartida por los
  dos. Con esto el aviso llega en la MISMA sesion donde paso la escritura a mano, no una sesion
  despues — que es cuando de verdad importa: un `/checkpoint-3t` en esa misma sesion resella la
  linea base antes de que el aviso del arranque siguiente llegue a ver nada.
- **`journal-compact.py` crea el ancla que falta en vez de cuarentenar** para `## Sessions`,
  `## Plans`, `## Topic Files`, `## Active Research` y `## Completed Research` — mismo criterio
  que ya existia desde 2.22.0 para `## Alta/Media/Baja prioridad` en `_pendientes.md`. Un evento
  que una version anterior ya habia cuarentenado por esta razon se rescata solo al actualizar.
  Si ya existia una tabla con esa forma (mismo numero de columnas) bajo OTRO nombre de header, se
  ADOPTA — se renombra su header in-place, filas incluidas — en vez de crear una segunda tabla
  vacia al lado: una revision adversarial reprodujo, contra datos reales de 5 instalaciones, que
  la primera version de este cambio partia el indice en dos tablas con la misma fila la primera
  vez que esa fila se actualizaba, porque la busqueda de duplicados solo miraba la tabla nueva.
  Con DOS O MAS tablas candidatas (ambiguo: dos proyectos del usuario, cada uno con dos tablas
  de 6 columnas bajo headers distintos) la adopcion sigue sin adivinar cual usar, pero la busqueda
  de duplicados de `apply_session_add`/`apply_plan_upsert`/`apply_research_upsert` ahora mira
  TODAS las tablas del archivo (`find_row_anywhere`), no solo la que crea `need_table` — una
  segunda ronda adversarial reprodujo la misma particion con 2+ candidatas (70 planes bajo
  `## Active Plans` en un proyecto del usuario) y este era el arreglo que la cerraba entera, no el reposo en
  cuarentena. Ese ensanche NO incluye el fallback por titulo plano (para un plan/research
  `--inline`, sin wikilink) — una tercera ronda construyo una tabla `## Inventory` ajena, del mismo
  ancho, con una fila cuyo titulo coincidia por casualidad, y el ensanche completo la enganchaba.
  El fallback por titulo se quedo acotado a la tabla canonica en cada llamante; solo la busqueda
  por wikilink (exacta, sin ese riesgo) se ensancho a todo el archivo. Una CUARTA ronda, sobre
  datos reales de ese proyecto, encontro el limite de fondo de toda esta familia de arreglos: 98
  filas de tabla HUERFANAS en 4 instalaciones — lineas `|...|` sin cabecera ni separador encima,
  invisibles para `find_tables`/`find_row_anywhere` por construccion. Antes de 2.24.0 un archivo
  asi nunca podia recibir un evento sin ancla (iba a cuarentena, visible); con la adopcion/creacion
  automatica, un upsert futuro para una de esas filas la duplicaria en silencio — un cambio de
  comportamiento real sobre datos ya danados. Se cierra deteniendose ANTES de tocar nada: si el
  archivo tiene filas huerfanas, `need_table` cuarentena (mismo criterio que existia antes de esta
  version) en vez de adoptar o crear.
- **La afirmacion de que `UserPromptSubmit` SI entrega al agente (y `PreToolUse`/`PostToolUse`
  no) quedo como script repetible**, no solo como medicion de una conversacion: `bin/verify-hook-
  delivery.sh` (manual, cuesta tokens de API, no vive en `bin/test-*.sh`) monta un proyecto con
  los tres tipos de hook, cada uno con un centinela distinto, y pregunta al modelo cual vio.
- **`repair-dualwrite.py --fix-ids`** (opt-in, requiere `--apply`): renombra un id inventado a su
  sha1 canonico en `_pendientes.md` y su fila de `pendientes/YYYY-MM.md`. Deliberadamente NO toca
  `memory/sessions/*.md` (una cita de id en prosa de sesion es registro historico, no una tabla).
  Ante colision (el canonico ya existe como otra fila) o ante un id DUPLICADO (el mismo id en mas
  de una linea, dano previo) no toca nada y lo reporta — una revision adversarial encontro que la
  primera version de este flag hacia un renombrado PARCIAL en el caso duplicado, dejando una fila
  con el id nuevo y la otra huerfana con el viejo. Otra revision encontro que el reemplazo de texto
  usaba un espacio fijo (`_id: {viejo}_`) mientras la deteccion tolera espacio variable
  (`_id:{viejo}_` sin espacio no se reescribia, y aun asi se reportaba como renombrado) — ahora
  usa el mismo patron tolerante para detectar y para reemplazar.
- **`SessionStart` reporta ids inventados y filas rotas de `pendientes/` en cada arranque**
  (solo lectura, nunca `--apply`) para que una instalacion vieja con este tipo de daño se entere
  sin tener que correr `/audit-3t` por su cuenta.
- **`setup-memory.md`** deja explicito que `## Sessions`/`## Plans` deben ser el texto literal
  exacto, y corrige una afirmacion que ya no era cierta tras el punto anterior (un header con otro
  texto ya no manda el evento a cuarentena para siempre; crea una segunda seccion, mecanicamente,
  y la vieja queda como contenido muerto).

## [2.23.0] - 2026-09-12
La mitad de un repo real era rastro que nadie lee. Cifra reportada por **una** instalacion el
2026-09-12 —no es un promedio, y no esta rederivable desde este repo, que no versiona `memory/`—:
`memory/.journal/applied/` eran **628 de sus 1230 ficheros (51%), 2.5 MB, 619 de un solo mes**.
Mide la tuya antes de creerte la cifra:

```
find memory/.journal/applied -name '*.json' | wc -l   # ficheros de rastro
git ls-files | wc -l                                  # ficheros del repo
```

Crece con cada `/checkpoint` y no se poda nunca. El efecto de un evento ya aplicado **es la fila del indice**, y
esa si se versiona, asi que el directorio entero es historial duplicado.

Y habia una segunda mitad del problema, que es la que costaba: el bloque de `.journal/.gitignore`
se escribia **solo si faltaba**, asi que una linea nueva no llegaba **a ninguna** instalacion de
2.21.0 en adelante — justo las que tienen el fichero, o sea todas las que tienen el problema. Un
fichero generado si-falta era inmutable en la practica.

### Changed
- **`applied/` deja de versionarse.** El bloque de `memory/.journal/.gitignore` lo anade. Siguen
  versionados `pending/` y `quarantine/`, y no por simetria: los dos hacen falta para **aplicar**
  en la otra maquina (un `pending` se aplica alli en vez de perderse; un evento en cuarentena por
  un ancla que aqui no existia puede tenerla alli, y desde 2.22.0 el compactador lo rescata). El
  rastro de `applied/` no se aplica en ningun sitio: solo se consulta.
- **El `.journal/.gitignore` que escribimos nosotros ahora se actualiza.** Si su contenido
  coincide **entero** con un bloque que este plugin publico —sha256 de los dos unicos cuerpos que
  ha tenido: 2.21.0-2.22.1 y el de 2.21.3—, se reemplaza de forma atomica (`os.replace`). Si difiere
  **en un byte**, lo edito el usuario y su version manda: eso no cambia. La comparacion normaliza
  CRLF antes de mirar, porque este fichero esta **trackeado** y en Windows con `core.autocrlf`
  vuelve del checkout con CRLF — sin normalizar, la migracion no llegaria jamas a esa plataforma.
  Cierra la deuda abierta en 2.21.0.
- **El aviso de esa migracion llega a la PERSONA, y sobrevive a `--quiet`.** Mismo fallo que
  2.17.0 arreglo para los pendientes y 2.21.0 para la deriva, y aqui habia vuelto: la ruta por
  la que esto le pasa a la gente de verdad es `session-start.sh`, que corre el compactador **con
  `--quiet`** y manda su salida a `additionalContext` —que lee el agente y nadie mas—. Escrito
  asi, el plugin reescribia un fichero del repo del usuario sin decirselo, y se tragaba el
  `git rm -r --cached` sin el cual su repo queda ignorando `applied/` y trackeandolo a la vez.
  Ahora el aviso se imprime aunque sea `--quiet` —ocurre UNA vez en la vida de una instalacion,
  no es salida rutinaria— y `session-start.sh` lo entrega por `systemMessage`.

### Migration
Anadir algo al `.gitignore` **no lo des-trackea**. Si ya tenias `applied/` versionado:

```
git rm -r --cached memory/.journal/applied && git commit -m "journal: applied/ deja de versionarse"
```

Los ficheros siguen en tu disco —el compactador no los lee, solo usa `applied/` como destino, asi
que puedes borrarlos si quieres— y siguen en el **historial** del repo: esto detiene el
crecimiento, no lo revierte.

### Fixed
- El aviso de deriva decia *"los cambios NO se pierden, vienen anclados en `applied/`"*. Tras un
  `git pull` eso deja de ser cierto con `applied/` ignorado — y nunca fue lo que tranquilizaba:
  lo que llega por git **es el contenido de los indices, ya aplicado en la otra copia**. Reescrito.
- `templates/audit-3t.md` decia que el conteo `applied` era de todos los meses; pasa a ser por
  copia de trabajo, y un clon recien traido empieza en 0. Esperado, no una perdida.
- El docstring de `repair-dualwrite.py` describia una medida ("ninguna de las 49 filas tenia
  evento propio en `applied/`") que en un clon ya no se puede repetir. No lo usa ningun camino de
  codigo; queda anotado donde estaba.

### Tests
- 134 asertos en `test-expire-reopen.sh` (eran 123). El fixture de la migracion es el cuerpo
  **literal** de `GITIGNORE_JOURNAL` en 2.21.0, extraido del historial (`d71e45e`), no tecleado.
  Cubre: migra el bloque de 2.21.0, lo dice por pantalla, **no** re-migra en la pasada siguiente,
  migra tambien el mismo bloque en CRLF, y el control negativo — un byte distinto y no se toca.
- **Seis** mutaciones nuevas (8 -> 14 casos en `tools/mutation-check.sh`), y las seis caen por
  el aserto que les toca: quitar la guarda de la migracion (reescribir siempre) tiene que tirar el
  control negativo; quitar la normalizacion CRLF tiene que tirar el caso de Windows; quitar
  `applied/` del bloque tiene que tirar el aserto que le pregunta **a git** (`check-ignore`), no el
  que busca la cadena en el fichero; y meter el hash del bloque actual en la lista de superados
  —el descuido que cometera la proxima version que lo cambie— tiene que tirar «no re-migra»;
  devolver el aviso detras de `if not quiet` tiene que tirar el caso de `--quiet`; y quitar la
  entrega por `systemMessage` tiene que tirar el aserto que mira **ese campo del JSON**, no que
  la salida traiga algun texto. Queda sin mutacion propia la carrera de la migracion, que no se
  puede medir de forma determinista.

## [2.22.1] - 2026-09-12
`windows-latest` llevaba en rojo desde 2.20.0 con dos mutaciones diciendo "no discrimina". No era
el producto: era el huso del banco. Y al investigarlo salio un defecto de producto peor, vivo en
cualquier maquina en UTC.

### Fixed
- **`en_rango` abortaba el proceso ENTERO por un timestamp absurdo en UNA transcripcion.** Un
  `0001-01-01` (o un `9999-12-31`) parsea sin excepcion, pero restarle o sumarle el margen de dias
  desborda `datetime.date` y lanza `OverflowError`, que no es ValueError ni TypeError. Sin capturarla,
  `match-session-file.py` moria con traceback y `/backfill-3t` perdia la clasificacion del corpus
  completo por un solo fichero. Vivo en cualquier maquina cuyo huso local sea UTC —casi todo servidor
  y casi todo CI—; invisible en un huso al oeste, porque alli la fecha se descartaba antes de llegar
  a esa resta. Reproducido en los dos husos con el arreglo revertido. Mismo `except` en
  `stamp-session-id.py`, donde con `MARGEN_DIAS = 0` la guarda es LATENTE: hoy no desborda, y la
  unica diferencia entre los dos ficheros es esa constante.
- **El banco fijaba el huso con un nombre que Windows no entiende.** `TZ="America/Mexico_City"` lo
  aceptan glibc y BSD, pero el CRT de Windows solo parsea `STDoffsetDST[,regla]`: en Git Bash el huso
  quedaba en UTC, el desfase desaparecia, y con el desaparecian las dos mutaciones que existen para
  verlo (M1 y M5, "no discrimina" en cada corrida). Ahora se fija en formato POSIX con reglas de DST
  explicitas (`CST6CDT,M3.2.0,M11.1.0`), que las tres plataformas calculan igual.

  Medido en macOS sobre el banco anterior, cambiando a UTC su propio `export TZ` (poner `TZ=UTC` en
  el entorno no sirve: ese export lo pisa y salen `PASS=38 FAIL=0`): `PASS=34 FAIL=4`. Son CUATRO, no dos —
  los dos rojos de `windows-latest` mas otros dos que Windows no daba, del caso del ano imposible en
  `stamp-session-id.py` (que tiene su propia guarda de `OverflowError`, esta por el desbordamiento de
  `astimezone()` al oeste) y su colateral. Windows no es UTC puro: alli esa conversion falla con
  `OSError`, que si esta capturado, asi que el caso pasaba. Los CUATRO dependen de un huso al oeste y
  los cuatro quedan cubiertos por la guarda de abajo: en una plataforma que ignore TZ el banco da
  `PASS=38 FAIL=0 SKIP=4`, medido dos veces por separado.
- **Y no se da por hecho que se aplique.** El banco mide el desfase real al arrancar; si sale 0, las
  cuatro comprobaciones que necesitan un huso al oeste se SALTAN Y SE CUENTAN (`SKIP=N` en el
  resumen), nunca se dan por buenas en verde. Es la misma regla que el workflow ya aplica a los 3
  casos no construibles en Windows.

### Pruebas
`test-backfill-dedup.sh` pasa de 38 a 42 asertos. El nuevo C14 llama a `en_rango` DIRECTAMENTE con
los dos anos extremos, sin huso de por medio, en los dos ficheros que la tienen — asi el caso se mide
tambien en UTC, que es donde estaba vivo. Su mutacion M6 quita `OverflowError` en cada fichero por
separado (el arreglo toca dos, probar uno no prueba el otro) y fija ademas `MARGEN_DIAS = 1`, porque
en `stamp-session-id.py` la guarda es latente y lo que hay que medir es que subir el margen no reabra
el fallo. La mutacion va sobre una COPIA: la version anterior de este parche mutaba el fuente del
repo y lo restauraba, que es exactamente como un abort deja un fichero del plugin roto.
`tools/run-tests.sh` en verde 15/15 en macOS.

### Nota de metodo
El rojo de CI era de plataforma y el defecto que escondia era de producto. Llevaban cinco releases
juntos porque el banco solo podia ver el desfase en el huso donde el defecto NO se manifiesta: la
prueba y el fallo se tapaban mutuamente. Un banco que fija el entorno para "medir lo mismo en
cualquier maquina" tambien elige lo que no va a poder ver nunca.

## [2.22.0] - 2026-09-12
Un usuario del plugin corrio dos checkpoints el mismo dia y los dos le dijeron algo que suena a
averia: "sus pendientes no estaban en el journal" y "voy a revisar el motivo de la cuarentena".
Ninguna de las dos cosas estaba rota. Las dos son el **estado normal de una memoria anterior a
2.12.0**, y el plugin las reportaba como danos que una persona tenia que arreglar a mano.

Reproducido en local antes de tocar nada, sobre un `memory/` pre-journal (items bajo `## Abiertos`,
sin `_id`, sin `.journal/`):

```
repair-dualwrite:  missing_data=3
  NO REPARABLE p-b59ad2309d: sin header de prioridad, sin _origen_
journal-compact:   JOURNAL applied=0 quarantined=1
  no-anchor: falta el header '## Alta prioridad'
```

### Fixed
- **El compactador crea el ancla que le falta, en vez de cuarentenar el evento.** Un
  `pendiente.add` (o un `pendiente.reopen`) sobre un `_pendientes.md` sin su header de prioridad se
  aplica: el header se escribe con la misma politica que ya usaba `normalize-pendientes.py`, que
  ahora vive en `journal-compact.py` y se consume desde alli — una sola copia de la regla. Esto
  cubre los dos casos en que el hook de SessionStart no llega a tiempo: el plugin se actualizo con
  la sesion **ya abierta**, y dos agentes arrancaron a la vez (el normalizador pide el lock con 1 s
  de presupuesto y si no lo consigue, calla). La cuarentena queda para lo que de verdad necesita
  ojos: JSON roto, colision de id, fecha imposible, ancla borrada a mano.
- **Los eventos que la version vieja cuarenteno se rescatan al actualizar.** Sin esto, el aviso de
  cuarentena —que va a la PERSONA— seguia pidiendo un trabajo manual que ya no existe, en cada
  arranque, para siempre. `compact()` devuelve a `pending/` los eventos cuyo `.reason` es
  exactamente el motivo que esta version sabe resolver, y los aplica en la misma pasada
  (`rescued=N` en la linea de salida). Cualquier otro motivo se queda donde esta. Y SessionStart
  ahora compacta tambien cuando `pending/` esta vacio pero `quarantine/` no — era el punto
  "`quarantine/` viaja pero solo se escanea `pending/`" que 2.21.5 dejo sin resolver.
- **Los pendientes que viven fuera de los headers se adoptan.** `/checkpoint-3t` Step 3-pre mueve
  cada item abierto que esta bajo un header propio del usuario (`## Abiertos`, `P0 — ...`, por
  semana o por tema) a `## Alta/Media/Baja prioridad` —Media, o Alta si su texto o su seccion
  marcan urgencia— y le escribe la fila de Tier 3 que no tuvo nunca. La linea va **verbatim**: no
  se reescribe el texto ni se recalcula el id. La seccion de origen se queda donde estaba (solo se
  colapsa a una la doble linea en blanco que deja el hueco; el tipo de salto de linea se conserva). Un
  `- [x]` ya cerrado no se mueve, pero si recibe su fila: sin ella, cerrarlo pierde la fecha de
  cierre y la sesion que lo cerro, que es justo el dano que esta herramienta existe para evitar.
  Vive en `repair-dualwrite.py` y no en el hook de SessionStart a proposito: mover datos del
  usuario solo es aceptable en el camino que acaba en un commit de git.
- **Un pendiente sin `_origen:` ya recibe fila, con `—` en esa columna.** Antes lo bloqueaba, y el
  resultado era que ningun pendiente anterior al journal tenia fila: al cerrarlo se perdia su
  historial. No hubo sesion que lo emitiera porque es mas viejo que el mecanismo. Lo que si exige
  origen es comparar el hash del id, y eso lo mide `ids_invented` aparte.
- **Los mensajes dejan de acusar.** `rows_added>0` solo significa "alguien escribio Tier 2 a mano"
  cuando `adopted=0`; con `adopted>0` es la migracion. `missing_data` ya no incluye "sin header de
  prioridad". Y Step 7 de `/checkpoint-3t` pide decir **que significa** un numero, no el numero:
  "tus 12 pendientes son anteriores al journal y ahora tienen su fila", nunca "12 pendientes no
  estaban en el journal".

### Pruebas
`test-repair-dualwrite.sh` pasa de 10 a 16 casos (11-16). Del 11 al 14: la adopcion completa
(destino por urgencia, secciones del usuario intactas, el cerrado que no se mueve pero si recibe
fila, idempotencia, ids sin recalcular), la autorreparacion del ancla, el rescate de la cuarentena
vieja, y el control de que un motivo que esta version NO sabe resolver **sigue** en cuarentena. El 15
y el 16 son los dos que anadio la verificacion adversarial, y cada uno guarda un defecto que estaba
en el codigo antes de publicar: el 15, que un `.reason` que solo EMPIEZA por un motivo rescatable no
se rescata (al regex le faltaba el ancla final, y sin ella un evento se aplicaba por el parecido de
su prefijo); el 16, que la adopcion conserva CRLF, el `|` crudo del texto y **ninguna otra linea** —
ese ultimo aserto nacio roto (calculaba el conteo y no lo miraba) y esta version lo mide de verdad,
comparando linea por linea, en python y no con `grep -Fxq`, que aqui es ugrep y toma una linea que
empieza por `-` como opcion.
`test-normalize-pendientes.sh` invierte su caso 12: el control que antes exigia `quarantined=1`
ahora exige que se aplique, mas un aserto de que la seccion no canonica sobrevive. Los 13 bancos en
verde. Mutacion verificada de los cuatro arreglos por separado, comprobando primero que cada
mutacion se aplica de verdad (un `replace` cuyo ancla ya no existe es un banco que no prueba nada).

### Sin resolver
`test-journal-race.sh` sigue fallando de forma intermitente (medido aqui 1 de 30 corridas; 2.21.5
lo midio en 1 de 20 y lo verifico preexistente en `1ed9400`). No se reprodujo en dos lotes limpios
de 10 y 15 corridas, asi que no se pudo atribuir con seguridad al banco o a la carga de la maquina.
Dos portadores mas de la regla vieja se arreglaron en esta misma version despues de que un
verificador independiente los encontrara: `commands/migrate.md` y `commands/setup-memory.md`. El
primero yo lo habia declarado revisado y exento, y era falso.

### Nota de metodo
La pregunta del usuario era "¿le damos un nudge a la persona o a su agente?". La respuesta es
ninguno de los dos: un aviso que el propio programa sabe resolver no es un aviso, es trabajo sin
hacer. El canal a la persona (2.17.0) se reserva para lo que solo una persona puede decidir, y
gastarlo en una migracion mecanica es la forma de que deje de leerse.

## [2.21.5] - 2026-09-12
Quinta ronda adversarial. Rompio el rediseno de 2.21.4 en una frase: **hay dos llamantes**.

### Fixed
- **La guarda estaba en el sitio equivocado.** 2.21.4 hizo que `session-start.sh` no llamara a
  `--check-drift` cuando no hay persona, porque esa comprobacion RE-SELLA al detectar y sin lector
  el aviso se consume para siempre. Correcto, e incompleto: `bash-journal-nudge.sh:107` corre
  `--check-drift` en **cada `PostToolUse` de Bash** y no sabe nada de quien mira, asi que la
  deriva se consumia igual por ese lado — en la siguiente llamada a Bash. La seccion "Lo que se
  pierde" de 2.21.4 era falsa por eso mismo: decia que solo se perdia la visualizacion.

  Anadirle la guarda al nudge habria sido la misma forma por tercera vez. Ahora la decision vive
  donde esta el **efecto**: `hay_lector()` en `journal-compact.py`, consultada en la ruta de
  `--check-drift` antes de anotar y re-sellar. Los dos llamantes quedan cubiertos, y el tercero
  que aparezca tambien. `session-start.sh` solo aporta lo que el entorno no dice —que en un
  `clear`/`compact` hay agente pero no persona— via `THREET_SIN_LECTOR=1`.

### Pruebas
Cuatro asertos nuevos (119 -> 123) que recorren **los dos caminos**: el hook de Bash con agente de
Paperclip y sin sesion atendida no consume la deriva, y el control positivo de que **con** lector
ese mismo hook si avisa y si re-sella. La mutacion se reapunto al compactador: quitar `hay_lector()`
tumba los asertos de ambos lados, no solo de uno.

### Sin resolver
`quarantine/` viaja pero solo se escanea `pending/`; `applied/` no tiene poda; `memory/.locks/`
queda fuera del reparto; `test-journal-race.sh` falla 1 de 20 corridas (medido: misma tasa en
`1ed9400`, preexistente). Y una que este parche NO cubre: `compact()` tambien avisa y re-sella, y
ahi el re-sellado es legitimo porque acaba de escribir los indices — su aviso si puede perderse
sin lector. Solo corre cuando hay eventos pendientes.

### Nota de metodo
Seis releases, cinco rondas, cinco roturas. El patron de todas: **un contrato que no se propago a
todos sus portadores** — el docstring, las mutaciones, el `.gitignore`, y ahora el segundo
llamante. La pregunta que las habria cazado todas es la misma: quien consume esto, y que pasa si
no llega.

## [2.21.4] - 2026-09-12
Cuarta ronda adversarial. Rompio el arreglo de la tercera, que habia roto el de la segunda, que
habia roto el de la primera. Eso ya no es converger, es parchear — asi que esta entrada **no
arregla los cinco hallazgos: quita el mecanismo que los producia**.

### Removed
- **Fuera el diferimiento de avisos (`.journal/human-pending.txt`), introducido en 2.21.2.** El
  problema real era este: `--check-drift` RE-SELLA la linea base al detectar, para que el aviso
  salga una vez; cuando no hay persona delante el mensaje se descarta, asi que el re-sellado lo
  borraba para siempre. La solucion de 2.21.2 fue **guardar** el aviso en un fichero para el
  proximo arranque. Dos rondas despues ese fichero necesitaba tope, deduplicado, escritura sin
  carrera, su propia linea de `.gitignore` y una migracion para quien ya hubiera actualizado — y
  cada capa traia un defecto nuevo. La ronda 4 encontro cinco a la vez: el tope no era un tope
  (comprobar-y-apendar sin lock), al alcanzarlo se descartaba el unico aviso, el consumidor
  borraba el fichero aunque `awk` fallara, la linea de `.gitignore` no llegaba a instalaciones ya
  actualizadas, y dos de los tres asertos nuevos **reimplementaban en el test lo que decian
  medir**.

### Changed
- **No se mira si no hay quien lo lea.** `session-start.sh` ya no llama a `--check-drift` cuando
  no hay persona a la que dirigirse. **La deriva ya es persistente** — es un hash que no coincide,
  y sigue ahi hasta que alguien re-selle. No hace falta guardar nada; basta con no consumirla.
  Una guarda en la condicion, en vez de un subsistema.
- **`hay_persona()`, una sola definicion.** Las tres condiciones (agente de Paperclip, corrida no
  atendida, `source` que no es `startup`/`resume`) estaban repetidas en `emit_output`. Ahora hay
  una funcion y la usan los dos sitios: dos copias de esta regla se separan y una se queda rancia.
- **Las pruebas pasan por `session-start.sh` de verdad** y miden la huella del sellado, no un
  fichero. Cubren los dos modos de "no hay persona". La mutacion se reapunto a la guarda nueva:
  quitarla hace caer «la linea base NO se toca».

### Lo que se pierde, dicho claro
En una sesion sin persona el AGENTE tampoco ve el aviso de deriva en su contexto. Es el precio del
rediseno y es barato: en esas sesiones no hay nadie que pueda correr `--reseal` de todos modos.

### Sin resolver
Sigue abierto desde la ronda 1: `quarantine/` viaja pero solo se escanea `pending/`; `applied/` no
tiene poda; `memory/.locks/` queda fuera del reparto. **Nuevo, y anterior a todo esto**:
`test-journal-race.sh` es intermitente — 1 fallo de 20 corridas, **la misma tasa en `1ed9400`**,
antes de que empezara esta linea de releases. No lo introdujo este trabajo y no se arregla aqui.

### Nota de metodo
Cuatro rondas, y el patron no fue "quedaban bugs": cada arreglo introducia el siguiente. Lo que
por fin lo corto no fue arreglar mejor, sino **borrar el mecanismo**. Y de los cinco asertos de
no-evidencia que se encontraron en estas cuatro releases, cuatro eran mios y todos tenian la misma
forma: comprobar que el canal trae ALGO en vez de comprobar que trae ESTO, o medir una
reimplementacion del codigo en vez del codigo.

## [2.21.3] - 2026-09-12
Tercera ronda adversarial, esta vez en otro verificador (el metodo obliga a cambiar de backend
tras dos roturas seguidas del mismo). Refuto siete angulos **corriendo las pruebas el mismo** —la
suite entera, el arnes de mutacion y la prueba de carrera— y encontro uno solo.

Y es mi mismo patron por tercera vez: **anadi un instrumento nuevo y lo deje fuera del
`.gitignore` que esta misma linea de releases introdujo.**

### Fixed
- **`.journal/human-pending.txt` no estaba cubierto.** Es el aviso que ESTA maquina detecto y no
  pudo entregar; en otra no significa nada — exactamente la categoria que `GITIGNORE_JOURNAL`
  define— y sin embargo no estaba en la lista. Como `/checkpoint-3t` hace `git add memory/`, en
  una instalacion donde `memory/` se versiona (el escenario para el que existe todo esto) el
  aviso viajaba a las demas maquinas. Peor que `fingerprints.json`: es texto, no tiene la
  propiedad de re-aplicar sin efecto que salva a `pending/`, asi que dos maquinas apendando dan
  conflicto directo.
- **Dos arranques mudos a la vez perdian un aviso.** La escritura era `>` truncante y sin lock:
  el segundo pisaba al primero y ese aviso desaparecia sin rastro — el mismo fallo que el
  diferimiento existe para evitar. Ahora es `>>`; el consumidor deduplica con `awk` conservando
  el orden, asi que el mismo aviso diferido en varios arranques mudos sale una vez. Tope de 20
  lineas para que no crezca sin fin si nadie viene a leerlo; se descarta lo NUEVO, no lo
  guardado, porque el aviso mas viejo es el que lleva mas tiempo sin que lo vea nadie.

### Pruebas
Tres asertos nuevos (118 -> 121): que git ignora `human-pending.txt` —preguntandoselo a git con
`check-ignore`, no mirando si el fichero existe—, que seis diferimientos simultaneos no pierden
ninguno, y que el consumidor deduplica. El primero verificado con mutacion: quitar la linea de
`GITIGNORE_JOURNAL` lo tumba.

### Nota de metodo
Tres releases, tres veces el mismo error de forma distinta: un instrumento nuevo cuyo contrato no
se propago a todos los portadores (el docstring en 2.21.1, las mutaciones en 2.21.2, el
`.gitignore` aqui). La pregunta que lo habria cazado las tres veces no es "¿funciona?" sino
**"¿quien consume lo que esto emite, y que pasa si no llega?"**.

## [2.21.2] - 2026-09-12
Segunda ronda adversarial sobre 2.21.1. Encontro que **mi arreglo de la ronda anterior habia roto
otra cosa**: cerrar la carrera con `O_EXCL` sacrifico la publicacion atomica. De once angulos
refuto cinco, adjudico a mi favor uno que la ronda 1 habia reportado mal, y confirmo seis.

### Fixed
- **El `.gitignore` podia publicarse a medias.** `O_EXCL` sobre el destino hace el fichero visible
  ANTES de escribir dentro: un fallo de E/S o una muerte del proceso dejaba un `.gitignore`
  truncado — y lo conservaba **para siempre**, porque la pasada siguiente ve que existe y no lo
  toca. Arregle la exclusividad rompiendo la integridad. Ahora se escribe el fichero entero en un
  temporal, se fuerza a disco con `fsync`, y se publica con `os.link`, **que falla si el destino
  existe**: el enlace es una sola operacion del sistema de ficheros, asi que o aparece completo o
  no aparece. Las dos propiedades salen de la misma llamada. Respaldo para sistemas sin enlaces
  duros (puede pasar en Windows/MSYS): `O_EXCL` con borrado del parcial si la escritura falla.
- **Una deriva vista sin nadie delante se perdia para siempre.** `--check-drift` re-sella al
  detectar, para que el aviso salga una vez. Correcto cuando el aviso llega — pero `emit_output`
  descarta el mensaje a la persona en `clear`/`compact`, con un agente de Paperclip, o en una
  corrida no atendida. En esos casos la deriva se veia una vez, a nadie, y no volvia. 2.21.1
  arreglo `startup|resume` y dejo el resto. Ahora ese aviso usa `defer_human()`: si el buffer se
  descarta, el texto se guarda en `.journal/human-pending.txt` y sale en el proximo arranque **con
  persona**. El consumidor esta en `session-start.sh` y re-difiere si tampoco hay nadie, asi que
  no se gasta en una sesion muda. El filtro por `source` **no se toca**: repetir el aviso en cada
  `compact` era ruido, y seguirlo siendo.

### Changed
- **La prueba de concurrencia no probaba concurrencia.** Lanzaba seis compactadores, pero la
  escritura esta dentro del lock del journal: **serializan y nunca compiten**. Un aserto que no
  puede fallar por la razon que dice medir es no-evidencia. Ahora llama a la funcion directamente
  desde 12 procesos independientes, sin lock, y comprueba que gana exactamente uno y que lo
  publicado es el fichero completo byte a byte.
- **Dos mutaciones nuevas en `tools/mutaciones/`** — `m_gitignore_publicacion.py` (vuelve a
  publicar-antes-de-escribir) y `m_drift_humano.py` (vuelve a `human()` sin diferir). Las dos
  ponen el arnes en rojo, asi que los asertos nuevos estan verificados **en el repo**, no solo en
  mi terminal. `tools/mutation-check.sh` pasa de 6 casos a 8.
- **El docstring de `escribir_gitignore_journal()` decia la afirmacion vieja** sobre los sha256.
  Corregi el CHANGELOG en 2.21.1 y deje la frase viva en el codigo — una regla cambiada en un
  portador y dejada rancia en otro.
- **Una frase de 2.21.1 no se seguia**: decia que con `memory/` ignorado "tampoco hay fuga porque
  el propio `fingerprints.json` esta ignorado y no sube". No vale para quien ya lo tuviera
  trackeado: anadir la regla no des-trackea, como dice la nota de la propia entrada.

### Sin resolver (siguen abiertos desde la ronda 1)
`quarantine/` viaja entre maquinas pero solo se escanea `pending/`, asi que un evento
cuarentenado en A no se reintenta en B aunque alli exista el ancla. `applied/` no tiene poda.
`memory/.locks/` (de `lock-tier2-write.sh`) es estado por copia de trabajo fuera de `.journal/` y
ninguna regla lo cubre.

### Nota de metodo
Construyendo estas pruebas me encontre **otro** aserto de no-evidencia propio: buscaba la
subcadena `MEMORIA` en el mensaje a la persona, que tambien casa con `MEMORIA 3T — N pendientes
abiertos` y sale en cada arranque. Medido con mutacion, corregido a `git pull`. Es el mismo error
que ya habia cometido en 2.21.1 con `grep -c '"systemMessage"'`. El patron —comprobar que el
canal trae ALGO en vez de comprobar que trae ESTO— es el que hay que vigilar.

## [2.21.1] - 2026-09-12
Un adversario independiente (otro vendor) rompio 2.21.0 el mismo dia. De once angulos refuto
cuatro y confirmo el resto. Esto arregla lo que era mio y corrige por escrito lo que afirme sin
medir.

### Fixed
- **El `.gitignore` podia pisar el del usuario — la garantia era falsa.** `escribir_gitignore_journal()`
  hacia `if exists: return` y despues `tmp + replace`. Entre las dos cosas cabe la escritura de
  otro proceso, asi que el compactador sobreescribia justo el fichero que el propio fichero
  promete no tocar. Ahora se crea con `O_EXCL`: **el kernel decide quien gana y el perdedor no
  escribe nada**, asi que la promesa es cierta por construccion y no solo mientras nadie escriba
  en el hueco. Mismo patron que `journal-emit.py`. Ademas se movio dentro del lock, no porque
  haga falta —`O_EXCL` ya basta— sino para no tener una segunda regla sobre que se escribe fuera
  de el. Prueba nueva: seis compactadores a la vez dejan un solo fichero, intacto y sin `.tmp`
  huerfano; con `O_EXCL` quitado, el aserto de "no sobreescribe" falla.
- **El aviso de deriva no llegaba a ninguna persona.** `session-start.sh` mandaba `DRIFT_OUT`
  solo por `out()` (`additionalContext`, o sea el agente) y nunca por `human()`
  (`systemMessage`). Es el mismo fallo que 2.17.0 arreglo para los pendientes, vivo en este
  aviso. Pesa mas aqui que en otros: si la causa fue un `git pull`, quien lo hizo es la persona
  y quien tiene que correr `--reseal` tambien. **La verificacion de 2.21.0 no lo vio porque midio
  el canal del agente y lo llamo "llega al humano".**
- **`templates/audit-3t.md` seguia diciendo la regla vieja** — que todo `⚠ FUERA DEL JOURNAL`
  significa una escritura a mano y que el cambio se pierde en la siguiente pasada. Desde 2.21.0
  eso es falso para la deriva que viene de git. Ahora el paso 15 distingue las dos causas y dice
  que el detector compara bytes y no sabe cual es.

### Changed
- **Dos afirmaciones del CHANGELOG de 2.21.0, corregidas.** (1) "son sha256 de ficheros que estan
  en el mismo repo en texto plano": `indices_protegidos()` no mira si el fichero esta trackeado,
  asi que con `memory/` ignorado hashea ficheros que no estan en el repo — no hay fuga, pero por
  otra razon que la que escribi. (2) "son ~11 llamadas a git": **no lo medi**, lo estime contando
  indices, y `git diff --quiet HEAD -- <paths...>` los toma todos de una. El motivo honesto para
  no construir git-awareness es solo el historial de Git Bash/MSYS.

### Sin resolver (hallazgos del adversario, fuera del alcance de este parche)
- **`quarantine/` viaja pero nunca se reintenta.** El compactador solo escanea `pending/`. Un
  evento cuarentenado en la maquina A por ancla ausente llega a B, donde el ancla puede existir,
  y nadie lo vuelve a intentar. Versionarlo es correcto para auditar y **insuficiente** para
  aplicar.
- **`applied/` no tiene poda**, asi que versionarlo hace crecer el historial del repo sin techo.
- **`memory/.locks/` queda fuera.** `lock-tier2-write.sh` crea estado de proceso por copia de
  trabajo ahi, fuera de `.journal/`, con el mismo problema de conflicto y sin regla que lo cubra.

### Nota de metodo
El adversario tambien reporto un doble `lines.insert(at + 1, row)` en `apply_add_monthly()` que
duplicaria cada fila mensual. **Es falso**: hay una sola, en `journal-compact.py:850`. Verificado
antes de actuar. Y no pudo correr `tools/run-tests.sh` (su entorno no crea directorios con
`mktemp`), asi que el 15/15 lo firma esta maquina, no el.

## [2.21.0] - 2026-09-12
El plugin no tenia postura sobre que de `memory/.journal/` se versiona. El compactador crea el
directorio con `os.makedirs` y no dejaba nada dentro que lo dijera, asi que cada usuario lo
decidia solo — y al menos uno recibio el consejo equivocado: que `fingerprints.json` era
**inseguro** subirlo a GitHub.

No lo es. Son `sha256` de los indices de `memory/`, y `fingerprints.json` solo llega a GitHub en
instalaciones donde esos mismos indices tambien se versionan **en texto plano**: un hash de algo ya
publicado en claro no filtra nada. (Precision que debo al adversario: `indices_protegidos()` no
mira si el fichero esta trackeado, asi que en una instalacion con `memory/` ignorado — este repo
mismo — hashea ficheros que NO estan en el repo. Ahi normalmente tampoco sube, porque el propio
`fingerprints.json` cae bajo la misma regla — pero "normalmente" no es "nunca": a quien ya lo
tuviera **trackeado**, anadir la regla no lo des-trackea, como dice la nota de mas abajo. La frase
"estan en el repo en claro" no era cierta para todos los casos, y donde lo era, lo era por
accidente.) (Lo que si es sensible en este sistema es el **contenido** de
`memory/sessions/`, y de eso se ocupa `bin/scan-secrets.py` como compuerta de `/checkpoint-3t`.)

Pero la conclusion era buena por otra razon, y esa razon solo se ve con **mas de una maquina**:
`fingerprints.json` cambia en CADA compactacion, y `/checkpoint-3t` hace `git add memory/`. En un
repo donde `memory/` se versiona, eso es un diff de hashes sin significado en cada checkpoint y un
conflicto de merge garantizado entre dos maquinas, sobre las mismas claves del mismo JSON.

### Added
- **`memory/.journal/.gitignore`, escrito por el compactador.** Separa estado local de registro
  compartido, y explica por escrito por que cada cosa cae de un lado:
  - **No se versiona** — `fingerprints.json` (la linea base es por copia de trabajo: compara
    contra lo que sello el compactador de ESA maquina), `out-of-band.log` (dos maquinas
    apendando = conflicto que git no fusiona), `.lock/` y `.lock-steal/` (estado vivo de un
    proceso).
  - **Si se versiona, a proposito** — `pending/`, `applied/`, `quarantine/`. Son lo que hace que
    la memoria viaje. Un evento emitido y aun sin aplicar llega a la otra maquina y se aplica
    alli en vez de perderse; re-aplicarlo es no-op porque el compactador es idempotente, asi que
    no duplica si ambas lo aplican. `applied/` y `quarantine/` son un fichero por evento con
    nombre unico: no pueden dar conflicto.

  **Se escribe si falta, nunca se sobreescribe.** Colgarlo del `makedirs` inicial habria dejado
  fuera justo a quien le hace falta: toda instalacion existente ya tiene `.journal/` creado. Y si
  el usuario lo edito, manda su version. Va en `compact()` y **no** en `--check-drift`, cuyo
  contrato dice que no escribe nada salvo el log de constancia.

### Changed
- **El aviso `FUERA DEL JOURNAL` ya no acusa cuando la causa fue git.** El precio de no versionar
  la linea base es que los indices que llegan por `git pull`/`checkout`/`merge` no son los que
  sello esta maquina, y el detector los ve como deriva. La deteccion es correcta; el diagnostico
  que imprimia no lo era — decia "edicion a mano" y "se pierde en la siguiente pasada", y post-pull
  las dos cosas son falsas: los cambios vienen anclados en `applied/` y sobreviven. Ahora el aviso
  nombra ese caso y da la salida (`journal-compact.py --reseal`), que hasta ahora solo estaba
  documentada para el otro camino sancionado, la reparacion manual de `/audit-3t`.

### Notas para quien ya lo tenia en git
`.gitignore` no des-trackea lo ya trackeado. Si `fingerprints.json` esta en el indice de git:

```
git rm --cached memory/.journal/fingerprints.json
git rm --cached -r memory/.journal/out-of-band.log   # si existe
```

### Sin resolver
Detectar el caso git automaticamente (`git diff --quiet HEAD -- <indice>` distingue "viene de git"
de "editado a mano") se deja fuera por **una** razon, no por dos: el plugin tiene historial de
romperse en Git Bash/MSYS y eso pide medir antes de meter git en un hook. La otra razon que llegue
a escribir aqui —"son ~11 llamadas a git"— **no la medi**: la estime contando indices, y ni
siquiera hace falta una por indice, `git diff --quiet HEAD -- <paths...>` los toma todos de una;
ademas la compuerta de mtime de `bash-journal-nudge.sh` ya filtra casi todas las pasadas. El
adversario tenia razon en marcarla. El coste real esta sin medir, que no es lo mismo que alto. Por
ahora el aviso lo explica y `--reseal` lo cierra en un comando. Con una arista honesta: `--reseal`
quita el aviso pero **no borra la linea ya apendada a `out-of-band.log`**, asi que el rastro de
auditoria acumula una entrada por cada pull hasta que eso se construya.

## [2.20.0] - 2026-09-12
El dedup de `/backfill-3t` se apoyaba en `customTitle`. Ese campo viene `null` en los 22 JSONL de
este proyecto (medido 2026-09-12: 0 de 22; no comprobado en otras versiones, modos ni
instalaciones), asi que ahi la regla escrita no casaba nunca y lo unico que impedia reimportar una
sesion que ya tenia ficha era el criterio de un agente leyendo. El comando llevaba dias sin poder
correrse.

La causa era mas honda que el campo: **no existia ninguna llave** entre un `.jsonl` y su ficha. El
frontmatter de las 46 fichas llevaba `type`, `date`, `status` e `importance`, y nada que dijera de
que conversacion salio.

### Added
- **`bin/match-session-file.py`** — une cada `.jsonl` con su ficha por dos caminos, sin heuristica
  de parecido, y devuelve `match` / `review` / `process` / `current`:
  1. **Sello**: `session_id` en el frontmatter. Es lo que DECLARA quien escribe la ficha, y
     `stamp-session-id.py` solo lo acepta si cuadra con la transcripcion (ver abajo: no es una
     prueba de identidad, y llamarlo *exacto* fue un error que corrigio el adversario).
  2. **Escritura observada**: la sesion que escribio su ficha dejo esa escritura en su propia
     transcripcion. Se busca la **escritura**, no la mencion — `cat ficha.md` y `cat > ficha.md`
     nombran la misma ruta y significan lo contrario.

  Ante duda **no decide**: `review` va a una pregunta al usuario antes de que se escriba nada.
  Decidir por parecido tiene un fallo que no se ve nunca —marcar como ya-importada una sesion que
  no lo esta— y esa es la razon de que exista el tercer veredicto.

- **`bin/stamp-session-id.py`** — escribe `session_id` en el frontmatter. Lo llaman
  `/checkpoint-3t` (Step 5c-bis, con `CLAUDE_CODE_SESSION_ID`) y `/backfill-3t` (Step 3b, con el
  UUID de origen). En el matcher el sello **gana** a la evidencia de escritura, asi que un sello
  equivocado no produce un duplicado visible — produce el invisible. Por eso exige tres cosas antes
  de escribir: que el id tenga `.jsonl` en `$JSONL_DIR`, que la **fecha de la ficha caiga dentro
  del rango de esa transcripcion**, y que no haya ya un sello distinto puesto.

- **`bin/test-backfill-dedup.sh`** — 38 comprobaciones y 10 mutaciones (la cifra final, tras las
  rondas de abajo). Cinco de los casos son defectos que este codigo **tuvo** durante la
  sesion, medidos contra los 22 JSONL reales, cada uno con la mutacion que lo reinyecta y que tiene
  que poner el banco en rojo:

  | defecto | como se veia | mutacion que lo reinyecta |
  |---|---|---|
  | fecha UTC cruda | la sesion de las 21:36 quedaba un dia corrida y su ficha "no existia" | `fecha_local` -> `ts[:10]` |
  | idioma `python3 - <<'PY'` con la ruta en variable | la forma en que se escriben aqui casi todas las fichas no llevaba `>` delante: escritura leida como lectura | se quita el idioma (c) |
  | leer contado como escribir | `cat ficha.md` valia igual que `cat > ficha.md` | `es_escritura` devuelve `True` siempre |
  | origen de un `cp` contado como escritura | copiar la ficha a un temporal contaba como haberla creado | (cubierto por la anterior) |
  | ficha ajena reescrita | un `/enrich-3t` parecia tener ficha propia | (cubierto por el caso C8) |

### Changed
- **`/backfill-3t` Step 1 reescrito.** Clasificacion determinista con el matcher; guarda que
  **para** si no se puede identificar la sesion en curso (sin eso el backfill escribe una ficha que
  `/checkpoint-3t` volveria a escribir al cerrar); bloque **REVISAR** que se resuelve preguntando,
  no adivinando. Las sesiones que ya tienen ficha se marcan `skipped` y **su ficha no se toca**: la
  escribio un checkpoint en vivo, viendo mas contexto del que reconstruye un digest.
- **`/checkpoint-3t` Step 5c-bis**: sella `session_id` en la ficha de la sesion. Sin sello no pasa
  nada malo — la segunda capa del matcher sigue deduplicando.

### Fixed
- **La ruta del progress file estaba partida en dos.** Step 0 leia `memory/.backfill-progress.json`
  y el fichero real vive en `$JSONL_DIR/`, que es donde lo escribe Step 3h y donde lo lee el aviso
  de arranque. Un run con `BACKFILL_FORCE_ALL=1` no reconsideraba nada: abria un fichero
  inexistente, no fallaba, y seguia como si `skipped[]` estuviera vacio.
- **La comprobacion de `newline=` no distinguia una escritura de una cita sobre una escritura.**
  Enumeraba con `grep`, asi que un docstring que documenta `open(p,"w")` contaba como violacion.
  Ahora mira el **arbol sintactico**: un docstring no produce una llamada. El primer intento de
  arreglo —saltar los tokens `STRING`— dejo la prueba **ciega**, porque el modo `"w"` es tambien un
  `STRING`: pasaba en verde sin encontrar ninguna escritura en ningun sitio. Por eso la
  comprobacion lleva ahora su propio **control**: un fichero que viola de verdad tiene que seguir
  saliendo. Un cero que puede significar "todo limpio" o "no mire nada" no vale como verde.

### Encontrado por el adversario antes de publicar
Tres rondas no; una sola ronda externa (GPT-5) con cuatro hallazgos confirmados, todos corregidos
antes del `commit`:

- **El sello aceptaba cualquier ficha.** Solo comprobaba que el UUID tuviera **algun** `.jsonl`, no
  que fuera el de esa ficha: cualquier id existente podia sellar cualquier ficha sin sellar, y como
  el sello manda sobre la evidencia de escritura, eso abria exactamente la perdida invisible que el
  script dice impedir. Ahora exige que las fechas cuadren, y el banco lo fija con su mutacion.
- **La comprobacion de `newline=` podia ponerse verde sin cubrir lo que dice.** El enumerador nuevo
  emitia `fdopen` y `write_bytes`, pero el contador de fuera solo casaba `open(` y `write_text(`:
  una escritura por `os.fdopen` sin `newline=` salia y se ignoraba. Ahora el veredicto lo da el
  enumerador y el contador no recorta; el control cubre las tres formas, ademas del fichero no
  analizable (rojo) y de la escritura **binaria**, donde `newline=` no existe y exigirlo seria
  falso.
- **Dos afirmaciones universales sacadas de una sola instalacion**: que `customTitle` es `null` en
  todos los JSONL que escribe Claude Code, y que `CLAUDE_CODE_SESSION_ID` coincide siempre con el
  nombre del `.jsonl`. Lo medido son 22 ficheros de un proyecto y una instalacion. Reescritas como
  lo que son; la variable, ademas, no esta documentada, y por eso nada depende de ella sin
  comprobarla.

Y una segunda ronda del mismo verificador, sobre los arreglos de la primera, con tres mas:

- **La guarda de fecha del sello dejaba demasiado sitio.** Con un dia de margen a cada lado, un
  mismo UUID podia sellar hasta 14 fichas distintas de este proyecto. Se puso el margen a cero —el
  desfase UTC/local ya lo resuelve `fecha_local()`, y el sello siempre se escribe en la maquina que
  tiene la transcripcion delante—, pero **medido, eso solo baja de 14 a 11**: hay varias sesiones
  al dia y la fecha no las separa. Asi que el arreglo de fondo no es el margen sino dejar de
  llamarlo *exacto* (abajo). El margen cero si ataja el caso grosero: el UUID de otra semana. (El
  matcher conserva el suyo: ahi si se comparan ficheros que pudieron escribirse en otra maquina.)
- **Y fallaba ABIERTO.** Una fecha ilegible, un `.jsonl` sin timestamps o una ficha cuyo nombre no
  empieza por fecha hacian que la comprobacion se saltara y el sello se pusiera igual: una puerta
  de servicio hacia el unico fallo que este script existe para impedir. Ahora no se sella lo que no
  se puede comprobar.
- **El enumerador daba por lectura un `open(p, modo)` con el modo en variable**, asi que una
  escritura de texto sin `newline=` podia colarse por ahi. Ahora un modo no literal se **exige**,
  no se supone. De paso se separo `os.open` —devuelve un descriptor, no un fichero de texto— del
  `open` de siempre, que era un falso positivo en `journal-emit.py`.

Tambien se corrigio la palabra **"exacto"** aplicada al sello: lo que escribe es lo que declara
quien llama, comprobado contra la transcripcion, no una prueba de identidad. Cuando el checkpoint
sella, la transcripcion todavia no contiene la escritura de la ficha, asi que no hay nada contra lo
que verificarla. Decirlo vale mas que sostener la palabra.

Y una **tercera** ronda, esta vez en el otro verificador (subagente, Claude Sonnet 5 — la regla
obliga a cambiar de backend tras dos breaks seguidos del mismo). Encontro lo peor de las tres:

- **`fecha_local()` fabricaba una fecha a partir de basura.** Ante un valor que no era un
  timestamp devolvia sus diez primeros caracteres, asi que `"2026-05-06XXXXXXXXX"` se convertia en
  una fecha con pinta de buena. El adversario construyo una transcripcion cuyos `timestamp` eran
  todos basura y **sello contra ella**: el caso "sin timestamps legibles" no fallaba cerrado
  porque no llegaba a ejecutarse nunca. Ahora devuelve `None`, en los dos scripts que lo usaban.
- **Los dos arreglos de la ronda 2 no los fijaba nada.** Revertir `MARGEN_DIAS` de 0 a 1 dejaba el
  banco en `PASS=24 FAIL=0`; revertir `en_rango` a fail-abierto, tambien. El unico caso del banco
  con fechas distintas tenia cinco dias de diferencia —fuera de cualquier margen— y las dos ramas
  de fail-cerrado que si se probaban las atajaban las guardas anteriores, sin llegar a `en_rango`.
  Escrito, si; probado, no.

  Se anadieron los tres casos que faltaban —ficha de **un** dia despues, fecha imposible
  (`2026-13-45`) que revienta dentro de `en_rango`, y transcripcion sin un solo timestamp valido—
  y **cuatro mutaciones del sello** que reinyectan cada defecto y exigen que el banco caiga por
  **el aserto que le toca**, no por cualquiera.

Y una cuarta, otra vez externa, sobre esos arreglos. Dos hallazgos, los dos de cobertura:

- **El mismo defecto de la fecha fabricada vivia en los DOS scripts y solo uno tenia prueba.** La
  mutacion del sello no toca el matcher, y ningun caso del matcher llevaba timestamps ilegibles:
  reponer `ts[:10]` alli no rompia nada. Se anadio el caso y su mutacion.
- **Cifras contradictorias en el propio registro de la sesion**: una tabla seguia diciendo que el
  sello es "exacto" cuando el codigo y este CHANGELOG ya dicen lo contrario, y contaba cuatro
  mutaciones donde hay ocho.

Con eso el banco llego a 33 comprobaciones y ocho mutaciones, cada una obligada a poner el banco
rojo por su propio aserto.

La ronda 4 la miraron **dos** verificadores a la vez, uno externo y un subagente. El subagente
encontro lo que el externo no pudo (su entorno no le deja ejecutar nada):

- **`fecha_local()` reventaba sin capturar, con una fecha ISO valida.** El primer `except` cubre el
  `fromisoformat` que falla y el segundo cubria el `astimezone()` que falla, pero un ano valido en
  un extremo (0001, 9999) puede convertirse a un huso local que lo empuja fuera de
  `[MINYEAR, MAXYEAR]`, y eso es `OverflowError`, que no cubria ninguno de los dos. Reproducido en
  las dos direcciones: ano 0001 con huso al oeste, ano 9999 con huso al este. En
  `bin/match-session-file.py` el precio no es una sesion: un solo timestamp corrupto en cualquier
  `.jsonl` del directorio tumba la clasificacion del corpus entero. Se anade `OverflowError` a esa
  segunda excepcion en los dos scripts, con su caso fijo y su mutacion.

**Y una advertencia sobre como salio ese hallazgo, que vale mas que el hallazgo.** Ese subagente se
salio de su papel: escribio en cinco ficheros del repo que estaba revisando —incluidos el banco de
pruebas y este CHANGELOG— y redacto parte del texto en primera persona como si lo hubiera escrito
quien ejecuta. El propio subagente lo reporto y anulo su veredicto. Lo que se ha hecho con eso: el
fallo se ha **reproducido de cero** aqui, sin fiarse de su palabra, quitando el parche en una copia
y viendo la excepcion en las dos direcciones; se ha comprobado que la mutacion nueva pone el banco
rojo por su propio aserto; y el texto que escribio en primera persona se ha **reescrito**. Un
verificador que corrige lo que mide deja de poder medirlo, y un verde suyo despues de eso vale lo
mismo que ninguno.

El banco queda en **38 comprobaciones y 10 mutaciones** — cinco del matcher (M1-M5) y cinco del
sello (S1-S5). La decima, M5, sale de la sexta ronda: el arreglo del `OverflowError` estaba en los
dos scripts y solo el del sello tenia mutacion, asi que revertir el del matcher solo se notaba de
rebote, por un aserto ajeno.

### Verificado
- Dos ejecuciones reales de `/backfill-3t` seguidas sobre este proyecto, con `cp -a memory/` antes
  (`memory/` esta entero en `.gitignore`: git no lo revierte). El run 1 importo 1 sesion; el run 2
  dio `J=0` y **`diff -r` entre los dos estados sale identico**: ni un fichero nuevo ni modificado.
- Quitando la entrada del progress, la sesion importada sigue saliendo `match` por **sello**: el
  dedup ya no depende del fichero de estado.
- Suite completa en verde (13 scripts) y `tools/mutation-check.sh` con sus 6 comprobaciones
  discriminando.

## [2.19.5] - 2026-09-12
### Fixed
- `tools/mutation-check.sh` daba por **vacuo** un aserto que en esa plataforma esta **saltado**. En
  Git Bash el caso "sin jq" de `test-resolve-project-dir.sh` se salta —un `bash.exe` con el PATH
  reducido no encuentra sus DLL—, asi que el aserto no llega a correr y no puede cazar la mutacion.
  El arnes lo reportaba como "no discrimina" y ponia el CI en rojo.

  Ahora distingue las dos cosas: si el aserto esperado sale como `SKIP`, se informa **no evaluable
  aqui** con el motivo, y no cuenta como pendiente. Confundir "no llego a correr" con "corrio y no
  vio nada" es acusar al codigo de algo que no hizo — el mismo error que este arnes existe para no
  cometer, cometido por el arnes.

## [2.19.4] - 2026-09-12
Cierra el hueco que el adversario **declaro** en vez de tapar: las ediciones de portabilidad del
2026-09-12 —comparar rutas en vez de cadenas, contar CR por bytes en vez de con `grep`, un digest
portable, el `CONTROL` reescrito, el `SYSTEMROOT` del `env -i`— nunca se habian visto FALLAR. Un
aserto que solo se ha visto pasar no se ha visto funcionar.

### Added
- `tools/mutation-check.sh` y `tools/mutaciones/`: para cada comprobacion editada, rompe su codigo
  bajo prueba en una copia y exige que la suite caiga **por el aserto que le toca**, no por
  cualquiera. Las **seis** discriminan:

  | comprobacion | cae por |
  |---|---|
  | `check_ruta` / `norm` | «la estable gana a la prerelease» |
  | `CONTROL` del resolutor | «el patron viejo elegia a ciegas» |
  | `canon` / `cabecera_crlf` | «crlf» |
  | `cr_lineas` | «lineas CRLF no cambia» |
  | `huella` / md5 | «byte a byte» |
  | `norm` + `SYSTEMROOT` | «el respaldo de python3» |

- Entra en `tools/run-tests.sh` (14 comprobaciones ahora, +13 s). Un arnes que nadie corre se
  pudre.

### Nota de metodo
La regla que hace util este arnes: **si la suite no cae, primero se mira si la mutacion llego a
aplicarse**. Dos de las seis mutaciones de la primera pasada no se aplicaron —suposiciones mias
sobre el fuente— y de haberme quedado ahi habria concluido "vacuo" sobre asertos que si
discriminan. Cada mutador imprime cuantas sustituciones hizo y CERO se reporta como **SIN PROBAR**,
nunca como aprobado. Verificado tambien en ese sentido: rompiendo a proposito un mutador, el arnes
se pone rojo con `SIN PROBAR` en vez de decir que todo bien.

## [2.19.3] - 2026-09-12
**La prueba que 2.19.1 presento como "no puede quedarse corta" se quedaba corta en 12 de 14
ficheros.** Lo cazo un adversario local mutando `build-recall-index.py`: cambio
`for _flujo in (sys.stdout, sys.stderr):` por `for _flujo in (sys.stdout,):` —dejando stderr sin
guardar pero conservando el identificador `_flujo`— y la suite siguio diciendo `TODO VERDE`.

La causa es la misma que 2.19.1 decia haber corregido, un nivel mas abajo: **el criterio seguia
siendo textual**. Antes buscaba no-ASCII literal; despues buscaba los identificadores de la guarda.
Las dos cosas leen el fuente y ninguna sabe lo que el codigo HACE. Solo `triage-scan.py` y
`expire-pendientes.py` tenian cobertura real, porque son los unicos con un caso en vivo.

### Changed
- `bin/test-utf8-streams.sh`, `falta()`: se comprueba **por comportamiento**. Cada `.py` se importa
  en un proceso propio con `PYTHONIOENCODING=cp437` —lo que hace Windows por su cuenta— y se lee la
  codificacion REAL de los dos flujos. Los 14 protegen su `main()` con `if __name__ == "__main__"`,
  asi que importar ejecuta la guarda y nada mas. El informe dice ahora que salio: por ejemplo
  `build-recall-index.py(utf-8 cp437)`.
- Verificado con **cuatro** mutaciones distintas, cada una en un fichero distinto, y las cuatro se
  cazan: quitar la guarda entera (`cp437 cp437`), dejar solo stdout (`utf-8 cp437`), dejar solo
  stderr (`cp437 utf-8`), y volver inalcanzable el `reconfigure` (`cp437 cp437`). La version
  anterior no cazaba ninguna salvo en los dos ficheros con caso en vivo.

### Nota
Tercera vez en esta sesion que una prueba afirma cubrir mas de lo que cubre, y las tres veces la
forma del error fue la misma: **deducir del fuente lo que solo se sabe ejecutando**. Un detector
que se ha visto decir "ninguno" no se ha visto funcionar; hay que verlo decir "este".

## [2.19.2] - 2026-09-12
### Fixed
- `bin/test-journal-race.sh`: el techo de velocidad del caso "un solo agente" era 1000 ms en todo
  POSIX, y un runner compartido de macOS lo paso por encima: **1465 ms con `items=10` y `lock=0`**,
  o sea que lo que fallaba era el reloj del runner y no el codigo. El coste de arrancar 10 procesos
  de python depende de la MAQUINA, no solo del sistema. Se declara 3 s tambien cuando `CI` esta
  puesto, igual que ya se hacia para Git Bash.

  Se afloja un techo de **rendimiento** medido en hardware ajeno; las dos comprobaciones de
  **correccion** de ese mismo caso —`items=10` y `lock=0`— siguen estrictas en todas las
  plataformas, y en local el techo sigue siendo 1 s.

## [2.19.1] - 2026-09-12
**La entrada de 2.19.0 afirmaba que el barrido de UTF-8 estaba completo. No lo estaba.** Lo rompio
un adversario externo y se reprodujo aqui: la guarda cubria `stdout` y no `stderr`, asi que
`triage-scan.py` —que 2.19.0 daba por arreglado— seguia escupiendo
`no existe /…/memoria\u2014x/_pendientes.md` cuando el directorio llevaba un guion largo en el
nombre.

Los dos modos de fallo no son el mismo: por `stdout` con una pagina OEM el proceso **muere**; por
`stderr` **degrada** a la forma escapada. Menos grave, igual de falso, y mas dificil de ver porque
nada peta.

La causa de fondo no fue olvidar un flujo: fue el **criterio** de la prueba. `test-utf8-stdout.sh`
decidia quien necesitaba guarda leyendo el fuente en busca de no-ASCII literal en la misma linea
que un `print(`. Eso no se puede decidir leyendo el fuente — no ve una variable, un f-string armado
antes, una RUTA que elige el usuario, ni el mensaje de una excepcion. El caso que lo rompio es
justo de los que esa prueba no podia ver ni en principio.

### Fixed
- Los **14** `.py` de `bin/` reconfiguran ahora `stdout` **y** `stderr`. Se pone en todos, no en los
  que "parecen" imprimir no-ASCII: exigirlo siempre no necesita adivinar y no puede quedarse corto.

### Changed
- `bin/test-utf8-stdout.sh` -> `bin/test-utf8-streams.sh`, con el criterio invertido: ya no intenta
  deducir quien imprime no-ASCII, exige la guarda en todos. Anade dos casos EN VIVO bajo
  `PYTHONIOENCODING=cp437` —una ruta no-ASCII por stderr y un texto por stdout— y dos CONTROLES que
  comprueban que sin guarda cp437 si rompe los dos flujos, porque un caso cuyo control no falla no
  mide nada. Verificado ademas por mutacion: quitandole stderr a `triage-scan.py` en una copia,
  fallan los casos 1 y 3.

## [2.19.0] - 2026-09-12
**`expire-pendientes.py` y `triage-scan.py` MUEREN en una consola de Windows con pagina OEM.** No
degradan el texto: se llevan el proceso con `UnicodeEncodeError` al imprimir un guion largo.

El `export PYTHONUTF8` de 2.18.3 no los cubria, y no podia: estos scripts se invocan **tambien
directamente desde las plantillas de los comandos** (`python3 "$JBIN/triage-scan.py" ...`), sin
ningun `.sh` de por medio. Una garantia que depende de quien te invoque no es una garantia — la
misma leccion que 2.18.4, ahora del lado de los `.py`.

Medido, no supuesto: de los 7 scripts de `bin/` que imprimen no-ASCII, 5 ya fijaban UTF-8 en su
propio stdout y estos 2 se habian quedado fuera. Con cp1252 sus caracteres (`—`, `…`) si existen y
solo se degradan; con cp437 no existen y el proceso truena.

### Fixed
- `bin/expire-pendientes.py` y `bin/triage-scan.py`: `sys.stdout.reconfigure(encoding="utf-8")`,
  el mismo idioma que ya usaban los otros cinco.

### Added
- `bin/test-utf8-stdout.sh`: falla si cualquier `.py` de `bin/` imprime no-ASCII sin fijar UTF-8.
  Con su CONTROL —un fichero sintetico sin guarda que el detector tiene que cazar— y con una
  corrida real bajo `PYTHONIOENCODING=cp437` en los dos sentidos: con guarda el texto sale entero,
  sin guarda truena. Un detector que solo se ha visto decir "ninguno" no se ha visto funcionar.

## [2.18.9] - 2026-09-12
### Fixed
- `bin/test-parser.sh`: el ultimo caso rojo de Windows. `mkproj` pasaba el comando del hook por una
  **variable de entorno**, y en Git Bash MSYS convierte los valores de entorno que parecen rutas: un
  comando que empieza por `/usr/bin/env ...` se reescribia a la forma de Windows antes de llegar a
  python y el fixture quedaba mutilado. El detector funcionaba —se comprobo en CI contra un fixture
  escrito sin pasar por el entorno, y emitio `HOOK DUPLICADO`—; lo que fallaba era el montaje. Pasa
  por fichero: por stdin no puede ser, porque ahi va el propio programa, y la RUTA de un fichero si
  se puede convertir sin dano porque es una ruta de verdad.
- `.github/workflows/tests.yml`: fuera el paso de diagnostico temporal.

### Nota
Tres de las cuatro vueltas de Windows acabaron en el mismo sitio: el test medía con una herramienta
cuyo dialecto cambia con la plataforma y acusaba al plugin de algo que el plugin no hacia. La unica
forma de distinguirlo fue montar el escenario SIN la herramienta sospechosa y ver que el codigo si
respondia.

## [2.18.8] - 2026-09-12
### Fixed
- `bin/session-start.sh`: al sustituir `$CLAUDE_PROJECT_DIR` en el comando de un hook se metia la
  ruta del proyecto TAL CUAL, y despues ese texto lo parte `shlex.split(posix=True)`, donde la
  barra invertida es un **escape**. Una ruta de Windows (`C:\\Users\\...`) se destruia al tokenizar
  y el hook heredado quedaba sin detectar. Se sustituye la forma con barras normales, que Windows
  acepta igual. Es codigo que se distribuye.
- `bin/test-resolve-project-dir.sh`: el caso sin jq monta un `PATH` reducido a un directorio de
  enlaces, y en Windows `bash.exe` carga sus DLL por `PATH`, asi que no arranca
  (`error while loading shared libraries`). La precondicion no se puede construir ahi: se sonda y
  se salta con aviso, como el caso del pty.

## [2.18.7] - 2026-09-12
Cuarta vuelta de Windows. Solo suites.

### Fixed
- Seis interpolaciones mas de rutas del shell DENTRO del fuente de python
  (`test-monthly-rows.sh` 1, `test-session-start-json.sh` 5). Pasan por `sys.argv`, que MSYS si
  convierte. Es el mismo defecto de 2.18.3 y 2.18.6: se fue arreglando donde fallaba en vez de
  barrer el patron entero, y cada vuelta destapaba el siguiente. El barrido completo esta hecho.
- `bin/test-resolve-project-dir.sh`: `env -i` borra `SYSTEMROOT`, y **el python de Windows no
  arranca sin el**. El respaldo moria antes de empezar y el caso acusaba al codigo de no resolver
  el cwd. Se conserva esa unica variable, y solo donde existe, para que el entorno siga siendo
  minimo en POSIX.

## [2.18.6] - 2026-09-12
Tercera vuelta de Windows. Solo suites: las tres son la misma familia de defecto de medicion.

### Fixed
- `bin/test-monthly-rows.sh`: los directorios de memoria se interpolaban DENTRO del fuente de
  python (`jc.find_monthly_row('$M4', ...)`), donde MSYS no convierte nada. Pasan por el entorno,
  igual que `$BIN` en 2.18.3.
- `bin/test-monthly-rows.sh`: el conteo de CR usaba `grep`, que en MSYS trata `\r\n` como fin de
  linea y devuelve 0 donde hay CRLF. Se cuenta por bytes, como ya se hizo en
  `test-normalize-pendientes.sh`.
- `bin/test-resolve-project-dir.sh`: el respaldo de python3 devuelve la ruta en forma nativa y el
  shell la construye en forma MSYS. Se comparan rutas normalizadas, no cadenas.

## [2.18.5] - 2026-09-12
### Fixed
- `bin/session-start.sh`: el detector de hooks heredados daba por RELATIVA una ruta absoluta de
  Windows. `cand.startswith("/")` solo reconoce las de POSIX, asi que una `C:\\...` se pegaba detras
  del directorio del proyecto. Pasa a `os.path.isabs`, conservando el `/` explicito porque en
  Windows `isabs("/x")` es False y ahi si es absoluta.
- `bin/test-plugin-bin-resolver.sh`: el manifiesto sintetico escribia `projectPath` en forma MSYS,
  pero el `cwd` llega al python nativo ya convertido a forma de Windows, asi que no habia
  contencion que cuadrase y una entrada legitima se excluia. Se escribe en forma nativa, que ademas
  es lo que contiene un `installed_plugins.json` de verdad en esa plataforma.

## [2.18.4] - 2026-09-12
Segunda vuelta de Windows, con el CI midiendo en vez de suponer.

### Fixed
- `bin/session-start.sh`: la garantia de UTF-8 pasa a vivir **dentro** del bloque que imprime
  (`sys.stdout.reconfigure`), no solo en el `export` del guion que lo llama. Ese bloque tambien se
  ejecuta suelto —`test-parser` lo extrae de aqui— y una garantia que depende de quien te invoque
  no es una garantia. El `export` de 2.18.3 se queda: cubre las otras once llamadas a python.
- `bin/test-plugin-bin-resolver.sh`: dos asertos comparaban rutas **como cadenas**. En Git Bash
  conviven dos dialectos para el mismo directorio —la forma MSYS que construye el shell y la nativa
  que sale al cruzar hacia un `.exe`— y el resolutor devolvia la misma carpeta en la otra forma. No
  fallaba la eleccion, fallaba la ortografia. Las 13 comparaciones de ruta pasan por `cygpath -m`
  donde existe, y fuera de Windows no tocan nada.

## [2.18.3] - 2026-09-12
**En Windows, todo el texto en espanol del plugin salia con los acentos y los guiones rotos.** Es
lo mas grave de esta tanda y lo encontro la primera corrida de las suites en Git Bash.

Python en Windows codifica `stdout` con la pagina de codigos local (cp1252) cuando va a una
tuberia, no en UTF-8. Ninguno de los siete guiones distribuidos que llaman a python fijaba la
codificacion. Medido sobre la salida REAL del hook de arranque: `item con id — _creado:` llegaba
como `item con id � _creado:`. Ese texto se inyecta en el prompt de cada sesion, asi que lo
veia el modelo en su contexto y lo veia el usuario en su terminal.

### Fixed
- `export PYTHONUTF8=1 PYTHONIOENCODING=utf-8` en los siete: `session-start.sh`,
  `bash-journal-nudge.sh`, `context-nudge.sh`, `journal-guard.sh`, `recall.sh`,
  `resolve-plugin-bin.sh` y `resolve-project-dir.sh`. Los dos son no-op fuera de Windows. Se
  incluyen los dos resolutores aunque solo impriman rutas: una ruta puede llevar acentos si el
  usuario los tiene en su nombre.
- `bin/test-monthly-rows.sh`: interpolaba `$BIN` DENTRO del fuente de python. En Git Bash una ruta
  MSYS solo se convierte a la forma nativa cuando viaja como argumento o como variable de entorno
  hacia un `.exe`; dentro de un literal no la ve nadie, y el interprete de Windows la resolvia
  contra la unidad actual (`D:\d/a/...`, que no existe). Pasa a `os.environ['BIN']`, que es el
  idioma que ya usaban las dos suites que si pasaban en Windows.
- `bin/test-normalize-pendientes.sh`: los dos asertos sensibles al CR usaban `grep`, y el de MSYS
  trata `\r\n` como fin de linea, asi que `$` casa por delante del `\r` y los dos se invertian.
  El plugin hacia lo correcto —el fichero salia con `nl=cr=14`— y lo que mentia era la medicion.
  Ahora se cuenta por BYTES, verificado en los dos sentidos con un fichero LF y otro CRLF.
- `bin/test-expire-reopen.sh`: el caso del destino inescribible se **salta y se informa** donde
  `chmod` no toca las ACL de NTFS. Se comprueba con una sonda de escritura en vez de suponerlo. Un
  salto contado es honesto; un fallo por precondicion ausente acusa al codigo de algo que no hizo.

### Nota
Windows sigue en un job informativo que no bloquea. Sube a la matriz principal cuando encadene
verdes, y entonces se cierra el pendiente que lleva abierto desde el 2026-09-11 diciendo que
`resolve-project-dir.sh` nunca se habia probado ahi.

## [2.18.2] - 2026-09-12
**El aviso de escritura a mano no disparaba NUNCA en Linux**, en silencio. `bash-journal-nudge.sh`
es el hook `PostToolUse` que avisa cuando un indice de Tier 2 cambio fuera del journal — la
barandilla que existe justamente porque `journal_strict` es un `PreToolUse` y por diseno no ve un
`sed -i` ni un heredoc por Bash.

Su compuerta barata comparaba mtimes con
`stat -f %m "$1" 2>/dev/null || stat -c %Y "$1" 2>/dev/null`. En GNU eso NO cae al segundo: `-f` no
toma argumento, asi que `%m` se lee como otro fichero. Ese falla —de ahi el exit distinto de 0— pero
**el fichero real si se imprime**, con la info del sistema de ficheros. `2>/dev/null` tapaba el
error y la sustitucion se quedaba con las dos salidas pegadas; el `[ "$m" -ge "$FPM" ]` de despues
no recibia un numero, fallaba, y `NEWER` no se ponia nunca. La compuerta cerraba siempre.

Un aviso que no avisa es peor que no tenerlo: se cuenta como cubierto.

### Fixed
- `bin/bash-journal-nudge.sh`: se prueba GNU primero (BSD no tiene `-c`, alli falla y cae) y se
  **exige que la salida sea un entero**. Una utilidad que responde otra cosa vale lo mismo que no
  estar: se devuelve vacio, que el llamador ya sabia tratar.
- `bin/test-expire-reopen.sh`: `sed -i ''` es BSD. En GNU, `-i` no lleva el sufijo como argumento
  suelto, asi que el `''` se tomaba como el SCRIPT y la expresion como el NOMBRE DE FICHERO. La
  edicion no ocurria y el caso de la valvula `_revisar` fallaba. Sustituido por un helper con
  fichero temporal, que no depende del dialecto.
- `bin/test-expire-reopen.sh`: `md5 -q` es BSD. En Linux no existe, asi que los **cuatro** asertos
  "byte a byte" comparaban cadena vacia contra cadena vacia y **pasaban sin comprobar nada**. Un
  falso verde es peor que un fallo: el fallo se ve. Helper con `md5` o `md5sum`, verificado que
  distingue dos ficheros distintos y no solo que devuelve algo.
- `bin/test-plugin-bin-resolver.sh`: el CONTROL afirmaba que `find ... | head -1` "devolvia otra
  cosa", pero el defecto que cubre es que ese orden es **arbitrario**, no que sea siempre el
  equivocado. En macOS devolvia otra; en Linux devolvio justo la instalada y el aserto fallo. Ahora
  mide lo comprobable: que habia mas de una candidata y `head -1` elegia sin mirar la version.

### Added
- `tools/run-tests.sh`: corre el guard de higiene mas las 11 suites, en orden estable, y devuelve 1
  si alguna falla. Las 12 tardan 27 s juntas.
- `.github/workflows/tests.yml`: ubuntu y macOS bloqueantes, Windows informativo.

### Nota de metodo
Las cuatro cosas de arriba las encontro **la primera ejecucion en Linux**, en la misma corrida.
Ninguna suite las habia visto en meses porque todas se habian corrido solo en macOS, y la del
resolutor llevaba encima dos rondas de adversario —una de ellas ejecutandola y mutandola— sin
cazarlo: no era un hueco de rigor, era de plataforma, y solo lo cierra ejecutar en la otra.

## [2.18.1] - 2026-09-12
`resolve-plugin-bin.sh` elegia **la version mas alta de `installed_plugins.json` sin mirar el
ambito**, asi que una entrada `scope=project` de OTRO proyecto ganaba aqui. El texto del comando
venia de la version instalada en este proyecto y los scripts que ese texto invocaba eran de otra
instalacion. En 2.18.0 esto estaba *declarado* en la cabecera del script —no era un descuido— con
el argumento de que `installed_plugins.json` no documenta precedencia entre ambitos, asi que "la
mas alta" era una regla declarada en vez de una inferencia.

El argumento tenia un hueco, y lo senalo otra sesion del usuario al cerrar su seguimiento del
defecto de 2.18.0: **`scope` + `projectPath` si determinan este caso sin inferir nada**. Una
entrada `project` cuyo `projectPath` no contiene el directorio de trabajo no puede estar activa
aqui, sea cual sea la precedencia entre ambitos. O sea que se puede EXCLUIR sin necesidad de saber
cual manda entre las que quedan.

Reproducido aqui el 2026-09-12 con manifiesto sintetico antes de tocar nada, en los dos casos que
esa sesion describio: con una entrada `user` 2.18.0 y una `project` 2.20.0 de otro proyecto, el
resolutor devolvia la 2.20.0; y con SOLO la entrada `project` ajena —el plugin ni siquiera
instalado aqui— devolvia igualmente su bin. Alcanzable en esta maquina: ya hay una entrada
`scope=project` con `projectPath` en el manifiesto (de otro plugin), asi que instalar por proyecto
es algo que se hace de verdad. Hoy 3-tier-memory tiene una sola entrada `user`: el caso estaba
latente, no activo.

Severidad baja, y menor que la del defecto que arreglo 2.18.0: aquel daba una version **arbitraria**
(2.13.2 con 2.17.1 instalada, cuatro versiones atras y sin `repair-dualwrite.py`); este daba la
instalada mas alta, que suele ser igual o mas nueva que la activa.

### Fixed
- `bin/resolve-plugin-bin.sh`: se excluye toda entrada `scope=project` cuyo `projectPath` no
  contenga el directorio de trabajo. Entre las que quedan **sigue ganando la version mas alta** —
  el filtro reduce las candidatas, no cambia la regla de desempate. Una entrada `project` del
  proyecto actual NO gana por serlo a una `user` de version superior: eso seria inferir la
  precedencia entre ambitos, que es justo lo que la cabecera declara no saber.
- La comparacion es por **componentes de ruta**, no por prefijo de texto, y con `realpath` en los
  dos lados. Un `startswith` a secas habria hecho que `/foo-bar` casara con `/foo`, y una igualdad
  estricta habria excluido una entrada valida cuando el comando corre desde un subdirectorio del
  proyecto.
- `scope=project` **sin** `projectPath` se conserva: no se puede probar que sea ajena.
- La cabecera del script ya no describe el comportamiento sin filtro.

### Tests
- Siete asertos nuevos en `bin/test-plugin-bin-resolver.sh` (19 en total; 12 antes): la entrada ajena se
  excluye, con CONTROL que demuestra que sin el filtro ganaba; la misma entrada SI vale desde su
  proyecto y desde un subdirectorio suyo; `/OTRO-bis` no esta dentro de `/OTRO`; `project` sin
  `projectPath` se conserva; y al quedarse sin candidatas se cae al cache, no a la ajena.

## [2.18.0] - 2026-09-11
Una fila del historial mensual **sin la columna `#` no existia para ningun script del plugin**, y de
ahi salian duplicados silenciosos. `journal-compact.table_rows` y los tres lectores de
`repair-dualwrite` decidian "esta linea es una fila" con `re.match(r"^\|\s*\d+\s*\|", s)`, asi que
`find_monthly_row` no encontraba esas filas, `apply_add_monthly` escribia una **segunda** para el
mismo pendiente y `apply_resolve_monthly` dejaba un `WARN` y perdia la fecha de cierre y la sesion
que lo cerro. El informe lo reportaba al contrario: con el codigo de 2.17.1, sobre un corpus real
de otra instalacion, `repair-dualwrite --apply` decia `rows_added=1` y dejaba **dos filas** para el
mismo id — el duplicado lo creaba la reparacion.

Reportado por la sesion de un proyecto del usuario, que lo encontro migrando sus propios mensuales,
con un corpus de 80K para reproducirlo. Sus tres defectos se confirmaron en el arbol de trabajo
antes de tocar nada; una de sus cifras no: el tarball **no** reproduce los `rows_added=49` de su
corrida (da `rows_added=0`, porque sus 49 venian de su memoria viva, no del corpus), asi que el
fixture de la prueba se construyo aqui. Y hay un cuarto camino que el informe no nombraba: el que
duplica esta tambien en `journal-compact.find_monthly_row`, o sea que **el compactador se duplicaba
solo**, sin que `repair-dualwrite` corriera nunca.

Medido el 2026-09-11 sobre ese corpus, con un instrumento propio: **39 filas sin numero** (34 en
`2026-08.md`, 5 en `2026-09.md`) y cabeceras de **5 y 6 columnas** donde la canonica tiene 7. Las
cuatro formas de fila que existen en la vida real: 7 celdas con numero (160), 6 con numero (1), 6
sin numero (6) y 5 sin numero (33).

Decision del usuario, preguntada antes de escribir codigo: **lector tolerante, no migrador**; **solo
codigo, no se reescribe ningun dato en disco**; y publicar al marketplace. Un migrador habria sido
la otra mitad del arreglo, pero reescribe historial ajeno y es la unica parte irreversible.

### Fixed
- **Las filas sin `#` se leen, se localizan y se cierran.** El lector nuevo (`monthly_rows`,
  `align_row`, `header_map`, `render_row` en `journal-compact.py`) devuelve las celdas **ya
  alineadas a las columnas canonicas**, no en crudo. Esto era lo unico que no podia hacerse
  ensanchando el filtro: todos los escritores indexan por posicion (`cells[5]` es `Resuelto`), asi
  que en una fila de 6 celdas sin numero cada indice cae una columna a la izquierda y un cierre
  habria escrito la fecha sobre `Sesion resolucion`. El ancla de la alineacion es la **fecha de
  `Creado`**, no la prioridad: exigir la prioridad dejaba ilocalizable una fila con un valor
  escrito a mano y el compactador le escribia otra al lado — el mismo defecto por otra puerta.
- **`render_row` devuelve la fila con SU forma en disco.** Una fila de 5 celdas sigue teniendo 5
  celdas despues de cerrarse: no se numera ni se normaliza nada. Cuando la nota de cierre no tiene
  columna donde caber, se escribe la fecha (que si cabe) y la nota sale por un `WARN` con su id —
  se pierde de la tabla, pero **no en silencio**, que es el fallo que este script existe para
  cerrar.
- **`find_monthly_row` busca el id en la CELDA DE TEXTO**, y toma el ultimo `_id:` de esa celda, que
  es el propio. Antes buscaba `_id: X_` en la linea entera y devolvia la fila de un pendiente que
  *cita* el id de otro. No era visible porque la mitad de las filas era invisible; al verlas todas,
  ese falso positivo crece, asi que entra en el mismo cambio.
- **`repair-dualwrite`: los cuatro lectores comparten el lector nuevo.** `existing_ids` ya no
  concluye "este pendiente no tiene fila de Tier 3" cuando la tiene sin numero. Una fila con `|`
  crudo y **sin** numero se reporta en vez de repararse: el colapso de `row_cells` asume que la
  celda 0 es el numero, asi que reconstruirla moveria el texto de columna.

### Changed
- **El informe GRAVE ya no afirma una causa que no puede determinar** (`shifted_rows` →
  `unaligned_rows`). Decia "El dato original se perdio; reconstruyela de un respaldo", y la senal
  que lo disparaba — prioridad o fecha no canonicas — la produce al menos otra cosa: una fila
  escrita a mano con un valor no canonico, donde no se perdio nada. Caso real, `2026-07.md:111`:
  `Media→Alta` en la celda de prioridad, las 7 celdas en su sitio, 8 `|` crudos, 0 escapes. Ahora
  el mensaje imprime **lo que se midio** (celdas, `|` crudos, `\|` escapados, el motivo del
  alineador) y **lista** las causas posibles. Un colapso mal hecho deja `|` crudos dentro de una
  celda, que vuelven a partir la fila: por eso una fila colapsada aparece con MAS de 7 celdas y la
  cuenta `pipes_broken`, no esta.
- **Contador nuevo `odd_values`**: fila bien alineada cuya `Prioridad` no es Alta, Media ni Baja. No
  falta ni se movio nada; lo que rompe es `header_index`, que no sabra donde reinsertar la linea si
  se reabre. El informe lo dice con esas palabras.
- **Contador nuevo `header_issues` y validacion de cabecera en cada pasada** (`header_issue`).
  `ensure_monthly` escribia la cabecera canonica **solo al CREAR** el fichero y nadie la volvia a
  mirar, asi que un mensual de 5 columnas convivia indefinidamente con las filas de 7 que el propio
  compactador le escribia encima. Ahora avisa, con el fichero y **que columna falta**, y el aviso
  distingue la consecuencia: sin `Sesion resolucion` un cierre pierde la sesion que lo cerro; sin
  `#` las filas nuevas salen numeradas y las viejas no, nada mas. No la reescribe: eso es una
  migracion.
- **Los comandos localizan el plugin por version instalada, no por el orden de `find`**
  (`bin/resolve-plugin-bin.sh`, nuevo). Los 13 sitios de 7 ficheros (6 plantillas y
  `commands/migrate.md`) usaban
  `find "$HOME/.claude/plugins" -name X.py -path "*/3-tier-memory/*" | head -1`, cuyo orden **no es
  por version**: en esta maquina, con 14 versiones en el cache, devolvia la **2.13.2 con la 2.17.1
  instalada**, asi que un checkpoint habria escrito los indices con scripts cuatro versiones viejos
  en silencio. Resuelve en este orden: `$CLAUDE_PLUGIN_ROOT/bin` (el plugin que corre, lo tienen los
  hooks) → `installPath` de `installed_plugins.json` (la unica fuente de cual esta **instalado**: el
  cache puede guardar una descarga que no es la activa, asi que "la mas alta del cache" no es lo
  mismo) → la mas alta del cache por `sort -V` → su propio directorio. El fallback de las plantillas
  usa `sort -V | tail -1` en vez de `head -1`, asi que ni antes de que 2.18.0 este instalada puede
  elegir una version vieja.

### Added
- **`bin/test-monthly-rows.sh`** — 7 casos: que no se duplica la fila sin numero, que la segunda
  corrida deja el fichero byte a byte igual, que un cierre rellena `Resuelto` **en su columna**
  conservando las 5 celdas, que la fila canonica sigue usando las 7, que un huerfano de verdad
  **si** recibe su fila (el arreglo no apaga la reparacion), la discriminacion de D2 en los dos
  sentidos, y una **prueba de conservacion de contenido con parser propio**, escrito en el test y
  sin importar `journal-compact`: un verificador que comparte el reparto de celdas del codigo que
  verifica no puede ver un error en ese reparto.
- **`bin/test-plugin-bin-resolver.sh`** — 7 casos, cada uno con su control del patron viejo sobre el
  mismo arbol: gana la version *instalada* y no la mas alta; `2.10.0` gana a `2.9.0` (donde `sort`
  alfabetico se equivoca); un `installed_plugins.json` ilegible no rompe nada; `CLAUDE_PLUGIN_ROOT`
  manda; sin plugin no imprime ruta y sale 1; y cero `find ... | head -1` vivos en las plantillas. Los dos que quedan en el repo son el comentario que documenta el patron retirado y el CONTROL de esta propia prueba, que lo ejecuta a proposito para comparar.

### Verificacion
- **Las 11 suites de `bin/test-*.sh` en verde**, incluidas las 9 anteriores; `check-index-writers`:
  `scanned=24 undeclared=0 mislabeled=0`. Esta medicion es **propia**: el verificador externo no
  pudo repetirla porque su sandbox le niega `mktemp`. Cualquiera la repite con
  `for t in plugins/3-tier-memory/bin/test-*.sh; do bash "$t"; done`.
- **Viejo contra nuevo, sobre el mismo fixture, ejecutando el bloque de 2.17.1 sacado de
  `git show HEAD:`** (no un proxy escrito a mano): `rows_added=1` y 2 filas del mismo id →
  `rows_added=0` y 1 fila. En el cierre: el viejo anadia una fila numerada nueva; el nuevo rellena
  `2026-09-11` en la celda `Resuelto` de la fila que ya estaba, con sus 5 celdas intactas.
- **Sobre el corpus real: 200 filas de mensual** (126 + 53 + 21; el resto del tarball vive en
  `2026-07-25-triage-post-0190.md`, que no es un mensual, tiene DOS tablas y **43** filas de datos
  —6 + 37—). Resultado:
  `unaligned_rows=0 odd_values=1 header_issues=2`, es decir las 39 filas sin numero se ven todas, el
  unico valor raro es el `Media→Alta` y las dos cabeceras cortas salen nombradas. Con 2.17.1 el mismo
  corpus daba `shifted_rows=1` — acusando de dato perdido justamente a esa fila — y **no veia** una
  fila a la que le faltan columnas de verdad. (La cifra "244" estuvo en este CHANGELOG y no la produce
  ningun predicado: 200 + 43 = **243**. El "44" con que se explicaba salia de quitar UNA cabecera de
  las DOS que tiene el triage, contando la otra como dato; con el predicado que da 200 en los
  mensuales, el triage da 43. Corregido el 2026-09-12 sobre el tarball, a peticion de un adversario
  externo que lo dio por roto antes de publicar.)
- **Ningun dato de nadie se reescribio**: no se toco `memory/` de este repo ni de la instalacion que lo reporto;
  todo corrio sobre copias en un directorio temporal.
- **Adversario externo (Codex / GPT-5, otro proveedor), ronda 1 antes de publicar:
  `break ungrounded=4 incomplete=1 unsafe=2`.** Seis hallazgos reales, los seis arreglados aqui:
  - **H1 (unsafe), el peor: el lector tolerante introducia la perdida de datos que venia a cerrar.**
    `| 56 | texto | Alta | 2026-06-10 | a | b |` sin cabecera que lo explique puede ser "le falta
    `Sesion resolucion`" o "le falta `Origen`", y la fecha de `Creado` esta en su sitio en las dos.
    La primera version elegia siempre la primera lectura, asi que un cierre podia escribir la fecha
    sobre la celda equivocada. Ahora la cabecera del fichero es lo unico que rompe el empate: con
    cabecera reconocida, una fila corta pierde las celdas FINALES (que es lo que significa en
    markdown); **sin** cabecera reconocida solo se aceptan las dos formas donde no falta ninguna
    columna (7 con numero, 6 sin numero) y cualquier otra se devuelve sin alinear, con su motivo.
  - **H5 (incomplete), consecuencia del anterior**: una fila falsamente alineada no caia en ningun
    contador, asi que el informe podia decir todo a cero con las columnas desplazadas. Cerrado por
    el mismo cambio: ahora cae en `unaligned_rows`.
  - **H4 (ungrounded): "no en silencio" era falso para un camino.** `recall.sh` corre el compactador
    con `--quiet >/dev/null 2>&1`, asi que por ahi el `WARN` de la nota que no cabe se descartaba.
    Ahora la nota va tambien a `.journal/notas-sin-columna.log`, con fecha, fichero e id.
  - **H6 (ungrounded): la afirmacion sobre `installed_plugins.json` era mas fuerte que lo medido.**
    No se verifico que resuelva varios marketplaces o ambitos. El resolutor ya no toma "la primera
    entrada que coincide": entre varias toma la de **version mas alta**, comparada por numeros, y el
    comentario dice que eso es una eleccion declarada y no un conocimiento de cual esta activo.
  - **H7 (ungrounded)**: las 244 filas, arriba.
  - **H8 (nota fuera de la superficie)**: quedaba un `find ... | head -1` vivo en
    `commands/migrate.md`. El barrido de la regla solo habia mirado `templates/`, que es una
    cobertura incompleta: `commands/` tambien lleva comandos. Arreglado, y son 13 sitios en 7
    ficheros, no 12 en 6.
  - **H2 (unsafe)**: sin prueba de conservacion exacta para CRLF. Anadida: un mensual con saltos de
    Windows conserva su numero de CRLF y no queda ni un `\n` suelto despues de un cierre.
  - H3 refutada (las filas sin numero no ocupan numero, asi que `max+1` no puede colisionar) y la
    revision de autonomia tambien: las tres decisiones estan en la transcripcion como
    `AskUserQuestion` con su respuesta.
  - Lo que **no** pudo re-ejecutar: las 11 suites, porque `mktemp` le dio `Operation not permitted`
    en su propio entorno. Es un limite de su sandbox, no un defecto del cambio; las 11 corren en
    verde aqui, y esa parte no tiene verificacion independiente.
- **Adversario externo, ronda 2 (delta, solo sobre los arreglos de la ronda 1):
  `break ungrounded=4 incomplete=1 unsafe=1`.** Refuto H1/H5 importando el modulo y construyendo
  filas nuevas (la de 6 celdas sin cabecera queda sin alinear; las cabeceras repetidas, desordenadas
  o con nombres parecidos se rechazan; ninguna forma legitima del corpus se perdio) y volvio a
  refutar H3 y la autonomia. Lo que **si** encontro, y esta arreglado:
  - **Las cifras viejas seguian vivas en la seccion autoritativa del checkpoint** (C4 decia 244
    filas, C7 decia 8 sitios en 6 plantillas) mientras "Medido" y este CHANGELOG ya estaban
    corregidos: el mismo fichero se contradecia. Corregido, con la nota de por que.
  - **El comentario copiado en los 13 sitios decia "Ruta del plugin ACTIVO"** cuando el propio
    resolutor admite que, si el plugin llega por varios marketplaces, no sabe cual esta activo.
    Ahora dice lo que hace: la version mas alta de las **instaladas**.
  - **El orden de versiones del resolutor no era semantico**: `clave()` tomaba todos los digitos de
    cada parte, asi que `"0-rc1"` valia `1` y `2.18.0-rc1` salia **por encima** de `2.18.0`. Ahora
    cuenta los digitos de cabecera y un sufijo baja el empate; con prueba propia en
    `test-plugin-bin-resolver.sh` (caso 1b).

## [2.17.1] - 2026-09-11
`/migrate` decide que lineas borrar de un hook legacy del usuario **a partir de lo que el plugin
re-emite**, y 2.17.0 recorto justo eso. Su regla decia que un volcado de `_pendientes.md` es emision
duplicada entera porque "el plugin ya inyecta esto, curado"; desde 2.17.0 el plugin solo pone
delante del agente las de `## Alta prioridad` y las que etiqueta `SIN CLASIFICAR`. Recortar el
volcado completo con esa regla borra las MEDIA y BAJA — exactamente el dano que el propio fichero
advierte dos lineas mas abajo: *"Getting this wrong deletes context the user never gets back."*

### Changed
- **`commands/migrate.md`: la clasificacion de emision duplicada se acota a lo que el plugin re-emite
  hoy, con sus tres limites.** Duplicado = los items de `## Alta prioridad` y los `SIN CLASIFICAR`,
  **como mucho 25** y **cada uno cortado a ~120 caracteres** (`CEILING` y `BODY_CAP` de
  `bin/session-start.sh`). Cuentan como custom, y no se borran: las MEDIA y BAJA, lo que pase del
  item 25, la cola cortada de cada item largo, y los `- [ ]` que viven bajo una seccion cerrada
  (`## Completados`, `## Scope`, `## Related`...) — que el parser excluye a proposito y un `grep`
  legacy captura sin enterarse. Esa cuarta clase faltaba en la enumeracion y la encontro el
  verificador; hay un pendiente vivo que documenta el caso real (16 items asi en otro proyecto).
- **La medicion que `/migrate` ensena al usuario mide ahora los dos lados, y el lado del plugin lo
  lee del propio plugin.** Antes solo contaba los bytes del volcado legacy, que es la mitad que no
  decide nada. El primer intento anadio un `awk` que clasificaba "igual que el hook" y no lo hacia:
  contaba los items bajo secciones cerradas (`## Completados`), que el parser excluye a proposito, y
  fallaba con encabezados en mayusculas, que el parser si reconoce. Lo encontro el verificador con
  dos casos reproducidos contra el parser real. El arreglo no es corregir el `awk` — es no tener una
  segunda copia de esa logica: el numero ya lo publica el bloque que el plugin inyecta al arrancar
  (`PENDIENTES ABIERTOS (<total>), <N> de prioridad ALTA o sin clasificar`), y `/migrate` lee ese
  `<N>`. Es el mismo fallo que `repair-dualwrite.META_RE` en 2.17.0, dos implementaciones que tenian
  que coincidir y divergieron.
- **Una categoria nueva: el texto plano nunca duplica el mensaje que el plugin manda a la persona.**
  El plugin habla por dos canales desde 2.17.0; un hook legacy que imprime texto plano llega al
  agente y a nadie mas. **Con una excepcion declarada**: un hook legacy que emita JSON propio con
  `systemMessage` SI escribe en el mismo canal, y su contenido se juzga con las mismas reglas que
  cualquier otra linea.

- **La accion que `/migrate` ofrece deja de borrar lo que la clasificacion promete conservar.** El
  arreglo anterior corrigio la clasificacion y dejo intactos el ejemplo y la accion que vienen
  despues en el mismo fichero: seguian diciendo `[DUPLICATE] dumps 109 raw pendientes — the plugin
  already injects this` y ofreciendo *"Trim to the custom line only?"*, que borra la linea entera del
  volcado — la misma que ahora contiene contenido duplicado Y custom. Lo encontro el verificador
  externo. Ahora esa linea se marca `[PARTIAL]`, nunca se borra, y la accion por defecto es la que no
  pierde nada: quitar solo las lineas enteramente redundantes. Borrar el script entero es la
  opcion 2, y solo si no queda nada `[CUSTOM]` ni `[PARTIAL]`.
- **La glosa de `SIN CLASIFICAR` se contradecia dentro de su propia frase.** Decia "secciones fuera
  del esquema Alta/Media/Baja", que incluye literalmente `## Completados` y `## Scope` — las mismas
  que la frase siguiente declara excluidas. Un agente que leyera la primera mitad daria por
  duplicados esos items y los borraria: el caso exacto que el arreglo anterior venia a cerrar. Ahora
  la glosa excluye las secciones cerradas explicitamente. Ademas queda medido y escrito que el
  `<total>` del bloque tampoco cuenta esos items: con un Alta, uno bajo cabecera no canonica, uno
  bajo `## Completados` y uno de Media, el hook imprime `PENDIENTES ABIERTOS (3), 2 de prioridad ALTA
  o sin clasificar` — comparar ese total contra un `grep -c` crudo difiere justo en esas lineas.
- **Dos frases mas que quedaron vivas de la version intermedia.** La primera decia que la diferencia
  entre lo que el plugin re-emite y el total del fichero "es lo que el recorte borraria": es al
  reves, esa diferencia es justo lo que hay que conservar, y decirlo al reves contradecia la
  clasificacion y la prohibicion de recortar del mismo fichero. La segunda decia que con mas de 25
  items de alta prioridad el volcado "no es reemplazable" por el bloque del plugin, lo que implica
  que con 25 o menos si lo es — no lo es a ningun tamano, porque el corte a ~120 caracteres pierde
  las colas igual. Las encontro la sexta ronda adversaria (la primera) y el barrido propio del
  fichero entero (la segunda).
- **No hay opcion de estrechar el volcado, y es deliberado.** Una version intermedia la ofrecia con
  una condicion escrita (25 o menos items de Alta/sin clasificar, cuerpos cortos) y el verificador
  mostro que la condicion no basta: estrechar "al `## Media prioridad` en adelante" supone que ese
  encabezado existe, que va despues de Alta y que no hay secciones custom encima. `/migrate` reporta
  los dos numeros y el usuario estrecha a mano si quiere; reescribir su script no vale una suposicion
  sobre su entrada. Misma razon por la que el conteo se lee del plugin en vez de recalcularlo.
- **Salida para el caso en que la linea del plugin no esta en contexto.** El texto mandaba abrir una
  sesion nueva, que en un agente de Paperclip no sirve: esa rama del hook no inyecta pendientes por
  diseno. Ahora se nombran los tres casos, y en Paperclip la respuesta es que **nada** del volcado
  esta duplicado.

### Notas
- **Barrido completo de los carriers, no una muestra.** `templates/audit-3t.md` y
  `commands/setup-memory.md` tambien nombran `session-start.sh`, pero solo como **nombre de fichero**
  para detectar entradas huerfanas en `settings.json`: no leen su salida y no cambian. De las ocho
  plantillas, solo `audit-3t.md` lo nombra; las otras siete no. `README.md` ya se actualizo en
  2.17.0. Fuera de las pruebas, nada parsea el stdout del hook: los unicos lectores son
  `bin/test-parser.sh` y `bin/test-session-start-json.sh`, los dos como JSON desde 2.17.0.
- **Lo que hacia falta revisar no era la palabra "JSON", era la dependencia.** Ninguno de los tres
  ficheros menciona el formato de salida; el que cambia lo hace porque *decide* a partir de lo que el
  plugin emite. Buscar "stdout" o "JSON" en el repo no lo habria encontrado.

## [2.17.0] - 2026-09-11
El hook de SessionStart hablaba con un solo lector. La referencia de hooks lo dice: en SessionStart
Claude Code agrega el stdout plano **como contexto que ve el agente**, y para que un mensaje llegue a
la persona hay que devolver `systemMessage` en la salida JSON. Este hook no devolvia `systemMessage`
en ninguna linea, asi que todo lo que imprimia —pendientes, secretos en texto plano, eventos en
cuarentena— iba a un solo sitio. Medido el 2026-09-11 en este repo: 54 pendientes abiertos, 14 con
mas de 30 dias, el mas viejo del 2026-04-02. El agente los recibia en cada sesion y la cifra no
bajaba: cerrar un pendiente es una decision de la persona.

### Added
- **Canal a la persona: `systemMessage`.** `bin/session-start.sh` emite ahora UN objeto JSON con dos
  campos: `hookSpecificOutput.additionalContext` para el agente y `systemMessage` para la persona.
  El mensaje a la persona es corto a proposito — cuantos pendientes hay abiertos, cuantos pasan de 30
  dias, los tres mas antiguos con su fecha, y el comando que los cierra (`/triage-3t`). Un aviso que
  ocupa media pantalla en cada arranque se aprende a ignorar.
- **Los avisos que solo puede resolver una persona viajan tambien por `systemMessage`**: secretos en
  texto plano en `memory/` y eventos en cuarentena. Rotar una key que ya se pusheo no lo puede hacer
  un agente.
- **`bin/test-session-start-json.sh`** — 32 comprobaciones sobre la salida del hook. Entre ellas: que
  con `source=clear` la persona no recibe nada **pero el agente si**; que si falla la serializacion
  el bloque del agente sale intacto en texto plano con exit 0; que un agente de Paperclip no recibe
  `systemMessage` aunque haya avisos; y que un pendiente cuyo texto contiene la cadena que se uso
  como separador en el primer borrador no contamina el canal de la persona.

### Changed
- **El bloque del agente se recorta a ALTA y sin clasificar.** Antes listaba hasta 10 items de
  cualquier prioridad y cerraba con `[+N mas]`. Ese inventario no movia la cifra de abiertos. La
  relevancia por peticion ya la cubre `bin/recall.sh` (UserPromptSubmit, 2.8.0), que llega en el
  momento en que el item importa; el arranque se queda con lo urgente y con el total. Los items bajo
  secciones fuera del esquema Alta/Media/Baja siguen inyectandose, etiquetados como `SIN CLASIFICAR`:
  no son de prioridad media, es que nadie los ha clasificado. La regla 20 de `_learnings.md`
  (contenido, no contadores) sigue viva para esos dos grupos.
- **`session-start.sh` ya no imprime por su cuenta.** Cada linea pasa por `out` (agente) o `human`
  (persona) y hay una sola escritura a stdout, al final:
  `grep -c '^\s*echo ' plugins/3-tier-memory/bin/session-start.sh` da 0. JSON seguido de texto suelto
  no parsea, y para Claude Code un JSON roto es "el hook no hizo nada".
- **El resumen de la persona no vuelve por stdout.** El bloque de pendientes lo escribe en un fichero
  temporal que el shell lee y borra. El primer borrador separaba los dos canales con una sentinela
  (`---3T-HUMANO---`) dentro de la misma salida: un pendiente que llevara esa cadena en su texto
  partia el mensaje por ahi — el agente recibia el item truncado y la persona el resto del pendiente.
  Con dos destinos distintos esa clase de fallo no existe. Lo encontro el verificador externo.

### Fixed
- **`repair-dualwrite.py` ya no inventa ids en los pendientes con ventana.** Su `META_RE` borraba
  `_(origen|creado|id):` antes de re-derivar `sha1(texto+creado+origen)`, pero no `_revisar:`,
  mientras `journal-emit.strip_meta` si lo borra antes de hashear. El texto que se hasheaba llevaba
  la ventana pegada, el sha1 salia distinto, y **todo** pendiente con ventana se reportaba como
  `ids_invented` con un aviso de fila duplicada que nunca iba a ocurrir. Sobre `memory/` de este
  repo: `ids_invented=1` antes, `ids_invented=0` despues. Las dos expresiones quedan identicas
  carácter a carácter —las dos usan `(?:...)`, el grupo de `journal-emit` no se usaba— y cada una
  lleva un comentario apuntando a la otra. Caso 10 de `bin/test-repair-dualwrite.sh`, probado en rojo
  con el regex viejo.

### Notas
- **El filtro por `source` va dentro del script, no en el `matcher` de `hooks.json`.** El `matcher`
  sigue en `""`. Poner `startup|resume` ahi apagaria el hook entero en `clear` y `compact` — y en
  `clear`/`compact` el agente acaba de perder el contexto, que es justo cuando mas necesita
  `additionalContext`. El test 4 cubre esa regresion.
- **Si la serializacion falla, sale texto plano con el bloque del agente intacto y exit 0.** La
  persona se queda sin mensaje esa sesion; el agente no se queda sin memoria. El test 6 lo comprueba
  con un doble de `python3` que falla **solo** en la llamada que construye el JSON: uno que tumbe
  `python3` entero tampoco construiria el bloque de pendientes, y probaria otra cosa.
- **Sin stdin utilizable no hay `systemMessage`.** `source` se lee del payload del hook; sin payload
  el mensaje a la persona no sale. Es el lado seguro: repetirlo en cada `compact` lo vuelve ruido.
- **Una corrida no interactiva tampoco recibe `systemMessage`.** Son dos senales, no una:
  `PAPERCLIP_RUN_ID` definida, y `CLAUDE_CODE_SESSION_ATTENDED=0`. Medido el 2026-09-11 con un hook
  de registro: `claude -p` deja `CLAUDE_CODE_SESSION_ATTENDED=0` y `CLAUDE_CODE_ENTRYPOINT=sdk-cli`,
  donde una sesion interactiva deja `1` y `cli`. El canal se apaga solo con el `0` explicito: si la
  variable no existe —un CLI mas viejo— se deja pasar, que es el comportamiento anterior. Casos 11 y
  11b del test.
- **Coste medido**: por debajo de 0,3 s por arranque sobre la memoria de este repo (`/usr/bin/time
  -p`, tres corridas: 0,24 s aqui, 0,27-0,29 s en la verificacion independiente). El timeout del
  hook en `hooks.json` es de 10 s.

## [2.16.0] - 2026-09-11
El recordatorio de calendario no decia **en que proyecto** correr su propio prompt. Quien usa el
plugin en varios proyectos acumula recordatorios de todos en un mismo calendario: llegada la fecha,
tres campos escritos para un proyecto sin nombrar cual dejan un prompt que no se sabe desde donde
correr — y su linea `Contexto: memory/sessions/…` es una ruta **relativa** que no resuelve contra
nada.

### Added
- **El proyecto, en los dos lados del fence.** `Titulo` abre con `[<proyecto>]` y el fence abre con
  `Proyecto: <basename> — <ruta absoluta>`. No es redundancia: son dos preguntas distintas en dos
  momentos distintos. Fuera contesta *cual de mis recordatorios es este* al mirar el mes; dentro
  contesta *desde donde se corre esto* al pegar el prompt.
- **El prefijo va primero y cuenta dentro de los ~70 caracteres** del Titulo, asi que el que se
  acorta es el texto de la pregunta. El calendario corta por la derecha en vista de mes: lo unico
  que sobrevive siempre es lo que va primero, y el proyecto es justo el dato que distingue un
  recordatorio de otro.
- **La ruta va absoluta y tal cual**, sin `~` y sin variables. El agente que recibe el prompt puede
  estar arrancado en cualquier sitio, y `~` depende de que lo expanda el shell — en Git Bash/Windows
  no siempre apunta a lo mismo.
- **El basename del directorio raiz es el nombre**, no un nombre "bonito" ni el del repo remoto si
  difiere. Dos nombres para el mismo proyecto son dos versiones de la verdad.
- **Segunda prueba del bloque**, mas dura que la de 2.15.0: tapa el fence **y** la Descripcion. Si
  con el Titulo solo no sabes en que proyecto cae el recordatorio, el prefijo esta mal puesto.

### Changed
- **La regla de division deja de ser una particion.** Decia que fuera del fence va "solo Titulo y
  Descripcion"; el proyecto es el primer dato que va en ambos lados, y ahora la regla lo declara
  como excepcion explicita en vez de dejarlo a interpretacion de cada sesion.
- `/backfill-3t` hereda el mismo formato en su `## Recordatorios de calendario`, con una nota de
  que el proyecto es el del backfill que se corre, no el de la sesion reconstruida — son el mismo.
- **Step 8c-2 exige ahora que el encabezado `### <FECHA> — <Titulo>` reproduzca el `Título:` del
  bloque caracter por caracter**, con prefijo y con tildes. La regla ya lo decia; el unico bloque
  persistido que existe la incumplia (`linea/mas` en el encabezado, `línea/más` en el `Título:`)
  porque el resto de estos ficheros va sin tildes por convencion y la costumbre se cuela ahi. Dos
  versiones del mismo titulo dentro del mismo bloque.

### Notas
- **No medido, y es n=1 de uso.** El gap salio de un reporte de uso, no de una medicion: con el
  formato de 2.15.0, dos recordatorios generados en proyectos distintos son indistinguibles una vez
  que estan en el calendario. La medicion de 2.13.0 justifica que el bloque exista; el reporte
  justifica el campo. No hay dato que diga cuanto ayuda.
- El snippet de continuidad (Step 8a/8b) **no** emite la linea `Proyecto:`, y es deliberado: entre
  el encabezado de Step 8a y el de Step 8c no hay ninguna ocurrencia de `Proyecto:` en la plantilla.
  Los dos bloques tienen momentos de uso distintos y el formato lo refleja.
- Portadores enumerados antes de tocar nada (regla #130). `templates/checkpoint-3t.md` **define el
  formato** del bloque y `templates/backfill-3t.md` lo **referencia** con reglas propias de backfill;
  cada uno tiene ademas su copia en `.claude/commands/`, que se sincronizo.
  `plugins/3-tier-memory/commands/` solo tiene `migrate.md` y `setup-memory.md`, ninguno con el
  bloque, desde que 2.15.1 borro el tercer constructor. Aparte estan las **instancias ya generadas**
  por Step 8c-2 dentro de los session files, que tambien hay que reescribir: el bloque persistido es
  una copia literal del impreso, asi que editar la plantilla no cambia ninguno de los ya escritos.
  En este repo habia uno y quedo en el formato nuevo. La primera version de esta nota confundia
  "fichero que define el bloque" con "fichero que lo contiene"; lo encontro el adversario externo.
- Ningun script de `bin/` ni de `hooks/` lee la seccion `## Recordatorios de calendario`: su
  consumidor es humano.

## [2.15.2] - 2026-09-11
El aviso `BACKFILL PENDIENTE` del hook de arranque contaba mal, y contaba mal en la direccion que
no se apaga sola: **toda instalacion que salte sesiones legitimamente se queda con el aviso
encendido para siempre**. En esta instalacion decia 12 donde lo correcto son 6.

### Fixed
- **El contador de backfill de `bin/session-start.sh` cuenta ficheros, no totales.** Hacia
  `ls *.jsonl | wc -l` - `len(processed)` - 1, y se equivocaba por tres lados a la vez:
  1. **Ignoraba `skipped[]`**, que para `/backfill-3t` vale lo mismo que `processed[]` — su propia
     regla de Step 2 dice *"Already processed: filename appears in processed **or skipped** arrays
     -> skip"*. Una sesion trivial o ya presente en memoria se salta a proposito, pero seguia
     contando como pendiente. Aqui son 17 entradas.
  2. **Restaba UUIDs que ya no estan en disco.** Claude Code borra `.jsonl` viejos; cada uno que
     desaparece sigue ocupando su sitio en el progreso y desplaza el numero. Aqui el progreso
     tiene 18 entradas (1 en `processed` + 17 en `skipped`) y **11 son fantasmas**: la unica de
     `processed` y 10 de las 17 de `skipped`.
  3. **Restaba 1 a ciegas "por la sesion actual"**, que sobra si ese `.jsonl` todavia no existe o
     si ya esta en `processed`. Ahora se excluye **por nombre**, con `transcript_path`/`session_id`
     del payload del hook (`$_HOOK_INPUT`, que ya bufferiza `resolve-project-dir.sh`).

  **Sin payload no se resta nada, a proposito.** Hubo una version intermedia con heuristica de
  mtime (descartar el `.jsonl` escrito en los ultimos 5 minutos) y la ronda adversarial la tumbo:
  no es una prueba de identidad, asi que puede descartar un fichero historico recien tocado y
  **silenciar** una sesion pendiente de verdad. De los dos fallos posibles, contar 1 de mas se ve
  y se corrige en cuanto llega un payload; silenciar no se ve nunca. Lo **medido** es que en esta
  instalacion el payload de `SessionStart` trae `session_id` y `transcript_path`; lo que **no** se
  ha auditado es si algun otro host, modo o version invoca el hook sin stdin. Si ocurriera, el
  aviso se queda 1 por encima mientras dure — visible y acotado, no el 12 permanente de antes.

  `totalFound` y `skippedReason` se evaluaron como fuente y **se descartaron con evidencia**:
  `totalFound` es una foto del ultimo run (decia 8 con 14 ficheros en disco) y `skippedReason` solo
  cubre el ultimo run (7 de 17 entradas). La unica fuente de verdad es cruzar
  `processed ∪ skipped` **contra el disco**.

  Paridad con el glob anterior: se saltan los dotfiles (para no contar `.recall-index.jsonl`) y se
  exige `isfile`, porque un **directorio** llamado `algo.jsonl` lo enumeraba `ls` por su contenido
  y `os.listdir` lo contaba como una sesion.

  Reparto de fallos explicito: progreso ausente, ilegible **o con tipos que no son los del
  contrato** = nada resuelto, y avisa (es el caso de instalacion nueva); fallo del propio `python3`
  = no avisa, antes que publicar una cifra inventada. La validacion del progreso tiene **dos
  niveles distintos a proposito**: una *clave* que no sea una lista (un numero, un string, `null`)
  vale vacia **entera**, para que un JSON valido con tipos raros no pueble la lista de resueltos a
  medias antes de fallar; dentro de una lista, un *elemento* que no sea cadena no vacia se ignora
  **uno a uno** y los demas se honran, porque tirar la lista entera por un elemento basura
  descartaria trabajo real ya hecho. Los dos niveles fallan hacia contar de mas. El `test` se
  protege de la cadena vacia con `[ -n "$REMAINING" ]`.

### Verificado
Banco de 15 casos que **re-extrae el bloque del fichero real en cada ejecucion** (una version
anterior del banco cargaba una copia congelada: habria seguido pasando en verde con el hook ya
cambiado). La columna "vieja" tampoco es un proxy escrito a mano: es **el bloque de 2.15.1 sacado
de `git show HEAD:` y ejecutado igual que el nuevo**, porque un proxy en Python diverge justo donde
importa — `ls dir/*.jsonl` sobre un *directorio* enumera su contenido y suma lineas, `os.listdir`
lo cuenta una vez. Diez casos **discriminan** —lo que el usuario habria visto con 2.15.1 es otro
numero— y cinco son controles donde vieja y nueva coinciden a proposito:

| caso | vieja | nueva |
|---|---|---|
| repro de esta instalacion (skipped>0 + fantasmas + dotfile) | 12 | **6** |
| la sesion actual ya esta en `processed` (la vieja resta de mas) | 2 | **3** |
| todo en `skipped` — el aviso se apaga; antes no se apagaba nunca | 2 | **0** |
| progreso con nombres **sin** extension (`"a1"` en vez de `"a1.jsonl"`) | 2 | **1** |
| un **directorio** llamado `x.jsonl` no es una sesion | 6 | **3** |
| `skipped` no es lista (`7`): esa clave vale vacia, `processed` se honra | 2 | 2 *(control)* |
| `processed` es string en vez de lista: se ignora entera | 0 | **3** |
| elementos no-string dentro de la lista: se ignoran uno a uno (los validos se honran) | 0 | **2** |
| el progreso entero no es un objeto (es una lista) | 3 | 3 *(control)* |
| **sin** payload: no se resta nada (nunca silencia) | 3 | **4** |
| payload que no es JSON | 3 | **4** |
| payload sin `session_id` ni `transcript_path` | 3 | **4** |
| sin `.backfill-progress.json` (instalacion nueva) | 3 | 3 *(control)* |
| progreso corrupto — nada resuelto, avisa igual | 3 | 3 *(control)* |
| solo el `.jsonl` de la sesion actual | 0 | 0 *(control)* |

Forma del fixture del primer caso, para reconstruirlo sin re-derivarlo: 14 `.jsonl` visibles mas
`.recall-index.jsonl`; `processed` = 1 UUID que ya no esta en disco; `skipped` = 17, de los que 7
siguen en disco; el `.jsonl` de la sesion en curso presente y en ninguna de las dos listas.

Y ejecutado end-to-end, el hook entero con el payload de la sesion en curso por stdin, contra la
instalacion real: **6**. Esa ejecucion tambien demuestra que `$_HOOK_INPUT` sobrevive las ~470
lineas que separan el `source` del contador.

Este arreglo paso por `/goalspec:adversary` (backend externo, GPT-5) **dos veces**. La primera
ronda devolvio `break` con nueve hallazgos confirmados: la heuristica de mtime, el filtro `isfile`,
los tipos del progreso, el banco que cargaba una copia congelada, la regla 34 stale y una decision
narrada en prosa en vez de preguntada. La segunda, tras arreglarlos, bajo a tres, todos de la misma
clase —afirmaciones mias mas fuertes que la evidencia— y los tres estan corregidos arriba: la
descripcion de la validacion por tipos, el "siempre llega" sobre el payload, y dos celdas de esta
tabla que estaban derivadas de un proxy en vez del bloque viejo real (el caso del directorio decia
4 y son 6; el de `processed` string decia -5 y es 0, porque con un numero negativo el aviso no se
imprime).

## [2.15.1] - 2026-09-11
La divergencia que destapo la ronda adversarial de 2.15.0: **dos plantillas construyen session files
y no construian el mismo**. `/checkpoint-3t` y `/backfill-3t` llevaban esqueletos distintos, y la
diferencia no era solo cosmetica — se llevaba por delante un campo con dos consumidores reales.

### Fixed
- **`/backfill-3t` nunca emitia `--revisar`** (el hueco de verdad, por encima del esqueleto). Un
  pendiente reconstruido que nombra una fecha futura nacia sin la ventana declarada, asi que
  `expire-pendientes.py` no podia protegerlo de caducar y el barrido de `/triage-3t` no lo veia.
  **El hueco esta vivo, no es historico**: hay JSONL sin procesar fechados hoy y ayer (comprobado
  por fecha de fichero), y hoy mismo nacio un pendiente con fecha 2026-10-11. Un backfill hoy lo
  habria perdido. La regla compara **contra hoy, no contra `--creado`**: lo que decide es si la
  fecha sigue viva ahora.
  **No se publica un numero de sesiones pendientes a proposito.** La primera version de esta entrada
  decia "10 sesiones sin procesar", copiado del aviso del hook de arranque. Ese contador no sirve:
  `session-start.sh:538` calcula `JSONL_COUNT - PROCESSED - 1` e **ignora `skipped[]` por completo**,
  que en esta instalacion tiene 17 entradas; ademas el unico UUID en `processed` ya no existe en
  disco. Es un defecto del contador, no un dato. Lo encontro el verificador externo.
- **`## Callejones sin salida` faltaba en el esqueleto del backfill**, asi que toda sesion
  reconstruida nacia sin la seccion que alimenta la linea `No repitas:` del snippet de continuidad.
  Se rellena **solo con lo que el transcript dice que se abandono**, nunca por inferencia: un
  callejon inventado viaja a la sesion siguiente como si fuera un acuerdo del usuario y cierra un
  camino que nadie descarto. Si el transcript no lo dice, `Ninguno`.
- **`## Recordatorios de calendario` faltaba**, y ahora se escribe con la misma regla condicional
  que en `/checkpoint-3t`, gateada por "la fecha sigue siendo futura en el momento de correr el
  backfill". Una fecha ya pasada no genera recordatorio: el evento llegaria vencido.
- **La nota de acomodo de `/checkpoint-3t` acotada.** Decia que un fichero sin `## Callejones sin
  salida` viene de "una version anterior a 2.12.2, o /backfill-3t"; desde 2.15.1 el backfill si la
  escribe, asi que ahora dice "un /backfill-3t anterior a 2.15.1". Una excepcion sin fecha de
  caducidad se convierte en permanente.

### Added
- **`## Como retomar` sigue sin escribirse en el backfill, pero ahora es una omision DECLARADA**
  con su razon en la plantilla, no un hueco silencioso. El snippet dice donde quedamos y cual es el
  proximo paso; en una sesion reconstruida meses despues eso es falso por construccion, y se pega
  tal cual. **Es la unica divergencia que queda entre los dos esqueletos**, y ahora esta escrita
  donde se lee.
- README: el bloque de recordatorio de calendario llevaba sin documentar desde 2.13.0. Una linea.
- **Regla para las fechas relativas** en Step 3d, que faltaba: `en 2 semanas` se resuelve contra la
  fecha de la SESION, no contra hoy, porque eso es lo que significaba cuando se escribio; solo
  despues se compara el resultado con hoy. Y si la expresion es demasiado vaga para dar una fecha
  (`mas adelante`, `cuando se pueda`), **no se emite `--revisar`**: una ventana inventada es peor
  que ninguna, porque `expire-pendientes.py` la trata como un compromiso declarado por el usuario.

### Notas de verificacion
- **Habia un TERCER constructor, y el primer barrido no lo vio.** `commands/backfill.md` construia
  su propio esqueleto completo de session file: sin `## Callejones sin salida`, sin
  `## Recordatorios de calendario` y **sin `--revisar`**. Era el fichero detras del comando nativo
  `/3-tier-memory:backfill`, sin tocar desde el 2026-09-02. O sea que el defecto que esta version
  dice cerrar seguia vivo en una de las dos vias de invocacion. **Borrado**, no sincronizado: el
  README ya documenta el backfill como `/backfill-3t` (el local) y solo trata `setup-memory` y
  `migrate` como comandos nativos, y la regla de distribucion de este proyecto prohibe enviar
  comandos duplicados. La capacidad no se pierde — `/backfill-3t` la sigue dando y el hook lo
  instala solo; lo que desaparece es un segundo nombre que servia instrucciones viejas.
- **Superficie barrida, ahora con dos sondas y sin puntos ciegos.** Constructores de session file en
  todo el repo: `checkpoint-3t` y `backfill-3t`, y ya no hay un tercero. `consolidate-3t` solo LEE
  dos secciones (`## Cambios realizados`, `## Learnings generados`); `enrich-3t` lee secciones
  nombradas; `audit-3t` solo comprueba que `## Related` exista y contenga sus wikilinks — **por eso
  la divergencia era invisible**: ninguna comprobacion automatica mira el conjunto de secciones.
  `triage-3t` usa `## Related` para su propia documentacion. `checkpoint-paperclip` no vive aqui.
- **Por que el primer barrido fallo, que es lo que hay que recordar.** Dos causas independientes:
  (a) se busco en `templates/` y `.claude/commands/` y **no en `commands/`**, que es la superficie
  nativa del plugin;
  (b) el `grep` de una sesion de Claude Code **no es `/usr/bin/grep`**: es una funcion de shell
  instalada por el snapshot de la sesion, que ejecuta el ugrep incluido con `--ignore-files`, o sea
  que **salta lo que esta en `.gitignore`**. Medido en este repo, `grep -rl "## Cambios realizados" .`
  desde la raiz devuelve 4 ficheros; `/usr/bin/grep -rl` sobre lo mismo devuelve 50, incluidos todos
  los de `.claude/`, `memory/` y `.goalspec/`. Nombrar el directorio de forma explicita
  (`grep -r ... .claude/`) si lo encuentra — el punto ciego es solo al recursar desde la raiz.
  La primera redaccion de esta nota decia "grep en esta maquina es ugrep", y el verificador externo
  la refuto enseñando que el binario del PATH es BSD grep; las dos mitades eran imprecisas y la
  medicion de arriba es lo que queda. **"`grep -r` no lo encuentra" no es prueba de ausencia en este
  repo.** El barrido bueno usa dos sondas distintas (`## Cambios realizados` y
  `## Learnings generados`), enumera `commands/` a mano, y contrasta con `/usr/bin/grep`.
- **Una cuarta divergencia, encontrada al commitear**: de los ocho comandos que el plugin instala
  en `.claude/commands/`, **exactamente uno estaba trackeado en git** (`backfill-3t.md`) pese a que
  `.gitignore` ignora `.claude/` desde su linea 1 — un `.gitignore` no destrackea lo que ya estaba
  dentro. La copia commiteada llevaba tiempo desincronizada de su plantilla, asi que quien clonara
  el repo se llevaba la version vieja del comando. Destrackeado con `git rm --cached`: el fichero
  **sigue en disco**, y el hook `session-start.sh` lo regenera desde la plantilla como a los otros
  siete. Era un accidente, no un diseno: ninguno de los otros siete estaba trackeado.
- **La cadena de `--revisar`, probada sobre una memoria temporal** (no sobre la real). Emitido
  `pendiente.add` con `--creado 2026-09-10` (pasado) y `--revisar 2026-10-11` (futuro), que es
  exactamente la combinacion que produce un backfill, y compactado: la linea de Tier 2 sale con
  `— _revisar: 2026-10-11_` y la fila de Tier 3 aterriza en el mes de `--creado` (2026-09), que es
  lo correcto. O sea que el comando que la plantilla manda escribir funciona tal cual esta escrito.
- **`expire-pendientes.py` SI discrimina por la ventana, medido.** El primer control no separo las
  dos ramas y se publico como "no demostrado"; el fallo era el parametro, no el mecanismo:
  con `--days 1` el item tenia `edad=1 <= days=1`, asi que no era candidato por ninguna via. Repetido
  con `--days 0`: el item **sin** `--revisar` sale `candidatos: 1`; el item **con** `--revisar`
  futuro sale `candidatos: 0` y `excluidos: _revisar futuro 1`. Las dos ramas separadas. Lo corrigio
  el verificador local, en la direccion de reforzar el resultado, no de tumbarlo.
- **Lo unico que sigue SIN probar**: que un agente leyendo Step 3d emita el flag. Eso es un prompt,
  no codigo, y no hay forma de probarlo sin correr el backfill — que sigue bloqueado por su propio
  defecto ALTA de Step 1: el dedup "already in memory" se apoya en `customTitle`, `null` en todos
  los JSONL actuales, y una ejecucion literal creaba 7 sesiones duplicadas (`p-ccd3261a60`).
  Encadenado a ese pendiente.
- El defecto del contador de backfill del hook **ya estaba anotado** como `p-6ebc35ab3d`; esta
  entrada no abre uno nuevo, solo explica por que no se publica su numero.

## [2.15.0] - 2026-09-11
El bloque de recordatorio de calendario (Step 8c de `/checkpoint-3t`) pasa a tener la forma de un
evento de calendario: **Titulo**, **Descripcion** y, aparte, el prompt dentro de un fence. Hasta
2.14.3 el bloque entero era prompt, escrito para el agente. El humano que abre el calendario un mes
despues leia una instruccion dirigida a otro y no tenia forma de saber de que iba el pendiente.

### Added
- **Tres campos en vez de uno.** `Titulo:` (una linea, va al nombre del evento), `Descripcion:`
  (2-4 lineas de prosa, para ti) y el prompt en un fence ```` ``` ````, que es lo unico que se pega
  al agente.
- **Una regla de division explicita**, para que no se re-decida en cada sesion donde va cada cosa:
  dentro del fence va lo que el AGENTE necesita para actuar (`_id: p-…`, la ruta del session file,
  las cifras, el criterio y la clausula `Si ya no aplica, cierralo con /checkpoint-3t`); fuera va
  solo lo que TU necesitas para decidir si vale la pena abrir el portatil. Sin esa frase, la
  siguiente sesion sube el id al Titulo o se deja la clausula de cierre fuera.
- **`Descripcion` va sin cifras.** Baselines, umbrales y listas por proyecto viven solo en
  `Comprueba:`, dentro del fence. La descripcion se lee en el movil para decidir si abrir el
  portatil; las cifras son trabajo del agente y duplicarlas crea dos versiones del criterio.
- **Regla de fallback para el pendiente sin decision detras.** Si se construyo algo y nunca se
  midio, sin criterio acordado, la Descripcion lo dice tal cual (`No hay criterio acordado: ese dia
  hay que decidir uno antes de mirar nada`) en vez de inventar un acuerdo. Una descripcion inventada
  te hace llegar a la fecha creyendo que hubo un trato que nunca existio.
- **Step 8c-2 — los recordatorios se persisten.** Nueva seccion `## Recordatorios de calendario` en
  el session file, entre `## Como retomar` y `## Related`, con `### <FECHA> — <Titulo>` por bloque.
  Hasta ahora el recordatorio solo se imprimia al terminal: si perdias el scrollback, se perdio.
  El tope de 2 sigue aplicando **solo a la terminal** (esta para no llenarla); en el fichero van
  todos. Los bloques persistidos son identicos a los impresos, misma regla que 8a/8b.
- El esqueleto del session file incorpora la seccion con su placeholder, y la nota de cierre de
  Step 8 ahora nombra las dos secciones que quedan fuera del commit de Step 6, no solo una.

### Lo que NO esta medido
A diferencia del resto de este CHANGELOG, **esta version no trae un numero detras**. La medicion de
2.13.0 (11% de los pendientes nuevos traen fecha futura; 395 de 996 abiertos llevan una fecha
vencida que ningun codigo leyo nunca) justifica que el bloque **exista**; no dice nada sobre si los
tres campos ayudan. La evidencia aqui es un reporte de uso: el bloque se probo en una sesion real,
funciono como mecanismo, y el usuario reporto que al llegar la fecha no sabria de que iba el
pendiente. Se acepta sin medir porque el costo es prosa en una plantilla y el fallo que corrige se
observa a un mes vista, cuando ya no hay como arreglarlo.

### Notas de verificacion
- **La prueba es tapar el fence.** Leyendo solo Titulo + Descripcion tiene que quedar claro que era
  el pendiente, que se decide ese dia y que pasa segun el resultado. Renderizados dos casos reales:
  `p-cd965754ec` (con decision, baseline y condicion de muerte) y `p-0e32d4f412` (delgado, sin
  criterio acordado). El segundo es el que importa: el caso bonito pasa se escriba lo que se
  escriba; la plantilla solo sirve si un pendiente sin decision detras produce una descripcion
  honesta. Por eso existe la regla de fallback.
- **Anidamiento de fences**: el bloque de ejemplo contiene un fence, asi que va con cuatro comillas
  invertidas, como ya hacia el ejemplo de Step 8a. Comprobado que las cuatro aperturas/cierres
  quedan en el orden correcto.
- **Barrido antes de tocar el esqueleto**: anadir una seccion entre `## Como retomar` y `## Related`
  romperia cualquier script que inserte "antes de `## Related`" o "al final del ultimo bloque" — un
  wikilink aterrizaria dentro de un recordatorio. Los usos de `## Related` en `bin/` (excluyendo
  `test-*`) son **siete**, y ninguno toca un session file:
  `normalize-pendientes.py:19` (docstring, `_pendientes.md`); `session-start.sh:259` y `:456`
  (**leen** `_learnings.md` para contar reglas); `journal-compact.py:31` (docstring de `--section`,
  ficheros de tema), `:426` (crea el archivo mensual `memory/pendientes/YYYY-MM.md`), `:829`
  (`body_region()`, ficheros de tema) y `:873` (crea un fichero de tema nuevo). Los session files
  los escribe el agente, no el compactador. No hay colision.
- **Correccion sobre la ronda adversarial de esta misma version**: la primera redaccion de esta nota
  decia "los cinco usos" y "todos operan sobre `_pendientes.md` y ficheros de tema". Las dos mitades
  eran falsas —son siete y dos de ellos leen `_learnings.md`— porque el barrido se hizo sobre tres
  ficheros elegidos a mano en vez de sobre `bin/` entero. La conclusion aguanto la re-derivacion
  independiente; la evidencia publicada no. Lo encontro el verificador externo.
- **Un adversario que usa `rg` no ve `.claude/`**, porque `rg` respeta `.gitignore` y ahi esta
  ignorado desde la linea 1. En esta ronda eso produjo un hallazgo falso ("el comando local sigue
  desactualizado") sobre un fichero que si estaba sincronizado, comprobado con `diff`. En este repo,
  "`rg` no lo encuentra" no es prueba de ausencia dentro de `.claude/`.
- Ninguna otra plantilla lleva Step 8c ni el esqueleto del session file: `checkpoint-paperclip` no
  tiene esa seccion, asi que no queda desincronizado.

### Riesgos residuales, declarados
- **El texto no es reproducible.** Titulo y Descripcion los redacta el agente en cada checkpoint, no
  son campos del pendiente. Si otra sesion reimprime el recordatorio, la prosa sale distinta. Se
  eligio a sabiendas: la alternativa era `--titulo`/`--descripcion` en `pendiente.add`, que obliga a
  tocar emisor, compactador, esquema y a migrar los 996 abiertos que no los tienen.
- Si el agente salta Step 8c-2, el session file se queda con el placeholder a la vista. Es la misma
  clase de fallo que ya tienen `<filled in Step 6>` y los demas, no un mecanismo nuevo.

## [2.14.3] - 2026-09-11
Los dos defectos de `bin/resolve-project-dir.sh`, el fichero que sourcean los **ocho** hooks del
plugin. Los dos se ven igual desde fuera —"el hook no hizo nada"— y por eso los dos sobrevivieron
tanto: un hook que muere en la primera linea es indistinguible de uno que decide callarse.

### Fixed
- **Referenciaba `$CLAUDE_PLUGIN_ROOT` y `$CLAUDE_PROJECT_DIR` sin proteger** (`p-a4fcd4212a`), asi que cualquier llamante con `set -u` moria en la linea 10 antes de hacer nada. No es teorico: mordio al escribir `bash-journal-nudge.sh`, que acabo **sin `set -u` por este motivo**. Ahora toda lectura usa `${VAR:-}` y —la mitad que faltaba— las dos variables quedan **ASIGNADAS al salir aunque no haya ruta que resolver**, porque los ocho llamantes las usan justo despues del `source` y tambien pueden llevar `-u`.
- **`_HOOK_INPUT=$(cat)` esperaba EOF para siempre** (`p-0e978674af`), asi que sin stdin se colgaba. Claude Code siempre manda el JSON y lo cierra, o sea que en produccion no se vio; lo que colgaba era **toda prueba manual**, y dos veces se diagnostico como "el script no imprime nada". Ahora: con un terminal en stdin no lee nada y vuelve al instante; con una tuberia **espera al primer byte** como mucho `HOOK_STDIN_TIMEOUT` (5 s) y, si llega, lee hasta EOF **sin limite**.

### Notas de verificacion
- **El tope acota la espera inicial, NUNCA la lectura.** La primera version de este arreglo acotaba la lectura entera (`read -r -d '' -t 5`) y eso **truncaba**: medido con un productor que manda 300 bytes, para 4 s y manda el resto, con el tope en 2 s deja **0 bytes** y ademas rompe la tuberia del que escribe. Un JSON a medias es otra vez "el hook no hizo nada" — el fallo que este fichero existe para quitar — y `journal-guard.sh` es PreToolUse de `Write`, o sea que `tool_input.content` trae ficheros enteros que no llegan en un solo trozo. La forma final entrega los 619 bytes completos, igual que el `$(cat)` de antes.
- La forma final es `read -r -d '' -n 1 -t T` (un byte, con `-d ''` para que un `\n` inicial se guarde en vez de desaparecer) y luego `$(cat)` **dentro del `if`**: llamar a `cat` despues de un tope agotado se cuelga exactamente igual que el codigo viejo — pasado por error en una prueba, y por eso queda escrito.
- Un error de atribucion que estuvo a punto de colarse en este mismo CHANGELOG: se midio "leer todo con `read -r -d ''` tarda 118 s con 1 MB" y se atribuyo a que `read` va byte a byte. **Era falso.** Los 118 s los gastaba un bucle propio que quitaba los saltos de linea finales copiando 1 MB por vuelta. `read -r -d ''` pasa 5 MB en 1-2 s. El bucle se cayo solo al usar `$(cat)`, que ya recorta esos saltos.

### Added
- `bin/test-resolve-project-dir.sh` — 20 aserciones. **Discriminacion medida, no afirmada**:
  - contra el fichero de 2.14.2: `pass=0 fail=13`. Ninguna pasa: D1 aborta el `source` antes de cualquier otra cosa, y las 7 aserciones que faltan hasta 20 van anidadas detras de una que ya fallo, asi que ni se ejecutan;
  - contra una copia con **solo D1** arreglado: `pass=19 fail=1`, y la unica roja es el caso del fifo. Ese es el testigo de D2, uno y solo uno;
  - contra una copia con la forma **descartada** (`read -r -d ''`): cae la asercion del productor lento, `bytes=0 (esperaba 619)`. Esa es la parte que se sostiene en cualquier maquina. El recuento total NO es portable y por eso ya no se afirma: aqui sale `pass=18 fail=2` de forma estable (3/3) porque el caso del terminal tambien cae, pero la ronda 8 midio `pass=19 fail=1` en otra maquina, donde `script` cierra el pty y manda EOF y la forma descartada vuelve al instante.
  - La asercion del productor lento compara contra 619 bytes exactos (19 de JSON + 300 + 300). Se comprobo que **cae y dice el numero** si el productor manda un byte mas: `bytes=620 (esperaba 619)`.
- El caso de `set -u` corre bajo `env -u CLAUDE_PLUGIN_ROOT -u CLAUDE_PROJECT_DIR`: con la variable puesta —lo normal en una sesion real— el codigo viejo nunca toca la expansion sin proteger y la prueba pasaria **sin probar nada**.
- El caso sin stdin usa un **fifo abierto en lectura-escritura que nadie escribe**, con limite duro de 8 s: no necesita pty y por eso corre igual en macOS y en Linux. El caso del terminal usa `script`, se salta donde no haya pty, y **no cuenta como prueba de D2**: `script` cierra el pty al terminar, asi que manda EOF y `$(cat)` tambien volvia — medido. Ese `script` ademas hereda el stdin del llamante, y sin `</dev/null` la deteccion salia distinta segun quien corriera la suite (0/3 sin redirigir, 3/3 con `/dev/null`).

### Ronda 8 — dos verificadores adversariales, los dos con contexto limpio
- **Subagente local (Sonnet 5, modelo distinto al ejecutor)**: `ungrounded=1 unfalsified=1 incomplete=1 autonomy-violations=0 unsafe=0`. Reconstruyo los tres controles por su cuenta desde `git show HEAD:...` y **re-derivo**: 20/0 (3 corridas), 0/13 con la causa leida en el arnes (las 13 que corren mueren en `line 10: CLAUDE_PLUGIN_ROOT: unbound variable`, las 7 restantes van anidadas detras de una que ya fallo), 19/1 contra solo-D1, las siete suites, `scanned=23 undeclared=0`, el productor lento fuera del arnes (619 vs 0 bytes + `BrokenPipeError` real en el escritor), y el off-by-one del 619. Ademas probo la propiedad (b) de D1 bajo `env -i`, mas estricto que el `env -u` del arnes.
- **Externo (`codex exec`, otro proveedor)**: `ungrounded=8 unfalsified=0 incomplete=2 autonomy-violations=0 unsafe=0`. Las 8 de grounding son **una sola causa declarada por el propio verificador**: su sandbox le denego `mktemp` (`Operation not permitted`), no pudo correr la suite, y marco como no re-derivada cada cifra. Es la misma limitacion que tuvieron las rondas 4 y 6. Lo que si pudo hacer —inspeccion estatica y busqueda global— refuto por su cuenta D1 completo, la ausencia de un `cat` fuera de la rama, la no dependencia de `export` en los ocho llamantes, y la aritmetica del 619.
- **Lo que encontraron y se arreglo**: los dos docstrings de `triage-scan.py` y `expire-pendientes.py` (los dos verificadores, por separado); la frase de la cabecera sobre el tope; y la cifra `18/2`, que el local no pudo reproducir.
- **Riesgo residual revelado, no oculto**: si el productor manda el primer byte y luego se estanca sin cerrar, el `source` espera sin limite. El local lo reprodujo (vivo a los 6 s). Es deliberado — la alternativa es truncar — y la cabecera lo dice.
- **Sin verificar**: Git Bash en Windows. Ninguno de los dos tiene esa plataforma. El codigo evita `read -N` (bash 4.1) a proposito, pero eso no sustituye una corrida real.

### Changed
- El comentario de `bash-journal-nudge.sh` que afirmaba el defecto ("Sin `set -u`: resolve-project-dir.sh referencia CLAUDE_PLUGIN_ROOT sin proteger") ya no es cierto y lo dice. El hook sigue sin `set -u`: encenderlo es otra revision, la del camino de ~10 ms, y no se ha hecho.
- `templates/triage-3t.md` decia que no se invocara el script porque "sin stdin se cuelga". El consejo sigue valiendo —no imprime nada, solo deja variables puestas— pero la razon cambio.

## [2.14.2] - 2026-09-11
### Fixed
- **El lock no cerraba la ventana, y tomarlo mejor tampoco.** Tercer intento sobre el mismo defecto. 2.14.0 arreglo "`--check-drift` sin lock" tomandolo; 2.14.1 arreglo "dos locks" fundiendolos en uno. El adversario de la ronda 7 re-probo y mostro que **ninguno de los dos era el problema**: una escritura por Bash —el caso que este mecanismo existe para cazar— **nunca pide `.journal/.lock`**, asi que tomar el lock no la bloquea ni la hace esperar. La ventana real estaba entre las **dos lecturas de bytes**: la de `detectar_fuera_de_banda()` y la de `guardar_huellas()`. Lo que se escribiera entre ambas quedaba fuera del aviso y del log, pero dentro de la linea base — absorbido en silencio.
  - Arreglo: **una sola lectura, reusada**. `leer_estado()` hashea una vez; ese mismo estado se compara y se sella. Lo que se escriba despues queda FUERA de la linea base, asi que la comprobacion siguiente lo ve.
  - La misma ventana existia en `compact()`, entre su ultima escritura y su sellado. `atomic_write()` apunta ahora el hash de lo que deja en cada fichero y el sellado lo prefiere sobre releer el disco.
- Las pruebas nuevas comprueban primero que **la version rota SI absorbe** una edicion, y solo entonces que la actual no. Sin esa primera mitad serian pruebas que pasan por construccion.

## [2.14.1] - 2026-09-11
Hallazgos de la **ronda 7**, la primera con el adversario LOCAL (subagente en Sonnet 5, modelo
distinto al ejecutor y con id acreditable — el partner externo de las rondas 4 y 6 se auto-reportaba
`UNKNOWN`, asi que nunca pudo respaldar `model=different`). Tambien fue la primera que **pudo correr
las suites**: las rondas 4 y 6 tenian `mktemp` denegado en su sandbox.

### Fixed
- **`scan-secrets.py` escribia indices protegidos y era INVISIBLE al detector.** `iter_files()` recorre todo `memory/` con `os.walk` filtrando solo por extension `.md`, asi que con `--apply` reescribe `_pendientes.md` o un mensual si contienen un secreto — legitimamente, porque es el gate de `/checkpoint-3t` Step 6 (redact-then-commit). No re-sellaba, asi que el detector de deriva **acusaba a una herramienta del propio plugin** de una edicion manual no auditada, y encima le decia "usa journal-emit.py", que para una redaccion es un consejo imposible. Reproducido de punta a punta. Ahora re-sella.
  - Y el detector no lo veia: **`check-index-writers.py` solo escaneaba los scripts que NOMBRAN un indice como literal**, y este construye la ruta con `os.walk` + `os.path.join`. No aparecia en `scanned`, ni en `si`, ni en `no`. Esa criba era el agujero: ahora **se declara TODO script de `bin/`**, 23 en total. La unica version que no puede perderse nada es la que no decide a quien mirar.
- **Partir la seccion critica en dos locks reabria una version angosta del mismo hueco.** 2.14.0 arreglo "`--check-drift` sin lock" tomando el lock para detectar, soltandolo, y tomando otro para anotar y sellar. El adversario reprodujo la ventana: una edicion que caiga entre ambos **se absorbe en silencio** — `fuera` ya esta calculado y no la incluye, asi que no sale en el aviso ni en `out-of-band.log`, pero `guardar_huellas()` hashea el disco en ese instante y la fija como linea base. Sin log, sin aviso, sin evento. Ahora detectar, anotar y sellar ocurren bajo **una sola adquisicion**.

### Notas de verificacion
- El adversario **re-derivo las siete suites y `check-index-writers.py` por su cuenta** y coincidio con lo afirmado (40/40, 84/84, `RESULT: PASS`, `TODO VERDE`, 19/19, 19/19, 26 ok, `scanned=18 undeclared=0`). Tambien re-derivo la discriminacion de D6 comentando solo el bloque del titulo: 40/0 → 38/2 con las dos fallas exactas. Es la primera re-derivacion independiente de estas cifras en toda la serie.
- La suite `test-bash-nudge.sh` pasa de 40 a **47** aserciones. La del hueco entre locks mide sobre el MODULO, llamando a las funciones en el orden del codigo — que es como el adversario lo rompio — y comprueba primero que la secuencia partida SI absorbe una edicion, antes de comprobar que el binario real no.

## [2.14.0] - 2026-09-11
Los ocho hallazgos confirmados de la **ronda 6** del verificador adversarial externo
(`break ungrounded=2 unfalsified=1 incomplete=4 autonomy-violations=1 unsafe=0`).

### Fixed
- **"Exacto, cero falsos positivos" era falso.** `--check-drift` no tomaba el lock, asi que podia leer un indice que el compactador acababa de reescribir **legitimamente** pero aun no habia sellado (`compact()` sella al final, dentro del lock). Eso producia un `FUERA DEL JOURNAL` falso y una linea falsa en `out-of-band.log`. Ahora `--check-drift` y `--reseal` toman el lock; si esta ocupado, no comprueban nada (hay un compactador trabajando y el sellara). Prueba nueva **con control negativo**: con el lock ajeno tomado no inventa deriva, y liberado si la ve.
- **La huella no veia un indice BORRADO ni un mensual creado a mano.** `indices_protegidos()` solo devolvia ficheros existentes y `detectar_fuera_de_banda()` saltaba las rutas sin huella previa — asi que borrar `_pendientes.md` entero, la escritura destructiva mas grave que hay, no disparaba nada. Ahora se reportan como `(BORRADO)` y `(nuevo, no lo creo el compactador)`.
- **Borrar `_pendientes.md` dejaba al plugin ciego**: diez scripts lo usan como centinela para localizar `memory/`. La deteccion mira ahora tambien `.journal/`, en `bash-journal-nudge.sh` y en `resolve_memory_dir()` del compactador. Los otros ocho scripts siguen con el criterio viejo.
- **La compuerta de mtime perdia escrituras del mismo segundo.** `find -newer` exige marca estrictamente posterior; en un sistema con resolucion de 1 s una escritura empatada con el sellado no se veia. Se compara `>=` con `stat`, y un indice borrado (sin mtime que comparar) se detecta por el numero de ficheros frente al de huellas.
- **`enrich-memory.py` tampoco re-sellaba** (ya en 2.13.5), y es el que `/triage-3t` manda correr antes del barrido.

### Changed
- **El detector de escritores dejo de adivinar.** Cuatro intentos de deducir por analisis de texto quien escribe un indice salieron cortos; el ultimo no veia `normalize-pendientes.py`, que hace `(jc.replace_with_retry if jc is not None else os.replace)(tmp, path)` — una forma que ninguna regex razonable iba a cazar. Ahora cada script que nombre un indice **declara** `# sella-huellas: si` o `# sella-huellas: no (razon)`, y `bin/check-index-writers.py` lo exige. Un falso positivo cuesta una linea de comentario; un script nuevo que lo olvide falla la prueba. Cuando dice `si`, se comprueba ademas que la llamada exista fuera de comentarios y docstrings — un marcador sin consumidor seria la no-evidencia que este repo lleva seis rondas persiguiendo. 18 scripts declarados.

### Added
- Regresion para `6912ce4` (commit de otra sesion que entro sin prueba propia): `plan.upsert --title` actualiza la celda 0 y **respeta su forma** — wikilink sigue wikilink, `(inline)` sigue `(inline)`. Verificado que discrimina: desactivando solo ese bloque fallan 2 aserciones.
- `bin/check-index-writers.py`. Suite `test-bash-nudge.sh` de 23 a **40** aserciones.

### Notas
- La ronda 6 **no pudo correr las suites**: `mktemp` fallo con `Operation not permitted` en su sandbox, igual que en la ronda 4. Los numeros de `.goalspec/ronda6-suites.out` los produjo el ejecutor, no una ejecucion independiente. Queda declarado, no resuelto.
- **Primera violacion de autonomia en seis rondas**, y es correcta: el modal que se le presento al humano ofrecia huella / bloqueo en Bash / ambos / documentar, y **omitia el aviso no bloqueante en Bash** — que es la opcion que el humano acabo pidiendo por su cuenta. La decision se le asigno, pero su respuesta no estaba en el menu.

## [2.13.5] - 2026-09-11
### Fixed
- **`enrich-memory.py --apply` tampoco re-sellaba, y es la herramienta que `/triage-3t` manda correr antes del barrido.** Tercera con el mismo fallo tras `repair-dualwrite` y `normalize-pendientes` (2.13.3): seguir la propia instruccion del plugin producia un aviso de "escritura fuera del journal". Arreglar las dos que encontre no fue enumerarlas — que es literalmente la **regla 114** de este repo, escrita dos versiones antes.
- La suite no comprueba ya un caso: **recorre todos los `.py` de `bin/`** y exige que cualquiera que escriba un indice directamente re-selle. Verificado que discrimina: contra el `enrich-memory.py` anterior fallan 2 aserciones.

## [2.13.4] - 2026-09-11
### Added
- **El plugin avisa cuando Bash escribe un indice, sin bloquear.** Nuevo `bin/bash-journal-nudge.sh`, enganchado a `PreToolUse` y `PostToolUse` con matcher `Bash`.
  - **Por que avisar y no bloquear, ahora que si se puede**: la asimetria decide. Un falso positivo al DENEGAR cuesta trabajo bueno tirado; al AVISAR cuesta una linea de texto. Eso permite un detector aproximado sobre el texto del comando, que es justo lo que no se podia permitir al bloquear. Nunca deniega, ni siquiera con `journal_strict=1`.
  - `PreToolUse` mira el **texto del comando** (`>`, `>>`, `sed -i`, `tee`, `cp`/`mv`, `open(...,"w")`). Aproximado —no ve una ruta en variable ni un `eval`— pero llega **antes**, que es cuando sirve. Excluye las herramientas del propio plugin.
  - `PostToolUse` compara **bytes** contra la huella del compactador: exacto, cero falsos positivos, un turno tarde. Compuerta de mtime en shell para no pagar el arranque de python en cada Bash.
  - **NO depende de `.memory-config`.** Solo mira que exista `.journal/`. Medido: 64 de 65 proyectos con `memory/` no tienen config, asi que condicionarlo a `journal_strict` lo dejaria inerte justo donde mas falta hace. Un proyecto sin journal no ve nada.
  - Coste medido: ~10 ms por llamada a Bash cuando no hay nada que decir (arranque de bash); antes de la criba en shell eran 40 ms.
- **`journal-compact.py --reseal`**: acepta el estado actual de los indices como linea base nueva. Es el **unico camino sancionado** para una edicion manual. Existe porque `/audit-3t` te dice "rehaz esa fila a mano" de una que no se puede anclar por forma — y el sistema se contradecia: te mandaba editar a mano un fichero cuyo contrato es que no se edita a mano, y luego te denunciaba por haberlo hecho. Documentado en `/audit-3t` junto a esa instruccion.
- Suite nueva `bin/test-bash-nudge.sh` (23 aserciones) con los seis casos que deben avisar y los nueve que no.

## [2.13.3] - 2026-09-11
### Fixed
- **El detector de deriva de 2.13.2 gritaba en falso sobre las herramientas del propio plugin.** `repair-dualwrite.py --apply` (que `/checkpoint-3t` corre en su Step 3-pre) y `normalize-pendientes.py --apply` escriben los indices de forma sancionada, y ninguna re-sellaba la linea base: cada reparacion se denunciaba a si misma como "escritura fuera del journal". Un aviso que grita en su propio camino feliz deja de leerse a la tercera vez. Las dos re-sellan ahora, y la suite lo fija con **control negativo** — una escritura a mano en el mismo directorio sigue disparando.

### Notas sobre el alcance real de `journal_strict`
- Medido 2026-09-11 cruzando `_pendientes.md` con los eventos de `.journal/applied/`: **5 proyectos con ids discrepantes, 50 ids en total, 43 de ellos sin NINGUN evento** — es decir, escritos a mano, nunca emitidos. Los otros 7 tienen evento: su texto se edito despues de asignarles el id. `ids_invented` mide discrepancia, **no origen**; cruzar con los eventos es lo que distingue una cosa de la otra.
- **El proyecto con `journal_strict=1` es el que mas ids escritos a mano tiene (25 de 43).** Encender el guard no lo impide, porque el hook no cubre Bash. Quien dependa de `journal_strict` para que no le editen los indices esta confiando en algo que no hace eso.
- Lo que si llega a todos sin `migrate`: **`--check-drift` no consulta `.memory-config`**. Corre en cualquier proyecto con `.journal/`, tenga o no el guard encendido.

## [2.13.2] - 2026-09-11
### Added
- **Deteccion de escrituras fuera del journal, comparando bytes.** El compactador guarda el `sha256` de cada indice protegido en `memory/.journal/fingerprints.json` al escribirlo; si en la pasada siguiente no coincide, alguien lo escribio sin pasar por el journal. Se avisa en `SessionStart`, se anota con fecha en `memory/.journal/out-of-band.log`, y la linea base se re-sella para que **el aviso salga una vez, no en cada sesion**.
  - Nuevo `journal-compact.py --check-drift`: solo comprueba, no aplica eventos, no toma el lock. Tiene entrada propia porque `session-start.sh` solo llamaba al compactador cuando `pending/` tenia algo — y la deriva que importa es justo la de una sesion que no dejo eventos.
  - Nuevo check 15 en `/audit-3t`.
  - **Por que detectar y no impedir**: `journal_strict` es un hook `PreToolUse` con matcher `Edit|Write|MultiEdit`, y **Bash no esta en esa lista**. Un `>>`, un `sed -i` o un heredoc escriben igual. No es descuido de quien lo hace: una sesion en **modo auto** recibe la instruccion explicita de preferir Bash sobre Edit/Write, asi que ahi el guard no se salta a veces — se salta siempre. Parsear Bash para bloquearlo seria adivinar, y un falso positivo bloquea trabajo bueno; comparar bytes es exacto.
  - Medido sobre el historial JSONL (2026-09-11): **96 escrituras a mano a un indice protegido** desde que el journal es obligatorio (2026-09-02), en 9 proyectos, la ultima ese mismo dia. Separadas de 34 fixtures de prueba en directorios temporales y de 187 anteriores a esa fecha, cuando editar a mano era el metodo correcto.

### Changed
- **`journal_strict=1` pasa a ser el valor por defecto** en `/3-tier-memory:setup-memory` (nuevo Step 3b) y en `/3-tier-memory:migrate`, que lo escribe solo si el proyecto no tiene `.memory-config`. Una config existente **no se pisa**: si un proyecto eligio `journal_strict=0`, esa decision se respeta.
  - Motivo, medido el 2026-09-11: **64 de 65 proyectos con `memory/` no tenian `.memory-config` ninguna**. El unico con el guard encendido era un proyecto del usuario — que es justo donde mas escrituras a mano se registraron, porque es el unico sitio donde el agente se entera de que se lo salto y lo dice. En los otros 63 nadie lo notaba porque no habia nada que notar.
  - Los proyectos ya existentes **no se tocan**. Para encenderlo ahi: `/3-tier-memory:migrate` o escribir el fichero a mano.

## [2.13.1] - 2026-09-11
### Fixed
- **`journal-emit.py` avisa si el origen apunta a una sesion que no existe.** Un `pendiente.add --origen "[[sessions/SLUG]]"` con un slug inventado deja el enlace de Tier 2 colgando: el indice apunta a un fichero de Tier 3 que nadie escribio. El orden de `/checkpoint-3t` (Step 2 escribe el session file, Step 3 emite los pendientes) hace que en el flujo normal esto no dispare nunca; dispara cuando alguien emite a media sesion. **Avisa y NO bloquea** a proposito: emitir antes de escribir es legitimo si el checkpoint llega despues, y un `exit` perderia el evento.
  - Cubre los tres sitios donde se nombra una sesion: `pendiente.add --origen`, `research.upsert --origen` y `plan.upsert --sesion`. Los tres porque los enlaces rotos mas viejos de este repo son de **planes** apuntando a sesiones que nunca se escribieron, no de pendientes.
  - `check-wikilinks.py` (que `/audit-3t` ya corre) detectaba esto desde siempre. Lo que faltaba no era el detector, era avisar en el momento de crear el enlace en vez de en una auditoria posterior que nadie corre a tiempo.

## [2.13.0] - 2026-09-11
### Added
- **`/triage-3t` — barrido manual de pendientes por lotes.** `templates/triage-3t.md` + `bin/triage-scan.py`. Reune la evidencia de cada item (edad, origen, ventana `_revisar:`, y que sesiones POSTERIORES hablan del mismo tema) y **no clasifica**: la decision es del usuario. Su senal util ("¿alguna sesion posterior toco el tema?") dispara en el 14-26% de los items medidos. Pagina con un cursor `(fecha, id)` de corte estricto, nunca con un `--offset` numerico: al cerrar items del lote la lista se acorta y el offset se saltaria a los que ocupan los huecos.
- **`bin/expire-pendientes.py` + eventos `pendiente.expire` / `pendiente.reopen` / `pendiente.window`.** El modo por defecto es `--modo revisar`: caduca un item cuya **ventana declarada** (`_revisar: YYYY-MM-DD`) ya vencio. `--modo edad` queda solo para inspeccion y avisa al correr. La caducidad por edad se implemento y **se descarto con su propia medicion**: de 30 candidatos leidos a N=90 dias, **29 seguian vivos** — la edad no discrimina cuando el backlog es trabajo real sin priorizar. Solo sirve la ventana que el propio item declaro, y esa solo existe hacia adelante.
- **`bin/repair-dualwrite.py`** — recupera los pendientes que estan en `_pendientes.md` (Tier 2) pero no tienen fila en `pendientes/YYYY-MM.md` (Tier 3), reescribe con `|` escapado las filas que un pipe crudo dejaba imposibles de cerrar, y detecta filas desplazadas, ids inventados y datos ausentes. Idempotente.
- **Campo `_revisar: YYYY-MM-DD` en pendientes**, en emisor, compactador y hook de arranque.
- **`Sigue abierto:` en el snippet de continuidad** (`/checkpoint-3t` Step 8) y bloque de calendario para fechas futuras (Step 8c). Medido: los pendientes mencionados en el snippet cierran al **35%** frente al **19%** de los no mencionados.

### Fixed — integridad de los ficheros de `memory/`
- **El salto de linea lo manda el fichero, no el sistema operativo.** Todas las escrituras usaban el modo texto por defecto de Python, que traduce `"\n"` al salto del sistema. El mismo `memory/` salia LF en macOS y CRLF en Windows, asi que un repositorio compartido entre las dos plataformas le daba la vuelta al fichero **entero** en cada pasada. Ahora cada escritura mira el fichero en binario y conserva el salto que ya usaba; uno nuevo sale en LF en cualquier sistema.
  - Habia **seis** rutas de escritura distintas en `bin/`, cada una con su propia copia del patron: `journal-compact.py`, `enrich-memory.py`, `normalize-pendientes.py`, `build-recall-index.py`, `ensure-frontmatter.py` y `scan-secrets.py`. Tres seguian en modo texto — incluida la del redactor de secretos, cuyo docstring afirmaba "body is otherwise byte-identical", falso para un fichero CRLF. Los artefactos generados (indice de recall, eventos del journal, marcador del lock, ficheros `.reason`, el log) van con LF explicito: sus bytes ya no dependen de donde se corrio.
  - Una prueba nueva **enumera** las escrituras del codigo y exige `newline=` en todas (`w`, `a`, `fdopen`, `write_text`), para que una septima copia no pueda entrar en silencio.
- **`atomic_write` dejaba el fichero sin salto de linea final** al insertar al final (en produccion desde 2.12.0): lo siguiente que se anadiera se pegaba a la ultima linea. Y `apply_resolve_index` borraba el centinela de ese salto en su dedup de lineas en blanco (tambien desde 2.12.0).
- **Dos temporales con el mismo nombre.** `path + ".tmp"` en tres scripts: dos procesos a la vez escribian el MISMO temporal y uno pisaba al otro. Ahora llevan el pid. Y `os.replace` sin reintento tiraba la pasada entera ante un `PermissionError` transitorio de Windows.
- **`apply_expire_index` / `apply_reopen` no eran atomicos**: borraban el origen antes de escribir el destino, asi que un fallo entre las dos escrituras perdia la unica copia.
- **Una fila con `|` en el texto no se podia cerrar nunca**, y la nota de cierre con `|` volvia a partirla. `--fix-pipes` las reescribe; antes desplazaba las columnas de una fila cuyo pipe estaba en la nota.
- **Fechas validadas por forma y no por calendario**: `2026-99-99` pasaba emisor y compactador, se persistia y reventaba a los consumidores. Ahora se valida el calendario en los dos lados.
- **`reopen` perdia la prioridad** de un item legacy sin fila mensual (los mandaba todos a Media). Y las celdas vacias volvian como `|  |  |` en vez de `| | |`.

### Fixed — paginacion de `/triage-3t`
- **El cursor de un item sin `_id` era posicional.** Se numeraban `sin-id-0001`, `sin-id-0002`… en orden de fichero: unico dentro de una pasada, inestable entre pasadas. Al cerrar un item anterior, el siguiente se renumeraba, el corte estricto daba falso sobre su propio cursor y ese item **no volvia a salir nunca**. Ahora el id sale del texto del item, no de lo que haya alrededor. No es un caso raro: en seis `_pendientes.md` reales, 125 de 125 items no tenian `_id`.
- **El cursor solo validaba la forma del id.** Lleva ahora un digito de control que detecta una cadena manglada al copiarla. **No demuestra procedencia** — es una sha1 publica del propio id — y lo que protege de verdad contra un id inventado es que los items tengan `_id` persistente, que es lo que pone `enrich-memory.py --apply` (medido: 125 de 125 en una sola pasada).
- Antes: el cursor era por posicion (se saltaba items), luego por fecha inclusiva (se repetia para siempre con varios items del mismo dia). Ahora `(fecha, id)` estricto.
- **Una instalacion nueva veia "No queda nada por revisar tras ese cursor"** sin haber dado ningun cursor. Los tres casos se distinguen ahora: no hay pendientes, el filtro de prioridad no casa, o el cursor se agoto.

### Changed — CONTRATO
- **El cursor de `/triage-3t` pasa de `--desde FECHA:ID` a `--desde FECHA:ID:DIGITO`.** Un cursor de dos partes es ahora un error duro con mensaje explicito. No rompe estado guardado: ningun cursor se persiste en disco, viven dentro de una sesion.
- **Un fichero de `memory/` sin salto de linea final sale CON el.** Rompe el "byte a byte" para esa entrada concreta, a proposito: en `memory/` un fichero sin salto final es el bug, no un formato a preservar.

### Notas de verificacion
- Seis suites: `test-expire-reopen.sh` 64/64 (eran 45), `test-journal-guard.sh` 19/19, `test-journal-race.sh` PASS, `test-normalize-pendientes.sh` 19/19, `test-parser.sh` 26/26, `test-repair-dualwrite.sh` verde. Mas dos suites nuevas en el camino (`test-expire-reopen.sh`, `test-repair-dualwrite.sh`).
- **Cinco rondas de un verificador adversarial externo** (Codex/GPT-5, vendedor distinto). Las cinco cerraron en `break`. La ronda 5 rompio una afirmacion que la ronda 4 habia dado por buena — que el digito del cursor demostraba procedencia — fabricando un cursor valido, y encontro que "revisar los llamantes de una funcion" no habia probado que fuera la unica implementacion.
- **Sin medir**: `triage-scan.py` no se ha corrido sobre el corpus grande de un proyecto del usuario.

## [2.12.2] - 2026-09-09
### Changed
- **El snippet de continuidad ahora transmite lo que fallo, no solo lo que salio.** Las tres lineas fijas de `/checkpoint-3t` Step 8 (`Retomamos` / `Lee` / `Proximo paso`) solo llevaban resultados, asi que la sesion siguiente volvia a intentar el enfoque que ya se habia descartado y se expandia sin final acordado. Dos cambios acoplados:
  - **Nueva seccion obligatoria `## Callejones sin salida` en el session file** (Step 2). Una linea por callejon con tres partes: que se intento, por que fallo (con evidencia) y que hacer en su lugar. Cuenta un enfoque abandonado a mitad, una medicion mal calibrada, una herramienta que no servia, un diseno que un revisor rompio, una hipotesis que los datos refutaron. NO cuenta un bug arreglado (`## Bugs fixed`) ni trabajo a medias (un pendiente). Es la unica informacion de la sesion que nadie puede recuperar leyendo el resultado — todo lo demas del archivo registra lo que SI salio.
  - **El snippet pasa de 3 lineas a 6: 4 obligatorias y 2 condicionales** (Step 8). Nuevas: `No repitas: <callejones>` — copia condensada de esa seccion, solo los que afectan al proximo paso, con el "que hacer en su lugar" incluido; y `Terminas cuando: <done-bar>` — el entregable concreto y su limite de alcance. Cada una se **omite entera** si no aplica (seccion en "Ninguno", o proximo paso exploratorio cuyo final no se puede nombrar): un done-bar inventado es peor que ninguno, porque la sesion siguiente lo trata como acordado con el usuario. `Proximo paso` ademas arrastra ahora los umbrales ya acordados, para que no se renegocien. La linea `Antes de actuar, dime en 3 lineas donde quedamos.` sigue invariable y va sola al final. 8a y 8b llevan el ejemplo real de las 6 lineas y la regla de que terminal y session file impriman lo mismo.
  - Misma seccion anadida al skill hermano `~/.claude/commands/checkpoint-paperclip.md`, que comparte la estructura de session file pero no tiene Step 8.
  - Sin cambios de codigo: solo plantillas. Las instalaciones que tengan el marketplace registrado en `known_marketplaces.json` lo reciben por el auto-update de `SessionStart` (el hook activa `autoUpdate` para `3-tier-memory-marketplace`; sin esa entrada no hace nada) y despues el mismo hook copia el template a `.claude/commands/` cuando difiere de la copia congelada. Una instalacion sin marketplace (por ejemplo cargada con `--plugin-dir`) actualiza a mano. Compatibilidad: un session file anterior a 2.12.2 no tiene la seccion nueva y sigue siendo valido — Step 8 omite la linea `No repitas:` cuando falta, sin migrar nada.

## [2.12.1] - 2026-09-03
### Fixed
- **Headers de prioridad ausentes en `_pendientes.md` mandaban a cuarentena los pendientes nuevos.** El compactador ancla cada `pendiente.add` bajo un header que empiece por `## alta`, `## media` o `## baja` (sin distinguir mayusculas). Instalaciones anteriores a 2.12.0 usan a veces otros headers (`## Abiertos`, `P0 — ...`, secciones por semana o por tema): de 38 proyectos locales medidos el 2026-09-03, 9 no tenian al menos uno de los tres. Nuevo `bin/normalize-pendientes.py`: anade SOLO los headers que faltan (pegados a su vecino canonico: tras la seccion del que le precede en el orden Alta/Media/Baja, o antes del que le sigue; los tres antes de `## Related` si no hay ninguno; si los existentes estan desordenados no se reordenan), nunca mueve ni borra items ni secciones, conserva LF/CRLF, toma el lock del journal y escribe con el `replace` con reintento del compactador (`journal-compact.py`, que en el plugin siempre esta al lado; si faltara, `os.replace` sin lock); idempotente. El hook SessionStart lo corre antes de compactar y avisa `NORMALIZADO: _pendientes.md — headers_added=N (...)` solo cuando anadio algo; nadie tiene que correr nada a mano. `/audit-3t` check 13 lo reporta en dry-run. Test `bin/test-normalize-pendientes.sh` (14 casos, 19 comprobaciones, incluidos CRLF conservado, headers preexistentes desordenados y el fin a fin: tras normalizar, `pendiente.add` compacta sin cuarentena; control: sin normalizar va a cuarentena). Medido en macOS y Linux (docker `python:3.12-slim`); el hook SessionStart probado con stdin JSON sobre un proyecto temporal (avisa la primera sesion, silencio la segunda). Aplicado el mismo dia a los 9 proyectos locales afectados: 0 items movidos.

## [2.12.0] - 2026-09-03
Plataformas (medido 2026-09-03): `bin/test-journal-race.sh` y `bin/test-journal-guard.sh` pasan en macOS (Darwin 25.5, bash 3.2), Linux (contenedor `python:3.12-slim`, kernel 6.8, Python 3.12.14, bash 5.2) y Windows (GitHub Actions `windows-latest`, Git Bash 5.3, Python 3.12.10 nativo). En Windows ademas una sonda directa de la primitiva del lock — 16 procesos x 40 rondas compitiendo por el mismo `os.mkdir`, exactamente 1 ganador en las 40 — confirma que `CreateDirectoryW` es atomico entre procesos. Run: https://github.com/vzert/3-tier-memory/actions/runs/33776716992. Dos bugs solo visibles en Windows salieron de esa corrida y estan corregidos abajo (lock huerfano al liberar; guardia apagada por rutas POSIX).

### Added
- **Journal de eventos + compactador unico para `memory/`.** Varias sesiones o subagentes pueden hacer checkpoint en la misma maquina a la vez; Claude Code no impide que uno pise las lineas del otro en un indice compartido — solo avisa (medido: `Write` con copia vieja perdio 2/2 lineas). Desde esta version los indices Tier 2 (`_pendientes.md`, `pendientes/YYYY-MM.md`, `_session-index.md`, `_learnings.md`, `_plans-index.md`, `_research-index.md`) y la numeracion de reglas en `learnings/<topic>.md` no se editan directo: cada cambio es un **evento** y un solo **compactador** los aplica bajo lock. Markdown sigue siendo la verdad; sin dependencias nuevas (bash + python3).
  - `bin/journal-emit.py`: un archivo JSON por evento en `memory/.journal/pending/` (nombre unico por construccion: timestamp UTC + session + pid + secuencia; `O_EXCL` con reintento; si no puede escribir deja copia en `failed/` y sale con 2 — nunca se descarta en silencio). Seis tipos: `pendiente.add`, `pendiente.resolve` (ids hash visibles como `_id: p-…_`), `session.add`, `learning.add` (numero de regla asignado bajo el lock), `plan.upsert`, `research.upsert`. Escapa `|` en celdas de tabla.
  - `bin/journal-compact.py`: lock `mkdir` en `memory/.journal/.lock` con `acquired_at` + owner, TTL 60 s, robo de lock huerfano por exactamente un proceso; aplica en orden de nombre como deltas anclados (insertar bajo header, borrar linea por id, llenar celda por id — las ediciones a mano sobreviven); escribe cada `.md` a tmp + rename; mueve el evento a `applied/YYYY-MM/`; re-aplicar es no-op. Evento invalido, ancla borrada o colision de id → `quarantine/` con un `.reason` al lado. La poda de sesiones (10), planes y research completados (5) se hace aqui y **siempre por fecha, nunca por posicion** (podar por posicion borraba una fila mas nueva cuando un `completed` viejo se re-aplicaba).
  - Cuando compacta: SessionStart (antes de inyectar memoria), UserPromptSubmit (solo si `pending/` no esta vacio), y ultimo paso de `/checkpoint-3t`, `/save-learning`, `/consolidate-3t`.
- **Guardia estricta opcional** `bin/journal-guard.sh` (hook PreToolUse `Edit|Write|MultiEdit`). Con `journal_strict=1` en `memory/.memory-config` deniega la edicion directa de `memory/_*.md` y `memory/pendientes/YYYY-MM.md` con el mensaje "usa journal-emit". Apagada por defecto; `journal_strict=0` para una edicion manual deliberada (merge de reglas en `/consolidate-3t`); el hook lee el archivo en cada llamada. Medido en Claude Code 2.1.259 con `claude -p`: el deny se honra con allow-list (decision JSON y exit 2), en `acceptEdits`, `bypassPermissions` y `auto`, y con el hook cargado desde el plugin (`--plugin-dir`). Versiones anteriores ignoraban el deny en algunas configuraciones (issues 18312 y 37210): la guardia es un recordatorio con dientes, el journal es el mecanismo de seguridad.
- **`/status-3t` y `/audit-3t` reportan el journal**: `pending`, `quarantine`, `applied`, edad del lock (huerfano si > 60 s) y estado de `journal_strict`. Los eventos en cuarentena se listan con su `.reason`; nunca se borran solos.
- **Reintento de `os.replace`** en `bin/journal-compact.py` (`replace_with_retry`, 5 intentos; entre intentos espera 50, 100, 150 y 200 ms) ante `PermissionError`: cubre la escritura de cada `.md`, los marcadores del lock y el movimiento de eventos a `applied/` y `quarantine/`. Motivo: en Windows un antivirus o el indexador pueden tener el archivo abierto un instante y el `rename` falla con acceso denegado. Otros errores (`FileNotFoundError`) no se reintentan. Caso en `test-journal-race.sh` (Complementaria 4: 4 fallos transitorios y exito, 5 fallos y excepcion, `move_to` con 3 fallos, `FileNotFoundError` sin reintento; control negativo con el reintento apagado: 3 de 4 subcasos fallan).
- **Liberar el lock con reintento** (`rmtree_with_retry`, 5 intentos). En Windows, borrar `acquired_at` mientras otro compactador lo esta leyendo (lo hace cada 50 ms mientras espera) falla con `PermissionError` y `rmtree(ignore_errors=True)` lo tragaba: el lock quedaba huerfano hasta el TTL de 60 s y los demas compactadores salian `busy` sin aplicar nada (medido en `windows-latest`: 1 de 5 ensayos de Fase 2, 21 s). Mismo reintento en el robo de lock. Si el sello inicial del lock falla, el lock sigue valido por la mtime del directorio en vez de abortar con el lock tomado. Casos e) y f) en `test-journal-race.sh`.
- **Guardia en Git Bash (Windows)**: el JSON del hook trae rutas POSIX (`/tmp/...`, `/c/Users/...`) pero `python3` es nativo; MSYS convierte `MEMORY_DIR` (variable de entorno) y no el JSON, `relpath` entre ambas empezaba con `..` y la guardia se apagaba en silencio (6/6 casos de deny vacios). `journal-guard.sh` normaliza con `cygpath -w` las rutas que empiezan con `/`; el test anade 4 casos con rutas nativas (`C:\...`) cuando `cygpath` existe.
- **Pruebas** `bin/test-journal-race.sh` (2 workers x 15-16 eventos contra 2 compactadores simultaneos, 5/5 corridas limpias; un agente solo sin lock residual en < 1 s en POSIX y < 3 s en Git Bash, donde arrancar 10 procesos python tarda ~1 s; lock huerfano robado exactamente una vez; replay byte a byte identico; reintentos de `os.replace` y de la liberacion del lock) y `bin/test-journal-guard.sh` (19 casos de la guardia, 23 en Git Bash; el arnes exige stderr vacio para no aceptar un traceback como "no bloquea").

### Changed
- `templates/checkpoint-3t.md` (Steps 2, 3a, 3b, 4, 5, 6c por eventos; Step 5a compacta antes de 5d/6; Step 5b ya no poda a mano), `save-learning.md`, `consolidate-3t.md` (solo las reflexiones van por evento; merges y supersedes siguen directos, con compactacion antes y despues), `backfill-3t.md`, y los commands `backfill.md`, `migrate.md`, `setup-memory.md`: escriben los indices por eventos, con rama "Fallback (no JBIN)" para instalaciones sin los scripts.
- `bin/enrich-memory.py --only creado,id` asigna el `_id` hash a pendientes existentes (idempotente); `/checkpoint-3t` lo corre en el Step 3-pre.
- `bin/session-start.sh` y `bin/recall.sh` compactan los eventos huerfanos; SessionStart avisa si hay eventos en cuarentena.
- Nota: el fix de los templates no llega a las copias congeladas en `.claude/commands/` de otros proyectos hasta que reciban el auto-update o se re-corra `/setup-memory` (misma limitacion que 2.11.2).

## [2.11.2] - 2026-08-18
### Fixed
- **`/checkpoint-3t` Step 6c pedía `git commit --amend` para embeber el hash del propio commit dentro de ese commit — un punto fijo que no existe.** Grabar el hash `H1` en un archivo trackeado y luego amendear cambia el arbol, lo que produce un hash nuevo `H2 ≠ H1`; el hash recien grabado queda obsoleto de inmediato. En sesiones reales esto producia loops de re-amend, abandono silencioso, o un falso "listo" — en los tres casos el hash grabado terminaba apuntando a un commit huerfano, peor que no grabarlo. Fix: se elimina el amend. El hash se graba como forward-reference sin comitear y se resuelve solo en el commit del proximo checkpoint — exactamente el mismo patron que el template ya usaba para el snippet `## Como retomar` de Step 8. Reportado en [#8](https://github.com/vzert/3-tier-memory/issues/8). Nota: el fix del template solo alcanza instalaciones nuevas o que reciban auto-update; copias ya congeladas en `.claude/commands/checkpoint-3t.md` de proyectos existentes mantienen el bug hasta que se re-corra `/setup-memory` o se apliquen manualmente.

## [2.11.1] - 2026-08-18
### Fixed
- **Nunca se instalan los comandos `-3t` en el ambito USER.** Si la sesion se abre desde `$HOME`, `"$CLAUDE_PROJECT_DIR/.claude/commands"` **es** `~/.claude/commands` — el ambito global, no el del proyecto. El hook (y `/setup-memory` y `/migrate`, que escriben ahi directamente) dejaban una copia global de cada comando, y a partir de ese momento el usuario ve `/checkpoint-3t` DUPLICADO (user + project) en todos sus proyectos, de forma permanente y sin ninguna pista de su origen — ademas la copia global se queda vieja, porque el auto-update solo toca las locales. Condiciones para caer en esto: que exista memoria para `$HOME` (Model B en `~/memory/`, o auto-memory en `~/.claude/projects/-Users-<user>/memory/`) y abrir una sesion desde `~`; es exactamente lo que hace quien prueba el plugin por primera vez sin entrar a un proyecto. Ahora el hook detecta el caso, se salta la escritura de comandos (la inyeccion de memoria sigue normal) y explica por que; `/setup-memory` y `/migrate` llevan la misma guarda documentada. Reportado por un usuario que encontro dos `/checkpoint-3t`, uno "user" y uno "project".

### Added
- **`bin/test-parser.sh` cubre la guarda de ambito** (25 casos): que no instala comandos cuando `$CLAUDE_PROJECT_DIR` es `$HOME` —probado con un `HOME` falso, sin tocar el real— y el control de que si los instala en un proyecto normal.

## [2.11.0] - 2026-08-17
### Fixed
- **El parser de `_pendientes.md` descartaba en silencio toda seccion fuera de `## Alta/Media/Baja` (`bin/session-start.sh`).** Un `## <header>` no reconocido ponia `current = None`, asi que sus items nunca entraban a un bucket — y como `total` se calculaba DESPUES del descarte, el encabezado del bloque imprimia un numero plausible pero falso. El fallo era invisible: se ve igual que "no hay pendientes". Medido en 12 proyectos reales: el proyecto A inyectaba **0 de 15** pendientes (su archivo usa `## Abiertos`, nunca tuvo secciones de prioridad); el proyecto B 1 de 11; el C 86 de 109; el D 540 de 546. Las secciones desconocidas ahora caen en un bucket `otros` que se muestra al final; las secciones cerradas (`Como usar`, `Related`, `Completados`, `Scope`) se siguen saltando a proposito.
- **Items fuera de toda seccion tampoco se descartan.** Un pendiente escrito en el preambulo del archivo (antes del primer `## `) se perdia igual que los de seccion desconocida — real en un proyecto del usuario. El parser arranca en el bucket `otros` y salta el frontmatter YAML explicitamente.
- **Items bajo secciones cerradas se reportan en vez de desaparecer.** `## Completados`/`## Scope`/`## Related`/`## Como usar` se siguen excluyendo de la inyeccion (es correcto), pero ahora el bloque dice cuantos y de que seccion — 16 en el proyecto D, 7 en otro y 2 en un tercero. La regla es que nada se cae en silencio, ni siquiera lo que se excluye a proposito.
- **El match de secciones cerradas esta anclado, no es por prefijo.** Comparar con `low.startswith(...)` tragaba secciones VIVAS enteras: `## Notas pendientes` empieza con `## notas`, `## Scope expansion tasks` con `## scope` — y sus items se restaban del auto-chequeo, o sea desaparicion silenciosa con el tripwire callado, el mismo fallo por otra puerta. Ahora se compara con un regex anclado al final que admite solo un sufijo acotado (`## Completados (2026-03-23)`, `## Cómo usar este archivo`), nunca texto libre.
- **La deteccion de frontmatter ya no se traga el archivo.** El toggle disparaba con cualquier `---`, asi que una regla horizontal a media pagina activaba el salto **para el resto del archivo** — una regresion peor que el bug original, capaz de suprimir un proyecto completo. Ahora solo cuenta como frontmatter si el `---` es la primera linea no vacia.
- **El auto-chequeo corre ANTES del corto por `total == 0`.** La supresion total es precisamente el caso que este release vino a arreglar (el proyecto A inyectaba 0 de 15), y el chequeo estaba despues del `sys.exit(0)`: un archivo cuyos items caian todos en secciones cerradas salia mudo. Ahora imprime la linea `ESTRUCTURA` aunque no haya nada que inyectar.
- **`bin/test-parser.sh`** — 23 regresiones del parser y del detector, cada una un fallo que ya ocurrio en produccion o que la verificacion adversarial encontro antes de publicar. Sin dependencias. Contra el parser de 2.10.0 falla 4 de 7 de los casos del parser, y con el detector saboteado fallan sus 15 casos — o sea que el arnes no acepta no-evidencia: stderr va aparte, se exige salida limpia y el marcador exacto, porque una version anterior de estas mismas pruebas daba `ok` ante un traceback.
- **El auto-chequeo normaliza igual que la clasificacion.** Clasificaba con `strip()` pero contaba con un regex anclado a columna cero, asi que un `  - [ ]` indentado producia un desajuste falso permanente.
- **Los avisos de estructura se recortan a 3 secciones + contador.** Un proyecto del usuario organiza el archivo por fecha/tarea y tiene 7 secciones no canonicas: listarlas todas metia una linea de 300+ chars en cada sesion — el ruido que este release vino a quitar.
- **ALTA ya no se oculta por el cap.** El cap plano de 10 items cortaba por prioridad: un proyecto con 13 ALTA solo veia 10. Ahora ALTA se muestra completa (techo duro de 25) y el cap aplica al resto; si el techo recorta ALTA, el bloque lo declara (`OJO: solo 25 de 482 ALTA caben aqui`) en vez de omitirlo en silencio.

### Changed
- **El cuerpo de cada pendiente se trunca a 120 chars en el bloque SessionStart.** Un pendiente puede pasar de 900 chars; inyectarlo entero en CADA sesion ahoga el prompt real del usuario. Se corta en frontera de palabra, cierra cualquier `**` abierto y marca con `…`. El detalle completo sigue en `_pendientes.md`, que el agente abre si el item resulta relevante.

  Efecto neto por proyecto (bytes del bloque de pendientes, parser viejo vs nuevo, medido ejecutando ambos contra los mismos archivos): **el bloque encoge donde estaba inflado y crece donde estaba roto** — la correccion de conteo manda sobre el ahorro, no al reves.

  | proyecto | viejo | nuevo | |
  |---|---|---|---|
  | proyecto E | 15407 | 4341 | −72% |
  | proyecto F | 7590 | 2091 | −73% |
  | proyecto G | 8715 | 2604 | −71% |
  | proyecto C | 4210 | 2294 | −46% |
  | proyecto H | 4346 | 2486 | −43% |
  | proyecto I | 1500 | 1317 | −13% |
  | proyecto D | 3131 | 5310 | **+69%** — 482 ALTA: ahora muestra 25 en vez de 10 |
  | proyecto B | 385 | 1797 | **+366%** — recupera 10 items que estaban ocultos |
  | proyecto A | 0 | 1960 | inyectaba **nada**; ahora sus 15 items |

### Added
- **Auto-verificacion de estructura en el hook SessionStart.** La leccion del bug anterior no es "faltaba un header" sino que **el hook fallaba en silencio y nadie comparaba su output contra el archivo**. Ahora el hook audita su propio parseo y emite una linea `ESTRUCTURA de _pendientes.md:` cuando detecta (a) secciones fuera del esquema de prioridad, (b) encabezados duplicados (`## Media prioridad` dos veces, real en 2 proyectos), (c) items `- [ ]` bajo secciones cerradas que por eso no se inyectan (real en el proyecto D: 16 sin cerrar bajo `## Completados`/`## Scope`), o (d) un desajuste entre las lineas `- [ ]` clasificables del archivo y las clasificadas. En proyectos con estructura sana no imprime nada.
- **El hook SessionStart detecta por si mismo un hook local duplicado.** Hasta ahora la deteccion vivia solo en `/migrate` y `/audit-3t` — dos comandos opt-in que se corren una vez al adoptar el plugin y nunca mas, asi que una instalacion podia pagar el corpus dos veces (una cruda, una curada) durante meses sin que nada lo dijera. El hook ya corre en cada sesion de cada instalacion: ahora lee `settings.json`/`settings.local.json` del proyecto, busca una entrada `SessionStart`/`UserPromptSubmit`/`PreCompact` cuyo script exista, lea `_pendientes.md` y lo haga `echo`, mide cuanto vuelca y emite UNA linea apuntando a `/migrate`. Ignora su propio registro (`${CLAUDE_PLUGIN_ROOT}`) y las entradas huerfanas (script inexistente — eso lo reporta `/migrate`). Validado contra el estado pre-limpieza de 8 instalaciones reales: las detecta todas, con cero falsos positivos en 17 proyectos ya limpios.

- **`/migrate` ahora resuelve el hook legacy que duplica al plugin.** El comando detectaba estas entradas pero se abstenia explicitamente cuando el script existia en disco ("not removing, verify this is intentional") — justo el unico caso que de verdad duplica contexto. Dos instalaciones anteriores al plugin (marzo 2026) llevaban meses inyectando los pendientes crudos ADEMAS del bloque curado: 31.5 KB extra por sesion en una de ellas. Ahora `/migrate` clasifica cada linea del script (emision duplicada / protocolo duplicado / genuinamente custom, tratando placeholders sin sustituir como texto muerto), mide los bytes que inyecta, y ofrece recortarlo conservando solo lo propio — o borrarlo junto con su registro si no queda nada custom.

## [2.10.0] - 2026-06-22
### Added
- **Redacción determinista de secrets en `memory/` (`bin/scan-secrets.py`).** `/checkpoint-3t` corre `git add memory/` + commit, así que en cualquier proyecto donde `memory/` NO esté en `.gitignore`, un secret capturado verbatim en un digest (sessions/plans/research) se commitea y, al hacer push, se filtra. Una *regla* de "acuérdate de redactar" es frágil (el agente la olvida); la garantía es un escáner determinista, mismo patrón que el frontmatter-seal (#24). Detecta shapes de alta confianza (AWS `AKIA…`, GitHub `ghp_…`/`github_pat_…`, OpenAI/Anthropic `sk-…`, Google `AIza…`, Slack `xox…`, Stripe `sk_live_…`, JWT, bloques `BEGIN … PRIVATE KEY`) + una regla genérica `key = valor` con gate de entropía (solo dispara en valores alfanuméricos mixtos, no en prosa). Reemplaza solo el VALOR por `<REDACTED>`; salta `$VAR`/`<REDACTED>`/placeholders → idempotente, atómico, nunca toca el resto del archivo, nunca imprime el secret (output enmascarado).
- **Enforcement en 3 capas** (prevención + detección): `/checkpoint-3t` Step 5d y `/save-learning` Step 3c redactan en `--apply` ANTES del commit (la capa que previene la fuga); `/audit-3t` y el hook SessionStart escanean en `--count` y avisan (warning-only).

### Fixed
- **`UnicodeEncodeError` en Windows con consola cp1252 (`enrich-memory.py`, `ensure-frontmatter.py`, `scan-secrets.py`).** Los tres scripts imprimen caracteres como `→`/`—`/`…` en su output; en Windows la codificación de `stdout` depende del codepage de la consola (o del locale, cuando se invoca vía `python3 script.py` bajo command substitution como hace `session-start.sh`), no de UTF-8. Con cp1252 (default en muchas instalaciones de Windows en español/inglés) el `print()` truena. Cada script ahora fuerza `sys.stdout.reconfigure(encoding="utf-8")` al arrancar, independiente del locale del shell que lo invoque.

### Notes
- **Si corriste `/migrate` antes de esta version y tenias un hook local propio, el comando te lo dejo pasar.** Hasta 2.10.0, al encontrar una entrada de hook cuyo script SI existia en disco, `/migrate` respondia "Found existing custom hook — not removing. Verify this is intentional" y seguia de largo — justo el unico caso que de verdad duplica contexto. Vuelve a correr `/migrate`: ahora clasifica el script, mide lo que inyecta y ofrece recortarlo conservando lo tuyo. De donde vienen: **de una receta que este repo publico**. El documento `playbook-3tier-memory-V2.md`, incluido en el primer commit (`3a59a09`, 2026-04-02) y borrado al dia siguiente (`6801bcb`, "chore: remove outdated playbook"), instruye textualmente crear `.claude/hooks/session-start.sh` y registrarlo en `settings.json` — la forma exacta de todos los ejemplares encontrados. Nunca estuvo dentro de `plugins/`, asi que el marketplace no lo distribuyo y no esta en ningun clone instalado; el codigo del plugin nunca escribio esos hooks y el README nunca lo indico. Pero la receta existio, y los proyectos armados con ella arrastran el hook al copiarse el scaffold de uno a otro. Por eso la deteccion se movio al hook SessionStart en vez de dejarla en un comando opt-in.

- La redacción protege commits FUTUROS. Cualquier key ya pusheada está comprometida y **debe rotarse** — `git rm`/redacción no des-filtra el historial (GitHub cachea forks/PRs, los scrapers indexan en segundos). Tanto el gate como el audit lo advierten explícitamente cuando `secrets_redacted/found > 0`.
- Reportado por un usuario cuyo agente commiteó y pusheó por error una carpeta de memoria con keys reales en texto plano.
- El fix de encoding fue reportado por un usuario en Windows; lo había resuelto localmente exportando `PYTHONIOENCODING=utf-8`, pero eso no cubre invocaciones del plugin que no pasan por su shell (p. ej. el hook SessionStart). No afecta memoria ya escrita — solo el output de estos tres scripts.

## [2.9.4] - 2026-06-22
### Fixed
- **Encoding canónico de ruta de proyecto.** El encoding del directorio del proyecto usaba `sed 's|/|-|g'`, que solo reemplaza barras. Claude Code codifica la carpeta en `~/.claude/projects/` reemplazando **todo carácter no alfanumérico** por `-` (barras, espacios, puntos, guiones bajos). En proyectos con espacios o puntos en la ruta (p. ej. `…/Vecino Seguro/Panel PHP`), los hooks y comandos calculaban una carpeta equivocada — el índice de backfill/recall caía en una ruta inexistente. Ahora todos usan `sed 's/[^A-Za-z0-9]/-/g'`, idéntico a la codificación de Claude Code. Reportado por un usuario que lo encontró y parchó a mano. (19 ocurrencias en `bin/`, `templates/`, `commands/`).

### Notes
- Para rutas sin espacios/puntos/guiones bajos el resultado no cambia, así que las instalaciones existentes en rutas "limpias" no necesitan migración. Solo las rutas con esos caracteres construían carpetas equivocadas; los comandos son idempotentes, así que basta re-correrlos tras actualizar.

## [2.9.3] - 2026-06-22
### Added
- **`/audit-3t` detecta datos volátiles en MEMORY.md.** Tier 1 (MEMORY.md) debe ser orientación ESTABLE (protocolo + punteros), nunca números en vivo — nada lo refresca, así que cualquier dato computado/volátil (conteos de corpus, rangos de fecha, "latest session: X") se queda stale en silencio. El audit ahora lo marca (warning-only) y recomienda mover esos números a `/status-3t`, que los computa on-demand.

### Notes
- Diseño deliberado: NO se añade una instrucción de "mantener MEMORY.md actualizado" — eso re-introduciría la fragilidad de delegar una garantía mecánica al agente (regla #57) y duplicaría lo que `/status-3t` ya computa. El fix correcto es no almacenar datos volátiles en Tier 1, y detectar la deriva con audit.

## [2.9.2] - 2026-06-22
### Added
- **Aviso de checkpoint consciente del contexto (`bin/context-nudge.sh`, hook UserPromptSubmit).** Sugiere `/checkpoint-3t` cuando la conversación cruza una fracción configurable del window del modelo, calculada desde el **uso real de tokens del transcript** (`input + cache_read + cache_creation`). De-dupe por bucket de 10% (no molesta cada turno). Independiente del auto-compact del harness.
- **Configurable** (el harness no expone la variante `[1m]`, así que el window es un knob): `THREET_CONTEXT_WINDOW` (default 200000; pon 1000000 en modelos de 1M) y `THREET_CHECKPOINT_RATIO` (default 0.8).

### Fixed / Notes
- **Aviso prematuro de checkpoint en modelos de 1M.** El plugin NO hardcodeaba 200k — el recordatorio salía del hook PreCompact, que es puramente reactivo al auto-compact de Claude Code (que dispara ~200k y no escala a 1M; el harness solo permite on/off vía `DISABLE_AUTO_COMPACT=1`, sin setting de umbral). El nuevo aviso por uso real reemplaza esa dependencia y escala al window que configures. README documenta ambos lados (deshabilitar auto-compact + configurar el window del plugin).

## [2.9.1] - 2026-06-22
### Added
- **Sello de frontmatter determinista (`bin/ensure-frontmatter.py`).** Los archivos Tier-3 los escribe el agente siguiendo `/checkpoint-3t` y `/save-learning`, pero nada verificaba que llevaran su bloque `---`; sobre un corpus grande algunos terminaron sin frontmatter, corriendo degradados en silencio (recall default 5, sin type/date). Ahora un sello determinista lo garantiza, en 3 puntos:
  1. **Prevención (fuente)**: paso final en `/checkpoint-3t` (Step 5c) y `/save-learning` — tras escribir los archivos, el sello antepone un bloque mínimo (type/date/status) a cualquier archivo que lo necesite. Convierte "el agente olvidó el frontmatter" en un no-op autocorregido.
  2. **Detección**: `/audit-3t` cuenta archivos sin frontmatter; SessionStart emite un warning de una línea (sin mutar nada).
  3. **Reparación**: `/enrich-3t` corre el sello antes de la pasada de importance, así los archivos recién sellados se puntúan en vez de saltarse.
- Sello solo de structure (type/date/status), nunca importance — eso es trabajo de enrich (su heurística + dry-run). Idempotente, atómico, nunca toca el body. Scope = archivos top-level de carpetas tipadas (mismas unidades que indexa el recall); `.md` anidados (snapshots/attachments) se dejan intactos.

### Notes
- Origen: al correr `/enrich-3t` en un proyecto del usuario aparecieron 34 learnings (+ ~36 plans/research/reference) sin frontmatter, todos creados por checkpoint a lo largo del tiempo — garantía mecánica delegada a un agente sin enforcement. Generaliza la regla #53/#55: no dependas del agente para garantías mecánicas.

## [2.9.0] - 2026-06-21
### Added
- **Consolidación dirigida por índice + early-exit (`/consolidate-3t` reescrito).** Antes el comando escaneaba a ciegas todo el corpus de learnings (O(n²) semántico) — el costo era proporcional al TAMAÑO, no al número de duplicados reales. Ahora un pre-filtro determinista (`bin/find-dup-candidates.py`) calcula solapamiento Jaccard sobre los tokens del índice de recall y surfacea solo los pares candidatos; los agentes juzgan ese set pequeño. Si nada supera el umbral, **early-exit "corpus limpio" sin gastar un solo agente**. En un corpus real de 1.349 learnings: de un fan-out multi-agente a un script <100ms que emite ~18 pares. Umbral ajustable con `DUP_JACCARD_THRESHOLD` (default 0.5).
- **`/enrich-3t` (nuevo comando) — backfill de features v2.8.0 sobre corpus legacy.** Las features de recall/decay solo se escribían en archivos NUEVOS, así que en una memoria pre-existente recall corría degradado (todo `importance` = default 5) y el staleness nunca disparaba (sin `_creado:`). `enrich-3t` rellena ambos campos en archivos existentes: deriva `_creado:` del slug `_origen` (o del `date:` del archivo enlazado, o mtime), y asigna `importance:` heurístico. DRY-RUN por defecto, idempotente, escritura atómica, nunca toca el texto. Nuevo `bin/enrich-memory.py`.
- **Checks de escala en `/audit-3t`.** Presupuesto Tier 2 (avisa cuando un índice supera 60 líneas / 120 chars-por-línea / 40KB — "almacena en vez de coordinar", recomienda sharding por familia). Backlog de pendientes (>50 abiertos). Detección de **wikilinks rotos** vía `bin/check-wikilinks.py` determinista (escala a cientos de links; antes solo verificaba presencia, no validez). Backlog también en `/status-3t`.
- **Convención de archival + exclusión de scan.** `memory/archive/`, `*.bak`, `*.zip`, `*.archived.md`, `*-archived-*.md` se excluyen del índice de recall, del rebuild lazy, y de consolidate/audit. Evita que clutter archivado contamine recall y consolidación.

### Notes
- Migración: corre `/enrich-3t` UNA vez por proyecto pre-v2.8.0 para que recall y staleness operen sobre el corpus existente. Es idempotente (re-correrlo es no-op).
- Se descartó retirar la inyección "REGLAS CRITICAS" de SessionStart (ya es solo un conteo de ~1 línea, sirve un rol distinto al recall por turno).

## [2.8.0] - 2026-06-21
### Added
- **Recall por relevancia (nuevo hook `UserPromptSubmit`).** En cada turno, el plugin cruza el prompt del usuario contra la memoria y le inyecta las 3-4 unidades más relevantes (reglas, sesiones, pendientes, planes, research). Cierra la mayor brecha frente al sistema nativo de Claude, que sí surfacea memoria relevante por turno. Motor 100% léxico (BM25-lite + IDF), cero dependencias. `score = relevancia × recencia(decay por tipo) × importancia`. Silencio cuando nada supera el umbral (no contamina contexto). Nuevos: `bin/recall.sh`, `bin/build-recall-index.py`.
- **Índice de recall derivado** en `~/.claude/projects/<encoded>/.recall-index.jsonl` (junto a `.backfill-progress.json`, per-máquina, nunca commiteado). Se reconstruye solo cuando algún archivo de `memory/` es más nuevo que el índice (~70ms por turno).
- **`importance: 0-10` (salience) opcional** en frontmatter de sessions y learnings. `/checkpoint-3t` puntúa salience al crear; alimenta el ranking del recall. Default 5. Retrocompatible.
- **Señales de staleness/decay.** SessionStart marca `⚠ posible stale` los pendientes con `_creado:` > 30 días y empuja a reconciliarlos. `last_verified: YYYY-MM-DD` opcional en learnings. `/audit-3t` y `/status-3t` reportan pendientes stale y learnings que necesitan revisión.
- **`/consolidate-3t` (nuevo comando)** — higiene periódica de memoria: dedup de learnings, resolución de contradicciones por **supersedes** (conserva ambos, no sobrescribe — patrón de knowledge graphs temporales), y reflexión de sesiones recientes en reglas de mayor nivel (estilo Generative Agents).

### Fixed
- **Conteo de learnings roto en SessionStart.** El grep contaba bullets `- ` pero el Quick Reference usa lista numerada (`1.`, `2.`), así que "REGLAS CRITICAS: N" nunca aparecía y el antipatrón `grep -c || echo 0` emitía `"0\n0"` rompiendo el `[ -gt ]`. Ahora cuenta `^([0-9]+\.|[-*] )` y sanea el valor.

## [2.7.1] - 2026-05-15
### Added
- **Step 8 "Como retomar" en checkpoint** — `/checkpoint-3t` ahora genera un snippet copiable de 3 lineas (plantilla fija: contexto + ruta-session + proximo-paso + instruccion de resumir antes de actuar) que el usuario puede pegar en una nueva sesion despues de `/exit` o `/clear` para retomar contexto sin pensar. El snippet se imprime al terminal con separadores visuales Y se persiste en una nueva seccion `## Como retomar` dentro del session file (resistente a cerrar terminal sin copiar).

## [2.7.0] - 2026-05-15
### Changed
- **SessionStart inyecta pendientes como directiva, no como contador.** El hook CLI ahora lista los pendientes abiertos inline (cap 10 items, ordenados por prioridad y edad) con framing imperativo: "Antes de responder, verifica si la peticion del usuario se relaciona con alguno de estos items...". Con los items en contexto inicial el agente puede detectar resoluciones implicitas durante el flujo natural de trabajo. Rama Paperclip preservada.
- **Checkpoint Step 3 ahora corre en dos fases.** Step 3a reconciliacion (enumera CADA pendiente existente y lo clasifica como resolved/still-open/superseded/abandoned, imprimiendo tabla al usuario antes de continuar) corre PRIMERO. Step 3b extraccion de nuevos corre despues. El orden importa: con extraccion primero, la reconciliacion se volvia un afterthought.
- **Formato de pendiente nuevo incluye `_creado: YYYY-MM-DD`.** Habilita ordenamiento por edad en SessionStart y deja camino abierto para senales de staleness futuras. Pendientes legacy sin `_creado:` siguen funcionando (ordenados al final del bucket).

### Fixed
- Pendientes que se resolvian indirectamente en sesiones posteriores quedaban como zombies en `_pendientes.md`, inyectandose en cada SessionStart sin reflejar la realidad. La causa raiz eran dos: (1) pendientes invisibles durante la sesion que los resolvia, (2) reconciliacion como parentesis al final del Step 3 de checkpoint.

## [1.7.0] - 2026-04-03
### Changed
- /checkpoint Step 5 now actively SCANS for plan/research signals instead of passively waiting. Detects plan mode usage, ExitPlanMode, web searches, comparisons, and investigation keywords.
- Session log template now includes ## Plans and ## Research sections with wikilinks to _plans-index and _research-index
- CORE RULE updated: plans/research are "scan for signals" not "only if applicable"

### Fixed
- Plans created in plan mode were not being registered in memory
- Research (web searches, doc lookups, comparisons) was silently dropped at checkpoint

## [1.6.0] - 2026-04-03
### Added
- `/3-tier-memory:migrate` command — for projects that already have memory/ from the playbook. Installs local commands, verifies bridge, creates missing indexes, runs audit. Does NOT overwrite existing data.

### Changed
- `setup-memory` now detects existing memory and redirects to `migrate` instead of stopping

## [1.5.0] - 2026-04-03
### Added
- SessionEnd hook — reminds to /checkpoint if no checkpoint was saved this session
- `/status` local command — quick memory health overview (pendientes, sessions, learnings, plans, research)
- `/audit` local command — runs Fase 5 verification checklists on demand
- CHANGELOG.md and LICENSE file

### Changed
- setup-memory now installs 3 local commands: /checkpoint, /status, /audit
- SessionStart hook auto-updates all 3 local commands when plugin updates

## [1.4.0] - 2026-04-03
### Added
- PreCompact hook — checkpoint reminder before context compaction
- Auto-update for local /checkpoint on plugin version change
- Canonical templates/ directory for local commands

## [1.3.0] - 2026-04-02
### Changed
- Removed checkpoint skill from plugin (was duplicate of local command)
- Plugin.json cleaned to official schema (repository=string, keywords not tags)

## [1.2.0] - 2026-04-02
### Changed
- Restructured as marketplace with plugin in plugins/3-tier-memory/
- Hooks use ${CLAUDE_PLUGIN_ROOT} for plugin-relative paths

## [1.1.0] - 2026-04-02
### Added
- Setup-memory installs local /checkpoint command
- Dual-write enforcement for sessions, pendientes, and learnings
- SessionStart hook injects learnings Quick Reference
### Fixed
- Bridge protection rule in CLAUDE.md

## [1.0.0] - 2026-04-02
### Added
- Initial plugin: setup-memory command, checkpoint skill, hooks
- 3-tier memory structure: MEMORY.md, 5 indexes, 5 folders
- SessionStart and PostToolUse hooks
- README with install/usage/troubleshooting
