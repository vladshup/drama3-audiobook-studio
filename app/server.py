"""Веб-интерфейс озвучивания аудиокниг на llama.cpp /llama-server."""
import time
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from book_parser import discover, parse_book
from config import BOOKS_IN, BOOKS_OUT, DEFAULTS, MODELS_DIR, ROOT, STATIC_DIR, VOICES_DIR
from job_manager import JobManager
from tts_client import synthesize_cli
import runtime_manager

app = FastAPI(title="Drama 3 Audiobook Studio")
STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
manager = JobManager()
_uvicorn_server = None


class PreviewIn(BaseModel):
    input_dir: str


class VoicePreviewIn(BaseModel):
    voice_ref: str
    voice_text: str = ""
    model: str = ""
    mmproj: str = ""
    text: str = ""


class JobIn(BaseModel):
    backend: str = DEFAULTS["backend"]
    input_dir: str
    output_dir: str
    model: str
    mmproj: str
    voice_ref: str = ""
    voice_text: str = ""
    voice_female_ref: str = ""
    voice_female_text: str = ""
    temperature: float = DEFAULTS["temperature"]
    top_k: int = DEFAULTS["top_k"]
    top_p: float = DEFAULTS["top_p"]
    seed: int = DEFAULTS["seed"]
    repeat_penalty: float = DEFAULTS["repeat_penalty"]
    n_predict: int = DEFAULTS["n_predict"]
    ctx: int = DEFAULTS["ctx"]
    ngl: int = DEFAULTS["ngl"]
    mp3_mode: str = DEFAULTS["mp3_mode"]
    mp3_kbps: int = DEFAULTS["mp3_kbps"]
    mp3_vbr_q: int = DEFAULTS["mp3_vbr_q"]
    skip_existing: bool = DEFAULTS["skip_existing"]


def _first(paths: list[str], preferred: str) -> str:
    return preferred if preferred in paths else (paths[0] if paths else preferred)


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/defaults")
def defaults():
    models = [str(p) for p in sorted(MODELS_DIR.glob("*.gguf"))
              if not p.name.startswith("mmproj-")]
    mmprojs = [str(p) for p in sorted(MODELS_DIR.glob("mmproj-*.gguf"))]
    voices = []
    if VOICES_DIR.is_dir():
        for p in sorted(VOICES_DIR.rglob("*.wav")):
            sidecar = p.with_suffix(".txt")
            voices.append({
                "path": str(p),
                "name": str(p.relative_to(VOICES_DIR)),
                "transcript": sidecar.read_text(encoding="utf-8").strip() if sidecar.is_file() else "",
            })
    d = dict(DEFAULTS)
    d["model"] = _first(models, str(MODELS_DIR / "drama3-apex-25tight.gguf"))
    d["mmproj"] = _first(mmprojs, str(MODELS_DIR / "mmproj-drama3-q8_0.gguf"))
    in_folder = lambda v, folder: str(v["name"]).lower().startswith(folder + "\\")
    males = [v["path"] for v in voices if in_folder(v, "male")]
    females = [v["path"] for v in voices if in_folder(v, "female")]
    # если нужных папок нет — оставляем возможность выбрать любой WAV вручную
    if not males:
        males = [v["path"] for v in voices]
    if not females:
        females = [v["path"] for v in voices if v["path"] not in males]
    d["voice_ref"] = _first(males, str(VOICES_DIR / "male" / "M4.wav"))
    d["voice_female_ref"] = _first(females, str(VOICES_DIR / "female" / "F10.wav"))
    return {
        "input_dir": str(BOOKS_IN),
        "output_dir": str(BOOKS_OUT),
        "models": models,
        "mmprojs": mmprojs,
        "voices": voices,
        "defaults": d,
    }


@app.post("/api/pick")
def pick_folder(body: dict):
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        path = filedialog.askdirectory(title="Выберите папку")
        root.destroy()
        return {"path": path or ""}
    except Exception as e:
        return {"path": "", "error": str(e)}


@app.post("/api/preview")
def preview(body: PreviewIn):
    files = discover(Path(body.input_dir))
    out = []
    for f in files:
        try:
            chapters = parse_book(f)
            out.append({"file": f.name, "chapters": len(chapters),
                        "chars": sum(len(c["text"]) for c in chapters),
                        "first": chapters[0]["title"] if chapters else ""})
        except Exception as e:
            out.append({"file": f.name, "error": str(e)})
    return {"files": out}


@app.get("/api/runtime")
def runtime_status():
    return runtime_manager.status()


@app.post("/api/backend")
def set_backend(body: dict):
    backend = body.get("backend", "server")
    if backend in ("cli", "server"):
        manager.backend = backend
    return {"ok": True, "backend": manager.backend}


@app.post("/api/preview_voice")
def preview_voice(body: VoicePreviewIn):
    if manager.busy():
        return Response(status_code=409, content="озвучивание уже идёт")
    ref = Path(body.voice_ref)
    if not ref.is_file():
        return Response(status_code=400, content=f"нет WAV: {ref}")
    tx = body.voice_text.strip()
    if not tx:
        sidecar = ref.with_suffix(".txt")
        if sidecar.is_file():
            tx = sidecar.read_text(encoding="utf-8").strip()
    demo = body.text.strip() or tx or "Расскажите свою историю именно так, как вы её себе представляете."
    if "<|speaker:" not in demo:
        demo = "<|speaker:0|> " + demo
    d = defaults()["defaults"]
    model, mmproj = Path(body.model or d["model"]), Path(body.mmproj or d["mmproj"])
    tmp = ROOT / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    out = tmp / f"voice_{time.time_ns()}.wav"
    try:
        synthesize_cli(demo, ref, tx, out, str(model), str(mmproj),
                       temperature=DEFAULTS["temperature"], seed=DEFAULTS["seed"],
                       n_predict=400)
        return Response(content=out.read_bytes(), media_type="audio/wav")
    except Exception as e:
        return Response(status_code=500, content=str(e))
    finally:
        out.unlink(missing_ok=True)


@app.post("/api/start")
def start(body: JobIn):
    rt = runtime_manager.status()
    if rt["status"] in ("checking", "downloading"):
        return {"ok": False, "message": rt["message"] or "загрузка runtime ещё идёт"}
    if rt["status"] == "error":
        return {"ok": False, "message": f"runtime не готов: {rt['error']}"}
    ok, msg = manager.start(body.model_dump())
    return {"ok": ok, "message": msg}


@app.get("/api/status")
def status():
    return manager.status()


@app.post("/api/cancel")
def cancel():
    manager.cancel()
    return {"ok": True}


@app.post("/api/shutdown")
def shutdown():
    import threading
    import time

    def _do_shutdown():
        manager.server.stop()
        time.sleep(0.5)
        if _uvicorn_server is not None:
            _uvicorn_server.should_exit = True

    threading.Thread(target=_do_shutdown, daemon=True).start()
    return {"ok": True}


@app.get("/api/server")
def server_status():
    m = manager.server
    mode = "llama-server /tts" if manager.backend == "server" else "llama-tts CLI"
    return {"running": True, "mode": mode,
            "model": m.current_model, "mmproj": m.current_mmproj}


if __name__ == "__main__":
    import io
    import sys
    import threading
    import time
    import traceback
    import webbrowser
    import uvicorn

    # в windowed-сборке pythonw не даёт консоль — uvicorn не должен писать в None
    if sys.stdout is None:
        sys.stdout = io.StringIO()
    if sys.stderr is None:
        sys.stderr = io.StringIO()

    try:
        def _open_browser():
            time.sleep(1.5)
            try:
                webbrowser.open("http://127.0.0.1:8765")
            except Exception:
                pass

        runtime_manager.ensure_local_readme()
        threading.Thread(target=_open_browser, daemon=True).start()
        runtime_manager.start_async()
        config = uvicorn.Config(app, host="127.0.0.1", port=8765,
                                log_config=None, access_log=False, log_level="critical")
        _uvicorn_server = uvicorn.Server(config)
        _uvicorn_server.run()
    except Exception:
        (ROOT / "drama3_error.log").write_text(traceback.format_exc(), encoding="utf-8")
        raise
