# NewNivaran Backend (`newnivaran_backend`)

Standalone Python 3.11 + FastAPI backend for **NewNivaran — Agentic Grievance Redressal System** (HackFusion 4.0, Team Alchemists).

## Separated Frontend / Backend Folder Architecture

```text
M:\Hackfusion 4\
├── stitch_newnivaran_ai_grievance_redressal\   # Standalone 20-page Stitch Frontend
│   ├── 00a_animated_website_intro\code.html
│   ├── ...
│   ├── 11_officer_profile_webhook_settings\code.html
│   └── newnivaran_design_system.md
│
├── newnivaran_backend\                         # Standalone Python Backend (this folder)
│   ├── app\
│   │   ├── main.py                             # FastAPI entry, Zero-Trust headers, /static & /stitch-assets
│   │   ├── config.py                           # Resolves FRONTEND_DIR & HackFusion CSV paths
│   │   ├── api\
│   │   │   ├── pages.py                        # Serves & rewrites all 20 Stitch pages + injects bridge JS
│   │   │   ├── v1_public.py                    # /api/categories, /api/departments, /api/grievances/history, /api/v1/public/stats
│   │   │   ├── v1_intake.py                    # Multilingual ASR/draft + confirm gate + file uploads + /api/grievances
│   │   │   ├── v1_grievances.py                # Ticket detail, live SSE stream, citizen confirm & dispute reopen
│   │   │   ├── v1_officer.py                   # Auth, ABAC queue, explainability, audited unmask, after-photo hint, calibration
│   │   │   └── v1_radar.py                     # H3 clusters, predictive SLA radar, 16-taluka analytics, SHA-256 audit & webhooks
│   │   ├── agents\                             # 6 Agentic Capabilities + Groq/Gemini + Langfuse + scikit-learn SLA
│   │   ├── db\                                 # SQLite/Postgres + AES-256 PII Vault + ChromaDB hybrid RAG
│   │   ├── security\                           # Argon2/JWT auth, RBAC+ABAC, PII vault, prompt guard, SSRF guard, rate limit
│   │   ├── workers\                            # SSE broker & background 6-agent pipeline
│   │   └── static\js\stitch_bridge.js          # Full live API/SSE hydration for all 20 Stitch pages
│   ├── scripts\                                # seed_database.py, train_sla_model.py, verify_e2e.py
│   ├── tests\                                  # Pytest unit, security & E2E suites
│   ├── workflows\                              # n8n dispatch JSON + fallback simulator
│   └── .venv\                                  # Managed Python 3.11 environment
│
├── department_directory.csv                    # 20 Nanded departments (D001-D020)
├── grievance_category_master.csv               # 30 categories (C001-C030, policy source of truth)
└── mock_grievance_history.csv                  # 800 synthetic historical grievances (GRV-00001-GRV-00800)
```

## Quick Start

From `M:\Hackfusion 4\newnivaran_backend`:

```powershell
# 1. Seed SQLite DB, build ChromaDB index & train SLA predictor (if not yet generated)
.\.venv\Scripts\python.exe -m scripts.seed_database
.\.venv\Scripts\python.exe -m scripts.train_sla_model

# 2. Run automated test suite
.\.venv\Scripts\pytest.exe -v

# 3. Start backend + live Stitch frontend server
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

Open:
- Animated Intro: `http://127.0.0.1:8000/`
- Citizen Hub: `http://127.0.0.1:8000/home`
- Voice / Chat Grievance Intake: `http://127.0.0.1:8000/submit`
- Live SSE Ticket Tracker: `http://127.0.0.1:8000/track`
- Officer Command Login: `http://127.0.0.1:8000/officer/login`
- Interactive OpenAPI Docs: `http://127.0.0.1:8000/docs`
