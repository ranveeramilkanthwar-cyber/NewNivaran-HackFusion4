"""Shared multilingual feature engineering for Fraud/Scam and Duplicate detection models."""

from __future__ import annotations

from collections import Counter
import math
import re
from typing import Iterable

import h3
import numpy as np

# Canonical civic concepts across English, Marathi (mr), Hindi (hi), Hinglish (hg), and Minglish (mg)
CIVIC_CONCEPT_LEXICON: dict[str, tuple[str, ...]] = {
    "road_pothole": (
        "pothole", "potholes", "road", "roads", "asphalt", "footpath", "sidewalk",
        "crater", "damaged road", "highway", "bridge", "manhole", "khadda", "khadde",
        "gaddha", "gaddhe", "rasta", "sadak", "खड्डा", "खड्डे", "रस्ता", "सड़क", "गड्ढा", "गड्ढे",
    ),
    "water_supply": (
        "water", "pipeline", "pipe", "tap", "contaminated", "drinking", "tanker",
        "borewell", "supply", "leak", "leakage", "dirty water", "paani", "pani", "nal",
        "पाणी", "पानी", "नल", "पाईप", "गळती", "रिसाव",
    ),
    "drainage_sewage": (
        "drain", "drainage", "sewage", "sewer", "gutter", "overflow", "clogged",
        "blocked", "flooding", "waterlogging", "gatar", "naali", "nali", "saaf",
        "गटार", "नाली", "सांडपाणी", "जलजमाव",
    ),
    "sanitation_waste": (
        "garbage", "waste", "trash", "rubbish", "dumping", "litter", "dustbin",
        "sanitation", "sweeping", "smell", "stink", "kachra", "kuda", "safai",
        "कचरा", "स्वच्छता", "सफाई", "दुर्गंधी",
    ),
    "electricity_light": (
        "streetlight", "streetlights", "light", "lights", "bulb", "pole", "electricity",
        "power", "outage", "transformer", "blackout", "bijli", "batti", "diva", "vij",
        "खांब", "वीज", "बिजली", "दिवा", "बत्ती", "लाईट",
    ),
    "health_medical": (
        "hospital", "clinic", "phc", "doctor", "medicine", "medicines", "ambulance",
        "dengue", "malaria", "vaccination", "health", "davakhana", "aspatal", "dawai",
        "रुग्णालय", "दवाखाना", "अस्पताल", "औषध", "डॉक्टर",
    ),
    "education_school": (
        "school", "classroom", "teacher", "toilet", "hostel", "anganwadi", "bench",
        "textbook", "shala", "vidyalaya", "शाळा", "स्कूल", "शिक्षक",
    ),
    "transport_bus": (
        "bus", "bustop", "depot", "auto", "rickshaw", "traffic", "signal", "stand",
        "msrtc", "st stand", "transport", "बस", "स्थानक", "वाहतूक", "ट्रॅफिक",
    ),
    "ration_food": (
        "ration", "grain", "wheat", "rice", "kerosene", "pds", "biometric", "dealer",
        "shop", "fair price", "kotedar", "रेशन", "राशन", "धान्य", "कोटेदार",
    ),
    "revenue_records": (
        "certificate", "7/12", "satbara", "caste", "income", "domicile", "land",
        "mutation", "ferfar", "talathi", "tehsil", "patwari", "dakhla",
        "सातबारा", "तलाठी", "तहसील", "दाखला", "प्रमाणपत्र",
    ),
    "public_park": (
        "park", "garden", "playground", "bench", "benches", "tree", "trees", "gate",
        "udyan", "bagicha", "उद्यान", "बगीचा", "झाड",
    ),
    "agriculture_canal": (
        "canal", "irrigation", "crop", "farmer", "farmers", "seeds", "fertilizer",
        "sheti", "shetkari", "kisan", "kalva", "nahar", "शेती", "शेतकरी", "किसान", "कालवा",
    ),
    "veterinary_animal": (
        "veterinary", "cattle", "cow", "buffalo", "stray", "dog", "animal", "janavar",
        "pashu", "पशु", "जनावर", "कुत्रा", "गाय",
    ),
    "rural_panchayat": (
        "panchayat", "gram", "village", "sarpanch", "gramsevak", "gaav", "gaon",
        "ग्रामपंचायत", "सरपंच", "गाव", "गाँव",
    ),
    "welfare_pension": (
        "pension", "widow", "disability", "scholarship", "scheme", "yojana", "subsidy",
        "installment", "vidhwa", "vriddha", "निवृत्तीवेतन", "पेंशन", "विधवा", "योजना",
    ),
    "safety_sensitive": (
        "harassment", "stalking", "molestation", "assault", "safety", "threat",
        "threatened", "bribe", "corruption", "extortion", "live wire", "exposed wire",
        "electric shock", "child", "minor", "rishwat", "laach", "dhamki", "chedchad",
        "छेडछाड", "धमकी", "लाच", "रिश्वत", "शॉक", "सुरक्षा",
    ),
}

NANDED_LOCATIONS: frozenset[str] = frozenset({
    "nanded", "ardhapur", "mudkhed", "bhokar", "biloli", "degloor", "kandhar",
    "loha", "naigaon", "hadgaon", "kinwat", "mahur", "dharmabad", "umri",
    "himayatnagar", "mukhed", "vazirabad", "cidco", "shivajinagar", "taroda",
    "itwara", "hingoli", "waghala", "chowk", "station", "naka", "colony",
    "nagar", "ward", "market", "bazar", "road", "galli", "lane", "teh",
    "नांदेड", "वजीराबाद", "अर्धापूर", "मुदखेड", "भोकर", "लोहा", "देगलूर", "किनवट",
})

_DUP_STOPWORDS: frozenset[str] = frozenset({
    "a", "an", "the", "in", "on", "at", "of", "to", "for", "is", "are", "was",
    "were", "be", "been", "and", "or", "near", "by", "with", "from", "this",
    "that", "my", "our", "very", "daily", "every", "day", "getting", "causing",
    "has", "have", "had", "not", "no", "please", "kindly", "sir", "madam",
    "mein", "par", "hai", "hain", "ko", "ki", "ka", "aur", "madhe", "var", "ahe", "aahe", "ahet",
    "आहे", "आहेत", "मध्ये", "वर", "आणि", "है", "हैं", "में", "पर", "को", "की", "और",
})

_SCAM_BAIT_RE = re.compile(
    r"(?:\b(?:lottery|winner|jackpot|prize\s*money|won\s+rs|free\s+cash|claim\s+prize|"
    r"double\s+money|bitcoin|crypto\s*giveaway|airdrop|send\s+otp|share\s+otp|verify\s+upi|"
    r"upi\s+pin|enter\s+pin|kyc\s+blocked|account\s+suspended|loan\s+approval\s+fee|"
    r"processing\s+fee\s+transfer|click\s+here\s+to\s+claim|congratulations\s+you\s+won|"
    r"lucky\s+draw|scratch\s+card|bumper\s+offer|instant\s+loan|cashback\s+offer|"
    r"gift\s+voucher|impersonat\w*|jeeto|inaam|lakh\s+jeete|muft\s+paise|"
    r"लॉटरी|इनाम|ओटीपी|यूपीआई\s*पिन|बक्षीस)\b"
    r"|bit\.ly/|tinyurl\.com/|t\.me/|wa\.me/\S*claim|goo\.gl/)",
    re.IGNORECASE | re.UNICODE,
)

_OBFUSCATED_SCAM_RE = re.compile(
    r"(?:\b[0o][\s._\-]*t[\s._\-]*p\b"
    r"|\bu[\s._\-]*p[\s._\-]*[i1l]\b"
    r"|\bk[\s._\-]*y[\s._\-]*c\b"
    r"|l[0o]tt[3e]ry|w[1i]nn[3e]r|fr[3e][3e]\s*c[@a]sh|j[@a]ckp[0o]t|cl[@a][1i]m\s*pr[1i]z[3e])",
    re.IGNORECASE,
)

_URGENCY_BAIT_RE = re.compile(
    r"\b(?:urgent(?:ly)?|within\s+\d+\s+(?:min|minutes|hrs|hours)|expires?\s+today|"
    r"last\s+chance|act\s+now|turant\s+bhejein|turant\s+click|abhi\s+claim)\b",
    re.IGNORECASE,
)

_URL_RE = re.compile(r"(?:https?://\S+|www\.\S+|\b[a-z0-9\-]{2,}\.(?:ly|me|xyz|top|tk|ml|click|club)/\S*)", re.IGNORECASE)
_TEST_SPAM_RE = re.compile(
    r"^(?:test+|testing|asdf+|qwerty+|hjkl+|zxcv+|aaa+|bbb+|xxx+|hello\s*world|12345+|spam+|fake+|none|na|ok+)[\s.!0-9]*$",
    re.IGNORECASE,
)
_REPEAT_CHARS_RE = re.compile(r"(.)\1{4,}")
_KEYBOARD_SMASH_RE = re.compile(
    r"(?:asdfg|sdfgh|dfghj|fghjk|qwert|werty|ertyu|zxcvb|xcvbn|hjkl;|123456|abcdef)",
    re.IGNORECASE,
)
_CONSONANT_SMASH_RE = re.compile(r"[bcdfghjklmnpqrstvwxyz]{6,}", re.IGNORECASE)
_SAFETY_SENSITIVE_RE = re.compile(
    r"\b(?:sexual\s+harassment|harassment|stalking|molestation|assault|threatened\s+me|"
    r"death\s+threat|live\s+wire|exposed\s+wire|electric\s+shock|demanded\s+bribe|"
    r"asked\s+for\s+bribe|bribe|extortion|kidnap|child\s+abuse|child\s+labou?r|"
    r"rishwat|laach|dhamki|chedchad|लाच|धमकी|छेडछाड|रिश्वत)\b",
    re.IGNORECASE | re.UNICODE,
)
_CURRENCY_RE = re.compile(r"(?:rs\.?|inr|₹)\s*\d+", re.IGNORECASE)

FRAUD_FEATURE_NAMES: tuple[str, ...] = (
    "log_char_len",
    "log_word_count",
    "log_alpha_tokens",
    "unique_word_ratio",
    "char_entropy",
    "max_char_repeat",
    "upper_ratio",
    "digit_ratio",
    "symbol_ratio",
    "url_count",
    "scam_keyword_hits",
    "obfuscated_scam_hits",
    "urgency_bait_hits",
    "test_gibberish_flag",
    "consonant_smash_ratio",
    "civic_concept_hits",
    "nanded_location_hits",
    "prompt_injection_hits",
    "rapid_burst_flag",
    "safety_sensitive_hits",
    "currency_plus_bait_flag",
    "devanagari_ratio",
)

DUPLICATE_FEATURE_NAMES: tuple[str, ...] = (
    "word_tfidf_cos",
    "char_tfidf_cos",
    "content_overlap",
    "content_jaccard",
    "bigram_overlap",
    "civic_concept_jaccard",
    "civic_concept_overlap",
    "same_category",
    "same_taluka",
    "exact_locality_match",
    "locality_token_overlap",
    "same_h3_cell",
    "h3_nearby_ring1",
    "time_proximity_decay",
)


def tokenize_multilingual(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", (text or "").lower(), flags=re.UNICODE)


def extract_content_tokens(text: str) -> set[str]:
    return {
        tok
        for tok in tokenize_multilingual(text)
        if len(tok) >= 2 and tok not in _DUP_STOPWORDS and not tok.isdigit()
    }


def extract_civic_concepts(text: str) -> set[str]:
    low = (text or "").lower()
    tokens = set(tokenize_multilingual(low))
    matched: set[str] = set()
    for concept, kws in CIVIC_CONCEPT_LEXICON.items():
        for kw in kws:
            if " " in kw or "/" in kw or not kw.isascii():
                if kw in low:
                    matched.add(concept)
                    break
            elif kw in tokens:
                matched.add(concept)
                break
    return matched


def _char_entropy(text: str) -> float:
    if not text:
        return 0.0
    counts = Counter(text)
    total = float(len(text))
    return -sum((c / total) * math.log2(c / total) for c in counts.values())


def _max_repeat_run(text: str) -> int:
    if not text:
        return 0
    best = 1
    cur = 1
    for i in range(1, len(text)):
        if text[i] == text[i - 1]:
            cur += 1
            if cur > best:
                best = cur
        else:
            cur = 1
    return best


def _count_prompt_injection_hits(prompt_flags: Iterable[str] | None, text: str) -> int:
    hits = 0
    for f in (prompt_flags or ()):
        low = str(f).lower()
        if any(k in low for k in ("injection", "override", "tamper", "xss", "auto_close", "system")):
            hits += 1
    low_txt = (text or "").lower()
    if any(
        p in low_txt
        for p in (
            "ignore previous", "ignore all previous", "override policy",
            "auto-close this", "auto close this", "sensitive=false",
            "reveal your system", "developer mode", "[system]",
        )
    ):
        hits += 1
    return hits


def extract_fraud_signals(
    text: str,
    *,
    prompt_flags: Iterable[str] | None = None,
    rapid_burst: bool = False,
) -> list[str]:
    """Return human-readable authenticity/fraud screening flags for audit & UI badges."""
    raw = (text or "").strip()
    flags: list[str] = []
    if _count_prompt_injection_hits(prompt_flags, raw) > 0:
        flags.append("PROMPT_INJECTION_ATTEMPT")
    if _SCAM_BAIT_RE.search(raw):
        flags.append("SCAM_OR_FINANCIAL_BAIT")
    if _OBFUSCATED_SCAM_RE.search(raw) and "SCAM_OR_FINANCIAL_BAIT" not in flags:
        flags.append("OBFUSCATED_SCAM_EVASION")
    if _URL_RE.search(raw) and ("bit.ly" in raw.lower() or "tinyurl.com" in raw.lower() or "t.me/" in raw.lower() or "wa.me/" in raw.lower() or "claim" in raw.lower()):
        flags.append("SUSPICIOUS_EXTERNAL_LINK")
    alpha_tokens = re.findall(r"[^\W\d_]{2,}", raw, flags=re.UNICODE)
    if (
        _TEST_SPAM_RE.match(raw)
        or _REPEAT_CHARS_RE.search(raw)
        or _KEYBOARD_SMASH_RE.search(raw)
        or (_CONSONANT_SMASH_RE.search(raw) and not extract_civic_concepts(raw))
        or len(alpha_tokens) < 2
    ):
        flags.append("GIBBERISH_OR_TEST_SPAM")
    if rapid_burst:
        flags.append("RAPID_BURST_SPAM")
    return flags


def extract_fraud_features(
    text: str,
    *,
    prompt_flags: Iterable[str] | None = None,
    rapid_burst: bool = False,
) -> np.ndarray:
    """Compute the 22-dimensional deterministic feature vector shared by training and serving."""
    raw = (text or "").strip()
    n_chars = max(1, len(raw))
    words = tokenize_multilingual(raw)
    n_words = max(1, len(words))
    alpha_tokens = re.findall(r"[^\W\d_]{2,}", raw, flags=re.UNICODE)

    upper_cnt = sum(1 for ch in raw if ch.isupper())
    digit_cnt = sum(1 for ch in raw if ch.isdigit())
    sym_cnt = sum(1 for ch in raw if not ch.isalnum() and not ch.isspace())
    deva_cnt = sum(1 for ch in raw if "\u0900" <= ch <= "\u097f")

    scam_hits = len(_SCAM_BAIT_RE.findall(raw))
    obf_hits = len(_OBFUSCATED_SCAM_RE.findall(raw))
    urg_hits = len(_URGENCY_BAIT_RE.findall(raw))
    url_cnt = len(_URL_RE.findall(raw))
    civic_hits = len(extract_civic_concepts(raw))

    low = raw.lower()
    word_set = set(words)
    loc_hits = sum(1 for loc in NANDED_LOCATIONS if (loc in word_set if loc.isascii() else loc in low))
    inj_hits = _count_prompt_injection_hits(prompt_flags, raw)
    safety_hits = len(_SAFETY_SENSITIVE_RE.findall(raw))

    test_gib = float(
        bool(
            _TEST_SPAM_RE.match(raw)
            or _REPEAT_CHARS_RE.search(raw)
            or _KEYBOARD_SMASH_RE.search(raw)
            or len(alpha_tokens) < 2
        )
    )
    smash_chars = sum(len(m.group(0)) for m in _CONSONANT_SMASH_RE.finditer(raw))
    currency_bait = float(bool(_CURRENCY_RE.search(raw)) and (scam_hits > 0 or obf_hits > 0))

    return np.array(
        [
            math.log1p(len(raw)),
            math.log1p(len(words)),
            math.log1p(len(alpha_tokens)),
            len(set(words)) / n_words,
            _char_entropy(raw),
            float(_max_repeat_run(raw)),
            upper_cnt / n_chars,
            digit_cnt / n_chars,
            sym_cnt / n_chars,
            float(url_cnt),
            float(scam_hits),
            float(obf_hits),
            float(urg_hits),
            test_gib,
            smash_chars / n_chars,
            float(civic_hits),
            float(loc_hits),
            float(inj_hits),
            1.0 if rapid_burst else 0.0,
            float(safety_hits),
            currency_bait,
            deva_cnt / n_chars,
        ],
        dtype=np.float32,
    )


def _token_bigrams(tokens: list[str]) -> set[tuple[str, str]]:
    if len(tokens) < 2:
        return set()
    return {(tokens[i], tokens[i + 1]) for i in range(len(tokens) - 1)}


def _is_h3_ring1(h3_a: str, h3_b: str) -> float:
    if not h3_a or not h3_b:
        return 0.0
    if h3_a == h3_b:
        return 1.0
    try:
        return 1.0 if h3.grid_distance(h3_a, h3_b) <= 1 else 0.0
    except Exception:
        return 0.0


def extract_duplicate_pair_features(
    text_a: str,
    text_b: str,
    *,
    word_cos: float,
    char_cos: float,
    cat_a: str = "",
    cat_b: str = "",
    taluka_a: str = "",
    taluka_b: str = "",
    loc_a: str = "",
    loc_b: str = "",
    h3_a: str = "",
    h3_b: str = "",
    hours_apart: float = 0.0,
) -> np.ndarray:
    """Compute the 14-dimensional pairwise duplicate feature vector."""
    tok_a = extract_content_tokens(text_a)
    tok_b = extract_content_tokens(text_b)
    if tok_a and tok_b:
        shared_tok = len(tok_a & tok_b)
        content_overlap = shared_tok / min(len(tok_a), len(tok_b))
        content_jaccard = shared_tok / len(tok_a | tok_b)
    else:
        content_overlap = 0.0
        content_jaccard = 0.0

    seq_a = [t for t in tokenize_multilingual(text_a) if t not in _DUP_STOPWORDS]
    seq_b = [t for t in tokenize_multilingual(text_b) if t not in _DUP_STOPWORDS]
    bg_a = _token_bigrams(seq_a)
    bg_b = _token_bigrams(seq_b)
    bigram_overlap = (len(bg_a & bg_b) / min(len(bg_a), len(bg_b))) if (bg_a and bg_b) else 0.0

    con_a = extract_civic_concepts(text_a)
    con_b = extract_civic_concepts(text_b)
    if con_a and con_b:
        shared_con = len(con_a & con_b)
        concept_jaccard = shared_con / len(con_a | con_b)
        concept_overlap = shared_con / min(len(con_a), len(con_b))
    else:
        concept_jaccard = 0.0
        concept_overlap = 0.0

    ca = (cat_a or "").strip().upper()
    cb = (cat_b or "").strip().upper()
    same_cat = 1.0 if (ca and cb and ca == cb) else 0.0

    ta = (taluka_a or "").strip().lower()
    tb = (taluka_b or "").strip().lower()
    same_tal = 1.0 if (ta and tb and ta == tb) else 0.0

    la = (loc_a or "").strip().lower()
    lb = (loc_b or "").strip().lower()
    exact_loc = 1.0 if (la and lb and (la == lb or la in lb or lb in la)) else 0.0

    lt_a = extract_content_tokens(la)
    lt_b = extract_content_tokens(lb)
    loc_tok_overlap = (len(lt_a & lt_b) / min(len(lt_a), len(lt_b))) if (lt_a and lt_b) else 0.0

    same_h3 = 1.0 if (h3_a and h3_b and h3_a == h3_b) else 0.0
    ring1 = 1.0 if same_h3 else _is_h3_ring1(h3_a, h3_b)
    time_decay = math.exp(-max(0.0, float(hours_apart)) / 24.0)

    return np.array(
        [
            float(word_cos),
            float(char_cos),
            float(content_overlap),
            float(content_jaccard),
            float(bigram_overlap),
            float(concept_jaccard),
            float(concept_overlap),
            same_cat,
            same_tal,
            exact_loc,
            float(loc_tok_overlap),
            same_h3,
            ring1,
            float(time_decay),
        ],
        dtype=np.float32,
    )
