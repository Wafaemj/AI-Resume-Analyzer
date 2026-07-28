"""
Routes FastAPI pour le planificateur d'entretiens — Phase 1.

Ce module déclare uniquement les routes API. Toute la logique métier
est déléguée à ``InterviewPlanner`` via injection de dépendances FastAPI.

Routes:
    POST /v1/plan-interviews — Planifie les entretiens pour une shortlist.

Design:
    - Aucune logique métier dans ce fichier.
    - Injection de dépendances via ``Depends(get_planner)``.
    - Gestion des erreurs via les handlers FastAPI déclarés dans ``main.py``.
    - Swagger complet : exemples, descriptions, tags, response codes.
"""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Body, Depends, status

from app.core.config import Settings, get_settings
from app.schemas.interview_request import PLAN_INTERVIEW_REQUEST_EXAMPLE, PlanInterviewRequest
from app.schemas.interview_response import PLAN_INTERVIEW_RESPONSE_EXAMPLE, PlanInterviewResponse
from app.services.planner import InterviewPlanner

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/plan-interviews",
    tags=["Interview Planning"],
)


from sqlalchemy.orm import Session

from app.core.database import get_db
from app.repositories.postgres_scoring_repository import PostgresScoringRepository
from app.repositories.recruiter_repository import MockRecruiterRepository
# ── Injection de dépendances ───────────────────────────────────────────────────


def get_planner(
    settings: Annotated[Settings, Depends(get_settings)],
    db: Session = Depends(get_db)
) -> InterviewPlanner:
    """Fournit une instance de ``InterviewPlanner`` avec la configuration injectée.

    Cette fonction est utilisée par FastAPI comme factory de dépendance.
    Elle permet de remplacer facilement le planner dans les tests unitaires.

    Args:
        settings: Configuration applicative injectée par FastAPI.
        db: Session de base de données injectée.

    Returns:
        Instance fraîche de ``InterviewPlanner``.
    """
    scoring_repository = PostgresScoringRepository(db)
    recruiter_repository = MockRecruiterRepository()
    return InterviewPlanner(
        scoring_repository=scoring_repository,
        recruiter_repository=recruiter_repository,
        settings=settings
    )


# ── Endpoints ──────────────────────────────────────────────────────────────────


@router.post(
    "",
    response_model=PlanInterviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Planifier les entretiens d'une shortlist",
    description=(
        "## Planification intelligente des entretiens RH\n\n"
        "Cet endpoint reçoit une shortlist de candidats provenant d'Odoo et génère "
        "automatiquement un plan d'entretiens pour chacun d'eux.\n\n"
        "### Règles appliquées\n\n"
        "**Nombre d'entretiens recommandés :**\n"
        "- `score > 80` ET `niveau == junior` → **1 entretien**\n"
        "- `65 ≤ score ≤ 80` → **2 entretiens**\n"
        "- `score < 65` → **3 entretiens**\n\n"
        "**Format recommandé :**\n"
        "- `candidate.city ≠ recruiter_city` → **Vidéo**\n"
        "- `candidate.city == recruiter_city` → **Présentiel**\n\n"
        "**Tri des candidats :**\n"
        "- Toujours du meilleur score au plus faible (décroissant).\n\n"
        "**Créneaux :**\n"
        "- Les 3 premiers créneaux disponibles du recruteur sont assignés.\n\n"
        "### Extension prévue (Phase 2)\n"
        "- Intégration Google Calendar / Outlook / Zoom\n"
        "- Analyse IA (Whisper + LLM)\n"
        "- Notifications Twilio\n"
        "- Format téléphonique\n"
    ),
    responses={
        200: {
            "description": "Plan d'entretiens généré avec succès.",
            "content": {
                "application/json": {
                    "example": PLAN_INTERVIEW_RESPONSE_EXAMPLE,
                }
            },
        },
        422: {
            "description": (
                "Erreur de validation : shortlist vide, score hors plage, "
                "créneau dans le passé ou candidate_id en doublon."
            ),
            "content": {
                "application/json": {
                    "example": {
                        "detail": [
                            {
                                "type": "value_error",
                                "loc": ["body", "shortlist"],
                                "msg": "List should have at least 1 item after validation.",
                                "input": [],
                            }
                        ]
                    }
                }
            },
        },
        409: {
            "description": "Conflit : aucun créneau disponible pour un ou plusieurs candidats.",
            "content": {
                "application/json": {
                    "example": {
                        "error": "NoAvailableSlotsError",
                        "message": "Aucun créneau disponible pour le candidat 'CAND-001'.",
                        "detail": {"candidate_id": "CAND-001"},
                    }
                }
            },
        },
        500: {
            "description": "Erreur interne du serveur lors de la planification.",
            "content": {
                "application/json": {
                    "example": {
                        "error": "PlanningError",
                        "message": "Erreur inattendue durant la planification des entretiens.",
                        "detail": None,
                    }
                }
            },
        },
    },
)
async def plan_interviews(
    request: Annotated[
        PlanInterviewRequest,
        Body(
            openapi_examples={
                "example_complet": {
                    "summary": "Shortlist de 3 candidats — scores variés",
                    "description": (
                        "Exemple complet avec 3 candidats : "
                        "score > 80 junior (1 entretien), "
                        "score 72 mid (2 entretiens), "
                        "score 40 senior (3 entretiens)."
                    ),
                    "value": PLAN_INTERVIEW_REQUEST_EXAMPLE,
                },
                "example_single": {
                    "summary": "Shortlist d'un seul candidat junior high-score",
                    "description": "Candidat unique avec score > 80 et niveau junior.",
                    "value": {
                        "recruiter_city": "Paris",
                        "session_id": "SESSION-SIMPLE-001",
                        "shortlist": [
                            {
                                "candidate_id": "CAND-X01",
                                "candidate_name": "Sophie Bernard",
                                "score_global": 92.5,
                                "experience_level": "junior",
                                "city": "Bordeaux",
                                "job_title": "Backend Developer",
                                "remote_possible": True,
                                "job_criteria": {
                                    "title": "Backend Developer",
                                    "seniority": "junior",
                                    "complexity": 2,
                                },
                                "recruiter_calendar": {
                                    "available_slots": [
                                        "2026-08-05T09:00:00",
                                        "2026-08-06T10:00:00",
                                        "2026-08-07T14:00:00",
                                    ],
                                },
                            }
                        ],
                    },
                },
            }
        ),
    ],
    planner: Annotated[InterviewPlanner, Depends(get_planner)],
) -> PlanInterviewResponse:
    """Planifie automatiquement les entretiens pour une shortlist de candidats.

    Reçoit la shortlist de candidats depuis Odoo, applique les règles métier
    de planification et retourne un plan d'entretiens complet.

    Args:
        request: Requête de planification contenant la shortlist et le contexte
            du recruteur.
        planner: Instance du planificateur injectée par FastAPI.

    Returns:
        ``PlanInterviewResponse`` contenant tous les plans d'entretien triés
        par rang (meilleur score en premier), les métadonnées de session et
        un message de résumé.

    Raises:
        ShortlistEmptyError (→ 422): Si la shortlist est vide après validation.
        NoAvailableSlotsError (→ 409): Si aucun créneau n'est disponible.
        PlanningError (→ 500): Si une erreur inattendue survient.

    Note:
        Toute la logique métier est dans ``InterviewPlanner.build_plan()``.
        Cette route est exclusivement responsable du mapping HTTP.
    """
    logger.info(
        "Requête reçue: session_id=%s, %d candidats",
        request.session_id,
        len(request.candidate_ids),
    )

    response = planner.build_plan(request)

    logger.info(
        "Réponse générée — success=%s total=%d scheduled=%d pending=%d",
        response.success,
        response.meta.total_candidates,
        response.meta.total_scheduled,
        response.meta.total_pending,
    )

    return response
