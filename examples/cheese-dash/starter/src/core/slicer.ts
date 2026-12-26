/**
 * Pure 2D convex polygon half-plane clipping module for Cheese Dash.
 * Drives 3D ExtrudeGeometry, flying scraps, area/HP calculation, and share cards from ONE source of truth.
 */

export interface Vec2 {
  x: number;
  y: number;
}

export const MIN_SLIVER_AREA = 0.015;
const EPS = 1e-6;

export function makeInitialCheesePolygon(halfW = 0.56, halfD = 0.48): Vec2[] {
  // Slightly chamfered rectangular cheese block (CCW winding)
  const c = 0.08;
  return [
    { x: -halfW + c, y: -halfD },
    { x: halfW - c, y: -halfD },
    { x: halfW, y: -halfD + c },
    { x: halfW, y: halfD - c },
    { x: halfW - c, y: halfD },
    { x: -halfW + c, y: halfD },
    { x: -halfW, y: halfD - c },
    { x: -halfW, y: -halfD + c },
  ];
}

export function polygonArea(poly: readonly Vec2[]): number {
  if (poly.length < 3) return 0;
  let sum = 0;
  for (let i = 0; i < poly.length; i += 1) {
    const a = poly[i];
    const b = poly[(i + 1) % poly.length];
    sum += a.x * b.y - b.x * a.y;
  }
  return Math.abs(sum) * 0.5;
}

export function polygonCentroid(poly: readonly Vec2[]): Vec2 {
  if (poly.length === 0) return { x: 0, y: 0 };
  let area2 = 0;
  let cx = 0;
  let cy = 0;
  for (let i = 0; i < poly.length; i += 1) {
    const a = poly[i];
    const b = poly[(i + 1) % poly.length];
    const cross = a.x * b.y - b.x * a.y;
    area2 += cross;
    cx += (a.x + b.x) * cross;
    cy += (a.y + b.y) * cross;
  }
  if (Math.abs(area2) < EPS) {
    let sx = 0;
    let sy = 0;
    for (const p of poly) {
      sx += p.x;
      sy += p.y;
    }
    return { x: sx / poly.length, y: sy / poly.length };
  }
  return { x: cx / (3 * area2), y: cy / (3 * area2) };
}

export function polygonBounds(poly: readonly Vec2[]): { minX: number; maxX: number; minY: number; maxY: number } {
  let minX = Infinity;
  let maxX = -Infinity;
  let minY = Infinity;
  let maxY = -Infinity;
  for (const p of poly) {
    if (p.x < minX) minX = p.x;
    if (p.x > maxX) maxX = p.x;
    if (p.y < minY) minY = p.y;
    if (p.y > maxY) maxY = p.y;
  }
  return { minX, maxX, minY, maxY };
}

/**
 * Sutherland-Hodgman half-plane clip: keeps vertices where dot(p - origin, normal) >= 0.
 */
export function clipConvexPolygon(poly: readonly Vec2[], origin: Vec2, normal: Vec2): Vec2[] {
  if (poly.length < 3) return [];
  const out: Vec2[] = [];
  const dist = (p: Vec2): number => (p.x - origin.x) * normal.x + (p.y - origin.y) * normal.y;

  for (let i = 0; i < poly.length; i += 1) {
    const cur = poly[i];
    const nxt = poly[(i + 1) % poly.length];
    const dCur = dist(cur);
    const dNxt = dist(nxt);
    const curIn = dCur >= -EPS;
    const nxtIn = dNxt >= -EPS;

    if (curIn && nxtIn) {
      out.push(nxt);
    } else if (curIn && !nxtIn) {
      const denom = dCur - dNxt;
      if (Math.abs(denom) > EPS) {
        const t = dCur / denom;
        out.push({ x: cur.x + (nxt.x - cur.x) * t, y: cur.y + (nxt.y - cur.y) * t });
      }
    } else if (!curIn && nxtIn) {
      const denom = dCur - dNxt;
      if (Math.abs(denom) > EPS) {
        const t = dCur / denom;
        out.push({ x: cur.x + (nxt.x - cur.x) * t, y: cur.y + (nxt.y - cur.y) * t });
      }
      out.push(nxt);
    }
  }

  // Deduplicate near-identical consecutive vertices
  const cleaned: Vec2[] = [];
  for (const p of out) {
    const prev = cleaned[cleaned.length - 1];
    if (!prev || Math.hypot(p.x - prev.x, p.y - prev.y) > 1e-4) {
      cleaned.push(p);
    }
  }
  if (cleaned.length > 1) {
    const first = cleaned[0];
    const last = cleaned[cleaned.length - 1];
    if (Math.hypot(first.x - last.x, first.y - last.y) <= 1e-4) {
      cleaned.pop();
    }
  }
  return cleaned.length >= 3 ? cleaned : [];
}

export interface SliceOutcome {
  didSlice: boolean;
  survivor: Vec2[];
  scrap: Vec2[] | null;
  scrapNormal: Vec2;
  cutRatio: number;
}

/**
 * Slices a convex cheese polygon along an infinite line defined by (linePoint, lineAngleRad)
 * in the cheese's local 2D space. Larger half survives; smaller half becomes a flying scrap.
 */
export function sliceCheesePolygon(
  poly: readonly Vec2[],
  linePoint: Vec2,
  lineAngleRad: number,
): SliceOutcome {
  // Normal perpendicular to cut line direction
  const nx = -Math.sin(lineAngleRad);
  const ny = Math.cos(lineAngleRad);

  const posHalf = clipConvexPolygon(poly, linePoint, { x: nx, y: ny });
  const negHalf = clipConvexPolygon(poly, linePoint, { x: -nx, y: -ny });

  const areaPos = polygonArea(posHalf);
  const areaNeg = polygonArea(negHalf);
  const totalArea = polygonArea(poly);

  if (areaPos < MIN_SLIVER_AREA || areaNeg < MIN_SLIVER_AREA || totalArea <= EPS) {
    return {
      didSlice: false,
      survivor: [...poly],
      scrap: null,
      scrapNormal: { x: nx, y: ny },
      cutRatio: 0,
    };
  }

  if (areaPos >= areaNeg) {
    return {
      didSlice: true,
      survivor: posHalf,
      scrap: negHalf,
      scrapNormal: { x: -nx, y: -ny },
      cutRatio: areaNeg / totalArea,
    };
  }
  return {
    didSlice: true,
    survivor: negHalf,
    scrap: posHalf,
    scrapNormal: { x: nx, y: ny },
    cutRatio: areaPos / totalArea,
  };
}
