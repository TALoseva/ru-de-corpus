"""Выравнивание литературных пар (Bertalign) -> data/interim/literary_pairs.tsv.  Заменяет align_literary.py и align_short_stories.py.

ИСПРАВЛЕНО по сравнению с присланными скриптами:
  * тексты обрезались по 300 000 СИМВОЛОВ в каждом файле. Немецкий текст длиннее русского, и перевод часто не побуквенно
    равен оригиналу, поэтому обрезки покрывали РАЗНЫЕ части книги, и хвост выравнивался в мусор. Теперь выравнивается
    книга целиком; если нужен только объём — ограничивай число пар ПОСЛЕ выравнивания (--max-pairs-per-work);
  * скрипт читал сырые файлы из data/raw/literary, пропуская очистку. Теперь читает data/processed/literary;
  * align_short_stories.py открывал выходной файл в режиме 'a': каждый новый запуск дописывал дубли. Теперь 'w';
  * все пары получали одно имя 'literary_short' / 'literary': терялось, из какого произведения пара. Теперь source = literary:<work_id>,
    doc_id = <work_id>:bNNNN (блоки по 30 подряд идущих пар) — по ним можно делить на train/val/test и указывать права;
  * оценка выравнивания не сохранялась, поэтому плохие пары нельзя было отсечь. Опция --score считает косинус LaBSE;
  * два почти одинаковых скрипта объединены в один.

Запуск:   python align_literary.py [--score] [--only crime_punishment,first_love] [--max-pairs-per-work 3000]
"""
import argparse
import csv
import os
import re
from pathlib import Path

from corpus_pipeline.csv_utils import read_csv_dicts
from corpus_pipeline.tsv_format import format_row

os.environ.setdefault('NO_PROXY', '*')  # как в исходном скрипте: не ходим через прокси (модель локальная)

PROCESSED = Path('data/processed/literary')
OUTPUT = Path('data/interim/literary_pairs.tsv')
WORKS_CSV = Path('data/metadata/literary_works.csv')
BLOCK = 30   # подряд идущих пар в одном «документе» (для коротких произведений мелкие блоки лучше делятся на train/val/test)


def find_works(processed_dir: Path):
    """{work_id: {'ru': Path, 'de': Path}} по именам <work_id>.ru.txt / <work_id>.de.txt"""
    works = {}
    for p in sorted(Path(processed_dir).rglob('*.txt')):
        low = p.name.lower()
        for lang in ('ru', 'de'):
            suffix = f'.{lang}.txt'
            if low.endswith(suffix):
                work_id = low[: -len(suffix)]
                works.setdefault(work_id, {})[lang] = p
    return works


def bertalign_aligner(ru_text: str, de_text: str):
    """Возвращает список (ru_фраза, de_фраза). Bertalign сам определяет язык по тексту."""
    from bertalign import Bertalign

    aligner = Bertalign(ru_text, de_text)
    aligner.align_sents()
    out = []
    for src_idx, tgt_idx in aligner.result:
        ru = ' '.join(aligner.src_sents[j] for j in src_idx).strip()
        de = ' '.join(aligner.tgt_sents[j] for j in tgt_idx).strip()
        out.append((ru, de))
    return out


def clean_pairs(pairs, min_chars=10):
    """Убираем пустые стороны (1-0 и 0-1 в выравнивании), совсем короткие, одинаковые и повторы внутри произведения."""
    seen, out = set(), []
    for ru, de in pairs:
        if len(ru) <= min_chars or len(de) <= min_chars:
            continue
        if ru.lower() == de.lower():
            continue
        key = (ru.lower(), de.lower())
        if key in seen:
            continue
        seen.add(key)
        out.append((ru, de))
    return out


def labse_scores(pairs):
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer('sentence-transformers/LaBSE')
    ru = model.encode([p[0] for p in pairs], batch_size=64, normalize_embeddings=True, show_progress_bar=False)
    de = model.encode([p[1] for p in pairs], batch_size=64, normalize_embeddings=True, show_progress_bar=False)
    return [float((a * b).sum()) for a, b in zip(ru, de)]


def align_work(work_id, ru_text, de_text, aligner=bertalign_aligner, score_fn=None, max_pairs=None):
    pairs = clean_pairs(aligner(ru_text, de_text))
    if max_pairs:
        pairs = pairs[:max_pairs]          # ОБРЕЗАЕМ ПОСЛЕ выравнивания: оставшиеся пары по-прежнему верные
    scores = score_fn(pairs) if (score_fn and pairs) else [None] * len(pairs)
    return [(f'literary:{work_id}', ru, de, f'{work_id}:b{i // BLOCK:04d}', sc)
            for i, ((ru, de), sc) in enumerate(zip(pairs, scores))]


def known_works(csv_path=WORKS_CSV):
    if not Path(csv_path).exists():
        return set()
    return {r['work_id'] for r in read_csv_dicts(csv_path)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--score', action='store_true', help='посчитать alignment_score (косинус LaBSE)')
    ap.add_argument('--only', default='', help='work_id через запятую')
    ap.add_argument('--max-pairs-per-work', type=int, default=None)
    args = ap.parse_args(argv)

    works = find_works(PROCESSED)
    only = {w for w in args.only.split(',') if w}
    listed = known_works()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    with open(OUTPUT, 'w', encoding='utf-8') as f_out:          # 'w', а не 'a': повторный запуск не плодит дубли
        for work_id, files in works.items():
            if only and work_id not in only:
                continue
            if 'ru' not in files or 'de' not in files:
                print(f'Пропуск {work_id}: нет второй версии ({", ".join(files)})')
                continue
            if listed and work_id not in listed:
                print(f'Внимание: {work_id} нет в {WORKS_CSV}: права не оформлены, пары получат redistributable=no')
            print(f'\nВыравниваем {work_id}...')
            ru = files['ru'].read_text(encoding='utf-8')
            de = files['de'].read_text(encoding='utf-8')
            try:
                rows = align_work(work_id, ru, de, score_fn=labse_scores if args.score else None,
                                  max_pairs=args.max_pairs_per_work)
            except Exception as e:  # noqa: BLE001
                print(f'  Ошибка выравнивания {work_id}: {e}')
                continue
            for r in rows:
                f_out.write(format_row(*r))
            total += len(rows)
            print(f'  пар: {len(rows)}')
    print(f'\nГотово. Всего литературных пар: {total}, файл: {OUTPUT}')


if __name__ == '__main__':
    main()
