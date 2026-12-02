"""Очередь задач озвучивания и прогресс для веб-UI."""
import re
import tempfile
import threading
import time
import wave
from datetime import datetime
from pathlib import Path

from book_parser import discover, parse_book
from config import DEFAULTS
from tts_client import ServerManager, concat_wavs, synthesize, to_mp3

INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def split_for_tts(text: str, limit: int = 1200) -> list[str]:
    """Длинная глава режется на куски: на prompts >~1500 знаков Drama 3
    превращает чтение и начинает галлюцинировать в конце."""
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    parts, cur = [], ""
    for p in paras:
        if cur and len(cur) + len(p) + 2 > limit:
            parts.append(cur)
            cur = ""
        cur = (cur + "\n\n" + p).strip()
    if cur:
        parts.append(cur)
    return parts or [text]


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / w.getframerate()


def safe_name(s: str, limit: int = 70) -> str:
    s = INVALID.sub("", s).strip().strip(".")
    return (s[:limit] or "chapter").replace("\n", " ")


class JobManager:
    def __init__(self):
        self.server = ServerManager()
        self.backend = DEFAULTS["backend"]
        self.state = {
            "status": "idle", "book": "", "chapter": "", "index": 0,
            "total": 0, "done": 0, "skipped": 0, "log": [],
            "chunks_total": 0, "chunks_done": 0,
            "process_seconds": 0.0, "audio_seconds": 0.0, "rtf": None,
            "eta_seconds": None,
        }
        self._cancel = threading.Event()
        self._lock = threading.Lock()

    def _log(self, msg: str):
        with self._lock:
            self.state["log"].append(f"{datetime.now():%H:%M:%S}  {msg}")
            self.state["log"] = self.state["log"][-200:]

    def status(self):
        with self._lock:
            s = dict(self.state, log=list(self.state["log"]))
        if s["status"] in ("starting", "running"):
            done = s["chunks_done"]
            remaining = max(0, s["chunks_total"] - done)
            s["eta_seconds"] = (s["process_seconds"] / done * remaining) if done else None
        if s["audio_seconds"] > 0:
            s["rtf"] = s["process_seconds"] / s["audio_seconds"]
        return s

    def cancel(self):
        self._cancel.set()
        self._log("отмена запрошена")

    def busy(self):
        return self.state["status"] in ("starting", "running")

    def start(self, cfg: dict):
        if self.busy():
            return False, "уже идёт задача"
        self.backend = cfg.get("backend", "cli")
        self._cancel.clear()
        with self._lock:
            self.state.update(status="starting", book="", chapter="", index=0,
                              total=0, done=0, skipped=0, log=[],
                              chunks_total=0, chunks_done=0,
                              process_seconds=0.0, audio_seconds=0.0,
                              rtf=None, eta_seconds=None)
        threading.Thread(target=self._run, args=(cfg,), daemon=True).start()
        return True, "started"

    def _run(self, cfg: dict):
        tmp = Path(tempfile.mkdtemp(prefix="drama3_tts_"))
        try:
            self.server.current_model = cfg["model"]
            self.server.current_mmproj = cfg["mmproj"]
            if self.backend == "server":
                ok, msg = self.server.start(cfg["model"], cfg["mmproj"],
                                            int(cfg.get("ctx", 4096)), int(cfg.get("ngl", 99)))
                if not ok:
                    raise RuntimeError(f"llama-server: {msg}")
                self._log(f"движок: llama-server /tts, {Path(cfg['model']).name}")
            else:
                self._log(f"движок: llama-tts CLI, {Path(cfg['model']).name}")

            input_dir, output_dir = Path(cfg["input_dir"]), Path(cfg["output_dir"])
            files = discover(input_dir)
            if not files:
                raise RuntimeError(f"в {input_dir} нет .txt/.fb2/.zip")
            books = [(f, parse_book(f)) for f in files]
            total = sum(len(cs) for _, cs in books)
            chunks_total = sum(len(split_for_tts(ch["text"].strip()))
                               for _, cs in books for ch in cs)
            with self._lock:
                self.state["total"] = total
                self.state["chunks_total"] = chunks_total
                self.state["status"] = "running"

            ref = Path(cfg["voice_ref"]) if cfg.get("voice_ref") else None
            ref_text = cfg.get("voice_text", "")
            if ref and not ref_text:
                sidecar = ref.with_suffix(".txt")
                if sidecar.is_file():
                    ref_text = sidecar.read_text(encoding="utf-8").strip()

            n = 0
            for path, chapters in books:
                if self._cancel.is_set():
                    break
                book_out = output_dir / safe_name(path.stem)
                book_out.mkdir(parents=True, exist_ok=True)
                with self._lock:
                    self.state["book"] = path.name
                self._log(f"книга: {path.name} — глав: {len(chapters)}")
                for ci, ch in enumerate(chapters, 1):
                    if self._cancel.is_set():
                        break
                    n += 1
                    title = ch["title"] or f"Глава {ci}"
                    with self._lock:
                        self.state.update(index=n, chapter=title[:80])
                    mp3 = book_out / f"{ci:03d}_{safe_name(title)}.mp3"
                    parts = split_for_tts(ch["text"].strip())
                    if cfg.get("skip_existing") and mp3.exists() and mp3.stat().st_size > 1000:
                        with self._lock:
                            self.state["skipped"] += 1
                            self.state["done"] += 1
                            self.state["chunks_done"] += len(parts)
                        self._log(f"пропуск {mp3.name}")
                        continue
                    wavs = []
                    t0 = time.time()
                    for j, part in enumerate(parts, 1):
                        if "<|speaker:" not in part:
                            part = "<|speaker:0|> " + part
                        wav = tmp / f"{n:04d}_{j:02d}.wav"
                        synthesize(
                            part, ref, ref_text, wav,
                            backend=self.backend,
                            model=cfg["model"], mmproj=cfg["mmproj"],
                            ctx=int(cfg.get("ctx", 4096)), ngl=int(cfg.get("ngl", 99)),
                            temperature=float(cfg.get("temperature", 1.0)),
                            top_k=int(cfg.get("top_k", 0)),
                            top_p=float(cfg.get("top_p", 1.0)),
                            seed=int(cfg.get("seed", 42)),
                            repeat_penalty=float(cfg.get("repeat_penalty", 1.0)),
                            n_predict=int(cfg.get("n_predict", 3500)),
                        )
                        wavs.append(wav)
                        with self._lock:
                            self.state["chunks_done"] += 1
                    joined = tmp / f"{n:04d}_joined.wav"
                    concat_wavs(wavs, joined)
                    to_mp3(joined, mp3, mode=cfg.get("mp3_mode", "cbr"),
                           kbps=int(cfg.get("mp3_kbps", 128)),
                           vbr_q=int(cfg.get("mp3_vbr_q", 4)))
                    elapsed = time.time() - t0
                    audio = wav_duration(joined)
                    for w in wavs + [joined]:
                        w.unlink(missing_ok=True)
                    with self._lock:
                        self.state["done"] += 1
                        self.state["process_seconds"] += elapsed
                        self.state["audio_seconds"] += audio
                    self._log(f"{mp3.name} — {len(parts)} куска, {elapsed:.1f} с")
            with self._lock:
                self.state["status"] = "cancelled" if self._cancel.is_set() else "done"
            if self.state["audio_seconds"] > 0:
                rtf = self.state["process_seconds"] / self.state["audio_seconds"]
                self._log(f"RTF = {rtf:.3f}  (обработано {self.state['audio_seconds']:.0f} с аудио)")
            self._log("готово" if not self._cancel.is_set() else "отменено")
        except Exception as e:
            with self._lock:
                self.state["status"] = "error"
            self._log(f"ОШИБКА: {e}")
        finally:
            tmp.mkdir(parents=True, exist_ok=True)
            for f in tmp.glob("*.wav"):
                f.unlink(missing_ok=True)
