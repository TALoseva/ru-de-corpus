"""
Точная дедупликация на основе MD5-хеша нормализованного текста.
(Без изменений: ошибок не найдено. Передавай в validate() всю пару целиком, как в clean_data.py.)
"""
import hashlib


class DuplicateValidator:
    def __init__(self):
        self._seen = set()

    def validate(self, text: str) -> tuple:
        norm = ' '.join(text.lower().split())
        h = hashlib.md5(norm.encode('utf-8')).hexdigest()

        if h in self._seen:
            return (False, ['дубликат'])

        self._seen.add(h)
        return (True, [])

    def reset(self):
        self._seen.clear()
