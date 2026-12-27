# Adapter — Audio (Direct AI Composition, VARCO Sound, Open-Source TTS and BGM) and Video (i2v, Remotion, FFmpeg)

> **Purpose.** Turn the design IR in `media/media-manifest.json` into shippable game audio (`.ogg`, `.m4a`) and video (`.mp4`, `.webm`), then normalize and validate it.
>
> **Rule.** Do not pin an old model name or a single way of running it (web, API, local or CLI). When you run this step, search for the **latest model in each family and its current open-source or commercial terms**. Two requirements never change, which are **FFmpeg normalization and a passing Gate E lint**.

Commands below use `maga`. The legacy name `opengame` runs the same CLI.

---

## 1. Environment variables and key safety

`maga doctor` reports only whether each optional variable is present (`SET` or `UNSET`). It never prints a value.

| Variable | Used for |
|---|---|
| `VARCO_API_KEY` | NC AI **VARCO Sound** on a paid plan |
| `XAI_API_KEY` | xAI **Grok TTS / Voice** |
| `ELEVENLABS_API_KEY` | **ElevenLabs** TTS and SFX |
| `FISH_API_KEY` | **Fish Audio** TTS API |
| `SUNO_API_KEY` | Optional, for a paid **Suno** workflow |

---

## 2. Track A — Direct AI composition with offline DSP and visual QA (`procedural-audio`, the `koreauni-gta` pattern)

1. **Score and instrument synthesis.** Compose and synthesize BPM, chord progression, melody, drums and layered chase stems with TypeScript or Python DSP, Tone.js (MIT) or ZzFX (MIT).
2. **Deterministic QA without listening.** Measure `LUFS`, `truePeak(dBTP)`, `DC offset`, frequency band ratios and the step at the loop boundary (`seam`). Inspect a waveform and spectrogram PNG by eye.
3. **License caution.** Never embed `Strudel` (AGPL-3.0) directly in the runtime of a closed-source game.

---

## 3. Track B — NC AI VARCO Sound (`hybrid-varco`)

1. Use a paid plan, because the free tier does not allow commercial use. Generate multitrack BGM, SFX and ambience from text, images or video through the Unity plugin, the web app or the API.
2. **Required FFmpeg normalization and OGG encoding**
   ```bash
   # BGM (-16 LUFS, 48kHz, gapless OGG Opus)
   ffmpeg -y -i raw_bgm.wav \
     -af "loudnorm=I=-16:TP=-1.0:LRA=11" \
     -c:a libopus -b:a 128k -ar 48000 assets/audio/bgm_hub.ogg

   # SFX (-13 LUFS, lightweight OGG Vorbis)
   ffmpeg -y -i raw_hit.wav \
     -af "loudnorm=I=-13:TP=-1.0:LRA=7" \
     -c:a libvorbis -q:a 5 assets/audio/sfx_hit_01.ogg
   ```

---

## 4. Track C — Latest open-source BGM and TTS (`local-acestep`, `open-discovery`)

- At run time, search GitHub and Hugging Face for the **latest open-source BGM models (for example the ACE-Step family) and TTS models (for example Qwen-TTS, CosyVoice, Fish Audio open weights and the Kokoro family)**. Check the license of the weights before adopting one. Confirm whether it is MIT or Apache 2.0, whether it is CC-BY-NC, and whether a revenue cap applies.
- **Pre-render dialogue to `.ogg` where possible.**
  ```bash
  ffmpeg -y -i raw_line_001.wav \
    -af "loudnorm=I=-15:TP=-1.0:LRA=7" -ac 1 \
    -c:a libopus -b:a 64k assets/voice/line_001.ogg
  ```

---

## 5. Track D — Video, cutscenes and Steam trailers (prefer `i2v`)

- **In-game cutscenes (`in-engine-cinematic`).** These add 0 MB to the download.
- **Trailers (`procedural-video`).** For true 60 fps, dump frames by stepping the game clock, or use Godot Movie Maker, Unity Recorder or Unreal Movie Render Queue. Combine the result with **Remotion** and **FFmpeg**.
- **AI video inserts (`ai-video-hybrid`, `open-discovery`).** Generate short inserts with **`i2v` from existing images or screenshot keyframes**, and avoid prompting `t2v` from nothing. Candidates are **Higgsfield**, **Google Flow**, **Grok ImageGen/Imagine**, **Chinese video models (Kling, Seedance, Hailuo, Vidu and others)** and **open-source models (search for the latest, such as the Wan family)**. Compress the result with FFmpeg and set `inInitialBundle: false`.
  ```bash
  # Web and in-game MP4 (H.264 + AAC + faststart)
  ffmpeg -y -i raw_cutscene.mov \
    -vf "scale=1280:-2" -c:v libx264 -profile:v high -pix_fmt yuv420p \
    -crf 23 -movflags +faststart -c:a aac -b:a 128k \
    assets/video/opening_cutscene.mp4

  # Steam store trailer (1080p60, 12Mbps)
  ffmpeg -y -i master_trailer.mov \
    -vf "scale=1920:1080,fps=60" -c:v libx264 -profile:v high -pix_fmt yuv420p \
    -b:v 12M -maxrate 15M -bufsize 24M -movflags +faststart \
    -c:a aac -b:a 192k dist/steam_trailer_1080p60.mp4
  ```
