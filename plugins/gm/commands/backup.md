---
description: Push the gm campaign to its configured backup remote.
---

Apply the `gm` skill's host and screen rules before following this recipe.

Run `campaign backup <saves-dir>` (`${CLAUDE_PLUGIN_ROOT}/bin/campaign`) to push the campaign repo to its remote. If none is configured, tell the player to add one: `git -C <saves-dir> remote add origin <url>`.
