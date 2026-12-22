#!/usr/bin/env bash
# issue-status.sh — GitHub's Draft issue status for ticket-workflow: whether
# work on an issue may start, and the two status changes the owner decides,
# capturing a Draft and promoting it to Todo (trackers/github.md, *Draft
# issues*).
#
#   issue-status.sh check   -R <host>/<owner>/<repo> <n>
#   issue-status.sh support -R <host>/<owner>/<repo>
#   issue-status.sh drafts  -R <host>/<owner>/<repo>
#   issue-status.sh draft   -R <host>/<owner>/<repo> <n> [--from-todo]
#   issue-status.sh promote -R <host>/<owner>/<repo> <n> [--child <c>]... [--exclude <c>]...
#
# check    reads the issue, then its parent and prerequisites (native
#          blocked_by entries and the body's dependency lines), and on from
#          each open one, into other repositories on the host too. Any other
#          open Draft on the way holds the issue. Prints the issue, each hold
#          and the issue's open sub-issues, then `clear`, `held` or `draft`.
# support  whether this login can set Draft and Todo here (GraphQL).
# drafts   the open Drafts, least recently updated first.
# draft    sets Draft on a new issue (open, unset or in Backlog) or a dropped
#          one (closed as not planned, which this reopens), and reads it back.
#          --from-todo also accepts an open issue in Todo, for a capture that
#          failed halfway.
# promote  Draft to Todo: each --child first, the issue itself last, each
#          read back. Every open Draft sub-issue has to be named by --child
#          or --exclude. Only open Drafts are ever written, so a repeat does
#          what is missing. Prints promoted, unchanged, excluded, remaining
#          and note lines, then `ready #<n>` or `incomplete #<n>`. It starts
#          no work.
#
# Exit:
#   0  clear, supported, listed, or done and read back
#   1  a read failed or can't show a status, and nothing was written: pause
#   2  usage error, including a malformed value
#   3  held by another Draft (check), not available here (support), or
#      refused (draft, promote): nothing written
#   4  check: the issue is a Draft that nothing else holds, so the owner
#      decides. draft and promote: a write was tried and the result isn't
#      complete; the output says what remains
#   5  a write refused inside an Antigravity turn (below)
#
# `status: null` is an unset status and holds nothing. An issue object with
# no status key shows nothing at all, so GraphQL has to confirm that its
# repository has no statuses, or it is exit 1. GitHub ignores a status it
# can't set and still answers with success, so only a read-back counts.
#
# pr-notifier's Antigravity runner allows every script of this plugin by path,
# unreviewed. draft and promote write, so they refuse while
# PR_NOTIFIER_AGY_TURN is set, the mark the runner puts on each turn.
# ISSUE_STATUS_GH overrides the gh binary (tests); gh-rest-list.sh gets the
# same one.
set -u
export LC_ALL=C

me=issue-status.sh
usage="usage: $me check|support|drafts|draft|promote -R <host>/<owner>/<repo> [<n>] [--from-todo] [--child <c>]... [--exclude <c>]..."
die() { # die <code> <message>
	echo "$me: $2" >&2
	exit "$1"
}

# Control characters first, before any value reaches a $(…).
for arg in "$@"; do
	case $arg in *[[:cntrl:]]*) die 2 "an argument holds a control character" ;; esac
done

command=${1:-}
case $command in
check | support | drafts) ;;
draft | promote)
	[ -z "${PR_NOTIFIER_AGY_TURN:-}" ] || die 5 "refused inside an Antigravity turn: a foreign implementer doesn't change a status"
	;;
*) die 2 "$usage" ;;
esac
shift

is_number() { [[ $1 =~ ^[1-9][0-9]{0,15}$ ]]; }
has() { # has <newline-separated list> <item>
	[ -n "$2" ] || return 1
	case "
$1
" in *"
$2
"*) return 0 ;; esac
	return 1
}

where='' n='' from_todo=false children='' excluded=''
while [ $# -gt 0 ]; do
	case $command:$1 in
	*:-R)
		[ $# -ge 2 ] && [ -z "$where" ] || die 2 "$usage"
		where=$2
		shift 2
		;;
	draft:--from-todo)
		from_todo=true
		shift
		;;
	promote:--child | promote:--exclude)
		[ $# -ge 2 ] && is_number "$2" || die 2 "$1 takes an issue number"
		! has "$children" "$2" && ! has "$excluded" "$2" || die 2 "#$2 is named twice"
		if [ "$1" = --child ]; then
			children=$children${children:+$'\n'}$2
		else
			excluded=$excluded${excluded:+$'\n'}$2
		fi
		shift 2
		;;
	check:[0-9]* | draft:[0-9]* | promote:[0-9]*)
		[ -z "$n" ] && is_number "$1" || die 2 "$usage"
		n=$1
		shift
		;;
	*) die 2 "$usage" ;;
	esac
done
case $command in check | draft | promote) [ -n "$n" ] || die 2 "$usage" ;; esac
[ -n "$where" ] || die 2 "$usage"
! has "$children" "$n" && ! has "$excluded" "$n" || die 2 "#$n can't be its own sub-issue"

host_part='[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?(:[0-9]+)?'
where_re="^($host_part)/([A-Za-z0-9][A-Za-z0-9-]{0,38})/([A-Za-z0-9._-]+)\$"
[[ $where =~ $where_re ]] || die 2 "-R '$where' is not a <host>/<owner>/<repo>"
lower() { printf '%s' "$1" | tr '[:upper:]' '[:lower:]'; }
host=$(lower "${BASH_REMATCH[1]}")
repo=$(lower "${BASH_REMATCH[4]}/${BASH_REMATCH[5]}")
case $repo in */. | */..) die 2 "-R '$where' names no repo" ;; esac
case $host in
github.com) api=https://api.github.com ;;
*.ghe.com) api=https://api.$host ;;
*) api=https://$host/api/v3 ;;
esac

here=$(cd "$(dirname "$0")" && pwd)
gh_bin=${ISSUE_STATUS_GH:-gh}
tmp=$(mktemp -d) && [ -n "$tmp" ] && [ -d "$tmp" ] || die 1 "no temporary directory"
trap 'rm -rf "$tmp"' EXIT

# Issues are named by repository and number throughout, since a parent, a
# prerequisite or a sub-issue can be in another repository.
name() { # name <owner/repo> <number>: #<n> here, <owner/repo>#<n> elsewhere
	if [ "$1" = "$repo" ]; then printf '#%s' "$2"; else printf '%s#%s' "$1" "$2"; fi
}

# Shared by every filter below. `facts` prints an issue object as one line:
# repository|number|kind|state|reason|status|parent|native dependencies|sub-issues.
# A status or a count that isn't there at all is "?". Any status name is taken,
# less what would break the line. A shape it doesn't know is an error.
defs='
	def repo_of: if type == "string" and (ascii_downcase | startswith($api + "/repos/"))
		then ascii_downcase[($api + "/repos/" | length):] | select(test("\\A[a-z0-9][a-z0-9-]*/[a-z0-9._-]+\\z"))
		else empty end // error("a repository on another host, or none");
	def parent_of: if . == null then "-" else
		capture("\\A(?<r>https://.+)/issues/(?<n>[1-9][0-9]{0,15})\\z") // error("an unknown parent") | "\(.r | repo_of)#\(.n)" end;
	def count($key; $field): .[$key] | if type == "object" and (.[$field] | type) == "number" then .[$field] | tostring else "?" end;
	def status_of: if has("status") | not then "?"
		elif .status == null then "unset"
		elif (.status | type) == "object" and (.status.name | type) == "string" and .status.name != "" then
			.status.name | gsub("[[:cntrl:]|:]"; " ") | if IN("?", "unset", "none") then "status \(.)" else . end
		else error("an unknown status") end;
	def facts: if type != "object" or (.number | type) != "number" or (.state != "open" and .state != "closed") then error("not an issue") else
		[(.repository_url | repo_of), (.number | tostring),
		(if .pull_request != null then "pr" else "issue" end), .state, (.state_reason // "-"),
		(if .pull_request != null then "-" else status_of end), (.parent_issue_url | parent_of),
		count("issue_dependencies_summary"; "total_blocked_by"), count("sub_issues_summary"; "total")] | join("|") end;
	def title: (.title // "" | tostring | gsub("[[:cntrl:]]+"; " "));
'

# statuses <owner/repo>: prints ok, or why Draft and Todo can't be set there:
# `none` (the repository has no statuses), `missing` or `access`. Returns 1
# when GitHub doesn't say. gh exits non-zero on a GraphQL error but still
# prints the answer, and a host that doesn't know the field has no statuses.
statuses() {
	"$gh_bin" api graphql --hostname "$host" -f owner="${1%%/*}" -f repo="${1#*/}" -f query='
		query($owner:String!,$repo:String!){repository(owner:$owner,name:$repo){viewerPermission planningStatuses(first:50){nodes{name}}}}' \
		</dev/null >"$tmp/graphql" 2>"$tmp/err"
	jq -er -s '
		if length != 1 then error("no answer") else .[0] end
		| if (.errors // []) != [] then
			(if all(.errors[]; (.message // "") | test("\\AField .planningStatuses. doesn.t exist on type .Repository.")) then "none" else error("errors") end)
		elif (.data.repository | type) != "object" or (.data.repository | has("planningStatuses") | not) then error("no repository")
		elif (.data.repository.planningStatuses | type) != "object" or (.data.repository.planningStatuses.nodes | type) != "array" then error("no list")
		else .data.repository
			| [.planningStatuses.nodes[].name] as $names
			| if $names == [] then "none"
			elif ($names | index("Draft") and index("Todo")) | not then "missing"
			elif .viewerPermission as $p | ["ADMIN", "MAINTAIN", "WRITE", "TRIAGE"] | index($p) then "ok"
			else "access" end
		end' "$tmp/graphql" 2>/dev/null
}

no_statuses='' # repositories confirmed to have none
# settle <owner/repo>: turns a $status of "?" into "none" once GraphQL confirms
# that the repository has no statuses, or returns 1.
settle() {
	[ "$status" = "?" ] || return 0
	if ! has "$no_statuses" "$1"; then
		[ "$(statuses "$1")" = none ] || {
			echo "$me: $1 shows no status, and GitHub didn't confirm that it has none" >&2
			return 1
		}
		no_statuses=$no_statuses${no_statuses:+$'\n'}$1
	fi
	status=none
}

# read_issue <owner/repo> <number>: reads it afresh into $tmp/issue and sets
# at, num, kind, state, reason, status, parent, blocked and subs. Returns 1,
# with the reason on stderr, when the read fails or can't show a status.
read_issue() {
	"$gh_bin" api --hostname "$host" "repos/$1/issues/$2" </dev/null >"$tmp/issue" 2>"$tmp/err" || {
		echo "$me: reading $(name "$1" "$2") failed: $(head -n 1 "$tmp/err")" >&2
		return 1
	}
	jq -er -s --arg api "$api" "$defs"'if length == 1 then .[0] | facts else error("not one object") end' "$tmp/issue" >"$tmp/facts" 2>"$tmp/err" || {
		echo "$me: $(name "$1" "$2") can't be used: $(head -n 1 "$tmp/err")" >&2
		return 1
	}
	IFS='|' read -r at num kind state reason status parent blocked subs <"$tmp/facts"
	settle "$at" || return 1
	# A count that isn't there leaves the list to be read. A host that shows
	# neither statuses nor counts predates both.
	if [ "$status" = none ]; then
		[ "$blocked" != "?" ] || blocked=0
		[ "$subs" != "?" ] || subs=0
	fi
}

# read_target: read_issue for <n>, which has to be the issue that was named:
# GitHub answers for a transferred one with the issue it became.
read_target() {
	read_issue "$repo" "$n" || return 1
	[ "$at#$num" = "$repo#$n" ] || {
		echo "$me: #$n is now $at#$num" >&2
		return 1
	}
}

list() { # list <endpoint> <out> [gh-rest-list.sh arguments]
	local endpoint=$1 out=$2
	shift 2
	GH_REST_LIST_GH=$gh_bin bash "$here/gh-rest-list.sh" "$endpoint" --hostname "$host" "$@" </dev/null >"$out" 2>"$tmp/err" || {
		echo "$me: reading $endpoint failed: $(head -n 1 "$tmp/err")" >&2
		return 1
	}
}

# whole <count>: whether $tmp/list holds as many as GitHub counts, since what
# this login can't see is left out of a list without a word.
whole() {
	[ "$1" = "?" ] || [ "$(jq length "$tmp/list")" -ge "$1" ] || {
		echo "$me: GitHub lists fewer issues than the $1 it counts" >&2
		return 1
	}
}

# sub_issues <owner/repo> <number> <out>: one line per sub-issue, facts then
# its title, with every status settled. Callers read its columns by name.
sub_issues() {
	local rest
	list "repos/$1/issues/$2/sub_issues" "$tmp/list" || return 1
	jq -r --arg api "$api" "$defs"'.[] | facts + "|" + title' "$tmp/list" >"$tmp/lines" 2>/dev/null || {
		echo "$me: the sub-issues of $(name "$1" "$2") aren't a list of issues" >&2
		return 1
	}
	: >"$3"
	while IFS='|' read -r c_at c_num c_kind c_state c_reason status rest; do
		settle "$c_at" || return 1
		printf '%s|%s|%s|%s|%s|%s|%s\n' "$c_at" "$c_num" "$c_kind" "$c_state" "$c_reason" "$status" "$rest" >>"$3"
	done <"$tmp/lines"
}

# References in the body's dependency lines, as <owner/repo>#<n>, `#<n>` and
# issue URLs alike. Fenced code is dropped. A wrapped line joins the one before
# it, unless it starts something of its own (a list item, `Label:`, `Blocks`),
# and a directive that ends its line with no reference takes the list or the
# reference under it. After a blank line only an item that leads with a
# reference still belongs to that list. Each directive then takes every reference up to the end
# of its sentence, or to what it says the issue blocks. `After` counts only right before a reference. What is said
# of another issue is no directive of this one: `#8 depends on #5`, and
# anything in a checklist item that leads with an issue, an epic's child, with
# all that is indented under it. Wording left unclear holds.
body_refs() { # body_refs <owner/repo> <number>, on $tmp/issue
	jq -r --arg host "$host" --arg repo "$1" --arg own "$2" '
		"(?:[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9._-]+)?#[1-9][0-9]{0,15}(?![0-9A-Za-z_])" as $ref
		| "\\A[ \\t>]*(?:[-*+]|[0-9]+[.)])[ \\t]+" as $item
		| "(?i)\\b(?:depends\\s+on|blocked\\s+by)" as $verb
		| "after[\\s:]+(?:(?:the|prs?|issues?|pull\\s+requests?)\\s+)*\\[?" as $after
		| "https?://(?:www\\.)?(?<h>[^/\\s]+)/(?<r>[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9._-]+)/(?:issues|pull)/(?<n>[1-9][0-9]{0,15})(?![0-9])" as $url
		| def unfenced: reduce .[] as $line ({fence: null, text: []};
			(first($line | capture("\\A(?:[ \\t>]|[-*+][ \\t]|[0-9]+[.)][ \\t])*(?<f>`{3,}|~{3,})(?<rest>.*)")) // null) as $m
			| if .fence == null then
				(if $m and (($m.f | startswith("~")) or ($m.rest | contains("`") | not)) then .fence = $m.f | .text += [""] else .text += [$line] end)
			elif $m and ($m.rest | test("\\A\\s*\\z")) and (.fence as $f | $m.f | startswith($f)) then .fence = null
			else . end) | .text;
		def about_another: (capture("\\A[\\s*_\\[]*(?<r>" + $ref + ")") // null) as $m
			| $m != null and ($m.r | ascii_downcase | if startswith("#") then ($repo | ascii_downcase) + . else . end) != "\($repo | ascii_downcase)#\($own)";
		def childs: test($item + "\\[[ xX]\\]") and (sub($item + "\\[[ xX]\\]"; "") | about_another);
		def own_line: test($item) or test("\\A\\s*(?:#+\\s|>|\\|)")
			or test("\\A\\s*[A-Z][A-Za-z -]{0,30}:")
			or test("(?i)\\A(?:depends\\s+on|blocked\\s+by|" + $after + $ref + ")")
			or test("(?i)\\A\\s*[*_]*(?:blocks|blocking|related|relates|part\\s+of|parent|closes|fixes|resolves|refs|references|see|supersedes|duplicates?)\\b");
		def of_another: sub($item; "") | about_another
			and test("(?i)\\A[\\s*_\\[]*" + $ref + "[\\]*_]*(?:\\([^()\\s]*\\))?(?::\\s*|\\s+)(?:(?:is|also|still)\\s+)*(?:depends\\s+on|blocked\\s+by|after)\\b");
		# What a sentence says it does not wait on, or that waits on it, up to
		# the next clause.
		def undenied: gsub("(?i)\\b(?:blocks|blocking|unblocks|required\\s+by|needed\\s+by)[\\s:]+(?:(?:the|prs?|issues?|pull\\s+requests?)\\s+)*" + $ref + ".*?(?=\\bdepends\\s+on\\b|\\bblocked\\s+by\\b|\\bafter\\b|\\)|\\z)"; "")
			| gsub("(?i)\\b(?:not|never|no\\s+longer|isn.t|wasn.t)\\s+(?:(?:yet|currently|actually|longer|directly)\\s+)?(?:depends\\s+on|blocked\\s+by)\\b.*?(?=,|;|\\bbut\\b|\\bdepends\\s+on\\b|\\bblocked\\s+by\\b|\\bafter\\b|\\)|\\z)"; "");
		def waits: if (undenied | test($verb + "[\\s*_:]*\\z")) and (childs | not) and (of_another | not) then "before" else false end;
		def leads: sub($item; "") | test("(?i)\\A(?:\\[[ xX]\\])?[\\s*_>\\[]*(?:(?:prs?|issues?)\\s+)?" + $ref);
		def depth: capture("\\A(?<w>[ \\t]*)").w | gsub("\t"; "    ") | length;
		# .child is the depth of the checklist child whose lines these are.
		def joined: reduce .[] as $line ({text: [], wraps: false, waits: false, child: null};
			($line | test($item)) as $listed
			| if .child != null and ($line | test("\\S")) and ($line | depth) <= .child and ($listed or .wraps == false or ($line | own_line)) then .child = null else . end
			| if .child != null then (if $line | test("\\S") then . else .wraps = false end)
			elif $line | test("\\A[ \\t>]*\\z") then .wraps = false
			elif (.waits != false and $listed and (.waits == "before" or .wraps or ($line | leads))) or (.waits == "before" and ($line | leads)) then
				.text += ["Depends on " + ($line | sub($item; ""))] | .wraps = true | .waits = (if $listed then "in" else false end)
			elif .wraps and (($line | own_line | not) or (.text[-1] | test("(?i)(?:,|&|\\band|\\bor)\\s*\\z")) and ($listed | not)) then
				.text[-1] += " " + $line | if .waits != "in" then .waits = (.text[-1] | waits) else . end
			else .text += [$line] | .wraps = true | .waits = ($line | waits)
				| if $line | childs then .child = ($line | depth) else . end end) | .text;
		def target: if (.h | ascii_downcase) == $host then "\(.r)#\(.n)" else "elsewhere" end;
		# A link is its target, put where its label shows a number, since that
		# number may be from another repository. Emphasis and code marks go, and so does what the page
		# hides or strikes out.
		def plain: gsub("(?<q>[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9._-]+#[1-9])"; .q | gsub("_"; "\u0001"))
			| gsub("\\*\\*|__|`"; "") | gsub("(?<![A-Za-z0-9*])[*_](?=\\S)"; "") | gsub("(?<=\\S)[*_](?![A-Za-z0-9])"; "") | gsub("\u0001"; "_");
		(.body // "") | gsub("\r"; "") | gsub("<!--(?:(?!-->)[\\s\\S])*-->"; "") | gsub("~~[^~\n]+~~"; "")
		| gsub("\\[(?<l>[^\\]\\n]*)\\]\\(" + $url + "[^)\\n]*\\)";
			target as $t | .l | if test($ref) then gsub($ref; "\u0001") | sub("\u0001"; $t) | gsub("\u0001"; "")
				elif test($verb) then . + " " + $t else $t + " " + . end)
		| gsub($url; target)
		| split("\n") | unfenced
		| map(plain) | joined[]
		| select(childs | not)
		| splits("[.;!?](?=\\s|\\z)")
		| select(of_another | not) | undenied
		| (match($verb + "\\b(.*)"),
			match("(?i)\\b" + $after + "(" + $ref + ".*)"))
		| .captures[0].string
		| scan("(?<![A-Za-z0-9_/.-])(?:([A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9._-]+))?#([1-9][0-9]{0,15})(?![0-9A-Za-z_])")
		| "\(.[0] // $repo | ascii_downcase)#\(.[1])"' "$tmp/issue"
}

check() {
	local i=0 line via from ref holds='' unread=false seen='' target_state target_status
	# Each line is <owner/repo>#<n>|<how it was reached>, the issue first.
	printf '%s|\n' "$repo#$n" >"$tmp/queue"
	: >"$tmp/children"
	while i=$((i + 1)) && line=$(sed -n "${i}p" "$tmp/queue") && [ -n "$line" ]; do
		ref=${line%%|*} via=${line#*|}
		has "$seen" "$ref" && continue
		seen=$seen$'\n'$ref
		if [ "$i" -eq 1 ]; then
			read_target || exit 1
			[ "$kind" = issue ] || die 1 "#$n is a pull request"
			target_state=$state target_status=$status
			echo "issue #$n $state $status"
		else
			read_issue "${ref%#*}" "${ref##*#}" || {
				unread=true
				continue
			}
			# A transferred issue answers under its new name.
			[ "$at#$num" = "$ref" ] || { has "$seen" "$at#$num" && continue; }
			seen=$seen$'\n'$at#$num
			[ "$kind:$state" = issue:open ] || continue
			[ "$status" != Draft ] || holds=$holds$'\n'"held by $(name "$at" "$num"): Draft, $via"
		fi
		from=$(name "$at" "$num")
		[ "$parent" = - ] || printf '%s|parent of %s\n' "$parent" "$from" >>"$tmp/queue"
		body_refs "$at" "$num" >"$tmp/refs" || {
			echo "$me: the body of $from can't be read for dependencies" >&2
			unread=true
			continue
		}
		: >"$tmp/subs"
		if [ "$subs" != 0 ] && { [ "$i" -eq 1 ] || [ -s "$tmp/refs" ]; }; then
			if ! { sub_issues "$at" "$num" "$tmp/subs" && whole "$subs"; }; then
				# Its own sub-issues can't be told from the rest in its text. Its
				# native prerequisites are still a hold.
				unread=true
				: >"$tmp/refs"
			elif [ "$i" -eq 1 ]; then
				cp "$tmp/subs" "$tmp/children"
			fi
		fi
		# A body orders its own sub-issues; that says nothing of the issue.
		awk -F'|' '{ print $1 "#" $2 }' "$tmp/subs" >"$tmp/own"
		while IFS= read -r ref; do
			[ "$ref" != "$at#$num" ] && ! grep -Fxq -- "$ref" "$tmp/own" || continue
			printf '%s|prerequisite of %s\n' "$ref" "$from" >>"$tmp/queue"
		done <"$tmp/refs"
		if [ "$blocked" != 0 ]; then
			list "repos/$at/issues/$num/dependencies/blocked_by" "$tmp/list" && whole "$blocked" &&
				jq -r --arg api "$api" "$defs"'.[] | facts | split("|") | "\(.[0])#\(.[1])"' "$tmp/list" >"$tmp/native" 2>/dev/null || {
				echo "$me: the prerequisites of $from can't be read" >&2
				unread=true
				continue
			}
			while IFS= read -r ref; do
				printf '%s|prerequisite of %s\n' "$ref" "$from" >>"$tmp/queue"
			done <"$tmp/native"
		fi
	done
	[ -z "$holds" ] || printf '%s\n' "${holds#$'\n'}"
	while IFS='|' read -r c_at c_num c_kind c_state c_reason status parent blocked subs title; do
		[ "$c_state" != open ] || printf 'child %s %s: %s\n' "$(name "$c_at" "$c_num")" "$status" "$title"
	done <"$tmp/children"
	# A hold already found stands whatever couldn't be read.
	if [ -n "$holds" ]; then
		echo held
		exit 3
	fi
	! $unread || die 1 "#$n can't be cleared: something it depends on couldn't be read"
	if [ "$target_state:$target_status" = open:Draft ]; then
		echo draft
		exit 4
	fi
	echo clear
}

support() {
	local answer
	answer=$(statuses "$repo") || die 1 "GitHub didn't say whether $repo supports Draft: $(head -n 1 "$tmp/err")"
	case $answer in
	ok) echo "supported" ;;
	none) die 3 "$repo has no issue statuses" ;;
	missing) die 3 "$repo has no Draft or no Todo status" ;;
	*) die 3 "this login can't set a status in $repo" ;;
	esac
}

drafts() {
	list "repos/$repo/issues" "$tmp/list" -f state=open -f sort=updated -f direction=asc || exit 1
	jq -r --arg api "$api" "$defs"'.[] | select(.pull_request == null)
		| (facts | split("|")) as $f | "\($f[5])|#\($f[1]) \(.updated_at // "" | .[0:10]) \(title)"' "$tmp/list" >"$tmp/lines" 2>/dev/null ||
		die 1 "$repo's issues aren't a list of issues"
	while IFS='|' read -r status line; do
		settle "$repo" || exit 1
		[ "$status" != Draft ] || printf '%s\n' "$line"
	done <"$tmp/lines"
}

# set_status <number> <status>: one write. Its answer proves nothing, so the
# caller reads the issue back.
set_status() {
	"$gh_bin" api --hostname "$host" --method PATCH "repos/$repo/issues/$1" -f status="$2" </dev/null >/dev/null 2>"$tmp/err" ||
		echo "$me: setting #$1 to $2: $(head -n 1 "$tmp/err")" >&2
}

draft() {
	read_target || exit 1
	case $kind:$state:$reason:$status in
	issue:open:*:Draft)
		echo "unchanged #$n open Draft"
		exit 0
		;;
	issue:open:*:unset | issue:open:*:Backlog | issue:closed:not_planned:*) ;;
	# Reopened, but its status stayed behind: a capture that failed halfway.
	"issue:open:reopened:Not planned") ;;
	issue:open:*:none) die 3 "$repo has no issue statuses" ;;
	issue:open:*:Todo) $from_todo || die 3 "#$n is queued in Todo; nothing was written" ;;
	pr:*) die 3 "#$n is a pull request" ;;
	*) die 3 "#$n is $state $status, neither new nor dropped; nothing was written" ;;
	esac
	# In a subshell, so that the issue, which may be new, is still reported.
	(support >/dev/null) || {
		local rc=$?
		echo "remaining #$n: $state $status"
		exit "$rc"
	}
	set_status "$n" Draft
	if ! read_target; then
		echo "remaining #$n: its state is unknown"
		exit 4
	fi
	if [ "$state:$status" != open:Draft ]; then
		echo "remaining #$n: $state $status"
		exit 4
	fi
	echo "drafted #$n"
}

incomplete=false wrote=false unread=false told=false
remains() { # remains <number> <why>
	incomplete=true
	[ "$1" != "$n" ] || told=true
	echo "remaining #$1: $2"
}

# to_todo <number> [<parent> <state:status>]: writes it only when it is an open
# Draft, and still a sub-issue of <parent>. A child that was no Draft in the
# list the run started from, its third argument, is only looked at.
to_todo() {
	read_issue "$repo" "$1" || {
		unread=true
		remains "$1" "couldn't be read"
		return
	}
	if [ "$at#$num" != "$repo#$1" ]; then
		remains "$1" "is now $at#$num"
		return
	fi
	if [ $# -gt 1 ] && [ "$parent" != "$repo#$2" ]; then
		remains "$1" "is no longer a sub-issue of #$2"
		return
	fi
	# Closed while its children were written, the parent isn't queued.
	if [ $# -eq 1 ] && [ "$state" != open ]; then
		remains "$1" "$state $status"
		return
	fi
	if [ "$kind:$state:$status" != issue:open:Draft ]; then
		echo "unchanged #$1 $state $status"
		return
	fi
	if [ $# -gt 2 ] && [ "$3" != open:Draft ]; then
		remains "$1" "went back to Draft"
		return
	fi
	wrote=true
	set_status "$1" Todo
	if ! read_issue "$repo" "$1"; then
		remains "$1" "its state is unknown"
	elif [ "$at#$num" != "$repo#$1" ]; then
		remains "$1" "is now $at#$num"
	elif [ "$state:$status" != open:Todo ]; then
		remains "$1" "$state $status"
	else
		echo "promoted #$1"
	fi
}

promote() {
	local c refused='' was members
	read_target || exit 1
	[ "$kind" = issue ] || die 3 "#$n is a pull request"
	[ "$state" = open ] || die 3 "#$n is closed; nothing was written"
	was=$status
	: >"$tmp/children"
	[ "$subs" = 0 ] || { sub_issues "$repo" "$n" "$tmp/children" && whole "$subs"; } || exit 1

	members=$(awk -F'|' '{ print $1 "#" $2 }' "$tmp/children")
	for c in $children $excluded; do
		has "$members" "$repo#$c" || refused="$refused #$c isn't a sub-issue of #$n;"
	done
	while IFS='|' read -r c_at c_num c_kind c_state c_reason status title; do
		[ "$c_state:$status" = open:Draft ] || continue
		if [ "$c_at" != "$repo" ]; then
			refused="$refused $c_at#$c_num is a Draft in another repository, to promote or unlink there;"
		elif ! has "$children" "$c_num" && ! has "$excluded" "$c_num"; then
			refused="$refused #$c_num is a Draft that neither --child nor --exclude names;"
		fi
	done <"$tmp/children"
	[ -z "$refused" ] || die 3 "nothing was written:${refused%;}"

	for c in $children; do
		to_todo "$c" "$n" "$(awk -F'|' -v at="$repo" -v num="$c" '$1 == at && $2 == num { print $4 ":" $6; exit }' "$tmp/children")"
	done
	while IFS='|' read -r c_at c_num c_kind c_state c_reason status parent blocked subs title; do
		if [ "$c_at" = "$repo" ] && has "$excluded" "$c_num"; then
			echo "excluded #$c_num $c_state $status"
		elif [ "$c_at" != "$repo" ] || ! has "$children" "$c_num"; then
			[ "$c_state" != open ] || echo "unchanged $(name "$c_at" "$c_num") open $status"
		elif [ "$subs" != 0 ]; then
			echo "note #$c_num has sub-issues of its own, which this doesn't cover"
		fi
	done <"$tmp/children"

	# The membership again, since the children took a while: the parent moves,
	# or counts as ready, only over the package the owner confirmed.
	if ! $incomplete; then
		if ! { read_target && sub_issues "$repo" "$n" "$tmp/again" && whole "$subs"; }; then
			unread=true
			remains "$n" "its sub-issues couldn't be read again"
		else
			while IFS='|' read -r c_at c_num c_kind c_state c_reason status title; do
				[ "$c_state:$status" = open:Draft ] || continue
				if [ "$c_at" = "$repo" ]; then
					! has "$excluded" "$c_num" || continue
					# The list can lag behind a write this run read back.
					if has "$children" "$c_num"; then
						if ! read_issue "$repo" "$c_num"; then
							unread=true
							remains "$c_num" "couldn't be read again"
							continue
						fi
						[ "$state:$status" != open:Draft ] || remains "$c_num" "went back to Draft"
						continue
					fi
				fi
				remains "$n" "$(name "$c_at" "$c_num") is a Draft that wasn't confirmed"
			done <"$tmp/again"
		fi
	fi
	if ! $incomplete; then
		if [ "$was" = Draft ]; then
			to_todo "$n"
		elif ! read_target; then
			unread=true
			remains "$n" "couldn't be read again"
		elif [ "$state:$status" = open:Draft ]; then
			remains "$n" "went back to Draft"
		elif [ "$state" = open ]; then
			echo "unchanged #$n $state $status"
		else
			remains "$n" "$state $status"
		fi
	fi

	if $incomplete; then
		$told || echo "remaining #$n: waiting for its sub-issues"
		echo "incomplete #$n"
		$wrote && exit 4
		$unread && exit 1
		exit 3
	fi
	echo "ready #$n"
}

"$command"
