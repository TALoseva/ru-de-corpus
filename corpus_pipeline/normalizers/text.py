"""
Базовая нормализация: Unicode, невидимые символы, пробелы и переносы.
ВАЖНО: переносы строк (\\n) НЕ схлопываются в пробелы, чтобы сохранить абзацы.
(Файл без изменений по сравнению с присланным: ошибок не найдено.)
"""
import re
import unicodedata


class TextNormalizer:
    def __init__(self, collapse_newlines=True, remove_invisible=True):
        self.collapse_newlines = collapse_newlines
        self.remove_invisible = remove_invisible
        self._invisible = re.compile(r'[\u200b\u200c\u200d\ufeff\u00ad\u2060]')
        self._nbsp = re.compile(r'\u00a0')

    def normalize(self, text: str) -> str:
        if not text:
            return text

        # 1. Unicode нормализация (NFC)
        text = unicodedata.normalize('NFC', text)

        # 2. Удаление невидимых символов
        if self.remove_invisible:
            text = self._invisible.sub('', text)

        # 3. Неразрывный пробел -> обычный
        text = self._nbsp.sub(' ', text)

        # 4. Нормализация переносов строк (CRLF -> LF)
        text = text.replace('\r\n', '\n').replace('\r', '\n')

        if self.collapse_newlines:
            # Схлопываем 3+ переноса в 2 (сохраняем абзацы)
            text = re.sub(r'\n{3,}', '\n\n', text)

        # 5. Внутри строк: табы -> пробел, множественные пробелы -> один
        lines = [re.sub(r'[ \t]+', ' ', ln).strip() for ln in text.split('\n')]

        return '\n'.join(lines).strip()
