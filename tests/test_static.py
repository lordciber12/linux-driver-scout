import ast
import os
import unittest

PKG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "driver_scout")
BANNED_IMPORTS = {"socket", "urllib", "http", "subprocess", "requests", "ftplib",
                  "smtplib", "telnetlib", "ssl", "multiprocessing", "ctypes", "pty"}
BANNED_OS_CALLS = {"system", "popen", "fork", "execv", "execve", "execvp", "execl",
                   "spawnl", "spawnv", "posix_spawn", "startfile"}


class StaticScanTests(unittest.TestCase):
    def test_no_network_or_process_spawning(self):
        files = [f for f in os.listdir(PKG) if f.endswith(".py")]
        self.assertTrue(files)
        for name in files:
            with open(os.path.join(PKG, name)) as handle:
                tree = ast.parse(handle.read(), name)
            for node in ast.walk(tree):
                modules = []
                if isinstance(node, ast.Import):
                    modules = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    modules = [node.module]
                for module in modules:
                    self.assertNotIn(module.split(".")[0], BANNED_IMPORTS, name)
                if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                    if node.value.id == "os":
                        self.assertNotIn(node.attr, BANNED_OS_CALLS, name)


if __name__ == "__main__":
    unittest.main()
