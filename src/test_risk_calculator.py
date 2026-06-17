"""
test_risk_calculator.py
-----------------------
Teste compute_risk() sur les 3 scénarios connus.
"""

import sys
sys.path.insert(0, ".")

from state import ParsedData, RiskHistory
from risk_calculator import compute_risk, get_decision


def sep(titre):
    print(f"\n{'='*50}")
    print(f"  {titre}")
    print('='*50)


# ── SCÉNARIO 1 : Client propre ───────────────────────
sep("SCÉNARIO 1 — Client propre")

score = compute_risk(
    ParsedData(
        name="Jean Dupont",
        dob="1985-03-12",
        id_number="A123456",
        doc_quality="good",
        country_code="CM",
        profession="engineer"
    ),
    RiskHistory(account_count=4, incidents=[], years_banking=8)
)
decision = get_decision(score)
print(f"Score    : {score}")
print(f"Décision : {decision}")
assert score < 0.4,  f"Attendu < 0.4, obtenu {score}"
assert decision == "approved"
print("✓ Scénario 1 validé")


# ── SCÉNARIO 2 : Client ambigu ───────────────────────
sep("SCÉNARIO 2 — Client ambigu")

score = compute_risk(
    ParsedData(
        name="Paul Mbarga",
        dob="1990-07-22",
        id_number="B789012",
        doc_quality="blurry",
        country_code="CM",
        profession="engineer"
    ),
    RiskHistory(account_count=1, incidents=["dispute"], years_banking=2)
)
decision = get_decision(score)
print(f"Score    : {score}")
print(f"Décision : {decision}")
assert 0.4 <= score <= 0.7, f"Attendu entre 0.4 et 0.7, obtenu {score}"
assert decision == "waiting_human"
print("✓ Scénario 2 validé")


# ── SCÉNARIO 3 : Client à risque élevé ───────────────
sep("SCÉNARIO 3 — Client risqué")

score = compute_risk(
    ParsedData(
        name=None,
        dob=None,
        id_number="C000000",
        doc_quality="expired",
        country_code="IR",
        profession="politician"
    ),
    RiskHistory(account_count=0, incidents=["forced_closure"], years_banking=0)
)
decision = get_decision(score)
print(f"Score    : {score}")
print(f"Décision : {decision}")
assert score >= 0.7, f"Attendu >= 0.7, obtenu {score}"
assert decision == "rejected"
print("✓ Scénario 3 validé")


sep("TOUS LES TESTS PASSENT ✓")