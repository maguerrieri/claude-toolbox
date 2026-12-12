#!/usr/bin/env bash
# Tests for the ledger plugin's command hooks: ledger-guard.sh (a subagent's
# ledger writes are denied, its reads and everything else pass) and
# ledger-session-start.sh (the plugin-root export and the GC). Needs jq.
#
#   bash plugins/ledger/tests/test-ledger-hooks.sh
set -u

here=$(cd "$(dirname "$0")" && pwd)
plugin=$(cd "$here/.." && pwd)
guard="$plugin/hooks/ledger-guard.sh"
start="$plugin/hooks/ledger-session-start.sh"
tmp=$(cd "$(mktemp -d)" && pwd -P)
trap 'rm -rf "$tmp"' EXIT
dir="$tmp/ledger"
. "$here/lib.sh"

# --- ledger-guard.sh ---------------------------------------------------------

# The guard's decision on <payload>: deny, or allow when it prints nothing.
decide_raw() { # decide_raw <payload>
	local out
	out=$(printf '%s' "$1" | env -i PATH="$PATH" HOME="$tmp/home" CLAUDE_SESSION_LEDGER_DIR="$dir" "$BASH" "$guard")
	if [ -z "$out" ]; then
		printf allow
	else
		printf '%s' "$out" | jq -r '.hookSpecificOutput.permissionDecision'
	fi
}
# A Bash call, by a subagent unless <agent> is empty.
bash_call() { # bash_call <agent> <command>
	decide_raw "$(jq -n --arg a "$1" --arg c "$2" \
		'{session_id: "s1", tool_name: "Bash", tool_input: {command: $c}} + (if $a == "" then {} else {agent_id: $a} end)')"
}
edit_call() { # edit_call <tool> <path>
	decide_raw "$(jq -n --arg t "$1" --arg p "$2" '{session_id: "s1", agent_id: "a1", tool_name: $t, tool_input: {file_path: $p}}')"
}

S='"${CLAUDE_LEDGER_ROOT:?}/scripts/ledger.sh"'
add_need=$(printf '%s\n' "bash $S add-need --ref '#212' <<'LEDGER_EOF'" 'PR #212 needs the owner' 'LEDGER_EOF')

record allow "main thread add-need" "$(bash_call '' "$add_need")"
record allow "empty agent_id is the main thread" "$(bash_call '' "bash $S resolve n1")"
record deny "subagent add-need as the docs show it" "$(bash_call a1 "$add_need")"
record deny "subagent add-decision" "$(bash_call a1 "bash $S add-decision <<'LEDGER_EOF'
x
LEDGER_EOF")"
record deny "subagent resolve" "$(bash_call a1 "bash $S resolve n1")"
record deny "subagent resolve of another session" "$(bash_call a1 "bash $S resolve n1 --session ab12")"
record deny "subagent through a variable" "$(bash_call a1 "L=$S; bash \"\$L\" add-need <<<x")"
record deny "subagent run directly" "$(bash_call a1 'plugins/ledger/scripts/ledger.sh add-decision </dev/null')"
record deny "subagent quoted subcommand" "$(bash_call a1 "bash $S 'add-need' <<<x")"
record deny "subagent subcommand from a variable" "$(bash_call a1 "bash $S \$CMD")"
record allow "subagent list" "$(bash_call a1 "bash $S list")"
record allow "subagent list --all" "$(bash_call a1 "bash $S list --all")"
record allow "subagent list after a redirect" "$(bash_call a1 "bash $S 2>/dev/null list")"
record allow "subagent no subcommand" "$(bash_call a1 "bash $S")"
record allow "subagent commit message naming a write" \
	"$(bash_call a1 'git commit -m "run bash scripts/ledger.sh add-need to record it"')"
record allow "subagent commit through a heredoc" \
	"$(bash_call a1 "$(printf '%s\n' "git commit -F - <<'EOF'" 'bash scripts/ledger.sh add-need' 'EOF')")"
record allow "subagent git add of the script" "$(bash_call a1 'git add plugins/ledger/scripts/ledger.sh tests/x.sh')"
record allow "subagent grep of the script" "$(bash_call a1 'grep -n add-need plugins/ledger/scripts/ledger.sh')"
record allow "subagent unrelated command" "$(bash_call a1 'ls -la')"

t3="$tmp/home/.t3-session-ledger"
record deny "subagent Write before T3 directory exists" "$(edit_call Write "$t3/key.jsonl")"
mkdir -p "$t3"
ln -s "$t3" "$tmp/t3-link"
record deny "subagent Edit through T3 directory alias" "$(edit_call Edit "$tmp/t3-link/key.jsonl")"
record deny "subagent MultiEdit on T3 lock" "$(edit_call MultiEdit "$t3/.lock")"
record deny "subagent T3 dispatch" "$(bash_call a1 "bash $S t3 facts list")"
record allow "subagent Write beside T3 directory" "$(edit_call Write "$t3-notes.md")"
reason=$(printf '%s' '{"agent_id":"a1","tool_name":"Write","tool_input":{"file_path":"'"$t3"'/key.jsonl"}}' |
	env -i PATH="$PATH" HOME="$tmp/home" "$BASH" "$guard" | jq -r '.hookSpecificOutput.permissionDecisionReason')
case "$reason" in
*standalone*Claude*list*T3*) guidance=yes ;;
*) guidance=no ;;
esac
record yes "denial distinguishes standalone list from T3" "$guidance"

mkdir -p "$dir"
record deny "subagent Write in the ledger directory" "$(edit_call Write "$dir/s1.jsonl")"
mkdir "$dir/sub"
record deny "subagent Edit through a .. segment" "$(edit_call Edit "$dir/sub/../s1.jsonl")"
rmdir "$dir/sub"
ln -s "$dir" "$tmp/link"
record deny "subagent Write through a symlink to the directory" "$(edit_call Write "$tmp/link/s1.jsonl")"
rm "$tmp/link"
record deny "subagent Write with a doubled slash" "$(edit_call Write "$dir//s1.jsonl")"
record allow "subagent Write beside the ledger directory" "$(edit_call Write "$dir-notes.md")"
record allow "subagent Write elsewhere" "$(edit_call Write "$tmp/notes.md")"
rm -rf "$dir"
record deny "subagent Write to a ledger directory not made yet" "$(edit_call Write "$dir/s1.jsonl")"
record allow "an unparseable payload" "$(decide_raw '{"agent_id": "a1", "tool_name": "Bash", "tool_input": {')"

# --- ledger-session-start.sh -------------------------------------------------

home="$tmp/home"
ledgers="$home/.claude/session-ledger"
mkdir -p "$ledgers"
: >"$ledgers/old.jsonl"
: >"$ledgers/mine.jsonl"
: >"$ledgers/fresh.jsonl"
: >"$ledgers/.old.jsonl.Ab12Cd"
: >"$ledgers/keep.txt"
# The directory's lock file, however old, is never reaped.
: >"$ledgers/.lock"
# A ledger is kept for 90 days, open needs or not: one 45 days old stays.
printf '%s\n' '{"kind":"decision","id":"d1","text":"t","at":"2020-01-01T00:00:00Z"}' >"$ledgers/recent.jsonl"
touch -t 202001010000 "$ledgers/old.jsonl" "$ledgers/mine.jsonl" "$ledgers/.old.jsonl.Ab12Cd" "$ledgers/keep.txt" \
	"$ledgers/.lock"
perl -e 'my $t = time - 45 * 86400; utime($t, $t, @ARGV) or die' "$ledgers/recent.jsonl"
env_file="$tmp/env"
: >"$env_file"
printf '%s' '{"session_id": "mine", "source": "startup"}' |
	env -i PATH="$PATH" HOME="$home" CLAUDE_ENV_FILE="$env_file" CLAUDE_PLUGIN_ROOT="/plugins/led ger" "$BASH" "$start"
record "0" "session start exits 0" "$?"
record 'export CLAUDE_LEDGER_ROOT=/plugins/led\ ger|export CLAUDE_SESSION_ID=mine' \
	"exports the plugin root, and the session id on a CLI without its own" "$(tr '\n' '|' <"$env_file" | sed 's/|$//')"
record ".lock fresh.jsonl keep.txt mine.jsonl recent.jsonl" "reaps 90-day-old ledgers and month-old temp files, keeps a 45-day-old one, its own and the lock file" \
	"$(ls -A "$ledgers" | tr '\n' ' ' | sed 's/ $//')"
# The reaping runs under the directory's lock, and skips a turn when a write
# holds it.
: >"$ledgers/stale.jsonl"
touch -t 202001010000 "$ledgers/stale.jsonl" "$ledgers/mine.jsonl"
(
	exec 9>>"$ledgers/.lock"
	perl -MFcntl=:flock -e 'open(my $f, ">&=", 9) or die; flock($f, LOCK_EX) or die'
	exec sleep 4
) &
holder=$!
until ! perl -MFcntl=:flock -e 'open(my $f, ">>", $ARGV[0]) or die; exit(flock($f, LOCK_EX | LOCK_NB) ? 0 : 1)' "$ledgers/.lock"; do
	sleep 0.05
done
printf '%s' '{"session_id": "mine"}' | env -i PATH="$PATH" HOME="$home" "$BASH" "$start"
record "yes" "a held lock skips the reaping" "$([ -f "$ledgers/stale.jsonl" ] && echo yes)"
record "yes" "a held lock still refreshes this session's own ledger" \
	"$([ -n "$(find "$ledgers/mine.jsonl" -mtime -1 2>/dev/null)" ] && echo yes)"
kill "$holder" 2>/dev/null
wait "$holder" 2>/dev/null
printf '%s' '{"session_id": "mine"}' | env -i PATH="$PATH" HOME="$home" "$BASH" "$start"
record "no" "a free lock lets it reap" "$([ -f "$ledgers/stale.jsonl" ] && echo yes || echo no)"
: >"$env_file"
printf '%s' '{"session_id": "mine"}' |
	env -i PATH="$PATH" HOME="$home" CLAUDE_ENV_FILE="$env_file" CLAUDE_CODE_SESSION_ID=mine CLAUDE_PLUGIN_ROOT=/p "$BASH" "$start"
record 'export CLAUDE_LEDGER_ROOT=/p' "no session id export when the harness sets its own" "$(cat "$env_file")"

: >"$tmp/other.jsonl"
touch -t 202001010000 "$tmp/other.jsonl"
printf '%s' '{"session_id": "x"}' |
	env -i PATH="$PATH" HOME="$home" CLAUDE_SESSION_LEDGER_DIR="$tmp" "$BASH" "$start"
record "yes" "an overridden directory is never reaped" "$([ -f "$tmp/other.jsonl" ] && echo yes)"
printf '%s' '{"session_id":"mine"}' | env -i PATH="$PATH" HOME="$home" T3CODE_THREAD_ID=child \
	CLAUDE_ENV_FILE="$tmp/t3-env" CLAUDE_PLUGIN_ROOT=/p "$BASH" "$start"
record no "T3 skips Claude startup exports" "$(if [ -e "$tmp/t3-env" ]; then echo yes; else echo no; fi)"

record "0" "no input, no HOME" "$(printf '' | env -i PATH="$PATH" "$BASH" "$start"; echo $?)"

# --- the write rule stays ticket-workflow's ----------------------------------

# ledger-guard-write.jq is ticket-workflow's role-guard-marker-write.jq with
# the script's name and read swapped (the plugins install separately, so one
# can't load the other's file). Its code, comments aside, must stay the
# original's under that swap, so a fix to one reaches the other.
original="$plugin/../ticket-workflow/hooks/role-guard-marker-write.jq"
if [ -f "$original" ]; then
	code() { grep -v -e '^#' -e '^[[:space:]]*$' "$1"; }
	record "" "the write rule is ticket-workflow's, script and read swapped" \
		"$(diff <(code "$original" | sed -e 's/role-marker\\\\\.sh/ledger\\\\.sh/g' -e 's/role-marker\.sh/ledger.sh/g' \
			-e 's/ROLE_MARKER_SH/LEDGER_SH/g' -e 's/(?!show(/(?!list(/') <(code "$plugin/hooks/ledger-guard-write.jq"))"
fi

# ledger-guard.sh's subagent gate and its directory check are role-guard.sh's
# too (its in_roles_dir, under the directory's name), so they're held to the
# original the same way.
original_guard="$plugin/../ticket-workflow/hooks/role-guard.sh"
if [ -f "$original_guard" ]; then
	fn() { sed -n "/^$2() {/,/^}/p" "$1"; }
	record "" "the directory check is role-guard.sh's in_roles_dir" \
		"$(diff <(fn "$original_guard" in_roles_dir | sed 's/roles_dir/ledger_dir/g') <(fn "$plugin/hooks/ledger-guard.sh" in_ledger_dir))"
	record "1 1" "the subagent gate is role-guard.sh's" \
		"$(grep -c "^agent_re='\"agent_id\"\[\[:space:\]\]\*:\[\[:space:\]\]\*\"\[^\"\]'$" "$original_guard") $(grep -c "^agent_re='\"agent_id\"\[\[:space:\]\]\*:\[\[:space:\]\]\*\"\[^\"\]'$" "$plugin/hooks/ledger-guard.sh")"
fi

finish
