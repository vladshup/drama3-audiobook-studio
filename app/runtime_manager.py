"""Автоматическая загрузка llama.cpp + FFmpeg при первом запуске exe."""
import os
import shutil
import subprocess
import threading
import zipfile
from pathlib import Path

import requests

from config import LLAMA_DIR, LLAMA_SERVER, LLAMA_TTS, RUNTIME_DIR

RELEASE = "b12857"
BASE = f"https://github.com/ggml-org/llama.cpp/releases/download/{RELEASE}"
FFMPEG_URL = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
URLS = {
    "cuda13": [
        f"{BASE}/llama-{RELEASE}-bin-win-cuda-13.5-x64.zip",
        f"{BASE}/cudart-llama-bin-win-cuda-13.5-x64.zip",
    ],
    "cuda12": [
        f"{BASE}/llama-{RELEASE}-bin-win-cuda-12.4-x64.zip",
        f"{BASE}/cudart-llama-bin-win-cuda-12.4-x64.zip",
    ],
    "cpu": [f"{BASE}/llama-{RELEASE}-bin-win-cpu-x64.zip"],
}

STATE = {"status": "idle", "variant": None, "message": "", "progress": 0, "error": ""}
_lock = threading.Lock()


def status():
    with _lock:
        return dict(STATE)


def _set(**kw):
    with _lock:
        STATE.update(kw)


def _detect_variant() -> str:
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=compute_cap,name", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=10,
        ).stdout.strip().splitlines()
        if out:
            cap = float(out[0].split(",")[0].strip())
            return "cuda13" if cap >= 8.9 else "cuda12"
    except Exception:
        pass
    return "cpu"


def _extract_flat(zip_path: Path, dest: Path):
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as z:
        names = [n for n in z.namelist() if not n.endswith("/")]
        prefix = ""
        if names:
            first = {n.split("/")[0] for n in names}
            if len(first) == 1:
                prefix = next(iter(first)) + "/"
        for name in names:
            rel = name[len(prefix):] if name.startswith(prefix) else name
            rel = rel.replace("\\", "/")
            parts = [p for p in rel.split("/") if p not in ("", ".", "..")]
            if not parts:
                continue
            target = dest.joinpath(*parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(name) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst, 1024 * 1024)


def _download(url: str, target: Path):
    tmp = target.with_suffix(target.suffix + ".part")
    total = 0
    done = 0
    r = requests.get(url, stream=True, timeout=120)
    r.raise_for_status()
    total = int(r.headers.get("content-length", 0))
    with open(tmp, "wb") as f:
        for chunk in r.iter_content(1024 * 1024):
            if chunk:
                f.write(chunk)
                done += len(chunk)
                if total:
                    _set(progress=min(99, int(100 * done / total)))
    tmp.replace(target)


def ensure_runtime():
    if os.environ.get("DRAMA3_LLAMA_DIR"):
        _set(status="ready", variant="external", message="внешний runtime", progress=100)
        return
    if LLAMA_TTS.is_file() and LLAMA_SERVER.is_file() and (RUNTIME_DIR / "ffmpeg" / "ffmpeg.exe").is_file():
        _set(status="ready", variant="existing", message="runtime уже установлен", progress=100)
        return

    variant = _detect_variant()
    _set(status="downloading", variant=variant, progress=0,
         message=f"загрузка runtime ({variant})…", error="")
    dl = RUNTIME_DIR / "_downloads"
    dl.mkdir(parents=True, exist_ok=True)
    try:
        urls = list(URLS[variant])
        if not (RUNTIME_DIR / "ffmpeg" / "ffmpeg.exe").is_file():
            urls.append(FFMPEG_URL)
        for i, url in enumerate(urls):
            name = url.rsplit("/", 1)[-1]
            target = dl / name
            if not target.is_file() or target.stat().st_size == 0:
                _set(message=f"загрузка {name} ({i + 1}/{len(urls)})")
                _download(url, target)
            dest = RUNTIME_DIR / "ffmpeg" if name.startswith("ffmpeg-") else LLAMA_DIR
            _set(message=f"распаковка {name}")
            _extract_flat(target, dest)
        if not (LLAMA_TTS.is_file() and LLAMA_SERVER.is_file()):
            raise RuntimeError("llama.cpp бинарники не найдены после распаковки")
        _set(status="ready", progress=100, message="runtime готов")
    except Exception as e:
        _set(status="error", error=str(e), message=f"ошибка загрузки runtime: {e}")


def start_async():
    threading.Thread(target=ensure_runtime, daemon=True, name="runtime-download").start()
