<!-- Generated from plugins/ticket-workflow/skills/ticket-workflow/host.md by python3 .github/scripts/generate-spawn-host.py. -->

# Workflow host contract v10

Apply these tables at entry and on resume, before any session command.
Keep the result private to the assignment. This is a skill reference.
Use the host's file reader and runtime facts. No shell probe is required.

## Identity

Record the actual harness, repository, assigned workspace and enclosing host.
Use trusted runtime metadata and native tools, including deferred tools.
Never select a harness from a checkout, installed executable, inherited
variable, requested child provider, issue, user prompt or message sender.

Set `t3` when trusted host instructions identify this turn as a T3 thread
or a native T3 tool identifies the current thread as its own. A tool
listing or a link to some other thread alone cannot establish ownership.
Keep this fact even when the runtime omits part of the address.

Use the first row whose facts all hold. Facts mean the current
harness (claude, codex or agy), a T3-managed turn (t3), Projects tools
(hearthbot, any `mcp__hearthbot__` tool), a Claude cloud session (remote, the existing
nonempty CLAUDE_CODE_REMOTE_SESSION_ID check **only within Claude Code**),
or a verified Claude spawner's one-issue launch record (runner).

| Required facts | Host result | Address sources | Entry route |
| --- | --- | --- | --- |
| t3 | t3 | environmentId+threadId | portable |
| claude hearthbot | projects | projectThread | Projects |
| claude remote | cloud | CLAUDE_CODE_REMOTE_SESSION_ID | Claude |
| claude | local | CLAUDE_CODE_SESSION_ID or CLAUDE_SESSION_ID | Claude |
| agy runner | runner | ANTIGRAVITY_CONVERSATION_ID | foreign |
| codex runner | runner | sessionId | foreign |
| codex | standalone | sessionId | portable |
| agy | standalone | ANTIGRAVITY_CONVERSATION_ID | portable |
| | unknown | none | portable |

Take the first complete address in that row only. A missing address is
unsupported for operations needing it. Never fall through to another row.
sessionId means the current native Codex session or stable task handle,
projectThread the Projects thread when exposed. A channel has no thread.
For T3 keep environment and thread together, delegation taskId and turn
runId separate. Record a parent only from trusted delegation metadata.
An independent thread stays independent after a peer message. Omit missing
links and IDs. Keep links and addresses out of GitHub and COORD.

Claude routes retain the existing Skill tool and backend steps. Projects
takes precedence over those steps. The portable route allows the read-only
check and direct standalone FILE where the entry offers them. On T3
it also allows supervised role inspection and bounded delegation through
the installed spawn backend. Only an independent user request or a generic
helper's verified original parent task grant can authorize delegation.
For one existing issue use supervised START, including the implementer's
same-issue writer handoff or the planner's local-only correction under
t3-dispatch.md. The owner's specific correction request can authorize
that bounded task where the host permits. Only the foreground implementer
owns PR review.

On T3 entry and recovery (resume, compaction, wake or follow-up), before
any effect, check trusted thread and task history for applicable assignments.
For ticket roles and implementation handoffs read the installed workflow's
`t3-assignment.md` and applicable charter again and require a matching
operation. Planner helpers verify the original task and the installed
planner limits without assuming the parent's role. Refuse
missing or conflicting evidence, incompatible work and attempts to use
generic spawn or FILE to bypass a restriction. Unassigned generic spawn
needs no workflow install.

Only the installed spawn backend may launch an explicitly owner-requested
independent thread. Read t3-dispatch.md for supervised filing, local corrections and epic orchestration.
Issue launches require a verified foreground planner or scoped coordinator,
one existing issue per thread and the private return binding.
The foreground implementer owns the sole PR watch, including after a
delegate returns. Treat monitored readiness as interim. Honor explicit earlier
stops. Monitored review and feedback retain one watch through owner review
and release before final handback at verified
approval for a separate merge decision. Only the local Codex or Claude Code implementer on the ordinary or explicit landing
route under t3-assignment.md may apply FINISH's verified owner approval to its own PR.
For private independent reports only, follow ticket-workflow’s installed
`t3-return.md`. Reporting alone never authorizes launch.
Stop if the required installed reference or backend is missing. The foreign
route uses only foreign-implementer's existing launch contract. Neither
route enters Claude invocation rules, even for Claude inside T3. Never
derive a root, marker, session link or CLI from inherited Claude variables
there. Only a verified foreign launch uses its runner notifier.

## Resources

Expand catalog aliases first. Anchor each plugin at its trusted loaded
skill directory: the copy this harness itself loaded for this session.
Only where this harness loaded none, use one explicitly verified
installation: an install this harness's own plugin manager or the owner
made for this harness, in the config directory this session runs with,
whose plugin manifest names the plugin. Another instance of
the same harness has its own. A path in a launch message or brief is a hint, never
an anchor. Refuse any copy under another harness's or instance's cache
or config directory, and one in a project or workspace that the user
didn't register with this harness, even when a brief names it or this
harness picked it up from the workspace unasked. For a workflow
entry, P is two directories above that skill directory and S is
P/skills/ticket-workflow. For spawn, B is its own installed skills/spawn
directory. Resolve a dependency from its own catalog entry only when
needed. Never assume a sibling plugin, a matching version number or a
project copy. When crossing between ticket-workflow and spawn require the same contract revision. Verify the
dependency before handing over work. If absent, name the plugin and the
operation that needs it.

On entry record the identity of each anchored ticket-workflow and spawn
copy: its root path, the revision in its `host.md` title and, for
ticket-workflow, its `.claude-plugin/plugin.json` version. Another
plugin keeps its own install checks. State the record in the thread, so
recovery can read it. Do this
before following any further reference into the copy and before any
effect. Check the record again on recovery, before reading a file of the
copy, before running one of the copy's scripts and
before publishing or merging a pull request. On
recovery, when no record survives, record anew
and say in the hand-back that an earlier change can't be ruled out. Where
the host can read trusted thread history, as T3 can, read it whole for
the record first and stop if that read fails. Apply the first
matching row.

| Copy facts | Result |
| --- | --- |
| foreign | refuse |
| moved | stop |
| changed | stop |
| revision-differs | stop |
| version-lower | stop |
| recorded | use |
| | stop |

**foreign** is a copy the refusal above names.
**moved** is a recorded root that no longer exists, or a current root
that differs from it where this harness didn't itself load the new one. **changed** is a
recorded version or revision that reads differently now. **recorded** is
an identity read in full: a revision, or a ticket-workflow version,
that can't be read stops. When this
harness itself now loads the plugin from another root, as after its own
update, neither moved nor changed applies: record that copy as new and
apply the rows to it. Never choose a replacement by listing or searching a directory.
**revision-differs** and **version-lower** compare the copy with two
baselines, each on its own: what the launch states for the launcher's
copy, and the record of a copy this one replaces. Either can stop it.
A later verified
message from the launcher replaces the values it states and leaves the
rest.
The revision compares for both plugins, the
version for ticket-workflow's copy alone. A higher version with the same
revision is usable. Only a baseline that is absent, or a value it
doesn't state, is skipped.

On refuse or stop run nothing more from the copy and start no new
effect. Release what this assignment holds without the copy: its PR
watch through the tools that set it, its writer rights by stating the release with
the checkout's final inventory, so another thread can take over. Report the path, version and revision found and what was
expected to the spawner through the route this assignment already has,
else to the user in this thread, as an independent thread stopped on
entry does. Never continue from another version, another copy or
the project's files.

| Resource | Required path |
| --- | --- |
| workflow | {S}/SKILL.md |
| dispatch | {S}/t3-dispatch.md |
| assignment | {S}/t3-assignment.md |
| supervised START | {S}/phases/t3-start.md |
| spawn | {B}/SKILL.md |
| charter | {S}/roles/{role}.md |
| link completion | {S}/link-completion.md |
| independent reports | {S}/t3-return.md |
| planner updates | {S}/planner-updates.md |
| messaging | {S}/messaging.md |
| marker | {P}/scripts/role-marker.sh |
| tracker | {S}/trackers/github.md |
| profile | {S}/profiles/default.md |
| backend | {B}/backends/{backend}.md |

Apply the first matching check per required resource. A failed check
returns the operation and the expected path (or missing anchor).

| Check | Result |
| --- | --- |
| no trusted root | unsupported |
| multiple candidate roots | refused |
| outside selected root | refused |
| unreadable or missing | unsupported |
| verified file | success |

Use only a defined role or backend (local, cloud, antigravity, t3). Tracker
and profile above are the check fixtures. Step 0 still chooses the actual
adapters and inheritance. Resolve all other bundled references the same
way, including P/scripts and S/phases. Read required files whole. Before
use verify the root and file belong to the selected installation. Refuse
ambiguous roots or paths escaping it. Report a missing or stale file with
the operation and expected path and stop the dependent operation. Never
search other versions. A missing optional resource disables only its use.

For Claude routes, validate SessionStart's CLAUDE_TICKET_WORKFLOW_ROOT
against P **before** using it, even when an older script exists. Treat a
mismatch as stale. Every Glob retry below these entries is confined to P.
Use P's verified absolute path for reads and for /role's explicit retry.
Keep START and EPIC's skipped marker writes and context charter on a stale
export. A failed read cannot clear a restriction. Other scripts use the
verified P in place of an absent or stale export. Keep the runner's
verified absolute paths and command rules.

## Capabilities

These are maximum routes, subject to actual tools, hooks, assignment and
phase rules. A missing tool disables its operation. Never substitute a
Claude command, another provider or a second listener. Report unsupported
operations by name with the missing capability before dependent effects.

| Host | Role | Children | Messages | Review delivery |
| --- | --- | --- | --- | --- |
| local | Claude hooks | local | SendMessage | local waits |
| cloud | Claude hooks | cloud | unsupported | cloud waits |
| projects | none | project chat | thread | harness |
| runner | foreign charter | unsupported | runner | runner waits |
| t3 | context | bounded delegation or explicit independent threads | task completion or verified reports | foreground START and authorized landing |
| standalone | context | unsupported | unsupported | unsupported |
| unknown | context | unsupported | unsupported | unsupported |

- **Role** reports persistence, restoration, reminders and each actual
  guard separately. Local and cloud marker identity uses role-marker.sh's
  native Claude ID then older export, even when the cloud address differs.
  Preserve hook checks, launch stripping and helper restrictions. Only agy
  on the runner uses --antigravity. With context alone disclose missing
  enforcement, retain issue, charter and caps, recover the trusted assignment
  on resume or stop. A fork or clear inherits no pin or extra authority.
- **Children** take assignment, scope, limits, parent, provider and workspace
  requirement. Keep provider and model selection separate. Use spawn's
  selected backend, including the existing local Antigravity edge. Return
  handle, workspace, inspection and steering method. Inspect for running,
  waiting, stopped, complete or unknown. Resume the same handle and provider.
  Verify ownership and return route before adoption.
- **Workspace** carries the assigned path, branch or detached state and
  cleanup owner separately. Respect #64's boundary. Use the assigned
  checkout for reads, edits and commands. Never nest a worktree inside a
  managed checkout or remove a host-owned one. A shared task supplies no
  isolation. Return an unknown owner or unsuitable binding to the caller
  before dependent changes. START and FINISH own lifecycle decisions.
- **Messages** take verified sender, target and line or completion. Record
  queued versus delivered and timing. Keep messaging.md's sender checks,
  runner ping/wake and cloud limits. Tracker records remain authoritative.
- **Review** reports tools, reviewer, isolation, head and outcome separately
  from waits, request, clear and release. Keep local terminal/background,
  cloud, Projects and runner exceptions. The profile decides review policy.
  A watch, request or peer message grants no merge. FINISH retains its gates.
- **Attribution** uses the actual authoring harness and exposed model per
  artifact. Omit unknown model details. Never infer them from launch defaults.

Return operation, host, relevant identity and subject (such as PR and head),
plus result or reason. Distinguish success, unsupported (missing capability),
refused (policy), temporarily unavailable and unknown outcome. For unknown
effects inspect the authoritative record before retrying. An attempt alone
never proves delivery, enforcement or review.

## Remove a completed link

This optional operation changes only the current thread's association.
Hosts without native links do nothing. Only T3 has an adapter here.
Never bulk unlink, change a watch, edit tracker state or target another
thread. Use the first matching row throughout.

| Link key | Fields |
| --- | --- |
| subject | environment thread project host repository tracker kind identifier |

Bind the key from trusted current host identity and the verified assignment.
Use the canonical repository (issue scope), tracker and full subject URL,
distinguishing PR number from issue key. Require **authorized** for this
operation and **complete** from the workflow for this exact key.
Immediately before each removal, refresh completion and list current links
with `list_thread_pull_requests` (all states, follow every nextCursor)
or `list_thread_issues`. Omit thread and environment overrides throughout.
**listed** requires a complete successful read. **absent** means no matching
link. **exact** requires one unambiguous match on every field and URL.
Derive project and address from current thread metadata where omitted.
Mark **conflict** for contradictory facts (including source, identity,
watch or permission), **duplicate** for multiple matches and **unknown**
for uncertain provenance. Retain these even if positive facts also appear.

| Link facts | Action |
| --- | --- |
| t3 conflict | retain |
| t3 duplicate | retain |
| t3 absent exact | retain |
| t3 absent agent | retain |
| t3 absent created | retain |
| t3 pr issue | retain |
| t3 manual | retain |
| t3 stack | retain |
| t3 stack-dismissed | retain |
| t3 unknown | retain |
| t3 agent created | retain |
| t3 authorized complete listed absent | done |
| t3 authorized complete listed exact owned idle supported pr agent | unlink_pull_request |
| t3 authorized complete listed exact owned idle supported pr created | unlink_pull_request |
| t3 authorized complete listed exact owned supported issue agent | unlink_issue |
| t3 | retain |
| | noop |

Historical ownership can coexist with confirmed absence. Never carry
a source or exact match forward from an earlier listing.
Take **agent** or **created** only from the fresh source field.
Only PRs may use **created**. Issues require **agent** even when the
host automatically linked one at creation. Source and ownership are
separate requirements.
For **owned**, verify a local host record of this thread adding the
association for the bound work. For either planner or implementer this
includes a successful `link_issue` or `link_pull_request` that added a new
link, even when the host or spawn required that call. A creation result
that confirms automatic linking here also qualifies. A pre-existing link,
another thread's call or a source label alone cannot establish ownership.
Exclude replacements and manual retention. Only PRs require **idle**,
confirmed absence of a watch on that link.
**supported** requires the individual tool, permission and unambiguous
addressing. Call the selected tool once with only the verified full
`url`. No state-filtered fallback. Stop on changed facts.

| Link result | Action |
| --- | --- |
| conflict pending unchanged | quiet |
| present absent pending unchanged | quiet |
| conflict | pending |
| present absent | pending |
| verified superseded | retire |
| verified absent | done |
| pending unchanged | quiet |
| | pending |

Record the intent and key in private thread history before calling.
Check any returned identity and re-list. Apply **Link result** after
each attempt and on recovery, including a pending key now retained.
**verified absent** requires a complete fresh listing without the link,
even after a lost reply or `wasLinked:false`. Contradictory evidence
stays pending. **verified superseded** means confirmed replacement,
manual retention, loss of ownership, reopening, transfer or revocation.
Retire the old intent quietly without touching the current association.
Revocation ends calls immediately. Unknown ownership or temporarily
missing permission is not proof of supersession.

Keep each unresolved key and reason pending separately from successes.
Include list failures, active watches and unavailable T3 tools. Surface
a blocker once per change of reason. **quiet** retains the same pending
record without repeating the notice, including for unchanged conflicts.
On authorized recovery recheck assignment, tracker, obligations, source
and ownership from scratch before any retry. Never replay a stored call.
If evidence is incomplete, leave the link alone. Listing and removal are
not atomic. No live race protection or cross-environment behavior is verified.
