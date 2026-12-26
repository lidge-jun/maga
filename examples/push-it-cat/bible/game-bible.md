# Game Bible — 집사 몰래 밀어 (Push It, Cat!)

> **Target Profile:** `threejs-webgl`  
> **Genre:** `viral-toy` | **Dimension:** `3d` | **Distribution:** `web-browser`  
> **Fun Mode:** `viral-mechanic` (`design/fun-spec.json`, `design/visual-spec.json`, `design/design-direction.md`)

## 1. 한 줄 콘셉트 & 3초 훅
- 당신은 테이블 가장자리에 앉은 뻔뻔한 고양이입니다. 집사가 등 돌린 사이 앞발로 머그컵·와인잔·선인장·꽃병·어항·한정판 피규어를 끝까지 밀어 깨뜨리되, 집사가 고개를 돌리는 순간 앞발을 숨기고 천진난만한 표정으로 시치미를 떼야 합니다.
- 무거운 물건은 `Shift`(또는 더블탭) **강타 냥펀치**로 한 번에 멀리 칠 수 있지만, 대리석·유리 선반에서는 관성 때문에 계속 미끄러져 집사 시선에 걸리기 쉽습니다.

## 2. 5단계 난이도 사다리
1. **STAGE 01 · 아침 식탁 (`Lv.1` · 3개 · 36초 · 기회 3회 · 합계 ₩89,000):** 머그컵·와인잔·선인장, 정직한 0.66s 경고
2. **STAGE 02 · 재택 책상 (`Lv.2` · 4개 · 42초 · 기회 3회 · 합계 ₩209,000):** 머그컵·선인장·와인잔·꽃병 + 빠른 0.52s 곁눈질, 가끔 가짜 턴
3. **STAGE 03 · 거실 진열장 (`Lv.3` · 5개 · 48초 · 기회 3회 · 합계 ₩353,000):** 와인잔 2·꽃병 2·선인장 + 잦은 **가짜 턴(페인트) 더블체크**
4. **STAGE 04 · 대리석 와인바 (`Lv.4` · 5개 · 50초 · 기회 3회 · 합계 ₩509,000):** **미끄러운 대리석 관성** + 와인잔 2·꽃병 2·어항
5. **STAGE 05 · 한정판 선반 (`Lv.5` · 6개 · 55초 · 기회 2회 · 합계 ₩1,212,000):** 와인잔·꽃병·어항 2·피규어 2 + **유리 선반 초저마찰** + 초단기 0.34s 경고 + 페인트 러시

## 3. 완료 및 검증 기준
- `opengame lint --project examples/push-it-cat` 0 findings (`PASS`, Gates A–G + Gate 5)
- `cd examples/push-it-cat/starter && npm run build` 0 errors
- 1440px & 390px 브라우저 실측: 0 잘림, 0 콘솔 에러, 350ms 여운 후 파손 영수증 PNG 카드 렌더링 확인
