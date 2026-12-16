# -*- coding: utf-8 -*-
from __future__ import absolute_import, print_function
import os
import re

LAMEDB_PATH = "/etc/enigma2/lamedb"
SETTINGS_PATH = "/etc/enigma2/settings"
SATELLITES_XML = "/etc/tuxbox/satellites.xml"

# Mapping of Enigma2 DVB orbital degrees (tenths of degree) & namespace prefixes
ORBITAL_MAP = {
    -8: "0.8W",
    3592: "0.8W",
    -70: "7.0W",
    3530: "7.0W",
    -80: "8.0W",
    3520: "8.0W",
    -300: "30.0W",
    3300: "30.0W",
    130: "13.0E",
    192: "19.2E",
    255: "25.5E",
    260: "26.0E",
    282: "28.2E",
    420: "42.0E",
    70: "7.0E",
    90: "9.0E",
    160: "16.0E",
    235: "23.5E",
    390: "39.0E",
}

NAMESPACE_SAT_MAP = {
    "E080000": "0.8W",
    "0E080000": "0.8W",
    "FFF80000": "0.8W",
    "DCA0000": "7.0W",
    "0DCA0000": "7.0W",
    "D7A0000": "7.0W",
    "820000": "13.0E",
    "00820000": "13.0E",
    "A00000": "16.0E",
    "00A00000": "16.0E",
    "C00000": "19.2E",
    "00C00000": "19.2E",
    "EB0000": "23.5E",
    "00EB0000": "23.5E",
    "FF0000": "25.5E",
    "00FF0000": "25.5E",
    "1040000": "26.0E",
    "01040000": "26.0E",
    "11A0000": "28.2E",
    "011A0000": "28.2E",
    "CE40000": "30.0W",
    "0CE40000": "30.0W",
    "1860000": "39.0E",
    "01860000": "39.0E",
    "1A40000": "42.0E",
    "01A40000": "42.0E",
}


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
    """Extract satellite position label from an Enigma2 service_ref string."""
    if not sref:
        return None
    parts = sref.strip().split(":")
    if len(parts) >= 7:
        ns = parts[6].upper().lstrip("0") or "0"
        if ns in NAMESPACE_SAT_MAP:
            return NAMESPACE_SAT_MAP[ns]
        # Enigma2 DVB-S namespace encodes orbital position in upper 16 bits
        try:
            ns_int = int(parts[6], 16)
            orb = (ns_int >> 16) & 0xFFFF
            if orb > 0:
                return orbital_int_to_label(orb)
        except Exception:
            pass
    return None


def detect_installed_satellites():
    """Scan lamedb and Enigma2 settings to return set of installed satellites."""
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

    if not detected:
        return set(["0.8W", "7.0W", "25.5E", "26.0E", "13.0E", "16.0E", "19.2E", "28.2E", "42.0E", "23.5E", "30.0W", "39.0E"])
    return detected
