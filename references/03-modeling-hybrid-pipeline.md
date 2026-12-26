# Reference 03 — Hybrid 3D Modeling Pipeline (Procedural vs AI 3D)

> 근거: 2025~2026 최신 오픈소스 3D 생성 모델/논문, 출시 웹게임 13종 AI 3D 실사용·파손 실측, `koreauni-gta` 이중 파이프라인 및 법적 라이선스 감사.

---

## 1. 왜 하이브리드인가? (실측 파손 사례)

출시된 웹게임 중 도구를 공개한 13개 프로젝트 조사에서 **Tripo 9, Meshy 6, Rodin 2**(중복)가 사용됐으나 **원본 AI GLB를 그대로 쓴 사례는 극소수**였고, **13명 중 9명이 Blender 후처리**를 거쳤다.
- **동일 상자 생성 실측:** Tripo H3.1 **146만 tris**, Rodin **50만 tris (16,939개 미용접 조각)**, Hunyuan3D 4만 tris, Meshy 2.6만 tris.
- **실전 파손 유형:** 메시 구멍/틈(최대 4cm), 자동 리깅 시 무기가 다리와 함께 휘어짐, Tripo 차렷 자세를 Mixamo가 거부(넓은 A-포즈 필요), 미세 UV 패치로 인한 원거리 밉맵 흰 점(bleeding).

따라서 OpenGame은 **“프로시저럴 기본 보장 + AI 3D 비동기 업그레이드 + 엄격한 자동 정제 게이트”**를 표준으로 채택하며, 로컬 GPU 보유 여부에 따라 5대 정식 모델링 백엔드를 1급 선택지로 지원한다:

| 백엔드 (`--modeling`) | 기본 생성기 | 로컬 GPU | API 비용 | 자동 패킹 & 후처리 | 어댑터 |
|---|---|---|---|---|---|
| `procedural` | `procedural` | 불필요 | 0원 | 코드/치수 JSON 직접 빌드 | - |
| `hybrid-openmodeling` (`hybrid` 호환) | `openmodeling` (TRELLIS.2 MIT) | 필요 (RTX 16GB+) | 0원 | 배치 공장 자동 내장(SkinTokens + LOD/KTX2/Meshopt) | `adapters/openmodeling.md` |
| `hybrid-tripo` | `tripo` (Tripo API) | 불필요 | 유료 (`TRIPO_API_KEY`) | 필수 후처리(weld/decimate/LOD/xatlas/KTX2/Meshopt) | `adapters/tripo-meshy.md` |
| `hybrid-meshy` | `meshy` (Meshy API) | 불필요 | 유료 (`MESHY_API_KEY`) | 필수 후처리(weld/decimate/LOD/xatlas/KTX2/Meshopt) | `adapters/tripo-meshy.md` |
| `manual-store` | `manual` | 불필요 | 0원(CC0)~구매비 | Blender / `gltf-transform` 검수·패킹 | - |

---

## 2. 자산 유형별 라우팅 매트릭스

| 자산 유형 | 권장 파이프라인 | 핵심 오픈소스 스택 | 이유 |
|---|---|---|---|
| **지형·건축·실내·도로·콜라이더·기계부품** | **순수 코드 / 프로시저럴** | `elalish/manifold` (Apache-2.0, 수밀 CSG), `gkjohnson/three-bvh-csg` (MIT), Blender `bpy` 치수 JSON 빌드 | 정확한 미터 치수, 스냅 그리드, 비다양체 0건, 1~수 개 드로우콜 인스턴싱 |
| **유기적 캐릭터·크리처·식생·히어로 조형물** | **AI 3D + 자동 후처리** | **Microsoft TRELLIS.2 (4B, MIT)** 1순위, 상용 API(Tripo/Meshy) | 코드로 구현 불가능한 유기적 실루엣·풀 PBR 질감 |
| **가동 파츠가 있는 무기·차량·가구** | **하이브리드 / 파트 분리 AI** | 프로시저럴 프레임 + **PartCrafter**(`arXiv:2506.05573`) / **PartPacker**(`NVlabs/PartPacker`, NeurIPS 2025) / **KaiNinja**(2026) | 회전축·힌지·소켓 좌표 정합성 확보 |

*최신 "3D Shape as Code" 논문 참고:* **Procedura** (arXiv Aug 2026, 메이트 기반 파라메트릭 어셈블리 코드), **MeshCoder** (arXiv Aug 2025, 포인트 클라우드→편집 가능 `bpy` 복원), **Visual-to-Executable Procedural Reconstruction of Buildings** (arXiv Nov 2026, 이미지→CGA 건축 프로그램).
*Native Artistic Mesh(쿼드/저폴리 직접 생성) 참고:* **FastMesh** (3DV 2026), **TaoFlowForge** (arXiv Sep 2026), **LATO.2** (2026).

---

## 3. 오픈소스 AI 3D 모델 비교 및 라이선스 방화벽

| 모델 | 저장소 / arXiv | 특징 | 라이선스 & **OpenGame 정책** |
|---|---|---|---|
| **Microsoft TRELLIS.2 (4B)** | `microsoft/TRELLIS.2-4B` | O-Voxel + 4B DiT, 개방 곡면(옷/머리카락/잎)·내부 구조·$512^3 \sim 1536^3$ 풀 PBR | **MIT (지역 제한 없음)** — **상업 기본 1순위 (ALLOW)** |
| **Tencent Hunyuan3D 2.0/2.1/2.5/3.0** | `Tencent-Hunyuan/Hunyuan3D-2` (`2501.12202`, `2506.15442`, `2506.16504`) | DiT+Paint+LATTICE 10B, 하드서피스 고품질 | **Tencent Community License (KR·EU·UK 명시적 사용 제외)** — **CRITICAL 자동 차단 (BLOCK)** |
| **VAST-AI TripoSG** | `VAST-AI-Research/TripoSG` | Rectified Flow + SDF/Normal/Eikonal VAE | 루트 MIT이나 **`triposg/` 내부 FlashVDM 파생 코드에 Tencent 라이선스 혼재** — 미감사 시 차단 |
| **Roblox Cube 3D (`v0.5`/`cubepart`)** | `Roblox/cube` (`2503.15475`) | Bounding-box 조건부 생성, 서브메시 분할 | **`CUBE3D Research-Only RAIL-MS` (학술·연구 전용)** — **상업 번들링/출하 차단 (BLOCK)** |
| **Step1X-3D / Direct3D-S2** | `stepfun-ai/Step1X-3D` (`2505.07747`), `DreamTechAI/Direct3D-S2` (`2505.17412`) | SD-XL 텍스처 LoRA 전이 / $1024^3$ SSA 희소 SDF | 사용 전 가중치 라이선스 개별 확인 |

---

## 4. 필수 후처리 & 자동 거부 게이트 (`pack_npcs.mjs` + `opengame_lint.py`)

모든 AI 3D GLB는 엔진에 들어가기 전 아래 6단계 정제를 반드시 통과한다:
1. **Weld & Topology Check:** 미용접 정점 병합, 비다양체 엣지·퇴화 삼각형·음수 행렬식(`det < 0`) 거부.
2. **Decimate & LOD:** 타깃 프로파일 예산 준수(웹 프롭 500~3,000 tris, 웹 히어로 8,000~25,000 tris, Roblox MeshPart 하드 상한 20,000 tris). `koreauni-gta` 기준 3단 LOD(`20k / 12k / 4.5k` — 가시 LOD 2단은 UV 경계 보존, 그림자 LOD만 경계 무시) 생성.
3. **UV & Atlas:** `xatlas`(`jpcy/xatlas`, MIT)로 겹침 0·`[0,1]` 범위·패딩 확보. `koreauni-gta` 팁: Tripo 미세 패치 밉맵 블리딩 방지를 위해 정점 속성 평탄색 블렌딩 또는 아틀라스 리베이크 적용.
4. **Material & Draw Call Cap:** 에셋당 머티리얼/드로우콜 **1~2개** 상한(단일 머티리얼 + 압축 텍스처).
5. **Rigging Normalization:** 휴머노이드는 넓은 A-포즈, 키/원점/전방 자동 정렬, 52본 공용 스켈레톤 검증, **정점당 최대 4본(`Limit Total = 4` + `Normalize All`)**.
6. **Compression:** `donmccurdy/glTF-Transform` + `zeux/meshoptimizer` (`EXT_meshopt_compression`) + KTX2.
7. **폴백 우선 (`koreauni-gta` 패턴) & 미후처리 원본 차단:** 프로시저럴 메시 + 충돌체로 즉시 플레이 가능하게 만든 뒤 AI GLB 도착 시 높이/접지 정규화(`fitAndGroundClone`) 후 비동기 치환한다. `assets/asset-manifest.json`에서 `tripo` / `meshy` 등 AI 에셋에 `"postprocessed": false`가 명시되면 `opengame_lint.py`가 **`RAW_AI_MESH_UNPROCESSED` (CRITICAL)**로 출하를 차단한다(`adapters/tripo-meshy.md` 참고).
