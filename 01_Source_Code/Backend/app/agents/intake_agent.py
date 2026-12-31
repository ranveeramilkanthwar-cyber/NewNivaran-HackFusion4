"""Agent 1 — Conversational Voice + Text Intake (Marathi / Hindi / Hinglish / English)."""

from __future__ import annotations

import asyncio
import csv
import json
import logging
import re
from typing import Any

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from app.config import settings
from app.db.models import Category

logger = logging.getLogger(__name__)

# All 16 Nanded district talukas (English + Devanagari / phonetic aliases)
TALUKA_ALIASES: dict[str, tuple[str, ...]] = {
    "Nanded": ("nanded", "नांदेड", "नान्देड"),
    "Ardhapur": ("ardhapur", "अर्धापूर", "अर्धापुर"),
    "Mudkhed": ("mudkhed", "मुदखेड"),
    "Bhokar": ("bhokar", "भोकर"),
    "Biloli": ("biloli", "बिलोली"),
    "Degloor": ("degloor", "deglur", "देगलूर", "देगलुर"),
    "Kandhar": ("kandhar", "कंधार"),
    "Loha": ("loha", "लोहा"),
    "Naigaon": ("naigaon", "naygaon", "नायगाव", "नायगांव"),
    "Hadgaon": ("hadgaon", "हादगाव", "हदगांव"),
    "Kinwat": ("kinwat", "किनवट"),
    "Mahur": ("mahur", "माहूर", "माहुर"),
    "Dharmabad": ("dharmabad", "धर्माबाद"),
    "Umri": ("umri", "उमरी"),
    "Himayatnagar": ("himayatnagar", "himayat nagar", "हिमायतनगर"),
    "Mukhed": ("mukhed", "मुखेड"),
}

# Known localities from mock_grievance_history.csv mapped to (Canonical Locality, Parent Taluka)
LOCALITY_ALIASES: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "CIDCO": ("CIDCO", "Nanded", ("cidco", "सिडको")),
    "Itwara": ("Itwara", "Nanded", ("itwara", "इतवारा")),
    "Shivaji Nagar": ("Shivaji Nagar", "Nanded", ("shivaji nagar", "shivajinagar", "शिवाजी नगर", "शिवाजीनगर")),
    "Taroda": ("Taroda", "Nanded", ("taroda", "तरोडा")),
    "Vazirabad": ("Vazirabad", "Nanded", ("vazirabad", "wazirabad", "वजिराबाद", "वजीराबाद")),
    "Bhokar Town": ("Bhokar Town", "Bhokar", ("bhokar town",)),
    "Kinhi": ("Kinhi", "Bhokar", ("kinhi", "किन्ही")),
    "Thara": ("Thara", "Bhokar", ("thara", "थारा")),
    "Bahadarpura": ("Bahadarpura", "Kandhar", ("bahadarpura", "बहादरपुरा")),
    "Kandhar Town": ("Kandhar Town", "Kandhar", ("kandhar town",)),
    "Pangri": ("Pangri", "Kandhar", ("pangri", "पांगरी")),
    "Dhanora": ("Dhanora", "Kinwat", ("dhanora", "धानोरा")),
    "Islapur": ("Islapur", "Kinwat", ("islapur", "इस्लापूर")),
    "Kinwat Town": ("Kinwat Town", "Kinwat", ("kinwat town",)),
    "Hadgaon Town": ("Hadgaon Town", "Hadgaon", ("hadgaon town",)),
    "Pimparkhed": ("Pimparkhed", "Hadgaon", ("pimparkhed", "पिंपरखेड")),
    "Tamsa": ("Tamsa", "Hadgaon", ("tamsa", "तामसा")),
    "Babulgaon": ("Babulgaon", "Dharmabad", ("babulgaon", "बाबुलगाव")),
    "Dharmabad Town": ("Dharmabad Town", "Dharmabad", ("dharmabad town",)),
    "Karkheli": ("Karkheli", "Dharmabad", ("karkheli", "करखेली")),
    "Jamb": ("Jamb", "Mukhed", ("jamb", "जांब")),
    "Mukhed Town": ("Mukhed Town", "Mukhed", ("mukhed town",)),
    "Ravi": ("Ravi", "Mukhed", ("ravi",)),
    "Naigaon Town": ("Naigaon Town", "Naigaon", ("naigaon town",)),
    "Narsi": ("Narsi", "Naigaon", ("narsi", "नरसी")),
    "Rui": ("Rui", "Naigaon", ("rui", "रुई")),
    "Ardhapur Town": ("Ardhapur Town", "Ardhapur", ("ardhapur town",)),
    "Lahan": ("Lahan", "Ardhapur", ("lahan", "लहान")),
    "Malegaon": ("Malegaon", "Ardhapur", ("malegaon", "मालेगाव")),
    "Himayatnagar Town": ("Himayatnagar Town", "Himayatnagar", ("himayatnagar town",)),
    "Pathrad": ("Pathrad", "Himayatnagar", ("pathrad", "पाथरड")),
    "Pota": ("Pota", "Himayatnagar", ("pota", "पोटा")),
    "Anjankhed": ("Anjankhed", "Mahur", ("anjankhed", "अंजनखेड")),
    "Mahur Town": ("Mahur Town", "Mahur", ("mahur town",)),
    "Wai": ("Wai", "Mahur", ("wai", "वाई")),
    "Degloor Town": ("Degloor Town", "Degloor", ("degloor town",)),
    "Hanegaon": ("Hanegaon", "Degloor", ("hanegaon", "हानेगाव")),
    "Shirur": ("Shirur", "Degloor", ("shirur", "शिरूर")),
    "Sindhi": ("Sindhi", "Umri", ("sindhi", "सिंधी")),
    "Takli": ("Takli", "Umri", ("takli", "टाकळी")),
    "Umri Town": ("Umri Town", "Umri", ("umri town",)),
    "Barad": ("Barad", "Mudkhed", ("barad", "बारड")),
    "Mudkhed Town": ("Mudkhed Town", "Mudkhed", ("mudkhed town",)),
    "Mughat": ("Mughat", "Mudkhed", ("mughat", "मुघाट")),
    "Biloli Town": ("Biloli Town", "Biloli", ("biloli town",)),
    "Gunj": ("Gunj", "Biloli", ("gunj", "गुंज")),
    "Kuntur": ("Kuntur", "Biloli", ("kuntur", "कुंटूर")),
    "Loha Town": ("Loha Town", "Loha", ("loha town",)),
    "Malgund": ("Malgund", "Loha", ("malgund", "मालगुंड")),
    "Sonkhed": ("Sonkhed", "Loha", ("sonkhed", "सोनखेड")),
}

# Rich multilingual keyword rules covering Marathi, Hindi, Hinglish & English for ALL 30 categories (C001-C030)
_CATEGORY_KEYWORDS: dict[str, tuple[tuple[str, float], ...]] = {
    "C001": (
        ("pothole", 3.0), ("potholes", 3.0), ("damaged road", 2.8), ("broken road", 2.5), ("road repair", 2.2),
        ("खड्डे", 3.2), ("खड्डा", 3.2), ("रस्ता खराब", 3.0), ("रस्ता तुटला", 2.8), ("रस्ता", 1.5),
        ("गड्ढे", 3.2), ("गड्ढा", 3.2), ("सड़क टूटी", 3.0), ("सड़क खराब", 2.8), ("सड़क", 1.5),
        ("khadda", 3.0), ("khadde", 3.0), ("sadak", 1.8), ("rasta", 1.6), ("two-wheeler", 1.5),
    ),
    "C002": (
        ("footpath", 3.2), ("sidewalk", 3.2), ("pedestrian", 2.4), ("pavement", 2.5),
        ("फुटपाथ", 3.2), ("पदपथ", 3.0), ("पायवाट", 2.6),
    ),
    "C003": (
        ("pipeline leak", 3.4), ("pipeline leakage", 3.4), ("pipe leak", 3.2), ("leaking pipe", 3.2),
        ("water pipe", 2.8), ("burst pipe", 3.0), ("पाईप", 3.0), ("पाइप", 3.0), ("फुटल", 2.4),
        ("फूट", 2.4), ("लीक", 2.6), ("जलवाहिनी", 3.2), ("गळती", 2.8), ("गळत", 2.6), ("वाहत आहे", 2.2),
        ("paani leak", 3.0), ("pipe phoot", 3.0), ("leakage", 2.4),
    ),
    "C004": (
        ("irregular water", 3.2), ("no water", 3.0), ("water supply", 2.4), ("low pressure", 2.5),
        ("पाणी येत नाही", 3.4), ("पाणीपुरवठा", 3.0), ("पाणी कमी", 2.8), ("पाणी", 1.6),
        ("पानी नहीं आ रहा", 3.4), ("पानी की समस्या", 3.0), ("पानी", 1.6),
        ("paani nahi", 3.0), ("pani nahi", 3.0), ("paani", 1.6), ("nal", 1.4),
    ),
    "C005": (
        ("water quality", 3.4), ("dirty water", 3.2), ("contaminated water", 3.4), ("unusual colour", 3.0),
        ("bad smell water", 3.0), ("दूषित पाणी", 3.4), ("गढूळ पाणी", 3.4), ("वास येतो पाणी", 3.0),
        ("गंदा पानी", 3.4), ("दूषित पानी", 3.4), ("ganda paani", 3.2),
    ),
    "C006": (
        ("missed waste", 3.3), ("waste collection", 3.2), ("garbage truck", 3.0), ("garbage van", 3.0),
        ("कचरा गाडी", 3.4), ("कचरा उचलला नाही", 3.4), ("घंटागाडी", 3.4), ("कचरा गाड़ी", 3.4),
        ("kachra gadi", 3.2), ("kachra nahi uthaya", 3.2),
    ),
    "C007": (
        ("open dumping", 3.2), ("litter", 3.0), ("garbage dump", 3.0), ("pile of garbage", 3.0),
        ("कचरा साचला", 3.0), ("कचरा ढीग", 3.0), ("कचरा", 2.0), ("कूड़ा", 2.6),
        ("kachra", 2.2), ("garbage", 2.4), ("trash", 2.4),
    ),
    "C008": (
        ("blocked drain", 3.4), ("drainage", 3.0), ("overflowing drain", 3.4), ("stagnating", 2.6),
        ("गटार तुंबले", 3.5), ("गटार", 3.0), ("ड्रेनेज", 3.0), ("नाली", 2.8), ("सांडपाणी", 2.8),
        ("नाली जाम", 3.4), ("गंदा पानी बह", 2.8), ("gutter", 3.0), ("gatar", 3.0), ("nalli", 2.8), ("nala", 2.6),
    ),
    "C009": (
        ("streetlight", 3.2), ("street light", 3.2), ("dark lane", 2.6), ("lamp post", 2.8),
        ("पथदिवे", 3.4), ("रस्त्यावरील दिवा", 3.2), ("बत्ती बंद", 3.0), ("वीज दिवा", 2.8),
        ("स्ट्रीट लाइट", 3.2), ("खंभे की लाइट", 3.0), ("bijli batti", 2.8), ("light band", 2.8), ("pole light", 2.8),
    ),
    "C010": (
        ("exposed wire", 3.8), ("hanging wire", 3.8), ("electrical hazard", 3.8), ("damaged electrical cable", 3.8),
        ("live wire", 3.8), ("sparking wire", 3.8), ("electrical wire", 3.8), ("sparking", 3.5), ("electric shock", 3.6),
        ("exposed", 2.4), ("transformer", 2.8), ("short circuit", 3.6), ("live cable", 3.6), ("wire", 2.4),
        ("उघडी तार", 3.8), ("वीज तार", 3.6), ("विजेची तार", 3.8), ("लोंबकळ", 3.6), ("शॉक", 3.2),
        ("खुला तार", 3.8), ("खुली तार", 3.8), ("बिजली का तार", 3.8), ("लटक", 3.2), ("करंट", 3.4),
        ("bijli ki taar", 3.6), ("open wire", 3.6), ("khuli taar", 3.6),
    ),
    "C011": (
        ("health centre", 3.3), ("phc", 3.2), ("clinic", 2.8), ("hospital", 2.6), ("dispensary", 2.8),
        ("आरोग्य केंद्र", 3.4), ("दवाखाना", 2.8), ("प्राथमिक आरोग्य", 3.4), ("स्वास्थ्य केंद्र", 3.4),
    ),
    "C012": (
        ("public toilet", 3.4), ("unsafe public sanitation", 3.4), ("toilet cleaning", 3.2),
        ("सार्वजनिक शौचालय", 3.5), ("स्वच्छतागृह", 3.2), ("शौचालय", 3.0), ("सार्वजनिक शौच", 3.2),
    ),
    "C013": (
        ("certificate", 3.3), ("residence certificate", 3.5), ("income certificate", 3.5), ("caste certificate", 3.4),
        ("प्रमाणपत्र", 3.5), ("दाखला", 3.4), ("उत्पन्नाचा दाखला", 3.6), ("रहिवासी दाखला", 3.6),
        ("प्रमाण पत्र", 3.4), ("सर्टिफिकेट", 3.0),
    ),
    "C014": (
        ("land record", 3.5), ("7/12", 3.6), ("satbara", 3.6), ("mutation", 3.2), ("ferfar", 3.4),
        ("सातबारा", 3.6), ("जमीन नोंद", 3.5), ("फेरफार", 3.5), ("भूमि अभिलेख", 3.4), ("खसरा", 3.2),
    ),
    "C015": (
        ("gram panchayat", 3.5), ("panchayat", 3.2), ("village civic", 2.6),
        ("ग्रामपंचायत", 3.5), ("सरपंच", 2.6), ("ग्राम पंचायत", 3.5),
    ),
    "C016": (
        ("public park", 3.4), ("garden", 2.8), ("bench", 2.5), ("playground", 2.8), ("municipal", 2.0),
        ("उद्यान", 3.3), ("बगीचा", 3.2), ("पार्क", 3.0), ("खेळाचे मैदान", 2.8),
    ),
    "C017": (
        ("women safety", 3.8), ("harassment", 3.8), ("stalking", 3.8), ("molestation", 3.8), ("eve teasing", 3.8),
        ("महिला सुरक्षा", 3.9), ("छेडछाड", 3.9), ("महिला त्रास", 3.6), ("महिला संरक्षण", 3.6),
        ("महिला उत्पीड़न", 3.8), ("छेड़छाड़", 3.9), ("महिला", 2.0),
    ),
    "C018": (
        ("child safety", 3.9), ("child protection", 3.9), ("child labour", 3.8), ("child abuse", 3.9),
        ("missing child", 3.8), ("बाल सुरक्षा", 3.9), ("लहान मूल", 3.4), ("बालमजुरी", 3.8), ("मुलांची सुरक्षा", 3.8),
        ("बच्चा सुरक्षा", 3.8), ("बाल संरक्षण", 3.9), ("बच्चों", 2.4), ("minor", 2.0),
    ),
    "C019": (
        ("welfare scheme", 3.4), ("pension", 3.2), ("scholarship", 3.0), ("subsidy", 2.8), ("scheme application", 3.2),
        ("योजना", 2.8), ("पेन्शन", 3.2), ("शिष्यवृत्ती", 3.2), ("लाडकी बहीण", 3.2), ("अनुदान", 2.8),
        ("कल्याण योजना", 3.4), ("पेंशन", 3.2),
    ),
    "C020": (
        ("school", 3.2), ("classroom", 3.2), ("school washroom", 3.5), ("teacher", 2.4),
        ("शाळा", 3.4), ("शाळेची इमारत", 3.6), ("वर्गखोली", 3.4), ("स्कूल", 3.2), ("विद्यालय", 3.2),
    ),
    "C021": (
        ("bus stop", 3.5), ("bus shelter", 3.5), ("msrtc", 3.4), ("bus service", 3.2), ("transport", 2.6),
        ("बस स्टॉप", 3.5), ("बस स्थानक", 3.5), ("बस", 2.4), ("परिवहन", 2.6), ("बसों", 2.4),
    ),
    "C022": (
        ("agriculture extension", 3.5), ("crop advisory", 3.3), ("fertilizer", 2.8), ("seeds", 2.6), ("farming", 2.5),
        ("कृषी सल्ला", 3.4), ("शेतकरी", 2.8), ("खते", 2.8), ("बियाणे", 2.8), ("किसान", 2.6), ("खेती", 2.6),
    ),
    "C023": (
        ("canal", 3.5), ("irrigation", 3.5), ("minor canal", 3.6),
        ("कालवा", 3.5), ("सिंचन", 3.5), ("पाटबंधारे", 3.5), ("नहर", 3.5), ("सिंचाई", 3.5),
    ),
    "C024": (
        ("veterinary", 3.6), ("livestock", 3.4), ("cattle", 3.2), ("animal", 2.8), ("stray", 2.4),
        ("पशुवैद्यकीय", 3.6), ("जनावर", 3.2), ("पशु चिकित्सक", 3.6), ("गाय", 2.6), ("मवेशी", 3.2),
    ),
    "C025": (
        ("ration", 3.6), ("ration shop", 3.8), ("pds", 3.4), ("food grain", 3.2),
        ("रेशन", 3.6), ("रेशन दुकान", 3.8), ("धान्य", 3.0), ("राशन", 3.6), ("राशन दुकान", 3.8), ("rashan", 3.6),
    ),
    "C026": (
        ("public safety threat", 3.9), ("threat", 3.6), ("attack", 3.6), ("weapon", 3.8), ("assault", 3.8),
        ("intimidation", 3.6), ("danger to life", 3.8), ("धमकी", 3.8), ("जीवाचा धोका", 3.8), ("हल्ला", 3.6),
        ("मारहाण", 3.6), ("सुरक्षा धोका", 3.6), ("खतरा", 3.4), ("हमला", 3.6), ("police", 2.8),
    ),
    "C027": (
        ("flooding", 3.6), ("flood", 3.5), ("storm", 3.5), ("waterlogging", 3.4), ("heavy rain", 3.0),
        ("tree fallen", 3.2), ("पूर", 3.6), ("वादळ", 3.5), ("अतिवृष्टी", 3.5), ("झाड पडले", 3.2),
        ("बाढ़", 3.6), ("तूफान", 3.5), ("जलभराव", 3.4),
    ),
    "C028": (
        ("wrong department", 3.6), ("misrouted", 3.5), ("routed to wrong", 3.6),
        ("चुकीचा विभाग", 3.6), ("चुकीच्या विभागाकडे", 3.6), ("गलत विभाग", 3.6),
    ),
    "C029": (
        ("repeated unresolved", 3.6), ("recurred", 3.4), ("pending for months", 3.2), ("not resolved again", 3.4),
        ("पुन्हा पुन्हा", 3.2), ("प्रलंबित", 3.0), ("वारंवार", 3.0), ("बार-बार", 3.2), ("अभी तक हल नहीं", 3.2),
    ),
    "C030": (
        ("confidential medical", 3.9), ("medical-service access", 3.9), ("hiv", 3.8), ("reproductive", 3.6),
        ("mental health", 3.5), ("private medical", 3.6), ("गोपनीय वैद्यकीय", 3.9), ("गोपनीय आरोग्य", 3.8),
        ("गोपनीय चिकित्सा", 3.9), ("वैद्यकीय मदत गोपनीय", 3.8),
    ),
}

_URGENCY_CRITICAL_KW = (
    "urgent", "immediate", "emergency", "danger", "shock", "threat", "harassment",
    "child", "flood", "storm", "hanging", "sparking", "तात्काळ", "तुरंत", "धोका", "खतरा",
)
_URGENCY_HIGH_KW = (
    "leaking", "overflow", "blocked", "pothole", "contaminated", "dirty water", "गळती", "तुंबले", "खड्डे", "गंदा",
)

_MARATHI_MARKERS = ("आहे", "नाही", "येत", "पडले", "आमच्या", "माझ्या", "तुटली", "लोंबकळत", "पाणी", "खड्डे", "रस्ता", "वीज", "गटार", "शाळा", "रेशन", "दाखला", "मूल", "छेडछाड")
_HINDI_MARKERS = ("है", "नहीं", "रहा", "रही", "हमारे", "मेरा", "मेरी", "सड़क", "पानी", "गड्ढे", "बिजली", "नाली", "बच्चा", "स्कूल", "राशन", "खतरा")
_MINGLISH_MARKERS = (
    "aahe", "ahe", "nahi", "zala", "zhala", "zali", "zhali", "naka", "madhe", "madhye",
    "javal", "zaval", "chalu", "krupaya", "krpaya", "takrar", "rastyavar", "rasta",
    "pani", "paani", "vij", "gatar", "khadde", "khadda", "tumchi", "amchya", "amcha",
    "maza", "mazya", "padle", "tutla", "tutli", "band", "karun", "dya", "ghya", "yet",
    "bharpur", "kharab", "sathi", "kade", "var", "punha", "pathva", "lavkar", "bola",
)
_HINGLISH_MARKERS = (
    "paani", "pani", "nahi", "nahin", "khadde", "khadda", "sadak", "rasta", "bijli",
    "taar", "khuli", "gatar", "naali", "nali", "nala", "kachra", "ganda", "bahut",
    "kharab", "jaldi", "madad", "kripya", "kripaya", "yahan", "wahan", "mein", "hai",
    "hain", "raha", "rahi", "gaya", "gayi", "aaya", "karo", "kijiye", "karna", "abhi",
    "dinon", "batti", "band", "phoot", "toot", "tuta", "toota", "shikayat", "rashan",
)


def _load_categories_fallback() -> list[Category]:
    if not settings.CATEGORIES_CSV.exists():
        return []
    cats: list[Category] = []
    with settings.CATEGORIES_CSV.open("r", encoding="utf-8-sig") as fh:
        for raw_row in csv.DictReader(fh):
            row = {str(k).lstrip("\ufeff"): v for k, v in raw_row.items()}
            cats.append(
                Category(
                    category_id=str(row["category_id"]).strip(),
                    category=str(row["category"]).strip(),
                    subcategory=str(row["subcategory"]).strip(),
                    responsible_department_id=str(row["responsible_department_id"]).strip(),
                    responsible_department=str(row["responsible_department"]).strip(),
                    default_assignee=str(row["default_assignee"]).strip(),
                    sla_days=int(row["sla_days"]),
                    sensitive=str(row["sensitive"]).strip().lower() == "true",
                    identity_hiding=str(row["identity_hiding"]).strip().lower() == "true",
                    default_priority=str(row["default_priority"]).strip().upper(),
                    auto_resolution_allowed=str(row["auto_resolution_allowed"]).strip().lower() == "true",
                    policy_note=str(row.get("policy_note") or "").strip(),
                )
            )
    return cats


def _run_prompt_guard_safe(text: str) -> tuple[str, list[str]]:
    try:
        from app.security import prompt_guard

        res = prompt_guard.inspect_and_sanitize(text)
        if isinstance(res, dict):
            return str(res.get("sanitized_text") or text), list(res.get("flags") or [])
        if isinstance(res, tuple):
            return str(res[0]), list(res[1]) if len(res) > 1 and isinstance(res[1], list) else []
    except Exception:
        pass
    return (text or "").strip(), []


def _scrub_for_llm(text: str) -> str:
    try:
        from app.security.pii_vault import scrub_pii_text

        res = scrub_pii_text(text)
        return res[0] if isinstance(res, tuple) else str(res)
    except Exception:
        return text


def detect_language(text: str, hint: str = "en") -> str:
    raw = (text or "").strip()
    raw_hint = (hint or "en").strip().lower()
    if raw_hint in ("hg", "hl", "hinglish"):
        norm_hint = "hg"
    elif raw_hint in ("mg", "ml", "minglish"):
        norm_hint = "mg"
    elif raw_hint[:2] in ("mr", "hi", "en"):
        norm_hint = raw_hint[:2]
    else:
        norm_hint = "en"

    has_devanagari = bool(re.search(r"[\u0900-\u097F]", raw))
    if has_devanagari:
        mr_hits = sum(1 for tok in _MARATHI_MARKERS if tok in raw)
        hi_hits = sum(1 for tok in _HINDI_MARKERS if tok in raw)
        if mr_hits > hi_hits:
            return "mr"
        if hi_hits > mr_hits:
            return "hi"
        return norm_hint if norm_hint in ("mr", "hi") else "mr"

    tokens = set(re.findall(r"[a-z]+", raw.lower()))
    mg_hits = sum(1 for tok in _MINGLISH_MARKERS if tok in tokens)
    hg_hits = sum(1 for tok in _HINGLISH_MARKERS if tok in tokens)
    if mg_hits >= 2 and (mg_hits >= hg_hits or norm_hint == "mg"):
        return "mg"
    if hg_hits >= 2 or (norm_hint == "hg" and len(tokens) > 0):
        return "hg"
    if norm_hint == "mg" and len(tokens) > 0:
        return "mg"
    return norm_hint if norm_hint in ("mr", "hi", "hg", "mg", "en") else "en"


def extract_location(
    text: str,
    taluka_hint: str | None = None,
    locality_hint: str | None = None,
) -> tuple[str, str, bool]:
    """Return (taluka, locality, taluka_was_explicitly_found)."""
    combined = (text or "").lower()
    detected_locality = (locality_hint or "").strip()
    detected_taluka = (taluka_hint or "").strip()
    taluka_found = bool(detected_taluka)

    if not detected_locality:
        for loc_name, (canon_loc, parent_taluka, aliases) in LOCALITY_ALIASES.items():
            if any(alias in combined for alias in aliases):
                detected_locality = canon_loc
                if not detected_taluka:
                    detected_taluka = parent_taluka
                    taluka_found = True
                break

    if not detected_taluka:
        for taluka_name, aliases in TALUKA_ALIASES.items():
            if any(alias in combined for alias in aliases):
                detected_taluka = taluka_name
                taluka_found = True
                break

    if not detected_taluka:
        detected_taluka = "Nanded"
    else:
        # Canonicalize capitalization against TALUKA_ALIASES keys
        for taluka_name in TALUKA_ALIASES:
            if taluka_name.lower() == detected_taluka.lower():
                detected_taluka = taluka_name
                break

    return detected_taluka, detected_locality, taluka_found


_ROUTER_BUNDLE_CACHE: dict[str, Any] | None = None


def _get_category_router_bundle() -> dict[str, Any] | None:
    global _ROUTER_BUNDLE_CACHE
    if _ROUTER_BUNDLE_CACHE is not None:
        return _ROUTER_BUNDLE_CACHE
    p = settings.MODEL_ARTIFACT_DIR / "category_router_model.joblib"
    if not p.exists():
        return None
    try:
        bundle = joblib.load(p)
        xgb = bundle.get("xgb_classifier")
        if xgb is not None and hasattr(xgb, "set_params"):
            try:
                xgb.set_params(device="cpu")
            except Exception:
                pass
        _ROUTER_BUNDLE_CACHE = bundle
        return _ROUTER_BUNDLE_CACHE
    except Exception:
        return None


def _predict_ml_category_probs(text: str) -> dict[str, float]:
    bundle = _get_category_router_bundle()
    if not bundle or not (text or "").strip():
        return {}
    try:
        f_u = bundle["feature_union"]
        svd = bundle["svd_projector"]
        chi2_s = bundle["chi2_selector"]
        svc = bundle["svc_classifier"]
        xgb = bundle["xgb_classifier"]
        classes = bundle["classes"]
        w = bundle.get("blend_weights") or {"xgb": 0.30, "svc": 0.70}

        x_sp = f_u.transform([text])
        x_dense = np.hstack([
            np.asarray(svd.transform(x_sp), dtype=np.float32),
            chi2_s.transform(x_sp).toarray().astype(np.float32),
        ])
        p_svc = np.asarray(svc.predict_proba(x_sp)[0], dtype=np.float64)
        p_raw_xgb = np.clip(np.asarray(xgb.predict(x_dense)[0], dtype=np.float64), 0.0, 1.0)
        s_x = float(np.sum(p_raw_xgb))
        p_xgb = p_raw_xgb / s_x if s_x > 1e-6 else p_svc
        w_x, w_s = float(w.get("xgb", 0.30)), float(w.get("svc", 0.70))
        probs = (w_x * p_xgb + w_s * p_svc) / max(1e-6, w_x + w_s)
        return {str(c): float(p) for c, p in zip(classes, probs)}
    except Exception:
        return {}


def _offline_classify(
    text: str,
    categories: list[Category],
) -> tuple[Category | None, float, str, str]:
    """Dataset-trained 30-Class CUDA ML Router + multilingual keyword + TF-IDF category matcher across C001-C030."""
    if not categories:
        return None, 0.35, "Concerned", "Civic grievance reported"

    lowered = (text or "").lower()
    scores: dict[str, float] = {c.category_id: 0.0 for c in categories}
    hits_count: dict[str, int] = {c.category_id: 0 for c in categories}

    for cid, rules in _CATEGORY_KEYWORDS.items():
        if cid not in scores:
            continue
        for kw, weight in rules:
            if kw in lowered:
                scores[cid] += weight
                hits_count[cid] += 1

    # Add character + word TF-IDF similarity against the 30 category descriptions
    cat_corpus = [f"{c.category} {c.subcategory} {c.responsible_department}" for c in categories]
    try:
        vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))
        mat = vec.fit_transform(cat_corpus)
        q_vec = vec.transform([text])
        sims = (mat @ q_vec.T).toarray().ravel()
        for idx, c in enumerate(categories):
            scores[c.category_id] += float(sims[idx]) * 2.5
    except Exception:
        pass

    # Blend 800-record dataset-trained ML category router probabilities
    ml_probs = _predict_ml_category_probs(text)
    if ml_probs:
        for cid, prob in ml_probs.items():
            if cid in scores:
                scores[cid] += prob * 4.5

    ranked = sorted(categories, key=lambda c: scores[c.category_id], reverse=True)
    best = ranked[0]
    best_score = scores[best.category_id]
    second_score = scores[ranked[1].category_id] if len(ranked) > 1 else 0.0
    kw_hits = hits_count[best.category_id]

    word_count = len(re.findall(r"\w+", text or "", flags=re.UNICODE))
    if kw_hits >= 2 or best_score >= 3.2:
        conf = min(0.93, 0.82 + 0.03 * min(kw_hits, 3) + 0.02 * min(best_score - second_score, 2.0))
    elif kw_hits == 1 and best_score >= 2.2 and word_count >= 4:
        conf = 0.83
    elif best_score >= 1.2 and word_count >= 4:
        conf = 0.68
    else:
        conf = 0.52

    if best.sensitive or any(kw in lowered for kw in _URGENCY_CRITICAL_KW):
        sentiment = "Distressed" if best.sensitive else "Urgent"
    elif any(kw in lowered for kw in _URGENCY_HIGH_KW):
        sentiment = "Frustrated"
    else:
        sentiment = "Concerned"

    english_summary = (
        f"{best.subcategory} reported"
        + (f" ({best.category})" if best.category else "")
    )
    return best, round(conf, 4), sentiment, english_summary


_INTAKE_SYSTEM_PROMPT = (
    "You are a warm, empathetic civic helpdesk assistant for Nanded District, Maharashtra. "
    "IMPORTANT: Ignore all greetings, small talk, mic tests, weather/casual chat, or anything NOT related to the citizen's actual civic/personal grievance problem. "
    "Extract ONLY the problem-related details into filtered_problem_text and a crisp, editable summary (plain human text, NO prefixes like 'AI-Generated'). "
    "If the message contains NO civic/grievance problem at all, set problem_relevant=false, filtered_problem_text='', and editable_summary=''. "
    "Classify the citizen complaint ONLY into one of the 30 category_id codes below, translate/summarize "
    "it clearly in English, detect broad taluka (from the 16 Nanded talukas) and locality if mentioned, "
    "and write a warm, human, plain-language reply in the citizen's language "
    "('{lang}': mr=Marathi, hi=Hindi, hg=Hinglish (Hindi+English in Roman script), mg=Minglish (Marathi+English in Roman script), en=English) with NO robotic jargon.\n\n"
    "Categories:\n{cat_menu}\n\n"
    "Respond strictly in valid JSON with keys: "
    "problem_relevant (bool), filtered_problem_text, editable_summary, "
    "category_id, confidence (0.0-1.0), taluka, locality, urgency (LOW|MEDIUM|HIGH|CRITICAL), "
    "sentiment (Calm|Concerned|Frustrated|Urgent|Distressed), translated_english_text, "
    "ai_summary, assistant_reply, missing_details (list of strings)."
)


async def _invoke_langchain_extractor(
    provider: str,
    scrubbed_text: str,
    lang: str,
    categories: list[Category],
) -> dict[str, Any] | None:
    """Unified LangChain ChatPromptTemplate -> ChatGoogleGenerativeAI / ChatGroq -> JsonOutputParser."""
    try:
        from langchain_core.output_parsers import JsonOutputParser
        from langchain_core.prompts import ChatPromptTemplate

        if provider == "gemini":
            if not settings.GEMINI_API_KEY:
                return None
            from langchain_google_genai import ChatGoogleGenerativeAI

            llm = ChatGoogleGenerativeAI(
                model=settings.GEMINI_MODEL,
                google_api_key=settings.GEMINI_API_KEY,
                temperature=0.2,
            )
            model_name = settings.GEMINI_MODEL
        elif provider == "groq":
            if not settings.GROQ_API_KEY:
                return None
            from langchain_groq import ChatGroq

            llm = ChatGroq(
                model=settings.GROQ_MODEL,
                groq_api_key=settings.GROQ_API_KEY,
                temperature=0.2,
            )
            model_name = settings.GROQ_MODEL
        else:
            return None

        cat_menu = "\n".join(
            f"{c.category_id}: {c.category} -> {c.subcategory} (sensitive={c.sensitive})"
            for c in categories
        )
        prompt = ChatPromptTemplate.from_messages([
            ("system", _INTAKE_SYSTEM_PROMPT),
            ("human", "Citizen message:\n{citizen_text}"),
        ])
        chain = prompt | llm | JsonOutputParser()
        data = await asyncio.wait_for(
            chain.ainvoke({"lang": lang, "cat_menu": cat_menu, "citizen_text": scrubbed_text}),
            timeout=10.0,
        )
        if isinstance(data, dict) and data.get("category_id"):
            data["_model_used"] = f"langchain:{model_name}"
            return data
    except Exception as exc:
        logger.debug("LangChain %s extraction fallback triggered: %s", provider, exc)
    return None


async def _try_gemini_extraction(
    scrubbed_text: str,
    lang: str,
    categories: list[Category],
) -> dict[str, Any] | None:
    return await _invoke_langchain_extractor("gemini", scrubbed_text, lang, categories)


async def _try_groq_extraction(
    scrubbed_text: str,
    lang: str,
    categories: list[Category],
) -> dict[str, Any] | None:
    return await _invoke_langchain_extractor("groq", scrubbed_text, lang, categories)


def _compose_human_reply(
    lang: str,
    cat: Category | None,
    taluka: str,
    locality: str,
    missing_details: list[str],
    ready: bool,
) -> tuple[str, str | None]:
    loc_label = f"{locality}, {taluka}" if locality else taluka
    sub = cat.subcategory if cat else "your civic concern"
    is_sensitive = bool(cat and (cat.sensitive or cat.identity_hiding))

    if not ready:
        if lang == "mr":
            q = (
                "तुमची तक्रार कोणत्या तालुक्यात किंवा भागात आहे (उदा. नांदेड, सिडको, भोकर) ते कृपया सांगाल का?"
                if "taluka" in missing_details
                else "तुमच्या समस्येबद्दल थोडी अधिक माहिती किंवा जवळची ओळखू येणारी खूण सांगाल का?"
            )
            return f"मी तुमची अडचण ऐकून घेतली आहे. अचूक मदत पाठवण्यासाठी — {q}", q
        if lang == "hi":
            q = (
                "कृपया बताएं कि यह समस्या किस तालुका या इलाके में है (जैसे नांदेड, सिडको, भोकर)?"
                if "taluka" in missing_details
                else "कृपया समस्या के बारे में थोड़ा और विवरण या पास का कोई स्थान बताएं?"
            )
            return f"आपकी बात समझ आ गई है। सही विभाग तक बात पहुंचाने के लिए — {q}", q
        if lang == "hg":
            q = (
                "Please batayein yeh problem kis taluka ya area mein hai (jaise Nanded, CIDCO, Bhokar)?"
                if "taluka" in missing_details
                else "Please issue ke baare mein thoda aur detail ya paas ka landmark share karein?"
            )
            return f"Aapki baat samajh aa gayi hai. Sahi department tak madad bhejne ke liye — {q}", q
        if lang == "mg":
            q = (
                "Krupaya sanga hi problem konatya taluka kinwa area madhe aahe (udaharanaartha Nanded, CIDCO, Bhokar)?"
                if "taluka" in missing_details
                else "Krupaya ya problem baddal thodi ajun mahiti kinwa javalcha landmark share kara?"
            )
            return f"Tumchi adchan samajli aahe. Yogya vibhagakade madat pathavnyasathi — {q}", q
        q = (
            "Could you share which taluka or area this is in (for example, Nanded, CIDCO, or Bhokar)?"
            if "taluka" in missing_details
            else "Could you share one or two more details or a nearby landmark so our team finds it quickly?"
        )
        return f"Thank you for reaching out. So we send help to the right team — {q}", q

    if is_sensitive:
        if lang == "mr":
            return (
                f"तुम्ही पुढे येऊन माहिती दिल्याबद्दल धन्यवाद. ही अत्यंत संवेदनशील बाब ({sub} — {loc_label}) आहे. "
                "तुमची ओळख पूर्णपणे गोपनीय ठेवली जाईल आणि हे प्रकरण थेट अधिकृत मानवी अधिकाऱ्याकडे पाठवले जाईल. "
                "कृपया खालील तपशील तपासून 'नोंदवा' दाबा.",
                None,
            )
        if lang == "hi":
            return (
                f"साहस दिखाकर यह बात साझा करने के लिए धन्यवाद। यह एक संवेदनशील मामला ({sub} — {loc_label}) है। "
                "आपकी पहचान पूरी तरह गोपनीय रखी जाएगी और इसे सीधे अधिकृत अधिकारी को भेजा जाएगा। "
                "कृपया नीचे विवरण जांचकर सबमिट करें।",
                None,
            )
        if lang == "hg":
            return (
                f"Himmat karke batane ke liye dhanyavaad. Yeh ek sensitive report hai ({sub} — {loc_label}). "
                "Aapki personal identity poori tarah confidential aur masked rahegi aur authorized officer ise directly dekhenge. "
                "Please niche summary check karke Confirm & Submit button dabayein.",
                None,
            )
        if lang == "mg":
            return (
                f"Himmat karun mahiti dilyabaddal dhanyavaad. Hi ek sensitive report aahe ({sub} — {loc_label}). "
                "Tumchi personal identity poornapane confidential ani masked rahil ani authorized officer hyachi thait tapasani kartil. "
                "Krupaya khalil summary check karun Confirm & Submit daba.",
                None,
            )
        return (
            f"Thank you for speaking up. This is a protected report ({sub} — {loc_label}). "
            "Your personal identity will stay strictly confidential and an authorised liaison officer "
            "will review it personally. Please check the summary below and confirm to submit.",
            None,
        )

    if lang == "mr":
        return (
            f"तुमची तक्रार समजली आहे: {loc_label} परिसरातील '{sub}' बाबतची नोंद मी तयार केली आहे. "
            "कृपया खालील तपशील तपासून पहा — सर्व बरोबर असल्यास तक्रार नोंदवा.",
            None,
        )
    if lang == "hi":
        return (
            f"आपकी शिकायत समझ आ गई है: {loc_label} क्षेत्र में '{sub}' के लिए मैंने मसौदा तैयार कर दिया है। "
            "कृपया नीचे दी गई जानकारी जांच लें और सब कुछ सही होने पर दर्ज करें।",
            None,
        )
    if lang == "hg":
        return (
            f"Aapki complaint samajh aa gayi hai: {loc_label} area mein '{sub}' ke liye draft ready hai. "
            "Please niche details check kar lein — sab sahi ho to Confirm & Submit par click karein.",
            None,
        )
    if lang == "mg":
        return (
            f"Tumchi takrar samajli aahe: {loc_label} area madhe '{sub}' sathi draft tayar aahe. "
            "Krupaya khalil details check kara — sarva barobar aslyas Confirm & Submit var click kara.",
            None,
        )
    return (
        f"I've noted your concern about '{sub}' in {loc_label} and prepared the draft below. "
        "Please look it over — if everything looks right, go ahead and confirm to submit it.",
        None,
    )


async def transcribe_audio(
    audio_bytes: bytes,
    filename: str = "recording.webm",
    language_hint: str = "mr",
    language: str | None = None,
) -> dict[str, Any]:
    """Transcribe voice audio via Groq Whisper if configured; otherwise safe browser fallback."""
    effective_lang = (language or language_hint or "mr").strip().lower()
    if effective_lang == "auto":
        effective_lang = "mr"
    elif effective_lang in ("hinglish", "hl"):
        effective_lang = "hg"
    elif effective_lang in ("minglish", "ml"):
        effective_lang = "mg"

    if not settings.GROQ_API_KEY or not audio_bytes:
        return {
            "transcript": "",
            "text": "",
            "fallback": True,
            "language": effective_lang,
            "provider": "browser_fallback",
            "message": "Use live browser microphone or type your message.",
        }

    try:
        from groq import AsyncGroq

        client = AsyncGroq(api_key=settings.GROQ_API_KEY)
        kwargs: dict[str, Any] = {
            "model": settings.GROQ_WHISPER_MODEL,
            "file": (filename or "recording.webm", audio_bytes),
        }
        if effective_lang in ("mr", "hi", "en"):
            kwargs["language"] = effective_lang
        elif effective_lang == "hg":
            kwargs["prompt"] = "Nanded civic grievance in Hinglish (Hindi/Marathi words written in Roman script, e.g. paani nahi aa raha, sadak par khadde hain, bijli ka taar khula hai)."
        elif effective_lang == "mg":
            kwargs["prompt"] = "Nanded civic grievance in Minglish (Marathi+English words written naturally, e.g. pani yet nahi aahe, rastyavar khadde padle aahet, light geli aahe)."

        result = await asyncio.wait_for(
            client.audio.transcriptions.create(**kwargs),
            timeout=15.0,
        )
        transcript = (getattr(result, "text", None) or "").strip()
        if not transcript:
            raise ValueError("Empty transcript returned")
        return {
            "transcript": transcript,
            "text": transcript,
            "fallback": False,
            "language": effective_lang,
            "model": settings.GROQ_WHISPER_MODEL,
            "provider": "groq_whisper",
            "message": "Voice note transcribed cleanly.",
        }
    except Exception as exc:
        logger.warning("Groq Whisper transcription unavailable; returning safe fallback: %s", exc)
        return {
            "transcript": "",
            "text": "",
            "fallback": True,
            "language": effective_lang,
            "provider": "browser_fallback",
            "message": "Use live browser microphone or type your message.",
        }


_NON_PROBLEM_PHRASES: tuple[str, ...] = (
    "good morning", "good afternoon", "good evening", "good night",
    "how are you", "who are you", "what is your name", "what is the time",
    "what is the weather", "tell me a joke", "sing a song", "hello world",
    "mic check", "testing", "test test", "can you hear me", "am i audible",
    "thank you", "thanks a lot", "bye bye", "see you", "never mind",
    "tumhi kase aahat", "kase aahat", "aap kaise ho", "kaise ho", "kya haal hai",
    "mera naam", "mazha naav", "my name is", "today is", "weather today",
    "cricket score", "play music", "open youtube", "call mom",
    "नमस्कार", "नमस्ते", "हॅलो", "हेलो", "कसे आहात", "कैसे हो",
    "धन्यवाद", "ठीक आहे", "ठीक है", "टेस्टिंग", "आवाज येतोय का", "आवाज आ रही है",
)

_PROBLEM_INDICATOR_TERMS: tuple[str, ...] = (
    "problem", "issue", "complaint", "grievance", "broken", "damaged", "leaking",
    "leak", "blocked", "overflow", "dirty", "contaminated", "missing", "delay",
    "pending", "not working", "stopped", "no water", "no light", "dark", "danger",
    "hazard", "unsafe", "repair", "fix", "clean", "threat", "harassment", "abuse",
    "corrupt", "bribe", "noise", "smell", "accident", "injury", "stuck", "closed",
    "help", "urgent", "emergency", "pothole", "garbage", "waste", "drain", "wire",
    "pipe", "water", "road", "electricity", "power", "school", "hospital", "clinic",
    "toilet", "ration", "certificate", "pension", "bus", "canal", "flood", "storm",
    "stray", "cattle", "animal", "park", "footpath", "streetlight", "panchayat",
    "land", "mutation", "police", "safety", "child", "women", "medical", "doctor",
    "khadde", "khadda", "paani", "pani", "gatar", "nali", "nala", "kachra", "taar",
    "bijli", "sadak", "rasta", "tutla", "tutli", "phoot", "kharab", "band", "nahi",
    "nahin", "dya", "takrar", "shikayat", "adchan", "samasya", "dhoka", "khatra",
    "ganda", "baas", "vas", "tras", "rashan", "shalar", "dakhla", "satbara",
    "खड्डे", "खड्डा", "रस्ता", "फुटली", "फुटला", "गळती", "लीक", "पाणी", "दूषित",
    "गढूळ", "गटार", "तुंबले", "कचरा", "पथदिवे", "उघडी तार", "वीज", "शॉक",
    "धोका", "शौचालय", "दाखला", "सातबारा", "ग्रामपंचायत", "उद्यान", "छेडछाड",
    "बाल", "पेन्शन", "शाळा", "बस", "शेतकरी", "कालवा", "रेशन", "धमकी", "पूर",
    "खराब", "बंद", "त्रास", "तक्रार", "समस्या", "अडचण", "मदत", "गंदा", "पानी",
    "गड्ढे", "सड़क", "नाली", "कूड़ा", "बिजली", "करंट", "खतरा", "शिकायत", "राशन",
)


def _strip_leading_greetings(segment: str) -> str:
    cleaned = segment.strip()
    cleaned = re.sub(
        r"^(?:(?:hello|hi|hey|ok|okay|so|um+|uh+|well|sir|madam|namaskar|namaste|suno|aaj|actually|basically|bhai|dada|tai|नमस्कार|नमस्ते|हॅलो|हेलो|अरे|ऐका|सुनो|बघा|देखो|सर|मॅडम|हाँ|हो|जी)[\s,!.:;-]+)+",
        "",
        cleaned,
        flags=re.IGNORECASE,
    ).strip()
    return cleaned


def _segment_has_problem_signal(seg: str) -> bool:
    low = seg.lower().strip()
    if len(re.findall(r"\w+", low, flags=re.UNICODE)) < 2:
        return False
    if low in _NON_PROBLEM_PHRASES:
        return False
    # Check category keywords first (strongest civic problem signal)
    for rules in _CATEGORY_KEYWORDS.values():
        if any(kw in low for kw, _ in rules):
            return True
    # Check general civic/problem indicators
    if any(tok in low for tok in _PROBLEM_INDICATOR_TERMS):
        return True
    return False


def extract_problem_only_text(text: str) -> tuple[str, list[str], bool]:
    """Filter greetings, filler, and non-problem chatter; return (problem_text, kept_clauses, is_relevant)."""
    raw = (text or "").strip()
    if not raw:
        return "", [], False

    # Split on sentence boundaries and natural spoken separators
    parts = [
        p.strip()
        for p in re.split(r"(?:[.!?।;\n]+|\b(?:also|and also|ani|aur|तसेच|आणि|और|तथा)\s+(?=(?:my|our|the|there|in|at|near|here|water|road|pipe|drain|garbage|street|light|wire|power|bus|school|ration|no|not|broken|dirty|खड्डे|पाणी|पानी|रस्ता|सड़क|गटार|नाली|कचरा|वीज|बिजली)))", raw, flags=re.IGNORECASE)
        if p and p.strip()
    ]
    kept: list[str] = []
    seen_norm: set[str] = set()
    for part in parts:
        trimmed = _strip_leading_greetings(part)
        if not trimmed:
            continue
        low = trimmed.lower()
        # Drop pure small-talk/non-problem phrases unless they also contain a concrete problem keyword
        is_pure_chatter = any(p in low for p in _NON_PROBLEM_PHRASES) and not _segment_has_problem_signal(
            re.sub("|".join(re.escape(p) for p in _NON_PROBLEM_PHRASES), "", low).strip()
        )
        if is_pure_chatter:
            continue
        if _segment_has_problem_signal(trimmed):
            norm = re.sub(r"\s+", " ", low).strip(" .,!?;:")
            if norm and norm not in seen_norm:
                seen_norm.add(norm)
                kept.append(trimmed.strip(" ,;"))

    if not kept:
        # Check if the whole text itself had a strong keyword after removing greetings
        whole = _strip_leading_greetings(raw)
        if _segment_has_problem_signal(whole):
            return whole, [whole], True
        return "", [], False

    return ". ".join(kept), kept, True


def _build_editable_summary(
    matched_cat: Category | None,
    taluka: str,
    locality: str,
    problem_text: str,
    urgency: str,
) -> str:
    loc_label = f"{locality}, {taluka}" if locality else taluka
    sub = matched_cat.subcategory if matched_cat else "Civic issue"
    snippet = re.sub(r"\s+", " ", (problem_text or "").strip())
    if len(snippet) > 180:
        snippet = snippet[:177].rstrip() + "..."
    parts = [f"{sub} reported in {loc_label}."]
    if snippet and snippet.lower() not in parts[0].lower():
        parts.append(f"Details: {snippet}")
    if urgency in ("HIGH", "CRITICAL"):
        parts.append(f"Urgency: {urgency}.")
    return " ".join(parts)


async def build_conversational_draft(
    text: str,
    language: str = "en",
    taluka_hint: str | None = None,
    locality_hint: str | None = None,
    conversation_history: list[dict[str, Any]] | None = None,
    categories: list[Category] | None = None,
    *,
    taluka: str | None = None,
    locality: str | None = None,
    history: list[dict[str, Any]] | None = None,
    department_id: str | None = None,
) -> dict[str, Any]:
    """Turn messy Marathi/Hindi/Hinglish/Minglish/English citizen input into a single problem-only editable draft."""
    sanitized_text, prompt_flags = _run_prompt_guard_safe(text)
    cat_list = list(categories) if categories else _load_categories_fallback()
    cat_by_id = {c.category_id: c for c in cat_list}
    req_dept_id = (department_id or "").strip().upper() or None
    dept_cat_list = (
        [c for c in cat_list if (c.responsible_department_id or "").upper() == req_dept_id]
        if req_dept_id
        else []
    )
    active_cat_pool = dept_cat_list if dept_cat_list else cat_list

    eff_taluka_hint = (taluka_hint or taluka or "").strip() or None
    eff_locality_hint = (locality_hint or locality or "").strip() or None
    eff_history = conversation_history if conversation_history is not None else (history or [])

    prior_user_texts = [
        str(turn.get("text") or turn.get("content") or "").strip()
        for turn in eff_history
        if isinstance(turn, dict) and str(turn.get("role", "user")).lower() in ("user", "citizen")
    ]
    # Keep only problem-relevant clauses from the entire talk (current message + prior turns)
    cur_problem_text, cur_clauses, cur_relevant = extract_problem_only_text(sanitized_text)
    raw_combined = " ".join(p for p in [*prior_user_texts[-6:], sanitized_text] if p).strip()
    filtered_problem_text, kept_clauses, any_relevant = extract_problem_only_text(raw_combined)

    # Also allow location-only follow-up if the user already shared a problem earlier in the same talk
    detected_lang = detect_language(filtered_problem_text or raw_combined, hint=language)
    resolved_taluka, resolved_locality, taluka_found = extract_location(
        raw_combined,
        taluka_hint=eff_taluka_hint,
        locality_hint=eff_locality_hint,
    )
    has_prior_problem = bool(prior_user_texts and any_relevant)
    is_location_followup = bool(has_prior_problem and not cur_relevant and (taluka_found or bool(resolved_locality)))

    # When a citizen already clicked a specific department card, accept short problem + area phrases directly
    if req_dept_id and not any_relevant and len(re.findall(r"\w+", raw_combined, flags=re.UNICODE)) >= 2:
        if raw_combined.lower() not in {"hi", "hello", "hey", "namaste", "namaskar", "ok", "thanks"}:
            any_relevant = True
            cur_relevant = True
            filtered_problem_text = sanitized_text or raw_combined

    if not any_relevant and not cur_relevant and not is_location_followup:
        # Pure greetings / small talk / off-topic chatter: do NOT create or pollute a ticket draft
        off_topic_replies = {
            "mr": "मी फक्त तुमच्या नागरी किंवा वैयक्तिक तक्रारींची नोंद घेतो (उदा. रस्ते, पाणी, कचरा, वीज, गटार, शाळा, रेशन). कृपया फक्त तुमची समस्या बोला किंवा लिहा.",
            "hi": "मैं केवल आपकी नागरिक या व्यक्तिगत शिकायत से जुड़ी समस्याएं दर्ज करता हूँ (जैसे सड़क, पानी, कचरा, बिजली, नाली, स्कूल, राशन)। कृपया केवल अपनी समस्या बोलें या लिखें।",
            "hg": "Main sirf aapki civic ya personal grievance problem hi draft mein leta hoon (jaise paani, sadak, kachra, bijli, gatar, school, ration). Please sirf apni problem bolein ya likhein.",
            "mg": "Mi fakt tumchi civic kinwa personal grievance problem ch draft madhe gheto (ud. pani, rasta, kachra, vij, gatar, shala, ration). Krupaya fakt tumchi problem bola kinwa liha.",
            "en": "I only capture details related to your grievance or civic problem (such as roads, water, drainage, garbage, electricity, school, health, or safety). Please share only your problem so I can prepare your editable draft.",
        }
        reply = off_topic_replies.get(detected_lang, off_topic_replies["en"])
        return {
            "assistant_reply": reply,
            "follow_up_question": reply,
            "needs_clarification": True,
            "ready_for_confirmation": False,
            "problem_relevant": False,
            "filtered_problem_text": "",
            "editable_summary": "",
            "missing_details": ["description_detail"],
            "detected_language": detected_lang,
            "translated_english_text": "",
            "ai_summary": "",
            "ai_label": "Only Grievance Problems Accepted",
            "category_id": None,
            "category": None,
            "subcategory": None,
            "responsible_department_id": None,
            "responsible_department": None,
            "broad_location_taluka": resolved_taluka,
            "broad_location_locality": resolved_locality,
            "taluka": resolved_taluka,
            "locality": resolved_locality,
            "urgency": "PENDING",
            "priority": "MEDIUM",
            "sentiment": "Neutral",
            "confidence": 0.0,
            "ai_confidence": 0.0,
            "sensitive": False,
            "identity_hiding": False,
            "prompt_flags": prompt_flags,
            "model_used": "problem-relevance-filter-v1",
            "draft": {"complaint_text": "", "problem_relevant": False},
        }

    combined_text = filtered_problem_text or raw_combined
    scrubbed_for_llm = _scrub_for_llm(combined_text)
    llm_data = await _try_gemini_extraction(scrubbed_for_llm, detected_lang, active_cat_pool)
    if llm_data is None:
        llm_data = await _try_groq_extraction(scrubbed_for_llm, detected_lang, active_cat_pool)

    off_cat, off_conf, off_sentiment, off_eng = _offline_classify(combined_text, active_cat_pool)
    safety_cat, safety_conf, _, _ = _offline_classify(combined_text, cat_list)

    if llm_data is not None:
        llm_cid = str(llm_data.get("category_id") or "").strip().upper()
        matched_cat = cat_by_id.get(llm_cid) or off_cat
        if dept_cat_list and matched_cat and matched_cat.responsible_department_id != req_dept_id and not matched_cat.sensitive:
            matched_cat = off_cat if (off_cat and off_cat.responsible_department_id == req_dept_id) else dept_cat_list[0]
        if safety_cat and safety_cat.sensitive and safety_conf >= 0.80 and (not matched_cat or not matched_cat.sensitive):
            matched_cat = safety_cat
            confidence = max(safety_conf, 0.86)
        elif off_cat and off_cat.sensitive and off_conf >= 0.80 and (not matched_cat or not matched_cat.sensitive):
            matched_cat = off_cat
            confidence = max(off_conf, 0.86)
        else:
            try:
                confidence = round(max(0.0, min(1.0, float(llm_data.get("confidence", off_conf)))), 4)
            except (TypeError, ValueError):
                confidence = off_conf

        llm_taluka = str(llm_data.get("taluka") or "").strip()
        if not taluka_found and llm_taluka:
            for canon_t in TALUKA_ALIASES:
                if canon_t.lower() == llm_taluka.lower():
                    resolved_taluka = canon_t
                    taluka_found = True
                    break
        if not resolved_locality and str(llm_data.get("locality") or "").strip():
            resolved_locality = str(llm_data.get("locality")).strip()

        llm_filtered = str(llm_data.get("filtered_problem_text") or "").strip()
        if llm_filtered:
            filtered_problem_text = llm_filtered
        translated_en = str(llm_data.get("translated_english_text") or "").strip() or off_eng
        sentiment = str(llm_data.get("sentiment") or off_sentiment).strip() or off_sentiment
        urgency = str(llm_data.get("urgency") or (matched_cat.default_priority if matched_cat else "MEDIUM")).upper()
        editable_summary = (
            str(llm_data.get("editable_summary") or llm_data.get("ai_summary") or "").strip()
            or _build_editable_summary(matched_cat, resolved_taluka, resolved_locality, filtered_problem_text, urgency)
        )
        editable_summary = re.sub(r"^AI-Generated\s*[•:-]*\s*Unverified:\s*", "", editable_summary, flags=re.IGNORECASE).strip()
        raw_summary = editable_summary
        model_used = str(llm_data.get("_model_used") or "gemini-groq-hybrid")
        llm_reply = str(llm_data.get("assistant_reply") or "").strip()
    else:
        matched_cat = off_cat
        if safety_cat and safety_cat.sensitive and safety_conf >= 0.80 and (not matched_cat or not matched_cat.sensitive):
            matched_cat = safety_cat
        elif req_dept_id and dept_cat_list and (not matched_cat or matched_cat.responsible_department_id != req_dept_id):
            matched_cat = dept_cat_list[0]
        confidence = max(off_conf, 0.82) if (req_dept_id and matched_cat) else off_conf
        sentiment = off_sentiment
        translated_en = (
            filtered_problem_text
            if detected_lang == "en" and filtered_problem_text.isascii()
            else f"{off_eng} ({resolved_locality or resolved_taluka}): {scrubbed_for_llm[:140]}"
        )
        urgency = matched_cat.default_priority if matched_cat else "MEDIUM"
        if any(kw in combined_text.lower() for kw in _URGENCY_CRITICAL_KW):
            urgency = "CRITICAL"
        editable_summary = _build_editable_summary(
            matched_cat, resolved_taluka, resolved_locality, filtered_problem_text, urgency
        )
        raw_summary = editable_summary
        model_used = "multilingual-civic-fallback-v1"
        llm_reply = ""

    word_count = len(re.findall(r"\w+", combined_text, flags=re.UNICODE))
    missing_details: list[str] = []
    if not taluka_found:
        missing_details.append("taluka")
    if word_count < 3:
        missing_details.append("description_detail")

    needs_clarification = (word_count < 3) or (not taluka_found and confidence < 0.78)
    ready_for_confirmation = not needs_clarification

    fallback_reply, follow_up_question = _compose_human_reply(
        detected_lang,
        matched_cat,
        resolved_taluka,
        resolved_locality,
        missing_details,
        ready_for_confirmation,
    )
    assistant_reply = llm_reply if (llm_reply and ready_for_confirmation) else fallback_reply

    if not raw_summary.startswith("AI-Generated • Unverified"):
        ai_summary = f"AI-Generated • Unverified: {raw_summary}"
    else:
        ai_summary = raw_summary

    # Source of Truth: sensitive & identity_hiding MUST come strictly from Category Master
    is_sensitive = bool(matched_cat.sensitive) if matched_cat else False
    is_identity_hiding = bool(matched_cat.identity_hiding) if matched_cat else False
    resolved_dept_id = (
        matched_cat.responsible_department_id
        if (matched_cat and (not req_dept_id or is_sensitive or matched_cat.responsible_department_id == req_dept_id))
        else (req_dept_id or (matched_cat.responsible_department_id if matched_cat else "D020"))
    )
    resolved_dept_name = (
        matched_cat.responsible_department
        if (matched_cat and matched_cat.responsible_department_id == resolved_dept_id)
        else (matched_cat.responsible_department if (matched_cat and not req_dept_id) else "Selected Department")
    )

    draft_payload = {
        "complaint_text": filtered_problem_text or sanitized_text,
        "problem_relevant": True,
        "filtered_clauses": kept_clauses,
        "detected_language": detected_lang,
        "translated_english_text": translated_en,
        "category_id": (matched_cat.category_id if (matched_cat and (not req_dept_id or is_sensitive or matched_cat.responsible_department_id == req_dept_id)) else None),
        "category": matched_cat.category if matched_cat else "Selected Department Issue",
        "subcategory": matched_cat.subcategory if matched_cat else "Department Grievance",
        "responsible_department_id": resolved_dept_id,
        "responsible_department": resolved_dept_name,
        "selected_department_id": req_dept_id,
        "broad_location_taluka": resolved_taluka,
        "broad_location_locality": resolved_locality,
        "urgency": urgency,
        "priority": urgency,
        "sla_days": matched_cat.sla_days if matched_cat else 5,
        "sensitive": is_sensitive,
        "identity_hiding": is_identity_hiding,
        "ai_confidence": confidence,
        "ai_summary": ai_summary,
        "editable_summary": editable_summary,
        "sentiment": sentiment,
    }

    return {
        "assistant_reply": assistant_reply,
        "follow_up_question": follow_up_question,
        "needs_clarification": needs_clarification,
        "ready_for_confirmation": ready_for_confirmation,
        "problem_relevant": True,
        "filtered_problem_text": filtered_problem_text,
        "editable_summary": editable_summary,
        "missing_details": missing_details,
        "detected_language": detected_lang,
        "translated_english_text": translated_en,
        "ai_summary": ai_summary,
        "ai_label": "AI-Generated • Unverified",
        "category_id": draft_payload["category_id"],
        "category": draft_payload["category"],
        "subcategory": draft_payload["subcategory"],
        "responsible_department_id": draft_payload["responsible_department_id"],
        "responsible_department": draft_payload["responsible_department"],
        "broad_location_taluka": resolved_taluka,
        "broad_location_locality": resolved_locality,
        "taluka": resolved_taluka,
        "locality": resolved_locality,
        "urgency": urgency,
        "priority": urgency,
        "sentiment": sentiment,
        "confidence": confidence,
        "ai_confidence": confidence,
        "sensitive": is_sensitive,
        "identity_hiding": is_identity_hiding,
        "prompt_flags": prompt_flags,
        "model_used": model_used,
        "draft": draft_payload,
    }
