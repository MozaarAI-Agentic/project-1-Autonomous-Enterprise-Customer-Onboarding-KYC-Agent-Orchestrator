"""
risk_calculator.py
------------------
Calcule le score de risque KYC d'un dossier client.
Retourne un float entre 0.0 (aucun risque) et 1.0 (risque maximum).

Zones de décision :
  0.0 → 0.4  : approuvé automatiquement
  0.4 → 0.7  : décision humaine requise
  0.7 → 1.0  : rejeté automatiquement
"""

from state import ParsedData, RiskHistory

BLACKLISTED_COUNTRIES = ["KP", "IR", "SY", "MM", "CU", "RU"]
PEP_PROFESSIONS = ["politician", "minister", "military_officer", "judge"]


def compute_risk(parsed_data: ParsedData, risk_history: RiskHistory) -> float:
    score = 0.0

    # ── BLOC IDENTITÉ (35% du score total) ──────────────────────

    # Cohérence des documents (poids 25%)
    fields_ok = all([
        parsed_data.name,
        parsed_data.dob,
        parsed_data.id_number
    ])
    if not fields_ok:
        score += 0.25

    # Qualité du document (poids 10%)
    quality_scores = {"good": 0.0, "blurry": 0.15, "expired": 0.25}
    score += quality_scores.get(parsed_data.doc_quality or "good", 0.15)

    # ── BLOC HISTORIQUE BANCAIRE (50% du score total) ────────────

    # Comptes précédents (poids 20%)
    if risk_history.account_count == 0:
        score += 0.15
    elif risk_history.account_count == 1:
        score += 0.08
    # 2+ comptes → pas de risque

    # Incidents passés (poids 20%)
    incident_scores = {
        "forced_closure": 0.30,
        "unpaid_debt":    0.20,
        "dispute":        0.12,
    }
    for incident in risk_history.incidents:
        score += incident_scores.get(incident, 0.08)

    # Ancienneté bancaire (poids 10%)
    if risk_history.years_banking == 0:
        score += 0.10
    elif risk_history.years_banking < 5:
        score += 0.05
    # 5+ ans → pas de risque

    # ── BLOC CONTEXTE (15% du score total) ──────────────────────

    # Pays d'origine (poids 10%)
    if parsed_data.country_code in BLACKLISTED_COUNTRIES:
        score += 0.15

    # Profession / exposition politique (poids 5%)
    if parsed_data.profession in PEP_PROFESSIONS:
        score += 0.08

    return min(round(score, 2), 1.0)


def get_decision(score: float) -> str:
    """Traduit le score en décision lisible."""
    if score < 0.4:
        return "approved"
    elif score <= 0.7:
        return "waiting_human"
    else:
        return "rejected"