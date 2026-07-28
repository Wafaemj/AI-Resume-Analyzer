"""
Repository d'accès aux données de scoring (PostgreSQL).

Implémente `AbstractScoringRepository` pour récupérer les candidats
depuis la base de données PostgreSQL.
"""

import uuid
from typing import Dict, Any

from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app.core.exceptions import CandidateNotFoundError, JobNotFoundError, DatabaseConnectionError
from app.repositories.scoring_repository import AbstractScoringRepository
from app.repositories.postgres_models import CandidateRecord, JobNeedRecord
from app.schemas.interview_request import CandidateShortlist, JobCriteria


class PostgresScoringRepository(AbstractScoringRepository):
    """Implémentation PostgreSQL du ScoringRepository.
    
    Récupère les informations des candidats et du poste depuis les
    tables 'candidate_records' et 'job_need_records'.
    Ne retourne jamais de modèle SQLAlchemy.
    """

    def __init__(self, db: Session):
        """Initialise le repository avec une session de base de données.
        
        Args:
            db: Session SQLAlchemy.
        """
        self.db = db

    def get_candidate(self, candidate_id: str) -> dict[str, Any]:
        """Récupère le candidat depuis PostgreSQL et retourne un dictionnaire."""
        try:
            try:
                candidate_uuid = uuid.UUID(candidate_id)
            except ValueError:
                raise CandidateNotFoundError(candidate_id=candidate_id)

            # 1. Récupération du candidat
            candidate_record = self.db.query(CandidateRecord).filter(
                CandidateRecord.candidate_id == candidate_uuid
            ).first()
            
            if not candidate_record:
                raise CandidateNotFoundError(candidate_id=candidate_id)

            # 2. Récupération du poste associé
            job_record = None
            if candidate_record.job_id:
                job_record = self.db.query(JobNeedRecord).filter(
                    JobNeedRecord.job_id == candidate_record.job_id
                ).first()

            if not job_record:
                raise JobNotFoundError(job_id=candidate_record.job_id or "UNKNOWN")

            # 3. Extraction depuis le JSON parsé
            parsed_json = candidate_record.parsed_json or {}
            
            # Mapping sécurisé
            city = parsed_json.get("city", "")
            if not city:
                city = "Non précisé"
            
            remote_possible = parsed_json.get("remote_possible", False)
            
            # Normalisation du niveau d'expérience (doit être en minuscules pour l'Enum)
            exp_level = (candidate_record.niveau_detecte or "junior").lower()
            if exp_level not in ["junior", "mid", "senior", "lead"]:
                exp_level = "junior"
                
            job_seniority = (job_record.experience_level or "junior").lower()
            if job_seniority not in ["junior", "mid", "senior", "lead"]:
                job_seniority = "junior"

            # 4. Construction du dictionnaire
            return {
                "candidate_name": candidate_record.sender_name or "Inconnu",
                "score_global": candidate_record.ai_score or 0.0,
                "experience_level": exp_level,
                "city": city,
                "job_title": job_record.title,
                "remote_possible": remote_possible,
                "job_criteria": {
                    "title": job_record.title,
                    "seniority": job_seniority,
                    "complexity": 3,  # Valeur par défaut si non disponible
                },
            }

        except (CandidateNotFoundError, JobNotFoundError):
            raise
        except SQLAlchemyError as e:
            raise DatabaseConnectionError(detail=str(e)) from e

    def get_full_candidate_context(self, candidate_id: str) -> dict[str, Any]:
        """Récupère toutes les données du candidat et du poste pour le LLM Groq."""
        try:
            try:
                candidate_uuid = uuid.UUID(candidate_id)
            except ValueError:
                raise CandidateNotFoundError(candidate_id=candidate_id)

            candidate_record = self.db.query(CandidateRecord).filter(
                CandidateRecord.candidate_id == candidate_uuid
            ).first()
            
            if not candidate_record:
                raise CandidateNotFoundError(candidate_id=candidate_id)

            job_record = None
            if candidate_record.job_id:
                job_record = self.db.query(JobNeedRecord).filter(
                    JobNeedRecord.job_id == candidate_record.job_id
                ).first()

            if not job_record:
                raise JobNotFoundError(job_id=candidate_record.job_id or "UNKNOWN")

            parsed_json = candidate_record.parsed_json or {}
            
            return {
                "candidate": {
                    "name": candidate_record.sender_name or "Inconnu",
                    "score_global": candidate_record.ai_score or 0.0,
                    "ats_score": candidate_record.ats_score or 0.0,
                    "experience_level": candidate_record.niveau_detecte or "junior",
                    "skills": parsed_json.get("competences", []),
                    "experiences": parsed_json.get("experience", []),
                    "education": parsed_json.get("formation", []),
                    "languages": parsed_json.get("langues", [])
                },
                "job": {
                    "title": job_record.title,
                    "seniority": job_record.experience_level or "junior"
                }
            }

        except (CandidateNotFoundError, JobNotFoundError):
            raise
        except SQLAlchemyError as e:
            raise DatabaseConnectionError(detail=str(e)) from e
