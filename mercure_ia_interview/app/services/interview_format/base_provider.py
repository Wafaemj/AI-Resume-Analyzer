from abc import ABC, abstractmethod
from datetime import datetime

from app.schemas.create_interview_response import MeetingInfo


class BaseMeetingProvider(ABC):
    """Interface de base pour tous les fournisseurs de réunions.

    Chaque provider (Google Meet, Zoom, Teams, Twilio, InPerson) doit
    implémenter la méthode ``create_meeting``.

    Les kwargs permettent de passer des paramètres spécifiques au format :
    - ``location`` pour les entretiens en présentiel
    - ``phone_number`` pour les entretiens téléphoniques
    """

    @abstractmethod
    def create_meeting(
        self,
        interview_id: str,
        candidate_name: str,
        recruiter_email: str,
        scheduled_at: datetime,
        duration_minutes: int,
        interview_format: str,
        **kwargs,
    ) -> MeetingInfo:
        """Crée une réunion et retourne les informations associées.

        Args:
            interview_id: Identifiant interne de l'entretien.
            candidate_name: Nom du candidat.
            recruiter_email: Email du recruteur.
            scheduled_at: Date et heure prévues.
            duration_minutes: Durée en minutes.
            interview_format: Le format demandé (ex: 'video', 'phone', 'in_person').
            **kwargs: Paramètres spécifiques au provider (location, phone_number, etc.).

        Returns:
            MeetingInfo: Objet contenant les détails de la réunion.
        """
        pass

