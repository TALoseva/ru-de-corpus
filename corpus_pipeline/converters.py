"""Конвертация FB2 и EPUB в обычный текст (абзацы разделены пустой строкой).

ИСПРАВЛЕНО по сравнению с convert_fb2.py / extract_epub.py / convert_all_laterary.py:
  FB2:
    * файл читается как БАЙТЫ: кодировку берёт парсер из XML-заголовка. Раньше encoding='utf-8' падал на
      FB2 в windows-1251 (их много);
    * берутся только <p> из основного тела книги. Раньше попадали аннотация, данные об издании и ПРИМЕЧАНИЯ
      (<body name="notes">), которые потом выравнивались как часть текста.
  EPUB:
    * get_text(separator='\\n\\n') вставлял пустую строку между каждым элементом, в том числе внутри предложения
      («Er sagte <i>nein</i> und ging» -> три абзаца). Теперь текст собирается по блочным тегам;
    * пропускаются навигация/оглавление и служебные страницы.
"""
import re
from typing import List

from bs4 import BeautifulSoup

_BLOCKS = ['p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'li', 'blockquote']
_WS = re.compile(r'\s+')


def fb2_to_text(raw: bytes) -> str:
    soup = BeautifulSoup(raw, 'xml')
    paragraphs: List[str] = []
    for body in soup.find_all('body'):
        if (body.get('name') or '').lower() in ('notes', 'comments'):
            continue
        for p in body.find_all('p'):
            t = _WS.sub(' ', p.get_text()).strip()
            if t:
                paragraphs.append(t)
    return '\n\n'.join(paragraphs)


def html_to_paragraphs(content) -> List[str]:
    """content — строка или байты HTML одной главы EPUB."""
    soup = BeautifulSoup(content, 'html.parser')
    for t in soup(['script', 'style']):
        t.decompose()
    for br in soup.find_all('br'):
        br.replace_with('\n')
    paragraphs = []
    for el in soup.find_all(_BLOCKS):
        if el.name in ('blockquote', 'li') and el.find('p'):
            continue  # внутри есть абзацы, они будут взяты отдельно (иначе дубли)
        t = _WS.sub(' ', el.get_text()).strip()
        if t:
            paragraphs.append(t)
    if not paragraphs:  # запасной вариант: в документе нет блочных тегов
        t = _WS.sub(' ', soup.get_text()).strip()
        if t:
            paragraphs.append(t)
    return paragraphs


def epub_to_text(path, min_chars: int = 200) -> str:
    import ebooklib
    from ebooklib import epub

    book = epub.read_epub(str(path))
    chapters: List[str] = []
    for item in book.get_items_of_type(ebooklib.ITEM_DOCUMENT):
        if isinstance(item, epub.EpubNav):
            continue
        paras = html_to_paragraphs(item.get_content())
        if sum(len(p) for p in paras) >= min_chars:   # обложки, титулы и пустые страницы пропускаем
            chapters.append('\n\n'.join(paras))
    return '\n\n'.join(chapters)
