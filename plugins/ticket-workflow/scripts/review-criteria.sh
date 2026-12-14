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
# Types, in the order they print: policy, code, design, release. Every file
# is code unless a rule below says otherwise, so a language or a kind of
# file no rule names still gets the code criteria. A path takes the first
# rule that matches it, checked in this order:
#   design   prose (*.md, *.txt, *.rst, *.adoc) under specs/, adr/, rfcs/ or
#            plans/, or named *-design.*, outside a test directory
#   policy   agent instructions: AGENTS.md, CLAUDE.md, GEMINI.md, SKILL.md;
#            *.md under a skills/ directory; under .claude/, the rules,
#            agents and commands; a plugin's commands/ and agents/
#            (plugins/<name>/commands/*.md, plugins/<name>/agents/*.md)
#   code     anything under a test directory (test/, tests/, __tests__/)
#   nothing  other prose, license and changelog files, and images
#   release  a lockfile
#   code + release  a package or plugin manifest (package.json,
#            pyproject.toml, Cargo.toml, go.mod, pom.xml, Gemfile, …,
#            .claude-plugin/*.json, .antigravity-plugin/*.json)
#   code     everything else
# Callers list paths with `git diff --name-only --no-renames`, so a rename
# gives both names.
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

classify() { # classify <path>: the path's types, or nothing
	case $1 in
	*.md | *.markdown | *.txt | *.rst | *.adoc)
		case /$1 in
		*/test/* | */tests/* | */__tests__/*) ;;
		*/specs/* | */adr/* | */rfcs/* | */plans/* | *-design.*)
			echo design
			return
			;;
		esac
		;;
	esac
	case $1 in
	AGENTS.md | */AGENTS.md | CLAUDE.md | */CLAUDE.md | GEMINI.md | */GEMINI.md | SKILL.md | */SKILL.md | \
		skills/*.md | */skills/*.md | .claude/rules/* | */.claude/rules/* | \
		.claude/agents/*.md | */.claude/agents/*.md | .claude/commands/*.md | */.claude/commands/*.md | \
		plugins/*/commands/*.md | */plugins/*/commands/*.md | plugins/*/agents/*.md | */plugins/*/agents/*.md)
		echo policy ;;
	test/* | */test/* | tests/* | */tests/* | __tests__/* | */__tests__/*) echo code ;;
	*.md | *.markdown | *.txt | *.rst | *.adoc | \
		LICENSE* | */LICENSE* | COPYING* | */COPYING* | NOTICE* | */NOTICE* | CHANGELOG* | */CHANGELOG* | \
		*.png | *.jpg | *.jpeg | *.gif | *.webp | *.ico | *.svg | *.pdf) ;;
	*.lock | */package-lock.json | package-lock.json | *pnpm-lock.yaml | */go.sum | go.sum | \
		*/npm-shrinkwrap.json | npm-shrinkwrap.json) echo release ;;
	package.json | */package.json | pyproject.toml | */pyproject.toml | setup.py | */setup.py | \
		Cargo.toml | */Cargo.toml | go.mod | */go.mod | pom.xml | */pom.xml | build.gradle* | */build.gradle* | \
		Gemfile | */Gemfile | *.gemspec | *.csproj | Package.swift | */Package.swift | composer.json | */composer.json | \
		mix.exs | */mix.exs | Chart.yaml | */Chart.yaml | marketplace.json | */marketplace.json | \
		.claude-plugin/*.json | */.claude-plugin/*.json | .antigravity-plugin/*.json | */.antigravity-plugin/*.json)
		echo code release ;;
	*) echo code ;;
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
