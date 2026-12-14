"""Пути и дефолты. Работает и из исходников, и внутри PyInstaller onefile."""
import os
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))

# DRAMA3_HOME позволяет указать, где лежат models/ и Voices/ (для dev-запуска)
ROOT = Path(os.environ.get("DRAMA3_HOME", str(Path(sys.executable).parent if FROZEN
                                              else Path(__file__).resolve().parent.parent)))
MODELS_DIR = ROOT / "models"
VOICES_DIR = ROOT / "voices"
BOOKS_IN = ROOT / "books_in"
BOOKS_OUT = ROOT / "books_out"

# приложение создаёт рабочие папки при первом запуске
for _d in (MODELS_DIR, VOICES_DIR, BOOKS_IN, BOOKS_OUT):
    _d.mkdir(parents=True, exist_ok=True)

# Для переносимого бандла Runtime лежит рядом с exe; в dev-режиме — env или C:\llama
RUNTIME_DIR = Path(os.environ.get("DRAMA3_RUNTIME", str(ROOT / "runtime")))
LLAMA_DIR = Path(os.environ.get("DRAMA3_LLAMA_DIR", str(RUNTIME_DIR / "llama")))
LLAMA_TTS = LLAMA_DIR / "llama-tts.exe"
LLAMA_SERVER = LLAMA_DIR / "llama-server.exe"

STATIC_DIR = BUNDLE_DIR / "static" if FROZEN else Path(__file__).resolve().parent / "static"

# Рекомендация Fish Audio + наш лимит кадров для кусков ~1200 знаков
DEFAULTS = {
    "backend": "server",
    "voice_dir_male": str(VOICES_DIR / "male"),
    "voice_dir_female": str(VOICES_DIR / "female"),
    "temperature": 1.0,
    "top_p": 1.0,
    "top_k": 0,
    "n_predict": 3500,
    "seed": 42,
    "repeat_penalty": 1.05,
    "ctx": 4096,
    "ngl": 99,
    "mp3_mode": "cbr",
    "mp3_kbps": 128,
    "mp3_vbr_q": 4,
    "skip_existing": True,
}
