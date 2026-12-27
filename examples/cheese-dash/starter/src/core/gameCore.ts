import { tr } from '../i18n';
import {
  makeInitialCheesePolygon,
  polygonArea,
  polygonBounds,
  polygonCentroid,
  sliceCheesePolygon,
  type Vec2,
} from './slicer';
import {
  createKeyedRng,
  decodeGhostInputs,
  encodeGhostInputs,
  getDailySeedUTC,
  EscalationDirector,
  type EscalationBeat,
} from '../runtime/viralLoop';

export const GAME_VERSION = '2.1.0';
export const FIXED_DT = 1 / 60;
export const BOARD_HALF_WIDTH = 2.45;
export const AFTERMATH_HOLD_SEC = 0.35;
export const KILL_PLANE_Y = -25.0;
/** Board mesh footprint along Z (17m block centred at z=-2.4 in main.ts). */
export const BOARD_MIN_Z = -10.9;
export const BOARD_MAX_Z = 6.1;
/** The block keeps its footing until its whole half-width has left the board. */
const FOOTING_OVERHANG_M = 0.6;
const FALL_GRAVITY = 18.5;

export interface StageConfig {
  id: number;
  code: string;
  name: string;
  subtitle: string;
  difficultyLabel: string;
  goalDistanceM: number;
  minSurvivalPct: number;
  baseSpeedMps: number;
  baseTelegraphSec: number;
  minTelegraphSec: number;
  baseWaveIntervalSec: number;
  minWaveIntervalSec: number;
  maxAngleRad: number;
  safeGapM: number;
  predictChance: number;
  doubleChance: number;
  crossChance: number;
  comboChance: number;
  comboCount: number;
  sweepChance: number;
  feintChance: number;
}

export const STAGES: readonly StageConfig[] = [
  {
    id: 1,
    get code() { return tr('STAGE 01', '스테이지 01'); },
    get name() { return tr('Breakfast', '조식 도마'); },
    get subtitle() { return tr('Chops and angled cuts', '수직 찹 · 가벼운 사선'); },
    get difficultyLabel() { return tr('Lv.1', '1단계'); },
    goalDistanceM: 3.0,
    minSurvivalPct: 15,
    baseSpeedMps: 0.115,
    baseTelegraphSec: 0.68,
    minTelegraphSec: 0.52,
    baseWaveIntervalSec: 1.06,
    minWaveIntervalSec: 0.78,
    maxAngleRad: 0.24,
    safeGapM: 1.48,
    predictChance: 0.18,
    doubleChance: 0.20,
    crossChance: 0.0,
    comboChance: 0.0,
    comboCount: 2,
    sweepChance: 0.0,
    feintChance: 0.0,
  },
  {
    id: 2,
    get code() { return tr('STAGE 02', '스테이지 02'); },
    get name() { return tr('Lunch Rush', '런치 러시'); },
    get subtitle() { return tr('Aimed cuts and pincers', '예측 조준 · 더블 핀셋 협공'); },
    get difficultyLabel() { return tr('Lv.2', '2단계'); },
    goalDistanceM: 4.0,
    minSurvivalPct: 15,
    baseSpeedMps: 0.132,
    baseTelegraphSec: 0.58,
    minTelegraphSec: 0.45,
    baseWaveIntervalSec: 0.94,
    minWaveIntervalSec: 0.68,
    maxAngleRad: 0.42,
    safeGapM: 1.28,
    predictChance: 0.48,
    doubleChance: 0.52,
    crossChance: 0.16,
    comboChance: 0.18,
    comboCount: 2,
    sweepChance: 0.0,
    feintChance: 0.0,
  },
  {
    id: 3,
    get code() { return tr('STAGE 03', '스테이지 03'); },
    get name() { return tr('Cross Cuts', '다이닝 크로스'); },
    get subtitle() { return tr('Cross cuts in threes', 'X자 교차 사선 · 3연타 콤보'); },
    get difficultyLabel() { return tr('Lv.3', '3단계'); },
    goalDistanceM: 5.0,
    minSurvivalPct: 15,
    baseSpeedMps: 0.146,
    baseTelegraphSec: 0.52,
    minTelegraphSec: 0.41,
    baseWaveIntervalSec: 0.86,
    minWaveIntervalSec: 0.62,
    maxAngleRad: 0.62,
    safeGapM: 1.18,
    predictChance: 0.62,
    doubleChance: 0.42,
    crossChance: 0.48,
    comboChance: 0.44,
    comboCount: 3,
    sweepChance: 0.15,
    feintChance: 0.0,
  },
  {
    id: 4,
    get code() { return tr('STAGE 04', '스테이지 04'); },
    get name() { return tr('Omakase', '미슐랭 오마카세'); },
    get subtitle() { return tr('Side sweeps, tight gaps', '횡이동 슬라이드 베기 · 좁은 안전폭'); },
    get difficultyLabel() { return tr('Lv.4', '4단계'); },
    goalDistanceM: 6.0,
    minSurvivalPct: 18,
    baseSpeedMps: 0.158,
    baseTelegraphSec: 0.47,
    minTelegraphSec: 0.37,
    baseWaveIntervalSec: 0.78,
    minWaveIntervalSec: 0.56,
    maxAngleRad: 0.68,
    safeGapM: 1.06,
    predictChance: 0.74,
    doubleChance: 0.55,
    crossChance: 0.45,
    comboChance: 0.52,
    comboCount: 3,
    sweepChance: 0.48,
    feintChance: 0.20,
  },
  {
    id: 5,
    get code() { return tr('STAGE 05', '스테이지 05'); },
    get name() { return tr('Inferno', '지옥도마'); },
    get subtitle() { return tr('Feints · 4 hits · 20% min', '미끼 페인트 · 4연타 블리츠 · 하한 20%'); },
    get difficultyLabel() { return tr('Lv.5', '5단계'); },
    goalDistanceM: 7.5,
    minSurvivalPct: 20,
    baseSpeedMps: 0.172,
    baseTelegraphSec: 0.42,
    minTelegraphSec: 0.33,
    baseWaveIntervalSec: 0.70,
    minWaveIntervalSec: 0.49,
    maxAngleRad: 0.74,
    safeGapM: 0.98,
    predictChance: 0.84,
    doubleChance: 0.62,
    crossChance: 0.52,
    comboChance: 0.65,
    comboCount: 4,
    sweepChance: 0.56,
    feintChance: 0.42,
  },
];

export function getStageConfig(stageId: number): StageConfig {
  return STAGES.find((s) => s.id === stageId) ?? STAGES[0];
}

export type GameStatus = 'ready' | 'playing' | 'escaped' | 'melted';

export interface KnifeHazard {
  id: number;
  x: number;
  z: number;
  angleRad: number;
  phase: 'telegraph' | 'slam' | 'recover';
  timer: number;
  telegraphDuration: number;
  hasCut: boolean;
  sweepVx: number;
  isFeint: boolean;
  feintTriggered: boolean;
}

export interface SlicedScrap {
  id: number;
  polygon: Vec2[];
  x: number;
  y: number;
  z: number;
  vx: number;
  vy: number;
  vz: number;
  rotX: number;
  rotY: number;
  rotZ: number;
  vRotX: number;
  vRotY: number;
  vRotZ: number;
  age: number;
}

export interface BoardScar {
  id: number;
  x: number;
  z: number;
  angleRad: number;
  age: number;
}

export interface PlayerInput {
  moveAxis: number; // -1..1
  targetX: number | null;
  dashPressed: boolean;
}

export interface StepEvents {
  telegraphSpawned: boolean;
  feintSwitched: boolean;
  sliced: boolean;
  cutRatio: number;
  dashed: boolean;
  perfectDashDodge: boolean;
  beatFired: EscalationBeat | null;
  finished: 'escaped' | 'melted' | null;
  openResult: boolean;
  rescued: boolean;
  newScrap: SlicedScrap | null;
}

export interface GameState {
  status: GameStatus;
  stageId: number;
  stage: StageConfig;
  seed: string;
  tick: number;
  elapsedSec: number;
  distanceM: number;
  boardSpeedMps: number;
  escalationLevel: number;
  director: EscalationDirector<(typeof PROGRESS_BEATS)[number]>;
  readonly phaseLabel: string;

  // Aftermath hold (250-400ms so the lethal/finish frame stays visible before result sheet opens)
  aftermathTimer: number;
  resultOpened: boolean;

  // Player cheese state
  playerX: number;
  playerY: number; // height above the board surface, 0 while grounded
  playerZ: number;
  playerVx: number;
  playerVy: number;
  polygon: Vec2[];
  initialArea: number;
  remainingPct: number;
  dashCooldown: number;
  dashTimer: number;
  invulnTimer: number;
  dodgeBias: number;

  // Hazards, flying scraps, & etched board cut scars
  knives: KnifeHazard[];
  scraps: SlicedScrap[];
  scars: BoardScar[];
  nextEntityId: number;
  spawnCooldown: number;

  // Juice & metrics
  hitstopTimer: number;
  cameraTrauma: number;
  dodgeFlashTimer: number;
  slicesTaken: number;
  perfectDodges: number;
  rescueCount: number;

  // Ghost recording / replay (-2 dash left, -1 left, 0 idle, +1 right, +2 dash right)
  recordedInputs: number[];
  ghostInputs: number[];
  ghostX: number | null;

  // Deterministic keyed RNG
  rng: (streamName: string) => number;
}

export interface StageRecord {
  cleared: boolean;
  bestPct: number;
  bestTimeSec: number | null;
}

const STORAGE_KEY = 'cheese_dash_stage_records_v2';

export function loadStageRecords(): Record<number, StageRecord> {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return {};
    const parsed: unknown = JSON.parse(raw);
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return {};
    const records: Record<number, StageRecord> = {};
    for (const { id } of STAGES) {
      const row = (parsed as Record<number, StageRecord>)[id];
      if (row && typeof row.cleared === 'boolean' && Number.isFinite(row.bestPct) &&
          (row.bestTimeSec === null || Number.isFinite(row.bestTimeSec))) {
        records[id] = row;
      }
    }
    return records;
  } catch {
    return {};
  }
}

export function saveStageRecord(
  stageId: number,
  remainingPct: number,
  elapsedSec: number,
): Record<number, StageRecord> {
  const records = loadStageRecords();
  const prev = records[stageId] ?? { cleared: false, bestPct: 0, bestTimeSec: null };
  records[stageId] = {
    cleared: true,
    bestPct: Math.max(prev.bestPct, remainingPct),
    bestTimeSec: prev.bestTimeSec === null ? elapsedSec : Math.min(prev.bestTimeSec, elapsedSec),
  };
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(records));
  } catch {
    // Ignore storage quota / private mode
  }
  return records;
}

// Progress-based escalation beats (guarantees EVERY stage, including Stage 1, hits all 3 phases!)
const PROGRESS_BEATS: readonly { atPct: number; level: number; beat: EscalationBeat; mult: number; phase: string }[] = [
  {
    atPct: 0.30,
    level: 1,
    beat: { atSec: 7, id: 'tempo_up', get label() { return tr('Faster chops!', '템포 상승 — 칼질 간격 단축'); } },
    mult: 1.12,
    get phase() { return tr('Speed up', '템포 상승'); },
  },
  {
    atPct: 0.60,
    level: 2,
    beat: { atSec: 15, id: 'signature_rush', get label() { return tr('Chef’s special — mixed cuts!', '셰프 본기 발동 — 복합 패턴 전개'); } },
    mult: 1.24,
    get phase() { return tr('Mixed cuts', '복합 패턴'); },
  },
  {
    atPct: 0.82,
    level: 3,
    beat: { atSec: 24, id: 'chef_frenzy', get label() { return tr('Final frenzy — hang on!', '파이널 프렌지 — 끝까지 버티세요'); } },
    mult: 1.35,
    get phase() { return tr('Final frenzy', '파이널 프렌지'); },
  },
];

export function getRankTitle(status: GameStatus, remainingPct: number, stageId: number): string {
  if (status === 'melted') return tr("Fondue for Dinner", '치즈 퐁듀 엔딩');
  if (remainingPct >= 95) return stageId >= 5 ? tr("Legendary Whole Wheel", '전설의 미슐랭 통치즈') : tr("Flawless Cheddar", '흠집 없는 숙성 체다');
  if (remainingPct >= 75) return tr("Board Acrobat", '도마 위 곡예사');
  if (remainingPct >= 45) return tr("Surviving Sliver", '아슬아슬 생존 조각');
  return tr("One Miracle Bite", '기적의 한 입 치즈');
}

export function formatNearMissSummary(state: GameState): string {
  const leftCm = Math.max(1, Math.round((state.stage.goalDistanceM - state.distanceM) * 100));
  if (state.status === 'escaped') {
    return tr(
      `${state.stage.code} ${state.stage.name} cleared · ${state.remainingPct}% left · Hits: ${state.slicesTaken}`,
      `${state.stage.code} ${state.stage.name} 돌파 · 치즈 ${state.remainingPct}% 생존 (${state.slicesTaken}회 피격)`,
    );
  }
  return tr(
    `Fondue just ${leftCm} cm from the finish! ${state.remainingPct}% left · Minimum ${state.stage.minSurvivalPct}%`,
    `목표까지 단 ${leftCm}cm 앞에서 퐁듀가 되었습니다 (${state.remainingPct}% 남음 · 하한 ${state.stage.minSurvivalPct}%)`,
  );
}

export function createInitialState(
  stageId = 1,
  seed?: string,
  ghostEncoded?: string,
): GameState {
  const stage = getStageConfig(stageId);
  const resolvedSeed = seed || getDailySeedUTC();
  const poly = makeInitialCheesePolygon(0.56, 0.44);
  const initialArea = polygonArea(poly);
  const ghostInputs = ghostEncoded ? decodeGhostInputs(ghostEncoded) : [];

  return {
    status: 'ready',
    stageId: stage.id,
    stage,
    seed: resolvedSeed,
    tick: 0,
    elapsedSec: 0,
    distanceM: 0,
    boardSpeedMps: stage.baseSpeedMps,
    escalationLevel: 0,
    director: new EscalationDirector(PROGRESS_BEATS),
    get phaseLabel() {
      const phase = PROGRESS_BEATS[this.escalationLevel - 1]?.phase ?? this.stage.name;
      return `${this.stage.code} · ${phase}`;
    },
    aftermathTimer: 0,
    resultOpened: false,
    playerX: 0,
    playerY: 0,
    playerZ: 0,
    playerVx: 0,
    playerVy: 0,
    polygon: poly,
    initialArea,
    remainingPct: 100,
    dashCooldown: 0,
    dashTimer: 0,
    invulnTimer: 0,
    dodgeBias: 0,
    knives: [],
    scraps: [],
    scars: [],
    nextEntityId: 1,
    spawnCooldown: 0.52,
    hitstopTimer: 0,
    cameraTrauma: 0,
    dodgeFlashTimer: 0,
    slicesTaken: 0,
    perfectDodges: 0,
    rescueCount: 0,
    recordedInputs: [],
    ghostInputs,
    ghostX: ghostInputs.length > 0 ? 0 : null,
    rng: createKeyedRng(`${GAME_VERSION}:s${stage.id}`, resolvedSeed),
  };
}

function clampBoardX(x: number, margin = 0.42): number {
  return Math.max(-BOARD_HALF_WIDTH + margin, Math.min(BOARD_HALF_WIDTH - margin, x));
}

function spawnKnifeWave(state: GameState): boolean {
  const rng = state.rng;
  const st = state.stage;
  const progress = Math.min(1, state.distanceM / st.goalDistanceM);
  const lvlBoost = state.escalationLevel * 0.08 + progress * 0.18;

  const telegraph = Math.max(
    st.minTelegraphSec,
    st.baseTelegraphSec * (1 - lvlBoost * 0.48),
  );
  const angleLimit = st.maxAngleRad * (0.65 + progress * 0.35);

  const lead =
    rng('pred') < st.predictChance + state.escalationLevel * 0.06
      ? state.playerVx * 0.24 + state.dodgeBias * 0.65
      : (rng('spread') - 0.5) * 0.9;
  const primaryX = clampBoardX(state.playerX + lead);
  const primaryAngle = (rng('ang1') - 0.5) * 2 * angleLimit;

  const roll = rng('pattern');

  // Pattern A: Feint Fake-Out Blade (Stage 4-5)
  if (st.feintChance > 0 && roll < st.feintChance * (0.7 + progress * 0.45)) {
    state.knives.push({
      id: state.nextEntityId++,
      x: primaryX,
      z: (rng('fz') - 0.5) * 0.2,
      angleRad: primaryAngle,
      phase: 'telegraph',
      timer: 0,
      telegraphDuration: telegraph * 1.05,
      hasCut: false,
      sweepVx: 0,
      isFeint: true,
      feintTriggered: false,
    });
    return true;
  }

  // Pattern B: Multi-Beat Staggered Rhythm Combo (Stage 2-5)
  if (st.comboChance > 0 && roll < st.feintChance + st.comboChance * 0.55) {
    const count = st.comboCount;
    const sweepDir = state.playerX >= 0 ? -1 : 1;
    const stepSpacing = Math.max(0.88, st.safeGapM * 0.78);
    const startX = clampBoardX(state.playerX - sweepDir * 0.25, 0.48);
    for (let i = 0; i < count; i += 1) {
      const bx = clampBoardX(startX + sweepDir * i * stepSpacing * 0.72, 0.45);
      state.knives.push({
        id: state.nextEntityId++,
        x: bx,
        z: (rng('cz') - 0.5) * 0.24,
        angleRad: (rng('ca') - 0.5) * angleLimit * 1.1,
        phase: 'telegraph',
        timer: -i * (0.20 - state.escalationLevel * 0.02),
        telegraphDuration: telegraph * 0.96,
        hasCut: false,
        sweepVx: 0,
        isFeint: false,
        feintTriggered: false,
      });
    }
    return true;
  }

  // Pattern C: X-Cross Scissor Cut (Stage 3-5)
  if (st.crossChance > 0 && roll < st.feintChance + st.comboChance * 0.55 + st.crossChance * 0.5) {
    const tilt = 0.38 + rng('xtilt') * 0.28;
    const center = clampBoardX(primaryX, 0.72);
    state.knives.push({
      id: state.nextEntityId++,
      x: center,
      z: 0,
      angleRad: tilt,
      phase: 'telegraph',
      timer: 0,
      telegraphDuration: telegraph * 1.04,
      hasCut: false,
      sweepVx: 0,
      isFeint: false,
      feintTriggered: false,
    });
    state.knives.push({
      id: state.nextEntityId++,
      x: center,
      z: 0,
      angleRad: -tilt,
      phase: 'telegraph',
      timer: -0.09,
      telegraphDuration: telegraph * 1.04,
      hasCut: false,
      sweepVx: 0,
      isFeint: false,
      feintTriggered: false,
    });
    return true;
  }

  // Pattern D: Sweeping Side-Slide Slash (Stage 3-5)
  const doSweep = st.sweepChance > 0 && rng('sweep') < st.sweepChance;
  const sweepDir = primaryX > 0 ? -1 : 1;
  const sweepVx = doSweep ? sweepDir * (1.35 + st.id * 0.22) : 0;

  state.knives.push({
    id: state.nextEntityId++,
    x: primaryX,
    z: (rng('z1') - 0.5) * 0.25,
    angleRad: primaryAngle,
    phase: 'telegraph',
    timer: 0,
    telegraphDuration: doSweep ? telegraph * 1.14 : telegraph,
    hasCut: false,
    sweepVx,
    isFeint: false,
    feintTriggered: false,
  });

  // Pattern E: Double Pincer Blades with provable safe gap
  const effectiveDouble = st.doubleChance + (state.escalationLevel >= 2 ? 0.16 : 0);
  if (rng('dbl') < effectiveDouble) {
    const side = primaryX >= 0 ? -1 : 1;
    const secondX = clampBoardX(primaryX + side * (st.safeGapM + rng('gap') * 0.42), 0.38);
    state.knives.push({
      id: state.nextEntityId++,
      x: secondX,
      z: (rng('z2') - 0.5) * 0.22,
      angleRad: (rng('ang2') - 0.5) * 2 * angleLimit,
      phase: 'telegraph',
      timer: -0.10,
      telegraphDuration: telegraph,
      hasCut: false,
      sweepVx: 0,
      isFeint: false,
      feintTriggered: false,
    });
  }

  return true;
}

export function isPlayerGrounded(state: GameState): boolean {
  return (
    state.playerY === 0 &&
    Math.abs(state.playerX) <= BOARD_HALF_WIDTH + FOOTING_OVERHANG_M &&
    state.playerZ >= BOARD_MIN_Z &&
    state.playerZ <= BOARD_MAX_Z
  );
}

/**
 * Vertical body step. A block that is above or outside the board falls under gravity, lands if the
 * board is beneath it, and is returned to the start lane once it crosses the kill plane.
 * Returns true while the block has no footing.
 */
function stepPlayerBody(state: GameState, events: StepEvents, dt: number): boolean {
  if (isPlayerGrounded(state)) {
    // Settle back onto the cutting line after landing away from it
    state.playerZ = Math.abs(state.playerZ) < 0.002 ? 0 : state.playerZ * Math.exp(-9 * dt);
    return false;
  }

  const wasAboveBoard = state.playerY >= 0;
  state.playerVy -= FALL_GRAVITY * dt;
  state.playerY += state.playerVy * dt;

  if (state.playerY <= KILL_PLANE_Y) {
    state.playerX = 0;
    state.playerY = 0;
    state.playerZ = 0;
    state.playerVx = 0;
    state.playerVy = 0;
    state.dashTimer = 0;
    state.knives = []; // never drop the block back under a blade that is already falling
    state.spawnCooldown = Math.max(state.spawnCooldown, 0.6);
    state.rescueCount += 1;
    events.rescued = true;
    return false;
  }

  const overBoard =
    Math.abs(state.playerX) <= BOARD_HALF_WIDTH + FOOTING_OVERHANG_M &&
    state.playerZ >= BOARD_MIN_Z &&
    state.playerZ <= BOARD_MAX_Z;
  if (wasAboveBoard && overBoard && state.playerY <= 0) {
    state.playerY = 0;
    state.playerVy = 0;
    return false;
  }
  return true;
}

export function stepGame(state: GameState, input: PlayerInput, dt = FIXED_DT): StepEvents {
  const events: StepEvents = {
    telegraphSpawned: false,
    feintSwitched: false,
    sliced: false,
    cutRatio: 0,
    dashed: false,
    perfectDashDodge: false,
    beatFired: null,
    finished: null,
    openResult: false,
    rescued: false,
    newScrap: null,
  };

  const airborne = stepPlayerBody(state, events, dt);

  state.cameraTrauma = Math.max(0, state.cameraTrauma - dt * 2.3);
  state.dodgeFlashTimer = Math.max(0, state.dodgeFlashTimer - dt);

  for (const scrap of state.scraps) {
    scrap.age += dt;
    scrap.vy -= 18.5 * dt;
    scrap.x += scrap.vx * dt;
    scrap.y += scrap.vy * dt;
    scrap.z += scrap.vz * dt;
    scrap.rotX += scrap.vRotX * dt;
    scrap.rotY += scrap.vRotY * dt;
    scrap.rotZ += scrap.vRotZ * dt;
  }
  state.scraps = state.scraps.filter((s) => s.age < 2.2 && s.y > -6);

  // Aftermath hold after melted/escaped so the final cut & flying chunk are clearly seen!
  if (state.status === 'escaped' || state.status === 'melted') {
    if (!state.resultOpened) {
      state.aftermathTimer = Math.max(0, state.aftermathTimer - dt);
      if (state.aftermathTimer <= 0) {
        state.resultOpened = true;
        events.openResult = true;
      }
    }
    return events;
  }

  // The run clock, blades and ghost recording hold while the block is off the board
  if (state.status !== 'playing' || airborne) {
    return events;
  }

  const boardScrollDeltaZ = state.boardSpeedMps * dt * 24;
  for (const scar of state.scars) {
    scar.z += boardScrollDeltaZ;
    scar.age += dt;
  }
  state.scars = state.scars.filter((s) => s.z < 6.5 && s.age < 10);

  if (state.hitstopTimer > 0) {
    state.hitstopTimer = Math.max(0, state.hitstopTimer - dt);
    return events;
  }

  state.tick += 1;
  state.elapsedSec += dt;

  // Progress-scaled escalation beats so every stage hits all 3 phases reliably
  const progress = state.distanceM / state.stage.goalDistanceM;
  const beat = state.director.step(progress);
  if (beat) {
    state.escalationLevel = beat.level;
    state.boardSpeedMps = state.stage.baseSpeedMps * beat.mult;
    events.beatFired = beat.beat;
  }

  state.dashCooldown = Math.max(0, state.dashCooldown - dt);
  state.dashTimer = Math.max(0, state.dashTimer - dt);
  state.invulnTimer = Math.max(0, state.invulnTimer - dt);

  let axis = Math.max(-1, Math.min(1, input.moveAxis));
  if (input.targetX !== null && Math.abs(axis) < 0.05) {
    const diff = input.targetX - state.playerX;
    axis = Math.max(-1, Math.min(1, diff * 3.1));
  }

  const moveSpeed = 6.2;
  const dashSpeed = 13.4;

  if (input.dashPressed && state.dashCooldown <= 0) {
    const dir = Math.abs(axis) > 0.1 ? Math.sign(axis) : state.playerX >= 0 ? -1 : 1;
    state.dashTimer = 0.14;
    state.dashCooldown = 1.05;
    state.invulnTimer = 0.14;
    state.playerVx = dir * dashSpeed;
    events.dashed = true;
  }

  if (state.dashTimer <= 0) {
    const desiredVx = axis * moveSpeed;
    state.playerVx += (desiredVx - state.playerVx) * Math.min(1, dt * 20);
  }
  state.playerX += state.playerVx * dt;

  // Quantize including dash impulse (-2/+2) so URL ghost replays dashes accurately!
  const qInput =
    state.dashTimer > 0
      ? Math.sign(state.playerVx) * 2
      : state.playerVx < -1.2
        ? -1
        : state.playerVx > 1.2
          ? 1
          : 0;
  state.recordedInputs.push(qInput);
  if (state.ghostInputs.length > 0 && state.ghostX !== null) {
    const gIn = state.ghostInputs[Math.min(state.tick - 1, state.ghostInputs.length - 1)] ?? 0;
    const gVel = Math.abs(gIn) >= 2 ? Math.sign(gIn) * dashSpeed : gIn * moveSpeed;
    state.ghostX = clampBoardX(state.ghostX + gVel * dt, 0.45);
  }

  if (Math.abs(state.playerVx) > 1.4) {
    state.dodgeBias = state.dodgeBias * 0.94 + Math.sign(state.playerVx) * 0.06;
  }

  const bounds = polygonBounds(state.polygon);
  const leftMargin = Math.max(0.16, -bounds.minX);
  const rightMargin = Math.max(0.16, bounds.maxX);
  state.playerX = Math.max(
    -BOARD_HALF_WIDTH + leftMargin,
    Math.min(BOARD_HALF_WIDTH - rightMargin, state.playerX),
  );

  // Forward progress
  state.distanceM = Math.min(state.stage.goalDistanceM, state.distanceM + state.boardSpeedMps * dt);
  if (state.distanceM >= state.stage.goalDistanceM) {
    state.status = 'escaped';
    state.aftermathTimer = AFTERMATH_HOLD_SEC;
    state.resultOpened = false;
    events.finished = 'escaped';
    return events;
  }

  // Spawn waves
  state.spawnCooldown -= dt;
  if (state.spawnCooldown <= 0) {
    events.telegraphSpawned = spawnKnifeWave(state);
    const interval = Math.max(
      state.stage.minWaveIntervalSec,
      state.stage.baseWaveIntervalSec -
        (state.stage.baseWaveIntervalSec - state.stage.minWaveIntervalSec) *
          Math.min(1, progress * 0.7 + state.escalationLevel * 0.16),
    );
    state.spawnCooldown = interval + state.rng('cd') * 0.14;
  }

  const newlySpawnedKnives: KnifeHazard[] = [];
  for (const knife of state.knives) {
    knife.timer += dt;

    if (knife.phase === 'telegraph' && knife.timer >= 0 && knife.sweepVx !== 0) {
      knife.x = clampBoardX(knife.x + knife.sweepVx * dt, 0.35);
    }

    if (
      knife.isFeint &&
      !knife.feintTriggered &&
      knife.phase === 'telegraph' &&
      knife.timer >= knife.telegraphDuration * 0.56
    ) {
      knife.feintTriggered = true;
      knife.phase = 'recover';
      knife.timer = 0.24;
      events.feintSwitched = true;

      const realX = clampBoardX(state.playerX + state.playerVx * 0.14, 0.42);
      newlySpawnedKnives.push({
        id: state.nextEntityId++,
        x: realX,
        z: 0,
        angleRad: -knife.angleRad * 0.85,
        phase: 'telegraph',
        timer: 0,
        telegraphDuration: Math.max(0.32, knife.telegraphDuration * 0.72),
        hasCut: false,
        sweepVx: 0,
        isFeint: false,
        feintTriggered: false,
      });
      continue;
    }

    if (knife.phase === 'telegraph' && knife.timer >= knife.telegraphDuration) {
      knife.phase = 'slam';
      knife.timer = 0;

      state.scars.push({
        id: state.nextEntityId++,
        x: knife.x,
        z: knife.z,
        angleRad: knife.angleRad,
        age: 0,
      });

      if (!knife.hasCut) {
        knife.hasCut = true;
        const dist = Math.abs(knife.x - state.playerX);

        // Reward daring dash-through i-frame dodge!
        if (state.invulnTimer > 0) {
          if (dist < 0.78) {
            state.perfectDodges += 1;
            state.dodgeFlashTimer = 0.18;
            events.perfectDashDodge = true;
          }
          continue;
        }

        const localPoint: Vec2 = { x: knife.x - state.playerX, y: knife.z - state.playerZ };
        const cutLineAngle = Math.PI * 0.5 - knife.angleRad;
        const result = sliceCheesePolygon(state.polygon, localPoint, cutLineAngle);

        if (result.didSlice && result.scrap) {
          const prevCentroid = polygonCentroid(state.polygon);
          const newCentroid = polygonCentroid(result.survivor);
          state.playerX += newCentroid.x - prevCentroid.x;
          state.polygon = result.survivor.map((p) => ({
            x: p.x - newCentroid.x,
            y: p.y - newCentroid.y,
          }));

          const newArea = polygonArea(state.polygon);
          state.remainingPct = Math.max(0, Math.round((newArea / state.initialArea) * 100));
          state.slicesTaken += 1;
          state.hitstopTimer = 0.055;
          state.cameraTrauma = Math.min(1, state.cameraTrauma + 0.56);
          state.invulnTimer = 0.20;

          const scrapCentroid = polygonCentroid(result.scrap);
          const centeredScrap = result.scrap.map((p) => ({
            x: p.x - scrapCentroid.x,
            y: p.y - scrapCentroid.y,
          }));
          const scrap: SlicedScrap = {
            id: state.nextEntityId++,
            polygon: centeredScrap,
            x: state.playerX + scrapCentroid.x - newCentroid.x,
            y: 0.24,
            z: state.playerZ + scrapCentroid.y,
            vx: result.scrapNormal.x * (3.8 + state.rng('svx') * 1.9),
            vy: 4.6 + state.rng('svy') * 1.8,
            vz: result.scrapNormal.y * 2.4 + 1.5,
            rotX: 0,
            rotY: 0,
            rotZ: 0,
            vRotX: (state.rng('rx') - 0.5) * 9,
            vRotY: (state.rng('ry') - 0.5) * 8,
            vRotZ: result.scrapNormal.x * -7.8,
            age: 0,
          };
          state.scraps.push(scrap);

          events.sliced = true;
          events.cutRatio = result.cutRatio;
          events.newScrap = scrap;

          if (state.remainingPct < state.stage.minSurvivalPct) {
            state.status = 'melted';
            state.aftermathTimer = AFTERMATH_HOLD_SEC;
            state.resultOpened = false;
            events.finished = 'melted';
          }
        } else if (dist < 0.82) {
          state.perfectDodges += 1;
        }
      }
    } else if (knife.phase === 'slam' && knife.timer >= 0.13) {
      knife.phase = 'recover';
      knife.timer = 0;
    }
  }

  if (newlySpawnedKnives.length > 0) {
    state.knives.push(...newlySpawnedKnives);
  }
  state.knives = state.knives.filter((k) => !(k.phase === 'recover' && k.timer >= 0.34));
  return events;
}

export function getEncodedGhost(state: GameState): string {
  return encodeGhostInputs(state.recordedInputs);
}
