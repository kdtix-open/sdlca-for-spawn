#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# shellcheck disable=SC2016  # single quotes are deliberate in the test descriptions
set -u
# shellcheck source=lib.sh
. "$(dirname "$(readlink -f "$0")")/lib.sh"
doctor() { "$ROOT/bin/sdlca-doctor" "$@"; }

echo "a ready account"
setup
mkdir -p "$TMP/clones/alice/game-1/.git"
printf 'SDLCA_AGENT_CMD="cat"\n' >> "$ACC/env"
out="$(doctor alice 2>&1)"; rc=$?
check "exit status 0" test "$rc" -eq 0
check "the world is counted" bash -c "printf '%s' '$out' | grep -q 'valid, 1 world(s) served'"
check "no FAIL line" bash -c "! printf '%s' '$out' | grep -q '^FAIL'"
check "the token is never printed" bash -c "! printf '%s' '$out' | grep -q sak_secret"
teardown

echo "problems are named and fail"
setup
printf 'SDLCA_AGENT_CMD="cat"\n' >> "$ACC/env"
out="$(doctor alice 2>&1)"; rc=$?
check "a world without a clone fails" test "$rc" -eq 1
check "  and names the world" bash -c "printf '%s' '$out' | grep -q 'world @alice/game-1: no git clone'"
mkdir -p "$TMP/clones/alice/game-1/.git"
printf '{bad' > "$SDLCA_SPAWN_HOME/worlds.json"
out="$(doctor alice 2>&1)"; rc=$?
check "a damaged registry fails" bash -c "[ $rc -eq 1 ] && printf '%s' '$out' | grep -q 'worlds.json: damaged'"
teardown
setup
out="$(doctor alice 2>&1)"; rc=$?
check "no agent command fails" bash -c "[ $rc -eq 1 ] && printf '%s' '$out' | grep -q 'SDLCA_AGENT_CMD: not set'"
printf 'SDLCA_AGENT_CMD="cat"\nSDLCA_MAX_RUNS_PER_HOUR=many\n' >> "$ACC/env"
out="$(doctor alice 2>&1)"; rc=$?
check "a cap that is not a number fails" bash -c "[ $rc -eq 1 ] && printf '%s' '$out' | grep -q 'not a whole number'"
chmod 644 "$SDLCA_SPAWN_HOME/accounts/alice/token"
out="$(doctor alice 2>&1)"
check "a token file open to others fails" bash -c "printf '%s' '$out' | grep -q 'token file: readable or writable by group'"
chmod 666 "$ACC/env"
out="$(doctor alice 2>&1)"; rc=$?
check "an env file open to others stops at once" bash -c "[ $rc -eq 1 ] && printf '%s' '$out' | grep -q 'env file: writable'"
chmod 600 "$ACC/env"
check "an unknown account fails" bash -c "! '$ROOT/bin/sdlca-doctor' nobody > /dev/null 2>&1"
check "a bad name is refused" bash -c "! '$ROOT/bin/sdlca-doctor' '../x' > /dev/null 2>&1"
check "--help prints the usage" bash -c "'$ROOT/bin/sdlca-doctor' --help | grep -q '^usage: sdlca-doctor'"
teardown

finish
