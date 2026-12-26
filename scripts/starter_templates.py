#!/usr/bin/env python3
"""Target-specific executable starter code generators for OpenGame profiles.

Generates runnable, guardrail-prewired starter files under `<project>/starter/`
for each of the 11 OpenGame profiles:
  - threejs-webgpu
  - threejs-webgl
  - phaser4
  - defold
  - cocos-creator
  - renpy
  - roblox
  - uefn
  - godot4
  - unity6
  - unreal5
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any, Dict, List


def _slug(title: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return s or "opengame-starter"


def _pascal(title: str) -> str:
    parts = re.findall(r"[A-Za-z0-9]+", title)
    return "".join(p.capitalize() for p in parts) or "OpenGameStarter"


# ---------------------------------------------------------------------------
# Escaping helpers: titles/genres are free text, so every interpolation site must
# escape for its own target syntax (string literal, comment, markup).
# ---------------------------------------------------------------------------
def _single_line(text: str) -> str:
    """Collapse control characters and line separators so free text can never open a new source line."""
    return re.sub(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]+", " ", str(text)).strip()


def _dq(text: str) -> str:
    """Escape for a double-quoted literal (Luau, GDScript, Godot config, TOML, Python/Ren'Py)."""
    return text.replace("\\", "\\\\").replace('"', '\\"')


def _verse_str(text: str) -> str:
    """Escape for a Verse string literal, where braces start interpolation."""
    return _dq(text).replace("{", "\\{").replace("}", "\\}")


def _renpy_say(text: str) -> str:
    """Escape for Ren'Py dialogue, where [ interpolates and { opens a text tag."""
    return _dq(text).replace("[", "[[").replace("{", "{{")


def _comment(text: str) -> str:
    """Neutralize block-comment delimiters (C-style, Verse) inside generated comments."""
    return text.replace("*/", "* /").replace("/*", "/ *").replace("<#", "< #").replace("#>", "# >")


def _markup(text: str) -> str:
    """Escape for HTML/XML text nodes."""
    return html.escape(text, quote=True)


def _write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _write_json(path: Path, data: Dict[str, Any]) -> None:
    _write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def _retarget(source: str, replacements: List[tuple[str, str]]) -> str:
    """Replace profile-dependent anchors, failing loudly if a template edit removed one."""
    for old, new in replacements:
        if old not in source:
            raise ValueError(f"Starter template anchor not found: {old!r}")
        source = source.replace(old, new)
    return source


def _generate_threejs_starter(
    project_dir: Path,
    title: str,
    profile: Dict[str, Any],
    genre: str,
) -> List[str]:
    profile_id = profile["id"]
    is_webgpu = profile_id == "threejs-webgpu"
    pkg_slug = _slug(title)
    perf = profile["performanceBudget"]
    budget = profile["assetBudget"]
    max_substeps = int(perf["maxSubsteps"])
    fixed_hz = int(perf["fixedTimestepHz"])
    pixel_ratio_cap = 2.0 if is_webgpu else 1.5

    pkg_json = {
        "name": pkg_slug,
        "version": "0.1.0",
        "private": True,
        "type": "module",
        "scripts": {
            "dev": "vite",
            "build": "tsc --noEmit && vite build",
            "preview": "vite preview",
            "typecheck": "tsc --noEmit",
            "qa:smoke": "node qa/playwright-smoke.mjs",
        },
        "dependencies": {
            "three": "^0.180.0" if is_webgpu else "^0.174.0",
        },
        "devDependencies": {
            "@types/three": "^0.180.0" if is_webgpu else "^0.174.0",
            "typescript": "^5.7.0",
            "vite": "^6.2.0",
        },
    }

    tsconfig_json = {
        "compilerOptions": {
            "target": "ES2022",
            "module": "ESNext",
            "moduleResolution": "bundler",
            "strict": True,
            "noEmit": True,
            "isolatedModules": True,
            "skipLibCheck": True,
            "lib": ["ES2022", "DOM", "DOM.Iterable"],
        },
        "include": ["src"],
    }

    index_html = f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <link rel="icon" href="data:," />
    <title>{_markup(title)} — OpenGame ({profile_id})</title>
    <style>
      html, body {{
        margin: 0;
        padding: 0;
        width: 100%;
        height: 100%;
        overflow: hidden;
        background: #0d1117;
        color: #e6edf3;
        font-family: system-ui, -apple-system, BlinkMacSystemFont, sans-serif;
      }}
      #hud {{
        position: fixed;
        top: 12px;
        left: 12px;
        z-index: 10;
        padding: 10px 14px;
        border-radius: 8px;
        background: rgba(13, 17, 23, 0.78);
        border: 1px solid rgba(255, 255, 255, 0.14);
        font-size: 13px;
        line-height: 1.5;
        pointer-events: none;
      }}
      #hud strong {{ color: #79c0ff; }}
    </style>
  </head>
  <body>
    <!-- GREYBOX DEBUG HUD ONLY: replace with game-native 9-slice sprite / world-object UI before ship;
         never ship rounded SaaS modals, pill badges, segmented web toolbars, or thin web stroke icons (references/14 §2.5). -->
    <div id="hud">
      <div><strong>{_markup(title)}</strong> ({profile_id} · {_markup(genre)})</div>
      <div>WASD / Arrows: Move · Space: Jump · R: Unstuck Rescue</div>
      <div id="hud-status">Initializing renderer...</div>
    </div>
    <script type="module" src="/src/main.ts"></script>
  </body>
</html>
"""

    if is_webgpu:
        renderer_init_block = f"""interface WebGPURendererLike {{
  domElement: HTMLCanvasElement;
  setPixelRatio(v: number): void;
  setSize(w: number, h: number): void;
  render(scene: THREE.Scene, camera: THREE.Camera): void;
  init(): Promise<unknown>;
  info?: {{ render?: {{ calls?: number; triangles?: number }} }};
}}

type ActiveRenderer = THREE.WebGLRenderer | WebGPURendererLike;

async function createRenderer(): Promise<{{ renderer: ActiveRenderer; backend: 'webgpu' | 'webgl2-fallback' }}> {{
  // Feature detection only (never User-Agent sniffing)
  const nav = navigator as Navigator & {{
    gpu?: {{ requestAdapter(): Promise<unknown | null> }};
  }};
  if (nav.gpu) {{
    try {{
      const adapter = await nav.gpu.requestAdapter();
      if (adapter) {{
        const webgpuMod = await import('three/webgpu');
        const WebGPURendererCtor = (webgpuMod as unknown as {{ WebGPURenderer: new (opts: Record<string, unknown>) => WebGPURendererLike }}).WebGPURenderer;
        const renderer = new WebGPURendererCtor({{ antialias: true }});
        await renderer.init();
        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, {pixel_ratio_cap}));
        renderer.setSize(window.innerWidth, window.innerHeight);
        return {{ renderer, backend: 'webgpu' }};
      }}
    }} catch (err) {{
      console.warn('[OpenGame] WebGPU init failed; falling back to WebGL2:', err);
    }}
  }}

  const fallback = new THREE.WebGLRenderer({{
    antialias: false,
    powerPreference: 'high-performance',
  }});
  fallback.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
  fallback.setSize(window.innerWidth, window.innerHeight);
  return {{ renderer: fallback, backend: 'webgl2-fallback' }};
}}"""
    else:
        renderer_init_block = f"""type ActiveRenderer = THREE.WebGLRenderer;

async function createRenderer(): Promise<{{ renderer: ActiveRenderer; backend: 'webgl2' }}> {{
  // Portal & iOS Safari VRAM (~300MB) guard: prefer FXAA over MSAA and clamp pixelRatio <= 1.5
  const renderer = new THREE.WebGLRenderer({{
    antialias: false,
    powerPreference: 'high-performance',
  }});
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, {pixel_ratio_cap}));
  renderer.setSize(window.innerWidth, window.innerHeight);
  return {{ renderer, backend: 'webgl2' }};
}}"""

    main_ts = f"""import * as THREE from 'three';
import {{ FIRST_DRAWS_MS, NEW_AT_ONCE, AT_ONCE, ShaderBudgetQueue }} from './runtime/shaderBudget';
import {{ CHUNK_SIZE_METERS, SEND_BYTES_PER_FRAME, ChunkStreamer }} from './runtime/chunkStreamer';
import {{ CROWD_PROMOTE_RADIUS_M, CROWD_DEMOTE_RADIUS_M, CrowdTierManager }} from './runtime/crowdTier';

/**
 * {_comment(title)} — OpenGame Starter ({profile_id})
 * Coordinates: Right-Handed, +Y Up, -Z Forward, 1 unit = 1 meter.
 * Budgets: maxAssetMb={budget['maxAssetMb']}MB, maxCharTris={budget['maxCharacterTris']}, maxRamMb={perf['maxRamMb']}MB.
 */

export const PROFILE_ID = '{profile_id}';
export const FIXED_DT = 1 / {fixed_hz};
export const MAX_FRAME_DT = 0.1; // Clamp dt <= 0.1s to prevent tunneling after tab switches
export const MAX_SUBSTEPS = {max_substeps};

// Spatial safety guardrails (aligned with world/world-spec.json)
export const KILL_PLANE_Y = -25.0;
export const BOUNDARY_HALF_EXTENT = 48.0;
export const RESCUE_OFFSET_Y = 0.6;

// Game-feel timings (seconds)
export const COYOTE_TIME = 0.12;
export const JUMP_BUFFER_TIME = 0.10;

interface GameDiagnostics {{
  profile: string;
  backend: string;
  fps: number;
  fixedTicks: number;
  rescueCount: number;
  audioState: string;
  player: {{ x: number; y: number; z: number; grounded: boolean }};
  render: {{ drawCalls: number; triangles: number }};
  optimization: {{
    chunkSizeMeters: number;
    maxShaderMsPerFrame: number;
    maxNewPipelinesPerFrame: number;
    maxConcurrentPipelines: number;
    maxUploadMbPerFrame: number;
    crowdPromoteRadiusM: number;
    crowdDemoteRadiusM: number;
    pendingShaders: number;
    activeChunks: number;
    riggedNpcs: number;
    instancedNpcs: number;
  }};
  triggerRescue: () => void;
  teleport: (x: number, y: number, z: number) => void;
}}

declare global {{
  interface Window {{
    __GAME_DIAGNOSTICS__?: GameDiagnostics;
  }}
}}

// Lazy interactive WebAudio initialization (unlock on first user gesture; never use <audio> for SFX)
let audioCtx: AudioContext | null = null;

function ensureAudioUnlocked(): void {{
  if (!audioCtx && typeof window !== 'undefined') {{
    const Ctor = window.AudioContext || (window as unknown as {{ webkitAudioContext?: typeof AudioContext }}).webkitAudioContext;
    if (Ctor) {{
      audioCtx = new Ctor({{ latencyHint: 'interactive' }});
    }}
  }}
  if (audioCtx && audioCtx.state === 'suspended') {{
    void audioCtx.resume();
  }}
}}

function playFeedbackBeep(freqHz = 440, durationSec = 0.06): void {{
  if (!audioCtx || audioCtx.state !== 'running') return;
  const now = audioCtx.currentTime;
  const osc = audioCtx.createOscillator();
  const gain = audioCtx.createGain();
  osc.type = 'triangle';
  osc.frequency.setValueAtTime(freqHz, now);
  gain.gain.setValueAtTime(0.08, now);
  gain.gain.exponentialRampToValueAtTime(0.001, now + durationSec);
  osc.connect(gain);
  gain.connect(audioCtx.destination);
  osc.start(now);
  osc.stop(now + durationSec);
}}

{renderer_init_block}

async function bootstrap(): Promise<void> {{
  const {{ renderer, backend }} = await createRenderer();
  document.body.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x101826);

  const camera = new THREE.PerspectiveCamera(60, window.innerWidth / window.innerHeight, 0.1, 400);
  camera.position.set(0, 7, 13);

  scene.add(new THREE.HemisphereLight(0xcbe8ff, 0x263238, 1.1));
  const sun = new THREE.DirectionalLight(0xffffff, 1.4);
  sun.position.set(18, 32, 14);
  scene.add(sun);

  // Fallback-first procedural arena (playable immediately with 0 external assets)
  const ground = new THREE.Mesh(
    new THREE.BoxGeometry(BOUNDARY_HALF_EXTENT * 2, 1, BOUNDARY_HALF_EXTENT * 2),
    new THREE.MeshStandardMaterial({{ color: 0x243447, roughness: 0.9 }}),
  );
  ground.position.set(0, -0.5, 0);
  scene.add(ground);

  const grid = new THREE.GridHelper(BOUNDARY_HALF_EXTENT * 2, 24, 0x4ea1ff, 0x2c3e50);
  grid.position.y = 0.01;
  scene.add(grid);

  const playerMesh = new THREE.Mesh(
    new THREE.CapsuleGeometry(0.45, 0.9, 6, 12),
    new THREE.MeshStandardMaterial({{ color: 0x58a6ff, roughness: 0.4 }}),
  );
  scene.add(playerMesh);

  // Reusable vectors (zero-GC hot loop)
  const spawnPos = new THREE.Vector3(0, 0.9, 0);
  const playerPos = spawnPos.clone();
  const lastSafePos = spawnPos.clone();
  const velocity = new THREE.Vector3();
  const moveDir = new THREE.Vector3();

  let grounded = true;
  let coyoteTimer = 0;
  let jumpBufferTimer = 0;
  let rescueCount = 0;
  let fixedTicks = 0;
  let smoothedFps = 60;

  const keys = new Set<string>();

  function rescueToSafeSpawn(): void {{
    playerPos.copy(lastSafePos);
    playerPos.y = Math.max(playerPos.y, 0.9) + RESCUE_OFFSET_Y;
    velocity.set(0, 0, 0);
    grounded = false;
    rescueCount += 1;
    playFeedbackBeep(240, 0.1);
  }}

  window.addEventListener('pointerdown', ensureAudioUnlocked, {{ passive: true }});
  window.addEventListener('keydown', (ev) => {{
    ensureAudioUnlocked();
    keys.add(ev.code);
    if (ev.code === 'Space') {{
      jumpBufferTimer = JUMP_BUFFER_TIME;
    }} else if (ev.code === 'KeyR') {{
      rescueToSafeSpawn();
    }}
  }});
  window.addEventListener('keyup', (ev) => {{
    keys.delete(ev.code);
  }});
  window.addEventListener('resize', () => {{
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(window.innerWidth, window.innerHeight);
  }});

  function stepFixed(dt: number): void {{
    fixedTicks += 1;
    moveDir.set(0, 0, 0);
    if (keys.has('KeyW') || keys.has('ArrowUp')) moveDir.z -= 1;
    if (keys.has('KeyS') || keys.has('ArrowDown')) moveDir.z += 1;
    if (keys.has('KeyA') || keys.has('ArrowLeft')) moveDir.x -= 1;
    if (keys.has('KeyD') || keys.has('ArrowRight')) moveDir.x += 1;
    if (moveDir.lengthSq() > 0) {{
      moveDir.normalize();
    }}

    const moveSpeed = 9.0;
    velocity.x = moveDir.x * moveSpeed;
    velocity.z = moveDir.z * moveSpeed;

    coyoteTimer = grounded ? COYOTE_TIME : Math.max(0, coyoteTimer - dt);
    jumpBufferTimer = Math.max(0, jumpBufferTimer - dt);

    if (jumpBufferTimer > 0 && coyoteTimer > 0) {{
      velocity.y = 8.5;
      grounded = false;
      coyoteTimer = 0;
      jumpBufferTimer = 0;
      playFeedbackBeep(520, 0.05);
    }}

    velocity.y -= 24.0 * dt;
    playerPos.addScaledVector(velocity, dt);

    // Boundary wall clamp (keeps player inside safe play space)
    playerPos.x = THREE.MathUtils.clamp(playerPos.x, -BOUNDARY_HALF_EXTENT + 1, BOUNDARY_HALF_EXTENT - 1);
    playerPos.z = THREE.MathUtils.clamp(playerPos.z, -BOUNDARY_HALF_EXTENT + 1, BOUNDARY_HALF_EXTENT - 1);

    // Ground plane contact & safe anchor recording
    if (playerPos.y <= 0.9 && velocity.y <= 0) {{
      playerPos.y = 0.9;
      velocity.y = 0;
      grounded = true;
      lastSafePos.copy(playerPos);
    }} else {{
      grounded = false;
    }}

    // Kill-plane safety invariant
    if (playerPos.y < KILL_PLANE_Y) {{
      rescueToSafeSpawn();
    }}
  }}

  const hudStatus = document.getElementById('hud-status');
  const shaderQueue = new ShaderBudgetQueue({{
    maxMsPerFrame: FIRST_DRAWS_MS,
    maxNewPerFrame: NEW_AT_ONCE,
    maxConcurrent: AT_ONCE,
  }});
  const chunkStreamer = new ChunkStreamer({{
    chunkSizeMeters: CHUNK_SIZE_METERS,
    maxUploadBytesPerFrame: SEND_BYTES_PER_FRAME,
  }});
  const crowdManager = new CrowdTierManager({{
    promoteRadiusM: CROWD_PROMOTE_RADIUS_M,
    demoteRadiusM: CROWD_DEMOTE_RADIUS_M,
    qualityTier: 'high',
  }});
  let lastTime = performance.now();
  let accumulator = 0;

  window.__GAME_DIAGNOSTICS__ = {{
    profile: PROFILE_ID,
    backend,
    fps: smoothedFps,
    fixedTicks: 0,
    rescueCount: 0,
    audioState: 'uninitialized',
    player: {{ x: playerPos.x, y: playerPos.y, z: playerPos.z, grounded }},
    render: {{ drawCalls: 0, triangles: 0 }},
    optimization: {{
      chunkSizeMeters: CHUNK_SIZE_METERS,
      maxShaderMsPerFrame: FIRST_DRAWS_MS,
      maxNewPipelinesPerFrame: NEW_AT_ONCE,
      maxConcurrentPipelines: AT_ONCE,
      maxUploadMbPerFrame: SEND_BYTES_PER_FRAME / (1024 * 1024),
      crowdPromoteRadiusM: CROWD_PROMOTE_RADIUS_M,
      crowdDemoteRadiusM: CROWD_DEMOTE_RADIUS_M,
      pendingShaders: 0,
      activeChunks: 0,
      riggedNpcs: 0,
      instancedNpcs: 0,
    }},
    triggerRescue: rescueToSafeSpawn,
    teleport: (x: number, y: number, z: number) => {{
      playerPos.set(x, y, z);
      velocity.set(0, 0, 0);
    }},
  }};

  function frame(now: number): void {{
    requestAnimationFrame(frame);
    const rawDt = (now - lastTime) / 1000;
    lastTime = now;

    if (rawDt > 0) {{
      smoothedFps = smoothedFps * 0.9 + (1 / rawDt) * 0.1;
    }}

    // Clamp frame delta to MAX_FRAME_DT (0.1s) and step fixed 60Hz loop
    const clampedDt = Math.min(Math.max(rawDt, 0), MAX_FRAME_DT);
    accumulator += clampedDt;
    let substeps = 0;
    while (accumulator >= FIXED_DT && substeps < MAX_SUBSTEPS) {{
      stepFixed(FIXED_DT);
      accumulator -= FIXED_DT;
      substeps += 1;
    }}

    playerMesh.position.copy(playerPos);
    camera.position.set(playerPos.x, playerPos.y + 6.5, playerPos.z + 12.0);
    camera.lookAt(playerPos.x, playerPos.y + 0.5, playerPos.z);

    // Stage 5 runtime budgets: shader warmup slice, chunk streaming, crowd tiering
    shaderQueue.stepFrame(document.hidden);
    chunkStreamer.updateFocus(playerPos.x, playerPos.z, velocity.x, velocity.z, document.hidden);
    crowdManager.update(camera.position.x, camera.position.z);

    renderer.render(scene, camera);

    const calls = renderer.info?.render?.calls ?? 0;
    const triangles = renderer.info?.render?.triangles ?? 0;
    const shaderStats = shaderQueue.getStats();
    const streamStats = chunkStreamer.getStats();
    const crowdStats = crowdManager.getStats();
    if (window.__GAME_DIAGNOSTICS__) {{
      window.__GAME_DIAGNOSTICS__.fps = Math.round(smoothedFps);
      window.__GAME_DIAGNOSTICS__.fixedTicks = fixedTicks;
      window.__GAME_DIAGNOSTICS__.rescueCount = rescueCount;
      window.__GAME_DIAGNOSTICS__.audioState = audioCtx ? audioCtx.state : 'uninitialized';
      window.__GAME_DIAGNOSTICS__.player.x = Number(playerPos.x.toFixed(2));
      window.__GAME_DIAGNOSTICS__.player.y = Number(playerPos.y.toFixed(2));
      window.__GAME_DIAGNOSTICS__.player.z = Number(playerPos.z.toFixed(2));
      window.__GAME_DIAGNOSTICS__.player.grounded = grounded;
      window.__GAME_DIAGNOSTICS__.render.drawCalls = calls;
      window.__GAME_DIAGNOSTICS__.render.triangles = triangles;
      window.__GAME_DIAGNOSTICS__.optimization.pendingShaders = shaderStats.queued + shaderStats.inFlight;
      window.__GAME_DIAGNOSTICS__.optimization.activeChunks = streamStats.activeChunks;
      window.__GAME_DIAGNOSTICS__.optimization.riggedNpcs = crowdStats.rigged;
      window.__GAME_DIAGNOSTICS__.optimization.instancedNpcs = crowdStats.instanced;
    }}

    if (hudStatus) {{
      hudStatus.textContent =
        `Backend: ${{backend}} | FPS: ${{Math.round(smoothedFps)}} | ` +
        `Pos: (${{playerPos.x.toFixed(1)}}, ${{playerPos.y.toFixed(1)}}, ${{playerPos.z.toFixed(1)}}) | ` +
        `Rescues: ${{rescueCount}}`;
    }}
  }}

  requestAnimationFrame(frame);
}}

void bootstrap();
"""

    shader_budget_ts = """/**
 * OpenGame Stage 5 Runtime Module — 3.5ms/Frame Shader Warmup Queue & Pipeline Cache
 * Ported & generalized from koreauni-gta (src/render/compile.ts).
 *
 * Prevents 300-1,500ms first-draw shader stutter spikes by:
 *  1. Capping first-draw shader work to FIRST_DRAWS_MS (3.5ms) per visible frame.
 *  2. Limiting newly dispatched GPU pipelines to NEW_AT_ONCE (2) per frame and AT_ONCE (12) in-flight.
 *  3. Prioritizing 'core' (ground/walls) over 'fine' (signs/panes/foliage).
 *  4. Retaining compiled pipeline cache entries for the lifetime of a Material across chunk unloads.
 */

export const FIRST_DRAWS_MS = 3.5;
export const HIDDEN_DRAWS_MS = 16.0;
export const LOADING_DRAWS_MS = 50.0;
export const NEW_AT_ONCE = 2;
export const HIDDEN_AT_ONCE = 6;
export const LOADING_AT_ONCE = 24;
export const AT_ONCE = 12;
export const WARM_FRAMES = 6;

export type ShaderPriority = 'core' | 'fine';

export interface ShaderWarmupTask {
  readonly id: string;
  readonly materialKey: string;
  readonly priority: ShaderPriority;
  compile: () => Promise<void> | void;
}

export interface ShaderRehearsalHandle {
  ready(): boolean;
  end(): void;
}

export interface ShaderBudgetOptions {
  maxMsPerFrame?: number;
  maxNewPerFrame?: number;
  maxConcurrent?: number;
}

export interface ShaderBudgetStats {
  queued: number;
  inFlight: number;
  compiledTotal: number;
  cachedPipelines: number;
  deferredFrames: number;
  longestFrameMs: number;
}

interface RehearsalEntry {
  readonly keys: readonly string[];
  readonly startedFrame: number;
  ended: boolean;
}

export class ShaderBudgetQueue {
  private readonly coreQueue: ShaderWarmupTask[] = [];
  private readonly fineQueue: ShaderWarmupTask[] = [];
  private readonly pipelineCache = new Map<string, { materialKey: string; compiledAtFrame: number }>();
  private readonly materialIndex = new Map<string, Set<string>>();
  private readonly inFlightKeys = new Set<string>();
  private readonly rehearsals = new Set<RehearsalEntry>();

  private readonly maxMsPerFrame: number;
  private readonly maxNewPerFrame: number;
  private readonly maxConcurrent: number;

  private frame = 0;
  private compiledTotal = 0;
  private deferredFrames = 0;
  private longestFrameMs = 0;
  private loadingCurtain = false;

  constructor(options: ShaderBudgetOptions = {}) {
    this.maxMsPerFrame = options.maxMsPerFrame ?? FIRST_DRAWS_MS;
    this.maxNewPerFrame = options.maxNewPerFrame ?? NEW_AT_ONCE;
    this.maxConcurrent = options.maxConcurrent ?? AT_ONCE;
  }

  setLoadingCurtain(active: boolean): void {
    this.loadingCurtain = active;
  }

  hasCompiled(pipelineId: string): boolean {
    return this.pipelineCache.has(pipelineId);
  }

  enqueue(task: ShaderWarmupTask): void {
    if (this.pipelineCache.has(task.id) || this.inFlightKeys.has(task.id)) {
      return;
    }
    const targetQueue = task.priority === 'core' ? this.coreQueue : this.fineQueue;
    for (let i = 0; i < targetQueue.length; i++) {
      if (targetQueue[i]!.id === task.id) return;
    }
    targetQueue.push(task);
  }

  /**
   * Rehearses a set of pipeline keys without showing the meshes until all keys
   * are compiled and WARM_FRAMES have elapsed (prevents floating signs/panes).
   */
  rehearse(pipelineKeys: readonly string[]): ShaderRehearsalHandle {
    const entry: RehearsalEntry = {
      keys: pipelineKeys,
      startedFrame: this.frame,
      ended: false,
    };
    this.rehearsals.add(entry);
    return {
      ready: (): boolean => {
        if (entry.ended) return true;
        if (this.frame - entry.startedFrame < WARM_FRAMES) return false;
        for (let i = 0; i < entry.keys.length; i++) {
          if (!this.pipelineCache.has(entry.keys[i]!)) return false;
        }
        return true;
      },
      end: (): void => {
        entry.ended = true;
        this.rehearsals.delete(entry);
      },
    };
  }

  /**
   * Retain compiled pipeline entries until the owning material is explicitly disposed,
   * preventing shader recompilation stutter when revisiting unloaded chunks.
   */
  retainMaterialPipeline(materialKey: string, pipelineId: string): void {
    this.pipelineCache.set(pipelineId, { materialKey, compiledAtFrame: this.frame });
    let bucket = this.materialIndex.get(materialKey);
    if (!bucket) {
      bucket = new Set<string>();
      this.materialIndex.set(materialKey, bucket);
    }
    bucket.add(pipelineId);
  }

  releaseMaterialPipelines(materialKey: string): void {
    const bucket = this.materialIndex.get(materialKey);
    if (!bucket) return;
    for (const id of bucket) {
      this.pipelineCache.delete(id);
    }
    this.materialIndex.delete(materialKey);
  }

  stepFrame(hidden = false): void {
    this.frame += 1;
    const msBudget = this.loadingCurtain
      ? LOADING_DRAWS_MS
      : hidden
        ? HIDDEN_DRAWS_MS
        : this.maxMsPerFrame;
    const newCap = this.loadingCurtain
      ? LOADING_AT_ONCE
      : hidden
        ? HIDDEN_AT_ONCE
        : this.maxNewPerFrame;

    const frameStart = performance.now();
    let dispatched = 0;

    while (
      dispatched < newCap &&
      this.inFlightKeys.size < this.maxConcurrent &&
      (this.coreQueue.length > 0 || this.fineQueue.length > 0)
    ) {
      const elapsed = performance.now() - frameStart;
      if (elapsed >= msBudget) {
        this.deferredFrames += 1;
        break;
      }

      const task = this.coreQueue.length > 0 ? this.coreQueue.shift()! : this.fineQueue.shift()!;
      if (this.pipelineCache.has(task.id) || this.inFlightKeys.has(task.id)) {
        continue;
      }

      dispatched += 1;
      this.inFlightKeys.add(task.id);
      const finalize = (): void => {
        this.inFlightKeys.delete(task.id);
        this.retainMaterialPipeline(task.materialKey, task.id);
        this.compiledTotal += 1;
      };

      try {
        const res = task.compile();
        if (res && typeof (res as Promise<void>).then === 'function') {
          void (res as Promise<void>).then(finalize, () => {
            this.inFlightKeys.delete(task.id);
          });
        } else {
          finalize();
        }
      } catch {
        this.inFlightKeys.delete(task.id);
      }
    }

    const totalElapsed = performance.now() - frameStart;
    if (totalElapsed > this.longestFrameMs) {
      this.longestFrameMs = totalElapsed;
    }
  }

  getStats(): ShaderBudgetStats {
    return {
      queued: this.coreQueue.length + this.fineQueue.length,
      inFlight: this.inFlightKeys.size,
      compiledTotal: this.compiledTotal,
      cachedPipelines: this.pipelineCache.size,
      deferredFrames: this.deferredFrames,
      longestFrameMs: Number(this.longestFrameMs.toFixed(2)),
    };
  }
}
"""

    chunk_streamer_ts = """/**
 * OpenGame Stage 5 Runtime Module — 128m Chunk Streamer, 4MB/Frame Upload Budget & Atomic Arrival Swap
 * Ported & generalized from koreauni-gta (src/render/send.ts & src/city/module.ts).
 *
 * Guarantees:
 *  1. 128m chunk streaming with velocity lookahead (1.6s ahead, capped at 36m).
 *  2. 4MB/frame GPU upload ceiling (24MB when hidden behind curtain).
 *  3. CPU BufferAttribute release via spareGeometryAttributes() right after GPU settle (halves JS heap).
 *  4. Atomic chunk swap (Arrival: sending -> rehearsing -> walls -> whole) so floating signs/panes = 0.
 */

import * as THREE from 'three';
import type { ShaderRehearsalHandle } from './shaderBudget';

export const CHUNK_SIZE_METERS = 128;
export const PRELOAD_AHEAD_SECONDS = 1.6;
export const PRELOAD_AHEAD_MAX_METERS = 36;
export const SEND_BYTES_PER_FRAME = 4 << 20; // 4 MiB per visible frame
export const SEND_BYTES_HIDDEN = 24 << 20; // 24 MiB when screen is covered/hidden
export const ARRIVAL_PATIENT_FRAMES = 900;

const SPARE_ATTRIBUTES = ['position', 'normal', 'uv', 'aTint', 'aWear', 'aLight', 'aFacade'] as const;

/**
 * Releases CPU-side TypedArrays from static BufferGeometry attributes after GPU upload
 * (skipping InstancedBufferAttribute and explicitly retained buffers).
 * Matches koreauni-gta's spare() pattern that reduced live JS heap from ~3.3GB to ~1.5GB.
 */
export function spareGeometryAttributes(
  geometry: THREE.BufferGeometry,
  keep?: ReadonlySet<THREE.BufferAttribute>,
): number {
  let freedBytes = 0;
  for (let i = 0; i < SPARE_ATTRIBUTES.length; i++) {
    const attrName = SPARE_ATTRIBUTES[i]!;
    const attr = geometry.getAttribute(attrName);
    if (
      attr instanceof THREE.BufferAttribute &&
      !(attr instanceof THREE.InstancedBufferAttribute) &&
      (!keep || !keep.has(attr)) &&
      attr.array.byteLength > 0
    ) {
      freedBytes += attr.array.byteLength;
      const TypedArrayCtor = attr.array.constructor as new (len: number) => THREE.TypedArray;
      attr.array = new TypedArrayCtor(0);
    }
  }
  return freedBytes;
}

export interface StreamingFocus {
  x: number;
  z: number;
  chunkX: number;
  chunkZ: number;
}

/**
 * Velocity-based streaming lookahead (1.6s ahead, clamped to 36m) without allocations.
 */
export function predictStreamingFocus(
  x: number,
  z: number,
  vx: number,
  vz: number,
  chunkSizeMeters = CHUNK_SIZE_METERS,
  out: StreamingFocus = { x: 0, z: 0, chunkX: 0, chunkZ: 0 },
): StreamingFocus {
  let dx = vx * PRELOAD_AHEAD_SECONDS;
  let dz = vz * PRELOAD_AHEAD_SECONDS;
  const dist = Math.hypot(dx, dz);
  if (dist > PRELOAD_AHEAD_MAX_METERS && dist > 0) {
    const scale = PRELOAD_AHEAD_MAX_METERS / dist;
    dx *= scale;
    dz *= scale;
  }
  out.x = x + dx;
  out.z = z + dz;
  out.chunkX = Math.floor(out.x / chunkSizeMeters);
  out.chunkZ = Math.floor(out.z / chunkSizeMeters);
  return out;
}

export interface UploadBufferItem {
  readonly id: string;
  readonly bytes: number;
  upload: () => void;
}

export interface ArrivalPiece {
  warm(): void;
  ready(): void;
}

export type ArrivalState = 'sending' | 'rehearsing' | 'walls' | 'whole';

export interface ArrivalSpec<P extends ArrivalPiece> {
  readonly core: readonly P[];
  readonly fine: readonly P[];
  readonly coreBuffers: readonly UploadBufferItem[];
  readonly fineBuffers: readonly UploadBufferItem[];
  readonly geometriesToSpare?: readonly THREE.BufferGeometry[];
  readonly work: (() => void)[];
}

/**
 * Atomic Chunk Arrival state machine:
 * Ground & walls ('core') upload and rehearse before details ('fine').
 * Nothing becomes visible until core is ready, preventing floating signs/windows.
 */
export class ChunkArrival<P extends ArrivalPiece> {
  state: ArrivalState = 'sending';
  private readonly spec: ArrivalSpec<P>;
  private readonly rehearseFn: (pieces: readonly P[], coreFirst: boolean) => ShaderRehearsalHandle;
  private coreIdx = 0;
  private fineIdx = 0;
  private coreGate: ShaderRehearsalHandle | null = null;
  private fineGate: ShaderRehearsalHandle | null = null;
  private frames = 0;
  private settled = false;

  constructor(
    spec: ArrivalSpec<P>,
    rehearseFn: (pieces: readonly P[], coreFirst: boolean) => ShaderRehearsalHandle,
  ) {
    this.spec = spec;
    this.rehearseFn = rehearseFn;
  }

  stepUpload(budgetBytesRef: { remaining: number }): boolean {
    if (this.state !== 'sending') return false;

    while (this.coreIdx < this.spec.coreBuffers.length && budgetBytesRef.remaining > 0) {
      const item = this.spec.coreBuffers[this.coreIdx++]!;
      item.upload();
      budgetBytesRef.remaining -= item.bytes;
    }
    if (this.coreIdx < this.spec.coreBuffers.length) return false;

    while (this.fineIdx < this.spec.fineBuffers.length && budgetBytesRef.remaining > 0) {
      const item = this.spec.fineBuffers[this.fineIdx++]!;
      item.upload();
      budgetBytesRef.remaining -= item.bytes;
    }
    if (this.fineIdx < this.spec.fineBuffers.length) return false;

    if (this.spec.work.length > 0) {
      const job = this.spec.work.shift()!;
      job();
      return true;
    }

    for (let i = 0; i < this.spec.core.length; i++) this.spec.core[i]!.warm();
    for (let i = 0; i < this.spec.fine.length; i++) this.spec.fine[i]!.warm();
    this.coreGate = this.rehearseFn(this.spec.core, true);
    this.fineGate = this.rehearseFn(this.spec.fine, false);
    this.state = 'rehearsing';
    return false;
  }

  advance(maySwap = true): boolean {
    if (!maySwap || this.state === 'sending' || this.state === 'whole') return false;
    this.frames += 1;
    const fineReady = this.fineGate ? this.fineGate.ready() : true;

    if (this.state === 'rehearsing') {
      const coreReady = this.coreGate ? this.coreGate.ready() : true;
      if (!coreReady || (!fineReady && this.frames <= ARRIVAL_PATIENT_FRAMES)) {
        return false;
      }
      this.coreGate?.end();
      for (let i = 0; i < this.spec.core.length; i++) this.spec.core[i]!.ready();
      for (let i = 0; i < this.spec.fine.length; i++) this.spec.fine[i]!.ready();
      if (!fineReady) {
        this.state = 'walls';
        return true;
      }
    } else if (!fineReady) {
      return false;
    }

    this.fineGate?.end();
    this.state = 'whole';
    if (!this.settled && this.spec.geometriesToSpare) {
      for (let i = 0; i < this.spec.geometriesToSpare.length; i++) {
        spareGeometryAttributes(this.spec.geometriesToSpare[i]!);
      }
      this.settled = true;
    }
    return true;
  }

  get shown(): readonly P[] {
    if (this.state === 'whole') return [...this.spec.core, ...this.spec.fine];
    if (this.state === 'walls') return this.spec.core;
    return [];
  }

  drop(): void {
    if (this.state === 'whole') return;
    this.coreGate?.end();
    this.fineGate?.end();
  }
}

export interface ChunkStreamerOptions {
  chunkSizeMeters?: number;
  maxUploadBytesPerFrame?: number;
  activeRadiusChunks?: number;
}

export interface ChunkStreamerStats {
  focusChunkX: number;
  focusChunkZ: number;
  activeChunks: number;
  pendingArrivals: number;
  lastFrameRemainingBytes: number;
}

export class ChunkStreamer {
  private readonly chunkSizeMeters: number;
  private readonly maxUploadBytesPerFrame: number;
  private readonly activeRadiusChunks: number;
  private readonly activeKeys = new Set<string>();
  private readonly arrivals = new Map<string, ChunkArrival<ArrivalPiece>>();
  private readonly focus: StreamingFocus = { x: 0, z: 0, chunkX: 0, chunkZ: 0 };
  private readonly budgetRef = { remaining: SEND_BYTES_PER_FRAME };

  constructor(options: ChunkStreamerOptions = {}) {
    this.chunkSizeMeters = options.chunkSizeMeters ?? CHUNK_SIZE_METERS;
    this.maxUploadBytesPerFrame = options.maxUploadBytesPerFrame ?? SEND_BYTES_PER_FRAME;
    this.activeRadiusChunks = options.activeRadiusChunks ?? 1;
  }

  registerArrival(key: string, arrival: ChunkArrival<ArrivalPiece>): void {
    const existing = this.arrivals.get(key);
    if (existing) existing.drop();
    this.arrivals.set(key, arrival);
  }

  updateFocus(x: number, z: number, vx: number, vz: number, hidden = false): void {
    this.budgetRef.remaining = hidden ? SEND_BYTES_HIDDEN : this.maxUploadBytesPerFrame;
    predictStreamingFocus(x, z, vx, vz, this.chunkSizeMeters, this.focus);

    // Maintain 3x3 (or (2R+1)^2) streaming window around predicted focus chunk
    const r = this.activeRadiusChunks;
    this.activeKeys.clear();
    for (let dz = -r; dz <= r; dz++) {
      for (let dx = -r; dx <= r; dx++) {
        this.activeKeys.add(`${this.focus.chunkX + dx},${this.focus.chunkZ + dz}`);
      }
    }

    for (const [key, arrival] of this.arrivals) {
      if (!this.activeKeys.has(key)) {
        arrival.drop();
        this.arrivals.delete(key);
        continue;
      }
      if (arrival.state === 'sending' && this.budgetRef.remaining > 0) {
        arrival.stepUpload(this.budgetRef);
      }
      arrival.advance(true);
    }
  }

  getStats(): ChunkStreamerStats {
    let pending = 0;
    for (const arrival of this.arrivals.values()) {
      if (arrival.state !== 'whole') pending += 1;
    }
    return {
      focusChunkX: this.focus.chunkX,
      focusChunkZ: this.focus.chunkZ,
      activeChunks: this.activeKeys.size,
      pendingArrivals: pending,
      lastFrameRemainingBytes: Math.max(0, this.budgetRef.remaining),
    };
  }
}
"""

    crowd_tier_ts = """/**
 * OpenGame Stage 5 Runtime Module — 2-Tier Crowd Hysteresis & Rigged NPC Slot Manager
 * Ported & generalized from koreauni-gta (src/actors/crowd.ts & src/actors/npc_cast.ts).
 *
 * Strategy:
 *  - Distant crowd (up to hundreds of agents): 1-draw-call InstancedMesh sampling baked pose DataTexture (VAT).
 *  - Close-range NPCs: promoted to full 3D rigged SkinnedMesh slots within 28m, demoted past 31m (3m hysteresis).
 *  - Caps simultaneous rigged NPCs by quality tier (low: 8, medium: 16, high/ultra: 24) and max 2 promotions/frame.
 */

export const CROWD_PROMOTE_RADIUS_M = 28;
export const CROWD_DEMOTE_RADIUS_M = 31;
export const CROWD_MAX_DRAW_M = 260;
export const CROWD_SHADOW_CUTOFF_M = 55;
export const MAX_PROMOTES_PER_FRAME = 2;

export const PROP_LOD_NEAR_HYSTERESIS_M: readonly [number, number] = [14, 20];
export const PROP_LOD_FAR_HYSTERESIS_M: readonly [number, number] = [85, 135];

export type QualityTier = 'low' | 'medium' | 'high' | 'ultra';
export type CrowdTierState = 'culled' | 'instanced' | 'rigged';

export const MAX_RIGGED_SLOTS_BY_TIER: Readonly<Record<QualityTier, number>> = {
  low: 8,
  medium: 16,
  high: 24,
  ultra: 24,
};

export interface CrowdAgentRecord {
  readonly id: string;
  x: number;
  z: number;
  tier: CrowdTierState;
  riggedSlot: number; // -1 when not assigned a 3D rigged slot
  castsShadow: boolean;
}

export interface CrowdTierOptions {
  promoteRadiusM?: number;
  demoteRadiusM?: number;
  maxDrawM?: number;
  qualityTier?: QualityTier;
}

export interface CrowdTierStats {
  total: number;
  instanced: number;
  rigged: number;
  culled: number;
  promotions: number;
  demotions: number;
}

/**
 * Pure hysteresis tier selector: promotes to 'rigged' <= promoteM, demotes > demoteM.
 */
export function selectHysteresisTier(
  distanceM: number,
  current: CrowdTierState,
  promoteM = CROWD_PROMOTE_RADIUS_M,
  demoteM = CROWD_DEMOTE_RADIUS_M,
  maxDrawM = CROWD_MAX_DRAW_M,
): CrowdTierState {
  if (distanceM > maxDrawM) return 'culled';
  if (current === 'rigged') {
    return distanceM > demoteM ? 'instanced' : 'rigged';
  }
  return distanceM <= promoteM ? 'rigged' : 'instanced';
}

export class CrowdTierManager {
  private readonly promoteRadiusM: number;
  private readonly demoteRadiusM: number;
  private readonly maxDrawM: number;
  private readonly maxRiggedSlots: number;
  private readonly agents: CrowdAgentRecord[] = [];
  private readonly freeRiggedSlots: number[] = [];

  private readonly stats: CrowdTierStats = {
    total: 0,
    instanced: 0,
    rigged: 0,
    culled: 0,
    promotions: 0,
    demotions: 0,
  };

  constructor(options: CrowdTierOptions = {}) {
    this.promoteRadiusM = options.promoteRadiusM ?? CROWD_PROMOTE_RADIUS_M;
    this.demoteRadiusM = Math.max(this.promoteRadiusM + 1, options.demoteRadiusM ?? CROWD_DEMOTE_RADIUS_M);
    this.maxDrawM = options.maxDrawM ?? CROWD_MAX_DRAW_M;
    const tier = options.qualityTier ?? 'high';
    this.maxRiggedSlots = MAX_RIGGED_SLOTS_BY_TIER[tier];
    for (let i = this.maxRiggedSlots - 1; i >= 0; i--) {
      this.freeRiggedSlots.push(i);
    }
  }

  registerAgent(id: string, x: number, z: number): CrowdAgentRecord {
    const rec: CrowdAgentRecord = {
      id,
      x,
      z,
      tier: 'instanced',
      riggedSlot: -1,
      castsShadow: false,
    };
    this.agents.push(rec);
    return rec;
  }

  /**
   * Zero-allocation per-frame tier update (promotes <= 28m, demotes > 31m, caps 2 promotions/frame).
   */
  update(cameraX: number, cameraZ: number): void {
    let instanced = 0;
    let rigged = 0;
    let culled = 0;
    let promotedThisFrame = 0;

    // Pass 1: demote agents that moved beyond demoteRadiusM (31m) to free slots first
    for (let i = 0; i < this.agents.length; i++) {
      const agent = this.agents[i]!;
      const dist = Math.hypot(agent.x - cameraX, agent.z - cameraZ);
      agent.castsShadow = dist < CROWD_SHADOW_CUTOFF_M;
      const desired = selectHysteresisTier(dist, agent.tier, this.promoteRadiusM, this.demoteRadiusM, this.maxDrawM);

      if (agent.tier === 'rigged' && desired !== 'rigged') {
        if (agent.riggedSlot >= 0) {
          this.freeRiggedSlots.push(agent.riggedSlot);
          agent.riggedSlot = -1;
        }
        agent.tier = desired;
        this.stats.demotions += 1;
      } else if (agent.tier !== 'rigged' && desired === 'culled') {
        agent.tier = 'culled';
      } else if (agent.tier === 'culled' && desired !== 'culled') {
        agent.tier = 'instanced';
      }
    }

    // Pass 2: promote nearby agents within promoteRadiusM (28m) up to slot & per-frame limits
    for (let i = 0; i < this.agents.length; i++) {
      const agent = this.agents[i]!;
      if (agent.tier === 'instanced') {
        const dist = Math.hypot(agent.x - cameraX, agent.z - cameraZ);
        if (
          dist <= this.promoteRadiusM &&
          promotedThisFrame < MAX_PROMOTES_PER_FRAME &&
          this.freeRiggedSlots.length > 0
        ) {
          agent.riggedSlot = this.freeRiggedSlots.pop()!;
          agent.tier = 'rigged';
          promotedThisFrame += 1;
          this.stats.promotions += 1;
        }
      }

      if (agent.tier === 'rigged') rigged += 1;
      else if (agent.tier === 'instanced') instanced += 1;
      else culled += 1;
    }

    this.stats.total = this.agents.length;
    this.stats.instanced = instanced;
    this.stats.rigged = rigged;
    this.stats.culled = culled;
  }

  getStats(): Readonly<CrowdTierStats> {
    return this.stats;
  }
}
"""

    # The runtime modules are authored with the WebGPU budgets; retarget them to the active profile
    # so starter constants, world-spec streaming budgets and profiles/*.json always agree.
    shader_ms = float(perf["maxShaderMsPerFrame"])
    new_pipelines = int(perf["maxNewPipelinesPerFrame"])
    chunk_meters = int(perf["recommendedChunkMeters"])
    upload_mb = float(perf["maxUploadMbPerFrame"])
    shader_budget_ts = _retarget(
        shader_budget_ts,
        [
            ("FIRST_DRAWS_MS = 3.5;", f"FIRST_DRAWS_MS = {shader_ms:g};"),
            ("NEW_AT_ONCE = 2;", f"NEW_AT_ONCE = {new_pipelines};"),
            ("3.5ms/Frame Shader", f"{shader_ms:g}ms/Frame Shader"),
            ("FIRST_DRAWS_MS (3.5ms)", f"FIRST_DRAWS_MS ({shader_ms:g}ms)"),
            ("NEW_AT_ONCE (2)", f"NEW_AT_ONCE ({new_pipelines})"),
        ],
    )
    chunk_streamer_ts = _retarget(
        chunk_streamer_ts,
        [
            ("CHUNK_SIZE_METERS = 128;", f"CHUNK_SIZE_METERS = {chunk_meters};"),
            (
                "SEND_BYTES_PER_FRAME = 4 << 20; // 4 MiB per visible frame",
                f"SEND_BYTES_PER_FRAME = {int(upload_mb * (1 << 20))}; // {upload_mb:g} MiB per visible frame",
            ),
            ("128m Chunk Streamer, 4MB/Frame", f"{chunk_meters}m Chunk Streamer, {upload_mb:g}MB/Frame"),
            ("1. 128m chunk streaming", f"1. {chunk_meters}m chunk streaming"),
            ("2. 4MB/frame GPU upload", f"2. {upload_mb:g}MB/frame GPU upload"),
        ],
    )

    playwright_smoke_mjs = f"""#!/usr/bin/env node
/**
 * OpenGame Stage 5 Automated Runtime QA Harness ({profile_id})
 * Ported & generalized from koreauni-gta (tools/qa/play.mjs).
 *
 * Verifies:
 *  1. Boot & zero console/page errors (?test=1&seed=1234).
 *  2. Frame rate, JS heap cap, and longtask (>100ms) ceiling.
 *  3. Normal locomotion invariant: rescued == 0 (no unintended fall-through).
 *  4. Kill-plane safety invariant: forced out-of-bounds triggers unstuck rescue cleanly.
 *
 * Usage:
 *   node qa/playwright-smoke.mjs [--url http://127.0.0.1:5173] [--seed 1234] [--webgl-fallback]
 */

import {{ writeFileSync }} from 'node:fs';
import {{ parseArgs }} from 'node:util';

let chromium;
try {{
  ({{ chromium }} = await import('playwright'));
}} catch {{
  console.error(
    '[OpenGame] Optional package "playwright" is not installed in this starter.\\n' +
    'Use the zero-dependency CDP verifier instead:\\n' +
    '  opengame verify --project .. --ship\\n' +
    'Or install Playwright if you need custom browser scripts: npm i -D playwright'
  );
  process.exit(3);
}}

const {{ values }} = parseArgs({{
  options: {{
    url: {{ type: 'string', default: 'http://127.0.0.1:5173' }},
    seed: {{ type: 'string', default: '1234' }},
    out: {{ type: 'string', default: 'qa-report.json' }},
    'max-heap-mb': {{ type: 'string', default: '{int(perf["maxRamMb"])}' }},
    'max-long-tasks': {{ type: 'string', default: '3' }},
    'webgl-fallback': {{ type: 'boolean', default: {'false' if is_webgpu else 'true'} }},
  }},
}});

const targetUrl = `${{values.url}}/?test=1&seed=${{values.seed}}`;
const maxHeapMb = Number(values['max-heap-mb']);
const maxLongTasks = Number(values['max-long-tasks']);

const launchArgs = [
  '--ignore-gpu-blocklist',
  '--disable-background-timer-throttling',
  '--disable-renderer-backgrounding',
];
if (values['webgl-fallback']) {{
  launchArgs.push('--disable-webgpu');
}} else {{
  launchArgs.push('--enable-unsafe-webgpu');
}}

const errors = [];
const checks = [];
let failed = false;

const check = (name, ok, detail = '') => {{
  checks.push({{ name, ok: Boolean(ok), detail }});
  console.log(`${{ok ? 'PASS' : 'FAIL'}} [${{name}}] ${{typeof detail === 'string' ? detail : JSON.stringify(detail)}}`);
  if (!ok) failed = true;
}};

const browser = await chromium.launch({{ headless: true, args: launchArgs }});
try {{
  const page = await browser.newPage({{ viewport: {{ width: 1280, height: 720 }}, deviceScaleFactor: 1 }});
  page.on('console', (msg) => {{
    if (msg.type() === 'error') errors.push(`[console.error] ${{msg.text()}}`);
  }});
  page.on('pageerror', (err) => errors.push(`[pageerror] ${{err.message}}`));

  // Observe main-thread long tasks (>100ms) from initial navigation
  await page.addInitScript(() => {{
    window.__OG_LONGTASKS__ = [];
    if (typeof PerformanceObserver !== 'undefined') {{
      try {{
        const obs = new PerformanceObserver((list) => {{
          for (const entry of list.getEntries()) {{
            if (entry.duration >= 100) {{
              window.__OG_LONGTASKS__.push(Math.round(entry.duration));
            }}
          }}
        }});
        obs.observe({{ type: 'longtask', buffered: true }});
      }} catch {{
        // Browser build without longtask observer support
      }}
    }}
  }});

  await page.goto(targetUrl, {{ waitUntil: 'domcontentloaded', timeout: 30000 }});
  await page.waitForFunction(() => Boolean(window.__GAME_DIAGNOSTICS__), null, {{ timeout: 15000 }});

  // Exercise WASD movement & jump for ~1.2s
  await page.keyboard.down('KeyW');
  await page.waitForTimeout(600);
  await page.keyboard.press('Space');
  await page.waitForTimeout(600);
  await page.keyboard.up('KeyW');

  const normalSnap = await page.evaluate(() => {{
    const d = window.__GAME_DIAGNOSTICS__;
    const mem = performance.memory ? Math.round(performance.memory.usedJSHeapSize / (1024 * 1024)) : null;
    const longTasks = Array.isArray(window.__OG_LONGTASKS__) ? window.__OG_LONGTASKS__ : [];
    return {{
      profile: d.profile,
      backend: d.backend,
      fps: d.fps,
      fixedTicks: d.fixedTicks,
      rescueCount: d.rescueCount,
      player: d.player,
      render: d.render,
      optimization: d.optimization,
      jsHeapMb: mem,
      longTasks,
    }};
  }});

  check('boot_and_ticks', normalSnap.fixedTicks > 10, {{ backend: normalSnap.backend, fixedTicks: normalSnap.fixedTicks }});
  check('normal_play_rescued_zero', normalSnap.rescueCount === 0, {{ rescued: normalSnap.rescueCount }});
  check('long_tasks_within_budget', normalSnap.longTasks.length <= maxLongTasks, {{
    count: normalSnap.longTasks.length,
    durationsMs: normalSnap.longTasks,
    budget: maxLongTasks,
  }});
  if (normalSnap.jsHeapMb !== null) {{
    check('heap_within_budget', normalSnap.jsHeapMb <= maxHeapMb, {{
      jsHeapMb: normalSnap.jsHeapMb,
      maxHeapMb,
    }});
  }}

  // Verify kill-plane rescue invariant by teleporting below kill plane
  await page.evaluate(() => window.__GAME_DIAGNOSTICS__.teleport(0, -40, 0));
  await page.waitForTimeout(250);
  const afterFall = await page.evaluate(() => ({{
    rescueCount: window.__GAME_DIAGNOSTICS__.rescueCount,
    playerY: window.__GAME_DIAGNOSTICS__.player.y,
  }}));
  check('kill_plane_rescue_works', afterFall.rescueCount >= 1 && afterFall.playerY > -5, afterFall);
  check('zero_runtime_errors', errors.length === 0, errors);

  writeFileSync(
    values.out,
    JSON.stringify({{ status: failed ? 'FAIL' : 'PASS', url: targetUrl, normalSnap, afterFall, checks, errors }}, null, 2),
  );
}} finally {{
  await browser.close();
}}

process.exit(failed ? 1 : 0);
"""

    starter_dir = project_dir / "starter"
    _write_json(starter_dir / "package.json", pkg_json)
    _write_text(starter_dir / "index.html", index_html)
    _write_json(starter_dir / "tsconfig.json", tsconfig_json)
    _write_text(starter_dir / "src" / "main.ts", main_ts)
    _write_text(starter_dir / "src" / "runtime" / "shaderBudget.ts", shader_budget_ts)
    _write_text(starter_dir / "src" / "runtime" / "chunkStreamer.ts", chunk_streamer_ts)
    _write_text(starter_dir / "src" / "runtime" / "crowdTier.ts", crowd_tier_ts)
    _write_text(starter_dir / "qa" / "playwright-smoke.mjs", playwright_smoke_mjs)

    return [
        "starter/package.json",
        "starter/index.html",
        "starter/tsconfig.json",
        "starter/src/main.ts",
        "starter/src/runtime/shaderBudget.ts",
        "starter/src/runtime/chunkStreamer.ts",
        "starter/src/runtime/crowdTier.ts",
        "starter/qa/playwright-smoke.mjs",
    ]


def _generate_roblox_starter(
    project_dir: Path,
    title: str,
    profile: Dict[str, Any],
    genre: str,
) -> List[str]:
    slug = _slug(title)
    rojo_project = {
        "name": _pascal(title),
        "tree": {
            "$className": "DataModel",
            "ReplicatedStorage": {
                "Shared": {
                    "$path": "src/shared",
                }
            },
            "ServerScriptService": {
                "Server": {
                    "$path": "src/server",
                }
            },
            "StarterPlayer": {
                "StarterPlayerScripts": {
                    "Client": {
                        "$path": "src/client",
                    }
                }
            },
        },
    }

    rokit_toml = """# Rokit toolchain manifest for OpenGame Roblox starter
[tools]
rojo = "rojo-rbx/rojo@7.8.1"
lune = "lune-org/lune@0.11.2"
pesde = "pesde-pkg/pesde@0.7.6"
selene = "Kampfkarren/selene@0.28.0"
stylua = "JohnnyMorganz/StyLua@2.0.2"
"""

    pesde_toml = f"""name = "opengame/{slug}"
version = "0.1.0"
description = "OpenGame Roblox Server-Authoritative Starter ({_dq(genre)})"
license = "MIT"

[target]
environment = "roblox"

[dependencies]
# Recommended 2026 Roblox production stack (pin versions via `pesde add`):
# jecs = {{ name = "ukendio/jecs", version = "^0.9.0" }}
# profilestore = {{ name = "lm-loleris/profilestore", version = "^1.0.0" }}
# blink = {{ name = "1axen/blink", version = "^0.17.0" }}
"""

    constants_luau = f"""--!strict
-- {_comment(title)} — Shared Constants (OpenGame Roblox Profile)
-- Coordinates: Right-Handed, +Y Up, -Z Forward, 1 stud = 0.28m.

local Constants = table.freeze({{
    GAME_TITLE = "{_dq(title)}",
    GENRE = "{_dq(genre)}",

    -- Unit conversion (glTF 1m <-> Roblox studs)
    STUD_TO_METER = 0.28,
    METER_TO_STUD = 1 / 0.28,

    -- Hard Roblox asset & client memory caps (2GB mobile Error 292 prevention)
    MAX_MESHPART_TRIS = 20000,
    MAX_BONES_PER_VERTEX = 4,
    TARGET_RAM_MB = 600,
    HARD_RAM_CAP_MB = 800,
    MAX_UNRELIABLE_BYTES = 1000,

    -- Simulation & spatial safety invariants
    FIXED_DT = 1 / 60,
    KILL_PLANE_Y_STUDS = -90,
    RESCUE_OFFSET_Y_STUDS = 4,
    REMOTE_RATE_LIMIT_PER_SEC = 12,

    -- Game feel (seconds)
    COYOTE_TIME = 0.12,
    JUMP_BUFFER_TIME = 0.10,
    DEFAULT_HITSTOP = 0.06,
}})

return Constants
"""

    server_luau = f"""--!strict
-- {_comment(title)} — Server-Authoritative Entry Point (OpenGame Roblox Profile)
-- Security Invariants:
--   1. Server Authority: never trust client damage, currency, or teleport coordinates.
--   2. ProfileStore Session Locking: prevent item duplication across server hops.
--   3. ProcessReceipt Idempotency: purchases stay NotProcessedYet until grant + ledger are persisted.
--   4. Remote Rate Limiting: drop excess action intents per player.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local MarketplaceService = game:GetService("MarketplaceService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Constants = require(Shared:WaitForChild("Constants"))

type PlayerSession = {{
    userId: number,
    lastSafeCFrame: CFrame,
    actionTimestamps: {{ number }},
}}

local sessions: {{ [number]: PlayerSession }} = {{}}

-- Honest guard status: these stay NOT_WIRED until the matching TODO below is implemented.
-- "opengame lint --ship" fails while RECEIPT_PIPELINE_WIRED is false.
local RECEIPT_PIPELINE_WIRED = false
local GUARD_STATUS = table.freeze({{
    server_authority = "ACTIVE",
    remote_rate_limit = "HELPER_ONLY (call checkRateLimit in each RemoteEvent handler)",
    datastore_session_lock = "NOT_WIRED (ProfileStore session required)",
    process_receipt_idempotency = if RECEIPT_PIPELINE_WIRED then "ACTIVE" else "NOT_WIRED (purchases stay NotProcessedYet)",
}})

local function checkRateLimit(session: PlayerSession, nowSec: number): boolean
    local recent: {{ number }} = {{}}
    for _, ts in ipairs(session.actionTimestamps) do
        if nowSec - ts < 1.0 then
            table.insert(recent, ts)
        end
    end
    if #recent >= Constants.REMOTE_RATE_LIMIT_PER_SEC then
        session.actionTimestamps = recent
        return false
    end
    table.insert(recent, nowSec)
    session.actionTimestamps = recent
    return true
end

-- Boundary stub: replace with ProfileStore:StartSessionAsync(key, ...) in production
local function startPlayerSession(player: Player): PlayerSession
    local session: PlayerSession = {{
        userId = player.UserId,
        lastSafeCFrame = CFrame.new(0, 6, 0),
        actionTimestamps = {{}},
    }}
    sessions[player.UserId] = session
    return session
end

local function endPlayerSession(player: Player): ()
    -- Boundary stub: release ProfileStore session lock cleanly on PlayerRemoving
    sessions[player.UserId] = nil
end

-- TODO(before selling developer products), all inside ONE persisted ProfileStore/DataStore update:
--   1. If receiptInfo.PurchaseId is already in the saved ledger, return true (already granted).
--   2. Apply the product grant for receiptInfo.ProductId to the saved player data.
--   3. Append PurchaseId to the saved ledger and confirm the save succeeded, then return true.
-- Never return true from in-memory state: a server crash would take Robux without delivering the item.
local function grantAndPersistReceipt(_session: PlayerSession, _receiptInfo: any): boolean
    return false
end

-- Fail-closed: Roblox keeps retrying (and eventually refunds) receipts that stay NotProcessedYet.
MarketplaceService.ProcessReceipt = function(receiptInfo)
    if not RECEIPT_PIPELINE_WIRED then
        warn("[OpenGame:Server] ProcessReceipt is not wired; purchase left as NotProcessedYet")
        return Enum.ProductPurchaseDecision.NotProcessedYet
    end

    local session = sessions[receiptInfo.PlayerId]
    if session and grantAndPersistReceipt(session, receiptInfo) then
        return Enum.ProductPurchaseDecision.PurchaseGranted
    end
    return Enum.ProductPurchaseDecision.NotProcessedYet
end

-- Server-side kill-plane & unstuck safety loop
local function monitorCharacter(player: Player, character: Model): ()
    local hrp = character:WaitForChild("HumanoidRootPart", 10) :: BasePart?
    local humanoid = character:WaitForChild("Humanoid", 10) :: Humanoid?
    if not hrp or not humanoid then
        return
    end

    task.spawn(function()
        while character.Parent and humanoid.Health > 0 do
            local session = sessions[player.UserId]
            if session then
                if humanoid.FloorMaterial ~= Enum.Material.Air and hrp.Position.Y > Constants.KILL_PLANE_Y_STUDS + 10 then
                    session.lastSafeCFrame = hrp.CFrame
                elseif hrp.Position.Y < Constants.KILL_PLANE_Y_STUDS then
                    hrp.CFrame = session.lastSafeCFrame + Vector3.new(0, Constants.RESCUE_OFFSET_Y_STUDS, 0)
                    hrp.AssemblyLinearVelocity = Vector3.zero
                end
            end
            task.wait(0.2)
        end
    end)
end

Players.PlayerAdded:Connect(function(player: Player)
    startPlayerSession(player)
    player.CharacterAdded:Connect(function(character: Model)
        monitorCharacter(player, character)
    end)
end)

Players.PlayerRemoving:Connect(endPlayerSession)

-- Expose checkRateLimit reference for Blink / RemoteEvent handlers
local _ = checkRateLimit
print(string.format("[OpenGame:Server] %s ready (target RAM <= %dMB)", Constants.GAME_TITLE, Constants.TARGET_RAM_MB))
for guardName, status in pairs(GUARD_STATUS) do
    print(string.format("[OpenGame:Server] guard %s: %s", guardName, status))
end
"""

    client_luau = f"""--!strict
-- {_comment(title)} — Client Local Prediction & Game-Feel Controller (OpenGame Roblox Profile)
-- Responsibilities:
--   - Capture player intent with coyote time & jump/action input buffering
--   - Render immediate hitstop & Trauma^2 camera shake feedback locally
--   - Send validated intent packets to Server (never authoritatively mutate HP/currency)

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Constants = require(Shared:WaitForChild("Constants"))

local hitstopRemaining = 0.0
local cameraTrauma = 0.0
local actionBufferRemaining = 0.0

local function triggerHitFeedback(hitstopSec: number?, traumaAmount: number?): ()
    hitstopRemaining = math.max(hitstopRemaining, hitstopSec or Constants.DEFAULT_HITSTOP)
    cameraTrauma = math.clamp(cameraTrauma + (traumaAmount or 0.35), 0, 1)
end

UserInputService.InputBegan:Connect(function(input: InputObject, gameProcessed: boolean)
    if gameProcessed then
        return
    end
    if input.UserInputType == Enum.UserInputType.MouseButton1 or input.KeyCode == Enum.KeyCode.F then
        -- Buffer combat/interact intent; dispatch to server Blink/RemoteEvent handler
        actionBufferRemaining = Constants.JUMP_BUFFER_TIME
    end
end)

RunService.RenderStepped:Connect(function(rawDt: number)
    local dt = math.min(rawDt, 0.1)
    if hitstopRemaining > 0 then
        hitstopRemaining = math.max(0, hitstopRemaining - dt)
    end
    if actionBufferRemaining > 0 then
        actionBufferRemaining = math.max(0, actionBufferRemaining - dt)
    end
    if cameraTrauma > 0 then
        cameraTrauma = math.max(0, cameraTrauma - dt * 1.8)
        local _shakeIntensity = cameraTrauma * cameraTrauma -- Trauma^2 curve
    end
end)

local _ = triggerHitFeedback
print(string.format("[OpenGame:Client] %s client ready (1 stud = %.2fm)", Constants.GAME_TITLE, Constants.STUD_TO_METER))
"""

    starter_dir = project_dir / "starter"
    _write_json(starter_dir / "default.project.json", rojo_project)
    _write_text(starter_dir / "rokit.toml", rokit_toml)
    _write_text(starter_dir / "pesde.toml", pesde_toml)
    _write_text(starter_dir / "src" / "shared" / "Constants.luau", constants_luau)
    _write_text(starter_dir / "src" / "server" / "init.server.luau", server_luau)
    _write_text(starter_dir / "src" / "client" / "init.client.luau", client_luau)

    return [
        "starter/default.project.json",
        "starter/rokit.toml",
        "starter/pesde.toml",
        "starter/src/shared/Constants.luau",
        "starter/src/server/init.server.luau",
        "starter/src/client/init.client.luau",
    ]


def _generate_godot4_starter(
    project_dir: Path,
    title: str,
    profile: Dict[str, Any],
    genre: str,
    dimension: str = "3d",
) -> List[str]:
    is_2d = str(dimension or "3d").lower() == "2d"
    project_godot = f"""; Engine configuration file (OpenGame Godot 4.4+ Starter — {'2D' if is_2d else '3D'})
; Coordinates: {'2D Screen (+X Right, +Y Down, 64px = 1m)' if is_2d else 'Right-Handed, +Y Up, -Z Forward, 1 unit = 1 meter'}.
; Switch rendering_method to "gl_compatibility" for WebGL2/low-end mobile builds.

config_version=5

[application]

config/name="{_dq(title)}"
config/description="OpenGame Godot 4 {'2D' if is_2d else '3D'} starter ({_dq(genre)})"
run/main_scene="res://scenes/main.tscn"
config/features=PackedStringArray("4.4", "Forward Plus")

[physics]

common/physics_ticks_per_second=60
common/max_physics_steps_per_frame=8
3d/physics_engine="Jolt Physics"

[rendering]

renderer/rendering_method="forward_plus"
renderer/rendering_method.mobile="mobile"
renderer/rendering_method.web="gl_compatibility"
"""

    if is_2d:
        main_tscn = """[gd_scene load_steps=4 format=3]

[ext_resource type="Script" path="res://scripts/player_controller.gd" id="1_player"]

[sub_resource type="RectangleShape2D" id="RectangleShape2D_floor"]
size = Vector2(1920, 64)

[sub_resource type="RectangleShape2D" id="RectangleShape2D_player"]
size = Vector2(44, 64)

[node name="Main" type="Node2D"]

[node name="Floor" type="StaticBody2D" parent="."]
position = Vector2(0, 260)

[node name="CollisionShape2D" type="CollisionShape2D" parent="Floor"]
shape = SubResource("RectangleShape2D_floor")

[node name="Player" type="CharacterBody2D" parent="."]
position = Vector2(0, 140)
script = ExtResource("1_player")

[node name="CollisionShape2D" type="CollisionShape2D" parent="Player"]
shape = SubResource("RectangleShape2D_player")

[node name="Camera2D" type="Camera2D" parent="Player"]
"""

        player_gd = f"""extends CharacterBody2D
## {_comment(title)} — OpenGame Godot 4.4+ Fixed-Tick 2D Player Controller
## Includes coyote time, jump input buffering, boundary clamp, and kill-plane unstuck rescue.

const MOVE_SPEED: float = 340.0
const JUMP_VELOCITY: float = -540.0
const GRAVITY: float = 1350.0

const COYOTE_TIME: float = 0.12
const JUMP_BUFFER_TIME: float = 0.10
const KILL_PLANE_Y: float = 960.0
const BOUNDARY_HALF_EXTENT: float = 920.0
const RESCUE_OFFSET_Y: float = -48.0

var _coyote_timer: float = 0.0
var _jump_buffer_timer: float = 0.0
var _last_safe_pos: Vector2 = Vector2(0.0, 140.0)
var rescue_count: int = 0


func _ready() -> void:
\t_last_safe_pos = global_position


func rescue_to_safe_position() -> void:
\tglobal_position = _last_safe_pos + Vector2(0.0, RESCUE_OFFSET_Y)
\tvelocity = Vector2.ZERO
\trescue_count += 1


func _physics_process(delta: float) -> void:
\tvar dt: float = minf(delta, 0.1)

\tif is_on_floor():
\t\t_coyote_timer = COYOTE_TIME
\t\t_last_safe_pos = global_position
\telse:
\t\t_coyote_timer = maxf(0.0, _coyote_timer - dt)
\t\tvelocity.y += GRAVITY * dt

\tif Input.is_action_just_pressed("ui_accept"):
\t\t_jump_buffer_timer = JUMP_BUFFER_TIME
\telse:
\t\t_jump_buffer_timer = maxf(0.0, _jump_buffer_timer - dt)

\tif _jump_buffer_timer > 0.0 and _coyote_timer > 0.0:
\t\tvelocity.y = JUMP_VELOCITY
\t\t_coyote_timer = 0.0
\t\t_jump_buffer_timer = 0.0

\tvar axis_x: float = Input.get_axis("ui_left", "ui_right")
\tvelocity.x = axis_x * MOVE_SPEED

\tmove_and_slide()

\t# Boundary clamp & kill-plane safety recovery (+Y is down in 2D)
\tglobal_position.x = clampf(global_position.x, -BOUNDARY_HALF_EXTENT, BOUNDARY_HALF_EXTENT)
\tif global_position.y > KILL_PLANE_Y or Input.is_key_pressed(KEY_R):
\t\trescue_to_safe_position()
"""

        starter_dir = project_dir / "starter"
        _write_text(starter_dir / "project.godot", project_godot)
        _write_text(starter_dir / "scenes" / "main.tscn", main_tscn)
        _write_text(starter_dir / "scripts" / "player_controller.gd", player_gd)

        return [
            "starter/project.godot",
            "starter/scenes/main.tscn",
            "starter/scripts/player_controller.gd",
        ]

    main_tscn = """[gd_scene load_steps=5 format=3]

[ext_resource type="Script" path="res://scripts/player_controller.gd" id="1_player"]

[sub_resource type="BoxShape3D" id="BoxShape3D_floor"]
size = Vector3(96, 1, 96)

[sub_resource type="BoxMesh" id="BoxMesh_floor"]
size = Vector3(96, 1, 96)

[sub_resource type="CapsuleShape3D" id="CapsuleShape3D_player"]
radius = 0.45
height = 1.8

[node name="Main" type="Node3D"]

[node name="DirectionalLight3D" type="DirectionalLight3D" parent="."]
transform = Transform3D(0.866, -0.353, 0.353, 0, 0.707, 0.707, -0.5, -0.612, 0.612, 0, 20, 0)

[node name="Floor" type="StaticBody3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, -0.5, 0)

[node name="CollisionShape3D" type="CollisionShape3D" parent="Floor"]
shape = SubResource("BoxShape3D_floor")

[node name="MeshInstance3D" type="MeshInstance3D" parent="Floor"]
mesh = SubResource("BoxMesh_floor")

[node name="Player" type="CharacterBody3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.2, 0)
script = ExtResource("1_player")

[node name="CollisionShape3D" type="CollisionShape3D" parent="Player"]
shape = SubResource("CapsuleShape3D_player")

[node name="Camera3D" type="Camera3D" parent="Player"]
transform = Transform3D(1, 0, 0, 0, 0.906, 0.422, 0, -0.422, 0.906, 0, 5.5, 10.5)
"""

    player_gd = f"""extends CharacterBody3D
## {_comment(title)} — OpenGame Godot 4.4+ Fixed-Tick Player Controller
## Includes coyote time, jump input buffering, slope clamp, and kill-plane unstuck rescue.

const MOVE_SPEED: float = 8.5
const JUMP_VELOCITY: float = 8.2
const GRAVITY: float = 24.0

const COYOTE_TIME: float = 0.12
const JUMP_BUFFER_TIME: float = 0.10
const KILL_PLANE_Y: float = -25.0
const BOUNDARY_HALF_EXTENT: float = 47.0
const RESCUE_OFFSET_Y: float = 0.6

var _coyote_timer: float = 0.0
var _jump_buffer_timer: float = 0.0
var _last_safe_pos: Vector3 = Vector3(0.0, 1.2, 0.0)
var rescue_count: int = 0


func _ready() -> void:
\tfloor_max_angle = deg_to_rad(40.0)
\t_last_safe_pos = global_position


func rescue_to_safe_position() -> void:
\tglobal_position = _last_safe_pos + Vector3(0.0, RESCUE_OFFSET_Y, 0.0)
\tvelocity = Vector3.ZERO
\trescue_count += 1


func _physics_process(delta: float) -> void:
\tvar dt: float = minf(delta, 0.1)

\tif is_on_floor():
\t\t_coyote_timer = COYOTE_TIME
\t\t_last_safe_pos = global_position
\telse:
\t\t_coyote_timer = maxf(0.0, _coyote_timer - dt)
\t\tvelocity.y -= GRAVITY * dt

\tif Input.is_action_just_pressed("ui_accept"):
\t\t_jump_buffer_timer = JUMP_BUFFER_TIME
\telse:
\t\t_jump_buffer_timer = maxf(0.0, _jump_buffer_timer - dt)

\tif _jump_buffer_timer > 0.0 and _coyote_timer > 0.0:
\t\tvelocity.y = JUMP_VELOCITY
\t\t_coyote_timer = 0.0
\t\t_jump_buffer_timer = 0.0

\tvar input_vec: Vector2 = Input.get_vector("ui_left", "ui_right", "ui_up", "ui_down")
\tvar direction: Vector3 = Vector3(input_vec.x, 0.0, input_vec.y).normalized()
\tvelocity.x = direction.x * MOVE_SPEED
\tvelocity.z = direction.z * MOVE_SPEED

\tmove_and_slide()

\t# Boundary clamp & kill-plane safety recovery
\tglobal_position.x = clampf(global_position.x, -BOUNDARY_HALF_EXTENT, BOUNDARY_HALF_EXTENT)
\tglobal_position.z = clampf(global_position.z, -BOUNDARY_HALF_EXTENT, BOUNDARY_HALF_EXTENT)

\tif global_position.y < KILL_PLANE_Y or Input.is_key_pressed(KEY_R):
\t\trescue_to_safe_position()
"""

    starter_dir = project_dir / "starter"
    _write_text(starter_dir / "project.godot", project_godot)
    _write_text(starter_dir / "scenes" / "main.tscn", main_tscn)
    _write_text(starter_dir / "scripts" / "player_controller.gd", player_gd)

    return [
        "starter/project.godot",
        "starter/scenes/main.tscn",
        "starter/scripts/player_controller.gd",
    ]


def _generate_unity6_starter(
    project_dir: Path,
    title: str,
    profile: Dict[str, Any],
    genre: str,
) -> List[str]:
    perf = profile["performanceBudget"]
    budget = profile["assetBudget"]

    bootstrap_cs = f"""using UnityEngine;

namespace OpenGameStarter
{{
    /// <summary>
    /// {_markup(title)} — OpenGame Unity 6 Bootstrap & Guardrail Component.
    /// Coordinates: Left-Handed, +Y Up, +Z Forward, 1 unit = 1 meter (glTFast RH->LH convert on import).
    /// </summary>
    public sealed class OpenGameBootstrap : MonoBehaviour
    {{
        // Fixed simulation & budget constants aligned with profiles/unity6.json
        public const float FixedDtSeconds = 1f / {int(perf['fixedTimestepHz'])}f;
        public const float MaxDeltaTimeSeconds = 0.1f;
        public const int MaxCharacterTris = {int(budget['maxCharacterTris'])};
        public const int MaxPropTris = {int(budget['maxPropTris'])};
        public const int MaxRamMb = {int(perf['maxRamMb'])};

        // Game-feel & spatial safety invariants
        public const float CoyoteTimeSeconds = 0.12f;
        public const float JumpBufferSeconds = 0.10f;
        public const float KillPlaneY = -25.0f;
        public const float RescueOffsetY = 0.6f;

        [SerializeField] private Transform playerTransform;
        private Vector3 _lastSafePosition = new Vector3(0f, 1.0f, 0f);
        public int RescueCount {{ get; private set; }}

        private void Awake()
        {{
            Time.fixedDeltaTime = FixedDtSeconds;
            Time.maximumDeltaTime = MaxDeltaTimeSeconds;
            Application.targetFrameRate = {int(perf['targetFps'])};
            if (playerTransform != null)
            {{
                _lastSafePosition = playerTransform.position;
            }}
        }}

        public void RecordSafeGroundPosition(Vector3 worldPos)
        {{
            if (worldPos.y > KillPlaneY + 5f)
            {{
                _lastSafePosition = worldPos;
            }}
        }}

        public void RescueToLastSafePosition()
        {{
            if (playerTransform == null) return;
            playerTransform.position = _lastSafePosition + Vector3.up * RescueOffsetY;
            if (playerTransform.TryGetComponent<Rigidbody>(out var rb))
            {{
                rb.linearVelocity = Vector3.zero;
                rb.angularVelocity = Vector3.zero;
            }}
            RescueCount += 1;
        }}

        private void FixedUpdate()
        {{
            if (playerTransform != null && playerTransform.position.y < KillPlaneY)
            {{
                RescueToLastSafePosition();
            }}
        }}
    }}
}}
"""

    unity_profile_json = {
        "schemaVersion": "1.0.0",
        "title": title,
        "genre": genre,
        "profileId": "unity6",
        "renderPipeline": "URP",
        "coordinates": profile["coordinates"],
        "assetBudget": {
            "maxAssetMb": budget["maxAssetMb"],
            "maxCharacterTris": budget["maxCharacterTris"],
            "maxPropTris": budget["maxPropTris"],
            "maxTexturePx": budget["maxTexturePx"],
            "maxSkinningBonesPerVertex": budget["maxSkinningBonesPerVertex"],
        },
        "performanceBudget": perf,
        "requiredSafetyGuards": profile["requiredSafetyGuards"],
        "importPolicy": {
            "gltfImporter": "glTFast",
            "disallowNegativeScale": True,
            "convertRightToLeftHandedOnImportOnce": True,
        },
    }

    starter_dir = project_dir / "starter"
    _write_text(starter_dir / "Assets" / "Scripts" / "OpenGameBootstrap.cs", bootstrap_cs)
    _write_json(starter_dir / "ProjectSettings" / "OpenGameProfile.json", unity_profile_json)

    return [
        "starter/Assets/Scripts/OpenGameBootstrap.cs",
        "starter/ProjectSettings/OpenGameProfile.json",
    ]


def _generate_unreal5_starter(
    project_dir: Path,
    title: str,
    profile: Dict[str, Any],
    genre: str,
) -> List[str]:
    perf = profile["performanceBudget"]
    budget = profile["assetBudget"]

    unreal_profile_json = {
        "schemaVersion": "1.0.0",
        "title": title,
        "genre": genre,
        "profileId": "unreal5",
        "renderer": "Nanite + Lumen",
        "coordinates": profile["coordinates"],
        "assetBudget": {
            "maxAssetMb": budget["maxAssetMb"],
            "maxCharacterTris": budget["maxCharacterTris"],
            "maxPropTris": budget["maxPropTris"],
            "maxTexturePx": budget["maxTexturePx"],
            "maxSkinningBonesPerVertex": budget["maxSkinningBonesPerVertex"],
        },
        "performanceBudget": perf,
        "requiredSafetyGuards": profile["requiredSafetyGuards"],
        "importPolicy": {
            "pipeline": "Interchange/glTF",
            "scaleMetersToCm": 100.0,
            "disallowNegativeScale": True,
        },
    }

    constants_h = f"""#pragma once

/**
 * {_comment(title)} — OpenGame Unreal Engine 5 Constants & Guardrail Header
 *
 * Coordinate System: Left-Handed, +Z Up, +X Forward, 1 Unreal Unit = 1 cm (0.01 m).
 * Ingest Policy: Convert glTF (RH +Y Up, 1m) -> UE5 (LH +Z Up, 1cm) ONCE at Interchange import.
 */

namespace OpenGame
{{
    // Unit conversions (1 cm = 0.01 m; 1 m = 100 cm)
    inline constexpr float CM_TO_METER = 0.01f;
    inline constexpr float METER_TO_CM = 100.0f;

    // Simulation & frame delta safety
    inline constexpr float FIXED_DT_SECONDS = 1.0f / {int(perf['fixedTimestepHz'])}.0f;
    inline constexpr float MAX_FRAME_DT_SECONDS = 0.1f;

    // Spatial guardrails (in centimeters)
    inline constexpr float KILL_PLANE_Z_CM = -2500.0f;      // -25m
    inline constexpr float RESCUE_OFFSET_Z_CM = 60.0f;      // +0.6m
    inline constexpr float RECOMMENDED_CHUNK_CM = {int(perf['recommendedChunkMeters']) * 100}.0f;

    // Game-feel timings (seconds)
    inline constexpr float COYOTE_TIME_SECONDS = 0.12f;
    inline constexpr float JUMP_BUFFER_SECONDS = 0.10f;

    // Asset & memory budgets aligned with profiles/unreal5.json
    inline constexpr int MAX_CHARACTER_TRIS = {int(budget['maxCharacterTris'])};
    inline constexpr int MAX_PROP_TRIS = {int(budget['maxPropTris'])};
    inline constexpr int MAX_TEXTURE_PX = {int(budget['maxTexturePx'])};
    inline constexpr int MAX_RAM_MB = {int(perf['maxRamMb'])};

    inline constexpr float MetersToUnrealCm(float Meters)
    {{
        return Meters * METER_TO_CM;
    }}

    inline constexpr float UnrealCmToMeters(float Centimeters)
    {{
        return Centimeters * CM_TO_METER;
    }}
}}
"""

    starter_dir = project_dir / "starter"
    _write_json(starter_dir / "Config" / "OpenGameProfile.json", unreal_profile_json)
    _write_text(starter_dir / "Source" / "OpenGameStarter" / "OpenGameConstants.h", constants_h)

    return [
        "starter/Config/OpenGameProfile.json",
        "starter/Source/OpenGameStarter/OpenGameConstants.h",
    ]


def _generate_phaser4_starter(
    project_dir: Path,
    title: str,
    profile: Dict[str, Any],
    genre: str,
) -> List[str]:
    pkg_slug = _slug(title)
    perf = profile["performanceBudget"]
    budget = profile["assetBudget"]
    fixed_hz = int(perf["fixedTimestepHz"])
    max_substeps = int(perf["maxSubsteps"])

    pkg_json = {
        "name": pkg_slug,
        "version": "0.1.0",
        "private": True,
        "type": "module",
        "scripts": {
            "dev": "vite",
            "build": "tsc --noEmit && vite build",
            "preview": "vite preview",
            "typecheck": "tsc --noEmit",
        },
        "dependencies": {
            "phaser": "^4.0.0-rc.4",
        },
        "devDependencies": {
            "typescript": "^5.7.0",
            "vite": "^6.2.0",
        },
    }

    tsconfig_json = {
        "compilerOptions": {
            "target": "ES2022",
            "module": "ESNext",
            "moduleResolution": "bundler",
            "strict": True,
            "noEmit": True,
            "isolatedModules": True,
            "skipLibCheck": True,
            "lib": ["ES2022", "DOM", "DOM.Iterable"],
        },
        "include": ["src"],
    }

    index_html = f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <link rel="icon" href="data:," />
    <title>{_markup(title)} — OpenGame (phaser4)</title>
    <style>
      html, body {{
        margin: 0;
        padding: 0;
        width: 100%;
        height: 100%;
        overflow: hidden;
        background: #0d1117;
        color: #e6edf3;
        font-family: system-ui, -apple-system, BlinkMacSystemFont, sans-serif;
      }}
      #game-root {{ width: 100%; height: 100%; }}
      #hud {{
        position: fixed;
        top: 12px;
        left: 12px;
        z-index: 10;
        padding: 10px 14px;
        border-radius: 8px;
        background: rgba(13, 17, 23, 0.78);
        border: 1px solid rgba(255, 255, 255, 0.14);
        font-size: 13px;
        line-height: 1.5;
        pointer-events: none;
      }}
      #hud strong {{ color: #79c0ff; }}
    </style>
  </head>
  <body>
    <!-- GREYBOX DEBUG HUD ONLY: replace with game-native 9-slice sprite / world-object UI before ship;
         never ship rounded SaaS modals, pill badges, segmented web toolbars, or thin web stroke icons (references/14 §2.5). -->
    <div id="hud">
      <div><strong>{_markup(title)}</strong> (phaser4 · {_markup(genre)})</div>
      <div>A/D or Arrows: Move · Space: Jump · R: Unstuck Rescue</div>
      <div id="hud-status">Initializing Phaser 4...</div>
    </div>
    <div id="game-root"></div>
    <script type="module" src="/src/main.ts"></script>
  </body>
</html>
"""

    main_ts = f"""import Phaser from 'phaser';

/**
 * {_comment(title)} — OpenGame 2D Web Starter (phaser4)
 * Coordinates: 2D Screen (+X Right, +Y Down), PPU = 64 px/m.
 * Budgets: initial <= {budget['maxInitialDownloadMb']}MB, atlas <= {budget['maxTexturePx']}px, RAM <= {perf['maxRamMb']}MB.
 */

export const PROFILE_ID = 'phaser4';
export const PIXELS_PER_METER = 64;
export const FIXED_DT = 1 / {fixed_hz};
export const MAX_FRAME_DT = 0.1; // Clamp dt <= 0.1s after tab switches
export const MAX_SUBSTEPS = {max_substeps};

// Spatial safety guardrails (2D pixels)
export const WORLD_WIDTH = 1600;
export const WORLD_HEIGHT = 720;
export const GROUND_Y = 560;
export const KILL_PLANE_Y = 920; // Below viewport floor in +Y Down screen space
export const RESCUE_OFFSET_Y = -48;

// Game-feel timings (seconds)
export const COYOTE_TIME = 0.12;
export const JUMP_BUFFER_TIME = 0.10;

interface GameDiagnostics {{
  profile: string;
  backend: string;
  fps: number;
  fixedTicks: number;
  rescueCount: number;
  audioState: string;
  player: {{ x: number; y: number; grounded: boolean }};
  triggerRescue: () => void;
}}

declare global {{
  interface Window {{
    __GAME_DIAGNOSTICS__?: GameDiagnostics;
  }}
}}

let audioCtx: AudioContext | null = null;

function ensureAudioUnlocked(): void {{
  if (!audioCtx && typeof window !== 'undefined') {{
    const Ctor = window.AudioContext || (window as unknown as {{ webkitAudioContext?: typeof AudioContext }}).webkitAudioContext;
    if (Ctor) {{
      audioCtx = new Ctor({{ latencyHint: 'interactive' }});
    }}
  }}
  if (audioCtx && audioCtx.state === 'suspended') {{
    void audioCtx.resume();
  }}
}}

function playTone(freqHz = 440, durationSec = 0.05): void {{
  if (!audioCtx || audioCtx.state !== 'running') return;
  const now = audioCtx.currentTime;
  const osc = audioCtx.createOscillator();
  const gain = audioCtx.createGain();
  osc.type = 'square';
  osc.frequency.setValueAtTime(freqHz, now);
  gain.gain.setValueAtTime(0.06, now);
  gain.gain.exponentialRampToValueAtTime(0.001, now + durationSec);
  osc.connect(gain);
  gain.connect(audioCtx.destination);
  osc.start(now);
  osc.stop(now + durationSec);
}}

class OpenGameScene extends Phaser.Scene {{
  private player!: Phaser.GameObjects.Rectangle;
  private vx = 0;
  private vy = 0;
  private grounded = true;
  private coyoteTimer = 0;
  private jumpBufferTimer = 0;
  private accumulator = 0;
  private fixedTicks = 0;
  private rescueCount = 0;
  private lastSafeX = 240;
  private lastSafeY = GROUND_Y - 28;
  private cursors!: Phaser.Types.Input.Keyboard.CursorKeys;
  private keyA!: Phaser.Input.Keyboard.Key;
  private keyD!: Phaser.Input.Keyboard.Key;
  private keyR!: Phaser.Input.Keyboard.Key;
  private keySpace!: Phaser.Input.Keyboard.Key;

  constructor() {{
    super('OpenGameScene');
  }}

  create(): void {{
    this.cameras.main.setBackgroundColor('#101826');
    this.cameras.main.setBounds(0, 0, WORLD_WIDTH, WORLD_HEIGHT);

    // Fallback-first procedural 2D arena (0 external sprites required)
    this.add.rectangle(WORLD_WIDTH / 2, GROUND_Y + 40, WORLD_WIDTH, 80, 0x243447);
    this.add.rectangle(WORLD_WIDTH / 2, GROUND_Y + 2, WORLD_WIDTH, 4, 0x4ea1ff);
    this.player = this.add.rectangle(this.lastSafeX, this.lastSafeY, 36, 56, 0x58a6ff);
    this.cameras.main.startFollow(this.player, true, 0.12, 0.12);

    const kb = this.input.keyboard!;
    this.cursors = kb.createCursorKeys();
    this.keyA = kb.addKey(Phaser.Input.Keyboard.KeyCodes.A);
    this.keyD = kb.addKey(Phaser.Input.Keyboard.KeyCodes.D);
    this.keyR = kb.addKey(Phaser.Input.Keyboard.KeyCodes.R);
    this.keySpace = kb.addKey(Phaser.Input.Keyboard.KeyCodes.SPACE);

    this.input.on('pointerdown', ensureAudioUnlocked);
    kb.on('keydown', ensureAudioUnlocked);

    window.__GAME_DIAGNOSTICS__ = {{
      profile: PROFILE_ID,
      backend: this.game.renderer.type === Phaser.WEBGL ? 'phaser4-webgl' : 'phaser4-canvas',
      fps: 60,
      fixedTicks: 0,
      rescueCount: 0,
      audioState: 'uninitialized',
      player: {{ x: this.player.x, y: this.player.y, grounded: true }},
      triggerRescue: () => this.rescueToSafeSpawn(),
    }};
  }}

  private rescueToSafeSpawn(): void {{
    this.player.setPosition(this.lastSafeX, this.lastSafeY + RESCUE_OFFSET_Y);
    this.vx = 0;
    this.vy = 0;
    this.grounded = false;
    this.rescueCount += 1;
    playTone(220, 0.09);
  }}

  private stepFixed(dt: number): void {{
    this.fixedTicks += 1;
    const moveLeft = this.cursors.left.isDown || this.keyA.isDown;
    const moveRight = this.cursors.right.isDown || this.keyD.isDown;
    const axis = (moveRight ? 1 : 0) - (moveLeft ? 1 : 0);
    this.vx = axis * 340;

    if (Phaser.Input.Keyboard.JustDown(this.keySpace) || Phaser.Input.Keyboard.JustDown(this.cursors.up)) {{
      this.jumpBufferTimer = JUMP_BUFFER_TIME;
    }}
    if (Phaser.Input.Keyboard.JustDown(this.keyR)) {{
      this.rescueToSafeSpawn();
    }}

    this.coyoteTimer = this.grounded ? COYOTE_TIME : Math.max(0, this.coyoteTimer - dt);
    this.jumpBufferTimer = Math.max(0, this.jumpBufferTimer - dt);

    if (this.jumpBufferTimer > 0 && this.coyoteTimer > 0) {{
      this.vy = -620;
      this.grounded = false;
      this.coyoteTimer = 0;
      this.jumpBufferTimer = 0;
      playTone(540, 0.05);
    }}

    this.vy += 1500 * dt;
    this.player.x = Phaser.Math.Clamp(this.player.x + this.vx * dt, 24, WORLD_WIDTH - 24);
    this.player.y += this.vy * dt;

    if (this.player.y >= GROUND_Y - 28 && this.vy >= 0) {{
      this.player.y = GROUND_Y - 28;
      this.vy = 0;
      this.grounded = true;
      this.lastSafeX = this.player.x;
      this.lastSafeY = this.player.y;
    }} else {{
      this.grounded = false;
    }}

    if (this.player.y > KILL_PLANE_Y) {{
      this.rescueToSafeSpawn();
    }}
  }}

  update(_time: number, deltaMs: number): void {{
    const clampedDt = Math.min(Math.max(deltaMs / 1000, 0), MAX_FRAME_DT);
    this.accumulator += clampedDt;
    let substeps = 0;
    while (this.accumulator >= FIXED_DT && substeps < MAX_SUBSTEPS) {{
      this.stepFixed(FIXED_DT);
      this.accumulator -= FIXED_DT;
      substeps += 1;
    }}

    const fps = Math.round(this.game.loop.actualFps || 60);
    if (window.__GAME_DIAGNOSTICS__) {{
      window.__GAME_DIAGNOSTICS__.fps = fps;
      window.__GAME_DIAGNOSTICS__.fixedTicks = this.fixedTicks;
      window.__GAME_DIAGNOSTICS__.rescueCount = this.rescueCount;
      window.__GAME_DIAGNOSTICS__.audioState = audioCtx ? audioCtx.state : 'uninitialized';
      window.__GAME_DIAGNOSTICS__.player.x = Math.round(this.player.x);
      window.__GAME_DIAGNOSTICS__.player.y = Math.round(this.player.y);
      window.__GAME_DIAGNOSTICS__.player.grounded = this.grounded;
    }}

    const hud = document.getElementById('hud-status');
    if (hud) {{
      hud.textContent = `FPS: ${{fps}} | Pos: (${{Math.round(this.player.x)}}, ${{Math.round(this.player.y)}}) | Rescues: ${{this.rescueCount}}`;
    }}
  }}
}}

new Phaser.Game({{
  type: Phaser.AUTO,
  parent: 'game-root',
  width: window.innerWidth,
  height: window.innerHeight,
  scale: {{
    mode: Phaser.Scale.RESIZE,
    autoCenter: Phaser.Scale.CENTER_BOTH,
  }},
  scene: [OpenGameScene],
}});
"""

    starter_dir = project_dir / "starter"
    _write_json(starter_dir / "package.json", pkg_json)
    _write_text(starter_dir / "index.html", index_html)
    _write_json(starter_dir / "tsconfig.json", tsconfig_json)
    _write_text(starter_dir / "src" / "main.ts", main_ts)

    return [
        "starter/package.json",
        "starter/index.html",
        "starter/tsconfig.json",
        "starter/src/main.ts",
    ]


def _generate_defold_starter(
    project_dir: Path,
    title: str,
    profile: Dict[str, Any],
    genre: str,
) -> List[str]:
    perf = profile["performanceBudget"]
    budget = profile["assetBudget"]

    game_project = f"""[project]
title = {title}
version = 0.1.0

[bootstrap]
main_collection = /main/main.collectionc

[display]
width = 1280
height = 720
update_frequency = {int(perf['fixedTimestepHz'])}
vsync = 1

[engine]
fixed_update_frequency = {int(perf['fixedTimestepHz'])}

[input]
game_binding = /input/game.input_bindingc

[physics]
use_fixed_timestep = 1
max_fixed_timesteps = {int(perf['maxSubsteps'])}
gravity_y = -24.0

[html5]
scale_mode = fit
show_fullscreen_button = 0
show_made_with_defold = 0
# OpenGame portal bundle target: initial <= {budget['maxInitialDownloadMb']}MB ({genre})
"""

    # Raw string: Defold's text format needs the nested component definition with literal \n and \" escapes.
    main_collection = r"""name: "main"
scale_along_z: 0
embedded_instances {
  id: "player"
  data: "components {\n"
  "  id: \"player_script\"\n"
  "  component: \"/main/player.script\"\n"
  "}\n"
  ""
  position {
    x: 0.0
    y: 1.0
    z: 0.0
  }
}
"""

    key_actions = [
        ("KEY_W", "move_forward"),
        ("KEY_UP", "move_forward"),
        ("KEY_S", "move_back"),
        ("KEY_DOWN", "move_back"),
        ("KEY_A", "move_left"),
        ("KEY_LEFT", "move_left"),
        ("KEY_D", "move_right"),
        ("KEY_RIGHT", "move_right"),
        ("KEY_SPACE", "jump"),
        ("KEY_R", "rescue"),
    ]
    input_binding = "".join(
        f'key_trigger {{\n  input: {key}\n  action: "{action}"\n}}\n' for key, action in key_actions
    )

    player_script = f"""-- {_comment(title)} — OpenGame Defold Fixed-Tick Player Script
-- Coordinates: Right-Handed, +Y Up, -Z Forward, 1 unit = 1 meter.
-- Portal Budget: initial <= {budget['maxInitialDownloadMb']}MB, RAM <= {perf['maxRamMb']}MB.

local FIXED_DT = 1 / {int(perf['fixedTimestepHz'])}
local MAX_FRAME_DT = 0.1
local MOVE_SPEED = 8.5
local JUMP_VELOCITY = 8.5
local GRAVITY = 24.0

local COYOTE_TIME = 0.12
local JUMP_BUFFER_TIME = 0.10
local KILL_PLANE_Y = -25.0
local BOUNDARY_HALF_EXTENT = 48.0
local RESCUE_OFFSET_Y = 0.6

-- Held-key axes: action id -> direction on the XZ plane (-Z is forward)
local MOVE_ACTIONS = {{
    [hash("move_forward")] = vmath.vector3(0, 0, -1),
    [hash("move_back")] = vmath.vector3(0, 0, 1),
    [hash("move_left")] = vmath.vector3(-1, 0, 0),
    [hash("move_right")] = vmath.vector3(1, 0, 0),
}}

local function update_move_input(self)
    local move = vmath.vector3(0, 0, 0)
    for action_id, direction in pairs(MOVE_ACTIONS) do
        if self.held_actions[action_id] then
            move = move + direction
        end
    end
    if vmath.length_sqr(move) > 1 then
        move = vmath.normalize(move)
    end
    self.move_input = move
end

local function rescue_to_safe_position(self)
    local safe = self.last_safe_pos + vmath.vector3(0, RESCUE_OFFSET_Y, 0)
    go.set_position(safe)
    self.velocity = vmath.vector3(0, 0, 0)
    self.grounded = false
    self.rescue_count = self.rescue_count + 1
end

function init(self)
    msg.post(".", "acquire_input_focus")
    self.velocity = vmath.vector3(0, 0, 0)
    self.move_input = vmath.vector3(0, 0, 0)
    self.held_actions = {{}}
    self.last_safe_pos = go.get_position()
    self.grounded = true
    self.coyote_timer = COYOTE_TIME
    self.jump_buffer_timer = 0.0
    self.rescue_count = 0
end

function final(self)
    msg.post(".", "release_input_focus")
end

function fixed_update(self, dt)
    local step_dt = math.min(dt, MAX_FRAME_DT)
    local pos = go.get_position()

    self.velocity.x = self.move_input.x * MOVE_SPEED
    self.velocity.z = self.move_input.z * MOVE_SPEED

    if self.grounded then
        self.coyote_timer = COYOTE_TIME
        self.last_safe_pos = vmath.vector3(pos.x, pos.y, pos.z)
    else
        self.coyote_timer = math.max(0, self.coyote_timer - step_dt)
        self.velocity.y = self.velocity.y - GRAVITY * step_dt
    end

    self.jump_buffer_timer = math.max(0, self.jump_buffer_timer - step_dt)
    if self.jump_buffer_timer > 0 and self.coyote_timer > 0 then
        self.velocity.y = JUMP_VELOCITY
        self.grounded = false
        self.coyote_timer = 0
        self.jump_buffer_timer = 0
    end

    pos = pos + self.velocity * step_dt
    pos.x = math.max(-BOUNDARY_HALF_EXTENT, math.min(BOUNDARY_HALF_EXTENT, pos.x))
    pos.z = math.max(-BOUNDARY_HALF_EXTENT, math.min(BOUNDARY_HALF_EXTENT, pos.z))

    if pos.y <= 0.9 and self.velocity.y <= 0 then
        pos.y = 0.9
        self.velocity.y = 0
        self.grounded = true
    else
        self.grounded = false
    end

    go.set_position(pos)

    if pos.y < KILL_PLANE_Y then
        rescue_to_safe_position(self)
    end
end

function on_input(self, action_id, action)
    if action_id and MOVE_ACTIONS[action_id] then
        self.held_actions[action_id] = not action.released
        update_move_input(self)
    elseif action_id == hash("jump") and action.pressed then
        self.jump_buffer_timer = JUMP_BUFFER_TIME
    elseif action_id == hash("rescue") and action.pressed then
        rescue_to_safe_position(self)
    end
end

local _ = FIXED_DT
"""

    starter_dir = project_dir / "starter"
    _write_text(starter_dir / "game.project", game_project)
    _write_text(starter_dir / "main" / "main.collection", main_collection)
    _write_text(starter_dir / "main" / "player.script", player_script)
    _write_text(starter_dir / "input" / "game.input_binding", input_binding)

    return [
        "starter/game.project",
        "starter/main/main.collection",
        "starter/main/player.script",
        "starter/input/game.input_binding",
    ]


def _generate_cocos_creator_starter(
    project_dir: Path,
    title: str,
    profile: Dict[str, Any],
    genre: str,
) -> List[str]:
    perf = profile["performanceBudget"]
    budget = profile["assetBudget"]

    pkg_json = {
        "name": _slug(title),
        "version": "0.1.0",
        "private": True,
        "description": f"{title} — OpenGame Cocos Creator Mini-App Starter ({genre})",
        "creator": {"version": "3.8.5"},
    }

    project_settings = {
        "schemaVersion": "1.0.0",
        "profileId": "cocos-creator",
        "title": title,
        "genre": genre,
        "general": {
            "designResolution": {"width": 1280, "height": 720},
            "fixedTimestepHz": int(perf["fixedTimestepHz"]),
        },
        "miniappBudget": {
            "mainPackageMaxMb": budget["maxInitialDownloadMb"],
            "useRemoteAssetBundles": True,
            "maxRamMb": perf["maxRamMb"],
            "textureCompression": budget["compression"],
        },
        "requiredSafetyGuards": profile["requiredSafetyGuards"],
    }

    bootstrap_ts = f"""/**
 * {_comment(title)} — OpenGame Cocos Creator 3.8+ Mini-App Bootstrap & Guardrail Component.
 * Coordinates: Right-Handed, +Y Up, -Z Forward, 1 unit = 1 meter.
 * Mini-App Budget: Main package <= {budget['maxInitialDownloadMb']}MB (use remote Asset Bundles), RAM <= {perf['maxRamMb']}MB.
 */

export const PROFILE_ID = 'cocos-creator';
export const FIXED_DT = 1 / {int(perf['fixedTimestepHz'])};
export const MAX_FRAME_DT = 0.1;
export const MAX_SUBSTEPS = {int(perf['maxSubsteps'])};
export const MINIAPP_MAIN_PACKAGE_MAX_MB = {float(budget['maxInitialDownloadMb'])};

// Spatial & game-feel invariants
export const KILL_PLANE_Y = -25.0;
export const BOUNDARY_HALF_EXTENT = 48.0;
export const RESCUE_OFFSET_Y = 0.6;
export const COYOTE_TIME = 0.12;
export const JUMP_BUFFER_TIME = 0.10;

export interface Vec3Like {{
  x: number;
  y: number;
  z: number;
}}

/**
 * Engine-neutral Cocos component logic (attach to a Cocos `Component` subclass in Creator).
 * Keeps hot-loop simulation deterministic and zero-GC for low-RAM mini-app WebViews.
 */
export class OpenGameMiniAppController {{
  private accumulator = 0;
  private lastSafePos: Vec3Like = {{ x: 0, y: 1.0, z: 0 }};
  public position: Vec3Like = {{ x: 0, y: 1.0, z: 0 }};
  public velocity: Vec3Like = {{ x: 0, y: 0, z: 0 }};
  public grounded = true;
  public rescueCount = 0;

  public recordSafeGround(pos: Vec3Like): void {{
    if (pos.y > KILL_PLANE_Y + 5) {{
      this.lastSafePos.x = pos.x;
      this.lastSafePos.y = pos.y;
      this.lastSafePos.z = pos.z;
    }}
  }}

  public rescueToLastSafePosition(): void {{
    this.position.x = this.lastSafePos.x;
    this.position.y = this.lastSafePos.y + RESCUE_OFFSET_Y;
    this.position.z = this.lastSafePos.z;
    this.velocity.x = 0;
    this.velocity.y = 0;
    this.velocity.z = 0;
    this.grounded = false;
    this.rescueCount += 1;
  }}

  public update(rawDt: number): void {{
    const clampedDt = Math.min(Math.max(rawDt, 0), MAX_FRAME_DT);
    this.accumulator += clampedDt;
    let substeps = 0;
    while (this.accumulator >= FIXED_DT && substeps < MAX_SUBSTEPS) {{
      this.stepFixed(FIXED_DT);
      this.accumulator -= FIXED_DT;
      substeps += 1;
    }}
  }}

  private stepFixed(dt: number): void {{
    this.velocity.y -= 24.0 * dt;
    this.position.x = Math.max(-BOUNDARY_HALF_EXTENT, Math.min(BOUNDARY_HALF_EXTENT, this.position.x + this.velocity.x * dt));
    this.position.y += this.velocity.y * dt;
    this.position.z = Math.max(-BOUNDARY_HALF_EXTENT, Math.min(BOUNDARY_HALF_EXTENT, this.position.z + this.velocity.z * dt));

    if (this.position.y <= 0.9 && this.velocity.y <= 0) {{
      this.position.y = 0.9;
      this.velocity.y = 0;
      this.grounded = true;
      this.recordSafeGround(this.position);
    }} else {{
      this.grounded = false;
    }}

    if (this.position.y < KILL_PLANE_Y) {{
      this.rescueToLastSafePosition();
    }}
  }}
}}
"""

    starter_dir = project_dir / "starter"
    _write_json(starter_dir / "package.json", pkg_json)
    _write_json(starter_dir / "settings" / "v2" / "packages" / "project.json", project_settings)
    _write_text(starter_dir / "assets" / "scripts" / "OpenGameBootstrap.ts", bootstrap_ts)

    return [
        "starter/package.json",
        "starter/settings/v2/packages/project.json",
        "starter/assets/scripts/OpenGameBootstrap.ts",
    ]


def _generate_renpy_starter(
    project_dir: Path,
    title: str,
    profile: Dict[str, Any],
    genre: str,
) -> List[str]:
    options_rpy = f"""## {_comment(title)} — OpenGame Ren'Py 8 Options ({_comment(genre)})
## Keep rollback-safe defaults and atomic save settings enabled.

define config.name = _("{_dq(title)}")
define config.version = "0.1.0"
define config.save_directory = "{_slug(title)}"
define config.screen_width = 1920
define config.screen_height = 1080

## Atomic saves & rollback guardrails
define config.has_autosave = True
define config.autosave_on_choice = True
define config.rollback_enabled = True
"""

    state_rpy = """## OpenGame Quest DAG & Rollback-Safe State Guardrails (Ren'Py 8)
## Always declare mutable story state with `default` so Ren'Py rollback & saves stay atomic.

default og_facts = {
    "player_arrived": False,
    "market_clue_found": False,
    "citadel_gate_unlocked": False,
}
default og_completed_quests = []
default og_active_quest = "q_01_arrival"
default og_choice_lock = False

init python:
    def og_set_fact(key, value):
        og_facts[key] = value

    def og_complete_quest(quest_id, next_quest_id=None):
        if quest_id not in og_completed_quests:
            og_completed_quests.append(quest_id)
        if next_quest_id:
            store.og_active_quest = next_quest_id

    def og_fail_forward(quest_id, fallback_quest_id):
        # Prevents narrative softlocks when an optional path or NPC is missed
        if quest_id not in og_completed_quests:
            og_completed_quests.append(quest_id)
        store.og_active_quest = fallback_quest_id
"""

    script_rpy = f"""## {_comment(title)} — OpenGame Playable Narrative Starter (Ren'Py 8)
## Synced with narrative/quest-graph.json (stateBasedTracking + fail-forward paths).

define guide = Character("Plaza Guide", color="#79c0ff")

label start:
    $ og_set_fact("player_arrived", True)
    guide "Welcome to {_renpy_say(title)}. Every branch here is verified against OpenGame's Quest DAG so you can never softlock."

    menu:
        "Investigate the East Market District":
            jump q_02a_market_clue
        "Take the alternative courier route (fail-forward path)":
            jump q_02b_alt_route

label q_02a_market_clue:
    $ og_set_fact("market_clue_found", True)
    $ og_complete_quest("q_01_arrival", "q_03_citadel_climax")
    guide "You uncovered the clue in the East Market. The North Citadel gate is now open."
    jump q_03_citadel_climax

label q_02b_alt_route:
    $ og_fail_forward("q_02a_market_clue", "q_03_citadel_climax")
    guide "Even without the market clue, the fail-forward trail leads safely to the North Citadel."
    jump q_03_citadel_climax

label q_03_citadel_climax:
    $ og_set_fact("citadel_gate_unlocked", True)
    $ og_complete_quest("q_03_citadel_climax")
    guide "Quest DAG terminal node reached cleanly. Ready for your story content."
    return
"""

    starter_dir = project_dir / "starter"
    _write_text(starter_dir / "game" / "options.rpy", options_rpy)
    _write_text(starter_dir / "game" / "opengame_state.rpy", state_rpy)
    _write_text(starter_dir / "game" / "script.rpy", script_rpy)

    return [
        "starter/game/options.rpy",
        "starter/game/opengame_state.rpy",
        "starter/game/script.rpy",
    ]


def _generate_uefn_starter(
    project_dir: Path,
    title: str,
    profile: Dict[str, Any],
    genre: str,
) -> List[str]:
    perf = profile["performanceBudget"]
    budget = profile["assetBudget"]

    uefn_profile_json = {
        "schemaVersion": "1.0.0",
        "title": title,
        "genre": genre,
        "profileId": "uefn",
        "platform": "Fortnite Creative (UEFN + Verse)",
        "coordinates": profile["coordinates"],
        "islandMemoryCapUnits": int(perf.get("maxMemoryUnits", 100000)),
        "assetBudget": {
            "maxAssetMb": budget["maxAssetMb"],
            "maxCharacterTris": budget["maxCharacterTris"],
            "maxPropTris": budget["maxPropTris"],
            "maxTexturePx": budget["maxTexturePx"],
            "maxSkinningBonesPerVertex": budget["maxSkinningBonesPerVertex"],
        },
        "performanceBudget": perf,
        "requiredSafetyGuards": profile["requiredSafetyGuards"],
        "importPolicy": {
            "scaleMetersToCm": 100.0,
            "disallowNegativeScale": True,
            "serverAuthoritativeVerseOnly": True,
        },
    }

    bootstrap_verse = f"""# {_comment(title)} — OpenGame UEFN Verse Bootstrap & Guardrail Device ({_comment(genre)})
# Coordinates: Left-Handed, +Z Up, +X Forward, 1 Unreal Unit = 1 cm (0.01 m).
# Platform Guardrail: Island Memory <= 100,000 units; all authoritative state runs on Fortnite Server.

using {{ /Fortnite.com/Devices }}
using {{ /Verse.org/Simulation }}
using {{ /UnrealEngine.com/Temporary/SpatialMath }}

open_game_bootstrap := class(creative_device):
    # Unit conversion constants (glTF 1m <-> UEFN 100cm)
    CM_TO_METER : float = 0.01
    METER_TO_CM : float = 100.0

    # Hard UEFN platform & spatial guardrails
    MAX_ISLAND_MEMORY_UNITS : int = {int(perf.get('maxMemoryUnits', 100000))}
    KILL_PLANE_Z_CM : float = -2500.0
    RESCUE_OFFSET_Z_CM : float = 60.0

    var LastSafePosition : vector3 = vector3{{X := 0.0, Y := 0.0, Z := 120.0}}
    var RescueCount : int = 0

    MetersToUefnCm(Meters : float)<computes> : float =
        Meters * METER_TO_CM

    UefnCmToMeters(Centimeters : float)<computes> : float =
        Centimeters * CM_TO_METER

    GetSafeRescuePosition() : vector3 =
        set RescueCount += 1
        vector3{{
            X := LastSafePosition.X,
            Y := LastSafePosition.Y,
            Z := LastSafePosition.Z + RESCUE_OFFSET_Z_CM
        }}

    OnBegin<override>()<suspends> : void =
        Print("[OpenGame:UEFN] {_verse_str(title)} ready (Server Authority, Island Cap <= 100,000 memory units)")
"""

    starter_dir = project_dir / "starter"
    _write_json(starter_dir / "OpenGameProfile.json", uefn_profile_json)
    _write_text(starter_dir / "Content" / "open_game_bootstrap.verse", bootstrap_verse)

    return [
        "starter/OpenGameProfile.json",
        "starter/Content/open_game_bootstrap.verse",
    ]


def _generate_viral_loop_module(
    project_dir: Path,
    title: str,
) -> str:
    """Generate starter/src/runtime/viralLoop.ts with keyed PRNG, escalation director,
    RLE ghost codec, Safari-safe share card helper, and X/LINE in-app swipe guard.
    """
    viral_ts = f"""/**
 * {_comment(title)} — OpenGame Viral Fun & Idea-to-Playable Runtime Module
 *
 * Pre-wired building blocks from references/13-viral-fun-and-idea-to-playable.md:
 *   1. Keyed deterministic PRNG (separate streams per system, daily UTC seed)
 *   2. Escalation Director (10-20s pacing beats for escalating tension)
 *   3. RLE quantized input ghost codec (fits a 60s run in a few hundred bytes of URL #ghost=)
 *   4. Instant-retry & Share Card / Challenge URL helper (Safari ClipboardItem safe)
 *   5. In-app browser (X / LINE / Kakao) edge-swipe "Back" guard
 */

export function hash32(text: string): number {{
  let h = 2166136261 >>> 0;
  for (let i = 0; i < text.length; i += 1) {{
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 16777619) >>> 0;
  }}
  return h >>> 0;
}}

export function mulberry32(seed: number): () => number {{
  let a = seed >>> 0;
  return () => {{
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }};
}}

export function getDailySeedUTC(now: Date = new Date()): string {{
  return now.toISOString().slice(0, 10);
}}

/** Balatro-style keyed RNG: isolate wave/hazard/loot streams so tuning never desyncs other systems. */
export function createKeyedRng(version: string, seedKey: string = getDailySeedUTC()) {{
  const streams = new Map<string, () => number>();
  return (streamName: string): number => {{
    let fn = streams.get(streamName);
    if (!fn) {{
      fn = mulberry32(hash32(`${{version}}:${{seedKey}}:${{streamName}}`));
      streams.set(streamName, fn);
    }}
    return fn();
  }};
}}

export interface EscalationBeat {{
  atSec: number;
  id: string;
  label: string;
}}

/** Fires escalating gameplay twists every 10-20s inside a short viral run. */
export class EscalationDirector {{
  private readonly beats: EscalationBeat[];
  private fired = new Set<string>();
  public elapsedSec = 0;

  constructor(beats: EscalationBeat[]) {{
    this.beats = [...beats].sort((a, b) => a.atSec - b.atSec);
  }}

  public reset(): void {{
    this.elapsedSec = 0;
    this.fired.clear();
  }}

  public step(dt: number, onBeat: (beat: EscalationBeat) => void): void {{
    this.elapsedSec += dt;
    for (const beat of this.beats) {{
      if (this.elapsedSec >= beat.atSec && !this.fired.has(beat.id)) {{
        this.fired.add(beat.id);
        onBeat(beat);
      }}
    }}
  }}
}}

/** Compact RLE encoder for quantized fixed-step inputs (e.g. -1/0/1 per tick -> URL #ghost=). */
export function encodeGhostInputs(inputs: readonly number[]): string {{
  if (inputs.length === 0) return '';
  const runs: string[] = [];
  let cur = inputs[0];
  let count = 1;
  for (let i = 1; i < inputs.length; i += 1) {{
    if (inputs[i] === cur) {{
      count += 1;
    }} else {{
      runs.push(`${{cur}}:${{count}}`);
      cur = inputs[i];
      count = 1;
    }}
  }}
  runs.push(`${{cur}}:${{count}}`);
  return runs.join(',');
}}

export function decodeGhostInputs(encoded: string, maxTicks = 60 * 180): number[] {{
  if (!encoded.trim()) return [];
  const out: number[] = [];
  for (const part of encoded.split(',')) {{
    const [valStr, cntStr] = part.split(':');
    const val = Number(valStr);
    const cnt = Math.min(Math.max(0, Math.floor(Number(cntStr))), maxTicks - out.length);
    if (!Number.isFinite(val)) continue;
    for (let i = 0; i < cnt; i += 1) out.push(val);
    if (out.length >= maxTicks) break;
  }}
  return out;
}}

export function buildChallengeUrl(baseUrl: string, seed: string, ghostEncoded?: string): string {{
  const url = new URL(baseUrl);
  url.searchParams.set('seed', seed);
  if (ghostEncoded) {{
    url.hash = `ghost=${{encodeURIComponent(ghostEncoded)}}`;
  }}
  return url.toString();
}}

/**
 * Safari-safe share helper: always pass a Promise into ClipboardItem instead of awaiting first,
 * and prefer navigator.share({{ files }}) when available on mobile.
 */
export async function shareOrCopyResult(opts: {{
  title: string;
  text: string;
  url: string;
  pngBlobPromise?: Promise<Blob>;
}}): Promise<'shared' | 'copied' | 'fallback'> {{
  const nav = navigator as Navigator & {{
    canShare?: (data: ShareData) => boolean;
  }};

  if (opts.pngBlobPromise && typeof nav.share === 'function' && typeof nav.canShare === 'function') {{
    try {{
      const blob = await opts.pngBlobPromise;
      const file = new File([blob], 'result-card.png', {{ type: 'image/png' }});
      if (nav.canShare({{ files: [file] }})) {{
        await nav.share({{ title: opts.title, text: opts.text, url: opts.url, files: [file] }});
        return 'shared';
      }}
    }} catch {{
      // Fall through to text share / clipboard
    }}
  }}

  if (typeof nav.share === 'function') {{
    try {{
      await nav.share({{ title: opts.title, text: opts.text, url: opts.url }});
      return 'shared';
    }} catch {{
      // User cancelled or unsupported
    }}
  }}

  if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {{
    await navigator.clipboard.writeText(`${{opts.text}} ${{opts.url}}`);
    return 'copied';
  }}

  return 'fallback';
}}

/**
 * Prevents X / LINE / Kakao in-app browsers from interpreting horizontal gameplay swipes
 * near screen edges as browser "Back" navigation.
 */
export function guardInAppSwipe(canvas: HTMLElement): () => void {{
  canvas.style.touchAction = 'none';
  const preventEdgeSwipe = (ev: TouchEvent): void => {{
    if (ev.touches.length === 1) {{
      ev.preventDefault();
    }}
  }};
  canvas.addEventListener('touchstart', preventEdgeSwipe, {{ passive: false }});
  canvas.addEventListener('touchmove', preventEdgeSwipe, {{ passive: false }});
  return () => {{
    canvas.removeEventListener('touchstart', preventEdgeSwipe);
    canvas.removeEventListener('touchmove', preventEdgeSwipe);
  }};
}}
"""
    rel = "starter/src/runtime/viralLoop.ts"
    _write_text(project_dir / rel, viral_ts)
    return rel


def generate_starter(
    project_dir: Path,
    title: str,
    profile: Dict[str, Any],
    genre: str,
    fun_mode: str = "hybrid",
    dimension: str = "3d",
) -> List[str]:
    """Generate target-specific runnable starter scaffolding under `<project_dir>/starter/`."""
    profile_id = profile["id"]
    title = _single_line(title) or "Untitled OpenGame"
    genre = _single_line(genre)
    if profile_id in ("threejs-webgpu", "threejs-webgl"):
        files = _generate_threejs_starter(project_dir, title, profile, genre)
        if fun_mode == "viral-mechanic":
            files.append(_generate_viral_loop_module(project_dir, title))
        return files
    if profile_id == "phaser4":
        files = _generate_phaser4_starter(project_dir, title, profile, genre)
        if fun_mode == "viral-mechanic":
            files.append(_generate_viral_loop_module(project_dir, title))
        return files
    if profile_id == "defold":
        return _generate_defold_starter(project_dir, title, profile, genre)
    if profile_id == "cocos-creator":
        return _generate_cocos_creator_starter(project_dir, title, profile, genre)
    if profile_id == "renpy":
        return _generate_renpy_starter(project_dir, title, profile, genre)
    if profile_id == "roblox":
        return _generate_roblox_starter(project_dir, title, profile, genre)
    if profile_id == "uefn":
        return _generate_uefn_starter(project_dir, title, profile, genre)
    if profile_id == "godot4":
        return _generate_godot4_starter(project_dir, title, profile, genre, dimension=dimension)
    if profile_id == "unity6":
        return _generate_unity6_starter(project_dir, title, profile, genre)
    if profile_id == "unreal5":
        return _generate_unreal5_starter(project_dir, title, profile, genre)
    raise ValueError(f"Unsupported starter profile: {profile_id}")
