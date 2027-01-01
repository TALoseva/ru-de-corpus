"""Единый формат промежуточных TSV (data/interim/*.tsv): 5 колонок БЕЗ заголовка.

    source \t ru \t de \t doc_id \t score

  source — имя источника (Tatoeba, WikiMatrix, wiktionary_de, literary:<work_id>, ...);
  ru, de — тексты (порядок ВСЕГДА ru, потом de; в исходных скриптах у Wiktionary порядок был перепутан);
  doc_id — идентификатор документа/блока, чтобы делить данные на train/val/test ПО ДОКУМЕНТАМ;
  score  — оценка выравнивания (пусто, если она не считалась; фальшивую 1.0 не ставим).
"""
from __future__ import annotations

import re
from typing import Iterator, List, Optional, Tuple

_WS = re.compile(r"[\s\u2028\u2029\u0085]+")


def tsv_clean(s: str) -> str:
    """Убирает всё, что ломает TSV (табы, переводы строк), и схлопывает пробелы."""
    return _WS.sub(" ", s).strip()


def format_row(source: str, ru: str, de: str, doc_id: str, score: Optional[float] = None) -> str:
    sc = "" if score is None else f"{score:.4f}"
    return "\t".join([tsv_clean(source), tsv_clean(ru), tsv_clean(de), tsv_clean(doc_id), sc]) + "\n"


def parse_row(line: str) -> Optional[Tuple[str, str, str, str, Optional[float]]]:
    parts = line.rstrip("\n").split("\t")
    if len(parts) != 5:
        return None
    source, ru, de, doc_id, score = parts
    if not ru or not de:
        return None
    try:
        sc = float(score) if score != "" else None
    except ValueError:
        return None
    return source, ru, de, doc_id, sc


def read_rows(path) -> Iterator[Tuple[str, str, str, str, Optional[float]]]:
    with open(path, encoding="utf-8") as f:
        for line in f:
            row = parse_row(line)
            if row:
                yield row
