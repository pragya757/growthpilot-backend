from fastapi import APIRouter, BackgroundTasks, HTTPException
from data.mock_data import OPPORTUNITIES, get_campaign, list_campaigns, new_campaign_id, now_iso, save_campaign
from schemas.models import (
    AudienceRequest, AudienceResponse,
    LaunchRequest, LaunchResponse,
    OpportunityListResponse,
    PostMortemRequest, PostMortemResponse,
    SimulateRequest, SimulateResponse,
    AnalyticsResponse,
    Campaign, CampaignStatus, CampaignEvent,
)
from services.ai_service import parse_audience_query, simulate_strategies, generate_post_mortem
from services.campaign_service import simulate_campaign_lifecycle, compute_incremental_revenue

router = APIRouter()


# ─── Opportunities ────────────────────────────────────────────────────────────

@router.get("/opportunities", response_model=OpportunityListResponse, tags=["Opportunities"])
async def get_opportunities():
    """Returns 3 AI-detected revenue opportunities."""
    from schemas.models import Opportunity
    opps = [Opportunity(**o) for o in OPPORTUNITIES]
    return OpportunityListResponse(opportunities=opps)


# ─── Audience Builder ─────────────────────────────────────────────────────────

@router.post("/generate-audience", response_model=AudienceResponse, tags=["Audience"])
async def generate_audience(body: AudienceRequest):
    """
    Converts a natural language audience description into a segment specification.
    In production: calls OpenAI → executes parameterized SQL → materialises segment.
    """
    if len(body.query.strip()) < 5:
        raise HTTPException(status_code=422, detail="Query too short. Be more specific.")
    return parse_audience_query(body.query)


# ─── Campaign Simulator ───────────────────────────────────────────────────────

@router.post("/simulate-campaign", response_model=SimulateResponse, tags=["Campaigns"])
async def simulate_campaign(body: SimulateRequest):
    """
    Generates two competing campaign strategies with AI-predicted outcomes.
    In production: calls OpenAI with segment behavioral data + past campaign memories.
    """
    if body.audience_size < 1:
        raise HTTPException(status_code=422, detail="Audience size must be at least 1.")
    return simulate_strategies(body.audience_size, body.segment_query)


# ─── Campaign Launch ──────────────────────────────────────────────────────────

@router.post("/launch-campaign", response_model=LaunchResponse, tags=["Campaigns"])
async def launch_campaign(body: LaunchRequest, background_tasks: BackgroundTasks):
    """
    Creates a campaign record and starts the background simulation.
    State machine: draft → sent → delivered → opened → clicked → purchased.
    In production: dispatches to Channel Service via POST /send for each communication.
    """
    control_count = max(1, int(body.audience_size * 0.05))
    treatment_count = body.audience_size - control_count
    campaign_id = new_campaign_id()

    campaign = Campaign(
        id=campaign_id,
        name=f"Campaign — {body.channel.value.capitalize()} — {body.segment_query[:30]}",
        status=CampaignStatus.DRAFT,
        channel=body.channel,
        audience_size=body.audience_size,
        treatment_count=treatment_count,
        control_count=control_count,
        message=body.message,
        launched_at=now_iso(),
        events=[],
        metrics={
            "sent": 0, "delivered": 0, "opened": 0,
            "clicked": 0, "purchased": 0, "revenue": 0.0,
        },
    )
    save_campaign(campaign)

    # Async background task — simulates the full delivery lifecycle.
    # In production: background tasks are replaced by async webhook callbacks
    # from the Channel Service (idempotent, with retry logic + state machine).
    background_tasks.add_task(simulate_campaign_lifecycle, campaign_id)

    return LaunchResponse(
        campaign_id=campaign_id,
        status=CampaignStatus.DRAFT,
        treatment_count=treatment_count,
        control_count=control_count,
        message=f"Campaign launched. {treatment_count} messages queued for {body.channel.value}.",
    )


@router.get("/campaigns", tags=["Campaigns"])
async def get_all_campaigns():
    """Returns all campaigns."""
    return {"campaigns": [c.model_dump() for c in list_campaigns()]}


@router.get("/campaigns/{campaign_id}", tags=["Campaigns"])
async def get_campaign_detail(campaign_id: str):
    """Returns a single campaign."""
    campaign = get_campaign(campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail=f"Campaign {campaign_id} not found.")
    return campaign.model_dump()


# ─── Analytics ────────────────────────────────────────────────────────────────

@router.get("/campaign/{campaign_id}/analytics", response_model=AnalyticsResponse, tags=["Analytics"])
async def get_analytics(campaign_id: str):
    """
    Returns live campaign analytics.
    Frontend polls this endpoint every 2 seconds during the War Room view.
    """
    campaign = get_campaign(campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail=f"Campaign {campaign_id} not found.")

    m = campaign.metrics
    sent = m.get("sent", 0)
    delivered = m.get("delivered", 0)
    opened = m.get("opened", 0)
    clicked = m.get("clicked", 0)
    purchased = m.get("purchased", 0)
    revenue = m.get("revenue", 0.0)

    incremental = compute_incremental_revenue(campaign)
    cost = campaign.treatment_count * 0.30
    true_roi = round(incremental / max(cost, 0.01), 1)

    return AnalyticsResponse(
        campaign_id=campaign_id,
        status=campaign.status,
        sent=sent,
        delivered=delivered,
        opened=opened,
        clicked=clicked,
        purchased=purchased,
        revenue_generated=revenue,
        open_rate=round(opened / delivered, 3) if delivered else 0.0,
        click_rate=round(clicked / opened, 3) if opened else 0.0,
        conversion_rate=round(purchased / sent, 3) if sent else 0.0,
        incremental_revenue=incremental,
        true_roi=true_roi,
        recent_events=campaign.events[:20],
    )


# ─── Post-Mortem ──────────────────────────────────────────────────────────────

@router.post("/post-mortem", response_model=PostMortemResponse, tags=["Post-Mortem"])
async def get_post_mortem(body: PostMortemRequest):
    """
    Generates an AI consultant-style post-mortem report.
    In production: calls OpenAI with full campaign metrics, grounded to actual data.
    """
    campaign = get_campaign(body.campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail=f"Campaign {body.campaign_id} not found.")
    if campaign.status not in [CampaignStatus.PURCHASED, CampaignStatus.CLICKED]:
        raise HTTPException(
            status_code=400,
            detail="Post-mortem is only available after campaign completes. Check back shortly.",
        )
    try:
        return generate_post_mortem(body.campaign_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
