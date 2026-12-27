/**
 * Procedural WebAudio SFX for 《지하철 2호선 졸지 마!》
 * Lazy interactive AudioContext (zero external .wav files, zero network requests).
 */

let audioCtx: AudioContext | null = null;
let muted = false;

export function unlockAudio(): void {
  if (!audioCtx && typeof window !== 'undefined') {
    const Ctor =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (Ctor) {
      audioCtx = new Ctor({ latencyHint: 'interactive' });
    }
  }
  if (audioCtx && audioCtx.state === 'suspended') {
    void audioCtx.resume();
  }
}

export function getAudioState(): string {
  if (muted) return 'muted';
  return audioCtx ? audioCtx.state : 'uninitialized';
}

export function isMuted(): boolean {
  return muted;
}

export function toggleMute(): boolean {
  muted = !muted;
  return muted;
}

function tone(
  freq: number,
  dur: number,
  type: OscillatorType,
  vol: number,
  delay = 0,
  endFreq?: number,
): void {
  if (muted || !audioCtx || audioCtx.state !== 'running') return;
  const now = audioCtx.currentTime + delay;
  const osc = audioCtx.createOscillator();
  const gain = audioCtx.createGain();
  osc.type = type;
  // Small per-call pitch jitter keeps repeated procedural cues from sounding robotic.
  const pitchJitter = 1 + (Math.random() * 0.10 - 0.05);
  osc.frequency.setValueAtTime(freq * pitchJitter, now);
  if (endFreq !== undefined) {
    osc.frequency.exponentialRampToValueAtTime(Math.max(20, endFreq * pitchJitter), now + dur);
  }
  gain.gain.setValueAtTime(0.0001, now);
  gain.gain.linearRampToValueAtTime(vol, now + 0.012);
  gain.gain.exponentialRampToValueAtTime(0.0001, now + dur);
  osc.connect(gain);
  gain.connect(audioCtx.destination);
  osc.start(now);
  osc.stop(now + dur + 0.02);
}

/** Soft rhythmic subway rail clackety-clack */
export function playRailClack(): void {
  tone(92, 0.045, 'triangle', 0.032, 0, 52);
  tone(78, 0.05, 'triangle', 0.025, 0.11, 44);
}

/** Seoul Metro 2-note announcement chime before sharp curve / brake */
export function playCurveWarning(isBrake: boolean): void {
  if (isBrake) {
    tone(784, 0.11, 'sine', 0.08, 0);
    tone(587.33, 0.18, 'sine', 0.08, 0.11);
    tone(1240, 0.24, 'sawtooth', 0.018, 0.18, 620);
  } else {
    tone(659.25, 0.12, 'sine', 0.075, 0);
    tone(880, 0.16, 'sine', 0.075, 0.12);
  }
}

/** Crisp Iced Americano slurp + ice cubes clinking */
export function playCoffeeSip(): void {
  tone(360, 0.14, 'sine', 0.06, 0, 880);
  tone(1680, 0.06, 'triangle', 0.055, 0.05, 1980);
  tone(2240, 0.07, 'triangle', 0.05, 0.11, 1840);
  tone(1174.66, 0.16, 'sine', 0.05, 0.14);
}

/** Near-miss recovery sparkle chime */
export function playNearMissSave(): void {
  tone(587.33, 0.09, 'triangle', 0.065, 0);
  tone(880, 0.14, 'triangle', 0.07, 0.07);
}

/** Comedic heavy head THUNK onto neighbor's shoulder + stern low groan */
export function playShoulderThunk(): void {
  tone(140, 0.16, 'sine', 0.16, 0, 42);
  tone(210, 0.28, 'sawtooth', 0.065, 0.09, 98);
  tone(155, 0.34, 'triangle', 0.07, 0.14, 82);
}

/** Seoul Metro cheerful destination arrival melody */
export function playStationClear(): void {
  const notes = [523.25, 659.25, 783.99, 1046.5];
  notes.forEach((n, i) => {
    tone(n, 0.22, 'triangle', 0.075, i * 0.09);
  });
}
