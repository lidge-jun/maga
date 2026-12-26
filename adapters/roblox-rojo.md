# Adapter: Roblox Modern Toolchain (Rojo + Pesde + Lune + Studio MCP)

> 목적: OpenGame의 엔진 중립 IR(`world-spec.json`, `asset-manifest.json`, `quest-graph.json`)을 **2026년 최신 Roblox 프로페셔널 오픈소스 스택**과 **Server Authority + 내장 Studio MCP(34개 도구)** 로 컴파일·동기화·자동 QA한다.

---

## 1. 표준 오픈소스 툴체인 (Git / Headless CI)

| 계층 | 도구 | 역할 |
|---|---|---|
| 툴체인 고정 | **Rokit** (`rokit.toml`) | `rojo`, `lune`, `selene`, `stylua`, `asphalt`, `blink` 버전 고정 |
| 프로젝트 동기화 | **Rojo v7.8.1+** | 로컬 파일시스템 ↔ Studio 동기화 및 헤드리스 `rojo build -o build.rbxl` |
| 패키지 매니저 | **Pesde v0.7.6+** (Wally 호환) | Luau / Lune / Roblox 멀티 타깃 의존성 관리 |
| 헤드리스 런타임 | **Lune v0.11.2+** (`@lune/roblox` / `rbx-dom`) | Studio 없이 `.rbxl`/`.rbxm` 파싱·조립 및 Jest-Luau 테스트 실행 |
| 에셋-as-코드 | **Asphalt v2.0.2+** | 로컬 에셋 업로드, SVG→PNG/알파 블리딩, `rbxassetid://` 코드젠 |
| 정적 분석 | **Selene** + **StyLua** + **luau-lsp** | 린트·포맷·타입체크 (`--!strict`) |
| TS 공유 로직 | **roblox-ts v3+** (선택) | TypeScript 코어 로직을 WebGPU와 Roblox Luau로 동시 타깃 |
| 코어 런타임 | **Jecs v1.0.15+** (ECS), **ProfileStore** (세션 락킹), **Blink** (버퍼 네트워킹), **Vide / React Luau + Charm** | 고성능 멀티플레이 표준 (`Matter`는 2024-11 이후 휴면이므로 신규 채택 금지) |

## 2. IR → Roblox 컴파일 규칙

1. **단위 변환:** OpenGame 표준 `1m` → Roblox `3.5714 studs` (`1 stud = 0.28m`). glTF 임포트 시 3D Importer `Scale Unit = Meter` 강제.
2. **에셋 하드 게이트:** 단일 `MeshPart <= 20,000 tris`, 정점당 `<= 4본`, 배경 `MeshPart`는 `CanCollide = false` + `CollisionFidelity = Box` 프록시 분리, `RenderFidelity = Performance`.
3. **스트리밍 & 메모리:** `Workspace.StreamingEnabled = true`, `StreamOutBehavior = Opportunistic`, 대형 구역을 단일 `Atomic` 모델로 묶지 않고 구역별 분할하여 2GB 모바일 클라이언트 RAM **600MB 목표 / 800MB 상한** 준수.
4. **네트워크 & 보안:**
   - `Workspace.AuthorityMode = Enum.AuthorityMode.Server` (2026-07-09 정식 출시) + `Input Action System (IAS)` 적용.
   - `Blink` IDL에서 `UnreliableRemoteEvent` 페이로드 `<= 1,000 bytes` 정적 검증, 액션당 `5~20 req/s` 레이트 리미터.
   - `ProfileStore` 세션 락킹 + `MarketplaceService.ProcessReceipt`의 `UpdateAsync` 멱등 `PurchaseId` 커밋. (글로벌 리더보드는 ProfileStore 금지 → `OrderedDataStore` / `MemoryStoreService` 샤딩).
5. **연산 가속:** 핫 수치 루프·`Vector3`·`buffer` 연산에만 `--!native` + `Parallel Luau (Actor)` (`task.desynchronize()` → `task.synchronize()`) 선별 적용.

## 3. 자동 QA: Headless CI + Studio 내장 MCP (34개 도구)

- **주의:** 구 `Roblox/studio-rust-mcp-server`는 2026-04-03 아카이브됨. 반드시 **Studio 내장 MCP 서버** (`Assistant → Manage MCP Servers → Enable`, `stdio`)를 사용한다.
- **자동 QA 시퀀스:**
  1. CI (Linux Runner): `selene` → `stylua --check` → `luau-lsp analyze` → `lune run tests/` → `rojo build`
  2. Studio MCP 라이브 QA: `list_roblox_studios` → `start_stop_play` → `character_navigation` / `user_keyboard_input` / `user_mouse_input` → `get_console_output` (에러 0건 & 클라이언트 RAM `<= 800MB`) → `screen_capture` (스크린샷/영상 검증)
- **Cube 3D 법적 경계:** `Roblox/cube` 가중치는 `RAIL-MS` 연구 전용이므로 키트 번들링 금지; 필요 시 Studio MCP `generate_mesh` / `GenerateModelAsync` API 호출 경유로만 검토.
