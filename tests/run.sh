#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run every test. No network, no tokens: external programs are replaced by shims in tests/shims.
# The shell test files run one after the other; each must print at least as many "ok" lines as tests/shell/EXPECTED_COUNTS says
# (a file cut short by a mistake would otherwise lose checks without a failure). After you add checks, refresh the counts with
#   bash tests/run.sh --update-counts
# Each file's time is printed, so a test that grows slow shows up.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/.."
export PYTHONDONTWRITEBYTECODE=1
update=0
[ "${1:-}" != "--update-counts" ] || update=1
counts=tests/shell/EXPECTED_COUNTS
tmp_counts="$(mktemp)"
trap 'rm -f "$tmp_counts"' EXIT
python3 -I -B -m unittest discover -s tests -p 'test_*.py' -v
bad=0
for t in tests/shell/test_*.sh; do
  echo "== $t"
  out="$(mktemp)"
  start=$SECONDS
  rc=0
  bash "$t" > "$out" 2>&1 || rc=$?
  cat "$out"
  oks="$(grep -c '^  ok ' "$out" || true)"
  rm -f "$out"
  echo "== $t: $oks checks passed in $((SECONDS - start)) s"
  [ "$rc" -eq 0 ] || { echo "FAIL: $t exited with status $rc"; bad=1; }
  printf '%s %s\n' "$(basename "$t")" "$oks" >> "$tmp_counts"
  if [ "$update" -eq 0 ]; then
    want="$(awk -v n="$(basename "$t")" '$1 == n { print $2 }' "$counts" 2> /dev/null || true)"
    if [ -z "$want" ]; then echo "FAIL: $t has no line in $counts (run: bash tests/run.sh --update-counts)"; bad=1
    elif [ "$oks" -lt "$want" ]; then echo "FAIL: $t printed $oks ok lines, fewer than the $want that $counts expects (a cut-short file?)"; bad=1; fi
  fi
done
if [ "$update" -eq 1 ]; then cp "$tmp_counts" "$counts"; echo "updated $counts"; fi
[ "$bad" -eq 0 ] || { echo "SOME TESTS FAILED"; exit 1; }
echo "all tests passed"
