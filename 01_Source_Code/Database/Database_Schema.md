# NewNivaran — Database Schema & Persistence Layer

- **ORM:** SQLModel + SQLAlchemy Async (`app/db/session.py`)
- **Production Engine:** PostgreSQL (Railway Cloud via `asyncpg`)
- **Local Demo Engine:** SQLite Async (`aiosqlite`)
- **Vector Store:** ChromaDB (384-d embeddings) + TF-IDF Hybrid Cosine Index (`vector_store.py`)

## Core Tables (`models.py`)

| Table | Primary Key | Purpose |
|-------|-------------|---------|
| `categories` | `category_id` | Category Master & live policy rules (SLA days, `sensitive`, `identity_hiding`, `required_fields`, `evidence_mode`, `escalation_hours`) |
| `departments` | `department_id` | Nanded department directory (20 V1 → 28 V2–V4), jurisdiction mapping & webhook IDs |
| `incident_groups` | `incident_group_id` | Same-area/radius/lane/department duplicate groups (`linked_ticket_count`, `h3_cell_index`, `cluster_status`, `holistic_priority_score`) |
| `grievances` | `grievance_id` | Every citizen ticket with status, SLA due date, priority, escalation level, cluster link, `structured_draft_json` (`duplicate_match_evidence`, `gemini_triage`, `field_evidence`, `trace_spans`) |
| `pii_vault` | `vault_id` | Isolated AES-256-GCM encrypted reporter identity for sensitive/identity-hiding cases |
| `audit_logs` | `log_id` | Tamper-evident SHA-256 hash-chained AI & officer ledger (`prev_hash` → `record_hash`, `langfuse_span_id`) |
| `work_orders` | `work_order_id` | Shared Field Worker dispatch orders synced across all citizens in a duplicate group |
| `notification_logs` | `notif_id` | Localized citizen updates (WhatsApp/Telegram/Email log) |
| `citizen_users` | `citizen_id` | Registered citizens with Argon2id passwords & HMAC-SHA256 blind-indexed mobile numbers |
| `telegram_bindings` | `phone_hmac` | Zero-PII encrypted per-user private Telegram chat binding |
| `whatsapp_bindings` | `phone_hmac` | Zero-PII encrypted per-user Twilio WhatsApp opt-in/mode binding (`sandbox`/`production`) |
| `whatsapp_sessions` | `phone_hmac` | Zero-PII AES-256-GCM encrypted interactive WhatsApp draft & 5-language state (`IDLE`, `DRAFT_REVIEW`, etc.) |
| `citizen_drafts` | `draft_id` | AES-256-GCM encrypted unfinished drafts (Extension 05 offline/resume support) |
| `officer_users` | `user_id` | ABAC-scoped Duty Officers, Supervisors, Nodal Admins, Sensitive Liaison & Field Workers |
| `assistant_chat_messages` | `msg_id` | Per-user encrypted NIVA assistant chat history |
| `media_assets` | `attachment_key` | Persistent DB binary storage for citizen & field-worker photos/videos + `geo_tag_json` |

## Extension 1–7 Tables

| Table | Extension | Purpose |
|-------|-----------|---------|
| `policy_snapshots` | Ext 01 | Immutable live policy versions (`V1`–`V4`) with SHA-256 bundle hash |
| `local_rules` | Ext 01 | Taluka/category overrides for department, SLA & review requirement |
| `field_definitions` | Ext 01 | Dynamic schema form questions added live without restart |
| `policy_version_logs` | Ext 01 | Rollout & error audit log (tracks rejected `invalid_V3`) |
| `security_incidents` | Ext 02 | Quarantine log of blocked prompt injections & privilege-escalation attempts |
| `grievance_tasks` | Ext 03 | Multi-department DAG sub-tasks (`READY`, `BLOCKED`, `IN_PROGRESS`, `COMPLETED`) |
| `task_handoff_logs` | Ext 03 | Department transfer history for ping-pong loop detection |
| `media_forensics` | Ext 04 | EXIF, SHA-256 reuse, perceptual `dHash` & verification verdicts |
| `followup_trackers` | Ext 05 | Silent citizen reminders (silence never auto-confirms closure) |
| `idempotency_keys` | Ext 05 | Ensures offline retries produce exactly 1 grievance & 1 ID |
| `preventive_inspection_proposals` | Ext 06 | Chronic recurring hotspot root-cause proposals for officer review |
| `escalation_events` | Ext 07 | Exactly-once `L1 → L2 → L3` escalation history preserving original age & deadlines |

## Security & Rolling-Deploy Design
- `app/db/session.py` uses PostgreSQL read-only `information_schema.columns` / `pg_indexes` checks with `SET LOCAL lock_timeout = '5s'` so rolling deploys never deadlock.
- All citizen/sensitive PII is encrypted at rest via AES-256-GCM before persisting.
