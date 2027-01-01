"""Сборка итогового датасета: data/interim/*.tsv -> data/master.jsonl и data/splits/{train,val,test}.jsonl

ИСПРАВЛЕНО по сравнению с присланной версией:
  1. Словарные пары записывались с перепутанными языками (ru_text = немецкое слово). Причина — в extract_wiktionary_gz.py
     (порядок колонок); здесь формат читается строго по tsv_format (source, ru, de, doc_id, score).
  2. Разбиение делалось по ОТДЕЛЬНЫМ ПАРАМ случайно: соседние предложения одного документа попадали и в train, и в test (утечка).
     Теперь делим по doc_id (документам/блокам), стратифицируя по группам источников, и удаляем пересечения train и test.
  3. alignment_score везде был жёстко 1.0 — выдуманное значение. Теперь берётся реальное (если считалось), иначе пусто (None).
  4. license для всего, кроме Wiktionary, был «CC BY» (в sources.csv у TED2020 стоит CC BY-NC-ND, у News-Commentary CC BY-NC-SA,
     у WikiMatrix CC BY-SA). Теперь лицензия, redistributable и тип источника берутся из data/metadata/sources.csv;
     если источника в реестре нет, скрипт останавливается, а не придумывает.
  5. retrieval_date был одной датой для всех, url всегда «N/A». Теперь берутся из реестра.
  6. pair_id вида train_00001 менялся при каждом пересчёте. Теперь id = хеш содержимого (стабилен).
  7. Литература не входила в датасет вообще. Теперь входит (literary_pairs.tsv) с правами из data/metadata/literary_works.csv.
  8. Если входного файла нет, скрипт молча пропускал источник и итог получался «неполным без предупреждения»; теперь это явная ошибка
     (кроме литературы: она необязательна). Файл в старом 3-колоночном формате тоже вызывает остановку с понятным сообщением.
Объёмы (цели) заданы в GROUPS; внутри группы источники берутся поровну (с перераспределением, если какого-то мало).
"""
import csv
import hashlib
import json
import random
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from corpus_pipeline.csv_utils import read_csv_dicts
from corpus_pipeline.tsv_format import read_rows

SEED = 42
VERSION = '1.2'
INPUT_FILES = ['data/interim/cleaned_pairs.tsv', 'data/interim/wiktionary_pairs.tsv', 'data/interim/literary_pairs.tsv']
SOURCES_CSV = Path('data/metadata/sources.csv')
WORKS_CSV = Path('data/metadata/literary_works.csv')

# имя источника в TSV -> source_id в sources.csv
SOURCE_ID = {
    'Tatoeba': 'opus_tatoeba', 'WikiMatrix': 'opus_wikimatrix', 'TED2020': 'opus_ted2020', 'QED': 'opus_qed',
    'NewsCommentary': 'opus_news_commentary', 'wiktionary_de': 'wiktionary_de', 'wiktionary_ru': 'wiktionary_ru',
}
GROUPS = {              # группа: (источники, целевое число пар)
    'opus': ({'Tatoeba', 'WikiMatrix', 'TED2020', 'QED'}, 5000),
    'news': ({'NewsCommentary'}, 5000),
    'dictionary': ({'wiktionary_de', 'wiktionary_ru'}, 5000),
    'literary': (None, 3000),            # все источники, начинающиеся с «literary:»
}


def group_of(source: str):
    if source.startswith('literary:'):
        return 'literary'
    for g, (names, _) in GROUPS.items():
        if names and source in names:
            return g
    return None


def allocate(sizes: dict, total: int) -> dict:
    """Поровну между источниками; если у источника пар меньше квоты, остаток отдаём остальным."""
    quota, remaining, left = {}, total, sorted(sizes, key=lambda k: sizes[k])
    for i, name in enumerate(left):
        share = remaining // (len(left) - i)
        quota[name] = min(sizes[name], share)
        remaining -= quota[name]
    return quota


def sample_blocks(rows, n, rng):
    """Берёт блоки (doc_id) целиком до n пар: соседние предложения остаются вместе."""
    if len(rows) <= n:
        return list(rows)
    blocks = defaultdict(list)
    for r in rows:
        blocks[r['doc_id']].append(r)
    ids = list(blocks)
    rng.shuffle(ids)
    out = []
    for d in ids:
        if len(out) >= n:
            break
        out.extend(blocks[d])
    return out[:n]


def assign_splits(rows, val_frac=0.1, test_frac=0.1, seed=SEED):
    """Назначает split ПО ДОКУМЕНТАМ, отдельно в каждой группе источников."""
    rng = random.Random(seed)
    by_group = defaultdict(lambda: defaultdict(list))
    for r in rows:
        by_group[r['group']][r['doc_id']].append(r)
    for docs in by_group.values():
        total = sum(len(v) for v in docs.values())
        ids = list(docs)
        rng.shuffle(ids)
        t_quota, v_quota = round(total * test_frac), round(total * val_frac)
        n_test = n_val = 0
        for d in ids:
            size = len(docs[d])
            if n_test < t_quota and n_test + size <= t_quota * 1.25:
                sp, n_test = 'test', n_test + size
            elif n_val < v_quota and n_val + size <= v_quota * 1.25:
                sp, n_val = 'val', n_val + size
            else:
                sp = 'train'
            for r in docs[d]:
                r['split'] = sp
    return rows


def _norm(s):
    return re.sub(r'\W+', ' ', s.lower()).strip()


def drop_train_leaks(rows):
    held = {_norm(r['ru_text']) for r in rows if r['split'] != 'train'} | {_norm(r['de_text']) for r in rows if r['split'] != 'train'}
    keep = [r for r in rows if r['split'] != 'train' or (_norm(r['ru_text']) not in held and _norm(r['de_text']) not in held)]
    return keep, len(rows) - len(keep)


def load_sources():
    reg = {r['source_id']: r for r in read_csv_dicts(SOURCES_CSV)}
    works = {}
    if WORKS_CSV.exists():
        works = {r['work_id']: r for r in read_csv_dicts(WORKS_CSV)}
    return reg, works


def meta_for(source: str, reg: dict, works: dict) -> dict:
    """Права и описание источника из реестра. Для литературы — из literary_works.csv."""
    if source.startswith('literary:'):
        w = works.get(source.split(':', 1)[1])
        if not w:
            return {'source_id': source.replace(':', '_'), 'source_type': 'literary', 'name': source, 'url': '',
                    'license': 'не указана (нет строки в literary_works.csv)', 'redistributable': 'no',
                    'retrieval_date': '', 'domain': 'literature', 'genre': 'fiction'}
        cleared = (w.get('cleared') or '').strip().lower() == 'yes'
        lic = (f"Оригинал: {w['author']} (ум. {w['author_death_year']}); перевод: {w['de_translator']} "
               f"(ум. {w['de_translator_death_year']}); источники: {w['ru_source']} | {w['de_source']}")
        return {'source_id': f'lit_{w["work_id"]}', 'source_type': 'literary', 'name': f"{w['author']}: {w['title']}",
                'url': w.get('ru_source_url', ''), 'license': lic, 'redistributable': 'yes' if cleared else 'no',
                'retrieval_date': w.get('retrieval_date', ''), 'domain': 'literature', 'genre': 'fiction'}
    sid = SOURCE_ID.get(source)
    if sid is None or sid not in reg:
        raise SystemExit(f'Источник «{source}» не найден в {SOURCES_CSV}: добавь строку с лицензией, потом запускай снова.')
    r = reg[sid]
    return {'source_id': sid, 'source_type': r['source_type'], 'name': r['name'], 'url': r['url'],
            'license': r['license'], 'redistributable': r['redistributable'], 'retrieval_date': r['retrieval_date'],
            'domain': r.get('default_domain') or 'unknown', 'genre': r.get('default_genre') or 'unknown'}


def make_pair_id(source_id, ru, de):
    h = hashlib.sha1((ru + '\x1f' + de).encode('utf-8')).hexdigest()[:12]
    return f'{source_id}_{h}'


def build(input_files=INPUT_FILES, out_dir='data/splits', master='data/master.jsonl'):
    rng = random.Random(SEED)
    by_source = defaultdict(list)
    for path in input_files:
        if not Path(path).exists():
            if 'literary' in Path(path).name:      # литература необязательна: пока её нет, собираем остальное
                print(f'Внимание: нет {path}: литературная часть пропущена (запусти align_literary.py, когда книги будут готовы).')
                continue
            raise SystemExit(f'Нет входного файла {path}. Запусти предыдущий шаг (clean_data.py / extract_wiktionary_gz.py).')
        with open(path, encoding='utf-8') as f:
            n_lines = sum(1 for _ in f)
        rows_in = list(read_rows(path))
        # файл от СТАРОЙ версии скрипта (3 колонки без doc_id и score) нельзя читать молча: данные были бы потеряны без ошибки
        if n_lines and len(rows_in) < 0.9 * n_lines:
            raise SystemExit(
                f'{path}: в новом 5-колоночном формате только {len(rows_in)} из {n_lines} строк. '
                f'Файл создан старой версией скрипта: удали его и перезапусти clean_data.py / extract_wiktionary_gz.py / align_literary.py.')
        for source, ru, de, doc_id, score in rows_in:
            if group_of(source):
                by_source[source].append({'source': source, 'ru_text': ru, 'de_text': de, 'doc_id': doc_id, 'score': score})

    reg, works = load_sources()
    chosen = []
    for g, (names, target) in GROUPS.items():
        members = {s: rows for s, rows in by_source.items() if group_of(s) == g}
        if not members:
            print(f'Внимание: для группы «{g}» нет данных')
            continue
        quota = allocate({s: len(r) for s, r in members.items()}, target)
        for s, rows in sorted(members.items()):
            picked = sample_blocks(rows, quota[s], rng)
            print(f'{g:10s} {s:30s} доступно {len(rows):7d}  взято {len(picked):6d}')
            for r in picked:
                r['group'] = g
            chosen.extend(picked)

    chosen = assign_splits(chosen)
    chosen, dropped = drop_train_leaks(chosen)
    print(f'Удалено из train из-за пересечений с val/test: {dropped}')

    now = datetime.now(timezone.utc).isoformat(timespec='seconds')
    records = []
    for r in chosen:
        m = meta_for(r['source'], reg, works)
        records.append({
            'pair_id': make_pair_id(m['source_id'], r['ru_text'], r['de_text']),
            'doc_id': r['doc_id'], 'source_type': m['source_type'], 'source_name': m['name'], 'url': m['url'],
            'retrieval_date': m['retrieval_date'], 'license': m['license'], 'redistributable': m['redistributable'],
            'domain': m['domain'], 'genre': m['genre'], 'ru_text': r['ru_text'], 'de_text': r['de_text'],
            'alignment_level': 'term' if r['group'] == 'dictionary' else 'sentence',
            'alignment_score': r['score'], 'manual_validation': False, 'split': r['split'],
            'version': VERSION, 'created_at': now,
        })
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    Path(master).parent.mkdir(parents=True, exist_ok=True)
    with open(master, 'w', encoding='utf-8') as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    counts = {}
    for sp in ('train', 'val', 'test'):
        part = [x for x in records if x['split'] == sp]
        counts[sp] = len(part)
        with open(Path(out_dir) / f'{sp}.jsonl', 'w', encoding='utf-8') as f:
            for rec in part:
                f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    print(f'\nГотово. Всего: {len(records)}  train/val/test: {counts}')
    return records


if __name__ == '__main__':
    build()
