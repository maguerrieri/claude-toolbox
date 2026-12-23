#!/usr/bin/env bash
# Tests for scripts/review-criteria.sh, the one way roles/reviewer.md's rules,
# severity and per-type criteria reach a review prompt (#531), on the CLI path
# (local-review.sh) and the T3 path (profiles/t3-review.md). They check:
#
# - the charter's rules block is byte for byte the one #531 started from, and
#   the output opens with it;
# - the severity block is always there, and each type's block appears exactly
#   when a path selects it or the caller adds it with --type;
# - the path rules (first match wins: program files as code, then design,
#   policy, code directories and files, release),
#   NUL-separated input, and a path that matches nothing;
# - usage errors (an unknown type, a stray argument) and a charter missing a
#   block (exit 2);
# - the size cap on severity plus all four blocks;
# - that the docs point both hosts at the script.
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
block() { # block <name> <file>: the text between <name>'s two markers
	awk -v s="<!-- $1:start -->" -v e="<!-- $1:end -->" '$0 == e { f = 0 } f { print } $0 == s { f = 1 }' "$2"
}
types() { # types [args]...: the types the script picks for the paths on stdin
	bash "$script" --types-only "$@"
}
crit() { # crit [args]...: the script's output for the paths on stdin, exit code in $tmp/rc
	bash "$script" "$@" 2>"$tmp/stderr"
	echo $? >"$tmp/rc"
}

# The rules block is the one #531 started from. Changing it is a change to
# what every reviewer may do: update this pin deliberately, in its own PR.
rules=$(block reviewer-rules "$charter")
record 049c173a1bc30a6d12ccacd66d382a270b359823c52225d8d29c3440f4d7b6fd \
	"the charter's rules block is unchanged" "$(printf '%s\n' "$rules" | sha256)"
for b in severity policy code design release; do
	record 1 "the charter has one $b block" "$(grep -c "^<!-- review-criteria:$b:start -->$" "$charter")"
done

# The output opens with the rules, unchanged, then severity, then criteria.
out=$(printf 'README.md\n' | crit)
record 0 "a plain run exits 0" "$(cat "$tmp/rc")"
record "$rules" "the output opens with the rules" "$(printf '%s\n' "$out" | head -n "$(printf '%s\n' "$rules" | wc -l)")"
record 1 "the severity block is there" "$(printf '%s\n' "$out" | grep -c '^## Severity$')"
contains() { # contains <haystack> <needle>: yes or no (a function, since 3.2 can't parse a case inside $(…))
	case $1 in *"$2"*) echo yes ;; *) echo no ;; esac
}
record yes "the severity text is the charter's" "$(contains "$out" "$(block review-criteria:severity "$charter")")"
record 1 "a path that matches nothing says so" "$(printf '%s\n' "$out" | grep -c '^No criteria list matches this change')"
record 0 "and adds no type block" "$(printf '%s\n' "$out" | grep -c '^\*\*Agent instructions\|^\*\*Code\|^\*\*Design\|^\*\*Versions')"
record "" "and no type" "$(printf 'README.md\n' | types)"

# Path rules.
pick() { printf '%s\n' "$1" | types | tr '\n' ' ' | sed 's/ $//'; }
record design "a spec is design" "$(pick docs/superpowers/specs/2026-12-13-x.md)"
record design "an ADR is design" "$(pick docs/adr/0001-x.md)"
record design "a -design.md file is design" "$(pick notes/cache-design.md)"
record design "a -design.md file under specs/ is design too" "$(pick docs/specs/2026-12-13-cache-design.md)"
record policy "a skill is policy" "$(pick plugins/ticket-workflow/skills/ticket-workflow/SKILL.md)"
record policy "a charter is policy" "$(pick plugins/ticket-workflow/skills/ticket-workflow/roles/reviewer.md)"
record policy "a command is policy" "$(pick plugins/gm/commands/play.md)"
record policy "AGENTS.md is policy" "$(pick AGENTS.md)"
record policy "a nested CLAUDE.md is policy" "$(pick pkg/CLAUDE.md)"
record policy "a Claude rule is policy" "$(pick .claude/rules/x.md)"
record code "a shell script is code" "$(pick plugins/ticket-workflow/scripts/local-review.sh)"
record code "a jq filter is code" "$(pick plugins/x/lib/wake.jq)"
record code "an extensionless CLI under bin/ is code" "$(pick plugins/pr-notifier/bin/pr-notifier)"
record code "a tool under tools/ is code" "$(pick plugins/gm/tools/datasworn-import)"
record code "a hooks.json is code" "$(pick plugins/ticket-workflow/hooks/hooks.json)"
record code "a workflow is code" "$(pick .github/workflows/ci.yml)"
record code "a test is code" "$(pick plugins/x/tests/fixture.txt)"
record "code release" "a plugin manifest is code and release" "$(pick plugins/x/.claude-plugin/plugin.json)"
record "code release" "the marketplace is code and release" "$(pick .claude-plugin/marketplace.json)"
record "" "a README is nothing" "$(pick plugins/x/README.md)"
record policy "a file in a skill tree is policy, whatever its folder" "$(pick skills/x/specs/y.md)"
for f in .claude/skills/test/SKILL.md plugins/x/skills/tests/SKILL.md .claude/agents/test/runner.md \
	.claude/skills/adr/SKILL.md .claude/commands/specs/new.md plugins/x/skills/y/docs/ref.md \
	.github/instructions/py.instructions.md .github/prompts/x.prompt.md .windsurf/rules/x.md \
	CLAUDE.local.md AGENTS.override.md; do
	record policy "$f is policy" "$(pick "$f")"
done
record "" "prose in a folder named like a design isn't design" "$(pick ui-design.kit/README.md)"
record "code release" "a requirements file under specs/ is still a manifest" "$(pick specs/requirements.txt)"
for f in LICENSE-MIT LICENCE COPYRIGHT CHANGES HISTORY.md docs/logo.PNG; do
	record "" "$f is nothing" "$(pick "$f")"
done
record design "a plan is design" "$(pick docs/superpowers/plans/x.md)"
record code "a program file under specs/ is still code" "$(pick tests/specs/run.sh)"
# Every file is code unless a rule says otherwise, in any language or kind.
for f in src/App.tsx src/Main.java src/main.cpp lib/x.kt app/page.vue migrations/001.sql infra/main.tf \
	Dockerfile Makefile api/schema.proto .gitlab-ci.yml config/app.yaml specs/api.yaml specs/Login.spec.tsx; do
	record code "$f is code" "$(pick "$f")"
done
record code "a test under test/ is code" "$(pick test/foo.c)"
record code "a fixture under __tests__/ is code" "$(pick src/__tests__/data.json)"
record code "prose under a test directory is a fixture, not design" "$(pick tests/specs/notes.md)"
record design "an RFC is design" "$(pick docs/rfcs/0001-x.md)"
record "" "docs about commands aren't agent instructions" "$(pick docs/commands/deploy.md)"
record "" "docs about agents aren't agent instructions" "$(pick docs/agents/overview.md)"
record policy "a Claude command is policy" "$(pick .claude/commands/x.md)"
record policy "a nested SKILL.md is policy" "$(pick tools/skills/y/SKILL.md)"
record "" "a license is nothing" "$(pick LICENSE)"
record "" "a changelog is nothing" "$(pick CHANGELOG.md)"
record "" "an image is nothing" "$(pick docs/logo.png)"
record "code release" "package.json is code and release" "$(pick web/package.json)"
record "code release" "requirements.txt is code and release" "$(pick requirements-dev.txt)"
record "code release" "a Pipfile is code and release" "$(pick api/Pipfile)"
record code "CMakeLists.txt is code" "$(pick CMakeLists.txt)"
record code "a program file named like a license is code" "$(pick src/LICENSEValidator.ts)"
record code "a program file named like a changelog is code" "$(pick lib/CHANGELOGParser.py)"
record "" "a license with an extension is nothing" "$(pick pkg/LICENSE.txt)"
record policy "a root command is policy" "$(pick commands/deploy.md)"
record policy "a root agent is policy" "$(pick agents/y.md)"
record policy "a mock's command is policy" "$(pick mocks/ledger/commands/x.md)"
record "" "docs about skills aren't agent instructions" "$(pick docs/skills/overview.md)"
record code "an AGENTS.md fixture under tests/ is code" "$(pick tests/fixtures/AGENTS.md)"
record policy "Copilot's instructions are policy" "$(pick .github/copilot-instructions.md)"
record policy "a Cursor rule is policy" "$(pick .cursor/rules/x.mdc)"
record policy "an Antigravity rule is policy" "$(pick .agents/rules/x.md)"
record "code release" "Cargo.toml is code and release" "$(pick Cargo.toml)"
record "code release" "a root marketplace.json is code and release" "$(pick marketplace.json)"
record release "a lockfile is release" "$(pick Cargo.lock)"
record release "package-lock.json is release" "$(pick web/package-lock.json)"
record release "go.sum is release" "$(pick go.sum)"
record code "a root hooks.json is code" "$(pick plugins/ticket-workflow/hooks.json)"
record code "Claude Code's settings are code" "$(pick .claude/settings.json)"
record code "an MCP config is code" "$(pick .mcp.json)"
record "code release" "an Antigravity manifest is code and release" "$(pick plugins/x/.antigravity-plugin/plugin.json)"
record "policy code release" "several paths give several types, in a fixed order" \
	"$(printf 'x/.claude-plugin/plugin.json\nscripts/a.sh\nAGENTS.md\nscripts/b.sh\n' | types | tr '\n' ' ' | sed 's/ $//')"
record "policy code" "-z reads NUL-separated paths" "$(printf 'AGENTS.md\0a b/c.sh\0' | types -z | tr '\n' ' ' | sed 's/ $//')"
record code "-z keeps a last path with no NUL after it" "$(printf 'scripts/a.sh' | types -z)"
record code "a last line with no newline counts" "$(printf 'scripts/a.sh' | types)"
printf '' | crit >"$tmp/empty"
record 2 "no paths at all is refused, never read as a change with no criteria" "$(cat "$tmp/rc")"
record 0 "and prints nothing" "$(wc -c <"$tmp/empty" | tr -d ' ')"
printf '' | crit --type design >/dev/null
record 2 "a --type doesn't stand in for the paths" "$(cat "$tmp/rc")"

# A document (local-review.sh --document) has no paths: design is its floor.
out=$(crit --document </dev/null)
record 0 "--document needs no paths" "$(cat "$tmp/rc")"
record "$rules" "--document's output opens with the rules" "$(printf '%s\n' "$out" | head -n "$(printf '%s\n' "$rules" | wc -l)")"
record 1 "--document has the severity block" "$(printf '%s\n' "$out" | grep -c '^## Severity$')"
record 1 "--document's heading names a document" "$(printf '%s\n' "$out" | grep -cxF '## Criteria for this document')"
record 1 "--document says which criteria it gets" "$(printf '%s\n' "$out" | grep -cxF 'This document gets the criteria for: design.')"
record 1 "--document prints the design block" "$(printf '%s\n' "$out" | grep -c '^\*\*Design documents\*\*')"
record design "--document selects design alone" "$(types --document </dev/null)"
record "policy design" "--type adds to a document's design" "$(types --document --type policy </dev/null | tr '\n' ' ' | sed 's/ $//')"
record design "--document reads no paths from stdin" "$(printf 'scripts/a.sh\n' | types --document)"
crit --document -z </dev/null >"$tmp/docz"
record 2 "--document with -z is a usage error" "$(cat "$tmp/rc")"
record 0 "and prints nothing" "$(wc -c <"$tmp/docz" | tr -d ' ')"

# --type adds a type, never removes one.
record "design" "--type adds a type to a change with none" "$(printf 'README.md\n' | types --type design)"
record "policy code" "--type adds to the floor" "$(printf 'AGENTS.md\n' | types --type code | tr '\n' ' ' | sed 's/ $//')"
record "policy" "a repeated type is listed once" "$(printf 'AGENTS.md\n' | types --type policy)"
out=$(printf 'AGENTS.md\n' | crit --type design)
record 1 "an added type's block is printed" "$(printf '%s\n' "$out" | grep -c '^\*\*Design documents\*\*')"
record 1 "the floor's block is printed" "$(printf '%s\n' "$out" | grep -c '^\*\*Agent instructions\*\*')"
record 1 "the output names the selected types" "$(printf '%s\n' "$out" | grep -cx 'This change touches: policy, design.')"
record 0 "a block not selected is left out" "$(printf '%s\n' "$out" | grep -c '^\*\*Code, configuration and tests\*\*')"

# Usage errors.
printf 'AGENTS.md\n' | crit --type nope >/dev/null
record 2 "an unknown type is a usage error" "$(cat "$tmp/rc")"
printf 'AGENTS.md\n' | crit --type 'policy;x' >/dev/null
record 2 "a type with other characters is a usage error" "$(cat "$tmp/rc")"
printf 'AGENTS.md\n' | crit extra >/dev/null
record 2 "a stray argument is a usage error" "$(cat "$tmp/rc")"
printf 'AGENTS.md\n' | crit --type >/dev/null
record 2 "--type with no value is a usage error" "$(cat "$tmp/rc")"

# A charter missing a block fails closed, never prints a partial prompt.
mkdir -p "$tmp/p/scripts" "$tmp/p/skills/ticket-workflow/roles"
cp "$script" "$tmp/p/scripts/"
grep -v 'review-criteria:code:end' "$charter" >"$tmp/p/skills/ticket-workflow/roles/reviewer.md"
printf 'a.sh\n' | bash "$tmp/p/scripts/review-criteria.sh" >"$tmp/partial" 2>/dev/null
record 2 "a charter missing a block's end marker is refused" "$?"
record 0 "and nothing is printed" "$(wc -c <"$tmp/partial" | tr -d ' ')"
awk '/review-criteria:severity:start/ { print; skip = 1; next } /review-criteria:severity:end/ { skip = 0 } !skip' "$charter" \
	>"$tmp/p/skills/ticket-workflow/roles/reviewer.md"
printf 'a.sh\n' | bash "$tmp/p/scripts/review-criteria.sh" >"$tmp/partial" 2>/dev/null
record 2 "an empty severity block is refused" "$?"
record 0 "and nothing is printed" "$(wc -c <"$tmp/partial" | tr -d ' ')"
awk '/review-criteria:code:start/ { held = $0; next } { print } /review-criteria:code:end/ { print held }' "$charter" \
	>"$tmp/p/skills/ticket-workflow/roles/reviewer.md"
printf 'a.sh\n' | bash "$tmp/p/scripts/review-criteria.sh" >/dev/null 2>&1
record 2 "a block whose end marker comes first is refused" "$?"
rm "$tmp/p/skills/ticket-workflow/roles/reviewer.md"
printf 'a.sh\n' | bash "$tmp/p/scripts/review-criteria.sh" >/dev/null 2>&1
record 2 "a missing charter is refused" "$?"

# Size: severity plus every type block stays under the cap the spec sets.
total=0
for b in severity policy code design release; do
	n=$(block "review-criteria:$b" "$charter" | wc -c | tr -d ' ')
	total=$((total + n))
done
record yes "severity and all four blocks fit in 3500 bytes (now $total)" "$([ "$total" -le 3500 ] && echo yes || echo no)"

# The criteria have no review bot's trigger phrase, as the rules don't.
record "" "no review bot's trigger phrase in the criteria or the script" \
	"$(grep -niE '@(codex|copilot|claude|coderabbitai|gemini)\b' "$script" "$charter")"

# Both hosts are pointed at the script.
record yes "t3-review.md opens each brief with the script's output" \
	"$(grep -q 'scripts/review-criteria.sh' "$skill/profiles/t3-review.md" && echo yes || echo no)"
record yes "local-review.sh builds its prompt with the script" \
	"$(grep -q 'review-criteria.sh' "$plugin/scripts/local-review.sh" && echo yes || echo no)"
record yes "both hosts list the range's paths the same way (-z, renames split)" \
	"$(grep -q 'diff --name-only -z --no-renames' "$plugin/scripts/local-review.sh" &&
		grep -q 'diff --name-only -z --no-renames' "$skill/profiles/t3-review.md" && echo yes || echo no)"
record yes "the T3 command fails when git does (pipefail)" \
	"$(grep -q 'set -o pipefail; git -C' "$skill/profiles/t3-review.md" && echo yes || echo no)"
record yes "the default profile defines the caller's severity handling" \
	"$(grep -q 'not changing — nit' "$skill/profiles/default.md" && echo yes || echo no)"

finish
