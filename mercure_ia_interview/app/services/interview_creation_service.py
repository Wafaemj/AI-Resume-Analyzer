"""
Service de création officielle d'un entretien — M3.3.

Ce service orchestre la création d'un entretien en délégant :
- La réunion / modalité   → ``ProviderFactory`` → ``BaseMeetingProvider``
- La persistance          → ``AbstractInterviewRepository``

Aucune logique Google, Zoom, Twilio ni logique de stockage ne se trouve ici.

Workflow:
    1. Génération d'un interview_id unique.
    2. Résolution dynamique du provider depuis la requête.
    3. Création de la réunion via le provider résolu.
    4. Construction de la réponse HTTP (CreateInterviewResponse).
    5. Persistance de l'entretien dans le repository (InterviewRecord).
    6. Retour de la réponse HTTP — contrat JSON structuré pour Odoo.

Architecture:
    Route → InterviewCreationService
                ├── ProviderFactory  → GoogleMeetProvider
                │                    → InPersonProvider
                │                    → PhoneProvider
                └── AbstractInterviewRepository (persistance)
"""

import logging

from app.repositories.interview_repository import (
    AbstractInterviewRepository,
    InterviewRecord,
)
from app.schemas.create_interview_request import CreateInterviewRequest
from app.schemas.create_interview_response import (
    CreateInterviewResponse,
    InterviewStatus,
    MeetingInfo,
    RecordingInfo,
)
from app.services.interview_format.provider_factory import ProviderFactory
from app.utils.interview_id_generator import InterviewIdGenerator

logger = logging.getLogger(__name__)


class InterviewCreationService:
    """Service gérant la logique métier de création officielle d'un entretien.

    Après la création, l'entretien est automatiquement persisté dans le
    repository injecté afin qu'il puisse être retrouvé ultérieurement.

    Ce service ne contient aucune logique de fournisseur et aucune logique de stockage.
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

    def _resolve_provider_name(self, request_data: CreateInterviewRequest) -> str:
        """Résout le nom du provider depuis la requête.

        Logique :
        - Si le format est 'in_person' ou 'onsite' → 'none' (pas de meeting externe)
        - Si le format est 'phone' → 'twilio' (stub pour l'instant)
        - Si un provider explicite est fourni → l'utiliser
        - Sinon → 'google_meet' par défaut pour la vidéo

        Args:
            request_data: Données de création validées.

        Returns:
            Nom du provider à instancier.
        """
        fmt = request_data.planning.interview_format.lower()
        explicit_provider = request_data.planning.provider.lower()

        if fmt in ("in_person", "onsite"):
            return "none"
        elif fmt == "phone":
            return "twilio" if explicit_provider == "none" else explicit_provider
        else:
            # Vidéo : utiliser le provider explicite, ou google_meet par défaut
            return explicit_provider if explicit_provider != "none" else "google_meet"

    def build_interview(self, request_data: CreateInterviewRequest) -> CreateInterviewResponse:
        """Orchestre la création complète d'un entretien.

        Steps:
            1. Génère un ``interview_id`` unique.
            2. Résout le provider depuis la requête (format + provider explicite).
            3. Crée la réunion via le provider résolu.
            4. Construit la réponse HTTP structurée pour Odoo.
            5. Persiste l'entretien dans le repository.
            6. Retourne la réponse HTTP.

        Args:
            request_data: Données de création validées par Pydantic.

        Returns:
            ``CreateInterviewResponse`` avec les informations de réunion/lieu/numéro.
        """
        # 1. Génération de l'ID
        interview_id = self.generate_interview_id()

        # 2. Résolution du provider
        provider_name = self._resolve_provider_name(request_data)
        fmt = request_data.planning.interview_format.lower()

        logger.info(
            "Création de l'entretien %s — candidat=%s format=%s provider=%s",
            interview_id,
            request_data.candidate.candidate_name,
            fmt,
            provider_name,
        )

        # 3. Création du meeting via le provider
        provider = ProviderFactory.get_provider(provider_name)
        meeting_info: MeetingInfo = provider.create_meeting(
            interview_id=interview_id,
            candidate_name=request_data.candidate.candidate_name,
            recruiter_email=request_data.recruiter.recruiter_email,
            scheduled_at=request_data.planning.scheduled_at,
            duration_minutes=request_data.planning.duration_minutes,
            interview_format=fmt,
            location=request_data.planning.location,
            phone_number=request_data.planning.phone_number,
        )

        # 4. Construction des informations de consentement
        recording_info = RecordingInfo(
            recording_enabled=request_data.recording.recording_enabled,
            candidate_consent=request_data.recording.candidate_consent,
            consent_status=(
                "obtained" if request_data.recording.candidate_consent
                else "not_required" if not request_data.recording.recording_enabled
                else "pending"
            ),
        )

        # 5. Construction de la réponse HTTP
        response = CreateInterviewResponse(
            interview_id=interview_id,
            candidate=request_data.candidate,
            job=request_data.job,
            recruiter=request_data.recruiter,
            interview_format=fmt,
            provider=provider_name,
            meeting=meeting_info,
            recording=recording_info,
            guide=request_data.guide,
            status=InterviewStatus.PLANNED,
        )

        # 6. Persistance dans le repository
        record = InterviewRecord(
            interview_id=interview_id,
            candidate=request_data.candidate,
            job=request_data.job,
            recruiter=request_data.recruiter,
            interview_format=fmt,
            provider=provider_name,
            meeting=meeting_info,
            recording=recording_info,
            guide=request_data.guide,
            status=InterviewStatus.PLANNED,
        )
        self.repository.save(record)
        logger.info(
            "Entretien '%s' persisté — total=%d | format=%s | provider=%s | meet_link=%s",
            interview_id,
            self.repository.count(),
            fmt,
            provider_name,
            meeting_info.meeting_link,
        )

        return response
