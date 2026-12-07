import re
import random
import os

# Проверяем, что файлы на месте
input_ru = "data/raw/opus_news_commentary/news_commentary.ru"
input_de = "data/raw/opus_news_commentary/news_commentary.de"
output_file = "data/interim/news_commentary_5000.tsv"

if not os.path.exists(input_ru) or not os.path.exists(input_de):
    print("❌ ОШИБКА: Файлы новостей не найдены по путям:")
    print(f" - {input_ru}")
    print(f" - {input_de}")
    print("Проверьте, что вы положили их в папку data/raw/opus_news_commentary/ и переименовали.")
else:
    def clean_text(text):
        text = re.sub(r'\s+', ' ', text)
        return text.strip()

    MAX_PAIRS = 5000
    pairs = []

    print("Читаем и чистим News-Commentary...")
    with open(input_ru, "r", encoding="utf-8") as f_ru, open(input_de, "r", encoding="utf-8") as f_de:
        for ru_line, de_line in zip(f_ru, f_de):
            ru = clean_text(ru_line)
            de = clean_text(de_line)
            
            # Базовые фильтры
            if len(ru) > 15 and len(de) > 15 and len(ru) < 250 and len(de) < 250:
                pairs.append(("news_commentary", ru, de))

    # Перемешиваем и берем 5000
    random.seed(42)
    random.shuffle(pairs)
    final_pairs = pairs[:MAX_PAIRS]

    # Сохраняем
    with open(output_file, "w", encoding="utf-8") as f_out:
        for source, ru, de in final_pairs:
            f_out.write(f"{source}\t{ru}\t{de}\n")

    print(f"✅ Успех! Отобрано {len(final_pairs)} пар.")
    print(f"Сохранено в {output_file}")