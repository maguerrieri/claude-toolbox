#!/usr/bin/env bash
# Tests for scripts/issue-status.sh, against a stub gh that serves fixture
# issues in the shapes GitHub's REST API returned on 2026-12-21 and applies a
# PATCH to them the way its docs say. Needs jq. Run it under macOS's /bin/bash
# 3.2 too, with a PATH of /bin:/usr/bin plus jq's directory.
#
#   bash plugins/ticket-workflow/tests/test-issue-status.sh
set -u

here=$(cd "$(dirname "$0")" && pwd)
plugin=$(cd "$here/.." && pwd)
script="$plugin/scripts/issue-status.sh"
tmp=$(mktemp -d) || exit 1
[ -n "$tmp" ] && [ -d "$tmp" ] || exit 1
trap 'rm -rf "${tmp:?}"' EXIT
. "$here/lib.sh"

# Issues are $S/<owner>/<repo>/<n>.json, and <n>.subs and <n>.blocked hold the
# names of the issues in a list, one a line. A flag file that isn't empty is
# on: fail-<n> fails an issue's reads, ignore-<n> answers a PATCH with success
# and changes nothing (as GitHub does for a status it can't set), refuse-<n>
# fails a PATCH, and hook-<n> is sourced after one. Every PATCH is logged to
# $S/writes.
cat >"$tmp/gh" <<'STUB_EOF'
#!/usr/bin/env bash
cd "$S" || exit 1
target='' page=1 status=''
for a in "$@"; do
	case $a in
	graphql) cat graphql.json; [ ! -s graphql.fail ]; exit ;;
	repos/*) target=${a#repos/} ;;
	page=*) page=${a#page=} ;;
	status=*) status=${a#status=} ;;
	esac
done
repo=${target%%/issues*} rest=${target#*/issues}
rest=${rest#/}
n=${rest%%/*}
broken() { echo 'gh: Bad Gateway (HTTP 502)' >&2; exit 1; }
members() { # members <file>: the page of issue objects its lines name
	[ "$page" = 1 ] && [ -f "$1" ] || { echo '[]'; exit; }
	while read -r ref; do cat "${ref%#*}/${ref#*#}.json"; done <"$1" | jq -cs .
}
case " $* " in
*" --method PATCH "*)
	echo "$repo#$n $status" >>writes
	[ ! -s "refuse-$n" ] || { echo 'gh: Validation Failed (HTTP 422)' >&2; exit 1; }
	if [ ! -s "ignore-$n" ]; then
		jq -c --arg s "$status" '.status = {id: 9, name: $s, category: "x"} | .state = "open" | .state_reason = "reopened"' "$repo/$n.json" >new && mv new "$repo/$n.json"
	fi
	[ ! -s "hook-$n" ] || . "./hook-$n"
	exit
	;;
esac
case $rest in
'') [ ! -s fail-list ] || broken; [ "$page" = 1 ] && jq -cs . "$repo"/*.json || echo '[]' ;;
*/sub_issues) [ ! -s "fail-subs-$n" ] || broken; members "$repo/$n.subs" ;;
*/blocked_by) [ ! -s "fail-blocked-$n" ] || broken; members "$repo/$n.blocked" ;;
*) [ ! -s "fail-$n" ] && [ -f "$repo/$n.json" ] || broken; cat "$repo/$n.json" ;;
esac
STUB_EOF
chmod +x "$tmp/gh"
export ISSUE_STATUS_GH="$tmp/gh"
unset PR_NOTIFIER_AGY_TURN

planning() { # planning <permission> <status>...
	local p=$1
	shift
	printf '%s\n' "$@" | jq -cRn --arg p "$p" '{data: {repository: {viewerPermission: $p, planningStatuses: {nodes: [inputs | select(. != "") | {name: .}]}}}}' >"$S/graphql.json"
}

fixture=0
reset() { # a fresh fixture directory
	fixture=$((fixture + 1))
	S=$tmp/s$fixture
	mkdir -p "$S/o/r" "$S/o/other"
	export S
	: >"$S/writes"
	planning WRITE Draft Backlog Todo 'In progress' 'In review' Done 'Not planned' Duplicate
}
flag() { echo "${2:-on}" >"$S/$1"; } # flag <name> [content]
unflag() { : >"$S/$1"; }

# issue <n> <status> [jq edits]: an open issue of o/r with no parent. The
# status `unset` is a null, and `blind` leaves the key out.
issue() {
	jq -cn --argjson n "$1" --arg s "$2" '{number: $n, id: ($n + 7000), title: "Issue \($n)", state: "open", state_reason: null,
		repository_url: "https://api.github.com/repos/o/r", body: null, updated_at: "2026-12-0\($n % 9 + 1)T00:00:00Z",
		status: {id: 1, name: $s, category: "x"},
		sub_issues_summary: {total: 0, completed: 0, percent_completed: 0},
		issue_dependencies_summary: {blocked_by: 0, total_blocked_by: 0, blocking: 0, total_blocking: 0}}
		| if $s == "unset" then .status = null elif $s == "blind" then del(.status) else . end | '"${3:-.}" >"$S/o/r/$1.json"
}
edit() { # edit <owner/repo> <n> <jq edits>
	jq -c "$3" "$S/$1/$2.json" >"$S/new" && mv "$S/new" "$S/$1/$2.json"
}
parent() { # parent <parent> <child>...: native sub-issues, both ways
	local p=$1 c
	shift
	for c in "$@"; do
		echo "o/r#$c" >>"$S/o/r/$p.subs"
		edit o/r "$c" ".parent_issue_url = \"https://api.github.com/repos/o/r/issues/$p\""
	done
	edit o/r "$p" ".sub_issues_summary.total = $(wc -l <"$S/o/r/$p.subs")"
}
blocked() { # blocked <n> <owner/repo#n>
	echo "$2" >>"$S/o/r/$1.blocked"
	edit o/r "$1" '.issue_dependencies_summary.total_blocked_by = 1'
}
body() { edit o/r "$1" ".body = $(printf '%s' "$2" | jq -Rs .)"; }

run() { # run <command> [arguments]: its exit code, output in $tmp/out, stderr in $tmp/err
	local c=$1
	shift
	bash "$script" "$c" -R github.com/o/r "$@" >"$tmp/out" 2>"$tmp/err"
	echo $?
}
says() { if grep -Fxq -- "$1" "$tmp/out"; then echo yes; else echo "no: $(tr '\n' '/' <"$tmp/out")"; fi; }
writes() { tr '\n' ',' <"$S/writes"; }
status_of() { jq -r '"\(.state) \(.status.name)"' "$S/o/r/$1.json"; }
dropped='.state = "closed" | .state_reason = "not_planned"'
pull='.pull_request = {url: "x"} | del(.status)'

# check: the issue's own status.
reset
for s in unset Backlog Todo 'In progress' 'In review'; do
	issue 1 "$s"
	record 0 "check: $s is clear" "$(run check 1)"
	record yes "check: prints $s" "$(says "issue #1 open $s")"
done
issue 1 Draft
record 4 'check: a Draft is for the owner to decide' "$(run check 1)"
record yes 'check: says draft' "$(says draft)"
issue 1 Draft "$dropped"
record 0 'check: a closed issue never asks for promotion' "$(run check 1)"
issue 1 Todo "$pull"
record 1 'check: a pull request is no issue' "$(run check 1)"

# check: reads that show no status. Only GraphQL can say there are none.
issue 1 blind
record 1 'check: blind where statuses exist pauses' "$(run check 1)"
planning WRITE
record 0 'check: blind with statuses confirmed off is clear' "$(run check 1)"
record yes 'check: prints none' "$(says 'issue #1 open none')"
cat >"$S/graphql.json" <<'JSON_EOF'
{"data":{"repository":null},"errors":[{"extensions":{"code":"undefinedField"},"message":"Field 'planningStatuses' doesn't exist on type 'Repository'"}]}
JSON_EOF
flag graphql.fail
record 0 'check: a host without the field has no statuses' "$(run check 1)"
echo '{"message":"GitHub GraphQL is not available from Claude Code sessions"}' >"$S/graphql.json"
record 1 'check: blind with GraphQL refused pauses' "$(run check 1)"
for answer in null '{}' '{"nodes":null}'; do
	echo "{\"data\":{\"repository\":{\"viewerPermission\":\"WRITE\",\"planningStatuses\":$answer}}}" >"$S/graphql.json"
	record 1 "check: a status list of $answer proves nothing" "$(run check 1)"
done
issue 1 unset
record 0 'check: unset needs no GraphQL' "$(run check 1)"
for name in On-hold 'QA 2' "Won't do" none 'a|b:Draft' 'Draft?'; do
	issue 1 Todo ".status.name = $(printf '%s' "$name" | jq -Rs .)"
	record 0 "check: a status named $name is clear" "$(run check 1)"
done
for shape in '.status = "Draft"' '.status = {id: 1}' '.status = {name: 7}' '.status = {name: ""}' '.repository_url = "https://evil.example/repos/o/r"' '.parent_issue_url = "nonsense"' '.number = 2'; do
	issue 1 Todo "$shape"
	record 1 "check: an unknown shape pauses ($shape)" "$(run check 1)"
done
reset
record 1 'check: a failed read pauses' "$(run check 1)"

# check: parents.
reset
issue 1 Todo; issue 2 Draft; parent 2 1
record 3 'check: a Todo child of a Draft parent is held' "$(run check 1)"
record yes 'check: names the parent' "$(says 'held by #2: Draft, parent of #1')"
edit o/r 1 '.status.name = "Draft"'
record 3 'check: a held Draft is held, not offered' "$(run check 1)"
edit o/r 2 '.status.name = "Todo"'
issue 3 Draft; parent 3 2
record 3 'check: a Draft grandparent holds' "$(run check 1)"
edit o/r 3 '.state = "closed"'
record 4 'check: a closed grandparent does not' "$(run check 1)"
flag fail-2
record 1 'check: an unreadable parent pauses' "$(run check 1)"
record '' 'check: writes nothing' "$(writes)"

# check: an epic and its children.
reset
issue 1 Draft; issue 2 Draft; issue 3 'In progress'; issue 4 Done '.state = "closed" | .state_reason = "completed"'
parent 1 2 3 4
body 1 '- #3: intake. Depends on #2.
- #3 after #2'
record 4 'check: a Draft epic is not held by its own children' "$(run check 1)"
record yes 'check: lists a Draft child' "$(says 'child #2 Draft: Issue 2')"
record yes 'check: lists an active child' "$(says 'child #3 In progress: Issue 3')"
record 0 'check: leaves out a closed child' "$(grep -c '#4' "$tmp/out")"
blocked 1 'o/r#2'
record 3 'check: a native entry counts, for a sub-issue too' "$(run check 1)"
flag fail-subs-1
record 3 'check: a native hold stands when sub-issues cannot be read' "$(run check 1)"
: >"$S/o/r/1.blocked"; edit o/r 1 '.issue_dependencies_summary.total_blocked_by = 0'
record 1 'check: unreadable sub-issues pause' "$(run check 1)"
body 1 'Depends on #2'
record 1 'check: and leave its text undecided' "$(run check 1)"

# check: prerequisites, and the grammar of the body's directives.
reset
issue 1 Todo; issue 5 Draft; issue 6 Todo
blocked 1 'o/r#5'
record 3 'check: a native Draft prerequisite holds' "$(run check 1)"
flag fail-blocked-1
record 1 'check: unreadable prerequisites pause' "$(run check 1)"
while IFS='|' read -r want text; do
	issue 1 Todo
	body 1 "$(printf '%b' "$text")"
	jq -c '.repository_url = "https://api.github.com/repos/o/other"' "$S/o/r/6.json" >"$S/o/other/6.json"
	record "$want" "check: body '$text'" "$(run check 1)"
done <<'BODY_EOF'
3|Depends on #5
3|depends on: #5.
3|**Blocked by** #5
3|- After #5 lands
3|Start after PRs #6, #5 merge: conflicts
3|Depends on #6 (PR #6) and #5.
3|Depends on #6\nand #5.
3|Depends on o/r#5
3|Part of epic #6. Depends on #5
0|Depends on #6. See #5
0|Depends on #6\n\nRelated: #5
0|Depends on #6\n- #5 is related
0|A regression after the work in #5
0|Mentions #5 only
0|```\nDepends on #5\n```
3|```\ncode\n```\nDepends on #5
0|Depends on abc#5
0|Depends on #56x
3|- ```sh\n  foo\n  ```\n\nDepends on #5
0|- ```\n  Depends on #5\n  ```
3|```code``` first\n\nDepends on #5
3|Depends on:\n- #6\n- #5
3|Depends on:\n\n* [ ] #6.\n* [ ] #5.
3|## Blocked by\n\n#5
3|**Depends on:**\n1. PR #6\n2. o/r#5
0|Depends on:\n- #6\n\nRelated:\n- #5
0|## Depends on\n\n## Notes\n- #5
3|Depends on https://github.com/o/r/issues/5
3|After [the draft](https://github.com/o/r/issues/6), blocked by [it](https://github.com/o/r/issues/5#issuecomment-1)
3|After [#5](https://github.com/o/r/issues/5)
0|Depends on https://example.com/o/r/issues/5
0|Depends on #6\nBlocks #5
0|Depends on #6\nRelated work: #5
0|Depends on #6\n**Next up:** #5
0|Depends on #6\n  \nand #5
3|Depends on #6 and\nRelated: #5
0|#8 depends on #5
0|- **#8** is blocked by #5
3|#1 depends on #5
3|#8 landed, and this depends on #5
0|- [ ] #6\n- [x] #8: intake. After #5
3|- [ ] Depends on #5
0|- [ ] #8 depends on:\n  - #5
3|- [ ] #8\nDepends on #5
3|- [ ] #8\nAfter #5 lands
0|- [ ] #8\n  blocked by #5
3|Depends on _#5_
3|Blocked by __o/r#5__
3|After `#5`
3|After **#5**
3|After [PR #5](https://github.com/o/r/issues/5)
0|Depends on foo_#5
0|Depends on:\n- #6\n\n- See #5
3|Depends on:\n- #6\n\n- #5
0|Depends on:\nthe refactor in #6\n- See #5
3|Depends on:\n- #6\n  and more\n- the work in #5
0|#8 depends on:\n- #5
0|- #8 depends on:\n  - #5
0|- #8: blocked by #5
3|- [ ] #8\n**After:** #5
3|- [ ] #8\nAfter PR #5 lands
3|- [ ] #8\nAfter [#5](https://github.com/o/r/issues/5)
0|- [ ] #8\n  Depends on: #5
0|- [ ] #8: parser\n  - Depends on #5
0|- [ ] #8: parser\n\n  Depends on #5
0|- [ ] #8: parser\n  - notes\n    - Blocked by:\n      - #5
0|1. [ ] #8: parser\n\t* after #5
0|  - [ ] #8: parser\n\t- Depends on #5
0|Depends on #6\nCloses #5
3|- [ ] #8: parser\n- Depends on #5
3|- [ ] #8: parser\n\nDepends on #5
3|  - [ ] #8: parser\n  - Depends on #5
3|- [ ] #8: parser\n> Depends on #5
3|- [ ] #8: parser\n  - notes\n- [ ] the login\n  - Depends on #5
3|- #8 landed, and this depends on\n  #5
3|- #8 landed, and this\n  depends on #5
3|Blocked by:\n- #6\n  - after #5
0|Depends on #6, blocks #5
0|Depends on #6 and blocks #5
0|Depends on #6, required by #5
0|Depends on #6; blocks: #5
3|Blocks #6, depends on #5
3|Depends on #5, blocks #6
3|Depends on #6, blocks #8, and depends on #5
3|Depends on #6, blocks #8, after #5
3|Depends on #6 (blocks #8) and #5
3|Depends on the blocking fix in #5
0|- [ ] #8\n  **Blocked by:**\n  - #5
3|- the login work\n  Depends on: #5
3|* **Blocked by:** *#5*
0|This is not blocked by #5
0|No longer blocked by #5 and #56
0|Depends on #6, not blocked by #5
3|Not blocked by #6 but depends on #5
3|Not blocked by #6 and depends on #5
0|~~Depends on #5~~ Done
0|<!-- Depends on #5\nand so on -->\nText
3|<!-- a --> Depends on #5 <!-- b -->
0|Depends on [#5](https://github.com/o/other/issues/6)
0|Depends on [#5](https://example.com/o/r/issues/5)
3|Depends on [#6](https://github.com/o/r/issues/5)
3|[Depends on #5](https://github.com/o/r/issues/5)
3|Depends on [the parser](https://github.com/o/r/pull/5/files)
3|After [the parser](https://github.com/o/r/issues/5)
3|[Depends on the parser](https://github.com/o/r/issues/5)
0|Depends on [PR #6 (fixes #5)](https://github.com/o/other/pull/6)
3|Depends on #6 (not blocked by #8) and #5
0|Not blocked by:\n- #5
0|**No longer blocked by:**\n\n- #5
0|Depends on #6\nAfter merging: follow up in #5
BODY_EOF
body 1 'Depends on #6'; body 6 'Depends on #5'
record 3 'check: a prerequisite that is held holds' "$(run check 1)"
record yes 'check: says how it got there' "$(says 'held by #5: Draft, prerequisite of #6')"
body 5 'Depends on #1'
record 3 'check: a cycle ends' "$(run check 1)"
edit o/r 5 '.status.name = "Todo"'
record 0 'check: a cycle with no Draft is clear' "$(run check 1)"
body 1 'Depends on #99'
record 1 'check: an unreadable prerequisite pauses' "$(run check 1)"
issue 5 Draft; body 1 'Depends on #99 and #5'
record 3 'check: a hold stands beside a failed read' "$(run check 1)"
issue 5 Draft "$pull"; body 1 'Depends on #5'
record 0 'check: a pull request holds nothing' "$(run check 1)"

# check: a missing count is no zero, except on a host that predates statuses.
reset
issue 1 Todo; issue 5 Draft
blocked 1 'o/r#5'
edit o/r 1 'del(.issue_dependencies_summary, .sub_issues_summary)'
record 3 'check: no dependency count, so the list is read' "$(run check 1)"
edit o/r 1 '.issue_dependencies_summary = {total_blocked_by: 2}'
issue 5 Todo
record 1 'check: a list shorter than its count pauses' "$(run check 1)"
issue 5 Draft
edit o/r 1 'del(.issue_dependencies_summary)'
flag fail-blocked-1; flag fail-subs-1
record 1 'check: and an unread list pauses' "$(run check 1)"
planning WRITE
edit o/r 1 'del(.status)'
record 0 'check: neither statuses nor counts is an old host' "$(run check 1)"

# check: the same number in another repository is another issue.
reset
issue 1 Todo; issue 5 Draft
jq -c '.repository_url = "https://api.github.com/repos/o/other" | .status.name = "Todo"' "$S/o/r/5.json" >"$S/o/other/5.json"
blocked 1 'o/other#5'
record 0 'check: follows a prerequisite into its own repository' "$(run check 1)"
for name in _infra foo_ my__repo; do
	mkdir -p "$S/o/$name"
	jq -c ".repository_url = \"https://api.github.com/repos/o/$name\" | .status.name = \"Draft\"" "$S/o/r/5.json" >"$S/o/$name/5.json"
	issue 1 Todo; body 1 "Depends on **o/$name#5**"
	record 3 "check: a repository named $name" "$(run check 1)"
done
issue 1 Todo; blocked 1 'o/other#5'
edit o/other 5 '.status.name = "Draft"'
edit o/r 5 '.status.name = "Todo"'
record 3 'check: and is held by it there' "$(run check 1)"
record yes 'check: names that repository' "$(says 'held by o/other#5: Draft, prerequisite of #1')"

# support.
reset
record 0 'support: write access and both statuses' "$(run support)"
planning READ Draft Todo
record 3 'support: read access' "$(run support)"
planning WRITE Backlog Todo
record 3 'support: no Draft' "$(run support)"
planning WRITE
record 3 'support: no statuses' "$(run support)"
echo '{"message":"refused"}' >"$S/graphql.json"
record 1 'support: no answer' "$(run support)"

# drafts.
reset
issue 1 Draft; issue 2 Todo; issue 3 unset; issue 4 Todo "$pull"; issue 5 Draft
record 0 'drafts: lists' "$(run drafts)"
record '#1 2026-12-02 Issue 1,#5 2026-12-06 Issue 5,' 'drafts: only the Drafts' "$(tr '\n' ',' <"$tmp/out")"
issue 3 blind
record 1 'drafts: a blind list is no empty one' "$(run drafts)"
flag fail-list
record 1 'drafts: a failed list' "$(run drafts)"

# draft: a new issue, a dropped one, and what it won't touch.
for s in unset Backlog; do
	reset
	issue 1 "$s"
	record 0 "draft: a new issue, $s" "$(run draft 1)"
	record 'open Draft' "draft: $s is a Draft" "$(status_of 1)"
	record 0 'draft: again' "$(run draft 1)"
	record 'o/r#1 Draft,' 'draft: again writes nothing' "$(writes)"
done
reset
issue 1 'Not planned' "$dropped"
record 0 'draft: a dropped idea is reopened' "$(run draft 1)"
record 'open Draft' 'draft: under its own number' "$(status_of 1)"
reset
issue 1 Todo; issue 2 'In progress'; issue 3 'In review'
issue 4 Done '.state = "closed" | .state_reason = "completed"'
issue 5 Duplicate '.state = "closed" | .state_reason = "duplicate"'
issue 6 unset '.state = "closed"'
issue 7 Todo "$pull"
for i in 1 2 3 4 5 6 7; do record 3 "draft: refuses #$i" "$(run draft "$i")"; done
record 3 'draft: --from-todo takes no active work' "$(run draft 2 --from-todo)"
issue 8 Backlog
planning WRITE Todo
record 3 'draft: no Draft status here' "$(run draft 8)"
echo '{}' >"$S/graphql.json"
record 1 'draft: support unknown' "$(run draft 8)"
record yes 'draft: still names the new issue' "$(says 'remaining #8: open Backlog')"
record '' 'draft: refusals write nothing' "$(writes)"

# draft: failures after creation and after reopening, then a retry.
reset
issue 1 Backlog; flag ignore-1
record 4 'draft: an ignored status is no success' "$(run draft 1)"
record yes 'draft: reports the real state' "$(says 'remaining #1: open Backlog')"
unflag ignore-1
record 0 'draft: the retry takes the same number' "$(run draft 1)"
reset
issue 1 'Not planned' "$dropped"
flag hook-1 'jq -c ".status.name = \"Todo\"" o/r/1.json >new && mv new o/r/1.json'
record 4 'draft: reopened, but not as a Draft' "$(run draft 1)"
record yes 'draft: says so' "$(says 'remaining #1: open Todo')"
unflag hook-1
record 3 'draft: Todo looks like queued work' "$(run draft 1)"
record 0 'draft: --from-todo finishes it' "$(run draft 1 --from-todo)"
reset
issue 1 'Not planned' "$dropped"
flag hook-1 'jq -c ".status.name = \"Not planned\"" o/r/1.json >new && mv new o/r/1.json'
record 4 'draft: reopened with its old status' "$(run draft 1)"
unflag hook-1
record 0 'draft: the retry finishes that too' "$(run draft 1)"
issue 2 'Not planned'
record 3 'draft: Not planned but never reopened is not ours' "$(run draft 2)"
reset
issue 1 Backlog; flag hook-1 'echo on >fail-1'
record 4 'draft: an unread result is unknown' "$(run draft 1)"
record yes 'draft: says unknown' "$(says 'remaining #1: its state is unknown')"
unflag fail-1; unflag hook-1
record 0 'draft: the next run finds it' "$(run draft 1)"
record yes 'draft: with nothing to do' "$(says 'unchanged #1 open Draft')"

# promote: one issue.
reset
issue 1 Draft
record 0 'promote: one issue' "$(run promote 1)"
record yes 'promote: ready' "$(says 'ready #1')"
record 'open Todo' 'promote: reaches Todo' "$(status_of 1)"
record 0 'promote: again' "$(run promote 1)"
record yes 'promote: a repeat still reports' "$(says 'ready #1')"
record 'o/r#1 Todo,' 'promote: a repeat writes nothing' "$(writes)"
issue 2 Draft '.state = "closed"'; issue 3 Todo "$pull"
record 3 'promote: a closed issue' "$(run promote 2)"
record 3 'promote: a pull request' "$(run promote 3)"
record 1 'promote: an unreadable issue' "$(run promote 9)"
record 'o/r#1 Todo,' 'promote: refusals write nothing' "$(writes)"

# promote: an epic with mixed children, the parent last.
epic() {
	reset
	issue 1 Draft
	issue 2 Draft; issue 3 Draft; issue 4 'In progress'; issue 5 Backlog; issue 6 Draft
	issue 7 Done '.state = "closed" | .state_reason = "completed"'; issue 8 unset
	parent 1 2 3 4 5 6 7 8
}
confirmed='1 --child 2 --child 3 --exclude 6'
epic
record 3 'promote: an unnamed Draft child' "$(run promote 1 --child 2 --child 3)"
record 1 'promote: names it' "$(grep -c '#6 is a Draft that neither' "$tmp/err")"
record 3 'promote: a number that is no child' "$(run promote $confirmed --child 99)"
record '' 'promote: neither writes' "$(writes)"
record 0 'promote: an epic' "$(run promote $confirmed --child 4 --child 5 --child 7 --child 8)"
record 'o/r#2 Todo,o/r#3 Todo,o/r#1 Todo,' 'promote: only the Drafts, the parent last' "$(writes)"
for line in 'promoted #2' 'promoted #3' 'unchanged #4 open In progress' 'unchanged #5 open Backlog' 'unchanged #7 closed Done' 'unchanged #8 open unset' 'excluded #6 open Draft' 'promoted #1' 'ready #1'; do
	record yes "promote: prints $line" "$(says "$line")"
done
record 'open Draft' 'promote: an excluded child stays a Draft' "$(status_of 6)"

# promote: a partial run, then its repeat.
for how in ignore refuse; do
	epic
	flag "$how-3"
	record 4 "promote: a child's write fails ($how)" "$(run promote $confirmed)"
	record yes 'promote: names what remains' "$(says 'remaining #3: open Draft')"
	record yes 'promote: is incomplete' "$(says 'incomplete #1')"
	record 'open Draft' 'promote: the parent waits' "$(status_of 1)"
	unflag "$how-3"
	record yes 'promote: and the parent with it' "$(says 'remaining #1: waiting for its sub-issues')"
	record 0 'promote: the repeat' "$(run promote $confirmed)"
	record 'o/r#2 Todo,o/r#3 Todo,o/r#3 Todo,o/r#1 Todo,' 'promote: does only what is missing' "$(writes)"
done
epic
flag fail-2; flag fail-3
record 1 'promote: no child can be read' "$(run promote $confirmed)"
record '' 'promote: so it wrote nothing' "$(writes)"
epic
flag hook-1 'echo on >fail-1'
record 4 'promote: the last write goes unread' "$(run promote $confirmed)"
unflag fail-1; unflag hook-1
record 0 'promote: the repeat finds it done' "$(run promote $confirmed)"
record yes 'promote: and reports ready' "$(says 'ready #1')"

# promote: the package changes on the way.
epic
issue 9 Draft; flag hook-3 'echo "o/r#9" >>o/r/1.subs'
record 4 'promote: a Draft added midway' "$(run promote $confirmed)"
record 'open Draft' 'promote: keeps the parent a Draft' "$(status_of 1)"
epic
flag hook-3 'jq -c ".status.name = \"Draft\"" o/r/2.json >new && mv new o/r/2.json'
record 4 'promote: a child sent back midway' "$(run promote $confirmed)"
record 'open Draft' 'promote: keeps the parent a Draft too' "$(status_of 1)"
record yes 'promote: tells it from a failed write' "$(says 'remaining #2: went back to Draft')"
record yes 'promote: and the parent waits for it' "$(says 'remaining #1: waiting for its sub-issues')"
epic
flag hook-2 'jq -c ".status.name = \"Draft\"" o/r/4.json >new && mv new o/r/4.json'
record 4 'promote: a queued child sent back before its turn' "$(run promote $confirmed --child 4)"
record yes 'promote: is a newer decision' "$(says 'remaining #4: went back to Draft')"
record 'open Draft' 'promote: so it stays' "$(status_of 4)"
epic
flag hook-1 'jq -c ".number = 77" o/r/1.json >new && mv new o/r/1.json'
record 4 'promote: the parent transferred after its write' "$(run promote $confirmed)"
record yes 'promote: is not ready' "$(says 'remaining #1: is now o/r#77')"
record 1 'promote: says so once' "$(grep -c 'remaining #1:' "$tmp/out")"

for how in '.state = \"closed\" | .status.name = \"Not planned\"' '.number = 77'; do
	epic
	flag hook-3 "jq -c \"$how\" o/r/1.json >new && mv new o/r/1.json"
	record 4 "promote: the parent goes away midway ($how)" "$(run promote $confirmed)"
	record yes 'promote: so it is not ready' "$(says 'incomplete #1')"
done
epic
flag hook-2 'jq -c ".parent_issue_url = \"https://api.github.com/repos/o/r/issues/50\"" o/r/3.json >new && mv new o/r/3.json'
record 4 'promote: a child moved to another epic midway' "$(run promote $confirmed)"
record yes 'promote: says so' "$(says 'remaining #3: is no longer a sub-issue of #1')"
record 'open Draft' 'promote: and leaves it alone' "$(status_of 3)"
epic
flag hook-2 'jq -c ".number = 77" o/r/3.json >new && mv new o/r/3.json'
record 4 'promote: a child transferred midway' "$(run promote $confirmed)"
record yes 'promote: says where it went' "$(says 'remaining #3: is now o/r#77')"
record 'open Draft' 'promote: and leaves that alone too' "$(status_of 3)"
for back in 2 1; do
	epic
	edit o/r 1 '.status.name = "Todo"'
	flag hook-3 "jq -c '.status.name = \"Draft\"' o/r/$back.json >new && mv new o/r/$back.json"
	record 4 "promote: a queued epic, #$back sent back midway" "$(run promote $confirmed)"
	record 'open Draft' "promote: #$back stays a Draft" "$(status_of $back)"
done
epic
edit o/r 1 '.status.name = "Todo"'
record 0 'promote: a queued epic with Draft children' "$(run promote $confirmed)"
record yes 'promote: is ready' "$(says 'ready #1')"
epic
flag hook-3 'jq -c ".sub_issues_summary.total = 9" o/r/1.json >new && mv new o/r/1.json'
record 4 'promote: a sub-issue added midway that it is not shown' "$(run promote $confirmed)"
record 'open Draft' 'promote: keeps the parent a Draft as well' "$(status_of 1)"
epic
flag hook-3 'jq -c ".state = \"closed\"" o/r/1.json >new && mv new o/r/1.json'
run promote $confirmed >/dev/null
record 'remaining #1: closed Draft' 'promote: a closed parent is only remaining' "$(grep '#1' "$tmp/out" | head -n 1)"
epic
edit o/r 1 '.sub_issues_summary.total = 9'
record 1 'promote: a sub-issue it is not shown' "$(run promote $confirmed)"
record '' 'promote: stops it before any write' "$(writes)"
epic
edit o/r 2 '.parent_issue_url = null | .status.name = "Todo"'; edit o/r 3 '.status.name = "Todo"'
record 3 'promote: refused with nothing written or unread' "$(run promote $confirmed)"
epic
edit o/r 1 'del(.sub_issues_summary)'
record 3 'promote: no sub-issue count hides no Draft' "$(run promote 1)"

# promote: sub-issues elsewhere, and below a child.
epic
jq -c '.repository_url = "https://api.github.com/repos/o/other"' "$S/o/r/2.json" >"$S/o/other/2.json"
echo 'o/other#2' >>"$S/o/r/1.subs"
record 3 'promote: a Draft child in another repository' "$(run promote $confirmed)"
record '' 'promote: never writes by number alone' "$(writes)"
epic
issue 9 Draft; parent 2 9
record 0 'promote: a child with children' "$(run promote $confirmed)"
record yes 'promote: says they are not covered' "$(says "note #2 has sub-issues of its own, which this doesn't cover")"

# Usage, and an Antigravity turn.
reset
issue 1 Draft
for args in 'check' 'check x' 'check 0' 'check 1 2' 'check 1 --child 2' 'support 1' 'drafts 1' 'draft' 'draft 1 --child 2' 'promote 1 --child' 'promote 1 --child 1' 'promote 1 --child 2 --exclude 2' 'promote 1 --from-todo' 'launch 1'; do
	record 2 "usage: $args" "$(run $args)"
done
for where in 'o/r' 'github.com/o/..' 'github.com/o/r;x' '-R' "github.com/o/r
x"; do
	bash "$script" check -R "$where" 1 >/dev/null 2>&1
	record 2 "usage: -R $where" "$?"
done
export PR_NOTIFIER_AGY_TURN=1
record 5 'agy: draft' "$(run draft 1)"
record 5 'agy: promote' "$(run promote 1)"
record 4 'agy: check reads' "$(run check 1)"
unset PR_NOTIFIER_AGY_TURN
record '' 'usage and agy write nothing' "$(writes)"

finish
