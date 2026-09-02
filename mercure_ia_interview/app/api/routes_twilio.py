"""
Routes Twilio (Webhooks) — M3.4.

Gère les appels entrants, le consentement, et déclenche le workflow
d'analyse asynchrone (Whisper + Llama) une fois l'enregistrement terminé.
"""

import logging
import os
import uuid
from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Request, BackgroundTasks, Form, Depends
from fastapi.responses import HTMLResponse

from app.services.twilio_service import TwilioService
from app.services.ai.transcription_service import TranscriptionService
from app.services.ai.scoring_service import ScoringService
from app.services.ai.interview_analysis_service import InterviewAnalysisService
from app.repositories.analysis_repository import InMemoryAnalysisRepository, AbstractAnalysisRepository
from app.api.routes_create_interview import get_interview_repository
from app.repositories.interview_repository import AbstractInterviewRepository

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/twilio",
    tags=["Twilio Webhooks"]
)


# ── Injections de dépendances ──────────────────────────────────────────────────

@lru_cache(maxsize=1)
def get_analysis_repository() -> AbstractAnalysisRepository:
    return InMemoryAnalysisRepository()

def get_twilio_service() -> TwilioService:
    return TwilioService()

def get_analysis_service(
    analysis_repo: Annotated[AbstractAnalysisRepository, Depends(get_analysis_repository)],
    interview_repo: Annotated[AbstractInterviewRepository, Depends(get_interview_repository)]
) -> InterviewAnalysisService:
    return InterviewAnalysisService(
        transcription_service=TranscriptionService(),
        scoring_service=ScoringService(),
        analysis_repository=analysis_repo,
        interview_repository=interview_repo
    )


# ── Tâche asynchrone pour télécharger et analyser ──────────────────────────────

def download_and_analyze(
    recording_url: str,
    interview_id: str,
    twilio_service: TwilioService,
    analysis_service: InterviewAnalysisService
):
    """Télécharge l'audio de Twilio puis délègue l'analyse au service."""
    # Fichier temporaire unique
    output_path = f"temp_{uuid.uuid4().hex}.mp3"
    
    logger.info(f"Téléchargement de l'audio depuis Twilio vers {output_path}")
    success = twilio_service.download_recording(recording_url, output_path)
    
    if success:
        # Délégation de toute l'intelligence artificielle au service dédié
        analysis_service.process_and_score_interview(interview_id, output_path)
    else:
        logger.error(f"Impossible de traiter l'enregistrement {recording_url}")


# ── Webhooks ───────────────────────────────────────────────────────────────────

@router.post("/incoming-call", response_class=HTMLResponse)
async def incoming_call(
    request: Request,
    twilio_service: Annotated[TwilioService, Depends(get_twilio_service)]
):
    """Webhook principal appelé par Twilio lors d'un appel entrant."""
    logger.info("Appel entrant reçu sur le webhook Twilio.")
    handle_consent_url = "/v1/twilio/handle-consent"
    twiml_response = twilio_service.generate_welcome_twiml(handle_consent_url)
    return HTMLResponse(content=twiml_response, media_type="text/xml")


@router.post("/handle-consent", response_class=HTMLResponse)
async def handle_consent(
    request: Request,
    twilio_service: Annotated[TwilioService, Depends(get_twilio_service)],
    Digits: str = Form(default="2")
):
    """Webhook gérant la réponse (Consentement 1=Oui, 2=Non)."""
    logger.info(f"Consentement reçu: Touche {Digits}")
    recording_done_url = "/v1/twilio/recording-done"
    
    #TODO: En production, retrouver le numéro du recruteur lié à l'entretien
    recruiter_phone = None 
    
    twiml_response = twilio_service.generate_consent_twiml(Digits, recording_done_url, recruiter_phone)
    return HTMLResponse(content=twiml_response, media_type="text/xml")


@router.post("/recording-done")
async def recording_done(
    request: Request,
    background_tasks: BackgroundTasks,
    twilio_service: Annotated[TwilioService, Depends(get_twilio_service)],
    analysis_service: Annotated[InterviewAnalysisService, Depends(get_analysis_service)],
    RecordingUrl: str = Form(None),
    CallSid: str = Form(None)
):
    """Webhook appelé par Twilio à la fin de l'enregistrement."""
    logger.info(f"Enregistrement terminé pour CallSid={CallSid}. URL: {RecordingUrl}")
    
    if RecordingUrl:
        # TODO: Récupérer le vrai interview_id depuis CallSid en BDD
        # En attendant, on utilise un ID fictif pour ne pas bloquer
        mock_interview_id = f"INT-TWILIO-{CallSid[-6:]}"
        
        # Ajout à la file d'attente (ne bloque pas la réponse Twilio)
        background_tasks.add_task(
            download_and_analyze,
            recording_url=RecordingUrl,
            interview_id=mock_interview_id,
            twilio_service=twilio_service,
            analysis_service=analysis_service
        )
        
    return HTMLResponse(content="<Response></Response>", media_type="text/xml")
