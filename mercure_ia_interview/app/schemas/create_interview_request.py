"""
Schéma Pydantic V2 pour la requête de création d'entretien — M3.3.

Ce module définit le payload attendu par ``POST /v1/create-interview``.
Il intègre :
- Lien candidat + poste (job_id obligatoire)
- Format d'entretien typé (video, phone, in_person)
- Fournisseur de réunion (google_meet, zoom, teams, twilio, none)
- Gestion explicite du consentement enregistrement
- Validations métier (format↔provider, date, consentement)
"""

from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, Field, model_validator


class CandidateCreate(BaseModel):
    """Informations du candidat pour la création de l'entretien."""
    candidate_id: str = Field(..., min_length=1, description="ID unique du candidat (Odoo)")
    candidate_name: str = Field(..., min_length=1, description="Nom complet du candidat")


class JobCreate(BaseModel):
    """Informations du poste lié à l'entretien."""
    job_id: str = Field(..., min_length=1, description="ID unique du poste (Odoo)")
    job_title: str = Field(..., min_length=1, description="Intitulé du poste")


class RecruiterCreate(BaseModel):
    """Informations du recruteur."""
    recruiter_id: str = Field(..., min_length=1, description="ID unique du recruteur")
    recruiter_name: str = Field(..., min_length=1, description="Nom complet du recruteur")
    recruiter_email: str = Field(..., min_length=1, description="Email professionnel du recruteur")


class PlanningCreate(BaseModel):
    """Informations de planification."""
    session_id: str = Field(..., min_length=1, description="ID de la session de planification")
    scheduled_at: datetime = Field(..., description="Date et heure prévues pour l'entretien (ISO 8601)")
    duration_minutes: int = Field(..., gt=0, le=480, description="Durée de l'entretien en minutes (1–480)")
    interview_format: str = Field(
        ...,
        description=(
            "Format de l'entretien. "
            "Valeurs acceptées : 'video', 'phone', 'in_person'. "
            "L'alias 'onsite' est accepté pour compatibilité."
        ),
    )
    provider: str = Field(
        default="none",
        description=(
            "Fournisseur de la réunion. "
            "Valeurs : 'google_meet', 'zoom', 'teams', 'twilio', 'none'. "
            "Par défaut 'none' (présentiel ou à déterminer)."
        ),
    )
    location: Optional[str] = Field(
        default=None,
        description=(
            "Adresse ou lieu de l'entretien. "
            "Obligatoire si le format est 'in_person'."
        ),
    )
    phone_number: Optional[str] = Field(
        default=None,
        description=(
            "Numéro de téléphone pour l'entretien. "
            "Obligatoire si le format est 'phone'."
        ),
    )


class RecordingCreate(BaseModel):
    """Informations d'enregistrement et de consentement.

    Le consentement ne doit jamais être considéré comme implicite.
    Si recording_enabled=True, candidate_consent DOIT être True.
    """
    recording_enabled: bool = Field(
        default=False,
        description="True si l'entretien sera enregistré (audio/vidéo).",
    )
    candidate_consent: bool = Field(
        default=False,
        description=(
            "True si le candidat a donné son consentement explicite "
            "pour l'enregistrement. Obligatoire si recording_enabled=True."
        ),
    )


class GuideCreate(BaseModel):
    """Informations du guide d'entretien généré."""
    guide_id: str = Field(..., min_length=1, description="ID unique du guide généré")
    total_questions: int = Field(..., ge=0, description="Nombre total de questions prévues")


class CreateInterviewRequest(BaseModel):
    """Modèle de requête pour la création officielle d'un entretien.

    Validations appliquées :
    - La date ne peut pas être dans le passé
    - Le format doit être reconnu (video, phone, in_person, onsite)
    - Le provider doit être compatible avec le format
    - Le consentement est obligatoire si l'enregistrement est activé
    - Le lieu est obligatoire pour les entretiens en présentiel
    - Le numéro de téléphone est obligatoire pour les entretiens téléphoniques
    """
    candidate: CandidateCreate
    job: JobCreate
    recruiter: RecruiterCreate
    planning: PlanningCreate
    recording: RecordingCreate = Field(
        default_factory=RecordingCreate,
        description="Informations d'enregistrement et de consentement.",
    )
    guide: GuideCreate

    @model_validator(mode="after")
    def validate_interview_business_rules(self) -> "CreateInterviewRequest":
        """Applique toutes les règles de validation métier."""
        from app.services.interview_rules import VALID_FORMAT_PROVIDERS

        fmt = self.planning.interview_format.lower()
        provider = self.planning.provider.lower()

        # 1. Format reconnu
        valid_formats = {"video", "phone", "in_person", "onsite"}
        if fmt not in valid_formats:
            raise ValueError(
                f"Format d'entretien '{fmt}' non reconnu. "
                f"Valeurs acceptées : {', '.join(sorted(valid_formats))}."
            )

        # 2. Provider reconnu
        valid_providers = {"google_meet", "zoom", "teams", "twilio", "none"}
        if provider not in valid_providers:
            raise ValueError(
                f"Fournisseur '{provider}' non reconnu. "
                f"Valeurs acceptées : {', '.join(sorted(valid_providers))}."
            )

        # 3. Compatibilité format ↔ provider
        allowed_providers = VALID_FORMAT_PROVIDERS.get(fmt, [])
        if provider != "none" and provider not in allowed_providers:
            raise ValueError(
                f"Le fournisseur '{provider}' est incompatible avec le format '{fmt}'. "
                f"Fournisseurs autorisés pour ce format : {', '.join(allowed_providers)}."
            )

        # 4. Date dans le passé
        now = datetime.now(timezone.utc)
        scheduled = self.planning.scheduled_at
        if scheduled.tzinfo is None:
            scheduled = scheduled.replace(tzinfo=timezone.utc)
        if scheduled < now:
            raise ValueError(
                f"La date de l'entretien '{scheduled.isoformat()}' est dans le passé. "
                "Veuillez choisir une date future."
            )

        # 5. Consentement obligatoire si enregistrement activé
        if self.recording.recording_enabled and not self.recording.candidate_consent:
            raise ValueError(
                "L'enregistrement est activé (recording_enabled=true) mais le "
                "consentement du candidat n'a pas été obtenu (candidate_consent=false). "
                "Le consentement explicite est obligatoire."
            )

        # 6. Lieu obligatoire pour présentiel
        if fmt in ("in_person", "onsite") and not self.planning.location:
            raise ValueError(
                "Le lieu de l'entretien (planning.location) est obligatoire "
                "pour un entretien en présentiel."
            )

        # 7. Numéro de téléphone obligatoire pour téléphonique
        if fmt == "phone" and not self.planning.phone_number:
            raise ValueError(
                "Le numéro de téléphone (planning.phone_number) est obligatoire "
                "pour un entretien téléphonique."
            )

        return self

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "candidate": {
                        "candidate_id": "candidat-123",
                        "candidate_name": "Jean Dupont"
                    },
                    "job": {
                        "job_id": "JOB-456",
                        "job_title": "Développeur Full Stack"
                    },
                    "recruiter": {
                        "recruiter_id": "rec-789",
                        "recruiter_name": "Alice RH",
                        "recruiter_email": "alice@mercure.com"
                    },
                    "planning": {
                        "session_id": "sess-001",
                        "scheduled_at": "2026-09-01T10:00:00Z",
                        "duration_minutes": 60,
                        "interview_format": "video",
                        "provider": "google_meet"
                    },
                    "recording": {
                        "recording_enabled": False,
                        "candidate_consent": False
                    },
                    "guide": {
                        "guide_id": "guide-001",
                        "total_questions": 15
                    }
                }
            ]
        }
    }
