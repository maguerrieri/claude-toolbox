---
description: Quick oracle pull (yes/no or meaning prompt) without a full session.
---

Use the `gm` skill to consult the active campaign's adapter oracle **without** running a full session. The adapter is the one `campaign.md` names (`adapter:`). Read its `adapter.md` under `${CLAUDE_PLUGIN_ROOT}/adapters/<adapter>/`, and stop to ask for a concrete variant if the named adapter is `abstract: true`. Resolve `extends:` to find the nearest **yes/no rule** and **spark rule** (adapter-contract: "The yes/no and spark rules"). The adapter's rule is the authority: roll the tables it names, choosing among them as it says. A rule names a table as `oracles/<path>`; roll it as `roll table ${CLAUDE_PLUGIN_ROOT}/adapters/<a>/oracles/<path>`, where `<a>` is the first adapter in the chain (the campaign's, then each `extends:` parent) that has that file.

- For a **yes/no** question (pass it as $ARGUMENTS): follow the yes/no rule. For rules with odds, announce the odds before rolling. Use the player's choice (e.g. `/gm:oracle likely: Is the station abandoned?`) or, if omitted, infer them from `campaign.md` and `threads.md`, defaulting to 50/50. When the rule has no odds but the player gave some (generic's single even table), roll it anyway, lean a borderline reading toward the player's odds, and say so. Interpret the result into a one- or two-sentence answer in the fiction, along with anything the rule says the roll itself means (a match is a twist).
- For **inspiration**: follow the spark rule. Roll the tables it names and read them together as a prompt; when it offers more than one pair, pick the one that fits what's asked.

If no adapter in the chain states the rule you need, roll the generic adapter's tables instead (`${CLAUDE_PLUGIN_ROOT}/adapters/generic/oracles/yes-no.md`, or its `action.md` + `theme.md`) and say so.

Always show the roll. Obey Rule 0 — the answer comes from the die, not from thin air.
