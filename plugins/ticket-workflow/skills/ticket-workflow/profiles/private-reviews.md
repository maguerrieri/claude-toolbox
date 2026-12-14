# Private review policy for T3

Use the installed plugin's `scripts/review-defaults.py` on POSIX with Python
3.9+ and GitHub.com. Use a trusted interpreter and user environment.
Run repository operations from the verified checkout root. Inspection,
preferences and offline revocation can run outside a checkout. Use only the user's private absolute
XDG_CONFIG_HOME (default HOME/.config) outside **all** checkouts. Reject
workspace overrides, linked paths and shared or redirected storage. The
helper reads ticket-workflow/reviews.json there, with a user-only directory
and file. It accepts JSON on stdin and prints private JSON. Use a quoted
unique heredoc as in START Step 2, never a checkout script, command-line
data or a tracked file. Never read credentials. Keep IDs, options, paths,
previews and raw diagnostics out of shared records and reviewer prompts.

## Trusted input

Build a fresh request for this assignment. This synthetic example shows
the fields for an automatic review.

```json
{"environment":"example-host","repository":{"owner":"example","ownerId":17,
 "repo":"demo","repoId":42,"organization":true},"policy":"auto","restrictions":null,
 "providers":[{"providerInstanceId":"sample","canRunChildTask":true,
 "canRunCrossProviderChildTask":true,"models":[{"id":"gemini-example",
 "options":[{"id":"thought_level","values":["high"]}]}]}]}
```

- Take environment from T3 environmentId. Match the actual checkout origin,
  assignment and PR base to GitHub's canonical repository and owner, using
  lowercase names, REST numeric IDs and a boolean flag set to true only
  for owner type Organization.
  Refuse forks as review inputs unless separately authorized for that source
  and context. Never derive identity from a branch, issue or PR text.
- Use the effective Local review policy (absent or null means auto). Pass the trusted
  Review routes array as restrictions, null **only** for verified absence.
  A malformed, ambiguous or unreadable restriction blocks private dispatch.
  Apply all additional organization, project, task and input restrictions
  before offering a review or sending anything. Recheck the pinned landing
  branch. Setup validates inventory independently of this one project's
  Review routes. A saved grant can be inactive here. At preview explain any
  current restrictions and show which choices would be withheld. Never
  remove a restriction to activate a grant.
- Use the current host's orchestrator_capabilities providers under its call
  rules. Retain exact instance, model and option IDs. Require both child
  capabilities, a unique enabled instance with verified account binding,
  a runnable catalog model and supported reasoning values. Exclude routes
  subject to incompatible constraints, changed accounts, uncertain inventory
  or unverified access. Never assume availability from an installed CLI or
  display name. When refresh is unavailable and evidence may be stale, stop
  that route until a fresh authorized check. Never try a different seat.

## Setup

1. Run `python3 -I <installed-plugin>/scripts/review-defaults.py inspect`
   with `{}`. Show the owner the saved preferences and scope entries privately,
   including empty exceptions. Compare with current trusted inventory and
   resolve the current repository as below. Mark unverifiable entries.
   Inspection and revocation need no working provider. For an unavailable
   repository or organization, pass the exact saved identity
   as `repository`, without adding an owner type. This requires matching
   environment and scope and empty routes for revocation only. Outside T3
   allow private inspection only. Missing file means no private choices.
2. On an explicit setup request offer only verified choices. Ask for one
   exact provider and model per desired family and supported reasoning
   options (effort, reasoningEffort or thought_level as advertised). Empty
   options accept provider defaults. Preferences only prefill future setup.
   Never create grants from preferences, silently migrate old settings or
   treat a request to review as permission to save.
3. Add `scope` and `routes` to the trusted request. Scope is `preferences`,
   `repository` or, only by explicit choice, `organization`. Routes replace
   the whole selection for that scope. Example input fields follow.

   ```json
   {"scope":"repository","routes":[{"provider":"sample","model":"gemini-example",
     "options":{"thought_level":"high"}}]}
   ```

   Run the same command with `preview` in place of `inspect`. Show the exact
   replacement and removed routes, environment and scope. Explain that a
   grant permits repeated independent reviews across threads and worktrees,
   including full diffs, deleted text, context and potential access to the
   shared checkout and host tools beyond the diff. Organization grants cover
   every current and future repository there, subject to exact exceptions.
   Empty routes revoke that scope and leave an explicit exclusion. Explain
   any separate legacy or task permissions that remain active. Explicitly
   show which automatic routes the new selection suppresses. Even when
   project restrictions block a private choice, it suppresses the project's
   other automatic routes for that family. Explain that coverage gap before
   asking for confirmation. A separate explicit task choice still has to
   satisfy every restriction. Revoking an organization leaves exact
   repository entries in force.
4. Only after direct confirmation of that preview, recheck the trusted
   inputs and run `apply` with the identical request plus the returned
   `confirmation`. Every save advances the file revision, even after a
   revocation. The digest checks freshness only. Never infer consent
   from it. Inspect again. On conflict restart at inspection. On invalid
   storage withhold private dispatch and writes. Check for linked directories,
   versioned dotfiles and shared or writable ancestors. For an unusable
   location, the owner can choose a stable private XDG config directory
   outside checkouts in the trusted host environment. Preserve and verify
   existing exclusions there before resuming automatic reviews. Never
   switch locations automatically. For a corrupt file have the owner recover a
   trusted private backup or move the invalid file aside and configure anew.
   Never repair permissions, discard exclusions or overwrite corrupt data
   automatically.

## Each automatic review

Before selection in each new thread, round, retry and recovery, run
`python3 -I <installed-plugin>/scripts/review-defaults.py resolve` with the
trusted request. Revalidate before sharing. Only matching environment and
repository grants apply. Exact entries replace organization entries even
when empty or unusable. Changing preferences never changes a grant.

Use the returned routes as private candidates for review-families.jq.
Keep an explicit task choice first within restrictions. Use the private
choice next. Before combining with independently authorized
legacy routes, drop every automatic legacy candidate whose model family
appears in `excludeLegacyFamilies`. This includes successful and failed
private choices. An empty grant or changed repository or organization
identity excludes all automatic legacy families. For automatic policy with
no matching grant, the exclusion list is empty. For any other policy skip the resolver entirely. If called, it
returns empty routes and exclusions. Pass the original policy and its
authorized CLI routes to the existing selector. Keep fixed pins unchanged.
A partial replacement leaves unselected families to independent legacy
permissions. Explain that effect before saving. Never fall through to
another account for a failed or revoked choice. Each gap gives a family
and reason, with null family for a scope-wide result.

Verified absence of a file in trusted storage and unsupported hosts use
existing profile behavior. Unsafe or unreadable storage cannot establish
absence, even on first use. Duplicate restrictions are ambiguous even without a saved grant.
On storage or private policy errors withhold
automatic T3 reviews, including legacy fallback, until resolved.
Off, explicit CLI lists and their pins, unknown authors, eligibility, cost
limits and all publication and review gates still apply.

For each selected private launch join back by exact reviewer, provider and
model to pass its options as target.options. Verify the request and actual
execution separately under t3-review.md. Never infer actual model or effort
from a preference. A substitution needs separate authority and evidence.
Report gaps by family and reason only. In one private question ask only for
missing permissions on eligible enabled routes. Never ask to override a
restriction or persist a one-task answer. If unavailable report the shortfall.
