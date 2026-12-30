# Usage visibility for T3 threads: findings

**Date:** 2026-12-15
**Issue:** #572
**Where:** a Mac, as the macOS user the sessions run as. The thread ran on Claude Code
2.1.347 under T3 (Agent SDK 0.3.321, entrypoint `t3-code`). Also checked: codex-cli 0.177.4
and agy 1.5.31. `<root>` below means a Claude config root (`$CLAUDE_CONFIG_DIR`).
**Accounts:** the thread started on one Claude provider instance and was moved to a second
late on the review day (finding 6). Live Claude figures below are the first instance's,
except where the text says "second instance". "This thread's root" is the first instance's
root. Which account the session that wrote its status line cache used wasn't checked.
**Status:** findings and a recommendation for the owner. Nothing is built.

## Summary

The status line cache that standalone sessions read is the wrong source for T3, and an
unreliable one even outside T3. No T3 thread was seen writing it. On the day of this note
it showed a 7-day figure of 14% that hadn't changed since 2026-12-11, while a live response
on the same config root said 63% at the same moment. That is consistent with a days-old
reading, the last one the rendering session received, though when the two diverged can't be
told, and that the session which wrote the cache used the same login wasn't checked.

Recent observations do exist, without reading any credential. Existing isn't the same as
usable: *What a thread may use* says which a thread may read and what each is good for.

- **Claude:** the SDK stream carries a `rate_limit_event` with both windows (all 19 in this
  thread's log before its move did). T3 receives it and logs it per thread. The one
  headless model call tried also returned one; a call that returns none leaves headroom
  unknown.
- **Codex:** its `token_count` events carry `rate_limits` (all 377 in the newest session
  file did). Codex writes them to its own session files, and T3 logs them as `rateLimits`.
- **Antigravity:** `agy usage --json` returns each quota bucket's remaining fraction and
  reset time, with no model call and no conversation. T3's logs on this machine show no
  quota data for Antigravity threads.
- **T3:** it logs the Claude and Codex figures already, in its provider event logs, but
  they weren't found in what it offers this thread: `orchestrator_capabilities` and the
  thread and run records carry no such fields, and no tool's name mentions usage, quota or
  limits.

The recommendation, at the end: ask T3 to expose the figures it already receives, with a
refresh on demand, and until it does, build nothing that parses T3's internal logs.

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

T3 runs Claude through the Agent SDK. A headless session (`claude -p`, a non-interactive
path) given a throwaway `--settings` whose `statusLine` command logs each call made one
model call, and no invocation was recorded: the log file was never created.
This thread's own root file kept its 09:33 time while this note was written. Both are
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
API response. Renders kept coming all the while, consistent with an idle standalone session
rendering on a timer (this root's settings set the status line's `refreshInterval` to 60
seconds). So the file's modification time looked fresh while its figures went unchanged for
days, consistent with their being days old. **A file's mtime does not show its figures'
age.**

`five_hour.tsv` last recorded 0% at 2026-12-11 22:49, with `resets_at` 22:50, and no render
since has carried a 5-hour window. That is consistent with the payload dropping a window
once its `resets_at` passes, while the session that would refresh it makes no calls. It is
not a sign that the account lacks a 5-hour limit: the live event at 10:56 carried one (33%).

### 3. Where fresh Claude figures are

**In the SDK stream.** The stream carries events of this shape (values from the probe).
The probe's one turn emitted one, and this thread's T3 log held 19 before the move, all
with both windows. Whether every turn emits exactly one wasn't established, since the log
doesn't tie events to turns plainly:

```json
{"type": "rate_limit_event",
 "rate_limit_info": {"status": "allowed", "rateLimitType": "five_hour", "resetsAt": 1797377400,
   "unifiedWindows": {"five_hour": {"utilization": 0.33, "resetsAt": 1797377400, "status": "allowed"},
                      "seven_day": {"utilization": 0.63, "resetsAt": 1797368400, "status": "allowed"}},
   "overageStatus": "rejected", "isUsingOverage": false, "usageScopes": {"...": "..."}},
 "written_at": "2026-12-15T18:56:55.440Z"}
```

Utilization is a fraction (0.63), where the status line payload uses a percentage (14).
`written_at` dates the observation, not the figure. The model in a session never sees this
event: it goes to whoever drives the session, here T3.

**In T3's provider logs.** For a Claude thread, T3 writes the provider events, this one
included, to `~/.t3/userdata/logs/provider/events.<thread>.log`, one log per thread, each
line carrying the provider instance ID (`claudeAgent_<instance>`, inside its
`providerSessionId`). A thread finds its own log from `T3CODE_THREAD_ID` in its
environment. (Codex's figures went to a shared log instead, below.) This thread's log had 16
such events after a few minutes, the newest a few seconds old, and 19 by the end of the
review step. The format is T3's internal one, undocumented and free to change, and the logs
hold whole transcripts.

**By making a call.** `claude -p --model haiku --tools "" --output-format stream-json
--verbose "ok"` from a scratch directory, with `CLAUDE_CONFIG_DIR` set to the root in
question, returned a new `rate_limit_event` here. It cost about $0.016 of usage. It reads no
credential file itself (Claude Code reads its own login, as any session does).

There is no CLI subcommand for usage (`claude --help` lists none).

### 4. Codex

Codex's `token_count` events carry `rate_limits`: `primary` and `secondary`, plus `credits`
and the plan type. In the rollout sampled, `primary` held `used_percent`, `window_minutes`
(10080, a 7-day window) and `resets_at`, and `secondary` was null, so its fields weren't
seen. Whether the account has another window isn't known. The figures are recorded in two
places:

- **Codex's session rollouts**, `~/.codex/sessions/YYYY/MM/DD/rollout-*.jsonl`. All 377
  `token_count` events in the newest file carried them (147 when first counted, earlier in
  the day). T3's Codex runs write here too, at least some of them: the six newest rollouts'
  `session_meta` all named `T3 Code` as originator. Whether every T3 Codex instance does
  wasn't checked, and none of the fields read ties a rollout to an instance or an account.
  Whether Codex refreshes the figures on every event wasn't checked either.
- **T3's shared log**, `events._global.log`, where its Codex app-server stream carries the
  same as `rateLimits` (camel case).

Both hold other sessions' text. This investigation read only the fields named here, through
`jq`, as a one-off check. It isn't a way for a thread to read usage. `~/.codex/auth.json`
sits beside the sessions and must not be read. Codex has no usage subcommand (`codex --help`
lists none), and no cheap Codex call was tested.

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

Whether the lookup counts against quota in some other way wasn't checked, but it looks cheap
enough to run before an Antigravity fan-out. The shape above carries no measurement time and
names no account, and whether `agy` fetches the figures or reads a cache wasn't established.

None of the 202 T3 per-thread logs that record Antigravity events on this machine mention
quota or rate limits, and none of the Antigravity lines in `events._global.log` do, so no
Antigravity quota data was seen reaching what T3 logs. Whether its Antigravity driver
receives or could fetch it isn't known. `~/.gemini/antigravity-cli/` holds an OAuth token
file beside its state, so nothing there is read by hand.

### 6. A thread can change accounts

A usage limit cut this thread off and it was moved to a second Claude instance. Its log then
showed other figures 15 seconds after the first instance's last event (7-day 17%, then 60%),
consistent with a second account. So one thread's log can hold more than one account's
figures, each event naming only the instance it ran on. The thread's instance now is what
`t3_thread_configure` returns when called with no arguments (it returned the second instance
here). The log's last event can't stand in for that, since it may predate a move.

An instance ID isn't an account, either:

- **What an instance is signed in to** can change, and an authentication override in the
  environment (an API key, say) can replace the root's own login. No event seen shows either.
- **Two instances can share one account**, and so one quota. Moving work between them frees
  nothing, and nothing found here shows which do.
- **A planner can't map an instance to a config root.** It knows the instance ID
  (`orchestrator_capabilities`). T3's settings map it to a root, but that file may hold
  sign-ins and isn't read.

Today only the owner can settle these.

## What a thread may use

Every read of a log is a structural `jq` filter that selects the event type and projects only
the named fields: never a file read, `cat` or a plain-text `grep`, which would bring
transcript text into the reader's context.

| Source | May a thread read it? | What it's good for on T3 today |
| --- | --- | --- |
| `<root>/cache/statusline/latest.json` | Its own root's, `.rate_limits` only | Nothing. Its age can't be told, so treat it as stale always. |
| `agy usage --json` | Yes, `.command.data.groups` | A warning when it's low. It's of unknown age, so it never shows that there is headroom. |
| The `rate_limit_event` of a `claude -p` call it makes | Yes, once the owner has approved the call (test 1 below) | A new observation for the account that call ran on. |
| Its own T3 log | Yes: `rate_limit_info`, `written_at` and the instance ID of each `rate_limit_event` | Its own last turns, for minutes after each. Building on it is not recommended (recommendation 3). |
| Another thread's T3 log (a child's included) and `events._global.log` | **No** | |
| Codex rollouts | **No**: they hold other sessions' transcripts, and can't be tied to an account | |
| `.credentials.json`, the keychain, token caches, `~/.codex/auth.json`, anything under `~/.gemini/antigravity-cli/`, T3's settings | **No** | |

A figure shows headroom only when it passes both tests below. When it fails either, or can't
be shown to pass, headroom is **unknown**, and a report says so. On T3 today that leaves:

- **Codex:** always unknown.
- **Claude:** known in two cases. A call the owner approved shows the account it ran on. A
  thread's own event of the last few minutes shows the account that thread runs on.
  Otherwise unknown.
- **Antigravity:** a low figure from the right account is worth a warning. A high one shows
  nothing, since `agy usage` can't pass the second test.

**1. It's from the right account:** the one the thread runs on now, or the one a planned
child will run on.

- An event in the thread's own log counts only if it names the thread's current instance.
- A `claude -p` call reads the account its root is signed in to, or an override's. So before
  the call, the owner names the root, confirms that no authentication override applies to the
  call or to the instance it stands for, and agrees to the cost. They can do that once per
  account rather than before each call. A thread can't see a sign-in or an override change,
  so it's the owner who withdraws or renews the approval when one does.
- `agy usage` presumably reads the account the CLI is signed in to. It counts for a T3
  instance only when the owner has said that instance uses the same one.
- After a sign-in changes, an earlier session could repeat the old account's figures under a
  new timestamp, so only a session started after the change counts. `agy usage` isn't a
  session and may read a cache, so after a change it doesn't count at all until its figures
  are shown to be the new account's.

**2. It's recent enough.** A figure older than about 15 minutes (a judgment, not a measured
limit) says nothing about headroom now.

- Date it by its event's `written_at`, never by a file's mtime. That is when the figure was
  observed. No source gives the time it was measured, so a report says "observed", never
  "measured".
- `agy usage` has no time at all, so it can't pass. Report it as "as of the call, may be
  cached".
- A window whose reset time has passed says nothing about that window. The other windows in
  the same observation keep their age.

**An idle thread can't warn itself.** Its own events date only its own turns. This thread's
last event before the cutoff read 48% of the 5-hour window. Three hours later its next turn
was rejected at 100% before it ran anything, consistent with other usage on the account. The
host can catch that only by asking the provider again: T3 sees only its own traffic, so the
figures it has logged miss any use outside it.

## What a planner does with it

Before a fan-out of N threads on one account, a planner says the account's windows, when they
were observed (`<instance>: 5h 35%, 7d 63%, observed 2 minutes ago`) and when they reset, or
says headroom is unknown and asks. It warns above a threshold: say 80% used of either window,
which for Antigravity means `remaining_fraction` at 0.2 or below in the model group being
launched, or a window that would plausibly run out before the threads finish. It also passes
on a provider's own warning (Claude's `allowed_warning` status) whatever the percentage,
without claiming what set it off (*Open*). With either warning it suggests fewer threads,
cheaper models, a later start or another account. It never switches provider or account by
itself: that stays the owner's choice.

## Recommendation

1. **Ask T3 to expose usage per provider instance.** T3 already receives Claude's
   `rate_limit_event` and Codex's `rateLimits` (seen in its logs; how often per turn wasn't
   established). The ask is a tool, or fields on `orchestrator_capabilities`, that returns for
   each instance:
   - each window's utilization, `resetsAt` and status, and for Antigravity, if its driver can
     fetch them, the same for each model group, since each has its own quota;
   - when T3 received the figure and, where the provider says, when it was measured;
   - "unknown" where there is no figure, rather than nothing;
   - "unknown" too where the figure can't be tied to the account the instance is signed in to
     now. T3 would record which account, or which sign-in, the session behind each figure
     ran on. A cut by time isn't enough, since an old session can report after a switch;
   - a non-secret identifier of the quota the instance draws on, which shows the instances
     that share one.

   The request includes a refresh on demand, which asks the provider for new figures. Without
   it, use outside T3 stays invisible until T3's next turn on that account. For Claude a
   refresh may cost a model call (*Open*).

   This needs no credential in any thread, and solves the account mapping, since it's keyed by
   the instance a planner launches on. Of the routes found, it is the only supported one that
   could cover every provider. T3 isn't ours to change, so this is a request, nothing more.
2. **Meanwhile, document, don't build.** Correct the owner's *Checking Your Own Usage*
   guidance (in their private config, not here): the cache's mtime doesn't date its figures,
   and no T3 thread was seen writing it. Add a short paragraph to ticket-workflow's planner
   guidance: on T3, treat headroom as unknown unless the owner gives it or has approved a
   call for that account, and ask before a large fan-out. For Antigravity it can add
   `agy usage --json` as a warning only, as above, where the owner has said the CLI's account
   is the instance's.
3. **Leave** parsing T3's internal logs: it is undocumented, holds transcripts, and would
   break silently. A small script that makes one cheap call per root
   (`claude -p … --model haiku`) is possible, but it costs usage on every check and only
   covers Claude. Worth building only if the T3 request goes nowhere.

### Proposed follow-ups (not filed)

- A request to T3 for per-instance usage (recommendation 1), filed wherever the owner
  sends T3 requests.
- The owner's private config: correct *Checking Your Own Usage* (recommendation 2).
- claude-toolbox: a planner note on unknown headroom before a fan-out (recommendation 2).
- claude-toolbox: if a warning should also name an alternative (a comparable model on another
  instance or family), an issue of its own. #526, which records each role's model and effort,
  no longer defines model tiers and leaves choosing by usage out. A session would propose a
  switch at a break in the work and never make one unasked.

## Open

- **`usageScopes.others`** in the Claude event: what its keyed entries measure.
- **Whether `agy usage` reads a cache**, whose account it reports after a sign-in changes,
  and whether T3's Antigravity driver receives quota data at all.
- **Whether every Claude turn emits exactly one `rate_limit_event`.**
- **Whether a thread can switch its own model or instance** with `t3_thread_configure`. Only
  its read was used.
- **What sets the Claude event's `allowed_warning` status.** It appeared three times on
  the thread's second instance (5-hour 46% to 49%, 7-day 66%, `rateLimitType`
  `seven_day_overage_included`), where earlier events at similar figures read `allowed`.
- **Whether a Claude call with no model turn** can return a `rate_limit_event`, which would
  make the per-root check free.
