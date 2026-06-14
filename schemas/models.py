from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Optional, List
from enum import Enum


# ─── Enums ────────────────────────────────────────────────────────────────────

class CampaignStatus(str, Enum):
    DRAFT = "draft"
    SENT = "sent"
    DELIVERED = "delivered"
    OPENED = "opened"
    CLICKED = "clicked"
    PURCHASED = "purchased"


class Channel(str, Enum):
    WHATSAPP = "whatsapp"
    EMAIL = "email"
    SMS = "sms"


# ─── Opportunity ──────────────────────────────────────────────────────────────

class Opportunity(BaseModel):
    id: str
    title: str
    description: str
    estimated_revenue: int
    confidence: float          # 0.0 – 1.0
    audience_size: int
    expected_roi: float
    priority: str              # "high" | "medium" | "upcoming"
    segment_type: str          # "dormant_high_value" | "churn_risk" | "repeat_window"
    reasoning: str


class OpportunityListResponse(BaseModel):
    opportunities: List[Opportunity]


# ─── Audience ─────────────────────────────────────────────────────────────────

class AudienceRequest(BaseModel):
    query: str = Field(..., min_length=5, description="Natural language audience description")


class AudienceResponse(BaseModel):
    query: str
    inactive_days: Optional[int] = None
    min_spend: Optional[int] = None
    estimated_customers: int
    avg_ltv: int
    top_city: str
    preferred_channel: str
    segment_quality: float     # 0.0 – 1.0
    reasoning: str


# ─── Campaign Simulation ──────────────────────────────────────────────────────

class SimulateRequest(BaseModel):
    segment_query: str
    audience_size: int
    opportunity_id: Optional[str] = None


class StrategyMetrics(BaseModel):
    channel: Channel
    estimated_revenue: int
    roi: float
    open_rate: float
    conversion_rate: float
    cost: int
    message_sample: str
    ai_reasoning: str


class SimulateResponse(BaseModel):
    strategy_a: StrategyMetrics
    strategy_b: StrategyMetrics
    recommended: str           # "A" | "B"
    recommendation_reason: str


# ─── Campaign Launch ──────────────────────────────────────────────────────────

class LaunchRequest(BaseModel):
    segment_query: str
    audience_size: int
    selected_strategy: str     # "A" | "B"
    channel: Channel
    message: str
    opportunity_id: Optional[str] = None


class CampaignEvent(BaseModel):
    timestamp: str
    customer_name: str
    event_type: CampaignStatus
    value: Optional[float] = None   # only for "purchased"


class Campaign(BaseModel):
    id: str
    name: str
    status: CampaignStatus
    channel: Channel
    audience_size: int
    treatment_count: int
    control_count: int
    message: str
    launched_at: str
    completed_at: Optional[str] = None
    events: List[CampaignEvent] = []
    metrics: dict = {}


class LaunchResponse(BaseModel):
    campaign_id: str
    status: CampaignStatus
    treatment_count: int
    control_count: int
    message: str


# ─── Analytics ────────────────────────────────────────────────────────────────

class AnalyticsResponse(BaseModel):
    campaign_id: str
    status: CampaignStatus
    sent: int
    delivered: int
    opened: int
    clicked: int
    purchased: int
    revenue_generated: float
    open_rate: float
    click_rate: float
    conversion_rate: float
    incremental_revenue: float
    true_roi: float
    recent_events: List[CampaignEvent]


# ─── Post-Mortem ──────────────────────────────────────────────────────────────

class PostMortemRequest(BaseModel):
    campaign_id: str


class Finding(BaseModel):
    title: str
    evidence: str
    evidence_tag: str
    implication: str


class Recommendation(BaseModel):
    text: str
    confidence: float


class PostMortemResponse(BaseModel):
    campaign_id: str
    executive_summary: str
    what_worked: List[Finding]
    what_failed: List[Finding]
    revenue_impact: dict
    recommendations: List[Recommendation]
    memory_saved: str
