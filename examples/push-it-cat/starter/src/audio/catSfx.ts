import type { PropKind } from '../core/catGameCore';

/**
 * Procedural zero-asset WebAudio SFX for Push It, Cat!
 * Lazy-unlocked on first user gesture with latencyHint: 'interactive'.
 */

let ctx: AudioContext | null = null;
let muted = false;

export function unlockAudio(): void {
  if (!ctx && typeof window !== 'undefined') {
    const Ctor =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (Ctor) {
      ctx = new Ctor({ latencyHint: 'interactive' });
    }
  }
  if (ctx && ctx.state === 'suspended') {
    void ctx.resume();
  }
}

export function getAudioState(): string {
  if (muted) return 'muted';
  return ctx ? ctx.state : 'uninitialized';
}

export function toggleMute(): boolean {
  muted = !muted;
  return muted;
}

function canPlay(): boolean {
  return !muted && ctx !== null && ctx.state === 'running';
}

export function playOwnerWarningTick(isFeint: boolean): void {
  if (!canPlay() || !ctx) return;
  const now = ctx.currentTime;
  const notes = isFeint ? [980, 1340] : [740];
  notes.forEach((freq, i) => {
    if (!ctx) return;
    const t = now + i * 0.055;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'triangle';
    osc.frequency.setValueAtTime(freq, t);
    osc.frequency.exponentialRampToValueAtTime(freq * 1.18, t + 0.06);
    gain.gain.setValueAtTime(0.09, t);
    gain.gain.exponentialRampToValueAtTime(0.001, t + 0.08);
    osc.connect(gain).connect(ctx.destination);
    osc.start(t);
    osc.stop(t + 0.085);
  });
}

export function playOwnerStareChord(): void {
  if (!canPlay() || !ctx) return;
  const now = ctx.currentTime;
  for (const freq of [220, 311.13]) {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'sawtooth';
    osc.frequency.setValueAtTime(freq, now);
    const lp = ctx.createBiquadFilter();
    lp.type = 'lowpass';
    lp.frequency.setValueAtTime(720, now);
    gain.gain.setValueAtTime(0.05, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.22);
    osc.connect(lp).connect(gain).connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.24);
  }
}

export function playPowerBatSlap(): void {
  if (!canPlay() || !ctx) return;
  const now = ctx.currentTime;
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = 'triangle';
  osc.frequency.setValueAtTime(360, now);
  osc.frequency.exponentialRampToValueAtTime(110, now + 0.09);
  gain.gain.setValueAtTime(0.2, now);
  gain.gain.exponentialRampToValueAtTime(0.001, now + 0.1);
  osc.connect(gain).connect(ctx.destination);
  osc.start(now);
  osc.stop(now + 0.11);
}

export function playShatterCrash(kind: PropKind): void {
  if (!canPlay() || !ctx) return;
  const now = ctx.currentTime;
  const glassy = kind === 'wineglass' || kind === 'fishbowl';

  // 1. Filtered noise burst (shatter impact)
  const bufLen = Math.floor(ctx.sampleRate * 0.24);
  const buf = ctx.createBuffer(1, bufLen, ctx.sampleRate);
  const data = buf.getChannelData(0);
  for (let i = 0; i < bufLen; i += 1) {
    data[i] = (Math.random() * 2 - 1) * Math.exp(-i / (bufLen * 0.28));
  }
  const noise = ctx.createBufferSource();
  noise.buffer = buf;
  const bp = ctx.createBiquadFilter();
  bp.type = 'bandpass';
  bp.frequency.setValueAtTime(glassy ? 3400 : 1450, now);
  bp.Q.value = glassy ? 2.4 : 1.1;
  const nGain = ctx.createGain();
  nGain.gain.setValueAtTime(0.28, now);
  nGain.gain.exponentialRampToValueAtTime(0.001, now + 0.24);
  noise.connect(bp).connect(nGain).connect(ctx.destination);
  noise.start(now);

  // 2. Tinkling glass/ceramic shard harmonics + receipt register ping
  const freqs = glassy ? [2640, 3520, 4186, 1568] : [980, 1318, 1760];
  freqs.forEach((f, idx) => {
    if (!ctx) return;
    const t = now + idx * 0.025;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(f * (0.96 + Math.random() * 0.08), t);
    gain.gain.setValueAtTime(0.08, t);
    gain.gain.exponentialRampToValueAtTime(0.0008, t + 0.18);
    osc.connect(gain).connect(ctx.destination);
    osc.start(t);
    osc.stop(t + 0.19);
  });
}

export function playCaughtSpritz(): void {
  if (!canPlay() || !ctx) return;
  const now = ctx.currentTime;

  // 1. Spray bottle PSSHHT!
  const bufLen = Math.floor(ctx.sampleRate * 0.18);
  const buf = ctx.createBuffer(1, bufLen, ctx.sampleRate);
  const data = buf.getChannelData(0);
  for (let i = 0; i < bufLen; i += 1) {
    data[i] = (Math.random() * 2 - 1) * Math.exp(-i / (bufLen * 0.45));
  }
  const noise = ctx.createBufferSource();
  noise.buffer = buf;
  const hp = ctx.createBiquadFilter();
  hp.type = 'highpass';
  hp.frequency.value = 2600;
  const nGain = ctx.createGain();
  nGain.gain.setValueAtTime(0.22, now);
  nGain.gain.exponentialRampToValueAtTime(0.001, now + 0.18);
  noise.connect(hp).connect(nGain).connect(ctx.destination);
  noise.start(now);

  // 2. Startled cat meow pitch bend!
  const meow = ctx.createOscillator();
  const mGain = ctx.createGain();
  meow.type = 'triangle';
  meow.frequency.setValueAtTime(620, now + 0.05);
  meow.frequency.exponentialRampToValueAtTime(980, now + 0.13);
  meow.frequency.exponentialRampToValueAtTime(420, now + 0.28);
  mGain.gain.setValueAtTime(0.14, now + 0.05);
  mGain.gain.exponentialRampToValueAtTime(0.001, now + 0.30);
  meow.connect(mGain).connect(ctx.destination);
  meow.start(now + 0.05);
  meow.stop(now + 0.31);
}

export function playNervePurr(): void {
  if (!canPlay() || !ctx) return;
  const now = ctx.currentTime;
  [659.25, 987.77].forEach((freq, i) => {
    if (!ctx) return;
    const t = now + i * 0.05;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(freq, t);
    gain.gain.setValueAtTime(0.08, t);
    gain.gain.exponentialRampToValueAtTime(0.001, t + 0.14);
    osc.connect(gain).connect(ctx.destination);
    osc.start(t);
    osc.stop(t + 0.15);
  });
}

export function playStageClear(): void {
  if (!canPlay() || !ctx) return;
  const now = ctx.currentTime;
  [523.25, 659.25, 783.99, 1046.5].forEach((freq, i) => {
    if (!ctx) return;
    const t = now + i * 0.08;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'triangle';
    osc.frequency.setValueAtTime(freq, t);
    gain.gain.setValueAtTime(0.11, t);
    gain.gain.exponentialRampToValueAtTime(0.001, t + 0.3);
    osc.connect(gain).connect(ctx.destination);
    osc.start(t);
    osc.stop(t + 0.32);
  });
}
