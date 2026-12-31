# NewNivaran — Policy-Gated Agentic Grievance Redressal System

> **HackFusion 4.0 Submission** • Nanded District Civic Redressal Platform  
> **Live Deployment:** https://newnivaran-web-production.up.railway.app  
> **Live Architecture & Langfuse Diagrams:** https://newnivaran-web-production.up.railway.app/traces  
> **Langfuse US Cloud Observability (Root Traces):** https://us.cloud.langfuse.com/project/cmyaf5nbj03ukad0mvbeh466i/traces?filter=isRootObservation%3Bboolean%3B%3B%3D%3Btrue

NewNivaran is a multilingual (Marathi, Hindi, Hinglish, Minglish & English), policy-gated, 6-agent AI grievance redressal platform built for Nanded District. Citizens report civic issues via voice, chat, or geo-tagged camera; **LangGraph + ChromaDB RAG + Gemini 3.5 Flash-Lite + XGBoost ML** classify, check authenticity, group duplicates across GPS radius & lane/landmarks, prioritize cases descending, enforce strict deterministic policy gates, and dispatch shared work orders directly to Field Workers with real-time SSE & Telegram updates.

---

## Core Features
- **5-Language Conversational & Voice Intake:** Marathi, Hindi, Hinglish, Minglish, and English with auto-translation and a guided **NIVA** civic assistant.
- **Department Auto-Lock:** Once a typed or spoken grievance classifies to a category & department, the department is automatically locked on both frontend (`/submit`, `/submit/voice`) and backend (`POST /api/grievances`). Manual department selection is allowed only when no grievance category matches yet.
- **8-Factor Duplicate Detection & Grouping:** Exact GPS Haversine radius (`100m–2km`), H3 Res-9 micro-cell (~175m) & Res-7 zone, specific lane/gali/landmark match + conflict guards, Ward/Area isolation (`CIDCO ≠ Vazirabad`, `Ward 1 ≠ Ward 2`), 64-bit photo `dHash`, multilingual TF-IDF + XGBoost pair model, strict department/category separation, and configurable time window (`24h–30d`). Only **1 Main Group Problem** goes to the Officer Queue and **1 shared WorkOrder** to the Field Worker — while crew updates, site photos, SLA edits, and solutions sync to every duplicate citizen ticket.
- **Officer Human-in-the-Loop Controls:** Adjustable Radius/Window grouping bar, match-factor chips, **1-click Split**, **Manual Merge**, live **No-Code SLA Days Editor**, and **Gemini Comparative Priority Ranking (High → Low)**.
- **Gemini Multimodal Image Verification (70% Threshold):** Compares attached/geo-tagged photos against the grievance text; flags fake/unrelated images (`< 70%`) and auto-resolves with guidance to re-submit a genuine photo.
- **Zero-Trust Privacy & Observability:** AES-256-GCM PII vault, HMAC-SHA256 phone blind indexing, Argon2id password hashing, separate Citizen/Officer/Field JWT auth, SHA-256 hash-chained `audit_logs`, and live **Langfuse v5 OpenTelemetry** tracing (`_SafeLangfuseSession`).

---

## All 7 HackFusion 4.0 Extensions Implemented

| # | Extension | Key Implementation Files | Verification |
|---|-----------|--------------------------|--------------|
| **01** | **Live Policy & Schema Changes (V2–V4, No Restart)** | `app/policy/live_engine.py`, `app/api/v1_extensions.py`, `app/api/v1_officer.py` (`PATCH .../sla`), `policy_updates/` | Hot-swaps `V2→V4`, rejects `invalid_V3` keeping prior rules active, recalculates SLA from original submission date, idempotent work-order key. |
| **02** | **Adversarial Inputs & Prompt Injection Defense** | `app/security/prompt_guard.py`, `app/security/pii_vault.py`, `app/agents/intake_agent.py` | Quarantine log (`security_incidents`), strips injection/privilege-escalation phrases while keeping the genuine complaint moving safely; masks PII in UI & traces. |
| **03** | **Department Dependencies & Hand-Off Loops (DAG)** | `app/agents/dag_planner.py`, `app/api/v1_extensions.py` | Multi-team linked `grievance_tasks` (`READY`/`BLOCKED`), parallel execution (Water + Electricity) while Road waits, loop detection stops ping-pong transfers & alerts senior officer. |
| **04** | **Field Verification & Anti-Spoofing Forensics** | `app/agents/media_forensics.py`, `app/agents/image_verifier.py` | Checks EXIF location/time, SHA-256 reuse, perceptual dHash crop/copy, Gemini Vision 70% relevance check; uncertain evidence goes to human review (never proves repair alone). |
| **05** | **Silent Citizens & Poor Connectivity** | `app/workers/silence_monitor.py`, `app/static/js/offline_outbox.js` | Encrypted drafts (`CitizenDraft`), reminder tracking (`FollowupTracker`), silence never auto-confirms closure, idempotent offline queue retries produce **1 grievance & 1 ID**. |
| **06** | **Recurring Hotspots & Possible Root Causes** | `app/agents/hotspot_rootcause_agent.py`, `app/api/v1_radar.py` | Separates chronic returning issues (21+ days post-repair) from single-incident bursts; cites IDs, dates & locations; proposes preventive inspection for officer review. |
| **07** | **Reopening & Escalating Missed Deadlines** | `app/workers/escalation_fsm.py`, `app/core/clock.py` | Citizen dispute reopens same `grievance_id`; escalates exactly-once `L1 → L2 → L3` preserving original age & prior deadlines; flags human intervention when L3 misses SLA. |

---

## Technology Stack

- **Backend:** Python 3.11+, FastAPI, Uvicorn, Pydantic Settings, SQLModel, SQLAlchemy Async (`asyncpg` / `aiosqlite`)
- **AI, Agents & RAG:** LangGraph (`StateGraph`), LangChain Core, Google Gemini (`google-genai` `gemini-3.5-flash-lite`), ChromaDB (384-d vectors) + TF-IDF Hybrid Search, Groq fallback
- **ML & Spatial:** XGBoost, scikit-learn (`LinearSVC`, `LogisticRegression`, TF-IDF), Pillow (perceptual `dHash`), Uber `h3` v4 (Res-7 & Res-9), NumPy/Pandas
- **Observability & Audit:** Langfuse v5 OpenTelemetry (`_SafeLangfuseSession`), LangSmith optional, built-in SHA-256 hash-chained `audit_logs`, public architecture view (`/traces`)
- **Security:** AES-256-GCM (`cryptography`), Argon2id (`argon2-cffi`), PyJWT, SSRF-guarded HMAC-SHA256 webhooks, rate limiting
- **Frontend:** Responsive Stitch HTML5 + Tailwind CSS + Vanilla JS (`stitch_bridge.js`, `i18n_bundle.js`, `nanded_map.js`, `leaflet_live_map.js`, `geo_camera.js`, `offline_outbox.js`, `assistant_widget.js`)
- **Notifications & Hosting:** Telegram Bot API + **Twilio WhatsApp (Sandbox & Production templates, 2-way complaint/tracking webhook, OTP & signed image alerts)**, Docker, Railway Cloud PostgreSQL

---

## Required Folder Structure
- `01_Source_Code/Frontend/` — All 27+ Citizen, Officer, Field Worker HTML screens & assets
- `01_Source_Code/Backend/` — FastAPI server, 6-agent LangGraph pipeline, ML models, scripts, tests, Dockerfile
- `01_Source_Code/Database/` — SQLModel tables, async session, repository, media store, vector store, seeder & schema doc
- `01_Source_Code/Other_Files/` — Deployment configs (`Dockerfile`, `railway.toml`), `policy_updates/` (`V2`–`V4` + `invalid_V3`), 3 CSV datasets
- `02_Documentation/` — `README.md`, `Project_Overview.pdf`, `Architecture_Diagram.png`
- `03_Demo/Screenshots/` — Live portal & architecture screenshots
- `04_Test_Cases/` — `Test_Cases.pdf` & `Sample_Test_Data/`
- `05_Presentation/` — `Project_Presentation.pptx`
- `06_Setup_Instructions/` — `Installation_Guide.md`, `Requirements.txt`, `Environment_Configuration.md`
- `07_Zip_Archives/` — Clean folderwise downloadable ZIP archives (`01_Source_Code.zip` .. `06_Setup_Instructions.zip`)
- `Team_NewNivaran_Complete_Project.zip` — Complete secret-free project bundle in single ZIP format

---

## Incomplete / External-Credential-Dependent Features
- **Full Fallback Mode:** Without external keys, NewNivaran still boots and runs locally with deterministic/ML routing, SQLite async DB, built-in SHA-256 audit ledger, and simulated notifications.
- **External Credentials Required for Cloud Integrations:**
  - `GEMINI_API_KEY` — Enables Gemini 3.5 Flash-Lite photo-vs-complaint verification (70% threshold) and cross-queue comparative priority ranking.
  - `TELEGRAM_BOT_TOKEN` — Enables real per-citizen Telegram OTP delivery and live status/photo notifications.
  - `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_WHATSAPP_FROM` — Enables Twilio WhatsApp OTP, signed media alerts & 2-way complaint/tracking webhook (`POST /api/v1/whatsapp/webhook`) in `sandbox` or `production` template mode.
  - `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` — Enables live cloud export of 6-agent OpenTelemetry spans to Langfuse.
  - `DATABASE_URL` — Leave unset for local SQLite; set to PostgreSQL URL for production deployment.
  - `REDIS_URL` / `QDRANT_URL` — Optional scale overrides (defaults to in-memory cache + ChromaDB).
- **Simulated Government Webhooks:** Department dispatch webhooks default to signed local mock dispatch (`DISPATCHED_MOCK`) unless `WEBHOOK_BASE_URL` is configured to a real departmental endpoint.

---

## Quick Start
See [`06_Setup_Instructions/Installation_Guide.md`](../06_Setup_Instructions/Installation_Guide.md) and [`06_Setup_Instructions/Environment_Configuration.md`](../06_Setup_Instructions/Environment_Configuration.md).

```bash
cd 01_Source_Code/Backend
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # Fill optional API keys
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
