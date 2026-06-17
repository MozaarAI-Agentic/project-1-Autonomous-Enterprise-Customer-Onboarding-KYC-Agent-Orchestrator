"""
test_state.py
-------------
Valide que KYCState se comporte correctement
dans les 3 scénarios connus : propre, ambigu, risqué.
"""

import sys
sys.path.insert(0, ".")

from state import KYCState, ParsedData, RiskHistory


def sep(titre):
    print(f"\n{'='*50}")
    print(f"  {titre}")
    print('='*50)


# ─── SCÉNARIO 1 : Client propre ───────────────────────────────
sep("SCÉNARIO 1 — Client propre")

dossier_propre = KYCState(
    thread_id="kyc-test-001",
    raw_documents=["cin_jean_dupont.pdf", "justif_domicile.pdf"],
)
print(f"Dossier créé     → {dossier_propre.summary()}")
assert dossier_propre.status == "pending"
assert dossier_propre.parsed_data is None
assert dossier_propre.risk_score is None

# Simulation Agent 1
dossier_propre.parsed_data = ParsedData(
    name="Saurel Mozaar",
    dob="1985-03-12",
    id_number="A123456",
    doc_quality="good",
    country_code="CM",
    profession="engineer"
)
dossier_propre.status = "processing"
print(f"Après Agent 1    → {dossier_propre.summary()}")

# Simulation Agent 2
dossier_propre.risk_history = RiskHistory(
    account_count=4,
    incidents=[],
    years_banking=8
)
print(f"Après Agent 2    → {dossier_propre.summary()}")

# Simulation Agent 3
dossier_propre.risk_score = 0.05
dossier_propre.status = "approved"
print(f"Après Agent 3    → {dossier_propre.summary()}")
assert dossier_propre.status == "approved"
assert dossier_propre.risk_score < 0.4
print("✓ Scénario 1 validé")


# ─── SCÉNARIO 2 : Client ambigu ───────────────────────────────
sep("SCÉNARIO 2 — Client ambigu (Human-in-the-Loop)")

dossier_ambigu = KYCState(
    thread_id="kyc-test-002",
    raw_documents=["cin_paul_mbarga.pdf"],
)

dossier_ambigu.parsed_data = ParsedData(
    name="Paul Mbarga",
    dob="1990-07-22",
    id_number="B789012",
    doc_quality="blurry",
    country_code="CM",
    profession="engineer"
)
dossier_ambigu.risk_history = RiskHistory(
    account_count=1,
    incidents=["dispute"],
    years_banking=2
)
dossier_ambigu.risk_score = 0.45
dossier_ambigu.status = "waiting_human"
print(f"Avant décision   → {dossier_ambigu.summary()}")
assert dossier_ambigu.status == "waiting_human"
assert 0.4 <= dossier_ambigu.risk_score <= 0.7

# Simulation réponse Slack
dossier_ambigu.human_decision = "approve"
dossier_ambigu.status = "approved"
print(f"Après Slack      → {dossier_ambigu.summary()}")
assert dossier_ambigu.human_decision == "approve"
assert dossier_ambigu.status == "approved"
print("✓ Scénario 2 validé")


# ─── SCÉNARIO 3 : Client à risque élevé ──────────────────────
sep("SCÉNARIO 3 — Client à risque élevé (rejet automatique)")

dossier_risque = KYCState(
    thread_id="kyc-test-003",
    raw_documents=["doc_inconnu.pdf"],
)

dossier_risque.parsed_data = ParsedData(
    name=None,
    dob=None,
    id_number="C000000",
    doc_quality="expired",
    country_code="IR",
    profession="politician"
)
dossier_risque.risk_history = RiskHistory(
    account_count=0,
    incidents=["forced_closure"],
    years_banking=0
)
dossier_risque.risk_score = 0.75
dossier_risque.status = "rejected"
print(f"Résultat         → {dossier_risque.summary()}")
assert dossier_risque.status == "rejected"
assert dossier_risque.risk_score >= 0.7
assert dossier_risque.human_decision is None
print("✓ Scénario 3 validé")


# ─── TEST SÉRIALISATION JSON (crucial pour PostgreSQL) ────────
sep("TEST SÉRIALISATION JSON")

json_str = dossier_ambigu.model_dump_json(indent=2)
print(json_str[:300], "...")

recharge = KYCState.model_validate_json(json_str)
assert recharge.thread_id == dossier_ambigu.thread_id
assert recharge.status == dossier_ambigu.status
assert recharge.risk_score == dossier_ambigu.risk_score
print("✓ Sérialisation → désérialisation JSON OK")


sep("TOUS LES TESTS PASSENT ✓")