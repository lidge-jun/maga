# Reference 01 — Engine, Renderer & Framework Router (2025–2026)

> 근거: 2026-12-26 기준 브라우저 WebGPU 실측, Poki/CrazyGames/YouTube Playables 포털 규격, 2025~2026 배포 웹게임 트렌드(Vibe Jam 2025/2026·HN·GitHub) 및 네이티브 3대 엔진 공식 문서 교차 검증.

---

## 1. WebGPU 지원 현황과 실전 선택 기준 (2025 → 2026)

- **브라우저 커버리지:** Safari 26(macOS/iOS/iPadOS/visionOS), Chrome(Windows/macOS/Android 12+, Linux 144+ 단계 확대), Firefox(Windows 141+, macOS 145~147+) 모두 기본 탑재에 도달해 **Poki 실시간 기준 WebGPU 지원율 80.9%(호환 모드 포함 87.6%)**, 글로벌 실사용 약 **85~90%** 수준.
- **절대 원칙 — 피처 감지 + WebGL2 폴백:** UA 문자열 분기 금지. `navigator.gpu` + `await navigator.gpu.requestAdapter()` non-null 확인 및 `adapter.features`(`texture-compression-bc`/`astc`/`etc2`)로 분기한다.
- **Three.js `WebGPURenderer`의 실전 현실:**
  - 공식 매뉴얼상 여전히 `experimental`. TSL(Three.js Shading Language)로 WGSL/GLSL 단일 코드베이스를 쓸 수 있고 컴퓨트 셰이더·가상 그림자 맵(Shopify BFCM 스케이트 게임: 데스크톱 0.1ms / 모바일 1ms)에 강력하다.
  - 단, **개별 메시가 많은 장면에서는 WebGL보다 CPU가 1.5~2.4배 느리고**(`Blitzwreck` 실측: iPhone 15 Pro Max 첫 프레임 WebGPU 6.9~13.5초 vs WebGL 0.5~3.3초), WebGL2 폴백 경로는 기존 `WebGLRenderer`와 달라 오브젝트 소실 버그가 발생할 수 있다(Vibe Jam 2026 1위 `Capybara` 사례).
  - **결론:**
    - `InstancedMesh`/`BatchedMesh`/청크 통합 설계 + 데스크톱/차세대 웹 3D → **`threejs-webgpu`**
    - 포털(Poki/CrazyGames) + iOS Safari 최광범위 도달 + 5MB 이하 초고속 진입 → **`threejs-webgl`**

---

## 2. 웹 렌더링 · 게임 프레임워크 비교 (2D / 2.5D / 3D)

| 차원 | 프레임워크 | 렌더링 백엔드 | 최적 용도 | 핵심 주의점 |
|---|---|---|---|---|
| **2D (웹 전용)** | **Phaser 4** (`phaserjs/phaser`, `phaser4` 프로파일) | Beam WebGL + Canvas2D (`SpriteGPULayer`/`TilemapGPULayer`) | 배터리 포함 2D 아케이드·플랫포머·타일맵·Poki ≤5MB | 기본 WebGPU 미채택, 스프라이트 아틀라스 패킹 필수 |
| **2D/2.5D** | **PixiJS v8** (`pixijs/pixijs`) | **WebGPU-first** + WebGL 폴백 | 고밀도 2D VFX, UI, 커스텀 ECS/2.5D 아이소메트릭 | 물리·오디오·씬 별도 조합 필요 |
| **2D/경량 3D (포털 엔진)** | **Defold** (`defold` 프로파일) | WebGL2 / Vulkan / Metal | 1~2MB 초경량 HTML5 포털(Poki/CrazyGames) + 모바일/Switch | 고급 3D PBR 제한, Lua 기반(Teal 권장) |
| **미니앱 (2D/3D)** | **Cocos Creator 3.8+** (`cocos-creator` 프로파일) | WebGL2 / Vulkan / Metal | 위챗·틱톡·라인·카카오·텔레그램 미니앱(메인 ≤4MB) | 원격 Asset Bundle 분리·WebView RAM(≤300MB) 관리 필수 |
| **스토리 / 비주얼 노벨** | **Ren'Py 8** (`renpy` 프로파일) | OpenGL ES / ANGLE / WebGL | 비주얼 노벨·추리·인터랙티브 픽션(100% `.rpy` 텍스트) | 실시간 액션·물리 부적합, `default` 변수 규율 필수 |
| **3D (저수준)** | **Three.js** (`WebGPURenderer` + TSL / `WebGLRenderer`) | WebGPU + WebGL2 | AI 에이전트 코드 생성, 경량 포털(빈 151KB / Brotli 122KB), 커스텀 오픈월드 | 에디터·물리·UI 직접 조립(규율 없으면 '2개월 차 프로토타입 벽') |
| **3D (React)** | **React Three Fiber (R3F v9/v10)** | Three.js 선언적 래퍼 (v10 베타 WebGPU 기본) | 3D + 리치 HUD/에디터 통합 | 핫 루프에서 React re-render 유발 시 GC 스파이크 → `useFrame`+Zustand/ECS 격리 필수 |
| **3D (엔진형)** | **Babylon.js 8/9** | WebGPU + WebGL2, Frame Graph, Havok 물리/Inspector 내장 | 올인원 TS 엔진, *Shell Shockers* / *Bloxd.io*급 대규모 웹작 | Three.js 대비 코어 번들이 무겁고 의견이 강한 구조 |
| **3D (웹 에디터)** | **PlayCanvas 2** (Editor MIT 오픈소스) | WebGPU + WebGL2, 3DGS/4DGS, 클러스터 라이팅 | 포털 최상위 모바일 3D(*Venge.io*, *Sword Masters*), 스플랫 게임 | 코드-퍼스트 AI 에이전트 파이프라인에서는 에디터 종속 분리 필요 |

---

## 3. 웹 vs 포털/미니앱/스토리 vs 네이티브 3대 엔진 + UGC 플랫폼 비교

| 항목 | Three.js / Phaser 4 (Web) | Defold / Cocos Creator | Ren'Py 8 | Godot 4 (4.4–4.6+) | Unity 6 (6.6+) | Unreal 5 (5.5–5.9+) | Roblox vs UEFN (UGC) |
|---|---|---|---|---|---|---|---|
| **초기 웹 용량** | 빈 151KB / 출시 **1.0~1.5MB** (Poki ≤5MB) | Defold **1~2MB** / Cocos 메인 **≤4MB** | Steam/모바일 주력 (웹 지원) | 엔진 Brotli 7.1MB / 중앙값 31.4MB | 최소 11MB / 중앙값 20.4~31.8MB | 50~568MB (5.9 실험적 웹 타깃) | 앱 내 스트리밍 (Roblox RAM ≤600~800MB / UEFN 100k 메모리 캡) |
| **라이선스** | **MIT** | Defold 무료(소스 공개) / Cocos 무료 | **MIT** (로열티 0%) | **MIT** (로열티 0%) | 시트/매출 티어 (런타임 수수료 철회) | $1M 초과분 **5% 로열티** | Roblox 30%+DevEx / UEFN 크리에이터 페이아웃 |
| **AI 에이전트·CI** | **최상** (TS/Vite/Playwright) | **상** (Defold `bob.jar` / Cocos TS) | **최상** (100% `.rpy` 텍스트 + `renpy lint`) | **상** (`--headless`, `.tscn`, GdUnit4) | **중상** (Unity CLI 1.0, Unity-MCP) | **하** (무거운 C++/바이너리) | Roblox **최상**(Rojo+Lune+MCP 34툴) / UEFN **하**(닫힌 CLI) |
| **치명적 제약** | 1인 장기 구조 붕괴, 모바일 VRAM 300MB | Defold 고급 3D 한계 / Cocos 미니앱 4MB | 액션·물리 불가 | C# 웹 불가, 웹 번들 큼 | iOS Safari 웹 OOM 심각 | 1인/웹 부적합, 발열/용량 | 플랫폼 락인 (Roblox 20k tri / UEFN C++·HTTP 불가) |

---

## 4. 포털 배포 및 웹→Steam 전환 실측 기준

- **초기 용량 = 전환율:** Poki 수석 엔지니어 실측 기준 **+1MB마다 플레이어 2~3% 이탈**, 로딩 10초 초과 시 급이탈. *Cannon Clash*는 로딩 15초+→4초 미만 단축 시 전환율이 **<50% → 81%**로 급등.
- **포털별 기준:**
  - **Poki:** 초기 **≤5MB(전체 ≤8MB)** 권장, 데스크톱·모바일·태블릿+세로 모드 필수, 외부 요청 기본 차단.
  - **CrazyGames:** 초기 ≤50MB(모바일 홈 ≤20MB), 총 ≤250MB/1,500파일, 4GB 크롬북 필수, Unity iOS 기본 비활성.
- **웹 데모 → Steam 위시리스트 전환 (100플레이당):** itch.io 약 **9.5개** vs CrazyGames 약 **0.13개** (유저 목적 차이).
- **바이럴 수익 현실:** 링크 바이럴 게임(`FULL SEND` 등)은 광고 매출의 **98%가 초반 화제 기간**에 집중되므로, 장기 수익화를 위해서는 `WenWare`(유료 플랜)나 포털 재플레이·Roblox 리텐션 루프 설계가 필수다.
