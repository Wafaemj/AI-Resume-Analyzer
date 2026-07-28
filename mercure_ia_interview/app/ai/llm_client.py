import abc
import json
import logging
import os
from typing import Any, Dict, Optional

from dotenv import load_dotenv
import httpx

logger = logging.getLogger(__name__)

class BaseLLMClient(abc.ABC):
    """Interface de base pour les clients LLM."""
    
    @abc.abstractmethod
    async def generate_json(self, system_prompt: str, user_prompt: str, timeout: int = 30) -> Dict[str, Any]:
        """Génère une réponse JSON structurée à partir du LLM."""
        pass

class GroqLLMClient(BaseLLMClient):
    """Implémentation du client LLM pour Groq (compatible OpenAI API)."""
    
    def __init__(self, api_key: Optional[str] = None, model: str = "llama-3.3-70b-versatile"):
        # On essaie de charger le .env du dossier courant, sinon celui du dossier parent
        load_dotenv()
        load_dotenv("../.env")
        
        self.api_key = api_key or os.getenv("GROQ_API_KEY")
        self.model = model
        self.base_url = "https://api.groq.com/openai/v1/chat/completions"
        
        if not self.api_key:
            logger.warning("GROQ_API_KEY n'est pas défini.")
            raise ValueError("La clé GROQ_API_KEY est introuvable. Veuillez vérifier votre fichier .env.")

    async def generate_json(self, system_prompt: str, user_prompt: str, timeout: int = 30) -> Dict[str, Any]:
        """
        Appelle l'API OpenAI en forçant le format de réponse JSON.
        """
        logger.info(f"Appel du modèle OpenAI {self.model} en cours...")
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.7
        }
        
        async with httpx.AsyncClient(timeout=timeout) as client:
            try:
                response = await client.post(self.base_url, headers=headers, json=payload)
                response.raise_for_status()
                data = response.json()
                content = data["choices"][0]["message"]["content"]
                return json.loads(content)
            except httpx.TimeoutException:
                logger.error("Timeout lors de l'appel à l'API OpenAI.")
                raise TimeoutError("Le modèle LLM n'a pas répondu à temps.")
            except httpx.HTTPStatusError as e:
                logger.error(f"Erreur HTTP LLM : {e.response.text}")
                raise ValueError(f"Erreur HTTP lors de l'appel LLM : {e.response.status_code}")
            except json.JSONDecodeError:
                logger.error("Le modèle n'a pas retourné de JSON valide.")
                raise ValueError("Format JSON invalide retourné par le LLM.")
            except Exception as e:
                logger.error(f"Erreur inattendue LLM : {str(e)}")
                raise

class LLMClientFactory:
    """Fabrique pour instancier le bon client LLM selon la configuration."""
    
    @staticmethod
    def get_client() -> BaseLLMClient:
        return GroqLLMClient()
