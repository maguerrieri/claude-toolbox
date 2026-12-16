# Model tiers that resolve per provider (#526)

Status: design for owner review. Nothing here is implemented yet.

## Problem

A `Session model` line names one provider's model, so it only means
something to a spawner on that provider. Today:

- The only lines in use are `Session model (epic-coordinator): fable` and
  `Session model (implementer): opus`, in the Claude config root's
  user-level `CLAUDE.md`. A Claude spawner reads them. A Codex or
  Antigravity planner on T3 can't read another harness's private config
  (`backends/t3.md`), so it sees no line and its children inherit its
  provider and model.
- T3 wants an exact catalog model ID. `opus` is a Claude Code alias, so
  the installed rule skips the launch. The #526 launch itself only ran on
  Opus because the planner expanded the alias by hand.
- Effort can't be set at all: the T3 backend passes options only when the
  owner asks in the request, and the local and cloud backends pass none.
- Automatic review takes each family's model from the repo's `Review
  routes:` grants, with no effort and no user-level preference that
  holds across repos.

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
   that harness's entry (on T3 with no harness bound, the spawner's) and
   is checked against the host's catalog. A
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
- **`instances`** names, per harness, which T3 provider instance runs an
  issue thread (`t3_thread_launch`, the only way T3 launches issue work)
  whose bound harness (a harness line or the owner's direct choice)
  isn't the spawner's driver, whether its model came from a tier, a
  plain line or nowhere (a provider-alone launch still needs an
  instance). Delegates, generic units and helpers ignore it, as they
  ignore model lines today. This host lists three Claude instances, and
  without a choice `backends/t3.md`'s rows stop to ask the owner. The
  value must be an enabled instance of that driver that supports thread
  launches (delegate eligibility doesn't certify that), or the launch
  skips. The resolver prints `instance` only in that case. A
  launch on the spawner's own driver keeps the spawner's instance, and a
  launch with no bound harness keeps `backends/t3.md`'s rows as they are.
  With no `instances` key for the bound harness (or no file), the launch
  keeps `backends/t3.md`'s rows too, which ask the owner when the
  instance isn't clear; only a key that is present but invalid skips.
  A harness line, committed or not, already picks the provider today;
  `instances` only answers which of the owner's instances runs it, and
  the owner wrote that answer (decision 5 has the narrower alternative).
  `instances` never applies to reviews (see 2). Instance IDs are local
  to the host, which is fine for a per-user file.
- **Trust.** The file is accepted only as #514 accepts `reviews.json`: an
  absolute XDG path outside every checkout, a user-only directory and
  file, no symbolic links or shared ancestors. Otherwise it counts as an
  unreadable source and the report says so. A repository, issue, PR or
  briefing can never point to another file.
- **Missing versus unreadable or invalid.** No file is no source, and
  resolution carries on. A file that exists but can't be read (unsafe
  storage, or a sandbox that hides the home directory, as agy's
  sandboxed terminal does), or that fails validation, stops every launch
  in that run that can take a model, with a report, since launching
  without it would quietly ignore the owner's defaults (a role whose
  only model came from `roles` would silently inherit), and a partly
  valid table would leave it unclear whether `roles` switched source 5
  off. Only the local Antigravity runner, which takes no model, reports
  the problem and goes ahead, as model words never skip it today.
  Reviews fall back to today's routes with the same report (see 2). The
  resolver runs as the spawner's own unsandboxed command, and only a
  clean "no such file" on the path counts as missing: any other error,
  such as a sandbox's permission error that hides whether the file
  exists, counts as unreadable (see 5).
- **Validation** is whole-file and structural, before any host or
  catalog check: `version` is the number 1; `tiers` is a non-empty array
  of rows with unique names matching the tier pattern (see 5); each
  row's `entries` is an object keyed by known harnesses, each value an
  object with a `model` that is a non-empty string with no whitespace or
  control characters and an optional `options` object whose values are
  strings or booleans; `roles` keys are known roles or `"*"`, and its
  values are `default` or a tier this file defines; `instances` maps
  known harnesses to non-empty strings; no other keys anywhere.

**Source order for the model lines**, highest first, keeping
`launch-model.md`'s two passes (all role lines first, then plain lines):

0. on T3, the owner's direct choice in the request, which
   `backends/t3.md` already puts first (see below);
1. project memory (Claude spawners only, as today);
2. root `AGENTS.md` in the main checkout;
3. root `CLAUDE.md` and `.claude/CLAUDE.md` fallbacks;
4. **`tiers.json`'s `roles`** (new, read by every harness);
5. the Claude config root's user-level `CLAUDE.md` (Claude spawners only).

The shared file goes above Claude's user-level file so that every
harness resolves the same default. **When `tiers.json` has a `roles`
object, source 5's `Session model` lines take no part in resolution**,
in either pass. Otherwise a role line left in Claude's file would beat
`roles["*"]` in the role pass for a Claude spawner only, and the
harnesses would diverge. A Claude spawner still scans source 5 for
diagnostics: each `Session model` line skipped this way is named in the
report, and `check` mode (see 5) warns about them, so a role that
`roles` leaves out (say `epic-coordinator`) never loses its old line
without a word. Without `roles`, Claude's file stays a legacy source for
owners who haven't moved their lines.

Sources 1 and 5 are Claude's private config, so only a Claude spawner
reads them, for resolution or diagnostics. The resolver takes the
spawner's harness as an argument and never reads them for any other
(see 5). `launch-harness.sh`, which reads the `Session harness` lines
from the same sources, gains the same `--spawner` gate but **not** the
switch-off: `tiers.json` holds no harness setting, so its `roles` leave
every harness line where it is.

**The owner's direct choice** (source 0) is applied field by field by
the T3 caller before the lines, as `backends/t3.md` says now:

- a direct harness binds the harness, and the role's tier still expands
  for it; a direct provider instance binds its own driver as the
  harness, above any harness line, and stops the launch only if it
  conflicts with a direct harness or can't run threads;
- a direct model, a direct `tier:<name>` or a direct `default` wins the
  model passes and ends them (`default` meaning no model, as in a line);
  a direct model carries no tier options, and a malformed direct value
  stops the launch rather than falling through;
- direct options replace the resolved options whole, never merged, and
  are checked against the model that will run; with no model resolved
  and the launch on the spawner's provider, the caller passes the
  spawner's own verified instance and model with them, so the model
  checked is the model that runs; on another provider the caller asks
  for a model, as `backends/t3.md` requires for a provider-alone launch;
- a direct provider instance beats `instances` and the spawner's own
  instance.

**The harness when no line names one.** On standalone Claude Code that
is `claude`, as today, and `launch-model.md`'s harness rules still
apply before any tier expands (`codex` launches nothing, and a cloud
spawner launches nothing on `antigravity`). On T3, `launch-harness.sh
--spawner <h>` prints nothing when no line names a harness, or the
winning line says `default`, and reports it as unbound rather than as
`claude`, so an absent harness stays distinguishable from a configured
one. Its standalone note that `codex` has no backend is dropped under
`--spawner`, since T3 lists a Codex provider. Then:

- a tier value expands the spawner's own harness's entry (a Codex
  planner with no harness line expands the tier's `codex` entry, never a
  Claude one), and the launch stays on the spawner's provider;
- a plain model value keeps `backends/t3.md`'s model-only rows exactly
  as today;
- no model keeps the inherit row.

Without `--spawner`, the script keeps today's output (`claude` when
absent), so standalone callers don't change. On standalone Claude Code
the epic coordinator stays on Claude Code, as now. T3 launches no
coordinator work (`backends/t3.md`), so a coordinator role's tier
applies only to standalone launches.

**Repo sources stay in the checkout.** A repo source (root `AGENTS.md`,
the `CLAUDE.md` fallbacks) is read only when its path resolves inside
the checkout, and from a pinned commit only as a regular file, never a
symbolic link. Otherwise a committed link could point a Codex or
Antigravity spawner at another harness's private config, or at
`tiers.json` under a repo's name.

**Source order for the table itself.** A repo overrides tiers with one
`Model tiers:` line, read from the same repo sources as the model lines
(root `AGENTS.md`, then the `CLAUDE.md` fallbacks, in the main checkout):

```
Model tiers: [{"name":"standard","entries":{"claude":{"model":"claude-sonnet-5-5"}}}]
```

**A repo row may choose models, not options.** Committed text already
picks models through `Session model` lines. Options (effort,
`ultracode`) multiply a model's cost on top of that, and only the owner
adds them (see 3).

**Line errors and entry errors differ.** A `Model tiers:` value that
isn't a JSON array of objects, each with exactly a well-formed unique
`name` and an `entries` object keyed by known harnesses, is a malformed
line: it counts as absent with a report, and the next source's line can
win. `[]` is well-formed and changes nothing, though it still shadows
lower sources' lines. In a well-formed line, an entry value is `null`
(which removes the entry) or an object holding exactly a `model`. Any
other value, a key besides `model` (`options` included), or a `model`
that fails the table's own syntax (as in *Validation*) is refused alone
with a report: the line still wins, and the user's entry for that
harness stays. Host and
catalog checks come only after the overlay, on the entry that won, so a
repo model a host can't run skips the launch rather than reverting to
the owner's model.

A repo row overlays the user row of the same name **entry by entry**,
each named harness entry setting only the model:

- the same model as the user's entry keeps the user's options, so
  repeating a model can't clear an effort;
- a different model runs at the provider's defaults (on T3, with
  `options: {}`), and the report says the repo row changed the model and
  that no owner options apply to it (a decision for the owner below).
  Until Stage 2 shows that `options: {}` clears on a thread launch (see
  3), such a child may inherit the spawner's own options, which the
  owner set, never a repo's; the report says so;
- `null` removes the entry, and entries the row leaves out stay the
  user's.

So the example changes only what Claude spawners and Claude children
get, and a Codex planner in that repo keeps the user's `codex` entry. A
new name is appended after the user rows, and a repo can't reorder
ranks.

- **One source wins.** Like any other line, the highest source with a
  well-formed `Model tiers:` line supplies the overlay whole; lines are
  never merged across sources.
- **Project memory** may carry the line for a Claude spawner's private
  override, above `AGENTS.md`, under the same rules (no options), since
  sessions can write project memory too.
- **No user table, no overlay.** Without a valid `tiers.json`, which has
  at least one row, the line is ignored with a report, so a repo row
  never becomes a table, or the top review tier, on its own.
- Review selection reads `Model tiers:` with the same trust and pin as
  `Local review:` (see 2), not from the main checkout's working tree.

**Rejected.**

- *Root `AGENTS.md` only.* Every harness reads it, but a user default
  would have to be copied into every repo.
- *Project memory.* It lives under the Claude config root, which other
  harnesses may not read.
- *The Claude user-level `CLAUDE.md`.* Same problem: `backends/t3.md`
  forbids a Codex planner reading another harness's private config.
- *Inside #514's `reviews.json`.* That file holds grants behind a
  preview-and-confirm flow. Tiers are preferences that grant nothing, and
  editing them shouldn't need the grant ceremony or risk its data.
- *Replacing whole rows.* A repo row that names one harness would stop
  every other harness's launches with "no entry". Overlaying per entry
  avoids that.
- *Repo-set options* (an effort in a repo row). It would let committed
  text add a cost multiplier the owner never wrote.

## 2. Reviewers

**Recommendation: always the top tier**, overridable by a `Review tier:
<name>` line (sources below). Absent a valid table, nothing changes.
`Review tier: default` means no review tier (today's routes). A
`Review tier:` that is malformed, empty or names a tier no table defines
falls back to today's routes with a report, never to a lower source or
the top tier. Reviews fall
back where launches stop because a missing review leaves a gap the
report shows, while a launch on the wrong model does work nobody chose.

**Reviewer tiers cover automatic T3 routes only.** They apply under
`Local review:` absent, `auto` or `always`, never to an explicit list,
which keeps its local CLI routes, pinned or not, exactly as today. A
tier's harness key maps to a T3 driver (`claude` to `claudeAgent`,
`codex` to `codex`, `antigravity` to `antigravity`). Local CLI routes
keep today's selection: they have no options field, and passing
`reasoningEffort` to a CLI flag would mean translating an option, which
3 rules out.

**The tier filters routes; it never reorders them.** `Review routes:`
stays the preference order across adapters and instances. For a family
with at least one T3 route that matches one of the tier's entries of
that family on driver, model and options, the T3 routes that don't
match drop out. Every route keeps its own place and CLI routes are
untouched, so a CLI route listed ahead of the matching T3 route still
wins, as the owner's order says. The selector then picks the first
eligible route as it does today. A route counts as matching only if
it is eligible on its own: granted, offered by this host and current in
its catalog. A stale or ungranted entry is no match, so it filters
nothing. So two matching routes on
different instances aren't ambiguous: the earlier one wins, and
ambiguity stays what the profile calls it now, an account binding that
can't be resolved. Antigravity can run Claude models, so an entry's
family comes from its model ID (or #511's `canonicalModel` for an
opaque ID), never from its harness key. A #514 private choice keeps the
place #514 gives it and isn't filtered, since the owner made it for
this repository.

Filtering can move a family off the account the owner listed first:
when an earlier T3 route on one account doesn't match the tier and a
later one on another account does, the later one runs. That is the
tier doing its job, but it overrides the order's account preference,
so it is a decision for the owner (9); the alternative filters only
within the first-listed account of each family.

Tiers propose, they never authorize:

- `Local review: off` still spends nothing.
- A route with no `options` grants the model at the provider's defaults
  only, so an entry with options matches only a route that lists the
  same options. Today's `Review routes:` entries have no `options`
  field. #511 adds one for T3 routes, which is why reviewer tiers wait
  for it (see 8).
- When a family has T3 routes but none matches the tier, nothing is
  filtered: the selector uses that family's routes as it would today,
  and the report names the missing or ungranted entry. A family with no
  T3 route is outside the tier, with no report. It never adds a grant to
  fit the tier. (This
  fallback is a decision for the owner; the alternative is to leave
  that family uncovered.)
- **Where the review lines come from.** `Review tier:` and `Model
  tiers:` are read like `Local review:`, but project memory only by a
  Claude caller, as for launches. A Codex or Antigravity caller reads
  only the committed instructions on the pinned landing branch, and the
  report says project memory wasn't read.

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
- *A separate review key in `tiers.json`.* Row order already says which
  tier reviews use; a key can come later if the owner wants reviews
  off the top row by default.

## 3. Entries carry options

**Recommendation.** An entry's `options` are written in the provider's
own option names and values (`effort`, `reasoningEffort`,
`thought_level`). There is no portable "effort" scale to translate.

- The owner wrote the user-level table, so an option in one of its
  entries counts as the owner asking for it, whichever source named the
  tier: the owner's tiers are a menu, and a repo's `Session model` line
  may pick any item on it for any role, options included. An owner who
  wants a costly tier kept from repos can only leave it out of the
  table, which also takes it away from `roles` and, if it was the top
  row, from reviews. That cost is the case for the alternative: honor
  a tier's options only when an owner source, `roles` or a direct
  choice, named it. (This is a decision for the owner.)
  `backends/t3.md`'s rule ("options only when the user asked") gains
  that one source. Options in a repo row don't count and are refused
  (see 1).
- **T3 thread launch** (the only T3 path for issue work):
  `modelSelection: {instanceId, model, options}`. A tier entry with no
  options passes `options: {}`, meant to clear inherited settings; a
  plain model line with no direct options keeps today's behavior and
  passes none. Reviews, in 2b, pass `target.options` on their
  delegates, which the delegate tool documents `{}` as clearing. Whether
  `modelSelection.options: {}` clears on a thread launch is
  unverified, and Stage 2 settles it only from the tool's schema and
  docs, since live launches are out of scope. If they don't say, such a
  launch still goes ahead, and its report says the child may inherit the
  spawner's options, as a local launch without `--effort` reports below.
- **Local Claude Code:** the `effort` option becomes `--effort "<value>"`
  right after `--model`. No other option is passed locally. An entry
  with no options passes no `--effort`, and the child runs at whatever
  the CLI would use otherwise, which may come from the user's settings
  or environment rather than the model's default. The CLI has no way to
  clear that, so the report says the effort wasn't set, and Stage 2
  checks it beside the `--bg` question in 4.
- **Cloud:** `create_session` has no documented effort field.
- Before any launch, every option key must appear in the catalog's
  options for that exact model and the value, string or boolean, in its
  values (on local, the CLI's `--effort` list). Otherwise the launch is
  skipped with a report naming the tier, harness, key and value. An
  option is never
  dropped and a value never rounded to a neighbor, because the result
  would be a tier nobody defined.
- So a cloud launch of an entry with options skips. A tier has one
  `claude` entry for local and cloud alike, so dropping its options for
  cloud drops them locally too; an owner who wants both can add a
  second tier without options for cloud use. (This is a decision for
  the owner; the alternative is to drop options on cloud with a report.)
- A cloud session usually has no `tiers.json`, since it lives in this
  machine's home directory. There a committed `tier:<name>` line names
  an undefined tier and stops that role's launches, so a repo that wants
  cloud launches keeps plain model lines, or relies on the owner's
  table only where it exists.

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
  It doesn't expand tiers at all (the script's no-expand mode, see 5):
  a tier line that would have applied is named in the report as
  ignored, exactly as a `Session model` line is now, and neither its
  `antigravity` entry, present or not, nor a tier problem (an undefined
  tier, an invalid `tiers.json`) skips the launch. A tier's
  `antigravity` entry applies only on T3.
- **A resume** still passes no model or effort. The session keeps what it
  was launched with.

**Unverified.** Whether `claude --bg` accepts `--effort` and keeps it
across a resume. Stage 2 must show this from the CLI's own help or
source before relying on it, since a live probe is out of scope. If
those don't show it, local launches of an entry with options skip, as
cloud does, until the owner verifies it.

## 5. Syntax and validation

**Recommendation.**

- A value starting `tier:` is a tier, and `<name>` must match
  `^[a-z][a-z0-9-]{0,31}$`; `default` keeps its meaning and can't name a
  tier. Any other value is a model, checked as today for the host: the
  existing pattern `^[A-Za-z0-9][A-Za-z0-9._-]*(\[[A-Za-z0-9]+\])?$` on
  standalone Claude Code, local and cloud alike, and on T3 any ID with
  no whitespace or control characters (`/` and `:` included), since
  `backends/t3.md` makes the catalog the check there.
- A `tier:` value that fails the name pattern (`tier:default`,
  `tier:Standard`) has tier intent, like an undefined tier below, so it
  stops that role's launches with a report. A malformed model value
  counts as absent, as today: skipped, named in the report, resolution
  carries on.
- A well-formed tier that no table defines is a typo with a clear
  intent, so falling through to a lower line would quietly run another
  model. It stops that role's launches with a report.
- Role-before-plain and `default` work unchanged, since a tier value is
  just another value in the same passes.
- **Resolved values.** Table fields are read by `jq` from the file,
  never interpolated. On T3 the model ID and options go as JSON values
  and must match the catalog exactly, option keys included. Only values
  that reach a shell or a launch field off T3 get the standalone
  patterns: a local `--model` or a cloud `"model"` passes the model
  pattern above again after expansion, and a local `--effort` value
  must match `^[A-Za-z0-9._-]+$` and the CLI's list.
- **One script, `scripts/launch-model.sh`**, like `launch-harness.sh`:
  one JSON object on stdout, the report lines on stderr. Stage 2 settles
  its flags; the design fixes what it decides:
  - **Inputs.** The role; the spawner's harness (required) and the
    host (`t3`, `local` or `cloud`), since the value rules and option
    passing differ per host; on T3, the spawner's own verified instance
    and model; the bound child harness, if any; the owner's
    direct choice; the sources, with the repo read from a checkout's
    working tree or, for reviews, a pinned commit in that checkout; and
    on T3 a catalog file the caller writes from
    `orchestrator_capabilities`, so the catalog checks live in the
    script and are tested offline. When the file came from the short
    list and lacks the resolved model, tier or plain, the script asks
    for a lookup (`{"lookup":{"harness":…,"model":…}}`, naming the
    harness the model will run on, the spawner's when none is bound)
    instead of skipping; the
    caller runs `search` for it and calls again, and only a model the
    full catalog lacks skips as stale. Only with a Claude spawner does it
    read sources 1 and 5, and it refuses their paths for any other.
  - **Launch output.** `model` (`null` for none), `tier`, `instance`
    whenever it applies (see 1, with or without a model), and `options`
    whenever there is anything to pass: a tier entry's (`{}` when it has
    none) or the owner's direct options. It is absent only for a plain
    or absent model with no direct options, which passes nothing, as
    today. `{"skip":"<reason>"}` skips, and `{"ask":"<reason>"}` stops
    for the owner where `backends/t3.md` asks today (an instance it can't
    pick, options with no model on another provider).
    A no-expand mode prints the winning value as ignored, for the local
    foreign launch in 4, and never stops on a tier problem.
  - **Review output.** A review mode prints the effective review tier's
    name and all its entries after the overlay, or the reason it fell
    back to today's routes. The family filter itself stays in the
    profile's selector (see 2).
  - **`check` mode** validates `tiers.json` and every `Session model`,
    `Model tiers:` and `Review tier:` line the given spawner may read
    (Claude by default, since the owner runs it in a terminal). It exits
    0 with warnings (such as source 5 lines that `roles` switched off), 1
    on errors, 2 on a usage error.
  - **Portability.** Bash 3.2 plus `jq`, so any harness can run it,
    except the storage check: telling a denied read from a missing file
    and checking ownership, modes and links needs `lstat` and `errno`, so
    that check runs `python3 -I`, reusing #514's helper where it has
    merged (see 8).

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
has `roles`, the old lines in Claude's `CLAUDE.md` stop affecting
resolution (see 1), so the owner can remove them at leisure. Changing live config is the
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
- `launch-model.sh check` (see 5) validates the table and every
  source's lines offline, for the owner to run after editing.
- Reviews report a stale review-tier entry the same way. It is no
  match, so its family's routes stay unfiltered, as in 2.

**Rejected.** *Auto-updating the table to the newest model of a family.*
That substitutes a model, which the launch rules forbid.

## 8. Relation to open work

**#511 (PR for #509), review model identity.** Launches don't need it.
Reviewers do, in three places:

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
- A tier entry matches a #514 grant (or a `Review routes:` entry) on
  driver, model and options, and the grant it matches supplies the
  provider instance and account (see 2).

**So Stage 2 splits:**

- **2a, launches.** `launch-model.sh`, `launch-model.md`, the T3, local
  and cloud backends, `AGENTS.md` docs, tests. It depends on neither PR.
  If #514 hasn't merged, 2a carries a minimal copy of the private-file
  check and a follow-up to share it.
- **2b, reviewers.** The default profile's *Local reviewer*, the
  `Review tier:` line, the script's review mode, `review-families.jq`
  input. It starts after #511
  and #514 merge, and builds on their formats rather than racing them.

## Out of scope

Choosing a launch's provider (harness lines keep that), new provider
grants, provider instance pins inside individual entries (the
per-harness `instances` default is in), live configuration changes, and
live launches to test resolution.

## Tests for Stage 2

Offline and stubbed, like `test-launch-harness.sh`, under bash 3.2: one
case per rule above for both scripts, with a stubbed catalog and a
temporary repository for the pinned-commit reads. No live launches.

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
   the three Claude instances to use, whatever source bound the harness
   (recommended), or only when the owner's direct choice bound it.
6. Splitting Stage 2 into launches now and reviewers after #511 and #514.
7. A repo row that changes a tier's model: run the new model at the
   provider's defaults with a report (recommended), or refuse a repo
   model change for any entry the owner gave options.
8. A repo line naming one of the owner's tiers: the tier's options
   apply, the table being a menu (recommended), or only when an owner
   source named the tier.
9. A review tier that matches only a later-listed account's T3 route:
   filter to it, moving the family off the first-listed account
   (recommended), or filter only within the first-listed account.
