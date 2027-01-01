from pathlib import Path
import shutil
from bs4 import BeautifulSoup
from ebooklib import epub
import ebooklib

RAW = Path("data/raw/literary")
BIN = Path("data/raw/literary_bin")

def epub_to_text(p):
    book = epub.read_epub(str(p))
    parts = []
    for item in book.get_items_of_type(ebooklib.ITEM_DOCUMENT):
        soup = BeautifulSoup(item.get_content(), "html.parser")
        for t in soup(["script", "style", "nav", "a", "img", "image"]):
            t.decompose()
        parts.append(soup.get_text("\n"))
    return "\n".join(parts)

def fb2_to_text(p):
    soup = BeautifulSoup(p.read_bytes(), "xml")
    for t in soup(["binary", "stylesheet", "image"]):
        t.decompose()
    out = []
    for el in soup.find_all(["p", "v", "title"]):
        s = el.get_text(" ").strip()
        if s:
            out.append(s)
    return "\n\n".join(out)

converted = 0
for src in sorted(RAW.rglob("*")):
    if src.suffix.lower() not in (".epub", ".fb2", ".fb"):
        continue
    txt = src.with_suffix(".txt")
    try:
        text = epub_to_text(src) if src.suffix.lower() == ".epub" else fb2_to_text(src)
    except Exception as e:
        print(f"ОШИБКА {src.name}: {e}")
        continue
    txt.write_text(text, encoding="utf-8")
    # переносим оригинал в bin
    dst_dir = BIN / src.relative_to(RAW).parent
    dst_dir.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dst_dir / src.name))
    print(f"✅ {src.relative_to(RAW)} -> {txt.name}  ({len(text)} симв.)")
    converted += 1

print(f"\nВсего конвертировано: {converted}")
