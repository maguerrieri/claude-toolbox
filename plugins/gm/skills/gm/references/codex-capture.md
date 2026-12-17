# Experimental public turn capture

Use only in standalone Codex on POSIX, in a dedicated open campaign with
one writer. Keep manual saves on every other host. This adapter reads
two [Codex command events](https://developers.openai.com/codex/hooks/).
It never reads the transcript. Both player and GM explicitly mark what
is public. Anyone with access to the campaign can read these words.

## Check delivery before relying on it

Start with a disposable campaign. Run Codex from the physical save root,
confirm its session ID with the host, and make an empty private directory
separate from the campaign and its ancestors (`mktemp -d`). Use a separate directory per binding.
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
check the key before any more play. An invalid date or an existing log
does not arm capture. For new play, resubmit with a fresh key before
changing state. A new submit replaces the pending turn. Keys must
increase within a binding. If a future date slipped in, reconcile that
turn, disable both hooks and use a new empty capture directory with the
correct clock. On volumes without directory locking, keep both hooks
disabled and use one manual writer. Disable both hooks before switching writers, rewinding or retiring
the private directory, which can contain one public prompt. If the file
exists, keep it and checkpoint any unsaved changes separately. Otherwise
agree on the missing outcome and use manual save-turn with **the same
key**. Never replay state changes. An occupied key rejects different
text. Resume with the normal unwrapped check on any host. Reconfigure
for a new session ID. Never point an existing binding at a different save.

## Evidence and reproduction

- Codex CLI 0.178.0, fresh HOME and CODEX_HOME, disposable cwd containing
  campaign.md, file-recording hooks without trust changes. Run
  `codex exec --skip-git-repo-check` with a dummy model provider on a
  closed loopback port, then `codex exec resume --last` with the same
  options. The local rollout recorded UserMessage items under one thread
  ID and different turn IDs. The first run aborted and the resume was
  interrupted. Neither hook delivered. Successful Stop and live compaction
  remain unverified.
- Antigravity CLI 1.5.32, fresh HOME and disposable workspace plugin
  with PreInvocation and PostInvocation recorders. `agy -p "Hail the beacon"`
  failed binding its loopback listener in the sandbox before play.
  Delivery, transcript, identity and resume remain untested.
- T3 Codex exposed thread and run metadata here. No disposable provider
  session or hook configuration was available under the probe limits.
  Live play events, transcript completeness and resume are untested on
  both T3 providers. A thread ID alone does not enable capture.
- From the plugin directory run `python3 -m pytest tests/test_codex_capture.py
  tests/test_portable.py tests/test_autosave.py`. These simulate events,
  retries and host handoff. They do not prove live hook delivery.
