"""
test_graph.py
-------------
Teste le graphe complet sur les 3 scénarios.
Utilise MemorySaver — pas besoin de PostgreSQL.
L'Agent 1 est mocké pour ne pas nécessiter de clé API.
"""

import sys
sys.path.insert(0, ".")

from unittest.mock import patch
from state import KYCState, ParsedData
from graph import build_graph


def sep(titre):
    print(f"\n{'='*50}")
    print(f"  {titre}")
    print('='*50)


# ── Mock Agent 1 pour éviter l'appel API ─────────────────────
def mock_agent_parser(state: KYCState) -> KYCState:
    """Remplace l'Agent 1 pendant les tests — pas d'appel Claude."""
    profiles = {
        "thread-propre":  ParsedData(name="Jean Dupont",  dob="1985-03-12", id_number="A123456", doc_quality="good",   country_code="CM", profession="engineer"),
        "thread-ambigu":  ParsedData(name="Paul Mbarga",  dob="1990-07-22", id_number="B789012", doc_quality="blurry",  country_code="CM", profession="engineer"),
        "thread-risque":  ParsedData(name=None,           dob=None,         id_number="C000000", doc_quality="expired", country_code="IR", profession="politician"),
    }
    state.parsed_data = profiles.get(state.thread_id, ParsedData(id_number="UNKNOWN", doc_quality="blurry"))
    state.status = "processing"
    return state


# ── SCÉNARIO 1 : Client propre ───────────────────────────────
sep("SCÉNARIO 1 — Client propre (approuvé automatiquement)")

with patch("graph.agent_document_parser", mock_agent_parser):
    g = build_graph(use_memory=True)
    config = {"configurable": {"thread_id": "thread-propre"}}
    state = KYCState(thread_id="thread-propre", raw_documents=["doc_jean.pdf"])

    for event in g.stream(state, config):
        node = list(event.keys())[0]
        s = list(event.values())[0]
        
        # Sécurisation face aux types de retours de LangGraph
        status_val = s.get('status', 'N/A') if isinstance(s, dict) else 'processing'
        print(f"  → Noeud : {node} | statut : {status_val}")

    final = g.get_state(config).values
    assert final["status"] == "approved"
    assert final["risk_score"] < 0.4
    print(f"✓ Résultat final : {final['status']} | score : {final['risk_score']}")


# ── SCÉNARIO 2 : Client ambigu ───────────────────────────────
sep("SCÉNARIO 2 — Client ambigu (Human-in-the-Loop)")

with patch("graph.agent_document_parser", mock_agent_parser):
    g = build_graph(use_memory=True)
    config = {"configurable": {"thread_id": "thread-ambigu"}}
    state = KYCState(thread_id="thread-ambigu", raw_documents=["doc_paul.pdf"])

    for event in g.stream(state, config):
        node = list(event.keys())[0]
        s = list(event.values())[0]
        
        # Sécurisation spécifique pour l'interruption (HITL)
        status_val = s.get('status', 'N/A') if isinstance(s, dict) else 'waiting_human'
        print(f"  → Noeud : {node} | statut : {status_val}")

    # Le graphe doit être en pause avant notify_human
    current = g.get_state(config)
    assert current.values["status"] == "waiting_human"
    print(f"✓ Graphe en pause | score : {current.values['risk_score']}")

    # Simulation de la décision humaine via Slack
    print(f"\n[HITL] Simulation décision humaine → Approuver")
    g.update_state(config, {"human_decision": "approve", "status": "approved"})

    # Reprise du graphe
    for event in g.stream(None, config):
        node = list(event.keys())[0]
        s = list(event.values())[0]
        
        # Sécurisation lors de la reprise de flux
        status_val = s.get('status', 'N/A') if isinstance(s, dict) else 'processing'
        print(f"  → Reprise noeud : {node} | statut : {status_val}")

    final = g.get_state(config).values
    assert final["status"] == "approved"
    assert final["human_decision"] == "approve"
    print(f"✓ Résultat final : {final['status']} | décision humaine : {final['human_decision']}")


# ── SCÉNARIO 3 : Client risqué ───────────────────────────────
sep("SCÉNARIO 3 — Client risqué (rejeté automatiquement)")

with patch("graph.agent_document_parser", mock_agent_parser):
    g = build_graph(use_memory=True)
    config = {"configurable": {"thread_id": "thread-risque"}}
    state = KYCState(thread_id="thread-risque", raw_documents=["doc_inconnu.pdf"])

    for event in g.stream(state, config):
        node = list(event.keys())[0]
        s = list(event.values())[0]
        
        # Sécurisation du troisième flux
        status_val = s.get('status', 'N/A') if isinstance(s, dict) else 'processing'
        print(f"  → Noeud : {node} | statut : {status_val}")

    final = g.get_state(config).values
    assert final["status"] == "rejected"
    assert final["risk_score"] >= 0.7
    print(f"✓ Résultat final : {final['status']} | score : {final['risk_score']}")


sep("TOUS LES TESTS PASSENT ✓")