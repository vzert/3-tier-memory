#!/usr/bin/env bash
# Huella de todo lo que decide el resultado de un trabajo de tests.yml. Mismo resultado para la misma
# huella: si ya salio verde con ella, el CI no lo repite (antes, cada merge a main repetia las 2 h que
# el PR acababa de pasar con los mismos ficheros).
#
# Uso: tools/huella-ci.sh suites | plugin | tools
#   suites  el arbol entero: las suites leen de todo el repo.
#   plugin  los casos caso() de mutation-check.sh: copian bin/, templates/ y commands/, y nada mas.
#   tools   los caso_tools(): prueban el runner y el arnes, no el plugin. De mutation-check.sh se quitan
#           las lineas que solo declaran casos del plugin; casi todo PR anade alguna.
# Ante la duda, un fichero ENTRA: de mas repite trabajo, de menos da por probado algo que no lo esta.
# Lee el commit (HEAD), no el disco.
#
# sella-huellas: no (solo lee)
set -euo pipefail
cd "$(dirname "$0")/.."
arbol() { git ls-tree -r HEAD -- "$@"; }
case "${1:-}" in
  suites) lista=$(git rev-parse 'HEAD^{tree}') ;;
  plugin) lista=$(arbol plugins/3-tier-memory/bin plugins/3-tier-memory/templates plugins/3-tier-memory/commands \
                    tools/mutaciones tools/mutation-check.sh tools/corta-al-caer.py tools/recorta-suite.py tools/run-tests.sh \
                    tools/tmp-propio.sh tools/huella-ci.sh .github/workflows/tests.yml .github/actions) ;;
  tools)
    mc=$(git show HEAD:tools/mutation-check.sh)
    usados=$(printf '%s\n' "$mc" | sed -nE 's/^caso_tools .* (m_[a-z0-9_]+\.py) .*/\1/p' | sort -u)
    [ -n "$usados" ] || { echo "huella-ci: ningun caso_tools en mutation-check.sh" >&2; exit 1; }
    lista=$(arbol tools .github/workflows/tests.yml .github/actions | grep -vE $'\ttools/(recall-bench/|mutaciones/|mutation-check\\.sh$)')
    for m in $usados; do lista="$lista
$(arbol "tools/mutaciones/$m")"; done
    lista="$lista
$(printf '%s\n' "$mc" | grep -vE '^(caso |#|echo( "[^"]*")?$|$)|^[A-Z]+=(test-|m_)[^ ]*(; [A-Z]+=(test-|m_)[^ ]*)?$')" ;;
  *) echo "uso: $0 suites|plugin|tools" >&2; exit 2 ;;
esac
{ echo "$1"; uname -s; bash --version | head -1; python3 --version; git --version; printf '%s\n' "$lista"; } \
  | git hash-object --stdin
