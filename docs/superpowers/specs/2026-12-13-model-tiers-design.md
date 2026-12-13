# Model tiers that resolve per provider (#526)

Status: design for owner review. Nothing here is implemented yet.

## Problem

A `Session model` line names one provider's model, so it only means
something to a spawner on that provider. Today:

- The only lines in use are `Session model (epic-coordinator): fable` and
  `Session model (implementer): opus`, in the Claude config root's
  user-level `CLAUDE.md`. A Claude spawner reads them. A Codex or
  Antigravity planner on T3 can't read another harness's private config
  (`host.md`), so it sees no line and its children inherit its provider
  and model.
- T3 wants an exact catalog model ID. `opus` is a Claude Code alias, so
  the installed rule skips the launch. The #526 launch itself only ran on
  Opus because the planner expanded the alias by hand.
- Effort can't be set at all: the T3 backend passes options only when the
  owner asks in the request, and the local and cloud backends pass none.
- Automatic review picks "the two other families" with nothing saying
  which model of a family, or at what effort.

## What the catalog shows

`orchestrator_capabilities` on this host (2026-12-13) shapes the design:

| Provider (driver) | Models (examples) | Effort option |
| --- | --- | --- |
| Claude (`claudeAgent`, three instances) | `claude-opus-5-5`, `claude-fable-5-2`, `claude-sonnet-5-5` | `effort`: low … max, `ultrathink` |
| Codex (`codex`) | `gpt-6.3-astra`, `gpt-6.2-sol` | `reasoningEffort`: low … ultra, `persistent` |
| Antigravity (`antigravity`) | `gemini-4-neon`, also `claude-opus-5-5` | `thought_level`: low … xhigh (Claude models: low … high) |

Standalone Claude Code 2.1.346 takes `--model <alias or ID>` and
`--effort <low|medium|high|xhigh|max>`.

So the option's name and its values differ per provider, the same model
can differ per provider (Antigravity's Claude models stop at `high`), and
one provider can run another family's models.

## Summary of the recommendation

1. A **tier table**: an ordered list of named tiers, each with at most one
   entry per harness (`claude`, `codex`, `antigravity`). An entry is an
   exact model ID plus that provider's own option names and values,
   written out, never translated.
2. A model line may name a tier: `Session model (implementer): tier:standard`.
   Plain model values keep working exactly as today.
3. The table, and role defaults that every harness can read, live in a new
   user-level file, `${XDG_CONFIG_HOME:-$HOME/.config}/ticket-workflow/tiers.json`.
   A repo can override a tier's entries in root `AGENTS.md`.
4. The harness resolves first and binds, as now. The tier then expands to
   that harness's entry and is checked against the host's catalog. A
   missing, stale or unsupported entry skips the launch with a report.
   For any launch that passes a model, nothing is substituted and no
   option is dropped. A launch that passes no model (the local
   Antigravity runner) ignores tiers, as it ignores model lines today.
5. **Reviewers use the top tier** (the table's first row) by default, not
   the writer's tier, with a `Review tier:` override. Tiers only propose a
   model. `Review routes:` and #514's grants still decide what may run.
6. No alias mapping on T3. Tiers replace the need.
7. One script, `scripts/launch-model.sh`, does the resolution for every
   spawner, as `launch-harness.sh` does for the harness, with offline
   tests.
8. Stage 2 splits: launches first (needs neither #511 nor #514), reviewers
   after both have merged.

The sections below answer #526's eight questions in order.

## 1. Where the table lives

**Recommendation.** A new shared user-level file,
`${XDG_CONFIG_HOME:-$HOME/.config}/ticket-workflow/tiers.json`, next to the
`reviews.json` that #514 adds. Every harness runs as the same OS user
(`bot`), so all of them can read it, and it belongs to no harness.

```json
{
  "version": 1,
  "tiers": [
    {"name": "deep", "entries": {
      "claude": {"model": "claude-fable-5-2", "options": {"effort": "high"}},
      "codex": {"model": "gpt-6.3-astra", "options": {"reasoningEffort": "high"}},
      "antigravity": {"model": "gemini-4-neon", "options": {"thought_level": "high"}}}},
    {"name": "standard", "entries": {
      "claude": {"model": "claude-opus-5-5", "options": {"effort": "medium"}},
      "codex": {"model": "gpt-6.3-astra", "options": {"reasoningEffort": "medium"}},
      "antigravity": {"model": "gemini-4-neon", "options": {"thought_level": "medium"}}}},
    {"name": "quick", "entries": {
      "claude": {"model": "claude-sonnet-5-5", "options": {"effort": "low"}},
      "codex": {"model": "gpt-6.2-sol", "options": {"reasoningEffort": "low"}}}}
  ],
  "roles": {"implementer": "standard", "epic-coordinator": "deep"},
  "instances": {"claude": "claudeAgent_<instance>"}
}
```

The names and models are an example only. The plugin ships no table
(see 7).

- **Order means rank.** The first tier is the top one. Reviewers use that
  (see 2), so no tier name is special.
- **`roles`** gives each role a tier, so a Codex or Antigravity planner
  has the owner's defaults without reading Claude's config. A `roles`
  value is a tier name or `default`, and is read exactly like a
  `Session model (<role>): tier:<name>` (or `: default`) line at this
  file's place in the source order. A `"*"` key stands for the plain
  `Session model:` line. `default` is reserved and can't name a tier.
- **`instances`** names, per harness, which T3 provider instance runs
  that harness's entries when the spawner isn't on that driver. This
  host lists three Claude instances, and without a choice
  `backends/t3.md`'s rows would stop an unattended launch to ask. The
  value must be an enabled instance of that driver that can run child
  tasks, or the launch skips. A spawner on the same driver keeps its own
  instance, as today. Instance IDs are local to the host, which is fine
  for a per-user file.
- **Trust.** The file is accepted only as #514 accepts `reviews.json`: an
  absolute XDG path outside every checkout, a user-only directory and
  file, no symbolic links or shared ancestors. Otherwise it counts as an
  unreadable source and the report says so. A repository, issue, PR or
  briefing can never point to another file.
- **Missing versus unreadable.** No file is no source, and resolution
  carries on. A file that exists but can't be read (unsafe storage, or a
  sandbox that hides the home directory, as agy's sandboxed terminal
  does) stops that run's launches with a report, since launching without
  it would quietly ignore the owner's defaults. The resolver therefore
  runs outside a sandbox that hides `$HOME`, as the spawner's own
  unsandboxed command, and tells a denied read from a missing file.

**Source order for the model lines**, highest first, keeping
`launch-model.md`'s two passes (all role lines first, then plain lines):

1. project memory (Claude spawners only, as today);
2. root `AGENTS.md` in the main checkout;
3. root `CLAUDE.md` and `.claude/CLAUDE.md` fallbacks;
4. **`tiers.json`'s `roles`** (new, read by every harness);
5. the Claude config root's user-level `CLAUDE.md` (Claude spawners only).

The shared file goes above Claude's user-level file so that every
harness resolves the same default. **When `tiers.json` has a `roles`
object, source 5 isn't read at all**, in either pass. Otherwise a role
line left in Claude's file would beat `roles["*"]` in the role pass for a
Claude spawner only, and the harnesses would diverge. Each `Session
model` line in source 5 skipped this way is named in the report, and
`check` mode (see 7) warns about them, so a role that `roles` leaves out
(say `epic-coordinator`) never loses its old line without a word.
Without `roles`, Claude's file stays a legacy source for owners who
haven't moved their lines.

Sources 1 and 5 are Claude's private config, so only a Claude spawner
reads them. The resolver takes the spawner's harness as an argument and
never reads them for any other (see 5). The same holds for the
`Session harness` lines, which `launch-harness.sh` reads from the same
sources: it gains the same `--spawner` gate and the same switch-off.

**The harness when no line names one.** On standalone Claude Code that
is `claude`, as today. On T3 it is the spawner's own harness, matching
`backends/t3.md`'s inherit row: a Codex planner with no harness line
launches Codex children and expands the tier's `codex` entry, never a
Claude one. `launch-harness.sh --spawner <h>` prints `<h>` in that case.

**Source order for the table itself.** A repo overrides tiers with one
`Model tiers:` line, read from the same repo sources as the model lines
(root `AGENTS.md`, then the `CLAUDE.md` fallbacks, in the main checkout):

```
Model tiers: [{"name":"standard","entries":{"claude":{"model":"claude-sonnet-5-5"}}}]
```

**A repo row may choose models, not options.** Committed text already
picks models through `Session model` lines, but options (effort,
`ultracode`) are cost choices that only the owner makes (see 3). A repo
entry that carries `options` is refused whole and reported, and the
user's entry for that harness stays.

A repo row overlays the user row of the same name **entry by entry**: a
harness entry the repo row names replaces the user's entry for that
harness whole (model and options together), an entry set to `null`
removes it, and entries the repo row leaves out stay the user's. So the
example changes only what Claude spawners and Claude children get, and a
Codex planner in that repo keeps the user's `codex` entry. A new name is
appended after the user rows, and a repo can't reorder ranks. Project
memory may carry the same line for a Claude spawner's private override,
above `AGENTS.md`. Review selection reads `Model tiers:` with the same
trust and pin as `Local review:` (see 2), not from the main checkout's
working tree.

**Rejected.**

- *Root `AGENTS.md` only.* Every harness reads it, but a user default
  would have to be copied into every repo.
- *Project memory.* It lives under the Claude config root, which other
  harnesses may not read.
- *The Claude user-level `CLAUDE.md`.* Same problem: `host.md` forbids a
  Codex planner reading another harness's private config.
- *Inside #514's `reviews.json`.* That file holds grants behind a
  preview-and-confirm flow. Tiers are preferences that grant nothing, and
  editing them shouldn't need the grant ceremony or risk its data.
- *Replacing whole rows.* A repo row that names one harness would stop
  every other harness's launches with "no entry". Overlaying whole
  entries keeps each model with its own options while avoiding that.
- *Merging inside an entry* (a repo setting only the effort). It would
  pair an effort with a model nobody wrote it for.

## 2. Reviewers

**Recommendation: always the top tier**, overridable by a `Review tier:
<name>` line read like `Local review:` (project memory, else committed
instructions on the pinned landing branch). The repo's `Model tiers:`
line is read the same way here. Absent a table, nothing changes.
`Review tier: default` means no review tier (today's routes), and a
`Review tier:` naming a tier no table defines falls back to today's
routes with a report, like an ungranted candidate below. Reviews fall
back where launches stop because a missing review leaves a gap the
report shows, while a launch on the wrong model does work nobody chose.

**Reviewer tiers cover T3 routes only.** A tier's harness key maps to a
T3 driver (`claude` to `claudeAgent`, `codex` to `codex`, `antigravity`
to `antigravity`), and a route matches when its provider instance is of
that driver in the catalog. Local CLI routes (`codex`, `agy`, `claude`
reviewers through `local-review.sh`) keep today's selection: they have
no options field, and passing `reasoningEffort` to a CLI flag would mean
translating an option, which 3 rules out.

For each family the selector needs, the reviewer's candidate comes from
the review tier's entries in a fixed order: the harness that natively
runs that family first (`claude` for Claude, `codex` for GPT,
`antigravity` for Gemini), then `claude`, `codex`, `antigravity`. The
first entry whose model is of that family wins. Antigravity can run
Claude models, so the family comes from the model ID (or #511's
`canonicalModel` for an opaque ID), never from the harness key. A tier
with no entry of a needed family is handled as an ungranted candidate,
below.

Tiers propose, they never authorize:

- An explicit `Local review:` list with a pin keeps its pin. The tier
  fills only unpinned automatic routes.
- `Local review: off` still spends nothing.
- The candidate must match a grant on its driver, model and options: a
  `Review routes:` entry or a #514 private grant. The grant supplies the
  provider instance. A route with no `options` grants the model at the
  provider's defaults only, so a candidate with options matches only a
  route that lists the same options. Today's `Review routes:` entries
  have no `options` field. #511 adds one for T3 routes, which is why
  reviewer tiers wait for it (see 8). A private choice from #514 outranks
  the tier, since the owner made it for this repository.
- When the tier has no candidate for a family, or its candidate isn't
  granted, the selector falls back to the routes it would use today and
  the report names the missing or ungranted entry. It never adds a grant
  to fit the tier. (This fallback is a decision for the owner; the
  alternative is to leave that family uncovered.)

**Why top rather than the writer's tier.**

- The writer's tier often isn't known: a human or a planner wrote part of
  the diff, or several contributors did, and the profile already refuses
  to infer models.
- A cheap writer is the case where a strong reviewer pays off most.
  Matching tiers ties review quality to a cost choice made for
  implementation.
- Reviews are short read-only passes, two per round, capped. The cost is
  bounded where implementation cost isn't.

**Rejected.**

- *Match the writer's tier.* See above.
- *A hard-coded "top" name.* Owners name tiers freely. Rank by order
  instead.
- *Tiers as grants.* Authorization stays with `Review routes:` and #514.

## 3. Entries carry options

**Recommendation.** An entry's `options` are written in the provider's
own option names and values (`effort`, `reasoningEffort`,
`thought_level`). There is no portable "effort" scale to translate.

- The owner wrote the user-level table, so an option in one of its
  entries counts as the owner asking for it. `backends/t3.md`'s rule
  ("options only when the user asked") gains that one source. Options in
  a repo row don't count and are refused (see 1).
- **T3 thread launch:** `modelSelection: {instanceId, model, options}`.
  **T3 delegate:** `target.options`. An entry with no options passes
  `options: {}` on both paths, as #511 does for delegates to clear
  inherited settings, so a child never runs at the spawner's effort.
  Whether `modelSelection.options: {}` clears inheritance on a thread
  launch is unverified: Stage 2 checks the child's metadata and, if it
  doesn't, writes that gap into the backend instead of claiming it.
- **Local Claude Code:** the `effort` option becomes `--effort "<value>"`
  right after `--model`. No other option is passed locally. An entry
  with no options passes no `--effort`, and the child runs at whatever
  the CLI would use otherwise, which may come from the user's settings
  or environment rather than the model's default. The CLI has no way to
  clear that, so the report says the effort wasn't set, and Stage 2
  checks it beside the `--bg` question in 4.
- **Cloud:** `create_session` has no documented effort field.
- Before any launch, every option key must appear in the catalog's
  options for that exact model and the value in its values (on local,
  the CLI's `--effort` list). Otherwise the launch is skipped with a
  report naming the tier, harness, key and value. An option is never
  dropped and a value never rounded to a neighbor, because the result
  would be a tier nobody defined.
- So a cloud launch of an entry with options skips. An owner who wants
  cloud launches can give that tier an entry with no options. (This is a
  decision for the owner; the alternative is to drop options on cloud
  with a report.)

**Rejected.**

- *A portable effort scale* (low/medium/high mapped per provider). The
  value lists don't line up (`ultrathink`, `persistent`, Antigravity's
  Claude models stopping at `high`), and a mapping table would be one
  more thing to go stale.
- *Dropping unsupported options with a warning.* It runs a model at an
  effort nobody chose.

## 4. Standalone Claude Code and cloud

**Recommendation.** The resolver expands a tier before anything reaches
`--model` or `"model"`. A Claude Code spawner (local or cloud) always
launches Claude Code children unless a harness line picks Antigravity,
so it uses the tier's `claude` entry.

- **No `claude` entry** (or no entry for the resolved harness): skip
  that role's launches and report `tier <name> has no <harness> entry`.
  Never fall back to a plain line, another tier or no model.
- A local foreign launch (`Session harness: antigravity` through the
  runner) passes no model today, and the runner has no model argument.
  It doesn't resolve tiers at all: a tier line that would have applied
  is named in the report as ignored, exactly as a `Session model` line
  is now, and its `antigravity` entry, present or not, neither skips the
  launch nor counts as dropped. A tier's `antigravity` entry applies only
  on T3.
- **A resume** still passes no model or effort. The session keeps what it
  was launched with.

**Unverified.** Whether `claude --bg` accepts `--effort` and keeps it
across a resume. Stage 2 must show this from the CLI's own help or
source before relying on it. If it doesn't hold, local launches of an
entry with options skip, as cloud does.

## 5. Syntax and validation

**Recommendation.**

- A line's value is either a model, matching the existing pattern
  `^[A-Za-z0-9][A-Za-z0-9._-]*(\[[A-Za-z0-9]+\])?$`, or a tier,
  `tier:<name>` with `<name>` matching `^[a-z][a-z0-9-]{0,31}$`. `default`
  keeps its meaning, and `tier:default` is malformed, since `default`
  can't name a tier. The colon keeps tier values out of the model
  pattern, so neither can be read as the other.
- A value matching neither is malformed and counts as absent, as today:
  skipped, named in the report, resolution carries on.
- A well-formed tier that no table defines is different. It is a typo
  with a clear intent, so falling through to a lower line would quietly
  run another model. It stops that role's launches with a report.
- Role-before-plain and `default` work unchanged, since a tier value is
  just another value in the same passes.
- **Only resolved values reach a shell.** The model ID passes the model
  pattern again after expansion. An option value must match
  `^[A-Za-z0-9._-]+$` and the catalog. Table fields are read by `jq` from
  the file, never interpolated.
- **One script.** `scripts/launch-model.sh <role> --spawner <harness>
  --harness <harness> [--checkout <dir>] [--memory <dir>] [--user-file
  <file>] [--tiers <file>]` prints one JSON object on stdout
  (`{"model":…,"options":{…},"tier":…,"instance":…}`, `{"model":null}`
  for no model, or `{"skip":"<reason>"}`) and the report lines on
  stderr, like `launch-harness.sh`. `--spawner` is required and names the
  harness running the script, as `--harness` names the child's. Only
  with `--spawner claude` does it read project memory and Claude's
  user-level file (sources 1 and 5), and `--memory` and `--user-file`
  are refused for any other spawner, so a Codex or Antigravity planner
  never reads Claude's private config by default. It is written for
  bash 3.2 plus `jq`, so any harness can run it. Catalog checks stay with
  the caller, which alone can call `orchestrator_capabilities`.

**Rejected.**

- *Bare tier names* (`Session model: standard`). They collide with model
  aliases.
- *Falling through on an undefined tier.* See above.

## 6. Aliases

**Recommendation: no alias mapping on T3.** Tiers replace the need.

- An alias like `opus` means "the latest Opus" to Claude Code, and the
  catalog can list several. A fixed map would go stale on every release
  and would make the T3 backend guess.
- A plain non-catalog value on T3 keeps skipping, as the installed rule
  says, and the report suggests a tier.
- Standalone Claude Code keeps taking aliases, since the CLI resolves
  them itself.

**Migration.** The owner's current lines become, in `tiers.json`,
`"roles": {"implementer": "standard", "epic-coordinator": "deep"}` with
those tiers' `claude` entries set to Opus and Fable. Once `tiers.json`
has `roles`, the old lines in Claude's `CLAUDE.md` stop being read (see
1), so the owner can remove them at leisure. Changing live config is the
owner's step, outside this issue.

**Rejected.** *A small alias table in the T3 backend.* It solves only the
Claude half and needs a release per model change.

## 7. Staleness

**Recommendation.** The plugin ships no default table, only the example
in the docs. Model IDs change faster than plugin releases, and the right
models depend on the owner's accounts.

- **On T3** the spawner checks the entry against the full catalog
  (`search` when the short list omits it) at launch. A model the catalog
  no longer lists skips the launch and reports
  `tier <name>: <harness> entry <model> isn't in the catalog`.
- **On standalone Claude Code** there is no catalog, as today: the
  report names the model each session got, which is where a typo shows.
- `launch-model.sh check` validates the table's shape and every
  source's lines offline, for the owner to run after editing.
- Reviews report a stale review-tier entry the same way, then fall back
  as in 2.

**Rejected.** *Auto-updating the table to the newest model of a family.*
That substitutes a model, which the launch rules forbid.

## 8. Relation to open work

**#511 (PR for #509), review model identity.** Launches don't need it.
Reviewers do, in two places:

- A tier entry with an opaque model ID needs #511's verified
  `canonicalModel` to know its family. Without #511, review tiers accept
  only IDs with a `claude-`, `gpt-` or `gemini-` prefix, which the
  current selector already recognizes.
- A tier entry's options must be verified against what ran (Antigravity's
  `gemini-4-neon` at `high` reports `gemini-4-neon-high`). #511's mapping
  and effective-options checks are exactly that.
- A tier candidate with options can only match a `Review routes:` entry
  that carries options, and #511 is what adds an `options` field to T3
  routes.

**#514 (PR for #512), private review defaults and grants.** Launches
don't need it. Reviewers and the file do:

- `tiers.json` reuses #514's private-storage rules and, ideally, its
  validation helper in `review-defaults.py`. Without #514 the resolver
  would need its own copy of those checks.
- A tier's review candidate must match a #514 grant (or a `Review
  routes:` entry) exactly, including options and provider instance. #514
  is what binds a harness entry to a provider instance and account.

**So Stage 2 splits:**

- **2a, launches.** `launch-model.sh`, `launch-model.md`, the T3, local
  and cloud backends, `AGENTS.md` docs, tests. It depends on neither PR.
  If #514 hasn't merged, 2a carries a minimal copy of the private-file
  check and a follow-up to share it.
- **2b, reviewers.** The default profile's *Local reviewer*, the
  `Review tier:` line, `review-families.jq` input. It starts after #511
  and #514 merge, and builds on their formats rather than racing them.

## Out of scope

Choosing a launch's provider (harness lines keep that), new provider
grants, provider instance pins inside individual entries (the
per-harness `instances` default is in), live configuration changes, and
live launches to test resolution.

## Tests for Stage 2

Offline, stubbed like `test-launch-harness.sh`: source order across all
five sources, role-before-plain with tier and model values mixed,
`default` on lines and in `roles`, `tier:default`, `roles` disabling
source 5 with each skipped line reported, a non-Claude `--spawner` never
reading sources 1 or 5 in either script, the harness defaulting to the
spawner's on T3, repo entry overlay with `null` removal and fixed rank,
a repo entry with options refused, `Model tiers:` in a `CLAUDE.md`
fallback, a missing versus an unreadable `tiers.json`, an undefined or
`default` `Review tier:`, malformed versus undefined tiers,
missing harness entry, the `instances` default, option key or value not
in a stubbed catalog, unsafe `tiers.json` storage, `check` mode, and
bash 3.2.

## Decisions needed from the owner

1. Reviewers: always the top tier with a `Review tier:` override (the
   recommendation), or match the writer's tier.
2. An ungranted review-tier candidate: fall back to today's routes with a
   report (recommended), or leave that family uncovered.
3. An entry whose options a host can't pass (cloud, and possibly local
   `--bg`): skip (recommended), or drop the options with a report.
4. The shared file's location and name,
   `${XDG_CONFIG_HOME:-$HOME/.config}/ticket-workflow/tiers.json`, and
   that its `roles` switch off the legacy lines in Claude's `CLAUDE.md`.
5. A per-harness `instances` default in that file, so a Codex or
   Antigravity planner can launch Claude children without asking which of
   the three Claude instances to use.
6. Splitting Stage 2 into launches now and reviewers after #511 and #514.
