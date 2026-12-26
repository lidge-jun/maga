# Reference 07 — User Edge-Cases, Defensive Primitives & 3-Tier Automated QA

> 근거: 8대 게임 브레이킹 엣지케이스 방어 패턴, `koreauni-gta` 55미션/27이벤트 자동 좌표 감사·Playwright CDP 하네스, CTL 소프트락 증명·EA SEED·BiFuzz·TITAN·SMART 논문.

---

## 1. 게임 브레이킹 엣지케이스 8대 분류 & 코어 런타임 방어 규약

OpenGame은 아래 8가지를 사후 버그 픽스가 아니라 **런타임 불변식(Defensive Game Primitives)** 으로 기본 내장한다.

| # | 엣지케이스 | OpenGame 필수 방어 패턴 |
|---|---|---|
| 1 | **맵 이탈(OOB) / 벽 뚫기 / 무한 낙하** | Fixed Timestep + 고속체/얇은 벽 선택적 CCD + 4면 `boundary_wall` + `kill_plane`(지형 아래 임계면에서 마지막 안전 지면 `+0.3m` 자동 복구, `stats.rescued == 0` 불변식) + 3초 이상 낙하·진동 시 `unstuck_rescue` |
| 2 | **핵심 NPC 살해·적대·방해** | 3중 정책 중 택1 강제: ① `essential: true` 불사 ② `fallbackProxy`(시체 쪽지·단말기·대리 NPC 이관, *Fallout: NV*) ③ `failForwardQuests`(실패가 대체 루트 자동 개방) |
| 3 | **시퀀스 브레이킹** | 이벤트 순서 트리거 금지 → **`stateBasedTracking: true`** (이미 아이템 획득·보스 처치 시 수주 즉시 완료/반응 대사 분기) |
| 4 | **소프트락 (진행 불가)** | 필수 아이템 `non_droppable/non_sellable` + 분실 시 Lost & Found 복구 + 차량 대파 시에도 출력 ≥50% 유지(`koreauni-gta`) + 정적 Quest DAG 도달성·사이클·막다른 노드 0건 증명 |
| 5 | **물리 버그 / 차량·기물 끼임** | 최대 속도/임펄스 클램프, 차량 전복 복구(Flip), 20초 정지 AI 차량 시야 밖 재활용, 보행 통로 폭·천막 머리 위 높이 검증, 진입 불가 건물 목적지는 최근접 도로 포탈 배치 |
| 6 | **경제 악용 / 아이템 복제(Duping)** | `Transaction Lock` + 멱등 전이 + **[인벤토리 차감 커밋 → 월드 오브젝트 생성 → 저장 허용]** 원자 순서 강제 (Roblox: ProfileStore 세션 락 + ProcessReceipt 멱등 커밋) |
| 7 | **연타 / 동시입력 / 일시정지 꼼수** | FSM 전이 가드 + Input Buffer + 쿨다운 타임스탬프 일원화 + Pause 시 시뮬레이션 틱 완전 동결 |
| 8 | **세이브/로드 상태 꼬임·손상** | **Atomic Save**(`save.tmp` 쓰기/플러시 → `rename` 스왑) + `schemaVersion` 순차 마이그레이션 + 로드 시 불변식 검증·안전 폴백 + 트랜잭션 중 저장 금지 |

---

## 2. 3계층 자동 QA 파이프라인 (기존 스모크 테스트와의 차별화)

기존 AI 게임 스킬(`threejs-game-skills`, `GameFactory-3A`)은 대부분 "키 몇 개 눌러 크래시 안 나는지" 확인하는 스모크 수준에 머문다. OpenGame은 **3계층 자동 검증**을 표준화한다.

### Tier 1 — 정적 형식 검증 & 결정론적 린트 (0-cost, 수학적 확실성)
- **`opengame_lint.py`:** 에셋 예산/라이선스 방화벽 + 월드 좌표계/경계/겹침/경사도 + Quest DAG BFS 도달성/DFS 사이클/소프트락 막다른 노드/NPC 보호 + 필수 안전 가드 검사.
- **이론적 기반:** **Ludocore** (Event Calculus / ASP 도달성 증명), **CTL Model Checking** (Mawhorter & Smith, FDG 2021 — *Super Metroid* 소프트락 검출), **Directed Region Graph Topological Softlock Analysis** (2024~2026).

### Tier 2 — 헤드리스 결정론적 상태 머신 퍼징 (초당 수천 틱)
- 게임 코어를 렌더링과 분리된 순수 함수(`next = update(state, action)`) + 시드 RNG로 구현.
- `fast-check`(TS) / `Hypothesis`(Python) / `Lune`(Roblox)로 수만 회 무작위 액션(드롭·거래·세이브/로드·연타·시퀀스 점프)을 주입해 체력 음수, 아이템 복제, 도달 불가 상태를 탐지하고 **최소 재현 시퀀스로 자동 Shrinking**.
- `koreauni-gta` 사례: 55개 스토리 미션 중첩 좌표를 전수 감사(경계 10m·벽 0.6m·구멍 1m·수면 여유 + 스폰 탈출 보행)하고 27종 동적 이벤트를 헤드리스 물리+키 입력으로 전수 완주 검증.

### Tier 3 — Curiosity / LLM / E2E 런타임 플레이테스트
- **학술 기반:**
  - **EA SEED Curiosity-Driven RL** (CoG 2021, `arXiv:2103.13798`): 상태 참신성 최대화로 3D 맵 구석·충돌 결함 탐색.
  - **Wuji** (NetEase Fuxi, ASE 2019): 진화+DRL 다목적 커버리지 탐색.
  - **BiFuzz** (2025, `arXiv:2508.02144`): 오픈월드 2단계 이동 경로 변이 퍼저(끼임·경계 버그 탐지).
  - **TITAN** (2025, `arXiv:2509.22170`) & **SMART** (2025, `arXiv:2512.12706`): 코드 AST Diff 기반 LLM-가이드 RL 커버리지 플레이테스트.
- **엔진별 실행 드라이버:**
  - **Web:** Playwright + `?test=1&seed=...` + `window.__GAME_DIAGNOSTICS__` + **CDP 직접 캡처**(`page.screenshot()` DPR 리셋 회피) + iOS HTTPS 실기기 계측.
  - **Roblox:** Lune Jest-Luau CI + **내장 Studio MCP(34개 도구)** (`start_stop_play`, `character_navigation`, `user_keyboard_input`, `screen_capture`, `/console` RAM ≤800MB).
  - **Godot / Unity / Unreal:** GdUnit4 / GUT (`--headless`), Unity Test Framework + CLI 1.0 + AltTester, Unreal Automation & Gauntlet.

---

## 3. 오픈월드 전수 끼임(Soak) QA & 테스트 무결성 불변식 (`qa/soak-report.json`)

> `koreauni-gta` 실측 교훈: `full_traversal_audit.test.ts`가 P0 151건·P1 10,278건을 발견하고도 "결함 > 0"을 assert하여 통과했고, 공개 미러에서 `assets-src/city/shops` 6파일이 빠져 원격 프롭 배치들이 실 상가 문을 막은 채 통과했다.

1. **NavMesh 봇 단독 검증 금지 — 실 컨트롤러 경로 봇 + Flood Fill 병행:** NavMesh 경로만 따라가는 봇은 충돌체·문턱·벽 모서리 끼임을 놓친다(EA SEED). 반드시 **실제 출하 플레이어 컨트롤러(동일 캡슐·`stepUp`·`ground()` 허용치)**로 ① 모든 출입문 양방향 도보 진입(외부 도로 `>= 8m` 지점 출발), ② 주요 링크 경로 봇, ③ 구역 Flood Fill을 함께 실행한다.
2. **물리 파라미터 일치 & 정적 Depenetration:** 지면 쿼리 허용치(`ground()`)와 플레이어 캡슐 `stepUp` 높이를 일치시키고, 정적 충돌체에 끼었을 때 벽을 뚫고 지나가지 않도록 정적 Depenetration을 구현한다. 시각적으로 단단해 보이는 프롭은 명시적 면제 사유가 없는 한 정적 콜라이더를 부착한다.
3. **끼임(Stuck)·일방통행 함정·자동구조 = 결함 (`TRAVERSAL_STUCK_FOUND`):**
   - **끼임 판정 (Unreal 기본 기준 준용):** 이동 입력 중 `0.5s` 간격 10회 샘플 동안 변위가 `10cm` 미만이면 `stuckEvents += 1`.
   - **일방통행 함정 차단 (*The Division* 패턴):** 진입 가능한 구역·실내에서 탈출 경로가 막히면 `doorwayBlockedCount += 1`.
   - **자동 구조/텔레포트 발동 = 결함:** `unstuck_rescue`나 낙하 복구가 1회라도 발동(`autoRescueTriggers > 0`)하면 테스트 실패로 처리한다(자동 구조로 끼임 버그를 은폐 금지).
4. **풀번들 데이터 필수 (`SOAK_MIRROR_INCOMPLETE`):** 상가 실측, 랜드마크 충돌 메시, 실제 배포 지형·내비 데이터가 하나라도 빠져 스텁으로 대체되면 `dataCompleteness != "full-bundle"`로 표기하고 **`NOT RUN` 처리(--ship 및 머지 차단)**한다.
5. **결함 존재 Assert & "main에서도 원래 실패" 금지:** 테스트에서 `defects > 0`을 통과 조건으로 삼거나, 베이스라인 실패를 "원래 깨져 있던 것"으로 넘기고 신규 기능/장식을 머지하는 것을 금지한다([`references/15-patch-polish-and-world-integrity.md`](./15-patch-polish-and-world-integrity.md)).
6. **실행형 검증기(`opengame verify`) & 해시 바인딩 (`QA_REPORT_INCOMPLETE`, `QA_REPORT_UNBOUND`, `QA_REPORT_STALE`, `QA_EVIDENCE_MISMATCH`):**
   - `./bin/opengame verify --project <dir>`는 npm 의존성 0개 Node CDP 프로브로 실제 빌드를 실행해 `buildContentSha256`·증거 PNG 해시가 묶인 리포트를 자동 생성한다(브라우저 미발견 시 `exit 3 NOT_RUN`, 소프트웨어 렌더러는 프레임타임 게이트 면제).
   - 필수 숫자 필드를 비운 가짜 JSON은 `QA_REPORT_INCOMPLETE`로 즉시 차단하며, 코드에 직접 박힌 프롭(`sites.ts` 등)은 인벤토리 추출기로 병행 대조하고 파싱 불가 모듈은 `opaque`로 정직 보고한다.
