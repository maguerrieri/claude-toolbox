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
            os.environ[key] = str(Path(value).expanduser().absolute())


def inventory(host):
    # Keep project-specific settings out of the user inventory.
    with tempfile.TemporaryDirectory() as cwd:
        result = subprocess.run([host, "plugin", "list", "--json"], cwd=cwd,
                                stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, timeout=90, check=True)
    data = json.loads(result.stdout)
    rows = data["installed"] if host == "codex" else data
    if not isinstance(rows, list):
        raise ValueError("unsupported inventory format")
    return rows


def verify(host, rows, name):
    key = name if host == "agy" else name + "@" + MARKET
    matches = [row for row in rows if row[KEY[host]] == key]
    if host == "claude":
        matches = [row for row in matches if row.get("scope") == "user"]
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
    if host == "codex":
        home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
        folder = home / "plugins/cache" / MARKET / name / version
    elif host == "claude":
        folder = Path(item["installPath"])
        if item.get("readFromFolder"):
            if item.get("folderVersion", version) != version:
                raise ValueError(f"{key} local folder version differs from {version}")
            check_files(source, Path(item["readFromFolder"]))
    else:
        folder = Path(item["path"])
        expected = sorted(f.parent.name for f in source.glob("skills/*/SKILL.md"))
        if not isinstance(item.get("skills"), list) or sorted(item["skills"]) != expected:
            raise ValueError(f"{name} indexed skills differ from checkout")
        hooks = item.get("hooks")
        if name == "ticket-workflow" and (item["source"] != "antigravity"
                                          or not isinstance(hooks, list) or name not in hooks):
            raise ValueError("ticket-workflow needs a native Antigravity install with hooks")
    check_files(source, folder)
    print(f"{host} {name} {version} OK at {folder}")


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
            print(f"{host}: {error} {(error.stderr or '').strip()[-500:]}", file=sys.stderr)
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
