#!/usr/bin/env bash
# Tests for scripts/review-criteria.sh, the one way roles/reviewer.md's rules
# and criteria reach a review prompt (#531), on the CLI path
# (local-review.sh) and the T3 path (profiles/t3-review.md). They check:
#
# - the charter's rules block is byte for byte the one #531 started from;
# - the output is the rules, then the criteria block, with every checklist;
# - an argument, or a charter with a missing or malformed block, is refused
#   with nothing printed;
# - the criteria block's size cap;
# - that the T3 adapter opens its briefs with the script.
#
#   bash plugins/ticket-workflow/tests/test-review-criteria.sh
# Under macOS's /bin/bash 3.2, as the script must run:
#   PATH=/bin:/usr/bin /bin/bash plugins/ticket-workflow/tests/test-review-criteria.sh
set -u

here=$(cd "$(dirname "$0")" && pwd)
plugin=$(cd "$here/.." && pwd)
. "$here/lib.sh"
script="$plugin/scripts/review-criteria.sh"
skill="$plugin/skills/ticket-workflow"
charter="$skill/roles/reviewer.md"
tmp=$(mktemp -d) || exit 1
trap 'rm -rf "$tmp"' EXIT

sha256() { # sha256: the hex digest of stdin
	if command -v sha256sum >/dev/null 2>&1; then sha256sum | cut -d' ' -f1; else shasum -a 256 | cut -d' ' -f1; fi
}
block() { # block <name>: the charter's text between <name>'s two markers
	awk -v s="<!-- $1:start -->" -v e="<!-- $1:end -->" '$0 == e { f = 0 } f { print } $0 == s { f = 1 }' "$charter"
}

# The rules block is the one #531 started from. Changing it is a change to
# what every reviewer may do: update this pin deliberately, in its own PR.
rules=$(block reviewer-rules)
criteria=$(block review-criteria)
record 049c173a1bc30a6d12ccacd66d382a270b359823c52225d8d29c3440f4d7b6fd \
	"the charter's rules block is unchanged" "$(printf '%s\n' "$rules" | sha256)"

out=$(bash "$script")
record 0 "a run exits 0" "$?"
record "$rules

$criteria" "the output is the rules, then the criteria" "$out"
for h in '### Severity' '### Checklists' '**Agent instructions**' '**Code, configuration and tests**' \
	'**Design documents**' '**Versions, manifests and dependencies**'; do
	record 1 "the criteria have $h" "$(printf '%s\n' "$criteria" | grep -cF -- "$h")"
done
record "$out" "a relative call works with CDPATH set" "$(cd "$plugin" && CDPATH=. bash scripts/review-criteria.sh)"

# Refusals print nothing on stdout.
refused() { # refused <what> <script> [args]...
	local what=$1
	shift
	bash "$@" >"$tmp/out" 2>/dev/null
	record 2 "$what is refused" "$?"
	record 0 "$what: nothing is printed" "$(wc -c <"$tmp/out" | tr -d ' ')"
}
refused "an argument" "$script" --type
mkdir -p "$tmp/p/scripts" "$tmp/p/skills/ticket-workflow/roles"
cp "$script" "$tmp/p/scripts/"
copy="$tmp/p/scripts/review-criteria.sh"
bad="$tmp/p/skills/ticket-workflow/roles/reviewer.md"
refused "a missing charter" "$copy"
grep -v 'review-criteria:end' "$charter" >"$bad"
refused "a block with no end marker" "$copy"
awk '/review-criteria:start/ { print; skip = 1; next } /review-criteria:end/ { skip = 0 } !skip' "$charter" >"$bad"
refused "an empty block" "$copy"
awk '/review-criteria:start/ { held = $0; next } { print } /review-criteria:end/ { print held }' "$charter" >"$bad"
refused "a block whose end marker comes first" "$copy"
awk '/reviewer-rules:end/ { held = $0; next } { print } /review-criteria:start/ { print held }' "$charter" >"$bad"
refused "a block that overlaps another" "$copy"

# Every prompt carries the whole block, so it stays under the spec's cap.
total=$(printf '%s\n' "$criteria" | wc -c | tr -d ' ')
record yes "the criteria block fits in 4000 bytes (now $total)" "$([ "$total" -le 4000 ] && echo yes || echo no)"

record "" "no review bot's trigger phrase in the criteria or the script" \
	"$(grep -niE '@(codex|copilot|claude|coderabbitai|gemini)\b' "$script" "$charter")"
record 1 "the T3 adapter opens each brief with the script's output" \
	"$(grep -cF 'output of `bash "<resolved plugin root>/scripts/review-criteria.sh"`' "$skill/profiles/t3-review.md")"

finish
