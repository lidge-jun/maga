# Game Bible — 도마 탈출 치즈 (Cheese Dash)

> **Target Profile:** `threejs-webgl`  
> **Genre:** `viral-toy` | **Dimension:** `3d` | **Distribution:** `web-browser`  
> **Fun Mode:** `viral-mechanic` (`design/fun-spec.json`, `design/visual-spec.json`, `design/design-direction.md`)

## 1. 핵심 동사 & 10초 무음 훅
- **동사 공식:** 당신은 어두운 호두나무 도마 위 통치즈이며, 좌우 이동과 짧은 대시만으로 5단계 셰프의 식칼을 피해 도자기 접시까지 탈출한다. 칼에 스치면 체력 바 대신 **치즈 본체가 칼날 각도 그대로 실제로 썰려 날아가고**, 생존 하한(15~20%) 미만이면 퐁듀가 된다.
- **즉시 재도전 & 공유:** 사망/클리어 여운(350ms) 중에도 `R` 키로 0.2초 내 즉시 재시작 가능. 남은 치즈 실루엣이 찍힌 PNG 결과 카드와 일일 시드·대시 포함 고스트 도전 링크(`#ghost=`)를 생성한다.

## 2. 5단계 난이도 사다리
1. **STAGE 01 조식 도마 (`Lv.1` · 3.0m · 하한 15%):** 수직 찹 + 가벼운 사선 칼질
2. **STAGE 02 런치 러시 (`Lv.2` · 4.0m · 하한 15%):** 선행 예측 조준 + 양쪽 협공 더블 핀셋
3. **STAGE 03 다이닝 크로스 (`Lv.3` · 5.0m · 하한 15%):** X자 교차 사선 칼질 + 3연타 스태거드 리듬 콤보
4. **STAGE 04 미슐랭 오마카세 (`Lv.4` · 6.0m · 하한 18%):** 횡이동 슬라이드 베기 + 1.06m 좁은 안전폭
5. **STAGE 05 지옥도마 (`Lv.5` · 7.5m · 하한 20%):** 미끼 페인트 교차타 + 4연타 블리츠 + 최단 예고 타이밍

## 3. 완료 및 검증 기준
- `opengame lint --project examples/cheese-dash` 0 findings (`PASS`, Gates A–G + Gate 5)
- `cd examples/cheese-dash/starter && npm run build` (`tsc --noEmit && vite build`) 0 errors
- 1440px & 390px 실렌더 확인: 3계층 명도 분리, PMREM 금속 반사, 390px 무잘림·무가림, 콘솔 에러 0건
