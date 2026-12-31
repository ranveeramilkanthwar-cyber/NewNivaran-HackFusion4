# Installation & Running Guide — NewNivaran

## Prerequisites
- **Python 3.11+** (recommended; tested on Python 3.11)
- **Node.js 18+** *(optional — only needed for JS syntax checks)*
- **Docker** *(optional — for containerized deployment)*
- **Git**

---

## Option 1: Local Development Setup (Recommended)

```bash
# 1. Navigate to Backend folder
cd Team_NewNivaran/01_Source_Code/Backend

# 2. Create & activate virtual environment
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux / macOS:
source .venv/bin/activate

# 3. Install Python dependencies
pip install --upgrade pip
pip install -r requirements.txt

# 4. Create .env from template (add optional Gemini/Telegram/Langfuse keys)
cp .env.example .env

# 5. Start the FastAPI server (auto-initializes DB, seeds 800 CSV rows & reconciles duplicate groups)
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Open in browser:
- **Intro Page:** `http://localhost:8000/`
- **Citizen Auth:** `http://localhost:8000/citizen/auth`
- **Submit Grievance:** `http://localhost:8000/submit`
- **Officer Login:** `http://localhost:8000/officer/login`
- **Field Worker Login:** `http://localhost:8000/field/login`
- **Architecture, RAG & Langfuse Diagrams:** `http://localhost:8000/traces`
- **Health Check:** `http://localhost:8000/healthz`

*(On Windows, if OpenBLAS prints a memory warning during heavy ML/pytest runs, set `$env:OPENBLAS_NUM_THREADS='1'`.)*

---

## Option 2: Docker Deployment

From `Team_NewNivaran/01_Source_Code/Other_Files/` (or repository root containing `Dockerfile` & `railway.toml`):

```bash
docker build -t newnivaran:latest .
docker run -p 8000:8000 --env-file 01_Source_Code/Backend/.env newnivaran:latest
```

Or use `01_Source_Code/Backend/docker-compose.yml` for multi-service orchestration.

---

## Option 3: Railway Cloud Production
The live evaluation deployment runs on Railway with managed PostgreSQL:
- **Live URL:** https://newnivaran-web-production.up.railway.app
- **Healthcheck path:** `/healthz`
- Set environment variables listed in [`Environment_Configuration.md`](./Environment_Configuration.md) inside the Railway service dashboard.

---

## Running the Automated Test Suite

```bash
cd Team_NewNivaran/01_Source_Code/Backend
# Windows PowerShell:
$env:OPENBLAS_NUM_THREADS='1'
$env:SKIP_STARTUP_ML_TRAIN='1'
pytest -q
```
