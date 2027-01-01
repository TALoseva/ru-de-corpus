"""Собирает пакет данных для передачи (папка и zip) из того, что лежит в data/.

    python make_handover.py [--name ru_de_corpus_v1.1] [--keep-folder]

Внутри пакета:
  data/master.jsonl, data/splits/{train,val,test}.jsonl   — полный датасет (для экспериментов)
  release/{train,val,test}.jsonl                           — только записи с redistributable=yes (можно публиковать)
  metadata/sources.csv, literary_works.csv                 — источники, лицензии, права
  docs/annotation_guidelines.md, validation/               — правила разметки и отчёт ручной проверки (если есть)
  README_DATA.md                                           — что внутри, схема, цифры, ограничения (создаётся автоматически)
  audit_report.txt                                         — результат audit_dataset.py
  CHECKSUMS.txt                                            — sha256 всех файлов (чтобы убедиться, что файлы не повреждены)
"""
import argparse
import contextlib
import hashlib
import io
import json
import shutil
import zipfile
from collections import Counter
from datetime import date
from pathlib import Path

import audit_dataset


def read_jsonl(path):
    with open(path, encoding='utf-8') as f:
        return [json.loads(line) for line in f if line.strip()]


def write_jsonl(path, rows):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def stats(rows):
    by_split = Counter(r['split'] for r in rows)
    by_source = Counter(r['source_name'] for r in rows)
    lic = {}
    for r in rows:
        lic.setdefault(r['source_name'], (r['license'], r['redistributable']))
    return {'total': len(rows), 'by_split': by_split, 'by_source': by_source, 'licenses': lic,
            'redistributable': sum(1 for r in rows if r['redistributable'] == 'yes'),
            'validated': sum(1 for r in rows if r.get('manual_validation')),
            'with_score': sum(1 for r in rows if r.get('alignment_score') is not None)}


def readme(rows, name, has_validation):
    st = stats(rows)
    L = [f'# {name}', '',
         f'Русско-немецкий параллельный корпус из разнородных источников. Версия {rows[0]["version"] if rows else "?"}, '
         f'дата сборки {date.today().isoformat()}.', '',
         '## Объём', '', f'Всего пар: **{st["total"]}** (train {st["by_split"].get("train", 0)}, '
         f'val {st["by_split"].get("val", 0)}, test {st["by_split"].get("test", 0)}).',
         f'Можно публиковать (redistributable=yes): {st["redistributable"]}. Проверено вручную: {st["validated"]}. '
         f'С оценкой выравнивания: {st["with_score"]}.', '',
         '| Источник | Пар | Лицензия | Публиковать |', '|---|---|---|---|']
    for s, n in sorted(st['by_source'].items()):
        lic, red = st['licenses'][s]
        L.append(f'| {s} | {n} | {lic} | {red} |')
    L += ['', '## Формат записи (jsonl, одна запись на строку)', '',
          '`pair_id`, `doc_id`, `source_type`, `source_name`, `url`, `retrieval_date`, `license`, `redistributable`, `domain`, `genre`, '
          '`ru_text`, `de_text`, `alignment_level` (sentence / term), `alignment_score`, `manual_validation`, `split`, `version`, `created_at`.', '',
          '- `doc_id` — документ или блок из подряд идущих строк: **разбиение на train/val/test сделано по doc_id**, а не по отдельным парам.',
          '- `alignment_score` пусто там, где оценка не считалась (не выдумана).',
          '- `pair_id` — хеш содержимого, стабилен между пересборками.', '',
          '## Как собран', '',
          '1. Скачаны открытые корпуса OPUS (Tatoeba, WikiMatrix, TED2020, QED, News-Commentary) и выгрузки Викисловаря (немецкое и русское издания).',
          '2. Очистка и фильтры: длина (3–100 слов), язык по алфавиту, мусор, одинаковые стороны, перекос длины (>3), несовпадение чисел, точные дубли (общие для всех корпусов).',
          '3. Выборка блоками (соседние строки остаются вместе), квоты поровну между источниками группы; разбиение 80/10/10 по документам; удаление пересечений train с val/test.', '',
          '## Ограничения', '',
          '- Тексты TED2020 (CC BY-NC-ND) и News-Commentary (CC BY-NC-SA) — только для исследований, в публичную часть не входят.',
          '- News-Commentary — публицистика, а не официальные новости.',
          '- Тексты открытых корпусов могли входить в обучающие данные больших языковых моделей: оценки на test интерпретировать осторожно.',
          '- Словарные пары — выборка из ~76 тыс. найденных (немецкое и русское издания Викисловаря, прямые переводы, без посредника).',
          '- ' + ('Ручная проверка выполнена на части test, отчёт в validation/report.md.' if has_validation else
                  'Ручная проверка качества ещё не выполнена.'), '']
    return '\n'.join(L)


def build_package(root='.', name=None, keep_folder=False):
    root = Path(root)
    name = name or f'ru_de_corpus_{date.today().isoformat()}'
    pkg = root / 'data' / 'handover' / name
    if pkg.exists():
        shutil.rmtree(pkg)
    pkg.mkdir(parents=True)

    master = root / 'data' / 'master.jsonl'
    if not master.exists():
        raise SystemExit('Нет data/master.jsonl: сначала запусти build_dataset.py')
    rows = read_jsonl(master)
    write_jsonl(pkg / 'data' / 'master.jsonl', rows)
    for sp in ('train', 'val', 'test'):
        part = [r for r in rows if r['split'] == sp]
        write_jsonl(pkg / 'data' / 'splits' / f'{sp}.jsonl', part)
        write_jsonl(pkg / 'release' / f'{sp}.jsonl', [r for r in part if r['redistributable'] == 'yes'])

    for f in ('sources.csv', 'literary_works.csv'):
        src = root / 'data' / 'metadata' / f
        if src.exists():
            (pkg / 'metadata').mkdir(exist_ok=True)
            shutil.copy2(src, pkg / 'metadata' / f)
    guide = root / 'docs' / 'annotation_guidelines.md'
    if guide.exists():
        (pkg / 'docs').mkdir(exist_ok=True)
        shutil.copy2(guide, pkg / 'docs' / guide.name)
    val = root / 'data' / 'validation'
    has_validation = (val / 'report.md').exists()
    if val.exists():
        for f in ('report.md', 'sample_labeled.csv'):
            if (val / f).exists():
                (pkg / 'validation').mkdir(exist_ok=True)
                shutil.copy2(val / f, pkg / 'validation' / f)

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        audit_dataset.print_report(audit_dataset.audit([str(pkg / 'data' / 'splits' / f'{s}.jsonl') for s in ('train', 'val', 'test')]))
    (pkg / 'audit_report.txt').write_text(buf.getvalue(), encoding='utf-8')
    (pkg / 'README_DATA.md').write_text(readme(rows, name, has_validation), encoding='utf-8')

    lines = [f'{sha256(p)}  {p.relative_to(pkg).as_posix()}' for p in sorted(pkg.rglob('*')) if p.is_file() and p.name != 'CHECKSUMS.txt']
    (pkg / 'CHECKSUMS.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')

    zip_path = root / 'data' / 'handover' / f'{name}.zip'
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as z:
        for p in sorted(pkg.rglob('*')):
            if p.is_file():
                z.write(p, Path(name) / p.relative_to(pkg))
    if not keep_folder:
        shutil.rmtree(pkg)
    return zip_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--name', default=None)
    ap.add_argument('--keep-folder', action='store_true')
    a = ap.parse_args()
    z = build_package('.', a.name, a.keep_folder)
    print(f'Готово: {z} ({z.stat().st_size / 1e6:.1f} МБ)')
    print('Файл отправь Арабову через Google Диск или почту; в Git его НЕ добавляй (data/ в .gitignore).')


if __name__ == '__main__':
    main()
