---
description: Push the gm campaign to its configured backup remote.
---

Apply the `gm` skill's host and screen rules before following this recipe.

Run `campaign backup <saves-dir>` (`${CLAUDE_PLUGIN_ROOT}/bin/campaign`) only after confirming the destination with the player. It pushes the entire current branch to its upstream branch on the selected remote, otherwise to the same branch name. It uses the configured push or upstream remote, then a sole remote or `origin`. This includes non-campaign history. If none is configured, tell the player to add one: `git -C <saves-dir> remote add origin <url>`.
