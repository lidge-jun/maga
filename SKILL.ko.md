---
name: maga
description: 11개 타깃 프로파일에서 게임을 제작하고 수정합니다. 플레이 가능한 시제품, 조작감 개선, 애셋과 라이선스 검사, 엔진 예산 관리, 출시 전 브라우저 테스트에 사용하세요.
---

# MAGA — Make Any Game Advanced

PATH의 `maga` 또는 이 스킬의 `bin/maga`를 사용하세요. 기존 `opengame` 명령도 지원합니다. [English](SKILL.md).

## 빠른 시작

**만들기 전에 이름부터 찾으세요.** 요청이 느낌이나 증상이면("점프가 억울해") 맞는 게임 개발 용어를 찾으세요. 확실하지 않으면 이 엔진의 개발자들이 뭐라고 부르는지 웹에서 검색하세요. 이 게임 규모에 필요 없는 기법은 빼세요. 그다음 `사용자의 말 → 용어 → 확인 방법`을 한 줄로 보여주고 바로 만드세요.

1. **기존 게임** — `opengame.json`과 `design/design-direction.md`를 읽고 문제를 재현한 뒤 린트를 실행하세요. 15번 가이드에 따라 기존 프로젝트를 수정하세요. 다시 초기화하지 마세요.
2. **명확한 아이디어** — 가정을 짧게 밝히고 바로 한 판을 구현하세요. 별도 문답은 건너뜁니다. 웹 2D는 Phaser, 웹 3D는 Three.js WebGL이 기본입니다.
3. **열린 요청** — 필요할 때만 `maga choices`를 제안하세요. 구현에 영향을 주는 미정 사항만 묻고 일곱 항목 전체에 답하도록 요구하지 마세요.
4. 아케이드는 한 가지 행동과 눈에 보이는 결과, 점점 높아지는 긴장감, 즉시 재도전을 먼저 구현하세요. 직접 플레이한 후 콘텐츠를 추가하세요.

## CLI 사용 예시

```bash
maga doctor
maga route --genre arcade --dimension 3d --target web-portal --fun-mode viral-mechanic
maga init ./game --profile threejs-webgl --genre arcade --dimension 3d --fun-mode viral-mechanic --with-starter
cd game
maga recipe game-feel
maga lint --project .
(cd starter && npm install && npm run build)
maga verify --project . --ship
```

`route`가 추천한 프로파일을 사용하세요. 처음 만든 프로젝트는 초안입니다. 출시 검사 전에 설계 파일을 채우고 게임을 구현하세요.

## 전체 제작 과정

1. **범위 설정** — 선택한 `profiles/*.json`을 읽고 첫 30초, 조작법, 실패와 복구, 타깃 예산을 `bible/game-bible.md`에 기록하세요. 조작 중심, 퀘스트 중심, 혼합형 중 하나를 고르고 필요한 가이드만 여세요.
2. **애셋과 미디어(A, E)** — 일반 프롭·재질·리깅·효과음을 처음부터 0→100으로 만들지 말고 무료 상업 허용 라이브러리(NVIDIA SimReady OpenUSD, Epic Fab·Quixel Megascans, Poly Haven, Kenney·KayKit·Quaternius, Mixamo, Sonniss)를 먼저 재사용한 뒤 스케일·예산·화풍을 통일하세요(가이드 03). 두 매니페스트에 출처, 생성 도구, 라이선스, 용량을 기록하고 사용 권한과 엔진 종속 여부를 확인하세요. AI 3D 메시는 모두 후처리하고 토폴로지·UV·LOD를 검사한 뒤 `postprocessed: true`를 기록하세요. 기본 도형 조립은 시제품에만 쓰세요.
3. **월드와 진행(B, C, D)** — 단위와 축, 시작점, 충돌 경계, 복구, 저장 안전성, 필요시 서버 권한을 확인하세요. 각 퀘스트 분기를 끝까지 진행하세요. 충돌·진행 불가·주요 시각 결함부터 고친 뒤 콘텐츠를 늘리세요.
4. **손맛과 아트(F, G)** — 플레이하면서 입력 타이밍과 반응, 난이도를 조정하세요. 색상 없이도 위험을 구분하게 하세요. 결과를 승차권에 표시하는 식으로 HUD와 조작부를 세계관에 맞추세요. 휴대폰에서 실루엣과 대비, 터치 영역을 확인하세요.
5. **성능(Gate 5)** — 해당하는 다시점 참조, 지형 데이터, 스트리밍, 프레임 예산을 확인하세요. 타깃 기기에서 측정하세요.
6. **출시** — 모든 타깃에서 `maga lint --project . --ship`을 실행하세요. 웹은 다시 빌드하고 `maga verify --project . --ship`부터 실행하세요. CDP로 Chrome이나 Edge에 입력을 보내 플레이 진행과 게임 캔버스, 런타임 오류를 검사하고 해시로 연결한 증거를 `qa/visual-report.json`에 기록한 뒤 출시 린트를 실행합니다. Node 22 이상과 로컬 브라우저가 필요합니다. 종료 코드 3은 `NOT_RUN`으로 보고하세요. 다른 타깃은 각 엔진의 테스트를 사용하세요.

**PASS는 검사한 항목만 통과했다는 뜻입니다.** 린트와 검증기는 알려진 빌드 결함과 부실한 구현을 걸러냅니다. 화면과 재미는 사람이 직접 판단해야 합니다. 에이전트는 스스로 승인하지 마세요. 3D 인간형 캐릭터는 사람의 승인을 검토 이미지 모음의 해시와 함께 `qa/visual-signoff.json`에 남기세요. 실행 결과와 남은 결함, 승인 대기 항목을 보고하세요.

## 필요할 때 여는 가이드

| 번호 | 작업 |
|---|---|
| 00 | [이번 빌드에 필요한 결정](references/00-user-decision-guide.ko.md) |
| 01 | [엔진과 프로파일 선택](references/01-engine-and-framework-router.md) |
| 02 | [운영체제별 WebGPU 최적화](references/02-three-os-and-webgpu-optimization.md) |
| 03 | **[무료 에셋 재사용, 하이브리드 모델링과 2025~2026년 의견 조사](references/03-modeling-hybrid-pipeline.ko.md)** |
| 04 | [좌표·기하·충돌 정렬](references/04-coordinates-geometry-and-physics.md) |
| 05 | [리깅·입력·조작감 조정](references/05-rigging-interaction-and-gamefeel.ko.md) |
| 06 | [퀘스트와 맵 경로 연결](references/06-narrative-quests-and-map-topology.md) |
| 07 | [예외 상황 재현과 QA 자동화](references/07-edge-cases-and-automated-qa.md) |
| 08 | [Roblox 권한과 예산 설계](references/08-roblox-ecosystem-profile.md) |
| 09 | [다시점 이미지 정렬](references/09-multiview-reference-pipeline.md) |
| 10 | [OpenStreetMap 기반 지형 제작](references/10-realworld-osm-map-pipeline.md) |
| 11 | [애셋 스트리밍과 프레임 시간 측정](references/11-production-optimization-stage.md) |
| 12 | [음향·음악·영상 제작과 출처](references/12-audio-music-and-video-pipeline.md) |
| 13 | [한 가지 행동으로 반복 플레이 설계](references/13-viral-fun-and-idea-to-playable.ko.md) |
| 14 | **[게임 아트·HUD·UI 연출](references/14-game-art-and-ui-direction.ko.md)** |
| 15 | [결함 수정과 월드 일관성 유지](references/15-patch-polish-and-world-integrity.ko.md) |
| 16 | **[재미의 과학과 플레이어 심리](references/16-science-of-fun-and-player-psychology.ko.md)** |
| 17 | **[프로토타입을 스튜디오 수준으로 다듬는 실전 가이드](references/17-prototype-to-studio-quality-up-playbook.ko.md)** |
