# Experimental public turn capture

Use only in standalone Codex on POSIX, in a dedicated open campaign with
one writer. Keep manual saves on every other host. This adapter reads
two [Codex command events](https://developers.openai.com/codex/hooks/).
It never reads the transcript. Both player and GM explicitly mark what
is public. Anyone with access to the campaign can read these words.

## Check delivery before relying on it

Start with a disposable campaign. Run Codex from the physical save root,
confirm its session ID with the host, and make an empty private directory
separate from the campaign and its ancestors. Use a fresh directory per
binding. For example, run `private_dir=$(mktemp -d) && (cd "$private_dir" && pwd -P)`
and use the printed physical path for PRIVATE.
Review the command below, replacing SAVE, SESSION, PRIVATE and ROOT with
the exact physical paths and session ID. Quote paths for the shell and
escape them for JSON. Merge these entries into the hooks of a dedicated
Codex home, review both in `/hooks`, then resume that session. Keep the
commands synchronous. Do not enable other Stop hooks that continue turns.

```json
{
  "hooks": {
    "UserPromptSubmit": [{"hooks": [{"type": "command", "command": "'ROOT/bin/campaign' --open-only codex-hook 'SAVE' 'SESSION' 'PRIVATE'"}]}],
    "Stop": [{"hooks": [{"type": "command", "command": "'ROOT/bin/campaign' --open-only codex-hook 'SAVE' 'SESSION' 'PRIVATE'"}]}]
  }
}
```

Ask the GM to use this protocol for a smoke turn. The player sends
two lines, using a fresh increasing UTC key from `date -u +%Y%m%d-%H%M%S`.

```text
GM play 20261215-120001
I hail the beacon.
```

Only when the submit hook supplies `gm: public capture pending 20261215-120001`
for that prompt, persist state as usual, skip save-turn and start the
final response with exactly this header followed by public narration.

```text
GM turn 20261215-120001
The station answers.
```

Before advancing, verify one Player and one GM block in the matching
`log/raw/2026-12-15-open-120001.md` and a checkpoint for a managed save.
Repeat after resume and compaction. Untagged maintenance and wrap must add
nothing. Confirm delivery again for each new binding. Use no tags for
private content, tools, setup, wrap or corrections. Do not use this mode
with queued messages, concurrent sessions or redirected Git paths.

## Failure and handoff

If either signal is absent, the host changes or play is interrupted,
check the key before any more play. A new submit replaces the pending
turn. Check that the host reports the exact physical save root as its
working directory. Events elsewhere are ignored. For new play, use a
valid, unused UTC key later than the last key in this binding and all
unwrapped open turns. If the GM reply lacks the exact header, follow
the interrupted-play steps below.

An identical submit can repeat the pending signal while the key is
still eligible. Never replay a move because of a repeated signal.
Malformed hook input or an invalid turn ID can prevent capture. Check
the hook diagnostics and repeat the smoke check before relying on it.

For interrupted play, disable both hooks. Check the matching raw log
and any newer entries with the player. If the outcome is already there
under any key, keep it and checkpoint unsaved changes separately.
Otherwise save the agreed missing outcome once with manual save-turn.
Use the original key unless newer unwrapped play exists. In that case
use a fresh key after the latest entry and note the actual play order
at wrap. Never replay state changes.

Disable both hooks before switching writers, rewinding or retiring the
capture directory. It can contain a public prompt, including in a temporary
file after an interrupted first write. After such an interruption, a
future-dated key, a session change or a remount that changes the save's
device ID, reconcile play first. Wrap any future-dated play before
returning to the correct clock. Verify the save and clock, configure
both hooks with a fresh empty capture directory and repeat the smoke
check. Never point an existing binding at a different save. On volumes
without directory locking, keep both hooks disabled and use one manual
writer. Resume with the normal unwrapped check on any host.

## Evidence and reproduction

- Codex CLI 0.178.0, fresh HOME and CODEX_HOME, disposable cwd containing
  campaign.md, file-recording hooks without trust changes. Run
  `codex exec --skip-git-repo-check` with a dummy model provider on a
  closed loopback port, then `codex exec resume --last` with the same
  options. The local rollout recorded UserMessage items under one thread
  ID and different turn IDs. The first run aborted and the resume was
  interrupted. Neither hook delivered. Successful Stop and live compaction
  remain unverified.
- From the plugin directory run `python3 -m pytest tests/test_codex_capture.py
  tests/test_portable.py tests/test_autosave.py`. These simulate events,
  retries and host handoff. They do not prove live hook delivery.
