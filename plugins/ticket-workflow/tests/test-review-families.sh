#!/usr/bin/env bash
set -u
here=$(cd "$(dirname "$0")" && pwd)
. "$here/lib.sh"
profile="$here/../skills/ticket-workflow/profiles/review-families.jq"
base=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
head=bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
check() {
	local result
	result=$(jq -nc --arg base "$base" --arg head "$head" '
		{base:$base,head:$head,authors:["gpt"],substantive:true,
		 routes:[{reviewer:"claude",provider:"seat-a",model:"claude-opus-5",allowed:true},
		         {reviewer:"codex",provider:"seat-b",model:"gpt-6",allowed:true},
		         {reviewer:"t3",provider:"seat-c",model:"gemini-4",allowed:true}]}
		| .runs=[.routes[] | . + {base:$base,head:$head,executedModel:.model,outcome:"reviewed"}]
		| '"$2" | jq -cf "$profile" | jq -c "${4:-.covered}")
	record "$3" "$1" "$result"
}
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
neon='.routes[2] |= . + {provider:"antigravity",driverKind:"antigravity",model:"gemini-4-neon",
                          thoughtLevel:"high",catalogVariant:"gemini-4-neon-high"}
 | .runs[2] += .routes[2] | .runs[2] += {executedModel:"gemini-4-neon-high",effectiveThoughtLevel:"high"}'
future="$neon"' | (.routes[2],.runs[2]) |= . + {model:"gemini-7-example-preview",
  thoughtLevel:"medium",catalogVariant:"gemini-7-example-preview-medium"}
 | .runs[2] += {executedModel:"gemini-7-example-preview-medium",effectiveThoughtLevel:"medium"}'
check "future model and level" "$future" '["claude","gemini"]'
check "retain planned variant" "$future" '"gemini-7-example-preview-medium"' '.launch[1].catalogVariant'
for invalid in 'del(.routes[2].catalogVariant)' 'del(.routes[2].thoughtLevel)' \
 '.routes[2].thoughtLevel="turbo"' '.routes[2].driverKind="other"' \
 '.routes[2].catalogVariant="gemini-7-other-medium"' '.routes[2].thoughtLevel=null'; do
 check "skip malformed route: $invalid" "$future | $invalid | .runs=[]" '["claude"]' '[.launch[].reviewer]'
done
check "invalid route cannot shadow fallback" "$future"' | .runs=[] | .routes += [.routes[2]] | .routes[2].thoughtLevel="bad"' '"medium"' '.launch[1].thoughtLevel'
check "unknown suffix with grant" "$future"' | .runs[2] += {executedModel:"gemini-7-example-preview-turbo",substitutionAllowed:true}' '["claude"]'
check "shared prefix catalog substitution" "$future"' | .runs[2] += {executedModel:"gemini-7-example-preview-pro",substitutionModel:"gemini-7-example-preview-pro",substitutionAllowed:true}' '["claude","gemini"]'
for change in 'del(.runs[2].substitutionAllowed)' '.runs[2].substitutionModel="gemini-7-other"' \
 '.runs[2].effectiveThoughtLevel="pro"' '.runs[2].catalogVariant=.runs[2].executedModel' \
 '.runs[2].executedModel="gemini-7-example-preview-high" | .runs[2].substitutionModel=.runs[2].executedModel'; do
 check "ambiguous substitution: $change" "$future"' | .runs[2] += {executedModel:"gemini-7-example-preview-pro",substitutionModel:"gemini-7-example-preview-pro",substitutionAllowed:true} | '"$change" '["claude"]'
done
for change in 'del(.routes[2].catalogVariant)' 'del(.runs[2].catalogVariant)' \
 '.routes[2].driverKind="other"' 'del(.runs[2].driverKind)' \
 '.routes[2].catalogVariant="gemini-7-other-medium"' '.runs[2].catalogVariant="gemini-7-other-medium"' \
 '.runs[2].executedModel="gemini-7-example-preview-high" | .runs[2].substitutionAllowed=true' \
 '(.routes[2],.runs[2]) |= . + {thoughtLevel:"turbo",catalogVariant:"gemini-7-example-preview-turbo"}
  | .runs[2] += {executedModel:"gemini-7-example-preview-turbo",effectiveThoughtLevel:"turbo"}'; do
 check "future variant withheld: $change" "$future | $change" '["claude"]'
done
check "independent real substitution" "$future"' | .runs[2] += {executedModel:"gemini-7-other",substitutionAllowed:true}' '["claude","gemini"]'
check "Neon High alongside Claude" "$neon" \
 '["high","gemini-4-neon","gemini-4-neon-high",true,["claude","gemini"],[],0]' \
 '[.launch[1].thoughtLevel,.report[1].model,.report[1].executedModel,.report[1].credit,.covered,.missing,.shortfall]'
for change in 'del(.routes[2].thoughtLevel)' 'del(.runs[2].effectiveThoughtLevel)' \
 '.runs[2].thoughtLevel="low"' 'del(.runs[2].thoughtLevel)' \
 'del(.runs[2].effectiveThoughtLevel) | .runs[2].substitutionAllowed=true' \
 '.routes[2].thoughtLevel="low"' '.runs[2].effectiveThoughtLevel="medium"' \
 '.runs[2].executedModel="gemini-4-neon-turbo"' '.runs[2].executedModel="gemini-4-carbon-high"' \
 'del(.runs[2].executedModel)' '.runs[2].provider="other"' \
 '.routes[2].provider="other" | .runs[2].provider="other"' \
 '.routes[2].allowed=false' '.runs[2].base=.head' '.runs[2].head=.base' '.runs[2].outcome="partial"'; do
 check "Neon withheld: $change" "$neon | $change" '[["claude"],1]' '[.covered,.shortfall]'
done
check "Neon exact execution still works" "$neon | del(.routes[2].thoughtLevel,.routes[2].catalogVariant) | .runs[2].executedModel=.routes[2].model" '["claude","gemini"]'
check "explain missing effective level" "$neon | del(.runs[2].effectiveThoughtLevel)" \
 '"unverified Gemini thought level"' '.report[1].reason'
bare="$neon"' | .runs[2].executedModel=.routes[2].model'
check "verified level with base ID" "$bare" '["claude","gemini"]'
for change in 'del(.runs[2].effectiveThoughtLevel)' '.runs[2].effectiveThoughtLevel="low"' \
 '.runs[2].driverKind="other"' 'del(.runs[2].catalogVariant)' 'del(.runs[2].thoughtLevel)'; do
 check "base ID requires planned evidence: $change" "$bare | $change" '[false,"unverified Gemini thought level"]' '[.report[1].credit,.report[1].reason]'
done
check "show actual level separately" "$bare"' | .runs[2].effectiveThoughtLevel="low"' '["high","low"]' '[.report[1].thoughtLevel,.report[1].effectiveThoughtLevel]'
check "unsupported account skips to fallback" "$future"' | .routes += [.routes[2]] | .routes[2].provider="other"' '"antigravity"' '.launch[1].provider'
check "level fields on CLI route" '.routes[0].thoughtLevel="high"' '["t3"]' '[.launch[].reviewer]'
check "explain missing catalog substitute" "$future"' | .runs[2] += {executedModel:"gemini-7-example-preview-pro",substitutionAllowed:true}' '"unverified substitutionModel"' '.report[1].reason'
other_neon="$neon"' | .routes[2].provider="other" | .runs[2].provider="other"
 | del(.routes[2].thoughtLevel,.routes[2].catalogVariant,.routes[2].driverKind)'
check "other provider needs its own grant" "$other_neon" '"model mismatch"' '.report[1].reason'
check "other provider authorized substitution" "$other_neon | .runs[2].substitutionAllowed=true" '["claude","gemini"]'
check "authorized but author family" '.authors=["claude"] | .policy="claude" | .runs[0].substitutionAllowed=true | .runs[0].executedModel="claude-sonnet-5"' '"ineligible reviewer or family"' '.report[0].reason'
check "pin mismatch reason" '.policy="claude (claude-opus-5)" | .runs[0].substitutionAllowed=true | .runs[0].executedModel="claude-sonnet-5"' '"model mismatch"' '.report[0].reason'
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
