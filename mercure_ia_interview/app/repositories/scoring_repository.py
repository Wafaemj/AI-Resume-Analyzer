"""
Repository d'accès aux données de scoring (Phase 1).

Ce module définit l'abstraction `AbstractScoringRepository` et son implémentation
en mémoire `InMemoryScoringRepository`. Il permet au service de planification
(InterviewPlanner) de récupérer les informations des candidats et des recruteurs
sans connaître la source de données réelle (ex: PostgreSQL).
"""

import abc
from datetime import datetime
from typing import Dict, Any

from app.services.interview_rules import ExperienceLevel


class AbstractScoringRepository(abc.ABC):
    """Interface abstraite pour l'accès aux données de scoring et de recrutement."""

    @abc.abstractmethod
    def get_candidate(self, candidate_id: str) -> dict[str, Any]:
        """Récupère les informations de scoring et de profil du candidat.

        Args:
            candidate_id: L'identifiant unique du candidat.

        Returns:
            Un dictionnaire contenant les données du candidat.
        """
        pass

    @abc.abstractmethod
    def get_full_candidate_context(self, candidate_id: str) -> dict[str, Any]:
        """Récupère les informations complètes du candidat et du poste.

        Principalement utilisé pour le générateur de guide d'entretien LLM.

        Args:
            candidate_id: L'identifiant unique du candidat.

        Returns:
            Un dictionnaire avec les données détaillées du candidat et de son offre.
        """
        pass




class InMemoryScoringRepository(AbstractScoringRepository):
    """Implémentation en mémoire du ScoringRepository.

    Simule une base de données (ex: PostgreSQL) contenant les résultats
    du module de scoring et les agendas des recruteurs.
    """

    def __init__(self):
        # Base de données simulée des candidats (résultat du module de scoring)
        self._candidates_db = {
            "cand-95": {
                "candidate_name": "Alice Dupont",
                "score_global": 95.0,
                "experience_level": ExperienceLevel.JUNIOR,
                "city": "Lyon",
                "job_title": "Data Engineer",
                "remote_possible": True,
                "job_criteria": {
                    "title": "Data Engineer",
                    "seniority": ExperienceLevel.JUNIOR,
                    "complexity": 2,
                },
            },
            "cand-72": {
                "candidate_name": "Bob Martin",
                "score_global": 72.0,
                "experience_level": ExperienceLevel.MID,
                "city": "Paris",
                "job_title": "Backend Developer",
                "remote_possible": False,
                "job_criteria": {
                    "title": "Backend Developer",
                    "seniority": ExperienceLevel.MID,
                    "complexity": 3,
                },
            },
            "cand-45": {
                "candidate_name": "Charlie Novice",
                "score_global": 45.0,
                "experience_level": ExperienceLevel.SENIOR,
                "city": "Paris",
                "job_title": "Architect",
                "remote_possible": False,
                "job_criteria": {
                    "title": "Architect",
                    "seniority": ExperienceLevel.SENIOR,
                    "complexity": 5,
                },
            },
        }



    def get_candidate(self, candidate_id: str) -> dict[str, Any]:
        """Récupère le candidat en mémoire ou lève une exception."""
        if candidate_id not in self._candidates_db:
            raise ValueError(f"Candidat {candidate_id} introuvable dans la base de données.")
        return self._candidates_db[candidate_id]

    def get_full_candidate_context(self, candidate_id: str) -> dict[str, Any]:
        """Retourne le candidat en mémoire formaté pour Groq."""
        if candidate_id not in self._candidates_db:
            raise ValueError(f"Candidat {candidate_id} introuvable dans la base de données.")
        
        c = self._candidates_db[candidate_id]
        return {
            "candidate": {
                "name": c["candidate_name"],
                "score_global": c["score_global"],
                "experience_level": c["experience_level"].value,
                "skills": ["Python", "Docker"], # Mock
                "experiences": ["Développeur"],
                "education": ["Ingénieur"],
                "languages": ["Français"]
            },
            "job": {
                "title": c["job_criteria"]["title"],
                "description": "Description de poste mockée.",
                "seniority": c["job_criteria"]["seniority"].value
            }
        }

