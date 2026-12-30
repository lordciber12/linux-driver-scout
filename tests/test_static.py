import ast
import os
import re
import unittest

PKG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "driver_scout")
BANNED_IMPORTS = {"socket", "http", "requests", "ftplib", "smtplib", "telnetlib", "ssl",
                  "multiprocessing", "ctypes", "pty", "asyncio", "xmlrpc", "imaplib", "poplib"}
# Only safe_exec.py may start processes.
SPAWN_IMPORTS = {"subprocess"}
SPAWN_MODULE = "safe_exec.py"
ESCALATION = re.compile(r"\b(sudo|pkexec|doas|run0)\b")
BANNED_CALLS = {"eval", "exec", "__import__", "compile"}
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
                    top = module.split(".")[0]
                    self.assertNotIn(top, BANNED_IMPORTS, name)
                    if name != SPAWN_MODULE:
                        self.assertNotIn(top, SPAWN_IMPORTS, name)
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                    self.assertNotIn(node.func.id, BANNED_CALLS, name)
                if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                    if node.value.id == "os":
                        self.assertNotIn(node.attr, BANNED_OS_CALLS, name)

    def test_urllib_only_for_url_parsing(self):
        for name in os.listdir(PKG):
            if not name.endswith(".py"):
                continue
            with open(os.path.join(PKG, name)) as handle:
                tree = ast.parse(handle.read(), name)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotEqual(alias.name.split(".")[0], "urllib", name)
                elif isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == "urllib":
                    self.assertEqual(node.module, "urllib.parse", name)

    def test_no_privilege_escalation_text_outside_safe_exec(self):
        for name in os.listdir(PKG):
            if not name.endswith(".py") or name == SPAWN_MODULE:
                continue
            with open(os.path.join(PKG, name)) as handle:
                tree = ast.parse(handle.read(), name)
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    self.assertIsNone(ESCALATION.search(node.value), name)

    def test_safe_exec_never_lists_escalation(self):
        from driver_scout import safe_exec
        for word in ("sudo", "pkexec", "doas", "su", "run0"):
            self.assertNotIn(word, safe_exec.ALLOWED)

    def test_only_safe_exec_spawns(self):
        spawners = []
        for name in os.listdir(PKG):
            if name.endswith(".py"):
                with open(os.path.join(PKG, name)) as handle:
                    if re.search(r"^\s*(import|from)\s+subprocess", handle.read(), re.M):
                        spawners.append(name)
        self.assertEqual(spawners, [SPAWN_MODULE])

    def test_shell_false_in_safe_exec(self):
        with open(os.path.join(PKG, SPAWN_MODULE)) as handle:
            text = handle.read()
        self.assertIn("shell=False", text)
        self.assertNotIn("shell=True", text)


if __name__ == "__main__":
    unittest.main()
