/**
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
