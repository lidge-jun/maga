# Reference 17 — 프로토타입을 스튜디오 수준으로 다듬는 실전 가이드

> 영문 정본: [17-prototype-to-studio-quality-up-playbook.md](./17-prototype-to-studio-quality-up-playbook.md)
>
> **목적:** 플레이 가능한 그레이박스를 작은 단계로 다듬어 통일감 있는 완성작으로 끌어올립니다. 단계마다 통과 시험이 있습니다.

**근거 표기**
- **[Opened]** 원문 페이지, 논문, 슬라이드, 코드를 읽었습니다.
- **[Default]** MAGA가 제안하는 시작값이며 플레이테스트가 필요합니다.

아트 방향은 [Reference 14](./14-game-art-and-ui-direction.ko.md)에서 정합니다. 복사해서 쓰는 짧은 버전은 `maga recipe`의 `game-feel`, `juice-camera`, `i2i-sprite-ui`, `3d-stylized`, `audio-layering`에 있습니다.

**고치는 순서:** 조작 → 가독성 → 타격 타이밍 → 실패와 재도전 → 오디오 → 통일된 아트 → 장식.

---

## 1. 비주얼 업그레이드 사다리

한 단계를 끝낸 뒤 다음으로 갑니다. 읽히지 않는 화면에 디테일을 더하면 고치기 더 어려워집니다.

| 단계 | 2D·2.5D | 3D | 통과 시험 |
|---|---|---|---|
| **0. 그레이박스** | 최종 카메라와 히트박스를 갖춘 평면 도형 | 최종 카메라와 스케일을 갖춘 기본 도형 | 아트 없이도 누군가 스스로 재도전한다 |
| **1. 읽힘** | 배경, 플레이 공간, 액터·위협의 3단 명도 | 같은 명도 구분과 뚜렷한 실루엣 | 가장 복잡한 프레임을 360px 흑백으로 줄여도 플레이어, 위협, 목표가 보인다 |
| **2. 통일감** | 스타일 기준 이미지 하나에서 배경, 캐릭터, UI가 나온다 | 재질, 모서리, 빛의 언어가 하나다 | 다른 게임에서 가져온 듯한 에셋이 없다 |
| **3. 완성도** | 표정, 보조 움직임, 접촉 그림자 | 림라이트, 반사, 모서리 마모, 카메라 반응 | 대기, 행동, 실패, 재도전이 모두 의도한 장면처럼 보인다 |

### 단계별 점검

**0단계 → 1단계**
- [ ] 액터와 주변 배경의 차이가 `ΔL* ≥ 20`이다. [Default] 출시 목표는 Reference 14의 플레이어 25, 활성 위협 30이다.
- [ ] 의미 있는 비텍스트 그래픽이 인접 색과 **3:1 대비**를 이룬다([WCAG 2.2](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html)). [Opened] 이 기준은 UI 요소와 내용을 이해하는 데 필요한 그래픽에 적용된다. MAGA는 위협 표시의 하한으로도 쓴다.
- [ ] 모든 위협이 색 없이도 읽힌다.

**1단계 → 2단계**
- [ ] 승인된 기준 이미지나 장면이 하나 있다.
- [ ] 컨택트 시트에서 빛 방향, 선 굵기, 가장자리 처리, 텍스처 밀도가 일치한다.
- [ ] 버튼과 HUD가 게임 세계의 재질로 만들어졌다.

**2단계 → 3단계**
- [ ] 대기, 힘주기, 위험, 실패, 회복의 포즈나 표정이 서로 다르다.
- [ ] 모든 액터에 접촉 그림자가 있다.
- [ ] 흔들림 줄이기와 저사양 설정에서도 완성돼 보인다.
- [ ] 사람이 데스크톱과 390px 캡처를 검토했다.

### 그림자와 실루엣

Valve의 [*Team Fortress 2* 논문](https://cdn.fastly.steamstatic.com/apps/valve/2007/NPAR07_IllustrativeRenderingInTeamFortress2.pdf)은 그림자를 검정 대신 차가운 색으로 보내고, 실루엣은 어두운 외곽선 대신 림 하이라이트로 강조한다고 설명합니다. [Opened] 출발점으로 삼은 뒤 자기 게임의 빛에 맞춥니다.

---

## 2. 기준 이미지 하나로 만드는 2D·2.5D

아래 순서는 MAGA 기본값이며 일러스트풍 예제 게임에 사용했습니다. 화풍 흔들림을 줄여 주지만 프레임마다 확인하는 일은 여전히 필요합니다.

### 2.1 작업 순서
1. **배경을 먼저 승인합니다.** 나머지 모든 것의 빛, 팔레트, 선, 질감을 정합니다.
2. **캐릭터를 배경에 맞춥니다.** 배경을 `i2i` 레퍼런스로 넣어 캐릭터 시트를 만듭니다.
3. **승인된 캐릭터와 원래 기준 이미지로 표정을 만듭니다.** 매번 원본으로 돌아가면 누적되는 흔들림이 줄어듭니다.
4. **같은 기준 이미지로 UI 스프라이트 시트를 만듭니다.** 버튼, HUD 프레임, 아이콘, 결과 물건을 포함합니다.
5. **배경을 지우고 가장자리를 정리하고 피벗을 확인합니다.**
6. **실제 플레이 크기의 컨택트 시트**에 모든 표정, 방향, 버튼 상태를 모읍니다.
7. 파일마다 **생성기, 라이선스, 고지 내용을 기록**합니다([Reference 03](./03-modeling-hybrid-pipeline.ko.md)).

방향과 장비가 많아지면 흔들림도 커집니다. 수십 프레임을 생성하기 전에 리깅한 3D 모델에서 시트를 굽는 비용과 비교합니다.

### 2.2 흰 배경 제거

이미지 테두리에서 시작해 이어진 흰 영역만 지웁니다. 그래야 캐릭터 안쪽의 흰 눈과 하이라이트가 남습니다. 알파를 1px 부드럽게 한 뒤 가장자리에 섞인 흰색을 **`F = (C - (1 - a)) / a`**로 제거하고 0~1로 제한합니다.

```ts
// rgba is ImageData.data from an opaque image on a near-white background. It is edited in place.
export function removeWhiteMatte(rgba: Uint8ClampedArray, w: number, h: number, near = 244): void {
  const bg = new Uint8Array(w * h);
  const stack: number[] = [];
  const visit = (x: number, y: number): void => {
    if (x < 0 || y < 0 || x >= w || y >= h) return;
    const p = y * w + x;
    if (bg[p]) return;
    const i = p * 4;
    if (rgba[i] < near || rgba[i + 1] < near || rgba[i + 2] < near) return;
    bg[p] = 1;
    stack.push(p);
  };
  for (let x = 0; x < w; x += 1) { visit(x, 0); visit(x, h - 1); }
  for (let y = 0; y < h; y += 1) { visit(0, y); visit(w - 1, y); }
  while (stack.length > 0) {
    const p = stack.pop() as number;
    const x = p % w;
    const y = (p - x) / w;
    visit(x + 1, y); visit(x - 1, y); visit(x, y + 1); visit(x, y - 1);
  }

  for (let y = 0; y < h; y += 1) {
    for (let x = 0; x < w; x += 1) {
      const p = y * w + x;
      const i = p * 4;
      if (bg[p]) { rgba[i + 3] = 0; continue; }
      let solid = 0;
      let count = 0;
      for (let dy = -1; dy <= 1; dy += 1) {
        for (let dx = -1; dx <= 1; dx += 1) {
          const nx = x + dx;
          const ny = y + dy;
          if (nx < 0 || ny < 0 || nx >= w || ny >= h) continue;
          count += 1;
          solid += bg[ny * w + nx] ? 0 : 1;
        }
      }
      const a = solid / count;                       // 1 px feather
      if (a < 1) {
        for (let c = 0; c < 3; c += 1) {
          const C = rgba[i + c] / 255;
          rgba[i + c] = 255 * Math.min(1, Math.max(0, (C - (1 - a)) / a));
        }
      }
      rgba[i + 3] = 255 * a;
    }
  }
}
```

- 배경에 닿은 흰옷은 함께 지워질 수 있습니다. 이런 캐릭터는 대비되는 단색 배경으로 생성해 공식을 바꾸거나 투명 배경 출력을 요청합니다.
- 검정, 흰색, 실제 배경 위에서 각각 확인합니다.

### 2.3 글자가 안정적인 질감 버튼

이미지, 회전, 필터는 `::before`에 둡니다. 글자는 변형되지 않은 요소에 남습니다.

```css
.game-btn {
  position: relative;
  isolation: isolate;
  border: 0;
  background: none;
}
.game-btn::before {
  content: "";
  position: absolute;
  inset: 0;
  z-index: -1;
  background: url("./ui/button.webp") center / 100% 100% no-repeat;
  transform: rotate(-1.5deg);
  filter: drop-shadow(0 3px 0 rgb(0 0 0 / 0.4));
}
.game-btn:active::before { transform: rotate(-1.5deg) scale(1.04, 0.92); }
.game-btn:focus-visible { outline: 3px solid currentColor; outline-offset: 4px; }
```

`isolation: isolate`는 음수 `z-index`를 버튼 안에 가둡니다. GPU 합성 필터 아래에서 글자가 사라진 뒤 이 구조를 쓴 프로젝트가 있습니다. 이번 문서 작업에서는 그 브라우저 버그를 재현하지 않았으므로 예방책으로 봐 주세요.

### 2.4 깊이감 [Default]
- **패럴랙스:** 먼 층 0.1~0.2, 중간층 0.4~0.6, 플레이 공간 1.0, 전경 1.1~1.3에서 시작합니다.
- **접촉 그림자:** 물체가 떠오를수록 그림자를 넓히고 흐리게 합니다.

### 2.5 깜빡이지 않는 표정 전환

실제 위험도로 표정을 바꿉니다. 나가는 기준을 들어가는 기준보다 낮게 두면(히스테리시스) 표정이 깜빡이지 않습니다.

```ts
export type Mood = 'idle' | 'effort' | 'panic';

export function nextMood(current: Mood, danger: number): Mood {
  if (current === 'panic') return danger < 0.65 ? 'effort' : 'panic';
  if (danger > 0.8) return 'panic';
  if (current === 'effort') return danger < 0.3 ? 'idle' : 'effort';
  return danger > 0.45 ? 'effort' : 'idle';
}
```

판이 끝날 때 쓸 `aftermath` 포즈는 따로 추가합니다.

### 2.6 스쿼시, 스트레치, 스프링

*Celeste*는 점프 순간 스케일을 `(0.6, 1.4)`로 바꾸고 축마다 초당 `1.75`씩 1로 되돌립니다. 약 229ms가 걸립니다. [Opened, [Player.cs](https://raw.githubusercontent.com/NoelFB/Celeste/master/Source/Player/Player.cs)]

머리카락, 손잡이, UI에는 감쇠 스프링을 씁니다. 감쇠비가 1보다 작으면 목표를 넘어갔다 돌아오고, 1이면 출렁임 없이 멈춥니다. 아래 해는 [Juckett의 유도](https://www.ryanjuckett.com/damped-springs/)를 따르며 [Opened] 시간 간격이 달라도 안정적입니다. 매달린 물체는 0.35~0.5, UI는 0.8~1.0에서 시작합니다. [Default]

```ts
export interface Squash { x: number; y: number }

const approach = (value: number, target: number, max: number): number =>
  value < target ? Math.min(target, value + max) : Math.max(target, value - max);

export const onJump = (s: Squash): void => { s.x = 0.6; s.y = 1.4; };

export function recoverSquash(s: Squash, dt: number): void {
  s.x = approach(s.x, 1, 1.75 * dt);
  s.y = approach(s.y, 1, 1.75 * dt);
}

export interface Spring { pos: number; vel: number }

// omega is angular frequency in radians per second. ratio is limited to 0..1.
export function stepSpring(s: Spring, target: number, omega: number, ratio: number, dt: number): void {
  const z = Math.min(1, Math.max(0, ratio));
  const y = s.pos - target;
  const v = s.vel;
  if (z > 0.9999) {
    const e = Math.exp(-omega * dt);
    const k = v + omega * y;
    s.pos = target + (y + k * dt) * e;
    s.vel = (v - k * omega * dt) * e;
    return;
  }
  const a = z * omega;
  const b = omega * Math.sqrt(1 - z * z);
  const e = Math.exp(-a * dt);
  const c = Math.cos(b * dt);
  const n = Math.sin(b * dt);
  s.pos = target + e * (y * c + ((v + a * y) / b) * n);
  s.vel = e * (v * c - ((a * v + omega * omega * y) / b) * n);
}
```

이 값은 보이는 노드에만 적용합니다. 히트박스는 시뮬레이션 크기를 유지합니다.

---

## 3. 스타일라이즈드 3D

### 3.1 림라이트

TF2 논문은 림 하이라이트를 프레넬 항으로 가리며, 보통 **`(1 - n·v)^4`**를 쓴다고 설명합니다. 환경광 림에는 0 이상으로 제한한 `n·u`도 곱해 위를 향한 면이 더 밝습니다. [Opened]

```glsl
// N, V and UP are normalized and in the same space.
float fresnel = pow(1.0 - clamp(dot(N, V), 0.0, 1.0), 4.0);
float upward  = max(dot(N, UP), 0.0);
color += rimColor * rimMask * fresnel * upward;
```

이 코드는 환경광 부분만 담았습니다. TF2 셰이더 전체는 장면 조명에서 나오는 넓은 Phong 림도 더합니다. `rimMask`로 눈, 입, 깊은 주름에는 림이 생기지 않게 합니다.

### 3.2 환경광과 톤매핑

금속에는 비칠 대상이 필요합니다. [`PMREMGenerator`](https://threejs.org/docs/pages/PMREMGenerator.html)로 환경맵을 만들어 `scene.environment`에 연결합니다. [Opened]

색을 다듬기 전에 톤매퍼부터 정합니다. [Khronos PBR Neutral](https://raw.githubusercontent.com/KhronosGroup/ToneMapping/main/PBR_Neutral/README.md)은 기본 색을 충실하게 재현하도록 설계돼 색 신호가 중요한 게임에 맞습니다. [Opened] 분위기가 더 중요하면 같은 프레임에서 AgX, ACES와 비교합니다.

```ts
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

export function setupStylizedLight(renderer: THREE.WebGLRenderer, scene: THREE.Scene): () => void {
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.toneMappingExposure = 1;
  renderer.shadowMap.enabled = true;

  const pmrem = new THREE.PMREMGenerator(renderer);
  const env = pmrem.fromScene(new RoomEnvironment(), 0.04);
  scene.environment = env.texture;
  pmrem.dispose();

  // Warm key and cool fill. Shadows move toward blue and stay above black.
  const key = new THREE.DirectionalLight(0xfff0d8, 2.4);
  key.position.set(4, 7, 5);
  key.castShadow = true;
  const fill = new THREE.HemisphereLight(0x9db8ff, 0x5a5270, 0.7);
  scene.add(key, fill);

  return () => {
    scene.remove(key, fill);
    scene.environment = null;
    env.dispose();
  };
}
```

빛의 색과 세기는 기본값입니다. WebGPU 렌더러는 `three/webgpu`의 `PMREMGenerator`를 씁니다.

### 3.3 카메라 흔들림과 추적

[Eiserloh의 GDC 2016 슬라이드](http://www.mathforgameprogrammers.com/gdc2016/GDC2016_Eiserloh_Squirrel_JuicingYourCameras.pdf)는 다음을 권합니다. [Opened]
- `trauma`를 0~1로 유지하고, 사건마다 0.2나 0.5를 더하고, 일정한 속도로 줄입니다.
- 부드러운 노이즈에 `trauma²`나 `trauma³`를 흔들림 세기로 곱합니다.
- 2D는 이동과 회전을 함께 쓰고, 3D는 **회전만** 씁니다.

슬라이드의 30%, 60%, 90% 트라우마가 3%, 22%, 73% 흔들림이 되는 예시는 `trauma³`과 맞습니다. 제곱이면 9%, 36%, 81%입니다.

60FPS에서 프레임당 추적 가중치 0.1은 "꽤 빠르다"고 설명합니다. 프레임률과 무관한 식은 **`1 - exp(-6.32 * dt)`**입니다. `-60 × ln(0.9)`가 약 6.32이기 때문이며, 이 환산은 MAGA가 계산했습니다.

```ts
const hash = (n: number): number => {
  const s = Math.sin(n * 127.1) * 43758.5453;
  return (s - Math.floor(s)) * 2 - 1;
};

// Smooth value noise in -1..1.
export function noise1(t: number, seed: number): number {
  const i = Math.floor(t);
  const f = t - i;
  const u = f * f * (3 - 2 * f);
  return hash(i + seed * 57) * (1 - u) + hash(i + 1 + seed * 57) * u;
}

export class CameraShake {
  private trauma = 0;
  private time = 0;
  constructor(private readonly maxRad = 0.06, private readonly decayPerSec = 1.2, public reduceMotion = false) {}

  add(amount: number): void { this.trauma = Math.min(1, this.trauma + amount); }

  // Call with real dt after the follow camera. Add the result to camera rotation in 3D.
  step(dt: number): { pitch: number; yaw: number; roll: number } {
    this.time += dt;
    const shake = this.reduceMotion ? 0 : this.trauma ** 2 * this.maxRad;
    this.trauma = Math.max(0, this.trauma - this.decayPerSec * dt);
    const t = this.time * 18;
    return { pitch: shake * noise1(t, 1), yaw: shake * noise1(t, 2), roll: shake * noise1(t, 3) };
  }
}

export const follow = (current: number, target: number, dt: number, rate = 6.32): number =>
  current + (target - current) * (1 - Math.exp(-rate * dt));
```

### 3.4 플레이를 위한 애니메이션 원칙

Cooper의 [게임용 12가지 애니메이션 원칙](https://www.gameanim.com/2019/05/15/the-12-principles-of-animation-in-video-games/)에서 유용한 내용을 골랐습니다. [Opened]

| 원칙 | 게임에서의 활용 |
|---|---|
| **예비 동작** | 플레이어 선딜은 짧게 합니다. 적의 예고는 읽어야 하므로 더 긴 편이 좋습니다 |
| **팔로스루와 겹침** | 조작권을 일찍 돌려주고, 새 입력이 없을 때만 남은 동작을 재생합니다 |
| **스쿼시와 스트레치** | 충돌체는 그대로 두고 보이는 메시로 속도와 충격을 표현합니다 |
| **연출 배치** | 카메라를 빼앗지 않고 지형, 빛, 포즈로 시선을 이끕니다 |
| **타이밍** | 큰 효과에는 긴 예비 동작을 붙여 위험과 보상을 만듭니다 |
| **매력** | 플레이 카메라에서 실루엣을 확인합니다 |

적의 공격마다 바닥 도형, 몸 포즈, 소리를 함께 씁니다. [Default]

---

## 4. 타이밍, 관용, 손맛

확인된 값은 공개된 *Celeste* [Player.cs](https://raw.githubusercontent.com/NoelFB/Celeste/master/Source/Player/Player.cs)에서 가져왔습니다. 개발자는 이런 판정이 [플레이어에게 조금 유리하게 조정돼 있다](https://www.maddymakesgames.com/articles/celeste_and_forgiveness/index.html)고 설명합니다. [Opened]

| 기법 | *Celeste* 확인값 | 시작 범위 [Default] |
|---|---|---|
| 가벼운 히트스톱 | 대시 때 **50ms** 정지 | 35~65ms |
| 강한 히트스톱 | 폭발 발사 때 **100ms** 정지 | 80~140ms |
| 코요테 타임 | **100ms** | 80~120ms |
| 가변 점프 유지 | **200ms** | 150~220ms |
| 대시 | **150ms** | 120~180ms |
| 모서리 보정 | 320×180 화면에서 **4px** | 화면 높이의 약 2% |
| 점프 정점 | 점프를 누른 채 40px/s 아래면 중력 절반 | 점프 높이에 맞춰 조정 |
| 점프 버퍼 | 설명은 있으나 수치 없음 | 65~130ms |
| 플레이어 선딜 | 없음 | 가벼움 30~80ms, 강함 100~200ms |

가벼운 타격 50ms, 강한 타격 100ms는 Reference 05, 14, 17의 모든 범위에 들어갑니다.

- **타격 피드백은 한 틱에 시작합니다.** 히트스톱, 포즈, 소리, 흔들림, 파티클을 함께 냅니다.
- **효과 예산을 정합니다.** 3,018명 연구에서 효과 없음과 극단 모두 중간·높음보다 나빴습니다([Reference 16](./16-science-of-fun-and-player-psychology.ko.md)).
- **경쟁 판정에서는 규칙을 맞춥니다.** 멀티플레이에서는 서버도 같은 관용 규칙을 써야 합니다.

### 실패와 재도전 [Default]
1. 실패 포즈를 300~400ms 유지하되 **재도전 입력은 즉시 받습니다.**
2. 결과를 승차권이나 영수증 같은 세계 속 물건으로 보여 줍니다.
3. "4.2cm 모자람"처럼 실제로 측정한 차이를 적습니다.
4. 메모리에서 상태를 초기화합니다. 페이지를 새로 읽거나 에셋을 다시 풀지 않고, 재도전 입력부터 조작 가능한 프레임까지 100ms 미만을 목표로 합니다.

---

## 5. 겹쳐 만드는 타격음

짧은 클릭, 음정 있는 몸통, 바람 소리를 겹칩니다. 콤보마다 몸통을 반음씩 최대 12단계 올리고 실수하면 초기화합니다. [Default]

반복음은 최대 ±5% 바꿔 기계적인 느낌을 줄입니다. 반음은 약 5.9%이므로 콤보 중에는 몸통을 ±1%만 바꿉니다. 더 크게 바꾸면 올라가는 음계가 흐려집니다.

```ts
export interface HitOptions { combo?: number; power?: number; random?: () => number }

const spread = (random: () => number, amount: number): number => 1 + (random() * 2 - 1) * amount;

export function createNoise(ctx: BaseAudioContext, seconds = 0.4): AudioBuffer {
  const buffer = ctx.createBuffer(1, Math.ceil(ctx.sampleRate * seconds), ctx.sampleRate);
  const data = buffer.getChannelData(0);
  for (let i = 0; i < data.length; i += 1) data[i] = Math.random() * 2 - 1;
  return buffer;
}

export function playHit(ctx: BaseAudioContext, out: AudioNode, noise: AudioBuffer, options: HitOptions = {}): void {
  const { combo = 0, power = 1, random = Math.random } = options;
  const t = ctx.currentTime;
  const scale = 2 ** (Math.min(Math.max(combo, 0), 12) / 12);

  const layer = (
    source: AudioScheduledSourceNode, type: BiquadFilterType,
    frequency: number, peak: number, decay: number, length: number,
  ): void => {
    const filter = ctx.createBiquadFilter();
    const gain = ctx.createGain();
    filter.type = type;
    filter.frequency.value = frequency;
    gain.gain.setValueAtTime(peak * Math.min(1, Math.max(0, power)), t);
    gain.gain.setTargetAtTime(0, t, decay);
    source.connect(filter).connect(gain).connect(out);
    source.start(t);
    source.stop(t + length);
  };
  const burst = (): AudioBufferSourceNode => {
    const source = ctx.createBufferSource();
    source.buffer = noise;
    source.playbackRate.value = spread(random, 0.05);
    return source;
  };

  layer(burst(), 'highpass', 3000, 0.25, 0.004, 0.03);          // click

  const body = ctx.createOscillator();
  const pitch = scale * spread(random, combo > 0 ? 0.01 : 0.05);
  body.type = 'triangle';
  body.frequency.setValueAtTime(220 * pitch, t);
  body.frequency.exponentialRampToValueAtTime(110 * pitch, t + 0.12);
  layer(body, 'lowpass', 2400, 0.4, 0.05, 0.35);                // pitched body

  layer(burst(), 'bandpass', 900, 0.18, 0.03, 0.2);             // air
}
```

- 노이즈 버퍼는 한 번만 만듭니다. 첫 사용자 입력에서 오디오 컨텍스트를 재개합니다.
- 소리가 리플레이를 바꾸지 않도록 난수를 게임 난수와 분리합니다.
- 지수 램프는 0에 닿을 수 없으므로 음량에는 `setTargetAtTime`을 씁니다.
- 모든 소리를 리미터가 있는 버스로 보내고 휴대폰 스피커로 들어 봅니다.
- *Peggle*이나 *Balatro*의 콤보 음정에 관한 개발자 출처는 찾지 못했습니다. 이 기법을 두 게임의 공으로 적지 않습니다.

---

## 6. 내 게임은 왜 싸구려처럼 느껴질까?

진단은 위 출처를 바탕으로 MAGA가 정리했습니다. 가장 먼저 해당하는 증상부터 고칩니다.

| # | 증상 | 유력한 원인 | 첫 번째 처방 |
|---|---|---|---|
| 1 | **조작이 둥둥 뜬다** | 일정한 중력, 느린 가속, 관용 없음 | 가변 점프, 빠른 낙하, 코요테 100ms, 입력 버퍼 |
| 2 | **화면이 납작하다** | 명도가 비슷하고 그림자가 검다 | 3단 명도로 재정리, 그림자를 차갑게, 림과 접촉 그림자 추가 |
| 3 | **타격이 가볍다** | 피드백이 서로 다른 프레임에 시작한다 | 히트스톱, 포즈, 소리, 흔들림을 한 틱에 발생 |
| 4 | **타격 때 어지럽다** | 무작위 떨림 또는 3D 이동 흔들림 | 부드러운 노이즈, `trauma²`, 회전만 사용, 흔들림 줄이기 |
| 5 | **금속이 검거나 플라스틱 같다** | 환경 반사 없음, 균일한 거칠기 | PMREM 환경맵 추가, 거칠기 변화 |
| 6 | **색 신호가 흐릿하다** | 팔레트를 먼저 정하고 톤매퍼를 바꿨다 | 같은 프레임에서 Neutral과 AgX 비교 후 재조정 |
| 7 | **웹앱처럼 보인다** | 둥근 카드, 얇은 아이콘, 시스템 글꼴 | 세계의 재질로 UI를 만들고 상태를 물체로 옮김 |
| 8 | **대기 화면이 죽어 있다** | 모든 것이 같은 박자로 반복된다 | 호흡, 깜빡임, 시차를 둔 보조 스프링 |
| 9 | **소리가 금방 질린다** | 똑같은 샘플 하나 | 클릭, 몸통, 바람을 겹치고 음정 변화와 음량 상한 적용 |
| 10 | **실패가 허무하다** | 결과 카드가 순간을 가린다 | 포즈 유지, 실제 차이 표시, 즉시 재도전 |

난이도가 지루하다면 겉을 다듬어도 해결되지 않습니다. [Reference 13](./13-viral-fun-and-idea-to-playable.ko.md)의 스테이지 사다리로 돌아갑니다.

---

## 7. 출시 검토

- [ ] 같은 순간, 같은 크기로 전후 캡처를 비교한다.
- [ ] 소리를 끄고 플레이한 뒤 화면을 흑백으로도 플레이한다.
- [ ] 흔들림 줄이기를 켜고 플레이한다.
- [ ] 중급 휴대폰 390px 화면에서 시험하고 휴대폰 스피커로 듣는다.
- [ ] 같은 시드와 입력이 효과 유무와 관계없이 같은 결과를 내는지 확인한다.
- [ ] `maga verify --project . --ship`을 실행한다.
- [ ] 제작하지 않은 사람에게 검토를 부탁한다. 그 전까지는 `NOT RUN: human visual sign-off`로 보고한다.

여기서 스튜디오 수준이란 일관된 결정과 꼼꼼한 확인을 뜻합니다. 이 사다리는 상업적 성과를 보장하지 않으며, 자동 검사는 아름다움이나 재미를 승인할 수 없습니다.
