"""
Provider pour les entretiens en présentiel — stub.

Ne fait aucun appel externe. Retourne un MeetingInfo avec les informations
de lieu fournies dans la requête.
"""

import logging
from datetime import datetime, timezone

from app.schemas.create_interview_response import MeetingInfo
from app.services.interview_format.base_provider import BaseMeetingProvider

logger = logging.getLogger(__name__)


class InPersonProvider(BaseMeetingProvider):
    """Provider pour les entretiens en présentiel.

    Aucune intégration externe. Retourne un MeetingInfo minimaliste
    avec le lieu de l'entretien.
    """

    def create_meeting(
        self,
        interview_id: str,
        candidate_name: str,
        recruiter_email: str,
        scheduled_at: datetime,
        duration_minutes: int,
        interview_format: str,
        location: str | None = None,
        **kwargs,
    ) -> MeetingInfo:
        """Retourne un MeetingInfo pour un entretien en présentiel.

        Args:
            interview_id: Identifiant interne de l'entretien.
            candidate_name: Nom du candidat.
            recruiter_email: Email du recruteur.
            scheduled_at: Date et heure prévues.
            duration_minutes: Durée en minutes.
            interview_format: Le format demandé.
            location: Adresse physique de l'entretien.

        Returns:
            MeetingInfo avec le lieu renseigné et sans lien de réunion.
        """
        if scheduled_at.tzinfo is None:
            scheduled_at = scheduled_at.replace(tzinfo=timezone.utc)

        logger.info(
            "Entretien présentiel %s — candidat=%s lieu=%s",
            interview_id,
            candidate_name,
            location or "non précisé",
        )

        return MeetingInfo(
            meeting_id=f"local-{interview_id}",
            meeting_link=None,
            meeting_provider="none",
            google_event_id="",
            scheduled_at=scheduled_at,
            duration_minutes=duration_minutes,
            organizer_email=recruiter_email,
            meeting_code=None,
            meeting_password=None,
            location=location,
            phone_number=None,
        )
