"""Register the installed stdio server for the Codex and Antigravity families."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from datetime import datetime, timezone

from register_mcp import PYFLAGS, parse_env

NAME = "vroid-mcjo79"
BEGIN = "# BEGIN VRoid MCP installer: vroid-mcjo79"
END = "# END VRoid MCP installer: vroid-mcjo79"


def client_paths(client, home, environ, which=shutil.which):
    """Use shared client configuration; do not create configs for absent apps."""
    if client == "codex":
        root = Path(environ.get("CODEX_HOME") or home / ".codex").expanduser()
        if root.is_dir() or which("codex") or environ.get("CODEX_HOME"):
            yield root / "config.toml"
        return
    gemini = home / ".gemini"
    canonical = gemini / "config" / "mcp_config.json"
    if (canonical.is_file() or which("agy") or which("antigravity")
            or any((gemini / folder).is_dir()
                   for folder in ("antigravity", "antigravity-cli", "antigravity-ide"))):
        yield canonical
    for folder in ("antigravity", "antigravity-ide"):
        legacy = gemini / folder / "mcp_config.json"
        if legacy.is_file():
            yield legacy


def _toml_value(value):
    # JSON basic-string escapes other than slash are also valid in TOML.
    return json.dumps(value, ensure_ascii=False)


def _parse_toml(text):
    try:
        import tomllib
    except ImportError:
        try:
            import tomli as tomllib
        except ImportError as exc:
            raise ValueError("Codex registration needs Python 3.11+ or tomli; see README") from exc
    return tomllib.loads(text)


def edit_toml(text, entry, remove):
    current = _parse_toml(text)
    servers = current.get("mcp_servers", {})
    if not isinstance(servers, dict):
        raise ValueError("mcp_servers must be a TOML table")
    if remove:
        if servers.get(NAME) != entry:
            return text
        lines = text.splitlines(keepends=True)
        starts = [i for i, line in enumerate(lines) if line.rstrip("\r\n") == BEGIN]
        ends = [i for i, line in enumerate(lines) if line.rstrip("\r\n") == END]
        if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
            return text
        result = "".join(lines[:starts[0]] + lines[ends[0] + 1:])
        expected = dict(current)
        expected["mcp_servers"] = {k: v for k, v in servers.items() if k != NAME}
        actual = _parse_toml(result)
        actual.setdefault("mcp_servers", {})
        if actual != expected:
            raise ValueError("installer block no longer contains only the VRoid entry")
        return result
    if NAME in servers:
        if servers[NAME] != entry:
            raise ValueError("existing vroid-mcjo79 entry differs; left untouched")
        return text
    if BEGIN in text or END in text:
        raise ValueError("found orphaned VRoid installer markers")
    nl = "\r\n" if "\r\n" in text else "\n"
    rows = [BEGIN, f"[mcp_servers.{NAME}]", f"command = {_toml_value(entry['command'])}",
            "args = [" + ", ".join(map(_toml_value, entry["args"])) + "]"]
    if entry.get("env"):
        rows += [f"[mcp_servers.{NAME}.env]"]
        rows += [f"{_toml_value(k)} = {_toml_value(v)}" for k, v in entry["env"].items()]
    result = text + (nl if text and not text.endswith("\n") else "") + nl.join(rows + [END, ""])
    expected = dict(current)
    expected["mcp_servers"] = {**servers, NAME: entry}
    if _parse_toml(result) != expected:
        raise ValueError("new TOML does not preserve existing settings")
    return result


def edit_json(text, entry, remove):
    data = json.loads(text) if text.strip() else {}
    if not isinstance(data, dict) or not isinstance(data.get("mcpServers", {}), dict):
        raise ValueError("mcpServers must be a JSON object")
    servers = data.setdefault("mcpServers", {})
    if remove:
        if servers.get(NAME) != entry:
            return text
        del servers[NAME]
    elif NAME in servers:
        if servers[NAME] != entry:
            raise ValueError("existing vroid-mcjo79 entry differs; left untouched")
        return text
    else:
        servers[NAME] = entry
    return json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def _json_ownership(path, entry):
    """Keep installer provenance outside the client's JSON schema."""
    receipt = path.with_name(path.name + ".vroid-mcp-owner")
    payload = json.dumps(
        [os.path.normcase(str(path.resolve())), entry], sort_keys=True,
        ensure_ascii=True, separators=(",", ":"),
    ).encode("ascii")
    return receipt, b"v1:" + hashlib.sha256(payload).hexdigest().encode("ascii") + b"\n"


def configure(path, entry, remove=False):
    """Save only verified changes, with a unique local backup of existing bytes."""
    is_json = path.suffix != ".toml"
    if is_json:
        receipt, proof = _json_ownership(path, entry)
        if remove:
            try:
                if receipt.read_bytes() != proof:
                    return False
            except FileNotFoundError:
                return False
    present = path.exists()
    if remove and not present:
        if is_json:
            receipt.unlink(missing_ok=True)
        return False
    original = path.read_bytes() if present else b""
    text = original.decode("utf-8-sig")
    edit = edit_toml if path.suffix == ".toml" else edit_json
    updated = edit(text, entry, remove)
    if updated == text:
        if is_json and remove:
            # The owned entry was removed or edited outside the installer.
            receipt.unlink(missing_ok=True)
        return False
    data = (b"\xef\xbb\xbf" if original.startswith(b"\xef\xbb\xbf") else b"")
    data += updated.encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        if path.exists() != present or (present and path.read_bytes() != original):
            raise OSError("configuration changed while it was being read")
        if present:
            shutil.copymode(path, temp)
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            backup = path.with_name(path.name + ".bak-vroidmcp-" + stamp)
            backup_fd = os.open(backup, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(backup_fd, "wb") as out:
                out.write(original)
        if is_json:
            # Discard stale ownership before modifying membership. A failed
            # write or interrupted install must leave an unowned entry, not
            # give the installer permission to delete someone else's entry.
            receipt.unlink(missing_ok=True)
        os.replace(temp, path)
        if is_json and not remove:
            receipt_fd = os.open(receipt, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(receipt_fd, "wb") as out:
                out.write(proof)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("client", choices=("codex", "antigravity"))
    ap.add_argument("python")
    ap.add_argument("server")
    ap.add_argument("--env", action="append", default=[], metavar="KEY=VALUE")
    ap.add_argument("--config", type=Path, help="explicit configuration path")
    ap.add_argument("--remove", action="store_true")
    args = ap.parse_args()
    entry = {"command": args.python, "args": PYFLAGS + [args.server]}
    env = parse_env(args.env)
    if env:
        entry["env"] = env
    paths = [args.config.expanduser()] if args.config else list(
        client_paths(args.client, Path.home(), os.environ))
    if not paths:
        print(f"{args.client}: not detected; skipped")
        return 0
    failed = False
    for path in paths:
        try:
            changed = configure(path, entry, args.remove)
            print(f"{path}: {'updated' if changed else 'unchanged'}")
        except (OSError, ValueError) as exc:
            print(f"{path}: {exc}", file=sys.stderr)
            failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
