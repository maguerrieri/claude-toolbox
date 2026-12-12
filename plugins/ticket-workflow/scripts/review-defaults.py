"""Private T3 review policy. Run installed copy with python3 -I, JSON on stdin."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile


def require(condition):
    if not condition:
        raise ValueError()


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def identifier(value):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.:-]+", value))
    return value


def identity(repo, organization=False):
    keys = ["owner", "ownerId"] if organization else ["owner", "ownerId", "repo", "repoId"]
    for key in keys:
        if key.endswith("Id"):
            require(type(repo[key]) is int and repo[key] > 0)
        else:
            require(identifier(repo[key]) == repo[key].lower())
    return {key: repo[key] for key in keys}


def validate_routes(routes):
    require(isinstance(routes, list))
    families = set()
    for route in routes:
        require(isinstance(route, dict))
        require(set(route) == {"provider", "model", "options"})
        identifier(route["provider"])
        family, _, suffix = identifier(route["model"]).partition("-")
        require(family in ("gpt", "gemini", "claude") and suffix and family not in families)
        families.add(family)
        options = route["options"]
        require(isinstance(options, dict) and set(options) <= {"reasoningEffort", "thought_level", "effort"})
        for value in options.values():
            identifier(value)


def grant_key(grant):
    field = "repoId" if grant["scope"] == "repository" else "ownerId"
    return grant["environment"], grant["scope"], grant["identity"][field]


def validate(data):
    require(isinstance(data, dict))
    require(set(data) == {"version", "revision", "preferences", "grants"})
    require(type(data["revision"]) is int and data["revision"] >= 0)
    require(type(data["version"]) is int
            and data["version"] == 1 and isinstance(data["grants"], list))
    validate_routes(data["preferences"])
    seen = set()
    for grant in data["grants"]:
        require(isinstance(grant, dict))
        require(set(grant) == {"environment", "scope", "identity", "routes"})
        identifier(grant["environment"])
        require(grant["scope"] in ("organization", "repository"))
        require(identity(grant["identity"], grant["scope"] == "organization") == grant["identity"])
        key = grant_key(grant)
        require(key not in seen)
        seen.add(key)
        validate_routes(grant["routes"])


def restrictions(request):
    limits = request["restrictions"]
    if limits is None:
        return None
    require(isinstance(limits, list))
    allowed = set()
    seen = set()
    for item in limits:
        require(isinstance(item, dict) and item["reviewer"] in ("t3", "claude", "codex", "agy"))
        require(type(item["allowed"]) is bool)
        require(isinstance(item["model"], str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]*", item["model"]))
        require(isinstance(item["provider"], str) and item["provider"].strip())
        key = (item["reviewer"], item["provider"], item["model"])
        seen.add(key)
        if item["allowed"]:
            allowed.add(key)
    return allowed if len(seen) == len(limits) else set()


def inventory_gap(route, request):
    providers = [p for p in request["providers"] if p["providerInstanceId"] == route["provider"]]
    if len(providers) != 1:
        return "missing or ambiguous provider"
    provider = providers[0]
    if provider["canRunChildTask"] is not True or provider["canRunCrossProviderChildTask"] is not True:
        return "disabled or unavailable"
    models = [m for m in provider["models"] if m["id"] == route["model"]]
    if len(models) != 1:
        return "missing or ambiguous model"
    metadata = models[0].get("options")
    for key, value in route["options"].items():
        if not isinstance(metadata, list):
            return "options"
        options = [o for o in metadata if isinstance(o, dict) and o.get("id") == key]
        if len(options) != 1 or not isinstance(options[0].get("values"), list) or value not in options[0]["values"]:
            return "options"
    return None


def resolve(data, request):
    result = {"routes": [], "gaps": [], "excludeLegacyFamilies": []}
    identifier(request["environment"])
    all_families = ["claude", "gemini", "gpt"]
    if request.get("policy") not in (None, "auto", "always"):
        result["excludeLegacyFamilies"] = all_families
        result["gaps"].append(dict(family=None, reason="off, invalid or explicit CLI policy"))
        return result
    repo = request["repository"]
    require(type(repo["organization"]) is bool)
    scopes = [("repository", identity(repo))]
    if repo["organization"]:
        scopes.append(("organization", identity(repo, True)))
    for name, scope in scopes:
        target = dict(environment=request["environment"], scope=name, identity=scope)
        for grant in data["grants"]:
            if grant_key(grant) != grant_key(target):
                continue
            if grant["identity"] != scope:
                result["excludeLegacyFamilies"] = all_families
                result["gaps"].append(dict(family=None, reason="changed " + name + " identity"))
                return result
            limits = restrictions(request)
            for route in grant["routes"]:
                family = route["model"].partition("-")[0]
                result["excludeLegacyFamilies"].append(family)
                reason = inventory_gap(route, request)
                if limits is not None and ("t3", route["provider"], route["model"]) not in limits:
                    reason = "restricted"
                if reason:
                    result["gaps"].append(dict(family=family, reason=reason))
                else:
                    result["routes"].append(dict(route, reviewer="t3", allowed=True))
            if not grant["routes"]:
                result["excludeLegacyFamilies"] = all_families
                result["gaps"].append(dict(family=None, reason="revoked"))
            return result
    result["gaps"].append(dict(family=None, reason="no grant"))
    return result


def update(data, request):
    scope, routes = request["scope"], request["routes"]
    validate_routes(routes)
    for route in routes:
        require(inventory_gap(route, request) is None)
    if scope == "preferences":
        return dict(data, preferences=routes), {"scope": scope, "routes": routes}
    require(scope in ("repository", "organization"))
    repo = request["repository"]
    require(type(repo["organization"]) is bool)
    require(scope == "repository" or repo["organization"] is True)
    key = dict(environment=identifier(request["environment"]), scope=scope,
               identity=identity(repo, scope == "organization"))
    change = dict(key, routes=routes)
    grants = [g for g in data["grants"] if grant_key(g) != grant_key(change)]
    return dict(data, grants=grants + [change]), change


def secure(item, directory=False):
    info = item.lstat()
    require(info.st_uid == os.getuid() and not info.st_mode & 0o077)
    if directory:
        require(stat.S_ISDIR(info.st_mode))
    else:
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)


def storage():
    root = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    require(root.is_absolute() and root.resolve() == root and Path.cwd() not in root.parents
            and root != Path.cwd())
    for directory in (root, *root.parents):
        require(not (directory / ".git").exists())
        if directory.exists():
            info = directory.stat()
            require(stat.S_ISDIR(info.st_mode) and info.st_uid in (0, os.getuid()) and
                    (not info.st_mode & 0o022 or info.st_uid == 0 and info.st_mode & stat.S_ISVTX))
    folder = root / "ticket-workflow"
    if folder.exists() or folder.is_symlink():
        secure(folder, True)
    return folder


def read_settings(folder):
    file = folder / "reviews.json"
    data = {"version": 1, "revision": 0, "preferences": [], "grants": []}
    if file.exists() or file.is_symlink():
        secure(file)
        data = json.loads(file.read_text(encoding="utf8"), object_pairs_hook=unique)
    validate(data)
    return data


def run(op, request):
    folder = storage()
    data = read_settings(folder)
    if op == "inspect":
        return data
    if op == "resolve":
        return resolve(data, request)
    require(op in ("preview", "apply"))
    updated, change = update(data, request)
    updated["revision"] += 1
    validate(updated)
    digest = hashlib.sha256(json.dumps([data, change], sort_keys=True).encode()).hexdigest()
    if op == "preview":
        return {"change": change, "confirmation": digest}
    require(request["confirmation"] == digest)
    # Validate before first use, then compare again under the writer lock.
    os.umask(0o077)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(storage() == folder)
    lock = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    fcntl.flock(lock, fcntl.LOCK_EX)
    require(read_settings(folder) == data)
    file = folder / "reviews.json"
    with tempfile.NamedTemporaryFile(mode="w", dir=folder, delete=False) as out:
        try:
            json.dump(updated, out, indent=2)
            out.flush()
            os.fsync(out.fileno())
            os.replace(out.name, file)
        finally:
            Path(out.name).unlink(missing_ok=True)
    return {"saved": True}


if __name__ == "__main__":
    try:
        json.dump(run(sys.argv[1], json.load(sys.stdin, object_pairs_hook=unique)), sys.stdout)
    except (OSError, ValueError, KeyError, TypeError, IndexError, RecursionError):
        sys.exit("Review defaults unavailable. Check private storage, inputs and confirmation.")
