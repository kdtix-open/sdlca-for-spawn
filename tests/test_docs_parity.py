#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Docs against code, so the pages cannot drift quietly again. Every SDLCA_* variable that bin/ or lib/ names must appear in
docs/configuration.md, and every command in bin/ must appear in docs/architecture.md and in docs/contributing/development.md or
docs/README.md. A name that is deliberately undocumented goes on the reviewed list below, with a reason."""
import glob
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

# Names the code mentions that are not settings anyone sets. Each needs a reason; add to this list only after a person reviews it.
INTERNAL = {
    "SDLCA_TRACE_",  # a prefix in a comment or a string, not a variable
}


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as handle:
        return handle.read()


def code_variables():
    found = set()
    for path in glob.glob(os.path.join(ROOT, "bin", "*")) + glob.glob(os.path.join(ROOT, "lib", "*")):
        if os.path.isdir(path) or path.endswith(".pyc"):
            continue
        with open(path, encoding="utf-8", errors="replace") as handle:
            found.update(re.findall(r"\bSDLCA_[A-Z0-9_]+", handle.read()))
    return found - INTERNAL


class DocsParityTests(unittest.TestCase):
    def test_every_variable_is_in_configuration(self):
        text = read("docs/configuration.md")
        missing = sorted(name for name in code_variables() if name not in text)
        self.assertEqual(missing, [], "variables read in bin/ or lib/ but absent from docs/configuration.md: %s" % ", ".join(missing))

    def test_every_command_is_in_architecture_and_an_index(self):
        architecture = read("docs/architecture.md")
        indexes = read("docs/contributing/development.md") + read("docs/README.md") + read("README.md") + read("docs/operations.md")
        for path in sorted(glob.glob(os.path.join(ROOT, "bin", "sdlca-*"))):
            name = os.path.basename(path)
            with self.subTest(command=name):
                self.assertIn(name, architecture, "%s is not named in docs/architecture.md" % name)
                self.assertIn(name, indexes, "%s is named in no index page" % name)

    def test_camera_control_is_not_planned(self):
        # Camera aiming shipped (see CHANGELOG.md), so the roadmap must not list it as planned again.
        roadmap = read("docs/community/roadmap.md")
        for line in roadmap.splitlines():
            if line.startswith("|") and "(planned)" in line:
                self.assertNotIn("Camera control", line, "camera control is built; it must not be a planned row")


if __name__ == "__main__":
    unittest.main()
