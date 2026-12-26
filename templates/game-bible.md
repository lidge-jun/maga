# Game Bible — {{GAME_TITLE}}

> **Target Profile:** `{{TARGET_PROFILE}}`  
> **Genre:** `{{GENRE}}` | **Dimension:** `{{DIMENSION}}` | **Distribution:** `{{DISTRIBUTION}}`  
> **Commercial / Target Regions:** `commercial=true`, `regions=["KR", "GLOBAL"]`

---

## 1. 한 줄 콘셉트 & 아이디어 즉시 구현 공식 (High Concept & Toy-First Hook)

- **한 줄 동사 공식:** `"너는 X이고, Y를 하며(1~2입력), 실수/행동하면 Z가 눈에 보이게 변한다."`
- **무음 10초 클립 훅:** 자막·설명 없이 10초 영상만 봐도 목표·위험·실패의 웃음 포인트가 즉시 보이는가? (`design/fun-spec.json` 연동)
- **핵심 재미 모드 (`funMode`):** `viral-mechanic` (비서사·메커닉 우선, Quest DAG 생략 가능) | `narrative-quest` (시나리오·Quest DAG 중심) | `hybrid`
- **첫 30초 진입 경험 (FTUE):** 스폰 직후 별도 설명 없이 바로 만지는 첫 인터랙션 + 1초 미만 즉시 재도전(`state = createInitialState(seed)`, 페이지 리로드 금지) + 결과 공유 카드/도전 링크 (`references/13-viral-fun-and-idea-to-playable.md`)

---

## 2. 코어 루프 (Core Loops)

| 루프 층위 | 주기 | 행동 흐름 | 피드백 / 보상 |
|---|---|---|---|
| **마이크로 루프** | 10~30초 | 관찰 → 이동/조준/상호작용 → 즉시 피드백 | 타격감(히트스톱/SFX/VFX), 자원/진행도 |
| **매크로 루프** | 10~30분 | 구역 탐험/퀘스트 수행 → 해금·성장 → 새 구역/서사 진입 | 능력/장비, 월드 상태(Facts) 영구 변화 |
| **메타 / 리텐션 루프** | 일간 / 주간 | 빌드 다양화, 사이드 스토리, 소셜/리더보드/엔딩 회수 | D1/D7 복귀 동기 |

---

## 3. 서사 · 세계관 · 퀘스트 구조

- **거시 구조:** `3막 구조` / `허브-스포크(Hub & Spoke)` / `분기-수렴 다이아몬드(Branch & Bottleneck)` 중 선택
- **전역 World Facts (핵심 불변식):**
  - `fact.prologue_cleared: boolean = false`
  - `fact.faction_rep_alpha: number = 0`
- **필수 NPC 보호 정책:** `essential` | `surrogate_proxy` | `fail_forward` (원본: `narrative/quest-graph.json`)
- **스토리↔맵 토폴로지 바인딩:**
  - 토폴로지 유형: `linear` | `hub_and_spoke` | `metroidvania` | `open_world_landmark` | `pcg_mission_space`
  - 페이싱 규율: 닌텐도 기승전결(기-승-전-결) + 긴장-이완 톱니바퀴 곡선

---

## 4. 아트 디렉션 & 하이브리드 에셋 전략

- **시각 디렉션 정본:** `design/design-direction.md` 및 `design/visual-spec.json` (`references/14-game-art-and-ui-direction.md` 기준 — 동사→재질→조명→3계층 명도 분리→4계층 UI)
- **좌표계 정본:** `world/world-spec.json` 준수 (기본 glTF 2.0 RH `+Y` Up, `1 unit = 1m` 또는 Roblox `1 stud = 0.28m`)
- **프로시저럴 트랙 (코드/Manifold/Blender Python):** 지형, 건축 모듈, 충돌체, 도로, 타일셋
- **AI 3D 트랙 (`openmodeling` / TRELLIS.2 MIT / Tripo·Meshy 후처리):** 히어로 캐릭터, 유기적 크리처, 주요 랜드마크 프롭
- **라이선스 방화벽:** `hunyuan3d` (KR/EU/UK 지역 제외), `cube3d` (RAIL-MS 연구 전용), 미감사 `triposg-flashvdm` 사용 금지

---

## 5. 타격감(Game Feel) & 인터랙션 규격

| 액션 | 선딜 (ms) | 판정 (ms) | 히트스톱 (ms) | 카메라 셰이크 (Trauma) | 코요테/버퍼 |
|---|---:|---:|---:|---:|---|
| 경공격 / 기본 상호작용 | 60 | 80 | 35~50 | 0.20 | 입력 버퍼 100ms |
| 강공격 / 임팩트 | 150 | 100 | 80~120 | 0.45 | 캔슬 윈도우 후딜 60% |
| 점프 / 회피 | 0 | - | 0 | 0.05 | 코요테 100ms / 버퍼 100ms |

---

## 6. 기술 예산 & 완료 정의 (Definition of Done)

- 타깃 프로파일(`opengame.json` 참조)의 폴리곤·텍스처·드로우콜·RAM·셰이더 예산 100% 준수
- `opengame lint --project .` 종료 코드 `0 (PASS)`
- 헤드리스 결정론 코어 퍼징 + 타깃별 E2E 플레이테스트(Playwright CDP / Lune+Studio MCP / GdUnit4) 통과
