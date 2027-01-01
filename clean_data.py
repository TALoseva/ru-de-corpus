"""Очистка построчных параллельных корпусов (OPUS и News-Commentary) -> data/interim/cleaned_pairs.tsv

ИСПРАВЛЕНО по сравнению с присланной версией:
  * удалён мёртвый код в тройных кавычках (старая версия функции) — он только путал;
  * добавлены фильтры «одинаковые стороны» и «числа не совпадают»;
  * в выход добавлены колонки doc_id (блок из 200 подряд идущих строк) и score — формат единый для всех скриптов
    (см. corpus_pipeline/tsv_format.py);
  * News-Commentary обрабатывается здесь же (ingest_news.py больше не нужен): те же фильтры, что и для остальных;
  * считается статистика по причинам отбраковки.
"""
import re
from collections import Counter
from pathlib import Path

from corpus_pipeline.tsv_format import format_row
from corpus_pipeline.validators import (DuplicateValidator, JunkValidator, LanguageValidator,
                                        LengthValidator)

CORPORA = {
    'Tatoeba': ('data/raw/opus_tatoeba/tatoeba.ru', 'data/raw/opus_tatoeba/tatoeba.de'),
    'WikiMatrix': ('data/raw/opus_wikimatrix/wikimatrix.ru', 'data/raw/opus_wikimatrix/wikimatrix.de'),
    'TED2020': ('data/raw/opus_ted2020/ted2020.ru', 'data/raw/opus_ted2020/ted2020.de'),
    'QED': ('data/raw/opus_qed/qed.ru', 'data/raw/opus_qed/qed.de'),
    'NewsCommentary': ('data/raw/opus_news_commentary/news_commentary.ru',
                       'data/raw/opus_news_commentary/news_commentary.de'),
}
OUTPUT_FILE = Path('data/interim/cleaned_pairs.tsv')
BLOCK = 200  # сколько подряд идущих строк считаем одним «документом» при разбиении train/val/test

_DIGITS = re.compile(r'\d+')


def clean_text(text: str) -> str:
    """Для построчных данных: схлопываем любые пробельные символы (в том числе табы)."""
    return re.sub(r'\s+', ' ', text).strip()


def digits_match(ru: str, de: str) -> bool:
    """Если в обеих сторонах есть числа, наборы чисел должны совпадать (иначе это обычно не пара)."""
    a, b = set(_DIGITS.findall(ru)), set(_DIGITS.findall(de))
    return not a or not b or a == b


class PairCleaner:
    """Применяет все проверки к паре и возвращает причину отбраковки (или None)."""

    def __init__(self):
        self.length = LengthValidator(min_words=3, max_words=100)
        self.lang_ru = LanguageValidator(expected='ru')
        self.lang_de = LanguageValidator(expected='de')
        self.junk = JunkValidator()
        self.dup = DuplicateValidator()  # общий для всех корпусов: порядок в CORPORA = приоритет

    def reason(self, ru: str, de: str):
        if not ru or not de:
            return 'пустая строка'
        if not (self.length.validate(ru)[0] and self.length.validate(de)[0]):
            return 'длина'
        if not (self.lang_ru.validate(ru)[0] and self.lang_de.validate(de)[0]):
            return 'язык'
        if not (self.junk.validate(ru)[0] and self.junk.validate(de)[0]):
            return 'мусор'
        if ru.lower() == de.lower():
            return 'одинаковые стороны'
        if not self.length.validate_ratio(ru, de, max_ratio=3.0)[0]:
            return 'перекос длины'
        if not digits_match(ru, de):
            return 'числа не совпадают'
        if not self.dup.validate(ru + ' ||| ' + de)[0]:
            return 'дубликат'
        return None


def main():
    print('Начинаем очистку и фильтрацию параллельных корпусов...\n')
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    cleaner = PairCleaner()
    total_read = total_saved = 0

    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f_out:
        for name, (ru_path, de_path) in CORPORA.items():
            if not Path(ru_path).exists() or not Path(de_path).exists():
                print(f'Пропуск {name}: файлы не найдены ({ru_path})')
                continue
            print(f'Обработка {name}...')
            reasons, read, saved = Counter(), 0, 0
            with open(ru_path, encoding='utf-8') as f_ru, open(de_path, encoding='utf-8') as f_de:
                for idx, (ru_line, de_line) in enumerate(zip(f_ru, f_de)):
                    read += 1
                    ru, de = clean_text(ru_line), clean_text(de_line)
                    why = cleaner.reason(ru, de)
                    if why:
                        reasons[why] += 1
                        continue
                    # номер блока считаем по ИСХОДНОЙ позиции строки, чтобы соседи оставались вместе
                    f_out.write(format_row(name, ru, de, f'{name}:blk{idx // BLOCK:06d}'))
                    saved += 1
            total_read += read
            total_saved += saved
            print(f'  прочитано {read}, сохранено {saved}; отброшено по причинам: {dict(reasons)}')

    print(f'\nГотово. Всего прочитано: {total_read}, сохранено: {total_saved}')
    print(f'Результат: {OUTPUT_FILE}')


if __name__ == '__main__':
    main()
