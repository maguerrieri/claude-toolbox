# Default REVIEW_BOT. See default.md for trusted inputs and host evidence.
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

def thought_levels: ["low","medium","high","xhigh"];
def antigravity: .reviewer == "t3" and .provider == "antigravity" and (.model | family) == "gemini";

# A shared prefix alone proves neither a level nor a distinct model.
# Known levels and reported option spellings always need level evidence.
def model_error($slot; $run):
  (.model + "-") as $prefix
  | $run.executedModel as $id
  | (antigravity and ($id | type == "string" and startswith($prefix))) as $shared
  | if $slot.pin != null then
      if $id == $slot.pin then null else "model mismatch" end
    elif .thoughtLevel != null and
         ($run.catalogVariant != .catalogVariant or $run.driverKind != .driverKind or
          $run.thoughtLevel != .thoughtLevel or $run.effectiveThoughtLevel != .thoughtLevel)
    then "unverified Gemini thought level"
    elif $id == .model or (.catalogVariant != null and $id == .catalogVariant) then null
    elif $shared and ($run.catalogVariant == $id or
         any((thought_levels[], $run.thoughtLevel, $run.effectiveThoughtLevel) | strings;
             $id == ($prefix + .))) then "unverified Gemini thought level"
    elif $run.substitutionAllowed != true then "model mismatch"
    elif $shared and $run.substitutionModel != $id then "unverified substitutionModel"
    else null end;

def select_route($slot):
  [(.routes // [])[]
   | select(type == "object" and .allowed == true)
   | select(.provider | type == "string" and test("\\S"))
   | select(.model | type == "string" and test("^[A-Za-z0-9][A-Za-z0-9._:/-]*\\z"))
   | select(.reviewer == "t3" or .reviewer == "codex" or .reviewer == "agy" or .reviewer == "claude")
   | select(.reviewer == "t3" or (.model | family) == "unknown" or
            (.model | family) == cli_family)
   | select(if $slot.family then .reviewer != "agy" and (.model | family) == $slot.family
            else .reviewer == $slot.reviewer and ($slot.pin == null or .model == $slot.pin) end)
   | if has("thoughtLevel") or has("catalogVariant") then
       select(antigravity and .driverKind == "antigravity" and (.thoughtLevel | IN(thought_levels[])) and
              .catalogVariant == (.model + "-" + .thoughtLevel))
       | {reviewer,provider,model,driverKind,thoughtLevel,catalogVariant}
     else {reviewer,provider,model} end][0];

def assess($input; $slot):
  ($input | select_route($slot)) as $r
  | if $r == null then $slot + {outcome:"unavailable or restricted",credit:false}
    else
      ([$input.runs[]? | select(.reviewer == $r.reviewer and .provider == $r.provider and
        .model == $r.model and .head == $input.head and .base == $input.base)] | last) as $run
      | ($run.executedModel | family) as $actual
      | ($r | model_error($slot; $run)) as $error
      | $r + {expected:($r.model | family), family:$actual, executedModel:$run.executedModel,
          outcome:($run.outcome // "missing"), credit:(
            $r.reviewer != "agy" and $run.outcome == "reviewed" and
            ($actual == ($r.model | family) or
             ($slot.family == null and $slot.pin == null and $r.model == "unknown" and
              $actual == ($r | cli_family))) and
            ($error == null) and
            ($input.unknown | not) and ($input.target | index($actual)) != null)}
      | if .thoughtLevel != null then .effectiveThoughtLevel = $run.effectiveThoughtLevel else . end
      | if .credit then .
        elif $run == null then .reason = "no matching launch and range"
        elif .outcome != "reviewed" then .reason = .outcome
        elif $actual == "unknown" then .reason = "missing or unknown executed model"
        elif $error then .reason = $error
        elif $input.unknown then .reason = "unknown authorship"
        else .reason = "ineligible reviewer or family" end
    end;

if ([.base,.head] | all(type == "string" and test("^[0-9a-f]{40}\\z"))) and .base != .head
then . else error("expected distinct pinned commit ids") end
| .unknown = ((.authors | length) == 0 or ((.authors - families) | length) > 0)
| .target = (if .unknown then families else families - .authors end)
| . as $input
| requests as $plan
| [$plan.slots[] | assess($input; .)] as $report
| (families - (families - [$report[] | select(.credit) | .family])) as $covered
| {base,head,authors,unknown,mode:$plan.mode,
   launch:([$plan.slots[] as $slot | $input | select_route($slot)
           | select(. != null) | . + {base:$input.base, head:$input.head}] | distinct),
   report:$report, covered:$covered, missing:(if $plan.mode == "skipped" then [] else .target - $covered end),
   shortfall:(if $plan.mode == "skipped" then 0 else [0,2 - ($covered | length)] | max end)}
