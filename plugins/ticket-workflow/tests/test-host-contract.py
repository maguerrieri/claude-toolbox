"""Exercise the installed decision tables with synthetic runtime facts, offline."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

PLUGINS = Path(__file__).resolve().parents[2]
WORKFLOW = "ticket-workflow"


def rows(document, header):
    table = document.split("| " + header + " |", 1)[1].split("\n\n", 1)[0]
    return [[field.strip() for field in line.strip("|").split("|")]
            for line in table.splitlines()[2:]]


def decide(document, header, facts):
    for required, action in rows(document, header):
        if set(required.split()).issubset(facts):
            return action
    raise AssertionError((header, facts))


class HostContract(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "installed plugins" / "plugins"
        for name in (WORKFLOW, "spawn"):
            shutil.copytree(PLUGINS / name, self.root / name)
        self.plugin = self.root / WORKFLOW
        self.skill = self.plugin / "skills" / WORKFLOW
        self.contract = (self.skill / "host.md").read_text()

    def test_generation(self):
        script = Path(".github/scripts/generate-spawn-host.py")
        generator = self.root.parent / script
        generator.parent.mkdir(parents=True)
        shutil.copy(PLUGINS.parent / script, generator)
        command = [sys.executable, str(generator)]
        output = self.root / "spawn/skills/spawn/host.md"
        subprocess.run([*command, "--check"], check=True)
        original = output.read_bytes()
        self.assertTrue(original.endswith(self.contract.encode()))
        for stale in (None, b"old copy"):
            if stale is None:
                output.unlink()
            else:
                output.write_bytes(stale)
            check = subprocess.run([*command, "--check"], capture_output=True)
            self.assertNotEqual(check.returncode, 0)
            self.assertIn(str(script).encode(), check.stderr)
            self.assertEqual(output.read_bytes() if output.exists() else None, stale)
            subprocess.run(command, check=True)
            self.assertEqual(output.read_bytes(), original)

    def test_entry(self):
        spawn = self.root / "spawn/skills/spawn"
        for entry in [*self.plugin.glob("skills/*/SKILL.md"), spawn / "SKILL.md"]:
            body = entry.read_text()
            if entry.parent in (self.skill, spawn):
                self.assertIn("`host.md`", body)
            elif entry.parent.name in ("role", "foreign-implementer", "spawn-epic", "review-defaults"):
                self.assertIn("`../ticket-workflow/host.md`", body)
            else:
                self.assertIn("../ticket-workflow/SKILL.md", body)
            self.assertNotIn("cache/*/ticket-workflow", body)
            if entry.parent.name == "spawn-epic":
                self.assertIn("P/scripts/role-marker.sh", body)
                self.assertIn("P/scripts/launch-harness.sh", body)
            self.assertIn("T3", body)

    def test_remote_projects_keep_rest_fallback(self):
        workflow = (self.skill / "SKILL.md").read_text()
        step = workflow.split("**GitHub in a cloud session**", 1)[1].split("\n\n", 1)[0]
        trigger, _ = step.split("**read `github-rest.md`**", 1)
        self.assertIn("`cloud`", trigger)
        self.assertIn("`projects` with the `remote` fact", trigger)
        self.assertIn("GitHub GraphQL is not available", trigger)
        self.assertIn("MCP tools come first", step)

    def test_identity(self):
        # First matching row. Only the selected row's identity sources are read.
        table = rows(self.contract, "Required facts")
        facts = dict(CLAUDE_CODE_SESSION_ID="native", CLAUDE_SESSION_ID="old",
                     CLAUDE_CODE_REMOTE_SESSION_ID="remote", ANTIGRAVITY_CONVERSATION_ID="agy",
                     environmentId="env", threadId="thread", taskId="task", runId="run",
                     sender="peer", sessionId="session", projectThread="project")

        def select(signals, **override):
            data = dict(facts, **override)
            for required, host, sources, route in table:
                if set(required.split()) <= set(signals.split()):
                    for group in sources.split(" or "):
                        values = tuple(data.get(key) for key in group.split("+"))
                        if all(values):
                            return host, values, route
                    return host, (), route
            self.fail(signals)

        self.assertEqual(select("claude"), ("local", ("native",), "Claude"))
        self.assertEqual(select("claude", CLAUDE_CODE_SESSION_ID=""), ("local", ("old",), "Claude"))
        self.assertEqual(select("claude", CLAUDE_CODE_SESSION_ID="", CLAUDE_SESSION_ID="")[1], ())
        self.assertEqual(select("claude remote"), ("cloud", ("remote",), "Claude"))
        self.assertEqual(select("claude remote hearthbot"), ("projects", ("project",), "Projects"))
        for signals in ("t3 codex", "t3 claude", "t3 claude remote hearthbot", "t3 codex delegated"):
            self.assertEqual(select(signals), ("t3", ("env", "thread"), "portable"))
        self.assertEqual(select("t3 codex", threadId=""), ("t3", (), "portable"))
        self.assertEqual(select("t3 codex", environmentId="")[1], ())
        self.assertEqual(select("codex remote"), ("standalone", ("session",), "portable"))
        self.assertEqual(select("codex runner"), ("runner", ("session",), "foreign"))
        self.assertEqual(select("codex", sessionId=""), ("standalone", (), "portable"))
        self.assertEqual(select("agy runner"), ("runner", ("agy",), "foreign"))
        self.assertEqual(select("agy"), ("standalone", ("agy",), "portable"))
        self.assertEqual(select(""), ("unknown", (), "portable"))

    def test_resources(self):
        resources = dict(rows(self.contract, "Resource"))
        self.assertEqual(resources["planner updates"], "{S}/planner-updates.md")
        self.assertEqual(len(resources), len(rows(self.contract, "Resource")))
        roots = dict(P=self.plugin, S=self.skill, B=self.root / "spawn/skills/spawn")
        checks = dict(rows(self.contract, "Check"))

        def resolve(resource, candidates):
            if not candidates:
                return checks["no trusted root"]
            if len(candidates) != 1:
                return checks["multiple candidate roots"]
            anchor, = candidates
            if anchor.resolve() not in resource.resolve().parents:
                return checks["outside selected root"]
            if not resource.is_file():
                return checks["unreadable or missing"]
            return checks["verified file"]

        for operation, template in resources.items():
            anchor = roots[template.split("/")[0].strip("{}")]
            resource = Path(template.format(**roots, role="implementer", backend="cloud"))
            self.assertEqual(resolve(resource, [anchor]), "success", operation)
            self.assertEqual(resolve(resource, []), "unsupported", operation)
            # Leave a readable file in another version, even behind a link.
            other = self.root / "older" / anchor.relative_to(self.root)
            stale = other / resource.relative_to(anchor)
            stale.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(resource, stale)
            self.assertEqual(resolve(resource, [anchor, other]), "refused")
            resource.unlink()
            self.assertEqual(resolve(resource, [anchor]), "unsupported", operation)
            resource.symlink_to(stale)
            self.assertEqual(resolve(resource, [anchor]), "refused", operation)
        self.assertTrue({"workflow", "spawn", "marker", "charter", "messaging", "backend",
                         "tracker", "profile", "assignment", "supervised START", "link completion"} <= resources.keys())

    def test_copy_identity(self):
        """#560: a thread ran from another harness's versioned cache, which vanished under it."""
        def copy(*facts):
            return decide(self.contract, "Copy facts", set(facts) | {"usable"})

        self.assertEqual(copy(), "use")
        for fact in ("missing", "unreadable", "revision-differs", "version-lower"):
            self.assertEqual(copy(fact), "stop", fact)
        # A brief naming another harness's cache never makes it usable.
        self.assertEqual(copy("foreign"), "refuse")
        self.assertEqual(copy("foreign", "version-lower"), "refuse")
        self.assertEqual([facts for facts, _ in rows(self.contract, "Copy facts")],
                         ["foreign", "missing", "unreadable", "revision-differs", "version-lower", "usable"])
        # The rule has one definition: START points to it and restates no row.
        start = (self.skill / "phases/t3-start.md").read_text()
        self.assertIn("Its Resources section", start)
        self.assertNotIn("revision-differs", start)
        # A planner's report instruction names the reader's own copy.
        reports = (self.skill / "t3-return.md").read_text()
        self.assertIn("the new thread's own copy of this file", reports)
        self.assertNotIn("apply this installed file", reports)

    def test_review_monitoring(self):
        phase = (self.skill / "phases/t3-start.md").read_text()
        assignment = (self.skill / "t3-assignment.md").read_text()
        reports = (self.skill / "t3-return.md").read_text()
        for facts, expected in [
            ("new supervised review monitorOnly", "monitor"),
            ("new supervised review coordinator monitorOnly", "monitor"),
            ("new supervised review", "handoff"),
            ("new supervised review coordinator handoff", "handoff"),
            ("new supervised review handoff", "handoff"),
            ("existing review", "retain"), ("delegate review", "handoff"),
            ("new supervised review conflict", "stop"),
            # An explicit stop, a delegate or an existing assignment outranks monitorOnly.
            ("new supervised review handoff monitorOnly", "handoff"),
            ("delegate new supervised review monitorOnly", "handoff"),
            ("existing review monitorOnly", "retain"),
        ]:
            self.assertEqual(decide(assignment, "Review monitoring", facts.split()), expected)

        def sweep(facts):
            return decide(phase, "PR facts", ("monitor " + facts).split())

        self.assertEqual(sweep("checks"), "until: merged")
        self.assertEqual(sweep("ready"), "request")
        self.assertEqual(sweep("ready reported"), "until: merged")
        # A body-only change request has a vote but no inline items.
        self.assertEqual(decide(phase, "Vote facts", {"verified", "blocking", "actionable"}),
                         "classify")
        self.assertEqual(sweep("changes permitted"), "fix")
        self.assertEqual(sweep("requested changes permitted"), "notify")
        self.assertEqual(sweep("requested changes notified"), "until: merged")
        for event in ("inline", "comment", "body"):
            self.assertEqual(decide(phase, "Feedback facts", {"verified", "duplicate", event}),
                             "skip")
        self.assertEqual(sweep("requested blocked"), "report")
        self.assertEqual(sweep("requested"), "report")
        for extra, covered in [("", "notify"), (" notified", "until: merged")]:
            self.assertEqual(sweep("requested changes blocked" + extra), "report")
            self.assertEqual(sweep("requested changes blocked waiting" + extra), covered)
        for budget, settled in [("restricted", "report"), ("exhausted", "disposition")]:
            for pending in ("", "blocked waiting"):
                facts = f"changes {budget} {pending}"
                for event in ("checks", "review", "held"):
                    self.assertEqual(sweep(f"{facts} {event}"), "until: merged")
                self.assertEqual(sweep(facts), settled)
                self.assertEqual(sweep("requested " + facts), "notify")
            self.assertEqual(sweep("requested " + budget), "report")
        final = "monitor landing owner current clean ready gate pinned".split()
        self.assertEqual(decide(phase, "Final facts", final), "stop")
        terminal = "monitor landing merged outstanding".split()
        self.assertEqual(decide(phase, "Terminal facts", terminal), "release")
        self.assertEqual(sweep("requested changes final"), "report")
        self.assertEqual(sweep("requested ready"), "until: merged")
        self.assertEqual(sweep("requested changes approved ready"), "notify")
        self.assertEqual(sweep("ready candidate"), "assess")
        for extra, outcome in [("", "decision"), ("undecided", "decision with findings")]:
            facts = "ready approved " + extra
            self.assertEqual(sweep(facts), outcome)
            self.assertEqual(decide(reports, "PR facts", ("monitor " + facts).split()), outcome)
        for extra in ("changes", "ready", "approved", "blocked"):
            self.assertEqual(sweep("terminal " + extra), "release")
        self.assertEqual(sweep("landing ready candidate"), "report")
        self.assertEqual(sweep("feedback changes permitted"), "report")
        self.assertEqual(decide(phase, "Watch facts", {"owner", "swept", "lost"}), "register")
        self.assertEqual(decide(phase, "Watch facts", {"owner", "release", "active"}), "unwatch")

    def test_feedback_lifetime(self):
        phase = (self.skill / "phases/t3-start.md").read_text()
        assignment = (self.skill / "t3-assignment.md").read_text()
        # Staying through owner review is the default; a stop or watch-only opts out.
        for extra, result in [("", "feedback"), ("coordinator", "feedback"),
                              ("handoff", "review"), ("monitorOnly", "review"),
                              ("handoff monitorOnly", "review"),
                              ("existing", "retain"), ("conflict", "stop")]:
            facts = "new supervised reviewAllowed " + extra
            self.assertEqual(decide(assignment, "Delivery facts", facts.split()), result)
        self.assertNotIn("fixes", assignment.split("| Delivery facts |", 1)[1].split("\n\n", 1)[0])
        for facts, expected in [("new supervised", "stop"),
                                ("new reviewAllowed", "stop"),
                                ("existing handoff", "retain")]:
            self.assertEqual(decide(assignment, "Delivery facts", facts.split()), expected)
        for extra in ("", "plannerLaunched", "delegate", "landing", "draftPR",
                      "local", "reviewHandoff"):
            facts = "verified supervised feedback " + extra
            self.assertEqual(decide(phase, "Assignment facts", facts.split()),
                             "follow" if extra in ("", "plannerLaunched") else "stop")

        def sweep(facts):
            return decide(phase, "PR facts", ("feedback " + facts).split())

        # Green CI, request, body-only changes, duplicate, push, re-request.
        for facts, expected in [
            ("checks", "until: merged"), ("ready", "request"),
            ("ready reported", "until: merged"),
            ("changes ready approved", "fix"), ("changes held", "until: merged"),
            ("changes blocked", "report"), ("review", "until: merged"),
            ("ready candidate", "assess"), ("ready reported candidate", "assess"),
            ("blocked waiting", "until: merged"), ("changes exhausted", "disposition"),
            ("changes exhausted checks", "until: merged"),
            ("changes exhausted waiting", "disposition"),
            ("changes restricted", "report"),
            ("changes restricted checks", "until: merged"),
            ("changes exhausted held", "until: merged"),
            ("changes review", "until: merged"), ("", "report"),
            ("ready reported approved", "decision"),
            ("ready approved held", "until: merged"),
            ("ready approved blocked", "report"), ("terminal changes", "release"),
            ("terminal approved", "release"), ("landing ready candidate", "report"),
        ]:
            self.assertEqual(sweep(facts), expected, facts)
        for facts, expected in [
            ("verified applicable body", "address"), ("verified applicable comment", "address"),
            ("verified applicable duplicate", "skip"), ("verified stale", "recheck"),
            ("ordinary", "review"), ("verified unrelated", "record"),
            ("verified unclear", "block"), ("verified unclear stale", "recheck"),
            ("verified unclear duplicate", "skip"), ("verified unclear superseded", "record"),
            ("verified unknown superseded", "block"), ("ordinary unknown", "block"), ("ordinary unclear", "review"),
            ("verified informational", "record"), ("verified informational unknown", "block"), ("verified applicable unknown", "block"), ("verified", "block"),
        ]:
            self.assertEqual(decide(phase, "Feedback facts", facts.split()), expected)
        for inputs, expected in [
            ("covered authorized clarification", "until: merged"),
            ("covered authorized clarification final", "report"),
            ("covered authorized readFailure", "report"),
            ("covered authorized readFailure review", "until: merged"),
            ("authorized clarification", "report"), ("covered clarification", "report"),
        ]:
            wait = decide(phase, "Blocked feedback", inputs.split())
            self.assertEqual(sweep("blocked " + wait), expected, inputs)
        self.assertEqual(sweep("ready approved undecided"), "decision with findings")
        self.assertEqual(sweep("ready approved undecided held"), "until: merged")
        self.assertEqual(decide(phase, "Final facts",
                                "feedback landing owner current clean ready gate pinned".split()), "stop")
        reports = (self.skill / "t3-return.md").read_text()
        for extra, result in [("", "decision"), ("cleanupFailed", "blocked"),
                              ("blocked", "blocked"), ("merged", "merged"),
                              ("closed", "closed")]:
            facts = "feedback approved ready " + extra
            self.assertEqual(decide(reports, "PR facts", facts.split()), result)
        for event in ("landing merged outstanding", "closedUnmerged", "revoked"):
            self.assertEqual(decide(phase, "Terminal facts",
                                    ("feedback " + event).split()), "release")

    def test_feedback_limits_and_recovery(self):
        phase = (self.skill / "phases/t3-start.md").read_text()
        reports = (self.skill / "t3-return.md").read_text()
        for inputs, expected in [
            ("spent ownerOnly", "fix"), ("spent mandatory", "fix"),
            ("spent ownerOnly tighter", "report"), ("spent", "disposition"),
            ("spent mixed", "disposition"), ("", "fix"),
        ]:
            limit = decide(phase, "Fix budget", inputs.split())
            facts = ["feedback", "changes", limit]
            self.assertEqual(decide(phase, "PR facts", facts), expected)
        for inputs, expected in [
            ("immediate", "defer"), ("immediate uncertain", "defer"),
            ("uncertain", "reconcile"), ("", "reconcile"),
        ]:
            self.assertEqual(decide(phase, "Failed registration", inputs.split()), expected)
        for inputs, expected in [
            ("active matching", "confirmed"), ("active", "gap"),
            ("pending", "in progress"), ("failed pending", "gap"),
            ("uncertain active matching", "gap"), ("uncertain pending", "gap"), ("", "gap"),
        ]:
            self.assertEqual(decide(reports, "Registration evidence", inputs.split()), expected)
        for evidence, expected in [("uncertain", "gap"), ("unavailable active", "gap"),
                                   ("active", "unwatch"),
                                   ("absent", "done")]:
            facts = ["owner", "release"] + evidence.split()
            self.assertEqual(decide(phase, "Watch facts", facts), expected)

    def test_feedback_mixed_requests_and_votes(self):
        phase = (self.skill / "phases/t3-start.md").read_text()
        for facts, expected in [
            ("verified blocking", "clarify"),
            ("verified blocking informational", "clarify"),
            ("verified blocking answered", "record"),
            ("verified blocking answered revised", "clarify"),
            ("verified blocking actionable", "classify"),
            ("verified blocking unknown", "block"),
            ("ordinary blocking", "classify"),
        ]:
            self.assertEqual(decide(phase, "Vote facts", facts.split()), expected)
        mixed = "feedback blocked waiting changes independent permitted "
        for extra, expected in [
            ("", "fix"), ("held", "until: merged"), ("review", "until: merged"),
            ("terminal", "release"), ("unsafe", "until: merged"),
        ]:
            self.assertEqual(decide(phase, "PR facts", (mixed + extra).split()), expected)
        self.assertEqual(decide(phase, "PR facts",
                                "feedback blocked waiting changes permitted".split()), "until: merged")

    def test_clarification_at_limit(self):
        phase = (self.skill / "phases/t3-start.md").read_text()
        blocked = "feedback blocked waiting "
        for limit, expected in [("restricted", "report"), ("exhausted", "disposition")]:
            for extra in ("checks", "held", "review"):
                facts = (blocked + limit + " " + extra).split()
                self.assertEqual(decide(phase, "PR facts", facts), "until: merged")
            self.assertEqual(decide(phase, "PR facts", (blocked + limit).split()), expected)
        self.assertEqual(decide(phase, "PR facts", (blocked + "exhausted unsafe").split()),
                         "disposition")
        self.assertEqual(decide(phase, "PR facts", (blocked + "restricted unsafe").split()),
                         "report")
        # Settle the capped review, then isolate an exempt request on the next sweep.
        self.assertEqual(decide(phase, "PR facts", (blocked + "exhausted changes").split()),
                         "disposition")
        budget = decide(phase, "Fix budget", ["spent", "ownerOnly"])
        facts = (blocked + "changes independent " + budget).split()
        self.assertEqual(decide(phase, "PR facts", facts), "fix")
        self.assertEqual(decide(phase, "PR facts", blocked.split()), "until: merged")

    def test_feedback_missed_approval_after_green(self):
        phase = (self.skill / "phases/t3-start.md").read_text()
        reports = (self.skill / "t3-return.md").read_text()
        def step(table, facts):
            return decide(phase, table, facts.split())

        for state in ("absent", "lost"):
            watch = step("Watch facts", "owner swept " + state)
            self.assertEqual(watch, "register")
            eligible = step("Wait eligibility", watch + " supported")
            wait = step("Blocked feedback", eligible + " authorized clarification")
            self.assertEqual(step("PR facts", "feedback blocked " + wait), "until: merged")
            self.assertEqual(step("Wait eligibility", "gap supported"), "uncovered")
            self.assertEqual(step("Wait eligibility", "register"), "uncovered")
            self.assertEqual(step("PR facts", "feedback checks"), "until: merged")
            self.assertEqual(step("PR facts", "feedback ready"), "request")
            # A green head was handed to the owner. The last sweep saw no vote.
            history = []
            ready = "feedback ready reported"
            self.assertEqual(step("PR facts", ready), "until: merged")
            history.append(("head-A", "APPROVED"))
            baseline = len(history)
            self.assertEqual(decide(reports, "Registration evidence", ["matching"]), "gap")
            self.assertEqual(decide(reports, "Registration evidence",
                                    ["active", "matching"]), "confirmed")
            self.assertFalse(history[baseline:])  # no wake
            # Explicit resume sweeps the full history, including the missed vote.
            for current, expected in [("head-B", "until: merged"), ("head-A", "decision")]:
                facts = ready
                for head, verdict in history:
                    if verdict == "APPROVED":
                        self.assertEqual(step("PR facts", facts + " candidate"), "assess")
                        if current == head:
                            facts += " approved"
                self.assertEqual(step("PR facts", facts), expected)
            self.assertEqual(step("Watch facts", "owner release active"), "unwatch")
            self.assertEqual(step("Watch facts", "owner release absent"), "done")

    def test_feedback_decision_evidence(self):
        reports = (self.skill / "t3-return.md").read_text()
        sources = dict(rows(reports, "Finding source"))
        self.assertEqual(sources, {"bot": "comment", "local": "comment", "self": "body"})
        facts = "feedback approved ready undecided"
        self.assertEqual(decide(reports, "PR facts", facts.split()), "decision with findings")
        for fault in ("blocked", "cleanupFailed"):
            self.assertEqual(decide(reports, "PR facts", facts.split() + [fault]), "blocked")
        for fields in ("count", "references", "sources"):
            evidence = {"count", "references", "sources"}
            self.assertEqual(decide(reports, "Decision evidence", evidence), "verified")
            self.assertEqual(decide(reports, "Decision evidence", evidence - {fields}), "unverified")

    def test_feedback_restack_on_approval(self):
        phase = (self.skill / "phases/t3-start.md").read_text()
        reports = (self.skill / "t3-return.md").read_text()

        def sweep(facts):
            return decide(phase, "PR facts", ("feedback " + facts).split())

        def report(facts):
            return decide(reports, "PR facts", facts.split())

        # A head the base left behind restacks unasked, approved or not.
        for facts in ("ready approved diverged", "ready approved diverged undecided",
                      "ready approved diverged checks", "approved diverged checks",
                      "diverged", "ready diverged", "diverged checks"):
            self.assertEqual(sweep(facts), "restack", facts)
        # A diverged head's candidate is assessed first, so the restack knows if it carries.
        self.assertEqual(sweep("diverged candidate checks"), "assess")
        self.assertEqual(sweep("diverged candidate held"), "until: merged")
        # A hold, a pending verdict, a limit on the push, owner changes or a blocker come first.
        self.assertEqual(sweep("ready approved diverged held"), "until: merged")
        self.assertEqual(sweep("ready approved diverged review"), "until: merged")
        self.assertEqual(sweep("ready approved diverged restricted"), "report")
        self.assertEqual(sweep("ready approved diverged changes"), "fix")
        self.assertEqual(sweep("diverged changes"), "fix")
        self.assertEqual(sweep("approved diverged blocked"), "report")
        self.assertEqual(sweep("terminal approved diverged"), "release")
        # An aborted restack is final, so no covered wait holds its report.
        for wait in ("review", "checks", "held", "clarification"):
            self.assertEqual(decide(phase, "Blocked feedback", ["final", "covered", "authorized", wait]),
                             "report", wait)
        # A carried head goes to decision, whose text renews the owner request first.
        self.assertEqual(sweep("ready approved"), "decision")
        self.assertEqual(sweep("ready approved undecided"), "decision with findings")
        # Edits win over an approval; a spent cap or a limit settles before a restack.
        self.assertEqual(sweep("diverged candidate changes"), "fix")
        self.assertEqual(sweep("diverged exhausted"), "disposition")
        self.assertEqual(sweep("diverged exhausted checks"), "until: merged")
        # Landing restacks too, ahead of CI and of verifying an approval.
        def landing(facts):
            return decide(phase, "PR facts", ("landing " + facts).split())

        for facts, action in {
                "diverged": "restack", "diverged checks": "restack",
                "ready diverged": "restack", "ready diverged candidate": "restack",
                "ready diverged reported": "restack",
                "diverged changes permitted": "fix", "diverged held": "until: merged",
                "diverged review": "until: merged", "diverged pending": "until: merged",
                "diverged restricted": "report", "diverged restricted checks": "until: merged",
                "diverged exhausted": "disposition",
                "diverged exhausted checks": "until: merged",
                "diverged blocked": "report", "diverged terminal": "release",
                # The restacked head goes to FINISH's own approval check.
                "ready candidate": "verify", "ready": "await owner"}.items():
            self.assertEqual(landing(facts), action, facts)
        # A monitor, and a route with no stay-through duty, never restack.
        for route in ("monitor", ""):
            for facts in ("ready approved diverged", "approved diverged checks", "diverged"):
                self.assertNotEqual(decide(phase, "PR facts", f"{route} {facts}".split()),
                                    "restack", f"{route} {facts}")
        # What becomes of the approval, then where the next sweep goes.
        for facts, approval in {
                "approvedBefore mechanicalPush mechanicalSince": "carried",
                "approvedBefore mechanicalPush": "dropped",       # drift adds up
                "approvedBefore": "dropped",                      # substantive, or an edit
                "mechanicalPush mechanicalSince": "dropped",      # an edit ended it earlier
                "approvedBefore mechanicalPush mechanicalSince dismissed": "dropped",
                "direct": "stands", "direct dismissed": "stands",
                "landing approvedBefore mechanicalPush mechanicalSince": "replay",
                "landing direct": "replay"}.items():
            self.assertEqual(decide(phase, "Carry facts", facts.split()), approval, facts)
        self.assertEqual(sweep("ready"), "request")
        # The report follows START's choice: diverged alone changes no event, and blocked wins.
        self.assertEqual(report("feedback restacking approved diverged ready"), "restack")
        self.assertEqual(report("feedback restacking diverged"), "restack")
        self.assertEqual(report("landing restacking ready diverged"), "restack")
        self.assertEqual(report("landing restacking blocked"), "blocked")
        self.assertNotEqual(report("monitor restacking"), "restack")
        self.assertEqual(report("feedback restacking approved diverged blocked"), "blocked")
        for facts in ("feedback approved held ready", "feedback approved ready",
                      "feedback approved blocked", "feedback ready"):
            self.assertEqual(report(facts + " diverged"), report(facts), facts)
        text = " ".join(phase.split())
        for phrase in ("set **restacking** for one report",
                       "On the feedback and landing routes diverged alone is never a failure "
                       "for blocked; on monitor it stays one",
                       "or a verified owner request to restack isn't met yet",
                       "a request only to restack sets **diverged** instead",
                       "on the feedback route never counts as unresolved work against an approval it came with",
                       "an exact replay keeps the approval, and any change, a version re-bump included, "
                       "needs a fresh one there",
                       "a completed review round covered or that **Fix** pushed",
                       "The **base key** of an attempt is the base branch with the base commit it restacks onto",
                       "with none, every restack is substantive",
                       "Classify the change cumulatively against the baseline head's own diff",
                       "any test fix included",
                       "when in doubt it isn't minor",
                       "or when the restack is substantive and no round remains",
                       "No Fix budget exemption covers a substantive restack",
                       "return the local branch to the pushed head, push nothing",
                       "A substantive push follows **Fix**'s post-push flow at once",
                       "A mechanical push draws no local review round",
                       "so one that an edit already ended never comes back",
                       "everything pushed since the head the owner approved, counted together",
                       "**Carried** holds for the feedback decision only",
                       "On landing only FINISH's **replay** rule decides",
                       "Say in this thread what you resolved and what became of the approval",
                       "First settle any local calls and record their round",
                       "run **Restack** steps 1 to 4 before any edit",
                       "An abort there ends this action with no edits",
                       "the one push carrying both is a fix, never a carry",
                       "A verified opt-out or direct approval of this head counts",
                       "say when the earlier approval no longer covers this head",
                       "Step 9's already-approved check counts only a verified approval of the current head",
                       "On a **carried** head, first reconcile Step 9's owner review request",
                       "set blocked and report that instead",
                       "Beyond a **Restack** carry, a stale approval never qualifies",
                       "no spent round makes it **exhausted**",
                       "landing keeps FINISH's replay rule"):
            self.assertIn(phrase, text)
        returns = " ".join(reports.split())
        for phrase in ("names the head it restacks and the base key it restacks onto",
                       "the one decision event after release stands in for a separate ready event"):
            self.assertIn(phrase, returns)
        self.assertNotIn("own-diff", phase)

    def test_t3_lifetime(self):
        doc = (self.skill / "phases/t3-start.md").read_text()
        for facts, expected in [
            ("verified supervised eligible landing", "land"),
            ("verified supervised eligible plannerLaunched granted landing", "land"),
            # A planner launch needs the positive grant fact, not just eligible.
            ("verified supervised eligible plannerLaunched landing", "stop"),
            ("verified supervised eligible plannerLaunched granted ungranted landing", "stop"),
            ("verified supervised eligible plannerLaunched granted landing reviewHandoff", "stop"),
            ("verified supervised eligible plannerLaunched granted landing feedback", "stop"),
            ("verified supervised plannerLaunched ungranted landing", "stop"),
            ("verified supervised eligible plannerLaunched ungranted landing", "stop"),
            ("verified supervised plannerLaunched landing", "stop"),
            ("verified supervised landing", "stop"),
            ("verified delegate eligible landing", "stop"),
            ("verified supervised eligible landing reviewHandoff", "stop"),
            ("verified supervised eligible landing local", "stop"),
            ("verified supervised eligible landing draftPR", "stop"),
        ]:
            self.assertEqual(decide(doc, "Assignment facts", facts.split()), expected, facts)
        for facts, expected in [
            ("delegate landing ready candidate", "return"),
            ("ready candidate", "handoff"),
            ("landing checks", "until: merged"),
            ("landing review", "until: merged"),
            ("landing ready reported", "until: merged"),
            ("landing ready held candidate", "until: merged"),
            ("landing ready reported candidate", "verify"),
            ("landing ready", "await owner"),
            ("landing ready candidate", "verify"),
            ("landing pending ready candidate", "until: merged"),
            ("landing terminal ready candidate", "release"),
            ("landing blocked ready candidate", "report"),
            ("landing lost ready candidate", "verify"),
            ("landing blocked waiting checks", "until: merged"),
            ("blocked waiting checks", "until: checks"),
            ("landing lost blocked checks", "report"),
            ("landing ready candidate review", "until: merged"),
        ]:
            self.assertEqual(decide(doc, "PR facts", facts.split()), expected, facts)

    def test_approval_and_recovery(self):
        doc = (self.skill / "phases/t3-start.md").read_text()

        def action(table, facts):
            return decide(doc, table, facts.split())

        for facts, result in [
            ("single equivalent pinned", "native"),
            ("single equivalent pinned auto", "stop"),
            ("single equivalent pinned stack", "stop"),
            ("single equivalent", "stop"),
            ("stacked pinned", "shared"),
            ("single stacked pinned equivalent", "stop"),
            ("stacked pinned stack", "stop"),
        ]:
            self.assertEqual(action("Merge facts", facts), result, facts)
        verified = "landing owner current clean ready gate pinned"
        self.assertEqual(action("Final facts", verified), "finish")
        for missing in verified.split():
            self.assertEqual(action("Final facts", verified.replace(missing, "")), "stop", missing)
        for blocker in ("hold", "changes", "parent", "failed", "unknown", "moved", "released"):
            self.assertEqual(action("Final facts", verified + " " + blocker), "stop", blocker)

        for facts, expected in [
            ("landing merged outstanding", "complete"),  # manual or confirmed async merge
            ("landing merged", "release"),  # duplicate after cleanup
            ("landing merged outstanding revoked", "release"),
            ("landing closedUnmerged outstanding", "release"),
            ("merged outstanding", "release"),  # delivery only
            ("landing unknown outstanding", "report"),
        ]:
            self.assertEqual(action("Terminal facts", facts), expected, facts)

        for facts, expected in [
            ("owner active", "reconcile"), ("swept absent", "reconcile"),
            ("owner swept unavailable", "gap"), ("owner swept uncertain", "gap"),
            ("owner active release", "unwatch"),
            ("owner swept active wrongMode", "unwatch"),
            ("owner swept active release", "unwatch"),
            ("owner active release", "unwatch"), ("owner absent release", "done"),
            ("owner lost release", "done"),
            ("owner swept absent release", "done"),
            ("owner swept uncertain release", "gap"),
            ("owner swept lost release", "done"),
        ]:
            self.assertEqual(action("Watch facts", facts), expected, facts)

    def test_quiet_registration_gap(self):
        doc = (self.skill / "phases/t3-start.md").read_text()
        for coverage in ("absent", "lost", "absent releasedByPrevious"):
            for event in ("approval", "hold"):
                for catch_up in (True, False):
                    with self.subTest(coverage=coverage, event=event, wake=catch_up):
                        self.simulate_gap(doc, coverage, event, catch_up)

    def simulate_gap(self, doc, coverage, event, catch_up):
        def action(table, facts):
            return decide(doc, table, facts.split())

        # The last read predates both the review and any accompanying hold.
        github = []
        effects = []
        self.assertEqual(action("Watch facts", coverage), "reconcile")
        self.assertEqual(action("PR facts", "landing ready"), "await owner")
        github.append("approval")
        if event == "hold":
            github.append("hold")
        self.assertEqual(action("Watch facts", coverage + " swept owner"), "register")
        # A host may baseline existing events with no wake. Model both cases.
        turns = (["wake"] if catch_up else []) + ["resume", "duplicate"]
        for turn in turns:
            pr = "landing ready reported"
            if "merged" in github:
                pr += " terminal"
            elif "answered" in github:
                pr += " held"
            elif "approval" in github and "answered" not in github:
                pr += " candidate"
            step = action("PR facts", pr)
            if step == "verify":
                facts = "landing owner current clean ready gate pinned"
                if "hold" in github:
                    facts += " hold"
                result = action("Final facts", facts)
                effects.append((turn, result))
                github.append("merged" if result == "finish" else "answered")
            elif step == "release":
                self.assertIn("merged", github)
            else:
                self.assertEqual(step, "until: merged")
            if "merged" in github:
                terminal = "landing merged"
                if "cleaned" not in github:
                    terminal += " outstanding"
                if action("Terminal facts", terminal) == "complete":
                    effects.append((turn, "cleanup"))
                    github.append("cleaned")
                    self.assertEqual(action("Watch facts", "owner active release"), "unwatch")
                    self.assertEqual(action("Watch facts", "owner swept absent release"), "done")
            else:
                self.assertEqual(action("Watch facts", "active owner swept"), "reuse")
        first = "wake" if catch_up else "resume"
        expected = [(first, "stop")] if event == "hold" else [(first, "finish"), (first, "cleanup")]
        self.assertEqual(effects, expected)

    def test_link_permission(self):
        assignment = (self.skill / "t3-assignment.md").read_text()
        routes = {"planner", "deliver", "follow", "land"}
        for route in routes:
            grant = {"active", "verified", "ownerGrant", "inScope", route}
            self.assertEqual(decide(assignment, "Link permission", grant), "authorized")
            for missing in grant:
                self.assertEqual(decide(assignment, "Link permission", grant - {missing}), "refuse")
            stops = {"revoked", "transferred", "assignmentReleased", "conflict", "optOut",
                     "delegate", "localOnly", "draftOnly", "inspectOnly"} | routes
            for stop in stops - {route}:
                self.assertEqual(decide(assignment, "Link permission", grant | {stop}), "refuse")
        for file, guards in {
            "host.md": ["Omit thread and environment overrides throughout",
                        "Call the selected tool once with only the verified full `url`",
                        "Only PRs may use **created**"],
            "t3-return.md": ["unfinished link check recorded against this exact disposition"],
            "t3-assignment.md": ["immediate planner or coordinator",
                                 "host accepts that mandate for this actor and unit",
                                 "Agent-authored launch arguments never supply permission"],
            "phases/t3-start.md": ["For deliver, follow or land", "after required reporting and **watch** release",
                                   "before final assignment hand-back",
                                   "release, revocation or transfer ends it immediately"],
            "link-completion.md": ["Exclude the final status message"],
        }.items():
            body = " ".join((self.skill / file).read_text().split())
            for guard in guards:
                self.assertIn(guard, body)

    def test_link_completion(self):
        policy = (self.skill / "link-completion.md").read_text()
        for ref in ("phases/t3-start.md", "t3-return.md", "SKILL.md", "t3-assignment.md"):
            self.assertIn("link-completion.md", (self.skill / ref).read_text())
        assignment = (self.skill / "t3-assignment.md").read_text()
        self.assertIn("No delegate, inspection or local-only route inherits this permission",
                      " ".join(assignment.split()))
        clear = {"fresh", "released", "clean", "postMergeDone", "dependenciesDone"}
        for state, expected in [
            ("pr merged", "complete"), ("issue open", "keep"),
            ("issue closed allFinished", "complete"), ("issue closed", "keep"),
            ("pr closedUnmerged", "keep"), ("pr closedUnmerged abandoned", "complete"),
            ("pr merged conflict", "keep"), ("pr issue merged", "keep"),
            ("pr merged closedUnmerged", "keep"), ("pr merged open", "keep"), ("issue closed allFinished reopened", "keep"),
            ("pr reopened", "keep"), ("issue reopened allFinished", "keep"),
        ]:
            facts = clear.union(state.split())
            self.assertEqual(decide(policy, "Completion facts", facts), expected, state)
            if expected == "complete":
                for missing in clear:
                    self.assertEqual(decide(policy, "Completion facts", facts - {missing}),
                                     "keep", (state, missing))

    def test_reclosure(self):
        doc = (self.skill / "link-completion.md").read_text()
        self.assertIn("latest reopen", doc)
        closed = {"issue", "closed", "allFinished", "fresh", "released", "clean",
                  "postMergeDone", "dependenciesDone"}
        self.assertEqual(decide(doc, "Completion facts", closed | {"reopened"}), "keep")
        self.assertEqual(decide(doc, "Completion facts", closed), "complete")

    def test_stack_recovery(self):
        policy = (self.skill / "link-completion.md").read_text()
        clear = {"fresh", "released", "clean", "postMergeDone", "dependenciesDone"}
        lower = clear.union({"pr", "merged"}) - {"postMergeDone"}
        upper = clear.union({"pr", "merged"}) - {"clean"}

        def sweep():
            layers = [decide(policy, "Completion facts", layer) for layer in (lower, upper)]
            issue = clear.union({"issue", "closed"})
            if layers == ["complete", "complete"]:
                issue.add("allFinished")
            return layers + [decide(policy, "Completion facts", issue)]

        self.assertEqual(sweep(), ["keep", "keep", "keep"])
        lower.add("postMergeDone")  # Plugin update verified.
        self.assertEqual(sweep(), ["complete", "keep", "keep"])
        upper.add("clean")  # Failed cleanup recovered.
        self.assertEqual(sweep(), ["complete"] * 3)
        upper.add("reopened")
        self.assertEqual(sweep(), ["complete", "keep", "keep"])

    def test_current_thread_links(self):
        fields = dict(rows(self.contract, "Link key"))["subject"].split()
        target = dict(environment="home", thread="planner", project="toolbox",
                      tracker="github", host="github.com", repository="org/a", kind="pr", identifier="12")
        self.assertEqual(set(fields), set(target))

        def action(link, source="agent", omit=(), extra=()):
            facts = {"t3", "authorized", "complete", "listed", "owned", "idle",
                     "supported", "pr", source, *extra} - set(omit)
            if all(link.get(k) == target[k] for k in fields):
                facts.add("exact")
            return decide(self.contract, "Link facts", facts)

        self.assertEqual(action(target), "unlink_pull_request")
        self.assertEqual(action(target, "created"), "unlink_pull_request")
        for conflict in ("conflict", "absent", "issue", "manual", "stack",
                         "stack-dismissed", "unknown", "created", "duplicate"):
            self.assertEqual(action(target, extra=[conflict]), "retain", conflict)
        for key in fields:
            self.assertEqual(action(dict(target, **{key: "other"})), "retain", key)
        for source in ("manual", "stack", "stack-dismissed", "unknown"):
            self.assertEqual(action(target, source), "retain", source)
        for fact in ("authorized", "owned", "listed", "complete", "idle", "supported"):
            self.assertEqual(action(target, omit=[fact]), "retain", fact)
        self.assertEqual(action(target, omit=["t3"]), "noop")
        target.update(thread="implementer", kind="issue")
        for source in ("agent", "manual", "created", "unknown"):
            expected = "unlink_issue" if source == "agent" else "retain"
            self.assertEqual(action(target, source, omit=["pr", "idle"], extra=["issue"]),
                             expected, source)

    def test_planner_after_review_delivery(self):
        receipt = (self.skill / "t3-return.md").read_text()
        policy = (self.skill / "link-completion.md").read_text()
        # A ready event is no longer current after the owner merges.
        event = {"sender", "intent", "duplicate", "stale"}
        self.assertEqual(decide(receipt, "Receipt facts", event), "ignore")
        delayed = (event - {"duplicate"}) | {"unseen"}
        self.assertEqual(decide(receipt, "Receipt facts", delayed), "historical")
        self.assertEqual(decide(receipt, "Receipt facts", delayed | {"unverified"}), "flag")
        self.assertIn("owner request to recheck completed links", " ".join(receipt.split()))
        recovery = {"owner", "authorized", "bound", "allEdges", "recorded", "fresh"}
        self.assertEqual(decide(receipt, "Planner recovery", recovery | {"stale"}), "check")
        for missing in recovery:
            self.assertEqual(decide(receipt, "Planner recovery", recovery - {missing}), "stop")
        for stop in ("peer", "conflict", "unverified"):
            self.assertEqual(decide(receipt, "Planner recovery", recovery | {stop}), "stop")
        facts = {"pr", "merged", "fresh", "released", "clean", "dependenciesDone"}
        self.assertEqual(decide(policy, "Completion facts", facts), "keep")
        self.assertEqual(decide(policy, "Completion facts", facts | {"postMergeDone"}), "complete")

    def test_child_link_recovery(self):
        receipt = (self.skill / "t3-return.md").read_text()
        facts = {"owner", "authorized", "bound", "recorded", "fresh", "allEdges"}
        for extra in ("archived", "missingHistory", "conflict", "peer"):
            self.assertEqual(decide(receipt, "Planner recovery", facts | {extra}), "stop")
        self.assertIn("both launches and all three threads", " ".join(receipt.split()))

    def test_duplicate_watch_coverage(self):
        receipt = (self.skill / "t3-return.md").read_text()
        event = {"sender", "intent", "current", "duplicate"}
        for extra, result in [(set(), "ignore"), ({"pendingLinks"}, "recover")]:
            self.assertEqual(decide(receipt, "Receipt facts", event | extra), result)
        self.assertIn("For both **ignore** and **recover**, reconcile any pending watch assessment",
                      " ".join(receipt.split()))

    def test_link_recovery(self):
        receipt = (self.skill / "t3-return.md").read_text()
        duplicate = {"sender", "intent", "duplicate", "pendingLinks"}
        self.assertEqual(decide(receipt, "Receipt facts", duplicate), "flag")
        duplicate.add("current")
        self.assertEqual(decide(receipt, "Receipt facts", duplicate), "recover")
        self.assertEqual(decide(receipt, "Receipt facts", duplicate | {"stale"}), "flag")
        self.assertEqual(decide(receipt, "Receipt facts", duplicate | {"racing"}), "pending")
        self.assertEqual(decide(receipt, "Receipt facts", duplicate | {"unseen"}), "flag")
        for pair in ("stale current", "duplicate unseen", "unseen pendingLinks"):
            racing = {"sender", "racing"}.union(pair.split())
            self.assertEqual(decide(receipt, "Receipt facts", racing), "flag")
        stale = (duplicate - {"current"}) | {"stale"}
        self.assertEqual(decide(receipt, "Receipt facts", stale), "retire")
        self.assertEqual(decide(receipt, "Receipt facts", stale | {"unverified"}), "flag")
        self.assertEqual(decide(receipt, "Receipt facts", stale - {"duplicate"}), "flag")
        self.assertEqual(decide(receipt, "Receipt facts", (stale - {"duplicate"}) | {"unseen"}), "flag")
        for facts, expected in [
            ("t3 authorized complete listed absent agent", "retain"),
            ("t3 authorized complete listed absent created", "retain"),
            ("t3 authorized complete listed absent owned", "done"),
            ("t3 authorized complete listed absent", "done"),
            ("authorized complete listed absent", "noop"),
            ("t3 authorized complete listed absent exact", "retain"),
            ("t3 authorized complete listed exact manual owned idle supported pr", "retain"),
            ("t3 authorized complete listed exact agent owned idle supported pr", "unlink_pull_request"),
            ("t3 authorized listed exact agent owned idle supported pr", "retain"),
        ]:
            self.assertEqual(decide(self.contract, "Link facts", facts.split()), expected)
        for facts, expected in [
            ("lost", "pending"), ("failed", "pending"), ("verified absent", "done"),
            ("absent", "pending"), ("verified superseded pending unchanged", "retire"),
            ("verified conflict absent", "pending"), ("verified superseded conflict", "pending"),
            ("conflict pending unchanged", "quiet"), ("verified present absent", "pending"),
            ("verified present", "pending"), ("pending unchanged", "quiet"),
        ]:
            self.assertEqual(decide(self.contract, "Link result", facts.split()), expected)

    def test_return_binding(self):
        doc = (self.skill / "t3-return.md").read_text()
        for ref in ("SKILL.md", "t3-assignment.md", "phases/t3-start.md"):
            self.assertIn("t3-return.md", (self.skill / ref).read_text())
        binding = dict(originEnvironmentId="remote", originThreadId="planner",
                       environmentId="local", threadId="issue", repository="repo",
                       issue=65, launch="launch-1")
        fields = dict(rows(doc, "Record"))["binding"].split()
        self.assertEqual(set(fields), set(binding))

        def recover(source, current):
            facts = {source}
            if all(current.get(k) == binding[k] for k in fields):
                facts.add("matched")
            return decide(doc, "Source facts", facts)

        for conflict in ("standalone authorized matched", "delegated authorized matched",
                         "standalone delegated"):
            self.assertEqual(decide(doc, "Source facts", conflict.split()), "local")
        assignment = (self.skill / "t3-assignment.md").read_text()
        extra = dict(rows(assignment, "Launch record"))["independent"].split()
        original = dict(binding, ownerRequest="item", projectId="project", provider="codex",
                        model="chosen", originRole="planner", originCheck="check independent", reporting=True)
        self.assertEqual(set(extra), original.keys() - binding.keys())

        def report_binding_matches(current):
            return recover("authorized", current) == "notify" and all(
                current.get(k) == original[k] for k in extra)

        self.assertTrue(report_binding_matches(dict(original, runId="new")))
        for key in original:
            for value in (None, "changed"):
                self.assertFalse(report_binding_matches(dict(original, **{key: value})), key)

        resumed = dict(binding, runId="new", title="other", peer="other")
        self.assertEqual(recover("authorized", resumed), "notify")
        for key in binding:
            for value in (None, "other"):
                self.assertEqual(recover("authorized", dict(resumed, **{key: value})),
                                 "local", key)
        for source, action in [("delegated", "completion"), ("standalone", "none"),
                               ("peer", "local"), ("unknown", "local")]:
            self.assertEqual(recover(source, resumed), action)

    def test_planner_updates(self):
        policy = (self.skill / "planner-updates.md").read_text()
        for entry in ("SKILL.md", "roles/planner.md", "messaging.md", "t3-return.md"):
            self.assertIn("planner-updates.md", (self.skill / entry).read_text())
        for facts, expected in (
            ("status unknown", "summarize"),
            ("question routine", "answer"),
            ("required unknown", "deliver"),
            ("local bound-child owner-relay tracker-down", "flag"),
            ("local bound-child owner-relay tracker-down delivered continuous", "quiet"),
            ("local owner-relay tracker-down", "quiet"),
            ("t3 bound-child owner-relay tracker-down", "quiet"),
            ("t3 bound-child owner-relay tracker-silent", "quiet"),
            ("local bound-child owner-relay tracker-silent", "flag"),
            ("local bound-child owner-relay tracker-silent delivered continuous", "quiet"),
            ("local owner-relay tracker-silent", "quiet"),
            ("local bound-child owner-relay tracker-conflict", "flag"),
            ("local bound-child owner-relay tracker-conflict delivered continuous", "quiet"),
            ("local owner-relay tracker-conflict", "quiet"),
            ("t3 bound-child owner-relay tracker-conflict", "quiet"),
            ("local bound-child owner-relay refuted", "quiet"),
            ("local bound-child owner-relay superseded", "quiet"),
            ("need unknown", "quiet"),  # unverified peer receipt alone
            ("gap need unknown", "flag"),
            ("gap need unknown delivered continuous", "quiet"),
            ("verified routine", "quiet"),
            ("verified need", "notify"),
            ("verified need delivered continuous", "quiet"),
            ("verified need changed-head delivered continuous", "quiet"),
            ("verified need changed-head delivered continuous fresh-approval", "notify"),
            ("verified need delivered continuous reopened", "notify"),
            ("verified need delivered", "notify"),
            ("required verified need delivered continuous", "deliver"),
            ("need changed-head unknown-gate", "quiet"),
            ("verified resolved surfaced affects-owner delivered continuous", "quiet"),
            ("verified need resume model-change delivered continuous", "quiet"),
            ("verified need resume history-missing", "notify"),
            ("verified resolved surfaced", "quiet"),
            ("verified resolved affects-owner", "quiet"),
            ("verified resolved surfaced affects-owner", "notify"),
        ):
            with self.subTest(facts=facts):
                signals = set(facts.split())
                signals.add(decide(policy, "Request facts", signals))
                self.assertEqual(decide(policy, "Planner facts", signals), expected)

    def test_final_relay_without_planner(self):
        messaging = " ".join((self.skill / "messaging.md").read_text().split())
        self.assertIn("A coordinator or unpinned session with no parent relays "
                      "the need directly to the owner", messaging)

    def test_status_entry(self):
        for entry in ("SKILL.md", "roles/planner.md"):
            opening = (self.skill / entry).read_text().split("planner-updates.md", 1)[0]
            self.assertIn("status questions", " ".join(opening.split()))
        policy = (self.skill / "planner-updates.md").read_text()
        self.assertNotIn("| Progress facts |", policy)
        self.assertEqual(decide(policy, "Planner facts", {"status", "routine"}), "summarize")

    def test_idle_planner_after_481(self):
        doc = (self.skill / "t3-return.md").read_text()
        # The independent implementer's separately authorized merge already
        # happened. The planner has no watch or polling step.
        self.assertIn('`mode: "queue"`', doc)
        self.assertIn("`t3_thread_send`", doc)
        self.assertIn("T3 issue report v1", (self.skill / "SKILL.md").read_text())
        template = next(line.strip() for line in doc.splitlines()
                        if line.startswith("    T3 issue report v1"))
        self.assertEqual(template.split(" | "), ["T3 issue report v1", "repository #issue",
                                                "PR URL", "event", "SHA", "next action"])
        # A watch wake and a resume straddle the planner's processing turn.
        inbox, dispositions = [], set()
        for wake in ("self-merge", "duplicate", "resume"):
            event = decide(doc, "PR facts", {"merged", "closed", "approved"})
            key = (65, 481, event, "merge-sha")
            previous = "delivered" if key in dispositions else "queued" if key in inbox else "new"
            if decide(doc, "Delivery facts", {"verified", previous}) == "queue":
                inbox.append(key)
            if wake == "duplicate":
                for incoming in inbox:
                    facts = {"sender", "intent", "current", "unseen"}
                    if decide(doc, "Receipt facts", facts) == "record":
                        dispositions.add(incoming)
                        policy = (self.skill / "planner-updates.md").read_text()
                        self.assertEqual(decide(policy, "Planner facts",
                                                {"verified", "resolved"}), "quiet")
        self.assertEqual(inbox, [(65, 481, "merged", "merge-sha")])
        self.assertEqual(dispositions, set(inbox))

    def test_report_entry_and_receipt(self):
        doc = (self.skill / "t3-return.md").read_text()
        prefix = "T3 issue report v1 | "
        self.assertIn(prefix, (self.skill / "SKILL.md").read_text())
        for role, source, payload, expected in [
            ("planner", "peer", prefix + "repo #65", "verify"),
            ("coordinator", "peer", prefix + "repo #42", "verify"),
            ("planner", "user", prefix + "repo #65", "skip"),
            ("implementer", "peer", prefix + "repo #65", "skip"),
            ("planner", "peer", "quoted " + prefix, "skip"),
            ("planner", "peer", "T3 issue report v10 | ", "skip"),
        ]:
            facts = {role, source}
            if payload.startswith(prefix):
                facts.add("prefix")
            self.assertEqual(decide(doc, "Entry facts", facts), expected)

        saved = "record coordinator authorized verified".split()
        for state, expected in [("unsent", "report"), ("pending", "reconcile"),
                                ("uncertain", "local"), ("unsent pending", "local")]:
            facts = saved + state.split()
            self.assertEqual(decide(doc, "Upward report", facts), expected)
            for missing in ("authorized", "verified"):
                self.assertEqual(decide(doc, "Upward report", set(facts) - {missing}), "local")
        self.assertEqual(decide(doc, "Upward report", saved[1:] + ["unsent"]), "retain")
        local = "approved member epic issue launched child noPR local evidence localComplete".split()
        self.assertEqual(decide(doc, "Child facts", local), "verify")
        for missing in local:
            self.assertEqual(decide(doc, "Child facts", set(local) - {missing}), "flag")
        self.assertEqual(decide(doc, "PR facts", "local complete noPR evidence".split()), "local complete")
        self.assertEqual(decide(doc, "PR facts", "local complete noPR ready".split()), "blocked")
        self.assertIn("unit <ordinal> blocked", doc)
        pending = "epic approved ordinal pending evidence".split()
        self.assertEqual(decide(doc, "Unit blocker", pending), "verify")
        for field in pending:
            self.assertEqual(decide(doc, "Unit blocker", set(pending) - {field}), "flag")
        self.assertEqual(decide(doc, "Unit blocker", pending + ["conflicting"]), "flag")
        outcomes = {}
        for child, facts in [(42, "approved member epic issue launched child hasPR github"),
                             (43, "approved member epic issue launched hasPR github"),
                             (44, "member epic issue launched child hasPR github")]:
            outcomes[child] = decide(doc, "Child facts", facts.split())
        self.assertEqual(outcomes, {42: "verify", 43: "flag", 44: "flag"})

        prelaunch = "approved member epic issue prelaunch hasPR github".split()
        self.assertEqual(decide(doc, "Child facts", prelaunch + ["blocked"]), "verify")
        self.assertEqual(decide(doc, "Child facts", prelaunch + ["ready"]), "flag")
        self.assertEqual(decide(doc, "Child facts", prelaunch[:-1] + ["blocked"]), "flag")
        for extra, result in [("prelaunch", "verify"), ("launched child", "verify"),
                              ("launched", "flag"), ("prelaunch uncertain", "flag"),
                              ("prelaunch launched", "flag"), ("launched child hasPR", "flag")]:
            facts = ("approved member epic issue blocked noPR " + extra).split()
            self.assertEqual(decide(doc, "Child facts", facts), result)

        # A planner may run before the sender has saved the tool result.
        for facts, expected in [
            ("sender racing", "pending"),
            ("sender intent current unseen", "record"),
            ("sender intent current duplicate", "ignore"),
            ("sender intent duplicate", "flag"),
            ("sender intent stale", "flag"),
            ("sender intent stale duplicate", "ignore"),
            ("intent stale", "flag"),
            ("sender duplicate", "flag"),
            ("sender intent conflicting duplicate", "flag"),
            ("sender intent unverified duplicate", "flag"),
            ("sender intent unseen", "flag"),
        ]:
            self.assertEqual(decide(doc, "Receipt facts", facts.split()), expected, facts)

    def test_release_and_recovery(self):
        doc = (self.skill / "t3-return.md").read_text()
        # Review handoff releases coverage even if the ready report is pending.
        for facts, expected in [
            ("ready", "ready"), ("ready cleanupFailed", "blocked"),
            ("released", "none"), ("resumed merged cleanupFailed", "merged"),
            ("resumed closed", "closed"),
            # A child limited to local work, or stopped by a later hold, keeps
            # terminal PR events and is otherwise blocked.
            ("local merged", "merged"), ("local closed", "closed"), ("local ready", "blocked"),
            ("local monitor approved ready", "blocked"),
            # #548: coordinator children default to feedback, which a local limit also blocks.
            ("local feedback approved ready", "blocked"),
            ("local feedback approved ready undecided", "blocked"),
            ("blocked", "blocked"), ("blocked ready", "blocked"), ("blocked merged", "merged"),
        ]:
            self.assertEqual(decide(doc, "PR facts", facts.split()), expected, facts)
        # An ended run with no receipt must never cause another send.
        for facts, expected in [
            ("verified new narrower", "local"),
            ("verified delivered narrower", "retain"),
            ("verified queued narrower", "retain"),
            ("stale narrower", "retain"),
            ("verified new", "queue"),
            ("verified queued", "retain"),
            ("verified queued releasing", "surface"),
            ("verified queued ended", "local"),
            ("verified ended delivered", "retain"),
            ("verified failed absent narrower", "local"),
            ("verified failed absent safeRetry unknown", "local"),
        ]:
            self.assertEqual(decide(doc, "Delivery facts", facts.split()), expected, facts)

    def test_notification_failures(self):
        doc = (self.skill / "t3-return.md").read_text()
        for facts, result in [("closed", "closed"), ("blocked ready", "blocked"),
                              ("ready", "ready"), ("approved", "none"),
                              ("pending", "none")]:
            self.assertEqual(decide(doc, "PR facts", facts.split()), result)
        for facts, result in [("new", "local"), ("verified unknown", "local"),
                              ("verified failed", "local"), ("verified queued", "retain"),
                              ("verified delivered", "retain"),
                              ("verified failed absent", "local"),
                              ("verified failed absent safeRetry", "queue"),
                              ("verified unknown absent", "local"),
                              ("verified unknown new", "local"),
                              ("verified conflicting failed absent", "local"),
                              ("verified unknown queued", "local"),
                              ("verified stale new", "retain")]:
            self.assertEqual(decide(doc, "Delivery facts", facts.split()), result, facts)

    def test_capabilities(self):
        routes = {host: columns for host, *columns in rows(self.contract, "Host")}
        self.assertEqual(routes["t3"], ["context", "bounded delegation or explicit independent threads",
                                       "task completion or verified reports", "foreground START and authorized landing"])
        self.assertIn("local, cloud, antigravity, t3", self.contract)
        backend = self.root / "spawn/skills/spawn/backends/t3.md"
        self.assertIn("delegate_task", backend.read_text())
        for host in ("standalone", "unknown"):
            self.assertEqual(routes[host], ["context", "unsupported", "unsupported", "unsupported"])
        self.assertEqual(routes["runner"], ["foreign charter", "unsupported", "runner", "runner waits"])
        self.assertEqual(routes["projects"], ["none", "project chat", "thread", "harness"])
        self.assertEqual(routes["local"][1:3], ["local", "SendMessage"])
        self.assertEqual(routes["cloud"][1:3], ["cloud", "unsupported"])


if __name__ == "__main__":
    unittest.main()
