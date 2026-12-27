import { bindLanguage, tr } from './i18n';
import * as THREE from 'three';
import {
  FIXED_DT as CORE_FIXED_DT,
  STAGES,
  createInitialState,
  degToRad,
  formatResultSummary,
  getAlertnessPct,
  getEncodedGhost,
  getEventBannerText,
  getRankTitle,
  getStageConfig,
  loadStageRecords,
  radToDeg,
  saveStageRecord,
  stepGame,
  type GameState,
  type StageRecord,
} from './core/nodGameCore';
import {
  getAudioState,
  playCoffeeSip,
  playCurveWarning,
  playNearMissSave,
  playRailClack,
  playShoulderThunk,
  playStationClear,
  toggleMute,
  unlockAudio,
} from './audio/subwaySfx';
import {
  buildChallengeUrl,
  decodeGhostInputs,
  parseShareUrl,
  guardInAppSwipe,
  shareOrCopyResult,
} from './runtime/viralLoop';

/**
 * 지하철 2호선 졸지 마! (Don't Nod Off!) — 2.5D Retro-Seoul Illustrated WebGL2 Diorama
 */

export const PROFILE_ID = 'threejs-webgl';
export const FIXED_DT = CORE_FIXED_DT;
export const MAX_FRAME_DT = 0.1;
export const MAX_SUBSTEPS = 4;
export const KILL_PLANE_Y = -25.0;

interface GameDiagnostics {
  profile: string;
  backend: 'webgl2';
  status: string;
  stageId: number;
  stageName: string;
  fps: number;
  fixedTicks: number;
  headAngleDeg: number;
  distanceRemainingM: number;
  alertnessPct: number;
  nearMissSaves: number;
  rescueCount: number;
  audioState: string;
  reducedMotion: boolean;
  assetsLoaded: number;
  player: { x: number; y: number; z: number; grounded: boolean };
  render: { drawCalls: number; triangles: number };
  selectStage: (stageId: number) => void;
  startGame: (stageId?: number) => void;
  triggerRetry: () => void;
  teleport: (x: number, y: number, z: number) => void;
  forceThunkTest: (side?: 'left' | 'right') => void;
  forceClearTest: () => void;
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

/** Paint a hand-inked hanging subway strap (loop + white vinyl handle) */
function createStrapTexture(): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 128;
  c.height = 360;
  const g = c.getContext('2d')!;

  // Top clamp
  g.fillStyle = '#5e6568';
  g.strokeStyle = '#231914';
  g.lineWidth = 5;
  g.fillRect(48, 4, 32, 26);
  g.strokeRect(48, 4, 32, 26);

  // Canvas strap band
  g.fillStyle = '#ddd3c0';
  g.fillRect(54, 30, 20, 150);
  g.strokeRect(54, 30, 20, 150);

  // Rounded triangular/oval Seoul Metro handle ring
  g.strokeStyle = '#231914';
  g.lineWidth = 24;
  g.beginPath();
  g.ellipse(64, 244, 36, 56, 0, 0, Math.PI * 2);
  g.stroke();

  g.strokeStyle = '#f2eadb';
  g.lineWidth = 14;
  g.beginPath();
  g.ellipse(64, 244, 36, 56, 0, 0, Math.PI * 2);
  g.stroke();

  // Subtle Line-2 green ring accent on handle bottom
  g.strokeStyle = '#1f7a4c';
  g.lineWidth = 10;
  g.beginPath();
  g.arc(64, 250, 34, 0.25 * Math.PI, 0.75 * Math.PI);
  g.stroke();

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

/** Paint a dynamic spatial balance arc floating behind/above the commuter's head */
function drawBalanceArc(
  canvas: HTMLCanvasElement,
  headAngleDeg: number,
  failAngleDeg: number,
  telegraphDir: number,
  telegraphActive: boolean,
): void {
  const g = canvas.getContext('2d')!;
  const w = canvas.width;
  const h = canvas.height;
  g.clearRect(0, 0, w, h);

  const cx = w * 0.5;
  const cy = h * 0.88;
  const r = h * 0.74;
  const failRad = degToRad(failAngleDeg);

  // Outer subtle parchment arc track
  g.lineCap = 'round';
  g.beginPath();
  g.arc(cx, cy, r, -Math.PI / 2 - failRad, -Math.PI / 2 + failRad);
  g.strokeStyle = 'rgba(250, 241, 223, 0.34)';
  g.lineWidth = 16;
  g.stroke();

  // Safe center emerald zone (<= 55% of failAngle)
  const safeRad = failRad * 0.55;
  g.beginPath();
  g.arc(cx, cy, r, -Math.PI / 2 - safeRad, -Math.PI / 2 + safeRad);
  g.strokeStyle = 'rgba(46, 161, 102, 0.75)';
  g.lineWidth = 10;
  g.stroke();

  // Crimson shoulder danger caps on both ends
  const warnStart = failRad * 0.72;
  for (const sign of [-1, 1]) {
    g.beginPath();
    if (sign < 0) {
      g.arc(cx, cy, r, -Math.PI / 2 - failRad, -Math.PI / 2 - warnStart);
    } else {
      g.arc(cx, cy, r, -Math.PI / 2 + warnStart, -Math.PI / 2 + failRad);
    }
    g.strokeStyle = 'rgba(194, 37, 52, 0.88)';
    g.lineWidth = 12;
    g.stroke();
  }

  // Telegraph directional chevron pulse
  if (telegraphActive && telegraphDir !== 0) {
    const tAng = -Math.PI / 2 + telegraphDir * (failRad * 0.85);
    const tx = cx + Math.cos(tAng) * (r + 22);
    const ty = cy + Math.sin(tAng) * (r + 22);
    g.fillStyle = '#f59e0b';
    g.strokeStyle = '#231914';
    g.lineWidth = 3;
    g.beginPath();
    g.arc(tx, ty, 12, 0, Math.PI * 2);
    g.fill();
    g.stroke();
  }

  // Moving head-angle needle marker
  const clampedRad = Math.max(-failRad, Math.min(failRad, degToRad(headAngleDeg)));
  const nAng = -Math.PI / 2 + clampedRad;
  const nx = cx + Math.cos(nAng) * r;
  const ny = cy + Math.sin(nAng) * r;
  const inDanger = Math.abs(headAngleDeg) >= failAngleDeg * 0.72;

  g.fillStyle = inDanger ? '#ef4444' : '#faf1df';
  g.strokeStyle = '#231914';
  g.lineWidth = 4;
  g.beginPath();
  g.arc(nx, ny, inDanger ? 13 : 10, 0, Math.PI * 2);
  g.fill();
  g.stroke();
}

/** Paint the physical Seoul Metro Commuter Incident Ticket PNG card (640x350) */
function drawIncidentTicket(
  canvas: HTMLCanvasElement,
  state: GameState,
  portrait: HTMLImageElement | null,
): void {
  const g = canvas.getContext('2d')!;
  const w = canvas.width;
  const h = canvas.height;
  g.clearRect(0, 0, w, h);

  // Cream subway ticket paper with classic left/right semicircular punch notches
  g.save();
  g.beginPath();
  g.moveTo(10, 10);
  g.lineTo(w - 10, 10);
  g.lineTo(w - 10, h * 0.44);
  g.arc(w - 10, h * 0.5, 16, -Math.PI / 2, Math.PI / 2, true);
  g.lineTo(w - 10, h - 10);
  g.lineTo(10, h - 10);
  g.lineTo(10, h * 0.56);
  g.arc(10, h * 0.5, 16, Math.PI / 2, -Math.PI / 2, true);
  g.closePath();

  g.fillStyle = '#faf1df';
  g.fill();
  g.lineWidth = 4;
  g.strokeStyle = '#231914';
  g.stroke();
  g.clip();

  // Line-2 emerald top header band
  g.fillStyle = '#1f7a4c';
  g.fillRect(10, 10, w - 20, 56);

  // Subtle horizontal ticket grain
  g.fillStyle = 'rgba(35, 25, 20, 0.04)';
  for (let y = 78; y < h - 16; y += 14) {
    g.fillRect(24, y, w - 48, 2);
  }

  // Header text
  g.fillStyle = '#f6fff8';
  g.font = '900 20px "Apple SD Gothic Neo", "Pretendard", sans-serif';
  g.fillText(tr("Seoul Metro · Line 2 Sleep Ticket", '서울교통공사 2호선 · 졸음 단속표'), 32, 46);

  // Vertical dashed ticket stub divider
  g.strokeStyle = 'rgba(35, 25, 20, 0.28)';
  g.setLineDash([7, 6]);
  g.lineWidth = 2;
  g.beginPath();
  g.moveTo(418, 76);
  g.lineTo(418, h - 22);
  g.stroke();
  g.setLineDash([]);

  // Left side details
  const isCleared = state.status === 'cleared';
  g.fillStyle = '#584336';
  g.font = '800 13px "Apple SD Gothic Neo", "Pretendard", sans-serif';
  g.fillText(`${state.stage.code} · ${state.stage.difficultyLabel} · ${state.seed}`, 34, 96, 365);

  g.fillStyle = '#231914';
  g.font = '900 27px "Apple SD Gothic Neo", "Pretendard", sans-serif';
  g.fillText(state.stage.routeLabel, 34, 132, 365);

  // Big hero metric
  g.fillStyle = isCleared ? '#1f7a4c' : '#c22534';
  g.font = '900 42px "Apple SD Gothic Neo", "Pretendard", sans-serif';
  const heroMetric = isCleared
    ? `${tr('Alert', '각성')} ${getAlertnessPct(state)}%`
    : `${Math.max(1, Math.round(state.distanceRemainingM))}${tr(' m left', 'm 남음')}`;
  g.fillText(heroMetric, 34, 190, 365);

  // Key incident rows
  const victim =
    state.thunkSide === 'left'
      ? tr("Bodybuilder’s shoulder (left)", '좌측 헬스장 거구 어깨 착지')
      : state.thunkSide === 'right'
        ? tr("Boss’s shoulder (right)", '우측 예민한 부장님 어깨 착지')
        : tr("No shoulders hit · Safe exit", '이웃 피해 0건 · 품격 있는 하차');

  g.fillStyle = '#231914';
  g.font = '800 15px "Apple SD Gothic Neo", "Pretendard", sans-serif';
  g.fillText(`${tr('Result', '결과')} · ${victim}`, 34, 232, 365);
  g.fillStyle = '#584336';
  g.font = '700 14px "Apple SD Gothic Neo", "Pretendard", sans-serif';
  g.fillText(
    `${tr('Saves', '아슬아슬 생환')} ${state.nearMissSaves}  ·  ${tr('Closest margin', '최소 여유')} ${state.closestSafeMarginDeg.toFixed(1)}°`,
    34,
    262, 365,
  );
  g.fillText(
    `${tr('Coffee sips', '아아 섭취')} ${state.coffeeSips}  ·  ${tr('Time', '버틴 시간')} ${state.elapsedSec.toFixed(1)}${tr('s', '초')}`,
    34,
    288, 365,
  );

  // Footer barcode-like lines
  g.fillStyle = '#231914';
  for (let i = 0; i < 36; i += 1) {
    const bw = i % 3 === 0 ? 4 : 2;
    g.fillRect(34 + i * 9, 308, bw, 20);
  }

  // Right stub portrait
  if (portrait && portrait.complete && portrait.naturalWidth > 0) {
    const aspect = portrait.naturalWidth / portrait.naturalHeight;
    const drawH = 188;
    const drawW = drawH * aspect;
    g.drawImage(portrait, 522 - drawW * 0.5, 118, drawW, drawH);
  }
  g.fillStyle = '#584336';
  g.font = '800 12px "Apple SD Gothic Neo", "Pretendard", sans-serif';
  g.textAlign = 'center';
  g.fillText(tr("DON’T NOD OFF! · LINE 2", '지하철 2호선 졸지 마!'), 522, 324, 180);
  g.textAlign = 'left';

  g.restore();
}

function createSpritePlane(
  tex: THREE.Texture,
  heightWorld: number,
  aspectFallback: number,
): THREE.Mesh {
  const img = tex.image as { width?: number; height?: number } | undefined;
  const aspect = img && img.width && img.height ? img.width / img.height : aspectFallback;
  const geo = new THREE.PlaneGeometry(heightWorld * aspect, heightWorld);
  const mat = new THREE.MeshBasicMaterial({
    map: tex,
    transparent: true,
    alphaTest: 0.04,
    depthWrite: false,
  });
  return new THREE.Mesh(geo, mat);
}

async function bootstrap(): Promise<void> {
  const challenge = parseShareUrl(window.location.href, STAGES.length);
  const urlSeed = challenge.seed;
  const urlGhost = decodeGhostInputs(challenge.ghost ?? '');
  let selectedStageId = challenge.stage;

  let stageRecords: Record<number, StageRecord> = loadStageRecords();
  let reducedMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
  let isPaused = false;

  // WebGL2 Renderer (pixelRatio <= 1.5 for iOS Safari VRAM safety)
  const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
  renderer.domElement.id = 'game-canvas';
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  document.body.prepend(renderer.domElement);
  guardInAppSwipe(renderer.domElement);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x1c1915);

  const camera = new THREE.PerspectiveCamera(42, window.innerWidth / window.innerHeight, 0.1, 100);
  const baseCamPos = new THREE.Vector3(0, 0.18, 9.6);

  function updateCamera(): void {
    const aspect = window.innerWidth / Math.max(1, window.innerHeight);
    camera.aspect = aspect;
    // Portrait phones pull back gently so both neighbors + commuter head stay framed
    if (aspect < 0.72) {
      baseCamPos.set(0, 0.25, 13.6);
      camera.fov = 48;
    } else if (aspect < 1.05) {
      baseCamPos.set(0, 0.2, 11.4);
      camera.fov = 45;
    } else {
      baseCamPos.set(0, 0.18, 9.5);
      camera.fov = 42;
    }
    camera.position.copy(baseCamPos);
    camera.updateProjectionMatrix();
  }
  updateCamera();

  // Texture loader tracking
  let assetsLoaded = 0;
  const loader = new THREE.TextureLoader();
  const loadTex = (url: string): THREE.Texture => {
    const t = loader.load(url, () => {
      assetsLoaded += 1;
    });
    t.colorSpace = THREE.SRGBColorSpace;
    t.minFilter = THREE.LinearFilter;
    t.magFilter = THREE.LinearFilter;
    return t;
  };

  const bgTex = loadTex('./art/bg-subway-car.jpg');
  const bodyTex = loadTex('./art/commuter-body.png');
  const headAwakeTex = loadTex('./art/commuter-head-awake.png');
  const headSleepyTex = loadTex('./art/commuter-head-sleepy.png');
  const headThunkTex = loadTex('./art/commuter-head-thunk.png');
  const neighborLeftTex = loadTex('./art/neighbor-left.png');
  const neighborRightTex = loadTex('./art/neighbor-right.png');
  const strapTex = createStrapTexture();

  // Preload HTML images for the physical Incident Ticket PNG card
  const ticketImgAwake = new Image();
  ticketImgAwake.src = './art/commuter-head-awake.png';
  const ticketImgThunk = new Image();
  ticketImgThunk.src = './art/commuter-head-thunk.png';

  // Root swaying carriage group (rolls slightly with train G-force!)
  const carriageGroup = new THREE.Group();
  scene.add(carriageGroup);

  // Layer 0: Retro Seoul Line-2 Carriage Backdrop
  const bgPlane = new THREE.Mesh(
    new THREE.PlaneGeometry(14.6, 14.6),
    new THREE.MeshBasicMaterial({ map: bgTex, depthWrite: false }),
  );
  bgPlane.position.set(0, 0.3, -2.8);
  carriageGroup.add(bgPlane);

  // Layer 0.5: Subtle rushing night-city light streaks outside the window
  const streakGroup = new THREE.Group();
  streakGroup.position.set(0, 0.85, -2.6);
  carriageGroup.add(streakGroup);
  const streakGeo = new THREE.PlaneGeometry(1.1, 0.08);
  const streaks: { mesh: THREE.Mesh; speed: number; baseY: number }[] = [];
  const streakColors = [0xffcf70, 0xffa048, 0x5be3b7, 0xffe8a3];
  for (let i = 0; i < 10; i += 1) {
    const mat = new THREE.MeshBasicMaterial({
      color: streakColors[i % streakColors.length],
      transparent: true,
      opacity: 0.24,
      depthWrite: false,
    });
    const m = new THREE.Mesh(streakGeo, mat);
    const y = (i % 5) * 0.24 - 0.5;
    m.position.set(-4 + i * 0.9, y, 0);
    streakGroup.add(m);
    streaks.push({ mesh: m, speed: 6.5 + (i % 3) * 2.4, baseY: y });
  }

  // Layer 1: Spatial Balance Arc floating cleanly behind the commuter's head
  const arcCanvas = document.createElement('canvas');
  arcCanvas.width = 512;
  arcCanvas.height = 280;
  const arcTex = new THREE.CanvasTexture(arcCanvas);
  arcTex.colorSpace = THREE.SRGBColorSpace;
  const arcMesh = new THREE.Mesh(
    new THREE.PlaneGeometry(3.5, 1.92),
    new THREE.MeshBasicMaterial({ map: arcTex, transparent: true, depthWrite: false }),
  );
  arcMesh.position.set(0, 0.65, -0.35);
  carriageGroup.add(arcMesh);

  // Layer 2: Flanking Neighbors seated on left & right of the emerald bench
  const leftNeighbor = createSpritePlane(neighborLeftTex, 3.85, 336 / 497);
  leftNeighbor.position.set(-2.22, -0.82, 0.05);
  carriageGroup.add(leftNeighbor);

  const rightNeighbor = createSpritePlane(neighborRightTex, 3.65, 274 / 476);
  rightNeighbor.position.set(2.15, -0.86, 0.05);
  carriageGroup.add(rightNeighbor);

  // Layer 3: Commuter Seated Torso + Physically Pivoting Head Mounted at Shirt Collar!
  const commuterGroup = new THREE.Group();
  commuterGroup.position.set(0, -1.22, 0.25);
  carriageGroup.add(commuterGroup);

  const bodyMesh = createSpritePlane(bodyTex, 2.72, 299 / 405);
  bodyMesh.position.set(0, 0, 0.14);
  commuterGroup.add(bodyMesh);

  // Pivot right at shirt collar opening
  const headPivot = new THREE.Group();
  headPivot.position.set(0, 0.94, 0.06);
  commuterGroup.add(headPivot);

  const headMat = new THREE.MeshBasicMaterial({
    map: headAwakeTex,
    transparent: true,
    alphaTest: 0.04,
    depthWrite: false,
  });
  const headMesh = new THREE.Mesh(new THREE.PlaneGeometry(1.22, 1.76), headMat);
  headMesh.position.set(0, 0.74, 0);
  headPivot.add(headMesh);

  // Layer 4: 4 Hanging Overhead Subway Straps (pendulum telegraph for incoming curves!)
  const strapPivots: THREE.Group[] = [];
  const strapXs = [-3.1, -1.15, 1.15, 3.1];
  for (const sx of strapXs) {
    const p = new THREE.Group();
    p.position.set(sx, 3.45, 0.65);
    const sm = createSpritePlane(strapTex, 1.55, 128 / 360);
    sm.position.set(0, -0.78, 0);
    p.add(sm);
    carriageGroup.add(p);
    strapPivots.push(p);
  }

  // Layer 5: Iced Americano frost sparkle particles on coffee sip
  const frostGeo = new THREE.CircleGeometry(0.08, 8);
  const frostParticles: { mesh: THREE.Mesh; vx: number; vy: number; life: number }[] = [];
  for (let i = 0; i < 16; i += 1) {
    const mat = new THREE.MeshBasicMaterial({
      color: i % 2 === 0 ? 0xa7f3d0 : 0xffffff,
      transparent: true,
      opacity: 0.9,
      depthWrite: false,
    });
    const m = new THREE.Mesh(frostGeo, mat);
    m.visible = false;
    carriageGroup.add(m);
    frostParticles.push({ mesh: m, vx: 0, vy: 0, life: 0 });
  }
  function triggerCoffeeSparkles(): void {
    for (const p of frostParticles) {
      p.life = 0.5 + Math.random() * 0.25;
      p.mesh.visible = true;
      p.mesh.position.set((Math.random() - 0.5) * 0.6, 0.35 + Math.random() * 0.4, 0.8);
      const ang = Math.random() * Math.PI * 2;
      const spd = 1.6 + Math.random() * 2.4;
      p.vx = Math.cos(ang) * spd;
      p.vy = Math.sin(ang) * spd + 1.1;
    }
  }

  // DOM References
  const vignetteEl = document.getElementById('sleep-vignette')!;
  const floatLayer = document.getElementById('float-layer')!;
  const hudEl = document.getElementById('hud')!;
  const routeLabelEl = document.getElementById('route-label')!;
  const savesLabelEl = document.getElementById('saves-label')!;
  const distLabelEl = document.getElementById('dist-label')!;
  const alertLabelEl = document.getElementById('alert-label')!;
  const routeFillEl = document.getElementById('route-fill')!;
  const eventBannerEl = document.getElementById('event-banner')!;

  const playControlsEl = document.getElementById('play-controls')!;
  const leftBtn = document.getElementById('btn-left') as HTMLButtonElement;
  const rightBtn = document.getElementById('btn-right') as HTMLButtonElement;
  const coffeeBtn = document.getElementById('btn-coffee') as HTMLButtonElement;
  const coffeeFillEl = document.getElementById('coffee-fill')!;

  const startShell = document.getElementById('start-shell')!;
  const seedBadge = document.getElementById('seed-badge')!;
  const stageGridEl = document.getElementById('stage-grid')!;
  const startBtnLabelEl = document.getElementById('btn-start-label')!;

  const pauseBtn = document.getElementById('btn-pause') as HTMLButtonElement;
  const pauseOverlay = document.getElementById('pause-overlay')!;
  const muteBtn = document.getElementById('btn-mute')!;
  const muteLabelEl = document.getElementById('mute-label')!;
  const motionBtn = document.getElementById('btn-motion')!;
  const motionLabelEl = document.getElementById('motion-label')!;

  const resultOverlay = document.getElementById('result-overlay')!;
  const resultTitle = document.getElementById('result-title')!;
  const resultSummary = document.getElementById('result-summary')!;
  const resultStamp = document.getElementById('result-stamp')!;
  const shareCanvas = document.getElementById('share-preview') as HTMLCanvasElement;
  const shareFeedback = document.getElementById('share-feedback')!;
  const nextStageBtn = document.getElementById('btn-next-stage') as HTMLButtonElement;
  const retryModalBtn = document.getElementById('btn-retry-modal') as HTMLButtonElement;


  function syncMotionBtn(): void {
    motionBtn.setAttribute('aria-pressed', reducedMotion ? 'true' : 'false');
    motionLabelEl.textContent = reducedMotion ? tr('Shake off', '흔들림 꺼짐') : tr('Shake on', '흔들림 켜짐');
  }

  function spawnCallout(text: string, xPct = 50, yPct = 36): void {
    const el = document.createElement('div');
    el.className = 'float-callout';
    el.textContent = text;
    el.style.left = `${xPct}%`;
    el.style.top = `${yPct}%`;
    floatLayer.appendChild(el);
    window.setTimeout(() => el.remove(), 950);
  }

  let state: GameState = createInitialState(selectedStageId, urlSeed, urlGhost);
  let playerY = 0;

  // Input flags
  let keyLeft = false;
  let keyRight = false;
  let btnLeftHeld = false;
  let btnRightHeld = false;
  let canvasTouchDir = 0;
  let coffeeQueued = false;

  function clearInputs(): void {
    keyLeft = false;
    keyRight = false;
    btnLeftHeld = false;
    btnRightHeld = false;
    canvasTouchDir = 0;
    leftBtn.classList.remove('active');
    rightBtn.classList.remove('active');
  }

  function setPaused(next: boolean): void {
    isPaused = next;
    pauseOverlay.classList.toggle('hidden', !isPaused);
    if (isPaused) clearInputs();
  }

  function renderStageSelector(): void {
    stageGridEl.innerHTML = '';
    for (const st of STAGES) {
      const rec = stageRecords[st.id];
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'stage-plaque';
      btn.setAttribute('role', 'tab');
      btn.setAttribute('aria-selected', st.id === selectedStageId ? 'true' : 'false');
      const badge = rec?.cleared
        ? `<span class="stage-clear">${tr('Clear', '완주')}</span>`
        : `<span class="stage-lv">${st.durationSec}${tr('s', '초')} · ${st.failAngleDeg}°</span>`;
      btn.innerHTML = `
        <div class="stage-top">
          <span class="stage-lv">${st.difficultyLabel}</span>
          ${badge}
        </div>
        <div class="stage-name">${st.name}</div>
        <div class="stage-sub">${st.subtitle}</div>
      `;
      btn.addEventListener('click', () => selectStage(st.id));
      stageGridEl.appendChild(btn);
    }
    const active = getStageConfig(selectedStageId);
    startBtnLabelEl.textContent = tr(`Board · ${active.code} ${active.name}`, `${active.code} ${active.name} 승차`);
    document.getElementById('route-target')!.textContent =
      `${active.routeLabel} · ${active.distanceM}m · ${active.durationSec}${tr('s', '초')} · ${active.failAngleDeg}°`;
    stageGridEl.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }

  function selectStage(stageId: number): void {
    selectedStageId = Math.max(1, Math.min(STAGES.length, stageId));
    if (state.status === 'ready') {
      resetRun(false, selectedStageId);
    } else {
      renderStageSelector();
    }
  }

  function resetRun(autoStart: boolean, stageId = selectedStageId): void {
    selectedStageId = stageId;
    state = createInitialState(selectedStageId, urlSeed, stageId === challenge.stage ? urlGhost : undefined);
    playerY = 0;
    if (autoStart) {
      state.status = 'playing';
      playCurveWarning(false);
    }
    isPaused = false;
    clearInputs();
    pauseOverlay.classList.add('hidden');
    hudEl.classList.toggle('is-ready', !autoStart);
    startShell.classList.toggle('hidden', autoStart);
    playControlsEl.classList.toggle('hidden', !autoStart);
    eventBannerEl.classList.toggle('hidden', !autoStart);
    resultOverlay.classList.add('hidden');
    vignetteEl.className = '';
    shareFeedback.textContent = '';

    renderStageSelector();
    updateHud();
  }

  function updateHud(): void {
    routeLabelEl.textContent = `${tr('L2', '2호선')} ${state.stage.routeLabel}`;
    savesLabelEl.textContent = `${tr('Saves', '생환')} ${state.nearMissSaves}`;
    distLabelEl.textContent = `${Math.ceil(state.distanceRemainingM)}m`;
    const alertPct = getAlertnessPct(state);
    alertLabelEl.textContent = `${tr('Alert', '각성')} ${alertPct}%`;
    alertLabelEl.classList.toggle('low', alertPct <= 35);
    routeFillEl.style.width = `${(state.progress * 100).toFixed(1)}%`;

    const coffeeReady = Math.max(0, Math.min(100, (1 - state.coffeeCooldown / state.stage.coffeeCooldownSec) * 100));
    coffeeFillEl.style.width = `${coffeeReady.toFixed(0)}%`;
    coffeeBtn.classList.toggle('cooling', state.coffeeCooldown > 0.05);

    if (state.status === 'playing') {
      const banner = getEventBannerText(state);
      eventBannerEl.textContent = banner.text;
      eventBannerEl.className = banner.tone === 'calm' ? '' : banner.tone;

      if (!reducedMotion) {
        const absDeg = Math.abs(radToDeg(state.headAngle));
        if (state.coffeeFlashTimer > 0) {
          vignetteEl.className = 'coffee';
        } else if (absDeg >= state.stage.failAngleDeg * 0.72) {
          vignetteEl.className = 'danger';
        } else if (state.drowsiness >= 0.52) {
          vignetteEl.className = 'drowsy';
        } else {
          vignetteEl.className = '';
        }
      } else {
        vignetteEl.className = '';
      }
    } else {
      vignetteEl.className = '';
    }
  }

  function openResultTicket(record = true): void {
    const isCleared = state.status === 'cleared';
    if (record && isCleared) {
      stageRecords = saveStageRecord(state.stageId, getAlertnessPct(state), state.nearMissSaves);
      renderStageSelector();
    }
    isPaused = false;
    pauseOverlay.classList.add('hidden');
    resultTitle.textContent = getRankTitle(state);
    resultSummary.textContent = formatResultSummary(state);
    resultStamp.textContent = isCleared ? tr("SAFE EXIT", '무사 하차') : tr("THUNK!", '어깨 착지');
    resultStamp.className = `metro-stamp ${isCleared ? 'cleared' : 'thunked'}`;

    const hasNext = isCleared && state.stageId < STAGES.length;
    nextStageBtn.style.display = hasNext ? 'inline-flex' : 'none';
    retryModalBtn.className = hasNext ? 'metro-btn btn-amber' : 'metro-btn btn-emerald';

    drawIncidentTicket(shareCanvas, state, isCleared ? ticketImgAwake : ticketImgThunk);
    playControlsEl.classList.add('hidden');
    eventBannerEl.classList.add('hidden');
    resultOverlay.classList.remove('hidden');
  }

  function isInteractiveFocused(): boolean {
    const el = document.activeElement as HTMLElement | null;
    if (!el) return false;
    return el.tagName === 'BUTTON' || el.tagName === 'A' || el.getAttribute('role') === 'tab';
  }

  window.addEventListener('keydown', (e) => {
    unlockAudio();
    if (e.code === 'Escape' && !e.repeat) {
      if (resultOverlay.classList.contains('hidden')) {
        e.preventDefault();
        setPaused(!isPaused);
      }
      return;
    }
    if (isPaused) return;
    if (e.code === 'KeyR' && !e.repeat && state.status !== 'ready') {
      e.preventDefault();
      resetRun(true);
      return;
    }
    if ((e.code === 'Enter' || e.code === 'Space') && !isInteractiveFocused()) {
      if (state.status === 'ready') {
        e.preventDefault();
        resetRun(true);
        return;
      }
      if (state.status === 'cleared' || state.status === 'thunked') {
        e.preventDefault();
        if (state.status === 'cleared' && state.stageId < STAGES.length) {
          resetRun(true, state.stageId + 1);
        } else {
          resetRun(true);
        }
        return;
      }
    }
    if (state.status === 'playing') {
      if (e.code === 'ArrowLeft' || e.code === 'KeyA') {
        e.preventDefault();
        keyLeft = true;
      }
      if (e.code === 'ArrowRight' || e.code === 'KeyD') {
        e.preventDefault();
        keyRight = true;
      }
      if ((e.code === 'Space' || e.code === 'ShiftLeft' || e.code === 'ShiftRight') && !e.repeat) {
        e.preventDefault();
        coffeeQueued = true;
      }
    }
  });

  window.addEventListener('keyup', (e) => {
    if (e.code === 'ArrowLeft' || e.code === 'KeyA') keyLeft = false;
    if (e.code === 'ArrowRight' || e.code === 'KeyD') keyRight = false;
  });

  window.addEventListener('blur', clearInputs);
  window.addEventListener('pointerup', clearInputs);
  window.addEventListener('pointercancel', clearInputs);

  // Direct canvas half-screen touch/click control
  renderer.domElement.addEventListener('pointerdown', (e) => {
    unlockAudio();
    if (state.status !== 'playing' || isPaused) return;
    canvasTouchDir = e.clientX < window.innerWidth * 0.5 ? -1 : 1;
  });

  leftBtn.addEventListener('pointerdown', (e) => {
    e.stopPropagation();
    unlockAudio();
    btnLeftHeld = true;
    leftBtn.classList.add('active');
  });
  rightBtn.addEventListener('pointerdown', (e) => {
    e.stopPropagation();
    unlockAudio();
    btnRightHeld = true;
    rightBtn.classList.add('active');
  });
  coffeeBtn.addEventListener('pointerdown', (e) => {
    e.stopPropagation();
    unlockAudio();
    coffeeQueued = true;
  });

  // UI Buttons
  document.getElementById('btn-start')!.addEventListener('click', () => {
    unlockAudio();
    (document.activeElement as HTMLElement | null)?.blur();
    resetRun(true, selectedStageId);
  });
  pauseBtn.addEventListener('click', () => {
    unlockAudio();
    (document.activeElement as HTMLElement | null)?.blur();
    setPaused(!isPaused);
  });
  document.getElementById('btn-resume')!.addEventListener('click', () => {
    unlockAudio();
    (document.activeElement as HTMLElement | null)?.blur();
    setPaused(false);
  });
  document.getElementById('btn-retry-pause')!.addEventListener('click', () => {
    unlockAudio();
    (document.activeElement as HTMLElement | null)?.blur();
    resetRun(true, selectedStageId);
  });
  document.getElementById('btn-stages-pause')!.addEventListener('click', () => {
    unlockAudio();
    resetRun(false, selectedStageId);
  });
  document.getElementById('btn-stages-modal')!.addEventListener('click', () => {
    unlockAudio();
    resetRun(false, selectedStageId);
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
    const m = toggleMute();
    muteLabelEl.textContent = m ? tr('Sound off', '소리 꺼짐') : tr('Sound on', '소리 켜짐');
  });
  motionBtn.addEventListener('click', () => {
    reducedMotion = !reducedMotion;
    syncMotionBtn();
  });

  document.getElementById('btn-share')!.addEventListener('click', () => {
    const ghost = getEncodedGhost(state);
    const url = buildChallengeUrl(window.location.href, state.seed, state.stageId, ghost);
    const text = `[${document.title} · ${state.stage.code} ${state.stage.name}] ${getRankTitle(state)} — ${formatResultSummary(state)}`;
    shareCanvas.toBlob(async (blob) => {
      try {
        if (blob && typeof navigator.share === 'function' && typeof navigator.canShare === 'function') {
          const file = new File([blob], `dont-nod-off-stage${state.stageId}.png`, { type: 'image/png' });
          if (navigator.canShare({ files: [file] })) {
            await navigator.share({ title: tr("Don’t Nod Off!", '지하철 2호선 졸지 마!'), text, url, files: [file] });
            shareFeedback.textContent = tr("Ticket PNG and challenge link shared.", '졸음 단속표 PNG와 도전 링크를 공유했습니다.');
            return;
          }
        }
      } catch {
        // Fallback below
      }
      const mode = await shareOrCopyResult({ title: tr("Don’t Nod Off!", '지하철 2호선 졸지 마!'), text, url });
      shareFeedback.textContent =
        mode === 'shared'
          ? tr("Share sheet opened.", '공유 창을 열었습니다.')
          : mode === 'copied'
            ? tr("Ticket and challenge link copied.", '단속표 문구와 도전 링크를 복사했습니다.')
            : tr("Use Save to share the ticket image.", '저장 버튼으로 티켓 이미지를 내려받아 공유하세요.');
    }, 'image/png');
  });

  document.getElementById('btn-download-png')!.addEventListener('click', () => {
    const a = document.createElement('a');
    a.download = `dont-nod-off-stage${state.stageId}.png`;
    a.href = shareCanvas.toDataURL('image/png');
    a.click();
    shareFeedback.textContent = tr("Ticket PNG saved.", '졸음 단속표 PNG를 저장했습니다.');
  });

  window.addEventListener('resize', () => {
    updateCamera();
    renderer.setSize(window.innerWidth, window.innerHeight);
  });

  bindLanguage(() => {
    seedBadge.textContent = `${urlGhost.length > 0 ? tr('GHOST', '고스트') : tr('TODAY', '오늘')} · ${urlSeed}`;
    muteLabelEl.textContent = getAudioState() === 'muted' ? tr('Sound off', '소리 꺼짐') : tr('Sound on', '소리 켜짐');
    syncMotionBtn();
    shareFeedback.textContent = '';
    document.querySelectorAll('.float-callout').forEach(el => el.remove());
    renderStageSelector();
    updateHud();
    if (!resultOverlay.classList.contains('hidden')) openResultTicket(false);
  });
  resetRun(false, selectedStageId);

  let smoothedFps = 60;
  let lastNow = performance.now();
  let accumulator = 0;

  window.__GAME_DIAGNOSTICS__ = {
    profile: PROFILE_ID,
    backend: 'webgl2',
    status: state.status,
    stageId: state.stageId,
    stageName: state.stage.name,
    fps: 60,
    fixedTicks: 0,
    headAngleDeg: 0,
    distanceRemainingM: state.distanceRemainingM,
    alertnessPct: getAlertnessPct(state),
    nearMissSaves: 0,
    rescueCount: 0,
    audioState: 'uninitialized',
    reducedMotion,
    assetsLoaded: 0,
    player: { x: 0, y: 0, z: 0.25, grounded: true },
    render: { drawCalls: 0, triangles: 0 },
    selectStage: (id: number) => selectStage(id),
    startGame: (id?: number) => resetRun(true, id ?? selectedStageId),
    triggerRetry: () => resetRun(true, selectedStageId),
    teleport: (_x: number, y: number, _z: number) => {
      playerY = y;
      commuterGroup.position.y = -1.22 + playerY;
    },
    forceThunkTest: (side: 'left' | 'right' = 'left') => {
      if (state.status !== 'playing') resetRun(true, selectedStageId);
      state.headAngle = (side === 'left' ? -1 : 1) * degToRad(state.stage.failAngleDeg + 2);
    },
    forceClearTest: () => {
      if (state.status !== 'playing') resetRun(true, selectedStageId);
      state.elapsedSec = state.stage.durationSec;
    },
  };
  window.__OPENGAME_QA__ = {
    get status() { return state.status; },
    get fixedTicks() { return state.fixedTicks; },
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
    if (!isPaused) {
      accumulator += clampedDt;
    }

    let substeps = 0;
    while (!isPaused && accumulator >= FIXED_DT && substeps < MAX_SUBSTEPS) {
      // Genuine kill-plane rescue check
      if (playerY < KILL_PLANE_Y) {
        playerY = 0;
        commuterGroup.position.y = -1.22;
        state.headAngle = 0;
        state.headVel = 0;
        state.rescueCount += 1;
      }

      const ev = stepGame(
        state,
        {
          pullLeft: keyLeft || btnLeftHeld || canvasTouchDir < 0,
          pullRight: keyRight || btnRightHeld || canvasTouchDir > 0,
          sipCoffee: coffeeQueued,
        },
        FIXED_DT,
      );
      coffeeQueued = false;

      if (ev.railClack) playRailClack();
      if (ev.telegraphStarted) playCurveWarning(ev.telegraphStarted === 'brake_jerk');
      if (ev.coffeeSipped) {
        playCoffeeSip();
        triggerCoffeeSparkles();
        spawnCallout(tr("Coffee boost!", '아아 각성!'), 50, 34);
      }
      if (ev.nearMissSaved) {
        playNearMissSave();
        spawnCallout(tr("Close save!", '아슬아슬 생환!'), 50, 30);
      }
      if (ev.thunkedSide) {
        playShoulderThunk();
        spawnCallout(ev.thunkedSide === 'left' ? tr("Thunk! The bodybuilder!", '쿵!! 헬스 형님 어깨!') : tr("Thunk! Your boss!", '쿵!! 부장님 어깨!'), 50, 28);
      }
      if (ev.cleared) {
        playStationClear();
        spawnCallout(tr("Safe exit!", '무사 하차!'), 50, 30);
      }
      if (ev.openResult) openResultTicket();

      accumulator -= FIXED_DT;
      substeps += 1;
    }

    // Animate rushing night city streaks outside window
    if (!isPaused) {
      const speedMult = state.status === 'playing' ? 1 + state.progress * 0.8 : 0.45;
      for (const s of streaks) {
        s.mesh.position.x -= s.speed * speedMult * clampedDt;
        if (s.mesh.position.x < -5.2) s.mesh.position.x = 5.2;
      }
      for (const p of frostParticles) {
        if (p.life > 0) {
          p.life -= clampedDt;
          p.mesh.position.x += p.vx * clampedDt;
          p.mesh.position.y += p.vy * clampedDt;
          p.vy -= 4.5 * clampedDt;
          (p.mesh.material as THREE.MeshBasicMaterial).opacity = Math.max(0, p.life * 1.8);
          if (p.life <= 0) p.mesh.visible = false;
        }
      }
    }

    // Apply physical head rotation (negative headAngle = tilt left -> positive Z rotation in RH +Y!)
    headPivot.rotation.z = -state.headAngle;

    // Swap commuter face expression diegetically!
    const absDeg = Math.abs(radToDeg(state.headAngle));
    const desiredHeadTex =
      state.thunkSide !== null
        ? headThunkTex
        : state.coffeeFlashTimer > 0.1 || (absDeg < state.stage.failAngleDeg * 0.46 && state.drowsiness < 0.52)
          ? headAwakeTex
          : headSleepyTex;
    if (headMat.map !== desiredHeadTex) {
      headMat.map = desiredHeadTex;
      headMat.needsUpdate = true;
    }

    // Neighbors react when commuter's head leans into their personal space!
    const leftThreat = state.headAngle < 0 ? Math.max(0, (absDeg - 16) / (state.stage.failAngleDeg - 16)) : 0;
    const rightThreat = state.headAngle > 0 ? Math.max(0, (absDeg - 16) / (state.stage.failAngleDeg - 16)) : 0;
    leftNeighbor.scale.setScalar(1 + leftThreat * 0.08);
    rightNeighbor.scale.setScalar(1 + rightThreat * 0.08);
    leftNeighbor.rotation.z = -leftThreat * 0.05;
    rightNeighbor.rotation.z = rightThreat * 0.05;

    // Carriage sway + swinging overhead subway straps
    carriageGroup.rotation.z = reducedMotion ? 0 : -state.trainRoll;
    for (let i = 0; i < strapPivots.length; i += 1) {
      strapPivots[i]!.rotation.z = -state.strapAngle + Math.sin(now * 0.002 + i) * 0.025;
    }

    // Update spatial balance arc texture
    arcMesh.visible = state.status === 'playing' || state.status === 'aftermath';
    if (arcMesh.visible) {
      drawBalanceArc(
        arcCanvas,
        radToDeg(state.headAngle),
        state.stage.failAngleDeg,
        state.eventDir,
        state.telegraphRemaining > 0,
      );
      arcTex.needsUpdate = true;
    }

    // Camera trauma shake (respects Reduce Motion)
    const traumaSq = reducedMotion ? 0 : state.cameraTrauma * state.cameraTrauma;
    camera.position.set(
      baseCamPos.x + (Math.random() - 0.5) * traumaSq * 0.45,
      baseCamPos.y + (Math.random() - 0.5) * traumaSq * 0.32,
      baseCamPos.z - (state.thunkSide ? 0.55 : 0),
    );
    camera.lookAt(0, 0.05, 0);

    renderer.render(scene, camera);
    updateHud();

    // Sync diagnostics
    const diag = window.__GAME_DIAGNOSTICS__!;
    diag.status = state.status;
    diag.stageId = state.stageId;
    diag.stageName = state.stage.name;
    diag.fps = Math.round(smoothedFps);
    diag.fixedTicks = state.fixedTicks;
    diag.headAngleDeg = Number(radToDeg(state.headAngle).toFixed(1));
    diag.distanceRemainingM = Math.round(state.distanceRemainingM);
    diag.alertnessPct = getAlertnessPct(state);
    diag.nearMissSaves = state.nearMissSaves;
    diag.rescueCount = state.rescueCount;
    diag.audioState = getAudioState();
    diag.reducedMotion = reducedMotion;
    diag.assetsLoaded = assetsLoaded;
    diag.player.y = playerY;
    diag.render.drawCalls = renderer.info.render.calls;
    diag.render.triangles = renderer.info.render.triangles;
  }

  requestAnimationFrame(frame);
}

void bootstrap();
