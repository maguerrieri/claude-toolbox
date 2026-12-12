# #479 implementation plan

1. Exercise the three default pairs, restrictions, overrides, gaps and
   substitutions with synthetic host runs. Stub the Claude CLI beside the
   existing local tests. Run both suites on Bash 3.2.
2. Implement the profile filter, host mapping and tool-free review. Preserve
   the existing sandbox, timeout, credential screening and exit contract.
3. Wire START and the record rules, document eligibility and reruns, bump
   ticket-workflow and run the portability, review policy and release checks.
4. Review a single pinned range, reconcile findings, and verify the final
   record, owner request and CI on the PR.
5. Test the publication decision with offline GitHub fixtures, including
   clean calls, duplicate and ambiguous writes, stale commits and unsafe
   summaries. Wire the publisher into the profile and check live reviews.
6. Exercise the shared counter across retries, owner changes, bot overlap
   and resume. Recheck fixes with fresh pairs within the remaining budget.
