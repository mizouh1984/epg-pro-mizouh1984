# -*- coding: utf-8 -*-
from __future__ import absolute_import, print_function
import glob
import json
import os
import re

MANUAL_MAPPINGS_PATH = "/etc/epg-pro-mizouh1984/manual_mappings.json"
BOUQUETS_DIR = "/etc/enigma2"

NOISE_TOKENS = set([
    "hd", "fhd", "uhd", "4k", "8k", "sd", "hevc", "h265", "vip",
    "ar", "us", "uk", "fr", "de", "es", "tr", "it", "pl",
    "tv", "channel", "plus", "raw", "backup", "bak",
])

PREFIX_RE = re.compile(
    r"^(ar|en|fr|de|es|tr|us|uk|it|pl|nl|pt|vip|uhd|fhd|hd|sd|4k|8k|hevc|bein|osn)\s*[:|\-]\s*",
    re.IGNORECASE,
)


def normalize_channel_name(raw):
    if not raw:
        return ""
    s = raw.strip().lower()
    s = re.sub(r"\[[^\]]*\]", " ", s)
    s = re.sub(r"\([^)]*\)", " ", s)
    prev = None
    while prev != s:
        prev = s
        s = PREFIX_RE.sub("", s).strip()
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    tokens = []
    for tok in s.split():
        if tok and tok not in NOISE_TOKENS:
            tokens.append("sport" if tok == "sports" else tok)
    return " ".join(tokens)


def levenshtein_distance(a, b):
    m, n = len(a), len(b)
    if m == 0:
        return n
    if n == 0:
        return m
    dp = list(range(n + 1))
    for i in range(1, m + 1):
        prev_diag = dp[0]
        dp[0] = i
        for j in range(1, n + 1):
            temp = dp[j]
            cost = 0 if a[i - 1] == b[j - 1] else 1
            dp[j] = min(dp[j] + 1, dp[j - 1] + 1, prev_diag + cost)
            prev_diag = temp
    return dp[n]


def fuzzy_similarity(name_a, name_b):
    na = normalize_channel_name(name_a)
    nb = normalize_channel_name(name_b)
    if not na or not nb:
        return 0
    if na == nb:
        return 100
    dist = levenshtein_distance(na, nb)
    max_len = max(len(na), len(nb))
    score = int(max(0.0, 1.0 - (dist / float(max_len))) * 100)
    if na in nb or nb in na:
        score = max(score, 84)
    return min(100, score)


def load_manual_mappings():
    if not os.path.exists(MANUAL_MAPPINGS_PATH):
        return {}
    try:
        with open(MANUAL_MAPPINGS_PATH, "r") as fp:
            data = json.load(fp)
        out = {}
        if isinstance(data, list):
            for row in data:
                src = (row.get("sourceName") or "").strip().lower()
                xid = (row.get("xmltvId") or "").strip()
                sref = (row.get("serviceRef") or "").strip()
                if src and sref:
                    out[src] = (xid, sref)
        elif isinstance(data, dict):
            for k, v in data.items():
                if isinstance(v, dict) and v.get("serviceRef"):
                    out[k.strip().lower()] = (v.get("xmltvId", ""), v.get("serviceRef", ""))
        return out
    except Exception:
        return {}


def save_manual_mapping(source_name, xmltv_id, service_ref):
    records = []
    if os.path.exists(MANUAL_MAPPINGS_PATH):
        try:
            with open(MANUAL_MAPPINGS_PATH, "r") as fp:
                existing = json.load(fp)
                if isinstance(existing, list):
                    records = existing
        except Exception:
            records = []
    key = source_name.strip().lower()
    records = [r for r in records if (r.get("sourceName") or "").strip().lower() != key]
    records.append({
        "sourceName": source_name.strip(),
        "xmltvId": xmltv_id.strip(),
        "serviceRef": service_ref.strip(),
    })
    if not os.path.exists("/etc/epg-pro-mizouh1984"):
        os.makedirs("/etc/epg-pro-mizouh1984")
    with open(MANUAL_MAPPINGS_PATH, "w") as fp:
        json.dump(records, fp, indent=2)


def load_receiver_bouquet_channels():
    """Read receiver service_refs + names from Enigma2 userbouquets for fuzzy matching."""
    bouquet_channels = []
    seen = set()
    for bpath in sorted(glob.glob(os.path.join(BOUQUETS_DIR, "userbouquet.*.tv"))):
        try:
            last_sref = None
            with open(bpath, "rb") as fp:
                for raw in fp:
                    line = raw.decode("utf-8", "ignore").strip()
                    if line.startswith("#SERVICE "):
                        last_sref = line[9:].strip()
                    elif line.startswith("#DESCRIPTION ") and last_sref:
                        cname = line[13:].strip()
                        if cname and last_sref not in seen:
                            seen.add(last_sref)
                            bouquet_channels.append((cname, last_sref))
                        last_sref = None
        except Exception:
            pass
    return bouquet_channels


def fuzzy_resolve_service_ref(xmltv_id, display_name, receiver_channels, min_score=74):
    """Find best matching receiver service_ref via Levenshtein distance & prefix/suffix stripping."""
    best_sref = None
    best_score = 0
    probe_b = (xmltv_id.split(".")[0] if xmltv_id else "")
    for cname, sref in receiver_channels:
        s1 = fuzzy_similarity(display_name or xmltv_id, cname)
        s2 = fuzzy_similarity(probe_b, cname) if probe_b else 0
        score = max(s1, s2)
        if score > best_score:
            best_score = score
            best_sref = sref
    if best_sref and best_score >= min_score:
        return best_sref, best_score
    return None, best_score
