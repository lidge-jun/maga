# Adapter: Native Engines (Godot 4 / Unity 6 / Unreal Engine 5)

> 목적: OpenGame의 설계 IR(`world-spec.json`, `asset-manifest.json`, `quest-graph.json`)을 네이티브 3대 엔진으로 내보낼 때 발생하는 **좌표계 변환, 3대 OS PSO/텍스처 최적화, 헤드리스 CI/MCP 자동 QA** 차이를 단일 어댑터 명세로 표준화한다.

---

## 1. 좌표계 변환 경계 (Canonical IR = glTF 2.0 RH `+Y` Up, `1m`)

| 타깃 엔진 | 손잡이 / 축 / 단위 | 임포트 변환 체크포인트 |
|---|---|---|
| **Godot 4 (4.4–4.6+)** | RH, `+Y` Up, `-Z` Forward, `1m`, CCW | Three.js와 동일. glTF 2.0 직통 호환 최상. |
| **Unity 6 (6.6+)** | **LH**, `+Y` Up, `+Z` Forward, `1m`, **CW** | `glTFast` 임포터로 X-미러링·와인딩 변환 일원화. 음수 스케일(`det < 0`) 잔존 금지. |
| **Unreal 5 (5.5–5.9+)** | **LH**, **`+Z` Up**, **`+X` Forward**, **`1cm`**, **CW** | Interchange/glTF 임포트에서 `×100` 스케일 및 축 매핑 1회 고정. 물리 중력/속도 단위 cm 혼선 방지. |

## 2. 3대 OS 최적화 규칙 (Windows · macOS · Linux)

- **PSO 스터터 차단:**
  - Windows DX12: PSO Library + `D3DSCache` 사전 워밍업
  - macOS Metal: `MTLBinaryArchive` 사전 트레이싱 번들링 (MoltenVK 번역 오버헤드 회피)
  - Linux Vulkan: `VK_EXT_graphics_pipeline_library` (GPL) + Steam Fossilize 호환, 셰이더 변형 수 억제
- **텍스처 포맷:** 원본 PNG/JPEG 런타임 디코딩 금지 → **KTX2 / 엔진 네이티브 VRAM 압축** (`Windows/Linux: BC7`, `macOS/iOS Apple Silicon: ASTC 4x4/6x6`, `저사양/Android: ETC2`).

## 3. 헤드리스 CLI · MCP · 자동 QA 연결

| 엔진 | 헤드리스 CLI / 빌드 | AI 에이전트 MCP 브리지 | 자동 QA 러너 |
|---|---|---|---|
| **Godot 4** | `godot --headless --path .` (Docker 극경량, 텍스트 `.tscn`/`.tres`) | `IvanMurzak/Godot-MCP` | **GdUnit4** (MIT, GitHub Action) / **GUT** |
| **Unity 6** | **Unity CLI 1.0 GA** + Headless Editor (`-runTests`, 컨테이너 플로팅 라이선스 확인) | `CoplayDev/unity-mcp` (50+ 툴) / `IvanMurzak/Unity-MCP` | **Unity Test Framework (UTF)** EditMode/PlayMode + `AltTester` |
| **Unreal 5** | `UnrealEditor-Cmd` 커맨드릿 + PSO Precaching | `Unreal MCP` / `IvanMurzak/Unreal-MCP` | **Unreal Automation System** + **Gauntlet** |

## 4. 공통 텔레메트리·테스트 계약 (OpenGame Testing Protocol)

`GameFactory-3A`(`GetStateSnapshot` / `ApplyTestState`)와 `threejs-game-skills`(`__GAME_DIAGNOSTICS__` / `seed()`)를 통합한 최소 4개 계약을 각 엔진 어댑터가 구현한다:
1. `setSeed(seed: number)` — 결정론적 난수 시드 고정
2. `getStateSnapshot()` — 플레이어 좌표, 활성 퀘스트, Facts DB, 인벤토리, `rescued` 카운트, FPS/RAM 반환
3. `applyTestState(patch)` — 특정 퀘스트/존/아이템 상태로 즉시 점프
4. `stepInputs(plan)` — 결정론적 입력 시퀀스 주입 및 불변식(OOB, 소프트락, 복제) 검증
