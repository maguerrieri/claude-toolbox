"""Offline host fixtures. Only temporary homes, including the Claude decoy."""
import concurrent.futures
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/ledger.sh"


class Ledger(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)

    def call(self, *args, thread="parent", environment="local", actor="foreground",
             grant="write", runtime=None, original=None, provider="codex",
             transitions=None, task="task", body="answer", ok=True, legacy=False):
        env = dict(PATH=os.environ["PATH"], HOME=str(self.home),
                   CLAUDE_CODE_SESSION_ID="decoy", CLAUDE_SESSION_LEDGER_DIR=str(self.home / "decoy"))
        if runtime != "":
            env["T3CODE_THREAD_ID"] = thread if runtime is None else runtime
        current = dict(environmentId=environment, threadId=thread, actor=actor, access=grant,
                       provider=provider, parentThreadId=None, taskId=None)
        if actor == "delegated":
            current.update(parentThreadId="parent", taskId=task)
        facts = dict(original={**current, **(original or {})}, current=current,
                     operation=args[0], providerTransitions=[] if transitions is None else transitions)
        prefix = [] if legacy else ["t3", json.dumps(facts)]
        result = subprocess.run(["bash", str(SCRIPT), *prefix, *args], cwd=self.home,
                                env=env, input="Why: disposable\n" + body + "\n",
                                capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        self.assertFalse((self.home / "decoy").exists())
        return result.stdout.strip()

    def test_resume(self):
        # New processes share the address across authorized provider changes.
        self.assertEqual(self.call("add-decision", "item-1"), "d1")
        self.assertEqual(self.call("add-need", "item-2", "--ref", "O/R#2"), "n1")
        listing = self.call("list", grant="read")
        self.assertIn("Open needs (1)", listing)
        self.assertIn("Decisions (1)", listing)
        switch = dict(provider="claude", original=dict(provider="codex"))
        self.call("resolve", "n1", **switch, ok=False)
        change = {"from": "codex", "to": "claude", "authorized": True}
        for invalid in [True, [dict(change, authorized=False)], [dict(change, to="other")],
                        [dict(change, **{"from": "other"})]]:
            self.call("list", **switch, transitions=invalid, ok=False)
        switch["transitions"] = [change]
        self.call("resolve", "n1", **switch, grant="read", ok=False)
        self.call("resolve", "n1", **switch, runtime="fork", ok=False)
        self.assertEqual(self.call("list", **switch), listing)
        self.call("resolve", "n1", **switch)
        self.call("resolve", "n1", **switch)
        self.assertEqual(self.call("add-need", "item-2", "--ref", "o/r#2", **switch), "n1")
        self.call("add-decision", "item-2", **switch, ok=False)
        self.call("add-need", "item-2", body="changed", **switch, ok=False)
        self.call("add-need", "item-2", **switch, ok=False)
        back = {"from": "claude", "to": "codex", "authorized": True}
        self.call("list", transitions=[change, dict(back, authorized=False)], ok=False)
        listing = self.call("list", transitions=[change, back])
        self.assertNotIn("Open needs", listing)
        self.assertIn("Resolved needs (1)", listing)
        self.assertEqual(len(list(self.home.rglob("*.jsonl"))), 1)

    def test_separation(self):
        self.call("add-need", "same", body="private")
        for kwargs in [dict(thread="fork"), dict(environment="other"),
                       dict(thread="thread:delegated-task:command%3Achild", actor="delegated")]:
            self.assertNotIn("private", self.call("list", **kwargs))
            self.assertEqual(self.call("add-need", "same", **kwargs), "n1")
            self.call("resolve", "n1", **kwargs)
        self.assertIn("Open needs (1)", self.call("list"))
        for file in self.home.rglob("*.jsonl"):
            self.assertEqual(file.stat().st_mode & 0o777, 0o600)
            self.assertEqual(file.parent.stat().st_mode & 0o777, 0o700)

    def test_refusal(self):
        for kwargs in [dict(runtime=""), dict(runtime="child"), dict(environment=""),
                       dict(thread=""), dict(environment="bad\n"), dict(actor="helper"),
                       dict(actor="unknown"), dict(original=dict(environmentId="other")),
                       dict(original=dict(threadId="other")), dict(original=dict(access="read")),
                       dict(actor="delegated", thread="child", original=dict(taskId="other")),
                       dict(actor="delegated", thread="child", original=dict(parentThreadId="other")),
                       dict(actor="delegated"), dict(grant="read"), dict(grant="unknown")]:
            self.call("add-need", "item", ok=False, **kwargs)
        self.call("list", runtime="fork", ok=False)
        self.call("list", legacy=True, ok=False)
        self.call("add-need", legacy=True, ok=False)
        self.call("add-need", ok=False)
        self.call("resolve", "--ref", "a/b#1", ok=False)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_binding_survives_new_claims(self):
        self.call("add-need", "first", actor="delegated", thread="child")
        self.call("list", thread="child", ok=False)
        self.call("list", thread="child", actor="delegated", task="reassigned", ok=False)
        self.call("add-need", "next", thread="child", ok=False)
        self.call("resolve", "n1", thread="child", actor="delegated", provider="claude", ok=False)
        self.assertIn("Open needs", self.call("list", actor="delegated", thread="child"))

    def test_inherited_marker_and_clean_standalone_launch(self):
        env = dict(PATH=os.environ["PATH"], HOME=str(self.home), CLAUDE_CODE_SESSION_ID="standalone")
        for marker in ["parent", ""]:
            for command in ("list", "add-need"):
                result = subprocess.run(["bash", str(SCRIPT), command], capture_output=True,
                                        env=dict(env, T3CODE_THREAD_ID=marker),
                                        input="Why: test\nprivate\n", text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("standalone", result.stderr)
        self.assertEqual(list(self.home.iterdir()), [])
        result = subprocess.run(["bash", str(SCRIPT), "add-need"], capture_output=True,
                                env=env, input="Why: test\nprivate\n", text=True, check=True)
        self.assertEqual(result.stdout, "n1\n")
        self.assertTrue((self.home / ".claude/session-ledger/standalone.jsonl").is_file())

    def test_required_foreground_fields_and_standalone_usage(self):
        env = dict(PATH=os.environ["PATH"], HOME=str(self.home))
        result = subprocess.run(["bash", str(SCRIPT), "list", "extra"], capture_output=True,
                                env=env, text=True)
        self.assertIn("usage:", result.stderr)
        env["T3CODE_THREAD_ID"] = "parent"
        current = dict(environmentId="local", threadId="parent", actor="foreground", access="read",
                       provider="codex", parentThreadId=None, taskId=None)
        for missing in current:
            facts = dict(original=current, current={k: v for k, v in current.items() if k != missing},
                         operation="list", providerTransitions=[])
            result = subprocess.run(["bash", str(SCRIPT), "t3", json.dumps(facts), "list"],
                                    env=env, text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0, missing)
            self.assertEqual(result.stdout, "")

    def test_empty_file_stops_recovery(self):
        self.call("add-need", "event")
        file = next(self.home.rglob("*.jsonl"))
        file.write_text("")
        self.call("list", ok=False)
        self.call("add-need", "other", ok=False)
        self.assertEqual(file.read_text(), "")

    def test_private_directory(self):
        directory = self.home / ".t3-session-ledger"
        directory.mkdir()
        directory.chmod(0o755)
        self.call("add-need", "event", ok=False)
        directory.chmod(0o700)
        (directory / ".lock").symlink_to(self.home / "target")
        self.call("add-need", "event", ok=False)
        self.assertFalse((self.home / "target").exists())

    def test_race(self):
        with concurrent.futures.ThreadPoolExecutor(8) as workers:
            ids = list(workers.map(lambda i: self.call("add-need", str(i)), list(range(8)) * 2))
        self.assertEqual(ids[:8], ids[8:])
        self.assertEqual(len(set(ids)), 8)
        self.assertIn("Open needs (8)", self.call("list"))


if __name__ == "__main__":
    unittest.main()
