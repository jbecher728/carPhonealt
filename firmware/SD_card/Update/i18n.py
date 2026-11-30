#VERSION: 4
#DATE: 2026-11-04
from memory import access_setting
from translations import TRANSLATIONS
from cp437 import to_cp437

_lang = None

def get_language():
    global _lang
    if _lang is None:
        _lang = access_setting("language") or "en"
    return _lang

def set_language(code):
    global _lang
    _lang = code
    access_setting("language", code)

def t(key, *args):
    table = TRANSLATIONS.get(get_language()) or TRANSLATIONS["en"]
    template = table.get(key, TRANSLATIONS["en"].get(key, key))
    try:
        result = template.format(*args) if args else template
    except Exception:
        result = template
    return to_cp437(result)
