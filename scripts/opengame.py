#!/usr/bin/env python3
"""MAGA (Make Any Game Advanced, formerly OpenGame) unified CLI.

Subcommands:
  setup    Install the self-contained CLI + skill bundle for coding agent clients
  update   Re-sync installations that MAGA already manages
  uninstall  Remove only what MAGA installed
  doctor   Inspect local game-dev toolchain & report readiness per target profile
  choices  Display the 7 core user decision matrices & tradeoffs (incl. WebGL vs WebGPU, OSM World, Multi-View i2i, Optimization)
  route    Recommend optimal stack, tradeoffs, and copy-pasteable init command
  init     Scaffold Design IR + runnable target-specific starter code (+ optimization runtime modules)
  lint     Run deterministic 5-gate + starter integrity pre-ship linter
  verify   Run the headless browser check, play the game briefly and write qa/visual-report.json
  playtest Alias of verify
  recipe   Print a copy-paste game-quality recipe with concrete numbers
  test     Run full MAGA self-test & regression suite
"""

from __future__ import annotations

import argparse
import ast
import contextlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import warnings as python_warnings
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import init_game
import opengame_lint
import opengame_verify
import route_stack

ROOT_DIR = SCRIPTS_DIR.parent
VERSION = "1.4.0"

SUPPORTED_CLIENTS = ("claude_code", "codex", "cursor", "antigravity", "gemini_cli", "opencode")
BUNDLE_ENTRIES = (
    "SKILL.md",
    "SKILL.ko.md",
    "LICENSE",
    "bin",
    "scripts",
    "profiles",
    "templates",
    "references",
    "adapters",
)
# Files an installed bundle needs before the CLI and the skill can work at all.
REQUIRED_BUNDLE_FILES = (
    "SKILL.md",
    "bin/maga",
    "bin/opengame",
    "scripts/opengame.py",
    "scripts/init_game.py",
    "scripts/opengame_lint.py",
    "scripts/opengame_verify.py",
    "scripts/route_stack.py",
    "scripts/starter_templates.py",
    "scripts/cdp_probe.mjs",
    "profiles/threejs-webgl.json",
)
# Python files that must also parse, because a truncated or damaged copy still exists and is not empty.
RUNTIME_PYTHON_FILES = (
    "scripts/opengame.py",
    "scripts/opengame_lint.py",
    "scripts/opengame_verify.py",
    "scripts/init_game.py",
    "scripts/route_stack.py",
    "scripts/starter_templates.py",
)
MANAGED_MARKER = ".maga-managed.json"
MANAGED_BY = "maga"
# Installs made before the rename use their own names and marker. MAGA reports them and never deletes them.
LEGACY_NAME = "opengame"
LEGACY_MARKER = ".opengame-managed.json"


class CliError(Exception):
    """An expected failure, reported as one message (or one JSON object) without a traceback."""

    def __init__(
        self,
        message: str,
        code: str = "ERROR",
        exit_code: int = 1,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.exit_code = exit_code
        self.details = details or {}


# ---------------------------------------------------------------------------
# 0. Setup / Update / Uninstall — managed, self-contained installation
# ---------------------------------------------------------------------------
def resolve_client_skill_dir(client: str) -> Path:
    home = Path.home()
    if client == "claude_code":
        base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or (home / ".claude"))
        return base / "skills" / "maga"
    if client in ("codex", "cursor", "opencode"):
        return home / ".agents" / "skills" / "maga"
    if client == "gemini_cli":
        base = Path(os.environ.get("GEMINI_CLI_HOME") or home)
        return base / ".agents" / "skills" / "maga"
    if client == "antigravity":
        return home / ".gemini" / "config" / "skills" / "maga"
    raise ValueError(f"Unsupported client '{client}'. Expected one of: {', '.join(SUPPORTED_CLIENTS)} or 'all'")


def resolve_runtime_dir() -> Path:
    """Stable per-user home of the CLI, independent of where MAGA was installed from."""
    data_home = os.environ.get("XDG_DATA_HOME") or ""
    # The XDG spec says relative values must be ignored.
    base = Path(data_home) if os.path.isabs(data_home) else Path.home() / ".local" / "share"
    return base / "maga"


def resolve_bin_link() -> Path:
    return Path.home() / ".local" / "bin" / "maga"


def _same_path(a: Path, b: Path) -> bool:
    return os.path.realpath(str(a)) == os.path.realpath(str(b))


def read_managed_marker(path: Path) -> Optional[Dict[str, Any]]:
    """Return the ownership marker, or None when MAGA did not create this directory."""
    marker = path / MANAGED_MARKER
    if os.path.islink(str(path)) or os.path.islink(str(marker)) or not os.path.isfile(str(marker)):
        return None
    try:
        data = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("managedBy") != MANAGED_BY:
        return None
    return data


def _marker_clients(marker: Optional[Dict[str, Any]]) -> List[str]:
    clients = (marker or {}).get("clients")
    return [c for c in clients if c in SUPPORTED_CLIENTS] if isinstance(clients, list) else []


def _path_state(path: Path) -> str:
    """absent | managed | source (the running copy itself, not marked) | unmanaged"""
    if not os.path.lexists(str(path)):
        return "absent"
    if read_managed_marker(path) is not None:
        return "managed"
    if _same_path(path, ROOT_DIR):
        return "source"
    return "unmanaged"


def _link_runtime_root(link: Path) -> Optional[Path]:
    """Directory that <root>/bin/maga belongs to when link is a symlink of that shape."""
    if not os.path.islink(str(link)):
        return None
    target = Path(os.path.normpath(os.path.join(str(link.parent), os.readlink(str(link)))))
    if target.name != "maga" or target.parent.name != "bin":
        return None
    return target.parent.parent


def _bin_link_state(link: Path, runtime_dir: Path) -> str:
    """absent | managed | unmanaged"""
    if not os.path.lexists(str(link)):
        return "absent"
    root = _link_runtime_root(link)
    if root is not None:
        if _same_path(root, runtime_dir):
            return "managed"
        # Covers an install made while XDG_DATA_HOME pointed somewhere else.
        if (read_managed_marker(root) or {}).get("kind") == "runtime":
            return "managed"
    return "unmanaged"


def missing_bundle_files(path: Path) -> List[str]:
    expected = list(REQUIRED_BUNDLE_FILES)
    expected += [f"profiles/{pid}.json" for pid in TARGET_REQUIREMENTS if f"profiles/{pid}.json" not in expected]
    # An empty file is as broken as a missing one (interrupted copy, full disk)
    missing = [rel for rel in expected if not os.path.isfile(str(path / rel)) or os.path.getsize(str(path / rel)) == 0]
    for rel in ("bin/maga", "bin/opengame"):
        if rel not in missing and not os.access(str(path / rel), os.X_OK):
            missing.append(f"{rel} (not executable)")
    return missing


def invalid_bundle_files(path: Path) -> List[str]:
    """Runtime Python files that exist but do not parse. Missing files belong to missing_bundle_files()."""
    invalid: List[str] = []
    for rel in RUNTIME_PYTHON_FILES:
        try:
            source = (path / rel).read_bytes()
        except OSError:
            continue
        try:
            with python_warnings.catch_warnings():
                python_warnings.simplefilter("ignore")
                ast.parse(source, filename=rel)
        except (SyntaxError, ValueError) as exc:  # ValueError covers null bytes
            line = getattr(exc, "lineno", None)
            invalid.append(f"{rel} (syntax error{f' at line {line}' if line else ''})")
    return invalid


def _clients_for(client: str) -> List[str]:
    return list(SUPPORTED_CLIENTS) if client == "all" else [client]


def _skill_dir_groups(client: str) -> List[Tuple[Path, List[str]]]:
    """Unique skill directories with the clients that read each one."""
    groups: Dict[str, Tuple[Path, List[str]]] = {}
    for cid in _clients_for(client):
        dest = resolve_client_skill_dir(cid)
        key = os.path.join(os.path.realpath(str(dest.parent)), dest.name)
        groups.setdefault(key, (dest, []))[1].append(cid)
    return list(groups.values())


def inspect_client_registrations(client_filter: Optional[str] = None) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for cid in _clients_for(client_filter or "all"):
        dest = resolve_client_skill_dir(cid)
        present = os.path.lexists(str(dest))
        missing = missing_bundle_files(dest) if present else []
        invalid = invalid_bundle_files(dest) if present else []
        marker = read_managed_marker(dest)
        status = "NOT_INSTALLED" if not present else ("CORRUPT" if missing or invalid else "INSTALLED")
        rows.append(
            {
                "client": cid,
                "skillDir": str(dest),
                "status": status,
                "skillFileExists": os.path.isfile(str(dest / "SKILL.md")),
                "runtimeCliExists": os.path.isfile(str(dest / "bin" / "maga")),
                "managed": marker is not None,
                "installedVersion": (marker or {}).get("version"),
                "missing": missing,
                "invalid": invalid,
            }
        )
    return rows


def inspect_runtime() -> Dict[str, Any]:
    runtime_dir = resolve_runtime_dir()
    link = resolve_bin_link()
    present = os.path.lexists(str(runtime_dir))
    missing = missing_bundle_files(runtime_dir) if present else []
    invalid = invalid_bundle_files(runtime_dir) if present else []
    marker = read_managed_marker(runtime_dir)
    link_state = _bin_link_state(link, runtime_dir)
    if link_state == "managed" and not os.path.exists(str(link)):
        link_state = "broken"
    return {
        "path": str(runtime_dir),
        "status": "NOT_INSTALLED" if not present else ("CORRUPT" if missing or invalid else "INSTALLED"),
        "managed": marker is not None,
        "installedVersion": (marker or {}).get("version"),
        "missing": missing,
        "invalid": invalid,
        "binLink": str(link),
        "binLinkState": link_state,
        # False only after `setup --no-bin`, where a missing command is the user's choice
        "binLinkExpected": (marker or {}).get("binLink") is not False,
    }


def _damage_note(row: Dict[str, Any]) -> str:
    """' (missing: a; damaged: b)' for a runtime or client row, or an empty string when its files are intact."""
    parts = [f"{label}: {', '.join(row[key])}" for key, label in (("missing", "missing"), ("invalid", "damaged")) if row[key]]
    return f" ({'; '.join(parts)})" if parts else ""


def find_legacy_installs() -> List[str]:
    """Folders that OpenGame (the name before 1.4.0) installed and still manages. Read-only lookup."""
    candidates = [resolve_runtime_dir().with_name(LEGACY_NAME)]
    candidates += [dest.with_name(LEGACY_NAME) for dest, _ in _skill_dir_groups("all")]
    found: List[str] = []
    for path in candidates:
        try:
            data = json.loads((path / LEGACY_MARKER).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and data.get("managedBy") == LEGACY_NAME:
            found.append(str(path))
    return found


def _legacy_warnings() -> List[str]:
    legacy = find_legacy_installs()
    if not legacy:
        return []
    old_cli = resolve_runtime_dir().with_name(LEGACY_NAME) / "bin" / LEGACY_NAME
    if old_cli.is_file():
        how = f"Remove it with: {old_cli} uninstall --client all --yes"
    else:
        how = "Delete these folders if you no longer need them."
    return [f"An install from before the rename to MAGA is still present at {', '.join(legacy)}. {how}"]


def find_runtime_problems(runtime: Dict[str, Any]) -> List[str]:
    """Reasons why the shared runtime or the maga command would not work. Empty when both are intact."""
    problems: List[str] = []
    if runtime["status"] != "INSTALLED":
        problems.append(f"shared runtime is {runtime['status']} at {runtime['path']}{_damage_note(runtime)}")
    link_state = runtime["binLinkState"]
    if link_state == "broken" or (link_state != "managed" and runtime["binLinkExpected"]):
        detail = {
            "absent": "is missing",
            "broken": "points to a file that does not exist",
        }.get(link_state, "is not a link to the MAGA runtime")
        problems.append(f"command {runtime['binLink']} {detail}")
    return problems


def _plan_destination(path: Path, force: bool, backup: bool) -> Dict[str, Any]:
    state = _path_state(path)
    marker = read_managed_marker(path)
    if state != "absent" and _same_path(path, ROOT_DIR):
        action = "keep"
    elif state == "absent":
        action = "install"
    elif state == "managed":
        action = "replace"
    else:
        action = "overwrite" if force else "refuse"
    row: Dict[str, Any] = {"state": state, "action": action, "previousVersion": (marker or {}).get("version")}
    if action == "overwrite" and not os.path.islink(str(path)):
        source = os.path.realpath(str(ROOT_DIR))
        if source.startswith(os.path.realpath(str(path)) + os.sep):
            row["action"] = "refuse"
            row["reason"] = "It contains the MAGA copy that is running this command, so it cannot be replaced."
    if row["action"] == "refuse":
        row.setdefault("reason", "It already exists and was not created by MAGA.")
    elif backup and row["action"] in ("replace", "overwrite"):
        row["backup"] = True
    return row


def _collect_conflicts(plan: Dict[str, Any]) -> List[Dict[str, str]]:
    conflicts: List[Dict[str, str]] = []
    for kind, path_key, row in (
        [("runtime", "path", plan["runtime"])]
        + [("skill", "skillDir", t) for t in plan["targets"]]
        + [("bin", "path", plan["binLink"])]
    ):
        if row.get("action") == "refuse":
            conflicts.append({"kind": kind, "path": row[path_key], "reason": row["reason"]})
    return conflicts


def plan_setup(client: str, install_bin: bool = True, force: bool = False, backup: bool = False) -> Dict[str, Any]:
    entries = [e for e in BUNDLE_ENTRIES if (ROOT_DIR / e).exists()]
    targets: List[Dict[str, Any]] = []
    for dest, mapped_clients in _skill_dir_groups(client):
        targets.append(
            {
                "clients": mapped_clients,
                "skillDir": str(dest),
                **_plan_destination(dest, force, backup),
                "entries": entries,
            }
        )

    runtime_dir = resolve_runtime_dir()
    link = resolve_bin_link()
    bin_info: Dict[str, Any] = {
        "enabled": install_bin,
        "path": str(link),
        "target": str(runtime_dir / "bin" / "maga"),
        "exists": os.path.lexists(str(link)),
        "state": _bin_link_state(link, runtime_dir),
    }
    if not install_bin:
        bin_info["action"] = "skip"
    elif bin_info["state"] == "unmanaged" and not force:
        bin_info["action"] = "refuse"
        bin_info["reason"] = "It already exists and does not link into MAGA's managed directory."
    else:
        bin_info["action"] = "link"
        if backup and bin_info["state"] == "unmanaged":
            bin_info["backup"] = True

    plan: Dict[str, Any] = {
        "command": "setup",
        "version": VERSION,
        "sourceRoot": str(ROOT_DIR),
        "client": client,
        "mcpServers": None,
        "note": "MAGA installs a self-contained skill + CLI bundle (no MCP server registration required).",
        "runtime": {"path": str(runtime_dir), **_plan_destination(runtime_dir, force, backup)},
        "targets": targets,
        "binLink": bin_info,
        "warnings": _legacy_warnings(),
    }
    plan["conflicts"] = _collect_conflicts(plan)
    return plan


def plan_update(client: str) -> Dict[str, Any]:
    """Re-sync installations that MAGA already manages. Never creates a new client registration."""
    plan = plan_setup(client)
    plan["command"] = "update"
    installed = False
    for tgt in plan["targets"]:
        if tgt["state"] in ("managed", "source"):
            installed = True
        elif client == "all":
            tgt["action"] = "skip"
            tgt["reason"] = "Not installed." if tgt["state"] == "absent" else "Not created by MAGA."
            if tgt["state"] == "unmanaged":
                plan["warnings"].append(f"Left {tgt['skillDir']} unchanged because MAGA did not create it.")
        elif tgt["state"] == "absent":
            raise CliError(
                f"MAGA is not installed for '{client}' ({tgt['skillDir']}). "
                f"Run: maga setup --client {client} --yes",
                code="NOT_INSTALLED",
            )
    if client == "all" and not installed and plan["runtime"]["state"] != "managed":
        raise CliError(
            " ".join(["No managed MAGA installation was found. Run: maga setup --client <client> --yes"] + _legacy_warnings()),
            code="NOT_INSTALLED",
        )

    # Respect an earlier --no-bin choice and never take over someone else's command.
    if plan["binLink"]["state"] != "managed":
        plan["binLink"]["action"] = "skip"
        plan["binLink"].pop("reason", None)
    if plan["runtime"]["action"] == "keep":
        plan["warnings"].append(
            f"This command is running from the installed copy (v{VERSION}), so it only re-syncs client skill folders. "
            "To get a newer release, run install.sh again or run update from a newer checkout."
        )
    plan["conflicts"] = _collect_conflicts(plan)
    return plan


def plan_uninstall(client: str, purge_runtime: bool = False) -> Dict[str, Any]:
    targets: List[Dict[str, Any]] = []
    conflicts: List[Dict[str, str]] = []
    warnings: List[str] = []
    removed_keys = set()
    for dest, mapped_clients in _skill_dir_groups(client):
        marker = read_managed_marker(dest)
        row: Dict[str, Any] = {
            "clients": mapped_clients,
            "skillDir": str(dest),
            "state": _path_state(dest),
            "previousVersion": (marker or {}).get("version"),
        }
        if marker is not None:
            row["remainingClients"] = [c for c in _marker_clients(marker) if c not in mapped_clients]
            if row["remainingClients"]:
                row["action"] = "keep_shared"
                row["reason"] = "This folder is shared with " + ", ".join(row["remainingClients"]) + "."
            else:
                row["action"] = "remove"
                removed_keys.add(os.path.realpath(str(dest)))
        elif row["state"] == "absent":
            row["action"] = "skip"
            row["reason"] = "Not installed."
        else:
            row["reason"] = f"It has no valid {MANAGED_MARKER}, so MAGA will not delete it."
            if client == "all":
                row["action"] = "skip"
                warnings.append(f"Left {dest} in place because MAGA did not create it.")
            else:
                row["action"] = "refuse"
                conflicts.append({"kind": "skill", "path": str(dest), "reason": row["reason"]})
        targets.append(row)

    remaining = [
        str(dest)
        for dest, _ in _skill_dir_groups("all")
        if read_managed_marker(dest) is not None and os.path.realpath(str(dest)) not in removed_keys
    ]
    drop_runtime = purge_runtime or client == "all" or not remaining

    runtime_dir = resolve_runtime_dir()
    runtime_state = _path_state(runtime_dir)
    runtime: Dict[str, Any] = {"path": str(runtime_dir), "state": runtime_state}
    if runtime_state == "absent":
        runtime.update(action="skip", reason="Not installed.")
    elif runtime_state != "managed":
        runtime.update(action="skip", reason=f"It has no valid {MANAGED_MARKER}, so MAGA will not delete it.")
        warnings.append(f"Left {runtime_dir} in place because MAGA did not create it.")
    elif drop_runtime:
        runtime["action"] = "remove"
    else:
        runtime.update(action="keep", reason="Still used by: " + ", ".join(remaining))

    link = resolve_bin_link()
    link_root = _link_runtime_root(link)
    link_is_ours = link_root is not None and _same_path(link_root, runtime_dir) and runtime_state in ("managed", "absent")
    link_exists = os.path.lexists(str(link))
    bin_info: Dict[str, Any] = {
        "path": str(link),
        "state": "absent" if not link_exists else ("managed" if link_is_ours else "unmanaged"),
    }
    if not link_exists:
        bin_info.update(action="skip", reason="Not installed.")
    elif not link_is_ours:
        bin_info.update(action="skip", reason="It does not link into MAGA's managed directory.")
        warnings.append(f"Left {link} in place because it does not link into MAGA's managed directory.")
    elif drop_runtime:
        bin_info["action"] = "remove"
    else:
        bin_info.update(action="keep", reason="The installed runtime is still in use.")

    return {
        "command": "uninstall",
        "version": VERSION,
        "client": client,
        "runtime": runtime,
        "targets": targets,
        "binLink": bin_info,
        "conflicts": conflicts,
        "warnings": warnings,
    }


class _FileTransaction:
    """Prepare everything next to its destination, then rename into place. Undo every rename on failure."""

    def __init__(self) -> None:
        self._undo: List[Tuple[Callable[..., Any], Tuple[Any, ...]]] = []
        self._work_dirs: List[Path] = []

    def work_dir(self, dest: Path) -> Path:
        dest.parent.mkdir(parents=True, exist_ok=True)
        work = Path(tempfile.mkdtemp(prefix=".maga-tmp-", dir=str(dest.parent)))
        self._work_dirs.append(work)
        return work

    def move(self, src: Path, dst: Path) -> None:
        os.rename(str(src), str(dst))
        self._undo.append((os.rename, (str(dst), str(src))))

    def swap_in(self, prepared: Path, dest: Path, backup: bool) -> Optional[Path]:
        saved: Optional[Path] = None
        if os.path.lexists(str(dest)):
            saved = _backup_path(dest) if backup else prepared.parent / "previous"
            self.move(dest, saved)
        self.move(prepared, dest)
        return saved if backup else None

    def rollback(self) -> List[str]:
        failures: List[str] = []
        for func, args in reversed(self._undo):
            try:
                func(*args)
            except OSError as exc:
                failures.append(f"could not restore {args[1]} from {args[0]}: {exc.strerror or exc}")
        self._undo = []
        return failures

    def clean(self) -> List[str]:
        leftovers: List[str] = []
        for work in self._work_dirs:
            shutil.rmtree(str(work), ignore_errors=True)
            if os.path.lexists(str(work)):
                leftovers.append(str(work))
        self._work_dirs = []
        return leftovers

    def run(self, steps: Callable[["_FileTransaction"], None]) -> List[str]:
        try:
            steps(self)
        except BaseException as exc:
            failures = self.rollback()
            if failures:
                # Keep the work directories, because they may hold the only copy of the previous files.
                raise CliError(
                    f"{_describe_exception(exc)} Automatic restore was incomplete: " + "; ".join(failures),
                    code="RESTORE_INCOMPLETE",
                    details={"restoreFailures": failures},
                ) from exc
            self.clean()
            if isinstance(exc, OSError):
                raise CliError(
                    f"{_describe_exception(exc)} Nothing was changed.",
                    code=_error_code(exc),
                    details={"path": str(exc.filename)} if exc.filename else {},
                ) from exc
            raise
        return [f"Could not delete temporary folder {path}. It is safe to remove by hand." for path in self.clean()]


def _backup_path(dest: Path) -> Path:
    base = f"{dest}.bak.{time.strftime('%Y%m%d%H%M%S')}"
    candidate, counter = base, 1
    while os.path.lexists(candidate):
        candidate, counter = f"{base}.{counter}", counter + 1
    return Path(candidate)


def _write_marker(directory: Path, kind: str, clients: List[str], bin_link: Optional[bool] = None) -> None:
    payload: Dict[str, Any] = {
        "managedBy": MANAGED_BY,
        "kind": kind,
        "version": VERSION,
        "installedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "clients": clients,
    }
    if bin_link is not None:
        payload["binLink"] = bin_link
    temp = directory / (MANAGED_MARKER + ".tmp")
    temp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    os.replace(str(temp), str(directory / MANAGED_MARKER))


def _stage_bundle(work: Path, kind: str, clients: List[str], bin_link: Optional[bool] = None) -> Path:
    staged = work / "bundle"
    staged.mkdir()
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store", "node_modules")
    for entry in BUNDLE_ENTRIES:
        src = ROOT_DIR / entry
        if src.is_dir():
            shutil.copytree(str(src), str(staged / entry), ignore=ignore)
        elif src.is_file():
            shutil.copy2(str(src), str(staged / entry))
    for name in ("maga", "opengame"):
        cli = staged / "bin" / name
        if cli.is_file():
            os.chmod(str(cli), 0o755)
    invalid = invalid_bundle_files(staged)
    if invalid:
        raise CliError(
            f"The MAGA copy at {ROOT_DIR} is damaged: {', '.join(invalid)}. Nothing was installed.",
            code="SOURCE_DAMAGED",
            details={"invalid": invalid},
        )
    missing = missing_bundle_files(staged)
    if missing:
        raise CliError(
            f"The MAGA copy at {ROOT_DIR} is incomplete. Missing: {', '.join(missing)}. Nothing was installed.",
            code="SOURCE_INCOMPLETE",
            details={"missing": missing},
        )
    _write_marker(staged, kind, clients, bin_link)
    return staged


def _raise_on_conflicts(plan: Dict[str, Any]) -> None:
    conflicts = plan["conflicts"]
    if not conflicts:
        return
    lines = ["Nothing was changed, because these paths do not belong to MAGA:"]
    lines += [f"  - {c['path']}: {c['reason']}" for c in conflicts]
    if plan["command"] == "setup":
        lines.append("Move them yourself, or re-run with --force --backup to keep a copy (--force alone deletes them).")
        if any(c["kind"] == "bin" for c in conflicts):
            lines.append("Use --no-bin to leave the existing maga command alone.")
    elif plan["command"] == "update":
        lines.append("Run maga setup with --force --backup if you want MAGA to take over these paths.")
    else:
        lines.append("Delete them yourself if you no longer need them.")
    raise CliError("\n".join(lines), code="UNMANAGED_PATH", details={"conflicts": conflicts})


def apply_install(plan: Dict[str, Any]) -> Dict[str, Any]:
    """Apply a setup or update plan. All-or-nothing across every destination."""
    _raise_on_conflicts(plan)
    result: Dict[str, Any] = {
        **plan,
        "runtime": dict(plan["runtime"]),
        "targets": [dict(t) for t in plan["targets"]],
        "binLink": dict(plan["binLink"]),
    }
    is_setup = plan["command"] == "setup"
    jobs: List[Tuple[Dict[str, Any], Path, str, List[str]]] = [
        (result["runtime"], Path(result["runtime"]["path"]), "runtime", [])
    ]
    for tgt in result["targets"]:
        dest = Path(tgt["skillDir"])
        known = _marker_clients(read_managed_marker(dest))
        clients = known + [c for c in tgt["clients"] if c not in known] if (is_setup or not known) else known
        jobs.append((tgt, dest, "skill", clients))
    if is_setup:
        bin_link = bool(plan["binLink"]["enabled"])
    else:  # update keeps the choice made at setup time
        bin_link = (read_managed_marker(Path(plan["runtime"]["path"])) or {}).get("binLink") is not False

    def steps(tx: _FileTransaction) -> None:
        staged: List[Tuple[Dict[str, Any], Path, Path]] = []
        for row, dest, kind, clients in jobs:
            if row["action"] in ("install", "replace", "overwrite"):
                bundle = _stage_bundle(tx.work_dir(dest), kind, clients, bin_link if kind == "runtime" else None)
                staged.append((row, bundle, dest))
        link = result["binLink"]
        if link["action"] == "link":
            link_path = Path(link["path"])
            prepared_link = tx.work_dir(link_path) / "link"
            os.symlink(link["target"], str(prepared_link))

        for row, prepared, dest in staged:
            saved = tx.swap_in(prepared, dest, bool(row.get("backup")))
            if saved is not None:
                row["backupPath"] = str(saved)
            row["result"] = "installed"
        if link["action"] == "link":
            saved = tx.swap_in(prepared_link, link_path, bool(link.get("backup")))
            if saved is not None:
                link["backupPath"] = str(saved)
            link["result"] = "linked"
        for row, dest, kind, clients in jobs:
            if row["action"] == "keep":
                row["result"] = "skipped_same_path"
                marker = read_managed_marker(dest)
                # An unmarked source checkout stays unmarked, so uninstall can never delete it.
                if marker is not None and kind == "skill" and _marker_clients(marker) != clients:
                    _write_marker(dest, kind, clients)
            else:
                row.setdefault("result", "skipped")
        link.setdefault("result", "skipped")

    result["warnings"] = plan["warnings"] + _FileTransaction().run(steps)
    result["applied"] = True
    if result["binLink"]["result"] == "linked":
        found = shutil.which("maga")
        if found is None:
            result["warnings"].append(f"{Path(result['binLink']['path']).parent} is not on your PATH. Add it to run maga.")
        elif not _same_path(Path(found), Path(result["binLink"]["path"])):
            result["warnings"].append(f"Another maga command comes first on your PATH: {found}")
    return result


def apply_uninstall(plan: Dict[str, Any]) -> Dict[str, Any]:
    _raise_on_conflicts(plan)
    result: Dict[str, Any] = {
        **plan,
        "runtime": dict(plan["runtime"]),
        "targets": [dict(t) for t in plan["targets"]],
        "binLink": dict(plan["binLink"]),
    }
    rows = [(result["binLink"], "path"), (result["runtime"], "path")] + [(t, "skillDir") for t in result["targets"]]

    def steps(tx: _FileTransaction) -> None:
        for row, key in rows:
            if row["action"] == "remove":
                path = Path(row[key])
                tx.move(path, tx.work_dir(path) / "removed")
                row["result"] = "removed"
            else:
                row["result"] = "kept" if row["action"].startswith("keep") else "skipped"
        for tgt in result["targets"]:
            dest = Path(tgt["skillDir"])
            if tgt["action"] == "keep_shared" and _marker_clients(read_managed_marker(dest)) != tgt["remainingClients"]:
                marker = {**(read_managed_marker(dest) or {}), "clients": tgt["remainingClients"]}
                temp = dest / (MANAGED_MARKER + ".tmp")
                temp.write_text(json.dumps(marker, indent=2) + "\n", encoding="utf-8")
                os.replace(str(temp), str(dest / MANAGED_MARKER))

    result["warnings"] = plan["warnings"] + _FileTransaction().run(steps)
    result["applied"] = True
    return result


# ---------------------------------------------------------------------------
# 1. Doctor — Local Game Production Ecosystem Diagnostic
# ---------------------------------------------------------------------------
TOOL_SPECS: List[Dict[str, Any]] = [
    {
        "id": "python3",
        "binaries": ["python3"],
        "versionArgs": ["--version"],
        "role": "MAGA CLI / Linter / Blender bpy",
        "targets": ["all"],
        "installHint": "brew install python3",
    },
    {
        "id": "node",
        "binaries": ["node"],
        "versionArgs": ["--version"],
        "role": "Web runtime / Vite / Three.js / Phaser 4 / Playwright",
        "targets": ["threejs-webgpu", "threejs-webgl", "phaser4", "cocos-creator"],
        "installHint": "brew install node",
    },
    {
        "id": "npm",
        "binaries": ["npm"],
        "versionArgs": ["--version"],
        "role": "Node package manager",
        "targets": ["threejs-webgpu", "threejs-webgl", "phaser4", "cocos-creator"],
        "installHint": "Bundled with Node.js",
    },
    {
        "id": "pnpm",
        "binaries": ["pnpm"],
        "versionArgs": ["--version"],
        "role": "Fast Node package manager (optional alt to npm)",
        "targets": ["threejs-webgpu", "threejs-webgl", "phaser4", "cocos-creator"],
        "installHint": "npm i -g pnpm",
    },
    {
        "id": "git",
        "binaries": ["git"],
        "versionArgs": ["--version"],
        "role": "Version control & CI workflow",
        "targets": ["all"],
        "installHint": "brew install git",
    },
    {
        "id": "blender",
        "binaries": ["blender", "/Applications/Blender.app/Contents/MacOS/Blender"],
        "versionArgs": ["--version"],
        "role": "3D mesh post-processing (weld/LOD/UV/bake/bpy)",
        "targets": ["threejs-webgpu", "threejs-webgl", "roblox", "godot4", "unity6", "unreal5"],
        "installHint": "brew install --cask blender",
    },
    {
        "id": "openmodeling",
        "binaries": [
            "openmodeling",
            str(Path.home() / "Developer" / "openmodeling" / "bin" / "openmodeling"),
        ],
        "versionArgs": ["--version"],
        "role": "Hybrid AI+procedural 3D asset batch factory",
        "targets": ["threejs-webgpu", "threejs-webgl", "roblox", "godot4", "unity6", "unreal5"],
        "installHint": "Install openmodeling CLI on PATH (see adapters/openmodeling.md)",
    },
    {
        "id": "godot",
        "binaries": ["godot", "godot4", "/Applications/Godot.app/Contents/MacOS/Godot"],
        "versionArgs": ["--version"],
        "role": "Godot 4 engine & --headless CI runner",
        "targets": ["godot4"],
        "installHint": "brew install --cask godot",
    },
    {
        "id": "rojo",
        "binaries": ["rojo"],
        "versionArgs": ["--version"],
        "role": "Roblox filesystem-to-Studio sync & build",
        "targets": ["roblox"],
        "installHint": "rokit add rojo-rbx/rojo",
    },
    {
        "id": "rokit",
        "binaries": ["rokit"],
        "versionArgs": ["--version"],
        "role": "Roblox toolchain version manager",
        "targets": ["roblox"],
        "installHint": "cargo install rokit (or github.com/rojo-rbx/rokit)",
    },
    {
        "id": "pesde",
        "binaries": ["pesde"],
        "versionArgs": ["--version"],
        "role": "Luau / Roblox package manager (Jecs/ProfileStore/Blink)",
        "targets": ["roblox"],
        "installHint": "rokit add pesde-pkg/pesde",
    },
    {
        "id": "lune",
        "binaries": ["lune"],
        "versionArgs": ["--version"],
        "role": "Headless Luau runtime for Roblox CI & tests",
        "targets": ["roblox"],
        "installHint": "rokit add lune-org/lune",
    },
    {
        "id": "gltf-transform",
        "binaries": ["gltf-transform"],
        "versionArgs": ["--version"],
        "role": "glTF Meshopt/KTX2/LOD packing CLI",
        "targets": ["threejs-webgpu", "threejs-webgl", "godot4", "unity6"],
        "installHint": "npm i -g @gltf-transform/cli",
    },
    {
        "id": "ktx",
        "binaries": ["ktx", "toktx"],
        "versionArgs": ["--version"],
        "role": "KTX2 (Basis Universal ETC1S/UASTC) texture encoder",
        "targets": ["threejs-webgpu", "threejs-webgl", "godot4", "unity6"],
        "installHint": "brew install ktx-software",
    },
    {
        "id": "playwright",
        "binaries": ["playwright"],
        "versionArgs": ["--version"],
        "role": "Browser E2E & WebGPU/WebGL/Phaser 4 runtime QA harness",
        "targets": ["threejs-webgpu", "threejs-webgl", "phaser4", "defold"],
        "installHint": "npm i -D @playwright/test && npx playwright install",
    },
    {
        "id": "inklecate",
        "binaries": ["inklecate"],
        "versionArgs": [],
        "role": "Ink narrative compiler (.ink -> .ink.json)",
        "targets": ["threejs-webgpu", "threejs-webgl", "phaser4", "cocos-creator", "godot4", "unity6"],
        "installHint": "github.com/inkle/ink/releases",
    },
    {
        "id": "defold",
        "binaries": ["defold", "bob", "/Applications/Defold.app/Contents/MacOS/Defold"],
        "versionArgs": ["--version"],
        "role": "Defold engine / bob.jar headless HTML5 & mobile builder",
        "targets": ["defold"],
        "installHint": "defold.com/download (or bob.jar from github.com/defold/defold/releases)",
    },
    {
        "id": "renpy",
        "binaries": ["renpy", "renpy.sh", "/Applications/renpy/renpy.sh"],
        "versionArgs": ["--version"],
        "role": "Ren'Py 8 SDK & CLI linter (`renpy <dir> lint`)",
        "targets": ["renpy"],
        "installHint": "renpy.org/latest.html",
    },
    {
        "id": "ffmpeg",
        "binaries": ["ffmpeg"],
        "versionArgs": ["-version"],
        "role": "Audio loudnorm/OGG/Opus & Video H.264/VP9/Steam trailer encoder",
        "targets": ["all"],
        "installHint": "brew install ffmpeg",
    },
]

TARGET_REQUIREMENTS: Dict[str, Dict[str, Any]] = {
    "threejs-webgpu": {
        "required": ["python3", "node", "git"],
        "anyOf": [["npm", "pnpm"]],
        "optional": ["blender", "openmodeling", "gltf-transform", "ktx", "playwright", "inklecate"],
        "note": "WebGPU + WebGL2 fallback starter runs immediately with Node + npm/pnpm.",
    },
    "threejs-webgl": {
        "required": ["python3", "node", "git"],
        "anyOf": [["npm", "pnpm"]],
        "optional": ["blender", "openmodeling", "gltf-transform", "ktx", "playwright", "inklecate"],
        "note": "Portal/mobile WebGL2 starter runs immediately with Node + npm/pnpm.",
    },
    "phaser4": {
        "required": ["python3", "node", "git"],
        "anyOf": [["npm", "pnpm"]],
        "optional": ["playwright", "inklecate"],
        "note": "2D Web & portal Phaser 4 starter runs immediately with Node + npm/pnpm.",
    },
    "defold": {
        "required": ["python3", "git"],
        "anyOf": [],
        "optional": ["defold", "playwright", "blender"],
        "note": "Ultra-light <=2MB HTML5 portal Lua starter ready; open starter/ in Defold or build with bob.jar.",
    },
    "cocos-creator": {
        "required": ["python3", "node", "git"],
        "anyOf": [["npm", "pnpm"]],
        "optional": ["blender", "openmodeling", "gltf-transform", "inklecate"],
        "note": "Mini-app TypeScript starter ready; open starter/ in Cocos Creator 3.8+ for WeChat/Telegram/LINE export.",
    },
    "renpy": {
        "required": ["python3", "git"],
        "anyOf": [],
        "optional": ["renpy"],
        "note": "Visual novel .rpy starter ready; open starter/ in Ren'Py 8 Launcher or run `renpy starter lint`.",
    },
    "roblox": {
        "required": ["python3", "git", "rojo", "lune"],
        "anyOf": [],
        "optional": ["rokit", "pesde", "blender", "openmodeling"],
        "note": "Install rokit -> rojo/lune/pesde for full Git + headless Luau CI.",
    },
    "uefn": {
        "required": ["python3", "git"],
        "anyOf": [],
        "optional": ["blender", "openmodeling"],
        "note": "Design IR + Verse bootstrap ready; import starter/Content/open_game_bootstrap.verse in UEFN.",
    },
    "godot4": {
        "required": ["python3", "git", "godot"],
        "anyOf": [],
        "optional": ["blender", "openmodeling", "gltf-transform", "inklecate"],
        "note": "Install Godot 4.4+ CLI/app for --headless CI and Jolt physics runtime.",
    },
    "unity6": {
        "required": ["python3", "git"],
        "anyOf": [],
        "optional": ["blender", "openmodeling", "gltf-transform", "inklecate"],
        "note": "Design IR + C# starter ready; open starter/ in Unity 6 (6.6+ URP) Editor.",
    },
    "unreal5": {
        "required": ["python3", "git"],
        "anyOf": [],
        "optional": ["blender", "openmodeling"],
        "note": "Design IR + C++ constants ready; integrate starter/ in Unreal Engine 5.5+.",
    },
}


def _find_binary(candidates: List[str]) -> Optional[str]:
    for cand in candidates:
        if os.path.sep in cand:
            p = Path(cand)
            if p.exists() and os.access(p, os.X_OK):
                return str(p)
        else:
            found = shutil.which(cand)
            if found:
                return found
    return None


def _probe_version(binary_path: str, version_args: List[str]) -> str:
    if not version_args:
        return "installed"
    try:
        proc = subprocess.run(
            [binary_path] + version_args,
            capture_output=True,
            text=True,
            timeout=2.5,
            check=False,
        )
        raw = (proc.stdout or proc.stderr or "").strip()
        if not raw:
            return "installed"
        first_line = raw.splitlines()[0].strip()
        return first_line[:64]
    except Exception:
        return "installed"


def run_doctor(client: Optional[str] = None) -> Dict[str, Any]:
    tools: List[Dict[str, Any]] = []
    installed_map: Dict[str, bool] = {}

    for spec in TOOL_SPECS:
        found_path = _find_binary(spec["binaries"])
        installed = found_path is not None
        version = _probe_version(found_path, spec["versionArgs"]) if found_path else None
        installed_map[spec["id"]] = installed
        tools.append(
            {
                "id": spec["id"],
                "installed": installed,
                "status": "READY" if installed else "MISSING",
                "path": found_path,
                "version": version,
                "role": spec["role"],
                "targets": spec["targets"],
                "installHint": spec["installHint"],
            }
        )

    target_readiness: Dict[str, Dict[str, Any]] = {}
    for target_id, req in TARGET_REQUIREMENTS.items():
        missing_core = [t for t in req["required"] if not installed_map.get(t, False)]
        for group in req["anyOf"]:
            if not any(installed_map.get(t, False) for t in group):
                missing_core.append("/".join(group))
        present_opt = [t for t in req["optional"] if installed_map.get(t, False)]
        missing_opt = [t for t in req["optional"] if not installed_map.get(t, False)]

        if missing_core:
            status = "MISSING_CORE"
        elif missing_opt:
            status = "READY_CORE"
        else:
            status = "READY_FULL"

        target_readiness[target_id] = {
            "status": status,
            "coreReady": len(missing_core) == 0,
            "missingCore": missing_core,
            "optionalInstalled": present_opt,
            "optionalMissing": missing_opt,
            "note": req["note"],
        }

    installed_count = sum(1 for t in tools if t["installed"])

    # Optional cloud modeling / audio / voice API keys: check boolean presence ONLY (never read/store/print values)
    tripo_key_set = bool(os.environ.get("TRIPO_API_KEY", "").strip())
    meshy_key_set = bool(os.environ.get("MESHY_API_KEY", "").strip())
    varco_key_set = bool(os.environ.get("VARCO_API_KEY", "").strip())
    elevenlabs_key_set = bool(os.environ.get("ELEVENLABS_API_KEY", "").strip())
    fish_key_set = bool(os.environ.get("FISH_API_KEY", "").strip())
    suno_key_set = bool(os.environ.get("SUNO_API_KEY", "").strip())
    xai_key_set = bool(os.environ.get("XAI_API_KEY", "").strip())
    postprocess_ready = installed_map.get("blender", False) or installed_map.get("gltf-transform", False)
    ffmpeg_ready = installed_map.get("ffmpeg", False)

    api_keys: Dict[str, Dict[str, Any]] = {
        "TRIPO_API_KEY": {
            "set": tripo_key_set,
            "status": "SET" if tripo_key_set else "UNSET",
        },
        "MESHY_API_KEY": {
            "set": meshy_key_set,
            "status": "SET" if meshy_key_set else "UNSET",
        },
        "VARCO_API_KEY": {
            "set": varco_key_set,
            "status": "SET" if varco_key_set else "UNSET",
        },
        "ELEVENLABS_API_KEY": {
            "set": elevenlabs_key_set,
            "status": "SET" if elevenlabs_key_set else "UNSET",
        },
        "FISH_API_KEY": {
            "set": fish_key_set,
            "status": "SET" if fish_key_set else "UNSET",
        },
        "SUNO_API_KEY": {
            "set": suno_key_set,
            "status": "SET" if suno_key_set else "UNSET",
        },
        "XAI_API_KEY": {
            "set": xai_key_set,
            "status": "SET" if xai_key_set else "UNSET",
        },
    }

    modeling_backends: Dict[str, Dict[str, Any]] = {
        "procedural": {
            "status": "READY",
            "localGpuRequired": False,
            "apiKeyEnv": None,
            "apiKeySet": None,
            "note": "No GPU or API key required (Manifold CSG / bpy / procedural code).",
        },
        "hybrid-openmodeling": {
            "status": "READY" if installed_map.get("openmodeling", False) else "OPTIONAL_MISSING",
            "localGpuRequired": True,
            "toolInstalled": installed_map.get("openmodeling", False),
            "apiKeyEnv": None,
            "apiKeySet": None,
            "note": "Local GPU batch factory (TRELLIS.2 MIT + SkinTokens + auto LOD/KTX2/Meshopt; API cost 0). TRELLIS.2 needs NVIDIA >=24GB VRAM, Linux verified (official Microsoft repo; lower-VRAM/Windows ports are community/unverified).",
        },
        "hybrid-tripo": {
            "status": "READY" if tripo_key_set else "UNSET",
            "localGpuRequired": False,
            "apiKeyEnv": "TRIPO_API_KEY",
            "apiKeySet": tripo_key_set,
            "postprocessToolsReady": postprocess_ready,
            "note": "Tripo API (no local GPU) + mandatory Blender/glTF-Transform post-processing.",
        },
        "hybrid-meshy": {
            "status": "READY" if meshy_key_set else "UNSET",
            "localGpuRequired": False,
            "apiKeyEnv": "MESHY_API_KEY",
            "apiKeySet": meshy_key_set,
            "postprocessToolsReady": postprocess_ready,
            "note": "Meshy API (no local GPU, fast gen/rig) + mandatory Blender/glTF-Transform post-processing.",
        },
        "manual-store": {
            "status": "READY",
            "localGpuRequired": False,
            "apiKeyEnv": None,
            "apiKeySet": None,
            "note": "Reuse-first free/open libraries (NVIDIA SimReady OpenUSD CC-BY-4.0, Epic Fab / Quixel Megascans, Poly Haven, Kenney/KayKit/Quaternius CC0, Mixamo) + Blender/Asset Store.",
        },
    }

    audio_backends: Dict[str, Dict[str, Any]] = {
        "procedural-audio": {
            "status": "READY",
            "localGpuRequired": False,
            "apiKeyEnv": None,
            "apiKeySet": None,
            "note": "Direct AI DSP composition (koreauni-gta style) + WebAudio/ZZFX/Tone.js (0 cost, KB-scale).",
        },
        "hybrid-varco": {
            "status": "READY" if varco_key_set else "UNSET",
            "localGpuRequired": False,
            "apiKeyEnv": "VARCO_API_KEY",
            "apiKeySet": varco_key_set,
            "ffmpegReady": ffmpeg_ready,
            "note": "NC AI VARCO Sound (multitrack BGM/SFX/foley/loop API, commercial perpetual rights) + FFmpeg loudnorm.",
        },
        "local-acestep": {
            "status": "READY" if ffmpeg_ready else "OPTIONAL_MISSING",
            "localGpuRequired": True,
            "apiKeyEnv": None,
            "apiKeySet": None,
            "ffmpegReady": ffmpeg_ready,
            "note": "Local GPU open-source BGM (e.g. ACE-Step MIT — search latest version) + procedural/VARCO SFX.",
        },
        "cloud-audio-api": {
            "status": "READY" if (suno_key_set or elevenlabs_key_set or fish_key_set or xai_key_set) else "UNSET",
            "localGpuRequired": False,
            "apiKeyEnv": "ELEVENLABS / FISH / XAI",
            "apiKeySet": bool(suno_key_set or elevenlabs_key_set or fish_key_set or xai_key_set),
            "ffmpegReady": ffmpeg_ready,
            "note": "Latest commercial audio services (Suno paid BGM · ElevenLabs · Fish Audio · Grok TTS; search latest models/terms).",
        },
        "open-discovery": {
            "status": "READY",
            "localGpuRequired": False,
            "apiKeyEnv": None,
            "apiKeySet": None,
            "ffmpegReady": ffmpeg_ready,
            "note": "Search & adopt latest open-source BGM/SFX/TTS (e.g. ACE-Step, Qwen-TTS, CosyVoice, Fish Audio open weights) verified by Gate E.",
        },
        "manual-daw-cc0": {
            "status": "READY",
            "localGpuRequired": False,
            "apiKeyEnv": None,
            "apiKeySet": None,
            "note": "Sonniss GDC royalty-free / Kenney / OpenGameArt / Freesound CC0 packs, DAW composition, FMOD/Wwise.",
        },
    }

    return {
        "version": VERSION,
        "platform": {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "python": platform.python_version(),
        },
        "summary": {
            "installed": installed_count,
            "missing": len(tools) - installed_count,
            "total": len(tools),
        },
        "magaOnPath": shutil.which("maga"),
        "opengameOnPath": shutil.which("opengame"),
        "legacyInstalls": find_legacy_installs(),
        "runtime": inspect_runtime(),
        "clientRegistrations": inspect_client_registrations(client),
        "tools": tools,
        "targetReadiness": target_readiness,
        "modelingBackends": modeling_backends,
        "audioBackends": audio_backends,
        "apiKeys": api_keys,
    }


def _print_doctor(report: Dict[str, Any]) -> None:
    plat = report["platform"]
    summ = report["summary"]
    print("=== MAGA Doctor — Toolchain & Target Readiness ===")
    print(
        f"Host: {plat['system']} {plat['release']} ({plat['machine']}) | "
        f"Python {plat['python']} | Tools: {summ['installed']}/{summ['total']} ready\n"
    )
    print(f"{'TOOL':<16} {'STATUS':<9} {'VERSION':<30} {'ROLE'}")
    print("-" * 92)
    for t in report["tools"]:
        ver = (t["version"] or "-")[:29]
        print(f"{t['id']:<16} {t['status']:<9} {ver:<30} {t['role']}")

    print("\nTarget Profile Readiness:")
    print(f"{'PROFILE':<16} {'STATUS':<14} {'MISSING CORE':<22} {'OPTIONAL READY'}")
    print("-" * 92)
    for pid, info in report["targetReadiness"].items():
        mcore = ", ".join(info["missingCore"]) if info["missingCore"] else "-"
        opt_ok = ", ".join(info["optionalInstalled"]) if info["optionalInstalled"] else "-"
        print(f"{pid:<16} {info['status']:<14} {mcore:<22} {opt_ok}")

    print("\nModeling Backends Readiness (Optional API keys checked as SET/UNSET only):")
    print(f"{'BACKEND':<22} {'STATUS':<17} {'API KEY':<22} {'NOTES'}")
    print("-" * 96)
    for bid, info in report["modelingBackends"].items():
        if info.get("apiKeyEnv"):
            key_state = "SET" if info.get("apiKeySet") else "UNSET"
            key_col = f"{info['apiKeyEnv']}={key_state}"
        else:
            key_col = "N/A (no API key)"
        print(f"{bid:<22} {info['status']:<17} {key_col:<22} {info['note']}")

    api_keys = report.get("apiKeys", {})
    if report.get("audioBackends"):
        print("\nAudio / BGM / Voice Backends Readiness:")
        print(f"{'BACKEND':<22} {'STATUS':<17} {'API KEY':<30} {'NOTES'}")
        print("-" * 104)
        for bid, info in report["audioBackends"].items():
            if info.get("apiKeyEnv"):
                key_state = "SET" if info.get("apiKeySet") else "UNSET"
                key_col = f"{info['apiKeyEnv'][:22]}={key_state}"
            else:
                key_col = "N/A (no API key)"
            print(f"{bid:<22} {info['status']:<17} {key_col:<30} {info['note']}")

    if api_keys:
        summary_pairs = ", ".join(f"{k}={v['status']}" for k, v in api_keys.items())
        print(f"  Optional Cloud API Keys: {summary_pairs} (values are never printed)")

    if report.get("clientRegistrations"):
        print("\nAgent Client Skill Registrations (maga setup --client <id> --yes):")
        print(f"{'CLIENT':<15} {'STATUS':<20} {'SKILL PATH'}")
        print("-" * 92)
        for row in report["clientRegistrations"]:
            print(f"{row['client']:<15} {row['status']:<20} {row['skillDir']}")
        runtime = report["runtime"]
        print(f"{'(runtime)':<15} {runtime['status']:<20} {runtime['path']}")
        print(f"{'(command)':<15} {runtime['binLinkState'].upper():<20} {runtime['binLink']}")
        for path in report.get("legacyInstalls") or []:
            print(f"{'(old name)':<15} {'OPENGAME < 1.4':<20} {path}")
        print(f"CLI on PATH: {report.get('magaOnPath') or 'NOT_FOUND (run ./install.sh or add ~/.local/bin to PATH)'}")

    missing_tools = [t for t in report["tools"] if not t["installed"]]
    if missing_tools:
        print("\nInstall hints for missing tools (only install what your target needs):")
        for t in missing_tools:
            print(f"  - {t['id']:<15}: {t['installHint']}")


# ---------------------------------------------------------------------------
# 2. Choices: core user decision matrices (English only)
# ---------------------------------------------------------------------------
CHOICES_DATA: Dict[str, Any] = {
    "web": {
        "title": "Choice 1-A: Web renderer head-to-head, WebGL (WebGL2) vs WebGPU",
        "recommendedRule": (
            "Poki/CrazyGames portals, viral mobile links and instant start -> threejs-webgl | "
            "Desktop-first 3D open worlds, compute shaders, TSL and heavy instancing -> threejs-webgpu"
        ),
        "comparison": [
            {
                "metric": "Browser support",
                "webgl": "99%+ (including older Android, Chromebooks and all iOS)",
                "webgpu": "About 85-90% (80.9% measured on Poki, 87.6% with compatibility mode)",
            },
            {
                "metric": "iPhone first frame",
                "webgl": "0.5-3.3s (Blitzwreck, measured on iPhone 15 Pro Max)",
                "webgpu": "6.9-13.5s (worst reported compileAsync: 93s)",
            },
            {
                "metric": "Portal size & drop-off",
                "webgl": "Fits Poki's <=5MB easily (2-3% drop-off per extra MB, 81% conversion when loading takes <4s)",
                "webgpu": "TSL/shaders plus WebGL2 fallback QA add cost (too much for ultra-light portals)",
            },
            {
                "metric": "Per-mesh CPU load",
                "webgl": "Low (stable)",
                "webgpu": "1.5-2.4x slower on CPU than WebGL with many individual meshes (Instanced/BatchedMesh required)",
            },
            {
                "metric": "Graphics & open world",
                "webgl": "No compute shaders, GLSL managed by hand",
                "webgpu": "Compute shaders, virtual shadow maps (0.1ms/1ms), one TSL codebase (WGSL+GLSL)",
            },
            {
                "metric": "Main risk",
                "webgl": "iOS Safari kills the tab at ~300MB VRAM -> KTX2 + FXAA + pixelRatio<=1.5",
                "webgpu": "Experimental. Objects can vanish in the WebGL2 fallback (Capybara case), so test it separately",
            },
        ],
    },
    "engine": {
        "title": "Choice 1: Renderers & engines, 11 targets compared (web 3D/2D, portal, mini-app, story, UGC, native)",
        "unity6Position": {
            "numberOneFor": [
                "Native iOS/Android app store releases",
                "Commercial SDKs for ads (AdMob/AppLovin/Unity Ads), in-app purchases (IAP) and analytics",
                "Certified console build pipelines (Switch/PS5/Xbox)",
                "Huge asset store & URP/HDRP team collaboration",
            ],
            "disadvantagedFor": [
                "Ultra-light web portal and mobile browser delivery (20-40MB+, iOS Safari OOM at ~300MB VRAM, disabled on CrazyGames iOS)",
                "Free, open-source headless Docker CI automation (floating license and seat tier overhead)",
            ],
        },
        "options": [
            {
                "id": "threejs-webgl",
                "label": "WebGL (Three.js WebGL2)",
                "pros": "99%+ support, 0.5-3.3s start on iPhone, fits Poki <=5MB, free (MIT), excellent AI/Playwright CI",
                "cons": "~300MB VRAM limit on iOS, no compute shaders",
                "bestFor": "3D portals (Poki/CrazyGames), viral mobile links, ultra-light 3D web games",
                "recommended": False,
            },
            {
                "id": "threejs-webgpu",
                "label": "WebGPU (Three.js TSL + WebGL2 fallback)",
                "pros": "Single-source TSL shaders, compute shaders, open-world streaming, free (MIT), excellent for AI coding",
                "cons": "85-90% support, 6.9-13.5s first frame on iPhone, experimental fallback needs QA",
                "bestFor": "Next-generation desktop 3D web games, open worlds, heavy instancing",
                "recommended": True,
                "recommendedTag": "RECOMMENDED for web 3D",
            },
            {
                "id": "phaser4",
                "label": "Phaser 4 (2D Web & Portal — Beam WebGL + Canvas2D)",
                "pros": "Single-draw-call Sprite/TilemapGPULayer, built-in 2D physics, audio and tilemaps, fits <=5MB portals, free (MIT)",
                "cons": "No 3D lighting or WebGPU. iOS VRAM spikes if sprites are not packed into atlases (<=2048px)",
                "bestFor": "2D platformers, roguelikes and top-down arcade games on the web or portals, fast prototyping",
                "recommended": True,
                "recommendedTag": "RECOMMENDED for web 2D",
            },
            {
                "id": "defold",
                "label": "Defold (ultra-light engine for HTML5 portals & mobile, 2D and light 3D)",
                "pros": "1-2MB HTML5 core (the only editor-based engine that fits Poki <=5MB), free with 0% royalties, bob.jar CLI CI",
                "cons": "Limited advanced 3D PBR/open world, weak static typing in Lua (Teal recommended), source-available and free but not OSI MIT",
                "bestFor": "Games made in a scene editor for Poki/CrazyGames HTML5 portals plus iOS/Android/Switch",
                "recommended": False,
            },
            {
                "id": "cocos-creator",
                "label": "Cocos Creator 3.8+ (messenger mini-apps & instant games)",
                "pros": "One-click WeChat, TikTok, LINE, Kakao and Telegram mini-app builds, industry-standard <=4MB main package + subpackages, TypeScript",
                "cons": "Mini-app WebView RAM (<=300MB) and remote bundle splitting are mandatory, weak Western console/AAA 3D ecosystem",
                "bestFor": "Messenger mini-apps (WeChat/Telegram/LINE/Kakao/Discord Activities) & instant games",
                "recommended": False,
            },
            {
                "id": "renpy",
                "label": "Ren'Py 8 (visual novel & interactive story engine)",
                "pros": "Fully text-based (.rpy) + Python 3 gives AI agents a very high success rate, free (MIT), built-in rollback, saves and localization, Steam/mobile/web",
                "cons": "Not suited to real-time physics, action or 3D exploration. Mutable variables must be declared with `default` for safe rollback",
                "bestFor": "Visual novels, mysteries, dating sims and text RPGs (pairs very well with the Quest DAG)",
                "recommended": False,
            },
            {
                "id": "roblox",
                "label": "Roblox (Rojo + Pesde + Lune + Server Authority)",
                "pros": "Built-in discovery traffic, free auto-scaling multiplayer, Studio MCP (34 tools), Server Authority",
                "cons": "No custom shaders, 20k tris and 4 bones per MeshPart, 600-800MB mobile RAM, platform lock-in",
                "bestFor": "Battlegrounds, tycoons, obbies and social multiplayer live services",
                "recommended": False,
            },
            {
                "id": "uefn",
                "label": "UEFN (Unreal Editor for Fortnite, Verse UGC platform)",
                "pros": "Built-in Fortnite traffic, free global crossplay, creator payouts, higher UE5 visual quality than Roblox",
                "cons": "Hard cap of 100,000 memory units per island, no custom C++ or external HTTP, limited open CLI/AI automation",
                "bestFor": "High-quality 3D shooter, action and party UGC islands (compare with Roblox by traffic platform)",
                "recommended": False,
            },
            {
                "id": "godot4",
                "label": "Godot 4 (4.4–4.6+ MIT + Jolt)",
                "pros": "0% royalties (MIT), built-in Jolt physics, Git-friendly text .tscn files, best-in-class --headless CI",
                "cons": "No C# web builds, 31.4MB median web build (weak for portals), consoles need third-party porting",
                "bestFor": "Open-source indie games on Steam/PC/mobile, AI-automated CI",
                "recommended": False,
            },
            {
                "id": "unity6",
                "label": "Unity 6 (6.6+ URP/HDRP)",
                "pros": "First choice for mobile app stores, ads/IAP SDKs, consoles and assets, with Unity-MCP/CLI 1.0",
                "cons": "20-40MB+ web builds risk iOS OOM, headless CI/seat-tier licensing, left-handed (LH) coordinates",
                "bestFor": "Commercial mobile app store games, simultaneous console launches, team projects",
                "recommended": False,
            },
            {
                "id": "unreal5",
                "label": "Unreal Engine 5 (Nanite + Lumen)",
                "pros": "Best photorealistic AAA graphics, World Partition, MetaSounds, Gauntlet QA",
                "cons": "Heavy C++/binary workflow (slow for solo and AI iteration), experimental 50-568MB web builds, 5% royalty (>$1M)",
                "bestFor": "Photorealistic AA/AAA cinematic games on PC and console",
                "recommended": False,
            },
        ],
    },
    "dimension": {
        "title": "Choice 2: Dimension & art style",
        "options": [
            {
                "id": "2d",
                "label": "2D (pixel/vector/visual novel/top-down and side view)",
                "pros": "Fastest to produce, tiny downloads, stable 60fps on every device",
                "cons": "Limited sense of 3D space and no free camera",
                "bestFor": "Phaser 4 (web) / Defold (portals) / Ren'Py 8 (story) / Godot 4 (Steam)",
                "recommended": False,
            },
            {
                "id": "2.5d",
                "label": "2.5D (isometric / HD-2D / narrow-FOV 3D)",
                "pros": "3D lighting and depth with the clear controls and readability of 2D",
                "cons": "Needs Z-sorting and wall occlusion design",
                "bestFor": "Three.js / PixiJS v8 / Godot 4 for action RPGs, simulations and strategy",
                "recommended": False,
            },
            {
                "id": "stylized-3d",
                "label": "Stylized 3D (low-poly, cel shading) [TOP RECOMMENDATION]",
                "pros": "Easy to keep consistent when mixing AI 3D with procedural assets, small files, good for 60fps",
                "cons": "Can look crude without clear direction for palette and proportions",
                "bestFor": "Default for solo and AI-made 3D games (Web/Roblox/Godot/Unity)",
                "recommended": True,
            },
            {
                "id": "realistic-3d",
                "label": "Realistic 3D (photoreal PBR, Nanite/Lumen)",
                "pros": "Strongest visual impact and AAA marketing appeal",
                "cons": "Asset cost, download size and heat grow quickly, uncanny valley, very hard to run on web/mobile",
                "bestFor": "Unreal 5 / Unity 6 HDRP for team-scale PC and console projects",
                "recommended": False,
            },
        ],
    },
    "modeling": {
        "title": "Choice 3: 5 supported modeling backends & the license firewall",
        "legacyAlias": "--modeling hybrid -> hybrid-openmodeling (kept for backward compatibility)",
        "reuseFirstRule": (
            "Don't build generic props, materials, HDRIs, locomotion rigs or SFX 0-to-100 from scratch: "
            "reuse free commercial-safe libraries first, normalize format/scale/budgets, unify style under one anchor, "
            "and spend custom or AI effort on your signature hero assets (references/03-modeling-hybrid-pipeline.md)."
        ),
        "freeAssetLibraries": [
            {
                "name": "NVIDIA SimReady Central (huggingface.co/datasets/nvidia/simready-assets)",
                "license": "CC-BY-4.0 (attribution required, multi-engine)",
                "note": "2,000+ ungated OpenUSD assets with USDPhysics (mass, collision, friction, joints); download selectively, import via Blender USD -> GLB, decimate heavy industrial meshes",
            },
            {
                "name": "Epic Games Fab: Quixel Megascans & Bi-Weekly Freebies (fab.com)",
                "license": "Fab Standard License (multi-engine; Personal <$100k / Pro >$100k)",
                "note": "~23k photoscanned Megascans free indefinitely + bi-weekly claim-and-keep packs; verify legacy Epic Content License packs (Paragon/Lyra) are not Unreal-only before exporting",
            },
            {
                "name": "Poly Haven & ambientCG",
                "license": "CC0 (public domain, any engine)",
                "note": "Photoreal HDRIs (for PMREM IBL), PBR texture sets and 3D props; downscale 4K-8K maps to profile VRAM limits",
            },
            {
                "name": "Kenney, KayKit, Quaternius & Poly Pizza",
                "license": "CC0 (Poly Pizza mixes CC0/CC-BY, check per model)",
                "note": "Low-poly modular 3D kits, characters, 2D sprites, UI packs and audio; ideal for <=5MB web portals",
            },
            {
                "name": "Adobe Mixamo",
                "license": "Free royalty-free commercial (cooked inside game; no standalone redistribution or AI training)",
                "note": "Bipedal humanoid auto-rigging and mocap animation library",
            },
            {
                "name": "Engine-ecosystem libraries (Godot Asset Library / Unity / Unreal)",
                "license": "Godot mostly MIT/CC0; watch engine locks on Unity/Unreal first-party packs",
                "note": "Never port Unity Companion License (Starter Assets) outside Unity or Epic Content License packs outside Unreal",
            },
        ],
        "licenseFirewall": [
            {
                "generator": "Hunyuan3D (2.0/2.1/2.5/3.0)",
                "policy": "CRITICAL BLOCK",
                "reason": "The Tencent Community License explicitly excludes use in South Korea (KR), the EU and the UK",
            },
            {
                "generator": "Roblox Cube 3D (v0.5 / cubepart)",
                "policy": "CRITICAL BLOCK (Commercial)",
                "reason": "CUBE3D Research-Only RAIL-MS, academic/research use only. No commercial bundling or shipping",
            },
            {
                "generator": "TripoSG code derived from FlashVDM",
                "policy": "CRITICAL BLOCK (Unaudited)",
                "reason": "Its FlashVDM-derived parts may carry Tencent's region-restricted license",
            },
        ],
        "options": [
            {
                "id": "procedural",
                "label": "procedural: pure code / procedural (Manifold CSG + bpy)",
                "localGpu": "Not needed",
                "apiCost": "Free",
                "autoPacking": "Built directly from light code/dimension JSON",
                "postprocessing": "Minimal (Meshopt/KTX2 optional)",
                "pros": "Ultra-light (KB to a few MB), dimensions and colliders match exactly, no GPU/API cost, endless variations",
                "cons": "Limited for finely sculpted organic characters and creatures",
                "bestFor": "Terrain, buildings, interiors, low-poly, ultra-light Poki <=5MB portals",
                "recommended": False,
            },
            {
                "id": "hybrid-openmodeling",
                "label": "hybrid-openmodeling: local-GPU openmodeling batch factory + procedural fallback [RECOMMENDED with a local GPU]",
                "localGpu": "Required: NVIDIA >=24GB VRAM, Linux verified (official Microsoft repo; lower-VRAM/Windows ports are community/unverified)",
                "apiCost": "Free (local open weights)",
                "autoPacking": "Built in (TRELLIS.2 MIT + SkinTokens + automatic LOD/KTX2/Meshopt)",
                "postprocessing": "Built into the batch pipeline",
                "pros": "No API cost, TRELLIS.2 (MIT) is safe for commercial use, automatic batch packing + procedural fallback",
                "cons": "Requires openmodeling. Running TRELLIS.2 locally requires NVIDIA >=24GB VRAM, Linux verified (official Microsoft repo; lower-VRAM/Windows ports are community/unverified)",
                "bestFor": "Free batch production of many assets on a local GPU (the old --modeling hybrid maps here)",
                "recommended": True,
            },
            {
                "id": "hybrid-tripo",
                "label": "hybrid-tripo: Tripo API + automatic post-processing + procedural fallback [RECOMMENDED without a GPU]",
                "localGpu": "Not needed (cloud API)",
                "apiCost": "Paid (TRIPO_API_KEY credits)",
                "autoPacking": "Through adapter scripts (adapters/tripo-meshy.md)",
                "postprocessing": "Required (weld/decimate/LOD/xatlas/KTX2/Meshopt)",
                "pros": "Fast organic 3D without a local GPU, the most used option in shipped web games (9/13)",
                "cons": "Raw meshes can be extremely dense (up to 1.46M tris) with mipmap bleeding, so cleanup is mandatory (blocked as CRITICAL unless postprocessed=true)",
                "bestFor": "Projects without a local GPU, or that need fast prototypes and hero assets",
                "recommended": True,
            },
            {
                "id": "hybrid-meshy",
                "label": "hybrid-meshy: Meshy API + automatic post-processing + procedural fallback [RECOMMENDED without a GPU and for fast rigging]",
                "localGpu": "Not needed (cloud API)",
                "apiCost": "Paid (MESHY_API_KEY credits)",
                "autoPacking": "Through adapter scripts (adapters/tripo-meshy.md)",
                "postprocessing": "Required (weld/decimate/LOD/xatlas/KTX2/Meshopt)",
                "pros": "Fast 3D generation, texturing and auto-rigging without a local GPU, mature commercial workflow",
                "cons": "Raw meshes need cleanup (UV/4 bones/LOD) (blocked as CRITICAL unless postprocessed=true)",
                "bestFor": "Projects without a local GPU that iterate quickly on characters and rigs",
                "recommended": True,
            },
            {
                "id": "manual-store",
                "label": "manual-store: reuse-first free/open libraries & handmade assets (NVIDIA SimReady / Fab Megascans / Poly Haven / Kenney / Quaternius / Mixamo / Blender)",
                "localGpu": "Not needed",
                "apiCost": "Free (CC0/CC-BY/Fab Standard) or asset price",
                "autoPacking": "Blender USD/FBX->GLB + glTF-Transform packing",
                "postprocessing": "Per-asset decimation, 4-bone/LOD, license & style unification",
                "pros": "Skips 0-to-100 grunt work with vetted topology, physics metadata, PBR maps and rigs; strong commercial quality",
                "cons": "Must verify attribution/engine-lock terms (Epic Content / Unity Companion), decimate heavy scans, and unify art direction",
                "bestFor": "Most projects for the 80% generic world (props, materials, HDRIs, rigs) plus custom/AI signature heroes",
                "recommended": True,
            },
        ],
    },
    "genre": {
        "title": "Choice 4: Genre & story <-> map topology",
        "options": [
            {
                "id": "open-world-action",
                "label": "GTA-style open world (open-world-action)",
                "topology": "open_world_landmark (128m chunks + BotW-style sightline landmarks)",
                "narrative": "Quest DAG + Facts DB + Rule DB",
                "bestFor": "threejs-webgpu, unreal5, unity6 (large scope, streaming required)",
            },
            {
                "id": "action-rpg",
                "label": "Action RPG (action-rpg)",
                "topology": "hub_and_spoke (hub town <-> branching dungeons)",
                "narrative": "Quest DAG + Ink/Yarn Spinner",
                "bestFor": "godot4, unity6, threejs-webgpu",
            },
            {
                "id": "metroidvania",
                "label": "Metroidvania (metroidvania)",
                "topology": "metroidvania (ability-gated loops + shortcuts)",
                "narrative": "Ability-Gate DAG + environmental storytelling",
                "bestFor": "phaser4 (web 2D), defold (portals), godot4 (Steam)",
            },
            {
                "id": "roguelike",
                "label": "Roguelike (roguelike)",
                "topology": "pcg_mission_space (seeded procedural room connections)",
                "narrative": "Seeded Run DAG + Hades-style priority dialogue queue",
                "bestFor": "phaser4 (web 2D), defold (portals), threejs-webgl, godot4, unity6",
            },
            {
                "id": "survival",
                "label": "Survival (survival)",
                "topology": "open_world_landmark (resource zones + bases + danger zones)",
                "narrative": "World State Facts + RimWorld-style AI Storyteller",
                "bestFor": "threejs-webgpu, godot4, unity6",
            },
            {
                "id": "simulation",
                "label": "Simulation / tycoon (simulation / tycoon)",
                "topology": "hub_and_spoke (economy expansion zones)",
                "narrative": "Event Queue + Systemic Facts / economy unlock graph",
                "bestFor": "phaser4, cocos-creator (mini-apps), roblox, godot4",
            },
            {
                "id": "visual-novel",
                "label": "Visual novel / interactive story (visual-novel)",
                "topology": "hub_and_spoke (scene branching graph + persistent Facts)",
                "narrative": "Quest DAG + Ren'Py 8 (.rpy) + Rollback-Safe Facts",
                "bestFor": "renpy (the standard for text stories on Steam, mobile and web)",
            },
            {
                "id": "ugc-social",
                "label": "UGC social / battlegrounds (battlegrounds / obby)",
                "topology": "open_world_landmark (arena) / linear (obby)",
                "narrative": "Combat frame data IR / checkpoint DAG + seasonal retention",
                "bestFor": "roblox (best AI/CLI automation) / uefn (UE5-class visuals, Fortnite traffic)",
            },
        ],
    },
    "physics": {
        "title": "Choice 5: Physics, game feel & safety guardrails",
        "options": [
            {
                "id": "bvh-light",
                "label": "Lightweight BVH physics (three-mesh-bvh + custom capsule/AABB)",
                "pros": "Tiny bundle, stable 60fps on mobile, easy to debug",
                "cons": "No complex vehicles, ragdolls or stacked rigid bodies",
                "bestFor": "Arcade, platformers, metroidvanias, roguelikes, portal web games",
                "recommended": False,
            },
            {
                "id": "rigid-body",
                "label": "Rigid-body physics (Rapier3D WASM / Godot Jolt / Unity PhysX / UE5 Chaos)",
                "pros": "Full support for vehicles, projectiles, destruction, realistic collisions and character controllers",
                "cons": "On iOS web, http:// disables JIT (https:// required), and the WASM memory budget needs managing",
                "bestFor": "GTA-style open worlds, FPS, survival, action RPGs",
                "recommended": True,
            },
            {
                "id": "roblox-server-authority",
                "label": "Roblox Server Authority (Prediction/Rollback + Spatial Query)",
                "pros": "Blocks speed hacks and damage/currency tampering at the source, automatic rollback",
                "cons": "Client prediction and server validation must be kept separate (do not use .Touched)",
                "bestFor": "Every Roblox multiplayer game",
                "recommended": False,
            },
        ],
        "defaultGuardrails": [
            "60Hz fixed timestep (FIXED_DT = 1/60) + dt <= 0.1s clamp",
            "Coyote time (80-150ms) + input buffer (65-130ms) + hitstop (35-150ms) + Trauma^2 shake",
            "Kill-plane + Boundary Wall + Unstuck Rescue (returns to the last safe ground)",
            "Save Atomicity + Input Debounce + automatic lint for Quest DAG softlocks and essential NPCs",
            "WebAudio latencyHint='interactive' initialized on the first gesture / idempotent Roblox ProfileStore + ProcessReceipt",
        ],
    },
    "world": {
        "title": "Choice 6: World source (world-source), fictional map vs procedural PCG vs real map (OSM + DEM)",
        "recommendedRule": (
            "Open worlds of real campuses, shopping districts or cities -> realworld-osm | "
            "Roguelikes and endless dungeons -> fictional-pcg | "
            "Small stages, metroidvanias and hub RPGs -> fictional-handcrafted"
        ),
        "options": [
            {
                "id": "fictional-handcrafted",
                "label": "fictional-handcrafted: handmade or template-based fictional map (default)",
                "pros": "Full control of pacing and sightlines, ultra-light bundle, ideal for small stages",
                "cons": "Hand-placing a vast real-city scale takes far more production time",
                "bestFor": "Small stages, metroidvanias, hub-and-spoke RPGs, visual novels",
                "recommended": False,
            },
            {
                "id": "fictional-pcg",
                "label": "fictional-pcg: procedural generation (WFC / BSP / Mission-Space Graph)",
                "pros": "Endless seeded replayability, automated level variation",
                "cons": "Needs varied modules to avoid monotony, and Mission-Space softlock checks",
                "bestFor": "Roguelikes, dungeon crawlers, endless survival",
                "recommended": False,
            },
            {
                "id": "realworld-osm",
                "label": "realworld-osm: world generated from real maps (OpenStreetMap + DEM elevation/TerrainGrid)",
                "pros": "Builds real roads, sidewalks, building footprints and POIs automatically on a 1:1 meter plane, strong realism and local viral appeal",
                "cons": "Requires matching 4m heightfield diagonals, slope flattening with slopes.json (<=12%), 13cm sidewalk offset raycasts, and an automatic audit for 0 buildings on roadways and road roughness <1cm",
                "bestFor": "GTA-style open worlds of real districts, campuses and cities, driving and delivery sims (pipeline proven in koreauni-gta)",
                "recommended": True,
            },
        ],
    },
    "multiview": {
        "title": "Step 2A-2C: i2i from real photos (no bare t2i slop) -> transparent 4-view turnaround -> 3D backend",
        "folderSpec": "assets/refs/<asset_id>/{source_photos/, front.png, left.png, right.png, back.png, sheet_meta.json}",
        "antiSlopGigoRule": (
            "Garbage in, garbage out: bare t2i without real photos bakes 3/4 perspective distortion, garbled text and fake studio textures "
            "straight into 3D slop. Always generate with i2i from real references in source_photos/ (generationMode='i2i', referenceGrounded=true, "
            "orthographic=true, transparentBackground=true). If one model produces slop, compare another image model right away."
        ),
        "imageModels": [
            {
                "id": "chatgpt-image",
                "label": "ChatGPT images (search for the latest OpenAI model first)",
                "strength": "Native transparent RGBA PNG + multi-reference i2i + strong structure and proportion accuracy (any run path)",
            },
            {
                "id": "google-flow",
                "label": "Google Flow / Nano Banana (search for the latest Google image/video model first)",
                "strength": "Keeps real photo texture and local signage detail (including Korean), and connects image -> video (i2v) (separate the alpha if the output is opaque)",
            },
            {
                "id": "grok-imagegen",
                "label": "Grok ImageGen (search for the latest xAI model first)",
                "strength": "Fast stylized and photoreal i2i alternatives for comparison (any run path)",
            },
            {
                "id": "higgsfield",
                "label": "Higgsfield (image i2i + cinematic camera i2v)",
                "strength": "Style-consistent i2i from existing photos or concept images, linked to camera-move i2v",
            },
            {
                "id": "china-image-models",
                "label": "Chinese image models (Seedream / Kling / Qwen-Image and others, search for the latest model first)",
                "strength": "Strong i2i quality and value for East Asian streets, Korean/Chinese/English signs, stylized characters and product photos",
            },
            {
                "id": "open-source-discovery",
                "label": "Open-source models, for example the FLUX and Qwen-Image families (search for the latest open-source model when you run it)",
                "strength": "Do not pin versions, tools or run paths. Search GitHub/HuggingFace for the latest open-source i2i/multi-view models when you run it",
            },
        ],
        "steps": [
            {
                "step": "Step 2A (collect real reference photos, no bare t2i)",
                "spec": "Collect site photos, street views or product shots of real landmarks, shops, props and characters in source_photos/ and confirm real dimensions (targetHeightMeters)",
            },
            {
                "step": "Step 2B (multi-model i2i from real photos -> transparent 90-degree 4-view turnaround)",
                "spec": "Pass source_photos/ as referenceImages and run i2i (generationMode='i2i', referenceGrounded=true, orthographic=true, transparentBackground=true, evenLighting=true). Leave small text as blank panels and composite decals later",
            },
            {
                "step": "Step 2C (3D backend routing & post-processing)",
                "spec": "openmodeling generate --input front.png --views left.png right.png back.png, or the Tripo/Meshy Multi-View API -> UV overlap <=0.05%, decal reprojection, KTX2+Meshopt post-processing + Gate 5 lint (blocks MULTIVIEW_T2I_SLOP_RISK)",
            },
        ],
        "failureChecks": [
            "Discard bare t2i slop immediately (nothing like the real object, fake droplets or plastic mockup textures, garbled small text) -> i2i from real photos + comparison with another model",
            "Reject 3/4 perspective distortion (high/low or tilted angles) -> force 90-degree orthographic views (orthographic=true)",
            "Check that sleeves, legs, waistlines and ground lines align across views (<=2%)",
            "Reject leftover opaque backgrounds, baked ground shadows and alpha halos",
            "Check that asymmetric patches and logos stay on the correct side in every view",
        ],
    },
    "optimization": {
        "title": "Stage 5: Production Optimization & Runtime QA (WebGPU core ported from koreauni-gta)",
        "referenceDoc": "references/11-production-optimization-stage.md",
        "cores": [
            {
                "id": "chunk-streaming-arrival",
                "label": "128m chunk streaming + velocity look-ahead (1.6s/36m) + atomic Arrival swap",
                "target": "0 floating signs or windows (single-frame swap once core ground/walls are ready, PATIENT=900f fallback)",
                "module": "starter/src/runtime/chunkStreamer.ts",
            },
            {
                "id": "shader-budget-queue",
                "label": "Shader compiles split to 3.5ms/frame + persistent pipeline cache",
                "target": "FIRST_DRAWS_MS=3.5ms, NEW_AT_ONCE=2, concurrent queue AT_ONCE=12, material cache kept for unloaded chunks",
                "module": "starter/src/runtime/shaderBudget.ts",
            },
            {
                "id": "upload-budget-spare",
                "label": "4MB/frame GPU upload cap + immediate CPU BufferAttribute release with spare()",
                "target": "SEND_BYTES=4MiB/f (24MiB behind a curtain), releasing CPU buffers right after upload cuts the JS heap from 3.3GB to 1.5GB",
                "module": "starter/src/runtime/chunkStreamer.ts",
            },
            {
                "id": "crowd-tier-lod",
                "label": "2-tier crowd (pose-texture InstancedMesh in 1 draw call <-> rigged 3D NPCs with 28m/31m hysteresis) + prop LOD + merged vehicle materials",
                "target": "Promote at 28m, demote at 31m (up to 8/16/24 slots), prop LOD at 14-20m / 85-135m, vehicle materials merged from 160 to 13",
                "module": "starter/src/runtime/crowdTier.ts",
            },
            {
                "id": "zero-alloc-and-qa",
                "label": "200-frame zero-allocation gate + Rapier soft-body workaround + WebAudio interactive + Playwright QA harness",
                "target": "Automatic checks from window.__GAME_DIAGNOSTICS__: frames, heap, rescued==0, long tasks (>100ms)",
                "module": "starter/qa/playwright-smoke.mjs",
            },
        ],
    },
    "audio": {
        "title": "Choice 7: Audio, music (BGM), sound effects (SFX) & voice (TTS), an open discovery guide",
        "referenceDoc": "references/12-audio-music-and-video-pipeline.md",
        "openDiscoveryRule": (
            "Do not pin versions, tools or run paths. To avoid outdated model names, always search for the newest model in each family, "
            "the newest open source (GitHub/HuggingFace) and current commercial terms when you run it. Only Gate E (license, revenue cap, FFmpeg normalization) is checked deterministically."
        ),
        "licenseFirewall": [
            {
                "generator": "Meta AudioGen / MusicGen (default audiocraft weights)",
                "policy": "CRITICAL BLOCK (Commercial)",
                "reason": "The code is MIT, but the pretrained weights are CC-BY-NC 4.0 (non-commercial) and cannot ship in a commercial game",
            },
            {
                "generator": "Udio (all plans) / Suno Free / VARCO Free",
                "policy": "CRITICAL BLOCK (Commercial)",
                "reason": "Udio is for personal non-commercial use and has disabled downloads. Suno and VARCO free tiers cannot ship commercially",
            },
            {
                "generator": "Non-commercial Fish Audio open weights (e.g. Fish S2 Pro)",
                "policy": "CRITICAL BLOCK (Commercial)",
                "reason": "Non-commercial weights without a separate commercial license. Search for a current commercial API or an MIT/Apache 2.0 open-source TTS instead",
            },
            {
                "generator": "Licenses with revenue caps or embedding limits (Stable Audio, Fish open weights, ElevenLabs Music, Strudel AGPL)",
                "policy": "WARNING (revenue cap/embedding limits)",
                "reason": "Check the current terms for revenue limits, attribution duties and the ban on embedding AGPL code at runtime",
            },
        ],
        "options": [
            {
                "id": "procedural-audio",
                "label": "procedural-audio: AI-composed procedural DSP (koreauni-gta style TS/Python DSP + WebAudio/Tone.js/ZzFX)",
                "pros": "Free, a few KB to hundreds of KB, fully clean license, automatic spectrogram/LUFS/seam QA + adaptive music with vertical layers",
                "cons": "Limited for realistic orchestras, vocals and complex Foley (do not embed AGPL Strudel at runtime)",
                "bestFor": "Ultra-light portals (<=5MB), arcade, retro and adaptive BGM, direct AI composition, fallback audio for any game",
                "recommended": True,
            },
            {
                "id": "hybrid-varco",
                "label": "hybrid-varco: NC AI VARCO Sound (paid plan with multitrack BGM, SFX, ambience and Korean voices for Unity) + fallback",
                "pros": "Text/image/video -> separate multitrack output, Loop API, Unity 6 plugin (with Korean voices), perpetual commercial rights on paid plans",
                "cons": "Needs a paid plan (no commercial use on the free tier, Lite $10 to Max $80 per month), no resale as standalone sound packs, FFmpeg OGG post-processing required",
                "bestFor": "BGM, SFX, Foley and ambience for indie to commercial games",
                "recommended": True,
            },
            {
                "id": "local-acestep",
                "label": "local-acestep: free local open-source BGM (e.g. the ACE-Step family, MIT; search for the latest when you run it)",
                "pros": "No API cost, fast generation and section repainting on modest VRAM, unlimited commercial use (MIT)",
                "cons": "Better at music than SFX, and output needs a listening check for similarity to existing songs",
                "bestFor": "Free batch production of game soundtracks and themes on a local GPU",
                "recommended": True,
            },
            {
                "id": "cloud-audio-api",
                "label": "cloud-audio-api: current commercial audio services (e.g. Suno paid, ElevenLabs, Fish Audio, Grok TTS)",
                "pros": "Top-quality vocal BGM and emotional voice lines right away without a GPU (search for the latest models and terms when you run it)",
                "cons": "Subscription/API cost, free tiers and non-commercial services (such as Udio) cannot ship, FFmpeg OGG normalization required",
                "bestFor": "Theme songs and character voices for visual novels (renpy) and story RPGs like D1AL-ogue",
                "recommended": False,
            },
            {
                "id": "open-discovery",
                "label": "open-discovery: search for and adopt the latest open-source BGM, SFX and TTS (no pinned versions or lists)",
                "pros": "New open-source models (e.g. Qwen-TTS, CosyVoice, Fish Audio open weights, ACE-Step successors) can be adopted immediately",
                "cons": "Check the weight license (MIT/Apache 2.0, revenue limits) yourself before adopting, and pass Gate E",
                "bestFor": "Teams that want to adopt new open-source models quickly",
                "recommended": True,
            },
            {
                "id": "manual-daw-cc0",
                "label": "manual-daw-cc0: free commercial SFX packs (Sonniss GDC / Kenney / OpenGameArt / Freesound CC0), DAW, FMOD/Wwise",
                "pros": "Reuses vetted royalty-free/CC0 Foley & SFX without 0-to-100 authoring; highest musical quality and interactive mixing (FMOD/Wwise)",
                "cons": "Takes production time or outsourcing cost for bespoke OST; filter out CC-BY-NC and verify attribution per asset",
                "bestFor": "Generic SFX reuse and commercial projects with an original soundtrack",
                "recommended": False,
            },
        ],
        "voiceOptions": [
            "Pre-rendering (Pre-render -> .ogg) is recommended: 0ms runtime latency, no cost per play, and no live AI voice disclosure duty in Korea or on Steam",
            "Current commercial TTS (do not pin versions, search when you run it): Grok TTS (emotion/delivery tags), ElevenLabs (cutscenes, SFX), Fish Audio (Korean acting)",
            "Local open-source TTS (search GitHub/HuggingFace for the latest when you run it): Qwen-TTS, CosyVoice, Kokoro, Fish Audio open weights and others (check license and revenue cap)",
            "Procedural dialogue blips (Undertale / D1AL-ogue style): synthesized tones with a pitch per character (0MB, works in any language)",
        ],
    },
    "video": {
        "title": "Choice 8: Video, cutscenes & Steam/social trailers, i2v from existing images first with the latest models",
        "referenceDoc": "references/12-audio-music-and-video-pipeline.md",
        "openDiscoveryRule": (
            "Start with i2v from existing images and do not pin versions or run paths. Using real photos, game screenshots or i2i keyframes as input works far better than bare t2v. "
            "Higgsfield, Google Flow, Grok ImageGen, ChatGPT images, Chinese models (Kling/Seedance/Hailuo/Vidu) and open source (such as the Wan family) "
            "are only examples. Always search for the newest model when you run it, and follow Gate E (no inline MP4 on portals, codecs, accessibility)."
        ),
        "options": [
            {
                "id": "in-engine-cinematic",
                "label": "in-engine-cinematic: real-time in-engine cutscenes [DEFAULT]",
                "pros": "0MB extra download, steady 60fps frame pacing (Godot Movie Maker/Unity Recorder/UE MRQ), live multilingual subtitles",
                "cons": "Complex cinematics need engine timeline/camera scripting",
                "bestFor": "Openings, dialogue and boss cutscenes in almost any web, mobile or indie game",
                "recommended": True,
            },
            {
                "id": "procedural-video",
                "label": "procedural-video: Remotion + 60fps engine capture / automatic FFmpeg trailers",
                "pros": "Renders reproducible 1080p60 Steam/social trailers automatically from Remotion + game-clock step capture",
                "cons": "Default Playwright recording is draft quality -> use clock-stepped frame dumps + FFmpeg for final 60fps",
                "bestFor": "Steam store trailers (1080p 30/60fps H.264+AAC), release teasers, 2D UI motion",
                "recommended": True,
            },
            {
                "id": "ai-video-hybrid",
                "label": "ai-video-hybrid: i2v from existing images (latest Higgsfield, Google Flow, Grok, Kling/Seedance/Hailuo or Runway models)",
                "pros": "Consistent openings and inserts from real or in-game keyframes with i2v (do not pin versions, always search for the latest model)",
                "cons": "Cannot be inlined in <=5MB portal/mini-app bundles (blocked by Gate E). Remote streaming and Steam only",
                "bestFor": "Opening videos for visual novels (renpy) and PC/Steam games, marketing inserts",
                "recommended": False,
            },
            {
                "id": "open-discovery",
                "label": "open-discovery: open-source video families (e.g. Wan, LTX-Video), search for the latest model when you run it",
                "pros": "No API cost, the latest Apache 2.0/MIT open i2v weights can be adopted immediately",
                "cons": "Check local GPU VRAM and the commercial license of the weights",
                "bestFor": "Free opening and insert videos for teams with a local GPU",
                "recommended": True,
            },
            {
                "id": "manual-video",
                "label": "manual-video — Blender Sequencer / After Effects / DaVinci Resolve",
                "pros": "Full control of art direction",
                "cons": "High time and cost",
                "bestFor": "Official cinematic trailers for commercial releases",
                "recommended": False,
            },
        ],
        "guardrails": [
            "Portals/mini-apps (threejs-webgl, phaser4, defold, cocos-creator): no inline MP4 in the initial bundle (use remote streaming or in-engine cutscenes)",
            "Web/in-game codecs: H.264 yuv420p + AAC (-movflags +faststart) or WebM VP9. iOS requires muted+playsinline",
            "Every in-game cutscene ships with skippable=true + multilingual subtitles=true",
            "Steam trailers: 1920x1080 30/60fps 5-15Mbps H.264+AAC, based on real gameplay with short AI inserts + a record of Steam AI disclosure",
        ],
    },
    "fun": {
        "title": "Choice 9: Core fun structure (fun-mode), story-driven vs viral mechanic & idea-to-playable kit",
        "referenceDoc": "references/13-viral-fun-and-idea-to-playable.md",
        "ideaToPlayableRule": (
            "Compress a one-line idea into 'You are X, you do Y, and every mistake or action visibly changes Z' -> "
            "before menus, lore or polished art, build a greybox toy on a pure 60Hz core (step(state, input)) with 1 hitstop/SFX and instant retry in under 1 second."
        ),
        "options": [
            {
                "id": "viral-mechanic",
                "label": "viral-mechanic: mechanics first, no story needed (tofu-slicing, Mecha Chameleon, PEAK and Fruit Box style games) [RECOMMENDED for fast viral reach]",
                "pros": "Understood from a silent 10s clip, 1-2 inputs, the body or object is the health bar, escalation within 10-20s, retry in under 1s, built-in result card and daily seed/ghost (Quest DAG not required)",
                "cons": "Revenue concentrates in the first 3 months and lifespan is short -> plan fast follow-up updates such as 1v1 and new patterns",
                "bestFor": "Clever one-line ideas, viral web links, clip-friendly games for Shorts/CHZZK/Twitch (starter/src/runtime/viralLoop.ts included automatically)",
                "recommended": True,
            },
            {
                "id": "narrative-quest",
                "label": "narrative-quest: story and Quest DAG first (visual novels, JRPGs, mysteries, story RPGs)",
                "pros": "Deep immersion and proof of 0 softlocks through a macro Quest DAG + global Facts DB + micro dialogue (Ink/Yarn/Ren'Py)",
                "cons": "Needs early world-building, and spoilers make short silent clips less viral",
                "bestFor": "Ren'Py visual novels, dialogue puzzles like D1AL-ogue, story-driven RPGs",
                "recommended": False,
            },
            {
                "id": "hybrid",
                "label": "hybrid: tactile micro loop + mid/long-term Quest DAG or progression loop (open world, action RPG, roguelike)",
                "pros": "Combines good feel in the first 30 seconds with long-term retention",
                "cons": "Scope grows, so validate the greybox core toy before expanding quests and maps",
                "bestFor": "GTA-style open worlds, action RPGs, metroidvanias, survival, Roblox live services",
                "recommended": True,
            },
        ],
        "tactilePrimitives": [
            "Real-time slicing (body = health bar): half-plane clipping of 2D convex polygons + ExtrudeGeometry (or three-pinata / PolyK.Slice)",
            "Surface painting & camouflage (hide-and-seek): UV raycast -> 512-1024px CanvasTexture (in multiplayer send only strokes, never textures; score with two-scale CIELAB)",
            "Weight, inertia & ragdoll comedy: force cap F = clamp(k*(target-grab)-c*v, maxF) + value lost by collision impulse + Rapier active ragdoll",
            "Viral sharing stack: Day 1 solo + daily seed + result card/URL -> URL RLE ghost -> Durable Objects 1v1 (AI bot offered at 5s, auto-match at 12s)",
        ],
    },
}

VALID_TOPICS = (
    "all",
    "engine",
    "web",
    "dimension",
    "modeling",
    "multiview",
    "world",
    "genre",
    "physics",
    "optimization",
    "audio",
    "video",
    "fun",
)


def get_choices(topic: str) -> Dict[str, Any]:
    if topic == "all":
        return {"topic": "all", "sections": CHOICES_DATA}
    return {"topic": topic, "sections": {topic: CHOICES_DATA[topic]}}


def _print_choices(payload: Dict[str, Any]) -> None:
    sections = payload["sections"]
    print("=== MAGA User Decision Matrix (references/00-user-decision-guide.md) ===\n")

    if "web" in sections:
        sec = sections["web"]
        print(f"## {sec['title']}")
        print(f"{'METRIC':<20} | {'WebGL (threejs-webgl)':<42} | {'WebGPU (threejs-webgpu)'}")
        print("-" * 112)
        for row in sec["comparison"]:
            print(f"{row['metric']:<20} | {row['webgl']:<42} | {row['webgpu']}")
        print(f"\n  * Rule of thumb: {sec['recommendedRule']}\n")

    if "engine" in sections:
        sec = sections["engine"]
        print(f"## {sec['title']}")
        for opt in sec["options"]:
            tag = f" [{opt.get('recommendedTag', 'RECOMMENDED')}]" if opt.get("recommended") else ""
            print(f"  - {opt['label']}{tag}")
            print(f"      Pros    : {opt['pros']}")
            print(f"      Cons    : {opt['cons']}")
            print(f"      Best for: {opt['bestFor']}")
        u6 = sec["unity6Position"]
        print("\n  [Where Unity 6 fits]")
        print(f"    + First choice for: {' / '.join(u6['numberOneFor'])}")
        print(f"    - Weak for        : {' / '.join(u6['disadvantagedFor'])}\n")

    if "dimension" in sections:
        sec = sections["dimension"]
        print(f"## {sec['title']}")
        for opt in sec["options"]:
            print(f"  - {opt['label']}")
            print(f"      Pros    : {opt['pros']}")
            print(f"      Cons    : {opt['cons']}")
            print(f"      Best for: {opt['bestFor']}")
        print()

    if "modeling" in sections:
        sec = sections["modeling"]
        print(f"## {sec['title']}")
        print(
            f"{'BACKEND':<20} | {'LOCAL GPU':<16} | {'API COST':<22} | {'POST-PROCESSING'}"
        )
        print("-" * 108)
        for opt in sec["options"]:
            print(
                f"{opt['id']:<20} | {opt['localGpu']:<16} | {opt['apiCost']:<22} | {opt['postprocessing']}"
            )
        print()
        for opt in sec["options"]:
            print(f"  - {opt['label']}")
            print(f"      Auto packing: {opt['autoPacking']}")
            print(f"      Pros        : {opt['pros']}")
            print(f"      Cons/risks  : {opt['cons']}")
            print(f"      Best for    : {opt['bestFor']}")
        if sec.get("legacyAlias"):
            print(f"\n  * Compatibility: {sec['legacyAlias']}")
        if sec.get("reuseFirstRule"):
            print(f"  * Reuse first: {sec['reuseFirstRule']}")
        if sec.get("freeAssetLibraries"):
            print("  [Curated free/open asset libraries (verify live license & engine lock per asset)]")
            for lib in sec["freeAssetLibraries"]:
                print(f"    + {lib['name']} [{lib['license']}]: {lib['note']}")
        print("  [License firewall: blocked automatically in commercial mode]")
        for fw in sec["licenseFirewall"]:
            print(f"    ! {fw['generator']} ({fw['policy']}): {fw['reason']}")
        print()

    if "genre" in sections:
        sec = sections["genre"]
        print(f"## {sec['title']}")
        for opt in sec["options"]:
            print(f"  - {opt['label']}")
            print(f"      Map topology: {opt['topology']}")
            print(f"      Narrative   : {opt['narrative']}")
            print(f"      Profiles    : {opt['bestFor']}")
        print()

    if "physics" in sections:
        sec = sections["physics"]
        print(f"## {sec['title']}")
        for opt in sec["options"]:
            print(f"  - {opt['label']}")
            print(f"      Pros    : {opt['pros']}")
            print(f"      Cons    : {opt['cons']}")
            print(f"      Best for: {opt['bestFor']}")
        print("  [Guardrails built into MAGA]")
        for g in sec["defaultGuardrails"]:
            print(f"    * {g}")
        print()

    if "world" in sections:
        sec = sections["world"]
        print(f"## {sec['title']}")
        for opt in sec["options"]:
            tag = " [RECOMMENDED for real-world open worlds]" if opt.get("recommended") else ""
            print(f"  - {opt['label']}{tag}")
            print(f"      Pros    : {opt['pros']}")
            print(f"      Cons    : {opt['cons']}")
            print(f"      Best for: {opt['bestFor']}")
        print(f"\n  * Rule of thumb: {sec['recommendedRule']}\n")

    if "multiview" in sections:
        sec = sections["multiview"]
        print(f"## {sec['title']}")
        print(f"  Folder layout: {sec['folderSpec']}")
        if sec.get("antiSlopGigoRule"):
            print(f"  * Anti-slop rule: {sec['antiSlopGigoRule']}")
        if sec.get("imageModels"):
            print("  [i2i image model options (do not pin one, compare another when you see slop)]")
            for im in sec["imageModels"]:
                print(f"    - {im['label']}: {im['strength']}")
        for st in sec["steps"]:
            print(f"  - {st['step']}: {st['spec']}")
        print("  [Common failure checklist]")
        for chk in sec["failureChecks"]:
            print(f"    * {chk}")
        print()

    if "optimization" in sections:
        sec = sections["optimization"]
        print(f"## {sec['title']}")
        print(f"  Details: {sec['referenceDoc']}")
        for c in sec["cores"]:
            print(f"  - [{c['id']}] {c['label']}")
            print(f"      Spec  : {c['target']}")
            print(f"      Module: {c['module']}")
        print()

    if "audio" in sections:
        sec = sections["audio"]
        print(f"## {sec['title']}")
        print(f"  Details: {sec['referenceDoc']}")
        if sec.get("openDiscoveryRule"):
            print(f"  * Open discovery rule: {sec['openDiscoveryRule']}")
        for opt in sec["options"]:
            tag = " [RECOMMENDED]" if opt.get("recommended") else ""
            print(f"  - {opt['label']}{tag}")
            print(f"      Pros    : {opt['pros']}")
            print(f"      Cons    : {opt['cons']}")
            print(f"      Best for: {opt['bestFor']}")
        print("  [Character dialogue / voice TTS options]")
        for v in sec["voiceOptions"]:
            print(f"    * {v}")
        print("  [Audio license firewall: checked automatically by Gate E]")
        for fw in sec["licenseFirewall"]:
            print(f"    ! {fw['generator']} ({fw['policy']}): {fw['reason']}")
        print()

    if "video" in sections:
        sec = sections["video"]
        print(f"## {sec['title']}")
        print(f"  Details: {sec['referenceDoc']}")
        if sec.get("openDiscoveryRule"):
            print(f"  * Open discovery rule: {sec['openDiscoveryRule']}")
        for opt in sec["options"]:
            tag = " [RECOMMENDED]" if opt.get("recommended") else ""
            print(f"  - {opt['label']}{tag}")
            print(f"      Pros    : {opt['pros']}")
            print(f"      Cons    : {opt['cons']}")
            print(f"      Best for: {opt['bestFor']}")
        print("  [Video, cutscene & trailer guardrails]")
        for g in sec["guardrails"]:
            print(f"    * {g}")
        print()

    if "fun" in sections:
        sec = sections["fun"]
        print(f"## {sec['title']}")
        print(f"  Details: {sec['referenceDoc']}")
        if sec.get("ideaToPlayableRule"):
            print(f"  * Idea-to-playable rule: {sec['ideaToPlayableRule']}")
        for opt in sec["options"]:
            tag = " [RECOMMENDED]" if opt.get("recommended") else ""
            print(f"  - {opt['label']}{tag}")
            print(f"      Pros    : {opt['pros']}")
            print(f"      Cons    : {opt['cons']}")
            print(f"      Best for: {opt['bestFor']}")
        print("  [Ready-to-build tactile and viral primitives]")
        for p in sec["tactilePrimitives"]:
            print(f"    * {p}")
        print()


# ---------------------------------------------------------------------------
# 3. Recipes: copy-paste game quality starting points (English only)
# ---------------------------------------------------------------------------
_GAME_FEEL_TS = """
export interface JumpInput {
  pressed: boolean; // true only on the tick the button went down
  held: boolean;
}

const COYOTE_SEC = 0.1;
const JUMP_BUFFER_SEC = 0.11;
const VAR_JUMP_SEC = 0.2;
const SCALE_RETURN_PER_SEC = 1.75;

const approach = (value: number, target: number, step: number): number =>
  value < target ? Math.min(target, value + step) : Math.max(target, value - step);

/** Vertical jump feel. +y is up. Call step() once per fixed tick. */
export class JumpFeel {
  vy = 0;
  scaleX = 1;
  scaleY = 1;
  private coyote = 0;
  private buffer = 0;
  private varJump = 0;
  private freeze = 0;
  private readonly jumpSpeed: number;
  private readonly gravity: number;

  constructor(jumpSpeed = 8.5, gravity = 30) {
    this.jumpSpeed = jumpSpeed;
    this.gravity = gravity;
  }

  /** 0.05 for a normal hit, 0.1 for a heavy one. */
  hitstop(seconds: number): void {
    this.freeze = Math.max(this.freeze, seconds);
  }

  /** Returns false while hitstop freezes the simulation. Skip movement on that tick. */
  step(dt: number, grounded: boolean, input: JumpInput): boolean {
    // A press during hitstop is still remembered
    if (input.pressed) this.buffer = JUMP_BUFFER_SEC;
    if (this.freeze > 0) {
      this.freeze -= dt;
      return false;
    }
    this.coyote = grounded ? COYOTE_SEC : Math.max(0, this.coyote - dt);
    this.scaleX = approach(this.scaleX, 1, SCALE_RETURN_PER_SEC * dt);
    this.scaleY = approach(this.scaleY, 1, SCALE_RETURN_PER_SEC * dt);

    if (this.buffer > 0 && this.coyote > 0) {
      this.buffer = 0;
      this.coyote = 0;
      this.varJump = VAR_JUMP_SEC;
      this.vy = this.jumpSpeed;
      this.scaleX = 0.6;
      this.scaleY = 1.4;
      return true;
    }
    this.buffer = Math.max(0, this.buffer - dt);

    if (this.varJump > 0 && input.held) {
      this.varJump -= dt;
      this.vy = this.jumpSpeed; // holding the button keeps the rise for up to 200 ms
    } else {
      this.varJump = 0;
      this.vy = grounded && this.vy <= 0 ? 0 : this.vy - this.gravity * dt;
    }
    return true;
  }
}
"""

_JUICE_CAMERA_TS = """
const FOLLOW_RATE = 6.32; // = -60 * ln(0.9), so it matches lerp(0.1) at 60 fps on every frame rate
const TRAUMA_DECAY_PER_SEC = 1.2;
const NOISE_HZ = 15;
const MAX_YAW = 0.05; // radians
const MAX_PITCH = 0.05;
const MAX_ROLL = 0.09;

const hash = (n: number): number => {
  const s = Math.sin(n * 127.1) * 43758.5453;
  return (s - Math.floor(s)) * 2 - 1;
};

/** Smooth noise in [-1, 1]. Random per-frame offsets look like jitter, so sample a curve instead. */
const noise = (seed: number, t: number): number => {
  const i = Math.floor(t);
  const f = t - i;
  const u = f * f * (3 - 2 * f);
  return hash(seed + i) * (1 - u) + hash(seed + i + 1) * u;
};

export class JuiceCamera {
  x = 0;
  y = 0;
  z = 0;
  /** Add these to the camera rotation after lookAt(). Never offset the position in 3D. */
  yaw = 0;
  pitch = 0;
  roll = 0;
  private trauma = 0;
  private time = 0;

  /** 0.2 for a light hit, 0.5 for a heavy hit, 1.0 for an explosion. */
  addTrauma(amount: number): void {
    this.trauma = Math.min(1, this.trauma + amount);
  }

  update(dt: number, target: { x: number; y: number; z: number }, reducedMotion = false): void {
    const k = 1 - Math.exp(-FOLLOW_RATE * dt);
    this.x += (target.x - this.x) * k;
    this.y += (target.y - this.y) * k;
    this.z += (target.z - this.z) * k;

    this.time += dt;
    this.trauma = Math.max(0, this.trauma - TRAUMA_DECAY_PER_SEC * dt);
    const shake = reducedMotion ? 0 : this.trauma ** 2; // use ** 3 for a sharper difference between hits
    const t = this.time * NOISE_HZ;
    this.yaw = MAX_YAW * shake * noise(1000, t);
    this.pitch = MAX_PITCH * shake * noise(2000, t);
    this.roll = MAX_ROLL * shake * noise(3000, t);
  }
}
"""

_SPRITE_UI_TS = """
/**
 * Cut a sprite out of a flat white background, in place.
 * Only white that is connected to the image border is removed, so white eyes and highlights survive.
 */
export function matteWhiteBackground(img: ImageData, threshold = 240): void {
  const { width: w, height: h, data } = img;
  const minChannel = (p: number): number => Math.min(data[p * 4]!, data[p * 4 + 1]!, data[p * 4 + 2]!);
  const background = new Uint8Array(w * h);
  const stack: number[] = [];
  const visit = (p: number): void => {
    if (background[p] === 0 && minChannel(p) >= threshold) {
      background[p] = 1;
      stack.push(p);
    }
  };
  for (let x = 0; x < w; x += 1) {
    visit(x);
    visit((h - 1) * w + x);
  }
  for (let y = 0; y < h; y += 1) {
    visit(y * w);
    visit(y * w + w - 1);
  }
  const forEachNeighbour = (p: number, fn: (q: number) => void): void => {
    const x = p % w;
    if (x > 0) fn(p - 1);
    if (x < w - 1) fn(p + 1);
    if (p >= w) fn(p - w);
    if (p < w * (h - 1)) fn(p + w);
  };
  while (stack.length > 0) forEachNeighbour(stack.pop()!, visit);

  for (let p = 0; p < w * h; p += 1) if (background[p] === 1) data[p * 4 + 3] = 0;

  // A pixel next to the background is a mix C = a * F + (1 - a) * white. Take a from the most solid neighbour,
  // then solve for the real color F. A pixel as solid as its neighbours keeps a = 1 and does not change.
  const source = data.slice();
  const ink = (p: number, c: number): number => 1 - source[p * 4 + c]! / 255; // distance from white
  const inkSum = (p: number): number => ink(p, 0) + ink(p, 1) + ink(p, 2);
  for (let p = 0; p < w * h; p += 1) {
    if (background[p] === 1) continue;
    let touchesBackground = false;
    let solid = p;
    forEachNeighbour(p, (q) => {
      if (background[q] === 1) touchesBackground = true;
      else if (inkSum(q) > inkSum(solid)) solid = q;
    });
    if (!touchesBackground || solid === p) continue;
    let dot = 0;
    let length = 0;
    for (let c = 0; c < 3; c += 1) {
      dot += ink(p, c) * ink(solid, c);
      length += ink(solid, c) ** 2;
    }
    const a = Math.min(1, Math.max(dot / length, 1 / 255));
    for (let c = 0; c < 3; c += 1) data[p * 4 + c] = Math.round(((source[p * 4 + c]! / 255 - (1 - a)) / a) * 255);
    data[p * 4 + 3] = Math.round(a * 255);
  }
}
"""

_SPRITE_UI_CSS = """
/* The art sits on ::before, so filters and masks never re-rasterize the label text. */
.game-btn {
  position: relative;
  isolation: isolate; /* keeps z-index: -1 inside the button */
  border: 0;
  background: none;
  padding: 14px 28px;
}
.game-btn::before {
  content: '';
  position: absolute;
  inset: 0;
  z-index: -1;
  background: url('./ui/btn-wood.webp') center / 100% 100% no-repeat;
  filter: drop-shadow(0 3px 0 rgb(0 0 0 / 0.35));
  transition: transform 80ms ease-out; /* animate transform and opacity only */
}
.game-btn:active::before {
  transform: translateY(3px) scale(0.98);
}
"""

_STYLIZED_GLSL = """
// Runs right before three.js writes outgoingLight. normal and vViewPosition are in view space.
float magaRim = pow(1.0 - saturate(dot(normal, normalize(vViewPosition))), 4.0);
float magaUp = saturate(inverseTransformDirection(normal, viewMatrix).y);
float magaLuma = dot(outgoingLight, vec3(0.2126, 0.7152, 0.0722));
outgoingLight *= mix(uShadowTint, vec3(1.0), smoothstep(0.0, 0.35, magaLuma));
outgoingLight += uRimColor * magaRim * magaUp * uRimStrength;
"""

_STYLIZED_TS = """
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

export function setupStylizedLook(renderer: THREE.WebGLRenderer, scene: THREE.Scene): void {
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.NeutralToneMapping; // Khronos PBR Neutral, three.js r162 or later
  renderer.toneMappingExposure = 1.0;
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  pmrem.dispose();
}

/** Pass the GLSL block of this recipe as glsl. */
export function stylize(material: THREE.MeshStandardMaterial, glsl: string): void {
  material.onBeforeCompile = (shader) => {
    shader.uniforms.uShadowTint = { value: new THREE.Color(0.72, 0.8, 1.15) }; // cool, never black
    shader.uniforms.uRimColor = { value: new THREE.Color(1.0, 0.93, 0.8) };
    shader.uniforms.uRimStrength = { value: 0.6 };
    shader.fragmentShader =
      'uniform vec3 uShadowTint;\\nuniform vec3 uRimColor;\\nuniform float uRimStrength;\\n' +
      shader.fragmentShader.replace('#include <opaque_fragment>', glsl + '\\n#include <opaque_fragment>');
  };
  material.customProgramCacheKey = () => 'maga-stylized';
}
"""

_AUDIO_TS = """
let noiseBuffer: AudioBuffer | null = null;

function getNoise(ctx: AudioContext): AudioBuffer {
  if (noiseBuffer === null) {
    noiseBuffer = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate);
    const samples = noiseBuffer.getChannelData(0);
    for (let i = 0; i < samples.length; i += 1) samples[i] = Math.random() * 2 - 1;
  }
  return noiseBuffer;
}

function envelope(ctx: AudioContext, out: AudioNode, at: number, peak: number, decaySec: number): GainNode {
  const gain = ctx.createGain();
  gain.gain.setValueAtTime(peak, at);
  gain.gain.exponentialRampToValueAtTime(0.0001, at + decaySec);
  gain.connect(out);
  return gain;
}

function noiseLayer(
  ctx: AudioContext, out: AudioNode, at: number,
  type: BiquadFilterType, hz: number, peak: number, decaySec: number,
): void {
  const source = ctx.createBufferSource();
  source.buffer = getNoise(ctx);
  const filter = ctx.createBiquadFilter();
  filter.type = type;
  filter.frequency.value = hz;
  source.connect(filter).connect(envelope(ctx, out, at, peak, decaySec));
  source.start(at, Math.random() * 0.5, decaySec);
}

/** combo 0 is the base pitch. Each combo step is one semitone, up to one octave. */
export function playHit(ctx: AudioContext, out: AudioNode, combo = 0): void {
  const at = ctx.currentTime;
  const semitones = Math.min(12, Math.max(0, combo));
  const pitch = 2 ** (semitones / 12) * (0.95 + Math.random() * 0.1); // +/-5% so repeats do not sound identical

  noiseLayer(ctx, out, at, 'highpass', 3000, 0.5, 0.012); // click: tells the ear when
  const body = ctx.createOscillator(); // body: tells the ear how heavy
  body.type = 'sine';
  body.frequency.setValueAtTime(180 * pitch, at);
  body.frequency.exponentialRampToValueAtTime(60 * pitch, at + 0.12);
  body.connect(envelope(ctx, out, at, 0.8, 0.14));
  body.start(at);
  body.stop(at + 0.15);
  noiseLayer(ctx, out, at, 'bandpass', 900 * pitch, 0.18, 0.22); // air: tells the ear where
}
"""

_FUN_LOOP_TS = """
/** Signed gap to the goal in real units. Negative means short of the goal. Never adjust the number. */
export function nearMissLine(reached: number, goal: number, unit: string, closeRatio = 0.1): string | null {
  const gap = reached - goal;
  if (gap >= 0 || -gap > goal * closeRatio) return null; // a win, or not close enough to call it a near miss
  return gap.toFixed(1) + unit + ' from the goal';
}
"""

RECIPES: Dict[str, Dict[str, Any]] = {
    "game-feel": {
        "title": "Game feel: forgiving jumps, hitstop and squash/stretch",
        "summary": "Celeste-measured jump timing with input buffering, hitstop and squash/stretch.",
        "numbers": [
            ("Coyote time", "100 ms", "Celeste Player.cs JumpGraceTime = 0.1f"),
            ("Variable jump", "200 ms of held rise", "Celeste Player.cs VarJumpTime = .2f"),
            ("Hitstop", "50 ms normal, 100 ms heavy", "Celeste Player.cs Celeste.Freeze(.05f) and Celeste.Freeze(.1f)"),
            ("Jump stretch", "(0.6, 1.4), returning at 1.75 per second", "Celeste Player.cs Sprite.Scale"),
            ("Jump buffer", "100-130 ms", "MAGA tuning range. Player.cs does not define this value"),
        ],
        "snippets": [("ts", _GAME_FEEL_TS)],
        "checklist": [
            "Run every timer on the fixed step (1/60 s), never on the render frame.",
            "Freeze the simulation during hitstop, and keep reading input.",
            "Scale from the feet pivot, so a stretched character stays on the ground.",
        ],
    },
    "juice-camera": {
        "title": "Camera juice: trauma shake and frame-rate-independent follow",
        "summary": "Trauma-based rotational shake plus an exponential follow that behaves the same at 30 and 144 fps.",
        "numbers": [
            ("Shake amount", "trauma^2 or trauma^3, trauma clamped to 0..1", "Squirrel Eiserloh, GDC 2016, Juicing Your Cameras With Math"),
            ("3D shake axes", "rotation only (yaw, pitch, roll)", "Eiserloh, GDC 2016. Moving a 3D camera can push it through walls"),
            ("Follow factor", "1 - exp(-6.32 * dt)", "6.32 = -60 * ln(0.9), equal to lerp 0.1 at 60 fps"),
            ("Trauma per event", "0.2 light, 0.5 heavy, 1.0 explosion", "MAGA starting values, tune by eye"),
            ("Trauma decay", "1.2 per second, linear", "MAGA starting value. Linear decay is from Eiserloh"),
        ],
        "snippets": [("ts", _JUICE_CAMERA_TS)],
        "checklist": [
            "Add trauma on events. Never set the shake amount directly.",
            "Honor prefers-reduced-motion by passing reducedMotion = true.",
            "Keep the HUD outside the shaken camera.",
        ],
    },
    "i2i-sprite-ui": {
        "title": "Image-to-image sprites and UI: one anchor, clean edges, crisp text",
        "summary": "Single-anchor i2i chain, border flood-fill matting, color decontamination and a layered CSS button.",
        "numbers": [
            ("Anchor", "1 approved image is the reference for every later i2i call", "Chaining output to output drifts in style"),
            ("Background", "flat #FFFFFF, or a key color that is not in the art", "Needed by the matting step"),
            ("Border flood fill", "min(r, g, b) >= 240, 4-connected from the image border", "MAGA starting value"),
            ("Color decontamination", "F = (C - (1 - a)) / a", "Solves C = a * F + (1 - a) * B for a white background, B = 1"),
            ("Edge band", "1 px next to the removed background", "Alpha comes from the most solid neighbour pixel"),
        ],
        "snippets": [("ts", _SPRITE_UI_TS), ("css", _SPRITE_UI_CSS)],
        "checklist": [
            "Generate the hero or main prop first and get it approved. Use it as the anchor.",
            "For every new sprite send the anchor, not the previous output. Keep light direction and line weight in the prompt.",
            "Matte, decontaminate, then downscale. Check the result on black, white and the real game background.",
            "For pale or white art use a key color background instead, because white matting cannot tell it from the background.",
            "Put button art on ::before and keep the label as live text.",
        ],
    },
    "3d-stylized": {
        "title": "Stylized 3D: cool shadows, Fresnel rim, neutral tone mapping",
        "summary": "TF2-style shading on MeshStandardMaterial with image-based light and Khronos PBR Neutral.",
        "numbers": [
            ("Rim light", "(1 - n.v)^4, masked by how far the normal points up", "Valve, Illustrative Rendering in Team Fortress 2, NPAR 2007"),
            ("Shadow color", "shift to cool hues instead of black", "Valve, NPAR 2007"),
            ("Shadow tint", "multiply by (0.72, 0.80, 1.15) below luma 0.35", "MAGA starting value"),
            ("Environment light", "PMREMGenerator.fromScene(RoomEnvironment, 0.04)", "three.js examples"),
            ("Tone mapping", "THREE.NeutralToneMapping, exposure 1.0", "Khronos PBR Neutral, keeps base colors true"),
        ],
        "snippets": [("glsl", _STYLIZED_GLSL), ("ts", _STYLIZED_TS)],
        "checklist": [
            "Set scene.environment before judging materials. Metals render almost black without it.",
            "Use stylize() on characters and props. On flat ground the rim term turns the far floor white.",
            "Use 1 warm key light and let the environment fill the shadows.",
            "Check the silhouette in grayscale: the player must separate from the ground.",
        ],
    },
    "audio-layering": {
        "title": "Layered hit sounds: click, body, air",
        "summary": "A 3-layer WebAudio hit with semitone combo pitch and small random variation.",
        "numbers": [
            ("Click", "12 ms noise, highpass 3000 Hz", "MAGA starting value"),
            ("Body", "sine 180 to 60 Hz in 120 ms", "MAGA starting value"),
            ("Air", "220 ms noise, bandpass 900 Hz", "MAGA starting value"),
            ("Combo pitch", "2^(n / 12), 1 semitone per hit, capped at 12", "Equal temperament"),
            ("Random pitch", "+/-5% per hit", "MAGA starting value, hides repetition"),
        ],
        "snippets": [("ts", _AUDIO_TS)],
        "checklist": [
            "Resume the AudioContext on the first tap or key press.",
            "Start the sound on the same tick as the hitstop, not after it.",
            "Reset the combo pitch when the combo breaks, so the player hears the loss.",
            "Route everything through one master gain and limit it to about 8 voices.",
        ],
    },
    "fun-loop": {
        "title": "Fun loop: a checklist from research to first playable",
        "summary": "Pick few aesthetics, start easy, show honest near misses and retry in under 500 ms.",
        "numbers": [
            ("Core aesthetics", "1-3 of the 8 MDA aesthetics", "Hunicke, LeBlanc and Zubek 2004. The limit of 3 is a MAGA rule"),
            ("Stage 1 difficulty", "easier than feels right to you", "Lomas et al., CHI 2013: easier settings kept players longer"),
            ("Near miss", "signed real distance, shown within 10% of the goal", "Clark et al., Neuron 2009. The 10% window is a MAGA rule"),
            ("Goal progress", "start the bar above 0 for something the player really did", "Kivetz et al. 2006 (goal gradient), Nunes and Dreze 2006 (endowed progress)"),
            ("Retry", "< 500 ms from input to control", "MAGA target, no page reload"),
        ],
        "snippets": [("ts", _FUN_LOOP_TS)],
        "checklist": [
            "Name 1-3 MDA aesthetics (sensation, fantasy, narrative, challenge, fellowship, discovery, expression, submission). Cut features that serve none of them.",
            "Write the mechanic to dynamic to aesthetic chain in one line for each chosen aesthetic.",
            "Make Stage 1 winnable by a first-time player. Move your own favorite difficulty to Stage 3.",
            "Show the signed gap on a loss, such as -0.8m from the goal. Never fake or round a near miss toward the goal.",
            "Give endowed progress only for real actions, such as finishing the tutorial.",
            "Measure retry: input to controllable character in under 500 ms, with the same seed available.",
            "Watch 3 people play without help. Fix the first place where each one stops.",
        ],
    },
}


def get_recipe(name: str) -> Dict[str, Any]:
    recipe = RECIPES[name]
    return {
        "id": name,
        "title": recipe["title"],
        "summary": recipe["summary"],
        "numbers": [{"name": n, "value": v, "source": s} for n, v, s in recipe["numbers"]],
        "snippets": [{"language": lang, "code": code.strip() + "\n"} for lang, code in recipe["snippets"]],
        "checklist": list(recipe["checklist"]),
    }


def _print_recipe(recipe: Dict[str, Any]) -> None:
    print(f"# {recipe['title']}\n\n{recipe['summary']}\n\n## Numbers\n")
    for row in recipe["numbers"]:
        print(f"- {row['name']}: {row['value']}\n    Source: {row['source']}")
    for snippet in recipe["snippets"]:
        fence = chr(96) * 3
        print(f"\n## Copy-paste ({snippet['language']})\n\n{fence}{snippet['language']}\n{snippet['code']}{fence}")
    print("\n## Checklist\n")
    for item in recipe["checklist"]:
        print(f"- [ ] {item}")


# ---------------------------------------------------------------------------
# 4. Unified CLI Dispatcher
# ---------------------------------------------------------------------------

def _cmd_doctor(args: List[str]) -> int:
    parser = argparse.ArgumentParser(prog="maga doctor", description="Check local game-dev tools and target readiness.")
    parser.add_argument(
        "--client",
        choices=list(SUPPORTED_CLIENTS) + ["all"],
        default=None,
        help="Require a working install for this client, including the shared runtime and the maga command. "
        "Exits 1 if any part is missing or corrupt ('all' requires every client).",
    )
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    ns = parser.parse_args(args)
    report = run_doctor(client=ns.client)
    broken = [r for r in report["clientRegistrations"] if r["status"] != "INSTALLED"] if ns.client else []
    runtime_problems = find_runtime_problems(report["runtime"]) if ns.client else []
    report["runtimeProblems"] = runtime_problems
    report["ok"] = not broken and not runtime_problems
    if ns.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        _print_doctor(report)
    for row in broken:
        force = "" if row["managed"] or row["status"] == "NOT_INSTALLED" else " --force --backup"
        print(
            f"ERROR: {row['client']} is {row['status']} at {row['skillDir']}{_damage_note(row)}. "
            f"Fix: maga setup --client {row['client']} --yes{force}",
            file=sys.stderr,
        )
    if runtime_problems:
        print(
            f"ERROR: {'; '.join(runtime_problems)}. Fix: run install.sh again, or from a MAGA checkout run "
            f"./bin/maga setup --client {ns.client} --yes",
            file=sys.stderr,
        )
    return 0 if report["ok"] else 1


def _add_apply_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--dry-run", action="store_true", help="Show the plan without changing files (wins over --yes)")
    parser.add_argument("--yes", action="store_true", help="Apply the plan")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")


def _print_plan(result: Dict[str, Any]) -> None:
    mode = "APPLIED" if result["applied"] else "DRY-RUN PLAN (re-run with --yes to apply)"
    print(f"=== MAGA {result['command'].capitalize()} ({mode}) — v{VERSION} ===")
    if result.get("sourceRoot"):
        print(f"Source: {result['sourceRoot']}")

    def line(row: Dict[str, Any], label: str, path: str, extra: str = "") -> None:
        note = f" — {row['reason']}" if row.get("reason") else ""
        print(f"  - [{row['action'].upper()}] {label}: {path}{extra}{note}")
        if row.get("backupPath"):
            print(f"      Previous copy saved at {row['backupPath']}")

    line(result["runtime"], "runtime", result["runtime"]["path"])
    for tgt in result["targets"]:
        line(tgt, "skill", tgt["skillDir"], f"  (clients: {', '.join(tgt['clients'])})")
    link = result["binLink"]
    line(link, "command", link["path"], f" -> {link['target']}" if link["action"] == "link" else "")
    for warning in result["warnings"]:
        print(f"  ! {warning}")
    if not result["applied"]:
        if result["conflicts"]:
            print("\nApplying this plan would stop before changing anything, because of the paths marked REFUSE.")
        print("\nNo files were modified. Pass --yes to apply this plan.")


def _finish_plan(plan: Dict[str, Any], ns: argparse.Namespace, apply: Callable[[Dict[str, Any]], Dict[str, Any]]) -> int:
    # A dry run reports conflicts in the plan and exits 0. Applying the same plan exits 1.
    result = apply(plan) if (ns.yes and not ns.dry_run) else {**plan, "applied": False}
    result["ok"] = not result["conflicts"]
    if ns.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        _print_plan(result)
    return 0


def _cmd_setup(args: List[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="maga setup",
        description="Plan or install MAGA's self-contained skill + CLI bundle for coding agent clients.",
    )
    parser.add_argument(
        "--client",
        choices=list(SUPPORTED_CLIENTS) + ["all"],
        default="all",
        help="Target client to install into (default: all)",
    )
    _add_apply_options(parser)
    parser.add_argument("--no-bin", action="store_true", help="Skip linking ~/.local/bin/maga")
    parser.add_argument("--force", action="store_true", help="Replace paths that MAGA did not create (deletes them)")
    parser.add_argument("--backup", action="store_true", help="Move replaced paths to <path>.bak.<timestamp> first")
    ns = parser.parse_args(args)
    plan = plan_setup(client=ns.client, install_bin=not ns.no_bin, force=ns.force, backup=ns.backup)
    return _finish_plan(plan, ns, apply_install)


def _cmd_update(args: List[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="maga update",
        description="Re-sync MAGA-managed installations from the copy running this command.",
    )
    parser.add_argument(
        "--client",
        choices=list(SUPPORTED_CLIENTS) + ["all"],
        default="all",
        help="Installed client to update (default: every managed installation)",
    )
    _add_apply_options(parser)
    ns = parser.parse_args(args)
    return _finish_plan(plan_update(ns.client), ns, apply_install)


def _cmd_uninstall(args: List[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="maga uninstall",
        description="Remove MAGA-managed installations. Paths without a MAGA marker are never deleted.",
    )
    parser.add_argument("--client", choices=list(SUPPORTED_CLIENTS) + ["all"], required=True, help="Client to remove")
    _add_apply_options(parser)
    parser.add_argument(
        "--purge-runtime",
        action="store_true",
        help="Also remove the shared runtime and command while other clients remain installed",
    )
    ns = parser.parse_args(args)
    return _finish_plan(plan_uninstall(ns.client, ns.purge_runtime), ns, apply_uninstall)


def _cmd_choices(args: List[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="maga choices",
        description="Display MAGA's 7 core user decision matrices & production pipelines.",
    )
    parser.add_argument(
        "--topic",
        choices=VALID_TOPICS,
        default="all",
        help="Decision topic to display (default: all; includes web, modeling, multiview, world, optimization)",
    )
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    ns = parser.parse_args(args)
    payload = get_choices(ns.topic)
    if ns.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        _print_choices(payload)
    return 0


def _cmd_route(args: List[str]) -> int:
    return route_stack.main(args)


def _cmd_init(args: List[str]) -> int:
    return init_game.main(args)


def _cmd_lint(args: List[str]) -> int:
    # Convenience: allow `maga lint ./my-game` in addition to `maga lint --project ./my-game`
    if args and not args[0].startswith("-") and "--project" not in args:
        args = ["--project", args[0]] + args[1:]
    return opengame_lint.main(args)


def _cmd_verify(args: List[str]) -> int:
    if args and not args[0].startswith("-") and "--project" not in args:
        args = ["--project", args[0]] + args[1:]
    return opengame_verify.main(args)


def _cmd_recipe(args: List[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="maga recipe",
        description="Print a copy-paste game-quality recipe with concrete numbers. Without a name, list all recipes.",
    )
    parser.add_argument("name", nargs="?", choices=sorted(RECIPES), default=None, help="Recipe to print")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    ns = parser.parse_args(args)
    if ns.name:
        recipe = get_recipe(ns.name)
        if ns.json:
            print(json.dumps(recipe, ensure_ascii=False, indent=2))
        else:
            _print_recipe(recipe)
        return 0
    rows = [{"id": rid, "title": r["title"], "summary": r["summary"]} for rid, r in RECIPES.items()]
    if ns.json:
        print(json.dumps({"recipes": rows}, ensure_ascii=False, indent=2))
    else:
        print("MAGA recipes (print one with: maga recipe <name>)\n")
        for row in rows:
            print(f"  {row['id']:<16} {row['summary']}")
    return 0


def _cmd_test(args: List[str]) -> int:
    proc = subprocess.run([sys.executable, str(SCRIPTS_DIR / "self_test.py")] + args, check=False)
    return proc.returncode


def _print_help() -> None:
    print(
        f"""MAGA v{VERSION} — Unified Game Production Orchestrator CLI

Usage:
  maga [--version] <command> [options]   (the old name, opengame, runs the same CLI)

Commands:
  setup    --client <claude_code|codex|cursor|antigravity|gemini_cli|opencode|all> [--dry-run] [--yes]
           [--no-bin] [--force] [--backup] [--json]
           Install a self-contained copy into ~/.local/share/maga and each client's skill directory,
           and link ~/.local/bin/maga. Stops if a path exists that MAGA did not create.

  update   [--client <id|all>] [--dry-run] [--yes] [--json]
           Re-sync installations that MAGA already manages from the copy running this command.

  uninstall --client <id|all> [--purge-runtime] [--dry-run] [--yes] [--json]
           Remove only what MAGA installed. The runtime goes away with the last client.

  doctor   [--client <id|all>] [--json]
           Check installed game-dev tools, client skill registrations, and readiness per target & backend.
           With --client, exits 1 when that client's installation is missing or corrupt.

  choices  [--topic all|engine|web|dimension|modeling|multiview|world|genre|physics|optimization|audio|video|fun] [--json]
           Show the core user decision matrices & production pipelines (incl. Fun Mode, Audio/Video).

  route    [--genre ...] [--dimension 2d|2.5d|3d]
           [--target web|web-portal|miniapp|desktop|mobile|console|roblox|uefn|cross-platform]
           [--fun-mode auto|viral-mechanic|narrative-quest|hybrid]
           [--modeling procedural|hybrid-openmodeling|hybrid-tripo|hybrid-meshy|manual-store|hybrid]
           [--audio ...] [--video ...] [--world-source ...] [--multiview] [--json]
           Recommend target profile, tradeoffs, and copy-pasteable init command.

  init     <project-dir> --profile <11 profiles> [--name "..."] [--genre ...] [--dimension 2d|2.5d|3d]
           [--fun-mode viral-mechanic|narrative-quest|hybrid]
           [--modeling ...] [--audio ...] [--video ...] [--world-source ...] [--multiview]
           [--with-starter|--no-starter]
           Generate Design IR (bible/design/world/assets/media/narrative/qa) + runnable starter code.

  lint     --project <project-dir> [--profile <id>] [--ship] [--json]
           Run deterministic pre-ship gates (A-G + Gate 5 + Starter Integrity; --ship enforces release sign-offs).

  verify   --project <project-dir> [--url <url>] [--browser <path>] [--ship] [--json]
           Run zero-dependency headless CDP verification (1440/390px captures, blank canvas, HUD clip,
           WebGPU/console errors) and a short active play loop (start, input, simulation ticks, retry).
           Writes hash-bound qa/visual-report.json (exit 3 NOT_RUN if no local browser exists).
           A report made with --url never satisfies --ship. Passing is not human visual approval.

  playtest Alias of verify.

  recipe   [game-feel|juice-camera|i2i-sprite-ui|3d-stylized|audio-layering|fun-loop] [--json]
           Print a copy-paste recipe with concrete numbers and code, or list all recipes.

  test     Run full MAGA self-test and regression suite.
"""
    )


class _Tee:
    """Pass writes through to a stream and remember them, so --json failures can still produce JSON."""

    def __init__(self, stream: Any) -> None:
        self._stream = stream
        self.text = ""

    def write(self, data: str) -> int:
        self.text += data
        return self._stream.write(data)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._stream, name)


def _describe_exception(exc: BaseException) -> str:
    if isinstance(exc, PermissionError):
        return f"Permission denied: {exc.filename or exc}. Check the owner and permissions of that path."
    if isinstance(exc, OSError):
        return f"{exc.strerror or exc}: {exc.filename}" if exc.filename else str(exc)
    if isinstance(exc, KeyboardInterrupt):
        return "Interrupted."
    if isinstance(exc, CliError):
        return str(exc)
    return f"Unexpected {type(exc).__name__}: {exc} (set MAGA_DEBUG=1 for a traceback)"


def _error_code(exc: BaseException) -> str:
    if isinstance(exc, PermissionError):
        return "PERMISSION_DENIED"
    return "OS_ERROR" if isinstance(exc, OSError) else "INTERNAL_ERROR"


def _print_json_error(command: str, code: str, message: str, exit_code: int, details: Optional[Dict[str, Any]] = None) -> None:
    error = {"code": code, "message": message, **(details or {})}
    print(json.dumps({"ok": False, "command": command, "exitCode": exit_code, "error": error}, ensure_ascii=False, indent=2))


def _run_command(command: str, handler: Callable[[List[str]], int], args: List[str]) -> int:
    wants_json = "--json" in args
    out, err = _Tee(sys.stdout), _Tee(sys.stderr)
    code, message = "ERROR", ""
    details: Dict[str, Any] = {}
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            exit_code = handler(args)
    except SystemExit as exc:
        # argparse has already written its own message to stderr.
        exit_code = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
        code = "USAGE" if exit_code == 2 else "ERROR"
    except BrokenPipeError:
        raise
    except CliError as exc:
        exit_code, code, message, details = exc.exit_code, exc.code, str(exc), exc.details
    except KeyboardInterrupt as exc:
        exit_code, code, message = 130, "INTERRUPTED", _describe_exception(exc)
    except Exception as exc:  # noqa: BLE001 - last stop before the user, reported with a nonzero exit code
        if os.environ.get("MAGA_DEBUG") or os.environ.get("OPENGAME_DEBUG"):
            traceback.print_exc()
        exit_code, code, message = 1, _error_code(exc), _describe_exception(exc)
        if isinstance(exc, OSError) and exc.filename:
            details = {"path": str(exc.filename)}

    if message and not wants_json:
        print(f"ERROR: {message}", file=sys.stderr)
    if wants_json and exit_code != 0 and not out.text.strip():
        if not message:
            last_line = (err.text.strip().splitlines() or [f"maga {command} failed"])[-1]
            message = last_line.split("error: ", 1)[-1]
        _print_json_error(command, code, message, exit_code, details)
    return exit_code


def main(argv: Optional[List[str]] = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    if not raw or raw[0] in ("-h", "--help", "help"):
        _print_help()
        return 0
    if raw[0] in ("-V", "--version", "version"):
        print(f"maga {VERSION}")
        return 0

    cmd, rest = raw[0], raw[1:]
    dispatch = {
        "setup": _cmd_setup,
        "update": _cmd_update,
        "uninstall": _cmd_uninstall,
        "doctor": _cmd_doctor,
        "choices": _cmd_choices,
        "route": _cmd_route,
        "init": _cmd_init,
        "lint": _cmd_lint,
        "verify": _cmd_verify,
        "playtest": _cmd_verify,
        "recipe": _cmd_recipe,
        "test": _cmd_test,
    }
    handler = dispatch.get(cmd)
    if handler is None:
        message = f"Unknown command '{cmd}'. Run 'maga --help' for usage."
        if "--json" in raw:
            _print_json_error(cmd, "USAGE", message, 2)
        else:
            print(f"ERROR: {message}", file=sys.stderr)
        return 2
    return _run_command(cmd, handler, rest)


def cli() -> int:
    """Process entry point. Handles a closed output pipe, such as maga doctor | head."""
    try:
        exit_code = main()
        sys.stdout.flush()
        return exit_code
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 141


if __name__ == "__main__":
    sys.exit(cli())
