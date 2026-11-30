"""Генерация через llama-tts CLI или llama-server /tts."""
import base64
import subprocess
import time
import wave
from pathlib import Path

import requests

from config import LLAMA_DIR, LLAMA_SERVER, LLAMA_TTS

HOST, PORT = "127.0.0.1", 9931
BASE = f"http://{HOST}:{PORT}"


class ServerManager:
    def __init__(self):
        self.proc = None
        self.current_model = None
        self.current_mmproj = None

    @property
    def running(self):
        try:
            return requests.get(f"{BASE}/health", timeout=2).status_code == 200
        except Exception:
            return False

    def start(self, model: str, mmproj: str, ctx: int = 4096, ngl: int = 99):
        if self.running and self.current_model == model and self.current_mmproj == mmproj:
            return True, "already running"
        if self.proc and self.proc.poll() is None:
            self.stop()
        cmd = [
            str(LLAMA_SERVER), "-m", str(model), "-mm", str(mmproj),
            "-ngl", str(ngl), "-c", str(ctx), "-np", "1",
            "--host", HOST, "--port", str(PORT), "--no-webui", "--alias", "tts",
            # без этих флагов серверный /tts меняет сэмплирование Drama 3
            "--top-k", "30", "--top-p", "0.9", "--min-p", "0",
            "--repeat-penalty", "1.0", "--cache-ram", "0",
        ]
        self.proc = subprocess.Popen(cmd, cwd=str(LLAMA_DIR),
                                     stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
        for _ in range(120):
            if self.running:
                self.current_model = model
                self.current_mmproj = mmproj
                return True, "started"
            if self.proc.poll() is not None:
                return False, f"server exited with code {self.proc.returncode}"
            time.sleep(1)
        return False, "timeout waiting for /health"

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        elif self.running:
            try:
                out = subprocess.check_output(["netstat", "-ano", "-p", "TCP"],
                                              text=True, errors="replace")
                for line in out.splitlines():
                    if f":{PORT}" in line and "LISTENING" in line:
                        subprocess.run(["taskkill", "/PID", line.split()[-1], "/F"],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        break
            except Exception:
                pass
        self.proc = None
        self.current_model = None
        self.current_mmproj = None


def _text_file(text: str, out_wav: Path) -> Path:
    p = out_wav.with_suffix(".txt")
    p.write_text(text, encoding="utf-8")
    return p


def synthesize_cli(text, ref_wav, ref_text, out_wav, model, mmproj,
                   ctx=4096, ngl=99, temperature=1.0, top_k=0, top_p=1.0,
                   seed=42, repeat_penalty=1.0, n_predict=3500, timeout=900) -> dict:
    cmd = [str(LLAMA_TTS), "-m", str(model), "-mm", str(mmproj),
           "-ngl", str(ngl), "-c", str(ctx), "-n", str(n_predict),
           "--temp", str(temperature), "--seed", str(seed),
           "-f", str(_text_file(text, out_wav)), "-o", str(out_wav)]
    if ref_wav and ref_wav.is_file():
        cmd += ["--tts-speaker-file", str(ref_wav)]
        if ref_text:
            cmd += ["--tts-speaker-text", ref_text]
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(cmd, cwd=str(LLAMA_DIR), capture_output=True,
                          text=True, timeout=timeout)
    if proc.returncode != 0:
        raise RuntimeError(f"llama-tts: {proc.stderr[-1000:]}")
    return {"bytes": out_wav.stat().st_size}


def synthesize_http(text, ref_wav, ref_text, out_wav,
                    temperature=1.0, top_k=0, top_p=1.0, seed=42,
                    repeat_penalty=1.0, n_predict=3500, timeout=900) -> dict:
    payload = {
        "input": text,
        "raw_prompt": True,  # иначе сервер применяет чат-шаблон к тексту
        "temperature": temperature,
        "top_k": top_k,
        "top_p": top_p,
        "seed": seed,
        "repeat_penalty": repeat_penalty,
        "n_predict": n_predict,
        "response_format": "wav",
    }
    if ref_wav and ref_wav.is_file():
        payload["speaker_ref_b64"] = base64.b64encode(ref_wav.read_bytes()).decode("ascii")
        if ref_text:
            payload["speaker_ref_text"] = ref_text
    r = requests.post(f"{BASE}/tts", json=payload, timeout=timeout)
    r.raise_for_status()
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    out_wav.write_bytes(r.content)
    return {"bytes": len(r.content)}


def synthesize(*args, backend="cli", **kwargs):
    if backend == "server":
        for k in ("model", "mmproj", "ctx", "ngl"):
            kwargs.pop(k, None)
        return synthesize_http(*args, **kwargs)
    return synthesize_cli(*args, **kwargs)


def concat_wavs(paths: list[Path], out: Path):
    chunks, params = [], None
    for p in paths:
        with wave.open(str(p), "rb") as w:
            chunks.append(w.readframes(w.getnframes()))
            if params is None:
                params = w.getparams()
    if not chunks:
        raise RuntimeError("нет WAV для склейки")
    with wave.open(str(out), "wb") as w:
        w.setparams(params)
        for c in chunks:
            w.writeframes(c)


def to_mp3(wav: Path, mp3: Path, mode: str = "cbr", kbps: int = 128, vbr_q: int = 4):
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav)]
    if mode == "vbr":
        cmd += ["-codec:a", "libmp3lame", "-q:a", str(vbr_q)]
    else:
        cmd += ["-codec:a", "libmp3lame", "-b:a", f"{kbps}k"]
    cmd.append(str(mp3))
    subprocess.run(cmd, check=True)
