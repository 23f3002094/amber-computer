from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field


class SourceCitation(BaseModel):
    document: str = Field(..., description="Relative path or identifier of the source file/system")
    location: str = Field(..., description="Exact section, line number, row ID, or email ID")
    excerpt: str = Field(..., description="Short verbatim evidence supporting the finding")


class ConfidenceMeta(BaseModel):
    score: float = Field(..., ge=0.0, le=1.0, description="Calibrated confidence score between 0 and 1")
    rationale: str = Field(..., description="Why this confidence score was assigned")
    requires_human_review: bool = Field(
        False,
        description="True when confidence is below threshold, data is missing, or action is irreversible",
    )
    handoff_reason: Optional[str] = None


class StepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    WAITING_APPROVAL = "waiting_approval"
    FAILED_RECOVERED = "failed_recovered"
    FAILED = "failed"
    SKIPPED_IDEMPOTENT = "skipped_idempotent"


class JobStatus(str, Enum):
    PLANNING = "planning"
    RUNNING = "running"
    WAITING_APPROVAL = "waiting_approval"
    WAITING_EVENTS = "waiting_events"
    COMPLETED = "completed"
    FAILED = "failed"


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    DELEGATED = "delegated"


class SpecialistResult(BaseModel):
    specialist_name: str
    status: str = "ok"
    summary: str
    structured_data: dict[str, Any]
    sources: list[SourceCitation] = Field(default_factory=list)
    confidence: ConfidenceMeta
    model_used: str
    latency_ms: int
    estimated_cost_usd: float


class ConflictRecord(BaseModel):
    conflict_id: str
    severity: str  # HIGH | MEDIUM | LOW
    title: str
    specialists_involved: list[str]
    disagreement_summary: str
    resolution: str
    recommended_vendor_or_action: str
    sources: list[SourceCitation] = Field(default_factory=list)


class ApprovalRequest(BaseModel):
    approval_id: str
    job_id: str
    step_id: str
    action_type: str  # SEND_EMAIL | RELEASE_PO | APPROVE_CHANGE_ORDER | ESCALATE_SCHEDULE
    irreversible: bool = True
    idempotency_key: str
    title: str
    recipient_or_target: str
    financial_impact_usd: float = 0.0
    approver_name: str
    approver_role: str
    payload: dict[str, Any]
    rationale: str
    sources: list[SourceCitation] = Field(default_factory=list)
    confidence: ConfidenceMeta
    status: ApprovalStatus = ApprovalStatus.PENDING
    decision_note: Optional[str] = None
    created_at: str
    decided_at: Optional[str] = None


class PlanStep(BaseModel):
    step_id: str
    order: int
    title: str
    description: str
    specialist: str  # planner | context_gatherer | bid_leveler | spec_compliance | schedule_risk | submittal_chaser | adjudicator | executor
    irreversible: bool = False
    idempotency_key: str
    status: StepStatus = StepStatus.PENDING
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    output: Optional[dict[str, Any]] = None
    sources: list[SourceCitation] = Field(default_factory=list)
    confidence: Optional[ConfidenceMeta] = None
    retry_count: int = 0
    error: Optional[str] = None


class AuditLogEntry(BaseModel):
    log_id: str
    job_id: str
    timestamp: str
    sim_day: int
    actor: str
    action: str
    detail: str
    idempotency_key: Optional[str] = None
    deduplicated: bool = False


class SimulationEvent(BaseModel):
    event_id: str
    job_id: str
    sim_day: int
    event_type: str
    title: str
    description: str
    payload: dict[str, Any]
    applied_at: str


class TelemetrySummary(BaseModel):
    primary_model: str
    llm_mode: str  # live_llm | hybrid_deterministic
    total_latency_ms: int = 0
    total_estimated_cost_usd: float = 0.0
    specialist_calls: int = 0
    idempotent_skips: int = 0
    recoveries_completed: int = 0


class JobRecord(BaseModel):
    job_id: str
    prompt: str
    job_type: str
    project_name: str = "Project Alpha - 40MW Hyperscale Data Center (Navi Mumbai)"
    status: JobStatus = JobStatus.PLANNING
    sim_day: int = 1
    sim_date: str = "2026-12-07"
    created_at: str
    updated_at: str
    plan: list[PlanStep] = Field(default_factory=list)
    specialist_results: dict[str, SpecialistResult] = Field(default_factory=dict)
    conflicts: list[ConflictRecord] = Field(default_factory=list)
    approvals: list[ApprovalRequest] = Field(default_factory=list)
    events: list[SimulationEvent] = Field(default_factory=list)
    final_report: Optional[dict[str, Any]] = None
    overall_confidence: Optional[ConfidenceMeta] = None
    telemetry: TelemetrySummary
    checkpoint_version: int = 1


class CreateJobRequest(BaseModel):
    prompt: str = Field(..., min_length=5)
    preset_id: Optional[str] = None
    inject_transient_failure: bool = False


class ApprovalDecisionRequest(BaseModel):
    decision: str = Field(..., pattern="^(approve|reject)$")
    reviewer: str = "Arjun Kapoor (Project Director)"
    note: str = ""


class SimulateEventRequest(BaseModel):
    scenario: str = Field(
        "day_3_disruption",
        description="day_3_disruption | vendor_reply | price_hike | approver_ooo | tool_failure",
    )
