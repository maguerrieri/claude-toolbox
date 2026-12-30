# gm — solo RPG game master

A system-agnostic, persona-driven solo tabletop-RPG game master for Claude Code, Codex and Antigravity. Bring a system (or none); `gm` runs the world, the oracle, and true dice, narrates in the voice you pick, and keeps a durable, git-versioned campaign in *your* space.

## Open play

Use the same campaign folder and one writer at a time. Starforged and
Ironsworn keep their clocks and vows in public view. For generic, agree
to play openly and leave hidden answers undecided until a public roll.
If the campaign has private material, stay in a private-capable session.
Sealing obscures text on disk and provides no encryption.

| Host | Entry | Capture | Private GM work |
| --- | --- | --- | --- |
| Standalone Claude Code with plugin | `/gm:play /absolute/save` | Bound Stop and SessionEnd hooks | Only with isolated gm:screen and no draft previews |
| Codex | Select `gm:gm`, ask for `play /absolute/save` | Explicit public recap | Disabled |
| Antigravity | Ask the installed `gm` skill for `play /absolute/save` | Explicit public recap | Disabled |
| T3, any provider | Use the provider's skill or the file below | Explicit public recap | Disabled |

From a toolbox checkout with Git and Python 3, use the commands for your host.
Keep Antigravity installs separate from accounts reserved for local reviews.

```sh
# Codex
codex plugin marketplace add "$PWD"
codex plugin add gm@maguerrieri-toolbox

# Antigravity
agy plugin install "$PWD/plugins/gm"
```

Start a fresh conversation. If discovery is unavailable, including on T3,
give the agent read access to the **whole** plugin and ask it to read
`/absolute/path/to/plugins/gm/skills/gm/SKILL.md` and follow the open-play
route. Use a folder it can write outside the plugin. For example, ask
“Use gm to new-campaign Starforged in /absolute/save” or “Use gm to
oracle likely: Is the beacon still active?” All eight operations under
**Play** below work by name without the slash prefix. Forge is public only.

Open play has no verified transcript hook. Before play the GM announces
the limit and during play saves a short public recap with each outcome.
If interrupted, ask to resume from the same directory. Check the last
entry and sheet together and say “save turn” for a missing recap. You
can also run this yourself with a unique UTC key and the public outcome.
Reuse the same key and text on retry. A managed campaign gets a Git
checkpoint.

```sh
gm_root=/absolute/path/to/plugins/gm
save=/absolute/save
printf '%s\n' 'Finch hailed the beacon. The station answered.' |
  "$gm_root/bin/campaign" --open-only save-turn "$save" 20261215-120001
"$gm_root/bin/campaign" --open-only unwrapped "$save"
```

The [host instructions](skills/gm/references/hosts.md) describe dispatch
and privacy limits. The guard rejects existing screens and managed screen
history. A folder alias resolves to its real save. Keep state files and
tables directly in the campaign. Open play refuses links inside the save
and rewind targets containing links. It cannot hide anything typed in a prompt or enforce tool isolation.

Standalone Claude Code can still use its private screen when autosave is
unavailable, subject to the preview requirements below. In that case use
`/gm:wrap` before leaving. Start a fresh, unbound session for open play.

### Reproduce the smoke test

From the toolbox root run `uvx pytest plugins/gm/tests/test_portable.py -q`.
With all three CLIs on PATH, prefix that command with `GM_HOST_SMOKE=1`.
It installs copies under a temporary home, checks discovery and runs the
bundled tools from outside the plugin. Codex's copy starts a disposable
Starforged save, rolls an action and oracle and logs a turn. Antigravity's
copy retries after a simulated interruption, checks continuity and wraps.
Claude Code's copy checks for leftover play. Tested with Codex 0.177.4,
Antigravity 1.5.31 and Claude Code 2.1.348. These are CLI checks. The
autosave suite feeds simulated hook events. Signed-in play and live T3
capture or secrecy have not been verified.

For a live check use a new disposable directory. Start Starforged, pick
a persona and character, make a move and ask an oracle question. Close
before wrap. Resume in another host and check the same sheet, voice,
recap and checkpoint history. Ask for a secret forge on the open host and
expect refusal before any generation or tool call. Wrap once and confirm
`unwrapped` is empty. Never use a real secret as a test marker.

## Install on Claude Code

```sh
claude plugin marketplace add maguerrieri/claude-toolbox
claude plugin install gm@maguerrieri-toolbox
```

Enable the plugin from the `maguerrieri-toolbox` marketplace, then allowlist the bundled CLIs so play never prompts — add this to **your own** Claude Code settings (`~/.claude/settings.json`, or the project's `.claude/settings.json`):

```json
{ "permissions": { "allow": ["Bash(roll:*)", "Bash(campaign:*)", "Bash(forge:*)"] } }
```

(The plugin puts its `bin/` on `PATH` when enabled. The allowlist is required — a plugin can't grant its own Bash permissions.)

If you play in a permission mode that asks before file writes, also allow the `gm:screen` subagent's drafts, or the approval prompt previews the very secret it's sealing. For campaigns under `~/rpg/`: `"Edit(~/rpg/*/.gm/**)"` (an `Edit` rule covers the Write tool too; adjust the path to your saves).

**Optional: turn off the Bash edit-diff view for game sessions.** Claude Code shows a diff of every file a Bash command changes. The GM screen doesn't rely on hiding it (everything under `.gm/` is sealed on disk, so the diff shows noise), but if you'd rather not see it: `"bashEditDiffEnabled": false` in your user settings (`~/.claude/settings.json`), or `claude --settings '{"bashEditDiffEnabled": false}'` for just the game session. The plugin can't set it for you: a plugin's own settings only apply `agent` and `subagentStatusLine`, and the key is user- or managed-scope only, so a project's `.claude/settings.json` can't either.

## Play

New campaigns default to the current repository root. Pick
another directory or use `campaign init <dir> --defer` for a shared vault.
Repository subfolders defer automatically. Initialization refuses tracked or
staged project files at campaign paths. Check for unrelated untracked files
before scaffolding. Checkpoints follow the current branch and refuse a
detached HEAD. Switching to a branch without the marker disables automatic
commits. Switch back to the campaign branch before resuming play.

Checkpoints and rewinds touch
only campaign paths listed in the state schema. This also applies to
older campaigns. Commit extra notes or artwork yourself. Git hooks still
run, and ignored save files block a checkpoint until you adjust the rules.
Backup pushes the entire current branch, including unrelated committed history.

These are the standalone Claude Code commands. For open play apply the limits above.

- `/gm:new-campaign` — pick a **system**, choose a saves folder, then bring your own premise or say *surprise me* to have it rolled from the oracle; asks your lines & veils; sets up the world + a character (following the system's own truths and creation steps when it ships them, as Starforged does); uses the current Git root by default, creates a repository for a fresh folder or defers Git on request. The persona starts as `house`; change `persona:` in the campaign's `campaign.md` to switch voices (the save's commit identity stays the one `campaign init` set).
- `/gm:play` — start or continue a session. It turns on **autosave**: after every turn, the plugin's Stop hook appends your prompt and the GM's narration to the campaign's `log/raw/` and checkpoints it — no `/gm:wrap` needed to keep the play record.
- `/gm:wrap` — end a session (summarizes the raw log into the session log + recap, checkpoints the save).
- `/gm:oracle` — a quick yes/no or inspiration pull, rolled on the system's own oracle (generic's yes/no table; Ironsworn's and Starforged's Ask the Oracle odds).
- `/gm:forge` — bulk-ideate a diverse pool via `generate` into a rollable table; converge-and-seal a canonical secret behind the screen.
- `/gm:checkpoint` · `/gm:rewind` · `/gm:backup` — save-state the campaign (and undo a bad turn).

## Systems (adapters)

Declarative data that composes via `extends:`. Shipped:
- **generic** — a Mythic-style yes/no + meaning oracle; bring any rules.
- **ironsworn** / **starforged** — the Ironsworn family (action roll, vows, progress, momentum) over a shared **ironsworn-core** base. `ironsworn` is a condensed sample of its SRD. `starforged` ships the **full Starforged SRD** (every move, asset, oracle table, setting truth and sample NPC, plus the rulebook's character and sector creation steps), generated from [Datasworn](https://github.com/rsek/datasworn) by `tools/datasworn-import` at a pinned ref. (Content by Shawn Tomkin: the SRDs are CC BY 4.0, the rulebook's launch procedures CC BY-NC-SA 4.0. See `NOTICE`.)

Add your own: an adapter is a folder (`adapter.md` + `oracles/` + a sheet) — see `skills/gm/references/adapter-contract.md`; `bin/validate-adapter` lints them.

## Personas (voice)

Orthogonal to systems — any persona runs any game. Shipped: **house** (default), **grognard**, **thirsty-sword-lesbians**, **chronicler**. A persona shapes voice only, never numbers (`skills/gm/references/persona-contract.md`). Per-persona commit avatars are wired via `identity/` (follow-on infra).

## Dice

`bin/roll` is true-RNG (Python `secrets`), stdlib-only:

```
roll 2d6+1
roll 4d6kh3                 # keep highest 3
roll 1d20 --adv             # advantage
roll 3d6!                   # exploding
roll ironsworn-action --stat 2 --adds 1
roll ironsworn-progress --boxes 7
roll table <plugin>/adapters/generic/oracles/yes-no.md   # generic's yes/no; each system names its own
roll table <campaign>/tables/rumors.md   # campaign table (hand-authored or forged)
```

## How it's built

- **Core** (`skills/gm/`) — the play loop + Rule 0 ("never improvise numbers"); system-agnostic.
- **Adapters** (`adapters/`) — a game's rules as data, composing via `extends:`.
- **Personas** (`personas/`) — the GM's voice, orthogonal to the system.
- **Dice** (`bin/roll`) + **campaign git** (`bin/campaign`) — the things an LLM can't fake: true randomness and durable, versioned state. `lib/gm_screen.py` is their shared seal/unseal for `.gm/`.
- **Your saves** — git-versioned markdown in your own directory, never in the plugin. Ready-to-play example: `examples/embervale/` (a demo to play; new campaigns never read it or copy from it).
- **Autosave** (`hooks/hooks.json`) — a session bound to a campaign (`campaign bind`, run by `/gm:play` and `/gm:new-campaign`) gets each turn's dialogue appended to `log/raw/<date>-<session>.md` and committed, so the play history lives in the campaign rather than in Claude Code's transcripts (deleted after 30 days by default). Text only — tool calls and their output never reach it, so the GM screen holds. Unbound sessions are untouched. If Git rejects a checkpoint or ignores a save, the Stop hook warns you. Check `autosave.log` in the plugin's data directory for details, fix the cause and run `/gm:checkpoint`.
- **Forge** — bulk-ideate a diverse pool via `generate` into a rollable table; converge-and-seal a canonical secret behind the screen.
- **The GM screen** — for systems that want one (`visibility: gm`, e.g. generic), hidden state lives in a `.gm/` dir that is sealed on disk (zlib + base64: noise to a glance, not encryption), so Claude Code's diff of a changed file shows nothing a solo player could read. Anything whose text is a secret (a sealed forge's table, a mystery's answer) is composed and sealed by the **`gm:screen` subagent** (`agents/screen.md`), never in the GM's own transcript; hidden clocks tick through `bin/campaign gm-clock`. An older campaign's plaintext `.gm/` is sealed by the plugin's hooks right after `/gm:play` binds it, out of the player's view. Player-facing systems (Ironsworn) keep everything in the open.

Full design spec lives in the repo's `docs/superpowers/specs/`.
