# Adapter: Real-World OSM + DEM World Generation (`realworld-osm`)

> **Purpose.** Project OpenStreetMap (Overpass or PBF) and DEM elevation data into local metric coordinates (RH `+Y` up, `-Z` forward, `origin -> (0,0)`), and connect them to `world/world-spec.json` and `world/osm-config.json` in a MAGA project.

Commands below use `maga`. The legacy name `opengame` runs the same CLI.

---

## 1. Scaffold an OSM world from the CLI

```bash
maga init ./my-city-game \
  --profile threejs-webgpu \
  --name "Anam Street Runner" \
  --genre open-world-action \
  --modeling hybrid-openmodeling \
  --world-source realworld-osm \
  --multiview \
  --with-starter
```

This command writes `worldSource: "realworld-osm"` and a default `osm` block to `world/world-spec.json`. It also sets `worldSource` and `optimizationStage` in `maga.json` to open-world production defaults. Projects that still use the older `opengame.json` keep working.

---

## 2. From Overpass or OSM extraction to a local metric plane

### 2.1 Extraction area
Declare the latitude and longitude of the origin and the extraction size in meters in `world/osm-config.json`.

```json
{
  "schemaVersion": "1.0.0",
  "source": "overpass-api",
  "originLat": 37.5894,
  "originLng": 127.0323,
  "bboxMeters": 1024,
  "demSource": "terrarium-tiles",
  "terrainGridStepMeters": 4,
  "maxRoadSlopePct": 12,
  "sidewalkOffsetMeters": 0.13,
  "stairPromoteSlopePct": 36,
  "roadRoughnessMaxCm": 1.0,
  "layers": {
    "driveRoads": ["trunk", "primary", "secondary", "tertiary", "residential", "living_street", "service", "unclassified"],
    "walkWays": ["sidewalk", "footway", "path", "pedestrian", "steps", "crossing"],
    "buildings": true,
    "pois": ["shop", "amenity", "public_transport", "entrance"]
  },
  "outputs": {
    "rawOsmCache": ".cache/osm-raw.json",
    "slopesPlan": "world/slopes.json",
    "bakedWorld": "world/baked/world.json",
    "bakedNav": "world/baked/nav.bin"
  }
}
```

### 2.2 Local metric projection (WGS84 → RH `+Y` up, `1 unit = 1m`)

```python
import math

def latlng_to_local_xz(lat: float, lng: float, origin_lat: float, origin_lng: float) -> tuple[float, float]:
    ky = 111132.95 - 559.85 * math.cos(2.0 * math.radians(origin_lat))
    kx = 111412.88 * math.cos(math.radians(origin_lat))
    x = round((lng - origin_lng) * kx, 2)   # +X = East
    z = round(-(lat - origin_lat) * ky, 2)  # -Z = North, +Z = South
    return x, z
```

- Convert every OSM node and DEM sample once with this formula into local meters around the origin `(0, 0)`.
- If the target uses another coordinate system (Unity LH, Unreal LH `+Z` up `1cm`, or Roblox `0.28m/stud`), **convert exactly once more at the ingestion boundary**.

---

## 3. The `osm` block in `world/world-spec.json`

```json
{
  "worldSource": "realworld-osm",
  "osm": {
    "originLat": 37.5894,
    "originLng": 127.0323,
    "bboxMeters": 1024,
    "terrainGridStepMeters": 4,
    "maxRoadSlopePct": 12,
    "sidewalkOffsetMeters": 0.13,
    "heightfieldDiagonalAligned": true,
    "buildingRoadClearanceChecked": true,
    "roadRoughnessMaxCm": 1.0,
    "slopesPlanPath": "world/slopes.json"
  }
}
```

The example shows an audited world. `maga init` writes `buildingRoadClearanceChecked: false`. Set it to `true` only after the audit in Section 4 has passed.

---

## 4. Build-time order for terrain, slopes and audits

1. **Ingest OSM and DEM, then flatten roads (`build_world`)**
   - Extract OSM road and building footprints, and clip buildings that intrude on a road with half planes (`buildingRoadClearanceChecked: true`).
   - Sample the 4 m `TerrainGrid`, correct road slopes to ≤12%, and write the first `world.json` and `nav.bin`.
2. **Plan and apply sidewalk and walkway slopes (`plan_slopes` → `world/slopes.json` → `apply_slopes`)**
   - Lock landmark ground patches with fixed pins (`pins.json`). Flatten sidewalks (13 cm curb offset), walkways and embankments, record the millimeter-level diff in `slopes.json` and apply it idempotently.
   - Promote walkways steeper than 36% to `steps` automatically and write them to `nav.bin`.
3. **Audit terrain, slopes and clearance automatically**
   - The diagonal split of the 4 m height field matches the physics heightfield (`heightfieldDiagonalAligned: true`).
   - Road roughness is `< 1cm`, abrupt grade change is `< 0.4%` on roads and `< 2%` on sidewalks, and buildings intruding on roads number `0`.
   - `maga lint --project <project_dir>` reports zero `OSM_WORLD_SPEC_INVALID` findings.

> **Note.** A large city built with `realworld-osm` needs 128 m chunk streaming, atomic `Arrival` swaps, 3.5 ms shader slices and a 4 MB upload budget. Apply it together with the Stage 5 optimization gate in [`references/11-production-optimization-stage.md`](../references/11-production-optimization-stage.md).
