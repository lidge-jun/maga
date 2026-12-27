# MAGA (Make Any Game Advanced) Master Blueprint — AI 기반 오픈소스 게임 제작 오케스트레이터 통합 설계 청사진

> **기준일** 2026년 12월 28일 (v1.4.0)
> **근거 데이터:** 5개 독립 리서치 트랙 교차 검증 결과 (2025~2026 Three.js/WebGPU 배포 웹게임 브라우저 실측, `koreauni-gta` 프로덕션 아키텍처 정적 감사, 엔진·3대 OS·3D 모델링·기하학·리깅·타격감 오픈소스/논문, 시나리오·맵·엣지케이스·자동 QA·AI 게임 생태계, 2026-12 공식 검증 Roblox 생태계)  
> **대상 독자:** 의사결정자(비개발자 포함)와 게임 엔진·AI 파이프라인 구현 엔지니어 모두가 **한 문서에서 전략 판단과 실측 규격을 동시에 확인**할 수 있도록 핵심 요약·비교표·아키텍처 도식을 병행했다.

---

## v1.4.0 적용 범위

이름 충돌을 피하고 게임 제작과 완성도 개선에 집중하기 위해 OpenGame을 [MAGA](https://github.com/lidge-jun/maga)로 변경했다. 기본 명령은 `maga`이며 기존 `opengame` 명령과 프로젝트 파일 `opengame.json`은 호환성을 위해 유지한다.

- **제작** — 요청이 구체적이면 한 판을 먼저 만든다. 선택이 필요한 경우에만 `maga choices`를 열고 `maga recipe game-feel`로 조작감 개선 단계를 확인한다.
- **자료** — 가이드 18편(00–17) 중 8편은 영어 정본과 한국어판을 함께 제공하고 나머지 10편은 한국어로 제공한다. [03 모델링 조사](../references/03-modeling-hybrid-pipeline.ko.md), [16 재미의 과학](../references/16-science-of-fun-and-player-psychology.ko.md), [17 완성도 개선](../references/17-prototype-to-studio-quality-up-playbook.ko.md)을 제작 단계별로 활용한다. 모든 AI 생성 3D 메시의 후처리와 Gate F·G 검사를 적용한다.
- **검증** — 웹에서는 `maga verify --project . --ship`이 브라우저에 입력을 보내 게임 진행을 확인하고, 캔버스 영역을 따로 검사한다. `qa/visual-report.json`의 해시로 검증 대상과 증거를 연결한다. 사람의 시각 검토와 재미 평가는 별도로 진행한다.
- **배포** — [MAGA Arcade](https://lidge-jun.github.io/maga/)에 `dont-nod-off`, `push-it-cat`, `cheese-dash` 세 게임을 배포한다. GitHub Pages 워크플로에서 세 게임의 빌드와 출시 검사가 모두 성공해야 배포할 수 있다.

## 0. Executive Summary (비개발자용 1분 요약)

1. **왜 지금 MAGA를 만드는가:** 2026년 현재 AI 게임 제작 오픈소스 생태계는 **"마크다운 프롬프트 스킬 모음"**(`awesome-gamedev-agent-skills` 18.1k★, `threejs-game-skills` 4k★)과 **"엔진 조작 MCP"**(`unity-mcp`, `mcp-for-blender`, Roblox 내장 MCP)로 양분되어 있다. 하지만 정작 **게임을 재미있고, 안 망가지며, 법적/성능 사고 없이 출시까지 끌고 가는 중간 설계 규격(IR)과 자동 검증 린터 계층**은 비어 있다.
2. **MAGA의 정체성:** 검증된 오픈소스 도구들을 단일 오케스트레이터로 묶고, 스킬·레퍼런스·결정론적 린터(`opengame_lint.py`)로 명백한 구조·예산·라이선스·UI 슬롭 결함을 자동 차단(Reject)하며, 실전 운영 프로젝트 `koreauni-gta`와 `openmodeling`의 검증된 수치·가드레일을 기본 탑재한다. *(린트/verify 통과는 결함 거절선이며, 미감·재미 최종 승인은 사람 플레이와 시각 확인으로 확정한다.)*
3. **한 번 설계하고 11개 타깃으로 분기:** 게임 디자인·시각 가독성·월드 좌표·에셋/미디어 매니페스트·바이럴 재미·패치 거버넌스·퀘스트 그래프(DAG)를 **엔진 중립 중간 표현(IR)** 으로 작성하면, 타깃별 프로파일(`threejs-webgpu`, `threejs-webgl`, `phaser4`, `defold`, `cocos-creator`, `renpy`, `roblox`, `uefn`, `godot4`, `unity6`, `unreal5`)에 맞춰 자동으로 예산·좌표·라이선스·안전장치·시각 가독성·출시 게이트(**Gate A~G + Gate 5 + `--ship` + 제로-의존성 `maga verify`**)를 검증한다. *(현재 리포지토리 구성: v1.4.0 · 선택형 7개 항목 · 11개 프로파일 · 18개 레퍼런스 `00..17` · 플래그십 예제 3종 · 10개 템플릿 · 9개 어댑터 · 8대 린트 게이트)*
4. **치명적 사고 사전 차단 4가지:**
   - **라이선스 지뢰 차단:** `Hunyuan3D` 계열(한국·EU·UK 지역 제외 조항)과 `Roblox Cube 3D`(RAIL-MS 연구 전용)를 상업 파이프라인에서 자동 차단한다.
   - **모바일·포털 이탈 차단:** Poki 기준 +1MB마다 2~3% 이탈, iOS Safari ~300MB GPU 무통보 종료, Roblox 2GB 모바일 600~800MB RAM 상한을 빌드 전 강제한다.
   - **스토리-맵 붕괴·소프트락 차단:** Quest DAG의 도달 불가·사이클·막다른 노드·핵심 NPC 사망 소프트락을 린터가 컴파일 타임에 잡는다.
   - **바이브코딩 '2개월 차 벽' 돌파:** 프로시저럴 폴백 우선 + 고정 타임스텝 + 제로-GC + 3계층 자동 QA로 프로토타입이 아닌 출시 가능한 구조를 강제한다.

---

## 1. MAGA 오케스트레이션 아키텍처

MAGA는 자체 렌더링 엔진을 새로 만드는 프로젝트가 아니다. **단일 설계 IR(Intermediate Representation)** 과 **결정론적 린터(`opengame_lint.py`)** 를 중심에 두고, 검증된 오픈소스 도구(Manifold, TRELLIS.2, gltf-transform, Three.js, Rapier, Ink, Rojo, Lune, Playwright 등)를 타깃 어댑터로 연결하는 **메타-오케스트레이터**다.

```mermaid
flowchart TD
    U["User Spec (Genre / 2D-3D / Target / Modeling)"] --> R["Stage 1: route_stack.py & init_game.py"]
    R --> P["Target Profile JSON (11 Targets)"]
    R --> IR["Engine-Agnostic Design IR"]

    subgraph IR["Engine-Agnostic Design IR (Project Files)"]
        IR1["bible/game-bible.md & design/ (fun-spec, design-direction, visual-spec)"]
        IR2["assets/asset-manifest.json & media/media-manifest.json"]
        IR3["world/world-spec.json (Coords, Bounds, Zones, optional OSM)"]
        IR4["narrative/quest-graph.json (Facts DB & Quest DAG or mechanics-only)"]
        IR5["opengame.json (Profile, Safety Guards & Optimization Stage)"]
    end

    IR2 --> AF["Stage 2: Hybrid Asset Factory"]
    AF --> AF1["Procedural Track (Manifold / bpy / Three.js)"]
    AF --> AF2["AI 3D Track (TRELLIS.2 MIT / Tripo / Meshy -> Postprocess)"]

    IR --> LINT["Stage 5 Gate: opengame_lint.py (Gates A-G + Gate 5 + Starter Check)"]
    P --> LINT
    LINT -->|"PASS"| AD["Target Runtime Adapters"]
    LINT -->|"FAIL (Block Ship)"| FIX["Fix Budget / License / Coords / Softlock / Guard"]
    FIX --> IR

    subgraph AD["11-Target Runtime & QA Adapters"]
        A1["Three.js WebGPU / WebGL (koreauni-gta Guardrails + Playwright CDP)"]
        A2["Roblox Modern (Rojo 7.8 + Pesde + Lune + Jecs + Blink + Studio MCP)"]
        A3["Native Engines (Godot 4 MIT / Unity 6 / Unreal 5 + Headless CI)"]
    end

    AD --> QA["3-Tier Automated QA (Static Lint -> Headless Fuzzing -> E2E Playtest)"]
```

### 기존 AI 게임 제작 생태계 대비 MAGA 포지셔닝 비교

| 생태계 축 | 대표 오픈소스 (2026-12 실측) | 강점 | 확인된 구조적 공백 | **MAGA의 차별화 해자** |
|---|---|---|---|---|
| **프롬프트 스킬 팩** | `awesome-gamedev-agent-skills` (18.1k★), `threejs-game-skills` (4k★), `gamedev-craft` (414★) | 방대한 도메인 가이드, 빠른 바이브코딩 착수 | 순수 Markdown 지침뿐 — 실행 검증기·소프트락 증명기·라이선스 차단기 없음 | **Executable Design Specs** + 결정론적 `opengame_lint.py` 8대 게이트 |
| **에셋 QA / 생성** | `GameFactory-3A` (1.9k★), `WorldGen` (2.2k★), `mcp-for-blender` (41.4k★) | 3D 메시·VFX 생성 및 기초 스모크 플레이테스트 | 시나리오·퀘스트 DAG, 맵 토폴로지 바인딩, 게임 브레이킹 엣지케이스 부재 | **하이브리드 폴백 파이프라인** + 한국/EU/UK 라이선스 방화벽 |
| **엔진 MCP 브리지** | `CoplayDev/unity-mcp` (17k★), `IvanMurzak/Godot-MCP`, Roblox 내장 Studio MCP (34툴) | 에디터 내부 직접 조작("손") | 무엇이 재미있고 안 망가지는지 보장하는 상위 설계 뇌("Brain") 부재 | 상위 설계 IR과 어댑터를 통해 모든 MCP를 지휘하는 **Control Plane** |
| **뉴럴 월드 모델** | `Matrix-Game` (3.1k★), `Hunyuan-GameCraft`, Genie 2·3 | 픽셀 단위 인터랙티브 데모 | 결정론 규칙·인벤토리·퀘스트·세이브/로드·재현 QA 원천 불가 | 출시 가능한 **결정론적 게임 엔진 코어** 기반 제작 |

---

## 2. 엔진 · WebGPU · Three.js 배포 웹게임 트렌드 (항목 1)

### 2.1 2025 → 2026 웹게임 트렌드 변화
- **2025년:** `@levelsio`의 `fly.pieter.com`(첫 글 110만 뷰, 17일 만 MRR $87K 주장)이 촉발한 **"AI 바이브코딩 3D 웹게임 + 링크 즉시 실행"** 열풍.
- **2026년:** 단순 데모를 넘어 **완성도 경쟁**(Vibe Jam 2026 945개 출품·플레이어 24.2만 명), **AI 에이전트 스킬 확산**(`threejs-game-skills` 4,005★), **상용 브랜드 WebGPU 실험작**(Shopify BFCM 스케이트 게임: R3F v10 알파 + WebGPU + Rapier + WebTransport, 총 20MB 미만, 컴퓨트 셰이더 가상 그림자 맵 데스크톱 0.1ms/모바일 1ms)으로 성숙했다.
- **수익화 현실 검증:** 바이럴 링크 기반 게임(`FULL SEND`, 플레이어 3.8만+ / Stripe 광고 매출 $8,560)은 **매출 98%가 초반 화제 기간**에 집중됐다. 장기 수익을 낸 사례는 Vibe Jam 2026 3위 `WenWare`(900만+ 라운드, 유료 플랜 전환), `Vibesail`(후원 모델, 단 Google 3D Maps 비용 7일 ~$200 병목으로 자체 지형 전환), 그리고 포털 재플레이 상위작(`PolyTrack`, `Narrow.One`, `Bloxd.io`, `Sword Masters`)이다.

### 2.2 WebGPU 실전 지원율과 `WebGPURenderer`의 현실
- Safari 26(macOS/iOS/iPadOS) 기본 탑재로 Poki 실시간 기준 WebGPU 지원율은 **80.9%(호환 모드 포함 87.6%)**, 글로벌 실사용 약 **85~90%**에 도달했다.
- 그럼에도 **Three.js `WebGPURenderer`는 공식 매뉴얼상 여전히 `experimental`** 이다.
  - 개별 메시가 많은 장면에서는 WebGL보다 **CPU가 1.5~2.4배 느리다**(`Blitzwreck` 실측 및 Discourse r183 4,000메시 CPU 9.7ms vs 4.5ms).
  - iPhone 15 Pro Max 첫 프레임 셰이더 컴파일이 WebGPU **6.9~13.5초**(WebGL2 폴백 7.8~27초) vs 기존 WebGL **0.5~3.3초**로 벌어져, `Blitzwreck`은 출시 직전 WebGL로 복귀했다.
  - Vibe Jam 2026 1위 `A Game About Capybaras Delivering Food`(Three.js r172 WebGPU + WebGL2 폴백)에서도 WebGL2 폴백 시 가드레일이 사라지는 렌더링 차이가 보고됐다.
- **전략적 판단:**
  - `InstancedMesh`/`BatchedMesh`/청크 스트리밍을 설계하고 데스크톱·차세대 비주얼을 노린다면 **`threejs-webgpu`** (TSL + WebGL2 폴백 별도 QA 필수).
  - Poki·CrazyGames 포털 및 iOS Safari 최광범위 도달을 노린다면 **`threejs-webgl`** 이 여전히 안전한 기본값이다.

### 2.3 포털 배포 기준과 1인 웹게임 5대 실패 원인
- **초기 용량 = 전환율:** Poki 수석 엔지니어 기준 **+1MB마다 플레이어 2~3% 이탈**, 로딩 10초 초과 시 급이탈. *Cannon Clash*는 로딩 15초+→4초 미만 단축으로 플레이 전환율을 **<50% → 81%**로 끌어올렸다.
  - **Poki:** 초기 **≤5MB(전체 ≤8MB)** 권장, 데스크톱·모바일·태블릿+세로 모드 필수, 외부 요청 기본 차단.
  - **CrazyGames:** 초기 ≤50MB(모바일 홈 ≤20MB), 총 ≤250MB/1,500파일, 4GB 크롬북 필수, Unity iOS 기본 비활성.
  - **웹 데모 → Steam 위시리스트 전환(100플레이당):** itch.io 약 **9.5개** vs CrazyGames 약 **0.13개**.
- **5대 실패 원인:** ① 에디터 부재·세션 누적 코드 붕괴 및 `.dispose()` 누수(`Claude of Tanks` 전투당 73.5MB 누수) → '2개월 차 프로토타입 벽' ② 셰이더 스터터 & WebGL2 폴백 미검증 ③ 모바일 실기기(HTTPS·발열·300MB VRAM) 미검증 ④ 클라이언트 판정 치팅(공개 2시간 만 조작) ⑤ 화제성 종료 후 리텐션 루프 부재.

---

## 3. 3대 OS(Windows · macOS · Linux) 및 WebGPU 최적화 (항목 2)

### 3.1 3대 OS별 PSO 스터터·텍스처·메모리 정석

| 최적화 축 | Windows | macOS (Apple Silicon) | Linux | MAGA 공통 규칙 |
|---|---|---|---|---|
| **PSO 셰이더 스터터** | DX12 PSO Library + `D3DSCache` / WebGPU `createRenderPipelineAsync` | Metal `MTLBinaryArchive` 사전 트레이싱 (MoltenVK 회피) | Vulkan `VK_EXT_graphics_pipeline_library` + RADV + Steam Fossilize | 셰이더 변형 억제, 로딩 커튼 뒤 비동기 사전 워밍업, WebGPU는 **3.5ms/프레임 분할 컴파일** |
| **GPU 텍스처 포맷** | **BC7** (`texture-compression-bc`) | **ASTC 4x4/6x6** (`texture-compression-astc`) | **BC7 / ETC2** (`texture-compression-etc2`) | WebP는 VRAM 절감 불가(2K WebP 21MB vs **2K KTX2 2.7MB**) → **KTX2(UASTC 노멀 / ETC1S 알베도)** 필수 |
| **지오메트리 압축** | Meshopt (`EXT_meshopt_compression`) | Meshopt | Meshopt | Discourse 실측: **Meshopt 88ms vs Draco 452ms** → 애니메이션·기본은 Meshopt(POSITION/삼각형 순서 불변) |
| **메모리 / 패키징** | VRAM 탭 공유, `adapter.limits` 조회 | 통합 메모리 공유(8/16GB 압박 시 즉시 스와핑) | Wayland/Mesa 드라이버 블록리스트 다발 → WebGL2 폴백 필수 | 웹 힙 **≤512MB~1GB**(iOS Safari **~300MB** 강제종료, HTTPS 실기기 측정 필수). 3대 OS WebGPU 데스크톱 패키징은 **Electron**(Tauri v2의 Linux WebKitGTK WebGPU 미성숙) |

### 3.2 `koreauni-gta` 실전 검증 & 업계 표준 최적화 단계 (`Stage 5: Production Optimization & Runtime QA`)
실제 오픈월드 웹게임 `koreauni-gta`의 P2·P3·P4 장애 해결 코어와 GDC/WWDC/SIGGRAPH 검증 정석(Spider-Man·Horizon·Anvil·UE5 World Partition HLOD·CDLOD·Geometry Clipmaps·Toji WebGPU Best Practices)을 지도/IP 무관 범용 **Stage 5 전용 단계**(`references/11-production-optimization-stage.md`) 및 실행 가능한 스타터 런타임 모듈(`scripts/starter_templates.py`)로 통합했다:
- **셰이더 컴파일 분산 & PSO 스터터 차단 (`starter/src/runtime/shaderBudget.ts`):** Uber-shader `≤16~32` 파이프라인 예산, 부팅 `createRenderPipelineAsync` 배치 프리워밍, 플레이 중 프레임당 첫 드로우 **`3.5ms`** (`NEW_AT_ONCE = 2`, 동시 큐 `12`, 지면/벽 선점), 렌더 루프 동기 컴파일 전면 금지(UE5 `ProxyCreationWhenPSOReady` 패턴), 재질 수명 동안 파이프라인 캐시 유지. 네이티브는 Vulkan `VK_EXT_graphics_pipeline_library`+Valve `Fossilize`, Apple `MTLBinaryArchive`(WWDC 2020), DX12 `ID3D12PipelineLibrary` 대응.
- **128m 청크 스트리밍 · 4MB 업로드 · `Arrival` 원자적 스왑 (`starter/src/runtime/chunkStreamer.ts`):** 5상태 머신(`UNLOADED→FETCHING→DECODING/UPLOADING→READY→ACTIVE`), `128m` 청크 속도 선행 예측(`1.6~2.0s` / 최대 `36m`), 메인 스레드 GPU 업로드 `≤2.0ms` & **`4MB/프레임`** 상한, 업로드 직후 `spareGeometryAttributes()` CPU 버퍼 해제(**JS 힙 3.3GB → 1.5GB**) + 명시적 재귀 `.dispose()`/`destroy()`, 지면/벽·충돌체·PSO 완료 전 HLOD 유지 및 단일 프레임 스왑으로 **공중 간판/창문 0건**. 광역 지형은 **CDLOD / Geometry Clipmaps** 말단 30% 버텍스 모핑으로 크랙·팝핑 차단.
- **3단계 군중 LOD 피라미드 & 히스테리시스 (`starter/src/runtime/crowdTier.ts`):** LOD 0 근거리(`0~28m`, 8~24 슬롯 풀 리깅) ↔ LOD 1 중거리(`28~90m`, **Bone Pose Texture** `N_bones≪N_verts` 또는 **VAT 3.0** 1드로우콜 `InstancedMesh`, Storage Buffer 위상 분리) ↔ LOD 2 원거리(`90~250m+`, **Octahedral Impostors** 단일 쿼드). 최소 **±10% 히스테리시스 데드밴드**(`28m/31m`) + `0.25~0.5초` 디더링 크로스페이드, 프롭 LOD(`14~20m` / `85~135m`), 차량 재질 통합(`160→13개`).
- **200프레임 제로-할당 & Playwright/Inspector 자동 QA (`starter/qa/playwright-smoke.mjs`):** `rAF` 핫 루프 객체·`BindGroup` 할당 0건(스크래치 풀 + `GPUBuffer` Dynamic Offset/Ring Buffer), Rapier 0.21 소프트바디 훅 우회, WebAudio `interactive` 지연 해제. CI 합격 기준: **5분 청크 왕복 후 메모리/힙 초기 대비 `+5%` 이내 수렴**, **P99 `≤16.7ms`**, **`>50ms` 스파이크 0회**, `rescued == 0`, `label`/`pushDebugGroup` 계측(`WebGPU Inspector`/`Spector.js`) 및 `opengame_lint.py` Gate 5(`OPTIMIZATION_STAGE_VIOLATION`) 차단.

---

## 4. 엔진 · 프레임워크 및 2D / 2.5D / 3D 선택 기준 (항목 3 & 5)

| 선택 조건 | 1순위 추천 | 대안 | 선정 이유 & 핵심 제약 |
|---|---|---|---|
| **2D 아케이드·플랫포머·타일맵 (웹)** | **Phaser 4** (`Beam` WebGL) | **PixiJS v8** (WebGPU VFX/커스텀 ECS) | `SpriteGPULayer`/`TilemapGPULayer` 단일 드로우콜, 물리·오디오·입력 배터리 포함 |
| **2.5D 아이소메트릭·HD-2D** | **Three.js + TSL** (좁은 FOV/Orthographic) | **PixiJS v8 / Phaser 4** | 진성 3D 라이팅·그림자·Z-버퍼 충돌 필요 시 Three.js, 순수 스프라이트면 Pixi/Phaser |
| **3D 웹 (차세대 비주얼·오픈월드·AI 코딩)** | **Three.js `WebGPURenderer` + TSL** (`threejs-webgpu`) | **Babylon.js 8/9** (올인원 엔진), **PlayCanvas 2** (3DGS/포털) | TSL 단일 셰이더(WGSL/GLSL), 빈 151KB, AI 에이전트 친화 최상. R3F는 UI/에디터 레이어에만 제한 사용 |
| **3D 웹 (포털·모바일 최광범위 도달)** | **Three.js `WebGLRenderer`** (`threejs-webgl`) | **PlayCanvas 2** | Poki ≤5MB·iPhone 0.5~3.3초 첫 프레임 충족 |
| **네이티브 PC/Steam/모바일 인디 (오픈소스)** | **Godot 4.4–4.6+** (`godot4`, MIT + Jolt) | **Unity 6.6+** (`unity6`, 모바일·콘솔 팀) | 로열티 0%, `--headless` CI, 텍스트 `.tscn`, GdUnit4. 단 Godot C#은 웹 내보내기 불가 |
| **포토리얼리스틱 AA/AAA PC·콘솔** | **Unreal Engine 5.5–5.9+** (`unreal5`) | - | Nanite/Lumen/World Partition, $1M 초과 5% 로열티. UE 5.9 웹 타깃은 50~568MB 데모 단계 |
| **내장 트래픽·무료 멀티플레이·소셜 라이브** | **Roblox Modern Stack** (`roblox`) | - | 추천 알고리즘+무료 서버+2026 정식 Server Authority+내장 Studio MCP 34툴. 단 30% 수수료/20k tri/600~800MB 모바일 RAM |

---

## 5. 하이브리드 3D 모델링 파이프라인 & 라이선스 방화벽 (항목 4)

### 5.1 실측 근거: "원본 AI GLB 직투입은 실패한다"
출시 웹게임 중 모델링 도구를 공개한 13개 프로젝트 조사에서 Tripo 9·Meshy 6·Rodin 2가 쓰였으나 **13명 중 9명이 Blender 후처리**를 거쳤다. 동일 상자 테스트에서 Tripo H3.1은 **146만 tris**, Rodin은 **50만 tris(16,939개 미용접 조각)**를 출력했고, 구멍(최대 4cm)·무기/다리 동시 휨·Mixamo 차렷 자세 거부·UV 밉맵 흰 점(bleeding)이 반복 발생했다.

### 5.2 MAGA 3트랙 라우팅 & 폴백 우선 원칙
1. **순수 코드 / 프로시저럴 (지형·건축·실내·도로·콜라이더·기계부품):** `elalish/manifold` (Apache-2.0, 수밀 CSG), `gkjohnson/three-bvh-csg`, 치수 JSON 기반 Blender Python (`bpy`, `--check` 해시 검증). 최신 연구 **Procedura**(Aug 2026)·**MeshCoder**(Aug 2025)로 파라메트릭 코드 복원 확장.
2. **AI 3D + 자동 후처리 (캐릭터·크리처·식생·히어로 조형물):** **Microsoft TRELLIS.2 (4B, MIT)** 를 오픈소스 1순위로 라우팅하고(상용 API: Tripo/Meshy 선택), 반드시 `weld → decimate/3단 LOD(예: 20k/12k/4.5k) → xatlas UV → normal/roughness bake → 단일 머티리얼/아틀라스 → KTX2 → Meshopt` 자동 정제 게이트를 통과시킨다.
3. **가동 파츠·차량·무기 (하이브리드):** 프레임/힌지/소켓은 프로시저럴 + 외피는 AI 3D 또는 파트 분리 모델(**PartCrafter** `arXiv:2506.05573`, **PartPacker** `NVlabs/PartPacker` NeurIPS 2025, **KaiNinja** 2026).
4. **폴백 우선 (`koreauni-gta` 패턴):** 모든 AI 에셋은 프로시저럴 메시+충돌체 폴백(`fallbackProcedural`)으로 먼저 완결 동작시키고, AI GLB가 검수 게이트를 통과해 도착하면 높이·접지 정규화 후 비동기 치환한다.
5. **사진 수집 → 배경 분리/Delighting → 투명 배경 4면 i2i 턴어라운드 & 전처리 게이트 (`references/09-multiview-reference-pipeline.md`, `adapters/multiview-i2i.md`):**
   - 단일 정면 이미지의 뒷면 환각·배경 잔재·구운 그림자를 차단하기 위해 `BiRefNet`/`RMBG-2.0`+`SAM 2.1`(Alpha Color Decontamination + `1~2px` 프린지 제거) → `StableDelight`→`RGB↔X`/`IntrinsicAnything`(+`Neural Gaffer`, 휘도 클리핑 `≤2%`) → 일관 4면 i2i(`FLUX.1 Kontext`, `MV-Adapter`, `Era3D`, `Zero123++`, `Wonder3D` 등) 표준 체인을 거쳐 `assets/refs/<asset_id>/{source_photos/, front.png, left.png, right.png, back.png, sheet_meta.json}`를 생성한다.
   - 3D 복원 투입 전 필수 규칙: 광각(`≤28mm`) 금지 및 저-FOV(`20°~35°`)/직교 투영(엔진 학습 분포 확인), `1024×1024` 캔버스 `80~85%` 프레이밍·지면 정렬(`±1%`), 시점 일관성 Reject 게이트(수직 높이 오차 `≤2%`, 좌우/전후 폭 오차 `≤3%`, CLIP 유사도 `≥0.85`, 비대칭 반전 점검) + Gate 5 린터(`MULTIVIEW_TURNAROUND_INVALID`).

### 5.3 라이선스 방화벽 (CRITICAL 자동 차단 규칙)
- **`Hunyuan3D` (2.0/2.1/2.5/3.0):** Tencent Hunyuan Community License에 **대한민국(KR)·EU·영국(UK) 지역 명시적 사용 제외 조항**이 존재 → `opengame_lint.py`에서 **CRITICAL 차단**.
- **`TripoSG` 내 FlashVDM 파생 코드:** 루트는 MIT이나 서브모듈에 Tencent 라이선스 혼재 → 감사·제거 전 **CRITICAL 차단**.
- **`Roblox Cube 3D` (`v0.5`/`cubepart`):** `CUBE3D Research-Only RAIL-MS License`(학술·연구 전용) → 상업 프로젝트 가중치 번들링/에셋 출하 **CRITICAL 차단**(Studio API/MCP 호출 어댑터만 검토).

---

## 6. 좌표계 · 기하학 · 물리 계산 단계 (항목 6)

### 6.1 11개 타깃 좌표계 및 3대 변환 함정
MAGA Canonical IR은 **glTF 2.0 (오른손 RH, `+Y` Up, `1 unit = 1 meter`, CCW, 바닥 중앙 피벗 `(0, minY=0, 0)`)** 이다.
- **Three.js (WebGPU / WebGL) / Godot 4 / Defold / Cocos Creator:** RH, `+Y` Up, `-Z` Forward, `1m` (Three.js는 인제스트 시 1회 Y축 180° 정규화)
- **Phaser 4 / Ren'Py 8:** 2D 화면 좌표, `-Y` Up, `+X` Forward (Phaser는 `64px/m`, Ren'Py는 1920×1080 캔버스 기준)
- **Roblox:** RH, `+Y` Up, `-Z` Forward, **`1 stud = 0.28 m`** (`1 m ≈ 3.5714 studs`, 3D Importer `Scale Unit = Meter` 강제)
- **Unity 6:** **LH**, `+Y` Up, `+Z` Forward, `1m`, **CW** (`glTFast` 임포트 시 X-미러링·와인딩 변환)
- **Unreal 5 / UEFN:** **LH**, **`+Z` Up**, **`+X` Forward**, **`1 cm`**, **CW** (`×100` 스케일·축 매핑)
- **3대 함정 차단:** ① 홀수 개 음수 스케일(`det < 0`) → 와인딩/법선/본 붕괴 금지 ② 루트 컨테이너 임시 회전으로 인한 콜라이더-비주얼 불일치 금지 ③ m/cm/stud 혼선으로 인한 중력·충돌 마진 붕괴 금지.

### 6.2 물리 선택 & 빌드/로드/런타임 계산 단계 분리
- **물리 선택 (최근 웹게임 90개 중 Rapier는 5개뿐):** 단순 아케이드·캐릭터 접지는 **`three-mesh-bvh`** (수십 KB), 다수 강체·차량·파괴는 **Rapier3D WASM** (~760KB gzip, Web Worker 분리 + 정적 콜라이더 청크 병합 + Rapier 0.21 소프트바디 훅 우회), 대규모 스태킹·Godot 4.4+는 **Jolt Physics**, 3D 경로탐색은 **`recast-navigation-js`** (WASM).
- **계산 단계 분리 원칙:**
  - **빌드 타임 (오프라인 베이크):** 정적 스폰/프롭 지형 접지 & 겹침 검증, VHACD/단순화 콜라이더 직렬화, 타일형 NavMesh(`.bin`), 대형 `MeshBVH.serialize()`, KTX2 인코딩, Meshopt LOD, 라이트맵 베이크.
  - **로드 타임 (Web Worker):** KTX2→BC7/ASTC/ETC2 트랜스코딩, 직렬화 콜라이더/NavMesh 역직렬화, **PSO 비동기 워밍업**.
  - **런타임 (60Hz 고정 루프):** Glenn Fiedler 고정 타임스텝(`FIXED_DT = 1/60`, `MAX_SUBSTEPS = 5`) + 렌더 보간, 타임슬라이스 경로 쿼리.
- **실제 지도(OSM + DEM) 기반 3D 도시·지형·도로 파이프라인 (`--world-source realworld-osm`, `references/10-realworld-osm-map-pipeline.md`, `adapters/realworld-osm.md`):**
  - 유저는 가상 수동 맵(`fictional-handcrafted`), 절차적 맵(`fictional-pcg`), **실제 지도 기반(`realworld-osm`)** 중 선택 가능(`bin/maga choices --topic world`).
  - **데이터·툴체인 & 투영 보정:** `Overpass`/`Osmium`/`Protomaps PMTiles`, `OSM2World`/`Blosm`, `Copernicus GLO-30 DEM`/`Mapbox Terrain-RGB`(`-10000 + (R·65536+G·256+B)·0.1`)/`국토정보플랫폼 NGII 5m·10m DEM`(`EPSG:5179/5186`→`gdalwarp`, Bare-earth DEM과 수직 기준면 단일화; *Google Photorealistic 3D Tiles 오프라인 리핑/베이킹 전면 금지*). Web Mercator(`EPSG:3857`) 직접 사용 시 서울 기준 길이 `+26.2%`/면적 `+59.2%` 왜곡을 차단하기 위해 `WGS84→ECEF→Local ENU`(`x=East, y=Up, z=-North`) + `RTC_CENTER` 타일 로컬 `Float32` 오프셋을 강제한다.
  - **도로 평탄화(Road Grading / Cut-and-Fill) & 건물 정제:** 4m `TerrainGrid` 대각선과 Rapier `heightfield`(`FIX_INTERNAL_EDGES`) 100% 일치(`heightfieldDiagonalAligned: true`), `castSure`(`+1.1cm, +0.7cm`), 도로 종단 경사 클램핑(`maxRoadSlopePct <= 12%`, 36% 초과 보행로 계단 승격) + 횡단 코리더 절토/성토 스탬핑(`4~8m` 블렌드, `+0.03~0.05m` 오프셋 + `0.3m` 스커트, 교량/터널 분기), 보도 `13~15cm` 연석 오프셋·하향 레이캐스트, 건물 Footprint 직각화(`80°~100°→90°`)·층고 추론·`-1.0m` Foundation Skirt, 차도 침범 `0건`·도로 요철 `<1cm` 감사 및 Gate 5 린터(`OSM_WORLD_SPEC_INVALID`) 검증.

---

## 7. 리깅 · 인터랙션 · 타격감(Game Feel): 웹 vs 네이티브 (항목 7)

### 7.1 자동 리깅 및 2계층 군중 아키텍처
- **2025~2026 템플릿-프리 AI 자동 리깅:** **UniRig** (SIGGRAPH 2025, `Rig-XL`), **SkinTokens / TokenRig** (2026, RL 이산 스키닝 정확도 98~133%↑), **MagicArticulate / Puppeteer** (CVPR 2025), **RigAnything** (SIGGRAPH TOG 2025).
- **실전 리타게팅 & 4본 규칙:** 휴머노이드는 공용 52본(Mixamo/VRM) 리타게팅으로 애니메이션 재사용(본별 rest-pose 오프셋 필수), 모든 플랫폼에서 **정점당 최대 4본(`Limit Total = 4`)** 강제.
- **군중 CPU 병목 돌파 (3단계 피라미드):** `SkinnedMesh`는 400명·48본 기준 CPU 16.6ms를 초과한다. 근거리(`0~28m`, 8~24명)만 풀 리깅하고, 중거리(`28~90m`, `koreauni-gta` 420명 / *Zombies Per Minute* 2만+)는 **Bone Pose Texture(`N_bones ≪ N_verts`) 또는 VAT 3.0 + `InstancedMesh` 1드로우콜**, 원거리(`90~250m+`)는 **Octahedral Impostors** 단일 쿼드로 처리하며 경계에는 최소 **±10% 히스테리시스 데드밴드**(`28m/31m`) + 디더링 크로스페이드를 적용한다.

### 7.2 정량 타격감 규격 & 웹 vs 네이티브 대응
- **정량 파라미터 (Swink · Nijman · Jonasson & Purho · Eiserloh GDC 2016 · Sakurai · Thorson · Fiedler):**
  - **히트스톱:** 경타 `0~50ms`, 강타 `60~100ms`, 보스/마무리 `120~200ms` (쿨다운 ≥250ms, 게임 시간만 0~8% 감속하고 렌더·UI·사운드·셰이크 실시간 유지).
  - **카메라 셰이크:** `shake = trauma² × Noise`를 최종 카메라 위치 뒤에 가산.
  - **조작 관용:** 코요테 타임 `80~150ms` (5~10f), 점프/공격 입력 버퍼 `65~130ms` (4~8f), 코너 보정.
  - **판정 프레임 동시 발화:** 히트스톱 + 화이트 플래시(1~3f) + Trauma² 셰이크 + 넉백 + 방향성 스파크(커스텀 `Points` 0.18ms/2콜) + 피치 랜덤화 SFX.
- **웹 vs 네이티브 4대 격차 해소:**
  1. **입력 지연(네이티브 5~15ms vs 웹 40~70ms):** `requestPointerLock({ unadjustedMovement: true })` + `getCoalescedEvents()` + WebGPU `alphaMode: 'opaque'`.
  2. **가변 주사율·백그라운드 스로틀링:** 고정 타임스텝(60Hz) + `dt <= 0.1s` 클램프 + 렌더 보간.
  3. **JS GC 스파이크:** 핫 루프 객체 할당 0건, 오브젝트 풀링, SoA `TypedArray`, Rust/WASM 시뮬레이션 격리.
  4. **오디오 지연(HTML `<audio>`는 iOS에서 12~14초 프레임 정지):** **`AudioContext({ latencyHint: 'interactive' })`** 로딩 화면 사전 생성+`suspend` → `pointerdown`에서 `resume` + 사전 디코드 `AudioBuffer` + 오디오 RNG 분리.

---

## 8. 장르 분류 · 시나리오/사이드퀘스트 · 스토리↔맵 토폴로지 (항목 10~12)

### 8.1 8대 장르 코어 루프 & 2-Layer 내러티브 아키텍처
단일 LLM 프롬프트로 장기 서사를 운영하면 반드시 세계 논리가 붕괴한다(2024~2026 Symbolic-Fuzzy Hybrid & DREAM EMG 논문). MAGA는 **결정론적 Macro Layer**와 **표현적 Micro Layer**를 분리한다:
- **Macro Layer (`narrative/quest-graph.json`):** 전역 `facts` DB(*The Witcher 3*, CDPR GDC) + `npcs`(보호/대체 정책) + `quests[]` DAG(선행조건·완료분기·`failForwardQuests`·`zoneId`·`stateBasedTracking`).
- **Micro Layer (`dialogue/*.ink` / `*.yarn` / Rule DB):**
  - 오픈소스 표준 **Ink** (`inkle/ink`, 5.1k★, MIT — Git/LLM 최강), **Yarn Spinner** (2.9k★, MIT — 보이스오버/번역), **Dialogic** (6.2k★, Godot).
  - 동적 대사/반복 대사는 Valve **Fuzzy Pattern Matching Rule DB** (Elan Ruskin GDC 2012) & *Hades* **우선순위 대화 큐**(22,000+ 대사로 반복 실패를 서사로 전환), *Fallout: New Vegas* 2축 팩션 평판(Fame/Infamy), *RimWorld* AI Storyteller / *L4D* AI Director 패턴을 결합한다.
  - 학술 기반: **GENEVA** (`arXiv:2311.09213`, 제약 기반 정형 분기 그래프 생성), **DREAM** (2026, Event-Aware Memory Graphs).

### 8.2 스토리 흐름 ↔ 맵 토폴로지 공동 컴파일
| 토폴로지 | 레퍼런스 | 스토리·페이싱 결합 원칙 |
|---|---|---|
| **선형 (Linear)** | *Half-Life 2*, *Uncharted* | 시야·타이밍 100% 통제, 컷신 없는 환경 스토리텔링 |
| **허브 앤 스포크** | *Mass Effect*, *Hades* | 안전 거점(Hub) ↔ 독립 사이드(Spokes), 완료 시 허브 변화 |
| **메트로배니아** | *Super Metroid*, *Hollow Knight* | 다중 루프 + 단축로 + Lock & Key(잠긴 문 선목격 후 회귀) |
| **오픈월드 (Triangle Rule)** | *Zelda: BotW* (GDC 2017), *Elden Ring*, *GTA* | 삼각형 지형 시야 차단 + 원거리 랜드마크 + 클라이맥스 레거시 던전 |
| **PCG Mission↔Space** | **Joris Dormans (2010)**, `WFC` (25.6k★), `LDtk` (5.2k★), `Edgar` (MIT) | 논리 **Mission Graph**와 물리 **Space Graph** 분리 후 매핑해 완주성 수학 보장 |

- **페이싱 규율:** 닌텐도 **기승전결(Kishotenketsu)**(Koichi Hayashida GDC: 안전한 무텍스트 도입→리스크 결합→반전 트위스트→최종 시험/보상) + **긴장-이완 톱니바퀴 곡선**. 모든 퀘스트의 `zoneId`는 `world-spec.json`의 구역과 1:1 교차 검증한다.

---

## 9. 유저 엣지케이스 방어 & 3계층 자동 QA (항목 13)

### 9.1 8대 게임 브레이킹 엣지케이스 기본 방어 규약
1. **OOB / 벽 뚫기 / 무한 낙하:** Fixed Timestep + 선택적 CCD + 4면 `boundary_wall` + `kill_plane`(지형 아래 낙하 시 안전 지면 `+0.3m` 자동 복구, `stats.rescued == 0` 불변식) + `unstuck_rescue`.
2. **핵심 NPC 살해·적대:** `essential: true` 불사 / `fallbackProxy`(시체 쪽지·단말기·대리 NPC) / `failForwardQuests` 중 최소 1개 필수.
3. **시퀀스 브레이킹:** 이벤트 순서 트리거 금지 → `stateBasedTracking: true`(선달성 즉시 반영).
4. **소프트락:** 퀘스트 아이템 `non_droppable/non_sellable` + Lost & Found + 차량 대파 시에도 출력 ≥50% 유지(`koreauni-gta`) + 정적 DAG 증명.
5. **물리/차량/기물 끼임:** 속도/임펄스 클램프, 차량 전복 복구, 20초 정지 AI 차량 시야 밖 재활용, 보행 폭·머리 위 높이 감사.
6. **경제 악용/아이템 복제:** `Transaction Lock` + [차감 커밋 → 월드 생성 → 저장 허용] 원자 순서.
7. **연타·동시입력·일시정지 꼼수:** FSM 전이 가드 + Input Buffer + Pause 시 틱 완전 동결.
8. **세이브/로드 손상:** **Atomic Save**(`save.tmp` 쓰기/플러시 → `rename`) + `schemaVersion` 마이그레이션 + 로드 불변식 검증.

### 9.2 3계층 자동 QA 파이프라인
- **Tier 1 (Static Formal Lint — 0초대):** `opengame_lint.py` 8대 게이트 + **Ludocore** / **CTL Model Checking** (Mawhorter & Smith FDG 2021) / **Directed Region Graph** 위상 소프트락 사전 차단.
- **Tier 2 (Headless Deterministic State Fuzzing — 초당 수천 틱):** 렌더링 분리 순수 코어(`next = update(state, action)`)에 `fast-check`/`Hypothesis`/`Lune`으로 수만 회 무작위 액션·세이브/로드·거래 퍼징 + 최소 재현 시드 Shrinking. (`koreauni-gta` 55미션 좌표 전수 감사 + 27동적 이벤트 헤드리스 완주 검증 패턴 계승.)
- **Tier 3 (Curiosity / LLM / E2E Runtime Playtest):** **EA SEED Curiosity RL** (`arXiv:2103.13798`), **Wuji** (ASE 2019), **BiFuzz** (`arXiv:2508.02144`), **TITAN** (`arXiv:2509.22170`), **SMART** (`arXiv:2512.12706`) 방법론을 엔진 드라이버(Playwright CDP + `window.__GAME_DIAGNOSTICS__`, Roblox 내장 Studio MCP 34툴, GdUnit4/UTF/Gauntlet)와 결합.

---

## 10. Roblox 생태계 통합 전략 (2026-12 공식 검증)

Roblox는 단순 렌더 타깃이 아니라 **추천 알고리즘 + 무료 자동 스케일링 멀티플레이 서버 + 아바타 + 결제 인프라가 결합된 풀스택 플랫폼 타깃**이다.

### 10.1 2026년 12월 공식 팩트체크 (구버전 AI 오정보 교정)
- **Server Authority 정식 출시 (2026-07-09):** `Workspace.AuthorityMode = Enum.AuthorityMode.Server` + `BindToSimulation` + 예측/롤백 + IAS 자동 강제.
- **Studio 내장 MCP(34개 도구) 공식 표준:** 구 `Roblox/studio-rust-mcp-server`는 2026-04-03 아카이브됨. 내장 MCP로 `execute_luau`, `start_stop_play`, `character_navigation`, `user_keyboard_input`, `screen_capture`(스크린샷+영상), `open_cloud_invoke` 자동화.
- **스펙 최신화:** 텍스처 최대 **4K (4096×4096)**(Texture Streaming, `<3.5GB` 기기는 ≤1K 자동 폴백), `UnreliableRemoteEvent` **1,000 bytes** 상한, DataStore 6초 쿨다운 폐지 → 키당 **읽기 25MB/분 · 쓰기 4MB/분** + 경험/서버 이중 예산, ECS 주력은 **`Jecs` v1.0.15** (`Matter`는 2024-11 이후 휴면).
- **라이선스 경고:** `Roblox/cube`(Cube 3D v0.5 / CubePart)는 **`CUBE3D Research-Only RAIL-MS`** 연구 전용 → 상업 번들링 금지.

### 10.2 현대 오픈소스 스택 & 모바일·보안 규격
- **Git/Headless CI 스택:** `Rokit` + **`Rojo` v7.8.1** + **`Pesde` v0.7.6** + **`Lune` v0.11.2** (`rbx-dom`) + **`Asphalt` v2.0.2** + `Selene`/`StyLua`/`luau-lsp` + (`roblox-ts` v3로 WebGPU TS 코어 공유 가능) + **`Jecs`** + **`ProfileStore`** + **`Blink`** + **Vide/React Luau + Charm**.
- **하드웨어 & 에셋 규격:** 2GB 모바일 OOM(Error 292) 방지를 위해 클라이언트 RAM **목표 ≤600MB / 상한 ≤800MB**, `StreamingEnabled = true` + `Opportunistic`, 단일 `MeshPart <= 20,000 tris`, 정점당 `<= 4본`, `1 stud = 0.28m`(임포터 `Scale Unit = Meter`), 배경 메시 `CanCollide = false` + `CollisionFidelity = Box` 프록시 분리, 핫 수치 루프에 `--!native` + `Parallel Luau (Actor)`.
- **전투 타격감 & Zero-Trust 보안:** `.Touched` 금지 → 클라이언트 즉시 로컬 연출+공간 쿼리 → Blink 전송 → 서버 0.5~1.0초 링버퍼 Lag Compensation → 양측 3~8f Hitstop + 서버 권위 넉백. Hyperion에 클라이언트 바이너리를 맡기고 개발자는 Zero-Trust 서버 검증·`ProfileStore` 세션 락킹(글로벌 리더보드 금지)·`ProcessReceipt` `UpdateAsync` `PurchaseId` 멱등 커밋에 집중.
- **수익화 (2025~2026):** 70:30 배분, DevEx 일반 **$0.0038/Robux** / 미국 18+ **$0.0054/Robux (+42%)**, **Creator Rewards**(Active Spender 당일 첫 3게임 10분+ 플레이 시 5 Robux/일 + Audience Expansion 35%). 30초 이탈 방어(튜토리얼 ≤3분)가 핵심.

---

## 11. 조사된 핵심 오픈소스 · 논문 · GDC 출처 목록

### A. 핵심 오픈소스 프로젝트
| 영역 | 프로젝트 | URL | 라이선스 |
|---|---|---|---|
| **웹 3D / 2D** | Three.js / R3F / Babylon.js / PlayCanvas / PixiJS / Phaser 4 | `github.com/mrdoob/three.js`, `pmndrs/react-three-fiber`, `BabylonJS/Babylon.js`, `playcanvas/engine`, `pixijs/pixijs`, `phaserjs/phaser` | MIT |
| **네이티브 엔진** | Godot 4 / Unreal Engine 5 | `github.com/godotengine/godot`, `EpicGames/UnrealEngine` | MIT / EULA |
| **프로시저럴 · 최적화** | Manifold / three-bvh-csg / glTF-Transform / meshoptimizer / xatlas | `github.com/elalish/manifold`, `gkjohnson/three-bvh-csg`, `donmccurdy/glTF-Transform`, `zeux/meshoptimizer`, `jpcy/xatlas` | Apache-2.0 / MIT |
| **AI 3D · 리깅** | Microsoft TRELLIS.2 / PartPacker / UniRig / SkinTokens / MagicArticulate | `github.com/microsoft/TRELLIS.2`, `NVlabs/PartPacker`, `VAST-AI-Research/UniRig`, `VAST-AI-Research/SkinTokens`, `Seed3D/MagicArticulate` | MIT / 연구 라이선스 개별 확인 *(Hunyuan3D·Cube3D 상업 차단)* |
| **전경 매팅 · Delighting · 멀티뷰 i2i** | BiRefNet / RMBG-2.0 / SAM 2.1 / RGB↔X / IntrinsicAnything / Neural Gaffer / StableDelight / Zero123++ / SyncDreamer / Wonder3D / Era3D / SV3D / CRM / InstantMesh / MV-Adapter / FLUX.1 Kontext | `github.com/ZhengPeng7/BiRefNet`, `facebookresearch/sam2`, `zheng95z/rgbx`, `zju3dv/IntrinsicAnything`, `Haian-Jin/Neural_Gaffer`, `Stable-X/StableDelight`, `SUDO-AI-3D/zero123plus`, `pengHTYX/Era3D`, `huanngzh/MV-Adapter`, `black-forest-labs/flux` | MIT / Apache-2.0 / 모델별 상업 조건 확인 *(RMBG-2.0 상업 별도)* |
| **실제 지도 OSM · DEM · 3D 타일** | Overpass-API / Osmium Tool / Protomaps PMTiles / OSM2World / Blosm / Copernicus GLO-30 / NGII DEM / Cesium 3D Tiles | `github.com/drolbr/Overpass-API`, `osmcode/osmium-tool`, `protomaps/PMTiles`, `tordanik/OSM2World`, `vvoovv/blosm`, `CesiumGS/3d-tiles` | ODbL / BSD-3 / Apache-2.0 / GPL / Copernicus Open Data *(Google 3D Tiles 오프라인 리핑 금지)* |
| **오픈월드 · PSO · 군중 · WebGPU QA** | CDLOD / Valve Fossilize / SideFXLabs VAT 3.0 / KTX-Software / WebGPU Inspector / Spector.js / Toji WebGPU Best Practices | `github.com/fstrugar/CDLOD`, `ValveSoftware/Fossilize`, `sideeffects/SideFXLabs`, `KhronosGroup/KTX-Software`, `brendan-duncan/webgpu_inspector`, `BabylonJS/Spector.js`, `toji.dev/webgpu-best-practices` | MIT / Apache-2.0 |
| **물리 · 내비게이션** | Rapier / JoltPhysics.js / three-mesh-bvh / recast-navigation-js | `github.com/dimforge/rapier`, `jrouwe/JoltPhysics.js`, `gkjohnson/three-mesh-bvh`, `isaac-mason/recast-navigation-js` | Apache-2.0 / MIT |
| **내러티브 · 레벨 PCG** | Ink / Yarn Spinner / Dialogic / LDtk / WaveFunctionCollapse / Edgar | `github.com/inkle/ink`, `YarnSpinnerTool/YarnSpinner`, `dialogic-godot/dialogic`, `deepnight/ldtk`, `mxgmn/WaveFunctionCollapse`, `OndrejNepozitek/Edgar-DotNet` | MIT |
| **Roblox 스택** | Rojo / Rokit / Pesde / Lune / Asphalt / Jecs / ProfileStore / Blink / roblox-ts | `github.com/rojo-rbx/rojo`, `rojo-rbx/rokit`, `pesde-pkg/pesde`, `lune-org/lune`, `jackTabsCode/asphalt`, `Ukendio/jecs`, `MadStudioRoblox/ProfileStore`, `1Axen/blink`, `roblox-ts/roblox-ts` | MPL-2.0 / MIT / Apache-2.0 |
| **QA · AI 생태계** | GdUnit4 / GUT / Playwright / awesome-gamedev-agent-skills / threejs-game-skills / GameFactory-3A | `github.com/godot-gdunit-labs/gdUnit4`, `bitwes/Gut`, `gamedev-skills/awesome-gamedev-agent-skills`, `majidmanzarpour/threejs-game-skills`, `OpenDCAI/GameFactory-3A` | MIT / Apache-2.0 |

### B. 핵심 학술 논문 & GDC / WWDC / 업계 정석 문헌
- **다각도 i2i · 매팅 · Delighting · 3D 생성/리깅:** *BiRefNet* (`arXiv:2401.03407`), *SAM 2/2.1* (`arXiv:2408.00714`, ICLR 2025), *RGB↔X* (`arXiv:2405.00666`, SIGGRAPH 2024), *IntrinsicAnything* (`arXiv:2404.11593`, ECCV 2024), *Neural Gaffer* (`arXiv:2406.07520`, NeurIPS 2024), *StableNormal/StableDelight* (`arXiv:2406.16864`, SIGGRAPH Asia 2024), *Zero123++* (`arXiv:2310.15110`), *SyncDreamer* (`arXiv:2309.03453`, ICLR 2024), *Wonder3D* (`arXiv:2310.15008`, CVPR 2024), *SV3D* (`arXiv:2403.12008`, ECCV 2024), *CRM* (`arXiv:2403.05034`, ECCV 2024), *InstantMesh* (`arXiv:2404.07191`), *Era3D* (`arXiv:2405.11616`, NeurIPS 2024), *MV-Adapter* (`arXiv:2412.03632`, ICCV 2025), *FLUX.1 Kontext* (`arXiv:2506.15742`), *TRELLIS / TRELLIS.2* (`arXiv:2412.01506` / `arXiv:2512.14692`), *PartCrafter* (`arXiv:2506.05573`), *PartPacker* (`arXiv:2506.07920`, NeurIPS 2025), *Step1X-3D* (`arXiv:2505.07747`), *Direct3D-S2* (`arXiv:2505.17412`, NeurIPS 2025), *Cube 3D* (`arXiv:2503.15475`), *UniRig* (SIGGRAPH 2025), *SkinTokens* (2026), *MagicArticulate* (CVPR 2025), *RigAnything* (SIGGRAPH TOG 2025), *MeshCoder* (2025), *Procedura* (2026).
- **실제 지도(OSM + DEM) · 3D 도시/지형 생성:** Parish & Müller (*Procedural Modeling of Cities*, SIGGRAPH 2001, DOI `10.1145/383259.383292`), Müller et al. (*CGA Shape Grammar / Procedural Modeling of Buildings*, SIGGRAPH 2006, DOI `10.1145/1141911.1141931`), *InfiniCity* (`arXiv:2301.09637`, ICCV 2023), *MatrixCity* (`arXiv:2309.16553`, ICCV 2023), *CityDreamer / CityDreamer4D* (`arXiv:2309.00610` CVPR 2024 / `arXiv:2501.08983` TPAMI 2025), *CityGen* (`arXiv:2312.01508`), *Street Gaussians* (`arXiv:2401.01339`, ECCV 2024), *CityCraft* (`arXiv:2406.04983`), *UrbanWorld / UrbanWorld 2.0* (`arXiv:2407.11965` / `arXiv:2511.18005`, ACM MM 2026), *RealCity3D* (NYU AI4CE), *Sat2RealCity* (`arXiv:2511.11470`), *Yo'City* (`arXiv:2511.18734`, CVPR 2026).
- **오픈월드 스트리밍 · PSO · 대규모 군중 · WebGPU 최적화:** Losasso & Hoppe (*Geometry Clipmaps*, SIGGRAPH 2004), Filip Strugar (*CDLOD*, JGT 2010), Elan Ruskin (*Marvel's Spider-Man Technical Postmortem*, GDC 2019), Guerrilla Games (*Streaming & GPU Procedural Placement in Horizon Zero Dawn*, GDC 2017+), Ubisoft (*Rendering AC Shadows* GDC 2025 & *Micropolygon Rendering in Anvil* GDC 2026), Adrian Courrèges (*GTA V Graphics Study*, 2015), Epic Games (*UE5 World Partition/HLOD & PSO Precaching*), Khronos (`VK_EXT_graphics_pipeline_library`, 2022) & Valve *Fossilize*, Apple WWDC 2020 Session 10615 (`MTLBinaryArchive`), Microsoft DX12 `ID3D12PipelineLibrary`, W3C WebGPU `createRenderPipelineAsync`, Ryan Brucks (*Octahedral Impostors*, 2018), SideFX Labs (*VAT 3.0*), Brandon Jones (*Toji WebGPU Best Practices*).
- **타격감 · 게임루프:** Steve Swink (*Game Feel*, 2008), Martin Jonasson & Petri Purho (*Juice it or lose it*, 2012), Jan Willem Nijman (*The Art of Screenshake*, 2013), Squirrel Eiserloh (*Juicing Your Cameras*, GDC 2016), Masahiro Sakurai (Hitstop), Maddy Thorson (*Celeste* 플랫폼 손맛), Glenn Fiedler (*Fix Your Timestep!*, 2004).
- **내러티브 · 맵 토폴로지:** CDPR Paweł Sasko/Matthew Steinke (*The Witcher 3* Facts DB, GDC), Valve Elan Ruskin (*Fuzzy Pattern Matching Dialog*, GDC 2012), Supergiant Greg Kasavin (*Hades* Priority Queue, GDC), Obsidian Josh Sawyer (*Fallout: NV* Choice Architecture, GDC 2012), Tynan Sylvester (*RimWorld* AI Storyteller, GDC), Mike Booth (*L4D* AI Director, GDC), Koichi Hayashida (*Kishotenketsu* Level Design, GDC), Fujibayashi/Takizawa/Dohta (*Zelda: BotW* Breaking Conventions / Triangle Rule, GDC 2017), Joris Dormans (*Generating Missions and Spaces*, 2010), *GENEVA* (`arXiv:2311.09213`), *DREAM* (EMG, 2026).
- **자동 QA · 소프트락 증명:** *Ludocore* (Smith et al.), *CTL Model Checking for Softlock Detection* (Mawhorter & Smith, FDG 2021), *EA SEED Curiosity RL* (`arXiv:2103.13798`, CoG 2021), *Wuji* (ASE 2019), *BiFuzz* (`arXiv:2508.02144`), *TITAN* (`arXiv:2509.22170`), *SMART* (`arXiv:2512.12706`).

---

## 12. 단계별 개발 로드맵 (Phase 0 → Phase 4)

| 단계 | 목표 & 핵심 산출물 | 완료 검증 게이트 (DoD) |
|---|---|---|
| **Phase 0 (완료 — 현재 스캐폴딩)** | MAGA 코어 킷 구축: 11개 타깃 프로파일과 스타터, 18개 레퍼런스(`00..17`), 플래그십 예제 3종, 10개 템플릿, 9개 어댑터, 8대 린트 게이트, 통합 CLI(`setup` / `uninstall` / `update` / `doctor` / `choices` / `route` / `init` / `recipe` / `lint` / `verify` / `test`), 마스터 청사진 | `maga test` 100% PASS (11개 프로파일 정상 통과 + 의도적 위반 전건 FAIL 검출) |
| **Phase 1 (WebGPU & WebGL 실행 스타터)** | `threejs-webgpu` / `threejs-webgl` 스타터 런타임(6단계 틱, `Arrival` 청크 스왑, 3.5ms 셰이더 분할, Rapier/BVH, WebAudio, `__GAME_DIAGNOSTICS__`) + Playwright CDP QA 러너 | 빈 스타터 초기 용량 ≤1.5MB, 200프레임 제로-할당 통과, WebGL2 폴백 회귀 0건 |
| **Phase 2 (Hybrid Asset Factory 자동화)** | `openmodeling batch` 연동 CLI: Manifold/bpy 프로시저럴 생성 + TRELLIS.2/Tripo API 후처리(`weld → decimate/LOD → xatlas → KTX2 → Meshopt`) + 자동 라이선스 감사 | 테스트 캐릭터/프롭 10종 자동 인제스트 후 `opengame_lint.py` 0건 위반 + `fallbackProcedural` 무중단 스왑 |
| **Phase 3 (Roblox & Godot 4 타깃 컴파일러)** | IR → Roblox(`Rojo` + `Pesde` + `Lune` + `Jecs` + `Blink` + `ProfileStore` + Server Authority + 내장 Studio MCP QA) 및 Godot 4(`GdUnit4` + `.tscn` 생성) 어댑터 구현 | Roblox `.rbxl` 헤드리스 빌드 & Studio MCP RAM ≤800MB 통과, Godot 4 `--headless` GdUnit4 통과 |
| **Phase 4 (3계층 자동 QA & Vertical Slice)** | CTL/위상 소프트락 증명 고도화 + `fast-check`/`Lune` 헤드리스 상태 퍼저 + LLM/Curiosity E2E 플레이테스터 통합 후 2종 상용 파일럿(WebGPU 1종 + Roblox 1종) 출시 | 10,000틱 상태 퍼징 불변식 위반 0건, 소프트락 0건, 실기기(iOS Safari HTTPS / 2GB 모바일) 목표 FPS·메모리 달성 |
