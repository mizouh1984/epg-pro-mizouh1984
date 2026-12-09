# -*- coding: utf-8 -*-
from __future__ import absolute_import, print_function
import os
import io
import sys
import ssl
import gzip
import zipfile
import zlib
import time
import calendar
import json
import threading
import logging
from logging.handlers import RotatingFileHandler
from datetime import datetime

try:
    import queue as queue_mod
except ImportError:
    import Queue as queue_mod

try:
    import lzma
except ImportError:
    lzma = None

try:
    from urllib.request import urlopen, Request
    from urllib.error import HTTPError, URLError
except ImportError:
    from urllib2 import urlopen, Request, HTTPError, URLError

try:
    from xml.etree.cElementTree import iterparse
except ImportError:
    from xml.etree.ElementTree import iterparse

from enigma import eEPGCache, eServiceReference
from Components.config import config
from .SatelliteScanner import detect_installed_satellites, detect_sat_from_service_ref
from .SmartMapper import (
    load_manual_mappings,
    load_receiver_bouquet_channels,
    fuzzy_resolve_all_service_refs,
)

LOG_PATH = "/var/log/epg-pro-mizouh1984.log"
SOURCES_XML = "/etc/epg-pro-mizouh1984/custom.sources.xml"
CHANNELS_XML = "/etc/epg-pro-mizouh1984/custom.channels.xml"
STATS_PATH = "/etc/epg-pro-mizouh1984/last_stats.json"
DELTA_CACHE_PATH = "/etc/epg-pro-mizouh1984/delta_cache.json"

FALLBACK_MIRRORS = {
    "epg_ripper_BEIN1.xml.gz": "https://www.open-epg.com/files/qatar.xml.gz",
    "epg_ripper_AE1.xml.gz": "https://www.open-epg.com/files/uae.xml.gz",
    "epg_ripper_SA2.xml.gz": "https://www.open-epg.com/files/saudiarabia.xml.gz",
    "epg_ripper_FR1.xml.gz": "https://www.open-epg.com/files/france.xml.gz",
    "epg_ripper_DE1.xml.gz": "https://www.open-epg.com/files/germany.xml.gz",
    "epg_ripper_IT1.xml.gz": "https://www.open-epg.com/files/italy.xml.gz",
    "epg_ripper_ES1.xml.gz": "https://www.open-epg.com/files/spain.xml.gz",
    "epg_ripper_UK1.xml.gz": "https://www.open-epg.com/files/unitedkingdom.xml.gz",
    "epg_ripper_TR1.xml.gz": "https://www.open-epg.com/files/turkey.xml.gz",
    "epg_ripper_PL1.xml.gz": "https://www.open-epg.com/files/poland.xml.gz",
}


def _native_s(val):
    if sys.version_info[0] < 3:
        try:
            if isinstance(val, unicode):
                return val.encode("utf-8", "ignore")
        except Exception:
            pass
    return str(val) if val is not None else ""


def _urlopen_compat(req, timeout=30):
    try:
        return urlopen(req, timeout=timeout)
    except Exception as exc:
        if "SSL" in str(exc).upper() or "CERTIFICATE" in str(exc).upper():
            ctx = ssl._create_unverified_context()
            return urlopen(req, timeout=timeout, context=ctx)
        raise


def setup_logger():
    logger = logging.getLogger("EPG PRO mizouh1984")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        try:
            if not os.path.exists("/var/log"):
                os.makedirs("/var/log")
            handler = RotatingFileHandler(LOG_PATH, maxBytes=512 * 1024, backupCount=3)
        except Exception:
            handler = logging.StreamHandler()
        formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    return logger


def parse_xmltv_timestamp(ts_str):
    if not ts_str:
        return None
    parts = ts_str.strip().split()
    digits = parts[0][:14]
    if len(digits) < 12:
        return None
    if len(digits) == 12:
        digits += "00"
    dt = datetime.strptime(digits, "%Y%m%d%H%M%S")
    offset_sec = 0
    if len(parts) > 1 and len(parts[1]) == 5 and parts[1][0] in ("+", "-"):
        sign = 1 if parts[1][0] == "+" else -1
        oh = int(parts[1][1:3])
        om = int(parts[1][3:5])
        offset_sec = sign * (oh * 3600 + om * 60)
    return int(calendar.timegm(dt.timetuple())) - offset_sec


class EPGImportEngine(object):
    def __init__(self, on_progress=None, on_complete=None, target_sat=None):
        self.logger = setup_logger()
        self.on_progress = on_progress
        self.on_complete = on_complete
        self.target_sat = target_sat
        self.is_running = False
        self.epgcache = eEPGCache.getInstance()
        self._lock = threading.Lock()

    def _load_delta_cache(self):
        if not os.path.exists(DELTA_CACHE_PATH):
            return {"etags": {}, "events": {}}
        try:
            with open(DELTA_CACHE_PATH, "r") as fp:
                data = json.load(fp)
            if isinstance(data, dict):
                return {
                    "etags": data.get("etags", {}),
                    "events": data.get("events", {}),
                }
        except Exception:
            pass
        return {"etags": {}, "events": {}}

    def _save_delta_cache(self, cache):
        try:
            if not os.path.exists("/etc/epg-pro-mizouh1984"):
                os.makedirs("/etc/epg-pro-mizouh1984")
            with open(DELTA_CACHE_PATH, "w") as fp:
                json.dump(cache, fp)
        except Exception as exc:
            self.logger.warning("Failed to save delta_cache: %s", exc)

    def _purge_expired_24h(self, delta_cache, now_epoch):
        """Auto-purge programs ended >24 hours ago from delta cache and EPG cache."""
        cutoff = now_epoch - 86400
        events = delta_cache.get("events", {})
        stale_keys = []
        for k, val in events.items():
            try:
                stop_ts = int(str(val).split("|", 1)[1]) if "|" in str(val) else 0
                if stop_ts and stop_ts < cutoff:
                    stale_keys.append(k)
            except Exception:
                pass
        for k in stale_keys:
            del events[k]
        # Clean stale EPG events older than 24h in Enigma2 cache if supported
        try:
            if hasattr(self.epgcache, "cleanLoop"):
                self.epgcache.cleanLoop()
        except Exception:
            pass
        if stale_keys:
            self.logger.info("Auto-Purge >24h: pruned %d expired EPG records.", len(stale_keys))
        return len(stale_keys)

    def load_channel_map(self, active_sats=None, receiver_channels=None):
        channel_map = {}
        channel_names = {}
        manual_links = load_manual_mappings()
        if os.path.exists(CHANNELS_XML):
            for event, elem in iterparse(CHANNELS_XML, events=("end",)):
                if elem.tag == "channel":
                    xmltv_id = elem.attrib.get("id", "").strip()
                    cname = elem.attrib.get("name", "").strip()
                    sref = (elem.text or "").strip()
                    enabled = elem.attrib.get("enabled", "1") == "1"
                    sat = elem.attrib.get("sat", "").strip() or detect_sat_from_service_ref(sref)
                    if xmltv_id and sref and enabled:
                        if active_sats is None or not sat or sat in active_sats:
                            refs = channel_map.setdefault(xmltv_id, [])
                            if sref not in refs:
                                refs.append(sref)
                            if cname:
                                channel_names[xmltv_id] = cname
                    elem.clear()
        # Automatically bind all real receiver channels from lamedb & userbouquets for enabled bouquets
        if receiver_channels:
            for xmltv_id, cname in channel_names.items():
                for matched_sref, _score in fuzzy_resolve_all_service_refs(
                    xmltv_id, cname, receiver_channels, min_score=78
                ):
                    refs = channel_map.setdefault(xmltv_id, [])
                    if matched_sref not in refs:
                        refs.append(matched_sref)
        # Apply saved manual channel mappings (higher priority override)
        for src_name, pair in manual_links.items():
            xid, sref = pair
            if xid and sref:
                refs = channel_map.setdefault(xid, [])
                if sref not in refs:
                    refs.append(sref)
        return channel_map

    def load_sources(self, active_sats=None):
        sources = []
        if not os.path.exists(SOURCES_XML):
            return sources
        for event, elem in iterparse(SOURCES_XML, events=("end",)):
            if elem.tag == "source":
                enabled = elem.attrib.get("enabled", "1") == "1"
                fmt = elem.attrib.get("type", "xml").lower()
                sat_raw = elem.attrib.get("sat", "").strip()
                sat_tokens = [s.strip() for s in sat_raw.split(",") if s.strip()]
                url_node = elem.find("url")
                desc_node = elem.find("description")
                if enabled and url_node is not None and url_node.text:
                    sat_ok = (
                        active_sats is None
                        or not sat_tokens
                        or "ALL" in sat_tokens
                        or any(st in active_sats for st in sat_tokens)
                    )
                    if sat_ok:
                        sources.append({
                            "name": desc_node.text.strip() if desc_node is not None else "Custom",
                            "url": url_node.text.strip(),
                            "type": fmt,
                            "sat": sat_raw,
                        })
                elem.clear()
        return sources

    def _open_url_bytes(self, url, etag_meta=None):
        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; EPGProMizouh1984/2.9.0)",
            "Accept": "*/*",
        }
        if etag_meta:
            if etag_meta.get("etag"):
                headers["If-None-Match"] = etag_meta["etag"]
            if etag_meta.get("last_modified"):
                headers["If-Modified-Since"] = etag_meta["last_modified"]
        req = Request(url, headers=headers)
        try:
            resp = _urlopen_compat(req, timeout=30)
        except HTTPError as herr:
            if herr.code == 304:
                return None, None, True
            raise
        raw_bytes = resp.read()
        new_etag = {
            "etag": resp.headers.get("ETag", ""),
            "last_modified": resp.headers.get("Last-Modified", ""),
        }
        resp.close()
        return raw_bytes, new_etag, False

    def open_in_memory_stream(self, url, fmt, etag_meta=None):
        """Fetch source and decompress .gz / .xz / .zip strictly in RAM without temp files."""
        if url.startswith("http://") or url.startswith("https://"):
            try:
                raw_bytes, new_etag, not_modified = self._open_url_bytes(url, etag_meta=etag_meta)
            except Exception as primary_exc:
                fname = url.rstrip("/").split("/")[-1]
                mirror_url = FALLBACK_MIRRORS.get(fname)
                if mirror_url:
                    self.logger.warning("Primary %s failed (%s), trying mirror %s", fname, primary_exc, mirror_url)
                    raw_bytes, new_etag, not_modified = self._open_url_bytes(mirror_url, etag_meta=None)
                    url = mirror_url
                else:
                    raise
            if not_modified:
                return None, None, None, True
        else:
            with open(url, "rb") as fp:
                raw_bytes = fp.read()
            new_etag = None

        mem_buf = io.BytesIO(raw_bytes)
        lower_url = url.lower()

        if fmt == "zip" or lower_url.endswith(".zip") or raw_bytes[:4] == b"PK\x03\x04":
            zf = zipfile.ZipFile(mem_buf, "r")
            xml_names = [n for n in zf.namelist() if n.lower().endswith(".xml")]
            target_name = xml_names[0] if xml_names else zf.namelist()[0]
            return zf.open(target_name, "r"), zf, new_etag, False

        if fmt == "gz" or lower_url.endswith(".gz") or raw_bytes[:2] == b"\x1f\x8b":
            return gzip.GzipFile(fileobj=mem_buf, mode="rb"), mem_buf, new_etag, False

        if (fmt == "xz" or lower_url.endswith(".xz")) and lzma is not None:
            return lzma.open(mem_buf, mode="rb"), mem_buf, new_etag, False

        return mem_buf, None, new_etag, False

    def _push_epg_events(self, sref, evts):
        sref_n = _native_s(sref)
        if hasattr(self.epgcache, "importEvent"):
            try:
                self.epgcache.importEvent(sref_n, evts)
                return
            except TypeError:
                try:
                    self.epgcache.importEvent(eServiceReference(sref_n), evts)
                    return
                except Exception:
                    pass
                for evt in evts:
                    try:
                        self.epgcache.importEvent(sref_n, evt)
                    except TypeError:
                        evt8 = (evt[0], evt[1], evt[2], evt[3], evt[4], evt[5], 0, ())
                        self.epgcache.importEvent(sref_n, evt8)
                return
        if hasattr(self.epgcache, "importEvents"):
            try:
                self.epgcache.importEvents([sref_n], evts)
            except TypeError:
                self.epgcache.importEvents(sref_n, evts)

    def flush_batch(self, batch):
        if not batch:
            return
        grouped = {}
        for sref, evt in batch:
            grouped.setdefault(sref, []).append(evt)
        with self._lock:
            for sref, evts in grouped.items():
                try:
                    self._push_epg_events(sref, evts)
                except Exception as exc:
                    self.logger.error("eEPGCache import error for %s: %s", sref, exc)

    def _process_single_source(self, src, ctx):
        stream = None
        parent_handle = None
        src_url = src["url"]
        try:
            etag_meta = ctx["delta_cache"]["etags"].get(src_url) if ctx["incremental"] else None
            stream, parent_handle, new_etag, not_modified = self.open_in_memory_stream(
                src_url, src["type"], etag_meta=etag_meta
            )
            if not_modified:
                self.logger.info("Delta HTTP 304 Not Modified — skipped %s", src["name"])
                return

            if new_etag and ctx["incremental"]:
                with self._lock:
                    ctx["delta_cache"]["etags"][src_url] = new_etag

            batch = []
            seen_fuzzy_ids = set()

            for event, elem in iterparse(stream, events=("end",)):
                if elem.tag == "channel" and ctx["fuzzy_enabled"] and ctx["receiver_channels"]:
                    ch_id = elem.attrib.get("id", "").strip()
                    if ch_id and ch_id not in seen_fuzzy_ids:
                        seen_fuzzy_ids.add(ch_id)
                        dn = elem.find("display-name")
                        dname = (dn.text or "").strip() if dn is not None else ch_id
                        # Match ALL receiver channels in user bouquets (even if ch_id already has a preset ref)
                        all_matches = fuzzy_resolve_all_service_refs(
                            ch_id, dname, ctx["receiver_channels"], min_score=78
                        )
                        if all_matches:
                            with self._lock:
                                refs = ctx["channel_map"].setdefault(ch_id, [])
                                for sref, score in all_matches:
                                    if sref not in refs:
                                        refs.append(sref)
                                        self.logger.info("Smart Fuzzy Map (%d%%): %s -> %s", score, dname, sref)
                    elem.clear()
                    continue

                if elem.tag == "programme":
                    ch_id = elem.attrib.get("channel", "").strip()
                    if ch_id in ctx["channel_map"]:
                        start_ts = parse_xmltv_timestamp(elem.attrib.get("start"))
                        stop_ts = parse_xmltv_timestamp(elem.attrib.get("stop"))
                        if start_ts and stop_ts and ctx["min_epoch"] <= start_ts <= ctx["max_epoch"]:
                            duration = max(60, stop_ts - start_ts)
                            title_el = elem.find("title")
                            desc_el = elem.find("desc")
                            title = (title_el.text or "").strip() if title_el is not None else ""
                            desc = (desc_el.text or "").strip() if desc_el is not None else ""
                            if ctx["strip_desc"] and len(desc) > ctx["max_desc_len"]:
                                desc = desc[:ctx["max_desc_len"] - 3] + "..."

                            # Incremental / Delta checksum comparison
                            if ctx["incremental"]:
                                fp_raw = (u"%s|%s|%s" % (stop_ts, title, desc)).encode("utf-8", "ignore")
                                crc_hex = "%x" % (zlib.crc32(fp_raw) & 0xFFFFFFFF)
                                delta_key = "%s|%d" % (ch_id, start_ts)
                                delta_val = "%s|%d" % (crc_hex, stop_ts)
                                with self._lock:
                                    if ctx["delta_events"].get(delta_key) == delta_val:
                                        ctx["delta_skipped"] += 1
                                        elem.clear()
                                        continue
                                    ctx["delta_events"][delta_key] = delta_val

                            evt_tuple = (
                                start_ts,
                                duration,
                                _native_s(title),
                                _native_s(desc[:120]),
                                _native_s(desc),
                                0,
                            )
                            for sref in ctx["channel_map"][ch_id]:
                                batch.append((sref, evt_tuple))
                            with self._lock:
                                ctx["matched_channels"].add(ch_id)
                                ctx["total_events"] += 1
                            if len(batch) >= ctx["batch_size"]:
                                self.flush_batch(batch)
                                del batch[:]
                    elem.clear()

            if batch:
                self.flush_batch(batch)
                del batch[:]
        except Exception as exc:
            with self._lock:
                ctx["errors"] += 1
            self.logger.error("Source '%s' failed: %s", src["name"], exc)
        finally:
            try:
                if stream:
                    stream.close()
                if parent_handle:
                    parent_handle.close()
            except Exception:
                pass

    def run_sync(self):
        self.is_running = True
        t_start = time.time()

        cfg = config.plugins.epg_pro_mizouh1984
        batch_size = int(cfg.batch_size.value)
        max_days = int(cfg.max_days.value)
        strip_desc = bool(cfg.strip_desc.value)
        max_desc_len = int(cfg.max_desc_len.value)
        incremental = bool(cfg.incremental_updates.value)
        auto_purge = bool(cfg.auto_purge_24h.value)
        worker_count = max(1, min(4, int(cfg.worker_threads.value)))
        fuzzy_enabled = bool(cfg.fuzzy_matching.value)

        active_sats = None
        if self.target_sat:
            active_sats = set([self.target_sat])
        elif cfg.auto_detect_satellites.value:
            active_sats = detect_installed_satellites()
            self.logger.info("Filtering EPG import by receiver satellites: %s", ", ".join(sorted(active_sats)))

        now_epoch = int(time.time())
        min_epoch = now_epoch - (2 * 3600)
        max_epoch = now_epoch + (max_days * 86400)

        delta_cache = self._load_delta_cache()
        purged_count = self._purge_expired_24h(delta_cache, now_epoch) if auto_purge else 0

        receiver_channels = load_receiver_bouquet_channels() if fuzzy_enabled else []
        channel_map = self.load_channel_map(active_sats=None, receiver_channels=receiver_channels)
        sources = self.load_sources(active_sats=active_sats)
        if not sources:
            sources = self.load_sources(active_sats=None)
        self.logger.info(
            "Starting EPG import: %d XMLTV channels, %d receiver channels, %d active feeds.",
            len(channel_map),
            len(receiver_channels),
            len(sources),
        )

        if cfg.clear_old.value and not self.target_sat and not incremental:
            try:
                self.epgcache.flushEPG()
            except Exception as exc:
                self.logger.warning("flushEPG skipped: %s", exc)

        ctx = {
            "channel_map": channel_map,
            "receiver_channels": receiver_channels,
            "fuzzy_enabled": fuzzy_enabled,
            "batch_size": batch_size,
            "strip_desc": strip_desc,
            "max_desc_len": max_desc_len,
            "incremental": incremental,
            "delta_cache": delta_cache,
            "delta_events": delta_cache.get("events", {}),
            "min_epoch": min_epoch,
            "max_epoch": max_epoch,
            "total_events": 0,
            "delta_skipped": 0,
            "errors": 0,
            "matched_channels": set(),
            "done_sources": 0,
            "total_sources": max(len(sources), 1),
        }

        work_q = queue_mod.Queue()
        for src in sources:
            work_q.put(src)

        def worker_loop():
            while True:
                try:
                    src = work_q.get_nowait()
                except queue_mod.Empty:
                    return
                try:
                    if self.on_progress:
                        pct = int((ctx["done_sources"] / float(ctx["total_sources"])) * 90)
                        self.on_progress(pct, "Worker Fetching (RAM): %s" % src["name"])
                    self._process_single_source(src, ctx)
                finally:
                    with self._lock:
                        ctx["done_sources"] += 1
                    work_q.task_done()

        threads = []
        actual_workers = min(worker_count, max(len(sources), 1))
        for _idx in range(actual_workers):
            t = threading.Thread(target=worker_loop)
            t.daemon = True
            t.start()
            threads.append(t)

        for t in threads:
            t.join()

        if incremental:
            self._save_delta_cache(delta_cache)

        try:
            if hasattr(self.epgcache, "save"):
                self.epgcache.save()
        except Exception as exc:
            self.logger.warning("eEPGCache.save() warning: %s", exc)

        duration_sec = round(time.time() - t_start, 2)
        speed = int((ctx["total_events"] + ctx["delta_skipped"]) / max(duration_sec, 0.1))

        summary = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "events": ctx["total_events"],
            "delta_skipped": ctx["delta_skipped"],
            "purged": purged_count,
            "workers": actual_workers,
            "channels": len(ctx["matched_channels"]),
            "duration": duration_sec,
            "speed": speed,
            "errors": ctx["errors"],
        }
        try:
            if not os.path.exists("/etc/epg-pro-mizouh1984"):
                os.makedirs("/etc/epg-pro-mizouh1984")
            with open(STATS_PATH, "w") as fp:
                json.dump(summary, fp, indent=2)
        except Exception:
            pass

        self.is_running = False
        if self.on_complete:
            self.on_complete(summary)
        return summary

    def start_async(self):
        t = threading.Thread(target=self.run_sync)
        t.daemon = True
        t.start()
