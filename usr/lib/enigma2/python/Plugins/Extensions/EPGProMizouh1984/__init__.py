# -*- coding: utf-8 -*-
# epg-pro-mizouh1984 v2.7.0 for Enigma2 (Python 2 & Python 3)
from __future__ import absolute_import, print_function
import os
import gettext
from Components.Language import language
from Tools.Directories import resolveFilename, SCOPE_PLUGINS

PluginLanguageDomain = "EPGProMizouh1984"
PluginLanguagePath = resolveFilename(
    SCOPE_PLUGINS, "Extensions/EPGProMizouh1984/locale"
)

_PO_CACHE = {}


def _load_po_fallback(lang_code):
    mapping = {}
    po_file = os.path.join(PluginLanguagePath, lang_code, "LC_MESSAGES", "EPGProMizouh1984.po")
    if not os.path.exists(po_file):
        return mapping
    try:
        cur_id = None
        with open(po_file, "rb") as fp:
            for raw_line in fp:
                line = raw_line.decode("utf-8", "ignore").strip()
                if line.startswith('msgid "'):
                    cur_id = line[7:-1]
                elif line.startswith('msgstr "') and cur_id is not None:
                    val = line[8:-1]
                    if cur_id and val:
                        mapping[cur_id] = val
                    cur_id = None
    except Exception:
        pass
    return mapping


def localeInit():
    try:
        lang = (language.getLanguage() or "en")[:2]
        os.environ["LANGUAGE"] = lang
        gettext.bindtextdomain(PluginLanguageDomain, PluginLanguagePath)
        _PO_CACHE[lang] = _load_po_fallback(lang)
    except Exception:
        pass


def _(txt):
    try:
        lang = (language.getLanguage() or "en")[:2]
        if lang in _PO_CACHE and txt in _PO_CACHE[lang]:
            return _PO_CACHE[lang][txt]
        t = gettext.dgettext(PluginLanguageDomain, txt)
        if t and t != txt:
            return t
    except Exception:
        pass
    return txt


localeInit()
try:
    language.addCallback(localeInit)
except Exception:
    pass
