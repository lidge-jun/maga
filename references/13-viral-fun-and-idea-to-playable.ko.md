# Reference 13 — Viral Fun Architecture & Idea-to-Playable Implementation Kit

> 영문 정본: [13-viral-fun-and-idea-to-playable.md](./13-viral-fun-and-idea-to-playable.md)
>
> **핵심 통찰:** 게임의 본질은 재미이며, **시나리오·퀘스트형 재미**(*“다음에 무슨 일이 생기지?”*)와 **바이럴 메커닉형 재미**(*“방금 그거 봤어? 한 판만 더!”*)는 설계 공식과 구현 구조가 완전히 다릅니다.  
> 이 문서는 유저가 **한 줄 게임 아이디어**를 줬을 때 메뉴·로어·고급 아트보다 먼저 **“30초 안에 웃고 재도전하게 만드는 플레이 가능한 코어 토이 + 공유/확산 루프”**를 즉시 구현하는 실전 청사진입니다.
>
> **근거:** 아래 접속자·조회·판 수는 이전 내부 조사에서 가져왔으며 v1.4.0에서 다시 확인하지 않았습니다. 출처 없는 수치는 MAGA 기본값입니다. 동기, 난이도, 니어미스 연구는 [Reference 16](./16-science-of-fun-and-player-psychology.ko.md)에 있습니다. 짧은 체크리스트는 `maga recipe fun-loop`입니다.

---

## 1. 시나리오형 vs 바이럴 메커닉형 재미 비교 (2024~2026 사례)

| 축 | `narrative-quest` (시나리오·Quest DAG) | `viral-mechanic` (비서사·메커닉 우선) | 대표 바이럴 사례 |
|---|---|---|---|
| **핵심 동력** | "다음에 무슨 일이 생기지?" | **"방금 그거 봤어? 한 판만 더!"** | 참격두부, 메챠 카멜레온, PEAK |
| **콘텐츠 단위** | 퀘스트 · 챕터 · 엔딩 | **웃기거나 아까운 실패 장면 1개** | 3cm 남기고 된장국, 들킨 "벽"이 도망감 |
| **규칙 이해** | 세계관·배경 설명 필요 | **무음 3~10초 클립만 봐도 바로 이해** | 참격두부(X 2,880만 조회), 사과게임 |
| **체력 / 손실** | 추상적인 HP 숫자·게이지 | **몸/물체 자체가 실제로 잘리거나 망가짐** | 잘려 나가는 두부, 떨어뜨리면 가격 깎이는 R.E.P.O. |
| **조작 vs 깊이** | 복합 스킬·시스템 | **입력 1~2개**, 대신 10~20초마다 위협 변주 | 두부: 9초 가속, 21초 두 번째 칼 |
| **실력 양극단** | 초보는 금방 이탈 | **고수 = 묘기 감탄 / 초보 = 대참사 웃음** (둘 다 클립) | 메챠 카멜레온(개발 2명·동접 34만) |
| **공유 루프** | "스토리 좋더라" (스포일러 제약) | **"나 73% 남김, 넌?" + 바로 플레이 링크** | 참격두부 %, 샴푸 원푸시 칭호 |
| **리플레이 원천** | 분기·2회차 | **짧은 판 + 일일 시드 / 고스트 / 1대1 / 사람** | 참격두부 1대1(5시간 10만 판), PEAK, MIMESIS |

> **현실 체크:** 바이럴/협동 히트작은 매출의 약 60%가 첫 3개월에 집중되고 생존자 편향이 큽니다. 반대로 *Infinite Craft*·*Worldcraft*처럼 “무한 생성”만으로는 클릭 미끼는 되지만 유지력이 약합니다. **핵심 동사(Verb)의 손맛 + 빠른 후속 업데이트(참격두부: 3일 뒤 1대1, 5일 뒤 새 셰프)**가 확산 수명을 결정합니다.

---

## 2. 아이디어를 받자마자 실행하는 "Toy-First" 5단계 구현 규율

1. **한 줄 동사 공식으로 압축:** `"너는 X이고, Y를 하며, 실수/행동하면 Z가 눈에 보이게 변한다."`  
   *(예: "너는 두부고, 칼을 좌우로 피하며, 맞으면 몸이 실제로 잘려 나가다 10% 미만이면 된장국이 된다.")*
2. **순수 시뮬레이션 코어 분리 (`step(state, input)` @ 60Hz):** 렌더링과 완전히 분리된 순수 TS/로직 모듈 1개가 3D/2D 화면·결과 카드·고스트 리플레이·서버 검증·웨이브 공정성 단위 테스트("모든 웨이브에 도달 가능한 안전 경로가 있는가")를 동시에 구동합니다.
3. **그레이박스 토이 먼저 검증 (메뉴·스토리·고급 3D 금지):** 도형(박스/캡슐/폴리곤) + 입력 1~2개 + 눈에 보이는 물리 변화 + 숫자 1개 + 1초 미만 즉시 재도전(`state = createInitialState(seed)`, 페이지 리로드 금지).
4. **최소 손맛(Juice)은 첫날부터 포함:** 타격/피격 효과음 1개 + 짧은 히트스톱(35~80ms) + 미세 카메라 셰이크. 메뉴는 빼되 **손맛은 첫 테스트에 포함**합니다.
5. **무설명 테스트:** 설명 없이 남에게 넘겨 **스스로 재도전을 누르거나 실패에 웃는지** 확인합니다. 안 먹히면 아트를 바꾸지 말고 **동사(Verb)를 바꿉니다.**

### 2.1 완성된 장난감 코어 예시

렌더러가 없는 예시입니다. 같은 함수로 게임, 리플레이, Node 테스트를 모두 돌립니다.

```ts
export type Status = 'playing' | 'failed' | 'cleared';
export interface Input { dir: -1 | 0 | 1 }
export interface State {
  tick: number; x: number; bladeX: number; bladeIn: number;
  remaining: number; status: Status; missBy: number; rng: number;
}

export const TICKS = 60;
const CLEAR_TICKS = 30 * TICKS;
const HALF_BODY = 0.5;

export function createInitialState(seed: number): State {
  return { tick: 0, x: 0, bladeX: 0, bladeIn: 1.2, remaining: 1, status: 'playing', missBy: 0, rng: seed >>> 0 };
}

// Deterministic. Keep one stream for gameplay and another for decoration.
function nextRandom(s: State): number {
  s.rng = (s.rng + 0x6d2b79f5) >>> 0;
  let t = Math.imul(s.rng ^ (s.rng >>> 15), 1 | s.rng);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}

export function step(s: State, input: Input): void {
  if (s.status !== 'playing') return;
  const dt = 1 / TICKS;
  s.tick += 1;
  s.x = Math.max(-3, Math.min(3, s.x + input.dir * 4 * dt));
  s.bladeIn -= dt;
  if (s.bladeIn <= 0) {
    const gap = Math.abs(s.x - s.bladeX) - HALF_BODY;
    if (gap < 0) s.remaining = Math.max(0, s.remaining + gap);   // cut depth, measured
    else s.missBy = gap;                                          // real distance for the result line
    // Escalation is real gameplay code. Tempo rises at 10 s and 20 s.
    const tier = s.tick < 10 * TICKS ? 0 : s.tick < 20 * TICKS ? 1 : 2;
    s.bladeIn = [1.2, 0.9, 0.7][tier];
    // Aim reaches the walls. A narrower range would let a player hide in a corner.
    s.bladeX = Math.max(-3, Math.min(3, s.x + (nextRandom(s) - 0.5)));
  }
  if (s.remaining < 0.1) s.status = 'failed';
  else if (s.tick >= CLEAR_TICKS) s.status = 'cleared';
}

// Retry rebuilds state in memory. Textures, shaders and audio stay loaded.
export const retry = (seed: number): State => createInitialState(seed);
```

아트를 넣기 전에 코어를 시험합니다. 가만히 서 있기와 한 방향만 누르기는 실패하고, 피하는 봇은 클리어하고, 같은 시드와 입력은 같은 최종 상태를 내야 합니다.

---

## 3. 바로 갖다 쓰는 촉각·물리 메커닉 프리미티브 3종

### 3-A. 실시간 절단 · 파괴 ("몸이 곧 체력바" — 참격두부·과일/빵 자르기류)
| 상황 | 권장 구현 (가장 싼 방식부터 선택) | 실전 함정 & 해결 |
|---|---|---|
| **납작한 블록·탑다운 절단** *(두부류 최적)* | **2D 볼록 폴리곤 반평면 클리핑 + Three.js `ExtrudeGeometry`** | 큰 조각이 생존·작은 조각이 굴러떨어짐. 짧은 스와이프는 전체 직선으로 연장 후 절단, 극소 파편(면적 임계치 미만) 제거, 교체된 `geometry.dispose()` 필수 |
| **임의 3D 메시 절단** | `three-pinata` (단면 재질·자동 UV) 또는 `ConvexObjectBreaker.cutByPlane` | 파편 10~50개 상한, `ConvexObjectBreaker`는 플랫 노멀 필요 |
| **구멍 뚫기 / 불리언** | `three-bvh-csg` | 입력 메시 수밀(watertight) 필수 |
| **2D (Phaser / Canvas)** | `PolyK.Slice` + Planck.js (또는 Matter.js + `poly-decomp`) | Matter.js는 절단 후 무게중심으로 정점을 자동 재정렬해 조각이 튀므로 **오프셋 보정 필수** |

### 3-B. 표면 페인팅 · 위장 매칭 (메챠 카멜레온류)
- **빠른 구현:** 레이캐스트 UV → **512~1024px `CanvasTexture`**에 그리기 *(너무 큰 캔버스 매 프레임 업로드는 스터터 유발)*.
- **고급 구현:** GPU RenderTarget 페인팅 + UV 심(seam) 숨김용 dilation 패스.
- **멀티플레이 동기화 함정:** 텍스처 전체를 보내지 말고 **브러시 스트로크 `(UV, color, radius)`만 전송**해야 동시 페인팅 끊김 방지.
- **위장률 채점(솔로·AI·결과 카드용):** 숨은 상태/안 숨은 상태 + 마스크를 저해상도로 렌더 → `readRenderTargetPixelsAsync`(비블로킹) → **CIELAB 색차(6px·16px 2중 스케일)** + 이동/실루엣 경계 페널티. *(단색 평균만 쓰면 엉성한 단색 칠에도 20~80% 점수가 나오는 함정 주의!)*

### 3-C. 무게 · 관성 · 래그돌 코미디 (R.E.P.O. · PEAK류)
- **무게감 있는 잡기 공식:** `F = clamp(k * (target - grabPoint) - c * velocity, maxF)` — **힘 상한(`clamp`)**을 걸어야 무거운 물체가 처지고 끌리며, 2명이 잡으면 힘이 합쳐져 들리는 물리 코미디가 자연 발생합니다.
- **파손=가치 하락:** 충돌 임펄스가 임계치를 넘을 때마다 물건의 남은 가치/가격을 실시간 차감(*R.E.P.O.* 패턴).
- **액티브 래그돌:** Rapier `configureMotorPosition(target, stiffness, damping)` — 다리는 강하게, 팔은 `0.04배` 이하로 헐렁하게 설정해 허우적거리는 코미디 연출. *(Godot + Jolt에서는 `PinJoint3D` 감쇠 미지원 → 직접 스프링 힘 적용)*

---

## 4. 바이럴 리텐션 · 공유 · 무사고 멀티플레이 단계 전략

### 4-A. 즉시 재도전 & 결과 공유 카드 (`starter/src/runtime/viralLoop.ts` 기본 내장)
- **즉시 재도전 (`instantRetrySec <= 1.5`):** 에셋·셰이더·오디오를 유지한 채 `state = createInitialState(seed)`로만 초기화(절대 `location.reload()` 금지). 사망 연출 중에도 재도전 입력 수락. Gate F는 2.0초를 넘으면 거부합니다.
- **결과 카드 3종 세트 (게임오버 직후 탭 전에 미리 그려두기):**
  1. **PNG 카드 이미지** (남은 % / 아까운 거리 "3cm 앞에서 된장국" / 칭호)
  2. **텍스트·이모지 요약** (Wordle식 복붙 공유)
  3. **도전 URL (`?seed=...&stage=...#ghost=...`)**
- **모바일 브라우저 함정 2가지:**
  - **Safari `ClipboardItem`:** `await`를 먼저 호출하면 사용자 제스처가 만료됨 → `new ClipboardItem({ 'image/png': blobPromise })`처럼 **Promise를 내부에 전달**해야 동작.
  - **X · LINE · 카카오톡 인앱 브라우저 스와이프 "뒤로가기":** 캔버스에 `touch-action: none` 및 가장자리 스와이프 `preventDefault()` 가드 필수 (`guardInAppSwipe()`).

`seed`와 `stage`는 별도 매개변수로 둡니다. 시드 안에 `&stage=4`를 넣으면 `%26stage%3D4`로 인코딩되어 링크가 1스테이지로 열립니다.

```ts
export interface Challenge { seed: string; stage: number; ghost?: string }

export function buildShareUrl(base: string, c: Challenge): string {
  const url = new URL(base);
  url.search = '';
  url.searchParams.set('seed', c.seed);
  url.searchParams.set('stage', String(c.stage));
  url.hash = c.ghost ? `ghost=${encodeURIComponent(c.ghost)}` : '';
  return url.toString();
}

export function parseShareUrl(href: string, stageCount: number): Challenge {
  const url = new URL(href);
  const stage = Number(url.searchParams.get('stage') ?? 1);
  const ghost = new URLSearchParams(url.hash.replace(/^#/, '')).get('ghost') ?? undefined;
  return {
    seed: url.searchParams.get('seed') ?? 'daily',
    stage: Number.isInteger(stage) && stage >= 1 && stage <= stageCount ? stage : 1,
    ghost,
  };
}

// One bit per button. Values such as power=2 and hold=2 would make replays ambiguous.
export const BTN = { left: 1, right: 2, action: 4 } as const;
export const encodeInput = (i: { left: boolean; right: boolean; action: boolean }): number =>
  (i.left ? BTN.left : 0) | (i.right ? BTN.right : 0) | (i.action ? BTN.action : 0);
export const decodeInput = (bits: number) => ({
  left: (bits & BTN.left) !== 0, right: (bits & BTN.right) !== 0, action: (bits & BTN.action) !== 0,
});
```

### 4-B. 키 분리 결정론 PRNG · 일일 시드 · URL 고스트 리플레이
- **Balatro식 키 분리 난수 (`createKeyedRng`):** `mulberry32(hash32(version:dateUTC:streamKey))`로 웨이브·보상·장식 스트림을 분리해 한 시스템 수정이 다른 난수를 깨지 않게 유지.
- **URL 고스트 (서버 0원으로 대전 느낌 구현):** 고정 60Hz 틱의 양자화된 입력을 RLE 압축하면 **1분 플레이가 수백 바이트** → `#ghost=...` URL 프래그먼트에 그대로 실어 친구에게 도전장 전송.
- **왕복 시험:** 판을 인코딩하고, 풀고, 다시 재생해 모든 스테이지와 버튼 조합에서 최종 상태가 같은지 비교합니다.

### 4-C. 서버 폭발 & 빈 로비 방지 — 3단계 출시 공식
1. **1단계 (Day 1 출시):** 정적 호스팅 + 솔로 + 일일 시드 + 결과 공유 카드 + 도전 URL *(트래픽이 100배 터져도 서버 비용 0원, 다운 0건)*.
2. **2단계:** URL 고스트 링크로 비동기 경쟁 추가.
3. **3단계 (실시간 1대1/파티):**
   - **Cloudflare Durable Objects / PartyServer:** 매치당 오브젝트 1개(절대 전 세계 공용 방 1개 금지 — *Worldcraft*식 100명 서버에 수만 명 몰려 0.6 TPS 붕괴 방지).
   - **무료 한도 함정:** Durable Objects 무료 티어(일 10만 요청, WS 20:1)는 30Hz 1분 1대1 기준 **하루 약 555판**에서 막힘 → 바이럴 시 유료 플랜 전환(10만 판 ≈ $12 수준, 최신 요금 확인) + 빈 방 타이머(`setInterval`) 정리로 휴면(Hibernation) 활성화.
   - **빈 로비 이탈 방어:** 매칭 대기 중 **5초 경과 시 AI 대전 제안, 12초 경과 시 자동 AI 매칭**으로 초기 대기 이탈(60%+)을 줄입니다. 상대가 AI라는 사실은 플레이어에게 알립니다.

---

## 5. 8대 바이럴 재미 체크리스트 (`design/fun-spec.json` · Gate F 자동 검증)
1. **무음 10초 이해 (`silent10sHook`):** 소리 없이 10초만 봐도 목표와 위험이 즉시 보이는가?
2. **입력 1~4개 (`coreInputs`):** 조작은 단순하고 깊이는 상황 변화에서 나오는가?
3. **눈에 보이는 손실 (`diegeticLossVisual`):** 숫자보다 먼저 물체/캐릭터 형태가 변하는가?
4. **정직한 아까운 실패 (`nearMissMetric`):** "3cm 남기고"처럼 시뮬레이션의 실제 거리를 보여주는가? **아깝게 보이도록 결과를 만들거나 옮기지 않습니다.** 니어미스 효과의 근거는 엇갈립니다([Reference 16](./16-science-of-fun-and-player-psychology.ko.md)).
5. **10~20초 에스컬레이션 (`escalationBeats`):** 한 판 안에서 최소 2회 이상 새 위협/가속이 투입되는가? 코어나 런타임 코드가 실제로 실행해야 하며 JSON에 적는 것만으로는 부족합니다.
6. **실패 코미디 (`failureComedyHook`):** 못해서 망하는 순간 자체가 웃긴 클립이 되는가?
7. **1초대 즉시 재도전 + 결과 한 줄 (`shareArtifact`):** `instantRetrySec <= 2.0` + 자동 결과 문구/도전 링크가 있는가?
8. **사람/공유 리플레이 (`socialLoop`):** 일일 시드·고스트·1대1(AI 봇 백필 포함) 중 최소 1개가 설계되어 있는가?

Gate F는 `FUN_HOOK_MISSING`, `FUN_TOO_MANY_INPUTS`, `FUN_NEAR_MISS_MISSING`, `FUN_ESCALATION_MISSING`, `FUN_ESCALATION_NOT_WIRED`, `FUN_SLOW_RETRY`, `FUN_SHARE_ARTIFACT_MISSING`, `FUN_STAGE_LADDER_SHALLOW`를 사용합니다. 통과는 설계가 이 항목을 다뤘다는 뜻이며 게임이 재미있는지는 알려 주지 않습니다.

---

## 6. 스테이지·난이도 곡선 설계 (`stageLadder` — "너무 쉽고 한 판으로 끝" 방지)

한 번 깨고 끝나는 단일 30초 모드는 초기 클릭은 끌지만 도전 욕구와 재플레이 수명이 짧습니다. `design/fun-spec.json`의 `stageLadder`에 **최소 3~5단계의 뚜렷한 스테이지 사다리**를 설계합니다.

| 단계 | 역할 | 핵심 설계 규칙 |
|---|---|---|
| **Stage 1 (입문 · 20~30초)** | 규칙 체득 & 첫 성공 | 단일 패턴 위주, 넉넉한 예고(0.65~0.75s), 실수 시 가벼운 손실로 "할 만하다"는 감각 제공 |
| **Stage 2~3 (변주 · 30~45초)** | 습관 깨기 & 새 기믹 | 플레이어 이동 방향 **선행 예측 조준**, **이중 협공(더블 패턴)**, **사선/횡이동 패턴** 투입 — 단순 좌우 흔들기로는 통과 불가 |
| **Stage 4 (숙련 · 40~55초)** | 리듬 콤보 & 압박 | 3연타 스태거드 리듬, **좁아진 안전 폭**, 대시/회피 쿨다운 관리가 필수인 패턴 조합 |
| **Stage 5 (엔드게임 · 마스터)** | 고수 전용 도전 목표 | **가짜 페인트(미끼 예고 후 교차타)**, 4연타 블리츠, 짧은 예고(0.38~0.45s), **더 가혹한 생존 하한(예: 20%)** — 단, 모든 웨이브는 여전히 **수학적으로 피할 수 있는 안전 경로**를 보장 |

- **진행 UX:** 클리어 즉시 1클릭 `"다음 스테이지"` 흐름을 제공하고, 스테이지별 최고 기록(`%`)을 저장합니다. 초반부터 난이도를 체험하고 싶은 플레이어를 위해 스테이지 선택 바를 노출하되, 난이도 배지(`Lv.1 ~ Lv.5`)와 미클리어/클리어 상태를 명확히 구분합니다.
- **스테이지마다 새 규칙은 하나만** 더한 뒤 아는 규칙과 섞습니다. 속도나 체력만 올리면 금방 반복적으로 느껴집니다.
- **게으른 전략을 시험합니다.** 버튼 하나를 누르고 있거나 가만히 서 있는 것으로 1스테이지가 깨지면 안 됩니다.

---

## 7. 온보딩, 플로우, 난이도, 텔레메트리 체크리스트

**온보딩**
- [ ] 첫 입력이 3초 안에 작동하고 첫 성공이 15초 안에 온다. [Default]
- [ ] 규칙을 레벨로 보여 준다. 텍스트 상자가 첫 판을 막지 않는다.
- [ ] 처음 하는 사람이 한 번 실패한 뒤 목표를 말할 수 있다.

**플로우**
- [ ] 모든 실패가 원인을 보여 준다.
- [ ] 같은 웨이브에 안전한 길과 위험한 길이 있어 플레이로 난이도를 고른다.
- [ ] 난이도 창이 판을 끊지 않는다.
- [ ] 실패 후 다음 시도가 1초 안에 시작된다.

**난이도**
- [ ] 모든 웨이브에 도달 가능한 안전 경로가 있으며 봇으로 확인했다.
- [ ] 스테이지마다 새 규칙이 하나 이하다.
- [ ] 1스테이지에서 가만히 서 있기와 한 입력만 누르기가 모두 실패한다.
- [ ] 첫 시도 클리어율을 [Reference 16](./16-science-of-fun-and-player-psychology.ko.md)의 목표와 비교했다.

**텔레메트리**
- [ ] `run_start`에 스테이지, 시드 종류, 시도 횟수
- [ ] `run_end`에 결과, 시간, 원인, 측정한 실패 거리
- [ ] `retry`에 실패 후 지연 시간
- [ ] `stage_unlock`, `stage_select`, 마지막 실패 횟수를 담은 `quit`
- [ ] `share_open`, `share_done`, 스테이지 일치 여부를 담은 `challenge_opened`

자발적인 두 번째 판, 재도전 지연, 반복 실패 후 이탈을 봅니다. 숫자의 이유는 플레이테스트 기록에서 찾습니다.

---

## 8. 게임 UI·시각 가독성 연계 ([Reference 14](./14-game-art-and-ui-direction.ko.md))

웹 대시보드/SaaS 규칙(흰 둥근 카드, 중립 단색 크롬, 중앙 설명 모달)을 게임 위에 그대로 얹으면 오히려 이질적인 템플릿처럼 보입니다. 게임 UI·비주얼 디렉션과 Gate G 검증 기준의 정본은 **[Reference 14](./14-game-art-and-ui-direction.ko.md)**입니다. 핵심 요약만 짚으면:

1. **첫 화면은 살아 있는 게임 월드 자체:** 데스크톱·390px 모바일 모두에서 플레이어와 핵심 동사가 가려지지 않아야 합니다.
2. **UI보다 위협이 먼저 읽히게(3계층 명도 분리):** 바닥(플레이필드)을 차분하게 두고 플레이어(`ΔL* ≥ 25`)·활성 위협(`ΔL* ≥ 30`)이 먼저 튀게 하며, HUD는 위협보다 조용한 게임 재질 톤을 유지합니다.
3. **4계층 정보 배치:** 물체 자체 변화는 **다이이제틱**, 바닥 예고 타이밍 바는 **스페이셜**, 화면 가장자리 압박은 **메타**, 정확한 수치·시스템 조작(음소거·흔들림 줄이기)만 **HUD**에 둡니다. 버튼 아이콘에 이모지 대신 모노크롬 SVG를 씁니다.
4. **여운(Aftermath) 250~400ms 확보:** 마지막 타격·파괴 순간에 결과 모달을 같은 틱에 덮어 버리지 않고 250~400ms 여운을 보여 주되, 재도전 입력은 여운 중에도 즉시 수락합니다.
