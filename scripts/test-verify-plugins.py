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
        root = Path(tmp.name).resolve()
        self.home = root / "home"
        self.work = root / "empty"
        for folder in (self.home, self.work, root / "tmp"):
            folder.mkdir()
        self.env = dict(HOME=str(self.home), CODEX_HOME=str(self.home / ".codex"),
                        CLAUDE_CONFIG_DIR=str(self.home / ".claude"), TMPDIR=str(root / "tmp"),
                        PATH=os.environ["PATH"] if LIVE else str(self.home))
        (self.home / ".codex").mkdir()
        self.market = root / "market place"
        for folder in [".claude-plugin", *("plugins/" + name for name in NAMES)]:
            shutil.copytree(ROOT / folder, self.market / folder)

    def invoke(self, *args, ok=True):
        result = subprocess.run([sys.executable, VERIFY, *args], cwd=self.work, env=self.env,
                                text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(result.returncode, 0 if ok else 1, result.stdout)
        return result.stdout

    def install(self, host):
        if LIVE:
            def plugin(*args):
                subprocess.run([host, "plugin", *args], cwd=self.work, env=self.env,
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
import os
import sys
from pathlib import Path
key = {"claude": "CLAUDE_CONFIG_DIR", "codex": "CODEX_HOME"}.get(Path(sys.argv[0]).name)
if key and "EXPECTED_CONFIG" in os.environ:
    assert os.environ.get(key) == (os.environ["EXPECTED_CONFIG"] or None)
assert sys.argv[1:] == ["plugin", "list", "--json"]
if "FAIL_STDERR" in os.environ:
    print(os.environ["FAIL_STDERR"], file=sys.stderr)
    print("stdout diagnostic")
    sys.exit(2)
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
                native = name in ("ticket-workflow", "conventions")
                row.update(name=name, path=str(dest),
                           skills=[f.parent.name for f in src.glob("skills/*/SKILL.md")],
                           source="antigravity" if native else "claude-code")
                if name == "ticket-workflow":
                    row["hooks"] = [name]
            rows.append(row)
        exe.with_suffix(".json").write_text(json.dumps({"installed": rows} if host == "codex" else rows))

    def test_claude(self):
        self.check_layout("claude")

    def test_codex(self):
        self.check_layout("codex")

    def test_agy(self):
        self.check_layout("agy")

    def check_layout(self, host):
        if LIVE and not shutil.which(host):
            self.skipTest(f"{host} unavailable")
        self.install(host)
        self.assertIn("ticket-workflow", self.invoke(host))
        base = self.home / (".gemini/config/plugins" if host == "agy" else
                            "." + host + "/plugins/cache/" + MARKET)
        if host == "agy":
            # Native packaging must preserve the whole tree without a generated root manifest.
            def files(folder):
                return {f.relative_to(folder): f.read_bytes() for f in folder.rglob("*") if f.is_file()}

            self.assertEqual(files(ROOT / "plugins/conventions"), files(base / "conventions"))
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
    def test_inventory_format(self):
        for host in ("claude", "codex", "agy"):
            self.install(host)
            file = self.home / (host + ".json")
            cases = ["not JSON", "null", "[]" if host == "codex" else "{}"]
            if host == "codex":
                cases.append('{"installed": {}}')
            for payload in cases:
                with self.subTest(host=host, payload=payload):
                    file.write_text(payload)
                    output = self.invoke(host, ok=False)
                    self.assertIn(f"{host}: unsupported inventory format", output)
                    self.assertNotIn("Traceback", output)

    @unittest.skipIf(LIVE, "synthetic inventory")
    def test_missing_fields(self):
        for host, field in (("claude", "installPath"), ("codex", "installed"), ("agy", "path")):
            self.install(host)
            file = self.home / (host + ".json")
            data = json.loads(file.read_text())
            rows = data["installed"] if host == "codex" else data
            del rows[0][field]
            file.write_text(json.dumps(data))
            self.assertIn(f"{host}: missing inventory field '{field}'", self.invoke(host, ok=False))

    @unittest.skipIf(LIVE, "synthetic CLI failure")
    def test_cli_diagnostics(self):
        self.install("codex")
        self.env["FAIL_STDERR"] = "   "
        self.assertIn("stdout diagnostic", self.invoke("codex", ok=False))
        self.env["FAIL_STDERR"] = "stderr diagnostic"
        output = self.invoke("codex", ok=False)
        self.assertIn("stderr diagnostic", output)
        self.assertNotIn("stdout diagnostic", output)

    @unittest.skipIf(LIVE, "synthetic inventory")
    def test_bad_inventory(self):
        self.install("claude")
        self.install("codex")
        file = self.home / "claude.json"
        rows = json.loads(file.read_text())
        project = dict(rows[0], scope="project")
        file.write_text(json.dumps(rows + [project]))
        self.invoke("claude")
        for data, reason in (([project] + rows[1:], "found project"),
                             (rows[1:], "missing ticket-workflow"), (rows + rows, "duplicate"),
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
        file.write_text(json.dumps([{**r, "source": "claude-code"} if r["name"] == "conventions"
                                    else r for r in rows]))
        self.assertIn("conventions needs a native", self.invoke("agy", ok=False))
        for key, value, reason in (("hooks", None, "native"), ("hooks", "ticket-workflow", "native"),
                                   ("skills", [1, "x"], "skills"), ("skills", [], "skills")):
            file.write_text(json.dumps([{**rows[0], key: value}] + rows[1:]))
            self.assertIn(reason, self.invoke("agy", ok=False))
        rows[0]["hooks"] = []
        file.write_text(json.dumps(rows))
        self.assertIn("native", self.invoke("agy", ok=False))
        rows[0]["hooks"] = ["ticket-workflow"]
        rows[0]["source"] = "claude-code"
        file.write_text(json.dumps(rows))
        self.assertIn("native", self.invoke("agy", ok=False))

    @unittest.skipIf(LIVE, "synthetic inventory")
    def test_config_paths(self):
        for host, key in (("codex", "CODEX_HOME"), ("claude", "CLAUDE_CONFIG_DIR")):
            self.install(host)
            for value in ("../home/." + host, "~/." + host, ""):
                self.env[key] = value
                self.env["EXPECTED_CONFIG"] = str(self.home / ("." + host)) if value else ""
                self.invoke(host)

    @unittest.skipIf(LIVE, "synthetic inventory")
    def test_direct_manifest(self):
        self.install("claude")
        file = self.home / "claude.json"
        rows = json.loads(file.read_text())
        direct = Path(rows[0]["readFromFolder"])
        rows[0]["folderVersion"] = "0.0.1"
        file.write_text(json.dumps(rows))
        self.assertIn("0.0.1", self.invoke("claude", ok=False))
        del rows[0]["folderVersion"]
        file.write_text(json.dumps(rows + [{}]))
        self.assertIn(str(direct), self.invoke("claude"))
        manifest = direct / ".claude-plugin/plugin.json"
        manifest.write_text(json.dumps(dict(json.loads(manifest.read_text()), version="0.0.2")))
        self.assertIn("0.0.2", self.invoke("claude", ok=False))
        del rows[0]["readFromFolder"]
        file.write_text(json.dumps(rows))
        self.invoke("claude")

    @unittest.skipIf(LIVE, "synthetic inventory")
    def test_codex_uninstalled(self):
        self.install("codex")
        file = self.home / "codex.json"
        data = json.loads(file.read_text())
        data["installed"][0]["installed"] = False
        file.write_text(json.dumps(data))
        self.assertIn("not installed", self.invoke("codex", ok=False))

    @unittest.skipIf(LIVE, "synthetic inventory")
    def test_executable_bit(self):
        self.install("codex")
        script = next((self.home / ".codex").rglob("role-marker.sh"))
        script.chmod(0o644 if script.stat().st_mode & 0o111 else 0o755)
        self.assertIn("executable permission", self.invoke("codex", ok=False))


if __name__ == "__main__":
    unittest.main()
