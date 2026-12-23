---
description: Split _learnings.md by section — Quick Reference and Topic Files to memory/_learnings/ — dry-run first, your yes, then apply with a backup
---

# /partir-learnings-3t — partir `_learnings.md` por seccion

Mueve `## Quick Reference` a `memory/_learnings/quick-reference.md` y la tabla `## Topic Files` a
`memory/_learnings/topics.md`. `_learnings.md` queda como entrada corta con punteros. El compactador,
recall, rule-reinject y los guardas leen y escriben las dos formas (2.131.0). Las secciones sueltas no se
mueven aqui: para esas esta `/migrar-tier2-3t`.

## Paso 1: dry-run

```bash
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
[ "$JBIN" = NONE ] || python3 "$JBIN/partir-learnings.py" --memory-dir memory
```

**`JBIN=NONE`: para** y di que no se encontraron los scripts del plugin (2.131.0 o mas).

Muestra a la persona, en una tabla corta: que seccion se mueve, cuantas lineas, y cuantas lineas con
texto le quedan a la entrada. Si pasan de 60, di que el resto son secciones sueltas y que
`/migrar-tier2-3t` las mueve a Tier 3. Si sale `PARTIR: nada que hacer`, dilo y termina.

## Paso 2: pedir el si

Pregunta: "¿Parto `_learnings.md` asi?". Sin un si explicito, no sigas.

## Paso 3: aplicar

```bash
python3 "$JBIN/journal-compact.py" --memory-dir memory     # pending/ tiene que quedar vacio
python3 "$JBIN/partir-learnings.py" --memory-dir memory --apply
```

Di donde quedo el respaldo (`.journal/partir-learnings/<fecha>/`). Si la memoria esta en git, el commit
lleva `_learnings.md` y la carpeta `_learnings/`.

Una version del plugin anterior a 2.131.0 en otra maquina no conoce los sub-indices: puede volver a
escribir un `## Topic Files` o un `## Quick Reference` en la entrada. Correr este comando otra vez los
junta en su sub-indice (sin duplicar lo que ya esta).
