"""
Модули нормализации текста.
"""
from .text import TextNormalizer
from .gutenberg import GutenbergNormalizer
from .html import HTMLNormalizer
from .literary import LiteraryNormalizer
from .language import LanguageNormalizer
from .encoding import EncodingNormalizer

__all__ = [
    "TextNormalizer",
    "GutenbergNormalizer",
    "HTMLNormalizer",
    "LiteraryNormalizer",
    "LanguageNormalizer",
    "EncodingNormalizer",
]
