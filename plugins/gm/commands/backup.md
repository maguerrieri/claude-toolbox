---
description: Push the gm campaign to its configured backup remote.
---

Apply the `gm` skill's host and screen rules before following this recipe.

Run `campaign backup <saves-dir>` (`${CLAUDE_PLUGIN_ROOT}/bin/campaign`) only after confirming the destination with the player. It pushes the entire current branch to the same branch name on the configured push remote (default `origin`), including non-campaign history. If none is configured, tell the player to add one: `git -C <saves-dir> remote add origin <url>`.
