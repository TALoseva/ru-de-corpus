import os

# Список наших корпусов и их папок
corpora = {
    "Tatoeba": ("data/raw/opus_tatoeba/tatoeba.ru", "data/raw/opus_tatoeba/tatoeba.de"),
    "WikiMatrix": ("data/raw/opus_wikimatrix/wikimatrix.ru", "data/raw/opus_wikimatrix/wikimatrix.de"),
    "TED2020": ("data/raw/opus_ted2020/ted2020.ru", "data/raw/opus_ted2020/ted2020.de"),
    "QED": ("data/raw/opus_qed/qed.ru", "data/raw/opus_qed/qed.de"),
}

for name, (ru_path, de_path) in corpora.items():
    if os.path.exists(ru_path) and os.path.exists(de_path):
        with open(ru_path, 'r', encoding='utf-8') as f_ru, open(de_path, 'r', encoding='utf-8') as f_de:
            ru_first = f_ru.readline().strip()
            de_first = f_de.readline().strip()
            print(f"--- {name} ---")
            print(f"RU: {ru_first[:80]}...")
            print(f"DE: {de_first[:80]}...\n")
    else:
        print(f"--- {name} --- Файлы не найдены по пути {ru_path}\n")