/**
 * Procedural zero-asset WebAudio SFX & rhythmic tension synth for Cheese Dash.
 * Strictly lazy-unlocked on first user gesture with latencyHint: 'interactive'.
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

export function playTelegraphPing(level: number): void {
  if (!canPlay() || !ctx) return;
  const now = ctx.currentTime;
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  const pitchJitter = 0.96 + Math.random() * 0.08;
  osc.type = 'sine';
  osc.frequency.setValueAtTime((760 + level * 95) * pitchJitter, now);
  osc.frequency.exponentialRampToValueAtTime((1180 + level * 120) * pitchJitter, now + 0.07);
  gain.gain.setValueAtTime(0.055, now);
  gain.gain.exponentialRampToValueAtTime(0.001, now + 0.09);
  osc.connect(gain);
  gain.connect(ctx.destination);
  osc.start(now);
  osc.stop(now + 0.095);
}

export function playKnifeSlice(cutRatio: number): void {
  if (!canPlay() || !ctx) return;
  const now = ctx.currentTime;

  // 1. Metallic chop transient (filtered noise burst)
  const bufLen = Math.floor(ctx.sampleRate * 0.14);
  const buf = ctx.createBuffer(1, bufLen, ctx.sampleRate);
  const data = buf.getChannelData(0);
  for (let i = 0; i < bufLen; i += 1) {
    data[i] = (Math.random() * 2 - 1) * Math.exp(-i / (bufLen * 0.24));
  }
  const noise = ctx.createBufferSource();
  noise.buffer = buf;
  const filter = ctx.createBiquadFilter();
  filter.type = 'bandpass';
  filter.frequency.setValueAtTime(1900 + cutRatio * 900, now);
  filter.Q.value = 1.6;
  const nGain = ctx.createGain();
  nGain.gain.setValueAtTime(0.24, now);
  nGain.gain.exponentialRampToValueAtTime(0.001, now + 0.14);
  noise.connect(filter).connect(nGain).connect(ctx.destination);
  noise.start(now);

  // 2. Cutting board thud + squishy cheese drop
  const thud = ctx.createOscillator();
  const tGain = ctx.createGain();
  thud.type = 'triangle';
  thud.frequency.setValueAtTime(210, now);
  thud.frequency.exponentialRampToValueAtTime(58, now + 0.13);
  tGain.gain.setValueAtTime(0.22, now);
  tGain.gain.exponentialRampToValueAtTime(0.001, now + 0.14);
  thud.connect(tGain).connect(ctx.destination);
  thud.start(now);
  thud.stop(now + 0.15);
}

export function playDashWhoosh(): void {
  if (!canPlay() || !ctx) return;
  const now = ctx.currentTime;
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = 'sawtooth';
  osc.frequency.setValueAtTime(240, now);
  osc.frequency.exponentialRampToValueAtTime(620, now + 0.08);
  const lp = ctx.createBiquadFilter();
  lp.type = 'lowpass';
  lp.frequency.setValueAtTime(1200, now);
  gain.gain.setValueAtTime(0.07, now);
  gain.gain.exponentialRampToValueAtTime(0.001, now + 0.1);
  osc.connect(lp).connect(gain).connect(ctx.destination);
  osc.start(now);
  osc.stop(now + 0.11);
}

export function playVictoryFanfare(): void {
  if (!canPlay() || !ctx) return;
  const now = ctx.currentTime;
  const notes = [523.25, 659.25, 783.99, 1046.5];
  notes.forEach((freq, i) => {
    if (!ctx) return;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'triangle';
    const start = now + i * 0.08;
    osc.frequency.setValueAtTime(freq, start);
    gain.gain.setValueAtTime(0.11, start);
    gain.gain.exponentialRampToValueAtTime(0.001, start + 0.32);
    osc.connect(gain).connect(ctx.destination);
    osc.start(start);
    osc.stop(start + 0.34);
  });
}

export function playMeltSizzle(): void {
  if (!canPlay() || !ctx) return;
  const now = ctx.currentTime;
  const notes = [311.13, 277.18, 233.08, 174.61];
  notes.forEach((freq, i) => {
    if (!ctx) return;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'sawtooth';
    const start = now + i * 0.11;
    osc.frequency.setValueAtTime(freq, start);
    osc.frequency.exponentialRampToValueAtTime(freq * 0.88, start + 0.16);
    const lp = ctx.createBiquadFilter();
    lp.type = 'lowpass';
    lp.frequency.value = 680;
    gain.gain.setValueAtTime(0.085, start);
    gain.gain.exponentialRampToValueAtTime(0.001, start + 0.18);
    osc.connect(lp).connect(gain).connect(ctx.destination);
    osc.start(start);
    osc.stop(start + 0.19);
  });
}

export function playFeintAlert(): void {
  if (!canPlay() || !ctx) return;
  const now = ctx.currentTime;
  [920, 1280].forEach((freq, i) => {
    if (!ctx) return;
    const t = now + i * 0.048;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'triangle';
    osc.frequency.setValueAtTime(freq, t);
    gain.gain.setValueAtTime(0.08, t);
    gain.gain.exponentialRampToValueAtTime(0.001, t + 0.06);
    osc.connect(gain).connect(ctx.destination);
    osc.start(t);
    osc.stop(t + 0.065);
  });
}

export function playDodgeChime(): void {
  if (!canPlay() || !ctx) return;
  const now = ctx.currentTime;
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = 'sine';
  osc.frequency.setValueAtTime(880, now);
  osc.frequency.exponentialRampToValueAtTime(1320, now + 0.09);
  gain.gain.setValueAtTime(0.09, now);
  gain.gain.exponentialRampToValueAtTime(0.001, now + 0.12);
  osc.connect(gain).connect(ctx.destination);
  osc.start(now);
  osc.stop(now + 0.13);
}
