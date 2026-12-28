"""numpy's OpenBLAS reserves memory for every CPU thread unless it is told otherwise before it loads."""
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Prints OPENBLAS_NUM_THREADS as it was at the moment numpy was first asked for.
PROBE = """
import importlib, os, sys
class Watch:
    def find_spec(self, name, path=None, target=None):
        if name == "numpy" and not seen:
            seen.append(os.environ.get("OPENBLAS_NUM_THREADS"))
seen = []
sys.meta_path.insert(0, Watch())
importlib.import_module(sys.argv[1])
print(seen[0] if seen else "numpy was never imported")
"""


def threads_when_numpy_loads(module: str, **env: str) -> str:
    clean = {k: v for k, v in os.environ.items() if k != "OPENBLAS_NUM_THREADS"}
    p = subprocess.run([sys.executable, "-B", "-c", PROBE, module], cwd=ROOT, env={**clean, **env},
                       capture_output=True, text=True, timeout=60)
    if p.returncode:
        raise AssertionError(p.stderr)
    return p.stdout.strip()


class NumpyMemory(unittest.TestCase):
    def test_both_entry_points_limit_openblas_before_numpy_loads(self):
        for module in ("openshaker.gui", "openshaker.__main__"):
            with self.subTest(module):
                self.assertEqual(threads_when_numpy_loads(module), "1")

    def test_a_value_the_user_set_wins(self):
        self.assertEqual(threads_when_numpy_loads("openshaker.gui", OPENBLAS_NUM_THREADS="4"), "4")

    def test_the_calibration_tools_keep_every_core(self):
        self.assertEqual(threads_when_numpy_loads("openshaker.fit"), "None")


if __name__ == "__main__":
    unittest.main()
