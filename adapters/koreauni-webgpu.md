# Adapter: KoreaUni-GTA WebGPU/TSL Production Runtime Guardrails

> 목적: 공개 프로젝트 [`koreauni-gta`](https://github.com/lidge-jun/koreauni-gta)에서 실전 장애(300~500ms 스터터, 3.4GB 힙 팽창, Windows 1,027ms 롱태스크, 공중 간판, WebGPU varying 한도 초과)를 해결하며 확립한 **Three.js WebGPU + TSL + Rapier3D + Rust/WASM** 운영 패턴을 OpenGame 웹 타깃 표준 어댑터로 이식한다.

---

## 1. 6단계 틱 / 5단계 프레임 루프 계약

- **Fixed Timestep (`FIXED_DT = 1/60`, `MAX_SUBSTEPS = 5`):**
  - 6단계 틱: `input → script → control → sim → physics → resolve`
  - 5단계 프레임: `camera → stream → animate → ui → render`
- **오디오/게임 RNG 분리:** 오디오 랜덤 피치 생성기를 시뮬레이션 RNG와 분리해 사운드 유무와 무관한 결정론 보장.

## 2. 시간·바이트 예산 및 원자적 청크 스왑 (`Arrival`)

- **셰이더 컴파일 분할 (`compile.ts` 패턴):**
  - 프레임당 첫 드로우 예산 `FIRST_DRAWS_MS = 3.5ms` (로딩 커튼 뒤 `16~50ms`), 프레임당 신규 파이프라인 제출 `2개`, 드라이버 동시 컴파일 큐 `12개` 제한, 지면/벽 우선순위 선점.
  - 언로드 청크의 셰이더 파이프라인 캐시는 재질 수명 동안 유지(재진입 재컴파일 방지).
- **버퍼 업로드 & 힙 회수 (`send.ts` 패턴):**
  - `128m` 청크를 웹 워커 풀(3개)이 속도 기반 `1.6초 / 최대 36m` 선행 예측 생성.
  - 프레임당 GPU 업로드 `4MB/프레임` 상한, 업로드 직후 CPU 측 `BufferAttribute` 배열 해제(`spare()`)로 JS 힙 절반 절감.
  - `createImageBitmap` 오프스레드 디코딩 후 업로드 직후 `ImageBitmap.close()`.
- **원자적 전환 (`Arrival`):** 지면/벽 버퍼 + 텍스처 + 물리 콜라이더 + 셰이더 리허설이 모두 완료될 때까지 기존 청크를 유지하고 한 프레임에 스왑(간판/창문 공중 부양 0건).

## 3. 기하·물리·압축 실전 규칙

- **Meshopt 안전 압축:** `EXT_meshopt_compression` + 16-bit 법선 양자화 적용 시 **z-fighting 및 셰이딩 변화를 막기 위해 `POSITION` 비트와 삼각형 순서는 절대 변경하지 않음**.
- **지형 대각선 일치 & `castSure`:** 4m `TerrainGrid`의 `(x0,z1)-(x1,z0)` 대각선 분할을 Rapier `heightfield`(`FIX_INTERNAL_EDGES`)와 수학적으로 일치시키고, 레이캐스트 누락 시 `(+1.1cm, +0.7cm)` 미세 오프셋 재시도.
- **Rapier 0.21 소프트바디 훅 우회:** 사용하지 않는 소프트바디 콜라이더 전체 순회 훅을 비활성화해 스텝 비용 절감.
- **군중 & WebGPU Varying 예산:** 원거리 군중은 포즈 텍스처(`DataTexture` / VAT) + 1드로우콜 인스턴싱, 카메라 `28m` 이내(`31m` 강등 히스테리시스)만 리깅 3D NPC 승격. WebGPU 정점 출력(varying) 한도 초과 방지를 위해 손상/상태 비트는 기존 varying의 미사용 채널에 패킹.

## 4. Playwright CDP 자동 QA 하네스

- `?test=1&seed=<seed>` 결정론 URL 파라미터 + `window.__GAME_DIAGNOSTICS__` 훅으로 헤드리스 자동 주행·전투·좌표 감사.
- macOS/Linux에서 `page.screenshot()`의 DPR 리셋 함정과 셸 `nice` 우선순위 왜곡을 피하기 위해 **CDP 직접 캡처**와 정상 우선순위 실행을 사용.
- iOS Safari 실기기 성능 측정은 반드시 **`https://`** 에서 수행(`http://`에서는 JIT 비활성화로 Rapier가 75~87배 저하됨).

## 5. `koreauni-gta` 27회 배포 포스트모템 — 재발 방지 필수 체크리스트

실제 안암/고려대 3D 오픈월드 제작 과정에서 드러난 5대 구조적 결함과 OpenGame v1.1 대응 규약:

1. **SK 미래관 3.28m 수직 절벽 사고 (`9b7ecb9b`):** 중앙광장 지형을 5.85m→2.20m로 낮추면서 인접 랜드마크(`sk_future.ts:8` 원점 Y=6.7m)를 재감사하지 않아 4/5 광장 접근로가 로비 밑(y=2.8m)으로 빠짐. 후속 패치가 생성기(`sk_future.mjs`)를 고치지 않고 `"Do not edit"` 생성파일을 수동 수정했으며, 테스트가 도로가 아닌 투명 발판 위에서 시작해 절벽을 놓침.
   - **규약:** 지형 변경 시 반경 15m 랜드마크 전원 재감사, 모든 문은 **외부 도로 ≥8m 출발** 실 컨트롤러 왕복 검증, 생성 파일 수동 수정 금지(`PATCH_GENERATED_FILE_HAND_EDIT`, `WORLD_VERTICAL_DATUM_MISMATCH`, `COLLISION_SEAM_UNVERIFIED`).
2. **공개 미러 상가 실측 누락 & 끼임 은폐:** 공개 미러에 `assets-src/city/shops`(6개 실측 파일)가 빠져 원격 12개 프롭 배치가 더미 1건으로 통과했고, `full_traversal_audit.test.ts`가 P0 151/P1 10,278건을 찾고도 `> 0`을 assert해 통과. `ground()`(0.5m) vs `stepUp`(0.35m) 불일치, 80개 장소 중 61개 콜라이더 부재.
   - **규약:** `dataCompleteness == "full-bundle"` 미충족 시 `NOT RUN` 머지 차단(`SOAK_MIRROR_INCOMPLETE`), P0=0 및 자동구조=결함(`TRAVERSAL_STUCK_FOUND`), "main에서도 원래 실패" 면죄부 금지.
3. **자율 개선의 프롭 스팸화:** SK 회귀 이후 347개 비머지 커밋 중 73건이 장식/프롭, `src/physics`는 7건뿐(96 GLB 중 32개 미사용, `sourceUrl: null` 96/96). 유휴 워커·GPU 가동을 위해 프롭 레인을 투입한 결과.
   - **규약:** `design/patch-spec.json` 단일 패치 유형 + P0/P1 열림 시 `CONTENT`/신규 장식 잠금(`PATCH_SPRAWL_BLOCKED`), 실존 장소 `sourceGrade` 필수(`WORLD_PROP_UNSOURCED`). 스토리·미션 확장은 결함 정리 후 허용.
4. **달리기 모션 어색함 (`hero_locomotion` 16/16 통과에도 잔존):** 구 2.4m 클립 상수가 3.42m 클립에 남아 보폭 3.98m 고정·체공 68%·골반 상하동 15.9cm·좌우 절뚝임(무릎 29~35° 차)·다리/발소리/카메라 3개 클럭 비동기(2.59 vs 2.31Hz).
   - **규약:** 거리 기반 단일 위상 클럭 + 속도 연동 보폭 + `qa/character-metrics.json`(`GAIT_METRIC_OUT_OF_RANGE`) + 8프레임 컨택트 시트 사람 승인.
5. **캐릭터 얼굴 깨짐:** NPC 매니페스트가 근거리에도 얼굴 보호 없이 데시메이션된 `.lod1.glb`를 단독 출하(`npc_cast.ts:262-274`), 구모델 기준 깜빡임 UV 하드코딩(`hero_look.ts:25`), `surface.ts` 피부 셰이딩 미배선(`m.skin`), 얼굴 UV 0.61%(~9 texels/cm).
   - **규약:** 근거리 LOD0 강제 + 데시메이션 얼굴 보호 + 눈/눈꺼풀 분리 + `faceUvTexelsPerCm >= 12` + `skinShaderWired: true` + `computeVertexNormalsOnFace: false` + 8×2×5 포트레이트 시트 사람 승인(`FACE_QUALITY_DEFECT`, `HUMAN_VISUAL_SIGN_OFF_PENDING`).
6. **도시 파사드 우회·무그림자 프롭·재질 분기 & GTAO 무효 파라미터:** `shop_facades.ts`가 `planBuilding`을 우회해 차양 338/401개 오부착·창 난간 중앙값 0.95m 이탈·옥상물 205/560개(최대 5.01m) 부양, 프롭 12배치 237곳 전부 `castShadow=false`, `src/places` 독립 재질 253곳, 원경 색 점프(`dE 6~36`), 랜드마크 60m 내 97~120개 과밀, `pipeline.ts:99` `GTAO.distanceExponent=1.4`(Three.js 0.188에서 폐기된 무효 파라미터).
   - **규약:** 모든 부착물은 `planBuilding` 앵커만 사용(`<= 0.05m`), 고정 프롭(`>= 0.5m`) 그림자/접촉 AO 필수, 공용 재질 포트 단일화, 랜드마크 시선축/과밀 상한(`CITY_FACADE_OR_SHADOW_DEFECT`), Three.js 0.188 `CityGenerator.js`/`StreetTreeGenerator` 패턴 활용.
7. **스토리 결과 단절 & 무음 리듬 미션:** 404개 선택지 중 67.1%가 지속 변화 없음, 196개 플래그 중 78개 미읽기·80개 자기 영수증만 읽기(타 미션 연계 3건), 단골 9명/스케줄 풀 4명, 51개 `way-*` 근접 자동 시작 + 동시 마커 상한 없음, 34개 리듬 미션에 가청 비트 없음, 한국어 자막 146줄 폭 초과.
   - **규약:** `QUEST_FLAG_UNREAD` 차단, 8~12명 단골 3슬롯 일정·인물별 호감도, 동시 마커 `<= 3`, 리듬 미션 가청 비트 필수, 한국어 자막 16자/2줄/12자/초.
8. **카메라·탑승·HUD 불일치:** `camera.ts:195-196` 다음 줄 `min()`이 줌인 스무딩 취소, 탑승 시 영웅 0.55초 블렌드 vs 카메라 즉시 스냅, 후진 강제 전방 정렬, 프리플레이 탑승 속도 체크 및 막힌 하차 피드백 부재, HUD `/130학점` vs 실제 졸업 `100학점`.
   - **규약:** 줌인 감쇠 보존, 승하차 카메라-캐릭터 블렌드 동기화, 후진 역정렬 비활성화, HUD 목표치 단일 상수 참조.
9. **리포트 위조 및 스타터 스모크 깨짐 방지:** 누락 숫자가 0으로 통과되는 허점과 `playwright` 미설치 실행 불가 문제 해결을 위해 npm 0-의존성 Node CDP `opengame verify` + `buildContentSha256`·PNG 해시 바인딩 + `QA_REPORT_INCOMPLETE/UNBOUND/STALE/EVIDENCE_MISMATCH`를 적용.
