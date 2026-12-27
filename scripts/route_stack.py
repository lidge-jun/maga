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
            f"'{genre_key}'은(는) 내장 프리셋이 없는 커스텀 장르라 일반 기본값(hub_and_spoke)을 적용했습니다. "
            f"내장 장르: {', '.join(sorted(GENRE_METADATA))}"
        )

    if target == "roblox":
        profile_id = "roblox"
        framework = "Rojo v7.8.1 + Rokit + Pesde + Lune + Asphalt + Jecs + ProfileStore + Blink (+ optional roblox-ts)"
        physics = "Roblox Physics + Workspace.AuthorityMode=Server (Prediction/Rollback) + Spatial Query (.Touched 금지)"
        narrative = "MAGA Quest DAG -> Lune Luau Data Module + ProfileStore Facts"
        rationale.append("Roblox 타깃은 내장 추천 트래픽, 무료 멀티플레이, 2026-07 정식 Server Authority 및 내장 Studio MCP(34툴)를 활용합니다.")
        warnings.append("단일 MeshPart 20,000 tris / 정점당 4본 / 2GB 모바일 클라이언트 RAM 600~800MB 상한을 엄수해야 합니다.")
        warnings.append("Roblox Cube 3D 가중치는 RAIL-MS 연구 전용이므로 상업 번들링을 금지합니다.")
    elif target == "uefn":
        profile_id = "uefn"
        framework = "Unreal Editor for Fortnite (UEFN) + Verse Creative Devices"
        physics = "Fortnite Server-Authoritative Physics & Devices"
        narrative = "MAGA Quest DAG -> Verse State Machine + Accolades/Tracker Devices"
        rationale.append("UEFN은 포트나이트 내장 추천 트래픽, 무료 글로벌 멀티플레이·크로스플레이, UE5급 비주얼과 크리에이터 페이아웃을 제공합니다.")
        warnings.append("아일랜드 전체 메모리 100,000 유닛 하드 캡(초과 시 퍼블리시 불가)과 커스텀 C++/외부 HTTP API 불가를 반드시 설계에 반영하세요.")
        warnings.append("UEFN은 LH +Z Up, 1cm 단위이므로 glTF(RH +Y Up, 1m) 인제스트 시 ×100 스케일 변환을 1회 고정하세요.")
    elif target == "miniapp":
        profile_id = "cocos-creator"
        framework = "Cocos Creator 3.8+ (TypeScript + Mini-App Subpackages)"
        physics = "Builtin AABB / Box2D (2D) or PhysX/Bullet WASM (경량 3D)"
        narrative = genre_info["narrative"]
        rationale.append("위챗·틱톡·라인·카카오·텔레그램 미니앱 및 인스턴트 게임은 초기 메인 패키지 <=4MB + 원격 Asset Bundle 분할이 표준인 Cocos Creator가 최적입니다.")
        warnings.append("미니앱 WebView 메모리(<=300MB)와 초기 메인 패키지 4MB 제한을 지키기 위해 대형 텍스처/씬은 반드시 원격 Asset Bundle로 분리하세요.")
    elif genre_key in ("visual-novel", "narrative-adventure", "dating-sim") and dimension == "2d":
        profile_id = "renpy"
        framework = "Ren'Py 8.3+ (Python 3 + .rpy Script + SDL2/WebGL)"
        physics = "None (분기 서사 상태 머신 중심)"
        narrative = genre_info["narrative"]
        rationale.append("비주얼 노벨·스토리 중심 2D 게임은 100% 텍스트 스크립트(.rpy) + 롤백/세이브 내장 + Steam/모바일/웹 동시 빌드인 Ren'Py 8이 글로벌 표준입니다.")
        warnings.append("Ren'Py 롤백 오염을 막기 위해 모든 가변 스토리 상태는 반드시 `default` 문으로 선언하세요.")
    elif target == "web-portal":
        if dimension == "2d" and not open_source_only:
            profile_id = "phaser4"
            framework = "Phaser 4 (Beam WebGL + Canvas2D; alt: PixiJS v8)"
            physics = "Phaser Arcade Physics (AABB) or Matter.js"
            rationale.append("포털 2D 배포는 SpriteGPULayer/TilemapGPULayer 단일 드로우콜과 초기 용량(<=5MB) 충족을 위해 전용 2D 프로파일인 Phaser 4가 최적입니다.")
            warnings.append("텍스처 아틀라스 패킹(<=2048px)과 iOS Safari ~300MB VRAM 상한을 지키세요.")
        elif open_source_only:
            profile_id = "defold"
            framework = "Defold 1.9+ (Lua + bob.jar Headless CLI + Poki/CrazyGames Extensions)"
            physics = "Box2D (2D 내장) / Bullet3D (3D 내장)"
            rationale.append("Unity(20~40MB)·Godot(~31MB)가 탈락하는 Poki <=5MB 포털에서, 1~2MB대 초경량 HTML5 번들과 씬 에디터를 동시에 제공하는 Defold가 최적입니다.")
            warnings.append("초기 HTML5 번들 <=5MB 유지를 위해 Basis Universal 텍스처 압축과 아틀라스 배칭을 적용하세요.")
        else:
            profile_id = "threejs-webgl"
            framework = "Three.js WebGLRenderer (or Defold / PlayCanvas 2 for editor-based portal)"
            physics = (
                "three-mesh-bvh + custom capsule/AABB (초경량)"
                if genre_info["physicsStyle"] == "light"
                else "Rapier3D WASM (Web Worker 분리 + 정적 콜라이더 청크 병합)"
            )
            rationale.append("Poki(+1MB당 2~3% 이탈, 초기 <=5MB 권장)·CrazyGames·iOS Safari 호환성 기준 WebGL2가 가장 안전합니다.")
            warnings.append("iOS Safari는 ~300MB GPU 메모리에서 예고 없이 탭을 종료하므로 KTX2 압축과 FXAA+pixelRatio 1.5~1.8 상한이 필수입니다.")
        narrative = genre_info["narrative"]
    elif target == "web":
        if dimension == "2d":
            profile_id = "phaser4"
            framework = "Phaser 4 (Beam WebGL 배터리 포함 2D) or PixiJS v8 (WebGPU 고밀도 VFX)"
            physics = "Phaser Arcade Physics / Matter.js / Rapier2D WASM"
            rationale.append("웹 2D는 3D 엔진 오버헤드 없이 단일 드로우콜 레이어와 전용 2D 스타터/예산을 제공하는 Phaser 4 프로파일이 최적입니다.")
            warnings.append("모바일 iOS VRAM(<=300MB) 방어를 위해 개별 PNG 대신 2048px 이하 스프라이트 아틀라스로 패킹하세요.")
        elif dimension == "2.5d":
            profile_id = "threejs-webgpu"
            framework = "Three.js WebGPURenderer + TSL (Orthographic/좁은 FOV) or PixiJS v8"
            physics = "three-mesh-bvh or Rapier3D WASM"
            rationale.append("진성 3D 라이팅·그림자·Z-버퍼가 필요한 2.5D는 Three.js TSL이 단일 셰이더로 WebGPU/WebGL2를 동시 지원합니다.")
        else:
            profile_id = "threejs-webgpu"
            framework = "Three.js WebGPURenderer + TSL (WebGL2 자동 폴백; UI/에디터 레이어에만 R3F 선택 결합)"
            physics = (
                "three-mesh-bvh + custom capsule/AABB"
                if genre_info["physicsStyle"] == "light"
                else "Rapier3D WASM (@dimforge/rapier3d-compat) + recast-navigation-js (빌드타임 NavMesh)"
            )
            rationale.append("3D 웹 기본 트랙은 TSL(WGSL/GLSL 단일 코드베이스) + koreauni-gta 검증 예산(3.5ms 셰이더/4MB 업로드/Arrival 스왑)을 적용합니다.")
            warnings.append("Three.js WebGPURenderer는 experimental 상태이므로 InstancedMesh/BatchedMesh 배칭과 WebGL2 폴백 별도 QA가 필수입니다.")
            warnings.append("iOS 실기기 성능 계측은 반드시 https://에서 수행하세요(http://에서는 Safari JIT 비활성화로 Rapier가 75~87배 저하).")
        narrative = genre_info["narrative"]
    elif target in ("desktop", "console"):
        if photoreal and not open_source_only and dimension == "3d":
            profile_id = "unreal5"
            framework = "Unreal Engine 5.5–5.9+ (Nanite + Lumen + World Partition)"
            physics = "Chaos Physics"
            narrative = "MAGA Quest DAG + Yarn Spinner / Gameplay Tags"
            rationale.append("포토리얼리스틱 AAA/AA 3D PC·콘솔 타깃에는 Unreal 5의 Nanite/Lumen 파이프라인이 적합합니다.")
            warnings.append("Unreal은 LH +Z Up, 1cm 단위이므로 glTF(RH +Y Up, 1m) 인제스트 시 ×100 스케일 및 축 매핑을 1회 고정하세요.")
        elif target == "console" and not open_source_only:
            profile_id = "unity6"
            framework = "Unity 6 (6.6+ URP/HDRP + Unity CLI 1.0 + Unity-MCP)"
            physics = "PhysX 5 / Unity Physics (DOTS)"
            narrative = "MAGA Quest DAG + Ink / Yarn Spinner"
            rationale.append("콘솔 동시 출시 상용 프로젝트는 Unity 6의 콘솔 인증 파이프라인과 URP가 안정적입니다.")
            warnings.append("Unity는 왼손(LH/CW) 좌표계이므로 glTFast 임포트 변환과 음수 스케일 금지를 반드시 검증하세요.")
        else:
            profile_id = "godot4"
            framework = "Godot 4.4–4.6+ (MIT, Forward+/Mobile + GdUnit4 CI)"
            physics = "Jolt Physics (Godot 4.4+ 내장)" if dimension != "2d" else "Godot 2D Physics"
            narrative = "MAGA Quest DAG + Dialogic / Godot Dialogue Manager / Ink"
            rationale.append("MIT 로열티 0%, 텍스트 .tscn/.tres 씬, --headless Docker CI 친화성 기준 데스크톱 오픈소스 1순위입니다.")
    else:  # mobile or cross-platform
        if open_source_only:
            profile_id = "godot4"
            framework = "Godot 4.4–4.6+ (MIT, Mobile Renderer + Jolt)"
            physics = "Jolt Physics" if dimension != "2d" else "Godot 2D Physics"
            narrative = "MAGA Quest DAG + Dialogic / Ink"
            rationale.append("오픈소스(MIT) 제약 하의 모바일/크로스플랫폼은 Godot 4 Mobile 렌더러가 최적입니다.")
        else:
            profile_id = "unity6"
            framework = "Unity 6 (6.6+ URP + Addressables + Unity-MCP)"
            physics = "PhysX 5" if dimension != "2d" else "Box2D (Unity Physics 2D)"
            narrative = "MAGA Quest DAG + Ink / Yarn Spinner"
            rationale.append("iOS/Android 앱스토어·PC·콘솔 크로스플랫폼 상용 배포는 Unity 6 URP 생태계가 가장 성숙합니다.")
            warnings.append("Unity 웹 빌드는 20~40MB+로 iOS Safari OOM 위험이 크므로 웹 병행 시 Three.js 타깃 분리를 검토하세요.")

    canonical_modeling, used_legacy_alias = normalize_modeling(modeling)
    modeling_backend = MODELING_TO_BACKEND[canonical_modeling]

    if used_legacy_alias:
        rationale.append(
            f"호환 매핑: --modeling {modeling} -> {canonical_modeling} "
            "(로컬 GPU가 없으면 --modeling hybrid-tripo 또는 --modeling hybrid-meshy를 선택할 수 있습니다)."
        )

    if canonical_modeling == "procedural":
        asset_pipeline = (
            "순수 코드/프로시저럴 (GPU/API 불필요): Manifold(수밀 CSG) + three-bvh-csg + "
            "Blender Python(bpy) 치수 JSON + Meshopt/KTX2"
        )
    elif canonical_modeling == "hybrid-openmodeling":
        asset_pipeline = (
            "하이브리드 openmodeling (로컬 GPU, API 비용 0원, TRELLIS.2 조건: NVIDIA >=24GB VRAM, Linux verified (official Microsoft repo; lower-VRAM/Windows ports are community/unverified)): "
            "지형·건축·실내·콜라이더=Manifold/bpy 프로시저럴 | "
            "캐릭터·크리처·히어로 프롭=openmodeling 배치 공장(TRELLIS.2 MIT + SkinTokens + 자동 LOD/KTX2/Meshopt) + fallbackProcedural"
        )
    elif canonical_modeling == "hybrid-tripo":
        asset_pipeline = (
            "하이브리드 Tripo API (로컬 GPU 불필요, TRIPO_API_KEY): "
            "지형·건축·실내·콜라이더=Manifold/bpy 프로시저럴 | "
            "캐릭터·크리처·히어로 프롭=Tripo API + 필수 자동 후처리(weld->decimate/LOD->xatlas->KTX2->Meshopt) + fallbackProcedural"
        )
        warnings.append(
            "Tripo 원본 과폴리곤 방어 필수: 동일 상자 146만 tris 실측 사례 존재. "
            "postprocessed=false 원본 메시 직투입은 린터가 RAW_AI_MESH_UNPROCESSED(CRITICAL)로 차단합니다 (adapters/tripo-meshy.md 참고)."
        )
    elif canonical_modeling == "hybrid-meshy":
        asset_pipeline = (
            "하이브리드 Meshy API (로컬 GPU 불필요, MESHY_API_KEY): "
            "지형·건축·실내·콜라이더=Manifold/bpy 프로시저럴 | "
            "캐릭터·크리처·히어로 프롭=Meshy API(빠른 생성·자동 리깅) + 필수 자동 후처리(weld->decimate/LOD->xatlas->KTX2->Meshopt) + fallbackProcedural"
        )
        warnings.append(
            "Meshy 원본 메시 방어 필수: UV 패치/과폴리곤/4본 정규화 후처리 없이 "
            "postprocessed=false 원본 직투입 시 린터가 RAW_AI_MESH_UNPROCESSED(CRITICAL)로 차단합니다 (adapters/tripo-meshy.md 참고)."
        )
    else:  # manual-store
        asset_pipeline = (
            "수동 제작 · 외부 에셋 스토어: Blender 수동 제작 / Quaternius·Kenney(CC0) / Mixamo / 에셋스토어 + "
            "glTF-Transform(KTX2/Meshopt/LOD) 패킹 + fallbackProcedural"
        )

    audio_key = (audio or "hybrid-varco").strip().lower()
    if audio_key not in VALID_AUDIO:
        raise ValueError(f"Unsupported audio strategy '{audio}'. Expected one of: {', '.join(VALID_AUDIO)}")
    video_key = (video or "in-engine-cinematic").strip().lower()
    if video_key not in VALID_VIDEO:
        raise ValueError(f"Unsupported video strategy '{video}'. Expected one of: {', '.join(VALID_VIDEO)}")

    if audio_key == "procedural-audio":
        audio_pipeline = (
            "직접 작곡·프로시저럴 DSP (0원·초경량): koreauni-gta식 오프라인 TS/Python DSP 작곡 + "
            "Web Audio/Tone.js/Strudel + ZZFX + LUFS/seam/스펙트로그램 자동 QA"
        )
    elif audio_key == "hybrid-varco":
        audio_pipeline = (
            "하이브리드 NC AI VARCO Sound (VARCO_API_KEY) + 프로시저럴 폴백: "
            "멀티트랙 BGM·SFX·앰비언스·크리처 보이스 + Loop/Variation API + FFmpeg loudnorm OGG 후처리"
        )
    elif audio_key == "local-acestep":
        audio_pipeline = (
            "로컬 GPU 오픈소스 BGM (예: ACE-Step 계열 MIT — 실행 시점 최신 모델 검색) + 프로시저럴/VARCO SFX + "
            "FFmpeg loudnorm(-16 LUFS) gapless OGG 후처리"
        )
    elif audio_key == "cloud-audio-api":
        audio_pipeline = (
            "상용 오디오 서비스 (GPU 불필요, 실행 시점 최신 모델 검색: Suno 유료 BGM · ElevenLabs · Fish Audio · Grok TTS) + "
            "FFmpeg loudnorm OGG 후처리 (무료 티어·Udio 상업 금지)"
        )
    elif audio_key == "open-discovery":
        audio_pipeline = (
            "최신 오픈소스 자유 검색·채택 (실행 시점 GitHub/HuggingFace 검색 — 예: ACE-Step·Qwen-TTS·CosyVoice·Fish Audio 오픈 계열 등) + "
            "라이선스·매출캡 검증 + FFmpeg loudnorm OGG 후처리"
        )
    else:
        audio_pipeline = "수동 DAW / CC0 팩 (Kenney·OpenGameArt·Freesound CC0) + FMOD/Wwise + FFmpeg loudnorm"

    if video_key == "in-engine-cinematic":
        video_pipeline = "엔진 내 리얼타임 컷신 (추가 용량 0MB, 다국어 자막·60fps 실시간 연출) + 트레일러는 엔진 캡처/Remotion/FFmpeg"
    elif video_key == "procedural-video":
        video_pipeline = "코드 기반 트레일러·모션: Remotion + 엔진 60fps 캡처(또는 Playwright 드래프트) + FFmpeg H.264/VP9"
    elif video_key == "ai-video-hybrid":
        video_pipeline = (
            "기존 이미지 기반 i2v 하이브리드 (실행 시점 최신 모델 검색: Higgsfield · Google Flow · Grok · 중국 Kling/Seedance · Runway) + FFmpeg 압축 "
            "(웹/포털 초기 번들 포함 금지, 원격 스트리밍 전용)"
        )
    elif video_key == "open-discovery":
        video_pipeline = (
            "최신 오픈소스 비디오 모델 자유 검색·채택 (예: Wan · LTX-Video 계열 등 실행 시점 최신 오픈 가중치) + "
            "라이선스 검증 + FFmpeg H.264 faststart 압축"
        )
    else:
        video_pipeline = "수동 영상 제작 (Blender Sequencer / After Effects / DaVinci Resolve) + FFmpeg H.264 faststart"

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
            "비서사·바이럴 메커닉 우선 (references/13-viral-fun-and-idea-to-playable.md): "
            "Toy-First 그레이박스(1~2입력·눈에 보이는 손실·10~20초 에스컬레이션·1초 미만 즉시 재도전·결과 공유 카드·일일 시드/URL 고스트) -> "
            "Quest DAG 강제 해제(mode='mechanics-only'), viralLoop.ts + Gate F 자동 검증."
        )
    elif resolved_fun_mode == "narrative-quest":
        fun_loop_guidance = (
            "시나리오·Quest DAG 중심: Macro Quest DAG + 전역 Facts DB + Micro 대사(Ink/Yarn/Ren'Py) + Gate C 소프트락 증명."
        )
    else:
        fun_loop_guidance = (
            "하이브리드 재미: 30초 촉각 마이크로 루프 + 에스컬레이션/클립성 + 중장기 Quest DAG/진행 루프 병행."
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
                    "Phaser 4는 TypeScript 코드-퍼스트 + Poki <=5MB 초경량 2D 웹에 최적입니다. "
                    "씬 에디터와 1~2MB HTML5+모바일 동시 빌드가 필요하면 Defold, Steam 네이티브 2D 중심이면 Godot 4가 유리합니다."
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
                    "Defold는 1~2MB대 초경량 HTML5 빌드와 씬 에디터·Poki/CrazyGames SDK를 동시에 제공합니다. "
                    "TypeScript/AI 웹 코드 중심이면 Three.js/Phaser 4, 대형 3D 네이티브는 Godot 4/Unity 6가 적합합니다."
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
                    "Cocos Creator는 위챗·틱톡·라인·카카오·텔레그램 미니앱의 <=4MB 메인 패키지+서브패키지 분할에 업계 표준입니다. "
                    "에디터 없이 초경량 웹링크만 배포할 때는 Phaser 4/Three.js WebGL이 더 단순합니다."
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
                    "Ren'Py 8은 100% 텍스트 스크립트(.rpy)와 롤백·세이브·다국어 내장으로 비주얼 노벨 제작 속도가 압도적입니다. "
                    "실시간 액션·물리 탐험이 섞인 RPG는 Godot 4 + Ink/Dialogic이 적합합니다."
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
                    "WebGL2는 99%+ 지원·iPhone 첫 프레임 0.5~3.3초·Poki <=5MB 이탈 최소화에 유리하고, "
                    "WebGPU(지원율 85~90%, iPhone 첫 프레임 6.9~13.5초)는 TSL 단일 셰이더·컴퓨트 셰이더·대형 오픈월드에 유리합니다. "
                    "에디터 기반 1~2MB 포털 빌드가 필요하면 Defold도 강력한 대안입니다."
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
                    "Roblox는 Rojo/Lune/Studio MCP(34툴) 기반 AI·CI 자동화와 방대한 저연령/캐주얼 트래픽이 최강이고, "
                    "UEFN(Verse)은 UE5급 고품질 그래픽과 포트나이트 크로스플레이 트래픽이 강점이지만 100k 메모리 캡 및 닫힌 CLI 제약이 있습니다."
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
                    "Unity 6는 모바일 앱스토어·광고/IAP SDK·콘솔 인증·에셋스토어에서 1순위이나 웹 배포(20~40MB+ OOM)·헤드리스 CI에 불리합니다. "
                    "Godot 4는 MIT 로열티 0%·--headless CI 최강, Unreal 5는 Nanite/Lumen 포토리얼 AAA 전용입니다."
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
                "5대 정식 모델링 백엔드: procedural(GPU/API 불필요·초경량) | "
                "hybrid-openmodeling(로컬 GPU·API 0원·TRELLIS.2 MIT 자동 패킹, NVIDIA >=24GB VRAM, Linux verified (official Microsoft repo; lower-VRAM/Windows ports are community/unverified)) | "
                "hybrid-tripo(GPU 불필요·Tripo API·후처리 필수) | "
                "hybrid-meshy(GPU 불필요·Meshy API·리깅/후처리 필수) | "
                "manual-store(Blender/Quaternius CC0/Mixamo). "
                "Hunyuan3D(KR/EU/UK 제외) 및 Cube 3D(RAIL-MS 연구 전용)는 상업 차단."
            ),
        }
    )

    choice_tradeoffs.append(
        {
            "axis": "Audio / BGM / Voice Strategy",
            "chosen": audio_key,
            "alternative": "open-discovery / procedural-audio / local-acestep / cloud-audio-api" if audio_key == "hybrid-varco" else "open-discovery / hybrid-varco / procedural-audio",
            "tradeoff": (
                "버전·도구·실행 경로 고정 없이 실행 시점 각 계열의 가장 최신 모델과 최신 오픈소스(open-discovery: ACE-Step·Qwen-TTS·CosyVoice·Fish Audio 등)를 검색해 사용. "
                "procedural-audio(koreauni-gta식 AI 직접 작곡·DSP) | hybrid-varco(NC AI VARCO Sound 유료 상업 영구권) | "
                "local-acestep(MIT 로컬 무료 BGM) | cloud-audio-api(Suno 유료·ElevenLabs·Grok TTS·Fish Audio 최신 모델). "
                "Meta AudioGen/MusicGen(CC-BY-NC), Udio(비상업), 무료 티어, 비상업 오픈 가중치는 상업 차단."
            ),
        }
    )

    if world_source_key == "realworld-osm":
        world_pipeline = (
            "실제 지도 기반(OSM + DEM): Overpass/OSM 도로·보도·건물 footprint·POI 추출 -> "
            "원점 로컬 미터 평면 투영 -> 4m TerrainGrid 대각선 일치 -> slopes.json 경사 평탄화(<=12%) -> "
            "보도 13cm 오프셋 레이캐스트 -> 건물 차도 침범 0건 & 도로 요철 <1cm 자동 감사 (adapters/realworld-osm.md)"
        )
        rationale.append(
            "실제 지도(realworld-osm) 선택: koreauni-gta 실전 파이프라인(4m 높이장 대각선 일치, slopes.json <=12%, 보도 13cm 오프셋, 건물 차도 침범 0건)을 world/world-spec.json에 자동 구성합니다."
        )
        warnings.append(
            "실제 지도 오픈월드는 128m 청크 스트리밍, Arrival 원자적 스왑, 3.5ms 셰이더 분할, 4MB/프레임 업로드 예산(Stage 5)을 반드시 유지하세요."
        )
        choice_tradeoffs.append(
            {
                "axis": "World Source (world-source)",
                "chosen": "realworld-osm",
                "alternative": "fictional-handcrafted / fictional-pcg",
                "tradeoff": (
                    "realworld-osm은 실존 도시·캠퍼스·상권의 도로·건물·고도를 1:1 미터 스케일로 자동 추출하지만 "
                    "경사 평탄화(slopes.json)와 청크 스트리밍 최적화가 필수입니다. 소규모 스테이지는 fictional-handcrafted, "
                    "무한 던전/로그라이크는 fictional-pcg가 유리합니다."
                ),
            }
        )
    elif world_source_key == "fictional-pcg":
        world_pipeline = "절차적 생성(WFC / BSP / Mission-Space Graph): 시드 기반 방/구역 연결 + 소프트락 0건 증명"
        choice_tradeoffs.append(
            {
                "axis": "World Source (world-source)",
                "chosen": "fictional-pcg",
                "alternative": "fictional-handcrafted / realworld-osm",
                "tradeoff": (
                    "fictional-pcg는 시드 기반 무한 리플레이성에 최적이지만 모듈 다양성과 Mission-Space 소프트락 검증이 필수입니다."
                ),
            }
        )
    else:
        world_pipeline = "가상 맵 수동/템플릿 제작: 기승전결 페이싱 + BotW 시선 랜드마크 배치"

    effective_multiview = bool(multiview or (dimension != "2d" and canonical_modeling.startswith("hybrid-")))
    if multiview:
        rationale.append(
            "다각도 i2i 4면 턴어라운드(--multiview) 활성화: source_photos 수집 -> transparentBackground PNG 4면(front/left/right/back, 90도·균일조명·A-포즈) -> 3D 백엔드 라우팅(references/09-multiview-reference-pipeline.md)."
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
            "qaStack": profile["recommendedQa"],
        },
        "profileSummary": {
            "coordinates": profile["coordinates"],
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
