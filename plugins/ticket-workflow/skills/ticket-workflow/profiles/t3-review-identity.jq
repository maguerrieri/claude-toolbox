# Join trusted T3 observations to ONE saved launch. The caller verifies the
# account, mapping sources, answer and reviewed range or document first (t3-review.md).
def present: type == "string" and test("\\S");
def hex40: type == "string" and test("^[0-9a-f]{40}\\z");
# The two subject forms, as review-families.jq defines them.
def pinned:
  if has("subject")
  then (has("base") | not) and (.head | hex40) and
       (.subject | type == "object" and keys == ["id","kind"] and .kind == "document" and (.id | hex40))
  else ([.base,.head] | all(hex40)) and .base != .head end;
def scope:
  if has("subject") and has("base") then null
  elif has("subject") then {subject,head} else {base,head} end;
def valid_t3_id: present and . != "unknown" and (test("\\s|[[:cntrl:]]") | not);
def valid_options:
  type == "object" and all(to_entries[];
    (.key | present) and (.value | type == "string" or type == "boolean" or type == "number"));
def valid_launch:
  (.provider | present and . != "unknown") and (.model | valid_t3_id) and
  pinned and
  ((has("options") | not) or (.options | valid_options)) and
  ((has("canonicalModel") | not) or (.canonicalModel | valid_t3_id));
def valid_mapping:
  type == "object" and keys == ["canonicalModel","executedModel","model","options","provider"] and
  (.provider | present and . != "unknown") and
  ([.model,.executedModel,.canonicalModel] | all(valid_t3_id)) and
  (.options | valid_options);
def effective_options:
  if type == "array" and all(.[]; type == "object" and (.id | present) and has("value"))
     and (length == (map(.id) | unique | length))
  then map({key:.id,value}) | from_entries else null end;

# Project only selector launch fields, even on error. A saved result must
# never supply an identity or substitution grant for another assessment.
.launch as $saved
| ($saved | if type != "object" then {} else {reviewer,provider,model} + scope
   + (if has("options") then {options} else {} end)
   + (if has("canonicalModel") then {canonicalModel} else {} end) end) as $l
| (.receipt | objects // {}) as $receipt
| (.task | objects // {}) as $t
| (.run | objects // {}) as $r
| .mappings as $maps
| ($l.options // {}) as $approved
| ($t.options | effective_options) as $effective
| $l + {taskId:$t.taskId, runId:$r.runId, executedModel:$r.executedModel,
        effectiveOptions:$effective, outcome:"reviewed"}
| if $saved != $l or ($l | valid_launch | not)
  then .outcome = "invalid launch fields"
  elif $l.reviewer != "t3" or ([$t.status,$r.status] | any(. != "completed"))
     or ([$t.taskId,$r.runId] | all(present) | not)
     or $t.childRunId != $r.runId or $t.providerInstanceId != $l.provider
     or $r.providerInstanceId != $l.provider or $t.model != $l.model or $r.model != $l.model
  then .outcome = "unmatched completed run"
  elif $receipt.taskId != $t.taskId or $receipt.runId != $r.runId or
       $receipt.launch != $l or $receipt.reviewed != true
  then .outcome = "unverified launch or reviewed " +
    (if $l | has("subject") then "document" else "range" end)
  elif ($r.executedModel | present | not) then .outcome = "missing executed model"
  elif $r.executedModel == "unknown" then .outcome = "unknown executed model"
  elif ($r.executedModel | valid_t3_id | not) then .outcome = "invalid executed model"
  elif $approved != $effective then .outcome = "unverified effective options"
  elif ($maps | type) != "array" then .outcome = "missing mapping inventory"
  elif ($maps | any(valid_mapping | not)) then .outcome = "invalid mapping inventory"
  else
    [$maps[] | select(.provider == $l.provider and .model == $l.model and
                      .options == $approved and .executedModel == $r.executedModel)] as $matches
    | if ($matches | length) > 1 then .outcome = "ambiguous execution identity"
      elif $matches == [] then .
      else .identity = ($matches[0] + {taskId,runId} + scope) end
  end
