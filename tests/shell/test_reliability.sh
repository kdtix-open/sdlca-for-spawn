#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Housekeeping, status, replay and the installed units: what keeps the kit running across days, power cuts and reboots.
# shellcheck disable=SC2016  # single quotes are deliberate in the descriptions
set -u
# shellcheck source=lib.sh
. "$(dirname "$(readlink -f "$0")")/lib.sh"

FAILED_DIR() { printf '%s/run/failed' "$SDLCA_SPAWN_HOME"; }

echo "install.sh renders the listener, the housekeeping service and the timer, and starts the timer"
setup
"$ROOT/scripts/install.sh" > "$TMP/install.out" 2>&1; rc=$?
check "it succeeds" test "$rc" -eq 0
for u in sdlca-listener@.service sdlca-maint.service; do
  check "  $u is installed with the kit's path" bash -c "grep -q '$ROOT' '$XDG_CONFIG_HOME/systemd/user/$u' && ! grep -q '@CODE_DIR@' '$XDG_CONFIG_HOME/systemd/user/$u'"
done
check "  sdlca-maint.timer is installed" test -s "$XDG_CONFIG_HOME/systemd/user/sdlca-maint.timer"
check "  the timer was enabled" grep -q 'SYSTEMCTL: --user enable --now sdlca-maint.timer' "$SHIM_LOG"
check "  the timer runs a missed job after downtime" grep -q '^Persistent=true' "$XDG_CONFIG_HOME/systemd/user/sdlca-maint.timer"
check "  the service is one-shot and runs sdlca-maint" bash -c "grep -q '^Type=oneshot' '$XDG_CONFIG_HOME/systemd/user/sdlca-maint.service' && grep -q 'bin/sdlca-maint\$' '$XDG_CONFIG_HOME/systemd/user/sdlca-maint.service'"
check "  the listener unit keeps its restart policy and the no-restart code for a missing config" bash -c "grep -q '^Restart=always' '$XDG_CONFIG_HOME/systemd/user/sdlca-listener@.service' && grep -q '^RestartPreventExitStatus=78' '$XDG_CONFIG_HOME/systemd/user/sdlca-listener@.service'"
if command -v systemd-analyze > /dev/null 2>&1; then
  systemd-analyze verify --user "$XDG_CONFIG_HOME/systemd/user/sdlca-maint.service" "$XDG_CONFIG_HOME/systemd/user/sdlca-maint.timer" > "$TMP/verify.out" 2>&1
  check "  systemd-analyze finds nothing wrong with the maintenance units' keys" bash -c "! grep -Ei 'unknown (key|section)|failed to parse' '$TMP/verify.out'"
fi
teardown

echo "sdlca-maint: rotates logs, forgets old events, removes leftovers of a power cut and stale records"
setup
mkdir -p "$(FAILED_DIR)"
head -c 3000 /dev/zero | tr '\0' x > "$ACC/handler.log"
head -c 100 /dev/zero | tr '\0' y > "$ACC/listener.log"
printf '{}' > "$(FAILED_DIR)/old.json"; touch -d '40 days ago' "$(FAILED_DIR)/old.json"
printf '{}' > "$(FAILED_DIR)/new.json"
: > "$(FAILED_DIR)/empty.json"; touch -d '3 hours ago' "$(FAILED_DIR)/empty.json"
printf 'x' > "$(FAILED_DIR)/.evt.tmp.1"; touch -d '3 days ago' "$(FAILED_DIR)/.evt.tmp.1"
printf 'x' > "$ACC/.cursor.abc"; touch -d '3 days ago' "$ACC/.cursor.abc"
printf 'x' > "$ACC/.cursor.fresh"
printf '{"expires": 1}' > "$ACC/eye.json"
mkdir "$ACC/look.lock"; printf '999999 1\n' > "$ACC/look.lock/pid"; touch -d '1 hour ago' "$ACC/look.lock"
SDLCA_LOG_MAX_KB=1 "$ROOT/bin/sdlca-maint" --dry-run > "$TMP/dry.out" 2>&1; rc=$?
check "a dry run succeeds and says what it would do" bash -c "test $rc -eq 0 && grep -q 'would: rotate' '$TMP/dry.out' && grep -q 'would: delete 1 saved event' '$TMP/dry.out'"
check "  and changes nothing" bash -c "test -e '$(FAILED_DIR)/old.json' && test -e '$ACC/eye.json' && test -d '$ACC/look.lock' && test \$(stat -c %s '$ACC/handler.log') -eq 3000"
SDLCA_LOG_MAX_KB=1 "$ROOT/bin/sdlca-maint" > "$TMP/maint.out" 2>&1; rc=$?
check "the real run succeeds" test "$rc" -eq 0
check "  an oversize log was copied to .1 and emptied" bash -c "test \$(stat -c %s '$ACC/handler.log.1') -eq 3000 && test \$(stat -c %s '$ACC/handler.log') -eq 0"
check "  a small log was left alone" test "$(stat -c %s "$ACC/listener.log")" -eq 100
check "  the old saved event is gone, the new one stays" bash -c "test ! -e '$(FAILED_DIR)/old.json' && test -e '$(FAILED_DIR)/new.json'"
check "  an empty saved event and an old temporary one are gone" bash -c "test ! -e '$(FAILED_DIR)/empty.json' && test ! -e '$(FAILED_DIR)/.evt.tmp.1'"
check "  an old cursor temp file is gone, a fresh one stays" bash -c "test ! -e '$ACC/.cursor.abc' && test -e '$ACC/.cursor.fresh'"
check "  an eye record whose time is over is gone" test ! -e "$ACC/eye.json"
check "  a look lock with a dead owner is gone" test ! -e "$ACC/look.lock"
check "  it ends with a status line for the account" grep -q '^alice: unit=' "$TMP/maint.out"
SDLCA_LOG_MAX_KB=1 SDLCA_LOG_KEEP=2 "$ROOT/bin/sdlca-maint" > /dev/null 2>&1
head -c 3000 /dev/zero | tr '\0' z > "$ACC/handler.log"
SDLCA_LOG_MAX_KB=1 SDLCA_LOG_KEEP=2 "$ROOT/bin/sdlca-maint" > /dev/null 2>&1
head -c 3000 /dev/zero | tr '\0' w > "$ACC/handler.log"
SDLCA_LOG_MAX_KB=1 SDLCA_LOG_KEEP=2 "$ROOT/bin/sdlca-maint" > /dev/null 2>&1
check "  only SDLCA_LOG_KEEP old copies are kept" bash -c "test -e '$ACC/handler.log.1' && test -e '$ACC/handler.log.2' && test ! -e '$ACC/handler.log.3'"
check "  the newest copy is the newest log" bash -c "head -c 1 '$ACC/handler.log.1' | grep -q w"
mkdir "$ACC/look.lock"; printf '%s 1\n' "$$" > "$ACC/look.lock/pid"; touch -d '1 hour ago' "$ACC/look.lock"
"$ROOT/bin/sdlca-maint" > /dev/null 2>&1
check "a look lock whose owner is alive is kept" test -d "$ACC/look.lock"
printf '{"expires": 99999999999}' > "$ACC/eye.json"
"$ROOT/bin/sdlca-maint" > /dev/null 2>&1
check "an eye record with time left is kept" test -e "$ACC/eye.json"
printf 'SDLCA_FAILED_KEEP_DAYS=0\n' >> "$ACC/env"
printf '{}' > "$(FAILED_DIR)/old2.json"; touch -d '90 days ago' "$(FAILED_DIR)/old2.json"
"$ROOT/bin/sdlca-maint" > /dev/null 2>&1
check "an account that keeps saved events for ever keeps them all" test -e "$(FAILED_DIR)/old2.json"
SDLCA_TURN_ACCOUNT=alice "$ROOT/bin/sdlca-maint" > /dev/null 2>&1
check "it refuses to run inside an agent turn" test $? -ne 0
teardown

echo "sdlca-status: one line per account, from files and the service manager only"
setup
printf 'c1' > "$ACC/cursor"
"$ROOT/bin/sdlca-status" > "$TMP/st.out" 2>&1; rc=$?
check "it prints the account's line" grep -Eq '^alice: unit=[a-z]+ cursor=[0-9]+m handler.log=none listener.log=none eye=none disk=[0-9]+KB$' "$TMP/st.out"
check "  and the saved-event count" grep -q '^saved events in run/failed: 0' "$TMP/st.out"
: > "$ACC/cursor"
"$ROOT/bin/sdlca-status" alice 2> /dev/null | grep -q 'cursor=EMPTY'; check "an empty cursor is called out" test $? -eq 0
"$ROOT/bin/sdlca-status" 'Bad Name' > /dev/null 2>&1; check "a bad account name is refused" test $? -ne 0
check "it does not print the token" bash -c "! grep -q sak_ '$TMP/st.out'"
teardown

echo "reboot and WSL: start times, WSL detection, and the Windows-side fix as text"
setup
printf '1234.56 99.0\n' > "$TMP/uptime"
printf 'Linux version 6.1.0-microsoft-standard-WSL2\n' > "$TMP/ver-wsl"
printf 'Linux version 6.1.0-generic\n' > "$TMP/ver-plain"
printf 'SDLCA_AGENT_CMD="cat"\n' >> "$ACC/env"
mkdir -p "$TMP/clones/alice/game-1/.git"
unset WSL_DISTRO_NAME
SDLCA_PROC_UPTIME="$TMP/uptime" SDLCA_PROC_VERSION="$TMP/ver-plain" "$ROOT/bin/sdlca-status" > "$TMP/s1.out" 2>&1
check "status prints when the machine started" grep -Eq '^this machine started [0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}$' "$TMP/s1.out"
check "  and no WSL hint on a plain machine" bash -c "! grep -q WSL '$TMP/s1.out'"
SDLCA_PROC_UPTIME="$TMP/none" SDLCA_PROC_VERSION="$TMP/ver-plain" "$ROOT/bin/sdlca-status" 2>&1 | grep -q 'start time unknown'
check "an unreadable uptime is said, not guessed" test $? -eq 0
SDLCA_PROC_UPTIME="$TMP/uptime" SDLCA_PROC_VERSION="$TMP/ver-wsl" "$ROOT/bin/sdlca-status" > "$TMP/s2.out" 2>&1
check "on WSL the status names the WSL instance and points at the doctor" bash -c "grep -q 'WSL instance) started' '$TMP/s2.out' && grep -q 'sdlca-doctor' '$TMP/s2.out'"
SDLCA_PROC_VERSION="$TMP/ver-plain" "$ROOT/bin/sdlca-doctor" alice > "$TMP/d1.out" 2>&1
check "the doctor prints no WSL fix on a plain machine" bash -c "! grep -q 'Register-ScheduledTask' '$TMP/d1.out'"
WSL_DISTRO_NAME=Ubuntu-24.04 SDLCA_PROC_VERSION="$TMP/ver-plain" "$ROOT/bin/sdlca-doctor" alice > "$TMP/d2.out" 2>&1; rc=$?
check "WSL_DISTRO_NAME alone makes the doctor print the fix" grep -q 'Register-ScheduledTask' "$TMP/d2.out"
check "  with the distro name in the command" grep -q "wsl.exe' -Argument '-d Ubuntu-24.04 --exec /bin/true'" "$TMP/d2.out"
check "  as a warning, so the exit status stays 0" test "$rc" -eq 0
SDLCA_PROC_VERSION="$TMP/ver-wsl" "$ROOT/bin/sdlca-doctor" alice 2>&1 | grep -q -- '-d <distro> --exec /bin/true'
check "a WSL kernel without a distro name prints a placeholder" test $? -eq 0
WSL_DISTRO_NAME='x; rm -rf /' SDLCA_PROC_VERSION="$TMP/ver-plain" "$ROOT/bin/sdlca-doctor" alice 2>&1 | grep -q 'rm -rf'
check "an odd distro name is never put into the command" test $? -ne 0
check "nothing was run on the system manager for the fix" bash -c "! grep -q 'wsl' '$SHIM_LOG'"
teardown

echo "sdlca-replay: lists saved events without their text, replays one, removes it only when it was handled"
setup
with_agent 'cat > "$SHIM_OUT/prompt.txt"'
mkdir -p "$(FAILED_DIR)"
printf '{"kind":"chat_mention","cursor":"c9","id":"evt-p1","chat":{"from":"@alice","text":"SECRET-REPLAY-TEXT"}}' > "$(FAILED_DIR)/evt-p1.json"
"$ROOT/bin/sdlca-replay" alice --list > "$TMP/rl.out" 2>&1
check "the list names the event" grep -q '^evt-p1  age=' "$TMP/rl.out"
check "  and never prints its text" bash -c "! grep -q SECRET-REPLAY-TEXT '$TMP/rl.out'"
"$ROOT/bin/sdlca-replay" alice evt-p1 > "$TMP/rp.out" 2>&1; rc=$?
check "replaying runs the agent on the saved event" bash -c "test $rc -eq 0 && grep -q SECRET-REPLAY-TEXT '$SHIM_OUT/prompt.txt'"
check "  the saved copy is removed because the event was handled" test ! -e "$(FAILED_DIR)/evt-p1.json"
printf '{"kind":"chat_mention","cursor":"c10","id":"evt-p2","chat":{"from":"@alice","text":"again"}}' > "$(FAILED_DIR)/evt-p2.json"
SDLCA_MAX_RUNS_PER_HOUR=1 "$ROOT/bin/sdlca-replay" alice --all > "$TMP/rp2.out" 2>&1; rc=$?
check "an event that the cap refuses again stays saved, and --all says it failed" bash -c "test $rc -ne 0 && test -e '$(FAILED_DIR)/evt-p2.json' && grep -q 'not handled' '$TMP/rp2.out'"
"$ROOT/bin/sdlca-replay" alice '../x' > /dev/null 2>&1; check "an id with a path in it is refused" test $? -ne 0
"$ROOT/bin/sdlca-replay" alice nope > /dev/null 2>&1; check "an unknown id is refused" test $? -ne 0
SDLCA_TURN_ACCOUNT=alice "$ROOT/bin/sdlca-replay" alice --list > /dev/null 2>&1; check "it refuses to run inside an agent turn" test $? -ne 0
teardown

finish
