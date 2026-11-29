#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Remember which inbox events were already handled, so a replay after a restart does not run them twice.

usage:
  dedupe.py seen <file> <event-id>    exit 0 if the id is recorded, 1 if not
  dedupe.py add  <file> <event-id>    record it (the newest 500 ids are kept)

Exit 2 means "could not tell" (a bad call, or a file that cannot be opened); a caller should treat that as "not seen".
"""
import fcntl
import os
import re
import sys
import tempfile

KEEP = 500
EVENT_ID = re.compile(r"[A-Za-z0-9_-]{1,80}")


def read_ids(handle):
    handle.seek(0)
    return [line.strip() for line in handle.read().decode("utf-8", "replace").splitlines() if line.strip()]


def write_durably(path, data):
    """Replace path with data through a temp file in the same folder, so a power cut leaves the old file or the new one."""
    folder = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".state.")
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def main(argv):
    if len(argv) != 4 or argv[1] not in ("seen", "add") or not EVENT_ID.fullmatch(argv[3]):
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    mode, path, event_id = argv[1:]
    # The lock is on a separate file: the data file is replaced, and a lock on a replaced file protects nothing.
    lock_fd = os.open(path + ".lock", os.O_RDWR | os.O_CREAT, 0o600)
    with os.fdopen(lock_fd, "r+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            with open(path, "rb") as handle:
                ids = read_ids(handle)
        except FileNotFoundError:
            ids = []
        if mode == "seen":
            sys.exit(0 if event_id in ids else 1)
        if event_id not in ids:
            ids.append(event_id)
        write_durably(path, ("\n".join(ids[-KEEP:]) + "\n").encode("utf-8"))


if __name__ == "__main__":
    try:
        main(sys.argv)
    except OSError:  # exit 2 is "could not tell"; 0 and 1 are the answers
        sys.exit(2)
