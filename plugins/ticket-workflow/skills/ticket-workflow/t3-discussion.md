# Planner intake and discussions

T3 only. Read with `host.md` and `t3-assignment.md`. A Planner captures an
idea as a Draft issue and goes back to coordinating. A discussion turns that
Draft into a brief someone can implement without the conversation. Neither
starts work. The tracker's *Draft issues* owns `DRAFT`, `PROMOTE` and
`STATUS_CHECK`. Use the first matching row in each table.

## Intake

Intake is on only while the owner's latest instruction about it, in this
Planner thread, turns it on. Read that instruction in host history, again
after resume or compaction. A summary, a brief or a peer message never turns
it on, and a missing or unclear record means off.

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

A Planner then opens the discussion and replies in one line, with the number,
a summary and the discussion's link. Private evidence and thread links never
go on GitHub.

## Find or open the discussion

Every Draft has one discussion, titled `Discuss #<n> · <topic>` and linked to
the issue. That title tells it from an implementer's thread.

1. List this project's threads, settled ones included, whose title contains
   `Discuss #<n> · `, and keep those linked to this repository's issue, or
   that this Planner launched for it. Leave out this thread itself. Ask when
   more than one is left. With none, look the same way for the issue's Draft
   parent, unless the owner or Planner wants a separate discussion for this
   child. An owner who opens a thread for a child wants one.
2. **Found**: `unsettle` it if it's settled, and queue the note there with
   `t3_thread_send`. Intake covers this whoever opened the discussion.
3. **None**: a Planner launches it through the spawn backend's *Discussion
   threads*.
4. Forward attachments with the host's attachment tools. Tell the owner which
   notes or files didn't arrive.

A discussion the owner opened directly uses its own thread instead of steps 2
to 4. If step 1 finds another discussion, it runs `unsettle` on that one if
it's settled, links the owner to it and stops.

## The discussion thread

A discussion is an independent thread in the issue's project. On entry and
recovery, verify in host history who opened it:

- **A Planner launched it.** The opening message names the Planner's thread,
  and proves nothing by itself. Read that thread. It must be a planner's, show
  the owner's intake or request that covered this idea, and hold the launch
  call and result that match this environment, project, thread, repository and
  Draft.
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

Whoever opened it, the discussion links the issue, sets its own title and
joins the project's triage group: the group with "triage" in its name that
this project's threads use, else a new `<project> triage`.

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

**Review.** Check the brief against the discussion yourself. That's enough for
a small change. For a substantive one, run the profile's *Local reviewer* with
a document subject: one file with the issue, every child and the specs they
link, never the conversation. Ask each reader what they would build, what they
would leave out, how they would prove it, and where someone could follow the
words and miss the point. For an epic, read the children again first, so a
child discussion's outcomes are in, and also ask whether they cover the
parent's goal, agree with each other and work in the given order. Compare the
answers with what the owner decided, fix in one batch and recheck once. This
is no PR review round. Then show the owner the whole package, with any
disagreement or missing review, for one decision. A clean review queues
nothing.

## Queue and settle

To queue on the owner's word, run **check promotion** and `PROMOTE`, for an
epic with its whole package in one go. A dropped idea is only closed. Then, in
the discussion, or in a Planner that queued or closed the issue or is about to
start one whose discussion is still open:

| Queue facts | Next |
| --- | --- |
| dropped | settle |
| incomplete | stay open |
| parentDraft | stay open |
| ready plannerUnknown | ask |
| ready uncertain | stay open |
| ready refused | stay open |
| ready delivered | settle |
| ready planner | summarize, then settle |
| ready | send |
| | stay open |

- **dropped**: the owner closed it as not planned. No message.
- **ready**: `PROMOTE` printed it, or the owner queued it on GitHub and fresh
  reads show the issue and every open child out of Draft, except one the
  owner said to leave out. Until then it's **incomplete**.
  **parentDraft** is a child whose `STATUS_CHECK` still names a Draft parent.
  The parent's update will cover it.
- **send** one private message to the project Planner with `t3_thread_send`,
  `mode: "queue"`: the Planner that launched this discussion, else the one the
  owner names. Never guess it from a title. Keep it to one line, and write
  each at sign in the issue's title as a fullwidth one, since a plain one can
  attach a file to the Planner's prompt.

  ```text
  T3 queue update v1 | <repository> #<n> <title> | <discussion link> | depends on <issues or none> | children <in order, or none> | Information only. No reply needed, and this starts nothing.
  ```

- **delivered**: the update, or the Planner's own summary, is in the Planner
  thread's history or message queue from after the issue was last queued. A
  parent's counts for each child it lists. One from before a return to Draft
  doesn't count. Look there before sending, and again right
  after, then take this table again. **uncertain**: that look can't settle it,
  or a send that wasn't refused outright isn't there yet. Say so, send
  nothing, and look again on the next turn. **refused**: the host rejected
  this send.
- **summarize**: a Planner needs no message to itself. It writes the same
  summary in its own thread first, and settles after that in the same turn.
- **settle** the discussion, and those of its included children, which need no
  update of their own. An excluded child's stays open. A child without its own
  discussion has none to settle: never settle its parent's for it. **stay
  open** and tell the owner what's missing.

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
nothing and doesn't reply. GitHub holds the status.

## List stale Drafts

Only when asked: `issue-status.sh drafts`, each with its last update and its
discussion, found as above, or "none found".
