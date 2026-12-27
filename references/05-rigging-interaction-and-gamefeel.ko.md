# Reference 05 — Rigging, Animation, Interaction & Game Feel (Web vs Native)

> 영문 정본: [05-rigging-interaction-and-gamefeel.md](./05-rigging-interaction-and-gamefeel.md)
>
> **근거 표기:** **[Opened]** v1.4.0에서 원문을 읽음. **[Internal]** `koreauni-gta` 측정. **[Default]** 플레이테스트가 필요한 MAGA 튜닝 범위. 표기가 없는 논문·강연은 이전 버전에서 가져왔으며 v1.4.0에서 다시 읽지 않았다.

짧은 버전은 `maga recipe game-feel`, `maga recipe juice-camera`로 볼 수 있다.

---

## 1. 자동 리깅 · 스키닝 · 군중 렌더링 파이프라인

### 1.1 최신 AI 자동 리깅 (2025–2026 패러다임 전환)
- **UniRig** (VAST AI/Tsinghua, SIGGRAPH 2025, `VAST-AI-Research/UniRig`): Skeleton Tree Tokenization + Rig-XL(14K+). 인간·사족·몬스터·기계 임의 토폴로지 자동 리깅.
- **SkinTokens / TokenRig** (VAST AI, 2026, `VAST-AI-Research/SkinTokens`): FSQ-CVAE 이산 토큰 + RL로 스키닝 가중치 정확도 98~133% 향상.
- **MagicArticulate & Puppeteer** (Seed3D, CVPR 2025 / NeurIPS Spotlight): Articulation-XL(33K~48K) 기반 자기회귀 스켈레톤 + 측지 확산 스키닝.
- **RigAnything** (SIGGRAPH TOG 2025) / **RigNet** (SIGGRAPH 2020 베이스라인).

자동 리깅 결과는 초안이다. 승인 전에 출하 동작을 모두 재생해 손, 얼굴, 무기, 관절을 확인한다.

### 1.2 실무 리타게팅 및 군중 최적화
- **공용 뼈대 원칙 (`koreauni-gta`):** 외부 Mixamo/Tripo/VRM 모델도 원본 클립을 바로 재생하지 않고 **공용 휴머노이드 뼈대(52본 또는 VRM 표준)**로 리타게팅하여 탑승·발 접지·전투·넘어짐을 일원화한다. Mixamo 리타게팅 시 본별 rest-pose 오프셋이 필수이며, 모든 플랫폼에서 **정점당 최대 4본(`JOINTS_0`/`WEIGHTS_0`)**을 엄수한다.
- **2계층 군중 렌더링 (CPU 스키닝 병목 돌파):**
  - `SkinnedMesh`는 CPU 비용이 `본 수 × 개체 수`에 선형 비례한다(400명 기준 12본 ~5ms, 48본 16.6ms 초과).
  - **해법:** 원거리 군중(수백~2만 명)은 사전 베이크된 **VAT(Vertex Animation Texture) / 포즈 `DataTexture` + `InstancedMesh` 1드로우콜**(*Zombies Per Minute*, *Where's Walter?*, `koreauni-gta` 420명), 카메라 **28m 이내(`31m` 강등 히스테리시스, 화질별 최대 8/16/24명)**만 풀 3D 리깅 NPC로 승격한다. (모바일 텍스처 4096px 한계 주의.)
- **런타임 IK & 블렌딩:** `AnimationMixer` 크로스페이드 + 상/하체 레이어 분리 HFSM + 발 접지/조준용 `CCDIKSolver` 또는 FABRIK. VRM 사용 시 `three-vrm #1915` 스프링본 `center` 누수 주의.

---

## 2. 타격감(Game Feel / Juice) 정량 규격

| 요소 | 출처 / 원리 | MAGA 기본 정량 파라미터 |
|---|---|---|
| **히트스톱 (Hitstop)** | `Endless Curse` / `koreauni-gta` | 경타 **0~50ms (2~3f)**, 강타 **60~100ms (4~6f)**, 보스/마무리 **120~200ms (7~12f)**. 최소 쿨다운 250ms. **게임 시간만 0~8%로 감속하고 렌더·UI·사운드·카메라 셰이크는 실시간 유지** [Default] |
| **카메라 셰이크** | Squirrel Eiserloh, [GDC 2016 슬라이드](http://www.mathforgameprogrammers.com/gdc2016/GDC2016_Eiserloh_Squirrel_JuicingYourCameras.pdf) [Opened] | `shake = trauma²` (또는 `trauma³`) × Perlin/Simplex 노이즈. 추적 카메라 계산 뒤에 가산. **3D는 회전만**, 2D는 이동과 회전을 함께 사용 |
| **코요테 타임 & 입력 버퍼** | 기법은 *Celeste*, 범위는 `koreauni-gta` | 코요테 타임 **80~150ms (5~10f)**, 점프/공격 입력 버퍼 **65~130ms (4~8f)**, 코너 보정, 정점 중력 완화 [Default] |
| **다중 감각 동기화** | Swink (2008) / Jonasson & Purho (2012) / Nijman (2013) | 판정 프레임에 `[히트스톱 + 피격 화이트 플래시(1~3f) + Trauma² 셰이크 + 넉백 임펄스 + 방향성 스파크 VFX + 피치 랜덤화 SFX]` 동시 발화 |
| **파티클 & 파괴** | `koreauni-gta` / 벤치마크 | 초당 50회 폭발 시 커스텀 `Points`/셰이더 타임스탬프 파티클(0.18ms/2콜) 또는 `three.quarks`(0.71ms/3콜). 파괴 기물은 풀링(최대 24개)·60초/140m 밖 자동 복구 |

### *Celeste*의 실제 값

공개된 [Player.cs](https://raw.githubusercontent.com/NoelFB/Celeste/master/Source/Player/Player.cs)에서 확인했다. [Opened]

| 기법 | 확인값 |
|---|---|
| 대시 순간 정지 | 50ms |
| 폭발 발사 정지 | 100ms |
| 코요테 타임 | 100ms |
| 가변 점프 유지 | 200ms |
| 대시 지속 | 150ms |
| 위쪽·대시 모서리 보정 | 320×180 화면에서 각각 4px |
| 정점 부근 절반 중력 | 점프를 누른 채 40px/s 아래 |

위 표의 범위는 이 값보다 넓다. 이전 버전은 히트스톱 범위를 Sakurai, 코요테 범위를 Thorson의 것으로 적었다. v1.4.0 검토에서는 *Celeste* 값만 확인됐으므로 나머지 범위는 MAGA 기본값으로 본다. **가벼운 타격 50ms, 강한 타격 100ms, 코요테 100ms는 *Celeste*와 MAGA의 모든 범위를 함께 만족한다.**

*Celeste* 개발자는 시간과 위치 판정이 [플레이어에게 조금 유리하게 조정돼 있다](https://www.maddymakesgames.com/articles/celeste_and_forgiveness/index.html)고 설명한다. [Opened] 점프 버퍼는 수치 없이 소개한다.

### 2.1 고정 틱에서 코요테 타임, 버퍼, 가변 점프

60Hz 고정 시뮬레이션에서 `stepJump`를 호출한다. 입력은 한 번만 소비되므로 버튼을 누르고 있어도 점프가 반복되지 않는다.

```ts
export interface JumpInput { pressed: boolean; held: boolean }
export interface JumpState { coyote: number; buffer: number; hold: number; vy: number }

export const JUMP = {
  coyote: 0.1, buffer: 0.1, hold: 0.2,        // seconds
  speed: 8, gravity: 28, peakSpeed: 1.2,      // meters, tune to your jump height
} as const;

export const createJump = (): JumpState => ({ coyote: 0, buffer: 0, hold: 0, vy: 0 });

/** Returns true on the tick the jump starts. y is up. */
export function stepJump(s: JumpState, input: JumpInput, grounded: boolean, dt: number): boolean {
  s.coyote = grounded ? JUMP.coyote : Math.max(0, s.coyote - dt);
  s.buffer = input.pressed ? JUMP.buffer : Math.max(0, s.buffer - dt);
  if (grounded && s.vy < 0) s.vy = 0;

  const started = s.buffer > 0 && s.coyote > 0;
  if (started) {
    s.vy = JUMP.speed;
    s.hold = JUMP.hold;
    s.buffer = 0;
    s.coyote = 0;
    return true;
  }

  s.hold = input.held ? Math.max(0, s.hold - dt) : 0;
  if (s.hold > 0 && s.vy > 0) return false;   // keep launch speed while held
  if (!grounded) {
    const nearPeak = input.held && Math.abs(s.vy) < JUMP.peakSpeed;
    s.vy -= JUMP.gravity * (nearPeak ? 0.5 : 1) * dt;
  }
  return false;
}
```

### 2.2 화면을 멈추지 않는 히트스톱

여운을 포함한 모든 상태에서 히트스톱을 줄인다. 플레이 중에만 줄이면 실패 뒤에 타이머가 멈춘 채 남는다.

```ts
export interface HitstopState { remaining: number; cooldown: number }

export function requestHitstop(h: HitstopState, ms: number): boolean {
  if (h.cooldown > 0) return false;
  h.remaining = Math.min(ms, 200) / 1000;
  h.cooldown = 0.25;
  return true;
}

/** Pass real dt. Use the return value for simulation only. UI, audio and shake keep real dt. */
export function stepHitstop(h: HitstopState, realDt: number, slow = 0.04): number {
  h.cooldown = Math.max(0, h.cooldown - realDt);
  if (h.remaining <= 0) return realDt;
  h.remaining = Math.max(0, h.remaining - realDt);
  return realDt * slow;
}
```

---

## 3. 웹 vs 네이티브 OS 구현 차이 및 필수 대응책

| 영역 | 네이티브 OS | 웹 (WebGPU / JS / WASM) | 웹 필수 대응 규약 |
|---|---|---|---|
| **입력→화면 지연** | 5~15ms (RawInput + MPO) | 기본 **40~70ms** | `requestPointerLock({ unadjustedMovement: true })`, `e.getCoalescedEvents()`, WebGPU `alphaMode: 'opaque'`, `onSubmittedWorkDone` 페이싱 |
| **타임스텝** | 전용 시뮬레이션 스레드 | `requestAnimationFrame` 가변 주사율·백그라운드 스로틀링 | **Glenn Fiedler 고정 타임스텝 (60Hz/120Hz)** + `dt <= 0.1s` 클램프(`MAX_SUBSTEPS = 5`) + 렌더 상태 보간 |
| **메모리 & GC** | 수동/아레나 할당 (스파이크 0) | V8/JSC GC가 코요테 타임·히트스톱 타이밍 파괴 | 핫 루프 **`new Vector3`/임시 배열/Promise 생성 0건**(`koreauni-gta` 200프레임 회귀 테스트 강제), 오브젝트 풀링, SoA `TypedArray`, WASM/Worker 격리 |
| **오디오 동기화** | <10ms (WASAPI/CoreAudio) | HTML `<audio>` 사용 시 iOS 프레임 정지 **12~14초** | HTML `<audio>` 금지 → **`new AudioContext({ latencyHint: 'interactive' })`** 로딩 화면 사전 생성+`suspend`, `pointerdown`에서 `resume`, `AudioBuffer` 사전 디코드. 오디오 RNG를 게임 RNG와 분리 |

*네트워크 멀티플레이(Roblox 포함) 타격감:* 클라이언트가 즉시 로컬 선딜·VFX·사운드·히트박스를 예측 연출하고, 서버는 0.5~1.0초 위치 링버퍼로 Lag Compensation 검증 후 히트스톱·넉백·I-Frame을 권위 확정한다.

---

## 4. 휴머노이드 3D 달리기 생체역학 & 얼굴 품질 게이트 (`humanoid: true` 조건부)

> **근거:** David Rosen (*Overgrowth*, GDC 2014), Willer et al. (2024, 달리기 보폭·접지·체공 실측), Prazak et al. (2011, 발 미끄러짐 인지 한계), Holden (IK 언락·블렌드), *Guilty Gear Xrd* (타원체 노멀 전사), MacDorman et al. (2009, 불쾌한 골짜기), Lee et al. (*Eyes Alive*), Three.js/WebGPU 소스, `koreauni-gta` 캐릭터 포렌식 실측.
> **적용 범위:** `assets/asset-manifest.json`에 `humanoid: true` 3D 캐릭터가 선언된 경우에만 강제되며, 토이/동물/차량/2D 게임은 휴머노이드 수치 게이트에서 면제된다. 사람의 시각 검토는 여전히 필요하다([Reference 15](./15-patch-polish-and-world-integrity.ko.md)).

### 4.1 자연스러운 3인칭 달리기 불변식 (`GAIT_METRIC_OUT_OF_RANGE`)
단순 직선 발 미끄러짐이나 NaN 검사만 통과해도 실제 화면에서는 달리기 모션이 크게 어색할 수 있다(`koreauni-gta` 실측: 구 2.4m 클립 상수가 3.42m 클립에 남아 보폭 3.98m 고정·체공 68%·골반 상하동 15.9cm·좌우 절뚝임·3개 클럭 비동기 발생).

1. **이동 거리 기반 단일 위상(Phase):** 보행·달리기 위상은 시간이 아니라 **`phase += (speed * dt) / strideLength(speed)`**로 적분한다(Rosen, GDC 2014). **발·다리, 발소리·먼지 VFX, 카메라 상하동(bob)은 반드시 이 단일 위상 클럭 하나를 공유**한다(`singleClockSynced: true`).
2. **속도-보폭 연동 (고정 보폭 금지):** 속도가 오를 때 케이던스만 폭증시키지 않고 보폭과 케이던스를 함께 스케일한다. 참고 인체 달리기 실측(Willer 2024):
   - `2.78 m/s`: 보폭 `1.02m`, `164 spm`, 접지 `0.228s`, 체공 `0.139s`
   - `3.89 m/s`: 보폭 `1.38m`, `170 spm`, 접지 `0.190s`, 체공 `0.164s`
   - `5.00 m/s`: 보폭 `1.68m`, `180 spm`, 접지 `0.162s`, 체공 `0.174s`
   - `6.11 m/s`: 보폭 `1.88m`, `196 spm`, 접지 `0.144s`, 체공 `0.165s`
   - 키보드 기본 이동은 조깅/보행을 구분하고, 클립 교체 시 블렌드 기준 보폭 상수를 자동 재계산한다.
3. **Three.js `action.syncWith()` 함정 금지 (`syncWithUsed: false`):** Three.js의 `AnimationAction.syncWith()`는 정규화 위상(0~1)이 아니라 **초(seconds)**를 복사하므로 길이가 다른 걷기/달리기 클립을 동기화하면 위상이 틀어진다. 반드시 `action.time = normalizedPhase * clip.duration`으로 직접 동기화한다.
4. **발 미끄러짐·체공·상하동·대칭·기울기 기준 (`qa/character-metrics.json`):**
   - 발 미끄러짐 인지 한계(Prazak 2011: 전후 11~21mm, 횡 5~6mm) → **`footSlideForwardMm <= 10`**, **`footSlideLateralMm <= 5`** (직선뿐 아니라 출발·정지·지그재그 회전 포함)
   - **`airtimePct <= 45`** (양발 동시 체공 과다로 인한 "달 표면 뜀뛰기" 방지)
   - **`pelvisBobCm <= 12`** (인체 자연 범위 6~10cm, 체공 중 골반 가속은 중력 탄도 유지)
   - **`kneeAsymmetryDeg <= 12`** (좌/우 반위상 무릎 각도 차·절뚝임 차단)
   - 발 IK 언락 `0.2m`, IK 블렌드 반감기 `0.1s`, 바디-캡슐 오프셋 클램프 `0.15m`(Holden). 상체 전경 `6~10°` + 가속 스프링, 골반 요 `±9°` 대비 흉부 반대 회전, 회전 뱅크 `10~15°` 클램프(팔 100% 코사인 덮어쓰기 금지).
5. **시각 검수:** 플레이 카메라 각도·거리에서 **8프레임 측면 + 3/4 달리기 컨택트 시트**를 출력하고 사람이 직접 확인한다.

```ts
const STRIDE: ReadonlyArray<readonly [speed: number, stride: number]> = [
  [2.78, 1.02], [3.89, 1.38], [5.0, 1.68], [6.11, 1.88],
];

/** Linear interpolation between measured steps, clamped at both ends. */
export function stepLength(speed: number): number {
  if (speed <= STRIDE[0][0]) return STRIDE[0][1];
  for (let i = 1; i < STRIDE.length; i += 1) {
    const [s1, l1] = STRIDE[i];
    const [s0, l0] = STRIDE[i - 1];
    if (speed <= s1) return l0 + ((speed - s0) / (s1 - s0)) * (l1 - l0);
  }
  return STRIDE[STRIDE.length - 1][1];
}

/** One full cycle contains a left and a right step, so divide by two step lengths. */
export function advanceGait(phase: number, speed: number, dt: number): number {
  return (phase + (speed * dt) / (2 * stepLength(speed))) % 1;
}
```

위 참고값은 한 걸음 거리다. 속도 × 60 ÷ `spm`을 계산하면 같은 값이 나온다. 클립의 보폭이 좌우 한 바퀴를 뜻한다면 분모에 전체 주기 길이를 쓴다. 둘을 섞으면 애니메이션 속도가 두 배로 어긋난다.

### 4.2 불쾌한 골짜기 차단 — 3D 휴머노이드 얼굴 품질 규격 (`FACE_QUALITY_DEFECT`)
1. **근거리 데시메이션 금지 (`nearLodMesh != "lod1"`):** 근거리(예: 카메라 `< 28m`) 캐릭터에 얼굴 보호 없이 데시메이션된 `.lod1.glb`를 단독 출하하면 얼굴 삼각형이 찢어진다. 근거리에는 반드시 `lod0`를 사용하고, `lod1` 생성 시 얼굴/머리 버텍스 그룹을 보호한다([`adapters/openmodeling.md`](../adapters/openmodeling.md)).
2. **눈·눈꺼풀·턱 구조 & 깜빡임:** 닫힌 눈꺼풀 위에 눈을 칠한 단일 융합 메시나 구모델 UV 좌표 하드코딩 깜빡임 패치를 금지한다. 눈동자/눈꺼풀(또는 블렌드셰이프)을 분리하고, 자연 깜빡임(휴식 `~17회/분`, 대화 `~26회/분`) 및 미세 시선 이동(사카드 90%가 `< 15°`, *Eyes Alive*)을 적용한다.
3. **얼굴 UV 밀도 (`faceUvTexelsPerCm >= 12`):** 얼굴 UV가 전체 아틀라스의 1% 미만으로 파편화되면 근접 시 뭉개진다. 얼굴은 별도 아일랜드(또는 전용 헤드 머티리얼)로 최소 **`>= 12 texels/cm`**를 확보한다.
4. **노멀 전사 & `computeVertexNormals()` 금지 (`computeVertexNormalsOnFace: false`):** 스타일라이즈드/툰/저폴리 얼굴에서 자동 평균 버텍스 노멀을 다시 계산하면 콧대·볼에 기괴한 그림자 띠가 생긴다(*Guilty Gear Xrd*). 타원체/스무스 프록시에서 얼굴 노멀을 전사해 익스포트하고 런타임에서 얼굴 메시의 `computeVertexNormals()`를 호출하지 않는다.
5. **피부 셰이더 배선 (`skinShaderWired: true`) & Three.js WebGPU 툰 경계:** 피부/눈/머리카락 전용 셰이더가 존재하면 플레이어와 NPC 머티리얼 모두에 실제 배선되었는지 검증한다. Three.js WebGPU 기본 `MeshToonNodeMaterial`은 명암 경계가 `N·L = 0.4`에 고정되므로, 스타일라이즈드 얼굴에는 명시적 `gradientMap`(`NearestFilter`, `NoColorSpace`)을 공급한다.
6. **포트레이트 컨택트 시트 & 사람 승인 (`HUMAN_VISUAL_SIGN_OFF_PENDING`):** **8방향 요 × 2 카메라 높이 × 5 조명 각도 + 실루엣 + 블러 썸네일 + 깜빡임×표정 조합** 시트를 실제 게임 조명으로 렌더하고 사람이 승인한다(에이전트 자가 승인 금지 — 미승인 시 `NOT RUN: human visual sign-off`).

---

## 5. 3인칭 카메라 · 탑승 전환 조작감 불변식 (`koreauni-gta` 실측 교훈)

1. **카메라 충돌 줌인 스무딩 보존:** 벽·천장 충돌로 카메라를 당길 때 감쇠(smoothing)를 계산한 직후 다음 줄에서 `min()`으로 즉시 덮어쓰면 스무딩이 무효화돼 화면이 튄다(`camera.ts:195-196` 사례). 줌인은 빠르게, 줌아웃은 느리게 비대칭 감쇠하되 감쇠 결과를 클램프하지 않는다.
2. **탑승/하차 카메라-캐릭터 전환 동기화:** 캐릭터 모델이 `0.55s` 블렌드로 승하차하는 동안 카메라만 1프레임 스냅(`camera.ts:127-128`)하면 강한 위화감이 생긴다. 카메라 포지션·FOV 보간 시간을 캐릭터 승하차 블렌드 시간과 일치시킨다.
3. **후진 시 카메라 역정렬 금지:** 차량 속도 벡터로 카메라를 자동 정렬할 때 후진(`forwardSpeed < 0`)까지 동일 정렬을 적용하면 카메라가 180° 뒤집혀 조향이 꼬인다(`camera.ts:154-157`). 후진 중에는 자동 전방 정렬을 비활성화하거나 완만히 억제한다.
4. **자유 탑승 속도 제한 & 막힌 하차 피드백:** 프리플레이 차량 탑승 시 상대 속도 상한을 검증하고, 벽·장애물로 하차가 막혔을 때는 무반응으로 끝내지 않고 즉시 안내 피드백(토스트·효과음·반대편 문 폴백)을 제공한다.

---

## 6. 조작, 온보딩, 텔레메트리 체크리스트

**첫 30초**
- [ ] 게임이 나타난 뒤 3초 안에 튜토리얼 창 없이 첫 입력이 작동한다. [Default]
- [ ] 모든 입력이 다음 렌더 프레임에 눈에 보이는 반응을 낸다.
- [ ] 첫 장애물은 행동 하나를 가르치고 실수를 봐준다.
- [ ] 터치, 키보드, 게임패드로 같은 행동을 할 수 있다.

**조작감**
- [ ] 코요테와 버퍼 구간의 한 틱 안쪽 입력은 성공하고 한 틱 바깥은 실패한다.
- [ ] 누르고 있거나 반복된 키가 두 번째 점프, 구매, 타격을 만들지 않는다.
- [ ] `blur`, `pointercancel`, 일시정지 때 누르던 입력을 모두 해제한다.
- [ ] 히트스톱, 포즈, 소리, 흔들림이 같은 틱에 시작한다.
- [ ] 흔들림 줄이기는 흔들림과 번쩍임을 끄고 타격은 읽히게 남긴다.
- [ ] 효과 유무와 관계없이 같은 시드와 입력이 같은 결과를 낸다.

**난이도**
- [ ] 한 번에 한 구간만 좁힌다. 같은 스테이지에서 관용을 줄이면서 위협까지 빠르게 하지 않는다.
- [ ] 가장 빡빡한 설정에서도 숙련자가 모든 패턴을 통과할 수 있다.

**텔레메트리**

| 이벤트 | 필드 | 답하려는 질문 |
|---|---|---|
| `first_input` | 첫 프레임 이후 ms, 기기 | 조작을 스스로 찾는가? |
| `jump_rejected` | 늦은 ms, 이른 ms, 접지 여부 | 관용 구간이 너무 짧은가? |
| `hit` | 단계, 히트스톱 ms, 프레임 시간 | 느린 기기에서도 피드백이 유지되는가? |
| `stuck_or_rescue` | 위치, 행동 | 어디서 이동이 깨지는가? |
| `settings_changed` | 흔들림 줄이기, 흔들림, 감도 | 기본값이 너무 강한가? |

필요한 정보만 모으고 플랫폼과 지역의 개인정보 규정을 지킨다.

---

## 관련 문서
- 난이도, 니어미스, 피드백 세기의 연구 근거: [Reference 16](./16-science-of-fun-and-player-psychology.ko.md)
- 스프링, 스쿼시, 카메라 코드, 겹친 타격음: [Reference 17](./17-prototype-to-studio-quality-up-playbook.ko.md)
