# Reference 15 — Post-Playable Patch Governance, Anti-Sprawl & World Integrity

> 영문 정본: [15-patch-polish-and-world-integrity.md](./15-patch-polish-and-world-integrity.md)
>
> **목적:** 게임이 처음 플레이 가능해진 뒤("더 낫게 만들어줘" 반복 패치 단계) 자율 개발 루프가 **핵심 결함(수직좌표 불일치·끼임·어색한 달리기·이상한 얼굴)을 방치한 채 불필요한 장식/프롭만 무질서하게 늘리는 실패("프롭 스팸 / 유휴 워커·GPU 가동병")**를 구조적으로 차단합니다. 1-shot 아케이드 게임(`cheese-dash`, `push-it-cat`, `dont-nod-off`)에는 추가 서류를 요구하지 않고, **반복 패치(`design/patch-spec.json`)·실존 도시(`realworld-osm`)·랜드마크/휴머노이드 3D 프로젝트**에만 조건부로 작동합니다. 아케이드 게임도 실제 플레이 검증과 정직한 사람 승인 상태 표시는 필요합니다(4절).

---

## 1. Defect-First 패치 거버넌스 & 안티-스프롤 (MAGA 하우스 정책)

> **출처 정직성 표기:** 실제 상업 스튜디오(예: CDPR 1.5/1.6, Rockstar 타이틀 업데이트)는 종종 콘텐츠와 버그 픽스를 혼합 출하합니다. 다만 *Rainbow Six Siege* Operation Health(3개월 픽스 전용, 시즌 연기), *No Man's Sky*(Foundation 전 6주간 7회 안정화 패치), BBC 베타/RC 게이트(P1 0건), Rare(그린 빌드만 제출), *The Witcher 3* 맵 마커 회고(Paweł Sasko — "비어 보인다는 이유만으로 채우지 말라")의 교훈을 바탕으로, MAGA는 아래 **결함 우선 잠금 규칙을 MAGA 자체 하우스 정책(House Policy)**으로 강제합니다.

### 1.1 패치당 단일 유형 선언 (`design/patch-spec.json`)
- 모든 반복 패치는 **6종 중 정확히 1가지 `patchType`**만 선언합니다(`PATCH_TYPE_INVALID`):
  - `HOTFIX`: 크래시·세이브 손상·진행 불가(P0) 긴급 복구
  - `STABILITY`: 수직좌표·끼임·충돌·물리·메모리·성능 안정화(P0/P1)
  - `POLISH`: 달리기/조작감·캐릭터 얼굴·카메라·조명·UI 가독성 개선(P1/P2)
  - `SUBTRACT`: 불필요한 장식·중복 시스템·고아 에셋 삭제 및 단순화
  - `REWORK`: 기존 핵심 루프·생성기·데이터 스키마의 근본 재설계
  - `CONTENT`: 신규 스토리·미션·퀘스트·실존 근거가 있는 장소/오브젝트 추가
- 혼합 요구가 생기면 **한 패치에 섞지 않고 결함 패치 먼저, 콘텐츠 패치 나중에** 분리합니다.

### 1.2 P0/P1 잠금 및 "유휴 워커·GPU 가동병" 차단 (`PATCH_SPRAWL_BLOCKED`)
- **심각도 정의:**
  - **P0:** 크래시, 세이브 유실, 시작/완료 불가, 맵 낙하/영구 끼임
  - **P1:** 진행 차단, 출입문/지형 수직 단차 절벽, 플레이어/랜드마크 가림, 실존 랜드마크 누락·오배치, 명백히 깨진 캐릭터 얼굴·달리기
  - **P2:** 눈에 띄지만 우회 가능
  - **P3:** 미세 장식·미용
- **잠금 규칙:** `openP0Count > 0` 또는 `openP1Count > 0`인 동안 **`patchType == "CONTENT"` 및 `addedDecorativeProps > 0`을 즉시 차단**합니다. (기존 깨진 에셋의 수정·교체·삭제는 허용)
- **유휴 리소스 금지 원칙:** `koreauni-gta` 회고에서 확인됐듯, 빈 워커나 유휴 GPU를 놀리지 않으려고 장식 프롭 배치를 계속 배정하면 수백 커밋이 쌓여도 P0/P1 수직좌표·끼임 결함이 방치됩니다. **P0/P1이 열려 있으면 유휴 워커는 결함 수정·재현 테스트에 투입하거나 작업을 중단합니다.**
- **수치 조작 금지:** P0/P1을 0으로 맞추기 위해 버그를 임의로 연기(defer)하지 않으며, 연기된 결함 건수는 반드시 보고합니다.

### 1.3 허용되는 확장(스토리·미션 깊이) vs 금지되는 확장(장식 스팸)
- **"더 낫게 만들어줘" ≠ 무질서한 프롭/기능 증식.**
- 신규 `CONTENT`는 아래 3가지 중 최소 1가지를 충족하고, 기준 퀄리티로 완주 가능하며, 기존 기능과 중복되지 않아야 합니다:
  1. **스토리·선택·결과(Story / Choice / Consequence):** 캐릭터 서사, 퀘스트 분기, 캠퍼스/세계관 생활감을 깊게 만드는 미션
  2. **코어 판타지 강화(Core Fantasy):** 게임의 핵심 재미 루프를 직접 강화하는 상호작용
  3. **관측된 플레이어 요구(Observed Player Need):** 실제 플레이테스트에서 드러난 결핍 해결(예: *Cyberpunk 2077* 메트로)
- **"맵이 비어 보인다"는 프롭 추가의 정당한 사유가 아닙니다.** 플레이테스트 발견 사항은 추가보다 **수정·분리·단순화·삭제(`SUBTRACT`)**를 우선 검토합니다. (Sean Murray: "플레이어는 문제를 짚는 데는 옳지만, 해결책은 개발자가 설계해야 한다.")

### 1.4 실존 장소 프롭 출처 등급 (`WORLD_PROP_UNSOURCED`)
`worldSource == "realworld-osm"` 프로젝트에서 모든 프롭 배치(`world/world-spec.json`의 `props[]` 및 코드 내 배치 테이블)는 아래 출처 등급(`sourceGrade`)을 명시해야 합니다:
- `verified`: 실존 장소 사진·지도·현장 실측(`sourceEvidence`: URL/파일명·촬영/조사일·좌표)으로 확인됨
- `inferred`: 실존 도로·보도·캠퍼스 규격상 합리적으로 추론되는 기능 시설(가로등·신호등·표지판 등, 배치 규칙·제거 조건 명시)
- `invented`: 실존 장소에 없는 창작 장식 — **`realworld-osm`에서는 퀘스트/스토리 필수 소품으로 명시 승인되지 않는 한 금지(`WORLD_PROP_UNSOURCED`)**
- **근거가 없으면 비워 두거나 생략합니다.** 절대 범용 장식(예: 출처 없는 가챠 기계·해시계·종각 등)으로 빈 공간을 채우지 않습니다.
- 절차적 배치는 규칙 기반 대량 요소(교통, 가로수, 도로변 >50~100개 인스턴스)에만 허용하며, 랜드마크와 장소 고유 구조물은 수작업 + 도로/보도/수면/출입문 배제 마스크(Exclusion Mask)를 적용합니다.

---

## 2. 단일 수직 기준면(Single Vertical Datum) & 생성 파일 정합성

### 2.1 단일 기준면 및 고정 베이크 순서
- 월드 전체의 고도 좌표는 단일 수직 기준면 `Y = height - siteDatum`을 따릅니다.
- **고정 베이크 순서** (*Ghost Recon Wildlands*, GDC 2017 계층 순서 준용):
  ```text
  1. bare-earth DEM
  2. road stamp (절토/성토 + 경사 평탄화)
  3. building pad (건물 기초 패드)
  4. terrain holes (지하·실내 개구부)
  5. meshes + physics colliders (지형·랜드마크·충돌체)
  6. props (최종 확정 표면 레이캐스트 접지)
  ```
- **셀당 단일 높이 소유권:** 한 지면 셀의 최종 높이를 소유하는 레이어는 오직 하나입니다. 지형·광장·도로 패치가 수정되면 **해당 영역 및 반경 15m 접근로와 겹치는 모든 랜드마크의 입구·바닥·충돌체 감사를 반드시 재실행**합니다. (중앙광장 지형 하강 커밋 `9b7ecb9b` 후 SK 미래관 원점이 6.7m에 남아 3.28m 절벽이 생긴 사고 재발 방지)
- **출입문 기준 바닥 결정:** 경사지 랜드마크의 1층 바닥(`finishedFloorY`)은 부지 최고점이 아니라 **주 출입구 외부 보행면(`primary-entrance-pedestrian-surface`)**에서 도출하며, 지반 높이가 다른 보조 출입구는 반드시 계단(디딤판 ≥279mm, 단높이 102~178mm) 또는 경사로로 연결합니다.

### 2.2 수직 오차 허용치 (`WORLD_VERTICAL_DATUM_MISMATCH`, `COLLISION_SEAM_UNVERIFIED`)
- `landmarks[]` 각 출입구에서:
  - **시각 문턱 vs 물리 바닥:** `|visualDoorY - physicsFloorY| <= 0.03m` (3cm, ADA 문턱 기준 13mm 권장)
  - **충돌 메시 vs 지형/보도 그리드:** `|collisionMeshY - terrainGridY| <= 0.05m` (5cm, 보행면 권장 2cm)
  - **도로-인도-랜드마크 접근 검증:** 모든 출입문은 **외부 도로 8m 이상 지점(`doorwayWalkCheckFromRoadM >= 8.0`)에서 실제 출하 플레이어 컨트롤러로 실내 진입·퇴장 왕복**을 통과해야 하며, 도중 **자동 구조(`autoRescueCount`)가 0회**여야 합니다. 문 앞 패드 위에서만 시작하는 테스트는 절벽을 놓치므로 무효입니다.

### 2.3 생성 파일 정합성 (`PATCH_GENERATED_FILE_HAND_EDIT`)
- `"Do not edit"` 표시가 있거나 생성기 스크립트가 만드는 파일(랜드마크 배치/바닥 스펙/충돌 메타 등)을 **수동 패치하는 것을 금지**합니다.
- 반드시 생성기를 고치고 재생성하며, 생성 파일은 신선한 생성기 실행 결과와 바이트/트리 수준에서 일치해야 합니다.

---

## 3. 실데이터 풀번들 Soak QA, "원래 실패" 금지 & 사람 시각 승인

### 3.1 풀번들 데이터 필수 (`SOAK_MIRROR_INCOMPLETE`, `TRAVERSAL_STUCK_FOUND`)
- 코드-온리 미러나 스텁 상가/충돌 데이터로 통과시킨 공간 배치·이동 검증은 무효입니다.
- `qa/soak-report.json`은 반드시 **`dataCompleteness == "full-bundle"`** 및 `missingDataModules: []` 상태에서 실제 출하 컨트롤러로 실행해 `stuckEvents == 0`, `doorwayBlockedCount == 0`, `autoRescueTriggers == 0`을 기록해야 합니다.
- 누락된 데이터(예: 로컬 상가 문 실측, 랜드마크 충돌 메시)가 있으면 통과 처리하지 않고 **`NOT RUN`**으로 기록하며 `--ship` 출시를 차단합니다.

### 3.2 테스트 규율 3원칙
1. **결함 존재 Assert 금지:** 테스트가 `defects > 0` 또는 특정 알려진 P0가 "여전히 존재함"을 통과 조건으로 삼으면 회귀 감지가 무력화됩니다. P0는 0건, P1은 소유자·만료일이 있는 명시적 웨이버 외에는 감소만 허용합니다.
2. **"main에서도 원래 실패하던 것" 금지:** 기존 `main`의 실패는 면죄부가 아닙니다. 베이스라인 실패가 발견되면 신규 장식 작업을 멈추고 해당 결함부터 격리·수정합니다.
3. **테스트된 정확히 그 빌드만 출하:** 마지막 리빌드·아트 패스(*Portal 2*, *Baldur's Gate 3* Hotfix 4 교훈) 이후에는 반드시 핵심 회귀와 시각 검증을 재실행합니다.

### 3.3 실행형 검증 하네스(`maga verify`) · 리포트 위조/노후화 차단 & 사람 시각 승인
- **손으로 쓴 가짜 리포트 & 노후 리포트 차단 (`QA_REPORT_INCOMPLETE`, `QA_REPORT_UNBOUND`, `QA_REPORT_STALE`, `QA_EVIDENCE_MISMATCH`):**
  - `qa/soak-report.json`·`qa/character-metrics.json`에서 필수 숫자·객체 필드가 빠지면 `0`으로 간주하지 않고 즉시 **`QA_REPORT_INCOMPLETE` (`ERROR`)**로 거부합니다.
  - `maga verify --project <dir> [--url <url>] [--browser <path>] [--ship] [--json]`는 npm 의존성 0개인 Node CDP 프로브(`scripts/cdp_probe.mjs`)로 실제 빌드를 구동하고, 소스·설계 파일의 결정론적 **`buildContentSha256`**(`node_modules/`, `.git/`, `qa/` 제외)과 캡처 PNG의 **`evidenceHashes`**를 리포트에 바인딩합니다.
  - 브라우저 바이너리가 없으면 자동 설치하지 않고 **`exit 3` (`NOT_RUN`)**로 종료하며 가짜 시각 리포트를 생성하지 않습니다. 소프트웨어 렌더러(`SwiftShader` 등)에서는 `rendererType: "software"`를 기록하고 프레임 타임 p95 게이트를 면제합니다(GPU 16.7ms vs SwiftShader 50ms 왜곡 방지).
  - **정직한 보안 경계 (SLSA 1.2):** 에이전트가 읽을 수 있는 로컬 서명 키는 위조를 막지 못하므로 가짜 서명 키를 두지 않습니다. 해시는 노후화·단순 편집을 차단하고, 진짜 변조 방지는 CI에서 `maga verify --ship`을 처음부터 재실행해 보증합니다.
  - **코드 내 프롭 인벤토리:** `world-spec.json`뿐 아니라 `src/places/*/sites.ts` 등 코드에 직접 선언된 배치도 인벤토리로 추출하며, 파싱 불가 모듈은 `0`으로 숨기지 않고 `opaque`로 정직 보고합니다.
- **사람 시각 최종 승인 (`HUMAN_VISUAL_SIGN_OFF_PENDING`, `QA_EVIDENCE_MISMATCH`):**
  - 수치 테스트는 **명백한 불량을 거절(Reject)**할 수는 있어도, **사람 눈에 자연스러운지 승인(Accept)**할 수는 없습니다.
  - `maga verify`는 항상 `humanVisualSignOff: "pending"`만 기록합니다. 사람 승인은 **컨택트 시트 PNG SHA-256 해시에 바인딩된 별도 `qa/visual-signoff.json`**에 기록해, 스크린샷이 바뀌면 옛 승인이 자동 무효화(`QA_EVIDENCE_MISMATCH`)됩니다.
  - **에이전트는 자기 자신이 생성한 참조 이미지나 시각 결과를 승인(`approved`)으로 표기할 수 없습니다.** 사람 확인 전에는 반드시 `pending`으로 두고 최종 보고에 **`NOT RUN: human visual sign-off`**를 명시합니다.

---

## 4. v1.4.0 출시 규칙

### 4.1 실제로 플레이해 보는 검증

타이틀 화면이 뜬다고 게임이 돌아가는 것은 아닙니다. `maga verify`(별칭 `maga playtest`)는 다음을 수행합니다.

1. 대기 상태를 캡처하고 `window.__MAGA_QA__` 또는 기존 `window.__OPENGAME_QA__`를 읽습니다.
2. `qa.start()`, `[data-testid="start"]` 같은 시작 버튼, Space와 Enter로 게임을 시작합니다.
3. 실제 키를 입력하고 `fixedTicks`의 변화량인 `ticksDelta`를 측정합니다. 훅이 없는 페이지는 애니메이션 프레임을 봅니다.
4. `qa.retry()`가 있으면 호출해 실행 또는 대기 상태로 돌아오는지 확인합니다.
5. `<canvas>` 영역만 따로 검사합니다. HTML 글자로 빈 게임을 가릴 수 없습니다.

| 코드 | 뜻 |
|---|---|
| `PLAY_LOOP_STALLED` | 대기 화면을 벗어나지 못했거나, 시작과 입력 뒤에도 시뮬레이션이 진행되지 않음 |
| `RETRY_RESET_FAILED` | 재도전 훅이 실행·대기 상태로 돌려놓지 못함 |
| `BLANK_OR_UNIFORM_FRAME` | 전체 화면이 거의 한 가지 색 |
| `BLANK_OR_UNIFORM_CANVAS` | 주변 HTML은 보이지만 캔버스가 한 가지 색 |
| `ZERO_DRAW_CALLS`, `RENDER_LOOP_STALLED`, `SIMULATION_STALLED` | 렌더러가 아무것도 그리지 않았거나 루프가 멈춤 |
| `EXTERNAL_URL_NOT_SHIPPABLE` | `--url` 검사는 로컬 소스와 연결할 수 없으므로 `--ship`을 만족하지 않음. 저장된 리포트는 린터가 `VISUAL_REPORT_EXTERNAL_URL`로 알림 |

웹 게임은 실제 상태를 담은 작은 훅을 제공합니다.

```ts
interface MagaQa {
  readonly status: string;
  readonly fixedTicks: number;
  start(): void;
  retry(): void;
}

declare global { interface Window { __MAGA_QA__?: MagaQa } }

export function installQa(game: { status: string; tick: number; start(): void; retry(): void }): void {
  window.__MAGA_QA__ = {
    get status() { return game.status; },
    get fixedTicks() { return game.tick; },     // advance only inside the fixed step
    start: () => game.start(),
    retry: () => game.retry(),
  };
}
```

검사를 통과하려고 타이머나 렌더 콜백에서 `fixedTicks`를 올리지 않습니다. 프로브는 게임이 돌아가는지만 확인합니다. 난이도 균형, 편안함, 재미는 사람이 봐야 합니다.

### 4.2 모든 AI 3D 메시에 정제 증거 필요

`maga lint --ship`은 Tripo, Meshy, TRELLIS, Rodin, Hyper3D, OpenModeling 결과물을 포함한 **출하 AI 3D 메시 전체**에 `"postprocessed": true`를 요구하고, 없으면 `RAW_AI_MESH_UNPROCESSED`를 냅니다. 새 프로젝트는 계획만 있는 메시에 `"pending"`을 기록하며, 초안에서는 `AI_MESH_POSTPROCESS_PENDING`(`WARNING`)이 나오고 출시 때는 실패합니다. 정제하고 확인한 뒤에만 기록합니다. 프로시저럴 메시와 `i2i` 스프라이트는 이 규칙의 대상이 아닙니다. [Reference 03](./03-modeling-hybrid-pipeline.ko.md)을 참고하세요.

### 4.3 휴머노이드가 없는 게임의 사람 승인

장난감, 동물, 차량, 2D 게임은 달리기와 얼굴 수치를 건너뜁니다. 사람의 판단까지 건너뛰는 것은 아닙니다.
- `--ship`에서 `qa/visual-signoff.json`이 없거나 대기 중이면 **`HUMAN_VISUAL_SIGN_OFF_PENDING`이 `INFO`로** 표시됩니다. 명령은 여전히 0으로 끝날 수 있습니다.
- 3D 휴머노이드에서는 출시 때 같은 코드가 계속 `ERROR`입니다.
- 이 메시지가 함께 나온 종료 코드 0은 **"자동 검사는 통과했고 사람은 아직 시각 결과를 승인하지 않았다"**는 뜻입니다. 릴리스 노트와 보고서에도 그대로 적습니다.

### 4.4 에스컬레이션은 실제로 실행되어야 함

Gate F는 코어나 런타임 코드가 선언한 에스컬레이션을 호출하는지 확인합니다. `design/fun-spec.json`, 주석, 쓰지 않는 파일에만 있는 값은 인정하지 않습니다. 린터는 `FUN_ESCALATION_NOT_WIRED`를 초안에서 `WARNING`, `--ship`에서 `ERROR`로 알립니다. `FUN_ESCALATION_MISSING`은 설계에 적힌 비트 자체가 부족하다는 뜻입니다.

---

## 5. 참고용 대표 게임

| 게임 | 루프 | 살펴볼 점 | 조건부 규칙 |
|---|---|---|---|
| [`examples/dont-nod-off`](../examples/dont-nod-off/) (지하철 2호선 졸지 마) | 좌우 입력과 커피 한 모금으로 졸린 직장인의 고개를 세운다 | 2.5D 진자 장난감, 기준 이미지 하나로 만든 `i2i` 아트, 승차권 형태의 결과 화면 | 휴머노이드, OSM, 랜드마크, 패치 명세 게이트 면제 |
| [`examples/push-it-cat`](../examples/push-it-cat/) | 책상 위 물건을 밀다가 집사가 보면 멈춘다 | 구아슈 디오라마 속 누르고 떼는 긴장감 | 동일 |
| [`examples/cheese-dash`](../examples/cheese-dash/) | 몸이 잘려 나가는 동안 주방 칼날을 피한다 | 눈에 보이는 손실을 체력으로 쓰는 3D | 동일 |

### `dont-nod-off` 자세히 보기
- **스테이지:** 다섯 단계가 22, 30, 36, 42, 48초 이어집니다. 실패 각도는 47°, 45°, 43°, 41°, 38°로 좁아집니다. 완만한 흔들림에서 시작해 커브와 급정거, 연속 커브, 가짜 정차, 기침 충격이 차례로 더해집니다.
- **실패:** 부딪히면 히트스톱 85ms와 여운 380ms가 이어지고, 단속표에 실제로 남은 거리가 찍힙니다. 히트스톱은 여운 분기보다 먼저 줄어들어 멈춘 채 남지 않습니다.
- **가독성:** `design/visual-spec.json`의 목표는 플레이어 `ΔL* 28`, 위협 `ΔL* 32`입니다. 위협은 색에 모양, 움직임, 위치 또는 명도, 소리를 겹칩니다.
- **아트:** 로컬 `i2i` 파일 13개가 객차, 몸통, 머리 표정 셋, 이웃 둘, UI 여섯 개를 이룹니다.
- **표정과 자세가 상태를 전달합니다.** 말똥한 얼굴이 졸린 얼굴을 거쳐 기절한 얼굴로 바뀌고, 막대에 기대지 않아도 각도로 위험이 보입니다.

이 게임들은 제작 과정의 예시입니다. 새 게임이 재미있다는 보증은 아닙니다. 통과했다고 인용하기 전에 현재 리포트를 확인하세요.

---

## 6. `maga lint --ship` 계약 요약 (2계층 스코핑)

| 파일 / 트리거 조건 | Draft (`maga lint`) | Ship (`maga lint --ship`) | 1-shot 아케이드 영향 |
|---|---|---|---|
| `world/world-spec.json` (`props[]` 미등록 `assetId`) | `WORLD_PROP_ASSET_UNKNOWN` (`ERROR`) | `ERROR` | 유효 매니페스트 사용 시 0건 |
| `worldSource == "realworld-osm"` | `OSM_ROAD_CLEARANCE_UNVERIFIED`, `WORLD_PROP_UNSOURCED` (`WARNING`) | `ERROR` | 미적용 (0건) |
| `landmarks[]` 존재 | `WORLD_VERTICAL_DATUM_MISMATCH` (`ERROR`), `COLLISION_SEAM_UNVERIFIED` (`WARNING`) | 모두 `ERROR` | 미적용 (0건) |
| `design/patch-spec.json` 존재 (opt-in) | `PATCH_TYPE_INVALID`, `PATCH_SPRAWL_BLOCKED`, `PATCH_GENERATED_FILE_HAND_EDIT` (`ERROR`) | `ERROR` | 미적용 (0건) |
| `realworld-osm` 또는 `landmarks[]` + `qa/soak-report.json` | 파일 존재 시 `SOAK_MIRROR_INCOMPLETE` / `TRAVERSAL_STUCK_FOUND` / `QA_REPORT_INCOMPLETE` (`ERROR`), 해시 누락·불일치 `QA_REPORT_UNBOUND` / `QA_REPORT_STALE` (`WARNING`) | 미존재 시 `SOAK_REPORT_MISSING` (`ERROR`), 해시 불일치 `ERROR` | 미적용 (0건) |
| `humanoid: true` 3D 에셋 + `qa/character-metrics.json` | 필수 필드 누락 `QA_REPORT_INCOMPLETE` (`ERROR`), `GAIT_METRIC_OUT_OF_RANGE` / `FACE_QUALITY_DEFECT` / `HUMAN_VISUAL_SIGN_OFF_PENDING` (`WARNING`) | 미존재 시 `CHARACTER_METRICS_MISSING` (`ERROR`), 위 항목 모두 `ERROR` | 미적용 (0건) |
| 휴머노이드가 없고 `qa/visual-signoff.json`이 없거나 대기 중 | 없음 | `HUMAN_VISUAL_SIGN_OFF_PENDING` (`INFO`) | **적용**, 종료 코드는 바뀌지 않음 |
| `"postprocessed": true`가 없는 출하 AI 3D 메시 | 값이 false이거나 Tripo·Meshy에 필드가 없으면 `RAW_AI_MESH_UNPROCESSED` (`CRITICAL`). 계획 단계 메시는 `AI_MESH_POSTPROCESS_PENDING` (`WARNING`) | `RAW_AI_MESH_UNPROCESSED` (`CRITICAL`) | 프로시저럴·스프라이트 게임 0건 |
| `qa/visual-signoff.json` 존재 | PNG 해시 불일치 시 `QA_EVIDENCE_MISMATCH` (`ERROR`) | `ERROR` | 미적용 (0건) |
| 웹 스타터(`threejs-webgl`/`threejs-webgpu`/`phaser4`) + `qa/visual-report.json` | 미존재 시 통과 (초안) | 미존재·실패·노후 시 `VISUAL_REPORT_MISSING` / `VISUAL_REPORT_FAILED` / `QA_REPORT_STALE` (`ERROR`). 플레이 루프가 멈추면 `PLAY_LOOP_STALLED` | `maga verify --ship`으로 일괄 통과 |
| `opengame.json` `optimizationStage` vs `world-spec.json` | 모순 시 `CONFIG_WORLD_CONTRADICTION` (`WARNING`) | `ERROR` | 실설정 일치 시 0건 |
| `visualTier: "greybox-primitive"` / `pipeline: "primitive-assembly"` | `PRIMITIVE_ASSEMBLY_SHIP_BLOCKED` (`WARNING`) | `ERROR` | 실에셋 완성본 0건 |
| `quest-graph.json` (`setsFlags` 선언 시) | `QUEST_FLAG_UNREAD` (`WARNING`) | `ERROR` | 미적용 (0건) |
| `qa/city-visual-report.json` / `cityVisualAudit` 존재 | `CITY_FACADE_OR_SHADOW_DEFECT` (`WARNING`) | `ERROR` | 미적용 (0건) |

프로젝트 설정 파일은 `maga.json` 또는 기존 `opengame.json`입니다.

---

## 관련 문서
- 실존 OSM/DEM 지형·출입구 수직 정합: [`references/10-realworld-osm-map-pipeline.md`](./10-realworld-osm-map-pipeline.md)
- 휴머노이드 달리기 생체역학 & 얼굴 품질 게이트: [`references/05-rigging-interaction-and-gamefeel.ko.md`](./05-rigging-interaction-and-gamefeel.ko.md)
- 실 컨트롤러 Soak 봇 & 자동 QA 규율: [`references/07-edge-cases-and-automated-qa.md`](./07-edge-cases-and-automated-qa.md)
- `koreauni-gta` 실전 장애·포스트모템 어댑터: [`adapters/koreauni-webgpu.md`](../adapters/koreauni-webgpu.md)
- OpenModeling 얼굴 보호 데시메이션 & LOD0 규칙: [`adapters/openmodeling.md`](../adapters/openmodeling.md)
