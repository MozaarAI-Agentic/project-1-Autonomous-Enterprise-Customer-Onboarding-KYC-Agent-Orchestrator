"""
state.py
--------
Définit le KYCState — le dossier numérique partagé entre tous les agents.
C'est l'unique source de vérité qui circule de noeud en noeud dans LangGraph.
"""

from pydantic import BaseModel, Field
from typing import Optional, Literal
from datetime import datetime


class ParsedData(BaseModel):
    """Données extraites du document par l'Agent 1."""
    name: Optional[str] = None
    dob: Optional[str] = None          # date de naissance (YYYY-MM-DD)
    id_number: Optional[str] = None
    doc_quality: Optional[Literal["good", "blurry", "expired"]] = None
    country_code: Optional[str] = None  # code ISO 2 lettres (CM, FR, NG...)
    profession: Optional[str] = None


class RiskHistory(BaseModel):
    """Historique bancaire récupéré par l'Agent 2."""
    account_count: int = 0
    incidents: list[str] = Field(default_factory=list)  # ex: ["dispute", "forced_closure"]
    years_banking: int = 0


class KYCState(BaseModel):
    """
    Le dossier numérique KYC.
    Chaque champ se remplit au fil des agents.
    LangGraph prend un checkpoint PostgreSQL après chaque noeud.
    """

    # --- Identifiant unique du dossier ---
    thread_id: str

    # --- Documents bruts uploadés par le client ---
    raw_documents: list[str] = Field(default_factory=list)

    # --- Rempli par Agent 1 ---
    parsed_data: Optional[ParsedData] = None

    # --- Rempli par Agent 2 ---
    risk_history: Optional[RiskHistory] = None

    # --- Rempli par Agent 3 ---
    risk_score: Optional[float] = None

    # --- Statut courant du dossier ---
    status: Literal[
        "pending",        # dossier créé, traitement pas encore démarré
        "processing",     # agents en cours d'exécution
        "waiting_human",  # score ambigu, en attente de décision Slack
        "approved",       # approuvé (auto ou humain)
        "rejected"        # rejeté (auto ou humain)
    ] = "pending"

    # --- Décision humaine reçue via webhook Slack ---
    human_decision: Optional[Literal["approve", "reject"]] = None

    # --- Métadonnées ---
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at: Optional[str] = None

    def summary(self) -> str:
        """Retourne un résumé lisible du dossier — utile pour les logs."""
        name = self.parsed_data.name if self.parsed_data else "inconnu"
        score = f"{self.risk_score:.2f}" if self.risk_score is not None else "non calculé"
        return (
            f"[KYC {self.thread_id}] "
            f"Client: {name} | "
            f"Score: {score} | "
            f"Statut: {self.status}"
        )