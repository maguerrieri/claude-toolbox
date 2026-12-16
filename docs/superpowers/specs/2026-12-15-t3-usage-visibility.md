# Usage visibility for T3 threads: findings

**Date:** 2026-12-15
**Issue:** #572
**Where:** the owner's Mac, as the macOS user the sessions run as. The thread ran on Claude
Code 2.1.347 under T3 (Agent SDK 0.3.321, entrypoint `t3-code`). Also checked: codex-cli
0.177.4 and agy 1.5.31. `<root>` below means a Claude config root (`$CLAUDE_CONFIG_DIR`).
Every Claude figure below is from the provider instance, and so the root and account, the
thread started on. Late on the review day the thread was moved to a second Claude instance
(finding 6); "this thread's root" means the first throughout.
**Status:** findings and a recommendation for the owner. Nothing is built.

## Summary

The status line cache that standalone sessions read is the wrong source for T3, and an
unreliable one even outside T3. No T3 thread was seen writing it. On the day of this note
it showed a 7-day figure of 14% that hadn't changed since 2026-12-11, while a live response
on the same config root said 63% at the same moment. That is consistent with a days-old
reading, the last one the rendering session received, though when the two diverged can't be
told, and that the session which wrote the cache used the same login wasn't checked.

Recent observations do exist, without reading any credential (how fresh each is, below,
under *Freshness*):

- **Claude:** the SDK stream carries a `rate_limit_event` with both windows (every one
  seen did, 19 in this thread's log). T3 receives it and logs it per thread. The one
  headless model call tried also returned one; a call that returns none leaves headroom
  unknown.
- **Codex:** its `token_count` events carry `rate_limits` (all 377 in the newest session
  file did). Codex writes them to its own session files, and T3 logs them as `rateLimits`.
- **Antigravity:** `agy usage --json` returns each quota bucket's remaining fraction and
  reset time, with no model call and no conversation. T3's logs on this machine show no
  quota data for Antigravity threads.
- **T3:** it logs the Claude and Codex figures already, in its provider event logs, but
  none of the T3 tools offered to this thread exposes them: `orchestrator_capabilities` and
  thread records carry no such fields, and no tool in the list names usage, quota or limits.

The recommendation, at the end: ask T3 to expose the figures it already receives, and
until it does, build nothing that parses T3's internal logs.

## What the issue observed, reproduced

| Observation in #572 | Result |
| --- | --- |
| Standalone sessions read `.rate_limits` from `<root>/cache/statusline/latest.json`, written by the status line | Confirmed. The owner's `statusline.sh` writes the whole stdin payload there on each render, plus `five_hour.tsv` and `seven_day.tsv` histories. |
| The file was last written about 80 minutes before, by another session | Confirmed, and consistent with T3 threads never running the status line (below). The last write, at 09:33 local, came from a session on Claude Code 2.1.337, consistent with a standalone terminal session, since this thread runs 2.1.347. This thread, started at 10:53, left it untouched. |
| The copy held only `seven_day`, no `five_hour` | Confirmed and corrected: the account does have a 5-hour window (a live event carried one), so the missing window is consistent with stale figures (below). |
| The other two roots' files were two and three days old | Confirmed: last written 2026-12-12 and 2026-12-13. Their figures weren't read. |
| `orchestrator_capabilities` says nothing about limits | Confirmed. It lists provider instances, models, options, runtime modes and features. Thread and run records (`t3_thread_read`) carry no token, cost or limit fields either. |
| Nothing known for Codex or Antigravity | Corrected: Codex's figures are on disk, and `agy usage --json` reports Antigravity's. |

## Findings

### 1. Claude Code under T3 is not seen to render the status line

T3 runs Claude through the Agent SDK. A headless session (`claude -p`, the same
non-interactive path) given a throwaway `--settings` whose `statusLine` command logs
each call made one model call, and no invocation was recorded: the log file was never
created.
This thread's own root file kept its 09:33 time through the whole thread. Both are
consistent with headless and SDK sessions skipping the status line, so that the cache moves
only when some standalone terminal session on the same root renders. There was no positive
control (the same settings in an interactive session), and only these two paths were tried.

### 2. The cache's figures can be days behind the account

The `seven_day.tsv` history on this thread's root shows the 7-day figure moving 5 → 12 → 13
→ 14 between 2026-12-09 and 2026-12-11 14:57, then holding at 14 through every render up to
2026-12-15 09:33, with the same `resets_at`. A `rate_limit_event` from a model call on the
same root at 10:56 read 63% for that window, and the T3 thread's own events read the same.
Usage clearly moved in those four days (several T3 threads ran on this account), so the
payload a session renders is consistent with being the figures from that session's own last
API response. An idle standalone session keeps rendering on a timer (this root's settings set the
status line's `refreshInterval` to 60 seconds), so the file's modification time looks fresh while its figures went
unchanged for days, consistent with their being days old. **A file's mtime does not show
its figures' age.**

`five_hour.tsv` last recorded 0% at 2026-12-11 22:49, with `resets_at` 22:50, and no render
since has carried a 5-hour window. That is consistent with the payload dropping a window
once its `resets_at` passes, while the session that would refresh it makes no calls. It is
not a sign that the account lacks a 5-hour limit: the live event at 10:56 carried one (33%).

### 3. Where fresh Claude figures are

**In the SDK stream.** The stream carries events of this shape (values from the probe).
The probe's one turn emitted one, and this thread's T3 log held 19, all with both windows.
Whether every turn emits exactly one wasn't established, since the log doesn't tie events
to turns plainly:

```json
{"type": "rate_limit_event",
 "rate_limit_info": {"status": "allowed", "rateLimitType": "five_hour", "resetsAt": 1797377400,
   "unifiedWindows": {"five_hour": {"utilization": 0.33, "resetsAt": 1797377400, "status": "allowed"},
                      "seven_day": {"utilization": 0.63, "resetsAt": 1797368400, "status": "allowed"}},
   "overageStatus": "rejected", "isUsingOverage": false, "usageScopes": {"...": "..."}},
 "written_at": "2026-12-15T18:56:55.440Z"}
```

Utilization is a fraction (0.63), where the status line payload uses a percentage (14).
`written_at` dates the figure. The model in a session never sees this event: it goes to
whoever drives the session, here T3.

**In T3's provider logs.** For a Claude thread, T3 writes the provider events, this one
included, to `~/.t3/userdata/logs/provider/events.<thread>.log`, one log per thread, each
line carrying the provider instance ID (`claudeAgent_<instance>`, inside its
`providerSessionId`). A thread finds its own log from `T3CODE_THREAD_ID` in its environment. (Codex's figures went to
a shared log instead, below.) This thread's log had 16 such events
after a few minutes, the newest a few seconds old, and 19 by the end of the review step.
A thread can read its own log, but the format is T3's internal one, undocumented and free
to change, and the logs hold whole transcripts. A reader must extract only the
`rate_limit_info` fragment with its event's timestamp and instance ID, through a structural
filter (`jq` selecting the event type and projecting those fields) so that no other line
reaches its context, never with a file read, `cat` or a plain-text `grep`. It must not open
another thread's log at all, a child's included.

**By making a call.** `claude -p --model haiku --tools "" --output-format stream-json
--verbose "ok"` from a scratch directory, with `CLAUDE_CONFIG_DIR` set to the root in
question, returned a newly observed `rate_limit_event` here, for the account that call ran
on: the root's own login, unless an authentication override in the environment replaced it
(*Which account*, below). It cost about $0.016
of usage here. It reads no credential file itself (Claude Code reads its own login, as any
session does).

There is no CLI subcommand for usage (`claude --help` lists none).

### 4. Codex

Codex's `token_count` events carry `rate_limits`: `primary` and `secondary` (null here) with `used_percent`, `window_minutes` and `resets_at`, plus `credits` and the
plan type. In the newest session file all 377 `token_count` events carried them (147 when
first counted, earlier in the day). Codex writes these events to its session rollouts,
`~/.codex/sessions/YYYY/MM/DD/rollout-*.jsonl`. Among rollouts known to be on the intended
account, the latest figure is the `rate_limits` with the latest event timestamp, not simply
the last one in the newest file: an older session that is still running can write a later
one. A still-running session from before an account switch can do so too, so where the
rollouts can't all be tied to one account, headroom is unknown. T3's
Codex app-server stream carries the same as `rateLimits` (camel case), logged to
`events._global.log`, which T3 shares across threads and so holds other threads' text.
T3's own Codex runs were seen writing to `~/.codex/sessions/` on this machine: the six
newest rollouts' `session_meta` all named `T3 Code` as originator (that one field was
projected with `jq`, nothing else read). Whether every T3 Codex instance does wasn't checked. On this account only a 7-day window was reported (`window_minutes`
10080, `secondary` null). `~/.codex/auth.json` sits beside the sessions and must not be
read. Codex has no usage subcommand (`codex --help` lists none).

### 5. Antigravity

`agy usage --json` was run once, with the owner's word. It returned in under a second
with `num_turns` 0, every token count 0 and an empty `conversation_id`, so it is a quota
read, not a session. Its shape:

- `.command.data.groups[]`: one per model group, each with a `name` and a `description`
  listing its models. Two groups came back: Gemini models, and "Claude and GPT models"
  (Antigravity's own quota for the third-party models it serves, separate from any Claude
  Code account).
- `.buckets[]` in each group: `id` (`gemini-weekly`, `gemini-5h`, `3p-weekly`, `3p-5h`),
  `window` (`weekly` or `5h`), `remaining_fraction` (0 to 1, so it counts down, where
  Claude's and Codex's figures count usage up) and `reset_time` (ISO 8601, or `null` on a
  bucket that showed 100% remaining, consistent with a window not yet started).
- `.response`: the same table as tab-separated text.

It reported no model usage (zero turns and tokens). Whether the lookup counts against
quota in some other way wasn't checked, but it looks cheap enough to run before an
Antigravity fan-out. Whether
the figures come from the account or from a cache wasn't established: nothing in the
output says when they were measured, so treat them as current only as far as `agy` itself
is. None of the 202 T3 per-thread logs that record Antigravity events on this machine mention
quota or rate limits, and none of the Antigravity lines in `events._global.log` do, so on
this machine no Antigravity quota data was seen reaching what T3 logs. Whether its Antigravity driver
receives or could fetch it isn't known. `~/.gemini/antigravity-cli/` holds an OAuth token
file beside its state, so nothing there is read by hand.

### 6. Which account a figure belongs to

- A Claude thread's own events describe the account it was running on when each was
  written, and name its provider instance. A thread can be moved between instances: this one
  was, after a usage limit cut it off, and its log then showed a different account's figures
  15 seconds after the last event of the first (7-day 17%, then 60%). So one thread's log
  can hold more than one account's figures, and only the events that name the thread's
  current instance count. The thread resumed from a summary of its history, not all of it.
  The account is normally the one its `$CLAUDE_CONFIG_DIR` is signed in to,
  but an authentication override (an API key in the environment, say) can differ, so
  another session's figures on the same root count only once the owner confirms both use
  the same login. A call made on another root reads that root's account, when no
  authentication override applies to the call or the child, which is only right when the
  child will run on it.
- A planner choosing a child's provider instance knows the instance ID
  (`orchestrator_capabilities`), not the config root behind it. T3's settings map the two,
  but that file may hold sign-ins and isn't read. So today a planner can't map an instance
  to a root without the owner telling it, or T3 exposing it.
- The same holds for Codex's session files and `agy usage`: each describes the account
  the local CLI was signed in to when it wrote the figure (Codex), or presumably when it
  was fetched (`agy`, whose caching is unknown). Use one for a T3 instance only when the
  owner has said that instance runs on that same account, and no sign-in has changed
  since. After any account switch, on a root, a CLI or a T3 instance, consider only
  observations from sessions shown to have started after the switch, and drop every earlier
  session's, however new its timestamps, since an old session or a cache can repeat the old
  account's snapshot with a new timestamp. While no such observation exists, headroom is
  unknown.
- Two instances can share one account and so one quota. Moving work between them frees
  nothing, and nothing found here shows which instances share, so a planner asks the owner
  before treating instances as separate accounts.
- `usageScopes.others` in the Claude event carries further entries keyed by an opaque ID.
  Their meaning wasn't established.

## What a thread may read, and must not

This table is a privacy and credential boundary, not a list of recommended sources (the
status line cache is always stale, and parsing T3's logs is not recommended). Every read of
a log or rollout goes through a structural `jq` filter that projects only the named fields.

| May read | Must not read |
| --- | --- |
| `<root>/cache/statusline/latest.json`, `.rate_limits` only, for its own root | `.credentials.json`, the keychain, token caches |
| The `rate_limit_event` of a session it drives | `~/.codex/auth.json` |
| Its own T3 provider log: `rate_limit_info`, plus each such event's timestamp and provider instance ID | Anything under `~/.gemini/antigravity-cli/` |
| Codex rollouts: `rate_limits`, plus each such event's timestamp | T3's settings (may hold sign-ins); any message or transcript text in a log or rollout |
| `agy usage --json`, its `.command.data.groups` | Another thread's T3 log, and `events._global.log` |

## Freshness

Date a figure by its event, never by a file's mtime: `written_at` on a Claude event, the
event timestamp in a Codex rollout or T3 log line. That is the last time the figure was
observed, not proof of when it was measured: an event may repeat an earlier snapshot
(whether Codex refreshes it on every `token_count` event wasn't checked), and none of these
sources carries a measurement time, and `agy usage` carries no time at all, so its age is
unknown beyond "as of the call". A figure older than about 15 minutes says nothing about headroom now, and a window whose
`resets_at` has passed says nothing about that window (the other windows in the same
observation keep their age). Report a stale figure with its age and say headroom is unknown.
Under T3 today a fresh one is in reach only for Antigravity (`agy usage --json`, where the
owner has confirmed its account), or for Claude by a `claude -p` call once the owner has
named the root and agreed to spend it. No cheap Codex call was tested. A thread's own
events date only its own turns, so they can't warn an idle thread: this thread's last event
read 48% of the 5-hour window, the account's other threads used the rest over the next
three hours, and its next turn was rejected at 100% before it ran anything. Only the host
can catch that case. A recent observation
passes this rule without proving the measurement is recent, so a report says "observed",
never "measured".
The status line cache should be treated as stale always, since its age can't be told.

## What a planner does with it

Before a fan-out of N threads on one account, a planner says the account's windows, when
they were observed (`<instance>: 5h 35%, 7d 63%, observed 2 minutes ago`) and the window
resets. Above a threshold (say 80% used of either window, which for Antigravity means
`remaining_fraction` at 0.2 or below in the model group being launched, or a window that
would plausibly run out before the threads finish) it warns and suggests fewer threads, cheaper models, a later
start or another account. It never switches provider or account by itself: that stays the
owner's choice, as #526 already holds for model tiers.

## Recommendation

1. **Ask T3 to expose usage per provider instance.** T3 already receives Claude's
   `rate_limit_event` and Codex's `rateLimits` (seen in its logs; how often per turn
   wasn't established). The ask: a tool (or fields on
   `orchestrator_capabilities`) returning, per provider instance, each window's utilization,
   `resetsAt`, status and the time T3 last received it, plus Antigravity's quota if its
   driver can fetch it. An instance with no figure yet must say so rather than return
   nothing, and each must carry when T3 received it and, where the provider gives one,
   when it was measured, so a planner can apply the 15-minute rule;
   a refresh on demand would be better still. A figure from before the instance's account
   last changed must read as unknown, and a non-secret identifier of the quota an instance
   draws on would show which instances share one. That needs no credential and solves the
   account mapping, since it is keyed by the instance a planner launches on. Of the routes
   found, it is the only supported one that could cover every provider. T3 isn't ours to
   change, so this is a request, nothing more.
2. **Meanwhile, document, don't build.** Correct the owner's *Checking Your Own Usage*
   guidance (in the claude-config repository, not here): the cache's mtime doesn't date its
   figures, and no T3 thread was seen writing it. Add a short paragraph to ticket-workflow's
   planner guidance that Claude headroom on T3 is unknown unless the owner says it, so a
   planner asks before a large fan-out. The same note can point at `agy usage --json`, which
   costs no model usage, for Antigravity, where the owner has said the CLI's account is the
   instance's. Codex's session files are as undocumented as T3's logs and hold other
   sessions' transcripts, and they weren't shown to reflect T3's Codex runs, so the note
   leaves Codex headroom unknown on T3 until T3 exposes it. (They were seen to carry T3's
   Codex runs here, so a `jq` projection of them is a possible stopgap, with the same
   objections as recommendation 3.)
3. **Leave** parsing T3's internal logs: it is undocumented, holds transcripts, and would
   break silently. A small script that makes one cheap call per root
   (`claude -p … --model haiku`) is possible, but it costs usage on every check and only
   covers Claude. Worth building only if the T3 request goes nowhere.

### Proposed follow-ups (not filed)

- A request to T3 for per-instance usage (recommendation 1), filed wherever the owner
  sends T3 requests.
- claude-config: correct *Checking Your Own Usage* (recommendation 2).
- claude-toolbox: a planner note on unknown headroom before a fan-out (recommendation 2).
- #526 (model tiers): a comment proposing that a usage warning suggest the same tier on
  another instance or family, at a break in the work and never as a switch a session makes
  unasked. Whether a thread can switch itself (`t3_thread_configure`) is untested.

## Open

- **`usageScopes.others`** in the Claude event: what its keyed entries measure.
- **Whether `agy usage` reads a cache**, and whether T3's Antigravity driver receives quota
  data at all.
- **Whether every Claude turn emits exactly one `rate_limit_event`.**
- **What sets the Claude event's `allowed_warning` status.** It appeared three times on
  the thread's second instance (5-hour 46% to 49%, 7-day 66%, `rateLimitType`
  `seven_day_overage_included`), where earlier events at similar figures read `allowed`.
- **Whether a Claude call with no model turn** can return a `rate_limit_event`, which would
  make the per-root check free.
