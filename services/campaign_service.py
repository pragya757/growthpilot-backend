"""
services/campaign_service.py

Campaign state machine + background progression simulation.
Simulates the async delivery lifecycle: draft → sent → delivered →
opened → clicked → purchased.

In production: replace with a separate Channel Service that fires
real async HTTP callbacks. See Future Architecture section.
"""
from __future__ import annotations

import asyncio
import random
from datetime import datetime

from data.mock_data import (
    CUSTOMER_NAMES,
    get_campaign,
    now_iso,
    save_campaign,
)
from schemas.models import Campaign, CampaignEvent, CampaignStatus


# ─── Simulation probabilities (mirrors production channel config) ──────────────

CHANNEL_PROBABILITIES = {
    "whatsapp": {
        "delivery_rate": 0.90,
        "open_rate": 0.68,
        "click_rate": 0.40,
        "purchase_rate": 0.30,
    },
    "email": {
        "delivery_rate": 0.85,
        "open_rate": 0.22,
        "click_rate": 0.35,
        "purchase_rate": 0.28,
    },
    "sms": {
        "delivery_rate": 0.92,
        "open_rate": 0.18,
        "click_rate": 0.25,
        "purchase_rate": 0.20,
    },
}

ORDER_VALUE_RANGE = (800, 3500)


# ─── State machine transitions ─────────────────────────────────────────────────

VALID_TRANSITIONS = {
    CampaignStatus.DRAFT:      [CampaignStatus.SENT],
    CampaignStatus.SENT:       [CampaignStatus.DELIVERED],
    CampaignStatus.DELIVERED:  [CampaignStatus.OPENED],
    CampaignStatus.OPENED:     [CampaignStatus.CLICKED],
    CampaignStatus.CLICKED:    [CampaignStatus.PURCHASED],
    CampaignStatus.PURCHASED:  [],
}


# ─── Background simulation ────────────────────────────────────────────────────

async def simulate_campaign_lifecycle(campaign_id: str) -> None:
    """
    Advances campaign through SENT → DELIVERED → OPENED → CLICKED → PURCHASED
    over ~30 seconds, generating realistic customer events.

    In production: this is replaced by real async callbacks from the
    Channel Service (Gupshup/Exotel/SendGrid), with idempotency and
    retry logic. The state machine is identical; only the trigger changes.
    """
    probs = CHANNEL_PROBABILITIES.get("whatsapp")  # default

    campaign = get_campaign(campaign_id)
    if not campaign:
        return

    channel_key = campaign.channel.value
    probs = CHANNEL_PROBABILITIES.get(channel_key, CHANNEL_PROBABILITIES["whatsapp"])

    audience = list(CUSTOMER_NAMES)
    random.shuffle(audience)
    treatment = audience[: campaign.treatment_count]

    # ── SENT (immediate) ────────────────────────────────────────────────────
    await asyncio.sleep(1)
    campaign = get_campaign(campaign_id)
    campaign.status = CampaignStatus.SENT
    campaign.metrics["sent"] = campaign.treatment_count
    campaign.metrics["delivered"] = 0
    campaign.metrics["opened"] = 0
    campaign.metrics["clicked"] = 0
    campaign.metrics["purchased"] = 0
    campaign.metrics["revenue"] = 0.0
    for name in treatment[:8]:
        campaign.events.append(
            CampaignEvent(
                timestamp=now_iso(),
                customer_name=name,
                event_type=CampaignStatus.SENT,
            )
        )
    save_campaign(campaign)

    # ── DELIVERED ────────────────────────────────────────────────────────────
    await asyncio.sleep(3)
    campaign = get_campaign(campaign_id)
    delivered_count = int(campaign.treatment_count * probs["delivery_rate"])
    campaign.status = CampaignStatus.DELIVERED
    campaign.metrics["delivered"] = delivered_count
    for name in treatment[:6]:
        campaign.events.insert(
            0,
            CampaignEvent(
                timestamp=now_iso(),
                customer_name=name,
                event_type=CampaignStatus.DELIVERED,
            ),
        )
    save_campaign(campaign)

    # ── OPENED ───────────────────────────────────────────────────────────────
    await asyncio.sleep(4)
    campaign = get_campaign(campaign_id)
    opened_count = int(delivered_count * probs["open_rate"])
    campaign.status = CampaignStatus.OPENED
    campaign.metrics["opened"] = opened_count
    openers = treatment[:opened_count] if opened_count <= len(treatment) else treatment
    for name in openers[:10]:
        campaign.events.insert(
            0,
            CampaignEvent(
                timestamp=now_iso(),
                customer_name=name,
                event_type=CampaignStatus.OPENED,
            ),
        )
    save_campaign(campaign)

    # ── CLICKED ──────────────────────────────────────────────────────────────
    await asyncio.sleep(4)
    campaign = get_campaign(campaign_id)
    clicked_count = int(opened_count * probs["click_rate"])
    campaign.status = CampaignStatus.CLICKED
    campaign.metrics["clicked"] = clicked_count
    clickers = openers[:clicked_count] if clicked_count <= len(openers) else openers
    for name in clickers[:8]:
        campaign.events.insert(
            0,
            CampaignEvent(
                timestamp=now_iso(),
                customer_name=name,
                event_type=CampaignStatus.CLICKED,
            ),
        )
    save_campaign(campaign)

    # ── PURCHASED ────────────────────────────────────────────────────────────
    await asyncio.sleep(4)
    campaign = get_campaign(campaign_id)
    purchased_count = int(clicked_count * probs["purchase_rate"])
    total_revenue = 0.0
    buyers = clickers[:purchased_count] if purchased_count <= len(clickers) else clickers
    for name in buyers:
        order_value = round(random.uniform(*ORDER_VALUE_RANGE), 2)
        total_revenue += order_value
        campaign.events.insert(
            0,
            CampaignEvent(
                timestamp=now_iso(),
                customer_name=name,
                event_type=CampaignStatus.PURCHASED,
                value=order_value,
            ),
        )
    campaign.status = CampaignStatus.PURCHASED
    campaign.metrics["purchased"] = purchased_count
    campaign.metrics["revenue"] = round(total_revenue, 2)
    campaign.completed_at = now_iso()
    save_campaign(campaign)


# ─── Metrics helper ───────────────────────────────────────────────────────────

def compute_incremental_revenue(campaign: Campaign) -> float:
    """
    Incremental revenue = treatment revenue − baseline (control group).
    Control group conversion rate is assumed 3% (industry baseline).
    In production: use actual control group purchase data.
    """
    revenue = campaign.metrics.get("revenue", 0.0)
    control_conv = 0.03
    avg_order = 2100.0
    counterfactual = control_conv * campaign.control_count * avg_order
    return max(0.0, round(revenue - counterfactual, 2))
