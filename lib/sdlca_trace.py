# SPDX-License-Identifier: Apache-2.0
"""One line of JSON for the account's trace file, the same shape as lib/common.sh's trace(): when (ts, ms), which turn, what happened, and the facts.

The file is $ACC/trace.jsonl (the account's folder; SDLCA_TRACE=0 turns it off). Only whole numbers and short plain text go in: a value is cut to
200 characters and every character outside letters, digits and . _ : @ / - and space becomes an underscore, so a chat line, a token or a quote cannot
get into it. It never fails its caller. `sdlca-trace` reads it (docs/observability.md).
"""
import fcntl
import json
import os
import re
import time

UNSAFE = re.compile(r"[^A-Za-z0-9._:@/ -]")
EVENT_UNSAFE = re.compile(r"[^A-Za-z0-9._-]")  # an event name is stricter than a value (lib/common.sh trace)
WHOLE_NUMBER = re.compile(r"(0|-?[1-9][0-9]{0,14})\Z")  # what trace() in lib/common.sh writes as a number
MAX_BYTES = 4 * 1024 * 1024


def emit(event, **fields):
    folder = os.environ.get("ACC")
    if not folder or os.environ.get("SDLCA_TRACE") == "0":
        return
    record = {"ts": int(time.time() * 1000), "turn": os.environ.get("SDLCA_TURN_ID") or "-", "ev": EVENT_UNSAFE.sub("_", str(event))[:60]}
    for key, value in fields.items():
        key = re.sub(r"[^A-Za-z0-9_]", "_", str(key))
        if key in ("ts", "turn", "ev"):
            continue  # reserved: a fact cannot overwrite the event's own keys
        if isinstance(value, bool):
            value = int(value)
        if isinstance(value, float) and value == value and abs(value) < 1e15:  # a duration in fractions of a millisecond is cut to whole ones
            value = int(value)
        if isinstance(value, int) and abs(value) < 1e15:
            record[key] = value
        elif WHOLE_NUMBER.match(str(value)):  # a text that is a whole number is a number, as in bash
            record[key] = int(str(value))
        else:
            record[key] = UNSAFE.sub("_", str(value))[:200]
    path = os.path.join(folder, "trace.jsonl")
    rotate(path)
    try:
        # The file holds world names and sender handles, so it is created private (0600).
        fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, separators=(",", ":")) + "\n")
    except OSError:
        pass


def rotate(path):
    """Start the file again once it is over 4 MB, keeping the two older ones (.1, then .2). Under a lock and checked again inside it, the same
    as trace_rotate in lib/common.sh (same lock file), so two writers that both saw a large file do not both rename it."""
    try:
        if os.path.getsize(path) <= MAX_BYTES:
            return
        with open(path + ".lock", "a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                return
            if os.path.getsize(path) > MAX_BYTES:
                if os.path.exists(path + ".1"):
                    os.replace(path + ".1", path + ".2")
                os.replace(path, path + ".1")
    except OSError:
        pass
