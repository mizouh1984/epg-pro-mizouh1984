# -*- coding: utf-8 -*-
from __future__ import absolute_import, print_function
import glob
import os
import re

LAMEDB_PATH = "/etc/enigma2/lamedb"
LAMEDB5_PATH = "/etc/enigma2/lamedb5"
SETTINGS_PATH = "/etc/enigma2/settings"
BOUQUETS_DIR = "/etc/enigma2"
SATELLITES_XML = "/etc/tuxbox/satellites.xml"

# Mapping of Enigma2 DVB orbital degrees (tenths of degree) & namespace prefixes
ORBITAL_MAP = {
    -8: "0.8W",
    -9: "0.8W",
    -10: "0.8W",
    3592: "0.8W",
    3591: "0.8W",
    3590: "0.8W",
    -69: "7.0W",
    -70: "7.0W",
    -71: "7.0W",
    -72: "7.0W",
    -73: "7.0W",
    3531: "7.0W",
    3530: "7.0W",
    3529: "7.0W",
    3528: "7.0W",
    3527: "7.0W",
    -80: "8.0W",
    3520: "8.0W",
    -300: "30.0W",
    3300: "30.0W",
    130: "13.0E",
    131: "13.0E",
    132: "13.0E",
    190: "19.2E",
    192: "19.2E",
    194: "19.2E",
    255: "25.5E",
    256: "25.5E",
    258: "26.0E",
    260: "26.0E",
    262: "26.0E",
    282: "28.2E",
    283: "28.2E",
    420: "42.0E",
    70: "7.0E",
    90: "9.0E",
    158: "16.0E",
    160: "16.0E",
    162: "16.0E",
    235: "23.5E",
    390: "39.0E",
}

NAMESPACE_SAT_MAP = {
    "E080000": "0.8W",
    "0E080000": "0.8W",
    "E070000": "0.8W",
    "0E070000": "0.8W",
    "E060000": "0.8W",
    "0E060000": "0.8W",
    "FFF80000": "0.8W",
    # Nilesat 201/301 (7.0W) & Eutelsat 7WA (7.3W) & Eutelsat 8WB (8.0W)
    "DCB0000": "7.0W",
    "0DCB0000": "7.0W",
    "DCA0000": "7.0W",
    "0DCA0000": "7.0W",
    "DC90000": "7.0W",
    "0DC90000": "7.0W",
    "DC80000": "7.0W",
    "0DC80000": "7.0W",
    "DC70000": "7.0W",
    "0DC70000": "7.0W",
    "DC00000": "8.0W",
    "0DC00000": "8.0W",
    # Eutelsat 7E / 9E / Hotbird 13E
    "460000": "7.0E",
    "00460000": "7.0E",
    "5A0000": "9.0E",
    "005A0000": "9.0E",
    "820000": "13.0E",
    "00820000": "13.0E",
    "830000": "13.0E",
    "00830000": "13.0E",
    "840000": "13.0E",
    "00840000": "13.0E",
    # Eutelsat 16A/16D
    "9E0000": "16.0E",
    "009E0000": "16.0E",
    "A00000": "16.0E",
    "00A00000": "16.0E",
    "A20000": "16.0E",
    "00A20000": "16.0E",
    # Astra 19.2E / 23.5E
    "C00000": "19.2E",
    "00C00000": "19.2E",
    "BE0000": "19.2E",
    "00BE0000": "19.2E",
    "EB0000": "23.5E",
    "00EB0000": "23.5E",
    # Es'hailSat 25.5E / Badr 26.0E
    "FF0000": "25.5E",
    "00FF0000": "25.5E",
    "1000000": "25.5E",
    "01000000": "25.5E",
    "1020000": "26.0E",
    "01020000": "26.0E",
    "1040000": "26.0E",
    "01040000": "26.0E",
    "1060000": "26.0E",
    "01060000": "26.0E",
    # Astra 28.2E / Hispasat 30.0W / Hellas Sat 39.0E / Turksat 42.0E
    "11A0000": "28.2E",
    "011A0000": "28.2E",
    "11B0000": "28.2E",
    "011B0000": "28.2E",
    "CE40000": "30.0W",
    "0CE40000": "30.0W",
    "1860000": "39.0E",
    "01860000": "39.0E",
    "1A40000": "42.0E",
    "01A40000": "42.0E",
}

# Co-located / BlindScan orbital clusters so Nilesat 7.0W/7.3W/8.0W and Badr 25.5E/26.0E never drop Arabic EPG
SAT_ALIAS_CLUSTERS = [
    set(["7.0W", "6.9W", "7.1W", "7.2W", "7.3W", "8.0W"]),
    set(["25.5E", "25.6E", "25.8E", "26.0E", "26.2E"]),
    set(["13.0E", "13.1E", "13.2E"]),
    set(["15.8E", "16.0E", "16.2E"]),
    set(["19.0E", "19.2E", "19.4E"]),
    set(["0.8W", "0.9W", "1.0W"]),
    set(["28.2E", "28.3E", "28.5E"]),
]


def expand_satellite_aliases(sat_set):
    """Expand orbital positions with co-located BlindScan aliases (e.g. 7.3W/8.0W <-> 7.0W, 25.5E <-> 26.0E)."""
    if sat_set is None:
        return None
    expanded = set(s.strip() for s in sat_set if s and s.strip())
    for cluster in SAT_ALIAS_CLUSTERS:
        if expanded.intersection(cluster):
            expanded.update(cluster)
    return expanded


def is_iptv_service_ref(sref):
    """Return True if an Enigma2 service reference points to an IPTV/streaming service (4097/5001/5002/URL)."""
    if not sref:
        return False
    s = str(sref).strip()
    low = s.lower()
    if s.startswith(("4097:", "5001:", "5002:", "8193:", "8739:")):
        return True
    if any(proto in low for proto in ("http%3a//", "https%3a//", "http://", "https://", "rtmp", "rtsp", "mms://", "udp://", "rtp://")):
        return True
    parts = s.split(":")
    if len(parts) >= 11 and parts[10].strip():
        return True
    return False


def orbital_int_to_label(val):
    if val in ORBITAL_MAP:
        return ORBITAL_MAP[val]
    if val > 1800:
        deg = (3600 - val) / 10.0
        return "%.1fW" % deg
    if val < 0:
        return "%.1fW" % (abs(val) / 10.0)
    return "%.1fE" % (val / 10.0)


def detect_sat_from_service_ref(sref):
    """Extract satellite position label (or 'IPTV') from an Enigma2 service_ref string."""
    if not sref:
        return None
    if is_iptv_service_ref(sref):
        return "IPTV"
    parts = sref.strip().split(":")
    if len(parts) >= 7:
        ns_raw = parts[6].upper().strip()
        ns = ns_raw.lstrip("0") or "0"
        if ns == "0":
            return None
        if ns in NAMESPACE_SAT_MAP:
            return NAMESPACE_SAT_MAP[ns]
        if ns_raw in NAMESPACE_SAT_MAP:
            return NAMESPACE_SAT_MAP[ns_raw]
        # Enigma2 DVB-S namespace encodes orbital position in upper 16 bits
        try:
            ns_int = int(ns_raw, 16)
            orb = (ns_int >> 16) & 0xFFFF
            if orb > 0 and orb != 0xFFFF:
                return orbital_int_to_label(orb)
        except Exception:
            pass
    return None


def _has_iptv_bouquets():
    try:
        for bpath in glob.glob(os.path.join(BOUQUETS_DIR, "userbouquet.*.tv")):
            with open(bpath, "rb") as fp:
                for raw in fp:
                    if raw.startswith(b"#SERVICE "):
                        sref = raw[9:].decode("utf-8", "ignore").strip()
                        if is_iptv_service_ref(sref):
                            return True
    except Exception:
        pass
    return False


def detect_installed_satellites():
    """Scan lamedb/lamedb5, Enigma2 settings, and IPTV bouquets to return installed positions."""
    detected = set()

    # 1. Read configured tuner satellites from /etc/enigma2/settings
    if os.path.exists(SETTINGS_PATH):
        try:
            with open(SETTINGS_PATH, "rb") as fp:
                for raw in fp:
                    line = raw.decode("utf-8", "ignore").strip()
                    if "config.Nims." in line and ("sat=" in line or "advanced.sats=" in line):
                        nums = re.findall(r"-?\d+", line.split("=", 1)[-1])
                        for n in nums:
                            try:
                                val = int(n)
                                if abs(val) >= 1:
                                    detected.add(orbital_int_to_label(val))
                            except Exception:
                                pass
        except Exception:
            pass

    # 2. Scan /etc/enigma2/lamedb transponders section for active orbital positions
    if os.path.exists(LAMEDB_PATH):
        try:
            in_transponders = False
            with open(LAMEDB_PATH, "rb") as fp:
                for raw in fp:
                    line = raw.decode("utf-8", "ignore").strip()
                    if line == "transponders":
                        in_transponders = True
                        continue
                    if line == "end" and in_transponders:
                        break
                    if in_transponders and line.startswith("s "):
                        fields = line[2:].split(":")
                        if len(fields) >= 5:
                            try:
                                orb_pos = int(fields[4])
                                detected.add(orbital_int_to_label(orb_pos))
                            except Exception:
                                pass
        except Exception:
            pass

    # 3. Fallback scan /etc/enigma2/lamedb5 (t:NS:TSID:ONID,s:FREQ:SR:POL:FEC:ORB,...)
    if os.path.exists(LAMEDB5_PATH):
        try:
            with open(LAMEDB5_PATH, "rb") as fp:
                for raw in fp:
                    line = raw.decode("utf-8", "ignore").strip()
                    if line.startswith("t:") and ",s:" in line:
                        s_part = line.split(",s:", 1)[1]
                        fields = s_part.split(":")
                        if len(fields) >= 5:
                            try:
                                orb_pos = int(fields[4])
                                detected.add(orbital_int_to_label(orb_pos))
                            except Exception:
                                pass
        except Exception:
            pass

    # 4. Always include IPTV when streaming channels are present in user bouquets
    if _has_iptv_bouquets():
        detected.add("IPTV")

    if not detected:
        return expand_satellite_aliases(set(["0.8W", "7.0W", "25.5E", "26.0E", "13.0E", "16.0E", "19.2E", "23.5E", "28.2E", "30.0W", "39.0E", "42.0E", "IPTV"]))
    return expand_satellite_aliases(detected)
