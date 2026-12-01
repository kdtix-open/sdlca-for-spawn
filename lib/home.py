# SPDX-License-Identifier: Apache-2.0
"""Where the runtime home is and what an account may be called: the one Python copy of facts that lib/common.sh holds for bash.

tests/test_home.py feeds the same names to common.sh valid_account_name and to ACCOUNT_RE, so the two cannot drift apart.
"""
import os
import re

WORD = r"[a-z0-9][a-z0-9_-]{0,63}"
ACCOUNT_PATTERN = WORD + "(?:/" + WORD + ")?"  # one word, or group/name; a name can never point outside accounts/
ACCOUNT_RE = re.compile(ACCOUNT_PATTERN + r"\Z")  # use .match(): \Z, unlike "$", refuses a trailing newline (as bash does)


def spawn_home():
    """$SDLCA_SPAWN_HOME, or ~/.sdlca/spawn when it is unset or empty (the same rule as lib/common.sh)."""
    return os.environ.get("SDLCA_SPAWN_HOME") or os.path.expanduser("~/.sdlca/spawn")


def valid_account(name):
    return isinstance(name, str) and ACCOUNT_RE.match(name) is not None
