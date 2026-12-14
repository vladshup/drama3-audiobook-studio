# Drama 3 Audiobook Studio

[Русская версия / Russian](README.md) · **English**

A local Windows app that narrates audiobooks with **Fish Audio Drama 3** via `llama.cpp`. Input: `.txt`, `.fb2`, `.fb2.zip`. Output: one MP3 per chapter. The text never leaves your machine.

![Windows](https://img.shields.io/badge/OS-Windows%2010%2064--bit-blue) ![release](https://img.shields.io/badge/release-v0.1.3-green) ![license](https://img.shields.io/badge/code-MIT-lightgrey)

## Minimum requirements

| Component | Minimum | Recommended |
|---|---|---|
| OS | Windows 10 64-bit | Windows 11 64-bit |
| GPU | NVIDIA 12 GB VRAM — works, but much slower | **NVIDIA 16 GB VRAM** (RTX 4060 Ti / 5060 Ti) |
| RAM | 16 GB | 32 GB |
| Disk | ~40 GB free (models + runtime + MP3 output) | SSD |
| Network | only on first launch (runtime and models) | — |

Without an NVIDIA GPU the app downloads a CPU build of llama.cpp: it starts, but generation is very slow. CUDA variant is chosen automatically:
- compute capability ≥ 8.9 (RTX 40/50) → CUDA 13.5;
- 7.5–8.6 (GTX 16xx / RTX 20/30) → CUDA 12.4;
- no NVIDIA → CPU build.

## Features

- Batch processing of a folder (recursive).
- Chapter splitting (fb2 sections, “Chapter N” markers), otherwise 50 KB chunks.
- Each chapter is additionally split into ~1200-character pieces: long prompts make Drama 3 hallucinate. The pieces are concatenated back into **one MP3 per chapter**.
- Voice cloning from a reference WAV in `voices/` plus its transcript.
- Backbone/mmproj selection, sampling controls, MP3 CBR 64–192 kbps or VBR LAME.
- Preview, ETA, RTF, settings saved in the browser; the **Exit** button shuts down the app and llama-server cleanly.
- UI and this README have RU/EN language switches (Russian is the default).

## Quick start (Windows)

1. Download `Drama3Audiobook.exe` from the [v0.1.3 release](https://github.com/vladshup/drama3-audiobook-studio/releases/tag/v0.1.3).
2. On first launch a local `README.html` appears next to the exe — open it for the same instructions and model links (it is written once and never overwritten). It has RU/EN buttons.
3. Download the models into `models/` next to the exe:

| File | Size | Link |
|---|---:|---|
| `drama3-apex-25tight.gguf` | 10.3 GB | [download](https://huggingface.co/vladshup/drama3-apex-gguf/resolve/main/drama3-apex-25tight.gguf) |
| `drama3-apex-26k.gguf` | 11.1 GB | [download](https://huggingface.co/vladshup/drama3-apex-gguf/resolve/main/drama3-apex-26k.gguf) |
| `mmproj-drama3-q8_0.gguf` | 2.0 GB | [download](https://huggingface.co/vladshup/drama3-apex-gguf/resolve/main/mmproj-drama3-q8_0.gguf) |
| `mmproj-drama3-q4_k.gguf` | 1.5 GB | [download](https://huggingface.co/vladshup/drama3-apex-gguf/resolve/main/mmproj-drama3-q4_k.gguf) |

   One backbone and one mmproj are enough; the second backbone is only for A/B listening.

**If you have less than 16 GB VRAM:** Drama 3 may not fit. A verified lighter alternative is **Fish Audio S2 Pro** in GGUF: [prithivMLmods/s2-pro-GGUF](https://huggingface.co/prithivMLmods/s2-pro-GGUF/tree/main). It contains `s2-pro.Q4_K_M.gguf` (~2.5 GB), `s2-pro.Q5_K_M.gguf` (~2.9 GB) and `s2-pro.mmproj-bf16.gguf` (~2.05 GB); llama.cpp/llama-tts supports S2 Pro, `<|speaker:N|>` tags and voice cloning. Pick those files in the model/mmproj lists — the app detects mmproj by filename.

4. Put a reference WAV into `voices/` (e.g. `male/M4.wav`) with `M4.txt` next to it. The UI has folder fields for male and female voices (`male/` and `female/` by default); each list shows WAVs only from its current folder, but you can point the field to any other folder. The “Listen” buttons simply play the selected WAV — no model is started. The app creates `models/`, `voices/`, `books_in/`, `books_out/` on first launch if they are missing.
5. Run `Drama3Audiobook.exe`. On first launch it **downloads the runtime automatically** (llama.cpp + CUDA + FFmpeg, ~1–1.5 GB) into `runtime/` — no need to run `fetch_runtime.ps1`. Progress is shown in the top-right corner.
6. Open `http://127.0.0.1:8765` (usually opened automatically), choose folders, model and voice, then press “Start narration”.

## Building from source

```bat
python -m pip install -r requirements.txt
build.bat
```

`build.bat` produces `dist\Drama3Audiobook.exe` with PyInstaller; the UI is embedded.

Run from source:

```bat
set DRAMA3_HOME=C:\path\to\data
set DRAMA3_LLAMA_DIR=C:\path\to\llama\bin
python app\server.py
```

## Defaults

| Option | Value | Why |
|---|---|---|
| backend | `llama-server /tts` | model is loaded once, not once per chunk |
| temperature | 1.0 | Fish Audio recommendation |
| top_p | 1.0 | do not override the model's own acoustic sampling (Fish values 0.9/30 target SGLang/vLLM and worsened stress here) |
| top_k | 0 | same |
| repeat_penalty | 1.05 | light protection against “bu-gu-gu” loops |
| n_predict | 3500 | Fish's 500 frames are for short streams; ~1200-char chunks get cut off |
| mmproj | `mmproj-drama3-q8_0.gguf` | better quality, fits in 16 GB VRAM |
| MP3 | 128 kbps CBR | adjustable in UI (64–192 or VBR) |

## Two-voice dialogues

Same as in TinyVanya: put `♂` (male) or `♀` (female) at the start of a reply. The marker is stripped and that chunk is narrated with the corresponding reference voice; unmarked text uses `♂`. The UI has two voice selectors and two transcripts. Output is still one MP3 per chapter. Reply marking is done by the [PreBook](https://github.com/vladshup/PreBook) utility.

## Quality notes

- Drama 3 has no fixed preset voices: `<|speaker:N|>` samples a voice. Use cloning from `voices/` for stability.
- Prompts longer than ~1500 characters break generation — the app splits chapters into ~1200-char pieces.
- Tiny clicks may appear at piece boundaries: a trade-off for correct text.

## Structure

```
app/                     FastAPI backend + UI
  server.py              HTTP API, defaults, uvicorn entry point
  runtime_manager.py     automatic llama.cpp/FFmpeg download, README.html
  job_manager.py         job queue, ETA, RTF, chapter splitting
  tts_client.py          llama-server /tts + llama-tts CLI, ffmpeg
  book_parser.py         txt/fb2/fb2.zip parser and splitting
  config.py              paths and defaults
  static/                index.html, app.js, styles.css
tools/
  fetch_runtime.ps1      manual runtime download (optional)
  make_map.py            APEX quantization map generator
  make_calib2.py         imatrix calibration builder
  parse_fb2.py           fb2 diagnostics
Drama3Audiobook.spec     PyInstaller config
build.bat               exe build script
```

## Licenses

App code: MIT ([LICENSE](LICENSE)). Models are derivatives of `fishaudio/drama-3` under the **Fish Audio Community License v1.0**; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and the [model repo](https://huggingface.co/vladshup/drama3-apex-gguf). Hosted TTS services are not licensed.
