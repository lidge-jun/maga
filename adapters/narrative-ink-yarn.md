# Adapter: 2-Layer Narrative Pipeline (Quest DAG + Ink / Yarn Spinner / Rule DB)

> 목적: LLM이 대사나 사이드 퀘스트를 작성·수정하더라도 **메인 진행 도달성·전역 World Facts 불변식·소프트락 방지**가 절대 깨지지 않도록 **Macro Quest DAG**와 **Micro Dialogue Layer**를 엄격히 분리한다.

---

## 1. 2-Layer 아키텍처

1. **Macro Layer (`narrative/quest-graph.json`) — 결정론적 진실의 원천**
   - `facts`: 타입이 지정된 전역 키-값 상태(*The Witcher 3* Facts DB 패턴)
   - `npcs`: 필수 여부(`essential`), 사망/적대 시 대체 수단(`fallbackProxy`), 실패 시 대체 퀘스트(`failForwardQuestId`)
   - `quests[]`: `preconditions`, `nextQuests`, `failForwardQuests`, `zoneId`, `stateBasedTracking: true`, `isTerminal`
   - **검증:** `opengame_lint.py`가 시작점 도달성(BFS), 도달 불가 퀘스트, 출구 없는 소프트락 노드, 순환 의존성(DFS 사이클), NPC 무방비 의존성을 결정론적으로 검사한다.
2. **Micro Layer (`dialogue/*.ink`, `*.yarn`, 또는 `rule-db.json`) — 연출·대사 계층**
   - 대사 분기·감정·반복 대사(Barks)는 엔진과 타깃에 맞춰 아래 어댑터로 컴파일한다.

## 2. 타깃별 Micro Layer 어댑터 선택

| 어댑터 | 라이선스 | 추천 타깃 | 핵심 강점 |
|---|---|---|---|
| **Ink (`inkle/ink`, `inkjs`)** | MIT | Three.js 웹, Unity, Godot | 마크다운 유사 텍스트 DSL(Knots/Stitches/Weaves), 대규모 분기·Git Diff·LLM 생성 최상 |
| **Yarn Spinner** | MIT | Unity, Godot, Unreal | 각본 스타일 노드, 로컬라이제이션/보이스오버(`#line:`) 표준 |
| **Dialogic / Godot Dialogue Manager** | MIT | Godot 4 네이티브 | Godot 씬·캐릭터·변수 직접 통합 |
| **Rule Database (Fuzzy Pattern Matching)** | 커스텀 JSON | 액션/로그라이크/오픈월드 | Valve(Elan Ruskin GDC 2012) & *Hades* 우선순위 대화 큐 패턴 — 현재 체력·구역·Facts 조건 점수 최댓값 대사를 동적 선택해 반복 실패도 서사로 전환 |
| **Roblox Luau Data Module** | 커스텀 Luau | Roblox | `quest-graph.json`을 빌드 타임(Lune)에 Luau 모듈로 코드젠하고 `ProfileStore` 세션 데이터에 Facts 커밋 |

## 3. 스토리↔맵 토폴로지 바인딩 규칙

- 모든 `quests[]`의 `zoneId`는 반드시 `world/world-spec.json`의 `zones[].id`에 존재해야 한다.
- Joris Dormans식 **Mission Graph(논리: 잠금/열쇠/퀘스트)** 와 **Space Graph(물리: 구역/단축로/시선 유도)** 를 분리 설계하되 1:1 매핑을 `opengame_lint.py`로 교차 검증한다.
- **시퀀스 브레이킹 방어:** 대사 트리거가 퀘스트 상태를 강제로 덮어쓰지 않고, `facts` 상태를 먼저 조회해 이미 목표를 달성한 플레이어에게는 선달성 반응 대사로 분기한다.
