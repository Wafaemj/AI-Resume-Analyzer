"""
Service de transcription audio via Whisper (Groq) — M3.4.

Ce module encapsule l'appel à l'API Groq pour utiliser le modèle `whisper-large-v3`.
Il est conçu pour être appelé de manière asynchrone par l'orchestrateur.
"""

import logging
import os
from groq import Groq

from app.schemas.interview_analysis import TranscriptionData
from app.core.exceptions import MercureInterviewBaseException

logger = logging.getLogger(__name__)


class TranscriptionError(MercureInterviewBaseException):
    """Exception levée en cas d'erreur lors de la transcription."""
    status_code = 502
    default_message = "Erreur lors de la transcription audio."


class TranscriptionService:
    """Service gérant la transcription audio avec Whisper."""

    def __init__(self, groq_client: Groq | None = None):
        """Initialise le service.
        
        Args:
            groq_client: Optionnel, client Groq injecté (pour les tests).
                         Sinon, crée un nouveau client avec GROQ_API_KEY.
        """
        self.groq_client = groq_client or Groq(api_key=os.getenv("GROQ_API_KEY"))

    def transcribe_audio(self, audio_file_path: str, language: str = "fr") -> TranscriptionData:
        """Transcrit un fichier audio via Whisper.

        Args:
            audio_file_path: Le chemin absolu ou relatif vers le fichier audio (mp3, wav, etc.).
            language: Code de langue attendue (défaut 'fr').

        Returns:
            TranscriptionData contenant le texte transcrit.

        Raises:
            FileNotFoundError: Si le fichier audio n'existe pas.
            TranscriptionError: En cas d'échec de l'API Groq.
        """
        logger.info(f"Début de la transcription Whisper pour le fichier : {audio_file_path}")

        if not os.path.exists(audio_file_path):
            logger.error(f"Fichier audio introuvable : {audio_file_path}")
            raise FileNotFoundError(f"Le fichier {audio_file_path} n'existe pas.")

        try:
            with open(audio_file_path, "rb") as file:
                # Groq attend un tuple (filename, file_content)
                transcription_response = self.groq_client.audio.transcriptions.create(
                    file=(os.path.basename(audio_file_path), file.read()),
                    model="whisper-large-v3",
                    response_format="json",
                    language=language
                )
            
            transcription_text = transcription_response.text
            logger.info(f"Transcription réussie (longueur: {len(transcription_text)} caractères).")

            return TranscriptionData(
                text=transcription_text,
                language=language
            )

        except Exception as e:
            logger.error(f"Erreur API Groq lors de la transcription : {e}")
            raise TranscriptionError(message=f"Échec de la transcription Whisper: {str(e)}")
