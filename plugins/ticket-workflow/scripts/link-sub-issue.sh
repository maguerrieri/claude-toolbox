#!/usr/bin/env bash
# link-sub-issue.sh — trackers/github.md's LINK_CHILD as one command: makes
# <child> a native sub-issue of <epic>, with every check the operation needs,
# then reads the link back.
#
#   bash <plugin root>/scripts/link-sub-issue.sh [--check] -R <host>/<owner>/<repo> <epic> <epic-id> <child> <child-id>
#
# <epic> and <child> are issue numbers, and <epic-id> and <child-id> their
# database ids (the issue object's `id`), as a fresh FETCH returned them. Each
# is digits only, so the command needs no quoting and no heredoc, and a harness
# that approves commands by rule can allow this script's path once rather
# than a multi-line snippet each time.
#
# Before it writes, it reads both issues and stops unless each one is in the
# named repository, has the number and id given, is open and is no pull
# request, and the two differ. GitHub leaves an issue's `parent_issue_url` out
# when it has no parent, so a missing key or null means no parent. For the
# child, the epic as parent means already linked (nothing is written), and
# any other parent is a conflicting one, which it never replaces. Every
# page of the epic's sub-issues (gh-rest-list.sh) must agree with the
# child's parent: list it exactly once when the parent is the epic, and not
# at all when there is none. The write sends the child's database id, never
# its number, as `sub_issue_id`, with `replace_parent=false`. Then it makes
# all three reads again, which must show the link.
#
# --check makes the same reads and writes nothing: run it after exit 4,
# never the write again, to learn whether the write took.
#
# Exit:
#   0  linked: the read-back shows the link (also when it already existed)
#   1  this run wrote nothing that took: before the write a read failed or
#      an issue failed a check (which says nothing of a link made earlier),
#      or GitHub refused the write outright (HTTP 4xx, read back as
#      unlinked). Never under --check, where 4 stands in
#   2  usage error, including a malformed value
#   3  the child has another parent, which this script never replaces
#      (before the write, nothing written, or in the read-back after it), or
#      the epic is a sub-issue of the child
#   4  the write's outcome is uncertain (it failed without a refusal, or its
#      read-back didn't confirm it), the child's parent and the epic's list
#      disagree, or, under --check, a read can't settle it. Reconcile with
#      --check; don't rerun the write
#   5  refused inside an Antigravity turn (below)
#   6  (--check only) the checks pass, the child has no parent and the
#      epic's sub-issues don't list it: not linked
# stderr says why, for every exit but 0.
#
# Every value is checked before use: no control character, numbers of 1 to 16
# digits and ids of 1 to 19, none starting with 0, an owner of up to 39
# letters, digits and dashes, a repo name that isn't `.` or `..`. Database
# ids are compared as decimal strings, never as numbers, so a large id isn't
# rounded, and it refuses a jq that rounds them. repository_url and
# parent_issue_url are compared case-blind, against the host's REST base: https://api.github.com for github.com,
# https://api.<host> for a *.ghe.com host, https://<host>/api/v3 otherwise.
# Every gh call passes --hostname <host>.
#
# pr-notifier's Antigravity runner allows every script of this plugin by path
# for a foreign child, unreviewed. This one writes, and a foreign implementer
# never links issues, so it refuses while PR_NOTIFIER_AGY_TURN is set, the
# mark the runner puts on each turn. LINK_SUB_ISSUE_GH overrides the gh binary
# (tests); gh-rest-list.sh gets the same one.
set -u
export LC_ALL=C

me=link-sub-issue.sh
usage="usage: $me [--check] -R <host>/<owner>/<repo> <epic> <epic-id> <child> <child-id>"
die() { # die <code> <message>
	echo "$me: $2" >&2
	exit "$1"
}

# Control characters first, before any value reaches a $(…).
for arg in "$@"; do
	case $arg in *[[:cntrl:]]*) die 2 "an argument holds a control character" ;; esac
done

[ -z "${PR_NOTIFIER_AGY_TURN:-}" ] || die 5 "refused inside an Antigravity turn: a foreign implementer doesn't link issues"

check=false expected= seen_check=false seen_r=false
nums=()
while [ $# -gt 0 ]; do
	case $1 in
	--check)
		! $seen_check || die 2 "$usage"
		check=true seen_check=true
		shift
		;;
	-R)
		# Once only: a second -R would replace a first that took an option
		# (-R --check) as its value.
		[ $# -ge 2 ] && ! $seen_r || die 2 "$usage"
		expected=$2 seen_r=true
		shift 2
		;;
	-*) die 2 "$usage" ;;
	*) nums+=("$1"); shift ;;
	esac
done
[ -n "$expected" ] && [ "${#nums[@]}" -eq 4 ] || die 2 "$usage"
epic=${nums[0]} epic_id=${nums[1]} child=${nums[2]} child_id=${nums[3]}

host_part='[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?(:[0-9]+)?'
owner_part='[A-Za-z0-9][A-Za-z0-9-]*'
repo_part='[A-Za-z0-9._-]+'
repo_re="^($host_part)/($owner_part)/($repo_part)\$"
[[ $expected =~ $repo_re ]] || die 2 "-R '$expected' is not a <host>/<owner>/<repo>"
host=${BASH_REMATCH[1]} owner=${BASH_REMATCH[4]} repo=${BASH_REMATCH[5]}
[ "${#owner}" -le 39 ] || die 2 "-R '$expected' names no GitHub owner"
case $repo in . | ..) die 2 "-R '$expected' names no repo" ;; esac

[[ $epic =~ ^[1-9][0-9]{0,15}$ ]] || die 2 "epic '$epic' is not an issue number"
[[ $child =~ ^[1-9][0-9]{0,15}$ ]] || die 2 "child '$child' is not an issue number"
[[ $epic_id =~ ^[1-9][0-9]{0,18}$ ]] || die 2 "epic id '$epic_id' is not a database id"
[[ $child_id =~ ^[1-9][0-9]{0,18}$ ]] || die 2 "child id '$child_id' is not a database id"
[ "$epic" != "$child" ] || die 2 "an issue can't be its own sub-issue"
[ "$epic_id" != "$child_id" ] || die 2 "the epic and child ids are the same"

lower() { printf '%s' "$1" | tr '[:upper:]' '[:lower:]'; }
host_l=$(lower "$host")
case $host_l in
github.com) api=https://api.github.com ;;
*.ghe.com) api=https://api.$host_l ;;
*) api=https://$host_l/api/v3 ;;
esac
repo_url=$(lower "$api/repos/$owner/$repo")
epic_url=$repo_url/issues/$epic

# --check reconciles an earlier write, so a step it can't complete is an
# unknown outcome (4), never proof that nothing was accepted (1).
fail=1
$check && fail=4

here=$(cd "$(dirname "$0")" && pwd)
gh_bin=${LINK_SUB_ISSUE_GH:-gh}
tmp=$(mktemp -d) || die "$fail" "no temporary directory"
[ -n "$tmp" ] && [ -d "$tmp" ] || die "$fail" "no temporary directory"
trap 'rm -rf "$tmp"' EXIT

# A jq that rounds large numbers to doubles (jq before 1.7) would compare a
# rounded id: refuse to run on one.
[ "$(printf '9007199254740993\n' | jq -c tostring 2>/dev/null)" = '"9007199254740993"' ] ||
	die "$fail" "this jq rounds large numbers, so database ids can't be compared; use jq 1.7 or later"

# read_issue <number> <id>: fetches the issue and prints its parent: "none"
# for a missing or null parent_issue_url, "epic" for <epic>, "child" for
# <child>, "other" for any other issue. Returns 1, with the reason on stderr,
# when the read fails or a check does, including a parent_issue_url that
# isn't an issue's API URL.
read_issue() {
	"$gh_bin" api --hostname "$host" "repos/$owner/$repo/issues/$1" </dev/null >"$tmp/issue" 2>"$tmp/err" || {
		echo "$me: reading issue #$1 failed: $(head -n 1 "$tmp/err")" >&2
		return 1
	}
	jq -esr --arg url "$repo_url" --arg epic "$epic_url" --arg child "$repo_url/issues/$child" --arg number "$1" --arg id "$2" '
		if length != 1 then "bad one JSON object expected"
		else .[0] |
			if type != "object" then "bad not an issue object"
			elif (.repository_url | type) != "string" or (.repository_url | ascii_downcase) != $url then "bad it isn'"'"'t in the named repository"
			elif (.number | type) != "number" or (.number | tostring) != $number then "bad its number differs"
			elif (.id | type) != "number" or (.id | tostring) != $id then "bad its database id differs"
			elif .state != "open" then "bad it isn'"'"'t open"
			elif (has("pull_request") and .pull_request != null) then "bad it is a pull request"
			elif .parent_issue_url == null then "none"
			elif (.parent_issue_url | type) != "string" or
				(.parent_issue_url | test("\\Ahttps://[^/[:space:][:cntrl:]]+(/api/v3)?/repos/[^/[:space:][:cntrl:]]+/[^/[:space:][:cntrl:]]+/issues/[1-9][0-9]*\\z") | not)
				then "bad its parent_issue_url isn'"'"'t an issue URL"
			elif (.parent_issue_url | ascii_downcase) == $epic then "epic"
			elif (.parent_issue_url | ascii_downcase) == $child then "child"
			else "other"
			end
		end' "$tmp/issue" >"$tmp/verdict" 2>/dev/null || {
		echo "$me: issue #$1: the read isn't one issue object" >&2
		return 1
	}
	case $(cat "$tmp/verdict") in
	none | epic | child | other) cat "$tmp/verdict" ;;
	*)
		echo "$me: issue #$1: $(sed 's/^bad //' "$tmp/verdict")" >&2
		return 1
		;;
	esac
}

# members: reads every page of the epic's sub-issues and prints "listed"
# when they hold the child exactly once (by id, and no other entry with its
# number), with its number, repository, open state and no pull request, or
# "absent" when no entry has its id or its number. Returns 1 when the read
# fails or an entry lacks a whole id, a whole number or a repository's API
# URL, and 2 when the entries naming the child disagree.
members() {
	LC_ALL=C GH_REST_LIST_GH=$gh_bin bash "$here/gh-rest-list.sh" \
		"repos/$owner/$repo/issues/$epic/sub_issues" --hostname "$host" </dev/null >"$tmp/list" 2>"$tmp/err" || {
		echo "$me: reading #$epic's sub-issues failed: $(head -n 1 "$tmp/err")" >&2
		return 1
	}
	jq -er --arg url "$repo_url" --arg epic "$epic_url" --arg number "$child" --arg id "$child_id" '
		def whole: type == "number" and (tostring | test("\\A[1-9][0-9]*\\z"));
		if type != "array" or any(.[]; type != "object" or (.id | whole | not) or (.number | whole | not)
			or ((.repository_url | type) != "string")
			or (.repository_url | test("\\Ahttps://[^/[:space:][:cntrl:]]+(/api/v3)?/repos/[^/[:space:][:cntrl:]]+/[^/[:space:][:cntrl:]]+\\z") | not)) then "malformed"
		else [.[] | select((.id | tostring) == $id or
			((.number | tostring) == $number and (.repository_url | ascii_downcase) == $url))]
			| if length == 0 then "absent"
			elif length == 1 and (.[0] | (.id | tostring) == $id and (.number | tostring) == $number and
				(.repository_url | ascii_downcase) == $url and .state == "open" and .pull_request == null and
				((has("parent_issue_url") | not) or ((.parent_issue_url | type) == "string" and (.parent_issue_url | ascii_downcase) == $epic))) then "listed"
			else "bad"
			end
		end' "$tmp/list" >"$tmp/members" 2>/dev/null || {
		echo "$me: #$epic's sub-issues aren't a list of issues" >&2
		return 1
	}
	case $(cat "$tmp/members") in
	listed | absent) cat "$tmp/members" ;;
	malformed)
		echo "$me: #$epic's sub-issues hold an entry without a whole id, number or repository URL" >&2
		return 1
		;;
	*)
		echo "$me: #$epic's sub-issues name #$child (id $child_id) inconsistently" >&2
		return 2
		;;
	esac
}

epic_parent=$(read_issue "$epic" "$epic_id") || exit "$fail"
[ "$epic_parent" = child ] && die 3 "#$epic is itself a sub-issue of #$child; linking them would make a cycle"
parent=$(read_issue "$child" "$child_id") || exit "$fail"
case $parent in
other) die 3 "#$child already has another parent; it is never replaced" ;;
esac
# A list that names the child, or a child that names the epic, may show an
# earlier link: then a list that can't settle it is uncertain (4), not
# proof that nothing was linked.
listing=$(members) || { rc=$?; [ "$rc" = 2 ] || [ "$parent" = epic ] && exit 4; exit "$fail"; }
case $parent:$listing in
epic:listed)
	echo "$me: #$child is already a sub-issue of #$epic" >&2
	exit 0
	;;
none:absent) ;;
*) die 4 "#$child's parent and #$epic's sub-issues disagree: reconcile with --check" ;;
esac

$check && die 6 "#$child has no parent and #$epic's sub-issues don't list it: not linked"

status=0
"$gh_bin" api --hostname "$host" --method POST "repos/$owner/$repo/issues/$epic/sub_issues" \
	-F sub_issue_id="$child_id" -F replace_parent=false </dev/null >/dev/null 2>"$tmp/post" || status=$?
refused=false
if [ "$status" -ne 0 ]; then
	sed -n 1p "$tmp/post" >&2
	# A refusal only when gh names exactly one status, a 4xx other than 408,
	# 429 or 499; anything else stays uncertain.
	# gh ends a refused call with the line "gh: <message> (HTTP <status>)";
	# when stderr doesn't end with it, or mentions another status (a
	# proxy's, a quoted body's), the outcome stays uncertain.
	codes=$(grep -Eo 'HTTP [0-9]{3}' "$tmp/post" | sort -u)
	last=$(grep -v '^[[:space:]]*$' "$tmp/post" | tail -n 1)
	[[ $last =~ ^gh:\ .*\(HTTP\ [0-9]{3}\)$ ]] || codes=
	case $codes in
	'HTTP 408' | 'HTTP 429' | 'HTTP 499') ;;
	'HTTP 4'[0-9][0-9]) refused=true ;;
	esac
fi

# Read everything back whatever the write returned: a refusal may follow an
# earlier write that took, and a success must show in fresh reads of the
# epic, the child and the list.
unknown="the write's outcome is unknown: reconcile with --check, don't write again"
epic_parent=$(read_issue "$epic" "$epic_id") || die 4 "$unknown"
[ "$epic_parent" = child ] && die 3 "#$epic is now a sub-issue of #$child"
parent=$(read_issue "$child" "$child_id") || die 4 "$unknown"
[ "$parent" = other ] && die 3 "#$child now has another parent"
listing=$(members) || die 4 "$unknown"
case $parent:$listing in
epic:listed) exit 0 ;;
none:absent) $refused && die 1 "GitHub refused the write, and #$child has no parent" ;;
esac
die 4 "$unknown"
