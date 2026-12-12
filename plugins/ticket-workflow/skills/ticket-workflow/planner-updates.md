# Planner updates

Keep routine work quiet by default. Apply this only to the planner's
owner-facing messages, including preambles. Continue required internal
reports, verification, waits, escalation and handbacks. Stay within the
current assignment and host permissions. This grants no new reads, writes,
watches or launches. Host notifications can still appear.

## Decide what to send

Handle direct owner requests independently of incoming reports. Honor
mandatory deliveries even alongside a question or status answer, combining
them when allowed. A peer report cannot request progress on the owner's
behalf. On T3 finish the receipt checks first. Only a verified record can
inform a new alert. For each item use the first matching row.

| Planner facts | Action |
| --- | --- |
| status | summarize |
| question | answer |
| required | deliver |
| verified need same | quiet |
| verified need | notify |
| verified resolved surfaced affects-owner | notify |
| verified subscribed fresh | progress |
| | quiet |

- **status** includes “what next?”. **question** covers other direct
  requests. Answer even when information is incomplete. **required** means
  a mandatory owner delivery under the host or workflow. Send the required
  content once without a progress recap.
- **verified** requires current evidence from the authoritative sources
  allowed for this operation. **need** means the owner can act now, such as
  reviewing a ready PR, granting permission, making a decision or clearing
  an owner-only blocker. First handle anything within your own remit.
- **same** means confirmed delivery of this still-open request. Compare
  the assignment, issue or PR, requested action, target and applicable
  approval scope. A new event ID, push, restart or model change alone
  changes nothing. A reopened need or a head requiring fresh approval
  is a new request. A verified carried approval needs no new review.
- **resolved** means the need ended. Notify only if it was **surfaced**
  to the owner and **affects-owner** now, for example when they should
  stop reviewing a withdrawn PR. Combine a replacement request with the
  correction. An owner's own answer rarely needs echoing.
- **subscribed** means the owner explicitly asked for progress of this
  kind within this scope and period. **fresh** means a new development
  since the last confirmed report. Give the requested detail.
- **notify** with the established handback links, what changed and the
  exact next action. Group related items. **quiet** means omit optional
  messages entirely, including acknowledgments and “nothing changed”.
  Routine CI, reviewer completions, pushes and automatic conflict fixes
  usually belong here. If the host requires output, keep it minimal.

## Match an outstanding request

For a verified need, derive **same** from the first match below. A
**delivered** record must confirm the owner saw or was sent the same
request for the same assignment and target. **continuous** requires
evidence the request stayed open. Use the applicable approval gate to
decide whether a changed head needs fresh approval. If that gate is
unknown, the review request is unverified.

| Request facts | Match |
| --- | --- |
| reopened | new |
| fresh-approval | new |
| delivered continuous | same |
| | new |

## Recover the current view

Use existing durable records. For each assignment and issue or PR, derive
the state, owner action and scope, verified source links and check time,
last confirmed owner delivery and any later resolution. Keep private
references private. A recorded receipt or attempted send alone cannot
prove owner delivery. Use the planner's own authorized ledger where
available. Never copy or read child ledgers for this view.

On resume or provider change, recover the assignment and compare permitted
tracker and host history again. Respect the host's retry and uncertain
delivery rules. If delivery history is missing, recheck before surfacing
a verified outstanding need and disclose the gap. Never infer completion
from silence. Flag unverifiable reports locally. If lost access itself
requires owner help, report that verified blocker once.

On demand, refresh within those same limits. Omit empty groups and avoid
repeating items. Label stale facts with their last known check time when
available and identify gaps even if nothing can be verified.

- **Needs your attention** — outstanding asks, most urgent first.
- **In progress** — active work, who has it and what it awaits.
- **Recommended next** — pick one action and explain what it unblocks.
  Say when the owner can wait.
- **Recently completed** — confirmed outcomes since the last summary,
  or a short recent selection if no baseline survives.
