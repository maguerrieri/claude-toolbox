# Completion of linked work

Require **authorized** under `t3-assignment.md`'s *Permission to manage
completed links* for this subject. Respect read-only instructions and cleanup opt-outs.
A milestone or recovery triggers a check and grants no permission.
For each assigned PR and issue independently, apply the first matching
row below. Give only **complete** subjects to the installed `host.md`
operation *Remove a completed link*. Retain everything else.

| Completion facts | Decision |
| --- | --- |
| conflict | keep |
| pr issue | keep |
| merged closedUnmerged | keep |
| reopened | keep |
| open | keep |
| pr merged fresh released clean postMergeDone dependenciesDone | complete |
| pr closedUnmerged abandoned fresh released clean postMergeDone dependenciesDone | complete |
| issue closed allFinished fresh released clean postMergeDone dependenciesDone | complete |
| | keep |

- **fresh** requires a current authoritative read for this exact repository
  and subject. Read PR state, head, merge commit or closure event from
  GitHub and issue status and resolution from the configured tracker.
  Match the current lifecycle to trusted assignment history. Set **reopened**
  while open after closure or when closure evidence predates the latest reopen.
  Invalidate earlier completion and pending removal. A verified later closure
  clears **reopened** for a fresh evaluation of all obligations.
  Mark contradictory evidence **conflict**. Missing or conflicting
  evidence keeps the link.
- **released** requires verified release of the responsible watch or
  confirmation none was required. **clean** requires every applicable
  FINISH and cleanup obligation for this subject accounted for and done,
  including any transfer of work to another responsible party.
  Exclude the final status message and this link check itself from
  **clean**. Verify against actual records, including
  the responsible thread's activity when different. A report alone, cached
  link state or watch expiry proves no completion.
- **postMergeDone** requires evidence for all applicable release, deployment
  verification and plugin update steps. Check the project instructions,
  issue, PR and owner commitments for requirements and verify results
  against the landed revision. Mark a step inapplicable only when established.
  Pending, failed or unknown steps keep the link. This check performs none
  of that work.
- **dependenciesDone** requires checking the full stack and related work
  for remaining duties of this subject, including restacks and notifications.
  A finished layer can leave while another remains open if it owes nothing
  further. **abandoned** requires confirmed final disposition of an unmerged
  PR, including any replacement or transfer of work. Closure alone won't do.
- **allFinished** requires a final issue resolution and a complete inventory
  of associated PRs across branches and stacks, each independently complete
  under the PR rows. Check tracker relationships, GitHub references and
  assignment records, paging to exhaustion. Include work without a thread
  link. Never infer issue completion from a single PR or closing keyword.

Keep unfinished duties visible in the existing handoff or private status.
Recheck on authorized recovery. Never restart a released assignment,
change tracker state, change a watch or send another milestone for link work.
