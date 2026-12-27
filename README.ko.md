# MAGA — Make Any Game Advanced

MAGA(옛 OpenGame)는 엔진에 구애받지 않는 코딩 에이전트용 게임 제작 스킬로, 외부 패키지가 필요 없는 CLI와 라이선스 방화벽, 실제 플레이를 확인하는 검증기, 완성도 개선 가이드를 제공합니다.

**[MAGA Arcade에서 플레이](https://lidge-jun.github.io/maga/)** · [빠른 시작](#30초-빠른-시작) · [에이전트 스킬](SKILL.ko.md) · [English](README.md) · [MIT](LICENSE)

| [**▶ Don’t Nod Off**](https://lidge-jun.github.io/maga/demos/dont-nod-off/) | [**▶ Push It, Cat!**](https://lidge-jun.github.io/maga/demos/push-it-cat/) | [**▶ Cheese Dash**](https://lidge-jun.github.io/maga/demos/cheese-dash/) |
|:---|:---|:---|
| [![2호선 지하철 진자 코미디](docs/assets/dont-nod-off-loop.gif)](https://lidge-jun.github.io/maga/demos/dont-nod-off/) | [![2.5D 과슈 책상 디오라마](docs/assets/push-it-cat-loop.gif)](https://lidge-jun.github.io/maga/demos/push-it-cat/) | [![3D 주방 슬라이싱 아케이드](docs/assets/cheese-dash-loop.gif)](https://lidge-jun.github.io/maga/demos/cheese-dash/) |
| **2호선 지하철 진자 코미디** <br>양옆 승객의 어깨에 닿지 않게 고개를 세우세요. 아이스커피는 아껴 두세요. | **2.5D 과슈 책상 디오라마** <br>컵을 밀어 떨어뜨리세요. 집사가 돌아보기 전에 시치미를 떼세요. | **3D 주방 슬라이싱 아케이드** <br>칼을 피하세요. 스칠 때마다 치즈 조각이 실제로 잘려 나갑니다. |
| [정지 화면](docs/assets/dont-nod-off-preview.jpg) · [소스](examples/dont-nod-off) | [정지 화면](docs/assets/push-it-cat-preview.jpg) · [소스](examples/push-it-cat) | [정지 화면](docs/assets/cheese-dash-preview.jpg) · [소스](examples/cheese-dash) |
| [배포 조건 · PASS 필수](https://github.com/lidge-jun/maga/actions/workflows/pages.yml) | [배포 조건 · PASS 필수](https://github.com/lidge-jun/maga/actions/workflows/pages.yml) | [배포 조건 · PASS 필수](https://github.com/lidge-jun/maga/actions/workflows/pages.yml) |

세 게임은 모두 `maga verify --ship` 출시 검사를 통과해야 Arcade에 게시됩니다. 최신 결과는 Arcade 하단의 **Verification log**와 [CI 실행 기록](https://github.com/lidge-jun/maga/actions/workflows/ci.yml)에서 확인하세요.

## 30초 빠른 시작

**코딩 에이전트에 스킬을 추가하세요.**

```bash
npx skills add lidge-jun/maga
```

**macOS 또는 Linux에서 CLI와 스킬을 설치하세요.**

```bash
curl -fsSL https://raw.githubusercontent.com/lidge-jun/maga/main/install.sh | bash -s -- --client all --yes
```

**에이전트에게 게임을 요청하세요.**

> MAGA로 자전거를 타며 소포 더미의 균형을 잡는 한 버튼 브라우저 게임을 만들어 줘. 회전할 때 누르면 기울고 떼면 중심으로 돌아오게 해. 떨어진 상자마다 균형이 바뀌게 하고, 첫 플레이와 즉시 재도전, 휴대폰 화면 테스트를 포함해 줘.

생성된 웹 프로젝트 루트에서 조작감 레시피를 확인하고 빌드와 출시 검사를 실행하세요.

```bash
maga recipe game-feel
(cd starter && npm install && npm run build)
maga verify --project . --ship
```

Python 3.8 이상이면 추가 Python 패키지 없이 CLI를 실행할 수 있습니다. 원격 설치에는 Git이 필요합니다. 웹 프로젝트는 자체 npm 패키지를 사용합니다. 브라우저 검증에는 Node.js 22 이상과 로컬 Chrome 또는 Edge가 필요합니다. 필요하면 `~/.local/bin`을 PATH에 추가하세요.

**v1.4.0**에서 이름을 OpenGame에서 MAGA (Make Any Game Advanced)로 바꿨습니다. 이름 충돌을 피하고 게임 제작과 완성도 개선에 집중하기 위한 변경입니다. 기존 `opengame` 별칭과 `opengame.json` 프로젝트는 계속 지원합니다. [변경 기록](CHANGELOG.md)

## MAGA의 위치

스킬 팩은 기법을 알려주고 엔진 MCP 브리지는 에디터를 조작합니다. MAGA는 반복 실행할 수 있는 프로젝트 파일과 검사를 함께 제공합니다. 개별 팩과 브리지의 범위는 각 프로젝트에 따라 다릅니다.

| 기능 | MAGA | 일반 게임 개발 스킬 팩 | 엔진 MCP 브리지 |
|---|---|---|---|
| 라이선스 방화벽 | 매니페스트의 출처, 생성 도구와 사용 조건 검사 | 라이선스 절차를 설명할 수 있음 | 에디터 애셋 정보를 노출할 수 있음 |
| 11개 엔진 예산 프로파일 | 타깃별 애셋 용량, 텍스처, 메시 수 검사 | 예산을 제안할 수 있음 | 엔진별 수치를 조회할 수 있음 |
| 실제 플레이 루프와 해시 연결 CDP 검증 | 입력을 보내고 진행과 캔버스를 검사 | 플레이테스트 방법을 설명 | 에디터의 플레이 모드 조작에 의존 |
| 재미의 과학과 완성도 개선 플레이북 | 가이드 16·17에서 플레이어 행동과 검증 가능한 변경을 연결 | 팩에 따라 범위가 다름 | 에이전트가 구현할 도구를 제공 |
| 무의존성 CLI와 플레이 가능한 증거 | Python 표준 라이브러리, 세 게임, 반복 가능한 출시 검사 | Markdown 중심 배포가 많음 | 해당 브리지와 엔진 필요 |

## 아이디어부터 출시 검사까지

명확한 요청은 바로 플레이 루프를 만듭니다. 열린 요청에서만 `maga choices`로 선택지를 비교합니다. 기존 프로젝트는 문제를 재현하고 먼저 린트를 실행합니다.

```bash
maga doctor
maga route --genre arcade --dimension 3d --target web-portal --fun-mode viral-mechanic
maga init ./game --profile threejs-webgl --genre arcade --dimension 3d --fun-mode viral-mechanic --with-starter
cd game
maga lint --project .
```

스타터는 초안입니다. 설계, 월드, 퀘스트, 애셋 파일의 샘플 데이터를 교체하고 게임을 구현하세요. [templates](templates/)와 [adapters](adapters/)에서 형식을 확인할 수 있습니다.

| 게이트 | 검사 대상 |
|---|---|
| A · 애셋 | 출처, 라이선스, 메시 예산, AI 3D 메시 후처리 |
| B · 월드 | 단위, 축, 시작점, 경계, 경사 |
| C · 퀘스트 | 막다른 길, 도달 불가 결과, 사용되지 않는 플래그 |
| D · 안전 | 복구, 저장 보호, 스타터 무결성 |
| E · 미디어 | 음향·영상 권리, 형식, 패키징 |
| F · 플레이 루프 | 첫 행동, 상승하는 압박, 재도전 시간 |
| G · 아트와 UI | 위험 신호, 가독성, 세계관에 맞는 조작부 |
| 5 · 프로덕션 | 다시점 참조, 지도 증거, 스트리밍 예산 |

모든 타깃에서 `maga lint --project . --ship`을 실행하세요. 웹은 먼저 `maga verify --project . --ship`을 실행합니다. 이 명령은 Chrome DevTools Protocol로 입력을 보내고, 게임 캔버스를 주변 페이지와 분리해 검사하며 데스크톱·모바일 화면을 캡처합니다. 해시로 묶은 증거를 `qa/visual-report.json`에 기록한 뒤 출시 린트를 실행합니다. 변경 뒤에는 다시 빌드하고 검증해야 합니다. 종료 코드 3은 `NOT_RUN`입니다.

**통과는 자동 검사 범위만 의미합니다.** 사람이 직접 플레이하고 화면을 보며 재미와 미감을 판단해야 합니다. 3D 인간형 캐릭터는 검토 이미지 모음의 해시와 사람의 승인을 `qa/visual-signoff.json`에 기록하세요. 라이선스 방화벽은 선언된 메타데이터를 검사하므로 실제 사용 조건도 직접 확인하세요.

## 11개 타깃 프로파일

[profiles](profiles/)의 기본값입니다. Unity, Unreal, UEFN 스타터는 에디터 프로젝트에 넣을 부트스트랩 파일을 제공합니다. 웹 이외의 타깃은 각 엔진의 테스트를 사용하세요.

| 프로파일 | 용도 | 애셋 상한 | 초기 다운로드 |
|---|---|---:|---:|
| [threejs-webgl](profiles/threejs-webgl.json) | WebGL2 포털 | 2.5 MB | 5 MB |
| [threejs-webgpu](profiles/threejs-webgpu.json) | WebGPU와 WebGL2 대체 경로 | 4 MB | 15 MB |
| [phaser4](profiles/phaser4.json) | 2D 웹 아케이드 | 2 MB | 5 MB |
| [defold](profiles/defold.json) | 경량 HTML5 게임 | 2 MB | 5 MB |
| [cocos-creator](profiles/cocos-creator.json) | 미니앱 | 2 MB | 4 MB |
| [renpy](profiles/renpy.json) | 비주얼 노벨 | 4 MB | 50 MB |
| [roblox](profiles/roblox.json) | 멀티플레이 | 20 MB | 20 MB |
| [uefn](profiles/uefn.json) | 포트나이트 섬 | 25 MB | 200 MB |
| [godot4](profiles/godot4.json) | 2D·3D 인디 게임 | 15 MB | 30 MB |
| [unity6](profiles/unity6.json) | 모바일·콘솔 게임 | 20 MB | 40 MB |
| [unreal5](profiles/unreal5.json) | 고밀도 3D 월드 | 50 MB | 250 MB |

## 플래그십을 로컬에서 실행하기

[저장소](https://github.com/lidge-jun/maga)를 받은 뒤 원하는 게임을 선택하세요.

```bash
cd examples/dont-nod-off/starter
npm ci
npm run dev
```

## 설치 관리

Claude Code, Codex, Cursor, Antigravity, Gemini CLI, OpenCode를 지원합니다. 저장소에서 다음 명령으로 변경 내용을 먼저 보고 특정 클라이언트에만 설치할 수 있습니다. 마지막 명령은 삭제할 항목만 보여 줍니다. 실제로 삭제하려면 `--dry-run`을 `--yes`로 바꾸세요.

```bash
./bin/maga setup --client codex --dry-run
./bin/maga setup --client codex --yes
maga doctor --client codex
maga update --client codex --yes
maga uninstall --client codex --dry-run
```

## 레퍼런스 색인

가이드 18편 중 8편은 영어 정본과 한국어판(`.ko.md`)을 함께 제공합니다. 나머지 10편은 한국어로 읽을 수 있습니다.

| 번호 | 가이드 | English |
|---|---|---|
| 00 | [이번 빌드에 필요한 결정](references/00-user-decision-guide.ko.md) | [English](references/00-user-decision-guide.md) |
| 01 | [엔진과 프로파일 선택](references/01-engine-and-framework-router.md) | 한국어만 제공 |
| 02 | [운영체제별 WebGPU 최적화](references/02-three-os-and-webgpu-optimization.md) | 한국어만 제공 |
| 03 | **[하이브리드 모델링과 2025~2026년 사용자 의견 조사](references/03-modeling-hybrid-pipeline.ko.md)** | [English](references/03-modeling-hybrid-pipeline.md) |
| 04 | [좌표·기하·충돌 정렬](references/04-coordinates-geometry-and-physics.md) | 한국어만 제공 |
| 05 | [리깅·입력·조작감 조정](references/05-rigging-interaction-and-gamefeel.ko.md) | [English](references/05-rigging-interaction-and-gamefeel.md) |
| 06 | [퀘스트와 맵 경로 연결](references/06-narrative-quests-and-map-topology.md) | 한국어만 제공 |
| 07 | [예외 상황 재현과 QA 자동화](references/07-edge-cases-and-automated-qa.md) | 한국어만 제공 |
| 08 | [Roblox 권한과 예산 설계](references/08-roblox-ecosystem-profile.md) | 한국어만 제공 |
| 09 | [다시점 이미지 정렬](references/09-multiview-reference-pipeline.md) | 한국어만 제공 |
| 10 | [OpenStreetMap 기반 지형 제작](references/10-realworld-osm-map-pipeline.md) | 한국어만 제공 |
| 11 | [애셋 스트리밍과 프레임 시간 측정](references/11-production-optimization-stage.md) | 한국어만 제공 |
| 12 | [음향·음악·영상 제작과 출처](references/12-audio-music-and-video-pipeline.md) | 한국어만 제공 |
| 13 | [한 가지 행동으로 반복 플레이 설계](references/13-viral-fun-and-idea-to-playable.ko.md) | [English](references/13-viral-fun-and-idea-to-playable.md) |
| 14 | **[게임 아트·HUD·UI 연출](references/14-game-art-and-ui-direction.ko.md)** | [English](references/14-game-art-and-ui-direction.md) |
| 15 | [결함 수정과 월드 일관성 유지](references/15-patch-polish-and-world-integrity.ko.md) | [English](references/15-patch-polish-and-world-integrity.md) |
| 16 | **[재미의 과학과 플레이어 심리](references/16-science-of-fun-and-player-psychology.ko.md)** | [English](references/16-science-of-fun-and-player-psychology.md) |
| 17 | **[프로토타입을 스튜디오 수준으로 다듬는 실전 가이드](references/17-prototype-to-studio-quality-up-playbook.ko.md)** | [English](references/17-prototype-to-studio-quality-up-playbook.md) |

[마스터 청사진](docs/OPENGAME_MASTER_BLUEPRINT.md) · [기여 안내](CONTRIBUTING.md) · [보안](SECURITY.md) · [애셋 고지](NOTICE.md) · [MIT 라이선스](LICENSE)

제출 전에 `./bin/maga test`를 실행하세요.
