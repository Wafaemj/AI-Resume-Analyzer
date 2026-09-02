"""
Route FastAPI pour la création officielle d'un entretien — M3.3.

Ce module déclare le router de création avec injection de dépendances pour :
- ``InMemoryInterviewRepository`` (singleton lru_cache)
- ``InterviewCreationService`` (instancié par requête avec le repository)

Le endpoint POST /v1/create-interview supporte les 3 formats d'entretien :
- Video : Google Meet (implémenté), Zoom/Teams (stub → 501)
- Phone : Twilio (stub — PhoneProvider)
- In-person : pas d'appel externe (InPersonProvider)

Gestion des erreurs :
    - GoogleAuthError              → 401
    - GoogleQuotaError             → 429
    - GoogleMeetCreationError      → 502
    - GoogleTimeoutError           → 504
    - GoogleCalendarError          → 502 (base)
    - ConsentRequiredError         → 422
    - InvalidInterviewFormatError  → 422
    - InterviewDateInPastError     → 422
    - ProviderNotImplementedError  → 501
    Ces erreurs héritent de MercureInterviewBaseException et sont capturées
    par le handler centralisé dans main.py.
"""

import logging
import time
from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import ValidationError

from app.core.exceptions import (
    GoogleCalendarError,
    MercureInterviewBaseException,
    ProviderNotImplementedError,
)
from app.repositories.interview_repository import (
    AbstractInterviewRepository,
    InMemoryInterviewRepository,
)
from app.schemas.create_interview_request import CreateInterviewRequest
from app.schemas.create_interview_response import CreateInterviewResponse
from app.services.interview_creation_service import InterviewCreationService

logger = logging.getLogger(__name__)

router = APIRouter(
    tags=["Interview Creation"]
)


# ── Singletons (lru_cache) ─────────────────────────────────────────────────────


@lru_cache(maxsize=1)
def get_interview_repository() -> AbstractInterviewRepository:
    """Singleton du repository d'entretiens.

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
    summary="Crée officiellement un entretien (vidéo, téléphone ou présentiel)",
    description=(
        "Crée un entretien officiel avec le fournisseur de réunion approprié. "
        "Formats supportés : video (Google Meet, Zoom*, Teams*), phone (Twilio*), "
        "in_person (présentiel sans lien). "
        "L'entretien est automatiquement persisté et la réponse est structurée pour Odoo. "
        "(*) Provider en cours d'intégration — retourne HTTP 501."
    ),
    responses={
        201: {
            "description": "Entretien créé et persisté avec succès.",
            "model": CreateInterviewResponse,
        },
        400: {"description": "Données invalides (erreur métier)."},
        401: {"description": "Credentials Google OAuth2 invalides ou expirés."},
        422: {
            "description": (
                "Erreur de validation : données manquantes, format↔provider incompatible, "
                "date dans le passé, enregistrement activé sans consentement, "
                "lieu manquant pour présentiel, numéro manquant pour téléphonique."
            ),
        },
        429: {"description": "Quota Google Calendar API dépassé."},
        501: {"description": "Fournisseur de réunion non encore implémenté (Zoom, Teams)."},
        502: {"description": "Erreur Google Calendar API (création de l'événement ou du Meet)."},
        504: {"description": "Timeout lors de la communication avec Google Calendar."},
        500: {"description": "Erreur interne du serveur."},
    },
)
async def create_interview(
    request: CreateInterviewRequest,
    service: Annotated[InterviewCreationService, Depends(get_interview_service)],
) -> CreateInterviewResponse:
    """Endpoint de création d'entretien multi-format.

    Crée un entretien selon le format demandé (video, phone, in_person),
    résout le provider approprié, persiste l'entretien dans le repository
    et retourne une réponse structurée pour Odoo.

    Args:
        request: Payload de création validé par Pydantic.
        service: ``InterviewCreationService`` injecté par FastAPI.

    Returns:
        ``CreateInterviewResponse`` structurée pour Odoo.
    """
    start_time = time.time()
    logger.info(
        "Requête reçue: création d'entretien — candidat=%s job=%s format=%s provider=%s scheduled=%s",
        request.candidate.candidate_id,
        request.job.job_id,
        request.planning.interview_format,
        request.planning.provider,
        request.planning.scheduled_at.isoformat(),
    )

    try:
        response = service.build_interview(request)

        duration = time.time() - start_time
        logger.info(
            "Entretien %s créé en %.2fs — format=%s provider=%s meet_link=%s location=%s",
            response.interview_id,
            duration,
            response.interview_format,
            response.provider,
            response.meeting.meeting_link,
            response.meeting.location,
        )
        return response

    except MercureInterviewBaseException:
        # Capturées par le handler centralisé de main.py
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
