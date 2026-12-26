# Adapter — Audio (Direct AI Composition / VARCO Sound / Open-Source TTS·BGM) & Video (i2v / Remotion / FFmpeg)

> `media/media-manifest.json` 설계 IR을 실제 게임용 오디오(`.ogg`/`.m4a`)와 영상(`.mp4`/`.webm`)으로 생산·정규화·검증하는 실행 가이드입니다.  
> **원칙:** 특정 구버전 모델명이나 실행 경로(웹/API/로컬/CLI)를 고정하지 않습니다. 실행 시점에 각 계열의 **가장 최신 모델과 최신 오픈소스·상용 약관을 검색해 선택**하고, **FFmpeg 정규화 + Gate E 린트 통과**만 동일하게 적용하세요.

---

## 1. 환경변수 & 보안 규율 (API 키 노출 금지)

`bin/opengame doctor`는 선택적 환경변수의 **존재 여부(`SET`/`UNSET`)만** 확인하며 값을 절대 출력하지 않습니다:

| 환경변수 | 용도 |
|---|---|
| `VARCO_API_KEY` | NC AI **VARCO Sound** 유료 플랜 연동 |
| `XAI_API_KEY` | xAI **Grok TTS / Voice** 연동 |
| `ELEVENLABS_API_KEY` | **ElevenLabs** TTS / SFX 연동 |
| `FISH_API_KEY` | **Fish Audio** TTS API 연동 |
| `SUNO_API_KEY` | **Suno** 유료 워크플로우 연동 시 선택 |

---

## 2. Track A — AI 직접 작곡 · 오프라인 DSP + 시각 QA (`procedural-audio`, `koreauni-gta` 패턴)

1. **악보/악기 합성:** BPM·코드 진행·멜로디·드럼·다중 추격 레이어를 TS/Python DSP 또는 Tone.js(MIT)/ZzFX(MIT)로 직접 작곡·합성.
2. **비청각(결정론적) QA:** `LUFS`, `truePeak(dBTP)`, `DC offset`, 주파수 대역 비율, 루프 경계 단차(`seam`)를 측정하고 파형+스펙트로그램 PNG로 시각 검수.
3. **주의:** `Strudel`(AGPL-3.0)은 비공개 게임 런타임 직접 임베딩 금지.

---

## 3. Track B — NC AI VARCO Sound (`hybrid-varco`)

1. 유료 플랜(무료 티어 상업 불가)으로 텍스트/이미지/영상 기반 멀티트랙 BGM·SFX·앰비언스 생성(Unity 플러그인 또는 웹/API).
2. **필수 FFmpeg 정규화 + OGG 인코딩:**
   ```bash
   # BGM (-16 LUFS, 48kHz, gapless OGG Opus)
   ffmpeg -y -i raw_bgm.wav \
     -af "loudnorm=I=-16:TP=-1.0:LRA=11" \
     -c:a libopus -b:a 128k -ar 48000 assets/audio/bgm_hub.ogg

   # SFX (-13 LUFS, 경량 OGG Vorbis)
   ffmpeg -y -i raw_hit.wav \
     -af "loudnorm=I=-13:TP=-1.0:LRA=7" \
     -c:a libvorbis -q:a 5 assets/audio/sfx_hit_01.ogg
   ```

---

## 4. Track C — 최신 오픈소스 BGM & TTS 탐색 (`local-acestep` / `open-discovery`)

- 실행 시점 GitHub/HuggingFace에서 **가장 최신 오픈소스 BGM(예: ACE-Step 계열)·TTS(예: Qwen-TTS·CosyVoice·Fish Audio 오픈 가중치·Kokoro 계열 등)**을 검색하고, 가중치 라이선스(MIT/Apache 2.0 여부, CC-BY-NC 여부, 매출 상한)를 확인 후 채택합니다.
- **대사는 사전 렌더링(`.ogg`) 권장:**
  ```bash
  ffmpeg -y -i raw_line_001.wav \
    -af "loudnorm=I=-15:TP=-1.0:LRA=7" -ac 1 \
    -c:a libopus -b:a 64k assets/voice/line_001.ogg
  ```

---

## 5. Track D — 영상 · 컷신 · Steam 트레일러 (`i2v` 우선)

- **게임 내 컷신 (`in-engine-cinematic`):** 추가 용량 0MB.
- **트레일러 (`procedural-video`):** 정식 60fps는 게임 클럭 스텝 프레임 덤프 / Godot Movie Maker / Unity Recorder / Unreal Movie Render Queue + **Remotion** + **FFmpeg** 조합 권장.
- **AI 영상 인서트 (`ai-video-hybrid` / `open-discovery`):** 맨땅 `t2v` 대신 **기존 이미지·스크린샷 키프레임 기반 `i2v`**로 **Higgsfield**, **Google Flow**, **Grok ImageGen/Imagine**, **중국 영상 모델(Kling·Seedance·Hailuo·Vidu 등)**, **오픈소스 모델(Wan 계열 등 최신 검색)** 중 선택해 짧은 인서트 생성 → FFmpeg 압축 (`inInitialBundle: false`).
  ```bash
  # 웹/인게임 호환 MP4 (H.264 + AAC + faststart)
  ffmpeg -y -i raw_cutscene.mov \
    -vf "scale=1280:-2" -c:v libx264 -profile:v high -pix_fmt yuv420p \
    -crf 23 -movflags +faststart -c:a aac -b:a 128k \
    assets/video/opening_cutscene.mp4

  # Steam 상점 트레일러 (1080p60, 12Mbps)
  ffmpeg -y -i master_trailer.mov \
    -vf "scale=1920:1080,fps=60" -c:v libx264 -profile:v high -pix_fmt yuv420p \
    -b:v 12M -maxrate 15M -bufsize 24M -movflags +faststart \
    -c:a aac -b:a 192k dist/steam_trailer_1080p60.mp4
  ```
