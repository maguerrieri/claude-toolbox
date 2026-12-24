# Written review criteria per change type (#531)

## Problem

Every cross-family review prompt opens with the rules in
`roles/reviewer.md`. Their only review criteria are one paragraph:
correctness first, then contradictions, then docs that overpromise. Each
implementer writes its own focus, nothing points a reviewer at the risks this
repository documents, design specs are reviewed as code, and `critical`,
`important` and `nit` have no stated bar.

## What the review rounds show

Read from the review bodies and disposition comments on PRs #511, #522 and
#523 (all reviewed on T3 by Claude Opus 5.5 and Gemini 4 Neon):

- **The rounds ran long.** #511 took 11 rounds (its cap was raised from 5 to 10,
  then to 11). #522 and #523 each took 7 (raised from 5). Each round found
  2 to 10 items.
- **One nit came back in 7 rounds.** On #511, Claude asked in rounds 1–7
  whether the version bump should be minor rather than patch. The
  implementer declined it each time: the repository's rule (bump above the
  base) was met.
- **Most findings asked to "clarify", "define" or "document".** Examples:
  "Clarify that division of responsibility", "Define when a blocked item can wait",
  "Use consistent terminology". On #522 almost every finding was a new edge case in
  text the previous fix had added ("Define the outcome when the fix budget
  is spent but the watch is active"). That is the spiral the default
  profile's *Spiral check* describes. Many of these edge cases already ended
  in a stop or a report.
- **Some findings were already ruled out by the change's own text.** On #523,
  4 of 10 findings in round 5 and 2 of 3 in round 7 were declined
  because the text already covered them ("Shared explicitly uses only
  matched, shared and transfer", "the exhaustive test rejects mixed
  routes").
- **Nits held at the cap cost a raise.** #511's round 10 held five entries,
  and the implementer itself rated four of them `nit`. Fixing them took a cap raise to 11, which
  found two more nits.
- **The design concern came from the owner.** On #511 the owner asked
  "Is there any way we can make this more generic?". In ten rounds, no
  reviewer had asked whether the approach would last.
- **The findings that mattered** were about authority, fail-open paths and
  values from text. For example, "A malformed execution ID containing
  whitespace or control characters can earn credit", "Malformed task, run or
  receipt types can cause jq to exit without a report", and "Reject launch
  fields that could carry over an identity or substitution grant".

`AGENTS.md` already records the matching risks: merge authority, values from
fetched text in commands, bash 3.2 and zsh traps, jq's `//` and parameter
shadowing, version bumps, and the description length limit.

## Design

One file holds every definition: `roles/reviewer.md`. The rules block stays
byte for byte as it was. A new section, *Review criteria*, holds one more
marked block: the severity scale, then four checklists (agent instructions;
code, configuration and tests; design documents; versions, manifests and
dependencies).

`scripts/review-criteria.sh` is the only way they reach a prompt. It takes no
arguments and prints the rules block, then the criteria block.
`local-review.sh` opens every prompt with it. On T3, `profiles/t3-review.md`
has the implementer open every brief with it, replacing a hand-copied
charter. Both hosts get the same bytes, for a change and for a document
alike, and a failed or empty run sends no prompt.

### Criteria for any repository

The plugin's text runs wherever its user works, so every list must hold for
an application, a library or infrastructure as much as for this repository.
The first version failed that (the owner's review of #535): its severity
scale and types were drawn from this repository's own failure modes, and it
sent every program file, in any language, to a checklist written for shell
scripts and hooks. So:

- **Severity is defined by consequence**, in `roles/reviewer.md`'s severity
  scale. `nit` takes the rules block's growth findings when nothing breaks.
- **The code list is about code in general**: errors and state, input,
  access, concurrency and resources, compatibility (callers, APIs, stored
  data, migrations, platforms), and tests.
- **The agent-workflow checks live in the agent instructions list**, and its
  reuse check applies only to text shipped for other repositories, never to a repository's own `AGENTS.md`.
- **The version and design lists ask in general terms**: the version change the
  repository's rules require, dependencies and lockfiles, unintended
  manifest changes; existing users, callers, data and deployments.
- **A repository's own rules reach a reviewer through its documents.** A
  CLI reviewer sees only its bundle, so the caller passes those documents
  with `--context` where the criteria lean on them.

### The reviewer picks the lists

Every review gets all four checklists. The reviewer uses the ones that fit
what each file is for, and names them in its answer, so a wrong skip shows.

An earlier version picked the lists by path rules, with options to add one.
The owner asked for the reviewer's judgment instead (2026-12-23). A path
can't say that a `.txt` file is a prompt or that a README carries policy, a
reviewer reading the file can, and all four lists together are only about
2.4 KB. Rejected: keeping the path rules with a line telling the reviewer to
look elsewhere, since a reviewer in another repository can't open a list it
wasn't sent.

## The six questions

1. **Where the criteria live.** In `roles/reviewer.md`, in their own marked
   block after the rules block, so the charter stays the one definition.
   The rules block itself is unchanged, and stays pinned on its own.
   *Rejected:* separate files per type, which would be a second definition
   the charter has to point at.
2. **Who classifies the change.** The reviewer (*The reviewer picks the
   lists*).
3. **Whether a repository can add its own criteria.** Not in this change:
   the owner agreed to leave it for a follow-up (2026-12-14). The blocks
   name no project's specifics, and a repository's own rules (this one's
   bash 3.2 and zsh pitfalls, say) reach a reviewer through its documents,
   passed as context. A follow-up would read a repository's extra criteria
   from a trusted line on its pinned default branch, as `Merge:` is.
4. **Whether the self-review passes use the criteria.** The manual
   adversarial read uses them: START Step 7 now points it to the lists.
   `/code-review` runs unchanged, as an independent look (the owner agreed,
   2026-12-23).
5. **How severity meets the round cap.** The reviewer's severity is a claim.
   The calling session sets each finding's final severity by the same
   definitions, after verifying it.
   `critical` and `important` findings block as today, a held `critical` one
   is only the owner's to decline or defer, and nits alone never start a round.
   The handling lives in the profile only (*Severity is yours*); the charter
   defines the levels.
   The owner approved this redesign's plan on 2026-12-14.
6. **Prompt size.** The test caps the criteria block at 4,000 bytes, on top of
   the 3.0 KB of rules every prompt already opens with.

## Out of scope

Which reviewers run, their models, the cap's value, and review-bot behavior
(#509, #512, #526). The criterion against growing code or docs without
need is #532's, which landed first in the rules block itself, so every
review applies it whatever its type. This change leaves it as it is and
pins the rules block with it.

To undo the change, revert its PR: nothing stored depends on it.

## Overlap

- **A document subject.** #546's `local-review.sh --document` reviews a
  document, such as a plan. It gets the same opening as a change.
  #544's plan review (`plan.md`), landed since, gets it too.
