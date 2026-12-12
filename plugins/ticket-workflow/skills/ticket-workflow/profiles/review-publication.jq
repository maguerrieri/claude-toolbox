# One completed call. Inputs are verified by the publisher (review-publication.md).
def sha: type=="string" and test("^[a-f0-9]{40}\\z");
def positive: type=="number" and .>0 and .<=2147483647 and .==floor;
def prose: type=="string" and length<=500 and test("^[A-Za-z0-9][A-Za-z0-9 .,:()'-]*\\z");
# A deleted account or empty review may carry explicit nulls. Missing
# projections cannot establish that the previous submission is absent.
def review_record:
  type=="object" and has("user") and has("body") and
  (.user==null or (.user|type=="object" and (.login|type=="string" and length>0))) and
  (.body==null or (.body|type=="string"));
def unavailable($why): {action:"unavailable",reason:$why};

if (.authorized!=true or .complete!=true or .publicSafe!=true or
    (.base|sha|not) or (.head|sha|not) or .base==.head or (.ordinal|positive|not))
then unavailable("check authority, completion, disclosure and range")
elif (.limits|prose|not) or (.findings|type!="array" or length>12 or any(.[]; prose|not))
  or (.model|type!="string" or (test("^[A-Za-z0-9][A-Za-z0-9._:/-]{0,99}\\z")|not))
  or (.model|contains("://"))
  or (.family!="unknown" and ((.model|split("-")[0])!=.family or
      (.model|test("^[a-z]+-[A-Za-z0-9._:/-]+\\z")|not)))
  or (.family as $f | ["gpt","claude","gemini","unknown"] | index($f)==null)
then unavailable("prepare a safe public summary")
elif .number==null then {action:"queue"}
elif (.number|positive|not) or (.bot|type!="string" or length==0) or .actor!=.bot
  or .historyComplete!=true or (.reviews|type!="array" or any(.[]; review_record|not))
then unavailable("verify bot and full review history")
else
  . as $r |
  "<!-- local-review-v1 \(.base)..\(.head) call \(.ordinal) -->" as $key |
  (if .findings==[] then "No findings." else .findings|map("- "+.)|join("\n") end) as $summary |
  "Local review by \(.model) (\(.family) family)\n\nReviewed head \(.head)\n\nRange \(.base)..\(.head)\n\n\($summary)\n\nCoverage limits — \(.limits)\n\n\($key)" as $body |
  [.reviews[] | select(.user.login==$r.bot and ((.body // "") | contains($key)))] as $seen |
  if ($seen|length)>0 then
    if ($seen|length)==1 and ($seen[0] | .commit_id==$r.head and .state=="COMMENTED" and .body==$body and .id!=null)
    then {action:"published",id:$seen[0].id}
    else unavailable("reconcile conflicting review records") end
  elif .attempt!="new" then unavailable("unconfirmed submission")
  elif (.current|sha|not) or .state!="open" then unavailable("verify open PR head")
  elif .current!=.head then {action:"stale"}
  else {action:"submit",payload:{event:"COMMENT",commit_id:.head,body:$body}} end
end
