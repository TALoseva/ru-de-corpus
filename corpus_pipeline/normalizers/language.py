"""
Языковая специфика: замена ё/ß и (по желанию) приведение дореформенной орфографии к современной.

ИСПРАВЛЕНО: в docstring исходной версии обещалась обработка дореформенной орфографии, но кода для неё не было.
Теперь есть простая версия (normalize_prereform=True): ѣ->е, і->и, ѳ->ф, ѵ->и и удаление «ъ» на конце слов.
Она не исправляет лексические различия, но убирает самые частые символы, на которых ломается LaBSE.
По умолчанию всё выключено, чтобы не менять оригинальный текст без необходимости.
"""
import re

_PREREFORM = str.maketrans({'ѣ': 'е', 'Ѣ': 'Е', 'і': 'и', 'І': 'И', 'ѳ': 'ф', 'Ѳ': 'Ф', 'ѵ': 'и', 'Ѵ': 'И'})
_FINAL_HARD_SIGN = re.compile(r'(?<=[бвгджзклмнпрстфхцчшщБВГДЖЗКЛМНПРСТФХЦЧШЩ])[ъЪ](?![а-яёА-ЯЁ])')


class LanguageNormalizer:
    def __init__(self, language='auto', normalize_yo=False, normalize_eszett=False, normalize_prereform=False):
        self.language = language.lower()
        self.normalize_yo = normalize_yo
        self.normalize_eszett = normalize_eszett
        self.normalize_prereform = normalize_prereform

    def normalize(self, text: str) -> str:
        if not text:
            return text

        lang = self.language
        if lang == 'auto':
            lang = self._detect(text)

        if lang == 'ru':
            if self.normalize_prereform:
                text = _FINAL_HARD_SIGN.sub('', text.translate(_PREREFORM))
            if self.normalize_yo:
                text = text.replace('ё', 'е').replace('Ё', 'Е')
        elif lang == 'de':
            if self.normalize_eszett:
                text = text.replace('ß', 'ss')

        return text

    def _detect(self, text: str) -> str:
        cyr = len(re.findall(r'[а-яёА-ЯЁ]', text))
        lat = len(re.findall(r'[a-zA-ZäöüßÄÖÜ]', text))
        return 'ru' if cyr > lat else 'de'
