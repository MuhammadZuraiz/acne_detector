"""
utils/recommendations.py
─────────────────────────
Returns product and ingredient recommendations based on:
  - Severity grade (Clear / Mild / Moderate / Severe)
  - Active face zones
  - Skin type (oily / dry / combination / sensitive / normal)
"""

PRODUCTS_DB = {
    # ── Cleansers ────────────────────────────────────────────────────────────
    "cleansers": {
        "oily":        {"name": "CeraVe Foaming Facial Cleanser",       "why": "Removes excess oil without stripping"},
        "dry":         {"name": "La Roche-Posay Toleriane Hydrating",   "why": "Gentle, non-foaming, maintains moisture"},
        "combination": {"name": "Neutrogena Oil-Free Acne Wash",        "why": "Targets oily T-zone, gentle on dry areas"},
        "sensitive":   {"name": "Vanicream Gentle Facial Cleanser",     "why": "Fragrance-free, minimal irritants"},
        "normal":      {"name": "CeraVe Hydrating Cleanser",            "why": "Balanced cleansing with ceramides"},
    },

    # ── Actives by severity ───────────────────────────────────────────────────
    "actives": {
        "Clear": [
            {"ingredient": "Niacinamide 5%",    "product": "The Ordinary Niacinamide 10% + Zinc", "why": "Prevents future breakouts, minimises pores"},
        ],
        "Mild": [
            {"ingredient": "Salicylic Acid 2%", "product": "Paula's Choice BHA Exfoliant",        "why": "Unclogs pores, reduces blackheads"},
            {"ingredient": "Niacinamide 10%",   "product": "The Ordinary Niacinamide 10% + Zinc", "why": "Controls oil, fades post-acne marks"},
        ],
        "Moderate": [
            {"ingredient": "Benzoyl Peroxide 2.5%", "product": "PanOxyl Acne Creamy Wash",        "why": "Kills acne bacteria effectively"},
            {"ingredient": "Azelaic Acid 10%",      "product": "The Ordinary Azelaic Acid 10%",   "why": "Reduces inflammation, hyperpigmentation"},
            {"ingredient": "Salicylic Acid 2%",     "product": "Paula's Choice BHA Exfoliant",    "why": "Exfoliates inside pores"},
        ],
        "Severe": [
            {"ingredient": "Benzoyl Peroxide 5%",   "product": "Epiduo Forte (Rx)",               "why": "Prescription-strength bacteria reduction"},
            {"ingredient": "Tretinoin 0.025–0.1%",  "product": "Tretinoin Cream (Rx)",            "why": "Accelerates cell turnover, prevents clogging"},
            {"ingredient": "Oral Antibiotics",      "product": "Consult Dermatologist",           "why": "Systemic bacteria control for severe cases"},
        ],
    },

    # ── Moisturisers ─────────────────────────────────────────────────────────
    "moisturisers": {
        "oily":        {"name": "Neutrogena Hydro Boost Water Gel",          "why": "Oil-free, lightweight hydration"},
        "dry":         {"name": "CeraVe Moisturising Cream",                 "why": "Rich ceramide barrier repair"},
        "combination": {"name": "La Roche-Posay Effaclar Mat",               "why": "Mattifies T-zone, hydrates cheeks"},
        "sensitive":   {"name": "Avene Cicalfate+ Restorative Cream",        "why": "Soothing, barrier-repairing"},
        "normal":      {"name": "CeraVe Daily Moisturising Lotion",          "why": "Balanced hydration with ceramides"},
    },

    # ── SPF ───────────────────────────────────────────────────────────────────
    "spf": {
        "oily":        {"name": "EltaMD UV Clear SPF 46",                    "why": "Lightweight, niacinamide-infused, non-comedogenic"},
        "dry":         {"name": "La Roche-Posay Anthelios Melt-in Milk SPF 60","why": "Hydrating mineral SPF"},
        "combination": {"name": "Supergoop! Unseen Sunscreen SPF 40",        "why": "Invisible finish, oil-controlling"},
        "sensitive":   {"name": "Blue Lizard Sensitive Mineral Sunscreen",   "why": "Zinc oxide only, zero irritants"},
        "normal":      {"name": "Cetaphil Sun SPF 50",                       "why": "Broad-spectrum daily protection"},
    },

    # ── Zone-specific spot treatments ─────────────────────────────────────────
    "spot_treatments": {
        "Forehead":        {"name": "COSRX Salicylic Acid Daily Toner",      "why": "Good for forehead congestion & bumps"},
        "T-Zone / Nose":   {"name": "The INKEY List Succinic Acid Spot Treatment","why": "Targets blackheads and whiteheads on nose"},
        "Left Cheek":      {"name": "Mario Badescu Drying Lotion",           "why": "Fast-acting overnight spot treatment"},
        "Right Cheek":     {"name": "Mario Badescu Drying Lotion",           "why": "Fast-acting overnight spot treatment"},
        "Chin / Jaw":      {"name": "Differin Gel (Adapalene 0.1%)",         "why": "Hormonal chin acne responds well to retinoids"},
    },
}

ROUTINE_NOTES = {
    "Clear":    "Focus on maintenance. Keep routine simple — over-treating clear skin can cause irritation.",
    "Mild":     "Introduce one active at a time. Patch-test new products. Consistency matters more than quantity.",
    "Moderate": "Do not layer multiple actives. Introduce slowly (2–3x/week). Use a barrier-repair moisturiser.",
    "Severe":   "Stop self-treating with harsh products. See a dermatologist. Prescription options are more effective and safer.",
}

WARNING_NOTES = {
    "Severe": "⚠️ Severe acne detected. Over-the-counter products alone are unlikely to be sufficient. A dermatologist consultation is strongly recommended."
}


def get_recommendations(severity: str, zones: dict, skin_type: str, skin_tone=None, inflam=None) -> dict:
    """
    Parameters
    ----------
    severity  : "Clear" | "Mild" | "Moderate" | "Severe"
    zones     : dict of {zone_name: lesion_count}  (from severity_info)
    skin_type : "oily" | "dry" | "combination" | "sensitive" | "normal"

    Returns
    -------
    dict with keys: cleanser, actives, moisturiser, spf,
                    spot_treatments, routine_note, warning
    """
    sk = skin_type.lower()

    cleanser     = PRODUCTS_DB["cleansers"].get(sk, PRODUCTS_DB["cleansers"]["normal"])
    actives      = PRODUCTS_DB["actives"].get(severity, [])
    moisturiser  = PRODUCTS_DB["moisturisers"].get(sk, PRODUCTS_DB["moisturisers"]["normal"])
    spf          = PRODUCTS_DB["spf"].get(sk, PRODUCTS_DB["spf"]["normal"])
    routine_note = ROUTINE_NOTES.get(severity, "")
    warning      = WARNING_NOTES.get(severity, "")

    # Zone-specific spot treatments (only for zones with lesions)
    spot_treats = []
    for zone, count in zones.items():
        if count > 0 and zone in PRODUCTS_DB["spot_treatments"]:
            entry = PRODUCTS_DB["spot_treatments"][zone].copy()
            entry["zone"] = zone
            entry["count"] = count
            spot_treats.append(entry)

    # ── skin-tone adjustments ────────────────────────────────────────────────
    skin_tone_notes = []
    if skin_tone is not None:
        if skin_tone.hyperpig_risk == "High":
            skin_tone_notes.append(
                f"Your skin tone (Fitzpatrick {skin_tone.fitzpatrick}) has HIGH post-acne "
                "hyperpigmentation risk. Prioritise Azelaic Acid, Niacinamide, and daily SPF 50+ "
                "over Benzoyl Peroxide, which can cause dryness and worsen dark spots on deeper tones."
            )
            # swap benzoyl peroxide active for azelaic acid if present
            actives = [
                {**a, "why": a["why"] + " (preferred over Benzoyl Peroxide for your skin tone)"}
                if "Azelaic" in a.get("ingredient", "") else a
                for a in actives
            ]
        elif skin_tone.hyperpig_risk == "Moderate":
            skin_tone_notes.append(
                f"Fitzpatrick Type {skin_tone.fitzpatrick} skin has moderate PIH risk. "
                "Use SPF 50+ daily and add Niacinamide to help prevent dark spots."
            )

    # ── inflammation-based adjustments ───────────────────────────────────────
    inflam_notes = []
    if inflam is not None:
        if inflam.acne_stage == "Flaring":
            inflam_notes.append(
                "Active flare detected. Skip exfoliating actives (AHAs, BHAs) for now — "
                "focus on anti-inflammatory ingredients: Zinc, Centella Asiatica, Azelaic Acid."
            )
        elif inflam.acne_stage == "Resolving":
            inflam_notes.append(
                "Lesions are healing. Shift focus to barrier repair: Ceramides, Centella. "
                "Introduce Vitamin C or Niacinamide to fade post-acne marks."
            )
        if inflam.dominant_type == "Comedone":
            inflam_notes.append(
                "Predominantly comedonal acne detected. BHA (Salicylic Acid) and retinoids "
                "are your best actives — they work inside the pore."
            )
        elif inflam.dominant_type in ("Cystic", "Nodule"):
            inflam_notes.append(
                "Cystic/nodular lesions detected. These sit deep under the skin and "
                "don't respond well to topical-only treatment. Dermatologist consultation strongly advised."
            )

    all_notes = skin_tone_notes + inflam_notes
    combined_note = " ".join(all_notes) if all_notes else routine_note

    return {
        "cleanser"        : cleanser,
        "actives"         : actives,
        "moisturiser"     : moisturiser,
        "spf"             : spf,
        "spot_treatments" : spot_treats,
        "routine_note"    : combined_note or routine_note,
        "warning"         : warning,
        "skin_tone_notes" : skin_tone_notes,
        "inflam_notes"    : inflam_notes,
    }