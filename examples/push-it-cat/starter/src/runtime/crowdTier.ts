/**
 * OpenGame Stage 5 Runtime Module — 2-Tier Crowd Hysteresis & Rigged NPC Slot Manager
 * Ported & generalized from koreauni-gta (src/actors/crowd.ts & src/actors/npc_cast.ts).
 *
 * Strategy:
 *  - Distant crowd (up to hundreds of agents): 1-draw-call InstancedMesh sampling baked pose DataTexture (VAT).
 *  - Close-range NPCs: promoted to full 3D rigged SkinnedMesh slots within 28m, demoted past 31m (3m hysteresis).
 *  - Caps simultaneous rigged NPCs by quality tier (low: 8, medium: 16, high/ultra: 24) and max 2 promotions/frame.
 */

export const CROWD_PROMOTE_RADIUS_M = 28;
export const CROWD_DEMOTE_RADIUS_M = 31;
export const CROWD_MAX_DRAW_M = 260;
export const CROWD_SHADOW_CUTOFF_M = 55;
export const MAX_PROMOTES_PER_FRAME = 2;

export const PROP_LOD_NEAR_HYSTERESIS_M: readonly [number, number] = [14, 20];
export const PROP_LOD_FAR_HYSTERESIS_M: readonly [number, number] = [85, 135];

export type QualityTier = 'low' | 'medium' | 'high' | 'ultra';
export type CrowdTierState = 'culled' | 'instanced' | 'rigged';

export const MAX_RIGGED_SLOTS_BY_TIER: Readonly<Record<QualityTier, number>> = {
  low: 8,
  medium: 16,
  high: 24,
  ultra: 24,
};

export interface CrowdAgentRecord {
  readonly id: string;
  x: number;
  z: number;
  tier: CrowdTierState;
  riggedSlot: number; // -1 when not assigned a 3D rigged slot
  castsShadow: boolean;
}

export interface CrowdTierOptions {
  promoteRadiusM?: number;
  demoteRadiusM?: number;
  maxDrawM?: number;
  qualityTier?: QualityTier;
}

export interface CrowdTierStats {
  total: number;
  instanced: number;
  rigged: number;
  culled: number;
  promotions: number;
  demotions: number;
}

/**
 * Pure hysteresis tier selector: promotes to 'rigged' <= promoteM, demotes > demoteM.
 */
export function selectHysteresisTier(
  distanceM: number,
  current: CrowdTierState,
  promoteM = CROWD_PROMOTE_RADIUS_M,
  demoteM = CROWD_DEMOTE_RADIUS_M,
  maxDrawM = CROWD_MAX_DRAW_M,
): CrowdTierState {
  if (distanceM > maxDrawM) return 'culled';
  if (current === 'rigged') {
    return distanceM > demoteM ? 'instanced' : 'rigged';
  }
  return distanceM <= promoteM ? 'rigged' : 'instanced';
}

export class CrowdTierManager {
  private readonly promoteRadiusM: number;
  private readonly demoteRadiusM: number;
  private readonly maxDrawM: number;
  private readonly maxRiggedSlots: number;
  private readonly agents: CrowdAgentRecord[] = [];
  private readonly freeRiggedSlots: number[] = [];

  private readonly stats: CrowdTierStats = {
    total: 0,
    instanced: 0,
    rigged: 0,
    culled: 0,
    promotions: 0,
    demotions: 0,
  };

  constructor(options: CrowdTierOptions = {}) {
    this.promoteRadiusM = options.promoteRadiusM ?? CROWD_PROMOTE_RADIUS_M;
    this.demoteRadiusM = Math.max(this.promoteRadiusM + 1, options.demoteRadiusM ?? CROWD_DEMOTE_RADIUS_M);
    this.maxDrawM = options.maxDrawM ?? CROWD_MAX_DRAW_M;
    const tier = options.qualityTier ?? 'high';
    this.maxRiggedSlots = MAX_RIGGED_SLOTS_BY_TIER[tier];
    for (let i = this.maxRiggedSlots - 1; i >= 0; i--) {
      this.freeRiggedSlots.push(i);
    }
  }

  registerAgent(id: string, x: number, z: number): CrowdAgentRecord {
    const rec: CrowdAgentRecord = {
      id,
      x,
      z,
      tier: 'instanced',
      riggedSlot: -1,
      castsShadow: false,
    };
    this.agents.push(rec);
    return rec;
  }

  /**
   * Zero-allocation per-frame tier update (promotes <= 28m, demotes > 31m, caps 2 promotions/frame).
   */
  update(cameraX: number, cameraZ: number): void {
    let instanced = 0;
    let rigged = 0;
    let culled = 0;
    let promotedThisFrame = 0;

    // Pass 1: demote agents that moved beyond demoteRadiusM (31m) to free slots first
    for (let i = 0; i < this.agents.length; i++) {
      const agent = this.agents[i]!;
      const dist = Math.hypot(agent.x - cameraX, agent.z - cameraZ);
      agent.castsShadow = dist < CROWD_SHADOW_CUTOFF_M;
      const desired = selectHysteresisTier(dist, agent.tier, this.promoteRadiusM, this.demoteRadiusM, this.maxDrawM);

      if (agent.tier === 'rigged' && desired !== 'rigged') {
        if (agent.riggedSlot >= 0) {
          this.freeRiggedSlots.push(agent.riggedSlot);
          agent.riggedSlot = -1;
        }
        agent.tier = desired;
        this.stats.demotions += 1;
      } else if (agent.tier !== 'rigged' && desired === 'culled') {
        agent.tier = 'culled';
      } else if (agent.tier === 'culled' && desired !== 'culled') {
        agent.tier = 'instanced';
      }
    }

    // Pass 2: promote nearby agents within promoteRadiusM (28m) up to slot & per-frame limits
    for (let i = 0; i < this.agents.length; i++) {
      const agent = this.agents[i]!;
      if (agent.tier === 'instanced') {
        const dist = Math.hypot(agent.x - cameraX, agent.z - cameraZ);
        if (
          dist <= this.promoteRadiusM &&
          promotedThisFrame < MAX_PROMOTES_PER_FRAME &&
          this.freeRiggedSlots.length > 0
        ) {
          agent.riggedSlot = this.freeRiggedSlots.pop()!;
          agent.tier = 'rigged';
          promotedThisFrame += 1;
          this.stats.promotions += 1;
        }
      }

      if (agent.tier === 'rigged') rigged += 1;
      else if (agent.tier === 'instanced') instanced += 1;
      else culled += 1;
    }

    this.stats.total = this.agents.length;
    this.stats.instanced = instanced;
    this.stats.rigged = rigged;
    this.stats.culled = culled;
  }

  getStats(): Readonly<CrowdTierStats> {
    return this.stats;
  }
}
