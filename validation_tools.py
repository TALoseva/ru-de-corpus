"""Ручная проверка качества пар: выборка -> разметка в Excel/Google Таблицах -> расчёт точности -> отметка в датасете.

Четыре команды:

  python validation_tools.py sample   [--per-source 50] [--from-split test] [--seed 7]
      -> data/validation/sample.csv  (случайные пары из КАЖДОГО источника, в перемешанном порядке)

  python validation_tools.py merge    --main data/validation/sample_labeled.csv --second second_annotator.csv
      -> метки второго разметчика переносятся в колонку label_b по pair_id

  python validation_tools.py evaluate --csv data/validation/sample_labeled.csv [ещё_файл.csv ...]
      -> data/validation/report.md  (точность по источникам с доверительным интервалом, κ между разметчиками)

  python validation_tools.py apply    --csv data/validation/sample_labeled.csv [ещё_файл.csv ...] [--drop-wrong]
      -> в data/master.jsonl и data/splits/*.jsonl размеченные пары получают manual_validation=true;
         пары с итоговой меткой 0 удаляются (если указан --drop-wrong)

Почему выборка берётся из test: тогда test-часть становится вручную проверенной (то, что нужно для статьи),
а точность по выборке без смещения оценивает качество источника (документы в test выбраны случайно).

Метки: 1 = перевод верный, 0.5 = частично верный, 0 = неверный (правила: docs/annotation_guidelines.md).
Колонки label_a / label_b — два независимых разметчика (label_b нужен хотя бы на части пар для расчёта согласия).
"""
import argparse
import csv
import json
import math
import random
from collections import defaultdict
from pathlib import Path

DATA = Path('data')


def read_jsonl(path):
    with open(path, encoding='utf-8') as f:
        return [json.loads(line) for line in f if line.strip()]


def write_jsonl(path, rows):
    with open(path, 'w', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')


# ---------------------------------------------------------------- sample
def make_sample(rows, per_source=50, seed=7, split='test', domain=None, exclude_domain=None, exclude_ids=None):
    exclude_ids = exclude_ids or set()
    pool = [r for r in rows if (split is None or r['split'] == split)
            and (domain is None or r['domain'] == domain)
            and (exclude_domain is None or r['domain'] != exclude_domain)
            and r['pair_id'] not in exclude_ids]
    by_src = defaultdict(list)
    for r in pool:
        by_src[r['source_name']].append(r)
    rng = random.Random(seed)
    out = []
    for src in sorted(by_src):
        picked = rng.sample(by_src[src], min(per_source, len(by_src[src])))
        out.extend(picked)
    rng.shuffle(out)   # перемешиваем: разметчик не должен «привыкать» к источнику подряд
    return [{'pair_id': r['pair_id'], 'source_name': r['source_name'], 'ru_text': r['ru_text'], 'de_text': r['de_text'],
             'label_a': '', 'label_b': '', 'comment': ''} for r in out]


def cmd_sample(a):
    rows = read_jsonl(DATA / 'master.jsonl')
    exclude = set()
    for f in (a.exclude_csv or []):          # уже размеченные пары повторно не берём
        with open(f, encoding='utf-8-sig', newline='') as fh:
            exclude |= {r['pair_id'] for r in csv.DictReader(fh, delimiter=_delimiter(f))}
    sample = make_sample(rows, a.per_source, a.seed, None if a.from_split == 'all' else a.from_split,
                         a.domain, a.exclude_domain, exclude)
    if not sample:
        raise SystemExit('Выборка пуста: проверь --domain / --from-split (в data/master.jsonl нет подходящих записей).')
    out = Path(a.out or DATA / 'validation' / 'sample.csv')
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, 'w', encoding='utf-8-sig', newline='') as f:     # utf-8-sig: Excel откроет кириллицу без «кракозябр»
        w = csv.DictWriter(f, fieldnames=list(sample[0].keys()))
        w.writeheader()
        w.writerows(sample)
    per = defaultdict(int)
    for r in sample:
        per[r['source_name']] += 1
    print(f'Выборка: {len(sample)} пар -> {out}')
    for k, v in sorted(per.items()):
        print(f'  {k}: {v}')
    print('\nРазметь колонку label_a (1 / 0.5 / 0), сохрани как data/validation/sample_labeled.csv (CSV UTF-8).')


# -------------------------------------------------------------- evaluate
def _num(x):
    x = (x or '').strip().replace(',', '.')
    return float(x) if x != '' else None


def wilson(k, n, z=1.96):
    """95% доверительный интервал для доли (формула Уилсона)."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centre - half), min(1.0, centre + half))


def cohen_kappa(a, b, weighted=False):
    cats = sorted(set(a) | set(b))
    if len(cats) < 2 or not a:
        return float('nan')
    idx = {c: i for i, c in enumerate(cats)}
    k, n = len(cats), len(a)
    obs = [[0.0] * k for _ in range(k)]
    for x, y in zip(a, b):
        obs[idx[x]][idx[y]] += 1
    row = [sum(r) for r in obs]
    col = [sum(obs[i][j] for i in range(k)) for j in range(k)]
    w = lambda i, j: (abs(i - j) / (k - 1)) if weighted else (0.0 if i == j else 1.0)  # noqa: E731
    num = sum(w(i, j) * obs[i][j] / n for i in range(k) for j in range(k))
    den = sum(w(i, j) * row[i] * col[j] / (n * n) for i in range(k) for j in range(k))
    return 1.0 - num / den if den > 0 else float('nan')


def _delimiter(path):
    """Русский Excel сохраняет «CSV UTF-8» с разделителем «;», Google Таблицы — с запятой. Определяем по заголовку."""
    with open(path, encoding='utf-8-sig') as f:
        head = f.readline()
    return max([',', ';', '\t'], key=head.count)


def read_labels(path):
    rows = []
    with open(path, encoding='utf-8-sig', newline='') as f:
        for r in csv.DictReader(f, delimiter=_delimiter(path)):
            a, b = _num(r.get('label_a')), _num(r.get('label_b'))
            vals = [v for v in (a, b) if v is not None]
            if not vals:
                continue
            for v in vals:
                if v not in (0.0, 0.5, 1.0):
                    raise SystemExit(f'Недопустимая метка «{v}» (pair_id {r["pair_id"]}): допустимы 0, 0.5, 1')
            rows.append({'pair_id': r['pair_id'], 'source': r['source_name'], 'a': a, 'b': b, 'label': min(vals),
                         'comment': r.get('comment', '')})
    return rows


def evaluate(rows):
    res = {'n': len(rows), 'per_source': {}}
    by = defaultdict(list)
    for r in rows:
        by[r['source']].append(r['label'])
    for src, ls in sorted(by.items()):
        strict = sum(1 for x in ls if x == 1.0)
        lo, hi = wilson(strict, len(ls))
        res['per_source'][src] = {'n': len(ls), 'strict': strict / len(ls), 'lenient': sum(ls) / len(ls),
                                  'ci_low': lo, 'ci_high': hi, 'wrong': sum(1 for x in ls if x == 0.0)}
    allv = [r['label'] for r in rows]
    if allv:
        k = sum(1 for x in allv if x == 1.0)
        lo, hi = wilson(k, len(allv))
        res['overall'] = {'strict': k / len(allv), 'lenient': sum(allv) / len(allv), 'ci_low': lo, 'ci_high': hi}
    both = [(r['a'], r['b']) for r in rows if r['a'] is not None and r['b'] is not None]
    res['kappa'] = None
    if both:
        xa, xb = [x for x, _ in both], [y for _, y in both]
        res['kappa'] = {'n': len(both), 'cohen': cohen_kappa(xa, xb), 'weighted': cohen_kappa(xa, xb, True),
                        'agreement': sum(1 for x, y in both if x == y) / len(both)}
    tags = defaultdict(int)
    for r in rows:
        for t in (r['comment'] or '').replace(',', ';').split(';'):
            t = t.strip().lower()
            if t:
                tags[t] += 1
    res['comment_tags'] = dict(sorted(tags.items(), key=lambda kv: -kv[1]))
    return res


def report_md(res):
    if not res['n']:
        return 'Нет размеченных пар.\n'
    L = [f"# Результаты ручной проверки (размечено пар: {res['n']})\n",
         '| Источник | n | Верных (строго) | 95% ДИ | Мягкая точность | Неверных |', '|---|---|---|---|---|---|']
    for s, v in res['per_source'].items():
        L.append(f"| {s} | {v['n']} | {v['strict']:.3f} | {v['ci_low']:.2f}–{v['ci_high']:.2f} | {v['lenient']:.3f} | {v['wrong']} |")
    o = res['overall']
    L.append(f"| **Всего** | {res['n']} | {o['strict']:.3f} | {o['ci_low']:.2f}–{o['ci_high']:.2f} | {o['lenient']:.3f} | |")
    L.append('\n«Строго» = доля пар с меткой 1; «мягкая» = среднее по меткам 1 / 0.5 / 0. ДИ — доверительный интервал Уилсона.')
    if res['kappa']:
        k = res['kappa']
        L += ['', f"## Согласие разметчиков (пар с двумя метками: {k['n']})",
              f"- совпадение: {k['agreement']:.3f}", f"- κ Коэна: {k['cohen']:.3f}", f"- взвешенная κ: {k['weighted']:.3f}"]
    if res['comment_tags']:
        L += ['', '## Типы ошибок (из колонки comment)'] + [f'- {t}: {c}' for t, c in list(res['comment_tags'].items())[:15]]
    return '\n'.join(L) + '\n'


def read_many(paths):
    rows, seen = [], set()
    for p in paths:
        for r in read_labels(p):
            if r['pair_id'] in seen:
                raise SystemExit(f'Пара {r["pair_id"]} размечена в нескольких файлах: убери дубль')
            seen.add(r['pair_id'])
            rows.append(r)
    return rows


def cmd_evaluate(a):
    res = evaluate(read_many(a.csv))
    md = report_md(res)
    out = Path(a.out or DATA / 'validation' / 'report.md')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding='utf-8')
    print(md)
    print(f'Отчёт сохранён: {out}')


# ----------------------------------------------------------------- apply
def apply_labels(rows, labels, drop_wrong=False):
    lab = {r['pair_id']: r['label'] for r in labels}
    out, dropped, marked = [], 0, 0
    for r in rows:
        if r['pair_id'] in lab:
            if drop_wrong and lab[r['pair_id']] == 0.0:
                dropped += 1
                continue
            r = dict(r, manual_validation=True)
            marked += 1
        out.append(r)
    return out, marked, dropped


def cmd_apply(a):
    labels = read_many(a.csv)
    files = [DATA / 'master.jsonl'] + [DATA / 'splits' / f'{s}.jsonl' for s in ('train', 'val', 'test')]
    for f in files:
        if not f.exists():
            continue
        rows, marked, dropped = apply_labels(read_jsonl(f), labels, a.drop_wrong)
        write_jsonl(f, rows)
        print(f'{f}: отмечено проверенными {marked}, удалено неверных {dropped}')


def merge_second(main_csv, second_csv, out_csv):
    """Переносит метки второго разметчика (его колонка label_a, либо label_b) в label_b основного файла по pair_id."""
    dm, ds = _delimiter(main_csv), _delimiter(second_csv)
    with open(second_csv, encoding='utf-8-sig', newline='') as f:
        second = {}
        for r in csv.DictReader(f, delimiter=ds):
            v = (r.get('label_a') or r.get('label_b') or '').strip()
            if v:
                second[r['pair_id']] = v
    with open(main_csv, encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f, delimiter=dm)
        fields = reader.fieldnames
        rows = list(reader)
    n = 0
    for r in rows:
        if r['pair_id'] in second:
            r['label_b'] = second[r['pair_id']]
            n += 1
    with open(out_csv, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    return n, len(second) - n


def cmd_merge(a):
    n, unmatched = merge_second(a.main, a.second, a.out or a.main)
    print(f'Перенесено меток второго разметчика: {n}; не нашлось в основном файле: {unmatched}')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('sample'); s.add_argument('--per-source', type=int, default=50)
    s.add_argument('--from-split', default='test', choices=['train', 'val', 'test', 'all']); s.add_argument('--seed', type=int, default=7)
    s.add_argument('--domain', default=None, help='только этот домен, например literature')
    s.add_argument('--exclude-domain', default=None, help='исключить домен, например literature')
    s.add_argument('--exclude-csv', nargs='*', default=None, help='размеченные файлы: эти пары в выборку не попадут')
    s.add_argument('--out'); s.set_defaults(fn=cmd_sample)
    s = sub.add_parser('evaluate'); s.add_argument('--csv', nargs='+', required=True); s.add_argument('--out'); s.set_defaults(fn=cmd_evaluate)
    s = sub.add_parser('apply'); s.add_argument('--csv', nargs='+', required=True); s.add_argument('--drop-wrong', action='store_true')
    s.set_defaults(fn=cmd_apply)
    s = sub.add_parser('merge', help='перенести метки второго разметчика в label_b')
    s.add_argument('--main', required=True); s.add_argument('--second', required=True); s.add_argument('--out', default=None)
    s.set_defaults(fn=cmd_merge)
    a = p.parse_args(argv)
    a.fn(a)


if __name__ == '__main__':
    main()
