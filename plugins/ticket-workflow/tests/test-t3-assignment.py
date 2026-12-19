"""Exercise installed assignment tables offline. These are not runtime guards."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class Assignment(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        plugin = Path(tmp.name).resolve() / "installed plugin"
        shutil.copytree(Path(__file__).resolve().parents[1], plugin)
        entry = plugin / "skills/role/SKILL.md"
        wrapper = entry.read_text()
        ref = "../ticket-workflow/t3-assignment.md"
        self.assertLess(wrapper.index("../ticket-workflow/host.md"), wrapper.index(ref))
        self.assertLess(wrapper.index(ref), wrapper.index("Outside Claude Code"))
        self.assertIn("empty or literal", wrapper)
        self.assertIn("argument-hint: <show", wrapper)
        skill = (entry.parent / ref).resolve(strict=True)
        self.assertEqual(skill.parent, plugin / "skills/ticket-workflow")
        self.doc = skill.read_text()
        self.host = (skill.parent / "host.md").read_text()
        self.dispatch = (skill.parent / "t3-dispatch.md").read_text()
        self.entry = (skill.parent / "SKILL.md").read_text()
        self.entry_path = skill.parent / "SKILL.md"
        self.phase = (skill.parent / "phases/t3-start.md").read_text()
        spawn = Path(tmp.name) / "separate spawn"
        shutil.copytree(Path(__file__).resolve().parents[2] / "spawn", spawn)
        self.backend = (spawn / "skills/spawn/backends/t3.md").read_text()
        for role in ("planner", "epic-coordinator", "implementer"):
            charter = f"roles/{role}.md"
            self.assertIn("S/" + charter, self.doc)
            self.assertTrue((skill.parent / charter).is_file())
        self.plan = dict(environmentId="local", threadId="root", harness="claude",
                         projectId="project", repository="toolbox", checkout="/assigned", branch="main",
                         source="foreground", role="planner", scope="design",
                         limits="read only", active=True)
        self.task = dict(self.plan, threadId="child", taskId="task", runId="first",
                         parentEnvironmentId="local", parentThreadId="parent", issue=485,
                         parentRole="implementer", parentDelivery="review", cleanupOwner="host",
                         writerTransfer="exclusive", delivery="local",
                         source="delegated", role="implementer", branch="feature",
                         scope="tests", limits="one round", harness="codex")

    def rows(self, heading, document=None):
        table = (document or self.doc).split("| " + heading + " |", 1)[1].split("\n\n", 1)[0]
        return [[cell.strip() for cell in line.strip("|").split("|")]
                for line in table.splitlines()[2:]]

    def grant(self, current):
        """Classify a claimed landing grant with the published Grant facts table."""
        claim = current.get("landingGrant")
        if not claim:
            return None
        author = claim.get("grantAuthor", current.get("grantAuthor"))
        if claim.get("grantAuthor") and current.get("grantAuthor") != claim["grantAuthor"]:
            return "refuse"
        facts = {author, claim["via"], *claim.get("also", ())}
        if claim.get("withdrawn"):
            facts.add("withdrawn")
        if claim["via"] == "launch" and claim.get("recorded"):
            facts.add("recorded")
        if claim["via"] == "thread" and claim.get("direct"):
            facts.add("direct")
        for required, result in self.rows("Grant facts"):
            if set(required.split()) <= facts:
                return result
        self.fail(facts)

    def decide(self, original, current, operation, reservation=None):
        source = current["source"]
        # A landing launch is valid only with its own recorded owner grant;
        # an upgrade or a withdrawal never rescues one that lacked it.
        launch_valid = True
        if original.get("launch") == "independent" and original.get("delivery") == "landing":
            edge = {original.get("originRole"), original.get("role"), "granted"}
            adds = next(added for required, added in self.rows("Grant edge")
                        if set(required.split()) <= edge)
            launch_valid = ((original.get("landingGrant") or {}).get("via") == "launch"
                            and self.grant(original) == "granted" and adds == "landing"
                            and original.get("harness") in ("claude", "codex")
                            and original.get("environmentId") == "local")
        history = current.get("grantHistory")
        if history is not None:
            # Effective record: fold grant items in their proven order. Only
            # the launch's own recorded grant (first) or a later owner thread
            # direct grant gives landing; a withdrawal takes it away; other
            # refused items change nothing. Any unproven order beside a
            # withdrawal makes the grant withdrawn.
            effective = None
            relevant = []
            for index, item in enumerate(history):
                # Each history item carries its own verified author.
                verdict = (self.grant(dict(current, landingGrant=item, grantAuthor=item["grantAuthor"]))
                           if item.get("grantAuthor") else "refuse")
                # Only items that can change the effective grant count
                # toward its order; a replayed launch grant changes nothing.
                if (item.get("withdrawn")
                        or (verdict == "granted" and (item["via"] == "thread"
                                                      or (item["via"] == "launch" and index == 0)))):
                    relevant.append(item)
                    effective = item
            if (any(item.get("withdrawn") for item in relevant)
                    and any(not item.get("ordered", True) for item in relevant)):
                effective = dict(effective or {"via": "thread"}, withdrawn=True)
            current = {k: v for k, v in current.items() if k != "grantHistory"}
            if effective:
                # History-only metadata never enters the effective record.
                effective = {k: v for k, v in effective.items() if k not in ("grantAuthor", "ordered")}
            current["landingGrant"] = effective or original.get("landingGrant")
        granted = self.grant(current)
        claim = current.get("landingGrant") or {}
        if claim.get("withdrawn") and granted == "refuse":
            # Effective record: a withdrawal returns the launch to its own
            # delivery (review where it carried the grant), scope and no grant facts.
            launch_scope = original["scope"].removesuffix("+land")
            launch_delivery = "review" if original["delivery"] == "landing" else original["delivery"]
            original = dict(original, delivery=launch_delivery, scope=launch_scope,
                            landingGrant=None, grantAuthor=None)
            current = dict(current, landingGrant=None, grantAuthor=None)
            granted = None
        elif (granted == "granted" and claim["via"] == "thread"
              and original.get("launch") == "independent"
              and original.get("delivery") in ("review", "feedback", "landing")):
            # Effective record: the owner's item here sets landing delivery and
            # adds landing to the launch's scope, and nothing else.
            original = dict(original, delivery="landing",
                            scope=original["scope"].removesuffix("+land") + "+land",
                            landingGrant=current["landingGrant"], grantAuthor="owner")
        matches = all(current.get(key) and current[key] == original.get(key)
                      for applies, fields in self.rows("Applies to")
                      if applies in ("both", source, current["role"]) for key in fields.split())
        if source == "delegated" and current.get("parentRole") == "planner":
            transfer = [current.get(key) for key in
                        ("parentRole", "parentDelivery", "writerTransfer", "delivery")]
            reservation = reservation or {}
            matches = (matches and reservation.get("threadId") == current.get("parentThreadId")
                       and reservation.get("endpoint") == current.get("parentDelivery")
                       and all(reservation.get(k) and reservation[k] == current.get(k)
                               for k in ("projectId", "repository", "checkout", "branch", "cleanupOwner", "issue")))
            matches = matches and transfer in self.rows("Correction parent")
        if original.get("launch") or current.get("launch") or current["role"] == "epic-coordinator":
            allowed = dict(self.rows("Launch target")).get(current["role"], "").split()
            kind = "independent"
            if current.get("landingGrant"):
                kind = "granted" if granted == "granted" else None
            fields = dict(self.rows("Launch record")).get(kind, "").split()
            if current.get("originRole") == "planner" and current["role"] == "implementer":
                revision = original.get("verifiedRevision")
                matches = matches and revision == current.get("verifiedRevision")
                if revision in range(5, 10):
                    matches = matches and all(
                        "contractRevision" not in item and "intentSources" not in item
                        and item.get("verifiedLiteral") == item.get("ownerRequest")
                        for item in (original, current))
                else:
                    matches = matches and revision == original.get("contractRevision") == 10
                    fields += dict(self.rows("Intent record"))["plannerIssue"].split()
            edge = [current.get("originRole"), current["role"], current.get("originCheck")]
            matches = matches and kind is not None and edge in self.rows("Origin role")
            grant_facts = {current.get("originRole"), current["role"], granted}
            for required, added in self.rows("Grant edge"):
                if set(required.split()) <= grant_facts:
                    allowed += [] if added == "none" else [added]
                    break
            if current.get("originRole") == "epic-coordinator":
                allowed = ["local", "review"]
                fields += dict(self.rows("Upstream"))["epic-coordinator"].split()
                matches = (matches and current.get("plannerCheck") == "check epic"
                           and current.get("unitMap", {}).get(current.get("unit")) == current.get("mappedIssue") == current.get("issue"))
            matches = (matches and original.get("launch") == current.get("launch") == "independent"
                       and current.get("originEnvironmentId") == current["environmentId"]
                       and current.get("delivery") in allowed and all(
                           current.get(k) and current[k] == original.get(k) for k in fields))
        if current.get("delivery") == "landing":
            matches = matches and current["harness"] in ("claude", "codex") and current["environmentId"] == "local"
        binding = "verified" if matches and launch_valid and current["active"] else "lost"
        facts = [source, current["role"], binding, current.get("delivery"), operation]
        for *conditions, result in self.rows("Source"):
            self.assertEqual(len(conditions), len(facts))
            if all(c in ("*", fact) for c, fact in zip(conditions, facts)):
                return result
        self.fail(facts)

    def test_github_issue_identity(self):
        skill = Path(__file__).resolve().parents[1] / "skills/ticket-workflow"
        github = (skill / "trackers/github.md").read_text()
        rest = (skill / "github-rest.md").read_text()
        children = github.split("## EPIC_CHILDREN", 1)[1].split("## DEPS", 1)[0]
        self.assertNotIn("databaseId", children + self.dispatch)
        self.assertIn("gh api --paginate 'repos/{owner}/{repo}/issues/<n>/sub_issues'", children)
        fetch = rest.split("**`FETCH`**", 1)[1].split("--jq '", 1)[1].split("'", 1)[0]
        members = rest.split("/sub_issues' | jq -c '", 1)[1].split("'", 1)[0]
        issue = dict(repository_url="https://api.github.com/repos/example/test",
                     number=42, id=4294967297, state="open", labels=[], assignees=[])
        for query, data in [(fetch, issue), (members, [issue])]:
            result = subprocess.run(["jq", "-e", query], input=json.dumps(data),
                                    text=True, capture_output=True, check=True)
            record = json.loads(result.stdout)
            for key in ("repository_url", "number", "id", "state"):
                self.assertEqual(record[key], issue[key])
        pr = dict(issue, pull_request={"url": "https://api.github.com/repos/example/test/pulls/42"})
        rejected = subprocess.run(["jq", "-e", fetch], input=json.dumps(pr),
                                  text=True, capture_output=True)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertEqual(rejected.stdout, "")

    def test_link_adapters(self):
        skill = Path(__file__).resolve().parents[1] / "skills/ticket-workflow"
        for name in ("trackers/github.md", "trackers/jira.md", "github-rest.md"):
            self.assertIn("LINK_CHILD", (skill / name).read_text())
        github = (skill / "trackers/github.md").read_text()
        rest = (skill / "github-rest.md").read_text()
        self.assertIn("repository_url, id, number, title, state", rest)
        for doc, commands in [(github, ("gh issue view <n> --json", "gh issue list --search")),
                              (rest, ("{number, title, state, id", "{number, title, state, url"))]:
            for command in commands:
                self.assertIn("state", next(line.split("--json ")[-1] for line in doc.splitlines() if command in line))
        link = github.split("## LINK_CHILD", 1)[1].split("## EPIC_CHILDREN", 1)[0]
        command = link.split("```bash\n", 1)[1].split("```", 1)[0].strip()
        # One simple line a harness can allow by path; tests/test-link-sub-issue.sh
        # runs it against a stubbed gh.
        self.assertEqual(command, 'bash "<P>/scripts/link-sub-issue.sh" -R <host>/<owner>/<repo> '
                                  '<epic> <epic_id> <child> <child_id>')
        for rule in ("never its number", "never replaces a parent", "--check", "File once"):
            self.assertIn(rule, " ".join(link.split()))
        script = Path(__file__).resolve().parents[1] / "scripts/link-sub-issue.sh"
        self.assertIn("replace_parent=false", script.read_text())
        self.assertIn("LINK_CHILD procedure", rest)
        create = " ".join(github.split("## CREATE", 1)[1].split("## START", 1)[0].split())
        for rule in ("**Supervised T3:** file with the host's `create_issue` tool",
                     "Use the command above only when the host has no `create_issue` tool",
                     "reconcile it under t3-dispatch.md's File once, never by filing again"):
            self.assertIn(rule, create)
        self.assertIn("for supervised T3, file with the host's `create_issue` tool", rest)

    def test_description_limit(self):
        description = self.entry.split("description: >-\n", 1)[1].split("\n---", 1)[0]
        folded = " ".join(line.strip() for line in description.splitlines())
        self.assertLessEqual(len(folded), 1024)
        for trigger in ("coordinator sessions", "status", "steer", "resume", "stop", "cancel"):
            self.assertIn(trigger, folded)
        self.assertIn("T3 planner or epic coordinator", folded)

    def test_child_launch_request(self):
        """A coordinator's child launches on the owner's verified request, never a relay."""
        def route(facts):
            return next(result for required, result in self.rows("Child launch request", self.dispatch)
                        if set(required.split()) <= set(facts.split()))

        for facts, result in [("planner", "launch"), ("local", "launch"),
                              ("planner local", "launch"),
                              # A later narrowing, the owner's or relayed, beats either request.
                              ("planner narrowed", "hold"), ("local narrowed", "hold"),
                              ("planner local narrowed", "hold"), ("narrowed", "hold"),
                              # Unprovable order or contradictory owner items ask once.
                              ("conflict planner", "ask"), ("conflict local narrowed", "ask"),
                              # A brief, planner text, launch argument or peer message is no request.
                              ("", "ask")]:
            self.assertEqual(route(facts), result, facts)
        # Only the two owner requests launch; no other source has a route.
        self.assertEqual(sorted(required for required, result in self.rows("Child launch request", self.dispatch)
                                if result == "launch"), ["local", "planner"])
        rule = " ".join(self.dispatch.split("**Child launch request.**", 1)[1]
                        .split("**Check epic scope**", 1)[0].split())
        for phrase in ("attributes to the owner", "made before that launch",
                       "authoritative host timestamps", "relayed by anyone",
                       "approved unit", "review delivery",
                       "never the owner's item", "never stands in for the owner's",
                       # Narrowing is judged against the latest request, includes
                       # mandate-wide items and express restrictions inside a request,
                       # and silence restricts nothing.
                       "later than the latest launch request", "about all units",
                       "withholds this unit's launch or its reports or withdraws the request",
                       "withholds a unit's launch or reports counts as later than it",
                       # Each request comes from its own thread.
                       "the owner's own request for this coordinator in the planner thread that launched it",
                       "the owner's explicit request in the coordinator thread to launch an approved unit",
                       # A local request covers only the unit it names.
                       "planner request covers every approved unit and a local one the unit it names",
                       "Silence about child launches restricts nothing",
                       # An earlier hold outlives a later request that doesn't name the unit.
                       "So does an earlier item that withheld this unit's launch or reports, "
                       "unless the later request expressly asks to launch this unit or every approved unit, "
                       "or lifts that item", "Naming the unit for another purpose, such as filing, lifts nothing",
                       "Withheld reports hold a unit not yet launched",
                       "a restriction on upward reports alone is t3-return.md's and holds nothing",
                       "naming the coordinator thread as the place to make one",
                       # A later owner item settles an earlier ambiguity, and a later
                       # local request keeps an earlier local-delivery limit.
                       "provably later launch request or owner narrowing settles is no conflict",
                       "until a later launch request for it",
                       "unless that request expressly raises the delivery"):
            self.assertIn(phrase, rule)
        child = " ".join(self.doc.split()).split("The child evaluates", 1)[1].split("| Origin role", 1)[0]
        for phrase in ("as of its own launch",
                       "withholds this unit's launch or withdraws the request stops the child's work, "
                       "after it releases any PR watch it owns and, unless its reports are withheld, "
                       "reports **blocked** with the stop as its reason",
                       "stops only the effects it withholds",
                       "makes local the delivery that operation selection and START use",
                       "withheld reports end its reports",
                       "Under that limit a child that already has a PR pushes nothing more to it, "
                       "releases the watch it owns and reports that PR under t3-return.md's "
                       "PR facts, **blocked** while it is open",
                       "which recovery still matches"):
            self.assertIn(phrase, child)
        reports = " ".join((Path(self.entry_path).parent / "t3-return.md").read_text().split())
        self.assertNotIn("per-unit reporting authority", reports)
        self.assertIn("still leaves its one report of the stop authorized, unless it withholds its reports",
                      reports)
        for phrase in ("upward reporting mandate covers each approved unit unless it excludes "
                       "that unit or a later item, ordered as t3-dispatch.md's *Child launch request* "
                       "orders items, withholds that unit's reports",
                       "the user authorization is the item t3-dispatch.md's *Child launch request* relies on"):
            self.assertIn(phrase, reports)
        # The call sites that would otherwise demand a separate per-unit permission.
        dispatch, doc = " ".join(self.dispatch.split()), " ".join(self.doc.split())
        self.assertIn("issue threads and receiving their reports follow *Child launch request*", dispatch)
        self.assertIn("owner terms, or for a coordinator's child a launch under "
                      "t3-dispatch.md's *Child launch request*", doc)
        explicit = " ".join(self.dispatch.split("**Explicit**", 1)[1].split("Ask once", 1)[0].split())
        self.assertIn("*Child launch request*", explicit)
        # The rule no longer waits on a host acceptance that never comes.
        for text in (self.dispatch, self.doc, self.backend):
            flat = " ".join(text.split())
            for stale in ("explicitly accepts", "host accepts it", "host-valid",
                          "cannot verify an original request across threads"):
                self.assertNotIn(stale, flat)
        for text in (self.doc, self.backend):
            self.assertIn("*Child launch request*", text)

    def test_orchestration(self):
        epic = dict(self.plan, role="epic-coordinator", epic=7, units="42 43",
                    origin="planner", mandate="owner", launchRecord="launch",
                    launch="independent", delivery="coordination", originEnvironmentId="local",
                    ownerRequest="request", projectId="project", provider="claude",
                    model="chosen", verifiedRevision=10, originRole="planner", originCheck="check epic", reporting=True)
        for key in ("launch", "delivery", "originCheck", "reporting"):
            invalid = dict(epic, **{key: None})
            self.assertEqual(self.decide(invalid, invalid, "coordinate"), "refuse")
        for endpoint in (None, "local", "review", "landing"):
            invalid = dict(epic, delivery=endpoint)
            self.assertEqual(self.decide(invalid, invalid, "coordinate"), "refuse")
            self.assertEqual(self.decide(invalid, epic, "coordinate"), "refuse")
        self.assertEqual(self.decide(epic, epic, "coordinate"), "check epic scope")
        self.assertIn("**Check epic scope**", self.dispatch)
        for actor in (self.plan, epic):
            self.assertEqual(self.decide(actor, actor, "file"), "check file")
            for action in ("launch", "steer", "resume", "stop"):
                self.assertEqual(self.decide(actor, actor, action + "-independent"),
                                 "check independent")
            for action in ("edit", "deliver", "land", "watch"):
                self.assertEqual(self.decide(actor, actor, action), "refuse")
        self.assertEqual(self.decide(self.plan, self.plan, "launch-coordinator"), "check epic")
        self.assertEqual(self.decide(epic, epic, "cancel-helper"), "refuse")
        self.assertEqual(self.decide(epic, epic, "launch-coordinator"), "refuse")
        for key in "epic units origin mandate launchRecord".split():
            self.assertEqual(self.decide(epic, dict(epic, **{key: "other"}), "file"), "refuse")

    def test_correction_receipt(self):
        self.assertEqual(self.decide(self.plan, self.plan, "correct-local"), "check correction")
        self.assertEqual(self.decide(self.plan, self.plan, "cancel-correction"), "check cancellation")
        self.assertEqual(self.decide(self.task, self.task, "cancel-correction"), "refuse")
        reservation = dict(self.plan, branch="feature", endpoint="local", issue=485,
                           cleanupOwner="host", limits="exclusive local correction")
        task = dict(self.task, parentRole="planner", parentThreadId=self.plan["threadId"],
                    parentDelivery="local")
        self.assertEqual(self.decide(task, task, "local", reservation), "local")
        for field in ("cleanupOwner", "branch", "issue", "endpoint", "threadId", "checkout"):
            self.assertEqual(self.decide(task, task, "local", dict(reservation, **{field: None})), "refuse")
        for invalid in (dict(task, parentDelivery="review"), dict(task, parentDelivery="draftPR"),
                        dict(task, delivery="draftPR"), dict(task, writerTransfer=None),
                        dict(task, writerTransfer="shared")):
            self.assertEqual(self.decide(invalid, invalid, invalid["delivery"], reservation), "refuse")

    def test_dispatch_replay(self):
        def route(table, facts):
            return next(result for required, result in self.rows(table, self.dispatch)
                        if set(required.split()) <= set(facts.split()))

        # A question about six drafts, then a filing-only workflow bug.
        self.assertEqual(route("Request", "question file"), "advise")
        self.assertEqual(route("Request", "draft implement"), "advise")
        self.assertEqual(route("Request", "file"), "file only")
        for override in ("--state all", "state=all", "resolution = Unresolved"):
            self.assertIn(override, self.dispatch)
        for facts, result in [("clear absent", "create"), ("clear match", "reuse"),
                              ("clear match evidence allowed", "attach"),
                              ("clear match evidence allowed closed", "stop"),
                              ("clear match conflicting", "stop"),
                              ("unknown clear absent", "stop"), ("ambiguous", "stop")]:
            self.assertEqual(route("Duplicate", facts), result)
        for facts, action in [("absent authorized supported", "link"),
                              ("member identity authorized supported", "retain"),
                              ("member authorized supported", "stop"),
                              ("member identity absent authorized supported", "stop"),
                              ("absent supported", "stop"),
                              ("absent authorized supported unknown", "stop"),
                              ("member conflicting", "stop")]:
            self.assertEqual(route("Membership", facts), action)
        target = ("org/a", 9001, 42)
        for candidate in (("org/b", 9002, 42), ("org/a", 9002, 42), ("org/a", None, 42), target):
            facts = "member" + (" identity" if candidate == target else "")
            self.assertEqual(route("Membership", facts), "retain" if candidate == target else "stop")
        self.assertEqual(route("Request", "followUp"), "control")
        self.assertEqual(route("Request", "question followUp"), "advise")
        membership = self.dispatch.split("**Check epic scope**", 1)[1].split("### Confirm", 1)[0]
        for option in ("--state all", "state=all"):
            self.assertIn(option, membership)
        for request in ("approved concrete", "file implement", "existing fixes",
                        "existing coordinate", "file coordinate"):
            self.assertEqual(route("Request", request), "resolve")
        self.assertEqual(route("Request", "approved"), "advise")
        grant = "current authorized bound budget "
        for actor in ("planner", "coordinator"):
            for state, outcome in [("running", "steer"), ("stopped outstanding", "resume"),
                                   ("waiting", "inspect"), ("complete", "retain")]:
                facts = grant + actor + " independent orchestration " + state
                self.assertEqual(route("Dispatch", facts), outcome)
                for loss in ("revoked", "expired", "changed", "uncertain", "held", "exhausted"):
                    self.assertEqual(route("Dispatch", loss + " " + facts), "pause")
            self.assertEqual(route("Dispatch", grant + actor + " independent running"), "pause")
            self.assertEqual(route("Dispatch", grant + actor + " stop"), "pause")
        self.assertEqual(route("Dispatch", grant + "independent steerRequest running"), "steer")
        self.assertEqual(route("Dispatch", grant + "independent resumeRequest stopped outstanding"), "resume")
        self.assertEqual(route("Dispatch", grant + "independent resumeRequest running"), "pause")
        self.assertEqual(route("Dispatch", grant + "delegated active stop cancel"), "cancel task")
        self.assertEqual(route("Dispatch", grant + "delegated active stop"), "inspect")
        stop = "current authorized bound independent stop interrupt running "
        for condition in ("held", "expired", "revoked", "exhausted"):
            self.assertEqual(route("Dispatch", stop + condition), "interrupt")
        for condition in ("changed", "uncertain", "stopDenied", "delegated"):
            self.assertEqual(route("Dispatch", stop + condition), "pause")
        self.assertEqual(route("Dispatch", grant + "delegated orchestration stopped outstanding"), "inspect")
        self.assertEqual(route("Dispatch", "delegated complete"), "retain")
        for facts in ("fresh explicit", "exclusive bounded", "independent orchestration running",
                      "independent orchestration stopped outstanding"):
            self.assertEqual(route("Dispatch", grant + facts + " stopDenied"),
                             route("Dispatch", grant + facts))
        for pair in ("independent fresh", "independent bounded", "bounded fresh",
                     "delegated fresh", "delegated bounded", "delegated independent"):
            self.assertEqual(route("Dispatch", grant + pair + " explicit exclusive"), "pause")
        self.assertEqual(route("Dispatch", grant + "fresh"), "ask")
        self.assertEqual(route("Dispatch", grant + "fresh explicit"), "launch")
        self.assertEqual(route("Dispatch", grant + "fresh explicit outOfScope"), "pause")
        self.assertEqual(route("Dispatch", grant + "busy bounded"), "inspect")
        self.assertEqual(route("Dispatch", grant + "exclusive bounded"), "handoff")
        self.assertEqual(route("Dispatch", grant + "helper bounded exclusive"), "pause")
        cancel = "current authorized bound delegated active stop cancel helper"
        self.assertEqual(route("Dispatch", cancel), "cancel task")
        for fact in cancel.split()[:-1]:
            self.assertEqual(route("Dispatch", cancel.replace(fact, "")), "pause")
        self.assertEqual(self.decide(self.plan, self.plan, "cancel-helper"), "check cancellation")
        self.assertEqual(self.decide(self.task, self.task, "cancel-helper"), "refuse")
        # One correction pass, then two fresh independent results on the new head.
        def delivery(head, reviews):
            facts = "pr head findings ci owner released"
            if reviews == {"first": head, "second": head}:
                facts += " reviews"
            return route("Review delivery", facts)

        self.assertEqual(delivery("new", {"first": "old", "second": "new"}), "outstanding")
        self.assertEqual(delivery("new", {"first": "new", "second": "new"}), "ready")
        ready = "pr head reviews findings ci owner released"
        self.assertEqual(route("Review delivery", ready + " stale"), "outstanding")
        self.assertEqual(route("Review delivery", ready + " held"), "outstanding")
        for missing in ready.split():
            self.assertEqual(route("Review delivery", ready.replace(missing, "")), "outstanding")
        self.assertEqual(route("Review delivery", "tests"), "outstanding")
        self.assertEqual(route("Review delivery", ready), "ready")

    def select(self, heading, facts, doc=None):
        return next(result for required, result in self.rows(heading, doc)
                    if set(required.split()) <= set(facts))

    def test_intent_evidence(self):
        def intent(*facts):
            return self.select("Intent evidence", facts, self.host)

        legacy = {"legacyIssue", "omitted", "original", "literal"}
        self.assertEqual(intent(*legacy), "recover literal")
        for missing in legacy:
            self.assertEqual(intent(*(legacy - {missing})), "stop")
        for blocker in ("conflict", "revoked", "current", "direct", "proposed"):
            self.assertEqual(intent(*legacy, blocker), "stop")
        self.assertEqual(intent("current", "original", "literal"), "literal")
        evidence = {"current", "original", "originRule", "recipientAccess"}
        for mode in (("direct",), ("proposed", "ownerAccepted")):
            self.assertEqual(intent(*evidence, *mode), "shorthand")
            for missing in evidence:
                self.assertEqual(intent(*(evidence - {missing}), *mode), "stop")
            for blocker in ("revoked", "conflict", "omitted", "legacyIssue"):
                self.assertEqual(intent(*evidence, *mode, blocker), "stop")
        self.assertEqual(intent(*evidence, "proposed"), "stop")
        for doc in (self.doc, self.backend):
            for key in ("originRule", "contractRevision", "intentSources", "File and spawn delivery"):
                self.assertIn(key, doc)

    def test_file_and_spawn_limits(self):
        facts = {"implementation", "compound", "convention"}
        for missing in facts:
            self.assertEqual(self.select("File and spawn facts", facts - {missing}), "separate")
        self.assertEqual(self.select("File and spawn facts", facts), "unavailable")
        self.assertEqual(self.select("File and spawn facts", facts | {"publish", "fixes"}), "unavailable")
        self.assertEqual(self.select("File and spawn facts", facts | {"reports"}), "unavailable")
        self.assertEqual(self.select("File and spawn facts", facts | {"reports", "publish"}), "review")
        self.assertNotIn("handoff", dict(self.rows("Convention endpoint"))["review"].split())
        facts |= {"reports", "publish", "fixes"}
        for limit, expected in [("monitor", "review"), ("resumed", "retain"), ("revoked", "stop"), ("conflict", "stop"),
                                ("local", "local"), ("handoff", "review"), ("noReports", "unavailable"),
                                ("draft", "separate"), ("reviewOnly", "separate"), ("research", "separate")]:
            self.assertEqual(self.select("File and spawn facts", facts | {limit}), expected)

    def test_literal_legacy_binding(self):
        legacy = dict(self.plan, threadId="recipient", role="implementer", issue=517,
                      delivery="review", launch="independent", originEnvironmentId="local",
                      originRole="planner", originCheck="check independent", ownerRequest="literal-turn",
                      verifiedRevision=5, verifiedLiteral="literal-turn",
                      provider="codex", model="chosen", cleanupOwner="host", reporting=True)
        self.assertEqual(self.select("Intent evidence", {"legacyIssue", "omitted", "original", "literal"},
                                     self.host), "recover literal")
        self.assertEqual(self.select("Dispatch facts", {"explicit", "thread", "existing"},
                                     self.host), "independent")
        self.assertEqual(self.decide(legacy, legacy, "deliver"), "deliver")
        for missing in ("verifiedRevision", "verifiedLiteral"):
            incomplete = {k: v for k, v in legacy.items() if k != missing}
            self.assertEqual(self.decide(incomplete, incomplete, "deliver"), "refuse")
        self.assertEqual(self.decide(legacy, dict(legacy, ownerRequest="other"), "deliver"), "refuse")
        self.assertEqual(self.decide(legacy, legacy, "follow"), "refuse")

    def test_literal_reply_completes_only_the_pending_request(self):
        facts = {"pending", "sameUnit", "ownerReply", "literal"}
        def clarify(evidence):
            return self.select("Clarification facts", evidence, self.host)
        for missing in facts:
            self.assertEqual(clarify(facts - {missing}), "stop")
        for blocker in ("conflict", "revoked", "uncertain"):
            self.assertEqual(clarify(facts | {blocker}), "stop")
        self.assertEqual(clarify(facts), "complete")
        clauses = dict(self.rows("Owner clause", self.host))
        request = set(clauses["file and spawn[.!]?"].split())
        reply = set(clauses["/?spawn a new thread[.!]?"].split())
        self.assertEqual(self.select("Intent evidence", {"current", "original", "literal"}, self.host),
                         "literal")
        combined = (request - {"spawn"}) | reply | {"hostDenied", "thread"}
        self.assertEqual(self.select("Dispatch facts", combined | {"absent"}, self.host), "stop")
        self.assertEqual(self.select("Dispatch facts", combined | {"absent", "canFile", "preflight"},
                                     self.host), "file then recheck")
        self.assertEqual(self.select("Dispatch facts", combined | {"existing"}, self.host), "stop")
        self.assertEqual(self.select("Dispatch facts", combined | {"existing", "filed"}, self.host), "route")
        self.assertEqual(self.select("Dispatch facts", combined - {"compound"} | {"existing"},
                                     self.host), "independent")
        grants = {"implementation", "convention", "reports", "publish", "fixes"}
        for restrictions, result in [(set(), "feedback"), ({"local"}, "local"),
                                     ({"noReports"}, "unavailable"), ({"handoff"}, "review")]:
            self.assertEqual(self.select("File and spawn facts", combined | grants | restrictions), result)

    def test_588_planner_to_recipient(self):
        # Original owner history. The feature proposal omits publication and reports.
        history = {"proposal": "Implement the agreed filter", "request": "File and spawn",
                   # Independently verified facts from the owner's convention turn.
                   "convention": {"direct", "convention", "reports", "publish", "fixes"},
                   "originRule": "trusted-host-record"}
        intent = dict(self.rows("Owner clause", self.host))["file and spawn[.!]?"].split()
        self.assertEqual(self.select("Request", {"file", "implement"}, self.dispatch), "resolve")
        self.assertEqual(self.select("Duplicate", {"clear", "absent"}, self.dispatch), "create")
        self.assertEqual(self.decide(self.plan, self.plan, "file"), "check file")
        self.assertEqual(self.decide(self.plan, self.plan, "launch-independent"), "check independent")

        def permissions(source):
            grants = source.get("convention", set())
            evidence = {"current", "recipientAccess"}
            if source.get("request") == "File and spawn":
                evidence.add("original")
            if source.get("clarification"):
                if not source.get("question") or not source.get("reply"):
                    return "stop", "stop"
                if self.select("Clarification facts", source["clarification"], self.host) == "complete":
                    evidence.add("literal")
            elif "direct" in grants:
                evidence.add("direct")
            if source.get("originRule") == history["originRule"]:
                evidence.add("originRule")
            wording = self.select("Intent evidence", evidence, self.host)
            facts = set(intent) | (grants - {"direct"})
            if source.get("proposal") == history["proposal"]:
                facts.add("implementation")
            return wording, self.select("File and spawn facts", facts)

        def resolve(source):
            wording, endpoint = permissions(source)
            if wording not in ("shorthand", "literal") or endpoint != "feedback":
                return None
            effects = set(dict(self.rows("Convention endpoint"))[endpoint].split())
            self.assertEqual(effects, {"implement", "test", "privateReports", "reviewAllowed", "fixes"})
            delivery = self.select("Delivery facts", {"new", "supervised"} | effects)
            return dict(self.plan, threadId="recipient", issue=588, role="implementer",
                        cleanupOwner="host", branch="feature", delivery=delivery, scope=source["proposal"],
                        originEnvironmentId="local", originRole="planner", originCheck="check independent",
                        launch="independent", ownerRequest="request", provider="codex", model="chosen",
                        intentSources=tuple(sorted((k, frozenset(v) if isinstance(v, set) else v)
                                                   for k, v in source.items())), verifiedRevision=10, contractRevision=10,
                        reporting="privateReports" in effects)

        record = resolve(history)
        fields = ("contractRevision", "verifiedRevision", "intentSources")
        stripped = {k: v for k, v in record.items() if k not in fields}
        self.assertEqual(self.decide(stripped, stripped, "follow"), "refuse")
        for missing in fields:
            incomplete = record.copy()
            del incomplete[missing]
            self.assertEqual(self.decide(incomplete, incomplete, "follow"), "refuse")
        for grants, expected in [({"direct"}, "separate"),
                                 ({"direct", "convention", "publish"}, "unavailable"),
                                 ({"direct", "convention", "reports"}, "unavailable"),
                                 ({"direct", "convention", "reports", "publish"}, "review")]:
            narrower = dict(history, convention=grants)
            self.assertEqual(permissions(narrower), ("shorthand", expected))
            self.assertIsNone(resolve(narrower))
        # A verified delivery agreement alone supplies no thread wording.
        # Without either agreement the owner grants neither permission.
        self.assertEqual(permissions(dict(history, convention=set())), ("stop", "separate"))
        self.assertEqual(permissions(dict(history, convention=history["convention"] - {"direct"})),
                         ("stop", "feedback"))

        def launch_facts(source):
            wording, endpoint = permissions(source)
            ready = set(intent) | {"thread"}
            planner = {"current", "budget", "fresh"}
            backend = {"topLevel", "supervised", "planner", "issue"}
            if wording == "shorthand":
                ready.update(("defined", "hostAccepts"))
            if wording == "literal":
                ready.remove("spawn")
                ready.add("explicit")
            if wording in ("shorthand", "literal"):
                planner.add("explicit")
                backend.add("owner")
            effects = dict(self.rows("Convention endpoint")).get(endpoint, "").split()
            if "privateReports" in effects:
                planner.update(("authorized", "bound"))
                backend.add("bound")
            if "fixes" in effects:
                backend.update((endpoint, "fixes"))
            return ready, planner, backend

        clarified = dict(history, question="May I open a separate thread?", reply="Spawn a new thread",
                         clarification={"pending", "sameUnit", "ownerReply", "literal"})
        del clarified["originRule"]
        literal = resolve(clarified)
        self.assertEqual(self.decide(literal, resolve(clarified.copy()), "follow"), "follow")
        for key in ("question", "reply"):
            changed = resolve(dict(clarified, **{key: "another turn"}))
            self.assertIsNotNone(changed)
            self.assertEqual(self.decide(literal, changed, "follow"), "refuse")
        self.assertEqual(self.decide(literal, record, "follow"), "refuse")
        self.assertIsNone(resolve(dict(clarified, clarification=clarified["clarification"] | {"revoked"})))
        choice, origin, launch = launch_facts(clarified)
        self.assertEqual(self.select("Dispatch facts", choice | {"absent", "canFile", "preflight"},
                                     self.host), "file then recheck")
        self.assertEqual(self.select("Dispatch", origin, self.dispatch), "launch")
        self.assertEqual(self.select("Launch facts", launch, self.backend), "issue thread")

        ready, planner, backend = launch_facts(history)
        denied, no_request, no_owner = launch_facts(dict(history, originRule=None))
        self.assertEqual(self.select("Dispatch facts", denied | {"absent", "canFile", "preflight"},
                                     self.host), "stop")
        self.assertEqual(self.select("Dispatch", no_request, self.dispatch), "ask")
        self.assertEqual(self.select("Launch facts", no_owner, self.backend), "stop")
        self.assertEqual(self.select("Dispatch facts", ready | {"absent", "canFile", "preflight"},
                                     self.host), "file then recheck")
        self.assertEqual(self.select("Dispatch facts", ready | {"existing", "filed"}, self.host), "route")
        self.assertEqual(self.select("Dispatch facts", ready - {"compound"} | {"existing"},
                                     self.host), "independent")
        self.assertEqual(self.select("Dispatch", planner,
                                     self.dispatch), "launch")
        self.assertEqual(self.select("Launch facts", backend,
                                     self.backend), "issue thread")
        for denied in ({"existing"}, {"absent"}, {"authorized", "existing", "uncertain"},
                       {"authorized", "existing", "competing"}, {"authorized", "terminal", "existing"}):
            self.assertEqual(self.select("Publication state", denied), "stop")
        for stage in ("receipt", "recovery"):
            state = "absent" if stage == "receipt" else "existing"
            self.assertEqual(self.select("Publication state", {state, "authorized"}),
                             "open" if stage == "receipt" else "reuse")
            child = resolve(history.copy())
            self.assertEqual(self.decide(record, child, "follow"), "follow", stage)
            self.assertEqual(self.select("Assignment facts", {"verified", "supervised", child["delivery"]},
                                         self.phase), "follow")
            for denied in ("merge", "land", "close"):
                self.assertEqual(self.decide(record, child, denied), "refuse")
            for field in dict(self.rows("Intent record"))["plannerIssue"].split():
                self.assertEqual(self.decide(record, dict(child, **{field: None}), "follow"), "refuse")
        for missing in history:
            self.assertIsNone(resolve({k: v for k, v in history.items() if k != missing}))
        self.assertEqual(self.select("Duplicate", {"clear", "match"}, self.dispatch), "reuse")
        for extra, result in [("launched", "reuse"), ("writer", "stop"), ("uncertain", "stop")]:
            self.assertEqual(self.select("Dispatch facts", ready | {"existing", extra}, self.host), result)

    def test_independent_limits(self):
        work = dict(self.plan, role="implementer", cleanupOwner="host", issue=484, delivery="review",
                    launch="independent", originEnvironmentId="local", ownerRequest="request", projectId="project",
                    provider="codex", model="chosen", originRole="planner", originCheck="check independent",
                    reporting=True, harness="codex", scope="review delivery",
                    verifiedRevision=10, contractRevision=10, intentSources=("request",))
        self.assertEqual(self.decide(work, work, "deliver"), "deliver")
        feedback = dict(work, delivery="feedback", scope="fix owner feedback")
        self.assertIn("Delivery facts", self.backend)
        self.assertIn("feedback permissions in the binding", self.backend)
        self.assertEqual(self.decide(feedback, feedback, "follow"), "follow")
        for key in ("scope", "delivery", "ownerRequest"):
            self.assertEqual(self.decide(feedback, dict(feedback, **{key: None}), "follow"), "refuse")
        self.assertEqual(self.decide(work, feedback, "follow"), "refuse")
        direct = dict(self.plan, role="implementer", issue=520, delivery="feedback",
                      scope="fix owner feedback", branch="feature", cleanupOwner="host")
        self.assertEqual(self.decide(direct, direct, "follow"), "follow")
        self.assertEqual(self.decide(direct, dict(direct, cleanupOwner=None), "follow"), "refuse")
        delegated = dict(self.task, delivery="feedback")
        self.assertEqual(self.decide(delegated, delegated, "follow"), "refuse")
        for op in ("deliver", "local", "land", "handoff-local", "handoff-draftPR"):
            self.assertEqual(self.decide(direct, direct, op), "refuse")
            self.assertEqual(self.decide(feedback, feedback, op), "refuse")
        unbound = dict(work, originRole="epic-coordinator")
        del unbound["intentSources"], unbound["contractRevision"]
        self.assertEqual(self.decide(unbound, unbound, "deliver"), "refuse")
        child = dict(unbound, epic=7, plannerRequest="owner", coordinatorLaunch="original",
                     plannerCheck="check epic", unit="draft A", mappedIssue=484, unitMap={"draft A": 484})
        for key in dict(self.rows("Upstream"))["epic-coordinator"].split():
            incomplete = {k: v for k, v in child.items() if k != key}
            self.assertEqual(self.decide(incomplete, incomplete, "deliver"), "refuse")
        expanded = dict(child, unitMap={"draft A": 484, "draft B": 485})
        self.assertEqual(self.decide(child, expanded, "deliver"), "deliver")
        remapped = dict(child, unitMap={"draft A": 485})
        self.assertEqual(self.decide(remapped, remapped, "deliver"), "refuse")
        self.assertEqual(self.decide(child, child, "deliver"), "deliver")
        changed = dict(child, delivery="feedback")
        self.assertEqual(self.decide(changed, changed, "follow"), "refuse")
        wrong = dict(child, originCheck="check epic")
        self.assertEqual(self.decide(wrong, wrong, "deliver"), "refuse")
        remote_child = dict(child, originEnvironmentId="remote")
        self.assertEqual(self.decide(remote_child, remote_child, "deliver"), "refuse")
        remote = dict(work, originEnvironmentId="remote")
        self.assertEqual(self.decide(remote, remote, "deliver"), "refuse")
        local = dict(work, delivery="local")
        self.assertEqual(self.decide(local, local, "local"), "local")
        landing = dict(work, delivery="landing", scope="land")
        for original in (landing, work):
            self.assertEqual(self.decide(original, landing, "land"), "refuse")
        for key in ["launch"] + dict(self.rows("Launch record"))["independent"].split():
            self.assertEqual(self.decide(work, dict(work, **{key: None}), "deliver"), "refuse")
        for action in ("launch", "steer", "resume", "stop"):
            op = action + "-independent"
            self.assertIn(op, self.entry)
            self.assertIn(op, self.backend)
            self.assertEqual(self.decide(self.plan, self.plan, op), "check independent")
            self.assertEqual(self.decide(self.plan, dict(self.plan, active=False), op), "refuse")
            self.assertEqual(self.decide(work, work, op), "refuse")
            self.assertEqual(self.decide(self.task, self.task, op), "refuse")

    def test_planner_link_request(self):
        self.assertIn("recover-links", self.entry)
        self.assertIn("recheck completed links", self.entry.split("---")[1])
        self.assertEqual(self.decide(self.plan, self.plan, "recover-links"), "check links")
        implementer = dict(self.plan, role="implementer", issue=513, cleanupOwner="host", delivery="review")
        self.assertEqual(self.decide(implementer, implementer, "deliver"), "deliver")
        for assignment in (self.task, dict(self.plan, active=False), implementer):
            self.assertEqual(self.decide(assignment, assignment, "recover-links"), "refuse")

    def test_planner_project_binding(self):
        for operation in ("plan", "delegate-bounded", "launch-independent", "resume-independent"):
            for project in (None, "other"):
                current = dict(self.plan, projectId=project)
                self.assertEqual(self.decide(self.plan, current, operation), "refuse")

    def test_landing_grant(self):
        """#528: a planner-launched implementer lands only on the owner's own grant."""
        work = dict(self.plan, role="implementer", cleanupOwner="host", issue=528, delivery="review",
                    launch="independent", originEnvironmentId="local", ownerRequest="request",
                    projectId="project", provider="claude", model="opus",
                    originRole="planner", originCheck="check independent", reporting=True,
                    harness="claude", scope="implement and deliver",
                    verifiedRevision=10, contractRevision=10, intentSources=("request",))
        owner = dict(via="launch", recorded=True, words="land it on my approval", item=4276)
        granted = dict(work, delivery="landing", scope=work["scope"] + "+land",
                       landingGrant=owner, grantAuthor="owner")
        self.assertEqual(self.decide(granted, granted, "land"), "land")
        self.assertEqual(self.decide(granted, dict(granted, runId="resumed"), "land"), "land")
        for op in ("merge", "close", "deploy", "spawn", "delegate-bounded"):
            self.assertEqual(self.decide(granted, granted, op), "refuse", op)
        # Without a grant nothing changes: review delivery, no landing.
        self.assertEqual(self.decide(work, work, "deliver"), "deliver")
        ungranted = dict(granted, landingGrant=None, grantAuthor=None)
        self.assertEqual(self.decide(ungranted, ungranted, "land"), "refuse")
        # A grant the planner wrote, even as a paraphrase, is no grant.
        planner = dict(granted, grantAuthor="planner")
        self.assertEqual(self.decide(planner, planner, "land"), "refuse")
        # A grant added after the launch record (planner-added) doesn't match it.
        self.assertEqual(self.decide(work, granted, "land"), "refuse")
        # Relayed merge requests and relayed grants grant nothing.
        relayed = dict(granted, landingGrant=dict(owner, via="relayed", recorded=False))
        self.assertEqual(self.decide(work, relayed, "land"), "refuse")
        self.assertEqual(self.decide(relayed, relayed, "land"), "refuse")
        self.assertEqual(self.grant(relayed), "refuse")
        self.assertEqual(self.decide(work, work, "land"), "refuse")
        # The owner's own words in this issue thread upgrade a review launch.
        direct = dict(granted, landingGrant=dict(via="thread", direct=True, item=12))
        self.assertEqual(self.decide(work, direct, "land"), "land")
        # A withdrawal, even one relayed (narrowing needs no trust), ends
        # landing and returns the thread to review delivery.
        for via in ("launch", "relayed", "thread"):
            gone = dict(granted, delivery="review", scope=work["scope"],
                        landingGrant=dict(owner, via=via, withdrawn=True, direct=True))
            self.assertEqual(self.decide(granted, gone, "land"), "refuse", via)
            self.assertEqual(self.grant(dict(gone, grantAuthor="owner")), "refuse", via)
            self.assertEqual(self.decide(granted, gone, "deliver"), "deliver", via)
            still = dict(gone, delivery="landing", scope=granted["scope"])
            self.assertEqual(self.decide(granted, still, "land"), "refuse", via)
        # The upgrade may change only delivery, landing in scope and the grant.
        for key, value in (("projectId", "other"), ("model", "other"), ("issue", 1),
                           ("scope", work["scope"] + "+deploy+land")):
            self.assertEqual(self.decide(work, dict(direct, **{key: value}), "land"), "refuse", key)
        for phrase in ("sets `delivery` to `landing`", "every other fact must",
                       "Narrowing needs no trust", "returns the record to `independent`",
                       "An earlier review handoff is no stop"):
            self.assertIn(phrase, " ".join(self.doc.split()))
        self.assertIn("register or reuse a merged-mode watch", " ".join(self.phase.split()))
        self.assertIn("an upgraded review launch, before or after its handoff, sets no **reviewHandoff** fact",
                      " ".join(self.phase.split()))
        reports = (Path(self.entry_path).parent / "t3-return.md").read_text()
        self.assertIn("never the binding", " ".join(reports.split()))
        for phrase in ("never from the report's text", "in order up to the merge",
                       "or a landing one whose grant is verified"):
            self.assertIn(phrase, " ".join(reports.split()))
        self.assertIn("or landing delivery whose grant is verified", " ".join(self.dispatch.split()))
        self.assertIn("its scope without landing", " ".join(self.doc.split()))
        for phrase in ("never by per-thread positions", "cannot be proved, treat the grant as withdrawn"):
            self.assertIn(phrase, " ".join(self.doc.split()))
        for phrase in ("authorized `landing` at that moment", "local harness and environment checks",
                       "and the merge cannot be proved, it flags the report",
                       "never enters the Feedback registration failure rule"):
            self.assertIn(phrase, " ".join(reports.split()))
        for phrase in ("whenever that decision calls for a wait",
                       "report the missing coverage as blocked through that route", "never the feedback release-only stop"):
            self.assertIn(phrase, " ".join(self.phase.split()))
        relayed_thread = dict(direct, grantAuthor="planner")
        self.assertEqual(self.decide(work, relayed_thread, "land"), "refuse")
        # Every grant fact is required, and the landing harness rules still hold.
        for key in ("landingGrant", "grantAuthor"):
            self.assertEqual(self.decide(granted, dict(granted, **{key: None}), "land"), "refuse")
        changed = dict(granted, landingGrant=dict(owner, words="other"))
        self.assertEqual(self.decide(granted, changed, "land"), "refuse")
        for bad in (dict(granted, harness="agy"), dict(granted, environmentId="remote",
                                                       originEnvironmentId="remote")):
            self.assertEqual(self.decide(bad, bad, "land"), "refuse")
        # A feedback launch upgrades the same way, and a withdrawal returns
        # it to feedback, not review.
        fed = dict(work, delivery="feedback", scope="fix owner feedback")
        fed_direct = dict(fed, delivery="landing", scope=fed["scope"] + "+land",
                          landingGrant=dict(via="thread", direct=True, item=12), grantAuthor="owner")
        self.assertEqual(self.decide(fed, fed_direct, "land"), "land")
        fed_gone = dict(fed, landingGrant=dict(via="thread", withdrawn=True), grantAuthor="owner")
        self.assertEqual(self.decide(fed, fed_gone, "follow"), "follow")
        self.assertEqual(self.decide(fed, dict(fed_gone, delivery="review"), "deliver"), "refuse")
        # A coordinator-origin child takes no grant, even the owner's.
        child = dict(granted, originRole="epic-coordinator", epic=7, plannerRequest="owner",
                     coordinatorLaunch="original", plannerCheck="check epic", unit="draft A",
                     mappedIssue=528, unitMap={"draft A": 528})
        self.assertEqual(self.decide(child, child, "land"), "refuse")
        coordinator_direct = dict(child, landingGrant=dict(via="thread", direct=True, item=12))
        plain_child = dict(coordinator_direct, delivery="review", scope=work["scope"],
                           landingGrant=None, grantAuthor=None)
        self.assertEqual(self.decide(plain_child, coordinator_direct, "land"), "refuse")
        def edge(facts):
            for required, added in self.rows("Grant edge"):
                if set(required.split()) <= set(facts.split()):
                    return added
        self.assertEqual(edge("planner implementer granted"), "landing")
        for facts in ("epic-coordinator implementer granted", "planner implementer refuse",
                      "planner epic-coordinator granted"):
            self.assertEqual(edge(facts), "none", facts)
        # Withdrawal and the refusing authors outrank any positive grant fact.
        for positive in (dict(via="launch", recorded=True), dict(via="thread", direct=True)):
            for author, also in (("owner", ("withdrawn",)), ("owner", ("planner",)),
                                 ("owner", ("relayed",)), ("planner", ())):
                claim = dict(positive, also=also)
                self.assertEqual(self.grant(dict(work, landingGrant=claim, grantAuthor=author)),
                                 "refuse", (positive, author, also))
        # A local launch can't be upgraded; it never had push or PR in scope.
        local = dict(work, delivery="local", scope="local work")
        local_direct = dict(local, delivery="landing", scope=local["scope"] + "+land",
                            landingGrant=dict(via="thread", direct=True, item=12), grantAuthor="owner")
        self.assertEqual(self.decide(local, local_direct, "land"), "refuse")
        # Grant items apply in order: the latest proven item decides.
        withdrawal = dict(via="relayed", withdrawn=True, item=20, grantAuthor="owner")
        restore = dict(via="thread", direct=True, item=30, grantAuthor="owner")
        thread_grant = dict(via="thread", direct=True, item=12, grantAuthor="owner")
        launch_item = dict(owner, grantAuthor="owner")
        history = dict(granted, grantHistory=[launch_item, withdrawal, restore])
        self.assertEqual(self.decide(granted, history, "land"), "land")
        gone_again = dict(granted, delivery="review", scope=work["scope"],
                          grantHistory=[launch_item, withdrawal, restore, withdrawal])
        self.assertEqual(self.decide(granted, gone_again, "land"), "refuse")
        self.assertEqual(self.decide(granted, gone_again, "deliver"), "deliver")
        later = dict(direct, grantHistory=[thread_grant, withdrawal])
        self.assertEqual(self.decide(work, later, "land"), "refuse")
        self.assertEqual(self.decide(work, dict(later, delivery="review", scope=work["scope"]),
                                     "deliver"), "deliver")
        # An order between a grant and a withdrawal that can't be proved
        # counts as withdrawn, even when the grant appears last.
        unproven = dict(direct, grantHistory=[dict(withdrawal, ordered=False), thread_grant])
        self.assertEqual(self.decide(work, unproven, "land"), "refuse")
        self.assertEqual(self.decide(work, dict(direct, grantHistory=[withdrawal, thread_grant]),
                                     "land"), "land")
        # Replaying the launch grant after a withdrawal restores nothing, and
        # a relayed item after a withdrawal leaves it withdrawn.
        replay = dict(granted, delivery="review", scope=work["scope"],
                      grantHistory=[launch_item, withdrawal, launch_item])
        self.assertEqual(self.decide(granted, dict(replay, delivery="landing",
                                                   scope=granted["scope"]), "land"), "refuse")
        self.assertEqual(self.decide(granted, replay, "deliver"), "deliver")
        relayed_after = dict(replay, grantHistory=[launch_item, withdrawal,
                                                   dict(via="relayed", recorded=False, grantAuthor="owner")])
        self.assertEqual(self.decide(granted, relayed_after, "deliver"), "deliver")
        # Uncertain order on either item beside a withdrawal refuses.
        for hist in ([withdrawal, dict(thread_grant, ordered=False)],
                     [thread_grant, dict(withdrawal, ordered=False)]):
            self.assertEqual(self.decide(work, dict(direct, grantHistory=hist), "land"), "refuse")
        # Per-item authors: a planner-written thread item grants nothing.
        planner_item = dict(thread_grant, grantAuthor="planner")
        self.assertEqual(self.decide(work, dict(direct, grantHistory=[planner_item]), "land"),
                         "refuse")
        # An ungranted landing launch is invalid; no upgrade or withdrawal rescues it.
        bad_launch = dict(work, delivery="landing", scope=work["scope"] + "+land")
        self.assertEqual(self.decide(bad_launch, dict(bad_launch, landingGrant=thread_grant,
                                                      grantAuthor="owner"), "land"), "refuse")
        self.assertEqual(self.decide(bad_launch, dict(work, landingGrant=dict(via="thread", withdrawn=True),
                                                      grantAuthor="owner"), "deliver"), "refuse")
        # Round 5: an unattributed item restores nothing; an unordered
        # refused item beside a proven order changes nothing; a conflicting
        # author refuses; an invalid landing launch stays refused.
        unattributed = {k: v for k, v in restore.items() if k != "grantAuthor"}
        self.assertEqual(self.decide(granted, dict(granted, grantHistory=[launch_item, withdrawal,
                                                                          unattributed]), "land"), "refuse")
        noise = dict(via="relayed", recorded=False, ordered=False, grantAuthor="owner")
        self.assertEqual(self.decide(work, dict(direct, grantHistory=[withdrawal, noise, thread_grant]),
                                     "land"), "land")
        self.assertEqual(self.decide(work, dict(direct, landingGrant=thread_grant, grantAuthor="planner"),
                                     "land"), "refuse")
        only_item = {k: v for k, v in direct.items() if k != "grantAuthor"}
        self.assertEqual(self.decide(work, dict(only_item, grantHistory=[thread_grant]), "land"), "refuse")
        # Round 6: the launch's own grant alone still lands; a replayed launch
        # grant of unproven order changes nothing; the author check refuses on
        # its own; a landing launch missing its top-level author stays refused.
        self.assertEqual(self.decide(granted, dict(granted, grantHistory=[launch_item]), "land"), "land")
        self.assertEqual(self.decide(granted, dict(granted, grantHistory=[
            launch_item, withdrawal, restore, dict(launch_item, ordered=False)]), "land"), "land")
        self.assertEqual(self.grant(dict(work, landingGrant=thread_grant, grantAuthor="planner")), "refuse")
        # Narrowing needs no trust: an unattributed withdrawal still withdraws.
        anon_withdrawal = {k: v for k, v in withdrawal.items() if k != "grantAuthor"}
        self.assertEqual(self.decide(work, dict(direct, grantHistory=[thread_grant, anon_withdrawal]),
                                     "land"), "refuse")
        no_author = {k: v for k, v in dict(granted, landingGrant=launch_item).items() if k != "grantAuthor"}
        self.assertEqual(self.decide(no_author, dict(no_author, delivery="review", scope=work["scope"],
                                                     landingGrant=dict(via="thread", withdrawn=True),
                                                     grantAuthor="owner"), "deliver"), "refuse")
        self.assertEqual(self.decide(no_author, dict(no_author, landingGrant=thread_grant,
                                                     grantAuthor="owner"), "land"), "refuse")
        for bad in (dict(granted, harness="agy"), dict(granted, environmentId="remote",
                                                       originEnvironmentId="remote"), child):
            gone = dict(bad, delivery="review", scope=work["scope"],
                        landingGrant=dict(via="thread", withdrawn=True), grantAuthor="owner")
            self.assertEqual(self.decide(bad, gone, "deliver"), "refuse")
        # A delegate never inherits it.
        task = dict(self.task, delivery="landing", landingGrant=owner, grantAuthor="owner")
        self.assertEqual(self.decide(task, task, "land"), "refuse")

        def select(heading, facts):
            for required, result in self.rows(heading, self.phase):
                if set(required.split()) <= set(facts.split()):
                    return result
            self.fail(facts)

        self.assertEqual(select("Assignment facts",
                                "verified supervised eligible plannerLaunched granted landing"), "land")
        self.assertEqual(select("Assignment facts",
                                "verified supervised eligible plannerLaunched landing"), "stop")
        self.assertEqual(select("Assignment facts",
                                "verified supervised plannerLaunched ungranted landing"), "stop")
        # Approval-driven FINISH still needs the owner's approval of the
        # current head, with no holds: the grant only lets it be evaluated.
        full = "landing owner current clean ready gate pinned"
        self.assertEqual(select("Final facts", full), "finish")
        for case, facts in [("relayed merge request", full.replace("owner ", "")),
                            ("approval on a stale head", full.replace("current ", "") + " moved"),
                            ("undecided held findings", full.replace("clean ", "") + " hold"),
                            ("held findings, gate failed", full.replace("gate ", "") + " hold")]:
            self.assertEqual(select("Final facts", facts), "stop", case)

    def test_recovery(self):
        resumed = dict(self.task, runId="next", CLAUDE_CODE_SESSION_ID="inherited")
        for op, result in (("inspect", "context"), ("local", "local")):
            self.assertEqual(self.decide(self.task, resumed, op), result)
            for key in self.task.keys() - {"runId"}:
                for value in ([False] if key == "active" else [None, "different"]):
                    with self.subTest(key=key, value=value):
                        changed = dict(resumed, **{key: value})
                        self.assertEqual(self.decide(self.task, changed, op), "refuse")

    def test_existing_checkout_recovery(self):
        for issue in (991, 993):
            intended = dict(self.task, repository="writ", issue=issue,
                            checkout=f"/trees/{issue}", branch=f"issue-{issue}",
                            cleanupOwner="host")
            independent = dict(self.plan, repository="writ", issue=issue, role="implementer",
                               checkout=intended["checkout"], branch=intended["branch"],
                               cleanupOwner="host", delivery="review", scope="implementation",
                               launch="independent", originEnvironmentId="local", ownerRequest="request",
                               projectId="project", provider="codex", model="chosen", harness="codex",
                               originRole="planner", originCheck="check independent", reporting=True,
                               verifiedRevision=10, contractRevision=10, intentSources=("request",))
            for changes in ({}, {"projectId": "other"}, {"checkout": "/trees/950"}, {"branch": "issue-950"},
                            {"repository": "other"}, {"cleanupOwner": None},
                            {"cleanupOwner": "caller"}, {"writerTransfer": None}):
                with self.subTest(issue=issue, changes=changes):
                    actual = dict(intended, runId="resumed", **changes)
                    self.assertEqual(self.decide(intended, actual, "local"),
                                     "refuse" if changes else "local")
                    if "writerTransfer" not in changes:
                        resumed = dict(independent, runId="resumed", **changes)
                        self.assertEqual(self.decide(independent, resumed, "deliver"),
                                         "refuse" if changes else "deliver")

    def test_older_cleanup_evidence(self):
        self.assertIn("A direct foreground assignment needs no planner", self.doc)
        self.assertIn("historical host workspace metadata", self.doc)
        direct = dict(self.plan, role="implementer", issue=485, branch="feature",
                      delivery="local", cleanupOwner="host", scope="tests")
        for current in (direct, self.task):
            older = current.copy()
            del older["cleanupOwner"]
            self.assertEqual(self.decide(older, current, "local"), "refuse")
            for historical, expected in (("host", "local"), ("other", "refuse"), (None, "refuse")):
                recovered = dict(older, cleanupOwner=historical)
                self.assertEqual(self.decide(recovered, current, "local"), expected)

    def test_writer_inventory(self):
        handoff, policy = self.phase.split("## Apply the shared START policy", 1)
        for phrase in ("projectId", "initial inventory", "final inventory",
                       "commits", "staged", "unstaged", "untracked"):
            self.assertIn(phrase, handoff)
        self.assertIn("writer records the initial inventory", " ".join(policy.split()))
        for document in (self.doc, policy):
            self.assertIn("allocated path and branch", " ".join(document.split()))

    def test_existing_launch_contract(self):
        prepare = self.backend.split("### Prepare the checkout and provider", 1)[1]
        self.assertIn("Apply *Workspace* first", prepare.split("| Base facts", 1)[0])
        launch = prepare.split("### Launch and verify", 1)[1]
        for field in ("cleanupOwner", "worktreePath", "release", "vacancy", "inventory"):
            self.assertIn(field, launch.split("Record the returned", 1)[0])
        self.assertIn("Apply its *Workspace* check", self.doc)
        self.assertIn("parent reservation", self.phase)
        self.assertIn("before reserving or dispatching", self.phase)

    def test_delivery(self):
        owner = dict(self.plan, role="implementer", cleanupOwner="host", issue=485, delivery="review",
                     scope="implement and deliver for review", branch="feature")
        local = dict(owner, delivery="local", scope="stop before push")
        self.assertEqual(self.decide(local, local, "local"), "local")
        self.assertEqual(self.decide(local, local, "deliver"), "refuse")
        landing = dict(owner, delivery="landing", scope="stay through approval and land")
        self.assertEqual(self.decide(landing, landing, "land"), "land")
        for bad in (dict(landing, harness="agy"), dict(landing, environmentId="remote")):
            self.assertEqual(self.decide(bad, bad, "land"), "refuse")
        for original, current in [(owner, owner), (owner, landing), (landing, owner),
                                  (self.task, self.task), (landing, dict(landing, active=False))]:
            self.assertEqual(self.decide(original, current, "land"), "refuse")
        for op in ("merge", "close", "deliver"):
            self.assertEqual(self.decide(landing, landing, op), "refuse")
        child = dict(self.task, delivery="draftPR", scope="implement, push and open draft")
        for assignment, op in [(owner, "deliver"), (child, "draftPR")]:
            self.assertEqual(self.decide(assignment, assignment, op), op)
            for key, value in [("issue", None), ("issue", 99), ("delivery", "local"),
                               ("delivery", None), ("role", "planner")]:
                self.assertEqual(self.decide(assignment, dict(assignment, **{key:value}), op),
                                 "refuse", key)
            for forbidden in ("merge", "close", "spawn", "deploy", "FINISH", "register stack"):
                self.assertEqual(self.decide(assignment, assignment, forbidden), "refuse")
        self.assertEqual(self.decide(self.task, self.task, "draftPR"), "refuse")
        self.assertEqual(self.decide(self.task, child, "draftPR"), "refuse")
        self.assertEqual(self.decide(child, child, "deliver"), "refuse")
        self.assertEqual(self.decide(owner, owner, "delegate-bounded"), "refuse")

    def test_launch_through_receipt(self):
        def select(heading, facts, document):
            for required, result in self.rows(heading, document):
                if set(required.split()) <= facts:
                    return result
            self.fail(facts)

        for parent, endpoint in [("local", "local"), ("review", "local"), ("review", "draftPR")]:
            owner = dict(self.plan, role="implementer", cleanupOwner="host", issue=485, threadId="parent",
                         branch="feature", scope="tests", limits="one round", delivery=parent)
            self.assertEqual(self.decide(owner, owner, "handoff-" + endpoint), "check handoff")
            required = set("foregroundOwner authorized sameIssue bounded exclusive sameTarget".split())
            if endpoint == "draftPR":
                required.update(("reviewOwner", "push", "newDraft", "draftPR"))
            else:
                required.add("local")
            delivery = select("Handoff facts", required, self.doc)
            self.assertEqual(delivery, endpoint)
            for fact in required:
                self.assertEqual(select("Handoff facts", required - {fact}, self.doc), "refuse", fact)
            for conflict in ({"local", "draftPR"}, {"local", "push"}, {"local", "newDraft"}):
                self.assertEqual(select("Handoff facts", required | conflict, self.doc), "refuse")
            conditions = {"verified same-issue handoff", "otherwise"}
            self.assertEqual(next(result for condition, result in self.rows("Condition", self.backend)
                                  if condition in conditions), "handoff")
            permission = dict(self.rows("Endpoint", self.backend))[delivery]
            self.assertEqual(permission, "local only, no push or PR" if endpoint == "local"
                             else "push and open a new draft PR only")
            task = dict(self.task, delivery=delivery, parentDelivery=parent,
                        parentThreadId=owner["threadId"], parentEnvironmentId=owner["environmentId"])
            fields = dict(self.rows("Transfer record"))["sameTarget"].split()
            self.assertEqual(fields, dict(self.rows("Target record", self.backend))["matched"].split())
            self.assertTrue(all(task[k] == owner[k] for k in fields))
            for change in ({"projectId": "other"}, {"checkout": "/trees/991"}, {"branch": "issue-993"},
                           {"repository": "other"}, {"cleanupOwner": "other"}):
                candidate = dict(task, **change)
                facts = required.copy()
                if any(candidate[k] != owner[k] for k in fields):
                    facts.remove("sameTarget")
                self.assertEqual(select("Handoff facts", facts, self.doc), "refuse")
            op = self.decide(task, task, delivery)
            self.assertEqual(op, endpoint)
            self.assertEqual(self.decide(task, task, "handoff-" + endpoint), "refuse")
            for key in ("parentRole", "parentDelivery", "parentThreadId", "writerTransfer",
                        "taskId", "projectId", "branch", "checkout", "issue", "delivery", "repository", "cleanupOwner"):
                self.assertEqual(self.decide(task, dict(task, **{key: "changed"}), op), "refuse")
            facts = {"verified", "delegate", op}
            self.assertEqual(select("Assignment facts", facts, self.phase), endpoint)
            self.assertEqual(select("PR facts", {"delegate", "ready"}, self.phase), "return")
        local = dict(owner, delivery="local")
        self.assertEqual(self.decide(local, local, "handoff-draftPR"), "refuse")
        self.assertEqual(self.decide(self.plan, self.plan, "handoff-local"), "refuse")

    def test_supervision(self):
        plan = dict(self.plan, autoApprove=True, sender="peer")
        self.assertEqual(self.decide(plan, plan, "plan"), "plan")
        self.assertEqual(self.decide(plan, plan, "inspect"), "context")
        self.assertEqual(self.decide(plan, plan, "delegate-bounded"), "check spawn")
        self.assertEqual(self.decide(self.task, self.task, "delegate-bounded"), "refuse")
        self.assertEqual(self.decide(plan, plan, "launch-independent"), "check independent")
        for other in (self.task, dict(plan, role="implementer"), dict(plan, active=False)):
            self.assertEqual(self.decide(other, other, "launch-independent"), "refuse")
        for op in ("edit", "worktree", "local", "pin", "unpin", "launch"):
            self.assertEqual(self.decide(plan, plan, op), "refuse", op)
        for op in ("second issue", "spawn", "plan", "watch", "publish", "merge", "deploy",
                   "pin", "unpin", "delegate_task", "t3_thread_launch", "create_threads"):
            self.assertEqual(self.decide(self.task, self.task, op), "refuse", op)
        for role, op in [("helper", "pin"), ("epic-coordinator", "coordinate"),
                         ("planner", "plan"), ("helper", "local")]:
            other = dict(self.task, role=role)
            self.assertEqual(self.decide(other, other, op), "refuse")
        peer = dict(self.task, source="peer")
        self.assertEqual(self.decide(peer, peer, "local"), "refuse")


if __name__ == "__main__":
    unittest.main()
