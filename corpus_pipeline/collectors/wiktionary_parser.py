import json
import csv
from pathlib import Path
from tqdm import tqdm

def extract_de_ru_pairs(german_jsonl_path: str, output_tsv_path: str):
    """
    Извлекает пары немецкий-русский из дампа German Wiktionary.
    Мы берем именно German дамп и ищем в нем переводы на русский (code: "ru").
    Это надежнее и быстрее, чем склеивать два разных файла.
    """
    input_path = Path(german_jsonl_path)
    output_path = Path(output_tsv_path)
    
    # Создаем папку для вывода, если её нет
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    pairs = set() # Используем set, чтобы сразу убрать дубликаты
    
    print(f"Читаем файл: {input_path.name} (это может занять 10-20 секунд)...")
    
    # Считаем строки для прогресс-бара (приблизительно)
    # Для точного подсчета можно сделать быстрый проход, но для простоты возьмем ~1.5 млн строк для немецкого
    total_lines_estimate = 1500000 
    
    with open(input_path, "r", encoding="utf-8") as f:
        for line in tqdm(f, total=total_lines_estimate, desc="Обработка Wiktionary"):
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue # Пропускаем битые строки, если они есть
            
            # Нас интересуют только немецкие слова
            if entry.get("lang_code") != "de":
                continue
                
            de_word = entry.get("word", "").strip()
            if not de_word:
                continue
            
            # Переводы лежат внутри массива "senses" (значения слова)
            senses = entry.get("senses", [])
            for sense in senses:
                translations = sense.get("translations", [])
                for trans in translations:
                    # Ищем именно русский язык
                    if trans.get("code") == "ru":
                        ru_word = trans.get("word", "").strip()
                        if ru_word:
                            # Сохраняем как кортеж, set автоматически уберет дубли
                            pairs.add((de_word, ru_word))
                            
    print(f"\n✅ Найдено уникальных пар: {len(pairs)}")
    
    # Сохраняем в TSV (Tab-Separated Values) - идеальный формат для твоего пайплайна
    with open(output_path, "w", encoding="utf-8", newline="") as f_out:
        writer = csv.writer(f_out, delimiter="\t")
        # Пишем заголовки, как в твоем плане
        writer.writerow(["de_text", "ru_text", "alignment_level", "source"])
        
        for de, ru in pairs:
            writer.writerow([de, ru, "term", "wiktionary"])
            
    print(f"💾 Данные успешно сохранены в: {output_path}")

if __name__ == "__main__":
    # Пути к файлам
    german_dump = "data/raw/wiktionary/kaikki.org-dictionary-German.jsonl"
    output_file = "data/interim/wiktionary_pairs.tsv"
    
    extract_de_ru_pairs(german_dump, output_file)