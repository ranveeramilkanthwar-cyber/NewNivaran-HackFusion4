# Environment Configuration Reference

Copy `01_Source_Code/Backend/.env.example` to `01_Source_Code/Backend/.env` and fill values as needed. **Never commit `.env` with real API keys to GitHub.**

| Variable | Required? | Default / Fallback | Purpose |
|----------|-----------|--------------------|---------|
| `APP_ENV` | Optional | `development` (`production` on Railway) | Controls Swagger `/docs` exposure and startup optimizations |
| `SCALE_MODE` | Optional | `demo` | `demo` uses in-memory cache + local ChromaDB; `production` enables Redis/Qdrant overrides |
| `DATABASE_URL` | Optional | Local SQLite (`sqlite+aiosqlite:///./newnivaran.db`) | PostgreSQL connection URL for cloud production (`postgresql+asyncpg://...`) |
| `APP_SECRET_KEY` | Recommended | Auto-generated in dev | Signing secret for JWT tokens (separate Citizen & Officer scopes) |
| `PII_VAULT_MASTER_KEY` | Recommended | Auto-derived in dev | AES-256-GCM master key encrypting citizen identities & drafts |
| `OFFICER_BOOTSTRAP_PASSWORD` | Recommended | Set securely in production | Initial bootstrap password for demo officer & field worker accounts |
| `OFFICER_ACCOUNT_PASSWORDS_JSON` | Optional | Empty | JSON map for per-account password overrides |
| `GEMINI_API_KEY` | Optional (External) | Deterministic/ML fallback | Enables **Gemini 3.5 Flash-Lite** 70% photo-vs-complaint verification & Officer comparative priority ranking |
| `GROQ_API_KEY` | Optional (External) | Deterministic/ML fallback | Optional fast LLM fallback for multilingual drafting |
| `TELEGRAM_BOT_TOKEN` | Optional (External) | Disabled (queued/demo mode) | Enables private per-user Telegram OTP verification and live status/photo alerts |
| `TWILIO_ACCOUNT_SID` | Optional (External) | Disabled (fallback) | Twilio Account SID for WhatsApp OTP, status/photo alerts & 2-way intake |
| `TWILIO_AUTH_TOKEN` | Optional (External) | Disabled | Twilio Account Auth Token (REST auth + `X-Twilio-Signature` HMAC validation) |
| `TWILIO_API_KEY_SID` | Optional (External) | Disabled | Twilio API Key SID (`SK...`) alternative to Auth Token for REST calls |
| `TWILIO_API_KEY_SECRET` | Optional (External) | Disabled | Twilio API Key Secret paired with `TWILIO_API_KEY_SID` |
| `TWILIO_WHATSAPP_FROM` | Optional (External) | Disabled | Twilio WhatsApp sender (`whatsapp:+14155238886` sandbox or approved live sender) |
| `TWILIO_WHATSAPP_MODE` | Optional | `sandbox` | `sandbox` (plain Body+Media) or `production` (approved Meta `ContentSid` templates) |
| `TWILIO_WHATSAPP_SANDBOX_JOIN_CODE` | Optional | Empty | Sandbox join phrase (e.g. `join word-word`) shown in Citizen Profile UI |
| `TWILIO_WHATSAPP_OTP_CONTENT_SID` | Optional | Empty | Meta-approved Twilio Content Template SID for production OTP delivery |
| `TWILIO_WHATSAPP_STATUS_CONTENT_SID` | Optional | Empty | Meta-approved Twilio Content Template SID for production ticket updates |
| `TWILIO_WHATSAPP_VALIDATE_SIGNATURE` | Optional | `true` | Validates inbound Twilio `POST /api/v1/whatsapp/webhook` requests via HMAC-SHA1 |
| `LANGFUSE_PUBLIC_KEY` | Optional (External) | Built-in SHA-256 Ledger | Langfuse v5 public project key / ID for cloud OpenTelemetry tracing |
| `LANGFUSE_SECRET_KEY` | Optional (External) | Built-in SHA-256 Ledger | Langfuse v5 secret key for cloud OpenTelemetry tracing |
| `LANGFUSE_HOST` | Optional | `https://cloud.langfuse.com` | Langfuse host (`https://us.cloud.langfuse.com` for US Cloud) |
| `LANGFUSE_BASE_URL` | Optional | Matches `LANGFUSE_HOST` | Alias checked by Langfuse SDK v5 |
| `LANGFUSE_PUBLIC_PROJECT_URL` | Optional | `https://cloud.langfuse.com` | Project URL linked from `/traces` **"Open Langfuse ↗"** button |
| `WEBHOOK_BASE_URL` | Optional | Mock dispatch (`DISPATCHED_MOCK`) | External department/n8n webhook URL for work orders |
| `WEBHOOK_ALLOWED_HOSTS` | Optional | `webhook.site,localhost,127.0.0.1` | SSRF allow-list for outbound webhooks |
| `WEBHOOK_HMAC_SECRET` | Recommended | Demo secret | HMAC-SHA256 signing secret for webhook payloads |
| `DUPLICATE_WINDOW_HOURS` | Optional | `168` (7 days) | Default duplicate clustering window |
| `DUPLICATE_SIMILARITY_THRESHOLD` | Optional | `0.58` | Minimum multi-factor similarity score to auto-group duplicates |
| `REDIS_URL` | Optional | In-memory TTL cache | Production Redis cache URL |
| `QDRANT_URL` | Optional | Local ChromaDB | Optional external Qdrant vector DB URL |
| `SKIP_STARTUP_ML_TRAIN` | Optional | `0` | Set to `1` during tests/fast boot when `.joblib` artifacts already exist |
| `OPENBLAS_NUM_THREADS` | Optional | OS default | Set to `1` on Windows to prevent OpenBLAS thread memory spikes |

## External Credentials Status (Important for Evaluators)
- The **live Railway deployment** already has `GEMINI_API_KEY`, `TELEGRAM_BOT_TOKEN`, PostgreSQL `DATABASE_URL`, and `LANGFUSE_*` US Cloud credentials configured securely as Railway environment variables (never stored in GitHub). Optional `TWILIO_*` WhatsApp env vars work identically in Railway for Sandbox or Production templates.
- If evaluators run locally **without** those keys, the app still starts and passes all core flows using local SQLite, ChromaDB, trained XGBoost/LinearSVC `.joblib` models, and the built-in SHA-256 audit ledger.
