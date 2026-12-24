# Supervised T3 orchestration

Read on entry and recovery with host.md and t3-assignment.md. Use the
first matching row in each table. Missing facts never count as grants.
These are context instructions. They provide no persistent locks or hooks.

## Resolve the owner's request

Use the owner's own local history and the exact proposal it answers.
Bind repository, issue or proposed unit, acceptance criteria, permitted
effects, provider, checkout, endpoint, reporting, duration, holds and
remaining budget separately. Recheck before each effect. Keep the
planner or epic-coordinator role throughout. Neither edits, even to try
a reproduction, write tests in scratch, or prepare an experimental patch.
Dispatch first. Send the reproduction and criteria to the implementer.
Treat prior experiments as unreviewed evidence.

| Request | Next |
| --- | --- |
| question | advise |
| draft | advise |
| ambiguous | advise |
| followUp | control |
| promote | promote only |
| existing coordinate | resolve |
| file coordinate | resolve |
| existing fixes | resolve |
| existing implement | resolve |
| file implement | resolve |
| approved concrete | resolve |
| file | file only |
| intake | capture |
| | advise |

**Intake** means an idea, a note on an open Draft, dropping one or a return to
Draft, that t3-discussion.md's *Intake* table keeps for itself. A request to file an
ordinary issue is **file**. For **capture** follow that file and never reach
Dispatch.
**followUp** means a specific request to steer, resume,
interrupt or cancel. For **control** go directly to Dispatch and continue
on the existing binding. Never file, launch or replace on this route.
**Promote** means the owner's request to queue a Draft, or a yes to a
review that asked for exactly that. For **promote only** require **check
promotion**, run the tracker's `PROMOTE`, return its outcome and stop
before Dispatch. A planner follows t3-discussion.md's *Queue and settle*
for any `PROMOTE` of its own, from before it asks to confirm one, and before it
starts an issue whose discussion is still open.
A launch asked for in the same words is a separate request.
The **draft** row means draft text. Asking a
planner to capture an idea as a Draft is **intake**. Filing any other Draft
is **file**.
**Coordinate** means a request for supervised epic coordination, including
launch of a separate coordinator when explicitly requested. Resolve the
epic and apply One supervised epic before any child operation. Evaluate
separate instructions in a compound request individually.

Advice includes requested research, planning or draft text only.
A question about filing six proposed tickets grants no filing. A later
request to file a bug about this plugin selects just that bug. **Concrete**
means one unambiguous implementation proposal or enumerated batch with
scope and endpoint. For a new single-issue “file and spawn” implementation
the verified convention under t3-assignment.md’s *File and spawn delivery*
can supply the endpoint even when the proposal omits it. Set file and
implement for that concrete request. “Sounds good, go ahead” accepts that proposal, including
filing when proposed or required by the agreed tracking workflow. It adds
no host permission. “File and spawn” requests both stages. Look for a
matching open issue first. Require successful dispatch preflight
under host.md before creating an issue or reusing a fresh match. Honor explicit local, draft and review
stops. Ask only about missing effects. Never infer push or reporting from silence.

For single-issue filing and spawn requests apply host.md’s *T3 dispatch
intent* alongside these checks. Resolve delivery and reporting before
preflight. Use *File once* below for filing, then repeat the checks on
the confirmed ID. For a new independent launch require both independent
and launch from the respective tables. Apply the host results before dispatch.

## File once

Require **check file**, in-scope owner authorization and tracker access.
Use Step 0's tracker/profile selection and FILE Steps 1–3, replacing
duplicate handling and skipping Step 4. No spawn dependency for file only.
Check prior operations and SEARCH by subject and scope across all states.
Override the adapter's open-only filter here. For GitHub use `--state all`
and include state, or REST `-f state=all` excluding PRs. For Jira remove
`resolution = Unresolved` and inspect status and resolution. Paginate
beyond adapter limits or mark unknown on truncation. Inspect candidates,
closed work and links, and recheck before writing. Serialize each unit
under one verified filer. Do not include private host records in tracker text. Record the intent, scope and result privately.
If another filer may race or search, history or write outcome is incomplete,
mark unknown. Never use unattended create-on-error.

| Duplicate | Action |
| --- | --- |
| unknown | stop |
| ambiguous | stop |
| conflicting | stop |
| closed dropped draft | reopen |
| closed | stop |
| clear match evidence allowed | attach |
| clear match | reuse |
| clear absent | create |
| | stop |

**Draft** means the owner asked for a Draft, directly or, on the **capture**
route only, by the standing request the tracker's `DRAFT` accepts. Then `create` and **reopen** follow
that operation, `support` before a create included, and end there.
**Dropped** means closed as not planned.

Attach only new, verified, authorized evidence to the single exact match,
after checking existing comments. Reuse its link without another write
otherwise. Confirm the tracker result and link the issue. For an authorized
epic child only, run the separate membership check below before returning
its URL. Even if linking fails, retain and report the resolved issue.
Reconcile uncertain effects against history and tracker before retry,
requiring proof of non-acceptance. Stop on closed or conflicting scope
for owner direction. File only ends here without dispatch or any START,
PR or merge authority. A partial batch resumes at the first unfinished
authorized unit. Preserve earlier IDs and dependencies.

## One supervised epic

A planner with **check epic** may launch one independent coordinator for
one resolved epic. Require the owner's explicit new coordinator thread
request, reporting permission and exact remit. Independently record any
owner mandate addressed to that coordinator to file named children
and orchestrate them. These are separate permissions, and a coordinator
launch alone grants neither. Launching approved units as separate supervised
issue threads and receiving their reports follow *Child launch request*.
No nested epic, cross-project work, unattended
EPIC, FINISH, close, deployment or merge. Reject conflicting flags.

Before launch and on receipt or recovery, verify both ends through the
installed spawn backend's Independent threads and t3-return.md. Use
the epic as the issue key and the coordinator charter instead of START
for this edge. Match the original local owner request, planner check,
project, provider, modes, workspace, launch arguments, result and private
binding. Require the coordinator to verify its own mandate from that
history. A forwarded brief or planner grant alone never suffices.
For every child repeat this check and independently bind coordinator
to implementer, including the request relied on under *Child launch
request*, the unit's resolved ID and endpoint. The implementer verifies
both edges.

**Child launch request.** Whoever checks a child launch (the coordinator
before it, the child on receipt and recovery) reads both threads itself,
orders the items about this unit (those about all units or the mandate
as a whole included) by authoritative host timestamps and uses the first
matching row. A launch request is an item the host
attributes to the owner: **planner**, the owner's own request for this
coordinator in the planner thread that launched it, made before that
launch and carried out under this section, or **local**, the owner's
explicit request in the coordinator thread to launch an approved unit.
The planner request covers every approved unit and a local one the unit
it names, each to review-allowing delivery (by t3-assignment.md's
Delivery facts, staying through owner review unless the request stops
at it or asks only to watch) with the child's reports to the
coordinator. **narrowed** means an item later than the latest
launch request, from the owner or relayed by anyone, withholds this
unit's launch or its reports or withdraws the request. A restriction
inside a request that expressly excludes child launches, limits the
coordinator to other work or withholds a unit's launch or reports
counts as later than it. So does an earlier item that withheld this
unit's launch or reports, unless the later request expressly asks to
launch this unit or every approved unit, or lifts that item. Naming the
unit for another purpose, such as filing, lifts nothing. Silence about child launches restricts nothing. Reports here are
the child's to its coordinator: a restriction on upward reports alone
is t3-return.md's and holds nothing. Withheld reports
hold a unit not yet launched, since a supervised child needs its
reporting edge, and end only the reports of a running one. A limit to
local delivery narrows only the endpoint, as does a stop at the review
request or a request to watch only made before the unit's launch. Each
stays for a later request unless that request expressly raises the
delivery. **conflict** means the latest launch request cannot be
ordered against a narrowing, or owner items at the same point contradict
each other. An ambiguity among earlier items that a provably later launch
request or owner narrowing settles is no conflict.

| Child launch request | Result |
| --- | --- |
| conflict | ask |
| narrowed | hold |
| local | launch |
| planner | launch |
| | ask |

**Ask** requests the owner's word once in the coordinator thread, naming
the unit, and also follows a launch the host refuses. **Hold** launches nothing for that unit until a later launch
request for it, and says so in the next report, naming the coordinator
thread as the place to make one. A forwarded brief,
the planner's words or launch arguments, a peer message or a summary is
never the owner's item, and the planner's own permission never stands
in for the owner's. The coordinator names the item relied on in its
private launch report for the unit. Never assume transferable consent
beyond this.

**Check epic scope** is the read-only coordinate operation. Require
the verified epic binding, current mandate and matching epic ID.
Use FETCH, EPIC_CHILDREN and DEPS against the approved units on every
pass. For every T3 EPIC_CHILDREN check, including recovery and report
receipt, include closed children. Override GitHub label and milestone
queries with `--state all` or REST `-f state=all` excluding PRs. Paginate
all sources beyond any default limit. Treat incomplete evidence as
unknown. Require state on FETCH and SEARCH, including REST and every
task-list lookup. Never dispatch closed issues.

For all T3 GitHub membership decisions, including receipt, compare the
resolved issue's REST `repository_url`, `id` and number with the actual
member. For native sub-issues use the paginated REST sub-issues list
and compare full decimal IDs without narrowing. Normalize to the
verified host and owner/repo. For repo-scoped labels, milestones and
local checklist references, resolve each validated number via REST in
that repository. Never strip an external qualifier. Reject PRs, missing
identity, other repositories and ID drift before mapping or acting.
Return the dependency order and blockers. This operation alone
permits no tracker writes, launch or follow-up.

### Confirm child membership

Apply this step only under an explicit mandate to file children of this
epic. In a discussion the owner's yes to its split is that mandate, and
blockers go to the owner there. Keep the confirmed create or reuse result privately before linking.
Verify the target and parent with FETCH and the epic's complete
EPIC_CHILDREN list. Use the same membership mechanism throughout.
Retaining an approved existing member is read-only. Require separate
authority only for writing a relationship, including for a reused match. Ordinary filing or evidence
attachment grants no such change.

| Membership | Action |
| --- | --- |
| unknown | stop |
| conflicting | stop |
| member absent | stop |
| member identity | retain |
| absent authorized supported | link |
| | stop |

**Identity** requires the matching tracker identity above or the verified
Jira project and issue ID. For **link**, use the selected tracker's LINK_CHILD operation once.
**Supported** requires a verified write for the epic's existing membership
mechanism. Use native sub-issues for a new GitHub epic. If only a task
list, label or milestone defines membership, report a unit blocker for
manual linking. Never switch mechanisms or create a partial second list.
Preserve unrelated content and other relationships. Stop
if the write could overwrite concurrent work, change an existing parent,
or needs missing permission or tools. Re-read FETCH and EPIC_CHILDREN
after linking and on recovery. Require confirmed membership before
mapping or dispatch. Reconcile uncertain writes before retrying under
File once. A blocked link leaves the same issue pending, never a second
create. Report it as a unit blocker under t3-return.md.

Keep **units** immutable as approved, including drafts. Maintain a
separate private one-to-one mapping of each unit to its verified issue
ID (identity for existing issues). Append only after verified membership
and a confirmed tracker result. An already authorized existing member
requires no filing grant. Before each operation recover prior entries,
verify them against tracker history and the original plan, and require
the same mapping for every resolved unit. Bind only that unit's entry
to its child. Stop on a missing, conflicting or reassigned ID. Escalate additions,
cycles, changed membership, unclear claims and unsupported stacks. Wait
for verified prerequisites and a supported base. Reserve each share of
the common cap before dispatch and debit usage once across recovery.
Route each eligible unit separately through the checks below. Keep the
two reporting edges private and distinct. Aggregate verified outcomes
and gaps for the planner. On authorized recovery or a new reporting
grant, run t3-return.md's Upward report check for saved receipts using
the original host evidence, without waiting for another child message.
A report cannot trigger another launch.

## Dispatch and continue

Before launching a coordinator or an issue thread, run the tracker's
`STATUS_CHECK` on that epic or issue and follow its table. A coordinator also
checks each unit before its launch, holds one that isn't clear along with its
dependents, and reports it. The host's own issue read never settles this, not
even when it shows a Draft: it names no parent or prerequisite and reads
**Open** for an unset status. Pause when `STATUS_CHECK` can't run. A
correction to an issue whose implementation has begun, or a resume of one,
isn't checked again.

Prefer the existing authorized implementer and checkout. For substantial
work or separate PR ownership prefer an independent thread. Prefer bounded
tasks for small corrections, reviews and verification where supported.
Honor explicit choices, including provider, model and isolation. Never
substitute silently. Use the installed spawn entry and backend for either
route. Check matching contracts, tools, assignment operation, role and
current host restrictions first. No generic fallback.

| Dispatch | Action |
| --- | --- |
| uncertain | pause |
| changed | pause |
| outOfScope | pause |
| stop stopDenied | pause |
| delegated independent | pause |
| delegated fresh | pause |
| delegated bounded | pause |
| independent fresh | pause |
| independent bounded | pause |
| bounded fresh | pause |
| current authorized bound delegated active stop cancel | cancel task |
| helper | pause |
| current authorized bound independent stop interrupt running | interrupt |
| delegated stop | inspect |
| stop | pause |
| revoked | pause |
| expired | pause |
| current bound independent capHint | hint |
| held | pause |
| exhausted | pause |
| complete | retain |
| delegated | inspect |
| busy | inspect |
| waiting | inspect |
| current authorized bound budget independent steerRequest running | steer |
| current authorized bound budget independent resumeRequest stopped outstanding | resume |
| current authorized bound budget independent orchestration running | steer |
| current authorized bound budget independent orchestration stopped outstanding | resume |
| current authorized bound budget exclusive bounded | handoff |
| current authorized bound budget fresh explicit | launch |
| current authorized bound budget fresh | ask |
| | pause |

Select one route per operation. **Independent** and **delegated**
identify existing targets. **Fresh** and **bounded** select a new thread
and a new bounded task respectively. Mark conflicting state or incomplete
evidence uncertain. **outOfScope** means beyond the approved work or
units. A launcher in another checkout still uses the backend's outside
launcher checks.

Evaluate stop authority separately. **stopDenied** includes missing,
revoked, expired or held permission for the stop itself. Work-only
revocation, expiry, holds and exhausted implementation budgets cannot
block a separately authorized stop. **Changed** includes any mismatch
in the original target binding. Never stop an uncertain target.

**Current** requires verified ownership and reconciled host, tracker,
PR and checkout state. **Authorized** covers this specific action and
endpoint. **Bound** matches the assignment and prior effects, including
the exact target or a verified new unit with no predecessor. **Budget**
includes every applicable limit. Check holds per effect. Pause the affected
work and retain outstanding obligations. Never turn a missing, busy or
uncertain writer into a fresh launch. Inspect queued work without resending.

**Independent** means a verified independent thread. For an existing
delegated task use only the backend's task lifecycle, including separate
cancellation permission. **Helper** marks a read-only helper or reviewer.
Only its verified parent may cancel it under cancel-helper. Never upgrade
it to a writer. For a correction use cancel-correction. Both require check cancellation
and the verified active taskId. Use `task_cancel` and verify the outcome.
Never resume an ended ticket task by send.

**steerRequest** and **resumeRequest** mean a current explicit owner
request for that single action on this exact binding, including after
a launch-only grant. Neither grants the other or ongoing orchestration.
**capHint** means the one queued message about a cap call you just
recorded on your own child's PR (t3-assignment.md's check cap call), sent
by the spawn backend's `capHint`. Send it even to a held, exhausted or
busy child, but only when the profile's *On T3* says to.

**Orchestration** includes steering a running implementer and resuming
unfinished work in place within the original mandate, wherever permitted.
Recheck the applicable operation and grant after compaction without
asking again. A launch-only request gives neither follow-up. **Interrupt**
requires separate stop permission and the verified active run. Use the
backend's Inspect, steer and recover and Attempt rules. Never replace,
reset, broaden access or perform destructive actions on this authority.
**Fresh** means only a new thread can satisfy the request. **Explicit**
requires the owner's own request for this separate thread, including
verified shorthand or a literal clarification under host.md’s *Intent
evidence*. For a coordinator's child require a launch under *Child launch request*. Ask once
for that missing permission. Never rely on a standing grant alone.

“Do the fixes, continue the review loop” for known findings on an existing
issue authorizes one writer to correct and test them and obtain fresh
independent reviews each round within budget. It grants orchestration
for those steps only. No new issue, checkout, top-level thread, publication
or scope increase. Reuse the authorized writer. A busy competing writer
blocks handoff. Never upgrade a read-only helper or reviewer.

For **bounded**, exclude existing or pending writers and honor all host restrictions.
For a correction, use the responsible foreground implementer's existing
same-issue handoff when authorized. Alternatively a foreground planner
with **check correction** may reserve its already assigned feature
checkout for one local correction task only. Require verified release
by any previous writer, no active PR owner, no publication requirement,
host permission for bounded delegation and an explicit exclusive interval.
Before dispatch bind the owner's correction grant to the planner's
original project, repository, checkout and branch. Record host cleanupOwner,
issue, task scope, exclusive interval and local endpoint in that private
reservation. Match it to the active task and host on receipt and recovery.
The child's parentDelivery names this reservation's endpoint. The planner
gains no implementation authority.
Use supervised START's workspace checks and Bounded handoff steps 1–3
with planner as parent, local delivery only and the matching backend
block. The delegate verifies the planner operation and original correction
request on receipt and recovery. Return changed head, tests, usage, holds
and release by task completion. The planner verifies results read-only
and stays out of implementation. No transfer on ambiguous completion.
Only after release may the next writer take over. A subsequent pass
for fresh findings on the revised head is a distinct bounded unit.
Key it by issue, checkout, revised head and review round. Verify previous
completion, release, results, remaining grant and budget before a new
transfer. Never create a second unit for the same pass or use this
to retry an uncertain, failed or unfinished task.

## Verify the outcome

Combine both reviewers' findings into one correction pass. Pin the revised
head and base, obtain fresh read-only reviews on that same range using
the profile's authorized routes and repeat within the remaining cap.
For local corrections the planner arranges those bounded checks when
authorized, without publication. For PR work the responsible foreground
implementer alone runs START, owns the watch and reports through
t3-return.md. On a changed head invalidate stale results. Track every
unit privately to its actual endpoint, even after a blocker.

| Review delivery | Status |
| --- | --- |
| held | outstanding |
| stale | outstanding |
| pr head reviews findings ci owner released | ready |
| | outstanding |

Use this table for review handoff. For monitored review, feedback
delivery, or landing delivery whose grant is verified, follow supervised START's
readiness, continued coverage and release rules instead. Never treat its initial ready report as release.

Verify the PR URL, exact current head, required independent review results
and coverage gaps, dispositions of required findings, green CI, START
gates, owner request outcome and watch release. Report holds, gaps and
next owner action. Passing tests alone or missing required reviews leave
work outstanding. Continue authorized steps or identify the precise
blocker. Never extend a local, research or draft endpoint to reach ready.
No orchestration operation grants landing.
