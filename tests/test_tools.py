import csv
import json
import zipfile

import numpy as np
import pytest

import make_handover
import score_master
import validation_tools as vt


def _rec(i, src='Tatoeba (OPUS)', split='test', red='yes', lic='CC BY 2.0 FR'):
    return {'pair_id': f'{src[:3]}_{i}', 'doc_id': f'd{i}', 'source_type': 'open_corpus', 'source_name': src, 'url': 'http://x',
            'retrieval_date': '2026-11-13', 'license': lic, 'redistributable': red, 'domain': 'general', 'genre': 'g',
            'ru_text': f'Русская фраза номер {i}.', 'de_text': f'Deutscher Satz Nummer {i}.', 'alignment_level': 'sentence',
            'alignment_score': None, 'manual_validation': False, 'split': split, 'version': '1.1', 'created_at': 'now'}


# ------------------------------------------------------------- validation
def test_sample_is_per_source_from_split_and_shuffled():
    rows = [_rec(i, 'A', 'test') for i in range(100)] + [_rec(i, 'B', 'test') for i in range(10)] + [_rec(i, 'A', 'train') for i in range(100, 200)]
    s = vt.make_sample(rows, per_source=30, seed=1, split='test')
    srcs = [r['source_name'] for r in s]
    assert srcs.count('A') == 30 and srcs.count('B') == 10                 # у B всего 10: берём все
    assert all(r['pair_id'] in {x['pair_id'] for x in rows if x['split'] == 'test'} for r in s)   # train не попал
    assert srcs != sorted(srcs)                                             # перемешано


def test_wilson_and_kappa():
    lo, hi = vt.wilson(45, 50)
    assert 0.78 < lo < 0.80 and 0.95 < hi < 0.97
    assert vt.wilson(0, 0) == (0.0, 0.0)
    assert vt.cohen_kappa([1, 0, 1, 0.5], [1, 0, 1, 0.5]) == 1.0
    assert abs(vt.cohen_kappa([1, 1, 0, 0], [1, 0, 1, 0])) < 1e-9


def test_read_labels_validates_and_takes_min(tmp_path):
    f = tmp_path / 'l.csv'
    with open(f, 'w', encoding='utf-8-sig', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=['pair_id', 'source_name', 'ru_text', 'de_text', 'label_a', 'label_b', 'comment'])
        w.writeheader()
        w.writerow({'pair_id': 'a', 'source_name': 'S', 'label_a': '1', 'label_b': '0,5', 'comment': 'числа; пропуск'})   # запятая как в Excel
        w.writerow({'pair_id': 'b', 'source_name': 'S', 'label_a': '', 'label_b': '', 'comment': ''})                    # не размечена
    rows = vt.read_labels(f)
    assert len(rows) == 1 and rows[0]['label'] == 0.5
    bad = tmp_path / 'bad.csv'
    bad.write_text('pair_id,source_name,label_a,label_b,comment\nx,S,2,,\n', encoding='utf-8')
    with pytest.raises(SystemExit):
        vt.read_labels(bad)


def test_evaluate_and_apply():
    labels = [{'pair_id': f'p{i}', 'source': 'S1', 'a': 1.0 if i < 8 else 0.0, 'b': 1.0 if i < 8 else 0.0,
               'label': 1.0 if i < 8 else 0.0, 'comment': 'числа' if i >= 8 else ''} for i in range(10)]
    res = vt.evaluate(labels)
    assert res['per_source']['S1']['strict'] == 0.8 and res['kappa']['cohen'] == 1.0 and res['comment_tags'] == {'числа': 2}
    assert 'S1' in vt.report_md(res)
    rows = [_rec(i) for i in range(10)]
    rows = [dict(r, pair_id=f'p{i}') for i, r in enumerate(rows)]
    out, marked, dropped = vt.apply_labels(rows, labels, drop_wrong=True)
    assert marked == 8 and dropped == 2 and all(r['manual_validation'] for r in out if r['pair_id'] in {f'p{i}' for i in range(8)})
    out2, marked2, dropped2 = vt.apply_labels(rows, labels, drop_wrong=False)
    assert len(out2) == 10 and marked2 == 10 and dropped2 == 0


# ---------------------------------------------------------------- handover
def test_handover_package(tmp_path):
    (tmp_path / 'data' / 'metadata').mkdir(parents=True)
    (tmp_path / 'data' / 'metadata' / 'sources.csv').write_text('source_id,name\nx,y\n', encoding='utf-8')
    rows = ([_rec(i, 'Tatoeba (OPUS)', 'train') for i in range(30)] + [_rec(i, 'Tatoeba (OPUS)', 'test') for i in range(100, 110)] +
            [_rec(i, 'TED2020 (OPUS)', 'train', red='no', lic='CC BY-NC-ND 4.0') for i in range(200, 220)])
    with open(tmp_path / 'data' / 'master.jsonl', 'w', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    z = make_handover.build_package(tmp_path, 'pkg_test')
    assert z.exists()
    with zipfile.ZipFile(z) as zf:
        names = set(zf.namelist())
        assert {'pkg_test/README_DATA.md', 'pkg_test/CHECKSUMS.txt', 'pkg_test/audit_report.txt', 'pkg_test/data/master.jsonl',
                'pkg_test/metadata/sources.csv', 'pkg_test/release/train.jsonl'} <= names
        release = [json.loads(l) for l in zf.read('pkg_test/release/train.jsonl').decode('utf-8').splitlines()]
        assert len(release) == 30 and all(r['redistributable'] == 'yes' for r in release)      # TED (NC-ND) в публичную часть не попал
        readme = zf.read('pkg_test/README_DATA.md').decode('utf-8')
        assert 'Всего пар: **60**' in readme and 'CC BY-NC-ND 4.0' in readme
        assert len(zf.read('pkg_test/CHECKSUMS.txt').decode('utf-8').strip().splitlines()) >= 6


# ------------------------------------------------------------------- scoring
def test_score_master_cosines_and_apply(tmp_path):
    table = {'Русская фраза номер 1.': [1, 0], 'Deutscher Satz Nummer 1.': [1, 0],
             'Русская фраза номер 2.': [1, 0], 'Deutscher Satz Nummer 2.': [0, 1]}
    embed = lambda xs: np.array([table[x] for x in xs], dtype=float)  # noqa: E731
    rows = [dict(_rec(1), pair_id='a'), dict(_rec(2), pair_id='b')]
    sc = score_master.cosine_scores(rows, embed)
    assert sc == {'a': 1.0, 'b': 0.0}
    f = tmp_path / 'm.jsonl'
    score_master.write_jsonl(f, rows)
    score_master.apply_scores(f, sc)
    assert [r['alignment_score'] for r in score_master.read_jsonl(f)] == [1.0, 0.0]


def test_sample_domain_filters_and_exclusion():
    rows = [dict(_rec(i, 'Books'), domain='literature') for i in range(50)] + [_rec(i, 'Tatoeba (OPUS)') for i in range(100, 150)]
    lit = vt.make_sample(rows, 10, 1, 'test', domain='literature')
    assert len(lit) == 10 and all(r['pair_id'].startswith('Boo') for r in lit)
    other = vt.make_sample(rows, 10, 1, 'test', exclude_domain='literature')
    assert len(other) == 10 and all(r['pair_id'].startswith('Tat') for r in other)
    again = vt.make_sample(rows, 10, 1, 'test', exclude_domain='literature', exclude_ids={r['pair_id'] for r in other})
    assert not ({r['pair_id'] for r in again} & {r['pair_id'] for r in other})


def test_semicolon_csv_from_russian_excel_and_merge(tmp_path):
    f = tmp_path / 'excel.csv'
    f.write_text('\ufeffpair_id;source_name;ru_text;de_text;label_a;label_b;comment\nx1;S;Привет;Hallo;1;;\nx2;S;Пока;Tschüss;0,5;;числа\n',
                 encoding='utf-8')
    rows = vt.read_labels(f)
    assert [r['label'] for r in rows] == [1.0, 0.5]
    second = tmp_path / 'second.csv'
    second.write_text('pair_id,source_name,ru_text,de_text,label_a,label_b,comment\nx1,S,Привет,Hallo,0,,\nzzz,S,a,b,1,,\n', encoding='utf-8')
    n, unmatched = vt.merge_second(f, second, tmp_path / 'merged.csv')
    assert (n, unmatched) == (1, 1)
    merged = vt.read_labels(tmp_path / 'merged.csv')
    assert merged[0]['a'] == 1.0 and merged[0]['b'] == 0.0 and merged[0]['label'] == 0.0
    res = vt.evaluate(merged)
    assert res['kappa']['n'] == 1


def test_read_many_rejects_duplicates(tmp_path):
    a = tmp_path / 'a.csv'
    a.write_text('pair_id,source_name,label_a,label_b,comment\np1,S,1,,\n', encoding='utf-8')
    with pytest.raises(SystemExit):
        vt.read_many([a, a])
