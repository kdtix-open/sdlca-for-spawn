#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Static checks for the whole repository. CI runs exactly this. Tools that are not installed are
# skipped with a notice locally; in CI (CI=true) a missing tool is a failure. The last line counts the skipped steps, so
# "lint: passed" is never read as "all nine ran". scripts/install-lint-tools.sh installs the missing tools in a throwaway folder.
# usage: scripts/lint.sh
set -uo pipefail
cd "$(dirname "$(readlink -f "$0")")/.." || exit 1
export PYTHONDONTWRITEBYTECODE=1
fail=0
skipped=()

have() {
  if command -v "$1" > /dev/null 2>&1; then return 0; fi
  if [ "${CI:-}" = "true" ]; then echo "MISSING TOOL (required in CI): $1"; fail=1; else echo "skipped (not installed): $1"; skipped+=("$1"); fi
  return 1
}
step() { printf '\n== %s\n' "$1"; }

SHELL_FILES=(bin/sdlca-mcp-help bin/sdlca-token bin/sdlca-as bin/sdlca-api bin/sdlca-friends bin/sdlca-listen bin/sdlca-on-chat bin/sdlca-look bin/sdlca-onboard bin/sdlca-body bin/sdlca-card bin/sdlca-proof bin/sdlca-persona bin/sdlca-crew bin/sdlca-invites bin/sdlca-ext bin/sdlca-asset bin/sdlca-maint bin/sdlca-replay bin/sdlca-status bin/sdlca-doctor
  lib/common.sh scripts/*.sh tests/run.sh tests/shell/*.sh tests/shims/curl tests/shims/spawn tests/shims/bun tests/shims/systemctl tests/shims/gh)
PY_FILES=(bin/sdlca-say bin/sdlca-worlds bin/sdlca-allow bin/sdlca-notes bin/sdlca-audit bin/sdlca-trace lib/*.py scripts/*.py tests/*.py)

step "every command in bin/ is checked"
# A new bin/sdlca-foo that is in neither list would escape every check below, so it fails here until it is added to one of them.
for f in bin/*; do
  [ -f "$f" ] || continue
  case " ${SHELL_FILES[*]} ${PY_FILES[*]} " in *" $f "*) continue ;; esac
  echo "NOT CHECKED: $f is in neither SHELL_FILES nor PY_FILES (scripts/lint.sh)"
  fail=1
done

step "bash -n"
for f in "${SHELL_FILES[@]}"; do bash -n "$f" || fail=1; done

step "python compile and javascript syntax"
for f in "${PY_FILES[@]}"; do python3 -I -B -c 'import sys; compile(open(sys.argv[1]).read(), sys.argv[1], "exec")' "$f" || fail=1; done
if command -v node > /dev/null 2>&1; then
  for f in lib/*.mjs; do node --check "$f" || fail=1; done
elif command -v bun > /dev/null 2>&1; then
  for f in lib/*.mjs; do bun build --no-bundle "$f" > /dev/null || fail=1; done
elif [ "${CI:-}" = "true" ]; then echo "MISSING TOOL (required in CI): node or bun"; fail=1
else echo "skipped (not installed): node or bun"; skipped+=("node/bun"); fi

step "shellcheck"
if have shellcheck; then shellcheck "${SHELL_FILES[@]}" || fail=1; fi

step "yamllint"
if have yamllint; then
  yamllint -c .yamllint.yml slack .github .yamllint.yml || fail=1
fi

step "actionlint"
if compgen -G ".github/workflows/*.y*ml" > /dev/null && have actionlint; then actionlint || fail=1; fi

step "secrets"
bash scripts/check-secrets.sh || fail=1

step "license"
# LICENSE must stay the unmodified Apache License 2.0 text: this is the sha256 of the file published at
# https://www.apache.org/licenses/LICENSE-2.0.txt (checked on 2026-11-17).
LICENSE_SHA256=cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30
if command -v sha256sum > /dev/null 2>&1; then
  actual="$(sha256sum LICENSE | cut -d' ' -f1)"
else
  actual="$(shasum -a 256 LICENSE 2> /dev/null | cut -d' ' -f1)"
fi
if [ "$actual" = "$LICENSE_SHA256" ]; then
  echo "LICENSE is the unmodified Apache-2.0 text"
else
  echo "LICENSE has changed (sha256 ${actual:-unknown}); it must stay the unmodified Apache License 2.0 text" >&2
  fail=1
fi

step "markdown links"
python3 -I -B scripts/check-links.py || fail=1

step "tests"
log="$(mktemp)"
if bash tests/run.sh > "$log" 2>&1; then echo "tests passed"; else tail -30 "$log"; fail=1; fi
rm -f "$log"

echo
if [ "$fail" -ne 0 ]; then echo "lint: FAILED"
elif [ "${#skipped[@]}" -eq 0 ]; then echo "lint: all checks passed"
else echo "lint: passed, but ${#skipped[@]} tool(s) were not installed and their steps were skipped: ${skipped[*]} (CI runs them; CI=true makes a missing tool a failure; scripts/install-lint-tools.sh installs them)"; fi
exit "$fail"
