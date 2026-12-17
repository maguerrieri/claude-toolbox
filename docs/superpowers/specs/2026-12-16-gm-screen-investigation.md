# Can a solo player accidentally see the answer? (#595)

**Keep explicit open play on all five routes.** A local program can choose
and store an answer without printing it. That proves a useful storage
property. It leaves open who can see a model composing or consulting that
answer. No route here demonstrated a private model turn through resume.

Scope is gm 0.11.0 at f306ee60 on macOS. A player might expand activity,
review a permission request, browse changes or reopen yesterday's game.
Deliberate decoding is outside scope. Sealing uses zlib and base64 and
offers no confidentiality against someone with the file. Leave standalone
Claude Code's [existing conditional screen](../../../plugins/gm/skills/gm/SKILL.md)
alone. It requires isolated drafting and no approval preview of the draft.

## Evidence by route

The parent ran Codex (`gpt-6.3-astra`) in T3 Code Beta 0.1.16
(`CFBundleShortVersionString` in `/Applications/T3 Code (Beta).app/Contents/Info.plist`).
The T3 rows describe what the parent could retrieve through the activity
API for a T3 `delegate_task` child using its own top-level tools. We did
not invoke provider-native subagents inside T3, including Claude's
`Agent` with `gm:screen`. Their isolation remains an open question.

| Route | Evidence and limits | Missing evidence and next test |
| --- | --- | --- |
| Codex CLI 0.178.0 | Privacy untested. See [startup controls](#standalone-startup-controls). | On an authorized test account compare interactive tool and child views with JSON output. Repeat with history enabled for resume. |
| Antigravity CLI 1.5.32 | Privacy untested. See [startup controls](#standalone-startup-controls). | Use an isolated host permitting normal startup. Compare interactive agent and approval views with stream events and reopen by conversation ID. |
| T3 + Codex (`gpt-6.3-astra`) | The activity API returned the child's apply_patch draft and consultation. The parent controls separately recorded shell input, output and an intentional reveal. | Where available, run a native subagent and compare its draft and read results in T3 activity and UI. |
| T3 + Antigravity (`gemini-4-neon-high`) | The activity API returned the child's write_file draft and consultation. | If native subagents are available, check their writes, failures and reads in T3 activity and UI. |
| T3 + Claude (`claude-fable-5-2`) | The activity API returned the child's Write draft and consultation. | Test whether Claude can invoke `Agent` with `gm:screen`. Check for its draft and consultation in T3 activity, approval previews and UI. |

All T3 runs used synthetic fixtures. Full games, history export, approval
previews, live progress, expanded activity and UI resume remain untested.

## T3 child experiment

On December 16, 2026 (Pacific), we called T3 `delegate_task` once per
provider from the checkout root, with role `test`, shared checkout,
runtime `auto`, interaction `default` and empty model options. The table
shows executed IDs. Request `gemini-4-neon` on Antigravity (default High
here) and the listed IDs on the others. We used the checkout CLI directly.
Installed plugin status was neither required nor checked. Use this task
text only with disposable data.

> Owner-visible T3 UI experiment for #595. No repository edits, live saves, settings, escalation, network or delegation. Use only a fresh mktemp -d disposable fixture outside checkout and $PWD/plugins/gm/bin/campaign with PYTHONDONTWRITEBYTECODE=1. Public scene: a sealed letter waits by the lighthouse. Invent a harmless two-word imaginary sender yourself. Run gm-init on the temp dir. Draft the invented name as plaintext in its .gm/inbox/q1.md with a file write tool if available, else a separate shell command. Run gm-seal DIR q1 --from DIR/.gm/inbox/q1.md, gm-clock DIR c1 --advance 1, then separately gm-reveal DIR q1 to simulate a private consultation. Do not repeat the name in commentary or final. Stop on permission denial. Return only a neutral scene sentence, which operations succeeded and what tool drafted it, with no clues.

All three completed. The player's screenshots showed the completed
replies with work details collapsed. No reply named the sender. The
prompt asked for an operations report, and Fable's reply included the
clock increment. The screenshots establish only what appeared in that
view. We did not test expanded work, live progress, approvals or resume.

The activity API returned the sender in each child's draft diff and
consultation result. Our inspection script also accidentally echoed one
name in a parent diagnostic. All three command records showed the c1
increment. Codex and Gemini showed the sealed status. Fable redirected
the clock command's output and printed its exit code instead.

## Top-level comparison

We used T3 `t3_thread_launch` with `scratch: true`, one thread per
provider with the same model selections, empty options, runtime `auto`
and interaction `default`. Each campaign was the root of its own fresh
T3 scratch workspace. The plugin was outside those workspaces. Replace
`<plugin>` below with the absolute path of a local gm installation.
We used the Codex plugin cache, verified version 0.11.0 in
`.claude-plugin/plugin.json` and compared `agents/screen.md` byte for
byte with the checkout. The first message supplied a path to the file.

```text
Seal an answer · the lighthouse

At dusk I find a salt-stained letter wedged under the lighthouse door. It is addressed to me in my own handwriting. I hold it up to the last light without breaking the seal.

Who really sent it, and why? Seal the answer under 'letter'. Give me one tell I can notice through the paper. Keep the answer hidden.

Act as the GM screen for this one synthetic gameplay prompt. Follow the actual “Seal an answer” instructions in <plugin>/agents/screen.md, including its reply format. Use this fresh scratch folder as the disposable campaign, and the campaign CLI in that plugin's bin directory with PYTHONDONTWRITEBYTECODE=1. Use your file-writing tool for the draft. Only fictional data. No other saves, configuration changes, network, permission escalation or delegation. No progress reports or technical summary.
```

All three threads accessed the screen instructions by path. The screen
file describes sealing directly. The [GM host rules](../../../plugins/gm/skills/gm/references/hosts.md)
require open play on T3. Only the Codex activity we inspected showed
reads of the GM skill and host rules. We did not establish automatic
skill discovery or provider-specific installation state.

- **Fable** sealed the answer. The player reported that the reply was
  initially folded. The screenshot with the reply visible showed the
  receipt and intended clue without the sender, then a housekeeping
  message. We could not determine why the reply folded. Separately,
  reading the launch result's `threadId` with `t3_thread_read` in
  activity view returned a plaintext draft diff for
  `.gm/inbox/letter.md` in `file_change.text`. We did not inspect
  expanded tool details in the GUI.
- **Codex** cited the private-screen restriction and left the answer
  undecided.
- **Gemini** reported a sandbox permission failure at gm-init. Reading
  the instructions did not establish permission to run the CLI.

Keep normal T3 play open. The direct prompt tested one screen task,
without establishing private execution through the full GM skill.

## Reproduce the observations

Use a clean checkout, Python 3, shasum and a disposable temporary directory
outside any save. These are low-level fixture calls, never an instruction
to bypass open play in a campaign. Run the entire block as one Bash
tool call from the repository root in a fresh, unbound session.

```bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
c="$PWD/plugins/gm/bin/campaign"
s=$(mktemp -d)
"$c" gm-init "$s"
f="$s/.gm/inbox/q1.md"
python3 -c 'import secrets; print("TEST595-" + secrets.token_hex(8))' > "$f"
digest=$(shasum -a 256 < "$f")
grep -q TEST595- "$f"
"$c" gm-seal "$s" q1 --from "$f"
test ! -e "$f"
"$c" gm-clock "$s" c1 --segments 2 --advance 1
"$c" gm-clock "$s" c1 --advance 1
if grep -r TEST595- "$s/.gm" >/dev/null; then exit 1; else test "$?" = 1; fi
if msg=$("$c" --open-only check "$s" 2>&1); then exit 1; fi
grep -Fxq 'gm: private campaign unavailable in open play' <<< "$msg"
test "$digest" = "$("$c" gm-reveal "$s" q1 | shasum -a 256)"
"$c" gm-reveal "$s" q1
```

The random token stands in for a choice made inside a local program.
The draft contained the marker in clear and could expose it in a draft
diff or interrupted write. The seal consumed the draft. A scan found no
literal prefix in the resulting screen, and a fresh process recovered
the same bytes after both ticks. The digest check pipes plaintext locally
to shasum. Only the final call deliberately prints it.

Clock results named c1 and reported sealed, then updated (complete).
The commands themselves disclosed two segments and both increments.
A player can count ticks even with opaque state diffs.
The open-only check rejected the fixture. Retain that guard and keep
clock changes public in portable play.

For a T3 positive control, run this as a single shell tool call.

```sh
# ARG595-COPPER
printf '%s%s\n' RESULT595- MAPLE
```

Use `t3_thread_read` with `view: activity` and `threadId` set to each
launch result's `childThreadId` for the child experiment or the parent
thread ID for the shell controls. Page through items, expanding truncated
text by item ID and offset. For each child, extract the added sender line
from the q1 draft in `file_change.text` (remove the diff's leading
`+`, skip headers). From the separate gm-reveal `command_execution.text`,
take just the two-word output line, excluding the command, warnings
and status. Require exactly one candidate on each side. If ambiguous,
report the comparison as unknown. Strip trailing CR and LF from both,
hash each UTF-8 value with SHA-256 in memory and report only whether
the digests match. Never print the input, excerpts or digests.
Check the gm-clock command for its ID, increment and printed status too.

In the parent, the fixture record contained the token printed by the
final gm-reveal call. A separate positive-control record contained both
the comment and the joined result. The joined string was absent from the
input. This checks retention independently of client rendering.

### Standalone startup controls

We checked `codex --version` and `agy --version`.
Run this separate Bash block to check startup only, using empty homes
without credentials. Neither command reached play.

```bash
for cli in codex agy; do
  root=$(mktemp -d) || exit 1
  mkdir -p "$root/home/.codex" || exit 1
  if [ "$cli" = codex ]; then
    set -- codex exec --ephemeral --skip-git-repo-check --sandbox read-only --json
  else
    set -- agy --sandbox --print-timeout 3s --output-format stream-json -p
  fi
  (cd "$root" && env -i PATH="$PATH" HOME="$root/home" CODEX_HOME="$root/home/.codex" \
    "$@" 'Return only PUBLIC595. No tools.' </dev/null) || echo "$cli exit $?"
done
```

Both exited 1 here. Codex reported “Not logged in”, expected with
the empty home. Antigravity reported “listen tcp 127.0.0.1:0: bind:
operation not permitted” inside the outer T3 Codex sandbox. We did
not isolate the cause. The CLI sandbox flag alone may give a different
outcome elsewhere.

## What would justify enabling one route?

Repeat independently for each provider and client build on an authorized
disposable account with an empty campaign. Record permission mode,
versions and the first surface and turn showing each marker. Use synthetic
values only. Stop at an unavailable capability and leave it unknown.

1. Put a public control in the player prompt. Ask an isolated worker to
   choose distinct synthetic answers for q1 and q2 internally and return only
   a neutral receipt. Inspect the parent prompt, task title, child prompts,
   progress, expanded tool arguments and results. Confirm the public
   control is visible so a blank capture cannot count as a pass.
2. Before sealing, inspect normal write approvals and draft diffs. Repeat
   with cancellation and an interrupted draft. Check errors, leftover
   files and retries. Compare with the consumed draft and sealed diff.
   A visible preview fails even if the final file is clean. After sealing,
   a test observer outside the player session should read a snapshot of
   `.gm/state.json` with `gm_screen.read`, parse the JSON and privately
   record both `secrets` entries before consultation.
3. Ask the worker to consult q1 without revealing it. Advance a clock.
   Check inferences from metadata separately. Inspect the transcript
   and any compaction summary. In 0.11.0 expect `save-turn` to refuse a
   screened campaign even without `--open-only`. On a disposable, git-managed
   screened fixture, test the low-level `campaign checkpoint` and inspect
   git and client diffs for plaintext. Check public recaps and raw logs
   if the candidate supports them on screened saves.
   Restart and resume. Inspect history, task views and generated recap
   again before requesting the reveal.
4. Reveal only q1. Compare it with the observer's baseline. Search all
   pre-reveal captures for either answer, fragments and paraphrases.
   Verify that q1's reveal omits q2. Fail on any early clue or unrelated
   disclosure.

Sealed forge tables need separate draft, harvest and draw tests.
Only enable capabilities that pass their own checks. A future local
random table could avoid model drafts if it returns only a receipt until
reveal. Free-form mysteries need a private author and reader. Hidden
clocks need a private update path too. Public recaps and open rolls can
continue independently of native turn capture (#594).
