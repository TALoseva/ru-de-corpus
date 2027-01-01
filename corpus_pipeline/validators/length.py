"""
Проверка длины текста и соотношения длин параллельной пары.
(Без изменений. Важно: min_words=3 подходит для предложений, но отбросит ВСЕ словарные пары из одного слова;
для словарей этот валидатор не применять.)
"""
import re


class LengthValidator:
    def __init__(self, min_words=3, max_words=10000, min_chars=10):
        self.min_words = min_words
        self.max_words = max_words
        self.min_chars = min_chars

    def validate(self, text: str) -> tuple:
        """Возвращает (is_valid, reasons)."""
        reasons = []
        words = len(re.findall(r'\S+', text))
        chars = len(text)

        if chars < self.min_chars:
            reasons.append(f'слишком коротко: {chars} симв.')
        if words < self.min_words:
            reasons.append(f'мало слов: {words}')
        if words > self.max_words:
            reasons.append(f'слишком длинно: {words} слов')

        return (len(reasons) == 0, reasons)

    def validate_ratio(self, ru: str, de: str, max_ratio=3.0) -> tuple:
        """Проверка соотношения длин (фильтр ratio > 3.0)."""
        w_ru = len(re.findall(r'\S+', ru))
        w_de = len(re.findall(r'\S+', de))

        if w_ru == 0 or w_de == 0:
            return (False, ['пустая сторона пары'])

        ratio = max(w_ru, w_de) / min(w_ru, w_de)
        if ratio > max_ratio:
            return (False, [f'перекос длины: ratio={ratio:.1f}'])

        return (True, [])
