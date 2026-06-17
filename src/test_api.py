"""
test_api.py
-----------
Teste les routes FastAPI sans lancer de vrai serveur.
Utilise le TestClient de FastAPI.
"""

import sys
sys.path.insert(0, ".")

from unittest.mock import patch
from state import KYCState, ParsedData


# ── Mock Agent 1 — pas d'appel Claude ───────────────────────
def mock_agent_parser(state: KYCState) -> KYCState:
    """Remplace l'Agent 1 pendant les tests."""
    profiles = {
        "test-api-propre": ParsedData(
            name="Jean Dupont", dob="1985-03-12", id_number="A123456",
            doc_quality="good", country_code="CM", profession="engineer"
        ),
        "test-api-ambigu": ParsedData(
            name="Paul Mbarga", dob="1990-07-22", id_number="B789012",
            doc_quality="blurry", country_code="CM", profession="engineer"
        ),
        "test-api-risque": ParsedData(
            name=None, dob=None, id_number="C000000",
            doc_quality="expired", country_code="IR", profession="politician"
        ),
    }
    state.parsed_data = profiles.get(
        state.thread_id,
        ParsedData(id_number="UNKNOWN", doc_quality="blurry")
    )
    state.status = "processing"
    return state


def sep(titre):
    print(f"\n{'='*50}")
    print(f"  {titre}")
    print('='*50)


# Le patch doit être actif AVANT l'import de api et graph
with patch("agents.agent_document_parser", mock_agent_parser):

    from fastapi.testclient import TestClient
    from api import app

    client = TestClient(app)

    # ── TEST 1 : Client propre → approuvé automatiquement ───
    sep("TEST 1 — POST /kyc/start — client propre")

    response = client.post("/kyc/start", json={
        "thread_id": "test-api-propre",
        "documents": ["Nom: Jean Dupont, CIN: A123456"]
    })

    assert response.status_code == 200, \
        f"Attendu 200, obtenu {response.status_code} — {response.text}"
    data = response.json()
    assert data["status"] == "approved", \
        f"Attendu approved, obtenu {data['status']}"
    assert data["risk_score"] < 0.4, \
        f"Score trop élevé : {data['risk_score']}"
    print(f"✓ Status  : {data['status']}")
    print(f"✓ Score   : {data['risk_score']}")
    print(f"✓ Message : {data['message']}")

    # ── TEST 2 : Client ambigu → waiting_human + Slack ──────
    sep("TEST 2 — POST /kyc/start — client ambigu + Slack")

    response = client.post("/kyc/start", json={
        "thread_id": "test-api-ambigu",
        "documents": ["Nom: Paul Mbarga, CIN: B789012"]
    })

    assert response.status_code == 200, \
        f"Attendu 200, obtenu {response.status_code} — {response.text}"
    data = response.json()
    assert data["status"] == "waiting_human", \
        f"Attendu waiting_human, obtenu {data['status']}"
    print(f"✓ Dossier en attente | score : {data['risk_score']}")

    # Simulation décision Slack
    response2 = client.post("/slack/webhook", json={
        "thread_id": "test-api-ambigu",
        "decision":  "approve"
    })
    assert response2.status_code == 200, \
        f"Attendu 200, obtenu {response2.status_code} — {response2.text}"
    data2 = response2.json()
    assert data2["status"] == "approved", \
        f"Attendu approved, obtenu {data2['status']}"
    assert data2["human_decision"] == "approve"
    print(f"✓ Décision Slack → {data2['status']}")
    print(f"✓ human_decision → {data2['human_decision']}")

    # ── TEST 3 : Client risqué → rejeté automatiquement ─────
    sep("TEST 3 — POST /kyc/start — client risqué")

    response = client.post("/kyc/start", json={
        "thread_id": "test-api-risque",
        "documents": ["Nom: inconnu, CIN: C000000"]
    })

    assert response.status_code == 200, \
        f"Attendu 200, obtenu {response.status_code} — {response.text}"
    data = response.json()
    assert data["status"] == "rejected", \
        f"Attendu rejected, obtenu {data['status']}"
    assert data["risk_score"] >= 0.7, \
        f"Score trop bas : {data['risk_score']}"
    print(f"✓ Status : {data['status']}")
    print(f"✓ Score  : {data['risk_score']}")

    # ── TEST 4 : Consulter un dossier existant ───────────────
    sep("TEST 4 — GET /kyc/{thread_id} — dossier existant")

    response = client.get("/kyc/test-api-propre")
    assert response.status_code == 200, \
        f"Attendu 200, obtenu {response.status_code}"
    data = response.json()
    assert data["status"] == "approved"
    print(f"✓ Dossier consulté → {data['status']} | score : {data['risk_score']}")

    # ── TEST 5 : Dossier introuvable → 404 ──────────────────
    sep("TEST 5 — GET /kyc/inexistant → 404")

    response = client.get("/kyc/dossier-inexistant-xyz")
    assert response.status_code == 404, \
        f"Attendu 404, obtenu {response.status_code}"
    print(f"✓ 404 retourné correctement")

    # ── TEST 6 : Décision invalide → 400 ────────────────────
    sep("TEST 6 — POST /slack/webhook — décision invalide")

    response = client.post("/slack/webhook", json={
        "thread_id": "test-api-ambigu",
        "decision":  "maybe"
    })
    assert response.status_code == 400, \
        f"Attendu 400, obtenu {response.status_code}"
    print(f"✓ 400 retourné pour décision invalide")

    # ── TEST 7 : Webhook sur dossier déjà traité → 400 ──────
    sep("TEST 7 — POST /slack/webhook — dossier déjà approuvé")

    response = client.post("/slack/webhook", json={
        "thread_id": "test-api-propre",
        "decision":  "approve"
    })
    assert response.status_code == 400, \
        f"Attendu 400, obtenu {response.status_code}"
    print(f"✓ 400 retourné — dossier déjà traité automatiquement")

    sep("TOUS LES TESTS PASSENT ✓")