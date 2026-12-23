---
description: Run verification checklists on the 3-tier memory system — structure, content, bridge, wikilinks, CLAUDE.md
---

# Memory Audit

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

Run ALL verification checklists using parallel Haiku subagents, then compile results into a single report.

## Step 0: Determine paths

- `PROJECT_DIR`: la carpeta donde se lanzo la sesion — en bash, la variable `RAIZ` que calcula el bloque `raiz-del-proyecto` de `/backfill-3t` Step 0b (no la linea `PROJECT_DIR=` de ese bloque, que es solo el respaldo). `CLAUDE_PROJECT_DIR` llega VACIA a las llamadas Bash del agente (medido 2026-09-24) y `$PWD` cambia si el agente hizo cd; usa `PROJECT_DIR` donde abajo dice `$CLAUDE_PROJECT_DIR`
- `MEMORY_DIR`: el que imprime el bloque de worktree de arriba (en un worktree enlazado de git, la memoria del principal; si no, `$PROJECT_DIR/memory`) (Model B) or auto-memory path (Model A)
- `ENCODED_PATH`: `echo "$PROJECT_DIR" | sed 's/[^A-Za-z0-9]/-/g'`
- `AUTO_MEMORY`: `$HOME/.claude/projects/$ENCODED_PATH/memory/MEMORY.md`

## Step 1: Launch parallel verification agents

Launch ALL 3 agents in a **single message** for parallel execution:

### Agent A: Structure + Content

```
Agent(subagent_type: "Explore", model: "haiku", description: "Audit structure + content")
```

Prompt:
```
Verify the 3-tier memory system structure and content at: <MEMORY_DIR>

STRUCTURE CHECKS — verify each exists:
Directories: sessions/, pendientes/, learnings/, plans/, research/
Index files: MEMORY.md, _pendientes.md, _session-index.md, _learnings.md, _plans-index.md, _research-index.md
At least 1 file in: learnings/*.md, pendientes/*.md

CONTENT CHECKS — read each index and verify it contains required markers:
| File | Required content |
|---|---|
| MEMORY.md | "Checkpoint" AND "session start" |
| _pendientes.md | "Alta prioridad" AND "Media prioridad" AND "Baja prioridad" |
| _session-index.md | "| Fecha |" |
| _learnings.md | "| Topic |" (in `_learnings/topics.md` instead if that file exists) |
| _plans-index.md | "| Plan |" |
| _research-index.md | "Active Research" AND "Completed Research" |

STALENESS CHECKS (warning-only — these never fail the audit, they surface decay):
1. In _pendientes.md, count open `- [ ]` items whose `_creado: YYYY-MM-DD` is more than 30 days before today. These are stale candidates for reconciliation (/triage-3t; since 2.28.0 checkpoint Step 3a only covers what the session touched plus items due today).
2. In each learnings/*.md, read frontmatter `last_verified:` (if present). Flag any file whose last_verified is more than 180 days before today (or has no last_verified at all) as "needs review". Suggest running /consolidate-3t.
   Since 2.50.0 the freshness check also counts what dates cannot show. Run `python3 <plugin bin>/consolidate-aviso.py --memory-dir <memory dir> --json` (the plugin bin is located the same way /consolidate-3t Step 0 finds JBIN) and report five counts — the three signals that follow plus, next to `pares`, `pares_cortos` and `pares_descartados` (see the 2.75.0 note below): `h11` (live rules whose title says they correct another one — "Corrige regla N", "Correccion de la regla N", "CORREGIDO" — which leave the wrong rule live next to its correction), `pares` (pairs of live rules of the same topic with parecido ≥ 0.5, the threshold at which `learning.add` refuses without a `--decision`), and `crecimiento` (topics that grew 15 rules or more since the last /consolidate-3t, or since 0 if it never ran). Name the rules (`topic#N`) for the first two. Since 2.75.0 `pares` leaves out two kinds of pair: the short fragments (a side with fewer than `min_palabras` distinct words; counted in `pares_cortos` and listed in `cortos`, with the same fields as `pares`) and the pairs a /consolidate-3t judged as not duplicates (`pares_descartados`). A short pair whose two sides have the same words, numbers included, is a real duplicate and stays in `pares`. Report `pares_cortos` and `pares_descartados` next to `pares`, so a 0 does not hide them; `cortos` is there to skim when the count looks high, not a list of duplicates. If the script is missing or fails, say so instead of reporting 0.
3. Recall index: check whether `$HOME/.claude/projects/<ENCODED_PATH>/.recall-index.jsonl` exists. If absent, note it will build lazily on the next prompt (not an error).

SCALE CHECKS (warning-only — Tier 2 should COORDINATE, not STORE; design budget is "<60 lines"):
4. For each index file (MEMORY.md and the _*.md indexes), measure size with: `wc -l <file>` and `wc -c <file>`. Compute avg chars/line = bytes ÷ lines. Flag an index as OVER BUDGET if it exceeds ANY of: 60 data lines, 120 avg chars/line, or 40000 bytes. An over-budget index is storing content instead of coordinating — recommend sharding it and trimming rows to one-line pointers. For `_learnings.md` the shard is by section: `/partir-learnings-3t` moves `## Quick Reference` and `## Topic Files` to `_learnings/` (the compactor, recall and rule-reinject read them there), and `/migrar-tier2-3t` moves the loose sections to Tier 3.
5. Pendientes backlog: count ALL open `- [ ]` items in _pendientes.md. If more than 50, flag a backlog warning — resolution isn't keeping pace; recommend a reconciliation pass (/triage-3t) and/or archiving resolved-but-unmarked items.
6. Frontmatter integrity: count top-level typed Tier-3 files (sessions/, learnings/, plans/, research/, reference/) missing a leading `---` frontmatter block. Locate and run `ensure-frontmatter.py` in count mode if available (`if [ -n "$CLAUDE_PLUGIN_ROOT" ]...` else resolve it with `bash "$(find "$HOME/.claude/plugins" -name resolve-plugin-bin.sh -path "*/3-tier-memory/*" | sort -V | tail -1)"` and take `<bin>/ensure-frontmatter.py` — never `find ... | head -1`, whose order is not by version), e.g. `python3 <script> <MEMORY_DIR> --count`. If N>0, flag it — those files run degraded (recall default 5, no type/date). Recommend /enrich-3t (which repairs them) or a /checkpoint-3t (Step 5c seals them).
7. Tier-1 volatile data: MEMORY.md must hold STABLE orientation (protocol + pointers), never live numbers — nothing refreshes it, so any computed/volatile data goes stale silently. Read MEMORY.md and flag stale-prone content: hardcoded corpus counts (e.g. "N sessions", "304 learnings", "329 open pendientes", "N recall units"), date ranges ("2026-04-06 to 2026-04-08"), or a "latest session: <date>" line. If found, flag it (warning-only) — recommend moving those live numbers OUT and letting `/status-3t` compute them on demand. A stable one-line status (e.g. "Plugin structure created") is fine; numbers/dates that duplicate the indexes are the problem.
8. Plaintext secrets: memory files committed to a repo with a remote will leak any API key, token, or private key captured verbatim in a digest. Locate and run `scan-secrets.py` in count mode if available (`if [ -n "$CLAUDE_PLUGIN_ROOT" ]...` else resolve it with `bash "$(find "$HOME/.claude/plugins" -name resolve-plugin-bin.sh -path "*/3-tier-memory/*" | sort -V | tail -1)"` and take `<bin>/scan-secrets.py` — never `find ... | head -1`, whose order is not by version), e.g. `python3 <script> <MEMORY_DIR> --count`. If N>0, flag it (warning-only) — recommend running /checkpoint-3t (Step 5d auto-redacts) and, critically, **rotating any key already pushed** (history is not un-leaked by redaction). Do NOT print the secrets; the count is enough for the report.

JOURNAL CHECKS (warning-only — v2.12.0 event log at <MEMORY_DIR>/.journal/; skip 9-12 if the directory does not exist; check 13 always runs):
Run exactly this (do NOT use `find`: under some shell proxies it fails silently) and read the numbers:
  J="<MEMORY_DIR>/.journal"
  P=$(ls "$J/pending" 2>/dev/null | grep -c '\.json$'); Q=$(ls "$J/quarantine" 2>/dev/null | grep -c '\.json$')
  A=$(ls -R "$J/applied" 2>/dev/null | grep -c '\.json$')
  if [ -d "$J/.lock" ]; then AT=$(cat "$J/.lock/acquired_at" 2>/dev/null); [ -n "$AT" ] || AT=$(python3 -c 'import os,sys;print(int(os.stat(sys.argv[1]).st_mtime))' "$J/.lock" 2>/dev/null || date +%s); echo "lock_age=$(( $(date +%s) - AT ))"; else echo "lock_age=none"; fi
  S="off"; grep -Eq '^[[:space:]]*journal_strict[[:space:]]*=[[:space:]]*1' "<MEMORY_DIR>/.memory-config" 2>/dev/null && S="on"
  echo "pending=$P quarantine=$Q applied=$A strict=$S"; ls "$J/quarantine" 2>/dev/null | grep '\.reason$' | head -5 | while read r; do echo "$r: $(head -c 160 "$J/quarantine/$r")"; done
9. `pending` > 0: events emitted but not applied yet. The SessionStart/UserPromptSubmit hooks normally apply them; if they persist across sessions, the hooks are not running (check `/plugin` and Troubleshooting) — recommend running `journal-compact.py --memory-dir <MEMORY_DIR>` by hand.
10. `quarantine` > 0: events the compactor refused (anchor deleted by hand, id collision, malformed JSON, impossible date, or `error-interno:` — an event the compactor failed to apply, since 2.63.17). Report the count and the first reasons (the `.reason` files) — the user resolves each pair by hand; never delete them from the audit. Since 2.22.0 a missing priority header is NOT among the causes (the compactor creates the header and applies the event), so anything here really is for a person.
11. `lock_age` > 60 s: orphaned lock (a compactor died). The next compactor steals it; report it, do not remove it. A lock without `acquired_at` is aged by the directory mtime (same rule as the compactor), never treated as epoch 0.
12. `applied` (informational: events applied on THIS working copy. Since 2.23.0 `applied/` is
    gitignored, so the count is per-machine and a fresh clone starts at 0 — that is expected,
    not a loss: the effect of every applied event is already in the indexes) and `strict` (`on` = the PreToolUse guard denies direct `Edit`/`Write` on `_*.md` and `pendientes/YYYY-MM.md`; `off` = default). Report both as-is; neither is a warning.
13. Priority anchors: `python3 "$JBIN/normalize-pendientes.py" <MEMORY_DIR>` (dry-run; locate `JBIN` as in /checkpoint-3t Step 0). `headers_added=0` is the expected result. Anything else is INFORMATIONAL, not a warning: `_pendientes.md` lacks one of `## Alta/Media/Baja prioridad` (case-insensitive prefix), which is the normal state of a memory adopted before 2.12.0. Nothing is lost by it — since 2.22.0 the compactor creates the header it needs and applies the event, and the SessionStart hook and /checkpoint-3t Step 3-pre add all three. Report which are missing, do not edit the file here.

14. Dual write of pendientes: `python3 "$JBIN/repair-dualwrite.py" <MEMORY_DIR>` (dry-run). `adopted=0 rows_added=0 pipes_broken=0 pipes_fixed=0 unaligned_rows=0 unrepairable=0 odd_values=0 header_issues=0 ids_invented=0 ids_actualizados=0 missing_data=0 sin_id=0` is the expected result. `ids_actualizados>0` is NOT a warning by itself: those are lines a `pendiente.update` corrected while keeping the id they were born with. It is a **cross-check**, not a silence — if nobody corrected any pendiente this period, that marker was hand-written and the line under it needs a look. Read `pipes_broken` (rows found), NOT `pipes_fixed` — in a dry-run nothing is repaired, so `pipes_fixed` is 0 by construction and reporting it would call a broken memory healthy. Anything else is a WARNING, and each count is a distinct silent loss of history — with ONE exception, `adopted`, which is a migration the next checkpoint performs by itself:
    - `adopted>0`: open lines living outside the three priority headers (a memory organized by `## Abiertos`, `P0 — …`, week or topic — i.e. adopted before 2.12.0). They cannot be anchored, so they never got a Tier 3 row. This is INFORMATIONAL on a first run: /checkpoint-3t Step 3-pre moves each one under `## Alta/Media/Baja prioridad` and writes its row. Report it as pending migration, not as damage — and expect the same count in `rows_added`.
    - `rows_added>0` **with `adopted=0`**: those pendientes exist in `_pendientes.md` but have no row in `pendientes/YYYY-MM.md`, so closing them loses the resolution date and the session that closed them — `apply_resolve_monthly` only logs a WARN. They were hand-written into Tier 2, bypassing the journal. (With `adopted>0` the same count is just the migration above.)
    - `pipes_broken>0`: those rows carry a raw `|` in the text, which splits them into more than 7 cells; the compactor reads the priority cell as the resolution date, concludes "already resolved" and writes nothing while still reporting `applied=1`. Those pendientes cannot be closed at all.
    - `unaligned_rows>0` and `unrepairable>0`: **the two worst, and the easiest to miss.** An `unaligned_row` cannot be mapped onto the canonical columns at all: no candidate alignment leaves a date in `Creado`. The GRAVE line prints what was measured (cells, raw `|`, escaped `\|`) and lists the candidate causes instead of asserting one — until 2.18.0 it claimed "the original data is gone", and the commonest cause is in fact a hand-written row missing middle columns, where nothing was lost. An `unrepairable` row has cells the repair cannot anchor by shape, so it deliberately leaves it alone rather than move data between columns. Neither is fixed automatically: report the file and line, and the row has to be rebuilt by hand from a backup or from its Tier 2 line. **Esa reparacion a mano es el unico caso sancionado de editar un indice directamente**, y despues de hacerla hay que correr `python3 "$JBIN/journal-compact.py" --memory-dir "$MEMORY_DIR" --reseal` para que el detector de deriva acepte el nuevo estado como linea base; sin eso se reportaria como una escritura fuera del journal, que es justo lo contrario de lo que fue.
    - `ids_invented>0`: those Tier 2 ids do not match `sha1(text+creado+origen)` as `journal-emit.py` computes it TODAY. That is what the counter measures — a mismatch, not a provenance: a hand-typed id produces one, and so would a line whose text was edited after the id was assigned, or an id emitted by an older version of the algorithm. Whatever the cause, the consequence is the same: if that pendiente is ever re-emitted through the journal, the emitter computes the canonical id, does not find it in the file, and writes a SECOND line and row for the same pendiente. The repair reports them and never recalculates — they are already cited in session logs. **Una causa de discrepancia ya NO se cuenta aqui, y es deliberada**: una linea con `_actualizado: FECHA_` la corrigio un `pendiente.update`, que conserva a proposito el id con el que el pendiente nacio (renombrarlo romperia las citas de ese id, que es justo el dano del camino viejo `resolve --superseded` + `add`). Esas lineas las saltan tanto `ids_invented` como `--fix-ids`. Si ves `ids_invented>0` sobre una linea CON esa marca, es un defecto del propio contador, no del pendiente.
    - `odd_values>0`: a row that aligns fine but whose `Prioridad` is not Alta, Media or Baja (measured in the wild: `Media->Alta`, hand-written). Nothing is missing and nothing moved — but `header_index` will not know where to reinsert the line if it is reopened. Fix the value, not the row.
    - `header_issues>0`: a monthly whose table header is shorter than the canonical 7 columns. `ensure_monthly` writes the canonical header only when it CREATES the file and nothing validated it afterwards, so a 5-column header coexisted indefinitely with the 7-cell rows the compactor wrote into it. Rows still read correctly; what a short header costs is the `Sesion resolucion` column, so a close has nowhere to record which session closed the item. Rewriting a header is a migration and the repair does not do it.
    - `sin_id>0` (since 2.60.1): open `- [ ]` lines with no `_id: p-…_`. No event reaches them (update, resolve, expire, block, relate) and this repair skips them, so until 2.60.1 they were invisible here. The AVISO line lists them and prints `journal-emit.py --type pendiente.adopt --todas`, which gives each one its canonical id. Report it; do not adopt from the audit.
    - `missing_data>0`: lines without `_creado`. They need a look by hand; the repair skips them rather than guessing. (Being outside the priority headers stopped landing here in 2.22.0 — that is `adopted` now, and it is repaired.)
    /checkpoint-3t Step 3-pre repairs the repairable ones automatically; report the counts here, do not edit anything from the audit.

Skip archived content everywhere: ignore `memory/archive/`, `*.bak`, `*.zip`, `*.archived.md`, `*-archived-*.md`.

Return a JSON object with results:
{
  "structure": [
    {"check": "sessions/ directory", "passed": true/false},
    ...
  ],
  "content": [
    {"check": "MEMORY.md has checkpoint protocol", "passed": true/false},
    ...
  ],
  "staleness": [
    {"check": "Stale pendientes (>30d)", "count": N, "details": "list of stale item texts"},
    {"check": "Learnings needing review (>180d or no last_verified)", "count": N, "details": "list of file names"},
    {"check": "Corrections by adding still live (H11)", "count": N, "details": "topic#N list, or 'consolidate-aviso.py unavailable'"},
    {"check": "Strong duplicate pairs (same topic, parecido >= 0.5)", "count": N, "details": "topic#A / topic#B list; plus 'cortos: N, descartados: N'"},
    {"check": "Topics grown 15+ rules since last /consolidate-3t", "count": N, "details": "topic (+N)"},
    {"check": "Recall index present", "passed": true/false}
  ],
  "scale": [
    {"check": "Index budget (<60 lines / <120 chars-per-line / <40KB)", "over_budget": ["_learnings.md (536 lines, 443 chars/line)", ...]},
    {"check": "Pendientes backlog (>50 open)", "count": N, "over": true/false},
    {"check": "Files missing frontmatter", "count": N},
    {"check": "MEMORY.md volatile/stale-prone data", "found": true/false, "details": "e.g. hardcoded counts / date ranges → move to /status-3t"},
    {"check": "Plaintext secrets in memory files", "count": N, "details": "run /checkpoint-3t (Step 5d redacts) + ROTATE any pushed key"}
  ],
  "journal": [
    {"check": "Journal present", "passed": true/false},
    {"check": "Pending events (not yet applied)", "count": N},
    {"check": "Quarantined events", "count": N, "details": "first .reason contents"},
    {"check": "Compactor lock", "status": "none | held Ns | orphaned Ns"},
    {"check": "Applied events (all months)", "count": N},
    {"check": "journal_strict guard", "status": "on | off"},
    {"check": "Pendientes without a Tier 3 row", "count": N},
    {"check": "Rows unclosable due to a raw |", "count": N},
    {"check": "Tier 2 ids not matching their own hash", "count": N}
  ]
}
```

### Agent B: Bridge + CLAUDE.md

```
Agent(subagent_type: "Explore", model: "haiku", description: "Audit bridge + CLAUDE.md")
```

Prompt:
```text
Verify the auto-memory bridge and CLAUDE.md configuration.

BRIDGE CHECKS:
1. Read: <AUTO_MEMORY path>
2. Check: file exists
3. Check: compact (< 40 lines)
4. Check: references "memory/" paths
5. Check: does NOT contain inline indexes (no "## Alta prioridad", no "## Sessions" without "memory/" prefix)
6. Check: no other .md files exist in the auto-memory directory besides MEMORY.md

CLAUDE.MD CHECKS:
1. Read: <$CLAUDE_PROJECT_DIR>/CLAUDE.md
2. Check: file exists
3. Check: has "Memory System" section
4. Check: mentions "/checkpoint-3t"
5. Check: has bridge protection rule ("BRIDGE ONLY" or "NEVER write")
6. Read: <$CLAUDE_PROJECT_DIR>/.gitignore — check it includes ".claude/"

HOOK HYGIENE CHECKS (warning-only):
For each of <$CLAUDE_PROJECT_DIR>/.claude/settings.json and <$CLAUDE_PROJECT_DIR>/.claude/settings.local.json that exists:
1. Parse as JSON. If invalid or no `hooks` key, skip.
2. For every nested hook `command` under hooks.SessionStart|PostToolUse|PreCompact|SessionEnd|UserPromptSubmit, flag it as a potential orphan if it:
   - References one of: session-start.sh, session-end.sh, pre-compact.sh, post-tool-use.sh, check-index-registration.sh
   - AND uses "$CLAUDE_PROJECT_DIR/.claude/hooks/" or contains "plugins/3-tier-memory/" without "${CLAUDE_PLUGIN_ROOT}"
3. For each flagged command, expand $CLAUDE_PROJECT_DIR and check if the target script exists on disk.
4. Report result (do NOT auto-fix — /audit-3t is read-only): "No orphaned hook entries" OR list each flagged entry with file/path/event and whether the target exists. Suggest running /migrate to clean up.

Return a JSON object:
{
  "bridge": [
    {"check": "Bridge file exists", "passed": true/false},
    ...
  ],
  "claude_md": [
    {"check": "CLAUDE.md exists", "passed": true/false},
    ...
  ],
  "hooks": [
    {"check": "No orphaned hook entries in settings*.json", "passed": true/false, "details": "list of flagged entries with file+event+target+exists flag"}
  ]
}
```

### Agent C: Wikilinks

```
Agent(subagent_type: "Explore", model: "haiku", description: "Audit wikilinks")
```

Prompt:
```
Verify wikilink cross-references in the memory system at: <MEMORY_DIR>

PART 1 — BROKEN LINKS (run the deterministic checker; do NOT read links by hand):
15. Deriva fuera del journal: `python3 "$JBIN/journal-compact.py" --memory-dir "$MEMORY_DIR" --check-drift`. Silencio = ningun indice cambio fuera del compactador y la linea base era legible. Hay TRES salidas posibles, no dos. Si imprime `⚠ FUERA DEL JOURNAL`, **hay dos causas y no significan lo mismo**. (a) **Vino de git** — `pull`, `checkout` o `merge` en un repo donde `memory/` se versiona. La linea base (`.journal/fingerprints.json`) es por copia de trabajo y no se versiona, asi que los indices que llegan de otra maquina nunca coinciden con lo que sello ESTA. **No se pierde nada**: lo que llega por git ES el contenido de los indices, ya aplicado en la otra copia. Corre `--reseal` y sigue. (b) **Se edito a mano** — ahi si, el cambio no tiene evento que auditar y se perdera en la siguiente pasada del compactador. Pregunta antes de decidir cual es: el detector compara bytes y no sabe distinguirlas (2.21.x). Revisa `memory/.journal/out-of-band.log` para el historial — cada linea de `FUERA DEL JOURNAL` es una fecha y un fichero. Causa habitual: `journal_strict` es un hook `PreToolUse` sobre `Edit|Write|MultiEdit` y **Bash no esta en ese matcher**, asi que un `>>` o un `sed -i` escriben igual; en modo auto, donde la instruccion es preferir Bash, se salta siempre. (c) **`⚠ LINEA BASE DE HUELLAS ILEGIBLE`** (2.24.7) — `fingerprints.json` existia pero no se pudo leer como JSON valido (disco danado, escritura interrumpida a mano). Es corrupcion ACCIDENTAL, no deriva de un indice: no hay nada que comparar, asi que se acepta el estado actual como nueva linea base. Revisa el fichero a mano si no lo esperabas; si no, no hace falta hacer nada mas. En `out-of-band.log` esto deja una linea `LINEA_BASE_CORRUPTA` SIN fichero asociado — distinta en forma de las lineas de (b), que siempre nombran uno.

Locate and run check-wikilinks.py — it extracts every [[target]] and reports those whose
target file doesn't exist (scales to hundreds of links; archived files are skipped):
  if [ -n "$CLAUDE_PLUGIN_ROOT" ] && [ -f "${CLAUDE_PLUGIN_ROOT}/bin/check-wikilinks.py" ]; then
    CHK="${CLAUDE_PLUGIN_ROOT}/bin/check-wikilinks.py"
  else
    # Ruta del plugin INSTALADO: la version mas alta de `installed_plugins.json`
  # (si el plugin llega por varios marketplaces, cual esta activo no se sabe).
  # `find ... | head -1` devolvia una version ARBITRARIA del
    # cache (medido 2026-09-11: 2.13.2 con 2.17.1 instalada), y un checkpoint escribia
    # los indices con scripts cuatro versiones viejos, en silencio.
    _R=$(find "$HOME/.claude/plugins" -name resolve-plugin-bin.sh -path "*/3-tier-memory/*" 2>/dev/null | sort -V | tail -1)
    _B=$([ -n "$_R" ] && bash "$_R" 2>/dev/null)
    [ -n "$_B" ] || _B=$(dirname "$(find "$HOME/.claude/plugins" -name "check-wikilinks.py" -path "*/3-tier-memory/*" 2>/dev/null | sort -V | tail -1)")
    CHK=${_B:+$_B/check-wikilinks.py}
  fi
  python3 "$CHK" "<MEMORY_DIR>"
Report the SUMMARY line (broken_links=N) and up to ~15 sample BROKEN lines. This is
warning-only — broken links surface link rot for the user to fix, they don't fail the audit.

PART 2 — PRESENCE (structural Related links still expected):
1. Spot-check a few files in sessions/ — Related section contains [[_session-index]]
2. _pendientes.md — Related contains [[_session-index]] and [[_learnings]]
3. _learnings.md — Related contains [[_pendientes]] and [[_session-index]]
4. _plans-index.md and _research-index.md cross-link each other and [[_pendientes]]

Return a JSON object:
{
  "wikilinks": [
    {"check": "Broken wikilinks", "count": N, "samples": ["source -> [[target]]", ...]},
    {"check": "Structural Related links present", "passed": true/false, "details": "..."}
  ]
}
```

## Step 2: Compile report

Receive results from all 3 agents. Count passes and failures per category. Present:

```
MEMORY AUDIT
============
Structure:   X/X passed
Content:     X/X passed
Bridge:      X/X passed (or N/A if Model A)
Wikilinks:   structural X/X passed — N broken links (warning)
CLAUDE.md:   X/X passed
Hooks:       X/X passed (warning-only: orphaned entries in settings*.json)
Staleness:   N stale pendientes (>30d), M learnings need review, H corrections-by-adding live, P strong pairs, G topics to consolidate — recall index: present/lazy
Scale:       N indexes over budget, P open pendientes (backlog if >50), F files missing frontmatter, MEMORY.md volatile-data: yes/no
Security:    S plaintext secrets in memory files (run /checkpoint-3t to redact + ROTATE pushed keys)
Journal:     P pending, Q quarantine, A applied | lock: none | strict: off (warning-only; "not present" if memory/.journal/ does not exist)

ISSUES:
- <list each failed check with what to fix>

WARNINGS (do not change STATUS):
- <over-budget indexes → recommend sharding into family sub-indexes>
- <broken wikilinks → sample + suggest fixing/removing dead refs>
- <pendientes backlog → recommend reconciliation pass>
- <journal: pending events that persist → run journal-compact.py by hand and check the hooks; quarantined events → list the .reason files, the user resolves each pair by hand; orphaned lock → report only>

STATUS: ALL PASSED | N issues found
```

Staleness, scale, broken-link, and journal items are warnings, not failures — they never change STATUS. Surface them so the user can run /checkpoint-3t (pendientes), /consolidate-3t (learnings), or /enrich-3t (backfill importance/_creado on a legacy corpus).

If any check fails, explain what's wrong and how to fix it.
