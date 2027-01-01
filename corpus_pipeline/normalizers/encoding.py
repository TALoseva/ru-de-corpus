"""
Автоопределение и исправление кодировки текста.

ИСПРАВЛЕНО по сравнению с исходной версией:
  * chardet может вернуть encoding=None -> раньше был TypeError; теперь это обработано;
  * сначала пробуем строгий UTF-8 (если файл корректный UTF-8, то это почти наверняка он);
  * догадка chardet больше не принимается на веру (он путает cp1251 с windows-1252): она лишь один из кандидатов;
  * выбор среди однобайтных кодировок идёт по доле самых частых русских букв (о, е, а, и, н, т, с, р, в, л, к),
    а не по «есть хоть одна русская буква»;
  * проверка на «кракозябры» теперь строгая: текст «чинится» только если обратное
    преобразование cp1251 -> UTF-8 проходит без потерь (раньше errors='ignore' молча выбрасывал символы).
"""
import codecs
import re

try:
    import chardet
except ImportError:  # chardet необязателен
    chardet = None

_CYR_LOWER = re.compile(r'[а-яё]')
_CYR_ANY = re.compile(r'[а-яёА-ЯЁ]')


class EncodingNormalizer:
    def __init__(self, target_encoding='utf-8'):
        self.target_encoding = target_encoding
        # Кандидаты для русских текстов; для немецких — cp1252 / latin-1
        self._fallback_encodings = ['cp1252', 'cp1251', 'koi8-r', 'cp866', 'iso-8859-5', 'iso-8859-1']

    def normalize(self, text: str = '', raw_bytes: bytes = None) -> str:
        """Если переданы raw_bytes — определяем кодировку и декодируем, иначе чиним кракозябры в text."""
        if raw_bytes is not None:
            return self._decode_bytes(raw_bytes)
        if text and self._looks_like_mojibake(text):
            return self._fix_mojibake(text)
        return text

    # ------------------------------------------------------------------ bytes
    def _decode_bytes(self, raw_bytes: bytes) -> str:
        if raw_bytes.startswith(codecs.BOM_UTF8):
            return raw_bytes.decode('utf-8-sig')
        try:
            return raw_bytes.decode('utf-8')
        except UnicodeDecodeError:
            pass

        detected = chardet.detect(raw_bytes) if chardet else {}
        guess = detected.get('encoding')              # может быть None!
        confidence = detected.get('confidence') or 0

        # chardet часто ошибается (cp1251 принимает за windows-1252), поэтому его догадка — лишь ОДИН из кандидатов;
        # выбор делает проверка «получился ли правдоподобный русский/немецкий текст»
        candidates = ([guess] if guess and confidence >= 0.5 else []) + self._fallback_encodings
        seen, best_text, best_score = set(), None, -1.0
        for enc in candidates:
            if enc.lower() in seen:
                continue
            seen.add(enc.lower())
            try:
                cand = raw_bytes.decode(enc)
            except (UnicodeDecodeError, LookupError):
                continue
            score = self._plausibility(cand)
            if score > best_score:              # строго «больше»: при равенстве остаётся более ранний кандидат
                best_text, best_score = cand, score
        if best_text is not None:
            return best_text
        return raw_bytes.decode('utf-8', errors='replace')

    # самые частые буквы русского языка: в верной раскодировке они дают около 70% всех кириллических букв
    _COMMON_RU = set('оеаинтсрвлк')

    @classmethod
    def _plausibility(cls, text: str) -> float:
        """Для текстов с кириллицей: доля самых частых русских букв среди кириллических.
        (Раньше считалась доля строчных букв, но неверные раскодировки тоже дают строчные буквы.)"""
        letters = [ch for ch in text.lower() if 'а' <= ch <= 'я' or ch == 'ё']
        if len(letters) > 0.2 * max(len(text), 1):
            return sum(1 for ch in letters if ch in cls._COMMON_RU) / len(letters)
        return 0.3  # не кириллица (например немецкий, либо неверная раскодировка русского в Latin-1): ниже любого правдоподобного русского текста

    # --------------------------------------------------------------- mojibake
    @staticmethod
    def _try_repair(text: str):
        """UTF-8, ошибочно прочитанный как cp1251: encode('cp1251') -> decode('utf-8'). Возвращает None при потере данных."""
        try:
            return text.encode('cp1251').decode('utf-8')
        except (UnicodeEncodeError, UnicodeDecodeError):
            return None

    def _looks_like_mojibake(self, text: str) -> bool:
        sample = text[:200000]
        fixed = self._try_repair(sample)
        # Нормальный русский текст при такой операции почти никогда не превращается в валидный UTF-8
        return fixed is not None and fixed != sample and bool(_CYR_ANY.search(fixed))

    def _fix_mojibake(self, text: str) -> str:
        fixed = self._try_repair(text)
        return fixed if fixed is not None else text
