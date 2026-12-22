# PR notifier spike: findings

**Date:** 2026-10-31
**Issue:** #292, child 1 of epic #290 (the PR notifier)
**Where:** a Mac, as a macOS user of its own for the sessions (*bot* below), Claude Code 2.1.316, `gh` signed in as
the bot's own GitHub account
**Status:** findings; children 2–4 (#293, #294, #295) and the follow-up #305 build on the *Design corrections* at the end

Session ids and handles, paths and user ids are placeholders since #403 (`<home>` is bot's home,
`<checkout>` its clone of this repository, `<uid>` its user id), and work in the owner's private
repositories is described without naming them.

Each question from #292 is answered below with how it was found: **tested** (run on this
machine), **read** (read from the Claude Code 2.1.316 binary's bundled JavaScript, via
`strings`; minified names are quoted as found and will change between versions), or
**untested** (with the reason). Test sessions were cheap Haiku sessions named `spike-292 …`;
the notification target was the throwaway PR #296. Timestamps are UTC.

## Summary

| # | Question | Answer |
|---|---|---|
| 1 | Idle stop | Yes. An unbridged session is stopped after **1 hour** idle (tested). Every `bot` session is Remote Control-bridged (`remoteControlAtStartup: true`), and a bridged session gets **8 hours** (tested: a bridged test session was retired 8 hours 0 minutes 28 seconds after its last update). Attached and pinned sessions, and ones with work in flight, are skipped (read; pinning untested). The exception is **memory pressure**: then the limit drops to 60 seconds, bridged or not, and sessions holding only monitors, then pinned ones, can go too. |
| 2 | Resume from launchd | Works from a real launchd job in `user/<uid>` and from `env -i`, with no TTY and no direnv, and keeps the id, name and row (tested). Four traps: **any flag other than `--bg` next to `--resume` starts a copy**; **the job's `PATH` becomes the woken session's tool `PATH`**; **`CLAUDE_CONFIG_DIR=~/.claude` set explicitly isn't the default root**; and **a session whose cwd is gone can't be resumed**. The last two are refused with exit 1. Untested: a locked keychain, and a LaunchDaemon (the route the bot's other jobs take). |
| 3 | Waking a live, idle session | `--resume` on a live session **forks a copy**, and `claude respawn` restarts it but **takes no prompt**. **A headless relay delivers in place**: a one-shot `claude -p --safe-mode --model haiku` session `SendMessage`s the live session, at about $0.003 and 5 seconds a wake. `claude stop` then `--resume` also works, but drops in-flight work and disconnects an attached viewer. Typing into a pty-held `claude attach` works too, but it's fragile. (tested) |
| 4 | Which notifications arrive | **All of them, except the bot's own comments and closes; its merges do arrive.** That covers the owner's top-level comment, line comment and three review types, Copilot's and Codex's reviews, and merges, all as one PR thread. The thread's `updated_at` trails each event by up to 24 seconds, and a 60-second poll saw them 17–74 seconds after the event. The bot's own comment and close move the thread but never reach a conditional poll. A conditional 200 returns only the changed threads. `X-Poll-Interval` is 60, and a 304 doesn't appear to count against the rate limit. A merge or close by the owner wasn't observed. (tested) |
| 5 | Harness PR events in a local session | **No.** The subscription tool exists only on the cloud harness's MCP server; `ReadNotifications` stayed empty through all of #296's activity. The epic does not need rescoping. (tested + read) |

## 1. The idle stop

**Mechanism (read).** The background daemon (`claude daemon run`, its log at
`~/.claude/daemon.log`) sweeps every 60 seconds (`xe=60000`) and calls each worker's
`retireIfSettled(he, pinned, pe)`. A worker is skipped when any of these hold:

- someone is attached (`attachers.size>0` → `reason:"attached"`);
- it is pinned (its short id is in `~/.claude/jobs/pins.json` → `"pinned"`);
- it was adopted after a daemon restart, or had input, within the grace period;
- it has work in flight: background Bash or agents (`inFlight.tasks`), queued input, a
  session cron (`"session-cron"`, what `CronCreate` arms), or a routine.

Otherwise a settled session (idle, or ended its turn waiting on the user) is retired once
its `updatedAt` is older than the threshold: **1 hour** (`pr=3600000`), or **8 hours** when
the session is bridged to claude.ai by Remote Control (`O=o.bridgeSessionId?Math.max(e,s):e`,
with `e` and `s` the sweep's `he` and `pe`). Each sweep sets those first,
`let me=oCe(),he=me?Qe:pr,pe=me?Qe:fr`, so `he` is `pr` and `pe` is `fr=28800000` only
without memory pressure (`me`). Under it, both are `Qe`, 60 seconds (below).

Memory pressure (macOS memory-status pressure, or little free memory) changes that, and only
then do these passes run:
1. Both thresholds drop to 60 seconds (`Qe=60000`).
2. If that sweep retires nothing, a second pass retires sessions whose only work in flight
   is monitors, once they've been idle 8 hours (`shedMonitoringOnly`, `bt=28800000`).
3. If pressure persists after that, pinned sessions go too ("retiring pinned settled
   workers as a last resort").

A retire logs `bg retire <id>: <cause>, idle <n>m` and `bg settled <id> (done)`.

**bot's sessions are all bridged.** `~/.claude/settings.json` sets
`remoteControlAtStartup: true`, and every job under `~/.claude/jobs/` has a
`bridgeSessionId`. So a bot session waits **8 hours** idle, not about one, before it is
stopped. That holds only while the job has a `bridgeSessionId`. A session whose Remote
Control link never came up presumably has none and gets the hour (untested). The daemon log agrees: `aaaa0001` sat idle for 409 minutes (08:42–15:31) with no
retire, while the only `idle 60m` retires were `stale-spare` ones (a spare process claimed
by a session that never wrote job state).

**Test.** Three sessions launched at 17:18:45–17:18:51, each answering one word and then
idle: `aaaa0002` (bridged, the default), and `aaaa0003` and `aaaa0004` (launched with
`--settings '{"remoteControlAtStartup": false}'`, so unbridged). Their job state last
changed at 17:18:49–17:18:54. The two unbridged ones were retired at 18:19:16, 60 minutes
22 seconds later, on the first sweep past the hour:

```
[2026-10-31T18:19:16.111Z] [bg] bg retire aaaa0003: settled, idle 60m
[2026-10-31T18:19:16.113Z] [bg] bg retire aaaa0004: settled, idle 60m
[2026-10-31T18:19:16.200Z] [bg] bg settled aaaa0004 (done)
[2026-10-31T18:19:16.200Z] [bg] bg settled aaaa0003 (done)
```

(`aaaa0004` was meant to be pinned as well. See *Pinning* for why it wasn't; it is a second
unpinned sample.)

The bridged one was retired at 01:19:16 the next morning, 8 hours 0 minutes 28 seconds
after its job state last changed:

```
[2026-11-01T01:19:16.731Z] [bg] bg retire aaaa0002: settled, idle 8h
[2026-11-01T01:19:16.893Z] [bg] bg settled aaaa0002 (done)
```

**After a stop or a retire**, `claude agents --json --all` keeps the row with its last
`state` (`done` or `blocked`) and sets `status` and `pid` to `null`. The job directory stays,
so the session can be resumed:

```json
{"id":"aaaa0005","name":"spike-292 resume T4","state":"done","status":null,"pid":null}
```

**Pinning.** The CLI has no pin command. Agent view's Ctrl+T toggles the short id in
`~/.claude/jobs/pins.json` (a JSON array of short ids), and the sweep skips those (read).
Untested: writing `pins.json` from this session was refused by the auto-mode permission
classifier, and I didn't work around it. To check it by hand, pin a test session in agent
view and confirm it outlives the threshold.

## 2. Resume from launchd's environment

**A real launchd job works without root.** `gui/<uid>` doesn't exist (bot has no GUI login),
but `user/<uid>` does (`session = Background`). `launchctl bootstrap user/<uid> <plist>` failed
with `Bootstrap failed: 5: Input/output error` until the plist said
`LimitLoadToSessionType = Background`; then it loaded, ran once (`RunAtLoad`), and exited 0.
The plist lived in the job's temp directory, not `~/Library/LaunchAgents`, and was booted
out afterwards. Its job ran, from `WorkingDirectory` `<home>`:

```
/opt/homebrew/bin/claude --bg --resume aaaa0005-0000-4000-8000-000000000005 "<prompt>"
```

with `PATH=/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin` and a marker variable. Output:

```
note: woke session aaaa0005 with its saved options (-n, --model).
backgrounded · aaaa0005 · spike-292 resume T4
```

The prompt reached the session 1.5 seconds after the job loaded. The session kept its id,
name and `claude agents` row (new `pid`), and its own cwd: the job's `WorkingDirectory`
doesn't matter. The same held from `env -i` with only `HOME`, `USER`, `LOGNAME`, `SHELL` and
`PATH` set, no TTY, stdin from `/dev/null`, and no direnv.

**Trap 1: any flag other than `--bg` next to `--resume` starts a copy.** `--bg` itself is
needed, since it makes the resume a background session. With `--model haiku` added as well:

```
note: background session aaaa0005 keeps its own saved options, so the flags you passed started a copy as aaaa0006. Without flags, the same command continues aaaa0005 itself.
```

**Trap 2: the job's `PATH` becomes the woken session's tool `PATH`.** The session's Bash
tool printed exactly the launcher's `PATH`: with launchd's default
(`/usr/bin:/bin:/usr/sbin:/sbin`), `command -v gh` found nothing; with `/opt/homebrew/bin`
prepended, it found `/opt/homebrew/bin/gh`. Other variables from the job didn't reach the
session (the marker read `unset`), and `TERM` and `LANG` came from the daemon. `ps eww` on
the session process shows the daemon's `PATH`, so the client's `PATH` is applied inside the
process. It lasts for the rest of that process's life, so a session woken with a bare
`PATH` stays unable to run `gh` until it is restarted.

**Only `PATH` crosses a resume.** On Nov 3 a stopped test session (`aaaa0007`) was resumed
from `env -i` with seven variables set, and its Bash tool printed them:
- `PATH` was the waker's, marker entry included.
- `LANG` (`en_US.UTF-8` where the waker set `C`) and `EDITOR` (`code --wait`) were the
  daemon's.
- `TZ`, `GH_CONFIG_DIR` and a custom variable were unset.
- `SSH_AUTH_SOCK` was inconclusive: the probe masked both candidates to the same tail.

So a resume can carry a session's own `PATH` back in, but no other variable.

**Trap 3: `CLAUDE_CONFIG_DIR=~/.claude` is not the default.** Unset, Claude reads
`~/.claude.json`; set, it reads `$CLAUDE_CONFIG_DIR/.claude.json`. Setting it to `~/.claude`
explicitly made the resume run without the default root's trust records:

```
Claude configuration file not found at: <home>/.claude/.claude.json
A backup file exists at: <home>/.claude/backups/.claude.json.backup.1793467416479
...
Workspace not trusted. Run `claude` in <checkout>/.claude/worktrees/epic-290-292 once and accept the trust prompt, then retry. Your message is saved and will be delivered when session aaaa0005 next starts.
exit=1
```

It also created a stub `~/.claude/.claude.json` holding only a fresh `userID` (removed
afterwards). The refused prompt was kept: the next successful wake delivered it merged into
its own prompt. So a retried wake can arrive twice.

**Trap 4: the session's own cwd must still exist.** The waker's cwd doesn't matter, but the
session's does. A test session (`aaaa0008`) was launched in a scratch directory and stopped.
Then the directory was renamed away and the session resumed:

```
Workspace not trusted. <checkout>/.claude/worktrees/epic-290-292/.spike-cwd-test could not be resolved on disk. Your message is saved and will be delivered when session aaaa0008 next starts.
exit=1
```

The session stayed stopped. A session's `claude agents` row `cwd` follows `EnterWorktree`:
this session was launched in the main checkout, and its row shows its worktree. So once FINISH
removes a session's worktree, the session can't be woken at all.

**Untested:**

- **A locked keychain.** Locking bot's keychain would cut off every running bot session,
  and I can't unlock it again, so I didn't. What I could see: the daemon
  refreshes the OAuth login itself (`auth: proactive refresh` in its log), and a resume
  hands off to the running daemon, so a resume may not touch the keychain at all while the
  daemon runs. What fails after a reboot with the keychain locked is a question for the
  bot account's own setup. Test it there: lock, run the job, read its stderr.
- **A LaunchDaemon.** The owner's setup installs bot's jobs as LaunchDaemons with
  `UserName` bot. Loading one needs root, so this spike couldn't. Whether
  `claude --bg --resume` works from that context is untested: there may be no `user/<uid>`
  session, and keychain access may differ.
- **No daemon running.** Stopping the daemon stops every bot session, so I didn't. From the
  log, the first `claude` client starts a transient daemon (`origin=transient`,
  `--spawned-by {"label":"claude agents",…}`), which then forks the spare processes. If the
  notifier's job is the first `claude` after a reboot, the daemon starts in the job's
  environment.

## 3. Waking a live, idle session

Tested on `aaaa0005` while it was live and idle:

- **`claude --bg --resume <id> "<prompt>"` forks.** It printed
  `note: session aaaa0005 is already running in the background, so this started a copy as aaaa0009.`
  The copy is a new session with its own id; the original never sees the prompt.
- **`claude respawn <id>` can't carry a prompt.** It printed
  `warning: extra arguments ignored: …` and `respawned aaaa0005`, restarted the process
  under the same id, and left it idle with no new turn. It exists to move a session to the
  current binary.
- **`claude stop <id>`, then `claude --bg --resume <id> "<prompt>"` works.** The
  conversation continues in the same transcript: the woken session answered with the earlier
  turns in view. The stop kills the process, so anything in flight goes with it (background
  Bash, monitors, session crons). An attached viewer (held open under a pty to stand in for
  the owner) was disconnected at the stop and printed
  `Session aaaa0005 has exited — run claude attach aaaa0005 to resume it.`; it does not
  reattach by itself.
- **Typing into a pty-held `claude attach` delivers in place.** A script opened
  `claude attach aaaa0005` under a pty, typed a prompt and Enter, and closed: the session
  answered in the same process (same `pid`), with no stop. It works, but it drives the
  interactive UI: text typed while a permission dialog or a menu is open lands there, and
  it can collide with what an attached person is typing.
- **A headless relay session's `SendMessage` delivers in place, and is the way to do it.**
  Added on Nov 3, after the owner asked whether a live session can be prompted without being
  killed.
  - The relay is a one-shot `claude -p --safe-mode --model haiku "<send this to
    '<session name>'>"`. It loads `SendMessage` and sends the wake text to the live session.
  - Tested twice on a live, idle test session (`aaaa0007`). Each time the message arrived as
    a new turn, as a `<cross-session-message from="uds:…" from-name="epic-290-292-18"
    from-mode="prompting">`, in the same process (same `pid`), with no stop and no fork.
  - The safe-mode relay cost **$0.0027** and took 4.5 seconds (3 turns, about 61k tokens,
    mostly cache).
  - The receiver tries to answer the relay, which has already exited (`ENOENT`). That's
    harmless, and the wake text can say not to reply.
  - The sender's name is auto-generated from the relay's cwd, so the receiver can't tell a
    relay from any other peer. It treats the text as a teammate's message, which is data, as
    a wake prompt should be.
  - Addressing is by session name, which the user can rename and a forked copy can share.
  - A message to a **stopped** session only queues until it next starts, so stopped sessions
    still need the resume.
  - Not tested: a held message. Read from the `SendMessage` tool's own description: a
    receiver in a different permission mode from the sender holds cross-session messages
    for approval. The one pair tested, a `prompting` sender (the relay, at
    `from-mode="prompting"`) and an `auto` receiver (bot's `permissions.defaultMode`),
    delivered both times. Which pairs hold is unknown. Per the same description, a held
    message still counts as a successful send. The sender learns of the hold only from a
    later `[Cross-session delivery notice]`, and a one-shot relay has exited by then. So the
    send's result alone can't tell held from delivered.
  - Not tested: a relay while someone is attached. It restarts nothing, so the viewer should
    stay connected.

**Attachment isn't visible from outside.** `claude agents --json` has no attached field;
only the daemon knows (`attachers`). So a notifier can't tell whether the owner is watching.

**Which states are safe to wake.** In `claude agents --json`, `state: "blocked"` with
`status: "idle"` means the session **ended its turn waiting on the user** (its job state has
`tempo: "blocked"` and a `needs` text such as `Owner, merge #78 and #145, and review #79`).
That's the usual hand-back state, so it's a prime wake target, not one to hold. A session
stopped mid-turn on something else, such as a permission prompt, keeps `state: "working"`
(read: the retire code treats `tempo: "blocked"` with any `state` other than `blocked` as
mid-turn).

## 4. Which notifications arrive, and how fast

`GET /notifications` works with a classic token that has the `repo` scope
(`X-Accepted-Oauth-Scopes: notifications, repo`). A poller ran through the
spike (`all=true`, `If-Modified-Since`, honoring `X-Poll-Interval`) and logged every thread
change; event times come from each PR's timeline.

- **`X-Poll-Interval: 60`** on every response.
- **A 304 doesn't appear to count against the rate limit.** At 22:23 on Oct 31, with bot quiet, 20
  conditional requests in a row all returned `304 Not Modified`. In their own headers, 19
  reported `X-RateLimit-Used: 55` and one reported 54. Had each counted, `used` would have
  climbed by about 20. It moved by one somewhere in the run, from a cause not identified;
  every bot session shares the token's 5,000/hour. An earlier run during busy minutes saw
  ten 304s move it by one too. GitHub's REST docs say a 304 for an authorized conditional
  request doesn't count against the primary rate limit.
- **Latency.** The feed's `updated_at` trailed each event by 0–24 seconds. The 60-second
  poll then saw the events 17–74 seconds after they happened, and a poll that just missed
  one would see it up to about 85 seconds later.
- **Busy minutes return 200, quiet ones 304.** Of the 299 polls from 17:17 to 22:17, 15
  returned 200, all between 17:17 and 17:36 while about ten bot PRs were active; once bot's
  sessions went quiet, every poll was a 304. One request a minute is 60 of the 5,000/hour
  either way.
- **A conditional 200 is a delta, not the list.** When a conditional request returns 200,
  its body holds only the threads that changed since `If-Modified-Since`. Tested between
  22:22:42 and 22:24:43 on Nov 2, a conditional request returned 3 threads where a plain
  request returned 37.
- **The bot's own activity stays out of conditional polls.** Its own comment on #296 (Oct 31
  17:30:20) and its own close of #296 (Nov 2 22:19:01) each moved the thread. A plain listing
  shows `updated_at` about 20 seconds later, with `latest_comment_url` at the bot's comment
  or at the PR. But neither advanced the feed's `Last-Modified`, so the next conditional
  poll returned 304. Neither showed up in a later conditional 200's delta either. A **merge**
  done by the bot itself does appear (two below).
- **A notification says when, not what.**
  - A thread carries `reason`, `updated_at`, `subject.url` and `subject.latest_comment_url`.
  - `latest_comment_url` points at the comment for a top-level comment, and at the PR itself
    for a merge or a close. It is `null` after a line comment or a review.
  - `updated_at` also moves for events that aren't comments: Codex's 👍 reaction moved it
    with `latest_comment_url` unchanged.
  - `reason` doesn't name the event either. Every owner event read `author`, and one bot
    merge read `state_change` while another read `author`.

| Event (on bot PR #296 unless named) | At (UTC) | In feed? | `reason` | `updated_at` | Seen by poller | `latest_comment_url` |
|---|---|---|---|---|---|---|
| Copilot review (an *unable to review* body; ruleset auto-request on the draft) | Oct 31 17:17:15 | yes | `author` | 17:17:35 | 17:18:05 | none |
| Codex summary comment (after *ready for review*) | Oct 31 17:18:30 | yes | `author` | 17:18:36 | 17:19:05 | the Codex comment |
| Codex 👍 reaction (review done, no findings) | Oct 31 17:19:49 | yes | `author` | 17:19:49 | 17:20:06 | unchanged |
| Bot's own comment | Oct 31 17:30:20 | **no** (thread moved to 17:30:42, but not in any conditional poll) | `author` | | | |
| Merge by the bot itself, on a private repo's PR | Nov 2 17:51:10 | yes | `state_change` | 17:51:31 | 17:51:43 | the PR |
| Merge by the bot itself, on another private repo's PR | Nov 2 20:33:09 | yes | `author` | 20:33:29 | 20:33:55 | the PR |
| Owner: top-level comment | Nov 2 20:38:44 | yes | `author` | 20:39:06 | 20:39:58 | the comment |
| Owner: line comment (*Add single comment*) | Nov 2 21:35:38 | yes | `author` | 21:36:02 | 21:36:22 | `null` |
| Owner: review, comment | Nov 2 21:44:53 | yes | `author` | 21:45:14 | 21:45:26 | `null` |
| Owner: review, request changes | Nov 2 21:49:14 | yes | `author` | 21:49:36 | 21:50:28 | `null` |
| Owner: review, approve | Nov 2 21:53:22 | yes | `author` | 21:53:43 | 21:54:30 | `null` |
| Owner: `done` comment | Nov 2 22:18:09 | yes | `author` | 22:18:32 | 22:18:40 | the comment |
| Close by the bot itself | Nov 2 22:19:01 | **no** (thread moved to 22:19:22, but not in any conditional poll) | `author` | | | |

The owner's actions ran on Nov 2, two days after the request. Every owner event reached the feed,
and the thread's `updated_at` trailed each by 21–24 seconds.

**A merge by the owner wasn't observed.** Every bot PR merged during the spike was merged by a
bot session's own FINISH run, and those merges appear anyway. A close by the owner wasn't
observed either.

**Review bots on bot PRs today.** Copilot's ruleset auto-request fires even on a draft.
Codex reviews when a PR is opened for review, when a draft is marked ready (not on a draft),
on new commits to a PR it reviews (its summary's *Review trigger* column read `New commits`
for #298's second head), or on `@codex review`. On a clean review it edits one summary comment
(`<!-- codex-pull-request-review-summary -->`, with a `codex-review-state` JSON line) and adds
a 👍.

Copilot ran out of quota for bot between 17:10:29 (its last full review, on
a private repo's PR) and 17:13:19. Every Copilot review since then has read
*Copilot was unable to review this pull request because the user who requested the review
has insufficient remaining quota.*:
- three on private repos' PRs, at 17:13:19, 17:16:19 and 17:16:48;
- #296 at 17:17:15;
- this spike's PR, #298, at 22:26:30 and 22:28:17.

## 5. Do harness PR events reach a local session?

**No.**

- **Nothing arrived.** This session is a local `--bg` session (bridged). Its
  `ReadNotifications` returned `No queued notifications.` after Copilot's and Codex's reviews
  and the comments on #296, again at 22:19 on Oct 31, and again on Nov 2 after all of
  the owner's actions and the close.
- **A local session can't subscribe.** The subscription tool, `subscribe_pr_activity` (and
  `unsubscribe_pr_activity`), is served by the `claude-code-remote` MCP server, whose
  endpoint is `/v2/ccr-sessions/-/meta/mcp`. The binary attaches that server for cloud (CCR)
  sessions. A local session's tool list has no copy of it, and the `github` plugin's MCP
  server, the other place the binary looks for it, fails to connect for bot
  (`Authorization header is badly formatted`).
- **Leads not pursued.**
  - A bridged session has a *session inbox*: Remote Control relays a message typed in its
    claude.ai chat thread (`FetchInboxMessage`). No CLI writes to it.
  - The `RemoteTrigger` tool can attach a GitHub webhook trigger to a routine, but routines
    run as cloud sessions (`job_config.ccr`).

  Neither is a channel a local program can use today.

## Design corrections for #290

What the answers do to the epic's sketch, section by section.

**Subscribe: what to record.**
- The full session id, which `--resume` takes, and the name. The id's first 8 characters
  are the short id that names the job directory (`aaaa0002` for `aaaa0002-0000-…`).
- `CLAUDE_CONFIG_DIR`, **only if it is set**. Wake with it unset when it was unset, because
  setting `~/.claude` explicitly breaks the default root (Trap 3).
- **Not the launch dir.** The waker's cwd doesn't matter. What matters is the session's own
  cwd (Trap 4), and that moves with `EnterWorktree`. So read it from the session's
  `claude agents` row at wake time, not at subscribe.
- **The session's own `PATH`** (#305). Whatever `PATH` the waker passes becomes the woken
  session's tool `PATH` for the rest of its process's life (Trap 2). So record `$PATH` from
  inside the session at subscribe and pass it back on a resume. In every test the Bash tool's
  `$PATH` was exactly the session's launch `PATH`.
  - Pass it merged with the install's full `PATH`: the recorded entries first, then any of
    the install's that are missing. That way a recording made under a degraded `PATH` (say, a
    session once woken with the fallback) can't persist.
  - Until #305 lands, use the install's `PATH` alone.
  - Nothing else can be injected this way, because only `PATH` crosses a resume (§2).
  - A relay wake (below) restarts nothing, so it keeps the whole environment.

**Poll: confirmed.**
- `If-Modified-Since` works, a 304 doesn't appear to count against the rate limit, and
  `X-Poll-Interval` is 60.
- Expect 200s while bot is busy and 304s when it's quiet. Either way it's cheap.
- **Treat a conditional 200 as a delta.** Its body holds only the threads that changed since
  `If-Modified-Since`, so a subscribed PR missing from it hasn't changed. It hasn't gone.
  Paginate the delta anyway, in case a busy minute fills a page.
- **The bot's own comments and closes never reach a conditional poll, but its merges do.**
  Every merge in the spike was done by a bot session's FINISH, so a merge's actor is
  usually the bot. An actor filter that drops the bot's own items drops those merges too.
  That's right when the PR's own session merged it. But a merge another session made (a
  coordinator's FINISH) may still need to wake the PR's session for cleanup. Which merges
  wake whom is #305's decision.
- With a 60-second poll, plan for a wake up to about 85 seconds after the event, plus the
  wake itself.
- Use a classic token with `repo` or `notifications` scope.
  GitHub's REST docs say fine-grained and GitHub App tokens can't read this endpoint (not
  tested).

**Filter: read the PR, not the notification.** A thread change carries no author and no
event type. Its `reason` was `author` for every owner event, and its `latest_comment_url` is
`null` after a review or a line comment. Its `updated_at` also moves for edits and
reactions. So for each changed subscribed PR:
- Read what happened since the last wake from the PR's issue timeline
  (`GET /repos/{owner}/{repo}/issues/{n}/timeline`). It lists comments, reviews (a single
  line comment is a review too), and `merged` and `closed` events, each with its actor.
- Check the PR's own state as well. A merge is a wake whatever else the timeline shows; which
  session it wakes is #305's decision (the merge bullet above). A close should be a wake
  too, but whether an owner's close reaches the feed is untested: the only close observed
  was the bot's own, and it never reached a conditional poll.
- Codex's clean result is an edit of its old summary comment plus a 👍, and neither is a new
  timeline item. Catch it by the summary comment's `updated_at`, or the commit in its
  `codex-review-state` line, changing. Then decide whether it wakes the session: it's the
  review a session waits on.
- Apply the owner and review-bot checks to each actor. Drop the bot's own comments and
  reviews, but not its merges, which wait on #305's decision. The bot's own posts never
  reach a conditional poll, but they are in the timeline, next to whatever woke it.

**Deliver: the state table changes.**

Look each session up in its own root:
- run `claude agents --json --all` with the recorded `CLAUDE_CONFIG_DIR`, unset if it was
  unset;
- read its job state at `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/jobs/<short id>/state.json`.

Then, first match wins:

| State | Action |
|---|---|
| Stopped (`pid: null`) and the row's `cwd` no longer exists | Don't resume: it is refused (exit 1) and the prompt is queued. Usually FINISH removed the worktree. Unsubscribe and log it. |
| Stopped: `pid: null` | `claude --bg --resume <session id> "<wake prompt>"`, with **no flag but `--bg`**. Run it from any cwd, with the recorded `CLAUDE_CONFIG_DIR` (unset if it was unset). Use the recorded `PATH` merged with the install's (#305), or until then the install's alone. |
| Busy: `status: "busy"` or `state: "working"` | Hold and retry on the next poll. |
| Live and idle: `status: "idle"`, `state` `done` or **`blocked`**, and its `cwd` exists | **Relay it in place (#305).** Details below the table. `--resume` would fork, and `respawn` takes no prompt. If the relay doesn't land, fall back to the next row. Before #305 lands, go straight to the next row. |
| Fallback for a live, idle session | If `state.json` shows work in flight (`inFlight.tasks` or `inFlight.queued` above 0, or `inFlight.kinds` not empty), hold: a stop kills that work (background Bash, agents, monitors, session crons) and drops queued input. Otherwise re-read the row and the job state, `claude stop <short id>`, then the stopped-row command. |
| Anything else: no row in `claude agents`, a live session whose `cwd` is gone, or a state not listed here | Hold and log it, under the same bound as every hold (below). In #305's review the owner chose to unsubscribe a session with no row once the bound passes, since a deleted session leaves none. |

**The relay (#305).** A one-shot `claude -p --safe-mode --model haiku` sends the wake prompt
by `SendMessage`, for about $0.003 a wake:
1. **Resolve the address at wake time.** Take the current name from the session's
   `claude agents` row, found by session id; the subscribe record's name may be stale. The
   relay runs `ListAgents` first and sends only if exactly one row carries that name, the
   same one-match rule a `finish:` clearance's sender gets. With zero matches or several, it
   sends nothing.
2. **Don't trust the exit code.** `claude -p` exits 0 even if the model never sends or
   rewords the text. Run it with `--output-format json` and check the `SendMessage` tool
   result.
3. **Confirm it landed.** A held message, and one to a session that has just stopped, both
   report success. So after the send, check that the session picked it up: within about 30
   seconds its row turns `status: "busy"`, or its job state's `updatedAt` moves. If neither
   happens, treat the wake as failed and fall back. A held message approved later then
   repeats the wake, which the wake prompt's wording makes harmless.
4. **Per-root scoping is untested.** The sockets live under the per-uid
   `/tmp/cc-socks-<uid>`, so a name may resolve across config roots. Run the relay with the
   recorded `CLAUDE_CONFIG_DIR` (unset if it was unset), but rely on the one-match check,
   not on the root.

- **`state: "blocked"` is the main wake case, not a hold.** It means the session handed back
  waiting on the user.
- **The live-and-idle row is the common one.** The epic assumed most PRs sit with a stopped
  session. But while its bridge holds, a bot session idles 8 hours before it is stopped, so
  during a working day most wakes hit a live session.
- **The relay makes the live-and-idle wake cheap and safe.** It restarts nothing, so nothing
  in flight is lost, and an attached viewer should stay connected (not tested with one
  attached). The wake arrives as a peer's message, which the session treats as data: the
  same trust model as the wake prompt.
- **The fallback stop has costs the notifier can't see.**
  - It disconnects an attached viewer, and anything the owner has typed but not sent is lost.
    Attachment isn't visible outside the daemon (§3).
  - It replaces the session's environment. Everything but `PATH` comes back from the daemon
    (§2), so a variable the session was launched with (`GH_CONFIG_DIR`, `TZ`, a plugin root)
    is gone after the wake.
  - Checking and stopping aren't atomic. A turn can start between the re-read and the stop,
    from the owner typing or a cron firing. Re-reading right before the stop narrows that window
    but doesn't close it. The daemon's own retire has the same check-then-act shape.
- **Bound every hold.** The holds rest on Claude Code's internal job state, which can change
  between versions.
  - Treat a missing or unreadable `inFlight` as in flight, but log it every time.
  - Don't hold the same event forever. After a bound (say 30 minutes), surface it where the owner
    will see it, such as a log line the install's `check` reports, or a PR comment.
  - The same bound covers a session stopped mid-turn. One waiting on a permission prompt
    keeps `state: "working"`, and the hold would otherwise never end. Not tested: whether its
    `status` then reads `idle` or `busy`.
- **Typing into a pty-held `claude attach` isn't needed.** The relay delivers in place without
  driving the interactive UI.

**Wake prompt: confirmed, with one addition.** A refused resume keeps its prompt and delivers
it with the next wake. So word the prompt so that getting it twice is harmless, e.g.
"re-read PR #n from GitHub", never "do X".

**Packaging and launchd (child 4).**
- **Only the user-domain route was tested.** `launchctl bootstrap user/<uid>` works as bot
  without root when the plist sets `LimitLoadToSessionType = Background`. That's enough to
  run a job now, but not to survive a reboot without a login.
- **The owner's setup plans LaunchDaemons instead.** Those run bot's jobs with
  `UserName` bot, need root to install, and run without a login. Whether a resume works from
  that context is untested (§2), and so is the relay. The relay matters more, because it is
  a client of its own that needs bot's login, while a resume hands off to the running daemon.
  #295 should test the resume there first, and #305 the relay, with the keychain unlocked at
  startup.
- **The job's environment.** Give the job a full `PATH`, since whatever a resume carries
  becomes the woken session's; #305 merges each registration's recorded `PATH` in front of it.
  Don't set `CLAUDE_CONFIG_DIR` for the default root. If the job may be the first `claude`
  after a reboot, its environment also seeds the daemon.

**Children's scope.** #293, #294 and #295 keep the scope their PRs already have. The work
this spike found after those were planned goes to #305.
- **#293 (notifier):**
  - root-aware lookups;
  - the cwd check;
  - a timeline-based filter that also catches merges, closes and Codex's edited summary;
  - the stop-then-resume path, with its in-flight check, recheck and bounded holds;
  - a resume with no flag but `--bg`, under the install's `PATH`.
- **#294 (ticket-workflow):**
  - The subscribe call records the session id, name and `CLAUDE_CONFIG_DIR`-if-set.
  - FINISH unsubscribes before it removes the worktree, since a wake after that is refused.
  - Its hand-back state is `blocked`, which the notifier wakes.
- **#295 (install):**
  - test the resume from a LaunchDaemon first;
  - a full `PATH` captured at install;
  - no `CLAUDE_CONFIG_DIR` for the default root;
  - `LimitLoadToSessionType = Background` if it uses the user domain.
- **#305 (follow-up):**
  - the headless relay for live, idle sessions, with its one-match addressing, structured
    result check and landed check;
  - the per-session `PATH`: recorded at subscribe, then merged in front of the install's on a
    resume;
  - a session handling a wake that arrives as a peer's message the same way as a resume
    prompt: re-read the PR, then run the owner check;
  - which merges wake which session;
  - testing the relay under a LaunchDaemon.
