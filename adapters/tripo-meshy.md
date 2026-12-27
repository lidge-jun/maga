# Adapter: Tripo API & Meshy API Hybrid 3D Pipeline

> 목적: 로컬 GPU(공식 Microsoft TRELLIS.2 기준 NVIDIA 24GB+ VRAM / Linux 검증) 없이 **Tripo API (`hybrid-tripo`)** 또는 **Meshy API (`hybrid-meshy`)**로 생성한 3D 원본 GLB를 안전하게 인제스트하고, **Blender + `gltf-transform` 자동 후처리**와 **`opengame_lint.py` 게이트**를 통과시켜 상업 게임에 투입하는 표준 절차입니다.

---

## 1. API 키 보안 규칙 (절대 준수)

- API 키는 **환경변수로만** 참조합니다:
  - Tripo: `TRIPO_API_KEY`
  - Meshy: `MESHY_API_KEY`
- **절대 금지 사항:**
  - 키 문자열을 `opengame.json`, `assets/asset-manifest.json`, 소스 코드, 셸 스크립트, 커밋 히스토리, 터미널 로그, 채팅 메시지에 **절대 기록하거나 출력하지 마세요.**
  - `.env`를 로컬에서 쓰더라도 반드시 `.gitignore`에 포함하고 원격 저장소에 푸시하지 않습니다.
- 로컬 준비 여부 확인은 `bin/opengame doctor`로 수행합니다(`doctor`는 키 값을 읽거나 출력하지 않고 `TRIPO_API_KEY=SET/UNSET`, `MESHY_API_KEY=SET/UNSET` boolean 상태만 표시합니다).

---

## 2. 왜 원본 GLB 직투입을 차단하는가? (실측 근거)

출시 웹게임 13종 분석에서 Tripo(9건)·Meshy(6건)가 가장 많이 쓰였지만 **원본 AI GLB를 그대로 배포한 사례는 극소수**였고, **13개 중 9개가 Blender 정제**를 거쳤습니다:

- **원본 과폴리곤 폭발:** 동일 상자 프롬프트에서 Tripo 원본이 **146만 tris**까지 치솟는 사례가 실측됨(웹 프롭 예산 3,000 tris, Roblox MeshPart 하드 상한 20,000 tris).
- **토폴로지·UV 파손:** 미용접 정점/파편, 4cm급 메시 구멍, 미세 UV 패치로 인한 원거리 밉맵 흰 점(bleeding).
- **리깅·포즈 오류:** 차렷 자세(Mixamo 거부 → 넓은 A-포즈 필요), 정점당 4본 초과 가중치로 인한 관절 깨짐.

이에 따라 OpenGame 린터(`scripts/opengame_lint.py`)는 `tripo` / `meshy` 생성기를 상업 프로젝트에서 **정식 허용(라이선스 통과)**하되, 매니페스트에 `"postprocessed": false`로 표시된 미후처리 원본 메시 투입 시 **`RAW_AI_MESH_UNPROCESSED` (CRITICAL)**로 즉시 차단합니다.

---

## 3. End-to-End 인제스트 → 후처리 → 린트 절차

### Step 1. 프로젝트 초기화 & 폴백 우선 배치 (`fallbackProcedural`)

```bash
# Tripo API 기반 프로젝트 생성
bin/opengame init ./my-game \
  --profile threejs-webgpu \
  --name "My Game" \
  --genre action-rpg \
  --modeling hybrid-tripo \
  --with-starter

# 또는 Meshy API 기반 프로젝트 생성
bin/opengame init ./my-game \
  --profile threejs-webgpu \
  --name "My Game" \
  --genre action-rpg \
  --modeling hybrid-meshy \
  --with-starter
```

- 지형·건축·실내·콜라이더는 프로시저럴(`procedural-manifold` / `procedural-bpy`)로 유지하고, 캐릭터·크리처·유기적 히어로 프롭만 Tripo/Meshy 트랙으로 라우팅합니다.
- 모든 API 에셋은 `fallbackProcedural` 프록시를 유지해 외부 API 응답 전에도 게임이 100% 플레이 가능해야 합니다.

### Step 2. Tripo / Meshy 원본 GLB 인제스트 (Staging 디렉터리 격리)

- Tripo API(`TRIPO_API_KEY`) 또는 Meshy API(`MESHY_API_KEY`)로 생성한 원본 GLB는 런타임 에셋 경로(`assets/characters/`, `assets/props/`)에 바로 넣지 말고, **스테이징 폴더(`assets/_raw/tripo/` 또는 `assets/_raw/meshy/`)**에 내려받습니다.
- 휴머노이드 캐릭터 프롬프트/생성 옵션 권장:
  - **넓은 A-포즈(wide A-pose)**, 좌우 대칭, 무기/망토 분리 생성
  - Meshy 자동 리깅 출력 사용 시에도 다음 단계에서 4본 제한 및 본 스케일 정규화를 반드시 거칩니다.

### Step 3. 필수 6단계 자동 후처리 (Blender + `gltf-transform`)

스테이징 원본(`_raw/*.glb`)을 아래 순서로 정제해 최종 런타임 경로로 출력합니다:

1. **Weld & Cleanup (Blender `bpy`):**
   - `Merge by Distance`로 미용접 정점/조각 병합, 비다양체 엣지·퇴화 삼각형 제거.
   - 좌표·피벗 정규화: RH `+Y` Up, `1 unit = 1m`, 바닥 중앙 피벗 `(0, minY=0, 0)`, 음수 스케일(`det < 0`) 금지.
2. **Decimate & Multi-LOD (Blender `bpy` / `gltf-transform simplify`):**
   - 타깃 프로파일 `maxCharacterTris` / `maxPropTris` 이내로 감축(웹 캐릭터 ≤15k~25k, 웹 프롭 ≤3k, Roblox MeshPart 하드 상한 ≤20k).
   - 2~3단 LOD 생성(예: `14.5k / 8.2k / 3.5k`; 가시 LOD는 UV 경계 보존).
3. **UV Unwrap & Atlas (`xatlas` / Blender Smart UV + Bake):**
   - 겹침 0, `[0,1]` 범위, 패딩 확보로 원거리 밉맵 흰 점(bleeding) 방지.
   - 머티리얼/드로우콜을 에셋당 1~2개로 병합하고 Normal/Roughness 맵을 베이크.
4. **Rigging & Weight Normalization (캐릭터/크리처):**
   - 정점당 최대 4본(`Limit Total = 4` + `Normalize All`), 공용 52본(Mixamo/VRM) 호환 확인.
5. **Texture & Mesh Compression (`gltf-transform` + `ktx`):**
   ```bash
   # 예시: 최적화 -> 단순화/인덱싱 -> KTX2 텍스처 압축 -> Meshopt 지오메트리 압축
   gltf-transform optimize assets/_raw/tripo/hero_raw.glb assets/_raw/tripo/hero_opt.glb
   gltf-transform etc1s assets/_raw/tripo/hero_opt.glb assets/_raw/tripo/hero_ktx2.glb
   gltf-transform meshopt assets/_raw/tripo/hero_ktx2.glb assets/characters/hero_player_01.glb
   ```
   *(노멀 맵은 `uastc` 모드, 알베도/거칠기 맵은 `etc1s` 모드로 분리 압축하는 것을 권장합니다.)*
6. **Manifest 갱신 (`assets/asset-manifest.json`):**
   - 실제 산출물의 `fileSizeMb`, `triangles`, `lodLevels`, `drawCalls`, `texturePx`, `bonesPerVertex`를 기록하고 `"postprocessed": true`와 `"postprocessPipeline"`을 명시합니다.

---

## 4. `assets/asset-manifest.json` 표준 스니펫

```json
{
  "modelingStrategy": "hybrid-tripo",
  "defaults": {
    "format": ".glb",
    "compression": "EXT_meshopt_compression + KTX2",
    "generator": "tripo",
    "postprocessed": true,
    "postprocessPipeline": ["weld", "decimate", "lod", "xatlas", "ktx2", "meshopt"],
    "apiKeyEnv": "TRIPO_API_KEY"
  },
  "assets": [
    {
      "id": "hero_player_01",
      "name": "Player Protagonist",
      "category": "character",
      "pipeline": "ai_3d_postprocessed",
      "generator": "tripo",
      "license": "Commercial-API-Tripo",
      "postprocessed": true,
      "postprocessPipeline": ["weld", "decimate", "lod", "xatlas", "ktx2", "meshopt"],
      "format": ".glb",
      "fileSizeMb": 1.8,
      "triangles": 14500,
      "drawCalls": 1,
      "texturePx": 1024,
      "bonesPerVertex": 4,
      "hasLod": true,
      "lodLevels": [14500, 8200, 3500],
      "fallbackProcedural": "capsule_hero_proxy",
      "outputPath": "assets/characters/hero_player_01.glb"
    }
  ]
}
```

*(Meshy 사용 시 `modelingStrategy: "hybrid-meshy"`, `generator: "meshy"`, `license: "Commercial-API-Meshy"`, `apiKeyEnv: "MESHY_API_KEY"`로 동일하게 적용합니다.)*

---

## 5. `opengame_lint.py` 게이트 통과 검증

후처리 완료 후 반드시 결정론적 린터를 실행해 **0건 FAIL (`PASS`)**을 확인합니다:

```bash
bin/opengame lint --project ./my-game
```

- **통과 조건:**
  - `generator: "tripo"` / `"meshy"` → 라이선스 방화벽 정상 통과
  - `postprocessed: true` → `RAW_AI_MESH_UNPROCESSED` 통과 (`false`이면 즉시 `CRITICAL` 차단)
  - 폴리곤·용량(MB)·드로우콜·텍스처 해상도·4본·LOD·`fallbackProcedural` 예산 전 항목 충족
- **계속 차단되는 모델 (혼합 투입 금지):**
  - `hunyuan3d` (KR/EU/UK 지역 제외, CRITICAL)
  - `cube3d` (RAIL-MS 연구 전용, 상업 모드 CRITICAL)
  - `triposg-flashvdm` (미감사 Tencent 파생 코드, CRITICAL)
