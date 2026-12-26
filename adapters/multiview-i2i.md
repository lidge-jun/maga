# Adapter: Multi-View Reference & 4-View Transparent i2i Turnaround

> 목적: 레퍼런스 사진 수집 → 투명 배경 90도 4면(`front`/`left`/`right`/`back`) i2i 턴어라운드 생성 → `openmodeling` / `tripo` / `meshy` 3D 백엔드 입력까지의 **디렉터리 규약·메타 스키마·검증·CLI 연동**을 표준화합니다.

---

## 1. 표준 레퍼런스 폴더 규약

모든 멀티뷰 3D 에셋은 프로젝트 내부 `assets/refs/<asset_id>/` 경로에 아래 구조로 보관합니다:

```text
assets/
├── asset-manifest.json
├── refs/
│   └── <asset_id>/                    # 예: hero_player_01, landmark_tiger_statue
│       ├── source_photos/             # Step 2A: 원본 참고 사진 / 실측 메모
│       │   ├── ref_front_01.jpg
│       │   ├── ref_side_01.jpg
│       │   └── ref_back_01.jpg
│       ├── front.png                  # Step 2B: 0° 투명 배경 PNG (RGBA, 정사각형)
│       ├── left.png                   # Step 2B: 90° 투명 배경 PNG (RGBA, 동일 스케일)
│       ├── right.png                  # Step 2B: 270° 투명 배경 PNG (RGBA, 동일 스케일)
│       ├── back.png                   # Step 2B: 180° 투명 배경 PNG (RGBA, 동일 스케일)
│       └── sheet_meta.json            # 치수·조명·알파·정규화 검증 메타데이터
├── _raw/                              # 3D 백엔드 원본 GLB 격리 (커밋/배포 제외)
└── characters/ | props/ | landmarks/  # 후처리 + KTX2 + Meshopt 최종 런타임 GLB
```

### `sheet_meta.json` 표준 스키마

```json
{
  "schemaVersion": "1.0.0",
  "assetId": "hero_player_01",
  "category": "character",
  "targetHeightMeters": 1.72,
  "scaleSource": "measured",
  "pose": "wide_a_pose",
  "turnaround": {
    "generationMode": "i2i",
    "referenceGrounded": true,
    "orthographic": true,
    "imageModel": "chatgpt-image | google-flow | grok-imagegen | higgsfield | china-image-models | open-discovery",
    "views": ["front", "left", "right", "back"],
    "angleStepDeg": 90,
    "transparentBackground": true,
    "evenLighting": true,
    "resolutionPx": 1024,
    "bottomBaselineYRatio": 0.92,
    "topHeadYRatio": 0.08
  },
  "i2iTool": "any-latest-i2i-surface",
  "sourcePhotos": [
    "source_photos/ref_front_01.jpg",
    "source_photos/ref_side_01.jpg",
    "source_photos/ref_back_01.jpg"
  ],
  "notes": "Neutral studio lighting, no cast shadow, sleeve emblem verified across left/right/back."
}
```

---

## 2. 배경 투명화 & 크기 정규화 사전 검증 체크

3D 백엔드에 투입하기 전에 4장 PNG가 아래 조건을 만족하는지 확인합니다:

1. **RGBA 알파 채널 & 배경 투명도:**
   - 4장 모두 `PNG RGBA` 모드여야 하며, 네 모서리(예: 16×16px 영역)의 평균 알파가 `0`이어야 합니다.
   - 흰색/회색 배경이 남은 JPG나 반투명 바닥 그림자가 있으면 `transparentBackground` 위반으로 간주하고 배경 제거(rembg / i2i `transparentBackground: true`)를 다시 실행합니다.
2. **해상도 & 바운딩 박스 수평 정렬:**
   - 4장 모두 동일한 정사각형 해상도(권장 `1024×1024` 또는 `2048×2048`).
   - 알파 > 16 인 픽셀의 수직 바운딩 박스(`minY`, `maxY`)가 4면 간 **±2% 이내**로 일치해야 측면/후면 스케일 붕괴가 발생하지 않습니다.
3. **조명 균일성 & 단차 차단:**
   - 방향성 하이라이트나 짙은 자기 그림자가 없고, 소매·허리·무릎·바닥 높이가 4면 수평선에서 일치해야 합니다.

---

## 3. `assets/asset-manifest.json` 턴어라운드 필드 규격

`bin/opengame init ... --multiview` (또는 하이브리드 모델링 선택) 시 `assets/asset-manifest.json`의 AI 3D 에셋에 아래 `turnaround` 객체가 자동 기록되며, `scripts/opengame_lint.py` Gate 5가 이를 자동 검증합니다:

```json
{
  "id": "hero_player_01",
  "category": "character",
  "pipeline": "ai_3d_postprocessed",
  "generator": "openmodeling",
  "postprocessed": true,
  "turnaround": {
    "refsDir": "assets/refs/hero_player_01",
    "generationMode": "i2i",
    "referenceGrounded": true,
    "orthographic": true,
    "imageModel": "auto",
    "views": ["front", "left", "right", "back"],
    "transparentBackground": true,
    "evenLighting": true,
    "angleStepDeg": 90
  }
}
```

> **린터 차단 조건 (Gate 5-A Anti-Slop GIGO 방어):**
> - `transparentBackground !== true` 또는 4면(`front`/`left`/`right`/`back`) 누락 → **`MULTIVIEW_TURNAROUND_INVALID` (ERROR)**
> - `generationMode === "t2i"` (실물 사진 없이 맨땅 텍스트 생성) → **`MULTIVIEW_T2I_SLOP_RISK` (ERROR)**
> - `referenceGrounded === false` → **`MULTIVIEW_UNGROUNDED_REF` (ERROR)**
> - `orthographic === false` (3/4 사선 원근 왜곡) → **`MULTIVIEW_PERSPECTIVE_SLOP` (ERROR)**

---

## 4. 백엔드별 연결 예시

### A. 다중 이미지 모델 i2i 생성 (실물 사진 기반 — 맨땅 t2i 금지)
1. **실물 사진 확보 (`source_photos/`):** 로드뷰·현장 촬영·제품 실사 등 최소 1~4장의 실제 참고 사진을 먼저 저장합니다.
2. **복수 이미지 모델 교차 선택 (버전명·실행 경로 고정 금지 · 항상 가장 최신 모델을 검색해 사용 · 한 모델 슬롭 시 즉시 교체):**
   - **ChatGPT 이미지 (OpenAI 최신 모델):** 네이티브 투명 배경 RGBA PNG + 다중 레퍼런스 `i2i` 지원.
   - **Google Flow / Nano Banana (Google 최신 이미지·영상 모델):** 실물 질감·한국어 로컬 디테일 보존 + 영상(`i2v`) 연계 (비투명 출력 시 알파 분리 후처리 병행).
   - **Grok ImageGen (xAI 최신 모델):** 빠른 스타일/실사 대안 `i2i` 교차 비교.
   - **Higgsfield (힉스필드):** 기존 실물/컨셉 이미지 기반 스타일 일관 `i2i` 및 카메라 워크 `i2v` 연계.
   - **중국 이미지 모델들:** ByteDance **Seedream**, Kuaishou **Kling**, Alibaba **Qwen-Image** 등 최신 모델.
   - **오픈소스 모델들 (예시 + 실행 시점 검색 추천):** **FLUX**, **Qwen-Image** 계열 등 + 실행 시점 GitHub/HuggingFace 최신 오픈소스 `i2i` 모델 검색·채택.
3. **2단계 i2i 실행:**
   - `front.png`: `source_photos/`를 `referenceImages`로 입력해 `orthographic: true`, `transparentBackground: true`, `evenLighting: true`로 정면 앵커 확정(소형 깨짐 유발 텍스트는 빈 패널로 두고 데칼 후합성).
   - `left.png` / `right.png` / `back.png`: 확정된 `front.png` + `source_photos/`를 함께 `referenceImages`로 넘겨 90°/270°/180° 정투영 4면 생성.

### B. `openmodeling` 단일 / 배치 연결 (`hybrid-openmodeling`)
```bash
# 단일 멀티뷰 생성
openmodeling generate \
  --input assets/refs/hero_player_01/front.png \
  --views assets/refs/hero_player_01/left.png \
          assets/refs/hero_player_01/right.png \
          assets/refs/hero_player_01/back.png \
  --output assets/_raw/openmodeling/hero_player_01.glb

# asset-manifest.json 기반 배치 생산 (turnaround.refsDir 자동 참조)
openmodeling batch --manifest assets/asset-manifest.json
```

### C. Tripo API (`hybrid-tripo`) & Meshy API (`hybrid-meshy`) 연결
- **Tripo Multi-View (`TRIPO_API_KEY`):** 4면 PNG(`front`, `left`, `right`, `back`)를 멀티뷰 엔드포인트에 제출(PBR + Remove Lighting 활성화) → `assets/_raw/tripo/<asset_id>.glb` 저장 → `adapters/tripo-meshy.md`의 6단계 후처리(`weld → decimate/LOD → xatlas UV[겹침≤0.05%] → bake → KTX2 → Meshopt`) 수행.
- **Meshy Multi-View (`MESHY_API_KEY`):** 4면 PNG를 Multi-Image-to-3D 태스크로 제출 → `assets/_raw/meshy/<asset_id>.glb` 저장 → 동일 6단계 후처리 및 4본 가중치 정규화(`Limit Total = 4`) 수행.
- 완료 후 `bin/opengame lint --project <project_dir>`로 Gate A + Gate 5 동시 통과 확인.
