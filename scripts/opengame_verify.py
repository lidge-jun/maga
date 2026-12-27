#!/usr/bin/env python3
"""MAGA Executable Verification Harness (`maga verify`).

Provides:
  1. Deterministic `compute_project_content_hash(project_dir)` shared with `opengame_lint.py`
     so `qa/*-report.json` cannot silently go stale (`QA_REPORT_STALE`).
  2. Browser discovery (never auto-installs): `--browser` / `MAGA_BROWSER` (or `OPENGAME_BROWSER`) -> system Chrome/Edge -> Playwright cache.
     An explicit --browser that does not exist is NOT_RUN, never replaced by another browser.
  3. Zero-dependency Node CDP probe (`scripts/cdp_probe.mjs`) with automatic ephemeral HTTP serving of `starter/dist`.
  4. Optional code-level prop placement inventory (`src/places/*/sites.ts`) with honest `opaque` reporting.
  5. Writes `qa/visual-report.json` with `buildContentSha256`, `probeSha256`, `evidenceHashes`,
     and `humanVisualSignOff: "pending"` (agents never self-approve; human approval lives in `qa/visual-signoff.json`).
  6. Rejects games that load but show nothing or do not run: `BLANK_OR_UNIFORM_FRAME`, `BLANK_OR_UNIFORM_CANVAS`,
     `ZERO_DRAW_CALLS`, `RENDER_LOOP_STALLED` and `SIMULATION_STALLED`.
  7. Plays the game: starts it, holds real keys and requires simulation progress (`PLAY_LOOP_STALLED`), then retries
     (`RETRY_RESET_FAILED`). This proves that the game runs. It is not a judgment of how it looks or feels.
  8. A report made with `--url` is marked `externalUrl` and carries no source hash, because nothing proves that the
     served page was built from this project. Such a report never satisfies --ship.

Exit codes: 0 PASS | 1 FAIL | 2 ERROR (bad --project) | 3 NOT_RUN (missing browser, Node.js, WebSocket or bundle).
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import http.server
import json
import os
import re
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import threading
import time
import zlib
from itertools import accumulate
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPTS_DIR = Path(__file__).resolve().parent
CDP_PROBE_PATH = SCRIPTS_DIR / "cdp_probe.mjs"

HASH_EXCLUDED_DIRS = {
    "node_modules",
    ".git",
    "__pycache__",
    ".vite",
    "qa",
    ".venv",
    "venv",
}
# Build output is gitignored, so hashing it would invalidate every report and sign-off after a clean clone.
# A bundle that lags behind its sources is caught by is_dist_stale() instead.
HASH_EXCLUDED_PATHS = {"starter/dist"}
HASH_EXCLUDED_FILES = {".DS_Store", "Thumbs.db"}

PROBE_TIMEOUT_SEC = 70.0  # The probe stops itself after 55s; this only covers a hung Node.js process
PROBE_SHUTDOWN_GRACE_SEC = 8.0

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
DESKTOP_CAPTURE = "desktop-1440.png"
CANVAS_CAPTURE = "canvas-1440.png"
MIN_DISTINCT_COLOR_BUCKETS = 8  # RGB quantized to 4 bits per channel
MIN_LUMA_STD_DEV = 3.0  # On a 0-255 scale
# Statuses that mean the simulation should be advancing. "ready", "title" or "gameover" may legitimately stand still.
RUNNING_STATUSES = {"playing", "running", "active", "ingame", "in-game"}


def compute_project_content_hash(project_dir: Path) -> str:
    """Deterministic SHA-256 over project sources and Design IR (excluding qa/, node_modules/ and starter/dist)."""
    root = project_dir.resolve()
    h = hashlib.sha256()
    file_paths: List[Path] = []

    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = Path(dirpath).relative_to(root)
        dirnames[:] = sorted(
            d
            for d in dirnames
            if d not in HASH_EXCLUDED_DIRS and (rel_dir / d).as_posix() not in HASH_EXCLUDED_PATHS
        )
        for fname in sorted(filenames):
            if fname in HASH_EXCLUDED_FILES or fname.endswith((".pyc", ".log")):
                continue
            file_paths.append(Path(dirpath) / fname)

    for fp in file_paths:
        rel = fp.relative_to(root).as_posix()
        h.update(rel.encode("utf-8"))
        h.update(b"\0")
        try:
            with fp.open("rb") as fh:
                while True:
                    chunk = fh.read(65536)
                    if not chunk:
                        break
                    h.update(chunk)
        except OSError:
            h.update(b"<unreadable>")
        h.update(b"\0")

    return h.hexdigest()


def compute_file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def is_dist_stale(project_dir: Path) -> bool:
    """True when any bundle input under starter/ is newer than the newest file in starter/dist."""
    starter = project_dir / "starter"

    def newest_mtime(*paths: Path) -> float:
        newest = 0.0
        for base in paths:
            files = base.rglob("*") if base.is_dir() else [base]
            for f in files:
                if f.is_file() and f.name not in HASH_EXCLUDED_FILES:
                    newest = max(newest, f.stat().st_mtime)
        return newest

    built = newest_mtime(starter / "dist")
    if not built:
        return False
    return newest_mtime(starter / "src", starter / "public", starter / "index.html") > built


def discover_browser(explicit: Optional[str] = None) -> Optional[str]:
    if explicit:
        # The caller chose a browser: use exactly that one or report it missing
        path = Path(explicit).expanduser()
        if path.is_file() and os.access(path, os.X_OK):
            return str(path)
        return shutil.which(explicit)

    candidates: List[str] = []
    env_browser = os.environ.get("MAGA_BROWSER") or os.environ.get("OPENGAME_BROWSER")
    if env_browser:
        candidates.append(env_browser)

    # System Chrome / Edge / Chromium (macOS, Linux, Windows)
    candidates.extend(
        [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
            "google-chrome",
            "google-chrome-stable",
            "chromium",
            "chromium-browser",
            "microsoft-edge",
        ]
    )

    for c in candidates:
        p = Path(c)
        if p.is_file() and os.access(p, os.X_OK):
            return str(p)
        resolved = shutil.which(c)
        if resolved:
            return resolved

    # Playwright cache fallback (read-only lookup, never auto-install)
    for cache_root in (Path.home() / "Library" / "Caches" / "ms-playwright", Path.home() / ".cache" / "ms-playwright"):
        if not cache_root.exists():
            continue
        for pat in (
            "chromium-*/chrome-mac*/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
            "chromium-*/chrome-linux/chrome",
            "chromium_headless_shell-*/chrome-mac*/chrome-headless-shell",
            "chromium_headless_shell-*/chrome-linux/headless_shell",
        ):
            matches = sorted(cache_root.glob(pat), reverse=True)
            for m in matches:
                if m.is_file() and os.access(m, os.X_OK):
                    return str(m)
    return None


def scan_code_prop_inventory(project_dir: Path) -> Optional[Dict[str, Any]]:
    """Inspect static placement modules (`src/places/*/sites.ts` or `starter/src/places/*/sites.ts`).
    Counts static coordinate placements and honestly labels dynamic modules as `opaque` (never hiding them as 0).
    """
    roots = [project_dir / "src" / "places", project_dir / "starter" / "src" / "places"]
    site_files: List[Path] = []
    for r in roots:
        if r.exists():
            site_files.extend(sorted(r.rglob("sites.ts")))
            site_files.extend(sorted(r.rglob("sites.js")))
    if not site_files:
        return None

    total_placements = 0
    opaque_modules: List[str] = []
    module_counts: Dict[str, Any] = {}

    coord_re = re.compile(r"\[\s*-?\d+(?:\.\d+)?\s*,\s*-?\d+(?:\.\d+)?(?:\s*,\s*-?\d+(?:\.\d+)?)?\s*\]")
    dynamic_re = re.compile(r"\b(for\s*\(|while\s*\(|\.map\(|Math\.random|rng\()")

    for sf in site_files:
        rel = sf.relative_to(project_dir).as_posix()
        txt = sf.read_text(encoding="utf-8", errors="ignore")
        hits = len(coord_re.findall(txt))
        if hits == 0 and dynamic_re.search(txt):
            opaque_modules.append(rel)
            module_counts[rel] = "opaque"
        else:
            total_placements += hits
            module_counts[rel] = hits

    return {
        "modulesScanned": len(site_files),
        "staticPlacementsCount": total_placements,
        "opaqueModules": opaque_modules,
        "perModule": module_counts,
    }


def _unfilter_png_row(filter_type: int, row: bytearray, previous: bytes, bpp: int) -> bytes:
    """Undo one PNG scanline filter (types 0-4 of the PNG specification)."""
    if filter_type == 0:
        return bytes(row)
    if filter_type == 1:  # Sub
        for channel in range(bpp):
            row[channel::bpp] = bytes(accumulate(row[channel::bpp], lambda a, b: (a + b) & 0xFF))
        return bytes(row)
    if filter_type == 2:  # Up
        return bytes([(value + up) & 0xFF for value, up in zip(row, previous)])
    if filter_type == 3:  # Average
        for i, up in enumerate(previous):
            left = row[i - bpp] if i >= bpp else 0
            row[i] = (row[i] + ((left + up) >> 1)) & 0xFF
        return bytes(row)
    if filter_type == 4:  # Paeth
        for i, up in enumerate(previous):
            left, corner = (row[i - bpp], previous[i - bpp]) if i >= bpp else (0, 0)
            estimate = left + up - corner
            d_left, d_up, d_corner = abs(estimate - left), abs(estimate - up), abs(estimate - corner)
            if d_left <= d_up and d_left <= d_corner:
                nearest = left
            else:
                nearest = up if d_up <= d_corner else corner
            row[i] = (row[i] + nearest) & 0xFF
        return bytes(row)
    raise ValueError(f"unknown PNG filter type {filter_type}")


def analyze_png_frame(path: Path, step: int = 4) -> Dict[str, Any]:
    """Measure color variety in an 8-bit RGB/RGBA PNG, sampling every step-th pixel on both axes.

    Raises ValueError for anything that is not a complete PNG of that kind.
    """
    data = path.read_bytes()
    if data[:8] != PNG_SIGNATURE:
        raise ValueError("not a PNG file")
    header: Optional[Tuple[int, ...]] = None
    compressed: List[bytes] = []
    offset = 8
    while offset + 8 <= len(data):
        length, kind = struct.unpack_from(">I4s", data, offset)
        body = data[offset + 8 : offset + 8 + length]
        if kind == b"IHDR" and len(body) == 13:
            header = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            compressed.append(body)
        elif kind == b"IEND":
            break
        offset += 12 + length
    if header is None:
        raise ValueError("PNG has no valid IHDR chunk")
    width, height, bit_depth, color_type, _, _, interlace = header
    if bit_depth != 8 or color_type not in (2, 6) or interlace != 0 or not width or not height:
        raise ValueError(f"unsupported PNG (bitDepth={bit_depth}, colorType={color_type}, interlace={interlace})")
    try:
        raw = zlib.decompress(b"".join(compressed))
    except zlib.error as exc:
        raise ValueError(f"corrupt PNG image data: {exc}") from exc

    bpp = 3 if color_type == 2 else 4
    stride = width * bpp
    if len(raw) < (stride + 1) * height:
        raise ValueError("PNG image data is truncated")
    buckets = set()
    count = 0
    luma_sum = 0.0
    luma_square_sum = 0.0
    previous = bytes(stride)
    for y in range(height):
        start = y * (stride + 1)
        previous = _unfilter_png_row(raw[start], bytearray(raw[start + 1 : start + 1 + stride]), previous, bpp)
        if y % step:
            continue
        jump = bpp * step
        for r, g, b in zip(previous[0::jump], previous[1::jump], previous[2::jump]):
            buckets.add((r >> 4, g >> 4, b >> 4))
            luma = 0.2126 * r + 0.7152 * g + 0.0722 * b
            luma_sum += luma
            luma_square_sum += luma * luma
            count += 1
    mean = luma_sum / count
    return {
        "width": width,
        "height": height,
        "sampledPixels": count,
        "distinctBuckets": len(buckets),
        "lumaStdDev": round(max(0.0, luma_square_sum / count - mean * mean) ** 0.5, 2),
    }


def is_uniform_frame(stats: Dict[str, Any]) -> bool:
    return stats["distinctBuckets"] < MIN_DISTINCT_COLOR_BUCKETS or stats["lumaStdDev"] < MIN_LUMA_STD_DEV


def is_blank_canvas(stats: Dict[str, Any]) -> bool:
    """Looser than is_uniform_frame(), because a flat-color game may legitimately draw with 2-7 colors."""
    buckets = stats["distinctBuckets"]
    return buckets < 2 or (buckets < MIN_DISTINCT_COLOR_BUCKETS and stats["lumaStdDev"] < MIN_LUMA_STD_DEV)


def find_play_loop_defect(play: Dict[str, Any]) -> Optional[Tuple[str, str]]:
    """(reason, message) when the game did not run after the probe started it and sent input."""
    ticks = play.get("ticksDelta")
    frames = play.get("rafDelta") or 0
    window = f"in {play.get('sampleMs')}ms after start (via {play.get('startMethod') or 'no start control'}) and key input"
    status = f"status {play.get('statusBefore') or 'not reported'} -> {play.get('statusAfter') or 'not reported'}"
    if ticks is not None and ticks <= 0:
        return "PLAY_LOOP_STALLED", f"fixedTicks did not advance {window} ({status})."
    if ticks is None and frames <= 0:
        if not play.get("offscreenCanvas"):
            return "PLAY_LOOP_STALLED", f"The page ran no animation frame {window} ({status})."
        # A worker's frames cannot be counted from the page, so the probe has to see the canvas pixels change instead
        if play.get("offscreenCanvasChanged") is not True:
            return (
                "PLAY_LOOP_STALLED",
                f"The page ran no animation frame and the worker-rendered canvas was not seen to change {window} ({status}). "
                "If the game is running, report its fixedTicks in window.__MAGA_QA__.",
            )
    if play.get("started") is False:
        return (
            "PLAY_LOOP_STALLED",
            f"The game never left its waiting screen ({status}). Tried the QA start hook, a visible start button, "
            "Space and Enter.",
        )
    if play.get("retryTested") and play.get("retryOk") is False:
        errors = "; ".join(play.get("hookErrors") or [])
        return "RETRY_RESET_FAILED", f"The retry hook did not bring the game back to a running or waiting state. {errors}".rstrip()
    return None


def find_runtime_defect(
    frame: Dict[str, Any],
    liveness: Dict[str, Any],
    play_loop: Optional[Dict[str, Any]] = None,
    canvas: Optional[Dict[str, Any]] = None,
) -> Optional[Tuple[str, str]]:
    """(reason, message) when the page loaded but the game is blank or not running."""
    if is_uniform_frame(frame):
        return (
            "BLANK_OR_UNIFORM_FRAME",
            f"{DESKTOP_CAPTURE} is almost one flat color ({frame['distinctBuckets']} color buckets, "
            f"luma std dev {frame['lumaStdDev']}). The game rendered nothing visible.",
        )
    if canvas is not None and is_blank_canvas(canvas):
        return (
            "BLANK_OR_UNIFORM_CANVAS",
            f"The <canvas> itself is one flat color ({canvas['distinctBuckets']} color buckets, luma std dev "
            f"{canvas['lumaStdDev']}). Only the HTML around it is visible.",
        )
    if liveness.get("drawCalls") == 0:
        return "ZERO_DRAW_CALLS", "The game diagnostics report render.drawCalls=0, so the renderer drew nothing."

    ticks = liveness.get("ticksDelta")
    ticking = ticks is not None and ticks > 0
    frames = liveness.get("rafFrames") or 0
    played = bool(play_loop) and ((play_loop.get("ticksDelta") or 0) > 0 or (play_loop.get("rafDelta") or 0) >= 2)
    # A worker-rendered canvas is only excused while a play_loop probe is present to verify pixel change (a reported counter of 0 or omitted play_loop is a stall).
    uncountable = bool(liveness.get("offscreenCanvas")) and ticks is None and play_loop is not None
    if frames < 2 and not ticking and not played and not uncountable:
        return (
            "RENDER_LOOP_STALLED",
            f"The page ran {frames} animation frame(s) in {liveness.get('sampleMs')}ms, so its game loop is not running.",
        )
    if play_loop is not None:
        # A measured play loop is stronger evidence than two readings of the title screen
        return find_play_loop_defect(play_loop)
    status = str(liveness.get("status") or "").strip().lower()
    if ticks is not None and not ticking and not liveness.get("paused") and (not status or status in RUNNING_STATUSES):
        return (
            "SIMULATION_STALLED",
            f"fixedTicks did not advance in {liveness.get('sampleMs')}ms (status={status or 'not reported'}). "
            "If the game is waiting on a title screen, report a status such as 'ready' in window.__GAME_DIAGNOSTICS__.",
        )
    return None


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


def _start_ephemeral_server(directory: Path) -> Tuple[http.server.ThreadingHTTPServer, str]:
    handler = functools.partial(_QuietHandler, directory=str(directory))
    # Threaded: Chrome holds idle preconnect sockets open, which would stall a single-threaded server
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{port}/"


def _node_has_websocket(node_bin: str) -> bool:
    try:
        proc = subprocess.run(
            [node_bin, "-e", "process.exit(typeof WebSocket === 'function' && typeof fetch === 'function' ? 0 : 1)"],
            capture_output=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return proc.returncode == 0


def _signal_group(proc: "subprocess.Popen[str]", sig: int) -> None:
    """Signal the probe together with the browser it spawned."""
    try:
        if hasattr(os, "killpg"):
            os.killpg(proc.pid, sig)
        else:
            proc.send_signal(sig)
    except (ProcessLookupError, PermissionError):
        pass


def _stop_probe(proc: "subprocess.Popen[str]") -> None:
    if proc.poll() is None:
        proc.terminate()  # The probe's own handler closes Chrome and removes its profile
        try:
            proc.communicate(timeout=PROBE_SHUTDOWN_GRACE_SEC)
        except subprocess.TimeoutExpired:
            pass
    # Whatever is left in the group (hung probe, orphaned Chrome) is killed
    _signal_group(proc, getattr(signal, "SIGKILL", signal.SIGTERM))
    try:
        proc.communicate(timeout=PROBE_SHUTDOWN_GRACE_SEC)
    except (subprocess.TimeoutExpired, ValueError):
        pass


def _remove_tree(path: Path) -> None:
    for _ in range(20):
        shutil.rmtree(path, ignore_errors=True)
        if not path.exists():
            return
        time.sleep(0.15)


def _run_probe(cmd: List[str], timeout_sec: float) -> Tuple[int, Dict[str, Any]]:
    """Run the CDP probe and return (exit code, parsed JSON). Never leaves Chrome or its profile directory behind."""
    profile_dir = Path(tempfile.mkdtemp(prefix="maga-cdp-"))
    proc: Optional["subprocess.Popen[str]"] = None
    try:
        proc = subprocess.Popen(
            [*cmd, "--user-data-dir", str(profile_dir)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            start_new_session=True,
        )
        try:
            stdout, stderr = proc.communicate(timeout=timeout_sec)
        except subprocess.TimeoutExpired:
            return 1, {"status": "FAIL", "reason": "PROBE_TIMEOUT", "message": f"CDP probe exceeded {timeout_sec:g}s."}
        try:
            data = json.loads(stdout)
            if not isinstance(data, dict):
                raise ValueError("probe output is not an object")
        except ValueError:
            return proc.returncode or 1, {
                "status": "FAIL",
                "reason": "PROBE_ERROR",
                "message": f"CDP probe exited with {proc.returncode} without a JSON result. {stderr.strip()[:800]}",
            }
        return proc.returncode, data
    finally:
        if proc is not None:
            _stop_probe(proc)
        _remove_tree(profile_dir)


def run_verify(
    project_dir: Path,
    url: Optional[str] = None,
    browser_override: Optional[str] = None,
    ship: bool = False,
    timeout_sec: float = PROBE_TIMEOUT_SEC,
) -> Tuple[int, Dict[str, Any]]:
    project_dir = project_dir.resolve()
    if not project_dir.is_dir():
        return 2, {
            "status": "ERROR",
            "reason": f"Project directory does not exist: {project_dir}",
            "projectDir": str(project_dir),
        }
    content_hash = compute_project_content_hash(project_dir)
    probe_hash = compute_file_sha256(CDP_PROBE_PATH) if CDP_PROBE_PATH.exists() else "missing"
    code_inventory = scan_code_prop_inventory(project_dir)

    def not_run(reason: str) -> Tuple[int, Dict[str, Any]]:
        return 3, {
            "status": "NOT_RUN",
            "reason": reason,
            "projectDir": str(project_dir),
            "buildContentSha256": content_hash,
            "codePropInventory": code_inventory,
        }

    browser = discover_browser(browser_override)
    if not browser:
        if browser_override:
            return not_run(f"--browser '{browser_override}' does not exist or is not executable (no fallback browser is used).")
        return not_run(
            "No local Chrome/Edge/Chromium browser found (set --browser or MAGA_BROWSER; auto-install is disabled)."
        )
    node_bin = shutil.which("node")
    if not node_bin:
        return not_run("No Node.js binary found on PATH.")
    if not _node_has_websocket(node_bin):
        return not_run(f"{node_bin} has no built-in WebSocket/fetch (Node.js 22+ is required).")

    dist_dir = project_dir / "starter" / "dist"
    server: Optional[http.server.ThreadingHTTPServer] = None
    target_url = url
    if not target_url:
        if (dist_dir / "index.html").exists():
            server, target_url = _start_ephemeral_server(dist_dir)
        else:
            return not_run(
                f"No --url supplied and built bundle missing at {dist_dir / 'index.html'} (run `npm run build` first)."
            )

    capture_dir = project_dir / "qa" / "captures"
    external_url = url is not None
    dist_stale = False if external_url else is_dist_stale(project_dir)
    try:
        probe_rc, probe_data = _run_probe(
            [
                node_bin,
                str(CDP_PROBE_PATH),
                "--browser",
                browser,
                "--url",
                target_url,
                "--capture-dir",
                str(capture_dir),
            ],
            timeout_sec,
        )
    finally:
        if server is not None:
            server.shutdown()
            server.server_close()

    if probe_rc == 3:
        return not_run(str(probe_data.get("message") or "CDP probe could not run."))
    probe_ok = probe_rc == 0 and probe_data.get("ok") is True

    reason: Optional[str] = None
    message: Optional[str] = None
    frame_stats: Optional[Dict[str, Any]] = None
    play_loop = probe_data.get("playLoop") if isinstance(probe_data.get("playLoop"), dict) else None
    canvas_check: Dict[str, Any] = {"checked": False}
    if not probe_ok:
        reason, message = probe_data.get("reason", "PROBE_ERROR"), probe_data.get("message")
    else:
        try:
            frame_stats = analyze_png_frame(capture_dir / DESKTOP_CAPTURE)
            canvas_stats = None
            if probe_data.get("canvasRect"):
                canvas_stats = analyze_png_frame(capture_dir / CANVAS_CAPTURE)
                canvas_check = {
                    "checked": True,
                    "blank": is_blank_canvas(canvas_stats),
                    "rect": probe_data["canvasRect"],
                    **canvas_stats,
                }
            else:
                canvas_check["note"] = "No visible <canvas> of at least 32x32px while the game was running."
        except (OSError, ValueError) as exc:
            reason, message = "CAPTURE_UNREADABLE", f"Could not analyze the browser captures: {exc}"
        else:
            reason, message = find_runtime_defect(
                frame_stats, probe_data.get("liveness") or {}, play_loop, canvas_stats
            ) or (None, None)

    visual_report: Dict[str, Any] = {
        "schemaVersion": "1.4.0",
        "status": "FAIL",
        "reason": reason,
        "message": message,
        "targetUrl": url or "starter/dist",
        "externalUrl": external_url,
        "httpStatus": probe_data.get("httpStatus"),
        "gameDetected": probe_data.get("gameDetected"),
        "distStale": dist_stale,
        # Never bind this project's hash to a page that was served from somewhere else
        "buildContentSha256": None if external_url else content_hash,
        "probeSha256": probe_hash,
        "browserUsed": browser,
        "rendererString": probe_data.get("rendererString", ""),
        "rendererType": probe_data.get("rendererType", "unknown"),
        "frameTimeGateExempt": bool(probe_data.get("frameTimeGateExempt", False)),
        "hudClipped": bool(probe_data.get("hudClipped", False)),
        "desktop": probe_data.get("desktop", {}),
        "mobile": probe_data.get("mobile", {}),
        "consoleErrors": probe_data.get("consoleErrors", []),
        "pageExceptions": probe_data.get("pageExceptions", []),
        "webgpuErrors": probe_data.get("webgpuErrors", []),
        "diagnostics": probe_data.get("diagnostics"),
        "liveness": probe_data.get("liveness"),
        "playLoop": play_loop,
        "frameStats": frame_stats,
        "canvasBlankCheck": canvas_check,
        "evidenceHashes": probe_data.get("captures", {}),
        "humanVisualSignOff": "pending",
    }
    if code_inventory is not None:
        visual_report["codePropInventory"] = code_inventory

    # Determine pass/fail from runtime probe signals
    runtime_ok = probe_ok and reason is None and not (
        visual_report["consoleErrors"]
        or visual_report["pageExceptions"]
        or visual_report["webgpuErrors"]
        or visual_report["hudClipped"]
    )
    visual_report["status"] = "PASS" if runtime_ok else "FAIL"

    # Written on failure too, so an older passing report can never stand in for this run
    qa_dir = project_dir / "qa"
    qa_dir.mkdir(parents=True, exist_ok=True)
    report_path = qa_dir / "visual-report.json"
    report_path.write_text(json.dumps(visual_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lint_report: Optional[Dict[str, Any]] = None
    if ship:
        import opengame_lint

        lint_report = opengame_lint.lint_project(project_dir, ship=True)

    passed = runtime_ok and (
        not ship
        or (not external_url and not dist_stale and lint_report is not None and lint_report["status"] == "PASS")
    )
    if reason is None and ship and dist_stale:
        reason = "DIST_STALE"
    if reason is None and ship and external_url:
        reason = "EXTERNAL_URL_NOT_SHIPPABLE"
        message = "A page served from --url cannot be tied to this project's sources. Run verify --ship without --url."
    return (0 if passed else 1), {
        "status": "PASS" if passed else "FAIL",
        "reason": reason,
        "message": message,
        "projectDir": str(project_dir),
        "externalUrl": external_url,
        "distStale": dist_stale,
        "reportPath": str(report_path),
        "buildContentSha256": visual_report["buildContentSha256"],
        "rendererType": visual_report["rendererType"],
        "hudClipped": visual_report["hudClipped"],
        "consoleErrorsCount": len(visual_report["consoleErrors"]),
        "pageExceptionsCount": len(visual_report["pageExceptions"]),
        "webgpuErrorsCount": len(visual_report["webgpuErrors"]),
        "liveness": visual_report["liveness"],
        "playLoop": play_loop,
        "frameStats": frame_stats,
        "canvasBlankCheck": canvas_check,
        "evidenceHashes": visual_report["evidenceHashes"],
        "humanVisualSignOff": "pending",
        "lintShip": lint_report,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="maga verify",
        description="Run zero-dependency headless CDP verification and write hash-bound qa/visual-report.json.",
    )
    parser.add_argument("--project", required=True, help="Path to MAGA project directory")
    parser.add_argument("--url", default=None, help="Check a page served elsewhere instead of starter/dist. The report is marked externalUrl and cannot satisfy --ship")
    parser.add_argument("--browser", default=None, help="Optional explicit Chrome/Edge executable path")
    parser.add_argument("--ship", action="store_true", help="Also run `maga lint --ship` after probe")
    parser.add_argument("--json", action="store_true", help="Emit JSON summary")
    ns = parser.parse_args(argv)

    def on_sigterm(_signum: int, _frame: Any) -> None:
        raise SystemExit(143)  # Unwind through finally blocks so Chrome and its profile are cleaned up

    on_main_thread = threading.current_thread() is threading.main_thread()
    previous_handler = signal.signal(signal.SIGTERM, on_sigterm) if on_main_thread else None
    try:
        rc, result = run_verify(
            project_dir=Path(ns.project),
            url=ns.url,
            browser_override=ns.browser,
            ship=ns.ship,
        )
    finally:
        if on_main_thread:
            signal.signal(signal.SIGTERM, previous_handler)
    if ns.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['status']}] MAGA Verify — {result.get('projectDir')}")
        if result["status"] in ("NOT_RUN", "ERROR"):
            print(f"  Reason: {result.get('reason')}")
        elif result["status"] in ("PASS", "FAIL"):
            if result.get("reportPath"):
                print(
                    f"  Report: {result['reportPath']} | renderer={result.get('rendererType')} | "
                    f"hudClipped={result.get('hudClipped')} | consoleErrors={result.get('consoleErrorsCount')} | "
                    f"webgpuErrors={result.get('webgpuErrorsCount')}"
                )
                play = result.get("playLoop")
                if play:
                    retry = play.get("retryOk") if play.get("retryTested") else "not tested"
                    print(
                        f"  Play loop: started={play.get('started')} via {play.get('startMethod') or 'none'} | "
                        f"ticksDelta={play.get('ticksDelta')} | rafDelta={play.get('rafDelta')} | retryOk={retry} | "
                        f"status {play.get('statusBefore')} -> {play.get('statusAfter')}"
                    )
                bound = f"{result['buildContentSha256'][:16]}..." if result.get("buildContentSha256") else "none (external URL)"
                print(f"  buildContentSha256: {bound} | humanVisualSignOff=pending (a pass here is not visual approval)")
            if result.get("reason"):
                print(f"  Error: {result['reason']} {result.get('message') or ''}".rstrip())
            if result.get("distStale"):
                print("  Warning: starter/dist is older than the starter sources; rebuild before shipping.")
            if result.get("lintShip"):
                ls = result["lintShip"]
                print(
                    f"  Lint (--ship): {ls['status']} "
                    f"(critical={ls['summary']['critical']}, errors={ls['summary']['errors']}, warnings={ls['summary']['warnings']})"
                )
    return rc


if __name__ == "__main__":
    sys.exit(main())
