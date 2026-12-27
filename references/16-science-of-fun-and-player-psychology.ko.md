# Reference 16 — 재미의 과학과 플레이어 심리

> 영문 정본: [16-science-of-fun-and-player-psychology.md](./16-science-of-fun-and-player-psychology.md)
>
> **목적:** 연구를 바탕으로 더 나은 실험을 고릅니다. 여기 실린 어떤 논문도 여러분의 게임이 재미있다고 증명해 주지 않습니다.

**근거 표기**
- **[Opened]** 논문·슬라이드·글·대본 원문을 읽었습니다.
- **[Abstract]** 초록이나 색인 정보만 읽었습니다.
- **[Default]** MAGA가 제안하는 시작값입니다. 출처가 없으며 플레이테스트가 필요합니다.

짧은 버전은 `maga recipe fun-loop`로 볼 수 있습니다. 장난감 코어 제작은 [Reference 13](./13-viral-fun-and-idea-to-playable.ko.md)을 참고하세요.

---

## 1. 흔한 속설과 실제 근거

| 흔한 속설 | 근거가 말하는 것 | 이렇게 적용 |
|---|---|---|
| "중간 난이도가 항상 최고다" | Lomas의 대규모 실험에서는 쉬운 버전이 대체로 더 오래 붙잡았습니다. 중간 난이도는 플레이어가 직접 골랐을 때 가장 좋았습니다 | 1스테이지는 쉽게 만들고 이후 선택권을 줍니다 |
| "니어미스는 항상 재도전을 부른다" | 논쟁 중입니다. 지지하는 연구와 효과를 찾지 못한 연구가 함께 있습니다 | 실제 거리를 정직하게 보여 주고 측정합니다 |
| "끝내지 못한 일이 더 잘 기억난다" | 2025년 메타분석에서 기억 우위는 확인되지 않았습니다. 다시 이어서 하려는 경향은 확인됐습니다 | 정확한 스테이지를 저장하고 한 번에 이어 하게 합니다 |
| "효과가 많을수록 재미있다" | 3,018명 연구에서 효과 없음과 극단적 효과 모두 중간·높음보다 나빴습니다 | 행동의 질에 맞춰 피드백을 키우고 상한을 둡니다 |
| "잘하고 있으면 몰입 중이다" | Chen은 수행 성과가 몰입을 그대로 비추지 않는다고 씁니다 | 텔레메트리에 관찰과 질문을 더합니다 |
| "Lazzaro의 네 열쇠에는 Serious Fun과 People Fun이 있다" | 2004년 논문의 이름은 Hard Fun, Easy Fun, Altered States, The People Factor입니다 | 원문에 나온 이름을 씁니다 |

---

## 2. 핵심 이론

### 2.1 MDA (Hunicke, LeBlanc, Zubek, 2004) [Opened]

[논문](https://users.cs.northwestern.edu/~hunicke/MDA.pdf). 디자이너가 만든 **메커닉(규칙)**이 플레이 중 **다이내믹(움직임)**을 낳고, 이것이 **에스테틱(감정)**을 일으킵니다. 논문은 여덟 가지를 듭니다. 감각, 판타지, 서사, 도전, 동료애, 발견, 표현, 몰두(Submission)입니다. 시간 압박과 상대 플레이는 도전을 만들 수 있습니다.

- **적용:** 목표 감정을 1~3개 고릅니다. 각각을 다이내믹 하나, 코어 상수 하나, 측정값 하나와 연결합니다.
- **피할 것:** 규칙과 연결되지 않은 "더 재미있게", 그리고 논문의 *모노폴리* 예시처럼 선두가 계속 유리해지는 피드백입니다.

| 감정 | 다이내믹 | 상수 | 측정 |
|---|---|---|---|
| 도전 | 위협이 편안한 속도보다 빨리 온다 | `telegraphSec` | 첫 시도 클리어율 |
| 감각 | 깔끔한 회피가 날카롭게 느껴진다 | `hitstopMs`, `soundGain` | 피드백 유무별 선호 |
| 동료애 | 친구와 같은 판을 비교한다 | `seed`, `stage` | 도전 링크 열람 수 |

### 2.2 자기결정성 이론 (Ryan, Rigby, Przybylski, 2006) [Opened]

[논문](https://selfdeterminationtheory.org/SDT/documents/2006_RyanRigbyPrzybylski_MandE.pdf). 네 개의 연구를 담고 있으며, 가장 쓸모 있는 결과는 아래 두 가지입니다.

| 연구 | 자율성 | 유능감 | 관계성 |
|---|---|---|---|
| 연구 3, 닌텐도 64 게임 4종, 즐거움에 대한 개인 내 효과 | β = .76 | β = .76 | 측정 안 함 |
| 연구 3, 앞으로도 하고 싶은 정도 | β = .96 | β = .65 | 측정 안 함 |
| 온라인 게임 설문, N = 730, 즐거움 | β = .49 | β = .24 | β = .12 |

- **자율성 적용:** 스테이지마다 쓸 만한 경로, 위험, 목표를 둘 이상 둡니다.
- **유능감 적용:** 조작을 쉽게 발견하게 하고, 실패 원인을 보여 주고, 실력이 결과를 바꾸게 합니다.
- **관계성은 조심해서:** 온라인 게임 설문에서만 측정했습니다. 솔로 게임에서도 입증됐다고 쓰지 않습니다.
- **한계:** 자기보고 자료이며 730명 표본에서 여성은 51명이었습니다.

### 2.3 플로우 (Chen, 2006·2007) [Opened]

[석사 논문](https://www.jenovachen.com/flowingames/Flow_in_games_final.pdf)과 [CACM 글](https://www.jenovachen.com/flowingames/p31-chen.pdf). 실력보다 어려우면 불안하고, 쉬우면 지루합니다. 사람마다 다르므로 Chen은 **핵심 활동 안에 녹아 있는** 선택을 권합니다.

그의 타이밍 게임 시제품은 플레이어가 난이도를 조절할 수 있게 되자 플레이 시간이 1~2분에서 약 5~12분으로 늘었습니다. 그러나 노골적인 선택을 자주 묻자 몰입이 깨졌습니다.

- **적용:** 같은 웨이브에 안전한 길과 위험한 길을 함께 둡니다. 움직임 자체가 선택이 되게 합니다.
- **피할 것:** 판 중간이나 사이의 난이도 팝업, 그리고 사망 횟수나 정확도만 보고 하는 자동 조절입니다. 논문은 **"performance does not mirror Flow"**(성과는 몰입을 비추지 않는다)라고 씁니다.

### 2.4 패턴 학습 (Koster) [Opened, 슬라이드]

[원래 강연 슬라이드](https://www.theoryoffun.com/theoryoffun.pdf)와 [10년 후 슬라이드](https://www.raphkoster.com/gaming/gdco12/Koster_Raph_Theory_Fun_10.pdf). 사람은 패턴을 찾을 때 즐거워합니다. 파악하고 나면 대개 지루해하며 아이콘처럼 단순하게 처리합니다. 잡음 속에서 패턴을 찾지 못하면 답답해하다 그만둡니다.

- **적용:** 규칙 하나를 가르치고, 변주하고, 아는 규칙과 섞고, 마지막에 뒤집습니다.
- **피할 것:** 속도나 체력만 올리기, 모르는 규칙 여러 개를 한꺼번에 넣기입니다.
- **한계:** 책 자체는 이번 검토에서 열어 보지 않았습니다.

### 2.5 네 가지 열쇠 (Lazzaro, 2004) [Opened]

[논문](http://www.xeodesign.com/xeodesign_whyweplaygames.pdf)

| 논문 속 이름 | 다루는 것 | 예시 장면 |
|---|---|---|
| **Hard Fun** | 도전, 전략, 역경을 이겨낸 승리감 | 마지막 웨이브에서 살아남기 |
| **Easy Fun** | 호기심, 몰입, 탐험 | 물건이 무슨 일을 하는지 발견하기 |
| **Altered States** | 플레이어 내면 상태의 변화 | 긴장 풀기, 집중하기, 벗어나기 |
| **The People Factor** | 사회적 경험 | 친구와 실패를 보고 웃기 |

논문은 베스트셀러 게임이 네 열쇠 중 적어도 셋에서 감정을 일으켰다고 말합니다. 현장 연구 대상은 **성인 플레이어 30명과 비플레이어 15명**이었습니다. 정성 연구이며 통계적으로 유의한 결과를 내지 않는다고 스스로 밝힙니다.

- **적용:** 주요 장면마다 열쇠를 표시합니다. 가장 큰 축하는 어려운 성공을 위해 아껴 둡니다.

---

## 3. 대규모 실험으로 본 난이도와 새로움

| 연구 | 결과 | 적용 |
|---|---|---|
| [Lomas 외, CHI 2013](https://doi.org/10.1145/2470654.2470668) [Abstract] | 1만 명과 7만 명 규모의 온라인 수학 게임 실험 두 건. 거의 모든 경우 쉬울수록 오래 플레이했습니다. 가장 몰입시킨 조건은 학습 속도가 가장 느렸습니다 | 1스테이지는 개발자가 느끼기에 너무 쉬울 정도로 만듭니다 |
| [Lomas 외, CHI 2017](https://doi.org/10.1145/3025453.3025638) [Abstract] | 난이도를 **임의로 배정하면 가장 쉬운 게임이 가장 동기를 높였습니다.** **직접 고르면** 중간 난이도가 가장 좋았습니다. 새로움은 중간 정도가 최적이었고 접전도 도움이 됐습니다 | 스테이지 선택, 꾸준한 새 요소, 접전 마무리를 제공합니다 |

두 연구 모두 교육용 게임이 대상입니다. 아케이드 게임에 적용하는 것은 추론입니다.

### 스테이지 목표치 [Default]

| 스테이지 | 목적 | 첫 시도 클리어율 |
|---|---|---|
| 1 | 규칙 하나, 넉넉한 판정, 빠른 성공 | 80~90% |
| 2 | 새 규칙 하나 추가 | 60~70% |
| 3 | 두 규칙 결합, 선택형 위험 경로 | 45~55% |
| 4 | 습관을 깨는 반전 | 30~40% |
| 5 | 플레이어가 스스로 고르는 숙련 단계 | 10~25% |

범위를 벗어나면 값을 바꾸기 전에 여러 사람의 플레이를 먼저 관찰합니다. 이 범위는 논의의 출발점이며 좋은 스테이지의 정의가 아닙니다.

### 실패 후 살짝 낮추기

Chen의 *flOw*는 실패하면 플레이어를 조금 뒤로 보냅니다. 아래 함수는 다음 시도의 초반 압박을 낮춘 뒤 원래 곡선으로 돌아갑니다.

```ts
export interface RampInput {
  elapsedSec: number;            // time in this attempt
  consecutiveFailures: number;   // failures on this stage since the last clear
  assist: boolean;               // visible setting, off for daily and shared challenges
}

// Returns 0..1. Map it to telegraph length, gap width or spawn interval in the core.
export function pressure({ elapsedSec, consecutiveFailures, assist }: RampInput): number {
  const base = Math.min(1, 0.2 + elapsedSec / 40);
  if (!assist) return base;
  const relief = Math.min(3, consecutiveFailures) * 0.08;
  const fade = Math.max(0, 1 - elapsedSec / 15);   // relief ends after 15 s
  return Math.max(0.1, base - relief * fade);
}
```

보조 기능이 있다는 사실을 플레이어에게 알립니다. 점수, 시드, 고스트를 비교해야 할 때는 끕니다.

---

## 4. 니어미스는 논쟁 중입니다

| 출처 | 결과 |
|---|---|
| [Clark 외, *Neuron* 2009](https://pmc.ncbi.nlm.nih.gov/articles/PMC2658737/) [Opened] | 슬롯 과제에서 니어미스는 완전 실패보다 불쾌했지만 **플레이어가 직접 선택했을 때만 계속하려는 욕구를 높였습니다.** 목표를 막 **지나쳐** 멈추면 평점이 올랐고(평균 z = +0.18), 바로 **앞에서** 멈추면 내려갔습니다(z = −0.19) |
| [Reid, 1986](https://www.stat.berkeley.edu/~aldous/157/Papers/near_miss.pdf) [Opened] | 실력 게임에서 니어미스는 유용한 피드백입니다. 본인의 실험에서는 믿을 만한 효과를 찾지 못했고, 너무 잦으면 스스로 효과를 잃을 것으로 봤습니다 |
| [Larche 외, 2017](https://doi.org/10.1007/s10899-016-9633-7) [Abstract] | *캔디 크러쉬* 플레이어 60명에게 니어미스는 가장 답답한 결과이면서 계속하고 싶은 충동도 가장 크게 일으켰습니다 |
| [Pisklak 외, 2020](https://doi.org/10.1007/s10899-019-09891-8) [Abstract] | 비둘기와 사람을 대상으로 한 지속성 실험은 이 효과를 **지지하지 못했습니다** |
| [Palmer, Ferrari, Clark, 2024](https://doi.org/10.1037/adb0000999) [Abstract] | 사전 등록한 온라인 슬롯 연구에서 니어미스 뒤에 동기, 속도, 베팅액이 늘었습니다. 다만 참가자는 니어미스를 완전 실패보다 **더 긍정적으로** 평가했습니다. 2009년 결과와 저자들의 예측과는 반대입니다 |

대부분 도박 과제입니다. 실력 게임에도 똑같이 적용되는지는 불확실합니다.

### 윤리 규칙

**니어미스를 만들려고 결과를 지어내거나, 옮기거나, 조작하지 않습니다.** 화면에 표시한 거리는 시뮬레이션 거리와 같아야 합니다. 몰래 니어미스 빈도를 높이지 않으며 결제 유도와 절대 연결하지 않습니다. 2017년 연구는 상업 게임에서 니어미스를 지속 플레이와 연결했고, 2024년 저자들은 니어미스를 설계로 만들어 낼 수 있는 요소라고 설명합니다. 그래서 더 절제해야 합니다.

### 부호가 있는 실제 오차를 보여 주기

```ts
export type Miss =
  | { kind: 'hit' }
  | { kind: 'near' | 'far'; side: 'over' | 'under'; missBy: number };

// signedError comes from the simulation. Positive means past the target.
export function classifyMiss(signedError: number, tolerance: number, range: number): Miss {
  const missBy = Math.abs(signedError) - tolerance;
  if (missBy <= 0) return { kind: 'hit' };
  return {
    kind: missBy / range <= 0.08 ? 'near' : 'far',   // 8% is a MAGA default
    side: signedError > 0 ? 'over' : 'under',
    missBy,
  };
}

export function missLine(m: Miss, unit: string): string {
  if (m.kind === 'hit') return 'Clear';
  const value = m.missBy.toFixed(1);
  return m.side === 'over' ? `${value}${unit} too far` : `${value}${unit} short`;
}
```

"1.2° too far"(1.2° 지나침)는 어떻게 고칠지도 알려 줍니다. 니어미스 효과가 있든 없든 유능감에 도움이 됩니다.

---

## 5. 위험, 진행감, 미완의 목표

| 출처 | 결과 | 적용 |
|---|---|---|
| [Brown 외, 2022 원고](https://biblio.ugent.be/publication/8756103/file/8756105.pdf) [Opened] | **논문 150편의 추정치 607개**를 모은 메타분석에서 평균 손실회피 계수는 **1.955**였습니다 | 위험한 보상은 거는 양의 약 2배에서 시작해 조정합니다 [Default] |
| [Kivetz, Urminsky, Zheng, 2006](https://s3.amazonaws.com/fieldexperiments-papers2/papers/00658.pdf) [Opened] | 도장 2개가 미리 찍힌 12칸 카드는 12.7일, 일반 10칸 카드는 15.6일 만에 완성됐습니다. 보상 뒤에는 노력이 줄었다가 다음 보상으로 갈수록 다시 늘었습니다 | 클리어 직후 다음 목표를 보여 줍니다 |
| [Nunes, Drèze, 2006](https://doi.org/10.1086/500480) [Abstract] | 8단계 과제를 2단계가 끝난 10단계로 보여 주자 완료율이 오르고 시간이 줄었습니다 | 튜토리얼 클리어를 진짜 스테이지 진행으로 인정합니다 |
| [Ghibellini, Meier, 2025](https://doi.org/10.1057/s41599-025-05000-w) [Abstract] | 메타분석에서 미완 과제의 **기억 우위는 없었고**, **이어서 하려는 일반적 경향은 있었습니다** | 정확한 스테이지를 복원하고 한 번에 이어 하게 합니다 |

- 손실회피 추정치는 다양한 의사결정 연구에서 나왔습니다. 게임 보상 2배를 직접 검증한 출처는 여기 없습니다.
- 적립 카드는 구매를 측정한 연구입니다. 실제 진행을 정직하게 보여 주는 데만 쓰고 진행 막대를 부풀리지 않습니다.
- 푸시 유어 럭(욕심과 위험의 줄다리기) 게임을 전문으로 다룬 연구는 찾지 못했습니다.

---

## 6. 피드백 세기에는 상한이 있습니다

| 출처 | 결과 |
|---|---|
| [Kao, 2020](https://www.sciencedirect.com/science/article/pii/S1875952118300879) [Abstract] | 액션 RPG, N = 3,018. **없음과 극단** 모두 **중간과 높음**에 비해 플레이 시간, 경험, 내재 동기, 성과를 떨어뜨렸습니다 |
| [Kao 외, CHI 2024](https://people.csail.mit.edu/dkao/pdf/3613904.3642656.pdf) [Opened] | 사전 등록, N = 1,699. **성공 정도에 따른 피드백은 측정한 모든 동기를 높였습니다. 단순 증폭은 뜻밖에 동기를 낮췄으며**, 주도감을 해쳤을 가능성이 있습니다. 자발적 플레이 시간을 예측한 것은 호기심뿐이었습니다 |

- 소리, 흔들림, 파티클을 **행동의 질**에 맞춰 키웁니다.
- 가장 강한 효과는 드문 성공에만 씁니다.
- 어떤 효과 중에도 플레이어와 다음 위협이 보여야 합니다.
- 즐거움 평가와 플레이 시간은 다를 수 있습니다. 2024년 연구에서는 둘 사이에 유의한 관계가 없었으므로 둘 다 측정합니다.

제작 수치와 코드는 [Reference 17](./17-prototype-to-studio-quality-up-playbook.ko.md)에 있습니다.

---

## 7. 개발자들의 교훈

직접 말한 경험담입니다. 결정의 이유를 설명할 뿐 흥행 원인을 증명하지 않습니다.

| 출처 | 확인한 내용 | 활용 |
|---|---|---|
| [Zach Gage, *Controls You Can Feel*, GDC 2012](https://media.gdcvault.com/gdc2012/slides/Summit_Smartphone%20%26%20Tablet/Gage_Zach_ControlsYouCanFeel.pdf) [Opened] | 터치 게임은 조작까지 함께 설계해야 하며, 가능한 상호작용이 가능한 게임을 결정합니다. 촉각은 손끝을 넘어 물리적 상호작용 경험 전체를 뜻합니다 | 일찍 휴대폰에서 시험합니다. 누르기, 떼기, 취소를 각각 확인합니다 |
| [Anthony Giovannetti, *Slay the Spire*, GDC 2019](https://media.gdcvault.com/gdc2019/presentations/Giovannetti_Anthony_SlayTheSpire.pdf) [Opened] | 지표 서버, 테스터 채팅, 잦은 빌드를 함께 썼습니다. 슬라이드는 "데이터는 증거이지만 결론은 아니다"라고 경고합니다 | 숫자와 관찰을 함께 보고 한 번에 변수 하나만 바꿉니다 |
| [Josh Wardle, *Wordle* 인터뷰 대본](https://syntax.fm/show/430/creator-of-wordle-josh-wardle/transcript) [Opened] | 하루 한 문제를 모두가 함께 풉니다. 뉴질랜드의 한 플레이어가 결과를 이모지로 적기 시작했고 Wardle이 이를 게임에 넣었습니다. 정답을 밝히지 않고 내 이야기를 전할 수 있습니다 | 일일 시드와 정답 없는 결과 문구 |
| [Gabriele Cirulli, *2048* 회고, 2014](https://medium.com/@gabrielecirulli/2048-success-and-me-7dc664f7a9bd) [Opened] | 빠른 애니메이션을 갖춘 주말 시제품을 오픈소스로 공개했고 커뮤니티를 통해 퍼졌습니다 | 작은 버전을 일찍 공개합니다. 성공을 기능 하나의 공으로 돌리지 않습니다 |

---

## 8. 체크리스트

### 온보딩
- [ ] 첫 화면에 플레이어, 목표, 위험이 보인다.
- [ ] 첫 입력이 3초 안에 작동하고 눈에 보이는 변화를 만든다. [Default]
- [ ] 첫 성공이 15초 안에 온다. [Default]
- [ ] 플레이 전에 텍스트 창이 필요 없다.
- [ ] 처음 하는 사람이 실패 이유를 자기 말로 설명할 수 있다.

### 플로우와 자율성
- [ ] 스테이지마다 쓸 만한 경로, 위험, 목표가 둘 이상 있다.
- [ ] 난이도 선택은 플레이나 스테이지 선택으로 이루어진다.
- [ ] 판을 끊는 안내창이 없다.
- [ ] 모든 실패가 원인을 보여 준다.
- [ ] 실패 연출 중에도 재도전할 수 있다.

### 난이도 상승
- [ ] 스테이지마다 새 규칙은 하나 이하다.
- [ ] 1스테이지는 서툰 입력으로도 통과되고, 무입력이나 버튼 하나 누르고 있기로는 실패한다.
- [ ] 모든 웨이브에 도달 가능한 안전 경로가 있으며 봇으로 확인했다.
- [ ] 관용 구간 바로 안쪽 입력은 성공하고 바로 바깥은 실패한다.
- [ ] 보조 기능은 눈에 보이며, 비교용 도전에서는 꺼진다.

### 정직한 피드백
- [ ] 표시된 오차가 시뮬레이션 거리와 같다.
- [ ] 효과를 켜든 끄든 결과가 같다.
- [ ] 피드백이 행동의 질에 따라 커지고 상한에서 멈춘다.
- [ ] 흔들림 줄이기를 켜도 모든 위협이 읽힌다.

### 텔레메트리
- [ ] `run_start`에 스테이지, 시도 횟수, 시드 종류, 보조 여부
- [ ] `run_end`에 결과, 시간, 원인, 실패 종류, `missBy`
- [ ] `retry`에 실패 후 지연 시간
- [ ] `route`에 안전 또는 위험 선택
- [ ] `quit`에 연속 실패 횟수
- [ ] 기능에 필요한 것 외의 개인정보는 없고, 법이나 플랫폼이 요구하면 동의를 받는다

---

## 9. 아이디어 검증하기

실제 판에서 가까운 실패와 먼 실패를 비교합니다. 재도전율이 높다는 사실만으로 인과를 증명할 수 없습니다. 실력이 좋은 사람에게 니어미스가 더 자주 생기기 때문입니다. 인과를 알려면 같은 실제 실패의 **표현 방식**을 무작위로 나눕니다. 예를 들어 플레이어 절반에게만 거리를 보여 줍니다.

```ts
export interface RunEnd { miss: 'near' | 'far'; showedDistance: boolean; retried: boolean }

export interface Cell { runs: number; retryRate: number }

export function retryByTreatment(runs: readonly RunEnd[]): Record<string, Cell> {
  const out: Record<string, Cell> = {};
  for (const miss of ['near', 'far'] as const) {
    for (const showedDistance of [true, false]) {
      const group = runs.filter((r) => r.miss === miss && r.showedDistance === showedDistance);
      const retried = group.filter((r) => r.retried).length;
      out[`${miss}:${showedDistance ? 'shown' : 'hidden'}`] = {
        runs: group.length,
        retryRate: group.length === 0 ? NaN : retried / group.length,
      };
    }
  }
  return out;
}
```

1. 시험 전에 질문, 지표, 종료 시점을 적습니다.
2. 플레이어마다 버전 하나를 배정하고 판 수와 함께 사람 수도 셉니다.
3. 처음 하는 사람 다섯 명 이상을 도와주지 않고 관찰합니다. [Default]
4. 자발적 재도전에 도움이 되지 않거나 조종당하는 느낌이라는 의견이 나오면 특별 연출을 뺍니다.

---

## 10. 이 문서가 입증하지 않는 것

- 수학 게임, 슬롯머신, 적립 카드, 액션 RPG 하나의 결과가 여러분의 장르에 그대로 통하지 않을 수 있습니다.
- 여기 있는 어떤 수치도 리텐션, 매출, 바이럴을 예측하지 않습니다.
- Nijman, Jonasson·Purho, Sakurai 강연은 이번에 확인하지 못했으므로 어떤 수치도 이들의 것으로 적지 않았습니다.
- 자동 검사 통과는 구조를 확인합니다. 재미는 사람이 판단합니다.
