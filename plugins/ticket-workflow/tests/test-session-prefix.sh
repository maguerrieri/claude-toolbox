#!/usr/bin/env bash
# Tests for scripts/session-prefix.sh, which picks a spawned session's name
# prefix (the issue's project or the repo, SPAWN Step 3), and for the jq
# filters the docs use to find a stopped session by its issue ID whatever its
# prefix. Runs the docs' own snippets where it can. Needs jq.
#
#   bash plugins/ticket-workflow/tests/test-session-prefix.sh
set -u

here=$(cd "$(dirname "$0")" && pwd)
plugin=$(cd "$here/.." && pwd)
skill="$plugin/skills/ticket-workflow"
script="$plugin/scripts/session-prefix.sh"
tmp=$(mktemp -d)
trap 'chmod -R u+rwx "$tmp" 2>/dev/null; rm -rf "$tmp"' EXIT
. "$here/lib.sh"

# A monorepo: projects under services/, tools/ (which also holds a scripts/
# dir) and apps/,
# one name in two parents, an infra/ dir with one project and one
# non-project, plus a file and a hidden dir that aren't.
root="$tmp/monorepo"
mkdir -p "$root"/services/{pet-store,weather,recipe-box,.cache,web,web-,api.} \
	"$root"/tools/{photo-editor,recipe-box,scripts} "$root"/apps/admin-web \
	"$root"/infra/{auth-shared,modules}
touch "$root/services/README.md"
mkdir -p "$root/libs/shared" && ln -s ../libs/shared "$root/services/shared"
ln -s services "$root/svc"
projects='services/* tools/* apps/* infra/auth-shared'

prefix() { # prefix <title> [script args...]: the prefix the script prints for the repo
	local title=$1
	shift
	printf '%s\n' "$title" | bash "$script" monorepo "$@" 2>"$tmp/err"
}
local_prefix() { prefix "$1" --root "$root" --projects "$projects"; }

record 'pet-store' 'a project scope' "$(local_prefix 'pet-store: Fix the cart page')"
record 'monorepo' 'an area scope stays the repo' "$(local_prefix 'auth apps: Bump the SDK')"
record 'monorepo' 'ci is not a project' "$(local_prefix 'ci: Cache uv')"
record 'monorepo' 'a parent dir is not a project' "$(local_prefix 'infra: Tidy modules')"
record 'monorepo' 'nor a parent of projects' "$(local_prefix 'tools: Add one')"
record 'photo-editor' 'a project under a second parent' "$(local_prefix 'photo-editor: Retry')"
record 'recipe-box' 'one name under two parents' "$(local_prefix 'recipe-box: Count rolls')"
record 'auth-shared' 'a plain-dir entry' "$(local_prefix 'auth-shared: Rotate keys')"
record 'monorepo' 'a sibling the plain entry leaves out' "$(local_prefix 'modules: Split')"
record 'photo-editor' 'a scope that starts with a project (owner, 2026-11-09)' "$(local_prefix 'photo-editor scripts: Lint')"
record 'recipe-box' 'a project and an area word' "$(local_prefix 'recipe-box API: Retry')"
record 'monorepo' 'node services stays the repo' "$(local_prefix 'node services: Bump Node')"
record 'monorepo' 'Cloud Run services stays the repo' "$(local_prefix 'Cloud Run services: Pin regions')"
record 'monorepo' 'two projects joined by and are cross-cutting' "$(local_prefix 'weather and pet-store: Share the footer')"
record 'yes' 'and the note names both' "$(grep -q 'names several projects (pet-store,weather)' "$tmp/err" && echo yes)"
record 'monorepo' 'two projects joined by a comma' "$(local_prefix 'pet-store, weather: Share')"
record 'monorepo' 'a comma and an and, spaced' "$(local_prefix 'pet-store, and weather: Share')"
record 'monorepo' 'an and right after a comma (Copilot review 5832668172)' "$(local_prefix 'pet-store,and weather: Share')"
record 'monorepo' 'an and right after a slash' "$(local_prefix 'pet-store/and weather: Share')"
record 'weather' 'an and at the scope start is no project' "$(local_prefix 'and weather: Fix')"
record 'monorepo' 'two projects joined by a slash' "$(local_prefix 'pet-store/weather: Share')"
record 'monorepo' 'two projects joined by a plus' "$(local_prefix 'pet-store + admin-web: Share')"
record 'weather' 'a project and an area joined by and' "$(local_prefix 'weather and ci: Cache')"
record 'pet-store' 'and inside a word does not split it' "$(local_prefix 'pet-store android: Fix')"
record 'pet-store' 'the same project twice is one' "$(local_prefix 'pet-store and pet-store tests: Fix')"
record 'monorepo' 'a project word after the first does not count' "$(local_prefix 'ci for pet-store: Fix')"
record 'monorepo' 'case must match in a longer scope too' "$(local_prefix 'Pet-Store scripts: Fix')"
record 'monorepo' 'a last part that is no plain name still falls back' "$(local_prefix 'build(deps): bump dependencies')"
record '0' 'and exits 0' "$(printf 'build(deps): bump\n' | bash "$script" monorepo --root "$root" --projects "$projects" >/dev/null 2>&1; echo $?)"
record 'pet-store' 'a project part before a rejected one' "$(local_prefix 'pet-store, (misc): Fix')"
record 'monorepo' 'case must match' "$(local_prefix 'Pet-Store: Fix')"
record 'weather' 'surrounding whitespace is trimmed' "$(local_prefix '  weather : Fix')"
record 'monorepo' 'no colon, no scope' "$(local_prefix 'pet-store fix the page')"
record 'monorepo' 'only the first line is the title' "$(local_prefix $'ci fix\npet-store: later line')"
record 'pet-store' 'a title with no trailing newline' \
	"$(printf 'pet-store: Fix' | bash "$script" monorepo --root "$root" --projects "$projects")"
record 'monorepo' 'a file is not a project' "$(local_prefix 'README.md: Reword')"
record 'monorepo' 'a hidden dir is not a project' "$(local_prefix '.cache: Clear')"
record 'monorepo' 'a symlinked dir is not a project' "$(local_prefix 'shared: Fix')"
record 'monorepo' 'nor a symlink named by a plain entry' "$(prefix 'shared: Fix' --root "$root" --projects 'services/shared')"
record 'monorepo' 'nor a dir under a symlinked parent' "$(prefix 'pet-store: Fix' --root "$root" --projects 'svc/*')"
record 'monorepo' 'nor one a plain entry reaches through a symlink' "$(prefix 'pet-store: Fix' --root "$root" --projects 'svc/pet-store')"
record 'monorepo' 'a plain entry must match the dir case and all' "$(prefix 'Pet-Store: Fix' --root "$root" --projects 'services/Pet-Store')"
record 'pet-store' 'a plain entry for a real dir' "$(prefix 'pet-store: Fix' --root "$root" --projects 'services/pet-store')"
record 'services' 'a plain top-level entry' "$(prefix 'services: Fix' --root "$root" --projects 'services')"
record 'auth-shared' 'trailing slashes are fine' "$(prefix 'auth-shared: Fix' --root "$root" --projects 'services/*/ infra/auth-shared/')"
record 'pet-store' 'on a star entry too' "$(prefix 'pet-store: Fix' --root "$root" --projects 'services/*/')"
record 'pet-store' 'a path scope names its project part' "$(local_prefix 'services/pet-store: Fix')"
record 'pet-store' 'quotes around a project are dropped' "$(local_prefix '`pet-store`: Fix')"
record 'web-' 'a trailing - is part of the name, not web (Copilot review 6046140844)' "$(local_prefix 'web-: Fix the build')"
record 'web' 'and web is still web' "$(local_prefix 'web: Fix')"
record 'api.' 'a trailing . is part of the name too' "$(local_prefix 'api.: Bump')"
record 'web-' 'quotes around such a name are still dropped' "$(local_prefix '`web-`: Fix')"
record 'monorepo' 'a trailing - on a name that lacks one matches nothing' "$(local_prefix 'weather-: Fix')"
record 'monorepo' 'a failed read with another entry still falls back' "$(prefix 'pet-store: Fix' --root "$root" --projects 'nope/* services/*')"
# A parent that exists but can't be listed is a read failure too, not an empty
# directory. Root reads it anyway, so the case only means something as a user.
if [ "$(id -u)" -ne 0 ]; then
	mkdir -p "$root/locked/weather" && chmod 000 "$root/locked"
	record 'monorepo' 'an unreadable parent falls back' \
		"$(prefix 'pet-store and weather: Share' --root "$root" --projects 'services/pet-store locked/*')"
	record 'yes' 'and is noted as a read failure' "$(grep -q "can't read 'locked'" "$tmp/err" && echo yes)"
	chmod 755 "$root/locked"
fi
record 'pet-store' 'shell characters later in the title are data' "$(local_prefix 'pet-store: Fix $HOME and `ls` and "quotes"')"
record 'monorepo' 'no --projects, the repo' "$(prefix 'pet-store: Fix' --root "$root")"
record 'monorepo' 'an empty --projects, the repo' "$(prefix 'pet-store: Fix' --root "$root" --projects '  ')"
record 'services' 'a bare * takes top-level dirs' "$(prefix 'services: Fix' --root "$root" --projects '*')"
record 'pet-store' 'a malformed entry is skipped' "$(prefix 'pet-store: Fix' --root "$root" --projects '../* services/*')"
record 'yes' 'and noted' "$(grep -q "skipping malformed entry '../\*'" "$tmp/err" && echo yes)"
record 'monorepo' 'a missing parent falls back' "$(prefix 'pet-store: Fix' --root "$root" --projects 'nope/*')"
record 'yes' 'and is noted' "$(grep -q "can't read 'nope'" "$tmp/err" && echo yes)"
record 'monorepo' 'a missing plain dir falls back' "$(prefix 'gone: Fix' --root "$root" --projects 'infra/gone')"
record 'yes' 'and is noted' "$(grep -q "no directory 'infra/gone'" "$tmp/err" && echo yes)"
record 'pet-store' '--root defaults to the current directory' \
	"$(cd "$root" && printf 'pet-store: Fix\n' | bash "$script" monorepo --projects "$projects")"

status() { # status <script args...>: the exit status, reading an empty title
	bash "$script" "$@" </dev/null >/dev/null 2>&1
	echo $?
}
record '2' 'no repo is a usage error' "$(status)"
record '2' 'an unknown option is a usage error' "$(status monorepo --bogus)"
record '2' 'a malformed --repo is a usage error' "$(status monorepo --repo 'o/r; rm -rf ~')"

# --repo reads the GitHub contents API. The stub serves the same tree:
# repos/o/r/contents/<dir> prints the directory's entries, a 404 otherwise.
cat >"$tmp/gh" <<'STUB_EOF'
#!/usr/bin/env bash
printf '%s\n' "$*" >>"$STUB_ARGS"
[ "$1" = api ] || exit 1
rel=${2#repos/o/r/contents}
rel=${rel#/}
dir="$STUB_ROOT/$rel"
[ -d "$dir" ] || { echo 'gh: Not Found (HTTP 404)' >&2; exit 1; }
# The API describes a symlink rather than listing what it points to.
if [ -n "$rel" ] && [ -L "$dir" ]; then
	jq -rn --arg n "${rel##*/}" '{name: $n, type: "symlink"}' | jq -r "$4"
	exit
fi
[ -n "${STUB_FAIL:-}" ] && { echo 'gh: HTTP 403' >&2; exit 1; }
for e in "$dir"/* "$dir"/.[!.]*; do
	[ -e "$e" ] || continue
	if [ -L "$e" ]; then t=symlink; elif [ -d "$e" ]; then t=dir; else t=file; fi
	jq -cn --arg n "${e##*/}" --arg t "$t" '{name: $n, type: $t}'
done | jq -cs . >"$STUB_OUT"
jq -r "$4" "$STUB_OUT"
STUB_EOF
chmod +x "$tmp/gh"
export SESSION_PREFIX_GH="$tmp/gh" STUB_ARGS="$tmp/args" STUB_ROOT="$root" STUB_OUT="$tmp/out"
remote_prefix() { : >"$tmp/args"; prefix "$1" --repo o/r --projects "$projects"; }

record 'pet-store' '--repo: a project scope' "$(remote_prefix 'pet-store: Fix')"
record 'api repos/o/r/contents/services' '--repo: reads the parent dir' "$(head -1 "$tmp/args" | cut -d' ' -f1-2)"
record 'monorepo' '--repo: an area scope' "$(remote_prefix 'auth apps: Bump')"
record 'auth-shared' '--repo: a plain-dir entry' "$(remote_prefix 'auth-shared: Rotate')"
record 'monorepo' '--repo: a file is not a project' "$(remote_prefix 'README.md: Reword')"
record 'monorepo' '--repo: a hidden dir is not a project' "$(remote_prefix '.cache: Clear')"
record 'monorepo' '--repo: a symlinked dir is not a project' "$(remote_prefix 'shared: Fix')"
remote_with() { printf '%s\n' "$1" | bash "$script" monorepo --repo o/r --projects "$2" 2>"$tmp/err"; }
record 'monorepo' '--repo: nor a symlink named by a plain entry' "$(remote_with 'shared: Fix' 'services/shared')"
record 'monorepo' '--repo: nor a dir under a symlinked parent' "$(remote_with 'pet-store: Fix' 'svc/*')"
record 'monorepo' '--repo: a plain entry must match the dir case and all' "$(remote_with 'Pet-Store: Fix' 'services/Pet-Store')"
record 'pet-store' '--repo: a plain entry for a real dir' "$(remote_with 'pet-store: Fix' 'services/pet-store')"
record 'monorepo' '--repo: a plain entry on a failed read' "$(STUB_FAIL=1 remote_with 'auth-shared: Fix' 'infra/auth-shared')"
record 'yes' "--repo: is noted as a read failure, not a missing dir" "$(grep -q "can't read 'infra'" "$tmp/err" && echo yes)"
record 'services' '--repo: a bare * reads the root' "$(printf 'services: Fix\n' | bash "$script" monorepo --repo o/r --projects '*' 2>/dev/null)"
record 'monorepo' '--repo: a failed read falls back' "$(STUB_FAIL=1 remote_prefix 'pet-store: Fix')"
record 'yes' '--repo: and is noted' "$(grep -q "can't read 'services'" "$tmp/err" && echo yes)"
record '0' '--repo: a failed read still exits 0' \
	"$(printf 'pet-store: Fix\n' | STUB_FAIL=1 bash "$script" monorepo --repo o/r --projects "$projects" >/dev/null 2>&1; echo $?)"
: >"$tmp/args"
remote_prefix 'ci: Cache' >/dev/null
record '3' '--repo: one read per star entry, none for a plain entry that cannot match' "$(wc -l <"$tmp/args" | tr -d ' ')"

# The docs' own call, from phases/spawn.md Step 3, verbatim but for its
# placeholders: the block sits in column one, so a copy closes its heredoc.
doc_call=$(extract_block "$skill/phases/spawn.md" 'session-prefix.sh" "<repo>"')
run_doc_call() { # run_doc_call <title>: what the docs' snippet prints
	local filled
	filled=$(printf '%s\n' "$doc_call" | sed -e 's|"<repo>"|"monorepo"|' -e "s|<checkout>|$root|" \
		-e "s|<Session projects value>|$projects|" -e "s|^<issue title>\$|$1|")
	CLAUDE_TICKET_WORKFLOW_ROOT=$plugin bash -c "$filled" 2>/dev/null
}
record 'pet-store' 'the docs call: a project' "$(run_doc_call 'pet-store: Fix the cart page')"
record 'monorepo' 'the docs call: an area' "$(run_doc_call 'auth apps: Bump the SDK')"

# The resume lookups. A stub claude prints a listing of sessions launched from
# one dir, under old (repo) and new (project) prefixes, plus near misses. Its
# rows have the shape test-agents-listing.sh documents for `claude agents
# --json --all`: a `pid` and a `status` only while the process lives, a
# `state` (or none), and an epoch-milliseconds `startedAt`. Built with jq so a
# missing field is really missing.
row() { # row <sessionId> <name|-> <state|-> <status|-> <pid|-> <startedAt minute> [cwd]
	jq -nc --arg id "$1" --arg n "$2" --arg st "$3" --arg su "$4" --arg p "$5" --argjson m "$6" \
		--arg c "${7:-/home/me/monorepo}" '
		{id: "a1b2c3d4", cwd: $c, kind: "background", sessionId: $id,
		 startedAt: (1790380000000 + $m * 60000)}
		+ (if $n == "-" then {} else {name: $n} end)
		+ (if $st == "-" then {} else {state: $st} end)
		+ (if $su == "-" then {} else {status: $su} end)
		+ (if $p == "-" then {} else {pid: ($p | tonumber)} end)'
}
{
	row b 'pet-store #42: new name' done idle 4101 2
	row a 'monorepo #42: old name' stopped - - 1
	row c 'monorepo 42: bare spelling' working - - 3
	row d 'monorepo #420: longer id' stopped - - 0
	row e 'monorepo #142: longer id' stopped - - 0
	row f 'monorepo #4: shorter id' stopped - - 0
	row g 'monorepo #42: another clone' stopped - - 0 /home/me/other/monorepo
	row h 'monorepo #50: follow-up to #42: thing' stopped - - 0
	row i 'no colon #42' stopped - - 0
	row n 'monorepo PR #42: address review' stopped - - 0
	row o '#42: no prefix' stopped - - 0
	row p 'my repo #42: spaced basename' failed - - 4
	row q 'my repo #238: epic — spaced basename' stopped - - 6
	row j - stopped - - 0
	row l 'pet-store #238: epic — checkout v2' blocked waiting 4102 5
	row k 'monorepo #238: epic — checkout' - - - 4
	row m 'monorepo #238: not the coordinator' stopped - - 0
} | jq -s . >"$tmp/listing.json"
mkdir "$tmp/bin"
cat >"$tmp/bin/claude" <<'STUB_EOF'
#!/usr/bin/env bash
[ "$*" = "agents --json --all" ] || { echo "unexpected claude call: $*" >&2; exit 1; }
cat "$LISTING"
STUB_EOF
chmod +x "$tmp/bin/claude"
lookup() { # lookup <shell> <file> <text> <repo>: each match the docs' block containing <text> keeps, as <sessionId>=<class>, oldest first
	local block
	block=$(extract_block "$2" "$3" | sed "s|\"<repo>\"|\"$4\"|")
	PATH="$tmp/bin:$PATH" TMPDIR="$tmp" LISTING="$tmp/listing.json" launch_dir=/home/me/monorepo \
		"$1" -c "$block" | jq -r 'map("\(.sessionId)=\(.class)") | join(",")'
}
spawn_block="--argjson ids '[\"#42\", \"42\"]'"
# Run the snippets under zsh too when it's installed, since the Bash tool runs
# zsh.
shells=(bash)
command -v zsh >/dev/null 2>&1 && shells+=(zsh)
for sh in "${shells[@]}"; do
	record 'a=resumable,b=running,c=resumable' "$sh: SPAWN: an issue under either prefix and either spelling, each classed" \
		"$(lookup "$sh" "$skill/phases/spawn.md" "$spawn_block" monorepo)"
	record 'a=resumable,b=running,c=resumable,p=unplaced' "$sh: SPAWN: an old name from a repo whose basename has a space" \
		"$(lookup "$sh" "$skill/phases/spawn.md" "$spawn_block" 'my repo')"
	record 'k=unplaced,l=running' "$sh: EPIC: a coordinator under either prefix, each classed" \
		"$(lookup "$sh" "$skill/phases/epic.md" 'startswith("epic — ")' monorepo)"
	record 'k=unplaced,l=running,q=resumable' "$sh: EPIC: and under a basename with a space" \
		"$(lookup "$sh" "$skill/phases/epic.md" 'startswith("epic — ")' 'my repo')"
done

# Every copy of the ID filter in the docs is the same filter.
filters=$(grep -rhoE 'def issue_id: [^;]*;' "$plugin/skills" | sort -u | wc -l | tr -d ' ')
record '1' 'one issue_id filter across the docs' "$filters"

finish
