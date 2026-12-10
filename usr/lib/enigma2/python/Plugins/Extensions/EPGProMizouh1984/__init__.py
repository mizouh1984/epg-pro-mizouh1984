# -*- coding: utf-8 -*-
# EPG PRO mizouh1984 v12.10.5 for Enigma2 (Python 2 & Python 3)
from __future__ import absolute_import, print_function
import os
import sys
import gettext
from Components.Language import language
from Tools.Directories import resolveFilename, SCOPE_PLUGINS

PluginLanguageDomain = "EPGProMizouh1984"
PluginLanguagePath = resolveFilename(
    SCOPE_PLUGINS, "Extensions/EPGProMizouh1984/locale"
)
LANG_CONF_PATH = "/etc/epg-pro-mizouh1984/lang.conf"
SETTINGS_PATH = "/etc/enigma2/settings"

_PO_CACHE = {}
_ACTIVE_LANG = "ar"


def _to_native_str(val):
    if sys.version_info[0] < 3:
        try:
            if isinstance(val, unicode):
                return val.encode("utf-8")
        except Exception:
            pass
    return val


def read_saved_language(fallback="ar"):
    try:
        if os.path.exists(LANG_CONF_PATH):
            with open(LANG_CONF_PATH, "rb") as fp:
                code = fp.read().decode("utf-8", "ignore").strip()[:2].lower()
                if code in ("ar", "en", "fr", "de", "es", "tr"):
                    return code
    except Exception:
        pass
    try:
        if os.path.exists(SETTINGS_PATH):
            with open(SETTINGS_PATH, "rb") as fp:
                for raw in fp:
                    line = raw.decode("utf-8", "ignore").strip()
                    if line.startswith("config.plugins.epg_pro_mizouh1984.language="):
                        code = line.split("=", 1)[1].strip()[:2].lower()
                        if code in ("ar", "en", "fr", "de", "es", "tr"):
                            return code
    except Exception:
        pass
    try:
        sys_lang = (language.getLanguage() or fallback or "en")[:2].lower()
        if sys_lang in ("ar", "en", "fr", "de", "es", "tr"):
            return sys_lang
    except Exception:
        pass
    return fallback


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
                if line.startswith('msgid "') and line.endswith('"'):
                    cur_id = _to_native_str(line[7:-1].replace("\\n", "\n").replace('\\"', '"'))
                elif line.startswith('msgstr "') and line.endswith('"') and cur_id is not None:
                    val = line[8:-1].replace("\\n", "\n").replace('\\"', '"')
                    if cur_id and val:
                        mapping[cur_id] = _to_native_str(val)
                    cur_id = None
    except Exception:
        pass
    return mapping


def set_plugin_language(lang_code, persist=False):
    global _ACTIVE_LANG
    code = (lang_code or "en")[:2].lower()
    if code not in ("ar", "en", "fr", "de", "es", "tr"):
        code = "en"
    _ACTIVE_LANG = code
    if persist:
        try:
            d = os.path.dirname(LANG_CONF_PATH)
            if d and not os.path.exists(d):
                os.makedirs(d)
            with open(LANG_CONF_PATH, "wb") as fp:
                fp.write(code.encode("utf-8"))
        except Exception:
            pass
    try:
        os.environ["LANGUAGE"] = code
        gettext.bindtextdomain(PluginLanguageDomain, PluginLanguagePath)
        _PO_CACHE[code] = _load_po_fallback(code)
    except Exception:
        pass
    return code


def get_plugin_language():
    return _ACTIVE_LANG


def localeInit():
    lang = read_saved_language("ar")
    set_plugin_language(lang, persist=False)


def _(txt):
    try:
        lang = _ACTIVE_LANG or read_saved_language("ar")
        if lang not in _PO_CACHE:
            _PO_CACHE[lang] = _load_po_fallback(lang)
        if txt in _PO_CACHE[lang]:
            return _PO_CACHE[lang][txt]
        t = gettext.dgettext(PluginLanguageDomain, txt)
        if t and t != txt:
            return _to_native_str(t)
    except Exception:
        pass
    return _to_native_str(txt)


localeInit()
try:
    language.addCallback(localeInit)
except Exception:
    pass
