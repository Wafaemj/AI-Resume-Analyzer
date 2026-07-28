from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field

class CandidateCreate(BaseModel):
    """Informations du candidat pour la création de l'entretien."""
    candidate_id: str = Field(..., description="ID unique du candidat")
    candidate_name: str = Field(..., description="Nom du candidat")

class RecruiterCreate(BaseModel):
    """Informations du recruteur."""
    recruiter_id: str = Field(..., description="ID unique du recruteur")
    recruiter_name: str = Field(..., description="Nom complet du recruteur")
    recruiter_email: str = Field(..., description="Email professionnel du recruteur")

class PlanningCreate(BaseModel):
    """Informations de planification."""
    session_id: str = Field(..., description="ID de la session de planification")
    scheduled_at: datetime = Field(..., description="Date et heure prévues pour l'entretien")
    duration_minutes: int = Field(..., gt=0, description="Durée de l'entretien en minutes")
    interview_format: str = Field(..., description="Format de l'entretien (ex: Video, Présentiel)")

class GuideCreate(BaseModel):
    """Informations du guide d'entretien généré."""
    guide_id: str = Field(..., description="ID unique du guide généré")
    total_questions: int = Field(..., ge=0, description="Nombre total de questions prévues")

class CreateInterviewRequest(BaseModel):
    """Modèle de requête pour la création officielle d'un entretien."""
    candidate: CandidateCreate
    recruiter: RecruiterCreate
    planning: PlanningCreate
    guide: GuideCreate

    model_config = {
        "json_schema_extra": {
            "example": {
                "candidate": {
                    "candidate_id": "candidat-123",
                    "candidate_name": "Jean Dupont"
                },
                "recruiter": {
                    "recruiter_id": "rec-456",
                    "recruiter_name": "Alice RH",
                    "recruiter_email": "alice@mercure.com"
                },
                "planning": {
                    "session_id": "sess-789",
                    "scheduled_at": "2026-08-01T10:00:00Z",
                    "duration_minutes": 60,
                    "interview_format": "Video"
                },
                "guide": {
                    "guide_id": "guide-001",
                    "total_questions": 15
                }
            }
        }
    }
