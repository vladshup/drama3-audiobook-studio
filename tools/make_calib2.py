"""Итоговая калибровка: TTS-промпты + уникальные отрывки из 6 книг."""
import glob
import os
import random
from pathlib import Path

ROOT = Path(r"C:\drama-llama")
BOOKS = Path(r"E:\drama-build\calib_books")
OUT = Path(r"E:\drama-build\calib.txt")

# Космобиолухи намеренно недоиспользован: много неологизмов, не целевой домен
WEIGHTS = {
    "01 - Космобиолухи.txt": 30_000,
    "_Регистрация_.txt": 90_000,
    "Безработный робот.txt": 74_000,
    "Жена бога.txt": 52_000,
    "Приключения майора Звягина.  Роман воспитания.txt": 120_000,
    "Хайнлайн. Звёздный десант.txt": 120_000,
}

blocks = []
for pat in ["texts\\chunks\\mytest_*.txt", "texts\\stress.txt", "texts\\dialog.txt",
            "texts\\clone.txt", "texts\\clone_2lines.txt", "Voices\\M4.txt"]:
    for p in sorted(glob.glob(str(ROOT / pat))):
        t = Path(p).read_text(encoding="utf-8").strip()
        if t and "<|speaker:" not in t:
            t = "<|speaker:0|> " + t
        blocks.append(t)

parts = blocks * 3
rng = random.Random(42)
for name, target in WEIGHTS.items():
    path = BOOKS / name
    paras = [x.strip() for x in path.read_text(encoding="utf-8").split("\n\n") if x.strip()]
    idx = list(range(len(paras)))
    rng.shuffle(idx)
    chosen, total = [], 0
    for i in idx:
        if total >= target:
            break
        chosen.append((i, paras[i]))
        total += len(paras[i])
    chosen.sort()
    parts.append("\n\n".join(p for _, p in chosen))
    print(f"{name[:40]:40s} {total/1000:6.1f}k chars")

OUT.write_text("\n\n".join(parts) + "\n", encoding="utf-8")
print("TOTAL", OUT.stat().st_size, "bytes")
