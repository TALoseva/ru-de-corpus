import random
import os
import json
from datetime import datetime

random.seed(42)

# Целевой объем: 6000 из OPUS + 6000 из Wiktionary = 12 000 пар
TARGET_OPUS = 6000
TARGET_WIKTIONARY = 6000

all_pairs = []

# 1. Берем OPUS
print("Отбор из OPUS...")
if os.path.exists("data/interim/cleaned_pairs.tsv"):
    with open("data/interim/cleaned_pairs.tsv", "r", encoding="utf-8") as f:
        lines = f.readlines()
        random.shuffle(lines)
        for line in lines[:TARGET_OPUS]:
            parts = line.strip().split('\t')
            if len(parts) == 3:
                all_pairs.append(parts)

# 2. Берем Wiktionary
print("Отбор из Wiktionary...")
wikt_pairs = []
if os.path.exists("data/interim/wiktionary_pairs.tsv"):
    with open("data/interim/wiktionary_pairs.tsv", "r", encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split('\t')
            if len(parts) == 3:
                wikt_pairs.append(parts)

random.shuffle(wikt_pairs)
all_pairs.extend(wikt_pairs[:TARGET_WIKTIONARY])

# 3. Перемешиваем и делим на Train (80%), Val (10%), Test (10%)
random.shuffle(all_pairs)
total = len(all_pairs)
train_end = int(total * 0.8)
val_end = int(total * 0.9)

splits = {
    "train": all_pairs[:train_end],
    "val": all_pairs[train_end:val_end],
    "test": all_pairs[val_end:]
}

# 4. Сохраняем в JSONL (согласно схеме Арабова)
os.makedirs("data/splits", exist_ok=True)
for split_name, data in splits.items():
    filename = f"data/splits/{split_name}.jsonl"
    with open(filename, "w", encoding="utf-8") as f:
        for i, (source, ru, de) in enumerate(data):
            record = {
                "pair_id": f"{split_name}_{i+1:05d}",
                "source_type": "dictionary" if "wiktionary" in source else "open_corpus",
                "source_name": source,
                "url": "https://kaikki.org/" if "wiktionary" in source else "https://opus.nlpl.eu/",
                "retrieval_date": "2026-12-01", # Обновите дату на сегодняшнюю
                "license": "CC BY-SA" if "wiktionary" in source else "CC BY",
                "domain": "general",
                "genre": "general",
                "ru_text": ru,
                "de_text": de,
                "alignment_level": "term" if "wiktionary" in source else "sentence",
                "alignment_score": 1.0,
                "manual_validation": False,
                "split": split_name,
                "version": "1.0",
                "created_at": datetime.now().isoformat()
            }
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

print(f"\n✅ Успех! Всего собрано пар: {total}")
print(f"Train: {len(splits['train'])} пар")
print(f"Val: {len(splits['val'])} пар")
print(f"Test: {len(splits['test'])} пар")