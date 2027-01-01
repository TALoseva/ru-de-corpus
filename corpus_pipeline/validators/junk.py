"""
Ловит мусор: HTML-теги, URL, email, битые символы. Ослабленная версия для литературных текстов.

ИСПРАВЛЕНО: в списке допустимых символов не было типографских кавычек “ ” ‘ ’ ‚, апострофа ', тире –,
символов ‹ › ¿ ¡ №. Немецкие тексты с „ “ или апострофами засчитывались как «мусор».
"""
import re


class JunkValidator:
    def __init__(self, max_junk_ratio=0.15, check_urls=False, check_email=False):
        self.max_junk_ratio = max_junk_ratio
        self.check_urls = check_urls  # Отключено по умолчанию для литературы
        self.check_email = check_email  # Отключено по умолчанию
        self._tag = re.compile(r'<[^>]+>')
        self._url = re.compile(r'https?://|www\.', re.IGNORECASE)
        self._email = re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]+')
        # Разрешены буквы/цифры/пробелы, обычная пунктуация, все виды кавычек и тире, многоточие, №, ¿ ¡
        self._junk = re.compile(
            r"[^\w\s.,!?;:\-\(\)\[\]{}«»\"'„“”‘’‚‹›—–…/\\@#$%^&*+=~`<>·•№¿¡°]"
        )

    def validate(self, text: str) -> tuple:
        reasons = []

        # HTML-теги — всегда проверяем
        if self._tag.search(text):
            reasons.append('остались HTML-теги')

        # URL и email — только если включено
        if self.check_urls and self._url.search(text):
            reasons.append('URL в тексте')
        if self.check_email and self._email.search(text):
            reasons.append('email в тексте')

        # Доля мусорных символов
        if text:
            junk = len(self._junk.findall(text)) / len(text)
            if junk > self.max_junk_ratio:
                reasons.append(f'много мусора: {junk:.2%} (порог: {self.max_junk_ratio:.2%})')

        return (len(reasons) == 0, reasons)
