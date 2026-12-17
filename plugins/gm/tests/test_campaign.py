import json
import os
import subprocess

import pytest

import gm_screen


def run(campaign_path, *args):
    return subprocess.run([campaign_path, *args], capture_output=True, text=True)


def git(d, *args):
    return subprocess.run(["git", "-C", d, *args], capture_output=True, text=True).stdout


def test_init_creates_dedicated_repo(campaign_path, tmp_path):
    d = str(tmp_path / "camp")
    p = run(campaign_path, "init", d, "--author", "Grognard Claude", "--email", "grognard@example.test")
    assert p.returncode == 0
    assert os.path.isfile(os.path.join(d, ".gm-campaign"))
    assert "grognard@example.test" in git(d, "config", "user.email")
    assert len(git(d, "log", "--oneline").strip().splitlines()) == 1


def test_init_defers_inside_existing_repo(campaign_path, tmp_path):
    parent = str(tmp_path / "vault")
    os.makedirs(parent)
    subprocess.run(["git", "-C", parent, "init", "-q"])
    d = os.path.join(parent, "campaign")
    p = run(campaign_path, "init", d)
    assert "deferred" in p.stdout
    assert not os.path.isfile(os.path.join(d, ".gm-campaign"))


def test_checkpoint_commits_changes(campaign_path, tmp_path):
    d = str(tmp_path / "camp")
    run(campaign_path, "init", d)
    with open(os.path.join(d, "campaign.md"), "w") as f:
        f.write("# Session 1\n")
    p = run(campaign_path, "checkpoint", d, "--label", "session 1")
    assert "checkpoint: session 1" in p.stdout
    assert len(git(d, "log", "--oneline").strip().splitlines()) == 2


def test_checkpoint_noop_when_clean(campaign_path, tmp_path):
    d = str(tmp_path / "camp")
    run(campaign_path, "init", d)
    assert "nothing to checkpoint" in run(campaign_path, "checkpoint", d).stdout


def test_rewind_restores_past_checkpoint(campaign_path, tmp_path):
    d = str(tmp_path / "camp")
    run(campaign_path, "init", d)
    f = os.path.join(d, "clocks.md")
    with open(f, "w") as fh:
        fh.write("HP 5\n")
    run(campaign_path, "checkpoint", d, "--label", "v1")
    target = git(d, "rev-parse", "HEAD").strip()
    with open(f, "w") as fh:
        fh.write("HP 0 (dead)\n")
    run(campaign_path, "checkpoint", d, "--label", "v2")
    p = run(campaign_path, "rewind", d, "--to", target)
    assert "rewound to" in p.stdout
    assert open(f).read() == "HP 5\n"  # restored


def test_checkpoint_defers_silently_outside_managed(campaign_path, tmp_path):
    parent = str(tmp_path / "vault")
    os.makedirs(parent)
    subprocess.run(["git", "-C", parent, "init", "-q"])
    d = os.path.join(parent, "campaign")
    run(campaign_path, "init", d)  # defers
    p = run(campaign_path, "checkpoint", d)
    assert p.returncode == 0
    assert "not a gm-managed repo" in p.stdout


def test_init_defers_on_request(campaign_path, tmp_path):
    d = str(tmp_path / "existing")
    os.makedirs(d)
    subprocess.run(["git", "-C", d, "init", "-q"])
    p = run(campaign_path, "init", d, "--defer")
    assert "deferred" in p.stdout
    assert not os.path.isfile(os.path.join(d, ".gm-campaign"))


def test_rewind_removes_files_added_after_target(campaign_path, tmp_path):
    d = str(tmp_path / "camp")
    run(campaign_path, "init", d)
    with open(os.path.join(d, "campaign.md"), "w") as f:
        f.write("a\n")
    run(campaign_path, "checkpoint", d, "--label", "has a")
    target = git(d, "rev-parse", "HEAD").strip()
    with open(os.path.join(d, "threads.md"), "w") as f:
        f.write("b\n")
    run(campaign_path, "checkpoint", d, "--label", "has b")
    run(campaign_path, "rewind", d, "--to", target)
    assert os.path.isfile(os.path.join(d, "campaign.md"))
    assert not os.path.isfile(os.path.join(d, "threads.md"))  # added after target -> gone


def test_rewind_bad_ref_is_clean(campaign_path, tmp_path):
    d = str(tmp_path / "camp")
    run(campaign_path, "init", d)
    before = len(git(d, "log", "--oneline").strip().splitlines())
    p = run(campaign_path, "rewind", d, "--to", "deadbeef")
    assert "no such checkpoint" in p.stdout
    assert len(git(d, "log", "--oneline").strip().splitlines()) == before  # no stray commit


# ---- GM screen: hidden state under .gm/ ------------------------------------

def _gm_state(d):
    return json.loads(gm_screen.read(os.path.join(d, ".gm", "state.json")))


def test_gm_clock_seal_advance_and_reveal(campaign_path, tmp_path):
    d = str(tmp_path / "camp")
    run(campaign_path, "init", d)
    p = run(campaign_path, "gm-clock", d, "lanternwright", "--segments", "4")
    assert "sealed" in p.stdout
    assert "0/4" not in p.stdout            # neutral write: no fill value echoed
    run(campaign_path, "gm-clock", d, "lanternwright", "--advance", "2")
    r = run(campaign_path, "gm-reveal", d, "lanternwright")
    assert "2/4" in r.stdout                # reveal surfaces it (run via Bash -> collapses)
    assert _gm_state(d)["clocks"]["lanternwright"]["filled"] == 2


def test_gm_clock_caps_and_reports_complete(campaign_path, tmp_path):
    d = str(tmp_path / "camp")
    run(campaign_path, "init", d)
    run(campaign_path, "gm-clock", d, "doom", "--segments", "3")
    p = run(campaign_path, "gm-clock", d, "doom", "--advance", "5")  # overfill
    assert "(complete)" in p.stdout
    assert _gm_state(d)["clocks"]["doom"]["filled"] == 3  # clamped to segments


def test_gm_clock_set(campaign_path, tmp_path):
    d = str(tmp_path / "camp")
    run(campaign_path, "init", d)
    run(campaign_path, "gm-clock", d, "c", "--segments", "6", "--set", "4")
    assert _gm_state(d)["clocks"]["c"]["filled"] == 4


def test_gm_seal_arg_and_reveal(campaign_path, tmp_path):
    d = str(tmp_path / "camp")
    run(campaign_path, "init", d)
    secret = "The Lanternwright is Briar, lighting her own way back."
    p = run(campaign_path, "gm-seal", d, "the-answer", secret)
    assert "sealed" in p.stdout
    assert secret not in p.stdout           # neutral write: value never echoed
    r = run(campaign_path, "gm-reveal", d, "the-answer")
    assert secret in r.stdout               # reveal surfaces it
    assert _gm_state(d)["secrets"]["the-answer"] == secret


def test_gm_seal_stdin(campaign_path, tmp_path):
    d = str(tmp_path / "camp")
    run(campaign_path, "init", d)
    secret = "multi\nline\nsecret"
    p = subprocess.run([campaign_path, "gm-seal", d, "note"],
                       input=secret, capture_output=True, text=True)
    assert "sealed" in p.stdout
    assert _gm_state(d)["secrets"]["note"] == secret


def test_gm_list_shows_ids_not_values(campaign_path, tmp_path):
    d = str(tmp_path / "camp")
    run(campaign_path, "init", d)
    run(campaign_path, "gm-clock", d, "doom", "--segments", "4", "--advance", "1")
    run(campaign_path, "gm-seal", d, "twist", "the butler did it")
    p = run(campaign_path, "gm-list", d)
    assert "clock: doom" in p.stdout
    assert "secret: twist" in p.stdout
    assert "the butler did it" not in p.stdout  # names only, never values
    assert "1/4" not in p.stdout                # never the fill either


def test_gm_reveal_all(campaign_path, tmp_path):
    d = str(tmp_path / "camp")
    run(campaign_path, "init", d)
    run(campaign_path, "gm-clock", d, "doom", "--segments", "4", "--advance", "3")
    run(campaign_path, "gm-seal", d, "twist", "it was a dream")
    p = run(campaign_path, "gm-reveal", d)  # no id -> everything
    assert "clock 'doom': 3/4" in p.stdout
    assert "it was a dream" in p.stdout


def test_gm_state_lives_in_sealed_dir_not_stdout(campaign_path, tmp_path):
    """The point: the value is on disk under .gm/, sealed, and never in the write's stdout."""
    d = str(tmp_path / "camp")
    run(campaign_path, "init", d)
    p = run(campaign_path, "gm-seal", d, "answer", "Smith is the spy")
    assert os.path.isfile(os.path.join(d, ".gm", "state.json"))
    assert "Smith is the spy" not in p.stdout  # not in the write's output
    raw = open(os.path.join(d, ".gm", "state.json")).read()
    assert raw.startswith(gm_screen.MAGIC)
    assert "Smith" not in raw                  # sealed on disk: a diff view shows noise
    assert _gm_state(d)["secrets"]["answer"] == "Smith is the spy"


def test_gm_works_in_deferred_campaign(campaign_path, tmp_path):
    """gm-* writes plain files even when gm defers git (inside an existing repo)."""
    parent = str(tmp_path / "vault")
    os.makedirs(parent)
    subprocess.run(["git", "-C", parent, "init", "-q"])
    d = os.path.join(parent, "campaign")
    run(campaign_path, "init", d)  # defers
    p = run(campaign_path, "gm-seal", d, "x", "hidden")
    assert "sealed" in p.stdout
    assert _gm_state(d)["secrets"]["x"] == "hidden"


def test_failed_init_and_ignored_saves_leave_index_alone(campaign_path, tmp_path):
    d = tmp_path / "repo"
    d.mkdir()
    git(d, "init", "-q")
    (d / "AGENTS.md").write_text("staged")
    git(d, "add", "AGENTS.md")
    before = git(d, "ls-files", "--stage")
    (d / "campaign.md").write_text("start")
    hook = d / ".git/hooks/pre-commit"
    hook.write_text("#!/bin/sh\necho private-output >&2\nexit 1\n")
    hook.chmod(0o755)
    git(d, "config", "core.hooksPath", str(hook.parent))
    result = run(campaign_path, "init", d)
    assert result.returncode and "hooks" in result.stderr
    assert "private-output" not in result.stderr
    assert git(d, "ls-files", "--stage") == before
    assert not (d / ".gm-campaign").exists()
    hook.unlink()
    assert run(campaign_path, "init", d).returncode == 0
    (d / ".gitignore").write_text("log/\n")
    (d / "log/raw").mkdir(parents=True)
    (d / "log/raw/turn.md").write_text("hidden by ignore rule")
    (d / "campaign.md").write_text("later")
    head = git(d, "rev-parse", "HEAD")
    result = run(campaign_path, "rewind", d, "--to", head.strip())
    assert result.returncode and "ignore" in result.stderr
    assert git(d, "rev-parse", "HEAD") == head
    assert (d / "campaign.md").read_text() == "later"


def test_orphan_marker_does_not_initialize_git(campaign_path, tmp_path):
    (tmp_path / ".gm-campaign").write_text("gm campaign\n")
    result = run(campaign_path, "init", tmp_path)
    assert result.returncode and "move .gm-campaign aside" in result.stderr
    assert not (tmp_path / ".git").exists()


def test_retry_repairs_index_after_interrupted_checkpoint(campaign_path, tmp_path):
    d = tmp_path / "repo"
    assert run(campaign_path, "init", d).returncode == 0
    (d / "campaign.md").write_text("saved")
    assert run(campaign_path, "checkpoint", d).returncode == 0
    # Simulate a completed commit whose index refresh was interrupted.
    git(d, "reset", "-q", "HEAD^", "--", "campaign.md")
    (d / "AGENTS.md").write_text("staged")
    git(d, "add", "AGENTS.md")
    assert "nothing to checkpoint" in run(campaign_path, "checkpoint", d).stdout
    assert git(d, "diff", "--cached", "--name-only") == "AGENTS.md\n"


def test_checkpoint_leaves_staged_directory_deletion_alone(campaign_path, tmp_path):
    d = tmp_path / "repo"
    assert run(campaign_path, "init", d).returncode == 0
    (d / "clocks.md").mkdir()
    (d / "clocks.md/notes").touch()
    git(d, "add", "clocks.md")
    git(d, "commit", "-qm", "unrelated directory")
    git(d, "rm", "-qr", "clocks.md")
    head = git(d, "rev-parse", "HEAD")
    assert run(campaign_path, "checkpoint", d).returncode
    assert git(d, "rev-parse", "HEAD") == head
    assert git(d, "diff", "--cached", "--name-only") == "clocks.md/notes\n"


def test_rewind_preflights_ignored_target_and_repairs_index(campaign_path, tmp_path):
    d = tmp_path / "repo"
    assert run(campaign_path, "init", d).returncode == 0
    (d / "threads.md").write_text("old")
    assert run(campaign_path, "checkpoint", d).returncode == 0
    target = git(d, "rev-parse", "HEAD").strip()
    (d / "threads.md").unlink()
    (d / "clocks.md").write_text("later")
    assert run(campaign_path, "checkpoint", d).returncode == 0
    head = git(d, "rev-parse", "HEAD")
    (d / ".gitignore").write_text("threads.md\n")
    (d / "campaign.md").write_text("unsaved")
    result = run(campaign_path, "rewind", d, "--to", target)
    assert result.returncode and "ignore" in result.stderr
    assert git(d, "rev-parse", "HEAD") == head
    assert (d / "campaign.md").read_text() == "unsaved"
    assert not (d / "threads.md").exists()
    (d / ".gitignore").unlink()
    git(d, "rm", "--cached", "clocks.md")
    assert run(campaign_path, "rewind", d, "--to", target).returncode == 0
    assert not (d / "clocks.md").exists()
    assert (d / "threads.md").read_text() == "old"


def test_checkpoint_rejects_index_only_submodule(campaign_path, tmp_path):
    d = tmp_path / "repo"
    assert run(campaign_path, "init", d).returncode == 0
    head = git(d, "rev-parse", "HEAD").strip()
    git(d, "update-index", "--add", "--cacheinfo", "160000", head, "threads.md")
    before = git(d, "ls-files", "--stage")
    assert "160000" in before
    assert run(campaign_path, "checkpoint", d).returncode
    assert git(d, "ls-files", "--stage") == before
    assert git(d, "rev-parse", "HEAD").strip() == head


def test_backup_needs_a_commit_on_current_branch(campaign_path, tmp_path):
    d = tmp_path / "repo"
    assert run(campaign_path, "init", d).returncode == 0
    git(d, "remote", "add", "origin", str(tmp_path / "unused"))
    git(d, "checkout", "--orphan", "empty")
    result = run(campaign_path, "backup", d)
    assert result.returncode and "create a checkpoint" in result.stderr


def test_root_identity_uses_filesystem_case(campaign_path, tmp_path):
    d = tmp_path / "Campaign"
    alias = tmp_path / "campaign"
    d.mkdir()
    if not alias.exists():
        pytest.skip("case-sensitive filesystem")
    git(d, "init", "-q")
    assert run(campaign_path, "init", alias).returncode == 0
    assert (d / ".gm-campaign").exists()
    (d / "campaign.md").write_text("opening")
    assert "checkpoint:" in run(campaign_path, "checkpoint", alias).stdout
    assert git(d, "show", "HEAD:campaign.md") == "opening"


def test_legacy_campaign_identity_and_scoped_rewind(campaign_path, tmp_path):
    d = tmp_path / "legacy"
    d.mkdir()
    git(d, "init", "-q")
    git(d, "config", "user.name", "Legacy Keeper")
    git(d, "config", "user.email", "keeper@example.test")
    git(d, "config", "commit.gpgsign", "false")
    (d / ".gm-campaign").write_text("gm campaign\n")
    (d / "campaign.md").write_text("old")
    (d / "notes.md").write_text("old notes")
    git(d, "add", ".")
    git(d, "commit", "-qm", "legacy save")
    target = git(d, "rev-parse", "HEAD").strip()
    (d / "campaign.md").write_text("new")
    (d / "notes.md").write_text("new notes")
    git(d, "add", "notes.md")
    assert "checkpoint:" in run(campaign_path, "checkpoint", d).stdout
    assert git(d, "show", "HEAD:campaign.md") == "new"
    assert "rewound to" in run(campaign_path, "rewind", d, "--to", target).stdout
    assert git(d, "log", "-2", "--format=%an <%ae>").splitlines() == [
        "Legacy Keeper <keeper@example.test>"] * 2
    assert (d / "campaign.md").read_text() == "old"
    assert (d / "notes.md").read_text() == "new notes"
    assert git(d, "show", ":notes.md") == "new notes"
    assert git(d, "show", "HEAD:notes.md") == "old notes"


def test_checkpoint_preserves_staged_submodule_deletion(campaign_path, tmp_path):
    d = tmp_path / "repo"
    assert run(campaign_path, "init", d).returncode == 0
    head = git(d, "rev-parse", "HEAD").strip()
    git(d, "update-index", "--add", "--cacheinfo", "160000", head, "threads.md")
    git(d, "commit", "-qm", "submodule")
    before = git(d, "rev-parse", "HEAD")
    git(d, "rm", "--cached", "threads.md")
    assert run(campaign_path, "checkpoint", d).returncode
    assert git(d, "rev-parse", "HEAD") == before
    assert git(d, "diff", "--cached", "--name-status") == "D\tthreads.md\n"


@pytest.mark.parametrize("marker", ["", "{}", "[]", '{"author":false,"email":"x"}'])
def test_malformed_marker_rejected_before_restore(campaign_path, tmp_path, marker):
    d = tmp_path / "camp"
    run(campaign_path, "init", d)
    good = git(d, "rev-parse", "HEAD").strip()
    (d / ".gm-campaign").write_text(marker)
    result = run(campaign_path, "checkpoint", d)
    assert "unreadable campaign marker" in result.stderr and "Traceback" not in result.stderr
    git(d, "commit", "-qam", "broken marker")
    bad = git(d, "rev-parse", "HEAD").strip()
    git(d, "checkout", good, "--", ".gm-campaign")
    git(d, "commit", "-qm", "repair")
    (d / "campaign.md").write_text("unsaved")
    head = git(d, "rev-parse", "HEAD")
    assert "unreadable campaign marker" in run(campaign_path, "rewind", d, "--to", bad).stderr
    assert git(d, "rev-parse", "HEAD") == head


def test_rejected_rewind_explains_recovery(campaign_path, tmp_path):
    d = tmp_path / "camp"
    run(campaign_path, "init", d)
    target = git(d, "rev-parse", "HEAD").strip()
    (d / "campaign.md").write_text("new")
    run(campaign_path, "checkpoint", d)
    before = git(d, "rev-parse", "HEAD").strip()
    hook = d / ".git/hooks/pre-commit"
    hook.write_text("#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)
    git(d, "config", "core.hooksPath", str(hook.parent))
    result = run(campaign_path, "rewind", d, "--to", target)
    assert result.returncode and "rewound" in result.stderr and before in result.stderr
    assert git(d, "rev-parse", "HEAD").strip() == before


@pytest.mark.parametrize("state", ["tracked", "staged", "deleted"])
def test_adoption_refuses_project_paths(campaign_path, tmp_path, state):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.name", "Player")
    git(tmp_path, "config", "user.email", "player@example.test")
    (tmp_path / "tables").mkdir()
    schema = tmp_path / "tables/schema.md"
    schema.write_text("project")
    git(tmp_path, "add", ".")
    if state != "staged":
        git(tmp_path, "-c", "commit.gpgsign=false", "commit", "-qm", "project")
    if state == "deleted":
        git(tmp_path, "rm", "tables/schema.md")
    else:
        schema.write_text("pending")
    before = git(tmp_path, "status", "--porcelain")
    result = run(campaign_path, "init", tmp_path)
    assert result.returncode and "project" in result.stderr
    assert not (tmp_path / ".gm-campaign").exists()
    assert git(tmp_path, "status", "--porcelain") == before


def test_init_validates_before_creating_git(campaign_path, tmp_path):
    assert run(campaign_path, "init", tmp_path, "--author", "  ").returncode
    assert not (tmp_path / ".git").exists()
    (tmp_path / "threads.md").symlink_to("missing")
    result = run(campaign_path, "init", tmp_path)
    assert result.returncode and "repository remains" in result.stderr
    assert not (tmp_path / ".gm-campaign").exists()


def test_detached_checkpoint_refused(campaign_path, tmp_path):
    run(campaign_path, "init", tmp_path)
    head = git(tmp_path, "rev-parse", "HEAD")
    git(tmp_path, "checkout", "--detach")
    (tmp_path / "campaign.md").write_text("later")
    result = run(campaign_path, "checkpoint", tmp_path)
    assert result.returncode and "detached" in result.stderr
    assert git(tmp_path, "rev-parse", "HEAD") == head


def test_marker_case_mismatch_never_stages_everything(campaign_path, tmp_path):
    run(campaign_path, "init", tmp_path)
    git(tmp_path, "mv", ".gm-campaign", "temporary")
    git(tmp_path, "mv", "temporary", ".GM-CAMPAIGN")
    if not (tmp_path / ".gm-campaign").exists():
        pytest.skip("case-sensitive filesystem")
    (tmp_path / "unrelated").touch()
    before = git(tmp_path, "status", "--porcelain")
    result = run(campaign_path, "checkpoint", tmp_path)
    assert result.returncode and "exact .gm-campaign" in result.stderr
    assert git(tmp_path, "status", "--porcelain") == before
