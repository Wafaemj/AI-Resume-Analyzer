"""
Service d'évaluation des entretiens via LLM (Groq Llama-3) — M3.4.

Ce module encapsule l'appel à l'API Groq pour évaluer la transcription d'un entretien.
Il force l'utilisation du format JSON pour garantir que la sortie correspond
au schéma Pydantic `InterviewScore`.
"""

import json
import logging
import os
from groq import Groq
from pydantic import ValidationError

from app.schemas.interview_analysis import InterviewScore
from app.core.exceptions import MercureInterviewBaseException

logger = logging.getLogger(__name__)


class ScoringError(MercureInterviewBaseException):
    """Exception levée en cas d'erreur lors du scoring LLM."""
    status_code = 502
    default_message = "Erreur lors de l'analyse et du scoring de l'entretien."


class ScoringService:
    """Service gérant l'évaluation de l'entretien avec Llama-3."""

    def __init__(self, groq_client: Groq | None = None, model: str = "openai/gpt-oss-20b"):
        """Initialise le service.
        
        Args:
            groq_client: Optionnel, client Groq injecté (pour les tests).
            model: Le modèle à utiliser (défaut 'openai/gpt-oss-20b').
        """
        self.groq_client = groq_client or Groq(api_key=os.getenv("GROQ_API_KEY"))
        self.model = model

    def evaluate_interview(
        self, 
        transcription_text: str, 
        job_title: str, 
        candidate_name: str
    ) -> InterviewScore:
        """Analyse la transcription et retourne un score structuré.

        Args:
            transcription_text: Le texte transcrit par Whisper.
            job_title: Le titre du poste.
            candidate_name: Le nom du candidat.

        Returns:
            InterviewScore validé via Pydantic.

        Raises:
            ScoringError: Si l'API échoue ou si le JSON retourné est invalide.
        """
        logger.info(f"Début du scoring IA pour le candidat {candidate_name} (Poste: {job_title})")

        system_prompt = (
            "Tu es un expert en recrutement (Talent Acquisition Specialist). "
            "Ton rôle est d'analyser la transcription d'un entretien et de l'évaluer de manière objective. "
            "Tu dois retourner EXCLUSIVEMENT un objet JSON avec la structure suivante : "
            '{"score": float (0-10), "strengths": ["point fort 1"], "weaknesses": ["point faible 1"], '
            '"recommendation": "Embaucher" | "Rejeter" | "À revoir", "reasoning": "Justification détaillée"}'
        )

        user_prompt = (
            f"Évalue l'entretien suivant pour le candidat {candidate_name} au poste de '{job_title}'.\n\n"
            f"Transcription de l'entretien :\n"
            f"\"\"\"{transcription_text}\"\"\"\n\n"
            "Analyse ses réponses, sa communication, et ses compétences déduites, puis fournis ton évaluation JSON."
        )

        try:
            chat_completion = self.groq_client.chat.completions.create(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                model=self.model,
                temperature=0.2, # Température basse pour être factuel et consistent
                max_tokens=4000
            )
            
            result_json_str = chat_completion.choices[0].message.content or "{}"
            result_json_str = result_json_str.strip()
            if result_json_str.startswith("```json"):
                result_json_str = result_json_str[7:]
            if result_json_str.startswith("```"):
                result_json_str = result_json_str[3:]
            if result_json_str.endswith("```"):
                result_json_str = result_json_str[:-3]
            result_json_str = result_json_str.strip()

            logger.debug(f"Réponse brute LLM : {result_json_str}")
            
            result_dict = json.loads(result_json_str)
            
            # Validation Pydantic
            score = InterviewScore(**result_dict)
            logger.info(f"Scoring réussi (Score: {score.score}/10, Recommandation: {score.recommendation})")
            
            return score

        except json.JSONDecodeError as e:
            logger.error(f"Le LLM n'a pas retourné un JSON valide : {e}")
            raise ScoringError(message="Le modèle n'a pas produit un format JSON valide.")
        
        except ValidationError as e:
            logger.error(f"Le JSON retourné ne respecte pas le schéma InterviewScore : {e}")
            raise ScoringError(message="La structure de la réponse IA est incorrecte.")
            
        except Exception as e:
            logger.error(f"Erreur API Groq lors du scoring : {e}")
            raise ScoringError(message=f"Échec de l'analyse LLM: {str(e)}")
