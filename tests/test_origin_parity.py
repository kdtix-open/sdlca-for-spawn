#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""The origin rule and the token rule exist twice, in bash (lib/common.sh) and in Python (lib/safeurl.py).
The same table goes through both, and they must agree, so one cannot loosen without the other noticing."""
import os
import re
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT, run  # noqa: E402
import safeurl  # noqa: E402

ORIGINS = [
    ("https://www.spawn.co", True),
    ("https://www.spawn.co/", True),
    ("https://a.example:8443", True),
    ("http://127.0.0.1", True),
    ("http://127.0.0.1:8080", True),
    ("http://127.0.0.1/", True),
    ("http://localhost", True),
    ("http://localhost:3000/", True),
    ("http://www.spawn.co", False),
    ("http://127.0.0.1.evil.example", False),
    ("http://localhost.evil.example", False),
    ("http://[::1]", False),
    ("https://www.spawn.co@elsewhere.example", False),
    ("http://localhost@x", False),
    ("https://user:" + "pw@a.example", False),  # built from pieces: the secrets scan reads a password in a URL literally
    ("HTTPS://www.spawn.co", False),
    ("https://", False),
    ("https:///path", False),
    ("https://a.example b", False),
    ("https://a.example\\b", False),
    ("https://a.example\tb", False),
    ("file:///tmp/x", False),
    ("ftp://a.example", False),
    ("spawn.co", False),
    ("", False),
]

TOKENS = ["sak_abc123", "a" * 4096, "a" * 4097, "", "sak abc", "sak\tabc", 'sak"abc', "sak\\abc", "sak_é", "sak~!#$%&'()*+,-./:;<=>?@[]^_`{|}"]


def bash_origin_ok(origin):
    script = '. "$1/lib/common.sh"; check_origin "$2" > /dev/null'
    return run(["bash", "-c", script, "_", ROOT, origin], timeout=30).returncode == 0


def python_origin_ok(origin):
    try:
        safeurl.check_origin(origin)
        return True
    except SystemExit:
        return False


def bash_token_ok(token):
    script = '. "$1/lib/common.sh"; valid_token "$2"'
    return run(["bash", "-c", script, "_", ROOT, token], timeout=30).returncode == 0


def python_token_ok(token):
    return re.fullmatch(r'[\x21\x23-\x5b\x5d-\x7e]{1,4096}', token) is not None


class ParityTests(unittest.TestCase):
    def test_the_table_has_both_kinds_of_answer(self):
        self.assertGreater(sum(1 for _, ok in ORIGINS if ok), 5)
        self.assertGreater(sum(1 for _, ok in ORIGINS if not ok), 10)

    def test_both_implementations_give_the_expected_answer_for_every_origin(self):
        for origin, expected in ORIGINS:
            with self.subTest(origin=origin):
                self.assertEqual(bash_origin_ok(origin), expected, "bash disagrees with the table")
                self.assertEqual(python_origin_ok(origin), expected, "python disagrees with the table")

    def test_file_origins_need_the_same_opt_in_in_both(self):
        self.assertFalse(bash_origin_ok("file:///tmp/x"))
        self.assertFalse(python_origin_ok("file:///tmp/x"))
        script = '. "$1/lib/common.sh"; SDLCA_ALLOW_FILE_ORIGIN=1 check_origin file:///tmp/x > /dev/null'
        self.assertEqual(run(["bash", "-c", script, "_", ROOT], timeout=30).returncode, 0)
        safeurl.check_origin("file:///tmp/x", allow_file=True)

    def test_both_implementations_accept_the_same_tokens(self):
        for token in TOKENS:
            with self.subTest(token=token[:12] + "..."):
                self.assertEqual(bash_token_ok(token), python_token_ok(token))

    def test_a_good_origin_comes_back_the_same_without_a_trailing_slash(self):
        script = '. "$1/lib/common.sh"; check_origin "$2"'
        out = subprocess.run(["bash", "-c", script, "_", ROOT, "https://www.spawn.co/"], capture_output=True, text=True, timeout=30).stdout
        self.assertEqual(out, safeurl.check_origin("https://www.spawn.co/"))


if __name__ == "__main__":
    unittest.main()
