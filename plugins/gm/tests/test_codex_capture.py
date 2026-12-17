"""Synthetic command hook deliveries, no provider or real campaign needed."""
import json

from test_portable import ROOT, TURN, git, run


def test_capture(tmp_path):
    game = tmp_path / "game"
    game.mkdir()
    (game / "campaign.md").touch()
    state = tmp_path / "private"
    state.mkdir(mode=0o700)

    def campaign(*args, **kwargs):
        return run(ROOT, tmp_path, "campaign", "--open-only", *args, **kwargs)

    def hook(event="UserPromptSubmit", **changes):
        data = dict(session_id="sid", turn_id="one", cwd=str(game),
                    hook_event_name=event, prompt=f"GM play {TURN}\nHail!",
                    last_assistant_message=f"GM turn {TURN}\nAn echo.",
                    stop_hook_active=False, tool_output="CHATTER")
        data.update(changes)
        return campaign("codex-hook", game, "sid", state, stdin=json.dumps(data))

    campaign("init", game)
    initial = git(game, "rev-parse", "HEAD")
    hook()
    hook("PreCompact")
    hook("Stop", session_id="other")
    hook("Stop", turn_id="other")
    hook("Stop", cwd=str(tmp_path))
    hook("Stop", last_assistant_message="maintenance")
    assert git(game, "rev-parse", "HEAD") == initial
    hook("Stop")
    saved = git(game, "rev-parse", "HEAD")
    assert saved != initial
    (game / "later").touch()
    hook("Stop")
    hook()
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
    assert "pending" not in send("two", "20261232-120001")
    send("one", TURN, "Stop")
    assert not (game / "log").exists()

    run(ROOT, tmp_path, "campaign", "--open-only", "save-turn", game, TURN, stdin="manual")
    fresh = tmp_path / "fresh"
    fresh.mkdir(mode=0o700)
    assert "pending" not in send("three", TURN, private=fresh)
    assert "player" not in json.loads((fresh / "turn.json").read_text())

    other = tmp_path / "other"
    other.mkdir(mode=0o700)
    (other / "unrelated").touch()
    for folder in (tmp_path, other):
        send("four", "20261215-120002", private=folder, ok=False)
        assert not (folder / "turn.json").exists()
