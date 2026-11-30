#!/bin/bash
# Runs one recipe's build functions. Called by 'frost build' with:
#   RECIPE  the recipe file       S       the unpacked source tree
#   SRCDIR  all source files       PKG     the package staging root
#   FROST_FLAGS  build.conf        FROST_CHECK=1 to run check()
# Each function starts in $S, runs with errexit and a trace, like the B3 scripts.
set -Eeuo pipefail
# C.UTF-8 (built into glibc): sorts and speaks like POSIX/C, but is UTF-8.
# With plain POSIX, Qt tools print a "locale is not UTF-8" warning that build
# scripts reading their output mistake for data (qca's install paths, B8c).
export LC_ALL=C.UTF-8
# Packaged files: rw-r--r-- / rwxr-xr-x, whatever umask frost was started with
umask 022
trap 'echo "ERROR: command failed (line $LINENO): $BASH_COMMAND" >&2' ERR
source "$RECIPE"
if [[ "${flags:-arctic}" == arctic ]]; then
  source "$FROST_FLAGS"
  export CFLAGS CXXFLAGS LDFLAGS
fi
export MAKEFLAGS="${MAKEFLAGS:--j$(nproc)}" NINJAJOBS="${NINJAJOBS:-$(nproc)}"
export PKG SRCDIR S

phase() {
  declare -F "$1" > /dev/null || return 0
  echo "==> $1()"
  ( cd "$S"; set -x; "$1" )
}

phase prepare
phase build
if [[ "${FROST_CHECK:-0}" == 1 ]] && declare -F check > /dev/null; then
  echo "==> check()"
  rc=0
  ( cd "$S"; set -x; check ) || rc=$?
  echo "FROST_CHECK_RC=$rc"
  if (( rc != 0 )) && [[ " ${options[*]:-} " == *" checkfatal "* ]]; then
    echo "ERROR: test suite failed and this recipe marks it fatal" >&2
    exit 1
  fi
fi
phase package
