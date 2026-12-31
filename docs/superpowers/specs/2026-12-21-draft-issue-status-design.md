# Draft issues and epic promotion

Issue: #609 (epic #600). The T3 discussion lifecycle and handoff are #610.

## Reading of the issue

`Draft` is a GitHub issue status (`status.name`), not a label or a project
field. It gives an idea a stable number while keeping it out of dispatch.
Every path that starts issue work has to read it, and one owner decision has
to move a reviewed Draft, or an epic with its Drafts, to `Todo`. That move
queues work. It never starts any.

## Facts it rests on

Read live on 2026-12-20 and 2026-12-21, reads only, unless marked *docs*.

- REST `GET /repos/{o}/{r}/issues/{n}` returns `status: {id, name, category}`,
  or `null` when unset. Issue lists and `sub_issues` carry it too. A pull
  request has no `status` key.
- `gh issue view` and `gh issue list --json` have no status field, so the
  usual lookup is status-blind. T3's `read_issue` shows an assigned status by
  name, shows an unset one as `Open`, and shows no parent or prerequisite.
- `parent_issue_url` is there only for an issue with a parent. Native
  dependencies are at `issues/<n>/dependencies/blocked_by`. Both can name an
  issue in another repository.
- GraphQL `repository { viewerPermission planningStatuses }` gives the
  statuses a repo supports and this login's access. REST lists no statuses.
  Cloud sessions can't use GraphQL.
- Every repository read had statuses, so what REST returns where they are
  disabled is **unproven**. `null` and a missing key are both handled.
- *docs*: `PATCH` with `status` also sets `state` as needed, so setting Draft
  on a closed issue reopens it. The field is **ignored** where statuses aren't
  available, so a successful response proves nothing and each write needs a
  read-back.

## One script

`plugins/ticket-workflow/scripts/issue-status.sh <command> -R <host>/<owner>/<repo> …`,
in the style of `link-sub-issue.sh`: digits and names only on the command
line, REST reads through `gh`, bash 3.2 and jq. The phases say when to run it
and what each exit means.

| Command | What it does |
| --- | --- |
| `check <n>` | may work on this issue start? Reads only |
| `support` | can this login set Draft and Todo in this repo? Reads only |
| `drafts` | open Drafts, least recently updated first. Reads only |
| `draft <n> [--from-todo]` | set and verify Draft on a new or a dropped issue |
| `promote <n> [--child <c>]… [--exclude <c>]…` | Draft to Todo, children first and the parent last |

Exits: 0 done or clear; 1 a needed read failed or can't show a status, and
nothing was written (pause); 2 usage; 3 held or refused, nothing written; 4
the owner's decision is needed (`check`), or a write was tried and updates
remain (`draft`, `promote`); 5 a write inside an Antigravity turn, which its
runner would allow unreviewed.

An issue's identity is its repository and number, never the number alone. The
walk follows a parent or prerequisite into another repository on the same
host. Writes stay in the `-R` repository.

### `check`

It walks from the issue to its parent and its prerequisites, and on from each
open one, once each. Prerequisites are native `blocked_by` entries and the
body's dependency lines.

- Any **other** open issue on that walk in Draft holds this one: exit 3,
  naming each Draft and how it was reached. A held start neither asks the
  owner nor changes a status.
- Otherwise, the issue itself open and in Draft is exit 4: confirm once,
  promote, check again, start.
- Otherwise exit 0. Every other status and an unset one behave as they do
  today. A closed target is reported as closed and never asks for promotion.
- A closed prerequisite, or one that is a pull request, holds nothing. A
  target that is a pull request is exit 1.
- A failed read or an unknown shape is exit 1. An issue object with no
  `status` key is status-blind: GraphQL has to confirm the repo has no
  statuses, or it is exit 1. So a cloud session pauses there.
- It lists an epic's open children with their statuses, for the confirmation
  and for EPIC's report.

**Reading dependency lines.** The text can't be understood completely, so the
reader doesn't try. Four review rounds of parsing sentences each found new
wordings it missed, and the owner chose this rule instead:

- A line that contains `Depends on` or `Blocked by`, or `After` right before a
  reference (a link's label may come between), or that is only `After:`, is a
  dependency line. Every issue on it counts, and so does every
  one in the list under it, with or without a blank line between.
- An issue is `#<n>`, `owner/repo#<n>` or an issue or pull request URL on the
  host, a link's target included. Other URLs, HTML entities and words such as
  `C#12` are not issues.
- Code blocks count. Telling where one ends takes a Markdown parser, and a
  block read as still open would hide the real lines after it.
- Skipped: the issue itself, its native sub-issues (an epic's
  body orders its children and would otherwise hold itself), and a checklist
  line that leads with an issue, which is a checklist epic's child.

A native `blocked_by` entry always counts, for a sub-issue too. The rule
serves this check only. `DEPS` stays as it is for START's base and EPIC's
graph, which need the one issue that is meant.

Known limits:

- An issue a dependency line only mentions (`Depends on #6, blocks #5`, `not
  blocked by #5`, a link's label, an example in code) holds the work when it is a Draft and pauses
  it when it can't be read. That shows its reason and is cleared by editing
  the line, while a missed Draft would start work too early.
- A dependency between children that only the epic's body states isn't seen
  when a child is checked. A checklist line that leads with an issue never
  counts, even in a list meant as prerequisites.
- Nor is a reference that the text wraps onto the next line, outside a list,
  or one that follows a heading as plain text, or `GH-5`.

A directive holds whoever wrote it, since a hold grants nothing. Taking a
**base branch** from that text still needs `trusted-author.sh`, unchanged.

### `draft`

For an issue just created as a Draft, or a dropped idea reopened under its
number. Already open in Draft is a success with no write. It otherwise
accepts only an open issue that is unset or in Backlog, where a new one
starts, one closed as not planned, or one reopened whose status stayed at Not
planned. The rest is exit 3: a pull request,
queued or active work, or any other closed issue (a regression gets a new
linked Draft). It checks `support` (exit 1 or 3 with nothing written), sends
one `PATCH` and reads the issue back. On failure it prints the state and
status the issue really has, or that they are unknown, exit 4. A failed
capture can leave the issue open in Todo. `--from-todo` accepts that, only
where this session's own exit 4 reported it there or the owner says so, since
nothing else tells it from work queued in the meantime.

Creating stays the tracker's `CREATE`, followed at once by `draft <n>`: one
path for `gh`, REST and T3, whose `create_issue` takes no status. `support`
runs **before** creating, so in a repo without Draft, or where that can't be
read, the idea stays private. A create whose outcome is unknown is searched
for by title in every state before another try, and reported when the search
can't settle it.

### `promote`

- It reads the target first and refuses a closed one or a pull request.
- Every open Draft child has to be named by `--child` or `--exclude`. If one
  isn't, it writes nothing and exits 3. So is a number that is no child. An
  open Draft child in another repository is refused by name: it is promoted
  or unlinked there.
- For each `--child` it reads afresh, writes only when it is open, in Draft
  and still this parent's, and has to read back open and `Todo`. One in any
  other status, unset and closed included, is left alone and counts as done.
  Excluded and unnamed children are never written.
- Only children the owner was shown as Drafts are named by `--child`, so one
  sent back to Draft while they decided is an unnamed Draft, and refused.
- The sub-issues are listed once, at the start. A Draft added, or a child sent
  back to Draft, while the run is under way doesn't stop the parent. That
  child is still a Draft, so nothing starts it. A parent closed or sent back
  to Draft on the way is left as it is and the run is incomplete.
- A repeat needs the owner's word. Between two runs a write that failed and a
  newer return to Draft look the same, and a flag or file to tell them apart
  would cost more than asking.
- A sub-issue or dependency list shorter than GitHub's own count is a failed
  read, since GitHub leaves out what the login can't see.
- The parent goes last, by the same rule, and only when nothing remains.
  A repeat does only what is missing.
- Past its first checks it always prints the whole outcome, a repeat with
  nothing to write included. #610 consumes it: `promoted`, `unchanged`, `excluded` and `remaining` lines, then
  `ready #<n>` (exit 0) or `incomplete #<n>` (exit 4, or 1 or 3
  with nothing written). A child with sub-issues
  of its own is named, since its Drafts aren't covered.

## Whose decision it is

On every host, `promote` and `draft` run only on the owner's own words in
this session: a direct request, or a yes to the one confirmation. For `draft`
that includes the owner's standing request to capture ideas (#600's intake),
made here or, in a T3 planner thread, by their own `Idea intake:` line (#624),
which never covers `promote`. A message
from another session, a wake, a scheduled delivery, a launch briefing, an
issue or a comment, or a clean review is never that. Without the owner there,
a Draft is held and reported. This is a rule for sessions, like the rest of
the charters. No hook enforces it.

## Where it is wired

- **Tracker (`trackers/github.md`)**: the operations, the exit table and the
  rule above. `START`'s assignment comes after the check, since assigning
  moves an issue to Todo. `github-rest.md` gets the cloud limits, and for a
  session with no `gh`, an MCP read of the status, the parent and the
  prerequisites. A tool that can't show statuses pauses it once, for the
  owner's word. Jira is unaffected.
- **FILE**: only an ask for a Draft uses it. Ordinary filing, `--start` and
  `--spawn` are unchanged.
- **START Step 1, SPAWN Step 1, `/spawn-epic`**: `check` before anything is
  created or launched. `/spawn-epic` resolves the tracker first and skips
  this for Jira.
- **EPIC**: Step 1 checks the epic, Step 5 checks each child before its
  launch. There exits 3 and 4 both hold it, with no second question: a
  terminal row, `held (Draft)`, and what depends on it is `blocked-by`, along
  the run's own dependency graph, ordered checklists included. The rest go
  on. An exit that settles nothing is checked once more, then the child is
  `held (unreadable)`, terminal the same way.
- **Projects mode**: the channel session checks an epic first, as EPIC does,
  and each issue or child before it starts a thread for it. The thread checks
  in START.
- **Foreign implementer**: exits 1, 3 and 4 are a `blocked` ping.
- **T3**: `promote` is an operation of a foreground planner, of a coordinator
  for its epic and children, and of an implementer for its own issue, on the
  owner's own message in that thread, never on its launch record. In
  `t3-dispatch.md` it is a request that ends before Dispatch, and capturing a
  Draft is part of File once. `check` runs before each launch there, and in
  `phases/t3-start.md` after the assignment check, where a launched thread
  returns a `blocked` report. T3's own issue read settles nothing. Only
  `check` does.
- **Planner**: leaves Drafts out of "what next", and lists them on request.

An issue already being implemented isn't checked again on resume.

## Settled points

| Point | Answer | By |
| --- | --- | --- |
| Does a Draft grandparent hold? | Yes, the walk covers every ancestor | #600's "hold the epic and its children" |
| Hold a Todo issue whose prerequisite is itself held? | Yes, its prerequisite can't finish | #600's "any work that depends on them" |
| Can a child be queued under a Draft parent? | Yes, and it stays held | #600 |
| Move Backlog issues too? | No, only Draft | the issue |
| Check support in cloud? | Can't, so the idea stays private | the issue's "if unavailable" |
| A role hook on `promote`? | No, the rule is the charters' | not asked for, and the hooks guard launches |

No question is left for the owner.

## Tests

`tests/test-issue-status.sh` runs the script against a stub `gh` answering in
the recorded shapes and logging each write: each status kind, blind and
failed reads, a Draft parent, grandparent and prerequisite, the dependency
lines, issues of the same number in two repositories, cycles, unsupported
repos, a write that is ignored, refused or uncertain, retry after creation
and after reopening, mixed children, a child added midway, partial promotion
and its repeat, and parent last. `test-t3-assignment.py` covers the operation
rows, that T3's own read settles nothing, and
that each dispatch file runs the check before its first side effect. Live,
only the reads run here. The writes, and GitHub reopening an issue on
`status=Draft`, are left to #600's pilot.
