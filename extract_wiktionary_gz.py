"""Словарные пары de-ru из выгрузок Wiktionary (немецкое и русское издания, .jsonl.gz) -> data/interim/wiktionary_pairs.tsv

ИСПРАВЛЕНО по сравнению с присланной версией:
  * ГЛАВНАЯ ОШИБКА: пары записывались в порядке (источник, DE, RU), а build_dataset.py читал их как (источник, RU, DE).
    В итоговых файлах у всех словарных пар поле ru_text содержало немецкое слово, а de_text — русское.
    Теперь порядок всегда (источник, RU, DE) — как у OPUS;
  * не было фильтра по языку СТАТЬИ: в немецком издании есть слова десятков языков, в русском тоже; в колонку «немецкий»
    попадали английские, французские и т.д. слова. Теперь берём только статьи с lang_code == 'de' (немецкое издание) и 'ru' (русское);
  * не было удаления повторов (одна пара повторялась на каждое значение слова); добавлено;
  * исправлена опечатка в сообщении («ыОтобрано»);
  * формат файла единый (corpus_pipeline/tsv_format.py).
"""
import gzip
import json
import random
from pathlib import Path

from corpus_pipeline.tsv_format import format_row

LIMIT = 5000
SEED = 42
OUTPUT = Path('data/interim/wiktionary_pairs.tsv')


def iter_entries(gz_file):
    opener = gzip.open if str(gz_file).endswith('.gz') else open
    with opener(gz_file, 'rt', encoding='utf-8') as f:
        for line in f:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def entry_translations(entry):
    """Переводы могут лежать на уровне статьи и внутри значений (senses). Исходный словарь не изменяем."""
    out = list(entry.get('translations') or [])
    for sense in entry.get('senses') or []:
        out.extend(sense.get('translations') or [])
    return out


def extract_pairs(gz_file, entry_lang, target_lang, source_name):
    """Возвращает набор уникальных (source, ru, de).

    entry_lang  — язык статьи, который берём ('de' для немецкого издания, 'ru' для русского);
    target_lang — язык перевода, который ищем ('ru' для немецкого издания, 'de' для русского).
    """
    from collections import Counter

    pairs = set()
    entry_langs, translation_langs, n_entries, n_with_tr = Counter(), Counter(), 0, 0
    first_keys = None
    print(f'Читаем {gz_file}...')
    try:
        for entry in iter_entries(gz_file):
            n_entries += 1
            if first_keys is None:
                first_keys = sorted(entry.keys())
            lang = (entry.get('lang_code') or '').lower()
            entry_langs[lang] += 1
            trs = entry_translations(entry)
            if trs:
                n_with_tr += 1
            for t in trs:
                translation_langs[(t.get('lang_code') or t.get('code') or '').lower()] += 1
            if lang != entry_lang:
                continue
            word = (entry.get('word') or '').strip()
            if not word:
                continue
            for t in trs:
                code = (t.get('lang_code') or t.get('code') or '').lower()
                tw = (t.get('word') or '').strip()
                if code == target_lang and tw:
                    ru, de = (tw, word) if entry_lang == 'de' else (word, tw)
                    pairs.add((source_name, ru, de))
    except FileNotFoundError:
        print(f'Файл {gz_file} не найден! Проверьте путь.')
        return set()
    print(f'  статей: {n_entries}, найдено уникальных пар: {len(pairs)}')
    if not pairs:
        # диагностика: почему пусто (чужой файл? другие названия полей?)
        print(f'  ПАР НЕТ. Ключи первой статьи: {first_keys}')
        print(f'  Языки статей (топ-8): {entry_langs.most_common(8)}')
        print(f'  Статей с переводами: {n_with_tr}; языки переводов (топ-8): {translation_langs.most_common(8)}')
        print(f"  Нужны статьи lang_code='{entry_lang}' с переводами на '{target_lang}'. "
              f'Если в списках этих языков нет, скачан не тот файл (нужны немецкое и русское издания Викисловаря).')
    return pairs


def main():
    de_pairs = extract_pairs('data/raw/wiktionary_de_ru/raw-wiktextract-data.jsonl.gz', 'de', 'ru', 'wiktionary_de')
    ru_pairs = extract_pairs('data/raw/wiktionary_de_ru/ru-extract.jsonl.gz', 'ru', 'de', 'wiktionary_ru')

    # Если одна и та же пара есть в обоих изданиях, оставляем одну (приоритет у немецкого издания)
    seen, merged = set(), []
    for src, ru, de in sorted(de_pairs) + sorted(ru_pairs):
        key = (ru.lower(), de.lower())
        if key not in seen:
            seen.add(key)
            merged.append((src, ru, de))

    random.Random(SEED).shuffle(merged)
    final = merged[:LIMIT]

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT, 'w', encoding='utf-8') as f:
        for src, ru, de in final:
            # doc_id = немецкое слово: все переводы одного слова попадут в одну часть при разбиении
            f.write(format_row(src, ru, de, f'{src}:{de.lower()}'))
    print(f'\nГотово. Отобрано {len(final)} пар (всего уникальных {len(merged)}), файл: {OUTPUT}')


if __name__ == '__main__':
    main()
