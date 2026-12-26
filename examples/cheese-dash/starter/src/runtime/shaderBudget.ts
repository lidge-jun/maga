/**
 * OpenGame Stage 5 Runtime Module — 3.5ms/Frame Shader Warmup Queue & Pipeline Cache
 * Ported & generalized from koreauni-gta (src/render/compile.ts).
 *
 * Prevents 300-1,500ms first-draw shader stutter spikes by:
 *  1. Capping first-draw shader work to FIRST_DRAWS_MS (3.5ms) per visible frame.
 *  2. Limiting newly dispatched GPU pipelines to NEW_AT_ONCE (2) per frame and AT_ONCE (12) in-flight.
 *  3. Prioritizing 'core' (ground/walls) over 'fine' (signs/panes/foliage).
 *  4. Retaining compiled pipeline cache entries for the lifetime of a Material across chunk unloads.
 */

export const FIRST_DRAWS_MS = 3.5;
export const HIDDEN_DRAWS_MS = 16.0;
export const LOADING_DRAWS_MS = 50.0;
export const NEW_AT_ONCE = 2;
export const HIDDEN_AT_ONCE = 6;
export const LOADING_AT_ONCE = 24;
export const AT_ONCE = 12;
export const WARM_FRAMES = 6;

export type ShaderPriority = 'core' | 'fine';

export interface ShaderWarmupTask {
  readonly id: string;
  readonly materialKey: string;
  readonly priority: ShaderPriority;
  compile: () => Promise<void> | void;
}

export interface ShaderRehearsalHandle {
  ready(): boolean;
  end(): void;
}

export interface ShaderBudgetOptions {
  maxMsPerFrame?: number;
  maxNewPerFrame?: number;
  maxConcurrent?: number;
}

export interface ShaderBudgetStats {
  queued: number;
  inFlight: number;
  compiledTotal: number;
  cachedPipelines: number;
  deferredFrames: number;
  longestFrameMs: number;
}

interface RehearsalEntry {
  readonly keys: readonly string[];
  readonly startedFrame: number;
  ended: boolean;
}

export class ShaderBudgetQueue {
  private readonly coreQueue: ShaderWarmupTask[] = [];
  private readonly fineQueue: ShaderWarmupTask[] = [];
  private readonly pipelineCache = new Map<string, { materialKey: string; compiledAtFrame: number }>();
  private readonly materialIndex = new Map<string, Set<string>>();
  private readonly inFlightKeys = new Set<string>();
  private readonly rehearsals = new Set<RehearsalEntry>();

  private readonly maxMsPerFrame: number;
  private readonly maxNewPerFrame: number;
  private readonly maxConcurrent: number;

  private frame = 0;
  private compiledTotal = 0;
  private deferredFrames = 0;
  private longestFrameMs = 0;
  private loadingCurtain = false;

  constructor(options: ShaderBudgetOptions = {}) {
    this.maxMsPerFrame = options.maxMsPerFrame ?? FIRST_DRAWS_MS;
    this.maxNewPerFrame = options.maxNewPerFrame ?? NEW_AT_ONCE;
    this.maxConcurrent = options.maxConcurrent ?? AT_ONCE;
  }

  setLoadingCurtain(active: boolean): void {
    this.loadingCurtain = active;
  }

  hasCompiled(pipelineId: string): boolean {
    return this.pipelineCache.has(pipelineId);
  }

  enqueue(task: ShaderWarmupTask): void {
    if (this.pipelineCache.has(task.id) || this.inFlightKeys.has(task.id)) {
      return;
    }
    const targetQueue = task.priority === 'core' ? this.coreQueue : this.fineQueue;
    for (let i = 0; i < targetQueue.length; i++) {
      if (targetQueue[i]!.id === task.id) return;
    }
    targetQueue.push(task);
  }

  /**
   * Rehearses a set of pipeline keys without showing the meshes until all keys
   * are compiled and WARM_FRAMES have elapsed (prevents floating signs/panes).
   */
  rehearse(pipelineKeys: readonly string[]): ShaderRehearsalHandle {
    const entry: RehearsalEntry = {
      keys: pipelineKeys,
      startedFrame: this.frame,
      ended: false,
    };
    this.rehearsals.add(entry);
    return {
      ready: (): boolean => {
        if (entry.ended) return true;
        if (this.frame - entry.startedFrame < WARM_FRAMES) return false;
        for (let i = 0; i < entry.keys.length; i++) {
          if (!this.pipelineCache.has(entry.keys[i]!)) return false;
        }
        return true;
      },
      end: (): void => {
        entry.ended = true;
        this.rehearsals.delete(entry);
      },
    };
  }

  /**
   * Retain compiled pipeline entries until the owning material is explicitly disposed,
   * preventing shader recompilation stutter when revisiting unloaded chunks.
   */
  retainMaterialPipeline(materialKey: string, pipelineId: string): void {
    this.pipelineCache.set(pipelineId, { materialKey, compiledAtFrame: this.frame });
    let bucket = this.materialIndex.get(materialKey);
    if (!bucket) {
      bucket = new Set<string>();
      this.materialIndex.set(materialKey, bucket);
    }
    bucket.add(pipelineId);
  }

  releaseMaterialPipelines(materialKey: string): void {
    const bucket = this.materialIndex.get(materialKey);
    if (!bucket) return;
    for (const id of bucket) {
      this.pipelineCache.delete(id);
    }
    this.materialIndex.delete(materialKey);
  }

  stepFrame(hidden = false): void {
    this.frame += 1;
    const msBudget = this.loadingCurtain
      ? LOADING_DRAWS_MS
      : hidden
        ? HIDDEN_DRAWS_MS
        : this.maxMsPerFrame;
    const newCap = this.loadingCurtain
      ? LOADING_AT_ONCE
      : hidden
        ? HIDDEN_AT_ONCE
        : this.maxNewPerFrame;

    const frameStart = performance.now();
    let dispatched = 0;

    while (
      dispatched < newCap &&
      this.inFlightKeys.size < this.maxConcurrent &&
      (this.coreQueue.length > 0 || this.fineQueue.length > 0)
    ) {
      const elapsed = performance.now() - frameStart;
      if (elapsed >= msBudget) {
        this.deferredFrames += 1;
        break;
      }

      const task = this.coreQueue.length > 0 ? this.coreQueue.shift()! : this.fineQueue.shift()!;
      if (this.pipelineCache.has(task.id) || this.inFlightKeys.has(task.id)) {
        continue;
      }

      dispatched += 1;
      this.inFlightKeys.add(task.id);
      const finalize = (): void => {
        this.inFlightKeys.delete(task.id);
        this.retainMaterialPipeline(task.materialKey, task.id);
        this.compiledTotal += 1;
      };

      try {
        const res = task.compile();
        if (res && typeof (res as Promise<void>).then === 'function') {
          void (res as Promise<void>).then(finalize, () => {
            this.inFlightKeys.delete(task.id);
          });
        } else {
          finalize();
        }
      } catch {
        this.inFlightKeys.delete(task.id);
      }
    }

    const totalElapsed = performance.now() - frameStart;
    if (totalElapsed > this.longestFrameMs) {
      this.longestFrameMs = totalElapsed;
    }
  }

  getStats(): ShaderBudgetStats {
    return {
      queued: this.coreQueue.length + this.fineQueue.length,
      inFlight: this.inFlightKeys.size,
      compiledTotal: this.compiledTotal,
      cachedPipelines: this.pipelineCache.size,
      deferredFrames: this.deferredFrames,
      longestFrameMs: Number(this.longestFrameMs.toFixed(2)),
    };
  }
}
