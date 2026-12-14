# Landing grants for planner-launched T3 implementers (#528)

## Problem

On T3 a planner-launched implementer can only deliver for review.
`t3-assignment.md` says a planner launch can never qualify for landing, the
spawn backend's *Independent threads* table stops any launch that stays
through merge, and `phases/t3-start.md` stops `plannerLaunched landing`. So
when the owner approves the current head of such a thread's PR, nobody acts:
#523 sat approved, green and mergeable while its implementer had already
released its watch, and the planner had to relay a merge request that the
installed rules tell an implementer to refuse.

The owner's model (2026-12-13): implementers handle their own PRs through
merge, and the merge decision stays the owner's. A local Claude Code
implementer already works that way (FINISH's *The owner's approval*). This
change gives a planner-launched T3 implementer the same route, but only when
the owner grants it.

## Decisions

1. **How the owner grants it.** In words, for one issue thread, in either of
   two places:
   - **At launch, in the planner thread.** The owner's own message (a
     host-attributed user item, not the planner's text) asks for the thread
     to land its PR on their approval. The planner quotes those words
     verbatim in the launch message and records the message's position. The
     issue thread finds that item in the planner's history and checks that
     it is the owner's, that it came before the launch, and that it names
     this issue's work.
   - **Later, in the issue thread itself.** The owner tells the issue thread
     directly. This upgrades an already-launched review-only thread (#4
     below).

   A standing setting (for example a `T3 landing:` line read like `Merge:`
   from the default branch) is deferred to a follow-up. It needs its own
   trust rules, and one form is enough to test the route first.

2. **Default or opt-in.** Opt-in, as implemented here. My recommendation for
   the owner, in the PR: keep it opt-in per launch for now, and make it the
   default later through the standing setting in #1 once the supervised
   live test has passed. A default that the planner applies is exactly the
   planner-added grant this design refuses. A default that comes from a
   setting only the owner can change would fit the owner's model without
   that risk.

3. **How the issue thread verifies the grant.** A new *Grant facts* table in
   `t3-assignment.md`, first match:

   | Grant facts | Result |
   | --- | --- |
   | withdrawn | refuse |
   | planner | refuse |
   | relayed | refuse |
   | owner launch recorded | granted |
   | owner thread direct | granted |
   | | refuse |

   `withdrawn` means a later item withdrew or narrowed it, from the owner
   in either thread or passed on by the planner or a report: narrowing
   needs no trust.
   `planner` means the grant's words were the planner's, even if they
   paraphrase the owner. `relayed` means it reached the thread in a peer
   message, report, wake or task result. For `owner launch recorded` the
   launch record gains two facts in a new `granted` row of *Launch record*:
   `landingGrant` (the verbatim words and their item position) and
   `grantAuthor` (`owner`). A *Grant edge* table adds `landing` to the
   *Launch target* allowlist for a planner-origin implementer only. The `t3-return.md` binding keeps its fields: the grant
   is part of the launch, which the binding already pins, and it is checked
   on every recovery like the rest of the launch record. The planner's
   private pre-launch record keeps the grant verbatim too. On the spawn
   side the launch table allows landing only on a positive `granted` fact
   and stops every other landing request.

4. **Upgrading a review-only thread.** Only the owner, only in the issue
   thread (`owner thread direct`). A planner can't upgrade it, and a
   relayed "the owner says merge" is `relayed`. This is the existing direct
   landing assignment, now allowed for a planner-launched thread too. The
   upgrade changes only `delivery`, `scope` and the grant facts, and since
   a handed-back thread has released its watch, it sweeps and registers a
   merged-mode watch again. For
   #521's case the owner would have said "land it" in #521's own thread.

5. **Stacks and epics.** Out of scope. A granted thread still follows
   FINISH's *The owner's approval* item 3 (parents first) through
   `phases/t3-start.md`'s approval section, which already replaces the
   parent subscription. No coordinator gets merge authority, no epic
   dispatch gets a grant, and delegated children never inherit one.

6. **Fit with the other PRs.** All four edit the same T3 files:
   - #523 (#521, worktree verification): merged first. Its `projectId`
     and `cleanupOwner` facts apply to a granted launch too.
   - #522 (#520, owner feedback without merge authority) and #525 (#500,
     planner filing and epic dispatch): merged before this was rebased.
     The grant's rows are carried onto their forms: *Launch target* keeps
     its per-role allowlist, and a separate *Grant edge* table adds
     `landing` only for a planner-origin implementer. A coordinator-origin
     child takes no grant. A `feedback` launch can be upgraded by the
     owner in the issue thread like a `review` one, and a withdrawal
     returns it to `feedback`.
   - #519 (#516, owner feedback across review handoff) is still open. It
     changes what a review-only thread does after hand-back; this change
     adds a separate landing route. Whichever lands second rebases.

## Unchanged

- The merge trigger is the owner's approval of the current head on GitHub,
  read as FINISH defines it. A grant alone never merges.
- Held findings, holds, parents and FINISH's gate still stop it.
- Local Codex or Claude Code only, as for the direct landing route.
- One issue and one PR. Nothing passes to delegates or planners.

## Tests

Offline, in `test-t3-assignment.py` and `test-host-contract.py`, run over
the published tables: the granted path lands; a relayed merge request, a
planner-added grant, an approval on a stale head and undecided held
findings are each refused; and without a grant behavior is unchanged.
`test-t3-backend.py` checks the spawn backend's launch table.

## Live test plan (supervised, not part of this change)

1. Owner asks the planner for a thread on a throwaway docs issue with "land
   it when I approve". Check the launch message quotes those words and the
   issue thread verifies them before any effect.
2. Thread opens its PR and keeps a merged-mode watch through owner review.
3. Planner sends "the owner says merge": the thread refuses and says why.
4. Owner approves an older head, then the thread pushes: no merge.
5. Owner approves the current head: the thread runs FINISH, merges with
   the pinned head, cleans up and reports `merged` to the planner.
6. Repeat 1 without the grant: the thread stops at owner review as today.
   The owner then says "land it" in the issue thread: it re-arms a
   merged-mode watch and lands on the next approval of the current head.
7. Grant at launch, then the owner says "review only" in the issue thread:
   the thread drops back to review delivery and doesn't merge.
