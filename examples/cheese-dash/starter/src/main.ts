import { bindLanguage, tr } from './i18n';
import * as THREE from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import {
  BOARD_HALF_WIDTH,
  FIXED_DT as CORE_FIXED_DT,
  KILL_PLANE_Y as CORE_KILL_PLANE_Y,
  STAGES,
  createInitialState,
  formatNearMissSummary,
  getEncodedGhost,
  getRankTitle,
  getStageConfig,
  isPlayerGrounded,
  loadStageRecords,
  saveStageRecord,
  stepGame,
  type GameState,
  type StageRecord,
} from './core/gameCore';
import { polygonBounds, type Vec2 } from './core/slicer';
import {
  getAudioState,
  playDashWhoosh,
  playDodgeChime,
  playFeintAlert,
  playKnifeSlice,
  playMeltSizzle,
  playTelegraphPing,
  playVictoryFanfare,
  toggleMute,
  unlockAudio,
} from './audio/synthSfx';
import {
  buildChallengeUrl,
  parseShareUrl,
  guardInAppSwipe,
  shareOrCopyResult,
} from './runtime/viralLoop';

/**
 * 도마 탈출 치즈 (Cheese Dash) — OpenGame Flagship (threejs-webgl)
 * Visual Direction: 3-tier value separation (charcoal counter -> smoked walnut board -> golden cheddar & gleaming PMREM steel),
 * NeutralToneMapping, colorblind-safe spatial rails, shared zero-leak knife geometry, 350ms aftermath beat, and 390px mobile framing.
 */

export const PROFILE_ID = 'threejs-webgl';
export const FIXED_DT = CORE_FIXED_DT;
export const MAX_FRAME_DT = 0.1;
export const MAX_SUBSTEPS = 4;
export const KILL_PLANE_Y = CORE_KILL_PLANE_Y;
/** Height of the block's centre while it rests on the board. */
const REST_CENTER_Y = 0.18;

interface GameDiagnostics {
  profile: string;
  backend: 'webgl2';
  status: string;
  stageId: number;
  stageName: string;
  fps: number;
  fixedTicks: number;
  remainingPct: number;
  distanceM: number;
  goalDistanceM: number;
  slicesTaken: number;
  perfectDodges: number;
  scarsCount: number;
  rescueCount: number;
  paused: boolean;
  audioState: string;
  reducedMotion: boolean;
  player: { x: number; y: number; z: number; grounded: boolean };
  render: { drawCalls: number; triangles: number };
  selectStage: (stageId: number) => void;
  startGame: (stageId?: number) => void;
  triggerRetry: () => void;
  forceTestSlice: () => void;
  teleport: (x: number, y: number, z: number) => void;
}

declare global {
  interface Window {
    __GAME_DIAGNOSTICS__?: GameDiagnostics;
    __OPENGAME_QA__?: {
      status: string;
      fixedTicks: number;
      drawCalls: number;
      stage: number;
      rescueCount: number;
      start: () => void;
      retry: () => void;
      teleport: (x: number, y: number, z: number) => void;
    };
  }
}

/** Dark smoked-walnut butcher block texture (L* ~25-30) so golden cheddar (L* ~80) & steel pop with ΔL* > 40 */
function createSmokedWalnutTexture(): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = 1024;
  const g = canvas.getContext('2d')!;

  const staves = 8;
  const staveW = canvas.width / staves;
  const tones = ['#463224', '#3E2B1E', '#4D3728', '#3B281C', '#493425', '#412E21'];
  for (let i = 0; i < staves; i += 1) {
    g.fillStyle = tones[i % tones.length];
    g.fillRect(i * staveW, 0, staveW + 1, canvas.height);

    // Restrained wood grain kept below actor contrast
    for (let k = 0; k < 18; k += 1) {
      const gx = i * staveW + ((k * 19 + i * 13) % Math.floor(staveW));
      g.fillStyle = k % 2 === 0 ? 'rgba(20, 12, 6, 0.16)' : 'rgba(130, 96, 68, 0.08)';
      g.fillRect(gx, 0, 1.5, canvas.height);
    }
    g.fillStyle = 'rgba(18, 10, 5, 0.34)';
    g.fillRect(i * staveW, 0, 1.5, canvas.height);
  }

  // Carved perimeter juice grooves
  const grooveInset = 28;
  const grooveWidth = 10;
  for (const gx of [grooveInset, canvas.width - grooveInset - grooveWidth]) {
    g.fillStyle = 'rgba(16, 10, 6, 0.52)';
    g.fillRect(gx, 0, grooveWidth, canvas.height);
    g.fillStyle = 'rgba(148, 112, 82, 0.18)';
    g.fillRect(gx + grooveWidth - 2, 0, 2, canvas.height);
  }

  // Quiet metric ruler ticks
  g.fillStyle = 'rgba(218, 194, 162, 0.24)';
  for (let y = 0; y < canvas.height; y += 64) {
    const major = y % 256 === 0;
    const len = major ? 24 : 12;
    g.fillRect(grooveInset + grooveWidth + 8, y, len, major ? 3 : 2);
    g.fillRect(canvas.width - grooveInset - grooveWidth - 8 - len, y, len, major ? 3 : 2);
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.ClampToEdgeWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(1, 2.2);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

/** High-contrast golden cheddar rind texture */
function createCheeseRindTexture(): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = 256;
  canvas.height = 256;
  const g = canvas.getContext('2d')!;
  g.fillStyle = '#FFBE2E';
  g.fillRect(0, 0, 256, 256);

  const spots = [
    [42, 54, 10],
    [138, 38, 7],
    [206, 92, 12],
    [84, 148, 9],
    [176, 174, 8],
    [52, 212, 11],
    [142, 224, 6],
    [214, 218, 9],
  ];
  for (const [x, y, r] of spots) {
    g.fillStyle = 'rgba(202, 118, 12, 0.24)';
    g.beginPath();
    g.arc(x, y, r, 0, Math.PI * 2);
    g.fill();
    g.fillStyle = 'rgba(255, 240, 178, 0.30)';
    g.beginPath();
    g.arc(x - r * 0.2, y - r * 0.2, r * 0.65, 0, Math.PI * 2);
    g.fill();
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

/** Soft radial contact shadow under the cheese block so grounding stays crisp even mid-dash */
function createContactShadowTexture(): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 128;
  c.height = 128;
  const g = c.getContext('2d')!;
  const grad = g.createRadialGradient(64, 64, 10, 64, 64, 60);
  grad.addColorStop(0, 'rgba(0, 0, 0, 0.58)');
  grad.addColorStop(0.65, 'rgba(0, 0, 0, 0.24)');
  grad.addColorStop(1, 'rgba(0, 0, 0, 0)');
  g.fillStyle = grad;
  g.fillRect(0, 0, 128, 128);
  return new THREE.CanvasTexture(c);
}

/** Colorblind-safe dashed chevron stripe texture for Stage 4-5 Feint bait telegraphs */
function createFeintPatternTexture(): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 64;
  c.height = 256;
  const g = c.getContext('2d')!;
  g.fillStyle = '#181412';
  g.fillRect(0, 0, 64, 256);
  g.fillStyle = '#FDE68A';
  for (let y = 0; y < 256; y += 32) {
    g.fillRect(8, y + 4, 48, 14);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = THREE.ClampToEdgeWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(1, 3);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function buildExtrudedCheeseGeometry(poly: Vec2[], height = 0.36): THREE.ExtrudeGeometry {
  const shape = new THREE.Shape();
  if (poly.length >= 3) {
    shape.moveTo(poly[0].x, -poly[0].y);
    for (let i = 1; i < poly.length; i += 1) {
      shape.lineTo(poly[i].x, -poly[i].y);
    }
    shape.closePath();
  }
  const geo = new THREE.ExtrudeGeometry(shape, {
    depth: height,
    bevelEnabled: true,
    bevelThickness: 0.022,
    bevelSize: 0.018,
    bevelSegments: 2,
  });
  geo.rotateX(-Math.PI / 2);
  return geo;
}

/** Bakes a part's position and flat colour into its vertices so parts can share one draw call. */
function knifePart(
  geo: THREE.BufferGeometry,
  color: number,
  x: number,
  y: number,
  z: number,
): THREE.BufferGeometry {
  geo.translate(x, y, z);
  const c = new THREE.Color(color);
  const count = geo.attributes.position.count;
  const colors = new Float32Array(count * 3);
  for (let i = 0; i < count; i += 1) c.toArray(colors, i * 3);
  geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  return geo;
}

/** One geometry and two materials shared by ALL Santoku knives: 2 draw calls each, 0 per-knife GPU allocation. */
function createSharedKnifeAssets() {
  const brass = 0xd9ad5b;
  const metal = mergeGeometries([
    knifePart(new THREE.BoxGeometry(0.055, 0.92, 3.35), 0xeaf0f6, 0, 0.56, 0.08),
    knifePart(new THREE.BoxGeometry(0.026, 0.14, 3.38), 0xffffff, 0, 0.07, 0.08),
    knifePart(new THREE.BoxGeometry(0.11, 0.34, 0.22), brass, 0, 0.82, -1.66),
    ...[-1.96, -2.26, -2.56].map((z) =>
      knifePart(new THREE.CylinderGeometry(0.032, 0.032, 0.145, 10).rotateZ(Math.PI / 2), brass, 0, 0.84, z),
    ),
  ]);
  const handle = knifePart(new THREE.BoxGeometry(0.13, 0.26, 1.05), 0xffffff, 0, 0.84, -2.26);
  return {
    knifeGeo: mergeGeometries([metal, handle], true),
    knifeMats: [
      new THREE.MeshStandardMaterial({ vertexColors: true, metalness: 0.88, roughness: 0.16 }),
      new THREE.MeshStandardMaterial({ color: 0x2c1b10, metalness: 0.05, roughness: 0.72 }),
    ],
    railCasingGeo: new THREE.PlaneGeometry(0.28, 4.4),
    railCoreGeo: new THREE.PlaneGeometry(0.10, 4.4),
    feintTex: createFeintPatternTexture(),
  };
}

function createSantokuKnifeInstance(assets: ReturnType<typeof createSharedKnifeAssets>): THREE.Mesh {
  const knife = new THREE.Mesh(assets.knifeGeo, assets.knifeMats);
  knife.castShadow = true;
  return knife;
}

function createFinishPlateMesh(): THREE.Group {
  const group = new THREE.Group();
  const ceramicMat = new THREE.MeshStandardMaterial({
    color: 0xf7f2e8,
    roughness: 0.28,
    metalness: 0.04,
  });
  const rimMat = new THREE.MeshStandardMaterial({
    color: 0x1e1a17,
    roughness: 0.45,
  });

  const base = new THREE.Mesh(new THREE.CylinderGeometry(1.55, 1.32, 0.12, 32), ceramicMat);
  base.receiveShadow = true;
  group.add(base);

  const rim = new THREE.Mesh(new THREE.TorusGeometry(1.54, 0.035, 10, 40), rimMat);
  rim.rotation.x = Math.PI / 2;
  rim.position.y = 0.055;
  group.add(rim);

  return group;
}

function tracePolygon(g: CanvasRenderingContext2D, poly: readonly Vec2[]): void {
  g.beginPath();
  poly.forEach((p, i) => (i === 0 ? g.moveTo(p.x, p.y) : g.lineTo(p.x, p.y)));
  g.closePath();
}

/** Surviving cheese outline on a small walnut board, with the missing part shown as a dashed ghost. */
function drawCutPreview(
  g: CanvasRenderingContext2D,
  poly: readonly Vec2[],
  wood: CanvasImageSource,
  x: number,
  y: number,
  size: number,
): void {
  const inset = size * 0.03;
  g.save();
  g.beginPath();
  g.roundRect(x + inset, y + inset, size - inset * 2, size - inset * 2, size * 0.07);
  g.fillStyle = '#24150c';
  g.fill();
  g.clip();
  g.drawImage(wood, 60, 0, 392, 392, x, y, size, size);
  g.strokeStyle = 'rgba(16, 8, 3, 0.75)';
  g.lineWidth = size * 0.03;
  g.stroke();
  g.restore();

  g.save();
  g.translate(x + size / 2, y + size / 2);
  g.scale(size * 0.66, size * 0.66);
  g.lineJoin = 'round';
  tracePolygon(g, createInitialState().polygon);
  g.setLineDash([0.05, 0.04]);
  g.lineWidth = 0.014;
  g.strokeStyle = 'rgba(251, 239, 214, 0.6)';
  g.stroke();
  g.setLineDash([]);
  if (poly.length >= 3) {
    g.save();
    g.translate(0, 0.07);
    tracePolygon(g, poly);
    g.fillStyle = '#c97e0d';
    g.fill();
    g.restore();
    tracePolygon(g, poly);
    g.fillStyle = '#ffc53d';
    g.fill();
    g.lineWidth = 0.022;
    g.strokeStyle = '#7a3f06';
    g.stroke();
  }
  g.restore();
}

function getStampLabel(state: GameState): string {
  return state.status === 'escaped' ? tr("CLEARED", '완주 통과') : tr("MELTED", '도마 탈락');
}

const SHARE_FONT = "'Apple SD Gothic Neo', 'Pretendard', 'Noto Sans KR', 'Malgun Gothic', sans-serif";

/** Shared PNG: the same deli ticket the player sees, laid on the walnut board. */
function drawShareCard(
  canvas: HTMLCanvasElement,
  state: GameState,
  ticketImg: HTMLImageElement,
  wood: CanvasImageSource,
): void {
  const g = canvas.getContext('2d')!;
  const w = canvas.width;
  const h = canvas.height;
  g.drawImage(wood, 0, 0, 512, 270, 0, 0, w, h);

  g.save();
  g.translate(w / 2, h / 2);
  g.rotate(-0.012);
  g.shadowColor = 'rgba(0, 0, 0, 0.55)';
  g.shadowBlur = 34;
  g.shadowOffsetY = 16;
  g.drawImage(ticketImg, -540, -284, 1080, 568);
  g.restore();

  drawCutPreview(g, state.polygon, wood, 118, 146, 330);

  const x = 494;
  g.fillStyle = '#644630';
  g.font = `700 24px ${SHARE_FONT}`;
  g.fillText(`${state.stage.code} ${state.stage.name} · ${state.seed}`, x, 142, 570);
  g.fillStyle = '#2a1a10';
  g.font = `900 46px ${SHARE_FONT}`;
  g.fillText(getRankTitle(state.status, state.remainingPct, state.stageId), x, 232, 570);
  g.fillStyle = '#b4570c';
  g.font = `900 132px ${SHARE_FONT}`;
  g.fillText(`${state.remainingPct}%`, x - 6, 366);
  g.fillStyle = '#2a1a10';
  g.font = `700 25px ${SHARE_FONT}`;
  g.fillText(
    `${state.distanceM.toFixed(2)}m / ${state.stage.goalDistanceM.toFixed(1)}m · ${tr('Hits', '피격')} ${state.slicesTaken} · ${tr('Dodges', '회피')} ${state.perfectDodges}`,
    x,
    424, 570,
  );
  g.fillStyle = '#644630';
  g.font = `900 27px ${SHARE_FONT}`;
  g.fillText(tr("Cheese Dash", '도마 탈출 치즈'), x, 482);

  g.save();
  g.translate(940, 338);
  g.rotate(0.16);
  g.globalAlpha = 0.88;
  g.strokeStyle = g.fillStyle = state.status === 'escaped' ? '#8f5a06' : '#a3241c';
  g.lineWidth = 6;
  g.strokeRect(-116, -46, 232, 92);
  g.lineWidth = 2;
  g.strokeRect(-106, -36, 212, 72);
  g.font = `900 42px ${SHARE_FONT}`;
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.fillText(getStampLabel(state), 0, 3, 190);
  g.restore();
}

function bootstrap(): void {
  const challenge = parseShareUrl(window.location.href, STAGES.length);
  const urlSeed = challenge.seed;
  const urlGhost = challenge.ghost;
  let selectedStageId = challenge.stage;

  let stageRecords: Record<number, StageRecord> = loadStageRecords();
  let reducedMotion =
    typeof window !== 'undefined' &&
    window.matchMedia &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  const renderer = new THREE.WebGLRenderer({
    antialias: true,
    powerPreference: 'high-performance',
  });
  renderer.domElement.id = 'game-canvas';
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  // Khronos PBR Neutral preserves true cheddar amber & crimson hazard hues without ACES color shift
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.toneMappingExposure = 1.05;
  document.body.appendChild(renderer.domElement);

  guardInAppSwipe(renderer.domElement);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x231f1d);
  scene.fog = new THREE.Fog(0x231f1d, 15, 30);

  // PMREM RoomEnvironment so high-metalness Santoku steel & brass bolster genuinely gleam!
  const pmrem = new THREE.PMREMGenerator(renderer);
  const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environment = envTex;
  pmrem.dispose();

  const camera = new THREE.PerspectiveCamera(42, window.innerWidth / window.innerHeight, 0.1, 100);
  const baseCamPos = new THREE.Vector3(0, 6.6, 6.4);
  const baseLookAtY = 0.08;
  let baseLookAtZ = -0.45;

  function applyResponsiveCamera(): void {
    const aspect = window.innerWidth / Math.max(1, window.innerHeight);
    camera.aspect = aspect;
    if (aspect < 0.75) {
      // Portrait 390px: pull camera back & shift target slightly forward so board + player sit clear ABOVE the bottom dock!
      camera.fov = 50;
      baseCamPos.set(0, 8.6, 8.2);
      baseLookAtZ = 0.55;
    } else {
      camera.fov = 42;
      baseCamPos.set(0, 6.6, 6.4);
      baseLookAtZ = -0.45;
    }
    camera.position.copy(baseCamPos);
    camera.lookAt(0, baseLookAtY, baseLookAtZ);
    camera.updateProjectionMatrix();
  }
  applyResponsiveCamera();

  // Studio 3-point lighting: warm key + soft hemisphere + cool silhouette rim
  scene.add(new THREE.HemisphereLight(0xfff6e5, 0x3b2c22, 0.95));
  const keyLight = new THREE.DirectionalLight(0xfff5e4, 1.75);
  keyLight.position.set(5.2, 11.5, 6.2);
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.set(1024, 1024);
  keyLight.shadow.camera.left = -5.2;
  keyLight.shadow.camera.right = 5.2;
  keyLight.shadow.camera.top = 6.5;
  keyLight.shadow.camera.bottom = -6.5;
  keyLight.shadow.bias = -0.0005;
  scene.add(keyLight);

  const rimLight = new THREE.DirectionalLight(0xcfe4ff, 0.65);
  rimLight.position.set(-5.0, 6.5, -7.2);
  scene.add(rimLight);

  // Quiet deep warm-charcoal kitchen counter (Background tier)
  const counter = new THREE.Mesh(
    new THREE.PlaneGeometry(50, 50),
    new THREE.MeshStandardMaterial({ color: 0x201c1a, roughness: 0.94 }),
  );
  counter.rotation.x = -Math.PI / 2;
  counter.position.y = -0.38;
  counter.receiveShadow = true;
  scene.add(counter);

  // Dark smoked-walnut butcher block (Midground tier, quiet L* ~25-30)
  const boardTex = createSmokedWalnutTexture();
  const boardW = BOARD_HALF_WIDTH * 2 + 0.56;
  const boardMesh = new THREE.Mesh(
    new THREE.BoxGeometry(boardW, 0.36, 17),
    new THREE.MeshStandardMaterial({ map: boardTex, roughness: 0.72 }),
  );
  boardMesh.position.set(0, -0.18, -2.4);
  boardMesh.receiveShadow = true;
  boardMesh.castShadow = true;
  scene.add(boardMesh);

  const railMat = new THREE.MeshStandardMaterial({ color: 0x1e140e, roughness: 0.68 });
  for (const side of [-1, 1]) {
    const rail = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.38, 17.04), railMat);
    rail.position.set(side * (boardW / 2 + 0.05), -0.18, -2.4);
    rail.receiveShadow = true;
    scene.add(rail);
  }

  const finishPlate = createFinishPlateMesh();
  finishPlate.position.set(0, 0.06, -14);
  finishPlate.visible = false;
  scene.add(finishPlate);

  // Bright aged cheddar (Foreground tier, L* ~80 -> ΔL* > 45 against walnut board!)
  const cheeseRindTex = createCheeseRindTexture();
  const cheeseOuterMat = new THREE.MeshStandardMaterial({
    map: cheeseRindTex,
    roughness: 0.44,
    metalness: 0.02,
  });
  const cheeseInnerMat = new THREE.MeshStandardMaterial({
    color: 0xffe88c,
    roughness: 0.24,
    metalness: 0.02,
  });

  const playerGroup = new THREE.Group();
  const playerCheeseMesh = new THREE.Mesh<THREE.BufferGeometry, THREE.MeshStandardMaterial[]>(
    new THREE.BoxGeometry(1, 0.36, 1),
    [cheeseInnerMat, cheeseOuterMat],
  );
  playerCheeseMesh.castShadow = true;
  playerCheeseMesh.receiveShadow = true;
  playerGroup.add(playerCheeseMesh);

  // Crisp grounded contact shadow blob directly underneath the cheese block
  const contactShadow = new THREE.Mesh(
    new THREE.PlaneGeometry(1.35, 1.15),
    new THREE.MeshBasicMaterial({
      map: createContactShadowTexture(),
      transparent: true,
      depthWrite: false,
    }),
  );
  contactShadow.rotation.x = -Math.PI / 2;
  contactShadow.position.y = 0.005;
  playerGroup.add(contactShadow);

  // Expressive eyes — pupils sit on +Z/+Y facing the camera and incoming knives!
  const eyeGeo = new THREE.SphereGeometry(0.068, 12, 12);
  const eyeWhiteMat = new THREE.MeshBasicMaterial({ color: 0xffffff });
  const pupilGeo = new THREE.SphereGeometry(0.038, 10, 10);
  const pupilMat = new THREE.MeshBasicMaterial({ color: 0x14110f });
  const eyeLeft = new THREE.Group();
  eyeLeft.add(new THREE.Mesh(eyeGeo, eyeWhiteMat));
  const pL = new THREE.Mesh(pupilGeo, pupilMat);
  pL.position.set(0, 0.026, 0.044);
  eyeLeft.add(pL);
  const eyeRight = eyeLeft.clone();
  playerGroup.add(eyeLeft, eyeRight);

  const sweatDrop = new THREE.Mesh(
    new THREE.ConeGeometry(0.044, 0.12, 8),
    new THREE.MeshStandardMaterial({ color: 0x7dd3fc, roughness: 0.15 }),
  );
  sweatDrop.visible = false;
  playerGroup.add(sweatDrop);
  scene.add(playerGroup);

  const ghostMesh = new THREE.Mesh(
    new THREE.BoxGeometry(0.95, 0.32, 0.85),
    new THREE.MeshStandardMaterial({ color: 0x60a5fa, transparent: true, opacity: 0.30 }),
  );
  ghostMesh.position.set(0, 0.17, 0);
  ghostMesh.visible = Boolean(urlGhost);
  scene.add(ghostMesh);

  const knifeAssets = createSharedKnifeAssets();

  interface KnifeVisual {
    blade: THREE.Mesh;
    railCasing: THREE.Mesh;
    railCore: THREE.Mesh;
    isFeint: boolean;
  }
  const knifeMeshes = new Map<number, KnifeVisual>();
  const scrapMeshes = new Map<number, THREE.Mesh>();
  const scarMeshes = new Map<number, THREE.Mesh>();

  const scarGeo = new THREE.PlaneGeometry(0.048, 3.6);
  const scarMat = new THREE.MeshBasicMaterial({
    color: 0x160d07,
    transparent: true,
    opacity: 0.65,
    depthWrite: false,
  });

  const crumbPool: { mesh: THREE.Mesh; vx: number; vy: number; vz: number; life: number }[] = [];
  const crumbGeo = new THREE.BoxGeometry(0.085, 0.085, 0.085);
  const crumbMat = new THREE.MeshStandardMaterial({ color: 0xffd24c, roughness: 0.42 });
  for (let i = 0; i < 40; i += 1) {
    const m = new THREE.Mesh(crumbGeo, crumbMat);
    m.visible = false;
    scene.add(m);
    crumbPool.push({ mesh: m, vx: 0, vy: 0, vz: 0, life: 0 });
  }

  function spawnCrumbBurst(x: number, z: number): void {
    let spawned = 0;
    for (const c of crumbPool) {
      if (c.life <= 0) {
        c.life = 0.55 + Math.random() * 0.35;
        c.mesh.visible = true;
        c.mesh.position.set(x + (Math.random() - 0.5) * 0.4, 0.3, z + (Math.random() - 0.5) * 0.4);
        c.vx = (Math.random() - 0.5) * 8.0;
        c.vy = 3.4 + Math.random() * 4.5;
        c.vz = (Math.random() - 0.5) * 5.2;
        spawned += 1;
        if (spawned >= 16) break;
      }
    }
  }

  // DOM references
  const hudEl = document.getElementById('hud')!;
  const hpEl = document.getElementById('hp-pct')!;
  const distEl = document.getElementById('dist-label')!;
  const progEl = document.getElementById('progress-fill')!;
  const phaseEl = document.getElementById('phase-label')!;
  const minSurvEl = document.getElementById('min-survival-label')!;
  const toastEl = document.getElementById('toast')!;
  const playFooterEl = document.getElementById('play-footer')!;
  const dashFillEl = document.getElementById('dash-fill')!;

  const startShell = document.getElementById('start-shell')!;
  const seedBadge = document.getElementById('seed-badge')!;
  const stageGridEl = document.getElementById('stage-grid')!;
  const startBtnLabelEl = document.getElementById('btn-start-label')!;

  const resultOverlay = document.getElementById('result-overlay')!;
  const resultBadge = document.getElementById('result-badge')!;
  const resultStamp = document.getElementById('result-stamp')!;
  const resultPct = document.getElementById('result-pct')!;
  const statDistance = document.getElementById('stat-distance')!;
  const statSlices = document.getElementById('stat-slices')!;
  const statDodges = document.getElementById('stat-dodges')!;
  const resultTitle = document.getElementById('result-title')!;
  const resultSummary = document.getElementById('result-summary')!;
  const cutPreview = document.getElementById('cut-preview') as HTMLCanvasElement;
  const woodCanvas = boardTex.image as HTMLCanvasElement;
  const ticketImg = new Image();
  ticketImg.src = './ui/paper-ticket.webp';
  const shareCanvas = document.createElement('canvas');
  shareCanvas.width = 1200;
  shareCanvas.height = 630;
  const shareFeedback = document.getElementById('share-feedback')!;
  const nextStageBtn = document.getElementById('btn-next-stage') as HTMLButtonElement;
  const retryModalBtn = document.getElementById('btn-retry-modal') as HTMLButtonElement;

  const pauseBtn = document.getElementById('btn-pause') as HTMLButtonElement;
  const pauseOverlay = document.getElementById('pause-overlay')!;
  const resumeBtn = document.getElementById('btn-resume') as HTMLButtonElement;
  const retryPauseBtn = document.getElementById('btn-retry-pause') as HTMLButtonElement;
  const stagesPauseBtn = document.getElementById('btn-stages-pause') as HTMLButtonElement;
  const muteBtn = document.getElementById('btn-mute')!;
  const motionBtn = document.getElementById('btn-motion')!;

  let isPaused = false;

  /** Freezes the fixed-step simulation and every cosmetic animation, and drops held input. */
  function setPaused(next: boolean): void {
    isPaused = next;
    pauseOverlay.classList.toggle('hidden', !next);
    hudEl.inert = next;
    startShell.inert = next;
    clearInputs();
    if (next) {
      const onTitle = state.status === 'ready';
      resumeBtn.textContent = onTitle ? tr("Back", '돌아가기') : tr("Resume", '계속 달리기');
      retryPauseBtn.style.display = onTitle ? 'none' : '';
      stagesPauseBtn.style.display = onTitle ? 'none' : '';
      resumeBtn.focus({ preventScroll: true });
    } else {
      (document.activeElement as HTMLElement | null)?.blur();
    }
  }

  function syncMotionButton(): void {
    motionBtn.setAttribute('aria-pressed', reducedMotion ? 'true' : 'false');
    motionBtn.textContent = reducedMotion ? tr('Shake off', '흔들림 꺼짐') : tr('Shake on', '흔들림 켜짐');
  }

  let toastTimer = 0;
  function showToast(msg: string): void {
    toastEl.textContent = msg;
    toastEl.classList.add('show');
    toastTimer = 1.9;
  }

  let state: GameState = createInitialState(selectedStageId, urlSeed, urlGhost);

  function renderStageSelector(): void {
    stageGridEl.innerHTML = '';
    for (const st of STAGES) {
      const rec = stageRecords[st.id];
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = `slab material stage-plank ${st.id === selectedStageId ? 'cheddar' : 'walnut'}`;
      btn.setAttribute('role', 'tab');
      btn.setAttribute('aria-selected', st.id === selectedStageId ? 'true' : 'false');
      btn.dataset.stageId = String(st.id);

      const record = rec?.cleared
        ? `<span>${tr('Best', '통과')} ${rec.bestPct}%</span>`
        : `<span class="stage-goal">${st.goalDistanceM.toFixed(1)}m</span>`;

      btn.innerHTML = `
        <span class="stage-top"><span>${st.difficultyLabel}</span>${record}</span>
        <span class="stage-name">${st.name}</span>
        <span class="stage-sub">${st.subtitle}</span>
      `;
      btn.addEventListener('click', () => {
        selectStage(st.id);
      });
      stageGridEl.appendChild(btn);
    }

    startBtnLabelEl.textContent = tr(`Start ${getStageConfig(selectedStageId).name}`, `${getStageConfig(selectedStageId).name} 시작`);
  }

  function selectStage(stageId: number): void {
    selectedStageId = Math.max(1, Math.min(STAGES.length, stageId));
    if (state.status === 'ready') {
      resetRun(false, selectedStageId);
    } else {
      renderStageSelector();
    }
  }

  function rebuildPlayerCheeseMesh(): void {
    const oldGeo = playerCheeseMesh.geometry;
    playerCheeseMesh.geometry = buildExtrudedCheeseGeometry(state.polygon, 0.36);
    oldGeo.dispose();
    const b = polygonBounds(state.polygon);
    const width = Math.max(0.24, b.maxX - b.minX);
    const depth = Math.max(0.24, b.maxY - b.minY);
    contactShadow.scale.set(width * 1.15, depth * 1.15, 1);

    const spanX = Math.max(0.075, Math.min(0.15, width * 0.25));
    const eyeZ = Math.max(b.minY + 0.08, Math.min(b.maxY - 0.08, 0.06));
    eyeLeft.position.set(-spanX, 0.42, eyeZ);
    eyeRight.position.set(spanX, 0.42, eyeZ);
    sweatDrop.position.set(spanX + 0.14, 0.52, eyeZ);
  }

  function clearDynamicMeshes(): void {
    for (const entry of knifeMeshes.values()) {
      scene.remove(entry.blade);
      scene.remove(entry.railCasing);
      scene.remove(entry.railCore);
      (entry.railCasing.material as THREE.Material).dispose();
      (entry.railCore.material as THREE.Material).dispose();
    }
    knifeMeshes.clear();
    for (const mesh of scrapMeshes.values()) {
      scene.remove(mesh);
      mesh.geometry.dispose();
    }
    scrapMeshes.clear();
    for (const mesh of scarMeshes.values()) {
      scene.remove(mesh);
    }
    scarMeshes.clear();
  }

  function resetRun(autoStart: boolean, stageId = selectedStageId): void {
    selectedStageId = stageId;
    clearInputs();
    clearDynamicMeshes();
    state = createInitialState(selectedStageId, urlSeed, stageId === challenge.stage ? urlGhost : undefined);
    if (autoStart) {
      state.status = 'playing';
    }
    rebuildPlayerCheeseMesh();
    if (isPaused) setPaused(false);

    hudEl.classList.remove('is-result');
    hudEl.classList.toggle('is-ready', !autoStart);
    startShell.classList.toggle('hidden', autoStart);
    playFooterEl.classList.toggle('hidden', !autoStart);
    resultOverlay.classList.add('hidden');
    shareFeedback.textContent = '';
    finishPlate.visible = false;

    renderStageSelector();
    updateHud();
  }

  function openStageSelect(): void {
    resetRun(false, selectedStageId);
  }

  function updateHud(): void {
    hpEl.textContent = `${state.remainingPct}%`;
    hpEl.classList.toggle('low', state.remainingPct <= state.stage.minSurvivalPct + 15);
    distEl.textContent = `${state.distanceM.toFixed(2)} / ${state.stage.goalDistanceM.toFixed(2)}m`;
    progEl.style.width = `${Math.min(100, (state.distanceM / state.stage.goalDistanceM) * 100).toFixed(1)}%`;
    phaseEl.textContent = state.phaseLabel;
    minSurvEl.textContent = `${tr('Min', '하한')} ${state.stage.minSurvivalPct}%`;

    const dashReadyPct = Math.max(0, Math.min(100, (1 - state.dashCooldown / 1.05) * 100));
    dashFillEl.style.width = `${dashReadyPct.toFixed(0)}%`;
  }

  function openResultCard(record = true): void {
    if (record && state.status === 'escaped') {
      stageRecords = saveStageRecord(state.stageId, state.remainingPct, state.elapsedSec);
      renderStageSelector();
    }

    const isEscaped = state.status === 'escaped';
    resultBadge.textContent = `${state.stage.code} · ${state.stage.difficultyLabel} · ${state.seed}`;
    resultStamp.textContent = getStampLabel(state);
    resultStamp.className = `deli-stamp ${isEscaped ? 'escaped' : 'melted'}`;
    resultTitle.textContent = getRankTitle(state.status, state.remainingPct, state.stageId);
    resultPct.textContent = `${state.remainingPct}%`;
    resultSummary.textContent = formatNearMissSummary(state);
    statDistance.textContent = `${state.distanceM.toFixed(2)}m`;
    statSlices.textContent = `${state.slicesTaken}${tr('', '번')}`;
    statDodges.textContent = `${state.perfectDodges}${tr('', '번')}`;

    const hasNextStage = isEscaped && state.stageId < STAGES.length;
    nextStageBtn.style.display = hasNextStage ? '' : 'none';
    retryModalBtn.classList.toggle('walnut', hasNextStage);
    retryModalBtn.classList.toggle('cheddar', !hasNextStage);

    const previewCtx = cutPreview.getContext('2d')!;
    previewCtx.clearRect(0, 0, cutPreview.width, cutPreview.height);
    drawCutPreview(previewCtx, state.polygon, woodCanvas, 0, 0, cutPreview.width);
    drawShareCard(shareCanvas, state, ticketImg, woodCanvas);

    toastEl.classList.remove('show');
    toastTimer = 0;
    hudEl.classList.add('is-result');
    playFooterEl.classList.add('hidden');
    resultOverlay.classList.remove('hidden');
  }

  // Input handling — respects keyboard focus on UI buttons & handles pointercancel cleanly!
  const keys = new Set<string>();
  let dragTargetX: number | null = null;
  let dashQueued = false;

  function isInteractiveElementFocused(): boolean {
    const el = document.activeElement as HTMLElement | null;
    if (!el) return false;
    const tag = el.tagName;
    return tag === 'BUTTON' || tag === 'A' || tag === 'INPUT' || el.getAttribute('role') === 'tab';
  }

  window.addEventListener('keydown', (e) => {
    unlockAudio();
    if (e.code === 'Escape') {
      if (resultOverlay.classList.contains('hidden') && !e.repeat) {
        e.preventDefault();
        setPaused(!isPaused);
      }
      return;
    }
    if (isPaused) return;
    if (e.code === 'KeyR' && state.status !== 'ready') {
      e.preventDefault();
      resetRun(true);
      return;
    }
    if ((e.code === 'Space' || e.code === 'Enter') && !isInteractiveElementFocused()) {
      if (state.status === 'ready') {
        e.preventDefault();
        resetRun(true);
        return;
      }
      if (state.status === 'escaped' && state.stageId < STAGES.length) {
        e.preventDefault();
        resetRun(true, state.stageId + 1);
        return;
      }
      if (state.status === 'melted' || state.status === 'escaped') {
        e.preventDefault();
        resetRun(true);
        return;
      }
    }
    if (
      state.status === 'playing' &&
      (e.code === 'Space' || e.code === 'ShiftLeft' || e.code === 'ShiftRight')
    ) {
      dashQueued = true;
    }
    keys.add(e.code);
  });

  window.addEventListener('keyup', (e) => {
    keys.delete(e.code);
  });
  function clearInputs(): void {
    keys.clear();
    dashQueued = false;
    endPointerDrag();
  }
  window.addEventListener('blur', clearInputs);

  function pointerToBoardX(clientX: number): number {
    const norm = (clientX / window.innerWidth) * 2 - 1;
    return norm * (BOARD_HALF_WIDTH * 1.15);
  }

  let pointerDown = false;
  let lastTapAt = 0;
  renderer.domElement.addEventListener('pointerdown', (e) => {
    unlockAudio();
    pointerDown = true;
    dragTargetX = pointerToBoardX(e.clientX);
    const now = performance.now();
    if (now - lastTapAt < 280) {
      dashQueued = true;
    }
    lastTapAt = now;
  });
  window.addEventListener('pointermove', (e) => {
    if (pointerDown) dragTargetX = pointerToBoardX(e.clientX);
  });
  const endPointerDrag = (): void => {
    pointerDown = false;
    dragTargetX = null;
  };
  window.addEventListener('pointerup', endPointerDrag);
  window.addEventListener('pointercancel', endPointerDrag);

  // UI buttons
  document.getElementById('btn-start')!.addEventListener('click', () => {
    unlockAudio();
    (document.activeElement as HTMLElement | null)?.blur();
    resetRun(true, selectedStageId);
  });
  pauseBtn.addEventListener('click', () => {
    unlockAudio();
    setPaused(true);
  });
  resumeBtn.addEventListener('click', () => {
    unlockAudio();
    setPaused(false);
  });
  retryPauseBtn.addEventListener('click', () => {
    unlockAudio();
    resetRun(true, selectedStageId);
  });
  stagesPauseBtn.addEventListener('click', () => {
    unlockAudio();
    openStageSelect();
  });
  document.getElementById('btn-stages-modal')!.addEventListener('click', () => {
    unlockAudio();
    openStageSelect();
  });
  retryModalBtn.addEventListener('click', () => {
    unlockAudio();
    (document.activeElement as HTMLElement | null)?.blur();
    resetRun(true, selectedStageId);
  });
  nextStageBtn.addEventListener('click', () => {
    unlockAudio();
    (document.activeElement as HTMLElement | null)?.blur();
    resetRun(true, Math.min(STAGES.length, selectedStageId + 1));
  });
  muteBtn.addEventListener('click', () => {
    unlockAudio();
    const isMuted = toggleMute();
    muteBtn.textContent = isMuted ? tr('Sound off', '소리 꺼짐') : tr('Sound on', '소리 켜짐');
    muteBtn.setAttribute('aria-pressed', isMuted ? 'true' : 'false');
  });
  motionBtn.addEventListener('click', () => {
    reducedMotion = !reducedMotion;
    syncMotionButton();
  });

  // Share with real PNG file when supported, falling back to URL/clipboard
  document.getElementById('btn-share')!.addEventListener('click', () => {
    const ghost = getEncodedGhost(state);
    const url = buildChallengeUrl(window.location.href, state.seed, state.stageId, ghost);
    const rank = getRankTitle(state.status, state.remainingPct, state.stageId);
    const text = `[${document.title} · ${state.stage.code} ${state.stage.name}] ${rank} — ${tr(`${state.remainingPct}% left! Try my board!`, `치즈 ${state.remainingPct}% 생존! 같은 도마 도전!`)}`;

    shareCanvas.toBlob(async (blob) => {
      try {
        if (blob && typeof navigator !== 'undefined' && typeof navigator.share === 'function') {
          const file = new File([blob], `cheese-dash-stage${state.stageId}.png`, { type: 'image/png' });
          if (typeof navigator.canShare === 'function' && navigator.canShare({ files: [file] })) {
            await navigator.share({ title: tr("Cheese Dash", '도마 탈출 치즈'), text, url, files: [file] });
            shareFeedback.textContent = tr("Ticket and challenge link shared.", '결과 전표와 도전 링크를 공유했습니다.');
            return;
          }
        }
      } catch {
        // Fall through to link/clipboard helper
      }
      const mode = await shareOrCopyResult({ title: tr("Cheese Dash", '도마 탈출 치즈'), text, url });
      shareFeedback.textContent =
        mode === 'shared'
          ? tr("Share sheet opened.", '공유 창을 열었습니다.')
          : mode === 'copied'
            ? tr("Result and ghost link copied.", '결과 문구와 고스트 도전 링크를 복사했습니다.')
            : tr("Use Save to share the ticket image.", '저장 버튼으로 전표를 내려받아 공유하세요.');
    }, 'image/png');
  });

  document.getElementById('btn-download-png')!.addEventListener('click', () => {
    const a = document.createElement('a');
    a.download = `cheese-dash-stage${state.stageId}-${state.remainingPct}pct.png`;
    a.href = shareCanvas.toDataURL('image/png');
    a.click();
    shareFeedback.textContent = tr("Ticket saved.", '결과 전표를 저장했습니다.');
  });

  window.addEventListener('resize', () => {
    applyResponsiveCamera();
    renderer.setSize(window.innerWidth, window.innerHeight);
  });

  bindLanguage(() => {
    seedBadge.textContent = `${urlGhost ? tr('GHOST', '고스트') : tr('Today’s board', '오늘의 도마')} · ${urlSeed}`;
    muteBtn.textContent = getAudioState() === 'muted' ? tr('Sound off', '소리 꺼짐') : tr('Sound on', '소리 켜짐');
    syncMotionButton();
    resumeBtn.textContent = state.status === 'ready' ? tr('Back', '돌아가기') : tr('Resume', '계속 달리기');
    shareFeedback.textContent = '';
    toastEl.classList.remove('show');
    renderStageSelector();
    updateHud();
    if (!resultOverlay.classList.contains('hidden')) openResultCard(false);
  });
  resetRun(false, selectedStageId);

  function syncKnifeVisuals(): void {
    const activeIds = new Set<number>();
    for (const k of state.knives) {
      activeIds.add(k.id);
      let entry = knifeMeshes.get(k.id);
      if (!entry) {
        const blade = createSantokuKnifeInstance(knifeAssets);

        // High-contrast colorblind-safe spatial telegraph: dark obsidian casing + blazing cream/crimson core (or dashed amber feint)
        const casingMat = new THREE.MeshBasicMaterial({
          color: k.isFeint ? 0x1a1410 : 0x7f1d1d,
          transparent: true,
          opacity: 0.72,
          depthWrite: false,
        });
        const railCasing = new THREE.Mesh(knifeAssets.railCasingGeo, casingMat);
        railCasing.rotation.x = -Math.PI / 2;
        railCasing.position.y = 0.014;

        const coreMat = k.isFeint
          ? new THREE.MeshBasicMaterial({
              map: knifeAssets.feintTex,
              transparent: true,
              opacity: 0.92,
              depthWrite: false,
            })
          : new THREE.MeshBasicMaterial({
              color: 0xfff1f2,
              transparent: true,
              opacity: 0.96,
              depthWrite: false,
            });
        const railCore = new THREE.Mesh(knifeAssets.railCoreGeo, coreMat);
        railCore.rotation.x = -Math.PI / 2;
        railCore.position.y = 0.019;

        scene.add(blade);
        scene.add(railCasing);
        scene.add(railCore);
        entry = { blade, railCasing, railCore, isFeint: k.isFeint };
        knifeMeshes.set(k.id, entry);
      }

      const casingMat = entry.railCasing.material as THREE.MeshBasicMaterial;
      const coreMat = entry.railCore.material as THREE.MeshBasicMaterial;

      entry.railCasing.position.set(k.x, 0.014, k.z);
      entry.railCasing.rotation.z = -k.angleRad;
      entry.railCore.position.set(k.x, 0.019, k.z);
      entry.railCore.rotation.z = -k.angleRad;

      if (k.phase === 'telegraph') {
        const t = Math.max(0, Math.min(1, k.timer / k.telegraphDuration));
        const visible = k.timer >= 0;
        entry.railCasing.visible = visible;
        entry.railCore.visible = visible;
        // Converging timing bar: outer casing shrinks inward toward the blazing cream-white impact core!
        entry.railCasing.scale.set(1.55 - t * 0.75, 1, 1);
        entry.railCore.scale.set(0.55 + t * 0.95, 1, 1);
        casingMat.opacity = 0.45 + t * 0.40;
        coreMat.opacity = k.isFeint ? 0.65 + Math.sin(t * 26) * 0.30 : 0.75 + t * 0.25;
        entry.blade.visible = visible;
        entry.blade.position.set(k.x, 3.6 - t * 1.1, k.z);
      } else if (k.phase === 'slam') {
        entry.railCasing.visible = false;
        entry.railCore.visible = false;
        entry.blade.visible = true;
        entry.blade.position.set(k.x, 0.01, k.z);
      } else {
        entry.railCasing.visible = false;
        entry.railCore.visible = false;
        const recT = Math.min(1, k.timer / 0.34);
        entry.blade.visible = !k.feintTriggered;
        entry.blade.position.set(k.x, 0.01 + recT * 3.8, k.z);
      }
      entry.blade.rotation.y = k.angleRad;
    }

    for (const [id, entry] of knifeMeshes.entries()) {
      if (!activeIds.has(id)) {
        scene.remove(entry.blade);
        scene.remove(entry.railCasing);
        scene.remove(entry.railCore);
        (entry.railCasing.material as THREE.Material).dispose();
        (entry.railCore.material as THREE.Material).dispose();
        knifeMeshes.delete(id);
      }
    }
  }

  function syncScrapVisuals(): void {
    const activeIds = new Set<number>();
    for (const s of state.scraps) {
      activeIds.add(s.id);
      let mesh = scrapMeshes.get(s.id);
      if (!mesh) {
        const geo = buildExtrudedCheeseGeometry(s.polygon, 0.34);
        mesh = new THREE.Mesh(geo, [cheeseInnerMat, cheeseOuterMat]);
        mesh.castShadow = true;
        scene.add(mesh);
        scrapMeshes.set(s.id, mesh);
      }
      mesh.position.set(s.x, s.y, s.z);
      mesh.rotation.set(s.rotX, s.rotY, s.rotZ);
    }
    for (const [id, mesh] of scrapMeshes.entries()) {
      if (!activeIds.has(id)) {
        scene.remove(mesh);
        mesh.geometry.dispose();
        scrapMeshes.delete(id);
      }
    }
  }

  function syncBoardScars(): void {
    const activeIds = new Set<number>();
    for (const sc of state.scars) {
      activeIds.add(sc.id);
      let mesh = scarMeshes.get(sc.id);
      if (!mesh) {
        mesh = new THREE.Mesh(scarGeo, scarMat);
        mesh.rotation.x = -Math.PI / 2;
        mesh.position.y = 0.008;
        scene.add(mesh);
        scarMeshes.set(sc.id, mesh);
      }
      mesh.position.set(sc.x, 0.008, sc.z);
      mesh.rotation.z = -sc.angleRad;
    }
    for (const [id, mesh] of scarMeshes.entries()) {
      if (!activeIds.has(id)) {
        scene.remove(mesh);
        scarMeshes.delete(id);
      }
    }
  }

  let smoothedFps = 60;
  let lastNow = performance.now();
  let accumulator = 0;
  let animMs = 0;

  window.__GAME_DIAGNOSTICS__ = {
    profile: PROFILE_ID,
    backend: 'webgl2',
    status: state.status,
    stageId: state.stageId,
    stageName: state.stage.name,
    fps: 60,
    fixedTicks: 0,
    remainingPct: 100,
    distanceM: 0,
    goalDistanceM: state.stage.goalDistanceM,
    slicesTaken: 0,
    perfectDodges: 0,
    scarsCount: 0,
    rescueCount: 0,
    paused: false,
    audioState: 'uninitialized',
    reducedMotion,
    player: { x: 0, y: 0.18, z: 0, grounded: true },
    render: { drawCalls: 0, triangles: 0 },
    selectStage: (stageId: number) => selectStage(stageId),
    startGame: (stageId?: number) => resetRun(true, stageId ?? selectedStageId),
    triggerRetry: () => resetRun(true, selectedStageId),
    // Places the block at a world position; the core then lets it land, fall or be rescued
    teleport: (x: number, y: number, z: number) => {
      state.playerX = x;
      state.playerY = y >= 0 ? Math.max(0, y - REST_CENTER_Y) : y - REST_CENTER_Y;
      state.playerZ = z;
      state.playerVx = 0;
      state.playerVy = 0;
    },
    forceTestSlice: () => {
      if (state.status !== 'playing') resetRun(true, selectedStageId);
      state.invulnTimer = 0;
      const tilt = state.slicesTaken % 2 === 0 ? 0.14 : -0.18;
      state.knives.push({
        id: state.nextEntityId++,
        x: state.playerX + 0.04,
        z: 0,
        angleRad: tilt,
        phase: 'telegraph',
        timer: 0.99,
        telegraphDuration: 0.5,
        hasCut: false,
        sweepVx: 0,
        isFeint: false,
        feintTriggered: false,
      });
    },
  };
  window.__OPENGAME_QA__ = {
    get status() { return state.status; },
    get fixedTicks() { return state.tick; },
    get drawCalls() { return renderer.info.render.calls; },
    get stage() { return state.stageId; },
    get rescueCount() { return state.rescueCount; },
    start: () => resetRun(true, selectedStageId),
    retry: () => resetRun(true, selectedStageId),
    teleport: window.__GAME_DIAGNOSTICS__.teleport,
  };

  function frame(now: number): void {
    requestAnimationFrame(frame);
    const rawDt = (now - lastNow) / 1000;
    lastNow = now;
    if (rawDt > 0) smoothedFps = smoothedFps * 0.9 + (1 / rawDt) * 0.1;

    const clampedDt = Math.min(Math.max(rawDt, 0), MAX_FRAME_DT);
    // Paused time is discarded so resuming never fast-forwards
    const visualDt = isPaused ? 0 : clampedDt;
    accumulator = isPaused ? 0 : accumulator + clampedDt;
    if (!isPaused) animMs += clampedDt * 1000;

    if (toastTimer > 0) {
      toastTimer -= visualDt;
      if (toastTimer <= 0) toastEl.classList.remove('show');
    }

    let substeps = 0;
    while (accumulator >= FIXED_DT && substeps < MAX_SUBSTEPS) {
      const moveAxis =
        (keys.has('KeyD') || keys.has('ArrowRight') ? 1 : 0) -
        (keys.has('KeyA') || keys.has('ArrowLeft') ? 1 : 0);
      const events = stepGame(
        state,
        { moveAxis, targetX: dragTargetX, dashPressed: dashQueued },
        FIXED_DT,
      );
      dashQueued = false;

      if (events.telegraphSpawned) playTelegraphPing(state.escalationLevel + state.stageId * 0.35);
      if (events.feintSwitched) {
        playFeintAlert();
        showToast(tr("Feint! Watch the other blade.", '페인트 전환 — 반대쪽 칼날 주의'));
      }
      if (events.dashed) playDashWhoosh();
      if (events.rescued) showToast(tr("Back on the board!", '도마 위로 다시 올려놨습니다'));
      if (events.perfectDashDodge) {
        playDodgeChime();
      }
      if (events.sliced) {
        rebuildPlayerCheeseMesh();
        spawnCrumbBurst(state.playerX, 0);
        playKnifeSlice(events.cutRatio);
      }
      if (events.beatFired) {
        showToast(events.beatFired.label);
      }
      if (events.finished === 'escaped') {
        playVictoryFanfare();
      } else if (events.finished === 'melted') {
        playMeltSizzle();
      }
      if (events.openResult) {
        openResultCard();
      }

      accumulator -= FIXED_DT;
      substeps += 1;
    }

    boardTex.offset.y = -state.distanceM * 2.4;

    const distLeft = state.stage.goalDistanceM - state.distanceM;
    if (state.status === 'playing' && distLeft < 1.35) {
      finishPlate.visible = true;
      finishPlate.position.set(0, 0.06, -distLeft * 9.5);
    } else if (state.status === 'escaped') {
      finishPlate.visible = true;
      finishPlate.position.set(0, 0.06, 0);
    } else {
      finishPlate.visible = false;
    }

    const idleBob = state.status === 'ready' && !reducedMotion ? Math.sin(animMs * 0.003) * 0.035 : 0;
    playerGroup.position.set(state.playerX, 0.02 + idleBob + state.playerY, state.playerZ);
    playerGroup.rotation.z =
      state.status === 'ready'
        ? reducedMotion
          ? 0
          : Math.sin(animMs * 0.0018) * 0.04
        : THREE.MathUtils.clamp(-state.playerVx * 0.03, -0.22, 0.22);
    const dashScale = state.dashTimer > 0 ? 1.2 : 1.0;
    playerGroup.scale.set(dashScale, state.dashTimer > 0 ? 0.84 : 1.0, 1.0);

    // Subtle emissive highlight during perfect dash-through dodge
    cheeseOuterMat.emissive.setHex(state.dodgeFlashTimer > 0 ? 0x6b4e00 : 0x000000);

    const nearDanger = state.knives.some(
      (k) => k.phase === 'telegraph' && k.timer >= 0 && Math.abs(k.x - state.playerX) < 1.15,
    );
    const eyeScale = nearDanger ? 1.38 : 1.0;
    eyeLeft.scale.setScalar(eyeScale);
    eyeRight.scale.setScalar(eyeScale);
    sweatDrop.visible = nearDanger && state.status === 'playing';
    if (sweatDrop.visible) {
      sweatDrop.position.y = 0.52 + Math.sin(animMs * 0.025) * 0.035;
    }

    ghostMesh.visible = state.ghostX !== null && state.status === 'playing';
    if (state.ghostX !== null) {
      ghostMesh.position.x = state.ghostX;
    }

    for (const c of crumbPool) {
      if (c.life > 0) {
        c.life -= visualDt;
        c.vy -= 18.5 * visualDt;
        c.mesh.position.x += c.vx * visualDt;
        c.mesh.position.y += c.vy * visualDt;
        c.mesh.position.z += c.vz * visualDt;
        c.mesh.rotation.x += 8 * visualDt;
        c.mesh.rotation.z += 7 * visualDt;
        if (c.life <= 0) c.mesh.visible = false;
      }
    }

    syncKnifeVisuals();
    syncScrapVisuals();
    syncBoardScars();

    // Trauma^2 camera shake (disabled when Reduce Motion is enabled!)
    const shake = reducedMotion || isPaused ? 0 : state.cameraTrauma * state.cameraTrauma;
    camera.position.set(
      baseCamPos.x + (Math.random() - 0.5) * shake * 0.55,
      baseCamPos.y + (Math.random() - 0.5) * shake * 0.4,
      baseCamPos.z,
    );
    camera.lookAt(state.playerX * 0.14, baseLookAtY, baseLookAtZ);

    renderer.render(scene, camera);
    updateHud();

    if (window.__GAME_DIAGNOSTICS__) {
      window.__GAME_DIAGNOSTICS__.status = state.status;
      window.__GAME_DIAGNOSTICS__.stageId = state.stageId;
      window.__GAME_DIAGNOSTICS__.stageName = state.stage.name;
      window.__GAME_DIAGNOSTICS__.fps = Math.round(smoothedFps);
      window.__GAME_DIAGNOSTICS__.fixedTicks = state.tick;
      window.__GAME_DIAGNOSTICS__.remainingPct = state.remainingPct;
      window.__GAME_DIAGNOSTICS__.distanceM = Number(state.distanceM.toFixed(2));
      window.__GAME_DIAGNOSTICS__.goalDistanceM = state.stage.goalDistanceM;
      window.__GAME_DIAGNOSTICS__.slicesTaken = state.slicesTaken;
      window.__GAME_DIAGNOSTICS__.perfectDodges = state.perfectDodges;
      window.__GAME_DIAGNOSTICS__.scarsCount = state.scars.length;
      window.__GAME_DIAGNOSTICS__.rescueCount = state.rescueCount;
      window.__GAME_DIAGNOSTICS__.paused = isPaused;
      window.__GAME_DIAGNOSTICS__.audioState = getAudioState();
      window.__GAME_DIAGNOSTICS__.reducedMotion = reducedMotion;
      window.__GAME_DIAGNOSTICS__.player.x = Number(state.playerX.toFixed(2));
      window.__GAME_DIAGNOSTICS__.player.y = Number((REST_CENTER_Y + state.playerY).toFixed(2));
      window.__GAME_DIAGNOSTICS__.player.z = Number(state.playerZ.toFixed(2));
      window.__GAME_DIAGNOSTICS__.player.grounded = isPlayerGrounded(state);
      window.__GAME_DIAGNOSTICS__.render.drawCalls = renderer.info.render.calls;
      window.__GAME_DIAGNOSTICS__.render.triangles = renderer.info.render.triangles;
    }
  }

  requestAnimationFrame(frame);
}

bootstrap();
