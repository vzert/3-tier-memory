---
description: Split _learnings.md by section — Quick Reference and Topic Files to memory/_learnings/ — dry-run first, your yes, then apply with a backup
---

# /partir-learnings-3t — partir `_learnings.md` por seccion

Mueve `## Quick Reference` a `memory/_learnings/quick-reference.md` y la tabla `## Topic Files` a
`memory/_learnings/topics.md`. `_learnings.md` queda como entrada corta con punteros. El compactador,
recall, rule-reinject y los guardas leen y escriben las dos formas (2.134.0). Las secciones sueltas no se
mueven aqui: para esas esta `/migrar-tier2-3t`.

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

## Paso 1: dry-run

Si existe `memory/` en la raiz del proyecto, es esa (Model B); si no, la de auto-memoria (Model A). En un
worktree de git, el bloque de abajo pasa a la memoria del principal.

```bash
MEMORY_DIR="memory"   # Model B; use the auto-memory path for Model A
_MH=""; for _c in "${CLAUDE_PLUGIN_ROOT:-}/bin/memory-home.sh" "$PWD/plugins/3-tier-memory/bin/memory-home.sh" "$(find "$HOME/.claude/plugins" -name memory-home.sh -path '*/3-tier-memory/*' 2>/dev/null | sort -V | tail -1)"; do [ -f "$_c" ] && { _MH="$_c"; break; }; done; [ -n "$_MH" ] && _M=$(bash "$_MH" --memory-dir "$PWD") && [ "$_M" != "$PWD/memory" ] && [ -d "$_M" ] && MEMORY_DIR="$_M"   # worktree de git: la memoria del principal (2.52.0)
if [ -n "$CLAUDE_PLUGIN_ROOT" ] && [ -f "${CLAUDE_PLUGIN_ROOT}/bin/partir-learnings.py" ]; then
  JBIN="${CLAUDE_PLUGIN_ROOT}/bin"
elif [ -f "plugins/3-tier-memory/bin/partir-learnings.py" ]; then
  JBIN="$PWD/plugins/3-tier-memory/bin"     # el repo del propio plugin: el arbol de trabajo, no la cache
else
  _R=$(find "$HOME/.claude/plugins" -name resolve-plugin-bin.sh -path "*/3-tier-memory/*" 2>/dev/null | sort -V | tail -1)
  _B=$([ -n "$_R" ] && bash "$_R" 2>/dev/null)
  [ -n "$_B" ] || _B=$(dirname "$(find "$HOME/.claude/plugins" -name "partir-learnings.py" -path "*/3-tier-memory/*" 2>/dev/null | sort -V | tail -1)")
  JBIN=${_B}
fi
{ [ -n "$JBIN" ] && [ -f "$JBIN/partir-learnings.py" ] && [ -f "$JBIN/journal-compact.py" ]; } || JBIN=NONE
echo "JBIN=$JBIN"
[ "$JBIN" = NONE ] || python3 "$JBIN/partir-learnings.py" --memory-dir "$MEMORY_DIR"
```

**`JBIN=NONE`: para** y di que no se encontraron los scripts del plugin (2.134.0 o mas).

Muestra a la persona, en una tabla corta: que seccion se mueve, cuantas lineas, y cuantas lineas con
texto le quedan a la entrada. Si pasan de 60, di que el resto son secciones sueltas y que
`/migrar-tier2-3t` las mueve a Tier 3. Si sale `PARTIR: nada que hacer`, dilo y termina.

## Paso 2: pedir el si

Pregunta: "¿Parto `_learnings.md` asi?". Sin un si explicito, no sigas.

## Paso 3: aplicar

```bash
python3 "$JBIN/journal-compact.py" --memory-dir "$MEMORY_DIR"     # pending/ tiene que quedar vacio
python3 "$JBIN/partir-learnings.py" --memory-dir "$MEMORY_DIR" --apply
```

Di donde quedo el respaldo (`.journal/partir-learnings/<fecha>/`). El proximo arranque de sesion pone al dia el puente de auto-memoria para que su `grep` mire tambien `memory/_learnings/` (solo si el puente tiene el texto de la plantilla; uno editado a mano no se toca). Si la memoria esta en git, el commit
lleva `_learnings.md` y la carpeta `_learnings/`.

Una version del plugin anterior a 2.134.0 en otra maquina no conoce los sub-indices: puede volver a
escribir un `## Topic Files` o un `## Quick Reference` en la entrada. Correr este comando otra vez los
junta en su sub-indice (sin duplicar lo que ya esta).
