# Reference 09 — Multi-View Reference & Transparent 4-View i2i Turnaround Pipeline

> **목적:** 단일 텍스트 프롬프트나 정면 1장 이미지로 3D AI 모델을 생성할 때 반복되는 **뒷면/측면 환각(Janus head), 비대칭 비율 붕괴, 의상·장식 누락, 배경 잔재(floating artifacts)**를 차단하기 위해, **레퍼런스 사진 수집(Step 2A) → 투명 배경 90도 4면 i2i 턴어라운드 생성(Step 2B) → 멀티뷰 3D 백엔드 라우팅 & 자동 후처리(Step 2C)**를 OpenGame 공식 에셋 제작 단계로 표준화합니다.

---

## 1. 왜 맨땅 t2i가 아니라 "실물 사진 기반 i2i + 4면 투명 턴어라운드"인가? (GIGO 슬롭 차단)

**GIGO (Garbage-In, Garbage-Out) 법칙:** 3D 생성 모델(오픈소스 로컬 3D / Tripo / Meshy 등 최신 모델)은 입력 이미지의 결함을 그대로 기하·텍스처로 굳혀 버립니다.  
실물 사진 없이 **맨땅 텍스트-투-이미지(`t2i`)**로 생성하면 아래 **4대 AI 슬롭 패턴**이 그대로 3D 모델링까지 오염시킵니다:

| AI 슬롭 입력 패턴 (맨땅 `t2i` 실패 사례) | 3D 모델링 GIGO 결과 | 실물 기반 `i2i` + 4면 투명 턴어라운드 해결 |
|---|---|---|
| **실물 근거 없는 가짜 목업 외형** (가짜 물방울·획일적 플라스틱 질감) | 게임 속 실존 장소/세계관과 겉도는 저품질 슬롭 프롭 | **`source_photos/` 실물 사진(현장·로드뷰·제품 실사)을 `referenceImages`로 넣는 `i2i` 필수 (`referenceGrounded: true`)** |
| **3/4 사선 원근 앵글** (비스듬히 틀어진 각도) | 앞면·옆면 비율 붕괴, 깊이 왜곡, 뒷면 환각(Janus Effect) | **정확한 90° 정투영(`orthographic: true`, `front/left/right/back`)** 강제 |
| **뭉개진 소형 한글/영문 AI 글씨** (키오스크 버튼·안내판 깨짐) | 3D UV 텍스처에 읽을 수 없는 외계어 고정 | i2i 단계에서 소형 텍스트 영역은 **단색/무지 패널**로 깔끔히 생성 후, 선명한 **벡터/캔버스 데칼(`decals`)로 후합성** |
| **불투명 스튜디오 배경 + 바닥 구운 그림자** | 바닥 판때기 붙음, 어두운 그림자가 알베도에 박힘 | **`transparentBackground: true` RGBA PNG + `evenLighting: true`**로 실루엣 외부 노이즈 0건 |

---

## 1-B. 다중 이미지 모델 선택지 (실물 기반 `i2i` 우선 · 버전/실행 경로 고정 금지 · 최신 모델 사용)

> **원칙:** 맨땅 텍스트 생성(`t2i`)보다 **실물 사진·기존 컨셉 이미지를 바탕으로 `i2i` 편집/변환**하는 것이 GIGO 슬롭을 줄이고 품질이 훨씬 안정적입니다. 특정 버전명이나 실행 경로(웹/API/로컬/CLI)를 고정하지 않고 **항상 각 계열의 가장 최신 모델**을 사용하며, 실행 시점 더 나은 상용·오픈소스 i2i 모델이 있으면 **웹/GitHub/HuggingFace에서 최신 모델을 먼저 검색해 자유롭게 채택**합니다(`imageModel: "open-discovery"`).

| 이미지 모델 계열 (`imageModel`) | 분류 | 강점 (어디에 쓰면 좋은가) | 주의점 |
|---|---|---|---|
| **ChatGPT 이미지 (`chatgpt-image`)** | OpenAI 최신 이미지 모델 | **네이티브 투명 배경 RGBA PNG** + 다중 레퍼런스 `i2i` + 구조/비율 정확도 우수 | 과도한 스튜디오 광택이 생기면 `flat unlit matte` 명시 필요 |
| **Google Flow / Nano Banana (`google-flow`)** | Google 최신 Gemini Image / Imagen / Flow | **실물 사진 질감·한국어 간판/로컬 디테일 보존** + 이미지→영상(`i2v`) 연계 | 투명 배경이 아닌 출력인 경우 `rembg` / 알파 분리 후처리 병행 |
| **Grok ImageGen (`grok-imagegen`)** | xAI 최신 이미지 모델 | 빠른 실사/스타일 `i2i` 변형 및 대안 시안 교차 비교 | 90° 정투영·알파 배경 여부 반드시 검수 |
| **Higgsfield (`higgsfield`)** | Higgsfield 최신 이미지·영상 모델 | 기존 실물/컨셉 이미지 기반 스타일 일관성 `i2i` + 시네마틱 카메라 워크 `i2v` 연계 | 3D 턴어라운드용은 카메라 원근 왜곡을 끄고 정투영으로 검수 |
| **중국 이미지 모델들 (`china-image-models`)** | ByteDance **Seedream**, Kuaishou **Kling**, Alibaba **Qwen-Image** 등 최신 모델 | **한·중·영 동아시아 상권/간판·스타일라이즈드 캐릭터·제품 실사 `i2i`** 품질과 가성비 우수 | 서비스별 상업 플랜/약관 확인(무료 티어 회피); 오픈소스 가중치는 로컬 구동 가능 |
| **오픈소스 모델들 (`open-discovery`)** | **FLUX**, **Qwen-Image**, 멀티뷰 오픈소스 계열 + **실행 시점 최신 오픈소스 검색 후 사용** | 실물 정체성(identity) 고정 + 90° 카메라 회전 정밀 제어, 로컬 GPU 비용 0원 | 가중치별 상업 라이선스 확인 및 알파 배경 분리 후처리 병행 |

> **교차 검증 워크플로우:** 실물 사진(`source_photos/`)을 입력으로 **최소 2개 계열의 최신 모델**(예: ChatGPT 이미지 + Google Flow/Nano Banana 또는 중국/오픈소스 i2i 모델)에서 `front.png`를 뽑아 비교한 뒤, 슬롭이 없는 최상위 앵커 1장으로 나머지 3면(`left/right/back`)을 파생하면 3D GIGO 실패율을 크게 줄일 수 있습니다.

---

## 2. Step 2A — 레퍼런스 사진 수집 · 배경 분리(매팅) · 조명 제거(Delighting)

실존 랜드마크, 건축 조형물, 소품, 또는 특정 디자인의 캐릭터를 제작할 때는 생성을 시작하기 전 **`assets/refs/<asset_id>/source_photos/`**에 레퍼런스 자료를 확보하고, 3D 복원 텍스처 오염을 막기 위해 배경 분리(매팅)와 조명 정규화(Delighting)를 선행합니다.

### 2.1 수집 체크리스트
1. **다각도 확보:** 최소 정면(0°), 좌측면(90°), 우측면(270°), 후면(180°)을 확인할 수 있는 사진 또는 디자인 시트 확보. (부득이 일부 각도가 없더라도 측면/후면 구조를 추론할 수 있는 대각선 3/4 뷰 보완.)
2. **가림 없는 구도:** 앞을 가로막는 전봇대·차량·행인·나뭇가지·심한 렌즈 왜곡(광각 28mm 이하 근접 촬영)이 없는 구도 우선.
3. **실제 치수 확인(Real-World Scale):**
   - `sheet_meta.json`에 실제 목표 높이(`targetHeightMeters`)와 폭/깊이 기준을 반드시 기록합니다.
   - 예: 성인 캐릭터 `1.70m`, 캠퍼스 동상 `5.50m`, 소형 조형물 `0.62m`, 포장마차 `2.60m`.
   - 사진 비율만으로 추정한 경우 `scaleSource: "photo-estimated"`로 표기해 추후 실측 교정 가능하게 유지합니다.
4. **지식재산권·초상권 위생:** 실존 인물 얼굴·상표권 로고·저작권 캐릭터의 무단 복제를 피하고, 게임 내 가변/변형 디자인 의도를 `sheet_meta.json`에 기록합니다.

### 2.2 고정밀 배경 분리 / 알파 매팅 & 프린지(Halo) 제거
반투명 경계 픽셀의 배경색 오염(색 번짐)은 3D 복원 시 메시 가장자리에 **얇은 지느러미(fin)·톱니 아티팩트**를 유발하므로 다음 2단계 매팅과 프린지 제거를 필수 적용합니다.
1. **2단계 전경 분리:**
   - **1차 고정밀 이분할(DIS):** `BiRefNet`(1024+ 해상도, 머리카락·안테나·얇은 구조물 보존, `TRELLIS` 표준 전처리) 또는 상업 데이터 학습 모델 `RMBG-2.0`*(비상업 무료 / 상업 이용 시 별도 라이선스 확인)*으로 기본 알파 마스크를 추출합니다.
   - **2차 복합 배경/다중 객체 정밀 분할:** 배경에 군중·차량·간판이 섞여 있거나 턴어라운드 프레임 시퀀스를 일관 마스킹해야 할 때는 `SAM 2.1` 박스/포인트 프롬프트 및 메모리 트래킹으로 타깃만 정확히 분리합니다.
2. **알파 프린지(Halo) 제거 (필수):**
   - RGB 채널에 **Alpha Color Decontamination(경계 색상 블리드/인페인팅 확장)**을 적용해 반투명 픽셀에 묻은 배경색을 제거합니다.
   - 알파 채널을 `1~2px` 미세 침식(erode)하거나 하드 컷오프(`α < 0.05 → 0`, `α > 0.95 → 1`)로 정리합니다.
   - OpenGame 표준 출력은 **RGBA PNG(`transparentBackground: true`)**이며, 특정 복원 모델이 단색 배경 입력을 요구할 때만 드롭 섀도우 `0%`의 단색 중립 배경(`#808080` 또는 `#FFFFFF`)으로 합성해 투입합니다.

### 2.3 조명 제거 / Albedo 정규화 (Delighting)
원본 사진의 방향성 하드 섀도우·림라이트·스페큘러 하이라이트가 남으면 3D 모델의 BaseColor(Albedo) 텍스처에 영구 베이킹(baked-in lighting)되어 게임 엔진 내 실시간 라이팅과 충돌합니다.
- **표준 Delighting 체인:**
  1. **`StableDelight`:** 1-step turbo 확산 분산 축소 모델로 금속·플라스틱·피부의 강한 스페큘러 하이라이트와 반사광을 먼저 제거합니다.
  2. **`RGB↔X` 또는 `IntrinsicAnything`:** 미지 조명 환경의 사진에서 Albedo(순수 표면 색)와 Shading/Normal/Roughness/Metallic 성분을 분리 추출합니다.
  3. **`Neural Gaffer` *(필요 시)*:** 극단적 역광·야간 촬영 사진의 경우 목표 중립 균일 스튜디오 HDR 환경광으로 리라이팅해 4면 간 톤을 정규화합니다.
- **정량 검증 게이트:** 전경 영역 내 휘도(Luminance) 극단 클리핑 픽셀(`Y > 0.96` 과노출 또는 `Y < 0.04` 암부 뭉개짐) 비율이 **`≤ 2%`**인지 자동 검사합니다.

---

## 3. Step 2B — i2i 투명 배경 90도 4면 턴어라운드 생성 규격

수집한 레퍼런스 사진(또는 컨셉 아트)을 이미지 생성/편집(i2i) 모델에 입력해 **3D 재구성에 최적화된 4장의 투명 배경 정면/측면/후면 PNG**를 추출합니다.

### 3.1 도구 무관 공통 출력 규격 (Tool-Agnostic Spec)

위 다중 이미지 모델 계열(`chatgpt-image`, `google-flow`, `grok-imagegen`, `higgsfield`, `china-image-models`, `open-discovery`) 중 어떤 최신 모델을 어떤 경로(웹/API/로컬)에서 쓰든 아래 7가지 규격을 동일하게 충족해야 합니다:

| 항목 | 필수 규격 | 검증 기준 |
|---|---|---|
| **생성 모드 & 실물 근거** | **`generationMode: "i2i"`**, **`referenceGrounded: true`** | 맨땅 `t2i` 금지 — 반드시 `source_photos/` 실물 사진/레퍼런스를 `referenceImages`로 투입 |
| **파일 구성 (90도 4면)** | `front.png`, `left.png`, `right.png`, `back.png` | 4개 파일 모두 존재, `angleStepDeg: 90` |
| **배경 투명화 & 프린지 0** | **`transparentBackground: true`** (RGBA PNG) | 알파 채널 존재, 배경 픽셀 `alpha == 0`, Alpha Color Decontamination 적용으로 헤일로(테두리 색 번짐) 없음 |
| **동일 스케일 & 지면 정렬** | 정사각형 `1024×1024` 이상(권장 `1024`~`2048`), 객체 최대 변이 캔버스의 **`80~85%`** 점유 | 상하좌우 안전 여백 `7.5~10%` 동일, 발바닥/바닥면 Ground Line & 최상단 y라인 편차 **`≤ ±1%`** (Reject 한계 `≤ 2%`) |
| **균일 조명 (De-lit Albedo)** | **`evenLighting: true`** (무지향성 스튜디오 확산광, 바닥 그림자·하이라이트 제거) | 전경 휘도 클리핑(`Y > 0.96` 또는 `Y < 0.04`) 비율 `≤ 2%`, 구운 그림자 0% |
| **카메라 투영 & 저-FOV** | **`orthographic: true`** 또는 **저-FOV 망원(`50~85mm` 상당, 수직 FOV `20°~35°`)**, 광각(`≤ 28mm`) 금지, 앙각 `0°` 수평 | **엔진별 분기 주의:** `Wonder3D`/`Era3D`/`CRM`은 직교 투영 전제, `TRELLIS.2`/`Tripo`/`Meshy` 등 대규모 피드포워드 모델은 약간의 원근(`35~50mm`, FOV `~30°~40°`) 학습 비중이 크므로 순수 직교 시 왜곡 여부를 샘플 검증 후 선택. 상/하단 구조 중요 시 `+15°~+20°` 보조 뷰만 선택 추가 |
| **포즈 · 텍스트 위생** | 캐릭터는 **중립 넓은 A-포즈(35~45°)** 또는 대칭 T-포즈; 간판/키오스크 소형 글씨는 **빈 패널로 생성 후 데칼 후합성** | 겨드랑이 유착 및 뭉개진 한글/영문 AI 슬롭 텍스트 차단 |

### 3.2 i2i 생성 권장 순서 (일관성 최대화)
1. **Anchor View(`front.png`) 확정:** 레퍼런스 사진을 바탕으로 투명 배경 정면 표준 뷰를 먼저 생성하고 의상·비율·색감을 확정합니다.
2. **Reference-Locked 3면 파생(`left.png`, `right.png`, `back.png`):** 확정된 `front.png` + 원본 레퍼런스 사진을 동시에 참조 입력(`referenceImages`)으로 넘겨 좌/우/후면을 생성합니다. (로컬 GPU에서는 `FLUX.1 Kontext` 또는 `MV-Adapter` + Plücker ray 어댑터로 아이덴티티를 고정할 수 있습니다.)
   - 프롬프트 핵심 지시: *"exact same character/object identity, identical proportions, identical height alignment, strict 90-degree orthographic side/back turnaround, neutral studio flat lighting without cast shadows, transparent background"*.
3. **시점 간 일관성 자동 검증 게이트 (3D 복원 투입 전 Reject 기준):**
   - [ ] **수직 실루엣 높이 일치:** 4면 간 전경 마스크의 `(y_min, y_max)` 오차 **`≤ 2%`** (어깨선·허리선·무릎선·바닥선 수평 일치).
   - [ ] **폭/깊이 대칭 일치:** `front`↔`back` 가로폭 오차 **`≤ 3%`**, `left`↔`right` 가로폭 오차 **`≤ 3%`**.
   - [ ] **색상·재질 일관성:** 전경 영역 RGB 히스토그램/Lab 평균 색차(`ΔE`) 안정성 및 4면 간 **CLIP 이미지 임베딩 코사인 유사도 `≥ 0.85`** (미달 시 해당 뷰만 `FLUX.1 Kontext` / `MV-Adapter`로 재생성).
   - [ ] **원근·각도 정합:** 측면/후면이 3/4 비스듬한 각도로 돌아가 있지 않고 정확히 90°/180°인가?
   - [ ] **배경 잔재 & 프린지 0건:** 발밑 그림자, 반투명 안개, 배경색 헤일로가 알파 채널에 남아 있지 않은가?
   - [ ] **비대칭 파츠 기하 충돌 점검:** 방패·가방·한쪽 문·로고·패치의 좌/우 위치가 `front`↔`back` 간에 거울 반전(mirror error)되지 않았는가?

---

## 4. Step 2C — 3D 백엔드 라우팅 & 실전 후처리 (`koreauni-gta` 교훈 반영)

4면 투명 PNG 세트가 검수를 통과하면 선택한 모델링 백엔드로 3D 메시를 생성하고 필수 후처리 및 린터 게이트를 통과시킵니다.

### 4.1 3D 백엔드 라우팅 명령 규격

- **`hybrid-openmodeling` (로컬 GPU, API 0원, TRELLIS.2 MIT):**
  ```bash
  openmodeling generate \
    --input assets/refs/<asset_id>/front.png \
    --views assets/refs/<asset_id>/left.png \
            assets/refs/<asset_id>/right.png \
            assets/refs/<asset_id>/back.png \
    --output assets/_raw/openmodeling/<asset_id>.glb
  ```
- **`hybrid-tripo` (클라우드 API `TRIPO_API_KEY`, Multi-View H3.5 등):**
  - Multi-View 4면(`front`, `left`, `right`, `back`) 업로드 + PBR + Remove Lighting 옵션으로 생성 후 `assets/_raw/tripo/<asset_id>.glb`에 격리.
- **`hybrid-meshy` (클라우드 API `MESHY_API_KEY`, Multi-View Image-to-3D):**
  - 4면 투명 PNG 입력 → 생성 (+ 필요 시 Auto-Rig) 후 `assets/_raw/meshy/<asset_id>.glb`에 격리.

### 4.2 실전 후처리 체크리스트 (`koreauni-gta` `tripo_heroes` 검증 패턴)
1. **실측 스케일 & 피벗 정규화:** `sheet_meta.json`의 `targetHeightMeters`에 맞춰 실제 미터 크기로 정규화하고, 바닥 `y = 0`, 원점 중심, 정면 표준 축으로 정렬합니다.
2. **UV 겹침 ≤ 0.05% 강제:** UV 아일랜드가 겹치면 텍스처 베이크 시 다른 부위 색이 묻는 오염(예: 소매에 반대편 색 번짐)이 발생합니다. UV 겹침 면적을 계측해 **0.05% 이하**가 될 때까지 재분할·리팩 후 Color/Roughness/Metallic/AO/Normal을 리베이크합니다.
3. **가려진 면(겨드랑이·가랑이) 색 보정:** 멀티뷰 4면에서 시선이 닿지 않는 겨드랑이 안쪽·팔 안쪽은 잘못된 색이 칠해질 수 있으므로(`armpits.py` 패턴), 리깅 후 팔을 들어 올린 테스트 포즈로 반드시 확인·보정합니다.
4. **소형 텍스트/엠블럼 데칼 재투영:** AI 3D 생성 시 뭉개지기 쉬운 작은 글씨·연도·소매 패치는 원본 4면 PNG에서 직접 크롭해 베이크 후 텍스처에 재투영(`decals.py` 패턴)합니다.
5. **KTX2 + Meshopt 압축 & 용량 상한:** 프로파일 `maxAssetMb`(웹 기본 ≤4MB) 초과 시 텍스처 해상도를 단계 축소하고 `postprocessed: true`로 매니페스트를 갱신합니다.
6. **결정론적 린트 게이트 통과:** `bin/opengame lint --project <dir>` 실행 시 `turnaround` 메타가 있는 모든 에셋이 `transparentBackground: true` 및 4면(`front`, `left`, `right`, `back`) 완비 여부를 `MULTIVIEW_TURNAROUND_INVALID` 규칙으로 자동 검증받습니다. *(주의: `Hunyuan3D` 계열은 KR/EU/UK 지역 제한 라이선스로 OpenGame 상업 파이프라인에서 `LICENSE_BLOCKED_GENERATOR` CRITICAL 차단 대상입니다.)*

---

## 5. 검증된 학술 논문 · 오픈소스 파이프라인 레퍼런스

> 아래 논문 메타데이터(arXiv API 교차 검증) 및 공식 저장소(HTTP 200 검증)는 OpenGame 멀티뷰·전처리 파이프라인의 학술·엔지니어링 표준 근거입니다.

### 5.1 고정밀 전경 분리 / 알파 매팅
| 프로젝트 | 논문 / 모델 | 저자 (연도 / 학회) | 검증 ID / 공식 저장소 | 핵심 기여 및 실전 주의 |
|---|---|---|---|---|
| **BiRefNet** | *Bilateral Reference for High-Resolution Dichotomous Image Segmentation* | Peng Zheng, Dehong Gao, Deng-Ping Fan et al. (2024 / CAAI AIR) | `arXiv:2401.03407` · `github.com/ZhengPeng7/BiRefNet` | 고해상도(1024+) 이분할(DIS) SOTA, 머리카락·안테나 등 얇은 구조물 보존 탁월 (`TRELLIS` 전처리 표준) |
| **RMBG-2.0** | BRIA RMBG-2.0 (BiRefNet 기반 상업 데이터 학습 모델) | BRIA AI (2024) | `huggingface.co/briaai/RMBG-2.0` | 라이선스 검증 상업 데이터 학습 정밀 누끼 *(비상업 무료 / 상업 이용 시 별도 라이선스 확인 필수)* |
| **SAM 2 / SAM 2.1** | *SAM 2: Segment Anything in Images and Videos* | Nikhila Ravi, Valentin Gabeur, Yuan-Ting Hu et al. (2024 / ICLR 2025; SAM 2.1: 2024-09-30) | `arXiv:2408.00714` · `github.com/facebookresearch/sam2` | 정지 이미지 프롬프트 분할 + 비디오 스트리밍 메모리 트래킹으로 턴어라운드 시퀀스 일관 마스킹 |

### 5.2 Intrinsic Image Decomposition / Delighting (조명·그림자·하이라이트 제거)
| 프로젝트 | 논문 제목 | 저자 (연도 / 학회) | 검증 ID / 공식 저장소 | 핵심 기여 |
|---|---|---|---|---|
| **RGB↔X** | *RGB↔X: Image decomposition and synthesis using material- and lighting-aware diffusion models* | Zheng Zeng, Valentin Deschaintre, Iliyan Georgiev et al. (2024 / SIGGRAPH 2024) | `arXiv:2405.00666` · `github.com/zheng95z/rgbx` | RGB→Albedo/Normal/Roughness/Metallic/Irradiance 분해 및 역합성 양방향 확산 모델 |
| **IntrinsicAnything** | *IntrinsicAnything: Learning Diffusion Priors for Inverse Rendering Under Unknown Illumination* | Xi Chen, Sida Peng, Dongchen Yang et al. (2024 / ECCV 2024) | `arXiv:2404.11593` · `github.com/zju3dv/IntrinsicAnything` | 미지 조명 환경에서 Diffusion Prior로 순수 Albedo와 Specular Shading 분리 |
| **Neural Gaffer** | *Neural Gaffer: Relighting Any Object via Diffusion* | Haian Jin, Yuan Li, Fujun Luan et al. (2024 / NeurIPS 2024) | `arXiv:2406.07520` · `github.com/Haian-Jin/Neural_Gaffer` | 단일 객체 이미지를 목표 HDR 환경광(중립 균일 스튜디오 조명 포함)으로 리라이팅·정규화 |
| **StableDelight** *(기반: StableNormal)* | *StableDelight* (오픈소스) / 기반 *StableNormal: Reducing Diffusion Variance for Stable and Sharp Normal* | Chongjie Ye, Lingteng Qiu, Xiaodong Gu et al. (Stable-X, SIGGRAPH Asia 2024) | StableNormal `arXiv:2406.16864` · `github.com/Stable-X/StableDelight` | 확산 분산을 줄인 1-step turbo 모델로 반사광·스페큘러 하이라이트 고속 제거 |

### 5.3 다각도 일관 이미지 생성(Multi-View i2i / NVS) 및 멀티뷰 3D 재구성
| 프로젝트 | 논문 제목 | 저자 (연도 / 학회) | 검증 ID / 공식 저장소 | 핵심 기여 |
|---|---|---|---|---|
| **Zero123++** | *Zero123++: a Single Image to Consistent Multi-view Diffusion Base Model* | Ruoxi Shi, Hansheng Chen, Zhuoyang Zhang et al. (2023) | `arXiv:2310.15110` · `github.com/SUDO-AI-3D/zero123plus` | 단일 이미지를 고정 6시점 타일(3×2)로 동시 생성, Reference Attention으로 시점 간 일관성 확보 |
| **SyncDreamer** | *SyncDreamer: Generating Multiview-consistent Images from a Single-view Image* | Yuan Liu, Cheng Lin, Zijiao Zeng et al. (2023 / ICLR 2024 Spotlight) | `arXiv:2309.03453` · `github.com/liuyuan-pal/SyncDreamer` | 3D-aware Feature Volume을 통한 16시점 동기화 디노이징 |
| **Wonder3D** | *Wonder3D: Single Image to 3D using Cross-Domain Diffusion* | Xiaoxiao Long, Yuan-Chen Guo, Cheng Lin et al. (2023 / CVPR 2024) | `arXiv:2310.15008` · `github.com/xxlong0/Wonder3D` | 직교 6시점 RGB + Normal 맵을 Cross-Domain Attention으로 동시 생성해 형상 정밀도 향상 |
| **SV3D** | *SV3D: Novel Multi-view Synthesis and 3D Generation from a Single Image using Latent Video Diffusion* | Vikram Voleti, Chun-Han Yao, Mark Boss et al. (2024 / ECCV 2024) | `arXiv:2403.12008` · `github.com/Stability-AI/generative-models` | Latent Video Diffusion 기반 연속 궤도(21프레임) 멀티뷰 합성 |
| **CRM** | *CRM: Single Image to 3D Textured Mesh with Convolutional Reconstruction Model* | Zhengyi Wang, Yikai Wang, Yifei Chen et al. (2024 / ECCV 2024) | `arXiv:2403.05034` · `github.com/thu-ml/CRM` | 6시점 직교 RGB + CCM(Canonical Coordinate Map) → Triplane U-Net으로 ~10초 내 텍스처 메시 복원 |
| **InstantMesh** | *InstantMesh: Efficient 3D Mesh Generation from a Single Image with Sparse-view Large Reconstruction Models* | Jiale Xu, Weihao Cheng, Yiming Gao et al. (2024) | `arXiv:2404.07191` · `github.com/TencentARC/InstantMesh` | Zero123++ 멀티뷰 + FlexiCubes 기반 Sparse-view LRM 결합 |
| **Era3D** | *Era3D: High-Resolution Multiview Diffusion using Efficient Row-wise Attention* | Peng Li, Yuan Liu, Xiaoxiao Long et al. (2024 / NeurIPS 2024) | `arXiv:2405.11616` · `github.com/pengHTYX/Era3D` | 512×512 고해상도 직교 RGB+Normal 생성, Epipolar Row-wise Attention으로 메모리·연산량 대폭 절감 |
| **MV-Adapter** | *MV-Adapter: Multi-view Consistent Image Generation Made Easy* | Zehuan Huang, Yuan-Chen Guo, Haoran Wang et al. (2024 / ICCV 2025) | `arXiv:2412.03632` · `github.com/huanngzh/MV-Adapter` | T2I 백본(SDXL 등)을 동결한 채 Plug-and-Play 어댑터(Plücker ray + Decoupled Attention)로 멀티뷰·UV 텍스처 일관 생성 |
| **FLUX.1 Kontext** | *FLUX.1 Kontext: Flow Matching for In-Context Image Generation and Editing in Latent Space* | Black Forest Labs, Stephen Batifol, Andreas Blattmann et al. (2025) | `arXiv:2506.15742` · `github.com/black-forest-labs/flux` | 12B Flow Matching 기반 In-Context 편집으로 캐릭터·프롭 아이덴티티를 유지한 4면 턴어라운드 시트 제작에 실전 활용 |
| **TRELLIS / TRELLIS.2** | *Structured 3D Latents...* (2024, CVPR Spotlight) / *Native and Compact Structured Latents for 3D Generation* (2025) | Jianfeng Xiang, Xiaoxue Chen, Sicheng Xu et al. (Microsoft Research) | `arXiv:2412.01506` (`microsoft/TRELLIS`) / `arXiv:2512.14692` (`github.com/microsoft/TRELLIS.2`) | O-Voxel 기반 비다양체(non-manifold) 형상 + PBR 재질(BaseColor/Roughness/Metallic/Opacity) 네이티브 3D 생성 (MIT) |

---

## 관련 문서
- 어댑터 규약 및 폴더 구조: [`adapters/multiview-i2i.md`](../adapters/multiview-i2i.md)
- 하이브리드 모델링 총론: [`references/03-modeling-hybrid-pipeline.md`](./03-modeling-hybrid-pipeline.md)
- Tripo/Meshy 후처리 어댑터: [`adapters/tripo-meshy.md`](../adapters/tripo-meshy.md)
- OpenModeling 어댑터: [`adapters/openmodeling.md`](../adapters/openmodeling.md)
