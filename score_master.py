"""НЕОБЯЗАТЕЛЬНО: считает alignment_score (косинус LaBSE) для всех записей master.jsonl и splits/*.jsonl.

    python score_master.py [--batch-size 64] [--limit 0]

Нужно для статьи, чтобы показать связь «оценка уверенности ↔ доля верных пар» (по ручной выборке) и выбрать порог отсечения.
Словарные пары (alignment_level = term) тоже получают оценку, но интерпретировать её для одиночных слов нужно осторожно.
Без GPU 15 000 пар (30 000 предложений) считаются порядка 10–30 минут; удобно запускать в Colab.
"""
import argparse
import json
from pathlib import Path

DATA = Path('data')


def read_jsonl(path):
    with open(path, encoding='utf-8') as f:
        return [json.loads(line) for line in f if line.strip()]


def write_jsonl(path, rows):
    with open(path, 'w', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')


def cosine_scores(rows, embed, batch=2048):
    """embed(list[str]) -> ndarray, строки уже нормированы. Возвращает {pair_id: score}."""
    scores = {}
    for i in range(0, len(rows), batch):
        chunk = rows[i:i + batch]
        ru = embed([r['ru_text'] for r in chunk])
        de = embed([r['de_text'] for r in chunk])
        for r, v in zip(chunk, (ru * de).sum(axis=1)):
            scores[r['pair_id']] = round(float(v), 4)
    return scores


def labse_embedder(batch_size=64):
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer('sentence-transformers/LaBSE')
    return lambda xs: model.encode(xs, batch_size=batch_size, normalize_embeddings=True, show_progress_bar=False)


def apply_scores(path, scores):
    rows = read_jsonl(path)
    for r in rows:
        if r['pair_id'] in scores:
            r['alignment_score'] = scores[r['pair_id']]
    write_jsonl(path, rows)
    return len(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--batch-size', type=int, default=64)
    ap.add_argument('--limit', type=int, default=0, help='только первые N записей (для пробного запуска)')
    a = ap.parse_args()
    rows = read_jsonl(DATA / 'master.jsonl')
    if a.limit:
        rows = rows[:a.limit]
    print(f'Считаем оценки для {len(rows)} пар...')
    scores = cosine_scores(rows, labse_embedder(a.batch_size))
    for f in [DATA / 'master.jsonl'] + [DATA / 'splits' / f'{s}.jsonl' for s in ('train', 'val', 'test')]:
        if f.exists():
            print(f'{f}: обновлено {apply_scores(f, scores)} записей')
    print('Готово.')


if __name__ == '__main__':
    main()
