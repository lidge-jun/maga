import { tr } from '../i18n';
import {
  createKeyedRng,
  EscalationDirector,
  decodeGhostInputs,
  encodeGhostInputs,
  getDailySeedUTC,
} from '../runtime/viralLoop';

export const GAME_VERSION = '1.0.0';
export const FIXED_DT = 1 / 60;
export const AFTERMATH_HOLD_SEC = 0.35;
export const KILL_PLANE_Y = -25.0;
/** World-space tabletop: surface height, left end and the cliff lip on the right. */
export const TABLE_TOP_Y = -0.92;
export const TABLE_LEFT_X = -5.64;
export const CLIFF_X = 1.78;
const PROP_START_PROGRESS = 0.14;
const FALL_GRAVITY = 15.5;

export type PropKind = 'mug' | 'wineglass' | 'cactus' | 'vase' | 'fishbowl' | 'figure';

export interface FragilePropSpec {
  kind: PropKind;
  name: string;
  priceKrw: number;
  weight: number; // 0.75 (light) .. 1.65 (heavy)
  colorHex: number;
  accentHex: number;
}

export const PROP_CATALOG: Record<PropKind, FragilePropSpec> = {
  mug: {
    kind: 'mug',
    get name() { return tr('Mug', '세라믹 머그컵'); },
    priceKrw: 18000,
    weight: 0.85,
    colorHex: 0xf4efe6,
    accentHex: 0xd97706,
  },
  wineglass: {
    kind: 'wineglass',
    get name() { return tr('Wine glass', '크리스탈 와인잔'); },
    priceKrw: 42000,
    weight: 0.72,
    colorHex: 0xe2f1ff,
    accentHex: 0x9f1239,
  },
  cactus: {
    kind: 'cactus',
    get name() { return tr('Cactus', '테라코타 선인장'); },
    priceKrw: 29000,
    weight: 1.25,
    colorHex: 0xc8643c,
    accentHex: 0x3b8c52,
  },
  vase: {
    kind: 'vase',
    get name() { return tr('Vase', '청자 꽃병'); },
    priceKrw: 120000,
    weight: 1.38,
    colorHex: 0x5ba39c,
    accentHex: 0xe2c785,
  },
  fishbowl: {
    kind: 'fishbowl',
    get name() { return tr('Fishbowl', '유리 어항'); },
    priceKrw: 185000,
    weight: 1.52,
    colorHex: 0xbae6fd,
    accentHex: 0xf97316,
  },
  figure: {
    kind: 'figure',
    get name() { return tr('Figurine', '한정판 피규어'); },
    priceKrw: 340000,
    weight: 1.45,
    colorHex: 0xf8fafc,
    accentHex: 0xe11d48,
  },
};

export interface StageConfig {
  id: number;
  code: string;
  name: string;
  subtitle: string;
  difficultyLabel: string;
  timeLimitSec: number;
  maxHearts: number;
  friction: number; // Higher = stops fast (wood); lower = slippery inertia (marble/glass)!
  tableToneHex: number;
  tableRoughness: number;
  awayMinSec: number;
  awayMaxSec: number;
  warningSec: number;
  watchMinSec: number;
  watchMaxSec: number;
  feintChance: number;
  queue: PropKind[];
}

export const STAGES: readonly StageConfig[] = [
  {
    id: 1,
    get code() { return tr('STAGE 01', '스테이지 01'); },
    get name() { return tr('Breakfast', '아침 식탁'); },
    get subtitle() { return tr('Mug and wine glass', '정직한 경고 · 머그와 와인잔'); },
    get difficultyLabel() { return tr('Lv.1', '1단계'); },
    timeLimitSec: 36,
    maxHearts: 3,
    friction: 7.5,
    tableToneHex: 0x364454,
    tableRoughness: 0.78,
    awayMinSec: 1.65,
    awayMaxSec: 2.75,
    warningSec: 0.66,
    watchMinSec: 1.15,
    watchMaxSec: 1.65,
    feintChance: 0.0,
    queue: ['mug', 'wineglass', 'cactus'],
  },
  {
    id: 2,
    get code() { return tr('STAGE 02', '스테이지 02'); },
    get name() { return tr('Home Office', '재택 책상'); },
    get subtitle() { return tr('Heavy pot, quick looks', '무거운 화분 · 빠른 곁눈질'); },
    get difficultyLabel() { return tr('Lv.2', '2단계'); },
    timeLimitSec: 42,
    maxHearts: 3,
    friction: 6.2,
    tableToneHex: 0x314050,
    tableRoughness: 0.70,
    awayMinSec: 1.35,
    awayMaxSec: 1.95,
    warningSec: 0.52,
    watchMinSec: 1.05,
    watchMaxSec: 1.60,
    feintChance: 0.12,
    queue: ['mug', 'cactus', 'wineglass', 'vase'],
  },
  {
    id: 3,
    get code() { return tr('STAGE 03', '스테이지 03'); },
    get name() { return tr('Showcase', '거실 진열장'); },
    get subtitle() { return tr('Fine china, fake turns', '고가 도자기 · 속임 동작'); },
    get difficultyLabel() { return tr('Lv.3', '3단계'); },
    timeLimitSec: 48,
    maxHearts: 3,
    friction: 5.0,
    tableToneHex: 0x2f3b4d,
    tableRoughness: 0.56,
    awayMinSec: 1.15,
    awayMaxSec: 2.05,
    warningSec: 0.45,
    watchMinSec: 0.95,
    watchMaxSec: 1.55,
    feintChance: 0.34,
    queue: ['wineglass', 'cactus', 'vase', 'wineglass', 'vase'],
  },
  {
    id: 4,
    get code() { return tr('STAGE 04', '스테이지 04'); },
    get name() { return tr('Wine Bar', '대리석 와인바'); },
    get subtitle() { return tr('Slick marble. Let go early!', '미끄러워요 · 미리 손 떼기'); },
    get difficultyLabel() { return tr('Lv.4', '4단계'); },
    timeLimitSec: 50,
    maxHearts: 3,
    friction: 2.45, // Real slippery marble inertia!
    tableToneHex: 0x3c4a58,
    tableRoughness: 0.28,
    awayMinSec: 1.05,
    awayMaxSec: 1.85,
    warningSec: 0.41,
    watchMinSec: 0.95,
    watchMaxSec: 1.50,
    feintChance: 0.44,
    queue: ['wineglass', 'vase', 'wineglass', 'fishbowl', 'vase'],
  },
  {
    id: 5,
    get code() { return tr('STAGE 05', '스테이지 05'); },
    get name() { return tr('Top Shelf', '한정판 선반'); },
    get subtitle() { return tr('2 lives · 0.34s warning', '기회 2회 · 경고 0.34초'); },
    get difficultyLabel() { return tr('Lv.5', '5단계'); },
    timeLimitSec: 55,
    maxHearts: 2,
    friction: 1.85, // Ultra-slippery glass shelf!
    tableToneHex: 0x2b3949,
    tableRoughness: 0.20,
    awayMinSec: 0.88,
    awayMaxSec: 1.62,
    warningSec: 0.34,
    watchMinSec: 0.88,
    watchMaxSec: 1.45,
    feintChance: 0.56,
    queue: ['wineglass', 'vase', 'fishbowl', 'figure', 'fishbowl', 'figure'],
  },
];

export function getStageConfig(stageId: number): StageConfig {
  return STAGES.find((s) => s.id === stageId) ?? STAGES[0];
}

export type GameStatus = 'ready' | 'playing' | 'cleared' | 'caught' | 'timeout';
export type OwnerPhase = 'away' | 'warning' | 'watching';

export interface ShatterShard {
  id: number;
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
  colorHex: number;
  size: number;
  age: number;
}

export interface BrokenReceiptItem {
  name: string;
  priceKrw: number;
}

export interface PlayerInput {
  pushHeld: boolean;
  powerBatPressed: boolean;
}

export interface StepEvents {
  ownerWarned: boolean;
  ownerTurned: boolean;
  feintDoubleCheck: boolean;
  powerBatted: boolean;
  shattered: BrokenReceiptItem | null;
  caught: boolean;
  nerveSave: boolean;
  finished: 'cleared' | 'caught' | 'timeout' | null;
  openResult: boolean;
  catLanded: boolean;
  catRescued: boolean;
}

export interface GameState {
  status: GameStatus;
  stageId: number;
  stage: StageConfig;
  director: EscalationDirector;
  seed: string;
  tick: number;
  elapsedSec: number;
  timeRemainingSec: number;

  // Aftermath hold (350ms so final crash or shock stays visible before receipt opens)
  aftermathTimer: number;
  resultOpened: boolean;

  // Progression & score
  hearts: number;
  currentIndex: number;
  brokenItems: BrokenReceiptItem[];
  totalDamageKrw: number;
  nerveSaves: number;
  caughtCount: number;
  rescueCount: number;

  // Active fragile prop physics (0.0 = safe center-left, 1.0 = cliff lip!)
  prop: FragilePropSpec;
  propProgress: number; // 0..1 on table, >1 falling off!
  propVel: number;
  propY: number; // 0 on table, drops to -1.65 floor
  propVy: number;
  propTiltRad: number;
  propFalling: boolean;
  respawnTimer: number;

  // Cat body while it is off its perch (dropped or teleported); null while seated behind the prop
  catBody: { x: number; y: number; vy: number } | null;

  // Cat paw & deadpan state
  pawExtend: number; // 0 (tucked innocent) .. 1 (pushing)
  powerBatCooldown: number;
  catShockTimer: number;
  lastPushReleaseTick: number;
  nerveAwardedThisWatch: boolean;
  caughtThisWatch: boolean;

  // Owner gaze state machine
  ownerPhase: OwnerPhase;
  ownerTimer: number;
  ownerPhaseDuration: number;
  ownerYawRad: number; // 0 = facing away, Math.PI = staring straight at table!
  feintArmed: boolean;

  // Juice & debris
  hitstopTimer: number;
  cameraTrauma: number;
  shards: ShatterShard[];
  nextEntityId: number;

  // Ghost replay
  recordedInputs: number[];
  ghostInputs: number[];
  ghostBrokenCount: number;

  rng: (streamName: string) => number;
}

export interface StageRecord {
  cleared: boolean;
  bestDamageKrw: number;
  bestTimeSec: number | null;
}

const STORAGE_KEY = 'push_it_cat_records_v1';

export function loadStageRecords(): Record<number, StageRecord> {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return {};
    const parsed: unknown = JSON.parse(raw);
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return {};
    const records: Record<number, StageRecord> = {};
    for (const { id } of STAGES) {
      const row = (parsed as Record<number, StageRecord>)[id];
      if (row && typeof row.cleared === 'boolean' && Number.isFinite(row.bestDamageKrw) &&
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
  damageKrw: number,
  elapsedSec: number,
): Record<number, StageRecord> {
  const recs = loadStageRecords();
  const prev = recs[stageId] ?? { cleared: false, bestDamageKrw: 0, bestTimeSec: null };
  recs[stageId] = {
    cleared: true,
    bestDamageKrw: Math.max(prev.bestDamageKrw, damageKrw),
    bestTimeSec: prev.bestTimeSec === null ? elapsedSec : Math.min(prev.bestTimeSec, elapsedSec),
  };
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(recs));
  } catch {
    // Ignore private mode / storage quota
  }
  return recs;
}

export function formatKrw(amount: number): string {
  return `₩${amount.toLocaleString('ko-KR')}`;
}

export function getRankTitle(state: GameState): string {
  if (state.status === 'caught') return tr("Caught Red-Pawed", '분무기 엔딩 · 현행범 검거');
  if (state.status === 'timeout') return tr("Out of Time", '집사 퇴근 엔딩 · 시간 초과');
  if (state.caughtCount === 0 && state.nerveSaves >= 2) {
    return state.stageId >= 5 ? tr("The Purrfect Crime", '전설의 완전범죄 주인님') : tr("Master of Mischief", '뻔뻔한 천재 파괴묘');
  }
  if (state.caughtCount === 0) return tr("Picture of Innocence", '무실점 시치미 마스터');
  return tr("Table Sweeper", '아슬아슬 테이블 청소부');
}

export function formatResultSummary(state: GameState): string {
  const broken = state.brokenItems.length;
  const total = state.stage.queue.length;
  if (state.status === 'cleared') {
    return tr(
      `${state.stage.code} ${state.stage.name} · All ${total} smashed · ${formatKrw(state.totalDamageKrw)} · Close calls: ${state.nerveSaves}`,
      `${state.stage.code} ${state.stage.name} ${total}개 완파 · 총 파손액 ${formatKrw(state.totalDamageKrw)} (시치미 ${state.nerveSaves}회)`,
    );
  }
  const remainCm = Math.max(1, Math.round((1 - Math.min(1, state.propProgress)) * 45));
  if (state.status === 'caught') {
    return tr(
      `Caught with ${remainCm} cm to go! ${state.prop.name} · ${broken}/${total} broken · ${formatKrw(state.totalDamageKrw)}`,
      `${state.prop.name} 끝자락 ${remainCm}cm 남기고 현행범으로 들켰습니다! (${broken}/${total} 파손 · ${formatKrw(state.totalDamageKrw)})`,
    );
  }
  return tr(
    `Time’s up! ${state.prop.name} · ${remainCm} cm to go · ${broken}/${total} broken · ${formatKrw(state.totalDamageKrw)}`,
    `시간 종료! ${state.prop.name} ${remainCm}cm 남기고 실패 (${broken}/${total} 파손 · ${formatKrw(state.totalDamageKrw)})`,
  );
}

export function createInitialState(
  stageId = 1,
  seed?: string,
  ghostEncoded?: string,
): GameState {
  const stage = getStageConfig(stageId);
  const resolvedSeed = seed || getDailySeedUTC();
  const rng = createKeyedRng(`${GAME_VERSION}:s${stage.id}`, resolvedSeed);
  const firstProp = PROP_CATALOG[stage.queue[0]];
  const ghostInputs = ghostEncoded ? decodeGhostInputs(ghostEncoded) : [];
  const initAway = stage.awayMinSec + rng('away') * (stage.awayMaxSec - stage.awayMinSec);

  return {
    status: 'ready',
    stageId: stage.id,
    stage,
    director: new EscalationDirector(stage.queue.length),
    seed: resolvedSeed,
    tick: 0,
    elapsedSec: 0,
    timeRemainingSec: stage.timeLimitSec,
    aftermathTimer: 0,
    resultOpened: false,
    hearts: stage.maxHearts,
    currentIndex: 0,
    brokenItems: [],
    totalDamageKrw: 0,
    nerveSaves: 0,
    caughtCount: 0,
    rescueCount: 0,
    prop: firstProp,
    propProgress: PROP_START_PROGRESS,
    propVel: 0,
    propY: 0,
    propVy: 0,
    propTiltRad: 0,
    propFalling: false,
    respawnTimer: 0,
    catBody: null,
    pawExtend: 0,
    powerBatCooldown: 0,
    catShockTimer: 0,
    lastPushReleaseTick: -999,
    nerveAwardedThisWatch: false,
    caughtThisWatch: false,
    ownerPhase: 'away',
    ownerTimer: 0,
    ownerPhaseDuration: initAway,
    ownerYawRad: 0,
    feintArmed: false,
    hitstopTimer: 0,
    cameraTrauma: 0,
    shards: [],
    nextEntityId: 1,
    recordedInputs: [],
    ghostInputs,
    ghostBrokenCount: 0,
    rng,
  };
}

function spawnShatterShards(state: GameState, prop: FragilePropSpec): void {
  const count = 14;
  for (let i = 0; i < count; i += 1) {
    const useAccent = i % 3 === 0;
    state.shards.push({
      id: state.nextEntityId++,
      x: 1.62 + (state.rng('sx') - 0.5) * 0.35,
      y: -1.55 + state.rng('sy') * 0.18,
      z: (state.rng('sz') - 0.5) * 0.45,
      vx: (state.rng('svx') - 0.25) * 4.4,
      vy: 2.2 + state.rng('svy') * 3.4,
      vz: (state.rng('svz') - 0.5) * 4.2,
      rotX: state.rng('rx') * 6,
      rotY: state.rng('ry') * 6,
      rotZ: state.rng('rz') * 6,
      vRotX: (state.rng('vrx') - 0.5) * 14,
      vRotY: (state.rng('vry') - 0.5) * 14,
      vRotZ: (state.rng('vrz') - 0.5) * 14,
      colorHex: useAccent ? prop.accentHex : prop.colorHex,
      size: 0.08 + state.rng('ss') * 0.11,
      age: 0,
    });
  }
}

/** Puts the active prop back at its starting spot; broken items and the bill are kept. */
function resetActiveProp(state: GameState): void {
  state.propProgress = PROP_START_PROGRESS;
  state.propVel = 0;
  state.propY = 0;
  state.propVy = 0;
  state.propTiltRad = 0;
  state.propFalling = false;
}

/**
 * Vertical cat body step. An unseated cat falls, lands if the tabletop is beneath it, and is
 * returned to its perch with the current prop reset once it crosses the kill plane.
 * Returns true while the cat is in the air.
 */
function stepCatBody(state: GameState, events: StepEvents, dt: number): boolean {
  const body = state.catBody;
  if (!body) return false;

  const wasAboveTable = body.y >= TABLE_TOP_Y;
  body.vy -= FALL_GRAVITY * dt;
  body.y += body.vy * dt;

  if (body.y <= KILL_PLANE_Y) {
    state.catBody = null;
    state.pawExtend = 0;
    state.catShockTimer = 0;
    state.lastPushReleaseTick = -999;
    if (state.respawnTimer <= 0 && state.currentIndex < state.stage.queue.length) {
      resetActiveProp(state);
    }
    state.rescueCount += 1;
    events.catRescued = true;
    return false;
  }

  const overTable = body.x >= TABLE_LEFT_X && body.x <= CLIFF_X;
  if (wasAboveTable && overTable && body.y <= TABLE_TOP_Y) {
    state.catBody = null;
    events.catLanded = true;
    return false;
  }
  return true;
}

export function stepGame(state: GameState, input: PlayerInput, dt = FIXED_DT): StepEvents {
  const events: StepEvents = {
    ownerWarned: false,
    ownerTurned: false,
    feintDoubleCheck: false,
    powerBatted: false,
    shattered: null,
    caught: false,
    nerveSave: false,
    finished: null,
    openResult: false,
    catLanded: false,
    catRescued: false,
  };

  const catAirborne = stepCatBody(state, events, dt);

  state.cameraTrauma = Math.max(0, state.cameraTrauma - dt * 2.2);
  state.catShockTimer = Math.max(0, state.catShockTimer - dt);

  // Always animate shards tumbling & bouncing on the floor even during aftermath!
  for (const s of state.shards) {
    s.age += dt;
    s.vy -= 14.5 * dt;
    s.x += s.vx * dt;
    s.y += s.vy * dt;
    s.z += s.vz * dt;
    if (s.y < -1.62) {
      s.y = -1.62;
      s.vy = Math.abs(s.vy) * 0.32;
      s.vx *= 0.72;
      s.vz *= 0.72;
      s.vRotX *= 0.65;
      s.vRotY *= 0.65;
      s.vRotZ *= 0.65;
    }
    s.rotX += s.vRotX * dt;
    s.rotY += s.vRotY * dt;
    s.rotZ += s.vRotZ * dt;
  }
  state.shards = state.shards.filter((s) => s.age < 2.6);

  // Aftermath hold before opening receipt modal
  if (state.status === 'cleared' || state.status === 'caught' || state.status === 'timeout') {
    if (!state.resultOpened) {
      state.aftermathTimer = Math.max(0, state.aftermathTimer - dt);
      if (state.aftermathTimer <= 0) {
        state.resultOpened = true;
        events.openResult = true;
      }
    }
    return events;
  }

  // The run clock, owner and prop hold while the cat is off the table
  if (state.status !== 'playing' || catAirborne) {
    return events;
  }

  // Keep one mask per fixed step, including the frozen frames between props.
  state.recordedInputs.push((input.powerBatPressed ? 1 : 0) | (input.pushHeld ? 2 : 0));

  if (state.hitstopTimer > 0) {
    state.hitstopTimer = Math.max(0, state.hitstopTimer - dt);
    return events;
  }

  state.tick += 1;
  state.elapsedSec += dt;
  state.timeRemainingSec = Math.max(0, state.timeRemainingSec - dt);
  state.powerBatCooldown = Math.max(0, state.powerBatCooldown - dt);

  if (state.timeRemainingSec <= 0) {
    state.status = 'timeout';
    state.aftermathTimer = AFTERMATH_HOLD_SEC;
    state.resultOpened = false;
    events.finished = 'timeout';
    return events;
  }

  // 1. Owner gaze state machine
  state.ownerTimer += dt;
  if (state.ownerPhase === 'away') {
    state.ownerYawRad += (0 - state.ownerYawRad) * Math.min(1, dt * 10);
    // Optional Feint double-check mid-away on Stages 2-5!
    if (state.feintArmed && state.ownerTimer >= 0.34) {
      state.feintArmed = false;
      state.ownerPhase = 'warning';
      state.ownerTimer = 0;
      state.ownerPhaseDuration = Math.max(0.28, state.stage.warningSec * 0.74);
      events.feintDoubleCheck = true;
      events.ownerWarned = true;
    } else if (state.ownerTimer >= state.ownerPhaseDuration) {
      state.ownerPhase = 'warning';
      state.ownerTimer = 0;
      state.ownerPhaseDuration = Math.max(0.28, state.stage.warningSec * state.director.warningScale);
      events.ownerWarned = true;
    }
  } else if (state.ownerPhase === 'warning') {
    const t = Math.min(1, state.ownerTimer / state.ownerPhaseDuration);
    // Owner starts peeking sideways during telegraph
    const targetYaw = 0.55 + t * 0.85;
    state.ownerYawRad += (targetYaw - state.ownerYawRad) * Math.min(1, dt * 14);
    if (state.ownerTimer >= state.ownerPhaseDuration) {
      state.ownerPhase = 'watching';
      state.ownerTimer = 0;
      state.ownerPhaseDuration =
        (state.stage.watchMinSec +
          state.rng('watch') * (state.stage.watchMaxSec - state.stage.watchMinSec)) *
        state.director.watchScale;
      state.caughtThisWatch = false;
      state.nerveAwardedThisWatch = false;
      events.ownerTurned = true;
    }
  } else if (state.ownerPhase === 'watching') {
    state.ownerYawRad += (Math.PI - state.ownerYawRad) * Math.min(1, dt * 18);
    if (state.ownerTimer >= state.ownerPhaseDuration) {
      state.ownerPhase = 'away';
      state.ownerTimer = 0;
      const rawAway =
        state.stage.awayMinSec +
        state.rng('away') * (state.stage.awayMaxSec - state.stage.awayMinSec);
      state.ownerPhaseDuration = Math.max(0.68, rawAway * state.director.awayScale);
      // Arm feint double-check right after turning away on Stages 2-5!
      state.feintArmed =
        state.stage.feintChance > 0 && state.rng('feint') < state.stage.feintChance * state.director.feintScale;
    }
  }

  // 2. Respawn next fragile item after previous one shattered
  if (state.respawnTimer > 0) {
    state.respawnTimer = Math.max(0, state.respawnTimer - dt);
    state.pawExtend = Math.max(0, state.pawExtend - dt * 9);
    if (state.respawnTimer <= 0 && state.currentIndex < state.stage.queue.length) {
      state.prop = PROP_CATALOG[state.stage.queue[state.currentIndex]];
      resetActiveProp(state);
    }
    return events;
  }

  // 3. Cat paw extension & push / risky Power Bat physics
  // Once caught, the owner guards the prop until they turn away again.
  const guarded = state.ownerPhase === 'watching' && state.caughtThisWatch;
  const canAct = !guarded && !state.propFalling && state.catShockTimer <= 0;
  const wasExtending = state.pawExtend > 0.35;

  if (canAct && input.powerBatPressed && state.powerBatCooldown <= 0) {
    state.powerBatCooldown = 1.45;
    state.pawExtend = 1.0;
    state.propVel += 1.42 / state.prop.weight;
    state.cameraTrauma = Math.min(1, state.cameraTrauma + 0.22);
    events.powerBatted = true;
  } else if (canAct && input.pushHeld) {
    state.pawExtend = Math.min(1, state.pawExtend + dt * 11.5);
    const pushAccel = 2.65 / state.prop.weight;
    // Both introductory tables leave time for a gaze check before a held push can clear the queue.
    const pushSpeed = state.stageId === 1 ? 0.30 : state.stageId === 2 ? 0.45 : 1.05;
    state.propVel = Math.min(pushSpeed / state.prop.weight, state.propVel + pushAccel * dt);
  } else {
    state.pawExtend = Math.max(0, state.pawExtend - dt * 13.5);
    if (wasExtending && state.pawExtend <= 0.35) {
      state.lastPushReleaseTick = state.tick;
    }
  }

  // 4. Prop slide, cliff-edge teeter, gravity drop & shatter!
  if (!state.propFalling) {
    // Friction decays velocity (slippery on Stage 4 marble / Stage 5 glass!)
    const drag = Math.exp(-state.stage.friction * dt);
    if (!input.pushHeld) {
      state.propVel *= drag;
      if (Math.abs(state.propVel) < 0.008) state.propVel = 0;
    }
    state.propProgress = Math.max(0.08, state.propProgress + state.propVel * dt);

    // Cliff-edge teeter tension zone (0.78..1.00)
    if (state.propProgress >= 0.78) {
      const edgeRatio = (state.propProgress - 0.78) / 0.22;
      const wobble = Math.sin(state.elapsedSec * (11 + edgeRatio * 10)) * (0.08 + edgeRatio * 0.14);
      state.propTiltRad = -(edgeRatio * 0.42 + Math.max(0, wobble));
    } else {
      state.propTiltRad *= Math.exp(-12 * dt);
    }

    // Center of mass passes cliff lip -> FALLING!
    if (state.propProgress >= 1.0) {
      state.propFalling = true;
      state.propVy = -0.6;
    }
  } else {
    state.propProgress += Math.max(0.28, state.propVel * 0.7) * dt;
    state.propVy -= FALL_GRAVITY * dt;
    state.propY += state.propVy * dt;
    state.propTiltRad -= 4.8 * dt;

    // Floor impact -> SHATTER!
    if (state.propY <= -1.62) {
      state.propY = -1.62;
      const brokenProp = state.prop;
      const broken: BrokenReceiptItem = {
        get name() { return brokenProp.name; },
        priceKrw: brokenProp.priceKrw,
      };
      state.brokenItems.push(broken);
      state.director.step(state.brokenItems.length);
      state.totalDamageKrw += broken.priceKrw;
      state.currentIndex += 1;
      state.hitstopTimer = 0.065;
      state.cameraTrauma = Math.min(1, state.cameraTrauma + 0.62);
      spawnShatterShards(state, state.prop);
      events.shattered = broken;

      if (state.currentIndex >= state.stage.queue.length) {
        state.status = 'cleared';
        state.aftermathTimer = AFTERMATH_HOLD_SEC;
        state.resultOpened = false;
        events.finished = 'cleared';
      } else {
        state.respawnTimer = 0.36;
      }
      return events;
    }
  }

  // 5. Caught / Nerve-Save judgment while Owner is watching!
  if (state.ownerPhase === 'watching' && !state.caughtThisWatch) {
    const pawGuilty = state.pawExtend > 0.28;
    const slidingGuilty = !state.propFalling && state.propVel > 0.34;
    if (pawGuilty || slidingGuilty) {
      state.caughtThisWatch = true;
      state.hearts -= 1;
      state.caughtCount += 1;
      state.catShockTimer = 0.62;
      state.pawExtend = 0;
      state.propVel = 0;
      if (!state.propFalling) {
        // Owner pushes the endangered item back away from the cliff!
        state.propProgress = Math.max(0.14, state.propProgress - 0.28);
        state.propTiltRad = 0;
      }
      state.cameraTrauma = Math.min(1, state.cameraTrauma + 0.55);
      events.caught = true;

      if (state.hearts <= 0) {
        state.status = 'caught';
        state.aftermathTimer = AFTERMATH_HOLD_SEC;
        state.resultOpened = false;
        events.finished = 'caught';
      }
    } else if (!state.nerveAwardedThisWatch) {
      // Reward tight last-split-second release OR cliff-edge standoff while stared at!
      const ticksSinceRelease = state.tick - state.lastPushReleaseTick;
      const tightRelease = ticksSinceRelease >= 0 && ticksSinceRelease <= 16;
      const cliffStandoff = !state.propFalling && state.propProgress >= 0.80;
      if (tightRelease || cliffStandoff) {
        state.nerveAwardedThisWatch = true;
        state.nerveSaves += 1;
        events.nerveSave = true;
      }
    }
  }

  return events;
}

export function getEncodedGhost(state: GameState): string {
  return encodeGhostInputs(state.recordedInputs);
}
