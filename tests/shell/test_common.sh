#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# shellcheck disable=SC2016  # single quotes are deliberate in the test descriptions
# Direct tests of the shared helpers in lib/common.sh (they were only reached through the commands that call them).
set -u
# shellcheck source=lib.sh
. "$(dirname "$(readlink -f "$0")")/lib.sh"
setup
# shellcheck source=../../lib/common.sh
. "$ROOT/lib/common.sh"

echo "valid_token"
tok_ok() { valid_token "$1"; }
tok_bad() { ! valid_token "$1"; }
check "plain token" tok_ok "sak_abc123"
check "empty is refused" tok_bad ""
check "a space is refused" tok_bad "sak abc"
check "a tab is refused" tok_bad $'sak\tabc'
check "a newline is refused" tok_bad $'sak\nabc'
check "a double quote is refused" tok_bad 'sak"abc'
check "a backslash is refused" tok_bad 'sak\abc'
check "non-ASCII is refused" tok_bad $'sak_\xc3\xa9'
check "4096 characters are accepted" tok_ok "$(head -c 4096 /dev/zero | tr '\0' a)"
check "4097 characters are refused" tok_bad "$(head -c 4097 /dev/zero | tr '\0' a)"

echo "check_origin"
origin_ok() { local want="$1" got; shift; got="$( (check_origin "$1") 2> /dev/null)" && [ "$got" = "$want" ]; }
origin_bad() { ! ( (check_origin "$1") > /dev/null 2>&1 ); }
check "https is accepted" origin_ok "https://www.spawn.co" "https://www.spawn.co"
check "a trailing slash is dropped" origin_ok "https://www.spawn.co" "https://www.spawn.co/"
check "plain http to 127.0.0.1 with a port" origin_ok "http://127.0.0.1:8080" "http://127.0.0.1:8080"
check "plain http to localhost" origin_ok "http://localhost" "http://localhost"
check "plain http elsewhere is refused" origin_bad "http://www.spawn.co"
check "a look-alike host after 127.0.0.1 is refused" origin_bad "http://127.0.0.1.evil.example"
check "user information is refused" origin_bad "https://www.spawn.co@elsewhere.example"
check "localhost@host is refused" origin_bad "http://localhost@x"
check "an uppercase scheme is refused" origin_bad "HTTPS://www.spawn.co"
check "an empty host is refused" origin_bad "https://"
check "a backslash is refused" origin_bad 'https://a.example\b'
check "a space is refused" origin_bad "https://a.example b"
check "file:// is refused by default" origin_bad "file:///tmp/x"
check "file:// is accepted when a test asks" bash -c '. "$1/lib/common.sh"; SDLCA_ALLOW_FILE_ORIGIN=1 check_origin file:///tmp/x > /dev/null' _ "$ROOT"
check "a bare word is refused" origin_bad "spawn.co"

echo "trace"
ACC="$TMP/acc"; mkdir -p "$ACC"
SDLCA_TURN_ID=t1
trace probe n=42 s='he said "hi" \ $(x)' ts=9 ev=x
line="$(tail -n 1 "$ACC/trace.jsonl")"
check "one line of JSON" python3 -I -B -c 'import json,sys; json.loads(sys.argv[1])' "$line"
check "a number stays a number" python3 -I -B -c 'import json,sys; assert json.loads(sys.argv[1])["n"]==42' "$line"
check "quote, backslash and dollar never reach the file" python3 -I -B -c 'import json,sys; s=json.loads(sys.argv[1])["s"]; assert not any(c in s for c in "\"\\\\$()"), s' "$line"
check "reserved keys cannot be overwritten" python3 -I -B -c 'import json,sys; d=json.loads(sys.argv[1]); assert d["ev"]=="probe" and d["turn"]=="t1" and d["ts"]>1e12' "$line"
check "the file is private" test "$(stat -c %a "$ACC/trace.jsonl")" = 600
SDLCA_TRACE=0 trace nothing
check "SDLCA_TRACE=0 writes nothing" bash -c '! grep -q nothing "$1"' _ "$ACC/trace.jsonl"
unset SDLCA_TRACE
truncate -s 4194305 "$ACC/trace.jsonl"
trace after_rotation
check "a file over 4 MB is moved to .1" test -s "$ACC/trace.jsonl.1" -a "$(stat -c %s "$ACC/trace.jsonl.1")" -gt 4194304
check "the new file holds the new line only" test "$(wc -l < "$ACC/trace.jsonl")" -eq 1
truncate -s 4194305 "$ACC/trace.jsonl"
trace second_rotation
check "the older file moves to .2" test "$(stat -c %s "$ACC/trace.jsonl.2")" -gt 4194304
rm -f "$ACC/trace.jsonl" "$ACC/trace.jsonl.1" "$ACC/trace.jsonl.2"
printf 'x' > "$ACC/trace.jsonl"
trace small
check "a small file is not rotated" test ! -e "$ACC/trace.jsonl.1"

echo "now_ms"
n="$(now_ms)"
check "milliseconds since 1970" test "${#n}" -eq 13

echo "cursor_advance"
mkcur() { printf '{"createdAt":"%s","id":"e"}' "$1" | base64 -w0 | tr '+/' '-_' | tr -d '='; }
new="$(mkcur 2026-01-02T00:00:00Z)"; old="$(mkcur 2026-01-01T00:00:00Z)"
cursor_advance "$new"; cursor_advance "$old"; cursor_advance "-"; cursor_advance ""
check "the cursor never goes back" test "$(cat "$ACC/cursor")" = "$new"
teardown
finish
