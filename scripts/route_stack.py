#!/usr/bin/env python3
"""MAGA Stack Router CLI.

Routes a game's genre, dimension (2D/2.5D/3D), distribution target, and
modeling strategy to the recommended engine, framework, physics, narrative,
asset pipeline, and MAGA target profile JSON.
"""

from __future__ import annotations

import argparse
import json
import re
import shlex
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT_DIR = Path(__file__).resolve().parent.parent
PROFILES_DIR = ROOT_DIR / "profiles"

VALID_DIMENSIONS = ("2d", "2.5d", "3d")
VALID_TARGETS = ("web", "web-portal", "miniapp", "desktop", "mobile", "console", "roblox", "uefn", "cross-platform")
VALID_WORLD_SOURCES = ("fictional-handcrafted", "fictional-pcg", "realworld-osm")
CANONICAL_MODELING = (
    "procedural",
    "hybrid-openmodeling",
    "hybrid-tripo",
    "hybrid-meshy",
    "manual-store",
)
VALID_MODELING = CANONICAL_MODELING + ("hybrid",)
MODELING_ALIASES: Dict[str, str] = {
    "hybrid": "hybrid-openmodeling",
}
MODELING_TO_BACKEND: Dict[str, str] = {
    "procedural": "procedural",
    "hybrid-openmodeling": "openmodeling",
    "hybrid-tripo": "tripo",
    "hybrid-meshy": "meshy",
    "manual-store": "manual",
}

VALID_AUDIO = (
    "procedural-audio",
    "hybrid-varco",
    "local-acestep",
    "cloud-audio-api",
    "open-discovery",
    "manual-daw-cc0",
)
VALID_VIDEO = (
    "in-engine-cinematic",
    "procedural-video",
    "ai-video-hybrid",
    "open-discovery",
    "manual-video",
)
VALID_FUN_MODES = (
    "auto",
    "narrative-quest",
    "viral-mechanic",
    "hybrid",
)


def normalize_modeling(modeling: str) -> tuple[str, bool]:
    key = modeling.strip().lower()
    if key in MODELING_ALIASES:
        return MODELING_ALIASES[key], True
    if key not in CANONICAL_MODELING:
        raise ValueError(f"Unsupported modeling strategy '{modeling}'. Expected one of: {', '.join(VALID_MODELING)}")
    return key, False

GENRE_METADATA: Dict[str, Dict[str, str]] = {
    "open-world-action": {
        "topology": "open_world_landmark",
        "narrative": "2-Layer: Quest DAG + Facts DB + Ink/Rule DB",
        "physicsStyle": "heavy",
    },
    "action-rpg": {
        "topology": "hub_and_spoke",
        "narrative": "2-Layer: Quest DAG + Facts DB + Ink/Yarn Spinner",
        "physicsStyle": "medium",
    },
    "rpg": {
        "topology": "hub_and_spoke",
        "narrative": "2-Layer: Quest DAG + Facts DB + Ink/Yarn Spinner",
        "physicsStyle": "light",
    },
    "metroidvania": {
        "topology": "metroidvania",
        "narrative": "2-Layer: Ability-Gate Quest DAG + Environmental Storytelling",
        "physicsStyle": "light",
    },
    "roguelike": {
        "topology": "pcg_mission_space",
        "narrative": "2-Layer: Seeded Run DAG + Hades-style Priority Dialogue Queue",
        "physicsStyle": "light",
    },
    "survival": {
        "topology": "open_world_landmark",
        "narrative": "2-Layer: World State Facts + RimWorld-style AI Storyteller Queue",
        "physicsStyle": "heavy",
    },
    "simulation": {
        "topology": "hub_and_spoke",
        "narrative": "2-Layer: Event Queue + Systemic Facts DB",
        "physicsStyle": "light",
    },
    "puzzle": {
        "topology": "linear",
        "narrative": "2-Layer: Knowledge-Gate DAG + Environmental Clues",
        "physicsStyle": "light",
    },
    "fps": {
        "topology": "linear",
        "narrative": "2-Layer: Arena Pacing DAG + Valve Fuzzy Rule DB Barks",
        "physicsStyle": "heavy",
    },
    "battlegrounds": {
        "topology": "open_world_landmark",
        "narrative": "Combat Frame Data IR + Seasonal Progression Facts",
        "physicsStyle": "heavy",
    },
    "obby": {
        "topology": "linear",
        "narrative": "Checkpoint Progression DAG + Kishotenketsu Pacing",
        "physicsStyle": "light",
    },
    "tycoon": {
        "topology": "hub_and_spoke",
        "narrative": "Economy Unlock Graph + Social Loop Events",
        "physicsStyle": "light",
    },
    "arcade": {
        "topology": "linear",
        "narrative": "Mechanics-First Viral Loop (Escalation + Near-Miss + Share Card; Quest DAG optional)",
        "physicsStyle": "light",
        "defaultFunMode": "viral-mechanic",
    },
    "hide-and-seek": {
        "topology": "open_world_landmark",
        "narrative": "Social Clip Loop (Camouflage/Deception + Comedy Failure + Instant Rematch)",
        "physicsStyle": "medium",
        "defaultFunMode": "viral-mechanic",
    },
    "viral-toy": {
        "topology": "linear",
        "narrative": "1-Verb Tactile Toy (Visible Body/Object Loss + 10-20s Escalation + Share URL)",
        "physicsStyle": "medium",
        "defaultFunMode": "viral-mechanic",
    },
    "visual-novel": {
        "topology": "hub_and_spoke",
        "narrative": "2-Layer: Quest DAG + Ren'Py Script (.rpy) + Rollback-Safe Facts",
        "physicsStyle": "light",
        "defaultFunMode": "narrative-quest",
    },
    "narrative-adventure": {
        "topology": "hub_and_spoke",
        "narrative": "2-Layer: Quest DAG + Ren'Py Script (.rpy) / Ink + Persistent Facts",
        "physicsStyle": "light",
    },
    "dating-sim": {
        "topology": "hub_and_spoke",
        "narrative": "2-Layer: Relationship Facts DB + Ren'Py Script (.rpy) Branching DAG",
        "physicsStyle": "light",
    },
}


# English QA text for profiles whose recommendedQa field is written in Korean
QA_STACK_EN: Dict[str, str] = {
    "cocos-creator": "TypeScript tsc + Jest logic tests + memory QA on real devices with mini-app DevTools (WeChat/Telegram/LINE)",
    "phaser4": "Deterministic headless core + Playwright + touch/memory tests on real iOS Safari over HTTPS",
    "renpy": "renpy lint (official static script check) + MAGA Quest DAG softlock linter + automatic branch traversal",
    "threejs-webgl": "Deterministic headless core + Playwright + memory tests on real iOS Safari over HTTPS",
}
# English versions of coordinates.importConversionNote, which the profiles also write in Korean
IMPORT_NOTES_EN: Dict[str, str] = {
    "cocos-creator": "RH +Y Up, -Z Forward, 1m. Directly compatible with glTF 2.0. The 2D UI canvas is a separate layer in pixels.",
    "defold": "RH +Y Up, -Z Forward. Works well with glTF 2.0 and 2D/3D scenes (state the PPU scale for 2D pixel coordinates).",
    "godot4": "RH +Y Up, -Z Forward, 1m, identical to Three.js. Excellent glTF 2.0 import compatibility.",
    "phaser4": "Phaser 4 screen coordinates are +X right, +Y down. Keep the design IR in meters and convert at runtime with PPU (64px/m).",
    "renpy": "Ren'Py 2D screen coordinates at 1920x1080 (xalign/yalign). The zone/spawn map in the design IR maps to the scene connection topology.",
    "roblox": (
        "1 stud = 0.28m (1m = about 3.5714 studs). Set Scale Unit='Meter' in the 3D Importer when importing glTF (meters). "
        "Never resize meshes that contain bones with the Studio scale gizmo."
    ),
    "threejs-webgl": "glTF 2.0 with RH +Y Up, 1m. Align the front to -Z and normalize to positive scale during ingest.",
    "threejs-webgpu": (
        "glTF 2.0 faces +Z and Three.js faces -Z, so rotate geometry, bones and colliders 180 degrees around Y exactly once during "
        "ingest/packing. Never use negative scale (det < 0)."
    ),
    "uefn": "LH +Z Up, +X Forward, 1cm units, the same as Unreal 5. Apply the x100 scale exactly once when ingesting glTF (RH +Y Up, 1m).",
    "unity6": (
        "When converting the MAGA standard IR (glTF RH +Y Up) to Unity (LH +Y Up, +Z Forward), let the importer (glTFast) handle X-axis "
        "mirroring and triangle winding consistently. No negative scale may remain."
    ),
    "unreal5": (
        "When converting the MAGA standard IR (meters, RH +Y Up) to Unreal (cm, LH +Z Up, +X Forward), fix the x100 scale and axis "
        "mapping exactly once in the import pipeline (Interchange/glTF)."
    ),
}


def load_profile(profile_id: str) -> Dict[str, Any]:
    path = PROFILES_DIR / f"{profile_id}.json"
    if not path.exists():
        raise FileNotFoundError(f"Profile not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def route(
    genre: str,
    dimension: str,
    target: str,
    modeling: str,
    photoreal: bool = False,
    open_source_only: bool = False,
    audio: str = "hybrid-varco",
    video: str = "in-engine-cinematic",
    world_source: str = "fictional-handcrafted",
    multiview: bool = False,
    fun_mode: str = "auto",
) -> Dict[str, Any]:
    genre_key = " ".join(str(genre).split()).lower()
    if not genre_key:
        raise ValueError("Genre must not be empty.")
    world_source_key = (world_source or "fictional-handcrafted").strip().lower()
    if world_source_key not in VALID_WORLD_SOURCES:
        raise ValueError(
            f"Unsupported world-source '{world_source}'. Expected one of: {', '.join(VALID_WORLD_SOURCES)}"
        )
    genre_info = GENRE_METADATA.get(
        genre_key,
        {
            "topology": "hub_and_spoke",
            "narrative": "2-Layer: Quest DAG + Ink/Yarn Spinner",
            "physicsStyle": "medium",
        },
    )

    rationale: List[str] = []
    warnings: List[str] = []
    if genre_key not in GENRE_METADATA:
        warnings.append(
            f"'{genre_key}' is a custom genre without a built-in preset, so generic defaults (hub_and_spoke) were applied. "
            f"Built-in genres: {', '.join(sorted(GENRE_METADATA))}"
        )

    if target == "roblox":
        profile_id = "roblox"
        framework = "Rojo v7.8.1 + Rokit + Pesde + Lune + Asphalt + Jecs + ProfileStore + Blink (+ optional roblox-ts)"
        physics = "Roblox Physics + Workspace.AuthorityMode=Server (Prediction/Rollback) + Spatial Query (do not use .Touched)"
        narrative = "MAGA Quest DAG -> Lune Luau Data Module + ProfileStore Facts"
        rationale.append("The Roblox target gives you built-in discovery traffic, free multiplayer, Server Authority (generally available since 2026-07) and the built-in Studio MCP (34 tools).")
        warnings.append("Stay within 20,000 tris per MeshPart, 4 bones per vertex, and a 600-800MB client memory ceiling on 2GB mobile devices.")
        warnings.append("Roblox Cube 3D weights are under a research-only RAIL-MS license, so never bundle them commercially.")
    elif target == "uefn":
        profile_id = "uefn"
        framework = "Unreal Editor for Fortnite (UEFN) + Verse Creative Devices"
        physics = "Fortnite Server-Authoritative Physics & Devices"
        narrative = "MAGA Quest DAG -> Verse State Machine + Accolades/Tracker Devices"
        rationale.append("UEFN gives you Fortnite's built-in discovery traffic, free global multiplayer with crossplay, UE5-class visuals and creator payouts.")
        warnings.append("Design around the hard cap of 100,000 memory units per island (publishing fails above it) and the lack of custom C++ and external HTTP APIs.")
        warnings.append("UEFN uses LH +Z Up with 1cm units, so apply the x100 scale conversion exactly once when ingesting glTF (RH +Y Up, 1m).")
    elif target == "miniapp":
        profile_id = "cocos-creator"
        framework = "Cocos Creator 3.8+ (TypeScript + Mini-App Subpackages)"
        physics = "Builtin AABB / Box2D (2D) or PhysX/Bullet WASM (lightweight 3D)"
        narrative = genre_info["narrative"]
        rationale.append("Cocos Creator is the best fit for WeChat, TikTok, LINE, Kakao and Telegram mini-apps and instant games, where an initial main package <=4MB plus remote Asset Bundles is the standard.")
        warnings.append("Move large textures and scenes into remote Asset Bundles to stay within mini-app WebView memory (<=300MB) and the 4MB initial package limit.")
    elif genre_key in ("visual-novel", "narrative-adventure", "dating-sim") and dimension == "2d":
        profile_id = "renpy"
        framework = "Ren'Py 8.3+ (Python 3 + .rpy Script + SDL2/WebGL)"
        physics = "None (driven by a branching narrative state machine)"
        narrative = genre_info["narrative"]
        rationale.append("Ren'Py 8 is the global standard for visual novels and story-driven 2D games: fully text-based scripts (.rpy), built-in rollback and saves, and Steam, mobile and web builds from one project.")
        warnings.append("Declare every mutable story variable with a `default` statement so Ren'Py rollback cannot corrupt state.")
    elif target == "web-portal":
        if dimension == "2d" and not open_source_only:
            profile_id = "phaser4"
            framework = "Phaser 4 (Beam WebGL + Canvas2D; alt: PixiJS v8)"
            physics = "Phaser Arcade Physics (AABB) or Matter.js"
            rationale.append("For 2D portal releases, the dedicated 2D profile Phaser 4 fits best: SpriteGPULayer/TilemapGPULayer draw in a single call and the initial download stays small (<=5MB).")
            warnings.append("Pack texture atlases (<=2048px) and stay under the ~300MB VRAM ceiling on iOS Safari.")
        elif open_source_only:
            profile_id = "defold"
            framework = "Defold 1.9+ (Lua + bob.jar Headless CLI + Poki/CrazyGames Extensions)"
            physics = "Box2D (built-in 2D) / Bullet3D (built-in 3D)"
            rationale.append("Unity (20-40MB) and Godot (~31MB) miss Poki's <=5MB portal limit. Defold offers both a 1-2MB HTML5 bundle and a scene editor.")
            warnings.append("Use Basis Universal texture compression and atlas batching to keep the initial HTML5 bundle <=5MB.")
        else:
            profile_id = "threejs-webgl"
            framework = "Three.js WebGLRenderer (or Defold / PlayCanvas 2 for editor-based portal)"
            physics = (
                "three-mesh-bvh + custom capsule/AABB (ultra-light)"
                if genre_info["physicsStyle"] == "light"
                else "Rapier3D WASM (in a Web Worker, with static colliders merged per chunk)"
            )
            rationale.append("WebGL2 is the safest choice for Poki (2-3% drop-off per extra MB, <=5MB initial download recommended), CrazyGames and iOS Safari.")
            warnings.append("iOS Safari closes the tab without warning at ~300MB of GPU memory, so KTX2 compression and FXAA with pixelRatio capped at 1.5-1.8 are required.")
        narrative = genre_info["narrative"]
    elif target == "web":
        if dimension == "2d":
            profile_id = "phaser4"
            framework = "Phaser 4 (batteries-included 2D on Beam WebGL) or PixiJS v8 (dense WebGPU VFX)"
            physics = "Phaser Arcade Physics / Matter.js / Rapier2D WASM"
            rationale.append("For 2D web games, the Phaser 4 profile avoids 3D engine overhead and provides single-draw-call layers plus a dedicated 2D starter and budget.")
            warnings.append("Pack sprites into atlases of 2048px or less instead of loading individual PNGs, to protect mobile iOS VRAM (<=300MB).")
        elif dimension == "2.5d":
            profile_id = "threejs-webgpu"
            framework = "Three.js WebGPURenderer + TSL (orthographic or narrow FOV) or PixiJS v8"
            physics = "three-mesh-bvh or Rapier3D WASM"
            rationale.append("When 2.5D needs true 3D lighting, shadows and a Z-buffer, Three.js TSL supports both WebGPU and WebGL2 from a single shader source.")
        else:
            profile_id = "threejs-webgpu"
            framework = "Three.js WebGPURenderer + TSL (automatic WebGL2 fallback; add R3F only for UI/editor layers)"
            physics = (
                "three-mesh-bvh + custom capsule/AABB"
                if genre_info["physicsStyle"] == "light"
                else "Rapier3D WASM (@dimforge/rapier3d-compat) + recast-navigation-js (build-time NavMesh)"
            )
            rationale.append("The default 3D web track combines TSL (one codebase for WGSL and GLSL) with budgets proven in koreauni-gta (3.5ms shader compile, 4MB upload, Arrival swap).")
            warnings.append("Three.js WebGPURenderer is still experimental, so InstancedMesh/BatchedMesh batching and separate QA of the WebGL2 fallback are required.")
            warnings.append("Measure performance on real iOS devices over https:// only. Over http://, Safari disables JIT and Rapier runs 75-87x slower.")
        narrative = genre_info["narrative"]
    elif target in ("desktop", "console"):
        if photoreal and not open_source_only and dimension == "3d":
            profile_id = "unreal5"
            framework = "Unreal Engine 5.5–5.9+ (Nanite + Lumen + World Partition)"
            physics = "Chaos Physics"
            narrative = "MAGA Quest DAG + Yarn Spinner / Gameplay Tags"
            rationale.append("For photorealistic AAA/AA 3D on PC and console, the Unreal 5 Nanite/Lumen pipeline is the right fit.")
            warnings.append("Unreal uses LH +Z Up with 1cm units, so fix the x100 scale and axis mapping exactly once when ingesting glTF (RH +Y Up, 1m).")
        elif target == "console" and not open_source_only:
            profile_id = "unity6"
            framework = "Unity 6 (6.6+ URP/HDRP + Unity CLI 1.0 + Unity-MCP)"
            physics = "PhysX 5 / Unity Physics (DOTS)"
            narrative = "MAGA Quest DAG + Ink / Yarn Spinner"
            rationale.append("For commercial projects that launch on consoles at the same time, Unity 6 offers a stable console certification pipeline and URP.")
            warnings.append("Unity uses a left-handed (LH/CW) coordinate system, so verify the glTFast import conversion and make sure no negative scales remain.")
        else:
            profile_id = "godot4"
            framework = "Godot 4.4–4.6+ (MIT, Forward+/Mobile + GdUnit4 CI)"
            physics = "Jolt Physics (built into Godot 4.4+)" if dimension != "2d" else "Godot 2D Physics"
            narrative = "MAGA Quest DAG + Dialogic / Godot Dialogue Manager / Ink"
            rationale.append("Godot 4 is the first open-source choice for desktop: MIT with 0% royalties, text-based .tscn/.tres scenes, and --headless Docker CI.")
    else:  # mobile or cross-platform
        if open_source_only:
            profile_id = "godot4"
            framework = "Godot 4.4–4.6+ (MIT, Mobile Renderer + Jolt)"
            physics = "Jolt Physics" if dimension != "2d" else "Godot 2D Physics"
            narrative = "MAGA Quest DAG + Dialogic / Ink"
            rationale.append("For mobile or cross-platform games limited to open source (MIT), the Godot 4 Mobile renderer is the best fit.")
        else:
            profile_id = "unity6"
            framework = "Unity 6 (6.6+ URP + Addressables + Unity-MCP)"
            physics = "PhysX 5" if dimension != "2d" else "Box2D (Unity Physics 2D)"
            narrative = "MAGA Quest DAG + Ink / Yarn Spinner"
            rationale.append("Unity 6 URP has the most mature ecosystem for commercial releases across iOS/Android app stores, PC and consoles.")
            warnings.append("Unity web builds are 20-40MB+ and risk iOS Safari out-of-memory crashes, so consider a separate Three.js target if you also ship on the web.")

    canonical_modeling, used_legacy_alias = normalize_modeling(modeling)
    modeling_backend = MODELING_TO_BACKEND[canonical_modeling]

    if used_legacy_alias:
        rationale.append(
            f"Compatibility mapping: --modeling {modeling} -> {canonical_modeling} "
            "(without a local GPU, choose --modeling hybrid-tripo or --modeling hybrid-meshy)."
        )

    if canonical_modeling == "procedural":
        asset_pipeline = (
            "Pure code / procedural (no GPU or API needed): Manifold (watertight CSG) + three-bvh-csg + "
            "Blender Python (bpy) dimension JSON + Meshopt/KTX2"
        )
    elif canonical_modeling == "hybrid-openmodeling":
        asset_pipeline = (
            "Hybrid openmodeling (local GPU, no API cost, TRELLIS.2 requires NVIDIA >=24GB VRAM, Linux verified (official Microsoft repo; lower-VRAM/Windows ports are community/unverified)): "
            "terrain, buildings, interiors and colliders = procedural Manifold/bpy | "
            "characters, creatures and hero props = openmodeling batch factory (TRELLIS.2 MIT + SkinTokens + automatic LOD/KTX2/Meshopt) + fallbackProcedural"
        )
    elif canonical_modeling == "hybrid-tripo":
        asset_pipeline = (
            "Hybrid Tripo API (no local GPU needed, TRIPO_API_KEY): "
            "terrain, buildings, interiors and colliders = procedural Manifold/bpy | "
            "characters, creatures and hero props = Tripo API + mandatory automatic post-processing (weld->decimate/LOD->xatlas->KTX2->Meshopt) + fallbackProcedural"
        )
        warnings.append(
            "Guard against excessive polygon counts in raw Tripo output: one plain box was measured at 1.46M tris. "
            "The linter blocks raw meshes with postprocessed=false as RAW_AI_MESH_UNPROCESSED (CRITICAL). See adapters/tripo-meshy.md."
        )
    elif canonical_modeling == "hybrid-meshy":
        asset_pipeline = (
            "Hybrid Meshy API (no local GPU needed, MESHY_API_KEY): "
            "terrain, buildings, interiors and colliders = procedural Manifold/bpy | "
            "characters, creatures and hero props = Meshy API (fast generation, auto-rigging) + mandatory automatic post-processing (weld->decimate/LOD->xatlas->KTX2->Meshopt) + fallbackProcedural"
        )
        warnings.append(
            "Clean up raw Meshy meshes before use: patched UVs, excessive polygons and unnormalized bone weights (4 per vertex) need post-processing. "
            "The linter blocks raw meshes with postprocessed=false as RAW_AI_MESH_UNPROCESSED (CRITICAL). See adapters/tripo-meshy.md."
        )
    else:  # manual-store
        asset_pipeline = (
            "Reuse-first free/open libraries & handmade assets: NVIDIA SimReady (OpenUSD CC-BY-4.0) / Epic Fab & Quixel Megascans (Fab Standard multi-engine) / "
            "Poly Haven, ambientCG, Kenney, KayKit, Quaternius (CC0) / Mixamo / Blender + "
            "USD/FBX->GLB glTF-Transform packing (KTX2/Meshopt/LOD) + fallbackProcedural"
        )

    audio_key = (audio or "hybrid-varco").strip().lower()
    if audio_key not in VALID_AUDIO:
        raise ValueError(f"Unsupported audio strategy '{audio}'. Expected one of: {', '.join(VALID_AUDIO)}")
    video_key = (video or "in-engine-cinematic").strip().lower()
    if video_key not in VALID_VIDEO:
        raise ValueError(f"Unsupported video strategy '{video}'. Expected one of: {', '.join(VALID_VIDEO)}")

    if audio_key == "procedural-audio":
        audio_pipeline = (
            "AI-composed procedural DSP (free, ultra-light): offline TS/Python DSP composition in the koreauni-gta style + "
            "Web Audio/Tone.js/Strudel + ZZFX + automatic LUFS/seam/spectrogram QA"
        )
    elif audio_key == "hybrid-varco":
        audio_pipeline = (
            "Hybrid NC AI VARCO Sound (VARCO_API_KEY) + procedural fallback: "
            "multitrack BGM, SFX, ambience and creature voices + Loop/Variation API + FFmpeg loudnorm OGG post-processing"
        )
    elif audio_key == "local-acestep":
        audio_pipeline = (
            "Open-source BGM on a local GPU (e.g. the MIT-licensed ACE-Step family; search for the latest model when you run it) + procedural/VARCO SFX + "
            "FFmpeg loudnorm (-16 LUFS) gapless OGG post-processing"
        )
    elif audio_key == "cloud-audio-api":
        audio_pipeline = (
            "Commercial audio services (no GPU needed; search for the latest models when you run it: Suno paid BGM, ElevenLabs, Fish Audio, Grok TTS) + "
            "FFmpeg loudnorm OGG post-processing (free tiers and Udio may not be used commercially)"
        )
    elif audio_key == "open-discovery":
        audio_pipeline = (
            "Search for and adopt the latest open-source models (GitHub/HuggingFace at run time, e.g. ACE-Step, Qwen-TTS, CosyVoice, open Fish Audio models) + "
            "license and revenue-cap check + FFmpeg loudnorm OGG post-processing"
        )
    else:
        audio_pipeline = "Manual DAW / free commercial packs (Sonniss GDC royalty-free, Kenney, OpenGameArt, Freesound CC0/CC-BY) + FMOD/Wwise + FFmpeg loudnorm"

    if video_key == "in-engine-cinematic":
        video_pipeline = "Real-time in-engine cutscenes (0MB extra download, multilingual subtitles, live 60fps direction) + trailers from engine capture/Remotion/FFmpeg"
    elif video_key == "procedural-video":
        video_pipeline = "Code-driven trailers and motion: Remotion + 60fps engine capture (or a Playwright draft) + FFmpeg H.264/VP9"
    elif video_key == "ai-video-hybrid":
        video_pipeline = (
            "Hybrid i2v from existing images (search for the latest models when you run it: Higgsfield, Google Flow, Grok, Kling/Seedance, Runway) + FFmpeg compression "
            "(never in the initial web/portal bundle, remote streaming only)"
        )
    elif video_key == "open-discovery":
        video_pipeline = (
            "Search for and adopt the latest open-source video models (e.g. the Wan and LTX-Video families, or the newest open weights at run time) + "
            "license check + FFmpeg H.264 faststart compression"
        )
    else:
        video_pipeline = "Manual video production (Blender Sequencer / After Effects / DaVinci Resolve) + FFmpeg H.264 faststart"

    fun_mode_req = (fun_mode or "auto").strip().lower()
    if fun_mode_req not in VALID_FUN_MODES:
        raise ValueError(f"Unsupported fun mode '{fun_mode}'. Expected one of: {', '.join(VALID_FUN_MODES)}")
    if fun_mode_req == "auto":
        resolved_fun_mode = genre_info.get(
            "defaultFunMode",
            "viral-mechanic" if genre_key in ("arcade", "obby", "puzzle", "battlegrounds", "hide-and-seek", "viral-toy") else (
                "narrative-quest" if genre_key in ("visual-novel", "narrative-adventure", "dating-sim", "rpg") else "hybrid"
            ),
        )
    else:
        resolved_fun_mode = fun_mode_req

    if resolved_fun_mode == "viral-mechanic":
        fun_loop_guidance = (
            "Mechanics first, no story required (references/13-viral-fun-and-idea-to-playable.md): "
            "toy-first greybox (1-2 inputs, visible loss, escalation within 10-20s, instant retry in under 1s, shareable result card, daily seed/URL ghost) -> "
            "Quest DAG requirement disabled (mode='mechanics-only'), checked automatically by viralLoop.ts + Gate F."
        )
    elif resolved_fun_mode == "narrative-quest":
        fun_loop_guidance = (
            "Story and Quest DAG first: macro Quest DAG + global Facts DB + micro dialogue (Ink/Yarn/Ren'Py) + Gate C softlock proof."
        )
    else:
        fun_loop_guidance = (
            "Hybrid fun: a tactile 30-second micro loop + escalation and clip-worthy moments + a mid/long-term Quest DAG or progression loop."
        )

    profile = load_profile(profile_id)
    profile_rel = f"profiles/{profile_id}.json"

    choice_tradeoffs: List[Dict[str, str]] = []
    if profile_id == "phaser4":
        choice_tradeoffs.append(
            {
                "axis": "2D Web: Phaser 4 vs Defold vs Godot 4",
                "chosen": "phaser4",
                "alternative": "defold / godot4",
                "tradeoff": (
                    "Phaser 4 is the best fit for code-first TypeScript 2D web games within Poki's <=5MB limit. "
                    "Choose Defold if you need a scene editor plus 1-2MB HTML5 and mobile builds together, or Godot 4 for native 2D on Steam."
                ),
            }
        )
    elif profile_id == "defold":
        choice_tradeoffs.append(
            {
                "axis": "Portal Engine: Defold vs Three.js WebGL vs Godot 4",
                "chosen": "defold",
                "alternative": "threejs-webgl / phaser4",
                "tradeoff": (
                    "Defold combines 1-2MB HTML5 builds with a scene editor and Poki/CrazyGames SDKs. "
                    "Choose Three.js/Phaser 4 for TypeScript and AI-written web code, or Godot 4/Unity 6 for large native 3D games."
                ),
            }
        )
    elif profile_id == "cocos-creator":
        choice_tradeoffs.append(
            {
                "axis": "Mini-App: Cocos Creator vs Three.js WebGL vs Unity 6",
                "chosen": "cocos-creator",
                "alternative": "threejs-webgl / phaser4",
                "tradeoff": (
                    "Cocos Creator is the industry standard for WeChat, TikTok, LINE, Kakao and Telegram mini-apps that split a <=4MB main package into subpackages. "
                    "Phaser 4 or Three.js WebGL is simpler if you only need an ultra-light web link without an editor."
                ),
            }
        )
    elif profile_id == "renpy":
        choice_tradeoffs.append(
            {
                "axis": "Narrative: Ren'Py 8 vs Godot 4 + Ink/Dialogic",
                "chosen": "renpy",
                "alternative": "godot4 / phaser4",
                "tradeoff": (
                    "Ren'Py 8 is by far the fastest way to build a visual novel, with fully text-based scripts (.rpy) and built-in rollback, saves and localization. "
                    "Godot 4 + Ink/Dialogic suits RPGs that mix in real-time action or physics exploration."
                ),
            }
        )
    elif target in ("web", "web-portal"):
        choice_tradeoffs.append(
            {
                "axis": "WebGL vs WebGPU vs Defold",
                "chosen": profile_id,
                "alternative": "threejs-webgl / defold" if profile_id == "threejs-webgpu" else "threejs-webgpu / defold",
                "tradeoff": (
                    "WebGL2 has 99%+ support, a 0.5-3.3s first frame on iPhone, and the least drop-off on Poki (<=5MB). "
                    "WebGPU (85-90% support, 6.9-13.5s first frame on iPhone) is stronger for single-source TSL shaders, compute shaders and large open worlds. "
                    "Defold is also a strong alternative if you want editor-based 1-2MB portal builds."
                ),
            }
        )
    elif target in ("roblox", "uefn"):
        choice_tradeoffs.append(
            {
                "axis": "UGC Platform: Roblox vs UEFN (Fortnite)",
                "chosen": profile_id,
                "alternative": "uefn" if profile_id == "roblox" else "roblox",
                "tradeoff": (
                    "Roblox leads in AI and CI automation through Rojo/Lune/Studio MCP (34 tools) and has huge younger and casual traffic. "
                    "UEFN (Verse) offers UE5-class graphics and Fortnite crossplay traffic, with a 100k memory cap and a closed CLI."
                ),
            }
        )
    else:
        choice_tradeoffs.append(
            {
                "axis": "Godot 4 vs Unity 6 vs Unreal 5",
                "chosen": profile_id,
                "alternative": "unity6" if profile_id == "godot4" else "godot4",
                "tradeoff": (
                    "Unity 6 is the first choice for mobile app stores, ads/IAP SDKs, console certification and its asset store, but it is weak for web delivery (20-40MB+, OOM risk) and headless CI. "
                    "Godot 4 has 0% royalties (MIT) and the best --headless CI. Unreal 5 is for photorealistic AAA with Nanite/Lumen."
                ),
            }
        )

    modeling_alt = (
        "hybrid-tripo / hybrid-meshy / procedural"
        if canonical_modeling == "hybrid-openmodeling"
        else "hybrid-openmodeling / procedural"
    )
    choice_tradeoffs.append(
        {
            "axis": "Modeling Strategy",
            "chosen": canonical_modeling,
            "alternative": modeling_alt,
            "tradeoff": (
                "5 supported modeling backends: procedural (no GPU/API, ultra-light) | "
                "hybrid-openmodeling (local GPU, no API cost, TRELLIS.2 MIT with automatic packing, NVIDIA >=24GB VRAM, Linux verified (official Microsoft repo; lower-VRAM/Windows ports are community/unverified)) | "
                "hybrid-tripo (no GPU, Tripo API, post-processing required) | "
                "hybrid-meshy (no GPU, Meshy API, rigging/post-processing required) | "
                "manual-store(Blender/Quaternius CC0/Mixamo). "
                "Hunyuan3D (license excludes KR/EU/UK) and Cube 3D (research-only RAIL-MS) are blocked for commercial use."
            ),
        }
    )

    choice_tradeoffs.append(
        {
            "axis": "Audio / BGM / Voice Strategy",
            "chosen": audio_key,
            "alternative": "open-discovery / procedural-audio / local-acestep / cloud-audio-api" if audio_key == "hybrid-varco" else "open-discovery / hybrid-varco / procedural-audio",
            "tradeoff": (
                "Do not pin versions, tools or run paths. Search for the newest model in each family and the newest open-source options (open-discovery: ACE-Step, Qwen-TTS, CosyVoice, Fish Audio and others) when you run it. "
                "procedural-audio (AI composition and DSP in the koreauni-gta style) | hybrid-varco (NC AI VARCO Sound, perpetual commercial rights on paid plans) | "
                "local-acestep (free local BGM, MIT) | cloud-audio-api (latest Suno paid, ElevenLabs, Grok TTS and Fish Audio models). "
                "Meta AudioGen/MusicGen (CC-BY-NC), Udio (non-commercial), free tiers and non-commercial open weights are blocked for commercial use."
            ),
        }
    )

    if world_source_key == "realworld-osm":
        world_pipeline = (
            "Real map data (OSM + DEM): extract roads, sidewalks, building footprints and POIs from Overpass/OSM -> "
            "project to a flat local plane in meters around the origin -> match 4m TerrainGrid diagonals -> flatten slopes with slopes.json (<=12%) -> "
            "raycast 13cm sidewalk offsets -> automatic audit for 0 buildings on roadways and road roughness <1cm (adapters/realworld-osm.md)"
        )
        rationale.append(
            "Real map data (realworld-osm) selected: world/world-spec.json is set up with the pipeline proven in koreauni-gta (matching 4m heightfield diagonals, slopes.json <=12%, 13cm sidewalk offset, 0 buildings on roadways)."
        )
        warnings.append(
            "Open worlds built from real maps must keep 128m chunk streaming, atomic Arrival swaps, split 3.5ms shader compiles and the 4MB/frame upload budget (Stage 5)."
        )
        choice_tradeoffs.append(
            {
                "axis": "World Source (world-source)",
                "chosen": "realworld-osm",
                "alternative": "fictional-handcrafted / fictional-pcg",
                "tradeoff": (
                    "realworld-osm extracts the roads, buildings and elevation of real cities, campuses and shopping districts at 1:1 meter scale, "
                    "but it requires slope flattening (slopes.json) and chunk streaming optimization. fictional-handcrafted suits small stages, "
                    "and fictional-pcg suits endless dungeons and roguelikes."
                ),
            }
        )
    elif world_source_key == "fictional-pcg":
        world_pipeline = "Procedural generation (WFC / BSP / Mission-Space Graph): seeded room/zone connections + proof of 0 softlocks"
        choice_tradeoffs.append(
            {
                "axis": "World Source (world-source)",
                "chosen": "fictional-pcg",
                "alternative": "fictional-handcrafted / realworld-osm",
                "tradeoff": (
                    "fictional-pcg is best for endless seeded replayability, but it requires varied modules and Mission-Space softlock checks."
                ),
            }
        )
    else:
        world_pipeline = "Handmade or template-based fictional map: four-act pacing + BotW-style sightline landmarks"

    effective_multiview = bool(multiview or (dimension != "2d" and canonical_modeling.startswith("hybrid-")))
    if multiview:
        rationale.append(
            "4-view i2i turnaround enabled (--multiview): collect source_photos -> 4 transparentBackground PNG views (front/left/right/back, 90 degrees, even lighting, A-pose) -> route to the 3D backend (references/09-multiview-reference-pipeline.md)."
        )

    ws_flag = f" --world-source {world_source_key}" if world_source_key != "fictional-handcrafted" else ""
    mv_flag = " --multiview" if multiview else ""
    genre_slug = re.sub(r"[^a-z0-9]+", "-", genre_key).strip("-") or "custom"
    next_cmd = (
        f"maga init ./my-{genre_slug}-game "
        f"--profile {profile_id} --name \"My Game\" --genre {shlex.quote(genre_key)} --dimension {dimension} "
        f"--modeling {canonical_modeling} --audio {audio_key} --video {video_key} "
        f"--fun-mode {resolved_fun_mode}{ws_flag}{mv_flag} --with-starter"
    )

    return {
        "input": {
            "genre": genre_key,
            "dimension": dimension,
            "target": target,
            "modeling": canonical_modeling,
            "modelingRequested": modeling,
            "audio": audio_key,
            "video": video_key,
            "funMode": resolved_fun_mode,
            "worldSource": world_source_key,
            "multiview": multiview,
            "photoreal": photoreal,
            "openSourceOnly": open_source_only,
        },
        "recommendation": {
            "profileId": profile_id,
            "profilePath": profile_rel,
            "profileName": profile["name"],
            "engine": profile["engine"],
            "framework": framework,
            "physics": physics,
            "narrative": narrative,
            "funMode": resolved_fun_mode,
            "funLoopGuidance": fun_loop_guidance,
            "mapTopology": "open_world_landmark" if world_source_key == "realworld-osm" else genre_info["topology"],
            "worldSource": world_source_key,
            "worldPipeline": world_pipeline,
            "modelingStrategy": canonical_modeling,
            "modelingBackend": modeling_backend,
            "multiviewTurnaround": effective_multiview,
            "assetPipeline": asset_pipeline,
            "audioStrategy": audio_key,
            "audioPipeline": audio_pipeline,
            "videoStrategy": video_key,
            "videoPipeline": video_pipeline,
            "qaStack": QA_STACK_EN.get(profile_id, profile["recommendedQa"]),
        },
        "profileSummary": {
            "coordinates": {
                **profile["coordinates"],
                "importConversionNote": IMPORT_NOTES_EN.get(profile_id, profile["coordinates"].get("importConversionNote")),
            },
            "assetBudget": {
                "maxAssetMb": profile["assetBudget"]["maxAssetMb"],
                "maxCharacterTris": profile["assetBudget"]["maxCharacterTris"],
                "maxPropTris": profile["assetBudget"]["maxPropTris"],
                "maxTexturePx": profile["assetBudget"]["maxTexturePx"],
                "maxDrawCallsPerAsset": profile["assetBudget"]["maxDrawCallsPerAsset"],
                "requireLod": profile["assetBudget"]["requireLod"],
            },
            "performanceBudget": profile["performanceBudget"],
            "blockedGenerators": [g["id"] for g in profile["licensePolicy"]["blockedGenerators"]],
            "restrictedCommercialGenerators": [
                g["id"] for g in profile["licensePolicy"]["restrictedGenerators"] if g.get("blockCommercial")
            ],
            "requiredSafetyGuards": profile["requiredSafetyGuards"],
        },
        "choiceTradeoffs": choice_tradeoffs,
        "rationale": rationale,
        "warnings": warnings,
        "nextCommand": next_cmd,
    }


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="MAGA stack router: recommends optimal engine, framework, physics, narrative, asset pipeline, and profile JSON."
    )
    parser.add_argument("--genre", default="open-world-action", help="Game genre (e.g. open-world-action, action-rpg, metroidvania, roguelike, battlegrounds)")
    parser.add_argument("--dimension", choices=VALID_DIMENSIONS, default="3d", help="Game dimension")
    parser.add_argument("--target", choices=VALID_TARGETS, default="web", help="Primary distribution target")
    parser.add_argument(
        "--modeling",
        choices=VALID_MODELING,
        default="hybrid-openmodeling",
        help="3D/2D modeling backend (procedural|hybrid-openmodeling|hybrid-tripo|hybrid-meshy|manual-store; 'hybrid' aliases hybrid-openmodeling)",
    )
    parser.add_argument(
        "--audio",
        choices=VALID_AUDIO,
        default="hybrid-varco",
        help="Audio/BGM/SFX/Voice backend (procedural-audio|hybrid-varco|local-acestep|cloud-audio-api|manual-daw-cc0)",
    )
    parser.add_argument(
        "--video",
        choices=VALID_VIDEO,
        default="in-engine-cinematic",
        help="Cutscene/trailer video backend (in-engine-cinematic|procedural-video|ai-video-hybrid|manual-video)",
    )
    parser.add_argument(
        "--world-source",
        choices=VALID_WORLD_SOURCES,
        default="fictional-handcrafted",
        help="World map source (fictional-handcrafted|fictional-pcg|realworld-osm)",
    )
    parser.add_argument(
        "--multiview",
        action="store_true",
        help="Enable 4-view transparent i2i turnaround reference pipeline (front/left/right/back)",
    )
    parser.add_argument(
        "--fun-mode",
        choices=VALID_FUN_MODES,
        default="auto",
        help="Core fun architecture (auto|viral-mechanic|narrative-quest|hybrid)",
    )
    parser.add_argument("--photoreal", action="store_true", help="Require AAA photorealistic visuals (Nanite/Lumen)")
    parser.add_argument("--open-source-only", action="store_true", help="Restrict native engine recommendation to MIT/open-source")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON output")
    args = parser.parse_args(argv)

    try:
        result = route(
            genre=args.genre,
            dimension=args.dimension,
            target=args.target,
            modeling=args.modeling,
            photoreal=args.photoreal,
            open_source_only=args.open_source_only,
            audio=args.audio,
            video=args.video,
            world_source=args.world_source,
            multiview=args.multiview,
            fun_mode=args.fun_mode,
        )
    except (ValueError, FileNotFoundError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    rec = result["recommendation"]
    ps = result["profileSummary"]
    coords = ps["coordinates"]
    print(f"=== MAGA Stack Route Recommendation ===")
    print(f"Target Profile : {rec['profileId']} ({rec['profilePath']})")
    print(f"Engine         : {rec['engine']}")
    print(f"Framework      : {rec['framework']}")
    print(f"Physics        : {rec['physics']}")
    print(f"Narrative      : {rec['narrative']}")
    print(f"Fun Mode       : [{rec['funMode']}] {rec['funLoopGuidance']}")
    print(f"Map Topology   : {rec['mapTopology']}")
    print(f"World Source   : {rec['worldSource']} — {rec['worldPipeline']}")
    print(f"Modeling       : {rec['modelingStrategy']} (backend={rec['modelingBackend']}, multiview={rec['multiviewTurnaround']})")
    print(f"Asset Pipeline : {rec['assetPipeline']}")
    print(f"Audio Pipeline : [{rec['audioStrategy']}] {rec['audioPipeline']}")
    print(f"Video Pipeline : [{rec['videoStrategy']}] {rec['videoPipeline']}")
    print(f"QA Stack       : {rec['qaStack']}")
    print(
        f"Coordinates    : {coords['handedness'].upper()} | Up {coords['upAxis']} | "
        f"Fwd {coords['forwardAxis']} | 1 {coords['unitName']} = {coords['unitMeters']}m"
    )
    print(
        f"Key Budgets    : Asset <= {ps['assetBudget']['maxAssetMb']}MB | "
        f"Char <= {ps['assetBudget']['maxCharacterTris']} tris | "
        f"Prop <= {ps['assetBudget']['maxPropTris']} tris | "
        f"RAM <= {ps['performanceBudget']['maxRamMb']}MB"
    )
    print(
        f"License Block  : {', '.join(ps['blockedGenerators'] + ps['restrictedCommercialGenerators'])}"
    )
    if result.get("choiceTradeoffs"):
        print("\nChoice Tradeoffs:")
        for t in result["choiceTradeoffs"]:
            print(f"  [{t['axis']}] chosen={t['chosen']} (alt={t['alternative']})")
            print(f"    -> {t['tradeoff']}")
    if result["rationale"]:
        print("\nRationale:")
        for r in result["rationale"]:
            print(f"  - {r}")
    if result["warnings"]:
        print("\nWarnings:")
        for w in result["warnings"]:
            print(f"  ! {w}")
    print(f"\nNext step:\n  {result['nextCommand']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
