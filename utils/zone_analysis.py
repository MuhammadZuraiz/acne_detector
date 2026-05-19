"""
utils/zone_analysis.py
───────────────────────
Interprets face zone acne distribution and maps zones to likely
root causes (hormonal, dietary, stress, hygiene, etc.).

Each zone returns:
  - likely_causes  : list of probable triggers
  - explanation    : one paragraph explanation
  - targeted_tips  : 2-3 specific actionable tips for that zone
  - ingredients    : best topical ingredients for that zone's pattern
  - urgency        : "Watch" | "Address" | "Priority"
"""

from dataclasses import dataclass, field


@dataclass
class ZoneInsight:
    zone:           str
    count:          int
    likely_causes:  list
    explanation:    str
    targeted_tips:  list
    ingredients:    list
    urgency:        str          # Watch | Address | Priority
    icon:           str


# ── Zone knowledge base ───────────────────────────────────────────────────────
ZONE_KNOWLEDGE = {
    "Forehead": {
        "icon": "🧠",
        "likely_causes": ["Stress & cortisol spikes", "Poor sleep / irregular sleep schedule",
                          "Hair products (pomades, dry shampoo)", "Digestive issues / gut health",
                          "Wearing tight headwear or hats"],
        "explanation": (
            "Forehead acne is strongly linked to stress hormones and sleep disruption — "
            "cortisol spikes trigger excess sebum production across the upper face. "
            "Hair products are a frequently overlooked cause: ingredients like silicones, "
            "waxes, and sulfates migrate to the forehead skin and clog pores. "
            "Digestive health also plays a role — the forehead has a Traditional Chinese Medicine "
            "link to the small intestine, and high-sugar or processed-food diets are often correlated."
        ),
        "targeted_tips": [
            "Switch to non-comedogenic, water-based hair products and keep hair off your face while sleeping.",
            "Aim for 7–8 hours of consistent sleep. Cortisol falls during deep sleep, reducing sebum output.",
            "Reduce refined sugar and ultra-processed foods for 3 weeks and observe changes.",
            "Clean phone screen and anything else that touches your forehead regularly.",
        ],
        "ingredients": ["Salicylic Acid 2%", "Niacinamide 10%", "Tea Tree Oil (diluted)", "Zinc PCA"],
        "urgency_threshold": 3,   # lesions above this = "Priority"
    },

    "T-Zone / Nose": {
        "icon": "💧",
        "likely_causes": ["Excess sebum / overactive oil glands", "Enlarged pores attracting debris",
                          "Poor cleansing routine (under- or over-washing)", "High-GI diet"],
        "explanation": (
            "The T-zone has the highest density of sebaceous (oil) glands on the face, "
            "making it the most prone to blackheads, whiteheads, and congestion. "
            "Blackheads on the nose are oxidised sebum plugs — not dirt. "
            "Over-washing strips the skin's natural moisture, triggering a rebound oil surge. "
            "High glycaemic index foods raise insulin and IGF-1, directly stimulating oil glands."
        ),
        "targeted_tips": [
            "Cleanse twice daily — no more, no less. Over-cleansing signals your skin to produce more oil.",
            "Use a BHA (Salicylic Acid) exfoliant 2–3× per week — it's oil-soluble and penetrates pores.",
            "Avoid pore strips; they cause micro-tears and only remove the top of the plug.",
            "Try a niacinamide serum to regulate sebum production over 4–6 weeks.",
        ],
        "ingredients": ["Salicylic Acid 2%", "Niacinamide 10%", "Glycolic Acid 5%", "Zinc Oxide"],
        "urgency_threshold": 4,
    },

    "Left Cheek": {
        "icon": "📱",
        "likely_causes": ["Phone screen bacteria (left side of face)", "Pillowcase hygiene",
                          "Touching face unconsciously", "Respiratory / lung health (TCM link)",
                          "Dietary triggers"],
        "explanation": (
            "Cheek acne is most commonly driven by external contact — your phone screen, "
            "pillowcase, and hands are prime culprits. Studies show smartphone screens carry "
            "significantly more bacteria than a toilet seat, and the left cheek is particularly "
            "affected if you hold your phone on that side. "
            "Pillowcases accumulate dead skin, oil, and bacteria within 2–3 days. "
            "In Traditional Chinese Medicine, the cheeks correspond to lung and respiratory health — "
            "smoking or poor air quality can manifest here."
        ),
        "targeted_tips": [
            "Change your pillowcase every 2–3 days, or use a silk or satin case (less friction, less bacteria).",
            "Clean your phone screen daily with an antibacterial wipe, or use headphones/speaker mode.",
            "Avoid resting your chin or cheek on your hand during long work sessions.",
            "If you smoke, this zone will be hardest to clear without addressing that first.",
        ],
        "ingredients": ["Benzoyl Peroxide 2.5%", "Niacinamide", "Centella Asiatica", "Azelaic Acid"],
        "urgency_threshold": 3,
    },

    "Right Cheek": {
        "icon": "📱",
        "likely_causes": ["Phone screen bacteria (right side of face)", "Pillowcase hygiene",
                          "Touching face unconsciously", "Dietary triggers",
                          "Makeup brush contamination"],
        "explanation": (
            "Right cheek acne shares the same primary drivers as left cheek — contact transfer from "
            "phones, pillowcases, and hands. If you primarily hold your phone to the right, "
            "bacterial transfer is a leading cause. Makeup brushes and sponges that aren't cleaned "
            "weekly harbour bacteria and can contribute to cheek breakouts. "
            "Diet is another key factor — dairy and high-sugar foods show the strongest dietary "
            "correlation with cheek acne in recent studies."
        ),
        "targeted_tips": [
            "Wash makeup brushes weekly with a gentle brush cleanser or baby shampoo.",
            "Reduce dairy intake for 4 weeks — whey protein and casein raise IGF-1, stimulating oil glands.",
            "Sleep on your back if possible, or alternate sides with a fresh pillowcase.",
            "Never apply makeup with your fingers unless they're freshly washed.",
        ],
        "ingredients": ["Benzoyl Peroxide 2.5%", "Niacinamide", "Centella Asiatica", "Azelaic Acid"],
        "urgency_threshold": 3,
    },

    "Chin / Jaw": {
        "icon": "🔄",
        "likely_causes": ["Hormonal fluctuations (androgen-driven)", "Menstrual cycle (in women)",
                          "High-stress lifestyle (cortisol → androgens)", "Dietary triggers (dairy, sugar)",
                          "PCOS or hormonal imbalance (if persistent)"],
        "explanation": (
            "Chin and jawline acne is the most reliably hormonal zone on the face. "
            "Androgen hormones (testosterone, DHT) directly stimulate the large sebaceous glands "
            "along the jaw, causing deep, often cystic breakouts that are painful and slow to heal. "
            "In people who menstruate, cyclical jaw flares typically appear 7–10 days before a period. "
            "Chronic jaw acne that doesn't respond to topical treatment may warrant investigation "
            "for hormonal imbalance (PCOS, elevated androgens). "
            "This zone is the hardest to clear with topicals alone."
        ),
        "targeted_tips": [
            "Track your breakouts against your menstrual cycle — timing tells you if it's hormonal.",
            "Speak to a doctor if jaw acne is persistent, deep, or cystic — hormonal therapy (e.g. spironolactone) may be appropriate.",
            "Spearmint tea (2 cups daily) has evidence for mild anti-androgen effect.",
            "Adapalene (retinoid) is one of the most effective topical options for jaw acne — use at night.",
        ],
        "ingredients": ["Adapalene 0.1% (retinoid)", "Azelaic Acid 10%", "Niacinamide", "Salicylic Acid 2%"],
        "urgency_threshold": 2,   # jaw is hardest to treat — flag early
    },
}

URGENCY_ORDER = {"Priority": 0, "Address": 1, "Watch": 2}


def _urgency(zone_name: str, count: int) -> str:
    threshold = ZONE_KNOWLEDGE.get(zone_name, {}).get("urgency_threshold", 3)
    if count >= threshold * 2:
        return "Priority"
    if count >= threshold:
        return "Address"
    return "Watch"


def analyse_zones(zones: dict) -> list:
    """
    Parameters
    ----------
    zones : dict {zone_name: lesion_count}  from severity_info

    Returns
    -------
    list of ZoneInsight, sorted by urgency then count descending
    """
    insights = []
    for zone_name, count in zones.items():
        if count == 0:
            continue
        kb = ZONE_KNOWLEDGE.get(zone_name)
        if kb is None:
            continue

        urgency = _urgency(zone_name, count)
        insights.append(ZoneInsight(
            zone          = zone_name,
            count         = count,
            icon          = kb["icon"],
            likely_causes = kb["likely_causes"],
            explanation   = kb["explanation"],
            targeted_tips = kb["targeted_tips"],
            ingredients   = kb["ingredients"],
            urgency       = urgency,
        ))

    insights.sort(key=lambda z: (URGENCY_ORDER[z.urgency], -z.count))
    return insights


def zone_summary(insights: list) -> str:
    """One-sentence summary of the dominant pattern."""
    if not insights:
        return "No significant zone concentration detected."

    top = insights[0]
    if top.zone in ("Chin / Jaw", "Left Cheek", "Right Cheek") and len(insights) >= 2:
        return (
            f"Your acne is concentrated on the {top.zone.lower()} and "
            f"{insights[1].zone.lower()}, suggesting a mix of "
            f"{'hormonal' if 'Chin' in top.zone else 'contact'} and lifestyle triggers."
        )
    if top.zone == "Chin / Jaw":
        return "Chin and jaw concentration strongly suggests hormonal acne — the hardest zone to treat with topicals alone."
    if top.zone == "Forehead":
        return "Forehead concentration often points to stress, sleep disruption, or hair/scalp products."
    if top.zone == "T-Zone / Nose":
        return "T-zone dominance indicates excess oil production — BHA exfoliants and sebum-regulating actives are your first line."
    return f"Acne primarily concentrated on the {top.zone.lower()} — see the zone breakdown below for targeted advice."
