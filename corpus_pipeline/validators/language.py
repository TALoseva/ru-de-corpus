"""
Проверка соответствия текста ожидаемому языку.
(Без изменений. Ограничение: проверяет только алфавит, то есть отличает русский от немецкого,
но не отличает немецкий от английского/французского. Для этого нужен fasttext.)
"""
import re


class LanguageValidator:
    def __init__(self, expected='ru', min_confidence=0.6):
        self.expected = expected.lower()
        self.min_confidence = min_confidence

    def validate(self, text: str) -> tuple:
        cyr = len(re.findall(r'[а-яёА-ЯЁ]', text))
        lat = len(re.findall(r'[a-zA-ZäöüßÄÖÜ]', text))
        total = cyr + lat

        if total == 0:
            return (False, ['нет букв'])

        if self.expected == 'ru':
            conf = cyr / total
        else:
            conf = lat / total

        if conf < self.min_confidence:
            return (False, [f'язык не совпадает: уверенность {conf:.2f}'])

        return (True, [])
