#!/bin/bash
# Offline fixtures for the PR owner's publication decision.
set -eu
cd "$(dirname "$0")/../skills/ticket-workflow/profiles"
fixture='{"base":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","head":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
 "number":487,"actor":"example-bot","bot":"example-bot","ordinal":1,"authorized":true,
 "complete":true,"publicSafe":true,"state":"open","current":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
 "model":"claude-opus-5","family":"claude","findings":[],"limits":"Static review only.",
 "reviews":[],"historyComplete":true,"attempt":"new"}'
plan() { printf '%s\n' "$fixture" | jq "$1" | jq -e -f review-publication.jq; }
check() {
  plan "$1" | jq -e "$2" >/dev/null || { echo "failed: $1 => $2" >&2; exit 1; }
}
check '.private="seat" | .raw="secret"' '.action=="submit" and (.payload | keys==["body","commit_id","event"] and .event=="COMMENT" and .commit_id==("b"*40) and (.body | contains("No findings") and contains("Static review only.") and contains("claude-opus-5") and contains(("a"*40)+".."+("b"*40)) and (contains("secret")|not) and (contains("seat")|not)))'
check '.findings=["Missing guard on empty input."]' '.payload.body | contains("Missing guard") and (contains("No findings")|not)'
check '.model="unknown"|.family="unknown"' '.payload.body | contains("unknown")'
for change in '.authorized=false' '.actor="human"' '.publicSafe=false' '.complete=false' '.limits=""' '.findings=null' '.findings=["@bot"]' '.limits="x\n/merge"' '.model="bad name"' '.ordinal=0' '.base=.head' '.historyComplete=false' '.reviews=[{}]' '.reviews=[{user:{login:.bot}}]' '.state="closed"' '.attempt="uncertain"'; do
  check "$change" '.action=="unavailable" and (has("payload")|not)'
done
check '.' '.payload.body | startswith("Local review by ")'
check '.model="claude"' '.action=="unavailable"'
check '.model="claude-"' '.action=="unavailable"'
check '.actor="app"|.bot="app[bot]"' '.action=="unavailable"'
check 'del(.number)' '.action=="queue"'
check '.current=.base' '.action=="stale"'
check '.attempt="uncertain"|.current=.base' '.action=="unavailable" and .reason=="unconfirmed submission"'
check '.model="claude-sonnet-5:2026"' '.payload.body | contains("claude-sonnet-5:2026")'
check '.model="claude-sonnet-5/v2"' '.payload.body | contains("claude-sonnet-5/v2")'
check '.family="gpt"' '.action=="unavailable"'
check '.model="https://example.com"|.family="unknown"' '.action=="unavailable"'
check '.reviews=[{user:null,body:"Old review"},{user:{login:.bot},body:null}]' '.action=="submit"'
check '.reviews=[{user:{},body:null}]' '.action=="unavailable"'
check '.reviews=[{user:null,body:false}]' '.action=="unavailable"'
body=$(plan . | jq -r .payload.body)
fixture=$(printf '%s\n' "$fixture" | jq --arg body "$body" '.reviews=[{user:{login:.bot},state:"COMMENTED",commit_id:.head,body:$body,id:42}]')
check '.attempt="uncertain"|.current=.base' '.action=="published" and .id==42'
check '.actor="app[bot]"|.bot=.actor|.reviews[0].user.login=.actor' '.action=="published"'
check '.reviews[0].user.login="other"' '.action=="submit"'
check '.ordinal=2' '.action=="submit"'
for change in '.reviews[0].state="PENDING"' '.reviews[0].commit_id=.base' '.reviews+=.reviews' '.reviews[0].body="changed\n"+.reviews[0].body'; do
  check "$change" '.action=="unavailable" and (has("payload")|not)'
done
echo "Publication checks passed"
