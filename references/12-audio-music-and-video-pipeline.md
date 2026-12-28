# Reference 12 — Audio, Music (BGM/SFX), Voice (TTS) & Video/Cutscene Pipeline

> **지침서 핵심 원칙 — 버전·도구 고정 금지 & 실행 시점 최신 모델 검색:**  
> AI 오디오·TTS·음악·이미지·영상 모델은 빠르게 바뀌므로 **특정 구버전 모델명이나 실행 경로(웹/API/로컬/CLI)를 고정하지 않습니다.**  
> 아래는 카테고리별 대표 계열 예시일 뿐이며, 새 프로젝트를 시작할 때는 **항상 실행 시점에 각 계열의 가장 최신 모델과 최신 오픈소스(GitHub/HuggingFace)·상용 약관을 직접 검색해 선택·사용**하고, OpenGame은 오직 **라이선스·매출 한도·기술 품질 가드레일(Gate E)**만 결정론적으로 검증합니다.

---

## 1. 배경음악(BGM) · 효과음(SFX) 제작 옵션 (자유 선택 · 혼합 가능)

| 전략 (`--audio`) | 대표 계열 예시 *(실행 시점 가장 최신 모델 검색 후 사용)* | 비용 · 구동 | 상업 권리 · 주의점 | 추천 상황 |
|---|---|---|---|---|
| **`procedural-audio`** *(AI 직접 작곡 · 코드 DSP)* | **`koreauni-gta`식 오프라인 TS/Python DSP 작곡**(코드 진행·스윙·3단 추격 레이어), **Web Audio API**, **Tone.js**(MIT), **ZzFX**(MIT), **MIDI+SoundFont** | **0원** · GPU 불필요 | **100% 클린(MIT/내장)**. ⚠️ **Strudel**(AGPL-3.0)은 비공개 게임 런타임 직접 임베딩 불가(사전 렌더만 주의 사용) | 초경량 포털(≤5MB), 적응형(Vertical Layering) BGM, AI 직접 작곡, **모든 프로젝트의 폴백 오디오** |
| **`hybrid-varco`** *(게임 사운드 특화)* | **NC AI VARCO Sound** (텍스트/이미지/영상→멀티트랙 분리 BGM·SFX·앰비언스, Loop, 게임 엔진 플러그인) | 유료 플랜 (무료 티어 비상업) | **유료 플랜은 게임 상업 사용·영구 권리 허용** (단독 사운드팩 재판매·AI 재학습 금지) | BGM·SFX·폴리·앰비언스 멀티트랙 통합 제작 |
| **`local-acestep`** *(로컬 무료 오픈소스 BGM)* | **ACE-Step** (MIT), **Stable Audio** 오픈 계열 등 **실행 시점 최신 오픈소스 음악 모델 검색** | **0원** · 로컬 GPU | MIT/Apache 2.0은 상업 무제한. 커뮤니티 라이선스(예: Stability 연매출 $1M 상한)는 매출 조건 확인 | API 비용 없이 대량 BGM/테마곡 무료 배치 생산 |
| **`cloud-audio-api`** *(GPU 없는 BGM·SFX·보이스)* | **Suno** (유료 플랜 BGM), **ElevenLabs** (SFX·보이스), **Grok TTS**, **Fish Audio** 등 최신 상용 서비스 | 유료 구독/API | **유료 플랜/API만 상업 허용**(무료 티어·비상업 서비스 출하 금지, 서비스별 매출 상한 확인) | GPU 없이 고품질 보컬 테마곡·풀보이스 빠르게 제작 |
| **`open-discovery`** *(최신 오픈소스 직접 탐색)* | 실행 시점 GitHub / HuggingFace 최신 오픈소스 음악·SFX·TTS 모델 직접 검색·채택 | **0원** (로컬/자체 호스팅) | 채택 전 **가중치 라이선스(MIT/Apache 2.0, CC-BY-NC 여부, 매출 캡, 표기 의무)** 확인 후 `media-manifest.json` 기록 | 새로 나온 최신 오픈소스 모델을 자유롭게 쓸 때 |
| **`manual-daw-cc0`** *(무료 상업 팩·수동·미들웨어)* | **Sonniss GDC Game Audio Bundles**(로열티 프리), Kenney / OpenGameArt / Freesound(**CC0/CC-BY만 선별**), DAW(Ableton/FL/Logic), **FMOD / Wwise** | 0원(로열티 프리·CC0)~외주비 | Freesound/OGA의 **CC-BY-NC·Sampling+ 제외**, CC-BY 출처 표기 및 WAV→OGG·LUFS 정규화 | 범용 효과음·폴리 재사용(0→100 방지), 고유 OST IP, 최고급 인터랙티브 믹싱 |

### `koreauni-gta` 실전 검증: AI 직접 작곡 + "귀 없는 에이전트를 위한 시각 오디오 QA"
1. **구조화된 악보 코드 작성:** AI가 BPM·코드 진행·스윙·휴머니제이션·다중 추격 레이어를 코드로 직접 작곡 → WAV 렌더 → OGG 인코딩.
2. **결정론적 계측 QA:** 에이전트는 소리를 직접 듣지 못하므로 빌드 시 **`LUFS`**, **`truePeak(dBTP)`**, **`DC offset`**, **주파수 대역 비율**, **루프 경계 단차(`seam`)**를 측정하고 **파형+로그 스펙트로그램 PNG 시트**로 시각 검수한다.
3. **적응형 재생 규칙:** 탐색 중 일정 시간 재생 후 휴식으로 배경음이 숨 쉬게 하고, 스팅어 재생 시 BGM을 자동 덕킹한다.

---

## 2. 캐릭터 대사 · 보이스 (TTS) 선택 가이드 (최신 모델 검색 · 사전 렌더링 권장)

> **실전 1순위 원칙 — 실시간(Live) 대신 사전 렌더링(Pre-render) 권장:**  
> 대사를 빌드 타임에 `.ogg`로 미리 구워 넣으면 ① 런타임 지연 0ms ② 플레이당 과금 0원 ③ Steam·한국 AI 가이드라인의 **실시간 AI 보이스/NPC 고지 의무**까지 함께 회피할 수 있습니다.

- **상용 TTS 계열 *(실행 시점 최신 모델·가격·약관 검색 후 사용)*:**
  - **Grok TTS (xAI):** 한국어·감정/전달 태그(`laugh`, `sigh`, `whisper`, `singing` 등) 지원, 대량 대사 사전 렌더 유리.
  - **ElevenLabs:** 다국어·한국어 컷신 핵심 대사 및 SFX 생성 강점.
  - **Fish Audio:** 한국어 연기 품질 강점 (API 상업 플랜과 오픈 가중치별 매출 상한·비상업 약관을 반드시 구분 확인).
- **오픈소스 로컬 TTS 계열 *(실행 시점 최신 모델 검색 후 사용)*:**
  - **Qwen-TTS 계열**, **CosyVoice 계열**, **Kokoro 계열**, **Fish Audio 오픈 가중치** 등 — GitHub/HuggingFace에서 최신 한국어/다국어 오픈소스 TTS와 가중치 라이선스(MIT/Apache 2.0 여부)를 검색해 채택.
- **프로시저럴 대사 블립:** *언더테일*·*동물의 숲*·*D1AL-ogue* 스타일 캐릭터별 음높이 톤 합성 (용량 0MB·언어 무관·저작권 0).

---

## 3. 오디오 라이선스 방화벽 (`opengame_lint.py` Gate E 자동 검증)

| 분류 | 대표 차단/주의 대상 | Gate E 판정 | 이유 |
|---|---|---|---|
| **상업 차단** | **Meta AudioGen / MusicGen** (`audiocraft` 기본 가중치) | **CRITICAL** | 기본 가중치가 **CC-BY-NC 4.0 (비상업 전용)** |
| **상업 차단** | **Udio**, **Suno Free**, **VARCO Free**, **비상업 오픈 가중치(예: Fish S2 Pro)** | **CRITICAL** | 상업 게임 출하 불가 약관 |
| **조건 경고** | 매출 상한·표기 의무가 있는 커뮤니티/셀프서브 라이선스 (예: Stability $1M, Fish Drama $500k+표기, ElevenLabs Music $500k/$1M) | **WARNING** | 매출 성장 시 상업 티어 전환·출처 표기 필수 |
| **임베딩 경고** | **Strudel / Tidal** (AGPL-3.0) | **WARNING** | 비공개 게임 런타임 직접 임베딩 불가 |

---

## 4. 실전 오디오 기술 가드레일 (6대 수칙)
1. **웹·포털·미니앱에 무압축 `.wav` 금지:** **OGG Opus/Vorbis** (gapless 루프) 또는 M4A/AAC 인코딩 필수.
2. **루프 BGM 끊김 방지:** `.mp3` 패딩 무음 주의 → OGG 또는 `loopStart`/`loopEnd` 사용.
3. **라우드니스 정규화 (`normalized: true`):** BGM `-16 ~ -18 LUFS`, SFX `-12 ~ -14 LUFS`, Voice `-14 ~ -16 LUFS`, True Peak `<= -1.0 dBTP`.
4. **적응형 음악 & 피치 랜덤화:** 멀티트랙 수직 리믹싱 + 반복 SFX 피치 `±5~8%` 랜덤화.
5. **웹 오디오 제스처 해제:** `AudioContext({ latencyHint: 'interactive' })` 첫 사용자 제스처 시 `resume()`.
6. **4채널 음량 슬라이더:** `Master` / `BGM` / `SFX` / `Voice` 개별 조절 기본 탑재.
7. **리듬 메카닉 가청 비트 필수:** 리듬·박자 입력을 요구하는 모든 미션/미니게임은 텍스트 힌트만으로 끝내지 않고 **판정 클럭과 동기화된 가청 비트/메트로놈 사운드**를 반드시 재생한다(`koreauni-gta` 34개 리듬 미션 무음 텍스트 힌트 결함 방지).

---

## 5. 영상 · 컷신 · 트레일러 선택 가이드 (기존 이미지 기반 `i2v` 우선 · 최신 모델 검색)

> **영상 생성 핵심 원칙 (`i2v` 우선):** 맨땅 텍스트(`t2v`)로 영상을 뽑으면 게임 속 아트·캐릭터와 겉도는 AI 슬롭이 나옵니다. **기존 게임 스크린샷·실물 사진·`i2i`로 확정한 키프레임 이미지를 입력으로 `i2v`(Image-to-Video) 생성**하는 것이 훨씬 안정적입니다. 특정 버전명을 고정하지 않고 항상 각 계열의 **가장 최신 모델**을 검색해 사용합니다.

| 전략 (`--video`) | 대표 계열 예시 *(실행 시점 가장 최신 모델 검색 후 사용)* | 특징 | 가드레일 & 주의점 |
|---|---|---|---|
| **`in-engine-cinematic`** *(인게임 컷신 권장 1순위)* | 엔진 카메라/트윈, Godot Movie Maker, Unity Recorder, Unreal Movie Render Queue, Ren'Py ATL | **추가 용량 0MB**, 완벽한 60fps 프레임 페이싱·다국어 자막 | 인게임 컷신은 가능한 한 MP4 대신 엔진 내 연출 우선 |
| **`procedural-video`** *(트레일러·UI 모션 자동화)* | **Remotion** + 엔진 60fps 프레임 덤프 + **FFmpeg** (Playwright 녹화는 드래프트용; 정식 60fps는 클럭 스텝 캡처 권장) | 코드로 재현 가능한 1080p60 Steam/SNS 트레일러 자동 조립 | Steam 트레일러: 1080p 30/60fps, 5~15Mbps H.264+AAC, 첫 5초 내 실제 게임플레이 |
| **`ai-video-hybrid`** *(키프레임 기반 `i2v` 오프닝·인서트)* | **Higgsfield (힉스필드)**, **Google Flow** (Veo·Gemini 영상 계열), **Grok ImageGen/Imagine**, **중국 영상 모델들** (**Kling**, **Seedance**, **Hailuo**, **Vidu** 등), **Runway** 등 최신 모델 | 기존 이미지 기반 `i2v`로 오프닝·엔딩 PV·짧은 인서트 삽입 | **포털/미니앱(≤4~5MB) 초기 번들 인라인 금지(Gate E 차단)** — 원격 스트리밍·Steam 전용. 유료 상업 약관 확인 및 프레임레이트 변환 필수 |
| **`open-discovery`** *(오픈소스 비디오 예시 + 검색 추천)* | **Wan 계열**, **LTX-Video 계열** 등 + **실행 시점 GitHub/HuggingFace 최신 오픈소스 `i2v` 모델 검색 후 사용** | **0원** (로컬/자체 GPU) | 가중치 상업 라이선스·FFmpeg H.264 `faststart` 압축 필수 |
| **`manual-video`** | Blender Sequencer / After Effects / DaVinci Resolve | 완전한 아트 통제 | 제작 시간·비용 큼 |

---

## 6. 출시 전 AI 고지 & 증빙 기록
- **Steam:** 출시 빌드에 포함된 AI 에셋(아트·음악·음성·마케팅 트레일러 포함)은 스토어 AI 공시 작성 필수; 실시간 생성 AI는 가드레일 설명 포함.
- **한국:** 제작 과정에만 AI를 쓴 일반 게임과 달리 **실시간 AI NPC / 실시간 AI 음성 서비스**는 고지 대상이 될 수 있으므로, 대사는 **사전 렌더링(`.ogg`)**을 기본 권장합니다.
- `media/media-manifest.json`에 매 에셋의 **생성기, 사용 당시 모델/플랜, 라이선스, 프롬프트, 생성일**을 기록해 두세요.
