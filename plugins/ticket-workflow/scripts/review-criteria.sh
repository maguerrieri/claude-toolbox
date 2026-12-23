#!/usr/bin/env bash
# review-criteria.sh — print the opening of a review prompt: the reviewer's
# rules from roles/reviewer.md, unchanged, then its severity block, then the
# criteria block for each kind of change the paths on stdin touch (#531).
# local-review.sh opens every CLI prompt with this output, and on T3
# profiles/t3-review.md opens every brief with it, so each host gets the same
# text from one definition.
#
#   review-criteria.sh [--type <type>]... [-z] [--types-only] < paths
#   review-criteria.sh --document [--type <type>]... [--types-only]
#
# stdin        the change's paths, one per line (with -z, NUL-separated, as
#              `git diff --name-only -z` prints them), deletions included
# --type <t>   add a type the paths didn't select (repeatable); the paths'
#              types are a floor the caller can add to but never remove from
# --types-only print only the selected types, one per line
# --document   the subject is a document, such as a plan, not a change: read
#              no paths, and select design, which --type can add to
#
# Types, in the order they print: policy, code, design, release. Every file
# is code unless a rule below says otherwise, so a language or a kind of
# file no rule names still gets the code criteria. A path takes the first
# rule that matches it, checked in this order:
#   policy   where agent instructions live: rules, agents, commands and
#            skills under .claude/; rules under .agents/, .cursor/ or
#            .windsurf/; .github/instructions/ and .github/prompts/; *.md
#            in a skills/, commands/ or agents/ tree, unless that tree sits
#            under docs/ or doc/
#   code     anything under a test directory (test/, tests/, __tests__/)
#   code + release  a package manifest (package.json, pyproject.toml,
#            requirements*.txt, Cargo.toml, go.mod, pom.xml, Gemfile, …)
#   release  a lockfile
#   policy   an instruction file by name: AGENTS.md, CLAUDE.md, GEMINI.md,
#            SKILL.md, their local and override forms,
#            copilot-instructions.md, .cursorrules, .windsurfrules
#   nothing  license, copyright and changelog files, and images, in any case
#   design   prose (*.md, *.txt, *.rst, *.adoc) under specs/, adr/, rfcs/ or
#            plans/, or named *-design.*; other prose adds nothing
#   code + release  a plugin manifest (.claude-plugin/, .antigravity-plugin/)
#   code     everything else
# File names are matched on the file's own name, so src/LICENSEValidator.ts
# is still code.
# Callers list paths with `git diff --name-only --no-renames`, so a rename
# gives both names.
#
# Exit 0 with the text on stdout; 2 for a usage error, no path on stdin (but
# with --document, which reads none), -z with --document, or a
# charter missing a block or holding an empty one, with nothing on stdout.
set -u

case $0 in */*) here=${0%/*} ;; *) here=. ;; esac
here=$(cd "$here" && pwd)
charter="$here/../skills/ticket-workflow/roles/reviewer.md"
usage="usage: review-criteria.sh [--type policy|code|design|release]... [-z] [--types-only] < paths, or --document [--type <type>]... [--types-only]"
all='policy code design release'

die() {
	echo "review-criteria.sh: $*" >&2
	exit 2
}

added='' nul=0 only=0 doc=0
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
	--document)
		doc=1
		shift
		;;
	*) die "unexpected argument '$1'; $usage" ;;
	esac
done
[ "$doc" = 0 ] || [ "$nul" = 0 ] || die "--document reads no paths, so it takes no -z; $usage"

classify() { # classify <path>: the path's types, or nothing
	local b=${1##*/} l
	l=$(printf '%s' "$b" | tr '[:upper:]' '[:lower:]')
	# Agent instructions by where they live, wherever the tree sits.
	case /$1 in
	*/docs/skills/* | */docs/*/skills/* | */doc/skills/* | */doc/*/skills/* | \
		*/docs/commands/* | */docs/*/commands/* | */doc/commands/* | */doc/*/commands/* | \
		*/docs/agents/* | */docs/*/agents/* | */doc/agents/* | */doc/*/agents/*) ;;
	*/.claude/rules/* | */.claude/agents/* | */.claude/commands/* | */.claude/skills/* | \
		*/.agents/rules/* | */.cursor/rules/* | */.windsurf/rules/* | \
		*/.github/instructions/* | */.github/prompts/* | \
		*/skills/*.md | */commands/*.md | */agents/*.md)
		echo policy
		return
		;;
	esac
	case /$1 in */test/* | */tests/* | */__tests__/*)
		echo code
		return
		;;
	esac
	case $b in
	package.json | pyproject.toml | setup.py | setup.cfg | Pipfile | requirements*.txt | constraints*.txt | \
		Cargo.toml | go.mod | go.work | pom.xml | build.gradle* | settings.gradle* | Gemfile | *.gemspec | \
		*.csproj | *.fsproj | Package.swift | composer.json | mix.exs | Chart.yaml | marketplace.json)
		echo code release
		return
		;;
	*.lock | package-lock.json | npm-shrinkwrap.json | pnpm-lock.yaml | go.sum | go.work.sum)
		echo release
		return
		;;
	CMakeLists.txt)
		echo code
		return
		;;
	AGENTS.md | AGENTS.override.md | CLAUDE.md | CLAUDE.local.md | GEMINI.md | SKILL.md | \
		copilot-instructions.md | .cursorrules | .windsurfrules)
		echo policy
		return
		;;
	esac
	case $l in
	license | license[.-]* | licence | licence[.-]* | copying | copying.* | copyright | copyright.* | \
		notice | notice.* | changelog | changelog.* | changes | changes.* | history | history.* | \
		*.png | *.jpg | *.jpeg | *.gif | *.webp | *.ico | *.svg | *.pdf) return ;;
	*.md | *.markdown | *.txt | *.rst | *.adoc)
		case /$1 in */specs/* | */adr/* | */rfcs/* | */plans/*) echo design; return ;; esac
		case $l in *-design.*) echo design ;; esac
		return
		;;
	esac
	case /$1 in
	*/.claude-plugin/*.json | */.antigravity-plugin/*.json) echo code release ;;
	*) echo code ;;
	esac
}

found=" $added " npaths=0
add() { # add <path>: counts it and adds its type
	[ -n "$1" ] || return 0
	npaths=$((npaths + 1))
	found="$found $(classify "$1") "
}
if [ "$doc" = 1 ]; then
	# A document under review (local-review.sh --document) is a proposal
	# with no paths of its own: the design criteria are its floor.
	found="$found design "
elif [ "$nul" = 1 ]; then
	while IFS= read -r -d '' p || [ -n "$p" ]; do add "$p"; done
else
	while IFS= read -r p || [ -n "$p" ]; do add "$p"; done
fi
# No path means the listing failed (a git diff that printed nothing), never a
# change with no criteria: refuse rather than print a prompt without them.
[ "$doc" = 1 ] || [ "$npaths" -gt 0 ] || die "no paths on stdin: list the change's paths as git diff --name-only prints them"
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
subject=change
[ "$doc" = 0 ] || subject=document
# Build the whole text first, so a missing block prints nothing.
text=$(block reviewer-rules) || exit 2
b=$(block review-criteria:severity) || exit 2
text="$text

## Severity

$b

## Criteria for this $subject
"
if [ -z "$selected" ]; then
	text="$text
No criteria list matches this change's files, so use the rules' default order."
else
	touches="This change touches"
	[ "$doc" = 0 ] || touches="This document gets the criteria for"
	text="$text
$touches: $(echo "$selected" | sed 's/ /, /g')."
	for t in $selected; do
		b=$(block "review-criteria:$t") || exit 2
		text="$text

$b"
	done
fi
printf '%s\n' "$text"
