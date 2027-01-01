"""Конвертация литературных файлов из data/raw/literary в data/interim/literary.

(Файл называется convert_all_literary.py; в присланной версии в названии была опечатка «laterary», а в сообщении
clean_literary.py называлось уже правильное имя — теперь они совпадают. convert_fb2.py и extract_epub.py больше не нужны.)

ИСПРАВЛЕНО:
  * ZIP распаковывался в папку unzipped, а затем эта папка ПРОПУСКАЛАСЬ — распакованные книги никогда не обрабатывались;
  * язык определялся только по имени вида *.ru.* / *.de.*; для остальных файлов создавался .txt без языка,
    который clean_literary.py потом не видел. Теперь такие файлы пропускаются с понятным сообщением;
  * безопасная распаковка (защита от путей вида ../../);
  * конвертеры вынесены в corpus_pipeline/converters.py (исправлены кодировка FB2, примечания, разрыв предложений в EPUB).
Правило имён: <work_id>.ru.fb2 / <work_id>.de.epub / <work_id>.ru.txt ...  (work_id одинаковый для обеих версий!)
"""
import os
import shutil
import zipfile
from pathlib import Path

from corpus_pipeline.converters import epub_to_text, fb2_to_text

BASE_DIR = Path('data/raw/literary')
INTERIM_DIR = Path('data/interim/literary')
UNZIPPED = BASE_DIR / 'unzipped'


def detect_language(filename: str) -> str:
    low = filename.lower()
    if '.ru.' in low:
        return 'ru'
    if '.de.' in low:
        return 'de'
    return 'unknown'


def safe_extract(zip_path: Path, dest: Path):
    dest.mkdir(parents=True, exist_ok=True)
    root = dest.resolve()
    with zipfile.ZipFile(zip_path) as z:
        for member in z.namelist():
            target = (dest / member).resolve()
            if root not in target.parents and target != root:
                print(f'  Пропуск небезопасного пути в архиве: {member}')
                continue
            z.extract(member, dest)


def convert_file(filepath: Path, out_path: Path) -> bool:
    ext = filepath.suffix.lower()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        if ext == '.fb2':
            text = fb2_to_text(filepath.read_bytes())
        elif ext == '.epub':
            text = epub_to_text(filepath)
        elif ext == '.txt':
            shutil.copy2(filepath, out_path)
            return True
        else:
            return False
        out_path.write_text(text, encoding='utf-8')
        return True
    except Exception as e:  # noqa: BLE001 — хотим продолжить с остальными файлами
        print(f'  Ошибка {filepath.name}: {e}')
        return False


def main():
    print('Начинаем обработку литературных файлов...')
    INTERIM_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Сначала распаковываем все ZIP (и затем обрабатываем распакованное)
    for root, _, files in os.walk(BASE_DIR):
        if 'unzipped' in Path(root).parts:
            continue
        for f in files:
            if f.lower().endswith('.zip'):
                print(f'Распаковываем {f}...')
                safe_extract(Path(root) / f, UNZIPPED / Path(f).stem)

    converted = skipped = unknown = 0
    for root, _, files in os.walk(BASE_DIR):
        root_path = Path(root)
        for f in files:
            ext = Path(f).suffix.lower()
            if ext not in ('.fb2', '.epub', '.txt'):
                continue
            lang = detect_language(f)
            if lang == 'unknown':
                print(f'  Пропуск {f}: в имени нет .ru. или .de. (переименуй, например, crime.ru.fb2)')
                unknown += 1
                continue
            rel = (root_path / f).relative_to(BASE_DIR)
            base = f[: f.lower().rfind(f'.{lang}.')]
            out_path = INTERIM_DIR / rel.parent / f'{base}.{lang}.txt'
            if out_path.exists():
                skipped += 1
                continue
            if convert_file(root_path / f, out_path):
                converted += 1
                print(f'  {f} -> {out_path}')

    print(f'\nГотово. Конвертировано/скопировано: {converted}, уже были: {skipped}, без языка в имени: {unknown}')


if __name__ == '__main__':
    main()
