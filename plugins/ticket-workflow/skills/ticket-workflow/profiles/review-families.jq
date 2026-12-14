# Default REVIEW_BOT. See default.md for trusted inputs and host evidence.
# A subject is a change (top-level distinct `base` and `head`) or a document
# (`subject` {kind, id} and `head`, no `base`); default.md's *Subjects* defines them.
def hex40: type == "string" and test("^[0-9a-f]{40}\\z");
def pinned:
  if has("subject")
  then (has("base") | not) and (.head | hex40) and
       (.subject | type == "object" and keys == ["id","kind"] and .kind == "document" and (.id | hex40))
  else ([.base,.head] | all(hex40)) and .base != .head end;
# The fields that name what was reviewed. Null for a record holding both forms.
def scope:
  if has("subject") and has("base") then null
  elif has("subject") then {subject,head} else {base,head} end;
def families: ["claude","gpt","gemini"];
def family:
  if type != "string" then "unknown"
  else (split("-")[0]) as $prefix
  | if (families | index($prefix)) != null and test("^[a-z]+-[A-Za-z0-9._:/-]+\\z")
    then $prefix else "unknown" end end;

# Preserve preference order when removing duplicate slots and launches.
def distinct:
  reduce .[] as $item ([]; if index($item) == null then . + [$item] else . end);

def requests:
  .policy as $p
  | if $p == "off" or (($p == null or $p == "auto") and .substantive == false)
    then {mode:"skipped",slots:[]}
    elif $p == null or $p == "auto" or $p == "always" then
      if .unknown then {mode:"unknown authorship",slots:[]}
      else {mode:"automatic",slots:[.target[] | {family:.}]} end
    else
      ($p | split(",") | map([capture("^ *(?<reviewer>codex|agy|claude)( +\\((?<pin>[A-Za-z0-9][A-Za-z0-9._:/-]*)\\))? *\\z")][0])) as $list
      | if ($list | length == 0 or any(. == null)) then {mode:"invalid policy",slots:[]}
        else {mode:"explicit",slots:($list | distinct)} end
    end;

def cli_family: {claude:"claude",codex:"gpt",agy:"gemini"}[.reviewer];

# Canonical IDs establish family. Raw IDs remain the launch and audit keys.
def present: type == "string" and test("\\S");
def valid_t3_id: present and . != "unknown" and (test("\\s|[[:cntrl:]]") | not);
def canonical: if has("canonicalModel") then .canonicalModel else .model end;
def valid_options:
  type == "object" and all(to_entries[];
    (.key | present) and (.value | type == "string" or type == "boolean" or type == "number"));

def select_route($slot):
  [(.routes // [])[]
   | select(type == "object" and .allowed == true)
   | select(.provider | present)
   | select(if .reviewer == "t3" then
       .provider != "unknown" and (.model | valid_t3_id) and
       (keys - ["reviewer","provider","model","canonicalModel","options","allowed"] | length == 0)
     else (.model | type == "string" and test("^[A-Za-z0-9][A-Za-z0-9._:/-]*\\z")) end)
   | select(.reviewer == "t3" or .reviewer == "codex" or .reviewer == "agy" or .reviewer == "claude")
   | select(.reviewer == "t3" or (.model | family) == "unknown" or
            (.model | family) == cli_family)
   | select((has("options") | not) or (.reviewer == "t3" and (.options | valid_options)))
   | select((has("canonicalModel") | not) or
            (.reviewer == "t3" and (.model | family) == "unknown" and
             (.canonicalModel | family) != "unknown"))
   | select(if $slot.family then .reviewer != "agy" and (canonical | family) == $slot.family
            else .reviewer == $slot.reviewer and ($slot.pin == null or .model == $slot.pin) end)
   | {reviewer,provider,model} +
     (if has("options") then {options} else {} end) +
     (if has("canonicalModel") then {canonicalModel} else {} end)][0];

# Resolve a verified execution to a canonical ID, or explain why we cannot.
# An authorization flag cannot establish identity. CLI adapters retain their
# existing exact/pinned and explicitly authorized substitution contract.
def resolve($slot; $run):
  $run.executedModel as $id | $run.identity as $proof
  | if ($id | present | not) then {reason:"missing executed model"}
    elif $id == "unknown" then {reason:"unknown executed model"}
    elif $slot.pin != null and $id != $slot.pin then {reason:"model mismatch"}
    elif .reviewer != "t3" then
      if $id == .model or $run.substitutionAllowed == true then {actual:$id}
      else {reason:"model mismatch"} end
    elif ($id | valid_t3_id | not) then {reason:"invalid executed model"}
    elif ([$run.taskId,$run.runId] | all(present) | not)
    then {reason:"missing launch identity"}
    elif $run.effectiveOptions != (.options // {}) then {reason:"unverified effective options"}
    elif $id == .model and ($run | has("identity") | not) then {actual:canonical}
    elif ($proof | type) != "object" then {reason:"unverified execution identity"}
    elif $proof.taskId != $run.taskId or $proof.runId != $run.runId or
         $proof.provider != .provider or $proof.model != .model or
         $proof.options != (.options // {}) or $proof.options != $run.effectiveOptions or
         ($proof | scope) != ($run | scope) or $proof.executedModel != $id
    then {reason:"unmatched identity evidence"}
    elif ($proof.canonicalModel | family) == "unknown" or
         ($id == .model and $proof.canonicalModel != canonical) or
         (($id | family) != "unknown" and ($id | family) != ($proof.canonicalModel | family))
    then {reason:"conflicting execution identity"}
    elif $proof.canonicalModel != canonical and $run.substitutionAllowed != true
    then {reason:"unauthorized substitution"}
    else {actual:$proof.canonicalModel} end;

def assess($input; $slot):
  ($input | select_route($slot)) as $r
  | if $r == null then $slot + {outcome:"unavailable or restricted",credit:false}
    else
      ([$input.runs[]? | select(.reviewer == $r.reviewer and .provider == $r.provider and
        .model == $r.model and .options == $r.options and .canonicalModel == $r.canonicalModel and
        scope == ($input | scope))] | last) as $run
      | (if $run.outcome == "reviewed" then $r | resolve($slot; $run) else {} end) as $result
      | ($result.actual | family) as $actual
      | $r + {expected:($r | canonical | family), family:$actual, executedModel:$run.executedModel,
          outcome:($run.outcome // "missing"), credit:(
            $r.reviewer != "agy" and $run.outcome == "reviewed" and
            ($actual == ($r | canonical | family) or
             ($slot.family == null and $slot.pin == null and $r.model == "unknown" and
              $actual == ($r | cli_family))) and
            $result.reason == null and
            ($input.unknown | not) and ($input.target | index($actual)) != null)}
      | if .reviewer == "t3" then
          .effectiveOptions = $run.effectiveOptions | .resolvedModel = $result.actual
        else . end
      | if .credit then .
        elif $run == null then .reason = "no matching launch and " +
          (if $input | has("subject") then "document" else "range" end)
        elif .outcome != "reviewed" then .reason = .outcome
        elif $result.reason then .reason = $result.reason
        elif $actual == "unknown" then .reason = "unknown executed model"
        elif $input.unknown then .reason = "unknown authorship"
        else .reason = "ineligible reviewer or family" end
    end;

if pinned then .
elif has("subject") then error("expected a document subject and a pinned head, without a base")
else error("expected distinct pinned commit ids") end
| .unknown = ((.authors | length) == 0 or ((.authors - families) | length) > 0)
| .target = (if .unknown then families else families - .authors end)
| . as $input
| requests as $plan
| [$plan.slots[] | assess($input; .)] as $report
| (families - (families - [$report[] | select(.credit) | .family])) as $covered
| ($input | scope) + {authors,unknown,mode:$plan.mode,
   launch:([$plan.slots[] as $slot | $input | select_route($slot)
           | select(. != null) | . + ($input | scope)] | distinct),
   report:$report, covered:$covered, missing:(if $plan.mode == "skipped" then [] else .target - $covered end),
   shortfall:(if $plan.mode == "skipped" then 0 else [0,2 - ($covered | length)] | max end)}
