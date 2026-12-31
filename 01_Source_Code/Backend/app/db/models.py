from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
import uuid
from sqlalchemy import Column, DateTime, LargeBinary
from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Department(SQLModel, table=True):
    """Seeded strictly from department_directory.csv (D001..D020)."""

    __tablename__ = "departments"

    department_id: str = Field(primary_key=True, max_length=16)
    department_name: str = Field(index=True)
    service_scope: str = ""
    jurisdiction_type: str = "District-wide"
    jurisdiction_mapping: str = ""
    contact_email_demo: str = ""
    contact_channel: str = "Mock email + mock webhook"
    mock_webhook_id: str = ""
    webhook_url: Optional[str] = None
    is_real_contact: bool = False
    notes: str = ""


class Category(SQLModel, table=True):
    """Seeded strictly from grievance_category_master.csv (C001..C030). Policy Source of Truth."""

    __tablename__ = "categories"

    category_id: str = Field(primary_key=True, max_length=16)
    category: str = Field(index=True)
    subcategory: str = Field(index=True)
    responsible_department_id: str = Field(foreign_key="departments.department_id", index=True)
    responsible_department: str = ""
    default_assignee: str = ""
    sla_days: int = 5
    sensitive: bool = Field(default=False, index=True)
    identity_hiding: bool = Field(default=False, index=True)
    default_priority: str = "MEDIUM"
    auto_resolution_allowed: bool = True
    policy_note: str = ""
    required_fields: str = ""
    evidence_mode: str = "standard"
    escalation_hours: str = "24|12"


class IncidentGroup(SQLModel, table=True):
    """Root incident cluster grouping duplicate reports while preserving every GRV-ID."""

    __tablename__ = "incident_groups"

    incident_group_id: str = Field(primary_key=True, max_length=32)
    category_id: Optional[str] = Field(default=None, foreign_key="categories.category_id", index=True)
    department_id: Optional[str] = Field(default=None, foreign_key="departments.department_id")
    broad_location_taluka: str = Field(default="Nanded", index=True)
    h3_cell_index: str = Field(default="", index=True)
    canonical_summary: str = ""
    cluster_status: str = Field(default="OPEN", index=True)  # OPEN | CONFIRMED | DISPATCHED | CLOSED
    linked_ticket_count: int = 1
    holistic_priority_score: float = 0.0
    severity_score: float = 0.5
    urgency_score: float = 0.5
    estimated_affected_population: int = 50
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    window_expires_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))


class Grievance(SQLModel, table=True):
    """Grievances seeded from mock_grievance_history.csv (800 rows) + live citizen submissions."""

    __tablename__ = "grievances"

    grievance_id: str = Field(primary_key=True, max_length=32)
    citizen_id: Optional[str] = Field(
        default=None, foreign_key="citizen_users.citizen_id", index=True
    )
    incident_group_id: Optional[str] = Field(
        default=None, foreign_key="incident_groups.incident_group_id", index=True
    )
    reporter_token: str = Field(default="CITIZEN-STANDARD", index=True)
    complaint_text: str
    detected_language: str = "en"
    translated_english_text: Optional[str] = None
    structured_draft_json: Optional[str] = None

    category_id: Optional[str] = Field(default=None, foreign_key="categories.category_id", index=True)
    category: Optional[str] = None
    subcategory: Optional[str] = None
    department_id: Optional[str] = Field(default=None, foreign_key="departments.department_id", index=True)
    assigned_officer: Optional[str] = None

    broad_location_taluka: str = Field(default="Nanded", index=True)
    broad_location_locality: str = ""
    h3_cell_index: Optional[str] = Field(default=None, index=True)
    attachment_keys_json: str = "[]"
    before_image_hint: Optional[str] = None
    after_image_hint: Optional[str] = None

    submission_date: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True), index=True)
    sla_due_at: Optional[datetime] = Field(default=None, sa_type=DateTime(timezone=True), index=True)
    resolution_date: Optional[datetime] = Field(default=None, sa_type=DateTime(timezone=True))

    status: str = Field(default="Submitted", index=True)  # Submitted | Policy Held | In Progress | Resolved | Closed | Disputed
    resolution_text: Optional[str] = None
    citizen_feedback: str = "Not yet provided"
    citizen_rating: Optional[int] = None

    priority: str = Field(default="MEDIUM", index=True)
    holistic_priority_score: float = 0.0
    sla_days: int = 5
    sla_breach_risk: float = 0.0
    sla_risk_label: str = Field(default="LOW", index=True)  # LOW | MEDIUM | HIGH
    sla_bottleneck_note: Optional[str] = None

    sensitive: bool = Field(default=False, index=True)
    identity_hiding: bool = Field(default=False, index=True)
    ai_summary: Optional[str] = None
    sentiment: str = "Neutral"
    ai_confidence: float = 0.0
    policy_gate_reason: Optional[str] = None

    resolution_actor: str = "NOT_RESOLVED"  # NOT_RESOLVED | AI_SYSTEM | AI_SYSTEM_DEMO | HUMAN_OFFICER
    ai_auto_closed: bool = Field(default=False, index=True)
    langfuse_trace_id: Optional[str] = None
    langfuse_trace_url: Optional[str] = None
    data_origin: str = Field(default="LIVE_SUBMISSION", index=True)  # SYNTHETIC_DEMO | LIVE_SUBMISSION
    # NewNivaran v4.0 extension columns (live policy, dynamic schema, adversarial, forensic, escalation)
    policy_version: str = Field(default="V1", max_length=16)
    original_sla_due_at: Optional[datetime] = Field(default=None, sa_type=DateTime(timezone=True))
    field_answers_json: str = "{}"
    missing_fields_json: str = "[]"
    evidence_mode: str = Field(default="standard", max_length=32)
    escalation_level: str = Field(default="L1_DUTY_OFFICER", index=True, max_length=36)
    active_level_due_at: Optional[datetime] = Field(default=None, sa_type=DateTime(timezone=True))
    human_intervention_flagged: bool = Field(default=False, index=True)
    adversarial_events_json: str = "[]"
    forensic_report_json: Optional[str] = None


class PIIVault(SQLModel, table=True):
    """Isolated AES-256-GCM encrypted reporter identity storage for identity_hiding cases."""

    __tablename__ = "pii_vault"

    vault_id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    grievance_id: str = Field(foreign_key="grievances.grievance_id", unique=True, index=True)
    reporter_token: str = Field(index=True)
    encrypted_payload_b64: str
    nonce_b64: str
    unmask_count: int = 0
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))


class AuditLog(SQLModel, table=True):
    """Mandatory append-only SHA-256 hash-chained AI_SYSTEM & HUMAN_OFFICER audit log."""

    __tablename__ = "audit_logs"

    log_id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    grievance_id: str = Field(foreign_key="grievances.grievance_id", index=True)
    actor: str = Field(index=True)  # AI_SYSTEM | HUMAN_OFFICER | CITIZEN
    agent_or_officer_name: str
    model: Optional[str] = None
    confidence: Optional[float] = None
    action_type: str = Field(index=True)
    policy_rule_applied: Optional[str] = None
    reasoning: str
    timestamp: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True), index=True)
    langfuse_span_id: Optional[str] = None
    prev_hash: str = "GENESIS"
    record_hash: str = ""


class WorkOrder(SQLModel, table=True):
    """Department work-order & escalation webhook outbox."""

    __tablename__ = "work_orders"

    work_order_id: str = Field(primary_key=True, max_length=32)
    grievance_id: str = Field(foreign_key="grievances.grievance_id", index=True)
    incident_group_id: Optional[str] = None
    department_id: str = Field(foreign_key="departments.department_id")
    mock_webhook_id: str = ""
    target_url: str = ""
    payload_json: str = "{}"
    delivery_status: str = "DISPATCHED_MOCK"
    http_status: Optional[int] = None
    idempotency_key: str = Field(index=True)
    retry_count: int = 0
    assigned_worker_id: Optional[str] = Field(default=None, index=True)
    assigned_worker_name: Optional[str] = None
    work_status: str = Field(default="ASSIGNED", index=True)  # ASSIGNED | ACCEPTED | EN_ROUTE | ON_SITE | WORK_COMPLETED | VERIFIED
    field_notes: Optional[str] = None
    updated_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))


class NotificationLog(SQLModel, table=True):
    """Simulated Email & WhatsApp citizen status updates."""

    __tablename__ = "notification_logs"

    notification_id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    grievance_id: str = Field(foreign_key="grievances.grievance_id", index=True)
    channel: str  # WHATSAPP | EMAIL
    recipient_masked: str
    subject: str
    message_preview: str
    status: str = "SENT_SIMULATED"
    sent_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))


class OfficerUser(SQLModel, table=True):
    """RBAC/ABAC Officer & Liaison accounts."""

    __tablename__ = "officer_users"

    user_id: str = Field(primary_key=True)
    email: str = Field(unique=True, index=True)
    full_name: str
    password_hash: str
    role: str  # FIELD_WORKER | DEPT_OFFICER | SENSITIVE_LIAISON | SUPERVISOR | NODAL_ADMIN
    department_id: str = Field(foreign_key="departments.department_id")
    allowed_talukas: str = "ALL"
    can_unmask_pii: bool = False
    is_active: bool = True


class CitizenUser(SQLModel, table=True):
    """Zero-Trust encrypted Citizen accounts (Argon2id password + AES-256-GCM PII)."""

    __tablename__ = "citizen_users"

    citizen_id: str = Field(primary_key=True, max_length=36)
    phone_hmac: str = Field(unique=True, index=True)
    encrypted_profile_b64: str
    nonce_b64: str
    password_hash: str
    preferred_language: str = "mr"
    is_senior: bool = False
    is_active: bool = True
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))


class CitizenDraft(SQLModel, table=True):
    """AES-256-GCM encrypted citizen complaint drafts persisted in DB (never in localStorage)."""

    __tablename__ = "citizen_drafts"

    draft_id: str = Field(primary_key=True, max_length=36)
    citizen_id: str = Field(foreign_key="citizen_users.citizen_id", index=True)
    encrypted_draft_b64: str
    nonce_b64: str
    updated_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))


class TelegramBinding(SQLModel, table=True):
    """Zero-PII per-phone verified private Telegram DM binding (blind index PK + AES-256-GCM chat_id)."""

    __tablename__ = "telegram_bindings"

    phone_hmac: str = Field(primary_key=True, max_length=64)
    encrypted_chat_b64: str
    nonce_b64: str
    updated_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))


class WhatsAppBinding(SQLModel, table=True):
    """Zero-PII per-phone Twilio WhatsApp opt-in binding (blind index PK + AES-256-GCM WhatsApp address)."""

    __tablename__ = "whatsapp_bindings"

    phone_hmac: str = Field(primary_key=True, max_length=64)
    encrypted_wa_b64: str
    nonce_b64: str
    mode: str = Field(default="sandbox", max_length=24)  # sandbox | production
    opted_in: bool = Field(default=True)
    updated_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))


class WhatsAppSession(SQLModel, table=True):
    """Zero-PII encrypted stateful conversation & unfinished grievance draft for WhatsApp bot."""

    __tablename__ = "whatsapp_sessions"

    phone_hmac: str = Field(primary_key=True, max_length=64)
    state: str = Field(default="IDLE", max_length=32)  # IDLE | AWAITING_ISSUE | DRAFT_REVIEW | AWAITING_TRACK_ID | AWAITING_ASK
    language: str = Field(default="en", max_length=16)  # en | mr | hi | hg | mg
    encrypted_state_b64: str = ""
    nonce_b64: str = ""
    updated_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))


class AssistantChatMessage(SQLModel, table=True):
    """Per-user encrypted NIVA assistant chat history isolated strictly by owner_type & owner_id."""

    __tablename__ = "assistant_chat_messages"

    message_id: str = Field(
        default_factory=lambda: f"NIVA-{uuid.uuid4().hex[:12].upper()}",
        primary_key=True,
        max_length=32,
    )
    owner_type: str = Field(index=True, max_length=16)  # CITIZEN | OFFICER | FIELD_WORKER
    owner_id: str = Field(index=True, max_length=64)
    conversation_id: str = Field(default="", index=True, max_length=64)
    sender: str = Field(max_length=16)  # user | assistant
    encrypted_payload_b64: str
    nonce_b64: str
    language: str = Field(default="en", max_length=16)
    portal_hint: str = Field(default="citizen", max_length=24)
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True), index=True)


class MediaAsset(SQLModel, table=True):
    """Persistent DB storage for citizen, field-worker, and officer images/videos & geo-tags."""

    __tablename__ = "media_assets"

    attachment_key: str = Field(primary_key=True, max_length=128)
    grievance_id: Optional[str] = Field(default=None, index=True, max_length=32)
    uploader_role: str = Field(default="CITIZEN", max_length=24)  # CITIZEN | FIELD_WORKER | OFFICER
    media_type: str = Field(default="image", max_length=16)  # image | video
    content_type: str = Field(default="application/octet-stream", max_length=96)
    size_bytes: int = Field(default=0)
    content_bytes: bytes = Field(sa_column=Column(LargeBinary, nullable=False))
    geo_tag_json: Optional[str] = None
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))


class PolicySnapshot(SQLModel, table=True):
    """Ext 01: Versioned immutable policy snapshot (V1, V2, V3, V4) swapped live with zero restart."""

    __tablename__ = "policy_snapshots"

    version: str = Field(primary_key=True, max_length=24)
    is_active: bool = Field(default=False, index=True)
    bundle_sha256: str = Field(default="", max_length=64)
    department_count: int = 0
    category_count: int = 0
    local_rule_count: int = 0
    field_count: int = 0
    snapshot_json: str = "{}"
    activated_by: str = "SYSTEM"
    activated_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))


class LocalRule(SQLModel, table=True):
    """Ext 01: Taluka-level policy overrides (category_id + taluka -> dept, SLA, require_review)."""

    __tablename__ = "local_rules"

    rule_id: str = Field(primary_key=True, max_length=96)
    version: str = Field(index=True, max_length=24)
    category_id: str = Field(index=True, max_length=16)
    taluka: str = Field(index=True, max_length=64)
    department_id: str = Field(max_length=16)
    sla_days: int = 5
    require_review: bool = False


class FieldDefinition(SQLModel, table=True):
    """Ext 01: Typed intake schema field definitions from fields.csv (text, integer, boolean, enum)."""

    __tablename__ = "field_definitions"

    def_id: str = Field(primary_key=True, max_length=96)
    version: str = Field(index=True, max_length=24)
    field_id: str = Field(index=True, max_length=64)
    prompt: str = ""
    field_type: str = Field(default="text", max_length=24)
    constraint_str: str = ""


class PolicyVersionLog(SQLModel, table=True):
    """Ext 01: Append-only audit log of every policy activation, idempotent re-import, or rejection."""

    __tablename__ = "policy_version_logs"

    log_id: str = Field(default_factory=lambda: f"PVL-{uuid.uuid4().hex[:10].upper()}", primary_key=True, max_length=32)
    version: str = Field(index=True, max_length=64)
    status: str = Field(index=True, max_length=32)  # ACTIVATED | REJECTED | IDEMPOTENT_NOOP
    actor: str = "OFFICER"
    affected_open_cases: int = 0
    diff_json: str = "{}"
    error_json: str = "[]"
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True), index=True)


class AdversarialSecurityEvent(SQLModel, table=True):
    """Ext 02: Quarantine log of blocked prompt injections, privilege escalations & indirect RAG taint."""

    __tablename__ = "adversarial_security_events"

    event_id: str = Field(default_factory=lambda: f"ADV-{uuid.uuid4().hex[:10].upper()}", primary_key=True, max_length=32)
    grievance_id: Optional[str] = Field(default=None, index=True, max_length=32)
    source: str = Field(default="CITIZEN_INPUT", max_length=32)  # CITIZEN_INPUT | RAG_PRECEDENT
    categories_json: str = "[]"
    flags_json: str = "[]"
    blocked_reason: str = ""
    user_role_before: str = "CITIZEN"
    user_role_after: str = "CITIZEN"
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True), index=True)


class GrievanceTask(SQLModel, table=True):
    """Ext 03: Linked multi-department DAG tasks under one grievance with dependency & loop locks."""

    __tablename__ = "grievance_tasks"

    task_id: str = Field(default_factory=lambda: f"TSK-{uuid.uuid4().hex[:10].upper()}", primary_key=True, max_length=32)
    grievance_id: str = Field(foreign_key="grievances.grievance_id", index=True, max_length=32)
    task_code: str = Field(default="T1", max_length=16)
    department_id: str = Field(foreign_key="departments.department_id", index=True, max_length=16)
    owner_role: str = Field(default="DEPT_OFFICER", max_length=32)
    assigned_officer_id: Optional[str] = Field(default=None, max_length=64)
    assigned_officer_name: Optional[str] = None
    title: str = ""
    status: str = Field(default="READY", index=True, max_length=32)  # READY | BLOCKED | IN_PROGRESS | COMPLETED | LOOP_ESCALATED
    depends_on_json: str = "[]"
    deadline_at: Optional[datetime] = Field(default=None, sa_type=DateTime(timezone=True))
    progress_notes: str = ""
    evidence_keys_json: str = "[]"
    progress_fingerprint: str = Field(default="", max_length=64)
    transfer_count: int = 0
    loop_locked: bool = Field(default=False, index=True)
    required: bool = True
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))


class TaskTransferLog(SQLModel, table=True):
    """Ext 03: Immutable hand-off history for detecting A->B->A unchanged-state ping-pong loops."""

    __tablename__ = "task_transfer_logs"

    transfer_id: str = Field(default_factory=lambda: f"TRF-{uuid.uuid4().hex[:10].upper()}", primary_key=True, max_length=32)
    task_id: str = Field(foreign_key="grievance_tasks.task_id", index=True, max_length=32)
    grievance_id: str = Field(index=True, max_length=32)
    from_dept_id: str = Field(max_length=16)
    to_dept_id: str = Field(max_length=16)
    transferred_by: str = "OFFICER"
    reason: str = ""
    state_fingerprint: str = Field(default="", max_length=64)
    loop_detected: bool = False
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True), index=True)


class MediaForensicRecord(SQLModel, table=True):
    """Ext 04: Perceptual dHash/pHash & 3x3 tile forensic corpus index for cross-case anti-spoofing."""

    __tablename__ = "media_forensic_records"

    attachment_key: str = Field(primary_key=True, max_length=128)
    grievance_id: Optional[str] = Field(default=None, index=True, max_length=32)
    uploader_role: str = Field(default="OFFICER", max_length=24)
    dhash64: str = Field(default="", index=True, max_length=32)
    phash64: str = Field(default="", max_length=32)
    tile_hashes_json: str = "[]"
    exif_lat: Optional[float] = None
    exif_lng: Optional[float] = None
    exif_timestamp: Optional[str] = None
    sharpness_score: float = 0.0
    verdict: str = Field(default="PENDING", max_length=48)
    report_json: str = "{}"
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True), index=True)


class SubmissionIdempotency(SQLModel, table=True):
    """Ext 05: Server-side atomic deduplication ledger so offline retries produce strictly 1 GRV-ID."""

    __tablename__ = "submission_idempotency"

    idempotency_key: str = Field(primary_key=True, max_length=96)
    citizen_scope: str = Field(default="ANON", max_length=64)
    grievance_id: str = Field(index=True, max_length=32)
    response_json: str = "{}"
    replay_count: int = 0
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))


class CitizenFollowUp(SQLModel, table=True):
    """Ext 05: Silent citizen reminder & non-consent tracker (silence NEVER closes a grievance)."""

    __tablename__ = "citizen_followups"

    followup_id: str = Field(default_factory=lambda: f"FUP-{uuid.uuid4().hex[:10].upper()}", primary_key=True, max_length=32)
    grievance_id: str = Field(foreign_key="grievances.grievance_id", index=True, max_length=32)
    kind: str = Field(default="MISSING_FIELDS", max_length=32)  # MISSING_FIELDS | RESOLUTION_CONFIRM
    status: str = Field(default="WAITING", index=True, max_length=36)  # WAITING | REMINDER_1 | REMINDER_2 | URGENT_HUMAN_ATTENTION | UNCONFIRMED_SILENT_HOLD | ANSWERED
    is_urgent: bool = False
    missing_fields_json: str = "[]"
    reminders_sent: int = 0
    requested_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    last_reminder_at: Optional[datetime] = Field(default=None, sa_type=DateTime(timezone=True))
    answered_at: Optional[datetime] = Field(default=None, sa_type=DateTime(timezone=True))


class PreventiveInspectionProposal(SQLModel, table=True):
    """Ext 06: Officer-reviewable preventive inspection proposal generated from chronic hotspots."""

    __tablename__ = "preventive_inspection_proposals"

    proposal_id: str = Field(default_factory=lambda: f"PIP-{uuid.uuid4().hex[:10].upper()}", primary_key=True, max_length=32)
    locality_key: str = Field(index=True, max_length=128)
    taluka: str = Field(index=True, max_length=64)
    locality: str = ""
    prior_id: str = Field(default="generic_chronic_service_gap", max_length=64)
    title: str = ""
    hypothesis: str = ""
    uncertainty: str = ""
    proposed_action: str = ""
    episode_count: int = 0
    span_days: int = 0
    cited_case_ids_json: str = "[]"
    evidence_json: str = "{}"
    status: str = Field(default="PENDING_OFFICER_REVIEW", index=True, max_length=32)  # PENDING_OFFICER_REVIEW | APPROVED | DISMISSED
    reviewed_by: Optional[str] = None
    review_note: Optional[str] = None
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    reviewed_at: Optional[datetime] = Field(default=None, sa_type=DateTime(timezone=True))


class EscalationEvent(SQLModel, table=True):
    """Ext 07: Exactly-once hierarchical escalation ledger preserving original age & prior deadlines."""

    __tablename__ = "escalation_events"

    trigger_key: str = Field(primary_key=True, max_length=64)
    grievance_id: str = Field(foreign_key="grievances.grievance_id", index=True, max_length=32)
    from_level: str = Field(max_length=36)
    to_level: str = Field(max_length=36)
    trigger_type: str = Field(max_length=24)  # DISPUTE | SLA_BREACH
    reason: str = ""
    new_owner: str = ""
    prev_deadline_at: Optional[datetime] = Field(default=None, sa_type=DateTime(timezone=True))
    new_deadline_at: Optional[datetime] = Field(default=None, sa_type=DateTime(timezone=True))
    original_age_hours: float = 0.0
    triggered_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True), index=True)
