# Usage visibility for T3 threads: findings

**Date:** 2026-12-15, rewritten 2026-12-30 around a command T3 added in between
**Issue:** #572
**Where:** a Mac, as the macOS user the sessions run as, from a Claude Code thread under T3
0.1.18. The first round, on 2026-12-15, used Claude Code 2.1.347, codex-cli 0.177.4 and agy
1.5.31. "By its source" means read in [T3's public source](https://github.com/pingdotgg/t3code)
at tag v0.1.18, and not tested.
**Status:** findings and a recommendation for the owner. Nothing is built.

## Summary

**`t3 usage limits` answers the question.** It prints, for each provider instance, how much of
every usage window is used, when each window resets and when T3 last checked. It covers
Claude, Codex and Antigravity, and took a quarter of a second. T3 0.1.18 has it and 0.1.15
doesn't.

So a planner can check every account before a fan-out, and say what it found. Two limits:

- **The figures can be old.** The command reads T3's cache and never refreshes it. By its
  source, T3's regular checks run only while someone has T3 open in front of them and the
  host is unlocked, and they skip a healthy Codex. Claude's figures were also seen going 12
  minutes without a refresh while Antigravity's kept updating. A planner has to look at
  `checkedAt`: an old figure can still warn, but never shows room.
- **Switching stays the owner's choice.** A planner warns and suggests. It never moves work to
  another account, provider or model by itself.

## The command

```bash
t3 usage limits | jq '{readAt, notices, accounts: [.accounts[] | {
  instance: (.id | sub("^[^:]*:"; "")), checkedAt: .limits.checkedAt,
  windows: [.limits.windows[] | {id, label, usedPercent, resetsAt}]}]}'
```

Always go through a filter like this one: the full output has each account's email address.

- **`instance`** is the provider instance ID that `orchestrator_capabilities` lists and a
  launch names. All four instances enabled here came back, each under its own ID.
- **`checkedAt`** is when T3 last took a figure for that instance. `readAt` is only when the
  command ran.
- **`windows`** are the account's own:

  | Provider | Windows seen |
  | --- | --- |
  | Claude | `five_hour`, `seven_day`, and `seven_day_fable`, a weekly window for that model alone |
  | Codex | `primary`, a 7-day window |
  | Antigravity | `gemini-5h` and `gemini-weekly` for Gemini models, `3p-5h` and `3p-weekly` for the Claude and GPT models it serves |

- **`notices`** says which instances T3 couldn't read.

With no T3 server to ask, it prints an error and exits 1. The figures agreed with two other
sources read within five minutes: this thread's own `rate_limit_event` (47% and 44%, the
same) and `agy usage --json` (7% and 10%, the same once rounded down).

By its source, the command signs itself in to the local T3 server with a one-minute read-only
session, so no credential passes through the thread. T3 asks each provider through the
instance's own settings and environment, and drops an account's figures when it sees that the
sign-in changed. For Claude it uses the Agent SDK's usage request, which sends no prompt.

**It needs `t3` 0.1.18 or later** (`t3 --version`). An older one, seen on 0.1.15, prints its
general help instead, so the filter fails. That's no reading, not a sign of room.

## When a figure counts

A figure shows headroom only when all four hold. Otherwise headroom is **unknown**, and the
planner says so.

1. **The instance is listed.** By its source, one that's missing couldn't be read (see
   `notices`), has no subscription limits, or shares an account with a listed one: T3 shows a
   shared account once, under one instance's ID. The output doesn't tell the last two apart.
2. **`checkedAt` is recent**, within about 15 minutes. That's a judgment, not a promise from
   T3: any provider's figure can get older than that (below).
3. **The window hasn't reset since.** Once `resetsAt` passes, that window's figure says
   nothing. The others keep their age.
4. **It's the window the work will use:** the model's own, where there is one, as well as the
   account's.

A figure that's too old can still **warn**: use only goes up until the window resets, so one
that was at 85% an hour ago is at least that now, unless a banked reset was spent.

**To get new figures, the owner opens *Usage → Limits* in T3.** By its source, that rereads
every account, at most once in 5 minutes, and the page's refresh button does it at once. Then
the planner runs the command again. The command has no way to ask for that itself.

How each provider's figures move, by its source except where it says seen:

| Provider | On T3's timer (5 minutes by default) | From its own turns |
| --- | --- | --- |
| Antigravity | Reread each time. Seen: 01:25:24, 01:30:24, then 01:35:24. | No |
| Claude | Meant to be checked each time. Seen: both accounts still at 01:25 at 01:37, with nothing in `notices`. The cause wasn't found. | Not reliably |
| Codex | Only when its last check failed, so an idle account's figure gets old. | Yes |

- **The timer needs someone there.** It runs only while a T3 client is visible and in use, and
  stops while the host is locked. The *Performance* setting under *Background activity*
  checks every minute and accepts a client that's open but not in use. It still stops on a
  locked host.
- **Claude's turns** update T3 only when their `rate_limit_event` has a top-level
  `utilization`. None of the 6 in this thread's current log did. Seen: an event said 48%, and
  85 seconds later the command still said 47%, from a check made before the event.
- **A turn that fails on a usage limit** makes T3 reread that account.
- **A failed check** keeps the last figures and their old `checkedAt`, so an old `checkedAt`
  may be the only sign of one.
- **A live update to one window** moves `checkedAt` for all of them, so a single window can be
  older than it says.

Even a good figure ages fast. This thread once stopped at 48% of its 5-hour window, and three
hours later its next turn was refused at 100%, consistent with other work on the account.

## What a planner does with it

Before a fan-out, a planner runs the command once and reports each account it might launch on:
`<instance>: 5h 35%, 7d 63%, checked 2 minutes ago`, with the reset times. It warns when a
window it will use is at 80% or more, or would plausibly run out before the threads finish.
With a warning it can suggest fewer threads, a later start, a cheaper model, or another
instance that has room, since it can now see which do. The owner picks.

When headroom is unknown it says so, and before a large fan-out it asks the owner to open
*Usage → Limits*, or to go ahead without. Unattended, with nobody to ask, it keeps to what it
was cleared to launch and reports the figures as stale.

A thread checks its own account the same way. `t3_thread_configure` with no arguments returns
the instance it's on now, which can change during a thread's life.

## Sources this replaces

| Source | Why not |
| --- | --- |
| The status line cache (`<config root>/cache/statusline/latest.json`) | No T3 thread was seen writing it, and **its mtime doesn't show its figures' age**, in a terminal session either. It said 14% for the week while a live event on the same root said 63%, consistent with an idle terminal session rewriting the file for days with its last figures. |
| T3's provider logs (`~/.t3/userdata/logs/provider/`) | They hold whole transcripts, in an internal format. |
| Codex's session files (`~/.codex/sessions/`) | They hold other sessions' transcripts, and nothing read there ties one to an account. |
| `agy usage --json` | Works, and makes no model call, but covers one provider and gives no time. |
| A small `claude -p` call, for its `rate_limit_event` | Works on demand, but costs about $0.016 a call and reads whichever account the config root is signed in to. Only for when Claude's figures are stale, nobody can open T3, and the owner agreed to the cost beforehand. |

No thread opens a credential file, the keychain or T3's settings to learn about usage.

## What the issue observed

| Observation in #572 | Result |
| --- | --- |
| Terminal sessions read usage from the status line cache | Confirmed. |
| From a T3 thread, that file was 80 minutes old | Confirmed. It moved only when a terminal session on the same root rendered. A `claude -p` probe with its own status line command never ran it, consistent with SDK sessions skipping it. |
| It had `seven_day` and no `five_hour` | Confirmed. The account does have a 5-hour window, so this is consistent with stale figures: the last one recorded had passed its reset time. |
| The other two roots' files were days old | Confirmed by their dates. Their figures weren't read. |
| `orchestrator_capabilities` says nothing about limits | Confirmed, on 0.1.18 too. |
| Nothing known for Codex or Antigravity | Corrected: the command covers both. |

## Recommendation

1. **Use `t3 usage limits`.** Build nothing, and parse no logs.
2. **Tell planners about it** in ticket-workflow's planner guidance: the filtered command, the
   four conditions, and the warning above.
3. **File no request with T3.** One is open already
   ([discussion 44166](https://github.com/pingdotgg/t3code/discussions/44166)). A setting that
   showed limits to agents was merged on 2026-12-26 and reverted 20 minutes later
   ([66778](https://github.com/pingdotgg/t3code/pull/66778),
   [66815](https://github.com/pingdotgg/t3code/pull/66815)). What unattended work still lacks
   is a refresh from the command. By its source, the server already takes that request from
   the app, so it could be a comment there.

### Proposed follow-ups (not filed)

- claude-toolbox: the planner guidance in recommendation 2, naming an instance with room when
  it warns.
- The owner's private config: *Checking Your Own Usage* points at the status line cache. Point
  it at this command for T3 threads, and say what the cache's mtime doesn't show.

## Open

- **Why Claude's figures stopped refreshing** while Antigravity's went on (above). By its
  source, T3 checks each of them every 5 minutes. T3's own logs might say, but they can hold
  other threads' content, so they weren't opened.
- **How old figures get in a real unattended run.** The refresh conditions above come from
  the source. Reading `checkedAt` after a night with nobody at T3 would settle it.
- **Whether the command works from a Codex or Antigravity thread**, whose sandbox may block
  the local server or T3's own files. It was run only from Claude threads.
