# OpenGame — 오픈소스 AI 게임 제작 오케스트레이터

[English](./README.md)

> **설치·진단·기획·검증을 하나로 묶은 통합 CLI(`opengame`)** + **유저 7대 선택지(엔진 11종 · 아트 스타일 · 모델링 · 월드 · 재미 모드 · 물리/최적화 · 오디오/영상)** + **11개 타깃별 실행 가능 스타터** + **게임 전용 아트·UI 디렉션** + **결정론적 8대 게이트 린터(Gate A~G + Gate 5)**를 결합한 엔진 중립 게임 제작 킷.
>
> **v1.3.0 구성:** 7대 선택지 · 11개 프로파일 · 16개 레퍼런스(`00..15`) · 10개 템플릿 · 9개 어댑터 · 8대 게이트 · 플래그십 예제 2종

> **통과의 의미:** `opengame lint`와 `opengame verify`는 자동으로 찾을 수 있는 결함을 **거절(Reject)**합니다. 통과했다고 해서 게임이 재미있거나 화면이 아름답다고 **승인(Accept)**된 것은 아닙니다. 재미와 미감은 사람이 직접 플레이하고 화면을 보고 확정합니다.

기존 AI 게임 제작 생태계는 **프롬프트 스킬 모음**(마크다운 가이드)과 **엔진 MCP**(저수준 조작 손)로 양분되어 있어, 정작 *"유저에게 트레이드오프를 명확히 제시하고, 게임 전용 시각 가독성과 실행 가능한 스타터 코드·설계 IR을 결정론적으로 검증하는 계층"*이 비어 있습니다. **OpenGame**은 **설치(`setup`) → 환경 진단(`doctor`) → 선택지 비교(`choices`) → 스택 라우팅(`route`) → 설계 IR + 타깃 스타터 생성(`init`) → 결정론적 린트(`lint`) → 브라우저 실행 검증(`verify`)**을 Python 표준 라이브러리 전용 통합 CLI(`opengame`)로 묶습니다.

---

## 30초 빠른 시작 — 설치와 코딩 에이전트 스킬 등록

Python 3.8+만 있으면 추가 의존성 없이 설치되며 MCP 서버도 필요 없습니다. 웹 스타터와 `opengame verify`에는 Node.js 22+가 필요하고, `verify`는 PC에 설치된 Chrome 또는 Edge를 사용합니다. 원격 설치에는 Git이 필요합니다.

**원격 한 줄 설치 (macOS / Linux)**

```bash
curl -fsSL https://raw.githubusercontent.com/lidge-jun/opengame/main/install.sh | bash
```

**저장소를 받아서 설치 (변경 내용을 먼저 확인)**

```bash
git clone https://github.com/lidge-jun/opengame.git
cd opengame
./bin/opengame setup --client all --dry-run   # 계획만 출력, 파일 변경 없음
./bin/opengame setup --client all --yes       # 특정 클라이언트만: --client codex
```

`setup`은 자체 완결 실행본을 `~/.local/share/opengame`에 복사하고, 선택한 에이전트(Claude Code / Codex / Cursor / Antigravity / Gemini CLI / OpenCode)에 스킬을 등록한 뒤 `~/.local/bin/opengame`을 연결합니다. 설치 후에는 받은 저장소를 옮기거나 지워도 명령이 계속 동작합니다. 명령을 찾지 못하면 `~/.local/bin`을 `PATH`에 추가하세요.

**확인 · 갱신 · 제거**

```bash
opengame --version
opengame doctor --client all            # 설치된 스킬과 로컬 게임 도구 점검
opengame update --client all --yes      # OpenGame이 관리하는 설치본 다시 동기화
opengame uninstall --client all --yes   # OpenGame이 설치한 항목만 제거
```

`update`와 `uninstall`도 `--dry-run`을 지원합니다. OpenGame은 자신이 설치한 폴더를 `.opengame-managed.json`으로 표시하며, 직접 관리하지 않는 폴더나 링크는 `--force` 없이는 덮어쓰지 않습니다. 새 버전은 원격 한 줄 설치를 다시 실행하거나, 저장소를 `git pull`한 뒤 `./bin/opengame setup --client all --yes`로 받습니다.

---

## 유저 7대 핵심 선택지 요약 (`references/00-user-decision-guide.md`)

축이 열린 새 게임을 시작할 때 AI 에이전트는 추측 대신 아래 7개 축을 장단점과 함께 먼저 제시합니다(`opengame choices`). *(이미 구체적인 1줄 게임 아이디어를 준 경우에는 Step 0 설문 벽에 막히지 않고 바로 플레이 가능한 토이부터 Fast-Track 생성합니다.)*

1. **렌더러 / 엔진 11대 타깃 (`WebGL` vs `WebGPU` · `Phaser 4` · `Defold` · `Cocos Creator` · `Ren'Py 8` · `Roblox` · `UEFN` · `Godot 4` · `Unity 6` · `Unreal 5`):**
   - **WebGL vs WebGPU 실측 분기:**
     - `threejs-webgl` (WebGL2): 브라우저 지원 **99%+**, iPhone 첫 프레임 **0.5~3.3초**, Poki **≤5MB**(+1MB당 2~3% 이탈) 포털·모바일 링크 바이럴 최적.
     - `threejs-webgpu` (TSL + WebGL2 폴백): 브라우저 지원 **85~90%**, iPhone 첫 프레임 **6.9~13.5초**, 개별 메시 CPU 1.5~2.4배 주의, 대신 컴퓨트 셰이더·TSL 단일 코드베이스·대형 오픈월드 최적.
   - **2D 웹 · 포털 · 미니앱 · 스토리 · UGC 플랫폼 특화:**
     - `phaser4` (2D 웹 전용, ≤5MB 포털), `defold` (1~2MB HTML5 포털 씬 에디터 엔진), `cocos-creator` (위챗·텔레그램·라인·카카오 미니앱 ≤4MB 서브패키지), `renpy` (100% 텍스트 `.rpy` 비주얼 노벨·스토리 표준), `roblox` vs `uefn` (트래픽 내장 멀티플레이 UGC 비교).
   - **Unity 6 포지션 명확화:** **모바일 앱스토어·광고/인앱결제 SDK·콘솔 인증·에셋스토어에서는 여전히 1순위**이나, 초경량 웹 배포(20~40MB+, iOS Safari ~300MB VRAM OOM) 및 무료 헤드리스 Docker CI에서는 불리함.
2. **차원 & 아트 스타일:** `2D` / `2.5D` / `Stylized 3D` *(3D 기본 권장)* / `Realistic 3D`.
3. **모델링 전략 (5대 정식 백엔드 — `bin/opengame choices --topic modeling`):**
   | 백엔드 (`--modeling`) | 로컬 GPU | API 비용 | 자동 패킹 | 후처리 필요성 | 적합 용도 |
   |---|---|---|---|---|---|
   | `procedural` | 불필요 | 0원 | 코드/치수 JSON | 최소 | 지형·건축·실내·로우폴리·≤5MB 포털 |
   | `hybrid-openmodeling` *(`hybrid` 호환)* | RTX 16GB+ 필요 | 0원 (TRELLIS.2 MIT) | 배치 공장 내장 (SkinTokens+LOD/KTX2/Meshopt) | 자동 내장 | 로컬 GPU 보유 시 무료 대량 배치 |
   | `hybrid-tripo` | 불필요 (`TRIPO_API_KEY`) | 유료 크레딧 | 어댑터 (`adapters/tripo-meshy.md`) | **필수** (원본 과폴리곤 방어) | GPU 없이 빠른 생성·프로토타이핑 |
   | `hybrid-meshy` | 불필요 (`MESHY_API_KEY`) | 유료 크레딧 | 어댑터 (`adapters/tripo-meshy.md`) | **필수** (UV/4본/LOD 정제) | GPU 없이 빠른 생성·자동 리깅 |
   | `manual-store` | 불필요 | 0원(CC0)~구매비 | 수동/`gltf-transform` | 에셋별 경량화·LOD 검수 | Blender 수동 / Quaternius CC0 / Mixamo |
   *(라이선스 방화벽: `Hunyuan3D` KR/EU/UK 제외 · `Cube 3D` RAIL-MS 연구 전용 자동 차단, `tripo`/`meshy` 미후처리 원본(`postprocessed: true` 미충족)은 `RAW_AI_MESH_UNPROCESSED` CRITICAL 차단. `--multiview` 선택 시 레퍼런스 사진 수집 → 투명 배경 90도 4면 `front/left/right/back` i2i 턴어라운드 규격 자동 반영 — `references/09-multiview-reference-pipeline.md`)*
4. **월드 생성 방식 (`--world-source` — `bin/opengame choices --topic world`):**
   - `fictional-handcrafted`: 가상 맵 수동/템플릿 제작 (소규모 스테이지·메트로배니아·허브)
   - `fictional-pcg`: 절차적 생성 (WFC / BSP / Mission-Space Graph — 로그라이크·던전)
   - **`realworld-osm`**: **실제 지도(OpenStreetMap + 고도 DEM/TerrainGrid)** 기반 월드 생성 (`koreauni-gta` 실전 파이프라인: 로컬 미터 투영, 4m 높이장 대각선 일치, `slopes.json` 경사 ≤12%, 보도 13cm 오프셋 레이캐스트, 건물 차도 침범 0건 & 도로 요철 <1cm — `references/10-realworld-osm-map-pipeline.md`).
5. **장르 · 핵심 재미 모드(`--fun-mode` — `bin/opengame choices --topic fun`):**
   - `viral-mechanic` (비서사·바이럴 메커닉 우선: 참격두부·메챠 카멜레온·PEAK류 — Toy-First 그레이박스, 절단/페인팅/물리 코미디 프리미티브, 10~20초 에스컬레이션, 1초 미만 즉시 재도전, 결과 공유 카드·일일 시드·URL 고스트 `starter/src/runtime/viralLoop.ts`, Quest DAG 강제 해제 & Gate F 검증 — `references/13-viral-fun-and-idea-to-playable.md`)
   - `narrative-quest` (시나리오·Quest DAG 중심) / `hybrid` (촉각 루프 + 중장기 진행)
6. **물리 · 전용 최적화 단계(`Stage 5`) · 안전 가드레일:** BVH 경량 vs 강체 물리(Rapier3D/Jolt/PhysX/Chaos) vs Roblox Server Authority + `koreauni-gta` 실전 최적화 이식(128m 청크 `Arrival` 원자적 스왑, 3.5ms 셰이더 분할, 4MB/프레임 업로드 + `spare()`, 28m/31m 히스테리시스 군중 인스턴싱, 200f 제로-할당 & Playwright QA 하네스 — `references/11-production-optimization-stage.md`).
7. **오디오(BGM·SFX·보이스) & 이미지(`i2i`)·영상(`i2v`) — 최신 모델 검색 & 오픈 디스커버리 (`bin/opengame choices --topic audio|video|multiview`):**
   - **고정 도구·버전·실행 경로 강제 금지:** AI 모델은 빠르게 바뀌므로 특정 구버전이나 실행 환경을 고정하지 않고 **항상 실행 시점에 각 계열의 가장 최신 모델과 최신 오픈소스를 검색해 사용**합니다. (`procedural-audio` 직접 DSP 작곡, `hybrid-varco` NC AI VARCO Sound, `local-acestep`, `cloud-audio-api`, `open-discovery`, 실물 기반 `i2i`/`i2v` — Higgsfield·ChatGPT 이미지·Grok ImageGen·Google Flow·중국/오픈소스 최신 모델; **Gate E / Gate 5-A** 라이선스·품질 가드레일만 결정론적으로 검증 — `references/09-multiview-reference-pipeline.md`, `references/12-audio-music-and-video-pipeline.md`).

---

## 지원 타깃 프로파일 & 실행 가능 스타터 (`--with-starter`, 11개 타깃)

| 프로파일 ID | 타깃 스택 | 좌표계 / 단위 | 핵심 예산 요약 | 생성되는 `starter/` 스캐폴딩 |
|---|---|---|---|---|
| `threejs-webgpu` | Three.js `WebGPURenderer` + TSL | RH `+Y` Up, `-Z` Fwd, `1m` | 에셋 ≤4MB, 캐릭터 ≤25k tris, 셰이더 ≤3.5ms/f | Vite + TS + Three.js + Stage 5 최적화 모듈 (`shaderBudget.ts`, `chunkStreamer.ts`, `crowdTier.ts`, `qa/playwright-smoke.mjs`) |
| `threejs-webgl` | Three.js `WebGLRenderer` (WebGL2) | RH `+Y` Up, `-Z` Fwd, `1m` | 초기 ≤5MB, 캐릭터 ≤15k tris, iOS VRAM ≤300MB | Vite + TS + WebGL2 (`pixelRatio<=1.5`) + Stage 5 최적화 모듈 (`shaderBudget.ts`, `chunkStreamer.ts`, `crowdTier.ts`, `qa/playwright-smoke.mjs`) |
| `phaser4` | Phaser 4 (Beam WebGL + Canvas2D, 2D 웹) | 2D Screen (`-Y` Up, `+X` Fwd, 64px/m) | 초기 ≤5MB, 아틀라스 ≤2048px, RAM ≤256MB | Vite + TS + Phaser 4 (60Hz 고정 틱, 코요테·점프 버퍼, Kill-plane/Unstuck, `__GAME_DIAGNOSTICS__`, interactive WebAudio) |
| `defold` | Defold 1.9+ (Lua, 1~2MB HTML5 포털 엔진) | RH `+Y` Up, `-Z` Fwd, `1m` | HTML5 초기 ≤5MB, 캐릭터 ≤12k tris, RAM ≤256MB | `game.project`(60Hz 고정 틱·HTML5 설정), `main/main.collection`, `main/player.script`(Lua 고정 틱·코요테·낙하 복구) |
| `cocos-creator` | Cocos Creator 3.8+ (TS 메신저 미니앱) | RH `+Y` Up, `-Z` Fwd, `1m` | 메인 패키지 ≤4MB + 원격 번들, RAM ≤300MB | `package.json`, `settings/v2/packages/project.json`(서브패키지 예산), `assets/scripts/OpenGameBootstrap.ts` |
| `renpy` | Ren'Py 8.3+ (Python 3 비주얼 노벨·스토리) | 2D Screen (1920x1080) | 에셋 ≤4MB, 2K WebP + OGG Opus, RAM ≤512MB | `game/options.rpy`(자동저장·롤백), `game/opengame_state.rpy`(`default` Quest DAG 상태·fail-forward), `game/script.rpy` |
| `roblox` | Rojo 7.8 + Rokit + Pesde + Lune + Server Authority | RH `+Y` Up, `-Z` Fwd, **`1 stud = 0.28m`** | MeshPart ≤20k tris, 4본, RAM ≤600~800MB | `default.project.json`, `rokit.toml`, `pesde.toml`, `Constants.luau`, `init.server.luau`(Server Authority·ProfileStore·ProcessReceipt), `init.client.luau`(로컬 예측·Hitstop) |
| `uefn` | Unreal Editor for Fortnite (UEFN + Verse) | **LH** `+Z` Up, `+X` Fwd, **`1cm`** | 아일랜드 메모리 ≤100,000 유닛, 캐릭터 ≤45k tris | `OpenGameProfile.json`, `Content/open_game_bootstrap.verse`(1cm 변환·100k 메모리 캡·Server Authority 디바이스) |
| `godot4` | Godot 4.4–4.6+ (MIT + Jolt) | RH `+Y` Up, `-Z` Fwd, `1m` | 에셋 ≤15MB, 캐릭터 ≤40k tris, RAM ≤2GB | `project.godot`(Jolt/Forward+/GL Compatibility), `scenes/main.tscn`, `scripts/player_controller.gd`(고정 틱·코요테·버퍼·낙하 복구) |
| `unity6` | Unity 6 (6.6+ URP/HDRP) | **LH** `+Y` Up, `+Z` Fwd, `1m` | 에셋 ≤20MB, 캐릭터 ≤50k tris, RAM ≤2GB | `Assets/Scripts/OpenGameBootstrap.cs`(고정 틱·예산 상수·낙하 복구), `ProjectSettings/OpenGameProfile.json` |
| `unreal5` | Unreal Engine 5.5–5.9+ (Nanite/Lumen) | **LH** `+Z` Up, `+X` Fwd, **`1cm`** | 에셋 ≤50MB, 캐릭터 ≤120k tris, RAM ≤6GB | `Config/OpenGameProfile.json`, `Source/OpenGameStarter/OpenGameConstants.h`(1cm=0.01m 변환 상수·예산) |

---

## 통합 CLI 사용 흐름 (`opengame`, Python 3.8+ 표준 라이브러리 전용)

```bash
# 1. 로컬 개발 환경 도구 & 모델링 백엔드 준비도 진단 (API 키는 SET/UNSET boolean만 표시)
opengame doctor
opengame doctor --json

# 2. 유저 7대 선택지 & 실측 장단점 조회 (WebGL vs WebGPU, 5대 모델링, 실제 지도 OSM, 다각도 i2i, 최적화 단계)
opengame choices --topic web
opengame choices --topic modeling
opengame choices --topic world
opengame choices --topic multiview
opengame choices --topic optimization
opengame choices --topic all --json

# 3. 장르·차원·타깃·모델링·월드소스에 맞는 최적 스택 + 트레이드오프 + init 명령 추천
#    --modeling: procedural | hybrid-openmodeling | hybrid-tripo | hybrid-meshy | manual-store (hybrid 호환)
#    --world-source: fictional-handcrafted | fictional-pcg | realworld-osm
opengame route \
  --genre open-world-action \
  --dimension 3d \
  --target web \
  --modeling hybrid-openmodeling \
  --world-source realworld-osm \
  --multiview

# 4. 설계 IR + 실행 가능한 타깃 스타터 코드 + Stage 5 최적화 런타임 모듈 스캐폴딩 생성
opengame init ./my-game \
  --profile threejs-webgpu \
  --name "Neon Courier" \
  --genre open-world-action \
  --modeling hybrid-openmodeling \
  --world-source realworld-osm \
  --multiview \
  --with-starter

# 5. 결정론적 8대 게이트 + 스타터 정합성 린터 실행 (--ship으로 출시 게이트 활성화)
opengame lint --project ./my-game
opengame lint --project ./my-game --ship --json

# 6. 제로-의존성 실행형 웹게임 검증 (먼저 starter에서 npm install && npm run build)
#    (시스템 Chrome CDP -> 1440/390px 캡처 + 해시 바인딩 qa/visual-report.json)
opengame verify --project ./my-game --ship

# 7. 전체 프로파일 + 스타터 + 의도적 위반 회귀 테스트 실행
opengame test
```

> `--ship`은 미완성 항목을 오류로 처리합니다. `init` 직후의 초안은 자리표시자를 채우고 설계 파일을 완성하기 전까지 `--ship`을 통과하지 못하는 것이 정상입니다.
>
> - **`verify --ship`**은 빌드한 게임을 헤드리스 Chrome 또는 Edge에서 CDP로 실행합니다. 빈 화면, 콘솔·WebGPU 오류, HUD 잘림을 검사하고, 빌드 해시에 묶인 `qa/visual-report.json`을 쓴 뒤 `lint --ship`까지 이어서 실행합니다.
> - **`lint --ship`**은 웹 스타터가 있는 프로젝트에 현재 빌드와 일치하는 `PASS` 상태의 `qa/visual-report.json`을 요구합니다. 다시 빌드하면 `verify`도 다시 실행하세요.
> - **3D 휴머노이드 캐릭터**가 있으면 사람이 캡처 화면을 보고 승인한 `qa/visual-signoff.json`도 필요합니다. 다른 프로젝트에는 필요하지 않습니다.
>
> `verify`는 사용할 브라우저가 없으면 가짜 리포트를 남기지 않고 종료 코드 `3`(`NOT_RUN`)으로 끝납니다.

> 기존 개별 스크립트(`python3 scripts/route_stack.py`, `init_game.py`, `opengame_lint.py`, `self_test.py`)도 100% 하위 호환으로 계속 동작합니다.

---

## 8대 게이트 요약

| 게이트 | 영역 | 거절하는 결함 예시 |
|---|---|---|
| **A** | 에셋 예산 · 라이선스 | 폴리곤/용량 초과, 미후처리 AI 메시, 상업 사용이 막힌 생성 모델 |
| **B** | 월드 · 좌표 | 단위/축 불일치, 경계 밖 스폰, 과도한 경사 |
| **C** | 퀘스트 · 소프트락 | 도달 불가 퀘스트, 순환, 막다른 노드, 아무도 읽지 않는 플래그 |
| **D** | 안전 가드 · 스타터 정합성 | 낙하 복구·저장 보호·서버 권위 누락, 손상된 스타터 파일 |
| **E** | 오디오 · 영상 | 비상업/무료 티어 소재, 웹 `.wav`, 포털 번들 인라인 영상 |
| **F** | 핵심 재미 루프 | 훅 부재, 에스컬레이션 부재, 2초를 넘는 재도전 |
| **G** | 아트 디렉션 · UI | 색만으로 구분한 위험, 이모지 아이콘, 웹앱 UI, 그레이박스 도형 출하 |
| **5** | 제작 파이프라인 | 잘못된 4면 레퍼런스, 미검증 지도 데이터, 스트리밍 예산 초과 |

라이선스 검사는 개발용 안전장치이며 법률 자문이 아닙니다.

---

## 게임 UI는 게임답게

AI 에이전트는 HTML 게임에 웹앱 컴포넌트를 얹는 습관이 있습니다. OpenGame은 이를 결함으로 다룹니다. 상세 기준은 [게임 아트·UI 디렉션](./references/14-game-art-and-ui-direction.md)에 있습니다.

| 웹앱 습관 | 게임 고유 방식 |
|---|---|
| 흰 모달 박스에 담은 결과 화면 | 영수증·정육점 표처럼 게임 세계 속 물건 |
| 알약 모양 상태 배지 | 도장, 표지판, 장면 자체의 변화 |
| 화면 위 가로 분할 툴바 | 시스템 기능을 담은 일시정지 버튼 1개 |
| 얇은 선 아이콘의 단색 둥근 버튼 | 화풍에 맞춘 스프라이트나 재질 프레임과 물리적인 누름감 |

---

## 플래그십 예제

| [**집사 몰래 밀어 (Push It, Cat!)**](./examples/push-it-cat) | [**도마 탈출 치즈 (Cheese Dash)**](./examples/cheese-dash) |
|---|---|
| ![집사 몰래 밀어 2.5D 구아슈 디오라마](./docs/assets/push-it-cat-preview.jpg) | ![도마 탈출 치즈 3D 절단 아케이드](./docs/assets/cheese-dash-preview.jpg) |
| 2.5D 구아슈 일러스트 디오라마. 집사가 한눈판 사이 식탁 위 물건을 밀어 떨어뜨리고 시치미를 뗍니다. | 3D 절단 아케이드. 도마 위를 달리는 치즈가 칼날이 지나간 면 그대로 잘립니다. |

두 게임 모두 Three.js WebGL2 기반 5단계 구성이며, 웹앱 크롬 없는 게임 네이티브 UI와 각 게임에 맞춘 설계 IR을 포함합니다.

```bash
cd examples/push-it-cat/starter   # 또는 examples/cheese-dash/starter
npm ci
npm run dev
```

---

## 저장소 구조

```text
opengame/
├── bin/
│   └── opengame                           # 실행 가능한 통합 CLI 래퍼
├── README.md · README.ko.md               # 영문 / 한국어 문서
├── SKILL.md                               # Step 0 선택지 규율 + 5단계 게임 제작 워크플로우
├── docs/
│   └── OPENGAME_MASTER_BLUEPRINT.md       # 통합 마스터 설계 청사진
├── profiles/                              # 11개 타깃 프로파일 JSON (실측 예산·좌표계·라이선스·안전 가드)
│   ├── threejs-webgpu.json
│   ├── threejs-webgl.json
│   ├── phaser4.json                       # 2D 웹·포털 전용 (Beam WebGL + Canvas2D)
│   ├── defold.json                        # 1~2MB 초경량 HTML5 포털 씬 에디터 엔진
│   ├── cocos-creator.json                 # 위챗·텔레그램·라인·카카오 미니앱 (≤4MB)
│   ├── renpy.json                         # 비주얼 노벨·텍스트 스토리 표준
│   ├── roblox.json
│   ├── uefn.json                          # 포트나이트 크리에이티브 (Verse · 100k 캡)
│   ├── godot4.json
│   ├── unity6.json
│   └── unreal5.json
├── references/                            # 실전 레퍼런스 가이드 (16종: 00 선택지 가이드 + 01~15 실측·표준)
│   ├── 00-user-decision-guide.md          # 핵심 선택지 + WebGL vs WebGPU + OSM + 최적화 + 오디오/영상
│   ├── 01-engine-and-framework-router.md
│   ├── 02-three-os-and-webgpu-optimization.md
│   ├── 03-modeling-hybrid-pipeline.md
│   ├── 04-coordinates-geometry-and-physics.md
│   ├── 05-rigging-interaction-and-gamefeel.md
│   ├── 06-narrative-quests-and-map-topology.md
│   ├── 07-edge-cases-and-automated-qa.md
│   ├── 08-roblox-ecosystem-profile.md
│   ├── 09-multiview-reference-pipeline.md # 사진 수집 -> 투명 배경 4면 i2i -> 3D 백엔드 파이프라인
│   ├── 10-realworld-osm-map-pipeline.md   # 실제 지도(OSM + DEM) 월드 생성 & 경사/요철 감사
│   ├── 11-production-optimization-stage.md # Stage 5: 오픈월드 WebGPU 최적화 코어 & QA
│   ├── 12-audio-music-and-video-pipeline.md # BGM·SFX·TTS·영상 오픈 디스커버리 & Gate E 가드레일
│   ├── 13-viral-fun-and-idea-to-playable.md # 비서사 바이럴 재미 설계 & 5단계 스테이지 사다리 (Gate F)
│   ├── 14-game-art-and-ui-direction.md    # 게임 전용 3계층 명도 분리·4계층 UI·안티-앵커링 디렉션 (Gate G)
│   └── 15-patch-polish-and-world-integrity.md # 패치 거버넌스·단일 수직 기준면·풀번들 Soak·캐릭터 시각 승인
├── templates/                             # 설계 IR 및 체크리스트 템플릿 (10종)
│   ├── game-bible.md
│   ├── design-direction.md                # 빈 게임 아트·UI 디렉션 기록지 (스왑 테스트)
│   ├── visual-spec.json                   # Gate G 시각 가독성·색각 중복·UI 계층 IR
│   ├── fun-spec.json                      # 핵심 재미·스테이지 사다리·즉시 재도전·공유 루프 IR
│   ├── patch-spec.json                    # 선택적 반복 패치 트리아지 & 프롭 스팸 차단 IR
│   ├── world-spec.json
│   ├── asset-manifest.json
│   ├── media-manifest.json                # 오디오(BGM/SFX/보이스) & 영상(컷신/트레일러) 설계 IR
│   ├── quest-graph.json
│   └── edge-case-checklist.md
├── examples/
│   ├── cheese-dash/                       # 5단계 3D 실시간 치즈 절단 플래그십 데모
│   └── push-it-cat/                       # 5단계 2.5D 구아슈 일러스트 고양이 시치미 디오라마
├── .claude-plugin/ · .codex-plugin/ · .cursor-plugin/  # 에이전트 스킬 플러그인 매니페스트
├── install.sh · pyproject.toml · .github/workflows/ci.yml
├── CHANGELOG.md · CONTRIBUTING.md · SECURITY.md · NOTICE.md · LICENSE
├── adapters/                              # 외부/자체 도구 연결 어댑터 명세 (9종)
│   ├── openmodeling.md
│   ├── tripo-meshy.md                     # Tripo / Meshy API 인제스트 + 후처리 + 린트 어댑터
│   ├── audio-video-varco.md               # AI 직접 작곡 / VARCO Sound / 오픈소스 TTS·BGM / Remotion·FFmpeg
│   ├── multiview-i2i.md                   # 레퍼런스 폴더 규약 & 4면 투명 i2i 어댑터
│   ├── realworld-osm.md                   # Overpass/OSM 추출 -> 로컬 미터 투영 & osm-config 어댑터
│   ├── koreauni-webgpu.md
│   ├── roblox-rojo.md
│   ├── godot-unity-unreal.md
│   └── narrative-ink-yarn.md
└── scripts/                               # 의존성 0개 Python 3.8+ CLI + Node 22+ CDP 프로브
    ├── opengame.py                        # 통합 CLI (setup / uninstall / update / doctor / choices / route / init / lint / verify / test)
    ├── opengame_verify.py                 # 제로-의존성 실행형 검증기 (buildContentSha256 + PNG 해시 + sites 인벤토리)
    ├── cdp_probe.mjs                      # npm 의존성 0개 Chrome CDP 헤드리스 프로브 (1440/390 캡처 · WebGPU 오류 포착)
    ├── starter_templates.py               # 11개 타깃별 실행 가능 스타터 코드 생성기 (godot4 2D/3D 분기 포함)
    ├── route_stack.py
    ├── init_game.py
    ├── opengame_lint.py
    └── self_test.py
```

---

## 핵심 설계 원칙

1. **Route-First & Informed Choices (Step 0):** 열린 신규 프로젝트에서는 7대 선택지와 실측 트레이드오프를 먼저 확정하고, 이미 구체적인 1줄 아이디어나 기존 프로젝트가 있으면 설문 없이 바로 플레이 가능한 슬라이스/린트로 직행합니다.
2. **Executable Design Specs + Runnable Starters + Defect-Rejecting Gates:** 설계 IR(`world-spec.json`, `asset-manifest.json`, `fun-spec.json`, `visual-spec.json`)과 타깃별 `starter/` 코드를 함께 생성하고, **Gate A~G + Gate 5 + `opengame verify`**로 예산·좌표·라이선스·기술 결함(금속 환경맵·그림자·색각 중복·웹앱 UI 크롬·프리미티브 출하)을 결정론적으로 **거절(Reject)**합니다. *(자동 린트·verify 통과는 결함 차단선이며, 최종 미감과 재미는 실제 플레이와 사람 시각 승인으로 확정합니다.)*
3. **License Firewall & Latest-Model Discovery:** `hunyuan3d`(KR/EU/UK 제외), `cube3d`(RAIL-MS 연구 전용), 비상업 오디오 가중치·무료 티어 등 상업 불가 항목은 CRITICAL 차단하고, 모든 AI 생성 모델(3D·이미지·영상·음악·TTS)은 구버전이나 실행 경로를 고정하지 않고 **항상 실행 시점 가장 최신 모델·최신 오픈소스를 검색해 사용**하도록 안내합니다.

---

## 기여 · 보안 · 라이선스

- 기여 전 [CONTRIBUTING.md](./CONTRIBUTING.md)를 읽고 저장소 루트에서 `./bin/opengame test`를 실행해 주세요.
- 보안 취약점은 [SECURITY.md](./SECURITY.md)의 절차로 알려 주세요.
- OpenGame은 [MIT 라이선스](./LICENSE)로 배포됩니다. 에셋 출처와 고지는 [NOTICE.md](./NOTICE.md)에 있습니다.
- 버전별 변경 사항은 [CHANGELOG.md](./CHANGELOG.md), 전체 설계와 로드맵은 [마스터 청사진](./docs/OPENGAME_MASTER_BLUEPRINT.md)을 참고하세요.
