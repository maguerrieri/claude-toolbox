#!/usr/bin/env python3
"""Tests for check-private-details, each against a throwaway git repo.

The check scans this file too, so no input that it should catch is written
whole here: each is split in two, and Python joins the halves.
"""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().with_name("check-private-details")
EXCEPTIONS = ".github/private-details-exceptions.txt"
UUID = "3f2b9c1e-" "7d4a-4b6f-9c2d-5e8a1b7f3c60"
OWNER = "Ma" "ri Guer" "rieri"
PLUGIN = "plugins/a/.claude-plugin/plugin.json"
MARKETPLACE = ".claude-plugin/marketplace.json"

CAUGHT = [
    ("home-path", "cd /Users/" "pat/Developer"),
    ("home-path", '"/home/' 'pat"'),
    ("home-path", "cmd >/Users/" "pat/log"),
    ("home-path", "cmd>/Users/" "pat/log"),
    ("home-path", r'{"out": "done\n/Users/' r'pat/x"}'),
    ("home-path", "<string>/Users/" "pat/x</string>"),
    ("home-path", "dir=${DIR:-/Users/" "pat/x}"),
    ("home-path", "cc -I/Users/" "pat/include"),
    ("home-path", "cc '-I/Users/" "pat/include'"),
    ("home-path", "-I/Users/" "pat/include"),
    ("home-path", "cd ~p" "at/Developer"),
    ("home-path", "**/Users/" "pat/x**"),
    ("home-path", r'{"cwd": "\/Users\/' r'pat\/x"}'),
    ("home-path", "?p=%2FUsers%2F" "pat%2Fx"),
    ("home-path", "~/.claude/projects/-Users-" "pat-Developer/x"),
    ("session-id", f"--resume {UUID}"),
    ("session-id", f"{UUID.upper()}"),
    ("session-id", f"ledger-{UUID}.jsonl"),
    ("session-id", f"session_{UUID}"),
    # In a link, where the escape before it ends in a hex digit.
    ("session-id", f"https://example.com/r/x?p=c%2F{UUID}%3Fproject"),
    # A real UUID can have one digit four times running.
    ("session-id", "3f2b9c1e-" "7d4a-4b6f-9c2d-5e0000b7f3c6"),
    ("session-id", "https://claude.ai/code/session_" "01Hq7bZt9KcVw3XyRmNpLsDf"),
    ("session-id", "cse_" "01Hq7bZt9KcVw3XyRmNpLsDf"),
    ("session-id", "Environment: env_" "01Hq7bZt9KcVw3XyRmNpLsDf"),
    ("session-id", "thread_" "01Hq7bZt9KcVw3XyRmNpLsDf"),
    ("session-id", "thread mcp:launch:" "3f2b9c1e7d4a4b6f0000"),
    ("session-id", "claude attach " "3f2b9c1e"),
    ("session-id", "claude rm " "3f2b9c1e"),
    ("session-id", "claude --bg -r " "3f2b9c1e"),
    ("session-id", '{"id": "3f2b' '9c1e", "state": "done"}'),
    ("session-id", '"sessionId": "3f2b' '9c1e"'),
    ("session-id", "--session-id 3f2b" "9c1e"),
    ("session-id", "~/.claude/jobs/" "3f2b9c1e/state.json"),
    ("session-id", "started a copy as " "3f2b9c1e."),
    ("session-id", "claude attach " "48291735"),
    ("session-id", "[bg] bg retire " "3f2b9c1e: settled"),
    ("session-id", "a test session (`" "3f2b9c1e`)"),
    ("session-id", "backgrounded · " "3f2b9c1e · app"),
    ("session-id", "subscribed " "3f2b9c1e to o/r#1"),
    ("session-id", "stopped watching " "3f2b9c1e for"),
    ("session-id", "pr-notifier: stopped " "3f2b9c1e's wait"),
    ("session-id", "pr-notifier: " "3f2b9c1e wasn't watched"),
    ("session-id", "claude --bg --resume " "3f2b9c1e"),
    ("session-id", "claude --bg --resume=" "'3f2b9c1e'"),
    ("session-id", 'claude logs ' '"3f2b9c1e"'),
    ("session-id", "resolve n1 --session " "3f2b9c1e"),
    ("session-id", "the child agy-" "3f2b9c1e"),
    ("email", "mail pat@" "corp.com"),
    ("email", r'{"out": "done\npat' r'@corp.com"}'),
    ("email", r"mail \pat\@" r"corp.com"),
    ("email", "_pat@" "corp.com_"),
    ("email", "?hint=pat%40" "corp.com"),
    ("email", "shots/pat@" "corp.com.png"),
    ("private-repo", "see maguerrieri/" "secret-plans#12"),
    ("private-repo", "https://github.com/sprue-" "works/secret-plans"),
    ("private-repo", r"see\nmaguerrieri/" "secret-plans"),
    ("private-repo", r"https:\/\/github.com\/maguerrieri\/" "secret-plans"),
    ("private-repo", "repo=${REPO:-maguerrieri/" "secret-plans}"),
    ("owner-name", "ask Ma" "ri first"),
    ("owner-name", "Ma" "rio's rule"),
    ("owner-name", "(c) Guer" "rieri"),
    ("owner-name", "MA" "RI'S NOTES"),
    ("owner-name", "login=ma" "rio"),
    ("owner-name", r'"done\nMa' r'ri said"'),
    ("owner-name", r"\033[1mMa" r"ri\033[0m"),
    ("account-name", "as sprue-" "works-bot"),
    ("account-name", "the `sprue." "works` organization"),
    ("account-name", "https://sprue." "works/docs"),
    ("account-name", "repos/o/r/collaborators/sprue-" "works-bot/permission"),
    ("account-name", "gh api orgs/sprue-" "works/members"),
    ("account-name", "ssh studio.sprue." "works"),
    ("account-name", "~/.claude-sprue-" "works-x/projects"),
    ("account-name", "$SPRUE_" "WORKS_TOKEN"),
    ("account-name", "sprue" "works"),
    ("account-name", r"\nsprue-" "works-bot said"),
    ("launchd-label", "label=works." "sprue.bot.some-job"),
    ("launchd-label", "Works." "Sprue.Bot.some-job"),
    ("launchd-label", "label=works." "sprue.$user"),
    ("machine", "on the Mac " "Studio"),
    ("machine", "an i" "Mac or a mac " "mini"),
    ("machine", "ssh mac-" "studio"),
    ("machine", "ssh studio-1." "local"),
    ("machine", "host=${HOST:-studio-1." "local}"),
    ("machine", "studio.tail1234." "ts.net"),
    ("machine", "certs/studio.tail1234.ts" ".net.pem"),
    ("machine", "http://studio." "local:8080/x"),
    ("machine", "git@studio." "local:o/r.git"),
    ("machine", "launchctl print gui/" "502"),
    ("machine", "/tmp/cc-socks-" "502"),
    ("machine", "/private/tmp/claude-" "502/x"),
    ("machine", "(uid 5" "02)"),
    ("machine", '{"uid": 5' '02}'),
    ("machine", "UID='10" "00'"),
    ("machine", r"Host:\tiM" "ac"),
]

PASSED = [
    # A home folder made under another one, and placeholder names.
    '"$tmp/home/.claude"',
    '"$fx/home/tmp/x"',
    "../home/.codex",
    "/home/me/app",
    "/Users/you/x",
    "It goes in /home/me.",
    "projects/-home-me-app/x",
    "/Users/Jane Doe",
    '"/Users/$user"',
    "/Users/<name>/x",
    "~me/x",
    # Made-up ids, and words where an id could go.
    "aaaa0001-0000-4000-8000-000000000001",
    "0b2c4d6e-1111-4222-8333-444455556666",
    "https://claude.ai/code/session_01ABCDEFGHJKMNPQRSTVWXYZ",
    "session_start_output_file_name",
    "env_deadbeef",
    "session_misconfiguration",
    "claude attach aaaa0001",
    "claude attach ab12",
    '{"id": "a1b2c3d4"}',
    '{"id": 48291735}',
    "the session 20261001",
    "claude stop returns",
    "agy-0000aaaa",
    "at commit 3f2b9c1e",
    # Addresses that are nobody's.
    "git@github.com:o/r.git",
    "https://x-access-token@github.com/o/r",
    "noreply@anthropic.com",
    "1+bot@users.noreply.github.com",
    "a@example.com",
    "a@Example.com",
    "a@mail.example.org",
    "gm@gm.invalid",
    "you@your-domain.com",
    "claude-code@2.1.325",
    "claude-code@2.1.325-beta.rc",
    "Noreply@anthropic.com",
    "icon@2x.png",
    "systemctl start getty@tty1.service",
    r"printf 'see\n@notes.txt'",
    r"printf 'origin:\ngit@github.com:o/r.git'",
    "a@b.c",
    "sed 's@CLAUDE.md@AGENTS.md@'",
    # Public repos, and an API path that only looks like one.
    "maguerrieri/claude-toolbox#12",
    "https://github.com/maguerrieri/claude-toolbox.git",
    "in maguerrieri/provenance.",
    "_maguerrieri/provenance_",
    "maguerrieri/<repo>",
    "claude plugin install spawn@maguerrieri-toolbox",
    "repos/o/r/collaborators/maguerrieri/permission",
    "users/maguerrieri/repos",
    # Longer names and words.
    "Maria, Marie and Marin",
    "Marinade",
    # File names and code, not hosts.
    "CLAUDE.local.md",
    "~/.gitconfig.local",
    "identity.local.json",
    "settings.local",
    "return this.local || opts.local;",
    "user/<uid>",
    "GET /api/user/1234",
]


class Check(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        subprocess.run(["git", "init", "-q", tmp.name], check=True)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text if isinstance(text, bytes) else text.encode())
        subprocess.run(["git", "-C", str(self.root), "add", "-A"], check=True)

    def check(self):
        run = subprocess.run(
            [str(CHECK), str(self.root)], capture_output=True, text=True, timeout=20
        )
        return run.returncode, run.stdout + run.stderr

    def test_catches_each_kind_without_printing_it(self):
        for kind, text in CAUGHT:
            with self.subTest(kind=kind, text=text):
                self.write("a.md", f"first line\n{text}\n")
                code, out = self.check()
                self.assertEqual(code, 1, out)
                self.assertIn(f"a.md:2: {kind}:", out)
                self.assertNotIn(text, out)

    def test_passes_lookalikes(self):
        for text in PASSED:
            with self.subTest(text=text):
                self.write("a.md", text + "\n")
                code, out = self.check()
                self.assertEqual(code, 0, out)

    def test_catches_a_file_name_and_hides_it(self):
        self.write(f"ledgers/{UUID}.jsonl", "ask Ma" "ri\n")
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("ledgers/<session-id>.jsonl: session-id:", out)
        self.assertIn("ledgers/<session-id>.jsonl:1: owner-name:", out)
        self.assertNotIn(UUID, out)

    def test_hides_the_whole_of_a_file_name_where_matches_overlap(self):
        for name, shown in (
            (f"{UUID}@" "corp.com", "<session-id>"),
            (f"claude --resume {UUID}.txt", "claude --resume <session-id>.txt"),
            (f"agy-{UUID}/a.md", "agy-<session-id>/a.md"),
            (f"{UUID}/{UUID}", "<session-id>/<session-id>"),
            ("-Users-" "pat-smith-app/a.md", "<home-path>/a.md"),
        ):
            with self.subTest(name=name):
                self.write(name, "fine\n")
                code, out = self.check()
                self.assertEqual(code, 1)
                self.assertEqual({line.split(": ")[0] for line in out.split("\n\n")[0].split("\n")}, {shown})
                (self.root / name).unlink()

    def test_reads_what_is_staged(self):
        self.write("a.md", "/Users/" "pat/x\n")
        self.write("b.md", "fine\n")
        (self.root / "b.md").write_text("/Users/" "pat/x\n")
        for change in (lambda: (self.root / "a.md").write_text("fine\n"), (self.root / "a.md").unlink):
            change()
            code, out = self.check()
            self.assertEqual(code, 1)
            self.assertIn("a.md:1: home-path:", out)
            self.assertNotIn("b.md", out)

    def test_a_long_line_is_quick(self):
        self.write("a.json", "a" * 200_000)
        self.assertEqual(self.check()[0], 0)

    def test_passes_a_submodule(self):
        self.write("a.md", "fine\n")
        commit = "1111111111111111111111111111111111111111"
        (self.root / "sub").mkdir()
        subprocess.run(
            ["git", "-C", str(self.root), "update-index", "--add", "--cacheinfo", f"160000,{commit},sub"],
            check=True,
        )
        code, out = self.check()
        self.assertEqual(code, 0, out)

    def test_a_missing_blob_is_an_error_that_hides_the_file_name(self):
        entry = f"100644,1111111111111111111111111111111111111111,{UUID}.md"
        subprocess.run(["git", "-C", str(self.root), "update-index", "--add", "--cacheinfo", entry], check=True)
        code, out = self.check()
        self.assertEqual(code, 2, out)
        self.assertIn("<session-id>.md", out)

    def test_an_unfinished_merge_is_an_error(self):
        self.write("a.md", "fine\n")
        blob = subprocess.run(
            ["git", "-C", str(self.root), "rev-parse", ":a.md"], capture_output=True, text=True, check=True
        ).stdout.strip()
        entries = "".join(f"100644 {blob} {stage}\tb.md\n" for stage in (1, 2, 3))
        subprocess.run(
            ["git", "-C", str(self.root), "update-index", "--index-info"], input=entries, text=True, check=True
        )
        self.assertEqual(self.check()[0], 2)

    def test_reports_a_file_name_that_is_not_utf8(self):
        blob = subprocess.run(
            ["git", "-C", str(self.root), "hash-object", "-w", "--stdin"],
            input=b"/Users/" b"pat/x\n", capture_output=True, check=True,
        ).stdout.strip()
        # Through the index, since macOS won't make such a file.
        subprocess.run(
            ["git", "-C", str(self.root), "update-index", "-z", "--index-info"],
            input=b"100644 " + blob + b"\tcaf\xe9.md\0", check=True,
        )
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn(".md:1: home-path:", out)

    def test_reads_a_repo_whose_name_ends_in_a_newline(self):
        self.write("a.md", "fine\n")
        other = self.root / "r\n"
        subprocess.run(["git", "init", "-q", str(other)], check=True)
        subprocess.run(["git", "init", "-q", str(self.root / "r")], check=True)
        (other / "a.md").write_text("/Users/" "pat/x\n")
        subprocess.run(["git", "-C", str(other), "add", "-A"], check=True)
        self.assertEqual(subprocess.run([str(CHECK), str(other)], capture_output=True).returncode, 1)

    def test_reads_a_file_that_is_not_utf8(self):
        self.write("a.bin", b"\xff\xfe\x00/Users/" b"pat/x\n")
        self.assertEqual(self.check()[0], 1)

    def test_reads_where_a_link_points(self):
        (self.root / "link").symlink_to("/Users/" "pat/x")
        subprocess.run(["git", "-C", str(self.root), "add", "-A"], check=True)
        self.assertEqual(self.check()[0], 1)

    def test_ignores_an_untracked_file(self):
        self.write("a.md", "fine\n")
        (self.root / "b.md").write_text("/Users/" "pat/x\n")
        self.assertEqual(self.check()[0], 0)

    def test_an_exception_covers_its_kind_in_its_file_only(self):
        self.write("a b.md", "/Users/" "pat/x\n")
        self.write(EXCEPTIONS, "# why\n\nhome-path a b.md # installed there, #1\n")
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertNotIn("warning", out)
        self.write("a b.md", "/Users/" "pat/x, ask Ma" "ri\n")
        self.write("c.md", "/Users/" "pat/x\n")
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("a b.md:1: owner-name:", out)
        self.assertIn("c.md:1: home-path:", out)
        self.assertNotIn("a b.md:1: home-path:", out)

    def test_a_manifest_may_name_its_author(self):
        author = {"author": {"name": OWNER}}
        for name, manifest in (
            (PLUGIN, author),
            ("plugins/a/.antigravity-plugin/plugin.json", author),
            (MARKETPLACE, {"owner": {"name": OWNER}, "plugins": [{"name": "a"}, author, author]}),
        ):
            for indent in (None, 2):
                with self.subTest(name=name, indent=indent):
                    self.write(name, json.dumps(manifest, indent=indent))
                    code, out = self.check()
                    self.assertEqual(code, 0, out)

    def test_reports_anything_else_in_a_manifest(self):
        author, owner = {"author": {"name": OWNER}}, {"owner": {"name": OWNER}}
        for case, (name, manifest, line, kind) in enumerate((
            (PLUGIN, {**author, "description": f"{OWNER}'s"}, 5, "owner-name"),
            (PLUGIN, {**author, "name": OWNER}, 5, "owner-name"),
            (PLUGIN, {"author": {"name": OWNER, "url": OWNER}}, 4, "owner-name"),
            (PLUGIN, {"author": {"name": f"{OWNER} <pat@" "corp.com>"}}, 3, "email"),
            (PLUGIN, {"author": OWNER}, 2, "owner-name"),
            (PLUGIN, {"author": {"name": [OWNER]}}, 4, "owner-name"),
            (PLUGIN, {"author": {"name": {"name": OWNER}}}, 4, "owner-name"),
            (PLUGIN, {"x": author}, 4, "owner-name"),
            (PLUGIN, owner, 3, "owner-name"),
            (PLUGIN, [OWNER], 2, "owner-name"),
            (MARKETPLACE, {**owner, "description": f"{OWNER}'s"}, 5, "owner-name"),
            (MARKETPLACE, {**owner, "plugins": [{"name": OWNER}]}, 7, "owner-name"),
            (MARKETPLACE, {**owner, "plugins": [OWNER]}, 6, "owner-name"),
            (MARKETPLACE, {**owner, "plugins": OWNER}, 5, "owner-name"),
            (MARKETPLACE, author, 3, "owner-name"),
        )):
            with self.subTest(case=case, name=name):
                self.write(name, json.dumps(manifest, indent=2))
                code, out = self.check()
                self.assertEqual(code, 1, out)
                found = [finding.split(": write")[0] for finding in out.split("\n\n")[0].split("\n")]
                self.assertEqual(found, [f"{name}:{line}: {kind}"])
                self.assertNotIn(OWNER, out)
                self.write(name, json.dumps(manifest))
                self.assertIn(f"{name}:1: {kind}:", self.check()[1])
                (self.root / name).unlink()

    def test_reports_an_author_outside_a_manifest(self):
        text = json.dumps({"author": {"name": OWNER}})
        for name, text in (
            ("package.json", text),
            ("plugins/a/plugin.json", text),
            ("plugins/a/.other-plugin/plugin.json", text),
            ("plugins/a/tests/.claude-plugin/plugin.json", text),
            (f"x/{PLUGIN}", text),
            (f"{PLUGIN}.bak", text),
            (f"plugins/a/{MARKETPLACE}", json.dumps({"owner": {"name": OWNER}})),
            (PLUGIN, text[:-1]),  # not JSON
        ):
            with self.subTest(name=name):
                self.write(name, text)
                code, out = self.check()
                self.assertEqual(code, 1, out)
                self.assertIn(f"{name}:1: owner-name:", out)
                (self.root / name).unlink()

    def test_an_unused_exception_only_warns(self):
        self.write(EXCEPTIONS, "home-path gone.md # moved in #1\n")
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertIn(f"warning: {EXCEPTIONS}:1:", out)

    def test_refuses_a_malformed_exception(self):
        for line in ("home-path a.md", "home-path # why", "house a.md # why"):
            with self.subTest(line=line):
                self.write(EXCEPTIONS, line + "\n")
                code, out = self.check()
                self.assertEqual(code, 2, out)
                self.assertIn(f"{EXCEPTIONS}:1:", out)

    def test_a_subfolder_checks_the_whole_repo(self):
        self.write("docs/a.md", "fine\n")
        self.write("b.md", "/Users/" "pat/x\n")
        run = subprocess.run(
            [str(CHECK)], cwd=self.root / "docs", capture_output=True, text=True
        )
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("b.md:1: home-path:", run.stdout)

    def test_a_folder_that_is_not_a_repo_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = subprocess.run([str(CHECK), tmp], capture_output=True, text=True)
        self.assertEqual(run.returncode, 2, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
