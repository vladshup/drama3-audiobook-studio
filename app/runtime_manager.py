"""Автоматическая загрузка llama.cpp + FFmpeg при первом запуске exe."""
import os
import shutil
import subprocess
import threading
import zipfile
from pathlib import Path

import requests

from config import FROZEN, LLAMA_DIR, LLAMA_SERVER, LLAMA_TTS, ROOT, RUNTIME_DIR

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


LOCAL_README_HTML_LEGACY = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<title>Drama 3 Audiobook Studio — как пользоваться</title>
<style>
body{font:15px/1.6 -apple-system,"Segoe UI",sans-serif;max-width:900px;margin:40px auto;padding:0 20px;color:#20262e}
h1{font-size:28px}h2{font-size:19px;margin-top:28px;border-bottom:1px solid #e3e7eb;padding-bottom:6px}
table{border-collapse:collapse;width:100%;margin:12px 0}td,th{border:1px solid #d9dee4;padding:8px;text-align:left}
code,pre{background:#f2f4f7;padding:2px 6px;border-radius:4px}a{color:#1268c3}
.box{background:#f6f8fa;border:1px solid #d9dee4;border-radius:8px;padding:14px}
</style></head><body>
<h1>Drama 3 Audiobook Studio</h1>
<p>Этот файл создан при первом запуске. Он остаётся здесь — при желании его можно редактировать.</p>

<h2>1. Скачайте модели</h2>
<p>Положите файлы в папку <code>models\\</code> рядом с этим README.html. Достаточно одного бэкбона и одного mmproj.</p>
<table>
<tr><th>Файл</th><th>Размер</th><th>Ссылка</th></tr>
<tr><td>drama3-apex-25tight.gguf</td><td>10.3 ГБ</td><td><a href="https://huggingface.co/vladshup/drama3-apex-gguf/resolve/main/drama3-apex-25tight.gguf">скачать</a></td></tr>
<tr><td>drama3-apex-26k.gguf</td><td>11.1 ГБ</td><td><a href="https://huggingface.co/vladshup/drama3-apex-gguf/resolve/main/drama3-apex-26k.gguf">скачать</a></td></tr>
<tr><td>mmproj-drama3-q8_0.gguf</td><td>2.0 ГБ</td><td><a href="https://huggingface.co/vladshup/drama3-apex-gguf/resolve/main/mmproj-drama3-q8_0.gguf">скачать</a></td></tr>
<tr><td>mmproj-drama3-q4_k.gguf</td><td>1.5 ГБ</td><td><a href="https://huggingface.co/vladshup/drama3-apex-gguf/resolve/main/mmproj-drama3-q4_k.gguf">скачать</a></td></tr>
</table>

<h2>2. Положите голос</h2>
<p>В папку <code>voices\\</code> положите референсный WAV (например <code>M4.wav</code>) и рядом текстовый файл <code>M4.txt</code> с его дословной расшифровкой. Чем чистее запись (до 30 секунд, без шумов), тем лучше клонирование.</p>

<h2>3. Положите книги</h2>
<p>В <code>books_in\\</code> — исходные <code>.txt</code>, <code>.fb2</code> или <code>.fb2.zip</code>. Готовые MP3 появятся в <code>books_out\\</code> по подпапке на книгу.</p>

<h2>4. Запустите приложение</h2>
<p>При первом запуске <code>Drama3Audiobook.exe</code> сам скачает runtime (llama.cpp + CUDA + FFmpeg) в папку <code>runtime\\</code> и откроет браузер с <a href="http://127.0.0.1:8765">http://127.0.0.1:8765</a>. Статус загрузки виден в правом верхнем углу; до окончания загрузки кнопка старта неактивна.</p>
<div class="box">
<strong>Рекомендуемые настройки:</strong> движок llama-server, temperature 1.0, top_k 0, top_p 1.0, repeat_penalty 1.05, mmproj q8_0. Значения Fish Audio (top_k=30, top_p=0.9) относятся к SGLang/vLLM; на GGUF через llama.cpp они давали ошибки в ударениях и зацикливания. max_new_tokens оставлен 3500 — рекомендованные 500 кадров подходят только для коротких фраз, а для кусков книга обрывалась бы.
</div>

<h2>5. Полезное</h2>
<ul>
<li>Книга режется по главам, а каждая глава — на куски ~1200 знаков: на длинном тексте модель начинает галлюцинировать. На выходе всё равно один MP3 на главу.</li>
<li>Интерфейс запоминает настройки; кнопка «Сбросить настройки» возвращает дефолты.</li>
<li>После книги показываются ETA и RTF; RTF остаётся на экране.</li>
<li>Движок можно переключить на llama-tts CLI, если серверный режим капризничает.</li>
</ul>

<h2>Ссылки</h2>
<p><a href="https://github.com/vladshup/drama3-audiobook-studio">Исходный код на GitHub</a> ·
<a href="https://github.com/vladshup/drama3-audiobook-studio/releases">Релизы</a> ·
<a href="https://huggingface.co/vladshup/drama3-apex-gguf">Модели на Hugging Face</a></p>
<p>Модели созданы на основе <a href="https://huggingface.co/fishaudio/drama-3">Fish Audio Drama 3</a> и распространяются по Fish Audio Community License v1.0. Built with Fish Audio.</p>
</body></html>
"""


LOCAL_README_HTML_V2 = """<!-- drama3-readme-v5 -->
<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<title>Drama 3 Audiobook Studio — guide / инструкция</title>
<style>
body{font:15px/1.6 -apple-system,"Segoe UI",sans-serif;max-width:900px;margin:40px auto;padding:0 20px;color:#20262e}
h1{font-size:28px}h2{font-size:19px;margin-top:28px;border-bottom:1px solid #e3e7eb;padding-bottom:6px}
table{border-collapse:collapse;width:100%;margin:12px 0}td,th{border:1px solid #d9dee4;padding:8px;text-align:left}
code{background:#f2f4f7;padding:2px 6px;border-radius:4px}a{color:#1268c3}
.box{background:#f6f8fa;border:1px solid #d9dee4;border-radius:8px;padding:14px}
.langbar{display:flex;gap:8px;margin-bottom:18px}
.langbar button{padding:6px 14px;border:1px solid #cfd6dd;background:#fff;border-radius:6px;cursor:pointer}
.langbar button.active{background:#20262e;color:#fff;border-color:#20262e}
</style></head><body>
<div class="langbar"><button id="ru" class="active" onclick="setLang('ru')">RU</button><button id="en" onclick="setLang('en')">EN</button></div>

<div class="lang-block" data-lang="ru" lang="ru">
<h1>Drama 3 Audiobook Studio</h1>
<p>Этот файл создан при первом запуске и не перезаписывается. Здесь — краткая инструкция.</p>
<h2>1. Скачайте модели</h2>
<p>Положите файлы в папку <code>models\\</code> рядом с этим README.html. Достаточно одного бэкбона и одного mmproj.</p>
<table><tr><th>Файл</th><th>Размер</th><th>Ссылка</th></tr>
<tr><td>drama3-apex-25tight.gguf</td><td>10.3 ГБ</td><td><a href="https://huggingface.co/vladshup/drama3-apex-gguf/resolve/main/drama3-apex-25tight.gguf">скачать</a></td></tr>
<tr><td>drama3-apex-26k.gguf</td><td>11.1 ГБ</td><td><a href="https://huggingface.co/vladshup/drama3-apex-gguf/resolve/main/drama3-apex-26k.gguf">скачать</a></td></tr>
<tr><td>mmproj-drama3-q8_0.gguf</td><td>2.0 ГБ</td><td><a href="https://huggingface.co/vladshup/drama3-apex-gguf/resolve/main/mmproj-drama3-q8_0.gguf">скачать</a></td></tr>
<tr><td>mmproj-drama3-q4_k.gguf</td><td>1.5 ГБ</td><td><a href="https://huggingface.co/vladshup/drama3-apex-gguf/resolve/main/mmproj-drama3-q4_k.gguf">скачать</a></td></tr></table>
<p><strong>VRAM &lt; 16 ГБ?</strong> Можно взять более лёгкую Fish Audio S2 Pro: <a href="https://huggingface.co/prithivMLmods/s2-pro-GGUF/tree/main">s2-pro-GGUF</a> (Q4_K_M ~2.5 ГБ + mmproj-bf16 ~2.05 ГБ). Выберите их в списках модели/mmproj.</p>
<h2>2. Голос и книги</h2>
<p>В <code>voices\\</code> — референсный WAV и рядом <code>M4.txt</code> с транскриптом. В <code>books_in\\</code> — .txt/.fb2/.fb2.zip; MP3 появятся в <code>books_out\\</code>.</p>
<h2>Диалоги на два голоса</h2>
<p>Метки <code>♂</code> и <code>♀</code> в начале реплики переключают голос; без метки используется <code>♂</code>. В интерфейсе выбираются два референса и два транскрипта. Разметку делает <a href="https://github.com/vladshup/PreBook">PreBook</a>.</p>
<h2>3. Запуск</h2>
<p>Запустите <code>Drama3Audiobook.exe</code>. При первом запуске он сам скачает runtime (llama.cpp + CUDA + FFmpeg) и откроет <a href="http://127.0.0.1:8765">http://127.0.0.1:8765</a>. Прогресс показан в правом верхнем углу.</p>
<div class="box"><strong>Дефолты:</strong> llama-server, temperature 1.0, top_k 0, top_p 1.0, repeat_penalty 1.05, mmproj q8_0, max_new_tokens 3500. Значения Fish Audio (top_k=30, top_p=0.9) относятся к SGLang/vLLM и на GGUF давали ошибки в ударениях.</div>
<p><a href="https://github.com/vladshup/drama3-audiobook-studio">Код на GitHub</a> · <a href="https://github.com/vladshup/drama3-audiobook-studio/releases">Релизы</a> · <a href="https://huggingface.co/vladshup/drama3-apex-gguf">Модели</a></p>
</div>

<div class="lang-block" data-lang="en" lang="en" hidden>
<h1>Drama 3 Audiobook Studio</h1>
<p>This file is created on first launch and is never overwritten. Quick start guide.</p>
<h2>1. Download the models</h2>
<p>Put the files into <code>models\\</code> next to this README.html. One backbone and one mmproj are enough.</p>
<table><tr><th>File</th><th>Size</th><th>Link</th></tr>
<tr><td>drama3-apex-25tight.gguf</td><td>10.3 GB</td><td><a href="https://huggingface.co/vladshup/drama3-apex-gguf/resolve/main/drama3-apex-25tight.gguf">download</a></td></tr>
<tr><td>drama3-apex-26k.gguf</td><td>11.1 GB</td><td><a href="https://huggingface.co/vladshup/drama3-apex-gguf/resolve/main/drama3-apex-26k.gguf">download</a></td></tr>
<tr><td>mmproj-drama3-q8_0.gguf</td><td>2.0 GB</td><td><a href="https://huggingface.co/vladshup/drama3-apex-gguf/resolve/main/mmproj-drama3-q8_0.gguf">download</a></td></tr>
<tr><td>mmproj-drama3-q4_k.gguf</td><td>1.5 GB</td><td><a href="https://huggingface.co/vladshup/drama3-apex-gguf/resolve/main/mmproj-drama3-q4_k.gguf">download</a></td></tr></table>
<p><strong>VRAM &lt; 16 GB?</strong> Use the lighter Fish Audio S2 Pro: <a href="https://huggingface.co/prithivMLmods/s2-pro-GGUF/tree/main">s2-pro-GGUF</a> (Q4_K_M ~2.5 GB + mmproj-bf16 ~2.05 GB). Select them in the model/mmproj lists.</p>
<h2>2. Voice and books</h2>
<p>Put a reference WAV into <code>voices\\</code> with a neighbouring <code>M4.txt</code> transcript. Put .txt/.fb2/.fb2.zip books into <code>books_in\\</code>; MP3s appear in <code>books_out\\</code>.</p>
<h2>Two-voice dialogues</h2>
<p>Put <code>♂</code> or <code>♀</code> at the start of a reply to switch voices; unmarked text uses <code>♂</code>. The UI has two reference selectors and two transcripts. Marking is done by <a href="https://github.com/vladshup/PreBook">PreBook</a>.</p>
<h2>3. Launch</h2>
<p>Run <code>Drama3Audiobook.exe</code>. On first launch it downloads the runtime (llama.cpp + CUDA + FFmpeg) automatically and opens <a href="http://127.0.0.1:8765">http://127.0.0.1:8765</a>. Progress is shown in the top-right corner.</p>
<div class="box"><strong>Defaults:</strong> llama-server, temperature 1.0, top_k 0, top_p 1.0, repeat_penalty 1.05, mmproj q8_0, max_new_tokens 3500. Fish Audio values (top_k=30, top_p=0.9) target SGLang/vLLM and caused stress errors with GGUF here.</div>
<p><a href="https://github.com/vladshup/drama3-audiobook-studio">Source on GitHub</a> · <a href="https://github.com/vladshup/drama3-audiobook-studio/releases">Releases</a> · <a href="https://huggingface.co/vladshup/drama3-apex-gguf">Models</a></p>
</div>

<script>
function setLang(lang){
  document.querySelectorAll('.lang-block').forEach(el => el.hidden = el.dataset.lang !== lang);
  document.querySelectorAll('.langbar button').forEach(b => b.classList.toggle('active', b.id === lang));
}
</script>
</body></html>
"""


def ensure_local_readme():
    """Создаёт/обновляет README.html рядом с exe при первом запуске."""
    if not FROZEN:
        return
    target = ROOT / "README.html"
    marker = "<!-- drama3-readme-v5 -->"
    try:
        if target.exists() and marker in target.read_text(encoding="utf-8"):
            return
        if target.exists():
            backup = ROOT / "README.old.html"
            if not backup.exists():
                target.replace(backup)
        target.write_text(LOCAL_README_HTML_V2, encoding="utf-8")
    except Exception:
        pass


def start_async():
    threading.Thread(target=ensure_runtime, daemon=True, name="runtime-download").start()
