#!/usr/bin/env python3
"""MAGA End-to-End Self-Test & Regression Suite.

Executes `route_stack.py`, `init_game.py`, `opengame_lint.py`, and the unified
`opengame.py` / `bin/maga` CLI in isolated temporary directories across all
11 target profiles, starter scaffolding checks, doctor/choices diagnostics, and
intentional violation scenarios to prove deterministic PASS/FAIL gate behavior.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT_DIR / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import opengame
import opengame_verify
import route_stack

BIN_CLI = ROOT_DIR / "bin" / "maga"
COMPAT_BIN_CLI = ROOT_DIR / "bin" / "opengame"
UNIFIED_CLI = SCRIPTS_DIR / "opengame.py"
ROUTE_CLI = SCRIPTS_DIR / "route_stack.py"
INIT_CLI = SCRIPTS_DIR / "init_game.py"
LINT_CLI = SCRIPTS_DIR / "opengame_lint.py"

EXPECTED_STARTER_FILES: Dict[str, List[str]] = {
    "threejs-webgpu": [
        "starter/package.json",
        "starter/index.html",
        "starter/tsconfig.json",
        "starter/src/main.ts",
        "starter/src/runtime/shaderBudget.ts",
        "starter/src/runtime/chunkStreamer.ts",
        "starter/src/runtime/crowdTier.ts",
        "starter/qa/playwright-smoke.mjs",
    ],
    "threejs-webgl": [
        "starter/package.json",
        "starter/index.html",
        "starter/tsconfig.json",
        "starter/src/main.ts",
        "starter/src/runtime/shaderBudget.ts",
        "starter/src/runtime/chunkStreamer.ts",
        "starter/src/runtime/crowdTier.ts",
        "starter/qa/playwright-smoke.mjs",
    ],
    "phaser4": [
        "starter/package.json",
        "starter/index.html",
        "starter/tsconfig.json",
        "starter/src/main.ts",
    ],
    "defold": [
        "starter/game.project",
        "starter/main/main.collection",
        "starter/main/player.script",
    ],
    "cocos-creator": [
        "starter/package.json",
        "starter/settings/v2/packages/project.json",
        "starter/assets/scripts/OpenGameBootstrap.ts",
    ],
    "renpy": [
        "starter/game/options.rpy",
        "starter/game/opengame_state.rpy",
        "starter/game/script.rpy",
    ],
    "roblox": [
        "starter/default.project.json",
        "starter/rokit.toml",
        "starter/pesde.toml",
        "starter/src/shared/Constants.luau",
        "starter/src/server/init.server.luau",
        "starter/src/client/init.client.luau",
    ],
    "uefn": [
        "starter/OpenGameProfile.json",
        "starter/Content/open_game_bootstrap.verse",
    ],
    "godot4": [
        "starter/project.godot",
        "starter/scenes/main.tscn",
        "starter/scripts/player_controller.gd",
    ],
    "unity6": [
        "starter/Assets/Scripts/OpenGameBootstrap.cs",
        "starter/ProjectSettings/OpenGameProfile.json",
    ],
    "unreal5": [
        "starter/Config/OpenGameProfile.json",
        "starter/Source/OpenGameStarter/OpenGameConstants.h",
    ],
}


def run_cli(script: Path, args: List[str], env: Optional[Dict[str, str]] = None) -> Tuple[int, str, str]:
    proc = subprocess.run(
        [sys.executable, str(script)] + args,
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    return proc.returncode, proc.stdout, proc.stderr


def run_bin(args: List[str], env: Optional[Dict[str, str]] = None) -> Tuple[int, str, str]:
    proc = subprocess.run(
        [str(BIN_CLI)] + args,
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    return proc.returncode, proc.stdout, proc.stderr


def load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def codes_of(report: Dict[str, Any]) -> List[str]:
    return sorted({f["code"] for f in report["findings"]})


def run_lint_json(project_dir: Path) -> Tuple[int, Dict[str, Any]]:
    rc, out, err = run_cli(LINT_CLI, ["--project", str(project_dir), "--json"])
    if not out.strip():
        raise AssertionError(f"Empty linter output (rc={rc}, stderr={err})")
    return rc, json.loads(out)


def assert_codes(report: Dict[str, Any], expected_codes: List[str], label: str) -> None:
    found_codes = {f["code"] for f in report["findings"]}
    missing = [c for c in expected_codes if c not in found_codes]
    if missing:
        raise AssertionError(
            f"[{label}] Missing expected lint codes {missing}. Found: {sorted(found_codes)}\n"
            f"Findings: {json.dumps(report['findings'], ensure_ascii=False, indent=2)}"
        )


def run_lint_ship(project_dir: Path) -> Tuple[int, Dict[str, Any]]:
    rc, out, err = run_bin(["lint", "--project", str(project_dir), "--ship", "--json"])
    if not out.strip():
        raise AssertionError(f"Empty linter output (rc={rc}, stderr={err})")
    return rc, json.loads(out)


def write_visual_report(project_dir: Path, status: str = "PASS") -> None:
    """Stand-in for a browser run, bound to the current sources, for tests of other --ship rules."""
    path = project_dir / "qa/visual-report.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    save_json(
        path,
        {"status": status, "buildContentSha256": opengame_verify.compute_project_content_hash(project_dir)},
    )


def test_all_profiles(tmp_root: Path) -> List[str]:
    results: List[str] = []
    profile_route_cases = [
        ("threejs-webgpu", ["--genre", "open-world-action", "--dimension", "3d", "--target", "web", "--modeling", "hybrid"]),
        ("threejs-webgl", ["--genre", "arcade", "--dimension", "3d", "--target", "web-portal", "--modeling", "hybrid"]),
        ("phaser4", ["--genre", "metroidvania", "--dimension", "2d", "--target", "web", "--modeling", "procedural"]),
        ("defold", ["--genre", "arcade", "--dimension", "2d", "--target", "web-portal", "--open-source-only", "--modeling", "procedural"]),
        ("cocos-creator", ["--genre", "simulation", "--dimension", "2d", "--target", "miniapp", "--modeling", "procedural"]),
        ("renpy", ["--genre", "visual-novel", "--dimension", "2d", "--target", "desktop", "--modeling", "procedural"]),
        ("godot4", ["--genre", "metroidvania", "--dimension", "3d", "--target", "desktop", "--open-source-only"]),
        ("unity6", ["--genre", "action-rpg", "--dimension", "3d", "--target", "mobile", "--modeling", "hybrid"]),
        ("unreal5", ["--genre", "open-world-action", "--dimension", "3d", "--target", "desktop", "--photoreal"]),
        ("roblox", ["--genre", "battlegrounds", "--dimension", "3d", "--target", "roblox", "--modeling", "hybrid"]),
        ("uefn", ["--genre", "battlegrounds", "--dimension", "3d", "--target", "uefn", "--modeling", "hybrid"]),
    ]

    # Also prove web-portal + 2d routes to phaser4 (closing the old router-starter mismatch)
    rc_p2d, out_p2d, err_p2d = run_cli(
        ROUTE_CLI, ["--genre", "roguelike", "--dimension", "2d", "--target", "web-portal", "--json"]
    )
    assert rc_p2d == 0, f"route_stack failed for web-portal 2d: {err_p2d}"
    assert json.loads(out_p2d)["recommendation"]["profileId"] == "phaser4", "web-portal + 2d must route to phaser4"
    results.append("PASS [route:web-portal+2d] routes cleanly to phaser4")

    for profile_id, route_args in profile_route_cases:
        # 1. route_stack.py
        rc, out, err = run_cli(ROUTE_CLI, route_args + ["--json"])
        assert rc == 0, f"route_stack failed for {profile_id}: {err}"
        routed = json.loads(out)
        actual_pid = routed["recommendation"]["profileId"]
        assert actual_pid == profile_id, f"Expected route '{profile_id}', got '{actual_pid}'"
        assert routed.get("choiceTradeoffs"), f"Expected choiceTradeoffs in route output for {profile_id}"

        # 2. init_game.py (IR + starter)
        proj_dir = tmp_root / f"happy_{profile_id}"
        rc, out, err = run_cli(
            INIT_CLI,
            ["--dir", str(proj_dir), "--title", f"Sample {profile_id}", "--profile", profile_id, "--json"],
        )
        assert rc == 0, f"init_game failed for {profile_id}: {err}"
        for req_rel in (
            "maga.json",
            "bible/game-bible.md",
            "design/fun-spec.json",
            "world/world-spec.json",
            "assets/asset-manifest.json",
            "media/media-manifest.json",
            "narrative/quest-graph.json",
            "qa/edge-case-checklist.md",
        ):
            assert (proj_dir / req_rel).exists(), f"Missing initialized file {req_rel} in {proj_dir}"

        # 3. opengame_lint.py PASS
        rc, report = run_lint_json(proj_dir)
        assert rc == 0 and report["status"] == "PASS", (
            f"Happy path lint failed for {profile_id}: {json.dumps(report, ensure_ascii=False, indent=2)}"
        )
        results.append(f"PASS [happy:{profile_id}] route -> init -> lint (0 errors)")

    return results


def test_intentional_violations(tmp_root: Path) -> List[str]:
    results: List[str] = []

    def fresh_project(name: str, profile_id: str) -> Path:
        p = tmp_root / name
        rc, _, err = run_cli(INIT_CLI, ["--dir", str(p), "--title", name, "--profile", profile_id])
        assert rc == 0, f"init_game failed for {name}: {err}"
        return p

    # 1. Hunyuan3D KR/EU/UK License Block (CRITICAL)
    p1 = fresh_project("viol_hunyuan", "threejs-webgpu")
    m1 = load_json(p1 / "assets/asset-manifest.json")
    m1["assets"][0]["generator"] = "hunyuan3d-2.1"
    save_json(p1 / "assets/asset-manifest.json", m1)
    rc, rep = run_lint_json(p1)
    assert rc == 1 and rep["status"] == "FAIL", "Hunyuan3D violation must FAIL"
    assert rep["summary"]["critical"] >= 1, "Hunyuan3D violation must be CRITICAL"
    assert_codes(rep, ["LICENSE_BLOCKED_GENERATOR"], "hunyuan3d")
    results.append("PASS [violation:hunyuan3d] caught LICENSE_BLOCKED_GENERATOR (CRITICAL)")

    # 2. Cube 3D RAIL-MS Commercial License Block (CRITICAL)
    p2 = fresh_project("viol_cube3d", "roblox")
    m2 = load_json(p2 / "assets/asset-manifest.json")
    m2["assets"][0]["generator"] = "cube3d"
    save_json(p2 / "assets/asset-manifest.json", m2)
    rc, rep = run_lint_json(p2)
    assert rc == 1 and rep["status"] == "FAIL", "Cube3D commercial violation must FAIL"
    assert rep["summary"]["critical"] >= 1, "Cube3D commercial violation must be CRITICAL"
    assert_codes(rep, ["LICENSE_RESTRICTED_COMMERCIAL"], "cube3d")
    results.append("PASS [violation:cube3d] caught LICENSE_RESTRICTED_COMMERCIAL (CRITICAL)")

    # 3. Roblox 20k Polygon Hard Cap & 4-bone Limit Exceeded
    p3 = fresh_project("viol_roblox_tris", "roblox")
    m3 = load_json(p3 / "assets/asset-manifest.json")
    m3["assets"][0]["triangles"] = 24500
    m3["assets"][0]["bonesPerVertex"] = 6
    save_json(p3 / "assets/asset-manifest.json", m3)
    rc, rep = run_lint_json(p3)
    assert rc == 1 and rep["status"] == "FAIL", "Roblox 20k tri cap violation must FAIL"
    assert_codes(rep, ["ROBLOX_MESHPART_HARD_CAP", "ASSET_CHARACTER_TRIS_EXCEEDED", "ASSET_BONES_PER_VERTEX_EXCEEDED"], "roblox_tris")
    results.append("PASS [violation:roblox_20k_tris] caught ROBLOX_MESHPART_HARD_CAP & 4-bone cap")

    # 4. Coordinate & Unit Mismatch (meter/LH passed to Roblox stud/RH profile)
    p4 = fresh_project("viol_coords", "roblox")
    w4 = load_json(p4 / "world/world-spec.json")
    w4["coordinates"]["handedness"] = "left"
    w4["coordinates"]["unitName"] = "meter"
    w4["coordinates"]["unitMeters"] = 1.0
    save_json(p4 / "world/world-spec.json", w4)
    rc, rep = run_lint_json(p4)
    assert rc == 1 and rep["status"] == "FAIL", "Coordinate mismatch must FAIL"
    assert_codes(rep, ["WORLD_COORDINATE_MISMATCH", "WORLD_UNIT_MISMATCH"], "coords")
    results.append("PASS [violation:coord_unit_mismatch] caught WORLD_COORDINATE_MISMATCH & WORLD_UNIT_MISMATCH")

    # 5. Spawn Out of Bounds + Prop Overlap + Negative Scale
    p5 = fresh_project("viol_geometry", "threejs-webgpu")
    w5 = load_json(p5 / "world/world-spec.json")
    w5["spawns"][0]["position"] = [999.0, 0.5, 0.0]  # out of bounds
    w5["props"][0]["position"] = list(w5["spawns"][1]["position"])  # exact overlap with npc_guide_01
    w5["props"][1]["scale"] = [-1.0, 1.0, 1.0]  # negative scale
    save_json(p5 / "world/world-spec.json", w5)
    rc, rep = run_lint_json(p5)
    assert rc == 1 and rep["status"] == "FAIL", "World geometry violations must FAIL"
    assert_codes(rep, ["WORLD_SPAWN_OUT_OF_BOUNDS", "WORLD_ENTITY_OVERLAP", "WORLD_NEGATIVE_SCALE"], "geometry")
    results.append("PASS [violation:world_geometry] caught OOB spawn, entity overlap, and negative scale")

    # 6. Quest Graph Cycle + Unreachable Quest
    p6 = fresh_project("viol_quest_cycle", "godot4")
    q6 = load_json(p6 / "narrative/quest-graph.json")
    q6["quests"][3]["nextQuests"] = ["q_01_arrival"]  # creates cycle q_01 -> q_02a -> q_03 -> q_01
    q6["quests"].append(
        {
            "id": "q_99_orphan",
            "title": "Orphan Side Quest",
            "kind": "side",
            "zoneId": "zone_hub_plaza",
            "npcId": None,
            "stateBasedTracking": True,
            "preconditions": [],
            "nextQuests": ["q_03_citadel_climax"],
            "failForwardQuests": [],
            "isTerminal": False,
        }
    )
    save_json(p6 / "narrative/quest-graph.json", q6)
    rc, rep = run_lint_json(p6)
    assert rc == 1 and rep["status"] == "FAIL", "Quest cycle & unreachable quest must FAIL"
    assert_codes(rep, ["QUEST_CYCLE_DETECTED", "QUEST_UNREACHABLE"], "quest_cycle")
    results.append("PASS [violation:quest_cycle_unreachable] caught QUEST_CYCLE_DETECTED & QUEST_UNREACHABLE")

    # 7. Quest Softlock Dead-End + Unprotected Non-Essential NPC
    p7 = fresh_project("viol_quest_softlock", "unity6")
    q7 = load_json(p7 / "narrative/quest-graph.json")
    q7["npcs"][0]["essential"] = False
    q7["npcs"][0]["fallbackProxy"] = None
    q7["npcs"][0]["failForwardQuestId"] = None
    q7["quests"][1]["failForwardQuests"] = []
    q7["quests"][2]["nextQuests"] = []  # dead-end non-terminal quest
    save_json(p7 / "narrative/quest-graph.json", q7)
    rc, rep = run_lint_json(p7)
    assert rc == 1 and rep["status"] == "FAIL", "Softlock & unprotected NPC must FAIL"
    assert_codes(rep, ["QUEST_SOFTLOCK_DEAD_END", "QUEST_UNPROTECTED_NPC_SOFTLOCK"], "quest_softlock")
    results.append("PASS [violation:quest_softlock_npc] caught QUEST_SOFTLOCK_DEAD_END & QUEST_UNPROTECTED_NPC_SOFTLOCK")

    # 8. Roblox Missing Server Authority & Session Lock (CRITICAL)
    p8 = fresh_project("viol_roblox_guards", "roblox")
    c8 = load_json(p8 / "maga.json")
    c8["safetyGuards"]["server_authority"] = False
    c8["safetyGuards"]["datastore_session_lock"] = False
    save_json(p8 / "maga.json", c8)
    rc, rep = run_lint_json(p8)
    assert rc == 1 and rep["status"] == "FAIL", "Missing Roblox Server Authority must FAIL"
    assert rep["summary"]["critical"] >= 2, "Missing server_authority & datastore_session_lock must be CRITICAL"
    assert_codes(rep, ["SAFETY_GUARD_MISSING"], "roblox_guards")
    results.append("PASS [violation:roblox_server_authority] caught missing server_authority & datastore_session_lock (CRITICAL)")

    # 9. Raw unprocessed Tripo mesh (postprocessed: false -> CRITICAL FAIL)
    p9 = tmp_root / "viol_tripo_raw"
    rc, _, err = run_cli(
        INIT_CLI,
        ["--dir", str(p9), "--title", "Raw Tripo", "--profile", "threejs-webgpu", "--modeling", "hybrid-tripo"],
    )
    assert rc == 0, f"init_game failed for viol_tripo_raw: {err}"
    m9 = load_json(p9 / "assets/asset-manifest.json")
    m9["assets"][0]["generator"] = "tripo"
    m9["assets"][0]["postprocessed"] = False
    save_json(p9 / "assets/asset-manifest.json", m9)
    rc, rep = run_lint_json(p9)
    assert rc == 1 and rep["status"] == "FAIL", "Unprocessed raw Tripo mesh must FAIL lint"
    assert rep["summary"]["critical"] >= 1, "RAW_AI_MESH_UNPROCESSED must be CRITICAL"
    assert_codes(rep, ["RAW_AI_MESH_UNPROCESSED"], "tripo_raw")
    results.append("PASS [violation:tripo_unprocessed] caught RAW_AI_MESH_UNPROCESSED (CRITICAL)")

    # 10. Raw unprocessed Meshy mesh (postprocessed: false -> CRITICAL FAIL)
    p10 = tmp_root / "viol_meshy_raw"
    rc, _, err = run_cli(
        INIT_CLI,
        ["--dir", str(p10), "--title", "Raw Meshy", "--profile", "threejs-webgl", "--modeling", "hybrid-meshy"],
    )
    assert rc == 0, f"init_game failed for viol_meshy_raw: {err}"
    m10 = load_json(p10 / "assets/asset-manifest.json")
    m10["assets"][0]["generator"] = "meshy"
    m10["assets"][0]["postprocessed"] = False
    save_json(p10 / "assets/asset-manifest.json", m10)
    rc, rep = run_lint_json(p10)
    assert rc == 1 and rep["status"] == "FAIL", "Unprocessed raw Meshy mesh must FAIL lint"
    assert rep["summary"]["critical"] >= 1, "RAW_AI_MESH_UNPROCESSED must be CRITICAL"
    assert_codes(rep, ["RAW_AI_MESH_UNPROCESSED"], "meshy_raw")
    results.append("PASS [violation:meshy_unprocessed] caught RAW_AI_MESH_UNPROCESSED (CRITICAL)")

    # 11. Omitted postprocessed field on tripo/meshy is now blocked (RAW_AI_MESH_UNPROCESSED CRITICAL)
    p11 = fresh_project("viol_missing_postprocessed_field", "threejs-webgpu")
    m11 = load_json(p11 / "assets/asset-manifest.json")
    m11["assets"][0]["generator"] = "tripo"
    m11["assets"][0].pop("postprocessed", None)
    save_json(p11 / "assets/asset-manifest.json", m11)
    rc, rep = run_lint_json(p11)
    assert rc == 1 and rep["status"] == "FAIL", (
        f"Tripo asset omitting postprocessed must FAIL with RAW_AI_MESH_UNPROCESSED: {rep}"
    )
    assert rep["summary"]["critical"] >= 1
    assert_codes(rep, ["RAW_AI_MESH_UNPROCESSED"], "missing_postprocessed")
    results.append("PASS [violation:missing_postprocessed] omitted postprocessed on tripo blocked (RAW_AI_MESH_UNPROCESSED)")

    # 12. 2D Phaser 4 profile rejects 3D mesh polygon count & disallowed .glb format
    p12 = fresh_project("viol_phaser4_3d_mesh", "phaser4")
    m12 = load_json(p12 / "assets/asset-manifest.json")
    m12["assets"][0]["format"] = ".glb"
    m12["assets"][0]["triangles"] = 5000
    save_json(p12 / "assets/asset-manifest.json", m12)
    rc, rep = run_lint_json(p12)
    assert rc == 1 and rep["status"] == "FAIL", "3D mesh in 2D phaser4 profile must FAIL"
    assert_codes(rep, ["ASSET_FORMAT_DISALLOWED", "ASSET_CHARACTER_TRIS_EXCEEDED"], "phaser4_3d_mesh")
    results.append("PASS [violation:phaser4_2d_enforcement] caught .glb & 3D tris in 2D phaser4 profile")

    # 13. UEFN missing 100k memory cap / server authority guard triggers CRITICAL
    p13 = fresh_project("viol_uefn_guards", "uefn")
    c13 = load_json(p13 / "maga.json")
    c13["safetyGuards"]["uefn_memory_cap_100k"] = False
    c13["safetyGuards"]["server_authority"] = False
    save_json(p13 / "maga.json", c13)
    rc, rep = run_lint_json(p13)
    assert rc == 1 and rep["status"] == "FAIL", "Missing UEFN critical guards must FAIL"
    assert rep["summary"]["critical"] >= 2, "Missing uefn_memory_cap_100k & server_authority must be CRITICAL"
    assert_codes(rep, ["SAFETY_GUARD_MISSING"], "uefn_guards")
    results.append("PASS [violation:uefn_critical_guards] caught missing uefn_memory_cap_100k & server_authority (CRITICAL)")

    # 14. Gate E Audio License Firewall (Meta AudioGen CC-BY-NC, Udio, Fish S2 Pro) -> CRITICAL
    p14 = fresh_project("viol_audio_license", "threejs-webgpu")
    mm14 = load_json(p14 / "media/media-manifest.json")
    mm14["audio"][0]["generator"] = "meta-audiogen"
    mm14["audio"][1]["generator"] = "udio"
    mm14["audio"][2]["generator"] = "fish-s2-pro"
    save_json(p14 / "media/media-manifest.json", mm14)
    rc, rep = run_lint_json(p14)
    assert rc == 1 and rep["status"] == "FAIL", "Blocked commercial audio generators must FAIL"
    assert rep["summary"]["critical"] >= 3, "meta-audiogen, udio, fish-s2-pro must be CRITICAL"
    assert_codes(rep, ["AUDIO_LICENSE_BLOCKED"], "audio_license")
    results.append("PASS [violation:audio_license_firewall] caught meta-audiogen, udio, fish-s2-pro (CRITICAL)")

    # 15. Gate E Technical Guardrails (raw .wav in web, unnormalized audio, inline MP4 in <=5MB portal)
    p15 = fresh_project("viol_media_tech", "phaser4")
    mm15 = load_json(p15 / "media/media-manifest.json")
    mm15["audio"][0]["format"] = ".wav"
    mm15["audio"][0]["normalized"] = False
    mm15["videos"][0]["inInitialBundle"] = True
    save_json(p15 / "media/media-manifest.json", mm15)
    rc, rep = run_lint_json(p15)
    assert rc == 1 and rep["status"] == "FAIL", "Raw .wav, unnormalized audio & inline portal video must FAIL"
    assert_codes(rep, ["AUDIO_UNCOMPRESSED_WEB", "AUDIO_NOT_NORMALIZED", "VIDEO_INLINE_BUNDLE_FORBIDDEN"], "media_tech")
    results.append("PASS [violation:media_gate_e_tech] caught web .wav, unnormalized audio & portal inline MP4")

    # 16. Gate E Open Discovery (arbitrary Apache-2.0 open-source generator passes + revenue cap warns only)
    p16 = tmp_root / "happy_open_discovery_media"
    rc, _, err = run_cli(
        INIT_CLI,
        [
            "--dir",
            str(p16),
            "--title",
            "Open Discovery Audio",
            "--profile",
            "renpy",
            "--audio",
            "open-discovery",
            "--video",
            "open-discovery",
        ],
    )
    assert rc == 0, f"init_game failed for open-discovery media: {err}"
    mm16 = load_json(p16 / "media/media-manifest.json")
    mm16["audio"][0]["generator"] = "future-oss-music-v3"
    mm16["audio"][0]["license"] = "Apache-2.0"
    mm16["audio"][1]["generator"] = "fish-drama-3"
    save_json(p16 / "media/media-manifest.json", mm16)
    rc, rep = run_lint_json(p16)
    assert rc == 0 and rep["status"] == "PASS", f"Open-discovery Apache-2.0 & revenue-cap warning should PASS: {rep}"
    assert_codes(rep, ["AUDIO_REVENUE_CAP_WARNING"], "open_discovery_warn")
    results.append("PASS [gate_e:open_discovery] allows custom Apache-2.0 OSS audio & warns on revenue cap")

    # 17. Gate 5-A Anti-Slop GIGO checks (bare t2i, ungrounded ref, 3/4 perspective view)
    p17 = fresh_project("viol_multiview_slop", "threejs-webgpu")
    m17 = load_json(p17 / "assets/asset-manifest.json")
    m17["assets"][0]["turnaround"]["generationMode"] = "t2i"
    m17["assets"][0]["turnaround"]["referenceGrounded"] = False
    m17["assets"][0]["turnaround"]["orthographic"] = False
    save_json(p17 / "assets/asset-manifest.json", m17)
    rc, rep = run_lint_json(p17)
    assert rc == 1 and rep["status"] == "FAIL", "Bare t2i / ungrounded / perspective turnaround must FAIL"
    assert_codes(rep, ["MULTIVIEW_T2I_SLOP_RISK", "MULTIVIEW_UNGROUNDED_REF", "MULTIVIEW_PERSPECTIVE_SLOP"], "multiview_slop")
    results.append("PASS [violation:multiview_anti_slop] caught bare t2i, ungrounded ref & 3/4 perspective slop")

    # 18. Happy path + Gate F violations for --fun-mode viral-mechanic (mechanics-only quest bypass + viralLoop.ts)
    rc_vr, vr_out, vr_err = run_cli(
        ROUTE_CLI, ["--genre", "viral-toy", "--dimension", "3d", "--target", "web-portal", "--json"]
    )
    assert rc_vr == 0, f"route viral-toy failed: {vr_err}"
    assert json.loads(vr_out)["recommendation"]["funMode"] == "viral-mechanic"

    p18 = tmp_root / "happy_viral_tofu"
    rc, _, err = run_cli(
        INIT_CLI,
        [
            "--dir",
            str(p18),
            "--title",
            "Dodge Tofu",
            "--profile",
            "threejs-webgl",
            "--genre",
            "viral-toy",
            "--fun-mode",
            "viral-mechanic",
            "--with-starter",
        ],
    )
    assert rc == 0, f"init viral-mechanic failed: {err}"
    assert (p18 / "design/fun-spec.json").exists(), "design/fun-spec.json must be created"
    assert (p18 / "starter/src/runtime/viralLoop.ts").exists(), "viralLoop.ts must be generated for viral-mechanic web starter"
    q18 = load_json(p18 / "narrative/quest-graph.json")
    assert q18.get("mode") == "mechanics-only", "viral-mechanic must set quest-graph mode='mechanics-only'"
    rc, rep = run_lint_json(p18)
    assert rc == 0 and rep["status"] == "PASS", f"viral-mechanic happy path must PASS: {rep}"
    results.append("PASS [happy:viral_mechanic] route -> init (mechanics-only + fun-spec + viralLoop.ts) -> lint PASS")

    # Mutate fun-spec to prove Gate F catches missing hook, bad escalation, slow retry & missing share line
    f18 = load_json(p18 / "design/fun-spec.json")
    f18["silent10sHook"] = ""
    f18["escalationBeats"] = [{"atSec": 10, "change": "only one"}]
    f18["shareArtifact"]["instantRetrySec"] = 5.0
    f18["shareArtifact"]["resultLineTemplate"] = ""
    save_json(p18 / "design/fun-spec.json", f18)
    rc, rep = run_lint_json(p18)
    assert rc == 1 and rep["status"] == "FAIL", "Broken viral fun-spec must FAIL Gate F"
    assert_codes(
        rep,
        ["FUN_HOOK_MISSING", "FUN_ESCALATION_MISSING", "FUN_SLOW_RETRY", "FUN_SHARE_ARTIFACT_MISSING"],
        "gate_f_viral",
    )
    results.append("PASS [violation:gate_f_viral_fun] caught missing hook, escalation, slow retry & share line")

    return results


def test_unified_cli_and_starters(tmp_root: Path) -> List[str]:
    results: List[str] = []

    # 1. opengame.py doctor --json
    rc, out, err = run_cli(UNIFIED_CLI, ["doctor", "--json"])
    assert rc == 0, f"opengame.py doctor --json failed: {err}"
    doc = json.loads(out)
    tool_ids = {t["id"] for t in doc["tools"]}
    expected_tools = {
        "python3",
        "node",
        "npm",
        "pnpm",
        "git",
        "blender",
        "openmodeling",
        "godot",
        "rojo",
        "rokit",
        "pesde",
        "lune",
        "gltf-transform",
        "ktx",
        "playwright",
        "inklecate",
        "defold",
        "renpy",
        "ffmpeg",
    }
    missing_tools = expected_tools - tool_ids
    assert not missing_tools, f"doctor missing expected tool checks: {sorted(missing_tools)}"
    assert set(doc["targetReadiness"].keys()) == set(EXPECTED_STARTER_FILES.keys()), "doctor targetReadiness must cover all 11 profiles"
    assert set(doc["modelingBackends"].keys()) == {
        "procedural",
        "hybrid-openmodeling",
        "hybrid-tripo",
        "hybrid-meshy",
        "manual-store",
    }, "doctor modelingBackends must cover all 5 first-class modeling backends"
    assert set(doc["audioBackends"].keys()) == {
        "procedural-audio",
        "hybrid-varco",
        "local-acestep",
        "cloud-audio-api",
        "open-discovery",
        "manual-daw-cc0",
    }, "doctor audioBackends must cover all 6 audio/BGM/TTS backends"
    assert {"TRIPO_API_KEY", "MESHY_API_KEY", "VARCO_API_KEY", "ELEVENLABS_API_KEY", "FISH_API_KEY", "SUNO_API_KEY", "XAI_API_KEY"}.issubset(set(doc["apiKeys"].keys())), (
        f"doctor apiKeys missing expected keys, got {sorted(doc['apiKeys'].keys())}"
    )
    for key_name, key_info in doc["apiKeys"].items():
        assert isinstance(key_info["set"], bool), f"{key_name}.set must be boolean"
        assert key_info["status"] in ("SET", "UNSET"), f"{key_name}.status must be SET or UNSET"

    # Verify doctor NEVER leaks API key values when set in env
    fake_env = dict(os.environ)
    fake_tripo_sentinel = "tripo_sentinel_never_print_9911"
    fake_meshy_sentinel = "meshy_sentinel_never_print_8822"
    fake_varco_sentinel = "varco_sentinel_never_print_7733"
    fake_xai_sentinel = "xai_sentinel_never_print_6644"
    fake_env["TRIPO_API_KEY"] = fake_tripo_sentinel
    fake_env["MESHY_API_KEY"] = fake_meshy_sentinel
    fake_env["VARCO_API_KEY"] = fake_varco_sentinel
    fake_env["XAI_API_KEY"] = fake_xai_sentinel
    rc_s, out_s, err_s = run_cli(UNIFIED_CLI, ["doctor"], env=fake_env)
    assert rc_s == 0, f"doctor with env keys failed: {err_s}"
    assert "TRIPO_API_KEY=SET" in out_s and "MESHY_API_KEY=SET" in out_s and "VARCO_API_KEY=SET" in out_s and "XAI_API_KEY=SET" in out_s, "doctor must report SET status"
    for sentinel in (fake_tripo_sentinel, fake_meshy_sentinel, fake_varco_sentinel, fake_xai_sentinel):
        assert sentinel not in out_s and sentinel not in err_s, f"doctor MUST NEVER print secret {sentinel}"
    results.append(f"PASS [cli:doctor] checked {len(tool_ids)} tools, {len(EXPECTED_STARTER_FILES)} profiles, 5 modeling & 6 audio backends (no secret leak)")

    # 2. opengame.py choices --topic web --json + --topic modeling --json + --topic all --json
    rc, out, err = run_cli(UNIFIED_CLI, ["choices", "--topic", "web", "--json"])
    assert rc == 0, f"opengame.py choices --topic web failed: {err}"
    web_choices = json.loads(out)
    assert "web" in web_choices["sections"] and len(web_choices["sections"]["web"]["comparison"]) >= 5
    metrics_blob = json.dumps(web_choices, ensure_ascii=False)
    assert "6.9" in metrics_blob and "0.5" in metrics_blob and "5MB" in metrics_blob, (
        "WebGL vs WebGPU comparison must include empirical iPhone first-frame & Poki <=5MB metrics"
    )

    rc, out, err = run_bin(["choices", "--topic", "modeling", "--json"])
    assert rc == 0, f"bin/maga choices --topic modeling --json failed: {err}"
    mod_choices = json.loads(out)
    mod_sec = mod_choices["sections"]["modeling"]
    mod_ids = [o["id"] for o in mod_sec["options"]]
    assert mod_ids == [
        "procedural",
        "hybrid-openmodeling",
        "hybrid-tripo",
        "hybrid-meshy",
        "manual-store",
    ], f"Expected 5 modeling backends in choices, got {mod_ids}"
    rc_txt, out_txt, err_txt = run_bin(["choices", "--topic", "modeling"])
    assert rc_txt == 0, f"bin/maga choices --topic modeling text failed: {err_txt}"
    for mid in ("procedural", "hybrid-openmodeling", "hybrid-tripo", "hybrid-meshy", "manual-store"):
        assert mid in out_txt, f"choices --topic modeling output missing '{mid}'"

    rc, out, err = run_cli(UNIFIED_CLI, ["choices", "--topic", "all", "--json"])
    assert rc == 0, f"opengame.py choices --topic all failed: {err}"
    all_choices = json.loads(out)
    for sec in ("web", "engine", "dimension", "modeling", "multiview", "world", "genre", "physics", "optimization", "audio", "video", "fun"):
        assert sec in all_choices["sections"], f"Missing choice section '{sec}'"
    assert "ideaToPlayableRule" in all_choices["sections"]["fun"], "fun choices must include ideaToPlayableRule"
    assert "openDiscoveryRule" in all_choices["sections"]["audio"], "audio choices must state openDiscoveryRule"
    assert "openDiscoveryRule" in all_choices["sections"]["video"], "video choices must state openDiscoveryRule"
    assert "antiSlopGigoRule" in all_choices["sections"]["multiview"], "multiview choices must include antiSlopGigoRule"
    assert len(all_choices["sections"]["multiview"].get("imageModels", [])) >= 5, "multiview choices must offer >=5 i2i image model options"
    assert "unity6Position" in all_choices["sections"]["engine"], "engine choices must clarify Unity 6 position"
    engine_choice_ids = {o["id"] for o in all_choices["sections"]["engine"]["options"]}
    assert engine_choice_ids == set(EXPECTED_STARTER_FILES.keys()), (
        f"choices --topic engine must cover all 11 profiles, got {sorted(engine_choice_ids)}"
    )
    assert len(all_choices["sections"]["modeling"]["licenseFirewall"]) >= 2, "modeling choices must document license firewall"
    assert len(all_choices["sections"]["audio"]["licenseFirewall"]) >= 4, "audio choices must document audio license firewall"
    results.append("PASS [cli:choices] verified web, engine (11), modeling (5), audio (6+open-discovery), video (5+open-discovery) & all")

    # 2b. Modeling backend end-to-end tests: route -> init -> lint PASS across all 5 + legacy 'hybrid'
    modeling_cases = [
        ("hybrid-openmodeling", "hybrid-openmodeling", "openmodeling", True),
        ("hybrid-tripo", "hybrid-tripo", "tripo", True),
        ("hybrid-meshy", "hybrid-meshy", "meshy", True),
        ("procedural", "procedural", "procedural", False),
        ("manual-store", "manual-store", "manual", False),
        ("hybrid", "hybrid-openmodeling", "openmodeling", True),
    ]
    for requested_mod, canonical_mod, expected_backend, expect_postprocess in modeling_cases:
        rc, r_out, r_err = run_bin(
            ["route", "--genre", "action-rpg", "--dimension", "3d", "--target", "web", "--modeling", requested_mod, "--json"]
        )
        assert rc == 0, f"route failed for --modeling {requested_mod}: {r_err}"
        routed = json.loads(r_out)
        assert routed["recommendation"]["modelingStrategy"] == canonical_mod
        assert routed["recommendation"]["modelingBackend"] == expected_backend
        assert f"--modeling {canonical_mod}" in routed["nextCommand"], (
            f"route nextCommand must include '--modeling {canonical_mod}': {routed['nextCommand']}"
        )

        m_dir = tmp_root / f"modeling_{requested_mod}"
        rc, i_out, i_err = run_bin(
            [
                "init",
                str(m_dir),
                "--profile",
                "threejs-webgpu",
                "--name",
                f"Mod {requested_mod}",
                "--genre",
                "action-rpg",
                "--modeling",
                requested_mod,
                "--with-starter",
                "--json",
            ]
        )
        assert rc == 0, f"init failed for --modeling {requested_mod}: {i_err}"
        cfg = load_json(m_dir / "maga.json")
        manifest = load_json(m_dir / "assets/asset-manifest.json")
        assert cfg["modeling"] == canonical_mod, f"maga.json modeling mismatch for {requested_mod}"
        assert cfg["modelingBackend"] == expected_backend, f"maga.json modelingBackend mismatch for {requested_mod}"
        assert manifest["defaults"]["generator"] == expected_backend, (
            f"asset-manifest defaults.generator mismatch for {requested_mod}: {manifest['defaults']}"
        )
        assert manifest["assets"][0]["generator"] == expected_backend, (
            f"hero asset generator mismatch for {requested_mod}: {manifest['assets'][0]}"
        )
        if expect_postprocess:
            for record in (manifest["assets"][0], manifest["defaults"]):
                assert record.get("postprocessed") == "pending", f"init must not claim post-processing for {requested_mod}: {record}"
            pp_steps = manifest["assets"][0].get("postprocessPipeline", [])
            for req_step in ("weld", "decimate", "lod", "ktx2", "meshopt"):
                assert req_step in pp_steps, f"Missing postprocess step '{req_step}' for {requested_mod}"

        rc, lint_rep = run_lint_json(m_dir)
        pending = "AI_MESH_POSTPROCESS_PENDING" in codes_of(lint_rep)
        assert pending is expect_postprocess, f"Draft must report planned AI meshes only for {requested_mod}: {codes_of(lint_rep)}"
        assert rc == 0 and lint_rep["status"] == "PASS", (
            f"Lint failed for --modeling {requested_mod}: {json.dumps(lint_rep, ensure_ascii=False, indent=2)}"
        )
        results.append(f"PASS [modeling:{requested_mod}->{expected_backend}] route -> init -> lint PASS")

    # 3. bin/maga init --with-starter + lint across all 6 profiles
    for profile_id, expected_files in EXPECTED_STARTER_FILES.items():
        proj_dir = tmp_root / f"starter_{profile_id}"
        rc, out, err = run_bin(
            [
                "init",
                str(proj_dir),
                "--profile",
                profile_id,
                "--name",
                f"Starter {profile_id}",
                "--genre",
                "action-rpg",
                "--with-starter",
                "--json",
            ]
        )
        assert rc == 0, f"bin/maga init failed for {profile_id}: {err}"
        init_res = json.loads(out)
        assert init_res["hasStarter"] is True, f"hasStarter must be True for {profile_id}"
        for rel in expected_files:
            assert (proj_dir / rel).exists(), f"Missing starter file '{rel}' for profile '{profile_id}'"

        # Profile-specific content assertions
        if profile_id == "threejs-webgpu":
            ts_src = (proj_dir / "starter/src/main.ts").read_text(encoding="utf-8")
            assert "three/webgpu" in ts_src and "webgl2-fallback" in ts_src and "__GAME_DIAGNOSTICS__" in ts_src
        elif profile_id == "threejs-webgl":
            ts_src = (proj_dir / "starter/src/main.ts").read_text(encoding="utf-8")
            assert "WebGLRenderer" in ts_src and "three/webgpu" not in ts_src and "__GAME_DIAGNOSTICS__" in ts_src
        elif profile_id == "phaser4":
            ts_src = (proj_dir / "starter/src/main.ts").read_text(encoding="utf-8")
            assert "from 'phaser'" in ts_src and "COYOTE_TIME" in ts_src and "__GAME_DIAGNOSTICS__" in ts_src
        elif profile_id == "defold":
            lua_src = (proj_dir / "starter/main/player.script").read_text(encoding="utf-8")
            assert "fixed_update" in lua_src and "COYOTE_TIME" in lua_src and "KILL_PLANE_Y" in lua_src
        elif profile_id == "cocos-creator":
            ts_src = (proj_dir / "starter/assets/scripts/OpenGameBootstrap.ts").read_text(encoding="utf-8")
            assert "MINIAPP_MAIN_PACKAGE_MAX_MB" in ts_src and "rescueToLastSafePosition" in ts_src
        elif profile_id == "renpy":
            rpy_src = (proj_dir / "starter/game/opengame_state.rpy").read_text(encoding="utf-8")
            assert "default og_facts" in rpy_src and "og_fail_forward" in rpy_src
        elif profile_id == "roblox":
            const_src = (proj_dir / "starter/src/shared/Constants.luau").read_text(encoding="utf-8")
            assert "STUD_TO_METER = 0.28" in const_src and "MAX_MESHPART_TRIS = 20000" in const_src and "TARGET_RAM_MB = 600" in const_src
        elif profile_id == "uefn":
            v_src = (proj_dir / "starter/Content/open_game_bootstrap.verse").read_text(encoding="utf-8")
            assert "CM_TO_METER" in v_src and "MAX_ISLAND_MEMORY_UNITS" in v_src and "KILL_PLANE_Z_CM" in v_src
        elif profile_id == "godot4":
            gd_src = (proj_dir / "starter/scripts/player_controller.gd").read_text(encoding="utf-8")
            assert "COYOTE_TIME" in gd_src and "JUMP_BUFFER_TIME" in gd_src and "KILL_PLANE_Y" in gd_src
        elif profile_id == "unity6":
            cs_src = (proj_dir / "starter/Assets/Scripts/OpenGameBootstrap.cs").read_text(encoding="utf-8")
            assert "FixedDtSeconds" in cs_src and "RescueToLastSafePosition" in cs_src
        elif profile_id == "unreal5":
            h_src = (proj_dir / "starter/Source/OpenGameStarter/OpenGameConstants.h").read_text(encoding="utf-8")
            assert "CM_TO_METER = 0.01f" in h_src and "METER_TO_CM = 100.0f" in h_src

        # Lint via unified CLI
        rc, lint_out, lint_err = run_bin(["lint", "--project", str(proj_dir), "--json"])
        assert rc == 0, f"bin/maga lint failed for {profile_id}: {lint_err}\n{lint_out}"
        lint_rep = json.loads(lint_out)
        assert lint_rep["status"] == "PASS", f"Starter lint not PASS for {profile_id}: {lint_rep}"
        results.append(f"PASS [starter:{profile_id}] bin/maga init --with-starter ({len(expected_files)} files) -> lint PASS")

    # 4. Starter lint catches missing starter file & stripped guardrail
    broken_dir = tmp_root / "starter_broken"
    rc, _, err = run_bin(["init", str(broken_dir), "--profile", "threejs-webgl", "--with-starter"])
    assert rc == 0, f"init failed for starter_broken: {err}"
    (broken_dir / "starter/index.html").unlink()
    (broken_dir / "starter/src/main.ts").write_text("console.log('broken');\n", encoding="utf-8")
    rc, rep = run_lint_json(broken_dir)
    assert rc == 1 and rep["status"] == "FAIL", "Broken starter must FAIL lint"
    assert_codes(rep, ["STARTER_FILE_MISSING", "STARTER_GUARDRAIL_MISSING"], "broken_starter")
    results.append("PASS [violation:starter_integrity] caught STARTER_FILE_MISSING & STARTER_GUARDRAIL_MISSING")

    # 5. --no-starter backward compatibility
    nostarter_dir = tmp_root / "ir_only_godot4"
    rc, out, err = run_bin(["init", str(nostarter_dir), "--profile", "godot4", "--no-starter", "--json"])
    assert rc == 0, f"init --no-starter failed: {err}"
    assert not (nostarter_dir / "starter").exists(), "--no-starter must not create starter/"
    rc, rep = run_lint_json(nostarter_dir)
    assert rc == 0 and rep["status"] == "PASS", "IR-only --no-starter project must still PASS lint"
    results.append("PASS [compat:no-starter] Design IR only passes lint cleanly")

    return results


def test_three_new_axes(tmp_root: Path) -> List[str]:
    """Tests for Axis A (Multi-View i2i), Axis B (Real-World OSM), and Axis C (Stage 5 Optimization)."""
    results: List[str] = []

    # 1. choices --topic world / multiview / optimization (JSON + text)
    for topic, expected_token in (
        ("world", "realworld-osm"),
        ("multiview", "transparentBackground"),
        ("optimization", "chunkStreamer.ts"),
    ):
        rc, out, err = run_bin(["choices", "--topic", topic, "--json"])
        assert rc == 0, f"choices --topic {topic} --json failed: {err}"
        payload = json.loads(out)
        assert topic in payload["sections"], f"Missing section '{topic}' in choices JSON"
        assert expected_token in json.dumps(payload, ensure_ascii=False), (
            f"Expected '{expected_token}' in choices --topic {topic} JSON"
        )
        rc_t, out_t, err_t = run_bin(["choices", "--topic", topic])
        assert rc_t == 0 and out_t.strip(), f"choices --topic {topic} text failed: {err_t}"
    results.append("PASS [cli:choices:new_topics] verified --topic world, --topic multiview, and --topic optimization")

    # 2. route with --world-source realworld-osm --multiview
    rc, r_out, r_err = run_bin(
        [
            "route",
            "--genre",
            "open-world-action",
            "--dimension",
            "3d",
            "--target",
            "web",
            "--modeling",
            "hybrid-openmodeling",
            "--world-source",
            "realworld-osm",
            "--multiview",
            "--json",
        ]
    )
    assert rc == 0, f"route with --world-source realworld-osm --multiview failed: {r_err}"
    routed = json.loads(r_out)
    assert routed["recommendation"]["worldSource"] == "realworld-osm"
    assert routed["recommendation"]["multiviewTurnaround"] is True
    assert "--world-source realworld-osm" in routed["nextCommand"]
    assert "--multiview" in routed["nextCommand"]
    results.append("PASS [route:osm+multiview] routes realworld-osm + multiview cleanly")

    # 3. init --profile threejs-webgpu --modeling hybrid-openmodeling --world-source realworld-osm --multiview --with-starter -> lint PASS
    osm_proj = tmp_root / "happy_osm_multiview_opt"
    rc, i_out, i_err = run_bin(
        [
            "init",
            str(osm_proj),
            "--profile",
            "threejs-webgpu",
            "--name",
            "Anam OpenWorld",
            "--genre",
            "open-world-action",
            "--modeling",
            "hybrid-openmodeling",
            "--world-source",
            "realworld-osm",
            "--multiview",
            "--with-starter",
            "--json",
        ]
    )
    assert rc == 0, f"init realworld-osm+multiview failed: {i_err}"

    # Verify OSM world spec & osm-config.json
    world_spec = load_json(osm_proj / "world/world-spec.json")
    assert world_spec.get("worldSource") == "realworld-osm"
    osm = world_spec.get("osm", {})
    assert osm.get("terrainGridStepMeters") == 4
    assert osm.get("maxRoadSlopePct") == 12
    assert osm.get("heightfieldDiagonalAligned") is True
    assert osm.get("buildingRoadClearanceChecked") is False, "Fresh OSM init must not pre-certify road clearance as true"
    assert osm.get("verticalDatumVerified") is False
    assert world_spec.get("props") == [], "Real-world OSM init must not seed fictional fountain/stall props"
    assert (osm_proj / "world/osm-config.json").exists(), "world/osm-config.json must be created for realworld-osm"

    # Verify turnaround metadata in asset-manifest.json
    manifest = load_json(osm_proj / "assets/asset-manifest.json")
    ta = manifest["assets"][0].get("turnaround", {})
    assert ta.get("transparentBackground") is True
    assert ta.get("evenLighting") is True
    assert ta.get("angleStepDeg") == 90
    assert set(ta.get("views", [])) == {"front", "left", "right", "back"}

    # Verify optimizationStage in maga.json
    cfg = load_json(osm_proj / "maga.json")
    opt = cfg.get("optimizationStage", {})
    assert opt.get("chunkSizeMeters") == 128
    assert opt.get("maxShaderMsPerFrame") == 3.5
    assert opt.get("maxUploadMbPerFrame") == 4.0
    assert opt.get("atomicChunkSwap") is True
    assert opt.get("crowdInstancing") is True
    assert opt.get("crowdPromoteRadiusM") == 28
    assert opt.get("crowdDemoteRadiusM") == 31
    assert opt.get("zeroAllocRegressionGate") is True
    assert opt.get("headlessQaHarness") == "starter/qa/playwright-smoke.mjs"

    # Verify all 4 optimization starter modules exist and contain core symbols
    for rel, token in (
        ("starter/src/runtime/shaderBudget.ts", "FIRST_DRAWS_MS = 3.5"),
        ("starter/src/runtime/chunkStreamer.ts", "spareGeometryAttributes"),
        ("starter/src/runtime/crowdTier.ts", "CROWD_PROMOTE_RADIUS_M = 28"),
        ("starter/qa/playwright-smoke.mjs", "normal_play_rescued_zero"),
    ):
        p = osm_proj / rel
        assert p.exists(), f"Missing optimization starter module: {rel}"
        assert token in p.read_text(encoding="utf-8"), f"Missing token '{token}' in {rel}"

    # Verify QA script JS syntax with node --check when node is available
    node_check = subprocess.run(
        ["node", "--check", str(osm_proj / "starter/qa/playwright-smoke.mjs")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert node_check.returncode == 0, f"playwright-smoke.mjs syntax error: {node_check.stderr}"

    rc, rep = run_lint_json(osm_proj)
    assert rc == 0 and rep["status"] == "PASS", (
        f"OSM + multiview + optimization project failed lint: {json.dumps(rep, ensure_ascii=False, indent=2)}"
    )
    results.append("PASS [happy:osm+multiview+opt] init -> 4 opt modules + osm-config + turnaround -> lint PASS")

    # 4. Violation: Multi-View turnaround (transparentBackground: false & missing 'back' view)
    p_mv = tmp_root / "viol_multiview_turnaround"
    rc, _, err = run_bin(
        ["init", str(p_mv), "--profile", "threejs-webgpu", "--modeling", "hybrid-openmodeling", "--multiview"]
    )
    assert rc == 0, f"init failed for viol_multiview_turnaround: {err}"
    m_mv = load_json(p_mv / "assets/asset-manifest.json")
    m_mv["assets"][0]["turnaround"]["transparentBackground"] = False
    m_mv["assets"][0]["turnaround"]["views"] = ["front", "left", "right"]  # missing 'back'
    save_json(p_mv / "assets/asset-manifest.json", m_mv)
    rc, rep = run_lint_json(p_mv)
    assert rc == 1 and rep["status"] == "FAIL", "Invalid multiview turnaround must FAIL lint"
    assert_codes(rep, ["MULTIVIEW_TURNAROUND_INVALID"], "multiview_turnaround")
    mv_findings = [f for f in rep["findings"] if f["code"] == "MULTIVIEW_TURNAROUND_INVALID"]
    assert len(mv_findings) >= 2, f"Expected both transparentBackground & missing view findings, got {mv_findings}"
    results.append("PASS [violation:multiview_turnaround] caught transparentBackground=false & missing 4-view (MULTIVIEW_TURNAROUND_INVALID)")

    # 5. Violation: OSM world spec (slope > 15%, diagonal misaligned, missing originLat)
    p_osm = tmp_root / "viol_osm_spec"
    rc, _, err = run_bin(
        ["init", str(p_osm), "--profile", "threejs-webgpu", "--world-source", "realworld-osm"]
    )
    assert rc == 0, f"init failed for viol_osm_spec: {err}"
    w_osm = load_json(p_osm / "world/world-spec.json")
    w_osm["osm"].pop("originLat", None)
    w_osm["osm"]["heightfieldDiagonalAligned"] = False
    w_osm["osm"]["maxRoadSlopePct"] = 22.0
    save_json(p_osm / "world/world-spec.json", w_osm)
    rc, rep = run_lint_json(p_osm)
    assert rc == 1 and rep["status"] == "FAIL", "Invalid OSM world spec must FAIL lint"
    assert_codes(rep, ["OSM_WORLD_SPEC_INVALID"], "osm_spec")
    osm_findings = [f for f in rep["findings"] if f["code"] == "OSM_WORLD_SPEC_INVALID"]
    assert len(osm_findings) >= 3, f"Expected 3+ OSM findings, got {osm_findings}"
    results.append("PASS [violation:osm_world_spec] caught missing originLat, diagonal mismatch & slope > 15% (OSM_WORLD_SPEC_INVALID)")

    # 6. Violation: Production Optimization Stage (shader > 5ms, atomicChunkSwap=false, NPC=100 & crowdInstancing=false)
    p_opt = tmp_root / "viol_opt_stage"
    rc, _, err = run_bin(
        ["init", str(p_opt), "--profile", "threejs-webgpu", "--genre", "open-world-action"]
    )
    assert rc == 0, f"init failed for viol_opt_stage: {err}"
    c_opt = load_json(p_opt / "maga.json")
    c_opt["optimizationStage"]["maxShaderMsPerFrame"] = 12.0
    c_opt["optimizationStage"]["maxUploadMbPerFrame"] = 16.0
    c_opt["optimizationStage"]["atomicChunkSwap"] = False
    c_opt["optimizationStage"]["expectedNpcCount"] = 100
    c_opt["optimizationStage"]["crowdInstancing"] = False
    save_json(p_opt / "maga.json", c_opt)
    rc, rep = run_lint_json(p_opt)
    assert rc == 1 and rep["status"] == "FAIL", "Open-world optimization violations must FAIL lint"
    assert_codes(rep, ["OPTIMIZATION_STAGE_VIOLATION"], "opt_stage")
    opt_findings = [f for f in rep["findings"] if f["code"] == "OPTIMIZATION_STAGE_VIOLATION"]
    assert len(opt_findings) >= 4, f"Expected 4+ optimization findings, got {opt_findings}"
    results.append("PASS [violation:optimization_stage] caught shader=12ms, upload=16MB, atomicChunkSwap=false & crowdInstancing=false")

    # 7. Backward compatibility: legacy project without turnaround, worldSource/osm, or optimizationStage stays PASS
    p_compat = tmp_root / "compat_legacy_gate5"
    rc, _, err = run_bin(["init", str(p_compat), "--profile", "threejs-webgl", "--modeling", "procedural"])
    assert rc == 0, f"init failed for compat_legacy_gate5: {err}"
    c_leg = load_json(p_compat / "maga.json")
    c_leg.pop("optimizationStage", None)
    c_leg.pop("worldSource", None)
    save_json(p_compat / "maga.json", c_leg)
    w_leg = load_json(p_compat / "world/world-spec.json")
    w_leg.pop("worldSource", None)
    w_leg.pop("osm", None)
    save_json(p_compat / "world/world-spec.json", w_leg)
    m_leg = load_json(p_compat / "assets/asset-manifest.json")
    for a in m_leg["assets"]:
        a.pop("turnaround", None)
    save_json(p_compat / "assets/asset-manifest.json", m_leg)
    rc, rep = run_lint_json(p_compat)
    assert rc == 0 and rep["status"] == "PASS", f"Legacy manifest/world/config must stay PASS: {rep}"
    results.append("PASS [compat:legacy_gate5] omitted turnaround/osm/optimizationStage stays PASS")

    return results


def test_gate_g_and_rea_packaging(tmp_root: Path) -> List[str]:
    results: List[str] = []

    # 1. CLI --version, setup --dry-run --json, isolated HOME setup/doctor/uninstall & foreign-file guard
    rc, ver_out, ver_err = run_bin(["--version"])
    assert rc == 0 and "maga 1.4.1" in ver_out, f"--version failed: {ver_out} {ver_err}"
    rc, setup_out, setup_err = run_bin(["setup", "--client", "all", "--dry-run", "--json"])
    assert rc == 0, f"setup --dry-run failed: {setup_err}"
    setup_plan = json.loads(setup_out)
    assert setup_plan["applied"] is False
    assert setup_plan["mcpServers"] is None
    assert len(setup_plan["targets"]) >= 3, f"Expected deduped multi-client skill dirs, got {setup_plan['targets']}"

    iso_home = tmp_root / "iso_home"
    iso_home.mkdir(parents=True, exist_ok=True)
    iso_env = {**os.environ, "HOME": str(iso_home), "XDG_DATA_HOME": str(iso_home / ".local" / "share")}
    doc_unreg = subprocess.run(
        [str(BIN_CLI), "doctor", "--client", "codex", "--json"],
        capture_output=True, text=True, check=False, env=iso_env,
    )
    assert doc_unreg.returncode == 1, f"Uninstalled codex client must return exit 1, got {doc_unreg.returncode}"
    doc_rep = json.loads(doc_unreg.stdout)
    assert len(doc_rep.get("clientRegistrations", [])) == 1

    # Protect foreign user file in skill dir unless --force
    foreign_dir = iso_home / ".agents" / "skills" / "maga"
    foreign_dir.mkdir(parents=True, exist_ok=True)
    (foreign_dir / "user-notes.txt").write_text("do not delete", encoding="utf-8")
    setup_refuse = subprocess.run(
        [str(BIN_CLI), "setup", "--client", "codex", "--yes", "--json"],
        capture_output=True, text=True, check=False, env=iso_env,
    )
    assert setup_refuse.returncode != 0, "setup must refuse overwriting unmanaged skill directory without --force"
    assert (foreign_dir / "user-notes.txt").exists(), "Foreign user file must remain untouched"

    # Clean install into fresh HOME -> self-contained symlink + doctor rc=0 + uninstall rc=0
    iso_home2 = tmp_root / "iso_home2"
    iso_home2.mkdir(parents=True, exist_ok=True)
    iso_env2 = {**os.environ, "HOME": str(iso_home2), "XDG_DATA_HOME": str(iso_home2 / ".local" / "share")}
    setup_ok = subprocess.run(
        [str(BIN_CLI), "setup", "--client", "codex", "--yes", "--json"],
        capture_output=True, text=True, check=False, env=iso_env2,
    )
    assert setup_ok.returncode == 0, f"setup --client codex --yes failed: {setup_ok.stdout} {setup_ok.stderr}"
    link_path = iso_home2 / ".local" / "bin" / "maga"
    assert link_path.is_symlink(), "Expected ~/.local/bin/maga symlink"
    assert str(iso_home2 / ".local" / "share" / "maga") in str(link_path.resolve()), (
        f"Symlink must point to self-contained runtime, got {link_path.resolve()}"
    )
    doc_ok = subprocess.run(
        [str(link_path), "doctor", "--client", "codex", "--json"],
        capture_output=True, text=True, check=False, env=iso_env2, cwd=str(tmp_root),
    )
    assert doc_ok.returncode == 0, f"Installed bundle doctor --client codex failed: {doc_ok.stdout} {doc_ok.stderr}"

    # doctor --client also checks the shared runtime and the command link, which the skill folder does not contain
    def doctor_codex(env: Dict[str, str]) -> Tuple[int, Dict[str, Any]]:
        proc = subprocess.run(
            [str(BIN_CLI), "doctor", "--client", "codex", "--json"],
            capture_output=True, text=True, check=False, env=env,
        )
        return proc.returncode, json.loads(proc.stdout)

    runtime_dir = iso_home2 / ".local" / "share" / "maga"
    for rel in ("scripts/starter_templates.py", "scripts/cdp_probe.mjs", "scripts/opengame_verify.py", "scripts/opengame_lint.py"):
        original = (runtime_dir / rel).read_bytes()
        (runtime_dir / rel).unlink()
        assert opengame.missing_bundle_files(runtime_dir) == [rel], f"Absent {rel} not reported"
        (runtime_dir / rel).write_bytes(b"")
        assert opengame.missing_bundle_files(runtime_dir) == [rel], f"Empty {rel} not reported"
        if rel == "scripts/cdp_probe.mjs":
            rc_doc, doc = doctor_codex(iso_env2)
            assert rc_doc == 1 and doc["ok"] is False and doc["runtime"]["status"] == "CORRUPT", f"doctor missed the corrupt runtime: {doc['runtime']}"
        (runtime_dir / rel).write_bytes(original)
    link_target = os.readlink(str(link_path))
    link_path.unlink()
    rc_doc, doc = doctor_codex(iso_env2)
    assert rc_doc == 1 and doc["runtime"]["status"] == "INSTALLED", f"doctor must fail on the missing command link alone: {doc['runtime']}"
    os.symlink(link_target, str(link_path))
    runtime_dir.rename(runtime_dir.with_name("maga-moved"))
    rc_doc, doc = doctor_codex(iso_env2)
    assert rc_doc == 1 and doc["runtime"]["status"] == "NOT_INSTALLED", f"doctor missed the absent runtime: {doc['runtime']}"
    runtime_dir.with_name("maga-moved").rename(runtime_dir)

    iso_home3 = tmp_root / "iso_home3"
    iso_home3.mkdir(parents=True, exist_ok=True)
    iso_env3 = {**os.environ, "HOME": str(iso_home3), "XDG_DATA_HOME": str(iso_home3 / ".local" / "share")}
    for command in (["setup", "--client", "codex", "--yes", "--no-bin"], ["update", "--client", "codex", "--yes"]):
        proc = subprocess.run([str(BIN_CLI)] + command, capture_output=True, text=True, check=False, env=iso_env3)
        assert proc.returncode == 0, f"{command} failed: {proc.stdout} {proc.stderr}"
    assert doctor_codex(iso_env3)[0] == 0, "doctor must accept a --no-bin install, also after an update"
    results.append("PASS [cli:doctor_runtime] doctor --client exits 1 on a missing/empty runtime file, runtime or command link; accepts --no-bin")

    uninst_ok = subprocess.run(
        [str(BIN_CLI), "uninstall", "--client", "codex", "--yes", "--json"],
        capture_output=True, text=True, check=False, env=iso_env2,
    )
    assert uninst_ok.returncode == 0, f"uninstall failed: {uninst_ok.stdout} {uninst_ok.stderr}"
    assert not (iso_home2 / ".agents" / "skills" / "maga").exists()
    results.append("PASS [cli:rea_parity] --version, atomic setup, foreign-file guard, self-contained bin, doctor rc, uninstall")

    # 2. route preserves --dimension and init writes relative profilePath + Gate G files
    rc, r_out, r_err = run_bin(["route", "--genre", "platformer", "--dimension", "2d", "--target", "desktop", "--json"])
    assert rc == 0, f"route 2d desktop failed: {r_err}"
    routed = json.loads(r_out)
    assert "--dimension 2d" in routed["nextCommand"], f"route dropped --dimension: {routed['nextCommand']}"

    p_clean = tmp_root / "rel_profile_and_design"
    rc, _, err = run_bin(["init", str(p_clean), "--profile", "threejs-webgl", "--fun-mode", "viral-mechanic", "--with-starter"])
    assert rc == 0, f"init failed: {err}"
    cfg = load_json(p_clean / "maga.json")
    assert cfg["profilePath"] == "profiles/threejs-webgl.json", f"Absolute profilePath leaked: {cfg['profilePath']}"
    assert (p_clean / "design/design-direction.md").exists()
    assert (p_clean / "design/visual-spec.json").exists()
    results.append("PASS [init:hygiene] relative profilePath, --dimension preserved, design-direction & visual-spec generated")

    # 3. Gate F catches missing fun-spec.json when funMode == viral-mechanic
    p_nofun = tmp_root / "viol_missing_fun_spec"
    rc, _, err = run_bin(["init", str(p_nofun), "--profile", "threejs-webgl", "--fun-mode", "viral-mechanic"])
    assert rc == 0, f"init failed: {err}"
    (p_nofun / "design/fun-spec.json").unlink()
    rc, rep = run_lint_json(p_nofun)
    assert rc == 1 and rep["status"] == "FAIL"
    assert_codes(rep, ["FUN_SPEC_MISSING"], "missing_fun_spec")
    results.append("PASS [violation:gate_f_missing_spec] caught FUN_SPEC_MISSING when viral-mechanic lacks fun-spec.json")

    # 4. Gate G catches DESIGN_SPEC_INCOMPLETE, HAZARD_COLOR_ONLY, INFO_LAYER_INVALID, METAL_WITHOUT_REFLECTION, SHADOWS_NOT_ENABLED, UI_EMOJI_ICON
    p_g = tmp_root / "viol_gate_g"
    rc, _, err = run_bin(["init", str(p_g), "--profile", "threejs-webgl", "--with-starter"])
    assert rc == 0, f"init failed: {err}"
    vspec = load_json(p_g / "design/visual-spec.json")
    vspec["status"] = "approved"
    vspec["hazards"] = [{"id": "laser", "channels": ["color"]}]
    vspec["informationTable"] = [{"item": "hp", "layer": "floating-card"}]
    save_json(p_g / "design/visual-spec.json", vspec)
    # Inject Three.js factual defects + emoji pictograph in button
    (p_g / "starter/src/main.ts").write_text(
        (p_g / "starter/src/main.ts").read_text(encoding="utf-8")
        + "\nconst m = { metalness: 0.92 }; const o = { castShadow: false }; o.castShadow = true;\n",
        encoding="utf-8",
    )
    (p_g / "starter/index.html").write_text(
        "<!doctype html><html><body><button>✓ OK</button><button>🔥 Start</button></body></html>",
        encoding="utf-8",
    )
    rc, rep = run_lint_json(p_g)
    assert rc == 1 and rep["status"] == "FAIL"
    assert_codes(
        rep,
        [
            "DESIGN_SPEC_INCOMPLETE",
            "HAZARD_COLOR_ONLY",
            "INFO_LAYER_INVALID",
            "METAL_WITHOUT_REFLECTION",
            "SHADOWS_NOT_ENABLED",
            "UI_EMOJI_ICON",
        ],
        "gate_g",
    )
    # Verify plain symbols (✓, ★, ↻) do NOT trigger UI_EMOJI_ICON
    (p_g / "starter/index.html").write_text(
        "<!doctype html><html><body><button>✓ OK</button><button>★ Retry ↻</button></body></html>",
        encoding="utf-8",
    )
    _, rep2 = run_lint_json(p_g)
    codes2 = {f["code"] for f in rep2["findings"]}
    assert "UI_EMOJI_ICON" not in codes2, f"Plain symbols triggered false-positive UI_EMOJI_ICON: {codes2}"
    results.append("PASS [violation:gate_g_design] caught all 6 Gate G rules & zero false positives on ✓/★/↻")

    # 5. Violation: Gate G v1.1 — Patch governance, Real-world OSM datum/props/soak, Humanoid gait/face/sign-off, and --ship zero-burden on 1-shot arcades
    p_v11 = tmp_root / "viol_v11_openworld"
    rc, _, err = run_bin(["init", str(p_v11), "--profile", "threejs-webgpu", "--world-source", "realworld-osm"])
    assert rc == 0, f"init failed for viol_v11_openworld: {err}"

    # Fresh OSM passes draft (with warnings) but FAILS --ship until audited + soak report exists
    rc_draft, rep_draft = run_lint_json(p_v11)
    assert rc_draft == 0 and rep_draft["status"] == "PASS", f"Fresh OSM draft must PASS with warnings: {rep_draft}"
    rc_ship, out_ship, _ = run_bin(["lint", "--project", str(p_v11), "--ship", "--json"])
    rep_ship = json.loads(out_ship)
    assert rc_ship == 1 and rep_ship["status"] == "FAIL", "Unaudited OSM must FAIL --ship"
    assert_codes(rep_ship, ["OSM_ROAD_CLEARANCE_UNVERIFIED", "SOAK_REPORT_MISSING"], "osm_ship_unaudited")

    # Inject unknown assetId prop, unsourced prop, vertical datum cliff, unverified doorway seam
    w_v11 = load_json(p_v11 / "world/world-spec.json")
    w_v11["props"] = [
        {"id": "fake_statue", "assetId": "ghost_asset_999", "position": [4, 0, 4], "radius": 0.6, "slopeDeg": 0, "sourceGrade": "invented"}
    ]
    w_v11["landmarks"] = [
        {"id": "sk_hall", "visualDoorY": 6.70, "physicsFloorY": 3.42, "collisionMeshY": 2.20, "terrainGridY": 5.85, "doorwayWalkCheckFromRoadM": 0, "autoRescueCount": 2}
    ]
    save_json(p_v11 / "world/world-spec.json", w_v11)

    # Inject patch sprawl + hand-edited generated file + incomplete soak mirror + stuck events
    save_json(
        p_v11 / "design/patch-spec.json",
        {
            "schemaVersion": "1.0.0",
            "patchType": "CONTENT",
            "openP0Count": 2,
            "openP1Count": 1,
            "addedDecorativeProps": 12,
            "handEditedGeneratedFiles": ["src/generated/sk_future.ts"],
        },
    )
    save_json(
        p_v11 / "qa/soak-report.json",
        {
            "dataCompleteness": "code-only-mirror",
            "missingDataModules": ["assets-src/city/shops"],
            "stuckEvents": 67,
            "doorwayBlockedCount": 4,
            "autoRescueTriggers": 3,
        },
    )
    # Mark hero asset as 3D humanoid + inject broken gait/face/unapproved sign-off
    a_v11 = load_json(p_v11 / "assets/asset-manifest.json")
    a_v11["assets"][0]["humanoid"] = True
    save_json(p_v11 / "assets/asset-manifest.json", a_v11)
    save_json(
        p_v11 / "qa/character-metrics.json",
        {
            "gait": {"footSlideForwardMm": 14, "airtimePct": 68, "pelvisBobCm": 15.9, "kneeAsymmetryDeg": 30, "singleClockSynced": False, "syncWithUsed": True},
            "face": {"nearLodMesh": "lod1", "faceUvTexelsPerCm": 9, "computeVertexNormalsOnFace": True, "skinShaderWired": False},
            "humanVisualSignOff": "pending",
        },
    )

    rc_v11, out_v11, _ = run_bin(["lint", "--project", str(p_v11), "--ship", "--json"])
    rep_v11 = json.loads(out_v11)
    assert rc_v11 == 1 and rep_v11["status"] == "FAIL"
    assert_codes(
        rep_v11,
        [
            "WORLD_PROP_ASSET_UNKNOWN",
            "WORLD_PROP_UNSOURCED",
            "WORLD_VERTICAL_DATUM_MISMATCH",
            "COLLISION_SEAM_UNVERIFIED",
            "PATCH_SPRAWL_BLOCKED",
            "PATCH_GENERATED_FILE_HAND_EDIT",
            "SOAK_MIRROR_INCOMPLETE",
            "TRAVERSAL_STUCK_FOUND",
            "GAIT_METRIC_OUT_OF_RANGE",
            "FACE_QUALITY_DEFECT",
            "HUMAN_VISUAL_SIGN_OFF_PENDING",
        ],
        "v11_gates",
    )

    # The flagship examples need nothing beyond a passing browser run to ship. Tested on copies, so qa/ stays clean here.
    for ex_name in ("cheese-dash", "push-it-cat", "dont-nod-off"):
        ex_dir = ROOT_DIR / "examples" / ex_name
        if ex_dir.exists():
            ex_copy = tmp_root / f"example_{ex_name}"
            shutil.copytree(str(ex_dir), str(ex_copy), ignore=shutil.ignore_patterns("node_modules", "dist", "captures", "*-report.json"))
            rc_ex, rep_ex = run_lint_json(ex_copy)
            assert rc_ex == 0 and not rep_ex["findings"], f"Example {ex_name} must pass draft lint with 0 findings, got: {rep_ex}"
            rc_ex, rep_ex = run_lint_ship(ex_copy)
            assert rc_ex == 1 and codes_of(rep_ex) == ["HUMAN_VISUAL_SIGN_OFF_PENDING", "VISUAL_REPORT_MISSING"], (
                f"Example {ex_name} without a browser run must fail --ship only because the report is missing, got: {rep_ex}"
            )
            write_visual_report(ex_copy)
            rc_ex, rep_ex = run_lint_ship(ex_copy)
            assert rc_ex == 0 and rep_ex["status"] == "PASS" and [(f["code"], f["severity"]) for f in rep_ex["findings"]] == [
                ("HUMAN_VISUAL_SIGN_OFF_PENDING", "INFO")
            ], f"Example {ex_name} must pass --ship and still report the pending human sign-off, got: {rep_ex}"
    results.append("PASS [v1.1:openworld_patch_char] caught all 11 v1.1 gates & verified 1-shot arcades pass --ship once a browser run is recorded")

    return results


def test_v12_verify_and_gates(tmp_root: Path) -> List[str]:
    results: List[str] = []

    # 1. Verify scripts/cdp_probe.mjs syntax & v1.4.1 CLI version
    node_chk = subprocess.run(
        ["node", "--check", str(ROOT_DIR / "scripts" / "cdp_probe.mjs")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert node_chk.returncode == 0, f"cdp_probe.mjs syntax error: {node_chk.stderr}"
    rc_ver, ver_out, _ = run_bin(["--version"])
    assert rc_ver == 0 and "1.4.1" in ver_out, f"Expected maga 1.4.1, got: {ver_out}"
    results.append("PASS [v1.4:cdp_syntax_and_version] cdp_probe.mjs valid & CLI reports 1.4.1")

    # 2. Stub-bypass blocking (QA_REPORT_INCOMPLETE), hash binding (QA_REPORT_UNBOUND / QA_REPORT_STALE),
    #    evidence hash mismatch (QA_EVIDENCE_MISMATCH), primitive ship block, dead quest flag, city facade/shadow defects
    p_v12 = tmp_root / "viol_v12_gates"
    rc, _, err = run_bin(["init", str(p_v12), "--profile", "threejs-webgpu", "--world-source", "realworld-osm"])
    assert rc == 0, f"init failed for viol_v12_gates: {err}"

    # Inject stub soak-report & stub character-metrics (must NOT bypass v1.1 checks!)
    a_v12 = load_json(p_v12 / "assets/asset-manifest.json")
    a_v12["assets"][0]["humanoid"] = True
    save_json(p_v12 / "assets/asset-manifest.json", a_v12)
    save_json(p_v12 / "qa/soak-report.json", {"dataCompleteness": "full-bundle"})
    save_json(p_v12 / "qa/character-metrics.json", {"humanVisualSignOff": "approved"})

    # Primitive assembly in visual-spec, unread flag in quest-graph, city visual defects, mismatched signoff
    v_v12 = load_json(p_v12 / "design/visual-spec.json")
    v_v12["visualTier"] = "greybox-primitive"
    save_json(p_v12 / "design/visual-spec.json", v_v12)

    q_v12 = load_json(p_v12 / "narrative/quest-graph.json")
    if q_v12.get("quests"):
        q_v12["quests"][0]["setsFlags"] = ["orphan_consequence_flag"]
    save_json(p_v12 / "narrative/quest-graph.json", q_v12)

    save_json(
        p_v12 / "qa/city-visual-report.json",
        {
            "buildContentSha256": "000000000000000000000000000000000000000000000000000000000000dead",
            "facadePlanBypassed": 12,
            "unshadowedFixedProps": 237,
            "landmarkClutterOverCap": 3,
        },
    )
    fake_png = p_v12 / "qa/captures/contact-sheet.png"
    fake_png.parent.mkdir(parents=True, exist_ok=True)
    fake_png.write_bytes(b"\x89PNG\r\n\x1a\nfake-contact-sheet-bytes")
    save_json(
        p_v12 / "qa/visual-signoff.json",
        {
            "status": "approved",
            "reviewer": "qa-lead",
            "evidenceHashes": {"qa/captures/contact-sheet.png": "deadbeef"},
        },
    )

    rc_v12, out_v12, _ = run_bin(["lint", "--project", str(p_v12), "--ship", "--json"])
    rep_v12 = json.loads(out_v12)
    assert rc_v12 == 1 and rep_v12["status"] == "FAIL"
    assert_codes(
        rep_v12,
        [
            "QA_REPORT_INCOMPLETE",
            "QA_REPORT_UNBOUND",
            "QA_REPORT_STALE",
            "QA_EVIDENCE_MISMATCH",
            "PRIMITIVE_ASSEMBLY_SHIP_BLOCKED",
            "QUEST_FLAG_UNREAD",
            "CITY_FACADE_OR_SHADOW_DEFECT",
        ],
        "v12_all_7_codes",
    )
    results.append("PASS [v1.2:all_7_lint_codes] caught stub bypass, hash unbound/stale, evidence mismatch, primitive ship, dead flag, city facade/shadow")

    # 3. Valid qa/visual-signoff.json matching actual PNG SHA-256 clears HUMAN_VISUAL_SIGN_OFF_PENDING & QA_EVIDENCE_MISMATCH
    import hashlib
    actual_png_sha = hashlib.sha256(fake_png.read_bytes()).hexdigest()
    save_json(
        p_v12 / "qa/visual-signoff.json",
        {
            "status": "approved",
            "reviewer": "human-art-director",
            "evidenceHashes": {"qa/captures/contact-sheet.png": actual_png_sha},
        },
    )
    save_json(
        p_v12 / "qa/character-metrics.json",
        {
            "gait": {"footSlideForwardMm": 4, "airtimePct": 32, "pelvisBobCm": 7.5, "kneeAsymmetryDeg": 5, "singleClockSynced": True, "syncWithUsed": False},
            "face": {"nearLodMesh": "lod0", "faceUvTexelsPerCm": 16, "computeVertexNormalsOnFace": False, "skinShaderWired": True},
            "humanVisualSignOff": "pending",
        },
    )
    _, out_sign, _ = run_bin(["lint", "--project", str(p_v12), "--ship", "--json"])
    rep_sign = json.loads(out_sign)
    sign_codes = {f["code"] for f in rep_sign["findings"]}
    assert "QA_EVIDENCE_MISMATCH" not in sign_codes, f"Valid signoff hash triggered mismatch: {sign_codes}"
    assert "HUMAN_VISUAL_SIGN_OFF_PENDING" not in sign_codes, f"Valid visual-signoff.json failed to satisfy pending sign-off: {sign_codes}"
    results.append("PASS [v1.2:signoff_binding] matching PNG SHA-256 in qa/visual-signoff.json clears HUMAN_VISUAL_SIGN_OFF_PENDING")

    # 4. godot4 --dimension 2d generates a real 2D scene (Node2D, CharacterBody2D, Camera2D) and passes lint
    p_g2d = tmp_root / "happy_godot4_2d"
    rc, _, err = run_bin(
        ["init", str(p_g2d), "--profile", "godot4", "--dimension", "2d", "--name", "Pixel Runner", "--with-starter"]
    )
    assert rc == 0, f"godot4 2d init failed: {err}"
    tscn = (p_g2d / "starter/scenes/main.tscn").read_text(encoding="utf-8")
    gd = (p_g2d / "starter/scripts/player_controller.gd").read_text(encoding="utf-8")
    assert 'type="Node2D"' in tscn and 'type="CharacterBody2D"' in tscn and 'type="Camera2D"' in tscn, "godot4 2d must generate 2D nodes"
    assert "extends CharacterBody2D" in gd, "godot4 2d player_controller.gd must extend CharacterBody2D"
    rc_g2d, rep_g2d = run_lint_json(p_g2d)
    assert rc_g2d == 0 and rep_g2d["status"] == "PASS", f"godot4 2d failed lint: {rep_g2d}"
    results.append("PASS [v1.2:godot4_2d] --dimension 2d generates Node2D/CharacterBody2D/Camera2D and passes lint")

    # 5. opengame verify exits 3 (NOT_RUN) when browser is unavailable and writes NO fake report
    p_nob = tmp_root / "verify_no_browser"
    rc, _, err = run_bin(["init", str(p_nob), "--profile", "threejs-webgl", "--with-starter"])
    assert rc == 0, f"init failed: {err}"
    rc_v, out_v, _ = run_bin(
        ["verify", "--project", str(p_nob), "--browser", "/nonexistent/maga-fake-chrome", "--json"]
    )
    assert rc_v == 3, f"Expected exit 3 (NOT_RUN) when browser missing, got {rc_v}: {out_v}"
    v_rep = json.loads(out_v)
    assert v_rep["status"] == "NOT_RUN"
    assert not (p_nob / "qa/visual-report.json").exists(), "verify must NOT write a fake visual-report.json on NOT_RUN"

    # Also verify generated playwright-smoke.mjs exits 3 gracefully without ERR_MODULE_NOT_FOUND when playwright is absent
    smoke_run = subprocess.run(
        ["node", str(p_nob / "starter/qa/playwright-smoke.mjs")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert smoke_run.returncode == 3, f"Expected smoke script exit 3 without playwright, got {smoke_run.returncode}: {smoke_run.stderr}"
    assert "ERR_MODULE_NOT_FOUND" not in smoke_run.stderr and "opengame verify" in smoke_run.stderr
    results.append("PASS [v1.2:verify_not_run_and_smoke_fallback] missing browser exits 3 with zero fake report; smoke fallback exits 3 cleanly")

    # 6. UI_WEB_APP_CHROME blocks web-app chrome / placeholder buttonCraft on approved visual-spec (--ship ERROR), clears when game-native craft is specified
    p_ui = tmp_root / "viol_web_app_ui"
    rc, _, err = run_bin(["init", str(p_ui), "--profile", "threejs-webgl", "--with-starter"])
    assert rc == 0, f"init failed: {err}"
    v_ui = load_json(p_ui / "design/visual-spec.json")
    v_ui["status"] = "approved"
    v_ui["coreVerb"] = "Nudge porcelain cups across a wooden counter"
    v_ui["habitVersionRejected"] = "Rejected centered white web modal and segmented toolbar"
    # Keep default placeholder buttonCraft -> must trigger UI_WEB_APP_CHROME
    save_json(p_ui / "design/visual-spec.json", v_ui)
    rc_ui_ship, out_ui_ship, _ = run_bin(["lint", "--project", str(p_ui), "--ship", "--json"])
    rep_ui_ship = json.loads(out_ui_ship)
    assert rc_ui_ship == 1 and rep_ui_ship["status"] == "FAIL"
    assert_codes(rep_ui_ship, ["UI_WEB_APP_CHROME"], "web_app_ui_chrome")
    # Replace with real game-native UI craft -> UI_WEB_APP_CHROME clears
    v_ui["uiHygiene"]["buttonCraft"] = "9-slice gouache paper-tape sprite buttons, world-object receipt surface, art-matched brush icons"
    save_json(p_ui / "design/visual-spec.json", v_ui)
    _, out_ui_ok, _ = run_bin(["lint", "--project", str(p_ui), "--ship", "--json"])
    rep_ui_ok = json.loads(out_ui_ok)
    assert "UI_WEB_APP_CHROME" not in {f["code"] for f in rep_ui_ok["findings"]}, f"Valid game-native buttonCraft still flagged: {rep_ui_ok}"
    results.append("PASS [v1.2:game_native_ui_chrome] caught UI_WEB_APP_CHROME on web-app/placeholder buttonCraft and cleared on game-native craft")

    # 7. v1.3 Hardening: hunyuan3d in model field blocked, non-image signoff rejected, untouched draft init fails --ship, missing verify project exits 2
    p_v13 = tmp_root / "viol_v13_hardening"
    rc, _, err = run_bin(["init", str(p_v13), "--profile", "threejs-webgl", "--modeling", "hybrid-openmodeling"])
    assert rc == 0, f"init failed: {err}"
    # Untouched draft init must FAIL --ship (status=draft / placeholders)
    rc_untouched_ship, out_us, _ = run_bin(["lint", "--project", str(p_v13), "--ship", "--json"])
    assert rc_untouched_ship == 1, f"Fresh untouched init must FAIL --ship: {out_us}"

    # generator=openmodeling + model=hunyuan3d-2.1 must trigger LICENSE_BLOCKED_GENERATOR CRITICAL
    a_v13 = load_json(p_v13 / "assets/asset-manifest.json")
    a_v13["assets"][0]["generator"] = "openmodeling"
    a_v13["assets"][0]["model"] = "hunyuan3d-2.1"
    save_json(p_v13 / "assets/asset-manifest.json", a_v13)
    # Non-image signoff evidence (maga.json) must trigger QA_EVIDENCE_MISMATCH
    import hashlib as _hl
    og_sha = _hl.sha256((p_v13 / "maga.json").read_bytes()).hexdigest()
    save_json(
        p_v13 / "qa/visual-signoff.json",
        {"status": "approved", "reviewer": "self", "evidenceHashes": {"maga.json": og_sha}},
    )
    rc_v13, out_v13, _ = run_bin(["lint", "--project", str(p_v13), "--ship", "--json"])
    rep_v13 = json.loads(out_v13)
    assert rc_v13 == 1
    assert_codes(rep_v13, ["LICENSE_BLOCKED_GENERATOR", "QA_EVIDENCE_MISMATCH"], "v13_hardening")

    rc_missing_proj, _, _ = run_bin(["verify", "--project", str(tmp_root / "does_not_exist_xyz"), "--json"])
    assert rc_missing_proj == 2, f"verify on nonexistent project must exit 2, got {rc_missing_proj}"
    results.append("PASS [v1.3:firewall_and_ship_hardening] blocked model=hunyuan3d, non-image signoff, untouched --ship & missing verify dir rc=2")

    return results


def make_png(width: int, height: int, pixel: Any, color_type: int = 2, filter_types: Tuple[int, ...] = (0,)) -> bytes:
    """Encode an 8-bit RGB (2) or RGBA (6) PNG, cycling through filter_types row by row."""
    bpp = 3 if color_type == 2 else 4
    raw = bytearray()
    previous = bytes(width * bpp)
    for y in range(height):
        row = b"".join(bytes(pixel(x, y)) + (b"\xff" if bpp == 4 else b"") for x in range(width))
        filter_type = filter_types[y % len(filter_types)]
        raw.append(filter_type)
        for i, value in enumerate(row):
            left = row[i - bpp] if i >= bpp else 0
            up = previous[i]
            corner = previous[i - bpp] if i >= bpp else 0
            estimate = left + up - corner
            paeth = min((left, up, corner), key=lambda candidate: abs(estimate - candidate))
            raw.append((value - (0, left, up, (left + up) // 2, paeth)[filter_type]) & 0xFF)
        previous = row

    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", width, height, 8, color_type, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(bytes(raw))) + chunk(b"IEND", b"")


def test_runtime_evidence_gates(tmp_root: Path) -> List[str]:
    results: List[str] = []

    # 1. A web starter cannot ship without a fresh, passing browser report. Drafts are unaffected.
    p_web = tmp_root / "viol_visual_report"
    report_path = p_web / "qa/visual-report.json"
    for profile_id in ("threejs-webgl", "threejs-webgpu", "phaser4"):
        shutil.rmtree(str(p_web), ignore_errors=True)
        rc, _, err = run_bin(["init", str(p_web), "--profile", profile_id, "--with-starter"])
        assert rc == 0, f"init failed: {err}"
        rc, rep = run_lint_json(p_web)
        assert rc == 0 and "VISUAL_REPORT_MISSING" not in {f["code"] for f in rep["findings"]}, f"Draft lint must not need a report: {rep}"
        rc, rep = run_lint_ship(p_web)
        assert rc == 1
        assert_codes(rep, ["VISUAL_REPORT_MISSING"], f"visual_report_missing_{profile_id}")

    report_codes = {"VISUAL_REPORT_MISSING", "VISUAL_REPORT_FAILED", "QA_REPORT_UNBOUND", "QA_REPORT_STALE"}
    write_visual_report(p_web, status="FAIL")
    assert_codes(run_lint_ship(p_web)[1], ["VISUAL_REPORT_FAILED"], "visual_report_failed")
    save_json(report_path, {"buildContentSha256": load_json(report_path)["buildContentSha256"]})
    assert_codes(run_lint_ship(p_web)[1], ["VISUAL_REPORT_FAILED"], "visual_report_without_status")
    save_json(report_path, {"status": "PASS"})
    assert_codes(run_lint_ship(p_web)[1], ["QA_REPORT_UNBOUND"], "visual_report_unbound")
    write_visual_report(p_web)
    fresh_codes = {f["code"] for f in run_lint_ship(p_web)[1]["findings"]}
    assert not fresh_codes & report_codes, f"A fresh PASS report must satisfy the gate: {fresh_codes}"
    main_ts = p_web / "starter/src/main.ts"
    main_ts.write_text(main_ts.read_text(encoding="utf-8") + "\n// changed after verify\n", encoding="utf-8")
    assert_codes(run_lint_ship(p_web)[1], ["QA_REPORT_STALE"], "visual_report_stale")

    p_ir = tmp_root / "ship_without_starter"
    rc, _, err = run_bin(["init", str(p_ir), "--profile", "threejs-webgl", "--no-starter"])
    assert rc == 0, f"init failed: {err}"
    assert "VISUAL_REPORT_MISSING" not in {f["code"] for f in run_lint_ship(p_ir)[1]["findings"]}, "No starter means nothing to run"
    results.append("PASS [ship:visual_report] missing, failed, unbound & stale browser reports block web --ship; drafts and starterless projects do not need one")

    # 2. maga.json must agree with a world that has no streaming and no crowd
    p_world = tmp_root / "viol_config_world"
    rc, _, err = run_bin(["init", str(p_world), "--profile", "threejs-webgl", "--fun-mode", "viral-mechanic"])
    assert rc == 0, f"init failed: {err}"

    def contradictions(ship: bool = False) -> List[Dict[str, Any]]:
        rep = run_lint_ship(p_world)[1] if ship else run_lint_json(p_world)[1]
        return [f for f in rep["findings"] if f["code"] == "CONFIG_WORLD_CONTRADICTION"]

    assert not contradictions(), "The untouched template must not contradict itself"
    world = load_json(p_world / "world/world-spec.json")
    world["streaming"]["enabled"] = False
    world["spawns"] = [s for s in world["spawns"] if s.get("kind") != "npc"]
    save_json(p_world / "world/world-spec.json", world)
    draft, shipped = contradictions(), contradictions(ship=True)
    assert len(draft) == 1 and draft[0]["severity"] == "WARNING", f"Draft contradiction must be one WARNING: {draft}"
    assert len(shipped) == 1 and shipped[0]["severity"] == "ERROR", f"--ship contradiction must be one ERROR: {shipped}"
    clean = {"atomicChunkSwap": False, "crowdInstancing": False, "expectedNpcCount": 0}
    for key, value in (("atomicChunkSwap", True), ("crowdInstancing", True), ("expectedNpcCount", 24)):
        cfg = load_json(p_world / "maga.json")
        cfg["optimizationStage"].update({**clean, key: value})
        save_json(p_world / "maga.json", cfg)
        found = contradictions()
        assert len(found) == 1 and key in found[0]["message"], f"{key}={value} alone must be caught: {found}"
    cfg["optimizationStage"].update(clean)
    save_json(p_world / "maga.json", cfg)
    rc, rep = run_lint_json(p_world)
    codes = {f["code"] for f in rep["findings"]}
    assert rc == 0 and not codes & {"CONFIG_WORLD_CONTRADICTION", "OPTIMIZATION_STAGE_VIOLATION"}, f"A matching config must pass: {rep}"
    results.append("PASS [violation:config_world] CONFIG_WORLD_CONTRADICTION is WARNING in drafts, ERROR on --ship, and clears when both files agree")

    # 3. PNG analyzer: every filter type and both color types decode to the same pixels
    png_path = tmp_root / "frame.png"

    def colorful(x: int, y: int) -> Tuple[int, int, int]:
        return (x * 7 % 256, y * 5 % 256, (x * y + 40) % 256)

    def analyze(data: bytes) -> Dict[str, Any]:
        png_path.write_bytes(data)
        return opengame_verify.analyze_png_frame(png_path, step=1)

    baseline = analyze(make_png(48, 40, colorful))
    assert not opengame_verify.is_uniform_frame(baseline), f"Colorful frame reported as uniform: {baseline}"
    for color_type in (2, 6):
        for filter_types in ((1,), (2,), (3,), (4,), (0, 1, 2, 3, 4)):
            decoded = analyze(make_png(48, 40, colorful, color_type, filter_types))
            assert decoded == baseline, f"PNG colorType={color_type} filters={filter_types} decoded to {decoded}, expected {baseline}"
    flat = analyze(make_png(48, 40, lambda x, y: (12, 12, 16), 6, (4,)))
    speck = analyze(make_png(48, 40, lambda x, y: (40, 40, 40) if (x, y) == (3, 3) else (30, 30, 30)))
    assert flat["distinctBuckets"] == 1 and flat["lumaStdDev"] == 0.0, f"Flat frame measured as {flat}"
    assert opengame_verify.is_uniform_frame(flat) and opengame_verify.is_uniform_frame(speck)
    good_png = make_png(48, 40, colorful)
    for label, data in (("text", b"not a png"), ("truncated", good_png[: len(good_png) // 2]), ("header only", good_png[:33])):
        try:
            analyze(data)
        except ValueError:
            continue
        raise AssertionError(f"Analyzer accepted a broken PNG ({label})")
    results.append("PASS [verify:png_analyzer] RGB/RGBA filters 0-4 decode identically; flat frames are uniform; broken PNGs are rejected")

    # 4. Loop, draw-call and simulation rules
    healthy = {"sampleMs": 300, "rafFrames": 18, "ticksDelta": 18, "drawCalls": 12, "status": "playing", "paused": False}
    for expected, change in (
        (None, {}),
        (None, {"status": "ready", "ticksDelta": 0}),  # Title screens may wait without ticking
        (None, {"status": None, "ticksDelta": None, "drawCalls": None}),  # No diagnostics at all
        (None, {"rafFrames": 0}),  # Ticks prove a timer-driven loop
        ("RENDER_LOOP_STALLED", {"rafFrames": 0, "ticksDelta": None, "offscreenCanvas": True}),
        ("ZERO_DRAW_CALLS", {"drawCalls": 0}),
        ("RENDER_LOOP_STALLED", {"rafFrames": 1, "ticksDelta": None}),
        ("SIMULATION_STALLED", {"ticksDelta": 0}),
        ("SIMULATION_STALLED", {"ticksDelta": 0, "status": None}),
    ):
        defect = opengame_verify.find_runtime_defect(baseline, {**healthy, **change})
        assert (defect[0] if defect else None) == expected, f"{change} gave {defect}, expected {expected}"
    results.append("PASS [verify:liveness_rules] stalled loop, stalled simulation & zero draw calls fail; waiting title screens pass")

    # 5. The same rules in a real browser
    canvas = "<canvas id='c' width='1440' height='900'></canvas>"
    loop = "(function frame() { requestAnimationFrame(frame); })();"
    paint = (
        "const g = document.getElementById('c').getContext('2d');"
        "for (let i = 0; i < 48; i += 1) { g.fillStyle = `hsl(${i * 7.5} 80% ${20 + i}%)`; g.fillRect(i * 30, 0, 30, 900); }"
    )
    for name, script, expected in (
        ("empty_canvas", loop, "BLANK_OR_UNIFORM_FRAME"),
        ("painted_canvas", paint + loop, None),
        ("frozen_canvas", paint, "RENDER_LOOP_STALLED"),
    ):
        project = tmp_root / f"browser_{name}"
        dist = project / "starter/dist"
        dist.mkdir(parents=True)
        (dist / "index.html").write_text(
            f"<!doctype html><link rel='icon' href='data:,'><body style='margin:0;overflow:hidden'>{canvas}<script>{script}</script>",
            encoding="utf-8",
        )
        rc, out, err = run_bin(["verify", "--project", str(project), "--json"])
        rep = json.loads(out)
        if rc == 3:
            results.append(f"SKIP [verify:browser] NOT RUN: {rep['reason']}")
            break
        written = load_json(project / "qa/visual-report.json")
        status = "FAIL" if expected else "PASS"
        assert (rc, rep["status"], rep["reason"]) == (1 if expected else 0, status, expected), f"{name}: {rep}"
        assert (written["status"], written["reason"]) == (status, expected), f"{name} report file disagrees: {written}"
    else:
        results.append("PASS [verify:browser] empty canvas is BLANK_OR_UNIFORM_FRAME, frozen loop is RENDER_LOOP_STALLED, painted canvas passes")

    return results


def test_v14_maga(tmp_root: Path) -> List[str]:
    results: List[str] = []

    def init(name: str, *args: str) -> Path:
        project = tmp_root / name
        rc, _, err = run_bin(["init", str(project), "--profile", "threejs-webgl", *args])
        assert rc == 0, f"init failed for {name}: {err}"
        return project

    # 1. Both command names run the same CLI, and both config names work
    versions = [
        subprocess.run([str(cli), "--version"], capture_output=True, text=True, check=False).stdout.strip()
        for cli in (BIN_CLI, COMPAT_BIN_CLI)
    ]
    assert versions == ["maga 1.4.1", "maga 1.4.1"], f"bin/maga and bin/opengame disagree: {versions}"
    p_cfg = init("compat_config", "--modeling", "procedural")
    assert (p_cfg / "maga.json").is_file() and not (p_cfg / "opengame.json").exists()
    shutil.copy2(str(p_cfg / "maga.json"), str(p_cfg / "opengame.json"))
    assert "CONFIG_DUPLICATE" in codes_of(run_lint_json(p_cfg)[1]), "Two config files must be reported"
    (p_cfg / "maga.json").unlink()
    rc, rep = run_lint_json(p_cfg)
    assert rc == 0 and rep["profile"] == "threejs-webgl", f"Legacy opengame.json must still lint: {rep}"
    broken_cfg = load_json(p_cfg / "opengame.json")
    broken_cfg["safetyGuards"] = {}
    save_json(p_cfg / "opengame.json", broken_cfg)
    guard_files = {f["file"] for f in run_lint_json(p_cfg)[1]["findings"] if f["code"] == "SAFETY_GUARD_MISSING"}
    assert guard_files == {"opengame.json"}, f"Findings must name the file that exists: {guard_files}"
    results.append("PASS [v1.4:names] bin/maga & bin/opengame agree; maga.json and legacy opengame.json both lint")

    # 2. Recipes
    expected_numbers = {
        "game-feel": ["100 ms", "100-130 ms", "200 ms", "50 ms", "(0.6, 1.4)", "1.75"],
        "juice-camera": ["trauma^2", "trauma^3", "rotation only", "1 - exp(-6.32 * dt)"],
        "i2i-sprite-ui": ["F = (C - (1 - a)) / a", "::before", "flood"],
        "3d-stylized": ["(1 - n.v)^4", "PMREMGenerator", "NeutralToneMapping", "Team Fortress 2"],
        "audio-layering": ["2^(n / 12)", "+/-5%", "click", "body", "air"],
        "fun-loop": ["1-3", "Lomas", "Clark", "Kivetz", "500 ms", "Never fake"],
    }
    rc, out, _ = run_bin(["recipe", "--json"])
    assert rc == 0 and {r["id"] for r in json.loads(out)["recipes"]} == set(expected_numbers), f"recipe list: {out}"
    for recipe_id, tokens in expected_numbers.items():
        rc, text, err = run_bin(["recipe", recipe_id])
        rc_json, out, _ = run_bin(["recipe", recipe_id, "--json"])
        recipe = json.loads(out)
        assert rc == 0 and rc_json == 0 and recipe["snippets"] and recipe["checklist"], f"recipe {recipe_id}: {err}"
        assert not [t for t in tokens if t not in text], f"recipe {recipe_id} lacks {[t for t in tokens if t not in text]}"
        assert text.isascii() and json.dumps(recipe, ensure_ascii=False).isascii(), f"recipe {recipe_id} must be English only"
    assert run_bin(["recipe", "nope"])[0] == 2, "An unknown recipe must be a usage error"
    results.append("PASS [v1.4:recipe] 6 English-only recipes print numbers, code and checklist as text and JSON")

    # 3. TRELLIS.2 hardware statement
    trellis = "NVIDIA >=24GB VRAM, Linux verified (official Microsoft repo; lower-VRAM/Windows ports are community/unverified)"
    for command in (["choices", "--topic", "modeling"], ["route", "--modeling", "hybrid-openmodeling"], ["doctor"]):
        rc, out, err = run_bin(command + ["--json"])
        assert rc == 0 and trellis in out and "16GB" not in out, f"{command[0]} must state the official TRELLIS.2 requirement: {err}"
    results.append("PASS [v1.4:trellis2] choices, route & doctor state 24GB VRAM on Linux and no longer claim 16GB")

    # 4. doctor --client finds Python files that exist but do not parse, and setup leaves the old install alone
    home = tmp_root / "iso_home_v14"
    env = {**os.environ, "HOME": str(home), "XDG_DATA_HOME": str(home / ".local" / "share")}
    legacy = home / ".agents" / "skills" / "opengame"
    save_json(legacy / ".opengame-managed.json", {"managedBy": "opengame", "kind": "skill", "clients": ["codex"]})
    rc, out, err = run_bin(["setup", "--client", "codex", "--yes", "--json"], env=env)
    assert rc == 0 and any(str(legacy) in w for w in json.loads(out)["warnings"]), f"setup must mention the old install: {out} {err}"
    assert (legacy / ".opengame-managed.json").is_file(), "setup must not delete an OpenGame install"
    roots = (home / ".local/share/maga", home / ".agents/skills/maga")
    for root in roots:
        assert (root / ".maga-managed.json").is_file() and (root / "SKILL.ko.md").is_file() == (ROOT_DIR / "SKILL.ko.md").is_file()
    assert run_bin(["doctor", "--client", "codex"], env=env)[0] == 0, "A fresh install must pass doctor"
    for root in roots:
        for rel in opengame.RUNTIME_PYTHON_FILES:
            original = (root / rel).read_bytes()
            for damage in (original + b"\ndef broken(:\n", original + b"\0"):
                (root / rel).write_bytes(damage)
                assert opengame.missing_bundle_files(root) == [], "A damaged file is not a missing file"
                assert len(opengame.invalid_bundle_files(root)) == 1, f"Damage in {root / rel} was not found"
            if rel in ("scripts/opengame.py", "scripts/starter_templates.py"):
                rc, out, err = run_bin(["doctor", "--client", "codex", "--json"], env=env)
                assert rc == 1 and json.loads(out)["ok"] is False and rel in err, f"doctor accepted a damaged {rel}: {err}"
            (root / rel).write_bytes(original)
    assert run_bin(["doctor", "--client", "codex"], env=env)[0] == 0
    results.append("PASS [v1.4:doctor_syntax] damaged runtime Python exits 1 in the runtime and skill copy; an old OpenGame install is reported and kept")

    # 5. Every AI mesh needs real post-processing to ship. Sprites and procedural geometry do not.
    p_mesh = init("ai_mesh_gate", "--no-starter")
    mesh_manifest = load_json(p_mesh / "assets/asset-manifest.json")
    mesh = mesh_manifest["assets"][0]
    glb = p_mesh / mesh["outputPath"]

    def mesh_codes(ship: bool, **changes: Any) -> List[str]:
        asset = {**mesh, **changes}
        asset = {k: v for k, v in asset.items() if v is not None}
        save_json(p_mesh / "assets/asset-manifest.json", {**mesh_manifest, "defaults": {}, "assets": [asset]})
        return codes_of((run_lint_ship if ship else run_lint_json)(p_mesh)[1])

    raw = "RAW_AI_MESH_UNPROCESSED"
    draft = mesh_codes(False)
    assert "AI_MESH_POSTPROCESS_PENDING" in draft and raw not in draft, f"A planned mesh is fine in a draft: {draft}"
    assert raw in mesh_codes(True), "A planned mesh must not ship"
    glb.parent.mkdir(parents=True, exist_ok=True)
    glb.write_bytes(b"glTF raw mesh")
    assert raw in mesh_codes(False), "Once the file exists, 'pending' means a raw mesh"
    for generator in ("tripo", "meshy-api", "trellis2", "rodin", "hyper3d", "openmodeling", "hunyuan3d-2.1"):
        for value in (None, False, "true", "pending"):
            assert raw in mesh_codes(True, generator=generator, model=None, postprocessed=value), f"{generator} shipped with postprocessed={value!r}"
        done = mesh_codes(True, generator=generator, model=None, postprocessed=True)
        assert raw not in done and ("LICENSE_BLOCKED_GENERATOR" in done) == generator.startswith("hunyuan"), f"{generator}: {done}"
    assert raw not in mesh_codes(True, generator="gemini-image", model=None, pipeline="i2i-sprite", format=".png", outputPath="assets/a.png", triangles=0, postprocessed=None)
    assert raw not in mesh_codes(True, generator="openmodeling", model=None, pipeline="procedural_manifold", postprocessed=None)
    results.append("PASS [v1.4:ai_mesh_postprocess] 7 generators need postprocessed=true on --ship; planned meshes warn in drafts; sprites & procedural pass")

    # 6. Gate F: a declared escalation must run
    p_fun = init("escalation_gate", "--fun-mode", "viral-mechanic", "--with-starter")
    main_ts = p_fun / "starter/src/main.ts"
    base_source = main_ts.read_text(encoding="utf-8")
    extra = p_fun / "starter/src/escalation.ts"
    wired = (
        "import { EscalationDirector } from './runtime/viralLoop';\n"
        "const director = new EscalationDirector([{ atSec: 5, id: 'a', label: 'faster' }]);\n"
        "export function tick(dt: number): void { director.step(dt, () => undefined); }\n"
    )
    not_wired = "FUN_ESCALATION_NOT_WIRED"
    for label, main_source, module_source, expected in (
        ("spec only", base_source, None, True),
        ("comment only", base_source + "\n// director.step(dt); escalate(); state.escalationLevel = 2;\n", None, True),
        ("string only", base_source + "\nexport const label = 'escalate() difficulty';\n", None, True),
        ("unused function", base_source + "\nexport function escalate(): number { return 1; }\n", None, True),
        ("same value in every stage", base_source + "\nconst STAGES = [{ id: 1, speed: 2 }, { id: 2, speed: 2 }];\nconsole.log(STAGES[0]!.speed);\n", None, True),
        ("unimported file", base_source, wired, True),
        ("type-only import", "import type { tick } from './escalation';\n" + base_source, wired, True),
        ("imported director", "import { tick } from './escalation';\n" + base_source + "\ntick(0.016);\n", wired, False),
        ("stage table", base_source + "\nconst STAGES = [{ id: 1, speed: 2 }, { id: 2, speed: 3 }];\nconsole.log(STAGES[1]!.speed);\n", None, False),
        ("called function", base_source + "\nfunction escalate(): number { return 1; }\nescalate();\n", None, False),
    ):
        main_ts.write_text(main_source, encoding="utf-8")
        if module_source is None:
            if extra.exists():
                extra.unlink()
        else:
            extra.write_text(module_source, encoding="utf-8")
        found = [f["severity"] for f in run_lint_ship(p_fun)[1]["findings"] if f["code"] == not_wired]
        assert found == (["ERROR"] if expected else []), f"Escalation case '{label}' gave {found}"
    main_ts.write_text(base_source, encoding="utf-8")
    rc, rep = run_lint_json(p_fun)
    assert rc == 0 and not_wired in codes_of(rep), "A draft gets a warning, not a failure"
    results.append("PASS [v1.4:escalation_wired] spec-only, commented, unused & unimported escalation fail --ship; running escalation passes")

    # 7. Gate G reads the measured play loop, external URLs and the human sign-off
    write_visual_report(p_fun)
    report_path = p_fun / "qa/visual-report.json"
    report = load_json(report_path)
    for ticks, stalled in ((0, True), (-3, True), (40, False), (None, False)):
        save_json(report_path, {**report, "playLoop": {"ticksDelta": ticks, "rafDelta": 30}})
        assert ("PLAY_LOOP_STALLED" in codes_of(run_lint_ship(p_fun)[1])) is stalled, f"ticksDelta={ticks}"
    save_json(report_path, {**report, "externalUrl": True, "targetUrl": "https://example.com/"})
    external = [f["severity"] for f in run_lint_ship(p_fun)[1]["findings"] if f["code"] == "VISUAL_REPORT_EXTERNAL_URL"]
    assert external == ["ERROR"], "A report from an external URL must block --ship, even with a matching hash"
    pending = [f["severity"] for f in run_lint_ship(p_fun)[1]["findings"] if f["code"] == "HUMAN_VISUAL_SIGN_OFF_PENDING"]
    assert pending == ["INFO"], f"A missing human sign-off must be visible and must not fail: {pending}"
    assert "HUMAN_VISUAL_SIGN_OFF_PENDING" not in codes_of(run_lint_json(p_fun)[1]), "Drafts do not need a sign-off"
    png = p_fun / "qa/captures/desktop-1440.png"
    png.parent.mkdir(parents=True, exist_ok=True)
    png.write_bytes(make_png(16, 16, lambda x, y: (x, y, 9)))
    save_json(
        p_fun / "qa/visual-signoff.json",
        {"status": "approved", "evidenceHashes": {"qa/captures/desktop-1440.png": opengame_verify.compute_file_sha256(png)}},
    )
    assert "HUMAN_VISUAL_SIGN_OFF_PENDING" not in codes_of(run_lint_ship(p_fun)[1]), "A bound sign-off clears the note"
    results.append("PASS [v1.4:gate_g_reports] stalled play loop & external URL reports block --ship; pending human sign-off is INFO")

    # 8. Play loop and canvas rules without a browser
    healthy = {"started": True, "ticksDelta": 40, "rafDelta": 40, "sampleMs": 800, "statusBefore": "ready", "statusAfter": "playing"}
    for expected, change in (
        (None, {}),
        (None, {"ticksDelta": None}),
        (None, {"ticksDelta": None, "rafDelta": 0, "offscreenCanvas": True, "offscreenCanvasChanged": True}),
        ("PLAY_LOOP_STALLED", {"ticksDelta": None, "rafDelta": 0, "offscreenCanvas": True}),
        ("PLAY_LOOP_STALLED", {"ticksDelta": 0}),
        ("PLAY_LOOP_STALLED", {"ticksDelta": None, "rafDelta": 0}),
        ("PLAY_LOOP_STALLED", {"started": False}),
        ("RETRY_RESET_FAILED", {"retryTested": True, "retryOk": False}),
    ):
        defect = opengame_verify.find_play_loop_defect({**healthy, **change})
        assert (defect[0] if defect else None) == expected, f"{change} gave {defect}, expected {expected}"
    for expected, buckets, deviation in ((True, 1, 0.0), (True, 2, 0.4), (False, 2, 14.9), (False, 5, 7.7), (False, 30, 2.0)):
        stats = {"distinctBuckets": buckets, "lumaStdDev": deviation}
        assert opengame_verify.is_blank_canvas(stats) is expected, f"{stats} must be blank={expected}"
    results.append("PASS [v1.4:play_loop_rules] frozen, title-only & failed-retry loops fail; flat-color art is not a blank canvas")

    # 9. The same rules in a real browser
    paint = (
        "const g = document.getElementById('c').getContext('2d');"
        "for (let i = 0; i < 48; i += 1) { g.fillStyle = `hsl(${i * 7.5} 80% ${20 + i}%)`; g.fillRect(i * 30, 0, 30, 900); }"
    )
    black = "const g = document.getElementById('c').getContext('2d'); g.fillStyle = '#000'; g.fillRect(0, 0, 1440, 900);"
    flat_art = "const g = document.getElementById('c').getContext('2d'); g.fillStyle = '#101826'; g.fillRect(0, 0, 1440, 900); g.fillStyle = '#58a6ff'; g.fillRect(500, 300, 300, 300);"
    loop = "(function frame() { requestAnimationFrame(frame); if (window.onFrame) onFrame(); })();"
    text = "<h1 style='position:absolute;left:40px;top:40px;color:#fc6;font:60px serif'>SCORE 1234<br><small style='color:#6cf'>LIVES 3</small></h1>"
    button = "<button {attr} onclick='begin()' style='position:absolute;left:600px;top:500px;padding:20px'>{label}</button>"
    qa = "const qa = window.{hook} = {{ status: 'ready', fixedTicks: 0 }};"
    begin = "function begin() { qa.status = 'playing'; document.querySelector('button')?.remove(); }"
    ticking = "window.onFrame = () => { if (qa.status === 'playing') qa.fixedTicks += 1; };"
    maga_qa, old_qa = qa.format(hook="__MAGA_QA__"), qa.format(hook="__OPENGAME_QA__")
    playing = maga_qa + "qa.status = 'playing';" + ticking
    cases = [
        # name, extra HTML, script, expected reason, expected playLoop fields
        ("black_canvas_with_html", text, black + playing + loop, "BLANK_OR_UNIFORM_CANVAS", {}),
        ("flat_color_art", text, flat_art + playing + loop, None, {"startMethod": None}),
        ("frozen_stub", "", paint + old_qa + "qa.status = 'playing';" + loop, "PLAY_LOOP_STALLED", {"ticksDelta": 0}),
        ("title_only_stub", "", paint + maga_qa + "window.onFrame = () => { qa.fixedTicks += 1; };" + loop, "PLAY_LOOP_STALLED", {"started": False}),
        ("start_then_frozen", button.format(attr="", label="Play"), paint + maga_qa + begin + loop, "PLAY_LOOP_STALLED", {"startMethod": "click", "ticksDelta": 0}),
        ("hook_start_and_retry", "", paint + maga_qa + begin + ticking + "qa.start = begin; qa.retry = () => { qa.fixedTicks = 0; begin(); };" + loop, None, {"startMethod": "hook", "retryOk": True}),
        ("start_button", button.format(attr="", label="출발하기"), paint + old_qa + begin + ticking + loop, None, {"startMethod": "click", "started": True, "retryTested": False}),
        ("start_with_space", "", paint + maga_qa + begin + ticking + "addEventListener('keydown', (e) => { if (e.code === 'Space') begin(); });" + loop, None, {"startMethod": "Space", "statusBefore": "ready", "statusAfter": "playing"}),
        ("broken_retry", "", paint + playing + "qa.retry = () => { qa.status = 'gameover'; };" + loop, "RETRY_RESET_FAILED", {"retryTested": True, "retryOk": False}),
        ("pause_and_resume", "", paint + playing + "qa.pause = () => { qa.status = 'paused'; }; qa.resume = () => { qa.status = 'playing'; };" + loop, None, {"pauseTested": True, "pauseOk": True}),
        ("plain_page", "", paint + loop, None, {"ticksDelta": None, "qaHook": False}),
    ]
    for name, extra_html, script, expected, play_fields in cases:
        project = tmp_root / f"play_{name}"
        dist = project / "starter/dist"
        dist.mkdir(parents=True)
        (dist / "index.html").write_text(
            "<!doctype html><meta charset='utf-8'><link rel='icon' href='data:,'><body style='margin:0;overflow:hidden'>"
            f"<canvas id='c' width='1440' height='900'></canvas>{extra_html}<script>{script}</script>",
            encoding="utf-8",
        )
        rc, out, err = run_bin(["playtest" if name == "plain_page" else "verify", "--project", str(project), "--json"])
        rep = json.loads(out)
        if rc == 3:
            results.append(f"SKIP [v1.4:browser_play_loop] NOT RUN: {rep['reason']}")
            return results
        assert (rc, rep["reason"]) == (1 if expected else 0, expected), f"{name}: {rc} {rep['reason']} {rep['message']} {rep['playLoop']}"
        written = load_json(project / "qa/visual-report.json")
        wrong = {k: written["playLoop"].get(k) for k, v in play_fields.items() if written["playLoop"].get(k) != v}
        assert not wrong and written["playLoop"]["inputSent"] is True, f"{name}: expected {play_fields}, got {written['playLoop']}"
        assert written["canvasBlankCheck"]["checked"] is True and written["humanVisualSignOff"] == "pending"
    assert written["playLoop"]["rafDelta"] > 0
    results.append(f"PASS [v1.4:browser_play_loop] {len(cases)} pages: black canvas under HTML text, frozen, title-only & broken-retry fail; working games pass")

    # 10. --url never proves anything about this project
    p_url = tmp_root / "external_url"
    rc, _, err = run_bin(["init", str(p_url), "--profile", "threejs-webgl", "--with-starter"])
    assert rc == 0, err
    server, url = opengame_verify._start_ephemeral_server(tmp_root / "play_plain_page/starter/dist")
    try:
        rc, out, _ = run_bin(["verify", "--project", str(p_url), "--url", url, "--json"])
        assert rc == 0, f"An external page may still be checked: {out}"
        written = load_json(p_url / "qa/visual-report.json")
        assert written["externalUrl"] is True and written["buildContentSha256"] is None, f"Unbound report expected: {written}"
        rc, out, _ = run_bin(["verify", "--project", str(p_url), "--url", url, "--ship", "--json"])
        rep = json.loads(out)
        assert rc == 1 and rep["reason"] == "EXTERNAL_URL_NOT_SHIPPABLE", f"--url must not ship: {rep['reason']}"
        assert "VISUAL_REPORT_EXTERNAL_URL" in codes_of(rep["lintShip"])
    finally:
        server.shutdown()
        server.server_close()
    results.append("PASS [v1.4:external_url] --url reports carry no source hash and fail --ship")

    # 11. The flagship built from source, on a copy
    flagship = ROOT_DIR / "examples" / "dont-nod-off"
    if not (flagship / "starter/dist/index.html").is_file():
        results.append("SKIP [v1.4:dont-nod-off] NOT RUN: examples/dont-nod-off/starter/dist is not built")
        return results
    copy = tmp_root / "flagship_dont_nod_off"
    shutil.copytree(str(flagship), str(copy), ignore=shutil.ignore_patterns("node_modules", "captures", "*-report.json"))
    rc, out, _ = run_bin(["verify", "--project", str(copy), "--json"])
    rep = json.loads(out)
    assert rc == 0 and rep["playLoop"]["ticksDelta"] > 0 and rep["playLoop"]["retryOk"] is True, f"dont-nod-off must run: {rep}"
    results.append("PASS [v1.4:dont-nod-off] starts, simulates under input and retries in a real browser")
    return results


def test_r2_english_cli_and_ai_mesh(tmp_root: Path) -> List[str]:
    """English-only CLI output, AI 3D meshes hidden behind neutral pipelines, and worker-rendered canvases."""
    results: List[str] = []
    hangul = re.compile("[\\uac00-\\ud7a3]")

    # 1. CLI output is English in every topic, profile and backend
    commands: List[List[str]] = [
        ["--help"], ["choices"], ["doctor"], ["recipe"],
        ["route", "--genre", "arcade", "--dimension", "3d", "--target", "web-portal"],
        ["route", "--genre", "my-own-genre", "--world-source", "realworld-osm", "--multiview", "--modeling", "hybrid"],
        ["route", "--genre", "roguelike", "--world-source", "fictional-pcg"],
        ["route", "--target", "desktop", "--photoreal"],
    ]
    commands += [["choices", "--topic", topic] for topic in opengame.VALID_TOPICS]
    commands += [["recipe", name] for name in opengame.RECIPES]
    for target in route_stack.VALID_TARGETS:
        for dimension in route_stack.VALID_DIMENSIONS:
            commands.append(["route", "--target", target, "--dimension", dimension])
        commands.append(["route", "--target", target, "--open-source-only"])
    commands += [["route", "--genre", "visual-novel", "--dimension", "2d"]]
    commands += [["route", "--modeling", value] for value in route_stack.VALID_MODELING]
    commands += [["route", "--audio", value] for value in route_stack.VALID_AUDIO]
    commands += [["route", "--video", value] for value in route_stack.VALID_VIDEO]
    commands += [["route", "--fun-mode", value] for value in route_stack.VALID_FUN_MODES]
    commands += [args + ["--json"] for args in commands if args != ["--help"]]
    commands += [[name, "--help"] for name in ("setup", "update", "uninstall", "doctor", "choices", "route", "init", "lint", "verify", "recipe")]
    seen_profiles = set()
    for args in commands:
        if args[0] == "doctor":
            rc, out, err = run_bin(args)
        else:  # In-process, because about 140 commands would otherwise each start an interpreter
            stdout, stderr = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                rc = opengame.main(args)
            out, err = stdout.getvalue(), stderr.getvalue()
        assert rc == 0 and out.strip(), f"maga {' '.join(args)} failed: {err}"
        found = hangul.search(out + err)
        assert found is None, f"maga {' '.join(args)} printed Korean near {(out + err)[max(0, found.start() - 40):found.start() + 40]!r}"
        if args[0] == "route" and args[-1] == "--json":
            seen_profiles.add(json.loads(out)["recommendation"]["profileId"])
    assert seen_profiles == set(EXPECTED_STARTER_FILES), f"Route text of these profiles was not checked: {set(EXPECTED_STARTER_FILES) - seen_profiles}"
    for command in (["choices"], ["doctor"], ["recipe"], ["route"]):  # The real entry point as well
        rc, out, err = run_bin(command)
        assert rc == 0 and not hangul.search(out + err), f"bin/maga {command[0]} must print English: {err}"
    results.append(f"PASS [r2:english_cli] {len(commands)} choices, route, doctor, recipe & help outputs contain no Korean (all 11 profiles)")

    # 2. A neutral pipeline does not hide an AI mesh
    p_mesh = tmp_root / "neutral_ai_mesh"
    rc, _, err = run_bin(["init", str(p_mesh), "--profile", "threejs-webgl", "--no-starter"])
    assert rc == 0, err
    manifest = load_json(p_mesh / "assets/asset-manifest.json")
    base = {k: v for k, v in manifest["assets"][0].items() if k not in ("model", "source", "postprocessed", "postprocessPipeline")}
    base["license"] = "Commercial-License"
    glb = p_mesh / base["outputPath"]
    glb.parent.mkdir(parents=True, exist_ok=True)
    glb.write_bytes(b"glTF mesh")

    def mesh_report(**changes: Any) -> Dict[str, Any]:
        save_json(p_mesh / "assets/asset-manifest.json", {**manifest, "defaults": {}, "assets": [{**base, **changes}]})
        return run_lint_ship(p_mesh)[1]

    raw = "RAW_AI_MESH_UNPROCESSED"
    neutral = ("glb", "mesh", "hybrid", "3d", "model", "")
    required = ("Stable Fast 3D", "SPAR3D", "Luma Genie", "CSM", "Sparc3D", "Kaedim")
    for generator in required:
        for pipeline in neutral:
            rep = mesh_report(generator=generator, pipeline=pipeline)
            hits = [f for f in rep["findings"] if f["code"] == raw]
            assert rep["status"] == "FAIL" and [f["severity"] for f in hits] == ["CRITICAL"], f"{generator} shipped with pipeline={pipeline!r}: {rep}"
            assert "pipeline='ai-3d'" in hits[0]["message"] and "ai_3d_postprocessed" in hits[0]["message"]
        assert raw not in codes_of(mesh_report(generator=generator, pipeline="glb", postprocessed=True)), f"Processed {generator} mesh was rejected"
    others = (
        "stable-fast-3d", "stabilityai/stable-fast-3d", "sf3d", "stable-point-aware-3d", "genie", "genie-1.0", "csm.ai", "common_sense_machines",
        "CSM export", "Kaedim export",
        "sloyd", "shap-e", "openai/shap-e", "shape", "TencentARC/InstantMesh", "Wonder3D", "3DTopia/LGM", "unique3d", "DreamFusion", "magic3d",
        "point-e", "MasterpieceStudio", "Spline AI", "neural4d", "3DAI Studio", "trellis2", "rodin", "hyper3d", "openmodeling",
    )
    for generator in others:
        assert raw in codes_of(mesh_report(generator=generator, pipeline="glb")), f"{generator} was not recognized"
    for source_note in (
        "Rodin export, reference pose",
        "https://docs.sloyd.ai/hero.glb",
        "Generated by Kaedim",
        "Kaedim export, reference pose",
        "Generated by CSM",
        "CSM export, reference pose",
        "Generated by Luma Genie",
        "Luma Genie export, reference pose",
    ):
        assert raw in codes_of(mesh_report(generator="manual", source=source_note, pipeline="glb")), f"source={source_note!r} must still be caught"
    for field in ("source", "model", "pipeline"):
        for marker in ("ai-3d", "ai_3d", "image-to-3d", "text-to-3d", "img2mesh", "txt2mesh", "gen3d"):
            changes = {"generator": "in-house-tool", "pipeline": "glb", field: f"{marker} v2" if field != "pipeline" else marker}
            assert raw in codes_of(mesh_report(**changes)), f"{field}={marker!r} was not recognized"
    rep = mesh_report(generator="hunyuan3d-2.1", pipeline="glb", postprocessed=True)
    blocked = [f for f in rep["findings"] if f["code"] == "LICENSE_BLOCKED_GENERATOR"]
    assert blocked and blocked[0]["severity"] == "CRITICAL" and not hangul.search(json.dumps(rep, ensure_ascii=False)), f"Hunyuan3D must stay blocked: {rep}"
    for label, changes in (
        ("sprite", {"generator": "gemini-image", "source": "image-to-3d reference", "pipeline": "i2i-sprite", "format": ".png", "outputPath": "assets/a.png", "triangles": 0}),
        ("procedural", {"generator": "manifold", "source": "replaces an image-to-3d draft", "pipeline": "procedural_manifold"}),
        ("manual", {"generator": "blender", "pipeline": "manual_store"}),
        ("tripod", {"generator": "manual", "source": "camera-tripods-pack", "pipeline": "glb"}),
        ("shape keys", {"generator": "blender-shape-keys", "source": "genie-lamp-photo", "pipeline": "mesh"}),
        ("shape mesh", {"generator": "manual", "source": "box-shape-mesh", "pipeline": "glb"}),
        ("point end", {"generator": "manual", "source": "spline-airfoil point-end", "pipeline": "mesh"}),
        ("csm shadow gen", {"generator": "csm-shadow", "pipeline": "glb"}),
        ("csm map source", {"generator": "manual", "source": "csm-map", "pipeline": "glb"}),
        ("csm shadow prose", {"generator": "manual", "source": "generated by csm-shadow", "pipeline": "glb"}),
        ("kaedim tutorial gen", {"generator": "kaedim-tutorial-ref", "pipeline": "glb"}),
        ("kaedim tutorial source", {"generator": "manual", "source": "kaedim-tutorial-ref", "pipeline": "glb"}),
    ):
        assert raw not in codes_of(mesh_report(**changes)), f"{label} is not an AI mesh"
    # Verify all 11 profiles generate zero Hangul in starter & manifest files on init --with-starter
    for pid in sorted(EXPECTED_STARTER_FILES):
        p_init_en = tmp_root / f"init_en_{pid}"
        rc, out, err = run_bin(["init", str(p_init_en), "--profile", pid, "--with-starter"])
        assert rc == 0 and not hangul.search(out + err), f"init {pid} emitted Korean: {out} {err}"
        for f in p_init_en.rglob("*"):
            if f.is_file() and f.suffix in {".json", ".md", ".ts", ".js", ".mjs", ".html", ".lua", ".gd", ".rpy", ".cs", ".h", ".cpp", ".verse"}:
                txt = f.read_text(encoding="utf-8", errors="ignore")
                m = hangul.search(txt)
                assert m is None, f"init {pid} wrote Korean in {f.relative_to(p_init_en)} near {txt[max(0, m.start()-30):m.start()+30]!r}"
    results.append(f"PASS [r2:neutral_ai_mesh] {len(required)} generators x {len(neutral)} neutral pipelines, {len(others)} more names & 7 wordings need post-processing; false positives & all 11 English init scaffolds pass")

    # 3. A worker-rendered canvas is not an excuse for a stalled game
    worker = {"started": True, "ticksDelta": None, "rafDelta": 0, "offscreenCanvas": True, "offscreenCanvasChanged": True}
    for expected, change in (
        (None, {}),
        (None, {"ticksDelta": 12, "offscreenCanvasChanged": None}),
        ("PLAY_LOOP_STALLED", {"ticksDelta": 0}),
        ("PLAY_LOOP_STALLED", {"offscreenCanvasChanged": False}),
        ("PLAY_LOOP_STALLED", {"offscreenCanvasChanged": None}),
    ):
        defect = opengame_verify.find_play_loop_defect({**worker, **change})
        assert (defect[0] if defect else None) == expected, f"{change} gave {defect}, expected {expected}"
    frame = {"distinctBuckets": 40, "lumaStdDev": 30.0}
    waiting = {"sampleMs": 300, "rafFrames": 0, "ticksDelta": 0, "status": "ready", "offscreenCanvas": True}
    assert (opengame_verify.find_runtime_defect(frame, waiting) or [None])[0] == "RENDER_LOOP_STALLED", "0 ticks and 0 frames is a stall"
    waiting_no_ticks = {"sampleMs": 300, "rafFrames": 0, "ticksDelta": None, "status": "ready", "offscreenCanvas": True}
    assert (opengame_verify.find_runtime_defect(frame, waiting_no_ticks) or [None])[0] == "RENDER_LOOP_STALLED", "offscreenCanvas without playLoop must not silently pass"
    assert opengame_verify.find_runtime_defect(frame, waiting, {**worker, "ticksDelta": 12}) is None, "A worker game may wait on its title screen"
    paint = "for (let i = 0; i < 48; i += 1) { g.fillStyle = 'hsl(' + (i * 7.5 + t) + ' 80% ' + (20 + i) + '%)'; g.fillRect(i * 30, 0, 30, 900); }"
    draw = "let g, t = 0; const paint = () => { " + paint + " t += 9; };"
    animated = draw + "onmessage = (e) => { g = e.data.getContext('2d'); setInterval(paint, 50); };"
    frozen = draw + "onmessage = (e) => { g = e.data.getContext('2d'); paint(); };"
    playing = "window.__MAGA_QA__ = { status: 'playing' };"
    for name, source, hook, expected in (
        ("animated", animated, "", None),
        ("animated_status", animated, playing, None),
        ("frozen", frozen, "", "PLAY_LOOP_STALLED"),
        ("frozen_status", frozen, playing, "PLAY_LOOP_STALLED"),
        ("frozen_ticks", animated, "window.__MAGA_QA__ = { status: 'playing', fixedTicks: 0 };", "RENDER_LOOP_STALLED"),
    ):
        project = tmp_root / f"worker_{name}"
        dist = project / "starter/dist"
        dist.mkdir(parents=True)
        (dist / "index.html").write_text(
            "<!doctype html><meta charset='utf-8'><link rel='icon' href='data:,'><body style='margin:0;overflow:hidden'>"
            f"<canvas id='c' width='1440' height='900'></canvas><script>{hook}"
            f"const worker = new Worker(URL.createObjectURL(new Blob([{json.dumps(source)}])));"
            "const canvas = document.getElementById('c').transferControlToOffscreen(); worker.postMessage(canvas, [canvas]);</script>",
            encoding="utf-8",
        )
        rc, out, _ = run_bin(["verify", "--project", str(project), "--json"])
        rep = json.loads(out)
        if rc == 3:
            results.append(f"SKIP [r2:worker_canvas] NOT RUN: {rep['reason']}")
            return results
        assert (rc, rep["reason"]) == (1 if expected else 0, expected), f"{name}: {rc} {rep['reason']} {rep['message']} {rep['playLoop']}"
    results.append("PASS [r2:worker_canvas] frozen worker canvases fail with or without a status; animated ones pass by changing pixels")
    return results


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="maga_selftest_") as tmp:
        tmp_root = Path(tmp)
        happy = test_all_profiles(tmp_root)
        violations = test_intentional_violations(tmp_root)
        unified = test_unified_cli_and_starters(tmp_root)
        axes = test_three_new_axes(tmp_root)
        gate_g_rea = test_gate_g_and_rea_packaging(tmp_root)
        v12 = test_v12_verify_and_gates(tmp_root)
        evidence = test_runtime_evidence_gates(tmp_root)
        v14 = test_v14_maga(tmp_root)
        r2 = test_r2_english_cli_and_ai_mesh(tmp_root)

    all_cases = happy + violations + unified + axes + gate_g_rea + v12 + evidence + v14 + r2
    skipped = sum(1 for line in all_cases if line.startswith("SKIP"))
    passed = len(all_cases) - skipped
    print("=== MAGA Self-Test Suite ===")
    for line in all_cases:
        print(f"  {line}")
    if skipped:
        print(f"\n{passed}/{len(all_cases)} TESTS PASSED, {skipped} SKIPPED (NOT RUN).")
    else:
        print(f"\nALL {passed}/{len(all_cases)} TESTS PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
