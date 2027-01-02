# ru-de-corpus v1.2 — Datasheet

## Overview

Parallel Russian–German corpus for machine translation.
Total pairs: ~17,511 (OPUS + News-Commentary + Wiktionary + literary).
Split: train (~13,630) / val (~1,890) / test (~1,991) — document-level, no leakage.
Format: JSONL (see `data/master.jsonl` or `data/splits/*.jsonl`).

## Quality Assessment

Manual validation of 428 pairs (293 from OPUS/Wiktionary, 135 from literary):

| Metric | Value |
|--------|-------|
| Strict accuracy (label=1) | 79.9% (95% CI: 76–83%) |
| Soft accuracy (mean of 1/0.5/0) | 86.6% |
| Total labeled pairs | 428 |
| Pairs removed (label=0) | 57 |

### By source (strict accuracy)

| Source | n | Accuracy | 95% CI |
|--------|---|----------|--------|
| News-Commentary (OPUS) | 50 | 98% | 90–100% |
| Пиковая дама (Pushkin) | 15 | 100% | 80–100% |
| Клара Милич (Turgenev) | 15 | 100% | 80–100% |
| Скверный анекдот (Dostoevsky) | 15 | 93.3% | 70–99% |
| Сон смешного человека (Dostoevsky) | 15 | 93.3% | 70–99% |
| German Wiktionary | 50 | 88% | 76–94% |
| WikiMatrix (OPUS) | 50 | 86% | 74–93% |
| Первая любовь (Turgenev) | 15 | 86.7% | 62–96% |
| Russian Wiktionary | 50 | 78% | 65–87% |
| Чужая жена и муж под кроватью (Dostoevsky) | 15 | 80% | 55–93% |
| QED (OPUS) | 43 | 67.4% | 53–80% |
| Герой нашего времени (Lermontov) | 15 | 66.7% | 42–85% |
| TED2020 (OPUS) | 50 | 64% | 50–76% |
| Капитанская дочка (Pushkin) | 15 | 60% | 36–80% |

Note: "Белые ночи" (Dostoevsky) was excluded from the corpus due to misalignment between Russian and German editions (26.7% accuracy). The German source contained a collection of three novellas, while the Russian source contained only "White Nights".

### Error types

| Type | Count | Share |
|------|-------|-------|
| Omission (пропуск) | 46 | 43.8% |
| Not a translation (не перевод) | 38 | 36.2% |
| Names (имена) | 17 | 16.2% |
| Truncation (обрыв) | 2 | 1.9% |
| Numbers (числа) | 1 | 0.95% |
| Addition (лишнее) | 1 | 0.95% |

Full report: `data/validation/report.md`

## Legal and Rights Status

### Literary Subcorpus: 8 works, 5 with verified rights, 3 test-only

**Verified public domain (cleared=yes, redistributable=yes):**

| work_id | Author (died) | Translator (died) | Basis |
|---------|---------------|-------------------|-------|
| chuzhaya_zhena | Dostoevsky (1881) | Röhl (~1940) | § 64 UrhG: 1940+70=2010 |
| skverny_anekdot | Dostoevsky (1881) | Röhl (~1940) | § 64 UrhG: 1940+70=2010 |
| son_smeshnogo_cheloveka | Dostoevsky (1881) | Röhl (~1940) | § 64 UrhG: 1940+70=2010 |
| geroy_nashego_vremeni | Lermontov (1841) | Boltz (1907) | § 64 UrhG: 1907+70=1977 |
| klara_militsch | Turgenev (1883) | Eliasberg (1924) | § 64 UrhG: 1924+70=1994 |

**Test-only, not redistributable (cleared=no):**

| work_id | Author (died) | Translator | Edition | Basis |
|---------|---------------|-----------|---------|-------|
| pique_dame | Pushkin (1837) | n.n. (unknown) | Georg Müller Verlag, 1927 | § 66 UrhG: anonymous work, 70 years from publication (1927+70=1997). Without confirmation of anonymity, included as test-only. |
| the_captains_daughter | Pushkin (1837) | n.n. (unknown) | Georg Müller Verlag, 1927 | § 66 UrhG: anonymous work, 70 years from publication (1927+70=1997). Without confirmation of anonymity, included as test-only. |
| first_love | Turgenev (1883) | n.n. (unknown) | Gebr. Behre's Verlag, 1881 | § 66 UrhG: anonymous work, 70 years from publication (1881+70=1951). Without confirmation of anonymity, included as test-only. |

**Legal rationale for test-only works:**

Under German copyright law (§ 66 UrhG), anonymous or pseudonymous works are protected for 70 years from the date of publication. For the three works above, the translator is not identified in the source (Übersetzer: n.n.). While the publication dates (1881, 1927) suggest that the 70-year term has expired (1951, 1997 respectively), we cannot confirm that the works are truly anonymous — the translator may have been identified in the original edition but not recorded in the digital source. To avoid potential copyright infringement, these pairs are marked `redistributable=no` and included only in the test split for evaluation purposes. They will not be redistributed with the corpus.

**Sources:**
- Russian texts: lib.ru (public domain originals), royallib.com (Lermontov)
- German texts: Projekt Gutenberg-DE (projekt-gutenberg.org), Project Gutenberg (gutenberg.org)
- All original authors died before 1950; originals are in public domain

### Non-literary sources

| Source | License | redistributable |
|--------|---------|-----------------|
| OPUS Tatoeba | CC BY 2.0 FR | yes |
| OPUS WikiMatrix | CC BY-SA 4.0 | yes |
| OPUS TED2020 | CC BY-NC-ND 4.0 | yes |
| OPUS QED | CC BY 4.0 | yes |
| OPUS News-Commentary | CC BY-NC-SA 4.0 | yes |
| Wiktionary (de, ru) | CC BY-SA 3.0 | yes |

Full registry: `data/metadata/sources.csv` (non-literary), `data/metadata/literary_works.csv` (literary).
