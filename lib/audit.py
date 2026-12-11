#!/usr/bin/env -S python3 -I -B
# SPDX-License-Identifier: Apache-2.0
"""An audit log of what an agent turn's tools did: every tool call, with the secrets and the signed parts of links taken out.

Claude Code runs a "hook" command around each tool call and gives it a JSON document on stdin (tool_name, tool_input, tool_use_id, and after the
call tool_response and duration_ms). `sdlca-audit hook` is that command. It writes ONE line of JSON per event to the account's audit file,
$ACC/audit.jsonl (mode 0600, rotated at SDLCA_AUDIT_MAX_KB, default 8192, to audit.jsonl.1), so that a person can see what the agent really
did (which extension tools, which programs, which download hosts) and then tighten the allow list from evidence: `sdlca-audit report` and
`sdlca-audit suggest`.

What is kept, per call: when, the turn id, the account, the tool, the kind (bash, mcp, file, web, agent, other), and
  - Bash: the command with each link reduced to scheme://host/path-shape (no user name, no query, no fragment, ids and hashes as <id>), every
    header, body, user and cookie argument as <arg>, and anything shaped like a token as <secret>; the programs it ran; the hosts it named;
  - an extension (MCP) tool: the server, the tool and the NAMES of its arguments; of the values only the plain switches `mode`, `confirm` and `max_mode`
    (a true/false or a one-word mode such as `twelve`), which decide what a call costs; never a prompt, lyrics, an id or a link;
  - a file tool: the path, never the content; a web tool: the host.
After the call: whether it finished, how many bytes came back and how long it took. The result's text is never kept.
`attempt` is written before the call (so a refused or failed call is still on record) and `done` after it.

The hook never fails the agent: it always exits 0 and prints nothing. SDLCA_AUDIT=0 turns it off. It does not block or change any call.
This is a record, not a guard, and an agent that may write any file may also write this one: limit its Write and Edit rules to the clone and /tmp.
"""
import collections
import fcntl
import json
import os
import re
import shlex
import sys
import time
import urllib.parse

MAX_STDIN = 2 * 1024 * 1024
URL = re.compile(r"https?://[^\s'\"<>)\]]+")
SECRET = re.compile(r"(?:sak_|sbk_|xoxb-|xapp-|sk-)[A-Za-z0-9_-]{6,}|[Bb]earer\s+[A-Za-z0-9._~+/=-]{8,}")
SECRET_ASSIGN = re.compile(r"(?i)\b([A-Za-z0-9_]*(?:token|secret|password|passwd|api[_-]?key|authorization|cookie)[A-Za-z0-9_]*)=\S+")
ID_SEGMENT = re.compile(r"^(?:[0-9a-fA-F]{8}-[0-9a-fA-F-]{27}|[0-9a-fA-F]{16,}|[0-9]{6,}|[A-Za-z0-9_-]{32,})$")
CONTROL = re.compile(r"[\x00-\x1f\x7f]")
SAFE_NAME = re.compile(r"[^A-Za-z0-9_.:@/ -]")
# Arguments whose NEXT word (or whose =value) carries a credential or a body: never kept.
ARG_FLAGS = {"-H", "--header", "-u", "--user", "-d", "--data", "--data-raw", "--data-binary", "--data-urlencode", "--data-ascii", "-F", "--form",
             "--form-string", "-b", "--cookie", "--json", "--oauth2-bearer", "--proxy-user", "-e", "--referer", "--basic"}
SEPARATORS = {"&&", "||", ";", "|", "&"}
WRAPPERS = {"sudo", "env", "time", "timeout", "nice", "nohup", "command", "exec", "xargs"}
# The only argument VALUES the log keeps: plain switches and one-word modes that decide what a call costs. Never text, ids or links.
PLAIN_SWITCHES = ("mode", "confirm", "max_mode")
PLAIN_WORD = re.compile(r"^[a-z_]{1,16}$")
FILE_TOOLS = {"Read", "Write", "Edit", "MultiEdit", "NotebookEdit", "Glob", "Grep"}
BROAD_PROGRAMS = {"curl", "wget", "bash", "sh", "zsh", "python", "python3", "node", "npx", "bun", "bunx", "perl", "ruby", "git", "ssh", "scp",
                  "nc", "env", "eval", "xargs", "find", "docker", "pip", "npm"}


def clean(value, limit=200):
    return CONTROL.sub(" ", str(value))[:limit]


def safe_name(value, limit=80):
    return SAFE_NAME.sub("_", clean(value, limit))


def shape_url(raw):
    """(address with no user name, query or fragment and with ids as <id>, host, whether it carried a query). A link that does not parse is just <url>."""
    try:
        parts = urllib.parse.urlsplit(raw.rstrip(".,;"))
        host = (parts.hostname or "").lower()
        if parts.scheme not in ("http", "https") or not host:
            return "<url>", "", False
        if parts.port:
            host += ":%d" % parts.port
    except ValueError:
        return "<url>", "", False
    segments = []
    for segment in parts.path.split("/"):
        if not segment:
            continue
        stem, dot, extension = segment.rpartition(".")
        if ID_SEGMENT.match(segment):
            segments.append("<id>")
        elif dot and extension.isalnum() and len(extension) <= 5 and ID_SEGMENT.match(stem):
            segments.append("<id>." + extension)
        else:
            segments.append(safe_name(segment, 40))
    path = ("/" + "/".join(segments[:8])) if segments else ""
    return "%s://%s%s" % (parts.scheme, host, path), host, bool(parts.query)


def scrub(text, found, links=True):
    """The text with every link shaped (unless links is False), and every secret-shaped thing replaced. `found` collects hosts and flags."""
    def link(match):
        address, host, signed = shape_url(match.group(0))
        if host and host not in found["hosts"]:
            found["hosts"].append(host)
        if signed:
            found["flags"].add("signed_url")
        return address

    def secret(match):
        found["flags"].add("secret_redacted")
        return "<secret>"

    def assign(match):
        found["flags"].add("secret_redacted")
        return match.group(1) + "=<secret>"
    if links:
        text = URL.sub(link, text)
    text = SECRET.sub(secret, text)
    return SECRET_ASSIGN.sub(assign, text)


def split_command(command):
    try:
        return shlex.split(command, posix=True, comments=False)
    except ValueError:
        return None


def programs_of(tokens):
    """The program of each part of a shell command line (the first word after a separator, skipping VAR=value and a few wrappers)."""
    programs, fresh = [], True
    for token in tokens:
        if token in SEPARATORS:
            fresh = True
            continue
        if not fresh:
            continue
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", token) or token in WRAPPERS or token.startswith("-"):
            continue
        name = os.path.basename(token)
        if name and name not in programs:
            programs.append(safe_name(name, 40))
        fresh = False
    return programs[:8]


def bash_fields(command):
    found = {"hosts": [], "flags": set()}
    tokens = split_command(command)
    if tokens is None:  # an unbalanced quote: keep nothing but the scrubbed text and the first word
        text = scrub(clean(command, 400), found)
        first = safe_name(command.strip().split(" ")[0] if command.strip() else "", 40)
        return {"cmd": text[:300], "programs": [first] if first else [], "hosts": found["hosts"][:8], "flags": sorted(found["flags"] | {"unparsed"})}
    kept, skip = [], False
    for token in tokens:
        flag = token.split("=", 1)[0]
        if skip:
            kept.append("<arg>")
            skip = False
            continue
        if token in ARG_FLAGS:
            kept.append(token)
            skip = True
        elif "=" in token and flag in ARG_FLAGS:
            kept.append(flag + "=<arg>")
        else:
            kept.append(scrub(token, found))
    text = scrub(" ".join(shlex.quote(token) if token not in SEPARATORS else token for token in kept), found, links=False)
    return {"cmd": clean(text, 300), "programs": programs_of(tokens), "hosts": found["hosts"][:8], "flags": sorted(found["flags"])}


def describe(payload):
    """The part of a record that says what the tool was and what it was given, from a hook's JSON. Names, paths, hosts: never contents."""
    name = clean(payload.get("tool_name") or "?", 80)
    given = payload.get("tool_input") if isinstance(payload.get("tool_input"), dict) else {}
    out = {"tool": safe_name(name)}
    if name.startswith("mcp__"):
        parts = name.split("__", 2)
        out.update(kind="mcp", server=safe_name(parts[1], 40) if len(parts) > 1 else "", name=safe_name(parts[2], 60) if len(parts) > 2 else "",
                   args=sorted(safe_name(key, 30) for key in list(given)[:20]))
        vals = {key: given[key] for key in PLAIN_SWITCHES if key in given and (isinstance(given[key], bool) or (isinstance(given[key], str) and PLAIN_WORD.match(given[key])))}
        if vals:
            out["vals"] = vals
    elif name == "Bash":
        out["kind"] = "bash"
        out.update(bash_fields(str(given.get("command") or "")))
    elif name in FILE_TOOLS:
        out["kind"] = "file"
        path = given.get("file_path") or given.get("path") or given.get("notebook_path") or ""
        out["path"] = safe_name(path, 200)
    elif name in ("WebFetch", "WebSearch"):
        out["kind"] = "web"
        found = {"hosts": [], "flags": set()}
        scrub(str(given.get("url") or ""), found)
        out["hosts"] = found["hosts"][:4]
    elif name in ("Agent", "Task"):
        out.update(kind="agent", subagent=safe_name(given.get("subagent_type") or "", 40))
    else:
        out["kind"] = "other"
    return out


def outcome(payload):
    """(ok | error | interrupted, bytes of output) from a PostToolUse document. The text of the result is never read further than its size."""
    response = payload.get("tool_response")
    if isinstance(response, dict):
        if response.get("interrupted"):
            state = "interrupted"
        elif response.get("isError") or response.get("is_error") or response.get("error"):
            state = "error"
        else:
            state = "ok"
        if "stdout" in response or "stderr" in response:
            size = len(str(response.get("stdout") or "")) + len(str(response.get("stderr") or ""))
        else:
            size = len(json.dumps(response, default=str))
        return state, size
    if response is None:
        return "ok", 0
    return "ok", len(json.dumps(response, default=str))


def record_of(payload, environ):
    event = payload.get("hook_event_name")
    if event not in ("PreToolUse", "PostToolUse"):
        return None
    account = environ.get("SDLCA_TURN_ACCOUNT") or os.path.basename((environ.get("ACC") or "").rstrip("/"))
    cwd = clean(payload.get("cwd") or "", 300).rstrip("/").split("/")
    record = {"ts": int(time.time() * 1000), "turn": safe_name(environ.get("SDLCA_TURN_ID") or "-", 40), "account": safe_name(account, 64),
              "phase": "attempt" if event == "PreToolUse" else "done", "id": safe_name(payload.get("tool_use_id") or "", 64),
              "where": safe_name("/".join(cwd[-2:]), 80)}
    record.update(describe(payload))
    if event == "PostToolUse":
        record["outcome"], record["bytes"] = outcome(payload)
        duration = payload.get("duration_ms")
        if isinstance(duration, (int, float)) and not isinstance(duration, bool) and 0 <= duration < 10 ** 10:
            record["dur_ms"] = int(duration)
    return record


def write(record, folder, environ):
    if not folder or environ.get("SDLCA_AUDIT") == "0":
        return False
    limit = environ.get("SDLCA_AUDIT_MAX_KB", "")
    limit = (int(limit) if limit.isdigit() and int(limit) > 0 else 8192) * 1024
    path = os.path.join(folder, "audit.jsonl")
    line = json.dumps(record, separators=(",", ":"), ensure_ascii=True) + "\n"
    try:
        fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    except OSError:
        return False
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        if os.fstat(fd).st_size > limit:
            os.replace(path, path + ".1")
            os.close(fd)
            fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
            fcntl.flock(fd, fcntl.LOCK_EX)
        os.write(fd, line.encode("ascii"))
    except OSError:
        return False
    finally:
        os.close(fd)
    return True


def hook(stdin, environ):
    """What `sdlca-audit hook` does. It can never raise, and it never prints: a hook's output and exit code can steer the agent."""
    try:
        payload = json.loads(stdin.read(MAX_STDIN))
        if isinstance(payload, dict):
            record = record_of(payload, environ)
            if record:
                write(record, environ.get("ACC"), environ)
    except Exception:  # noqa: BLE001  # a broken payload is a missing line, never a failed tool call
        pass


# ---------------------------------------------------------------------------------------------------------------- reading it


def load(folder, since_ms=0):
    records = []
    for name in ("audit.jsonl.1", "audit.jsonl"):
        try:
            with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as handle:
                for line in handle:
                    try:
                        item = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(item, dict) and isinstance(item.get("ts"), int) and item["ts"] >= since_ms:
                        records.append(item)
        except OSError:
            continue
    return records


def summarize(records):
    """Counts the person can act on: tools, extension tools, programs, hosts, and calls that were attempted but have no result."""
    done = {item.get("id") for item in records if item.get("phase") == "done" and item.get("id")}
    tools, mcp, programs, hosts = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
    host_programs = collections.defaultdict(set)
    unfinished, flags = [], collections.Counter()
    turns = set()
    for item in records:
        if item.get("phase") != "attempt":
            continue
        turns.add(item.get("turn"))
        tools[item.get("tool", "?")] += 1
        if item.get("kind") == "mcp":
            mcp["mcp__%s__%s" % (item.get("server", "?"), item.get("name", "?"))] += 1
        for program in item.get("programs", []):
            programs[program] += 1
        for host in item.get("hosts", []):
            hosts[host] += 1
            for program in item.get("programs", []) or ["?"]:
                host_programs[host].add(program)
        for flag in item.get("flags", []):
            flags[flag] += 1
        if item.get("id") and item["id"] not in done:
            unfinished.append(item)
    return {"calls": sum(tools.values()), "turns": len(turns), "tools": dict(tools.most_common()), "mcp_tools": dict(mcp.most_common()),
            "programs": dict(programs.most_common()), "hosts": {host: {"calls": count, "programs": sorted(host_programs[host])} for host, count in hosts.most_common()},
            "flags": dict(flags), "unfinished": unfinished}


def render_report(summary, hours):
    lines = ["audit: %d tool calls in %d turns (last %s)" % (summary["calls"], summary["turns"], ("%d hours" % hours) if hours else "all time")]
    if not summary["calls"]:
        lines.append("  nothing recorded. Is the hook in the agent's settings? (sdlca-audit settings prints it)")
        return "\n".join(lines)
    lines.append("tools: " + ", ".join("%s %d" % item for item in summary["tools"].items()))
    if summary["mcp_tools"]:
        lines.append("extension tools:")
        lines += ["  %-55s %d" % item for item in summary["mcp_tools"].items()]
    if summary["programs"]:
        lines.append("shell programs: " + ", ".join("%s %d" % item for item in summary["programs"].items()))
    if summary["hosts"]:
        lines.append("hosts named in commands or web calls:")
        lines += ["  %-45s %d  (%s)" % (host, info["calls"], ", ".join(info["programs"])) for host, info in summary["hosts"].items()]
    if summary["flags"]:
        lines.append("flags: " + ", ".join("%s %d" % item for item in summary["flags"].items()))
    if summary["unfinished"]:
        lines.append("attempted with no result (refused by a permission rule, or failed before it ran) - %d:" % len(summary["unfinished"]))
        for item in summary["unfinished"][-10:]:
            lines.append("  %s  %s" % (item.get("tool", "?"), item.get("cmd") or item.get("name") or item.get("path") or ""))
    return "\n".join(lines)


def suggest(summary):
    """Allow-list lines for what was actually used, with the broad ones flagged. It prints; it never edits a settings file."""
    out = ["# Candidate permission rules from what the agent really did. Read them; nothing here is applied.", "# permissions.allow (or --allowedTools):"]
    for name in sorted(summary["mcp_tools"]):
        out.append('  "%s"' % name)
    for program in sorted(summary["programs"]):
        if program in ("curl", "wget"):
            continue
        broad = "   # broad: it can run other programs or reach any host" if program in BROAD_PROGRAMS else ""
        out.append('  "Bash(%s *)"%s' % (program, broad))
    for host, info in sorted(summary["hosts"].items()):
        for program in info["programs"]:
            if program in ("curl", "wget"):
                out.append('  "Bash(%s * https://%s/*)"   # instead of "Bash(%s *)"' % (program, host, program))
    if summary["unfinished"]:
        out.append("# Attempted with no result (a refused call is listed here; allow it only if you meant to):")
        for item in summary["unfinished"][-10:]:
            out.append("#   %s  %s" % (item.get("tool", "?"), item.get("cmd") or item.get("name") or item.get("path") or ""))
    return "\n".join(out)


def settings_snippet(command):
    """The hooks block to merge into the agent's settings file."""
    entry = [{"matcher": "*", "hooks": [{"type": "command", "command": command}]}]
    return json.dumps({"hooks": {"PreToolUse": entry, "PostToolUse": entry}}, indent=2)


def main(argv=None):
    sys.stdout.write("lib/audit.py is used by bin/sdlca-audit\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
