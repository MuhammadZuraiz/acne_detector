"""
utils/ocr_ingredients.py
─────────────────────────
OCR-based ingredient extraction from product label photos using the Anthropic
vision API, followed by local conflict analysis.

Setup: set GROQ_API_KEY environment variable before running the app.
  Get a free key at: https://console.groq.com
  Windows:  set GROQ_API_KEY=gsk_...
  Mac/Linux: export GROQ_API_KEY=gsk_...
  Model used: meta-llama/llama-4-scout-17b-16e-instruct (free on Groq)
"""

import base64
import json
import io
import os
import re
from dataclasses import dataclass, field
from PIL import Image


# ── Ingredient category taxonomy ──────────────────────────────────────────────
CATEGORIES = {
    "retinoid": [
        "retinol", "retinal", "retinaldehyde", "tretinoin", "adapalene",
        "tazarotene", "retinyl palmitate", "retinyl acetate", "retinyl linoleate",
        "hydroxypinacolone retinoate", "granactive retinoid",
    ],
    "aha": [
        "glycolic acid", "lactic acid", "mandelic acid", "malic acid",
        "tartaric acid", "citric acid", "alpha hydroxy acid", "gluconolactone",
        "phytic acid",
    ],
    "bha": [
        "salicylic acid", "beta hydroxy acid", "willow bark extract",
        "betaine salicylate", "sodium salicylate",
    ],
    "vitamin_c": [
        "ascorbic acid", "l-ascorbic acid", "sodium ascorbyl phosphate",
        "ascorbyl glucoside", "magnesium ascorbyl phosphate",
        "ascorbyl tetraisopalmitate", "3-o-ethyl ascorbic acid",
        "tetrahexyldecyl ascorbate",
    ],
    "benzoyl_peroxide": ["benzoyl peroxide"],
    "niacinamide":      ["niacinamide", "nicotinamide"],
    "copper_peptide":   ["copper tripeptide", "ghk-cu", "copper peptide"],
    "kojic_acid":       ["kojic acid"],
    "physical_exfoliant": [
        "silica", "walnut shell powder", "apricot kernel powder",
        "pumice", "sugar", "salt", "jojoba beads", "bamboo powder",
    ],
    "alcohol": [
        "alcohol denat", "denatured alcohol", "ethanol", "sd alcohol",
        "isopropyl alcohol",
    ],
    "hydrogen_peroxide": ["hydrogen peroxide"],
    "azelaic_acid":      ["azelaic acid"],
    "peptide": [
        "palmitoyl tripeptide", "palmitoyl pentapeptide", "acetyl hexapeptide",
        "leuphasyl", "syn-ake", "matrixyl",
    ],
}

CONFLICTS = [
    ("retinoid", "aha", "High",
     "Combining retinoids with AHAs causes significant irritation and barrier disruption — both accelerate cell turnover simultaneously.",
     "Use retinoid at night. Introduce AHA on alternating nights only after 8–12 weeks of retinoid use."),
    ("retinoid", "bha", "Moderate",
     "Retinoid + BHA over-exfoliate the skin. Salicylic acid can lower pH, potentially reducing retinoid stability.",
     "Use retinoid at night and BHA in the morning, or alternate nights."),
    ("retinoid", "benzoyl_peroxide", "High",
     "Benzoyl peroxide oxidises and deactivates retinol, making the retinoid ineffective.",
     "Apply benzoyl peroxide in the morning and retinoid strictly at night. Never layer them."),
    ("retinoid", "vitamin_c", "Moderate",
     "Vitamin C is most stable at pH 2.5–3.5 while retinoids work at higher pH. Layering reduces efficacy of both and raises irritation risk.",
     "Use Vitamin C in the morning (with SPF) and retinoid at night."),
    ("retinoid", "alcohol", "Moderate",
     "High alcohol concentrations disrupt the skin barrier and compound retinoid-induced sensitivity.",
     "Switch to an alcohol-free retinoid formulation if irritation is present."),
    ("aha", "bha", "Moderate",
     "Using AHA and BHA together significantly increases exfoliation intensity.",
     "Choose one: BHA for oily/acne-prone skin, AHA for texture/hyperpigmentation. Use separately."),
    ("benzoyl_peroxide", "vitamin_c", "High",
     "Benzoyl peroxide oxidises Vitamin C, rendering it ineffective.",
     "Use Vitamin C in the morning and benzoyl peroxide at night."),
    ("copper_peptide", "vitamin_c", "Moderate",
     "Vitamin C can chelate copper ions, destabilising copper peptide complexes.",
     "Use copper peptides at night and Vitamin C in the morning."),
    ("copper_peptide", "aha", "Moderate",
     "AHAs at low pH can degrade copper peptide structures.",
     "Use copper peptides at night, AHAs in the morning or alternating evenings."),
    ("niacinamide", "vitamin_c", "Low",
     "At high temperatures, niacinamide and ascorbic acid can form niacin causing flushing. Modern formulations minimise this.",
     "Largely overstated in current literature. Use together — if flushing occurs, apply separately."),
    ("aha", "physical_exfoliant", "High",
     "Chemical + physical exfoliation together causes micro-tears and barrier damage.",
     "Choose chemical OR physical exfoliation, never both."),
    ("bha", "physical_exfoliant", "High",
     "Same as AHA + physical: severe over-exfoliation risk.",
     "Use BHA alone. Drop the physical scrub."),
    ("retinoid", "physical_exfoliant", "Moderate",
     "Retinoids already increase cell turnover. Adding a scrub risks micro-tears on sensitised skin.",
     "Skip physical exfoliants on retinoid nights."),
]

ACNE_BENEFICIAL = {
    "salicylic acid":    "Unclogs pores; excellent for acne-prone skin.",
    "niacinamide":       "Reduces sebum, inflammation, and post-acne marks.",
    "benzoyl peroxide":  "Kills acne bacteria. Use 2.5–5% for efficacy with minimal irritation.",
    "azelaic acid":      "Anti-inflammatory, anti-bacterial, fades PIH.",
    "adapalene":         "Retinoid; prevents clogged pores, reduces acne long-term.",
    "glycolic acid":     "Exfoliates, improves texture; use carefully on inflamed skin.",
    "zinc":              "Anti-inflammatory; reduces sebum production.",
    "centella asiatica": "Calms inflammation; supports barrier repair.",
    "tea tree":          "Mild antibacterial. Dilute before use.",
    "retinol":           "Increases cell turnover; effective for acne and texture.",
}

ACNE_POTENTIALLY_HARMFUL = {
    "coconut oil":           "Highly comedogenic (pore-clogging rating 4/5). Avoid on acne-prone skin.",
    "isopropyl myristate":   "Strongly comedogenic. Common in heavy moisturisers.",
    "lanolin":               "Can clog pores in acne-prone individuals.",
    "sodium lauryl sulfate": "Stripping; disrupts skin barrier and can worsen acne.",
    "alcohol denat":         "Drying; triggers rebound oil production.",
    "fragrance":             "Common irritant; can worsen inflammation.",
    "parfum":                "Same as fragrance — potential irritant.",
}


# ── OCR states ────────────────────────────────────────────────────────────────
class OCRStatus:
    OK            = "ok"
    NO_KEY        = "no_api_key"
    NOT_FOUND     = "no_ingredients_in_image"
    API_ERROR     = "api_error"


def _encode_image(pil_image: Image.Image) -> str:
    buf = io.BytesIO()
    pil_image.save(buf, format="JPEG", quality=90)
    return base64.b64encode(buf.getvalue()).decode()


GROQ_VISION_MODEL = "meta-llama/llama-4-scout-17b-16e-instruct"

EXTRACTION_PROMPT = (
    "This is a photo of a skincare or cosmetic product label. "
    "Locate the INGREDIENT LIST — it is usually labelled 'Ingredients:', 'INCI:', "
    "'Ingrédients:', 'Ingredienti:', or 'Inhaltsstoffe:'. "
    "Return a JSON object in this exact format, nothing else:\n"
    '{"ingredients": ["ingredient1", "ingredient2", ...], '
    '"product_name": "brand and product name if visible, or null", '
    '"found": true}\n'
    "If there is NO ingredient list visible in this image (e.g. it shows the front of "
    "the bottle, usage directions, or marketing text only), return:\n"
    '{"ingredients": [], "product_name": null, "found": false, '
    '"reason": "no_ingredient_list_visible"}\n'
    "Rules: lowercase all ingredient names, strip percentages and parenthetical notes, "
    "each ingredient is a separate list item."
)


def extract_ingredients_via_api(pil_image: Image.Image) -> tuple[list[str], str, str]:
    """
    Use Groq vision API (Llama 4 Scout) to extract ingredient list.
    Returns (ingredients_list, product_name_or_error, status_code).
    """
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        return [], "GROQ_API_KEY not set", OCRStatus.NO_KEY

    b64 = _encode_image(pil_image)

    try:
        from groq import Groq
        client = Groq(api_key=api_key)

        response = client.chat.completions.create(
            model=GROQ_VISION_MODEL,
            messages=[{
                "role": "user",
                "content": [
                    {"type": "text", "text": EXTRACTION_PROMPT},
                    {"type": "image_url",
                     "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
                ],
            }],
            response_format={"type": "json_object"},
            max_completion_tokens=1024,
            temperature=0.1,
        )
        raw_text = response.choices[0].message.content.strip()
        return _parse_response(raw_text)

    except ImportError:
        return _extract_via_requests(b64, api_key)
    except Exception as e:
        return [], str(e), OCRStatus.API_ERROR


def _parse_response(raw_text: str) -> tuple[list, str, str]:
    try:
        clean  = re.sub(r"```(?:json)?", "", raw_text).strip().rstrip("`").strip()
        parsed = json.loads(clean)
        if not parsed.get("found", False):
            return [], parsed.get("reason", "no_ingredient_list_visible"), OCRStatus.NOT_FOUND
        ingredients = [i.strip().lower() for i in parsed.get("ingredients", []) if i.strip()]
        prod_name   = parsed.get("product_name") or "Unknown product"
        return ingredients, prod_name, OCRStatus.OK
    except (json.JSONDecodeError, KeyError) as e:
        return [], f"Parse error: {e}", OCRStatus.API_ERROR


def _extract_via_requests(b64: str, api_key: str) -> tuple[list, str, str]:
    """Fallback using raw requests if groq package is not installed."""
    import requests
    try:
        payload = {
            "model": GROQ_VISION_MODEL,
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "text", "text": EXTRACTION_PROMPT},
                    {"type": "image_url",
                     "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
                ],
            }],
            "response_format": {"type": "json_object"},
            "max_tokens": 1024,
            "temperature": 0.1,
        }
        resp = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}",
                     "Content-Type": "application/json"},
            json=payload, timeout=30,
        )
        resp.raise_for_status()
        raw = resp.json()["choices"][0]["message"]["content"].strip()
        return _parse_response(raw)
    except Exception as e:
        return [], str(e), OCRStatus.API_ERROR


# ── Categorisation ────────────────────────────────────────────────────────────
def categorise_ingredients(ingredients: list[str]) -> dict[str, list[str]]:
    found = {cat: [] for cat in CATEGORIES}
    for ingr in ingredients:
        il = ingr.lower()
        for cat, keywords in CATEGORIES.items():
            if any(kw in il for kw in keywords):
                found[cat].append(ingr)
    return {k: v for k, v in found.items() if v}


# ── Conflict detection ────────────────────────────────────────────────────────
@dataclass
class ConflictEntry:
    category_a:    str
    category_b:    str
    severity:      str
    explanation:   str
    alternative:   str
    ingredients_a: list = field(default_factory=list)
    ingredients_b: list = field(default_factory=list)


def detect_conflicts(category_map: dict) -> list[ConflictEntry]:
    active = set(category_map.keys())
    found  = []
    for cat_a, cat_b, sev, expl, alt in CONFLICTS:
        if cat_a in active and cat_b in active:
            found.append(ConflictEntry(
                category_a=cat_a, category_b=cat_b, severity=sev,
                explanation=expl, alternative=alt,
                ingredients_a=category_map.get(cat_a, []),
                ingredients_b=category_map.get(cat_b, []),
            ))
    return found


# ── Full report ───────────────────────────────────────────────────────────────
@dataclass
class IngredientReport:
    product_name:        str
    ingredients:         list[str]
    category_map:        dict
    conflicts:           list[ConflictEntry]
    beneficial:          list[tuple]
    potentially_harmful: list[tuple]
    verdict:             str
    verdict_reason:      str
    conflict_severity:   str
    total_ingredients:   int


def analyse_product(ingredients, product_name, severity_info=None, skin_tone=None):
    cat_map   = categorise_ingredients(ingredients)
    conflicts = detect_conflicts(cat_map)

    beneficial, harmful = [], []
    for ingr in ingredients:
        il = ingr.lower()
        for key, note in ACNE_BENEFICIAL.items():
            if key in il:
                beneficial.append((ingr, note)); break
        for key, note in ACNE_POTENTIALLY_HARMFUL.items():
            if key in il:
                harmful.append((ingr, note)); break

    if any(c.severity == "High" for c in conflicts):
        conf_sev = "High"
    elif any(c.severity == "Moderate" for c in conflicts):
        conf_sev = "Moderate"
    elif conflicts:
        conf_sev = "Low"
    else:
        conf_sev = "None"

    n_harmful = len(harmful)
    if conf_sev == "High" or n_harmful >= 2:
        verdict = "Consider replacing"
        reason  = ("High-severity ingredient conflicts or multiple acne-unfriendly ingredients detected. "
                   "Consider switching to a more compatible formulation.")
    elif conf_sev == "Moderate" or n_harmful == 1:
        verdict = "Use with caution"
        reason  = ("Some ingredient interactions or acne-unfriendly components present. "
                   "Adjust application timing per guidance below and monitor your skin.")
    else:
        verdict = "Safe to continue"
        reason  = ("No significant conflicts or acne-unfriendly ingredients detected. "
                   + ("This product contains beneficial actives for acne-prone skin." if beneficial else ""))

    return IngredientReport(
        product_name=product_name, ingredients=ingredients,
        category_map=cat_map, conflicts=conflicts,
        beneficial=beneficial, potentially_harmful=harmful,
        verdict=verdict, verdict_reason=reason.strip(),
        conflict_severity=conf_sev, total_ingredients=len(ingredients),
    )