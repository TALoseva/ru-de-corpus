from corpus_pipeline.normalizers import (EncodingNormalizer, GutenbergNormalizer, HTMLNormalizer,
                                         LanguageNormalizer, LiteraryNormalizer, TextNormalizer)
from corpus_pipeline.validators import JunkValidator


# ---------------------------------------------------------------- encoding
def test_encoding_handles_chardet_none(monkeypatch):
    import corpus_pipeline.normalizers.encoding as enc

    class Fake:
        @staticmethod
        def detect(b):
            return {'encoding': None, 'confidence': None}     # раньше здесь был TypeError

    monkeypatch.setattr(enc, 'chardet', Fake)
    raw = 'Привет, мир! Это русский текст в кодировке cp1251.'.encode('cp1251')
    assert EncodingNormalizer().normalize(raw_bytes=raw) == 'Привет, мир! Это русский текст в кодировке cp1251.'


def test_encoding_utf8_cp1251_koi8_bom():
    n = EncodingNormalizer()
    s = 'Съешь ещё этих мягких французских булок, да выпей чаю. ' * 5
    assert n.normalize(raw_bytes=s.encode('utf-8')) == s
    assert n.normalize(raw_bytes=s.encode('cp1251')) == s
    assert n.normalize(raw_bytes=s.encode('koi8-r')) == s
    assert n.normalize(raw_bytes=b'\xef\xbb\xbf' + s.encode('utf-8')) == s


def test_mojibake_fixed_and_normal_text_untouched():
    n = EncodingNormalizer()
    good = 'Раскольников вышел на улицу. Сергей и Роман пришли позже.' * 3
    broken = good.encode('utf-8').decode('cp1251', errors='ignore')
    assert n.normalize(text=good) == good              # обычный русский текст не «чинится»
    raw_broken = good.encode('utf-8').decode('latin-1')  # другой вид порчи: не должен ломать
    assert isinstance(n.normalize(text=raw_broken), str)
    # честный случай UTF-8 -> cp1251 без неопределённых байтов
    sample = 'привет мир как дела у тебя сегодня'
    moji = sample.encode('utf-8').decode('cp1251')
    assert n.normalize(text=moji) == sample


# --------------------------------------------------------------- gutenberg
def test_gutenberg_header_footer_and_body_lines_kept():
    txt = ('Title: X\nAuthor: Y\n*** START OF THE PROJECT GUTENBERG EBOOK X ***\n'
           'Language is the dress of thought.\n\nTitle of the chapter\n'
           '*** END OF THE PROJECT GUTENBERG EBOOK X ***\nlicense')
    out = GutenbergNormalizer().normalize(txt)
    assert 'Language is the dress of thought.' in out      # раньше такие строки удалялись из тела книги
    assert 'Title of the chapter' in out
    assert 'license' not in out and 'Author: Y' not in out


def test_gutenberg_hard_wrap_german_capital_nouns_and_dialogues():
    wrapped = ('Er ging langsam durch die lange Allee und dachte an die\n'
               'Worte seines Freundes, die ihm seit Tagen nicht aus dem\n'
               'Kopf gingen und ihn immer wieder zum Nachdenken brachten.')
    out = GutenbergNormalizer().normalize(wrapped)
    assert '\n' not in out and 'Worte seines Freundes' in out
    dialog = '— Что ты делаешь?\n— Ничего.\n— Совсем ничего?'
    assert GutenbergNormalizer().normalize(dialog) == dialog        # диалог остаётся построчным


def test_gutenberg_join_across_blank_lines_like_dostoevsky_file():
    txt = ('Версия 1.0 от 23 июня 1999 г. Сверка произведена по Полному собранию\n\n'
           'сочинений в тридцати томах издательства Наука, Ленинградское отделение.\n\n'
           'Новый абзац начинается здесь.')
    out = GutenbergNormalizer().normalize(txt)
    assert 'Полному собранию сочинений' in out                      # склеено
    assert out.endswith('Новый абзац начинается здесь.') and '\n\n' in out


# -------------------------------------------------------------------- html
def test_html_inline_tags_do_not_split_sentences_and_angle_brackets_survive():
    n = HTMLNormalizer()
    assert n.normalize('<p>Er sagte <i>nein</i> und ging.</p><p>Zweiter Absatz.</p>') == 'Er sagte nein und ging.\nZweiter Absatz.'
    assert n.normalize('Я сказал: <тихо> и ушёл &amp; не вернулся') == 'Я сказал: <тихо> и ушёл & не вернулся'


# ---------------------------------------------------------------- literary
def test_literary_quotes_kept_by_default_and_unified_when_requested():
    src = 'Сверка по «Полному собранию» (издательство «Наука»).'
    assert LiteraryNormalizer().normalize(src) == src
    assert LiteraryNormalizer(normalize_quotes=True).normalize(src).count('"') == 4   # раньше все становились «


def test_literary_pages_footnotes_front_matter():
    txt = ('Достоевский\n\nВерсия 1.0 от 23 июня 1999 г.\nhttp://feb-web.ru/feb/x.htm\n'
           'Т. 6. Художественная проза. — 1978. — С. 258—370.\n\nПервый абзац[1] текста (3) здесь.\n\n12\n\nВторой абзац.')
    out = LiteraryNormalizer().normalize(txt)
    assert 'Версия' not in out and 'http' not in out and 'Т. 6.' not in out
    assert '[1]' not in out and '(3)' in out
    assert 'Первый абзац текста (3) здесь.' in out and 'Второй абзац.' in out
    assert '\n\n' in out and '12' not in out.split()


def test_language_prereform_and_junk_validator():
    assert LanguageNormalizer('ru', normalize_prereform=True).normalize('Въ лѣсу стоялъ домъ') == 'В лесу стоял дом'
    assert LanguageNormalizer('ru').normalize('Въ лѣсу') == 'Въ лѣсу'
    v = JunkValidator()
    assert v.validate('Er sagte: „Das ist nicht ’ne gute Idee“ – oder?')[0]       # раньше „ “ ’ считались мусором
    assert not v.validate('Text <b>mit</b> Tags')[0]


def test_text_normalizer_unchanged_behaviour():
    assert TextNormalizer().normalize('a\u00a0 b\u200b\r\n\r\n\r\n\r\nc') == 'a b\n\nc'
