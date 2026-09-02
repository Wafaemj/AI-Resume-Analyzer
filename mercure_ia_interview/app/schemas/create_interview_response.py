"""
Schéma Pydantic V2 pour la réponse de création d'entretien — M3.3.

Ce module définit la réponse structurée retournée par ``POST /v1/create-interview``.
La réponse est conçue pour être directement consommable par Odoo avec des champs
structurés (pas de texte libre à parser).

Champs clés pour Odoo :
- interview_id, candidate_id, job_id
- interview_format, provider
- scheduled_at, duration_minutes
- status
- meeting_link (vidéo), location (présentiel), phone_number (téléphone)
- recording_enabled, candidate_consent
"""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.create_interview_request import (
    CandidateCreate,
    JobCreate,
    RecruiterCreate,
    GuideCreate,
)


class InterviewStatus(str, Enum):
    """Statuts du cycle de vie d'un entretien.

    Values:
        PLANNED: Entretien planifié (statut initial à la création).
        CONFIRMED: Entretien confirmé par le candidat et/ou le recruteur.
        COMPLETED: Entretien réalisé.
        CANCELLED: Entretien annulé.
        RESCHEDULED: Entretien replanifié à une nouvelle date.
    """
    PLANNED = "planned"
    CONFIRMED = "confirmed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    RESCHEDULED = "rescheduled"


class MeetingInfo(BaseModel):
    """Informations sur la réunion / modalité de l'entretien.

    Ce modèle couvre les 3 formats d'entretien :
    - Video : meeting_link + meeting_id + meeting_code
    - Phone : phone_number
    - In-person : location
    """
    meeting_id: str = Field(
        default="",
        description="ID de la réunion généré par le fournisseur (Google Calendar event_id, Zoom meeting_id, etc.)",
    )
    meeting_link: Optional[str] = Field(
        default=None,
        description="Lien de connexion à la réunion (URL Google Meet, Zoom, Teams). Null pour téléphone/présentiel.",
    )
    meeting_provider: str = Field(
        default="none",
        description="Fournisseur du meeting : google_meet, zoom, teams, twilio, none.",
    )
    google_event_id: str = Field(
        default="",
        description="ID de l'événement Google Calendar (si applicable).",
    )
    scheduled_at: datetime = Field(
        ...,
        description="Date et heure de l'entretien (ISO 8601).",
    )
    duration_minutes: int = Field(
        ...,
        description="Durée en minutes.",
    )
    organizer_email: str = Field(
        default="",
        description="Email de l'organisateur.",
    )
    meeting_code: Optional[str] = Field(
        default=None,
        description="Code d'accès au meeting (ex: abc-defg-hij pour Google Meet).",
    )
    meeting_password: Optional[str] = Field(
        default=None,
        description="Mot de passe du meeting (Zoom uniquement, null pour Meet/Teams).",
    )
    location: Optional[str] = Field(
        default=None,
        description="Adresse physique pour un entretien en présentiel. Null pour vidéo/téléphone.",
    )
    phone_number: Optional[str] = Field(
        default=None,
        description="Numéro de téléphone pour un entretien téléphonique. Null pour vidéo/présentiel.",
    )


class RecordingInfo(BaseModel):
    """Informations d'enregistrement et de consentement dans la réponse."""
    recording_enabled: bool = Field(
        default=False,
        description="True si l'entretien sera enregistré.",
    )
    candidate_consent: bool = Field(
        default=False,
        description="True si le candidat a donné son consentement explicite.",
    )
    consent_status: str = Field(
        default="not_required",
        description=(
            "Statut du consentement : "
            "'not_required' (enregistrement désactivé), "
            "'obtained' (consentement obtenu), "
            "'pending' (en attente — cas Twilio vocal)."
        ),
    )


class CreateInterviewResponse(BaseModel):
    """Réponse structurée retournant l'entretien officiellement créé.

    Tous les champs sont structurés pour permettre à Odoo de consommer
    la réponse sans parser du texte libre.
    """
    interview_id: str = Field(
        ...,
        description="ID unique généré pour cet entretien (format INT-YYYY-NNNNNN).",
    )
    candidate: CandidateCreate = Field(
        ...,
        description="Informations du candidat.",
    )
    job: JobCreate = Field(
        ...,
        description="Informations du poste lié.",
    )
    recruiter: RecruiterCreate = Field(
        ...,
        description="Informations du recruteur.",
    )
    interview_format: str = Field(
        ...,
        description="Format de l'entretien : video, phone, in_person.",
    )
    provider: str = Field(
        ...,
        description="Fournisseur utilisé : google_meet, zoom, teams, twilio, none.",
    )
    meeting: MeetingInfo = Field(
        ...,
        description="Détails de la réunion (lien, lieu, numéro selon le format).",
    )
    recording: RecordingInfo = Field(
        default_factory=RecordingInfo,
        description="Informations d'enregistrement et consentement.",
    )
    guide: GuideCreate = Field(
        ...,
        description="Référence au guide d'entretien.",
    )
    status: InterviewStatus = Field(
        default=InterviewStatus.PLANNED,
        description="Statut du cycle de vie : planned, confirmed, completed, cancelled, rescheduled.",
    )
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Date de création du record (UTC).",
    )
    version: str = Field(
        default="2.0",
        description="Version du schéma de réponse.",
    )
