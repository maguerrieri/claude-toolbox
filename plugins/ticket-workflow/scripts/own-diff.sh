#!/usr/bin/env bash
# own-diff.sh — did a restack change a PR's own change?
#
#   own-diff.sh <old-base> <approved-head> <new-base> <new-head>
#
# Compares what <approved-head> changes since its fork point with
# <old-base> against what <new-head> changes since its fork point with
# <new-base> (each git merge-base), so what a base brought in never counts.
# <old-base> is the base the approval saw: for a stacked PR whose parent has
# since merged, the parent's last head, not the branch it merged into.
#
# Each side is git diff --binary -U3 from its fork point, with three things
# dropped: index lines (their blob ids move with the base), hunk headers
# (their line numbers and function names move when a base edits lines above
# a change), and the top-level "version" line of a .claude-plugin/plugin.json
# (a restack takes a version above the base's). The three context lines stay,
# so a change moved within a file, or one whose neighboring lines the new
# base rewrote, reads as changed. That fails closed: a restack whose base
# stayed clear of the change and its context, apart from the version, reads
# as unchanged, and anything else asks for a fresh look.
#
# Exits 0 when the two are identical. Exits 1 when they differ, printing a
# diff of the two listings on stdout ("-" the approved change, "+" the new)
# so the caller can say what changed. Exits 2 on a usage error, a commit
# missing from this checkout or no shared history. Reads only this checkout,
# so fetch first.
#
# For ticket-workflow's supervised T3 START (phases/t3-start.md, *Restack*).
# Standalone (git only), and written for macOS's /bin/bash 3.2.
set -uo pipefail

if [ $# -ne 4 ]; then
	echo "usage: own-diff.sh <old-base> <approved-head> <new-base> <new-head>" >&2
	exit 2
fi
for rev in "$@"; do
	git rev-parse --verify --quiet "$rev^{commit}" >/dev/null 2>&1 || {
		echo "own-diff.sh: no commit $rev in this checkout" >&2
		exit 2
	}
done

tmp=$(mktemp -d) || exit 2
trap 'rm -rf "$tmp"' EXIT

listing() { # listing <base> <head> <file>: the normalized change of <head> since <base>
	local fork
	fork=$(git merge-base "$1" "$2" 2>/dev/null) || {
		echo "own-diff.sh: $1 and $2 share no history" >&2
		exit 2
	}
	git -c core.quotepath=off diff --binary --no-color --no-ext-diff --no-textconv \
		--no-relative --no-renames --src-prefix=a/ --dst-prefix=b/ -U3 "$fork" "$2" 2>/dev/null | awk '
		/^diff --git / { manifest = ($0 ~ /(^| b\/|\/)\.claude-plugin\/plugin\.json$/); print; next }
		/^index / { next }
		/^@@ / { print "@@"; next }
		manifest && /^[-+]  "version": "[^"]*",?$/ { next }
		{ print }
	' >"$3" || {
		echo "own-diff.sh: can't diff $fork..$2" >&2
		exit 2
	}
}

listing "$1" "$2" "$tmp/old"
listing "$3" "$4" "$tmp/new"
if cmp -s "$tmp/old" "$tmp/new"; then
	exit 0
fi
diff -u "$tmp/old" "$tmp/new" | sed '1,2d'
exit 1
