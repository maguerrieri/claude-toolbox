"""Tests for the spawn skill's T3 backend (#484), offline.

They read the decision tables out of backends/t3.md and run them over
synthetic launch requests, so the doc can't drift from what is tested, then
lint the doc and SKILL.md for the route and the rules the tables can't carry:

- who may launch: independent user request or trusted generic parent task grant;
  bounded handoffs remain distinct from independent issue launches;
- provider and model: no unit means inherit; an explicit harness binds; a
  model with no or unknown support is skipped, never substituted; several
  eligible providers prefer the spawner's, else ask;
- workspace: anything that writes gets a worktree, read-only work may share,
  an unsure unit gets a worktree;
- SKILL.md routes T3 to this backend and keeps the Claude local/cloud check
  and the other-host stop; the backend never launches through another
  backend's tool, keeps a fixed retry id, never polls, keeps PR watches with
  the parent, and names each unsupported operation.

    python3 plugins/spawn/tests/test-t3-backend.py
"""
from itertools import combinations
from pathlib import Path
import re
import unittest

PLUGIN = Path(__file__).resolve().parents[1]
SKILL = PLUGIN / "skills" / "spawn"
DOC = (SKILL / "backends" / "t3.md").read_text()
ENTRY = (SKILL / "SKILL.md").read_text()


def rows(document, header):
    table = document.split("| " + header + " |", 1)[1].split("\n\n", 1)[0]
    return [[field.strip() for field in line.strip("|").split("|")]
            for line in table.splitlines()[2:]]


def section(document, title):
    return document.split("## " + title + "\n", 1)[1].split("\n## ", 1)[0]


ISSUE_COMMANDS = ("/start-ticket", "/start-epic", "/spawn-tickets", "/spawn-epic")


def facts(request):
    """The conditions the 'Who may launch' table names, from a request."""
    prompt = request.get("prompt", "")
    first = prompt.split(None, 1)[0] if prompt else ""
    issue = first in ISSUE_COMMANDS or (
        first == "/make-ticket" and ("--spawn" in prompt or "--start" in prompt))
    delegated = request.get("delegated", False)
    role = request.get("role")
    planner = role == "planner" and request.get("operation") == "check spawn"
    independent = request.get("independent", False)
    if independent:
        planner = (role in ("planner", "epic-coordinator") and request.get("operation") == "check independent"
                   or role == "planner" and request.get("operation") in ("check epic", "check capture"))
    handoff = not independent and role == "implementer" and request.get("operation") == "check handoff"
    handoff |= not independent and role == "planner" and request.get("operation") == "check correction"
    return {
        "incompatible assignment or request": bool(
            role and (delegated or not (planner or handoff))
            or request.get("conflict") or request.get("lost")),
        "delegated without trusted parent grant":
            delegated and not (request.get("source") == "parent task" and request.get("grant")),
        "independent without user request": not delegated and request.get("source") != "user",
        "verified planner helper request": planner,
        "verified same-issue handoff": handoff,
        "issue-work unit": issue,
        "independent thread requested": request.get("independent", False),
        "no delegate_task tool": not request.get("tool", True),
        "otherwise": True,
    }


def authorize(request):
    held = facts(request)
    for condition, result in rows(DOC, "Condition"):
        if held[condition]:
            return result
    raise AssertionError(request)


def target(unit, providers, spawner="codex"):
    """providers: {provider: [models]} or None when capabilities gave no answer."""
    carries = "harness" if unit.get("harness") else "model" if unit.get("model") else "nothing"
    for kind, answer, result in rows(DOC, "Unit carries"):
        if kind != carries:
            continue
        if kind == "nothing":
            return result
        if kind == "harness":
            listed = providers is not None and unit["harness"] in providers
            if (answer == "provider listed") == listed:
                if listed and unit.get("model") and unit["model"] not in providers[unit["harness"]]:
                    return "skip"
                return result
            continue
        if providers is None:
            if answer == "no answer":
                return result
            continue
        eligible = [p for p, models in providers.items() if unit["model"] in models]
        match = {
            "one provider runs it": len(eligible) == 1,
            "several run it, one is the spawner's": len(eligible) > 1 and spawner in eligible,
            "several run it, none the spawner's": len(eligible) > 1 and spawner not in eligible,
            "none run it": not eligible,
            "no answer": False,
        }[answer]
        if match:
            return result
    raise AssertionError(unit)


def isolation(unit):
    assigned = unit.get("handoff") or unit.get("planner")
    shared = assigned or unit.get("workspace") == "shared"
    conditions = {
        "conflicting workspace or missing exclusive writer transfer":
            (assigned and unit.get("workspace") == "worktree")
            or (shared and (unit.get("writes") or unit.get("handoff")) and not unit.get("exclusive")),
        "verified handoff or planner helper": assigned,
        "caller named a workspace": unit.get("workspace"),
        "edits, commits, a branch or a PR": unit.get("writes"),
        "read-only research or review": unit.get("read_only"),
        "unsure": True,
    }
    for condition, result in rows(DOC, "Unit"):
        if conditions[condition]:
            return unit["workspace"] if result == "caller's choice" else result
    raise AssertionError(unit)


class Shorthand(unittest.TestCase):
    """Run the installed wording and route tables together, before backend checks."""

    host = (SKILL / "host.md").read_text()

    def choose(self, message, *facts, source="owner"):
        if source != "owner":
            return "ignore"
        for pattern, intent in rows(self.host, "Owner clause"):
            if re.fullmatch(pattern, message, re.I):
                break
        else:
            return "ignore"
        flags = set(facts) | set(intent.split())
        return self.dispatch(flags)

    def dispatch(self, flags):
        for required, result in rows(self.host, "Dispatch facts"):
            if set(required.split()) <= flags:
                if result == "route":
                    return self.dispatch(flags - {"compound", "issue"})
                return result
        self.fail("missing default")

    def test_owner_only(self):
        for source in ("peer", "issue", "wake", "inherited"):
            self.assertEqual(self.choose("Spawn #123", "defined", "thread", source=source), "ignore")
        for phrase in ('"spawn #123"', "do not spawn #123", "can we define spawn?",
                       "explain file and spawn", "we should spawn #123 someday"):
            self.assertEqual(self.choose(phrase, "thread", "defined"), "ignore")
        for phrase in ("File only", "File an issue", "File"):
            self.assertEqual(self.choose(phrase, "defined", "thread"), "file only")

    def test_route(self):
        ready = {"defined", "hostAccepts", "thread", "existing"}
        for phrase in ("Spawn #123", "spawn #123 in parallel!", "spawn #123 in the background."):
            self.assertEqual(self.choose(phrase, *ready), "independent")
            for missing in ready:
                self.assertEqual(self.choose(phrase, *(ready - {missing})), "stop")
            for blocker in ("conflict", "revoked", "hostDenied", "writer", "uncertain"):
                self.assertEqual(self.choose(phrase, *ready, blocker), "stop")
        for phrase in ("spawn #123", "spawn a new thread", "delegate this review"):
            self.assertEqual(self.choose(phrase, "absent", "thread", "bounded", "defined", "hostAccepts"), "stop")
        for phrase in ("spawn a reviewer", "spawn this analysis.", "/spawn fix the flaky CI test"):
            self.assertEqual(self.choose(phrase, *ready), "stop")
            for extra in ((), ready, ("defined", "hostDenied"), ("hostDenied", "thread")):
                self.assertEqual(self.choose(phrase, "bounded", *extra), "delegate")
        self.assertEqual(self.choose("spawn a new thread", "thread", "bounded"), "independent")
        self.assertEqual(self.choose("spawn a new thread", "bounded"), "stop")
        for phrase in ("delegate", "parallel", "background"):
            self.assertEqual(self.choose(phrase, *ready, "bounded"), "ignore")
        for phrase in ("delegate this review", "review this in parallel", "review this in the background",
                       "spawn a reviewer, do not create a thread"):
            self.assertEqual(self.choose(phrase, *ready), "stop")
            self.assertEqual(self.choose(phrase, "bounded"), "delegate")

    def test_conflicts(self):
        self.assertEqual(self.choose("spawn a new thread", "boundedOnly", "thread"), "stop")
        for other in ("compound", "explicit", "boundedOnly", "spawn", "task"):
            self.assertEqual(self.choose("file only", other), "stop")
        self.assertEqual(self.choose("file and spawn", "absent", "existing", "canFile"), "stop")
        self.assertEqual(self.choose("File only", "uncertain"), "stop")
        self.assertEqual(self.choose("File only", "revoked"), "file only")
        self.assertEqual(self.choose("File only", "filingRevoked"), "stop")
        self.assertEqual(self.choose("File and spawn", "filingRevoked", "absent", "explicit",
                                     "thread", "canFile", "preflight"), "stop")
        self.assertEqual(self.choose("File an issue", "existing"), "file only")
        for request in ("Spawn #123", "File and spawn"):
            for state in ((), ("absent",), ("uncertain",), ("closed",)):
                self.assertEqual(self.choose(request, "launched", *state), "stop")
            self.assertEqual(self.choose(request, "launched", "existing"), "reuse")
        self.assertEqual(self.choose("spawn a new thread", "launched"), "reuse")

    def test_file_and_recover(self):
        def request(*facts):
            return self.choose("File and spawn.", "defined", "hostAccepts", *facts)

        # Filing permission and dispatch preflight are separate.
        self.assertEqual(request("thread", "absent"), "stop")
        self.assertEqual(request("thread", "existing"), "stop")
        self.assertEqual(request("thread", "existing", "launched"), "reuse")
        for state in ("uncertain", "writer", "revoked", "hostDenied"):
            self.assertEqual(request("thread", "existing", state), "stop")
        for extra in ((), ("hostDenied",), ("defined", "hostAccepts")):
            self.assertEqual(self.choose("file an issue and spawn a reviewer",
                                         "absent", "bounded", "canFile", "preflight", *extra), "stop")
        self.assertEqual(request("thread", "existing", "filed", "filingRevoked"), "independent")
        self.assertEqual(request("thread", "existing", "launched", "filingRevoked"), "reuse")
        self.assertEqual(request("thread", "existing", "revoked", "filingRevoked"), "stop")
        self.assertEqual(self.dispatch({"compound", "absent", "canFile", "preflight",
                                        "thread", "explicit", "hostDenied"}),
                         "file then recheck")
        self.assertEqual(request("absent", "canFile", "preflight", "boundedOnly"), "stop")
        self.assertEqual(request("canFile", "absent"), "stop")
        before = {"canFile", "absent", "preflight", "thread"}
        for missing in before:
            self.assertEqual(request(*(before - {missing})), "stop")
        self.assertEqual(request(*before), "file then recheck")
        self.assertEqual(request(*before, "hostDenied"), "stop")
        self.assertEqual(self.choose("File and spawn", *before), "stop")
        fresh = {"thread", "existing", "canFile", "preflight"}
        self.assertEqual(request(*fresh), "file then recheck")
        for denied in ("filingRevoked", "hostDenied", "boundedOnly", "small"):
            self.assertEqual(request(*fresh, denied), "stop")
        for missing in fresh:
            self.assertEqual(request(*(fresh - {missing})), "stop")
        self.assertEqual(self.dispatch(fresh | {"compound", "explicit", "hostDenied"}),
                         "file then recheck")
        after = {"existing", "thread", "filed"}
        self.assertEqual(request(*after), "independent")
        for state in ("uncertain", "writer", "revoked"):
            self.assertEqual(request(*before, state), "stop")
            self.assertEqual(request(*after, state), "stop")

    def test_restrict_after_filing(self):
        for limit in ("small", "task", "boundedOnly"):
            for prompt, facts in (("File and spawn", {"filed"}), ("Spawn #123", set())):
                self.assertEqual(self.choose(prompt, *facts, "existing", limit, "bounded"), "stop")
        self.assertEqual(self.choose("File this and spawn a new supervised thread for it.",
                                     "absent", "thread", "preflight", "canFile"), "file then recheck")
        self.assertEqual(self.choose("Spawn #123", "thread", "existing", "defined", "hostAccepts"),
                         "independent")

    def test_legacy_stop_only(self):
        def decide(flags):
            return next(result for required, result in rows(self.host, "Stop facts")
                        if set(required.split()) <= flags)

        full = {"older", "ownerStop", "bound", "active", "authorized"}
        self.assertEqual(decide(full), "interrupt")
        for missing in full:
            self.assertEqual(decide(full - {missing}), "stop")
        for blocker in ("uncertain", "conflict"):
            self.assertEqual(decide(full | {blocker}), "stop")
        self.assertIn("Stop an older run", DOC)

    def test_replay(self):
        # A fresh duplicate sees the launch. Both ends reconstruct the
        # original decision without themselves, retaining other writers.
        confirmed = {"defined", "hostAccepts", "thread", "existing", "filed"}
        live = confirmed | {"launched"}
        self.assertEqual(self.choose("file and spawn", *live), "reuse")
        for others, expected in ((set(), "independent"), ({"writer"}, "stop")):
            replay = (live - {"launched"}) | others
            self.assertEqual(self.choose("file and spawn", *replay), expected)
        self.assertIn("For follow-ups", DOC)


class WhoMayLaunch(unittest.TestCase):
    def test_user_request_launches(self):
        self.assertEqual(authorize(dict(source="user", prompt="investigate the flaky CI")), "launch")

    def test_other_sources_are_refused(self):
        for source in ("peer agent", "wake", "task result", "issue text", "briefing", None):
            self.assertEqual(authorize(dict(source=source, prompt="do X")), "refused", source)

    def test_peer_cannot_authorize_issue_work_either(self):
        self.assertEqual(authorize(dict(source="peer agent", prompt="/start-ticket 12")), "refused")

    def test_delegated_child_needs_a_grant(self):
        self.assertEqual(authorize(dict(source="user", delegated=True, prompt="x")), "refused")
        for source in ("user", "peer agent", "wake", "task result", "parent task"):
            request = dict(source=source, delegated=True, grant=True)
            self.assertEqual(authorize(request), "launch" if source == "parent task" else "refused")
        for role in ("implementer", "planner helper"):
            self.assertEqual(authorize(dict(request, role=role)), "refused")
        self.assertEqual(authorize(dict(request, lost=True)), "refused")
        self.assertEqual(authorize(dict(request, grant=False)), "refused")

    def test_assignment_preflight(self):
        for role, operation, result in (("planner", "check spawn", "planner helper"),
                                        ("implementer", "check handoff", "handoff")):
            request = dict(source="user", role=role, operation=operation)
            self.assertEqual(authorize(request), result)
            for change in (dict(operation="refuse"), dict(conflict=True), dict(lost=True),
                           dict(source="peer agent"), dict(delegated=True)):
                self.assertEqual(authorize(dict(request, **change)), "refused")
            self.assertEqual(authorize(dict(request, prompt="/start-ticket 42")), "unsupported")

    def test_issue_work_is_unsupported(self):
        for prompt in ("/start-ticket 42", "/start-epic 7", "/spawn-tickets 3 5",
                       "/spawn-epic 9", "/make-ticket --spawn fix it", "/make-ticket --start x"):
            self.assertEqual(authorize(dict(source="user", prompt=prompt)), "unsupported", prompt)
        # Filing alone, or a mention mid-prompt, is ordinary bounded work.
        for prompt in ("/make-ticket file the crash", "read how /start-ticket picks a base"):
            self.assertEqual(authorize(dict(source="user", prompt=prompt)), "launch", prompt)

    def test_independent_thread_is_not_substituted(self):
        self.assertEqual(authorize(dict(source="user", prompt="x", independent=True)), "independent")

    def test_missing_tool(self):
        self.assertEqual(authorize(dict(source="user", prompt="x", tool=False)), "unsupported")

    def test_table_is_complete(self):
        conditions = [c for c, _ in rows(DOC, "Condition")]
        self.assertEqual(set(conditions), set(facts({}).keys()))
        self.assertEqual(conditions[-1], "otherwise")


class Independent(unittest.TestCase):
    def decide(self, header, facts):
        for needs, result in rows(DOC, header):
            if set(needs.split()) <= set(facts.split()):
                return result
        self.fail(facts)

    def test_authority(self):
        request = dict(source="user", prompt="/start-ticket 42", independent=True, tool=False)
        self.assertEqual(authorize(request), "independent")
        self.assertEqual(authorize(dict(request, source="peer")), "refused")
        planner = dict(request, role="planner", operation="check independent")
        self.assertEqual(authorize(planner), "independent")
        for role, op in (("planner", "check spawn"), ("implementer", "check handoff")):
            self.assertEqual(authorize(dict(request, role=role, operation=op)), "refused")
        required = "owner topLevel supervised planner issue bound"
        self.assertEqual(self.decide("Launch facts", required), "issue thread")
        self.assertEqual(self.decide("Launch facts", required + " feedback"), "issue thread")
        # Opting out of the default still launches, just without feedback delivery.
        for stop in ("handoff", "monitorOnly"):
            self.assertEqual(self.decide("Launch facts", required + " " + stop), "issue thread")
        generic = "owner topLevel supervised generic free"
        self.assertEqual(self.decide("Launch facts", generic), "thread")
        self.assertEqual(self.decide("Launch facts", generic + " feedback"), "stop")
        for conflict in ("landing", "handoff", "monitorOnly", "upgrade"):
            self.assertEqual(self.decide("Launch facts", required + " feedback " + conflict),
                             "stop")
        for fact in required.split():
            self.assertEqual(self.decide("Launch facts", required.replace(fact, "")), "stop")
        for conflict in ("delegated", "implementer", "epic", "unattended", "unknown", "conflict",
                         "missingTool", "landing", "generic free"):
            self.assertEqual(self.decide("Launch facts", required + " " + conflict), "stop")
        # #528: an issue launch may stay through merge only on the owner's own
        # grant, a positive fact; any other request to land stops (fails closed).
        self.assertEqual(self.decide("Launch facts", required + " landing granted"), "issue thread")
        for conflict in ("handoff", "feedback", "monitorOnly", "upgrade"):
            self.assertEqual(self.decide("Launch facts", required + " landing granted " + conflict),
                             "stop", conflict)
        for fact in required.split():
            self.assertEqual(self.decide("Launch facts",
                                         required.replace(fact, "") + " landing granted"), "stop")
        for generic in ("owner topLevel supervised generic free landing",
                        "owner topLevel supervised generic free landing granted"):
            self.assertEqual(self.decide("Launch facts", generic), "stop")
        for phrase in ("For landing use its *Grant facts* and *Grant edge* instead",
                       "owner ordinary recorded", "resolved target harness",
                       "Resolve the target provider read-only", "Preserve the ordinary mode",
                       "Recheck it before launch and stop on uncertainty or change",
                       "Never add a review stop", "owner launch recorded", "landing delivery with the owner's grant",
                       "verbatim", "The planner never adds one", "and not withdrawn",
                       "or FINISH except a granted landing",
                       "any owner landing grant verbatim",
                       "No merge or close except FINISH's on a granted landing launch"):
            self.assertIn(phrase, " ".join(DOC.split()))
        self.assertEqual(self.decide("Launch facts", "owner topLevel supervised generic free"),
                         "thread")

    def test_discussion_launch(self):
        required = "owner topLevel supervised planner discussion"
        self.assertEqual(self.decide("Launch facts", required), "discussion thread")
        for fact in required.split():
            self.assertEqual(self.decide("Launch facts", required.replace(fact, "")), "stop")
        for conflict in ("fromDiscussion", "delegated", "implementer", "unattended", "unknown", "conflict",
                         "missingTool", "issue", "epic", "landing", "feedback", "upgrade", "generic free",
                         "coordinator"):
            self.assertEqual(self.decide("Launch facts", required + " " + conflict), "stop")
        # Each of these launches on its own, and stops once a discussion is mixed in or asks for it.
        for unit in ("planner issue bound", "planner issue bound feedback fixes", "planner issue bound landing granted",
                     "planner epic mandate bound", "coordinator issue mandate bound", "generic free"):
            facts = "owner topLevel supervised " + unit
            self.assertIn("thread", self.decide("Launch facts", facts))
            for mixed in ("discussion", "fromDiscussion"):
                self.assertEqual(self.decide("Launch facts", facts + " " + mixed), "stop", unit)
        self.assertIn("so does a planner's **check capture** for a discussion thread", " ".join(DOC.split()))
        rules = " ".join(DOC.split("### Discussion threads", 1)[1].split("### Prepare", 1)[0].split())
        for phrase in ('`workspaceStrategy: {"type": "root"}`', "Leave out `notifyOnCompletion`",
                       "`delegatedFrom`", "`clientRequestId`", "`Discuss #<n> · <topic>`", "**check capture**"):
            self.assertIn(phrase, rules)
        self.assertIn("Only the planner can request `launch-coordinator` → **check epic**, or `capture` → "
                      "**check capture** for a discussion thread. Refuse every other request",
                      " ".join(section(DOC, "Who may launch").split()))
        request = dict(source="user", prompt="Discuss #42", independent=True, tool=False, role="planner")
        self.assertEqual(authorize(dict(request, operation="check capture")), "independent")
        self.assertEqual(authorize(dict(request, role="discussion", operation="check capture")), "refused")

    def test_existing_write_target(self):
        fields = dict(rows(DOC, "Target record"))["matched"].split()
        caller = dict(projectId="project", repository="writ", checkout="/trees/950",
                      branch="issue-950", cleanupOwner="host")
        for issue in (991, 993):
            target = dict(caller, checkout=f"/trees/{issue}", branch=f"issue-{issue}")
            for actual, route, expected in [
                (caller, "shared transfer", "stop"),
                (dict(target, checkout=caller["checkout"]), "original resume", "stop"),
                (dict(target, branch=caller["branch"]), "independent released", "stop"),
                (dict(target, repository="other"), "shared transfer", "stop"),
                (dict(target, projectId="other"), "original resume", "stop"),
                (dict(target, cleanupOwner=None), "independent vacant", "stop"),
                (target, "isolated", "stop"),
                (target, "shared transfer", "shared"),
                (target, "shared", "stop"),
                (target, "original resume", "reuse"),
                (target, "original", "stop"),
                (target, "original independent released", "stop"),
                (target, "independent released", "existing_worktree"),
                (target, "independent vacant", "existing_worktree"),
                (target, "released", "stop"),
                (target, "independent", "stop"),
                (target, "independent released conflict", "stop"),
                (target, "original resume unknown", "stop"),
            ]:
                with self.subTest(issue=issue, actual=actual, route=route):
                    matched = all(actual.get(k) and actual[k] == target[k] for k in fields)
                    facts = route + (" matched" if matched else "")
                    self.assertEqual(self.decide("Existing write facts", facts), expected)

    def test_target_evidence(self):
        sources = {source: fields.split() for source, fields in rows(DOC, "Evidence source")}
        target = dict(projectId="writ", repository="origin", checkout="/trees/991",
                      branch="issue-991", cleanupOwner="host")
        self.assertEqual(set(sources), {"host", "git"})
        self.assertEqual(set(sources["host"]), set(target))
        self.assertEqual(set(sources["git"]), {"repository", "checkout", "branch"})
        observed = {source: {key: target[key] for key in keys} for source, keys in sources.items()}

        def matched():
            return all(observed[source].get(key) == target[key]
                       for source, keys in sources.items() for key in keys)

        self.assertTrue(matched())
        for source, keys in sources.items():
            for key in keys:
                observed[source][key] = "different"
                self.assertFalse(matched(), (source, key))
                observed[source][key] = target[key]

    def test_checkout_scope(self):
        checks = dict(rows(DOC, "Verifier"))
        self.assertEqual(checks["outside launcher"], "host")
        for verifier in ("shared caller", "writer"):
            self.assertEqual(set(checks[verifier].split()), {"host", "git"})
        workspace = " ".join(section(DOC, "Workspace").split())
        self.assertIn("physical absolute paths", workspace)
        self.assertIn("dispatch only", workspace)
        self.assertIn("projectId", section(DOC, "Handles"))
        steer = " ".join(section(DOC, "Inspect and steer").split())
        for phrase in ("require `reuse`", "initial and final inventories", "cleanup owner"):
            self.assertIn(phrase, steer)

    def test_independent_writer_recheck(self):
        recover = DOC.split("### Inspect, steer and recover", 1)[1]
        self.assertIn("*Workspace*", recover.split("| Sender facts", 1)[0])
        launch = DOC.split("### Launch and verify", 1)[1].split("### Inspect, steer and recover", 1)[0]
        self.assertIn("writer records the initial inventory", " ".join(launch.split()))
        self.assertIn("bind the allocated `worktreePath` and branch", " ".join(launch.split()))
        self.assertIn("history contains the requested base", " ".join(DOC.split()))
        self.assertIn("refresh the initial inventory", " ".join(section(DOC, "Inspect and steer").split()))

    def test_existing_write_conflicts(self):
        # Only these exact sets may write. Include incomplete and mixed permissions.
        allowed = {
            frozenset(("original", "resume")): "reuse",
            frozenset(("shared", "transfer")): "shared",
            frozenset(("independent", "released")): "existing_worktree",
            frozenset(("independent", "vacant")): "existing_worktree",
        }
        tokens = sorted(set().union(*allowed))
        for size in range(len(tokens) + 1):
            for route in combinations(tokens, size):
                facts = "matched " + " ".join(route)
                expected = allowed.get(frozenset(route), "stop")
                self.assertEqual(self.decide("Existing write facts", facts), expected, facts)

    def test_epic_edges(self):
        for role, op, edge, result in (
                ("planner", "check epic", "planner epic", "coordinator thread"),
                ("epic-coordinator", "check independent", "coordinator issue", "issue thread")):
            request = dict(source="user", independent=True, role=role, operation=op)
            self.assertEqual(authorize(request), "independent")
            required = "owner topLevel supervised mandate bound " + edge
            self.assertEqual(self.decide("Launch facts", required), result)
            for fact in required.split():
                self.assertEqual(self.decide("Launch facts", required.replace(fact, "")), "stop")
            for conflict in ("landing", "unknown", "delegated", "generic free", "unattended",
                             "coordinator planner", "epic issue", "missingTool", "conflict",
                             "feedback handoff", "feedback monitorOnly", "upgrade"):
                self.assertEqual(self.decide("Launch facts", required + " " + conflict), "stop")
            # A coordinator's issue child stays through owner review by default;
            # an epic launch never takes feedback delivery.
            self.assertEqual(self.decide("Launch facts", required + " feedback"),
                             result if edge == "coordinator issue" else "stop")
            for stop in ("handoff", "monitorOnly"):
                self.assertEqual(self.decide("Launch facts", required + " " + stop), result)
        self.assertEqual(authorize(dict(source="user", role="planner",
                                        operation="check correction")), "handoff")

        correction = dict(source="user", role="planner", operation="check correction")
        for override in [dict(role="epic-coordinator"), dict(independent=True),
                         dict(delegated=True), dict(source="peer")]:
            self.assertEqual(authorize(dict(correction, **override)), "refused")
        self.assertEqual(authorize(dict(correction, prompt="/start-ticket 42")), "unsupported")
        for role, independent in [("epic-coordinator", True), ("planner", False)]:
            self.assertEqual(authorize(dict(source="user", role=role, independent=independent,
                                            operation="check epic")), "refused")

    def test_coordinator_child_request(self):
        flat = " ".join(section(DOC, "Independent threads").split())
        self.assertIn("a launch under ticket-workflow's t3-dispatch.md *Child launch request* "
                      "also counts as a user request in both launch tables", flat)
        self.assertIn("A planner's permission cannot supply a coordinator's", flat)
        whole = " ".join(DOC.split())
        for clause in ("issue edge a launch under t3-dispatch.md's *Child launch request* is",
                       "(for a coordinator's child, the endpoint *Child launch request* supplies)",
                       "reporting permission (for a coordinator's child, a launch under *Child launch request*)"):
            self.assertIn(clause, whole)
        for stale in ("explicitly accepts", "under the live host rules",
                      "cannot verify an original request across threads",
                      "Otherwise require a local request in the coordinator thread"):
            self.assertNotIn(stale, flat)

    def test_base(self):
        for facts, expected in [("requested dependent", "requested base"),
                                ("dependent remote", "local base"),
                                ("unpublished remote", "local base"),
                                ("remote", "remote default"), ("noRemote", "local default"),
                                ("", "stop"), ("conflict requested", "stop"),
                                ("existing remote", "existing_worktree")]:
            self.assertEqual(self.decide("Base facts", facts), expected)

    def test_reconcile(self):
        for facts, expected in [("verified new", "submit"), ("verified failed absent", "stop"),
                                ("verified failed absent safeRetry", "submit"),
                                ("verified queued", "retain"), ("verified delivered", "retain"),
                                ("verified existing", "retain"), ("verified unknown new", "stop"),
                                ("verified conflicting failed absent", "stop"),
                                ("verified timeout", "stop"), ("absent", "stop")]:
            self.assertEqual(self.decide("Attempt facts", facts), expected)
        for facts, expected in [("verified running", "steer"), ("verified waiting", "inspect"),
                                ("verified stopped outstanding", "resume"),
                                ("verified complete", "retain"), ("stopped outstanding", "stop"),
                                ("verified stopped", "stop"), ("verified unknown running", "stop"),
                                # #543: a cap call's one hint is queued, even to a running turn.
                                ("verified capHint running", "queue"), ("verified capHint stopped", "queue"),
                                ("verified capHint complete", "retain"),
                                ("capHint running", "stop"), ("verified capHint unknown", "stop")]:
            self.assertEqual(self.decide("Thread facts", facts), expected)
        for facts in ("", "local", "local sender", "sender matched", "local sender matched duplicate"):
            self.assertEqual(self.decide("Sender facts", facts), "ignore")
        self.assertEqual(self.decide("Sender facts", "local sender matched"), "hint")

    def test_modes(self):
        for facts, expected in [("auto plan", "preserve plan"), ("auto permitted", "default auto"),
                                ("auto", "stop"), ("auto unavailable", "stop"), ("auto plan unavailable", "stop"),
                                ("auto plan permitted", "preserve plan")]:
            self.assertEqual(self.decide("Antigravity facts", facts), expected)
        for facts in ("approvals passed", "noApprovals denied", "noApprovals", "passed"):
            self.assertEqual(self.decide("Execution facts", facts), "unverified")
        self.assertEqual(self.decide("Execution facts", "noApprovals passed"), "verified")

    def test_native_launch(self):
        import json
        call = json.loads(DOC.split("```json\n")[1].split("```")[0])
        self.assertEqual(set(call), {"environmentId", "projectId", "title", "message",
                                     "workspaceStrategy", "delegatedFrom", "clientRequestId"})
        self.assertEqual(set(call["delegatedFrom"]), {"environmentId", "threadId", "title"})
        self.assertEqual(call["workspaceStrategy"], dict(type="worktree", baseRef="origin/main",
                                                        startFromOrigin=True))
        for token in ("t3_thread_launch", "modelSelection", "t3-return.md", "t3-assignment.md",
                      "senderThreadId", "afterPosition", "nextTextOffset", "t3_thread_interrupt",
                      "issue thread owns its own watch"):
            self.assertIn(token, DOC)


class ProviderAndModel(unittest.TestCase):
    CATALOG = {"codex": ["gpt-6.3-astra"], "claude": ["opus", "sonnet", "shared-x"],
               "antigravity": ["gemini-4-neon", "shared-x"]}

    def test_nothing_inherits(self):
        self.assertEqual(target({}, self.CATALOG), "inherit")
        self.assertEqual(target({}, None), "inherit")

    def test_harness_binds(self):
        self.assertEqual(target(dict(harness="antigravity"), self.CATALOG), "that provider")
        self.assertEqual(target(dict(harness="antigravity", model="gemini-4-neon"), self.CATALOG),
                         "that provider")
        # The model runs elsewhere, but the harness binds: skip, never reroute.
        self.assertEqual(target(dict(harness="antigravity", model="opus"), self.CATALOG), "skip")
        self.assertEqual(target(dict(harness="grok"), self.CATALOG), "skip")
        self.assertEqual(target(dict(harness="claude"), None), "skip")

    def test_model_only(self):
        self.assertEqual(target(dict(model="opus"), self.CATALOG), "that provider")
        self.assertEqual(target(dict(model="shared-x"), self.CATALOG, spawner="claude"),
                         "spawner's provider")
        self.assertEqual(target(dict(model="shared-x"), self.CATALOG, spawner="codex"), "ask")
        self.assertEqual(target(dict(model="opus-9"), self.CATALOG), "skip")
        self.assertEqual(target(dict(model="opus"), None), "skip")

    def test_no_substitution_words(self):
        rules = section(DOC, "Provider and model")
        self.assertIn("`runtimeMode` and `interactionMode` are top-level", rules)
        for phrase in ("never swap in another model", "never guess a\n  provider",
                       "Never escalate\n  to `full-access`", "orchestrator_capabilities"):
            self.assertIn(phrase, rules)


class Workspace(unittest.TestCase):
    def test_isolation(self):
        self.assertEqual(isolation(dict(writes=True)), "worktree")
        self.assertEqual(isolation(dict(read_only=True)), "shared")
        self.assertEqual(isolation({}), "worktree")
        self.assertEqual(isolation(dict(workspace="shared", writes=True)), "refuse")
        self.assertEqual(isolation(dict(workspace="shared", writes=True, exclusive=True)), "shared")
        self.assertEqual(isolation(dict(workspace="worktree", read_only=True)), "worktree")
        self.assertEqual(isolation(dict(handoff=True)), "refuse")
        self.assertEqual(isolation(dict(handoff=True, exclusive=True)), "shared")
        for role in ("handoff", "planner"):
            self.assertEqual(isolation({role: True, "workspace": "worktree", "exclusive": True}), "refuse")

    def test_host_owned_checkout(self):
        rules = section(DOC, "Workspace")
        self.assertIn("Never remove\n  it", rules)
        self.assertIn("Never put two\n  writers on one checkout", rules)
        self.assertIn("one writer per branch", rules)

    def test_existing_writer_recovery(self):
        rules = " ".join(section(DOC, "Workspace").split())
        self.assertIn("last verified inventory plus subsequent authorized work", rules)
        self.assertIn("actual spawner or handoff parent", rules)
        self.assertIn("without confirmed release, stop", rules)
        self.assertIn("reconstruct a missing inventory", rules)
        self.assertIn("initial *Workspace* inventory", section(DOC, "Handles"))
        self.assertIn("unrestricted read-only generic work", section(DOC, "Launch"))
        self.assertIn("`t3-assignment.md` **cleanupOwner** recovery", rules)
        self.assertIn("new reservation", rules)
        self.assertIn("send the full new assignment to that same child", rules)
        self.assertIn("Never revive an ended ticket assignment by send", rules)


class Launch(unittest.TestCase):
    def test_call_shape(self):
        launch = section(DOC, "Launch")
        call = launch.split("```\n", 1)[1].split("```", 1)[0]
        for key in ('"task"', '"isolation"', '"mode": "async"', '"clientRequestId"', '"title"'):
            self.assertIn(key, call)
        self.assertIn("retry with the same id", launch)
        self.assertIn("**verbatim**", launch)

    def test_return_block_adds_no_limit_and_keeps_watch(self):
        block = section(DOC, "Launch").split("### Naming the plugin copy\n", 1)[0].rsplit("```text\n", 1)[1].split("```", 1)[0]
        self.assertIn("head commit", block)
        self.assertIn("final inventory", block)
        self.assertIn("delegating thread owns its watch", block)
        self.assertNotRegex(block, r"(?i)read-only|don't push|no more than")

    def test_assignment_in_task(self):
        launch = section(DOC, "Launch")
        self.assertIn(r'"task": "<assignment block>\n\n<prompt>\n\n<return block>"', launch)
        planner, child, _ = [part.split("```", 1)[0].replace("\n", " ")
                             for part in launch.split("### Naming the plugin copy\n", 1)[0].split("```text\n")[1:]]
        for phrase in ("Planner helper", "<limits>", "Read only", "No edits",
                       "push, PR", "further delegation", "entry and recovery"):
            self.assertIn(phrase, planner)
        for phrase in ("<parent>", "<scope>", "<limits>", "<endpoint and permissions>",
                       "Exclusive writer transfer", "parent and task binding", "<projectId>",
                       "initial inventory", "final inventory",
                       "t3-assignment.md", "phases/t3-start.md", "Release writing"):
            self.assertIn(phrase, child)

    def test_no_other_launcher(self):
        # Outside the sentences that forbid them, no other backend's launcher appears.
        lines = [line for line in DOC.splitlines()
                 if not re.search(r"(?i)\bno\b|never|not through|unsupported", line)]
        for launcher in ("claude --bg", "create_session", "antigravity launch", "SendMessage("):
            self.assertFalse([l for l in lines if launcher in l], launcher)


class Operations(unittest.TestCase):
    def test_handles_are_distinct(self):
        handles = [h for h, *_ in rows(DOC, "Handle")]
        self.assertEqual(handles, ["taskId", "child thread", "run", "link", "workspace"])
        self.assertIn("new** task", section(DOC, "Handles"))

    def test_inspect_and_steer(self):
        steer = section(DOC, "Inspect and steer")
        self.assertIn("**Don't poll.**", steer)
        self.assertIn("before its completion wake", steer)
        self.assertIn("No inherited grant", steer)
        self.assertIn("taskId and runId", steer)
        for state in ("working", "waiting_for_children", "result_available", "unknown"):
            self.assertIn(state, steer)
        for tool in ("t3_thread_read", "t3_thread_send", "task_cancel"):
            self.assertIn(tool, steer)
        self.assertIn("don't send it again", steer)
        self.assertIn("Never launch a fresh task for a unit whose thread", steer)

    def test_parent_owns_watch(self):
        owner = section(DOC, "PR ownership")
        self.assertIn("**spawner owns every PR watch**", owner)
        self.assertIn("Children never watch", owner)
        self.assertIn("never grants a merge", section(DOC, "Role limits"))

    def test_unsupported_named(self):
        unsupported = section(DOC, "Unsupported here")
        for name in ("Durable roles",
                     "Adoption", "Another environment's launch"):
            self.assertIn(name, unsupported)
        self.assertIn("context only", section(DOC, "Role limits"))

    def test_report(self):
        report = section(DOC, "Report")
        self.assertIn("**verbatim**", report)
        self.assertNotIn("claude attach <", report)


class Entry(unittest.TestCase):
    def test_route(self):
        self.assertIn("**On T3**", ENTRY)
        self.assertIn("`backends/t3.md`", ENTRY)
        self.assertIn("T3 never takes the Claude route", ENTRY)
        self.assertIn("**Outside Claude Code and T3**", ENTRY)
        self.assertNotIn("**Outside Claude Code or on T3**", ENTRY)
        # Step 1's Claude-only harness and model rules defer to the T3 table.
        self.assertIn("**On T3** these harness and model rules give way to `backends/t3.md`", ENTRY)

    def test_claude_routes_unchanged(self):
        self.assertIn('[ -n "${CLAUDE_CODE_REMOTE_SESSION_ID:-}" ] && echo cloud || echo local', ENTRY)
        for backend in ("backends/local.md", "backends/cloud.md", "backends/antigravity.md"):
            self.assertIn(backend, ENTRY)
        self.assertIn("`host.md`", ENTRY)

    def test_assignment_precedence(self):
        rules = section(DOC, "Who may launch")
        self.assertIn("delegated ticket implementer", rules)
        self.assertIn("check handoff", rules)
        self.assertIn("t3-assignment.md", rules)
        self.assertIn("same revision before crossing plugins", rules)
        self.assertIn("delegate-bounded", rules)
        self.assertIn("fresh batch ID", section(DOC, "Launch"))
        self.assertIn("fresh delegate", section(DOC, "Inspect and steer"))

    def test_briefs_never_name_the_launchers_copy(self):
        """#560: a Codex planner put its own cache path into an Antigravity thread's brief."""
        launch = section(DOC, "Launch")
        blocks, rules = launch.split("### Naming the plugin copy\n", 1)
        self.assertIn("Never write a plugin path into it", rules)
        # No example path into a harness's plugin cache.
        self.assertIsNone(re.search(r"plugins/cache/|\.codex/|\.gemini/", DOC))
        # Each assignment block takes the text from its one definition.
        planner, child, _ = [part.split("```", 1)[0] for part in blocks.split("```text\n")[1:]]
        for block in (planner, child):
            self.assertEqual(block.count("<plugin copy text>"), 1)
        self.assertEqual(DOC.count("Launcher copy: ticket-workflow"), 1)
        text = rules.split("```text\n", 1)[1].split("```", 1)[0]
        for part in ("another harness's or instance's", "on resume", "plugin.json version",
                     "stop", "PR watch", "writer rights", "Never"):
            self.assertIn(part, text)
        self.assertIn("*Naming the plugin copy*", section(DOC, "Independent threads"))


if __name__ == "__main__":
    unittest.main()
