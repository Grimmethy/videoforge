"""A VideoForge test file can be run by its path from the repo root (2026-11-09): `python -m unittest test/test_x.py` turns the path into the module name
`test.test_x`, and while test/ had no __init__.py Python's built-in `test` package (CPython's own regression tests) shadowed this folder, so that form could
not import ANY test file here ('No module named test.test_x'). The Needs-Work worker's per-file check runs exactly that form, so every branch that added a
Python test file got needs-work. test/__init__.py makes the folder importable; these tests run the real command as a subprocess. The documented
`discover -s test -p 'test_*.py'` keeps working. No ComfyUI, no GPU, no network."""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def unittest_run(*args):
    return subprocess.run([sys.executable, "-W", "ignore", "-m", "unittest", *args], cwd=ROOT, capture_output=True, text=True, timeout=240)


class RunByPathTest(unittest.TestCase):
    def test_the_test_folder_is_a_package(self):
        self.assertTrue(os.path.isfile(os.path.join(HERE, "__init__.py")), "test/__init__.py is what stops the built-in `test` package from shadowing this folder")

    def test_a_test_file_runs_by_its_path_from_the_repo_root(self):
        for path in ("test/test_workflows.py", "test/test_orientation.py"):
            r = unittest_run(path)
            self.assertEqual(r.returncode, 0, "%s\n%s" % (path, r.stderr[-600:]))
            self.assertRegex(r.stderr, r"(?m)^OK\b", path)

    def test_a_test_module_runs_by_its_dotted_name_from_the_repo_root(self):
        r = unittest_run("test.test_workflows")
        self.assertEqual(r.returncode, 0, r.stderr[-600:])
        self.assertRegex(r.stderr, r"(?m)^OK\b")

    def test_the_documented_discovery_still_finds_and_runs_tests(self):
        r = unittest_run("discover", "-s", "test", "-p", "test_workflows.py")      # one file, so this test never discovers itself
        self.assertEqual(r.returncode, 0, r.stderr[-600:])
        self.assertRegex(r.stderr, r"Ran [1-9]\d* tests?")


if __name__ == "__main__":
    unittest.main()
