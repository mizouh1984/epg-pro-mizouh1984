# -*- coding: utf-8 -*-
from __future__ import absolute_import, print_function
import hashlib
import json
import os
import sys
import threading
import time

try:
    import sqlite3
except ImportError:
    sqlite3 = None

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


def ensure_shared_symlink(db_path=DEFAULT_SHARED_DB_PATH, link_path=LEGACY_PLUGIN_DB_LINK):
    """Create compatibility symlink so EPG PRO and epg-translator-ai share one cache file."""
    try:
        link_dir = os.path.dirname(link_path)
        if link_dir and not os.path.exists(link_dir):
            os.makedirs(link_dir)
        if db_path != link_path and not os.path.exists(link_path):
            if hasattr(os, "symlink"):
                os.symlink(db_path, link_path)
    except Exception:
        pass


class SharedCacheDB(object):
    """Unified thread-safe cache (WAL SQLite when available, JSON fallback on minimal Enigma2 images)."""

    def __init__(self, db_path=None):
        self._lock = threading.RLock()
        self.db_path = db_path or DEFAULT_SHARED_DB_PATH
        self._conn = None
        self._use_sqlite = sqlite3 is not None
        self._json_path = self._derive_json_path(self.db_path)
        self._json_data = {"poster_cache": {}, "translation_cache": {}, "cache_meta": {}}
        self._init_db()

    def _derive_json_path(self, db_path):
        base = str(db_path or DEFAULT_SHARED_DB_PATH)
        if base.endswith(".db"):
            return base[:-3] + ".json"
        return base + ".json"

    def _resolve_writable_path(self, candidate, fallback_etc, fallback_tmp):
        for path in (candidate, fallback_etc, fallback_tmp):
            try:
                parent = os.path.dirname(path)
                if parent and not os.path.exists(parent):
                    os.makedirs(parent)
                if parent and os.access(parent, os.W_OK):
                    return path
            except Exception:
                continue
        return fallback_tmp

    def _load_json_store(self):
        self._json_path = self._resolve_writable_path(
            self._derive_json_path(self.db_path),
            "/etc/enigma2/epg_shared_cache.json",
            "/tmp/epg_shared_cache.json",
        )
        if os.path.exists(self._json_path):
            try:
                with open(self._json_path, "rb") as fp:
                    loaded = json.loads(fp.read().decode("utf-8", "ignore"))
                if isinstance(loaded, dict):
                    self._json_data["poster_cache"] = dict(loaded.get("poster_cache") or {})
                    self._json_data["translation_cache"] = dict(loaded.get("translation_cache") or {})
                    self._json_data["cache_meta"] = dict(loaded.get("cache_meta") or {})
            except Exception:
                pass
        self._json_data["cache_meta"]["schema_version"] = {
            "meta_value": "epg-pro-mizouh1984+epg-translator-ai:1",
            "updated_at": int(time.time()),
        }
        ensure_shared_symlink(self._json_path, "/etc/epg-pro-mizouh1984/epg_shared_cache.json")

    def _save_json_store(self):
        try:
            tmp = self._json_path + ".tmp"
            payload = json.dumps(self._json_data, ensure_ascii=False).encode("utf-8")
            with open(tmp, "wb") as fp:
                fp.write(payload)
            os.replace(tmp, self._json_path) if hasattr(os, "replace") else os.rename(tmp, self._json_path)
        except Exception:
            pass

    def _get_conn(self):
        if not self._use_sqlite:
            return None
        if self._conn is None:
            self.db_path = self._resolve_writable_path(
                self.db_path, "/etc/enigma2/epg_shared_cache.db", "/tmp/epg_shared_cache.db"
            )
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
            if self._use_sqlite:
                try:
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
                    ensure_shared_symlink(self.db_path, LEGACY_PLUGIN_DB_LINK)
                    return
                except Exception:
                    self._use_sqlite = False
                    self._conn = None
            self._load_json_store()

    def get_poster(self, clean_title, lang_group="all"):
        key = normalize_cache_key(clean_title, lang_group)
        now_ts = int(time.time())
        with self._lock:
            if not self._use_sqlite:
                pc = self._json_data["poster_cache"]
                row = pc.get(key)
                if row is None and lang_group != "all":
                    row = pc.get(normalize_cache_key(clean_title, "all"))
                if not isinstance(row, dict):
                    return None
                status = row.get("status", "")
                local_path = row.get("local_path") or ""
                updated_at = int(row.get("updated_at") or 0)
                if status == "ok" and (not local_path or not os.path.exists(local_path)):
                    return None
                if status == "miss" and (now_ts - updated_at) > MISS_TTL_SECONDS:
                    return None
                row["hit_count"] = int(row.get("hit_count", 0)) + 1
                row["last_accessed"] = now_ts
                return dict(row)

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
            if not self._use_sqlite:
                pc = self._json_data["poster_cache"]
                prev = pc.get(key) or {}
                pc[key] = {
                    "cache_key": key,
                    "clean_title": _u(clean_title),
                    "raw_title": _u(raw_title),
                    "lang_group": _u(lang_group or "all"),
                    "source_name": _u(source_name),
                    "poster_url": _u(poster_url),
                    "local_path": _u(local_path),
                    "file_size": int(file_size or 0),
                    "hit_count": int(prev.get("hit_count", 0)) + 1,
                    "status": _u(status),
                    "updated_at": now_ts,
                    "last_accessed": now_ts,
                }
                if len(pc) > 4000:
                    oldest = sorted(pc.items(), key=lambda kv: int(kv[1].get("last_accessed", 0)))[:500]
                    for k_old, _v in oldest:
                        pc.pop(k_old, None)
                self._save_json_store()
                return key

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
            if not self._use_sqlite:
                target = _u(local_path)
                pc = self._json_data["poster_cache"]
                doomed = [k for k, v in pc.items() if v.get("local_path") == target]
                for k in doomed:
                    pc.pop(k, None)
                if doomed:
                    self._save_json_store()
                return

            conn = self._get_conn()
            conn.execute("DELETE FROM poster_cache WHERE local_path = ?", (_u(local_path),))
            conn.commit()

    def get_translation(self, source_text, target_lang, source_lang="auto"):
        raw = (_u(source_text).strip() + "|" + _u(source_lang) + "|" + _u(target_lang)).encode("utf-8", "ignore")
        key = hashlib.sha1(raw).hexdigest()
        now_ts = int(time.time())
        with self._lock:
            if not self._use_sqlite:
                tc = self._json_data["translation_cache"]
                row = tc.get(key)
                if not isinstance(row, dict):
                    return None
                row["hit_count"] = int(row.get("hit_count", 0)) + 1
                row["last_accessed"] = now_ts
                return row.get("translated_text")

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
            if not self._use_sqlite:
                tc = self._json_data["translation_cache"]
                tc[key] = {
                    "cache_key": key,
                    "source_text": _u(source_text),
                    "source_lang": _u(source_lang),
                    "target_lang": _u(target_lang),
                    "translated_text": _u(translated_text),
                    "provider": _u(provider),
                    "model_name": _u(model_name),
                    "hit_count": int((tc.get(key) or {}).get("hit_count", 0)) + 1,
                    "updated_at": now_ts,
                    "last_accessed": now_ts,
                }
                self._save_json_store()
                return key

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
            if not self._use_sqlite:
                pc = self._json_data["poster_cache"]
                tc = self._json_data["translation_cache"]
                ok_rows = [v for v in pc.values() if isinstance(v, dict) and v.get("status") == "ok"]
                return {
                    "posters": len(ok_rows),
                    "poster_bytes": sum(int(v.get("file_size") or 0) for v in ok_rows),
                    "translations": len(tc),
                    "db_path": self._json_path,
                }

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
