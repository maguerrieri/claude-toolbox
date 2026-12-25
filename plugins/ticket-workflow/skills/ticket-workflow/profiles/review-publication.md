# Publish independent reviews on GitHub

The authorized PR-owning implementer publishes by default. An authorized
coordinator can take over after an explicit transfer of the record and
exclusive responsibility. Never have both write. Reviewers stay read-only.
Wait for all independent calls to settle before sharing results. Publish
before pushing fixes where possible. Also drain queued work immediately
after PR creation and reconcile outstanding attempts on resume.

## Prepare one record per completed call

Use the neutral Local review heading for every result. Report independence
credit separately in Self-review. Keep a durable private record scoped to repository, branch and then PR.
Assign a positive integer `ordinal` in launch order within each pinned
`base`..`head` (full lowercase commit IDs). Keep that number across retries
of publication and handoffs. A fresh review gets a new number even for
the same model. Recover the record before resuming. If its identity or
ownership is uncertain, stop publication and report the gap.

Set `complete:true` only for a verified completed review, including clean
and advisory results regardless of family credit. Failed, refused, withheld,
skipped or incomplete calls get only their disposition. Use the run's raw
executed ID as `model` and the family `review-families.jq` recognizes in it
(gpt, claude, gemini), whether or not the review earned credit. Don't copy
the selector row's `family`, which can be `unknown` only because credit was
withheld. Use `unknown` for both when the ID is missing, names no recognized
family, is private or doesn't fit the publication format, or when provider
evidence puts it in another family. State withheld credit with its reason,
and any missing evidence, in `limits`, for example
"No credit: the model list was not saved before dispatch." The filter takes
`limits` and each finding only as up to 500 letters, digits, spaces and
`.,:()'-`, starting with a letter or digit.
Write concise original public prose for each item in `findings` and a
nonempty `limits` covering scope, omissions and unrun checks. Group related
findings if needed. Only a genuinely clean review gets an empty array.

Check project disclosure rules and screen the summary yourself before
setting `publicSafe:true`. Exclude raw output, source excerpts, private
identifiers, credentials, provider accounts, paths outside the repo,
mentions, commands and bot triggers. The filter restricts syntax only.
If safe disclosure is impossible, record unavailable. Never drop sensitive
findings to make a review look clean.

## Reconcile and submit

Run `jq -f <installed skill directory>/profiles/review-publication.jq` on
one JSON object with those fields and the following trusted inputs.

- Set `authorized:true` only for the designated publisher with permission
  to post reviews. Before a PR exists omit `number` and retain a `queue`
  result. Bind it only to the verified repository and PR on creation.
- Supply numeric `number`, current authenticated GitHub login `actor`, and
  the automation login `bot` independently verified from trusted project
  configuration or explicit owner authorization. Use the exact REST login
  for both fields and history, including the `[bot]` suffix for GitHub Apps.
  Never strip or guess it. If the host supplies only a display name, confirm
  the REST identity before proceeding. Never use a human account,
  infer authority from a name suffix, or switch credentials.
- Read fresh PR `state` (lowercase), `current` head SHA and every page of
  GitHub pull request reviews for that PR. Supply `reviews` with REST fields
  `id,user.login,state,commit_id,body`. Set `historyComplete:true` only after
  verifying completeness. Ignore issue comments. Preserve the exact body,
  including its final public range and call marker.
- Set `attempt:"new"` only before first submission or after definitive
  rejection with no write. Persist the exact payload and `attempt:"uncertain"`
  **before** sending. Repeat the GitHub reads and filter after every attempt,
  on retry and on resume. Count only `published` with a matching bot, body,
  commit and COMMENTED state. Save its review ID. This also recognizes a
  successful write after a lost response or later push.
- For `submit` only, send exactly one GitHub PR review. On a REST host use
  POST `/repos/{owner}/{repo}/pulls/{number}/reviews` with the filter's
  `payload` (COMMENT, commit_id and body). On T3 follow `t3-review.md`.
  Never approve, request changes, use an issue comment or retry blindly.
  After an ambiguous outcome with no match, leave it uncertain. Escalate
  conflicting records for reconciliation. For `stale`, retain the old range
  as unpublished and follow the profile's re-review rules on the new head.
  Never retarget an old review.

On any error, missing capability, permission or unverifiable result, report
publication unavailable and why. Record each review link or publication
gap alongside its disposition and in the hand-back. Count completed calls together by head under *Count the rounds*.
Publication itself adds no round and changes no credit, Copilot policy
or owner gate.
