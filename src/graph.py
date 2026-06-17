"""
graph.py
--------
Assemble les 3 agents dans un StateGraph LangGraph.
Gère la persistance PostgreSQL et le routage conditionnel.
"""

import os
from dotenv import load_dotenv
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from state import KYCState
from agents import (
    agent_document_parser,
    agent_history_checker,
    agent_risk_calculator
)

load_dotenv()


# ── Routeur conditionnel ─────────────────────────────────────

def route_after_risk(state: KYCState) -> str:
    """
    Après l'Agent 3, décide du prochain noeud :
    - waiting_human → on s'arrête et on attend Slack
    - approved      → fin du graphe
    - rejected      → fin du graphe
    """
    if state.status == "waiting_human":
        return "notify_human"
    return "end"


def notify_human(state: KYCState) -> KYCState:
    """
    Noeud de notification humaine.
    En production : envoie un message Slack avec boutons Approuver/Rejeter.
    Ici : simule la notification avec un print.
    """
    print(f"\n[HITL] ⚠ Dossier {state.thread_id} nécessite une décision humaine")
    print(f"[HITL] Score : {state.risk_score} | Client : {state.parsed_data.name if state.parsed_data else 'inconnu'}")
    print(f"[HITL] → Message Slack envoyé avec boutons Approuver / Rejeter")
    print(f"[HITL] → Graphe en pause — en attente du webhook...")
    return state


# ── Construction du graphe ───────────────────────────────────

def build_graph(use_memory: bool = True):
    """
    Construit et compile le graphe LangGraph.

    use_memory=True  → persistance en mémoire (pour les tests locaux)
    use_memory=False → persistance PostgreSQL (pour la production)
    """

    builder = StateGraph(KYCState)

    # Ajout des noeuds
    builder.add_node("parse_docs",    agent_document_parser)
    builder.add_node("check_history", agent_history_checker)
    builder.add_node("calc_risk",     agent_risk_calculator)
    builder.add_node("notify_human",  notify_human)

    # Définition du noeud de départ
    builder.set_entry_point("parse_docs")

    # Connexions séquentielles
    builder.add_edge("parse_docs",    "check_history")
    builder.add_edge("check_history", "calc_risk")

    # Routage conditionnel après calcul du risque
    builder.add_conditional_edges(
        "calc_risk",
        route_after_risk,
        {
            "notify_human": "notify_human",
            "end":          END
        }
    )

    # Après notification humaine → fin (le graphe reprend via webhook)
    builder.add_edge("notify_human", END)

    # Checkpointer : mémoire pour les tests, PostgreSQL pour la prod
    if use_memory:
        checkpointer = MemorySaver()
    else:
        # Pour la prod — décommente quand PostgreSQL est configuré
        # from langgraph.checkpoint.postgres import PostgresSaver
        # checkpointer = PostgresSaver.from_conn_string(os.getenv("DATABASE_URL"))
        checkpointer = MemorySaver()

    return builder.compile(
        checkpointer=checkpointer,
        interrupt_before=["notify_human"]
    )


# ── Instance globale du graphe ───────────────────────────────
graph = build_graph(use_memory=True)