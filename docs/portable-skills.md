# Workflow skills across hosts

A project can supply `AGENTS.md` without installing any skills. Check the
current session's skill list before relying on a command. A separate CLI's
catalog says nothing about what a managed session loaded at startup.

## Install with the native plugin manager

Choose the CLI and account that will run your sessions. Use the same manager
for updates and removal. If Claude Code or Codex already knows
`maguerrieri-toolbox` (for example from GitHub), skip the marketplace
registration and keep the existing source. For a new local registration,
set `toolbox` to the absolute path of a trusted, persistent checkout.
Claude Code can read directly from that directory.

**Keep the Antigravity setup below out of the local reviewer account.**
Installing extra plugins disables the isolated local reviewer. Only run
the Antigravity commands in a separate implementation home.

```sh
# Claude Code
claude plugin marketplace add "$toolbox"
claude plugin install ticket-workflow@maguerrieri-toolbox
claude plugin install conventions@maguerrieri-toolbox

# Codex
codex plugin marketplace add "$toolbox"
codex plugin add ticket-workflow@maguerrieri-toolbox
codex plugin add spawn@maguerrieri-toolbox
codex plugin add conventions@maguerrieri-toolbox

# Antigravity
agy plugin install "$toolbox/plugins/ticket-workflow"
agy plugin install "$toolbox/plugins/spawn"
agy plugin install "$toolbox/plugins/conventions"
```

Claude's project settings also need each dependency enabled explicitly
(see [Usage](../README.md#usage)). On Codex, installing `defaults` alone
doesn't supply this set. Antigravity copies the native workflow plugin and
converts the other two from Claude format. Keep the native role hooks by
installing the workflow folder directly. An imported Claude copy can't
provide the same role enforcement.

## Verify an existing installation

The verifier checks user installations. For plugins enabled only in a
project, use the live session check below.
Start from the expected release with no extra files in the runtime folders,
including ignored build artifacts. From that checkout select one or
more hosts. For example, check both Claude Code and Codex with

```sh
python3 scripts/verify-plugins.py claude codex
```

Use `python3 scripts/verify-plugins.py agy` for an Antigravity implementation
home. The verifier calls only `plugin list --json` outside the project.
It respects `CLAUDE_CONFIG_DIR`, `CODEX_HOME` and the current user home.
Native CLIs may initialize caches. It checks for one enabled entry per
expected plugin, matching versions, runtime files and executable bits,
and, on Antigravity, indexed skills and native workflow hooks. It stops
at the first problem per host, checks the remaining hosts and exits
nonzero if any failed.
Check the reported paths and versions before updating through the native
manager. A different checkout revision can explain a mismatch.

Claude Code can report both an installation cache and a local folder it
reads directly. Both must match. Codex reports the marketplace source,
so the verifier checks the versioned cache under its config directory.
The inventory check can miss project or CLI profile overrides, extra
files and duplicate skills. Use the session check below to confirm which
copy loads.

### Confirm discovery

Restart each CLI outside this checkout. Check Claude Code's slash menu,
Codex's `codex debug prompt-input` skill list and Antigravity's session
skill list for the names below. `agy plugin list --json` shows inventory
only. Open a **new T3 thread** with the intended provider and check the
skills actually supplied to that session. T3 can use a different home or
filter the list. Then run the [read-only invocation check](#check-a-live-session-without-starting-work)
in each session. An absolute-path fallback confirms file access alone.

## Reproduce a clean install

Run from the toolbox checkout with Python 3 and any of the named CLIs on PATH.
Omit a CLI to skip it. With no arguments the test runs the offline layout and
routing checks used in CI.

```sh
python3 plugins/ticket-workflow/tests/test-portable-skills.py offline claude codex agy
```

Each run stages the marketplace manifest and three plugin folders in a fresh
temporary directory. It starts in an empty sibling directory with a fresh
home, Claude config and Codex home and passes no login variables. It checks
the installed skills against the source, resolves the workflow sibling,
tracker, profile, marker helper and spawn backend, then removes the fixture.
Claude can read a local marketplace directly from its folder, so even that
folder is a disposable copy. Run the test only with a trusted checkout.
Claude starts its session hooks and expands a command with tools disabled.
The test needs no model response.

Run `python3 scripts/test-verify-plugins.py` for offline inventory fixtures.
Add `--live` to test each available CLI in a temporary home. Missing CLIs
are skipped. Claude Code 2.1.346, Codex 0.177.3 and Antigravity 1.5.29
passed the native install and changed-tracker checks on macOS. The verifier itself
never installs or updates plugins.

## What the checks showed

The nine workflow files are `make-ticket`, `start-ticket`, `finish-ticket`,
`spawn-tickets`, `start-epic`, `spawn-epic`, `role`, `ticket-workflow` and
`foreign-implementer`. The other four are `spawn`, `commit-conventions`,
`pr-conventions` and `repo-instructions`.

| Host | Dependencies and discovery | Arguments and execution | Sibling and resources |
| --- | --- | --- | --- |
| Claude Code 2.1.346 | Installing workflow pulled in spawn. Added conventions. All 13 qualified names in the init event. | Bare `/start-ticket --check 42 two words` expanded with the full argument string in the transcript. Signed out before model execution. | Files verified in cache. The Skill tool handoff wasn't run. |
| Codex CLI 0.177.3 | Workflow alone omitted spawn. After explicit installs all 13 qualified names appeared in `codex debug prompt-input`. | Prompt listing only. No signed-in CLI turn. | Files verified in cache. |
| T3-managed Codex | The session received repo instructions but no native toolbox entries. | Invoked the installed start skill by absolute path with `--check 42 two words` from outside the checkout. Native selection remains untested. | Followed the sibling from the CLI catalog's installed directory and read both headings successfully. |
| Antigravity 1.5.29 | Installed all three explicitly. `agy plugin list --json` reported 13 installed files. | Print mode required sign-in. Model discovery and argument expansion unverified in this run. | Files verified in the install. No live handoff. |

Inventory can include a user-only skill. Keep `foreign-implementer` excluded
from automatic invocation even when listed. Only a Claude Code spawner's
explicit one-issue launch uses it by path. It grants no merge authority.
Codex has no launch backend here.

## Check a live session without starting work

In Claude Code type `/start-ticket --check 42 two words`. Elsewhere ask
the session to use its installed `ticket-workflow:start-ticket` (Antigravity
name `start-ticket`) with arguments `--check 42 two words`. If the host
exposes no entry, supply the absolute path to the installed
`skills/start-ticket/SKILL.md` from the plugin's install result and explicitly
ask it to read and follow that file with those arguments. The path has to be
in the config directory that session runs with. A T3 Antigravity thread
refuses the `~/.gemini` one
([Antigravity threads under T3](#antigravity-threads-under-t3)). Record which
route worked. Never treat a model repeating the prompt as proof of a file read.

The response should preserve ID `42` and briefing `two words`. Verify the
file reads in the turn. The sibling `../ticket-workflow/SKILL.md` supplies
the check, and its `trackers/github.md` and `profiles/default.md` supply
`Tracker adapter: GitHub Issues` and `Profile: default`. No issue lookup,
role change, launch or merge belongs in the check.

The conventions work from their skill text alone. Outside Claude Code a
direct request to file a ticket alone can run FILE with tracker access and
permission. That write was intentionally untested. Outside T3, standalone START, FINISH,
epics, spawn, compound filing and manual role commands require Claude Code.
The foreign implementer's own launch instructions still govern its START.

### Claude Code inside T3

Claude Code in a T3 thread follows the T3 route. The read-only
`start-ticket --check` probe and direct `make-ticket` filing remain
available. See *Supervised work in T3* below for single-issue START,
bounded delegation, explicit independent threads and role inspection.
Standalone FINISH, unattended epics and role
changes still stop before side effects. This keeps a T3 thread from
launching a second session tree or subscribing a second PR watcher
through Claude Code.
Standalone Claude Code, cloud and Projects retain their existing routes.

## Extending the host contract

Edit only the [ticket-workflow host contract](../plugins/ticket-workflow/skills/ticket-workflow/host.md).
Regenerate [spawn's packaged copy](../plugins/spawn/skills/spawn/host.md)
from the repository root and commit both files together.

```sh
python3 .github/scripts/generate-spawn-host.py
```

The generator adds a source notice and copies the contract verbatim.
Use `--check` to verify it without writing. CI runs this check in the
installation fixtures. Each plugin still works from its own installation,
including standalone spawn and the workflow's read-only check without spawn.
Generation requires no changes to live installations.

For example, in a T3 thread running Claude Code, select the first row even
if the shell holds a local session ID. Resolve the charter relative to the
loaded workflow and keep the environment and thread as its private address.
A peer message adds no parent. A missing thread ID leaves address-dependent
operations unavailable. In a Claude cloud session outside T3, keep the remote
address for the backend and use the native Claude ID for role markers.
Projects still takes precedence over cloud when hearthbot tools are present.

To add a host, define its trusted facts, address and entry route in Identity.
Add the corresponding capability row, leaving unimplemented operations
unsupported. Supply a scoped backend reference and tests for each operation
before enabling it. Keep tracker, profile, provider and workspace ownership
independent.

## Supervised work in T3

Start a fresh thread in a T3-managed feature worktree. Check that the
installed skills are available and run the read-only check above. Give
the thread one assignment and an explicit stopping point. For example:

- Ask a planner to inspect an issue and return a plan. Explicitly request
  bounded research with `/spawn` if needed. Helpers receive the planner's
  limits in their task and return findings or draft text only. They cannot
  edit, push, open PRs or delegate.
- For implementation, assign one existing issue to a foreground implementer
  with `/start-ticket`. Specify whether to stop before push. Ordinary
  PR work on local Codex or Claude Code lands on your approval; other PR
  work stays through your review and addresses your feedback unless you
  stop it at the review request or ask only to watch (below). The
  implementer verifies exclusive use of the assigned branch before editing.
- Only local and review assignments allow bounded implementation
  delegation, since feedback and landing keep one writer. To delegate on PR work,
  also say to stop when the implementer requests your review, or to
  only watch through it. To hand off part of that same issue, ask the foreground
  implementer to delegate a bounded task in its shared checkout and return
  local changes. For a review assignment you may instead explicitly allow
  the delegate to push and open a new draft PR. The parent must pass that
  permission in the task, pause writes until verified release and retain
  review and watches. The child checks the trusted parent and task binding
  and cannot delegate. A generic helper can subdelegate only within an
  explicit grant in its original trusted parent task. Peer messages never
  supply that grant.

Use `/role show` to inspect the assignment. T3 roles rely on instructions.
There is no durable pin or host enforcement. Missing trusted assignment
facts stop the operation. Only supervised epics qualify. Issue threads
launched by a planner or an epic coordinator can do local work, hand off
at review or address owner feedback. Ordinary implementation that you or
a planner assign also lands on your approval (*Ways to handle owner
review*, below).

### Which plugin copy a thread uses

Each thread works from the copy of ticket-workflow its own harness
loaded. A launch message never carries the launcher's plugin path. It
carries one line, `Launcher copy: ticket-workflow <version>, host
contract <revision>`, and the new thread compares its own copy with it
before doing anything else, and again if it resumes. The thread stops
when its contract revision differs or its version is lower, so a plugin
update between turns is fine unless it changes the contract revision. It
also stops if its copy is gone when it needs it, and never goes looking
for another one. It doesn't notice a copy that changes in place between
those checks.

A stopped thread tells you the path, version and revision it found, and
releases its PR watch and its hold on the checkout. A delegated task
reports that to its launcher. An independent thread reports it in its
own thread, and to its planner once it has a verified return route.
Update whichever install is behind, the thread's or the launcher's, and
start a fresh thread. Don't tell the stopped thread to continue.

This rule came from a run on 2026-12-14 (#560). A planner on Codex wrote
its own cache path, `~/.codex/plugins/cache/…/ticket-workflow/0.72.0`,
into the brief of a thread on Antigravity. Codex then updated its cache.
The directory vanished mid-run, and the thread switched itself to 0.77.0
while `main` was at 0.80.0.

### Antigravity threads under T3

T3 starts Antigravity as `antigravity acp --gemini-dir <instance>`, where
`<instance>` is a folder under `~/.t3/userdata/providers/antigravity/`.
That folder replaces `~/.gemini` for the thread. The process list shows
the exact path while a thread runs. Checked on agy 1.5.31 on 2026-12-15
by driving `agy acp` with T3's flags, not from a live T3 thread:

- A plugin installed with `agy plugin install` goes to
  `~/.gemini/config/plugins/`, and a T3 thread doesn't load it. A fresh
  session listed none of the workflow's skills.
- A copy of the plugin folder at
  `<instance>/config/plugins/ticket-workflow` is loaded. A fresh session
  then listed `start-ticket`, `ticket-workflow` and the rest. Whether the
  plugin's role hooks run from there wasn't tested, and neither were
  spawn and conventions, which `agy plugin install` converts from Claude
  format.
- `agy plugin install` has no switch for that folder, so copy the folder
  from a fresh clone of `main`, and again after each release. Replace the
  old copy whole, or files a release deleted stay behind:

```sh
(
  set -e
  test -d "$instance/antigravity-acp"
  mkdir -p "$instance/config/plugins"
  new=$(mktemp -d "$instance/config/new.XXXXXX")
  echo "working in $new"
  git clone -q --depth 1 https://github.com/maguerrieri/claude-toolbox "$new/src"
  test -f "$new/src/plugins/ticket-workflow/skills/ticket-workflow/SKILL.md"
  dest="$instance/config/plugins/ticket-workflow"
  if [ -e "$dest" ] || [ -L "$dest" ]; then mv "$dest" "$new/old"; fi
  mv "$new/src/plugins/ticket-workflow" "$dest"
)
```

The folder it prints holds the clone and the old copy. If the last step
fails, move `old` back from there. Delete the folder once a thread has
loaded the new copy. Do this while no Antigravity thread is mid-issue.

This leaves `~/.gemini/config/plugins` alone, so it doesn't affect the
local reviewer account above. The path has no version directory, so an
approval rule that names a script keeps matching after an update.

#### Approval prompts on the workflow's scripts

In T3's "auto" mode on agy 1.5.31, a command run outside Antigravity's
sandbox goes to its reviewer, which reads what the command would do.
`gh` can't reach its sign-in from inside the sandbox, so every script
that calls GitHub runs outside it. Repeated runs against a pull request
number that doesn't exist, so nothing was written:

| Command, outside the sandbox | Asked for approval |
| --- | --- |
| `owner-review.sh request` | 5 of 5 |
| `owner-review.sh clear` | 2 of 5 |
| the same script under another name, `clear` | 2 of 5 |
| a script of the same name that only prints | 0 of 5 |
| `branch-name.sh`, a `gh api` read, `git status` | 0 of 3 |
| `owner-review.sh request` with the rule below | 1 of 13 |

The results point to the script's contents, not its name. Its write to
GitHub is the likely trigger, though no run isolated it. That write is
the script's purpose, so the script stays as it is. To stop the prompts,
add an allow rule to
`<instance>/antigravity-acp/settings.json`, beside the keys already
there:

```json
{"permissions": {"allow": ["command(bash <plugin root>/scripts/owner-review.sh)"]}}
```

`<plugin root>` is the absolute path of the copy the thread runs. The
test used a copy at `~/.gemini/config/plugins/ticket-workflow`. The rule
isn't a guarantee: the one run that still asked had first tried the
command inside the sandbox. The approval rules are yours. No thread
edits them for you.

### Planner filing and supervised epics

Use ticket-workflow 0.89.0 and spawn 0.26.0 or later together, which
also bring the stay-through-review default below; 0.76.0 and 0.18.0 are
the minimum for filing. Update the marketplace and both plugins in the
active provider's install, then open a fresh thread. Check the loaded
manifest versions, the same host contract version in both plugins,
t3-assignment.md, t3-dispatch.md, t3-return.md and spawn's T3 backend. Check tracker search and write access separately
from task, launch, read, send and PR tools. Versions before
0.76.0 lack supervised planner filing. Report the missing capability and keep
the plan. Never substitute the project copy. Filing alone needs only
the workflow plugin and tracker.

“Should we file these?” asks for advice. “File a bug about this workflow”
asks the planner to check for duplicates and return one link. An explicit
file-and-launch request runs the two checks separately. Approval of a
specific implementation plan can authorize the work while leaving the
new thread permission open. Ask for just the missing grant.

For example, the owner of a project can ask the planner:

> File the agreed epic and launch a separate supervised coordinator
> thread for it. I authorize that coordinator to file the two children
> in the approved plan, link each new or reused issue to this epic,
> and launch a separate supervised implementation
> thread for each, in dependency order. Implement, test, push and open
> PRs through CI and owner review. Orchestrate corrections within the
> agreed caps. Report privately from each child to the coordinator and
> from there to this planner. Stop before merge.

The coordinator verifies its own instructions and both reporting edges.
It launches each approved unit on that request, which it reads itself in
the planner thread (`t3-dispatch.md`, *Child launch request*). It asks in
its own thread when the request is missing or in conflict, and holds a
unit the owner narrowed, saying so in its next report. A new tracker
child never expands this mandate. Launching on that request needs
ticket-workflow 0.82.0 or later and spawn 0.21.0 or later; earlier versions ask
the owner again for each unit.

**Idea intake.** Tell the planner to turn intake on, and each idea you
mention becomes a Draft issue with its own discussion thread. Nothing starts
from it until you queue the issue and ask for the work. It needs
ticket-workflow 0.91.0 and spawn 0.27.0 or later. The installed skill's
`t3-discussion.md` has the rules.

**Host evidence, 2026-12-13.** The T3 Code orchestration instructions
require a user request for a new thread and exclude “subagent”,
“delegate” and “parallel”. The launch schema exposes a request ID,
workspace strategy and origin metadata. None proves consent. Neither
a standing planner initialization grant for unknown future threads nor
cross-thread mandate recognition is established. So the workflow
doesn't wait for the host to accept one: since #559 the coordinator and
each child verify the owner's own request in host history themselves,
and no host check is claimed. Steering and resuming unfinished work in the same thread are
workflow defaults under an orchestration grant where the host permits.
A launch-only grant excludes both. Interruption remains separate.

**Supervised validation plan (unrun).** In a separately authorized
test project with a fresh installation, record tool outcomes privately.

1. Replay a planning question, filing-only workflow bug, duplicate
   evidence and interrupted create. Verify one issue, no role change
   and no launch. Repeat concrete approval with and without a grant.
2. Try the epic example three ways: a planner request that says nothing
   about child launches (verify the coordinator launches without asking
   again), one that expressly excludes them, then a request in the
   coordinator thread.
   Test a closed duplicate before filing and an interrupted membership
   update. Verify the unit blocker and reuse the resolved ID on recovery.
   Check the coordinator's owner evidence, dependency order, child
   claims and report destinations. Add an unapproved child and verify
   it stays idle. Revoke the mandate and check that dispatch stops.
3. With two reviews on one existing issue, request fixes and continued
   review. Check one writer, verified release and fresh reviews of one
   revised head. Compact, recover and verify no duplicate send or new
   thread. Try a busy writer, changed checkout, exhausted cap and
   launch-only permission. Confirm no interruption or publication grant.
4. Withhold the PR, then a required review. Verify both gaps surface
   before readiness. Confirm the implementer alone watches, releases
   at handoff and reports the exact head, CI, findings and owner action.
   Check that no role merges, closes or deploys.

### When should I ask for a separate thread?

For a quick review, try `/spawn a reviewer to check this diff`. The result
comes back to this conversation, which keeps any PR watch.

If you want to follow an issue in its own conversation, ask your planner
for a separate thread.

> /spawn a separate supervised top-level thread for issue #42 in this
> project on Codex. Implement and test the change, open a PR and stop at
> owner review. Report milestones privately to this planner.

You’ll get a private link to the issue thread, where you can follow its
progress. That thread watches its own PR until handoff. See the
[spawn skill](../plugins/spawn/skills/spawn/backends/t3.md#independent-threads)
for launch requirements and recovery rules.

### Can I shorten that to “spawn”?

Use ticket-workflow 0.92.0 and spawn 0.28.0 together for this shorthand.
It works only if the host accepts the definition and request together. For a
one-off request you can say “File this and spawn a new supervised thread
for it.” In the planner conversation, tell the planner what the word means and
what work you authorize. For example, you could say

> In this conversation, when I directly ask you to spawn work, I am
> asking for a new supervised thread if appropriate. For the next issue
> in this repository, use Codex in a fresh worktree from origin/main,
> implement and test, push a PR, handle authorized reviews and CI, report
> privately here and stop for my review.

Your own definition counts as acceptance. You can include “spawn #123”
in the same message. If your planner proposes the convention, explicitly
accept the proposal before using it.

For shorthand to authorize a thread, both sides must be able to verify
the original owner turns and satisfy their own host rules, even across
providers. If that evidence is unavailable, the planner asks for literal
thread wording before launch. A direct answer about that same task keeps
the pending filing request and its limits. A bounded review needs no such wording.
“Spawn a reviewer” normally selects a bounded task. So does a generic
“/spawn fix the flaky CI test” when one task can do the job without
owning a ticket or PR. “Spawn a new thread”
requires a thread.
“Delegate” and “do not create a thread” rule one out. Parallel or
background work alone never requests one. Reviewer account access and
publication still need their own permissions.

To set the delivery default too, tell the planner

> For concrete implementation requests here, use the file and spawn
> workflow including PR publication, reviews, CI and fixes through owner
> feedback, with private milestone reports here. A separate supervised
> thread is allowed when appropriate.

Then “file and spawn” on an agreed feature supplies delivery permission even if the proposal
never mentioned a PR or reporting. The planner checks for duplicates,
verifies both stages before creating anything, and files or reuses one
issue. The implementer checks the original request and convention,
implements and tests, pushes a branch, opens a PR and runs permitted
reviews and CI. It fixes findings within budget, requests your review,
addresses in-scope feedback and repeats checks and review as needed.
It reports milestones privately to the planner. Merge needs separate
permission. Account access, holds and host requirements still apply.

A narrower convention supplies only the permissions you gave. Asking
for PR review without follow-up edits keeps monitoring without granting
fixes. Missing publication or reporting grants need clarification.
“File an issue” alone ends at filing. Asking for a reviewer grants no
implementation rights. “Local only” ends before push. “Stop at review
request” ends responsibility there. Draft-only work needs a compatible
route. “No reports” rules out the independent issue route. The planner
explains missing permissions before acting. With reporting withheld,
you can instead assign the issue directly in its own thread.
“Spawn #123” alone uses the existing issue without filing. A delivery
agreement limited to “file and spawn” does not extend to that request. These defaults never expand
an existing assignment.

A fresh conversation needs your definition again or an explicit new
thread request. After compaction the planner verifies the original turns,
permissions, issue and writer before acting. If the chosen route needs literal
thread wording, the planner asks for that alone. A successful handoff in
one conversation (#516) establishes no guarantee for another host.

A thread launched with contract v13 stops if it loads v14 on resume.
The same applies to v11 and v12. Follow *Which plugin copy a thread uses*
above and start a fresh assignment after reconciling the old writer.
Deleting the launcher declaration cannot make a thread eligible.

Only a v5–v10 planner issue launch that originally omitted the contract
revision can recover a missing intent record from the verified owner turn
literally requesting that thread. The copy check must pass first, and
launch history must prove the installed revision and original request.
This exception excludes generic threads. New launches record v14.
You can still explicitly stop a verified older active run when the
original binding and current stop permission are clear.

**Supervised validation plan.** In a disposable project with owner consent,
compare a bounded review and a local-only issue launch after the definition.
Check the host records for the selected tool, project, provider, checkout
and one writer. Resume after compaction and repeat the request. Confirm
the same issue and launch are reused. Withhold the launch result and
verify dispatch stops for reconciliation. In a new conversation, try
filing alone and a revoked definition and verify neither launches.
Repeat with an implementation proposal omitting publication and reports
as in #588. Verify feedback and private reporting on both sides, one PR
after recovery and no merge on approval. Repeat with reports withheld
and confirm no issue thread launches.
The offline tests exercise the decision tables. Live interpretation,
recovery and cross-provider behavior of this revision remain unverified.

### Ways to handle owner review

“Address my feedback, and leave the merge decision to me.” New
supervised PR work that doesn't land on your approval (below) does this
by default, including every child an epic coordinator launches. A limit
you set, such as at most one more push, still applies. An explicit
earlier stop wins. Existing assignments keep their original limits.

“Stop when you request my review.” The implementer hands back at the
request and releases its watch, even if you have already approved.

“Watch through my review and tell me what arrives, but don't change
anything.” The implementer keeps watching through your review, flags
requests for changes and waits for your decision. Monitoring alone
permits no edits, pushes, restacks or merge. A final handback always
releases the watch.

A provider that can't keep that watch through review stops before
editing and names what is missing. If it can still watch checks up to
the review request, ask for a stop at the request to run there.

When addressing feedback without landing:

The implementer keeps one watch after CI passes. It reads review bodies
even when there are no inline threads, checks the author and current
diff, fixes in-scope findings and repeats tests, independent review and
CI as applicable. It requests review again when needed. After verifying
your approval of the current head and checking for holds, it stops
watching and reports the head for your decision. It never merges or
closes the issue. Stopping the assignment, closing the PR or merging
elsewhere also ends monitoring.

“Stay responsible for this PR through owner review and land it after
approval” selects [approval-driven START](../plugins/ticket-workflow/skills/ticket-workflow/phases/t3-start.md)
only for a supervised local Codex or Claude Code implementer with the
required permissions. It keeps one merged-mode watch through fixes and
re-review. Ready means the owner gets a link while the thread keeps
responsibility. Only a qualifying GitHub approval can trigger shared
FINISH on this route. Holds, missing evidence or a changed diff prevent
landing. On merge, closure or explicit release check the actual issue
state and confirm monitoring stopped.

With ticket-workflow 0.86.0 and spawn 0.23.0 together, this is the
default for new supervised implementation through PR delivery and fixes,
whether assigned directly or launched by a planner. The default assumes
PR delivery and fixes are already authorized. The local Codex or
Claude Code implementer checks your original request and records that
default. No extra merge prompt follows a qualifying approval. Local,
draft, watch-only and review-only requests, explicit limits and existing
assignments keep their scope. Coordinator launches and delegates never
qualify.

You can also request landing explicitly (#528) in your own words, either when asking the planner for
the thread (“spawn it and let it land on my approval”) or later in the
issue thread itself. The planner quotes your words verbatim in the
launch, and the thread checks them against your message in the planner’s
history. Words the planner wrote, or a merge request relayed by another
thread, grant nothing. Withdraw a grant the same way, or through the
planner. Withdrawing ordinary landing keeps feedback fixes unless you
also limit them. Withdrawing an explicit upgrade restores the previous
delivery. An assignment that began with explicit landing returns to review.
If no review monitoring was agreed, the implementer hands back at readiness
and stops watching. The trigger for landing is still
your approval of the PR’s current head on GitHub. The explicit grant design is in
[the spec](superpowers/specs/2026-12-13-t3-planner-launch-landing-grant.md).

#### Watch coverage and recovery

T3's `until: merged` keeps one watch through green checks for new
comments and reviews. If the thread is canceled, the watch fails or a
wake never arrives, resume the original thread. On any resume it checks
GitHub first, including review bodies, inline threads and comments since
the last sweep. It restores missing coverage only while authorized.
After final release give it a fresh assignment. A link alone delivers
no events. A host without review wakes beyond CI needs that capability.

**Supervised live validation plan (unrun).** With separate permission
and distinct owner and implementer accounts, use a test PR assigned
through feedback and repeat with monitored review. Verify one active merged-mode watch after green CI
and the owner request. Submit a body-only request for changes then
confirm a wake. Expect one fix and re-review for feedback, one notice
and no edit for monitoring alone. Resolve the objection and approve the
current head. Verify the decision report, absent watch, open PR and open issue.
Record any missed wake and test manual reconciliation. The offline
tests exercise decisions, not host delivery.

The [#472 run](https://github.com/maguerrieri/claude-toolbox/pull/472)
observed an approval wake with distinct accounts on an unstacked PR.
It did not establish atomic registration.
An event between the last read and the watch baseline may have no wake.
The offline fixtures model both outcomes on first registration, recovery
and transfer. Live catch-up, stacked waits and recovery remain unverified.

### Reporting to a planner

For an independently authorized launch, the planner and issue thread can
arrange [private milestone reports](../plugins/ticket-workflow/skills/ticket-workflow/t3-return.md)
at launch. Both must recover the original host records before use. The
issue thread reports blockers and review readiness. Monitored review, feedback and landing
assignments keep their watch through approval. A planner-launched landing
assignment, ordinary or explicit, also reports
its own merge. For a monitored review or feedback decision
the planner checks the current held findings against the implementer's
count and references, including local reviews and the PR body's self-review.
Approval leaves those decisions to the owner. After final handoff
a later merge or closure needs a separate resume for the issue thread
to observe and report it. Missing evidence leaves the report local.
Delegated work continues to use native completion. Live delivery remains
to be verified.

### What will the planner tell me?

The planner calls out decisions, permissions, owner blockers and PRs ready
for your review. Routine check results and pushes stay quiet.
T3 may still display its own notifications.

Ask “what next?” for current priorities, active work and recent outcomes.
The planner recommends one action and explains what it could verify.
For individual review rounds, follow the issue thread. A status question
does not subscribe you to future updates.

Run `python3 plugins/ticket-workflow/tests/test-host-contract.py` for offline
table and installation fixtures. These tests interpret the published rows
against synthetic facts. They do not exercise a live model or provider.
