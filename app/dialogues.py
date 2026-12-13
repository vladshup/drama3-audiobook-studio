"""Разметка реплик ♂/♀ (как в TinyVanya), но с выбором референсных голосов."""
import re

MALE, FEMALE = "♂", "♀"


def split_for_tts(text: str, limit: int = 1200) -> list[str]:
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


def split_voiced(text: str, limit: int = 1200) -> list[tuple[str, str]]:
    """Вернуть `(M|F, текст)`. Метка снимается; без метки — предыдущий голос."""
    segments: list[tuple[str | None, str]] = []
    # режем прямо перед меткой: после обработки текста метка может быть в середине потока
    for piece in re.split(r"(?=[♂♀])", text.strip()):
        mark = None
        if piece[:1] in (MALE, FEMALE):
            mark = "M" if piece[0] == MALE else "F"
            piece = piece[1:].strip()
        for part in split_for_tts(piece, limit):
            segments.append((mark, part))

    out: list[tuple[str, str]] = []
    voice, cur = "M", ""
    for mark, part in segments:
        v = mark if mark else voice
        if cur and (v != voice or len(cur) + len(part) + 2 > limit):
            out.append((voice, cur))
            cur = ""
        cur = (cur + "\n\n" + part) if cur else part
        voice = v
    if cur:
        out.append((voice, cur))
    return out or [("M", text.strip())]
