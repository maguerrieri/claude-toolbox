"""Exercise the open-play CLI from outside the plugin, with disposable saves."""
import json
import os
from pathlib import Path
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
TURN = "20261215-120001"
BEAT = "I hail the beacon. The station answers."


def run(root, cwd, tool, *args, stdin="", extra=None, ok=True):
    env = dict(PATH=os.environ["PATH"], HOME=str(cwd), **(extra or {}))
    result = subprocess.run([root / "bin" / tool, *args], input=stdin, cwd=cwd,
                            env=env, text=True, capture_output=True)
    assert (result.returncode == 0) == ok, result.stderr
    return result.stdout + result.stderr


def git(d, *args):
    return subprocess.check_output(["git", "-C", d, *args], text=True)


def smoke(tmp_path, first=ROOT, second=ROOT):
    d = tmp_path / "open campaign"
    (d / "characters").mkdir(parents=True)
    card = (f"---\nadapter: starforged\npersona: chronicler\nsaves: {d}\n---\n"
            "## Premise\nA lost beacon.\n## Truths\nThe station is adrift.\n"
            "## Tone & safety\nLines: none. Veils: none.\n")
    for name in ("npcs", "threads", "clocks", "locations"):
        (d / (name + ".md")).touch()
    (d / "campaign.md").write_text(card)
    sheet = d / "characters/Finch.md"
    sheet.write_text("# Finch\nEdge: 2\n")

    def campaign(*args, **kw):
        return run(first, tmp_path, "campaign", "--open-only", *args, **kw)

    campaign("init", d)
    initial = git(d, "rev-parse", "HEAD").strip()
    action = run(first, tmp_path, "roll", "ironsworn-action", "--stat", "2")
    oracle = run(first, tmp_path, "roll", "table", first / "adapters/starforged/oracles/moves/ask-the-oracle/fifty-fifty.md")
    assert action.strip() and oracle.strip()
    sheet.write_text(sheet.read_text() + "Location: beacon\n")
    campaign("save-turn", d, TURN, stdin=BEAT)
    saved = git(d, "rev-parse", "HEAD")
    assert initial != saved.strip()
    assert BEAT in campaign("log", d)
    # Lost acknowledgement. Retry on another installation without transcript or binding.
    def resume(*args, **kw):
        return run(second, tmp_path, "campaign", "--open-only", *args, **kw)

    resume("save-turn", d, TURN, stdin=BEAT)
    assert git(d, "rev-parse", "HEAD") == saved
    resume("save-turn", d, TURN, stdin="different", ok=False)
    assert (d / "campaign.md").read_text() == card
    assert (second / "personas/chronicler/persona.md").is_file()
    assert "Location: beacon" in sheet.read_text()
    raw, = (d / "log/raw").glob("*.md")
    assert raw.read_text().count(BEAT) == 1
    assert str(raw) in resume("unwrapped", d)
    log = "log/0001-beacon.md"
    (d / log).write_text("Previously… " + BEAT)
    resume("mark-wrapped", d, log)
    resume("checkpoint", d, "--label", "Beacon")
    resume("save-turn", d, TURN, stdin=BEAT)
    assert "no unwrapped" in run(first, tmp_path, "campaign", "unwrapped", d)
    assert git(d, "rev-list", "--count", "HEAD").strip() == "3"
    assert not git(d, "status", "--porcelain")
    assert not (tmp_path / ".claude").exists()
    return d


def test_resume(tmp_path):
    smoke(tmp_path)


@pytest.mark.parametrize("operation", ["unwrapped", "checkpoint", "save-turn", "gm-reveal"])
def test_private_campaign_stops_before_output_or_changes(tmp_path, operation):
    d = tmp_path / "camp"
    (d / ".gm").mkdir(parents=True)
    marker = "UNREVEALED_FIXTURE"
    secret = d / ".gm/state.json"
    secret.write_text(marker)
    args = [TURN] if operation == "save-turn" else []
    out = run(ROOT, tmp_path, "campaign", "--open-only", operation, d, *args,
              stdin=BEAT, ok=False)
    assert marker not in out and "open play" in out
    assert secret.read_text() == marker and not (d / "log").exists()


def test_bad_turn(tmp_path):
    (tmp_path / "campaign.md").touch()
    for key, text in [("../escape", BEAT), ("20269999-999999", BEAT), (TURN, ""), (TURN, "<!-- gm:wrapped x -->")]:
        run(ROOT, tmp_path, "campaign", "save-turn", tmp_path, key, stdin=text, ok=False)
    assert not (tmp_path / "log").exists()


@pytest.mark.skipif(os.environ.get("GM_HOST_SMOKE") != "1", reason="requires all three CLIs")
def test_installed_hosts(tmp_path):
    """Install only in scratch homes. No model calls or user configuration."""
    import shutil

    market = tmp_path / "market"
    shutil.copytree(ROOT.parents[1] / ".claude-plugin", market / ".claude-plugin")
    shutil.copytree(ROOT, market / "plugins/gm")
    home = tmp_path / "home"
    (home / ".codex").mkdir(parents=True)
    env = dict(PATH=os.environ["PATH"], HOME=str(home), CODEX_HOME=str(home / ".codex"),
               CLAUDE_CONFIG_DIR=str(home / ".claude"), TMPDIR=str(tmp_path))

    def cli(*args):
        return subprocess.check_output(args, env=env, cwd=tmp_path, text=True, timeout=60)

    name = "maguerrieri-toolbox"
    version = json.loads((ROOT / ".claude-plugin/plugin.json").read_text())["version"]
    cli("codex", "plugin", "marketplace", "add", market)
    cli("codex", "plugin", "add", "gm@" + name)
    assert "gm:gm" in cli("codex", "debug", "prompt-input")
    codex = home / ".codex/plugins/cache" / name / "gm" / version
    cli("agy", "plugin", "install", market / "plugins/gm")
    plugin, = json.loads(cli("agy", "plugin", "list", "--json"))
    assert plugin["enabled"] and "gm" in plugin["skills"]
    agy = Path(plugin["path"])
    cli("claude", "plugin", "marketplace", "add", market)
    cli("claude", "plugin", "install", "gm@" + name)
    claude = home / ".claude/plugins/cache" / name / "gm" / version
    for root in (codex, agy, claude):
        assert tmp_path.resolve() in root.resolve().parents
        for item in ["skills/gm/SKILL.md", "skills/gm/references/hosts.md",
                     "bin/forge", *("commands/" + p.name for p in (ROOT / "commands").glob("*.md"))]:
            assert (root / item).read_bytes() == (ROOT / item).read_bytes()
    d = smoke(tmp_path, codex, agy)
    assert "no unwrapped" in run(claude, tmp_path, "campaign", "unwrapped", d)


def test_private_history_and_rewind(tmp_path):
    d = smoke(tmp_path)
    checkpoints = run(ROOT, tmp_path, "campaign", "--open-only", "log", d)
    start = checkpoints.splitlines()[-1].split()[0][:12]
    run(ROOT, tmp_path, "campaign", "--open-only", "rewind", d, "--to", start)
    assert "Location" not in (d / "characters/Finch.md").read_text()
    git(d, "checkout", "--detach", "-q")
    (d / ".gm").mkdir()
    marker = d / ".gm/PRIVATE_FIXTURE"
    marker.write_text("PRIVATE_FIXTURE")
    git(d, "add", ".gm")
    git(d, "commit", "-qm", "fixture")
    git(d, "rm", "-qr", ".gm")
    git(d, "commit", "-qm", "remove fixture")
    out = run(ROOT, tmp_path, "campaign", "--open-only", "check", d, ok=False)
    assert "private history" in out and "PRIVATE_FIXTURE" not in out


def test_open_dispatch():
    hosts = (ROOT / "skills/gm/references/hosts.md").read_text()
    for recipe in (ROOT / "commands").glob("*.md"):
        assert "commands/" + recipe.name in hosts
        assert "`gm` skill" in recipe.read_text().split("---", 2)[2].split("\n\n")[1]
    assert "Decline secret work" in hosts and "skip bind" in hosts
    assert "references/hosts.md" in (ROOT / "skills/gm/SKILL.md").read_text()


def test_native_resume_then_open_play(tmp_path):
    d = smoke(tmp_path)
    env = dict(GM_SESSION_ID="native-fixture", GM_DATA_DIR=str(tmp_path / "bindings"))
    run(ROOT, tmp_path, "campaign", "bind", d, extra=env)
    transcript = tmp_path / "transcript.jsonl"
    rows = [{"type": "user", "message": {"role": "user", "content": "Dock."}},
            {"type": "assistant", "message": {"role": "assistant",
             "content": [{"type": "text", "text": "The lock opens."}]}}]
    transcript.write_text("".join(json.dumps(row) + "\n" for row in rows))
    for _ in range(2):
        event = dict(session_id=env["GM_SESSION_ID"], transcript_path=str(transcript),
                     hook_event_name="SessionEnd")
        run(ROOT, tmp_path, "campaign", "hook-autosave", extra=env, stdin=json.dumps(event))
    pending = run(ROOT, tmp_path, "campaign", "--open-only", "unwrapped", d)
    assert "native-f.md" in pending and "open-" not in pending
    assert sum(p.read_text().count("The lock opens.") for p in (d / "log/raw").glob("*.md")) == 1


def test_deferred_and_redirected_log(tmp_path):
    git(tmp_path, "init", "-q")
    d = tmp_path / "campaign"
    d.mkdir()
    (d / "campaign.md").touch()
    assert "deferred" in run(ROOT, tmp_path, "campaign", "save-turn", d, TURN, stdin=BEAT)
    assert not (d / ".git").exists()
    (d / "log/raw/link.md").symlink_to(d / "campaign.md")
    run(ROOT, tmp_path, "campaign", "--open-only", "mark-wrapped", d, "summary", ok=False)
    assert not (d / "campaign.md").read_text()


@pytest.mark.parametrize("name", ["tables/rumor.md", "characters/Finch.md", "log/0001.md",
                                  "npcs.md", ".git", "docs/generation"])
def test_state_redirects(tmp_path, name):
    d = tmp_path / "camp"
    d.mkdir()
    target = tmp_path / "other"
    target.mkdir()
    link = d / name
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(target)
    run(ROOT, tmp_path, "campaign", "--open-only", "check", d, ok=False)


def test_campaign_alias_checks_real_save(tmp_path):
    d = tmp_path / "camp"
    d.mkdir()
    alias = tmp_path / "current"
    alias.symlink_to(d)
    run(ROOT, tmp_path, "campaign", "--open-only", "check", alias)
    (d / ".gm").mkdir()
    run(ROOT, tmp_path, "campaign", "--open-only", "check", alias, ok=False)


def test_retry_during_wrap(tmp_path):
    d = tmp_path / "camp"
    d.mkdir()
    (d / "campaign.md").touch()
    run(ROOT, tmp_path, "campaign", "init", d)
    run(ROOT, tmp_path, "campaign", "save-turn", d, TURN, stdin=BEAT)
    raw, = (d / "log/raw").glob("*.md")
    assert raw.stat().st_mode == (d / "campaign.md").stat().st_mode
    head = git(d, "rev-parse", "HEAD")
    run(ROOT, tmp_path, "campaign", "mark-wrapped", d, "wrap")
    out = run(ROOT, tmp_path, "campaign", "save-turn", d, TURN, stdin=BEAT)
    assert "checkpoint" in out and git(d, "rev-parse", "HEAD") == head


def test_mixed_log_order(tmp_path):
    raw = tmp_path / "log/raw"
    raw.mkdir(parents=True)
    names = ["2026-12-15-open-120001.md", "2026-12-15-abcdef01.md", "2026-12-15-open-120002.md"]
    for i, name in enumerate(names):
        (raw / name).write_text("### GM\n\nBeat\n")
        os.utime(raw / name, (100 + i, 100 + i))
    output = run(ROOT, tmp_path, "campaign", "unwrapped", tmp_path)
    ranges, warning = output.splitlines()[:-1], output.splitlines()[-1]
    assert "confirm" in warning
    assert [Path(line.split(":")[0]).name for line in ranges] == names


def test_native_binding_blocks_manual_capture(tmp_path):
    d = tmp_path / "camp"
    d.mkdir()
    (d / "campaign.md").touch()
    env = dict(GM_SESSION_ID="native", GM_DATA_DIR=str(tmp_path / "bindings"))
    run(ROOT, tmp_path, "campaign", "bind", d, extra=env)
    for args in [("check", d), ("save-turn", d, TURN)]:
        result = run(ROOT, tmp_path, "campaign", "--open-only", *args,
                     extra=env, stdin=BEAT, ok=False)
        assert "native autosave" in result
    assert not (d / "log").exists()


def test_open_order_survives_edit(tmp_path):
    raw = tmp_path / "log/raw"
    raw.mkdir(parents=True)
    names = ["2026-12-15-open-120001.md", "2026-12-15-open-120002.md"]
    for i, name in enumerate(names):
        (raw / name).write_text("### GM\n\nBeat\n")
        os.utime(raw / name, (100 - i, 100 - i))
    output = run(ROOT, tmp_path, "campaign", "unwrapped", tmp_path)
    assert [Path(line.split(":")[0]).name for line in output.splitlines()] == names


def test_rewind_refuses_old_link_before_restore(tmp_path):
    d = tmp_path / "camp"
    d.mkdir()
    link = d / "npcs.md"
    run(ROOT, tmp_path, "campaign", "init", d)
    link.symlink_to(tmp_path / "other")
    run(ROOT, tmp_path, "campaign", "checkpoint", d, ok=False)
    # Simulate a historical checkpoint created outside the current guard.
    git(d, "add", "npcs.md")
    git(d, "commit", "-qm", "legacy link")
    before = git(d, "rev-parse", "HEAD").strip()
    link.unlink()
    link.write_text("Public")
    run(ROOT, tmp_path, "campaign", "checkpoint", d)
    run(ROOT, tmp_path, "campaign", "--open-only", "rewind", d, "--to", before, ok=False)
    assert not link.is_symlink() and link.read_text() == "Public"


@pytest.mark.parametrize("name", ["characters", "tables", "log", "docs"])
def test_dangling_save_directory(tmp_path, name):
    (tmp_path / name).symlink_to(tmp_path / "missing")
    run(ROOT, tmp_path, "campaign", "--open-only", "check", tmp_path, ok=False)


def test_rewind_rejects_overlapping_tree_before_checkpoint(tmp_path):
    d = tmp_path / "camp"
    run(ROOT, tmp_path, "campaign", "init", d)
    card = d / "campaign.md"
    card.mkdir()
    (card / "other").touch()
    git(d, "add", "campaign.md")
    git(d, "commit", "-qm", "overlap")
    target = git(d, "rev-parse", "HEAD").strip()
    git(d, "rm", "-qr", "campaign.md")
    card.write_text("current")
    git(d, "add", "campaign.md")
    git(d, "commit", "-qm", "restore card")
    head = git(d, "rev-parse", "HEAD")
    card.write_text("unsaved")
    for mode in ([], ["--open-only"]):
        run(ROOT, tmp_path, "campaign", *mode, "rewind", d, "--to", target, ok=False)
        assert git(d, "rev-parse", "HEAD") == head
        assert card.read_text() == "unsaved"
