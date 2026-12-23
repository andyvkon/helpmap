"""Canonical public HelpMap category slugs and legacy search aliases."""

LABELS = {
    "food": "Food banks & pantries",
    "shelter": "Housing & shelter (legacy umbrella)",
    "medical": "Medical clinics (including HRSA)",
    "free-clinics": "Free & charitable clinics",
    "medical-financial-assistance": "Medical financial assistance",
    "health-insurance-enrollment": "Health insurance enrollment help",
    "legal": "Immigration & legal aid",
    "jobs": "Employment & workforce",
    "clothing": "Clothing assistance",
    "wic": "WIC",
    "emergency-shelter": "Emergency shelters",
    "affordable-housing": "Affordable housing",
    "rental-assistance": "Rental assistance",
    "mental-health": "Mental health services",
    "substance-use": "Substance use treatment",
    "dental": "Dental assistance",
    "refugee": "Refugee assistance",
    "childcare": "Childcare assistance",
    "snap": "SNAP",
    "utility": "Utility assistance",
    "transportation": "Transportation assistance",
    "education": "Education & ESL",
    "financial": "Financial assistance",
    "tax-preparation": "Free tax preparation",
    "veterans": "Veterans assistance",
    "disability": "Disability services",
    "domestic-violence": "Domestic violence support",
    "benefits": "Government grants & benefits",
}
# The primary housing filter is an umbrella, not a distinct resource type.
HOUSING_CATEGORIES = ("shelter", "affordable-housing", "emergency-shelter", "rental-assistance")
LEGACY_ALIASES = {
    "food": ("food",), "shelter": ("shelter", "housing"),
    "medical": ("medical", "clinic", "health"), "legal": ("legal",),
    "jobs": ("job", "employment", "workforce"), "clothing": ("cloth",), "wic": ("wic",),
}
CANONICAL_RENAMES = {
    "clothes": "clothing", "housing": "shelter", "health": "medical", "employment": "jobs",
    "grants": "benefits", "government-benefits": "benefits", "financial-assistance": "financial",
    "utility-assistance": "utility", "transport": "transportation", "esl": "education",
    "domestic_violence": "domestic-violence", "mental_health": "mental-health",
}


def canonicalize(value):
    value = value.strip().lower().replace(" ", "-")
    return CANONICAL_RENAMES.get(value, value)
