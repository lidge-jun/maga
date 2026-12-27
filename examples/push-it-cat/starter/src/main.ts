import { bindLanguage, tr } from './i18n';
import * as THREE from 'three';
import {
  CLIFF_X,
  FIXED_DT as CORE_FIXED_DT,
  KILL_PLANE_Y as CORE_KILL_PLANE_Y,
  STAGES,
  TABLE_TOP_Y,
  createInitialState,
  formatKrw,
  formatResultSummary,
  getEncodedGhost,
  getRankTitle,
  getStageConfig,
  loadStageRecords,
  saveStageRecord,
  stepGame,
  type GameState,
  type PropKind,
  type StageRecord,
} from './core/catGameCore';
import {
  getAudioState,
  playCaughtSpritz,
  playNervePurr,
  playOwnerStareChord,
  playOwnerWarningTick,
  playPowerBatSlap,
  playShatterCrash,
  playStageClear,
  toggleMute,
  unlockAudio,
} from './audio/catSfx';
import {
  buildChallengeUrl,
  parseShareUrl,
  guardInAppSwipe,
  shareOrCopyResult,
} from './runtime/viralLoop';

/**
 * 집사 몰래 밀어 (Push It, Cat!) — Studio-Illustrated 2.5D WebGL2 Diorama
 * Cohesive hand-inked gouache sprites (zero primitive sphere/box characters!), layered Z-parallax sunlit Seoul room,
 * real-time cliff-lip pivot physics, shattering shards & splashes, kraft-paper HUD, and thermal receipt PNG card.
 */

export const PROFILE_ID = 'threejs-webgl';
export const FIXED_DT = CORE_FIXED_DT;
export const MAX_FRAME_DT = 0.1;
export const MAX_SUBSTEPS = 4;
export const KILL_PLANE_Y = CORE_KILL_PLANE_Y;

interface GameDiagnostics {
  profile: string;
  backend: 'webgl2';
  status: string;
  stageId: number;
  stageName: string;
  fps: number;
  fixedTicks: number;
  hearts: number;
  brokenCount: number;
  totalDamageKrw: number;
  propProgress: number;
  ownerPhase: string;
  nerveSaves: number;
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
  forcePushToEdge: () => void;
  forceCatchTest: () => void;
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

/** Paint a cohesive hand-inked gouache foreground table surface matching the studio room illustration */
function createIllustratedTableTexture(stageId: number): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 1024;
  c.height = 360;
  const g = c.getContext('2d')!;

  const isMarble = stageId === 4;
  const isGlass = stageId === 5;

  // Top surface (y=0..150) & front edge apron (y=150..235) + deep under-shadow
  const topBase = isGlass ? '#5b7285' : isMarble ? '#ded7cc' : stageId === 3 ? '#7f573b' : '#b77d4b';
  const apronBase = isGlass ? '#3f5363' : isMarble ? '#b8b0a3' : stageId === 3 ? '#5e3e27' : '#8c5a32';

  g.fillStyle = topBase;
  g.fillRect(0, 12, 1004, 142);

  // Painterly wood planks or marble veins
  if (isMarble) {
    g.strokeStyle = 'rgba(92, 84, 76, 0.22)';
    g.lineWidth = 3;
    for (let i = 0; i < 9; i += 1) {
      g.beginPath();
      g.moveTo(i * 120 - 20, 14);
      g.bezierCurveTo(i * 120 + 40, 55, i * 120 - 10, 105, i * 120 + 80, 152);
      g.stroke();
    }
  } else if (isGlass) {
    // Sleek glossy glass shelf reflections
    g.fillStyle = 'rgba(235, 248, 255, 0.24)';
    g.beginPath();
    g.moveTo(140, 12);
    g.lineTo(290, 12);
    g.lineTo(210, 154);
    g.lineTo(60, 154);
    g.closePath();
    g.fill();
    g.beginPath();
    g.moveTo(560, 12);
    g.lineTo(660, 12);
    g.lineTo(590, 154);
    g.lineTo(490, 154);
    g.closePath();
    g.fill();
  } else {
    // Warm sunlit oak planks with soft gouache grain
    for (let y = 26; y < 150; y += 18) {
      g.fillStyle = y % 36 === 0 ? 'rgba(62, 34, 14, 0.10)' : 'rgba(255, 232, 194, 0.10)';
      g.fillRect(0, y, 1004, 5);
    }
    // Warm sunbeam highlight on left side of table
    const sunGrad = g.createLinearGradient(0, 0, 560, 0);
    sunGrad.addColorStop(0, 'rgba(255, 240, 195, 0.34)');
    sunGrad.addColorStop(1, 'rgba(255, 240, 195, 0)');
    g.fillStyle = sunGrad;
    g.fillRect(0, 12, 560, 142);
  }

  // Rightmost cliff-edge danger lip marker (painted subtly into the table edge!)
  g.fillStyle = isMarble || isGlass ? 'rgba(212, 84, 48, 0.22)' : 'rgba(255, 224, 150, 0.26)';
  g.fillRect(884, 12, 120, 142);
  g.strokeStyle = 'rgba(212, 84, 48, 0.72)';
  g.setLineDash([10, 8]);
  g.lineWidth = 4;
  g.beginPath();
  g.moveTo(884, 16);
  g.lineTo(884, 150);
  g.stroke();
  g.setLineDash([]);

  // Front beveled edge thickness
  g.fillStyle = apronBase;
  g.fillRect(0, 154, 1004, 56);

  // Table leg on right side underneath (gives clear 2.5D cliff depth!)
  g.fillStyle = '#4f331e';
  g.fillRect(865, 210, 62, 150);
  g.strokeStyle = '#2b1e16';
  g.lineWidth = 5;
  g.strokeRect(865, 210, 62, 150);

  // Hand-inked dark espresso outline matching the studio gouache art!
  g.strokeStyle = '#2b1e16';
  g.lineWidth = 6;
  g.beginPath();
  g.moveTo(0, 14);
  g.lineTo(1004, 14);
  g.lineTo(1004, 210);
  g.lineTo(0, 210);
  g.moveTo(0, 154);
  g.lineTo(1004, 154);
  g.stroke();

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function createSoftShadowTexture(): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 128;
  c.height = 64;
  const g = c.getContext('2d')!;
  const grad = g.createRadialGradient(64, 32, 6, 64, 32, 58);
  grad.addColorStop(0, 'rgba(43, 30, 22, 0.45)');
  grad.addColorStop(0.65, 'rgba(43, 30, 22, 0.16)');
  grad.addColorStop(1, 'rgba(43, 30, 22, 0)');
  g.fillStyle = grad;
  g.fillRect(0, 0, 128, 64);
  return new THREE.CanvasTexture(c);
}

/** Crisp Korean thermal-paper Damage Receipt Share Card with serrated edge & real cat illustration stamp! */
function drawReceiptCard(
  canvas: HTMLCanvasElement,
  state: GameState,
  catStampImg?: HTMLImageElement | null,
): void {
  const g = canvas.getContext('2d')!;
  const w = canvas.width;
  const h = canvas.height;

  // Warm kraft desk mat background
  g.fillStyle = '#E8D9C2';
  g.fillRect(0, 0, w, h);

  // Left: Serrated Thermal Paper Receipt
  const rx0 = 24;
  const rw = 294;
  g.fillStyle = '#FFFDF8';
  g.beginPath();
  g.moveTo(rx0, 22);
  for (let x = rx0; x < rx0 + rw; x += 14) {
    g.lineTo(x + 7, 15);
    g.lineTo(x + 14, 22);
  }
  g.lineTo(rx0 + rw, h - 22);
  for (let x = rx0 + rw; x > rx0; x -= 14) {
    g.lineTo(x - 7, h - 15);
    g.lineTo(x - 14, h - 22);
  }
  g.closePath();
  g.fill();
  g.strokeStyle = '#2B1E16';
  g.lineWidth = 2;
  g.stroke();

  g.fillStyle = '#2B1E16';
  g.font = '900 17px -apple-system, BlinkMacSystemFont, sans-serif';
  g.fillText(tr("Damage Receipt", '집사 파손 청구서'), rx0 + 18, 56);

  g.fillStyle = '#7A6354';
  g.font = '700 11px -apple-system, BlinkMacSystemFont, sans-serif';
  g.fillText(`${state.stage.code} ${state.stage.name} · ${state.seed}`, rx0 + 18, 76, rw - 36);

  g.strokeStyle = 'rgba(43, 30, 22, 0.28)';
  g.setLineDash([4, 4]);
  g.beginPath();
  g.moveTo(rx0 + 18, 90);
  g.lineTo(rx0 + rw - 18, 90);
  g.stroke();
  g.setLineDash([]);

  const items = state.brokenItems;
  g.font = '700 13px -apple-system, BlinkMacSystemFont, sans-serif';
  if (items.length === 0) {
    g.fillStyle = '#8B7261';
    g.fillText(tr("Nothing broken", '파손 품목 없음 (현행범 검거)'), rx0 + 18, 120);
  } else {
    items.slice(0, 6).forEach((item, idx) => {
      const y = 118 + idx * 25;
      g.fillStyle = '#2B1E16';
      g.fillText(item.name, rx0 + 18, y);
      g.textAlign = 'right';
      g.fillText(formatKrw(item.priceKrw), rx0 + rw - 18, y);
      g.textAlign = 'left';
    });
  }

  g.strokeStyle = '#2B1E16';
  g.lineWidth = 1.8;
  g.beginPath();
  g.moveTo(rx0 + 18, h - 80);
  g.lineTo(rx0 + rw - 18, h - 80);
  g.stroke();

  g.fillStyle = '#2B1E16';
  g.font = '900 13px -apple-system, BlinkMacSystemFont, sans-serif';
  g.fillText(tr("TOTAL", '합계'), rx0 + 18, h - 48);
  g.textAlign = 'right';
  g.fillStyle = state.status === 'cleared' ? '#D45430' : '#C82333';
  g.font = '900 21px -apple-system, BlinkMacSystemFont, sans-serif';
  g.fillText(formatKrw(state.totalDamageKrw), rx0 + rw - 18, h - 46);
  g.textAlign = 'left';

  // Right side: Rank, giant bill & real illustrated cat portrait!
  const colX = 342;
  g.fillStyle = '#644D3E';
  g.font = '800 12px -apple-system, BlinkMacSystemFont, sans-serif';
  g.fillText(`${tr('PUSH IT, CAT!', '집사 몰래 밀어')} · ${state.stage.difficultyLabel}`, colX, 50);

  g.fillStyle = '#2B1E16';
  g.font = '900 22px -apple-system, BlinkMacSystemFont, sans-serif';
  g.fillText(getRankTitle(state), colX, 84, w - colX - 16);

  g.fillStyle = state.status === 'cleared' ? '#D45430' : '#C82333';
  g.font = '900 40px -apple-system, BlinkMacSystemFont, sans-serif';
  g.fillText(formatKrw(state.totalDamageKrw), colX, 140);

  g.fillStyle = '#4B372B';
  g.font = '700 13px -apple-system, BlinkMacSystemFont, sans-serif';
  g.fillText(`${tr('Broken', '파손')} ${items.length}/${state.stage.queue.length} · ${tr('Close calls', '시치미')} ${state.nerveSaves}`, colX, 174);
  g.fillStyle = '#7A6354';
  g.font = '600 12px -apple-system, BlinkMacSystemFont, sans-serif';
  g.fillText(`${tr('Time', '시간')} ${state.elapsedSec.toFixed(1)}${tr('s', '초')} · ${tr('Caught', '발각')} ${state.caughtCount}`, colX, 196);

  // Stamp the actual illustrated cat sprite right onto the bottom-right corner!
  if (catStampImg && catStampImg.complete && catStampImg.naturalWidth > 0) {
    const targetH = 132;
    const aspect = catStampImg.naturalWidth / catStampImg.naturalHeight;
    const targetW = targetH * aspect;
    g.drawImage(catStampImg, w - targetW - 22, h - targetH - 12, targetW, targetH);
  }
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
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.NoToneMapping; // Preserve crisp studio gouache illustration colors 1:1!
  document.body.appendChild(renderer.domElement);

  guardInAppSwipe(renderer.domElement);

  // 2.5D Orthographic Camera (world units: height = 6.0 units, width scales cleanly with viewport aspect!)
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x2d2118);

  const camera = new THREE.OrthographicCamera(-5.33, 5.33, 3.0, -3.0, 0.1, 30);
  camera.position.set(0, 0, 10);

  let viewHalfW = 5.33;
  let viewHalfH = 3.0;
  function updateCamera(): void {
    const aspect = window.innerWidth / Math.max(1, window.innerHeight);
    if (aspect < 0.78) {
      // Portrait 390px: keep the entire cat + prop + table cliff + background owner visible above the bottom dock!
      viewHalfW = 3.55;
      viewHalfH = viewHalfW / aspect;
    } else {
      viewHalfH = 3.0;
      viewHalfW = viewHalfH * aspect;
    }
    camera.left = -viewHalfW;
    camera.right = viewHalfW;
    camera.top = viewHalfH;
    camera.bottom = -viewHalfH;
    camera.updateProjectionMatrix();
  }
  updateCamera();

  // Load ALL 13 studio-illustrated textures cleanly
  const loader = new THREE.TextureLoader();
  let assetsLoaded = 0;
  function loadArtTex(url: string): THREE.Texture {
    const t = loader.load(url, () => {
      assetsLoaded += 1;
    });
    t.colorSpace = THREE.SRGBColorSpace;
    t.minFilter = THREE.LinearMipmapLinearFilter;
    t.magFilter = THREE.LinearFilter;
    return t;
  }

  // Keep HTMLImageElement copies of cat-innocent & cat-caught for stamping onto the PNG receipt!
  const receiptCatInnocent = new Image();
  receiptCatInnocent.src = './art/cat-innocent.png';
  const receiptCatCaught = new Image();
  receiptCatCaught.src = './art/cat-caught.png';

  const bgTex = loadArtTex('./art/bg-room-clean.jpg');
  const catTex = {
    innocent: loadArtTex('./art/cat-innocent.png'),
    sneak: loadArtTex('./art/cat-sneak.png'),
    caught: loadArtTex('./art/cat-caught.png'),
  };
  const ownerTex = {
    away: loadArtTex('./art/owner-away.png'),
    warning: loadArtTex('./art/owner-peek.png'),
    watching: loadArtTex('./art/owner-stare.png'),
  };
  const propTex: Record<PropKind, THREE.Texture> = {
    mug: loadArtTex('./art/prop-mug.png'),
    wineglass: loadArtTex('./art/prop-wineglass.png'),
    cactus: loadArtTex('./art/prop-cactus.png'),
    vase: loadArtTex('./art/prop-vase.png'),
    fishbowl: loadArtTex('./art/prop-fishbowl.png'),
    figure: loadArtTex('./art/prop-figure.png'),
  };

  // Visual size specs (world units) for each illustrated sprite preserving exact natural aspect ratios!
  const PROP_SIZES: Record<PropKind, { w: number; h: number }> = {
    mug: { w: 1.05, h: 1.06 },
    wineglass: { w: 0.72, h: 1.54 },
    cactus: { w: 0.86, h: 1.32 },
    vase: { w: 0.88, h: 1.62 },
    fishbowl: { w: 1.24, h: 1.24 },
    figure: { w: 1.22, h: 1.30 },
  };
  const CAT_SIZES = {
    innocent: { w: 1.88, h: 2.42 },
    sneak: { w: 3.15, h: 1.79 },
    caught: { w: 2.52, h: 2.34 },
  };
  const OWNER_SIZES = {
    away: { w: 1.68, h: 2.50 },
    warning: { w: 1.12, h: 2.50 },
    watching: { w: 1.76, h: 2.50 },
  };

  // Room plane size and the counter's place in bg-room-clean.jpg (UV measured from the top-left)
  const BG_W = 12.2;
  const BG_H = 6.25;
  const COUNTER_UV = { left: 670 / 1600, right: 1392 / 1600, top: 466 / 820, bottom: 600 / 820 };

  // 1. Background Sunlit Seoul Apartment Room (z = -6)
  const bgMat = new THREE.MeshBasicMaterial({ map: bgTex });
  const bgMesh = new THREE.Mesh(new THREE.PlaneGeometry(BG_W, BG_H), bgMat);
  bgMesh.position.set(0, 0.35, -6);
  scene.add(bgMesh);

  // Subtle ambient dim scrim over the background room when Owner is actively staring!
  const roomDimMat = new THREE.MeshBasicMaterial({
    color: 0x1b120e,
    transparent: true,
    opacity: 0,
    depthWrite: false,
  });
  const roomDimMesh = new THREE.Mesh(new THREE.PlaneGeometry(24, 16), roomDimMat);
  roomDimMesh.position.set(0, 0, -4.2);
  scene.add(roomDimMesh);

  // 2. Owner Standing Right Behind the Illustrated Kitchen Counter (z = -3.5)
  const ownerMat = new THREE.MeshBasicMaterial({ map: ownerTex.away, transparent: true, depthWrite: false });
  const ownerMesh = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), ownerMat);
  ownerMesh.position.set(1.25, 1.02, -3.5);
  scene.add(ownerMesh);

  // Foreground copy of the painted counter: same texture, same transform as the room, drawn in front
  // of the owner. Her cropped waist is hidden behind the real counter edge at every aspect ratio.
  const counterGeo = new THREE.PlaneGeometry(
    (COUNTER_UV.right - COUNTER_UV.left) * BG_W,
    (COUNTER_UV.bottom - COUNTER_UV.top) * BG_H,
  );
  const counterUv = counterGeo.attributes.uv;
  for (let i = 0; i < counterUv.count; i += 1) {
    counterUv.setXY(
      i,
      counterUv.getX(i) > 0.5 ? COUNTER_UV.right : COUNTER_UV.left,
      1 - (counterUv.getY(i) > 0.5 ? COUNTER_UV.top : COUNTER_UV.bottom),
    );
  }
  const counterX = ((COUNTER_UV.left + COUNTER_UV.right) / 2 - 0.5) * BG_W;
  const counterY = (0.5 - (COUNTER_UV.top + COUNTER_UV.bottom) / 2) * BG_H;
  const counterFront = new THREE.Mesh(counterGeo, bgMat);
  counterFront.position.set(counterX, counterY, 2.8);
  const counterDim = new THREE.Mesh(counterGeo, roomDimMat);
  counterDim.position.set(counterX, counterY, 2.85);
  bgMesh.add(counterFront, counterDim);

  // 3. Colorblind-safe Sweeping Gaze Spotlight Cone from Owner -> Table (z = -2.2)
  const gazeShape = new THREE.Shape();
  gazeShape.moveTo(0, 0);
  gazeShape.lineTo(-3.4, -3.2);
  gazeShape.lineTo(1.8, -3.2);
  gazeShape.closePath();
  const gazeMat = new THREE.MeshBasicMaterial({
    color: 0xd97706,
    transparent: true,
    opacity: 0,
    depthWrite: false,
  });
  const gazeCone = new THREE.Mesh(new THREE.ShapeGeometry(gazeShape), gazeMat);
  gazeCone.position.set(1.25, 1.38, -2.2);
  scene.add(gazeCone);

  // Crisp comic "!" warning marker above the owner's head
  const alertGroup = new THREE.Group();
  const alertBarMat = new THREE.MeshBasicMaterial({ color: 0xd97706 });
  const alertBar = new THREE.Mesh(new THREE.PlaneGeometry(0.14, 0.44), alertBarMat);
  alertBar.position.y = 0.12;
  const alertDot = new THREE.Mesh(new THREE.CircleGeometry(0.08, 12), alertBarMat);
  alertDot.position.y = -0.22;
  alertGroup.add(alertBar, alertDot);
  alertGroup.position.set(1.25, 2.55, -2.0);
  alertGroup.visible = false;
  scene.add(alertGroup);

  // 4. Floating Golden Sunbeam Dust Motes (z = -1.2)
  const moteGeo = new THREE.CircleGeometry(0.032, 8);
  const moteMat = new THREE.MeshBasicMaterial({ color: 0xfff3cc, transparent: true, opacity: 0.45, depthWrite: false });
  const motes: { mesh: THREE.Mesh; bx: number; by: number; sp: number; ph: number }[] = [];
  for (let i = 0; i < 22; i += 1) {
    const m = new THREE.Mesh(moteGeo, moteMat);
    const bx = -4.2 + (i % 7) * 1.15;
    const by = -0.6 + Math.floor(i / 7) * 1.15;
    m.position.set(bx, by, -1.2);
    scene.add(m);
    motes.push({ mesh: m, bx, by, sp: 0.4 + (i % 5) * 0.14, ph: i * 1.3 });
  }

  // 5. Foreground Interactive Tabletop (z = 0; left edge x=-5.6 to right cliff lip x=+1.78!)
  const tableMat = new THREE.MeshBasicMaterial({
    map: createIllustratedTableTexture(selectedStageId),
    transparent: true,
    depthWrite: false,
  });
  const tableMesh = new THREE.Mesh(new THREE.PlaneGeometry(7.5, 2.55), tableMat);
  // Align top surface of texture right at TABLE_TOP_Y and right edge right at CLIFF_X!
  tableMesh.position.set(CLIFF_X - 7.5 / 2 + 0.08, TABLE_TOP_Y - 1.16, 0);
  scene.add(tableMesh);

  // Soft contact shadows on tabletop
  const shadowTex = createSoftShadowTexture();
  const catShadow = new THREE.Mesh(
    new THREE.PlaneGeometry(2.1, 0.42),
    new THREE.MeshBasicMaterial({ map: shadowTex, transparent: true, depthWrite: false }),
  );
  catShadow.position.set(-1.35, TABLE_TOP_Y + 0.02, 0.15);
  scene.add(catShadow);

  const propShadow = new THREE.Mesh(
    new THREE.PlaneGeometry(1.05, 0.30),
    new THREE.MeshBasicMaterial({ map: shadowTex, transparent: true, depthWrite: false }),
  );
  propShadow.position.set(0.2, TABLE_TOP_Y + 0.02, 0.15);
  scene.add(propShadow);

  // 6. Illustrated Ginger Tabby Cat (z = +0.5)
  const catMat = new THREE.MeshBasicMaterial({ map: catTex.innocent, transparent: true, depthWrite: false });
  const catMesh = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), catMat);
  catMesh.position.set(-1.35, TABLE_TOP_Y + 1.15, 0.5);
  scene.add(catMesh);

  // 7. Illustrated Fragile Prop with Bottom-Right Cliff Pivot! (z = +0.4)
  const propPivot = new THREE.Group();
  const propMat = new THREE.MeshBasicMaterial({ map: propTex.mug, transparent: true, depthWrite: false });
  const propMesh = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), propMat);
  propPivot.add(propMesh);
  scene.add(propPivot);

  // 8. Pooled Shatter Shards + Liquid Splash Droplets (z = +0.8)
  const shardGeo = new THREE.PlaneGeometry(1, 0.72);
  const shardMeshes = new Map<number, THREE.Mesh>();

  // Water spray droplets when caught!
  const sprayDrops: { mesh: THREE.Mesh; vx: number; vy: number; life: number }[] = [];
  const dropGeo = new THREE.CircleGeometry(0.065, 8);
  const dropMat = new THREE.MeshBasicMaterial({ color: 0x7dd3fc, transparent: true, opacity: 0.9 });
  for (let i = 0; i < 18; i += 1) {
    const m = new THREE.Mesh(dropGeo, dropMat);
    m.visible = false;
    scene.add(m);
    sprayDrops.push({ mesh: m, vx: 0, vy: 0, life: 0 });
  }
  function triggerWaterSpray(catX: number): void {
    for (const d of sprayDrops) {
      d.life = 0.45 + Math.random() * 0.25;
      d.mesh.visible = true;
      d.mesh.position.set(catX + 1.2, TABLE_TOP_Y + 1.45, 0.9);
      d.vx = -(2.8 + Math.random() * 3.8);
      d.vy = 0.6 + Math.random() * 2.2;
    }
  }

  // DOM References
  const hudEl = document.getElementById('hud')!;
  const vignetteEl = document.getElementById('gaze-vignette')!;
  const floatLayer = document.getElementById('float-bill-layer')!;
  const billEl = document.getElementById('bill-label')!;
  const timerEl = document.getElementById('timer-label')!;
  const propEl = document.getElementById('prop-label')!;
  const heartsRowEl = document.getElementById('hearts-row')!;
  const ownerBannerEl = document.getElementById('owner-banner')!;
  const toastEl = document.getElementById('toast')!;
  const playControlsEl = document.getElementById('play-controls')!;
  const pushBtn = document.getElementById('btn-push') as HTMLButtonElement;
  const batBtn = document.getElementById('btn-bat') as HTMLButtonElement;
  const batFillEl = document.getElementById('bat-fill')!;

  const startShell = document.getElementById('start-shell')!;
  const seedBadge = document.getElementById('seed-badge')!;
  const stageGridEl = document.getElementById('stage-grid')!;
  const startBtnLabelEl = document.getElementById('btn-start-label')!;

  const pauseBtn = document.getElementById('btn-pause') as HTMLButtonElement;
  const pauseOverlay = document.getElementById('pause-overlay')!;

  const resultOverlay = document.getElementById('result-overlay')!;
  const resultStamp = document.getElementById('result-stamp')!;
  const resultTitle = document.getElementById('result-title')!;
  const resultSummary = document.getElementById('result-summary')!;
  const shareCanvas = document.getElementById('share-preview') as HTMLCanvasElement;
  const shareFeedback = document.getElementById('share-feedback')!;
  const nextStageBtn = document.getElementById('btn-next-stage') as HTMLButtonElement;
  const nextStageLabel = document.getElementById('btn-next-label')!;
  const retryModalBtn = document.getElementById('btn-retry-modal') as HTMLButtonElement;

  const muteBtn = document.getElementById('btn-mute')!;
  const muteLabelEl = document.getElementById('mute-label')!;
  const motionBtn = document.getElementById('btn-motion')!;
  const motionLabelEl = document.getElementById('motion-label')!;

  let isPaused = false;

  function setPaused(next: boolean): void {
    isPaused = next;
    pauseOverlay.classList.toggle('hidden', !isPaused);
    if (isPaused) {
      keyPushHeld = false;
      releasePointer();
    }
  }

  function syncMotionBtn(): void {
    motionBtn.setAttribute('aria-pressed', reducedMotion ? 'true' : 'false');
    motionLabelEl.textContent = reducedMotion ? tr('Shake off', '흔들림 꺼짐') : tr('Shake on', '흔들림 켜짐');
  }

  let toastTimer = 0;
  function showToast(msg: string): void {
    toastEl.textContent = msg;
    toastEl.classList.add('show');
    toastTimer = 1.7;
  }

  function spawnFloatingBill(text: string): void {
    const el = document.createElement('div');
    el.className = 'float-bill';
    el.textContent = text;
    el.style.left = `${Math.min(84, Math.max(58, 72))}%`;
    el.style.top = '58%';
    floatLayer.appendChild(el);
    window.setTimeout(() => el.remove(), 980);
  }

  let state: GameState = createInitialState(selectedStageId, urlSeed, urlGhost);

  function renderStageSelector(): void {
    stageGridEl.innerHTML = '';
    for (const st of STAGES) {
      const rec = stageRecords[st.id];
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'stage-plaque';
      btn.setAttribute('role', 'tab');
      btn.setAttribute('aria-selected', st.id === selectedStageId ? 'true' : 'false');
      btn.dataset.stageId = String(st.id);

      const bestMarkup = rec?.cleared
        ? `<span class="stage-best">${tr('Clear', '완료')}</span>`
        : `<span class="stage-lv">${st.queue.length}${tr(' items', '개')} · ${st.timeLimitSec}${tr('s', '초')}</span>`;

      btn.innerHTML = `
        <div class="stage-card-top">
          <span class="stage-lv">${st.difficultyLabel}</span>
          ${bestMarkup}
        </div>
        <div class="stage-name">${st.name}</div>
        <div class="stage-sub">${st.subtitle}</div>
      `;
      btn.addEventListener('click', () => selectStage(st.id));
      stageGridEl.appendChild(btn);
    }

    stageGridEl.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    const active = getStageConfig(selectedStageId);
    startBtnLabelEl.textContent = tr(`Start · ${active.code} ${active.name}`, `${active.code} ${active.name} 시작`);
  }

  function renderHearts(): void {
    heartsRowEl.innerHTML = '';
    for (let i = 0; i < state.stage.maxHearts; i += 1) {
      const lost = i >= state.hearts;
      heartsRowEl.innerHTML += `<svg class="heart-stamp ${lost ? 'lost' : ''}" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z"/></svg>`;
    }
  }

  function clearShards(): void {
    for (const mesh of shardMeshes.values()) {
      scene.remove(mesh);
      (mesh.material as THREE.Material).dispose();
    }
    shardMeshes.clear();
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
    keyPushHeld = false;
    powerBatQueued = false;
    releasePointer();
    clearShards();
    state = createInitialState(selectedStageId, urlSeed, stageId === challenge.stage ? urlGhost : undefined);
    if (autoStart) state.status = 'playing';

    // Swap illustrated table surface for wood / marble / glass stage feel!
    const oldTex = tableMat.map;
    tableMat.map = createIllustratedTableTexture(selectedStageId);
    tableMat.needsUpdate = true;
    oldTex?.dispose();

    renderHearts();
    isPaused = false;
    pauseOverlay.classList.add('hidden');
    hudEl.classList.toggle('is-ready', !autoStart);
    startShell.classList.toggle('hidden', autoStart);
    playControlsEl.classList.toggle('hidden', !autoStart);
    ownerBannerEl.classList.toggle('hidden', !autoStart);
    resultOverlay.classList.add('hidden');
    vignetteEl.className = '';
    shareFeedback.textContent = '';

    renderStageSelector();
    updateHud();
  }

  function updateHud(): void {
    billEl.textContent = formatKrw(state.totalDamageKrw);
    timerEl.textContent = `${state.timeRemainingSec.toFixed(1)}${tr('s', '초')}`;
    timerEl.classList.toggle('low', state.timeRemainingSec <= 8);
    const idxDisplay = Math.min(state.stage.queue.length, state.currentIndex + 1);
    propEl.textContent = `${state.prop.name} (${idxDisplay}/${state.stage.queue.length})`;

    const batReady = Math.max(0, Math.min(100, (1 - state.powerBatCooldown / 1.45) * 100));
    batFillEl.style.width = `${batReady.toFixed(0)}%`;

    if (state.status === 'playing') {
      if (state.ownerPhase === 'watching') {
        ownerBannerEl.textContent = tr("Watching! Paws off!", '집사 감시 중 — 손 떼고 시치미!');
        ownerBannerEl.className = 'watching';
        vignetteEl.className = reducedMotion ? '' : 'watch';
      } else if (state.ownerPhase === 'warning') {
        ownerBannerEl.textContent = tr("Turning! Let go!", '고개 돌리는 중 — 주의!');
        ownerBannerEl.className = 'warning';
        vignetteEl.className = reducedMotion ? '' : 'warn';
      } else {
        ownerBannerEl.textContent =
          state.stage.friction < 3.0 ? tr("Push now! Slippery surface!", '집사 딴짓 중 — 미끄러운 관성 주의!') : tr("Looking away — push now!", '집사 딴짓 중 — 지금 미세요');
        ownerBannerEl.className = '';
        vignetteEl.className = '';
      }
    } else {
      vignetteEl.className = '';
    }
  }

  function openResultCard(record = true): void {
    if (record && state.status === 'cleared') {
      stageRecords = saveStageRecord(state.stageId, state.totalDamageKrw, state.elapsedSec);
      renderStageSelector();
    }
    const isCleared = state.status === 'cleared';
    isPaused = false;
    pauseOverlay.classList.add('hidden');
    resultStamp.textContent = isCleared ? tr("SMASHED", '파손 완료') : state.status === 'caught' ? tr("CAUGHT", '현장 검거') : tr("TIME UP", '시간 초과');
    resultStamp.className = `ink-stamp ${isCleared ? 'cleared' : 'caught'}`;
    resultTitle.textContent = getRankTitle(state);
    resultSummary.textContent = formatResultSummary(state);

    const hasNext = isCleared && state.stageId < STAGES.length;
    nextStageBtn.style.display = hasNext ? 'inline-flex' : 'none';
    if (hasNext) {
      nextStageLabel.textContent = tr("Next", '다음 단계');
      retryModalBtn.className = 'game-btn game-btn-wood';
    } else {
      retryModalBtn.className = 'game-btn game-btn-terracotta';
    }

    drawReceiptCard(shareCanvas, state, isCleared ? receiptCatInnocent : receiptCatCaught);
    toastEl.classList.remove('show');
    toastTimer = 0;
    playControlsEl.classList.add('hidden');
    ownerBannerEl.classList.add('hidden');
    resultOverlay.classList.remove('hidden');
  }

  // Focus-safe keyboard + pointer + touch pads + pointercancel
  let keyPushHeld = false;
  let pointerPushHeld = false;
  let powerBatQueued = false;

  function isInteractiveFocused(): boolean {
    const el = document.activeElement as HTMLElement | null;
    if (!el) return false;
    const tag = el.tagName;
    return tag === 'BUTTON' || tag === 'A' || tag === 'INPUT' || el.getAttribute('role') === 'tab';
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
    if (e.code === 'KeyR' && state.status !== 'ready') {
      e.preventDefault();
      resetRun(true);
      return;
    }
    if ((e.code === 'Space' || e.code === 'Enter') && !e.repeat && !isInteractiveFocused()) {
      if (state.status === 'ready') {
        e.preventDefault();
        resetRun(true);
        keyPushHeld = e.code === 'Space';
        return;
      }
      if (state.status === 'cleared' && state.stageId < STAGES.length) {
        e.preventDefault();
        resetRun(true, state.stageId + 1);
        return;
      }
      if (state.status === 'caught' || state.status === 'timeout' || state.status === 'cleared') {
        e.preventDefault();
        resetRun(true);
        return;
      }
    }
    if (state.status === 'playing') {
      if (e.code === 'Space' || e.code === 'ArrowRight' || e.code === 'KeyD') {
        e.preventDefault();
        keyPushHeld = true;
      }
      if ((e.code === 'ShiftLeft' || e.code === 'ShiftRight' || e.code === 'KeyF') && !e.repeat) {
        powerBatQueued = true;
      }
    }
  });

  window.addEventListener('keyup', (e) => {
    if (e.code === 'Space' || e.code === 'ArrowRight' || e.code === 'KeyD') {
      keyPushHeld = false;
    }
  });

  const releasePointer = (): void => {
    pointerPushHeld = false;
    pushBtn.classList.remove('active');
  };

  let lastCanvasTap = 0;
  renderer.domElement.addEventListener('pointerdown', () => {
    unlockAudio();
    if (state.status !== 'playing') return;
    pointerPushHeld = true;
    const now = performance.now();
    if (now - lastCanvasTap < 270) {
      powerBatQueued = true;
    }
    lastCanvasTap = now;
  });

  pushBtn.addEventListener('pointerdown', (e) => {
    e.stopPropagation();
    unlockAudio();
    pointerPushHeld = true;
    pushBtn.classList.add('active');
  });
  batBtn.addEventListener('pointerdown', (e) => {
    e.stopPropagation();
    unlockAudio();
    powerBatQueued = true;
  });

  window.addEventListener('pointerup', releasePointer);
  window.addEventListener('pointercancel', releasePointer);
  window.addEventListener('blur', () => {
    keyPushHeld = false;
    powerBatQueued = false;
    releasePointer();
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
    const isMuted = toggleMute();
    muteLabelEl.textContent = isMuted ? tr('Sound off', '소리 꺼짐') : tr('Sound on', '소리 켜짐');
  });
  motionBtn.addEventListener('click', () => {
    reducedMotion = !reducedMotion;
    syncMotionBtn();
  });

  document.getElementById('btn-share')!.addEventListener('click', () => {
    const ghost = getEncodedGhost(state);
    const url = buildChallengeUrl(window.location.href, state.seed, state.stageId, ghost);
    const text = `[${document.title} · ${state.stage.code} ${state.stage.name}] ${getRankTitle(state)} — ${tr('Damage', '파손 청구액')} ${formatKrw(state.totalDamageKrw)}!`;

    shareCanvas.toBlob(async (blob) => {
      try {
        if (blob && typeof navigator !== 'undefined' && typeof navigator.share === 'function') {
          const file = new File([blob], `push-it-cat-stage${state.stageId}.png`, { type: 'image/png' });
          if (typeof navigator.canShare === 'function' && navigator.canShare({ files: [file] })) {
            await navigator.share({ title: tr("Push It, Cat!", '집사 몰래 밀어'), text, url, files: [file] });
            shareFeedback.textContent = tr("Receipt PNG and challenge link shared.", '파손 영수증 PNG와 도전 링크를 공유했습니다.');
            return;
          }
        }
      } catch {
        // Fallback below
      }
      const mode = await shareOrCopyResult({ title: tr("Push It, Cat!", '집사 몰래 밀어'), text, url });
      shareFeedback.textContent =
        mode === 'shared'
          ? tr("Share sheet opened.", '공유 창을 열었습니다.')
          : mode === 'copied'
            ? tr("Receipt and challenge link copied.", '청구서 문구와 도전 링크를 복사했습니다.')
            : tr("Use Save to share the receipt image.", '영수증 PNG 버튼으로 이미지를 저장해 공유하세요.');
    }, 'image/png');
  });

  document.getElementById('btn-download-png')!.addEventListener('click', () => {
    const a = document.createElement('a');
    a.download = `push-it-cat-stage${state.stageId}-${state.totalDamageKrw}krw.png`;
    a.href = shareCanvas.toDataURL('image/png');
    a.click();
    shareFeedback.textContent = tr("Receipt PNG saved.", '파손 영수증 PNG를 저장했습니다.');
  });

  window.addEventListener('resize', () => {
    updateCamera();
    renderer.setSize(window.innerWidth, window.innerHeight);
  });

  bindLanguage(() => {
    seedBadge.textContent = `${urlGhost ? tr('GHOST', '고스트') : tr('TODAY', '오늘')} · ${urlSeed}`;
    muteLabelEl.textContent = getAudioState() === 'muted' ? tr('Sound off', '소리 꺼짐') : tr('Sound on', '소리 켜짐');
    syncMotionBtn();
    shareFeedback.textContent = '';
    toastEl.classList.remove('show');
    renderStageSelector();
    updateHud();
    if (!resultOverlay.classList.contains('hidden')) openResultCard(false);
  });
  resetRun(false, selectedStageId);

  function syncShards(): void {
    const activeIds = new Set<number>();
    for (const s of state.shards) {
      activeIds.add(s.id);
      let mesh = shardMeshes.get(s.id);
      if (!mesh) {
        const mat = new THREE.MeshBasicMaterial({ color: s.colorHex });
        mesh = new THREE.Mesh(shardGeo, mat);
        mesh.scale.setScalar(s.size * 1.9);
        scene.add(mesh);
        shardMeshes.set(s.id, mesh);
      }
      // Map floor shatter right underneath the right-side cliff drop!
      mesh.position.set(CLIFF_X + 0.3 + (s.x - 1.62) * 1.4, TABLE_TOP_Y - 1.4 + (s.y + 1.62) * 0.9, 0.8);
      mesh.rotation.z = s.rotZ;
    }
    for (const [id, mesh] of shardMeshes.entries()) {
      if (!activeIds.has(id)) {
        scene.remove(mesh);
        (mesh.material as THREE.Material).dispose();
        shardMeshes.delete(id);
      }
    }
  }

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
    hearts: state.hearts,
    brokenCount: 0,
    totalDamageKrw: 0,
    propProgress: state.propProgress,
    ownerPhase: state.ownerPhase,
    nerveSaves: 0,
    rescueCount: 0,
    audioState: 'uninitialized',
    reducedMotion,
    assetsLoaded: 0,
    player: { x: -1.35, y: TABLE_TOP_Y, z: 0.5, grounded: true },
    render: { drawCalls: 0, triangles: 0 },
    selectStage: (stageId: number) => selectStage(stageId),
    startGame: (stageId?: number) => resetRun(true, stageId ?? selectedStageId),
    triggerRetry: () => resetRun(true, selectedStageId),
    // Unseats the cat at a world position; the core then lets it land, fall or be rescued.
    // z is ignored because every layer of this 2.5D scene has a fixed depth.
    teleport: (x: number, y: number, _z: number) => {
      state.catBody = { x, y, vy: 0 };
    },
    forcePushToEdge: () => {
      if (state.status !== 'playing') resetRun(true, selectedStageId);
      state.ownerPhase = 'away';
      state.ownerTimer = 0;
      state.propProgress = 1.02;
      state.propVel = 0.8;
    },
    forceCatchTest: () => {
      if (state.status !== 'playing') resetRun(true, selectedStageId);
      state.ownerPhase = 'watching';
      state.ownerTimer = 0;
      state.caughtThisWatch = false;
      state.pawExtend = 0.9;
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

  const CAT_PERCH_X = -1.45;
  let smoothCatX = CAT_PERCH_X;
  let ownerPopScale = 1.0;

  function frame(now: number): void {
    requestAnimationFrame(frame);
    const rawDt = (now - lastNow) / 1000;
    lastNow = now;
    if (rawDt > 0) smoothedFps = smoothedFps * 0.9 + (1 / rawDt) * 0.1;

    const clampedDt = Math.min(Math.max(rawDt, 0), MAX_FRAME_DT);
    // Paused time is discarded so resuming never fast-forwards the owner or the timer
    accumulator = isPaused ? 0 : accumulator + clampedDt;

    if (toastTimer > 0) {
      toastTimer -= clampedDt;
      if (toastTimer <= 0) toastEl.classList.remove('show');
    }

    let substeps = 0;
    while (!isPaused && accumulator >= FIXED_DT && substeps < MAX_SUBSTEPS) {
      const pushHeld = keyPushHeld || pointerPushHeld;
      const ev = stepGame(state, { pushHeld, powerBatPressed: powerBatQueued }, FIXED_DT);
      powerBatQueued = false;

      if (state.catBody) smoothCatX = state.catBody.x;
      if (ev.catRescued) {
        smoothCatX = CAT_PERCH_X;
        showToast(tr("Back on the table!", '식탁 위로 다시 올라왔습니다'));
      }

      if (ev.ownerWarned) {
        playOwnerWarningTick(ev.feintDoubleCheck);
        ownerPopScale = 1.08;
      }
      if (ev.feintDoubleCheck) showToast(tr("Fake turn! Another glance!", '속임 동작 — 집사가 다시 돌아봅니다!'));
      if (ev.ownerTurned) {
        playOwnerStareChord();
        ownerPopScale = 1.12;
      }
      if (ev.powerBatted) playPowerBatSlap();
      if (ev.shattered) {
        playShatterCrash(state.prop.kind);
        spawnFloatingBill(`+${formatKrw(ev.shattered.priceKrw)}`);
      }
      if (ev.caught) {
        playCaughtSpritz();
        renderHearts();
        triggerWaterSpray(smoothCatX);
        showToast(tr("Caught! Here comes the spray!", '현행범 발각 — 분무기 물세례!'));
      }
      if (ev.nerveSave) {
        playNervePurr();
        showToast(tr("Close call! You fooled them!", '아슬아슬 시치미 성공!'));
      }
      if (ev.finished === 'cleared') playStageClear();
      if (ev.openResult) openResultCard();

      accumulator -= FIXED_DT;
      substeps += 1;
    }

    // 1. Scale background room cleanly to cover any viewport aspect ratio (1440px landscape & 390px portrait!)
    const bgAspect = 1600 / 820;
    const neededW = viewHalfW * 2.15;
    const neededH = viewHalfH * 2.15;
    if (neededW / neededH > bgAspect) {
      bgMesh.scale.set(neededW / BG_W, neededW / bgAspect / BG_H, 1);
    } else {
      bgMesh.scale.set((neededH * bgAspect) / BG_W, neededH / BG_H, 1);
    }

    // 2. Fragile prop placement & dramatic cliff-edge teeter pivot!
    const propSize = PROP_SIZES[state.prop.kind];
    propMat.map = propTex[state.prop.kind];
    propMesh.scale.set(propSize.w, propSize.h, 1);
    propMesh.position.set(0, propSize.h * 0.5, 0);

    const propX = -0.35 + state.propProgress * (CLIFF_X + 0.35);
    const propY = TABLE_TOP_Y + 0.04 + state.propY * 1.25;
    propPivot.visible = state.respawnTimer <= 0;
    propPivot.position.set(propX, propY, 0.4);
    propPivot.rotation.z = state.propTiltRad;

    propShadow.visible = !state.propFalling && state.respawnTimer <= 0;
    propShadow.scale.set(propSize.w * 0.95, 1, 1);
    propShadow.position.set(Math.min(CLIFF_X - 0.12, propX), TABLE_TOP_Y + 0.03, 0.15);

    // 3. Expressive Studio-Illustrated Cat Pose & Spring Squash/Stretch!
    const isShocked = state.catShockTimer > 0;
    const isSneaking = !isShocked && state.pawExtend > 0.18;
    const poseKey = isShocked ? 'caught' : isSneaking ? 'sneak' : 'innocent';
    const cSize = CAT_SIZES[poseKey];
    catMat.map = catTex[poseKey];

    // Cat slides naturally behind the prop so its stretched paw literally touches the cup/vase!
    const targetCatX = isSneaking
      ? Math.min(CLIFF_X - 1.55, propX - cSize.w * 0.46 - propSize.w * 0.32)
      : Math.min(CLIFF_X - 1.85, Math.max(-1.85, propX - 1.42));
    if (!state.catBody) smoothCatX += (targetCatX - smoothCatX) * Math.min(1, clampedDt * 12);
    const catFeetY = state.catBody ? state.catBody.y : TABLE_TOP_Y;

    const breath = reducedMotion ? 0 : Math.sin(now * 0.0032) * 0.024;
    const shockHop = isShocked && !reducedMotion ? Math.abs(Math.sin(state.catShockTimer * 18)) * 0.24 : 0;
    const nudgeRecoil = isSneaking && !reducedMotion ? Math.sin(now * 0.018) * 0.04 : 0;

    catMesh.scale.set(cSize.w * (1 - breath * 0.5), cSize.h * (1 + breath), 1);
    catMesh.position.set(smoothCatX + nudgeRecoil, catFeetY + cSize.h * 0.48 + shockHop, 0.5);
    catShadow.visible = !state.catBody;
    catShadow.position.set(smoothCatX, TABLE_TOP_Y + 0.02, 0.15);
    catShadow.scale.set(cSize.w * 0.72, 1, 1);

    // 4. Owner Pose Behind Kitchen Counter + Sweeping Gaze Spotlight
    ownerPopScale += (1.0 - ownerPopScale) * Math.min(1, clampedDt * 10);
    const oKey = state.ownerPhase;
    const oSize = OWNER_SIZES[oKey];
    ownerMat.map = ownerTex[oKey];
    // Anchor her waist below the counter edge. In portrait the room is drawn larger, so she is too,
    // and she stands to the right of the cliff where the counter is clear.
    const isPortrait = viewHalfH > 3.5;
    const ownerScale = (isPortrait ? 1.35 : 1) * ownerPopScale;
    const ownerH = oSize.h * ownerScale;
    const ownerX = isPortrait ? 2.15 : 1.15;
    const counterTopY = bgMesh.position.y + (0.5 - COUNTER_UV.top) * BG_H * bgMesh.scale.y;
    const ownerBaseY = counterTopY - ownerH * 0.09 + ownerH / 2;
    ownerMesh.scale.set(oSize.w * ownerScale, ownerH, 1);
    ownerMesh.position.set(ownerX, ownerBaseY, -3.5);
    gazeCone.position.set(ownerX, ownerBaseY + ownerH * 0.14, -2.2);
    alertGroup.position.set(ownerX, ownerBaseY + ownerH * 0.5 + 0.23, -2.0);

    if (oKey === 'warning') {
      roomDimMat.opacity += (0.12 - roomDimMat.opacity) * Math.min(1, clampedDt * 10);
      gazeMat.color.setHex(0xd97706);
      gazeMat.opacity = 0.20 + Math.sin(now * 0.028) * 0.07;
      alertBarMat.color.setHex(0xf59e0b);
      alertGroup.visible = true;
    } else if (oKey === 'watching') {
      roomDimMat.opacity += (0.28 - roomDimMat.opacity) * Math.min(1, clampedDt * 14);
      gazeMat.color.setHex(0xc82333);
      gazeMat.opacity = 0.26;
      alertBarMat.color.setHex(0xef4444);
      alertGroup.visible = true;
    } else {
      roomDimMat.opacity += (0 - roomDimMat.opacity) * Math.min(1, clampedDt * 8);
      gazeMat.opacity = 0;
      alertGroup.visible = false;
    }

    // 5. Floating afternoon sunbeam dust motes & spray droplets
    for (const m of motes) {
      if (!reducedMotion) {
        m.mesh.position.x = m.bx + Math.sin(now * 0.0005 * m.sp + m.ph) * 0.28;
        m.mesh.position.y = m.by + Math.cos(now * 0.0006 * m.sp + m.ph) * 0.18;
      }
    }
    for (const d of sprayDrops) {
      if (d.life > 0) {
        d.life -= clampedDt;
        d.vy -= 9.5 * clampedDt;
        d.mesh.position.x += d.vx * clampedDt;
        d.mesh.position.y += d.vy * clampedDt;
        if (d.life <= 0) d.mesh.visible = false;
      }
    }

    syncShards();

    // Subtle 2.5D parallax & Trauma^2 camera shake
    const parallaxX = reducedMotion ? 0 : (smoothCatX + 1.45) * 0.08;
    const shake = reducedMotion ? 0 : state.cameraTrauma * state.cameraTrauma;
    camera.position.set(
      parallaxX + (Math.random() - 0.5) * shake * 0.28,
      (Math.random() - 0.5) * shake * 0.22,
      10,
    );
    bgMesh.position.x = -parallaxX * 0.55;

    renderer.render(scene, camera);
    updateHud();

    if (window.__GAME_DIAGNOSTICS__) {
      window.__GAME_DIAGNOSTICS__.status = state.status;
      window.__GAME_DIAGNOSTICS__.stageId = state.stageId;
      window.__GAME_DIAGNOSTICS__.stageName = state.stage.name;
      window.__GAME_DIAGNOSTICS__.fps = Math.round(smoothedFps);
      window.__GAME_DIAGNOSTICS__.fixedTicks = state.tick;
      window.__GAME_DIAGNOSTICS__.hearts = state.hearts;
      window.__GAME_DIAGNOSTICS__.brokenCount = state.brokenItems.length;
      window.__GAME_DIAGNOSTICS__.totalDamageKrw = state.totalDamageKrw;
      window.__GAME_DIAGNOSTICS__.propProgress = Number(state.propProgress.toFixed(2));
      window.__GAME_DIAGNOSTICS__.ownerPhase = state.ownerPhase;
      window.__GAME_DIAGNOSTICS__.nerveSaves = state.nerveSaves;
      window.__GAME_DIAGNOSTICS__.rescueCount = state.rescueCount;
      window.__GAME_DIAGNOSTICS__.audioState = getAudioState();
      window.__GAME_DIAGNOSTICS__.reducedMotion = reducedMotion;
      window.__GAME_DIAGNOSTICS__.assetsLoaded = assetsLoaded;
      window.__GAME_DIAGNOSTICS__.player.x = Number(smoothCatX.toFixed(2));
      window.__GAME_DIAGNOSTICS__.player.y = Number(catFeetY.toFixed(2));
      window.__GAME_DIAGNOSTICS__.player.grounded = state.catBody === null;
      window.__GAME_DIAGNOSTICS__.render.drawCalls = renderer.info.render.calls;
      window.__GAME_DIAGNOSTICS__.render.triangles = renderer.info.render.triangles;
    }
  }

  requestAnimationFrame(frame);
}

bootstrap();
