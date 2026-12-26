# Reference 02 — Three-OS (Windows · macOS · Linux) & WebGPU Optimization

> 근거: `koreauni-gta` 실전 장애 해결 기록(P2/P3/P4 데브로그), 2025~2026 WebGPU 게임 11종 셰이더 스터터 측정, Dawn/wgpu/Metal/Vulkan 공식 패턴.

---

## 1. 셰이더 컴파일 및 PSO 스터터 완화 (3대 OS 비교)

DX12·Vulkan·Metal(및 WebGPU의 Dawn/wgpu/WebKit)은 **PSO(Pipeline State Object)** 단위로 드라이버가 기계어를 컴파일한다. WebGPU 웹게임 11개 실측에서 첫 실행 정지는 **1.8~110초(중앙값 6.7초)**에 달했다.

| OS | 네이티브 API 정석 | 웹(WebGPU) 정석 | 주요 함정 |
|---|---|---|---|
| **Windows** | DX12 PSO Library + `D3DSCache` | `createRenderPipelineAsync()` / `createComputePipelineAsync()` | 드라이버 업데이트 시 캐시 무효화, 셰이더 변형 폭발 |
| **macOS** | Metal `MTLBinaryArchive` 사전 트레이싱 (MoltenVK 오버헤드 회피) | 로딩 커튼 뒤 주요 재질 사전 워밍업 (`compileAsync`) | macOS 시크릿 창도 셰이더 별도 캐시 → 콜드 스타트 재현 불가; iPhone `compileAsync` 93초 이슈(`three.js #35932`) |
| **Linux** | Vulkan + `VK_EXT_graphics_pipeline_library`(GPL) + Mesa RADV + Steam Fossilize | 드라이버 파편화(RADV/ANV/NVK/Wayland) 대응 → **WebGL2 폴백 + 변형 최소화** | 드라이버 블록리스트로 `requestAdapter()`가 `null` 반환 가능 |

### `koreauni-gta` 실전 검증 예산 (WebGPU/TSL)
- **프레임당 첫 드로우/셰이더 예산:** `FIRST_DRAWS_MS = 3.5ms` (로딩 커튼 뒤 `16~50ms`), 프레임당 신규 파이프라인 제출 `2개`, 드라이버 동시 컴파일 큐 `12개` 상한, 지면/벽 우선순위 선점.
- **언로드 캐시 유지:** 청크가 언로드되어도 재질 수명 동안 셰이더 소스·파이프라인 캐시를 유지해 재진입 시 재컴파일 0건.
- **배칭 효과 (`Slice Tilt` 실측):** `InstancedMesh` ~140개를 `BatchedMesh`로 묶고 병렬 사전 컴파일해 첫 실행 스터터를 **35~39초 → 5~7초**로 단축.
- **주의:** `compileAsync()` 시점의 출력 색공간이 실제 렌더 타깃과 다르면 첫 프레임에 전량 재컴파일된다.

---

## 2. 텍스처 · 지오메트리 압축 (VRAM & 디코드 속도)

- **WebP vs KTX2(Basis Universal):** WebP는 다운로드 크기만 줄이고 GPU VRAM은 줄이지 못한다.
  - 실측: 8K WebP = **VRAM 341MB**, 2K WebP = 다운로드 0.45MB / **VRAM 21MB**, **2K KTX2 = 다운로드 0.79MB / VRAM 2.7MB**.
  - **타깃 트랜스코딩:** Windows/Linux 데스크톱 → **BC7** (`texture-compression-bc`), macOS/iOS Apple Silicon → **ASTC 4x4/6x6** (`texture-compression-astc`), 저사양/Android → **ETC2** (`texture-compression-etc2`).
  - 노멀·러프니스 맵은 linear **UASTC**, 알베도는 **ETC1S** 권장. Web Worker에서 `basis_universal` 트랜스코딩 후 `createImageBitmap` → 업로드 직후 `ImageBitmap.close()`.
- **Meshopt vs Draco:**
  - Discourse 실측: 대형 모델 기준 **Meshopt 27MB / 디코드 88ms vs Draco 23MB / 452ms** (타 벤치마크: Meshopt 10.1ms vs Draco 148.8ms).
  - **실전 기본값은 `EXT_meshopt_compression`** (특히 애니메이션/스킨드 메시). `koreauni-gta` 교훈대로 z-fighting 방지를 위해 **POSITION 비트와 삼각형 순서는 절대 변경하지 않고** 16-bit 법선 양자화 + 사전 gzip/Brotli(`DecompressionStream('gzip')` + `MeshoptDecoder.useWorkers(2)`)를 결합한다.

---

## 3. 드로우콜 · 청크 스트리밍 · 메모리 상한

- **드로우콜 & 인스턴싱:** Mac Chrome에서 개별 메시 240개 = **+975MB** vs `InstancedMesh` 1개 = **+8MB** (`Claude of Tanks` 실측). 단, 1,421콜→25콜 통병합은 프러스텀 컬링을 무력화하므로 **공간 청크 분할(3m~8m 소형 / 128m 오픈월드)** 이 정석.
- **원자적 청크 스왑 (`koreauni-gta` `Arrival` 패턴):**
  - 128m 청크를 웹 워커 풀(3개)이 속도 기반 `1.6초 / 최대 36m` 선행 예측 생성.
  - 프레임당 GPU 버퍼 업로드 상한 **`4MB/프레임`**, 업로드 완료 후 CPU 측 `BufferAttribute` 배열 즉시 해제(`spare()`)로 JS 힙을 **3.3GB → 1.5GB** 절감.
  - 지면/벽 버퍼 + 텍스처 + 충돌체 + 셰이더 리허설이 모두 끝날 때까지 기존 청크를 유지해 **공중 부양 간판/창문 0건**.
- **메모리 · 모바일 Safari · WASM Memory64:**
  - WebAssembly 3.0 `Memory64`(Chrome 133+, Firefox 134+)가 이론상 16GB까지 확장되었으나, 크로스 브라우저 안전 예산은 **웹 힙 ≤ 512MB~1GB**.
  - **iOS Safari 함정:** 약 **~300MB GPU 메모리**에서 `webglcontextlost` 없이 탭 강제 종료(`WebKit #300782`). 발열 iPhone에서 MSAA는 프레임당 ~10ms 소모 → **FXAA + `pixelRatio` 1.5~1.8 상한**.
  - **HTTPS 실기기 계측 필수:** 로컬 `http://`에서는 iOS Safari JIT가 꺼져 Rapier 물리가 **75~87배 느려진다**.
  - **macOS Apple Silicon 통합 메모리:** CPU·GPU 풀이 공유되므로 8GB/16GB 맥북에서는 RAM 압박이 곧 GPU 스와핑으로 직결된다.

---

## 4. 데스크톱 패키징: Electron vs Tauri v2 vs 네이티브

| 방식 | 번들 크기 | 3대 OS WebGPU 일관성 | Steam/스토어 유의점 |
|---|---|---|---|
| **Electron** | ~80~150MB+ | **최상** (Chromium/Dawn/Memory64 버전 100% 핀 고정) | 3D WebGPU 게임 Linux 포함 3대 OS 배포 시 최안전(단, Steam 오버레이 기본 미작동 주의) |
| **Tauri v2** | 수 MB~10MB대 | **불안정** (Win WebView2 / macOS WKWebView / Linux **WebKitGTK WebGPU 미성숙**) | 2D·에디터·UI 툴에 적합. Linux 3D WebGPU 게임에는 비권장 |
| **네이티브 (Godot 4 / wgpu Rust)** | 15~50MB | 네이티브 DX12/Metal/Vulkan 직결 | 웹은 Three.js, Steam은 `wgpu`로 코어 분리 배포 사례(*Loot Hole*) 존재 |
