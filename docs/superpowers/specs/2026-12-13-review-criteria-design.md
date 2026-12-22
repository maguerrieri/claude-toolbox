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

### Criteria for any repository

The plugin's text runs wherever its user works, so every block must hold for
an application, a library or infrastructure as much as for this repository.
The first version failed that (the owner's review of #535): its severity
scale and types were drawn from this repository's own failure modes, and it
sent every program file, in any language, to a checklist written for shell
scripts and hooks. So:

- **Severity is defined by consequence.** `critical` is a security exposure,
  lost or corrupted data, a bypassed check, a broken build or main path, or
  a failure hidden in a way that leads to one of these. `important` is a
  wrong result for a nameable input or sequence, a broken contract for
  existing callers or data, or another failure that reads as success.
  `nit` keeps its meaning and takes the rules block's growth findings when
  nothing breaks.
- **The code block is about code in general**: errors and state, input,
  access, concurrency and resources, compatibility (callers, APIs, stored
  data, migrations, platforms), and tests.
- **The agent-workflow checks live in the policy block**, which only agent
  instruction files select, and its reuse check applies only to text
  shipped for other repositories, never to a repository's own `AGENTS.md`.
- **Release and design ask in general terms**: the version change the
  repository's rules require, dependencies and lockfiles, unintended
  manifest changes; existing users, callers, data and deployments.
- **A repository's own rules reach a reviewer through its documents.** A
  CLI reviewer sees only its bundle, so the caller passes those documents
  with `--context` where the criteria lean on them.

The plan for this redesign was reviewed by GPT and Gemini before any edit,
and their verified findings are folded in: a narrower `critical`, the
routing gaps below, the nit rule's conflict with *Eligibility*, and the
reviewer's copy of the profile's handling rules, now only in the profile.

### Path rules

Every file is `code` unless a rule says otherwise, so a language or a kind
of file no rule names still gets the code criteria. Each path takes the
first matching rule, in this order:

| Type | Paths |
| --- | --- |
| `policy` | where agent instructions live: `.claude/` rules, agents, commands and skills; rules under `.agents/`, `.cursor/` or `.windsurf/`; `.github/instructions/` and `.github/prompts/`; `*.md` in a `skills/`, `commands/` or `agents/` tree not under `docs/` or `doc/` |
| `code` | anything under `test/`, `tests/` or `__tests__/` |
| `code` and `release` | a package manifest (`package.json`, `pyproject.toml`, `requirements*.txt`, `Cargo.toml`, `go.mod`, `pom.xml`, `Gemfile`, …) |
| `release` | a lockfile |
| `policy` | an instruction file by name: `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `SKILL.md`, their local and override forms, Copilot's, Cursor's and Windsurf's |
| none | license, copyright and changelog files, images, in any case |
| `design` | prose (`*.md`, `*.txt`, `*.rst`, `*.adoc`) under `specs/`, `adr/`, `rfcs/` or `plans/`, or named `*-design.*`; other prose adds nothing |
| `code` and `release` | a plugin manifest (`.claude-plugin/`, `.antigravity-plugin/`) |
| `code` | everything else |

File names match on the file's own name, so `src/LICENSEValidator.ts` is
still code. A path that adds no type (a README, say) leaves the rules' default order.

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
3. **Whether a repository can add its own criteria.** Not in this change:
   the owner agreed to leave it for a follow-up (2026-12-14). The blocks
   name no project's specifics, and a repository's own rules (this one's
   bash 3.2 and zsh pitfalls, say) reach a reviewer through its documents,
   passed as context. A follow-up would read a repository's extra criteria
   from a trusted line on its pinned default branch, as `Merge:` is.
4. **Whether the self-review passes use the criteria.** The manual
   adversarial read uses them: START Step 7 now tells it to read the
   script's output for the diff. `/code-review` isn't this repository's and
   runs unchanged. **For the owner to decide** whether to also pass the
   criteria to `/code-review` as its focus.
5. **How severity meets the round cap.** The reviewer's severity is a claim.
   The calling session sets each finding's final severity by the same
   definitions, after verifying it.
   - A finding is in the change when the change introduces or exposes it,
     even through a line it didn't edit (a new caller of an old bug).
   - `critical` and `important` findings in the change are fixed, or held
     at the cap as today. A held `critical` one is below the floor, which
     FINISH Step 1's *The floor* now names: fixed or the owner's.
   - An `important` finding outside the change is filed as a follow-up in
     the tracker and recorded as `not changing — follow-up <ref>`. A
     `critical` one there is filed the same way and named in the hand-back
     for the owner, since it is already live on the base branch.
   - A `nit` is fixed in a push made anyway or recorded as `not changing —
     nit`. Nothing is pushed for nits alone where that push would start
     another round (a local one under *Eligibility*, or, with Copilot on, a
     bot round), and at the cap it is always recorded. It never earns a round of its own and is
     never held.
   - A round whose verified findings are all nits (or that has none) ends
     the loop.

   The handling lives in the profile only; the charter defines the levels.
   The owner approved this redesign's plan on 2026-12-14.
6. **Prompt size.** The severity block plus all four type blocks are capped
   at 3,500 bytes, and the test enforces the cap. They total about
   3.2 KB now. A code-only change adds about 1.5 KB (severity plus code)
   to the 3.0 KB of rules every prompt already opens with.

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
- **#546** separated the review action from its subject and rewrote
  `roles/reviewer.md` and `scripts/local-review.sh`. The owner chose to land
  it first (2026-12-14). It landed on 2026-12-20, and this branch is rebased
  on it. Its rules block changed there, not here, so the test's pin follows
  `main`.
- **A document subject.** #546's `local-review.sh --document` reviews a
  document, such as a plan, which has no paths for this script to read.
  `review-criteria.sh --document` reads none: it gives the rules, severity
  and the design block, and `--criteria`/`--type` add to that as they do
  for a change. #544's plan review (`plan.md`), landed since,
  gets it through `--document` and the T3 adapter's document brief.
