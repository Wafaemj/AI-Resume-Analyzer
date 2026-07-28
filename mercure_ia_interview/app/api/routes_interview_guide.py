import logging
from fastapi import APIRouter, Depends, HTTPException, status

from sqlalchemy.orm import Session
from app.core.database import get_db

from app.schemas.guide_request import InterviewGuideRequest
from app.schemas.guide_response import InterviewGuideResponse
from app.services.guide_generator import InterviewGuideGenerator
from app.repositories.postgres_scoring_repository import PostgresScoringRepository
from app.core.exceptions import CandidateNotFoundError, JobNotFoundError, DatabaseConnectionError

logger = logging.getLogger(__name__)

router = APIRouter(
    tags=["Interview Guide Generation"]
)

def get_guide_generator() -> InterviewGuideGenerator:
    return InterviewGuideGenerator()

@router.post(
    "/generate-interview-guide",
    response_model=InterviewGuideResponse,
    status_code=status.HTTP_200_OK,
    summary="Génère un guide d'entretien intelligent",
    description="Génère un guide d'entretien à partir d'un candidate_id en allant chercher les informations du CV et du poste dans PostgreSQL.",
    responses={
        200: {"description": "Guide d'entretien généré avec succès"},
        400: {"description": "Requête invalide (données incomplètes ou erreur de validation JSON du LLM)"},
        404: {"description": "Candidat ou Poste introuvable"},
        408: {"description": "Timeout lors de l'appel au LLM"},
        422: {"description": "Erreur de validation du format des données d'entrée"},
        500: {"description": "Erreur interne du serveur (Base de données, LLM)"},
    }
)
def generate_interview_guide(
    request: InterviewGuideRequest,
    db: Session = Depends(get_db),
    generator: InterviewGuideGenerator = Depends(get_guide_generator)
):
    """
    Endpoint de génération du guide d'entretien.
    Ne prend en entrée que l'ID du candidat et la durée.
    """
    logger.info(f"Génération de guide pour le candidat {request.candidate_id} (durée {request.duration} min)")
    
    repo = PostgresScoringRepository(db)
    
    try:
        # 1. Récupération des données depuis PostgreSQL
        context = repo.get_full_candidate_context(request.candidate_id)
        
        # 2. Génération du guide via LLM
        response_dict = generator.generate_guide(context, request.duration)
        
        # 3. Retour de la réponse
        return response_dict

    except CandidateNotFoundError as e:
        logger.warning(f"Candidat non trouvé: {e}")
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except JobNotFoundError as e:
        logger.warning(f"Poste non trouvé: {e}")
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except DatabaseConnectionError as e:
        logger.error(f"Erreur DB: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Erreur de connexion à la base de données.")
    except TimeoutError as e:
        logger.error(f"Timeout LLM: {e}")
        raise HTTPException(status_code=status.HTTP_408_REQUEST_TIMEOUT, detail="Le LLM a mis trop de temps à répondre.")
    except ValueError as e:
        logger.error(f"Erreur de validation LLM: {e}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except RuntimeError as e:
        logger.error(f"Erreur d'exécution: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))
    except Exception as e:
        logger.exception("Erreur inattendue")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Une erreur inattendue est survenue.")
