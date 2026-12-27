import { tr } from '../i18n';
import { createKeyedRng, encodeGhostInputs, EscalationDirector } from '../runtime/viralLoop';

export const FIXED_DT = 1 / 60;
export const STAGE_STORAGE_KEY = 'opengame_dont_nod_off_records_v1';

export type GameStatus = 'ready' | 'playing' | 'aftermath' | 'cleared' | 'thunked';
export type NeighborSide = 'left' | 'right';
export type EventKind = 'none' | 'curve_left' | 'curve_right' | 'brake_jerk' | 'feint_curve' | 'cough_jolt';

export interface StageConfig {
  id: number;
  code: string;
  name: string;
  routeLabel: string;
  difficultyLabel: string;
  subtitle: string;
  durationSec: number;
  distanceM: number;
  failAngleDeg: number;
  gravityTorque: number;
  drowsyDriftStrength: number;
  controlTorque: number;
  coffeeCooldownSec: number;
  eventIntervalMin: number;
  eventIntervalMax: number;
  telegraphSec: number;
  eventImpulse: number;
  feintChance: number;
  doubleWhipChance: number;
  microJoltChance: number;
}

export const STAGES: readonly StageConfig[] = [
  {
    id: 1,
    get code() { return tr('STAGE 01', '스테이지 01'); },
    get name() { return tr('Gangnam → Gyodae', '강남 → 교대'); },
    get routeLabel() { return tr('Gangnam ▶ Gyodae', '강남 ▶ 교대'); },
    get difficultyLabel() { return tr('Lv.1', '1단계'); },
    get subtitle() { return tr('Learn to balance', '완만한 오후 · 기본 균형 익히기'); },
    durationSec: 22,
    distanceM: 380,
    failAngleDeg: 47,
    gravityTorque: 3.1,
    drowsyDriftStrength: 0.75,
    controlTorque: 8.8,
    coffeeCooldownSec: 3.8,
    eventIntervalMin: 4.8,
    eventIntervalMax: 6.4,
    telegraphSec: 0.92,
    eventImpulse: 1.55,
    feintChance: 0,
    doubleWhipChance: 0,
    microJoltChance: 0,
  },
  {
    id: 2,
    get code() { return tr('STAGE 02', '스테이지 02'); },
    get name() { return tr('Sadang → Sillim', '사당 → 신림'); },
    get routeLabel() { return tr('Sadang ▶ Sillim', '사당 ▶ 신림'); },
    get difficultyLabel() { return tr('Lv.2', '2단계'); },
    get subtitle() { return tr('Rush hour, hard stops', '퇴근길 급커브 · 급정거 시작'); },
    durationSec: 30,
    distanceM: 560,
    failAngleDeg: 45,
    gravityTorque: 3.7,
    drowsyDriftStrength: 1.15,
    controlTorque: 9.2,
    coffeeCooldownSec: 4.2,
    eventIntervalMin: 3.8,
    eventIntervalMax: 5.2,
    telegraphSec: 0.78,
    eventImpulse: 2.05,
    feintChance: 0.12,
    doubleWhipChance: 0.15,
    microJoltChance: 0,
  },
  {
    id: 3,
    get code() { return tr('STAGE 03', '스테이지 03'); },
    get name() { return tr('Sindorim Transfer', '신도림 환승'); },
    get routeLabel() { return tr('Sindorim ▶ Hapjeong', '신도림 ▶ 합정'); },
    get difficultyLabel() { return tr('Lv.3', '3단계'); },
    get subtitle() { return tr('Curves and heavy lids', '좌우 연속 커브 · 짙어지는 졸음'); },
    durationSec: 36,
    distanceM: 740,
    failAngleDeg: 43,
    gravityTorque: 4.25,
    drowsyDriftStrength: 1.48,
    controlTorque: 9.6,
    coffeeCooldownSec: 4.5,
    eventIntervalMin: 3.1,
    eventIntervalMax: 4.4,
    telegraphSec: 0.68,
    eventImpulse: 2.42,
    feintChance: 0.22,
    doubleWhipChance: 0.35,
    microJoltChance: 0.12,
  },
  {
    id: 4,
    get code() { return tr('STAGE 04', '스테이지 04'); },
    get name() { return tr('Last Train 11:58', '막차 11:58'); },
    get routeLabel() { return tr('Hongdae ▶ City Hall', '홍대 ▶ 시청'); },
    get difficultyLabel() { return tr('Lv.4', '4단계'); },
    get subtitle() { return tr('False stops, heavy lids', '가짜 정차 페인트 · 눈꺼풀 10톤'); },
    durationSec: 42,
    distanceM: 920,
    failAngleDeg: 41,
    gravityTorque: 4.85,
    drowsyDriftStrength: 1.85,
    controlTorque: 10.1,
    coffeeCooldownSec: 5.0,
    eventIntervalMin: 2.6,
    eventIntervalMax: 3.8,
    telegraphSec: 0.58,
    eventImpulse: 2.75,
    feintChance: 0.36,
    doubleWhipChance: 0.48,
    microJoltChance: 0.24,
  },
  {
    id: 5,
    get code() { return tr('STAGE 05', '스테이지 05'); },
    get name() { return tr('36 Hours Awake', '36시간 무수면'); },
    get routeLabel() { return tr('Euljiro ▶ Seongsu', '을지로 ▶ 성수'); },
    get difficultyLabel() { return tr('Lv.5', '5단계'); },
    get subtitle() { return tr('38° limit · cough jolts', '극한 38° · 연속 콤보 · 기침 충격'); },
    durationSec: 48,
    distanceM: 1120,
    failAngleDeg: 38,
    gravityTorque: 5.4,
    drowsyDriftStrength: 2.2,
    controlTorque: 10.6,
    coffeeCooldownSec: 5.4,
    eventIntervalMin: 2.2,
    eventIntervalMax: 3.3,
    telegraphSec: 0.50,
    eventImpulse: 3.05,
    feintChance: 0.42,
    doubleWhipChance: 0.58,
    microJoltChance: 0.35,
  },
];

export interface StageRecord {
  cleared: boolean;
  bestAlertnessPct: number;
  bestNearMisses: number;
}

export interface StepInput {
  pullLeft: boolean;
  pullRight: boolean;
  sipCoffee: boolean;
}

export interface StepEvents {
  telegraphStarted: EventKind | null;
  eventFired: EventKind | null;
  coffeeSipped: boolean;
  nearMissSaved: boolean;
  railClack: boolean;
  thunkedSide: NeighborSide | null;
  cleared: boolean;
  openResult: boolean;
}

export interface GameState {
  status: GameStatus;
  stageId: number;
  stage: StageConfig;
  director: EscalationDirector;
  seed: string;
  rng: (stream: string) => number;
  fixedTicks: number;
  elapsedSec: number;
  progress: number; // 0..1 to destination station
  distanceRemainingM: number;

  // Pendulum head physics (radians; negative = left gym guy, positive = right boss)
  headAngle: number;
  headVel: number;
  drowsiness: number; // 0 (alert) .. 1 (exhausted)
  drowsyBias: number; // -1 .. +1 drifting pull
  drowsyDriftTimer: number;

  // Subway train sway & telegraphed events
  trainRoll: number;
  strapAngle: number;
  strapVel: number;
  nextEventTimer: number;
  activeEvent: EventKind;
  eventDir: number; // -1 left push, +1 right push
  telegraphRemaining: number;
  eventPushRemaining: number;
  queuedFollowupDir: number;
  queuedFollowupTimer: number;
  feintSwapped: boolean;

  // Iced Americano burst rescue
  coffeeCooldown: number;
  coffeeFlashTimer: number;
  coffeeSips: number;

  // Danger & near-miss scoring
  wasInDanger: boolean;
  dangerPeakDeg: number;
  closestSafeMarginDeg: number;
  nearMissSaves: number;
  thunkSide: NeighborSide | null;

  // Juice, timing & telemetry
  hitstopSec: number;
  aftermathSec: number;
  cameraTrauma: number;
  railClackAccum: number;
  rescueCount: number;
  inputLog: number[];
  ghostTarget: number[];
  ghostActive: boolean;
}

export function getStageConfig(stageId: number): StageConfig {
  const idx = Math.max(0, Math.min(STAGES.length - 1, Math.floor(stageId) - 1));
  return STAGES[idx]!;
}

export function loadStageRecords(): Record<number, StageRecord> {
  try {
    const raw = window.localStorage.getItem(STAGE_STORAGE_KEY);
    if (!raw) return {};
    const parsed: unknown = JSON.parse(raw);
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return {};
    const records: Record<number, StageRecord> = {};
    for (const stage of STAGES) {
      const row = (parsed as Record<number, StageRecord>)[stage.id];
      if (
        row &&
        typeof row.cleared === 'boolean' &&
        Number.isFinite(row.bestAlertnessPct) &&
        Number.isFinite(row.bestNearMisses)
      ) {
        records[stage.id] = row;
      }
    }
    return records;
  } catch {
    return {};
  }
}

export function saveStageRecord(
  stageId: number,
  alertnessPct: number,
  nearMisses: number,
): Record<number, StageRecord> {
  const records = loadStageRecords();
  const prev = records[stageId];
  records[stageId] = {
    cleared: true,
    bestAlertnessPct: Math.max(prev?.bestAlertnessPct ?? 0, Math.round(alertnessPct)),
    bestNearMisses: Math.max(prev?.bestNearMisses ?? 0, nearMisses),
  };
  try {
    window.localStorage.setItem(STAGE_STORAGE_KEY, JSON.stringify(records));
  } catch {
    // Storage is unavailable in some private browsing contexts.
  }
  return records;
}

export function createInitialState(
  stageId: number,
  seed: string,
  ghostTarget: number[] = [],
): GameState {
  const stage = getStageConfig(stageId);
  const rng = createKeyedRng('dont-nod-off-v1', `${seed}:s${stage.id}`);
  const startDir = rng('init') < 0.5 ? -1 : 1;

  return {
    status: 'ready',
    stageId: stage.id,
    stage,
    director: new EscalationDirector(stage.id),
    seed,
    rng,
    fixedTicks: 0,
    elapsedSec: 0,
    progress: 0,
    distanceRemainingM: stage.distanceM,

    headAngle: startDir * 0.04,
    headVel: 0,
    drowsiness: 0.18,
    drowsyBias: startDir * 0.45,
    drowsyDriftTimer: 1.6,

    trainRoll: 0,
    strapAngle: 0,
    strapVel: 0,
    nextEventTimer: Math.max(2.4, stage.eventIntervalMin * 0.72),
    activeEvent: 'none',
    eventDir: 0,
    telegraphRemaining: 0,
    eventPushRemaining: 0,
    queuedFollowupDir: 0,
    queuedFollowupTimer: 0,
    feintSwapped: false,

    coffeeCooldown: 0,
    coffeeFlashTimer: 0,
    coffeeSips: 0,

    wasInDanger: false,
    dangerPeakDeg: 0,
    closestSafeMarginDeg: stage.failAngleDeg,
    nearMissSaves: 0,
    thunkSide: null,

    hitstopSec: 0,
    aftermathSec: 0,
    cameraTrauma: 0,
    railClackAccum: 0,
    rescueCount: 0,
    inputLog: [],
    ghostTarget,
    ghostActive: ghostTarget.length > 0,
  };
}

export function degToRad(deg: number): number {
  return (deg * Math.PI) / 180;
}

export function radToDeg(rad: number): number {
  return (rad * 180) / Math.PI;
}

export function getAlertnessPct(state: GameState): number {
  return Math.max(0, Math.min(100, Math.round((1 - state.drowsiness) * 100)));
}

export function getEventBannerText(state: GameState): { text: string; tone: 'calm' | 'warn' | 'danger' } {
  if (state.telegraphRemaining > 0) {
    if (state.activeEvent === 'curve_left') return { text: tr("Left curve ahead — pull right →", '좌측 급커브 예고 — 오른쪽으로 버티세요!'), tone: 'warn' };
    if (state.activeEvent === 'curve_right') return { text: tr("Right curve ahead — pull left ←", '우측 급커브 예고 — 왼쪽으로 버티세요!'), tone: 'warn' };
    if (state.activeEvent === 'brake_jerk') return { text: tr("Hard stop! Watch the straps!", '급정거 브레이크! 손잡이 흔들림 주의!'), tone: 'danger' };
    if (state.activeEvent === 'feint_curve') return { text: tr("Slowing down… brace for a turn!", '신호 대기 감속... 방향 전환 주의!'), tone: 'warn' };
    if (state.activeEvent === 'cough_jolt') return { text: tr("Brace for a jolt next door!", '옆자리 깜짝 충격 주의!'), tone: 'warn' };
  }
  if (state.eventPushRemaining > 0) {
    return {
      text: state.eventDir < 0 ? tr("Leaning left! Pull right →", '좌측 쏠림! 오른쪽(→) 당기기!') : tr("Leaning right! Pull left ←", '우측 쏠림! 왼쪽(←) 당기기!'),
      tone: 'danger',
    };
  }
  const absDeg = Math.abs(radToDeg(state.headAngle));
  if (absDeg >= state.stage.failAngleDeg * 0.68) {
    return {
      text: state.headAngle < 0 ? tr("That’s the bodybuilder! Pull right →", '헬스 거구 어깨 직전! 오른쪽(→)!') : tr("That’s your boss! Pull left ←", '부장님 어깨 직전! 왼쪽(←)!'),
      tone: 'danger',
    };
  }
  return { text: tr(`${state.stage.routeLabel} · Stay steady`, `${state.stage.routeLabel} 운행 중 · 균형 유지`), tone: 'calm' };
}

export function getRankTitle(state: GameState): string {
  if (state.status === 'cleared') {
    if (state.nearMissSaves >= 4) return tr("Neck of Steel · Line 2 Champion", '강철 목뼈 · 2호선 생존왕');
    if (state.coffeeSips === 0) return tr("Caffeine-Free Commuter", '카페인 제로 · 초인 직장인');
    return tr("A Perfect Ride Home", '무사 하차 · 완벽한 퇴근길');
  }
  if (state.thunkSide === 'left') {
    return state.distanceRemainingM <= 70 ? tr("Almost There · Bodybuilder’s Shoulder", '하차 직전 · 헬스 거구 어깨 착지') : tr("The Bodybuilder’s Death Stare", '어깨 기댐 · 헬스장 형님 눈빛 정면');
  }
  return state.distanceRemainingM <= 70 ? tr("Almost There · Boss’s Shoulder", '문 열리기 직전 · 부장님 어깨 착지') : tr("Your Boss Is Wide Awake", '인사 고과 위기 · 부장님 어깨 기댐');
}

export function formatResultSummary(state: GameState): string {
  const rem = Math.max(1, Math.round(state.distanceRemainingM));
  if (state.status === 'cleared') {
    return tr(
      `${state.stage.name} complete! Saves: ${state.nearMissSaves} · Sips: ${state.coffeeSips} · ${getAlertnessPct(state)}% alert`,
      `${state.stage.name} 무사 완주! 아슬아슬 생환 ${state.nearMissSaves}회 · 아아 ${state.coffeeSips}모금 · 각성도 ${getAlertnessPct(state)}%`,
    );
  }
  const victim = state.thunkSide === 'left' ? tr("the bodybuilder", '헬스 거구') : tr("your boss", '예민한 부장님');
  return tr(
    `You landed on ${victim}’s shoulder with ${rem} m to go! Saves: ${state.nearMissSaves}`,
    `도착 ${rem}m 남기고 ${victim} 어깨에 착지! (아슬아슬 생환 ${state.nearMissSaves}회)`,
  );
}

export function getEncodedGhost(state: GameState): string {
  return encodeGhostInputs(state.inputLog);
}

export function stepGame(state: GameState, input: StepInput, dt = FIXED_DT): StepEvents {
  const events: StepEvents = {
    telegraphStarted: null,
    eventFired: null,
    coffeeSipped: false,
    nearMissSaved: false,
    railClack: false,
    thunkedSide: null,
    cleared: false,
    openResult: false,
  };

  state.fixedTicks += 1;
  state.cameraTrauma = Math.max(0, state.cameraTrauma - dt * 2.1);
  state.coffeeFlashTimer = Math.max(0, state.coffeeFlashTimer - dt);

  // Drain hitstop before the aftermath branch so a thunk cannot pin it forever.
  state.hitstopSec = Math.max(0, state.hitstopSec - dt);

  if (state.status === 'ready') {
    // Gentle idle train rhythm on title screen
    const t = state.fixedTicks * dt;
    state.trainRoll = Math.sin(t * 1.45) * 0.012;
    state.strapAngle = Math.sin(t * 1.45 + 0.5) * 0.08;
    state.headAngle = Math.sin(t * 1.1) * 0.14;
    return events;
  }

  if (state.status === 'aftermath') {
    state.aftermathSec -= dt;
    // Freeze the straps on impact without delaying the result ticket.
    if (state.hitstopSec > 0) return events;
    state.strapVel += (-18 * state.strapAngle - 2.4 * state.strapVel) * dt;
    state.strapAngle += state.strapVel * dt;
    if (state.aftermathSec <= 0) {
      state.status = state.thunkSide ? 'thunked' : 'cleared';
      events.openResult = true;
    }
    return events;
  }

  if (state.status !== 'playing') {
    return events;
  }

  const st = state.stage;
  state.elapsedSec += dt;
  state.progress = Math.min(1, state.elapsedSec / st.durationSec);
  state.distanceRemainingM = Math.max(0, st.distanceM * (1 - state.progress));
  state.coffeeCooldown = Math.max(0, state.coffeeCooldown - dt);

  // Rhythmic subway rail clack
  state.railClackAccum += dt;
  const clackPeriod = Math.max(0.46, 0.72 - state.progress * 0.18);
  if (state.railClackAccum >= clackPeriod) {
    state.railClackAccum -= clackPeriod;
    events.railClack = true;
  }

  // Bit 0 is left, bit 1 is right, and bit 2 is coffee. All combinations stay unique.
  const q =
    (input.pullLeft ? 1 : 0) |
    (input.pullRight ? 2 : 0) |
    (input.sipCoffee ? 4 : 0);
  state.inputLog.push(q);

  state.director.step(state.progress);
  state.drowsiness = Math.min(0.98, state.drowsiness + state.director.fatigueRate * dt);

  // Iced Americano burst rescue!
  if (input.sipCoffee && state.coffeeCooldown <= 0) {
    state.coffeeCooldown = st.coffeeCooldownSec;
    state.coffeeFlashTimer = 0.55;
    state.coffeeSips += 1;
    state.drowsiness = Math.max(0.08, state.drowsiness - 0.34);
    state.headVel *= 0.22;
    state.headAngle *= 0.48;
    state.cameraTrauma = Math.min(1, state.cameraTrauma + 0.28);
    events.coffeeSipped = true;
  }

  // Drifting sleep bias
  state.drowsyDriftTimer -= dt;
  if (state.drowsyDriftTimer <= 0) {
    state.drowsyDriftTimer = 1.1 + state.rng('drift') * 1.4;
    const flip = state.rng('driftDir') < 0.58 ? -Math.sign(state.drowsyBias || 1) : Math.sign(state.drowsyBias || 1);
    state.drowsyBias = flip * (0.55 + state.rng('driftMag') * 0.65);
  }

  // Escalating subway curve / brake / feint director
  if (state.queuedFollowupTimer > 0) {
    state.queuedFollowupTimer -= dt;
    if (state.queuedFollowupTimer <= 0) {
      state.activeEvent = state.queuedFollowupDir < 0 ? 'curve_left' : 'curve_right';
      state.eventDir = state.queuedFollowupDir;
      state.telegraphRemaining = Math.max(0.38, st.telegraphSec * 0.72);
      state.feintSwapped = false;
      events.telegraphStarted = state.activeEvent;
    }
  } else if (state.telegraphRemaining > 0) {
    state.telegraphRemaining -= dt;
    // Feint swap halfway through telegraph on Stage 3-5!
    if (
      state.activeEvent === 'feint_curve' &&
      !state.feintSwapped &&
      state.telegraphRemaining <= st.telegraphSec * 0.42
    ) {
      state.feintSwapped = true;
      state.eventDir = -state.eventDir;
    }
    // Hanging straps telegraph the upcoming lateral G force!
    state.strapVel += (state.eventDir * 9.5) * dt;
    if (state.telegraphRemaining <= 0) {
      state.eventPushRemaining = state.activeEvent === 'brake_jerk' ? 0.52 : 0.76;
      state.headVel += state.eventDir * st.eventImpulse * state.director.impulseScale;
      state.cameraTrauma = Math.min(1, state.cameraTrauma + 0.42);
      events.eventFired = state.activeEvent;
      // Chance for a counter-whip follow-up on Lv.2+
      if (state.activeEvent !== 'cough_jolt' && state.rng('whip') < st.doubleWhipChance) {
        state.queuedFollowupDir = -state.eventDir;
        state.queuedFollowupTimer = 1.05;
      }
    }
  } else if (state.eventPushRemaining > 0) {
    state.eventPushRemaining -= dt;
    if (state.eventPushRemaining <= 0) {
      state.activeEvent = 'none';
      state.eventDir = 0;
    }
  } else {
    state.nextEventTimer -= dt;
    if (state.nextEventTimer <= 0 && state.progress < 0.92) {
      state.nextEventTimer =
        (st.eventIntervalMin + state.rng('evTime') * (st.eventIntervalMax - st.eventIntervalMin)) * state.director.intervalScale;

      const roll = state.rng('evKind');
      // Bias push slightly toward the side with slightly more room or current lean for fair tension
      const dir = state.rng('evDir') < 0.5 ? -1 : 1;
      state.eventDir = dir;
      state.feintSwapped = false;
      if (roll < st.microJoltChance) {
        state.activeEvent = 'cough_jolt';
        state.telegraphRemaining = Math.max(0.36, st.telegraphSec * 0.65);
      } else if (roll < st.microJoltChance + st.feintChance) {
        state.activeEvent = 'feint_curve';
        state.telegraphRemaining = st.telegraphSec;
      } else if (roll < 0.78) {
        state.activeEvent = dir < 0 ? 'curve_left' : 'curve_right';
        state.telegraphRemaining = st.telegraphSec;
      } else {
        state.activeEvent = 'brake_jerk';
        state.telegraphRemaining = st.telegraphSec;
      }
      events.telegraphStarted = state.activeEvent;
    }
  }

  // Inverted pendulum torque + drowsiness drift + active train push + player counterbalance
  const sinA = Math.sin(state.headAngle);
  const drowsyScale = 1 + state.drowsiness * 0.75;
  let torque = sinA * st.gravityTorque * drowsyScale;
  torque += state.drowsyBias * st.drowsyDriftStrength * (0.65 + state.drowsiness * 0.7);

  if (state.eventPushRemaining > 0) {
    torque += state.eventDir * st.eventImpulse * 1.45;
  }

  // Subtle ambient subway track oscillation
  const ambientSway = Math.sin(state.elapsedSec * 2.4) * 0.35 + Math.cos(state.elapsedSec * 5.1) * 0.16;
  torque += ambientSway;

  // Player control: pull head left (-1) or right (+1)
  let playerDir = 0;
  if (input.pullLeft) playerDir -= 1;
  if (input.pullRight) playerDir += 1;
  torque += playerDir * st.controlTorque;

  // Neck damping (stronger near center so players feel crisp snap-to-upright!)
  const damping = 2.9 + (Math.abs(state.headAngle) < 0.22 ? 0.9 : 0);
  state.headVel += (torque - state.headVel * damping) * dt;
  state.headVel = Math.max(-6.5, Math.min(6.5, state.headVel));
  state.headAngle += state.headVel * dt;

  // Hanging strap pendulum physics driven by train G-force
  const trainLateral = (state.eventPushRemaining > 0 ? state.eventDir * 1.35 : 0) + ambientSway * 0.35;
  state.strapVel += (-18 * state.strapAngle - 2.3 * state.strapVel + trainLateral * 6.5) * dt;
  state.strapAngle = Math.max(-0.62, Math.min(0.62, state.strapAngle + state.strapVel * dt));
  state.trainRoll += (trainLateral * 0.028 - state.trainRoll) * Math.min(1, dt * 6);

  // Danger zone & near-miss save detection
  const absDeg = Math.abs(radToDeg(state.headAngle));
  const marginDeg = Math.max(0, st.failAngleDeg - absDeg);
  if (marginDeg < state.closestSafeMarginDeg) {
    state.closestSafeMarginDeg = Number(marginDeg.toFixed(1));
  }

  const dangerThreshold = st.failAngleDeg * 0.72;
  if (absDeg >= dangerThreshold) {
    state.wasInDanger = true;
    state.dangerPeakDeg = Math.max(state.dangerPeakDeg, absDeg);
  } else if (state.wasInDanger && absDeg <= st.failAngleDeg * 0.32) {
    state.wasInDanger = false;
    state.dangerPeakDeg = 0;
    state.nearMissSaves += 1;
    state.drowsiness = Math.max(0.1, state.drowsiness - 0.08);
    events.nearMissSaved = true;
  }

  // Fail condition: Head THUNKS onto neighbor's shoulder!
  const failRad = degToRad(st.failAngleDeg);
  if (Math.abs(state.headAngle) >= failRad) {
    const side: NeighborSide = state.headAngle < 0 ? 'left' : 'right';
    state.headAngle = (side === 'left' ? -1 : 1) * (failRad + 0.08);
    state.headVel = 0;
    state.thunkSide = side;
    state.status = 'aftermath';
    state.hitstopSec = 0.085;
    state.aftermathSec = 0.38; // 380ms comedic aftermath beat before ticket appears!
    state.cameraTrauma = 0.95;
    events.thunkedSide = side;
    return events;
  }

  // Clear condition: Arrived at destination station!
  if (state.progress >= 1) {
    state.status = 'aftermath';
    state.aftermathSec = 0.36;
    state.thunkSide = null;
    events.cleared = true;
  }

  return events;
}
