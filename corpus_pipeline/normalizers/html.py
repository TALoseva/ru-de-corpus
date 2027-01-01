"""
Удаление HTML-тегов из текста.

ИСПРАВЛЕНО по сравнению с исходной версией:
  * get_text(separator='\\n') вставлял перенос между КАЖДЫМ элементом, в том числе между <i>, <a>, <span> внутри
    предложения («Er sagte <i>nein</i> und ging» превращалось в три строки). Теперь переносы ставятся только
    после блочных тегов (p, div, h1-h6, li, br);
  * текст разбирается как HTML только при наличии НАСТОЯЩИХ тегов. Раньше любой текст, содержавший «<» и «>»
    (например, «<тихо>»), попадал в парсер и терял эти фрагменты;
  * HTML-сущности раскрываются стандартной функцией html.unescape (вместо ручного словаря из 11 штук).
"""
import re
from html import unescape

from bs4 import BeautifulSoup

_BLOCK = ['p', 'div', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'li', 'tr', 'blockquote', 'section']
_REAL_TAG = re.compile(
    r'</?(?:html|head|body|p|div|span|br|hr|i|b|u|em|strong|a|sup|sub|small|font|center|'
    r'h[1-6]|ul|ol|li|table|tr|td|th|blockquote|section|img|title|meta|link|style|script)\b[^>]*>|<!--.*?-->',
    re.IGNORECASE | re.DOTALL)


class HTMLNormalizer:
    def __init__(self, remove_entities=True):
        self.remove_entities = remove_entities

    def normalize(self, text: str) -> str:
        if not text:
            return text

        if _REAL_TAG.search(text):
            soup = BeautifulSoup(text, 'html.parser')
            for t in soup(['script', 'style']):
                t.decompose()
            for br in soup.find_all('br'):
                br.replace_with('\n')
            for blk in soup.find_all(_BLOCK):
                blk.append('\n')
            text = soup.get_text()          # без separator: внутри предложения ничего не разрывается
        # Если настоящих тегов нет, «<» и «>» остаются как есть (это обычные символы текста)

        if self.remove_entities:
            text = unescape(text)

        return re.sub(r'\n{3,}', '\n\n', text).strip()
