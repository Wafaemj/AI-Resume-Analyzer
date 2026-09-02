"""
Schémas Pydantic V2 pour l'analyse IA de l'entretien (M3.4).

Ce module définit les structures de données pour :
- La transcription (résultat de Whisper).
- Le scoring (résultat du LLM Llama-3).
- L'enregistrement complet persisté dans le repository.
"""

from datetime import datetime, timezone
from typing import List, Optional

from pydantic import BaseModel, Field


class TranscriptionData(BaseModel):
    """Contient le texte transcrit par Whisper."""
    text: str = Field(..., description="Le texte brut transcrit.")
    language: str = Field(default="fr", description="La langue détectée ou imposée (ex: 'fr').")
    duration_seconds: Optional[float] = Field(default=None, description="La durée de l'audio si disponible.")


class InterviewScore(BaseModel):
    """Résultat de l'analyse et du scoring généré par le LLM (Llama-3)."""
    score: float = Field(
        ..., 
        ge=0.0, 
        le=10.0, 
        description="La note globale sur 10 attribuée au candidat."
    )
    strengths: List[str] = Field(
        default_factory=list,
        description="Liste des points forts démontrés durant l'entretien."
    )
    weaknesses: List[str] = Field(
        default_factory=list,
        description="Liste des points d'amélioration ou lacunes."
    )
    recommendation: str = Field(
        ...,
        description="Recommandation générale (ex: 'Embaucher', 'Rejeter', 'Entretien supplémentaire')."
    )
    reasoning: str = Field(
        ...,
        description="Justification détaillée de la note et de la recommandation."
    )


class InterviewAnalysisRecord(BaseModel):
    """Enregistrement complet de l'analyse persisté en base de données."""
    interview_id: str = Field(
        ..., 
        description="L'identifiant unique de l'entretien (ex: INT-2026-000001)."
    )
    transcription: TranscriptionData = Field(
        ..., 
        description="Les données de transcription."
    )
    analysis: InterviewScore = Field(
        ..., 
        description="Le résultat du scoring LLM."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Date et heure de création de l'analyse."
    )
