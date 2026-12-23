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
# Types, in the order they print: policy, code, design, release. A path takes
# the first rule that matches it:
#   code + release  a package or plugin manifest; release alone, a lockfile
#   policy   an agent instruction file by name (AGENTS.md, SKILL.md, …), or
#            prose (Markdown and the like, not .txt) under a harness's folder
#            (.claude/, .cursor/, …) or a skills/, commands/ or agents/
#            folder, outside a top-level docs/
#   design   other prose under a spec, adr, rfc, plan or design folder,
#            or named design.* or *-design.*; the rest of prose adds nothing
#   nothing  an image or a PDF
#   code     everything else, so a kind of file no rule names still gets
#            criteria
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
		case $2 in policy | code | design | release) ;; *) die "unknown type '$2'; $usage" ;; esac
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
	local p l
	# LC_ALL=C: a name may hold bytes that are no text in the caller's locale.
	# The x keeps a trailing newline, which $(…) drops.
	p=$(printf '/%sx' "$1" | LC_ALL=C tr '[:upper:]' '[:lower:]') || return 1
	p=${p%x}
	l=${p##*/}
	case $l in
	package.json | pyproject.toml | setup.py | setup.cfg | pipfile | *requirements*.txt | *constraints*.txt | \
		cargo.toml | go.mod | go.work | pom.xml | build.gradle* | settings.gradle* | gemfile | *.gemspec | \
		*.csproj | *.fsproj | package.swift | composer.json | mix.exs | chart.yaml)
		echo code release
		;;
	*.lock | package-lock.json | npm-shrinkwrap.json | pnpm-lock.yaml | go.sum | go.work.sum) echo release ;;
	agents.md | agents.override.md | claude.md | claude.local.md | gemini.md | skill.md | \
		copilot-instructions.md | .cursorrules | .windsurfrules)
		echo policy
		;;
	*.md | *.mdc | *.markdown | *.rst | *.adoc)
		case $p in
		*/.claude/* | */.agents/* | */.cursor/* | */.windsurf/* | */.gemini/* | */.codex/* | \
			*/.github/instructions/* | */.github/prompts/*) echo policy && return ;;
		/docs/* | /doc/*) ;;
		*/skills/* | */commands/* | */agents/*) echo policy && return ;;
		esac
		case $p in
		*/spec/* | */specs/* | */adr/* | */adrs/* | */rfc/* | */rfcs/* | */plan/* | */plans/* | */design/* | */designs/*)
			echo design
			;;
		*) case $l in design.* | *-design.*) echo design ;; esac ;;
		esac
		;;
	*.png | *.jpg | *.jpeg | *.gif | *.webp | *.ico | *.pdf) ;;
	*)
		case $p in
		*/.claude-plugin/*.json | */.antigravity-plugin/*.json | */requirements/*.txt | */constraints/*.txt) echo code release ;;
		*) echo code ;;
		esac
		;;
	esac
}

found=" $added " npaths=0
add() { # add <path>: counts it and adds its type
	[ -n "$1" ] || return 0
	npaths=$((npaths + 1))
	t=$(classify "$1") || die "can't classify a path"
	found="$found $t "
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
	t=$(awk -v s="$s" -v e="$e" '$0 == e { f = 0 } f { print } $0 == s { f = 1 }' "$charter") || die "can't read the charter's '$1' block"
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
$touches: ${selected// /, }."
	for t in $selected; do
		b=$(block "review-criteria:$t") || exit 2
		text="$text

$b"
	done
fi
printf '%s\n' "$text"
