# Reference 04 — Coordinates, Geometry, Terrain & Physics Pipeline

> 근거: glTF 2.0 / 11대 타깃 좌표계 규격, `koreauni-gta` 지형/충돌 자동 게이트(`world.test.ts`, `slopes.test.ts`, `ground_perf.test.ts`), WASM 물리 엔진 벤치마크.

---

## 1. 11대 타깃 좌표계 비교 및 3대 변환 함정

| 포맷 / 타깃 | 손잡이 | Up 축 | Forward 축 | 앞면 와인딩 | 기본 단위 |
|---|---|---|---|---|---|
| **glTF 2.0 (OpenGame Canonical IR)** | **RH** | `+Y` | `+Z` | **CCW** | `1 unit = 1 m` |
| **Three.js (`threejs-webgpu`/`webgl`)** | **RH** | `+Y` | `-Z` | **CCW** | `1 unit = 1 m` |
| **Phaser 4 / Ren'Py (`phaser4`/`renpy`)** | **2D Screen** | `-Y` (화면 상단) | `+X` | N/A | `64px/m` (Phaser) / `1920×1080` (Ren'Py) |
| **Defold / Cocos Creator (`defold`/`cocos-creator`)** | **RH** | `+Y` | `-Z` | **CCW** | `1 unit = 1 m` |
| **Godot 4 (`godot4`)** | **RH** | `+Y` | `-Z` | **CCW** | `1 unit = 1 m` |
| **Roblox (`roblox`)** | **RH** | `+Y` | `-Z` | **CCW** | **`1 stud = 0.28 m`** (`1 m ≈ 3.5714 studs`) |
| **Blender (DCC 소스)** | **RH** | `+Z` | `-Y` | **CCW** | `1 unit = 1 m` |
| **Unity 6 (`unity6`)** | **LH** | `+Y` | `+Z` | **CW** | `1 unit = 1 m` |
| **Unreal 5 / UEFN (`unreal5`/`uefn`)** | **LH** | **`+Z`** | **`+X`** | **CW** | **`1 unit = 1 cm` (`0.01 m`)** |

### 치명적 3대 변환 함정 (빌드 타임 차단 대상)
1. **홀수 개 음수 스케일 (`scale: [-1, 1, 1]`, $\det(M) < 0$):** 국소 손잡이가 뒤집혀 삼각형 와인딩(CCW↔CW)·법선·탄젠트·스킨 본 행렬이 붕괴한다 → 익스포트 전 `Apply Scale` (모든 축 스케일 `> 0`) 강제.
2. **glTF `+Z` vs Three.js/Godot/Roblox `-Z`:** 루트 컨테이너에만 임시 180° 회전을 걸고 콜라이더·루트 모션을 따로 두면 캐릭터가 뒤로 걷거나 히트박스가 반전된다 → **인제스트 단계에서 지오메트리·본·콜라이더를 한 번에 정규화**, 바닥 중앙 피벗 `(0, minY=0, 0)`.
3. **단위 혼선 (m vs cm vs stud):** 100배(UE) 또는 3.5714배(Roblox) 스케일 오차는 중력(`-9.81 m/s²`), 슬립 임계치, 충돌 마진을 즉시 망가뜨린다.

---

## 2. 공간·네비게이션·물리 오픈소스 스택 선택

| 도구 | 번들/특성 | 권장 용도 | 실전 주의점 |
|---|---|---|---|
| **자체 AABB/캡슐 + `three-mesh-bvh`** | 극경량 (~수십 KB) | 단순 아케이드, 레이캐스트, 지형 접지 (최근 웹게임 90개 중 85개가 풀 물리엔진 미사용) | 다수 강체 스태킹/차량 서스펜션에는 부적합 |
| **Rapier3D WASM** (`@dimforge/rapier3d-compat`) | ~760KB gzip (~1.2~1.6MB 비압축) | 다수 강체·차량·파괴 잔해·결정론 웹 표준 (`cannon-es` 대비 수십 배 고속) | **숨은 JS 래퍼 비용 주의:** `Blitzwreck`에서 스텝 1.76ms 중 1.63ms가 5,561바디 순회 비용. `koreauni-gta`는 Rapier 0.21 소프트바디 훅 no-op 처리, `Catcopter`는 정적 콜라이더 8m 청크 병합 + Web Worker 분리 |
| **JoltPhysics.js** (`jrouwe/JoltPhysics.js`) | ~1.0~1.5MB WASM | 대규모 스태킹·고속 충돌·액티브 래그돌 (**Godot 4.4+ 내장**) | 웹 R3F 래퍼 초기 단계, 수동 메모리 해제 필요 |
| **`recast-navigation-js`** | ~500KB~1MB WASM | 3D 타일형 NavMesh 베이크(`.bin`), 코리더 경로탐색, Crowd 스티어링 | 런타임 베이크 금지 → 빌드 타임 사전 베이크 후 타임슬라이스 쿼리 |

---

## 3. 계산 단계 분리 매트릭스 (빌드 타임 vs 로드 타임 vs 런타임)

| 항목 | 빌드 타임 (오프라인 베이크) | 로드 타임 (Worker) | 런타임 (60Hz 고정 루프) |
|---|---|---|---|
| **지형 접지 & 겹침 검증** | **주 계산:** 스폰/프롭을 지형 높이·법선에 스냅, AABB/OBB 겹침·경계 이탈 차단 | - | 동적 스폰만 `three-mesh-bvh` 단발 레이캐스트 |
| **충돌체 (VHACD/Trimesh)** | **주 계산:** 정적 콜라이더 단순화 및 동적 오브젝트 VHACD 볼록 분해 직렬화 | 직렬화 버퍼 즉시 등록 | 파괴/CSG 시에만 국소 갱신 |
| **NavMesh & BVH** | **주 계산:** 타일형 NavMesh(`.bin`), 대형 맵 `MeshBVH.serialize()` 사전 생성 | 바이너리 역직렬화 | 타임슬라이스 경로/LOS 쿼리 |
| **KTX2 · LOD · PSO** | **주 계산:** KTX2 인코딩, Meshopt LOD, 라이트맵 베이크 | GPU 포맷 트랜스코딩, **PSO 비동기 워밍업** | LOD 히스테리시스 스위칭 |

---

## 4. `koreauni-gta` 검증된 지형·기하학 불변식

1. **높이장 대각선 100% 일치:** 4m `TerrainGrid`(row-major)의 `(x0,z1)-(x1,z0)` 분할을 Rapier `heightfield`(column-major + `FIX_INTERNAL_EDGES`)와 수학적으로 일치시키고, 지하/광장 개구부(`TerrainHole`)가 걸친 128m 블록만 자동 `trimesh` 전환.
2. **격자선 레이캐스트 누락 방지 (`castSure`):** 높이장 격자선 틈을 통과하는 레이 실패 시 `(+1.1cm, +0.7cm)` 오프셋으로 재시도.
3. **다층 바닥 공간 인덱스 (`BoxGrid`):** `world.ground(x, z, fromY)`가 실내/지하/지붕 중 `fromY + 0.5m` 이하 최고 표면을 반환하며, 선형 스캔과 48,000회 비트 단위 일치를 회귀 테스트.
4. **보도 오프셋 & 클리어런스 게이트:** 시각 보도가 지형 높이보다 13cm 높아 포탈이 파묻혔던 교훈 → 물리 충돌면 하향 레이캐스트 적용. 도로 요철 `< 1cm`, 경사로 `<= 12%`, 건물-차도 침범 `0건`, 보행 통로 폭·천막 머리 위 높이 자동 감사.
