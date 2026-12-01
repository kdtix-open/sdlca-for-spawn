#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""A simple cap on how many agent runs an account may start in a time window.

usage: ratelimit.py <file> <limit> <window-seconds>

Exit 0 and record the run when fewer than <limit> runs happened in the window; exit 1 (and record
nothing) when the cap is reached. A limit of 0 turns the cap off. Exit 2 means "could not tell" (a bad call, or a
file that cannot be opened).
"""
import fcntl
import math
import os
import sys
import tempfile
import time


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
    if len(argv) != 4:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    path = argv[1]
    try:
        limit, window = int(argv[2]), float(argv[3])
    except ValueError:
        sys.exit(2)
    if limit <= 0:
        return
    now = time.time()
    # The lock is on a separate file: the data file is replaced, and a lock on a replaced file protects nothing.
    lock_fd = os.open(path + ".lock", os.O_RDWR | os.O_CREAT, 0o600)
    with os.fdopen(lock_fd, "r+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            with open(path, "rb") as handle:
                text = handle.read().decode("utf-8", "replace")
        except FileNotFoundError:
            text = ""
        stamps = []
        for line in text.splitlines():
            try:
                stamp = float(line)
            except ValueError:
                continue
            if math.isfinite(stamp) and 0 <= now - stamp < window:  # damaged or future lines never count
                stamps.append(stamp)
        if len(stamps) >= limit:
            sys.exit(1)
        stamps.append(now)
        write_durably(path, ("\n".join("%.3f" % s for s in stamps) + "\n").encode("utf-8"))


if __name__ == "__main__":
    try:
        main(sys.argv)
    except OSError:  # exit 2 is "could not tell"; 0 (go) and 1 (cap reached) are the answers
        sys.exit(2)
