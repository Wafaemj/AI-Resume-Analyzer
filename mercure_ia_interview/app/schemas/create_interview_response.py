from typing import Optional
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field
from app.schemas.create_interview_request import CandidateCreate, RecruiterCreate, GuideCreate

class InterviewStatus(str, Enum):
    """Statuts possibles d'un entretien."""
    SCHEDULED = "scheduled"
    CONFIRMED = "confirmed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    RESCHEDULED = "rescheduled"

class MeetingInfo(BaseModel):
    """Informations sur la réunion."""
    meeting_id: str = Field(..., description="ID de la réunion (généré par le fournisseur)")
    meeting_link: str = Field(..., description="Lien de connexion à la réunion (ex: URL Google Meet)")
    meeting_provider: str = Field(default="google_meet", description="Fournisseur du lien (ex: google_meet, zoom, teams, etc.)")
    google_event_id: str = Field(default="", description="L'ID de l'événement Google Calendar (si applicable)")
    scheduled_at: datetime = Field(..., description="Date et heure de la réunion")
    duration_minutes: int = Field(..., description="Durée en minutes")
    organizer_email: str = Field(..., description="Email de l'organisateur")
    meeting_code: Optional[str] = Field(None, description="Code d'accès au meeting")
    meeting_password: Optional[str] = Field(None, description="Mot de passe du meeting")

class CreateInterviewResponse(BaseModel):
    """Réponse structurée retournant l'entretien officiellement créé."""
    interview_id: str = Field(..., description="ID unique généré pour cet entretien (ex: INT-2026-000001)")
    candidate: CandidateCreate
    recruiter: RecruiterCreate
    meeting: MeetingInfo
    guide: GuideCreate
    status: InterviewStatus = Field(default=InterviewStatus.SCHEDULED, description="Statut de l'entretien")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Date de création du record")
    version: str = Field(default="1.0", description="Version du schéma")
