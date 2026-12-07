#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# What the small tools refuse to do: send a local file, take an odd token, write a screenshot anywhere, join a world or an
# account they should not, leave a browser or a credential behind, or build a handler command a shell can misread.
# shellcheck disable=SC2016  # single quotes are deliberate in the test descriptions
set -u
# shellcheck source=lib.sh
. "$(dirname "$(readlink -f "$0")")/lib.sh"

api() { SPAWN_TOKEN_FILE="$ACC/token" "$ROOT/bin/sdlca-api" "$@"; }

echo "sdlca-api never lets curl read a local file"
setup
printf 'top secret file contents' > "$TMP/secret.txt"
api POST /api/agent/v1/x "@$TMP/secret.txt" > /dev/null 2> "$TMP/err"; rc=$?
check "a body that starts with @ is refused" test "$rc" -ne 0
check "the refusal says why" grep -q 'a leading @' "$TMP/err"
check "curl was never started" bash -c "! grep -q '^ARGV' '$SHIM_LOG'"
api GET /api/agent/v1/me '@/etc/passwd' > /dev/null 2>&1; check "also on GET" test $? -ne 0
api POST /api/agent/v1/x '{"mention":"@bob"}' > /dev/null 2>&1; check "an @ inside the JSON is fine" test $? -eq 0
check "that body reached curl as text" grep -q 'BODY: {"mention":"@bob"}' "$SHIM_LOG"
teardown

echo "sdlca-api passes a failed request on: curl's status, nothing on stdout, a trace row"
setup
ACC="$ACC" SHIM_CURL_STATUS=500 api GET /api/agent/v1/me > "$TMP/out.txt" 2> "$TMP/err"; rc=$?
check "an HTTP error status makes it exit 22 (--fail is on)" test "$rc" -eq 22
check "  nothing is printed on stdout" test ! -s "$TMP/out.txt"
check "  the trace row says rc=22" grep -q '"ev":"api.call".*"rc":22' "$ACC/trace.jsonl"
check "  the method was GET" grep -q '^METHOD: GET' "$SHIM_LOG"
ACC="$ACC" SHIM_CURL_EXIT=28 api GET /api/agent/v1/me > /dev/null 2>&1; rc=$?
check "a curl timeout (28) is passed on" test "$rc" -eq 28
check "  and traced" grep -q '"ev":"api.call".*"rc":28' "$ACC/trace.jsonl"
SHIM_CURL_STATUS=404 api POST /api/agent/v1/x '{}' > /dev/null 2>&1; rc=$?
check "a POST that gets a 404 also fails" test "$rc" -eq 22
check "  and was sent with -X POST" grep -q '^METHOD: POST' "$SHIM_LOG"
SHIM_CURL_STATUS=200 api GET /api/agent/v1/me > /dev/null 2>&1; check "a 200 is fine" test $? -eq 0
teardown

echo "curl ignores ~/.curlrc and does not expand [1-3] or {a,b} in a URL"
setup
api GET '/x[1-3]' > /dev/null 2>&1
check "-q is curl's first argument" grep -q '^ARGV: -q ' "$SHIM_LOG"
check "--globoff is set" grep -q -- ' --globoff ' "$SHIM_LOG"
teardown

echo "a token file with odd content is refused, and the error never prints it"
setup
for bad in 'sak_aaaa"bbbb' 'sak_aaaa\bbbb' 'sak_aaaa bbbb' $'sak_aaaa\nsak_bbbb' $'sak_caf\xc3\xa9_cccc'; do
  : > "$SHIM_LOG"
  printf '%s' "$bad" > "$ACC/token"
  api GET /api/agent/v1/me > "$TMP/stdout.txt" 2> "$TMP/stderr.txt"; rc=$?
  check "refused: $(printf '%q' "$bad")" test "$rc" -ne 0
  check "  no request was made" bash -c "! grep -q '^ARGV' '$SHIM_LOG'"
  check "  the error does not hold the token" bash -c "! grep -q 'sak_' '$TMP/stdout.txt' '$TMP/stderr.txt'"
  check "  the error says what to do" grep -q 'store it again with sdlca-token' "$TMP/stderr.txt"
done
printf 'sak_secret_token_value\n' > "$ACC/token"
api GET /api/agent/v1/me > /dev/null 2>&1; check "a normal token (with its newline) still works" test $? -eq 0
teardown

echo "sdlca-token refuses what a token never contains"
setup
for bad in 'sak_aaaaaaaaaaaaaaaaaaaa"b' 'sak_aaaaaaaaaaaaaaaaaaaa\b' 'sak_aaaaaaaa aaaaaaaaaaaa' 'sak_short'; do
  printf '%s\n' "$bad" | "$ROOT/bin/sdlca-token" add bob --owner bob --stdin > /dev/null 2> "$TMP/err"; rc=$?
  check "refused: $(printf '%q' "$bad")" test "$rc" -ne 0
  check "  no token file was stored" test ! -e "$SDLCA_SPAWN_HOME/accounts/bob/token"
done
teardown

echo "an origin is a plain host name and port, and nothing a parser could read two ways"
setup
for origin in 'https://evil.example\.spawn.co' 'http://localhost:80\evil' 'https://a b' 'https://x.example?.spawn.co' 'http://localhost.evil.com' 'https://host:port' $'https://x.example\t.spawn.co'; do
  SPAWN_ORIGIN="$origin" api GET /x > /dev/null 2>&1; rc=$?
  check "api refuses the origin $(printf '%q' "$origin")" test "$rc" -ne 0
done
SPAWN_ORIGIN='https://www.spawn.co:443/' api GET /x > /dev/null 2>&1; check "a host with a port and a trailing slash is fine" test $? -eq 0
teardown

echo "spawn_curl pins no redirect, http and https only, and no proxy for plain http"
setup
SPAWN_ORIGIN=http://127.0.0.1:9 api GET /x > /dev/null 2>&1
check "--max-redirs 0 is set" grep -q -- ' --max-redirs 0 ' "$SHIM_LOG"
check "--proto limits the schemes" grep -q -- "--proto =https,http " "$SHIM_LOG"
check "a plain-http URL never goes through a proxy" grep -q -- "--noproxy \* " "$SHIM_LOG"
: > "$SHIM_LOG"
api GET /x > /dev/null 2>&1
check "an https URL keeps the environment's proxy settings" bash -c "! grep -q -- '--noproxy' '$SHIM_LOG'"
teardown

echo "sdlca-api never calls the door to Spawn's assistant"
setup
for target in /api/studio-chat /api/Studio-Chat/send /api/studio%2Dchat /api/studio%252dchat '/api/x/../studio-chat?a=1' /api/studio_chat; do
  for method in GET POST; do
    : > "$SHIM_LOG"
    api "$method" "$target" > /dev/null 2> "$TMP/err"; rc=$?
    check "refused: $method $target" test "$rc" -ne 0
    check "  curl never started" bash -c "! grep -q '^ARGV' '$SHIM_LOG'"
  done
done
api GET /api/agent/v1/me > /dev/null 2>&1; check "an ordinary path still works" test $? -eq 0
teardown

echo "inside an agent turn the tools act only as the turn's own account"
setup
mkdir -p "$SDLCA_SPAWN_HOME/accounts/bob"
printf 'sak_other_token_value\n' > "$SDLCA_SPAWN_HOME/accounts/bob/token"
printf 'OWNER=bob\nSPAWN_USERNAME=bob_helper\nSPAWN_TOKEN_FILE=%s/accounts/bob/token\n' "$SDLCA_SPAWN_HOME" > "$SDLCA_SPAWN_HOME/accounts/bob/env"
chmod 600 "$SDLCA_SPAWN_HOME/accounts/bob/env" "$SDLCA_SPAWN_HOME/accounts/bob/token"
turn() { SDLCA_TURN_ACCOUNT=alice SDLCA_TURN_TOKEN_FILE="$ACC/token" "$@"; }
turn env SPAWN_TOKEN_FILE="$SDLCA_SPAWN_HOME/accounts/bob/token" "$ROOT/bin/sdlca-api" GET /x > /dev/null 2> "$TMP/err"; check "sdlca-api refuses another account's token" test $? -ne 0
check "  and says why" grep -q "turn's own account token" "$TMP/err"
turn env SPAWN_TOKEN_FILE="$ACC/token" "$ROOT/bin/sdlca-api" GET /x > /dev/null 2>&1; check "sdlca-api with the turn's own token works" test $? -eq 0
turn "$ROOT/bin/sdlca-as" bob true > /dev/null 2>&1; check "sdlca-as refuses another account" test $? -ne 0
turn "$ROOT/bin/sdlca-as" alice true > /dev/null 2>&1; check "sdlca-as allows the turn's own account" test $? -eq 0
turn "$ROOT/bin/sdlca-friends" bob > /dev/null 2>&1; check "sdlca-friends refuses another account" test $? -ne 0
turn "$ROOT/bin/sdlca-token" list > /dev/null 2>&1; check "sdlca-token is not available in a turn" test $? -ne 0
turn "$ROOT/bin/sdlca-onboard" bob > /dev/null 2>&1; check "sdlca-onboard is not available in a turn" test $? -ne 0
turn env SPAWN_TOKEN_FILE="$SDLCA_SPAWN_HOME/accounts/bob/token" python3 -I -B "$ROOT/bin/sdlca-say" dm @bob - <<< hi > /dev/null 2> "$TMP/err"; check "sdlca-say refuses another account's token" grep -q "turn's own account token" "$TMP/err"
turn env SPAWN_TOKEN_FILE="$SDLCA_SPAWN_HOME/accounts/bob/token" SPAWN_USERNAME=bob_helper ACCOUNT=bob python3 -I -B "$ROOT/bin/sdlca-worlds" > /dev/null 2> "$TMP/err"; check "sdlca-worlds refuses another account's token" grep -q "turn's own account" "$TMP/err"
teardown

echo "sdlca-crew only asks, for a real app id, as the turn's own account"
setup
APP="123e4567-e89b-12d3-a456-426614174000"
crew() { "$ROOT/bin/sdlca-crew" "$@"; }
crew alice ask "$APP" > "$TMP/crew.out" 2> "$TMP/crew.err"; check "an ask for an app id works" test $? -eq 0
check "  it POSTed to that game's crew/ask door" grep -q "api/games/$APP/crew/ask" "$SHIM_LOG"
check "  with the POST method" grep -q '^METHOD: POST' "$SHIM_LOG"
check "  and said what comes next" grep -q 'creator must approve' "$TMP/crew.out"
check "  and never printed the token" bash -c "! grep -q 'sak_' '$TMP/crew.out' '$TMP/crew.err'"
: > "$SHIM_LOG"
crew alice ask "$APP" --dry-run > "$TMP/crew.out" 2>&1; check "--dry-run works" test $? -eq 0
check "  and sent nothing" bash -c "! grep -q '^ARGV' '$SHIM_LOG'"
for bad in "@lanthief/game-1" "123" "$APP/../x" "123e4567-e89b-12d3-a456-42661417400" "123e4567-e89b-12d3-a456-4266141740000" "../me"; do
  : > "$SHIM_LOG"
  crew alice ask "$bad" > /dev/null 2>&1; check "refused as an app id: $bad" test $? -ne 0
  check "  nothing was sent" bash -c "! grep -q '^ARGV' '$SHIM_LOG'"
done
crew alice join "$APP" > /dev/null 2>&1; check "only the word ask is accepted" test $? -ne 0
crew alice ask "$APP" --force > /dev/null 2>&1; check "an unknown option is refused" test $? -ne 0
SHIM_CURL_STATUS=404 crew alice ask "$APP" > /dev/null 2>&1; check "a refusal from Spawn is a failure" test $? -ne 0
mkdir -p "$SDLCA_SPAWN_HOME/accounts/bob"
printf 'OWNER=bob\nSPAWN_USERNAME=bob_helper\nSPAWN_TOKEN_FILE=%s/accounts/bob/token\n' "$SDLCA_SPAWN_HOME" > "$SDLCA_SPAWN_HOME/accounts/bob/env"
printf 'sak_other_token_value\n' > "$SDLCA_SPAWN_HOME/accounts/bob/token"
chmod 600 "$SDLCA_SPAWN_HOME/accounts/bob/env" "$SDLCA_SPAWN_HOME/accounts/bob/token"
SDLCA_TURN_ACCOUNT=alice SDLCA_TURN_TOKEN_FILE="$ACC/token" crew bob ask "$APP" > /dev/null 2>&1; check "inside a turn another account is refused" test $? -ne 0
SDLCA_TURN_ACCOUNT=alice SDLCA_TURN_TOKEN_FILE="$ACC/token" crew alice ask "$APP" > /dev/null 2>&1; check "inside a turn the turn's own account works" test $? -eq 0
teardown

echo "sdlca-invites lists build invites and accepts only the invite it was told to, and an agent only from its owner"
setup
INV1="aaaaaaaa-1111-4222-8333-444444444444"
INV2="bbbbbbbb-1111-4222-8333-444444444444"
INV3="cccccccc-1111-4222-8333-444444444444"
export SHIM_INVITES='{"invites":[{"id":"'$INV1'","appId":"11111111-1111-4111-8111-111111111111","appName":"Sample World","inviter":"stranger","expiresAt":"2030-01-01"},{"id":"'$INV2'","appId":"22222222-2222-4222-8222-222222222222","appName":"Den","inviter":"alice","expiresAt":null},{"id":"'$INV3'","appId":"33333333-3333-4333-8333-333333333333","appName":"Pal","inviter":"carol","expiresAt":null}]}'
printf '{"slack":{"workspace":"","members":[]},"spawn":{"alice":["carol"]}}\n' > "$SDLCA_SPAWN_HOME/allowlist.json"
inv() { "$ROOT/bin/sdlca-invites" "$@"; }
tinv() { SDLCA_TURN_ACCOUNT=alice SDLCA_TURN_TOKEN_FILE="$ACC/token" "$ROOT/bin/sdlca-invites" "$@"; }
inv alice list > "$TMP/inv.out" 2> "$TMP/inv.err"; check "list works" test $? -eq 0
check "  it shows the invite id and the world" grep -q "$INV1.*Sample World" "$TMP/inv.out"
check "  a stranger is marked not allowed" bash -c "grep '$INV1' '$TMP/inv.out' | grep -q 'stranger.*no\$'"
check "  the owner is marked allowed" bash -c "grep '$INV2' '$TMP/inv.out' | grep -q 'alice.*yes\$'"
check "  a name in the allowlist is marked allowed" bash -c "grep '$INV3' '$TMP/inv.out' | grep -q 'carol.*yes\$'"
check "  no token in the output" bash -c "! grep -q 'sak_' '$TMP/inv.out' '$TMP/inv.err'"
: > "$SHIM_LOG"
inv alice accept "$INV1" > "$TMP/inv.out" 2>&1; check "a person can accept an invite from anyone it is shown" test $? -eq 0
check "  it POSTed to that invite" grep -q "api/invites/$INV1/accept" "$SHIM_LOG"
check "  and said the standing" grep -q 'standing=editor' "$TMP/inv.out"
: > "$SHIM_LOG"
tinv alice accept "$INV1" > "$TMP/inv.out" 2>&1; check "inside a turn a stranger's invite is refused" test $? -ne 0
check "  nothing was accepted" bash -c "! grep -q '^METHOD: POST' '$SHIM_LOG'"
check "  and it says a person must" grep -q 'a person must accept' "$TMP/inv.out"
tinv alice accept "$INV2" > /dev/null 2>&1; check "inside a turn the owner's invite is accepted" test $? -eq 0
tinv alice accept "$INV3" > /dev/null 2>&1; check "inside a turn an allowlisted name's invite is accepted" test $? -eq 0
: > "$SHIM_LOG"
inv alice accept "dddddddd-1111-4222-8333-444444444444" > /dev/null 2>&1; check "an id that is not pending is refused" test $? -ne 0
check "  nothing was sent but the list read" bash -c "! grep -q '^METHOD: POST' '$SHIM_LOG'"
for bad in "$INV1/../x" "123" "@x" "../me"; do
  inv alice accept "$bad" > /dev/null 2>&1; check "refused as an invite id: $bad" test $? -ne 0
done
inv alice accept > /dev/null 2>&1; check "accept needs an id" test $? -ne 0
inv alice list extra > /dev/null 2>&1; check "list takes nothing else" test $? -ne 0
inv alice join "$INV1" > /dev/null 2>&1; check "only list and accept exist" test $? -ne 0
mkdir -p "$SDLCA_SPAWN_HOME/accounts/bob"
printf 'OWNER=bob\nSPAWN_USERNAME=bob_helper\nSPAWN_TOKEN_FILE=%s/accounts/bob/token\n' "$SDLCA_SPAWN_HOME" > "$SDLCA_SPAWN_HOME/accounts/bob/env"
printf 'sak_other_token_value\n' > "$SDLCA_SPAWN_HOME/accounts/bob/token"
chmod 600 "$SDLCA_SPAWN_HOME/accounts/bob/env" "$SDLCA_SPAWN_HOME/accounts/bob/token"
tinv bob list > /dev/null 2>&1; check "inside a turn another account is refused" test $? -ne 0
unset SHIM_INVITES
teardown

# --- sdlca-look -------------------------------------------------------------------------------------------------------------------
# Helpers for its groups. No real client, browser or network is used: the spawn and bun shims stand in for them.

# look_setup: a runtime home, a kit folder of its own (so that a test can take things from it), a registry that serves a few worlds, and
# a second account.
look_setup() {
  setup
  KIT="$TMP/kit"
  mkdir -p "$KIT/node_modules/playwright-core"
  ln -s "$ROOT/bin" "$KIT/bin"; ln -s "$ROOT/lib" "$KIT/lib"
  cat > "$SDLCA_SPAWN_HOME/worlds.json" << JSON
{"worlds":{
"w-111":{"owner":"alice","slug":"game-1","address":"@alice/game-1","appId":"app-111","clone_path":"$TMP/clones/alice/game-1","aliases":[]},
"w-333":{"owner":"helper","slug":"game-1","address":"@@helper/game-1","appId":"app-333","clone_path":"$TMP/clones/helper/game-1","aliases":[],"accounts":["alice"]},
"w-444":{"owner":"alice","slug":"new-name","address":"@alice/new-name","appId":"app-444","clone_path":"$TMP/clones/alice/new-name","aliases":["@alice/old-name"],"accounts":["alice"]},
"w-555":{"owner":"bob","slug":"other","address":"@bob/other","appId":"app-555","clone_path":"$TMP/clones/bob/other","aliases":[],"accounts":["bob"]}}}
JSON
  mkdir -p "$SDLCA_SPAWN_HOME/accounts/bob"
  printf 'sak_bob_token_value\n' > "$SDLCA_SPAWN_HOME/accounts/bob/token"
  cat > "$SDLCA_SPAWN_HOME/accounts/bob/env" << ENV
OWNER=bob
SPAWN_USERNAME=bob_helper
SPAWN_TOKEN_FILE=$SDLCA_SPAWN_HOME/accounts/bob/token
: > "$TMP/bob-env-was-sourced"
ENV
  chmod 600 "$SDLCA_SPAWN_HOME/accounts/bob/token" "$SDLCA_SPAWN_HOME/accounts/bob/env"
}

# gone <pid>...: none of these processes is running (one that has ended but has not been collected yet does not count as running).
gone() {
  local p line
  for p in "$@"; do
    { read -r line < "/proc/$p/stat"; } 2> /dev/null || continue
    line="${line##*) }"
    [ "${line%% *}" = Z ] || return 1
  done
}

# start_foreign_listener: a program that was running before the look begins, with a socket that listens (what a debugging browser or
# a development server of the person would be). It sets FOREIGN_PID and FOREIGN_PORT.
start_foreign_listener() {
  python3 -I -B -c 'import socket, time
s = socket.socket()
s.bind(("127.0.0.1", 0))
s.listen(5)
print(s.getsockname()[1], flush=True)
time.sleep(120)' > "$TMP/foreign.port" &
  FOREIGN_PID=$!
  for _ in $(seq 100); do [ -s "$TMP/foreign.port" ] && break; sleep 0.05; done
  FOREIGN_PORT="$(cat "$TMP/foreign.port")"
  sleep 0.3 # a process start is timed in hundredths of a second: this puts it clearly before the look
}

# fresh_outputs: a look refuses an output name that is taken (it makes a NEW file), so every run starts with the names these tests use free.
fresh_outputs() {
  rm -f "$TMP/shot.png" "$TMP/shot2.png" "$SDLCA_SPAWN_HOME/shots/a.png" "$SDLCA_SPAWN_HOME/shots/shot.png"
  [ -z "${TMPDIR:-}" ] || rm -f "$TMPDIR/shot.png"
}

# placed_cwds: the folders that the client (join and leave) and bun were started in, one line each, from the shims' log.
placed_cwds() { sed -n -e 's/^SPAWN-CWD: //p' -e 's/^BUN-CWD: //p' "$SHIM_LOG"; }

echo "sdlca-look checks its arguments before it joins anything"
look_setup
look() { fresh_outputs; SDLCA_CODE_DIR="$KIT" "$ROOT/bin/sdlca-look" alice "$@"; }
for world in '--render=gpu' '-x' 'alice/game-1' '@alice' '@alice/' '@alice/a/b' '@alice/game 1' '@alice/game;id' '' $'@alice/game\nx'; do
  : > "$SHIM_LOG"
  look "$world" "$TMP/shot.png" 1 > /dev/null 2>&1; rc=$?
  check "world '$(printf '%q' "$world")' is refused" test "$rc" -ne 0
  check "  and the client was never asked to join" bash -c "! grep -q 'client join' '$SHIM_LOG'"
done
for out in "$HOME/.bashrc" /etc/passwd "$ACC/env" "$ACC/token" shot.png ./shot.png tmp/shot.png "$TMP/shot.txt" "$TMP/shot.png.sh" "$TMP/../x.png" '/tmp/../etc/x.png' ''; do
  : > "$SHIM_LOG"
  look @alice/game-1 "$out" 1 > /dev/null 2>&1; rc=$?
  check "output '$out' is refused" test "$rc" -ne 0
  check "  and the client was never asked to join" bash -c "! grep -q 'client join' '$SHIM_LOG'"
done
printf 'precious' > "$TMP/target"; ln -s "$TMP/target" "$TMP/link.png"
: > "$SHIM_LOG"
look @alice/game-1 "$TMP/link.png" 1 > /dev/null 2>&1; check "a link is not followed" test $? -ne 0
check "  and what it points to is untouched" test "$(cat "$TMP/target")" = precious
check "  and the client was never asked to join" bash -c "! grep -q 'client join' '$SHIM_LOG'"
ln -s "$TMP/nowhere" "$TMP/dangling.png"
look @alice/game-1 "$TMP/dangling.png" 1 > /dev/null 2>&1; check "a link to nothing is refused too" test $? -ne 0
check "  and nothing was made at its target" test ! -e "$TMP/nowhere"
printf 'mine' > "$TMP/taken.png"
: > "$SHIM_LOG"
look @alice/game-1 "$TMP/taken.png" 1 > /dev/null 2> "$TMP/stderr.txt"; check "a file that is there already is not replaced: the output must be new" test $? -ne 0
check "  it is untouched" test "$(cat "$TMP/taken.png")" = mine
check "  the message says to give a name that does not exist yet" grep -q 'give a name that does not exist yet' "$TMP/stderr.txt"
check "  and the client was never asked to join" bash -c "! grep -q 'client join' '$SHIM_LOG'"
mkdir "$TMP/dir.png"
look @alice/game-1 "$TMP/dir.png" 1 > /dev/null 2>&1; check "a folder is refused" test $? -ne 0
look @alice/game-1 "$TMP/no-such-folder/x.png" 1 > /dev/null 2>&1; check "a folder that does not exist is refused" test $? -ne 0
for wait in abc -1 1.5 ' 7' 10000; do
  : > "$SHIM_LOG"
  look @alice/game-1 "$TMP/shot.png" "$wait" > /dev/null 2>&1; rc=$?
  check "wait-seconds '$wait' is refused" test "$rc" -ne 0
  check "  and the client was never asked to join" bash -c "! grep -q 'client join' '$SHIM_LOG'"
done
: > "$SHIM_LOG"
: > "$SHIM_LOG"
look @alice/game-1 "$TMP/shot.png" > /dev/null 2>&1; check "with no wait given the screenshot waits 8 seconds" test $? -eq 0
check "  as the screenshot tool is told" grep -Eq "^BUN: .*/shot\.png 8 - - look[0-9]+ - - 0 0\$" "$SHIM_LOG"
for wait in 18446744073709551617 00000000000000000008 99999; do
  : > "$SHIM_LOG"
  look @alice/game-1 "$TMP/shot.png" "$wait" > /dev/null 2>&1; rc=$?
  check "a wait of more digits than a count of seconds needs ($wait) is refused, not read as another number" test "$rc" -ne 0
  check "  and the client was never asked to join" bash -c "! grep -q 'client join' '$SHIM_LOG'"
done
: > "$SHIM_LOG"
look @alice/game-1 "$TMP/shot.png" 3 > "$TMP/stdout.txt" 2> "$TMP/stderr.txt"; check "a good call under /tmp works" test $? -eq 0
check "  the client joined the world with software rendering" grep -q 'client join @alice/game-1 --render cpu' "$SHIM_LOG"
check "  the screenshot tool got the page address, a file in a private folder of the look's own, and the wait" grep -Eq "^BUN: $KIT/lib/shot.mjs http://127.0.0.1:9222 ${TMPDIR:-/tmp}/sdlca-look\.[A-Za-z0-9]+/shot\.png 3 - - look[0-9]+ - - 0 0\$" "$SHIM_LOG"
check "  the picture it made is at the path that was asked for" grep -q 'stand-in picture' "$TMP/shot.png"
check "  and the tool says where it is" test "$(cat "$TMP/stdout.txt")" = "saved $TMP/shot.png"
check "  the client left again" grep -q 'client leave' "$SHIM_LOG"
JOINED_AS="$(sed -n 's/^SPAWN: client join .* --name \(look[0-9]*\) .*/\1/p' "$SHIM_LOG")"
check "  and it left the body it joined, by the same name" bash -c "test -n '$JOINED_AS' && grep -qx 'SPAWN: client leave --name $JOINED_AS' '$SHIM_LOG'"
look @@helper/game-1 "$SDLCA_SPAWN_HOME/shots/a.png" 1 > /dev/null 2>&1; check "a world an agent made, and the kit's own shots folder, work" test $? -eq 0
: > "$SHIM_LOG"
SHIM_JOIN_FAIL=sbk-fake-join-secret look @alice/game-1 "$TMP/shot2.png" 1 > "$TMP/stdout.txt" 2> "$TMP/stderr.txt"; rc=$?
check "a failed join exits with an error" test "$rc" -ne 0
check "  and says how to see the client's own message" grep -q 'by hand to read the client' "$TMP/stderr.txt"
check "  and does not repeat what the client printed (it can hold join credentials)" bash -c "! grep -q 'sbk-fake-join-secret' '$TMP/stdout.txt' '$TMP/stderr.txt'"
check "  and still leaves the world" grep -q 'client leave' "$SHIM_LOG"
check "  the shots folder was made" test -d "$SDLCA_SPAWN_HOME/shots"
teardown

echo "sdlca-look starts the client and the screenshot tool in a private folder of its own, never in the caller's"
look_setup
CLONE="$TMP/clones/alice/game-1" # where an agent works: a world's clone, which other people can push to
printf 'preload = ["./pwn.js"]\n' > "$CLONE/bunfig.toml"
printf 'PLANTED_BY_THE_WORLD=%s\n' "$CLONE/dist" > "$CLONE/.env"
(cd "$CLONE" && spawn client leave --name control && bun /nonexistent/other.mjs)
check "control: a client and a bun that are started in that folder load both files, as the real ones do, so the checks below can fail" test "$(wc -l < "$SHIM_OUT/loaded-from-cwd")" -eq 4
# look_from_clone <NAME=value>...: a look that is started from the clone, with those settings for the stand-ins. The status is in $rc.
look_from_clone() {
  rm -f "$SHIM_OUT/loaded-from-cwd"; : > "$SHIM_LOG"; fresh_outputs
  (cd "$CLONE" && env "$@" SDLCA_CODE_DIR="$KIT" "$ROOT/bin/sdlca-look" alice @alice/game-1 "$TMP/shot.png" 1 > /dev/null 2>&1); rc=$?
}
# in_a_folder_of_its_own: everything the look started (the join, the screenshot tool, the leave) started in one folder, and the look made it.
in_a_folder_of_its_own() {
  local folders
  folders="$(placed_cwds | sort -u)"
  [ "$(printf '%s\n' "$folders" | wc -l)" -eq 1 ] && case "$folders" in "${TMPDIR:-/tmp}"/sdlca-look.*) true ;; *) false ;; esac
}
look_from_clone SHIM_NONE=1
check "a look that is started from that folder works" test "$rc" -eq 0
check "  nothing loaded the bunfig.toml or the .env of the caller's folder" test ! -e "$SHIM_OUT/loaded-from-cwd"
check "  the join, the screenshot tool and the leave all started in one folder, and the look made it" in_a_folder_of_its_own
check "  and there were three of them" test "$(placed_cwds | wc -l)" -eq 3
for scenario in "SHIM_JOIN_FAIL=x" "SHIM_JOIN_NO_PAGE=1" "SHIM_BUN_FAIL=1" "SHIM_JOIN_HANG=20 SDLCA_LOOK_TIMEOUT=2" "SHIM_BUN_HANG=20 SDLCA_LOOK_TIMEOUT=3"; do
  # shellcheck disable=SC2086  # a few NAME=value words
  look_from_clone $scenario
  check "a look that ends badly [$scenario]: it fails" test "$rc" -ne 0
  check "  nothing loaded a file of the caller's folder" test ! -e "$SHIM_OUT/loaded-from-cwd"
  check "  and what it started, the leave included, started in a folder of its own" in_a_folder_of_its_own
done
teardown

echo "sdlca-look places the picture as a new file, and never writes through a link that appears while it runs"
look_setup
export TMPDIR="$TMP/tmpdir"; mkdir -p "$TMPDIR"
look() { fresh_outputs; SDLCA_CODE_DIR="$KIT" "$ROOT/bin/sdlca-look" alice "$@"; }
printf 'PRECIOUS' > "$TMP/victim.txt"
ln -s "$TMP/victim.txt" "$TMP/control.png"
bun "$ROOT/lib/shot.mjs" http://127.0.0.1:9222 "$TMP/control.png" 1
check "control: a screenshot tool that writes straight to the path it is given (what this tool used to do) writes through a link that is there" grep -q 'stand-in picture' "$TMP/victim.txt"
printf 'PRECIOUS' > "$TMP/victim.txt"
: > "$SHIM_LOG"
SHIM_PLANT_LINK="$TMP/pic.png=$TMP/victim.txt" look @alice/game-1 "$TMP/pic.png" 1 > "$TMP/stdout.txt" 2> "$TMP/stderr.txt"; rc=$?
check "a link that appears at the output while the look runs is not written through: the look fails" test "$rc" -ne 0
check "  what the link points to is untouched" test "$(cat "$TMP/victim.txt")" = PRECIOUS
check "  the message says that the picture could not be saved there" grep -q 'could not save the picture' "$TMP/stderr.txt"
check "  the tool does not claim that it saved one" bash -c "! grep -q saved '$TMP/stdout.txt'"
check "  the client left" grep -q 'client leave' "$SHIM_LOG"
check "  and no working folder was left behind" test -z "$(find "$TMPDIR" -maxdepth 1 -name 'sdlca-look.*')"
SHIM_PLANT_FILE="$TMP/pic2.png=somebody else's file" look @alice/game-1 "$TMP/pic2.png" 1 > /dev/null 2> "$TMP/stderr.txt"; rc=$?
check "a file that appears there is not replaced either" test "$rc" -ne 0
check "  it is untouched" test "$(cat "$TMP/pic2.png")" = "somebody else's file"
mkdir "$TMP/place" "$TMP/elsewhere"
SHIM_PLANT_LINK="$TMP/place=$TMP/elsewhere" look @alice/game-1 "$TMP/place/pic3.png" 1 > /dev/null 2> "$TMP/stderr.txt"; rc=$?
check "a folder that is replaced by a link while the look runs is not followed" test "$rc" -ne 0
check "  and nothing was written where the link points" test -z "$(ls -A "$TMP/elsewhere")"
SHIM_BUN_NO_FILE=1 look @alice/game-1 "$TMP/nofile.png" 1 > /dev/null 2> "$TMP/stderr.txt"; rc=$?
check "a screenshot tool that succeeds and makes no picture is an error" test "$rc" -ne 0
check "  that says so" grep -q 'made no picture' "$TMP/stderr.txt"
check "  and nothing is at the output" test ! -e "$TMP/nofile.png"
look @alice/game-1 "$TMP/ok.png" 1 > "$TMP/stdout.txt" 2> /dev/null; rc=$?
check "control: without any of that the same look works" test "$rc" -eq 0
check "  and says where the picture is" test "$(cat "$TMP/stdout.txt")" = "saved $TMP/ok.png"
check "  the picture is private to the user (mode 600)" test "$(stat -c %a "$TMP/ok.png")" = 600
unset TMPDIR
teardown

echo "sdlca-look stops what the join started also when the join stays alive after its page line, and when the browser ignores SIGTERM"
look_setup
look() { fresh_outputs; SDLCA_CODE_DIR="$KIT" "$ROOT/bin/sdlca-look" alice "$@"; }
still_running() { ! gone "$@"; }
: > "$SHIM_LOG"
SHIM_JOIN_BROWSER=1 SHIM_JOIN_LINGER=30 SDLCA_LOOK_TIMEOUT=3 look @alice/game-1 "$TMP/shot.png" 1 > /dev/null 2> "$TMP/stderr.txt"; rc=$?
read -r main helper _ < "$SHIM_OUT/browser.pids"
check "a join that has shown its page line and stays alive is stopped at the time limit" test "$rc" -ne 0
check "  with the message about the time limit" grep -q 'did not finish within the time limit of 3 seconds' "$TMP/stderr.txt"
check "  and the browser it started is gone, with its helper (its page address was written down when the line came)" gone "$main" "$helper"
check "  and nothing warns that a browser is still running" bash -c "! grep -q 'still running' '$TMP/stderr.txt'"
SHIM_JOIN_BROWSER=1 SHIM_BROWSER_IGNORE_TERM=1 spawn client join x > /dev/null 2>&1
read -r main helper _ < "$SHIM_OUT/browser.pids"
kill -s TERM "$main" "$helper"; sleep 0.5
check "control: the stand-in browser ignores SIGTERM" still_running "$main" "$helper"
kill -s KILL "$main" "$helper"
: > "$SHIM_LOG"
SHIM_JOIN_BROWSER=1 SHIM_BROWSER_IGNORE_TERM=1 look @alice/game-1 "$TMP/shot.png" 1 > /dev/null 2> "$TMP/stderr.txt"; rc=$?
read -r main helper _ < "$SHIM_OUT/browser.pids"
check "a browser that ignores SIGTERM: the look works" test "$rc" -eq 0
check "  and the browser is gone all the same, with its helper (it is killed after it was asked)" gone "$main" "$helper"
check "  and nothing warns" test ! -s "$TMP/stderr.txt"
teardown

echo "sdlca-look joins only a world this account serves"
look_setup
look() { fresh_outputs; SDLCA_CODE_DIR="$KIT" "$ROOT/bin/sdlca-look" alice "$@"; }
for world in @bob/other @alice/never-heard-of @alice/game @alice/game-10 @alice/game-1. @Alice/game-1 @@alice/game-1 @alice/Game-1 @@helper/game; do
  : > "$SHIM_LOG"
  look "$world" "$TMP/shot.png" 1 > "$TMP/stdout.txt" 2> "$TMP/stderr.txt"; rc=$?
  check "'$world' is refused" test "$rc" -ne 0
  check "  and the client was never asked to join" bash -c "! grep -q 'client join' '$SHIM_LOG'"
  check "  and the message says what to run first" grep -q "sdlca-worlds --apply --only $world" "$TMP/stderr.txt"
done
: > "$SHIM_LOG"
fresh_outputs; SDLCA_CODE_DIR="$KIT" "$ROOT/bin/sdlca-look" bob @bob/other "$TMP/shot.png" 1 > /dev/null 2>&1; check "the account that does serve @bob/other can look at it" test $? -eq 0
check "  and joined as that account" grep -q "SPAWN-JOIN-AS: $SDLCA_SPAWN_HOME/accounts/bob/token" "$SHIM_LOG"
: > "$SHIM_LOG"
look @alice/old-name "$TMP/shot.png" 1 > "$TMP/stdout.txt" 2> "$TMP/stderr.txt"; rc=$?
check "an old address of a renamed world works" test "$rc" -eq 0
check "  and the world is joined under its current address, never the old one" grep -q 'client join @alice/new-name --render cpu' "$SHIM_LOG"
check "  and nothing joined the old name" bash -c "! grep -q 'old-name' '$SHIM_LOG'"
check "  and the message says so" grep -q '@alice/old-name is an old address; joining it as @alice/new-name' "$TMP/stderr.txt"
: > "$SHIM_LOG"
look @alice/game-1 "$TMP/shot.png" 1 > /dev/null 2>&1; check "an entry with no list of accounts (an older one) is served to the owner's account" test $? -eq 0
cat > "$SDLCA_SPAWN_HOME/worlds.json" << JSON
{"worlds":{"w-666":{"owner":"alice","slug":"odd","address":"not an address","appId":"app-666","aliases":["@alice/odd"],"accounts":["alice"]}}}
JSON
: > "$SHIM_LOG"
look @alice/odd "$TMP/shot.png" 1 > /dev/null 2> "$TMP/stderr.txt"; rc=$?
check "an entry whose address is not an address is not joined" test "$rc" -ne 0
check "  and the client was never asked to join" bash -c "! grep -q 'client join' '$SHIM_LOG'"
check "  and the message says to fix the entry" grep -q 'does not look like @owner/world' "$TMP/stderr.txt"
for registry in 'not json at all' '[]' '{"worlds":[]}' '{"worlds":{"w":"x"}}' ''; do
  printf '%s' "$registry" > "$SDLCA_SPAWN_HOME/worlds.json"
  : > "$SHIM_LOG"
  look @alice/game-1 "$TMP/shot.png" 1 > /dev/null 2>&1; rc=$?
  check "a registry that holds '$registry' serves nothing" test "$rc" -ne 0
  check "  and the client was never asked to join" bash -c "! grep -q 'client join' '$SHIM_LOG'"
done
rm -f "$SDLCA_SPAWN_HOME/worlds.json"
: > "$SHIM_LOG"
look @alice/game-1 "$TMP/shot.png" 1 > /dev/null 2>&1; rc=$?
check "no registry at all serves nothing" test "$rc" -ne 0
check "  and the client was never asked to join" bash -c "! grep -q 'client join' '$SHIM_LOG'"
# A lookup that cannot answer (route.py is missing, crashes, or says "usage error") is a refusal, never "served". The kit folder here has a
# route.py that exits with the status under test, and one that says yes as the control.
mkdir -p "$TMP/kit3/lib" "$TMP/kit3/node_modules/playwright-core"
ln -s "$ROOT/bin" "$TMP/kit3/bin"
: > "$TMP/kit3/lib/shot.mjs"
look3() { fresh_outputs; SDLCA_CODE_DIR="$TMP/kit3" "$ROOT/bin/sdlca-look" alice @bob/other "$TMP/shot.png" 1; }
for status in 2 3 127; do
  printf 'import sys\nsys.exit(%s)\n' "$status" > "$TMP/kit3/lib/route.py"
  : > "$SHIM_LOG"
  look3 > /dev/null 2> "$TMP/stderr.txt"; rc=$?
  check "a lookup that fails with status $status is a refusal" test "$rc" -ne 0
  check "  that says that it could not look the world up" grep -q 'could not look @bob/other up' "$TMP/stderr.txt"
  check "  and the client was never asked to join" bash -c "! grep -q 'client join' '$SHIM_LOG'"
done
rm -f "$TMP/kit3/lib/route.py"
: > "$SHIM_LOG"
look3 > /dev/null 2> "$TMP/stderr.txt"; rc=$?
check "no route.py at all is a refusal too" test "$rc" -ne 0
check "  and the client was never asked to join" bash -c "! grep -q 'client join' '$SHIM_LOG'"
printf 'import sys\nprint("@bob/other")\n' > "$TMP/kit3/lib/route.py"
: > "$SHIM_LOG"
look3 > /dev/null 2>&1; rc=$?
check "control: the same kit folder with a route.py that says yes lets the look through" test "$rc" -eq 0
check "  and the client joined" grep -q 'client join @bob/other' "$SHIM_LOG"
teardown

echo "sdlca-look inside an agent turn names only the turn's own account"
look_setup
turn_look() { fresh_outputs; SDLCA_TURN_ACCOUNT=alice SDLCA_CODE_DIR="$KIT" "$ROOT/bin/sdlca-look" "$@"; }
rm -f "$TMP/bob-env-was-sourced"
: > "$SHIM_LOG"
turn_look bob @bob/other "$TMP/shot.png" 1 > "$TMP/stdout.txt" 2> "$TMP/stderr.txt"; rc=$?
check "naming another account is refused" test "$rc" -ne 0
check "  and the message names the turn's own account" grep -q "only the turn's own account (alice) may be named" "$TMP/stderr.txt"
check "  and the client was never asked to join" bash -c "! grep -q 'client join' '$SHIM_LOG'"
check "  and the other account's env file was not even read" test ! -e "$TMP/bob-env-was-sourced"
# An account that exists and whose name starts with the turn's own (the group/name layout): a guard that compared only a prefix would let it through.
mkdir -p "$SDLCA_SPAWN_HOME/accounts/alice/team"
printf 'sak_team_token_value\n' > "$SDLCA_SPAWN_HOME/accounts/alice/team/token"
printf 'OWNER=alice\nSPAWN_USERNAME=alice_team\nSPAWN_TOKEN_FILE=%s\n' "$SDLCA_SPAWN_HOME/accounts/alice/team/token" > "$SDLCA_SPAWN_HOME/accounts/alice/team/env"
chmod 600 "$SDLCA_SPAWN_HOME/accounts/alice/team/token" "$SDLCA_SPAWN_HOME/accounts/alice/team/env"
: > "$SHIM_LOG"
turn_look alice/team @alice/game-1 "$TMP/shot.png" 1 > /dev/null 2> "$TMP/stderr.txt"; rc=$?
check "an existing account whose name only starts with the turn's account (alice/team) is refused" test "$rc" -ne 0
check "  with the message that names the turn's own account" grep -q "only the turn's own account (alice) may be named" "$TMP/stderr.txt"
check "  and the client was never asked to join" bash -c "! grep -q 'client join' '$SHIM_LOG'"
fresh_outputs; SDLCA_CODE_DIR="$KIT" "$ROOT/bin/sdlca-look" alice/team @alice/game-1 "$TMP/shot.png" 1 > /dev/null 2>&1; rc=$?
check "control: with no turn that account can look, so the refusal above is the guard's" test "$rc" -eq 0
check "  and it joined as that account" grep -q "SPAWN-JOIN-AS: $SDLCA_SPAWN_HOME/accounts/alice/team/token" "$SHIM_LOG"
for other in '' alice/x ALICE 'alice ' ../accounts/alice; do
  turn_look "$other" @alice/game-1 "$TMP/shot.png" 1 > /dev/null 2>&1; rc=$?
  check "the account '$other' is not the turn's account, so it is refused" test "$rc" -ne 0
done
: > "$SHIM_LOG"
turn_look alice @alice/game-1 "$TMP/shot.png" 1 > /dev/null 2>&1; check "the turn's own account can look" test $? -eq 0
check "  and joined as that account" grep -q "SPAWN-JOIN-AS: $SDLCA_SPAWN_HOME/accounts/alice/token" "$SHIM_LOG"
: > "$SHIM_LOG"
fresh_outputs; SDLCA_CODE_DIR="$KIT" "$ROOT/bin/sdlca-look" bob @bob/other "$TMP/shot.png" 1 > /dev/null 2>&1; check "control: with no turn (a person's own shell) any account may be named" test $? -eq 0
check "  and joined as that account" grep -q "SPAWN-JOIN-AS: $SDLCA_SPAWN_HOME/accounts/bob/token" "$SHIM_LOG"
: > "$SHIM_LOG"
turn_look_unset() { fresh_outputs; env -u SDLCA_TURN_ACCOUNT SDLCA_CODE_DIR="$KIT" "$ROOT/bin/sdlca-look" "$@"; }
turn_look_unset bob @bob/other "$TMP/shot.png" 1 > /dev/null 2>&1; check "control: a command that unsets the variable is not stopped by it (the check keeps the allowed tool from being the way round; it is not a sandbox, and the agent tool's own rules must refuse such a command)" test $? -eq 0
: > "$SHIM_LOG"
fresh_outputs; SDLCA_TURN_ACCOUNT=alice env SDLCA_TURN_ACCOUNT=bob SDLCA_CODE_DIR="$KIT" "$ROOT/bin/sdlca-look" bob @bob/other "$TMP/shot.png" 1 > /dev/null 2>&1; check "control: nor is one that sets it to another account" test $? -eq 0
: > "$SHIM_LOG"
turn_look --check bob > "$TMP/stdout.txt" 2> "$TMP/stderr.txt"; rc=$?
check "--check of another account is refused too" test "$rc" -ne 0
check "  with the same message" grep -q "only the turn's own account (alice) may be named" "$TMP/stderr.txt"
turn_look --check > "$TMP/stdout.txt" 2> /dev/null
check "--check with no account looks at the turn's own" grep -q 'the account alice loads' "$TMP/stdout.txt"
teardown

echo "sdlca-look waits for a real picture: the software renderer draws nothing until the world has loaded"
look_setup
look() { fresh_outputs; SDLCA_CODE_DIR="$KIT" "$ROOT/bin/sdlca-look" alice "$@"; }
export SDLCA_LOOK_POLL=1 SDLCA_LOOK_SETTLE=1
fresh_calls() { rm -f "$SHIM_OUT/bun.calls"; : > "$SHIM_LOG"; }
calls() { cat "$SHIM_OUT/bun.calls" 2> /dev/null || echo 0; }
size_of() { wc -c < "$1" | tr -d ' '; }
fresh_calls
look @alice/game-1 "$TMP/w1.png" 1 > "$TMP/stdout.txt" 2> "$TMP/stderr.txt"; rc=$?
check "a real picture at the first try is kept as it is, after one screenshot" bash -c "test '$rc' -eq 0 && test \"\$(cat '$SHIM_OUT/bun.calls')\" = 1"
check "  and nothing was said about waiting" bash -c "! grep -q 'no real picture yet' '$TMP/stderr.txt'"
fresh_calls
SHIM_BUN_SIZES="4354 4354 40000 50000" look @alice/game-1 "$TMP/w2.png" 1 > "$TMP/stdout.txt" 2> "$TMP/stderr.txt"; rc=$?
check "blank pictures are retried: the look succeeds when the world has loaded" test "$rc" -eq 0
check "  it took four pictures (two blank, the first real one, and one more after the scene had time to fill in)" test "$(calls)" -eq 4
check "  the picture that was kept is the last one" test "$(size_of "$TMP/w2.png")" -gt 50000
check "  it says once that it is waiting for the world" test "$(grep -c 'no real picture yet' "$TMP/stderr.txt")" -eq 1
check "  and it says where the picture is" test "$(cat "$TMP/stdout.txt")" = "saved $TMP/w2.png"
check "  the client left" grep -q 'client leave' "$SHIM_LOG"
fresh_calls
SHIM_BUN_SIZES="4354 40000" SHIM_BUN_FAIL_FROM=3 look @alice/game-1 "$TMP/w3.png" 1 > "$TMP/stdout.txt" 2> "$TMP/stderr.txt"; rc=$?
check "when the extra picture after the scene has settled fails, the first real picture is kept" test "$rc" -eq 0
check "  it was the picture before the failure (40000 bytes, not the 4 KB blank one)" bash -c "test \"\$(wc -c < '$TMP/w3.png' | tr -d ' ')\" -gt 40000 && test \"\$(wc -c < '$TMP/w3.png' | tr -d ' ')\" -lt 41000"
fresh_calls
SHIM_BUN_SIZES="4354" SDLCA_LOOK_TIMEOUT=5 look @alice/game-1 "$TMP/w4.png" 1 > "$TMP/stdout.txt" 2> "$TMP/stderr.txt"; rc=$?
check "a world that never draws: the look fails at the time limit" test "$rc" -ne 0
check "  with a message that says every picture was blank" grep -q 'every picture was blank when the time limit of 5 seconds' "$TMP/stderr.txt"
check "  and what to do about it" grep -q 'larger SDLCA_LOOK_TIMEOUT' "$TMP/stderr.txt"
check "  nothing is at the output" test ! -e "$TMP/w4.png"
check "  it tried more than once" test "$(calls)" -ge 2
check "  and the client left" grep -q 'client leave' "$SHIM_LOG"
fresh_calls
SHIM_BUN_BUSY=2 SHIM_BUN_SIZES="30000 45000" look @alice/game-1 "$TMP/w9.png" 1 > "$TMP/stdout.txt" 2> "$TMP/stderr.txt"; rc=$?
check "a page that is too busy to answer while the world loads is asked again, not given up on" test "$rc" -eq 0
check "  two busy answers, the first real picture, and one more after the scene settled: four calls" test "$(calls)" -eq 4
check "  the picture that was kept is the last one" test "$(size_of "$TMP/w9.png")" -gt 45000
check "  and no stack trace or crash is shown" bash -c "! grep -q -i -E 'TimeoutError|stack|at /' '$TMP/stderr.txt'"
fresh_calls
SHIM_BUN_BUSY=1000 SDLCA_LOOK_TIMEOUT=5 look @alice/game-1 "$TMP/w10.png" 1 > "$TMP/stdout.txt" 2> "$TMP/stderr.txt"; rc=$?
check "a page that never answers: the look fails at the time limit" test "$rc" -ne 0
check "  with a message that says the page was too busy drawing" grep -q 'the page was too busy drawing to answer' "$TMP/stderr.txt"
check "  nothing is at the output, and the client left" bash -c "test ! -e '$TMP/w10.png' && grep -q 'client leave' '$SHIM_LOG'"
fresh_calls
SHIM_BUN_SIZES="4354 4354 30000" SDLCA_LOOK_SETTLE=0 look @alice/game-1 "$TMP/w5.png" 1 > /dev/null 2> "$TMP/stderr.txt"; rc=$?
check "SDLCA_LOOK_SETTLE=0 is allowed: the real picture is followed at once by one more" bash -c "test '$rc' -eq 0 && test \"\$(cat '$SHIM_OUT/bun.calls')\" = 4"
for bad in 0 301 abc -1 1.5; do
  fresh_calls
  SDLCA_LOOK_POLL="$bad" look @alice/game-1 "$TMP/w6.png" 1 > /dev/null 2> "$TMP/stderr.txt"; rc=$?
  check "SDLCA_LOOK_POLL='$bad' is refused" test "$rc" -ne 0
  check "  before anything joins" bash -c "! grep -q 'client join' '$SHIM_LOG'"
  check "  with a message that says what is allowed" grep -q 'SDLCA_LOOK_POLL must be a whole number of seconds from 1 to 300' "$TMP/stderr.txt"
done
for bad in 301 abc -1 1.5; do
  fresh_calls
  SDLCA_LOOK_SETTLE="$bad" look @alice/game-1 "$TMP/w7.png" 1 > /dev/null 2> "$TMP/stderr.txt"; rc=$?
  check "SDLCA_LOOK_SETTLE='$bad' is refused" test "$rc" -ne 0
  check "  before anything joins" bash -c "! grep -q 'client join' '$SHIM_LOG'"
  check "  with a message that says what is allowed" grep -q 'SDLCA_LOOK_SETTLE must be a whole number of seconds from 0 to 300' "$TMP/stderr.txt"
done
fresh_calls
SPAWN_TOKEN=sak_stray_personal_token look @alice/game-1 "$TMP/w8.png" 1 > /dev/null 2>&1; rc=$?
check "a SPAWN_TOKEN left in the caller's shell does not reach the client (it would read that before the account's token file)" bash -c "test '$rc' -eq 0 && grep -q '^SPAWN-TOKEN-ENV: unset\$' '$SHIM_LOG' && ! grep -q '^SPAWN-TOKEN-ENV: set\$' '$SHIM_LOG'"
unset SDLCA_LOOK_POLL SDLCA_LOOK_SETTLE
teardown

echo "sdlca-look --check reports what is missing, and joins nothing"
look_setup
BASH_BIN="$(command -v bash)"
# make_path <tool>...: a PATH that holds only what the tool needs (dirname, readlink and find) and the programs you name. spawn and
# bun are the shims.
make_path() {
  rm -rf "$TMP/p"; mkdir -p "$TMP/p"
  local t
  for t in dirname readlink find bash "$@"; do
    if [ -x "$ROOT/tests/shims/$t" ]; then ln -s "$ROOT/tests/shims/$t" "$TMP/p/$t"; else ln -s "$(command -v "$t")" "$TMP/p/$t"; fi
  done
}
# check_look <args>...: run the report with that PATH and the kit folder; the output goes to stdout.txt and the status is in $rc.
check_look() { PATH="$TMP/p" SDLCA_CODE_DIR="$KIT" "$BASH_BIN" "$ROOT/bin/sdlca-look" --check "$@" > "$TMP/stdout.txt" 2> "$TMP/stderr.txt"; rc=$?; }
mkdir -p "$SDLCA_SPAWN_HOME/shots"
make_path python3 timeout spawn bun
: > "$SHIM_LOG"
PATH="$TMP/p" spawn client leave --name control > /dev/null 2>&1
check "control: under that PATH the stand-in client runs and logs its call, so an empty log below means that nothing was started" grep -q 'SPAWN: client leave --name control' "$SHIM_LOG"
PATH="$TMP/p" bun control.mjs > /dev/null 2>&1
check "control: and so does the stand-in bun" grep -q 'BUN: control.mjs' "$SHIM_LOG"
: > "$SHIM_LOG"
check_look alice
check "with everything in place the report says so and exits 0" test "$rc" -eq 0
check "  every line is ok" bash -c "! grep -q 'MISSING' '$TMP/stdout.txt' && grep -c '^  ok ' '$TMP/stdout.txt' | grep -qx 10"
check "  it says plainly that it cannot see the client's own browser, and what to do if a look fails at the join" bash -c "grep -q '^  note     the browser: the Spawn client starts its own' '$TMP/stdout.txt' && grep -q 'spawn client join <world> --render cpu' '$TMP/stdout.txt'"
check "  and it names none of the client's private details (Spawn publishes none)" bash -c "! grep -q -E 'install-browser|SPAWN_CLIENT|spawnco-client|Chromium build' '$TMP/stdout.txt'"
check "  it ends with a plain sentence" grep -q 'everything a look needs is in place' "$TMP/stdout.txt"
check "  it ran no program of the client and no bun (nothing was joined)" test ! -s "$SHIM_LOG"
check_look
check "with no account the account line is skipped, and the rest is still checked" bash -c "test '$rc' -eq 0 && grep -q 'skipped  the account' '$TMP/stdout.txt'"
check_look alice extra > /dev/null; check "more than one account is a usage error" test "$rc" -ne 0
check "  and nothing is reported" bash -c "! grep -q 'what a look needs' '$TMP/stdout.txt'"
"$ROOT/bin/sdlca-look" --help > "$TMP/stdout.txt" 2>&1; check "--help prints the usage and the options" bash -c "grep -q 'sdlca-look --check \[account\]' '$TMP/stdout.txt' && grep -q 'SDLCA_LOOK_TIMEOUT' '$TMP/stdout.txt'"
check "--help shows the --check usage line right under the first usage line" bash -c "sed -n 3p '$TMP/stdout.txt' | grep -q -- 'sdlca-look --check \[account\]'"
# one thing missing at a time: it is reported with its fix, the status is 1, and the rest is still checked
missing() { # missing <description> <text of the MISSING line> <text of the fix>
  check "$1: exit 1" test "$rc" -eq 1
  check "  it says what is missing" grep -q "MISSING  $2" "$TMP/stdout.txt"
  check "  and what to do" grep -q -- "-> .*$3" "$TMP/stdout.txt"
  check "  and ends by saying so" grep -q 'something is missing' "$TMP/stdout.txt"
  check "  and nothing was run" test ! -s "$SHIM_LOG"
}
make_path python3 timeout bun; check_look alice; missing "no spawn client" 'the spawn client' 'bun add -g @spawnco/client'
make_path python3 timeout spawn; check_look alice; missing "no bun" 'bun' 'https://bun.sh'
make_path timeout spawn bun; check_look alice; missing "no python3" 'python3' 'install Python 3'
make_path python3 spawn bun; check_look alice; missing "no timeout" 'timeout' 'install GNU coreutils'
make_path python3 timeout spawn bun
mkdir -p "$TMP/kit2"; ln -s "$ROOT/bin" "$TMP/kit2/bin"; ln -s "$ROOT/lib" "$TMP/kit2/lib"
PATH="$TMP/p" SDLCA_CODE_DIR="$TMP/kit2" "$BASH_BIN" "$ROOT/bin/sdlca-look" --check alice > "$TMP/stdout.txt" 2>&1; rc=$?
missing "no playwright-core in the kit's folder" 'playwright-core in' 'bun install'
PLAYWRIGHT_BROWSERS_PATH="$TMP/nowhere" check_look alice
check "the report does not look for a browser: a browser setting changes nothing, and no browser folder is needed" test "$rc" -eq 0
if [ "$(id -u)" -ne 0 ]; then
  chmod 500 "$SDLCA_SPAWN_HOME/shots"
  check_look alice; missing "a shots folder that cannot be written" 'the shots folder .* is not writable' 'chmod u+w'
  chmod 700 "$SDLCA_SPAWN_HOME/shots"
fi
rmdir "$SDLCA_SPAWN_HOME/shots"; : > "$SDLCA_SPAWN_HOME/shots"
check_look alice; missing "a shots path that is a file" 'the shots folder .* is not a folder' 'mkdir -p'
rm -f "$SDLCA_SPAWN_HOME/shots"
check_look alice
check "no shots folder yet is fine: a look makes it" bash -c "test '$rc' -eq 0 && grep -q 'does not exist yet' '$TMP/stdout.txt'"
check_look nobody; missing "an account that does not exist" 'the account nobody' 'unknown account'
check_look 'Bad Name'; missing "an account name that is not a name" 'the account Bad Name' 'invalid account name'
chmod 666 "$ACC/env"; check_look alice; missing "an env file that others can write" 'the account alice' 'writable by group or others'
chmod 600 "$ACC/env"
for bad in 0 3601 abc -5 1.5 1e2; do
  SDLCA_LOOK_TIMEOUT="$bad" check_look alice
  missing "SDLCA_LOOK_TIMEOUT=$bad" 'a usable time limit' 'whole number of seconds from 1 to 3600'
done
printf 'SDLCA_LOOK_TIMEOUT=0\n' >> "$ACC/env"
check_look alice; missing "a bad SDLCA_LOOK_TIMEOUT in the account's env file" 'a usable time limit' 'whole number of seconds'
sed -i '/^SDLCA_LOOK_TIMEOUT=0$/d' "$ACC/env"
for bad in 0 301 abc -1 1.5; do
  SDLCA_LOOK_POLL="$bad" check_look alice
  missing "SDLCA_LOOK_POLL=$bad" 'usable waits between pictures' 'SDLCA_LOOK_POLL to a whole number of seconds from 1 to 300'
done
for bad in 301 abc -1 1.5; do
  SDLCA_LOOK_SETTLE="$bad" check_look alice
  missing "SDLCA_LOOK_SETTLE=$bad" 'usable waits between pictures' 'SDLCA_LOOK_SETTLE from 0 to 300'
done
SDLCA_LOOK_SETTLE=0 check_look alice
check "SDLCA_LOOK_SETTLE=0 is allowed (no waiting for the scene to fill in)" test "$rc" -eq 0
teardown

echo "sdlca-look gives the join and the screenshot a time limit, and leaves however it ends"
look_setup
look() { fresh_outputs; SDLCA_CODE_DIR="$KIT" "$ROOT/bin/sdlca-look" alice "$@"; }
export TMPDIR="$TMP/tmpdir"; mkdir -p "$TMPDIR" # so that a working folder left behind would be seen
for bad in 0 00 3601 99999 abc -5 1.5 '7 ' 1e2; do
  : > "$SHIM_LOG"
  SDLCA_LOOK_TIMEOUT="$bad" look @alice/game-1 "$SDLCA_SPAWN_HOME/shots/shot.png" 1 > /dev/null 2> "$TMP/stderr.txt"; rc=$?
  check "SDLCA_LOOK_TIMEOUT='$bad' is refused" test "$rc" -ne 0
  check "  and the client was never asked to join" bash -c "! grep -q 'client join' '$SHIM_LOG'"
  check "  and the message says what is allowed" grep -q 'whole number of seconds from 1 to 3600' "$TMP/stderr.txt"
done
: > "$SHIM_LOG"
look @alice/game-1 "$SDLCA_SPAWN_HOME/shots/shot.png" 240 > /dev/null 2> "$TMP/stderr.txt"; rc=$?
check "a wait as long as the limit is refused (the join and the screenshot share it)" test "$rc" -ne 0
check "  with a message that says so" grep -q 'must be less than the time limit of 240 seconds' "$TMP/stderr.txt"
check "  and the client was never asked to join" bash -c "! grep -q 'client join' '$SHIM_LOG'"
SDLCA_LOOK_TIMEOUT=10 look @alice/game-1 "$SDLCA_SPAWN_HOME/shots/shot.png" 10 > /dev/null 2>&1; check "the same with a limit of 10 and a wait of 10" test $? -ne 0
: > "$SHIM_LOG"
look @alice/game-1 "$SDLCA_SPAWN_HOME/shots/shot.png" 239 > /dev/null 2>&1; check "a wait one second under the limit is fine" test $? -eq 0
check "  and the body is told to end by itself 30 seconds after the limit (--ttl 270)" grep -q 'client join @alice/game-1 --render cpu --name look[0-9]* --ttl 270$' "$SHIM_LOG"
: > "$SHIM_LOG"
SDLCA_LOOK_TIMEOUT=45 look @alice/game-1 "$SDLCA_SPAWN_HOME/shots/shot.png" 009 > /dev/null 2>&1; check "a wait written with a leading zero is a decimal number (009 is 9)" test $? -eq 0
check "  and the limit moves --ttl (45 + 30)" grep -q -- '--ttl 75$' "$SHIM_LOG"
printf 'SDLCA_LOOK_TIMEOUT=2\n' >> "$ACC/env"
: > "$SHIM_LOG"; rm -f "$SHIM_OUT/bun.pid"
start=$SECONDS
SHIM_JOIN_HANG=30 look @alice/game-1 "$SDLCA_SPAWN_HOME/shots/shot.png" 1 > /dev/null 2> "$TMP/stderr.txt"; rc=$?
elapsed=$((SECONDS - start))
check "a join that hangs is stopped at the limit set in the account's env file" test "$rc" -ne 0
check "  well before the hang ends (it took $elapsed seconds; the limit was 2)" test "$elapsed" -le 10
check "  the message says it was the time limit" grep -q 'did not finish within the time limit of 2 seconds (SDLCA_LOOK_TIMEOUT)' "$TMP/stderr.txt"
check "  the client left anyway" grep -q 'client leave' "$SHIM_LOG"
check "  no screenshot was tried" test ! -e "$SHIM_OUT/bun.pid"
check "  and no working folder is left behind" test -z "$(find "$TMPDIR" -maxdepth 1 -name 'sdlca-look.*')"
sed -i '/^SDLCA_LOOK_TIMEOUT=/d' "$ACC/env" # the account's env file is read after the caller's environment, so it would win
: > "$SHIM_LOG"
start=$SECONDS
SDLCA_LOOK_TIMEOUT=8 SHIM_JOIN_DELAY=5 SHIM_BUN_HANG=60 look @alice/game-1 "$SDLCA_SPAWN_HOME/shots/shot.png" 1 > /dev/null 2> "$TMP/stderr.txt"; rc=$?
elapsed=$((SECONDS - start))
check "a join that takes 5 of the 8 seconds leaves 3 for the screenshot: the two share one limit" test "$rc" -ne 0
check "  and the whole run ended at the limit (it took $elapsed seconds; with a screenshot that got the whole limit again it would take 13)" bash -c "test '$elapsed' -ge 7 && test '$elapsed' -le 11"
check "  and the message says it was the screenshot" grep -q 'screenshot did not finish within the time limit of 8 seconds' "$TMP/stderr.txt"
: > "$SHIM_LOG"; rm -f "$SHIM_OUT/bun.pid"
start=$SECONDS
SHIM_JOIN_BROWSER=1 SHIM_BUN_HANG=30 SDLCA_LOOK_TIMEOUT=3 look @alice/game-1 "$SDLCA_SPAWN_HOME/shots/shot.png" 1 > /dev/null 2> "$TMP/stderr.txt"; rc=$?
elapsed=$((SECONDS - start))
check "a screenshot that hangs is stopped at the limit" test "$rc" -ne 0
check "  well before the hang ends (it took $elapsed seconds; the limit was 3)" test "$elapsed" -le 14
check "  the message says it was the time limit" grep -q 'screenshot did not finish within the time limit of 3 seconds' "$TMP/stderr.txt"
check "  the screenshot process is gone" gone "$(cat "$SHIM_OUT/bun.pid")"
check "  the client left" grep -q 'client leave' "$SHIM_LOG"
read -r main helper _ < "$SHIM_OUT/browser.pids"
check "  and the browser the join started is gone, with its helper" gone "$main" "$helper"
# DEFAULT_SIGNALS_PY: a program for `python3 -c` that runs its arguments as a command with SIGHUP, SIGINT and SIGTERM at their defaults, in the
# same process (so that $! is the look's own id). A program that is started with one of them ignored (a background job of a script ignores SIGINT;
# a suite that was started with `nohup` ignores SIGHUP) keeps it ignored, and a shell cannot trap a signal that was ignored when it started, so a
# look could not react to the signals below and the test would depend on how the suite was started.
DEFAULT_SIGNALS_PY='import os, signal, sys
for name in ("SIGHUP", "SIGINT", "SIGTERM"):
    signal.signal(getattr(signal, name), signal.SIG_DFL)
os.execvp(sys.argv[1], sys.argv[1:])'

for sig in TERM HUP INT; do
  fresh_outputs
  : > "$SHIM_LOG"
  SDLCA_LOOK_TIMEOUT=60 SHIM_JOIN_HANG=30 SDLCA_CODE_DIR="$KIT" python3 -I -B -c "$DEFAULT_SIGNALS_PY" "$ROOT/bin/sdlca-look" alice @alice/game-1 "$SDLCA_SPAWN_HOME/shots/shot.png" 1 > /dev/null 2>&1 &
  pid=$!
  for _ in $(seq 100); do grep -q 'client join' "$SHIM_LOG" && break; sleep 0.05; done
  start=$SECONDS
  kill -s "$sig" "$pid"
  wait "$pid"; rc=$?
  elapsed=$((SECONDS - start))
  check "SIG$sig during a hung join ends the look at once, with the signal's status" test "$rc" -eq "$(case "$sig" in TERM) echo 143 ;; HUP) echo 129 ;; INT) echo 130 ;; esac)"
  check "  within $elapsed seconds (not the 60 of the limit)" test "$elapsed" -le 8
  check "  and the client still left" grep -q 'client leave' "$SHIM_LOG"
done
: > "$SHIM_LOG"
start=$SECONDS
SHIM_JOIN_BROWSER=1 SHIM_LEAVE_HANG=60 look @alice/game-1 "$SDLCA_SPAWN_HOME/shots/shot.png" 1 > /dev/null 2>&1; rc=$?
elapsed=$((SECONDS - start))
check "a leave that hangs does not hold the run (it took $elapsed seconds, not 60)" test "$elapsed" -le 25
check "  the look itself had worked" test "$rc" -eq 0
read -r main helper _ < "$SHIM_OUT/browser.pids"
check "  and the browser that the hung leave left behind was still stopped" gone "$main" "$helper"
check "  and no working folder is left behind" test -z "$(find "$TMPDIR" -maxdepth 1 -name 'sdlca-look.*')"
unset TMPDIR
teardown

echo "sdlca-look leaves no browser behind, and attaches only to the one its own join started"
look_setup
look() { fresh_outputs; SDLCA_CODE_DIR="$KIT" "$ROOT/bin/sdlca-look" alice "$@"; }
: > "$SHIM_LOG"
SHIM_JOIN_BROWSER=1 SHIM_LEAVE_STOPS_BROWSER=1 look @alice/game-1 "$TMP/shot.png" 1 > /dev/null 2> "$TMP/stderr.txt"; rc=$?
read -r main helper port < "$SHIM_OUT/browser.pids"
check "a client whose leave closes its browser: the look works" test "$rc" -eq 0
check "  the screenshot tool was given the browser's own port" grep -q "BUN: $KIT/lib/shot.mjs http://127.0.0.1:$port " "$SHIM_LOG"
check "  and the browser is gone" gone "$main" "$helper"
check "  and there is nothing to warn about" test ! -s "$TMP/stderr.txt"
: > "$SHIM_LOG"
SHIM_JOIN_BROWSER=1 look @alice/game-1 "$TMP/shot.png" 1 > /dev/null 2> "$TMP/stderr.txt"; rc=$?
read -r main helper port < "$SHIM_OUT/browser.pids"
check "a client whose leave leaves the browser running: the look works" test "$rc" -eq 0
check "  the browser, which sat in a session of its own, is gone" gone "$main"
check "  and so is the helper process it started" gone "$helper"
check "  and nothing is left to warn about" test ! -s "$TMP/stderr.txt"
: > "$SHIM_LOG"
SHIM_JOIN_BROWSER=1 SHIM_BUN_FAIL=1 look @alice/game-1 "$TMP/shot.png" 1 > /dev/null 2> "$TMP/stderr.txt"; rc=$?
read -r main helper port < "$SHIM_OUT/browser.pids"
check "a screenshot that fails: the look fails with the tool's status" test "$rc" -eq 1
check "  and says why (the tool's own message)" grep -q 'the page is gone' "$TMP/stderr.txt"
check "  the browser is stopped all the same" gone "$main" "$helper"
check "  and the client left" grep -q 'client leave' "$SHIM_LOG"
start_foreign_listener
: > "$SHIM_LOG"; rm -f "$SHIM_OUT/bun.pid"
SHIM_JOIN_PORT="$FOREIGN_PORT" look @alice/game-1 "$TMP/shot.png" 1 > /dev/null 2> "$TMP/stderr.txt"; rc=$?
check "a page address that names the port of a program that was already running is refused" test "$rc" -ne 0
check "  with a message that says why" grep -q 'already running before this look began' "$TMP/stderr.txt"
check "  the screenshot tool was never started" test ! -e "$SHIM_OUT/bun.pid"
check "  that program was not stopped" kill -0 "$FOREIGN_PID"
check "  the client left" grep -q 'client leave' "$SHIM_LOG"
check "  and nothing tells the person to stop that program by hand" bash -c "! grep -q 'stop it by hand' '$TMP/stderr.txt'"
: > "$SHIM_LOG"
SHIM_JOIN_DECOY="$FOREIGN_PORT" look @alice/game-1 "$TMP/shot.png" 1 > /dev/null 2> "$TMP/stderr.txt"; rc=$?
check "an address in other text of the join output (a player's name, a chat line) is ignored" test "$rc" -eq 0
check "  the page is the one on the page line" grep -q "BUN: $KIT/lib/shot.mjs http://127.0.0.1:9222 " "$SHIM_LOG"
check "  and the program on the other port was neither used nor stopped" bash -c "! grep -q ':$FOREIGN_PORT' '$SHIM_LOG' && kill -0 $FOREIGN_PID"
: > "$SHIM_LOG"; rm -f "$SHIM_OUT/bun.pid"
SHIM_JOIN_SECOND_PORT="$FOREIGN_PORT" look @alice/game-1 "$TMP/shot.png" 1 > /dev/null 2> "$TMP/stderr.txt"; rc=$?
check "two page lines that name different addresses are refused, not guessed between" test "$rc" -ne 0
check "  with a message that says so" grep -q 'more than one page address' "$TMP/stderr.txt"
check "  the screenshot tool was never started" test ! -e "$SHIM_OUT/bun.pid"
check "  and that program was left alone" kill -0 "$FOREIGN_PID"
: > "$SHIM_LOG"; rm -f "$SHIM_OUT/bun.pid"
SHIM_JOIN_NO_PAGE=1 look @alice/game-1 "$TMP/shot.png" 1 > /dev/null 2> "$TMP/stderr.txt"; rc=$?
check "a join that prints no page line is refused" test "$rc" -ne 0
check "  with a message that says so" grep -q 'did not print a page address' "$TMP/stderr.txt"
check "  the screenshot tool was never started, and the client left" bash -c "test ! -e '$SHIM_OUT/bun.pid' && grep -q 'client leave' '$SHIM_LOG'"
for host in evil.example 10.0.0.5 localhost 127.0.0.1.evil.example 127.0.0.2; do
  : > "$SHIM_LOG"; rm -f "$SHIM_OUT/bun.pid"
  SHIM_JOIN_PAGE_HOST="$host" look @alice/game-1 "$TMP/shot.png" 1 > /dev/null 2>&1; rc=$?
  check "a page line that names $host instead of 127.0.0.1 is refused" test "$rc" -ne 0
  check "  and the screenshot tool was never started" test ! -e "$SHIM_OUT/bun.pid"
done
check "  (the program on the other port is still running after all of it)" kill -0 "$FOREIGN_PID"
kill "$FOREIGN_PID" 2> /dev/null; wait "$FOREIGN_PID" 2> /dev/null
teardown

echo "sdlca-look never prints or keeps what the client printed (it can hold join credentials)"
look_setup
look() { fresh_outputs; SDLCA_CODE_DIR="$KIT" "$ROOT/bin/sdlca-look" alice "$@"; }
export TMPDIR="$TMP/tmpdir"; mkdir -p "$TMPDIR"
CREDENTIAL="sak_FAKEJOINCREDENTIAL0123456789abcdef" # check-secrets:allow (a made-up value for this test)
SHIM_JOIN_SECRET="$CREDENTIAL" spawn client join x > "$TMP/control.out" 2> "$TMP/control.err"
check "control: the stand-in client prints the credential on standard output" grep -q "$CREDENTIAL" "$TMP/control.out"
check "control: and on standard error" grep -q "$CREDENTIAL" "$TMP/control.err"
rm -f "$TMP/control.out" "$TMP/control.err" # they hold the credential on purpose; the checks below look for it everywhere else
leaks() { # leaks <label>: the credential is nowhere: not in what the look printed, not in the shim's log, not in any file that was made
  check "  $1: not on standard output or standard error" bash -c "! grep -q '$CREDENTIAL' '$TMP/stdout.txt' '$TMP/stderr.txt'"
  check "  $1: not in the client's call log" bash -c "! grep -q '$CREDENTIAL' '$SHIM_LOG'"
  check "  $1: not in any file under the test's temporary folder, nor in the working folder's place" bash -c "! grep -rqF '$CREDENTIAL' '$TMP'"
  check "  $1: and no working folder was left in \$TMPDIR" test -z "$(find "$TMPDIR" -maxdepth 1 -name 'sdlca-look.*')"
}
: > "$SHIM_LOG"
SHIM_JOIN_SECRET="$CREDENTIAL" look @alice/game-1 "$TMPDIR/shot.png" 1 > "$TMP/stdout.txt" 2> "$TMP/stderr.txt"; rc=$?
check "a look that works" test "$rc" -eq 0
leaks "a look that works"
: > "$SHIM_LOG"
SHIM_JOIN_FAIL="$CREDENTIAL" look @alice/game-1 "$TMPDIR/shot.png" 1 > "$TMP/stdout.txt" 2> "$TMP/stderr.txt"; rc=$?
check "a join that is refused fails" test "$rc" -ne 0
leaks "a join that is refused"
: > "$SHIM_LOG"
SDLCA_LOOK_TIMEOUT=2 SHIM_JOIN_SECRET="$CREDENTIAL" SHIM_JOIN_HANG=20 look @alice/game-1 "$TMPDIR/shot.png" 1 > "$TMP/stdout.txt" 2> "$TMP/stderr.txt"; rc=$?
check "a join that runs out of time fails" test "$rc" -ne 0
leaks "a join that runs out of time"
: > "$SHIM_LOG"
SHIM_JOIN_SECRET="$CREDENTIAL" SHIM_JOIN_NO_PAGE=1 look @alice/game-1 "$TMPDIR/shot.png" 1 > "$TMP/stdout.txt" 2> "$TMP/stderr.txt"; rc=$?
check "a join with no page line fails" test "$rc" -ne 0
leaks "a join with no page line"
: > "$SHIM_LOG"
SHIM_JOIN_SECRET="$CREDENTIAL" SHIM_JOIN_SECOND_PORT=9333 look @alice/game-1 "$TMPDIR/shot.png" 1 > "$TMP/stdout.txt" 2> "$TMP/stderr.txt"; rc=$?
check "a join with two page lines fails" test "$rc" -ne 0
leaks "a join with two page lines"
: > "$SHIM_LOG"
SHIM_JOIN_SECRET="$CREDENTIAL" SHIM_BUN_FAIL=1 look @alice/game-1 "$TMPDIR/shot.png" 1 > "$TMP/stdout.txt" 2> "$TMP/stderr.txt"; rc=$?
check "a screenshot that fails fails" test "$rc" -ne 0
leaks "a screenshot that fails"
fresh_outputs
: > "$SHIM_LOG"
SDLCA_LOOK_TIMEOUT=60 SHIM_JOIN_SECRET="$CREDENTIAL" SHIM_JOIN_HANG=30 SDLCA_CODE_DIR="$KIT" python3 -I -B -c "$DEFAULT_SIGNALS_PY" "$ROOT/bin/sdlca-look" alice @alice/game-1 "$TMPDIR/shot.png" 1 > "$TMP/stdout.txt" 2> "$TMP/stderr.txt" &
pid=$!
for _ in $(seq 100); do grep -q 'client join' "$SHIM_LOG" && break; sleep 0.05; done
kill -s TERM "$pid"; wait "$pid"
leaks "a look that is stopped by a signal"
unset TMPDIR
teardown

echo "sdlca-listen quotes the handler command for the shell that runs it"
setup
with_agent 'true'
for name in "it's a kit" "x';touch PWNED;'y" 'plain'; do
  ODD="$TMP/$name"
  mkdir -p "$ODD"
  ln -s "$ROOT/bin" "$ODD/bin"; ln -s "$ROOT/lib" "$ODD/lib"
  : > "$SHIM_LOG"
  SDLCA_CODE_DIR="$ODD" "$ROOT/bin/sdlca-listen" alice
  EXEC="$(sed -n 's/^SPAWN: events .*--exec //p' "$SHIM_LOG" | head -n 1)"
  rm -f "$TMP/PWNED"
  (cd "$TMP" && sh -c "for word in $EXEC; do printf '%s\n' \"\$word\"; done") > "$TMP/words" 2> /dev/null
  check "a shell reads '$name' as the handler path and the account, as two words" test "$(cat "$TMP/words")" = "$ODD/bin/sdlca-on-chat
alice"
  check "  and runs nothing else" test ! -e "$TMP/PWNED"
done
teardown

echo "install.sh refuses a folder name that would break the systemd unit"
setup
export SDLCA_SPAWN_HOME="$TMP/rt"
for name in "my kit" 'a&b' 'a#b' 'a%b' 'a$b'; do
  BAD="$TMP/$name"
  mkdir -p "$BAD"
  cp -r "$ROOT/bin" "$ROOT/lib" "$ROOT/scripts" "$ROOT/systemd" "$ROOT/templates" "$ROOT/package.json" "$BAD/"
  [ ! -e "$ROOT/bun.lock" ] || cp "$ROOT/bun.lock" "$BAD/"
  rm -rf "$HOME/.config"
  bash "$BAD/scripts/install.sh" > "$TMP/output.txt" 2> "$TMP/err"; rc=$?
  check "'$name': it stops" test "$rc" -ne 0
  check "  and says to move the kit to a plain path" grep -q 'Move the kit to a plain path' "$TMP/err"
  check "  and no unit was written" test ! -e "$HOME/.config/systemd/user/sdlca-listener@.service"
done
teardown

echo "sdlca-look aims the camera only when asked, and checks the aim"
look_setup # the kit of its own with a stand-in playwright-core, so nothing needs to be installed
: > "$SHIM_LOG"
look @alice/game-1 "$TMP/aim.png" 2 --yaw 90 --pitch -10 > /dev/null 2>&1; check "an aimed look works" test $? -eq 0
check "  the screenshot tool got the aim and the session name" grep -Eq "^BUN: .*/shot\.png 2 90 -10 look[0-9]+ - - 0 0\$" "$SHIM_LOG"
: > "$SHIM_LOG"
look @alice/game-1 "$TMP/place.png" 2 --at 0.6,24,-1.5 --face 0.6,25.3,-0.4 > /dev/null 2>&1; check "a placed look works" test $? -eq 0
check "  the screenshot tool got the position and the point to face" grep -Eq "^BUN: .*/shot\.png 2 - - look[0-9]+ 0\.6,24,-1\.5 0\.6,25\.3,-0\.4 0 0\$" "$SHIM_LOG"
for bad in "--at 1,2" "--at 1,2,3,4" "--at a,b,c" "--at 1,2,1e9" "--at 1,2,1000" "--at 1, 2,3" "--face 1;2;3" "--face ,,," "--at" "--at 1,2,3 --at" "--face 1,2,3 --face"; do
  : > "$SHIM_LOG"
  # shellcheck disable=SC2086
  look @alice/game-1 "$TMP/place2.png" $bad > /dev/null 2>&1; rc=$?
  check "an odd place or face ($bad) is refused before anything joins" bash -c "test $rc -ne 0 && ! grep -q 'client join' '$SHIM_LOG'"
done
: > "$SHIM_LOG"
SDLCA_LOOK_RENDER=gpu SDLCA_LOOK_WIDTH=1280 SDLCA_LOOK_HEIGHT=720 look @alice/game-1 "$TMP/hd.png" 2 > /dev/null 2>&1; check "a look with a chosen renderer and frame size works" test $? -eq 0
check "  the join got them" grep -q 'client join @alice/game-1 --render gpu --width 1280 --height 720 --name look' "$SHIM_LOG"
for bad in "SDLCA_LOOK_RENDER=metal" "SDLCA_LOOK_WIDTH=100 SDLCA_LOOK_HEIGHT=720" "SDLCA_LOOK_WIDTH=99999 SDLCA_LOOK_HEIGHT=720" "SDLCA_LOOK_WIDTH=12x0 SDLCA_LOOK_HEIGHT=720" "SDLCA_LOOK_WIDTH=1280 SDLCA_LOOK_HEIGHT=5" "SDLCA_LOOK_HEIGHT=720" "SDLCA_LOOK_WIDTH=1280"; do
  : > "$SHIM_LOG"
  # shellcheck disable=SC2086
  env $bad "$ROOT/bin/sdlca-look" alice @alice/game-1 "$TMP/hd2.png" 2 > /dev/null 2>&1; rc=$?
  check "an odd render setting ($bad) is refused before anything joins" bash -c "test $rc -ne 0 && ! grep -q 'client join' '$SHIM_LOG'"
done
# --size: one look at another frame size, for that look only; it wins over the env file
: > "$SHIM_LOG"
SDLCA_LOOK_WIDTH=1280 SDLCA_LOOK_HEIGHT=720 look @alice/game-1 "$TMP/size1.png" 2 --size 390x844 > /dev/null 2>&1; check "a look with --size works" test $? -eq 0
check "  the join got the size of --size, not the env file's" grep -q 'client join @alice/game-1 --render cpu --width 390 --height 844 --name look' "$SHIM_LOG"
for bad in "--size 390" "--size 390x" "--size 99x844" "--size 390x99999" "--size 390,844" "--size 100x100" "--size 390x844x1"; do
  : > "$SHIM_LOG"
  # shellcheck disable=SC2086
  look @alice/game-1 "$TMP/size2.png" 2 $bad > /dev/null 2>&1; rc=$?
  check "an odd --size ($bad) is refused before anything joins" bash -c "test $rc -ne 0 && ! grep -q 'client join' '$SHIM_LOG'"
done
printf 'wait 1\n' > "$TMP/size.steps"
: > "$SHIM_LOG"
look @alice/game-1 "$TMP/size3.png" --steps "$TMP/size.steps" --size 390x844 > /dev/null 2> "$TMP/size3.err"; rc=$?
check "--size with --steps is refused, and says why" bash -c "test $rc -ne 0 && grep -q 'resident body' '$TMP/size3.err' && ! grep -q 'client join' '$SHIM_LOG'"
echo "  one look at a time per account"
mkdir -p "$ACC"
sleep 30 & HOLDER=$!
mkdir "$ACC/look.lock"; printf '%s\n' "$HOLDER" > "$ACC/look.lock/pid"
: > "$SHIM_LOG"
SDLCA_LOOK_TIMEOUT=4 look @alice/game-1 "$TMP/lock1.png" 1 > "$TMP/stdout.txt" 2> "$TMP/stderr.txt"; rc=$?
check "a look waits for a running one and then says so plainly" bash -c "test $rc -ne 0 && grep -q 'another look by this account is still running' '$TMP/stderr.txt' && ! grep -q 'client join' '$SHIM_LOG'"
check "  and leaves the other look's lock alone" test -d "$ACC/look.lock"
kill "$HOLDER" 2> /dev/null; wait "$HOLDER" 2> /dev/null
: > "$SHIM_LOG"
look @alice/game-1 "$TMP/lock2.png" 1 > /dev/null 2>&1; check "a lock whose owner is gone is taken over" test $? -eq 0
check "  and a finished look removes its lock" test ! -e "$ACC/look.lock"
echo "  a lock left from before a reboot, whose pid number is now another live process, is taken over"
sleep 30 & HOLDER=$!
mkdir "$ACC/look.lock"; printf '%s 1\n' "$HOLDER" > "$ACC/look.lock/pid"
: > "$SHIM_LOG"
SDLCA_LOOK_TIMEOUT=30 look @alice/game-1 "$TMP/lock3.png" 1 > /dev/null 2>&1; rc=$?
kill "$HOLDER" 2> /dev/null; wait "$HOLDER" 2> /dev/null
check "a live pid with another start time is not the owner" test $rc -eq 0
check "  and the look ran" grep -q 'client join' "$SHIM_LOG"
echo "  --spot takes the stand point and the face point from a card file"
printf '%s' '{"status":"doing","spots":[{"x":1,"y":24,"z":2,"n":"no face here"},{"x":0.8,"y":24,"z":-1.6,"face":{"x":0.6,"y":25.3,"z":-0.36},"n":"box"}]}' > "$TMP/card.json"
: > "$SHIM_LOG"
look @alice/game-1 "$TMP/spot.png" 2 --spot "$TMP/card.json" > /dev/null 2>&1; check "a look from a card's spot works" test $? -eq 0
check "  the first spot with a face gave both points" grep -Eq "^BUN: .*/shot\.png 2 - - look[0-9]+ 0\.800,24\.000,-1\.600 0\.600,25\.300,-0\.360 0 0\$" "$SHIM_LOG"
printf '%s' '{"x":0.8,"y":24,"z":-1.6,"face":{"x":0.6,"y":25.3,"z":-0.36}}' > "$TMP/one.json"
look @alice/game-1 "$TMP/spot2.png" 2 --spot "$TMP/one.json" > /dev/null 2>&1; check "  a single spot on its own works too" test $? -eq 0
# The file that a Try Walk pin wrote in a world of the owner's on 2026-11-22 (guild-cards/32.spot.json), as it was, extra keys and all.
cat > "$TMP/pin.json" << 'JSON'
{
  "card": 32,
  "about": "where to stand and look for card #32. world metres. feet = where the body stands, eye = feet + 1.6 m, face = the world point to aim the eye at. no local coordinates here.",
  "x": 0.5, "y": 24, "z": -1.3,
  "eye": { "x": 0.5, "y": 25.6, "z": -1.3 },
  "face": { "x": 0.59, "y": 25.46, "z": -0.35 },
  "target": "home-root/sdlca-box",
  "look": "the blue box fills the middle of the frame, the brass plate at its centre about 1 m away",
  "by": "alice (pin), Savi (file)"
}
JSON
: > "$SHIM_LOG"
look @alice/game-1 "$TMP/pin.png" 2 --spot "$TMP/pin.json" > /dev/null 2>&1; check "  a real pin file from the world works as it is" test $? -eq 0
check "    and gave the feet and the face point" grep -Eq "^BUN: .*/shot\.png 2 - - look[0-9]+ 0\.500,24\.000,-1\.300 0\.590,25\.460,-0\.350 0 0\$" "$SHIM_LOG"
# A crosshair pin (a world of the owner's, 2026-11-29, card #53): stand is the feet, x/y/z is the aimed point, there is no face key.
cat > "$TMP/crosshair.json" << 'JSON'
{ "card": 53, "name": "the bottom second shelf", "kind": "crosshair", "x": -2.86, "y": 24.85, "z": 0.57,
  "stand": { "x": -2, "y": 24.02, "z": 0.97 }, "eye": { "x": -2, "y": 25.62, "z": 0.97 }, "look": { "yaw": 65.3, "pitch": -40.9 },
  "target": "home-root/furniture-shelf-0", "aimAt": { "x": -2.86, "y": 24.85, "z": 0.57 } }
JSON
: > "$SHIM_LOG"
look @alice/game-1 "$TMP/cross.png" 2 --spot "$TMP/crosshair.json" > /dev/null 2>&1; check "  a crosshair pin (stand, aimAt, no face) works" test $? -eq 0
check "    and gave the stand point as feet and the aimed point as the face" grep -Eq "^BUN: .*/shot\.png 2 - - look[0-9]+ -2\.000,24\.020,0\.970 -2\.860,24\.850,0\.570 0 0\$" "$SHIM_LOG"
printf '%s' '{"kind":"crosshair","x":-2.86,"y":24.85,"z":0.57,"stand":{"x":-2,"y":24.02,"z":0.97}}' > "$TMP/cross2.json"
: > "$SHIM_LOG"
look @alice/game-1 "$TMP/cross2.png" 2 --spot "$TMP/cross2.json" > /dev/null 2>&1; check "  a crosshair pin with only x,y,z and stand works" test $? -eq 0
printf '%s' '{"kind":"stand","x":-2.86,"y":24.85,"z":0.57,"stand":{"x":-2,"y":24.02,"z":0.97}}' > "$TMP/cross3.json"
: > "$SHIM_LOG"
look @alice/game-1 "$TMP/cross3.png" 2 --spot "$TMP/cross3.json" > /dev/null 2>&1; rc=$?
check "  a stand pin with no face and no aimed point is refused" bash -c "test $rc -ne 0 && ! grep -q 'client join' '$SHIM_LOG'"
printf '%s' '{"spots":[{"x":1,"y":24,"z":2}]}' > "$TMP/noface.json"
printf '%s' '{"spots":[{"x":1e9,"y":24,"z":2,"face":{"x":0,"y":0,"z":0}}]}' > "$TMP/huge.json"
printf '%s' '{"spots":[{"x":"1","y":24,"z":2,"face":{"x":0,"y":0,"z":0}}]}' > "$TMP/text.json"
printf 'not json' > "$TMP/bad.json"
ln -s "$TMP/card.json" "$TMP/link.json"
head -c 70000 /dev/zero | tr '\0' ' ' > "$TMP/big.json"
for bad in "$TMP/noface.json" "$TMP/huge.json" "$TMP/text.json" "$TMP/bad.json" "$TMP/link.json" "$TMP/big.json" "$TMP/missing.json" "$TMP"; do
  : > "$SHIM_LOG"
  look @alice/game-1 "$TMP/spot3.png" 2 --spot "$bad" > /dev/null 2>&1; rc=$?
  check "an odd spot file (${bad##*/}) is refused before anything joins" bash -c "test $rc -ne 0 && ! grep -q 'client join' '$SHIM_LOG'"
done
: > "$SHIM_LOG"
look @alice/game-1 "$TMP/spot4.png" 2 --spot "$TMP/card.json" --at 1,2,3 > /dev/null 2>&1; rc=$?
check "--spot cannot be mixed with --at" bash -c "test $rc -ne 0 && ! grep -q 'client join' '$SHIM_LOG'"
echo "  a look attaches to a resident body instead of joining cold"
cat > "$TMP/eye-server.py" << 'PY'
import http.server, sys
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"{}")
    def log_message(self, *a): pass
server = http.server.HTTPServer(("127.0.0.1", 0), H)
print(server.server_port, flush=True)
server.serve_forever()
PY
python3 -I -B "$TMP/eye-server.py" > "$TMP/eye-port" & EYE_SERVER=$!
for _ in $(seq 1 50); do [ -s "$TMP/eye-port" ] && break; sleep 0.1; done
EYE_PORT="$(cat "$TMP/eye-port")"
write_eye() { # write_eye <world> <seconds from now> <port>
  python3 -I -B -c 'import json, sys, time; json.dump({"name": "sdlca-presence", "cdp": "http://127.0.0.1:" + sys.argv[3], "world": sys.argv[1], "expires": time.time() + float(sys.argv[2]), "ttl": 3600}, open(sys.argv[4], "w"))' "$1" "$2" "$3" "$ACC/eye.json"
  chmod 600 "$ACC/eye.json"
}
write_eye @alice/game-1 600 "$EYE_PORT"
: > "$SHIM_LOG"
look @alice/game-1 "$TMP/eye1.png" 60 > /dev/null 2>&1; check "a look with a resident body works" test $? -eq 0
check "  it did not join" bash -c "! grep -q 'client join' '$SHIM_LOG'"
check "  it did not make the resident body leave" bash -c "! grep -q 'client leave' '$SHIM_LOG'"
check "  the screenshot tool was told the resident page and body, and a short wait (the world is already drawn)" grep -Eq "^BUN: .*/shot\.png 2 - - sdlca-presence - - 0 0\$" "$SHIM_LOG"
check "  the record is still there" test -e "$ACC/eye.json"
echo "  --steps plays a script on the resident body, never joins cold, and the click latch is the owner's"
printf 'press Shift+/\nexpect-text Try Walk\nclick-text oldest\nshot\npress Shift+/\nshot\n' > "$TMP/steps.txt"
: > "$SHIM_LOG"
look @alice/game-1 "$TMP/pl.png" --steps "$TMP/steps.txt" > "$TMP/pl.out" 2> "$TMP/pl.err"; check "--steps runs on the resident body" test $? -eq 0
check "  each step is reported" grep -q 'step 1 press Shift+/: ok' "$TMP/pl.out"
check "  and the page's state before the first step is said" grep -q "the page was drawing quickly after 2 s" "$TMP/pl.out"
check "  a picture is placed for each shot step" test -f "$TMP/pl-4.png" -a -f "$TMP/pl-6.png"
check "  and none at the plain name" test ! -e "$TMP/pl.png"
check "  it did not join, and did not make the body leave" bash -c "! grep -q 'client join\|client leave' '$SHIM_LOG'"
check "  the runner got the resident page and the checked plan" grep -Eq "^BUN: .*/steps\.mjs http://127\.0\.0\.1:$EYE_PORT .*/plan\.json " "$SHIM_LOG"
: > "$SHIM_LOG"
look @alice/game-1 "$TMP/pl.png" --steps "$TMP/steps.txt" > /dev/null 2>&1; check "a picture name that exists already is refused" test $? -ne 0
check "  and the runner was not started" bash -c "! grep -q 'steps.mjs' '$SHIM_LOG'"
SHIM_STEPS_FAIL=3 look @alice/game-1 "$TMP/pl2.png" --steps "$TMP/steps.txt" > "$TMP/pl.out" 2>&1; rc=$?
check "a failed step exits 6" test "$rc" -eq 6
check "  and says which one" grep -q 'step 3 click-text oldest: FAILED' "$TMP/pl.out"
SHIM_STEPS_SLOW=1 look @alice/game-1 "$TMP/pl9.png" --steps "$TMP/steps.txt" > "$TMP/pl.out" 2>&1
check "a page that never settled is said plainly, and the run still goes on" grep -q "still drawing slowly after 90 s" "$TMP/pl.out"
printf 'press Shift+/\nclick-text Needs work\nshot\n' > "$TMP/never.txt"
: > "$SHIM_LOG"
look @alice/game-1 "$TMP/pl3.png" --steps "$TMP/never.txt" > "$TMP/pl.out" 2>&1; check "guarded (the default): a click on a never-list control is refused before anything opens" test $? -ne 0
check "  and says so" grep -q 'refused before anything is opened' "$TMP/pl.out"
check "  the runner was not started" bash -c "! grep -q 'steps.mjs' '$SHIM_LOG'"
SDLCA_PLAY_CLICKS=any look @alice/game-1 "$TMP/pl4.png" --steps "$TMP/never.txt" > /dev/null 2>&1; check "a latch value that came in with the environment is dropped" test $? -ne 0
printf 'SDLCA_PLAY_CLICKS=any\n' >> "$ACC/env"
look @alice/game-1 "$TMP/pl5.png" --steps "$TMP/never.txt" > /dev/null 2>&1; check "the env file can turn the latch off: any" test $? -eq 0
sed -i '$d' "$ACC/env"
printf 'SDLCA_PLAY_CLICKS=none\n' >> "$ACC/env"
look @alice/game-1 "$TMP/pl6.png" --steps "$TMP/steps.txt" > /dev/null 2>&1; check "none: any click step is refused" test $? -ne 0
sed -i '$d' "$ACC/env"
look @alice/game-1 "$TMP/pl7.png" --steps "$TMP/steps.txt" --at 1,2,3 > /dev/null 2>&1; check "--steps does not combine with --at" test $? -ne 0
write_eye @alice/game-1 600 1
look @alice/game-1 "$TMP/pl8.png" --steps "$TMP/steps.txt" > "$TMP/pl.out" 2>&1; rc=$?
check "without a usable resident body it refuses, and does not join cold" bash -c "test $rc -ne 0 && ! grep -q 'client join' '$SHIM_LOG' && grep -q 'send /spawn' '$TMP/pl.out'"
write_eye @alice/game-1 600 "$EYE_PORT"
for case in "expired:@alice/game-1:10:$EYE_PORT:expiring" "another world:@alice/game-2:600:$EYE_PORT:world" "nothing listening:@alice/game-1:600:1:no_answer"; do
  IFS=: read -r label world secs port reason <<< "$case"
  write_eye "$world" "$secs" "$port"
  : > "$SHIM_LOG"
  rm -f "$ACC/trace.jsonl"
  look @alice/game-1 "$TMP/eye2-${label// /-}.png" 2 > /dev/null 2>&1
  check "a resident body that is $label is not used: the look joins cold" grep -q 'client join @alice/game-1' "$SHIM_LOG"
  check "  the trace says why (reason=$reason)" grep -q "\"ev\":\"look.attach_failed\".*\"reason\":\"$reason\"" "$ACC/trace.jsonl"
  check "  and the join's own time is traced" grep -q '"ev":"look.join"' "$ACC/trace.jsonl"
done
# a stale record is deleted, a record that is merely for another world is not (RELIABILITY-13)
write_eye @alice/game-1 -30 "$EYE_PORT"
look @alice/game-1 "$TMP/eye-stale1.png" 2 > /dev/null 2>&1
check "a record whose time is over is deleted by the look that finds it" test ! -e "$ACC/eye.json"
write_eye @alice/game-1 600 1
look @alice/game-1 "$TMP/eye-stale2.png" 2 > /dev/null 2>&1
check "a record whose page does not answer is deleted" test ! -e "$ACC/eye.json"
write_eye @alice/game-2 600 "$EYE_PORT"
look @alice/game-1 "$TMP/eye-stale3.png" 2 > /dev/null 2>&1
check "a record for another world is left alone" test -e "$ACC/eye.json"
# the eye must be made the way the look asks (LOOK-01), outlast the look (LOOK-06) and survive a lost page
write_eye_sized() { # write_eye_sized <render> <width> <height>
  python3 -I -B -c 'import json, sys, time; json.dump({"name": "sdlca-presence", "cdp": "http://127.0.0.1:" + sys.argv[1], "world": "@alice/game-1", "expires": time.time() + 600, "ttl": 3600, "render": sys.argv[2], "width": int(sys.argv[3]), "height": int(sys.argv[4])}, open(sys.argv[5], "w"))' "$EYE_PORT" "$1" "$2" "$3" "$ACC/eye.json"
  chmod 600 "$ACC/eye.json"
}
write_eye_sized cpu 1280 720
: > "$SHIM_LOG"
SDLCA_LOOK_WIDTH=1280 SDLCA_LOOK_HEIGHT=720 look @alice/game-1 "$TMP/eye8.png" 2 > /dev/null 2>&1
check "a look that asks for the size the eye was made with attaches to it" bash -c "! grep -q 'client join' '$SHIM_LOG'"
: > "$SHIM_LOG"
SDLCA_LOOK_WIDTH=1920 SDLCA_LOOK_HEIGHT=1080 look @alice/game-1 "$TMP/eye9.png" 2 > /dev/null 2> "$TMP/eye9.err"
check "a look that asks for another size joins cold, with the size (and says why)" bash -c "grep -q 'client join @alice/game-1 --render cpu --width 1920 --height 1080' '$SHIM_LOG' && grep -q 'not made with the render or size' '$TMP/eye9.err'"
: > "$SHIM_LOG"
SDLCA_LOOK_RENDER=gpu look @alice/game-1 "$TMP/eye10.png" 2 > /dev/null 2>&1
check "a gpu look is not given a software eye: it joins cold" grep -q 'client join @alice/game-1 --render gpu' "$SHIM_LOG"
write_eye @alice/game-1 600 "$EYE_PORT"
: > "$SHIM_LOG"
SDLCA_LOOK_WIDTH=1280 SDLCA_LOOK_HEIGHT=720 look @alice/game-1 "$TMP/eye11.png" 2 > /dev/null 2>&1
check "an old record with no size does not serve a look that asks for one" grep -q 'client join @alice/game-1' "$SHIM_LOG"
write_eye @alice/game-1 100 "$EYE_PORT"
: > "$SHIM_LOG"
SDLCA_LOOK_TIMEOUT=240 look @alice/game-1 "$TMP/eye12.png" 2 > /dev/null 2>&1
check "an eye with less time left than a look can need (150 s) is not used" grep -q 'client join @alice/game-1' "$SHIM_LOG"
write_eye @alice/game-1 600 "$EYE_PORT"
rm -f "$SHIM_OUT/bun.calls"
: > "$SHIM_LOG"
SHIM_BUN_UNREACHABLE=1 look @alice/game-1 "$TMP/eye13.png" 2 > /dev/null 2> "$TMP/eye13.err"; rc=$?
check "a resident page that is gone mid-look: the look joins cold once and still makes the picture" bash -c "test $rc -eq 0 && test -s '$TMP/eye13.png' && grep -q 'client join @alice/game-1' '$SHIM_LOG' && grep -q 'joining the world cold instead' '$TMP/eye13.err'"
check "  the trace says the attach was lost" grep -q '"ev":"look.attach_lost"' "$ACC/trace.jsonl"
write_eye @alice/game-1 600 "$EYE_PORT"
rm -f "$SHIM_OUT/bun.calls"
: > "$SHIM_LOG"
SHIM_BUN_BUSY=1 SHIM_BUN_SIZES="40000" SDLCA_LOOK_SETTLE=1 SDLCA_LOOK_POLL=1 look @alice/game-1 "$TMP/eye14.png" 2 --at 0,24,0 --face 0,25,-3 --stand-off 1.5 > /dev/null 2>&1
check "the stand-off is passed to the screenshot tool, and a second attempt is marked as a retry" bash -c "grep -Eq '^BUN: .*shot\\.mjs .* 0,24,0 0,25,-3 1\\.5 0\$' '$SHIM_LOG' && grep -Eq '^BUN: .*shot\\.mjs .* 0,24,0 0,25,-3 1\\.5 1\$' '$SHIM_LOG'"
for bad in "--stand-off" "--stand-off x" "--stand-off 12" "--stand-off -1"; do
  : > "$SHIM_LOG"
  # shellcheck disable=SC2086
  look @alice/game-1 "$TMP/so.png" --at 0,24,0 --face 0,25,-3 $bad > /dev/null 2>&1; rc=$?
  check "an odd stand-off ($bad) is refused before anything joins" bash -c "test $rc -ne 0 && ! grep -q 'client join' '$SHIM_LOG'"
done
# the caps are built from named parts (LOOK-04): a plain look gets the whole screenshot limit, placing and aiming add to it
rm -f "$ACC/eye.json" "$ACC/trace.jsonl"
look @alice/game-1 "$TMP/cap1.png" 2 > /dev/null 2>&1
look @alice/game-1 "$TMP/cap2.png" 2 --at 0,24,0 > /dev/null 2>&1
look @alice/game-1 "$TMP/cap3.png" 2 --at 0,24,0 --face 0,25,-3 > /dev/null 2>&1
check "a plain look's attempt may run as long as the screenshot limit (75 s) plus the wait" grep -q '"ev":"look.shot".*"cap":87' "$ACC/trace.jsonl"
check "  every attempt says whether its picture was blank (blank=0 or 1), so sdlca-trace does not guess from the size" grep -Eq '"ev":"look.shot".*"blank":[01]' "$ACC/trace.jsonl"
check "  placing adds 45 s" grep -q '"ev":"look.shot".*"cap":132' "$ACC/trace.jsonl"
check "  and aiming adds 45 s more" grep -q '"ev":"look.shot".*"cap":177' "$ACC/trace.jsonl"
write_eye @alice/game-1 600 "$EYE_PORT"
SDLCA_CODE_DIR="$KIT" "$ROOT/bin/sdlca-look" --check alice > "$TMP/chk.txt" 2>&1 || true
check "--check says what the eye record holds, without probing the page" grep -q 'a resident eye is recorded (@alice/game-1, cpu' "$TMP/chk.txt"
check "  and the render and size" grep -q 'ok       the render and frame size (cpu' "$TMP/chk.txt"
SDLCA_LOOK_WIDTH=100 SDLCA_LOOK_HEIGHT=720 SDLCA_CODE_DIR="$KIT" "$ROOT/bin/sdlca-look" --check alice > "$TMP/chk2.txt" 2>&1; rc=$?
check "--check refuses a frame size out of range" bash -c "test $rc -eq 1 && grep -q 'MISSING  a usable frame size' '$TMP/chk2.txt'"
write_eye @alice/game-1 600 "$EYE_PORT"
rm -f "$SHIM_OUT/bun.calls"
: > "$SHIM_LOG"
SHIM_BUN_BUSY=1 SHIM_BUN_SIZES="40000" SDLCA_LOOK_SETTLE=1 SDLCA_LOOK_POLL=1 look @alice/game-1 "$TMP/eye6.png" 2 > /dev/null 2>&1; check "a resident look that had one slow attempt takes no extra settling picture" test "$(grep -c '^BUN: .*shot.mjs' "$SHIM_LOG")" -eq 2
rm -f "$ACC/eye.json"
rm -f "$SHIM_OUT/bun.calls"
: > "$SHIM_LOG"
SHIM_BUN_BUSY=1 SHIM_BUN_SIZES="40000 45000" SDLCA_LOOK_SETTLE=1 SDLCA_LOOK_POLL=1 look @alice/game-1 "$TMP/eye7.png" 2 > /dev/null 2>&1; check "  (a cold look still settles, as before: three attempts)" test "$(grep -c '^BUN: .*shot.mjs' "$SHIM_LOG")" -eq 3
write_eye @alice/game-1 600 "$EYE_PORT"
: > "$SHIM_LOG"
SDLCA_LOOK_RESIDENT=0 look @alice/game-1 "$TMP/eye3.png" 2 > /dev/null 2>&1
check "SDLCA_LOOK_RESIDENT=0 joins cold" grep -q 'client join @alice/game-1' "$SHIM_LOG"
printf '{"name": "x; touch %s/pwned", "cdp": "http://127.0.0.1:%s", "world": "@alice/game-1", "expires": 9999999999}' "$TMP" "$EYE_PORT" > "$ACC/eye.json"
: > "$SHIM_LOG"
look @alice/game-1 "$TMP/eye4.png" 2 > /dev/null 2>&1
check "a record with an odd name is refused (and nothing in it is run)" bash -c "grep -q 'client join @alice/game-1' '$SHIM_LOG' && test ! -e '$TMP/pwned'"
printf '{"name": "sdlca-presence", "cdp": "http://evil.example:80", "world": "@alice/game-1", "expires": 9999999999}' > "$ACC/eye.json"
: > "$SHIM_LOG"
look @alice/game-1 "$TMP/eye5.png" 2 > /dev/null 2>&1
check "a record that names a page off this machine is refused" grep -q 'client join @alice/game-1' "$SHIM_LOG"
kill "$EYE_SERVER" 2> /dev/null; wait "$EYE_SERVER" 2> /dev/null
rm -f "$ACC/eye.json"
for bad in "--yaw x" "--yaw 1000" "--pitch 90" "--pitch" "--turn 5" "--yaw 5 --yaw"; do
  : > "$SHIM_LOG"
  # shellcheck disable=SC2086
  look @alice/game-1 "$TMP/aim2.png" $bad > /dev/null 2>&1; rc=$?
  check "an odd aim ($bad) is refused before anything joins" bash -c "test $rc -ne 0 && ! grep -q 'client join' '$SHIM_LOG'"
done

teardown

finish
