#!/bin/bash
# Prints a recipe's variables for frost, NUL-separated:
#   S <name> <value>             for a plain variable
#   A <name> <count> <items...>  for an array
#   F <function>                 for each defined build function
# Usage: recipe-dump.sh <recipe-file>
set -euo pipefail
cd "$(dirname "$1")"
source "./$(basename "$1")"
for v in name version release description url license groups source sha256 \
         depends makedepends backup flags options notes tags; do
  decl=$(declare -p "$v" 2>/dev/null) || continue
  declare -n r=$v
  if [[ $decl == "declare -a"* ]]; then
    printf 'A\0%s\0%s\0' "$v" "${#r[@]}"
    (( ${#r[@]} == 0 )) || printf '%s\0' "${r[@]}"
  else
    printf 'S\0%s\0%s\0' "$v" "$r"
  fi
  unset -n r
done
for f in prepare build check package; do
  if declare -F "$f" > /dev/null; then printf 'F\0%s\0' "$f"; fi
done
