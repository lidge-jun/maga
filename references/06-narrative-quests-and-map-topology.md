# Reference 06 — Genres, Narrative/Quest Architecture & Map Topology

> 근거: GDC 정석 강연(CDPR/Valve/Supergiant/Obsidian/Nintendo/BotW), Joris Dormans Mission-Space 모델, GENEVA/DREAM 학술 논문, Ink/Yarn/LDtk 오픈소스 실측.

---

## 1. 8대 장르별 코어 루프 매트릭스

| 장르 | 30초 마이크로 루프 | 10~30분 매크로 루프 | OpenGame 스키마 핵심 축 |
|---|---|---|---|
| **오픈월드 액션** | 시야 포착 → 이동/탐험 → 조우 → 보상 | 랜드마크 해금 → 지도/능력 확장 → 지역 스토리 | Sightline, 동적 이벤트 이격(≥26m)·동시 상한 |
| **RPG / 액션 RPG** | 전투/대화/선택 → XP·전리품 | 빌드 성장 → 퀘스트 분기·팩션 평판 → 세계 변화 | 전역 Facts DB, Quest DAG, 경제 Source/Sink |
| **메트로배니아** | 플랫폼 이동 → 전투 → 잠김(Lock) 인지 | 능력(Key) 획득 → 역탐험·단축로 개방 | Ability-Gate 그래프, 도달성/CTL 소프트락 증명 |
| **로그라이크 / 라이트** | 방 클리어 → 즉각 빌드 시너지 선택 | 런 진행 → 보스/사망 → 메타 성장·대사 해금 | 시드 결정론 PCG, 우선순위 대화 큐 |
| **서바이벌 / 크래프팅** | 채집 → 제작 → 위협 방어 | 거점 확장 → 기술 트리 → 상위 바이옴 | 인벤토리 원자성, 자원 순환, 위협 페이싱 |
| **시뮬레이션 / 경영** | 수요 관찰 → 배치·정책 → 피드백 | 시스템 확장 → 병목 해결 → 돌발 이벤트 대응 | 피드백 루프, AI 스토리텔러 큐 |
| **퍼즐 / 어드벤처** | 규칙 관찰 → 가설 → 실행/피드백 | 단서 축적 → 원리 조합 → 세계 진실 해금 | Knowledge-Gate, 비가역 소프트락 0건 |
| **FPS / 슈터** | 위치 선점 → 조준/사격 → 자원 회수 | 아레나 순환 → 무기/모듈 교체 → 클리어 | 시야/엄폐 기하, 압박 곡선, 타격감 |

---

## 2. 2-Layer 내러티브 & 퀘스트 아키텍처

단일 LLM 프롬프트에 장기 스토리와 상태를 맡기면 세계 논리가 반드시 붕괴한다(2024~2026 Symbolic-Fuzzy Hybrid & DREAM EMG 논문). OpenGame은 **결정론적 Macro Layer**와 **표현적 Micro Layer**를 분리한다.

1. **거시 구조 3패턴:** 3막 구조(발단-전개-절정), **허브-스포크(Hub & Spoke)**, **분기-수렴 다이아몬드(Branch & Bottleneck)** — 선택지 폭발을 막되 전역 `facts`에 흔적을 남겨 후속 대사·엔딩에 반영.
2. **업계 GDC 5대 정석:**
   - **전역 Facts DB** (*The Witcher 3*, CDPR Sasko/Steinke): 선형 스크립트 대신 전역 상태 키-값 DB로 사이드 퀘스트 결과를 타 지역 메인/대사에 반영.
   - **Fuzzy Pattern Matching Rule DB** (*Left 4 Dead 2 / Dota 2*, Valve Elan Ruskin GDC 2012): 대사 트리를 버리고 컨텍스트 조건 태그의 최고 구체성 매칭으로 동적 대사 선택.
   - **우선순위 대화 큐** (*Hades*, Supergiant Greg Kasavin): 22,000+ 대사를 조건·우선순위·쿨다운 테이블로 관리해 반복 실패가 스토리 진행 동력이 되게 설계.
   - **2축 팩션 평판** (*Fallout: New Vegas*, Josh Sawyer GDC 2012): 선/악 1축 대신 팩션별 Fame/Infamy 2축.
   - **AI Storyteller** (*RimWorld*, Tynan Sylvester) & **AI Director** (*Left 4 Dead*, Mike Booth): 긴장도 곡선 기반 동적 사건/스폰 투입.
3. **오픈소스 Micro 도구:** **Ink** (`inkle/ink`, 5.1k★, MIT — Git/LLM 친화 최상), **Yarn Spinner** (2.9k★, MIT — 로컬라이제이션/보이스오버), **Dialogic** (6.2k★, MIT — Godot 전용).
4. **핵심 논문:** **GENEVA** (`arXiv:2311.09213`, 제약 기반 정형 내러티브 그래프 생성), **Värtinen et al.** (IEEE ToG, RPG 퀘스트 생성), **DREAM** (2026, Event-Aware Memory Graphs로 NPC 기억 일관성 유지).

---

## 3. 스토리 흐름 ↔ 맵 토폴로지 공동 컴파일 (Story-Map Co-Compilation)

| 맵 토폴로지 | 레퍼런스 | 구조 & 스토리 결합 |
|---|---|---|
| **선형 (Linear / Corridor-Arena)** | *Half-Life 2*, *Uncharted* | 시야·타이밍 100% 통제, 컷신 없는 환경 스토리텔링 |
| **허브 앤 스포크 (Hub & Spoke)** | *Mass Effect*, *Hades* | 안전 거점 ↔ 방사형 미션, 스포크 완료 시 허브가 변화 |
| **메트로배니아 (Lock & Key)** | *Super Metroid*, *Hollow Knight* | 다중 루프 + 단축로, 잠긴 문을 먼저 보여준 뒤 회귀 |
| **오픈월드 (Triangle Rule & Landmark)** | *Zelda: BotW* (GDC 2017 Fujibayashi), *Elden Ring*, *GTA* | 삼각형 지형으로 시야 차단→넘기/돌아가기 선택 + 원거리 랜드마크 + 클라이맥스 레거시 던전 |
| **절차적 던전 (PCG Grammar)** | **Joris Dormans (2010)**, `WaveFunctionCollapse` (25.6k★), `LDtk` (5.2k★), `Edgar-DotNet` (MIT) | **Mission Graph(논리)**와 **Space Graph(물리)** 분리 생성 후 매핑 → 완주 가능성 수학적 보장 |

### 페이싱 규율
- **닌텐도 기승전결(Kishotenketsu)** (Koichi Hayashida GDC): **기**(안전한 공간에서 텍스트 없이 메커닉 도입) → **승**(리스크·결합 숙련) → **전**(용도 반전·트위스트) → **결**(압축된 최종 시험 + 보상/이완).
- **긴장-이완 톱니바퀴 곡선:** 고강도 Peak 뒤 반드시 탐색·서사 Valley를 배치해 계단식 Climax를 형성한다.
- **OpenGame 강제 규칙:** `quest-graph.json`의 모든 퀘스트 `zoneId`가 `world-spec.json`의 `zones[].id`에 매핑되고, 구역마다 `pacing`(`calm|build|peak|twist|reward`)과 `sightlineLandmark`를 선언해야 합니다.

---

## 4. 소형 실존 오픈월드 미션 밀도 · 지속적 결과 · 살아있는 동네 규격

> **근거:** CDPR *The Witcher 3* (Noclip 2017 — "40초 규칙"은 닌텐도가 아니라 CDPR의 '눈에 띄는 흥미 요소 간격' 규칙이며, 단순 심부름이라도 좋은 대화·선택·비밀로 이어져야 허용), RGG Studio *용과 같이* (서브스토리 ~30개 구역·감정 슬롯 선배정, 8~9고 퇴고), *Majora's Mask* (기억 가능한 3일 리듬 + 놓친 이벤트 알림), *Watch Dogs: Legion* (1시간 단위 일정 — 플레이어가 본 것과 모순 금지), Netflix 한국어 자막 규격, `koreauni-gta` 207개 미션·48개 이벤트 실측.

1. **지속적 결과 원장 & 죽은 플래그 차단 (`QUEST_FLAG_UNREAD`):**
   - `koreauni-gta` 실측에서 404개 선택지의 67.1%가 대사·영수증 외 변화가 없었고, 196개 영구 플래그 중 78개가 미읽기·80개가 자기 보상 영수증만 읽어 타 미션 연계가 3건뿐이었다.
   - `quest-graph.json`에서 `setsFlags`로 설정한 모든 지속 플래그는 **반드시 다른 퀘스트·분기·후속 대사·월드 변화·엔딩 중 최소 1곳에서 소비(읽기)**되어야 한다(`QUEST_FLAG_UNREAD`: draft `WARNING`, `--ship` `ERROR`).
2. **얇은 미션 · 근접 자동시작 · 동시 마커 상한:**
   - 단순 "이동 → E → 텍스트" 얇은 미션 비율을 전체 사이드 미션의 상한 이내로 억제하고, 같은 구역·챕터에서 동일 핵심 동사 3연속 반복을 피한다.
   - 자유 탐색을 방해하는 근접 자동 시작(`autoStart`) 미션을 남발하지 않으며(`koreauni-gta` 51개 `way-*` 자동 시작 교훈), 지도에 동시에 노출되는 활성 사이드 오퍼 마커는 **3개 이하**로 캡을 둔다.
3. **살아있는 동네 = 소수 단골 인물 + 시간대 전환:**
   - 1회성 이름 수백 개보다 **8~12명의 기억되는 단골 NPC**에게 최소 3개 시간대 일정(오전·점심/오후·저녁)과 **역할별이 아닌 인물별 호감도**, 스토리 플래그를 읽는 반응 대사, 놓친 이벤트 폴백을 부여한다.
   - 시간대가 바뀌면 조명뿐 아니라 **군중 밀도·활동 NPC 구성·거리 환경음**이 함께 바뀐다(그래픽 품질 옵션에만 군중 밀도를 묶지 않음).
4. **오프닝 훅, 한국어 자막 예산 & HUD 단일 진실원:**
   - 오프닝은 **15초 이내 첫 조작**, **30초 이내 첫 행동**, **60초 이내 첫 반전/목표 인지**를 목표 시작점으로 삼는다.
   - 한국어 대사·자막은 **한 줄 최대 16자, 최대 2줄, 초당 12자 이하**(*Netflix* 한국어 기준)로 끊어 가독성을 확보한다.
   - HUD 표시 목표치(예: 졸업 학점, 수집 총량)는 UI 파일에 숫자를 하드코딩하지 않고 **게임 로직의 단일 상수**에서 직접 읽는다(`koreauni-gta` HUD `/130` vs 실제 졸업 `100` 불일치 방지).
