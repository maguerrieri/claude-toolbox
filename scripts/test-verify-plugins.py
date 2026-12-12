"""Test native inventory checks offline or install in disposable homes with --live."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
VERIFY = ROOT / "scripts/verify-plugins.py"
MARKET = "maguerrieri-toolbox"
NAMES = ("ticket-workflow", "spawn", "conventions")
LIVE = "--live" in sys.argv
if LIVE:
    sys.argv.remove("--live")


class Verify(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.env = dict(HOME=str(self.home), CODEX_HOME=str(self.home / ".codex"),
                        CLAUDE_CONFIG_DIR=str(self.home / ".claude"), TMPDIR=str(self.home),
                        PATH=os.environ["PATH"] if LIVE else str(self.home))
        (self.home / ".codex").mkdir()
        self.market = self.home / "market place"
        for folder in [".claude-plugin", *("plugins/" + name for name in NAMES)]:
            shutil.copytree(ROOT / folder, self.market / folder)

    def invoke(self, *args, ok=True):
        result = subprocess.run([sys.executable, VERIFY, *args], cwd=self.home, env=self.env,
                                text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(result.returncode, 0 if ok else 1, result.stdout)
        return result.stdout

    def install(self, host):
        if LIVE:
            def plugin(*args):
                subprocess.run([host, "plugin", *args], cwd=self.home, env=self.env,
                               timeout=60, check=True, stdin=subprocess.DEVNULL)
            if host != "agy":
                plugin("marketplace", "add", str(self.market))
            for name in NAMES:
                if host == "agy":
                    plugin("install", str(self.market / "plugins" / name))
                elif host == "codex":
                    plugin("add", name + "@" + MARKET)
                elif name != "spawn":
                    plugin("install", name + "@" + MARKET)
            return
        exe = self.home / host
        exe.write_text("#!" + sys.executable + "\n" + """
import sys
from pathlib import Path
assert sys.argv[1:] == ["plugin", "list", "--json"]
print(Path(sys.argv[0]).with_suffix(".json").read_text())
""")
        exe.chmod(0o755)
        rows = []
        for name in NAMES:
            src = self.market / "plugins" / name
            version = json.loads((src / ".claude-plugin/plugin.json").read_text())["version"]
            dest = (self.home / ".gemini/config/plugins" / name if host == "agy" else
                    self.home / ("." + host) / "plugins/cache" / MARKET / name / version)
            shutil.copytree(src, dest)
            key = name + "@" + MARKET
            # Trimmed native inventory fields. Keep the three schemas distinct.
            row = dict(enabled=True, version=version)
            if host == "claude":
                row.update(id=key, scope="user", installPath=str(dest), readFromFolder=str(src),
                           folderVersion=version)
            elif host == "codex":
                row.update(pluginId=key, installed=True)
            else:
                native = name == "ticket-workflow"
                row.update(name=name, path=str(dest), hooks=[name] if native else [],
                           source="antigravity" if native else "claude-code")
            rows.append(row)
        exe.with_suffix(".json").write_text(json.dumps({"installed": rows} if host == "codex" else rows))

    def test_native_layout(self):
        for host in ("claude", "codex", "agy"):
            with self.subTest(host=host):
                if LIVE and not shutil.which(host):
                    self.skipTest(f"{host} unavailable")
                self.install(host)
                self.assertIn("ticket-workflow", self.invoke(host))
                base = self.home / (".gemini/config/plugins" if host == "agy" else
                                    "." + host + "/plugins/cache/" + MARKET)
                resource = next(base.glob("ticket-workflow/**/trackers/github.md"))
                self.assertIn(self.home, resource.resolve().parents)
                if host == "claude":
                    direct = self.market / "plugins/ticket-workflow/skills/ticket-workflow/trackers/github.md"
                    original = direct.read_bytes()
                    direct.write_text("changed source")
                    try:
                        self.assertIn(str(direct), self.invoke(host, ok=False))
                    finally:
                        direct.write_bytes(original)
                resource.write_text("stale")
                self.assertIn("github.md", self.invoke(host, ok=False))

    @unittest.skipIf(LIVE, "synthetic inventory")
    def test_bad_inventory(self):
        self.install("claude")
        self.install("codex")
        file = self.home / "claude.json"
        rows = json.loads(file.read_text())
        for data, reason in ((rows[1:], "missing"), (rows + rows, "duplicate"),
                             ([dict(rows[0], enabled=False)] + rows[1:], "disabled"),
                             ([dict(rows[0], version="old")] + rows[1:], "version")):
            file.write_text(json.dumps(data))
            output = self.invoke("claude", "codex", ok=False)
            self.assertIn(reason, output)
            self.assertRegex(output, r"codex conventions [^ ]+ OK at")

    @unittest.skipIf(LIVE, "synthetic inventory")
    def test_imported_workflow(self):
        self.install("agy")
        file = self.home / "agy.json"
        rows = json.loads(file.read_text())
        rows[0]["hooks"] = []
        file.write_text(json.dumps(rows))
        self.assertIn("native", self.invoke("agy", ok=False))
        rows[0]["hooks"] = ["ticket-workflow"]
        rows[0]["source"] = "claude-code"
        file.write_text(json.dumps(rows))
        self.assertIn("native", self.invoke("agy", ok=False))

    @unittest.skipIf(LIVE, "synthetic inventory")
    def test_executable_bit(self):
        self.install("codex")
        script = next((self.home / ".codex").rglob("role-marker.sh"))
        script.chmod(0o644 if script.stat().st_mode & 0o111 else 0o755)
        self.assertIn("executable permission", self.invoke("codex", ok=False))


if __name__ == "__main__":
    unittest.main()
