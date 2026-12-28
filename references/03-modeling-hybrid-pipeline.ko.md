# Reference 03 — 하이브리드 3D 모델링 파이프라인 (프로시저럴 vs AI 3D)

> 영문 정본: [03-modeling-hybrid-pipeline.md](./03-modeling-hybrid-pipeline.md)
>
> **근거 표기:** **[Opened]** 원문 페이지·논문·게시물을 읽음. **[Abstract]** 초록이나 색인 정보만 읽음. **[Internal]** 독립 재현하지 않은 프로젝트 내부 측정. **[Default]** MAGA 시작값 또는 하우스 규칙.

MAGA(Make Any Game Advanced, 구 OpenGame)는 **재사용 우선(Reuse-first) 하이브리드** 원칙을 따른다. 일반 프롭·재질·HDRI·리깅을 처음부터 0→100으로 만들지 않고 검증된 무료·오픈 라이브러리를 먼저 활용하며, 치수와 충돌이 중요한 건축·콜라이더는 프로시저럴 코드로, 게임의 정체성을 만드는 핵심 에셋은 커스텀 또는 선별된 AI 3D로 업그레이드하되 생성기 원본의 그대로 출시는 차단한다. 터미널에서는 `maga choices --topic modeling`으로 비교한다. 기존 명령 `opengame`도 계속 동작한다.

---

## 1. 왜 하이브리드인가

도구를 공개한 출시 웹게임 13개를 내부에서 조사한 결과 Tripo 9, Meshy 6, Rodin 2(중복 포함)가 쓰였다. 원본 AI GLB를 그대로 쓴 사례는 극소수였고 **13개 중 9개가 Blender 후처리**를 거쳤다. [Internal]

- **같은 상자를 만든 결과:** Tripo H3.1 **146만 tris**, Rodin **50만 tris(미용접 조각 16,939개)**, Hunyuan3D 4만 tris, Meshy 2.6만 tris. [Internal]
- **실전 파손 유형:** 최대 4cm 구멍과 틈, 자동 리깅 후 다리와 함께 휘는 무기, 넓은 A-포즈가 필요한 Mixamo가 거부한 Tripo 차렷 자세, 미세 UV 패치의 밉맵 블리딩으로 생긴 원거리 흰 점. [Internal]

그래서 MAGA는 **플레이 가능한 프로시저럴 기본형, AI 3D 비동기 업그레이드, 엄격한 정제 게이트**를 함께 쓴다. 지원하는 모델링 백엔드는 다섯 가지다.

| 백엔드 (`--modeling`) | 기본 생성기 | 로컬 GPU | API 비용 | 패킹 & 후처리 | 어댑터 |
|---|---|---|---|---|---|
| `procedural` | `procedural` | 불필요 | 0원 | 코드·치수 JSON으로 직접 빌드 | - |
| `hybrid-openmodeling` (`hybrid` 호환) | `openmodeling` (TRELLIS.2, MIT) | Microsoft 공식 저장소 기준 **NVIDIA VRAM 24GB 이상, Linux에서 테스트됨** | 0원 | SkinTokens, LOD, KTX2, Meshopt 배치 내장 | `adapters/openmodeling.md` |
| `hybrid-tripo` | `tripo` (Tripo API) | 불필요 | 유료 (`TRIPO_API_KEY`) | 필수 후처리(weld/decimate/LOD/xatlas/KTX2/Meshopt) | `adapters/tripo-meshy.md` |
| `hybrid-meshy` | `meshy` (Meshy API) | 불필요 | 유료 (`MESHY_API_KEY`) | 필수 후처리(weld/decimate/LOD/xatlas/KTX2/Meshopt) | `adapters/tripo-meshy.md` |
| `manual-store` | `manual` | 불필요 | 0원(CC0·CC-BY·Fab Standard)~구매비 | Blender / `gltf-transform` 변환(USD/FBX→GLB)·경량화·패킹 | - |

### TRELLIS.2 하드웨어

공식 [microsoft/TRELLIS.2](https://github.com/microsoft/TRELLIS.2) README는 현재 Linux에서만 테스트했으며 메모리 24GB 이상의 NVIDIA GPU가 필요하다고 밝힌다. A100과 H100에서 검증했다. [Opened]

이 문서의 이전 버전은 "RTX 16GB+"라고 적었다. 이 수치는 미검증으로 본다. 커뮤니티 이식판은 더 적은 VRAM이나 다른 OS에서 돌 수 있지만, 의존하기 전에 이식판마다 직접 측정해야 한다. 이 요구 사항은 공식 생성기를 실행할 때 적용된다. 이미 만들어진 GLB는 어떤 컴퓨터에서든 정제하고 출시할 수 있다.

모델과 코드는 MIT다. 의존성 라이선스와 입력 이미지의 권리는 따로 확인한다.

---

## 2. 0→100 맨땅 제작 금지: 무료 공식·오픈 에셋 라이브러리 먼저 재사용

상자, 의자, 나무, 바닥 PBR 재질, HDRI 조명, 기본 걷기 모션, 발소리 효과음까지 전부 처음부터 직접 모델링하거나 AI로 뽑을 필요는 없다. **월드의 80%를 차지하는 범용 에셋은 검증된 무료 라이브러리로 재사용·킷배싱**하고, 직접 제작이나 선별된 AI 공수는 게임의 정체성을 결정하는 **핵심 20%(히어로 실루엣, 상징 프롭, 세계관 맞춤 HUD, 코어 게임플레이)**에 집중한다.

### 2.1 검증된 무료·오픈 에셋 라이브러리 (2025~2026 기준)

출하 전 반드시 개별 에셋 페이지의 최신 라이선스 조항을 직접 확인하고, 출처 URL·라이선스·출처 표기 문구·매출 티어를 `assets/asset-manifest.json`(또는 `media/media-manifest.json`)에 기록한다.

| 라이브러리 | 강점·용도 | 포맷 | 라이선스 & 엔진 자유도 | 실전 주의점 |
|---|---|---|---|---|
| **[NVIDIA SimReady Central](https://huggingface.co/spaces/nvidia/simready-central) & [`nvidia/simready-assets`](https://huggingface.co/datasets/nvidia/simready-assets)** ([라이브러리 인덱스](https://huggingface.co/datasets/nvidia/simready-central-library)) | 생활·주방·공구·물류·로봇·데이터센터 등 2,000종 이상 3D 에셋. 질량·충돌체·마찰·관절·PBR/MDL(`USDPhysics`) 사전 탑재 | OpenUSD (`.usd`, `.usda`) | **CC-BY-4.0** (로그인 불필요, 출처 표기 시 상업 사용·가공 가능, 엔진 무관) | 전체 저장소가 수백 GB급이므로 USD Search로 필요한 폴더만 골라 다운로드한다. Blender USD 임포트 후 GLB/FBX로 변환하며, 산업·물류 대형 장비는 폴리곤이 높으므로 웹·모바일용 경량화·LOD가 필수다. |
| **NVIDIA Omniverse USD 팩 & ORCA** | 250GB+ Omniverse 샘플 USD 팩 및 ORCA 레퍼런스 씬(예: *Amazon Lumberyard Bistro* 실내·거리 씬) | OpenUSD / FBX / OBJ | *Bistro*는 **CC-BY-4.0**; 팩·씬별 개별 확인 필수 | **ORCA 씬 전체가 같은 라이선스는 아니다.** 연구 전용·비상업(NC) 조건이 붙은 씬이 섞여 있을 수 있으므로 상업 사용 전 씬별 약관을 반드시 확인한다. |
| **[Epic Games Fab](https://www.fab.com/) — Quixel Megascans & 격주 무료 배포** | **Quixel Megascans 전체 카탈로그**(약 23,000종 실사 스캔 3D·표면·데칼·식생) **Fab 무기한 무료** + **격주 한정 무료 배포**(2주 내 수령 시 영구 소유) + 상시 무료 카탈로그 | FBX, glTF/GLB, USD, Unreal/Unity | **Fab Standard License** — **엔진 무관 상업 허용**(Unreal, Unity, Godot, Blender, Three.js; 최근 12개월 상업 총매출 $100k 미만 Personal / 초과 Professional; 원본 파일 단독 재판매·재배포 금지) | **구형 엔진 종속 약관 주의:** *Paragon*, *Infinity Blade*, *Lyra*, *MetaHumans* 등 Epic 자체 구형 1st-party 팩은 **Epic Content License("Unreal Engine 전용")** 제한이 붙은 경우가 많다. 비언리얼 엔진으로 내보내기 전 반드시 Fab 페이지 우측 License 항목을 확인한다. |
| **[Poly Haven](https://polyhaven.com/) & [ambientCG](https://ambientcg.com/)** | 실사 HDRI(`PMREMGenerator`·IBL 환경광), PBR 텍스처 세트, 엄선 3D 프롭 | EXR/HDR, PNG/JPG PBR, glTF/Blend | **CC0 (퍼블릭 도메인)** — 상업 무제한, 출처 표기 불필요, 엔진 무관 | 4K~8K 텍스처는 웹·모바일 VRAM 예산을 넘기므로 512~2048px로 축소하고 KTX2/WebP로 변환한다. |
| **[Kenney](https://kenney.nl/), [KayKit](https://kaykit.itch.io/), [Quaternius](https://quaternius.com/) & [Poly Pizza](https://poly.pizza/)** | 스타일라이즈드 로우폴리 모듈 키트, 캐릭터, 몬스터, 자연물, 2D 스프라이트, UI 팩, 오디오 | GLB/glTF, FBX, OBJ, PNG, OGG | **CC0** (Poly Pizza는 **CC0**와 **CC-BY** 혼재 — 모델별 확인) | ≤5MB 웹 포털과 빠른 그레이박스→스타일라이즈드 업그레이드의 1순위. 씬당 한 킷 계열로 통일하거나 팔레트·셰이더를 맞춘다. |
| **[Smithsonian Open Access 3D](https://3d.si.edu/)** | 박물관 유물·조각·역사 스캔 원본 | GLB/glTF, OBJ | **CC0** — 상업 허용, 엔진 무관 | 박물관 원본 스캔은 고폴리곤이므로 실시간 게임 투입 전 경량화·UV 리패킹·LOD가 필요하다. |
| **[Adobe Mixamo](https://www.mixamo.com/)** | 이족 보행 인간형 무료 자동 리깅 & 모션캡처 애니메이션(무료 Adobe ID, CC 구독 불필요) | FBX | **무료 로열티 프리 상업 허용**(출처 표기 선택, 엔진 무관) | **이족 보행 인간형 전용.** 게임 빌드 내부에 패키징/쿠킹해 배포해야 하며 `.fbx`·리그 단독 재배포, 에셋팩 재판매, AI 학습 사용은 금지된다. |
| **엔진 생태계 무료 라이브러리** (**Godot Asset Library**, **Unity Asset Store 무료**, **Unreal 공식 샘플**) | 엔진 네이티브 컨트롤러·셰이더·환경 키트·스타터 씬 | 엔진 네이티브 / GLB / FBX | **Godot Asset Library:** MIT·CC0·Apache 중심(이식 자유). **Unity/Unreal 1st-party:** 엔진 종속 확인 필수 | **엔진 종속 팩을 타 엔진으로 옮기지 않는다:** Unity 공식 **Unity Companion License(UCL)**(*Starter Assets* 등)는 **Unity 엔진 전용**이며, **Epic Content License** 표시 팩은 **Unreal 전용**이다. |
| **무료 상업 오디오 팩** ([Reference 12](./12-audio-music-and-video-pipeline.md)) | **Sonniss GDC Game Audio Bundles**(연례 로열티 프리 대용량 SFX), **Kenney Audio**, **OpenGameArt**, **Freesound** | WAV / OGG | Sonniss: **로열티 프리 상업 허용**(표기 불필요). Kenney: **CC0**. Freesound/OGA: **CC0**·**CC-BY**만 선별 | Freesound/OGA의 **CC-BY-NC·Sampling+는 상업 프로젝트에서 제외**한다. WAV는 OGG/M4A로 변환하고 LUFS 정규화한다(Gate E). |

### 2.2 외부 에셋 4단계 임포트·통일 체크리스트 ("에셋 플립" 방지)

서로 다른 사이트에서 받은 에셋을 가공 없이 그대로 얹으면 스케일이 어긋나고 프레임이 무너지며 화풍이 따로 논다. 모든 외부 에셋은 아래 4단계를 거친다.

1. **라이선스·티어·엔진 종속 확인:** 출처 URL, 라이선스, 출처 표기 의무(`CC-BY-4.0` → `NOTICE.md` 및 크레딧 반영), 매출 티어(Fab Standard Personal/Professional)를 `assets/asset-manifest.json`에 기록한다. `CC-BY-NC` 및 타 엔진 전용 라이선스는 차단한다.
2. **포맷 변환과 좌표·피벗 정렬:** `.usd`/`.usda`(NVIDIA SimReady)나 `.fbx`를 Blender로 불러와 **1유닛 = 1m**, 타깃 엔진 상향축(glTF/Three/Godot/Unity `+Y`, Unreal `+Z`), 바닥·발끝 원점 피벗으로 정규화한 뒤 `.glb`(또는 엔진 네이티브)로 내보낸다.
3. **프로파일 예산 맞추기:** Megascans·SimReady 산업 장비·Smithsonian 스캔은 5만~100만+ tris와 4K~8K 텍스처로 배포되는 경우가 많다. 프로파일 예산(웹 프롭 500~3,000 tris)에 맞춰 경량화·LOD·KTX2/WebP·`gltf-transform` Meshopt 압축을 적용하고 반복 프롭은 인스턴싱한다(`InstancedMesh`/`MultiMesh`).
4. **화풍·조명·텍셀 밀도 통일:** 게임의 기준 스타일 앵커와 환경광(`PMREMGenerator`), 톤매퍼(`NeutralToneMapping`) 아래에서 나란히 검수한다. 거칠기·명도 대역을 맞추고 이질적인 PBR 맵은 리페인트하거나 색보정해 하나의 게임처럼 보이게 만든다.

---

## 3. 에셋 역할별 제작 경로

| 에셋 역할 | 시작 방법 | 핵심 스택 | 주요 위험 | 사람의 확인 |
|---|---|---|---|---|
| **정적 배경 프롭·식생·조형물** | **무료 검증 라이브러리 우선**(NVIDIA SimReady, Fab/Megascans, Kenney/KayKit/Quaternius, Poly Haven), 고유 조형만 AI 3D 후보 선별·정제 | 라이브러리 임포트 + Blender/`gltf-transform` 정제, 또는 TRELLIS.2·Tripo·Meshy + 인스턴싱 | 과도한 삼각형, 화풍·재질 불일치, 구워진 조명, CC-BY 표기 누락 | 게임 조명에서 승인 에셋과 나란히 비교 |
| **PBR 재질·데칼·환경광(HDRI)** | **무료 CC0·Fab 라이브러리 우선**(Poly Haven, ambientCG, Quixel Megascans) | `PMREMGenerator` IBL, KTX2/WebP 압축 PBR 세트 | 4K~8K 과대 텍스처로 웹·모바일 VRAM 초과 | 흑백 화면에서 텍셀 밀도와 명도 대비 확인 |
| **건축·모듈·도로·기계 부품·콜라이더** | **프로시저럴 코드** 또는 모듈형 CC0·Fab 킷 | `elalish/manifold`(Apache-2.0, 수밀 CSG), `gkjohnson/three-bvh-csg`(MIT), Blender `bpy` 치수 JSON, Kenney/KayKit 모듈 팩 | 치수, 이음매, 회전축 오류 | 스냅 그리드, 충돌 보행, 소켓 정렬 |
| **히어로·보스·움직이는 크리처** | 검증된 리깅 베이스(**Mixamo**·Quaternius·KayKit·수동 리그) + AI 초안은 콘셉트·정제 입력용 | 수동·스크립트 리깅, 공용 뼈대, 변형 테스트 | 움직일 때 손, 얼굴, 무기, 관절 파손 | 플레이 카메라에서 출하 동작 전부 |
| **가동 파츠가 있는 무기·차량·가구** | **NVIDIA SimReady**(관절·충돌 사전 탑재) 또는 프로시저럴 프레임 + 파트 분리 AI | OpenUSD→Blender→GLB, **PartCrafter**(`arXiv:2506.05573`), **PartPacker**(`NVlabs/PartPacker`, NeurIPS 2025), **KaiNinja**(2026) | 힌지와 소켓 어긋남, 산업 장비 과폴리곤 | 전체 가동 범위 및 프로파일 폴리곤 예산 |
| **고정 시점 2D 일러스트** | 직접 그리기, CC0 스프라이트·UI 베이스(Kenney) 또는 레퍼런스 기반 `i2i` | 기준 이미지 하나, [Reference 17](./17-prototype-to-studio-quality-up-playbook.ko.md) 참고 | 화풍과 비율 흔들림 | 모든 상태의 컨택트 시트 |
| **다방향 2D·2.5D 애니메이션** | 직접 그린 스프라이트와 리깅 3D(Mixamo/Quaternius+Blender) 베이크 시트 비교 | Blender Python + 고정 카메라 | 프레임 수, 무기 위치, 그림자 | 실제 크기에서 모든 방향과 동작 |
| **실사 환경** | **Quixel Megascans·Fab·NVIDIA SimReady 우선**; 고유 실존 장소만 직접 포토그래메트리 | Fab Standard License, OpenUSD 팩, RealityScan | 엔진 종속 약관(Epic Content License), 가림, VRAM 초과 | 임포트 전 라이선스·커버리지·예산 보고서 |

**게임에 넣을 수 있을 때까지의 총비용을 비교한다.** 생성은 짧은 과정이다. 선별, 리토폴로지, UV, 리깅, 검토가 더 오래 걸리는 경우가 많다.

*"3D Shape as Code" 논문:* **Procedura**(arXiv Aug 2026, 메이트 기반 파라메트릭 어셈블리), **MeshCoder**(arXiv Aug 2025, 포인트 클라우드→편집 가능 `bpy`), **Visual-to-Executable Procedural Reconstruction of Buildings**(arXiv Nov 2026, 이미지→CGA 건축 프로그램).
*Native Artistic Mesh 논문:* **FastMesh**(3DV 2026), **TaoFlowForge**(arXiv Sep 2026), **LATO.2**(2026).

---

## 4. 개발자와 플레이어의 의견 (2025~2026)

### 4.1 설문과 연구

행마다 날짜, 표본, 질문이 다르다. **하나의 추세나 평균으로 절대 합치지 않는다.**

| 출처·날짜 | 응답자 | 결과 |
|---|---|---|
| [GDC, 2025-01-21](https://gdconf.com/article/gdc-2025-state-of-the-game-industry-devs-weigh-in-on-layoffs-ai-and-more/) [Opened] | 게임 개발자 3,000명 이상 | 생성 AI가 업계에 부정적이라는 응답 30%. 개인 사용 36%, 도입한 회사에 근무 52% |
| [GDC, 2026-01-29](https://gdconf.com/article/gdc-2026-state-of-the-game-industry-reveals-impact-of-layoffs-generative-ai-and-more/) [Opened] | 업계 종사자 2,300명 이상 | 부정 52%, 긍정 7%. 업무 사용 36%. 시각·기술 아트 직군은 부정 64% |
| [GDC, 2026년 11월](https://gdconf.com/state-of-the-game-industry-november-2026/) [Opened] | 업계 종사자 | 부정 55%, 혼합 35%, 긍정 8%. 업무 사용 40%. 반복 작업과 초기 작업의 효용은 인정하나 창작·플레이어 노출 기능에는 반대가 큼 |
| [Quantic Foundry, 2025-12-18](https://quanticfoundry.com/2025/12/18/gen-ai/) [Opened] | 자발적으로 참여한 게이머 1,799명, 코어 PC·콘솔 비중 높음 | 부정 85%, 가장 부정적인 선택지 63%. 아트·음악·서사에 특히 민감 |
| [SurveyMonkey, 2026-11-19](https://www.surveymonkey.com/curiosity/ask-the-market-gamers-and-ai/) [Opened] | 성인 게이머 885명(미국 573, 영국 312) | 약 10명 중 4명이 AI를 쓰면 플레이할 마음이 줄어든다고 응답. 51%가 지난 1년간 게임에서 AI를 알아챔 |
| [Bazzaz·Cooper, CHI PLAY 2026](https://hcirxiv.org/2026.pacm-chiplay.71/) [Abstract] | 영문 Steam 리뷰 508,192건 | 생성 AI를 고지한 게임은 절차적 생성 게임보다 추천률이 낮았음. 리뷰 600건 분석에서 플레이어는 AI 사용을 개발자의 투자 부족으로 받아들임 |

**읽는 법**
- GDC는 게임을 만드는 사람, 나머지는 플레이어를 조사했다.
- 2026년 11월 GDC 페이지는 55%를 이전 값 54%와 비교하지만 2026년 1월 기사는 52%로 보고한다. 기준값이 다르므로 선으로 잇지 않는다.
- Steam 연구는 관찰 연구다. 고지 자체가 추천률을 낮췄다고 말할 수 없다.
- 판매 손실을 측정한 자료는 없다.

### 4.2 개발자 실전 기록

개인의 경험담이며 일부는 AI 게임잼에서 나왔다. 무엇이 잘못될 수 있는지 보여 줄 뿐 실패율을 뜻하지 않는다.

| 기록 | 있었던 일 | 교훈 |
|---|---|---|
| [Moonlit Rocket, 2026-11-13](https://moonlitrocket.itch.io/mai-falls-up/devlog/1776329/how-i-built-mai-falls-up-with-ai-glass-box-dev-log) [Opened] | **150만 tris** Meshy 캐릭터를 줄이자 손의 삼각형이 부족해져 손가락이 납작한 가시처럼 변했다. 손을 고친 뒤 결국 원본 해상도를 유지하고 가벼운 리그의 스킨 가중치를 옮겼다 | 줄일 때 손과 얼굴을 보호한다. 이 우회법은 MAGA 웹 예산을 넘으므로 최종 메시 예산을 먼저 세운다 |
| [@terrylinooo, 2026-12-27 UTC](https://x.com/terrylinooo/status/2137209931111788833) [Opened] | Tripo 머리 모델이 25MB, 4K PBR로 나와 모바일 RPG에 너무 무거웠다. 경량화하며 재질, 턱, 귀가 망가졌다. PBR 맵을 버리고 점토 형태만 남겨 무광 팔레트를 직접 칠했다 | 다시 칠하는 시간을 예산에 넣는다. 생성된 PBR은 경량화를 견디지 못할 수 있다 |
| [SHANKHARAJ DATTA, 2026-11-16](https://shankharaj-datta.itch.io/scavenger/devlog/1781026/glass-box-devlog-the-exact-ai-toolkit-behind-scavenger) [Opened] | 2D 스프라이트와 Tripo 배경을 조합했다. Meshy·Rodin 시험본은 고딕 분위기를 깨서 제외했다 | 품질이 좋아도 다른 게임 같으면 버린다 |
| [RealmsBuilder, 2026-12-13](https://realmsbuilder.itch.io/hunter-guild-master/devlog/1858953/how-i-spent-over-a-month-fighting-2d-sprites-before-figuring-out-i-could-fully-do-the-game-in-3d) [Opened] | 2D 전투 스프라이트의 비율, 무기 위치, 그림자 문제로 한 달 넘게 고생한 뒤 그린 바닥 위의 실시간 3D 캐릭터로 바꿨다 | 방향, 동작, 장비가 늘면 2D가 저절로 쉬워지지 않는다 |
| [podule-games, 2026-10-23](https://podule-games.itch.io/for-the-common-wealth/devlog/1741435/animating-in-25d) [Opened] | Blender Python 스크립트가 Mixamo 동작을 입히고 게임과 같은 아이소메트릭 카메라를 놓아 **8방향** 모든 프레임을 한 시트로 렌더한다 | 일관된 2.5D 애니메이션을 만드는 현실적인 방법 |
| [RealityScan·CD PROJEKT RED, 2025-07-16](https://www.realityscan.com/spotlights/how-cd-projekt-red-used-realityscan-to-create-the-witcher-4-unreal-engine-5-tech-demo) [Opened] | 실제 숲 스캔에는 불균일한 빛, 가림, 잡동사니가 있었다. 품질 분석으로 언리얼 임포트 전에 누락 영역을 찾았다 | 포토그래메트리에도 스캔 QA가 필요하다. AAA 기술 데모 사례다 |
| [r/godot, 날짜 미표기](https://www.reddit.com/r/godot/comments/1t0ql5d/) [Opened] | 따로 놓은 나무와 수풀 수백 개가 드로우콜을 늘려 `MultiMesh` 변환 도구를 만들었다 | 출처와 관계없이 반복 프롭은 인스턴싱한다 |

### 4.3 갈리는 여론

게임이 재미있고 통일감이 있으면 AI 도움을 받아들이는 플레이어가 있다. 눈에 보이는 아트, UI, 음성, 상점 이미지에 쓰면 거부하는 플레이어도 있다. [이 Steam 토론](https://steamcommunity.com/app/3393280/discussions/0/562541634873735218/)처럼 한곳에서 두 의견이 함께 나온다. [Opened]

- **재미있으면 반발이 없다고 절대 약속하지 않는다.** 뒷받침하는 근거가 없다.
- 상점 캡슐, 대표 이미지, 눈에 띄는 UI는 사람이 아트 방향을 잡고 최종 검수한다. 저렴해 보이는 캡슐 때문에 더 살펴보지 않았다는 반응이 여럿 있었다.
- AI 사용 범위를 정확하고 구체적으로 알린다. 숨겼다는 의심은 품질과 별개의 신뢰 문제를 만든다.
- 겉모습만 보고 AI를 썼다고 단정하지 않는다. 사람이 그린 작품이 AI로 오해받은 사례가 있다.

---

## 5. 스토어 고지

**MAGA 프로젝트에서 AI 사용을 숨기는 선택지는 없다.** 고지를 피할 수 있다는 이유로 어떤 기법도 권하지 않는다. 제출할 때마다 최신 정책을 확인한다.

| 스토어 | 공식 문서의 요구 |
|---|---|
| **Steam** ([Content Survey](https://partner.steamgames.com/doc/gettingstarted/contentsurvey)) [Opened] | 게임과 함께 출하되어 플레이어가 소비하는 AI 콘텐츠(그림, 소리, 서사, 현지화 등)가 대상이다. **사전 생성(Pre-generated)**은 개발 중 AI로 만든 콘텐츠다. **실시간 생성(Live-generated)**은 게임 실행 중 만들어지며, 불법 콘텐츠를 막는 안전장치도 설명해야 한다. AI 개발 도구로 얻는 작업 효율은 이 항목의 초점이 아니다 |
| **itch.io** ([Quality Guidelines](https://itch.io/docs/creators/quality-guidelines)) [Opened] | 생성 AI 결과물이 들어간 프로젝트는 AI Disclosure 항목에 표시하도록 요청한다. 대량 생산한 AI 페이지는 스팸으로 보고 탐색·검색에서 뺄 수 있다. 게임 에셋, 사운드트랙, 실물 게임, 만화, 책 페이지에는 엄격하게 적용하며 누락하면 목록에서 빠질 수 있다. 절차적 레벨 생성 같은 자체 알고리즘은 고지 대상이 아니다 |

AI 음성, 이미지, 메시를 미리 렌더링하면 지연과 비용이 줄어든다. 그래도 Steam에서는 사전 생성 콘텐츠다. 사람이 수정한 AI 에셋도 itch.io에서는 고지 대상이다.

AI를 쓴 에셋마다 아래를 기록한다.
- [ ] 생성기, 버전, 날짜, 라이선스, 입력 이미지 권리
- [ ] 플레이어가 보거나 듣는지 여부
- [ ] 사람이 바꾼 내용과 승인자
- [ ] 출시 빌드와 일치하는 스토어 고지 문구

---

## 6. 모델 라이선스와 방화벽

| 모델 | 저장소 / 논문 | 특징 | 라이선스 & **MAGA 정책** |
|---|---|---|---|
| **Microsoft TRELLIS.2 (4B)** | `microsoft/TRELLIS.2` | O-Voxel + 4B DiT, 옷·잎 같은 개방 곡면, 내부 구조, $512^3 \sim 1536^3$ 풀 PBR | **MIT (지역 제한 없음)** — **상업 기본 1순위 (ALLOW)**. 공식 하드웨어 조건은 1절 참고 |
| **Tencent Hunyuan3D 2.0·2.1** | [2.0 라이선스](https://github.com/Tencent-Hunyuan/Hunyuan3D-2/blob/main/LICENSE), [2.1 라이선스](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1/blob/main/LICENSE) (`2501.12202`, `2506.15442`) | DiT + Paint, 하드서피스 강점 | 두 라이선스 모두 **한국·EU·영국을 제외**하며 §5(c)는 출력물에도 지역 제한을 둔다. [Opened] **CRITICAL 자동 차단 (BLOCK)** |
| **Tencent Hunyuan3D 2.5·3.0** | `2506.16504` | LATTICE 10B | v1.4.0 검토에서 이 버전의 약관은 다시 읽지 않았다. 확인할 때까지 **차단 목록 유지** |
| **VAST-AI TripoSG** | `VAST-AI-Research/TripoSG` | Rectified Flow + SDF/Normal/Eikonal VAE | 루트는 MIT이나 **`triposg/` 내부 FlashVDM 파생 코드에 Tencent 약관 혼재** — 감사 전 차단 |
| **Roblox Cube 3D (`v0.5`/`cubepart`)** | `Roblox/cube` (`2503.15475`) | Bounding-box 조건부 생성, 서브메시 분할 | **`CUBE3D Research-Only RAIL-MS` (학술·연구 전용)** — **상업 번들링·출하 차단 (BLOCK)** |
| **Step1X-3D / Direct3D-S2** | `stepfun-ai/Step1X-3D` (`2505.07747`), `DreamTechAI/Direct3D-S2` (`2505.17412`) | SD-XL 텍스처 LoRA 전이 / $1024^3$ SSA 희소 SDF | 사용 전 가중치 라이선스 확인 |

---

## 7. 필수 후처리와 자동 거부

모든 AI 3D GLB는 엔진에 들어가기 전 아래 7단계를 통과한다. `pack_npcs.mjs`와 MAGA 린터를 함께 쓴다.

1. **용접과 토폴로지 검사:** 미용접 정점을 합친다. 닫힌 물체와 콜라이더의 비다양체 엣지, 퇴화 삼각형, 음수 행렬식(`det < 0`)을 거부한다. 잎과 천은 의도적으로 열려 있을 수 있다.
2. **경량화와 LOD:** 프로파일 예산을 지킨다. 웹 프롭 500~3,000 tris, 웹 히어로 8,000~25,000 tris, Roblox MeshPart 하드 상한 20,000 tris. `koreauni-gta` 기준 LOD는 3단(`20k / 12k / 4.5k`)이며, 보이는 2단은 UV 경계를 보존하고 그림자 LOD만 무시한다. 얼굴과 손 버텍스 그룹을 보호한다.
3. **UV 패킹:** `xatlas`(`jpcy/xatlas`, MIT)로 겹침 0, `[0,1]` 범위, 패딩을 확보한다. Tripo 미세 패치는 정점 평탄색 블렌딩이나 아틀라스 리베이크로 밉맵 블리딩을 막는다.
4. **머티리얼·드로우콜 상한:** 에셋당 **1~2개**. 압축 텍스처를 쓴 단일 머티리얼이 가장 좋다. 반복 프롭은 인스턴싱한다.
5. **리깅 정규화:** 넓은 A-포즈, 키·원점·전방 정렬, 52본 공용 뼈대 검증, **정점당 최대 4본**(`Limit Total = 4` 후 `Normalize All`). 출하 동작을 모두 재생해 손, 얼굴, 무기, 관절을 확인한다.
6. **압축:** `donmccurdy/glTF-Transform`, `zeux/meshoptimizer`(`EXT_meshopt_compression`), KTX2.
7. **폴백 우선 로딩:** 프로시저럴 메시와 충돌체로 먼저 플레이 가능하게 만들고, 높이와 접지를 맞춘 뒤(`fitAndGroundClone`) AI GLB로 비동기 교체한다.

### v1.4.0 출시 규칙

`maga lint --ship`은 Tripo, Meshy, TRELLIS, Rodin, Hyper3D, OpenModeling 결과물을 포함한 **출하 AI 3D 메시 전체**에 `"postprocessed": true`를 요구한다. 값이 없거나 false이면 **`RAW_AI_MESH_UNPROCESSED` (CRITICAL)**가 발생한다. Hunyuan3D는 라이선스 규칙에 따라 계속 차단된다.

실제로 정제하고 누군가 결과를 확인한 뒤에만 표시한다. 새 프로젝트는 계획만 있는 메시에 `"pending"`을 기록하며(`AI_MESH_POSTPROCESS_PENDING`), 이 값으로는 `--ship`을 통과할 수 없다. 이 값은 선언이므로 삼각형 수, LOD 단계, 테스트 이미지를 함께 남긴다. `fallbackProcedural`이 없는 AI 에셋은 `ASSET_AI_FALLBACK_MISSING`으로 알린다.

명령 순서는 `adapters/tripo-meshy.md`를 참고한다.

---

## 8. 이 근거의 한계

- 게임잼 개발일지와 자발적 게시물은 대표 표본이 아니다.
- 생성 메시를 출하한 상업 AA·AAA 게임의 비율을 알려 주는 믿을 만한 자료는 찾지 못했다.
- **NOT RUN:** 이번 갱신에서 생성기 비교 실행, GLB 분석, GPU 벤치마크는 하지 않았다.
- 웹게임 13개 조사와 상자 비교는 내부 측정이며 이번 조사에서 재현하지 않았다.
