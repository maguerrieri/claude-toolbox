---
description: Push the gm campaign to its configured backup remote.
---

Apply the `gm` skill's host and screen rules before following this recipe.

Run `campaign backup <saves-dir>` (`${CLAUDE_PLUGIN_ROOT}/bin/campaign`) only after confirming the destination with the player.

Backup pushes only the current branch, including its non-campaign history.
It uses the configured push or upstream remote, then a sole remote or
`origin`. If none exists, suggest `git -C <saves-dir> remote add origin <url>`.

When the upstream has a different name on that remote, backup stops by
default. Git's `push.default=current` selects the local branch name and
`push.default=upstream` selects the upstream name. Leave the player's
configuration unchanged. A setting of `nothing` disables backup.
