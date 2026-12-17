"""Synthetic command hook deliveries, no provider or real campaign needed."""
import json

import pytest

from test_portable import ROOT, TURN, git, run


def test_capture(tmp_path):
    game = tmp_path / "game"
    game.mkdir()
    (game / "campaign.md").touch()
    state = tmp_path / "private"
    state.mkdir(mode=0o700)

    def campaign(*args, **kwargs):
        return run(ROOT, tmp_path, "campaign", "--open-only", *args, **kwargs)

    def hook(event="UserPromptSubmit", ok=True, save=game, **changes):
        data = dict(session_id="sid", turn_id="one", cwd=str(game),
                    hook_event_name=event, prompt=f"GM play {TURN}\nHail!",
                    last_assistant_message=f"GM turn {TURN}\nAn echo.",
                    stop_hook_active=False, tool_output="CHATTER")
        data.update(changes)
        if data["stop_hook_active"] is None:
            del data["stop_hook_active"]
        return campaign("codex-hook", save, "sid", state, stdin=json.dumps(data), ok=ok)

    campaign("init", game)
    initial = git(game, "rev-parse", "HEAD")
    assert "pending" in hook()
    assert "pending" in hook()
    for changed in ("Changed", "  ", "<!-- gm:wrapped -->"):
        assert not hook(prompt=f"GM play {TURN}\n{changed}")
    hook("PreCompact")
    hook("Stop", session_id="other")
    hook("Stop", turn_id="other")
    hook("Stop", cwd=str(tmp_path))
    hook("Stop", agent_id="child")
    for active in (True, None):
        assert TURN in hook("Stop", stop_hook_active=active, ok=False)
    for invalid in (" ", "<!-- gm:wrapped -->"):
        error = hook("Stop", last_assistant_message=f"GM turn {TURN}\n{invalid}", ok=False)
        assert TURN in error and "save manually" in error
    assert "physical" in hook(save=str(game) + "/", ok=False)
    assert TURN in hook("Stop", last_assistant_message="maintenance", ok=False)
    assert git(game, "rev-parse", "HEAD") == initial
    hook("Stop")
    saved = git(game, "rev-parse", "HEAD")
    assert saved != initial
    (game / "later").touch()
    hook("Stop")
    assert "pending" not in hook()
    hook("Stop")
    assert git(game, "rev-parse", "HEAD") == saved
    raw, = (game / "log/raw").glob("*.md")
    assert raw.read_text() == "### Player\n\nHail!\n\n### GM\n\nAn echo.\n\n"
    campaign("mark-wrapped", game, "0001")
    hook("Stop")
    assert "###" not in campaign("unwrapped", game)
    campaign("save-turn", game, TURN, stdin="duplicate", ok=False)
    assert len(list(raw.parent.glob("*.md"))) == 1


def test_interrupted_deferred_and_manual_recovery(tmp_path):
    game = tmp_path / "deferred"
    game.mkdir()
    (game / "campaign.md").touch()
    state = tmp_path / "capture"
    state.mkdir(mode=0o700)

    def hook(kind, turn, key, ok=True):
        payload = dict(session_id="sid", turn_id=turn, cwd=str(game),
                       hook_event_name=kind, prompt=f"GM play {key}\nHello",
                       last_assistant_message=f"GM turn {key}\nWelcome",
                       stop_hook_active=False)
        return run(ROOT, tmp_path, "campaign", "--open-only", "codex-hook", game,
                   "sid", state, stdin=json.dumps(payload), ok=ok)

    hook("UserPromptSubmit", "one", TURN)
    key = "20261215-120002"
    hook("UserPromptSubmit", "two", key)
    hook("Stop", "one", TURN)
    assert not (game / "log").exists()
    run(ROOT, tmp_path, "campaign", "--open-only", "save-turn", game, key, stdin="manual")
    hook("Stop", "two", key, ok=False)
    last = "20261215-120003"
    hook("UserPromptSubmit", "three", last)
    (game / ".gm").mkdir()
    hook("Stop", "three", last, ok=False)
    (game / ".gm").rmdir()
    hook("Stop", "three", last)
    logs = sorted((game / "log/raw").glob("*.md"))
    assert len(logs) == 2 and "manual" in logs[0].read_text()
    assert "Welcome" in logs[1].read_text() and not (game / ".git").exists()

    late = "20261215-120004"
    assert "pending" in hook("UserPromptSubmit", "four", late)
    run(ROOT, tmp_path, "campaign", "--open-only", "save-turn", game,
        "20261215-120005", stdin="newer")
    assert late in hook("Stop", "four", late, ok=False)
    assert not (game / "log/raw/2026-12-15-open-120004.md").exists()


def test_invalid_submit_disarms_previous_turn(tmp_path):
    game = tmp_path / "game"
    game.mkdir()
    (game / "campaign.md").touch()
    state = tmp_path / "private"
    state.mkdir(mode=0o700)

    def send(turn, key, event="UserPromptSubmit", private=state, ok=True):
        data = dict(session_id="sid", turn_id=turn, cwd=str(game), hook_event_name=event,
                    prompt=f"GM play {key}\nHail!", stop_hook_active=False,
                    last_assistant_message=f"GM turn {key}\nEcho")
        return run(ROOT, tmp_path, "campaign", "--open-only", "codex-hook", game,
                   "sid", private, stdin=json.dumps(data), ok=ok)

    assert "public capture pending " + TURN in send("one", TURN)
    assert "fresh key" in send("two", "20261232-120001")
    send("one", TURN, "Stop")
    assert not (game / "log").exists()

    run(ROOT, tmp_path, "campaign", "--open-only", "save-turn", game, TURN, stdin="manual")
    fresh = tmp_path / "fresh"
    fresh.mkdir(mode=0o700)
    assert "fresh key" in send("three", TURN, private=fresh)
    assert "player" not in json.loads((fresh / "turn.json").read_text())
    older = "20261214-120000"
    assert "fresh key" in send("older", older, private=fresh)
    run(ROOT, tmp_path, "campaign", "--open-only", "mark-wrapped", game, "0001")
    assert "pending" in send("after-wrap", older, private=fresh)

    other = tmp_path / "other"
    other.mkdir(mode=0o700)
    (other / "unrelated").touch()
    for folder in (tmp_path, other):
        send("four", "20261215-120002", private=folder, ok=False)
        assert not (folder / "turn.json").exists()


def test_unsupported_directory_lock_preserves_manual_save(tmp_path, monkeypatch):
    import errno
    import io
    import runpy
    import sys


    fcntl = pytest.importorskip("fcntl")
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
                 "GIT_OBJECT_DIRECTORY", "GM_SESSION_ID", "GM_DATA_DIR", "CLAUDE_PLUGIN_DATA"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    main = runpy.run_path(str(ROOT / "bin/campaign"))["main"]
    game = tmp_path / "game"
    game.mkdir()
    (game / "campaign.md").touch()
    state = tmp_path / "capture"
    state.mkdir(mode=0o700)

    def unsupported(fd, mode):
        raise OSError(errno.ENOTSUP, "unsupported directory lock")

    monkeypatch.setattr(fcntl, "flock", unsupported)
    event = dict(session_id="sid", turn_id="one", cwd=str(game),
                 hook_event_name="UserPromptSubmit", prompt=f"GM play {TURN}\nHello")
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(event)))
    with pytest.raises(SystemExit, match="lock"):
        main(["--open-only", "codex-hook", str(game), "sid", str(state)])
    assert not list(state.iterdir())
    monkeypatch.setattr(sys, "stdin", io.StringIO("manual"))
    main(["--open-only", "save-turn", str(game), TURN])
    raw, = (game / "log/raw").glob("*.md")
    assert "manual" in raw.read_text()


def test_hook_usage_errors_are_not_decisions(tmp_path):
    import subprocess

    result = subprocess.run([ROOT / "bin/campaign", "--open-only", "codex-hook",
                             "split", "path", "sid", "state"], cwd=tmp_path, capture_output=True)
    assert result.returncode == 1
    assert not result.stdout


@pytest.mark.parametrize("managed", [False, True])
def test_manual_recovery_cannot_backdate_an_outcome(tmp_path, managed):
    game = tmp_path / "game"
    game.mkdir()
    (game / "campaign.md").touch()

    def campaign(*args, **kwargs):
        return run(ROOT, tmp_path, "campaign", "--open-only", *args, **kwargs)

    if managed:
        campaign("init", game)
    newer = "20261215-120002"
    campaign("save-turn", game, newer, stdin="recovered")
    error = campaign("save-turn", game, TURN, stdin="recovered", ok=False)
    assert "newer" in error and "wrap future-dated play" in error.lower()
    assert len(list((game / "log/raw").glob("*.md"))) == 1
    campaign("save-turn", game, "20261215-120003", stdin="different play")
    campaign("save-turn", game, newer, stdin="recovered")
    campaign("mark-wrapped", game, "0001")
    campaign("save-turn", game, TURN, stdin="after clock correction")
    assert "open-120001.md" in campaign("unwrapped", game)


def test_input_errors_and_redelivery(tmp_path):
    game = tmp_path / "game"
    game.mkdir()
    (game / "campaign.md").touch()
    state = tmp_path / "capture"
    state.mkdir(mode=0o700)

    def hook(kind="UserPromptSubmit", turn="one", session="sid", raw=None, ok=True, **fields):
        data = dict(session_id="sid", cwd=str(game), hook_event_name=kind,
                    prompt=f"GM play {TURN}\nHello", last_assistant_message=f"GM turn {TURN}\nHi",
                    stop_hook_active=False)
        if turn is not None:
            data["turn_id"] = turn
        data.update(fields)
        return run(ROOT, tmp_path, "campaign", "--open-only", "codex-hook", game,
                   session, state, stdin=json.dumps(data) if raw is None else raw, ok=ok)

    for raw in ('{"prompt":"TRUNCATED"', '[]', 'null', '', '{"x":NaN}'):
        error = hook(raw=raw, ok=False)
        assert "JSON" in error and "TRUNCATED" not in error
    assert "session" in hook(session="bad/id", ok=False)
    assert not list(state.iterdir())
    assert "pending" in hook()
    for invalid in (None, 42, "bad/id", "id\n"):
        assert TURN in hook("Stop", turn=invalid, ok=False)
    hook("Stop", turn=None, session_id="other")
    assert "turn" in hook(turn=None, ok=False)
    hook("Stop")
    assert not (game / "log").exists()
    for n, body in enumerate(["", "   ", "<!-- gm:wrapped -->"]):
        message = hook(turn=str(n), prompt=f"GM play 20261215-120002\n{body}")
        assert "public prompt" in message and "fresh key" not in message
    for turn, key, manual in (("same", "20261215-120003", "20261215-120003"),
                              ("later", "20261215-120004", "20261215-120005")):
        prompt = f"GM play {key}\nHello"
        assert "pending" in hook(turn=turn, prompt=prompt)
        run(ROOT, tmp_path, "campaign", "--open-only", "save-turn", game, manual, stdin="manual")
        assert "refused" in hook(turn=turn, prompt=prompt)
        assert "player" not in json.loads((state / "turn.json").read_text())
        run(ROOT, tmp_path, "campaign", "--open-only", "mark-wrapped", game, turn)
        hook("Stop", turn=turn, last_assistant_message=f"GM turn {key}\nHi")
        assert "pending" not in hook(turn=turn, prompt=prompt)
    assert len(list((game / "log/raw").glob("*.md"))) == 2
