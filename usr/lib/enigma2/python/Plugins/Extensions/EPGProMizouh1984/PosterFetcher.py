# -*- coding: utf-8 -*-
from __future__ import absolute_import, print_function
import json
import os
import re
import ssl
import sys
import threading

try:
    from urllib.request import urlopen, Request
    from urllib.parse import quote_plus
except ImportError:
    from urllib2 import urlopen, Request
    from urllib import quote_plus

try:
    from Components.config import config as e2_config
except Exception:
    e2_config = None

from .SharedCache import get_shared_cache

DEFAULT_POSTER_DIR = "/usr/share/enigma2/poster"
DEFAULT_MAX_MB = 40
DEFAULT_TMDB_KEY = ""
MIN_FLASH_FREE_MB = 10

_INFLIGHT_LOCK = threading.Lock()
_INFLIGHT_KEYS = set()

_ARABIC_RE = re.compile(r"[\u0600-\u06FF]")
_YEAR_RE = re.compile(r"\((19\d{2}|20\d{2})\)|\b(19\d{2}|20\d{2})\b")
_NOISE_BRACKETS_RE = re.compile(r"(\[[^\]]*\]|\([^)]*\))")
_PREFIX_NOISE_RE = re.compile(
    r"^(live|premiere|new|film|movie|series|s[ée]rie|cin[ée]ma|doc|hd|uhd|4k|fhd|sd|en|fr|ar|de|es|tr|vip|"
    r"فيلم|مسلسل|برنامج|وثائقي|مباشر|عرض\s+أول|حصريا|حصرياً|الحلقة|جزء|الموسم)\s*[:\-|\.]\s*",
    re.IGNORECASE | re.UNICODE,
)
_SUFFIX_NOISE_RE = re.compile(
    r"(\b(?:S\d{1,2}E\d{1,2}|S\d{1,2}|Ep\.?\s*\d+|Episode\s*\d+|Season\s*\d+|Part\s*\d+|"
    r"4K|UHD|FHD|HD|SD|HEVC|1080p|720p|NEW|LIVE|RERUN|VO|VF|VOSTFR)\b|"
    r"(?:الحلقة|حلقة|الموسم|موسم|الجزء|جزء|ج|ح)\s*\d+|(?:مترجم|مدبلج|حصرياً|حصريا|إعادة|اعادة))$",
    re.IGNORECASE | re.UNICODE,
)
_ELCINEMA_IMG_RE = re.compile(
    r'(?:data-src|src)=["\'](https?:)?(//media\d*\.elcinema\.com/uploads/[^"\'<>]+\.(?:jpg|jpeg|png|webp))["\']',
    re.IGNORECASE,
)


def _to_text(val):
    if val is None:
        return u"" if sys.version_info[0] < 3 else ""
    if sys.version_info[0] < 3:
        try:
            if isinstance(val, str):
                return val.decode("utf-8", "ignore")
        except Exception:
            pass
    return val


def _to_utf8_bytes(val):
    txt = _to_text(val)
    if sys.version_info[0] < 3:
        return txt.encode("utf-8", "ignore")
    return txt.encode("utf-8", "ignore")


def clean_media_title(raw_title):
    """Strip broadcast tags/episode markers and detect Arabic vs Western title."""
    txt = _to_text(raw_title).strip()
    if not txt:
        return "", "", "west"

    year_str = ""
    ym = _YEAR_RE.search(txt)
    if ym:
        cand_year = ym.group(1) or ym.group(2) or ""
        stripped_without_year = (txt[:ym.start()] + " " + txt[ym.end():]).strip()
        # Preserve standalone numeric titles like "1917" or "2012"
        if len(re.sub(r"[\W_]+", "", stripped_without_year)) >= 2:
            year_str = cand_year
            txt = stripped_without_year

    txt = _NOISE_BRACKETS_RE.sub(" ", txt)
    prev = None
    while prev != txt:
        prev = txt
        txt = _PREFIX_NOISE_RE.sub("", txt).strip()
        txt = _SUFFIX_NOISE_RE.sub("", txt).strip()

    # Trim trailing separator & leftover episode numbers after colon/dash
    txt = re.sub(r"\s*[:\-|/]+\s*$", "", txt)
    txt = re.sub(r"\s+", " ", txt).strip()

    ar_chars = len(_ARABIC_RE.findall(txt))
    lang_group = "ar" if ar_chars >= 2 else "west"
    return txt, year_str, lang_group


def _safe_poster_filename(clean_title, year_str=""):
    import hashlib
    slug = re.sub(r"[^a-zA-Z0-9\u0600-\u06FF]+", "_", _to_text(clean_title)).strip("_")
    if len(slug) > 48:
        slug = slug[:48].strip("_")
    if not slug:
        slug = "poster"
    digest = hashlib.md5(_to_utf8_bytes(clean_title + "|" + (year_str or ""))).hexdigest()[:8]
    return "%s_%s.jpg" % (slug, digest)


def _urlopen_safe(url, timeout=10):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
        "Accept": "text/html,application/json,image/jpeg,image/*,*/*",
        "Accept-Language": "ar,en;q=0.9,fr;q=0.8",
    }
    req = Request(url, headers=headers)
    try:
        return urlopen(req, timeout=timeout)
    except Exception as exc:
        if "SSL" in str(exc).upper() or "CERTIFICATE" in str(exc).upper():
            ctx = ssl._create_unverified_context()
            return urlopen(req, timeout=timeout, context=ctx)
        raise


def has_enough_flash_space(target_dir, min_free_mb=MIN_FLASH_FREE_MB):
    try:
        probe = target_dir if os.path.exists(target_dir) else os.path.dirname(target_dir) or "/tmp"
        while probe and not os.path.exists(probe):
            parent = os.path.dirname(probe)
            if parent == probe:
                break
            probe = parent
        st = os.statvfs(probe or "/")
        free_bytes = st.f_bavail * st.f_frsize
        return free_bytes >= (int(min_free_mb) * 1024 * 1024)
    except Exception:
        return True


def prune_poster_dir(poster_dir, max_mb, cache=None):
    if not os.path.exists(poster_dir):
        return 0
    max_bytes = max(5, int(max_mb or DEFAULT_MAX_MB)) * 1024 * 1024
    entries = []
    total_size = 0
    try:
        for fname in os.listdir(poster_dir):
            if not fname.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                continue
            fpath = os.path.join(poster_dir, fname)
            try:
                st = os.stat(fpath)
                total_size += st.st_size
                entries.append((max(st.st_atime, st.st_mtime), st.st_size, fpath))
            except Exception:
                pass
    except Exception:
        return 0

    if total_size <= max_bytes:
        return 0

    target_bytes = int(max_bytes * 0.85)
    entries.sort(key=lambda x: x[0])
    removed = 0
    for _ts, sz, fpath in entries:
        if total_size <= target_bytes:
            break
        try:
            os.remove(fpath)
            total_size -= sz
            removed += 1
            if cache is not None:
                cache.delete_poster_by_path(fpath)
        except Exception:
            pass
    return removed


def search_elcinema_poster(clean_title):
    """Lightweight stdlib urllib+re scraper for elcinema.com work posters."""
    q = quote_plus(_to_utf8_bytes(clean_title))
    search_url = "https://elcinema.com/search/work/?q=%s" % q
    resp = _urlopen_safe(search_url, timeout=10)
    html = resp.read().decode("utf-8", "ignore")
    resp.close()

    for m in _ELCINEMA_IMG_RE.finditer(html):
        scheme = m.group(1) or "https:"
        rest = m.group(2)
        low = rest.lower()
        if any(skip in low for skip in ("no_poster", "default", "avatar", "placeholder", "logo", "100x", "50x")):
            continue
        return scheme + rest
    return None


def search_tmdb_poster(clean_title, year_str="", api_key="", lang="en-US"):
    key = (api_key or "").strip()
    if not key:
        return None
    q = quote_plus(_to_utf8_bytes(clean_title))
    url = "https://api.themoviedb.org/3/search/multi?api_key=%s&query=%s&language=%s&include_adult=false" % (
        quote_plus(key), q, lang
    )
    if year_str:
        url += "&year=%s" % year_str
    resp = _urlopen_safe(url, timeout=10)
    data = json.loads(resp.read().decode("utf-8", "ignore"))
    resp.close()

    results = data.get("results") or []
    if not results and year_str:
        # Retry once without year filter
        url_noyear = "https://api.themoviedb.org/3/search/multi?api_key=%s&query=%s&language=%s&include_adult=false" % (
            quote_plus(key), q, lang
        )
        resp2 = _urlopen_safe(url_noyear, timeout=10)
        data = json.loads(resp2.read().decode("utf-8", "ignore"))
        resp2.close()
        results = data.get("results") or []

    for item in results:
        pp = item.get("poster_path")
        if pp:
            return "https://image.tmdb.org/t/p/w342" + str(pp)
    return None


def _get_runtime_poster_settings():
    enabled = False
    poster_dir = DEFAULT_POSTER_DIR
    max_mb = DEFAULT_MAX_MB
    tmdb_key = DEFAULT_TMDB_KEY
    try:
        cfg = getattr(getattr(e2_config, "plugins", None), "epg_pro_mizouh1984", None)
        if cfg is not None:
            if hasattr(cfg, "poster_enabled"):
                enabled = bool(cfg.poster_enabled.value)
            if hasattr(cfg, "poster_dir") and cfg.poster_dir.value:
                poster_dir = str(cfg.poster_dir.value).strip()
            if hasattr(cfg, "poster_max_mb"):
                max_mb = int(cfg.poster_max_mb.value)
            if hasattr(cfg, "tmdb_api_key") and cfg.tmdb_api_key.value:
                tmdb_key = str(cfg.tmdb_api_key.value).strip()
    except Exception:
        pass
    return {
        "enabled": enabled,
        "poster_dir": poster_dir or DEFAULT_POSTER_DIR,
        "max_mb": max_mb or DEFAULT_MAX_MB,
        "tmdb_key": tmdb_key,
    }


def fetch_poster(raw_title, poster_dir=None, tmdb_api_key=None, max_mb=None, db_path=None):
    """Fetch poster with Shared SQLite Cache deduplication, TMDB/elcinema routing, and flash safety."""
    clean_title, year_str, lang_group = clean_media_title(raw_title)
    if not clean_title or len(clean_title) < 2:
        return None

    rt = _get_runtime_poster_settings()
    target_dir = poster_dir or rt["poster_dir"]
    cap_mb = max_mb if max_mb is not None else rt["max_mb"]
    api_key = tmdb_api_key if tmdb_api_key is not None else rt["tmdb_key"]

    cache = get_shared_cache(db_path=db_path)
    cached = cache.get_poster(clean_title, lang_group)
    if cached is not None:
        if cached.get("status") == "ok" and cached.get("local_path") and os.path.exists(cached["local_path"]):
            return cached["local_path"]
        return None

    if not os.path.exists(target_dir):
        try:
            os.makedirs(target_dir)
        except Exception:
            target_dir = "/tmp/poster"
            if not os.path.exists(target_dir):
                os.makedirs(target_dir)

    fname = _safe_poster_filename(clean_title, year_str)
    local_path = os.path.join(target_dir, fname)
    if os.path.exists(local_path) and os.path.getsize(local_path) > 1024:
        cache.put_poster(
            clean_title, raw_title, lang_group, "disk-cache", "", local_path, os.path.getsize(local_path), "ok"
        )
        return local_path

    if not has_enough_flash_space(target_dir, MIN_FLASH_FREE_MB):
        prune_poster_dir(target_dir, max(5, int(cap_mb * 0.7)), cache=cache)
        if not has_enough_flash_space(target_dir, MIN_FLASH_FREE_MB):
            return None

    poster_url = None
    source_used = ""
    try:
        if lang_group == "ar":
            poster_url = search_elcinema_poster(clean_title)
            if poster_url:
                source_used = "elcinema"
            elif api_key:
                poster_url = search_tmdb_poster(clean_title, year_str, api_key, lang="ar-EG")
                if poster_url:
                    source_used = "tmdb"
        else:
            if api_key:
                poster_url = search_tmdb_poster(clean_title, year_str, api_key, lang="en-US")
                if poster_url:
                    source_used = "tmdb"
            if not poster_url:
                poster_url = search_elcinema_poster(clean_title)
                if poster_url:
                    source_used = "elcinema"
    except Exception:
        poster_url = None

    if not poster_url:
        cache.put_poster(clean_title, raw_title, lang_group, "none", "", "", 0, "miss")
        return None

    try:
        img_resp = _urlopen_safe(poster_url, timeout=12)
        img_bytes = img_resp.read()
        img_resp.close()
        if not img_bytes or len(img_bytes) < 1024:
            cache.put_poster(clean_title, raw_title, lang_group, source_used, poster_url, "", 0, "miss")
            return None

        tmp_path = local_path + ".tmp"
        with open(tmp_path, "wb") as fp:
            fp.write(img_bytes)
        os.replace(tmp_path, local_path) if hasattr(os, "replace") else os.rename(tmp_path, local_path)
        cache.put_poster(
            clean_title, raw_title, lang_group, source_used, poster_url, local_path, len(img_bytes), "ok"
        )
        prune_poster_dir(target_dir, cap_mb, cache=cache)
        return local_path
    except Exception:
        return None


def fetch_poster_async(raw_title, callback=None):
    rt = _get_runtime_poster_settings()
    if not rt["enabled"]:
        return False
    clean_title, _y, _lg = clean_media_title(raw_title)
    if not clean_title:
        return False
    key = clean_title.lower()
    with _INFLIGHT_LOCK:
        if key in _INFLIGHT_KEYS:
            return False
        _INFLIGHT_KEYS.add(key)

    def _worker():
        res = None
        try:
            res = fetch_poster(raw_title)
        finally:
            with _INFLIGHT_LOCK:
                _INFLIGHT_KEYS.discard(key)
        if callback:
            try:
                callback(res)
            except Exception:
                pass

    t = threading.Thread(target=_worker)
    t.daemon = True
    t.start()
    return True


def prefetch_posters_batch(titles, max_items=25):
    rt = _get_runtime_poster_settings()
    if not rt["enabled"] or not titles:
        return False
    unique = []
    seen = set()
    for raw in titles:
        ct, _y, _lg = clean_media_title(raw)
        if ct and len(ct) >= 2:
            lk = ct.lower()
            if lk not in seen:
                seen.add(lk)
                unique.append(raw)
                if len(unique) >= max_items:
                    break
    if not unique:
        return False

    def _batch_worker():
        for t_item in unique:
            try:
                fetch_poster(t_item)
            except Exception:
                pass

    t = threading.Thread(target=_batch_worker)
    t.daemon = True
    t.start()
    return True
