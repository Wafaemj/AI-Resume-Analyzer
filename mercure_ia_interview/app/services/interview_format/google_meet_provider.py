"""
Service d'intégration Google Calendar / Google Meet — Phase 2 Production.

Ce module contient ``GoogleMeetingService``, seul responsable de tous les appels
à l'API Google Calendar. Il crée un événement Calendar avec une conférence Meet
intégrée et retourne les informations de réunion réelles.

``InterviewCreationService`` ne contient aucune logique Google et appelle
uniquement ``google_meeting_service.create_meeting(...)``.

Architecture:
    InterviewCreationService
        └── GoogleMeetingService
                └── Google Calendar API v3 (googleapiclient)

Authentification:
    - OAuth2 via token.json (access_token + refresh_token).
    - Le refresh_token est utilisé automatiquement si l'access_token est expiré.
    - Chemin des credentials configuré via ``Settings.google_credentials_path``.

Gestion des erreurs:
    - GoogleAuthError      → credentials invalides / refresh échoué
    - GoogleQuotaError     → quota API dépassé (429 / 403 rateLimitExceeded)
    - GoogleMeetCreationError → événement créé sans conférence Meet
    - GoogleTimeoutError   → timeout réseau
    - GoogleCalendarError  → toute autre erreur Google API
"""

from __future__ import annotations

import logging
import socket
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google.auth.exceptions import TransportError

from app.core.config import Settings, get_settings
from app.core.exceptions import (
    GoogleAuthError,
    GoogleCalendarError,
    GoogleMeetCreationError,
    GoogleQuotaError,
    GoogleTimeoutError,
)
from app.schemas.create_interview_response import MeetingInfo

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)

# Scopes requis : lecture/écriture du calendrier
SCOPES = ["https://www.googleapis.com/auth/calendar"]


from app.services.interview_format.base_provider import BaseMeetingProvider


class GoogleMeetProvider(BaseMeetingProvider):
    """Service dédié à la création d'événements Google Calendar avec conférence Meet.

    Toute la logique d'authentification OAuth2 et d'appel à l'API Google est
    encapsulée ici. ``InterviewCreationService`` appelle uniquement
    ``create_meeting()`` sans connaître les détails d'implémentation.

    Attributes:
        settings: Configuration de l'application (chemins credentials, timeout…).

    Example:
        >>> service = GoogleMeetingService(settings=get_settings())
        >>> meeting = service.create_meeting(
        ...     interview_id="INT-2026-000001",
        ...     candidate_name="Jean Dupont",
        ...     recruiter_email="alice@mercure.com",
        ...     scheduled_at=datetime(2026, 8, 1, 10, 0),
        ...     duration_minutes=60,
        ...     interview_format="Video",
        ... )
        >>> print(meeting.meeting_link)
        'https://meet.google.com/abc-defg-hij'
    """

    def __init__(self, settings: Settings | None = None) -> None:
        """Initialise le service avec la configuration injectée.

        Args:
            settings: Configuration applicative. Si None, utilise le singleton.
        """
        self.settings: Settings = settings or get_settings()

    # ── Authentification ───────────────────────────────────────────────────────

    def _get_credentials(self) -> Credentials:
        """Charge et rafraîchit les credentials OAuth2 depuis token.json.

        Le refresh_token est utilisé automatiquement si l'access_token est expiré.
        Le token rafraîchi est réécrit dans token.json pour les appels suivants.

        Returns:
            Credentials Google valides et non expirés.

        Raises:
            GoogleAuthError: Si le token.json est absent, invalide ou si le
                refresh du token échoue (refresh_token révoqué ou expiré).
        """
        import json
        import os

        token_path = self.settings.google_token_path

        if not os.path.exists(token_path):
            raise GoogleAuthError(
                message=f"Fichier token.json introuvable à '{token_path}'. "
                        "Exécutez le flux OAuth2 pour générer ce fichier."
            )

        try:
            with open(token_path, "r", encoding="utf-8") as f:
                token_data = json.load(f)

            creds = Credentials(
                token=token_data.get("token"),
                refresh_token=token_data.get("refresh_token"),
                token_uri=token_data.get("token_uri", "https://oauth2.googleapis.com/token"),
                client_id=token_data.get("client_id"),
                client_secret=token_data.get("client_secret"),
                scopes=token_data.get("scopes", SCOPES),
            )
        except (json.JSONDecodeError, KeyError) as e:
            raise GoogleAuthError(
                message=f"Fichier token.json invalide ou corrompu : {e}",
                detail={"token_path": token_path},
            ) from e

        # Rafraîchissement automatique si expiré
        if not creds.valid:
            if creds.refresh_token:
                try:
                    logger.info("Access token expiré — rafraîchissement automatique via refresh_token.")
                    creds.refresh(Request())

                    # Réécriture du token rafraîchi
                    token_data.update({
                        "token": creds.token,
                        "expiry": creds.expiry.isoformat() if creds.expiry else None,
                    })
                    with open(token_path, "w", encoding="utf-8") as f:
                        json.dump(token_data, f, indent=2)
                    logger.info("Token rafraîchi et sauvegardé dans '%s'.", token_path)

                except TransportError as e:
                    raise GoogleAuthError(
                        message=f"Impossible de rafraîchir le token Google : {e}",
                    ) from e
                except Exception as e:
                    raise GoogleAuthError(
                        message=f"Échec du rafraîchissement OAuth2 : {e}",
                    ) from e
            else:
                raise GoogleAuthError(
                    message="Token expiré et aucun refresh_token disponible. "
                            "Ré-authentification requise."
                )

        return creds

    def _build_service(self):
        """Construit et retourne le client Google Calendar API v3.

        Returns:
            Resource Google Calendar API prête à l'emploi.

        Raises:
            GoogleAuthError: Si l'authentification échoue.
            GoogleCalendarError: Si la construction du client échoue.
        """
        try:
            creds = self._get_credentials()
            service = build("calendar", "v3", credentials=creds, cache_discovery=False)
            logger.debug("Client Google Calendar API v3 construit avec succès.")
            return service
        except GoogleAuthError:
            raise
        except Exception as e:
            raise GoogleCalendarError(
                message=f"Impossible de construire le client Google Calendar : {e}",
            ) from e

    # ── Création de réunion ────────────────────────────────────────────────────

    def _build_event_body(
        self,
        interview_id: str,
        candidate_name: str,
        recruiter_email: str,
        scheduled_at: datetime,
        duration_minutes: int,
        interview_format: str,
    ) -> dict:
        """Construit le corps de l'événement Google Calendar.

        Args:
            interview_id: Identifiant unique de l'entretien.
            candidate_name: Nom du candidat (pour le titre de l'événement).
            recruiter_email: Email du recruteur (ajouté comme attendee).
            scheduled_at: Date/heure de début de l'entretien.
            duration_minutes: Durée de l'entretien en minutes.
            interview_format: Format (Video, Présentiel…) pour la description.

        Returns:
            Dictionnaire conforme à l'API Google Calendar Events.
        """
        # Assurer que scheduled_at est timezone-aware (UTC si naïf)
        if scheduled_at.tzinfo is None:
            scheduled_at = scheduled_at.replace(tzinfo=timezone.utc)

        end_time = scheduled_at + timedelta(minutes=duration_minutes)

        event_body: dict = {
            "summary": f"Entretien RH — {candidate_name} [{interview_id}]",
            "description": (
                f"Entretien {interview_format} créé automatiquement par Mercure Pulse HR.\n"
                f"Candidat : {candidate_name}\n"
                f"ID entretien : {interview_id}"
            ),
            "start": {
                "dateTime": scheduled_at.isoformat(),
                "timeZone": "UTC",
            },
            "end": {
                "dateTime": end_time.isoformat(),
                "timeZone": "UTC",
            },
            "attendees": [
                {"email": recruiter_email, "responseStatus": "accepted"},
            ],
            # Demande explicite de création d'une conférence Meet
            "conferenceData": {
                "createRequest": {
                    "requestId": f"mercure-{interview_id}",
                    "conferenceSolutionKey": {"type": "hangoutsMeet"},
                }
            },
            "reminders": {
                "useDefault": False,
                "overrides": [
                    {"method": "email", "minutes": 60},
                    {"method": "popup", "minutes": 15},
                ],
            },
        }

        # Ajouter l'organisateur si configuré
        if self.settings.google_organizer_email:
            event_body["organizer"] = {"email": self.settings.google_organizer_email}

        return event_body

    def _extract_meet_info(self, event: dict, interview_id: str) -> tuple[str, str, str]:
        """Extrait les informations Google Meet depuis l'événement créé.

        Args:
            event: Réponse JSON de l'API Google Calendar après création de l'événement.
            interview_id: Identifiant de l'entretien (pour les logs/erreurs).

        Returns:
            Tuple (event_id, meet_link, meet_code).

        Raises:
            GoogleMeetCreationError: Si la conférence Meet n'est pas présente
                dans l'événement retourné par l'API.
        """
        event_id: str = event.get("id", "")

        # Tenter d'abord conferenceData.entryPoints (standard)
        conference_data = event.get("conferenceData", {})
        entry_points = conference_data.get("entryPoints", [])

        meet_link: str = ""
        for ep in entry_points:
            if ep.get("entryPointType") == "video":
                meet_link = ep.get("uri", "")
                break

        # Fallback sur hangoutLink (ancienne propriété Google)
        if not meet_link:
            meet_link = event.get("hangoutLink", "")

        if not meet_link:
            logger.error(
                "Événement Google Calendar créé (event_id=%s) mais sans lien Meet. "
                "Vérifiez les permissions Calendar et le scope OAuth.",
                event_id,
            )
            raise GoogleMeetCreationError(event_id=event_id)

        # Extraction du code Meet depuis le lien (ex: abc-defg-hij)
        meet_code = meet_link.rstrip("/").split("/")[-1]

        logger.info(
            "Conférence Meet extraite — event_id=%s meet_link=%s meet_code=%s",
            event_id,
            meet_link,
            meet_code,
        )
        return event_id, meet_link, meet_code

    def create_meeting(
        self,
        interview_id: str,
        candidate_name: str,
        recruiter_email: str,
        scheduled_at: datetime,
        duration_minutes: int,
        interview_format: str,
        location: str | None = None,
        phone_number: str | None = None,
        **kwargs,
    ) -> MeetingInfo:
        """Crée un événement Google Calendar avec une conférence Meet intégrée.

        C'est le seul point d'entrée public de ce service. Il est appelé par
        ``InterviewCreationService`` et retourne un ``MeetingInfo`` avec les
        vraies informations Google Meet.

        Args:
            interview_id: Identifiant unique de l'entretien (pour le titre/requestId).
            candidate_name: Nom du candidat affiché dans l'événement Calendar.
            recruiter_email: Email du recruteur, ajouté comme participant.
            scheduled_at: Date/heure de début de l'entretien.
            duration_minutes: Durée en minutes de l'entretien.
            interview_format: Format (Video, Présentiel…) pour la description.

        Returns:
            ``MeetingInfo`` contenant :
                - ``meeting_id`` : l'event_id Google Calendar
                - ``meeting_link`` : https://meet.google.com/xxx-yyyy-zzz
                - ``meeting_code`` : xxx-yyyy-zzz
                - ``meeting_type`` : interview_format
                - ``scheduled_at`` : date/heure de l'entretien
                - ``duration_minutes`` : durée en minutes

        Raises:
            GoogleAuthError: Credentials invalides ou refresh échoué.
            GoogleQuotaError: Quota API dépassé.
            GoogleMeetCreationError: Événement créé sans conférence Meet.
            GoogleTimeoutError: Timeout réseau.
            GoogleCalendarError: Toute autre erreur Google API.
        """
        logger.info(
            "Création d'un événement Google Meet — interview_id=%s candidate=%s format=%s",
            interview_id,
            candidate_name,
            interview_format,
        )

        try:
            service = self._build_service()
            event_body = self._build_event_body(
                interview_id=interview_id,
                candidate_name=candidate_name,
                recruiter_email=recruiter_email,
                scheduled_at=scheduled_at,
                duration_minutes=duration_minutes,
                interview_format=interview_format,
            )

            # Appel API — conferenceDataVersion=1 obligatoire pour générer le Meet
            event = (
                service.events()
                .insert(
                    calendarId=self.settings.google_calendar_id,
                    body=event_body,
                    conferenceDataVersion=1,
                    sendUpdates="all",  # Envoie les invitations par email
                )
                .execute()
            )

            event_id, meet_link, meet_code = self._extract_meet_info(event, interview_id)

            # Assurer timezone-aware pour scheduled_at stocké
            if scheduled_at.tzinfo is None:
                scheduled_at = scheduled_at.replace(tzinfo=timezone.utc)

            return MeetingInfo(
                meeting_id=event_id,
                meeting_link=meet_link,
                meeting_provider="google_meet",
                google_event_id=event_id,
                scheduled_at=scheduled_at,
                duration_minutes=duration_minutes,
                organizer_email=self.settings.google_organizer_email or recruiter_email,
                meeting_code=meet_code,
                meeting_password=None,  # Google Meet n'utilise pas de mot de passe
            )

        except (GoogleAuthError, GoogleMeetCreationError):
            raise
        except HttpError as e:
            status_code = e.resp.status if hasattr(e, "resp") else 0
            content = str(e)
            logger.error("Erreur HTTP Google Calendar API — status=%d : %s", status_code, content)

            if status_code in (401, 403) and "oauth" in content.lower():
                raise GoogleAuthError(
                    message=f"Erreur d'authentification Google Calendar : {content}",
                    detail={"http_status": status_code},
                ) from e

            if status_code == 429 or "rateLimitExceeded" in content or "userRateLimitExceeded" in content:
                raise GoogleQuotaError(
                    message=f"Quota Google Calendar dépassé : {content}",
                    detail={"http_status": status_code},
                ) from e

            raise GoogleCalendarError(
                message=f"Erreur API Google Calendar (HTTP {status_code}) : {content}",
                detail={"http_status": status_code, "interview_id": interview_id},
            ) from e

        except (socket.timeout, TimeoutError) as e:
            raise GoogleTimeoutError(
                timeout_seconds=self.settings.google_api_timeout,
                message=f"Timeout lors de l'appel Google Calendar API : {e}",
            ) from e

        except GoogleCalendarError:
            raise

        except Exception as e:
            logger.exception(
                "Erreur inattendue lors de la création Google Meet — interview_id=%s : %s",
                interview_id,
                e,
            )
            raise GoogleCalendarError(
                message=f"Erreur inattendue lors de la création Google Meet : {e}",
                detail={"interview_id": interview_id},
            ) from e
