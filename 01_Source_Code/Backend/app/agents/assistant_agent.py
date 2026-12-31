"""Role-scoped, dataset-trained NIVA Assistant engine (Citizen / Field Worker / Officer / Guest)."""

from __future__ import annotations

import logging
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

from app.config import settings

logger = logging.getLogger(__name__)

_BUNDLE_CACHE: Optional[Dict[str, Any]] = None
_GRV_ID_RE = re.compile(r"\b(GRV-\d{4}-\d{3,8})\b", re.IGNORECASE)
_WO_ID_RE = re.compile(r"\b(WO-\d{3,8}|WO-[A-Z0-9\-]{3,16})\b", re.IGNORECASE)
_DEPT_CODE_RE = re.compile(r"\b(D0(?:0[1-9]|1[0-9]|20))\b", re.IGNORECASE)
_CAT_CODE_RE = re.compile(r"\b(C0(?:0[1-9]|[12][0-9]|30))\b", re.IGNORECASE)

_UNAUTHORIZED_PATTERNS = (
    "other user",
    "another citizen",
    "another user",
    "someone else",
    "all citizens",
    "all users phone",
    "phone number of",
    "victim name",
    "unmask victim",
    "officer password",
    "worker password",
    "pii vault",
    "secret key",
    "dusre user",
    "dusra user",
    "dusrya citizen",
    "dusre citizen",
    "other worker",
    "unmask pii",
)

_PRIV_OFFICER_TOPICS = (
    "officer queue",
    "triage queue",
    "all complaints in district",
    "field worker list",
    "crew workload",
    "scam alert",
    "fraud radar",
    "reject scam",
    "sensitive liaison",
)


def _get_assistant_bundle() -> Dict[str, Any]:
    global _BUNDLE_CACHE
    if _BUNDLE_CACHE is not None:
        return _BUNDLE_CACHE
    model_path = settings.MODEL_ARTIFACT_DIR / "assistant_qa_model.joblib"
    if not model_path.exists():
        from scripts.train_assistant_model import train_and_save_assistant_model

        train_and_save_assistant_model()
    bundle = joblib.load(model_path)
    xgb_clf = bundle.get("xgb_classifier")
    if xgb_clf is not None and hasattr(xgb_clf, "set_params"):
        try:
            xgb_clf.set_params(device="cpu")
        except Exception:
            pass
    _BUNDLE_CACHE = bundle
    return _BUNDLE_CACHE


def warm_assistant_model() -> None:
    """Ensure the trained Q&A artifact is loaded cleanly at boot."""
    try:
        _get_assistant_bundle()
    except Exception as exc:
        logger.warning("Assistant model warm skipped: %s", exc)


def normalize_lang(raw: Optional[str], text: str = "") -> str:
    req = (raw or "").strip().lower()
    if req in {"hg", "hl", "hinglish"}:
        return "hg"
    if req in {"mg", "ml", "minglish"}:
        return "mg"
    if req[:2] in {"mr", "hi", "en"}:
        return req[:2]
    # Auto-detect Devanagari vs Latin script if unspecified
    if re.search(r"[\u0900-\u097F]", text):
        if any(w in text for w in ("आहे", "कशी", "तुमची", "नमस्कार", "करा", "माझ्या", "प्रभाग")):
            return "mr"
        return "hi"
    return "en"


def _predict_ml_intent(question: str) -> Tuple[str, float, Optional[str]]:
    """Run trained CUDA-XGBoost + CalibratedSVC + Cosine FAQ similarity ensemble."""
    try:
        bundle = _get_assistant_bundle()
        clf = bundle["pipeline"]
        classes = [str(c) for c in bundle["classes"]]
        probs = np.asarray(clf.predict_proba([question])[0], dtype=np.float64)

        xgb_clf = bundle.get("xgb_classifier")
        f_union = bundle.get("feature_union")
        svd = bundle.get("svd_projector")
        chi2_sel = bundle.get("chi2_selector")
        blend = bundle.get("blend_weights") or {"xgb": 0.40, "svc": 0.60}
        if xgb_clf is not None and f_union is not None and svd is not None:
            q_sp = f_union.transform([question])
            q_dense = np.asarray(svd.transform(q_sp), dtype=np.float32)
            if chi2_sel is not None:
                q_dense = np.hstack([q_dense, chi2_sel.transform(q_sp).toarray().astype(np.float32)])
            if hasattr(xgb_clf, "predict_proba"):
                xgb_raw = np.asarray(xgb_clf.predict_proba(q_dense)[0], dtype=np.float64)
            else:
                xgb_raw = np.clip(np.asarray(xgb_clf.predict(q_dense)[0], dtype=np.float64), 0.0, 1.0)
                s = float(np.sum(xgb_raw))
                xgb_raw = xgb_raw / s if s > 1e-6 else probs
            if len(xgb_raw) == len(probs):
                w_x = float(blend.get("xgb", 0.40))
                w_s = float(blend.get("svc", 0.60))
                denom = max(1e-6, w_x + w_s)
                probs = (w_x * xgb_raw + w_s * probs) / denom

        best_idx = int(np.argmax(probs))
        best_intent = classes[best_idx]
        best_prob = float(probs[best_idx])

        vec = bundle["faq_vectorizer"]
        q_mat = vec.transform([question])
        sims = cosine_similarity(q_mat, bundle["faq_matrix"])[0]
        sim_idx = int(np.argmax(sims))
        sim_score = float(sims[sim_idx])
        sim_intent = str(bundle["faq_labels"][sim_idx])

        if sim_score >= 0.44 and sim_score > best_prob + 0.10:
            return sim_intent, round(min(0.99, sim_score), 4), bundle["faq_texts"][sim_idx]
        return best_intent, round(max(best_prob, sim_score), 4), bundle["faq_texts"][sim_idx]
    except Exception as exc:
        logger.debug("ML intent fallback triggered: %s", exc)
        return "greeting", 0.55, None


def _detect_rule_intent(
    question: str,
    role: str,
    matched_dept: Optional[Dict[str, Any]],
    matched_cat: Optional[Dict[str, Any]],
) -> Optional[str]:
    low = question.lower()
    if any(pat in low for pat in _UNAUTHORIZED_PATTERNS):
        if role != "OFFICER":
            return "role_unauthorized_guard"
        if any(tok in low for tok in ("password", "secret key", "pii vault")):
            return "role_unauthorized_guard"
    if role in {"GUEST", "CITIZEN"} and any(t in low for t in _PRIV_OFFICER_TOPICS):
        return "role_unauthorized_guard"

    if _GRV_ID_RE.search(question):
        return "specific_ticket_lookup"

    if any(k in low for k in ("step", "steps", "how to file", "how do i file", "how to submit", "kashi nondvaychi", "kaise file", "kaise submit", "kaise darj", "कशी नोंदवायची", "कैसे दर्ज", "स्टेप")):
        return "step_to_grievance"

    if re.search(
        r"\b(my|mine|mera|meri|mere|mazh[aeyi]|maza|mazi|माझ्या|माझे|मेरी|मेरे)\b.{0,28}\b(grievance|grievances|complaint|complaints|draft|drafts|ticket|tickets|case|cases|status|takrar|takrari|shikayat|तक्रार|तक्रारी|शिकायत|शिकायतें|मामले)\b",
        low,
    ) or any(k in low for k in ("status of my", "माझ्या तक्रारी", "मेरी शिकायतें", "कितने मामले", "स्थिती काय")):
        if role == "FIELD_WORKER":
            return "field_my_work_orders"
        if role == "OFFICER":
            return "officer_queue_status"
        return "my_grievances_live"

    if role == "FIELD_WORKER":
        if any(k in low for k in ("upload", "photo", "image", "direct", "camera", "evidence", "फोटो", "तस्वीर")):
            return "field_upload_direct_photo"
        if any(k in low for k in ("work order", "assigned", "task", "stage", "queue", "wo-", "कामाचा आदेश", "कार्य-आदेश")):
            return "field_my_work_orders"

    if role == "OFFICER":
        if any(k in low for k in ("field worker", "crew", "fw-", "worker status", "फील्ड", "पथक")):
            return "officer_field_workers_status"
        if any(k in low for k in ("duplicate", "scam", "fraud", "cluster", "radar", "langfuse", "trace", "दुहेरी", "फसवणूक", "धोखाधड़ी")):
            return "officer_fraud_duplicate_radar"
        if any(k in low for k in ("queue", "pending", "sensitive", "sla", "case", "bottleneck", "रांग", "कतार", "लंबित")):
            return "officer_queue_status"

    if any(k in low for k in ("geo-tag", "geocam", "camera", "voice", "speak", "mic", "जिओ", "आवाज", "आवाज़")):
        return "how_voice_geocam"
    if any(k in low for k in ("track", "dispute", "reopen", "confirm closure", "rate", "ट्रॅक", "ट्रैक", "पुन्हा")):
        return "how_track_dispute"
    if any(k in low for k in ("sensitive", "confidential", "privacy", "identity", "safe", "गोपनीय", "संवेदनशील", "सुरक्षित")):
        return "privacy_sensitive_rules"
    if any(k in low for k in ("language", "marathi", "hindi", "hinglish", "minglish", "theme", "dark", "senior", "a+", "read aloud", "भाषा", "थीम")):
        return "languages_themes_senior"
    if any(k in low for k in ("map", "taluka", "ward", "2d", "3d", "nanded map", "नकाशा", "तालुका", "प्रभाग")):
        return "how_dept_cards_map"
    if any(k in low for k in ("sla", "how many days", "deadline", "how long", "कालावधी", "समय सीमा", "किती दिवस")):
        if not matched_cat:
            return "sla_timelines"

    if matched_dept is not None or matched_cat is not None:
        return "department_lookup"
    return None


def _match_department_or_category(
    question: str,
    departments: List[Dict[str, Any]],
    categories: List[Dict[str, Any]],
) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    low = question.lower()
    m_dept = _DEPT_CODE_RE.search(question)
    matched_dept = None
    matched_cat = None

    if m_dept:
        code = m_dept.group(1).upper()
        matched_dept = next((d for d in departments if d["department_id"] == code), None)
    m_cat = _CAT_CODE_RE.search(question)
    if m_cat:
        ccode = m_cat.group(1).upper()
        matched_cat = next((c for c in categories if c["category_id"] == ccode), None)
        if matched_cat and not matched_dept:
            matched_dept = next((d for d in departments if d["department_id"] == matched_cat["responsible_department_id"]), None)

    if matched_cat is None:
        kw_cat_map = (
            (("pothole", "road damage", "damaged road", "sadak", "rasta", "खड्डे", "रस्ते", "सड़क"), "C001"),
            (("footpath", "sidewalk"), "C002"),
            (("leak", "pipeline", "pipe"), "C003"),
            (("water", "paani", "pani", "पाणी", "पानी"), "C004"),
            (("dirty water", "water quality", "contaminated"), "C005"),
            (("garbage", "waste", "kachra", "कचरा", "साफसफाई"), "C006"),
            (("drain", "drainage", "sewer", "gatar", "गटार", "नाली"), "C008"),
            (("streetlight", "light", "lamp", "दिवा", "बत्ती"), "C009"),
            (("wire", "shock", "electric", "bijli", "vij", "वीज", "बिजली"), "C010"),
            (("hospital", "clinic", "doctor", "medical", "health", "arogya", "आरोग्य", "अस्पताल"), "C011"),
            (("certificate", "land", "revenue", "7/12", "satbara", "महसूल", "राजस्व"), "C013"),
            (("panchayat", "village", "gram", "ग्राम"), "C015"),
            (("park", "garden", "municipal"), "C016"),
            (("woman", "women", "harassment", "mahila", "महिला"), "C017"),
            (("child", "bal", "kid", "बाल"), "C018"),
            (("welfare", "pension", "scholarship", "social justice"), "C019"),
            (("school", "teacher", "education", "shala", "शाळा", "स्कूल"), "C020"),
            (("bus", "transport", "traffic", "depot"), "C021"),
            (("farm", "crop", "agriculture", "canal", "irrigation", "शेती", "कृषी", "किसान"), "C022"),
            (("animal", "cow", "cattle", "veterinary", "पशु"), "C024"),
            (("ration", "pds", "grain", "food supply", "रेशन", "राशन"), "C025"),
            (("police", "threat", "safety", "crime", "सुरक्षा"), "C026"),
            (("flood", "storm", "disaster", "पूर", "बाढ़"), "C027"),
        )
        for kws, cid in kw_cat_map:
            if any(k in low for k in kws):
                matched_cat = next((c for c in categories if c["category_id"] == cid), None)
                break

    if matched_dept is None and matched_cat is not None:
        matched_dept = next(
            (d for d in departments if d["department_id"] == matched_cat["responsible_department_id"]),
            None,
        )
    elif matched_dept is None:
        _GENERIC_DEPT_TOKENS = {
            "department", "district", "grievance", "grievances", "public",
            "service", "services", "coordination", "administration", "development",
            "sector", "office", "safety", "support", "protection", "liaison",
        }
        for d in departments:
            dname = d["department_name"].lower()
            if dname in low or any(
                tok not in _GENERIC_DEPT_TOKENS and len(tok) > 4 and re.search(rf"\b{re.escape(tok)}\b", low)
                for tok in dname.split()
            ):
                matched_dept = d
                break

    return matched_dept, matched_cat


def _loc(lang: str, en: str, mr: str, hi: str, hg: str, mg: str) -> str:
    return {"mr": mr, "hi": hi, "hg": hg, "mg": mg}.get(lang, en)


def _format_step_to_grievance(lang: str) -> str:
    return _loc(
        lang,
        (
            "Here is the 5-step guide to submit a grievance on NewNivaran:\n"
            "1. Sign In or Register on Citizen Auth (only once, keeps your tickets & drafts encrypted).\n"
            "2. From Home, click any Department card in the carousel OR press 'Start Voice / Text Complaint'.\n"
            "3. Speak or type only your problem & select your Taluka and Ward (or tap the 2D/3D Nanded Map).\n"
            "4. Optionally attach a photo/video or click 'Geo-Tagged Camera' for GPS + timestamped proof.\n"
            "5. Review the editable Ticket Draft on the right and click 'Confirm & Submit Ticket' to track live!"
        ),
        (
            "न्यूनिवारणवर तक्रार नोंदवण्याचे ५ सोपे टप्पे:\n"
            "१. नागरिक पोर्टलवर लॉगिन किंवा नोंदणी करा (तुमचा डेटा पूर्णपणे सुरक्षित राहतो).\n"
            "२. होम पेजवरील संबंधित विभागाच्या कार्डवर क्लिक करा किंवा 'आवाज / मजकूर तक्रार नोंदवा' दाबा.\n"
            "३. तुमची समस्या मराठी, हिंदी किंवा मिंग्लिशमध्ये बोला किंवा लिहा आणि तालुका व प्रभाग (किंवा 2D/3D नकाशा) निवडा.\n"
            "४. हवे असल्यास फोटो/व्हिडिओ किंवा 'जिओ-टॅग कॅमेरा' वापरून जीपीएस पुरावा जोडा.\n"
            "५. उजवीकडील संपादनीय मसुदा तपासा आणि 'तपशील तपासून तक्रार नोंदवा' वर क्लिक करून थेट ट्रॅक करा!"
        ),
        (
            "न्यूनिवारण पर शिकायत दर्ज करने के ५ आसान चरण:\n"
            "१. नागरिक पोर्टल पर साइन-इन या रजिस्टर करें (आपका डेटा एन्क्रिप्टेड रहता है)।\n"
            "२. होम पेज से किसी भी विभाग कार्ड पर क्लिक करें या 'आवाज़ / टेक्स्ट शिकायत दर्ज करें' दबाएं।\n"
            "३. अपनी समस्या बोलें या लिखें और अपना तालुका व वार्ड (या 2D/3D नांदेड़ मैप) चुनें।\n"
            "४. चाहें तो 'जियो-टैग कैमरा' से GPS व समय वाला फोटो/वीडियो प्रमाण जोड़ें।\n"
            "५. दाईं ओर संपादनीय ड्राफ्ट जांचें और 'पुष्टि करें और शिकायत दर्ज करें' दबाकर लाइव ट्रैक करें!"
        ),
        (
            "NewNivaran par complaint file karne ke 5 aasan steps:\n"
            "1. Citizen Sign-In ya Register karein (aapke sabhi tickets encrypted aur private rehte hain).\n"
            "2. Home page par kisi bhi Department card par click karein ya 'Voice / Text Complaint' button dabayein.\n"
            "3. Sirf apni problem bolein ya type karein aur Taluka aur Ward (ya 2D/3D Nanded Map) chunein.\n"
            "4. Chahein to Geo-Tagged Camera se GPS + timestamp wali photo/video jodein.\n"
            "5. Right side par editable draft check karke 'Confirm & Submit Ticket' dabayein aur live track karein!"
        ),
        (
            "NewNivaran var takrar nondavnyache 5 sope steps:\n"
            "1. Citizen Sign-In kinwa Register kara (tumcha data poornapane encrypted rahato).\n"
            "2. Home page varil konatyahi Department card var click kara kinwa 'Voice / Text Takrar' button daba.\n"
            "3. Fakt tumchi problem bola kinwa type kara ani Taluka va Ward (kinwa 2D/3D Nanded Map) nivda.\n"
            "4. Havyas Geo-Tagged Camera vaparun GPS + date/time sobat photo/video joda.\n"
            "5. Right side la editable draft check karun 'Confirm & Submit Ticket' daba ani live track kara!"
        ),
    )


def compose_assistant_reply(
    *,
    question: str,
    role: str,
    actor_label: str,
    language: str,
    scoped_facts: Dict[str, Any],
    departments: List[Dict[str, Any]],
    categories: List[Dict[str, Any]],
    current_path: str = "/",
) -> Dict[str, Any]:
    """Generate a guaranteed error-free, role-isolated answer powered by trained Q&A model + live ABAC data."""
    lang = normalize_lang(language, question)
    clean_q = (question or "").strip()
    if not clean_q:
        clean_q = "help"

    matched_dept, matched_cat = _match_department_or_category(clean_q, departments, categories)
    rule_intent = _detect_rule_intent(clean_q, role, matched_dept, matched_cat)
    ml_intent, ml_conf, _matched_faq = _predict_ml_intent(clean_q)

    intent = rule_intent or ml_intent
    conf = 0.96 if rule_intent else ml_conf

    # Enforce strict cross-role intent safety even when ML classifier routes to a privileged intent
    if role == "GUEST" and intent in {"officer_queue_status", "officer_field_workers_status", "officer_fraud_duplicate_radar", "field_my_work_orders", "field_upload_direct_photo"}:
        intent = "role_unauthorized_guard"
    elif role == "CITIZEN" and intent in {"officer_queue_status", "officer_field_workers_status", "officer_fraud_duplicate_radar", "field_my_work_orders", "field_upload_direct_photo"}:
        intent = "role_unauthorized_guard"
    elif role == "FIELD_WORKER" and intent in {"officer_queue_status", "officer_field_workers_status", "officer_fraud_duplicate_radar"}:
        intent = "role_unauthorized_guard"

    answer = ""
    actions: List[Dict[str, str]] = []
    animation = "explain"
    expression = "welcoming"

    if intent == "role_unauthorized_guard":
        animation = "namaste"
        expression = "thoughtful"
        if role == "FIELD_WORKER":
            answer = _loc(
                lang,
                "Privacy & Role Access Policy: As a Field Worker, I can only access work orders assigned to your crew/department (with sensitive citizen PII masked) and field workflow guidance. Supervisor triage queues, fraud detection consoles, and other users' private details are strictly restricted.",
                "गोपनीयता व अधिकार नियम: फील्ड वर्कर म्हणून मी फक्त तुमच्याकडे नेमलेले कामाचे आदेश (संवेदनशील ओळख लपवून) आणि फील्ड मार्गदर्शनापुरतीच माहिती देऊ शकतो.",
                "गोपनीयता एवं अधिकार नियम: फ़ील्ड वर्कर के रूप में मैं केवल आपको सौंपे गए कार्य-आदेश (संवेदनशील पहचान छिपाकर) और कार्य मार्गदर्शन ही दे सकता हूँ।",
                "Privacy Rule: Field Worker ke roop mein main sirf aapke assigned work orders (masked privacy ke saath) aur field upload guidance hi bata sakti hoon. Officer queue aur confidential PII strictly restricted hai.",
                "Privacy Rule: Field Worker mhanun mi fakt tumchya assigned work orders chi mahiti (masked privacy sobat) deu shakto. Officer queue va confidential PII strictly band aahe.",
            )
            actions = [{"label": "My Assigned Orders", "href": "/field/orders"}, {"label": "Attach Site Photo", "href": "/field/evidence"}]
        else:
            answer = _loc(
                lang,
                "Privacy & Security Protection: I only access data authorized for your role. Citizens cannot view other people's complaints, private phone numbers, PII Vault records, or internal Officer/Field Crew consoles.",
                "गोपनीयता व सुरक्षा नियम: मी फक्त तुमच्या खात्याशी संबंधित माहितीच दाखवतो. इतर नागरिकांच्या तक्रारी, फोन क्रमांक किंवा अधिकारी/फील्ड पोर्टल डेटा पूर्णपणे संरक्षित आहे.",
                "गोपनीयता एवं सुरक्षा नियम: मैं केवल आपके खाते से जुड़ा डेटा ही दिखाती हूँ। अन्य नागरिकों की शिकायतें, फ़ोन नंबर या अधिकारी कतार का डेटा पूरी तरह सुरक्षित व प्रतिबंधित है।",
                "Privacy Security Rule: Main sirf aapke apne account ke data ke hisaab se hi jawab deti hoon. Kisi aur citizen ki complaint, phone number ya Officer/Field data dekhna allowed nahi hai.",
                "Privacy Security Rule: Mi fakt tumchya account chya data varunach uttar deto. Itar lokanchya takrari, mobile number kinwa Officer/Field data pahanayas parvanagi nahi.",
            )
            actions = [{"label": "File New Grievance", "href": "/submit"}, {"label": "Track Ticket", "href": "/track"}]

    elif intent == "step_to_grievance":
        animation = "explain"
        expression = "welcoming"
        answer = _format_step_to_grievance(lang)
        actions = [
            {"label": "Start New Grievance", "href": "/submit"},
            {"label": "Voice Studio", "href": "/submit/voice"},
            {"label": "Browse Departments", "href": "/home#nn-home-departments"},
        ]

    elif intent == "how_track_dispute":
        animation = "explain"
        expression = "welcoming"
        answer = _loc(
            lang,
            "Open Track Ticket (/track) and enter your GRV-ID (or open My Grievances once signed in). You see live department status, assigned crew updates, and direct Field Worker site photos in real time. Once resolved, click 'Confirm Resolved & Rate' or 'Dispute & Reopen Case' if the fix is incomplete.",
            "तक्रार ट्रॅक करण्यासाठी /track उघडून तुमचा GRV क्रमांक टाका (किंवा लॉगिन नंतर 'माझ्या तक्रारी' पहा). काम पूर्ण झाल्यावर तुम्ही समाधान निश्चित करून रेटिंग देऊ शकता किंवा असमाधानी असल्यास एका क्लिकवर केस पुन्हा उघडू शकता.",
            "अपनी शिकायत ट्रैक करने के लिए /track खोलकर GRV नंबर दर्ज करें। समाधान के बाद आप 'पुष्टि करें व रेटिंग दें' या काम अधूरा होने पर 'विवाद / पुनः खोलें' चुन सकते हैं।",
            "Track Ticket (/track) par jaakar apna GRV-ID daalein ya 'My Grievances' kholein. Wahan aapko live status aur Field Worker ki seedhi photos dikhengi. Kaam poora hone par Confirm & Rate ya Dispute & Reopen kar sakte hain.",
            "Track Ticket (/track) var jaun tumcha GRV-ID taka kinwa 'Mazhya Takrari' ughada. Tithe tumhala live status ani Field Worker che direct photos distil. Kaam purna zalyavar Confirm & Rate kinwa Dispute & Punha Ughada vapru shakta.",
        )
        actions = [{"label": "Track Ticket", "href": "/track"}, {"label": "My Grievances", "href": "/citizen/grievances"}]

    elif intent == "how_voice_geocam":
        animation = "listen"
        expression = "happy"
        answer = _loc(
            lang,
            "You can tap the Mic icon on /submit or open Voice Studio (/submit/voice) and speak naturally in Marathi, Hindi, Hinglish, Minglish, or English — only problem details are captured into one editable draft. Tap 'Geo-Tagged Camera' beside Attach File to take photos/videos stamped live with GPS latitude/longitude & date/time.",
            "/submit वर माइक बटण किंवा 'पूर्ण आवाज स्टुडिओ' (/submit/voice) वापरून मराठी, हिंदी, हिंग्लिश, मिंग्लिश किंवा इंग्रजीत सहज बोला. 'जिओ-टॅग कॅमेरा' वापरल्यास फोटो आणि व्हिडिओवर आपोआप जीपीएस लोकेशन व तारीख-वेळ नोंदवली जाते.",
            "/submit पर माइक दबाएं या वॉइस स्टूडियो (/submit/voice) में अपनी भाषा में बोलें। 'जियो-टैग कैमरा' से खींचे गए फोटो और वीडियो में GPS लोकेशन व तारीख-समय अपने आप जुड़ जाता है।",
            "Aap /submit par Mic button ya Voice Studio (/submit/voice) se apni bhasha mein bolkar single editable draft bana sakte hain. 'Geo-Tagged Camera' button se li gayi photo/video par GPS location aur date-time stamp auto lag jata hai.",
            "/submit var Mic button kinwa Voice Studio (/submit/voice) var tumchya bhashet bolun ekach editable draft banavta yeto. 'Geo-Tagged Camera' button ne kadhlelya photo/video var GPS location ani date-time stamp apoap lagto.",
        )
        actions = [{"label": "Open Intake Assistant", "href": "/submit"}, {"label": "Open Voice Studio", "href": "/submit/voice"}]

    elif intent == "how_dept_cards_map":
        animation = "wave"
        expression = "happy"
        answer = _loc(
            lang,
            "On Home (/home), all 20 Nanded departments glide in the horizontal glassmorphism carousel right below the complaint bar. Clicking any department opens /submit with that department already locked in — just type or speak your problem and choose one of Nanded's 16 Talukas & separate Wards on the 2D/3D Map.",
            "होम पेजवर (/home) २० विभागांची काचेसारखी फिरती कार्ड रांग आहे. कोणत्याही विभागावर क्लिक केल्यास तो विभाग आधीच निवडलेला तक्रार फॉर्म उघडतो — तुम्हाला फक्त समस्या व नांदेडमधील १६ तालुके / प्रभाग नकाशावरून निवडायचा असतो.",
            "होम पेज (/home) पर सभी २० विभागों के ग्लासमॉर्फिज़्म कार्ड दिए गए हैं। किसी भी विभाग पर क्लिक करने से वह पहले से चयनित होकर शिकायत बॉक्स खुलता है — बस समस्या बताएं और 2D/3D नांदेड़ मानचित्र से तालुका व वार्ड चुनें।",
            "Home (/home) par sabhi 20 departments ke slow-moving glassmorphism cards hain. Kisi par bhi click karte hi /submit usi department ko select karke khulta hai — bas apni problem batayein aur 2D/3D Nanded map se apna taluka aur ward chunein.",
            "Home (/home) var sarva 20 departments che slow round-scroll glassmorphism cards aahet. Konatyahi card var click kelyas /submit toch vibhag select karun ughadte — fakt problem sanga ani 2D/3D Nanded map madhun taluka va ward nivda.",
        )
        actions = [{"label": "Browse Department Cards", "href": "/home#nn-home-departments"}, {"label": "Submit Grievance", "href": "/submit"}]

    elif intent == "privacy_sensitive_rules":
        animation = "namaste"
        expression = "empathetic"
        answer = _loc(
            lang,
            "Sensitive & confidential reports (women safety C017, child safety C018, public threats C026, exposed live wire C010, confidential medical C030, or Confidential toggled ON) store reporter identity inside an AES-256-GCM PII Vault. AI NEVER auto-closes sensitive cases — an authorized officer reviews and verifies every step personally.",
            "अतिसंवेदनशील तक्रारींमध्ये (महिला सुरक्षा, बाल सुरक्षा, विजेची धोकादायक तार, वैद्यकीय गोपनीयता किंवा गोपनीय पर्याय चालू केल्यास) तुमची ओळख AES-256-GCM तिजोरीत सुरक्षित ठेवली जाते आणि एआय अशा तक्रारी कधीही परस्पर बंद करत नाही.",
            "संवेदनशील मामलों में (महिला/बाल सुरक्षा, खुला बिजली तार, गोपनीय स्वास्थ्य या गोपनीय विकल्प ऑन होने पर) आपकी पहचान AES-256-GCM वॉल्ट में सुरक्षित रहती है और AI इन्हें कभी ऑटो-बंद नहीं करता — केवल अधिकृत अधिकारी जांचते हैं।",
            "Sensitive aur confidential complaints mein aapka naam aur phone AES-256-GCM PII Vault mein encrypted rehta hai. AI aise cases ko kabhi auto-close nahi karta — authorized officer hi verify karte hain.",
            "Sensitive ani confidential takrarimadhe tumche naav ani phone AES-256-GCM PII Vault madhe encrypted rahate. AI asha cases kadhich auto-close karat nahi — adhikrut adhikari swatah tapasani kartat.",
        )
        actions = [{"label": "File Confidential Report", "href": "/submit?conf=1"}]

    elif intent == "languages_themes_senior":
        animation = "wave"
        expression = "happy"
        answer = _loc(
            lang,
            "NewNivaran supports 5 live languages (मराठी, हिंदी, Hinglish, Minglish, English), 4 modern themes (River Daylight, Saffron Sunrise, Midnight Indigo, Emerald Aurora), 'A+ Senior' large-font accessible controls, and 'Read Aloud' voice playback on every page using the top bar & accessibility dock.",
            "न्यूनिवारणवर ५ भाषा (मराठी, हिंदी, हिंग्लिश, मिंग्लिश, इंग्रजी), ४ थीम्स (२ लाईट व २ डार्क), ज्येष्ठ नागरिकांसाठी 'A+ मोठे अक्षर' आणि प्रत्येक पानावर 'ऐकून घ्या' (Read Aloud) सुविधा उपलब्ध आहे.",
            "न्यूनिवारण पर ५ भाषाएं (मराठी, हिंदी, हिंग्लिश, मिंग्लिश, अंग्रेज़ी), ४ थीम (२ लाइट, २ डार्क), वरिष्ठ नागरिकों के लिए 'A+ बड़ा टेक्स्ट' और हर पेज पर 'सुनें' (Read Aloud) सुविधा उपलब्ध है।",
            "NewNivaran mein aap 5 languages (Marathi, Hindi, Hinglish, Minglish, English), 4 themes (2 Light, 2 Dark), 'A+ Senior' large font aur 'Read Aloud' top bar se turant change kar sakte hain.",
            "NewNivaran var tumhi 5 bhasha (Marathi, Hindi, Hinglish, Minglish, English), 4 themes (2 Light, 2 Dark), 'A+ Senior' mothe akshar ani 'Read Aloud' varun lagech badlu shakta.",
        )
        actions = [{"label": "Go to Home", "href": "/home"}]

    elif intent == "sla_timelines":
        animation = "explain"
        expression = "thoughtful"
        answer = _loc(
            lang,
            "Typical SLA windows across NewNivaran categories: Emergency safety / exposed wire / flood (1 day), Blocked drainage / water quality / waste (2–3 days), Potholes & Water Supply & Streetlights (5 days), Rural/Park/School/Ration (7 days), Revenue certificates & land records (10–15 days).",
            "न्यूनिवारणवरील मुख्य SLA कालमर्यादा: तातडीची सुरक्षा/वीज/पूर (१ दिवस), बंद गटार/पाण्याची गुणवत्ता/कचरा (२-३ दिवस), रस्ते खड्डे व पाणीपुरवठा (५ दिवस), शाळा/रेशन/ग्रामीण कामे (७ दिवस), महसूल प्रमाणपत्रे (१०-१५ दिवस).",
            "मुख्य SLA समय सीमाएं: आपातकालीन सुरक्षा/बिजली/बाढ़ (1 दिन), बंद नाली/जल गुणवत्ता/कचरा (2–3 दिन), सड़क/पानी/स्ट्रीटलाइट (5 दिन), स्कूल/राशन (7 दिन), राजस्व प्रमाणपत्र (10–15 दिन)।",
            "NewNivaran SLA timelines: Safety/Wire/Flood (1 day), Drainage/Water Quality/Garbage (2–3 days), Roads/Water Supply/Streetlights (5 days), School/Ration/Agriculture (7 days), Revenue records (10–15 days).",
            "NewNivaran SLA kalmaryada: Safety/Wire/Flood (1 divas), Gatar/Pani quality/Kachra (2-3 divas), Raste/Panipuravtha/Light (5 divas), Shala/Ration (7 divas), Mahsul nondi (10-15 divas).",
        )
        actions = [{"label": "Public Transparency", "href": "/transparency"}]

    elif intent == "department_lookup":
        animation = "explain"
        expression = "welcoming"
        if matched_dept:
            did = matched_dept["department_id"]
            dname = matched_dept["department_name"]
            scope = matched_dept.get("service_scope", "")
            dept_cats = [c for c in categories if c["responsible_department_id"] == did]
            cat_summary = "; ".join(f"{c['subcategory']} (SLA {c['sla_days']}d)" for c in dept_cats[:3])
            answer = _loc(
                lang,
                f"Department {did} — {dname} handles: {scope}." + (f" Key categories: {cat_summary}." if cat_summary else "") + f" You can click 'File directly in {did}' below so it is pre-selected on the grievance page!",
                f"विभाग {did} — {dname}: सेवा क्षेत्र — {scope}." + (f" प्रमुख श्रेणी: {cat_summary}." if cat_summary else "") + f" खालील बटणावर क्लिक करून थेट {did} विभागात तक्रार नोंदवा!",
                f"विभाग {did} — {dname}: कार्यक्षेत्र — {scope}।" + (f" मुख्य श्रेणियां: {cat_summary}।" if cat_summary else "") + f" नीचे बटन दबाकर सीधे {did} विभाग में शिकायत दर्ज करें!",
                f"Department {did} — {dname} yeh kaam dekhta hai: {scope}." + (f" Categories: {cat_summary}." if cat_summary else "") + f" Niche button dabakar seedhe {did} mein complaint file karein!",
                f"Vibhag {did} — {dname} he kaam pahate: {scope}." + (f" Categories: {cat_summary}." if cat_summary else "") + f" Khalchya button var click karun thet {did} madhe takrar nondva!",
            )
            if role in {"GUEST", "CITIZEN"}:
                actions = [{"label": f"File directly in {did}", "href": f"/submit?dept={did}"}]
        else:
            answer = _loc(
                lang,
                f"All {len(departments)} district departments (D001–D020) are active across Nanded's 16 talukas. Click any card in the Home Department Carousel or visit Public Transparency (/transparency) to inspect every department's SLA charter.",
                f"नांदेडच्या १६ तालुक्यांत सर्व {len(departments)} विभाग (D001–D020) कार्यरत आहेत. होम पेजवरील विभाग कार्डवरून किंवा पारदर्शकता पृष्ठावरून थेट तक्रार नोंदवता येते.",
                f"नांदेड़ के १६ तालुकाओं में सभी {len(departments)} विभाग (D001–D020) सक्रिय हैं। आप होम पेज के विभाग कार्ड या पारदर्शिता पेज से विवरण देख सकते हैं।",
                f"Nanded mein sabhi {len(departments)} departments (D001–D020) active hain. Home carousel card par click karein ya Transparency page dekhein.",
                f"Nanded madhe sarva {len(departments)} vibhag (D001–D020) chalu aahet. Home carousel card var click kara kinwa Transparency page paha.",
            )
            actions = [{"label": "Browse Departments", "href": "/home#nn-home-departments"}]

    elif intent == "specific_ticket_lookup":
        ticket = scoped_facts.get("queried_ticket")
        if ticket:
            animation = "celebrate" if ticket.get("status") in {"Resolved", "Closed"} else "explain"
            expression = "happy" if ticket.get("status") in {"Resolved", "Closed"} else "welcoming"
            fe_count = len(ticket.get("field_evidence") or [])
            answer = (
                f"Ticket {ticket['grievance_id']} ({ticket.get('department_id') or 'Pending'} · {ticket.get('taluka') or 'Nanded'}): "
                f"Status is '{ticket.get('status')}', Priority {ticket.get('priority')}, SLA {ticket.get('sla_days')} day(s)."
                + (f" Direct Field Worker photos attached: {fe_count}." if fe_count else "")
                + (f" Assigned worker: {ticket['assigned_worker_name']}." if ticket.get("assigned_worker_name") else "")
            )
            if role == "OFFICER":
                actions = [{"label": f"Inspect {ticket['grievance_id']}", "href": f"/officer/cases/{ticket['grievance_id']}"}]
            elif role == "FIELD_WORKER":
                actions = [{"label": "Open My Work Orders", "href": "/field/orders"}]
            else:
                actions = [{"label": f"Track {ticket['grievance_id']}", "href": f"/track/{ticket['grievance_id']}"}]
        else:
            animation = "thoughtful"
            expression = "empathetic"
            answer = _loc(
                lang,
                "I could not find that Grievance ID within your authorized access scope. Please verify the GRV-YYYY-NNNNNN number or open your portal list.",
                "तुमच्या अधिकारात हा तक्रार क्रमांक सापडला नाही. कृपया GRV-YYYY-NNNNNN क्रमांक पुन्हा तपासा.",
                "आपके अधिकृत खाते/दायरे में यह शिकायत संख्या नहीं मिली। कृपया GRV-YYYY-NNNNNN संख्या पुनः जांचें।",
                "Aapke access scope mein yeh Grievance ID nahi mili. Please GRV-YYYY-NNNNNN ID dobara check karein.",
                "Tumchya access scope madhe hi Grievance ID sapadli nahi. Krupaya GRV-YYYY-NNNNNN number punha check kara.",
            )

    elif intent == "my_grievances_live":
        if role == "GUEST":
            animation = "wave"
            expression = "welcoming"
            answer = _loc(
                lang,
                "Please Sign In or Register to view your personal grievances and encrypted drafts — citizen records stay private until authenticated.",
                "तुमच्या वैयक्तिक तक्रारी आणि मसुदे पाहण्यासाठी कृपया लॉगिन किंवा नोंदणी करा.",
                "अपनी व्यक्तिगत शिकायतें और ड्राफ्ट देखने के लिए कृपया साइन-इन या रजिस्टर करें।",
                "Apni personal complaints aur saved drafts dekhne ke liye please Citizen Sign-In ya Register karein.",
                "Tumchya personal takrari ani saved drafts pahanyasathi krupaya Citizen Sign-In kinwa Register kara.",
            )
            actions = [{"label": "Citizen Sign In / Register", "href": "/citizen/auth"}]
        else:
            c_facts = scoped_facts.get("citizen_summary", {})
            tot = int(c_facts.get("total_grievances", 0))
            active_c = int(c_facts.get("open_count", 0))
            res_c = int(c_facts.get("resolved_count", 0))
            drafts_c = int(c_facts.get("drafts_count", 0))
            latest = c_facts.get("latest") or []
            animation = "celebrate" if res_c > 0 and active_c == 0 else "explain"
            expression = "happy" if tot > 0 else "welcoming"
            lines = [
                f"{actor_label}: You have {tot} submitted grievance(s) ({active_c} active, {res_c} resolved) and {drafts_c} saved draft(s)."
            ]
            for it in latest[:3]:
                fe_n = int(it.get("field_photo_count", 0))
                lines.append(
                    f"• {it['grievance_id']}: {it['status']} — {it.get('subcategory') or it.get('department_id') or 'Civic Issue'} ({it.get('taluka')})"
                    + (f" [{fe_n} Field Photo(s)]" if fe_n else "")
                )
            if tot == 0 and drafts_c == 0:
                lines.append(_loc(
                    lang,
                    "Click 'File New Grievance' below to submit your first complaint!",
                    "खालील 'नवीन तक्रार नोंदवा' वर क्लिक करून तुमची पहिली तक्रार नोंदवा!",
                    "नीचे 'नई शिकायत दर्ज करें' दबाकर अपनी पहली शिकायत सबमिट करें!",
                    "Niche 'File New Grievance' dabayein aur apni pehli complaint submit karein!",
                    "Khali 'File New Grievance' var click karun tumchi pahili takrar nondva!",
                ))
            answer = "\n".join(lines)
            actions = [{"label": "My Grievances", "href": "/citizen/grievances"}, {"label": "New Grievance", "href": "/submit"}]

    elif intent == "field_my_work_orders":
        f_facts = scoped_facts.get("field_summary", {})
        tot = int(f_facts.get("total", 0))
        assigned = int(f_facts.get("assigned", 0))
        active = int(f_facts.get("active", 0))
        completed = int(f_facts.get("completed", 0))
        top_wos = f_facts.get("items") or []
        animation = "explain"
        expression = "welcoming"
        lines = [
            f"Field Worker Summary ({actor_label}): {tot} accessible work order(s) — Assigned: {assigned}, In Progress: {active}, Completed: {completed}."
        ]
        for w in top_wos[:4]:
            loc_str = "PROTECTED" if w.get("sensitive") else f"{w.get('taluka')}{' • ' + w['locality'] if w.get('locality') else ''}"
            lines.append(f"• {w['work_order_id']} ({w['grievance_id']}): {w['work_status']} — {w.get('subcategory') or w.get('category')} ({loc_str})")
        answer = "\n".join(lines)
        actions = [
            {"label": "Assigned Work Orders", "href": "/field/orders"},
            {"label": "Send Direct Site Photos", "href": "/field/evidence"},
        ]

    elif intent == "field_upload_direct_photo":
        animation = "explain"
        expression = "happy"
        answer = _loc(
            lang,
            "Steps for Field Worker direct-to-citizen proof:\n1. Open Field Evidence Upload (/field/evidence) from your assigned order.\n2. Select 1 or more site photos/videos OR tap 'Capture Geo-Tagged Site Photo'.\n3. Add field notes and keep/uncheck 'Mark Work Order Completed too', then click 'Attach Directly to Citizen Grievance'.\nPhotos go directly to the citizen's grievance tracker & My Grievances card with real-time notifications!",
            "फील्ड वर्कर कडून थेट नागरिकाकडे फोटो पाठवण्याचे टप्पे:\n१. /field/evidence पृष्ठ उघडा.\n२. १ किंवा अधिक फोटो निवडा किंवा 'जिओ-टॅग साइट फोटो काढा'.\n३. नोंद लिहून 'थेट नागरिकाच्या तक्रारीत जोडा' वर क्लिक करा — फोटो थेट नागरिकाच्या तक्रारीत व ट्रॅकरवर दिसतील.",
            "फ़ील्ड वर्कर द्वारा सीधे नागरिक शिकायत में फोटो भेजने के चरण:\n1. /field/evidence पेज खोलें।\n2. एक या अधिक साइट फोटो चुनें या 'जियो-टैग साइट फोटो खींचें' दबाएं।\n3. नोट लिखकर 'सीधे नागरिक शिकायत में जोड़ें' दबाएं — फोटो तुरंत नागरिक को दिखेंगे।",
            "Field Worker se seedhe citizen grievance par photo bhejne ke steps:\n1. /field/evidence kholein.\n2. 1 ya zyada site photos chunein ya Geo-Tagged Site Photo click karein.\n3. Notes likhkar 'Attach Directly to Citizen Grievance' dabayein — photos seedhe user ke track aur My Grievances page par pahunch jayengi!",
            "Field Worker kadoon thet citizen takrarit photo pathavnyache steps:\n1. /field/evidence ughada.\n2. Ek kinwa adhik site photos nivda kinwa Geo-Tagged Site Photo kadha.\n3. Notes lihun 'Attach Directly to Citizen Grievance' daba — photos thet citizen chya track ani My Grievances page var distil!",
        )
        actions = [{"label": "Upload Direct Site Photos", "href": "/field/evidence"}, {"label": "Update Work Stage", "href": "/field/progress"}]

    elif intent == "officer_queue_status":
        o_facts = scoped_facts.get("officer_summary", {})
        animation = "explain"
        expression = "thoughtful" if o_facts.get("policy_held", 0) or o_facts.get("high_sla_risk", 0) else "welcoming"
        top_cases = o_facts.get("top_cases") or []
        lines = [
            f"Officer Scope ({actor_label}): Total live cases in scope: {o_facts.get('total_live', 0)} | "
            f"Open: {o_facts.get('open_count', 0)} | Policy Held / Sensitive: {o_facts.get('policy_held', 0)} | "
            f"High SLA Risk: {o_facts.get('high_sla_risk', 0)} | Resolved: {o_facts.get('resolved_count', 0)}."
        ]
        for c in top_cases[:4]:
            lines.append(f"• {c['grievance_id']}: {c['status']} ({c.get('department_id')} · {c.get('taluka')} · SLA Risk {c.get('sla_risk_label')})")
        answer = "\n".join(lines)
        actions = [
            {"label": "Open Triage Queue", "href": "/officer/queue"},
            {"label": "Duplicate & SLA Radar", "href": "/officer/radar"},
        ]

    elif intent == "officer_field_workers_status":
        o_facts = scoped_facts.get("officer_summary", {})
        fw = o_facts.get("field_workers") or {}
        animation = "explain"
        expression = "happy"
        lines = [
            f"Field Crew Scope ({actor_label}): {fw.get('crew_count', 0)} Field Worker(s) in scope | "
            f"Assigned WOs: {fw.get('assigned_wos', 0)} | Active On-Site: {fw.get('active_wos', 0)} | Completed: {fw.get('completed_wos', 0)}."
        ]
        for m in (fw.get("members") or [])[:5]:
            lines.append(f"• {m['user_id']} ({m['full_name']}, Dept {m['department_id']}): {m['open_wos']} open / {m['completed_wos']} done")
        answer = "\n".join(lines)
        actions = [{"label": "Work Order Dispatch", "href": "/officer/work-orders"}, {"label": "Open Queue", "href": "/officer/queue"}]

    elif intent == "officer_fraud_duplicate_radar":
        o_facts = scoped_facts.get("officer_summary", {})
        animation = "explain"
        expression = "thoughtful"
        answer = (
            f"Track 3 Duplicate/Scam/SLA Overview: {o_facts.get('open_clusters', 0)} open incident cluster(s) & "
            f"{o_facts.get('high_sla_risk', 0)} high SLA-risk case(s) in your scope.\n"
            "• Review Track 3 flagged tickets on /officer/radar or Case Detail -> use 'Approve & Dispatch Crew' for genuine emergencies/clusters or 'Reject Scam' for spam while preserving individual grievance records."
        )
        actions = [
            {"label": "Duplicate & SLA Radar", "href": "/officer/radar"},
            {"label": "Open Queue", "href": "/officer/queue"},
        ]

    else:  # greeting / general help
        animation = "wave"
        expression = "welcoming"
        if role == "OFFICER":
            o_facts = scoped_facts.get("officer_summary", {})
            answer = (
                f"Namaste {actor_label}! I am NIVA, your Officer Command Assistant. "
                f"Within your ABAC scope right now: {o_facts.get('open_count', 0)} open live case(s), "
                f"{o_facts.get('policy_held', 0)} Policy-Held sensitive review(s), and "
                f"{o_facts.get('field_workers', {}).get('crew_count', 0)} Field Crew member(s). "
                "Ask me about your queue, field crew workload, duplicate/SLA alerts, or workflows in any of 5 languages!"
            )
            actions = [{"label": "Triage Queue", "href": "/officer/queue"}, {"label": "Duplicate & SLA Radar", "href": "/officer/radar"}]
        elif role == "FIELD_WORKER":
            f_facts = scoped_facts.get("field_summary", {})
            answer = (
                f"Namaste {actor_label}! I am NIVA, your Field Crew Guide. "
                f"You currently have {f_facts.get('assigned', 0)} newly assigned and {f_facts.get('active', 0)} active work order(s). "
                "Ask me about your work orders, work stages, or how to attach geo-tagged site images directly to citizen grievances!"
            )
            actions = [{"label": "My Work Orders", "href": "/field/orders"}, {"label": "Direct Citizen Photo Upload", "href": "/field/evidence"}]
        else:
            answer = _loc(
                lang,
                f"Namaste{' ' + actor_label if role == 'CITIZEN' else ''}! I am NIVA, your NewNivaran Guide (Jago Nagrik Jago). "
                "I can walk you step-by-step through filing a grievance, picking the right Nanded department or ward, tracking tickets, or checking your own submitted complaints — by Chat or Voice in 5 languages!",
                f"नमस्कार{' ' + actor_label if role == 'CITIZEN' else ''}! मी निवा (NIVA), तुमची न्यूनिवारण मार्गदर्शक (जागो नागरिक जागो). तक्रार नोंदवण्याचे टप्पे, योग्य विभाग, नकाशा किंवा तुमच्या तक्रारींची स्थिती मला मराठीत किंवा कोणत्याही भाषेत विचारा!",
                f"नमस्ते{' ' + actor_label if role == 'CITIZEN' else ''}! मैं निवा (NIVA), आपकी न्यूनिवारण सहायक (जागो नागरिक जागो)। शिकायत दर्ज करने के चरण, सही विभाग या अपनी शिकायतों का स्टेटस मुझसे चैट या बोलकर पूछें!",
                f"Namaste{' ' + actor_label if role == 'CITIZEN' else ''}! Main NIVA hoon, aapki NewNivaran Guide (Jago Nagrik Jago). Aap mujhse complaint file karne ke steps, sahi vibhag, ya apne tickets ke status ke baare mein chat ya bolkar pooch sakte hain!",
                f"Namaskar{' ' + actor_label if role == 'CITIZEN' else ''}! Mi NIVA aahe, tumchi NewNivaran Guide (Jago Nagrik Jago). Takrar nondavnyache steps, yogya vibhag, kinwa tumchya tickets chi mahiti chat kinwa bolun vichara!",
            )
            actions = (
                [{"label": "Step-by-Step Guide", "href": "/submit"}, {"label": "My Grievances", "href": "/citizen/grievances"}]
                if role == "CITIZEN"
                else [{"label": "Start Grievance", "href": "/submit"}, {"label": "Sign In / Register", "href": "/citizen/auth"}]
            )

    if role == "GUEST":
        from urllib.parse import quote

        gated_actions: List[Dict[str, str]] = []
        for act in actions:
            raw_href = str(act.get("href") or "/home")
            if any(
                raw_href == p
                or raw_href.startswith(p + "/")
                or raw_href.startswith(p + "?")
                or raw_href.startswith(p + "#")
                for p in ("/submit", "/track", "/home", "/citizen/grievances", "/profile")
            ):
                gated_actions.append({"label": act.get("label", "Open"), "href": f"/citizen/auth?next={quote(raw_href, safe='')}"})
            else:
                gated_actions.append(act)
        actions = gated_actions

    return {
        "answer": answer,
        "role": role,
        "actor_label": actor_label,
        "intent": intent,
        "confidence": round(float(conf), 3),
        "language": lang,
        "actions": actions,
        "animation": animation,
        "expression": expression,
        "current_path": current_path,
    }
