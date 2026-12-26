# Edge-Case & Game-Breaking Safety Checklist

모든 OpenGame 프로젝트는 릴리스 전 아래 8대 엣지케이스 가드레일을 구현하고 `opengame.json`의 `safetyGuards`에 검증 상태를 기록해야 합니다.

- [ ] **1. OOB / 벽 뚫기 / 무한 낙하 (`kill_plane`, `boundary_wall`, `unstuck_rescue`)**
  - Fixed Timestep (`1/60s`, `maxSubsteps <= 5`) + 고속 이동체 선택적 CCD 적용
  - 4면 비가시 경계벽 및 지형 아래 낙하 임계면(`killPlaneY`)에서 마지막 안전 지면(`+0.3m`) 자동 구조(`stats.rescued == 0` 불변식)
  - 3초 이상 낙하·진동·끼임 감지 시 자동/메뉴 Unstuck 복구
- [ ] **2. 핵심 NPC 살해/적대/방해**
  - `essential: true` 불사 설정, 또는 `fallbackProxy`(시체 쪽지/단말기/대리 NPC), 또는 `failForwardQuests` 대체 루트 중 최소 1개 보장
- [ ] **3. 시퀀스 브레이킹 (`stateBasedTracking`)**
  - 이벤트 순서 트리거 대신 상태 기반 추적(이미 조건 충족 시 즉시 완료/반응 분기)
- [ ] **4. 소프트락 (진행 불가)**
  - 필수 퀘스트 아이템 `non_droppable / non_sellable` 및 분실 시 Lost & Found 복구
  - `opengame_lint.py`로 Quest DAG 도달성·사이클·막다른 노드 0건 통과
- [ ] **5. 물리 버그 / 차량·오브젝트 끼임**
  - 최대 속도/임펄스 클램프, 차량 전복 복구(Flip), 보행 통로 최소 폭 및 머리 위 여유 높이 검증
- [ ] **6. 경제 악용 / 아이템 복제 (`Transaction Lock`)**
  - 인벤토리 차감 커밋 → 월드 생성 → 저장 허용 원자 순서 준수
  - Roblox 타깃: `ProfileStore` 세션 락킹 + `ProcessReceipt` `PurchaseId` 멱등 `UpdateAsync` 커밋
- [ ] **7. 연타 / 동시 입력 / 일시정지 꼼수 (`input_debounce`)**
  - FSM 전이 가드 + Input Buffer + Pause 시 시뮬레이션 틱 완전 동결
- [ ] **8. 세이브/로드 손상 (`save_atomicity`)**
  - 임시 파일 쓰기 → 플러시 → 원자적 스왑(`rename`) + `schemaVersion` 마이그레이션 + 로드 시 불변식 검증
- [ ] **타깃별 추가 가드**
  - WebGPU: `webgl2_fallback_tested`, `pso_prewarm`, `zero_gc_hot_loop`
  - WebGL: `ios_vram_guard` (≤300MB), `webaudio_resume_on_gesture`
  - Roblox: `server_authority` (`Workspace.AuthorityMode = Server`), `datastore_session_lock`, `process_receipt_idempotency`, `remote_rate_limit`, `streaming_enabled`
