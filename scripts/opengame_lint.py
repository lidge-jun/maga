#!/usr/bin/env python3
"""MAGA Deterministic Linter & Pre-Ship Quality Gate CLI.

Validates a MAGA project across deterministic gates, including:
  (A) Asset & License Firewall Gate (`assets/asset-manifest.json`)
  (B) Coordinate & World Geometry Gate (`world/world-spec.json`)
  (C) Quest Graph & Softlock Gate (`narrative/quest-graph.json`)
  (D) Edge-Case & Safety Guard Gate (`maga.json` + `qa/`)

The project config is `maga.json`. `opengame.json`, its name before MAGA 1.4.0, is still read when `maga.json` is absent.

Returns exit code 0 on PASS (no CRITICAL/ERROR findings) and 1 on FAIL.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import deque
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
PROFILES_DIR = ROOT_DIR / "profiles"

from opengame_verify import compute_file_sha256, compute_project_content_hash, find_play_loop_defect

ROBLOX_CRITICAL_GUARDS = {
    "server_authority",
    "datastore_session_lock",
    "process_receipt_idempotency",
}

UEFN_CRITICAL_GUARDS = {
    "server_authority",
    "uefn_memory_cap_100k",
}

# Left-bounded tokens: "tripo3d", "tripo-api" and "trellis2" match, while "tripod" and "hair_cards" do not.
# Unambiguous multi-word names ("luma-genie", "openai-shape") and "kaedim" (outside tutorial/doc refs) match anywhere;
# ambiguous short words ("csm", "genie", "shape") match standalone, with explicit generator/export suffixes ("csm-export",
# "genie-1.0"), or after provenance phrasing ("generated-by-csm"), while terms like "csm-shadow", "csm-map",
# "blender-shape-keys", "box-shape-mesh", "genie-lamp-photo" and "kaedim-tutorial-ref" never false-positive.
AI_MESH_GENERATOR_RE = re.compile(
    r"(?<![a-z0-9])(?:"
    r"tripo(?!ds?(?![a-z0-9]))|meshy|openmodeling|trellis|rodin|hyper-?3d|hunyuan"
    r"|stable-?fast-?3d|sf3d|spar-?3d|stable-?point-?aware-?3d|sparc-?3d|common-?sense-?machines|sloyd"
    r"|instant-?mesh|wonder-?3d|unique-?3d|dream-?fusion|magic-?3d|masterpiece-?(?:studio|x)|neural-?4d|3d-?ai-?studio"
    r"|luma-?(?:ai-|labs-)?genie|openai-?shape"
    r"|kaedim(?!-(?:tutorial|guide|docs?|ref(?:erence)?|article|blog|review|notes?)(?![a-z0-9]))"
    r"|(?:lgm|shap-e|point-e|spline-ai)(?![a-z0-9]))"
    r"|(?<!\S)(?:genie|shape|csm)(?:-(?:e|api|ai|3d|cube|mesh|pro|export|output|model|gen|v?\d[\w.]*))*(?!\S)"
    r"|(?<![a-z0-9])(?:genie|csm)(?:-(?:api|ai|3d|cube|mesh|pro|export|output|model|gen|v?\d[\w.]*))+(?![a-z0-9])"
    r"|(?<![a-z0-9])(?:generated-by|created-by|made-(?:with|by)|exported-from|output-from|via|from)-(?:csm|genie|shape)"
    r"(?![a-z0-9]|-(?:shadow|map|lamp|keys)(?![a-z0-9]))"
    r"|(?<![a-z0-9])(?:csm\.ai|kaedim3d(?:\.com)?)(?![a-z0-9])"
)
# Generic image/text-to-3D wording, for generators that are not listed above
AI_3D_MARKER_RE = re.compile(
    r"(?<![a-z0-9])(?:(?:gen)?ai-?3d|gen-?3d|(?:image|img|text|txt)-?(?:to|2)-?(?:3d|mesh))(?![a-z0-9])"
)
# Every AI mesh generator needs postprocessed=true to ship. Cloud APIs return raw meshes, so they need it in drafts too.
POSTPROCESS_REQUIRED_RE = AI_MESH_GENERATOR_RE
POSTPROCESS_ALWAYS_REQUIRED_RE = re.compile(r"(?<![a-z0-9])(?:tripo(?!ds?(?![a-z0-9]))|meshy)")
# Written by `maga init` for a planned mesh that has not been generated yet. It is never accepted by --ship.
POSTPROCESS_PENDING = "pending"
AI_PIPELINE_RE = re.compile(r"(?<![a-z0-9])(?:ai|genai|aigc)(?![a-z])|" + AI_3D_MARKER_RE.pattern)
UNLISTED_AI_GENERATOR_HINT = (
    "If a custom or unlisted AI 3D generator made a mesh, declare pipeline='ai-3d' (raw) or 'ai_3d_postprocessed', "
    "because MAGA cannot recognize it by name."
)
# English text for the profile license rules, whose own reasons are written in Korean
LICENSE_RULE_REASONS = {
    "hunyuan3d": "The Tencent Hunyuan Community License explicitly excludes use in South Korea (KR), the EU and the UK.",
    "triposg-flashvdm": "TripoSG code derived from FlashVDM may carry Tencent's region-restricted license, so it is blocked until audited or removed.",
    "cube3d": "Roblox Cube 3D weights use the CUBE3D Research-Only RAIL-MS License (academic/research use only) and cannot ship in commercial projects.",
}
NONCOMMERCIAL_LICENSE_RE = re.compile(
    r"(?<![a-z0-9])(?:by-nc|cc-nc|non-?commercial)(?![a-z0-9])|(?<![a-z0-9])(?:personal|academic)-use-only(?![a-z0-9])"
)
UNDECLARED_LICENSE_VALUES = {"", "unknown", "none", "n-a", "na", "null", "tbd", "todo", "?", "unspecified"}
LICENSE_FIREWALL_FIELDS = ("generator", "model", "source", "license")

RASTER_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
MESH_EXTS = {".glb", ".gltf", ".fbx", ".obj", ".usdz", ".rbxm"}
ASSET_FILE_EXTS = RASTER_IMAGE_EXTS | MESH_EXTS | {".ktx2", ".exr"}
BACKDROP_MAX_TEXTURE_PX = 2048

AUDIO_BLOCKED_COMMERCIAL = (
    ("meta-audiogen", ("audiogen", "musicgen", "audiocraft", "meta-audiogen", "meta-musicgen"), "The default Meta AudioGen/MusicGen weights are CC-BY-NC 4.0 (non-commercial only)."),
    ("suno-free", ("suno-free", "suno_free"), "Music made on Suno's free tier has no commercial game rights (use a paid Pro/Premier plan, ACE-Step (MIT), VARCO Sound or a current open-source model)."),
    ("udio", ("udio", "udio-free", "udio_free", "udio-pro"), "As of 2026, Udio has disabled downloads and allows personal non-commercial use only, so its output cannot ship in a commercial game."),
    ("varco-free", ("varco-free", "varco_free"), "The VARCO Sound free tier cannot ship in a commercial game (a paid Lite/Standard/Max plan is required)."),
    ("fish-s2-pro-weights", ("fish-s2-pro", "fish_s2_pro"), "Fish S2 Pro open weights are non-commercial unless you hold a separate commercial license (use the Fish S3 Pro API, Drama 3 (under $500k revenue), or Qwen3-TTS/CosyVoice 3 under Apache 2.0)."),
)
AUDIO_REVENUE_CAP_WARNING = (
    ("stable-audio", ("stable-audio-open", "stable_audio_open", "stable-audio-3", "stable_audio_3"), "Stability AI Community License: commercial use is allowed under $1M annual revenue (registration required). Above that, an enterprise license is required."),
    ("fish-drama-3", ("fish-drama-3", "fish_drama_3"), "Fish Drama 3 open weights: free under $500k annual revenue, and the 'Built with Fish Audio' credit is required."),
    ("elevenlabs-music", ("elevenlabs-music", "elevenlabs_music"), "ElevenLabs Music self-serve plans: capped at $500k game revenue / $1M studio revenue (Enterprise is required above that)."),
    ("strudel-agpl", ("strudel", "tidalcycles"), "Strudel/Tidal is AGPL-3.0 and cannot be embedded in a closed-source game runtime (use it only to pre-render WAV/OGG offline)."),
)
WEB_LIGHTWEIGHT_PROFILES = {"threejs-webgpu", "threejs-webgl", "phaser4", "defold", "cocos-creator"}
PORTAL_NO_INLINE_VIDEO_PROFILES = {"threejs-webgl", "phaser4", "defold", "cocos-creator"}
# Starters that `maga verify` can run in a browser, so --ship requires its report
BROWSER_VERIFIED_PROFILES = {"threejs-webgl", "threejs-webgpu", "phaser4"}
ALLOWED_VIDEO_FORMATS = {".mp4", ".webm", ".ogv"}


@dataclass
class Finding:
    gate: str
    code: str
    severity: str  # CRITICAL | ERROR | WARNING | INFO (INFO and WARNING never fail a run)
    file: str
    target: str
    message: str


# ---------------------------------------------------------------------------
# Field-type schemas. Gates read these files with plain .get()/float(), so wrong types are reported once as
# SCHEMA_INVALID here and removed, leaving the gates with well-typed data. Only listed fields are checked.
#   "num" finite number | "count" finite number >= 0 | "scalar" string/number/bool | "vec3" three numbers
#   "scale" vec3 or uniform number | "dict"/"list" container of anything | {..} object | [x] list of x
# ---------------------------------------------------------------------------
_ASSET_SCHEMA = {
    **{k: "scalar" for k in (
        "id", "generator", "model", "source", "license", "category", "role", "format", "pipeline",
        "outputPath", "visualTier",
    )},
    **{k: "count" for k in ("fileSizeMb", "triangles", "drawCalls", "texturePx", "bonesPerVertex")},
    "lodLevels": "list",
}
_ENTITY_SCHEMA = {
    "id": "scalar", "zoneId": "scalar", "assetId": "scalar", "position": "vec3", "radius": "count",
    "slopeDeg": "num", "scale": "scale",
}
CONFIG_FILE = "maga.json"
LEGACY_CONFIG_FILE = "opengame.json"
JSON_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "maga.json": {
        "profile": "scalar", "profilePath": "scalar", "worldSource": "scalar", "funMode": "scalar", "modeling": "scalar",
        "optimizationStage": {
            "chunkSizeMeters": "num", "expectedNpcCount": "count", "maxShaderMsPerFrame": "num",
            "maxUploadMbPerFrame": "num", "crowdPromoteRadiusM": "num", "crowdDemoteRadiusM": "num",
        },
    },
    "asset-manifest.json": {
        "modelingStrategy": "scalar",
        "defaults": {k: "scalar" for k in LICENSE_FIREWALL_FIELDS},
        "assets": [_ASSET_SCHEMA],
    },
    "world-spec.json": {
        "worldSource": "scalar", "verticalDatum": "scalar",
        "coordinates": {
            "handedness": "scalar", "upAxis": "scalar", "forwardAxis": "scalar", "unitName": "scalar", "unitMeters": "num",
        },
        "terrain": {"maxSlopeDeg": "num", "killPlaneY": "num"},
        "streaming": {"chunkSizeMeters": "num", "uploadBudgetMbPerFrame": "num", "shaderBudgetMsPerFrame": "num"},
        "bounds": {k: "num" for k in ("minX", "maxX", "minY", "maxY", "minZ", "maxZ", "marginMeters")},
        "zones": [{"id": "scalar"}],
        "spawns": [_ENTITY_SCHEMA],
        "props": [_ENTITY_SCHEMA],
        "landmarks": "list",
    },
    "quest-graph.json": {
        "mode": "scalar", "startQuestId": "scalar", "endingConditions": "list",
        "npcs": [{"id": "scalar", "failForwardQuestId": "scalar"}],
        "quests": [
            {
                "id": "scalar", "zoneId": "scalar", "npcId": "scalar",
                "nextQuests": ["scalar"], "failForwardQuests": ["scalar"], "preconditions": ["scalar"],
                "setsFlags": ["scalar"], "effects": {"setFlags": ["scalar"]},
                "requiresFlags": "list", "readsFlags": "list", "branchConditions": "list", "endingConditions": "list",
            }
        ],
    },
    "media-manifest.json": {
        "audio": [{"id": "scalar", "generator": "scalar", "license": "scalar", "format": "scalar", "fileSizeMb": "count"}],
        "videos": [{"id": "scalar", "format": "scalar", "kind": "scalar"}],
    },
    "fun-spec.json": {
        "funMode": "scalar", "coreInputs": "list", "stageLadder": "list",
        "escalationBeats": [{"atSec": "num"}],
        "shareArtifact": {"instantRetrySec": "num"},
    },
    "visual-spec.json": {
        **{k: "scalar" for k in ("status", "visualTier", "directionDoc", "coreVerb", "habitVersionRejected")},
        "valueTargets": "dict",
        "hazards": [{"id": "scalar", "channels": ["scalar"]}],
        "informationTable": [{"item": "scalar", "layer": "scalar"}],
        "uiHygiene": {"buttonCraft": "scalar"},
    },
    "patch-spec.json": {
        "patchType": "scalar", "openP0Count": "count", "openP1Count": "count", "addedDecorativeProps": "count",
        "handEditedGeneratedFiles": "list",
    },
    "soak-report.json": {
        "buildContentSha256": "scalar", "stuckEvents": "count", "doorwayBlockedCount": "count", "autoRescueTriggers": "count",
    },
    "visual-report.json": {"buildContentSha256": "scalar", "status": "scalar", "reason": "scalar"},
    "character-metrics.json": {"buildContentSha256": "scalar", "gait": "dict", "face": "dict"},
    "city-visual-report.json": {"buildContentSha256": "scalar"},
    "visual-signoff.json": {"status": "scalar", "humanVisualSignOff": "scalar"},
}

JSON_SCHEMAS[LEGACY_CONFIG_FILE] = JSON_SCHEMAS[CONFIG_FILE]

_INVALID = object()


def find_config_file(project_dir: Path) -> Path:
    """maga.json, or the older opengame.json when only that one exists."""
    legacy = project_dir / LEGACY_CONFIG_FILE
    current = project_dir / CONFIG_FILE
    return legacy if legacy.is_file() and not current.is_file() else current


def _sanitize(value: Any, schema: Any, where: str, report: Any) -> Any:
    """Return value with wrongly typed parts removed; report(where, expected, value) is called for each one."""
    if isinstance(schema, dict) or schema == "dict":
        if not isinstance(value, dict):
            report(where, "an object", value)
            return _INVALID
        if schema == "dict":
            return value
        out = dict(value)
        for key, sub in schema.items():
            if key not in out:
                continue
            if out[key] is None:  # explicit null means "not declared"
                del out[key]
                continue
            cleaned = _sanitize(out[key], sub, f"{where}.{key}" if where else key, report)
            if cleaned is _INVALID:
                del out[key]
            else:
                out[key] = cleaned
        return out
    if isinstance(schema, list) or schema == "list":
        if not isinstance(value, list):
            report(where, "a list", value)
            return _INVALID
        if schema == "list":
            return value
        items = [_sanitize(item, schema[0], f"{where}[{i}]", report) for i, item in enumerate(value)]
        return [item for item in items if item is not _INVALID]

    if schema == "scale" and _is_number(value):
        return [value, value, value]
    if schema in ("vec3", "scale"):
        ok = isinstance(value, list) and len(value) == 3 and all(_is_number(v) for v in value)
        expected = "a list of 3 finite numbers"
    elif schema == "num":
        ok, expected = _is_number(value), "a finite number"
    elif schema == "count":
        ok, expected = _is_number(value) and value >= 0, "a finite number >= 0"
    else:
        ok, expected = isinstance(value, (str, int, float)), "a string or number"
    if ok:
        return value
    report(where, expected, value)
    return _INVALID


def _apply_schema(path: Path, data: Dict[str, Any], findings: Optional[List[Finding]], gate: str) -> Dict[str, Any]:
    def report(where: str, expected: str, value: Any) -> None:
        if findings is not None:
            findings.append(
                Finding(
                    gate,
                    "SCHEMA_INVALID",
                    "ERROR",
                    path.name,
                    where,
                    f"Field '{where}' in {path.name} must be {expected}, got {type(value).__name__} {repr(value)[:80]}.",
                )
            )

    return _sanitize(data, JSON_SCHEMAS.get(path.name, {}), "", report)


def _load_json_quiet(path: Path) -> Optional[Dict[str, Any]]:
    """Secondary read of a file whose problems are already reported by its owning gate."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
    return _apply_schema(path, data, None, "") if isinstance(data, dict) else None


def load_json_file(path: Path, findings: List[Finding], gate: str) -> Optional[Dict[str, Any]]:
    if not path.exists():
        findings.append(
            Finding(
                gate=gate,
                code="FILE_MISSING",
                severity="ERROR",
                file=str(path.name),
                target="project",
                message=f"Required file is missing: {path}",
            )
        )
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Top-level JSON value must be an object")
        return _apply_schema(path, data, findings, gate)
    except Exception as exc:
        findings.append(
            Finding(
                gate=gate,
                code="JSON_INVALID",
                severity="ERROR",
                file=str(path.name),
                target="project",
                message=f"Failed to parse JSON in {path}: {exc}",
            )
        )
        return None


def resolve_profile(project_dir: Path, config: Dict[str, Any], override: Optional[str]) -> Dict[str, Any]:
    if override:
        override_path = Path(override)
        if override_path.exists():
            return json.loads(override_path.read_text(encoding="utf-8"))
        candidate = PROFILES_DIR / f"{override}.json"
        if candidate.exists():
            return json.loads(candidate.read_text(encoding="utf-8"))
        raise FileNotFoundError(f"Profile override not found: {override}")

    profile_id = config.get("profile")
    if profile_id:
        candidate = PROFILES_DIR / f"{profile_id}.json"
        if candidate.exists():
            return json.loads(candidate.read_text(encoding="utf-8"))

    profile_path = config.get("profilePath")
    if profile_path and Path(profile_path).exists():
        return json.loads(Path(profile_path).read_text(encoding="utf-8"))

    raise FileNotFoundError(
        f"Could not resolve target profile from {find_config_file(project_dir)} (profile={profile_id!r})"
    )


def _norm_token(value: Any) -> str:
    return str(value or "").strip().lower()


def _license_token(value: Any) -> str:
    """Normalize a license/provenance string so 'CC BY-NC 4.0' and 'cc_by_nc_4.0' compare equal."""
    return re.sub(r"[\s_/]+", "-", _norm_token(value))


def _matches_alias(value: str, aliases: List[str]) -> bool:
    """Match an alias at a token start, allowing version suffixes ('hunyuan3d' matches 'tencent/hunyuan3d-2mv').

    Long aliases are distinctive enough to match anywhere ('tencenthunyuan3d').
    """
    compact = _license_token(value)
    for alias in aliases:
        a = _license_token(alias)
        if a and (re.search(rf"(?<![a-z0-9]){re.escape(a)}", compact) or (len(a) > 7 and a in compact)):
            return True
    return False


def resolve_commercial(
    config: Dict[str, Any], manifest: Dict[str, Any], rel_file: str, gate: str, findings: List[Finding]
) -> bool:
    """maga.json decides whether the project is commercial; a manifest may never relax it."""
    project_flag = config.get("commercial", True)
    manifest_flag = manifest.get("commercial", project_flag)
    for flag, where in ((project_flag, "maga.json"), (manifest_flag, rel_file)):
        if not isinstance(flag, bool):
            findings.append(
                Finding(
                    gate, "SCHEMA_INVALID", "ERROR", where, "commercial",
                    f"'commercial' must be true or false, got {flag!r} (treated as commercial).",
                )
            )
    if isinstance(project_flag, bool) and isinstance(manifest_flag, bool) and project_flag != manifest_flag:
        findings.append(
            Finding(
                gate,
                "LICENSE_COMMERCIAL_MISMATCH",
                "ERROR",
                rel_file,
                "commercial",
                f"{rel_file} declares commercial={manifest_flag} but maga.json resolves to commercial={project_flag}. "
                "maga.json is authoritative; make both files agree.",
            )
        )
    return project_flag is not False or manifest_flag is not False


def _is_relative_to(path: Path, base: Path) -> bool:
    """Path.is_relative_to() for Python 3.8 (the method was added in 3.9)."""
    try:
        path.relative_to(base)
    except ValueError:
        return False
    return True


def _find_asset_file(project_dir: Path, output_path: str) -> Optional[Path]:
    """Resolve a declared outputPath inside the project (project root, starter/ or the web root starter/public/)."""
    root = project_dir.resolve()
    rel = output_path.strip().lstrip("/\\")
    for base in (root, root / "starter", root / "starter" / "public"):
        candidate = (base / rel).resolve()
        if candidate.is_file() and _is_relative_to(candidate, root) and candidate.stat().st_size > 0:
            return candidate
    return None


# ---------------------------------------------------------------------------
# Gate A: Asset Budget & License Firewall
# ---------------------------------------------------------------------------
def lint_gate_a_assets(
    project_dir: Path,
    config: Dict[str, Any],
    profile: Dict[str, Any],
    findings: List[Finding],
    ship: bool = False,
) -> None:
    gate = "A:Asset&License"
    rel_file = "assets/asset-manifest.json"
    manifest = load_json_file(project_dir / rel_file, findings, gate)
    if manifest is None:
        return

    assets = manifest.get("assets")
    if not isinstance(assets, list):
        findings.append(
            Finding(gate, "ASSET_LIST_INVALID", "ERROR", rel_file, "assets", "'assets' must be a list.")
        )
        return

    commercial = resolve_commercial(config, manifest, rel_file, gate, findings)
    defaults = manifest.get("defaults", {})
    modeling = _norm_token(config.get("modeling") or manifest.get("modelingStrategy"))
    if not assets and modeling != "procedural":
        findings.append(
            Finding(
                gate,
                "ASSET_LIST_EMPTY",
                "ERROR" if ship else "WARNING",
                rel_file,
                "assets",
                f"No assets are registered although modeling='{modeling or 'unspecified'}'. "
                "Register shipped assets, or set modeling='procedural' if everything is generated at runtime.",
            )
        )
    budget = profile["assetBudget"]
    lic_policy = profile["licensePolicy"]
    blocked_defs = lic_policy.get("blockedGenerators", [])
    restricted_defs = lic_policy.get("restrictedGenerators", [])
    allowed_formats = {f.lower() for f in budget.get("allowedFormats", [])}

    total_mb = 0.0
    seen_ids: Set[str] = set()

    for idx, asset in enumerate(assets):
        if not isinstance(asset, dict):
            findings.append(
                Finding(gate, "ASSET_ENTRY_INVALID", "ERROR", rel_file, f"assets[{idx}]", "Asset entry must be an object.")
            )
            continue

        aid = str(asset.get("id") or f"assets[{idx}]")
        if aid in seen_ids:
            findings.append(Finding(gate, "ASSET_DUPLICATE_ID", "ERROR", rel_file, aid, f"Duplicate asset id '{aid}'."))
        seen_ids.add(aid)

        # An asset that omits its generator/license inherits the manifest defaults, so defaults are checked too.
        provenance = {field: asset.get(field) for field in LICENSE_FIREWALL_FIELDS}
        if not provenance["generator"]:
            for field in ("generator", "model", "source"):
                provenance[field] = provenance[field] or defaults.get(field)
        provenance["license"] = provenance["license"] or defaults.get("license")
        origin = " ".join(_license_token(provenance[field]) for field in ("generator", "model", "source"))
        lic = _license_token(provenance["license"])
        category = _norm_token(asset.get("category") or "prop")
        pipeline = _norm_token(asset.get("pipeline"))
        output_path = str(asset.get("outputPath") or "").strip()
        output_ext = Path(output_path.split("?")[0].split("#")[0]).suffix.lower()
        tris = int(asset.get("triangles", 0))

        fmt = _norm_token(asset.get("format"))
        if fmt and not fmt.startswith("."):
            fmt = "." + fmt
        # Flat image assets: declared as an image, written as an image, and carrying no mesh triangles.
        is_sprite = (
            fmt in RASTER_IMAGE_EXTS
            and output_ext in RASTER_IMAGE_EXTS | {""}
            and (tris == 0 or pipeline == "i2i-sprite")
        )
        # Geometry built by game code at runtime has no file, format or LOD chain to check.
        is_runtime_procedural = pipeline == "procedural" and not output_path and fmt in ("", ".procedural")

        def firewall_hits(aliases: List[str]) -> List[str]:
            return [
                f"{field}='{provenance[field]}'"
                for field in LICENSE_FIREWALL_FIELDS
                if _matches_alias(str(provenance[field] or ""), aliases)
            ]

        # License firewall: hard blocked generators (e.g. Hunyuan3D KR/EU/UK exclusion)
        for rule in blocked_defs:
            hits = firewall_hits(rule.get("aliases", [rule.get("id", "")]))
            if hits:
                findings.append(
                    Finding(
                        gate=gate,
                        code="LICENSE_BLOCKED_GENERATOR",
                        severity="CRITICAL",
                        file=rel_file,
                        target=aid,
                        message=f"Blocked generator/license {', '.join(hits)} ({rule['id']}): {LICENSE_RULE_REASONS.get(rule['id'], rule['reason'])}",
                    )
                )

        # License firewall: restricted generators (e.g. Cube 3D RAIL-MS research-only)
        for rule in restricted_defs:
            hits = firewall_hits(rule.get("aliases", [rule.get("id", "")]))
            if not hits and ("rail-ms" in lic or "research-only" in lic):
                hits = [f"license='{provenance['license']}'"]
            if hits:
                if commercial and rule.get("blockCommercial", True):
                    findings.append(
                        Finding(
                            gate=gate,
                            code="LICENSE_RESTRICTED_COMMERCIAL",
                            severity="CRITICAL",
                            file=rel_file,
                            target=aid,
                            message=f"Restricted research-only generator/license {', '.join(hits)} in commercial project: {LICENSE_RULE_REASONS.get(rule['id'], rule['reason'])}",
                        )
                    )
                else:
                    findings.append(
                        Finding(
                            gate=gate,
                            code="LICENSE_RESTRICTED_RESEARCH",
                            severity="WARNING",
                            file=rel_file,
                            target=aid,
                            message=f"Research-only generator/license {', '.join(hits)} used in non-commercial mode: {LICENSE_RULE_REASONS.get(rule['id'], rule['reason'])}",
                        )
                    )

        # License firewall: non-commercial licenses and undeclared AI mesh licenses
        nc_fields = [f for f in ("license", "source") if NONCOMMERCIAL_LICENSE_RE.search(_license_token(provenance[f]))]
        if commercial and nc_fields:
            findings.append(
                Finding(
                    gate,
                    "LICENSE_NONCOMMERCIAL_BLOCKED",
                    "CRITICAL",
                    rel_file,
                    aid,
                    f"Non-commercial license ({', '.join(f'{f}={provenance[f]!r}' for f in nc_fields)}) cannot ship in a commercial project.",
                )
            )
        is_ai_pipeline = bool(AI_PIPELINE_RE.search(_license_token(pipeline)))
        is_procedural = pipeline.startswith("procedural") and not AI_3D_MARKER_RE.search(_license_token(pipeline))
        is_ai_origin = (
            is_ai_pipeline
            or bool(AI_MESH_GENERATOR_RE.search(origin))
            or (not is_procedural and bool(AI_3D_MARKER_RE.search(origin)))
        )
        is_ai_mesh = is_ai_origin and not is_sprite
        if commercial and is_ai_mesh and lic in UNDECLARED_LICENSE_VALUES:
            findings.append(
                Finding(
                    gate,
                    "LICENSE_MISSING",
                    "ERROR",
                    rel_file,
                    aid,
                    "AI-generated 3D asset in a commercial project must declare an explicit 'license'.",
                )
            )

        # Format check
        asset_formats = allowed_formats | RASTER_IMAGE_EXTS if is_sprite else allowed_formats
        if not is_runtime_procedural and (not fmt or (allowed_formats and fmt not in asset_formats)):
            findings.append(
                Finding(
                    gate,
                    "ASSET_FORMAT_DISALLOWED",
                    "ERROR",
                    rel_file,
                    aid,
                    f"Format '{fmt or '<missing>'}' is not allowed for profile '{profile['id']}' (allowed: {sorted(allowed_formats)}).",
                )
            )

        # File size budget
        size_mb = float(asset.get("fileSizeMb", 0.0))
        total_mb += size_mb
        if size_mb <= 0 and not is_runtime_procedural:
            findings.append(
                Finding(gate, "ASSET_SIZE_INVALID", "WARNING", rel_file, aid, "fileSizeMb should be > 0.")
            )
        elif size_mb > float(budget["maxAssetMb"]):
            findings.append(
                Finding(
                    gate,
                    "ASSET_SIZE_EXCEEDED",
                    "ERROR",
                    rel_file,
                    aid,
                    f"fileSizeMb={size_mb} exceeds profile limit {budget['maxAssetMb']}MB.",
                )
            )

        # Polygon budget
        is_char = category in ("character", "hero", "npc", "avatar")
        max_tris = int(budget["maxCharacterTris"] if is_char else budget["maxPropTris"])
        if profile["id"] == "roblox" and tris > 20000:
            findings.append(
                Finding(
                    gate,
                    "ROBLOX_MESHPART_HARD_CAP",
                    "CRITICAL",
                    rel_file,
                    aid,
                    f"triangles={tris} exceeds Roblox single MeshPart hard limit of 20,000 tris.",
                )
            )
        if tris > max_tris:
            findings.append(
                Finding(
                    gate,
                    "ASSET_CHARACTER_TRIS_EXCEEDED" if is_char else "ASSET_PROP_TRIS_EXCEEDED",
                    "ERROR",
                    rel_file,
                    aid,
                    f"triangles={tris} exceeds profile {category} limit {max_tris}.",
                )
            )

        # Draw calls per asset
        draw_calls = int(asset.get("drawCalls", 1))
        if draw_calls > int(budget["maxDrawCallsPerAsset"]):
            findings.append(
                Finding(
                    gate,
                    "ASSET_DRAW_CALLS_EXCEEDED",
                    "ERROR",
                    rel_file,
                    aid,
                    f"drawCalls={draw_calls} exceeds profile limit {budget['maxDrawCallsPerAsset']} per asset.",
                )
            )

        # Texture resolution
        tex_px = int(asset.get("texturePx", 0))
        max_tex_px = int(budget["maxTexturePx"])
        is_backdrop = (
            _norm_token(asset.get("role")) == "backdrop"
            or category in ("backdrop", "background")
            or aid.lower().startswith("bg-")
        )
        if is_sprite and is_backdrop:  # full-scene layer: one large image instead of many props
            max_tex_px = max(max_tex_px, BACKDROP_MAX_TEXTURE_PX)
        if tex_px > max_tex_px:
            findings.append(
                Finding(
                    gate,
                    "ASSET_TEXTURE_EXCEEDED",
                    "ERROR",
                    rel_file,
                    aid,
                    f"texturePx={tex_px} exceeds limit {max_tex_px}px for this asset on profile '{profile['id']}'.",
                )
            )

        # Skinning bones per vertex
        bones_pv = int(asset.get("bonesPerVertex", 0))
        max_bones_pv = int(budget.get("maxSkinningBonesPerVertex", 4))
        if bones_pv > max_bones_pv:
            findings.append(
                Finding(
                    gate,
                    "ASSET_BONES_PER_VERTEX_EXCEEDED",
                    "ERROR",
                    rel_file,
                    aid,
                    f"bonesPerVertex={bones_pv} exceeds profile limit {max_bones_pv} (causes weight drop / pinching).",
                )
            )

        # LOD requirement
        if budget.get("requireLod", False) and not is_sprite and not is_runtime_procedural:
            has_lod = bool(asset.get("hasLod", False))
            lod_levels = asset.get("lodLevels")
            if not has_lod or (isinstance(lod_levels, list) and len(lod_levels) < 2):
                findings.append(
                    Finding(
                        gate,
                        "ASSET_LOD_MISSING",
                        "ERROR",
                        rel_file,
                        aid,
                        "Profile requires LOD (hasLod=true and at least 2 lodLevels).",
                    )
                )

        # AI 3D post-processing & fallback checks
        postprocessed = asset.get("postprocessed")
        # openmodeling also builds plain procedural geometry, which has no raw AI mesh to clean up
        is_ai_geometry = (
            is_ai_mesh
            and (bool(POSTPROCESS_REQUIRED_RE.search(origin)) or fmt in MESH_EXTS or output_ext in MESH_EXTS or tris > 0)
            and not (is_procedural and set(AI_MESH_GENERATOR_RE.findall(origin)) <= {"openmodeling"})
        )
        needs_postprocess_proof = bool(POSTPROCESS_ALWAYS_REQUIRED_RE.search(origin)) or (ship and is_ai_geometry)
        is_planned = (
            not ship
            and _norm_token(postprocessed) == POSTPROCESS_PENDING
            and (not output_path or _find_asset_file(project_dir, output_path) is None)
        )
        if is_planned and is_ai_mesh:
            findings.append(
                Finding(
                    gate,
                    "AI_MESH_POSTPROCESS_PENDING",
                    "WARNING",
                    rel_file,
                    aid,
                    "AI mesh is planned but not generated yet. Generate it, run the post-processing pipeline, and only then "
                    "set postprocessed=true. --ship rejects it until that is done. " + UNLISTED_AI_GENERATOR_HINT,
                )
            )
        elif (needs_postprocess_proof and postprocessed is not True) or (
            is_ai_mesh and (postprocessed is False or _norm_token(postprocessed) == POSTPROCESS_PENDING)
        ):
            findings.append(
                Finding(
                    gate=gate,
                    code="RAW_AI_MESH_UNPROCESSED",
                    severity="CRITICAL",
                    file=rel_file,
                    target=aid,
                    message=(
                        f"Raw AI 3D mesh from '{provenance['generator']}' has postprocessed="
                        f"{json.dumps(postprocessed) if 'postprocessed' in asset else '<missing>'} (must be true). "
                        "Run Blender/glTF-Transform post-processing (weld -> decimate/LOD -> xatlas UV -> KTX2 -> Meshopt) "
                        "before shipping (see adapters/tripo-meshy.md). " + UNLISTED_AI_GENERATOR_HINT
                    ),
                )
            )
        if is_ai_origin and not asset.get("fallbackProcedural"):
            findings.append(
                Finding(
                    gate,
                    "ASSET_AI_FALLBACK_MISSING",
                    "WARNING",
                    rel_file,
                    aid,
                    "AI-generated asset has no fallbackProcedural proxy defined (koreauni-gta fallback-first rule).",
                )
            )

        # Declared files must exist before ship (runtime-procedural assets simply omit outputPath)
        is_remote = bool(re.match(r"(?:[a-z][a-z0-9+.-]*://|data:)", output_path, re.IGNORECASE))
        expects_file = bool(output_path) and (pipeline != "procedural" or output_ext in ASSET_FILE_EXTS)
        missing_reason = ""
        if expects_file and not is_remote and _find_asset_file(project_dir, output_path) is None:
            missing_reason = f"Declared outputPath '{output_path}' does not exist inside the project (or is empty)."
        elif not output_path and pipeline != "procedural":
            missing_reason = f"Asset with pipeline='{pipeline or 'unspecified'}' declares no outputPath, so its file cannot be verified."
        if missing_reason:
            findings.append(
                Finding(gate, "ASSET_FILE_MISSING", "ERROR" if ship else "WARNING", rel_file, aid, missing_reason)
            )

    max_init_mb = float(budget.get("maxInitialDownloadMb", 999999))
    if total_mb > max_init_mb:
        findings.append(
            Finding(
                gate,
                "ASSET_TOTAL_DOWNLOAD_WARNING",
                "WARNING",
                rel_file,
                "assets",
                f"Total asset size {total_mb:.2f}MB exceeds initial download target {max_init_mb}MB (ensure chunk streaming).",
            )
        )


# ---------------------------------------------------------------------------
# Gate B: Coordinate & World Geometry
# ---------------------------------------------------------------------------
def lint_gate_b_world(
    project_dir: Path,
    profile: Dict[str, Any],
    findings: List[Finding],
    known_asset_ids: Optional[Set[str]] = None,
) -> Set[str]:
    gate = "B:World&Geometry"
    rel_file = "world/world-spec.json"
    world = load_json_file(project_dir / rel_file, findings, gate)
    if world is None:
        return set()

    expected_coords = profile["coordinates"]
    actual_coords = world.get("coordinates", {})
    perf = profile["performanceBudget"]

    # Coordinate system parity
    for field in ("handedness", "upAxis", "forwardAxis"):
        if actual_coords.get(field) != expected_coords.get(field):
            findings.append(
                Finding(
                    gate,
                    "WORLD_COORDINATE_MISMATCH",
                    "ERROR",
                    rel_file,
                    f"coordinates.{field}",
                    f"Expected {field}='{expected_coords.get(field)}' for profile '{profile['id']}', got '{actual_coords.get(field)}'.",
                )
            )

    actual_unit_name = actual_coords.get("unitName")
    expected_unit_name = expected_coords.get("unitName")
    actual_unit_m = actual_coords.get("unitMeters")
    expected_unit_m = float(expected_coords["unitMeters"])
    if actual_unit_name != expected_unit_name or actual_unit_m is None or abs(float(actual_unit_m) - expected_unit_m) > 1e-6:
        findings.append(
            Finding(
                gate,
                "WORLD_UNIT_MISMATCH",
                "ERROR",
                rel_file,
                "coordinates.unitMeters",
                f"Expected unit '{expected_unit_name}' ({expected_unit_m}m/unit) for profile '{profile['id']}', got '{actual_unit_name}' ({actual_unit_m}m/unit).",
            )
        )

    # Terrain slope & kill plane
    terrain = world.get("terrain", {})
    max_slope = float(terrain.get("maxSlopeDeg", 0.0))
    profile_max_slope = float(perf["maxWorldSlopeDeg"])
    if max_slope > profile_max_slope:
        findings.append(
            Finding(
                gate,
                "WORLD_TERRAIN_SLOPE_EXCEEDED",
                "ERROR",
                rel_file,
                "terrain.maxSlopeDeg",
                f"terrain.maxSlopeDeg={max_slope} exceeds profile limit {profile_max_slope}.",
            )
        )

    # Streaming budgets
    streaming = world.get("streaming", {})
    chunk_size = float(streaming.get("chunkSizeMeters", 0.0))
    if chunk_size <= 0 or chunk_size > float(perf["maxChunkMeters"]):
        findings.append(
            Finding(
                gate,
                "WORLD_CHUNK_SIZE_EXCEEDED",
                "ERROR",
                rel_file,
                "streaming.chunkSizeMeters",
                f"chunkSizeMeters={chunk_size} must be in (0, {perf['maxChunkMeters']}].",
            )
        )
    if float(streaming.get("uploadBudgetMbPerFrame", 0.0)) > float(perf["maxUploadMbPerFrame"]):
        findings.append(
            Finding(
                gate,
                "WORLD_UPLOAD_BUDGET_EXCEEDED",
                "ERROR",
                rel_file,
                "streaming.uploadBudgetMbPerFrame",
                f"uploadBudgetMbPerFrame={streaming.get('uploadBudgetMbPerFrame')} exceeds profile limit {perf['maxUploadMbPerFrame']}MB.",
            )
        )
    if float(streaming.get("shaderBudgetMsPerFrame", 0.0)) > float(perf["maxShaderMsPerFrame"]):
        findings.append(
            Finding(
                gate,
                "WORLD_SHADER_BUDGET_EXCEEDED",
                "ERROR",
                rel_file,
                "streaming.shaderBudgetMsPerFrame",
                f"shaderBudgetMsPerFrame={streaming.get('shaderBudgetMsPerFrame')} exceeds profile limit {perf['maxShaderMsPerFrame']}ms.",
            )
        )

    # Bounds
    bounds = world.get("bounds", {})
    min_x = float(bounds.get("minX", 0.0))
    max_x = float(bounds.get("maxX", 0.0))
    min_y = float(bounds.get("minY", 0.0))
    max_y = float(bounds.get("maxY", 0.0))
    min_z = float(bounds.get("minZ", 0.0))
    max_z = float(bounds.get("maxZ", 0.0))
    margin = float(bounds.get("marginMeters", 0.0))

    if not (min_x < max_x and min_y < max_y and min_z < max_z):
        findings.append(
            Finding(gate, "WORLD_BOUNDS_INVALID", "ERROR", rel_file, "bounds", "World bounds require min < max on all axes.")
        )

    zones = world.get("zones", [])
    zone_ids: Set[str] = {str(z["id"]) for z in zones if isinstance(z, dict) and z.get("id")}

    # Collect spatial entities for bounds, slope, scale, and overlap verification
    # Each entry: (id, kind, [x, y, z], radius)
    entities: List[Tuple[str, str, List[float], float]] = []

    kill_y = terrain.get("killPlaneY")
    min_spawn_y: Optional[float] = None

    for spawn in world.get("spawns", []):
        sid = str(spawn.get("id", "<spawn>"))
        pos = [float(v) for v in spawn.get("position", [0.0, 0.0, 0.0])]
        radius = float(spawn.get("radius", 0.5))
        slope = float(spawn.get("slopeDeg", 0.0))
        z_ref = spawn.get("zoneId")

        if min_spawn_y is None or pos[1] < min_spawn_y:
            min_spawn_y = pos[1]

        if z_ref and zone_ids and z_ref not in zone_ids:
            findings.append(
                Finding(gate, "WORLD_SPAWN_UNKNOWN_ZONE", "ERROR", rel_file, sid, f"Spawn references unknown zoneId '{z_ref}'.")
            )

        if (
            pos[0] < min_x + margin
            or pos[0] > max_x - margin
            or pos[2] < min_z + margin
            or pos[2] > max_z - margin
            or pos[1] < min_y
            or pos[1] > max_y
        ):
            findings.append(
                Finding(
                    gate,
                    "WORLD_SPAWN_OUT_OF_BOUNDS",
                    "ERROR",
                    rel_file,
                    sid,
                    f"Spawn position {pos} violates safe world bounds (X:[{min_x+margin},{max_x-margin}], Y:[{min_y},{max_y}], Z:[{min_z+margin},{max_z-margin}]).",
                )
            )
        if slope > max_slope:
            findings.append(
                Finding(
                    gate,
                    "WORLD_ENTITY_SLOPE_EXCEEDED",
                    "ERROR",
                    rel_file,
                    sid,
                    f"Spawn slopeDeg={slope} exceeds terrain.maxSlopeDeg={max_slope}.",
                )
            )
        entities.append((sid, "spawn", pos, radius))

    if kill_y is None or (min_spawn_y is not None and float(kill_y) >= min_spawn_y):
        findings.append(
            Finding(
                gate,
                "WORLD_KILL_PLANE_INVALID",
                "ERROR",
                rel_file,
                "terrain.killPlaneY",
                f"killPlaneY={kill_y} must be strictly below minimum spawn height ({min_spawn_y}).",
            )
        )

    for prop in world.get("props", []):
        pid = str(prop.get("id", "<prop>"))
        pos = [float(v) for v in prop.get("position", [0.0, 0.0, 0.0])]
        radius = float(prop.get("radius", 0.5))
        slope = float(prop.get("slopeDeg", 0.0))
        scale = prop.get("scale", [1.0, 1.0, 1.0])

        if isinstance(scale, list) and len(scale) == 3:
            sx, sy, sz = (float(scale[0]), float(scale[1]), float(scale[2]))
            if sx <= 0 or sy <= 0 or sz <= 0 or (sx * sy * sz) < 0:
                findings.append(
                    Finding(
                        gate,
                        "WORLD_NEGATIVE_SCALE",
                        "ERROR",
                        rel_file,
                        pid,
                        f"Prop scale {scale} contains non-positive value (negative scale flips winding/normals/bones).",
                    )
                )

        if pos[0] < min_x or pos[0] > max_x or pos[2] < min_z or pos[2] > max_z or pos[1] < min_y or pos[1] > max_y:
            findings.append(
                Finding(
                    gate,
                    "WORLD_PROP_OUT_OF_BOUNDS",
                    "ERROR",
                    rel_file,
                    pid,
                    f"Prop position {pos} is outside world bounds.",
                )
            )
        if slope > max_slope:
            findings.append(
                Finding(
                    gate,
                    "WORLD_ENTITY_SLOPE_EXCEEDED",
                    "ERROR",
                    rel_file,
                    pid,
                    f"Prop slopeDeg={slope} exceeds terrain.maxSlopeDeg={max_slope}.",
                )
            )
        prop_asset_id = str(prop.get("assetId") or "").strip()
        if prop_asset_id and known_asset_ids and prop_asset_id not in known_asset_ids:
            findings.append(
                Finding(
                    gate,
                    "WORLD_PROP_ASSET_UNKNOWN",
                    "ERROR",
                    rel_file,
                    pid,
                    f"Prop '{pid}' references assetId='{prop_asset_id}', which is not registered in assets/asset-manifest.json.",
                )
            )
        entities.append((pid, "prop", pos, radius))

    # Pairwise overlap detection (XZ footprint when vertically close)
    unit_meters = float(expected_coords["unitMeters"])
    vertical_tol = 2.0 / unit_meters if unit_meters > 0 else 2.0
    for i in range(len(entities)):
        id_a, kind_a, pos_a, rad_a = entities[i]
        for j in range(i + 1, len(entities)):
            id_b, kind_b, pos_b, rad_b = entities[j]
            dy = abs(pos_a[1] - pos_b[1])
            if dy > vertical_tol:
                continue
            dist_xz = math.hypot(pos_a[0] - pos_b[0], pos_a[2] - pos_b[2])
            if dist_xz < (rad_a + rad_b):
                findings.append(
                    Finding(
                        gate,
                        "WORLD_ENTITY_OVERLAP",
                        "ERROR",
                        rel_file,
                        f"{id_a}<->{id_b}",
                        f"Overlap between {kind_a} '{id_a}' and {kind_b} '{id_b}': XZ dist={dist_xz:.2f} < combined radius {(rad_a + rad_b):.2f}.",
                    )
                )

    return zone_ids


# ---------------------------------------------------------------------------
# Gate C: Quest Graph & Softlock Proof
# ---------------------------------------------------------------------------
def lint_gate_c_quests(
    project_dir: Path,
    zone_ids: Set[str],
    findings: List[Finding],
    ship: bool = False,
) -> None:
    gate = "C:Quest&Softlock"
    rel_file = "narrative/quest-graph.json"
    qdata = load_json_file(project_dir / rel_file, findings, gate)
    if qdata is None:
        return

    # Non-narrative viral-mechanic projects explicitly opt out of RPG Quest DAG checks
    if _norm_token(qdata.get("mode")) == "mechanics-only":
        return

    quests = qdata.get("quests")
    if not isinstance(quests, list) or not quests:
        findings.append(
            Finding(gate, "QUEST_LIST_EMPTY", "ERROR", rel_file, "quests", "'quests' must be a non-empty list.")
        )
        return

    quest_map: Dict[str, Dict[str, Any]] = {}
    for q in quests:
        qid = str(q.get("id", ""))
        if not qid:
            findings.append(Finding(gate, "QUEST_ID_MISSING", "ERROR", rel_file, "quests", "Quest missing 'id'."))
            continue
        if qid in quest_map:
            findings.append(Finding(gate, "QUEST_DUPLICATE_ID", "ERROR", rel_file, qid, f"Duplicate quest id '{qid}'."))
        quest_map[qid] = q

    npc_map: Dict[str, Dict[str, Any]] = {}
    for npc in qdata.get("npcs", []):
        if isinstance(npc, dict) and npc.get("id"):
            npc_map[str(npc["id"])] = npc

    start_id = str(qdata.get("startQuestId", ""))
    if start_id not in quest_map:
        findings.append(
            Finding(gate, "QUEST_START_MISSING", "ERROR", rel_file, "startQuestId", f"startQuestId '{start_id}' not found in quests.")
        )
        return

    # Build adjacency & reverse adjacency + validate references, zones, NPC safety
    adj: Dict[str, List[str]] = {qid: [] for qid in quest_map}
    rev_adj: Dict[str, List[str]] = {qid: [] for qid in quest_map}
    pre_adj: Dict[str, List[str]] = {qid: [] for qid in quest_map}
    terminal_ids: Set[str] = set()

    for qid, q in quest_map.items():
        if q.get("isTerminal"):
            terminal_ids.add(qid)

        if q.get("stateBasedTracking") is False:
            findings.append(
                Finding(
                    gate,
                    "QUEST_SEQUENCE_BREAK_RISK",
                    "WARNING",
                    rel_file,
                    qid,
                    "stateBasedTracking=false exposes quest to sequence-breaking bugs.",
                )
            )

        zone_ref = q.get("zoneId")
        if zone_ids and zone_ref and zone_ref not in zone_ids:
            findings.append(
                Finding(
                    gate,
                    "QUEST_UNKNOWN_ZONE",
                    "ERROR",
                    rel_file,
                    qid,
                    f"Quest zoneId '{zone_ref}' does not exist in world/world-spec.json zones.",
                )
            )

        out_edges: List[str] = []
        for field in ("nextQuests", "failForwardQuests"):
            for target_id in q.get(field, []) or []:
                if target_id not in quest_map:
                    findings.append(
                        Finding(
                            gate,
                            "QUEST_DANGLING_REF",
                            "ERROR",
                            rel_file,
                            qid,
                            f"{field} references non-existent quest '{target_id}'.",
                        )
                    )
                else:
                    out_edges.append(target_id)
                    rev_adj[target_id].append(qid)
        adj[qid] = out_edges

        for pre_id in q.get("preconditions", []) or []:
            if pre_id not in quest_map:
                findings.append(
                    Finding(
                        gate,
                        "QUEST_DANGLING_REF",
                        "ERROR",
                        rel_file,
                        qid,
                        f"preconditions references non-existent quest '{pre_id}'.",
                    )
                )
            else:
                pre_adj[pre_id].append(qid)

        # Dead-end softlock check
        if not q.get("isTerminal") and len(out_edges) == 0:
            findings.append(
                Finding(
                    gate,
                    "QUEST_SOFTLOCK_DEAD_END",
                    "ERROR",
                    rel_file,
                    qid,
                    f"Non-terminal quest '{qid}' has no nextQuests or failForwardQuests (dead-end softlock).",
                )
            )

        # Essential NPC protection / fallback check
        npc_id = q.get("npcId")
        if npc_id:
            npc = npc_map.get(str(npc_id))
            if npc is None:
                findings.append(
                    Finding(
                        gate,
                        "QUEST_UNKNOWN_NPC",
                        "ERROR",
                        rel_file,
                        qid,
                        f"Quest references unknown npcId '{npc_id}'.",
                    )
                )
            else:
                is_essential = bool(npc.get("essential", False))
                has_proxy = bool(npc.get("fallbackProxy"))
                npc_ff = npc.get("failForwardQuestId")
                has_npc_ff = bool(npc_ff and npc_ff in quest_map)
                has_q_ff = bool(q.get("failForwardQuests"))
                if not (is_essential or has_proxy or has_npc_ff or has_q_ff):
                    findings.append(
                        Finding(
                            gate,
                            "QUEST_UNPROTECTED_NPC_SOFTLOCK",
                            "ERROR",
                            rel_file,
                            qid,
                            f"Quest '{qid}' depends on non-essential NPC '{npc_id}' with no fallbackProxy or failForward path.",
                        )
                    )

    # BFS reachability from startQuestId
    visited: Set[str] = set()
    queue: deque[str] = deque([start_id])
    visited.add(start_id)
    while queue:
        cur = queue.popleft()
        for nxt in adj[cur]:
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)

    for qid in quest_map:
        if qid not in visited:
            findings.append(
                Finding(
                    gate,
                    "QUEST_UNREACHABLE",
                    "ERROR",
                    rel_file,
                    qid,
                    f"Quest '{qid}' is unreachable from startQuestId '{start_id}'.",
                )
            )

    # Reverse BFS from terminal quests to prove every reachable quest can exit cleanly
    can_reach_terminal: Set[str] = set(terminal_ids)
    rqueue: deque[str] = deque(terminal_ids)
    while rqueue:
        cur = rqueue.popleft()
        for prev in rev_adj[cur]:
            if prev not in can_reach_terminal:
                can_reach_terminal.add(prev)
                rqueue.append(prev)

    if not (visited & terminal_ids):
        findings.append(
            Finding(
                gate,
                "QUEST_NO_REACHABLE_TERMINAL",
                "ERROR",
                rel_file,
                start_id,
                "No terminal (completion) quest is reachable from startQuestId.",
            )
        )
    else:
        for qid in visited:
            if qid not in can_reach_terminal:
                findings.append(
                    Finding(
                        gate,
                        "QUEST_SOFTLOCK_NO_EXIT_PATH",
                        "ERROR",
                        rel_file,
                        qid,
                        f"Reachable quest '{qid}' has no path to any terminal quest (trap/softlock).",
                    )
                )

    # 3-color DFS cycle detection on progression graph and precondition graph
    def detect_cycles(graph: Dict[str, List[str]], label: str) -> None:
        color: Dict[str, int] = {n: 0 for n in graph}  # 0=white, 1=gray, 2=black
        reported: Set[str] = set()

        def dfs(node: str, stack: List[str]) -> None:
            color[node] = 1
            stack.append(node)
            for nxt in graph[node]:
                if color[nxt] == 1:
                    cycle_start = stack.index(nxt)
                    cycle_path = " -> ".join(stack[cycle_start:] + [nxt])
                    if cycle_path not in reported:
                        reported.add(cycle_path)
                        findings.append(
                            Finding(
                                gate,
                                "QUEST_CYCLE_DETECTED",
                                "ERROR",
                                rel_file,
                                node,
                                f"Circular dependency detected in {label}: {cycle_path}",
                            )
                        )
                elif color[nxt] == 0:
                    dfs(nxt, stack)
            stack.pop()
            color[node] = 2

        for n in graph:
            if color[n] == 0:
                dfs(n, [])

    detect_cycles(adj, "progression graph (nextQuests/failForwardQuests)")
    detect_cycles(pre_adj, "preconditions graph")

    # Consequence ledger check: flags declared in setsFlags/effects.setFlags must be read somewhere else
    set_flags_by_quest: Dict[str, Set[str]] = {}
    read_flags_global: Set[str] = set()

    for cond in qdata.get("endingConditions", []) or []:
        if isinstance(cond, str) and cond.strip():
            read_flags_global.add(cond.strip())
        elif isinstance(cond, dict) and cond.get("flag"):
            read_flags_global.add(str(cond["flag"]).strip())

    for qid, q in quest_map.items():
        q_sets: Set[str] = set()
        for f in q.get("setsFlags", []) or []:
            if str(f).strip():
                q_sets.add(str(f).strip())
        eff = q.get("effects") if isinstance(q.get("effects"), dict) else {}
        for f in eff.get("setFlags", []) or []:
            if str(f).strip():
                q_sets.add(str(f).strip())
        if q_sets:
            set_flags_by_quest[qid] = q_sets

        for field_name in ("requiresFlags", "readsFlags", "branchConditions", "endingConditions"):
            for item in q.get(field_name, []) or []:
                if isinstance(item, str) and item.strip():
                    read_flags_global.add(item.strip())
                elif isinstance(item, dict) and item.get("flag"):
                    read_flags_global.add(str(item["flag"]).strip())

    for qid, flags in set_flags_by_quest.items():
        for flag in sorted(flags):
            if flag not in read_flags_global:
                findings.append(
                    Finding(
                        gate,
                        "QUEST_FLAG_UNREAD",
                        "ERROR" if ship else "WARNING",
                        rel_file,
                        f"{qid}::{flag}",
                        f"Quest '{qid}' sets flag '{flag}', but no quest/branch/ending ever reads it (dead consequence flag).",
                    )
                )


# ---------------------------------------------------------------------------
# Gate D: Edge-Case & Target Safety Guards
# ---------------------------------------------------------------------------
def lint_gate_d_guards(
    project_dir: Path,
    config: Dict[str, Any],
    profile: Dict[str, Any],
    findings: List[Finding],
) -> None:
    gate = "D:SafetyGuards"
    rel_file = "maga.json"
    guards = config.get("safetyGuards")
    if not isinstance(guards, dict):
        findings.append(
            Finding(gate, "SAFETY_GUARDS_MISSING", "ERROR", rel_file, "safetyGuards", "'safetyGuards' object is missing.")
        )
        guards = {}

    for req in profile.get("requiredSafetyGuards", []):
        if guards.get(req) is not True:
            is_critical = (profile["id"] == "roblox" and req in ROBLOX_CRITICAL_GUARDS) or (
                profile["id"] == "uefn" and req in UEFN_CRITICAL_GUARDS
            )
            severity = "CRITICAL" if is_critical else "ERROR"
            findings.append(
                Finding(
                    gate,
                    "SAFETY_GUARD_MISSING",
                    severity,
                    rel_file,
                    req,
                    f"Required safety guard '{req}' for profile '{profile['id']}' is not enabled (expected true).",
                )
            )

    checklist = project_dir / "qa" / "edge-case-checklist.md"
    if not checklist.exists():
        findings.append(
            Finding(
                gate,
                "QA_CHECKLIST_MISSING",
                "WARNING",
                "qa/edge-case-checklist.md",
                "qa",
                "qa/edge-case-checklist.md is missing.",
            )
        )


# ---------------------------------------------------------------------------
# Optional Starter Integrity Check (runs when starter/ exists)
# ---------------------------------------------------------------------------
STARTER_REQUIRED_FILES: Dict[str, List[str]] = {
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

STARTER_MARKER_CHECKS: Dict[str, List[Tuple[str, List[str]]]] = {
    "threejs-webgpu": [
        ("starter/src/main.ts", ["FIXED_DT", "MAX_FRAME_DT", "__GAME_DIAGNOSTICS__", "KILL_PLANE_Y", "AudioContext"]),
        ("starter/src/runtime/shaderBudget.ts", ["FIRST_DRAWS_MS", "NEW_AT_ONCE", "AT_ONCE", "ShaderBudgetQueue"]),
        ("starter/src/runtime/chunkStreamer.ts", ["CHUNK_SIZE_METERS", "SEND_BYTES_PER_FRAME", "spareGeometryAttributes", "ChunkArrival"]),
        ("starter/src/runtime/crowdTier.ts", ["CROWD_PROMOTE_RADIUS_M", "CROWD_DEMOTE_RADIUS_M", "CrowdTierManager"]),
        ("starter/qa/playwright-smoke.mjs", ["__GAME_DIAGNOSTICS__", "normal_play_rescued_zero", "longtask"]),
    ],
    "threejs-webgl": [
        ("starter/src/main.ts", ["FIXED_DT", "MAX_FRAME_DT", "__GAME_DIAGNOSTICS__", "KILL_PLANE_Y", "AudioContext"]),
        ("starter/src/runtime/shaderBudget.ts", ["FIRST_DRAWS_MS", "NEW_AT_ONCE", "AT_ONCE", "ShaderBudgetQueue"]),
        ("starter/src/runtime/chunkStreamer.ts", ["CHUNK_SIZE_METERS", "SEND_BYTES_PER_FRAME", "spareGeometryAttributes", "ChunkArrival"]),
        ("starter/src/runtime/crowdTier.ts", ["CROWD_PROMOTE_RADIUS_M", "CROWD_DEMOTE_RADIUS_M", "CrowdTierManager"]),
        ("starter/qa/playwright-smoke.mjs", ["__GAME_DIAGNOSTICS__", "normal_play_rescued_zero", "longtask"]),
    ],
    "phaser4": [
        ("starter/src/main.ts", ["FIXED_DT", "MAX_FRAME_DT", "__GAME_DIAGNOSTICS__", "COYOTE_TIME", "JUMP_BUFFER_TIME", "KILL_PLANE_Y", "AudioContext"]),
    ],
    "defold": [
        ("starter/game.project", ["use_fixed_timestep = 1", "fixed_update_frequency = 60"]),
        ("starter/main/player.script", ["fixed_update", "COYOTE_TIME", "JUMP_BUFFER_TIME", "KILL_PLANE_Y"]),
    ],
    "cocos-creator": [
        ("starter/assets/scripts/OpenGameBootstrap.ts", ["FIXED_DT", "MINIAPP_MAIN_PACKAGE_MAX_MB", "KILL_PLANE_Y", "rescueToLastSafePosition"]),
    ],
    "renpy": [
        ("starter/game/options.rpy", ["config.has_autosave = True", "config.rollback_enabled = True"]),
        ("starter/game/opengame_state.rpy", ["default og_facts", "og_fail_forward"]),
        ("starter/game/script.rpy", ["label start:"]),
    ],
    "roblox": [
        ("starter/src/shared/Constants.luau", ["STUD_TO_METER", "MAX_MESHPART_TRIS", "TARGET_RAM_MB"]),
        ("starter/src/server/init.server.luau", ["ProcessReceipt", "ProfileStore"]),
        ("starter/src/client/init.client.luau", ["hitstopRemaining"]),
    ],
    "uefn": [
        ("starter/Content/open_game_bootstrap.verse", ["CM_TO_METER", "METER_TO_CM", "MAX_ISLAND_MEMORY_UNITS", "KILL_PLANE_Z_CM"]),
    ],
    "godot4": [
        ("starter/project.godot", ["Jolt Physics", "physics_ticks_per_second=60"]),
        ("starter/scripts/player_controller.gd", ["_physics_process", "COYOTE_TIME", "JUMP_BUFFER_TIME", "KILL_PLANE_Y"]),
    ],
    "unity6": [
        ("starter/Assets/Scripts/OpenGameBootstrap.cs", ["FixedDtSeconds", "KillPlaneY", "RescueToLastSafePosition"]),
    ],
    "unreal5": [
        ("starter/Source/OpenGameStarter/OpenGameConstants.h", ["CM_TO_METER", "METER_TO_CM", "FIXED_DT_SECONDS"]),
    ],
}


_STRING_PATTERN = r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\''
_COMMENT_SCANNERS = {
    "c": re.compile(rf"(?P<keep>{_STRING_PATTERN}|`(?:\\.|[^`\\])*`)|/\*.*?(?:\*/|\Z)|//[^\n]*", re.DOTALL),
    "lua": re.compile(rf"(?P<keep>{_STRING_PATTERN})|--\[(?P<eq>=*)\[.*?(?:\](?P=eq)\]|\Z)|--[^\n]*", re.DOTALL),
    "hash": re.compile(rf"(?P<keep>{_STRING_PATTERN})|#[^\n]*", re.DOTALL),
    "verse": re.compile(rf"(?P<keep>{_STRING_PATTERN})|<#.*?(?:#>|\Z)|#[^\n]*", re.DOTALL),
    "ini": re.compile(r"(?P<keep>(?!))|^[ \t]*[;#][^\n]*", re.MULTILINE),
}
_COMMENT_STYLE_BY_SUFFIX = {
    **{ext: "c" for ext in (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cs", ".h", ".hpp", ".cpp")},
    **{ext: "lua" for ext in (".luau", ".lua", ".script")},
    **{ext: "hash" for ext in (".gd", ".rpy", ".toml", ".py")},
    ".verse": "verse",
    ".godot": "ini",
    ".project": "ini",
}


def _strip_comments(source: str, suffix: str) -> str:
    """Remove comments (string literals are kept) so commented-out code never satisfies a marker check."""
    style = _COMMENT_STYLE_BY_SUFFIX.get(suffix.lower())
    if style is None:
        return source
    return _COMMENT_SCANNERS[style].sub(lambda m: m.group("keep") or " ", source)


_IMPORT_RE = re.compile(
    r"""(?:^|[;}\n])\s*(?:import|export)\s+(?!type\b)(?:[\w*{}\s,$]+?\sfrom\s*)?["']([^"'\n]+)["']"""
    r"""|\bimport\s*\(\s*["']([^"'\n]+)["']|\bnew\s+URL\s*\(\s*["']([^"'\n]+)["']\s*,\s*import\.meta\.url"""
)
_SCRIPT_SRC_RE = re.compile(r"""<script\b[^>]*\bsrc\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
_SOURCE_SUFFIXES = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".json")


def _resolve_module(starter: Path, importer_dir: Path, spec: str) -> Optional[Path]:
    spec = spec.split("?")[0]
    if spec.startswith("."):
        base = importer_dir / spec
    elif spec.startswith("/"):
        base = starter / spec.lstrip("/")
    elif spec.startswith(("@/", "~/")):
        base = starter / "src" / spec[2:]
    else:
        return None  # npm package
    candidates = [base] + [Path(f"{base}{ext}") for ext in _SOURCE_SUFFIXES] + [base / f"index{ext}" for ext in _SOURCE_SUFFIXES]
    if base.suffix in (".js", ".mjs"):  # TypeScript sources may be imported with their output extension
        candidates.append(base.with_suffix(".ts"))
    return next((c.resolve() for c in candidates if c.is_file() and c.suffix in _SOURCE_SUFFIXES), None)


def reachable_starter_sources(starter: Path) -> Dict[Path, str]:
    """Comment-free text of every module that starter/index.html (or src/main.ts) actually imports."""
    queue: List[Path] = []
    html = starter / "index.html"
    if html.is_file():
        markup = re.sub(r"<!--.*?-->", "", html.read_text(encoding="utf-8", errors="ignore"), flags=re.DOTALL)
        for src in _SCRIPT_SRC_RE.findall(markup):
            found = _resolve_module(starter, starter, src if src.startswith((".", "/")) else f"./{src}")
            if found:
                queue.append(found)
    if not queue:
        queue = [p.resolve() for p in (starter / "src" / "main.ts", starter / "src" / "main.js") if p.is_file()][:1]
    sources: Dict[Path, str] = {}
    while queue:
        path = queue.pop()
        if path in sources:
            continue
        sources[path] = _strip_comments(path.read_text(encoding="utf-8", errors="ignore"), path.suffix)
        if path.suffix == ".json":
            continue
        for groups in _IMPORT_RE.findall(sources[path]):
            found = _resolve_module(starter, path.parent, next(g for g in groups if g))
            if found:
                queue.append(found)
    return sources


_ESCALATION_WORD = r"(?:[Ee]scalat|ESCALAT|[Dd]ifficult|DIFFICULT)"
_DIRECTOR_RE = re.compile(rf"([\w$]+)\s*(?::[^=;\n]+)?=\s*new\s+\w*{_ESCALATION_WORD}\w*\s*\(")
_ESCALATION_FUNCTION_RE = re.compile(
    rf"\bfunction\s+(\w*{_ESCALATION_WORD}\w*)\s*[<(]|\b(?:const|let)\s+(\w*{_ESCALATION_WORD}\w*)\s*=\s*(?:async\s*)?(?:\([^)]*\)|\w+)\s*(?::[^=]+)?=>"
)
_ESCALATION_STATE_RE = re.compile(rf"\.(\w*{_ESCALATION_WORD}\w*)\s*(?:\+\+|[+*]=|=(?![=>]))")
_STAGE_TABLE_RE = re.compile(
    r"\b(?:const|let|var|readonly)\s+\w*(?:STAGE|LEVEL|WAVE|LADDER|BEAT|PHASE|TIER)\w*\s*(?::[^=]+)?=\s*(?:Object\.freeze\(\s*)?\[",
    re.IGNORECASE,
)
_NUMERIC_FIELD_RE = re.compile(r"""["']?\b([A-Za-z_]\w*)["']?\s*:\s*(-?\d+(?:\.\d+)?)\b""")
_LABEL_FIELDS = {"id", "stage", "level", "index", "order", "atSec", "wave"}


def _bracket_block(text: str, start: int) -> str:
    """text[start] is '['. Return the text up to its closing bracket."""
    depth = 0
    for i in range(start, len(text)):
        depth += {"[": 1, "]": -1}.get(text[i], 0)
        if depth == 0:
            return text[start : i + 1]
    return text[start:]


def find_escalation_evidence(sources: Dict[Path, str]) -> Optional[str]:
    """What makes the running game harder, or None. Only code that the entry point imports is looked at."""
    code = {
        path: re.sub(_STRING_PATTERN, '""', text) for path, text in sources.items() if path.suffix != ".json"
    }
    everything = "\n".join(code.values())
    for name in _DIRECTOR_RE.findall(everything):
        if re.search(rf"\b{re.escape(name)}[?!]?\.(?:step|update|tick|advance)\s*\(", everything):
            return f"{name}.step()"
    for groups in _ESCALATION_FUNCTION_RE.findall(everything):
        name = groups[0] or groups[1]
        if len(re.findall(rf"(?<!function )\b{name}\s*\(", everything)) > 0:
            return f"{name}()"
    for name in _ESCALATION_STATE_RE.findall(everything):
        reads = re.findall(rf"\.{name}\b(?!\s*(?:\+\+|[+*]=|=(?!=)))", everything)
        if reads:
            return f"state field '{name}'"
    # A stage table counts when a numeric rule differs between stages and other code reads that rule.
    tables = [text for path, text in sources.items() if path.suffix == ".json"]
    for path, text in sources.items():
        if path.suffix != ".json":
            tables += [_bracket_block(text, m.end() - 1) for m in _STAGE_TABLE_RE.finditer(text)]
    for table in tables:
        values: Dict[str, Set[str]] = {}
        for field, number in _NUMERIC_FIELD_RE.findall(table):
            values.setdefault(field, set()).add(number)
        for field, numbers in values.items():
            if field not in _LABEL_FIELDS and len(numbers) >= 2 and re.search(rf"\.{field}\b", everything):
                return f"per-stage rule '{field}'"
    return None


def lint_starter_integrity(
    project_dir: Path,
    profile: Dict[str, Any],
    findings: List[Finding],
    ship: bool = False,
) -> None:
    starter_dir = project_dir / "starter"
    if not starter_dir.exists():
        return

    gate = "D:SafetyGuards"
    profile_id = profile["id"]
    req_files = STARTER_REQUIRED_FILES.get(profile_id, [])
    for rel in req_files:
        path = project_dir / rel
        if not path.exists():
            findings.append(
                Finding(
                    gate,
                    "STARTER_FILE_MISSING",
                    "ERROR",
                    rel,
                    profile_id,
                    f"Starter directory exists but required file '{rel}' for profile '{profile_id}' is missing.",
                )
            )
            continue
        if path.suffix == ".json":
            try:
                parsed = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(parsed, dict):
                    raise ValueError("JSON root must be an object")
                if path.name == "OpenGameProfile.json" and parsed.get("profileId") != profile_id:
                    findings.append(
                        Finding(
                            gate,
                            "STARTER_PROFILE_MISMATCH",
                            "ERROR",
                            rel,
                            "profileId",
                            f"Starter OpenGameProfile.json profileId='{parsed.get('profileId')}' does not match '{profile_id}'.",
                        )
                    )
            except Exception as exc:
                findings.append(
                    Finding(
                        gate,
                        "STARTER_JSON_INVALID",
                        "ERROR",
                        rel,
                        profile_id,
                        f"Invalid JSON in starter file '{rel}': {exc}",
                    )
                )

    for rel, markers in STARTER_MARKER_CHECKS.get(profile_id, []):
        path = project_dir / rel
        if not path.exists():
            continue
        text = _strip_comments(path.read_text(encoding="utf-8", errors="ignore"), path.suffix)
        # For modular web starters (starter/src/main.ts), search across all starter/src/**/*.{ts,tsx,js,mjs}
        # so audio/runtime helpers cleanly split into modules never require dead-code probes in main.ts.
        if rel == "starter/src/main.ts":
            src_root = project_dir / "starter" / "src"
            combined_parts = [text]
            if src_root.exists():
                for src_file in sorted(src_root.rglob("*")):
                    if src_file.is_file() and src_file.suffix in (".ts", ".tsx", ".js", ".mjs") and src_file != path:
                        combined_parts.append(
                            _strip_comments(src_file.read_text(encoding="utf-8", errors="ignore"), src_file.suffix)
                        )
            search_text = "\n".join(combined_parts)
        else:
            search_text = text

        for marker in markers:
            if marker not in search_text:
                findings.append(
                    Finding(
                        gate,
                        "STARTER_GUARDRAIL_MISSING",
                        "ERROR",
                        rel,
                        marker,
                        f"Starter source ('{rel}' / src/) is missing expected guardrail/constant marker '{marker}' (comments do not count).",
                    )
                )

    # The Roblox starter ships with a fail-closed receipt handler; say so until the real pipeline is wired
    server_path = project_dir / "starter" / "src" / "server" / "init.server.luau"
    if profile_id == "roblox" and server_path.exists():
        server_src = _strip_comments(server_path.read_text(encoding="utf-8", errors="ignore"), server_path.suffix)
        if re.search(r"\bRECEIPT_PIPELINE_WIRED\s*=\s*false\b", server_src):
            findings.append(
                Finding(
                    gate,
                    "SAFETY_GUARD_UNWIRED",
                    "ERROR" if ship else "WARNING",
                    "starter/src/server/init.server.luau",
                    "process_receipt_idempotency",
                    "ProcessReceipt is a fail-closed stub (purchases stay NotProcessedYet) and no ProfileStore session is started. "
                    "Persist the grant and receipt ledger, then set RECEIPT_PIPELINE_WIRED = true.",
                )
            )


def _matches_token_alias(value: str, aliases: List[str]) -> bool:
    if not value:
        return False
    for alias in aliases:
        a = alias.lower()
        if value == a or re.search(rf"(?<![a-z0-9]){re.escape(a)}(?![a-z0-9])", value):
            return True
    return False


# ---------------------------------------------------------------------------
# Gate E: Audio (BGM/SFX/Voice) & Video (Cutscene/Trailer) Media Gate
# ---------------------------------------------------------------------------
def lint_gate_e_media(
    project_dir: Path,
    config: Dict[str, Any],
    profile: Dict[str, Any],
    findings: List[Finding],
) -> None:
    rel_file = "media/media-manifest.json"
    media_path = project_dir / rel_file
    if not media_path.exists():
        return

    gate = "E:Audio&Video"
    media = load_json_file(media_path, findings, gate)
    if media is None:
        return

    commercial = resolve_commercial(config, media, rel_file, gate, findings)
    profile_id = profile["id"]
    max_audio_mb = 5.0 if profile_id in PORTAL_NO_INLINE_VIDEO_PROFILES else 20.0

    seen_audio: Set[str] = set()
    for idx, track in enumerate(media.get("audio", []) or []):
        if not isinstance(track, dict):
            continue
        tid = str(track.get("id") or f"audio[{idx}]")
        if tid in seen_audio:
            findings.append(Finding(gate, "AUDIO_DUPLICATE_ID", "ERROR", rel_file, tid, f"Duplicate audio id '{tid}'."))
        seen_audio.add(tid)

        gen = _norm_token(track.get("generator"))
        lic = _norm_token(track.get("license"))
        fmt = _norm_token(track.get("format"))
        if fmt and not fmt.startswith("."):
            fmt = "." + fmt

        # Audio license firewall
        for rule_id, aliases, reason in AUDIO_BLOCKED_COMMERCIAL:
            if _matches_token_alias(gen, list(aliases)) or _matches_token_alias(lic, list(aliases)) or "cc-by-nc" in lic:
                if commercial:
                    findings.append(
                        Finding(gate, "AUDIO_LICENSE_BLOCKED", "CRITICAL", rel_file, tid, f"Blocked audio generator/license '{track.get('generator')}' ({rule_id}): {reason}")
                    )
                else:
                    findings.append(
                        Finding(gate, "AUDIO_LICENSE_NONCOMMERCIAL", "WARNING", rel_file, tid, f"Non-commercial audio generator '{track.get('generator')}' in non-commercial project: {reason}")
                    )
                break

        for rule_id, aliases, reason in AUDIO_REVENUE_CAP_WARNING:
            if _matches_token_alias(gen, list(aliases)) or _matches_token_alias(lic, list(aliases)):
                findings.append(Finding(gate, "AUDIO_REVENUE_CAP_WARNING", "WARNING", rel_file, tid, f"Revenue-capped license ({rule_id}): {reason}"))

        # Uncompressed WAV blocked in web / portal / miniapp targets
        if fmt == ".wav" and profile_id in WEB_LIGHTWEIGHT_PROFILES:
            findings.append(
                Finding(
                    gate,
                    "AUDIO_UNCOMPRESSED_WEB",
                    "ERROR",
                    rel_file,
                    tid,
                    f"Uncompressed .wav audio is disallowed for lightweight web/portal/miniapp profile '{profile_id}'. Encode to .ogg (Opus/Vorbis) or .m4a/.mp3.",
                )
            )

        # Loudness normalization check
        if track.get("normalized") is False:
            findings.append(
                Finding(
                    gate,
                    "AUDIO_NOT_NORMALIZED",
                    "ERROR",
                    rel_file,
                    tid,
                    "Audio track has normalized=false. Run FFmpeg loudnorm (BGM -16 LUFS, SFX -13 LUFS, TP <= -1.0 dBTP) before shipping.",
                )
            )

        # Seamless loop warning for MP3
        if track.get("loop") is True and fmt == ".mp3":
            findings.append(
                Finding(
                    gate,
                    "AUDIO_MP3_LOOP_GAP_RISK",
                    "WARNING",
                    rel_file,
                    tid,
                    "Looping .mp3 suffers from encoder frame padding gaps; prefer gapless .ogg (Opus/Vorbis) or Web Audio loopStart/loopEnd.",
                )
            )

        # Size limit
        size_mb = float(track.get("fileSizeMb", 0.0))
        if size_mb > max_audio_mb:
            findings.append(
                Finding(
                    gate,
                    "AUDIO_SIZE_EXCEEDED",
                    "ERROR",
                    rel_file,
                    tid,
                    f"Audio fileSizeMb={size_mb} exceeds limit {max_audio_mb}MB for profile '{profile_id}'.",
                )
            )

    seen_vid: Set[str] = set()
    for idx, vid in enumerate(media.get("videos", []) or []):
        if not isinstance(vid, dict):
            continue
        vid_id = str(vid.get("id") or f"videos[{idx}]")
        if vid_id in seen_vid:
            findings.append(Finding(gate, "VIDEO_DUPLICATE_ID", "ERROR", rel_file, vid_id, f"Duplicate video id '{vid_id}'."))
        seen_vid.add(vid_id)

        fmt = _norm_token(vid.get("format"))
        if fmt and not fmt.startswith("."):
            fmt = "." + fmt
        if fmt and fmt not in ALLOWED_VIDEO_FORMATS:
            findings.append(
                Finding(
                    gate,
                    "VIDEO_FORMAT_DISALLOWED",
                    "ERROR",
                    rel_file,
                    vid_id,
                    f"Video format '{fmt}' is not web/engine-safe (use .mp4 H.264 faststart or .webm VP9).",
                )
            )

        if vid.get("inInitialBundle") is True and profile_id in PORTAL_NO_INLINE_VIDEO_PROFILES:
            findings.append(
                Finding(
                    gate,
                    "VIDEO_INLINE_BUNDLE_FORBIDDEN",
                    "ERROR",
                    rel_file,
                    vid_id,
                    f"Inline video in initial bundle is forbidden for <=4-5MB portal/miniapp profile '{profile_id}'. Stream remotely or use in-engine cinematics.",
                )
            )

        if vid.get("kind") == "cutscene" and vid.get("skippable") is False:
            findings.append(
                Finding(
                    gate,
                    "VIDEO_CUTSCENE_UNSKIPPABLE",
                    "WARNING",
                    rel_file,
                    vid_id,
                    "In-game cutscene has skippable=false; enable skip + subtitles for accessibility.",
                )
            )


# ---------------------------------------------------------------------------
# Gate 5: Multi-View Turnaround + Real-World OSM + Production Optimization Stage
# ---------------------------------------------------------------------------
REQUIRED_TURNAROUND_VIEWS = ("front", "left", "right", "back")


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def _world_streaming_disabled(world: Dict[str, Any]) -> bool:
    """True only when world-spec.json turns streaming off explicitly (an omitted flag means unknown)."""
    streaming = world.get("streaming")
    if isinstance(streaming, dict) and (streaming.get("enabled") is False or streaming.get("chunkStreaming") is False):
        return True
    return world.get("chunkStreaming") is False


def _config_world_contradictions(config: Dict[str, Any], world: Dict[str, Any], streaming_disabled: bool) -> List[str]:
    opt = config.get("optimizationStage")
    if not isinstance(opt, dict):
        return []
    issues: List[str] = []
    if streaming_disabled:
        issues += [
            f"{key}=true but world streaming is disabled" for key in ("atomicChunkSwap", "chunkStreaming") if opt.get(key) is True
        ]

    npcs = world.get("npcs")
    spawned = sum(1 for s in world.get("spawns", []) if _norm_token(s.get("kind")) == "npc")
    world_npcs = max(len(npcs) if isinstance(npcs, list) else 0, spawned)
    single_arena = streaming_disabled and (
        _norm_token(config.get("funMode")) == "viral-mechanic" or _norm_token(world.get("worldType")).startswith("single")
    )
    if npcs == [] or single_arena:
        expected = opt.get("expectedNpcCount")
        if _is_number(expected) and expected > world_npcs:
            issues.append(f"expectedNpcCount={expected} but the world declares {world_npcs} NPC(s)")
        if opt.get("crowdInstancing") is True and world_npcs < 2:
            issues.append(f"crowdInstancing=true but the world declares {world_npcs} NPC(s)")
    return issues


def lint_gate_5_multiview_osm_opt(
    project_dir: Path,
    config: Dict[str, Any],
    profile: Dict[str, Any],
    findings: List[Finding],
    ship: bool = False,
) -> None:
    gate = "5:MultiView&OSM&Opt"

    # 5-A. Multi-View 4-view transparent i2i turnaround validation (backward-compatible when omitted)
    manifest_path = project_dir / "assets" / "asset-manifest.json"
    if manifest_path.exists():
        manifest = _load_json_quiet(manifest_path)
        if isinstance(manifest, dict) and isinstance(manifest.get("assets"), list):
            for idx, asset in enumerate(manifest["assets"]):
                if not isinstance(asset, dict) or "turnaround" not in asset or asset["turnaround"] is None:
                    continue
                aid = str(asset.get("id") or f"assets[{idx}]")
                ta = asset["turnaround"]
                if not isinstance(ta, dict):
                    findings.append(
                        Finding(
                            gate,
                            "MULTIVIEW_TURNAROUND_INVALID",
                            "ERROR",
                            "assets/asset-manifest.json",
                            aid,
                            "Asset 'turnaround' must be an object specifying transparentBackground and 4 views.",
                        )
                    )
                    continue
                if ta.get("transparentBackground") is not True:
                    findings.append(
                        Finding(
                            gate,
                            "MULTIVIEW_TURNAROUND_INVALID",
                            "ERROR",
                            "assets/asset-manifest.json",
                            aid,
                            "Multi-view turnaround requires transparentBackground=true (RGBA PNG with alpha background).",
                        )
                    )
                if _norm_token(ta.get("generationMode")) == "t2i":
                    findings.append(
                        Finding(
                            gate,
                            "MULTIVIEW_T2I_SLOP_RISK",
                            "ERROR",
                            "assets/asset-manifest.json",
                            aid,
                            "Bare text-to-image (generationMode='t2i') causes GIGO 3D slop (garbled text, fake textures, wrong proportions). Collect real reference photos in source_photos/ and run i2i (generationMode='i2i').",
                        )
                    )
                if ta.get("referenceGrounded") is False:
                    findings.append(
                        Finding(
                            gate,
                            "MULTIVIEW_UNGROUNDED_REF",
                            "ERROR",
                            "assets/asset-manifest.json",
                            aid,
                            "referenceGrounded=false is disallowed for multiview 3D turnarounds; ground i2i in real source_photos/ references to prevent GIGO slop.",
                        )
                    )
                if ta.get("orthographic") is False:
                    findings.append(
                        Finding(
                            gate,
                            "MULTIVIEW_PERSPECTIVE_SLOP",
                            "ERROR",
                            "assets/asset-manifest.json",
                            aid,
                            "orthographic=false (3/4 perspective view) distorts 3D proportions; require strict 90-deg orthographic views.",
                        )
                    )
                views_raw = ta.get("views")
                views_norm = (
                    {_norm_token(v) for v in views_raw} if isinstance(views_raw, list) else set()
                )
                missing_views = [v for v in REQUIRED_TURNAROUND_VIEWS if v not in views_norm]
                if missing_views:
                    findings.append(
                        Finding(
                            gate,
                            "MULTIVIEW_TURNAROUND_INVALID",
                            "ERROR",
                            "assets/asset-manifest.json",
                            aid,
                            f"Multi-view turnaround missing required 90-deg views: {missing_views} (expected front/left/right/back).",
                        )
                    )

    # 5-B. Real-World OSM + DEM world spec validation (backward-compatible when worldSource != 'realworld-osm')
    world_path = project_dir / "world" / "world-spec.json"
    world_data = _load_json_quiet(world_path)

    world_source = _norm_token(
        (world_data or {}).get("worldSource") or config.get("worldSource") or "fictional-handcrafted"
    )
    if world_source == "realworld-osm":
        osm = (world_data or {}).get("osm")
        if not isinstance(osm, dict):
            findings.append(
                Finding(
                    gate,
                    "OSM_WORLD_SPEC_INVALID",
                    "ERROR",
                    "world/world-spec.json",
                    "osm",
                    "worldSource='realworld-osm' requires an 'osm' configuration object in world/world-spec.json.",
                )
            )
        else:
            lat = osm.get("originLat")
            lng = osm.get("originLng")
            if not _is_number(lat) or not (-90.0 <= float(lat) <= 90.0):
                findings.append(
                    Finding(
                        gate,
                        "OSM_WORLD_SPEC_INVALID",
                        "ERROR",
                        "world/world-spec.json",
                        "osm.originLat",
                        f"osm.originLat={lat!r} is missing or outside [-90, 90].",
                    )
                )
            if not _is_number(lng) or not (-180.0 <= float(lng) <= 180.0):
                findings.append(
                    Finding(
                        gate,
                        "OSM_WORLD_SPEC_INVALID",
                        "ERROR",
                        "world/world-spec.json",
                        "osm.originLng",
                        f"osm.originLng={lng!r} is missing or outside [-180, 180].",
                    )
                )
            step = osm.get("terrainGridStepMeters")
            if not _is_number(step) or not (0.5 <= float(step) <= 16.0):
                findings.append(
                    Finding(
                        gate,
                        "OSM_WORLD_SPEC_INVALID",
                        "ERROR",
                        "world/world-spec.json",
                        "osm.terrainGridStepMeters",
                        f"osm.terrainGridStepMeters={step!r} must be in [0.5, 16.0] (recommended: 4).",
                    )
                )
            if osm.get("heightfieldDiagonalAligned") is not True:
                findings.append(
                    Finding(
                        gate,
                        "OSM_WORLD_SPEC_INVALID",
                        "ERROR",
                        "world/world-spec.json",
                        "osm.heightfieldDiagonalAligned",
                        "OSM TerrainGrid requires heightfieldDiagonalAligned=true to match visual and physics heightfield diagonals.",
                    )
                )
            max_slope_pct = osm.get("maxRoadSlopePct")
            if not _is_number(max_slope_pct) or float(max_slope_pct) <= 0 or float(max_slope_pct) > 15.0:
                findings.append(
                    Finding(
                        gate,
                        "OSM_WORLD_SPEC_INVALID",
                        "ERROR",
                        "world/world-spec.json",
                        "osm.maxRoadSlopePct",
                        f"osm.maxRoadSlopePct={max_slope_pct!r} must be in (0, 15] (recommended <= 12%).",
                    )
                )
            if osm.get("buildingRoadClearanceChecked") is not True:
                findings.append(
                    Finding(
                        gate,
                        "OSM_ROAD_CLEARANCE_UNVERIFIED",
                        "ERROR" if ship else "WARNING",
                        "world/world-spec.json",
                        "osm.buildingRoadClearanceChecked",
                        "buildingRoadClearanceChecked is not true; verify 0 buildings encroach on carriageways before --ship.",
                    )
                )

            # Real-place prop sourcing anti-sprawl guard (realworld-osm only)
            for prop in (world_data or {}).get("props", []) or []:
                if not isinstance(prop, dict):
                    continue
                pid = str(prop.get("id") or "<prop>")
                grade = _norm_token(prop.get("sourceGrade"))
                evidence = str(prop.get("sourceEvidence") or "").strip()
                if grade not in ("verified", "inferred"):
                    findings.append(
                        Finding(
                            gate,
                            "WORLD_PROP_UNSOURCED",
                            "ERROR" if ship else "WARNING",
                            "world/world-spec.json",
                            pid,
                            f"Real-world OSM prop '{pid}' has sourceGrade={grade!r} (expected 'verified' or 'inferred'; do not add invented props to real places).",
                        )
                    )
                elif grade == "verified" and not evidence:
                    findings.append(
                        Finding(
                            gate,
                            "WORLD_PROP_UNSOURCED",
                            "ERROR" if ship else "WARNING",
                            "world/world-spec.json",
                            pid,
                            f"Real-world OSM prop '{pid}' declares sourceGrade='verified' without sourceEvidence.",
                        )
                    )

    # Single Vertical Datum & Landmark Doorway Seam Audit (explicitly scoped to realworld-osm or landmarks[])
    landmarks = (world_data or {}).get("landmarks") if isinstance(world_data, dict) else None
    if isinstance(landmarks, list) and len(landmarks) > 0:
        osm_obj = (world_data or {}).get("osm") if isinstance((world_data or {}).get("osm"), dict) else {}
        datum = str((world_data or {}).get("verticalDatum") or osm_obj.get("verticalDatum") or "").strip()
        if not datum:
            findings.append(
                Finding(
                    gate,
                    "WORLD_VERTICAL_DATUM_MISMATCH",
                    "ERROR",
                    "world/world-spec.json",
                    "verticalDatum",
                    "World defines landmarks[] without declaring a shared verticalDatum (e.g. 'primary-entrance-pedestrian-surface').",
                )
            )
        for idx, lm in enumerate(landmarks):
            if not isinstance(lm, dict):
                continue
            lid = str(lm.get("id") or f"landmarks[{idx}]")
            v_door = lm.get("visualDoorY")
            p_floor = lm.get("physicsFloorY")
            if _is_number(v_door) and _is_number(p_floor) and abs(float(v_door) - float(p_floor)) > 0.03:
                findings.append(
                    Finding(
                        gate,
                        "WORLD_VERTICAL_DATUM_MISMATCH",
                        "ERROR",
                        "world/world-spec.json",
                        lid,
                        f"Landmark '{lid}' |visualDoorY({v_door}) - physicsFloorY({p_floor})| > 0.03m.",
                    )
                )
            c_mesh = lm.get("collisionMeshY")
            t_grid = lm.get("terrainGridY")
            if _is_number(c_mesh) and _is_number(t_grid) and abs(float(c_mesh) - float(t_grid)) > 0.05:
                findings.append(
                    Finding(
                        gate,
                        "WORLD_VERTICAL_DATUM_MISMATCH",
                        "ERROR",
                        "world/world-spec.json",
                        lid,
                        f"Landmark '{lid}' |collisionMeshY({c_mesh}) - terrainGridY({t_grid})| > 0.05m.",
                    )
                )
            walk_m = lm.get("doorwayWalkCheckFromRoadM")
            rescues = lm.get("autoRescueCount")
            walk_ok = _is_number(walk_m) and float(walk_m) >= 8.0 and _is_number(rescues) and int(rescues) == 0
            if not walk_ok:
                findings.append(
                    Finding(
                        gate,
                        "COLLISION_SEAM_UNVERIFIED",
                        "ERROR" if ship else "WARNING",
                        "world/world-spec.json",
                        lid,
                        f"Landmark '{lid}' requires doorwayWalkCheckFromRoadM >= 8.0 and autoRescueCount == 0 (got walk={walk_m!r}, rescues={rescues!r}).",
                    )
                )

    # City Visual Cohesion check (Gate 5-B: facade plan bypass, unshadowed fixed props, landmark clutter cap)
    city_audit: Optional[Dict[str, Any]] = None
    city_audit_file = "world/world-spec.json"
    city_rep_path = project_dir / "qa" / "city-visual-report.json"
    if city_rep_path.exists():
        loaded_city = load_json_file(city_rep_path, findings, gate)
        if loaded_city is not None:
            city_audit = loaded_city
            city_audit_file = "qa/city-visual-report.json"
            _check_report_hash_binding(
                loaded_city,
                city_audit_file,
                compute_project_content_hash(project_dir),
                gate,
                ship,
                findings,
            )
    elif isinstance(world_data, dict) and isinstance(world_data.get("cityVisualAudit"), dict):
        city_audit = world_data["cityVisualAudit"]

    if isinstance(city_audit, dict):
        city_issues: List[str] = []
        if _is_number(city_audit.get("facadePlanBypassed")) and int(city_audit["facadePlanBypassed"]) > 0:
            city_issues.append(f"facadePlanBypassed={int(city_audit['facadePlanBypassed'])} (>0)")
        if _is_number(city_audit.get("unshadowedFixedProps")) and int(city_audit["unshadowedFixedProps"]) > 0:
            city_issues.append(f"unshadowedFixedProps={int(city_audit['unshadowedFixedProps'])} (>0)")
        if _is_number(city_audit.get("landmarkClutterOverCap")) and int(city_audit["landmarkClutterOverCap"]) > 0:
            city_issues.append(f"landmarkClutterOverCap={int(city_audit['landmarkClutterOverCap'])} (>0)")
        if city_issues:
            findings.append(
                Finding(
                    gate,
                    "CITY_FACADE_OR_SHADOW_DEFECT",
                    "ERROR" if ship else "WARNING",
                    city_audit_file,
                    "cityVisualAudit",
                    "City visual cohesion defect: " + "; ".join(city_issues),
                )
            )

    # 5-C. maga.json must not plan chunk streaming or crowds that world-spec.json rules out
    streaming_disabled = _world_streaming_disabled(world_data or {})
    contradictions = _config_world_contradictions(config, world_data or {}, streaming_disabled)
    if contradictions:
        findings.append(
            Finding(
                gate,
                "CONFIG_WORLD_CONTRADICTION",
                "ERROR" if ship else "WARNING",
                "maga.json",
                "optimizationStage",
                "optimizationStage contradicts world/world-spec.json: " + "; ".join(contradictions) + ". Make both files describe the same world.",
            )
        )

    # 5-D. Production Optimization Stage gate for WebGPU / WebGL open-world projects
    if profile["id"] in ("threejs-webgpu", "threejs-webgl"):
        opt = config.get("optimizationStage")
        if isinstance(opt, dict):
            chunk_m = opt.get("chunkSizeMeters")
            expected_npcs = int(opt.get("expectedNpcCount", 0) or 0)
            is_open_world_scope = (
                (_is_number(chunk_m) and float(chunk_m) > 0)
                or expected_npcs > 30
                or world_source == "realworld-osm"
            )
            if is_open_world_scope:
                shader_ms = opt.get("maxShaderMsPerFrame")
                if _is_number(shader_ms) and float(shader_ms) > 5.0:
                    findings.append(
                        Finding(
                            gate,
                            "OPTIMIZATION_STAGE_VIOLATION",
                            "ERROR",
                            "maga.json",
                            "optimizationStage.maxShaderMsPerFrame",
                            f"maxShaderMsPerFrame={shader_ms} exceeds open-world stutter cap 5.0ms (recommended 3.5ms).",
                        )
                    )
                upload_mb = opt.get("maxUploadMbPerFrame")
                if _is_number(upload_mb) and float(upload_mb) > 8.0:
                    findings.append(
                        Finding(
                            gate,
                            "OPTIMIZATION_STAGE_VIOLATION",
                            "ERROR",
                            "maga.json",
                            "optimizationStage.maxUploadMbPerFrame",
                            f"maxUploadMbPerFrame={upload_mb} exceeds open-world GPU upload cap 8.0MB/frame (recommended 4.0MB).",
                        )
                    )
                # Without streaming there are no chunks to swap, so false is the correct value there
                if opt.get("atomicChunkSwap") is False and not streaming_disabled:
                    findings.append(
                        Finding(
                            gate,
                            "OPTIMIZATION_STAGE_VIOLATION",
                            "ERROR",
                            "maga.json",
                            "optimizationStage.atomicChunkSwap",
                            "atomicChunkSwap=false risks floating signs/windows before ground/walls finish shader rehearsal (Arrival pattern required).",
                        )
                    )
                if expected_npcs > 30 and opt.get("crowdInstancing") is False:
                    findings.append(
                        Finding(
                            gate,
                            "OPTIMIZATION_STAGE_VIOLATION",
                            "ERROR",
                            "maga.json",
                            "optimizationStage.crowdInstancing",
                            f"expectedNpcCount={expected_npcs} (>30) requires crowdInstancing=true (pose-texture InstancedMesh + 28m/31m rigged tier).",
                        )
                    )
                promote_r = opt.get("crowdPromoteRadiusM")
                demote_r = opt.get("crowdDemoteRadiusM")
                if _is_number(promote_r) and _is_number(demote_r) and float(promote_r) >= float(demote_r):
                    findings.append(
                        Finding(
                            gate,
                            "OPTIMIZATION_STAGE_VIOLATION",
                            "ERROR",
                            "maga.json",
                            "optimizationStage.crowdPromoteRadiusM",
                            f"crowdPromoteRadiusM ({promote_r}) must be strictly less than crowdDemoteRadiusM ({demote_r}) for hysteresis.",
                        )
                    )


# ---------------------------------------------------------------------------
# Gate F: Viral Fun & Idea-to-Playable Loop Gate (`design/fun-spec.json`)
# ---------------------------------------------------------------------------
def lint_gate_f_fun(
    project_dir: Path,
    config: Dict[str, Any],
    profile: Dict[str, Any],
    findings: List[Finding],
    ship: bool = False,
) -> None:
    rel_file = "design/fun-spec.json"
    fun_path = project_dir / rel_file
    cfg_fun_mode = _norm_token(config.get("funMode") or "")
    if not fun_path.exists():
        if cfg_fun_mode == "viral-mechanic":
            findings.append(
                Finding(
                    "F:Fun&ViralLoop",
                    "FUN_SPEC_MISSING",
                    "ERROR",
                    rel_file,
                    "funMode",
                    "maga.json declares funMode='viral-mechanic' but design/fun-spec.json is missing.",
                )
            )
        return

    gate = "F:Fun&ViralLoop"
    fspec = load_json_file(fun_path, findings, gate)
    if fspec is None:
        return

    fun_mode = _norm_token(fspec.get("funMode") or config.get("funMode") or "hybrid")
    if not str(fspec.get("ideaFormula") or "").strip() or not str(fspec.get("silent10sHook") or "").strip():
        findings.append(
            Finding(
                gate,
                "FUN_HOOK_MISSING",
                "ERROR",
                rel_file,
                "silent10sHook",
                "design/fun-spec.json must declare both 'ideaFormula' and 'silent10sHook' (clear 10s visual hook).",
            )
        )

    if fun_mode == "viral-mechanic":
        inputs = fspec.get("coreInputs")
        if isinstance(inputs, list) and len(inputs) > 4:
            findings.append(
                Finding(
                    gate,
                    "FUN_TOO_MANY_INPUTS",
                    "WARNING",
                    rel_file,
                    "coreInputs",
                    f"viral-mechanic games thrive on 1-2 inputs (got {len(inputs)}). Keep controls simple and shift depth to escalating situations.",
                )
            )

        beats = fspec.get("escalationBeats")
        valid_beats = (
            isinstance(beats, list)
            and len(beats) >= 2
            and all(isinstance(b, dict) and float(b.get("atSec", 0)) > 0 for b in beats)
            and all(float(beats[i]["atSec"]) < float(beats[i + 1]["atSec"]) for i in range(len(beats) - 1))
        )
        if not valid_beats:
            findings.append(
                Finding(
                    gate,
                    "FUN_ESCALATION_MISSING",
                    "ERROR",
                    rel_file,
                    "escalationBeats",
                    "viral-mechanic mode requires >=2 strictly increasing escalationBeats (new threat/tempo shift every 10-20s).",
                )
            )

        share = fspec.get("shareArtifact") if isinstance(fspec.get("shareArtifact"), dict) else {}
        retry_sec = float(share.get("instantRetrySec", 99.0))
        if retry_sec > 2.0:
            findings.append(
                Finding(
                    gate,
                    "FUN_SLOW_RETRY",
                    "ERROR",
                    rel_file,
                    "shareArtifact.instantRetrySec",
                    f"instantRetrySec={retry_sec}s is too slow for viral 'one-more-try' loops (require <= 2.0s state reset without page reload).",
                )
            )
        if not str(share.get("resultLineTemplate") or "").strip():
            findings.append(
                Finding(
                    gate,
                    "FUN_SHARE_ARTIFACT_MISSING",
                    "ERROR",
                    rel_file,
                    "shareArtifact.resultLineTemplate",
                    "viral-mechanic mode requires a shareable resultLineTemplate ('score/near-miss + link').",
                )
            )
        if not str(fspec.get("nearMissMetric") or "").strip():
            findings.append(
                Finding(
                    gate,
                    "FUN_NEAR_MISS_MISSING",
                    "WARNING",
                    rel_file,
                    "nearMissMetric",
                    "Define nearMissMetric (e.g. '3cm before goal') to heighten replay motivation.",
                )
            )

        stage_ladder = fspec.get("stageLadder")
        if isinstance(stage_ladder, list) and len(stage_ladder) < 3:
            findings.append(
                Finding(
                    gate,
                    "FUN_STAGE_LADDER_SHALLOW",
                    "WARNING",
                    rel_file,
                    "stageLadder",
                    f"stageLadder has only {len(stage_ladder)} stage(s); include >=3 escalating stages so players have genuine mastery progression beyond a single easy run.",
                )
            )

        # A declared escalation must exist in the code that runs, not only in the spec
        starter = project_dir / "starter"
        declares_escalation = bool(fspec.get("escalationBeats") or fspec.get("stageLadder"))
        if declares_escalation and starter.exists() and profile["id"] in BROWSER_VERIFIED_PROFILES:
            if find_escalation_evidence(reachable_starter_sources(starter)) is None:
                findings.append(
                    Finding(
                        gate,
                        "FUN_ESCALATION_NOT_WIRED",
                        "ERROR" if ship else "WARNING",
                        "starter/src",
                        "escalationBeats",
                        "design/fun-spec.json declares escalation, but no code imported from the entry point applies it. Step an "
                        "EscalationDirector, change an escalation or difficulty value that gameplay reads, or read per-stage "
                        "numbers from a stage table (comments and unimported files do not count).",
                    )
                )

        # Verify viralLoop.ts helper when web starter exists
        if (project_dir / "starter").exists() and profile["id"] in ("threejs-webgpu", "threejs-webgl", "phaser4"):
            vpath = project_dir / "starter" / "src" / "runtime" / "viralLoop.ts"
            if not vpath.exists():
                findings.append(
                    Finding(
                        gate,
                        "STARTER_FILE_MISSING",
                        "ERROR",
                        "starter/src/runtime/viralLoop.ts",
                        profile["id"],
                        "viral-mechanic web starter is missing starter/src/runtime/viralLoop.ts.",
                    )
                )
            else:
                vtext = _strip_comments(vpath.read_text(encoding="utf-8", errors="ignore"), vpath.suffix)
                for marker in ("createKeyedRng", "EscalationDirector", "guardInAppSwipe", "buildChallengeUrl"):
                    if marker not in vtext:
                        findings.append(
                            Finding(
                                gate,
                                "STARTER_GUARDRAIL_MISSING",
                                "ERROR",
                                "starter/src/runtime/viralLoop.ts",
                                marker,
                                f"viralLoop.ts is missing expected viral runtime helper '{marker}'.",
                            )
                        )


# ---------------------------------------------------------------------------
# Gate G: Game Art Direction & Visual Readability (`design/visual-spec.json`)
# ---------------------------------------------------------------------------
VALID_INFO_LAYERS = {"diegetic", "spatial", "meta", "non-diegetic"}
TRUE_EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF]")


WEB_APP_CHROME_TOKENS = (
    "css-default",
    "css-rounded",
    "saas-card",
    "saas-modal",
    "tailwind-pill",
    "web-modal",
    "web-toolbar",
    "shadcn",
    "default-html",
)
_CHROME_TOKEN_RE = re.compile(r"(?<![a-z0-9])(?:" + "|".join(WEB_APP_CHROME_TOKENS) + r")")
_NEGATION_RE = re.compile(
    r"(?<![a-z0-9])(?:no|not|non|never|zero|without|avoid(?:s|ed|ing)?|reject(?:s|ed|ing)?|replac(?:e|es|ed|ing)|"
    r"instead-of|rather-than|free-of|removed?|bans?|banned)(?![a-z0-9])"
)


def _find_web_app_chrome(text: str) -> Optional[str]:
    """Return the first web-app chrome token the text asks for, ignoring negated ones ('zero outer web modal')."""
    # Contrast words end a negation: "no emoji but shadcn cards" still asks for shadcn.
    normalized = re.sub(r"[\s_-]+", "-", text.lower())
    for statement in re.split(r"[.;:()]|-(?:but|with|using|plus)-", normalized):
        list_negated = False
        for clause in statement.split(","):
            lead = 0
            for hit in _CHROME_TOKEN_RE.finditer(clause):
                before = clause[lead:hit.start()]
                # A comma list keeps its negation only while each item starts directly with a chrome token.
                continues_list = list_negated and re.fullmatch(r"-?(?:(?:or|nor|and|any)-)*", before) is not None
                list_negated = bool(_NEGATION_RE.search(clause[:hit.start()])) or continues_list
                if not list_negated:
                    return hit.group(0)
                lead = hit.end()
    return None


class _ChromeTellParser(HTMLParser):
    """Collect class names and visible <button> text (comments, CSS and scripts are not counted)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.classes: Set[str] = set()
        self.button_text: List[str] = []
        self._button_depth = 0

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        for name, value in attrs:
            if name == "class" and value:
                self.classes.update(value.split())
        if tag == "button":
            self._button_depth += 1
            self.button_text.append("")

    def handle_endtag(self, tag: str) -> None:
        if tag == "button" and self._button_depth:
            self._button_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._button_depth:
            self.button_text[-1] += data


def _html_web_app_chrome(html_text: str) -> List[str]:
    parser = _ChromeTellParser()
    parser.feed(html_text)
    parser.close()
    tells = [f"class '{name}'" for name in ("toolbar-capsule", "result-pill") if name in parser.classes]
    if any(re.search(r"\(\s*R\s*\)", text) for text in parser.button_text):
        tells.append("'(R)' hotkey hint inside <button>")
    return tells


VALID_PATCH_TYPES = {"HOTFIX", "STABILITY", "POLISH", "SUBTRACT", "REWORK", "CONTENT"}


def _check_report_hash_binding(
    report: Dict[str, Any],
    rel_file: str,
    expected_hash: str,
    gate: str,
    ship: bool,
    findings: List[Finding],
) -> None:
    declared = str(report.get("buildContentSha256") or "").strip().lower()
    if not declared:
        findings.append(
            Finding(
                gate,
                "QA_REPORT_UNBOUND",
                "ERROR" if ship else "WARNING",
                rel_file,
                "buildContentSha256",
                f"{rel_file} is missing 'buildContentSha256' (run `maga verify` to bind report to current build).",
            )
        )
    elif declared != expected_hash.lower():
        findings.append(
            Finding(
                gate,
                "QA_REPORT_STALE",
                "ERROR" if ship else "WARNING",
                rel_file,
                "buildContentSha256",
                f"{rel_file} buildContentSha256={declared[:12]}... does not match current project content hash {expected_hash[:12]}... (re-run `maga verify`).",
            )
        )


def lint_gate_g_design(
    project_dir: Path,
    config: Dict[str, Any],
    profile: Dict[str, Any],
    findings: List[Finding],
    ship: bool = False,
    has_humanoid_3d: bool = False,
    requires_soak: bool = False,
    primitive_assets: Optional[List[str]] = None,
    project_hash: Optional[str] = None,
) -> None:
    gate = "G:Design&Visual"
    expected_hash = project_hash or compute_project_content_hash(project_dir)
    rel_file = "design/visual-spec.json"
    spec_path = project_dir / rel_file
    spec: Optional[Dict[str, Any]] = None
    if not spec_path.exists():
        findings.append(
            Finding(
                gate,
                "DESIGN_SPEC_INCOMPLETE",
                "ERROR" if ship else "WARNING",
                rel_file,
                "visual-spec",
                "design/visual-spec.json is missing; an approved visual spec is required before --ship.",
            )
        )
    else:
        spec = load_json_file(spec_path, findings, gate)
        if spec is not None:
            if _norm_token(spec.get("visualTier")) == "greybox-primitive":
                findings.append(
                    Finding(
                        gate,
                        "PRIMITIVE_ASSEMBLY_SHIP_BLOCKED",
                        "ERROR" if ship else "WARNING",
                        rel_file,
                        "visualTier",
                        "visualTier='greybox-primitive' is for prototype testing only; replace primitive-assembled visuals with cohesive authored assets before --ship.",
                    )
                )
            status = _norm_token(spec.get("status") or "draft")
            if status != "approved":
                findings.append(
                    Finding(
                        gate,
                        "DESIGN_SPEC_INCOMPLETE",
                        "ERROR" if ship else "WARNING",
                        rel_file,
                        "status",
                        f"visual-spec.json status='{status}' must be 'approved' (with placeholders filled in) before --ship.",
                    )
                )
            if status == "approved" or ship:
                for field in ("coreVerb", "habitVersionRejected", "directionDoc"):
                    val = str(spec.get(field) or "").strip()
                    if not val or "{{" in val or "}}" in val:
                        findings.append(
                            Finding(
                                gate,
                                "DESIGN_SPEC_INCOMPLETE",
                                "ERROR",
                                rel_file,
                                field,
                                f"visual-spec.json has empty or placeholder field '{field}'.",
                            )
                        )
                dir_doc = str(spec.get("directionDoc") or "").strip()
                if dir_doc and not (project_dir / dir_doc).exists():
                    findings.append(
                        Finding(
                            gate,
                            "DESIGN_SPEC_INCOMPLETE",
                            "ERROR",
                            rel_file,
                            "directionDoc",
                            f"Declared directionDoc '{dir_doc}' does not exist.",
                        )
                    )

            for idx, haz in enumerate(spec.get("hazards", []) or []):
                if not isinstance(haz, dict):
                    continue
                hid = str(haz.get("id") or f"hazards[{idx}]")
                channels = [_norm_token(c) for c in (haz.get("channels") or []) if str(c).strip()]
                non_color = [c for c in channels if c != "color"]
                if channels and not non_color:
                    findings.append(
                        Finding(
                            gate,
                            "HAZARD_COLOR_ONLY",
                            "ERROR",
                            rel_file,
                            hid,
                            f"Hazard '{hid}' relies on color alone; add at least one non-color channel (shape, motion, value, position, or audio).",
                        )
                    )

            for idx, item in enumerate(spec.get("informationTable", []) or []):
                if not isinstance(item, dict):
                    continue
                iid = str(item.get("item") or f"informationTable[{idx}]")
                layer = _norm_token(item.get("layer"))
                if layer not in VALID_INFO_LAYERS:
                    findings.append(
                        Finding(
                            gate,
                            "INFO_LAYER_INVALID",
                            "ERROR",
                            rel_file,
                            iid,
                            f"Information item '{iid}' has invalid UI layer '{layer}'; expected one of {sorted(VALID_INFO_LAYERS)}.",
                        )
                    )

            # Optional emoji-in-button check using strict pictographic range (never flags ✓, ★, ↻)
            ui_hygiene = spec.get("uiHygiene") if isinstance(spec.get("uiHygiene"), dict) else {}
            idx_path = project_dir / "starter" / "index.html"
            if ui_hygiene.get("noEmojiButtonIcons") and idx_path.exists():
                html_text = idx_path.read_text(encoding="utf-8", errors="ignore")
                btn_texts = re.findall(r"<button\b[^>]*>(.*?)</button>", html_text, flags=re.IGNORECASE | re.DOTALL)
                if any(TRUE_EMOJI_RE.search(b) for b in btn_texts):
                    findings.append(
                        Finding(
                            gate,
                            "UI_EMOJI_ICON",
                            "WARNING",
                            "starter/index.html",
                            "button",
                            "Emoji pictograph detected inside <button> chrome; use art-matched game icons/sprites matching your game's line weight & material (avoid generic thin web-app stroke icons).",
                        )
                    )

            # Game-native UI craft check (JS/HTML games must not ship web-app modals, pill badges, or SaaS form buttons)
            if ui_hygiene.get("noWebAppChrome") is False:
                findings.append(
                    Finding(
                        gate,
                        "UI_WEB_APP_CHROME",
                        "ERROR" if ship else "WARNING",
                        rel_file,
                        "uiHygiene.noWebAppChrome",
                        "uiHygiene.noWebAppChrome is false; replace web-app modals, pill badges, segmented toolbars & flat CSS buttons with game-native 9-slice sprites or world-object frames (references/14 §2.5).",
                    )
                )
            elif status == "approved" and "buttonCraft" in ui_hygiene:
                craft_val = str(ui_hygiene.get("buttonCraft") or "").strip()
                if not craft_val or "{{" in craft_val or _find_web_app_chrome(craft_val):
                    findings.append(
                        Finding(
                            gate,
                            "UI_WEB_APP_CHROME",
                            "ERROR" if ship else "WARNING",
                            rel_file,
                            "uiHygiene.buttonCraft",
                            f"Approved visual-spec.json has placeholder or web-app buttonCraft='{craft_val}'; specify game-native UI craft (e.g. 9-slice sprite frames, world-object result surface, art-matched icons).",
                        )
                    )

            if status == "approved" and idx_path.exists():
                tells = _html_web_app_chrome(idx_path.read_text(encoding="utf-8", errors="ignore"))
                if tells:
                    findings.append(
                        Finding(
                            gate,
                            "UI_WEB_APP_CHROME",
                            "ERROR" if ship else "WARNING",
                            "starter/index.html",
                            "chrome",
                            f"Web-app chrome found in starter/index.html: {', '.join(tells)}. "
                            "Use game-native sprites or world-object UI (references/14 §2.5).",
                        )
                    )

    # High-precision Three.js factual scene checks (only on actual Three.js starter code)
    src_root = project_dir / "starter" / "src"
    if src_root.exists() and profile["id"] in ("threejs-webgl", "threejs-webgpu"):
        combined_src = "\n".join(
            _strip_comments(p.read_text(encoding="utf-8", errors="ignore"), p.suffix)
            for p in sorted(src_root.rglob("*"))
            if p.is_file() and p.suffix in (".ts", ".tsx", ".js", ".mjs")
        )
        if re.search(r"\bcastShadow\s*=\s*true\b", combined_src) and not re.search(
            r"\bshadowMap\.enabled\s*=\s*true\b", combined_src
        ):
            findings.append(
                Finding(
                    gate,
                    "SHADOWS_NOT_ENABLED",
                    "WARNING",
                    "starter/src",
                    "shadowMap.enabled",
                    "Three.js starter sets castShadow=true but never enables renderer.shadowMap.enabled=true.",
                )
            )
        metal_hits = [float(m.group(1)) for m in re.finditer(r"\bmetalness\s*:\s*([0-9]*\.?[0-9]+)", combined_src)]
        has_high_metal = any(val >= 0.8 for val in metal_hits)
        has_reflection = bool(
            re.search(r"\b(scene\.environment|\.environment\s*=|envMap\s*:|PMREMGenerator|RoomEnvironment|CubeCamera)\b", combined_src)
        )
        if has_high_metal and not has_reflection:
            findings.append(
                Finding(
                    gate,
                    "METAL_WITHOUT_REFLECTION",
                    "WARNING",
                    "starter/src",
                    "metalness",
                    "Literal metalness >= 0.8 found without scene.environment/envMap/PMREMGenerator; metallic PBR surfaces render nearly black without reflections.",
                )
            )

    for p_aid in primitive_assets or []:
        findings.append(
            Finding(
                gate,
                "PRIMITIVE_ASSEMBLY_SHIP_BLOCKED",
                "ERROR" if ship else "WARNING",
                "assets/asset-manifest.json",
                p_aid,
                f"Asset '{p_aid}' is marked as greybox/primitive assembly; replace with studio-illustrated or properly modeled geometry before --ship.",
            )
        )

    # Separate human visual sign-off bound to PNG evidence SHA-256 (`qa/visual-signoff.json`)
    signoff_approved = False
    signoff_path = project_dir / "qa" / "visual-signoff.json"
    if signoff_path.exists():
        so = load_json_file(signoff_path, findings, gate)
        if so is not None:
            ev_hashes = so.get("evidenceHashes")
            if not isinstance(ev_hashes, dict) or len(ev_hashes) == 0:
                findings.append(
                    Finding(
                        gate,
                        "QA_EVIDENCE_MISMATCH",
                        "ERROR",
                        "qa/visual-signoff.json",
                        "evidenceHashes",
                        "qa/visual-signoff.json must bind non-empty 'evidenceHashes' mapping capture paths to SHA-256 digests.",
                    )
                )
            else:
                all_match = True
                for ev_rel, ev_sha in ev_hashes.items():
                    ev_file = project_dir / str(ev_rel)
                    if ev_file.suffix.lower() not in RASTER_IMAGE_EXTS or not _is_relative_to(
                        ev_file.resolve(), project_dir.resolve()
                    ):
                        all_match = False
                        findings.append(
                            Finding(
                                gate,
                                "QA_EVIDENCE_MISMATCH",
                                "ERROR",
                                "qa/visual-signoff.json",
                                str(ev_rel),
                                f"Sign-off evidence '{ev_rel}' must be an image inside the project ({', '.join(sorted(RASTER_IMAGE_EXTS))}).",
                            )
                        )
                    elif not ev_file.is_file():
                        all_match = False
                        findings.append(
                            Finding(
                                gate,
                                "QA_EVIDENCE_MISMATCH",
                                "ERROR",
                                "qa/visual-signoff.json",
                                str(ev_rel),
                                f"Signed-off evidence file '{ev_rel}' does not exist on disk.",
                            )
                        )
                    else:
                        actual = compute_file_sha256(ev_file)
                        if actual.lower() != str(ev_sha or "").strip().lower():
                            all_match = False
                            findings.append(
                                Finding(
                                    gate,
                                    "QA_EVIDENCE_MISMATCH",
                                    "ERROR",
                                    "qa/visual-signoff.json",
                                    str(ev_rel),
                                    f"Evidence PNG '{ev_rel}' SHA-256 mismatch (signed={str(ev_sha)[:12]}..., actual={actual[:12]}...).",
                                )
                            )
                if all_match and (
                    _norm_token(so.get("humanVisualSignOff")) == "approved"
                    or _norm_token(so.get("status")) == "approved"
                ):
                    signoff_approved = True

    # Measured visual report from `maga verify` (`qa/visual-report.json`): optional in drafts, required to ship a web starter
    vrep_path = project_dir / "qa" / "visual-report.json"
    report_required = ship and profile["id"] in BROWSER_VERIFIED_PROFILES and (project_dir / "starter").exists()
    if report_required and not vrep_path.exists():
        findings.append(
            Finding(
                gate,
                "VISUAL_REPORT_MISSING",
                "ERROR",
                "qa/visual-report.json",
                "status",
                "A web starter needs a passing browser run before --ship. Build starter/ and run `maga verify --project <dir> --ship`.",
            )
        )
    if vrep_path.exists():
        vrep = load_json_file(vrep_path, findings, gate)
        if vrep is not None:
            if vrep.get("externalUrl") is True:
                findings.append(
                    Finding(
                        gate,
                        "VISUAL_REPORT_EXTERNAL_URL",
                        "ERROR" if ship else "WARNING",
                        "qa/visual-report.json",
                        "externalUrl",
                        f"The report was made from {str(vrep.get('targetUrl'))[:120]!r}, which cannot be tied to this project's "
                        "sources. Build starter/ and run `maga verify` without --url.",
                    )
                )
            else:
                _check_report_hash_binding(vrep, "qa/visual-report.json", expected_hash, gate, ship, findings)
            play = vrep.get("playLoop")
            play_defect = find_play_loop_defect(play) if isinstance(play, dict) else None
            if play_defect is not None and play_defect[0] == "PLAY_LOOP_STALLED":
                findings.append(
                    Finding(
                        gate,
                        "PLAY_LOOP_STALLED",
                        "ERROR",
                        "qa/visual-report.json",
                        "playLoop",
                        f"The game did not run after it was started and given input. {play_defect[1]}",
                    )
                )
            if report_required and _norm_token(vrep.get("status")) != "pass":
                findings.append(
                    Finding(
                        gate,
                        "VISUAL_REPORT_FAILED",
                        "ERROR",
                        "qa/visual-report.json",
                        "status",
                        f"qa/visual-report.json status={vrep.get('status')!r} must be 'PASS' before --ship (fix the game and re-run `maga verify`).",
                    )
                )
            runtime_errors = [
                f"{key}={repr(vrep[key])[:160]}"
                for key in ("consoleErrors", "pageExceptions", "webgpuErrors")
                if vrep.get(key)
            ]
            if _norm_token(vrep.get("status")) == "fail" and vrep.get("reason"):
                runtime_errors.append(f"reason={vrep['reason']}")
            if runtime_errors:
                findings.append(
                    Finding(
                        gate,
                        "RUNTIME_ERROR_FOUND",
                        "ERROR",
                        "qa/visual-report.json",
                        "runtime",
                        "Measured visual report recorded runtime failures: " + "; ".join(runtime_errors),
                    )
                )
            if vrep.get("distStale") is True:
                findings.append(
                    Finding(
                        gate,
                        "DIST_STALE",
                        "ERROR" if ship else "WARNING",
                        "qa/visual-report.json",
                        "distStale",
                        "starter/dist was older than the starter sources when verified; rebuild and re-run maga verify.",
                    )
                )
            if vrep.get("hudClipped") is True:
                findings.append(
                    Finding(
                        gate,
                        "HUD_CLIPPED",
                        "ERROR",
                        "qa/visual-report.json",
                        "hudClipped",
                        "Measured visual report shows a visible HUD control clipped outside the viewport.",
                    )
                )
            if vrep.get("playerOccluded") is True:
                findings.append(
                    Finding(
                        gate,
                        "PLAYER_OCCLUDED",
                        "ERROR",
                        "qa/visual-report.json",
                        "playerOccluded",
                        "Measured visual report shows UI occluding the player on title or gameplay frames.",
                    )
                )
            if isinstance(spec, dict) and isinstance(spec.get("valueTargets"), dict):
                targets = spec["valueTargets"]
                measured_player = vrep.get("playerVsGroundDeltaL")
                min_player = targets.get("playerVsGroundMinDeltaL")
                if _is_number(measured_player) and _is_number(min_player) and float(measured_player) < float(min_player):
                    findings.append(
                        Finding(
                            gate,
                            "VALUE_SEPARATION_LOW",
                            "WARNING",
                            "qa/visual-report.json",
                            "playerVsGroundDeltaL",
                            f"Measured player vs ground ΔL*={measured_player} is below target {min_player}.",
                        )
                    )

    # Opt-in Defect-First Patch Governance (`design/patch-spec.json`, active only when file exists)
    patch_path = project_dir / "design" / "patch-spec.json"
    if patch_path.exists():
        pspec = load_json_file(patch_path, findings, gate)
        if pspec is not None:
            ptype = str(pspec.get("patchType") or "").strip().upper()
            if ptype not in VALID_PATCH_TYPES:
                findings.append(
                    Finding(
                        gate,
                        "PATCH_TYPE_INVALID",
                        "ERROR",
                        "design/patch-spec.json",
                        "patchType",
                        f"patchType='{ptype}' must be one of {sorted(VALID_PATCH_TYPES)}.",
                    )
                )
            open_p0 = int(pspec.get("openP0Count", 0) or 0)
            open_p1 = int(pspec.get("openP1Count", 0) or 0)
            added_deco = int(pspec.get("addedDecorativeProps", 0) or 0)
            if (open_p0 > 0 or open_p1 > 0) and (ptype == "CONTENT" or added_deco > 0):
                findings.append(
                    Finding(
                        gate,
                        "PATCH_SPRAWL_BLOCKED",
                        "ERROR",
                        "design/patch-spec.json",
                        "openP0Count/openP1Count",
                        f"MAGA House Policy blocks CONTENT patches and decorative prop additions (+{added_deco}) while P0={open_p0}/P1={open_p1} defects remain open.",
                    )
                )
            hand_edits = pspec.get("handEditedGeneratedFiles")
            if isinstance(hand_edits, list) and len(hand_edits) > 0:
                findings.append(
                    Finding(
                        gate,
                        "PATCH_GENERATED_FILE_HAND_EDIT",
                        "ERROR",
                        "design/patch-spec.json",
                        "handEditedGeneratedFiles",
                        f"Do not hand-edit generated files ({hand_edits}); fix the generator and regenerate cleanly.",
                    )
                )

    # Measured Traversal Soak Verification (`qa/soak-report.json`)
    soak_path = project_dir / "qa" / "soak-report.json"
    if soak_path.exists():
        soak = load_json_file(soak_path, findings, gate)
        if soak is not None:
            _check_report_hash_binding(soak, "qa/soak-report.json", expected_hash, gate, ship, findings)
            missing_soak_fields = [
                k for k in ("stuckEvents", "doorwayBlockedCount", "autoRescueTriggers") if not _is_number(soak.get(k))
            ]
            if missing_soak_fields:
                findings.append(
                    Finding(
                        gate,
                        "QA_REPORT_INCOMPLETE",
                        "ERROR",
                        "qa/soak-report.json",
                        ",".join(missing_soak_fields),
                        f"qa/soak-report.json is missing required numeric fields: {missing_soak_fields} (empty stub reports cannot bypass soak gate).",
                    )
                )
            completeness = _norm_token(soak.get("dataCompleteness"))
            missing_mods = soak.get("missingDataModules")
            if completeness != "full-bundle" or (isinstance(missing_mods, list) and len(missing_mods) > 0):
                findings.append(
                    Finding(
                        gate,
                        "SOAK_MIRROR_INCOMPLETE",
                        "ERROR",
                        "qa/soak-report.json",
                        "dataCompleteness",
                        f"Soak test ran on incomplete data mirror (dataCompleteness={completeness!r}, missingDataModules={missing_mods!r}); require 'full-bundle' with 0 missing modules.",
                    )
                )
            stuck = int(soak.get("stuckEvents", 0) or 0)
            blocked = int(soak.get("doorwayBlockedCount", 0) or 0)
            rescues = int(soak.get("autoRescueTriggers", 0) or 0)
            if stuck > 0 or blocked > 0 or rescues > 0:
                findings.append(
                    Finding(
                        gate,
                        "TRAVERSAL_STUCK_FOUND",
                        "ERROR",
                        "qa/soak-report.json",
                        "stuckEvents",
                        f"Traversal soak detected defects: stuckEvents={stuck}, doorwayBlockedCount={blocked}, autoRescueTriggers={rescues} (auto-rescue is a defect, not a pass).",
                    )
                )
    elif requires_soak:
        findings.append(
            Finding(
                gate,
                "SOAK_REPORT_MISSING",
                "ERROR" if ship else "WARNING",
                "qa/soak-report.json",
                "soak",
                "Real-world OSM or landmark world requires full-bundle traversal qa/soak-report.json before --ship.",
            )
        )

    # Measured Humanoid Locomotion & Face QA (`qa/character-metrics.json`)
    char_path = project_dir / "qa" / "character-metrics.json"
    if char_path.exists():
        cmet = load_json_file(char_path, findings, gate)
        if cmet is not None:
            _check_report_hash_binding(cmet, "qa/character-metrics.json", expected_hash, gate, ship, findings)
            sev = "ERROR" if ship else "WARNING"
            gait = cmet.get("gait") if isinstance(cmet.get("gait"), dict) else None
            face = cmet.get("face") if isinstance(cmet.get("face"), dict) else None
            if not gait or not face:
                findings.append(
                    Finding(
                        gate,
                        "QA_REPORT_INCOMPLETE",
                        "ERROR",
                        "qa/character-metrics.json",
                        "gait/face",
                        "qa/character-metrics.json must include both non-empty 'gait' and 'face' metric objects (stub sign-off JSON cannot bypass character gate).",
                    )
                )
            if gait:
                gait_issues: List[str] = []
                if _is_number(gait.get("footSlideForwardMm")) and float(gait["footSlideForwardMm"]) > 10.0:
                    gait_issues.append(f"footSlideForwardMm={gait['footSlideForwardMm']} > 10")
                if _is_number(gait.get("footSlideLateralMm")) and float(gait["footSlideLateralMm"]) > 5.0:
                    gait_issues.append(f"footSlideLateralMm={gait['footSlideLateralMm']} > 5")
                if _is_number(gait.get("airtimePct")) and float(gait["airtimePct"]) > 45.0:
                    gait_issues.append(f"airtimePct={gait['airtimePct']} > 45")
                if _is_number(gait.get("pelvisBobCm")) and float(gait["pelvisBobCm"]) > 12.0:
                    gait_issues.append(f"pelvisBobCm={gait['pelvisBobCm']} > 12")
                if _is_number(gait.get("kneeAsymmetryDeg")) and float(gait["kneeAsymmetryDeg"]) > 12.0:
                    gait_issues.append(f"kneeAsymmetryDeg={gait['kneeAsymmetryDeg']} > 12")
                if gait.get("singleClockSynced") is False:
                    gait_issues.append("singleClockSynced=false")
                if gait.get("syncWithUsed") is True:
                    gait_issues.append("syncWithUsed=true (Three.js action.syncWith copies seconds, not normalized phase)")
                if gait_issues:
                    findings.append(
                        Finding(
                            gate,
                            "GAIT_METRIC_OUT_OF_RANGE",
                            sev,
                            "qa/character-metrics.json",
                            "gait",
                            "Locomotion quality out of range: " + "; ".join(gait_issues),
                        )
                    )

            if face:
                face_issues: List[str] = []
                if _norm_token(face.get("nearLodMesh")) == "lod1":
                    face_issues.append("nearLodMesh='lod1' (protect LOD0 facial geometry at near range)")
                if _is_number(face.get("faceUvTexelsPerCm")) and float(face["faceUvTexelsPerCm"]) < 12.0:
                    face_issues.append(f"faceUvTexelsPerCm={face['faceUvTexelsPerCm']} < 12")
                if face.get("computeVertexNormalsOnFace") is True:
                    face_issues.append("computeVertexNormalsOnFace=true (destroys stylized ellipsoid proxy normals)")
                if face.get("skinShaderWired") is False:
                    face_issues.append("skinShaderWired=false")
                if face_issues:
                    findings.append(
                        Finding(
                            gate,
                            "FACE_QUALITY_DEFECT",
                            sev,
                            "qa/character-metrics.json",
                            "face",
                            "Character face quality defect: " + "; ".join(face_issues),
                        )
                    )

            is_signed = signoff_approved or _norm_token(cmet.get("humanVisualSignOff")) == "approved"
            if not is_signed:
                findings.append(
                    Finding(
                        gate,
                        "HUMAN_VISUAL_SIGN_OFF_PENDING",
                        sev,
                        "qa/character-metrics.json",
                        "humanVisualSignOff",
                        "Character locomotion/face contact sheet lacks human visual sign-off (agents may never self-approve; report NOT RUN: human visual sign-off).",
                    )
                )
    elif has_humanoid_3d:
        findings.append(
            Finding(
                gate,
                "CHARACTER_METRICS_MISSING",
                "ERROR" if ship else "WARNING",
                "qa/character-metrics.json",
                "character",
                "3D humanoid character declared in asset-manifest.json requires qa/character-metrics.json before --ship.",
            )
        )
    elif ship and not signoff_approved:
        findings.append(
            Finding(
                gate,
                "HUMAN_VISUAL_SIGN_OFF_PENDING",
                "INFO",
                "qa/visual-signoff.json",
                "humanVisualSignOff",
                "NOT RUN: human visual sign-off. Automated checks do not judge how the game looks. "
                "A person can record approval in qa/visual-signoff.json.",
            )
        )


def lint_project(
    project_dir: Path,
    profile_override: Optional[str] = None,
    ship: bool = False,
) -> Dict[str, Any]:
    config_path = find_config_file(project_dir)
    report = _lint_project(project_dir, config_path, profile_override, ship)
    if config_path.name == LEGACY_CONFIG_FILE:
        # The gates speak of maga.json. Name the file this project really has.
        for item in report["findings"]:
            for key in ("file", "message"):
                item[key] = item[key].replace(CONFIG_FILE, LEGACY_CONFIG_FILE)
    return report


def _lint_project(
    project_dir: Path,
    config_path: Path,
    profile_override: Optional[str],
    ship: bool,
) -> Dict[str, Any]:
    findings: List[Finding] = []
    config = load_json_file(config_path, findings, "D:SafetyGuards")
    if config_path.name == CONFIG_FILE and (project_dir / LEGACY_CONFIG_FILE).is_file() and config_path.is_file():
        findings.append(
            Finding(
                "D:SafetyGuards",
                "CONFIG_DUPLICATE",
                "WARNING",
                CONFIG_FILE,
                "project",
                "Both maga.json and opengame.json exist. Only maga.json is used, so delete the older file.",
            )
        )
    if config is None:
        return {
            "status": "FAIL",
            "projectDir": str(project_dir.resolve()),
            "profile": profile_override or "unknown",
            "summary": {
                "critical": 0,
                "errors": sum(1 for f in findings if f.severity == "ERROR"),
                "warnings": sum(1 for f in findings if f.severity == "WARNING"),
                "infos": 0,
            },
            "findings": [asdict(f) for f in findings],
        }

    try:
        profile = resolve_profile(project_dir, config, profile_override)
    except Exception as exc:
        findings.append(Finding("Init", "PROFILE_NOT_FOUND", "CRITICAL", "maga.json", "profile", str(exc)))
        return {
            "status": "FAIL",
            "projectDir": str(project_dir.resolve()),
            "profile": str(config.get("profile", "unknown")),
            "summary": {"critical": 1, "errors": 0, "warnings": 0, "infos": 0},
            "findings": [asdict(f) for f in findings],
        }

    # Pre-scan asset IDs, humanoid 3D flag, primitive-assembly flags, and explicit soak requirement
    known_asset_ids: Set[str] = set()
    primitive_assets: List[str] = []
    has_humanoid_3d = False
    aman = _load_json_quiet(project_dir / "assets" / "asset-manifest.json") or {}
    for a in aman.get("assets", []):
        if not a.get("id"):
            continue
        aid = str(a["id"])
        known_asset_ids.add(aid)
        if _norm_token(a.get("visualTier")) == "greybox-primitive" or _norm_token(a.get("pipeline")) == "primitive-assembly":
            primitive_assets.append(aid)
        is_3d_asset = a.get("triangles", 0) > 0 or str(a.get("format", "")).lower() in (".glb", ".gltf", ".fbx")
        if is_3d_asset and (a.get("humanoid") is True or _norm_token(a.get("category")) == "humanoid"):
            has_humanoid_3d = True

    wdoc = _load_json_quiet(project_dir / "world" / "world-spec.json") or {}
    requires_soak = (
        _norm_token(config.get("worldSource")) == "realworld-osm"
        or _norm_token(wdoc.get("worldSource")) == "realworld-osm"
        or bool(wdoc.get("landmarks"))
    )

    project_hash = compute_project_content_hash(project_dir)

    def run_gate(gate: str, fn: Any, *args: Any, **kwargs: Any) -> Any:
        """A gate that cannot process malformed input is a failed gate, never a traceback or a silent skip."""
        try:
            return fn(*args, **kwargs)
        except Exception as exc:
            findings.append(
                Finding(
                    gate,
                    "SCHEMA_INVALID",
                    "ERROR",
                    "project",
                    getattr(fn, "__name__", gate),
                    f"Gate aborted on malformed input ({type(exc).__name__}: {exc}); remaining checks in this gate did not run.",
                )
            )
            return None

    run_gate("A:Asset&License", lint_gate_a_assets, project_dir, config, profile, findings, ship=ship)
    zone_ids = run_gate("B:World&Geometry", lint_gate_b_world, project_dir, profile, findings, known_asset_ids=known_asset_ids)
    run_gate("C:Quest&Softlock", lint_gate_c_quests, project_dir, zone_ids or set(), findings, ship=ship)
    run_gate("D:SafetyGuards", lint_gate_d_guards, project_dir, config, profile, findings)
    run_gate("E:Audio&Video", lint_gate_e_media, project_dir, config, profile, findings)
    run_gate("F:Fun&ViralLoop", lint_gate_f_fun, project_dir, config, profile, findings, ship=ship)
    run_gate(
        "G:Design&Visual",
        lint_gate_g_design,
        project_dir,
        config,
        profile,
        findings,
        ship=ship,
        has_humanoid_3d=has_humanoid_3d,
        requires_soak=requires_soak,
        primitive_assets=primitive_assets,
        project_hash=project_hash,
    )
    run_gate("5:MultiView&OSM&Opt", lint_gate_5_multiview_osm_opt, project_dir, config, profile, findings, ship=ship)
    run_gate("D:SafetyGuards", lint_starter_integrity, project_dir, profile, findings, ship=ship)

    critical_count = sum(1 for f in findings if f.severity == "CRITICAL")
    error_count = sum(1 for f in findings if f.severity == "ERROR")
    warning_count = sum(1 for f in findings if f.severity == "WARNING")
    status = "PASS" if (critical_count == 0 and error_count == 0) else "FAIL"

    return {
        "status": status,
        "projectDir": str(project_dir.resolve()),
        "profile": profile["id"],
        "summary": {
            "critical": critical_count,
            "errors": error_count,
            "warnings": warning_count,
            "infos": sum(1 for f in findings if f.severity == "INFO"),
        },
        "findings": [asdict(f) for f in findings],
    }


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="MAGA deterministic pre-ship linter (Gates A-G + Gate 5).")
    parser.add_argument("--project", required=True, help="Path to MAGA project directory")
    parser.add_argument("--profile", default=None, help="Optional target profile ID or path override")
    parser.add_argument("--ship", action="store_true", help="Enforce release-gate checks (escalate unverified audits & human sign-offs to ERROR)")
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    args = parser.parse_args(argv)

    report = lint_project(Path(args.project), profile_override=args.profile, ship=args.ship)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        s = report["summary"]
        print(
            f"[{report['status']}] MAGA Lint — profile={report['profile']} | "
            f"critical={s['critical']}, errors={s['errors']}, warnings={s['warnings']}"
        )
        for item in report["findings"]:
            print(
                f"  [{item['severity']}] ({item['gate']}) {item['code']} "
                f"@ {item['file']}::{item['target']} — {item['message']}"
            )
        if not report["findings"]:
            print("  All deterministic gates passed with 0 findings.")

    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
