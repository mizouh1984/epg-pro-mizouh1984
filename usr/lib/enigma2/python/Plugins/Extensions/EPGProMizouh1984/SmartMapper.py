# -*- coding: utf-8 -*-
from __future__ import absolute_import, print_function
import glob
import json
import os
import re
import sys

try:
    from urllib.parse import unquote
except ImportError:
    from urllib import unquote

from .SatelliteScanner import is_iptv_service_ref

MANUAL_MAPPINGS_PATH = "/etc/epg-pro-mizouh1984/manual_mappings.json"
BOUQUETS_DIR = "/etc/enigma2"

NOISE_TOKENS = set([
    "hd", "fhd", "uhd", "4k", "8k", "sd", "hevc", "h265", "vip", "raw",
    "tv", "channel", "ch", "backup", "bak", "hq", "lq", "feed", "sat",
    "mono", "digital", "stacked", "update", "logos", "web", "iptv",
    "stream", "1080p", "720p", "50fps", "25fps", "h264", "multi",
])

# Variant/genre/regional qualifiers: if one side has any of these and the other does not
# (or has a conflicting one), fuzzy substring matching MUST NOT merge them together.
STRICT_VARIANT_TOKENS = set([
    "drama", "cinema", "cin", "film", "movie", "movies", "comedy", "action",
    "classic", "classics", "music", "clip", "family", "kids", "junior",
    "news", "doc", "documentary", "discovery", "sport", "sports", "max",
    "xtra", "extra", "box", "office", "premiere", "showcase", "variety",
    "bollywood", "masr", "egypt", "iraq", "ksa", "gulf", "khalijia", "khaliji",
    "arabia", "arabic", "english", "french", "france", "turk", "turkey", "tr",
    "fr", "uk", "de", "es", "it", "pl", "nl", "pt", "gr", "ro", "hu", "cz",
    "sk", "hr", "rs", "al", "ba", "bg", "no", "se", "dk", "fi", "at", "ch",
    "sofra", "life", "culture", "crime", "series", "gourmet", "plus", "world",
    "hollywood", "thriller", "suspense", "collection", "hits", "select",
    "highlights", "racing", "haber", "belgesel", "foot", "calcio", "arena",
    "tennis", "motogp", "f1", "cricket", "golf", "prime", "premium", "alwan",
    "maghribia", "morocco", "algerie", "tunisia", "jordan", "kuwait", "qatar",
    "dubai", "dhabi", "sharjah", "syria", "lebanon", "bahrain", "oman", "yemen",
    "sudan", "libya", "palestine", "persia", "urdu", "intl", "international",
    "one", "two", "three", "four", "five", "due", "tre", "quattro", "uno",
    "deux", "zwei", "drei", "main", "event", "top", "bar", "laliga", "champions",
])

PREFIX_RE = re.compile(
    r"^(?:ar|en|fr|de|es|tr|us|uk|it|pl|nl|pt|vip|uhd|fhd|hd|sd|4k|8k|hevc|ara|eng|mena|iptv)\s*[:.|\-]+\s*",
    re.IGNORECASE,
)

# XMLTV country/source suffixes like ".ae", ".eg", ".sa", ".bein", ".qa", ".fr"
XMLTV_SUFFIX_RE = re.compile(
    r"\.(?:ae|eg|sa|qa|kw|bh|om|jo|lb|iq|ma|dz|tn|ly|sy|sd|ye|ps|bein|fr|de|es|it|uk|us|ca|tr|pl|nl|pt|gr|ch|at|hr|rs|al|ba|ro|sk|cz|hu|no|se|dk|fi|bg|za|au|nz|tv|com|net|org)$",
    re.IGNORECASE,
)

_AR_DIACRITICS_RE = re.compile(u"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
_AR_DIGITS_MAP = dict(zip(u"٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", u"01234567890123456789"))
_AR_CHARS_MAP = {
    u"أ": u"ا",
    u"إ": u"ا",
    u"آ": u"ا",
    u"ٱ": u"ا",
    u"ة": u"ه",
    u"ى": u"ي",
    u"ؤ": u"و",
    u"ئ": u"ي",
    u"گ": u"ك",
    u"ڤ": u"ف",
    u"پ": u"ب",
    u"چ": u"ج",
}

# Ordered longest-phrase-first Arabic -> English transliteration map for Nilesat & MENA channels
ARABIC_ALIAS_MAP = [
    (u"ام بي سي بلس دراما", u"mbc plus drama"),
    (u"ام بي سي بوليوود", u"mbc bollywood"),
    (u"ام بي سي مصر دراما", u"mbc masr drama"),
    (u"ام بي سي مصر", u"mbc masr"),
    (u"ام بي سي العراق", u"mbc iraq"),
    (u"ام بي سي اكشن", u"mbc action"),
    (u"ام بي سي دراما", u"mbc drama"),
    (u"ام بي سي ماكس", u"mbc max"),
    (u"ام بي سي فاريتي", u"mbc variety"),
    (u"ام بي سي", u"mbc"),
    (u"ناشيونال جيوغرافيك ابو ظبي", u"nat geo abu dhabi"),
    (u"ناشيونال جيوغرافيك ابوظبي", u"nat geo abu dhabi"),
    (u"ناشيونال جيوغرافيك وايلد", u"nat geo wild"),
    (u"ناشيونال جيوغرافيك", u"nat geo"),
    (u"كرتون نتورك بالعربيه", u"cartoon network arabic"),
    (u"كرتون نتورك", u"cartoon network"),
    (u"سكاي نيوز عربيه", u"sky news arabia"),
    (u"او اس ان يا هلا بالعربي", u"osntv yahala bil arabi"),
    (u"او اس ان يا هلا", u"osntv ya hala"),
    (u"او اس ان موفيز", u"osntv movies"),
    (u"او اس ان", u"osntv"),
    (u"بي ان سبورتس ماكس", u"bein sport max"),
    (u"بي ان سبورت ماكس", u"bein sport max"),
    (u"بي ان سبورت اكسترا", u"bein sport xtra"),
    (u"بي ان سبورت الاخباريه", u"bein sport news"),
    (u"بي ان سبورتس", u"bein sport"),
    (u"بي ان سبورت", u"bein sport"),
    (u"بي ان موفيز بريمير", u"bein movies premiere"),
    (u"بي ان موفيز اكشن", u"bein movies action"),
    (u"بي ان موفيز دراما", u"bein movies drama"),
    (u"بي ان موفيز فاميلي", u"bein movies family"),
    (u"بي ان سيريز", u"bein series"),
    (u"بي ان دراما", u"bein drama"),
    (u"بي ان غورميه", u"bein gourmet"),
    (u"بي ان", u"bein"),
    (u"الجزيره الوثايقيه", u"al jazeera documentary"),
    (u"الجزيره الانجليزيه", u"al jazeera english"),
    (u"الجزيره مباشر", u"al jazeera mubasher"),
    (u"الجزيره", u"al jazeera"),
    (u"العربيه الحدث", u"al hadath"),
    (u"العربيه", u"al arabiya"),
    (u"الحدث", u"al hadath"),
    (u"روتانا سينما مصر", u"rotana cinema egypt"),
    (u"روتانا سينما السعوديه", u"rotana cinema ksa"),
    (u"روتانا سينما", u"rotana cinema"),
    (u"روتانا دراما", u"rotana drama"),
    (u"روتانا كلاسيك", u"rotana classic"),
    (u"روتانا كوميدي", u"rotana comedy"),
    (u"روتانا خليجيه", u"rotana khalijia"),
    (u"روتانا موسيقي", u"rotana music"),
    (u"روتانا كليب", u"rotana clip"),
    (u"روتانا", u"rotana"),
    (u"اون تايم سبورت", u"on time sport"),
    (u"اون تايم", u"on time"),
    (u"اون دراما", u"on drama"),
    (u"اون اي", u"on e"),
    (u"دي ام سي دراما", u"dmc drama"),
    (u"دي ام سي", u"dmc"),
    (u"سي بي سي دراما", u"cbc drama"),
    (u"سي بي سي سفره", u"cbc sofra"),
    (u"سي بي سي", u"cbc"),
    (u"القاهره والناس", u"alqahera walnas"),
    (u"صدي البلد دراما", u"sada el balad drama"),
    (u"صدي البلد", u"sada el balad"),
    (u"النهار دراما", u"al nahar drama"),
    (u"النهار", u"al nahar"),
    (u"الحياه دراما", u"al hayah drama"),
    (u"الحياه", u"al hayah"),
    (u"المحور", u"al mehwar"),
    (u"المصريه", u"al masriya"),
    (u"الاولي المصريه", u"al oula egypt"),
    (u"الاولي المغربيه", u"al aoula"),
    (u"الاولي", u"al oula"),
    (u"النيل سينما", u"nile cinema"),
    (u"النيل دراما", u"nile drama"),
    (u"النيل كوميدي", u"nile comedy"),
    (u"النيل سبورت", u"nile sport"),
    (u"النيل للاخبار", u"nile news"),
    (u"النيل لايف", u"nile life"),
    (u"النيل الثقافيه", u"nile culture"),
    (u"النيل", u"nile"),
    (u"ابو ظبي الرياضيه", u"ad sport"),
    (u"ابوظبي الرياضيه", u"ad sport"),
    (u"ابو ظبي", u"abu dhabi"),
    (u"ابوظبي", u"abu dhabi"),
    (u"دبي الرياضيه", u"dubai sport"),
    (u"دبي ريسينغ", u"dubai racing"),
    (u"دبي ون", u"dubai one"),
    (u"سما دبي", u"sama dubai"),
    (u"دبي", u"dubai"),
    (u"الشارقه", u"sharjah"),
    (u"الكاس", u"alkass"),
    (u"الرياضيه السعوديه", u"ssc"),
    (u"الاخباريه", u"al ekhbariya"),
    (u"السعوديه", u"saudi"),
    (u"الشرق الوثايقيه", u"asharq documentary"),
    (u"الشرق ديسكفري", u"asharq discovery"),
    (u"الشرق للاخبار", u"asharq news"),
    (u"الشرق", u"asharq"),
    (u"زي الوان", u"zee alwan"),
    (u"مكس وان", u"mix one"),
    (u"مكس", u"mix"),
    (u"سبيستون", u"spacetoon"),
    (u"ماجد", u"majid"),
    (u"فتافيت", u"fatafeat"),
    (u"جيم", u"jeem"),
    (u"براعم", u"baraem"),
    (u"طيور الجنه", u"toyor al jannah"),
    (u"كراميش", u"karameesh"),
    (u"الوطنيه", u"watania"),
    (u"الحوار التونسي", u"el hiwar ettounsi"),
    (u"حنبعل", u"hannibal"),
    (u"نسمه", u"nessma"),
    (u"الشروق", u"echorouk"),
    (u"البلاد", u"el bilad"),
    (u"سميره", u"samira"),
    (u"الرياضيه المغربيه", u"arryadia"),
    (u"المغربيه", u"al maghribia"),
    (u"تمازيغت", u"tamazight"),
    (u"ميدي 1", u"medi 1"),
    (u"رؤيا", u"roya"),
    (u"الجديد", u"al jadeed"),
    (u"ام تي في", u"mtv"),
    (u"ال بي سي", u"lbc"),
    (u"العراقيه", u"al iraqiya"),
    (u"الشرقيه", u"al sharqiya"),
    (u"دجله", u"dijlah"),
    (u"سوريه دراما", u"syria drama"),
    (u"سوريا دراما", u"syria drama"),
    (u"الكويت سبورت", u"kuwait sport"),
    (u"الكويت", u"kuwait"),
    (u"الاردن", u"jordan"),
    (u"قطر", u"qatar"),
    (u"الريان", u"al rayyan"),
    (u"اقرا", u"iqraa"),
    (u"الرساله", u"al resalah"),
    (u"سينما", u"cinema"),
    (u"دراما", u"drama"),
    (u"كوميدي", u"comedy"),
    (u"اكشن", u"action"),
    (u"افلام", u"movies"),
    (u"مسلسلات", u"series"),
    (u"وثايقيه", u"documentary"),
    (u"الرياضيه", u"sport"),
    (u"رياضيه", u"sport"),
    (u"رياضه", u"sport"),
    (u"اخبار", u"news"),
    (u"سبورتس", u"sport"),
    (u"سبورت", u"sport"),
    (u"مصر", u"masr"),
    (u"العراق", u"iraq"),
    (u"بلس", u"plus"),
    (u"لايف", u"live"),
    (u"ماكس", u"max"),
    (u"اكسترا", u"extra"),
    (u"بريمير", u"premiere"),
    (u"كلاسيك", u"classic"),
    (u"موسيقي", u"music"),
    (u"اطفال", u"kids"),
    (u"ون", u"1"),
    (u"تو", u"2"),
]

# Synonym canonicalization so "abudhabi sports" == "ad sport", "al kass" == "alkass", etc.
TOKEN_SYNONYMS = {
    "sports": "sport",
    "sp": "sport",
    "abudhabi": "ad",
    "egy": "egypt",
    "egyptian": "egypt",
    "al": "",
    "el": "",
    "beinsports": "bein sport",
    "beinsport": "bein sport",
    "alkass": "kass",
    "osn": "osntv",
    "natgeo": "nat geo",
    "nationalgeographic": "nat geo",
    "national": "nat",
    "geographic": "geo",
    "cartoonnetwork": "cartoon network",
    "mbcmasr": "mbc masr",
    "mbcdrama": "mbc drama",
    "mbcaction": "mbc action",
    "mbcbollywood": "mbc bollywood",
    "mbciraq": "mbc iraq",
    "mbcmax": "mbc max",
    "mbcvariety": "mbc variety",
    "mbcplusdrama": "mbc plus drama",
    "rotanacinema": "rotana cinema",
    "rotanadrama": "rotana drama",
    "rotanaclassic": "rotana classic",
    "rotanacomedy": "rotana comedy",
    "rotanakhalejia": "rotana khalijia",
    "rotanakhalijia": "rotana khalijia",
    "rotanamusic": "rotana music",
    "khalejia": "khalijia",
    "cbcdrama": "cbc drama",
    "dmcdrama": "dmc drama",
    "ondrama": "on drama",
    "ontime": "on time",
    "ontimesports": "on time sport",
    "ontimesport": "on time sport",
    "niledrama": "nile drama",
    "nilecinema": "nile cinema",
    "nilecomedy": "nile comedy",
    "alhayah": "hayah",
    "alnahar": "nahar",
    "nahardrama": "nahar drama",
    "alnahardrama": "nahar drama",
    "sadaelbaladdrama": "sada balad drama",
    "sadaelbalad": "sada balad",
    "mixone": "mix 1",
    "zeealwan": "zee alwan",
    "mehwar": "mehwar",
    "almehwar": "mehwar",
    "beinmoviespremiere": "bein movies premiere",
    "beinmoviesaction": "bein movies action",
    "beinmoviesdrama": "bein movies drama",
    "beinmoviesfamily": "bein movies family",
    "beinseries": "bein series",
    "beindrama": "bein drama",
    "beinjunior": "bein junior",
    "osntvmoviespremiere": "osntv movies premiere",
    "osntvmovieshollywood": "osntv movies hollywood",
    "osntvmoviesaction": "osntv movies action",
    "osntvmoviesfamily": "osntv movies family",
    "osntvshowcase": "osntv showcase",
    "osntvone": "osntv 1",
    "osntvcomedy": "osntv comedy",
    "osntvcrime": "osntv crime",
    "osnyahala": "osntv ya hala",
    "osntvyahalabilarabi": "osntv ya hala bil arabi",
    "skynewsarabia": "sky news arabia",
    "aljazeera": "jazeera",
    "alarabiya": "arabiya",
    "alhadath": "hadath",
    "ad1": "ad sport 1",
    "ad2": "ad sport 2",
    "adsportspremium": "ad sport premium",
    "adsportspremium1": "ad sport premium 1",
    "adsportspremium2": "ad sport premium 2",
    "dubaione": "dubai 1",
    "dubaisports": "dubai sport",
    "fatafeatar": "fatafeat",
    "mbc1ar": "mbc 1",
    "mbc2ar": "mbc 2",
    "mbc3ar": "mbc 3",
    "mbc4ar": "mbc 4",
    "mbcactionar": "mbc action",
    "mbcdramaar": "mbc drama",
    "bara3em1ar": "baraem",
    "jeemhd101ar": "jeem",
    "cnarabic": "cartoon network arabic",
    "cnar": "cartoon network arabic",
    "cartoonnetworkarabic1ar": "cartoon network arabic",
    "movies1premieredigitalar": "bein movies 1 premiere",
    "movies2actiondigitalar": "bein movies 2 action",
    "movies3dramadigitalar": "bein movies 3 drama",
    "movies4familydigitalar": "bein movies 4 family",
    "series1digitalar": "bein series 1",
    "series2digitalar": "bein series 2",
    "gourmetdigitalar": "bein gourmet",
    "boxoffice1digitalar": "bein box office 1",
    "boxoffice2digitalar": "bein box office 2",
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
}


def _to_unicode(val):
    if val is None:
        return u""
    if sys.version_info[0] < 3:
        if isinstance(val, unicode):
            return val
        try:
            return val.decode("utf-8", "ignore")
        except Exception:
            return unicode(val)
    return str(val)


def normalize_arabic_text(text):
    """Strip Arabic diacritics/tatweel, unify letter forms/digits, and transliterate known channel names."""
    u = _to_unicode(text)
    if not u:
        return u""
    u = _AR_DIACRITICS_RE.sub(u"", u)
    out = []
    for ch in u:
        if ch in _AR_DIGITS_MAP:
            out.append(_AR_DIGITS_MAP[ch])
        elif ch in _AR_CHARS_MAP:
            out.append(_AR_CHARS_MAP[ch])
        else:
            out.append(ch)
    u = u"".join(out).lower()
    if re.search(u"[\u0600-\u06FF]", u):
        for ar_phrase, en_repl in ARABIC_ALIAS_MAP:
            if ar_phrase in u:
                u = u.replace(ar_phrase, u" " + en_repl + u" ")
    return u


def _extract_digits(norm_str):
    return [t for t in norm_str.split() if t.isdigit()]


def _extract_variants(norm_str):
    return set(t for t in norm_str.split() if t in STRICT_VARIANT_TOKENS)


def normalize_channel_name(raw):
    if not raw:
        return ""
    s = _to_unicode(raw).strip()
    if not s:
        return ""
    s = re.sub(r"\[[^\]]*\]", " ", s)
    s = re.sub(r"\([^)]*\)", " ", s)
    prev = None
    while prev != s:
        prev = s
        s = PREFIX_RE.sub("", s).strip()
    # Strip trailing XMLTV country/network suffixes (e.g. .ae, .eg, .bein, .sa)
    s = XMLTV_SUFFIX_RE.sub("", s).strip()
    # Handle glued camelCase/digit boundaries like "MBC1" -> "MBC 1", "RotanaCinema" -> "Rotana Cinema"
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", s)
    s = re.sub(r"([A-Za-z])(\d)", r"\1 \2", s)
    s = re.sub(r"(\d)([A-Za-z])", r"\1 \2", s)
    s = normalize_arabic_text(s)
    # Remove punctuation while keeping Latin, digits, and remaining Arabic characters
    s = re.sub(u"[^a-z0-9\u0600-\u06FF]+", u" ", s).strip()
    tokens = []
    for tok in s.split():
        if not tok:
            continue
        if tok in NOISE_TOKENS:
            continue
        mapped = TOKEN_SYNONYMS.get(tok, tok)
        if not mapped:
            continue
        for sub in mapped.split():
            if sub and sub not in NOISE_TOKENS:
                tokens.append(sub)
    # De-duplicate consecutive identical tokens (e.g. "sport sport" -> "sport")
    deduped = []
    for tok in tokens:
        if not deduped or deduped[-1] != tok:
            deduped.append(tok)
    return " ".join(deduped)


def is_safe_channel_match(norm_a, norm_b):
    """Prevent wrong Nilesat/Arabic EPG cross-assignment (MBC 1 != MBC 2, Rotana Cinema != Rotana Drama, beIN 1 != beIN 10)."""
    if not norm_a or not norm_b:
        return False
    if norm_a == norm_b:
        return True
    # Strict number mismatch check (e.g. "mbc 1" vs "mbc 2" or "bein 1" vs "bein 10" or "cbc" vs "cbc 2")
    nums_a = _extract_digits(norm_a)
    nums_b = _extract_digits(norm_b)
    if nums_a != nums_b:
        return False
    # Strict variant/genre/country mismatch check (e.g. "rotana cinema" vs "rotana drama", "sky news" vs "sky news arabia")
    vars_a = _extract_variants(norm_a)
    vars_b = _extract_variants(norm_b)
    if vars_a != vars_b:
        return False
    return True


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
    if not is_safe_channel_match(na, nb):
        return 0
    dist = levenshtein_distance(na, nb)
    max_len = max(len(na), len(nb))
    score = int(max(0.0, 1.0 - (dist / float(max_len))) * 100)
    # Only allow token-bounded containment (never raw substring like "1" in "10")
    ta = set(na.split())
    tb = set(nb.split())
    if ta and tb and (ta.issubset(tb) or tb.issubset(ta)):
        overlap = len(ta.intersection(tb)) / float(max(len(ta), len(tb)))
        if overlap >= 0.75:
            score = max(score, 88)
    return min(100, score)


def clean_iptv_service_ref(raw_sref):
    """Parse an Enigma2 IPTV #SERVICE line into (clean_sref, inline_name)."""
    s = (raw_sref or "").strip()
    if not s:
        return "", ""
    if not is_iptv_service_ref(s):
        return s, ""
    parts = s.split(":", 11)
    if len(parts) >= 12:
        clean_ref = ":".join(parts[:11])
        inline_name = unquote(parts[11].strip())
        return clean_ref, inline_name
    return s, ""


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
    """Parse /etc/enigma2/lamedb and lamedb5 services sections to resolve DVB-S/S2 channel names & refs."""
    lamedb_map = {}
    records = []
    lamedb_path = os.path.join(BOUQUETS_DIR, "lamedb")
    if os.path.exists(lamedb_path):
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

    # Fallback: parse modern lamedb5 format (s:SID:NS:TSID:ONID:STYPE:..., "Channel Name")
    lamedb5_path = os.path.join(BOUQUETS_DIR, "lamedb5")
    if os.path.exists(lamedb5_path):
        try:
            with open(lamedb5_path, "rb") as fp:
                for raw in fp:
                    line = raw.decode("utf-8", "ignore").strip()
                    if not line.startswith("s:") or "," not in line:
                        continue
                    head, tail = line[2:].split(",", 1)
                    parts = head.split(":")
                    if len(parts) >= 5:
                        sid, ns, tsid, onid, stype = parts[0], parts[1], parts[2], parts[3], parts[4]
                        cname = tail.strip().strip('"')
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
                        if cname and key not in lamedb_map:
                            lamedb_map[key] = cname
                            lamedb_map[sref] = cname
                            records.append((cname, sref))
        except Exception:
            pass
    return lamedb_map, records


def _extract_sref_lookup_key(sref):
    if not sref:
        return ""
    s = str(sref).strip()
    if is_iptv_service_ref(s):
        # Never collapse distinct IPTV streams (4097:0:1:0:0:0:0:0:0:0:http...) into "0:0:0:0"!
        clean_ref, _iname = clean_iptv_service_ref(s)
        parts = clean_ref.split(":", 10)
        if len(parts) >= 11 and parts[10].strip():
            return "IPTV:" + parts[10].strip()
        return "IPTV:" + clean_ref.upper()
    parts = s.split(":")
    if len(parts) >= 7:
        sid = (parts[3].lstrip("0") or "0").upper()
        tsid = (parts[4].lstrip("0") or "0").upper()
        onid = (parts[5].lstrip("0") or "0").upper()
        ns = (parts[6].lstrip("0") or "0").upper()
        return "%s:%s:%s:%s" % (sid, tsid, onid, ns)
    return ""


def load_receiver_bouquet_channels():
    """Read receiver DVB & IPTV service_refs + names from Enigma2 userbouquets and lamedb/lamedb5."""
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
                    raw_sref = line[9:].strip()
                    if not raw_sref or raw_sref.startswith("1:64:"):
                        idx += 1
                        continue
                    sref, inline_name = clean_iptv_service_ref(raw_sref)
                    cname = ""
                    if idx + 1 < len(raw_lines) and raw_lines[idx + 1].startswith("#DESCRIPTION "):
                        cname = raw_lines[idx + 1][13:].strip()
                        idx += 1
                    if not cname and inline_name:
                        cname = inline_name
                    dedupe_key = _extract_sref_lookup_key(sref) or sref.upper()
                    if not cname and not is_iptv_service_ref(sref):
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


def fuzzy_resolve_all_service_refs(xmltv_id, display_name, receiver_channels, min_score=84, receiver_index=None, extra_names=None):
    """Find matching receiver service_refs via O(1) exact index + strict number/variant-safe fuzzy matching."""
    if not receiver_channels and not receiver_index:
        return []
    idx_data = receiver_index if receiver_index is not None else build_receiver_index(receiver_channels)
    exact_map = idx_data["exact"]
    token_map = idx_data["tokens"]
    entries = idx_data["entries"]

    raw_probes = []
    if display_name:
        raw_probes.append(display_name)
    if extra_names:
        for en in extra_names:
            if en:
                raw_probes.append(en)
    if xmltv_id:
        clean_id = PREFIX_RE.sub("", _to_unicode(xmltv_id).strip())
        clean_id = XMLTV_SUFFIX_RE.sub("", clean_id)
        raw_probes.append(clean_id.replace("_", " ").replace(".", " "))
        raw_probes.append(xmltv_id)

    probes = []
    for raw in raw_probes:
        n = normalize_channel_name(raw)
        if n and n not in probes:
            probes.append(n)
    if not probes:
        return []

    seen_srefs = set()
    matches = []

    # 1. Fast O(1) exact normalized lookup (highest precision)
    for np in probes:
        for sref in exact_map.get(np, ()):
            if sref not in seen_srefs:
                seen_srefs.add(sref)
                matches.append((sref, 100))

    # 2. Bounded token-overlap candidate filtering with strict numeric & variant protection
    cand_hits = {}
    for np in probes:
        for tok in np.split():
            if len(tok) >= 2 or tok.isdigit():
                for eidx in token_map.get(tok, ()):
                    cand_hits[eidx] = cand_hits.get(eidx, 0) + 1

    if cand_hits:
        top_cands = sorted(cand_hits.items(), key=lambda kv: kv[1], reverse=True)[:14]
        for eidx, _hits in top_cands:
            enorm, etoks, sref = entries[eidx]
            if sref in seen_srefs:
                continue
            best = 0
            for np in probes:
                if enorm == np:
                    best = 100
                    break
                if not is_safe_channel_match(np, enorm):
                    continue
                if abs(len(np) - len(enorm)) > max(5, int(max(len(np), len(enorm)) * 0.35)):
                    continue
                dist = levenshtein_distance(np, enorm)
                max_len = max(len(np), len(enorm))
                sc = int(max(0.0, 1.0 - (dist / float(max_len))) * 100)
                ptoks = set(np.split())
                if ptoks and etoks and (ptoks.issubset(etoks) or etoks.issubset(ptoks)):
                    overlap = len(ptoks.intersection(etoks)) / float(max(len(ptoks), len(etoks)))
                    if overlap >= 0.75:
                        sc = max(sc, 88)
                if sc > best:
                    best = min(100, sc)
            if best >= min_score:
                seen_srefs.add(sref)
                matches.append((sref, best))

    matches.sort(key=lambda item: item[1], reverse=True)
    return matches


def fuzzy_resolve_service_ref(xmltv_id, display_name, receiver_channels, min_score=84, receiver_index=None, extra_names=None):
    """Find best matching receiver service_ref via O(1) + strict indexed fuzzy similarity."""
    all_matches = fuzzy_resolve_all_service_refs(
        xmltv_id, display_name, receiver_channels, min_score=min_score, receiver_index=receiver_index, extra_names=extra_names
    )
    if all_matches:
        return all_matches[0][0], all_matches[0][1]
    return None, 0
