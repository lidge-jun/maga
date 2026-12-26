---
name: opengame
description: End-to-end open-source AI game production orchestrator combining explicit user decision matrices (WebGL vs WebGPU, Phaser 4, Defold, Cocos Creator, Ren'Py, Roblox, UEFN, Godot 4, Unity 6, Unreal 5), local toolchain doctor, hybrid procedural+AI 3D asset pipelines, runnable target-specific starter scaffolding, coordinate/geometry/rigging/game-feel standards, narrative DAG + map topology binding, and deterministic pre-ship linting.
---

# OpenGame Agent Skill — Route-First Entry, Choice Matrix & Production Gates

## Entry Routing (Skip Ceremony When Context Is Already Clear)

1. **Existing OpenGame project (`opengame.json` exists) — Defect-First Patch Loop (`references/15-patch-polish-and-world-integrity.md`):**
   - Do NOT restart Step 0. Read `opengame.json`, `design/design-direction.md`, and run `opengame lint --project .` (or `--ship` before release).
   - **OpenGame House Policy (Anti-Sprawl):** Every patch declares ONE `patchType` (`HOTFIX | STABILITY | POLISH | SUBTRACT | REWORK | CONTENT`). While any P0 (crash, stuck/clipping, vertical datum cliff) or P1 (broken locomotion, torn face, readability failure) defect is open, **`CONTENT` patches and ungrounded decorative prop additions are locked** — idle workers fix defects or stop. Never fill space "because it feels empty"; story/mission expansion is welcomed once P0/P1 are clean, and real-world OSM props require `sourceGrade` (`verified`/`inferred`, never `invented`).
   - **Human Visual Sign-Off & Primitive Greybox Rule (`references/14`, `references/15`):** Agents may NEVER self-approve humanoid locomotion or face quality; record `humanVisualSignOff: "pending"` from `opengame verify` and bind human approval to contact-sheet PNG SHA-256 in `qa/visual-signoff.json` (`QA_EVIDENCE_MISMATCH`). Assembled primitive shapes (`Sphere`/`Box`/`Cylinder`/`Cone`) are strictly for greybox prototyping — never ship them as final character/city visuals (`PRIMITIVE_ASSEMBLY_SHIP_BLOCKED`); use a cohesive `i2i` sprite chain + transparent PNG for 2D/2.5D or proper authored/processed 3D meshes + leaf-card/clump foliage.
2. **Concrete 1-line playable idea (e.g. "build a quick slice/dodge/hide-and-seek toy now"):** Fast-track straight to a playable vertical slice (`--fun-mode viral-mechanic` + `design/design-direction.md` + 60Hz pure core + instant retry) with sensible defaults (`threejs-webgl` or `phaser4`, `procedural`, `procedural-audio`), stating assumptions in 2 lines instead of blocking the user behind a 7-question wall.
3. **Open-ended or multi-axis new game request:** Run **Step 0 (7-Axis Choice Matrix)** below using `opengame choices` before writing code so the user confirms engine, dimension, modeling, world source, fun mode, physics/optimization, and audio/video tradeoffs.

> **만들기 전 필수 금지 목록 — JS/HTML 게임 UI ≠ 웹앱 버튼 (모든 진입 경로 공통):**
> JS/HTML/CSS로 웹 게임을 만들더라도 **웹앱·SaaS 컴포넌트(외곽 흰 둥근 모달 박스, 알약 상태 배지 `TIME UP`, 상단 가로 세그먼트 툴바 `소리 | 흔들림 | 스테이지 | 재도전`, 매끈한 단색 CSS 둥근 버튼 + 얇은 1.5px 웹 선 아이콘, 버튼 내부 `(R)` 단축키 폼 텍스트, 2줄로 넘치는 버튼 묶음)**를 게임 위에 얹지 않는다.
> 대신 **실제 게임 UI 방식**을 사용한다: ① 결과·메뉴는 외곽 모달로 감싸지 않고 **세계관 속 물리 오브젝트 자체**가 화면에 직접 놓이게 구성, ② 버튼·HUD는 게임 배경과 같은 아트 파이프라인에서 만든 **9-slice 스프라이트(`border-image`/이미지 레이어) 또는 세계관 재질 프레임** + 화풍에 맞춘 아이콘 + 물리적 누름감(스쿼시/기울기/효과음), ③ 시스템 조작은 가로 웹 툴바 대신 **일시정지 아이콘 1개 수납** 또는 최소 플로팅 토큰으로 정리한다 (`references/14-game-art-and-ui-direction.md` 섹션 2.5).
> **CLI resolution:** Prefer `opengame` on `PATH`. When it is missing, invoke `<skill_root>/bin/opengame` from this skill bundle or a cloned checkout.
> **Install lifecycle:** `opengame setup --client <claude_code|codex|cursor|antigravity|gemini_cli|opencode|all> --yes` (or `install.sh`) copies a self-contained runtime to `~/.local/share/opengame` (`$XDG_DATA_HOME/opengame` when set), copies the skill bundle into each client, and links `~/.local/bin/opengame` to that runtime, so the CLI keeps working after the source checkout is moved or deleted. `opengame update --client <id|all> --yes` re-syncs managed installs. `opengame uninstall --client <id|all> --yes` removes only what OpenGame installed (marked by `.opengame-managed.json`). Run any of the three with `--dry-run` first, and get the user's agreement before using `--force` on a path OpenGame does not manage.
> **Global Latest-Model Policy:** Never hardcode old AI model version numbers or host-specific CLI names. Always search for the latest model and commercial license terms of each family at runtime; OpenGame enforces deterministic Design IR and license/quality lint gates only.

---

## Step 0. 7대 핵심 선택지 제시 & 확정 (열린 신규 프로젝트 시)

유저가 축이 열린 새 게임 제작을 요청하면 코드를 쓰기 전에 **`references/00-user-decision-guide.md`** 및 **`opengame choices`**를 기준으로 아래 **7대 핵심 선택지**를 실측 장단점·추천 1순위와 함께 명확히 제시하고 확정받는다. (유저가 이미 명시한 축은 확인 후 기본 추천값만 요약한다.)

1. **렌더러 / 엔진 선택:**
   - **웹 타깃이면 반드시 `WebGL (threejs-webgl)` vs `WebGPU (threejs-webgpu)`를 실측 수치와 함께 제시:**
     - `WebGL (WebGL2)`: 지원율 **99%+**, iPhone 첫 프레임 **0.5~3.3초**, Poki **≤5MB**(+1MB당 2~3% 이탈) 포털·모바일 바이럴 최적.
     - `WebGPU (TSL + WebGL2 폴백)`: 지원율 **85~90%**, iPhone 첫 프레임 **6.9~13.5초**, 개별 메시 CPU 1.5~2.4배 주의, 대신 컴퓨트 셰이더·TSL 단일 코드베이스·대형 오픈월드·가상 그림자 맵에 최적.
   - **2D 웹 · 포털 · 미니앱 · 스토리 · UGC 플랫폼 특화:**
     - `Phaser 4 (phaser4)`: 2D 웹·포털 전용(Beam WebGL/Canvas2D, 단일 드로우콜, Poki ≤5MB, MIT).
     - `Defold (defold)`: Unity(20~40MB)·Godot(~31MB)가 탈락하는 Poki ≤5MB 포털에서 **1~2MB HTML5 빌드**와 씬 에디터를 동시 제공.
     - `Cocos Creator (cocos-creator)`: 위챗·틱톡·라인·카카오·텔레그램 미니앱(초기 메인 패키지 ≤4MB + 원격 Asset Bundle) 업계 표준.
     - `Ren'Py 8 (renpy)`: 100% 텍스트(`.rpy`) 비주얼 노벨·스토리 게임 표준(롤백·세이브 내장, Quest DAG와 최상 궁합).
     - `Roblox` vs `UEFN`: 둘 다 트래픽·무료 멀티플레이 내장 UGC 플랫폼. `Roblox`는 Rojo/Lune/Studio MCP(34툴) 기반 AI·CI 자동화 최강(단 20k tris·600~800MB RAM), `UEFN(Verse)`은 UE5급 고품질 비주얼과 포트나이트 크로스플레이(단 100,000 메모리 유닛 캡·닫힌 CLI).
   - **네이티브 3대 엔진 비교:**
     - `Godot 4`: MIT 로열티 0%, Jolt 물리 내장, `--headless` Docker CI 최강 (단, 웹 빌드 중앙값 ~31.4MB).
     - `Unity 6`: **모바일 앱스토어·광고/인앱결제 SDK·콘솔 인증·에셋스토어 1순위** (단, 웹 배포 20~40MB+ iOS OOM 및 헤드리스 CI/시트 티어 불리).
     - `Unreal 5`: 포토리얼 AAA PC·콘솔(Nanite/Lumen) 전용 (1인·웹 비권장).
2. **차원 & 아트 스타일:** `2D` / `2.5D` / `Stylized 3D` *(3D 권장 1순위)* / `Realistic 3D`.
3. **모델링 전략 (5대 정식 백엔드 비교 제시 — `bin/opengame choices --topic modeling`):**
   | 선택지 (`--modeling`) | 로컬 GPU | API 비용 | 자동 패킹 | 후처리 필요성 |
   |---|---|---|---|---|
   | `procedural` | 불필요 | 0원 | 코드/치수 JSON 직접 빌드 | 최소 (Meshopt/KTX2 선택) |
   | `hybrid-openmodeling` *(로컬 GPU 권장, `hybrid` 호환)* | RTX 16GB+ 필요 | 0원 (TRELLIS.2 MIT) | 배치 공장 자동 내장(SkinTokens+LOD/KTX2/Meshopt) | 배치 자동 내장 |
   | `hybrid-tripo` *(GPU 없을 때 권장)* | 불필요 (`TRIPO_API_KEY`) | 유료 크레딧 | 어댑터 연동 (`adapters/tripo-meshy.md`) | **필수** (원본 과폴리곤 방어) |
   | `hybrid-meshy` *(GPU 없음·빠른 리깅)* | 불필요 (`MESHY_API_KEY`) | 유료 크레딧 | 어댑터 연동 (`adapters/tripo-meshy.md`) | **필수** (UV/4본/LOD 정제) |
   | `manual-store` | 불필요 | 0원(CC0)~구매비 | 수동/`gltf-transform` 패킹 | 에셋별 경량화·LOD 검수 |
   - 라이선스 방화벽 고지: `Hunyuan3D`(KR/EU/UK 제외), `Cube 3D`(RAIL-MS 연구 전용), 미감사 `TripoSG FlashVDM` 자동 차단(`generator`/`model`/`source`/`license` 전 필드 검사). (`tripo`/`meshy`는 상업 허용하되 `postprocessed: true`가 명시되지 않은 원본 직투입(`false` 또는 누락)은 `RAW_AI_MESH_UNPROCESSED` CRITICAL 차단)
   - **다각도 i2i 4면 턴어라운드 (`--multiview`):** 캐릭터·랜드마크·히어로 에셋은 `source_photos/` 수집 → `transparentBackground: true` 90도 4면(`front`/`left`/`right`/`back`) 동일 스케일·균일 조명·A-포즈 생성 → 3D 백엔드 라우팅 (`references/09-multiview-reference-pipeline.md`).
4. **월드 생성 방식 (`--world-source`, `bin/opengame choices --topic world`):**
   - `fictional-handcrafted`: 가상 맵 수동/템플릿 제작 (소규모 스테이지·메트로배니아·허브)
   - `fictional-pcg`: 절차적 생성 (WFC / BSP / Mission-Space Graph — 로그라이크·던전)
   - **`realworld-osm`**: **실제 지도(OpenStreetMap + 고도 DEM/TerrainGrid)** 기반 월드 생성 (`koreauni-gta` 실전 방식: OSM 도로·보도·건물 footprint·POI 추출 → 로컬 미터 평면 투영 → 4m 높이장 대각선 일치 → `slopes.json` 경사 평탄화 ≤12% → 보도 13cm 오프셋 레이캐스트 → 건물 차도 침범 0건 & 도로 요철 <1cm 자동 감사).
5. **장르 · 핵심 재미 모드(`--fun-mode`, `bin/opengame choices --topic fun`) · 스토리 ↔ 맵 토폴로지:**
   - **`viral-mechanic` (비서사·바이럴 메커닉 우선):** 한 줄 아이디어를 `"너는 X, Y를 하고, Z가 눈에 보이게 변한다"`로 압축 → 메뉴·로어·고급 아트보다 **순수 60Hz 그레이박스 토이 + 1~2입력 + 눈에 보이는 손실(절단/페인팅/물리 관성) + 10~20초 에스컬레이션 + 3~5단계 스테이지 난이도 사다리(`stageLadder`) + 1초 미만 즉시 재도전 + 결과 공유 카드/일일 시드/URL 고스트**를 즉시 구현한다. 게임 시각·HUD 디렉션은 `references/14-game-art-and-ui-direction.md`의 3계층 명도 분리·4계층 UI 분류·여운(Aftermath)·안티-앵커링 원칙을 따른다 (`starter/src/runtime/viralLoop.ts`, Quest DAG 강제 해제, Gate F & Gate G 검증 — `references/13-viral-fun-and-idea-to-playable.md`, `references/14-game-art-and-ui-direction.md`).
   - **`narrative-quest` (시나리오·Quest DAG 중심):** 비주얼 노벨·JRPG·추리·스토리 RPG (`narrative/quest-graph.json` + Gate C 소프트락 증명).
   - **`hybrid`:** 촉각 마이크로 루프 + 중장기 Quest DAG/진행 루프 (오픈월드·액션 RPG·메트로배니아·서바이벌).
6. **물리 · 최적화 단계(`Stage 5`) · 안전 가드레일:** BVH 경량 vs 강체 물리(Rapier3D/Jolt/PhysX/Chaos) vs Roblox Server Authority + 기본 엣지케이스 방어 + `koreauni-gta` 실전 최적화 단계(128m 청크 `Arrival` 스왑, 3.5ms 셰이더 분할, 4MB/프레임 업로드 + `spare()`, 28m/31m 히스테리시스 군중 인스턴싱, 200f 제로-할당 & Playwright QA).
7. **오디오(BGM·SFX·보이스) & 영상(컷신·트레일러) — 최신 모델 검색 & 오픈 디스커버리 (`bin/opengame choices --topic audio|video`):**
   - **고정 도구·구버전 강제 금지:** AI 오디오·TTS·이미지·영상 모델은 빠르게 바뀌므로 특정 버전명이나 실행 경로를 고정하지 않고 **항상 실행 시점에 각 계열의 가장 최신 모델과 최신 오픈소스(GitHub/HuggingFace)를 검색해 선택**한다.
   - 대표 계열: `procedural-audio`(AI 직접 DSP 작곡), `hybrid-varco`(NC AI VARCO Sound), `local-acestep`(오픈소스 로컬 BGM), `cloud-audio-api`(Suno·ElevenLabs·Fish Audio·Grok TTS 등 최신 상용), `open-discovery`(최신 오픈소스 자유 검색), `in-engine-cinematic`, `procedural-video`(Remotion/FFmpeg), `ai-video-hybrid`(기존 이미지 기반 `i2v`: Higgsfield·Google Flow·Grok·중국/오픈소스 최신 모델).
   - Gate E 라이선스 방화벽(비상업 가중치·무료 티어·Udio 차단, 매출 캡 경고)과 기술 가드레일(웹 `.wav` 금지, FFmpeg `loudnorm` 정규화, 포털 초기 번들 인라인 MP4 금지, 대사 사전 렌더링 권장)만 결정론적으로 검증한다.

> **환경 사전 진단:** 선택 확정 직후 `bin/opengame doctor`로 로컬 도구 준비도를 확인해 누락된 도구가 있으면 작업 전에 알린다.
> 관련 레퍼런스: `references/00-user-decision-guide.md`, `references/12-audio-music-and-video-pipeline.md`, `references/13-viral-fun-and-idea-to-playable.md`, `bin/opengame choices [--topic web|engine|dimension|modeling|multiview|world|genre|physics|optimization|audio|video|fun]`.

---

## Stage 1. Spec, Stack Routing & Runnable Starter Init (기획 및 스캐폴딩)

1. 확정된 7대 선택지를 기반으로 `bin/opengame route`를 실행해 최종 프로파일·트레이드오프·`init` 명령을 확인한다:
   ```bash
   bin/opengame doctor
   bin/opengame route --genre <genre> --dimension <2d|2.5d|3d> --target <web|web-portal|miniapp|desktop|mobile|roblox|uefn> --modeling <procedural|hybrid-openmodeling|hybrid-tripo|hybrid-meshy|manual-store> --world-source <fictional-handcrafted|fictional-pcg|realworld-osm> [--multiview] --json
   ```
   *(기존 `--modeling hybrid`는 `hybrid-openmodeling`으로 하위 호환 매핑된다.)*
2. 추천된 `profiles/<profile>.json`을 읽고 `bin/opengame init`으로 **설계 IR + 타깃별 실행 가능 스타터 코드(`starter/`) + 최적화 런타임 모듈**을 생성한다:
   ```bash
   bin/opengame init <project_dir> --profile <profile> --name "<Title>" --genre <genre> --modeling <modeling> --world-source <world_source> [--multiview] --with-starter
   ```
   - `threejs-webgpu` / `threejs-webgl`: Vite + TS + Three.js 뼈대 (`FIXED_DT=1/60`, `dt<=0.1s` 클램프, WebGPU+WebGL2 폴백 또는 WebGL2, Kill-plane & Unstuck, `window.__GAME_DIAGNOSTICS__`, WebAudio `interactive` 지연 초기화) + **Stage 5 최적화 런타임 모듈** (`starter/src/runtime/shaderBudget.ts`, `chunkStreamer.ts`, `crowdTier.ts`, `starter/qa/playwright-smoke.mjs`).
   - `phaser4`: Vite + TS + Phaser 4 2D 뼈대 (60Hz 고정 틱, 코요테 타임, 점프 버퍼, Kill-plane & Unstuck, `__GAME_DIAGNOSTICS__`, interactive WebAudio).
   - `defold`: `game.project`(60Hz 고정 틱·HTML5 설정), `main/main.collection`, `main/player.script`(Lua 고정 틱·코요테·낙하 복구).
   - `cocos-creator`: `package.json`, `settings/v2/packages/project.json`(≤4MB 서브패키지 예산), `assets/scripts/OpenGameBootstrap.ts`.
   - `renpy`: `game/options.rpy`(자동저장·롤백), `game/opengame_state.rpy`(`default` 롤백 안전 Quest DAG 상태·fail-forward), `game/script.rpy`.
   - `roblox`: Rojo `default.project.json`, `rokit.toml`, `pesde.toml`, `Constants.luau`(`STUD_TO_METER=0.28`, `MAX_MESHPART_TRIS=20000`, `TARGET_RAM_MB=600`), Server Authority + ProfileStore/ProcessReceipt 경계, Client 로컬 예측/Hitstop.
   - `uefn`: `OpenGameProfile.json`, `Content/open_game_bootstrap.verse`(1cm 변환, `MAX_ISLAND_MEMORY_UNITS=100000`, Server Authority).
   - `godot4`: `project.godot`(Jolt Physics/Forward+/GL Compatibility), `scenes/main.tscn`, `scripts/player_controller.gd`(고정 틱, 코요테 타임, 입력 버퍼, 낙하 복구).
   - `unity6`: `Assets/Scripts/OpenGameBootstrap.cs` + `ProjectSettings/OpenGameProfile.json`.
   - `unreal5`: `Config/OpenGameProfile.json` + `Source/OpenGameStarter/OpenGameConstants.h`(1cm=0.01m 변환 상수·예산).
3. `bible/game-bible.md`에 한 줄 콘셉트, 첫 30초 FTUE, 30초 마이크로 루프 / 10~30분 매크로 루프, 타깃 예산을 확정한다.
4. 관련 레퍼런스: `references/00-user-decision-guide.md`, `references/01-engine-and-framework-router.md`, `references/02-three-os-and-webgpu-optimization.md`, `references/08-roblox-ecosystem-profile.md`.

---

## Stage 2. Multi-View Reference, Real-World OSM & Hybrid Asset Factory (에셋·지도 파이프라인)

### Step 2A. 실물 레퍼런스 사진 수집 → 다중 모델 i2i 투명 4면 턴어라운드 (`--multiview`, GIGO 슬롭 차단)
1. **맨땅 `t2i` 금지 (GIGO 방지):** 실물 사진 없이 텍스트만으로 뽑은 슬롭 이미지(3/4 사선 왜곡·뭉개진 한글 텍스트·가짜 스튜디오 질감·바닥 그림자)를 3D에 넣으면 모델링도 슬롭이 나온다. 반드시 `assets/refs/<asset_id>/source_photos/`에 실존 현장 사진·로드뷰·제품 실사와 실제 치수(`targetHeightMeters` in `sheet_meta.json`)를 먼저 확보한다.
2. **다중 i2i 이미지 모델 선택 & 교차 비교 (`bin/opengame choices --topic multiview`):** 특정 버전명이나 실행 경로(웹/API/로컬/CLI)를 고정하지 말고 **항상 각 계열의 가장 최신 모델을 검색해 사용**한다 — **ChatGPT 이미지(OpenAI)**, **Google Flow / Nano Banana**, **Grok ImageGen**, **Higgsfield(힉스필드)**, **중국 이미지 모델들(Seedream·Kling·Qwen-Image 등)**, **오픈소스 모델들(FLUX·Qwen-Image 계열 등 + 실행 시점 최신 오픈소스 검색 추천)**. 반드시 `source_photos/` 실물 기반 **i2i (`generationMode: "i2i"`, `referenceGrounded: true`, `orthographic: true`, `transparentBackground: true`, `evenLighting: true`)**로 90° 4면(`front/left/right/back`) PNG를 생성하고 소형 글씨·간판은 빈 패널로 두고 데칼로 후합성한다. (영상 역시 맨땅 `t2v` 대신 기존 이미지/스크린샷 기반 `i2v`를 우선한다.)
3. 4면 PNG를 `openmodeling generate --input front.png --views left.png right.png back.png` 또는 Tripo/Meshy Multi-View API로 라우팅한다 (`references/09-multiview-reference-pipeline.md`, `adapters/multiview-i2i.md`).

### Step 2B. 실제 지도(OSM + DEM) 월드 파이프라인 (`--world-source realworld-osm` 선택 시)
1. `world/osm-config.json` 및 `world/world-spec.json`(`worldSource: "realworld-osm"`)에 원점 위경도(`originLat`/`originLng` → `(0,0)` 로컬 미터 평면 투영)와 추출 범위를 고정한다.
2. OSM 도로·보도·건물 footprint·POI + DEM을 4m `TerrainGrid`로 구축하고, **높이장 대각선 일치(`heightfieldDiagonalAligned: true`)**, **`slopes.json` 경사 평탄화(`<=12%`, 급경사 `>36%` 계단 전환)**, **보도 13cm 오프셋 레이캐스트**, **건물 차도 침범 0건 & 도로 요철 `<1cm`**을 자동 감사한다 (`references/10-realworld-osm-map-pipeline.md`, `adapters/realworld-osm.md`).

### Step 2C. Hybrid Asset Factory & License Firewall
1. `assets/asset-manifest.json`에 모든 캐릭터·프롭·건축 에셋을 등록한다(`openmodeling batch` 및 Tripo/Meshy 어댑터 호환 포맷).
2. **하이브리드 라우팅 원칙:**
   - 지형·건축·도로·실내·콜라이더·기계부품 → `procedural-manifold` / `procedural-bpy` (치수 정확도·수밀 기하·인스턴싱)
   - 캐릭터·크리처·유기적 히어로 프롭 → `openmodeling`(TRELLIS.2 MIT, 로컬 GPU) / `tripo`(Tripo API) / `meshy`(Meshy API) + 필수 자동 후처리(`weld → decimate/LOD → xatlas UV[겹침≤0.05%] → normal/roughness bake → KTX2 → Meshopt`, `postprocessed: true`)
   - API 키 보안: `TRIPO_API_KEY` / `MESHY_API_KEY`는 환경변수로만 참조하고 코드·커밋·로그·채팅에 절대 출력하지 않는다.
3. **폴백 우선 (`koreauni-gta` 패턴) & 미후처리 원본 차단:** 모든 AI 에셋은 `fallbackProcedural`을 지정해 에셋 미도착 상태에서도 게임이 100% 플레이 가능해야 하며, `postprocessed: true`가 확인되지 않은 원본 AI 메시 직투입(`false` 또는 누락)은 `opengame_lint.py`가 `RAW_AI_MESH_UNPROCESSED`(CRITICAL)로 차단한다.
4. **라이선스 방화벽:** `hunyuan3d`(KR/EU/UK 제외), `triposg-flashvdm`, `cube3d`(RAIL-MS 연구 전용)를 상업 파이프라인에 절대 포함하지 않는다.
5. 관련 레퍼런스: `references/03-modeling-hybrid-pipeline.md`, `references/09-multiview-reference-pipeline.md`, `references/10-realworld-osm-map-pipeline.md`, `adapters/openmodeling.md`, `adapters/tripo-meshy.md`, `adapters/multiview-i2i.md`, `adapters/realworld-osm.md`.

---

## Stage 3. Coordinates, Geometry, Rigging & Game Feel (공간·물리·손맛 규격)

1. `world/world-spec.json`에 타깃 프로파일과 정확히 일치하는 좌표계(`handedness`, `upAxis`, `forwardAxis`, `unitMeters`)와 지형 경사도(`maxSlopeDeg`), 청크 크기, 스폰/프롭 좌표를 정의한다.
   - 주의: glTF 2.0(RH `+Y` Up, `1m`) ↔ Unity(LH CW) ↔ Unreal(LH `+Z` Up `1cm`) ↔ Roblox(`1 stud = 0.28m`) 변환은 **인제스트 경계에서 1회만 수행**하고 음수 스케일(`det < 0`)을 금지한다.
2. **계산 단계 분리:** 정적 접지·VHACD 콜라이더·NavMesh·KTX2·LOD는 **빌드 타임 베이크**, PSO 워밍업·트랜스코딩은 **로드 타임**, 핫 루프는 **고정 타임스텝(60Hz, `maxSubsteps <= 5`) + 제로-GC**로 구현한다.
3. **리깅 & 타격감:**
   - 정점당 최대 4본(`Limit Total = 4`), 대량 군중은 VAT + `InstancedMesh` 1드로우콜(근거리만 3D 리깅 승격).
   - 선딜 → 판정 → **동시 피드백**(히트스톱 35~150ms, Trauma² 카메라 셰이크, 피격 플래시, 넉백, `latencyHint: 'interactive'` Web Audio) + 코요테 타임(80~150ms) & 입력 버퍼(65~130ms).
4. 관련 레퍼런스: `references/04-coordinates-geometry-and-physics.md`, `references/05-rigging-interaction-and-gamefeel.md`, `adapters/koreauni-webgpu.md`.

---

## Stage 4. Narrative DAG, Map Topology & Edge-Case Hardening (서사·맵·방어)

1. `narrative/quest-graph.json`에 **Macro Layer**(전역 `facts`, `npcs`, `quests[]` DAG)를 작성하고, 대사/연출은 **Micro Layer**(Ink/Yarn/Rule DB)로 분리한다.
2. 모든 퀘스트 `zoneId`를 `world/world-spec.json`의 `zones[]`와 1:1 매핑해 **Mission Graph ↔ Space Graph** 정합성(Joris Dormans + 닌텐도 기승전결 + BotW Triangle/Sightline)을 확보한다.
3. **8대 게임 브레이킹 엣지케이스 방어 기본 내장:**
   - `kill_plane` + `boundary_wall` + `unstuck_rescue`
   - 필수 NPC 보호(`essential` / `fallbackProxy` / `failForwardQuests`)
   - `stateBasedTracking: true` (시퀀스 브레이킹 대응)
   - `save_atomicity` + `input_debounce` + 트랜잭션 락
   - Roblox 타깃: `server_authority` + `datastore_session_lock` + `process_receipt_idempotency` + `remote_rate_limit` + `streaming_enabled`
4. 관련 레퍼런스: `references/06-narrative-quests-and-map-topology.md`, `references/07-edge-cases-and-automated-qa.md`, `adapters/narrative-ink-yarn.md`.

---

## Stage 5. Production Optimization Stage, Deterministic Lint Gate & Automated QA (최적화·검증·출시 게이트)

1. **전용 최적화 단계 (`koreauni-gta` 실전 코어 이식 — `references/11-production-optimization-stage.md`):**
   - **청크 스트리밍 & 원자적 스왑:** `128m` 청크 + 속도 선행 예측(`1.6s`/`36m`) + `Arrival` 원자적 스왑(`starter/src/runtime/chunkStreamer.ts`) → 공중 간판/창문 0건.
   - **셰이더 컴파일 분할:** `3.5ms/프레임`, `NEW_AT_ONCE = 2`, 동시 큐 `12`, 언로드 청크 파이프라인 재질 수명 캐시 유지(`starter/src/runtime/shaderBudget.ts`).
   - **GPU 업로드 & 힙 회수:** `4MB/프레임` 상한 + 업로드 직후 `spareGeometryAttributes()` CPU 버퍼 해제(JS 힙 3.3GB→1.5GB 절감 패턴).
   - **2계층 군중 & 프롭 LOD & 차량 재질 통합:** 원거리 포즈 텍스처 1드로우콜 `InstancedMesh` ↔ `28m` 승격/`31m` 강등 히스테리시스 3D 리깅 NPC(`starter/src/runtime/crowdTier.ts`), 프롭 LOD `14~20m`/`85~135m`, 차량 재질 통합.
   - **제로-할당 & 런타임 안정성:** 200프레임 제로-할당 회귀 게이트, Rapier 소프트바디 훅 우회, WebAudio `interactive` 지연 해제. (네이티브/Roblox 대응 체크표는 `references/11-production-optimization-stage.md` 참조.)
2. **결정론적 8대 게이트 린터 필수 통과 (0건 FAIL):** 초안은 기본 모드로 빠르게 반복하고, 출시 전에는 `--ship`으로 검사한다. `init` 직후의 미작성 초안(`status: "draft"`, 자리표시자 문구)은 `--ship`에서 거절되는 것이 정상이다.
   ```bash
   bin/opengame lint --project <project_dir>
   bin/opengame lint --project <project_dir> --ship
   ```
   - Gate A: Asset 예산(폴리곤·MB·드로우콜·텍스처·본·LOD) & License Firewall
   - Gate B: Coordinate/Unit 일치, 스폰/프롭 경계·겹침, 경사도, 청크/업로드/셰이더 예산
   - Gate C: Quest DAG 도달성(BFS), 도달 불가 노드, 소프트락 막다른 노드, 사이클(DFS), NPC 보호, Zone 교차 검증, **미사용 영구 플래그(`QUEST_FLAG_UNREAD`)** 검출
   - Gate D: 타깃 프로파일별 필수 안전 가드 충족 여부 + `starter/` 존재 시 스타터 파일·최적화 모듈 정합성 검증
   - Gate 5: 다각도 4면 턴어라운드(`MULTIVIEW_TURNAROUND_INVALID`), 실제 지도 OSM 스펙(`OSM_WORLD_SPEC_INVALID`, `WORLD_VERTICAL_DATUM_MISMATCH`, `COLLISION_SEAM_UNVERIFIED`, `CITY_FACADE_OR_SHADOW_DEFECT`), 오픈월드 최적화 예산(`OPTIMIZATION_STAGE_VIOLATION`) 차단
   - Gate E: `media/media-manifest.json` 오디오·영상 라이선스 방화벽(CC-BY-NC/Udio/무료 티어/Fish S2 Pro 비상업 차단, 매출 캡 경고), 웹 `.wav` 금지, FFmpeg `loudnorm` 정규화, 포털 초기 번들 인라인 MP4 금지 검증
   - Gate F: `design/fun-spec.json` 핵심 재미·바이럴 루프 검증 (`viral-mechanic` 시 `fun-spec.json` 필수(`FUN_SPEC_MISSING`), `silent10sHook`, `escalationBeats >= 2`, `instantRetrySec <= 2.0`, 공유 결과 문구, `stageLadder`, 웹 스타터 `viralLoop.ts` 확인)
   - Gate G: `design/visual-spec.json` & 결함 차단 게이트 (`DESIGN_SPEC_INCOMPLETE`, `HAZARD_COLOR_ONLY`, `INFO_LAYER_INVALID`, `METAL_WITHOUT_REFLECTION`, `SHADOWS_NOT_ENABLED`, `UI_EMOJI_ICON`, `UI_WEB_APP_CHROME`, `PRIMITIVE_ASSEMBLY_SHIP_BLOCKED`, `CONFIG_WORLD_CONTRADICTION`; 웹 스타터 `--ship` 시 신선한 `PASS` `qa/visual-report.json` 필수(`VISUAL_REPORT_MISSING` / `VISUAL_REPORT_FAILED`); 선택적 `design/patch-spec.json` 프롭 스팸·생성파일 수동편집 차단; `qa/soak-report.json`·`qa/character-metrics.json` 필수 필드(`QA_REPORT_INCOMPLETE`)·빌드 해시 바인딩(`QA_REPORT_UNBOUND`, `QA_REPORT_STALE`)·컨택트 시트 PNG 해시 승인(`QA_EVIDENCE_MISMATCH`, `HUMAN_VISUAL_SIGN_OFF_PENDING`) 검증 — `--ship` 시 출시 차단, 1-shot 아케이드는 `opengame verify --ship`으로 일괄 통과)
3. **3계층 자동 QA & 제로-의존성 실행형 검증(`opengame verify`):**
   - Tier 1 (Static): `bin/opengame lint [--ship]` + 타입체크(`tsc` / `selene` / `luau-lsp`)
   - Tier 2 (Headless Fuzzing): 결정론적 시드 기반 상태 머신 퍼징(`fast-check` / `lune`)
   - Tier 3 (Runtime E2E): 웹은 **`opengame verify --project <dir> [--ship]`**(npm 의존성 0개 Node CDP 프로브 — 1440×900/390×844 PNG 캡처 + `buildContentSha256` 해시 바인딩 + WebGPU `uncapturederror` 포착 + SwiftShader 프레임타임 자동 면제 + 브라우저 미발견 시 `exit 3 NOT_RUN`, 가짜 리포트 미생성) 또는 `starter/qa/playwright-smoke.mjs`, Roblox(Lune + 내장 Studio MCP 34개 도구 `start_stop_play`/`screen_capture`/RAM ≤800MB), 네이티브(GdUnit4/UTF/Gauntlet).
4. **린트/verify 통과 ≠ 품질 승인 (정직한 보고 경계):** `opengame lint`와 `opengame verify`는 자동 검사로 잡을 수 있는 기술·구조·가독성 결함을 **거절(Reject)**할 뿐, 게임이 재미있거나 화면·버튼이 미감 있게 완성됐다는 **품질 승인(Accept)** 증거가 아니다. 실패 항목이 1건이라도 남아 있으면 완료 선언을 금지하고, 모두 통과한 뒤에도 시각 미감과 손맛은 실제 캡처·플레이 확인 결과와 구분해 보고한다(사람 시각 확인 전에는 `NOT RUN: human visual sign-off` 명시).
