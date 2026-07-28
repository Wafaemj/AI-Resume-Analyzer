"""
Schémas Pydantic V2 pour la réponse de génération du guide d'entretien.
"""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class InterviewQuestion(BaseModel):
    """Modèle représentant une question d'entretien individuelle."""
    
    model_config = ConfigDict(frozen=True)
    
    question: Annotated[str, Field(description="Texte de la question à poser.")]
    objective: Annotated[str, Field(description="L'objectif de cette question (ce qu'elle évalue).")]
    difficulty_level: Annotated[int, Field(ge=1, le=5, description="Niveau de difficulté attendu (1-5).")]
    estimated_minutes: Annotated[int, Field(ge=1, le=15, description="Temps estimé pour cette question en minutes.")]


class ScoringCriteria(BaseModel):
    """Grille d'évaluation pour la notation."""
    
    model_config = ConfigDict(frozen=True)
    
    skill_name: Annotated[str, Field(description="Nom de la compétence évaluée.")]
    criteria_0: Annotated[str, Field(description="Description d'un score de 0.")]
    criteria_3: Annotated[str, Field(description="Description d'un score de 3 (moyen).")]
    criteria_5: Annotated[str, Field(description="Description d'un score de 5 (excellent).")]


class InterviewGuideResponse(BaseModel):
    """Guide d'entretien complet retourné par le LLM et renvoyé à l'utilisateur."""
    
    model_config = ConfigDict(frozen=True)
    
    technical_questions: Annotated[
        list[InterviewQuestion],
        Field(description="Questions techniques adaptées au profil et au poste.")
    ]
    behavioral_questions: Annotated[
        list[InterviewQuestion],
        Field(description="Questions comportementales (méthode STAR) ciblant les lacunes.")
    ]
    situational_questions: Annotated[
        list[InterviewQuestion],
        Field(description="Mises en situation pratiques.")
    ]
    cv_control_questions: Annotated[
        list[InterviewQuestion],
        Field(description="Questions de vérification d'éléments spécifiques du CV.")
    ]
    scoring_grid: Annotated[
        list[ScoringCriteria],
        Field(description="Critères d'évaluation suggérés sur une échelle de 0 à 5.")
    ]
    total_estimated_minutes: Annotated[
        int,
        Field(description="Temps total estimé pour l'ensemble des questions.")
    ]
