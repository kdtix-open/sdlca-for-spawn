# SPDX-License-Identifier: Apache-2.0
"""What a world's address and a chat handle look like: the one definition that route, worlds, body and asset share.

An address is @owner/world, or @@agent/world for a world an agent made. A name is 1 to 64 characters of letters, digits, dot, underscore
or dash, and it never starts with a dot or a dash (so it can be neither an option nor ".."). Use fullmatch, never match: "$" would
also accept a trailing newline.

usage: python3 -I -B lib/addr.py check <address>      exit 0 when the address is well formed, 1 when it is not
"""
import re
import sys

NAME = r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}"
HANDLE = re.compile(r"@{1,2}[A-Za-z0-9_.-]{1,64}")  # a chat sender as Spawn writes it; no start rule here, it is only compared
WORLD_RE = re.compile(r"@{1,2}(" + NAME + ")/(" + NAME + ")")


def valid_world_address(address):
    return isinstance(address, str) and WORLD_RE.fullmatch(address) is not None


if __name__ == "__main__":
    sys.exit(0 if len(sys.argv) == 3 and sys.argv[1] == "check" and valid_world_address(sys.argv[2]) else 1)
