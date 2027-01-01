"""Очистка литературных текстов: data/interim/literary -> data/processed/literary (по одному .txt на каждую версию книги).

ГЛАВНОЕ ИСПРАВЛЕНИЕ. В присланной версии этот скрипт записывал в data/aligned/literary_pairs.jsonl ПО ОДНОЙ записи на КНИГУ:
весь русский текст и весь немецкий текст в полях ru_text / de_text, с придуманными alignment_score=0.95 и split='test'.
Это не пары предложений, поэтому такие записи нельзя использовать ни для обучения, ни для оценки; к тому же все книги целиком
попадали в test. Выравнивание по предложениям делали отдельные скрипты, но они читали СЫРЫЕ файлы из data/raw/literary,
минуя очистку. Теперь цепочка одна:

    convert_all_literary.py -> clean_literary.py -> align_literary.py (читает data/processed/literary)

Этот скрипт только чистит тексты и пишет отчёт data/processed/literary/_report.csv.
"""
import csv
from pathlib import Path

from corpus_pipeline.normalizers import (EncodingNormalizer, GutenbergNormalizer, HTMLNormalizer,
                                         LanguageNormalizer, LiteraryNormalizer, TextNormalizer)
from corpus_pipeline.validators import JunkValidator, LanguageValidator, LengthValidator

INPUT_DIR = Path('data/interim/literary')
OUTPUT_DIR = Path('data/processed/literary')


def clean_literary_text(raw_bytes: bytes, language: str) -> str:
    text = EncodingNormalizer().normalize(raw_bytes=raw_bytes)
    text = TextNormalizer().normalize(text)
    text = HTMLNormalizer().normalize(text)
    text = GutenbergNormalizer().normalize(text)
    text = LiteraryNormalizer().normalize(text)
    # normalize_prereform=True включай только для текстов дореформенной орфографии
    text = LanguageNormalizer(language=language).normalize(text)
    return text


def validate(text: str, lang: str):
    reasons = []
    ok, r = LengthValidator(min_words=200, max_words=2_000_000).validate(text)   # max_words большой: романы бывают длинными
    reasons += [f'длина: {x}' for x in r]
    ok, r = LanguageValidator(expected=lang, min_confidence=0.7).validate(text)
    reasons += [f'язык: {x}' for x in r]
    ok, r = JunkValidator(max_junk_ratio=0.05).validate(text)
    reasons += [f'мусор: {x}' for x in r]
    return reasons


def main():
    print('Начинаем очистку литературных текстов...')
    if not INPUT_DIR.exists():
        print(f'Папка {INPUT_DIR} не найдена. Сначала запусти convert_all_literary.py')
        return
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    files = sorted(INPUT_DIR.rglob('*.txt'))
    rows = []
    cleaned = {}
    for path in files:
        low = path.name.lower()
        lang = 'ru' if '.ru.' in low else 'de' if '.de.' in low else None
        if lang is None:
            continue
        text = clean_literary_text(path.read_bytes(), lang)
        out = OUTPUT_DIR / path.relative_to(INPUT_DIR)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding='utf-8')
        reasons = validate(text, lang)
        words = len(text.split())
        base = path.name[: low.rfind(f'.{lang}.')]
        cleaned[(path.parent, base, lang)] = words
        rows.append({'file': str(path.relative_to(INPUT_DIR)), 'lang': lang, 'words': words,
                     'problems': '; '.join(reasons)})
        print(f'  {path.name}: {words} слов' + (f'  ПРОБЛЕМЫ: {"; ".join(reasons)}' if reasons else ''))

    # Проверка комплектности и соотношения длин ru/de (для перевода обычно около 0.7–1.3)
    for (parent, base, lang), words in cleaned.items():
        if lang != 'ru':
            continue
        de_words = cleaned.get((parent, base, 'de'))
        if de_words is None:
            print(f'  Для {base} нет немецкой версии')
            continue
        ratio = words / max(de_words, 1)
        if not 0.5 <= ratio <= 2.0:
            print(f'  {base}: соотношение слов ru/de = {ratio:.2f}: возможно, перевод сокращён или это другое издание')

    with open(OUTPUT_DIR / '_report.csv', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['file', 'lang', 'words', 'problems'])
        w.writeheader()
        w.writerows(rows)
    print(f'\nГотово. Очищенные тексты: {OUTPUT_DIR}, отчёт: {OUTPUT_DIR / "_report.csv"}')


if __name__ == '__main__':
    main()
