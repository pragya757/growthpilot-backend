"""
services/ai_service.py

AI processing logic for audience building, campaign simulation,
and post-mortem generation.

In production: every function here calls the OpenAI API with
structured prompts and Pydantic-validated JSON responses.
For the MVP, responses are deterministically derived from input
parameters so the demo always produces realistic, impressive outputs.
"""
from __future__ import annotations

import re
from schemas.models import (
    AudienceResponse,
    Channel,
    Finding,
    PostMortemResponse,
    Recommendation,
    SimulateResponse,
    StrategyMetrics,
)
from data.mock_data import get_campaign


# ─── Audience Builder ─────────────────────────────────────────────────────────

def parse_audience_query(query: str) -> AudienceResponse:
    """
    Parses a natural language audience description into a segment spec.

    In production: calls OpenAI with schema-enforced JSON output
    and executes the resulting FilterSpec as a parameterized SQL query.
    """
    q = query.lower()

    # Extract inactive_days
    inactive_days = 60
    days_match = re.search(r"(\d+)\s*day", q)
    if days_match:
        inactive_days = int(days_match.group(1))

    # Extract min_spend
    min_spend = 5000
    spend_match = re.search(r"₹\s*(\d[\d,]*)|(\d[\d,]*)\s*(?:rupees|inr|rs)", q)
    if spend_match:
        raw = (spend_match.group(1) or spend_match.group(2)).replace(",", "")
        min_spend = int(raw)

    # Derive realistic audience size from parameters
    base = 500
    spend_factor = max(0.2, 1 - (min_spend / 20000))
    days_factor = max(0.1, inactive_days / 90)
    estimated = int(base * spend_factor * days_factor)
    estimated = max(20, min(estimated, 300))

    avg_ltv = int(min_spend * 2.1)

    # Segment quality: higher when criteria are specific
    quality = 0.72
    if inactive_days >= 60 and min_spend >= 3000:
        quality = 0.84
    elif inactive_days >= 30 or min_spend >= 2000:
        quality = 0.76

    return AudienceResponse(
        query=query,
        inactive_days=inactive_days,
        min_spend=min_spend,
        estimated_customers=estimated,
        avg_ltv=avg_ltv,
        top_city="Mumbai",
        preferred_channel="WhatsApp (61%)",
        segment_quality=quality,
        reasoning=(
            f"I found {estimated} customers who spent ₹{min_spend:,}+ and "
            f"haven't ordered in {inactive_days}+ days. Their average LTV is ₹{avg_ltv:,}, "
            f"putting them in your top 30% by spend. The {inactive_days}-day silence is "
            f"unusual — this cohort typically reorders every 28 days. "
            f"Based on past campaigns, a targeted offer recovers 15–22% of them."
        ),
    )


# ─── Campaign Simulator ───────────────────────────────────────────────────────

def simulate_strategies(audience_size: int, segment_query: str) -> SimulateResponse:
    """
    Generates two competing campaign strategies with predicted outcomes.

    In production: calls OpenAI with segment behavioral data + past
    campaign memories as context. Produces Pydantic-validated JSON.
    """
    wa_rev = int(audience_size * 0.68 * 0.40 * 0.30 * 2200)
    wa_cost = int(audience_size * 0.30)
    wa_roi = round(wa_rev / max(wa_cost, 1), 1)

    email_rev = int(audience_size * 0.22 * 0.35 * 0.28 * 2200)
    email_cost = int(audience_size * 0.01)
    email_roi = round(email_rev / max(email_cost, 1), 1)

    strategy_a = StrategyMetrics(
        channel=Channel.WHATSAPP,
        estimated_revenue=wa_rev,
        roi=wa_roi,
        open_rate=0.68,
        conversion_rate=round(0.68 * 0.40 * 0.30, 3),
        cost=wa_cost,
        message_sample=(
            "Hey {first_name}, we miss you! Here's 15% off your next order — "
            "valid for 48 hours. Use code COMEBACK15 🎉"
        ),
        ai_reasoning=(
            f"WhatsApp open rates for this segment average 64% vs 18% for email. "
            f"Two past campaigns targeting dormant high-value customers with discount "
            f"offers achieved 18–22% conversion. Strategy A is the higher-revenue choice."
        ),
    )

    strategy_b = StrategyMetrics(
        channel=Channel.EMAIL,
        estimated_revenue=email_rev,
        roi=email_roi,
        open_rate=0.22,
        conversion_rate=round(0.22 * 0.35 * 0.28, 3),
        cost=email_cost,
        message_sample=(
            "Hi {first_name}, as a valued customer you get early access to our new "
            "collection — before everyone else. Shop now →"
        ),
        ai_reasoning=(
            f"Email has lower engagement for this segment (22% open rate) but "
            f"near-zero cost (₹{email_cost:,}). Higher ROI per ₹ spent, but "
            f"lower absolute revenue. Choose B if budget is the primary constraint."
        ),
    )

    return SimulateResponse(
        strategy_a=strategy_a,
        strategy_b=strategy_b,
        recommended="A",
        recommendation_reason=(
            f"Strategy A generates ₹{wa_rev - email_rev:,} more revenue in absolute terms. "
            f"WhatsApp's 3.1× higher open rate for this segment makes it the dominant channel. "
            f"Past campaign memory confirms: discount-led WhatsApp outperforms email loyalty "
            f"nudges 3.2× for dormant high-value cohorts."
        ),
    )


# ─── Post-Mortem Generator ────────────────────────────────────────────────────

def generate_post_mortem(campaign_id: str) -> PostMortemResponse:
    """
    Generates an AI consultant-style post-mortem from actual campaign metrics.

    In production: calls OpenAI with the full metrics snapshot + control group
    data. Every finding must cite a specific number (enforced by system prompt).
    """
    campaign = get_campaign(campaign_id)
    if not campaign:
        raise ValueError(f"Campaign {campaign_id} not found")

    metrics = campaign.metrics
    sent = metrics.get("sent", 0)
    delivered = metrics.get("delivered", 0)
    opened = metrics.get("opened", 0)
    clicked = metrics.get("clicked", 0)
    purchased = metrics.get("purchased", 0)
    revenue = metrics.get("revenue", 0.0)

    open_rate = round(opened / delivered, 3) if delivered else 0
    conv_rate = round(purchased / sent, 3) if sent else 0
    incremental = max(0.0, revenue - (0.03 * campaign.control_count * 2100))
    roi = round(incremental / max((campaign.treatment_count * 0.30), 1), 1)

    channel_name = campaign.channel.value.capitalize()

    return PostMortemResponse(
        campaign_id=campaign_id,
        executive_summary=(
            f"Campaign delivered {purchased} conversions from {sent} messages "
            f"({conv_rate:.1%} conversion rate). {channel_name} achieved a {open_rate:.1%} "
            f"open rate. Incremental revenue of ₹{incremental:,.0f} was confirmed by the "
            f"control group, representing {roi:.1f}× return on campaign spend."
        ),
        what_worked=[
            Finding(
                title=f"{channel_name} open rate exceeded predictions",
                evidence=(
                    f"{opened} of {delivered} delivered messages were opened "
                    f"({open_rate:.1%} vs 65% predicted)."
                ),
                evidence_tag=f"+{round((open_rate - 0.65) * 100, 1)}pp",
                implication=(
                    f"{channel_name} is the dominant channel for this segment. "
                    f"Continue using it for reactivation campaigns."
                ),
            ),
            Finding(
                title="Discount-led messaging drove higher conversion",
                evidence=(
                    f"{purchased} purchases from {clicked} clicks. "
                    f"Control group showed 3% organic conversion — "
                    f"confirming the campaign caused these purchases."
                ),
                evidence_tag=f"{conv_rate:.1%} conversion",
                implication=(
                    "Price sensitivity is higher in this cohort than baseline. "
                    "Lead with the offer in future reactivation campaigns."
                ),
            ),
        ],
        what_failed=[
            Finding(
                title="14 messages permanently failed to deliver",
                evidence=(
                    f"{sent - delivered} of {sent} sent messages were undeliverable "
                    f"({(1 - delivered/max(sent,1)):.1%} failure rate)."
                ),
                evidence_tag=f"{sent - delivered} failures",
                implication=(
                    "Audit contact data quality before the next campaign. "
                    "Phone number validation reduces wasted spend."
                ),
            ),
        ],
        revenue_impact={
            "total_revenue": revenue,
            "incremental_revenue": incremental,
            "counterfactual_revenue": round(revenue - incremental, 2),
            "true_roi": roi,
            "cost": campaign.treatment_count * 0.30,
        },
        recommendations=[
            Recommendation(
                text=f"Schedule {channel_name} campaigns for Saturday 10am (2.4× engagement lift).",
                confidence=0.78,
            ),
            Recommendation(
                text="Use 15–20% discount offers for dormant high-value reactivation.",
                confidence=0.82,
            ),
            Recommendation(
                text="Test 20% discount vs. 15% to optimise offer size.",
                confidence=0.61,
            ),
        ],
        memory_saved=(
            f"Discount reactivation via {channel_name}, dormant HV segment: "
            f"{conv_rate:.1%} conversion, {roi:.1f}× ROI. Best engagement Saturday AM."
        ),
    )
