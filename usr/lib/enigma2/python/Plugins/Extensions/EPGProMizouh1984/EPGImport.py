# -*- coding: utf-8 -*-
from __future__ import absolute_import, print_function
import os
import io
import sys
import ssl
import gzip
import zipfile
import re
import zlib
import time
import calendar
import json
import threading
import logging
try:
    from logging.handlers import RotatingFileHandler
except ImportError:
    RotatingFileHandler = None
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

from enigma import eEPGCache, eServiceReference, eTimer
from Components.config import config
from Tools import Notifications
from Screens.MessageBox import MessageBox
from . import _
from .SatelliteScanner import (
    detect_installed_satellites,
    detect_sat_from_service_ref,
    expand_satellite_aliases,
    is_iptv_service_ref,
)
from .PosterFetcher import prefetch_posters_batch
from .SmartMapper import (
    build_receiver_index,
    clean_iptv_service_ref,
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
    "qatar.xml.gz": "https://epgshare01.online/epgshare01/epg_ripper_BEIN1.xml.gz",
    "epg_ripper_EG1.xml.gz": "https://www.open-epg.com/files/egypt.xml.gz",
    "egypt.xml.gz": "https://epgshare01.online/epgshare01/epg_ripper_EG1.xml.gz",
    "epg_ripper_SA1.xml.gz": "https://www.open-epg.com/files/saudiarabia.xml.gz",
    "epg_ripper_SA2.xml.gz": "https://epgshare01.online/epgshare01/epg_ripper_SA1.xml.gz",
    "saudiarabia.xml.gz": "https://epgshare01.online/epgshare01/epg_ripper_SA1.xml.gz",
    "epg_ripper_AE1.xml.gz": "https://www.open-epg.com/files/uae.xml.gz",
    "uae.xml.gz": "https://epgshare01.online/epgshare01/epg_ripper_AE1.xml.gz",
    "epg_ripper_ALJAZEERA1.xml.gz": "https://epgshare01.online/epgshare01/epg_ripper_AE1.xml.gz",
    "morocco.xml.gz": "https://epgshare01.online/epgshare01/epg_ripper_AE1.xml.gz",
    "epg_ripper_FR1.xml.gz": "https://www.open-epg.com/files/france.xml.gz",
    "epg_ripper_DE1.xml.gz": "https://www.open-epg.com/files/germany.xml.gz",
    "epg_ripper_AT1.xml.gz": "https://www.open-epg.com/files/austria.xml.gz",
    "epg_ripper_NL1.xml.gz": "https://www.open-epg.com/files/netherlands.xml.gz",
    "epg_ripper_IT1.xml.gz": "https://www.open-epg.com/files/italy.xml.gz",
    "epg_ripper_CH1.xml.gz": "https://www.open-epg.com/files/switzerland.xml.gz",
    "epg_ripper_GR1.xml.gz": "https://www.open-epg.com/files/greece.xml.gz",
    "epg_ripper_ES1.xml.gz": "https://www.open-epg.com/files/spain.xml.gz",
    "epg_ripper_UK1.xml.gz": "https://www.open-epg.com/files/unitedkingdom.xml.gz",
    "epg_ripper_PT1.xml.gz": "https://www.open-epg.com/files/portugal.xml.gz",
    "epg_ripper_BG1.xml.gz": "https://www.open-epg.com/files/bulgaria.xml.gz",
    "epg_ripper_TR1.xml.gz": "https://www.open-epg.com/files/turkey.xml.gz",
    "epg_ripper_PL1.xml.gz": "https://www.open-epg.com/files/poland.xml.gz",
    "epg_ripper_HR1.xml.gz": "https://www.open-epg.com/files/croatia.xml.gz",
    "epg_ripper_AL1.xml.gz": "https://www.open-epg.com/files/albania.xml.gz",
    "epg_ripper_RS1.xml.gz": "https://www.open-epg.com/files/serbia.xml.gz",
    "epg_ripper_BA1.xml.gz": "https://www.open-epg.com/files/bosnia.xml.gz",
    "epg_ripper_SK1.xml.gz": "https://www.open-epg.com/files/slovakia.xml.gz",
    "epg_ripper_RO1.xml.gz": "https://www.open-epg.com/files/romania.xml.gz",
    "epg_ripper_NO1.xml.gz": "https://www.open-epg.com/files/norway.xml.gz",
    "epg_ripper_SE1.xml.gz": "https://www.open-epg.com/files/sweden.xml.gz",
    "epg_ripper_DK1.xml.gz": "https://www.open-epg.com/files/denmark.xml.gz",
    "epg_ripper_FI1.xml.gz": "https://www.open-epg.com/files/finland.xml.gz",
    "epg_ripper_HU1.xml.gz": "https://www.open-epg.com/files/hungary.xml.gz",
    "epg_ripper_CZ1.xml.gz": "https://www.open-epg.com/files/czech.xml.gz",
    "epg_ripper_US1.xml.gz": "https://www.open-epg.com/files/unitedstates.xml.gz",
    "epg_ripper_CA1.xml.gz": "https://www.open-epg.com/files/canada.xml.gz",
    "epg_ripper_ZA1.xml.gz": "https://www.open-epg.com/files/southafrica.xml.gz",
}

_XML_CTRL_RE = re.compile(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_AR_PREFIX_ID_RE = re.compile(r"^(?:en|ar|fr|de|es|tr|ara|eng)[:.\-]+", re.IGNORECASE)


def _strip_id_prefix(xmltv_id):
    return _AR_PREFIX_ID_RE.sub("", (xmltv_id or "").strip()).strip()


class _SanitizingStream(object):
    """Streaming wrapper that strips UTF-8 BOM and illegal XML 1.0 control chars without buffering the whole file."""

    def __init__(self, inner):
        self._inner = inner
        self._first = True

    def read(self, size=-1):
        chunk = self._inner.read(size)
        if not chunk:
            return chunk
        if self._first:
            self._first = False
            if chunk.startswith(b"\xef\xbb\xbf"):
                chunk = chunk[3:]
        if _XML_CTRL_RE.search(chunk):
            chunk = _XML_CTRL_RE.sub(b"", chunk)
        return chunk

    def close(self):
        if hasattr(self._inner, "close"):
            self._inner.close()


def _sanitize_xml_stream(raw_stream):
    return _SanitizingStream(raw_stream)


def _pick_localized_text(elem, tag_name, prefer_ar=False):
    nodes = elem.findall(tag_name)
    if not nodes:
        return ""
    first_nonempty = ""
    for node in nodes:
        txt = (node.text or "").strip()
        if not txt:
            continue
        if not first_nonempty:
            first_nonempty = txt
        lang = (node.attrib.get("lang") or "").strip().lower()
        if prefer_ar and lang.startswith("ar"):
            return txt
        if not prefer_ar and (not lang or lang.startswith("en") or lang.startswith("ar")):
            return txt
    return first_nonempty


def _native_s(val):
    if sys.version_info[0] < 3:
        try:
            if isinstance(val, unicode):
                return val.encode("utf-8", "ignore")
        except Exception:
            pass
    return str(val) if val is not None else ""


def _urlopen_compat(req, timeout=15):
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
            if RotatingFileHandler is not None:
                handler = RotatingFileHandler(LOG_PATH, maxBytes=512 * 1024, backupCount=3)
            else:
                handler = logging.FileHandler(LOG_PATH)
        except Exception:
            handler = logging.StreamHandler()
        formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    return logger


def parse_xmltv_timestamp(ts_str):
    if not ts_str:
        return None
    try:
        parts = str(ts_str).strip().split()
        if not parts:
            return None
        digits = parts[0].rstrip("Zz")[:14]
        if len(digits) < 12 or not digits.isdigit():
            return None
        if len(digits) == 12:
            digits += "00"
        dt = datetime.strptime(digits, "%Y%m%d%H%M%S")
        offset_sec = 0
        if len(parts) > 1:
            tz = parts[1].strip().replace(":", "")
            if len(tz) == 5 and tz[0] in ("+", "-") and tz[1:].isdigit():
                sign = 1 if tz[0] == "+" else -1
                oh = int(tz[1:3])
                om = int(tz[3:5])
                offset_sec = sign * (oh * 3600 + om * 60)
        return int(calendar.timegm(dt.timetuple())) - offset_sec
    except Exception:
        return None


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
        try:
            if hasattr(self.epgcache, "cleanLoop"):
                self.epgcache.cleanLoop()
        except Exception:
            pass
        if stale_keys:
            self.logger.info("Auto-Purge >24h: pruned %d expired EPG records.", len(stale_keys))
        return len(stale_keys)

    def _register_channel_ref(self, channel_map, xmltv_id, sref):
        if not xmltv_id or not sref:
            return
        for key in (xmltv_id, xmltv_id.lower(), _strip_id_prefix(xmltv_id), _strip_id_prefix(xmltv_id).lower()):
            if key:
                refs = channel_map.setdefault(key, [])
                if sref not in refs:
                    refs.append(sref)

    def load_channel_map(self, active_sats=None, receiver_channels=None, receiver_index=None, sref_sat_map=None):
        channel_map = {}
        channel_names = {}
        if sref_sat_map is None:
            sref_sat_map = {}
        expanded_active = expand_satellite_aliases(active_sats)
        manual_links = load_manual_mappings()
        if os.path.exists(CHANNELS_XML):
            for event, elem in iterparse(CHANNELS_XML, events=("end",)):
                if elem.tag == "channel":
                    xmltv_id = elem.attrib.get("id", "").strip()
                    cname = elem.attrib.get("name", "").strip()
                    raw_sref = (elem.text or "").strip()
                    sref, _iname = clean_iptv_service_ref(raw_sref)
                    enabled = elem.attrib.get("enabled", "1") == "1"
                    sat = detect_sat_from_service_ref(sref) or elem.attrib.get("sat", "").strip()
                    if sref and sat:
                        sref_sat_map[sref] = sat
                    if xmltv_id and sref and enabled:
                        sat_ok = (
                            expanded_active is None
                            or not sat
                            or sat == "IPTV"
                            or sat in expanded_active
                        )
                        if sat_ok:
                            self._register_channel_ref(channel_map, xmltv_id, sref)
                            if cname:
                                channel_names[xmltv_id] = cname
                    elem.clear()
        if receiver_channels:
            idx_data = receiver_index if receiver_index is not None else build_receiver_index(receiver_channels)
            for xmltv_id, cname in channel_names.items():
                for matched_sref, _score in fuzzy_resolve_all_service_refs(
                    xmltv_id, cname, receiver_channels, min_score=84, receiver_index=idx_data
                ):
                    msat = detect_sat_from_service_ref(matched_sref)
                    if msat:
                        sref_sat_map[matched_sref] = msat
                    sat_ok = (
                        expanded_active is None
                        or not msat
                        or msat == "IPTV"
                        or msat in expanded_active
                    )
                    if sat_ok:
                        self._register_channel_ref(channel_map, xmltv_id, matched_sref)
        for src_name, pair in manual_links.items():
            xid, raw_sref = pair
            sref, _iname = clean_iptv_service_ref(raw_sref)
            if xid and sref:
                msat = detect_sat_from_service_ref(sref)
                if msat:
                    sref_sat_map[sref] = msat
                sat_ok = (
                    expanded_active is None
                    or not msat
                    or msat == "IPTV"
                    or msat in expanded_active
                )
                if sat_ok:
                    self._register_channel_ref(channel_map, xid, sref)
        return channel_map

    def load_sources(self, active_sats=None):
        sources = []
        expanded_active = expand_satellite_aliases(active_sats)
        has_iptv = bool(expanded_active and "IPTV" in expanded_active)
        only_iptv = bool(has_iptv and len(expanded_active) == 1)
        if not os.path.exists(SOURCES_XML):
            return sources
        for event, elem in iterparse(SOURCES_XML, events=("end",)):
            if elem.tag == "source":
                enabled = elem.attrib.get("enabled", "1") == "1"
                fmt = elem.attrib.get("type", "xml").lower()
                sat_raw = elem.attrib.get("sat", "").strip()
                sat_tokens = expand_satellite_aliases(set(s.strip() for s in sat_raw.split(",") if s.strip())) or set()
                url_node = elem.find("url")
                desc_node = elem.find("description")
                if enabled and url_node is not None and url_node.text:
                    sat_ok = (
                        expanded_active is None
                        or only_iptv
                        or not sat_tokens
                        or "ALL" in sat_tokens
                        or (has_iptv and "IPTV" in sat_tokens)
                        or any(st in expanded_active for st in sat_tokens)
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
            "User-Agent": "Mozilla/5.0 (compatible; EPGProMizouh1984/3.0.1)",
            "Accept": "*/*",
        }
        if etag_meta:
            if etag_meta.get("etag"):
                headers["If-None-Match"] = etag_meta["etag"]
            if etag_meta.get("last_modified"):
                headers["If-Modified-Since"] = etag_meta["last_modified"]
        req = Request(url, headers=headers)
        try:
            resp = _urlopen_compat(req, timeout=15)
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
            names = zf.namelist()
            if not names:
                raise ValueError("Empty zip archive")
            xml_names = [n for n in names if n.lower().endswith(".xml")]
            target_name = xml_names[0] if xml_names else names[0]
            return zf.open(target_name, "r"), zf, new_etag, False

        if fmt == "gz" or lower_url.endswith(".gz") or raw_bytes[:2] == b"\x1f\x8b":
            return gzip.GzipFile(fileobj=mem_buf, mode="rb"), mem_buf, new_etag, False

        if (fmt == "xz" or lower_url.endswith(".xz")) and lzma is not None:
            return lzma.open(mem_buf, mode="rb"), mem_buf, new_etag, False

        return mem_buf, None, new_etag, False

    def _push_epg_events(self, sref, evts):
        if self.epgcache is None:
            self.epgcache = eEPGCache.getInstance()
        if self.epgcache is None or not evts:
            return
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
                # For IPTV refs with non-zero SID/TSID/ONID, some Enigma2 builds expect 10-field header
                if is_iptv_service_ref(sref_n):
                    parts = sref_n.split(":")
                    if len(parts) >= 10 and (parts[3] not in ("", "0") or parts[4] not in ("", "0")):
                        hdr10 = ":".join(parts[:10]) + ":"
                        try:
                            self.epgcache.importEvent(hdr10, evts)
                            return
                        except Exception:
                            pass
                if hasattr(self.epgcache, "importEvents"):
                    try:
                        self.epgcache.importEvents([sref_n], evts)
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
            local_fuzzy_adds = {}
            local_delta_updates = {}
            local_matched = set()
            local_poster_titles = []
            local_events = 0
            local_delta_skipped = 0

            src_sats = expand_satellite_aliases(
                set(s.strip() for s in (src.get("sat") or "").split(",") if s.strip())
            ) or set()
            is_arabic_feed = any(s in src_sats for s in ("7.0W", "7.3W", "8.0W", "25.5E", "26.0E"))
            enforce_src_sat = bool(src_sats and "ALL" not in src_sats and "IPTV" not in src_sats)
            channel_map = ctx["channel_map"]
            sref_sat_map = ctx["sref_sat_map"]
            receiver_index = ctx.get("receiver_index")
            receiver_channels = ctx["receiver_channels"]
            delta_events = ctx["delta_events"]
            incremental = ctx["incremental"]
            strip_desc = ctx["strip_desc"]
            max_desc_len = ctx["max_desc_len"]
            min_epoch = ctx["min_epoch"]
            max_epoch = ctx["max_epoch"]
            batch_size = ctx["batch_size"]
            fuzzy_active = bool(ctx["fuzzy_enabled"] and receiver_index)
            collect_posters = bool(ctx.get("poster_enabled"))

            clean_stream = _sanitize_xml_stream(stream)
            for _event, elem in iterparse(clean_stream, events=("end",)):
                attrib = elem.attrib or {}
                if elem.tag == "channel":
                    if fuzzy_active:
                        ch_id = (attrib.get("id") or "").strip()
                        if ch_id and ch_id not in seen_fuzzy_ids:
                            seen_fuzzy_ids.add(ch_id)
                            dnames = [
                                (dn.text or "").strip()
                                for dn in elem.findall("display-name")
                                if dn is not None and (dn.text or "").strip()
                            ]
                            primary_dn = dnames[0] if dnames else ch_id
                            extra_dns = dnames[1:] if len(dnames) > 1 else None
                            all_matches = fuzzy_resolve_all_service_refs(
                                ch_id,
                                primary_dn,
                                receiver_channels,
                                min_score=84,
                                receiver_index=receiver_index,
                                extra_names=extra_dns,
                            )
                            if all_matches:
                                filtered_refs = []
                                for m_sref, _m_score in all_matches:
                                    m_sat = sref_sat_map.get(m_sref) or detect_sat_from_service_ref(m_sref)
                                    if m_sat:
                                        sref_sat_map[m_sref] = m_sat
                                    if (not enforce_src_sat) or (not m_sat) or (m_sat == "IPTV") or (m_sat in src_sats):
                                        filtered_refs.append(m_sref)
                                if filtered_refs:
                                    local_fuzzy_adds[ch_id] = filtered_refs
                    elem.clear()
                    continue

                if elem.tag == "programme":
                    if local_fuzzy_adds:
                        with self._lock:
                            for fid, srefs in local_fuzzy_adds.items():
                                for sref in srefs:
                                    self._register_channel_ref(channel_map, fid, sref)
                        local_fuzzy_adds.clear()

                    ch_id = (attrib.get("channel") or "").strip()
                    ch_id_clean = _strip_id_prefix(ch_id)
                    sref_list = (
                        channel_map.get(ch_id)
                        or channel_map.get(ch_id.lower())
                        or channel_map.get(ch_id_clean)
                        or channel_map.get(ch_id_clean.lower())
                    )
                    if sref_list and enforce_src_sat:
                        isolated_refs = []
                        for sref in sref_list:
                            s_sat = sref_sat_map.get(sref) or detect_sat_from_service_ref(sref)
                            if (not s_sat) or (s_sat == "IPTV") or (s_sat in src_sats):
                                isolated_refs.append(sref)
                        sref_list = isolated_refs
                    if sref_list:
                        start_ts = parse_xmltv_timestamp(attrib.get("start"))
                        stop_ts = parse_xmltv_timestamp(attrib.get("stop"))
                        if start_ts and stop_ts and min_epoch <= start_ts <= max_epoch:
                            duration = max(60, stop_ts - start_ts)
                            title = _pick_localized_text(elem, "title", prefer_ar=is_arabic_feed)
                            sub_title = _pick_localized_text(elem, "sub-title", prefer_ar=is_arabic_feed)
                            desc = _pick_localized_text(elem, "desc", prefer_ar=is_arabic_feed)
                            if sub_title and not desc:
                                desc = sub_title
                            elif sub_title and desc and sub_title not in desc:
                                desc = sub_title + " — " + desc
                            if collect_posters and title and len(local_poster_titles) < 12 and start_ts >= min_epoch:
                                local_poster_titles.append(title)
                            if strip_desc and len(desc) > max_desc_len:
                                desc = desc[:max_desc_len - 3] + "..."

                            if incremental:
                                fp_raw = (u"%s|%s|%s" % (stop_ts, title, desc)).encode("utf-8", "ignore")
                                crc_hex = "%x" % (zlib.crc32(fp_raw) & 0xFFFFFFFF)
                                delta_key = "%s|%d" % (ch_id, start_ts)
                                delta_val = "%s|%d" % (crc_hex, stop_ts)
                                if delta_events.get(delta_key) == delta_val:
                                    local_delta_skipped += 1
                                    elem.clear()
                                    continue
                                local_delta_updates[delta_key] = delta_val

                            evt_tuple = (
                                start_ts,
                                duration,
                                _native_s(title),
                                _native_s(sub_title[:120] if sub_title else desc[:120]),
                                _native_s(desc),
                                0,
                            )
                            for sref in sref_list:
                                batch.append((sref, evt_tuple))
                            local_matched.add(ch_id)
                            local_events += 1
                            if len(batch) >= batch_size:
                                self.flush_batch(batch)
                                del batch[:]
                    elem.clear()

            if batch:
                self.flush_batch(batch)
                del batch[:]

            with self._lock:
                if local_delta_updates:
                    delta_events.update(local_delta_updates)
                if local_poster_titles and len(ctx["poster_titles"]) < 30:
                    ctx["poster_titles"].extend(local_poster_titles[: 30 - len(ctx["poster_titles"])])
                ctx["matched_channels"].update(local_matched)
                ctx["total_events"] += local_events
                ctx["delta_skipped"] += local_delta_skipped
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

        if self.on_progress:
            self.on_progress(10, "Indexing receiver channels...")

        sref_sat_map = {}
        receiver_channels = load_receiver_bouquet_channels() if fuzzy_enabled else []
        receiver_index = build_receiver_index(receiver_channels) if fuzzy_enabled else None
        channel_map = self.load_channel_map(
            active_sats=active_sats,
            receiver_channels=receiver_channels,
            receiver_index=receiver_index,
            sref_sat_map=sref_sat_map,
        )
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

        poster_enabled = bool(getattr(getattr(cfg, "poster_enabled", None), "value", False))
        ctx = {
            "channel_map": channel_map,
            "sref_sat_map": sref_sat_map,
            "receiver_channels": receiver_channels,
            "receiver_index": receiver_index,
            "fuzzy_enabled": fuzzy_enabled,
            "poster_enabled": poster_enabled,
            "poster_titles": [],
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
                        pct = 15 + int((ctx["done_sources"] / float(ctx["total_sources"])) * 78)
                        self.on_progress(pct, "Background Sync (RAM): %s" % src["name"])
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

        if ctx.get("poster_enabled") and ctx.get("poster_titles"):
            try:
                prefetch_posters_batch(ctx["poster_titles"], max_items=25)
            except Exception:
                pass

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


class BackgroundImportManager(object):
    """Global coordinator so manual/bouquet EPG import keeps running after exiting the plugin and notifies Live TV on completion."""

    def __init__(self, session=None):
        self.session = session
        self.engine = None
        self.state = {
            "running": False,
            "percent": 0,
            "msg": "",
            "done": False,
            "summary": None,
            "ui_consumed": False,
        }
        self._lock = threading.Lock()
        self._watch_timer = eTimer()
        self._watch_timer.callback.append(self._check_completion_on_main_thread)

    def get_state(self):
        with self._lock:
            return dict(self.state)

    def consume_ui_completion(self):
        with self._lock:
            self.state["ui_consumed"] = True

    def start_import(self, session=None, target_sat=None):
        if session is not None:
            self.session = session
        with self._lock:
            if self.state["running"]:
                return False, _("Import already in progress...")
            self.state = {
                "running": True,
                "percent": 5,
                "msg": _("Background import started..."),
                "done": False,
                "summary": None,
                "ui_consumed": False,
            }
        self.engine = EPGImportEngine(
            on_progress=self._on_progress,
            on_complete=self._on_complete,
            target_sat=target_sat,
        )
        self.engine.start_async()
        try:
            self._watch_timer.start(450, False)
        except Exception:
            pass
        return True, self.state["msg"]

    def _on_progress(self, percent, msg):
        with self._lock:
            self.state["percent"] = int(percent)
            self.state["msg"] = str(msg)

    def _on_complete(self, summary):
        with self._lock:
            self.state["percent"] = 100
            self.state["summary"] = summary
            self.state["running"] = False
            self.state["done"] = True

    def _check_completion_on_main_thread(self):
        with self._lock:
            if self.state["running"]:
                return
            done = self.state["done"]
            consumed = self.state["ui_consumed"]
            summary = self.state["summary"]
        try:
            self._watch_timer.stop()
        except Exception:
            pass
        if done and not consumed and summary is not None:
            self._dispatch_live_tv_popup(summary)

    def _dispatch_live_tv_popup(self, summary):
        try:
            cfg = config.plugins.epg_pro_mizouh1984
            if not cfg.osd_notify.value:
                return
            has_errors = summary.get("errors", 0) > 0
            msg = _(
                "EPG PRO mizouh1984: Import completed! %d events (%d ch) in %.1fs (%d errors)"
            ) % (
                summary.get("events", 0),
                summary.get("channels", 0),
                summary.get("duration", 0.0),
                summary.get("errors", 0),
            )
            msg_type = MessageBox.TYPE_WARNING if has_errors else MessageBox.TYPE_INFO
            Notifications.AddPopup(
                msg,
                msg_type,
                int(cfg.osd_duration.value),
                "EPGProMizouh1984BgNotify",
            )
        except Exception:
            pass


_BG_IMPORT_MANAGER = None


def get_bg_import_manager(session=None):
    global _BG_IMPORT_MANAGER
    if _BG_IMPORT_MANAGER is None:
        _BG_IMPORT_MANAGER = BackgroundImportManager(session=session)
    elif session is not None:
        _BG_IMPORT_MANAGER.session = session
    return _BG_IMPORT_MANAGER
