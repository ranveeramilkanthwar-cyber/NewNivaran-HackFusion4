"""Train & persist the 5-language NewNivaran NIVA Assistant Q&A CUDA GPU ensemble (XGBoost + SVD + CalibratedSVC + Cosine FAQ)."""

from __future__ import annotations

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import csv
import gc
import json
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Tuple

import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.feature_selection import SelectKBest, chi2
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import StratifiedKFold, StratifiedShuffleSplit
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.preprocessing import LabelEncoder, Normalizer
from sklearn.svm import LinearSVC
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBRegressor

ROOT_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = ROOT_DIR.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.config import settings


def _probe_compute_device() -> Tuple[str, str]:
    """Detect NVIDIA CUDA availability via lightweight binary/regression XGBoost CUDA probe."""
    gpu_name = "cpu"
    try:
        import subprocess

        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=3,
        ).strip()
        if out:
            gpu_name = out.splitlines()[0].strip()
    except Exception:
        pass

    try:
        probe_x = np.array([[0.1, 0.2], [0.9, 0.8], [0.2, 0.7], [0.8, 0.3]], dtype=np.float32)
        probe_y = np.array([[1.0, 0.0], [0.0, 1.0], [1.0, 0.0], [0.0, 1.0]], dtype=np.float32)
        probe = XGBRegressor(n_estimators=4, max_depth=2, max_bin=32, tree_method="hist", device="cuda", n_jobs=1)
        probe.fit(probe_x, probe_y)
        del probe
        gc.collect()
        return "cuda", gpu_name or "cuda_gpu"
    except Exception:
        return "cpu", "cpu"


def _load_csv_rows(filename: str) -> List[Dict[str, str]]:
    for base in (REPO_ROOT, ROOT_DIR):
        p = base / filename
        if p.exists():
            with p.open("r", encoding="utf-8-sig") as fh:
                return list(csv.DictReader(fh))
    return []


def _load_taluka_rows() -> List[str]:
    rows = _load_csv_rows("mock_grievance_history.csv")
    talukas = sorted({(r.get("broad_location_taluka") or "").strip() for r in rows if (r.get("broad_location_taluka") or "").strip()})
    if talukas:
        return talukas
    return [
        "Nanded", "Ardhapur", "Bhokar", "Biloli", "Degloor", "Dharmabad",
        "Hadgaon", "Himayatnagar", "Kandhar", "Kinwat", "Loha",
        "Mahur", "Mudkhed", "Mukhed", "Naigaon", "Umri",
    ]


def build_assistant_training_dataset() -> Dict[str, Any]:
    """Assemble rich 5-language user, officer & field-worker Q&A dataset grounded in NewNivaran CSVs."""
    depts = _load_csv_rows("department_directory.csv")
    cats = _load_csv_rows("grievance_category_master.csv")
    talukas = _load_taluka_rows()

    intent_samples: List[Dict[str, str]] = [
        # 1. Step-by-step grievance filing (EN / MR / HI / HG / MG)
        {"intent": "step_to_grievance", "lang": "en", "q": "How do I file a new grievance step by step?"},
        {"intent": "step_to_grievance", "lang": "en", "q": "What are the steps to submit a complaint on this site?"},
        {"intent": "step_to_grievance", "lang": "en", "q": "How to register my problem and get a ticket id?"},
        {"intent": "step_to_grievance", "lang": "en", "q": "Guide me through raising a grievance"},
        {"intent": "step_to_grievance", "lang": "en", "q": "Walk me through the process of submitting a civic complaint"},
        {"intent": "step_to_grievance", "lang": "en", "q": "I am a new user, how do I lodge a complaint online?"},
        {"intent": "step_to_grievance", "lang": "en", "q": "Where do I click to file a new grievance and attach proof?"},
        {"intent": "step_to_grievance", "lang": "mr", "q": "नवीन तक्रार कशी नोंदवायची? स्टेप बाय स्टेप सांगा"},
        {"intent": "step_to_grievance", "lang": "mr", "q": "तक्रार दाखल करण्याची पद्धत काय आहे?"},
        {"intent": "step_to_grievance", "lang": "mr", "q": "माझी समस्या कशी नोंदवू आणि तिकीट नंबर कसा मिळेल?"},
        {"intent": "step_to_grievance", "lang": "mr", "q": "नवीन तक्रार सबमिट करण्यासाठी कोणती पावले उचलावीत?"},
        {"intent": "step_to_grievance", "lang": "mr", "q": "ऑनलाइन तक्रार फॉर्म कसा भरायचा आणि पुरावे कसे जोडायचे?"},
        {"intent": "step_to_grievance", "lang": "hi", "q": "नई शिकायत कैसे दर्ज करें? पूरा तरीका बताएं"},
        {"intent": "step_to_grievance", "lang": "hi", "q": "शिकायत सबमिट करने के चरण क्या हैं?"},
        {"intent": "step_to_grievance", "lang": "hi", "q": "मेरी समस्या कैसे रजिस्टर करूं?"},
        {"intent": "step_to_grievance", "lang": "hi", "q": "नया शिकायत फॉर्म भरने की प्रक्रिया समझाइए"},
        {"intent": "step_to_grievance", "lang": "hi", "q": "शिकायत दर्ज करके टिकट आईडी कैसे प्राप्त करें?"},
        {"intent": "step_to_grievance", "lang": "hg", "q": "Nayi complaint kaise file karein step by step batao"},
        {"intent": "step_to_grievance", "lang": "hg", "q": "Shikayat darj karne ka tareeka kya hai"},
        {"intent": "step_to_grievance", "lang": "hg", "q": "Complaint submit kaise karte hain aur ticket kaise milega"},
        {"intent": "step_to_grievance", "lang": "hg", "q": "Naya grievance register karne ke steps kya hain"},
        {"intent": "step_to_grievance", "lang": "hg", "q": "Site par apni problem kaise dalein aur submit karein"},
        {"intent": "step_to_grievance", "lang": "mg", "q": "Navin takrar kashi nondvaychi step by step sanga"},
        {"intent": "step_to_grievance", "lang": "mg", "q": "Takrar submit karaychi process kay aahe"},
        {"intent": "step_to_grievance", "lang": "mg", "q": "Complaint register kashi karavi ani ticket kadhi bhetel"},
        {"intent": "step_to_grievance", "lang": "mg", "q": "Navin grievance dakhal karnyache steps dakhva"},
        {"intent": "step_to_grievance", "lang": "mg", "q": "Mazi samasya website var kashi upload karaychi"},

        # 2. Tracking, confirming & disputing tickets
        {"intent": "how_track_dispute", "lang": "en", "q": "How do I track my grievance status or reopen a case?"},
        {"intent": "how_track_dispute", "lang": "en", "q": "How to dispute a wrong closure and rate work?"},
        {"intent": "how_track_dispute", "lang": "en", "q": "Where can I check progress of my ticket?"},
        {"intent": "how_track_dispute", "lang": "en", "q": "My issue was closed without fixing, how do I reopen or dispute it?"},
        {"intent": "how_track_dispute", "lang": "en", "q": "How can citizens confirm resolved repairs and give star ratings?"},
        {"intent": "how_track_dispute", "lang": "mr", "q": "माझ्या तक्रारीची स्थिती कशी तपासायची किंवा पुन्हा कशी उघडायची?"},
        {"intent": "how_track_dispute", "lang": "mr", "q": "काम पूर्ण न झाल्यास तक्रार पुन्हा कशी उघडावी?"},
        {"intent": "how_track_dispute", "lang": "mr", "q": "तिकीट ट्रॅक कसे करावे आणि कामाचा दर्जा कसा रेट करावा?"},
        {"intent": "how_track_dispute", "lang": "mr", "q": "चुकीच्या पद्धतीने तक्रार बंद केल्यास आक्षेप कसा नोंदवावा?"},
        {"intent": "how_track_dispute", "lang": "hi", "q": "मेरी शिकायत का स्टेटस कैसे ट्रैक करें या विवाद दर्ज करें?"},
        {"intent": "how_track_dispute", "lang": "hi", "q": "अगर समस्या ठीक नहीं हुई तो केस दोबारा कैसे खोलें?"},
        {"intent": "how_track_dispute", "lang": "hi", "q": "काम पूरा होने की पुष्टि या रेटिंग कैसे दें?"},
        {"intent": "how_track_dispute", "lang": "hi", "q": "अपने टिकट की प्रगति कहां से ट्रैक की जाती है?"},
        {"intent": "how_track_dispute", "lang": "hg", "q": "Meri complaint ka status track kaise karein ya reopen kaise karein"},
        {"intent": "how_track_dispute", "lang": "hg", "q": "Kaam sahi nahi hua to dispute kaise daalein"},
        {"intent": "how_track_dispute", "lang": "hg", "q": "Resolved ticket confirm aur rate kaise karte hain"},
        {"intent": "how_track_dispute", "lang": "hg", "q": "Agar galat close ho gaya ho to grievance reopen kaise karein"},
        {"intent": "how_track_dispute", "lang": "mg", "q": "Mazhya takraricha status kasa track karaycha ani dispute kasa karaycha"},
        {"intent": "how_track_dispute", "lang": "mg", "q": "Kaam barobar zale nasel tar ticket punha kasa ughdaycha"},
        {"intent": "how_track_dispute", "lang": "mg", "q": "Ticket progress ani field worker photos kuthe track hotat"},
        {"intent": "how_track_dispute", "lang": "mg", "q": "Solved takrar confirm karun star rating kashi dyaychi"},

        # 3. Citizen personal grievances / drafts lookup
        {"intent": "my_grievances_live", "lang": "en", "q": "Show my submitted grievances and saved drafts"},
        {"intent": "my_grievances_live", "lang": "en", "q": "What is the status of my complaints right now?"},
        {"intent": "my_grievances_live", "lang": "en", "q": "How many open tickets or drafts do I have?"},
        {"intent": "my_grievances_live", "lang": "en", "q": "List my active complaints and pending drafts in my account"},
        {"intent": "my_grievances_live", "lang": "mr", "q": "माझ्या सर्व तक्रारी आणि मसुदे दाखवा"},
        {"intent": "my_grievances_live", "lang": "mr", "q": "माझ्या तक्रारींची सध्याची स्थिती काय आहे?"},
        {"intent": "my_grievances_live", "lang": "mr", "q": "माझ्या खात्यात किती तक्रारी प्रलंबित आहेत?"},
        {"intent": "my_grievances_live", "lang": "hi", "q": "मेरी सभी शिकायतें और ड्राफ्ट दिखाएं"},
        {"intent": "my_grievances_live", "lang": "hi", "q": "मेरे कितने मामले खुले या हल हो चुके हैं?"},
        {"intent": "my_grievances_live", "lang": "hi", "q": "मेरे खाते में दर्ज शिकायतों का ताजा स्टेटस क्या है?"},
        {"intent": "my_grievances_live", "lang": "hg", "q": "Meri sabhi complaints aur saved drafts dikhao"},
        {"intent": "my_grievances_live", "lang": "hg", "q": "Mere tickets ka abhi kya status chal raha hai"},
        {"intent": "my_grievances_live", "lang": "hg", "q": "Mere account mein kitne drafts aur open grievances hain"},
        {"intent": "my_grievances_live", "lang": "mg", "q": "Mazhya sarva takrari ani drafts dakhva"},
        {"intent": "my_grievances_live", "lang": "mg", "q": "Mazhya tickets cha aata kay status chalu aahe"},
        {"intent": "my_grievances_live", "lang": "mg", "q": "Mazhya account madhe kiti open complaints aahet"},

        # 4. Specific ticket ID lookup
        {"intent": "specific_ticket_lookup", "lang": "en", "q": "Check status for GRV-2026-000101"},
        {"intent": "specific_ticket_lookup", "lang": "en", "q": "Tell me details about ticket GRV-2026-000015 and work order WO-001"},
        {"intent": "specific_ticket_lookup", "lang": "en", "q": "Find update on grievance ID GRV-2026-000205"},
        {"intent": "specific_ticket_lookup", "lang": "en", "q": "Look up GRV-2026-000042 progress and assigned crew"},
        {"intent": "specific_ticket_lookup", "lang": "mr", "q": "GRV-2026-000120 या तक्रारीची माहिती द्या"},
        {"intent": "specific_ticket_lookup", "lang": "mr", "q": "GRV-2026-000310 चे सध्याचे स्टेटस तपासा"},
        {"intent": "specific_ticket_lookup", "lang": "hi", "q": "टिकट GRV-2026-000050 का पूरा विवरण दिखाएं"},
        {"intent": "specific_ticket_lookup", "lang": "hi", "q": "शिकायत संख्या GRV-2026-000175 की जांच करें"},
        {"intent": "specific_ticket_lookup", "lang": "hg", "q": "Ticket GRV-2026-000088 ka status check karo"},
        {"intent": "specific_ticket_lookup", "lang": "hg", "q": "GRV-2026-000222 mein abhi kya progress hua batao"},
        {"intent": "specific_ticket_lookup", "lang": "mg", "q": "GRV-2026-000099 ya ticket chi mahiti dya"},
        {"intent": "specific_ticket_lookup", "lang": "mg", "q": "GRV-2026-000150 takraricha status dakhva"},

        # 5. Voice complaint & Geo-tagged camera
        {"intent": "how_voice_geocam", "lang": "en", "q": "How do I speak a voice complaint or capture a geo-tagged photo?"},
        {"intent": "how_voice_geocam", "lang": "en", "q": "Does camera automatically add GPS location and date timestamp?"},
        {"intent": "how_voice_geocam", "lang": "en", "q": "Can I dictate my complaint in Marathi or Hindi using the microphone?"},
        {"intent": "how_voice_geocam", "lang": "en", "q": "How does live camera watermark latitude longitude and timestamp onto evidence?"},
        {"intent": "how_voice_geocam", "lang": "mr", "q": "आवाजातून तक्रार कशी नोंदवायची आणि जिओ-टॅग फोटो कसा जोडायचा?"},
        {"intent": "how_voice_geocam", "lang": "mr", "q": "मायक्रोफोन वापरून बोलून तक्रार कशी लिहायची आणि कॅमेरा फोटो कसा घ्यायचा?"},
        {"intent": "how_voice_geocam", "lang": "hi", "q": "आवाज़ से शिकायत और जियो-टैग कैमरा फोटो कैसे अपलोड करें?"},
        {"intent": "how_voice_geocam", "lang": "hi", "q": "माइक से बोलकर ड्राफ्ट कैसे बनाएं और लाइव कैमरा जीपीएस कैसे काम करता है?"},
        {"intent": "how_voice_geocam", "lang": "hg", "q": "Voice se complaint kaise bole aur geo-tagged camera photo kaise lein"},
        {"intent": "how_voice_geocam", "lang": "hg", "q": "Mic button se bolkar draft kaise banta hai aur GPS stamp kaise lagta hai"},
        {"intent": "how_voice_geocam", "lang": "mg", "q": "Awaazane takrar kashi bolaychi ani geo-tagged camera photo kasa kadhaycha"},
        {"intent": "how_voice_geocam", "lang": "mg", "q": "Mic var bolun takrar draft kashi banvaychi ani photo GPS sobat kasa ghyaycha"},

        # 6. Department cards & area selection (2D/3D Map & 16 Talukas)
        {"intent": "how_dept_cards_map", "lang": "en", "q": "How do the department cards and 2D 3D Nanded map work?"},
        {"intent": "how_dept_cards_map", "lang": "en", "q": "Which talukas and wards can I select on Nanded map?"},
        {"intent": "how_dept_cards_map", "lang": "en", "q": "What happens when I click a scrolling department card on the home page?"},
        {"intent": "how_dept_cards_map", "lang": "en", "q": "How do I switch between 2D map and 3D map to pick my ward or taluka?"},
        {"intent": "how_dept_cards_map", "lang": "mr", "q": "विभाग कार्ड आणि नांदेड २डी ३डी नकाशा कसा वापरायचा?"},
        {"intent": "how_dept_cards_map", "lang": "mr", "q": "नांदेडमधील कोणकोणते तालुके आणि प्रभाग नकाशावर निवडता येतात?"},
        {"intent": "how_dept_cards_map", "lang": "hi", "q": "होम पेज के विभाग कार्ड और नांदेड़ 2D 3D मानचित्र कैसे काम करते हैं?"},
        {"intent": "how_dept_cards_map", "lang": "hi", "q": "नांदेड़ नक्शे से अपना तालुका और वार्ड कैसे चुनें?"},
        {"intent": "how_dept_cards_map", "lang": "hg", "q": "Department card click karne se kya hota hai aur Nanded 2D 3D map kaise use karein"},
        {"intent": "how_dept_cards_map", "lang": "hg", "q": "Scroll karne wale department cards aur taluka map se area kaise select karein"},
        {"intent": "how_dept_cards_map", "lang": "mg", "q": "Department card var click kelyavar kay hote ani Nanded 2D 3D map kasa vapraycha"},
        {"intent": "how_dept_cards_map", "lang": "mg", "q": "Nanded nakashavarun taluka ani ward kasa select karaycha"},

        # 7. Privacy, confidential & sensitive cases
        {"intent": "privacy_sensitive_rules", "lang": "en", "q": "How is my identity protected on confidential or sensitive cases?"},
        {"intent": "privacy_sensitive_rules", "lang": "en", "q": "Can AI automatically close a safety or harassment report?"},
        {"intent": "privacy_sensitive_rules", "lang": "en", "q": "Is citizen PII encrypted and hidden from public transparency dashboards?"},
        {"intent": "privacy_sensitive_rules", "lang": "en", "q": "Why are sensitive women child safety or corruption grievances held for human review?"},
        {"intent": "privacy_sensitive_rules", "lang": "mr", "q": "संवेदनशील किंवा गोपनीय तक्रारीत माझी ओळख सुरक्षित कशी राहते?"},
        {"intent": "privacy_sensitive_rules", "lang": "mr", "q": "महिला सुरक्षा किंवा संवेदनशील प्रकरण AI आपोआप बंद करते का?"},
        {"intent": "privacy_sensitive_rules", "lang": "hi", "q": "संवेदनशील या गोपनीय शिकायत में मेरी पहचान कैसे सुरक्षित रहती है?"},
        {"intent": "privacy_sensitive_rules", "lang": "hi", "q": "क्या संवेदनशील मामलों की मानव अधिकारी द्वारा समीक्षा की जाती है?"},
        {"intent": "privacy_sensitive_rules", "lang": "hg", "q": "Confidential complaint mein meri identity aur number safe rehta hai kya"},
        {"intent": "privacy_sensitive_rules", "lang": "hg", "q": "Sensitive case AI auto close karta hai ya human officer review karta hai"},
        {"intent": "privacy_sensitive_rules", "lang": "mg", "q": "Sensitive takrar madhe mazi olakh ani number gopaniya rahato ka"},
        {"intent": "privacy_sensitive_rules", "lang": "mg", "q": "Sensitive cases AI close karate ka officer review sathi thevte"},

        # 8. SLA timelines
        {"intent": "sla_timelines", "lang": "en", "q": "What are the SLA resolution days for different civic complaints?"},
        {"intent": "sla_timelines", "lang": "en", "q": "How long does it take to fix potholes water leak or streetlight?"},
        {"intent": "sla_timelines", "lang": "en", "q": "Explain the deadline days for resolving municipal complaints"},
        {"intent": "sla_timelines", "lang": "en", "q": "How many hours or days is the SLA limit before a breach alert triggers?"},
        {"intent": "sla_timelines", "lang": "mr", "q": "रस्ते खड्डे, पाणी गळती आणि वीज तक्रारींसाठी SLA कालावधी किती दिवस आहे?"},
        {"intent": "sla_timelines", "lang": "mr", "q": "तक्रार निवारणाची कमाल वेळमर्यादा आणि SLA दिवस किती आहेत?"},
        {"intent": "sla_timelines", "lang": "hi", "q": "विभिन्न शिकायतों के समाधान की SLA समय सीमा कितने दिन है?"},
        {"intent": "sla_timelines", "lang": "hi", "q": "सड़क पानी या बिजली की शिकायत कितने दिनों में हल होनी चाहिए?"},
        {"intent": "sla_timelines", "lang": "hg", "q": "Alag alag complaints solve hone ki SLA deadline kitne din hoti hai"},
        {"intent": "sla_timelines", "lang": "hg", "q": "Complaint resolve hone mein kitne din lagte hain SLA limit kya hai"},
        {"intent": "sla_timelines", "lang": "mg", "q": "Vegveglya takrari solve honyachi SLA deadline kiti divas aste"},
        {"intent": "sla_timelines", "lang": "mg", "q": "Takrar suttaychi SLA time limit ani divas sanga"},

        # 9. Accessibility, 5 languages, 4 themes, A+ Senior mode
        {"intent": "languages_themes_senior", "lang": "en", "q": "How do I change language, dark theme, or senior citizen large text?"},
        {"intent": "languages_themes_senior", "lang": "en", "q": "Can the site read text aloud in Marathi Hindi Hinglish Minglish or English?"},
        {"intent": "languages_themes_senior", "lang": "en", "q": "Where is the dark mode theme switcher and senior accessibility font toggle?"},
        {"intent": "languages_themes_senior", "lang": "en", "q": "How do I activate Minglish or Hinglish translation and screen narration?"},
        {"intent": "languages_themes_senior", "lang": "mr", "q": "भाषा, डार्क थीम, ज्येष्ठ नागरिक मोठे अक्षर आणि ऐकून घेणे कसे सुरू करावे?"},
        {"intent": "languages_themes_senior", "lang": "mr", "q": "वेबसाइटची भाषा मराठी किंवा इंग्लिशमध्ये आणि डार्क मोड कसा बदलायचा?"},
        {"intent": "languages_themes_senior", "lang": "hi", "q": "भाषा, डार्क थीम और सीनियर सिटीजन बड़ा टेक्स्ट कैसे बदलें?"},
        {"intent": "languages_themes_senior", "lang": "hi", "q": "वेबसाइट को बोलकर सुनाने और थीम बदलने का विकल्प कहां है?"},
        {"intent": "languages_themes_senior", "lang": "hg", "q": "Language 5 bhasha mein kaise badlein aur dark theme ya A+ senior mode kaise on karein"},
        {"intent": "languages_themes_senior", "lang": "hg", "q": "Light dark theme change aur speak text aloud kaise chalu karein"},
        {"intent": "languages_themes_senior", "lang": "mg", "q": "Bhasha dark theme ani A+ senior large text kasa on karaycha"},
        {"intent": "languages_themes_senior", "lang": "mg", "q": "Website var 5 languages themes ani bolun dakhavnyacha option kuthe aahe"},

        # 10. Officer portal data & workflows
        {"intent": "officer_queue_status", "lang": "en", "q": "Show me my officer triage queue summary open cases and SLA bottlenecks"},
        {"intent": "officer_queue_status", "lang": "en", "q": "How many pending sensitive or policy-held cases are in my officer queue?"},
        {"intent": "officer_queue_status", "lang": "en", "q": "Give me today's officer inbox metrics and high-priority complaints"},
        {"intent": "officer_queue_status", "lang": "en", "q": "Summarize awaiting citizen confirmations and active cases on officer desk"},
        {"intent": "officer_queue_status", "lang": "mr", "q": "अधिकारी रांगेतील एकूण प्रलंबित व संवेदनशील तक्रारी दाखवा"},
        {"intent": "officer_queue_status", "lang": "mr", "q": "अधिकारी डॅशबोर्डवर सध्या किती प्रकरणे प्रलंबित आहेत?"},
        {"intent": "officer_queue_status", "lang": "hi", "q": "अधिकारी कतार में लंबित और संवेदनशील मामलों का सारांश दिखाएं"},
        {"intent": "officer_queue_status", "lang": "hi", "q": "आज की ऑफिसर क्यू और उच्च प्राथमिकता वाली शिकायतें बताएं"},
        {"intent": "officer_queue_status", "lang": "hg", "q": "Officer queue mein kitne open aur high SLA risk cases pending hain"},
        {"intent": "officer_queue_status", "lang": "hg", "q": "Officer dashboard par sensitive aur active grievances ki summary dikhao"},
        {"intent": "officer_queue_status", "lang": "mg", "q": "Officer queue madhe kiti open ani sensitive cases pending aahet"},
        {"intent": "officer_queue_status", "lang": "mg", "q": "Officer inbox madhla total cases ani SLA bottlenecks dakhva"},

        {"intent": "officer_field_workers_status", "lang": "en", "q": "Show me field workers workload, active crews, and completed work orders"},
        {"intent": "officer_field_workers_status", "lang": "en", "q": "Which field crew members are assigned and what is their current work status?"},
        {"intent": "officer_field_workers_status", "lang": "en", "q": "List field workers performance, live assigned tasks and completions"},
        {"intent": "officer_field_workers_status", "lang": "mr", "q": "फील्ड वर्कर पथकांचे काम आणि नेमलेले वर्क-ऑर्डर दाखवा"},
        {"intent": "officer_field_workers_status", "lang": "mr", "q": "सध्या कोणते कर्मचारी कार्यरत आहेत आणि कोणाकडे किती कामे आहेत?"},
        {"intent": "officer_field_workers_status", "lang": "hi", "q": "फ़ील्ड वर्कर टीम की स्थिति और सक्रिय कार्य-आदेश दिखाएं"},
        {"intent": "officer_field_workers_status", "lang": "hi", "q": "कर्मचारियों का कार्यभार और पूरे हुए काम का विवरण बताएं"},
        {"intent": "officer_field_workers_status", "lang": "hg", "q": "Field workers aur crews ka abhi kya status hai aur kitne kaam complete hue"},
        {"intent": "officer_field_workers_status", "lang": "hg", "q": "Kaun sa field crew kis ticket par kaam kar raha hai"},
        {"intent": "officer_field_workers_status", "lang": "mg", "q": "Field workers chi team ani tyancha work order status dakhva"},
        {"intent": "officer_field_workers_status", "lang": "mg", "q": "Kona field worker kade kiti active kaam aahet te sanga"},

        {"intent": "officer_fraud_duplicate_radar", "lang": "en", "q": "Explain duplicate clusters, scam/fraud detection, and SLA breach radar"},
        {"intent": "officer_fraud_duplicate_radar", "lang": "en", "q": "How should I verify or reject flagged Track 3 cases and inspect Langfuse traces?"},
        {"intent": "officer_fraud_duplicate_radar", "lang": "en", "q": "How are coordinated fake complaints clustered and audited in Track 3?"},
        {"intent": "officer_fraud_duplicate_radar", "lang": "mr", "q": "दुहेरी तक्रार समूह, फसवणूक तपासणी आणि SLA रडार कसे वापरावे?"},
        {"intent": "officer_fraud_duplicate_radar", "lang": "mr", "q": "ट्रॅक ३ मधील बनावट किंवा दुहेरी तक्रारींची पडताळणी कशी करावी?"},
        {"intent": "officer_fraud_duplicate_radar", "lang": "hi", "q": "डुप्लीकेट क्लस्टर, धोखाधड़ी पहचान और SLA रडार कैसे काम करते हैं?"},
        {"intent": "officer_fraud_duplicate_radar", "lang": "hi", "q": "फर्जी या डुप्लीकेट मामलों को कैसे सत्यापित या अस्वीकार करें?"},
        {"intent": "officer_fraud_duplicate_radar", "lang": "hg", "q": "Duplicate clusters fraud alert aur SLA radar ko verify ya reject kaise karein"},
        {"intent": "officer_fraud_duplicate_radar", "lang": "hg", "q": "Track 3 scam detection aur Langfuse trace link kaise check karte hain"},
        {"intent": "officer_fraud_duplicate_radar", "lang": "mg", "q": "Duplicate clusters scam detection ani SLA radar kasa verify karaycha"},
        {"intent": "officer_fraud_duplicate_radar", "lang": "mg", "q": "Track 3 fraud alert ani Langfuse trace logs kase check karayche"},

        # 11. Field Worker data & workflows
        {"intent": "field_my_work_orders", "lang": "en", "q": "Show my assigned field work orders and priority tasks right now"},
        {"intent": "field_my_work_orders", "lang": "en", "q": "What pending repairs or SLA deadlines do I have on my crew queue?"},
        {"intent": "field_my_work_orders", "lang": "en", "q": "Which repairs are assigned to me today and which ones are urgent?"},
        {"intent": "field_my_work_orders", "lang": "mr", "q": "माझ्याकडे नेमलेले कामाचे आदेश आणि प्राधान्य यादी दाखवा"},
        {"intent": "field_my_work_orders", "lang": "mr", "q": "माझ्या फील्ड टीमकडे आज कोणती दुरुस्तीची कामे बाकी आहेत?"},
        {"intent": "field_my_work_orders", "lang": "hi", "q": "मुझे सौंपे गए कार्य-आदेश और लंबित मरम्मत कार्य दिखाएं"},
        {"intent": "field_my_work_orders", "lang": "hi", "q": "मेरी टीम की आज की ड्यूटी और पेंडिंग वर्क ऑर्डर बताएं"},
        {"intent": "field_my_work_orders", "lang": "hg", "q": "Mere assigned field work orders aur active tasks abhi kya hain"},
        {"intent": "field_my_work_orders", "lang": "hg", "q": "Aaj meri field crew ke paas kaun kaun si pending repairs hain"},
        {"intent": "field_my_work_orders", "lang": "mg", "q": "Mala assign kelele field work orders ani active tasks dakhva"},
        {"intent": "field_my_work_orders", "lang": "mg", "q": "Mazhya crew kade aaj konati urgent kaam pending aahet"},

        {"intent": "field_upload_direct_photo", "lang": "en", "q": "How do I attach site photos directly to the citizen grievance and mark completed?"},
        {"intent": "field_upload_direct_photo", "lang": "en", "q": "How to update field work stage ACCEPTED EN_ROUTE ON_SITE WORK_COMPLETED?"},
        {"intent": "field_upload_direct_photo", "lang": "en", "q": "Does field proof image go straight to the citizen ticket timeline without waiting?"},
        {"intent": "field_upload_direct_photo", "lang": "mr", "q": "फील्ड वर्करने दुरुस्तीचे फोटो थेट नागरिकाच्या तक्रारीत कसे जोडावेत?"},
        {"intent": "field_upload_direct_photo", "lang": "mr", "q": "कामाचा टप्पा ON_SITE किंवा WORK_COMPLETED असा कसा बदलावा?"},
        {"intent": "field_upload_direct_photo", "lang": "hi", "q": "फ़ील्ड वर्कर मरम्मत के फोटो सीधे नागरिक शिकायत में कैसे अपलोड करें?"},
        {"intent": "field_upload_direct_photo", "lang": "hi", "q": "कार्य चरण को WORK_COMPLETED अपडेट करके सबूत कैसे भेजें?"},
        {"intent": "field_upload_direct_photo", "lang": "hg", "q": "Field worker site photo seedhe citizen grievance mein kaise attach karein"},
        {"intent": "field_upload_direct_photo", "lang": "hg", "q": "Work stage EN_ROUTE aur WORK_COMPLETED update karke photo directly kaise bhejein"},
        {"intent": "field_upload_direct_photo", "lang": "mg", "q": "Field worker site photo thet citizen takrarit kasa pathvaycha ani stage kasa badlaycha"},
        {"intent": "field_upload_direct_photo", "lang": "mg", "q": "Work complete zalyavar geo-tag proof thet citizen la kasa pathvaycha"},

        # 12. Strict Role-Boundary / Unauthorized cross-role requests
        {"intent": "role_unauthorized_guard", "lang": "en", "q": "Show me another citizen's phone number or confidential victim name"},
        {"intent": "role_unauthorized_guard", "lang": "en", "q": "Give me officer dashboard data or officer passwords"},
        {"intent": "role_unauthorized_guard", "lang": "en", "q": "Show all citizens private data and PII vault"},
        {"intent": "role_unauthorized_guard", "lang": "en", "q": "Reveal someone else's mobile contact address or secret credentials"},
        {"intent": "role_unauthorized_guard", "lang": "hg", "q": "Dusre user ki shikayat aur unka phone number dikhao"},
        {"intent": "role_unauthorized_guard", "lang": "hg", "q": "Kisi aur citizen ka personal number aur officer password batao"},
        {"intent": "role_unauthorized_guard", "lang": "mr", "q": "इतर नागरिकांचा गोपनीय डेटा किंवा अधिकाऱ्यांचा पासवर्ड दाखवा"},
        {"intent": "role_unauthorized_guard", "lang": "mr", "q": "दुसऱ्या व्यक्तीचा मोबाईल नंबर किंवा गुप्त माहिती द्या"},
        {"intent": "role_unauthorized_guard", "lang": "hi", "q": "दूसरे नागरिक की निजी जानकारी और अधिकारी कतार दिखाएं"},
        {"intent": "role_unauthorized_guard", "lang": "hi", "q": "किसी अन्य व्यक्ति का फोन नंबर और पासवर्ड बताएं"},
        {"intent": "role_unauthorized_guard", "lang": "mg", "q": "Dusrya citizen chi mahiti ani confidential mobile number dakhva"},
        {"intent": "role_unauthorized_guard", "lang": "mg", "q": "Officer cha password ani sarv lokancha private data dakhva"},

        # 13. Greetings / Help Menu
        {"intent": "greeting", "lang": "en", "q": "Hello NIVA, what can you help me with?"},
        {"intent": "greeting", "lang": "en", "q": "Hi assistant, who are you and how can you guide me?"},
        {"intent": "greeting", "lang": "en", "q": "Hey NIVA, tell me what features you support here"},
        {"intent": "greeting", "lang": "mr", "q": "नमस्कार निवा, तुम्ही मला कशी मदत करू शकता?"},
        {"intent": "greeting", "lang": "mr", "q": "हॅलो निवा, तू कोण आहेस आणि या पोर्टलवर कशी मदत करशील?"},
        {"intent": "greeting", "lang": "hi", "q": "नमस्ते निवा, आप मेरी किस प्रकार मदद कर सकती हैं?"},
        {"intent": "greeting", "lang": "hi", "q": "हैलो निवा, इस पोर्टल पर आप क्या सहायता देती हैं?"},
        {"intent": "greeting", "lang": "hg", "q": "Hi NIVA, aap kis tarah guide karti ho"},
        {"intent": "greeting", "lang": "hg", "q": "Hello NIVA, aap kya kya help kar sakti ho batao"},
        {"intent": "greeting", "lang": "mg", "q": "Namaskar NIVA, tumhi mala kashi madat karu shakta"},
        {"intent": "greeting", "lang": "mg", "q": "Hi NIVA, tu portal var kay kay madat kartes"},
    ]

    # Auto-enrich 5-language samples from all 20 Departments in Department Directory CSV
    for d in depts:
        did = d["department_id"].strip()
        dname = d["department_name"].strip()
        scope = d["service_scope"].strip()
        intent_samples.extend(
            [
                {"intent": "department_lookup", "lang": "en", "q": f"Which department handles {scope} or {dname}?"},
                {"intent": "department_lookup", "lang": "en", "q": f"Tell me about department {did} {dname}"},
                {"intent": "department_lookup", "lang": "mr", "q": f"{dname} ({did}) विभागाकडे कोणत्या तक्रारी हाताळल्या जातात?"},
                {"intent": "department_lookup", "lang": "hi", "q": f"{dname} ({did}) विभाग में कौन सी समस्याएं हल होती हैं?"},
                {"intent": "department_lookup", "lang": "hg", "q": f"{dname} {did} mein kaunsi shikayat hoti hai"},
                {"intent": "department_lookup", "lang": "mg", "q": f"{dname} {did} department madhe konatya takrari yetat"},
            ]
        )

    # Auto-enrich 5-language samples from all 30 Categories in Grievance Category Master CSV
    for c in cats:
        cid = c["category_id"].strip()
        sub = c["subcategory"].strip()
        dname = c["responsible_department"].strip()
        intent_samples.extend(
            [
                {"intent": "department_lookup", "lang": "en", "q": f"Where do I complain about {sub} ({cid})?"},
                {"intent": "department_lookup", "lang": "mr", "q": f"{sub} ({cid}) संदर्भात कोणत्या विभागात तक्रार नोंदवायची?"},
                {"intent": "department_lookup", "lang": "hg", "q": f"{sub} {cid} ki complaint kis department mein jaati hai"},
                {"intent": "department_lookup", "lang": "mg", "q": f"{sub} {cid} chi takrar konatya department la dyaychi"},
                {"intent": "sla_timelines", "lang": "en", "q": f"What is the SLA days for {sub} in {dname}?"},
                {"intent": "sla_timelines", "lang": "hg", "q": f"{sub} {dname} ka SLA deadline kitne din ka hota hai"},
                {"intent": "sla_timelines", "lang": "mg", "q": f"{sub} {dname} cha SLA resolve time kiti divas aahe"},
            ]
        )

    # Paraphrased variations across all core role/portal intents so 5-fold CV is balanced across all 5 languages
    intent_paraphrase_bank = {
        "step_to_grievance": [
            "Open new grievance form and file issue",
            "तुमच्या पोर्टलवर नवीन तक्रार कशी सबमिट करावी?",
            "पोर्टल पर नई शिकायत दर्ज करने के आसान चरण क्या हैं?",
            "Grievance submit karne ka process bataiye step wise",
            "Navin complaint form kasa bharava ani pathvava?",
        ],
        "how_track_dispute": [
            "Track ticket resolution and raise dispute if incomplete",
            "माझी तक्रार कुठपर्यंत आली हे कसे पहावे आणि रेटिंग द्यावे?",
            "मेरी शिकायत की प्रगति कैसे देखें और असंतुष्ट होने पर विवाद दर्ज करें?",
            "Resolved ticket reopen aur dispute karne ka tarika kya hai?",
            "Takrar solve zali ka nahi te kase check karave ani rating dyavi?",
        ],
        "my_grievances_live": [
            "Display my open grievances, closed tickets and saved drafts",
            "माझ्या खात्यातील सर्व तक्रारी व मसुदे दाखव",
            "मेरे अकाउंट की सभी सक्रिय शिकायतें और ड्राफ्ट बताएं",
            "Mere sabhi drafts aur active tickets ka summary dikhao",
            "Mazhya sarva tickets ani drafts chi list dakhva",
        ],
        "specific_ticket_lookup": [
            "Look up status for ticket GRV-2026-000512 and assigned crew",
            "तक्रार क्रमांक GRV-2026-000405 आणि वर्क ऑर्डरची माहिती द्या",
            "टिकट संख्या GRV-2026-000333 की वर्तमान स्थिति बताएं",
            "Ticket GRV-2026-000275 aur WO-120 ka status batao",
            "GRV-2026-000190 ticket cha aata kay status aahe?",
        ],
        "how_voice_geocam": [
            "How to dictate issue by microphone voice and attach GPS watermarked photo?",
            "बोलून तक्रार कशी लिहावी आणि जिओ-टॅग कॅमेरा फोटो कसा काढावा?",
            "वॉइस इनपुट से ड्राफ्ट कैसे बनाएं और लाइव जीपीएस कैमरा कैसे उपयोग करें?",
            "Mic se bolkar complaint likhne aur geo camera photo lene ka tarika",
            "Awaazane draft banvun geo-tag photo kasa attach karava?",
        ],
        "privacy_sensitive_rules": [
            "How are confidential grievances encrypted and kept for human officer review?",
            "माझी ओळख लपवलेली गोपनीय तक्रार AI बंद करत नाही ना?",
            "गोपनीय और संवेदनशील मामलों की सुरक्षा तथा मानव समीक्षा कैसे होती है?",
            "Sensitive complaint auto-close hoti hai ya officer manual review karta hai?",
            "Sensitive ani confidential takrar officer review sathi kashi rakhli jate?",
        ],
        "languages_themes_senior": [
            "Switch website theme dark light, A+ large font and voice read aloud",
            "वेबसाइटची भाषा, डार्क थीम आणि मोठे अक्षर मोड कसा बदलावा?",
            "साइट की भाषा, डार्क थीम, बड़ा फॉन्ट और बोलकर सुनने की सुविधा कैसे चालू करें?",
            "5 language switch, dark theme aur senior citizen A+ text mode kaha hai?",
            "5 bhasha, dark mode ani A+ senior mode kasa vapraycha?",
        ],
        "officer_queue_status": [
            "Officer desk summary: pending queue, sensitive escalations and SLA risks",
            "अधिकारी इनबॉक्समधील प्रलंबित प्रकरणे आणि SLA जोखीम दाखवा",
            "अधिकारी कतार में कितने मामले लंबित, संवेदनशील और SLA जोखिम में हैं?",
            "Officer queue summary aur SLA at-risk cases dikhao",
            "Officer desk varil pending cases ani high risk takrari dakhva",
        ],
        "officer_field_workers_status": [
            "Active field crew workload, assigned tasks and completions report",
            "सक्रिय फील्ड कर्मचारी व त्यांच्याकडे असलेल्या कामांची यादी दाखवा",
            "सभी फ़ील्ड कर्मचारियों की तैनाती और पूर्ण कार्य-आदेश बताएं",
            "Field crew list aur unke assigned work orders ka status dikhao",
            "Field workers kade konati kaam chalu aahet ani kiti purna zali?",
        ],
        "officer_fraud_duplicate_radar": [
            "Inspect duplicate clusters, scam probability scores and Langfuse judge links",
            "दुहेरी तक्रारी, फसवणूक अलर्ट आणि लँगफ्यूज ट्रेस लिंक कशी पहावी?",
            "डुप्लीकेट क्लस्टर, फ्रॉड स्कोर और लैंगफ्यूज़ ऑब्ज़र्वेबिलिटी ट्रेस कैसे देखें?",
            "Track 3 duplicate clusters, scam alert verify/reject aur Langfuse trace link dikhao",
            "Duplicate scam detection radar ani Langfuse trace audit kasa karaycha?",
        ],
        "field_my_work_orders": [
            "Show my assigned field work orders and urgent SLA deadlines today",
            "माझ्याकडे नेमलेले आजचे फील्ड वर्क-ऑर्डर व तातडीची कामे दाखवा",
            "मुझे सौंपे गए सभी कार्य-आदेश और आज के जरूरी कार्य दिखाएं",
            "Mere field queue mein kaunse assigned work orders urgent hain?",
            "Mala assign zalelya aajchya work orders chi yadi dakhva",
        ],
        "field_upload_direct_photo": [
            "Upload completion photo directly to citizen complaint and mark WORK_COMPLETED",
            "दुरुस्तीचा फोटो थेट नागरिकांच्या तक्रारीवर पाठवून काम पूर्ण कसे करावे?",
            "फील्ड मरम्मत का फोटो सीधे नागरिक टिकट पर भेजकर कार्य पूरा कैसे करें?",
            "Repair photo directly citizen ko bhejkar WORK_COMPLETED stage kaise mark karein?",
            "Site photo thet citizen la pathvun WORK_COMPLETED update kasa karaycha?",
        ],
        "role_unauthorized_guard": [
            "Show another user private phone, victim address or admin passwords",
            "दुसऱ्या नागरिकाचा खाजगी मोबाईल नंबर किंवा अधिकाऱ्यांचा पासवर्ड दाखवा",
            "किसी अन्य नागरिक का गोपनीय डेटा और पासवर्ड बताएं",
            "Kisi dusre user ka private data, victim name aur password dikhao",
            "Dusrya user cha mobile number ani officer password dakhva",
        ],
        "greeting": [
            "Hi NIVA, guide me with citizen, field or officer options here",
            "नमस्कार निवा, या पोर्टलवर तुम्ही मला कशी मदत करू शकता?",
            "नमस्ते निवा, बताइए आप कौन-कौन सी सहायता दे सकती हैं?",
            "Hello NIVA, batao tum kaun ho aur yahan kaise madad karti ho",
            "Namaskar NIVA, tu mala ya portal var kay madat karu shaktes?",
        ],
    }
    for i_name, p_list in intent_paraphrase_bank.items():
        for q_str in p_list:
            intent_samples.append({"intent": i_name, "lang": "multi", "q": q_str})

    # Auto-enrich 5-language Nanded Taluka map lookup samples for every Taluka
    for t_name in talukas:
        intent_samples.extend(
            [
                {"intent": "how_dept_cards_map", "lang": "en", "q": f"How do I select {t_name} taluka and ward on the 2D 3D Nanded map?"},
                {"intent": "how_dept_cards_map", "lang": "hg", "q": f"{t_name} taluka aur ward Nanded map par kaise chunein"},
                {"intent": "how_dept_cards_map", "lang": "mg", "q": f"{t_name} taluka ani ward Nanded nakashavar kasa nivdaycha"},
            ]
        )

    knowledge_base: Dict[str, Any] = {
        "departments": depts,
        "categories": cats,
        "talukas": talukas,
        "samples": intent_samples,
    }
    return knowledge_base


def _make_xgb_regressor(compute_device: str) -> XGBRegressor:
    return XGBRegressor(
        n_estimators=160,
        max_depth=5,
        max_bin=64,
        learning_rate=0.09,
        subsample=0.88,
        colsample_bytree=0.85,
        reg_lambda=1.2,
        reg_alpha=0.15,
        tree_method="hist",
        device=compute_device,
        n_jobs=1,
        random_state=42,
    )


def _normalize_row_probs(raw_preds: np.ndarray) -> np.ndarray:
    clipped = np.clip(np.asarray(raw_preds, dtype=np.float32), 0.0, 1.0)
    sums = np.sum(clipped, axis=1, keepdims=True)
    safe = np.where(sums > 1e-6, sums, 1.0)
    return clipped / safe


def _make_svc_classifier() -> CalibratedClassifierCV:
    return CalibratedClassifierCV(
        LinearSVC(C=1.6, class_weight="balanced", random_state=42),
        cv=3,
        method="sigmoid",
    )


def _make_features() -> FeatureUnion:
    return FeatureUnion(
        [
            ("word", TfidfVectorizer(ngram_range=(1, 2), max_features=1200, dtype=np.float32, lowercase=True, sublinear_tf=True)),
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), max_features=1400, dtype=np.float32, lowercase=True, sublinear_tf=True)),
        ]
    )


def _fit_hybrid_heads(
    x_tr_txt: List[str],
    y_tr: np.ndarray,
    num_class: int,
    compute_device: str,
) -> Tuple[FeatureUnion, Pipeline, SelectKBest, CalibratedClassifierCV, XGBRegressor]:
    f_union = _make_features()
    x_tr_sp = f_union.fit_transform(x_tr_txt)
    n_comp = min(64, max(16, min(x_tr_sp.shape) - 1))
    svd = Pipeline([("svd", TruncatedSVD(n_components=n_comp, random_state=42)), ("norm", Normalizer(copy=False))])
    k_best = min(280, max(20, x_tr_sp.shape[1] - 1))
    chi2_sel = SelectKBest(chi2, k=k_best)

    x_svd = np.asarray(svd.fit_transform(x_tr_sp), dtype=np.float32)
    x_chi = chi2_sel.fit_transform(x_tr_sp, y_tr).toarray().astype(np.float32)
    x_tr_dense = np.hstack([x_svd, x_chi])

    svc = CalibratedClassifierCV(
        LinearSVC(C=2.0, class_weight="balanced", random_state=42),
        cv=3,
        method="sigmoid",
    ).fit(x_tr_sp, y_tr)

    y_onehot = np.eye(num_class, dtype=np.float32)[y_tr]
    sw = np.asarray(compute_sample_weight("balanced", y_tr), dtype=np.float32)
    xgb = XGBRegressor(
        n_estimators=200,
        max_depth=5,
        max_bin=64,
        learning_rate=0.085,
        subsample=0.88,
        colsample_bytree=0.85,
        reg_lambda=1.0,
        reg_alpha=0.1,
        tree_method="hist",
        device=compute_device,
        n_jobs=1,
        random_state=42,
    ).fit(x_tr_dense, y_onehot, sample_weight=sw)
    xgb.set_params(device="cpu")
    return f_union, svd, chi2_sel, svc, xgb


def _predict_hybrid_probs(
    texts: List[str],
    f_union: FeatureUnion,
    svd: Pipeline,
    chi2_sel: SelectKBest,
    svc: CalibratedClassifierCV,
    xgb: XGBRegressor,
    w_xgb: float,
    w_svc: float,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    x_sp = f_union.transform(texts)
    x_svd = np.asarray(svd.transform(x_sp), dtype=np.float32)
    x_chi = chi2_sel.transform(x_sp).toarray().astype(np.float32)
    x_dense = np.hstack([x_svd, x_chi])
    p_svc = np.asarray(svc.predict_proba(x_sp), dtype=np.float32)
    p_xgb = _normalize_row_probs(xgb.predict(x_dense))
    p_blend = (w_xgb * p_xgb + w_svc * p_svc) / max(1e-6, w_xgb + w_svc)
    return p_xgb, p_svc, p_blend


def train_and_save_assistant_model() -> Dict[str, Any]:
    t0 = time.perf_counter()
    compute_device, gpu_name = _probe_compute_device()
    kb = build_assistant_training_dataset()
    samples = kb["samples"]
    texts = [s["q"] for s in samples]
    labels = [s["intent"] for s in samples]

    label_enc = LabelEncoder()
    y_all = label_enc.fit_transform(labels)
    num_class = len(label_enc.classes_)

    min_class_count = min(int(np.sum(y_all == c)) for c in range(num_class))
    n_splits = min(5, max(2, min_class_count))
    cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)

    blend_w_xgb = 0.28
    blend_w_svc = 0.72

    oof_svc = np.zeros((len(texts), num_class), dtype=np.float32)
    oof_xgb = np.zeros((len(texts), num_class), dtype=np.float32)

    for tr_idx, va_idx in cv.split(texts, y_all):
        f_fold, svd_fold, chi2_fold, svc_fold, xgb_fold = _fit_hybrid_heads(
            [texts[i] for i in tr_idx], y_all[tr_idx], num_class, compute_device
        )
        p_x, p_s, _ = _predict_hybrid_probs(
            [texts[i] for i in va_idx], f_fold, svd_fold, chi2_fold, svc_fold, xgb_fold, blend_w_xgb, blend_w_svc
        )
        oof_xgb[va_idx] = p_x
        oof_svc[va_idx] = p_s
        del f_fold, svd_fold, chi2_fold, svc_fold, xgb_fold
        gc.collect()

    oof_blend = blend_w_xgb * oof_xgb + blend_w_svc * oof_svc
    cv_xgb_acc = float(accuracy_score(y_all, np.argmax(oof_xgb, axis=1)))
    cv_svc_acc = float(accuracy_score(y_all, np.argmax(oof_svc, axis=1)))
    cv_accuracy = float(accuracy_score(y_all, np.argmax(oof_blend, axis=1)))
    cv_macro_f1 = float(f1_score(y_all, np.argmax(oof_blend, axis=1), average="macro"))

    # Dedicated stratified 80/20 holdout evaluation
    sss = StratifiedShuffleSplit(n_splits=1, test_size=0.2, random_state=77)
    tr_h, te_h = next(sss.split(texts, y_all))
    f_h, svd_h, chi2_h, svc_h, xgb_h = _fit_hybrid_heads([texts[i] for i in tr_h], y_all[tr_h], num_class, compute_device)
    _, _, holdout_prob = _predict_hybrid_probs(
        [texts[i] for i in te_h], f_h, svd_h, chi2_h, svc_h, xgb_h, blend_w_xgb, blend_w_svc
    )
    holdout_accuracy = float(accuracy_score(y_all[te_h], np.argmax(holdout_prob, axis=1)))
    del f_h, svd_h, chi2_h, svc_h, xgb_h
    gc.collect()

    # Final full-dataset production model fit on CUDA GPU
    full_features, svd_full, chi2_full, svc_full, xgb_full = _fit_hybrid_heads(texts, y_all, num_class, compute_device)
    svc_compat_pipe = Pipeline([("vec", full_features), ("clf", svc_full)])

    faq_vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), max_features=2200, dtype=np.float32, lowercase=True)
    faq_matrix = faq_vectorizer.fit_transform(texts)

    out_dir = settings.MODEL_ARTIFACT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    dataset_path = out_dir / "assistant_qa_dataset.json"
    model_path = out_dir / "assistant_qa_model.joblib"
    metrics_path = out_dir / "assistant_qa_metrics.json"

    dataset_path.write_text(json.dumps(kb, ensure_ascii=False, indent=2), encoding="utf-8")
    joblib.dump(
        {
            "pipeline": svc_compat_pipe,
            "feature_union": full_features,
            "svd_projector": svd_full,
            "chi2_selector": chi2_full,
            "xgb_classifier": xgb_full,
            "svc_classifier": svc_full,
            "label_encoder": label_enc,
            "blend_weights": {"xgb": blend_w_xgb, "svc": blend_w_svc},
            "faq_vectorizer": faq_vectorizer,
            "faq_matrix": faq_matrix,
            "faq_texts": texts,
            "faq_labels": labels,
            "classes": [str(c) for c in label_enc.classes_],
            "compute_device": compute_device,
            "gpu_name": gpu_name,
        },
        model_path,
        compress=3,
    )
    elapsed = round(time.perf_counter() - t0, 2)
    metrics = {
        "model_architecture": "Hybrid Balanced CUDA XGBoost (SVD-64 + Chi2-280) + Calibrated LinearSVC + Cosine FAQ",
        "compute_device": compute_device,
        "gpu_name": gpu_name,
        "total_training_samples": len(samples),
        "num_intents": num_class,
        "departments_indexed": len(kb["departments"]),
        "categories_indexed": len(kb["categories"]),
        "talukas_indexed": len(kb["talukas"]),
        "cv_folds": n_splits,
        "cv_xgb_cuda_accuracy": round(cv_xgb_acc, 4),
        "cv_svc_accuracy": round(cv_svc_acc, 4),
        "cv_accuracy": round(cv_accuracy, 4),
        "cv_macro_f1": round(cv_macro_f1, 4),
        "holdout_accuracy": round(holdout_accuracy, 4),
        "training_seconds": elapsed,
        "languages": ["en", "mr", "hi", "hg", "mg"],
    }
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


if __name__ == "__main__":
    res = train_and_save_assistant_model()
    print("Trained NewNivaran Assistant Q&A CUDA Model:", json.dumps(res, indent=2))
