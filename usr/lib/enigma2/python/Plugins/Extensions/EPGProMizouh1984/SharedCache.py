# -*- coding: utf-8 -*-
from __future__ import absolute_import, print_function
import hashlib
import os
import sqlite3
import sys
import threading
import time

DEFAULT_SHARED_DB_PATH = "/etc/enigma2/epg_shared_cache.db"
LEGACY_PLUGIN_DB_LINK = "/etc/epg-pro-mizouh1984/epg_shared_cache.db"
MISS_TTL_SECONDS = 48 * 3600


def _u(val):
    if val is None:
        return u"" if sys.version_info[0] < 3 else ""
    if sys.version_info[0] < 3:
        try:
            if isinstance(val, str):
                return val.decode("utf-8", "ignore")
        except Exception:
            pass
    return val


def normalize_cache_key(clean_title, lang_group="all"):
    base = (_u(clean_title).strip().lower() + "|" + _u(lang_group or "all").strip().lower()).encode("utf-8", "ignore")
    return hashlib.sha1(base).hexdigest()


def ensure_shared_symlink(db_path=DEFAULT_SHARED_DB_PATH):
    """Create compatibility symlink so EPG PRO and epg-translator-ai share one SQLite DB."""
    try:
        link_dir = os.path.dirname(LEGACY_PLUGIN_DB_LINK)
        if link_dir and not os.path.exists(link_dir):
            os.makedirs(link_dir)
        if db_path != LEGACY_PLUGIN_DB_LINK and not os.path.exists(LEGACY_PLUGIN_DB_LINK):
            if hasattr(os, "symlink"):
                os.symlink(db_path, LEGACY_PLUGIN_DB_LINK)
    except Exception:
        pass


class SharedCacheDB(object):
    """Unified thread-safe WAL SQLite cache shared between EPG PRO & epg-translator-ai."""

    def __init__(self, db_path=None):
        self._lock = threading.RLock()
        self.db_path = db_path or DEFAULT_SHARED_DB_PATH
        self._conn = None
        self._init_db()

    def _resolve_writable_path(self, candidate):
        for path in (candidate, "/etc/enigma2/epg_shared_cache.db", "/tmp/epg_shared_cache.db"):
            try:
                parent = os.path.dirname(path)
                if parent and not os.path.exists(parent):
                    os.makedirs(parent)
                if parent and os.access(parent, os.W_OK):
                    return path
            except Exception:
                continue
        return "/tmp/epg_shared_cache.db"

    def _get_conn(self):
        if self._conn is None:
            self.db_path = self._resolve_writable_path(self.db_path)
            conn = sqlite3.connect(self.db_path, timeout=15.0, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            try:
                conn.execute("PRAGMA journal_mode=WAL;")
                conn.execute("PRAGMA synchronous=NORMAL;")
                conn.execute("PRAGMA temp_store=MEMORY;")
            except Exception:
                pass
            self._conn = conn
        return self._conn

    def _init_db(self):
        with self._lock:
            conn = self._get_conn()
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS poster_cache (
                    cache_key TEXT PRIMARY KEY,
                    clean_title TEXT NOT NULL,
                    raw_title TEXT,
                    lang_group TEXT DEFAULT 'all',
                    source_name TEXT,
                    poster_url TEXT,
                    local_path TEXT,
                    file_size INTEGER DEFAULT 0,
                    hit_count INTEGER DEFAULT 1,
                    status TEXT DEFAULT 'ok',
                    updated_at INTEGER NOT NULL,
                    last_accessed INTEGER NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_poster_clean ON poster_cache (clean_title, lang_group)"
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS translation_cache (
                    cache_key TEXT PRIMARY KEY,
                    source_text TEXT NOT NULL,
                    source_lang TEXT DEFAULT 'auto',
                    target_lang TEXT NOT NULL,
                    translated_text TEXT NOT NULL,
                    provider TEXT,
                    model_name TEXT,
                    hit_count INTEGER DEFAULT 1,
                    updated_at INTEGER NOT NULL,
                    last_accessed INTEGER NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_trans_lookup ON translation_cache (source_lang, target_lang)"
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS cache_meta (
                    meta_key TEXT PRIMARY KEY,
                    meta_value TEXT,
                    updated_at INTEGER NOT NULL
                )
                """
            )
            now_ts = int(time.time())
            conn.execute(
                "INSERT OR REPLACE INTO cache_meta (meta_key, meta_value, updated_at) VALUES (?, ?, ?)",
                ("schema_version", "epg-pro-mizouh1984+epg-translator-ai:1", now_ts),
            )
            conn.commit()
            ensure_shared_symlink(self.db_path)

    def get_poster(self, clean_title, lang_group="all"):
        key = normalize_cache_key(clean_title, lang_group)
        now_ts = int(time.time())
        with self._lock:
            conn = self._get_conn()
            row = conn.execute(
                "SELECT * FROM poster_cache WHERE cache_key = ?", (key,)
            ).fetchone()
            if row is None and lang_group != "all":
                alt_key = normalize_cache_key(clean_title, "all")
                row = conn.execute(
                    "SELECT * FROM poster_cache WHERE cache_key = ?", (alt_key,)
                ).fetchone()
            if row is None:
                return None
            status = row["status"]
            local_path = row["local_path"] or ""
            updated_at = int(row["updated_at"] or 0)
            if status == "ok":
                if not local_path or not os.path.exists(local_path):
                    return None
            elif status == "miss":
                if (now_ts - updated_at) > MISS_TTL_SECONDS:
                    return None
            conn.execute(
                "UPDATE poster_cache SET hit_count = hit_count + 1, last_accessed = ? WHERE cache_key = ?",
                (now_ts, row["cache_key"]),
            )
            conn.commit()
            return dict(row)

    def put_poster(
        self,
        clean_title,
        raw_title,
        lang_group,
        source_name,
        poster_url,
        local_path,
        file_size=0,
        status="ok",
    ):
        key = normalize_cache_key(clean_title, lang_group or "all")
        now_ts = int(time.time())
        with self._lock:
            conn = self._get_conn()
            conn.execute(
                """
                INSERT INTO poster_cache (
                    cache_key, clean_title, raw_title, lang_group,
                    source_name, poster_url, local_path, file_size,
                    hit_count, status, updated_at, last_accessed
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)
                ON CONFLICT(cache_key) DO UPDATE SET
                    raw_title = excluded.raw_title,
                    source_name = excluded.source_name,
                    poster_url = excluded.poster_url,
                    local_path = excluded.local_path,
                    file_size = excluded.file_size,
                    status = excluded.status,
                    updated_at = excluded.updated_at,
                    last_accessed = excluded.last_accessed
                """,
                (
                    key,
                    _u(clean_title),
                    _u(raw_title),
                    _u(lang_group or "all"),
                    _u(source_name),
                    _u(poster_url),
                    _u(local_path),
                    int(file_size or 0),
                    _u(status),
                    now_ts,
                    now_ts,
                ),
            )
            conn.commit()
            return key

    def delete_poster_by_path(self, local_path):
        with self._lock:
            conn = self._get_conn()
            conn.execute("DELETE FROM poster_cache WHERE local_path = ?", (_u(local_path),))
            conn.commit()

    def get_translation(self, source_text, target_lang, source_lang="auto"):
        raw = (_u(source_text).strip() + "|" + _u(source_lang) + "|" + _u(target_lang)).encode("utf-8", "ignore")
        key = hashlib.sha1(raw).hexdigest()
        now_ts = int(time.time())
        with self._lock:
            conn = self._get_conn()
            row = conn.execute(
                "SELECT * FROM translation_cache WHERE cache_key = ?", (key,)
            ).fetchone()
            if row is None:
                return None
            conn.execute(
                "UPDATE translation_cache SET hit_count = hit_count + 1, last_accessed = ? WHERE cache_key = ?",
                (now_ts, key),
            )
            conn.commit()
            return row["translated_text"]

    def put_translation(
        self,
        source_text,
        target_lang,
        translated_text,
        source_lang="auto",
        provider="epg-translator-ai",
        model_name="",
    ):
        raw = (_u(source_text).strip() + "|" + _u(source_lang) + "|" + _u(target_lang)).encode("utf-8", "ignore")
        key = hashlib.sha1(raw).hexdigest()
        now_ts = int(time.time())
        with self._lock:
            conn = self._get_conn()
            conn.execute(
                """
                INSERT OR REPLACE INTO translation_cache (
                    cache_key, source_text, source_lang, target_lang,
                    translated_text, provider, model_name, hit_count, updated_at, last_accessed
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (
                    key,
                    _u(source_text),
                    _u(source_lang),
                    _u(target_lang),
                    _u(translated_text),
                    _u(provider),
                    _u(model_name),
                    now_ts,
                    now_ts,
                ),
            )
            conn.commit()
            return key

    def get_stats(self):
        with self._lock:
            conn = self._get_conn()
            p_row = conn.execute("SELECT COUNT(*) AS cnt, COALESCE(SUM(file_size), 0) AS sz FROM poster_cache WHERE status = 'ok'").fetchone()
            t_row = conn.execute("SELECT COUNT(*) AS cnt FROM translation_cache").fetchone()
            return {
                "posters": int(p_row["cnt"]) if p_row else 0,
                "poster_bytes": int(p_row["sz"]) if p_row else 0,
                "translations": int(t_row["cnt"]) if t_row else 0,
                "db_path": self.db_path,
            }

    def close(self):
        with self._lock:
            if self._conn is not None:
                try:
                    self._conn.close()
                except Exception:
                    pass
                self._conn = None


_SHARED_CACHE_SINGLETON = None
_SINGLETON_LOCK = threading.Lock()


def get_shared_cache(db_path=None):
    global _SHARED_CACHE_SINGLETON
    with _SINGLETON_LOCK:
        if _SHARED_CACHE_SINGLETON is None or (db_path and _SHARED_CACHE_SINGLETON.db_path != db_path):
            _SHARED_CACHE_SINGLETON = SharedCacheDB(db_path=db_path)
        return _SHARED_CACHE_SINGLETON
