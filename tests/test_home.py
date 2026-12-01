# SPDX-License-Identifier: Apache-2.0
"""The shared definitions (lib/home.py, lib/addr.py) and their bash twin, so they cannot drift apart."""
import os
import unittest

import helpers

import addr  # noqa: E402  (helpers puts lib/ on the path)
import home  # noqa: E402

GOOD = ["a", "alice", "sdlca-for-spawn", "sdlca-for-spawn/alice", "a_b-c1", "0x", "a" * 64]
BAD = ["", "A", "-a", "_a", "a/", "/a", "a/b/c", "a b", "a\n", "../x", "a/../b", "a" * 65, "a//b", "é", "a.b"]


class HomeTests(unittest.TestCase):
    def test_python_and_bash_agree_on_account_names(self):
        for name in GOOD + BAD:
            bash = helpers.run(["bash", "-c", '. "$1/lib/common.sh"; valid_account_name "$2"', "_", helpers.ROOT, name],
                               env={"HOME": os.environ.get("TMPDIR", "/tmp")})
            self.assertEqual(bash.returncode == 0, home.valid_account(name), repr(name))
        self.assertTrue(all(home.valid_account(n) for n in GOOD))
        self.assertFalse(any(home.valid_account(n) for n in BAD))

    def test_the_home_is_the_variable_or_the_default(self):
        old = os.environ.get("SDLCA_SPAWN_HOME")
        try:
            os.environ["SDLCA_SPAWN_HOME"] = "/x/y"
            self.assertEqual(home.spawn_home(), "/x/y")
            os.environ["SDLCA_SPAWN_HOME"] = ""
            self.assertEqual(home.spawn_home(), os.path.expanduser("~/.sdlca/spawn"))
            del os.environ["SDLCA_SPAWN_HOME"]
            self.assertEqual(home.spawn_home(), os.path.expanduser("~/.sdlca/spawn"))
        finally:
            if old is not None:
                os.environ["SDLCA_SPAWN_HOME"] = old


class AddressTests(unittest.TestCase):
    def test_worlds_addresses(self):
        for good in ("@alice/game-1", "@@agent/world", "@a.b/c_d", "@alice/w" + "x" * 63):
            self.assertTrue(addr.valid_world_address(good), good)
        for bad in ("", "alice/game", "@alice", "@alice/", "@/x", "@alice/.hidden", "@alice/-x", "@.a/b", "@../x", "@alice/..", "@alice/a/b",
                    "@alice/game\n", "@@@a/b", "@alice/" + "x" * 65, None):
            self.assertFalse(addr.valid_world_address(bad), repr(bad))

    def test_the_asset_command_uses_the_same_rule(self):
        for address, want in (("@alice/game-1", 0), ("@../x", 1), ("@alice/.x", 1)):
            result = helpers.run(["python3", "-I", "-B", os.path.join(helpers.ROOT, "lib", "addr.py"), "check", address])
            self.assertEqual(result.returncode, want, address)


if __name__ == "__main__":
    unittest.main()
