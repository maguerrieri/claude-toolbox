#!/usr/bin/env bash
# Tests for scripts/link-sub-issue.sh, trackers/github.md's LINK_CHILD as one
# command: the checks before the write, the write's exact arguments, the
# read-back, --check, the exit codes, and the invocation the docs show. gh is
# a stub that serves fixture issues and counts POSTs. Needs jq. Run it under
# macOS's /bin/bash 3.2 too, with a PATH of /bin:/usr/bin plus jq's directory.
#
#   bash plugins/ticket-workflow/tests/test-link-sub-issue.sh
set -u

here=$(cd "$(dirname "$0")" && pwd)
plugin=$(cd "$here/.." && pwd)
script="$plugin/scripts/link-sub-issue.sh"
tmp=$(mktemp -d) || exit 1
[ -n "$tmp" ] && [ -d "$tmp" ] || exit 1
trap 'rm -rf "$tmp"' EXIT
. "$here/lib.sh"

# The stub logs each call to $S/calls. A POST appends to $S/posted, prints
# $S/post.err to stderr and fails when that file exists. An issue read serves
# $S/issue-<n>.json, or $S/issue-<n>.after.json once a POST was made, and
# fails when $S/fail-<n> exists. A list read (-X GET …/sub_issues) serves
# $S/list.json, or $S/list.after.json once a POST was made, 100 items a page,
# and fails when $S/fail-list exists.
cat >"$tmp/gh" <<'STUB_EOF'
#!/usr/bin/env bash
printf '%s\n' "$*" >>"$S/calls"
shopt -s nocasematch
case " $* " in
*" --method POST "*)
	echo post >>"$S/posted"
	[ -f "$S/post.err" ] && { cat "$S/post.err" >&2; exit 1; }
	echo '{}'
	exit 0
	;;
*" -X GET repos/example/test/issues/7/sub_issues "*)
	[ -f "$S/fail-list" ] && { echo 'HTTP 502: Bad Gateway' >&2; exit 1; }
	page=1
	for a in "$@"; do case $a in page=*) page=${a#page=} ;; esac; done
	list=$S/list.json
	[ -f "$S/posted" ] && [ -f "$S/list.after.json" ] && list=$S/list.after.json
	jq -c --argjson p "$page" '.[(($p - 1) * 100):($p * 100)]' "$list"
	exit 0
	;;
esac
last=
for a in "$@"; do last=$a; done
n=${last##*/}
[ -f "$S/fail-$n" ] && { echo 'HTTP 502: Bad Gateway' >&2; exit 1; }
if [ -f "$S/posted" ] && [ -f "$S/issue-$n.after.json" ]; then
	cat "$S/issue-$n.after.json"
else
	cat "$S/issue-$n.json"
fi
STUB_EOF
chmod +x "$tmp/gh"
export LINK_SUB_ISSUE_GH="$tmp/gh"
unset PR_NOTIFIER_AGY_TURN

url=https://api.github.com/repos/example/test
big=9007199254740993

issue() { # issue <number> <id> [jq edits]: one issue object, as GitHub sends one with no parent (no parent_issue_url key)
	jq -cn --arg url "$url" --argjson n "$1" --argjson id "$2" \
		"{repository_url: \$url, number: \$n, id: \$id, state: \"open\"} | ${3:-.}"
}

reset() { # a fresh fixture: open epic #7 (id 7001), open child #42 (id $big), no parent, empty list
	S=$tmp/s
	rm -rf "$S"
	mkdir "$S"
	export S
	: >"$S/calls"
	issue 7 7001 >"$S/issue-7.json"
	issue 42 "$big" >"$S/issue-42.json"
	echo '[]' >"$S/list.json"
}

linked_child() { issue 42 "$big" ".parent_issue_url = \"$url/issues/7\""; }

run() { # run [script args...]: prints "<exit>|<POSTs>"
	bash "$script" ${1+"$@"} 2>"$tmp/err" >/dev/null
	local rc=$?
	printf '%s|%s' "$rc" "$( [ -f "$S/posted" ] && wc -l <"$S/posted" | tr -d ' ' || echo 0)"
}
link() { run -R github.com/example/test 7 7001 42 "$big"; }

# A link that takes: one POST with the database id, then the read-back.
reset
linked_child >"$S/issue-42.after.json"
linked_child | jq -cs . >"$S/list.after.json"
record '0|1' 'links and reads back' "$(link)"
record "api --hostname github.com --method POST repos/example/test/issues/7/sub_issues -F sub_issue_id=$big -F replace_parent=false" \
	'the POST sends the database id, never replace_parent' "$(grep -- '--method POST' "$S/calls")"
record '0' 'every call names the host' "$(grep -vc -- '--hostname github.com' "$S/calls")"

# GitHub leaves parent_issue_url out of an issue with no parent (the fixture's
# shape, #575). An explicit null reads the same.
reset
issue 7 7001 '.parent_issue_url = null' >"$S/issue-7.json"
issue 42 "$big" '.parent_issue_url = null' >"$S/issue-42.json"
linked_child >"$S/issue-42.after.json"
linked_child | jq -cs . >"$S/list.after.json"
record '0|1' 'a null parent links too' "$(link)"
reset
issue 7 7001 '.parent_issue_url = null' >"$S/issue-7.json"
issue 42 "$big" '.parent_issue_url = null' >"$S/issue-42.json"
record '6|0' '--check: null parents and an empty list are absent' "$(run --check -R github.com/example/test 7 7001 42 "$big")"

# Already linked: no write, but the list is still read.
reset
linked_child >"$S/issue-42.json"
linked_child | jq -cs . >"$S/list.json"
record '0|0' 'already linked writes nothing' "$(link)"
record '1' 'already linked still reads the list' "$(grep -c sub_issues "$S/calls")"
echo '[]' >"$S/list.json"
record '4|0' 'already linked, list disagrees' "$(link)"

# Another parent: never replaced.
reset
issue 42 "$big" ".parent_issue_url = \"$url/issues/9\"" >"$S/issue-42.json"
record '3|0' 'another parent' "$(link)"
issue 42 "$big" '.parent_issue_url = "https://api.github.com/repos/other/repo/issues/7"' >"$S/issue-42.json"
record '3|0' 'a parent in another repository' "$(link)"

# Each check, on each issue: exit 1 and no POST.
check_both() { # check_both <label> <jq edit>
	reset
	issue 7 7001 "$2" >"$S/issue-7.json"
	record '1|0' "epic: $1" "$(link)"
	reset
	issue 42 "$big" "$2" >"$S/issue-42.json"
	record '1|0' "child: $1" "$(link)"
}
check_both 'another repository' '.repository_url = "https://api.github.com/repos/example/other"'
check_both 'another host' '.repository_url = "https://ghe.example.com/api/v3/repos/example/test"'
check_both 'another number' '.number += 1'
check_both 'closed' '.state = "closed"'
check_both 'a pull request' '.pull_request = {url: "x"}'
check_both 'a string id' '.id |= tostring'
check_both 'no id' 'del(.id)'
check_both 'no repository_url' 'del(.repository_url)'
check_both 'a non-string parent' '.parent_issue_url = 7'
check_both 'an array, not an issue' '[.]'

# Database ids compare as strings: one off, either way, at 2^53.
reset
issue 42 9007199254740992 >"$S/issue-42.json"
record '1|0' 'child id one below a large id' "$(link)"
reset
record '1|0' 'child id one above a large id' "$(run -R github.com/example/test 7 7001 42 9007199254740992)"
reset
issue 7 9007199254740993 >"$S/issue-7.json"
record '1|0' 'epic id one above' "$(run -R github.com/example/test 7 9007199254740992 42 "$big")"

# Two objects in one read, not JSON, a failed read.
reset
{ issue 42 "$big"; issue 42 "$big"; } >"$S/issue-42.json"
record '1|0' 'two objects in one read' "$(link)"
reset
echo 'not json' >"$S/issue-42.json"
record '1|0' 'a read that is not JSON' "$(link)"
reset
touch "$S/fail-7"
record '1|0' 'a failed read' "$(link)"

# The write fails or doesn't show.
reset
echo 'gh: Validation Failed (HTTP 422)' >"$S/post.err"
record '1|1' 'a refused write, read back unlinked' "$(link)"
echo 'gh: Too Many Requests (HTTP 429)' >"$S/post.err"
rm -f "$S/posted"
record '4|1' 'a rate-limited write is uncertain' "$(link)"
reset
echo 'HTTP 502: Bad Gateway' >"$S/post.err"
record '4|1' 'a failed write, read back unlinked' "$(link)"
linked_child >"$S/issue-42.after.json"
linked_child | jq -cs . >"$S/list.after.json"
rm -f "$S/posted"
record '0|1' 'a failed write that took' "$(link)"
reset
record '4|1' 'a write the read-back does not show' "$(link)"
reset
linked_child >"$S/issue-42.after.json"
record '4|1' 'the parent shows, the list does not' "$(link)"
reset
issue 42 "$big" ".parent_issue_url = \"$url/issues/9\"" >"$S/issue-42.after.json"
record '3|1' 'another parent after the write' "$(link)"

# A refusal or failure still reads back, and each read-back failure is uncertain.
took() { linked_child >"$S/issue-42.after.json"; linked_child | jq -cs . >"$S/list.after.json"; }
reset; took
echo 'gh: Validation Failed (HTTP 422)' >"$S/post.err"
record '0|1' 'a refused write that had already taken' "$(link)"
reset
issue 42 "$big" ".parent_issue_url = \"$url/issues/9\"" >"$S/issue-42.after.json"
echo 'gh: Validation Failed (HTTP 422)' >"$S/post.err"
record '3|1' 'a refused write, another parent read back' "$(link)"
reset
echo 'gh: Request Timeout (HTTP 408)' >"$S/post.err"
record '4|1' 'a timed-out write is uncertain' "$(link)"
reset
echo 'gh: upstream said HTTP 404 (HTTP 502)' >"$S/post.err"
record '4|1' 'two statuses in one failure are uncertain' "$(link)"
reset; took
cat >"$S/issue-42.after.json" <<'JSON_EOF'
not json
JSON_EOF
record '4|1' 'a child read-back that fails' "$(link)"
reset; took
echo 'HTTP 502: Bad Gateway' >"$S/post.err"
printf '%s\n' 'oops' >"$S/list.after.json"
record '4|1' 'a list read-back that fails' "$(link)"

# The list read follows every page and wants the child once.
reset
linked_child >"$S/issue-42.after.json"
jq -cn --arg url "$url" --argjson big "$big" \
	'[range(1; 150) | {repository_url: $url, number: (. + 100), id: (. + 1000), state: "open"}]
	 + [{repository_url: $url, number: 42, id: $big, state: "open"}]' >"$S/list.after.json"
record '0|1' 'the child on page 2 of the list' "$(link)"
after_list() { # after_list <label> <jq edit of the page-2 list>: the write's read-back must refuse it
	jq -c "$2" "$S/list.after.json" >"$S/list2"
	cp "$S/list.after.json" "$S/list.keep"
	mv "$S/list2" "$S/list.after.json"
	rm -f "$S/posted"
	record '4|1' "$1" "$(link)"
	mv "$S/list.keep" "$S/list.after.json"
}
after_list 'the child listed twice' '. + [.[-1]]'
after_list 'another entry with the child'"'"'s number' '. + [.[-1] | .id = 5]'
after_list 'an entry with no id' '. + [{repository_url: .[0].repository_url, number: 9, state: "open"}]'
after_list 'an entry with no repository' '. + [{number: 9, id: 9, state: "open"}]'
after_list 'the child closed in the list' '.[-1].state = "closed"'
after_list 'the child a pull request in the list' '.[-1].pull_request = {url: "x"}'
after_list 'the child in another repository' '.[-1].repository_url = "https://api.github.com/repos/example/other"'
after_list 'the list holds an id one off' '.[-1].id = 9007199254740992'
reset
linked_child >"$S/issue-42.after.json"
linked_child | jq -cs . >"$S/list.after.json"
issue 7 7001 '.state = "closed"' >"$S/issue-7.after.json"
record '4|1' 'the epic closed after the write' "$(link)"
reset
linked_child >"$S/issue-42.after.json"
linked_child | jq -cs . >"$S/list.after.json"
touch "$S/fail-list"
record '1|0' 'a failed list read before the write' "$(link)"

# Before the write, the parent and the list must agree.
reset
issue 7 7001 ".parent_issue_url = \"$url/issues/42\"" >"$S/issue-7.json"
record '3|0' 'the epic is a sub-issue of the child' "$(link)"
reset
linked_child >"$S/issue-42.json"
linked_child | jq -c ".parent_issue_url = \"$url/issues/9\"" | jq -cs . >"$S/list.json"
record '4|0' 'the list names another parent for the child' "$(link)"
reset
echo 'gh: connection lost while handling upstream HTTP 404' >"$S/post.err"
record '4|1' 'a 4xx mentioned without gh'"'"'s status line is uncertain' "$(link)"
reset
printf '%s\n' 'gh: Validation Failed (HTTP 422)' 'connection reset by peer' >"$S/post.err"
record '4|1' 'a status line that does not end stderr is uncertain' "$(link)"
reset; took
issue 7 7001 ".parent_issue_url = \"$url/issues/42\"" >"$S/issue-7.after.json"
record '3|1' 'the epic became the child'"'"'s sub-issue during the write' "$(link)"
reset
linked_child >"$S/issue-42.json"
touch "$S/fail-list"
record '4|0' 'already parented, but the list read fails' "$(link)"
reset
linked_child >"$S/issue-42.json"
{ linked_child; issue 42 777 '.repository_url = "https://api.github.com/repos/example/other"'; } | jq -cs . >"$S/list.json"
record '0|0' 'a same-numbered issue of another repository in the list' "$(link)"
reset
linked_child >"$S/issue-42.json"
linked_child | jq -c '.number = 43' | jq -cs . >"$S/list.json"
record '4|0' 'the child'"'"'s id listed under another number' "$(link)"
reset
echo 'gh: Client Closed Request (HTTP 499)' >"$S/post.err"
record '4|1' 'a 499 is uncertain' "$(link)"
mkdir -p "$tmp/roundjq"
cat >"$tmp/roundjq/jq" <<ROUND_EOF
#!/bin/sh
[ "\$*" = "-c tostring" ] && { echo '"9007199254740992"'; exit 0; }
exec $(command -v jq) "\$@"
ROUND_EOF
chmod +x "$tmp/roundjq/jq"
reset
record '1|0' 'a jq that rounds' "$(PATH=$tmp/roundjq:$PATH link)"
record '4|0' '--check, a jq that rounds' "$(PATH=$tmp/roundjq:$PATH run --check -R github.com/example/test 7 7001 42 "$big")"
reset
linked_child | jq -cs . >"$S/list.json"
record '4|0' 'no parent, but listed' "$(link)"
reset
issue 42 "$big" '.id = 5' | jq -cs . >"$S/list.json"
record '4|0' 'no parent, the number listed under another id' "$(link)"
reset
issue 42 "$big" '.id = 5 | .repository_url = ""' | jq -cs . >"$S/list.json"
record '1|0' 'a list entry with an empty repository' "$(link)"
reset
issue 9 9001 '.repository_url = "http://api.github.com/repos/example/test"' | jq -cs . >"$S/list.json"
record '1|0' 'a list entry with a non-HTTPS repository' "$(link)"
reset
printf '[{"repository_url":"%s","number":42.0,"id":%s,"state":"open"}]\n' "$url" "$big" >"$S/list.json"
record '1|0' 'a list entry numbered 42.0' "$(link)"
reset
issue 42 "$big" '.parent_issue_url = ""' >"$S/issue-42.json"
record '1|0' 'an empty parent_issue_url' "$(link)"
reset
issue 9 9001 '.id = 9.5' | jq -cs . >"$S/list.json"
record '1|0' 'a list entry with a fractional id' "$(link)"

# A parent that is a string but not a URL is never read as none.
for p in none NONE; do
	reset
	issue 42 "$big" ".parent_issue_url = \"$p\"" >"$S/issue-42.json"
	record '1|0' "a parent string '$p'" "$(link)"
done
reset
issue 42 "$big" ".parent_issue_url = \"$url/issues/7\\n\"" >"$S/issue-42.json"
record '1|0' 'a parent URL with a newline' "$(link)"

# --check never writes.
reset
record '6|0' '--check, not linked' "$(run --check -R github.com/example/test 7 7001 42 "$big")"
linked_child >"$S/issue-42.json"
linked_child | jq -cs . >"$S/list.json"
record '0|0' '--check, linked' "$(run --check -R github.com/example/test 7 7001 42 "$big")"
issue 42 "$big" ".parent_issue_url = \"$url/issues/9\"" >"$S/issue-42.json"
record '3|0' '--check, another parent' "$(run --check -R github.com/example/test 7 7001 42 "$big")"
reset
linked_child | jq -cs . >"$S/list.json"
record '4|0' '--check, no parent but listed' "$(run --check -R github.com/example/test 7 7001 42 "$big")"
reset
touch "$S/fail-42"
record '4|0' '--check, a failed read' "$(run --check -R github.com/example/test 7 7001 42 "$big")"
reset
issue 42 "$big" '.state = "closed"' >"$S/issue-42.json"
record '4|0' '--check, a check fails' "$(run --check -R github.com/example/test 7 7001 42 "$big")"
mkdir "$tmp/nomktemp"
printf '#!/bin/sh\nexit 1\n' >"$tmp/nomktemp/mktemp"
chmod +x "$tmp/nomktemp/mktemp"
reset
record '4|0' '--check, no temporary directory' "$(PATH=$tmp/nomktemp:$PATH run --check -R github.com/example/test 7 7001 42 "$big")"
record '1|0' 'no temporary directory before a write' "$(PATH=$tmp/nomktemp:$PATH link)"

# Hosts and case.
reset
url=https://API.GitHub.com/repos/EXAMPLE/test
linked_child >"$S/issue-42.json"
linked_child | jq -cs . >"$S/list.json"
issue 7 7001 >"$S/issue-7.json"
record '0|0' 'linked, with mixed-case URLs' "$(run --check -R github.com/example/TEST 7 7001 42 "$big")"
reset
url=https://ghe.example.com:8443/api/v3/repos/example/test
issue 7 7001 >"$S/issue-7.json"
issue 42 "$big" >"$S/issue-42.json"
record '6|0' 'a host with a port' "$(run --check -R ghe.example.com:8443/example/test 7 7001 42 "$big")"
url=https://api.github.com/repos/example/test
reset
url=https://GHE.example.com/api/v3/repos/Example/Test
issue 7 7001 >"$S/issue-7.json"
issue 42 "$big" >"$S/issue-42.json"
record '6|0' 'a GHES host, case-blind' "$(run --check -R ghe.example.com/example/test 7 7001 42 "$big")"
record '0' 'GHES calls name the host' "$(grep -vc -- '--hostname ghe.example.com' "$S/calls")"
reset
url=https://api.acme.ghe.com/repos/example/test
issue 7 7001 >"$S/issue-7.json"
issue 42 "$big" >"$S/issue-42.json"
record '6|0' 'a *.ghe.com host' "$(run --check -R acme.ghe.com/example/test 7 7001 42 "$big")"
url=https://api.github.com/repos/example/test

# Usage: exit 2, and gh is never called.
usage_case() { # usage_case <label> <args...>
	local label=$1
	shift
	reset
	record '2|0|0' "usage: $label" "$(run "$@")|$(wc -l <"$S/calls" | tr -d ' ')"
}
usage_case 'no -R' 7 7001 42 "$big"
usage_case 'no arguments'
usage_case 'five numbers' -R github.com/example/test 7 7001 42 "$big" 9
usage_case 'a trailing -R' 7 7001 42 "$big" -R
usage_case 'three numbers' -R github.com/example/test 7 7001 42
usage_case 'a leading zero' -R github.com/example/test 07 7001 42 "$big"
usage_case 'a sign' -R github.com/example/test 7 7001 42 "-$big"
usage_case 'a 17-digit number' -R github.com/example/test 7 7001 12345678901234567 "$big"
usage_case 'a 20-digit id' -R github.com/example/test 7 7001 42 12345678901234567890
usage_case 'shell syntax' -R github.com/example/test '7;id' 7001 42 "$big"
usage_case 'a newline' -R github.com/example/test 7 7001 "$(printf '42\n43')" "$big"
usage_case 'the same issue' -R github.com/example/test 42 7001 42 "$big"
usage_case '-R twice after an empty one' -R '' -R github.com/example/test 7 7001 42 "$big"
usage_case '-R twice' -R github.com/example/other -R github.com/example/test 7 7001 42 "$big"
usage_case '-R taking --check' -R --check -R github.com/example/test 7 7001 42 "$big"
usage_case '--check twice' --check --check -R github.com/example/test 7 7001 42 "$big"
usage_case 'the same id' -R github.com/example/test 7 "$big" 42 "$big"
usage_case 'a 40-character owner' -R "github.com/$(printf 'a%.0s' $(seq 40))/test" 7 7001 42 "$big"
usage_case 'repo ..' -R github.com/example/.. 7 7001 42 "$big"
usage_case 'no repo' -R github.com/example 7 7001 42 "$big"
usage_case 'an unknown flag' --force -R github.com/example/test 7 7001 42 "$big"

# Inside an Antigravity turn it refuses before any call.
reset
record '5|0|0' 'refused inside an Antigravity turn' \
	"$(PR_NOTIFIER_AGY_TURN=h1 run -R github.com/example/test 7 7001 42 "$big")|$(wc -l <"$S/calls" | tr -d ' ')"

# The invocation trackers/github.md shows, with its placeholders filled in,
# run from a copy of the plugin whose path holds a space.
mkdir -p "$tmp/installed plugin"
cp -R "$plugin/scripts" "$tmp/installed plugin/scripts"
doc="$plugin/skills/ticket-workflow/trackers/github.md"
shown=$(extract_block "$doc" 'link-sub-issue.sh' | grep 'link-sub-issue.sh')
record '1' 'the docs show one invocation' "$(printf '%s\n' "$shown" | grep -c .)"
filled=$(printf '%s\n' "$shown" | sed -e "s#<P>#$tmp/installed plugin#" -e 's#<host>/<owner>/<repo>#github.com/example/test#' \
	-e 's#<epic>#7#' -e 's#<epic_id>#7001#' -e "s#<child_id>#$big#" -e 's#<child>#42#')
reset
linked_child >"$S/issue-42.after.json"
linked_child | jq -cs . >"$S/list.after.json"
bash -c "$filled" 2>"$tmp/err" >/dev/null
record '0|1' 'the documented invocation links' "$?|$(wc -l <"$S/posted" | tr -d ' ')"

finish
