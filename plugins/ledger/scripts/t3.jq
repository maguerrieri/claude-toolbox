# The skill verifies provenance. Compare its two projections before deriving
# a key, without accepting a ledger path or a target session from the caller.
def token: type == "string" and test("\\A[A-Za-z0-9._%:-]{1,512}\\z");
def valid:
  (.environmentId | token) and (.threadId | token) and (.provider | token)
  and (.access == "read" or .access == "write")
  and (if .actor == "foreground" then
         has("parentThreadId") and .parentThreadId == null and .taskId == null
       elif .actor == "delegated" then
         (.parentThreadId | token) and .parentThreadId != .threadId and (.taskId | token)
       else false end);
def binding: [.environmentId, .threadId, .actor, .parentThreadId, .taskId];
$facts
| select((.original | valid) and (.current | valid))
| select((.original | binding) == (.current | binding))
| select(.current.threadId == $runtime)
| select(.original.provider == .current.provider or .providerChangeAuthorized == true)
| select(.operation == $cmd and
    ($cmd == "list" or (.original.access == "write" and .current.access == "write")))
| [.current.environmentId, (.original | binding + [.provider] | tojson)] | @tsv
