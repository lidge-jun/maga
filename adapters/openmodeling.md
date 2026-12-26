# Adapter: OpenModeling & Hybrid 3D Asset Factory

> 목적: `assets/asset-manifest.json` 단일 정본에서 **프로시저럴(Manifold / Blender Python)** 과 **AI 3D 생성기(TRELLIS.2 MIT / Tripo API / Meshy API)** 를 라우팅하고, 자동 후처리·리깅·라이선스 검증을 통과한 GLB만 게임 프로젝트에 인제스트한다.

---

## 1. 하이브리드 라우팅 규칙

| 에셋 카테고리 | 기본 파이프라인 | 이유 |
|---|---|---|
| 건축 모듈·지형·도로·실내·콜라이더·기계부품 | `procedural-manifold` / `procedural-bpy` | 정확한 미터 치수, 수밀(watertight) 기하, 스냅 그리드, 0 비다양체 |
| 히어로 캐릭터·크리처·유기적 소품·랜드마크 조형물 | `trellis2` (MIT 1순위) / `tripo-api` / `meshy-api` → Blender 후처리 | 유기적 실루엣·PBR 텍스처 고속 확보 |
| 가동 파츠가 있는 무기·차량·가구 | 하이브리드 (프레임/힌지 프로시저럴 + 외피 AI 3D 또는 PartCrafter/PartPacker) | 회전축/소켓 좌표 정밀도 보장 |

## 2. 라이선스 방화벽 (강제 차단)

- **CRITICAL 차단:** `hunyuan3d` (2.0/2.1/2.5/3.0 포함) — Tencent Hunyuan Community License가 **대한민국(KR), EU, UK**를 명시 제외.
- **CRITICAL 차단:** `triposg-flashvdm` — TripoSG 내부 FlashVDM 파생 코드에 Tencent 지역 제한 혼재 위험.
- **CRITICAL 차단(상업):** `cube3d` (`Roblox/cube`) — `CUBE3D Research-Only RAIL-MS License` (학술/연구 전용, 상업 번들링 금지).

## 3. `openmodeling batch` 연동 및 후처리 파이프라인

`assets/asset-manifest.json`의 `assets[]` 항목은 `openmodeling batch` 입력 스펙과 호환되도록 설계한다:

1. **폴백 우선 원칙 (`koreauni-gta` 패턴):** AI 에셋 도착 전에도 게임이 100% 실행되도록 `fallbackProcedural` 메시 + 충돌체를 먼저 배치하고, 인제스트 완료 후 비동기 스왑한다.
2. **필수 자동 후처리 순서:**
   - `Weld` (미용접 조각 병합 — Rodin/Tripo 원시 GLB의 수만 개 파편 제거)
   - `Decimate / Retopo` (타깃 프로파일 `maxCharacterTris` / `maxPropTris` 이내, 2~3단 LOD 생성 — **휴머노이드 캐릭터 필수 보호:** 머리·얼굴·눈·입 주변 버텍스 그룹을 잠그거나 별도 가중치로 보호해 데시메이션으로 얼굴 삼각형이 찢어지지 않게 하며, **근거리(`LOD0`)에는 절대 데시메이션된 `.lod1.glb`를 매핑하지 않음**)
   - `UV Unwrap & Pack` (`xatlas`, `[0,1]` 범위·겹침 0·패딩 확보, 원거리 밉맵 블리딩 방지 — **휴머노이드 얼굴은 별도 아일랜드/머티리얼로 최소 `>= 12 texels/cm` 확보**, 전체 UV 1% 미만 파편화 금지)
   - `Normal / Roughness Bake & Texture Atlas` (에셋당 머티리얼 1~2개 제한 — **스타일라이즈드 휴머노이드 얼굴은 타원체/스무스 프록시에서 법선을 전사해 익스포트하고 런타임에서 `computeVertexNormals()`를 호출하지 않음**)
   - `Coordinate & Rig Normalization` (RH `+Y` Up, `1 unit = 1m`, 바닥 중앙 피벗 `(0, minY=0, 0)`, 음수 스케일 거부, 스키닝 정점당 최대 4본 `Limit Total = 4` + `Normalize All`, 휴머노이드는 넓은 A-포즈 및 공용 52본/VRM 매핑)
   - `Compression` (`gltf-transform` + `EXT_meshopt_compression` [POSITION/삼각형 순서 불변] + `KTX2` [UASTC 노멀 / ETC1S 알베도])
3. **자동 리깅 연동:**
   - 휴머노이드: 공용 52본(Mixamo/VRM) 리타게팅 → 기존 애니메이션 라이브러리 재사용
   - 비휴머노이드(크리처·메카): `UniRig` (SIGGRAPH 2025) + `SkinTokens` (2026) 또는 `MagicArticulate` (CVPR 2025)
4. **게이트 검증:** 인제스트 직후 `python3 scripts/opengame_lint.py --project <dir>`(출시 시 `--ship`)를 실행해 예산·LOD·라이선스·휴머노이드 얼굴/보행 지표(`FACE_QUALITY_DEFECT`, `GAIT_METRIC_OUT_OF_RANGE`) 및 실존 장소 출처(`WORLD_PROP_UNSOURCED`) 통과를 확인한다. 캐릭터 모델 교체 시 하드코딩된 깜빡임/표정 UV 좌표가 구모델에 묶여 있지 않은지(반드시 블렌드셰이프 또는 리깅 눈꺼풀 사용) 함께 점검한다.
