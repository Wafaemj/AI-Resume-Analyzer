"""
Service de création officielle d'un entretien — Phase 2 Production.

Ce service orchestre la création d'un entretien en délégant :
- La réunion Google Meet   → ``GoogleMeetingService``
- La persistance           → ``AbstractInterviewRepository``

Aucune logique Google ni logique de stockage ne se trouve ici.

Workflow:
    1. Génération d'un interview_id unique.
    2. Création de la réunion Google Meet via GoogleMeetingService.
    3. Construction de la réponse HTTP (CreateInterviewResponse).
    4. Persistance de l'entretien dans le repository (InterviewRecord).
    5. Retour de la réponse HTTP — contrat JSON inchangé.

Architecture:
    Route → InterviewCreationService
                ├── GoogleMeetingService   (appels Google API)
                └── AbstractInterviewRepository (persistance)
"""

import logging

from app.core.exceptions import GoogleCalendarError
from app.repositories.interview_repository import (
    AbstractInterviewRepository,
    InterviewRecord,
)
from app.schemas.create_interview_request import CreateInterviewRequest
from app.schemas.create_interview_response import (
    CreateInterviewResponse,
    InterviewStatus,
    MeetingInfo,
)
from app.services.interview_format.provider_factory import ProviderFactory
from app.utils.interview_id_generator import InterviewIdGenerator

logger = logging.getLogger(__name__)


class InterviewCreationService:
    """Service gérant la logique métier de création officielle d'un entretien.

    Après la création, l'entretien est automatiquement persisté dans le
    repository injecté afin qu'il puisse être retrouvé par la Phase 3.

    Ce service ne contient aucune logique Google et aucune logique de stockage.
    Il délègue exclusivement à ``ProviderFactory`` et au repository.

    Args:
        repository: Instance de ``AbstractInterviewRepository`` injectée par FastAPI.

    Example:
        >>> service = InterviewCreationService(repository=repo)
        >>> response = service.build_interview(request_data)
    """

    def __init__(
        self,
        repository: AbstractInterviewRepository,
    ) -> None:
        """Initialise le service avec les dépendances injectées.

        Args:
            repository: Repository de persistance des entretiens.
        """
        self.repository = repository

    def generate_interview_id(self) -> str:
        """Génère un identifiant d'entretien unique."""
        interview_id = InterviewIdGenerator.generate_id()
        logger.info("Génération du nouvel ID d'entretien : %s", interview_id)
        return interview_id

    def build_interview(self, request_data: CreateInterviewRequest) -> CreateInterviewResponse:
        """Orchestre la création complète d'un entretien avec le Provider.

        Steps:
            1. Génère un ``interview_id`` unique.
            2. Crée la réunion via ProviderFactory (ex: Google Meet).
            3. Construit la réponse HTTP.
            4. Persiste l'entretien dans le repository.
            5. Retourne la réponse HTTP (contrat JSON inchangé).

        Args:
            request_data: Données de création validées par Pydantic.

        Returns:
            ``CreateInterviewResponse`` avec les vraies informations de réunion.
        """
        # 1. Génération de l'ID
        interview_id = self.generate_interview_id()

        # 2. Création du meeting (ex: Google Meet)
        logger.info(
            "Appel au provider pour l'entretien %s — candidat=%s format=%s",
            interview_id,
            request_data.candidate.candidate_name,
            request_data.planning.interview_format,
        )
        
        provider = ProviderFactory.get_provider("google_meet")
        meeting_info: MeetingInfo = provider.create_meeting(
            interview_id=interview_id,
            candidate_name=request_data.candidate.candidate_name,
            recruiter_email=request_data.recruiter.recruiter_email,
            scheduled_at=request_data.planning.scheduled_at,
            duration_minutes=request_data.planning.duration_minutes,
            interview_format=request_data.planning.interview_format,
        )

        # 3. Construction de la réponse HTTP
        response = CreateInterviewResponse(
            interview_id=interview_id,
            candidate=request_data.candidate,
            recruiter=request_data.recruiter,
            meeting=meeting_info,
            guide=request_data.guide,
            status=InterviewStatus.SCHEDULED,
        )

        # 4. Persistance dans le repository
        record = InterviewRecord(
            interview_id=interview_id,
            candidate=request_data.candidate,
            recruiter=request_data.recruiter,
            meeting=meeting_info,
            guide=request_data.guide,
            status=InterviewStatus.SCHEDULED,
        )
        self.repository.save(record)
        logger.info(
            "Entretien '%s' persisté — total repository : %d | meet_link=%s",
            interview_id,
            self.repository.count(),
            meeting_info.meeting_link,
        )

        return response
