#!/usr/bin/env bash
# review-criteria.sh — print the opening of a review prompt: the reviewer's
# rules from roles/reviewer.md, unchanged, then its criteria block (severity
# and every checklist, #531). It takes no arguments and doesn't look at the
# change: the reviewer, who reads the files, picks the lists that fit.
# local-review.sh opens every CLI prompt with this output, and on T3
# profiles/t3-review.md opens every brief with it, so each host gets the same
# text from one definition.
#
# Exit 0 with the text on stdout; 2, with nothing on stdout, for an argument or
# a charter whose blocks are missing, empty or malformed.
set -u

case $0 in */*) here=${0%/*} ;; *) here=. ;; esac
unset CDPATH # with it set, cd can print the directory it picks
here=$(cd -- "$here" && pwd) || exit 2
charter="$here/../skills/ticket-workflow/roles/reviewer.md"

die() {
	echo "review-criteria.sh: $*" >&2
	exit 2
}
[ $# -eq 0 ] || die "unexpected argument '$1'; usage: review-criteria.sh"
[ -r "$charter" ] || die "the reviewer's charter is missing: $charter"
block() { # block <name>: the charter's text between <name>'s markers; fails unless they are one pair, in order, around some text and no other marker
	awk -v s="<!-- $1:start -->" -v e="<!-- $1:end -->" '
		$0 == s { starts++; f = 1; next }
		$0 == e { ends++; if (!f) bad = 1; f = 0; next }
		f && /^<!-- .*:(start|end) -->$/ { bad = 1 }
		f { print; if (NF) text = 1 }
		END { exit !(starts == 1 && ends == 1 && text && !bad) }' "$charter" ||
		die "the charter's '$1' block is missing, empty or malformed"
}
# Read both blocks first, so a bad one prints nothing.
rules=$(block reviewer-rules) || exit 2
criteria=$(block review-criteria) || exit 2
printf '%s\n\n%s\n' "$rules" "$criteria"
