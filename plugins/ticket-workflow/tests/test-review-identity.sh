#!/usr/bin/env bash
set -eu
set -o pipefail
here=$(cd "$(dirname "$0")" && pwd)
. "$here/lib.sh"
profiles="$here/../skills/ticket-workflow/profiles"
selector="$profiles/review-families.jq"
adapter="$profiles/t3-review-identity.jq"
plan=$(jq -nc '{
 base:("a"*40),head:("b"*40),authors:["gpt"],substantive:true,
 routes:[{reviewer:"t3",provider:"first",model:"claude-opus-5-5",allowed:true},
         {reviewer:"t3",provider:"antigravity",model:"gemini-4-neon",allowed:true,options:{thought_level:"high"}}]}')
# Independent host observations, not values inferred from the execution spelling.
fixture=$(jq -nc '{
 task:{taskId:"task",childRunId:"turn",status:"completed",providerInstanceId:"antigravity",
       model:"gemini-4-neon",options:[{id:"thought_level",value:"high"}]},
 run:{runId:"turn",status:"completed",providerInstanceId:"antigravity",model:"gemini-4-neon",
      executedModel:"gemini-4-neon-high"},
 mappings:[{provider:"antigravity",model:"gemini-4-neon",options:{thought_level:"high"},
            executedModel:"gemini-4-neon-high",canonicalModel:"gemini-4-neon"}]}')
review() { # label, host mutation, expected, optional run mutation, optional projection
 local launches result
 launches=$(echo "$plan" | jq -cf "$selector" | jq -c .launch)
 result=$(echo "$fixture" | jq -c --argjson entries "$launches" '
    .launch=$entries[1] | .receipt={launch:.launch,taskId:"task",runId:"turn",reviewed:true} | '"$2" |
  jq -cf "$adapter" | jq -c --argjson p "$plan" --argjson entries "$launches" '
    . as $review | $p | .runs=[($entries[0]+{outcome:"reviewed",taskId:"other",runId:"first",effectiveOptions:{},executedModel:$entries[0].model}),$review]
    | '"${4:-.}" | jq -cf "$selector" | jq -c "${5:-.report[1].credit}")
 record "$3" "$1" "$result"
}
review Neon . '["gemini-4-neon","gemini-4-neon-high",["claude","gemini"],0]' . \
 '[.report[1].model,.report[1].executedModel,.covered,.shortfall]'
coverage='[.report[1].credit,.report[1].reason,.covered,.shortfall]'
wrong_proof='[false,"unverified execution identity",["claude"],1]'
wrong_options='[false,"unverified effective options",["claude"],1]'
review "explicit High cannot use default proof" '.mappings[0].options={}' "$wrong_proof" . "$coverage"
review "explicit High requires task selection" '.task.options=[]' "$wrong_options" . "$coverage"

# Exercise the guide's verified default with the same raw IDs as explicit High.
# Keep the launch independent of the evidence being tested.
default_review() {
 local plan="$plan" fixture="$fixture"
 plan=$(echo "$plan" | jq -c '.routes[1].options={}')
 fixture=$(echo "$fixture" | jq -c '.task.options=[] | .mappings[0].options={}')
 review "$@"
}
example=$(extract_block "$profiles/t3-review.md" '"options":{}')
record "$(echo "$fixture" | jq -Sc '.mappings[0] | .options={}')" "documented default mapping" \
 "$(printf '%s\n' "$example" | jq -Sc .)"
record "$(echo "$fixture" | jq -Sc '.mappings[0]')" "documented selected mapping" \
 "$(extract_block "$profiles/t3-review.md" '"options":{"thought_level":"high"}' | jq -Sc .)"
default_review "verified provider default" . \
 '[{},{},"gemini-4-neon-high","gemini-4-neon",true,["claude","gemini"],0]' . \
 '[.report[1] | .options,.effectiveOptions,.executedModel,.resolvedModel,.credit] + [.covered,.shortfall]'
default_review "no default evidence" '.mappings=[]' "$wrong_proof" . "$coverage"
# Without credit the row's family is unknown, but the ID that ran still publishes as its own family.
withheld=$(record() { printf '%s\n' "$3"; }; default_review row '.mappings=[]' '' . '.report[1]')
record '[false,"unknown","submit","Local review by gemini-4-neon-high (gemini family)"]' "withheld review names what ran" \
 "$(echo "$withheld" | jq -c --slurpfile published <(echo "$withheld" | jq '{
 base:("a"*40),head:("b"*40),ordinal:1,authorized:true,complete:true,publicSafe:true,state:"open",current:("b"*40),
 number:1,actor:"example-bot",bot:"example-bot",reviews:[],historyComplete:true,attempt:"new",findings:[],
 model:.executedModel,family:(.executedModel|split("-")[0]),
 limits:"No credit: the default level was not noted before dispatch."}' | jq -f "$profiles/review-publication.jq") '
 [.credit,.family,($published[0] | .action,(.payload.body | split("\n")[0]))]')"
default_review "missing task options" 'del(.task.options)' "$wrong_options" . "$coverage"
default_review "explicit proof for default" '.mappings[0].options={thought_level:"high"}' "$wrong_proof" . "$coverage"
default_review "unexpected High selection" '.task.options=[{id:"thought_level",value:"high"}]' "$wrong_options" . "$coverage"
default_review "default changes model" '.mappings[0].canonicalModel="gemini-other"' \
 '[false,"unauthorized substitution",["claude"],1]' . "$coverage"
# Reusing a previous result as the saved launch must never supply proof or a grant.
review "inherited proof" '
 .launch.identity=(.mappings[0]+{base:.launch.base,head:.launch.head,taskId:"task",runId:"turn"}) |
 .receipt.launch=.launch | .mappings=[]' '[false,"invalid launch fields"]' . '.report[1] | [.credit,.reason]'
review "inherited grant" '
 .launch.substitutionAllowed=true | .receipt.launch=.launch | .mappings[0].canonicalModel="gemini-other"' \
 '[false,"invalid launch fields"]' . '.report[1] | [.credit,.reason]'
review "missing execution" 'del(.run.executedModel)' '"missing executed model"' . '.report[1].reason'
review "blank execution" '.run.executedModel=" "' '"missing executed model"' . '.report[1].reason'
review "task model mismatch" '.task.model="other"' '"unmatched completed run"' . '.report[1].reason'
# Exercise the standalone adapter even where the selector would skip the launch.
for change in '.=null' '.=[]' '.canonicalModel="bad id"' '.provider="unknown"' '.model="bad id"' '.model="bad\nid"' \
 '.provider=""' '.model="unknown"' '.base=null' '.head="bad"' '.base=.head' \
 '.options={bad:null}' '.options={bad:{}}' '.options={"":1}'; do
 record 'invalid launch fields' "invalid launch $change" "$(echo "$fixture" | jq -c --argjson p "$plan" '
   .launch=($p.routes[1]+{base:$p.base,head:$p.head} | del(.allowed) | '"$change"') |
   .receipt={launch:.launch,taskId:"task",runId:"turn",reviewed:true}' | jq -cf "$adapter" | jq -r .outcome)"
done
# Check the adapter directly. The selector would skip a different reviewer.
record 'unmatched completed run' "wrong reviewer" "$(echo "$fixture" | jq -c --argjson p "$plan" '
 .launch=($p.routes[1]+{reviewer:"codex",base:$p.base,head:$p.head} | del(.allowed)) |
 .receipt={launch:.launch,taskId:"task",runId:"turn",reviewed:true}' | jq -cf "$adapter" | jq -r .outcome)"
review "rejected exact ID" '.run.executedModel=.run.model | .receipt.reviewed=false' \
 '[false,null,"unknown","gemini-4-neon",{"thought_level":"high"},"unverified launch or reviewed range"]' . \
 '.report[1] | [.credit,.resolvedModel,.family,.executedModel,.effectiveOptions,.reason]'
review "rejected variant" . '[null,"unknown","partial"]' '.runs[1].outcome="partial"' \
 '.report[1] | [.resolvedModel,.family,.reason]'
for mutation in '.task.status="pending"' '.run.status="failed"' '.run.runId="stale"' \
 '.receipt.launch.head="old"' '.receipt.launch.options={}' '.receipt.taskId="stale"' \
 '.receipt.runId="stale"' '.receipt.reviewed=false' 'del(.receipt)' \
 '.task.providerInstanceId="other"' '.run.providerInstanceId="other"' '.run.model="other"' \
 '.task.options[0].value="low"' '.task.options+=.task.options' 'del(.task.options)' \
 'del(.run.executedModel)' '.run.executedModel="gemini-4-neon-turbo"' '.mappings=[]' \
 '.mappings[0].provider="other"' '.mappings[0].model="other"' \
 '.mappings += [.mappings[0]+{canonicalModel:"gemini-4-carbon"}]' \
 '.mappings[0].canonicalModel="gpt-6"' '.run.executedModel=.run.model | .task.options=[]'; do
 review "reject host $mutation" "$mutation" false
done
for mutation in 'del(.runs[1].identity)' '.runs[1].identity.provider="wrong"' \
 '.runs[1].identity.base=.head' '.runs[1].identity.head=.base' '.runs[1].identity.options={}' \
 '.runs[1].identity.taskId="old"' '.runs[1].identity.runId="old"' '.runs[1].identity.model="other"' \
 '.runs[1].identity.executedModel="other"' '.runs[1].runId=""' '.runs[1].outcome="partial"' \
 '.runs[1].base=.head' '.runs[1].head=.base' '.runs[1].provider="wrong"' \
 '.runs[1].effectiveOptions={}' '.routes[1].options={thought_level:"low"}'; do
 review "reject run $mutation" . false "$mutation"
done
for malformed in 'del(.mappings)' '.mappings={}' '.mappings+=[null]' '.mappings[0].account="other"' \
 '.mappings+=[.mappings[0]|del(.options)]' '.mappings+=[.mappings[0]|.options={bad:null}]'; do
 review "invalid inventory $malformed" "$malformed" false
done
review "exact conflicting proof" '.run.executedModel=.run.model | .mappings[0] |= (.executedModel=.model | .canonicalModel="gemini-other")' false '.runs[1].substitutionAllowed=true'
review "base ID with options" '.run.executedModel=.run.model | .mappings=[]' true
review "exact with no task" '.run.executedModel=.run.model' false 'del(.runs[1].taskId)'
review "unknown sentinel" '.run.executedModel="unknown" | .mappings[0].executedModel="unknown"' false
review "unknown raw ID" '.run.executedModel="unknown" | .mappings=[]' '[false,"unknown executed model"]' . '.report[1] | [.credit,.reason]'
review "unrecognized canonical family" '.mappings[0].canonicalModel="opaque"' '"conflicting execution identity"' . '.report[1].reason'
review "suffix plus grant alone" '.mappings=[]' false '.runs[1].substitutionAllowed=true'
review "unknown selector ID" . '[false,"unknown executed model"]' '.runs[1].executedModel="unknown"' '.report[1] | [.credit,.reason]'
review "unknown variant reason" '.mappings=[]' '"unverified execution identity"' . '.report[1].reason'
# A document subject: the same joins, keyed on the document's id instead of a range.
change_plan=$plan
plan=$(echo "$plan" | jq -c 'del(.base) | .subject={kind:"document",id:("c"*40)}')
review "document variant" . '[["claude","gemini"],{"kind":"document","id":"'"$(printf 'c%.0s' $(seq 40))"'"},false]' . \
 '[.covered,.subject,has("base")]'
review "document launch keys" . '["head","model","options","provider","reviewer","subject"]' . '.launch[1]|keys'
review "document proof for another draft" . false '.runs[1].identity.subject.id=("d"*40)'
review "document proof with a range" . false '.runs[1].identity.base=("a"*40)'
review "document run for another draft" . false '.runs[1].subject.id=("d"*40)'
review "document run with a base" . false '.runs[1].base=("a"*40)'
review "document malformed receipt" '.receipt=[]' '"unverified launch or reviewed document"' . '.report[1].outcome'
for change in '.subject=null' '.subject.kind="change"' '.subject.id="short"' '.subject.extra=1' \
 '.base=("a"*40)' '.head="bad"'; do
 record 'invalid launch fields' "invalid document launch $change" "$(echo "$fixture" | jq -c --argjson p "$plan" '
   .launch=($p.routes[1]+{subject:$p.subject,head:$p.head} | del(.allowed) | '"$change"') |
   .receipt={launch:.launch,taskId:"task",runId:"turn",reviewed:true}' | jq -cf "$adapter" | jq -r .outcome)"
done
plan=$change_plan
# Unrelated provider, opaque requested and executed IDs, typed options.
plan=$(echo "$plan" | jq -c '.routes[1] |= . + {provider:"lab",model:"slot/42",canonicalModel:"gemini-test",options:{depth:3,fast:false}}')
fixture=$(echo "$fixture" | jq -c '
 (.task,.run) |= .+{providerInstanceId:"lab",model:"slot/42"} |
 .task.options=[{id:"fast",value:false},{id:"depth",value:3}] |
 .run.executedModel="urn:engine/09" |
 .mappings=[{provider:"lab",model:"slot/42",options:{depth:3,fast:false},
             executedModel:"urn:engine/09",canonicalModel:"gemini-test"}]')
review opaque . true
default_review "opaque provider default" . \
 '[true,null,["claude","gemini"],0]' . "$coverage"
review "opaque exact" '.run.executedModel=.run.model | .mappings=[]' \
 '[true,"slot/42","gemini-test","gemini"]' . '.report[1] | [.credit,.executedModel,.resolvedModel,.family]'
review "opaque exact conflicting proof" '
 .run.executedModel=.run.model | .mappings[0] |= (.executedModel=.model | .canonicalModel="gemini-other")' \
 '[false,"conflicting execution identity"]' '.runs[1].substitutionAllowed=true' '.report[1] | [.credit,.reason]'
record '["first"]' "opaque route needs a known family" "$(echo "$plan" |
 jq -c '.routes[1].canonicalModel="opaque"' | jq -cf "$selector" | jq -c '[.launch[].provider]')"

# Exercise both boundaries independently. A repeated malformed ID is still invalid.
for bad in '"Gemini 4 Neon (High)"' '"unknown "' '"urn:engine/09\n"' '"bad\u0001id"' '"bad\u00a0id"'; do
 review "malformed execution $bad" ".run.executedModel=$bad | .mappings[0].executedModel=.run.executedModel" \
  '[false,"invalid executed model"]' . '.report[1] | [.credit,.outcome]'
 review "malformed proof $bad" . '[false,"invalid executed model"]' \
  ".runs[1].executedModel=$bad | .runs[1].identity.executedModel=.runs[1].executedModel | .runs[1].substitutionAllowed=true" \
  '.report[1] | [.credit,.reason]'
done
for field in model executedModel canonicalModel; do
 review "invalid mapping $field" ".mappings += [.mappings[0] | .$field=\"bad id\"]" \
  '"invalid mapping inventory"' . '.report[1].outcome'
done
for bad in '[]' '"failed"' 'false' '42'; do
 for field in task run receipt; do
  expected='"unmatched completed run"'
  if [ "$field" = receipt ]; then expected='"unverified launch or reviewed range"'; fi
  review "malformed $field $bad" ".$field=$bad" "$expected" . '.report[1].outcome'
 done
done
review "stale options" . true '.runs+=[.runs[1]+{options:{depth:4}}]'
review "stale canonical" . true '.runs+=[.runs[1]+{canonicalModel:"claude-other"}]'
review "resolved substitute" '.mappings[0].canonicalModel="gemini-other"' '"gemini-other"' '.runs[1].substitutionAllowed=true' '.report[1].resolvedModel'
review "opaque option type" '.task.options[1].value="3"' false
review "opaque writer" . false '.authors=["gpt","gemini"]' '.covered|index("gemini")!=null'
review "conflicting known family" '.run.executedModel="gpt-6" | .mappings[0].executedModel="gpt-6"' false
review "substitution without approval" '.mappings[0].canonicalModel="gemini-other"' false
review "authorized substitution" '.mappings[0].canonicalModel="gemini-other"' true '.runs[1].substitutionAllowed=true'
review "cross family substitution" '.mappings[0].canonicalModel="claude-other"' false '.runs[1].substitutionAllowed=true'
# Another provider uses a string option and an unrelated execution namespace.
plan=$(echo "$plan" | jq -c '.routes[1] |= . + {provider:"studio",model:"engine@1",options:{mode:"slow"}}')
fixture=$(echo "$fixture" | jq -c '
 (.task,.run) |= .+{providerInstanceId:"studio",model:"engine@1"} |
 .task.options=[{id:"mode",value:"slow"}] | .run.executedModel="build@29" |
 .mappings=[{provider:"studio",model:"engine@1",options:{mode:"slow"},
             executedModel:"build@29",canonicalModel:"gemini-test"}]')
review "second opaque provider" . true
review "foreign account mapping" '.mappings[0].provider="lab"' false
# Plain route: no planned-option check can mask these identity checks.
plan=$(echo "$plan" | jq -c '.routes[1]={reviewer:"t3",provider:"antigravity",model:"gemini-4",allowed:true}')
fixture=$(echo "$fixture" | jq -c '
 (.task,.run) |= .+{providerInstanceId:"antigravity",model:"gemini-4"} |
 .task.options=[] | .run.executedModel="gemini-4-pro" |
 .mappings=[{provider:"antigravity",model:"gemini-4",options:{},
             executedModel:"gemini-4-pro",canonicalModel:"gemini-4-pro"}]')
grant='.runs[1].substitutionAllowed=true'
review "plain verified replacement" . true "$grant"
review "plain missing substitute" '.mappings=[]' false "$grant"
review "plain reserved level" '.run.executedModel="gemini-4-high"' false "$grant"
review "plain reported option" '.task.options=[{id:"thought_level",value:"pro"}]' false "$grant"
review "plain planned option mismatch" '.mappings[0].options={thought_level:"pro"}' false "$grant"
review "plain conflicting variant" '.mappings+=[.mappings[0]+{canonicalModel:"gemini-4"}]' false "$grant"
review "null launch options" '.launch.options=null | .receipt.launch=.launch | .run.executedModel=.run.model' false
review "null launch canonical" '.launch.canonicalModel=null | .receipt.launch=.launch | .run.executedModel=.run.model' false
review "plain exact" '.run.executedModel=.run.model | .mappings=[]' true
for field in taskId runId effectiveOptions; do
 review "plain missing $field" '.run.executedModel=.run.model' false "del(.runs[1].$field)"
done
review "unexpected options reported" '.task.options=[{id:"mode",value:"pro"}]' '{"mode":"pro"}' . '.report[1].effectiveOptions'
for change in '.model="bad id" | .canonicalModel="gemini-other"' '.model="bad\nid" | .canonicalModel="gemini-other"' \
 '.provider="unknown"' '.model="unknown" | .canonicalModel="gemini-other"' '.canonicalModel="gemini-other"' '.thoughtLevel="high"' '.options=null' '.options=[]' '.options={bad:null}' '.options={bad:{}}' '.canonicalModel="claude-other"' '.allowed=false'; do
 record '"fallback"' "skip $change" "$(echo "$plan" | jq -c '.routes += [.routes[1]+{provider:"fallback"}] | .routes[1] |= ('"$change"')' | jq -cf "$selector" | jq -c '.launch[1].provider')"
done
plan=$(echo "$plan" | jq -c '.routes[1].options={}')
review "explicit empty options" '.run.executedModel=.run.model | .mappings=[]' true
# Both files define the subject helpers, which must stay the same, comments aside.
subject_helpers() { awk '/^def hex40:/{on=1} /^def (families|valid_t3_id)/{on=0} on && !/^#/' "$1"; }
record yes "subject helpers match the selector's" \
	"$([ -n "$(subject_helpers "$adapter")" ] && [ "$(subject_helpers "$adapter")" = "$(subject_helpers "$selector")" ] && echo yes || echo no)"
finish
