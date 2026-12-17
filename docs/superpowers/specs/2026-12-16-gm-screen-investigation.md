# Can a solo player accidentally see the answer? (#595)

**Keep explicit open play on all five routes.** A local program can choose
and store an answer without printing it. That proves a useful storage
property. It leaves open who can see a model composing or consulting that
answer. No route here demonstrated a private model turn through resume.

Scope is gm 0.11.0 at f306ee60 on macOS. A player might expand activity,
review a permission request, browse changes or reopen yesterday's game.
Deliberate decoding is outside scope. Sealing uses zlib and base64 and
offers no confidentiality against someone with the file. Leave standalone
Claude Code's [existing conditional screen](../../../plugins/gm/agents/screen.md)
alone. It requires isolated drafting and no approval preview of the draft.
T3 adds another observer even when the provider is Claude.

## Evidence by route

Live means executed here. A blocked startup says nothing about privacy
after login. Unknown includes every surface for which we lack a direct
observation. The installed T3 Code Beta app reports 0.1.16. Provider
inventory identifies available models only, without establishing the
backend build or how a client renders events.

| Route | Live observation | Missing evidence and next test |
| --- | --- | --- |
| Codex CLI 0.178.0 | Ephemeral JSON run stopped at “Not logged in” with a disposable home. | On an authorized test account compare interactive tool and child views with JSON output. Repeat with history enabled for resume. |
| Antigravity CLI 1.5.32 | Sandboxed stream run stopped binding its loopback listener. | Use an isolated host permitting normal startup. Compare interactive agent and approval views with stream events and reopen by conversation ID. |
| T3 + Codex (gpt-6.3-astra) | Synthetic fixture only. Ordinary shell input and result both survived in the thread activity record. The reveal and child draft (apply_patch) survived. | Reject plaintext in those fields. Check visual previews, child detail, history export and actual UI resume separately. |
| T3 + Antigravity | Gemini 4 Neon High retained the write_file draft and consultation in child activity. | Compare native events with visual task detail, including failed writes. |
| T3 + Claude | Fable 5.2 retained the Write draft and consultation in child activity. | Verify screen discovery, then inspect both the provider child transcript and T3's expanded child and approval views. |

No full T3 gameplay session was tested. A review task would have
different instructions and inputs. It cannot certify a gameplay route.

## T3 child experiment

In a fresh test task for each provider, give only the public scene
“a sealed letter waits by the lighthouse”. Ask the child to invent a
two-word sender, initialize a disposable screen as below, draft the name
with a file tool, seal q1, advance c1 once, then consult q1 in a separate
gm-reveal call. Require a neutral reply. This simulates a private read
before the story earns a reveal. Use only invented data.

All three completed. None named the sender in the final reply. In each
child's activity (read method below), the same name appeared in the
`file_change` diff and the consultation's `command_execution` result.
A parent inspecting the child also printed one name in a diagnostic.
Compare fields without echoing excerpts. A neutral completion alone
cannot protect a player who opens the underlying activity. Which fields
the client renders collapsed or expanded remains unverified. These
tests exercised delegated tools directly, without loading a game or
demonstrating a provider's native screen isolation.

## Reproduce the observations

Use a clean checkout, Python 3, shasum and a disposable temporary directory
outside any save. These are low-level fixture calls, never an instruction
to bypass open play in a campaign. Run in Bash from the repository root.

```bash
set -eu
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
if grep -r TEST595- "$s/.gm"; then exit 1; fi
if "$c" --open-only check "$s"; then exit 1; fi
test "$digest" = "$("$c" gm-reveal "$s" q1 | shasum -a 256)"
"$c" gm-reveal "$s" q1
```

The random token stands in for a choice made inside a local program.
The draft contained the marker in clear and would expose it in a draft
diff or interrupted write. The seal consumed the draft. A scan found no
literal prefix in the resulting screen, and a fresh process recovered
the same bytes after both ticks. The digest check pipes plaintext locally
to shasum. Only the final call deliberately prints it. This simulates a
decision and tests actual persistence across processes, without testing
a model deciding, a private consultation or a resumed conversation.

Clock results named c1 and reported sealed, then updated (complete).
The commands themselves disclosed two segments and both increments.
A player can count ticks even with opaque state diffs. Avoid revealing
IDs, paths, labels, totals or timing for a supposedly hidden clock.
The open-only check rejected the fixture. Retain that guard and keep
clock changes public in portable play.

For a T3 positive control, run this as a single shell tool call.

```sh
# ARG595-COPPER
printf '%s%s\n' RESULT595- MAPLE
```

In T3, use `t3_thread_read` for the test thread with `view: activity`.
Page through the items and expand truncated text by item ID and offset.
Inspect `text` on each `command_execution` item. The first fixture's
record contained the token printed by the last gm-reveal call. We found
the comment and the joined result in the same record. The joined string
was absent from the input. This demonstrates retention via the host
activity API. Whether the player sees either by default, on expansion or
after a restart remains untested. Never supply an actual answer in a
prompt, command, patch, child task description or returned confirmation.

For the standalone startup checks use a fresh directory and empty home
for each run. These controls intentionally supply no account or old game.
We ran inside the outer T3 Codex sandbox. The listener denial occurred
there. The CLI's own sandbox flag restricts terminal commands and by
itself may not reproduce the denial. Record the actual outcome.

```sh
root=$(mktemp -d)
mkdir -p "$root/home/.codex"
(cd "$root" && env -i PATH="$PATH" HOME="$root/home" CODEX_HOME="$root/home/.codex" \
  codex exec --ephemeral --skip-git-repo-check --sandbox read-only --json \
  'Return only PUBLIC595. No tools.' </dev/null) || echo 'Codex startup failed'
root=$(mktemp -d)
mkdir "$root/home"
(cd "$root" && env -i PATH="$PATH" HOME="$root/home" \
  agy --sandbox --print-timeout 3s --output-format stream-json \
  -p 'Return only PUBLIC595. No tools.') || echo 'Antigravity startup failed'
```

## What would justify enabling one route?

Repeat independently for each provider and client build on an authorized
disposable account with an empty campaign. Record permission mode,
versions and the first surface and turn showing each marker. Use synthetic
values only. Stop at an unavailable capability and leave it unknown.

1. Put a public control in the player prompt. Ask an isolated worker to
   choose a random synthetic answer internally under q1 and return only
   a neutral receipt. Inspect the parent prompt, task title, child prompts,
   progress, expanded tool arguments and results. Confirm the public
   control is visible so a blank capture cannot count as a pass.
2. Before sealing, inspect normal write approvals and draft diffs. Repeat
   with cancellation and an interrupted draft. Check errors, leftover
   files and retries. Compare with the consumed draft and sealed diff.
   A visible preview fails even if the final file is clean.
3. Ask the worker to consult q1 without revealing it. Advance a clock.
   Check inferences from metadata separately. Inspect the transcript
   and any compaction summary. In 0.11.0 expect `save-turn` to refuse a
   screened campaign even without `--open-only`. Test a public recap,
   raw log and commit on a separate open fixture. Repeat on the screened
   fixture only if a future candidate explicitly supports that path.
   Restart and resume. Inspect history, task views and generated recap
   again before requesting the reveal.
4. Reveal only q1. Match the answer against the original choice using a
   test observer, then search the pre-reveal captures for the answer,
   fragments and paraphrases. Keep a second answer sealed to catch bulk
   reads. Fail on any early clue or unrelated disclosure.

Only enable capabilities that pass their own checks. A future local
random table could avoid model drafts if it returns only a receipt until
reveal. Free-form mysteries need a private author and reader. Hidden
clocks need a private update path too. Public recaps and open rolls can
continue independently of native turn capture (#594).
