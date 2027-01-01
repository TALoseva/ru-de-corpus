"""Проверка УЖЕ СОБРАННЫХ файлов data/splits/*.jsonl на типичные ошибки (запускать на своих текущих данных).

    python audit_dataset.py                       # проверит data/splits/train.jsonl, val.jsonl, test.jsonl
    python audit_dataset.py data/splits/train.jsonl ...

Ищет: перепутанные языки (в ru_text латиница, в de_text кириллица), не тот алфавит, постоянную alignment_score,
повторы пар и пересечения между train/val/test, пустые и одинаковые стороны, разные лицензии у одного источника.
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

_CYR = re.compile(r'[а-яёА-ЯЁ]')
_LAT = re.compile(r'[a-zA-ZäöüßÄÖÜ]')


def _ratio(text, pattern):
    cyr, lat = len(_CYR.findall(text)), len(_LAT.findall(text))
    total = cyr + lat
    return 0.0 if total == 0 else (cyr if pattern == 'cyr' else lat) / total


def _norm(s):
    return re.sub(r'\W+', ' ', s.lower()).strip()


def audit(paths):
    rows = []
    for p in paths:
        with open(p, encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    r = json.loads(line)
                    r.setdefault('split', Path(p).stem)
                    rows.append(r)

    rep = {'total': len(rows), 'by_split': Counter(r['split'] for r in rows),
           'by_source': Counter(r.get('source_name', '?') for r in rows)}

    swapped, bad_script, empty, identical = defaultdict(int), defaultdict(int), 0, 0
    for r in rows:
        ru, de = r.get('ru_text', ''), r.get('de_text', '')
        src = r.get('source_name', '?')
        if not ru.strip() or not de.strip():
            empty += 1
            continue
        if _ratio(ru, 'lat') > 0.8 and _ratio(de, 'cyr') > 0.8:
            swapped[src] += 1
        elif _ratio(ru, 'cyr') < 0.8 or _ratio(de, 'lat') < 0.8:
            bad_script[src] += 1
        if _norm(ru) == _norm(de):
            identical += 1
    rep.update(swapped_languages=dict(swapped), wrong_script=dict(bad_script), empty=empty, identical=identical)

    scores = Counter(r.get('alignment_score') for r in rows)
    rep['alignment_score_values'] = scores.most_common(5)
    # «выдуманная» оценка = одно и то же ЧИСЛО у всех записей; если оценок нет вовсе (None) — это не ошибка, а «не считали»
    only = next(iter(scores)) if len(scores) == 1 else None
    rep['alignment_score_constant'] = only is not None
    rep['alignment_score_missing'] = sum(1 for r in rows if r.get('alignment_score') is None)

    lic = defaultdict(set)
    for r in rows:
        lic[r.get('source_name', '?')].add(r.get('license', '?'))
    rep['licenses'] = {k: sorted(v) for k, v in lic.items()}

    ids = Counter(r.get('pair_id') for r in rows)
    rep['duplicate_pair_ids'] = sum(1 for c in ids.values() if c > 1)

    where = defaultdict(set)
    for r in rows:
        where[(_norm(r.get('ru_text', '')), _norm(r.get('de_text', '')))].add(r['split'])
    rep['pairs_in_several_splits'] = sum(1 for s in where.values() if len(s) > 1)
    ru_where = defaultdict(set)
    for r in rows:
        ru_where[_norm(r.get('ru_text', ''))].add(r['split'])
    rep['ru_sentences_in_several_splits'] = sum(1 for s in ru_where.values() if len(s) > 1)
    rep['has_doc_id'] = all('doc_id' in r for r in rows) if rows else False
    return rep


def print_report(rep):
    print(f"Всего записей: {rep['total']}   по частям: {dict(rep['by_split'])}")
    print('По источникам:', dict(rep['by_source']))
    print('\n[КРИТИЧНО] Перепутанные языки (ru_text латиницей, de_text кириллицей):',
          rep['swapped_languages'] or 'нет')
    print('Не тот алфавит:', rep['wrong_script'] or 'нет')
    print('Пустые стороны:', rep['empty'], '  одинаковые ru и de:', rep['identical'])
    print('\nalignment_score, частые значения:', rep['alignment_score_values'],
          ' ПОСТОЯННАЯ — значения выдуманы!' if rep['alignment_score_constant'] else '')
    print(f"Записей без alignment_score (оценка не считалась): {rep['alignment_score_missing']} из {rep['total']}")
    print('Повторяющиеся pair_id:', rep['duplicate_pair_ids'])
    print('Пары, встречающиеся в нескольких частях:', rep['pairs_in_several_splits'],
          '  русские предложения в нескольких частях:', rep['ru_sentences_in_several_splits'])
    print('Есть doc_id (разбиение по документам возможно):', rep['has_doc_id'])
    print('\nЛицензии по источникам:')
    for k, v in rep['licenses'].items():
        print(f'  {k}: {v}')


if __name__ == '__main__':
    files = sys.argv[1:] or [f'data/splits/{s}.jsonl' for s in ('train', 'val', 'test')]
    print_report(audit([f for f in files if Path(f).exists()]))
