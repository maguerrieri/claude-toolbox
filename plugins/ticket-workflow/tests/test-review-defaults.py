"""Offline tests. Each invocation represents a new review or setup session."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PLUGIN = Path(__file__).resolve().parents[1]
SCRIPT = PLUGIN / "scripts/review-defaults.py"
SELECT = PLUGIN / "skills/ticket-workflow/profiles/review-families.jq"


def seat(name, model, enabled=True):
    return dict(providerInstanceId=name, canRunChildTask=enabled,
                canRunCrossProviderChildTask=enabled, models=[
                    dict(id=model, options=[dict(id="reasoningEffort", values=["high"])])])


class Defaults(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.home = Path(home.name).resolve()
        self.file = self.home / ".config/ticket-workflow/reviews.json"
        self.inventory = [seat("personal", "claude-test", False),
                          seat("work", "claude-test"), seat("second", "gemini-test")]
        self.routes = [dict(provider=p["providerInstanceId"], model=p["models"][0]["id"],
                            options={"reasoningEffort": "high"}) for p in self.inventory[1:]]
        self.repo = dict(owner="example", ownerId=1, repo="demo", repoId=2, organization=True)
        self.request = dict(environment="host-a", providers=self.inventory, repository=self.repo,
                            policy="auto", restrictions=None)

    def call(self, op="resolve", fail=False, xdg="", cwd=None, **extra):
        with tempfile.TemporaryDirectory() as checkout:
            checkout = Path(checkout).resolve()
            (checkout / ".git").mkdir()
            Path(checkout, "reviews.json").write_text("untrusted")
            result = subprocess.run([sys.executable, "-I", SCRIPT, op], cwd=cwd or checkout,
                                    env=dict(HOME=str(self.home), XDG_CONFIG_HOME=str(
                                        checkout if xdg == "checkout" else xdg)),
                                    umask=0o002, text=True, capture_output=True,
                                    input=json.dumps(dict(self.request, **extra)))
        if fail:
            self.assertEqual(result.returncode, 1)
            self.assertTrue(result.stderr.startswith("Review defaults unavailable."), result.stderr)
            self.assertNotIn("personal", result.stderr)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def save(self, scope="repository", routes=None):
        change = dict(scope=scope, routes=self.routes if routes is None else routes)
        preview = self.call("preview", **change)
        self.assertEqual(preview["change"]["routes"], change["routes"])
        self.call("apply", confirmation=preview["confirmation"], **change)

    def test_fresh_worktrees(self):
        self.save("preferences")
        self.assertFalse(self.call()["routes"])
        self.save()
        self.assertEqual(self.file.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.file.parent.stat().st_mode & 0o777, 0o700)
        self.assertEqual(self.call("inspect")["preferences"], self.routes)
        for head in ("b", "c"):
            routes = self.call()["routes"]
            plan = dict(routes=routes, base="a"*40, head=head*40, authors=["gpt"], runs=[])
            result = json.loads(subprocess.check_output(["jq", "-f", SELECT],
                                                        input=json.dumps(plan), text=True))
            self.assertEqual([x["provider"] for x in result["launch"]], ["work", "second"])
            self.assertEqual(result["covered"], [])
        for change in (dict(ownerId=8), dict(owner="fork"), dict(repoId=7), dict(repo="other")):
            self.assertFalse(self.call(repository=dict(self.repo, **change))["routes"])
        self.assertFalse(self.call(environment="host-b")["routes"])

    def test_home_and_catalog_identifiers(self):
        self.assertFalse(self.call("inspect", cwd=self.home)["grants"])
        self.inventory[1]["providerInstanceId"] = self.routes[0]["provider"] = "team/seat"
        self.inventory[1]["models"][0]["id"] = self.routes[0]["model"] = "claude-x_1/preview"
        self.save()
        routes = self.call(cwd=self.home)["routes"]
        plan = dict(routes=routes, base="a"*40, head="b"*40, authors=["gpt"], runs=[])
        result = json.loads(subprocess.check_output(["jq", "-f", SELECT],
                                                    input=json.dumps(plan), text=True))
        self.assertEqual(result["launch"][0]["provider"], "team/seat")
        self.assertEqual(result["launch"][0]["model"], "claude-x_1/preview")

    def test_scope_precedence(self):
        self.save("organization")
        self.assertFalse(self.call(repository=dict(self.repo, organization=False))["routes"])
        self.save(routes=self.routes[:1])
        self.save("organization", [])
        self.assertEqual([r["provider"] for r in self.call()["routes"]], ["work"])

    def test_organization(self):
        self.save("organization")
        self.assertEqual(len(self.call(repository=dict(self.repo, repo="new", repoId=9))["routes"]), 2)
        self.assertFalse(self.call(repository=dict(self.repo, ownerId=9))["routes"])
        self.save(routes=self.routes[:1])
        self.assertEqual(len(self.call()["routes"]), 1)
        self.save(routes=[])
        self.assertFalse(self.call()["routes"])
        self.save("organization")
        self.assertFalse(self.call()["routes"])
        renamed = self.call(repository=dict(self.repo, repo="renamed"))
        self.assertFalse(renamed["routes"])
        self.assertIn("gemini", renamed["excludeLegacyFamilies"])
        self.assertIn("claude", self.call()["excludeLegacyFamilies"])
        self.inventory.clear()
        self.save("organization", [])
        self.assertFalse(self.call("inspect")["grants"][-1]["routes"])
        self.repo["organization"] = False
        self.call("preview", scope="organization", routes=[], fail=True)

    def test_controls(self):
        self.save()
        for policy in ("off", "claude (claude-test)", "bad"):
            result = self.call(policy=policy)
            self.assertFalse(result["routes"])
            self.assertEqual(result["excludeLegacyFamilies"], [])
        self.assertEqual(len(self.call(policy="always")["routes"]), 2)
        allow = dict(reviewer="t3", provider="second", model="gemini-test", allowed=True)
        self.assertEqual(len(self.call(restrictions=[allow])["routes"]), 1)
        self.call(restrictions=[allow, allow], fail=True)
        for limits in ([], [dict(allow, allowed=False)]):
            self.assertFalse(self.call(restrictions=limits)["routes"])
        self.inventory[1]["models"][0]["options"][0]["values"] = ["low"]
        self.assertIn(dict(family="claude", reason="options"), self.call()["gaps"])
        self.inventory.append(self.inventory[2])
        self.assertFalse(self.call()["routes"])
        self.inventory.clear()
        self.assertFalse(self.call()["routes"])

    def test_setup_and_dispatch(self):
        legacy = dict(reviewer="claude", provider="old", model="claude-test", allowed=True)
        self.request["restrictions"] = [legacy]
        for scope in ("preferences", "organization", "repository"):
            self.save(scope)
        result = self.call()
        self.assertFalse(result["routes"])
        self.assertEqual(set(result["excludeLegacyFamilies"]), {"claude", "gemini"})
        allow = dict(legacy, reviewer="t3", provider="work")
        for bad in ({"reviewer": "bogus"}, dict(legacy, allowed="yes"), dict(legacy, provider="")):
            self.call(restrictions=[allow, bad], fail=True)
        self.assertEqual(len(self.call(restrictions=[allow])["routes"]), 1)

    def test_route_gaps(self):
        self.save()
        for metadata in (None, [{}], [{"id": "reasoningEffort"}], 42):
            self.inventory[1]["models"][0]["options"] = metadata
            result = self.call()
            self.assertEqual(result["gaps"], [dict(family="claude", reason="options")])
            self.assertEqual(result["excludeLegacyFamilies"], ["claude", "gemini"])
            self.assertEqual([r["provider"] for r in result["routes"]], ["second"])
        self.save(routes=self.routes[1:])
        self.assertEqual(self.call()["excludeLegacyFamilies"], ["gemini"])
        self.inventory[2]["canRunCrossProviderChildTask"] = False
        self.assertEqual(self.call()["gaps"][-1], dict(family="gemini", reason="disabled or unavailable"))

    def test_storage(self):
        root = self.home / "custom" / "settings"
        change = dict(scope="repository", routes=self.routes, xdg=root)
        preview = self.call("preview", **change)
        self.call("apply", confirmation="wrong", fail=True, **change)
        self.assertFalse(root.parent.exists())
        self.call("apply", confirmation=preview["confirmation"], **change)
        self.assertEqual(len(self.call(xdg=root)["routes"]), 2)
        self.assertFalse(self.call()["routes"])
        link = self.home / "link"
        link.symlink_to(root)
        for unsafe in ("relative", "checkout", link):
            self.call(xdg=unsafe, fail=True)
        (root.parent / ".git").mkdir()
        self.call(xdg=root, fail=True)
        (root.parent / ".git").rmdir()
        root.chmod(0o775)
        self.call(xdg=root, fail=True)
        root.chmod(0o700)
        folder = root / "ticket-workflow"
        folder.chmod(0o755)
        self.call(xdg=root, fail=True)
        folder.chmod(0o700)
        os.link(folder / "reviews.json", self.home / "hardlink")
        self.call(xdg=root, fail=True)
        (self.home / "hardlink").unlink()
        self.assertEqual(len(self.call(xdg=root)["routes"]), 2)
        folder.symlink_to(folder.rename(root / "backup"))
        self.call(xdg=root, fail=True)

    def test_offline_revocation(self):
        for scope in ("organization", "repository"):
            if scope == "repository":
                self.save("organization")
            self.save(scope)
            saved = self.call("inspect")["grants"][-1]
            change = dict(scope=scope, repository=saved["identity"], routes=[])
            self.call("preview", fail=True, **dict(change, routes=self.routes))
            self.call("preview", fail=True, **dict(change, environment="other"))
            self.call("preview", fail=True, **dict(change, repository=dict(saved["identity"], owner="other")))
            preview = self.call("preview", providers=[], **change)
            self.call("apply", confirmation=preview["confirmation"], providers=[], **change)
            self.assertIn(dict(saved, routes=[]), self.call("inspect")["grants"])
            self.assertEqual(self.call()["gaps"], [dict(family=None, reason="revoked")])

    def test_preflight(self):
        for policy in ("always", "auto", None):
            for bad in ([{"reviewer": "bogus"}], "invalid"):
                self.call(fail=True, restrictions=bad, policy=policy)
        self.save()
        self.inventory.extend([{}, None])
        original = self.inventory[1]
        for change in (dict(models=None), dict(models=[{}, None]), dict(canRunChildTask=None)):
            self.inventory[1] = dict(original, **change)
            result = self.call()
            self.assertEqual([r["provider"] for r in result["routes"]], ["second"])
            self.assertEqual(result["gaps"][0]["family"], "claude")

    def test_config_checkout_and_loop(self):
        loop = self.home / "loop"
        loop.symlink_to(loop)
        self.call(xdg=loop, fail=True)
        self.save()
        (self.file.parent / ".git").mkdir()
        self.call(fail=True)

    def test_identity_changes(self):
        renamed = dict(self.repo, owner="new-name")
        for routes in (self.routes, []):
            self.save("organization", routes)
            result = self.call(repository=renamed)
            self.assertFalse(result["routes"])
            self.assertEqual(set(result["excludeLegacyFamilies"]), {"claude", "gemini", "gpt"})
        for malformed in ("Organization", "true", 1, None):
            repo = dict(self.repo, organization=malformed)
            self.call(repository=repo, fail=True)
            self.call("preview", repository=repo, scope="repository", routes=[], fail=True)

    def test_legacy_policy(self):
        legacy = dict(reviewer="codex", provider="team/seat", model="gpt-test", allowed=True)
        self.assertEqual(self.call(policy=None, restrictions=[legacy])["excludeLegacyFamilies"], [])
        self.save()
        allow = dict(reviewer="t3", provider="work", model="claude-test", allowed=True)
        result = self.call(policy=None, restrictions=[legacy, allow])
        self.assertEqual([r["provider"] for r in result["routes"]], ["work"])
        self.call(restrictions=[allow, allow, {"reviewer": "bogus"}], fail=True)
        self.assertFalse(self.call(policy="off", restrictions=[{}])["routes"])

    def test_invalid_config_root(self):
        root = self.home / "regular-file"
        root.touch(mode=0o600)
        for op in ("inspect", "resolve", "preview"):
            self.call(op, xdg=root, scope="preferences", routes=[], fail=True)

    def test_confirmation_after_revocation(self):
        self.save(routes=[])
        change = dict(scope="repository", routes=self.routes)
        old = self.call("preview", **change)["confirmation"]
        self.call("apply", confirmation=old, **change)
        self.save(routes=[])
        self.call("apply", confirmation=old, fail=True, **change)
        self.assertFalse(self.call()["routes"])

    def test_confirmation_and_recovery(self):
        change = dict(scope="repository", routes=self.routes)
        digest = self.call("preview", **change)["confirmation"]
        self.assertFalse(self.file.exists())
        self.call("apply", confirmation=digest, scope="organization", routes=self.routes, fail=True)
        self.inventory[1]["canRunChildTask"] = False
        self.call("apply", confirmation=digest, fail=True, **change)
        self.inventory[1]["canRunChildTask"] = True
        self.save()
        self.call("apply", confirmation=digest, fail=True, **change)
        saved = self.file.read_bytes()
        for invalid in (b'{', b'{"version":1,"version":1}', b'{}', b'null'):
            self.file.write_bytes(invalid)
            self.call(fail=True)
            self.call("preview", fail=True, **change)
        self.file.write_bytes(saved)
        self.file.chmod(0o644)
        self.call(fail=True)
        self.file.chmod(0o600)
        self.assertEqual(len(self.call()["routes"]), 2)
        target = self.file.rename(self.home / "backup")
        self.file.symlink_to(target)
        self.call(fail=True)


if __name__ == "__main__":
    unittest.main()
