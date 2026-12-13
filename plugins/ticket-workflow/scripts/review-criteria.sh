#!/usr/bin/env bash
# review-criteria.sh — print the opening of a review prompt: the reviewer's
# rules from roles/reviewer.md, unchanged, then its severity block, then the
# criteria block for each kind of change the paths on stdin touch (#531).
# local-review.sh opens every CLI prompt with this output, and on T3
# profiles/t3-review.md opens every brief with it, so each host gets the same
# text from one definition.
#
#   review-criteria.sh [--type <type>]... [-z] [--types-only] < paths
#
# stdin        the change's paths, one per line (with -z, NUL-separated, as
#              `git diff --name-only -z` prints them), deletions included
# --type <t>   add a type the paths didn't select (repeatable); the paths'
#              types are a floor the caller can add to but never remove from
# --types-only print only the selected types, one per line
#
# Types, in the order they print: policy, code, design, release. A path
# takes the first of these that matches it, checked in this order:
#   design   */specs/*, */adr/*, *-design.md
#   policy   *.md under skills/, commands/ or agents/; AGENTS.md, CLAUDE.md,
#            GEMINI.md; .claude/rules/*
#   code     program files (*.sh, *.py, *.jq, *.js, *.ts, …), anything under
#            scripts/, hooks/ or tests/, and .github/workflows/*
#   release  a plugin manifest, marketplace.json, package.json, pyproject.toml
# A path that matches none (a README, say) adds nothing.
#
# Exit 0 with the text on stdout; 2 for a usage error or a charter missing a
# block, with nothing on stdout.
set -u

case $0 in */*) here=${0%/*} ;; *) here=. ;; esac
here=$(cd "$here" && pwd)
charter="$here/../skills/ticket-workflow/roles/reviewer.md"
usage="usage: review-criteria.sh [--type policy|code|design|release]... [-z] [--types-only] < paths"
all='policy code design release'

die() {
	echo "review-criteria.sh: $*" >&2
	exit 2
}

added='' nul=0 only=0
while [ $# -gt 0 ]; do
	case $1 in
	--type)
		[ $# -ge 2 ] || die "--type needs a value; $usage"
		case " $all " in *" $2 "*) ;; *) die "unknown type '$2'; $usage" ;; esac
		added="$added $2"
		shift 2
		;;
	-z)
		nul=1
		shift
		;;
	--types-only)
		only=1
		shift
		;;
	*) die "unexpected argument '$1'; $usage" ;;
	esac
done

classify() { # classify <path>: the path's type, or nothing
	case $1 in
	*/specs/* | specs/* | */adr/* | adr/* | *-design.md) echo design ;;
	skills/*.md | */skills/*.md | commands/*.md | */commands/*.md | agents/*.md | */agents/*.md | \
		AGENTS.md | */AGENTS.md | CLAUDE.md | */CLAUDE.md | GEMINI.md | */GEMINI.md | \
		.claude/rules/* | */.claude/rules/*) echo policy ;;
	*.sh | *.bash | *.zsh | *.py | *.jq | *.js | *.mjs | *.cjs | *.ts | *.rb | *.go | *.rs | *.lua | \
		scripts/* | */scripts/* | hooks/* | */hooks/* | tests/* | */tests/* | .github/workflows/*) echo code ;;
	*/.claude-plugin/*.json | .claude-plugin/*.json | package.json | */package.json | \
		pyproject.toml | */pyproject.toml) echo release ;;
	esac
}

found=" $added "
if [ "$nul" = 1 ]; then
	while IFS= read -r -d '' p; do
		[ -n "$p" ] && found="$found $(classify "$p") "
	done
else
	while IFS= read -r p || [ -n "$p" ]; do
		[ -n "$p" ] && found="$found $(classify "$p") "
	done
fi
selected=''
for t in $all; do
	case $found in *" $t "*) selected="$selected $t" ;; esac
done
selected=${selected# }

if [ "$only" = 1 ]; then
	for t in $selected; do echo "$t"; done
	exit 0
fi

[ -r "$charter" ] || die "the reviewer's charter is missing: $charter"
block() { # block <name>: the charter's text between <name>'s markers; fails if they aren't one pair
	local s="<!-- $1:start -->" e="<!-- $1:end -->"
	[ "$(grep -cxF -- "$s" "$charter")" = 1 ] && [ "$(grep -cxF -- "$e" "$charter")" = 1 ] ||
		die "the charter needs exactly one '$s' and one '$e'"
	awk -v s="$s" -v e="$e" '$0 == e { f = 0 } f { print } $0 == s { f = 1 }' "$charter"
}
# Build the whole text first, so a missing block prints nothing.
text=$(block reviewer-rules) || exit 2
[ -n "$text" ] || die "the reviewer's rules are empty in $charter"
b=$(block review-criteria:severity) || exit 2
text="$text

## Severity

$b

## Criteria for this change
"
if [ -z "$selected" ]; then
	text="$text
No criteria list matches this change's files, so use the rules' default order."
else
	text="$text
This change touches: $(echo "$selected" | sed 's/ /, /g')."
	for t in $selected; do
		b=$(block "review-criteria:$t") || exit 2
		text="$text

$b"
	done
fi
printf '%s\n' "$text"
