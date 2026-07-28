"""
Route FastAPI pour la création officielle d'un entretien — Phase 2 Production.

Ce module déclare le router de création avec injection de dépendances pour :
- ``InMemoryInterviewRepository`` (singleton lru_cache)
- ``GoogleMeetingService`` (singleton lru_cache)
- ``InterviewCreationService`` (instancié par requête avec les deux dépendances)

Le endpoint POST /v1/create-interview crée désormais un vrai événement
Google Calendar avec une conférence Meet intégrée.

Gestion des erreurs Google :
    - GoogleAuthError      → 401
    - GoogleQuotaError     → 429
    - GoogleMeetCreationError → 502
    - GoogleTimeoutError   → 504
    - GoogleCalendarError  → 502 (base)
    Ces erreurs héritent de MercureInterviewBaseException et sont capturées
    par le handler centralisé dans main.py.
"""

import logging
import time
from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import ValidationError

from app.core.exceptions import GoogleCalendarError
from app.repositories.interview_repository import (
    AbstractInterviewRepository,
    InMemoryInterviewRepository,
)
from app.schemas.create_interview_request import CreateInterviewRequest
from app.schemas.create_interview_response import CreateInterviewResponse
from app.services.interview_creation_service import InterviewCreationService
from app.core.config import get_settings

logger = logging.getLogger(__name__)

router = APIRouter(
    tags=["Interview Creation"]
)


# ── Singletons (lru_cache) ─────────────────────────────────────────────────────


@lru_cache(maxsize=1)
def get_interview_repository() -> AbstractInterviewRepository:
    """Singleton du repository d'entretiens partagé avec la Phase 3.

    Returns:
        Instance unique de ``InMemoryInterviewRepository``.
    """
    logger.info("Initialisation du InMemoryInterviewRepository (singleton).")
    return InMemoryInterviewRepository()


# ── Factory du service de création ────────────────────────────────────────────


def get_interview_service(
    repository: Annotated[AbstractInterviewRepository, Depends(get_interview_repository)],
) -> InterviewCreationService:
    """Fournit ``InterviewCreationService`` avec ses dépendances injectées.

    Args:
        repository: Repository singleton injecté.

    Returns:
        Instance de ``InterviewCreationService`` prête à l'emploi.
    """
    return InterviewCreationService(
        repository=repository,
    )


# ── Endpoint ───────────────────────────────────────────────────────────────────


@router.post(
    "/create-interview",
    response_model=CreateInterviewResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crée officiellement un entretien avec Google Meet",
    description=(
        "Crée un événement Google Calendar avec une conférence Google Meet intégrée. "
        "Retourne les vraies informations de réunion (lien Meet, event_id). "
        "L'entretien est automatiquement persisté en mémoire pour la Phase 3."
    ),
    responses={
        201: {"description": "Entretien créé avec Google Meet et persisté avec succès."},
        400: {"description": "Données invalides (erreur métier)."},
        401: {"description": "Credentials Google OAuth2 invalides ou expirés."},
        422: {"description": "Erreur de validation du format des données d'entrée."},
        429: {"description": "Quota Google Calendar API dépassé."},
        502: {"description": "Erreur Google Calendar API (création de l'événement ou du Meet)."},
        504: {"description": "Timeout lors de la communication avec Google Calendar."},
        500: {"description": "Erreur interne du serveur."},
    },
)
async def create_interview(
    request: CreateInterviewRequest,
    service: Annotated[InterviewCreationService, Depends(get_interview_service)],
) -> CreateInterviewResponse:
    """Endpoint de création d'entretien avec Google Meet.

    Crée un événement Google Calendar avec Meet intégré, persiste l'entretien
    dans le repository et retourne les vraies informations de réunion.

    Args:
        request: Payload de création validé par Pydantic.
        service: ``InterviewCreationService`` injecté par FastAPI.

    Returns:
        ``CreateInterviewResponse`` avec le vrai lien Google Meet.
    """
    start_time = time.time()
    logger.info(
        "Requête reçue: création d'entretien pour le candidat %s (format=%s scheduled=%s)",
        request.candidate.candidate_id,
        request.planning.interview_format,
        request.planning.scheduled_at.isoformat(),
    )

    try:
        response = service.build_interview(request)

        duration = time.time() - start_time
        logger.info(
            "Entretien %s créé avec succès en %.2fs — meet_link=%s",
            response.interview_id,
            duration,
            response.meeting.meeting_link,
        )
        return response

    except GoogleCalendarError:
        # Capturées par le handler centralisé de main.py (MercureInterviewBaseException)
        raise

    except ValidationError as ve:
        logger.error("Erreur de validation des données: %s", str(ve))
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Données de création invalides.",
        )
    except ValueError as ve:
        logger.error("Erreur métier: %s", str(ve))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(ve),
        )
    except Exception as e:
        logger.error("Erreur interne lors de la création de l'entretien: %s", str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Une erreur interne est survenue lors de la création de l'entretien.",
        )
