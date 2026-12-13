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
# takes the first rule below that matches it, checked in this order:
#   code     a program file (*.sh, *.py, *.jq, *.js, *.ts, …), wherever it is
#   design   */specs/*, */adr/*, */plans/*, *-design.md
#   policy   *.md under skills/, commands/ or agents/; AGENTS.md, CLAUDE.md,
#            GEMINI.md; .claude/rules/*
#   code     anything under scripts/, bin/, tools/, hooks/ or tests/;
#            .github/workflows/*;
#            hooks.json, .mcp.json and Claude Code's settings files
#   release  a plugin manifest (.claude-plugin/, .antigravity-plugin/),
#            marketplace.json, package.json, pyproject.toml
# A path that matches none (a README, say) adds nothing. Callers list paths
# with `git diff --name-only --no-renames`, so a rename gives both names.
#
# Exit 0 with the text on stdout; 2 for a usage error, no path on stdin, or a
# charter missing a block or holding an empty one, with nothing on stdout.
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
	*.sh | *.bash | *.zsh | *.py | *.jq | *.js | *.mjs | *.cjs | *.ts | *.rb | *.go | *.rs | *.lua) echo code ;;
	*/specs/* | specs/* | */adr/* | adr/* | */plans/* | plans/* | *-design.md) echo design ;;
	skills/*.md | */skills/*.md | commands/*.md | */commands/*.md | agents/*.md | */agents/*.md | \
		AGENTS.md | */AGENTS.md | CLAUDE.md | */CLAUDE.md | GEMINI.md | */GEMINI.md | \
		.claude/rules/* | */.claude/rules/*) echo policy ;;
	scripts/* | */scripts/* | bin/* | */bin/* | tools/* | */tools/* | \
		hooks/* | */hooks/* | tests/* | */tests/* | .github/workflows/* | \
		hooks.json | */hooks.json | .mcp.json | */.mcp.json | \
		.claude/settings*.json | */.claude/settings*.json) echo code ;;
	*/.claude-plugin/*.json | .claude-plugin/*.json | */.antigravity-plugin/*.json | .antigravity-plugin/*.json | \
		package.json | */package.json | pyproject.toml | */pyproject.toml) echo release ;;
	esac
}

found=" $added " npaths=0
add() { # add <path>: counts it and adds its type
	[ -n "$1" ] || return 0
	npaths=$((npaths + 1))
	found="$found $(classify "$1") "
}
if [ "$nul" = 1 ]; then
	while IFS= read -r -d '' p || [ -n "$p" ]; do add "$p"; done
else
	while IFS= read -r p || [ -n "$p" ]; do add "$p"; done
fi
# No path means the listing failed (a git diff that printed nothing), never a
# change with no criteria: refuse rather than print a prompt without them.
[ "$npaths" -gt 0 ] || die "no paths on stdin: list the change's paths as git diff --name-only prints them"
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
block() { # block <name>: the charter's text between <name>'s markers; fails unless they are one pair, in order, around some text
	local s="<!-- $1:start -->" e="<!-- $1:end -->" t
	[ "$(grep -cxF -- "$s" "$charter")" = 1 ] && [ "$(grep -cxF -- "$e" "$charter")" = 1 ] ||
		die "the charter needs exactly one '$s' and one '$e'"
	[ "$(grep -nxF -- "$s" "$charter" | cut -d: -f1)" -lt "$(grep -nxF -- "$e" "$charter" | cut -d: -f1)" ] ||
		die "the charter's '$1' end marker comes before its start"
	t=$(awk -v s="$s" -v e="$e" '$0 == e { f = 0 } f { print } $0 == s { f = 1 }' "$charter")
	case $t in *[![:space:]]*) ;; *) die "the charter's '$1' block is empty" ;; esac
	printf '%s\n' "$t"
}
# Build the whole text first, so a missing block prints nothing.
text=$(block reviewer-rules) || exit 2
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
