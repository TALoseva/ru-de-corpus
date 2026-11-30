import os
import re

# Функция для базовой очистки текста
def clean_text(text):
    # Заменяем все множественные пробелы, табуляции и переносы на один пробел
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

# Наши корпуса
corpora = {
    "Tatoeba": ("data/raw/opus_tatoeba/tatoeba.ru", "data/raw/opus_tatoeba/tatoeba.de"),
    "WikiMatrix": ("data/raw/opus_wikimatrix/wikimatrix.ru", "data/raw/opus_wikimatrix/wikimatrix.de"),
    "TED2020": ("data/raw/opus_ted2020/ted2020.ru", "data/raw/opus_ted2020/ted2020.de"),
    "QED": ("data/raw/opus_qed/qed.ru", "data/raw/opus_qed/qed.de"),
}

output_file = "data/interim/cleaned_pairs.tsv"
seen_pairs = set() # Для удаления дублей
total_read = 0
total_saved = 0

print("Начинаем очистку и фильтрацию...\n")

with open(output_file, "w", encoding="utf-8") as f_out:
    for name, (ru_path, de_path) in corpora.items():
        print(f"Обработка {name}...")
        with open(ru_path, "r", encoding="utf-8") as f_ru, open(de_path, "r", encoding="utf-8") as f_de:
            # Читаем файлы построчно (строка на русском соответствует строке на немецком)
            for ru_line, de_line in zip(f_ru, f_de):
                total_read += 1
                ru = clean_text(ru_line)
                de = clean_text(de_line)

                # Фильтр 1: Убираем пустые строки
                if not ru or not de:
                    continue

                # Фильтр 2: Проверка длины (если одно предложение в 3 раза длиннее другого - это подозрительно)
                len_ru = len(ru.split())
                len_de = len(de.split())
                
                if len_ru == 0 or len_de == 0:
                    continue
                    
                ratio = max(len_ru, len_de) / min(len_ru, len_de)
                if ratio > 3.0: 
                    continue

                # Фильтр 3: Удаление точных дублей
                pair = (ru.lower(), de.lower())
                if pair in seen_pairs:
                    continue

                seen_pairs.add(pair)
                
                # Записываем в итоговый файл: Источник | Русский | Немецкий
                f_out.write(f"{name}\t{ru}\t{de}\n")
                total_saved += 1

print(f"\nГотово!")
print(f"Всего прочитано пар: {total_read}")
print(f"Сохранено чистых пар: {total_saved}")
print(f"Отфильтровано (мусор и дубли): {total_read - total_saved} ({(total_read - total_saved)/total_read*100:.2f}%)")