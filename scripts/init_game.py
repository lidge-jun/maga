#!/usr/bin/env python3
"""MAGA Project Initializer CLI.

Initializes a new MAGA project folder (`bible/`, `world/`, `assets/`,
`narrative/`, `qa/`, `maga.json`) pre-calibrated to one of the 11 target
profiles so it passes `opengame_lint.py` cleanly out of the box.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from route_stack import GENRE_METADATA
from starter_templates import generate_starter

ROOT_DIR = SCRIPTS_DIR.parent
PROFILES_DIR = ROOT_DIR / "profiles"
TEMPLATES_DIR = ROOT_DIR / "templates"

VALID_PROFILES = (
    "threejs-webgpu",
    "threejs-webgl",
    "phaser4",
    "defold",
    "cocos-creator",
    "renpy",
    "godot4",
    "unity6",
    "unreal5",
    "roblox",
    "uefn",
)
VALID_WORLD_SOURCES = (
    "fictional-handcrafted",
    "fictional-pcg",
    "realworld-osm",
)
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
    "narrative-quest",
    "viral-mechanic",
    "hybrid",
)
# A new project only plans its AI meshes. Set true after the pipeline below has really run on the generated file.
POSTPROCESS_NOT_RUN = "pending"
POSTPROCESS_PIPELINE_STEPS = ["weld", "decimate", "lod", "xatlas", "ktx2", "meshopt"]


def normalize_modeling(modeling: str) -> str:
    key = (modeling or "hybrid-openmodeling").strip().lower()
    if key in MODELING_ALIASES:
        return MODELING_ALIASES[key]
    if key not in CANONICAL_MODELING:
        raise ValueError(f"Unsupported modeling strategy '{modeling}'. Expected one of: {', '.join(VALID_MODELING)}")
    return key


def load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def adapt_world_spec(
    template: Dict[str, Any],
    profile: Dict[str, Any],
    title: str,
    world_source: str = "fictional-handcrafted",
) -> Dict[str, Any]:
    world = json.loads(json.dumps(template))
    coords = profile["coordinates"]
    perf = profile["performanceBudget"]

    world["worldId"] = "".join(c if c.isalnum() else "_" for c in title.lower()).strip("_") or "starter_world"
    world["worldSource"] = world_source
    if world_source == "realworld-osm":
        world["topology"] = "open_world_landmark"
        world["osm"] = {
            "originLat": 37.5894,
            "originLng": 127.0323,
            "bboxMeters": 1024,
            "terrainGridStepMeters": 4,
            "maxRoadSlopePct": 12,
            "sidewalkOffsetMeters": 0.13,
            "verticalDatum": "primary-entrance-pedestrian-surface",
            "verticalDatumVerified": False,
            "heightfieldDiagonalAligned": True,
            "buildingRoadClearanceChecked": False,
            "roadRoughnessMaxCm": 1.0,
            "slopesPlanPath": "world/slopes.json",
        }
        # Never seed fictional plaza props (fountain/stalls) into a real-world OSM scaffold
        world["props"] = []
        world["landmarks"] = []
    elif world_source == "fictional-pcg":
        world["topology"] = "pcg_mission_space"

    world["coordinates"] = {
        "handedness": coords["handedness"],
        "upAxis": coords["upAxis"],
        "forwardAxis": coords["forwardAxis"],
        "unitName": coords["unitName"],
        "unitMeters": coords["unitMeters"],
    }

    # Scale world geometry cleanly when target unit differs from 1 meter (e.g. Unreal cm or Roblox studs)
    unit_meters = float(coords["unitMeters"])
    scale_factor = 1.0 / unit_meters if unit_meters > 0 else 1.0

    def scale_val(v: float) -> float:
        return round(v * scale_factor, 3)

    for key in ("minX", "maxX", "minY", "maxY", "minZ", "maxZ", "marginMeters"):
        if key in world["bounds"]:
            world["bounds"][key] = scale_val(float(world["bounds"][key]))

    world["terrain"]["killPlaneY"] = scale_val(float(world["terrain"]["killPlaneY"]))
    world["terrain"]["rescueOffsetY"] = scale_val(float(world["terrain"]["rescueOffsetY"]))
    world["terrain"]["maxSlopeDeg"] = min(float(world["terrain"]["maxSlopeDeg"]), float(perf["maxWorldSlopeDeg"]))

    world["streaming"]["chunkSizeMeters"] = min(
        int(world["streaming"]["chunkSizeMeters"]),
        int(perf["recommendedChunkMeters"]),
    )
    world["streaming"]["uploadBudgetMbPerFrame"] = min(
        float(world["streaming"]["uploadBudgetMbPerFrame"]),
        float(perf["maxUploadMbPerFrame"]),
    )
    world["streaming"]["shaderBudgetMsPerFrame"] = min(
        float(world["streaming"]["shaderBudgetMsPerFrame"]),
        float(perf["maxShaderMsPerFrame"]),
    )

    for zone in world.get("zones", []):
        zone["center"] = [scale_val(float(x)) for x in zone["center"]]
        zone["radius"] = scale_val(float(zone["radius"]))

    for spawn in world.get("spawns", []):
        spawn["position"] = [scale_val(float(x)) for x in spawn["position"]]
        spawn["radius"] = scale_val(float(spawn["radius"]))
        spawn["slopeDeg"] = min(float(spawn.get("slopeDeg", 0.0)), float(world["terrain"]["maxSlopeDeg"]))

    for prop in world.get("props", []):
        prop["position"] = [scale_val(float(x)) for x in prop["position"]]
        prop["radius"] = scale_val(float(prop["radius"]))
        prop["slopeDeg"] = min(float(prop.get("slopeDeg", 0.0)), float(world["terrain"]["maxSlopeDeg"]))

    return world


def adapt_asset_manifest(
    template: Dict[str, Any],
    profile: Dict[str, Any],
    commercial: bool,
    modeling: str = "hybrid-openmodeling",
    multiview: bool = False,
    dimension: str = "3d",
) -> Dict[str, Any]:
    manifest = json.loads(json.dumps(template))
    budget = profile["assetBudget"]
    canonical_modeling = normalize_modeling(modeling)
    backend = MODELING_TO_BACKEND[canonical_modeling]

    manifest["commercial"] = commercial
    manifest["targetProfile"] = profile["id"]
    manifest["modelingStrategy"] = canonical_modeling

    allowed_formats = budget["allowedFormats"]
    # 2D is decided by the project dimension as well as by 2D-only profiles (e.g. godot4 --dimension 2d)
    is_2d = (
        dimension == "2d"
        or profile.get("dimension") == "2d"
        or (int(budget["maxCharacterTris"]) == 0 and int(budget["maxPropTris"]) == 0)
    )
    use_turnaround = bool(multiview or (not is_2d and canonical_modeling.startswith("hybrid-")))
    if is_2d:
        default_fmt = ".png"
        manifest["defaults"]["coordinateSystem"] = "screen_2d_y_down"
    else:
        default_fmt = ".glb" if ".glb" in allowed_formats else allowed_formats[0]
    manifest["defaults"]["format"] = default_fmt
    manifest["defaults"]["compression"] = budget["compression"]
    manifest["defaults"]["generator"] = "procedural-2d" if (is_2d and canonical_modeling == "procedural") else backend

    if use_turnaround:
        manifest["defaults"]["turnaround"] = {
            "generationMode": "i2i",
            "referenceGrounded": True,
            "orthographic": True,
            "imageModel": "auto",
            "views": ["front", "left", "right", "back"],
            "transparentBackground": True,
            "evenLighting": True,
            "angleStepDeg": 90,
        }

    if not is_2d and backend in ("tripo", "meshy"):
        manifest["defaults"]["postprocessed"] = POSTPROCESS_NOT_RUN
        manifest["defaults"]["postprocessPipeline"] = list(POSTPROCESS_PIPELINE_STEPS)
        manifest["defaults"]["apiKeyEnv"] = "TRIPO_API_KEY" if backend == "tripo" else "MESHY_API_KEY"
    elif not is_2d and backend == "openmodeling":
        manifest["defaults"]["postprocessed"] = POSTPROCESS_NOT_RUN
        manifest["defaults"]["postprocessPipeline"] = list(POSTPROCESS_PIPELINE_STEPS)

    for asset in manifest.get("assets", []):
        is_char = asset.get("category") in ("character", "hero", "npc", "avatar")
        is_ai_slot = is_char or "ai" in str(asset.get("pipeline", "")).lower()

        if is_2d:
            asset["pipeline"] = "2d_illustration" if profile["id"] == "renpy" else "2d_sprite_atlas"
            asset["generator"] = "procedural-2d" if canonical_modeling == "procedural" else "manual-2d"
            asset["license"] = "MIT" if canonical_modeling == "procedural" else "CC0/Commercial-2D"
            asset["triangles"] = 0
            asset["bonesPerVertex"] = 0
            asset["hasLod"] = False
            asset["lodLevels"] = []
            asset["fileSizeMb"] = round(min(float(asset["fileSizeMb"]), float(budget["maxAssetMb"]) * 0.5), 2)
            asset["drawCalls"] = min(int(asset["drawCalls"]), int(budget["maxDrawCallsPerAsset"]))
            asset["texturePx"] = min(int(asset["texturePx"]), int(budget["maxTexturePx"]))
            asset["format"] = default_fmt
            asset["prompt"] = f"2D game sprite of {asset['name']}, clean silhouette, transparent background, consistent light direction"
            asset["fallbackProcedural"] = f"{asset['id']}_rect_proxy"
            if asset.get("outputPath"):
                asset["outputPath"] = Path(asset["outputPath"]).with_suffix(default_fmt).as_posix()
            if multiview and is_char:
                asset["turnaround"] = {
                    "refsDir": f"assets/refs/{asset['id']}",
                    "generationMode": "i2i",
                    "referenceGrounded": True,
                    "orthographic": True,
                    "imageModel": "auto",
                    "views": ["front", "left", "right", "back"],
                    "transparentBackground": True,
                    "evenLighting": True,
                    "angleStepDeg": 90,
                }
            continue

        if canonical_modeling == "procedural":
            if is_ai_slot:
                asset["pipeline"] = "procedural_bpy"
                asset["generator"] = "procedural"
                asset["license"] = "MIT"
        elif canonical_modeling == "manual-store":
            asset["pipeline"] = "manual_store"
            asset["generator"] = "manual"
            asset["license"] = "CC0/Commercial-Store"
        elif canonical_modeling == "hybrid-openmodeling":
            if is_ai_slot:
                asset["pipeline"] = "ai_3d_postprocessed"
                asset["generator"] = "openmodeling"
                asset["model"] = "trellis2"
                asset["license"] = "MIT"
                asset["postprocessed"] = POSTPROCESS_NOT_RUN
                asset["postprocessPipeline"] = list(POSTPROCESS_PIPELINE_STEPS)
        elif canonical_modeling in ("hybrid-tripo", "hybrid-meshy"):
            if is_ai_slot:
                asset["pipeline"] = "ai_3d_postprocessed"
                asset["generator"] = backend
                asset["license"] = "Commercial-API-Tripo" if backend == "tripo" else "Commercial-API-Meshy"
                asset["postprocessed"] = POSTPROCESS_NOT_RUN
                asset["postprocessPipeline"] = list(POSTPROCESS_PIPELINE_STEPS)

        if use_turnaround and is_ai_slot:
            asset["turnaround"] = {
                "refsDir": f"assets/refs/{asset['id']}",
                "generationMode": "i2i",
                "referenceGrounded": True,
                "orthographic": True,
                "imageModel": "auto",
                "views": ["front", "left", "right", "back"],
                "transparentBackground": True,
                "evenLighting": True,
                "angleStepDeg": 90,
            }

        tri_cap = int(budget["maxCharacterTris"] if is_char else budget["maxPropTris"])
        asset["triangles"] = min(int(asset["triangles"]), max(100, int(tri_cap * 0.75)))
        if asset.get("lodLevels"):
            lod0 = asset["triangles"]
            asset["lodLevels"] = [lod0, max(50, int(lod0 * 0.55)), max(24, int(lod0 * 0.25))]
        asset["fileSizeMb"] = round(min(float(asset["fileSizeMb"]), float(budget["maxAssetMb"]) * 0.6), 2)
        asset["drawCalls"] = min(int(asset["drawCalls"]), int(budget["maxDrawCallsPerAsset"]))
        asset["texturePx"] = min(int(asset["texturePx"]), int(budget["maxTexturePx"]))
        asset["bonesPerVertex"] = min(int(asset.get("bonesPerVertex", 0)), int(budget["maxSkinningBonesPerVertex"]))
        asset["format"] = default_fmt
        asset["hasLod"] = True if budget.get("requireLod", True) else asset.get("hasLod", True)

    return manifest


def adapt_media_manifest(
    template: Dict[str, Any],
    profile: Dict[str, Any],
    commercial: bool,
    audio: str = "hybrid-varco",
    video: str = "in-engine-cinematic",
) -> Dict[str, Any]:
    media = json.loads(json.dumps(template))
    audio_key = (audio or "hybrid-varco").strip().lower()
    video_key = (video or "in-engine-cinematic").strip().lower()
    if audio_key not in VALID_AUDIO:
        raise ValueError(f"Unsupported audio strategy '{audio}'. Expected one of: {', '.join(VALID_AUDIO)}")
    if video_key not in VALID_VIDEO:
        raise ValueError(f"Unsupported video strategy '{video}'. Expected one of: {', '.join(VALID_VIDEO)}")

    media["commercial"] = commercial
    media["targetProfile"] = profile["id"]
    media["audioStrategy"] = audio_key
    media["videoStrategy"] = video_key

    audio_gen_map = {
        "procedural-audio": ("procedural-dsp", "MIT"),
        "hybrid-varco": ("varco-sound", "Commercial-VARCO-Sound"),
        "local-acestep": ("ace-step", "MIT"),
        "cloud-audio-api": ("suno-pro", "Commercial-Suno-Pro"),
        "open-discovery": ("open-source-audio", "MIT/Apache-2.0"),
        "manual-daw-cc0": ("manual-daw", "CC0/Commercial-OST"),
    }
    bgm_gen, bgm_lic = audio_gen_map[audio_key]
    sfx_gen, sfx_lic = (
        ("procedural-webaudio", "MIT")
        if audio_key in ("procedural-audio", "local-acestep", "open-discovery")
        else (("varco-sound", "Commercial-VARCO-Sound") if audio_key == "hybrid-varco" else (("elevenlabs-sfx", "Commercial-ElevenLabs") if audio_key == "cloud-audio-api" else ("manual-cc0", "CC0")))
    )

    for track in media.get("audio", []):
        if track.get("kind") == "bgm":
            track["generator"] = bgm_gen
            track["license"] = bgm_lic
        elif track.get("generator") != "procedural-webaudio":
            track["generator"] = sfx_gen
            track["license"] = sfx_lic
        track["normalized"] = True
        track["format"] = ".ogg"

    video_gen_map = {
        "in-engine-cinematic": ("in-engine-capture", "MIT"),
        "procedural-video": ("procedural-remotion-playwright", "MIT"),
        "ai-video-hybrid": ("kling4-ffmpeg", "Commercial-AI-Video"),
        "open-discovery": ("open-source-video", "Apache-2.0"),
        "manual-video": ("manual-davinci", "Commercial-Original"),
    }
    vgen, vlic = video_gen_map[video_key]
    for vid in media.get("videos", []):
        vid["generator"] = vgen
        vid["license"] = vlic
        vid["inInitialBundle"] = False

    return media


def adapt_fun_spec(
    template: Dict[str, Any],
    title: str,
    genre: str,
    fun_mode: str = "hybrid",
) -> Dict[str, Any]:
    spec = json.loads(json.dumps(template))
    mode = (fun_mode or "hybrid").strip().lower()
    if mode not in VALID_FUN_MODES:
        raise ValueError(f"Unsupported fun mode '{fun_mode}'. Expected one of: {', '.join(VALID_FUN_MODES)}")
    spec["funMode"] = mode
    spec["genre"] = genre
    spec["shareArtifact"]["resultLineTemplate"] = (
        f"{title} — {{{{SCORE}}}}% left! Beat my run: {{{{CHALLENGE_URL}}}}"
    )
    return spec


def init_project(
    project_dir: Path,
    title: str,
    profile_id: str,
    genre: str,
    dimension: str = "3d",
    distribution: str | None = None,
    modeling: str = "hybrid-openmodeling",
    audio: str = "hybrid-varco",
    video: str = "in-engine-cinematic",
    world_source: str = "fictional-handcrafted",
    multiview: bool = False,
    fun_mode: str = "hybrid",
    commercial: bool = True,
    force: bool = False,
    with_starter: bool = True,
) -> Dict[str, Any]:
    title = " ".join(str(title).split())
    genre = " ".join(str(genre).split())
    if not title:
        raise ValueError("Game title must not be empty.")
    if not genre:
        raise ValueError("Genre must not be empty.")

    profile_path = PROFILES_DIR / f"{profile_id}.json"
    if not profile_path.exists():
        raise FileNotFoundError(f"Unknown profile '{profile_id}' (expected {profile_path})")

    if world_source not in VALID_WORLD_SOURCES:
        raise ValueError(f"Unsupported world-source '{world_source}'. Expected one of: {', '.join(VALID_WORLD_SOURCES)}")

    if project_dir.exists() and not project_dir.is_dir():
        raise NotADirectoryError(f"'{project_dir}' exists and is not a directory.")
    if project_dir.exists() and any(project_dir.iterdir()) and not force:
        raise FileExistsError(f"Directory '{project_dir}' already exists and is not empty. Pass --force to overwrite.")

    warnings: List[str] = []
    if genre.lower() not in GENRE_METADATA:
        warnings.append(
            f"Custom genre '{genre}' has no built-in preset; generic defaults are used "
            f"(presets: {', '.join(sorted(GENRE_METADATA))})."
        )

    canonical_modeling = normalize_modeling(modeling)
    modeling_backend = MODELING_TO_BACKEND[canonical_modeling]

    profile = load_json(profile_path)
    dist = distribution or profile["category"]
    if profile.get("dimension") == "2d" and dimension == "3d":
        dimension = "2d"

    for sub in ("bible", "design", "world", "assets", "media", "narrative", "qa"):
        (project_dir / sub).mkdir(parents=True, exist_ok=True)

    # 3. world/world-spec.json
    world_tpl = load_json(TEMPLATES_DIR / "world-spec.json")
    world_spec = adapt_world_spec(world_tpl, profile, title, world_source=world_source)
    save_json(project_dir / "world" / "world-spec.json", world_spec)

    # Keep the older file name when --force rewrites a project that already uses it
    config_name = "maga.json"
    if (project_dir / "opengame.json").is_file() and not (project_dir / config_name).is_file():
        config_name = "opengame.json"

    created_files = [
        config_name,
        "bible/game-bible.md",
        "design/fun-spec.json",
        "world/world-spec.json",
        "assets/asset-manifest.json",
        "media/media-manifest.json",
        "narrative/quest-graph.json",
        "qa/edge-case-checklist.md",
    ]

    if world_source == "realworld-osm":
        osm_cfg = {
            "schemaVersion": "1.0.0",
            "source": "overpass-api",
            "originLat": world_spec["osm"]["originLat"],
            "originLng": world_spec["osm"]["originLng"],
            "bboxMeters": world_spec["osm"]["bboxMeters"],
            "demSource": "terrarium-tiles",
            "terrainGridStepMeters": world_spec["osm"]["terrainGridStepMeters"],
            "maxRoadSlopePct": world_spec["osm"]["maxRoadSlopePct"],
            "sidewalkOffsetMeters": world_spec["osm"]["sidewalkOffsetMeters"],
            "stairPromoteSlopePct": 36,
            "roadRoughnessMaxCm": world_spec["osm"]["roadRoughnessMaxCm"],
            "outputs": {
                "slopesPlan": "world/slopes.json",
                "bakedWorld": "world/baked/world.json",
                "bakedNav": "world/baked/nav.bin",
            },
        }
        save_json(project_dir / "world" / "osm-config.json", osm_cfg)
        created_files.append("world/osm-config.json")

    is_open_world_like = (
        world_source == "realworld-osm"
        or genre in ("open-world-action", "survival", "battlegrounds")
    )
    optimization_stage = {
        "enabled": True,
        "chunkSizeMeters": int(world_spec["streaming"]["chunkSizeMeters"]),
        "preloadAheadSeconds": 1.6,
        "preloadAheadMaxMeters": 36,
        "maxShaderMsPerFrame": float(world_spec["streaming"]["shaderBudgetMsPerFrame"]),
        "maxNewPipelinesPerFrame": 2,
        "maxConcurrentPipelineQueue": 12,
        "maxUploadMbPerFrame": float(world_spec["streaming"]["uploadBudgetMbPerFrame"]),
        "releaseCpuBuffersAfterUpload": True,
        "atomicChunkSwap": True,
        "crowdInstancing": True,
        "expectedNpcCount": 120 if is_open_world_like else 24,
        "crowdPromoteRadiusM": 28,
        "crowdDemoteRadiusM": 31,
        "propLodNearHysteresisM": [14, 20],
        "propLodFarHysteresisM": [85, 135],
        "zeroAllocRegressionGate": True,
        "headlessQaHarness": (
            "starter/qa/playwright-smoke.mjs"
            if (with_starter and profile_id in ("threejs-webgpu", "threejs-webgl"))
            else None
        ),
    }

    # 1. maga.json
    project_config = {
        "schemaVersion": "1.0.0",
        "title": title,
        "genre": genre,
        "dimension": dimension,
        "distribution": dist,
        "profile": profile_id,
        "profilePath": f"profiles/{profile_id}.json",
        "modeling": canonical_modeling,
        "modelingBackend": modeling_backend,
        "audio": audio,
        "video": video,
        "funMode": fun_mode,
        "worldSource": world_source,
        "multiview": bool(multiview or (dimension != "2d" and canonical_modeling.startswith("hybrid-"))),
        "commercial": commercial,
        "targetRegions": ["KR", "GLOBAL"],
        "safetyGuards": {guard: True for guard in profile["requiredSafetyGuards"]},
        "optimizationStage": optimization_stage,
    }
    save_json(project_dir / config_name, project_config)

    # 2. bible/game-bible.md
    bible_tpl = (TEMPLATES_DIR / "game-bible.md").read_text(encoding="utf-8")
    bible_text = (
        bible_tpl.replace("{{GAME_TITLE}}", title)
        .replace("{{TARGET_PROFILE}}", profile_id)
        .replace("{{GENRE}}", genre)
        .replace("{{DIMENSION}}", dimension)
        .replace("{{DISTRIBUTION}}", dist)
    )
    (project_dir / "bible" / "game-bible.md").write_text(bible_text, encoding="utf-8")

    # 4. assets/asset-manifest.json
    asset_tpl = load_json(TEMPLATES_DIR / "asset-manifest.json")
    asset_manifest = adapt_asset_manifest(
        asset_tpl,
        profile,
        commercial=commercial,
        modeling=canonical_modeling,
        multiview=multiview,
        dimension=dimension,
    )
    save_json(project_dir / "assets" / "asset-manifest.json", asset_manifest)

    # 5. media/media-manifest.json (Audio BGM/SFX/Voice + Video Cutscenes/Trailers)
    media_tpl = load_json(TEMPLATES_DIR / "media-manifest.json")
    media_manifest = adapt_media_manifest(
        media_tpl,
        profile,
        commercial=commercial,
        audio=audio,
        video=video,
    )
    save_json(project_dir / "media" / "media-manifest.json", media_manifest)

    # 5b. design/fun-spec.json (Viral Fun & Idea-to-Playable Loop Spec)
    fun_tpl = load_json(TEMPLATES_DIR / "fun-spec.json")
    fun_spec = adapt_fun_spec(fun_tpl, title=title, genre=genre, fun_mode=fun_mode)
    save_json(project_dir / "design" / "fun-spec.json", fun_spec)

    # 5c. design/design-direction.md & design/visual-spec.json (Game Art & UI Direction — Gate G)
    dir_tpl = TEMPLATES_DIR / "design-direction.md"
    if dir_tpl.exists():
        (project_dir / "design" / "design-direction.md").write_text(
            dir_tpl.read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        created_files.append("design/design-direction.md")
    vis_tpl = TEMPLATES_DIR / "visual-spec.json"
    if vis_tpl.exists():
        save_json(project_dir / "design" / "visual-spec.json", load_json(vis_tpl))
        created_files.append("design/visual-spec.json")

    # 6. narrative/quest-graph.json (mechanics-only bypass when fun_mode == 'viral-mechanic')
    if fun_mode == "viral-mechanic":
        quest_doc = {
            "schemaVersion": "1.0.0",
            "mode": "mechanics-only",
            "note": "Non-narrative viral-mechanic project: core fun is validated by Gate F (design/fun-spec.json) instead of RPG Quest DAG.",
            "facts": {},
            "npcs": [],
            "quests": [],
        }
        save_json(project_dir / "narrative" / "quest-graph.json", quest_doc)
    else:
        quest_tpl = load_json(TEMPLATES_DIR / "quest-graph.json")
        save_json(project_dir / "narrative" / "quest-graph.json", quest_tpl)

    # 7. qa/edge-case-checklist.md
    checklist_text = (TEMPLATES_DIR / "edge-case-checklist.md").read_text(encoding="utf-8")
    (project_dir / "qa" / "edge-case-checklist.md").write_text(checklist_text, encoding="utf-8")

    starter_files: List[str] = []
    if with_starter:
        starter_files = generate_starter(
            project_dir=project_dir,
            title=title,
            profile=profile,
            genre=genre,
            fun_mode=fun_mode,
            dimension=dimension,
        )
        created_files.extend(starter_files)

    return {
        "projectDir": str(project_dir.resolve()),
        "profile": profile_id,
        "modeling": canonical_modeling,
        "modelingBackend": modeling_backend,
        "audio": audio,
        "video": video,
        "funMode": fun_mode,
        "worldSource": world_source,
        "multiview": project_config["multiview"],
        "title": title,
        "hasStarter": with_starter,
        "starterFiles": starter_files,
        "createdFiles": created_files,
        "warnings": warnings,
    }


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Initialize a new MAGA project scaffold calibrated to a target profile."
    )
    parser.add_argument("project_dir", nargs="?", default=None, help="Target project directory path (positional)")
    parser.add_argument("--dir", dest="dir_opt", default=None, help="Target project directory path")
    parser.add_argument("--title", "--name", dest="title", default="Untitled MAGA", help="Game title")
    parser.add_argument("--profile", required=True, choices=VALID_PROFILES, help="Target profile ID")
    parser.add_argument("--genre", default="open-world-action", help="Game genre")
    parser.add_argument("--dimension", default="3d", choices=("2d", "2.5d", "3d"), help="Game dimension")
    parser.add_argument("--distribution", default=None, help="Distribution target override")
    parser.add_argument(
        "--modeling",
        default="hybrid-openmodeling",
        choices=VALID_MODELING,
        help="Modeling backend (procedural|hybrid-openmodeling|hybrid-tripo|hybrid-meshy|manual-store; 'hybrid' aliases hybrid-openmodeling)",
    )
    parser.add_argument(
        "--audio",
        default="hybrid-varco",
        choices=VALID_AUDIO,
        help="Audio/BGM/SFX/Voice backend (procedural-audio|hybrid-varco|local-acestep|cloud-audio-api|manual-daw-cc0)",
    )
    parser.add_argument(
        "--video",
        default="in-engine-cinematic",
        choices=VALID_VIDEO,
        help="Cutscene/trailer video backend (in-engine-cinematic|procedural-video|ai-video-hybrid|manual-video)",
    )
    parser.add_argument(
        "--world-source",
        default="fictional-handcrafted",
        choices=VALID_WORLD_SOURCES,
        help="World generation source (fictional-handcrafted|fictional-pcg|realworld-osm)",
    )
    parser.add_argument(
        "--multiview",
        action="store_true",
        help="Populate 4-view transparent i2i turnaround metadata in assets/asset-manifest.json",
    )
    parser.add_argument(
        "--fun-mode",
        default="hybrid",
        choices=VALID_FUN_MODES,
        help="Core fun architecture (viral-mechanic|narrative-quest|hybrid)",
    )
    parser.add_argument("--non-commercial", action="store_true", help="Mark project as non-commercial/research")
    parser.add_argument(
        "--with-starter",
        dest="with_starter",
        action="store_true",
        default=True,
        help="Generate target-specific runnable starter code under starter/ (default: true)",
    )
    parser.add_argument(
        "--no-starter",
        dest="with_starter",
        action="store_false",
        help="Skip target-specific starter code generation (Design IR only)",
    )
    parser.add_argument("--force", action="store_true", help="Overwrite files if directory is non-empty")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    target_dir = args.dir_opt or args.project_dir
    if not target_dir:
        parser.error("project directory is required (pass positional <project-dir> or --dir <path>)")

    try:
        summary = init_project(
            project_dir=Path(target_dir),
            title=args.title,
            profile_id=args.profile,
            genre=args.genre,
            dimension=args.dimension,
            distribution=args.distribution,
            modeling=args.modeling,
            audio=args.audio,
            video=args.video,
            world_source=args.world_source,
            multiview=args.multiview,
            fun_mode=args.fun_mode,
            commercial=not args.non_commercial,
            force=args.force,
            with_starter=args.with_starter,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    for warning in summary["warnings"]:
        print(f"WARNING: {warning}", file=sys.stderr)

    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        starter_note = " + starter/" if summary["hasStarter"] else " (IR only)"
        print(
            f"Initialized MAGA project '{summary['title']}' "
            f"({summary['profile']}, modeling={summary['modeling']}{starter_note}) "
            f"at {summary['projectDir']}"
        )
        for rel in summary["createdFiles"]:
            print(f"  + {rel}")
        print(f"\nRun linter:\n  {ROOT_DIR / 'bin' / 'maga'} lint --project {summary['projectDir']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
