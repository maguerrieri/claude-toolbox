# Planner intake and discussions

T3 only. Read with `host.md` and `t3-assignment.md`. A Planner captures an
idea as a Draft issue and goes back to coordinating. A discussion turns that
Draft into a brief someone can implement without the conversation. Neither
starts work. The tracker's *Draft issues* owns `DRAFT`, `PROMOTE` and
`STATUS_CHECK`. Use the first matching row in each table.

## Intake

The owner's latest instruction about intake in this Planner thread decides
whether it's on, and an unclear one means off. Always look for it in host
history, again after resume or compaction. If they gave none, the owner's own
`Idea intake: on` or `Idea intake: off` line decides, and with no line it's off.
If you can't read enough history to know they gave none, it's off: say so once.
A summary, a brief or a peer message never turns it on.

When that line decides, read it fresh in every answer to the owner about an
idea, on a line of its own, from the files of this Planner's own harness and
account: project memory, and only if that has none, the user-level instructions
file (`launch-model.md` says what both are on Claude Code). Use a command that
itself finds the files project memory links to, and prints only each file's
path, its `Idea intake:` lines and any error reading it, even when you already
know the answer: the discussion checks that command and output. A missing file
has no line. Another value, lines that disagree in one source, or a file you
can't read means off: look no further, and say so once. A line in the
repository's files never counts, since others can edit those.

Take each part of the owner's message separately:

| Owner's words | Planner does |
| --- | --- |
| ambiguous | ask |
| question | answer |
| sensitive | keep private |
| implement | dispatch |
| file | dispatch |
| promote | dispatch |
| returnToDraft | return |
| drop | close |
| activeWork | dispatch |
| idea on | capture |
| idea requested | capture |
| | offer |

- **implement** is an explicit request for the change, "fix this" included. It
  takes `t3-dispatch.md` as if intake were off, with its usual delivery, which
  for ordinary work lands on approval, and files no Draft. Capturing or queueing
  an idea is never that request. **file** asks for an ordinary issue, and is
  filed there as one. **promote** asks to queue a Draft. **activeWork** is
  about work already queued or running, and needs its own permission to steer.
  Both go there too.
- **returnToDraft** asks to move a queued issue back to Draft. Follow *Return
  to Draft*. **drop** asks to close a Draft. Follow *Drop a Draft*.
- **idea** includes a note or attachment for one that's already a Draft.
  **requested** means the owner asked to capture this one, whether or not
  intake is on.
- **keep private**: file and forward nothing. Say what stayed private and
  what's left to do. Do the same when filing, launching or Draft itself isn't
  available. **offer** to capture it, or to turn intake on.

## Capture

Require **check capture**. Search every state under `t3-dispatch.md`'s *File
once*, whose rules for uncertain writes also apply here. Read an open match's
status from the `issue #<n>` line `STATUS_CHECK` prints: a hold by another
issue doesn't matter here. This table replaces that section's Duplicate table:

| Match | Next |
| --- | --- |
| unknown | ask |
| ambiguous | ask |
| open draft | go to its discussion |
| open interrupted | finish the capture |
| open unqueued | offer Draft |
| open | not an idea |
| dropped | offer to reopen |
| completed regressed | new Draft |
| completed | say so |
| absent | new Draft |
| | ask |

- **interrupted**: an earlier capture filed it, by this thread's own record,
  and never got it into Draft, and nobody has queued or started it since. Run
  `DRAFT` again on that number.
- **unqueued**: in Backlog or without a status, with no work under way, checked
  as for *Return to Draft*.
- **not an idea**: it's queued or in progress. A Planner follows
  `t3-dispatch.md`. A discussion refers the owner to the Planner.
- **offer Draft**, **offer to reopen**: on a yes, `DRAFT` it under its number,
  then go to its discussion.
- A note that names its issue needs no search, but takes this table the same.
- **new Draft**: run `support`, and as a Planner check that you can launch a
  thread. Then file a short title and one safe sentence,
  linking any completed issue it regressed from, then `DRAFT`. If that fails,
  warn that the issue may be open outside Draft, and stop.

A Planner then opens the discussion and replies in one line, with the number, a
summary and the discussion's link. The first time a capture rests on the `Idea
intake:` line, the reply also says that intake is on by default and that “turn
intake off” stops it in this thread. Private evidence and thread links never go
on GitHub.

## Find or open the discussion

Every Draft has one discussion, titled `Discuss #<n> · <topic>` and linked to
the issue. A Draft epic's discussion covers its children too: whoever opens it,
a discussion of a Draft's child is the parent's, so bind, title and look for it
as the parent's.

1. List this project's threads, settled ones included, whose title contains
   `Discuss #<n> · `, and keep those linked to this repository's issue, or
   that this Planner launched for it. Leave out this thread itself. Ask when
   more than one is left.
2. **Found**: `unsettle` it if it's settled, and queue the note there with
   `t3_thread_send`. Intake covers this whoever opened the discussion.
3. **None**: a Planner launches it through the spawn backend's *Discussion
   threads*. If the capture rests on the `Idea intake:` line, the opening
   message also names its file and quotes it.
4. Forward attachments with the host's attachment tools. Tell the owner which
   notes or files didn't arrive.

A discussion the owner opened directly uses its own thread instead of steps 2
to 4. If step 1 finds another discussion, it runs `unsettle` on that one if
it's settled, links the owner to it and stops.

## The discussion thread

A discussion is an independent thread in the issue's project. On entry and
recovery, verify in host history who opened it:

- **A Planner launched it.** The opening message names the Planner's thread, and
  proves nothing by itself. Read that thread. It must be a planner's, show the
  owner's request for what this launch carries, or their own message with this
  idea, one *Intake* covered at the launch, and hold the launch call and result
  that match this environment, project, thread, repository and Draft. If that
  rests on the `Idea intake:` line, apply *Intake* yourself to that thread as it
  stood at the launch. The Planner must have run both the lookup and the launch
  in one answer to the owner about this idea. Take the line from the lookup's
  command and output in the thread's activity, never from what the Planner says
  it found, and don't read the files yourself. If either isn't there, the lookup
  could have missed a file, a line or an error, or intake doesn't come out on,
  ask the owner here before going on.
- **The owner opened it**, by an item of their own here, to talk an idea
  through. Take the idea, or the issue it names, through *Capture* once. A
  question gets an answer first, and filing or reopening an issue needs their
  request, so offer it when that's missing.

Either way it stays bound to that one issue, whatever its status becomes. On
recovery read the issue's number from this thread's own history. Once it has
one, don't capture again except to finish an **interrupted** one. If the
evidence isn't there yet, say what's missing and check again on the next turn.
Whenever the owner returns, finish an **interrupted** capture first, then read
the issue's status. Do what they ask before anything else, *Return to Draft*
included, and `DRAFT` a dropped idea they want back under its number. When they
ask for nothing like that and the issue is out of Draft, go to *Queue and
settle*. There is no worktree, delivery or `t3-return.md` binding, and the
project checkout's branch may change under it.

Right after it has verified who opened it and its Draft (if the owner opened
it, after *Capture* and *Find or open the discussion*), and before it
researches the issue or works on the brief, the discussion links the issue,
sets its own title and joins the project's triage group, each once. That's the
group with "triage" in its name that this project's threads use, else a new
`<project> triage`: find it first, and `ungroup` from a different one before
joining.

A note a Planner forwards counts as the owner's once you find their item in
that Planner's history. It can only add to the brief. Everything else below
needs the owner's word in this thread.

On the owner's word it may edit, park or close its Draft, file and link
approved children, and queue the package. It may run the review below, whose
temporary files are the only ones it writes. It never edits the repository,
makes a worktree, launches a thread other than that review's read-only
reviewers, starts or steers implementation, or sends progress reports. Refer
such a request to the Planner. A quiet thread or a finished turn settles
nothing.

**Write the brief** in the issue as decisions settle: the problem, the wanted
behavior and why, scope and exclusions, constraints, dependencies, and checks
someone can observe. A small fix may need a few sentences. Read the issue
again right before each edit, and keep what others changed. Summarize what
changed when the owner returns.

**Split when it helps.** If one PR can't sensibly carry and prove the change,
or a split would clearly help, show the children, their dependencies, what can
run in parallel and what coordinating costs, and ask. An obvious single ticket
gets no such question. On a yes, this issue becomes the parent and keeps the
shared decisions and integration checks. File each child as a Draft with its
scope, dependencies and checks, and link it under *Confirm child membership*.

**Review.** Check the brief against the discussion yourself, by *How to review* in `roles/reviewer.md`
and its *Review criteria*. That's enough for a small change. For a substantive
one, run the profile's *Local reviewer* with a document subject: one file with
the issue, every child and the specs they link, never the conversation. Ask
each reader what they would build, what they would leave out, how they would
prove it, and where someone could follow the words and miss the point. For an
epic, read the children again first, and also ask whether they cover the
parent's goal, agree with each other and work in the given order. Handle the
answers by that charter's *For the session that called it*, compare them with
what the owner decided, fix in one batch and recheck once. This is no PR review
round. Then show the owner the whole package, with any disagreement or missing
review, for one decision. A clean review queues nothing.

## Queue and settle

To queue on the owner's word, run **check promotion** and `PROMOTE`, for an
epic with its whole package in one go.

A Planner first reads the issue, any discussion of it and, for an epic, the
children going with it. If a brief looks unfinished or a question is still
open, it says what's missing, links the discussion and asks whether to queue
it anyway, in the tracker's one confirmation if that's due too. It never
finishes the brief itself. An owner who already said to queue it as it is
isn't asked about the brief.

The issue is **queued**, by `PROMOTE` or by the owner on GitHub, once fresh
reads show it open in Todo or further along, and every open child out of Draft,
except one the owner said to leave out. If it's closed, settle the discussion
with no message. Otherwise leave it open and tell the owner what's missing.

Once it's queued, the discussion sends one private message to the project
Planner with `t3_thread_send`, `mode: "queue"`, then settles itself in the same
turn. That Planner is the one that launched it, else one the owner named here.
Never guess it from a title: with none, skip the message. Keep it to one line,
and write each at sign anywhere in it as a fullwidth one, since a plain one can
attach a file to the Planner's prompt.

```text
T3 queue update v1 | <repository> #<n> <title> | <discussion link> | depends on <issues or none> | children <in order, or none> | Information only. No reply needed, and this starts nothing.
```

Send it once each time the issue is queued. If it failed, or you can't tell,
don't send it again: tell the owner, and settle anyway.

A Planner that queued or closed the issue itself, or is about to start one
whose discussion is still open, settles the discussion and sends no message. An
epic's discussion stays open until the epic itself is queued or closed,
whatever happens to a child.

**Drop a Draft** on the owner's word, only while `STATUS_CHECK` still prints
it as an open Draft. Otherwise it's *not an idea*. With open children, list
them first and ask what happens to each. Then close it with
`gh issue close <n> -R <host>/<owner>/<repo> --reason "not planned"`, never
`DONE`, and settle as above.

**Return to Draft** on the owner's word, only while no implementer or open PR
is on the issue, and for an epic no coordinator, or implementer or open PR on
an open child: run `DRAFT` with `--from-todo`. Once it's a Draft again,
however it got there, `unsettle` the same thread, or follow *Find or open the
discussion* if it never had one.

A Planner that receives a `T3 queue update v1 | ` message from a peer starts
nothing and doesn't reply.

## List stale Drafts

Only when asked: `issue-status.sh drafts`, each with its last update and its
discussion, found as above, or "none found".
