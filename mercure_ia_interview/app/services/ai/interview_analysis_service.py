"""
Service Orchestrateur d'Analyse IA d'Entretiens — M3.4.

Coordonne :
1. Le téléchargement local de l'audio.
2. La transcription (Whisper).
3. L'évaluation (Llama-3).
4. La persistance (Repository).
"""

import os
import logging
from typing import Optional

from app.services.ai.transcription_service import TranscriptionService
from app.services.ai.scoring_service import ScoringService
from app.repositories.analysis_repository import AbstractAnalysisRepository
from app.repositories.interview_repository import AbstractInterviewRepository
from app.schemas.interview_analysis import InterviewAnalysisRecord

logger = logging.getLogger(__name__)


class InterviewAnalysisService:
    """Orchestrateur asynchrone de l'analyse d'entretien."""

    def __init__(
        self,
        transcription_service: TranscriptionService,
        scoring_service: ScoringService,
        analysis_repository: AbstractAnalysisRepository,
        interview_repository: AbstractInterviewRepository
    ):
        self.transcription_service = transcription_service
        self.scoring_service = scoring_service
        self.analysis_repository = analysis_repository
        self.interview_repository = interview_repository

    def process_and_score_interview(self, interview_id: str, audio_file_path: str) -> Optional[InterviewAnalysisRecord]:
        """Traite le fichier audio et sauvegarde l'analyse.

        Cette méthode est conçue pour être appelée en tâche de fond (BackgroundTasks).
        Elle inclut la suppression systématique du fichier audio temporaire.

        Args:
            interview_id: L'identifiant de l'entretien.
            audio_file_path: Le chemin local vers le fichier audio téléchargé.

        Returns:
            Le record persisté, ou None en cas d'erreur.
        """
        logger.info(f"Démarrage du workflow d'analyse IA pour l'entretien {interview_id}")

        try:
            # 1. Récupération du contexte de l'entretien
            interview = self.interview_repository.get_by_id(interview_id)
            if not interview:
                logger.error(f"Entretien {interview_id} introuvable dans le repository. Abandon.")
                return None
            
            candidate_name = interview.candidate.candidate_name
            job_title = interview.job.job_title

            # 2. Transcription (Whisper)
            transcription = self.transcription_service.transcribe_audio(audio_file_path)

            # 3. Scoring (Llama-3)
            score = self.scoring_service.evaluate_interview(
                transcription_text=transcription.text,
                job_title=job_title,
                candidate_name=candidate_name
            )

            # 4. Construction de l'enregistrement
            record = InterviewAnalysisRecord(
                interview_id=interview_id,
                transcription=transcription,
                analysis=score
            )

            # 5. Persistance
            saved_record = self.analysis_repository.save(record)
            logger.info(f"Analyse terminée avec succès et persistée pour l'entretien {interview_id}")
            
            return saved_record

        except Exception as e:
            logger.error(f"Erreur critique lors de l'analyse de l'entretien {interview_id} : {e}")
            return None

        finally:
            # Nettoyage GARANTI du fichier audio temporaire local
            if os.path.exists(audio_file_path):
                try:
                    os.remove(audio_file_path)
                    logger.debug(f"Fichier temporaire supprimé : {audio_file_path}")
                except Exception as cleanup_error:
                    logger.error(f"Impossible de supprimer le fichier temporaire {audio_file_path} : {cleanup_error}")
