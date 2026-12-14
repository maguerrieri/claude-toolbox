#!/usr/bin/env bash
set -u
here=$(cd "$(dirname "$0")" && pwd)
. "$here/lib.sh"
profile="$here/../skills/ticket-workflow/profiles/review-families.jq"
base=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
head=bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
selector_input() { # selector_input <filter>: the fixture's input, with <filter> applied
	jq -nc --arg base "$base" --arg head "$head" '
		{base:$base,head:$head,authors:["gpt"],substantive:true,
		 routes:[{reviewer:"claude",provider:"seat-a",model:"claude-opus-5",allowed:true},
		         {reviewer:"codex",provider:"seat-b",model:"gpt-6",allowed:true},
		         {reviewer:"t3",provider:"seat-c",model:"gemini-4",allowed:true}]}
		| .runs=[.routes[] | . + {base:$base,head:$head,executedModel:.model,outcome:"reviewed",taskId:.provider,runId:.model,effectiveOptions:{}}]
		| '"$1"
}
check() {
	local result
	result=$(selector_input "$2" | jq -cf "$profile" | jq -c "${4:-.covered}")
	record "$3" "$1" "$result"
}
rejects() { # rejects <label> <filter> <message>: the selector fails, saying <message>
	local err
	if err=$(selector_input "$2" | jq -cf "$profile" 2>&1 >/dev/null); then err=accepted; fi
	record yes "$1" "$(printf '%s' "$err" | grep -qF "$3" && echo yes || printf '%s' "$err")"
}
check "CLI options" '.routes[0].options={}' '["gemini"]'
check "CLI canonical" '.routes[0].model="opaque" | .routes[0].canonicalModel="claude-opus-5"' '["t3"]' '[.launch[].reviewer]'
check GPT . '["claude","gemini"]'
check Claude '.authors=["claude"]' '["gpt","gemini"]'
check Gemini '.authors=["gemini"]' '["claude","gpt"]'
check mixed '.authors+=["claude"]' '["gemini"]'
check unknown '.authors=[]' '[]' '.launch'
check "unknown authorship on explicit review" '.authors=[] | .policy="claude"' '[false,"unknown authorship"]' '[.report[0].credit,.report[0].reason]'
check partial '.authors+=["unknown"]' '[]'
check trivial '.substantive=false' '[]' '.launch'
check forced '.substantive=false | .policy="always"' '["claude","gemini"]'
check disabled '.policy="off"' '[]' '.launch'
check malformed '.policy="agy, bogus"' '[]' '.launch'
check explicit '.policy="claude (claude-opus-5), codex" | .substantive=false' '["claude"]'
check "prefer evidence" '.routes=([.routes[2]+{reviewer:"agy"}]+.routes)' '["claude","t3"]' '[.launch[].reviewer]'
check "explicit advisory" '.routes[2].reviewer="agy" | .policy="agy"' '["agy"]' '[.launch[].reviewer]'
check "wrong automatic CLI" '.authors=["claude"] | .routes[1].reviewer="claude"' '["t3"]' '[.launch[].reviewer]'
check "wrong explicit CLI" '.policy="codex" | .routes[1].model="claude-opus-5"' '[]' '.launch'
# Even a caller copying the pin into execution evidence cannot promote agy.
agy_run='.routes[2].reviewer="agy" | .runs[2].reviewer="agy"'
check "agy pin never earns credit" "$agy_run | .policy=\"agy (gemini-4)\"" '[["agy"],"reviewed",false,[],2]' '[.launch|map(.reviewer)] + [.report[0].outcome,.report[0].credit,.covered,.shortfall]'
check "agy default never earns credit" "$agy_run | .policy=\"agy\" | .routes[2].model=\"unknown\" | .runs[2].model=\"unknown\" | .runs[2].substitutionAllowed=true" '[]'
check "no grants" 'del(.routes)' '[["claude","gemini"],2]' '[.missing,.shortfall]'
check "null grants" '.routes=null | .policy="claude"' '2' '.shortfall'
check "mixed gap" '.authors+=["claude"]' '1' '.shortfall'
check "skip is intentional" '.policy="off"' '[[],0]' '[.missing,.shortfall]'
check "trivial gap" '.substantive=false' '0' '.shortfall'
check "one paid call" '.policy="claude, claude"' '[1,1]' '[(.launch|length),(.report|length)]'
check "no inherited substitution grant" '.routes[0].substitutionAllowed=true' '["base","head","model","provider","reviewer"]' '.launch[0]|keys'
for invalid in null '""' 7 '"-flag"'; do
	check "invalid explicit model $invalid" '.policy="claude" | .routes[0].model='"$invalid" '[]' '.launch'
done
check budget '.policy="claude"' '["gemini"]' '.missing'
check restricted '.routes[0].allowed=false' '["t3"]' '[.launch[].reviewer]'
check denied '.policy="claude" | del(.routes[0].allowed)' '[]' '.launch'
check "missing reviewer" 'del(.routes[0].reviewer,.runs[0].reviewer)' '["gemini"]'
check "empty reviewer" '.routes[0].reviewer=""' '["t3"]' '[.launch[].reviewer]'
check "unsupported reviewer" '.routes[0].reviewer="other" | .runs[0].reviewer="other"' '["gemini"]'
check unavailable 'del(.routes[0])' '["claude"]' '.missing'
check quota '.runs[0].outcome="quota"' '["gemini"]'
check stale '.runs[0].head=.base' '["gemini"]'
check range '.runs[0].base=.head' '["gemini"]'
check provider '.runs[0].provider="other"' '["gemini"]'
check requested 'del(.runs[0].executedModel)' '["gemini"]'
check same '.runs[0].executedModel="gpt-6"' '["gemini"]'
check duplicate '.runs[0].executedModel="gemini-4"' '["gemini"]'
check unapproved '.runs[0].executedModel="claude-sonnet-5"' '[]' '[.covered[] | select(.=="claude")]'
check substitute '.runs[0].substitutionAllowed=true | .runs[0].executedModel="claude-sonnet-5"' '["claude","gemini"]'
check pinned '.runs[0].substitutionAllowed=true | .policy="claude (claude-opus-5)" | .runs[0].executedModel="claude-sonnet-5"' '[]'
check pending '.runs=[]' '["claude","gemini"]' '.missing'
check "authorized but author family" '.authors=["claude"] | .policy="claude" | .runs[0].substitutionAllowed=true | .runs[0].executedModel="claude-sonnet-5"' '"ineligible reviewer or family"' '.report[0].reason'
check "unknown pinned CLI" '.policy="claude (claude-opus-5)" | .runs[0].executedModel="unknown"' '[false,"unknown executed model"]' '.report[0] | [.credit,.reason]'
check "unknown automatic CLI" '.runs[0].executedModel="unknown"' '[false,"unknown executed model"]' '.report[0] | [.credit,.reason]'
check "pin mismatch reason" '.policy="claude (claude-opus-5)" | .runs[0].substitutionAllowed=true | .runs[0].executedModel="claude-sonnet-5"' '"model mismatch"' '.report[0].reason'
# A document subject: no base, the session's own family as author, runs keyed on the id.
doc='del(.base) | .subject={kind:"document",id:("c"*40)} | .runs |= map(del(.base) + {subject:{kind:"document",id:("c"*40)}})'
check document "$doc" '["claude","gemini"]'
check "document run on another head" "$doc | .head=(\"a\"*40)" '[]' '.covered'
check "document at its base, before any commit" "$doc | .head=(\"a\"*40) | .runs |= map(.head=(\"a\"*40))" '["claude","gemini"]'
check "document launch" "$doc" '[["head","model","provider","reviewer","subject"],false]' '[(.launch[0]|keys),has("base")]'
check "document run for another draft" "$doc | .runs[0].subject.id=(\"d\"*40)" '["gemini"]'
check "document run with a base" "$doc | .runs[0].base=(\"a\"*40)" '["gemini"]'
check "a document's unmatched run names the document" "$doc | .runs[0].subject.id=(\"d\"*40)" '"no matching launch and document"' '.report[0].reason'
check "a change's unmatched run names the range" '.runs[0].head=("a"*40)' '"no matching launch and range"' '.report[0].reason'
check "change run for a document" "$doc | .runs[0]|=(del(.subject)+{base:(\"a\"*40)})" '["gemini"]'
check "document skipped by the caller" "$doc | .substantive=false" '[]' '.launch'
check "document under always" "$doc | .substantive=false | .policy=\"always\"" '["claude","gemini"]'
for bad in '.subject=null' '.subject.kind="change"' '.subject.id="C"' '.subject+={extra:1}' '.base=.head' 'del(.head)'; do
	rejects "invalid document $bad" "$doc | $bad" 'expected a document subject and a pinned head, without a base'
done
rejects "change with base equal to head" '.base=.head' 'expected distinct pinned commit ids'
# Exercise the adapter and selector together, including the actual launch projection.
bash "$here/test-review-identity.sh" || exit 1
# Exercise the documented Antigravity launch fields, independent of the seat.
guide="${profile%/*}/t3-review.md"
record true "Antigravity with authorized Auto keeps Default interaction" "$(
	extract_block "$guide" '"runtimeMode"' | jq -s 'length==1 and
		.[0]=={role:"review",runtimeMode:"auto",interactionMode:"default"}'
)"
check blocked '.runs[0].outcome="blocked"' '["gemini"]'
check incomplete '.runs[0].outcome="partial"' '["gemini"]'
check t3 '.routes |= map(.reviewer="t3") | .runs |= map(.reviewer="t3")' '["claude","gemini"]'
default_run='.policy="claude" | .routes[0].model="unknown" | .runs[0].model="unknown"'
check "wrong CLI default family" "$default_run | .runs[0].substitutionAllowed=true | .runs[0].executedModel=\"gemini-4\"" '[]'
check "verified CLI default" "$default_run | .runs[0].substitutionAllowed=true" '["claude"]'
check "unconfirmed CLI default" "$default_run" '[]'
check "unknown CLI execution" "$default_run | .runs[0].substitutionAllowed=true | .runs[0].executedModel=null" '[]'
check "pinned model suffix" '.policy="claude (claude-sonnet-5:2026)" | .routes[0].model="claude-sonnet-5:2026" | .runs[0].model=.routes[0].model | .runs[0].executedModel=.routes[0].model' '["claude"]'
finish
