#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Every Python file in the kit must parse as Python 3.9 syntax (docs/getting-started.md says we aim for 3.9 or newer; CI runs 3.12 and
the maintainers' machine 3.14), so a newer-only construct (match statements, the `except*` form, parenthesized context managers
spanning lines) fails here and not on a user's older machine. This checks syntax only; it cannot see a newer library call."""
import ast
import glob
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

FLOOR = (3, 9)


def python_files():
    found = glob.glob(os.path.join(ROOT, "lib", "*.py")) + glob.glob(os.path.join(ROOT, "tests", "*.py")) + glob.glob(os.path.join(ROOT, "scripts", "*.py"))
    for name in ("sdlca-say", "sdlca-worlds", "sdlca-allow", "sdlca-trace", "sdlca-replay", "sdlca-status", "sdlca-maint"):
        path = os.path.join(ROOT, "bin", name)
        if os.path.exists(path):
            with open(path, "rb") as handle:
                if b"python" in handle.readline():
                    found.append(path)
    return sorted(found)


class PythonFloor(unittest.TestCase):
    def test_there_are_files_to_check(self):
        self.assertGreater(len(python_files()), 20)

    def test_every_file_parses_with_the_floor_grammar(self):
        for path in python_files():
            with self.subTest(file=os.path.relpath(path, ROOT)):
                with open(path, encoding="utf-8") as handle:
                    source = handle.read()
                ast.parse(source, path, feature_version=FLOOR)

    def test_the_check_catches_newer_syntax(self):
        with self.assertRaises(SyntaxError):
            ast.parse("match x:\n    case 1:\n        pass\n", "probe", feature_version=FLOOR)


if __name__ == "__main__":
    unittest.main()
