# Reference 08 — Roblox Modern Ecosystem Profile (Verified Dec 2026)

> 근거: 2026-12-26 기준 `create.roblox.com/docs` 및 공식 GitHub 저장소 직접 검증. AI 학습 데이터에 잔존하는 2023~2024년 구버전 오정보를 교정한 최신 표준 프로파일.

---

## 1. 2026년 12월 필수 팩트체크 (구버전 오정보 교정)

| 항목 | 구버전 오정보 | 2026-12 공식 검증 상태 |
|---|---|---|
| **Server Authority** | 베타/예정 | **2026-07-09 정식 출시(Live, Opt-in)** (`Workspace.AuthorityMode = Enum.AuthorityMode.Server`) |
| **Studio MCP** | `Roblox/studio-rust-mcp-server` 설치 | 구 Rust 서버 **2026-04-03 아카이브** → **Studio 내장 MCP(34개 도구)** 공식 표준 |
| **텍스처 최대 해상도** | 1024×1024 하드 캡 | **4096×4096 (4K)** 지원 (Texture Streaming 기반, `<3.5GB` 저사양 모바일은 ≤1K 자동 폴백) |
| **`UnreliableRemoteEvent`** | 900 bytes | **1,000 bytes** 상한 (초과 시 드롭) |
| **DataStore 동일 키 쿨다운** | 6초 쓰기 제한 | **폐지됨** → 키당 **읽기 25 MB/분, 쓰기 4 MB/분** 스루풋 + 경험/서버 이중 예산 |
| **ECS 주력 라이브러리** | Matter | **`Jecs` v1.0.15** 사실상 표준 (`Matter`는 2024-11 이후 2년간 휴면) |
| **Cube 3D 라이선스** | 상업 오픈소스 | **`CUBE3D Research-Only RAIL-MS`** (학술·연구 전용 — 상업 번들링 금지) |

---

## 2. 현대 프로페셔널 오픈소스 스택 & 헤드리스 CI

- **핵심 스택:** `Rokit` (v1.2.0, `rokit.toml`) + **`Rojo` (v7.8.1)** + **`Pesde` (v0.7.6, Wally 호환)** + **`Lune` (v0.11.2 + `rbx-dom`)** + **`Asphalt` (v2.0.2)** + `Selene` / `StyLua` / `luau-lsp` / `Darklua` + (`roblox-ts` v3 선택).
- **런타임 코어:** **`Jecs` (v1.0.15)** (ECS) + **`ProfileStore`** (구 ProfileService 공식 후속, 세션 락킹) + **`Blink` (v0.18.9 / v1.0-pre)** (`buffer` 바이너리 네트워킹 IDL) + **Vide / React Luau + Charm** + **IAS (`InputContext`/`InputAction`/`InputBinding`)**.
- **헤드리스 CI (Linux Runner, Studio 불필요):** `Rokit` → `selene` + `stylua --check` + `luau-lsp` → `lune run tests/` → `asphalt sync` → `blink` → `rojo build -o build.rbxl` → Open Cloud API(`ROBLOX_API_KEY`) Place Publish.
- **내장 Studio MCP (34개 도구):** `execute_luau`(Edit/Client/Server), `start_stop_play`, `character_navigation`, `user_keyboard_input`, `user_mouse_input`, `get_console_output`, `screen_capture`(스크린샷+영상 녹화), `open_cloud_invoke` 등. *(주의: Studio가 라이브 DataStore에 붙으므로 테스트 유니버스 분리 필수.)*

---

## 3. 모바일 메모리 · 에셋 · 리깅 · 연산 최적화 규격

- **클라이언트 메모리 상한:** 2GB RAM 저사양 모바일 OOM(Error 292) 임계치가 ~900MB–1.1GB이므로 **목표 ≤ 600 MB / 스파이크 상한 ≤ 800 MB** 엄수.
- **하드 리밋:** 단일 `MeshPart` **≤ 20,000 tris** (환경 프롭 500~2,500 / 히어로 5,000~10,000 권장), `EditableMesh` ≤ 20,000 tris (동시 ≤8개), `EditableImage` ≤ 1024×1024, Open Cloud Assets API ≤ 20MB.
- **스트리밍 & 충돌:** `Workspace.StreamingEnabled = true`, `StreamOutBehavior = Opportunistic`, 대형 구역을 단일 `Atomic`으로 묶지 말 것. 배경 `MeshPart`는 **`CanCollide = false` + `CollisionFidelity = Box`** + 투명 기본 `Part` 충돌 프록시 분리, `RenderFidelity = Performance`.
- **좌표·리깅:** RH `+Y` Up, `-Z` Forward, **`1 stud = 0.28 m`** (`1 m ≈ 3.5714 studs`). glTF 임포트 시 3D Importer `Scale Unit = Meter` 강제. **정점당 최대 4본(`Limit Total = 4`)**, 본 포함 메시를 Studio 스케일 기즈모로 조절 금지.
- **연산:** 핫 수치/`Vector3`/`buffer` 루프에만 `--!native` + `Parallel Luau (Actor)` (`task.desynchronize()` → `task.synchronize()`) 선별 적용.

---

## 4. 타격감(Server Authority), 수익화, 보안 및 원자 트랜잭션

- **Server Authority & 전투 파이프라인:**
  - `Workspace.AuthorityMode = Enum.AuthorityMode.Server`로 `RunService:BindToSimulation()`, `PredictionMode`, `Rollback`/`Misprediction` 활용.
  - `.Touched` 금지 → 클라이언트 즉시 로컬 VFX/애니/공간 쿼리(`GetPartsInPart`/`BlockCast`) → Blink 패킷 클레임 → 서버 **0.5~1.0초 위치 링버퍼 Lag Compensation** 검증 → 양측 **3~8프레임(50~150ms) Hitstop** + 서버 권위 `LinearVelocity`/`ApplyImpulse` 넉백 + `Stun`/`I-Frame` 플래그.
- **Zero-Trust 보안 & 트랜잭션:**
  - Hyperion이 바이너리를 담당하므로 개발자는 90%+ 리소스를 서버 권위 검증(`typeof`/`NaN`/범위/Blink 스키마/액션당 5~20 req/s 레이트 리미터, 비정상 이동은 즉시 킥 대신 러버밴딩+누적)에 투입.
  - **ProfileStore** 세션 락킹으로 서버 호핑 아이템 복제 차단(재접속 시 ~7초 폴링 UI 대응; 글로벌 리더보드에는 ProfileStore 금지 → `OrderedDataStore`/`MemoryStoreService`).
  - `MarketplaceService.ProcessReceipt`는 At-Least-Once → `UpdateAsync` 내부에서 **`PurchaseId` 중복 체크 + 보상 지급 원자 커밋** 후 `PurchaseGranted` 반환.
- **리텐션 & 수익화 (2025~2026):** 성숙 게임 D1 중앙값 ~10%, **접속 후 30초 이탈**이 최대 병목(튜토리얼 ≤3분). 인게임 70:30 배분, DevEx 일반 **$0.0038/Robux** / 미국 18+ 연령인증 **$0.0054/Robux (+42%)**, **Creator Rewards**(Active Spender 당일 첫 3개 게임 10분+ 플레이 시 5 Robux/일 + Audience Expansion 35%).
