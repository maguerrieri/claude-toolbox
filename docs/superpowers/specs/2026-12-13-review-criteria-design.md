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
shadowing, version bumps, and the description length limit. The owner's
review of #535 added one more for workflow policy: text a plugin ships must
hold in whatever repository its reader works in, so a reviewer flags one
project's issue numbers, name or release steps given as a general rule.

## Design

One file holds every definition: `roles/reviewer.md`. The rules block stays
byte for byte as it was. A new section, *Review criteria*, holds five more
marked blocks: `severity`, which every prompt carries, and one block each for
`policy`, `code`, `design` and `release`.

`scripts/review-criteria.sh` is the only way they reach a prompt. It reads
the change's paths on stdin, picks the criteria types, and prints, in order:

1. the rules block, unchanged;
2. the severity block;
3. one block for each selected type, or a line saying that none matched.

`local-review.sh` calls it with the range's paths, listed with
`git diff --name-only -z --no-renames` so that deletions and both names of a
rename count.
Its new `--criteria <type>` option adds a type. On T3, `profiles/t3-review.md`
has the implementer pipe the same listing into the script and open every
brief with its output, replacing a hand-copied charter. Both hosts get the
same bytes. An empty listing or a failed `git diff` is refused, never read as
a change with no criteria.

### Path rules

Each path takes the first matching rule, in this order:

| Type | Paths |
| --- | --- |
| `code` | `*.sh`, `*.py`, `*.jq`, `*.js`, `*.ts` and other program files, wherever they are |
| `design` | `*/specs/*`, `*/adr/*`, `*/plans/*`, `*-design.md` |
| `policy` | `*.md` under `skills/`, `commands/` or `agents/`; `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`; `.claude/rules/*` |
| `code` | `scripts/`, `bin/`, `tools/`, `hooks/`, `tests/`, `.github/workflows/`; `hooks.json`, `.mcp.json`, `.claude/settings*.json` |
| `release` | a plugin manifest (`.claude-plugin/`, `.antigravity-plugin/`), `marketplace.json`, `package.json`, `pyproject.toml` |

A path that matches none of these (a README, say) adds no type. The rules'
default order still applies to it.

## The six questions

1. **Where the criteria live.** In `roles/reviewer.md`, in their own marked
   blocks after the rules block, so the charter stays the one definition.
   Each review gets only the blocks its change selects, which keeps prompts
   small, and the rules block itself is unchanged.
   *Rejected:* putting the criteria inside the rules block, because every
   prompt would then carry all four lists. Also rejected: separate files per
   type, which would be a second definition the charter has to point at.
2. **Who classifies the change.** Both. The paths set a floor of types, and
   the calling session can add types with `--criteria` (on T3, the script's
   `--type`). It can't remove a type the paths selected. So a design-only PR
   always gets design criteria, and a caller that knows a README carries
   policy can add `policy`.
3. **Whether a repository can add its own criteria.** Not yet. The
   `code` and `policy` blocks already name the risk categories `AGENTS.md`
   records, in terms that apply to any repository using this plugin. No
   block names one project's specifics: where this repository's own rules
   would fit (bash 3.2, its plugin manifests), the block points at the
   repository's documented rules instead, so a pitfall a repository
   records is a criterion there (the owner's review of #535). A
   repository-specific extension would be read from a trusted line on the
   pinned default branch, as `Merge:` is. That is a follow-up if the owner
   wants it. **For the owner to decide.**
4. **Whether the self-review passes use the criteria.** The manual
   adversarial read uses them: START Step 7 now tells it to read the
   script's output for the diff. `/code-review` isn't this repository's and
   runs unchanged. **For the owner to decide** whether to also pass the
   criteria to `/code-review` as its focus.
5. **How severity meets the round cap.** The reviewer's severity is a claim.
   The calling session sets each finding's final severity by the same
   definitions, after verifying it.
   - `critical` and `important` findings inside the change are fixed, or
     held at the cap as today. A held finding is decided by the same people
     as today.
   - An `important` finding about code the change didn't touch is filed as a
     follow-up in the tracker and recorded as `not changing — follow-up
     <ref>`. A
     `critical` one there is filed the same way and named in the hand-back
     for the owner, since it is already live on the base branch.
   - A `nit` is fixed in the same push or recorded as `not changing — nit`
     (always recorded at the cap, where nothing is pushed). It never earns a
     local round of its own, and it is never held at the cap.
   - A round whose verified findings are all nits (or that has none) ends
     the loop. Under the default `Local review:` policy its nit fixes get no
     further local review when they change no behavior, and the final
     self-review covers them. `always`
     and an explicit list still review them. With Copilot on, the push
     still costs a bot round, so at the edge of the cap the nits are
     recorded rather than pushed.

   **For the owner to decide**, since this changes when the loop ends.
6. **Prompt size.** The severity block plus all four type blocks are capped
   at 3,500 bytes, and the test enforces the cap. They total about
   3.2 KB now. A policy-only change adds about 1.8 KB (severity plus
   policy) to the 3.0 KB of rules every prompt already opens with.

## Out of scope

Which reviewers run, their models, the cap's value, and review-bot behavior
(#509, #512, #526). The criterion against growing code or docs without
need is #532's, which landed first in the rules block itself, so every
review applies it whatever its type. This change leaves it as it is and
pins the rules block with it.

## Overlap and landing order

- **#511** changes `t3-review.md` (it appends identity steps after step 4)
  and the *Selection* bullets in `default.md`. This change edits step 3 of
  `t3-review.md` and the *One range*, *Read and verify* and *Iterate*
  bullets. The edits sit next to each other but don't overlap. Either can land
  first, and the second needs a rebase that should apply cleanly.
- **#514** inserts text before *Privacy before launch* in `default.md` and
  edits `SKILL.md`'s settings list. This change edits START Step 7 in
  `SKILL.md`. There is no textual conflict.
- **#529** is a design spec only. Its reviewers would get `design` criteria
  once this change lands. There is no conflict.
- **Versions.** #511 and #514 also bump ticket-workflow. Whichever of the
  three lands later re-bumps above `main`.
- **Since the review.** #511, #514 and #532 landed first, and this branch is
  restacked on them with no conflict but the version.
