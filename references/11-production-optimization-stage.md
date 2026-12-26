# Reference 11 — Stage 5: Production Optimization & Runtime QA

> **목적:** 프로토타입이 “기능은 동작하지만 프레임이 끊기고, 힙이 터지고, 간판이 공중에 떠 있으며, 배포 환경에서 1초 이상 멈추는 상태”에 머무는 **바이브코딩 2개월 차 벽**을 돌파하기 위해, `koreauni-gta` 프로덕션 오픈월드(P2 스터터·P3 주행 끊김/3.4GB 힙·P4 Windows 1,027ms 롱태스크/공중 간판 해결)에서 실측 검증된 최적화 코어를 **지도·IP 무관 범용 Stage 5 규격**으로 이식합니다.

---

## 1. 왜 최적화를 독립 단계(`Stage 5`)로 승격하는가?

| 실전 장애 증상 (`koreauni-gta` 실측) | 근본 원인 | Stage 5 최적화 코어 적용 후 결과 |
|---|---|---|
| 진입 직후 8초간 100ms+ 롱태스크 18~19회 (최장 **1,590ms**) | 첫 드로우 시 셰이더 소스 작성·파이프라인 컴파일 무제한 집중 | **3.5ms/프레임 분할 + `NEW_AT_ONCE = 2`** → 롱태스크 1~2회, 최장 ~300ms |
| 벽·도로 없이 **간판·창문만 공중에 떠 있는 프레임 73~250회** | 가벼운 간판 셰이더가 무거운 벽/도로 셰이더보다 먼저 컴파일 완료 | **`Arrival` 원자적 스왑** → 공중 부양 프레임 **0건** |
| 3.2km 주행 중 JS 힙 **3.3~3.4GB 팽창**, 50ms+ 스파이크 15회 | GPU 업로드 후 CPU `BufferAttribute` 잔류 + 청크 17MB 일괄 업로드 | **4MB/프레임 업로드 + `spare()` CPU 버퍼 해제** → JS 힙 **1.5GB** (절반 절감), 50ms+ 스파이크 **0~2회** |
| 군중 400명 이상 `SkinnedMesh` 시 CPU **16.6ms 초과** | 캐릭터마다 개별 스키닝·드로우콜 실행 | **포즈 텍스처 1드로우콜 인스턴싱 ↔ 28m/31m 히스테리시스 리깅 승격** → 420명 60fps 유지 |
| 차량 12종 진입 시 셰이더 작성 348회 스파이크 | 차량 부품마다 개별 머티리얼 생성(160개) | **차량 재질 통합(160→13개)** → 셰이더 작성 **348회 → 49회** |

---

## 2. WebGPU / WebGL 5대 프로덕션 최적화 코어 규격

`threejs-webgpu` / `threejs-webgl` 타깃에서 `bin/opengame init --with-starter` 실행 시 아래 코어의 실행 가능한 TypeScript 모듈과 QA 하네스가 `starter/`에 자동 이식됩니다.

### 코어 1: 128m 청크 스트리밍 + 속도 선행 예측 + `Arrival` 원자적 스왑 + 지형 LOD 모핑
- **모듈:** `starter/src/runtime/chunkStreamer.ts`
- **규격:**
  - **청크 생애주기 5상태 머신:** `UNLOADED → FETCHING (Worker) → DECODING/UPLOADING (Time-sliced) → READY → ACTIVE (Atomic Swap)` 및 역방향 `EVICTING (Grace TTL) → DISPOSED`.
  - **청크 크기 & 속도 선행 예측:** `128m` 청크(프로파일 `recommendedChunkMeters` 이하) 기준으로, 현재 위치가 아니라 `pos + velocity * 1.6~2.0s` (최대 선행 거리 `36m`, 대형 랜드마크 GLB는 `6.0s` / 최대 `160m`)를 중심으로 스트리밍 윈도우를 앞당겨 요청합니다.
  - **원자적 스왑 (`Arrival` 상태 머신: `sending → rehearsing → walls → whole`):**
    1. `core`(지면·벽·지붕) 버퍼를 `fine`(간판·창문·식생)보다 먼저 GPU에 업로드합니다.
    2. 텍스처 시트와 물리 콜라이더 등록 작업을 프레임 단위로 분할 처리합니다(메인 스레드 GPU 업로드 시간 예산 `≤ 2.0ms/프레임`).
    3. `core`와 `fine` 모두 셰이더 리허설(`WARM_FRAMES = 6`)·충돌체·PSO 준비가 100% 완료될 때까지 기존 HLOD/부모 청크를 유지하고, 완료된 **단일 프레임 경계**에서 한꺼번에 스왑합니다(부분 언로드·깜빡임·구멍 제로).
    4. `fine` 셰이더가 `PATIENT = 900` 프레임 이상 지연되어도 `core`가 준비됐을 때만 `walls` 상태로 먼저 표시하며, **지면·벽 없이 간판·창문만 단독 표시되는 상태를 원천 차단(0건)**합니다.
  - **지형 연속 LOD (CDLOD / Geometry Clipmaps):** 광역 오픈월드 지형은 CDLOD 쿼드트리 또는 Geometry Clipmaps 중첩 정규 격자를 적용하고, 구간 말단 `30%`에 버텍스 모핑 계수(`morphFactor ∈ [0, 1]`)를 적용해 T-junction·크랙·팝핑을 동시 제거합니다.

### 코어 2: 3.5ms/프레임 셰이더 컴파일 분할 & PSO 스터터 방지
- **모듈:** `starter/src/runtime/shaderBudget.ts`
- **규격:**
  - **Uber-shader 파이프라인 예산:** WebGPU/WebGL에서 셰이더 퍼뮤테이션 폭발을 막기 위해 핵심 머티리얼 클래스를 **`≤ 16~32개` 핵심 파이프라인**으로 통합(Uber-shader + Uniform/Storage Buffer 분기)합니다.
  - **부팅 프리워밍 + 비동기 타임슬라이싱:**
    - 필수 파이프라인은 로딩 화면에서 `device.createRenderPipelineAsync` / `createComputePipelineAsync`를 배치(동시 `4~8`개, 런타임 상한 `AT_ONCE = 12`)로 선제 완료합니다.
    - 플레이 중 프레임당 첫 드로우 예산 **`FIRST_DRAWS_MS = 3.5ms`**(백그라운드 `16ms`, 로딩 커튼 뒤 `50ms`), 프레임당 신규 파이프라인 상한 **`NEW_AT_ONCE = 2`** + `core`(지면/벽) 우선순위 선점(`ahead` 큐 vs `line` 큐).
    - **동기 컴파일 전면 금지:** 렌더 루프 내 동기 `createRenderPipeline()` 호출을 린트/테스트로 원천 차단하고, 신규 에셋 진입 시 비동기 컴파일 완료 전에는 범용 폴백 머티리얼 또는 1~2프레임 렌더 보류(UE5 `r.PSOPrecache.ProxyCreationWhenPSOReady=1` 패턴)를 적용합니다.
  - **파이프라인 캐시 수명 연장:** 언로드된 청크의 셰이더 소스와 컴파일된 파이프라인을 **재질(Material)이 살아 있는 동안 유지**해, 유저가 되돌아갈 때 재컴파일 스터터가 재발하지 않게 합니다. (소스만 남기고 파이프라인을 버리면 한 프레임에 파이프라인 18개가 몰리는 역효과가 발생하므로 반드시 둘 다 함께 유지합니다.)
  - **네이티브 플랫폼 PSO 정석 매핑:** Vulkan `VK_EXT_graphics_pipeline_library`(4단계 분할 사전 컴파일 + Valve `Fossilize`), Apple Metal `MTLBinaryArchive`(WWDC 2020), DirectX 12 `ID3D12PipelineLibrary` / UE5 PSO Precaching.

### 코어 3: 4MB/프레임 GPU 업로드 상한 + `spare()` CPU 버퍼 해제 + WebGPU 메모리 규율
- **모듈:** `starter/src/runtime/chunkStreamer.ts`
- **규격:**
  - **업로드 바이트 & 시간 예산:** 플레이 중 **`SEND_BYTES = 4 MiB/프레임`** (`4 << 20`) 및 메인 스레드 GPU 업로드 **`≤ 2.0ms/프레임`** 제한, 화면이 커튼에 가려졌을 때 `SEND_HIDDEN = 24 MiB/프레임`.
  - **CPU 버퍼 즉시 해제 (`spare()`):** 정적 청크 지오메트리가 GPU에 업로드되고 `Arrival`이 확정(`settle()`)되는 즉시, CPU 측 `BufferAttribute`(`position`, `normal`, `uv`, `aTint` 등)의 `TypedArray`를 길이 `0` 빈 배열로 치환해 JS 힙을 즉시 회수합니다(3.3GB → 1.5GB 실측).
  - **에셋 빌드 압축 표준 (`glTF-Transform` + `meshoptimizer` + `KTX-Software`):**
    - 모든 런타임 GLB는 `dedup → weld → quantize → meshopt` 파이프라인을 통과합니다(`EXT_meshopt_compression` 적용 시 z-fighting 방지를 위해 정점 `POSITION` 비트와 삼각형 순서는 불변).
    - 텍스처는 2의 거듭제곱 + Mipmap 생성 후 **KTX2 (`UASTC` for Normal/ORM, `ETC1S` for Albedo/UI)**로 변환해 PNG/JPG 대비 **VRAM 최대 75%(4~6배) 절감**.
  - **오프스레드 텍스처 디코딩 & 명시적 VRAM 해제:** 워커에서 픽셀 바이트 전달 또는 `createImageBitmap` 업로드 직후 `ImageBitmap.close()` 호출. JS GC는 VRAM을 회수하지 못하므로 청크 언로드 시 `geometry.dispose()`, `material.dispose()`, 모든 텍스처 `.dispose()`, WebGPU `buffer.destroy()`/`texture.destroy()` 재귀 호출을 강제합니다.
  - **Toji WebGPU Best Practices 적용:** `GPUBindGroup` 재사용, `GPUBuffer` Dynamic Offset / Ring Buffer, 정적 패스 `GPURenderBundle`, 모든 GPU 리소스에 `label` 부여 및 `pushDebugGroup`/`popDebugGroup` 계측.

### 코어 4: 3단계 군중 LOD 피라미드 + 히스테리시스 + 차량 재질 통합
- **모듈:** `starter/src/runtime/crowdTier.ts`
- **규격:**
  - **3단계 군중 LOD 피라미드 (`SkinnedMesh` ↔ Bone Pose Texture / VAT ↔ Octahedral Impostor):**
    - **LOD 0 (근거리 `0~25/28m`):** 풀 스켈레탈 스키닝(품질 티어별 동시 상한 `low: 8`, `medium: 16`, `high/ultra: 24`, 프레임당 신규 진입 `A_FRAME = 2`) + 개별 물리/페이셜.
    - **LOD 1 (중거리 `25~90m`, 예: 420명+):** **Bone Pose Texture(Dual Quaternion / 3×4 Affine 행렬 텍스처 — `N_bones ≪ N_verts`로 정점 VAT 대비 VRAM 10배+ 절감)** 또는 **VAT 3.0**을 읽는 **`InstancedMesh` / Indirect 1 Draw Call**. 인스턴스별 `clipId`, `phaseOffset`, `tintColor`를 Storage Buffer로 전달해 동기화 군무(cloning artifact)를 차단합니다.
    - **LOD 2 (원거리 `90~250m+`):** **Octahedral Impostors** (단일 쿼드 2 triangles, `8×8` 또는 `12×12` 정팔면체 시점 Albedo+Normal+Depth 아틀라스 + 애니메이션 프레임 스트립)로 원거리 군중·식생 오버헤드를 최소화합니다.
    - 원거리 그림자 컷오프(`> 55m` 군중 그림자 패스 생략)로 불필요한 서브픽셀 캐스케이드 100만+ tris 절감.
  - **LOD 히스테리시스 데드밴드(Hysteresis Deadband) 필수 적용:**
    - 경계 진동(flickering) 방지를 위해 다운그레이드 임계값 $D_{\text{down}} = D \times 1.10$, 업그레이드 임계값 $D_{\text{up}} = D \times 0.90$ (**최소 ±10% 데드밴드**; 예: 근거리 승격 `crowdPromoteRadiusM = 28`, 강등 `crowdDemoteRadiusM = 31`)를 적용하고, 전환 구간에서 `0.25~0.5초` **디더링 크로스페이드(Screen-Door Dithering)**를 수행합니다.
  - **2단 프롭 LOD 히스테리시스:** 스캔/디테일 프롭은 근거리 `14~20m`, 원거리 `85~135m` 히스테리시스 구간으로 전환해 경계 팝핑 방지.
  - **차량·공통 에셋 재질 통합:** 셰이더가 동일한 부품은 단일 공유 머티리얼로 통합하고(예: `160 → 13개`), 차종별 색상·바퀴 크기·조향축·손상 상태는 인스턴스 속성/`userData` 또는 기존 WebGPU varying 미사용 채널에 패킹합니다.

### 코어 5: 200프레임 제로-할당 게이트 + Rapier/Audio 우회 + Playwright/Inspector 자동 QA
- **모듈:** `starter/qa/playwright-smoke.mjs`
- **규격:**
  - **200프레임 제로-할당 회귀 게이트:** `requestAnimationFrame` 핫 루프에서 `new Vector3/Matrix4/Quaternion`, `Array.map/filter`, 임시 객체 리터럴/Promise, `createBindGroup` 반복 호출 **0건** 유지 → 모듈 스코프 스크래치 풀(Scratch Pool) + `GPUBuffer` Dynamic Offset / Ring Buffer 재사용.
  - **Rapier 0.21 소프트바디 훅 우회:** 소프트바디를 쓰지 않는 프로젝트에서 매 물리 스텝 전체 콜라이더를 순회하는 `mapNewSoftBodies` 훅을 no-op 처리.
  - **WebAudio 지연 해제:** `new AudioContext({ latencyHint: 'interactive' })`를 첫 사용자 제스처(`pointerdown`/`keydown`)에서 `resume()`하고, 사운드 피치 RNG를 게임 시뮬레이션 RNG와 분리.
  - **Playwright WebGPU/WebGL CI 자동 QA 합격 기준:**
    - `?test=1&seed=<seed>` 결정론 URL 진입 → `window.__GAME_DIAGNOSTICS__` 폴링 + WebGPU Timestamp Query / `WebGPU Inspector` / `Spector.js` 감사.
    - **합격 게이트:**
      1. 부팅/콘솔/페이지 에러 **`0건`** & 정상 주행 낙하 구조 **`rescued == 0`**.
      2. **5분간 청크 왕복 스트리밍 스트레스 테스트** 후 `renderer.info.memory.(geometries|textures)` 및 JS Heap이 **초기 정상 상태 대비 `+5%` 이내 수렴** (단조 증가 누수 시 FAIL).
      3. **P99 프레임 타임 `≤ 16.7ms`** (60 FPS 타깃; 저사양 타깃 `≤ 33.3ms`), **`50ms` 초과 단일 스파이크(Shader/GC Hitch) `0회`** (초기 진입 시 `100ms+` 롱태스크 예산 별도 통제).
      4. 모든 GPU 리소스에 `label` + `pushDebugGroup`/`popDebugGroup` 계측 완비 및 WebGPU 타깃의 WebGL2 폴백 별도 회귀 점검.

---

## 3. 네이티브 엔진 & Roblox 대응 최적화 체크표

WebGPU 최적화 원칙은 다른 타깃 엔진에도 동일한 아키텍처로 대응됩니다:

| 최적화 축 | Three.js WebGPU / WebGL | Godot 4 (`godot4`) | Unity 6 (`unity6`) | Unreal 5 (`unreal5`) | Roblox (`roblox`) |
|---|---|---|---|---|---|
| **월드 청크 스트리밍** | `128m` 청크 + `1.6s/36m` 선행 예측 + `Arrival` 원자적 스왑 | `ResourceLoader.load_threaded_request` + 구역 `VisibilityRange` | Addressables 비동기 로드 + Scene Streaming | World Partition + HLOD + Data Layers | **`Workspace.StreamingEnabled = true`** (`Opportunistic` / `Atomic` 모델) |
| **셰이더 스터터 (PSO)** | `3.5ms/f`, `NEW_AT_ONCE = 2`, 큐 `12`, 재질 수명 캐시 | 셰이더 프리컴파일 캐시 + `uber-shader` | `ShaderVariantCollection` + `GraphicsStateCollection` 워밍업 | PSO Precaching + Bundled PSO Cache | 엔진 관리(커스텀 셰이더 불가 → 재질/SurfaceAppearance 재사용) |
| **메모리 / 업로드 상한** | `4MB/f` 업로드 + `spare()` CPU 버퍼 해제 + KTX2 + iOS `≤300MB` VRAM | VRAM 압축(BPTC/ASTC) + Mesh LOD + `queue_free()` 누수 감사 | Addressables `Release()` + Crunch/ASTC + `Incremental GC` | Texture Streaming Pool + Nanite Virtualized Geometry | **2GB 모바일 클라이언트 RAM 목표 `≤600MB` / 하드 `≤800MB`** (Error 292 방지) |
| **대규모 군중 / 배칭** | 포즈 `DataTexture` `InstancedMesh` ↔ `28m/31m` 리깅 승격 | `MultiMeshInstance3D` ↔ 근거리 `Skeleton3D` | `GPU Resident Drawer` / `DrawMeshInstancedIndirect` | Mass Entity + AnimToTexture VAT | MeshPart `≤20k tris`, `≤4본`, 원거리 모델 풀링 + **`Actor` Parallel Luau** |
| **핫 루프 CPU & QA** | 60Hz 고정 틱 + 200f 제로-할당 + Playwright CDP (`__GAME_DIAGNOSTICS__`) | `_physics_process`(Jolt) + `--headless` GdUnit4 | `FixedUpdate` + Burst/Jobs + Unity Test Framework | Substepping + Unreal Insights + Gauntlet | `--!native` + `BindToSimulation` (Server Authority) + Lune + Studio MCP(34툴) |

---

## 4. `opengame.json` `optimizationStage` 스키마 & Gate 5 린트 규칙

`bin/opengame init`은 모든 프로젝트의 `opengame.json`에 `optimizationStage` 블록을 자동 생성하며, `scripts/opengame_lint.py` Gate 5는 `threejs-webgpu`/`threejs-webgl` 오픈월드 프로젝트(`chunkSizeMeters` 설정 또는 `expectedNpcCount > 30`)에서 아래 예산 위반 시 **`OPTIMIZATION_STAGE_VIOLATION`**으로 차단합니다:

```json
{
  "optimizationStage": {
    "enabled": true,
    "chunkSizeMeters": 128,
    "preloadAheadSeconds": 1.6,
    "preloadAheadMaxMeters": 36,
    "maxShaderMsPerFrame": 3.5,
    "maxNewPipelinesPerFrame": 2,
    "maxConcurrentPipelineQueue": 12,
    "maxUploadMbPerFrame": 4.0,
    "releaseCpuBuffersAfterUpload": true,
    "atomicChunkSwap": true,
    "crowdInstancing": true,
    "expectedNpcCount": 120,
    "crowdPromoteRadiusM": 28,
    "crowdDemoteRadiusM": 31,
    "propLodNearHysteresisM": [14, 20],
    "propLodFarHysteresisM": [85, 135],
    "zeroAllocRegressionGate": true,
    "headlessQaHarness": "starter/qa/playwright-smoke.mjs"
  }
}
```

### Gate 5 차단 조건 (`OPTIMIZATION_STAGE_VIOLATION`)
- `maxShaderMsPerFrame > 5.0`
- `maxUploadMbPerFrame > 8.0`
- `atomicChunkSwap === false`
- `expectedNpcCount > 30`인데 `crowdInstancing === false`
- `crowdPromoteRadiusM >= crowdDemoteRadiusM` (히스테리시스 역전/부재로 경계 깜빡임 유발)

---

## 5. 검증된 학술 논문 · GDC/WWDC 강연 · 오픈소스 최적화 레퍼런스

### 5.1 오픈월드 청크 스트리밍 · 원자적 스왑 · 지형 LOD
| 분류 | 제목 / 자료 | 발표자 / 저자 (연도 / 행사) | 출처 / 저장소 | 핵심 내용 |
|---|---|---|---|---|
| **GDC 강연** | *'Marvel's Spider-Man': A Technical Postmortem* | Elan Ruskin (Insomniac Games, GDC 2019) | GDC Vault | 초고속 스윙 이동 대응 디스크 레이아웃 중복 배치, 예측 스트리밍, 메모리 예산 관리 |
| **GDC 강연 / 아카이브** | *Streaming the World of Horizon Zero Dawn* / *GPU-Based Run-Time Procedural Placement in Horizon: Zero Dawn* | Jan-Jaap van der Heijden / Jaap van Muijden (Guerrilla Games, GDC 2017~) | Guerrilla Tech Docs / GDC Vault | Decima 엔진 비동기 스트리밍 스케줄링 + GPU 런타임 절차적 식생/프롭 배치로 스트리밍 대역폭 절감 |
| **GDC 강연** | *Rendering 'Assassin's Creed Shadows'* (GDC 2025) & *Micropolygon Rendering in 'Anvil'* (GDC 2026) | Nicolas Lopez / Lionel Berenguier, Jack Minnetian (Ubisoft) | GDC Vault | Ubisoft Anvil 엔진의 GPU-Driven 스트리밍 아키텍처 및 가상화 지오메트리(Micropolygon) 파이프라인 |
| **엔진 아키텍처** | *Unreal Engine 5 World Partition & HLOD* / *GTA V Graphics Study* | Epic Games Official Docs / Adrian Courrèges (2015) | Epic Dev Docs / `adriancourreges.com` | 자동 2D 공간 그리드(OFPA) + 계층형 HLOD 통합 메시 / RAGE 엔진 속도·시선 예측 스트리밍 & 다단계 임포스터 |
| **핵심 지형 논문** | *Geometry Clipmaps: Terrain Rendering Using Nested Regular Grids* | Frank Losasso, Hugues Hoppe (SIGGRAPH 2004; GPU Gems 2, 2005) | ACM SIGGRAPH 2004 (`hhoppe.com`) | 카메라 중심 중첩 정규 격자(Nested Grid) + 토로이달(Toroidal) 링버퍼 갱신으로 거대 지형 상수 메모리 렌더 |
| **핵심 지형 논문** | *Continuous Distance-Dependent Level of Detail for Rendering Heightmaps (CDLOD)* | Filip Strugar (2009 / JGT 2010) | `github.com/fstrugar/CDLOD` | 쿼드트리 기반 연속 거리 LOD + 버텍스 셰이더 모핑으로 T-junction/스커트 없는 무팝핑 지형 전환 |

### 5.2 PSO 셰이더 컴파일 스터터 방지 공식 가이드
| API / 플랫폼 | 공식 강연 · 문서 · 오픈소스 | 핵심 메커니즘 |
|---|---|---|
| **Vulkan** | Khronos Blog (2022-03-29) *"Reducing Draw Time Hitching with `VK_EXT_graphics_pipeline_library`"* · Valve **Fossilize** (`github.com/ValveSoftware/Fossilize`) | 모놀리식 PSO를 4개 상태(Vertex Input / Pre-Rasterization / Fragment Shader / Fragment Output)로 분할 사전 컴파일 후 런타임 초고속 링크 |
| **Apple Metal** | WWDC 2020 Session 10615 *"Build GPU binaries with Metal"* (`MTLBinaryArchive`) | `MTLBinaryArchive`로 사전 컴파일된 GPU 기계어 바이너리를 직렬화·번들링하여 부팅 시 온라인 MSL 컴파일 스파이크 제거 |
| **DirectX 12 / UE5** | Microsoft DX12 `ID3D12PipelineLibrary` Docs · UE5 *PSO Precaching* (`r.PSOPrecaching=1`, `r.PSOPrecache.ProxyCreationWhenPSOReady=1`) | 비동기 로드 시점 선제 PSO 예측·워커 스레드 컴파일 + 미완료 프록시 1~2프레임 지연/폴백 렌더 |
| **WebGPU** | W3C WebGPU Spec `device.createRenderPipelineAsync` / `createComputePipelineAsync` | WGSL→DXIL/SPIR-V/MSL 백엔드 번역을 브라우저 백그라운드 스레드로 오프로딩하여 메인 렌더 스레드 프리징 방지 |

### 5.3 대규모 군중 렌더링 (VAT / GPU Skinning Instancing / Octahedral Impostors)
| 기법 | 출처 / 발표자 / 저장소 | 핵심 원리 |
|---|---|---|
| **Vertex Animation Textures (VAT 3.0)** | SideFX Labs (`github.com/sideeffects/SideFXLabs` — Mai Ao, Luiz Kruel) · UE `AnimToTexture` | 정점 위치/법선(또는 본 변환 행렬)을 부동소수점 2D 텍스처로 베이킹 → GPU 인스턴싱 1 Draw Call로 수천~수만 개체 독립 재생 |
| **Bone Matrix / Pose Texture Instancing** | GPU Skinning Instancing (Dual Quaternion / 3×4 Affine Matrix Texture) | 정점 수보다 본 수가 훨씬 적으므로(`N_bones ≪ N_verts`), VRAM을 10배 이상 절약하면서 스키닝 GPU 인스턴싱 구현 |
| **Octahedral Impostors** | Ryan Brucks (Epic Games, ShaderBits 2018, *"Octahedral Impostors"*) | 반구/구면 시점을 정팔면체 투영으로 2D 아틀라스(Albedo+Normal+Depth)에 패킹; 원거리 군중·식생을 단일 쿼드(2 triangles)로 표현 |

### 5.4 WebGPU / WebGL 메모리 · 제로-할당 · 에셋 파이프라인 · 프로파일링 오픈소스
| 도구 / 가이드 | 저자 / 기관 | 공식 URL / 저장소 | 핵심 용도 |
|---|---|---|---|
| **WebGPU Best Practices** | Brandon Jones (Toji, Google Chrome) | `toji.dev/webgpu-best-practices/` | Bind Group 재사용, Dynamic Offset, Render Bundles, Buffer/Texture 업로드, Debug Label(`pushDebugGroup`) 표준 가이드 |
| **glTF-Transform** | Don McCurdy | `github.com/donmccurdy/glTF-Transform` | glTF/GLB CLI·SDK 최적화 파이프라인 (Quantization, Instancing, Weld, Dedup, Simplify, KTX2, Meshopt 자동화) |
| **meshoptimizer** | Arseny Kapoulkine (zeux) | `github.com/zeux/meshoptimizer` | `EXT_meshopt_compression` + `KHR_mesh_quantization` + 버텍스 캐시/오버드로우 최적화 (Draco 대비 초고속 디코딩) |
| **KTX-Software (KTX2 / Basis Universal)** | Khronos Group | `github.com/KhronosGroup/KTX-Software` | GPU 네이티브 블록 압축 트랜스코딩(BC7/ASTC/ETC2)으로 전송량 및 **VRAM 최대 75% 절감** (PNG/JPG 대비 4~6배 절감) |
| **WebGPU Inspector** | Brendan Duncan | `github.com/brendan-duncan/webgpu_inspector` | Chrome DevTools용 WebGPU 리소스 생성 스택트레이스·VRAM 누수·프레임 캡처·WGSL 실시간 검사 |
| **Spector.js** | Babylon.js Team | `github.com/BabylonJS/Spector.js` | WebGL / WebGL2 드로우콜·컨텍스트 상태·버퍼/텍스처 할당 캡처 및 리던던트 상태 전환 감사 |

---

## 관련 문서
- `koreauni-gta` WebGPU 어댑터 요약: [`adapters/koreauni-webgpu.md`](../adapters/koreauni-webgpu.md)
- 3대 OS & WebGPU 최적화 기초: [`references/02-three-os-and-webgpu-optimization.md`](./02-three-os-and-webgpu-optimization.md)
- 엣지케이스 및 3계층 자동 QA: [`references/07-edge-cases-and-automated-qa.md`](./07-edge-cases-and-automated-qa.md)
