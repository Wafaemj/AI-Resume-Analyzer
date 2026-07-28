"""
Service de génération intelligente de guides d'entretien avec Groq LLM.
"""

import json
import logging
from typing import Any

from groq import Groq, APIError, GroqError

from app.core.config import settings
from app.schemas.guide_response import InterviewGuideResponse
from app.core.exceptions import DatabaseConnectionError

logger = logging.getLogger(__name__)


class InterviewGuideGenerator:
    """Service générant un guide d'entretien via le LLM Groq."""

    def __init__(self, api_key: str | None = None):
        """Initialise le client Groq.
        
        Args:
            api_key: Clé API Groq. Si non fournie, utilise settings.groq_api_key.
        """
        self.api_key = api_key or settings.groq_api_key
        if not self.api_key:
            logger.warning("GROQ_API_KEY non configurée. La génération de guide échouera.")
            self.client = None
        else:
            self.client = Groq(api_key=self.api_key)

        self.model_name = "llama-3.3-70b-versatile"

    def generate_guide(
        self, candidate_context: dict[str, Any], duration: int
    ) -> dict[str, Any]:
        """Génère un guide d'entretien structuré pour un candidat.
        
        Args:
            candidate_context: Données du candidat et du poste (depuis PostgresScoringRepository).
            duration: Durée de l'entretien (30, 45, 60 minutes).
            
        Returns:
            Un dictionnaire Python représentant l'InterviewGuideResponse validé.
            
        Raises:
            ValueError: Si le JSON retourné par Groq est invalide.
            RuntimeError: Si le client Groq n'est pas initialisé ou en cas de Timeout/Erreur réseau.
        """
        if not self.client:
            raise RuntimeError("Le client Groq n'est pas initialisé (clé API manquante).")

        prompt = self._build_prompt(candidate_context, duration)

        try:
            # Appel à l'API Groq en demandant explicitement du JSON
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Tu es un Expert RH spécialisé en recrutement technique. "
                            "Ta mission est de générer un guide d'entretien sur-mesure au format JSON strict. "
                            "Ne réponds QUE par un objet JSON valide, sans bloc de code markdown (pas de ```json), "
                            "sans aucun texte avant ou après."
                        )
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.3,
                max_tokens=2048,
                response_format={"type": "json_object"},
            )

            response_content = response.choices[0].message.content
            if not response_content:
                raise ValueError("La réponse du LLM est vide.")

            # Parser le JSON brut
            raw_json = json.loads(response_content)
            
            # Valider avec Pydantic V2 pour garantir la structure exacte
            validated_response = InterviewGuideResponse.model_validate(raw_json)
            
            return validated_response.model_dump()

        except json.JSONDecodeError as e:
            logger.error(f"Le LLM a retourné un JSON invalide: {e}")
            raise ValueError("Le LLM a généré un JSON malformé.") from e
        except APIError as e:
            logger.error(f"Erreur API Groq: {e}")
            raise RuntimeError("Erreur lors de la communication avec l'API Groq (timeout ou erreur réseau).") from e
        except GroqError as e:
            logger.error(f"Erreur Groq: {e}")
            raise RuntimeError(f"Erreur interne Groq: {e}") from e
        except Exception as e:
            logger.error(f"Erreur de validation Pydantic ou inattendue: {e}")
            raise ValueError(f"La structure du JSON généré par le LLM est invalide: {e}") from e

    def _build_prompt(self, context: dict[str, Any], duration: int) -> str:
        """Construit le prompt pour le LLM en injectant le contexte."""
        c = context["candidate"]
        j = context["job"]

        return f"""
        Génère un guide d'entretien de {duration} minutes pour le candidat "{c['name']}".
        
        CONTEXTE DU POSTE:
        - Titre: {j['title']}
        - Niveau recherché: {j['seniority']}

        PROFIL DU CANDIDAT:
        - Niveau détecté: {c['experience_level']}
        - Score IA global: {c['score_global']}%
        - Compétences déclarées: {c['skills']}
        - Formations: {c['education']}

        INSTRUCTIONS STRICTES:
        Le total de 'estimated_minutes' de toutes les questions doit être proche de {duration} minutes.
        CHAQUE question dans TOUTES les sections DOIT obligatoirement contenir ces 4 champs exactement:
        - "question": texte de la question
        - "objective": ce que la question evalue
        - "difficulty_level": entier entre 1 et 5 (OBLIGATOIRE dans toutes les sections)
        - "estimated_minutes": entier entre 1 et 15
        
        Le format de réponse DOIT ETRE un objet JSON valide correspondant EXACTEMENT à cette structure:
        {{
            "technical_questions": [
                {{
                    "question": "Expliquez votre experience avec React.",
                    "objective": "Evaluer la maitrise de React",
                    "difficulty_level": 3,
                    "estimated_minutes": 5
                }}
            ],
            "behavioral_questions": [
                {{
                    "question": "Decrivez une situation difficile en equipe.",
                    "objective": "Evaluer la gestion de conflits",
                    "difficulty_level": 2,
                    "estimated_minutes": 5
                }}
            ],
            "situational_questions": [
                {{
                    "question": "Si un client signale un bug critique en production, que faites-vous ?",
                    "objective": "Evaluer la gestion de crise",
                    "difficulty_level": 3,
                    "estimated_minutes": 5
                }}
            ],
            "cv_control_questions": [
                {{
                    "question": "Votre CV mentionne X, pouvez-vous detailler ?",
                    "objective": "Verifier la veracite du CV",
                    "difficulty_level": 1,
                    "estimated_minutes": 3
                }}
            ],
            "scoring_grid": [
                {{
                    "skill_name": "Python",
                    "criteria_0": "Aucune connaissance",
                    "criteria_3": "Connaissance basique",
                    "criteria_5": "Expert confirme"
                }}
            ],
            "total_estimated_minutes": {duration}
        }}
        """
