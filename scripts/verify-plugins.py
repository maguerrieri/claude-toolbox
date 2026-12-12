"""Compare native plugin inventories and installed runtime files with this checkout."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MARKET = "maguerrieri-toolbox"
KEY = {"claude": "id", "codex": "pluginId", "agy": "name"}


def normalize_home(host):
    key = {"claude": "CLAUDE_CONFIG_DIR", "codex": "CODEX_HOME"}.get(host)
    if key and key in os.environ:
        value = os.environ.pop(key)
        if value:
            os.environ[key] = str(Path(value).expanduser().resolve())


def inventory(host):
    # Keep project-specific settings out of the user inventory.
    with tempfile.TemporaryDirectory() as cwd:
        result = subprocess.run([host, "plugin", "list", "--json"], cwd=cwd,
                                stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, timeout=90, check=True)
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise ValueError(f"unsupported inventory format (invalid JSON at line {error.lineno})") from error
    if host == "codex" and not isinstance(data, dict):
        raise ValueError("unsupported inventory format (expected a Codex object)")
    rows = data["installed"] if host == "codex" else data
    if not isinstance(rows, list):
        raise ValueError("unsupported inventory format")
    return rows


def verify(host, rows, name):
    key = name if host == "agy" else name + "@" + MARKET
    matches = [row for row in rows if isinstance(row, dict) and row.get(KEY[host]) == key]
    if host == "claude" and matches:
        scopes = ", ".join(str(row.get("scope", "unknown")) for row in matches)
        matches = [row for row in matches if row.get("scope") == "user"]
        if not matches:
            raise ValueError(f"no user installation for {key} (found {scopes})")
    if not matches:
        raise ValueError(f"missing {key}")
    if len(matches) > 1:
        raise ValueError(f"duplicate {key}")
    item = matches[0]
    if item["enabled"] is not True:
        raise ValueError(f"{key} disabled")
    source = ROOT / "plugins" / name
    version = json.loads((source / ".claude-plugin/plugin.json").read_text())["version"]
    if item["version"] != version:
        raise ValueError(f"{name} version {item['version']}, expected {version}")
    detail = ""
    if host == "codex":
        if item["installed"] is not True:
            raise ValueError(f"{key} not installed")
        home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
        folder = home / "plugins/cache" / MARKET / name / version
    elif host == "claude":
        folder = Path(item["installPath"])
        if item.get("readFromFolder"):
            direct = Path(item["readFromFolder"])
            check_files(source, direct)
            manifest = json.loads((direct / ".claude-plugin/plugin.json").read_text())
            if not isinstance(manifest, dict) or manifest.get("name") != name:
                raise ValueError(f"unexpected plugin at {direct}, expected {name}")
            for actual in (manifest.get("version"), item.get("folderVersion", version)):
                if actual != version:
                    raise ValueError(f"{direct} version {actual}, expected {version}")
            detail = f" (direct folder {direct})"
    else:
        folder = Path(item["path"])
        expected = sorted(f.parent.name for f in source.glob("skills/*/SKILL.md"))
        skills = item.get("skills")
        if not isinstance(skills, list) or not all(isinstance(s, str) for s in skills):
            raise ValueError(f"{name} malformed indexed skills")
        if sorted(skills) != expected:
            raise ValueError(f"{name} indexed skills {skills!r}, expected {expected!r}")
        if name == "conventions" and item.get("source") != "antigravity":
            raise ValueError("conventions needs a native Antigravity install")
        hooks = item.get("hooks")
        if name == "ticket-workflow" and (item["source"] != "antigravity"
                                          or not isinstance(hooks, list) or name not in hooks):
            raise ValueError("ticket-workflow needs a native Antigravity install with hooks")
    check_files(source, folder)
    print(f"{host} {name} {version} OK at {folder}{detail}")


def check_files(source, folder):
    if not folder.is_absolute() or not folder.is_dir():
        raise ValueError(f"missing or invalid installation directory {folder}")
    for file in sorted(source.rglob("*")):
        rel = file.relative_to(source)
        if rel.parts[0] not in ("skills", "scripts", "hooks", "hooks.json", ".antigravity-plugin") or not file.is_file():
            continue
        if "__pycache__" in rel.parts or file.name == ".DS_Store":
            continue
        copy = folder / rel
        if not copy.is_file() or copy.read_bytes() != file.read_bytes():
            raise ValueError(f"missing or different file {copy}")
        if bool(file.stat().st_mode & 0o111) != bool(copy.stat().st_mode & 0o111):
            raise ValueError(f"different executable permission {copy}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hosts", choices=tuple(KEY), nargs="+")
    failed = False
    for host in parser.parse_args().hosts:
        try:
            normalize_home(host)
            rows = inventory(host)
            for name in ("ticket-workflow", "spawn", "conventions"):
                verify(host, rows, name)
        except subprocess.CalledProcessError as error:
            detail = (error.stderr or "").strip() or (error.stdout or "").strip()
            print(f"{host}: {error} {detail[-500:]}", file=sys.stderr)
            failed = True
        except KeyError as error:
            print(f"{host}: missing inventory field {error}", file=sys.stderr)
            failed = True
        except (OSError, RuntimeError, ValueError, TypeError, subprocess.SubprocessError) as error:
            print(f"{host}: {error}", file=sys.stderr)
            failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
