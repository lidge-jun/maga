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
            "note": "Blender manual authoring / Quaternius CC0 / Mixamo / Asset Store.",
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
            "note": "Kenney/OpenGameArt/Freesound CC0 packs, DAW composition, FMOD/Wwise.",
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
# 2. Choices — 5 Core User Decision Matrices (+ WebGL vs WebGPU focus)
# ---------------------------------------------------------------------------
CHOICES_DATA: Dict[str, Any] = {
    "web": {
        "title": "선택지 1-A: 웹 렌더러 직접 비교 — WebGL (WebGL2) vs WebGPU",
        "recommendedRule": (
            "Poki/CrazyGames 포털·모바일 링크 바이럴·즉시 진입 최우선 -> threejs-webgl | "
            "데스크톱 중심 3D 오픈월드·컴퓨트 셰이더·TSL·대규모 인스턴싱 -> threejs-webgpu"
        ),
        "comparison": [
            {
                "metric": "브라우저 지원율",
                "webgl": "99%+ (구형 Android·크롬북·iOS 전원)",
                "webgpu": "약 85~90% (Poki 실측 80.9%, 호환 모드 포함 87.6%)",
            },
            {
                "metric": "iPhone 첫 프레임 진입",
                "webgl": "0.5 ~ 3.3초 (Blitzwreck iPhone 15 Pro Max 실측)",
                "webgpu": "6.9 ~ 13.5초 (compileAsync 최악 93초 보고)",
            },
            {
                "metric": "포털 용량 & 이탈률",
                "webgl": "Poki <=5MB 충족 유리 (+1MB당 2~3% 이탈, <4초 진입 전환율 81%)",
                "webgpu": "TSL/셰이더 + WebGL2 폴백 QA 부담 (초경량 포털엔 과함)",
            },
            {
                "metric": "개별 메시 CPU 부하",
                "webgl": "낮음 (안정적)",
                "webgpu": "개별 메시 많으면 WebGL보다 CPU 1.5~2.4배 느림 (Instanced/BatchedMesh 필수)",
            },
            {
                "metric": "고급 그래픽 & 오픈월드",
                "webgl": "컴퓨트 셰이더 불가, GLSL 수동 관리",
                "webgpu": "컴퓨트 셰이더, 가상 그림자 맵(0.1ms/1ms), TSL 단일 코드베이스(WGSL+GLSL)",
            },
            {
                "metric": "핵심 주의점",
                "webgl": "iOS Safari ~300MB VRAM 강제 종료 -> KTX2 + FXAA + pixelRatio<=1.5",
                "webgpu": "experimental 상태, WebGL2 폴백 오브젝트 소실 버그(Capybara 사례) 별도 QA 필수",
            },
        ],
    },
    "engine": {
        "title": "선택지 1: 렌더러 & 엔진 11대 타깃 비교 (웹 3D/2D · 포털 · 미니앱 · 스토리 · UGC · 네이티브)",
        "unity6Position": {
            "numberOneFor": [
                "iOS/Android 네이티브 앱스토어 출시",
                "광고(AdMob/AppLovin/Unity Ads)·인앱결제(IAP)·분석 상용 SDK 통합",
                "콘솔(Switch/PS5/Xbox) 인증 빌드 파이프라인",
                "방대한 에셋스토어 & URP/HDRP 팀 협업",
            ],
            "disadvantagedFor": [
                "초경량 웹 포털/모바일 브라우저 배포 (20~40MB+, iOS Safari ~300MB VRAM OOM, CrazyGames iOS 비활성)",
                "무료 오픈소스 헤드리스 Docker CI 자동화 (플로팅 라이선스/시트 티어 부담)",
            ],
        },
        "options": [
            {
                "id": "threejs-webgl",
                "label": "WebGL (Three.js WebGL2)",
                "pros": "99%+ 지원, iPhone 0.5~3.3초 진입, Poki <=5MB, MIT 무료, AI/Playwright CI 최강",
                "cons": "iOS ~300MB VRAM 한계, 컴퓨트 셰이더 불가",
                "bestFor": "Poki/CrazyGames 3D 포털, 모바일 링크 바이럴, 초경량 3D 웹",
                "recommended": False,
            },
            {
                "id": "threejs-webgpu",
                "label": "WebGPU (Three.js TSL + WebGL2 폴백)",
                "pros": "TSL 단일 셰이더, 컴퓨트 셰이더, 오픈월드 스트리밍, MIT 무료, AI 코딩 최강",
                "cons": "지원율 85~90%, iPhone 첫 프레임 6.9~13.5초, experimental 폴백 QA 필요",
                "bestFor": "데스크톱 차세대 3D 웹게임·오픈월드·대량 인스턴싱",
                "recommended": True,
                "recommendedTag": "웹 3D 권장",
            },
            {
                "id": "phaser4",
                "label": "Phaser 4 (2D Web & Portal — Beam WebGL + Canvas2D)",
                "pros": "단일 드로우콜 Sprite/TilemapGPULayer, 2D 물리·오디오·타일맵 내장, <=5MB 포털·MIT 무료",
                "cons": "3D 조명·WebGPU 미채택, 스프라이트 아틀라스(<=2048px) 미패킹 시 iOS VRAM 급증",
                "bestFor": "웹/포털 2D 플랫포머·로그라이크·탑다운 아케이드·빠른 프로토타이핑",
                "recommended": True,
                "recommendedTag": "웹 2D 권장",
            },
            {
                "id": "defold",
                "label": "Defold (초경량 HTML5 포털 & 모바일 2D/경량 3D 엔진)",
                "pros": "HTML5 코어 1~2MB대(에디터 엔진 중 유일하게 Poki <=5MB 충족), 무료·로열티 0%, bob.jar CLI CI",
                "cons": "고급 3D PBR/오픈월드 한계, Lua 정적 타입 약함(Teal 권장), OSI MIT는 아님(무료 소스 공개)",
                "bestFor": "Poki/CrazyGames HTML5 포털 + iOS/Android/Switch 동시 출시 씬 에디터 게임",
                "recommended": False,
            },
            {
                "id": "cocos-creator",
                "label": "Cocos Creator 3.8+ (메신저 미니앱 & 인스턴트 게임)",
                "pros": "위챗·틱톡·라인·카카오·텔레그램 미니앱 원클릭 빌드 및 <=4MB 메인+서브패키지 업계 표준, TS 기반",
                "cons": "미니앱 WebView RAM(<=300MB)·원격 번들 분리 필수, 서구권 콘솔/AAA 3D 생태계 약함",
                "bestFor": "메신저 미니앱(위챗/텔레그램/라인/카카오/Discord Activities) & 인스턴트 게임",
                "recommended": False,
            },
            {
                "id": "renpy",
                "label": "Ren'Py 8 (비주얼 노벨 & 인터랙티브 스토리 엔진)",
                "pros": "100% 텍스트(.rpy)+Python 3로 AI 제작 성공률 최상, MIT 무료, 롤백·세이브·다국어 내장, Steam/모바일/웹",
                "cons": "실시간 물리·액션·3D 탐험 부적합, 가변 변수는 반드시 `default`로 선언해야 롤백 안전",
                "bestFor": "비주얼 노벨·추리·연애 시뮬레이션·텍스트 RPG (Quest DAG와 최상 궁합)",
                "recommended": False,
            },
            {
                "id": "roblox",
                "label": "Roblox (Rojo + Pesde + Lune + Server Authority)",
                "pros": "내장 추천 트래픽, 무료 자동 스케일링 멀티플레이, Studio MCP(34툴), Server Authority",
                "cons": "커스텀 셰이더 불가, MeshPart 20k tris·4본 제한, 모바일 RAM 600~800MB, 플랫폼 종속",
                "bestFor": "배틀그라운드·타이쿤·오비·소셜 멀티플레이 라이브 서비스",
                "recommended": False,
            },
            {
                "id": "uefn",
                "label": "UEFN — Unreal Editor for Fortnite (Verse UGC 플랫폼)",
                "pros": "포트나이트 내장 트래픽·무료 글로벌 크로스플레이·크리에이터 페이아웃, Roblox 대비 높은 UE5 비주얼",
                "cons": "아일랜드 메모리 100,000 유닛 하드 캡, 커스텀 C++/외부 HTTP 불가, 오픈 CLI/AI 자동화 제한적",
                "bestFor": "고품질 3D 슈터·액션·파티 UGC 아일랜드 (Roblox와 트래픽 플랫폼 비교 선택)",
                "recommended": False,
            },
            {
                "id": "godot4",
                "label": "Godot 4 (4.4–4.6+ MIT + Jolt)",
                "pros": "로열티 0% MIT, Jolt 물리 내장, 텍스트 .tscn Git 친화, --headless CI 최강",
                "cons": "C# 웹 빌드 불가, 웹 중앙값 31.4MB(포털 불리), 콘솔 서드파티 필요",
                "bestFor": "Steam/PC/모바일 오픈소스 인디 게임, AI 자동화 CI",
                "recommended": False,
            },
            {
                "id": "unity6",
                "label": "Unity 6 (6.6+ URP/HDRP)",
                "pros": "모바일 앱스토어·광고/결제 SDK·콘솔·에셋스토어 1순위, Unity-MCP/CLI 1.0",
                "cons": "웹 20~40MB+ iOS OOM 불리, 헤드리스 CI/시트 티어 라이선스, 왼손(LH) 좌표계",
                "bestFor": "모바일 앱스토어 상용화, 콘솔 동시 출시, 팀 프로젝트",
                "recommended": False,
            },
            {
                "id": "unreal5",
                "label": "Unreal Engine 5 (Nanite + Lumen)",
                "pros": "포토리얼 AAA 그래픽 최강, World Partition, MetaSounds, Gauntlet QA",
                "cons": "무거운 C++/바이너리(1인·AI 반복 느림), 웹 50~568MB 실험 단계, 5% 로열티(>$1M)",
                "bestFor": "포토리얼리스틱 AA/AAA PC·콘솔 시네마틱 게임",
                "recommended": False,
            },
        ],
    },
    "dimension": {
        "title": "선택지 2: 차원 & 아트 스타일",
        "options": [
            {
                "id": "2d",
                "label": "2D (픽셀/벡터/비주얼 노벨/탑다운·사이드뷰)",
                "pros": "제작 속도 최상, 초경량 용량, 모든 기기 60fps 안정",
                "cons": "3D 입체 탐색감/자유 카메라 제한",
                "bestFor": "Phaser 4 (웹) / Defold (포털) / Ren'Py 8 (스토리) / Godot 4 (Steam)",
                "recommended": False,
            },
            {
                "id": "2.5d",
                "label": "2.5D (아이소메트릭 / HD-2D / 좁은 FOV 3D)",
                "pros": "3D 조명·깊이감 + 2D의 명확한 조작성·가독성 동시 확보",
                "cons": "Z-정렬 및 벽 가림(Occlusion) 설계 필요",
                "bestFor": "Three.js / PixiJS v8 / Godot 4 — 액션 RPG·시뮬레이션·전략",
                "recommended": False,
            },
            {
                "id": "stylized-3d",
                "label": "Stylized 3D (로우폴리·셀셰이딩) [권장 1순위]",
                "pros": "AI 3D + 프로시저럴 혼합 시 일관성 유지 쉬움, 저용량·60fps 유리",
                "cons": "색상 팔레트·비율 디렉션이 없으면 조잡해 보일 수 있음",
                "bestFor": "1인·AI 제작 3D 게임 기본 추천 (Web/Roblox/Godot/Unity)",
                "recommended": True,
            },
            {
                "id": "realistic-3d",
                "label": "Realistic 3D (실사 PBR · Nanite/Lumen)",
                "pros": "시각적 임팩트·AAA 홍보력 최강",
                "cons": "에셋 제작비·용량·발열 폭발, 언캐니 밸리, 웹/모바일 구동 매우 어려움",
                "bestFor": "Unreal 5 / Unity 6 HDRP — 팀 규모 PC·콘솔 프로젝트",
                "recommended": False,
            },
        ],
    },
    "modeling": {
        "title": "선택지 3: 5대 정식 모델링 백엔드 비교 & 라이선스 방화벽",
        "legacyAlias": "--modeling hybrid -> hybrid-openmodeling (하위 호환 매핑 유지)",
        "licenseFirewall": [
            {
                "generator": "Hunyuan3D (2.0/2.1/2.5/3.0)",
                "policy": "CRITICAL BLOCK",
                "reason": "Tencent Community License가 대한민국(KR), EU, UK 지역 사용을 명시적 제외",
            },
            {
                "generator": "Roblox Cube 3D (v0.5 / cubepart)",
                "policy": "CRITICAL BLOCK (Commercial)",
                "reason": "CUBE3D Research-Only RAIL-MS 학술/연구 전용 — 상업 번들링/출하 불가",
            },
            {
                "generator": "TripoSG FlashVDM 파생 코드",
                "policy": "CRITICAL BLOCK (Unaudited)",
                "reason": "내부 FlashVDM 파생부에 Tencent 지역 제한 라이선스 혼재 위험",
            },
        ],
        "options": [
            {
                "id": "procedural",
                "label": "procedural — 순수 코드 / 프로시저럴 (Manifold CSG + bpy)",
                "localGpu": "불필요",
                "apiCost": "0원",
                "autoPacking": "경량 코드/치수 JSON 직접 빌드",
                "postprocessing": "최소 (Meshopt/KTX2 선택)",
                "pros": "초경량(KB~수MB), 치수·충돌체 100% 일치, GPU/API 비용 0원, 무한 변형",
                "cons": "유기적 캐릭터·크리처의 섬세한 조형 표현 한계",
                "bestFor": "지형·건축·실내·로우폴리·Poki <=5MB 초경량 포털",
                "recommended": False,
            },
            {
                "id": "hybrid-openmodeling",
                "label": "hybrid-openmodeling — 로컬 GPU openmodeling 배치 공장 + 프로시저럴 폴백 [로컬 GPU 권장]",
                "localGpu": "필요 — NVIDIA >=24GB VRAM, Linux verified (official Microsoft repo; lower-VRAM/Windows ports are community/unverified)",
                "apiCost": "0원 (로컬 오픈가중치)",
                "autoPacking": "내장 (TRELLIS.2 MIT + SkinTokens + 자동 LOD/KTX2/Meshopt)",
                "postprocessing": "배치 파이프라인 자동 내장",
                "pros": "API 비용 0원, TRELLIS.2(MIT) 상업 안전, 배치 자동 패킹 + 프로시저럴 폴백",
                "cons": "openmodeling 설치 필요. TRELLIS.2 로컬 실행 조건은 NVIDIA >=24GB VRAM, Linux verified (official Microsoft repo; lower-VRAM/Windows ports are community/unverified)",
                "bestFor": "로컬 GPU 보유 시 대량 에셋 무료 배치 생산 (기존 --modeling hybrid 매핑)",
                "recommended": True,
            },
            {
                "id": "hybrid-tripo",
                "label": "hybrid-tripo — Tripo API + 자동 후처리 + 프로시저럴 폴백 [GPU 없는 환경 권장]",
                "localGpu": "불필요 (클라우드 API)",
                "apiCost": "유료 (TRIPO_API_KEY 크레딧)",
                "autoPacking": "어댑터 스크립트 연동 (adapters/tripo-meshy.md)",
                "postprocessing": "필수 (weld/decimate/LOD/xatlas/KTX2/Meshopt)",
                "pros": "로컬 GPU 없이 빠른 유기적 3D 생성, 실전 웹게임 채택 최다(9/13)",
                "cons": "원본 과폴리곤(최대 146만 tris)·밉맵 블리딩 방어 필수 (postprocessed=true 미충족 시 CRITICAL 차단)",
                "bestFor": "로컬 GPU가 없거나 빠른 프로토타이핑/히어로 에셋 생성이 필요한 프로젝트",
                "recommended": True,
            },
            {
                "id": "hybrid-meshy",
                "label": "hybrid-meshy — Meshy API + 자동 후처리 + 프로시저럴 폴백 [GPU 없는 환경·빠른 리깅 권장]",
                "localGpu": "불필요 (클라우드 API)",
                "apiCost": "유료 (MESHY_API_KEY 크레딧)",
                "autoPacking": "어댑터 스크립트 연동 (adapters/tripo-meshy.md)",
                "postprocessing": "필수 (weld/decimate/LOD/xatlas/KTX2/Meshopt)",
                "pros": "로컬 GPU 없이 빠른 3D 생성·텍스처링·자동 리깅 지원, 상용 워크플로우 성숙",
                "cons": "원본 메시 정제(UV/4본/LOD) 필수 (postprocessed=true 미충족 시 CRITICAL 차단)",
                "bestFor": "로컬 GPU 없이 빠른 캐릭터 생성·리깅 반복이 필요한 프로젝트",
                "recommended": True,
            },
            {
                "id": "manual-store",
                "label": "manual-store — 수동 제작 · 외부 에셋 스토어 (Blender / Quaternius CC0 / Mixamo)",
                "localGpu": "불필요",
                "apiCost": "0원(CC0) ~ 에셋 구매비",
                "autoPacking": "수동/glTF-Transform 패킹",
                "postprocessing": "에셋별 경량화·4본/LOD 검수",
                "pros": "아트 일관성·토폴로지·리깅 품질 최상, 즉시 상업 품질 확보",
                "cons": "고유 콘셉트 맞춤 제작 시간·비용 발생, 스토어 라이선스 개별 확인 필요",
                "bestFor": "CC0 팩(Quaternius/Kenney) 조합 또는 고유 IP 상업 프로젝트",
                "recommended": False,
            },
        ],
    },
    "genre": {
        "title": "선택지 4: 장르 & 스토리 <-> 맵 토폴로지",
        "options": [
            {
                "id": "open-world-action",
                "label": "오픈월드 GTA식 (open-world-action)",
                "topology": "open_world_landmark (128m 청크 + BotW 시선 랜드마크)",
                "narrative": "Quest DAG + Facts DB + Rule DB",
                "bestFor": "threejs-webgpu, unreal5, unity6 (대형 스코프, 스트리밍 필수)",
            },
            {
                "id": "action-rpg",
                "label": "액션 RPG (action-rpg)",
                "topology": "hub_and_spoke (허브 마을 <-> 분기 던전)",
                "narrative": "Quest DAG + Ink/Yarn Spinner",
                "bestFor": "godot4, unity6, threejs-webgpu",
            },
            {
                "id": "metroidvania",
                "label": "메트로배니아 (metroidvania)",
                "topology": "metroidvania (능력 게이트 순환 루프 + 숏컷)",
                "narrative": "Ability-Gate DAG + 환경 스토리텔링",
                "bestFor": "phaser4 (웹 2D), defold (포털), godot4 (Steam)",
            },
            {
                "id": "roguelike",
                "label": "로그라이크 (roguelike)",
                "topology": "pcg_mission_space (시드 절차적 방 연결)",
                "narrative": "Seeded Run DAG + Hades식 우선순위 대사 큐",
                "bestFor": "phaser4 (웹 2D), defold (포털), threejs-webgl, godot4, unity6",
            },
            {
                "id": "survival",
                "label": "서바이벌 (survival)",
                "topology": "open_world_landmark (자원권 + 거점 + 위험권)",
                "narrative": "World State Facts + RimWorld식 AI Storyteller",
                "bestFor": "threejs-webgpu, godot4, unity6",
            },
            {
                "id": "simulation",
                "label": "시뮬레이션 / 타이쿤 (simulation / tycoon)",
                "topology": "hub_and_spoke (경제 확장 구역)",
                "narrative": "Event Queue + Systemic Facts / 경제 해금 그래프",
                "bestFor": "phaser4, cocos-creator (미니앱), roblox, godot4",
            },
            {
                "id": "visual-novel",
                "label": "비주얼 노벨 / 인터랙티브 스토리 (visual-novel)",
                "topology": "hub_and_spoke (장면 분기 그래프 + 영속 Facts)",
                "narrative": "Quest DAG + Ren'Py 8 (.rpy) + Rollback-Safe Facts",
                "bestFor": "renpy (Steam·모바일·웹 텍스트 스토리 표준)",
            },
            {
                "id": "ugc-social",
                "label": "UGC 소셜 · 배틀그라운드 (battlegrounds / obby)",
                "topology": "open_world_landmark (아레나) / linear (오비)",
                "narrative": "전투 프레임 데이터 IR / 체크포인트 DAG + 시즌 리텐션",
                "bestFor": "roblox (AI/CLI 자동화 최강) / uefn (UE5급 비주얼·포트나이트 트래픽)",
            },
        ],
    },
    "physics": {
        "title": "선택지 5: 물리 · 타격감 · 안전 가드레일",
        "options": [
            {
                "id": "bvh-light",
                "label": "BVH 경량 물리 (three-mesh-bvh + 커스텀 캡슐/AABB)",
                "pros": "번들 초경량, 60fps·모바일 안정, 디버깅 쉬움",
                "cons": "복잡한 차량·래그돌·적층 강체 물리 불가",
                "bestFor": "아케이드, 플랫포머, 메트로배니아, 로그라이크, 포털 웹",
                "recommended": False,
            },
            {
                "id": "rigid-body",
                "label": "강체 물리 (Rapier3D WASM / Godot Jolt / Unity PhysX / UE5 Chaos)",
                "pros": "차량·투사체·파괴·사실적 충돌·캐릭터 컨트롤러 완벽 지원",
                "cons": "웹 iOS http:// JIT 비활성(https:// 필수), WASM 메모리 예산 관리 필요",
                "bestFor": "오픈월드 GTA식, FPS, 서바이벌, 액션 RPG",
                "recommended": True,
            },
            {
                "id": "roblox-server-authority",
                "label": "Roblox Server Authority (Prediction/Rollback + Spatial Query)",
                "pros": "스피드핵·데미지/재화 조작 원천 차단, 자동 롤백",
                "cons": "클라이언트 로컬 예측과 서버 검증 경계 분리 필수 (.Touched 금지)",
                "bestFor": "모든 Roblox 멀티플레이 게임",
                "recommended": False,
            },
        ],
        "defaultGuardrails": [
            "60Hz 고정 타임스텝 (FIXED_DT = 1/60) + dt <= 0.1s 클램프",
            "코요테 타임 (80~150ms) + 입력 버퍼 (65~130ms) + 히트스톱 (35~150ms) + Trauma^2 셰이크",
            "Kill-plane + Boundary Wall + Unstuck Rescue (마지막 안전 접지 복구)",
            "Save Atomicity + Input Debounce + Quest DAG 소프트락/필수 NPC 자동 린트",
            "WebAudio latencyHint='interactive' 첫 제스처 지연 초기화 / Roblox ProfileStore + ProcessReceipt 멱등성",
        ],
    },
    "world": {
        "title": "선택지 6: 월드 생성 방식 (world-source) — 가상 맵 vs 절차적 PCG vs 실제 지도(OSM + DEM)",
        "recommendedRule": (
            "실존 캠퍼스·상권·도시 오픈월드 -> realworld-osm | "
            "로그라이크·무한 던전 -> fictional-pcg | "
            "소규모 스테이지·메트로배니아·허브 RPG -> fictional-handcrafted"
        ),
        "options": [
            {
                "id": "fictional-handcrafted",
                "label": "fictional-handcrafted — 가상 맵 수동/템플릿 제작 (기본값)",
                "pros": "기승전결 페이싱·시선 유도 100% 통제, 초경량 번들, 소규모 스테이지 최적화",
                "cons": "광활한 실존 도시 스케일을 수동 배치할 경우 제작 공수 급증",
                "bestFor": "소규모 스테이지, 메트로배니아, 허브 앤 스포크 RPG, 비주얼 노벨",
                "recommended": False,
            },
            {
                "id": "fictional-pcg",
                "label": "fictional-pcg — 절차적 생성 (WFC / BSP / Mission-Space Graph)",
                "pros": "시드 기반 무한 리플레이성, 레벨 변형 자동화",
                "cons": "단조로움 방지 모듈 다양성과 Mission-Space 소프트락 검증 필수",
                "bestFor": "로그라이크, 던전 크롤러, 무한 서바이벌",
                "recommended": False,
            },
            {
                "id": "realworld-osm",
                "label": "realworld-osm — 실제 지도(OpenStreetMap + 고도 DEM/TerrainGrid) 기반 월드 생성",
                "pros": "실존 도로·보도·건물 footprint·POI를 1:1 미터 평면 투영으로 자동 구축, 강력한 현실감·로컬 바이럴",
                "cons": "4m 높이장 대각선 일치, slopes.json 경사로 평탄화(<=12%), 보도 13cm 오프셋 레이캐스트, 건물 차도 침범 0건 & 도로 요철 <1cm 자동 감사 필수",
                "bestFor": "실존 상권·캠퍼스·도시 오픈월드 GTA식, 드라이빙·배달 시뮬레이션 (koreauni-gta 실전 파이프라인)",
                "recommended": True,
            },
        ],
    },
    "multiview": {
        "title": "Step 2A~2C: 실물 사진 기반 i2i (맨땅 t2i 슬롭 차단) -> 투명 4면 턴어라운드 -> 3D 백엔드",
        "folderSpec": "assets/refs/<asset_id>/{source_photos/, front.png, left.png, right.png, back.png, sheet_meta.json}",
        "antiSlopGigoRule": (
            "GIGO 슬롭 방지 절대 규칙: 실물 사진 없이 맨땅 t2i로 뽑으면 3/4 원근 왜곡·뭉개진 한글 텍스트·가짜 스튜디오 질감이 "
            "그대로 3D 슬롭으로 굳어집니다. 반드시 source_photos/ 실물 레퍼런스 기반 i2i(generationMode='i2i', referenceGrounded=true, "
            "orthographic=true, transparentBackground=true)로 생성하고, 한 모델에서 슬롭이 나오면 다른 이미지 모델로 즉시 교차 비교하세요."
        ),
        "imageModels": [
            {
                "id": "chatgpt-image",
                "label": "ChatGPT 이미지 (OpenAI 최신 모델 검색 후 사용)",
                "strength": "네이티브 투명 배경 RGBA PNG + 다중 레퍼런스 i2i + 구조/비율 정확도 우수 (실행 경로 무관)",
            },
            {
                "id": "google-flow",
                "label": "Google Flow / Nano Banana (Google 최신 이미지·영상 모델 검색 후 사용)",
                "strength": "실물 사진 질감·한국어 로컬 간판 디테일 보존 및 이미지->영상(i2v) 연계 (비투명 출력 시 알파 분리 병행)",
            },
            {
                "id": "grok-imagegen",
                "label": "Grok ImageGen (xAI 최신 모델 검색 후 사용)",
                "strength": "빠른 스타일·실사 i2i 대안 시안 교차 비교 (실행 경로 무관)",
            },
            {
                "id": "higgsfield",
                "label": "Higgsfield (힉스필드 — 이미지 i2i + 시네마틱 카메라 i2v)",
                "strength": "기존 실물/컨셉 이미지 기반 스타일 일관 i2i 및 카메라 워크 i2v 연계",
            },
            {
                "id": "china-image-models",
                "label": "중국 이미지 모델들 (Seedream / Kling / Qwen-Image 등 최신 모델 검색 후 사용)",
                "strength": "동아시아 상권·한/중/영 간판·스타일라이즈드 캐릭터·제품 실사 i2i 품질 및 가성비 우수",
            },
            {
                "id": "open-source-discovery",
                "label": "오픈소스 모델들 — 예시(FLUX · Qwen-Image 계열) + 실행 시점 최신 오픈소스 검색 후 사용",
                "strength": "버전·도구·실행 경로 고정 금지 — 실행 시점 GitHub/HuggingFace 최신 오픈소스 i2i/멀티뷰 모델 자유 검색·채택",
            },
        ],
        "steps": [
            {
                "step": "Step 2A (실물 레퍼런스 사진 수집 — 맨땅 t2i 금지)",
                "spec": "실존 랜드마크·상점·프롭·캐릭터의 현장 사진/로드뷰/제품 실사를 source_photos/에 수집하고 실제 치수(targetHeightMeters) 확인",
            },
            {
                "step": "Step 2B (실물 사진 기반 다중 모델 i2i -> 투명 90도 4면 턴어라운드)",
                "spec": "source_photos/를 referenceImages로 넣어 i2i 실행 (generationMode='i2i', referenceGrounded=true, orthographic=true, transparentBackground=true, evenLighting=true). 소형 텍스트는 빈 패널로 두고 데칼 후합성",
            },
            {
                "step": "Step 2C (3D 백엔드 라우팅 & 후처리)",
                "spec": "openmodeling generate --input front.png --views left.png right.png back.png 또는 Tripo/Meshy Multi-View API -> UV 겹침 <=0.05%, 데칼 재투영, KTX2+Meshopt 후처리 + Gate 5 린트(MULTIVIEW_T2I_SLOP_RISK 차단)",
            },
        ],
        "failureChecks": [
            "맨땅 t2i 슬롭(실물과 딴판, 가짜 물방울/플라스틱 목업 질감, 뭉개진 한글 소형 텍스트) 즉시 폐기 -> 실물 사진 기반 i2i + 다른 모델 교차 비교",
            "3/4 사선 원근 왜곡(하이/로우앵글, 비스듬한 각도) 차단 -> 정투영 90도(orthographic=true) 강제",
            "소매·다리·허리선·바닥 수평선 단차(<=2%) 검사",
            "불투명 배경 잔재·발밑 구운 그림자·알파 헤일로 차단",
            "비대칭 패치/로고의 좌우 일관성 검증",
        ],
    },
    "optimization": {
        "title": "Stage 5: Production Optimization & Runtime QA (koreauni-gta 실전 WebGPU 코어 이식)",
        "referenceDoc": "references/11-production-optimization-stage.md",
        "cores": [
            {
                "id": "chunk-streaming-arrival",
                "label": "128m 청크 스트리밍 + 속도 선행 예측(1.6s/36m) + Arrival 원자적 스왑",
                "target": "공중 간판/창문 0건 (core 지면/벽 완료 후 단일 프레임 스왑, PATIENT=900f 폴백)",
                "module": "starter/src/runtime/chunkStreamer.ts",
            },
            {
                "id": "shader-budget-queue",
                "label": "3.5ms/프레임 셰이더 컴파일 분할 + 파이프라인 캐시 유지",
                "target": "FIRST_DRAWS_MS=3.5ms, NEW_AT_ONCE=2, 동시 큐 AT_ONCE=12, 언로드 청크 재질 수명 캐시 유지",
                "module": "starter/src/runtime/shaderBudget.ts",
            },
            {
                "id": "upload-budget-spare",
                "label": "4MB/프레임 GPU 업로드 상한 + spare() CPU BufferAttribute 즉시 해제",
                "target": "SEND_BYTES=4MiB/f (커튼 24MiB), 업로드 직후 CPU 버퍼 해제로 JS 힙 3.3GB->1.5GB 절감",
                "module": "starter/src/runtime/chunkStreamer.ts",
            },
            {
                "id": "crowd-tier-lod",
                "label": "2계층 군중(포즈 텍스처 1드로우콜 InstancedMesh <-> 28m/31m 히스테리시스 3D 리깅 NPC) + 프롭 LOD + 차량 재질 통합",
                "target": "28m 승격/31m 강등(최대 8/16/24 슬롯), 프롭 LOD 14~20m / 85~135m, 차량 재질 160->13 통합",
                "module": "starter/src/runtime/crowdTier.ts",
            },
            {
                "id": "zero-alloc-and-qa",
                "label": "200프레임 제로-할당 게이트 + Rapier 소프트바디 우회 + WebAudio interactive + Playwright QA 하네스",
                "target": "window.__GAME_DIAGNOSTICS__ 기반 프레임·힙·rescued==0·롱태스크(>100ms) 자동 검증",
                "module": "starter/qa/playwright-smoke.mjs",
            },
        ],
    },
    "audio": {
        "title": "선택지 7: 오디오 · 배경음악(BGM) · 효과음(SFX) · 보이스(TTS) — 오픈 디스커버리 가이드",
        "referenceDoc": "references/12-audio-music-and-video-pipeline.md",
        "openDiscoveryRule": (
            "버전·도구·실행 경로 고정 금지: 구버전 모델명 혼용을 막기 위해 항상 실행 시점에 각 계열의 가장 최신 모델과 "
            "최신 오픈소스(GitHub/HuggingFace)·상용 약관을 직접 검색해 선택·사용하고, Gate E(라이선스·매출 캡·FFmpeg 정규화)만 결정론적으로 검증하세요."
        ),
        "licenseFirewall": [
            {
                "generator": "Meta AudioGen / MusicGen (audiocraft 기본 가중치)",
                "policy": "CRITICAL BLOCK (Commercial)",
                "reason": "코드는 MIT이나 사전학습 가중치가 CC-BY-NC 4.0(비상업 전용) — 상업 게임 출하 불가",
            },
            {
                "generator": "Udio (전체) / Suno Free / VARCO Free",
                "policy": "CRITICAL BLOCK (Commercial)",
                "reason": "Udio는 개인 비상업 전용·다운로드 중단; Suno/VARCO 무료 티어 상업 출하 불가",
            },
            {
                "generator": "Fish Audio 비상업 오픈 가중치 (예: Fish S2 Pro)",
                "policy": "CRITICAL BLOCK (Commercial)",
                "reason": "별도 상업 라이선스 없는 비상업 가중치 — 실행 시점 최신 상용 API 또는 MIT/Apache 2.0 오픈소스 TTS 검색 후 사용",
            },
            {
                "generator": "매출 상한/임베딩 주의 라이선스 (Stable Audio · Fish 오픈 가중치 · ElevenLabs Music · Strudel AGPL)",
                "policy": "WARNING (매출 캡·임베딩 주의)",
                "reason": "매출 한도·출처 표기 의무 및 AGPL 런타임 임베딩 금지를 실행 시점 최신 약관으로 재확인",
            },
        ],
        "options": [
            {
                "id": "procedural-audio",
                "label": "procedural-audio — AI 직접 작곡 · 프로시저럴 DSP (koreauni-gta식 TS/Python DSP + WebAudio/Tone.js/ZzFX)",
                "pros": "비용 0원, 용량 수 KB~수백 KB, 라이선스 100% 클린, 스펙트로그램·LUFS·seam 자동 QA + 수직 레이어 적응형 음악",
                "cons": "실사 오케스트라·보컬·복잡한 리얼 폴리(Foley) 표현 한계 (Strudel AGPL 런타임 임베딩 금지)",
                "bestFor": "초경량 포털(<=5MB), 아케이드·레트로·적응형 BGM, AI 직접 작곡, 모든 게임의 폴백 오디오",
                "recommended": True,
            },
            {
                "id": "hybrid-varco",
                "label": "hybrid-varco — NC AI VARCO Sound (유료 플랜 멀티트랙 BGM·SFX·앰비언스·Unity 한국어 보이스) + 폴백",
                "pros": "텍스트/이미지/영상->멀티트랙 분리 출력, Loop API, Unity 6 플러그인(한국어 보이스 포함), 유료 플랜 영구 상업권",
                "cons": "유료 플랜 필요(무료 티어 상업 불가, Lite $10~Max $80/월), 단독 사운드팩 재판매 금지, FFmpeg OGG 후처리 필수",
                "bestFor": "인디~상업 게임 BGM·SFX·폴리·앰비언스 통합 제작",
                "recommended": True,
            },
            {
                "id": "local-acestep",
                "label": "local-acestep — 로컬 무료 오픈소스 BGM (예: ACE-Step 계열 MIT + 실행 시점 최신 검색)",
                "pros": "API 비용 0원, 경량 VRAM 고속 생성·구간 리페인팅, MIT 상업 무제한",
                "cons": "SFX보다 음악/BGM 특화, 기존 곡 유사도 청음 검수 필요",
                "bestFor": "로컬 GPU 보유 시 대량 게임 OST·테마곡 무료 배치 생산",
                "recommended": True,
            },
            {
                "id": "cloud-audio-api",
                "label": "cloud-audio-api — 상용 최신 오디오 서비스 (예: Suno 유료 · ElevenLabs · Fish Audio · Grok TTS)",
                "pros": "GPU 없이 최상급 보컬 BGM과 한국어 감정 대사 즉시 생성 (실행 시점 최신 모델·약관 검색)",
                "cons": "구독/API 과금, 무료 티어·비상업 서비스(Udio 등) 출하 불가, FFmpeg OGG 정규화 필수",
                "bestFor": "비주얼 노벨(renpy)·D1AL-ogue류 스토리 RPG의 테마곡·캐릭터 보이스",
                "recommended": False,
            },
            {
                "id": "open-discovery",
                "label": "open-discovery — 최신 오픈소스 BGM·SFX·TTS 자유 검색·채택 (버전·목록 고정 없음)",
                "pros": "신규 오픈소스(예: Qwen-TTS·CosyVoice·Fish Audio 오픈 가중치·ACE-Step 후속 등) 즉시 검색·채택 가능",
                "cons": "채택 전 가중치 라이선스(MIT/Apache 2.0 여부, 매출 한도) 직접 확인 및 Gate E 통과 필수",
                "bestFor": "최신 오픈소스 생태계 장점을 빠르게 흡수하고 싶을 때",
                "recommended": True,
            },
            {
                "id": "manual-daw-cc0",
                "label": "manual-daw-cc0 — 수동 DAW · CC0 에셋팩 · FMOD/Wwise",
                "pros": "최고 수준의 음악적 완성도·인터랙티브 믹싱(FMOD/Wwise), Kenney/OpenGameArt CC0 무료 조합",
                "cons": "제작 시간·외주비 소요, 에셋별 CC0/CC-BY 표기 검수 필요",
                "bestFor": "고유 OST IP 상업 프로젝트",
                "recommended": False,
            },
        ],
        "voiceOptions": [
            "사전 렌더링(Pre-render -> .ogg) 권장: 런타임 지연 0ms, 플레이당 과금 0원, 한국/Steam 실시간 AI 보이스 고지 의무 회피",
            "상용 최신 TTS 계열 (버전 고정 금지 — 실행 시점 검색): Grok TTS(감정/전달 태그), ElevenLabs(컷신·SFX), Fish Audio(한국어 연기)",
            "오픈소스 로컬 TTS 계열 (실행 시점 GitHub/HuggingFace 최신 모델 검색): Qwen-TTS·CosyVoice·Kokoro·Fish Audio 오픈 가중치 등 (라이선스·매출 캡 확인)",
            "프로시저럴 대사 블립 (Undertale / D1AL-ogue식): 캐릭터별 음높이 톤 합성 (용량 0MB·언어 무관)",
        ],
    },
    "video": {
        "title": "선택지 8: 영상 · 컷신 · Steam/SNS 트레일러 — 기존 이미지 기반 i2v 우선 & 최신 모델 검색",
        "referenceDoc": "references/12-audio-music-and-video-pipeline.md",
        "openDiscoveryRule": (
            "기존 이미지 기반 i2v 우선 + 버전·실행 경로 고정 금지: 맨땅 t2v보다 실물 사진·게임 스크린샷·i2i 키프레임을 입력으로 쓰는 i2v가 훨씬 낫습니다. "
            "Higgsfield(힉스필드)·Google Flow·Grok ImageGen·ChatGPT 이미지·중국 모델(Kling/Seedance/Hailuo/Vidu)·오픈소스(Wan 계열 등)는 "
            "계열 예시일 뿐이며, 항상 실행 시점에 가장 최신 모델을 검색해 사용하고 Gate E(포털 인라인 MP4 금지·코덱·접근성)만 준수하세요."
        ),
        "options": [
            {
                "id": "in-engine-cinematic",
                "label": "in-engine-cinematic — 엔진 내 리얼타임 컷신 [기본 권장]",
                "pros": "추가 용량 0MB, 완벽한 60fps 프레임 페이싱(Godot Movie Maker/Unity Recorder/UE MRQ), 다국어 자막 실시간 반영",
                "cons": "복잡한 시네마틱은 엔진 타임라인/카메라 연출 스크립트 필요",
                "bestFor": "거의 모든 웹·모바일·인디 게임의 오프닝·대화·보스 컷신",
                "recommended": True,
            },
            {
                "id": "procedural-video",
                "label": "procedural-video — Remotion + 엔진 60fps 캡처 / FFmpeg 자동 트레일러",
                "pros": "Remotion + 게임 클럭 스텝 캡처로 재현 가능한 1080p60 Steam/SNS 트레일러 자동 렌더링",
                "cons": "Playwright 기본 녹화는 드래프트용 -> 정식 60fps는 클럭 스텝 프레임 덤프 + FFmpeg 권장",
                "bestFor": "Steam 상점 트레일러(1080p 30/60fps H.264+AAC), 릴리즈 티저, 2D UI 모션",
                "recommended": True,
            },
            {
                "id": "ai-video-hybrid",
                "label": "ai-video-hybrid — 기존 이미지 기반 i2v (Higgsfield · Google Flow · Grok · 중국 Kling/Seedance/Hailuo · Runway 최신 모델)",
                "pros": "실물/게임 키프레임 기반 i2v로 오프닝·인서트 일관성 확보 (버전 고정 금지 — 항상 최신 모델 검색 후 사용)",
                "cons": "초기 <=5MB 포털/미니앱 번들에 인라인 포함 금지(Gate E 차단) — 원격 스트리밍·Steam 전용",
                "bestFor": "비주얼 노벨(renpy)·PC/Steam 오프닝 PV 및 마케팅 인서트",
                "recommended": False,
            },
            {
                "id": "open-discovery",
                "label": "open-discovery — 오픈소스 비디오 계열(예: Wan · LTX-Video 계열) + 실행 시점 최신 모델 검색 후 사용",
                "pros": "API 비용 0원, 최신 Apache 2.0/MIT 오픈 i2v 가중치 즉시 검색·채택 가능",
                "cons": "로컬 GPU VRAM 및 가중치 상업 라이선스 확인 필수",
                "bestFor": "로컬 GPU 보유 팀의 무료 오프닝/인서트 영상 제작",
                "recommended": True,
            },
            {
                "id": "manual-video",
                "label": "manual-video — Blender Sequencer / After Effects / DaVinci Resolve",
                "pros": "완전한 아트 디렉션 통제",
                "cons": "제작 시간·비용 큼",
                "bestFor": "상업 공식 시네마틱 트레일러",
                "recommended": False,
            },
        ],
        "guardrails": [
            "포털/미니앱(threejs-webgl, phaser4, defold, cocos-creator)은 초기 번들 인라인 MP4 금지 (원격 스트리밍/엔진 컷신)",
            "웹/인게임 코덱: H.264 yuv420p + AAC (-movflags +faststart) 또는 WebM VP9, iOS는 muted+playsinline 필수",
            "모든 인게임 컷신은 skippable=true + 다국어 subtitles=true 기본 제공",
            "Steam 트레일러: 1920x1080 30/60fps 5~15Mbps H.264+AAC, 실제 게임플레이 베이스 + AI 클립은 짧은 인서트 + Steam AI 공시 기록",
        ],
    },
    "fun": {
        "title": "선택지 9: 핵심 재미 구조 (fun-mode) — 시나리오형 vs 바이럴 메커닉형 & 아이디어 즉시 구현 킷",
        "referenceDoc": "references/13-viral-fun-and-idea-to-playable.md",
        "ideaToPlayableRule": (
            "한 줄 아이디어를 '너는 X이고, Y를 하며, 실수/행동하면 Z가 눈에 보이게 변한다'로 압축 -> "
            "메뉴·로어·고급 아트보다 순수 60Hz 코어(step(state, input)) 그레이박스 토이 + 히트스톱/SFX 1개 + 1초 미만 즉시 재도전부터 구현하세요."
        ),
        "options": [
            {
                "id": "viral-mechanic",
                "label": "viral-mechanic — 비서사·바이럴 메커닉 우선 (참격두부·메챠 카멜레온·PEAK·사과게임류) [빠른 바이럴 권장]",
                "pros": "무음 10초 클립 이해, 1~2입력, 몸/물체가 곧 체력바, 10~20초 에스컬레이션, 1초 미만 재도전·결과 공유 카드·일일 시드/고스트 내장 (Quest DAG 강제 해제)",
                "cons": "초반 3개월 매출 집중·수명 짧음 -> 출시 후 1대1·새 패턴 등 빠른 후속 업데이트 필수",
                "bestFor": "한 줄 기발한 아이디어·웹 링크 바이럴·쇼츠/치지직/트위치 클립형 게임 (starter/src/runtime/viralLoop.ts 자동 포함)",
                "recommended": True,
            },
            {
                "id": "narrative-quest",
                "label": "narrative-quest — 시나리오 · Quest DAG 중심 (비주얼 노벨·JRPG·추리·스토리 RPG)",
                "pros": "Macro Quest DAG + 전역 Facts DB + Micro 대사(Ink/Yarn/Ren'Py)로 깊이 있는 몰입과 소프트락 0건 증명",
                "cons": "초반 세계관 설명 필요, 스포일러 때문에 짧은 무음 클립 바이럴엔 불리",
                "bestFor": "Ren'Py 비주얼 노벨, D1AL-ogue류 대화 퍼즐, 스토리 중심 RPG",
                "recommended": False,
            },
            {
                "id": "hybrid",
                "label": "hybrid — 촉각 마이크로 루프 + 중장기 Quest DAG / 진행 루프 (오픈월드·액션 RPG·로그라이크)",
                "pros": "초반 30초 손맛과 장기 플레이 리텐션을 동시에 확보",
                "cons": "스코프가 커지므로 먼저 그레이박스 코어 토이 검증 후 Quest/맵을 확장해야 함",
                "bestFor": "오픈월드 GTA식, 액션 RPG, 메트로배니아, 서바이벌, 로블록스 라이브 서비스",
                "recommended": True,
            },
        ],
        "tactilePrimitives": [
            "실시간 절단(몸=체력바): 2D 볼록 폴리곤 반평면 클리핑 + ExtrudeGeometry (또는 three-pinata / PolyK.Slice)",
            "표면 페인팅·위장(숨바꼭질): UV 레이캐스트 -> 512~1024px CanvasTexture (멀티플레이는 텍스처 말고 스트로크만 전송, 채점은 CIELAB 2중 스케일)",
            "무게·관성·래그돌 코미디: F = clamp(k*(target-grab)-c*v, maxF) 힘 상한 + 충돌 임펄스 가치 차감 + Rapier 액티브 래그돌",
            "바이럴 공유·확산 스택: Day 1 솔로+일일 시드+결과 카드/URL -> URL RLE 고스트 -> Durable Objects 1대1(AI 봇 5초 제안/12초 자동 매칭)",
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
        print(f"{'항목':<20} | {'WebGL (threejs-webgl)':<42} | {'WebGPU (threejs-webgpu)'}")
        print("-" * 112)
        for row in sec["comparison"]:
            print(f"{row['metric']:<20} | {row['webgl']:<42} | {row['webgpu']}")
        print(f"\n  * 추천 기준: {sec['recommendedRule']}\n")

    if "engine" in sections:
        sec = sections["engine"]
        print(f"## {sec['title']}")
        for opt in sec["options"]:
            tag = f" [{opt.get('recommendedTag', '권장')}]" if opt.get("recommended") else ""
            print(f"  - {opt['label']}{tag}")
            print(f"      장점: {opt['pros']}")
            print(f"      단점: {opt['cons']}")
            print(f"      적합: {opt['bestFor']}")
        u6 = sec["unity6Position"]
        print("\n  [Unity 6 포지션 명확화]")
        print(f"    + 여전히 1순위: {' / '.join(u6['numberOneFor'])}")
        print(f"    - 불리한 곳   : {' / '.join(u6['disadvantagedFor'])}\n")

    if "dimension" in sections:
        sec = sections["dimension"]
        print(f"## {sec['title']}")
        for opt in sec["options"]:
            print(f"  - {opt['label']}")
            print(f"      장점: {opt['pros']}")
            print(f"      단점: {opt['cons']}")
            print(f"      적합: {opt['bestFor']}")
        print()

    if "modeling" in sections:
        sec = sections["modeling"]
        print(f"## {sec['title']}")
        print(
            f"{'BACKEND':<20} | {'로컬 GPU':<16} | {'API 비용':<22} | {'후처리 필요성'}"
        )
        print("-" * 108)
        for opt in sec["options"]:
            print(
                f"{opt['id']:<20} | {opt['localGpu']:<16} | {opt['apiCost']:<22} | {opt['postprocessing']}"
            )
        print()
        for opt in sec["options"]:
            print(f"  - {opt['label']}")
            print(f"      자동 패킹: {opt['autoPacking']}")
            print(f"      장점     : {opt['pros']}")
            print(f"      단점/주의: {opt['cons']}")
            print(f"      적합     : {opt['bestFor']}")
        if sec.get("legacyAlias"):
            print(f"\n  * 호환 안내: {sec['legacyAlias']}")
        print("  [라이선스 방화벽 — 상업 모드 자동 차단]")
        for fw in sec["licenseFirewall"]:
            print(f"    ! {fw['generator']} ({fw['policy']}): {fw['reason']}")
        print()

    if "genre" in sections:
        sec = sections["genre"]
        print(f"## {sec['title']}")
        for opt in sec["options"]:
            print(f"  - {opt['label']}")
            print(f"      맵 토폴로지: {opt['topology']}")
            print(f"      서사 구조  : {opt['narrative']}")
            print(f"      추천 프로파일: {opt['bestFor']}")
        print()

    if "physics" in sections:
        sec = sections["physics"]
        print(f"## {sec['title']}")
        for opt in sec["options"]:
            print(f"  - {opt['label']}")
            print(f"      장점: {opt['pros']}")
            print(f"      단점: {opt['cons']}")
            print(f"      적합: {opt['bestFor']}")
        print("  [MAGA 기본 내장 가드레일]")
        for g in sec["defaultGuardrails"]:
            print(f"    * {g}")
        print()

    if "world" in sections:
        sec = sections["world"]
        print(f"## {sec['title']}")
        for opt in sec["options"]:
            tag = " [실존 오픈월드 권장]" if opt.get("recommended") else ""
            print(f"  - {opt['label']}{tag}")
            print(f"      장점: {opt['pros']}")
            print(f"      단점: {opt['cons']}")
            print(f"      적합: {opt['bestFor']}")
        print(f"\n  * 추천 기준: {sec['recommendedRule']}\n")

    if "multiview" in sections:
        sec = sections["multiview"]
        print(f"## {sec['title']}")
        print(f"  폴더 규약: {sec['folderSpec']}")
        if sec.get("antiSlopGigoRule"):
            print(f"  * Anti-Slop GIGO 원칙: {sec['antiSlopGigoRule']}")
        if sec.get("imageModels"):
            print("  [다중 i2i 이미지 모델 선택지 (고정 금지 · 슬롭 시 교차 비교)]")
            for im in sec["imageModels"]:
                print(f"    - {im['label']}: {im['strength']}")
        for st in sec["steps"]:
            print(f"  - {st['step']}: {st['spec']}")
        print("  [흔한 실패 원인 차단 체크리스트]")
        for chk in sec["failureChecks"]:
            print(f"    * {chk}")
        print()

    if "optimization" in sections:
        sec = sections["optimization"]
        print(f"## {sec['title']}")
        print(f"  상세 문서: {sec['referenceDoc']}")
        for c in sec["cores"]:
            print(f"  - [{c['id']}] {c['label']}")
            print(f"      규격: {c['target']}")
            print(f"      모듈: {c['module']}")
        print()

    if "audio" in sections:
        sec = sections["audio"]
        print(f"## {sec['title']}")
        print(f"  상세 문서: {sec['referenceDoc']}")
        if sec.get("openDiscoveryRule"):
            print(f"  * 오픈 디스커버리 원칙: {sec['openDiscoveryRule']}")
        for opt in sec["options"]:
            tag = " [권장]" if opt.get("recommended") else ""
            print(f"  - {opt['label']}{tag}")
            print(f"      장점: {opt['pros']}")
            print(f"      단점: {opt['cons']}")
            print(f"      적합: {opt['bestFor']}")
        print("  [캐릭터 대사 / 보이스 TTS 옵션]")
        for v in sec["voiceOptions"]:
            print(f"    * {v}")
        print("  [오디오 라이선스 방화벽 — Gate E 자동 검증]")
        for fw in sec["licenseFirewall"]:
            print(f"    ! {fw['generator']} ({fw['policy']}): {fw['reason']}")
        print()

    if "video" in sections:
        sec = sections["video"]
        print(f"## {sec['title']}")
        print(f"  상세 문서: {sec['referenceDoc']}")
        if sec.get("openDiscoveryRule"):
            print(f"  * 오픈 디스커버리 원칙: {sec['openDiscoveryRule']}")
        for opt in sec["options"]:
            tag = " [권장]" if opt.get("recommended") else ""
            print(f"  - {opt['label']}{tag}")
            print(f"      장점: {opt['pros']}")
            print(f"      단점: {opt['cons']}")
            print(f"      적합: {opt['bestFor']}")
        print("  [영상 · 컷신 · 트레일러 가드레일]")
        for g in sec["guardrails"]:
            print(f"    * {g}")
        print()

    if "fun" in sections:
        sec = sections["fun"]
        print(f"## {sec['title']}")
        print(f"  상세 문서: {sec['referenceDoc']}")
        if sec.get("ideaToPlayableRule"):
            print(f"  * 아이디어 즉시 구현 원칙: {sec['ideaToPlayableRule']}")
        for opt in sec["options"]:
            tag = " [권장]" if opt.get("recommended") else ""
            print(f"  - {opt['label']}{tag}")
            print(f"      장점: {opt['pros']}")
            print(f"      단점: {opt['cons']}")
            print(f"      적합: {opt['bestFor']}")
        print("  [바로 구현하는 촉각·바이럴 프리미티브]")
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
