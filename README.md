# ru-de-corpus v1.2

Parallel Russian-German corpus for machine translation.

## Overview

- **Total pairs:** 17,903
- **Sources:** OPUS (Tatoeba, WikiMatrix, TED2020, QED, News-Commentary), Wiktionary (de, ru), literary subcorpus (8 works)
- **Split:** train (14,027) / val (1,902) / test (1,974) - document-level, no leakage
- **Format:** JSONL (`data/master.jsonl` or `data/splits/*.jsonl`)

## Quality Assessment

Manual validation of 428 pairs (293 from OPUS/Wiktionary, 135 from literary):

| Metric | Value |
|--------|-------|
| Strict accuracy (label=1) | 79.9% (95% CI: 76-83%) |
| Soft accuracy (mean of 1/0.5/0) | 86.6% |
| Pairs removed (label=0) | 57 |

Full report: [`data/validation/report.md`](data/validation/report.md)

## Legal and Rights Status

- **5 literary works** with verified translation rights (translators died 1907-1940, public domain under section 64 UrhG)
- **3 works** with unidentified translators (test-only, `redistributable=no`, section 66 UrhG)
- One work excluded: *White Nights* (Dostoevsky) - misalignment between editions (26.7% accuracy)

Full datasheet: [`data/handover/README_DATA.md`](data/handover/README_DATA.md)

## Project Structure

    ru-de-corpus/
      data/
        master.jsonl          # 17,903 parallel pairs
        splits/               # train/val/test splits
        metadata/             # sources.csv, literary_works.csv
        validation/           # manual validation report
        handover/             # README_DATA.md (datasheet)
      corpus_pipeline/        # Python modules
      align_literary.py       # Bertalign + LaBSE for literary texts
      build_dataset.py        # Assemble final corpus
      audit_dataset.py        # Quality checks
      validation_tools.py     # Sampling, evaluation, applying labels
      requirements.txt        # Python dependencies
      tests/                  # Unit tests

## Quick Start

    pip install -r requirements.txt
    python build_dataset.py
    python audit_dataset.py
    python validation_tools.py sample --per-source 50 --out data/validation/sample.csv
    python validation_tools.py evaluate --csv data/validation/sample_labeled.csv

## Citation

    @misc{ru-de-corpus-2027,
      title={ru-de-corpus: A Parallel Russian--German Corpus for Machine Translation},
      author={Loseva, Taisia},
      year={2027},
      url={https://github.com/TALoseva/ru-de-corpus}
    }

## License

- Non-literary sources: CC BY / CC BY-SA / CC BY-NC / CC BY-NC-ND (see `data/metadata/sources.csv`)
- Literary subcorpus: public domain (originals) + verified translation rights (see `data/metadata/literary_works.csv`)
- Three works marked `redistributable=no` (test-only)