"""
Provider pour les entretiens téléphoniques — stub.

Ne fait aucun appel Twilio réel. Retourne un MeetingInfo avec le numéro
de téléphone fourni dans la requête.

L'intégration réelle Twilio (création de room, enregistrement) sera
ajoutée ultérieurement via TwilioService.
"""

import logging
from datetime import datetime, timezone

from app.schemas.create_interview_response import MeetingInfo
from app.services.interview_format.base_provider import BaseMeetingProvider

logger = logging.getLogger(__name__)


class PhoneProvider(BaseMeetingProvider):
    """Provider pour les entretiens téléphoniques.

    Stub : ne fait aucun appel Twilio réel. Retourne un MeetingInfo
    avec le numéro de téléphone.

    L'intégration Twilio réelle (conference room, enregistrement dual-channel)
    sera connectée via ce provider dans une version ultérieure.
    """

    def create_meeting(
        self,
        interview_id: str,
        candidate_name: str,
        recruiter_email: str,
        scheduled_at: datetime,
        duration_minutes: int,
        interview_format: str,
        phone_number: str | None = None,
        **kwargs,
    ) -> MeetingInfo:
        """Retourne un MeetingInfo pour un entretien téléphonique.

        Args:
            interview_id: Identifiant interne de l'entretien.
            candidate_name: Nom du candidat.
            recruiter_email: Email du recruteur.
            scheduled_at: Date et heure prévues.
            duration_minutes: Durée en minutes.
            interview_format: Le format demandé.
            phone_number: Numéro de téléphone pour l'entretien.

        Returns:
            MeetingInfo avec le numéro de téléphone et sans lien de réunion.
        """
        if scheduled_at.tzinfo is None:
            scheduled_at = scheduled_at.replace(tzinfo=timezone.utc)

        logger.info(
            "Entretien téléphonique %s — candidat=%s tel=%s (stub — Twilio non connecté)",
            interview_id,
            candidate_name,
            phone_number or "non précisé",
        )

        return MeetingInfo(
            meeting_id=f"phone-{interview_id}",
            meeting_link=None,
            meeting_provider="twilio",
            google_event_id="",
            scheduled_at=scheduled_at,
            duration_minutes=duration_minutes,
            organizer_email=recruiter_email,
            meeting_code=None,
            meeting_password=None,
            location=None,
            phone_number=phone_number,
        )
