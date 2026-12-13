# Join trusted T3 observations to ONE saved launch. The caller verifies the
# account, mapping sources, answer and reviewed range first (t3-review.md).
def present: type == "string" and test("\\S");
def valid_mapping:
  type == "object" and keys == ["canonicalModel","executedModel","model","options","provider"] and
  ([.provider,.model,.executedModel,.canonicalModel] | all(present and . != "unknown")) and
  (.options | type == "object" and all(to_entries[];
    (.key | present) and (.value | type == "string" or type == "boolean" or type == "number")));
def effective_options:
  if type == "array" and all(.[]; type == "object" and (.id | present) and has("value"))
     and (length == (map(.id) | unique | length))
  then map({key:.id,value}) | from_entries else null end;

.launch as $l | .receipt as $receipt | .task as $t | .run as $r | .mappings as $maps
| ($l.options // {}) as $approved
| ($t.options | effective_options) as $effective
| $l + {taskId:$t.taskId, runId:$r.runId, executedModel:$r.executedModel,
        effectiveOptions:$effective, outcome:"reviewed"}
| if $l.reviewer != "t3" or ([$t.status,$r.status] | any(. != "completed"))
     or ([$t.taskId,$r.runId,$r.executedModel] | all(present) | not)
     or $t.childRunId != $r.runId or $t.providerInstanceId != $l.provider
     or $r.providerInstanceId != $l.provider or $t.model != $l.model or $r.model != $l.model
  then .outcome = "unmatched completed run"
  elif $receipt.taskId != $t.taskId or $receipt.runId != $r.runId or
       $receipt.launch != $l or $receipt.reviewed != true
  then .outcome = "unverified launch or reviewed range"
  elif $approved != $effective then .outcome = "unverified effective options"
  elif ($maps | type) != "array" then .outcome = "missing mapping inventory"
  elif ($maps | any(valid_mapping | not)) then .outcome = "invalid mapping inventory"
  else
    [$maps[] | select(.provider == $l.provider and .model == $l.model and
                      .options == $approved and .executedModel == $r.executedModel)] as $matches
    | if ($matches | length) > 1 then .outcome = "ambiguous execution identity"
      elif $matches == [] then .
      else .identity = ($matches[0] + {taskId,runId,base,head}) end
  end
