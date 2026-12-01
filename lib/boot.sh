# SPDX-License-Identifier: Apache-2.0
# shellcheck shell=bash
# Shared by sdlca-status and sdlca-doctor: facts about the machine's start and about WSL. Sourced, not run. Read-only: it reads
# /proc files and asks the service manager, and it only PRINTS text for the owner to run on Windows; it runs nothing there.
# SDLCA_PROC_VERSION and SDLCA_PROC_UPTIME point at other files so the tests can stand in for /proc.

# is_wsl: succeeds on WSL (WSL_DISTRO_NAME is set, or /proc/version names Microsoft or WSL)
is_wsl() {
  [ -z "${WSL_DISTRO_NAME:-}" ] || return 0
  grep -qiE 'microsoft|wsl' "${SDLCA_PROC_VERSION:-/proc/version}" 2> /dev/null
}

# wsl_distro: the distribution name for the Windows-side command; <distro> when WSL does not say
wsl_distro() {
  local d="${WSL_DISTRO_NAME:-}"
  [[ "$d" =~ ^[A-Za-z0-9._-]{1,64}$ ]] || d="<distro>"
  printf '%s' "$d"
}

# wsl_fix_text: the Windows-side fix, as text only (PowerShell, run by the owner in Windows PowerShell)
wsl_fix_text() {
  local d
  d="$(wsl_distro)"
  cat << TXT
WSL does not start by itself after Windows boots, so systemd and the listeners stay down until something opens it.
Fix on the Windows side (run in Windows PowerShell as yourself; the kit does not run it):
  \$a = New-ScheduledTaskAction -Execute 'wsl.exe' -Argument '-d $d --exec /bin/true'
  \$t = New-ScheduledTaskTrigger -AtLogOn
  Register-ScheduledTask -TaskName 'Start WSL $d' -Action \$a -Trigger \$t
  (Or put a shortcut to: wsl.exe -d $d --exec /bin/true in the Startup folder, shell:startup.)
  If WSL stops again when idle, use the argument '-d $d -- sleep infinity' in a hidden window instead, and run the task AtStartup only with a stored password.
Check afterwards: sdlca-status shows when this WSL instance started and when each listener started.
TXT
}

# boot_epoch: when this machine or WSL instance started, in epoch seconds, or nothing when it cannot be read
boot_epoch() {
  local up
  up="$(cut -d' ' -f1 "${SDLCA_PROC_UPTIME:-/proc/uptime}" 2> /dev/null)" || return 0
  [[ "$up" =~ ^[0-9]+(\.[0-9]+)?$ ]] || return 0
  printf '%s' $(($(date +%s) - ${up%.*}))
}

# fmt_epoch <seconds>: local time as YYYY-MM-DD HH:MM
fmt_epoch() { date -d "@$1" '+%Y-%m-%d %H:%M' 2> /dev/null || printf '%s' "$1"; }

# listener_started <account>: when the unit became active, as "YYYY-MM-DD HH:MM", or nothing when it is not active or unknown
listener_started() {
  local ts e
  command -v systemctl > /dev/null 2>&1 || return 0
  ts="$(systemctl --user show "sdlca-listener@$1.service" --property=ActiveEnterTimestamp --value 2> /dev/null || true)"
  [ -n "$ts" ] || return 0
  e="$(date -d "$ts" +%s 2> /dev/null)" || return 0
  fmt_epoch "$e"
}
