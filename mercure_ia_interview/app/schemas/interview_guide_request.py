from typing import List, Optional
from pydantic import BaseModel, Field

class CandidateInfo(BaseModel):
    """
    Modèle représentant les informations du candidat pour la génération du guide d'entretien.
    """
    candidate_id: str = Field(..., description="Identifiant unique du candidat")
    candidate_name: str = Field(..., description="Nom complet du candidat")
    score_global: Optional[float] = Field(None, description="Score global (ATS + IA)")
    overall_score: Optional[float] = Field(None, description="Score global brut")
    ats_score: Optional[float] = Field(None, description="Score ATS")
    ai_score: Optional[float] = Field(None, description="Score IA de pertinence")
    job_title: Optional[str] = Field(None, description="Titre du poste actuel ou cible du candidat")
    experience_level: Optional[str] = Field(None, description="Niveau d'expérience (Junior, Senior, etc.)")
    experiences: List[str] = Field(default_factory=list, description="Liste des expériences professionnelles")
    education: List[str] = Field(default_factory=list, description="Parcours académique")
    skills: List[str] = Field(default_factory=list, description="Compétences déclarées ou extraites")
    certifications: List[str] = Field(default_factory=list, description="Certifications obtenues")
    languages: List[str] = Field(default_factory=list, description="Langues maîtrisées")
    parsed_cv_summary: Optional[str] = Field(None, description="Résumé textuel du CV parsé")

class JobInfo(BaseModel):
    """
    Modèle représentant les informations du poste pour la génération du guide d'entretien.
    """
    title: str = Field(..., description="Titre du poste à pourvoir")
    description: str = Field(..., description="Description complète du poste")
    required_skills: List[str] = Field(default_factory=list, description="Compétences obligatoires")
    preferred_skills: List[str] = Field(default_factory=list, description="Compétences souhaitées (bonus)")
    seniority: Optional[str] = Field(None, description="Niveau de séniorité attendu")
    responsibilities: List[str] = Field(default_factory=list, description="Responsabilités principales du poste")

class InterviewGuideRequest(BaseModel):
    """
    Modèle de requête pour la génération d'un guide d'entretien.
    """
    candidate: CandidateInfo = Field(..., description="Informations détaillées du candidat")
    job: JobInfo = Field(..., description="Informations détaillées du poste")

    model_config = {
        "json_schema_extra": {
            "example": {
                "candidate": {
                    "candidate_id": "candidat-123",
                    "candidate_name": "Jean Dupont",
                    "score_global": 85.5,
                    "overall_score": 88.0,
                    "ats_score": 90.0,
                    "ai_score": 82.0,
                    "job_title": "Développeur Python",
                    "experience_level": "Intermédiaire",
                    "experiences": [
                        "2 ans chez TechCorp en tant que développeur Python/FastAPI"
                    ],
                    "education": [
                        "Master en Ingénierie Logicielle"
                    ],
                    "skills": [
                        "Python",
                        "FastAPI",
                        "SQL"
                    ],
                    "certifications": [],
                    "languages": [
                        "Français",
                        "Anglais"
                    ],
                    "parsed_cv_summary": "Développeur backend solide."
                },
                "job": {
                    "title": "Ingénieur Backend Python",
                    "description": "Nous cherchons un dev backend pour construire des APIs performantes.",
                    "required_skills": [
                        "Python",
                        "FastAPI"
                    ],
                    "preferred_skills": [
                        "Docker"
                    ],
                    "seniority": "Intermédiaire",
                    "responsibilities": [
                        "Concevoir et développer des API REST"
                    ]
                }
            }
        }
    }
