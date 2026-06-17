"""
agents.py
---------
Les 3 agents du pipeline KYC.
Chaque fonction reçoit un KYCState, le modifie, et le retourne.
LangGraph appelle ces fonctions comme des noeuds du graphe.
"""

import json
import random
from datetime import datetime

from langchain_anthropic import ChatAnthropic
from state import KYCState, ParsedData, RiskHistory
from risk_calculator import compute_risk, get_decision

# ── Initialisation du LLM ────────────────────────────────────
llm = ChatAnthropic(
    model="claude-haiku-4-5-20251001",
    max_tokens=1024
)


# ════════════════════════════════════════════════════════════
# AGENT 1 — Lecture et parsing des documents
# ════════════════════════════════════════════════════════════

def agent_document_parser(state: KYCState) -> KYCState:
    """
    Lit les documents bruts uploadés par le client.
    Utilise Claude pour en extraire les informations structurées.
    """
    print(f"\n[Agent 1] Parsing documents pour {state.thread_id}...")

    # Construction du prompt pour Claude
    documents_text = "\n".join(state.raw_documents)

    prompt = f"""Tu es un expert KYC bancaire. Analyse ces informations client et extrais les données structurées.

DOCUMENTS CLIENT :
{documents_text}

Réponds UNIQUEMENT avec un objet JSON valide contenant ces champs :
{{
  "name": "prénom et nom complet ou null si absent",
  "dob": "date de naissance format YYYY-MM-DD ou null si absente",
  "id_number": "numéro de pièce d'identité ou null si absent",
  "doc_quality": "good, blurry ou expired",
  "country_code": "code ISO 2 lettres du pays d'origine",
  "profession": "profession déclarée ou null si absente"
}}

Aucun texte avant ou après le JSON."""

    try:
        response = llm.invoke(prompt)
        raw_json = response.content.strip()

        # Nettoyage au cas où Claude ajoute des backticks
        if raw_json.startswith("```"):
            raw_json = raw_json.split("```")[1]
            if raw_json.startswith("json"):
                raw_json = raw_json[4:]

        data = json.loads(raw_json)
        state.parsed_data = ParsedData(**data)
        print(f"[Agent 1] Extrait → {state.parsed_data.name} | {state.parsed_data.doc_quality}")

    except Exception as e:
        print(f"[Agent 1] Erreur parsing : {e} — données partielles conservées")
        state.parsed_data = ParsedData(
            id_number="UNKNOWN",
            doc_quality="blurry"
        )

    state.status = "processing"
    state.updated_at = datetime.utcnow().isoformat()
    return state


# ════════════════════════════════════════════════════════════
# AGENT 2 — Vérification historique bancaire
# ════════════════════════════════════════════════════════════

# Base de données simulée — en production : appel JSON-RPC vers l'API legacy
MOCK_BANKING_DB = {
    "A123456": RiskHistory(account_count=4, incidents=[],                years_banking=8),
    "B789012": RiskHistory(account_count=1, incidents=["dispute"],       years_banking=2),
    "C000000": RiskHistory(account_count=0, incidents=["forced_closure"],years_banking=0),
    "D111111": RiskHistory(account_count=2, incidents=["unpaid_debt"],   years_banking=3),
}


def agent_history_checker(state: KYCState) -> KYCState:
    """
    Interroge la base de données bancaire legacy.
    Retourne l'historique du client (comptes, incidents, ancienneté).
    En production : appel JSON-RPC vers le système core banking.
    """
    print(f"\n[Agent 2] Vérification historique bancaire...")

    id_number = state.parsed_data.id_number if state.parsed_data else None

    if id_number and id_number in MOCK_BANKING_DB:
        state.risk_history = MOCK_BANKING_DB[id_number]
        print(f"[Agent 2] Historique trouvé → "
              f"{state.risk_history.account_count} compte(s) | "
              f"incidents: {state.risk_history.incidents}")
    else:
        # Aucun historique trouvé → premier client ou ID inconnu
        state.risk_history = RiskHistory(
            account_count=0,
            incidents=[],
            years_banking=0
        )
        print(f"[Agent 2] Aucun historique trouvé → profil nouveau client")

    state.updated_at = datetime.utcnow().isoformat()
    return state


# ════════════════════════════════════════════════════════════
# AGENT 3 — Calcul du score de risque et décision
# ════════════════════════════════════════════════════════════

def agent_risk_calculator(state: KYCState) -> KYCState:
    """
    Calcule le score de risque à partir des données des agents 1 et 2.
    Détermine le statut final : approved, waiting_human, ou rejected.
    """
    print(f"\n[Agent 3] Calcul du score de risque...")

    if not state.parsed_data or not state.risk_history:
        print("[Agent 3] Données insuffisantes → rejet par sécurité")
        state.risk_score = 1.0
        state.status = "rejected"
        return state

    score = compute_risk(state.parsed_data, state.risk_history)
    decision = get_decision(score)

    state.risk_score = score
    state.status = decision
    state.updated_at = datetime.utcnow().isoformat()

    print(f"[Agent 3] Score : {score} → Décision : {decision}")
    return state