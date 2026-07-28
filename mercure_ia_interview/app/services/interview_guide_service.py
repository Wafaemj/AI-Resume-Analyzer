import logging
import time
from typing import Dict, Any

from app.schemas.interview_guide_request import InterviewGuideRequest
from app.schemas.interview_guide_response import InterviewGuideResponse
from app.ai.prompts import build_system_prompt, build_interview_guide_prompt
from app.ai.llm_client import LLMClientFactory

logger = logging.getLogger(__name__)

class InterviewGuideService:
    """
    Service gérant la logique métier de génération d'un guide d'entretien.
    """

    def __init__(self):
        self.llm_client = LLMClientFactory.get_client()

    def build_prompt(self, request_data: InterviewGuideRequest) -> str:
        """Prépare le prompt final avec les données de la requête."""
        logger.info(f"Génération du prompt pour le candidat {request_data.candidate.candidate_id}")
        return build_interview_guide_prompt(
            candidate_data=request_data.candidate.model_dump(),
            job_data=request_data.job.model_dump()
        )

    async def call_llm(self, system_prompt: str, user_prompt: str) -> Dict[str, Any]:
        """Appelle le client LLM et gère les erreurs."""
        try:
            return await self.llm_client.generate_json(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                timeout=45
            )
        except TimeoutError as e:
            logger.error(f"Timeout lors de l'appel LLM: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"Échec de l'appel LLM: {str(e)}")
            raise ValueError(f"Erreur lors de la génération IA : {str(e)}")

    def validate_llm_output(self, llm_json: Dict[str, Any]) -> None:
        """Valide que la sortie JSON contient les clés obligatoires de base."""
        required_keys = ["candidate_id", "estimated_duration", "total_questions", "sections"]
        for key in required_keys:
            if key not in llm_json:
                logger.error(f"Clé manquante dans la réponse LLM: {key}")
                raise ValueError(f"La réponse de l'IA est invalide: clé '{key}' manquante.")
        
        sections = llm_json.get("sections", {})
        if not isinstance(sections, dict):
            raise ValueError("La clé 'sections' doit être un dictionnaire.")
            
        required_sections = ["technical", "behavioral", "case_study", "cv_validation"]
        for section in required_sections:
            if section not in sections:
                logger.error(f"Section manquante dans la réponse LLM: {section}")
                raise ValueError(f"La réponse de l'IA est invalide: section '{section}' manquante.")

    def build_response(self, llm_json: Dict[str, Any]) -> InterviewGuideResponse:
        """Construit l'objet Pydantic final à partir du JSON brut."""
        try:
            return InterviewGuideResponse(**llm_json)
        except Exception as e:
            logger.error(f"Erreur lors de la validation Pydantic de la réponse LLM: {str(e)}")
            raise ValueError(f"La structure générée par l'IA ne correspond pas au modèle attendu: {str(e)}")

    async def generate_guide(self, request_data: InterviewGuideRequest) -> InterviewGuideResponse:
        """
        Orchestre le processus de génération complet.
        """
        start_time = time.time()
        logger.info(f"Début de la génération du guide d'entretien pour le candidat {request_data.candidate.candidate_id}")
        
        try:
            # 1. Préparation du prompt
            user_prompt = self.build_prompt(request_data)
            
            # 2. Appel au LLM
            schema = InterviewGuideResponse.model_json_schema()
            system_prompt = build_system_prompt(schema)
            llm_response = await self.call_llm(system_prompt, user_prompt)
            
            # 3. Validation de base du dictionnaire JSON
            self.validate_llm_output(llm_response)
            
            # 4. Construction de la réponse typée
            response = self.build_response(llm_response)
            
            duration = time.time() - start_time
            logger.info(f"Génération terminée avec succès en {duration:.2f} secondes.")
            
            return response
            
        except TimeoutError:
            duration = time.time() - start_time
            logger.error(f"Timeout LLM après {duration:.2f} secondes.")
            raise
        except ValueError as e:
            duration = time.time() - start_time
            logger.error(f"Validation impossible après {duration:.2f} secondes: {str(e)}")
            raise
        except Exception as e:
            duration = time.time() - start_time
            logger.error(f"Échec de la génération après {duration:.2f} secondes: {str(e)}")
            raise
