"""
Очистка литературного мусора: номера страниц, сноски, оглавление, служебные строки в начале и конце файла.

ИСПРАВЛЕНО по сравнению с исходной версией:
  * ОШИБКА с кавычками: две строки replace('"','«') и replace('"','»') заменяли один и тот же символ, поэтому ВСЕ кавычки
    становились открывающими (в присланных данных видно: «Наука«, «Полному собранию ... томах«). По умолчанию кавычки
    теперь не трогаются (normalize_quotes=False); при включении все типографские кавычки приводятся к одному виду '"';
  * регулярное выражение номеров страниц использовало \\s*, которое «съедало» соседние пустые строки (абзацы слипались);
  * сноски вида (3) больше не удаляются (это часто нумерация внутри текста), удаляются только [3] и {3};
  * добавлено удаление служебных строк: ссылки, «Версия 1.0 от…», «Сверка произведена по…», библиографические
    строки издания (в присланных данных они попали в начало текста книги) — только в первых/последних 40 строках.
"""
import re

_FRONT_BACK_PATTERNS = [
    r'^\s*Версия\s+\d',
    r'Сверка произведена',
    r'^\s*(Источник|Издание|Текст издания|OCR|Spell check|Распознавание)\s*[:.]',
    r'Полное собрание сочинений.*\b1[5-9]\d\d\b',
    r'^\s*Т\.\s*\d+\.',
    # библиографическое слово + год в одной короткой строке (так отличаем выходные данные от прозы)
    r'(Издательство|Изд-во|Ленингр\.|отд-ние).*\b1[5-9]\d\d\b|\b1[5-9]\d\d\b.*(Издательство|Изд-во|Ленингр\.|отд-ние)',
    r'^\s*©',
    r'\bISBN\b',
    r'(Übersetzt von|Übersetzung von|Aus dem Russischen|Quelle:|Herausgeber|Verlag\b).*\b1[5-9]\d\d\b',
    r'^\s*(Übersetzt von|Übersetzung von|Quelle:)',
    r'Gutenberg',
]
_FRONT_BACK = re.compile('|'.join(_FRONT_BACK_PATTERNS), re.IGNORECASE)
_URL = re.compile(r'https?://|www\.', re.IGNORECASE)
_QUOTES = str.maketrans({'«': '"', '»': '"', '„': '"', '“': '"', '”': '"', '‟': '"', '‹': "'", '›': "'", '‘': "'", '’': "'"})


class LiteraryNormalizer:
    def __init__(self, remove_pages=True, remove_footnotes=True, normalize_quotes=False,
                 strip_service_lines=True, edge_lines=40):
        self.remove_pages = remove_pages
        self.remove_footnotes = remove_footnotes
        self.normalize_quotes = normalize_quotes
        self.strip_service_lines = strip_service_lines
        self.edge_lines = edge_lines

        # Одиночные числа на отдельной строке (номера страниц); [ \t] вместо \s, чтобы не трогать переносы
        self._page = re.compile(r'(?m)^[ \t]*\d{1,4}[ \t]*$')
        # Сноски в квадратных/фигурных скобках: [1], {2}
        self._foot = re.compile(r'[\[\{]\s*\d{1,3}\s*[\]\}]')
        # Строки оглавления: "Глава 1 ......... 12"
        self._toc = re.compile(r'^.{3,}?\s*\.{4,}\s*\d+\s*$')

    def normalize(self, text: str) -> str:
        if not text:
            return text

        lines = [l for l in text.split('\n') if not self._toc.match(l)]

        if self.strip_service_lines:
            lines = self._strip_service(lines)
        text = '\n'.join(lines)

        if self.remove_pages:
            text = self._page.sub('', text)
        if self.remove_footnotes:
            text = self._foot.sub('', text)

        if self.normalize_quotes:
            text = text.translate(_QUOTES)

        # Дефис в начале строки -> тире (диалоги)
        text = re.sub(r'(?m)^- ', '— ', text)
        text = text.replace('––', '—').replace('--', '—')

        return re.sub(r'\n{3,}', '\n\n', text).strip()

    def _strip_service(self, lines):
        n = len(lines)
        out = []
        for i, ln in enumerate(lines):
            at_edge = i < self.edge_lines or i >= n - self.edge_lines
            if _URL.search(ln):                       # ссылки в прозе не нужны нигде
                continue
            if at_edge and _FRONT_BACK.search(ln) and len(ln) < 300:
                continue
            out.append(ln)
        return out
