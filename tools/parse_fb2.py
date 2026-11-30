"""Вытягивает чистый текст из fb2-книг для imatrix-калибровки."""
import html
import os
import re
from pathlib import Path

SRC = Path(r"E:\drama-build\calib_extra")
DST = Path(r"E:\drama-build\calib_books")
DST.mkdir(parents=True, exist_ok=True)

tag = re.compile(r"<[^>]+>", re.S)
para = re.compile(r"<p(?:\s[^>]*)?>(.*?)</p>", re.S | re.I)

for p in sorted(SRC.glob("*.fb2")):
    raw = p.read_bytes()
    for enc in ("utf-8", "cp1251"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = raw.decode("utf-8", errors="replace")
    body = re.search(r"<body(?:\s[^>]*)?>(.*?)</body>", text, re.S | re.I)
    if body:
        text = body.group(1)
    chunks = []
    for m in para.finditer(text):
        s = html.unescape(tag.sub("", m.group(1)))
        s = re.sub(r"\s+", " ", s).strip()
        if len(s) >= 40:
            chunks.append(s)
    out = DST / (p.stem + ".txt")
    out.write_text("\n\n".join(chunks), encoding="utf-8")
    print(f"{p.name:60s} paras={len(chunks):6d} chars={out.stat().st_size:8d}")
    print("   ", chunks[0][:180] if chunks else "(empty)")
