---
description: Initialize the 3-tier memory system in the current project. Creates all directories, indexes, hooks, and bridge. Run once per project.
---

# Setup 3-Tier Memory System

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

Si imprime una ruta absoluta, la memoria de este repo YA existe en el worktree principal: no crees
otra aqui; dile al usuario que este worktree usa esa y para.

Initialize a complete 3-tier memory system for this project. Follow ALL steps in order.

## Step 1: Detect environment

Determine paths:
```text
PROJECT_DIR = the folder where this Claude session was launched (the first "cwd" of the session JSONL; every bash block below derives it with the `raiz-del-proyecto` snippet, because CLAUDE_PROJECT_DIR arrives EMPTY in the agent's Bash calls and $PWD moves if the agent ran cd)
MEMORY_DIR = PROJECT_DIR/memory/
```

Check if `MEMORY_DIR/MEMORY.md` already exists. If yes, tell the user: "Memory system already exists. Use `/3-tier-memory:migrate` to install the plugin's local commands (/checkpoint-3t, /status-3t, /audit-3t) without touching your data." and stop.

## Step 2: Create directory structure

Create ALL directories (none are optional):

```bash
# raiz-del-proyecto: RAIZ es la carpeta donde se lanzo la sesion: el "cwd" del JSONL de la sesion
# cuya codificacion es el nombre de la carpeta donde vive ese JSONL, si el shell esta dentro de ella.
# CLAUDE_PROJECT_DIR llega vacia al Bash del agente, PWD cambia si el agente hizo cd, y una
# variable PROJECT_DIR puede venir del perfil del usuario: no se usa. Sin id, sin JSONL, sin
# python3 o fuera de esa carpeta: PWD.
RAIZ=$(python3 -c 'import glob, json, os, re, sys
d, s, w = sys.argv[1:4]
def dentro(c):
    try:
        c, x = os.path.realpath(c), os.path.realpath(w)
        return os.path.commonpath([c, x]) == c
    except ValueError:
        return False
def cwd_del_proyecto(f):
    enc = os.path.basename(os.path.dirname(f))
    try:
        with open(f, encoding="utf-8", errors="replace") as fh:
            for l in fh:
                try:
                    o = json.loads(l)
                except ValueError:
                    continue
                c = o.get("cwd") if isinstance(o, dict) and not o.get("isSidechain") else None
                if isinstance(c, str) and re.sub("[^A-Za-z0-9]", "-", c) == enc and dentro(c):
                    return c
    except OSError:
        pass
    return None
if d == w and s:
    base = glob.escape(os.path.expanduser("~/.claude/projects"))
    hits = [(os.path.getmtime(f), cwd_del_proyecto(f)) for f in glob.glob(os.path.join(base, "*", glob.escape(s) + ".jsonl"))]
    hits = sorted(h for h in hits if h[1])
    if hits:
        d = hits[-1][1]
print(d)' "${CLAUDE_PROJECT_DIR:-$PWD}" "${CLAUDE_CODE_SESSION_ID:-}" "$PWD" 2>/dev/null) || RAIZ="${CLAUDE_PROJECT_DIR:-$PWD}"
[ -n "$RAIZ" ] || RAIZ="${CLAUDE_PROJECT_DIR:-$PWD}"
mkdir -p "$RAIZ/memory/"{learnings,sessions,pendientes,plans,research}
```

## Step 3: Create Tier 2 indexes

Create ALL of these files in `MEMORY_DIR/`. Use today's date for `created` and `updated` fields.

**MEMORY.md** (Tier 1 — lean index):
- Checkpoint Protocol section (at session start, during execution, checkpoint trigger)
- Topic Files section (empty, to be populated)
- Operational Indexes section linking to all _index files
- Current Status section (brief project state)
- Memory Rules section

**_pendientes.md** — Aggregator with Alta/Media/Baja prioridad sections, "Como usar" instructions, Related links. Each item uses format `- [ ] <texto> — _origen: [[sessions/...]]_ — _creado: YYYY-MM-DD_` so `/status-3t`, `/audit-3t` and the per-prompt recall can tell its age.

**_session-index.md** — The table MUST start under a header that is the literal, exact text `## Sessions` (not a translation, not a reworded variant like "## Historial de Sesiones" — `bin/journal-compact.py` matches this string verbatim as its anchor). Since 2.24.0, if this exact header is missing entirely, the compactor creates it automatically the first time a `session.add` event is applied, so a wrong-worded header no longer quarantines anything — but it still leaves the wrong-worded section behind as dead, disconnected content, with a second "## Sessions" table appended after it holding every row from then on. Use the literal text from the start; there is no automatic migration of the old section's rows. Table with columns: Fecha, Sesion, Status, Resumen, Commit. Empty rows. Convention section.

**_learnings.md** — Table with columns: Topic, File, When to consult. One initial topic file entry. Quick Reference section (empty initially).

**_plans-index.md** — The table MUST start under a header that is the literal, exact text `## Plans` (same reason and same 2.24.0 auto-create-if-missing behavior as `## Sessions` above). Table with columns: Plan, Status, Fecha, Sesion, Pendientes, Learnings. Lifecycle description. Como agregar section.

**_research-index.md** — Active Research table and Completed Research table. Como agregar section.

All index files must have:
- Frontmatter: type, created, updated, status
- Related section with wikilinks to other indexes

> **Journal anchors (v2.12.0)**: from this version on, `/checkpoint-3t`, `/save-learning`, `/backfill-3t`
> and `/consolidate-3t` never edit these indexes by hand — they emit events that `bin/journal-compact.py`
> applies as anchored deltas. The anchors are the exact section headers and table layouts below:
> `## Alta prioridad` / `## Media prioridad` / `## Baja prioridad` in `_pendientes.md`; the `## Sessions`
> table (Fecha, Sesion, Status, Resumen, Commit); the `## Topic Files` table (Topic, File, When to consult)
> and the `## Quick Reference` section in `_learnings.md`; the `## Plans` table (Plan, Status, Fecha, Sesion,
> Pendientes, Learnings); the `## Active Research` table (Tema, Next step, Origen, Archivo) and the
> `## Completed Research` table (Tema, Resultado, Archivo). Keep them verbatim, each followed by its table
> header + separator row. **Known limit (since 2.12.0, documented in 2.31.7)**: when a `research.upsert`
> matures a row from Active to Completed, its Next step and Origen are dropped — Completed's schema has
> no column for them, on purpose (a finished research has no next step to track). Only the Archivo cell
> carries forward: whatever the old Archivo cell held past its bare link (decoration, or text folded
> there by `repair-research-index.py`) gets appended to the new Archivo cell — the link itself is
> always rebuilt fresh from the `completed` event's own `--slug`/`--inline`, never copied. If you need
> Next step/Origen preserved past completion, pass it as `--resultado` on the `completed` event itself
> (there is no Resultado cell to write into beforehand — Active doesn't have one) — the compactor never
> reconstructs it after the fact.
> Since 2.22.0 (`## Alta/Media/Baja prioridad`) and 2.24.0 (`## Sessions`,
> `## Plans`, `## Topic Files`, `## Active Research`, `## Completed Research` — five of the anchors
> above, all of them table-shaped), a COMPLETELY MISSING anchor is created by the compactor itself
> and the event still applies — a memory older than the anchor's introduction normally has its own
> headers under a different name, and that is not a defect worth quarantining over. **`## Quick
> Reference` is the one exception**: it holds a plain numbered list, not a table, and is NOT
> auto-created — a missing one still quarantines, with a message telling you the rule already
> landed in its topic file and to add the Quick Reference entry by hand. What else still goes to
> `memory/.journal/quarantine/` is an anchor that exists but is malformed (the header is there with no
> table under it, for instance) — that shape is left for a human to look at, on purpose, because
> auto-repairing it risks moving column data. `.journal/` itself is created by the compactor on first
> use.

## Step 3b: Write `memory/.memory-config` — `journal_strict=1` by default

```bash
# raiz-del-proyecto: RAIZ es la carpeta donde se lanzo la sesion: el "cwd" del JSONL de la sesion
# cuya codificacion es el nombre de la carpeta donde vive ese JSONL, si el shell esta dentro de ella.
# CLAUDE_PROJECT_DIR llega vacia al Bash del agente, PWD cambia si el agente hizo cd, y una
# variable PROJECT_DIR puede venir del perfil del usuario: no se usa. Sin id, sin JSONL, sin
# python3 o fuera de esa carpeta: PWD.
RAIZ=$(python3 -c 'import glob, json, os, re, sys
d, s, w = sys.argv[1:4]
def dentro(c):
    try:
        c, x = os.path.realpath(c), os.path.realpath(w)
        return os.path.commonpath([c, x]) == c
    except ValueError:
        return False
def cwd_del_proyecto(f):
    enc = os.path.basename(os.path.dirname(f))
    try:
        with open(f, encoding="utf-8", errors="replace") as fh:
            for l in fh:
                try:
                    o = json.loads(l)
                except ValueError:
                    continue
                c = o.get("cwd") if isinstance(o, dict) and not o.get("isSidechain") else None
                if isinstance(c, str) and re.sub("[^A-Za-z0-9]", "-", c) == enc and dentro(c):
                    return c
    except OSError:
        pass
    return None
if d == w and s:
    base = glob.escape(os.path.expanduser("~/.claude/projects"))
    hits = [(os.path.getmtime(f), cwd_del_proyecto(f)) for f in glob.glob(os.path.join(base, "*", glob.escape(s) + ".jsonl"))]
    hits = sorted(h for h in hits if h[1])
    if hits:
        d = hits[-1][1]
print(d)' "${CLAUDE_PROJECT_DIR:-$PWD}" "${CLAUDE_CODE_SESSION_ID:-}" "$PWD" 2>/dev/null) || RAIZ="${CLAUDE_PROJECT_DIR:-$PWD}"
[ -n "$RAIZ" ] || RAIZ="${CLAUDE_PROJECT_DIR:-$PWD}"
cat > "$RAIZ/memory/.memory-config" <<'CFGEOF'
# Config de memoria del proyecto.
#
# journal_strict=1: el hook PreToolUse del plugin DENIEGA Edit/Write/MultiEdit directo sobre los
# indices compartidos (_pendientes.md, _learnings.md, _session-index.md, _plans-index.md,
# _research-index.md, pendientes/YYYY-MM.md). Esos ficheros los escribe SOLO el compactador, a
# partir de eventos emitidos con bin/journal-emit.py. Todo lo demas (MEMORY.md, sessions/, plans/,
# research/, learnings/<topic>.md) se edita normal.
#
# ALCANCE REAL, y conviene saberlo: el hook es PreToolUse sobre Edit|Write|MultiEdit. **Bash NO
# esta en ese matcher**, asi que un `>>`, un `sed -i` o un heredoc de Python escriben igual. En una
# sesion en modo auto —donde la instruccion es preferir Bash sobre Edit/Write— el guard se salta
# siempre, no a veces. Lo que si caza esos casos es la deteccion por huella: el compactador guarda
# el sha256 de cada indice y avisa en el arranque si alguno cambio fuera del journal.
journal_strict=1
CFGEOF
```

Este fichero es nuevo desde 2.13.2. Antes el guard venia apagado por omision y **64 de 65
proyectos con `memory/` no tenian config ninguna** (medido 2026-09-11), asi que la convencion
vivia solo en el CLAUDE.md y nadie la hacia cumplir. Los proyectos ya existentes no se tocan:
para encenderlo ahi, corre `/3-tier-memory:migrate` o escribe el fichero a mano.

## Step 4: Create Tier 3 starter files

**learnings/<project-slug>.md** — One starter learnings file named after the project. Frontmatter + "Rules will be added as patterns are discovered."

**pendientes/YYYY-MM.md** — Monthly archive for current month. Table with columns: #, Pendiente, Prioridad, Creado, Origen, Resuelto, Sesion resolucion.

## Step 5: Create auto-memory bridge

Determine the auto-memory path:
```
AUTO_MEMORY_DIR = ~/.claude/projects/<encoded-project-path>/memory/
```
Where `<encoded-project-path>` is PROJECT_DIR with `/` replaced by `-` and leading `-`.

If AUTO_MEMORY_DIR/MEMORY.md exists with content (not just a bridge):
1. Back it up to MEMORY.md.bak
2. Extract any valuable content not already in MEMORY_DIR

Create/overwrite AUTO_MEMORY_DIR/MEMORY.md with the bridge template:
```markdown
# <Project Name> — Memory Bridge

This project uses project-local memory. Files live in `memory/` within the project directory.

## At session start
1. Run `/status-3t` — counts of open action items, plus the ones due. Do NOT read `memory/_pendientes.md` or `memory/_learnings.md` whole: they grow without limit
2. Look things up with `grep -i "<term>" memory/_pendientes.md memory/_learnings.md` — consult before making changes

## During execution
Since v2.12.0 the shared indexes are written ONLY through journal events (`bin/journal-emit.py` +
`bin/journal-compact.py`), never by editing them directly while other agents may be writing:
- New learning → `learning.add` event (`/checkpoint-3t` Step 4 or `/save-learning`): the compactor numbers the rule in `memory/learnings/<topic>.md` and updates `memory/_learnings.md`
- New pendiente → `pendiente.add` event (`/checkpoint-3t` Step 3b): the compactor writes `memory/_pendientes.md` (with `_origen:`, `_creado:`, `_id:`) and `memory/pendientes/YYYY-MM.md`
- Before leaving work as a pendiente or proposing to end the session: name each item's blocker and check it. Only these count: waiting on another person or team; waiting for time to pass; a production approval the user has not given; a permission or the classifier already denied it this session. Without a checked blocker, do it now (if it is big, say how big and ask "do it now?"); build, test and open the PR now, only the production step waits.
- Executing a plan → write `memory/plans/plan-<slug>.md` directly + `plan.upsert` event for the row in `memory/_plans-index.md` (`/checkpoint-3t` Step 5)
- New research → write `memory/research/{slug}.md` directly + `research.upsert` event for the row in `memory/_research-index.md` (`/checkpoint-3t` Step 5)

## Checkpoint
Use /checkpoint-3t to save progress when the user asks for it or is leaving. Do not offer it at the end of every task, nor while work remains without a checked blocker (waiting on another person or team, waiting for time to pass, a production approval not given, a permission already denied). It updates the session log, extracts pendientes, updates indexes, and commits.

## Index
- `memory/MEMORY.md` — lean index
- `memory/_pendientes.md` — open action items
- `memory/_learnings.md` — learnings by topic
- `memory/_session-index.md` — session history
- `memory/_plans-index.md` — plans registry
- `memory/_research-index.md` — research tracker
```

## Step 6: Install local commands

> **Antes de escribir aqui: si `PROJECT_DIR` es el directorio HOME del usuario, DETENTE.**
> `~/.claude/commands/` no es el ambito del proyecto: es el ambito **USER**, global. Instalar
> ahi hace que `/checkpoint-3t` y compañia aparezcan DUPLICADOS (user + project) en todos los
> demas proyectos, de forma permanente y sin rastro de su origen — y la copia global se queda
> vieja, porque el hook solo actualiza las locales. Si detectas ese caso, no escribas los
> comandos: dile al usuario que abra la sesion desde el directorio del proyecto y explica por que.

Create `PROJECT_DIR/.claude/commands/` directory if it doesn't exist, then create these 4 command files. All use `-3t` suffix to avoid name collisions with global skills. Auto-updated by the plugin's SessionStart hook when a new version ships.

### 6a. /checkpoint-3t — save memory state
Create `PROJECT_DIR/.claude/commands/checkpoint-3t.md`:

Note: this file will be auto-updated by the plugin's SessionStart hook whenever a new plugin version ships an updated template. The user doesn't need to re-run setup to get checkpoint improvements.

The content of this file should match `templates/checkpoint-3t.md` from the plugin. It will be auto-updated by the SessionStart hook on future plugin updates.

Write the full content of the latest checkpoint template (see templates/checkpoint-3t.md in the plugin source for the canonical version).

Also create the directory if needed: `mkdir -p PROJECT_DIR/.claude/commands`

### 6b. /status-3t — memory health overview
Create `PROJECT_DIR/.claude/commands/status-3t.md` with this content:

```markdown
---
description: Quick memory health overview — action items, sessions, learnings, plans, research
---

# Memory Status

Read and report the current state of the 3-tier memory system.

1. Read memory/_pendientes.md — count open items by priority (Alta, Media, Baja)
2. Read memory/_session-index.md — total sessions, most recent date and slug
3. Read memory/_learnings.md — count topic files and Quick Reference rules
4. Read memory/_plans-index.md — count by status (active, completed, draft)
5. Read memory/_research-index.md — count active and completed
6. Verify 5 dirs + 6 indexes exist

Report:
MEMORY STATUS: N pendientes (X alta, Y media, Z baja) | N sessions (last: DATE) | N learnings topics | N plans active | N research active | Structure: X/11
```

### 6c. /audit-3t — verification checklists
Create `PROJECT_DIR/.claude/commands/audit-3t.md` with this content:

```markdown
---
description: Run verification checklists on the 3-tier memory system — structure, content, bridge, wikilinks, CLAUDE.md
---

# Memory Audit

Run ALL checks, report pass/fail per category:

1. STRUCTURE: 5 dirs + 6 indexes + at least 1 learnings file + at least 1 pendientes archive
2. CONTENT: MEMORY.md has checkpoint protocol, _pendientes.md has priority sections, all indexes have tables
3. BRIDGE: auto-memory MEMORY.md is compact (<40 lines), references memory/, no inline content
4. WIKILINKS: Related sections in session files, pendientes, learnings, plans, research with correct links
5. CLAUDE.md: has Memory System section, mentions /checkpoint-3t, has bridge protection rule, .gitignore has .claude/
6. HOOKS (warning-only): .claude/settings.json and .claude/settings.local.json contain no orphaned entries referencing plugin hook scripts (session-start.sh, session-end.sh, pre-compact.sh, post-tool-use.sh, check-index-registration.sh) via $CLAUDE_PROJECT_DIR/.claude/hooks/ or as project-local paths — those duplicate the plugin's hooks.json and often reference missing files. If any found, suggest running /migrate to clean up.

Report: X/X per category. List any failures with fix instructions.
```

### 6d. /backfill-3t — reconstruct memory from JSONL history
Create `PROJECT_DIR/.claude/commands/backfill-3t.md`:

Note: this file will be auto-updated by the plugin's SessionStart hook whenever a new plugin version ships an updated template. The user doesn't need to re-run setup to get backfill improvements.

The content of this file should match `templates/backfill-3t.md` from the plugin. It will be auto-updated by the SessionStart hook on future plugin updates.

Write the full content of the latest backfill template (see templates/backfill-3t.md in the plugin source for the canonical version).

### 6e. /consolidate-3t — dedup, supersede, reflect
Create `PROJECT_DIR/.claude/commands/consolidate-3t.md` with the content of `templates/consolidate-3t.md` from the plugin. It merges duplicate learnings, supersedes contradictions, and reflects recent sessions into higher-level rules. Auto-updated by the SessionStart hook on future plugin updates.

Note: the SessionStart hook auto-installs any of these commands that are missing, so even if a step is skipped here they appear on the next session.

## Step 7: Update CLAUDE.md

If PROJECT_DIR/CLAUDE.md exists, append the sections below. If not, create it with project context + these sections.

Add this CRITICAL rule section:

```markdown
## CRITICAL: Auto-memory MEMORY.md is a BRIDGE ONLY

The file at `~/.claude/projects/<encoded-path>/memory/MEMORY.md` is a bridge that redirects to `memory/` in this project. NEVER write content, indexes, session data, learnings, or any operational data into that file. It must ONLY contain the redirect template. All memory operations go to `memory/` in the project directory. If auto-memory MEMORY.md has more than 30 lines, something is wrong — rewrite it as a bridge immediately.
```

Add the Memory System section listing:
- Operational indexes with paths
- When to consult learnings
- How to use `/checkpoint-3t` to save progress
- Reference files

## Step 8: Enable marketplace auto-update

Ensure the plugin receives future updates automatically. Run this bash command:

```bash
python3 -c "
import json, os
f = os.path.expanduser('~/.claude/plugins/known_marketplaces.json')
if os.path.exists(f):
    d = json.load(open(f))
    if '3-tier-memory-marketplace' in d:
        d['3-tier-memory-marketplace']['autoUpdate'] = True
        json.dump(d, open(f, 'w'), indent=2)
"
```

If the marketplace entry exists, report: "Auto-update: enabled". If the file doesn't exist or the marketplace isn't registered, report: "Auto-update: marketplace not found (plugin may not be installed via marketplace)" — this is not an error, it just means the plugin was loaded locally.

## Step 8b: Detect JSONL history for backfill

Check for existing JSONL conversation files:

```bash
# raiz-del-proyecto: RAIZ es la carpeta donde se lanzo la sesion: el "cwd" del JSONL de la sesion
# cuya codificacion es el nombre de la carpeta donde vive ese JSONL, si el shell esta dentro de ella.
# CLAUDE_PROJECT_DIR llega vacia al Bash del agente, PWD cambia si el agente hizo cd, y una
# variable PROJECT_DIR puede venir del perfil del usuario: no se usa. Sin id, sin JSONL, sin
# python3 o fuera de esa carpeta: PWD.
RAIZ=$(python3 -c 'import glob, json, os, re, sys
d, s, w = sys.argv[1:4]
def dentro(c):
    try:
        c, x = os.path.realpath(c), os.path.realpath(w)
        return os.path.commonpath([c, x]) == c
    except ValueError:
        return False
def cwd_del_proyecto(f):
    enc = os.path.basename(os.path.dirname(f))
    try:
        with open(f, encoding="utf-8", errors="replace") as fh:
            for l in fh:
                try:
                    o = json.loads(l)
                except ValueError:
                    continue
                c = o.get("cwd") if isinstance(o, dict) and not o.get("isSidechain") else None
                if isinstance(c, str) and re.sub("[^A-Za-z0-9]", "-", c) == enc and dentro(c):
                    return c
    except OSError:
        pass
    return None
if d == w and s:
    base = glob.escape(os.path.expanduser("~/.claude/projects"))
    hits = [(os.path.getmtime(f), cwd_del_proyecto(f)) for f in glob.glob(os.path.join(base, "*", glob.escape(s) + ".jsonl"))]
    hits = sorted(h for h in hits if h[1])
    if hits:
        d = hits[-1][1]
print(d)' "${CLAUDE_PROJECT_DIR:-$PWD}" "${CLAUDE_CODE_SESSION_ID:-}" "$PWD" 2>/dev/null) || RAIZ="${CLAUDE_PROJECT_DIR:-$PWD}"
[ -n "$RAIZ" ] || RAIZ="${CLAUDE_PROJECT_DIR:-$PWD}"
ENCODED=$(printf '%s\n' "$RAIZ" | sed 's/[^A-Za-z0-9]/-/g')
JSONL_DIR="$HOME/.claude/projects/$ENCODED"
JSONL_COUNT=$(ls "$JSONL_DIR"/*.jsonl 2>/dev/null | wc -l | tr -d ' ')
```

If `JSONL_COUNT` > 0, report:
```
JSONL HISTORY DETECTED: N conversation files found.
Run /backfill-3t to reconstruct sessions, pendientes, learnings, plans, and research from your past conversations.
```

This is informational only — setup continues regardless.

## Step 9: Verify

Run the structure audit:
- All 5 directories exist in memory/
- All 6 index files exist (MEMORY.md + 5 _indexes)
- At least 1 learnings file exists
- At least 1 pendientes monthly archive exists
- Bridge exists in auto-memory
- Bridge is compact (<40 lines) and references memory/

**Git status check (informational only — setup succeeds regardless):**

Run: `command -v git 2>/dev/null`
- If missing: report "Git: not found. /checkpoint-3t will save memory files but skip git commits. Install git if you want checkpoint commits."

If git is found, run: `git rev-parse --is-inside-work-tree 2>/dev/null`
- If not a repo: report "Git: not inside a git repository. /checkpoint-3t will save memory files but skip git commits. Run `git init` if you want checkpoint commits."

If inside a repo, run: `git config user.name && git config user.email`
- If either missing: report "Git: user not configured. /checkpoint-3t commits will fail until you run `git config user.name 'Your Name'` and `git config user.email 'you@example.com'`."
- If both set: report "Git: ready for checkpoint commits."

Report results to the user.
