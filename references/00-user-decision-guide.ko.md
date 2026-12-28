# Reference 00 — User Decision Guide (7대 핵심 선택지 & 트레이드오프)

> 영문 정본: [00-user-decision-guide.md](./00-user-decision-guide.md)
>
> **목적:** 새 게임을 시작하기 전, 비개발자부터 숙련 개발자까지 **“무엇을 고르면 무엇을 얻고 무엇을 포기하는지”**를 한눈에 비교하고 확정할 수 있도록 정리한 의사결정 지침서입니다.
> **글로벌 원칙:** 모든 AI 모델(3D·이미지 `i2i`·영상 `i2v`·음악·SFX·TTS)은 **구버전 모델명이나 실행 경로(웹/API/로컬/CLI)를 고정하지 않습니다.** 실행 시점에 항상 각 계열의 **가장 최신 모델과 최신 오픈소스·상용 약관을 검색해 사용**하세요.
> 터미널에서 바로 확인하려면 `maga choices` (`--topic web|engine|dimension|modeling|multiview|world|genre|fun|physics|optimization|audio|video`)를 실행하세요. 기존 명령 `opengame`도 계속 동작합니다.
> **구성:** 7대 선택지 · 11개 타깃 프로파일(`profiles/`) · 18개 레퍼런스(`references/00..17`) · 10개 템플릿 · 9개 어댑터 · 8대 린트 게이트(Gate A~G + Gate 5).

이미 정해진 축은 건너뜁니다. 작고 분명한 요청이면 바로 플레이 가능한 루프부터 만듭니다.

---

## 30초 빠른 추천 (결정이 어렵다면)

| 내가 만들고 싶은 것 | 추천 1순위 프로파일 | 한 줄 이유 |
|---|---|---|
| 링크만 보내면 폰·PC에서 바로 실행하는 **3D** 포털·바이럴 | **`threejs-webgl`** | 99%+ 브라우저 지원, iPhone 0.5~3.3초 진입, Poki ≤5MB 이탈 최소화 |
| 차세대 3D 웹게임·오픈월드·화려한 셰이더/컴퓨트 | **`threejs-webgpu`** | TSL 단일 셰이더 + WebGL2 폴백 + `koreauni-gta` 검증 스트리밍 |
| **2D 웹·포털** 플랫포머·로그라이크·탑다운 아케이드 | **`phaser4`** | Beam WebGL 단일 드로우콜 + 2D 물리/타일맵 내장 + Poki ≤5MB 초경량 |
| 씬 에디터로 **1~2MB 초경량 HTML5 포털** + 모바일 동시 출시 | **`defold`** | Unity(20~40MB)·Godot(~31MB)가 탈락하는 포털 기준을 에디터 엔진 중 유일하게 충족 |
| 위챗·텔레그램·라인·카카오 등 **메신저 미니앱/인스턴트 게임** | **`cocos-creator`** | 메인 패키지 ≤4MB + 원격 Asset Bundle 서브패키지 업계 표준 (TypeScript) |
| **비주얼 노벨·추리·연애 시뮬레이션·스토리 게임** | **`renpy`** | 100% 텍스트(`.rpy`)로 AI 제작 성공률 최상, 롤백·세이브·다국어 내장, Steam/모바일/웹 |
| 무료 멀티플레이·내장 추천 트래픽·AI/CI 자동화 최우선 UGC | **`roblox`** | 자동 스케일링 서버·소셜 그래프·Server Authority + Rojo/Lune/Studio MCP(34툴) |
| 포트나이트 트래픽 + **UE5급 고품질 3D 비주얼** UGC 아일랜드 | **`uefn`** | 무료 글로벌 크로스플레이 + Verse 강타입 언어 (단, 메모리 100,000 유닛 캡) |
| Steam/PC 인디 게임, 로열티 0%, 100% 오픈소스 | **`godot4`** | MIT 라이선스, Jolt 물리 내장, `--headless` CI·AI 에이전트 친화 |
| iOS/Android 앱스토어 + 광고/인앱결제 + 콘솔 동시 출시 | **`unity6`** | 모바일 앱스토어·광고/결제 SDK·콘솔 인증·에셋스토어 1순위 |
| 포토리얼리스틱 AAA/AA급 PC·콘솔 시네마틱 3D | **`unreal5`** | Nanite + Lumen + World Partition (단, 1인·웹 배포에는 비추천) |

---

## 선택지 1. 렌더러 & 엔진 (11대 타깃: 웹 3D/2D · 포털 · 미니앱 · 스토리 · UGC · 네이티브)

### 1-A. 웹 타깃 핵심 분기: **WebGL (WebGL2) vs WebGPU** 직접 비교

웹으로 게임을 낼 때 가장 먼저 결정해야 하는 선택입니다. 둘 다 Three.js로 만들 수 있지만 **실측 성능과 유저 이탈률**이 크게 다릅니다.

| 비교 항목 | **WebGL (`threejs-webgl`, WebGL2)** | **WebGPU (`threejs-webgpu`, TSL + WebGL2 폴백)** | 실전 판단 기준 |
|---|---|---|---|
| **브라우저 지원율** | **99%+** (구형 Android·크롬북·iOS 포함 사실상 전원) | **약 85~90%** (Poki 실측 80.9%, 호환 모드 포함 87.6%) | 전 연령/포털 최대 도달 = WebGL |
| **iPhone 첫 프레임 진입** | **0.5 ~ 3.3초** (`Blitzwreck` iPhone 15 Pro Max 실측) | **6.9 ~ 13.5초** (`compileAsync` 최악 사례 93초 보고) | 모바일 링크 즉시 실행 = WebGL 압승 |
| **포털 용량 & 이탈률** | Poki 권장 **초기 ≤5MB** 충족 용이 (+1MB당 **2~3% 이탈**, 4초 미만 진입 시 전환율 **81%**) | TSL/셰이더·런타임 오버헤드 + WebGL2 폴백 경로 별도 관리 필요 | Poki / CrazyGames / YouTube Playables = WebGL |
| **개별 메시 CPU 부하** | 낮음 (안정적) | 개별 메시가 많으면 WebGL보다 **CPU 1.5~2.4배 느림** (`InstancedMesh`/`BatchedMesh` 필수) | 배칭 없는 빠른 프로토타입 = WebGL |
| **고급 그래픽 · 오픈월드** | 컴퓨트 셰이더 불가, GLSL 수동 관리, 대형 씬 드로우콜 한계 | **컴퓨트 셰이더**, 가상 그림자 맵(데스크톱 0.1ms / 모바일 1ms), **TSL 단일 코드베이스**(WGSL/GLSL 동시 출력), `koreauni-gta` 스트리밍 | 오픈월드·군중·파티클·포스트FX = WebGPU |
| **핵심 주의점** | iOS Safari **~300MB VRAM**에서 예고 없이 탭 강제 종료 → KTX2 + FXAA + `pixelRatio ≤ 1.5` 필수 | 공식 `experimental` 상태, WebGL2 폴백 경로에서 오브젝트 소실 버그(`Capybara` 사례) 별도 QA 필수 | WebGPU 선택 시 반드시 WebGL2 폴백 QA 병행 |

- **추천 1순위 규칙:**
  - 포털 배포(Poki/CrazyGames)·모바일 링크 바이럴·빠른 진입 최우선 → **`threejs-webgl`**
  - 데스크톱 중심 3D 오픈월드·컴퓨트 셰이더·대규모 인스턴싱·차세대 비주얼 → **`threejs-webgpu`**

### 1-B. 전체 11대 타깃 엔진 비교 (웹 · 포털 · 미니앱 · 스토리 · UGC · 네이티브)

| 타깃 프로파일 | 장점 (강한 곳) | 단점 (약한 곳 / 주의) | 비용 · 라이선스 | 추천 상황 |
|---|---|---|---|---|
| **`threejs-webgl`** | 설치 없이 URL 즉시 실행, 99%+ 호환, iPhone 0.5~3.3초 진입, 번들 1~5MB, AI 코딩/Playwright CI 최강 | iOS ~300MB VRAM 제한, 컴퓨트 셰이더 불가, 에디터 없이 코드로 구조 관리 필요 | **MIT (무료)** | 웹 포털(Poki/CrazyGames), 모바일 웹 바이럴, 가벼운 3D/2.5D |
| **`threejs-webgpu`** | URL 즉시 실행, TSL 단일 셰이더 + 컴퓨트 셰이더, 대규모 인스턴싱·오픈월드, AI 코딩 최강 | 지원율 85~90%, iPhone 첫 프레임 6.9~13.5초, `experimental`·폴백 QA 필수 | **MIT (무료)** | 데스크톱 3D 웹 오픈월드, 고급 셰이더/VFX, Electron 패키징 |
| **`phaser4`** | **2D 웹 전용** Beam WebGL 단일 드로우콜(`Sprite/TilemapGPULayer`), 2D 물리·타일맵·오디오 내장, Poki ≤5MB | 3D 조명·WebGPU 미채택, 스프라이트 아틀라스(≤2048px) 미패킹 시 iOS VRAM 급증 | **MIT (무료)** | 2D 웹·포털 플랫포머, 로그라이크, 탑다운 아케이드 |
| **`defold`** | **HTML5 코어 1~2MB대**(Unity/Godot 대비 압도적 초경량), 씬 에디터 + `bob.jar` CLI CI + Poki/CrazyGames SDK | 고급 3D PBR/대규모 오픈월드 한계, Lua 정적 타입 약함(Teal 권장), OSI MIT는 아님(무료 소스 공개) | **무료 · 로열티 0%** | 초경량 HTML5 포털 + iOS/Android/Switch 동시 출시 씬 에디터 게임 |
| **`cocos-creator`** | **위챗·틱톡·라인·카카오·텔레그램 미니앱** 원클릭 빌드 & ≤4MB 메인+서브패키지 업계 표준, TypeScript 기반 | WebView RAM(≤300MB)·원격 에셋 번들 분리 필수, 서구권 콘솔/AAA 3D 생태계 약함 | **무료 (엔진 오픈소스)** | 메신저 미니앱·인스턴트 게임·아시아 모바일 웹 |
| **`renpy`** | **100% 텍스트(`.rpy`)+Python 3**로 AI 제작 성공률 최상, 롤백·세이브·다국어 내장, Steam/모바일/웹 | 실시간 액션·물리·3D 부적합, 가변 상태는 반드시 `default` 선언 필요 | **MIT (무료)** | 비주얼 노벨, 추리, 연애 시뮬레이션, 인터랙티브 스토리 |
| **`roblox`** | **내장 추천 트래픽 + 무료 자동 스케일링 멀티플레이** + Server Authority + Studio MCP(34툴) + Git/Rojo/Lune CI | 커스텀 셰이더 불가, 단일 MeshPart **20,000 tris**·4본 제한, 모바일 RAM 600~800MB 상한, 플랫폼 종속 | 플랫폼 수수료 30% + DevEx | 멀티플레이 배틀그라운드·타이쿤·오비·소셜 라이브 서비스 |
| **`uefn`** | **포트나이트 내장 트래픽 + 무료 글로벌 크로스플레이 + UE5급 비주얼**, 강타입 동시성 언어 Verse | **아일랜드 메모리 100,000 유닛 하드 캡**, 커스텀 C++/외부 HTTP 불가, 오픈 CLI·AI 자동화 제한적 | 크리에이터 참여 페이아웃 | 고품질 3D 슈터·액션·파티 UGC 아일랜드 (Roblox와 비교 선택) |
| **`godot4`** | **로열티 0% MIT**, Jolt 물리 내장(4.4+), 텍스트 `.tscn`으로 Git·AI 친화, `--headless` Docker CI 최강 | C# 웹 내보내기 불가, 웹 빌드 중앙값 ~31.4MB(포털 불리), 콘솔 포팅 서드파티 필요 | **MIT (영구 0%)** | Steam/PC/모바일 인디 게임, 오픈소스 철학, AI 자동화 CI |
| **`unity6`** | **모바일 앱스토어·광고/인앱결제 SDK·콘솔 인증·에셋스토어 1순위**, 성숙한 URP/HDRP, Unity-MCP/CLI 1.0 | **웹 배포 불리**(20~40MB+, iOS Safari OOM 심각, CrazyGames iOS 기본 비활성), 헤드리스 CI 플로팅 라이선스·시트 티어, 왼손(LH) 좌표계 | 매출/시트 티어 (런타임 수수료 철회) | **모바일 앱스토어 수익화(광고/IAP), 콘솔 동시 출시, 팀 프로젝트** |
| **`unreal5`** | **Nanite + Lumen + World Partition** 포토리얼리스틱 그래픽 최강, MetaSounds, Gauntlet QA | 무거운 C++/바이너리 `.uasset`(AI 단독 반복 느림), 웹 50~568MB 실험 단계, 1cm LH `+Z` Up 좌표계 | 매출 $1M 이하 0%, 초과분 **5% 로열티** | 포토리얼리스틱 AA/AAA PC·콘솔 시네마틱 게임 |

> **Unity 6 포지션 요약 (오해 금지):**
> - **Unity 6가 여전히 1순위인 곳:** ① iOS/Android 네이티브 앱스토어 출시 ② AdMob/AppLovin/Unity Ads·인앱결제(IAP)·Firebase 등 상용 수익화 SDK 통합 ③ Nintendo Switch / PS5 / Xbox 콘솔 인증 파이프라인 ④ 방대한 에셋스토어와 검증된 팀 협업.
> - **Unity 6가 불리한 곳:** ① 초경량 웹 포털/모바일 브라우저 배포(20~40MB+ 번들, iOS Safari ~300MB VRAM OOM) ② 무료 오픈소스 헤드리스 Docker CI 중심 AI 에이전트 루프.

---

## 선택지 2. 차원 & 아트 스타일 (2D / 2.5D / Stylized 3D / Realistic 3D)

비개발자가 가장 자주 과소평가하는 축이 **아트 스타일의 제작 비용**입니다. 3D라도 스타일라이즈드(로우폴리/셀셰이딩)와 포토리얼리스틱은 작업량이 10배 이상 차이 납니다.

| 선택지 | 시각적 느낌 | 추천 스택 | 장점 | 단점 / 리스크 | 1인·AI 제작 추천도 |
|---|---|---|---|---|---|
| **2D** | 픽셀아트, 벡터, 손그림, 탑다운/사이드뷰 | Phaser 4, PixiJS v8, Godot 4 (2D) | 제작 속도 빠름, 용량 초경량, 저사양 기기 호환 | 3D 입체 탐색감 제한. 방향과 동작이 많으면 스프라이트 작업이 급증 | ★★★★★ (애니메이션 상태가 적을 때 가장 빠름) |
| **2.5D** | 아이소메트릭, HD-2D, 3D 배경 + 고정/좁은 FOV | Three.js(좁은 FOV/Ortho), PixiJS v8, Godot 4 | 3D 조명·깊이감과 2D의 명확한 조작성·가독성 동시 확보 | 정렬(Z-sorting)·카메라 가림(Occlusion) 처리 설계 필요. 스프라이트 시트는 프레임마다 비율이 흔들릴 수 있음 | ★★★★★ (가성비 좋음) |
| **Stylized 3D** *(권장 1순위)* | 로우폴리, 셀셰이딩, Zelda/Roblox/인디 감성 | Three.js WebGPU/WebGL, Godot 4, Roblox, Unity 6 | AI 3D + 프로시저럴 혼합 시 품질 일관성 유지 쉬움, 저용량·60fps 유리 | 아트 디렉션(색상 팔레트·비율)이 무너지면 조잡해 보임 | ★★★★★ (3D 기본 추천) |
| **Realistic 3D** | 실사 PBR, 정교한 피부/머리카락/광원 | Unreal 5 (Nanite/Lumen), Unity 6 HDRP | 시각적 임팩트 최강, AAA급 홍보력 | 텍스처/메시 용량 폭발, 언캐니 밸리, 웹/모바일 구동 매우 어려움 | ★★☆☆☆ (팀·PC/콘솔 전용) |

움직임이 많은 2D·2.5D 전투는 직접 그린 시트와 리깅한 3D 모델에서 구운 시트의 비용을 비교하세요. [Reference 03](./03-modeling-hybrid-pipeline.ko.md)에 전투 스프라이트로 한 달 넘게 고생한 사례와 Blender로 8방향 시트를 자동화한 사례가 있습니다.

---

## 선택지 3. 모델링 전략 (5대 정식 백엔드 비교 & 라이선스 방화벽)

출시 웹게임 13종을 내부에서 분석한 결과 AI 3D 원본 GLB를 그대로 쓴 사례는 극소수였고, **13개 중 9개가 Blender 정제**를 거쳤습니다(예: 동일 상자 생성 시 Tripo 146만 tris, Rodin 50만 tris / 16,939개 미용접 조각). 이 수치는 독립 재현하지 않은 내부 측정입니다.

MAGA는 로컬 GPU 유무와 예산에 맞춰 **`openmodeling`**, **`Tripo API`**, **`Meshy API`**, **순수 프로시저럴**, **수동/스토어**를 동등한 1급 선택지로 제공합니다(`maga choices --topic modeling`):

| 전략 (`--modeling`) | 로컬 GPU 유무 | API 비용 | 자동 패킹 | 후처리 필요성 | 장점 / 주의 | 추천 기준 |
|---|---|---|---|---|---|---|
| **`procedural`** | **불필요** | **0원** | 경량 코드·치수 JSON 직접 빌드 | 최소 (Meshopt/KTX2 선택) | 초경량(KB~수MB), 치수·충돌체 100% 일치 / 유기적 캐릭터 조형 한계 | 지형·건축·실내·로우폴리·Poki ≤5MB 초경량 포털 |
| **`hybrid-openmodeling`** *(24GB+ GPU 보유 시)* | Microsoft 공식 TRELLIS.2 저장소 기준 **NVIDIA VRAM 24GB 이상, Linux에서 테스트됨**. 저사양·다른 OS 이식판은 커뮤니티 작업이므로 직접 검증 필요 | **0원** (로컬 오픈가중치) | **내장** (TRELLIS.2 MIT + SkinTokens + 자동 LOD/KTX2/Meshopt) | 배치 파이프라인 자동 처리 후 사람이 확인 | API 비용 0원, MIT 모델, 대량 배치 자동화 / 하드웨어·설치 필요 | 조건에 맞는 GPU가 있고 에셋이 많이 필요할 때 (`--modeling hybrid` 호환) |
| **`hybrid-tripo`** *(GPU 없는 환경 권장)* | **불필요** (클라우드 API) | **유료** (`TRIPO_API_KEY`) | 어댑터 연동 (`adapters/tripo-meshy.md`) | **필수** (weld/decimate/LOD/xatlas/KTX2/Meshopt) | 로컬 GPU 없이 빠른 생성, 실전 채택 최다 / 원본 과폴리곤(최대 146만 tris) 방어 필수 | GPU 없이 빠르게 유기적 캐릭터·프롭 생성 |
| **`hybrid-meshy`** *(GPU 없는 환경·빠른 리깅)* | **불필요** (클라우드 API) | **유료** (`MESHY_API_KEY`) | 어댑터 연동 (`adapters/tripo-meshy.md`) | **필수** (weld/decimate/LOD/xatlas/KTX2/Meshopt) | 로컬 GPU 없이 빠른 생성·텍스처링·자동 리깅 / UV·4본·LOD 후처리 필수 | GPU 없이 캐릭터 생성·리깅 반복 속도가 중요할 때 |
| **`manual-store`** | **불필요** | **0원(CC0·CC-BY·Fab Standard) ~ 에셋 구매비** | 수동 / `gltf-transform` 패킹 | 포맷 변환(USD/FBX→GLB)·경량화·4본/LOD 검수 | 0→100 맨땅 제작 없이 아트 일관성·토폴로지·리깅 확보 / 출처 표기·엔진 종속 확인 필수 | **NVIDIA SimReady**(OpenUSD CC-BY-4.0), **Epic Fab·Quixel Megascans**(Fab Standard 멀티엔진), **Poly Haven·ambientCG·Kenney·KayKit·Quaternius**(CC0), **Mixamo**, Blender |

- **0→100 맨땅 제작 대신 무료 검증 라이브러리부터 재사용:** 일반 프롭·PBR 재질·HDRI·기본 모션·효과음은 검증된 무료 라이브러리를 먼저 쓰고, 직접 제작·AI 공수는 게임의 핵심 20%(히어로 실루엣·상징 프롭·세계관 HUD)에 집중하세요. **엔진 종속 약관**을 꼭 구분합니다: **Fab Standard License**(Quixel Megascans·격주 무료 배포 포함)는 엔진 무관이지만, 구형 **Epic Content License**(*Paragon*·*Lyra* 등)는 Unreal 전용인 경우가 많고 **Unity Companion License**(*Starter Assets*)는 Unity 전용입니다. 전체 목록과 4단계 통일 체크리스트는 [Reference 03의 2절](./03-modeling-hybrid-pipeline.ko.md#2-0100-맨땅-제작-금지-무료-공식오픈-에셋-라이브러리-먼저-재사용)을 참고하세요.

- **호환성 안내:** 기존 `--modeling hybrid` 입력은 자동으로 `hybrid-openmodeling`으로 매핑되어 기존 스크립트가 깨지지 않습니다.
- **에셋 역할에 맞추기:** 정적 프롭은 AI 후보, 모듈과 콜라이더는 프로시저럴 코드, 히어로 캐릭터는 검증된 리깅 베이스와 변형 테스트로 시작합니다. 전체 역할표는 [Reference 03](./03-modeling-hybrid-pipeline.ko.md)에 있습니다.
- **미후처리 원본 차단:** `maga lint --ship`은 출하되는 모든 AI 3D 메시에 `"postprocessed": true`를 요구하며, 없으면 **`RAW_AI_MESH_UNPROCESSED` (CRITICAL)**로 차단합니다. 절차는 `adapters/tripo-meshy.md`를 참고하세요.
- **다각도 레퍼런스 → 투명 배경 4면 i2i 턴어라운드 (`--multiview`):** 캐릭터·랜드마크·히어로 에셋은 단일 이미지 대신 `source_photos/` 수집 → `transparentBackground: true` 90도 4면(`front.png`, `left.png`, `right.png`, `back.png`) 동일 스케일·균일 조명·중립 A-포즈 생성 → `openmodeling` / `tripo` / `meshy` 멀티뷰 투입을 권장합니다 (`references/09-multiview-reference-pipeline.md`, `adapters/multiview-i2i.md`).

### 플레이어와 개발자는 AI 에셋을 어떻게 보는가

설문마다 대상, 날짜, 질문이 다르므로 따로 봅니다.

| 조사 | 결과 |
|---|---|
| [GDC, 2025-01-21](https://gdconf.com/article/gdc-2025-state-of-the-game-industry-devs-weigh-in-on-layoffs-ai-and-more/), 개발자 | 부정 30% |
| [GDC, 2026-01-29](https://gdconf.com/article/gdc-2026-state-of-the-game-industry-reveals-impact-of-layoffs-generative-ai-and-more/), 업계 종사자 | 부정 52% |
| [GDC, 2026년 11월](https://gdconf.com/state-of-the-game-industry-november-2026/), 업계 종사자 | 부정 55%, 업무 사용 40% |
| [Quantic Foundry, 2025-12-18](https://quanticfoundry.com/2025/12/18/gen-ai/), 자발 참여 게이머 1,799명 | 부정 85% |
| [SurveyMonkey, 2026-11-19](https://www.surveymonkey.com/curiosity/ask-the-market-gamers-and-ai/), 미국·영국 게이머 885명 | 약 10명 중 4명이 플레이할 마음이 줄어든다고 응답 |
| [Bazzaz·Cooper, CHI PLAY 2026](https://hcirxiv.org/2026.pacm-chiplay.71/), Steam 리뷰 508,192건 | AI를 고지한 게임의 추천률이 절차적 생성 게임보다 낮음. 연관 관계일 뿐 원인은 아님 |

의견은 갈립니다. 재미있고 통일감 있는 게임이면 AI 도움을 받아들이는 사람도 있고, 눈에 보이는 AI 아트를 모두 거부하는 사람도 있습니다. **재미있으면 반발이 없다고 절대 약속하지 않습니다.** 캡슐, 대표 이미지, UI는 사람이 방향을 잡고 AI 사용은 정직하게 알립니다.

### 라이선스 방화벽 (MAGA 린터 자동 차단 목록)

MAGA의 `opengame_lint.py`는 아래 모델을 상업 프로젝트에서 **CRITICAL 자동 차단**합니다:

| 차단 대상 | 라이선스 문제 (차단 이유) | MAGA 대체 추천 |
|---|---|---|
| **Tencent Hunyuan3D** (`2.0/2.1/2.5/3.0`) | 2.0·2.1 라이선스가 출력물을 포함해 **대한민국(KR), EU, UK를 명시적으로 제외**. 2.5·3.0은 약관을 확인할 때까지 차단 유지 | **Microsoft TRELLIS.2 (4B, MIT)** — 지역 제한 없는 상업 1순위 |
| **Roblox Cube 3D** (`v0.5`, `cubepart`) | **`CUBE3D Research-Only RAIL-MS`** — 학술·연구 전용으로 상업 번들링·에셋 출하 불가 | 프로시저럴(`Manifold`/`bpy`) 또는 **TRELLIS.2(MIT)** / 상용 API(Tripo·Meshy) |
| **TripoSG 내부 FlashVDM 파생 코드** | 루트 MIT이나 내부 `triposg/` FlashVDM 파생부에 Tencent 제한 라이선스 혼재 위험 | 감사·분리 전 차단 → **TRELLIS.2(MIT)** 권장 |

---

## 선택지 4. 월드 생성 방식 (`--world-source` — 가상 맵 vs PCG vs 실제 지도 OSM+DEM)

게임을 가상 세계로 만들지, 절차적 던전으로 만들지, **실제 지도(OpenStreetMap + 고도 DEM)** 위에 세울지를 명확히 분기합니다(`maga choices --topic world`):

| 선택지 (`--world-source`) | 생성 방식 | 장점 | 단점 / 필수 가드 | 추천 장르 & 사례 |
|---|---|---|---|---|
| **`fictional-handcrafted`** *(기본값)* | 가상 맵 수동/템플릿 제작 | 기승전결 페이싱·시선 유도 100% 통제, 소규모/초경량 번들 | 광활한 도시 스케일 수동 배치 시 공수 급증 | 메트로배니아, 허브 RPG, 스테이지 아케이드, 비주얼 노벨 |
| **`fictional-pcg`** | 절차적 생성 (WFC / BSP / Mission-Space Graph) | 시드 기반 무한 리플레이성, 맵 제작 비용 최소화 | 모듈 다양성 확보 + Mission-Space 소프트락 검증 필수 | 로그라이크, 던전 크롤러, 무한 서바이벌 |
| **`realworld-osm`** *(실존 오픈월드 권장)* | **실제 지도(OpenStreetMap + 고도 DEM/TerrainGrid)** 기반 월드 생성 | 실존 도로·보도·건물 footprint·POI를 1:1 미터 스케일로 자동 추출, 강력한 현실감·로컬 바이럴 | **4m 높이장 대각선 일치**, `slopes.json` 경사 평탄화(`<=12%`), 보도 13cm 오프셋 레이캐스트, 건물 차도 침범 0건 & 도로 요철 `<1cm` 자동 감사 + Stage 5 스트리밍 최적화 필수 | 실존 상권·캠퍼스·도시 오픈월드 GTA식, 드라이빙·배달 시뮬레이션 (`koreauni-gta` 실전 방식) |

> 상세 파이프라인 및 Overpass/OSM 로컬 미터 투영 규격: `references/10-realworld-osm-map-pipeline.md`, `adapters/realworld-osm.md`.

---

## 선택지 5. 장르 · 핵심 재미 모드 · 스토리 ↔ 맵 토폴로지

### 5-A. 장르 & 스토리 ↔ 맵 토폴로지

장르에 따라 **맵 연결 구조(Space Graph)**와 **퀘스트/서사 구조(Mission Graph)**가 함께 결정되어야 소프트락(진행 불가) 없이 재미가 살아납니다.

| 장르 | 맵 토폴로지 | 내러티브 / 진행 구조 | 제작 스코프 | 추천 프로파일 |
|---|---|---|---|---|
| **오픈월드 GTA식 (`open-world-action`)** | `open_world_landmark` (128m 청크 스트리밍 + BotW 시선 유도 랜드마크) | 2-Layer: Quest DAG + Facts DB + Rule DB | 큼 (청크·스트리밍·폴백 필수) | `threejs-webgpu`, `unreal5`, `unity6` |
| **액션 RPG (`action-rpg`)** | `hub_and_spoke` (안전 허브 마을 ↔ 분기 던전/필드) | 2-Layer: Quest DAG + Ink/Yarn Spinner 분기 대화 | 중~큼 | `godot4`, `unity6`, `threejs-webgpu` |
| **메트로배니아 (`metroidvania`)** | `metroidvania` (능력 게이트 순환 루프 + 숏컷 해금) | Ability-Gate DAG + 환경 스토리텔링 | 중 | `phaser4`, `defold`, `godot4` |
| **로그라이크 (`roguelike`)** | `pcg_mission_space` (시드 기반 절차적 방 연결) | Seeded Run DAG + Hades식 우선순위 대사 큐 | 소~중 (리플레이성 최상) | `phaser4`, `defold`, `threejs-webgl`, `godot4`, `unity6` |
| **서바이벌 (`survival`)** | `open_world_landmark` (자원 구역 + 거점 + 위험권) | World State Facts + RimWorld식 AI Storyteller | 중~큼 | `threejs-webgpu`, `godot4`, `unity6` |
| **시뮬레이션 / 타이쿤 (`simulation` / `tycoon`)** | `hub_and_spoke` (경제 확장 구역) | Event Queue + 경제 해금 그래프 + Systemic Facts | 소~중 | `phaser4`, `cocos-creator`, `roblox`, `godot4` |
| **비주얼 노벨 · 스토리 (`visual-novel`)** | `hub_and_spoke` (장면 분기 그래프 + 영속 Facts) | Quest DAG + Ren'Py 8 (`.rpy`) + Rollback-Safe Facts | 소~중 | **`renpy`** |
| **UGC 소셜 · 배틀그라운드 (`battlegrounds` / `obby`)** | `open_world_landmark` (아레나) / `linear` (기승전결 오비) | 전투 프레임 데이터 IR / 체크포인트 DAG + 시즌 리텐션 | 소~중 (멀티플레이 내장) | **`roblox`**, **`uefn`** |

### 5-B. 핵심 재미 구조 (`--fun-mode`) — 시나리오형 vs 바이럴 메커닉형 & 아이디어 즉시 구현 킷

> 상세 구현 레시피·프리미티브·멀티플레이 스케일링: [Reference 13](./13-viral-fun-and-idea-to-playable.ko.md), 연구 근거: [Reference 16](./16-science-of-fun-and-player-psychology.ko.md), 터미널: `maga choices --topic fun`.

- **`viral-mechanic` (비서사 · 바이럴 메커닉 우선 — 참격두부 · 메챠 카멜레온 · PEAK · 사과게임류):**
  - **공식:** `"너는 X이고, Y를 하며(1~2입력), 실수하면 Z가 눈에 보이게 변한다."`
  - **즉시 구현 순서 (Toy-First):** 메뉴·스토리·고급 3D보다 먼저 순수 60Hz `step(state, input)` + 도형 그레이박스 + 촉각 프리미티브(2D/3D 절단 · 표면 페인팅/위장 · 무게/래그돌 스프링) + 히트스톱/SFX 1개 + 1초 미만 즉시 재도전 + 결과 공유 카드/일일 시드/URL 고스트(`starter/src/runtime/viralLoop.ts`)를 먼저 띄웁니다.
  - **Quest DAG 강제 해제:** `narrative/quest-graph.json`을 `mode: "mechanics-only"`로 두고, 대신 Gate F가 `design/fun-spec.json`(무음 10초 훅, 10~20초 에스컬레이션, ≤2초 재도전, 공유 결과 문구)을 검증합니다.
- **`narrative-quest` (시나리오 · Quest DAG 중심):** 비주얼 노벨(`renpy`), *D1AL-ogue*류 대화 퍼즐, 스토리 RPG.
- **`hybrid`:** 30초 촉각 마이크로 루프 + 중장기 Quest DAG/맵 진행 (오픈월드, 액션 RPG, 메트로배니아, 서바이벌).

---

## 선택지 6. 물리 · 최적화 단계(`Stage 5`) · 타격감 · 안전 가드레일

### 6-A. 물리 엔진 선택 (경량 BVH vs 강체 물리)

| 물리 전략 | 대표 구현 | 장점 | 단점 | 추천 장르 |
|---|---|---|---|---|
| **BVH 경량 (`light`)** | `three-mesh-bvh` + 커스텀 캡슐/AABB | 번들 초경량, JS/TS 디버깅 쉬움, 60fps·모바일 안정 | 복잡한 차량·래그돌·적층 강체 물리 불가 | 아케이드, 플랫포머, 메트로배니아, 로그라이크, 포털 웹게임 |
| **강체 물리 (`medium` / `heavy`)** | **Rapier3D WASM** (Web Worker), **Jolt Physics** (Godot 4.4+), **PhysX 5** (Unity), **Chaos** (UE5) | 사실적인 충돌·차량·투사체·파괴·캐릭터 컨트롤러 | WASM 용량·메모리 관리, 웹 iOS `http://` JIT 비활성 주의(`https://` 필수) | 오픈월드 GTA식, FPS, 서바이벌, 액션 RPG |
| **서버 권위 물리 (`roblox`)** | Roblox Physics + `Workspace.AuthorityMode = Server` + Spatial Query (`.Touched` 금지) | 스피드핵/텔레포트/데미지 조작 원천 차단 + 자동 예측/롤백 | 클라이언트 로컬 예측과 서버 검증 경계 분리 필수 | 모든 Roblox 멀티플레이 게임 |

### 6-B. MAGA 기본 내장 타격감 & 안전 가드레일

유저가 별도 요구하지 않아도 `maga init --with-starter`가 아래 가드레일을 기본 탑재합니다:

1. **60Hz 고정 타임스텝 (`FIXED_DT = 1/60`) + `dt <= 0.1s` 클램프:** 탭 전환·프레임 드랍 시 벽 뚫기(터널링) 및 속도 폭주 방지.
2. **코요테 타임(80~150ms) + 입력 버퍼(65~130ms) + 동시 피드백:** 히트스톱(35~150ms), Trauma² 카메라 셰이크, `latencyHint: 'interactive'` Web Audio 지연 초기화(첫 사용자 제스처 시 `resume()`).
3. **공간 엣지케이스 3종 (`kill_plane`, `boundary_wall`, `unstuck_rescue`):** 맵 밖 낙하·끼임 발생 시 마지막 안전 접지 좌표로 자동/수동(`R`) 복구.
4. **상태 & 경제 안전장치:** `save_atomicity`(원자적 저장), `input_debounce`(연타 중복 소비 방지), Quest DAG 소프트락·사이클·필수 NPC 보호 자동 린트.
5. **Roblox 전용 필수 5종:** `server_authority`, `datastore_session_lock`(ProfileStore), `process_receipt_idempotency`(이중 지급/증발 차단), `remote_rate_limit`, `streaming_enabled`.
6. **전용 최적화 단계 (`Stage 5: Production Optimization & Runtime QA` — `maga choices --topic optimization`):**
   - `128m` 청크 스트리밍 + 속도 선행 예측(`1.6s`/`36m`) + `Arrival` 원자적 스왑(공중 간판/창문 0건)
   - `3.5ms/프레임` 셰이더 컴파일 분할(`NEW_AT_ONCE=2`, 큐 `12`, 재질 수명 캐시 유지)
   - `4MB/프레임` GPU 업로드 상한 + `spare()` CPU 버퍼 해제(JS 힙 3.3GB→1.5GB 절감 패턴)
   - 2계층 군중(포즈 텍스처 1드로우콜 `InstancedMesh` ↔ `28m` 승격/`31m` 강등 3D 리깅 NPC) + 2단 프롭 LOD(`14~20m`/`85~135m`) + 차량 재질 통합
   - 200프레임 제로-할당 게이트 + Playwright WebGPU/WebGL 자동 QA 하네스 (`references/11-production-optimization-stage.md`).

---

## 선택지 7. 오디오(BGM·SFX·보이스) & 이미지(`i2i`)·영상(`i2v`) — 최신 모델 검색 & 오픈 디스커버리

> **지침서 원칙 (버전명·실행 경로 고정 금지):** AI 음악·TTS·이미지·영상 모델은 매우 빠르게 바뀝니다. 구버전 모델명을 섞어 쓰지 않도록 **항상 실행 시점에 각 계열의 가장 최신 모델과 최신 오픈소스(GitHub/HuggingFace)·상용 약관을 직접 검색해 선택**하고, MAGA는 **라이선스·매출 한도·기술 품질 가드레일(Gate E / Gate 5-A)**만 결정론적으로 검증합니다. 상세: `references/09-multiview-reference-pipeline.md`, `references/12-audio-music-and-video-pipeline.md`.

### 7-A. 배경음악(BGM) · 효과음(SFX) · 캐릭터 보이스(TTS)
- **`procedural-audio` (AI 직접 작곡 · 코드 DSP, 0원):** `koreauni-gta`처럼 AI가 코드로 직접 작곡·합성하고 `LUFS`/`seam`/스펙트로그램 PNG로 자동 QA(초경량 포털·적응형 BGM·폴백 최적). *(※ `Strudel` AGPL-3.0 런타임 임베딩 주의)*
- **`hybrid-varco` (NC AI VARCO Sound, 유료 플랜):** 텍스트/이미지/영상 → **멀티트랙 분리** BGM·SFX·앰비언스 + 게임 엔진 플러그인 + 유료 플랜 영구 상업권 *(무료 티어 상업 불가)*.
- **`local-acestep` (로컬 무료 오픈소스 BGM):** **ACE-Step** (MIT) 등 최신 로컬 오픈소스 BGM + 프로시저럴/VARCO SFX.
- **`cloud-audio-api` (GPU 없는 환경):** **Suno**(유료 플랜 BGM), **ElevenLabs**(SFX·보이스), **Fish Audio**, **Grok TTS** 등 각 계열 최신 모델 *(무료 티어·비상업 서비스 출하 금지)*.
- **`open-discovery` (최신 오픈소스 직접 탐색):** 실행 시점 최신 오픈소스 BGM·SFX·TTS(예: Qwen-TTS·CosyVoice·Fish Audio 오픈 가중치·Kokoro 계열 등)를 직접 검색해 라이선스 확인 후 채택. **대사는 지연과 비용을 줄이기 위해 사전 렌더링(`.ogg`)을 권장합니다.** 생성한 음성이 게임에 들어가면 스토어의 사전 생성 콘텐츠 고지를 작성합니다.
- **`manual-daw-cc0`:** **Sonniss GDC** 로열티 프리 번들, Kenney·OpenGameArt·Freesound(**CC0/CC-BY만 선별**, CC-BY-NC 제외), DAW, FMOD/Wwise.

### 7-B. 이미지(`i2i`) · 영상(`i2v`) · 컷신 · 트레일러 — 기존 이미지 기반 우선
- **이미지에서 시작하기:** 실물 사진, 승인된 컨셉 이미지, 게임 스크린샷을 `i2i` / `i2v` 입력으로 쓰면 텍스트만 쓸 때(`t2i`/`t2v`)보다 실루엣과 색을 유지하기 쉽습니다. 프레임마다 비율, 피벗, 장비, 화풍을 따로 확인합니다.
- **이미지 · 영상 계열 선택지 *(버전명·실행 경로 고정 금지, 항상 가장 최신 모델 검색 후 사용)*:**
  - **Higgsfield (힉스필드):** 기존 이미지 기반 `i2i` 스타일 일관성 & 시네마틱 카메라 워크 `i2v`
  - **ChatGPT 이미지 (OpenAI 최신 모델):** 네이티브 투명 PNG + 다중 레퍼런스 `i2i`
  - **Grok ImageGen (xAI 최신 모델):** 빠른 실사/스타일 대안 `i2i`/`i2v`
  - **Google Flow / Nano Banana (Google 최신 모델):** 실물 질감·한국어 디테일 보존 및 `i2i`→`i2v` 연계
  - **중국 이미지·영상 모델들:** **Seedream / Seedance**, **Kling**, **Qwen-Image**, **Hailuo / Vidu** 등 최신 모델
  - **오픈소스 모델들 (예시 + 실행 시점 검색 추천):** **FLUX 계열**, **Qwen-Image 계열**, **Wan 계열** 등 + 실행 시점 GitHub/HuggingFace 최신 모델 검색 채택
- **인게임 컷신 & 트레일러:** 게임 내 컷신은 **`in-engine-cinematic`**(0MB 추가)이 1순위, Steam 트레일러는 **`procedural-video`**(Remotion + 엔진 60fps 캡처 + FFmpeg H.264) 베이스에 **`ai-video-hybrid`** `i2v` 클립을 짧은 인서트로 결합합니다. *(포털 ≤4~5MB 초기 번들 인라인 MP4 금지)*
- **고지:** 플레이어가 보거나 듣는 AI 이미지, 음성, 메시, 영상은 스토어의 최신 규정에 맞게 알립니다. [Reference 03의 5절](./03-modeling-hybrid-pipeline.ko.md#5-스토어-고지)을 참고하세요.

---

## 다음 단계 (확정 후 실행)

7대 선택지를 유저와 확정한 뒤, 아래 순서로 프로젝트를 생성·검증합니다:

```bash
# 1. 로컬 환경 도구 점검
maga doctor

# 2. 선택지 표 확인 (WebGL vs WebGPU, 5대 모델링, 다각도 i2i, 실제 지도 OSM, 최적화 단계)
maga choices --topic web
maga choices --topic modeling
maga choices --topic world
maga choices --topic multiview
maga choices --topic optimization

# 3. 추천 스택 및 트레이드오프 확인 (예: 실제 지도 OSM + 4면 투명 i2i 오픈월드)
maga route --genre open-world-action --dimension 3d --target web --modeling hybrid-openmodeling --world-source realworld-osm --multiview

# 4. 설계 IR + 실행 가능한 스타터 + 최적화 런타임 모듈 스캐폴딩 생성
maga init ./my-game --profile threejs-webgpu --name "Neon Courier" --genre open-world-action --modeling hybrid-openmodeling --world-source realworld-osm --multiview --with-starter

# 5. 초안은 lint, 출시 빌드는 verify와 lint
maga lint --project ./my-game
maga verify --project ./my-game --ship
maga lint --project ./my-game --ship
```

통과는 알려진 결함이 없다는 뜻입니다. 보기 좋은지, 재미있는지는 사람이 판단합니다.
