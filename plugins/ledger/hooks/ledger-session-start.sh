#!/usr/bin/env bash
# SessionStart — hand the plugin root to Bash commands, and reap old ledgers.
#
# 1. Export CLAUDE_LEDGER_ROOT, which the docs run scripts/ledger.sh from.
#    Only a hook knows CLAUDE_PLUGIN_ROOT, and CLAUDE_ENV_FILE is writable
#    from SessionStart only. ledger.sh keys the ledger on the harness's
#    CLAUDE_CODE_SESSION_ID; on a CLI that doesn't set it (before 2.1.132),
#    export CLAUDE_SESSION_ID too, as ticket-workflow's hook does, so the
#    ledger works without that plugin. (A child launched from the Bash tool
#    inherits that export; the spawn edges strip it.)
#
# 2. Opportunistic GC: ledgers outlive their sessions and nothing else reaps
#    them. Delete those untouched for 90 days, after touching this session's
#    own so a still-live session doesn't lose an old one. 90 days, not the
#    role markers' 30, because a ledger holds what the owner decided and what
#    a session still needs from them, and a session may be resumed after a
#    month away. Only in the default location: an overridden directory (test
#    scaffolding, or a misconfigured broad path) must never have its contents
#    deleted by this hook.
#
# Fails open: this hook must never block a session from starting.
set -uo pipefail

input=$(cat)
[ -z "${T3CODE_THREAD_ID+x}" ] || exit 0

# The session id, read with a bash regex: only a plain token may name a file.
session_id=
id_re='"session_id"[[:space:]]*:[[:space:]]*"([A-Za-z0-9._-]+)"'
if [[ $input =~ $id_re ]]; then
	case "${BASH_REMATCH[1]}" in
	. | *..*) ;;
	*) session_id=${BASH_REMATCH[1]} ;;
	esac
fi

if [ -n "${CLAUDE_ENV_FILE:-}" ]; then
	{
		[ -n "${CLAUDE_PLUGIN_ROOT:-}" ] &&
			printf 'export CLAUDE_LEDGER_ROOT=%q\n' "$CLAUDE_PLUGIN_ROOT"
		[ -n "${CLAUDE_CODE_SESSION_ID:-}" ] || [ -z "$session_id" ] ||
			printf 'export CLAUDE_SESSION_ID=%q\n' "$session_id"
	} >>"$CLAUDE_ENV_FILE" 2>/dev/null || true
fi

[ -z "${CLAUDE_SESSION_LEDGER_DIR:-}" ] && [ -n "${HOME:-}" ] || exit 0
dir="$HOME/.claude/session-ledger"
[ -d "$dir" ] || exit 0

# Everything below runs under the directory's lock, the one every write holds
# from its read to its rename, when it can be had within two seconds (perl
# takes it). Unlocked, another session's reaping could pick this session's old
# ledger, this session could then refresh it, and the delete would still take
# it; or the reaping could check a ledger's age, a write could then add to it
# and rename it into place, and the delete would take the new entry with the
# old ones.
locked=no
if command -v perl >/dev/null 2>&1 && { exec 9>>"$dir/.lock"; } 2>/dev/null &&
	perl -MFcntl=:flock -e 'open(my $fh, ">&=", 9) or exit 2;
		for (1 .. 40) { exit 0 if flock($fh, LOCK_EX | LOCK_NB); select(undef, undef, undef, 0.05) }
		exit 1' 2>/dev/null; then
	locked=yes
fi

# This session's own ledger is refreshed first, under the lock when it was
# had, so another session's reaping sees it fresh or not at all. Without the
# lock the refresh still runs, since a resumed session must not lose its
# ledger to a lock it couldn't take; the reaping then checks each ledger's age
# again just before deleting it, which leaves only that instant open.
[ -z "$session_id" ] || [ ! -f "$dir/$session_id.jsonl" ] || touch "$dir/$session_id.jsonl" 2>/dev/null

# A ledger untouched for 90 days, or a temp file a killed write left behind
# (`.<ledger>.XXXXXX`) 30 days ago, reaped only under the lock; without it the
# reaping skips its turn (it's opportunistic). The lock file itself, `.lock`,
# matches neither pattern and is never reaped: deleting a lock file a writer
# has just opened would let the next writer lock a new file at the same path.
[ "$locked" = yes ] || exit 0
find "$dir" -maxdepth 1 -type f -name '.*.jsonl.*' -mtime +30 -delete 2>/dev/null || true
find "$dir" -maxdepth 1 -type f -name '*.jsonl' -mtime +90 -delete 2>/dev/null || true
exec 9>&-
