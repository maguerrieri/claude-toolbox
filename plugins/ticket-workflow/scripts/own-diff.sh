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
# Each side is git diff --binary -U3 from its fork point (submodules shown
# whatever the config says), with three things normalized: index lines
# cut to the file's mode (their blob ids move with the base; a binary
# patch, or a file whose mode changes, keeps them, since its delta or new
# mode applies to that source), hunk headers
# cut to "@@" (their line numbers and function names move when a base edits
# lines above a change), and the value of the top-level "version" line of a
# .claude-plugin/plugin.json masked (a restack takes a version above the
# base's; the line itself still counts). The three context lines stay, so a
# change moved within a file, or one whose neighboring lines the new base
# rewrote, reads as changed, and so does a change whose old lines occur more
# than once in its file, since its context can't say where it sits. That
# fails closed: a restack whose base stayed clear of the change and its
# context, apart from the version, reads as unchanged, and anything else
# asks for a fresh look.
#
# Exits 0 when the two are identical. Exits 1 when they differ, printing a
# diff of the two listings on stdout ("-" the approved change, "+" the new)
# so the caller can say what changed. Exits 2 on a usage error, a commit
# missing from this checkout or no shared history. Reads only this checkout,
# so fetch first. A content change to a file whose path git quotes (a quote,
# backslash or control character in it) always reads as changed.
#
# For ticket-workflow's supervised T3 START (phases/t3-start.md, *Restack*).
# Standalone (git only), and written for macOS's /bin/bash 3.2.
set -uo pipefail

if [ $# -ne 4 ]; then
	echo "usage: own-diff.sh <old-base> <approved-head> <new-base> <new-head>" >&2
	exit 2
fi
shas=
for rev in "$@"; do
	sha=$(git rev-parse --verify --quiet "$rev^{commit}" 2>/dev/null) || {
		echo "own-diff.sh: no commit $rev in this checkout" >&2
		exit 2
	}
	shas="$shas $sha"
done
set -- $shas
unset GIT_DIFF_OPTS # it would override -U3

tmp=$(mktemp -d) || exit 2
trap 'rm -rf "$tmp"' EXIT

listing() { # listing <base> <head> <file>: the normalized change of <head> since <base>
	local fork n file_path
	fork=$(git merge-base "$1" "$2" 2>/dev/null) || {
		echo "own-diff.sh: $1 and $2 share no history" >&2
		exit 2
	}
	git -c core.quotepath=off -c diff.suppressBlankEmpty=false diff --binary \
		--no-color --no-ext-diff --no-textconv --no-relative --no-renames \
		--ignore-submodules=none --submodule=short --diff-algorithm=myers \
		--inter-hunk-context=0 --full-index --src-prefix=a/ --dst-prefix=b/ \
		-U3 "$fork" "$2" -- >"$3.raw" 2>/dev/null || {
		echo "own-diff.sh: can't diff $fork..$2" >&2
		exit 2
	}
	awk '
		/^diff --git / { manifest = ($0 ~ /(^| b\/|\/)\.claude-plugin\/plugin\.json$/); print; next }
		/^index / { idx = $0; if (NF == 3) print "mode " $3; next }
		/^GIT binary patch$/ { print idx; print; next } # a delta needs its source
		/^@@ / { print "@@"; next }
		manifest && /^[-+]  "version": "[^"]*",?$/ { sub(/: "[^"]*"/, ": \"*\""); print; next }
		{ print }
	' "$3.raw" >"$3" || exit 2
	# A mode change approves the file's content as it was: keep its blob ids.
	git -c core.quotepath=off diff --raw --no-abbrev --no-renames \
		--no-relative --ignore-submodules=none "$fork" "$2" -- 2>/dev/null |
		awk '$1 != ":000000" && $2 != "000000" && substr($1, 2) != $2 { print "mode change " $0 }' >>"$3" || exit 2
	# A hunk is placed only by its context, so one whose old lines occur more
	# than once in the file it patches could sit in either place: fail closed.
	awk -v dir="$3.pre" '
		function flush() { if (lines) { n++; close(dir "." n); print file > (dir "." n ".path"); close(dir "." n ".path") } lines = 0 }
		/^diff --git / { flush(); file = ""; link = 0; body = 0; next }
		/^@@ / { flush(); body = 1; next }
		body { if (file != "" && /^[ -]/) { lines++; print substr($0, 2) > (dir "." n + 1) } next }
		/^(index .* |(new|deleted) file mode )160000$/ { link = 1; next }
		/^--- a\// { file = link ? "" : substr($0, 7); sub(/\t$/, "", file); next }
		/^--- "/ { file = "\"quoted"; next }
		/^--- / { file = ""; next }
		END { flush() }
	' "$3.raw" || exit 2
	n=1
	while [ -f "$3.pre.$n.path" ]; do
		file_path=$(cat "$3.pre.$n.path")
		git cat-file blob "$fork:$file_path" >"$3.src" 2>/dev/null &&
			awk 'NR == FNR { want[++k] = $0; next } { have[++m] = $0 }
				END { for (i = 1; i + k - 1 <= m; i++) { for (j = 1; j <= k && have[i + j - 1] "" == want[j] ""; j++); if (j > k) c++ }
					exit c == 1 ? 0 : 1 }' "$3.pre.$n" "$3.src" || {
			echo "own-diff.sh: a change to $file_path can't be placed by its context alone; read it as changed"
			exit 1
		}
		n=$((n + 1))
	done
}

listing "$1" "$2" "$tmp/old"
listing "$3" "$4" "$tmp/new"
if cmp -s "$tmp/old" "$tmp/new"; then
	exit 0
fi
diff -u "$tmp/old" "$tmp/new" | sed '1,2d'
exit 1
