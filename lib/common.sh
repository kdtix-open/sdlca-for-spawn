# shellcheck shell=bash
# SPDX-License-Identifier: Apache-2.0
#
# Shared helpers for the SDLCA agent kit. Source this file; do not execute it.
#
#   SDLCA_SPAWN_HOME  runtime home: accounts, tokens, logs, state (default ~/.sdlca/spawn)
#   SDLCA_CODE_DIR    where this kit's code lives (found automatically)

SDLCA_CODE_DIR="${SDLCA_CODE_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)}"
SDLCA_SPAWN_HOME="${SDLCA_SPAWN_HOME:-$HOME/.sdlca/spawn}"
export SDLCA_CODE_DIR SDLCA_SPAWN_HOME

# Everything the kit writes is private to the user.
umask 077

# Make bun and user-installed CLIs (spawn, claude, ...) findable under systemd's minimal PATH.
for _d in "$HOME/.bun/bin" "$HOME/.local/bin"; do
  if [ -d "$_d" ]; then
    case ":$PATH:" in *":$_d:"*) ;; *) PATH="$_d:$PATH" ;; esac
  fi
done
unset _d
export PATH

die() {
  printf '%s: %s\n' "${0##*/}" "$*" >&2
  exit 1
}

# valid_account_name <name>
# An account is a folder under accounts/ holding an env file and a token. The name is one word, or two words
# joined by a slash to group accounts (sdlca-for-spawn/alice). A word is lowercase letters, digits, underscore
# or hyphen and starts with a letter or digit, so a name can never point outside accounts/.
valid_account_name() {
  [[ "${1:-}" =~ ^[a-z0-9][a-z0-9_-]{0,63}(/[a-z0-9][a-z0-9_-]{0,63})?$ ]]
}

# load_account <name>
# Validates the name, sources $SDLCA_SPAWN_HOME/accounts/<name>/env and checks the required variables.
# The env file is sourced as shell, so it must be owned by you and not writable by anyone else.
load_account() {
  ACCOUNT="${1:-}"
  valid_account_name "$ACCOUNT" ||
    die "invalid account name '$ACCOUNT' (words of lowercase letters, digits, underscore or hyphen, starting with a letter or digit; at most one slash, as in group/name)"
  ACC="$SDLCA_SPAWN_HOME/accounts/$ACCOUNT"
  [ -f "$ACC/env" ] || die "unknown account: $ACC/env not found (create one with sdlca-onboard for an agent, or sdlca-token init for a personal token)"
  if [ -n "$(find "$ACC/env" -perm /022 2>/dev/null)" ]; then
    die "$ACC/env is writable by group or others; run: chmod 600 '$ACC/env'"
  fi
  set -a
  # shellcheck disable=SC1091
  . "$ACC/env"
  set +a
  # Spawn's client reads SPAWN_TOKEN before it reads the token file (SPAWN_TOKEN_FILE). A SPAWN_TOKEN left in the caller's shell (a
  # personal token used for a test, say) would make every command run as this account act as somebody else, or fail with "this account
  # is a person's". The account's own token file is the only token, so it is removed here, and an env file cannot set it either.
  unset SPAWN_TOKEN
  : "${OWNER:?OWNER is not set in $ACC/env}" "${SPAWN_USERNAME:?SPAWN_USERNAME is not set in $ACC/env}" "${SPAWN_TOKEN_FILE:?SPAWN_TOKEN_FILE is not set in $ACC/env}"
  [ -r "$SPAWN_TOKEN_FILE" ] || die "token file is not readable: $SPAWN_TOKEN_FILE"
  export ACC ACCOUNT
}

# The in-turn net. The listener starts the agent with SDLCA_TURN_ACCOUNT (whose turn it is) and SDLCA_TURN_TOKEN_FILE (that
# account's token file). A tool that acts as an account calls one of these, so an agent in a turn cannot use it as another
# account. It is a net and not a barrier: the agent runs as your user and can unset a variable or read a file directly
# (docs/security-model.md, "The in-turn net").
# refuse_in_turn <what>: stop when running inside an agent turn.
refuse_in_turn() {
  [ -z "${SDLCA_TURN_ACCOUNT:-}" ] || die "$1 is not available inside an agent turn"
}
# turn_account_only <account>: inside a turn only the turn's own account may be named.
turn_account_only() {
  [ -z "${SDLCA_TURN_ACCOUNT:-}" ] || [ "$1" = "$SDLCA_TURN_ACCOUNT" ] ||
    die "inside an agent turn only the turn's own account ($SDLCA_TURN_ACCOUNT) may be named"
}
# turn_token_only: inside a turn SPAWN_TOKEN_FILE must still be the turn's own token file.
turn_token_only() {
  [ -z "${SDLCA_TURN_ACCOUNT:-}" ] || [ -z "${SDLCA_TURN_TOKEN_FILE:-}" ] && return 0
  [ "$(readlink -f -- "${SPAWN_TOKEN_FILE:-}")" = "$(readlink -f -- "$SDLCA_TURN_TOKEN_FILE")" ] ||
    die "inside an agent turn only the turn's own account token may be used"
}

# check_origin <origin>
# Prints the origin without a trailing slash, or stops. A token may only be sent to an https origin, to plain http
# on this machine, or to file:// when a test asks for it (SDLCA_ALLOW_FILE_ORIGIN=1); never to an origin with
# user information in it (https://www.spawn.co@elsewhere.example).
check_origin() {
  local rest auth
  case "$1" in
    *@*) die "refusing to send a token to '$1' (an origin must not contain user information)" ;;
    https://?* | http://127.0.0.1 | http://127.0.0.1[:/]* | http://localhost | http://localhost[:/]*)
      # The host part is letters, digits, dots and hyphens with an optional numeric port, and nothing after it that a URL
      # parser might read differently from curl (a backslash, a space or a control character).
      rest="${1#*://}"
      auth="${rest%%/*}"
      [[ "$auth" =~ ^[A-Za-z0-9.-]+(:[0-9]{1,5})?$ ]] || die "refusing to send a token to '$1' (the host part is not a plain host name and port)"
      case "$rest" in *[[:cntrl:]]* | *\\* | *' '*) die "refusing to send a token to '$1' (an origin must not contain a space, backslash or control character)" ;; esac
      case "$1" in http://*) [[ "$auth" =~ ^(127\.0\.0\.1|localhost)(:[0-9]{1,5})?$ ]] || die "refusing to send a token to '$1' (use an https origin)" ;; esac
      ;;
    file://?*) [ "${SDLCA_ALLOW_FILE_ORIGIN:-}" = 1 ] || die "refusing to send a token to '$1' (use an https origin)" ;;
    *) die "refusing to send a token to '$1' (use an https origin)" ;;
  esac
  printf '%s' "${1%/}"
}

# valid_token <text>
# A token is visible ASCII with no double quote and no backslash (and so no space or line break). Anything else
# would break the curl config line below or end up in an error message, so it is refused.
valid_token() {
  local LC_ALL=C t="${1:-}"
  [[ "$t" =~ ^[[:graph:]]{1,4096}$ ]] || return 1
  case "$t" in *'"'* | *\\*) return 1 ;; esac
  return 0
}

# spawn_curl <curl args...>
# Authenticated curl against Spawn. The token travels on curl's stdin config, never on the command
# line, so it does not show up in `ps` for other local users.
spawn_curl() {
  local tok
  tok="$(<"$SPAWN_TOKEN_FILE")"
  valid_token "$tok" || die "the token in $SPAWN_TOKEN_FILE has a character a token never has (a space, line break, quote or backslash); store it again with sdlca-token"
  # No redirect (curl would send the header on), only http or https (file only when a test asks), and no proxy for a plain-http
  # URL (a proxy would carry the token, in clear text, to another host; the Python tools do the same). Pinned here so a later
  # ~/.curlrc or environment change cannot loosen them.
  local a proto='=https,http' noproxy=()
  [ "${SDLCA_ALLOW_FILE_ORIGIN:-}" = 1 ] && proto='=https,http,file'
  for a in "$@"; do case "$a" in http://*) noproxy=(--noproxy '*') ;; esac; done
  printf 'header = "Authorization: Bearer %s"\n' "$tok" |
    curl -q -sS --fail --globoff --max-redirs 0 --proto "$proto" "${noproxy[@]}" --max-time "${SDLCA_HTTP_TIMEOUT:-30}" -K - "$@"
}

# cursor_advance <cursor>
# Remember the newest inbox event handled, so a restart resumes after it. Monotonic and atomic.
cursor_advance() {
  [ -n "${1:-}" ] && [ "$1" != "-" ] || return 0
  python3 -I -B "$SDLCA_CODE_DIR/lib/cursor.py" "$ACC/cursor" "$1"
}

# usage_header <file>
# Print a script's leading comment block (after the shebang and license line) as its --help text.
usage_header() {
  awk 'NR >= 3 { if ($0 ~ /^#/) { sub(/^# ?/, ""); print } else { exit } }' "$1"
}

# log_line <text...>
# One metadata line in the account's handler log. Never pass chat text or tokens here.
log_line() {
  printf '%s %s\n' "$(date -u +%FT%TZ)" "$*" >> "$ACC/handler.log"
}

# now_ms: the time in milliseconds since 1970 (bash 5 keeps it in EPOCHREALTIME; older bash asks date).
now_ms() {
  if [ -n "${EPOCHREALTIME:-}" ]; then
    local t="${EPOCHREALTIME/[.,]/}"
    printf '%s' "$((t / 1000))"
  else
    date +%s%3N
  fi
}

# look_size <width> <height>: succeeds when both are empty (no size asked for) or both are whole numbers in range (width 320 to 3840,
# height 180 to 2160). It says nothing. One rule for the resident eye (sdlca-on-chat) and for a look (sdlca-look).
look_size() {
  local w="${1:-}" h="${2:-}"
  [ -n "$w" ] || [ -n "$h" ] || return 0
  [[ "$w" =~ ^[0-9]{3,4}$ ]] && [[ "$h" =~ ^[0-9]{3,4}$ ]] || return 1
  [ "$((10#$w))" -ge 320 ] && [ "$((10#$w))" -le 3840 ] && [ "$((10#$h))" -ge 180 ] && [ "$((10#$h))" -le 2160 ]
}

# trace_rotate <file>: start the trace file again once it is over 4 MB, keeping the two older ones (.1, then .2). Under a lock and checked again
# inside it, so that two writers that both saw a large file do not both rename it (the second would replace .1 with a nearly empty file).
# lib/sdlca_trace.py does the same, with the same lock file ($file.lock).
trace_rotate() {
  local file="$1"
  command -v flock > /dev/null 2>&1 || return 0 # no lock tool: do not rotate (the file only grows), never lose a line
  (
    flock -n 9 || exit 0
    [ "$(stat -c %s "$file" 2> /dev/null || echo 0)" -gt 4194304 ] || exit 0
    mv -f "$file.1" "$file.2" 2> /dev/null || true
    mv -f "$file" "$file.1" 2> /dev/null || true
  ) 9> "$file.lock" 2> /dev/null || true
}

# trace <event> [key=value ...]
# Adds one line of JSON to the account's trace file ($ACC/trace.jsonl; SDLCA_TRACE=0 turns it off): when it happened (ts, ms), which turn
# (SDLCA_TURN_ID, set by sdlca-on-chat and passed to the agent's tools), what happened (ev), and the facts given. A value that is a whole
# number is written as a number, anything else as text with every character outside letters, digits and . _ : @ / - and space replaced by
# an underscore, so a chat line, a token or a quote can never get into the file this way. It never fails its caller, and the file is
# started again (the old one kept as trace.jsonl.1) when it passes 4 MB. `sdlca-trace` reads it: see docs/observability.md.
trace() {
  [ "${SDLCA_TRACE:-1}" != 0 ] && [ -n "${ACC:-}" ] || return 0
  local file="$ACC/trace.jsonl" ev="${1:-}" line k v kv
  shift || true
  ev="${ev//[^A-Za-z0-9._-]/_}"
  ev="${ev:0:60}"
  line="{\"ts\":$(now_ms),\"turn\":\"${SDLCA_TURN_ID:--}\",\"ev\":\"$ev\""
  for kv in "$@"; do
    k="${kv%%=*}"
    v="${kv#*=}"
    k="${k//[^A-Za-z0-9_]/_}"
    case "$k" in ts | turn | ev) continue ;; esac # reserved: a fact cannot overwrite the event's own keys
    if [[ "$v" =~ ^(0|-?[1-9][0-9]{0,14})$ ]]; then # a leading zero or "-0" would not be JSON: that is text
      line+=",\"$k\":$v"
    else
      v="${v//[^A-Za-z0-9._:@\/ -]/_}"
      line+=",\"$k\":\"${v:0:200}\""
    fi
  done
  line+="}"
  if [ -f "$file" ] && [ "$(stat -c %s "$file" 2> /dev/null || echo 0)" -gt 4194304 ]; then trace_rotate "$file"; fi
  # The file holds world names and sender handles: it is made private (0600) when it is first created.
  [ -e "$file" ] || (umask 077 && : > "$file") 2> /dev/null || true
  printf '%s\n' "$line" >> "$file" 2> /dev/null || true
  return 0
}
