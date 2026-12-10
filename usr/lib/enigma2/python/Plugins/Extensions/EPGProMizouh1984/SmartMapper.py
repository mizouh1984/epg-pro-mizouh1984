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
                if not isinstance(row, dict):
                    continue
                src = (row.get("sourceName") or "").strip().lower()
                xid = (row.get("xmltvId") or "").strip()
                sref = (row.get("serviceRef") or "").strip()
                if src and sref:
                    out[src] = (xid, sref)
        elif isinstance(data, dict):
            for k, v in data.items():
                if isinstance(v, dict) and v.get("serviceRef"):
                    out[str(k or "").strip().lower()] = (str(v.get("xmltvId") or ""), str(v.get("serviceRef") or ""))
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
                    records = [r for r in existing if isinstance(r, dict)]
        except Exception:
            records = []
    key = (source_name or "").strip().lower()
    records = [r for r in records if isinstance(r, dict) and (r.get("sourceName") or "").strip().lower() != key]
    records.append({
        "sourceName": (source_name or "").strip(),
        "xmltvId": (xmltv_id or "").strip(),
        "serviceRef": (service_ref or "").strip(),
    })
    if not os.path.exists("/etc/epg-pro-mizouh1984"):
        os.makedirs("/etc/epg-pro-mizouh1984")
    with open(MANUAL_MAPPINGS_PATH, "w") as fp:
        json.dump(records, fp, indent=2)


def _load_lamedb_services():
    """Parse /etc/enigma2/lamedb services section to resolve DVB-S/S2 channel names & refs."""
    lamedb_map = {}
    records = []
    lamedb_path = os.path.join(BOUQUETS_DIR, "lamedb")
    if not os.path.exists(lamedb_path):
        return lamedb_map, records
    try:
        in_services = False
        lines = []
        with open(lamedb_path, "rb") as fp:
            for raw in fp:
                lines.append(raw.decode("utf-8", "ignore").rstrip("\r\n"))
        i = 0
        total = len(lines)
        while i < total:
            line = lines[i].strip()
            if line == "services":
                in_services = True
                i += 1
                continue
            if in_services and line == "end":
                break
            if in_services:
                parts = line.split(":")
                if len(parts) >= 5 and i + 2 < total:
                    sid, ns, tsid, onid, stype = parts[0], parts[1], parts[2], parts[3], parts[4]
                    cname = lines[i + 1].strip()
                    try:
                        stype_hex = "%X" % int(stype)
                    except Exception:
                        stype_hex = "1"
                    sid_u = sid.lstrip("0") or "0"
                    tsid_u = tsid.lstrip("0") or "0"
                    onid_u = onid.lstrip("0") or "0"
                    ns_u = ns.lstrip("0") or "0"
                    sref = ("1:0:%s:%s:%s:%s:%s:0:0:0:" % (stype_hex, sid_u, tsid_u, onid_u, ns_u)).upper()
                    key = "%s:%s:%s:%s" % (sid_u.upper(), tsid_u.upper(), onid_u.upper(), ns_u.upper())
                    if cname:
                        lamedb_map[key] = cname
                        lamedb_map[sref] = cname
                        records.append((cname, sref))
                    i += 3
                    continue
            i += 1
    except Exception:
        pass
    return lamedb_map, records


def _extract_sref_lookup_key(sref):
    if not sref:
        return ""
    parts = str(sref).strip().split(":")
    if len(parts) >= 7:
        sid = (parts[3].lstrip("0") or "0").upper()
        tsid = (parts[4].lstrip("0") or "0").upper()
        onid = (parts[5].lstrip("0") or "0").upper()
        ns = (parts[6].lstrip("0") or "0").upper()
        return "%s:%s:%s:%s" % (sid, tsid, onid, ns)
    return ""


def load_receiver_bouquet_channels():
    """Read receiver service_refs + names from Enigma2 userbouquets and lamedb for fuzzy matching."""
    lamedb_map, lamedb_records = _load_lamedb_services()
    bouquet_channels = []
    seen_keys = set()
    for bpath in sorted(glob.glob(os.path.join(BOUQUETS_DIR, "userbouquet.*.tv"))):
        try:
            with open(bpath, "rb") as fp:
                raw_lines = [r.decode("utf-8", "ignore").strip() for r in fp]
            idx = 0
            while idx < len(raw_lines):
                line = raw_lines[idx]
                if line.startswith("#SERVICE "):
                    sref = line[9:].strip()
                    if not sref or sref.startswith("1:64:"):
                        idx += 1
                        continue
                    cname = ""
                    if idx + 1 < len(raw_lines) and raw_lines[idx + 1].startswith("#DESCRIPTION "):
                        cname = raw_lines[idx + 1][13:].strip()
                        idx += 1
                    dedupe_key = _extract_sref_lookup_key(sref) or sref.upper()
                    if not cname:
                        cname = lamedb_map.get(sref.upper()) or lamedb_map.get(dedupe_key, "")
                    if cname and dedupe_key not in seen_keys:
                        seen_keys.add(dedupe_key)
                        bouquet_channels.append((cname, sref))
                idx += 1
        except Exception:
            pass
    for cname, sref in lamedb_records:
        dedupe_key = _extract_sref_lookup_key(sref) or sref.upper()
        if dedupe_key not in seen_keys:
            seen_keys.add(dedupe_key)
            bouquet_channels.append((cname, sref))
    return bouquet_channels


def build_receiver_index(receiver_channels):
    """Pre-index receiver channels once into exact-normalized and inverted token maps."""
    exact_map = {}
    token_map = {}
    entries = []
    for cname, sref in (receiver_channels or []):
        norm = normalize_channel_name(cname)
        if not norm:
            continue
        idx = len(entries)
        toks = set(norm.split())
        entries.append((norm, toks, sref))
        exact_map.setdefault(norm, []).append(sref)
        for tok in toks:
            if len(tok) >= 2 or tok.isdigit():
                token_map.setdefault(tok, []).append(idx)
    return {"entries": entries, "exact": exact_map, "tokens": token_map}


def fuzzy_resolve_all_service_refs(xmltv_id, display_name, receiver_channels, min_score=76, receiver_index=None):
    """Find matching receiver service_refs via O(1) exact index + bounded token-indexed Levenshtein."""
    if not receiver_channels and not receiver_index:
        return []
    idx_data = receiver_index if receiver_index is not None else build_receiver_index(receiver_channels)
    exact_map = idx_data["exact"]
    token_map = idx_data["tokens"]
    entries = idx_data["entries"]

    probe_b = (xmltv_id.split(".")[0].replace("_", " ").replace(".", " ") if xmltv_id else "")
    probes = []
    for raw in (display_name or "", probe_b, xmltv_id or ""):
        n = normalize_channel_name(raw)
        if n and n not in probes:
            probes.append(n)
    if not probes:
        return []

    seen_srefs = set()
    matches = []

    # 1. Fast O(1) exact normalized lookup
    for np in probes:
        for sref in exact_map.get(np, ()):
            if sref not in seen_srefs:
                seen_srefs.add(sref)
                matches.append((sref, 100))

    # 2. Bounded token-overlap candidate filtering (max 10 Levenshtein checks instead of 5000+)
    cand_hits = {}
    for np in probes:
        for tok in np.split():
            if len(tok) >= 2 or tok.isdigit():
                for eidx in token_map.get(tok, ()):
                    cand_hits[eidx] = cand_hits.get(eidx, 0) + 1

    if cand_hits:
        top_cands = sorted(cand_hits.items(), key=lambda kv: kv[1], reverse=True)[:10]
        for eidx, _hits in top_cands:
            enorm, _etoks, sref = entries[eidx]
            if sref in seen_srefs:
                continue
            best = 0
            for np in probes:
                if enorm == np:
                    best = 100
                    break
                if abs(len(np) - len(enorm)) > max(6, int(max(len(np), len(enorm)) * 0.45)):
                    continue
                dist = levenshtein_distance(np, enorm)
                max_len = max(len(np), len(enorm))
                sc = int(max(0.0, 1.0 - (dist / float(max_len))) * 100)
                if np in enorm or enorm in np:
                    sc = max(sc, 84)
                if sc > best:
                    best = min(100, sc)
            if best >= min_score:
                seen_srefs.add(sref)
                matches.append((sref, best))

    matches.sort(key=lambda item: item[1], reverse=True)
    return matches


def fuzzy_resolve_service_ref(xmltv_id, display_name, receiver_channels, min_score=74, receiver_index=None):
    """Find best matching receiver service_ref via O(1) + indexed fuzzy similarity."""
    all_matches = fuzzy_resolve_all_service_refs(
        xmltv_id, display_name, receiver_channels, min_score=min_score, receiver_index=receiver_index
    )
    if all_matches:
        return all_matches[0][0], all_matches[0][1]
    return None, 0
