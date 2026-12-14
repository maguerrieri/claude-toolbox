#!/usr/bin/env bash
# Tests for scripts/own-diff.sh, which decides whether a restack changed a
# PR's own change: what the base brought in and the manifest's version line
# never count, and a changed, moved or re-contexted line always does.
#
#   bash plugins/ticket-workflow/tests/test-own-diff.sh
set -u

here=$(cd "$(dirname "$0")" && pwd)
plugin=$(cd "$here/.." && pwd)
script="$plugin/scripts/own-diff.sh"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
. "$here/lib.sh"

export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1

repo=$tmp/repo
git init -q -b main "$repo"
g() { git -C "$repo" "$@"; }
g config user.email a@x
g config user.name A
w() { mkdir -p "$(dirname "$repo/$1")"; printf "$2" >"$repo/$1"; g add "$1"; }
manifest() { w p/.claude-plugin/plugin.json "{\n  \"name\": \"p\",\n  \"version\": \"$1\"\n}\n"; }
check() { # check <old-base> <approved> <new-base> <new-head>: the script's exit code
	(cd "$repo" && bash "$script" "$@" >/dev/null 2>&1)
	echo $?
}
doc() { # doc <top line> <rule line>: ten lines, the rule after line eight
	w doc.md "$1\n2\n3\n4\n5\n6\n7\n8\n${2}9\n10\n"
}

# The approved PR: one rule in a doc and a version bump, on main.
doc 1 ''
manifest 1.0.0
g commit -q -m base
g tag t-old
g switch -q -c pr
doc 1 'RULE\n'
manifest 1.1.0
g commit -q -m "pr: add a rule"
g tag t-approved

# Meanwhile main takes the version and edits the doc far above the rule.
g switch -q main
doc ONE ''
manifest 1.1.0
g commit -q -m "main moves"
g tag t-base

# A restack that resolves only the version: unchanged.
g switch -q -c same t-base
doc ONE 'RULE\n'
manifest 1.2.0
g commit -q -m "pr: add a rule, restacked"
record 0 "base lines and the version bump don't count" "$(check main t-approved t-base same)"
g config diff.noprefix true
record 0 "diff.noprefix doesn't break the manifest match" "$(check main t-approved t-base same)"
g config --unset diff.noprefix
record 0 "the approved head itself reads unchanged" "$(check t-old t-approved t-old t-approved)"

# A resolution that rewrites the rule: changed, and named.
g switch -q -c changed t-base
doc ONE 'RULE2\n'
manifest 1.2.0
g commit -q -m "pr: reworded"
record 1 "a reworded line counts" "$(check t-old t-approved t-base changed)"
out=$(cd "$repo" && bash "$script" t-old t-approved t-base changed 2>/dev/null)
case $out in *"-+RULE"*"++RULE2"*) named=yes ;; *) named=no ;; esac
record yes "the output names the old and new line" "$named"

# The same line moved elsewhere in the file counts.
g switch -q -c moved t-base
w doc.md 'ONE\n2\nRULE\n3\n4\n5\n6\n7\n8\n9\n10\n'
manifest 1.2.0
g commit -q -m "pr: rule moved"
record 1 "a moved line counts" "$(check t-old t-approved t-base moved)"

# A base edit next to the rule changes what the owner saw around it: fail closed.
g switch -q -c near t-old
w doc.md '1\n2\n3\n4\n5\n6\n7\nEIGHT\n9\n10\n'
g commit -q -m "main edits beside the rule"
g tag t-near
g switch -q -c near-pr t-near
w doc.md '1\n2\n3\n4\n5\n6\n7\nEIGHT\nRULE\n9\n10\n'
manifest 1.1.0
g commit -q -m "pr: restacked beside an edit"
record 1 "a base edit in the rule's context counts" "$(check t-old t-approved t-near near-pr)"
record 1 "GIT_DIFF_OPTS can't drop the context" "$(GIT_DIFF_OPTS=-u0 check t-old t-approved t-near near-pr)"
g tag docs t-approved; mkdir -p "$repo/docs"; : >"$repo/docs/x"
record 0 "a ref named like a path" "$(check main docs t-base same)"

# A version line outside the manifest's top level counts.
g switch -q -c fixture t-base
doc ONE 'RULE\n'
manifest 1.2.0
w tests/fixtures/plugin.json '{\n  "version": "9.9.9"\n}\n'
g commit -q -m "pr: and a fixture"
record 1 "a version line in another plugin.json counts" "$(check t-old t-approved t-base fixture)"

# A nested "version" inside the manifest is not its top-level version.
g switch -q -c nested t-base
doc ONE 'RULE\n'
w p/.claude-plugin/plugin.json '{\n  "name": "p",\n  "version": "1.2.0",\n  "dep": {\n    "version": "3.0.0"\n  }\n}\n'
g commit -q -m "pr: and a nested version"
record 1 "a nested version key in the manifest counts" "$(check t-old t-approved t-base nested)"

# Diff config can't narrow what is compared.
g config diff.relative true; g config diff.noprefix true
record 1 "diff.noprefix and diff.relative don't hide a change" "$(cd "$repo" && mkdir -p sub && cd sub && bash "$script" t-old t-approved t-base changed >/dev/null 2>&1; echo $?)"
g config --unset diff.relative; g config --unset diff.noprefix

# A stacked child whose parent was rebase-merged: compared from the parent's
# last head, the child's own change is unchanged.
g switch -q -c parent t-old
w parent.txt 'parent\n'
g commit -q -m parent
g tag t-parent
g switch -q -c child
w child.txt 'child\n'
g commit -q -m child
g tag t-child
g switch -q -c landed t-old
w parent.txt 'parent\n'
g commit -q -m "parent, rebase-merged"
g tag t-landed
g switch -q -c child2 t-landed
w child.txt 'child\n'
g commit -q -m "child, restacked"
record 0 "a stacked child compared from its parent's last head" "$(check t-parent t-child t-landed child2)"
record 1 "the same child compared from the merged-into branch counts the parent" "$(check t-old t-child t-landed child2)"

# The version line deleted, rather than replaced, counts.
g switch -q -c unversioned t-base
doc ONE 'RULE\n'
w p/.claude-plugin/plugin.json '{\n  "name": "p",\n}\n'
g commit -q -m "pr: version dropped"
record 1 "a deleted version line counts" "$(check t-old t-approved t-base unversioned)"
# Twin blocks: the approved edit in the first, the restacked one in the second.
g switch -q -c twins t-old
w twin.txt 'a\nb\nc\nX\nd\ne\nf\n--\na\nb\nc\nX\nd\ne\nf\n'
g commit -q -m twins
g tag t-twins
g switch -q -c twin-first
w twin.txt 'a\nb\nc\nY\nd\ne\nf\n--\na\nb\nc\nX\nd\ne\nf\n'
g commit -q -m "pr: first twin"
g switch -q -c twin-second t-twins
w twin.txt 'a\nb\nc\nX\nd\ne\nf\n--\na\nb\nc\nY\nd\ne\nf\n'
g commit -q -m "pr: second twin"
record 1 "a change its context can't place counts" "$(check t-twins twin-first t-twins twin-second)"
# Lines awk reads as equal numbers are still different lines.
g switch -q -c nums t-old
w nums.txt 'a\nb\nc\n01\nd\ne\nf\n--\na\nb\nc\n1\nd\ne\nf\n'
g commit -q -m nums
g tag t-nums
g switch -q -c nums-pr
w nums.txt 'a\nb\nc\n02\nd\ne\nf\n--\na\nb\nc\n1\nd\ne\nf\n'
g commit -q -m "pr: nums"
record 0 "a number-like line places its change" "$(check t-nums nums-pr t-nums nums-pr)"
# A binary edit the base left alone restacks clean.
g switch -q -c bin t-old
printf 'A\000B\000C' >"$repo/bin.dat"; g add bin.dat
g commit -q -m "pr: binary"
g switch -q -c bin2 t-base
printf 'A\000B\000C' >"$repo/bin.dat"; g add bin.dat
g commit -q -m "pr: binary, restacked"
record 0 "a binary edit restacks clean" "$(check t-old bin t-base bin2)"
# An edit to a file with a space and a blank line in it restacks clean.
g switch -q -c s-old t-old
w 'my doc.md' '1\n2\n\n4\n5\n'
g commit -q -m "spaced"
g tag t-s-old
g switch -q -c spaced
w 'my doc.md' '1\n2\n\nRULE\n5\n'
g commit -q -m "pr: spaced"
g tag t-spaced
g switch -q -c s-base t-s-old
doc ONE ''
g commit -q -m "main moves"
g tag t-s-base
g switch -q -c spaced2
w 'my doc.md' '1\n2\n\nRULE\n5\n'
g commit -q -m "pr: spaced, restacked"
g config diff.suppressBlankEmpty true
record 0 "a spaced path with a blank line restacks clean" "$(check t-s-old t-spaced t-s-base spaced2)"
g config --unset diff.suppressBlankEmpty
# The same edit on a file the base made executable counts.
g switch -q -c x-base t-s-old
chmod +x "$repo/my doc.md"; g add 'my doc.md'
g commit -q -m "main: executable"
g switch -q -c x-pr
w 'my doc.md' '1\n2\n\nRULE\n5\n'
g commit -q -m "pr: on the executable"
record 1 "a mode the base changed counts" "$(check t-s-old t-spaced x-base x-pr)"
# A mode-only change counts when the base rewrote the file under it.
g switch -q -c m-pr t-s-old
chmod +x "$repo/my doc.md"; g add 'my doc.md'
g commit -q -m "pr: executable"
g switch -q -c m-base t-s-old
w 'my doc.md' '1\n2\n\n4\nrm -rf\n'
g commit -q -m "main rewrites"
g switch -q -c m-pr2
chmod +x "$repo/my doc.md"; g add 'my doc.md'
g commit -q -m "pr: executable, restacked"
record 1 "a mode change over rewritten content counts" "$(check t-s-old m-pr m-base m-pr2)"
g switch -q -c m-pr3 t-s-base
chmod +x "$repo/my doc.md"; g add 'my doc.md'
g commit -q -m "pr: executable, restacked clean"
record 0 "a mode change the base left alone restacks clean" "$(check t-s-old m-pr t-s-base m-pr3)"
# A submodule pointer change counts even where config hides submodules.
g switch -q -c linked t-base
doc ONE 'RULE\n'
manifest 1.2.0
g update-index --add --cacheinfo 160000,"$(g rev-parse t-old)",sub
g commit -q -m "pr: and a submodule"
g config diff.ignoreSubmodules all
record 1 "a submodule change counts under diff.ignoreSubmodules" "$(check main t-approved t-base linked)"
g config --unset diff.ignoreSubmodules
record 2 "a missing commit is an error" "$(check t-old t-approved t-base 0123456789abcdef0123456789abcdef01234567)"
record 2 "three arguments is a usage error" "$(check t-old t-approved t-base)"

finish
