#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run only the tests that mention a changed file, for a fast check while you work. It is not a replacement for tests/run.sh: run
# that (and scripts/lint.sh) before you say a change is done.
# A file counts as changed when git says so (modified, staged or new). A test file that changed is run itself; any other file is
# looked up by file name in tests/ (bin/sdlca-look finds the tests that say "sdlca-look"; lib/route.py finds those that say "route.py"
# or import route).
# A change with no test that mentions it, or to tests/helpers.py, tests/shims, tests/shell/lib.sh or tests/run.sh, runs everything.
# usage: scripts/test-changed.sh [--all] [--list] [file ...]
#   --all   run tests/run.sh
#   --list  print the test files that would run and stop
#   file    use these paths instead of asking git
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/.."
all=0 list=0 files=()
for a in "$@"; do
  case "$a" in
    --all) all=1 ;;
    --list) list=1 ;;
    -*) echo "test-changed: unknown option $a" >&2; exit 2 ;;
    *) files+=("$a") ;;
  esac
done
if [ "${#files[@]}" -eq 0 ] && [ "$all" -eq 0 ]; then
  while IFS= read -r f; do files+=("$f"); done < <({ git diff --name-only HEAD; git ls-files --others --exclude-standard; } | sort -u)
fi
selected=()
add() { local t; for t in "${selected[@]:-}"; do [ "$t" = "$1" ] && return 0; done; selected+=("$1"); }
for f in "${files[@]:-}"; do
  [ -n "$f" ] || continue
  case "$f" in
    tests/helpers.py | tests/run.sh | tests/shell/lib.sh | tests/shims/*) all=1 ;;
    tests/test_*.py | tests/shell/test_*.sh) add "$f" ;;
    bin/* | lib/* | scripts/*)
      base="$(basename "$f")"
      stem="${base%.*}"
      found=0
      while IFS= read -r t; do add "$t"; found=1; done < <(grep -l -E -e "(^|[^A-Za-z0-9_.-])$base" -e "^(import|from) ${stem//-/_}( |$)" tests/test_*.py tests/shell/test_*.sh 2> /dev/null || true)
      [ "$found" -eq 1 ] || all=1
      ;;
    *.md | design/*) ;; # documentation: scripts/check-links.py is part of lint.sh
    *) all=1 ;;
  esac
done
if [ "$all" -eq 1 ]; then
  [ "$list" -eq 1 ] && { echo "tests/run.sh (everything)"; exit 0; }
  exec bash tests/run.sh
fi
if [ "${#selected[@]}" -eq 0 ]; then echo "test-changed: no code or test file changed; nothing to run"; exit 0; fi
if [ "$list" -eq 1 ]; then printf '%s\n' "${selected[@]}"; exit 0; fi
export PYTHONDONTWRITEBYTECODE=1
for t in "${selected[@]}"; do
  echo "== $t"
  case "$t" in
    *.py) python3 -I -B -m unittest discover -s tests -p "$(basename "$t")" ;;
    *.sh) bash "$t" ;;
  esac
done
echo "selected tests passed (this is not the full suite: run bash tests/run.sh before you finish)"
