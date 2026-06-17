"""
test_agents.py
--------------
Teste chaque agent indépendamment.
L'Agent 1 nécessite une clé API Anthropic dans le .env
Les Agents 2 et 3 sont testables sans clé API.
"""

import sys
import os
sys.path.insert(0, ".")

from dotenv import load_dotenv
load_dotenv()

from state import KYCState, ParsedData, RiskHistory
from agents import agent_history_checker, agent_risk_calculator


def sep(titre):
    print(f"\n{'='*50}")
    print(f"  {titre}")
    print('='*50)


# ── TEST AGENT 2 — pas besoin de clé API ─────────────────────
sep("TEST AGENT 2 — Historique bancaire")

# Cas : client avec historique connu
state = KYCState(thread_id="test-agent2-001", raw_documents=[])
state.parsed_data = ParsedData(
    name="Jean Dupont",
    dob="1985-03-12",
    id_number="A123456",
    doc_quality="good",
    country_code="CM",
    profession="engineer"
)
state = agent_history_checker(state)
assert state.risk_history is not None
assert state.risk_history.account_count == 4
assert state.risk_history.incidents == []
print(f"✓ Historique trouvé : {state.risk_history.account_count} compte(s)")

# Cas : client inconnu
state2 = KYCState(thread_id="test-agent2-002", raw_documents=[])
state2.parsed_data = ParsedData(id_number="INCONNU999", doc_quality="good")
state2 = agent_history_checker(state2)
assert state2.risk_history.account_count == 0
print(f"✓ Client inconnu → nouveau profil créé")
print("✓ Agent 2 validé")


# ── TEST AGENT 3 — pas besoin de clé API ─────────────────────
sep("TEST AGENT 3 — Score de risque")

# Scénario 1 : client propre → approuvé
s1 = KYCState(thread_id="test-agent3-001", raw_documents=[])
s1.parsed_data = ParsedData(
    name="Jean Dupont", dob="1985-03-12", id_number="A123456",
    doc_quality="good", country_code="CM", profession="engineer"
)
s1.risk_history = RiskHistory(account_count=4, incidents=[], years_banking=8)
s1 = agent_risk_calculator(s1)
assert s1.status == "approved"
assert s1.risk_score < 0.4
print(f"✓ Scénario propre   → score={s1.risk_score} | {s1.status}")

# Scénario 2 : client ambigu → waiting_human
s2 = KYCState(thread_id="test-agent3-002", raw_documents=[])
s2.parsed_data = ParsedData(
    name="Paul Mbarga", dob="1990-07-22", id_number="B789012",
    doc_quality="blurry", country_code="CM", profession="engineer"
)
s2.risk_history = RiskHistory(account_count=1, incidents=["dispute"], years_banking=2)
s2 = agent_risk_calculator(s2)
assert s2.status == "waiting_human"
assert 0.4 <= s2.risk_score <= 0.7
print(f"✓ Scénario ambigu   → score={s2.risk_score} | {s2.status}")

# Scénario 3 : client risqué → rejeté
s3 = KYCState(thread_id="test-agent3-003", raw_documents=[])
s3.parsed_data = ParsedData(
    name=None, dob=None, id_number="C000000",
    doc_quality="expired", country_code="IR", profession="politician"
)
s3.risk_history = RiskHistory(account_count=0, incidents=["forced_closure"], years_banking=0)
s3 = agent_risk_calculator(s3)
assert s3.status == "rejected"
assert s3.risk_score >= 0.7
print(f"✓ Scénario risqué   → score={s3.risk_score} | {s3.status}")
print("✓ Agent 3 validé")


# ── TEST AGENT 1 — nécessite clé API ─────────────────────────
sep("TEST AGENT 1 — Parsing document (Claude API)")

api_key = os.getenv("ANTHROPIC_API_KEY")
if not api_key:
    print("⚠ ANTHROPIC_API_KEY absente dans .env → Agent 1 ignoré")
    print("  Crée un fichier .env avec : ANTHROPIC_API_KEY=sk-ant-...")
else:
    from agents import agent_document_parser
    s_agent1 = KYCState(
        thread_id="test-agent1-001",
        raw_documents=[
            "Nom complet : Marie Ngono",
            "Date de naissance : 15 avril 1992",
            "Numéro CIN : E456789",
            "Qualité document : bon état",
            "Pays d'origine : Cameroun",
            "Profession : comptable"
        ]
    )
    s_agent1 = agent_document_parser(s_agent1)
    assert s_agent1.parsed_data is not None
    assert s_agent1.status == "processing"
    print(f"✓ Agent 1 → nom extrait : {s_agent1.parsed_data.name}")
    print(f"✓ Agent 1 → qualité doc : {s_agent1.parsed_data.doc_quality}")
    print("✓ Agent 1 validé")


sep("TOUS LES TESTS PASSENT ✓")