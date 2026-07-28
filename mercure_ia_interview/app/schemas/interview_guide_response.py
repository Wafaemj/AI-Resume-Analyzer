from typing import List, Optional
from pydantic import BaseModel, Field

class BaseQuestion(BaseModel):
    """Classe de base pour une question d'entretien."""
    question: str = Field(..., description="La question à poser au candidat")
    evaluation_criteria: List[str] = Field(..., description="Critères pour évaluer la réponse")
    score: int = Field(0, description="Score sur 5 (par défaut 0, à remplir par le recruteur)")

class TechnicalQuestion(BaseQuestion):
    """Question technique spécifique."""
    objective: str = Field(..., description="Objectif de la question")
    level: str = Field(..., description="Niveau de difficulté (ex: Débutant, Intermédiaire, Avancé)")

class BehavioralQuestion(BaseQuestion):
    """Question comportementale (Méthode STAR)."""
    pass

class CaseStudy(BaseModel):
    """Mise en situation."""
    scenario: str = Field(..., description="Le scénario de mise en situation")
    question: str = Field(..., description="La question posée pour le scénario")
    expected_solution: str = Field(..., description="La solution globale attendue")
    evaluation_criteria: List[str] = Field(..., description="Critères d'évaluation")
    score: int = Field(0, description="Score sur 5")

class CVValidationQuestion(BaseModel):
    """Question de vérification du CV."""
    topic: str = Field(..., description="Sujet de vérification (expérience, tech, etc.)")
    question: str = Field(..., description="Question spécifique sur le CV")

class GuideSections(BaseModel):
    """Sections du guide d'entretien."""
    technical: List[TechnicalQuestion] = Field(default_factory=list, description="Questions techniques")
    behavioral: List[BehavioralQuestion] = Field(default_factory=list, description="Questions comportementales (STAR)")
    case_study: List[CaseStudy] = Field(default_factory=list, description="Mises en situation")
    cv_validation: List[CVValidationQuestion] = Field(default_factory=list, description="Questions de vérification du CV")

class InterviewGuideResponse(BaseModel):
    """Modèle de réponse pour la génération d'un guide d'entretien."""
    candidate_id: str = Field(..., description="ID du candidat")
    estimated_duration: str = Field(..., description="Durée estimée de l'entretien (ex: '60 minutes')")
    total_questions: int = Field(..., description="Nombre total de questions dans le guide")
    sections: GuideSections = Field(..., description="Les différentes sections de l'entretien")
