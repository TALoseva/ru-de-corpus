"""
Модули валидации данных.
"""
from .length import LengthValidator
from .language import LanguageValidator
from .junk import JunkValidator
from .duplicate import DuplicateValidator

__all__ = [
    "LengthValidator",
    "LanguageValidator",
    "JunkValidator",
    "DuplicateValidator",
]
