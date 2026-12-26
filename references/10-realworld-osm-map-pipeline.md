# Reference 10 — Real-World OSM + DEM Map Pipeline (`world-source` 선택지)

> **목적:** 게임 월드를 만들 때 **"가상 수동 제작(`fictional-handcrafted`)"**, **"절차적 생성(`fictional-pcg`)"**, **"실제 지도 기반(`realworld-osm`)"** 중 어떤 소스로 월드를 구축할지 명확한 선택지(선택지 6)로 제공하고, 실존 캠퍼스·상권·도시 오픈월드(`koreauni-gta` 실전 파이프라인)를 **OpenStreetMap + 고도 DEM + 경사 평탄화(`slopes.json`) + 보도 레이캐스트 + 도로/건물 자동 감사** 규격으로 일반화합니다.

---

## 1. 선택지 6 — 월드 생성 방식 (`--world-source`) 비교

| `world-source` | 생성 방식 | 장점 | 단점 / 주의 | 추천 장르 & 사례 |
|---|---|---|---|---|
| **`fictional-handcrafted`** *(기본값)* | 가상 맵 수동/템플릿 설계 (허브·던전·스테이지) | 레벨 디자인 페이싱(기승전결·시선 유도) 100% 통제, 소규모/초경량 번들 | 넓은 도시 스케일 수동 배치 시 공수 급증 | 메트로배니아, 액션 RPG 허브, 스테이지 아케이드, 비주얼 노벨 |
| **`fictional-pcg`** | 절차적 생성 (WFC / BSP / Mission-Space Graph) | 시드 기반 무한 리플레이성, 맵 제작 비용 최소화 | 단조로움 방지용 모듈 다양성·소프트락 검증 필수 | 로그라이크, 던전 크롤러, 무한 서바이벌 |
| **`realworld-osm`** | **실제 지도(OpenStreetMap + 고도 DEM/TerrainGrid) 기반 월드 생성** | 실존 지형·도로망·건물 footprint·POI를 1:1 미터 스케일로 자동 추출, 강력한 현실감·로컬 바이럴 | 원시 OSM/DEM 노이즈(급경사·건물 차도 침범·계단/보도 단차) 자동 평탄화 및 감사 파이프라인 필수 | 실존 상권·캠퍼스·도시 오픈월드 GTA식, 드라이빙/배달/탐험 시뮬레이션 |

---

## 2. `realworld-osm` 실전 파이프라인 (`koreauni-gta` 검증 아키텍처 일반화)

실존 지도를 게임에 그대로 올리면 DEM 해상도 한계와 OSM 선형/폴리곤 오차 때문에 **차량이 날아가는 도로 요철, 30% 급경사 골목, 차도로 튀어나온 건물 모서리, 공중에 뜬 보도**가 반드시 발생합니다. `koreauni-gta`는 다음 6단계 결정론적 빌드 파이프라인으로 이를 해결했습니다.

### 단계 1: OSM + DEM 원천 데이터 수집, Web Mercator 왜곡 차단 & Local ENU 미터 투영
- **원천 데이터 수집:** 소규모 영역(`≤ 수 km²`)은 `Overpass API`, 대량·반복 오프라인 빌드는 Geofabrik `.osm.pbf` + `Osmium Tool`(`osmium`) 또는 서버리스 `Protomaps (PMTiles)`로 도로(`highway`), 보행로(`sidewalk`/`footway`/`steps`), 건물(`building` footprint + `building:levels`/높이), POI를 추출합니다. 고도 데이터는 `Copernicus GLO-30 DEM`(글로벌 30m 상업/캐싱 가능), `Mapbox Terrain-RGB`, 또는 한국 특화 **국토정보플랫폼(NGII) 5m/10m DEM**을 조합합니다.
- **Web Mercator(`EPSG:3857`) 직접 사용 금지 (축척 왜곡 차단):**
  - Web Mercator 좌표를 게임 엔진 미터(m) 단위로 그대로 쓰면 위도 $\phi$에서 축척 왜곡 $k = \sec(\phi) = 1/\cos(\phi)$가 발생합니다. 예컨대 서울 위도 $37.5665^\circ$에서는 `1 / cos(37.5665°) ≈ 1.2617`로 **길이 +26.2%, 면적 +59.2% 과대 왜곡**이 발생합니다.
- **필수 투영 파이프라인 (`WGS84 → ECEF → Local ENU` 또는 위도 보정 접평면):**
  - 광역 도시(수 km~수십 km)는 `WGS84 (lat, lon, h)` → `ECEF (X, Y, Z)` → 원점 $(\phi_0, \lambda_0, h_0)$ 기준 **Local ENU (East-North-Up) 미터 접평면**으로 변환하고, `Right-handed Y-up (glTF/Three.js)` 좌표계에 `x = East`, `y = Up`, `z = -North`로 매핑합니다.
  - 캠퍼스·상권 규모(수 km 이내)에서는 아래 위도 보정 미터 접평면 근사(`koreauni-gta` 검증식)로도 정밀 직교 투영이 가능합니다:
    ```text
    KY = 111132.95 - 559.85 * cos(2 * radians(originLat))
    KX = 111412.88 * cos(radians(originLat))
    x  = (lon - originLng) * KX      // +X = East
    z  = -(lat - originLat) * KY     // -Z = North, +Z = South (RH +Y Up)
    ```
  - **부동소수점 지터(Floating-Point Jitter) 방지:** 청크/타일 정점은 반드시 타일 로컬 원점 기준 `Float32` 오프셋(`RTC_CENTER` 패턴)으로 저장하고, 10km 이상 거대 월드는 카메라 기준 원점 시프트(Origin Rebasing)를 적용합니다.
- **DEM/DSM 고도 디코딩 및 수직 기준면 단일화:**
  - **Mapbox Terrain-RGB 디코딩 공식:**
    ```text
    height_m = -10000 + ((R * 65536 + G * 256 + B) * 0.1)
    ```
  - **국내 NGII 5m/10m DEM 정합:** 원본 좌표계 `EPSG:5179`(UTM-K) 또는 `EPSG:5186`(중부원점)을 `gdalwarp -t_srs EPSG:4326 -r bilinear`로 재투영 후 Local ENU 그리드에 바이큐빅/바이리니어 보간합니다. 수직 기준면(EGM96/KNGeoid 정표고 vs WGS84 타원체고, 약 `20~30m` 차이) 혼용을 금지하고 모든 레이어의 수직 기준면을 단일화합니다.
  - **Bare-earth DEM vs DSM 구분 (Copernicus GLO-30 주의):** Copernicus GLO-30은 건물·수목 높이가 포함된 **DSM(수치표면모델, 절대 오차 `< 4m`)**이므로 광역 지형(Landform) 참고용으로만 사용하고, 출입문 문턱·1층 바닥의 절대 기준면으로 직접 쓰지 않습니다. 건물 폴리곤을 DSM 위에 중복 압출하면 지붕이 이중 부양하므로 지형 베이스는 반드시 **Bare-earth DEM**(또는 형태학적 필터링으로 건물 제거된 지형)을 사용합니다.
  - **고정 베이크 순서 (*Ghost Recon Wildlands*, GDC 2017 준용):** `bare-earth DEM → road stamp → building pad → terrain holes → meshes + physics colliders → props` 순서를 고정하며, 지형 셀당 단일 높이 소유권을 유지합니다. 지형·광장 패치가 변경되면 **겹치거나 반경 15m 접근로에 걸린 모든 랜드마크의 수직·출입구 감사를 반드시 재실행**합니다.

### 단계 2: 4m `TerrainGrid` 구축 & 물리 대각선 100% 일치
- 지형은 **`terrainGridStepMeters: 4`** (4m 간격) 균일 높이장(`h[j * nx + i]`)으로 샘플링합니다.
- **핵심 불변식 (`heightfieldDiagonalAligned: true`):**
  - 시각 지형 메시의 사각형 셀 삼각형 분할 대각선(예: `p + q <= 1` 기준 `(x0,z1)-(x1,z0)`)과 물리 엔진(Rapier `heightfield` + `FIX_INTERNAL_EDGES` 등)의 내부 대각선 분할 방향을 **수학적으로 100% 일치**시킵니다.
  - 대각선이 어긋나면 경사면에서 차량 바퀴가 땅속에 빠지거나 보이지 않는 턱에 걸려 튕겨 나갑니다.
  - 격자선 경계 레이캐스트 누락 방지를 위해 `castSure` (`+1.1cm`, `+0.7cm` 미세 오프셋 재시도) 패턴을 병행합니다.

### 단계 3: 도로-지형 접합(Road Grading / Cut-and-Fill) & `slopes.json` 경사 제어 (`maxRoadSlopePct <= 12%`)
단순 지형 표면 투영(draping) 시 도로가 옆으로 기울어(횡단경사 과다) 차량 물리·주행이 붕괴합니다. 원시 DEM을 도로·보도·건물 footprint에 맞춰 다음 **Road Grading(절토/성토)** 및 2패스 평탄화 규격으로 정제합니다:
1. **종단 평활화 & 등급별 경사 클램핑:** 도로 중심선(Centerline)을 따라 고도 프로파일을 추출해 Savitzky-Golay 또는 3차 스플라인으로 평활화하고, 도로 등급별 종단 경사 상한을 강제합니다(고속도로 `≤ 6%`, 간선도로 `≤ 8~10%`, 이면도로/경사로 **`maxRoadSlopePct <= 12%`** [하드 상한 `<= 15%`, 응급/특수 경사로 `<= 9%`]).
2. **평탄화 코리더(Cut-and-Fill) 스탬핑 & Z-fighting 차단:**
   - 차도+보도 폭(`road_width + 2 × sidewalk_width`)만큼 횡단면 고도를 평탄화(또는 `1.5~2%` 배수 크라운)하고, 도로 외곽 `shoulder_blend` 구간(`4~8m`)을 smoothstep으로 주변 DEM 지형과 절토/성토 블렌딩합니다.
   - 도로 메시는 스탬핑된 지형보다 **`+0.03~0.05m`** 띄우고 측면에 **`0.3m` 스커트(Skirt)**를 내려 Z-fighting과 지형 틈새(crack)를 차단합니다.
   - 교량(`bridge=yes`)과 터널(`tunnel=yes`)은 지형 스탬핑에서 제외하고 별도 구조물/포털로 분기합니다.
3. **2패스(`slopes.json` 계획 + `apply.py` 적용) & 급경사 계단 승격:**
   - 보도(`sidewalk`), 보행로(`footway`/`path`), 주변 둑을 랜드마크 지면 패치와 함께 밀리미터 단위 diff(`runs: [firstIdx, beforeMm[], afterMm[]]`)로 기록·적용합니다.
   - 평탄화 후에도 `36%`를 넘는 급경사 보행로는 자동으로 `steps`(계단) 세그먼트로 승격하고 내비게이션 그래프(`nav.bin`)에 `Stairs` 플래그를 반영합니다.
4. **건물 기초 자동 추적:** 지면이 변경된 셀 위의 건물 footprint는 `baseY`/`topGroundY`를 변경된 지형에 맞춰 동시 갱신합니다.

### 단계 4: 차도/보도 폭 추론, 연석 오프셋 & 건물 Footprint 직각화/층고 추정
- **도로 폭 · 차도/인도 분리(Lane & Sidewalk) 추론 규칙:**
  - OSM 태그 우선순위: `width` → `lanes × lane_width(3.25~3.5m)` → `highway` 클래스 기본값(`motorway` `14m`, `primary` `10.5m`, `secondary` `7.5m`, `residential` `5.5m`, `footway` `2.0m`).
  - `sidewalk=both|left|right|no` 및 `cycleway`를 파싱하되, 도심 주거/상업 지역에서 `sidewalk` 태그가 누락된 경우 양측 `1.5~2.5m` 인도 + **연석 높이 `13~15cm` (`0.13~0.15m`)** 오프셋으로 보차 분리를 자동 생성합니다.
  - 교차로(노드 차수 `≥ 3`)는 필렛(`fillet radius 4~8m`) + 횡단보도 폴리곤으로 스티칭합니다.
  - 보행자·프롭·가로등·표지판은 지형 근사값이 아니라 최종 확정된 지면/보도 표면에 대한 **하향 레이캐스트**로 접지합니다.
- **건물 Footprint 직각화 & 층고·기초 스커트 추정 (OSM Simple 3D Buildings):**
  - **Footprint 정제:** 자기교차(self-intersection) 제거 → Douglas-Peucker 단순화(허용오차 `0.2~0.4m`) → **근사 직각 스냅(`80°~100°` 각도를 `90°`로 보정)**해 수작업 OSM 폴리곤 비틀림 제거 → 반시계(CCW) 와인딩 통일.
  - **높이 추론 우선순위:** ① `height`(미터 직접 파싱) → ② `building:levels × floor_height`(`apartments/residential` `3.0m`, `commercial/office` `3.6~4.0m`, `industrial` `5.0m`) + `roof:height` → ③ 둘 다 누락 시 건물 면적·용도(`building=*`)·인근 블록 평균 기반 휴리스틱(단독주택 2층/6m, 상가 4층/14m, 아파트 15층/45m) + 결정론적 해시 시드 변동.
  - **경사지 건물 기준 바닥 & 기초 스커트(Foundation Skirt — 중요 수정):** 풋프린트 최고 지형 고도를 1층 바닥으로 일괄 고정하면 경사지 내리막 출입문이 공중에 떠 수직 절벽이 생깁니다. **1층 마감 바닥(`finishedFloorY`)은 반드시 주 출입구 외부 보행면(`primary-entrance-pedestrian-surface`)에서 도출**하고, 높이가 다른 보조 출입구는 계단(단높이 102~178mm, 디딤판 ≥279mm) 또는 경사로로 연결합니다. 기초 스커트는 풋프린트 최저 지형 고도 아래 **`-1.0m`**까지 연장해 경사지 건물 공중 부양을 원천 차단합니다.
  - **단일 건물 계획(`planBuilding`) 파사드 앵커 계약 (`CITY_FACADE_OR_SHADOW_DEFECT`):** 차양·간판·창 난간·옥상 설비 같은 모든 건물 부착 장식은 원본 OSM `roofY`나 임의 고정 층고(예: 3.0m)를 재계산하지 않고, **도시 빌더가 실제 지은 벽·창문·지붕 앵커(`planBuilding`)만 참조**해 오차 `<= 0.05m`로 부착합니다. (`koreauni-gta` `shop_facades.ts` 우회 시 차양 338/401개 오부착·창 난간 중앙값 0.95m 이탈·옥상물 최대 5.01m 부양 발생.)
  - **상가-상층부-옥상 3단 분절 & 원경 LOD 색 일관성:** 근거리(60m 이내) 건물은 1층 상가·중층부(창 깊이 0.05~0.20m 또는 인테리어 매핑)·옥상 파라펫/코니스를 분절하고, 밝은 무채색(`L* > 60, C* < 12`) 면적이 지나치게 단조롭지 않게 재료군을 분배합니다. 원경 LOD 블록은 근거리 벽과 기본색 점프(`dE <= 5`) 및 창문 유형 급변을 방지합니다.
  - **WebGPU/Three.js 0.188 도시·수목·조명 레시피:**
    - Three.js `0.188+` 내장 `examples/jsm/generators/CityGenerator.js` 및 `StreetTreeGenerator`(TSL/WebGPU, 수관 클럼프 노멀을 단일 구면에 55% 블렌딩, 가로수 보호판 포함)를 실존 도시 스타터/파사드 참고 기반으로 활용할 수 있습니다.
    - 야외 조명 비율은 태양/하늘/바닥 반사광 균형(예: Inigo Quilez 태양 `(1.64,1.27,0.99)` · 하늘 `(0.16,0.20,0.28)` · 반사 `(0.40,0.28,0.20)`, 태양 방향 안개 산란 `pow(sunAmount, 8)`)과 야간 점등 창문(10~60% 클러스터)·2700~3000K 가로등을 기준으로 튜닝합니다.
    - **Three.js 0.188 `GTAONode` 주의:** `distanceExponent`는 폐기되어 `GTAONode.js`에서 읽히지 않는 무효 파라미터이므로 반해상도 `radius`/`samples` 기반으로 설정합니다.

### 단계 5: 건물 차도 침범 0건 & 도로 요철 <1cm 자동 감사
OSM 데이터는 건물 폴리곤과 도로 중심선+폭이 겹치는 경우가 흔합니다. 빌드 타임에 다음 자동 감사를 통과해야 합니다:
- **건물 차도 침범 0건 (`buildingRoadClearanceChecked: true`):** 도로 반폭 + 안전 여유 공간(클리어런스)을 침범하는 건물 폴리곤은 반평면 클리핑(`halfplane`)으로 절단하거나 오프셋 보정해 차도 침범을 **0건**으로 강제합니다.
- **도로 요철 `< 1cm` & 급꺾임 감사 (`slopes.test.ts` 패턴):**
  - 도로를 `0.5m` 간격으로 샘플링해 `4m` 구간 2차 미분(급꺾임 `> 6%`) 비율을 차도 `< 0.4%`, 보도 `< 2%` 이내로 검증합니다.
  - 차도 횡단 기울기(leaning `> 10%`) 및 보도 기울기(`< 8%`), 인접 청크 경계 단차 **`< 1cm`**를 자동 테스트로 보증합니다.
- **NavMesh / 그래프 동기화:** `world.json`의 지형 배열과 `nav.bin`의 지형·노드 높이가 `<= 6mm` 오차 이내로 일치하는지 해시/샘플 전수 대조합니다.

### 단계 6: OpenGame 결정론적 린트 게이트 (Gate 5-B & `--ship`)
`world/world-spec.json`에 `"worldSource": "realworld-osm"` 또는 `landmarks[]`가 설정되면 `scripts/opengame_lint.py` Gate 5-B가 아래 불변식을 자동 검사합니다(신규 `init` 시 거짓 `true` 기본값 금지 — 검증 전에는 `false`로 두고 draft `WARNING`, `--ship`에서 `ERROR` 처리):
- `osm.originLat` (`[-90, 90]`) 및 `osm.originLng` (`[-180, 180]`) 유효성
- `osm.terrainGridStepMeters` 양수 및 권장 범위(`0.5m ~ 16m`, 권장 `4m`)
- `osm.heightfieldDiagonalAligned === true`
- `osm.maxRoadSlopePct <= 15` (권장 `<= 12%`)
- `osm.buildingRoadClearanceChecked === true` (키 누락 또는 `false` 시 `OSM_ROAD_CLEARANCE_UNVERIFIED` — draft `WARNING`, `--ship` `ERROR`)
- `osm.verticalDatum` 선언 (권장 `"primary-entrance-pedestrian-surface"`) 및 `landmarks[]` 각 출입구 `|visualDoorY - physicsFloorY| <= 0.03m`, `|collisionMeshY - terrainGridY| <= 0.05m` (`WORLD_VERTICAL_DATUM_MISMATCH`)
- `landmarks[]` 출입구 외부 도로 ≥8m 도보 왕복 및 자동구조 0회 검증 (`COLLISION_SEAM_UNVERIFIED`)
- 실존 장소 프롭 출처 등급(`sourceGrade`: `verified` + `sourceEvidence` 또는 `inferred`, `invented` 금지 → `WORLD_PROP_UNSOURCED`)
- 도시 파사드 계획 우회·무그림자 고정 프롭·랜드마크 60m 과밀 감사 (`CITY_FACADE_OR_SHADOW_DEFECT` — `qa/city-visual-report.json` 또는 `world-spec.json` `cityVisualAudit`)
- 전체 번들 데이터(`dataCompleteness == "full-bundle"`, 로컬 상가·충돌 메시 누락 금지) 기반 Soak 리포트 (`SOAK_MIRROR_INCOMPLETE` / `SOAK_REPORT_MISSING`) — 상세 규격은 [`references/15-patch-polish-and-world-integrity.md`](./15-patch-polish-and-world-integrity.md) 참조.

---

## 3. 검증된 학술 논문 · 오픈소스 툴체인 · DEM/3D 타일 레퍼런스

### 3.1 절차적 · 실제 지도 기반 3D 도시 생성 대표 논문 (고전 → 2023~2026)
| 프로젝트 / 논문 | 제목 | 저자 (연도 / 학회) | 검증 ID / DOI / 저장소 | 핵심 기여 |
|---|---|---|---|---|
| **Parish & Müller (2001)** | *Procedural Modeling of Cities* | Yoav I. H. Parish, Pascal Müller (SIGGRAPH 2001) | DOI `10.1145/383259.383292` | 확장 L-System + 지형/인구밀도 이미지 맵 기반 도로망·필지·건물 절차 생성의 시초 |
| **CGA Shape Grammar / CityEngine** | *Procedural Modeling of Buildings* | Pascal Müller, Peter Wonka, Simon Haegler, Andreas Ulmer, Luc Van Gool (SIGGRAPH 2006) | DOI `10.1145/1141911.1141931` | Split/Repeat/Component 문법(CGA)으로 건물 외피(Mass Model)→파사드→디테일 계층 자동 생성 |
| **InfiniCity** | *InfiniCity: Infinite-Scale City Synthesis* | Chieh Hubert Lin, Hsin-Ying Lee, Willi Menapace et al. (ICCV 2023) | `arXiv:2301.09637` · `hubert0527.github.io/infinicity/` | 2D 무한 BEV 맵 생성 → Octree 3D 복셀화 → 신경 렌더링으로 무한 확장 도시 합성 |
| **MatrixCity** | *MatrixCity: A Large-scale City Dataset for City-scale Neural Rendering and Beyond* | Yixuan Li, Lihan Jiang, Linning Xu et al. (ICCV 2023) | `arXiv:2309.16553` · `city-super.github.io/matrixcity/` | UE5 기반 28km² 대규모 도시 NeRF/3DGS 벤치마크 및 항공+지상 멀티모달 데이터셋 |
| **CityDreamer / CityDreamer4D** | *CityDreamer: Compositional Generative Model of Unbounded 3D Cities* (CVPR 2024) / *...4D Cities* (TPAMI 2025) | Haozhe Xie, Zhaoxi Chen, Fangzhou Hong et al. (2023~2025) | `arXiv:2309.00610` / `arXiv:2501.08983` · `github.com/hzxie/CityDreamer4D` | 배경(도로/지형/수면)과 개별 건물 인스턴스·동적 차량을 분리한 조합형 무한 도시 생성 |
| **CityGen** | *CityGen: Infinite and Controllable City Layout Generation* | Jie Deng, Wenhao Chai, Jianshu Guo et al. (2023 / CVPR 2025 USM3D Workshop) | `arXiv:2312.01508` · `github.com/wenhaochai/CityGen` | 무한 확장 가능한 제어형 3D 도시 레이아웃·아웃페인팅 확산 파이프라인 |
| **Street Gaussians** | *Street Gaussians: Modeling Dynamic Urban Scenes with Gaussian Splatting* | Yunzhi Yan, Haotong Lin, Chenxu Zhou et al. (2024 / ECCV 2024) | `arXiv:2401.01339` · `github.com/zju3dv/street_gaussians` | 정적 도로·건물 배경과 3D 트래킹 기반 동적 차량을 분리한 실시간 도시 거리 3DGS |
| **CityCraft** | *CityCraft: A Real Crafter for 3D City Generation* | Jie Deng, Wenhao Chai, Junsheng Huang et al. (2024) | `arXiv:2406.04983` | DiT 레이아웃 + LLM 토지이용계획 + 3D 에셋 검색·조립 기반 실사 도시 생성 |
| **UrbanWorld / UrbanWorld 2.0** | *UrbanWorld: An Urban World Model for 3D City Generation* (2024) / *UrbanWorld2.0* (ACM MM 2026) | Yu Shang et al. (2024) / Shengyuan Wang, Zhiheng Zheng, Yu Shang et al. (2025) | `arXiv:2407.11965` (`Urban-World/UrbanWorld`) / `arXiv:2511.18005` (`github.com/tsinghua-fib-lab/UrbanWorld2.0`) | **실제 OSM 데이터** + MLLM + 3D 자산/확산 기반 실존 도시 정합형 3D 월드 자동 생성 |
| **RealCity3D** | *RealCity3D: A Large-Scale Georeferenced 3D Shape Dataset* | Wenyu Han, Congcong Wen, Chen Feng et al. (NYU AI4CE / Tsinghua) | `github.com/ai4ce/RealCity3D` | 실제 지리좌표 정합 3D 건물 형상·도시 레이아웃 생성 벤치마크 |
| **Sat2RealCity / Yo'City** | *Sat2RealCity* (2025) / *Yo'City* (CVPR 2026) | Xinliang Wang et al. / Keyang Lu et al. (2025~2026) | `arXiv:2511.11470` / `arXiv:2511.18734` | 위성영상/자기비평(Self-Critic) 확장 기반 실존형 무한 3D 도시 생성 최신 연구 |

### 3.2 오픈소스 툴체인 · 지형(DEM/DSM) · 3D 타일 데이터 소스
| 도구 / 데이터셋 | 공식 URL / 저장소 | 라이선스 | 실전 용도 및 주의사항 |
|---|---|---|---|
| **Overpass API** | `github.com/drolbr/Overpass-API` | AGPL-3.0 (OSM 데이터: ODbL) | 소규모 영역(`≤ 수 km²`) 실시간 OSM 쿼리; 대량/반복 빌드 시 Rate Limit 주의 |
| **Osmium Tool (`osmium`)** | `github.com/osmcode/osmium-tool` | GPL-3.0 | Geofabrik `.osm.pbf` 덤프 오프라인 고속 크롭·필터링·태그 정제 표준 |
| **Protomaps (`PMTiles`)** | `github.com/protomaps/PMTiles` | BSD-3-Clause (데이터: ODbL) | 서버리스 단일 아카이브(HTTP Range 요청) 벡터/지형 타일 셀프호스팅·캐싱 |
| **OSM2World** | `github.com/tordanik/OSM2World` | LGPL-3.0 / MIT | OSM → glTF/OBJ 변환 및 Simple 3D Buildings(S3DB) 레퍼런스 구현체 |
| **Blosm (blender-osm)** | `github.com/vvoovv/blosm` | GPL-3.0 | Blender 내 OSM 건물/도로 + SRTM/DEM 지형 임포트 *(구글 3D 타일 영구 저장은 ToS 위반 주의)* |
| **Mapbox Terrain-RGB** | Mapbox Raster DEM Spec (`rio-rgbify`) | 상업 API / 포맷 개방 | RGB 24-bit PNG 고도 인코딩 (`0.1m` 정밀도, 오프셋 `-10000m`) |
| **Copernicus GLO-30 DEM** | ESA / AWS Open Data (30m COG) | Copernicus Open Data (무료·상업·캐싱 가능) | 글로벌 30m 고도 표준 (SRTM 대비 수직 정밀도·최신성 우수, 저작권 고지 필수) |
| **NASA SRTM** | USGS / NASA (30m / 90m) | Public Domain | 위도 ±60° 글로벌 30m DEM (도심 레이더 음영·건물 DSM 혼입 오차 주의) |
| **국토정보플랫폼(NGII) DEM** | 국토지리정보원 (`map.ngii.go.kr`, 브이월드) | 공공누리(출처표시) / 국내 보안규정 확인 | 한국 특화 **5m / 10m / 90m 수치표고모델** (`EPSG:5179` / `EPSG:5186` → `gdalwarp` 변환 필수) |
| **Cesium 3D Tiles** | `github.com/CesiumGS/3d-tiles` | Apache-2.0 / OGC 표준 | 계층형 HLOD 3D 도시 스트리밍 표준 (`glTF 2.0` + `RTC_CENTER` + Geometric Error) |
| **Google Photorealistic 3D Tiles** | Google Map Tiles API | **독점 상업 ToS (주의)** | **오프라인 캐싱·메시 추출(ripping)·정적 게임 번들 베이킹 전면 금지.** 활성 세션 스트리밍 + Google 로고/저작권 표시 + 세션 단위 과금 |

---

## 관련 문서
- OSM 추출 및 `world/osm-config.json` 어댑터 명세: [`adapters/realworld-osm.md`](../adapters/realworld-osm.md)
- 좌표계·지형·물리 계산 단계: [`references/04-coordinates-geometry-and-physics.md`](./04-coordinates-geometry-and-physics.md)
- 프로덕션 최적화 단계(128m 청크 스트리밍): [`references/11-production-optimization-stage.md`](./11-production-optimization-stage.md)
