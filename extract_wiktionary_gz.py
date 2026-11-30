import gzip
import json
import random

# Ограничиваем выборку 5000 парами, как советуют
LIMIT = 5000

def extract_pairs(gz_file, target_lang_code, source_name):
    pairs = []
    print(f"Читаем {gz_file}...")
    try:
        # Открываем сжатый .gz файл напрямую
        with gzip.open(gz_file, 'rt', encoding='utf-8') as f:
            for line in f:
                try:
                    data = json.loads(line)
                    word = data.get('word')
                    if not word: continue

                    # Ищем переводы на верхнем уровне и внутри senses
                    translations = data.get('translations', [])
                    if 'senses' in data:
                        for sense in data['senses']:
                            if 'translations' in sense:
                                translations.extend(sense['translations'])

                    for t in translations:
                        t_code = t.get('code') or t.get('lang_code')
                        # Если нашли перевод на нужный язык
                        if t_code == target_lang_code and t.get('word'):
                            if target_lang_code == 'ru':
                                pairs.append((source_name, word, t['word'])) # de -> ru
                            else:
                                pairs.append((source_name, t['word'], word)) # ru -> de
                except json.JSONDecodeError:
                    continue
    except FileNotFoundError:
        print(f"❌ Файл {gz_file} не найден! Проверьте путь.")
        return []
    
    print(f"Найдено сырых пар: {len(pairs)}")
    return pairs

# Извлекаем из немецкого (ищем русские переводы)
de_pairs = extract_pairs("data/raw/wiktionary_de_ru/raw-wiktextract-data.jsonl.gz", "ru", "wiktionary_de")
# Извлекаем из русского (ищем немецкие переводы)
ru_pairs = extract_pairs("data/raw/wiktionary_de_ru/ru-extract.jsonl.gz", "de", "wiktionary_ru")

# Объединяем, перемешиваем и ограничиваем выборку
all_wikt_pairs = de_pairs + ru_pairs
random.seed(42)
random.shuffle(all_wikt_pairs)
final_pairs = all_wikt_pairs[:LIMIT]

# Сохраняем в чистый файл
output_path = "data/interim/wiktionary_pairs.tsv"
with open(output_path, "w", encoding="utf-8") as f:
    for p in final_pairs:
        f.write(f"{p[0]}\t{p[1]}\t{p[2]}\n")

print(f"\n✅ Успех! ыОтобрано {len(final_pairs)} пар и сохранено в {output_path}")