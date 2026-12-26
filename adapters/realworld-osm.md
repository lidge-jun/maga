# Adapter: Real-World OSM + DEM World Generation (`realworld-osm`)

> 목적: OpenStreetMap(Overpass/PBF)과 고도 DEM 데이터를 로컬 미터 좌표계(RH `+Y` Up, `-Z` Forward, `origin -> (0,0)`)로 투영해 OpenGame의 `world/world-spec.json` 및 `world/osm-config.json`과 연동하는 표준 어댑터 명세입니다.

---

## 1. CLI 초기화로 OSM 월드 스캐폴딩 생성

```bash
bin/opengame init ./my-city-game \
  --profile threejs-webgpu \
  --name "Anam Street Runner" \
  --genre open-world-action \
  --modeling hybrid-openmodeling \
  --world-source realworld-osm \
  --multiview \
  --with-starter
```

위 명령은 `world/world-spec.json`에 `worldSource: "realworld-osm"` 및 기본 `osm` 블록을 자동 생성하고, `opengame.json`의 `worldSource`와 `optimizationStage`를 오픈월드 실전 기본값으로 보정합니다.

---

## 2. Overpass / OSM 추출 → 로컬 미터 평면 투영 규격

### 2.1 Overpass 쿼리 추출 범위
프로젝트 루트 `world/osm-config.json`에 대상 지역의 위경도 원점과 추출 반경(미터)을 선언합니다:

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

### 2.2 로컬 미터 투영 공식 (WGS84 → RH `+Y` Up, `1 unit = 1m`)

```python
import math

def latlng_to_local_xz(lat: float, lng: float, origin_lat: float, origin_lng: float) -> tuple[float, float]:
    ky = 111132.95 - 559.85 * math.cos(2.0 * math.radians(origin_lat))
    kx = 111412.88 * math.cos(math.radians(origin_lat))
    x = round((lng - origin_lng) * kx, 2)   # +X = East
    z = round(-(lat - origin_lat) * ky, 2)  # -Z = North, +Z = South
    return x, z
```

- 모든 OSM 노드와 DEM 샘플은 위 공식을 통해 원점 `(0, 0)` 기준 로컬 미터 좌표로 1회 변환합니다.
- 좌표계 변환 타깃(Unity LH / Unreal LH `+Z` Up `1cm` / Roblox `0.28m/stud`)이 다르면 **인제스트 경계에서 1회만 추가 변환**합니다.

---

## 3. `world/world-spec.json` `osm` 블록 규격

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

---

## 4. 빌드 타임 지형·경사·감사 파이프라인 실행 순서

1. **OSM + DEM 인제스트 & 1차 차도 평탄화 (`build_world`):**
   - OSM 도로/건물 footprint 추출 → 차도 침범 건물 반평면 클리핑(`buildingRoadClearanceChecked: true`) → 4m `TerrainGrid` 샘플링 및 차도 경사 ≤12% 보정 → 초기 `world.json` + `nav.bin` 생성.
2. **보도·보행로 경사 계획 & 적용 (`plan_slopes` → `world/slopes.json` → `apply_slopes`):**
   - 랜드마크 지면 패치를 고정 핀(`pins.json`)으로 잠그고, 보도(13cm 연석 오프셋)·보행로·법면을 평탄화해 밀리미터 단위 diff를 `slopes.json`에 기록 후 멱등 적용.
   - 36% 초과 급경사 보행로는 자동으로 `steps`(계단)으로 승격해 `nav.bin`에 반영.
3. **자동 지형·경사·클리어런스 감사:**
   - 4m 높이장 대각선 분할 == 물리 heightfield 대각선 일치 검증 (`heightfieldDiagonalAligned: true`)
   - 도로 요철 `< 1cm`, 차도 급꺾임 `< 0.4%`, 보도 급꺾임 `< 2%`, 건물 차도 침범 `0건` 확인
   - `bin/opengame lint --project <project_dir>` 실행해 `OSM_WORLD_SPEC_INVALID` 0건 확인.

> **주의:** `realworld-osm`으로 생성한 대규모 도시는 128m 청크 스트리밍, `Arrival` 원자적 스왑, 3.5ms 셰이더 분할, 4MB 업로드 예산이 필수이므로 반드시 [`references/11-production-optimization-stage.md`](../references/11-production-optimization-stage.md)의 Stage 5 최적화 게이트와 함께 적용하세요.
