"""
api.py
------
API FastAPI — expose le système KYC au monde extérieur.

Trois routes :
  POST /kyc/start        → démarre un nouveau dossier KYC
  POST /slack/webhook    → reçoit la décision humaine depuis Slack
  GET  /kyc/{thread_id}  → consulte l'état d'un dossier
"""

import uuid
from datetime import datetime
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from state import KYCState
from graph import graph

load_dotenv()

app = FastAPI(
    title="KYC Orchestrator",
    description="Système multi-agent de vérification KYC avec Human-in-the-Loop",
    version="1.0.0"
)


# ── Modèles de requête ───────────────────────────────────────

class KYCStartRequest(BaseModel):
    """Corps de la requête pour démarrer un dossier KYC."""
    documents: list[str]
    thread_id: str | None = None


class SlackWebhookRequest(BaseModel):
    """Corps du webhook Slack — décision humaine."""
    thread_id: str
    decision: str  # "approve" ou "reject"


# ── Helpers ──────────────────────────────────────────────────

def _get_status(val) -> str:
    """Extrait le statut depuis un événement LangGraph (dict, objet, ou tuple)."""
    if isinstance(val, dict):
        return val.get("status", "?")
    if hasattr(val, "status"):
        return val.status
    return "?"


def _get_message(status: str) -> str:
    messages = {
        "approved":      "Dossier approuvé. Le compte peut être ouvert.",
        "rejected":      "Dossier rejeté. Le profil présente un risque trop élevé.",
        "waiting_human": "Dossier en attente de validation humaine via Slack.",
        "processing":    "Dossier en cours de traitement.",
        "pending":       "Dossier en attente de traitement."
    }
    return messages.get(status, "Statut inconnu.")


def _extract_client_name(final: dict) -> str | None:
    """Extrait le nom du client depuis l'état final."""
    parsed = final.get("parsed_data")
    if not parsed:
        return None
    if isinstance(parsed, dict):
        return parsed.get("name")
    return getattr(parsed, "name", None)


# ── ROUTE 1 : Démarrer un dossier KYC ───────────────────────

@app.post("/kyc/start")
async def start_kyc(request: KYCStartRequest):
    """
    Démarre un nouveau dossier KYC.
    Lance le pipeline multi-agent et retourne le résultat.
    """
    thread_id = request.thread_id or f"kyc-{uuid.uuid4().hex[:8]}"
    config    = {"configurable": {"thread_id": thread_id}}

    print(f"\n{'='*50}")
    print(f"[API] Nouveau dossier KYC → {thread_id}")
    print(f"[API] Documents reçus : {len(request.documents)}")
    print('='*50)

    initial_state = KYCState(
        thread_id=thread_id,
        raw_documents=request.documents,
        created_at=datetime.utcnow().isoformat()
    )

    try:
        for event in graph.stream(initial_state, config):
            for node, val in event.items():
                status = _get_status(val)
                print(f"[API] Noeud : {node} | statut : {status}")

        final = graph.get_state(config).values

        return JSONResponse(content={
            "thread_id":   thread_id,
            "status":      final.get("status"),
            "risk_score":  final.get("risk_score"),
            "client_name": _extract_client_name(final),
            "message":     _get_message(final.get("status", "")),
            "created_at":  final.get("created_at")
        })

    except Exception as e:
        print(f"[API] Erreur : {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ── ROUTE 2 : Webhook Slack ──────────────────────────────────

@app.post("/slack/webhook")
async def slack_webhook(request: SlackWebhookRequest):
    """
    Reçoit la décision humaine depuis Slack.
    Met à jour l'état du dossier et reprend le graphe.
    """
    if request.decision not in ["approve", "reject"]:
        raise HTTPException(
            status_code=400,
            detail="Décision invalide. Valeurs acceptées : 'approve' ou 'reject'"
        )

    config = {"configurable": {"thread_id": request.thread_id}}
    print(f"\n[SLACK] Décision reçue → {request.decision} | dossier : {request.thread_id}")

    try:
        current = graph.get_state(config)
        if not current or not current.values:
            raise HTTPException(
                status_code=404,
                detail=f"Dossier {request.thread_id} introuvable"
            )

        current_status = current.values.get("status")
        if current_status != "waiting_human":
            raise HTTPException(
                status_code=400,
                detail=f"Dossier {request.thread_id} n'est pas en attente (statut : {current_status})"
            )

        new_status = "approved" if request.decision == "approve" else "rejected"
        graph.update_state(config, {
            "human_decision": request.decision,
            "status":         new_status,
            "updated_at":     datetime.utcnow().isoformat()
        })

        for event in graph.stream(None, config):
            for node, val in event.items():
                print(f"[SLACK] Reprise noeud : {node}")

        final = graph.get_state(config).values

        return JSONResponse(content={
            "thread_id":      request.thread_id,
            "status":         final.get("status"),
            "human_decision": request.decision,
            "message":        _get_message(final.get("status", ""))
        })

    except HTTPException:
        raise
    except Exception as e:
        print(f"[SLACK] Erreur : {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ── ROUTE 3 : Consulter un dossier ──────────────────────────

@app.get("/kyc/{thread_id}")
async def get_kyc_status(thread_id: str):
    """Retourne l'état actuel d'un dossier KYC."""
    config = {"configurable": {"thread_id": thread_id}}

    try:
        current = graph.get_state(config)
        if not current or not current.values:
            raise HTTPException(
                status_code=404,
                detail=f"Dossier {thread_id} introuvable"
            )

        v = current.values

        return JSONResponse(content={
            "thread_id":   thread_id,
            "status":      v.get("status"),
            "risk_score":  v.get("risk_score"),
            "client_name": _extract_client_name(v),
            "created_at":  v.get("created_at"),
            "updated_at":  v.get("updated_at")
        })

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Point d'entrée ───────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=True)