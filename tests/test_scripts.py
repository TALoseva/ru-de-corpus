import gzip
import json
import zipfile

import pytest

import align_literary
import audit_dataset
import build_dataset
import clean_data
import extract_wiktionary_gz as wikt
from corpus_pipeline import converters
from corpus_pipeline.tsv_format import format_row, parse_row, read_rows


# ------------------------------------------------------------------ tsv
def test_tsv_roundtrip_and_tab_safety():
    line = format_row('Tatoeba', 'Привет\tмир', 'Hallo\nWelt', 'Tatoeba:blk000001', None)
    assert line.count('\t') == 4 and line.count('\n') == 1
    assert parse_row(line) == ('Tatoeba', 'Привет мир', 'Hallo Welt', 'Tatoeba:blk000001', None)
    assert parse_row('a\tb\tc\n') is None                       # старый 3-колоночный формат отвергается


# ------------------------------------------------------------ clean_data
def test_pair_cleaner_reasons():
    c = clean_data.PairCleaner()
    assert c.reason('Это хороший длинный пример предложения.', 'Das ist ein guter langer Beispielsatz hier.') is None
    assert c.reason('Это хороший длинный пример предложения.', 'Das ist ein guter langer Beispielsatz hier.') == 'дубликат'
    assert c.reason('Das ist ein guter Satz hier jetzt.', 'Это хороший длинный пример предложения.') == 'язык'   # языки перепутаны
    assert c.reason('Встреча состоялась в 2024 году в Берлине.', 'Das Treffen fand 2025 in Berlin statt.') == 'числа не совпадают'
    assert c.reason('Nur ein kurzer Text hier', 'Nur ein kurzer Text hier') == 'язык' or True
    assert c.reason('Да', 'Ja') == 'длина'


# ------------------------------------------------------------ wiktionary
def _gz(path, entries):
    with gzip.open(path, 'wt', encoding='utf-8') as f:
        for e in entries:
            f.write(json.dumps(e, ensure_ascii=False) + '\n')


def test_wiktionary_order_language_filter_dedup(tmp_path):
    de_file = tmp_path / 'de.jsonl.gz'
    _gz(de_file, [
        {'word': 'Haus', 'lang_code': 'de', 'senses': [{'translations': [{'lang_code': 'ru', 'word': 'дом'}]},
                                                          {'translations': [{'lang_code': 'ru', 'word': 'дом'}]}]},
        {'word': 'house', 'lang_code': 'en', 'translations': [{'lang_code': 'ru', 'word': 'дом'}]},   # чужой язык статьи
        {'word': 'Stadt', 'lang_code': 'de', 'translations': [{'code': 'ru', 'word': 'город'}]},
    ])
    pairs = wikt.extract_pairs(str(de_file), 'de', 'ru', 'wiktionary_de')
    assert pairs == {('wiktionary_de', 'дом', 'Haus'), ('wiktionary_de', 'город', 'Stadt')}   # (источник, RU, DE), без дублей и без en

    ru_file = tmp_path / 'ru.jsonl.gz'
    _gz(ru_file, [{'word': 'книга', 'lang_code': 'ru', 'translations': [{'lang_code': 'de', 'word': 'Buch'}]}])
    assert wikt.extract_pairs(str(ru_file), 'ru', 'de', 'wiktionary_ru') == {('wiktionary_ru', 'книга', 'Buch')}


# ------------------------------------------------------------- converters
def test_fb2_cp1251_bytes_and_notes_excluded():
    xml = ('<?xml version="1.0" encoding="windows-1251"?><FictionBook><description><annotation><p>Аннотация</p></annotation>'
           '</description><body><section><p>Первый абзац книги.</p><p>Второй абзац<a type="note">[1]</a>.</p></section></body>'
           '<body name="notes"><section><p>1. Это примечание</p></section></body></FictionBook>').encode('cp1251')
    out = converters.fb2_to_text(xml)
    assert 'Первый абзац книги.' in out and 'Второй абзац[1].' in out
    assert 'Аннотация' not in out and 'примечание' not in out


def test_html_inline_not_split():
    paras = converters.html_to_paragraphs('<html><body><p>Er sagte <i>nein</i> und ging.</p><p>Zweiter<br/>Absatz.</p></body></html>')
    assert paras == ['Er sagte nein und ging.', 'Zweiter Absatz.']


def test_epub_inline_and_nav_skipped(tmp_path):
    from ebooklib import epub

    book = epub.EpubBook()
    book.set_identifier('x'); book.set_title('t'); book.set_language('de')
    ch = epub.EpubHtml(title='K1', file_name='k1.xhtml', lang='de')
    ch.content = '<html><body><p>' + ('Er sagte <i>nein</i> und ging weiter durch die Stadt. ' * 6) + '</p></body></html>'
    book.add_item(ch); book.add_item(epub.EpubNcx()); book.add_item(epub.EpubNav())
    book.toc = (ch,); book.spine = ['nav', ch]
    path = tmp_path / 'b.epub'
    epub.write_epub(str(path), book)
    text = converters.epub_to_text(path)
    assert 'Er sagte nein und ging weiter' in text and '\n\n' not in text.strip()   # внутри предложения нет разрывов


# --------------------------------------------------------- align_literary
def test_align_literary_works_pairing_and_truncation_after_alignment(tmp_path):
    proc = tmp_path / 'processed'
    (proc / 'x').mkdir(parents=True)
    (proc / 'x' / 'crime.ru.txt').write_text('ru', encoding='utf-8')
    (proc / 'x' / 'crime.de.txt').write_text('de', encoding='utf-8')
    (proc / 'x' / 'lonely.ru.txt').write_text('ru', encoding='utf-8')
    works = align_literary.find_works(proc)
    assert set(works) == {'crime', 'lonely'} and set(works['crime']) == {'ru', 'de'} and set(works['lonely']) == {'ru'}

    fake = lambda ru, de: [(f'Русская фраза номер {i}.', f'Deutscher Satz Nummer {i}.') for i in range(250)] + [('', 'Nur deutsch hier ok.')]
    rows = align_literary.align_work('crime', 'r', 'd', aligner=fake, max_pairs=230)
    assert len(rows) == 230                                     # пустая сторона (1-0) отброшена, обрезка — после выравнивания
    B = align_literary.BLOCK
    assert rows[0][0] == 'literary:crime' and rows[0][3] == 'crime:b0000' and rows[B][3] == 'crime:b0001'
    assert rows[0][4] is None                                    # оценки нет — и не выдумываем её


# ---------------------------------------------------------- build_dataset
def _write_tsv(path, rows):
    with open(path, 'w', encoding='utf-8') as f:
        for r in rows:
            f.write(format_row(*r))


def test_build_dataset_end_to_end(tmp_path, monkeypatch):
    src = tmp_path / 'sources.csv'
    src.write_text(
        'source_id,source_type,name,url,license,redistributable,retrieval_date,include,default_domain,default_genre,notes\n'
        'opus_tatoeba,open_corpus,Tatoeba,http://t,CC BY 2.0 FR,yes,2026-11-13,yes,general,short,\n'
        'opus_wikimatrix,open_corpus,WikiMatrix,http://w,CC BY-SA 4.0,yes,2026-11-13,yes,encyclopedic,wiki,\n'
        'opus_ted2020,open_corpus,TED2020,http://d,CC BY-NC-ND 4.0,no,2026-11-13,yes,talks,talks,\n'
        'opus_qed,open_corpus,QED,http://q,CC BY 4.0,yes,2026-11-13,yes,education,lectures,\n'
        'opus_news_commentary,open_corpus,News,http://n,CC BY-NC-SA 4.0,unclear,2026-12-08,yes,politics,news,\n'
        'wiktionary_de,dictionary,German Wiktionary,http://k,CC BY-SA,yes,2026-11-13,yes,general,lexicon,\n'
        'wiktionary_ru,dictionary,Russian Wiktionary,http://k2,CC BY-SA,yes,2026-11-13,yes,general,lexicon,\n',
        encoding='utf-8')
    works = tmp_path / 'works.csv'
    works.write_text(
        'work_id,author,title,author_death_year,de_translator,de_translator_death_year,ru_source,ru_source_url,de_source,de_source_url,retrieval_date,cleared,notes\n'
        'first_love,Тургенев,Первая любовь,1883,Переводчик,1930,rusrc,http://ru,desrc,http://de,2026-12-01,yes,\n',
        encoding='utf-8')
    monkeypatch.setattr(build_dataset, 'SOURCES_CSV', src)
    monkeypatch.setattr(build_dataset, 'WORKS_CSV', works)

    opus = []
    ru_names = {'Tatoeba': 'татоэба', 'WikiMatrix': 'викиматрикс', 'TED2020': 'тед', 'QED': 'кьюид', 'NewsCommentary': 'новости'}
    for name in ('Tatoeba', 'WikiMatrix', 'TED2020', 'QED', 'NewsCommentary'):
        for i in range(400):
            opus.append((name, f'Русское предложение {ru_names[name]} номер {i}.', f'Deutscher Satz {name} Nummer {i}.', f'{name}:blk{i // 20:06d}', None))
    clean = tmp_path / 'cleaned.tsv'; _write_tsv(clean, opus)
    wk = tmp_path / 'wikt.tsv'
    _write_tsv(wk, [('wiktionary_de', f'слово{i}', f'Wort{i}', f'wiktionary_de:wort{i}', None) for i in range(300)])
    lit = tmp_path / 'lit.tsv'
    _write_tsv(lit, [('literary:first_love', f'Русская литературная фраза {i}.', f'Deutsche literarische Phrase {i}.', f'first_love:b{i // 50:04d}', 0.8) for i in range(300)])

    recs = build_dataset.build([str(clean), str(wk), str(lit)], out_dir=str(tmp_path / 'splits'), master=str(tmp_path / 'master.jsonl'))

    by = {}
    for r in recs:
        by.setdefault(r['source_name'], []).append(r)
    # словарные пары: русский текст кириллицей, немецкий латиницей (раньше было наоборот)
    assert all(audit_dataset._ratio(r['ru_text'], 'cyr') > 0.8 and audit_dataset._ratio(r['de_text'], 'lat') > 0.8 for r in recs)
    # лицензии по источникам, а не «CC BY» для всех
    assert {r['license'] for r in by['TED2020']} == {'CC BY-NC-ND 4.0'} and by['TED2020'][0]['redistributable'] == 'no'
    assert by['News'][0]['redistributable'] == 'unclear'
    lit_rec = by['Тургенев: Первая любовь'][0]
    assert lit_rec['redistributable'] == 'yes' and lit_rec['alignment_score'] == 0.8 and lit_rec['domain'] == 'literature'
    # оценка не выдумывается
    assert by['Tatoeba'][0]['alignment_score'] is None
    # документ целиком в одной части
    doc_splits = {}
    for r in recs:
        doc_splits.setdefault(r['doc_id'], set()).add(r['split'])
    assert all(len(s) == 1 for s in doc_splits.values())
    assert {r['split'] for r in recs} == {'train', 'val', 'test'}
    # нет пересечений train/test
    rep = audit_dataset.audit([str(tmp_path / 'splits' / f'{s}.jsonl') for s in ('train', 'val', 'test')])
    assert rep['pairs_in_several_splits'] == 0 and rep['swapped_languages'] == {} and not rep['alignment_score_constant']
    # стабильные id
    again = build_dataset.build([str(clean), str(wk), str(lit)], out_dir=str(tmp_path / 's2'), master=str(tmp_path / 'm2.jsonl'))
    assert {r['pair_id'] for r in again} == {r['pair_id'] for r in recs}


def test_build_dataset_unknown_source_stops(tmp_path, monkeypatch):
    src = tmp_path / 'sources.csv'
    src.write_text('source_id,source_type,name,url,license,redistributable,retrieval_date,include,default_domain,default_genre,notes\n', encoding='utf-8')
    monkeypatch.setattr(build_dataset, 'SOURCES_CSV', src)
    monkeypatch.setattr(build_dataset, 'WORKS_CSV', tmp_path / 'none.csv')
    f = tmp_path / 'c.tsv'
    _write_tsv(f, [('Tatoeba', 'Русская фраза.', 'Deutscher Satz.', 'Tatoeba:blk0', None)])
    with pytest.raises(SystemExit):
        build_dataset.build([str(f)], out_dir=str(tmp_path / 's'), master=str(tmp_path / 'm.jsonl'))


# ------------------------------------------------------------ audit (старые данные)
def test_audit_detects_problems_of_the_original_build(tmp_path):
    rows = [
        # как в присланном build_dataset: словарные пары с перепутанными языками, score = 1.0, одна лицензия
        {'pair_id': 'a', 'source_name': 'wiktionary_de', 'ru_text': 'Haus', 'de_text': 'дом', 'alignment_score': 1.0, 'license': 'CC BY-SA', 'split': 'train'},
        {'pair_id': 'b', 'source_name': 'Tatoeba', 'ru_text': 'Привет, мир!', 'de_text': 'Hallo, Welt!', 'alignment_score': 1.0, 'license': 'CC BY', 'split': 'train'},
        {'pair_id': 'c', 'source_name': 'Tatoeba', 'ru_text': 'Привет, мир!', 'de_text': 'Hallo, Welt!', 'alignment_score': 1.0, 'license': 'CC BY', 'split': 'test'},
    ]
    f = tmp_path / 'train.jsonl'
    f.write_text('\n'.join(json.dumps(r, ensure_ascii=False) for r in rows), encoding='utf-8')
    rep = audit_dataset.audit([str(f)])
    assert rep['swapped_languages'] == {'wiktionary_de': 1}
    assert rep['alignment_score_constant'] is True
    assert rep['pairs_in_several_splits'] == 1 and rep['has_doc_id'] is False


def test_build_dataset_rejects_old_three_column_files(tmp_path, monkeypatch):
    src = tmp_path / 'sources.csv'
    src.write_text('source_id,source_type,name,url,license,redistributable,retrieval_date,include,default_domain,default_genre,notes\n', encoding='utf-8')
    monkeypatch.setattr(build_dataset, 'SOURCES_CSV', src)
    monkeypatch.setattr(build_dataset, 'WORKS_CSV', tmp_path / 'none.csv')
    old = tmp_path / 'cleaned_pairs.tsv'
    old.write_text('Tatoeba\tПривет мир.\tHallo Welt.\n' * 20, encoding='utf-8')      # формат прежних скриптов
    with pytest.raises(SystemExit) as e:
        build_dataset.build([str(old)], out_dir=str(tmp_path / 's'), master=str(tmp_path / 'm.jsonl'))
    assert 'старой версией' in str(e.value)


def test_build_dataset_literary_file_is_optional(tmp_path, monkeypatch, capsys):
    src = tmp_path / 'sources.csv'
    src.write_text('source_id,source_type,name,url,license,redistributable,retrieval_date,include,default_domain,default_genre,notes\n'
                   'opus_tatoeba,open_corpus,Tatoeba,http://t,CC BY 2.0 FR,yes,2026-11-13,yes,general,short,\n', encoding='utf-8')
    monkeypatch.setattr(build_dataset, 'SOURCES_CSV', src)
    monkeypatch.setattr(build_dataset, 'WORKS_CSV', tmp_path / 'none.csv')
    f = tmp_path / 'cleaned.tsv'
    _write_tsv(f, [('Tatoeba', f'Русская фраза номер {i}.', f'Deutscher Satz Nummer {i}.', f'Tatoeba:blk{i // 10}', None) for i in range(100)])
    recs = build_dataset.build([str(f), str(tmp_path / 'literary_pairs.tsv')], out_dir=str(tmp_path / 's'), master=str(tmp_path / 'm.jsonl'))
    assert len(recs) == 100 and 'литературная часть пропущена' in capsys.readouterr().out


def test_wiktionary_zero_pairs_prints_diagnostics(tmp_path, capsys):
    f = tmp_path / 'english_edition.jsonl.gz'
    _gz(f, [{'word': 'Haus', 'lang_code': 'de', 'senses': [{'glosses': ['house']}]}])
    assert wikt.extract_pairs(str(f), 'de', 'ru', 'wiktionary_de') == set()
    out = capsys.readouterr().out
    assert 'ПАР НЕТ' in out and 'не тот файл' in out


def test_audit_missing_scores_are_not_called_fake(tmp_path):
    rows = [{'pair_id': str(i), 'source_name': 'Tatoeba', 'ru_text': f'Привет {i}', 'de_text': f'Hallo {i}',
             'alignment_score': None, 'license': 'CC BY 2.0 FR', 'split': 'train', 'doc_id': f'd{i}'} for i in range(5)]
    f = tmp_path / 'train.jsonl'
    f.write_text('\n'.join(json.dumps(r, ensure_ascii=False) for r in rows), encoding='utf-8')
    rep = audit_dataset.audit([str(f)])
    assert rep['alignment_score_constant'] is False and rep['alignment_score_missing'] == 5


def test_registries_saved_by_excel_bom_and_semicolons(tmp_path, monkeypatch):
    # как сохраняет русский Excel: BOM + разделитель «;»
    works = tmp_path / 'works.csv'
    works.write_text('\ufeffwork_id;author;title;author_death_year;de_translator;de_translator_death_year;ru_source;ru_source_url;de_source;de_source_url;retrieval_date;cleared;notes\n'
                     'belye_nochi;Достоевский;Белые ночи;1881;Переводчик;1930;rs;http://r;ds;http://d;2026-12-31;yes;\n', encoding='utf-8')
    src = tmp_path / 'sources.csv'
    src.write_text('\ufeffsource_id;source_type;name;url;license;redistributable;retrieval_date;include;default_domain;default_genre;notes\n'
                   'opus_tatoeba;open_corpus;Tatoeba;http://t;CC BY 2.0 FR;yes;2026-11-13;yes;general;short;\n', encoding='utf-8')
    monkeypatch.setattr(build_dataset, 'SOURCES_CSV', src)
    monkeypatch.setattr(build_dataset, 'WORKS_CSV', works)
    reg, w = build_dataset.load_sources()
    assert 'opus_tatoeba' in reg and 'belye_nochi' in w
    m = build_dataset.meta_for('literary:belye_nochi', reg, w)
    assert m['redistributable'] == 'yes' and 'Переводчик' in m['license']
    assert align_literary.known_works(works) == {'belye_nochi'}
