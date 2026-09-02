from dotenv import load_dotenv
load_dotenv()

import os
import re
import io
import uuid
import zipfile
import smtplib
import email as email_module
from email.mime.text import MIMEText
from contextlib import asynccontextmanager
from datetime import datetime as dt, timezone
from typing import Optional, List
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, BackgroundTasks, Path
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse, RedirectResponse
from pydantic import BaseModel
from app.services.storage import minio_service
from app.db.session import create_all_tables, SessionLocal
from app.db.models import CandidateRecord, JobNeedRecord, JobOfferRecord
from app.services import need_service, generator_service, publisher_service, twilio_service
from app.schemas.candidate import CandidateSchema
from app.services.parser_service import process_cv

# Extract PDF
from pdfminer.high_level import extract_text

# Similarity
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

# LLM
from groq import Groq

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise RuntimeError("GROQ_API_KEY environment variable is not set. Please check your .env file.")

def normalize_domain(dom: Optional[str]) -> str:
    if not dom:
        return "AUTRE"
    dom_upper = dom.strip().upper()
    
    # Mappages courants vers la liste normalisÃ©e
    mappings = {
        "IT": ["IT", "INFORMATIQUE", "TECH", "DEVELOPPEUR", "DÃ‰VELOPPEUR", "DEVELOPMENT", "DÃ‰VELOPPEMENT", "CLOUD", "SOFTWARE", "ENGINEERING", "PROGRAMMEUR", "ARCHITECTE CLOUD", "ARCHITECTE"],
        "FINANCE": ["FINANCE", "COMPTABILITE", "COMPTABILITÃ‰", "AUDIT", "BANQUE", "COMPTABLE"],
        "RH": ["RH", "RECRUTEMENT", "RESOURCES HUMAINES", "HUMAN RESOURCES", "HR"],
        "MARKETING": ["MARKETING", "COMMUNICATION", "PUB", "DIGITAL"],
        "JURIDIQUE": ["JURIDIQUE", "DROIT", "LEGAL", "LÃ‰GAL", "AVOCAT"],
        "COMMERCIAL": ["COMMERCIAL", "VENTE", "SALES", "NEGOCIATION", "BUSINESS DEVELOPMENT"],
        "LOGISTIQUE": ["LOGISTIQUE", "SUPPLY CHAIN", "TRANSPORT", "LOGISTIC"],
        "SANTE": ["SANTE", "SANTÃ‰", "MEDICAL", "MÃ‰DICAL", "HEALTHCARE", "MEDECIN", "MÃ‰DECIN"],
        "INDUSTRIE": ["INDUSTRIE", "PRODUCTION", "FACTORY"],
        "EDUCATION": ["EDUCATION", "Ã‰DUCATION", "ENSEIGNEMENT", "FORMATION", "TEACHER"]
    }
    
    for standard, list_kw in mappings.items():
        if dom_upper == standard:
            return standard
        for kw in list_kw:
            if kw in dom_upper:
                return standard
                
    return "AUTRE"


def detect_candidate_domain(parsed_json: Optional[dict], fallback_title: Optional[str] = None) -> str:
    if not parsed_json or not isinstance(parsed_json, dict):
        return normalize_domain(fallback_title)
        
    # 1. Chercher le domaine dans le JSON
    dom = parsed_json.get("domaine") or parsed_json.get("domain") or ""
    if dom:
        norm = normalize_domain(str(dom))
        if norm != "AUTRE":
            return norm
        
    # 2. Chercher le titre ou poste actuel
    title = ""
    for key in ["titre", "poste_actuel", "titre_actuel", "current_title", "job_title", "poste"]:
        val = parsed_json.get(key)
        if val and isinstance(val, str):
            title = val
            break
            
    # Fallback : Lire le poste de la premiÃ¨re expÃ©rience
    if not title:
        exp_list = parsed_json.get("experience") or parsed_json.get("experiences") or parsed_json.get("expÃ©riences") or []
        if isinstance(exp_list, list) and len(exp_list) > 0:
            first_exp = exp_list[0]
            if isinstance(first_exp, dict):
                first_poste = first_exp.get("poste") or first_exp.get("titre") or first_exp.get("job") or ""
                title = str(first_poste)
                
    if not title and fallback_title:
        title = fallback_title
        
    norm_title = normalize_domain(title)
    if norm_title != "AUTRE":
        return norm_title
        
    # 3. Chercher dans les compÃ©tences
    skills = parsed_json.get("competences") or parsed_json.get("compÃ©tences") or parsed_json.get("skills") or []
    if isinstance(skills, list) and len(skills) > 0:
        skills_text = " ".join([str(s) for s in skills]).upper()
        # On teste les mots-clÃ©s directement
        mappings = {
            "IT": ["IT", "INFORMATIQUE", "TECH", "DEVELOPPEUR", "DÃ‰VELOPPEUR", "DEVELOPMENT", "DÃ‰VELOPPEMENT", "CLOUD", "SOFTWARE", "ENGINEERING", "PROGRAMMEUR", "ARCHITECTE CLOUD", "ARCHITECTE", "AGILE", "SCRUM", "PRODUCT OWNER"],
            "FINANCE": ["FINANCE", "COMPTABILITE", "COMPTABILITÃ‰", "AUDIT", "BANQUE", "COMPTABLE", "MONETIQUE", "MONÃ‰TIQUE"],
            "RH": ["RH", "RECRUTEMENT", "RESOURCES HUMAINES", "HUMAN RESOURCES", "HR"],
            "MARKETING": ["MARKETING", "COMMUNICATION", "PUB", "DIGITAL"],
            "JURIDIQUE": ["JURIDIQUE", "DROIT", "LEGAL", "LÃ‰GAL", "AVOCAT"],
            "COMMERCIAL": ["COMMERCIAL", "VENTE", "SALES", "NEGOCIATION", "BUSINESS DEVELOPMENT"],
            "LOGISTIQUE": ["LOGISTIQUE", "SUPPLY CHAIN", "TRANSPORT", "LOGISTIC"],
            "SANTE": ["SANTE", "SANTÃ‰", "MEDICAL", "MÃ‰DICAL", "HEALTHCARE", "MEDECIN", "MÃ‰DECIN"],
            "INDUSTRIE": ["INDUSTRIE", "PRODUCTION", "FACTORY"],
            "EDUCATION": ["EDUCATION", "Ã‰DUCATION", "ENSEIGNEMENT", "FORMATION", "TEACHER"]
        }
        for standard, list_kw in mappings.items():
            for kw in list_kw:
                if kw == "IT":
                    if re.search(r"\bIT\b", skills_text):
                        return "IT"
                elif kw in skills_text:
                    return standard
                    
    return "AUTRE"

# â”€â”€ Startup: create DB tables + ensure MinIO bucket â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
@asynccontextmanager
async def lifespan(app: FastAPI):
    # PostgreSQL: create tables if not exist (non-fatal if DB is unreachable)
    try:
        create_all_tables()
    except Exception as exc:
        print(f"[WARNING] Could not connect to PostgreSQL at startup: {exc}")
        print("[WARNING] The API will start, but /v1/ingest-cv will fail until DB is available.")
    # MinIO: create bucket if not exist
    try:
        minio_service.ensure_bucket_exists()
    except Exception as exc:
        print(f"[WARNING] Could not connect to MinIO at startup: {exc}")
    yield

# Initialize FastAPI app
app = FastAPI(
    title="AI Resume Analyzer API",
    description="API to score a candidate's resume against a job description.",
    version="1.0.0",
    lifespan=lifespan,
)

@app.get("/health", summary="Health Check")
async def health_check():
    return {"status": "ok"}

@app.get("/", summary="Root Redirect")
async def root_redirect():
    return RedirectResponse(url="/docs")


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# PHASE 1 : BESOIN DE RECRUTEMENT & GÃ‰NÃ‰RATION D'OFFRES
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

class JobNeedRequest(BaseModel):
    job_id: str
    title: str
    department: Optional[str] = None
    manager: Optional[str] = None
    contract_type: Optional[str] = "CDI"
    start_date: Optional[str] = None
    num_positions: int = 1
    location: Optional[str] = "Casablanca / Maroc"
    remote_option: Optional[str] = "Hybride"
    experience_level: Optional[str] = None
    education_level: Optional[str] = None
    must_have_skills: Optional[List[str]] = []
    nice_to_have_skills: Optional[List[str]] = []
    languages: Optional[List[str]] = []
    raw_description: Optional[str] = None


class NeedSkillsResponse(BaseModel):
    must_have: List[str] = []
    nice_to_have: List[str] = []
    soft_skills: List[str] = []


class JobNeedResponse(BaseModel):
    job_id: str
    status: str
    title_original: str
    title_reformulated: str
    need_reformulated: str
    incoherences: List[str]
    skills: NeedSkillsResponse
    tension_marche: dict


@app.post(
    "/v1/analyze-need",
    response_model=JobNeedResponse,
    summary="Analyser et enrichir un besoin de recrutement via l'IA",
    tags=["Recrutement & Offres"],
)
async def analyze_need(payload: JobNeedRequest):
    """
    Formulaire intelligent du besoin de recrutement :
    - DÃ©tecte les incohÃ©rences (ex: expÃ©rience vs diplÃ´me vs titre)
    - SuggÃ¨re les compÃ©tences manquantes sur le marchÃ© (IT / Maroc)
    - Ã‰value la tension du marchÃ© (Rare / CompÃ©titif / Abondant)
    - Propose une reformulation professionnelle du poste
    """
    try:
        analysis = need_service.analyze_job_need(
            job_id=payload.job_id,
            title=payload.title,
            department=payload.department,
            manager=payload.manager,
            contract_type=payload.contract_type,
            start_date=payload.start_date,
            num_positions=payload.num_positions,
            location=payload.location,
            remote_option=payload.remote_option,
            experience_level=payload.experience_level,
            education_level=payload.education_level,
            must_have_skills=payload.must_have_skills,
            nice_to_have_skills=payload.nice_to_have_skills,
            languages=payload.languages,
            raw_description=payload.raw_description,
        )

        # Enregistrer ou mettre Ã  jour dans PostgreSQL
        db = SessionLocal()
        status = analysis.get("status", "ANALYZED")
        try:
            record = db.query(JobNeedRecord).filter(JobNeedRecord.job_id == payload.job_id).first()
            if not record:
                record = JobNeedRecord(
                    job_id=payload.job_id,
                    title=payload.title,
                    department=payload.department,
                    manager=payload.manager,
                    contract_type=payload.contract_type,
                    start_date=payload.start_date,
                    num_positions=payload.num_positions,
                    location=payload.location,
                    remote_option=payload.remote_option,
                    experience_level=payload.experience_level,
                    education_level=payload.education_level,
                    must_have_skills=payload.must_have_skills,
                    nice_to_have_skills=payload.nice_to_have_skills,
                    languages=payload.languages,
                    raw_description=payload.raw_description,
                    title_reformulated=analysis.get("titre_reformule") or analysis.get("title_reformulated") or payload.title,
                    need_reformulated=analysis.get("besoin_reformule") or analysis.get("need_reformulated") or payload.raw_description,
                    skills=analysis.get("skills"),
                    tension_marche=analysis.get("tension_marche"),
                    status=status,
                )
                db.add(record)
            else:
                record.title = payload.title
                record.department = payload.department
                record.manager = payload.manager
                record.contract_type = payload.contract_type
                record.start_date = payload.start_date
                record.num_positions = payload.num_positions
                record.location = payload.location
                record.remote_option = payload.remote_option
                record.experience_level = payload.experience_level
                record.education_level = payload.education_level
                record.must_have_skills = payload.must_have_skills
                record.nice_to_have_skills = payload.nice_to_have_skills
                record.languages = payload.languages
                record.raw_description = payload.raw_description
                record.title_reformulated = analysis.get("titre_reformule") or analysis.get("title_reformulated") or payload.title
                record.need_reformulated = analysis.get("besoin_reformule") or analysis.get("need_reformulated") or payload.raw_description
                record.skills = analysis.get("skills")
                record.tension_marche = analysis.get("tension_marche")
                record.status = status
            db.commit()
        finally:
            db.close()

        return JobNeedResponse(
            job_id=payload.job_id,
            status=status,
            title_original=payload.title,
            title_reformulated=analysis.get("titre_reformule", payload.title),
            need_reformulated=analysis.get("besoin_reformule", payload.raw_description or ""),
            incoherences=analysis.get("incoherences", []),
            skills=analysis.get("skills", {"must_have": [], "nice_to_have": [], "soft_skills": []}),
            tension_marche=analysis.get("tension_marche", {}),
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Erreur lors de l'analyse du besoin : {exc}")


class GenerateOfferRequest(BaseModel):
    job_id: str
    tone: Optional[str] = "attractif"  # corporate, attractif, technique
    language: Optional[str] = "bilingue"  # fr, ar, bilingue


class GenerateOfferResponse(BaseModel):
    offer_id: str
    job_id: str
    tone: str
    fiche_de_poste: str
    offre_longue: str
    offre_courte: str
    post_linkedin: str
    tweet: str
    version_arabe: str
    status: str


@app.post(
    "/v1/generate-offer",
    response_model=GenerateOfferResponse,
    summary="GÃ©nÃ©rer les dÃ©clinaisons de l'offre d'emploi via IA (bilingue FR/AR, post LinkedIn avec Ã©mojis)",
    tags=["Recrutement & Offres"],
)
async def generate_offer(payload: GenerateOfferRequest):
    """
    GÃ©nÃ¨re automatiquement 5 dÃ©clinaisons de l'offre d'emploi :
    1. Fiche de poste complÃ¨te (missions, KPIs, responsabilitÃ©s)
    2. Offre longue (orientÃ©e candidat pour site carriÃ¨re)
    3. Offre courte pour job boards (< 800 caractÃ¨res)
    4. Post LinkedIn natif avec Ã©mojis â­ðŸš€ðŸ’¼ et hashtags sectoriels (< 1300 caractÃ¨res)
    5. Version bilingue en Arabe
    """
    db = SessionLocal()
    try:
        # 1. Le besoin existe ?
        need_record = db.query(JobNeedRecord).filter(JobNeedRecord.job_id == payload.job_id).first()
        if not need_record:
            return JSONResponse(
                status_code=404,
                content={
                    "code": "NEED_NOT_FOUND",
                    "message": "Le besoin spécifié est introuvable."
                }
            )
            
        # 2. Status == ANALYZED ?
        if need_record.status != "ANALYZED":
            return JSONResponse(
                status_code=409,
                content={
                    "code": "NEED_NOT_VALIDATED",
                    "message": "Le besoin doit être validé avant de générer une offre.",
                    "status": need_record.status
                }
            )
            
        # 3. Une offre existe déjà ?
        existing_offer = db.query(JobOfferRecord).filter(JobOfferRecord.job_id == payload.job_id).first()
        if existing_offer:
            return JSONResponse(
                status_code=409,
                content={
                    "code": "OFFER_ALREADY_EXISTS",
                    "message": "Une offre d'emploi a déjà été générée pour ce besoin.",
                    "job_id": payload.job_id
                }
            )

        title_ref = need_record.title_reformulated or need_record.title
        need_ref = need_record.need_reformulated or need_record.raw_description or ""
        skills_val = need_record.skills or {"must_have": need_record.must_have_skills or [], "nice_to_have": need_record.nice_to_have_skills or [], "soft_skills": []}
        
        dept = need_record.department or "Tech"
        contract = need_record.contract_type or "CDI"
        loc = need_record.location or "Casablanca / Maroc"
        remote = need_record.remote_option or "Hybride"
        exp = need_record.experience_level or "Non spécifié"
        edu = need_record.education_level or "Non spécifié"
        langs = need_record.languages or []

        offers_data = generator_service.generate_job_offers(
            job_id=payload.job_id,
            title_reformulated=title_ref,
            need_reformulated=need_ref,
            skills=skills_val,
            experience_level=exp,
            education_level=edu,
            languages=langs,
            contract_type=contract,
            location=loc,
            remote_option=remote,
            department=dept,
            tone=payload.tone or "attractif",
            language=payload.language or "bilingue",
        )

        offer_uuid = uuid.uuid4()
        offer_record = JobOfferRecord(
            offer_id=offer_uuid,
            job_id=payload.job_id,
            tone=payload.tone or "attractif",
            language=payload.language or "bilingue",
            fiche_de_poste=offers_data.get("fiche_de_poste", ""),
            offre_longue=offers_data.get("offre_longue", ""),
            offre_courte=offers_data.get("offre_courte", ""),
            post_linkedin=offers_data.get("post_linkedin", ""),
            tweet=offers_data.get("tweet", ""),
            version_arabe=offers_data.get("version_arabe", ""),
            status="GENERATED",
        )
        db.add(offer_record)
        db.commit()

        return GenerateOfferResponse(
            offer_id=str(offer_uuid),
            job_id=payload.job_id,
            tone=payload.tone or "attractif",
            fiche_de_poste=offers_data.get("fiche_de_poste", ""),
            offre_longue=offers_data.get("offre_longue", ""),
            offre_courte=offers_data.get("offre_courte", ""),
            post_linkedin=offers_data.get("post_linkedin", ""),
            tweet=offers_data.get("tweet", ""),
            version_arabe=offers_data.get("version_arabe", ""),
            status="GENERATED",
        )

    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Erreur lors de la gÃ©nÃ©ration de l'offre : {exc}")
    finally:
        db.close()


class PublishOfferRequest(BaseModel):
    job_id: str
    offer_id: Optional[str] = None
    channels: Optional[List[str]] = ["linkedin", "site_carriere", "indeed", "rekrute"]


class PublishOfferResponse(BaseModel):
    job_id: str
    offer_id: str
    total_channels: int
    utm_links: dict
    channels: List[dict]
    status: str


@app.post(
    "/v1/publish-offer",
    response_model=PublishOfferResponse,
    summary="Publier l'offre d'emploi sur plusieurs canaux avec liens UTM de tracking",
    tags=["Recrutement & Offres"],
)
async def publish_offer(payload: PublishOfferRequest):
    """
    GÃ©nÃ¨re le package de publication multicanal et les liens avec tracking UTM
    (ex: utm_source=linkedin&utm_medium=job_board&utm_campaign={job_id}).
    """
    try:
        res = publisher_service.publish_job_offer(
            job_id=payload.job_id,
            offer_id=payload.offer_id or "latest",
            channels=payload.channels,
        )

        db = SessionLocal()
        try:
            if payload.offer_id:
                try:
                    off = db.query(JobOfferRecord).filter(JobOfferRecord.offer_id == uuid.UUID(payload.offer_id)).first()
                    if off:
                        off.utm_links = res["utm_links"]
                        off.status = "PUBLISHED"
                        db.commit()
                except ValueError:
                    pass
        finally:
            db.close()

        return PublishOfferResponse(
            job_id=payload.job_id,
            offer_id=payload.offer_id or "latest",
            total_channels=res["total_channels"],
            utm_links=res["utm_links"],
            channels=res["channels"],
            status="PUBLISHED",
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Erreur lors de la publication : {exc}")



# â”€â”€ Allowed CV file extensions â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
ALLOWED_EXTENSIONS = {".pdf", ".doc", ".docx", ".png", ".jpg", ".jpeg"}

# â”€â”€ Email du recruteur (configurable via .env) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
RECRUTEUR_EMAIL = os.getenv("RECRUTEUR_EMAIL", "")
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")


# â”€â”€ Utilitaires â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def _notify_duplicate(existing: CandidateRecord, new_filename: str, source: str) -> None:
    """
    Envoie un email au recruteur lorsqu'un doublon est dÃ©tectÃ©.
    Ne bloque jamais le pipeline si l'envoi Ã©choue.
    """
    if not RECRUTEUR_EMAIL or not SMTP_HOST or not SMTP_USER:
        print(f"[DOUBLON DETECTE] {new_filename} existe dÃ©jÃ  (ID: {existing.candidate_id}). "
              f"Configurez SMTP pour activer les notifications email.")
        return
    try:
        subject = f"âš ï¸ Doublon CV dÃ©tectÃ© â€” {new_filename}"
        body = (
            f"Bonjour,\n\n"
            f"Un CV en doublon a Ã©tÃ© dÃ©tectÃ© lors de l'ingestion.\n\n"
            f"ðŸ“„ Nouveau fichier   : {new_filename}\n"
            f"ðŸ“‚ Fichier existant  : {existing.filename}\n"
            f"ðŸ‘¤ Candidat (existant) : {existing.sender_name or 'Inconnu'} <{existing.sender_email or '?'}> \n"
            f"ðŸ”‘ candidate_id      : {existing.candidate_id}\n"
            f"ðŸ“Œ Source            : {source}\n"
            f"ðŸ“… ReÃ§u le           : {existing.created_at.strftime('%d/%m/%Y %H:%M')} UTC\n\n"
            f"Action recommandÃ©e : VÃ©rifier si ce CV doit remplacer ou fusionner avec l'existant.\n\n"
            f"Lien dashboard : http://localhost:8000/v1/candidates\n"
        )
        msg = MIMEText(body, "plain", "utf-8")
        msg["Subject"] = subject
        msg["From"] = SMTP_USER
        msg["To"] = RECRUTEUR_EMAIL
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls()
            server.login(SMTP_USER, SMTP_PASS)
            server.sendmail(SMTP_USER, RECRUTEUR_EMAIL, msg.as_string())
        print(f"[DOUBLON] Email envoyÃ© Ã  {RECRUTEUR_EMAIL} pour le fichier {new_filename}")
    except Exception as e:
        print(f"[DOUBLON] Ã‰chec envoi email : {e}")


def _check_duplicate(db, sender_email: str | None, filename: str, source: str) -> CandidateRecord | None:
    """
    VÃ©rifie si un CV est un doublon :
    - mÃªme email expÃ©diteur + mÃªme nom de fichier
    """
    if not sender_email:
        return None
    return db.query(CandidateRecord).filter(
        CandidateRecord.sender_email == sender_email,
        CandidateRecord.filename == filename,
    ).first()


def _store_one_cv(
    file_bytes: bytes,
    filename: str,
    job_id: str | None,
    source: str | None,
    sender_email: str | None,
    sender_name: str | None,
    email_subject: str | None,
    received_at: str | None,
    external_application_id: str | None,
    linkedin_profile_url: str | None,
    job_title: str | None,
) -> CandidateRecord:
    """
    Fonction utilitaire : stocke un seul CV dans MinIO + PostgreSQL.
    UtilisÃ©e par ingest_cv, ingest_cv_zip et webhook_cv.
    Retourne le CandidateRecord crÃ©Ã©.
    LÃ¨ve une exception en cas d'erreur.
    """
    db = SessionLocal()
    try:
        # â”€â”€ Doublon : vÃ©rif par email + filename â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        existing = _check_duplicate(db, sender_email, filename, source or "")
        if existing:
            _notify_duplicate(existing, filename, source or "inconnu")
            raise ValueError(f"DUPLICATE:{existing.candidate_id}")

        # â”€â”€ LinkedIn : doublon par external_application_id â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        if source == "linkedin" and external_application_id:
            existing_li = db.query(CandidateRecord).filter(
                CandidateRecord.source == "linkedin",
                CandidateRecord.external_application_id == external_application_id
            ).first()
            if existing_li:
                _notify_duplicate(existing_li, filename, "linkedin")
                raise ValueError(f"DUPLICATE:{existing_li.candidate_id}")

        # â”€â”€ GÃ©nÃ©rer un UUID unique â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        candidate_id = str(uuid.uuid4())

        # â”€â”€ Upload MinIO (clÃ© : {job_id}/{uuid}/{filename}) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        storage_key = minio_service.upload_cv(
            file_bytes=file_bytes,
            job_id=job_id or "",
            candidate_id=candidate_id,
            filename=filename,
            sender_name=sender_name or "",
            sender_email=sender_email or "",
            received_at=received_at or "",
            source=source or "",
        )

        # â”€â”€ Parser received_at â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        parsed_received_at = None
        if received_at:
            try:
                parsed_received_at = dt.fromisoformat(received_at.replace("Z", "+00:00"))
            except ValueError:
                parsed_received_at = None

        # â”€â”€ CrÃ©er la fiche en base â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        record = CandidateRecord(
            candidate_id=uuid.UUID(candidate_id),
            job_id=job_id or None,
            filename=filename,
            bucket=minio_service.MINIO_BUCKET,
            storage_key=storage_key,
            status="STORED",
            source=source or None,
            sender_email=sender_email or None,
            sender_name=sender_name or None,
            email_subject=email_subject or None,
            received_at=parsed_received_at,
            external_application_id=external_application_id or None,
            linkedin_profile_url=linkedin_profile_url or None,
            job_title=job_title or None,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# TÃ‚CHE DE FOND : Analyse IA asynchrone aprÃ¨s stockage
# Lance l'extraction d'entitÃ©s et met Ã  jour parsed_json dans la BDD
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
def _background_parse_cv(candidate_id_str: str, storage_key: str) -> None:
    """
    TÃ¢che de fond (BackgroundTask FastAPI) :
    1. TÃ©lÃ©charge le CV depuis MinIO
    2. Extrait le texte (PDF uniquement pour l'instant)
    3. Extrait les entitÃ©s avec l'IA
    4. Met Ã  jour parsed_json dans PostgreSQL
    """
    db = SessionLocal()
    try:
        record = db.query(CandidateRecord).filter(
            CandidateRecord.candidate_id == uuid.UUID(candidate_id_str)
        ).first()
        if not record:
            print(f"[BG PARSE] Candidat introuvable : {candidate_id_str}")
            return

        # 1. TÃ©lÃ©charger le fichier depuis MinIO
        try:
            file_bytes = minio_service.download_cv(storage_key)
        except Exception as exc:
            print(f"[BG PARSE] Ã‰chec tÃ©lÃ©chargement MinIO : {exc}")
            record.status = "PARSE_FAILED"
            record.error_message = f"MinIO download failed: {exc}"
            db.commit()
            return

        # 2. Extraire le texte (PDF uniquement)
        ext = os.path.splitext(record.filename)[-1].lower()
        if ext != ".pdf":
            record.status = "STORED"  # DOCX/image : pas de parsing pour l'instant
            record.parsed_json = {"info": "Parsing non disponible pour ce format.", "filename": record.filename}
            db.commit()
            return

        try:
            text = extract_text(io.BytesIO(file_bytes))
        except Exception as exc:
            print(f"[BG PARSE] Ã‰chec extraction texte : {exc}")
            record.status = "PARSE_FAILED"
            record.error_message = f"Text extraction failed: {exc}"
            db.commit()
            return

        # 3. Extraire les entitÃ©s avec Groq IA
        try:
            groq_client = Groq(api_key=api_key)
            prompt = (
                "Tu es un expert RH. Analyse le CV suivant et retourne un JSON structurÃ© avec les champs :\n"
                "nom, email, telephone, adresse, formation (liste), experience (liste avec poste/entreprise/duree), "
                "competences (liste), langues (liste), certifications (liste).\n\n"
                "Ajoute Ã©galement :\n"
                "- **niveau** : niveau de sÃ©nioritÃ© RÃ‰EL du candidat basÃ© sur ses annÃ©es d'expÃ©rience totales. "
                "Valeurs : JUNIOR (0-2 ans), MID-LEVEL (3-6 ans), SENIOR (7 ans et plus ou poste de direction).\n"
                "- **domaine** : secteur professionnel principal du candidat en UN SEUL MOT parmi : "
                "IT, Finance, RH, Marketing, Juridique, Commercial, Logistique, Sante, Industrie, Education, Autre.\n"
                "- **hors_casablanca** : true (si le candidat habite en dehors de Casablanca/Bouskoura/Mohammedia), false sinon (si rÃ©side Ã  Casablanca ou non spÃ©cifiÃ©).\n\n"
                "Retourne UNIQUEMENT le JSON, sans commentaire.\n\n"
                f"CV :\n{text[:4000]}"
            )
            chat = groq_client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model="openai/gpt-oss-20b",
                max_tokens=4000
            )
            import json as json_module
            raw = chat.choices[0].message.content or "{}"
            # Extraire le bloc JSON si entourÃ© de markdown
            match = re.search(r"```(?:json)?\s*([\s\S]+?)```", raw)
            parsed = json_module.loads(match.group(1) if match else raw)
        except Exception as exc:
            print(f"[BG PARSE] Ã‰chec extraction IA : {exc}")
            record.status = "PARSE_FAILED"
            record.error_message = f"AI extraction failed: {exc}"
            db.commit()
            return

        # 4. Sauvegarder en base
        record.parsed_json = parsed
        record.status = "PARSED"

        # Extraire domaine et niveau du JSON parsÃ© et les sauvegarder directement sur le record
        niveau_llm = parsed.get("niveau") or parsed.get("level") or ""
        if niveau_llm:
            n = str(niveau_llm).strip().upper()
            if "JUNIOR" in n:
                record.niveau_detecte = "JUNIOR"
            elif "SENIOR" in n:
                record.niveau_detecte = "SENIOR"
            elif "MID" in n:
                record.niveau_detecte = "MID-LEVEL"

        domaine_llm = parsed.get("domaine") or parsed.get("domain") or ""
        if domaine_llm:
            record.domaine = normalize_domain(str(domaine_llm))

        db.commit()
        print(f"[BG PARSE] âœ… Parsing terminÃ© pour {candidate_id_str} | domaine={record.domaine} | niveau={record.niveau_detecte}")

        # 5. Calculer le score sÃ©mantique et IA de maniÃ¨re autonome si un job_id est dÃ©fini
        if record.job_id:
            try:
                need_record = db.query(JobNeedRecord).filter(JobNeedRecord.job_id == record.job_id).first()
                if need_record:
                    job_desc = f"{need_record.title or ''}\n{need_record.raw_description or ''}"
                    
                    # 1. Calcul du score ATS sÃ©mantique (similaritÃ© BERT)
                    ats_score_raw = calculate_similarity_bert(text, job_desc)
                    ats_score_percentage = round(ats_score_raw * 100, 2)
                    
                    # 2. Calcul du rapport IA et du score IA moyen
                    report, _, _ = get_report(text, job_desc, ats_score_raw)
                    report_scores = extract_scores(report)
                    ai_avg_score = sum(report_scores) / (5 * len(report_scores)) if report_scores else 0
                    ai_avg_score_percentage = round(ai_avg_score * 100, 2)
                    
                    # Mettre Ã  jour et committer
                    record.ats_score = ats_score_percentage
                    record.ai_score = ai_avg_score_percentage
                    record.ai_report = report
                    db.commit()
                    print(f"[BG PARSE] âœ… Scoring automatique terminÃ© pour le candidat {candidate_id_str} : ATS={ats_score_percentage}%, AI={ai_avg_score_percentage}%")

                    # =====================================================================
                    # DÃ‰CLENCHEUR AUTOMATIQUE DE LA PLANIFICATION (Ã‰tape 1)
                    # =====================================================================
                    # RÃ¨gle : Si le candidat est jugÃ© pertinent (ex: AI Score >= 65), on 
                    # le "shortliste" et on dÃ©lÃ¨gue toute la logique mÃ©tier au planificateur.
                    if ai_avg_score_percentage >= 65:
                        try:
                            import requests
                            import time
                            import os
                            
                            session_id = f"SESSION-AUTO-{int(time.time())}"
                            payload = {
                                "session_id": session_id,
                                "candidate_ids": [candidate_id_str],
                                "recruiter_id": "rec-001"  # Recruteur par dÃ©faut
                            }
                            
                            # mercure_api tourne dans Docker, on appelle mercure_ia_interview (port 8001) sur l'hÃ´te
                            planner_host = os.getenv("PLANNER_API_URL", "http://host.docker.internal:8001")
                            plan_url = f"{planner_host}/v1/plan-interviews"
                            
                            print(f"[BG PARSE] ðŸš€ DÃ©clenchement de la planification vers {plan_url} ...")
                            r = requests.post(plan_url, json=payload, timeout=20)
                            
                            if r.status_code in (200, 201):
                                print(f"[BG PARSE] âœ… Planification rÃ©ussie pour {candidate_id_str}. RÃ©ponse : {r.json().get('message')}")
                            else:
                                print(f"[BG PARSE] âŒ Ã‰chec de la planification. Code: {r.status_code}, DÃ©tail: {r.text}")
                        except Exception as trigger_err:
                            print(f"[BG PARSE] [WARNING] Erreur lors du dÃ©clenchement du planificateur : {trigger_err}")
            except Exception as scoring_err:
                print(f"[BG PARSE] [WARNING] Ã‰chec du scoring automatique pour le candidat {candidate_id_str} : {scoring_err}")

    except Exception as exc:
        print(f"[BG PARSE] Erreur inattendue : {exc}")
        db.rollback()
    finally:
        db.close()


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# ENDPOINT 1 : /v1/ingest-cv â€” Upload manuel RH (fichier unique ou ZIP)
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

class IngestCVResponse(BaseModel):
    candidate_id: str = ""
    bucket: str = ""
    storage_key: str = ""
    status: str
    source: Optional[str] = None
    message: Optional[str] = None
    external_application_id: Optional[str] = None


class IngestZipResponse(BaseModel):
    total: int
    stored: int
    duplicates: int
    errors: int
    results: List[dict]


@app.post(
    "/v1/ingest-cv",
    summary="IngÃ©rer un CV (ou un ZIP de CVs) dans MinIO â€” Upload RH manuel",
    tags=["Storage"],
)
async def ingest_cv(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(..., description="CV (pdf/doc/docx/png/jpg/jpeg) ou archive ZIP de CVs"),
    job_id: Optional[str] = Form(None, description="Identifiant du poste (laisser vide si vous entrez une job_description)"),
    source: Optional[str] = Form(None, description="Origine : gmail, linkedin, manual, web_form, etc."),
    sender_email: Optional[str] = Form(None, description="Email du candidat"),
    sender_name: Optional[str] = Form(None, description="Nom complet du candidat"),
    email_subject: Optional[str] = Form(None, description="Objet de l'email"),
    received_at: Optional[str] = Form(None, description="Date de rÃ©ception ISO8601"),
    file_type: Optional[str] = Form(None, description="Extension du fichier"),
    external_application_id: Optional[str] = Form(None, description="ID externe (ex : LinkedIn)"),
    linkedin_profile_url: Optional[str] = Form(None, description="URL profil LinkedIn"),
    job_title: Optional[str] = Form(None, description="IntitulÃ© du poste"),
    job_description: Optional[str] = Form(None, description="ðŸŸ¢ Description du poste â€” si fournie, crÃ©e automatiquement le besoin en BDD et lance le scoring (sans passer par /v1/analyze-need)"),
):
    filename = file.filename or ""
    ext = os.path.splitext(filename)[-1].lower()
    file_bytes = await file.read()

    if not file_bytes:
        raise HTTPException(status_code=400, detail="Le fichier envoyÃ© est vide.")

    # â”€â”€â”€ Auto-crÃ©ation du job si job_description fourni sans job_id â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    if job_description and not job_id:
        import secrets as _secrets
        job_id = f"job-manual-{_secrets.token_hex(4)}"
        _db_auto = SessionLocal()
        try:
            existing = _db_auto.query(JobNeedRecord).filter(JobNeedRecord.job_id == job_id).first()
            if not existing:
                auto_job = JobNeedRecord(
                    job_id=job_id,
                    title=job_title or "Poste Ã  pourvoir",
                    raw_description=job_description,
                    status="ACTIVE",
                )
                _db_auto.add(auto_job)
                _db_auto.commit()
                print(f"[INGEST-CV] âœ… Job auto-crÃ©Ã© : {job_id}")
        except Exception as _je:
            print(f"[INGEST-CV] [WARNING] Impossible de crÃ©er le job auto : {_je}")
        finally:
            _db_auto.close()

    if ext == ".zip":
        if not zipfile.is_zipfile(io.BytesIO(file_bytes)):
            raise HTTPException(status_code=400, detail="Le fichier .zip est corrompu ou invalide.")

        results = []
        stored = duplicates = errors = 0

        with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
            cv_files = [
                name for name in zf.namelist()
                if os.path.splitext(name)[-1].lower() in ALLOWED_EXTENSIONS
                and not name.startswith("__MACOSX")  # ignorer les mÃ©tadonnÃ©es macOS
            ]

            if not cv_files:
                raise HTTPException(
                    status_code=400,
                    detail=f"Le ZIP ne contient aucun fichier valide. Formats acceptÃ©s : {', '.join(ALLOWED_EXTENSIONS)}"
                )

            for inner_name in cv_files:
                inner_filename = os.path.basename(inner_name)  # ignorer les sous-dossiers
                if not inner_filename:
                    continue
                try:
                    inner_bytes = zf.read(inner_name)
                    record = _store_one_cv(
                        file_bytes=inner_bytes,
                        filename=inner_filename,
                        job_id=job_id,
                        source=source or "manual",
                        sender_email=sender_email,
                        sender_name=sender_name,
                        email_subject=email_subject,
                        received_at=received_at,
                        external_application_id=None,
                        linkedin_profile_url=None,
                        job_title=job_title,
                    )
                    # Lancer le parsing en arriÃ¨re-plan
                    background_tasks.add_task(_background_parse_cv, str(record.candidate_id), record.storage_key)
                    stored += 1
                    results.append({"filename": inner_filename, "status": "STORED", "candidate_id": str(record.candidate_id)})
                except ValueError as dup_err:
                    if "DUPLICATE" in str(dup_err):
                        duplicates += 1
                        results.append({"filename": inner_filename, "status": "DUPLICATE"})
                    else:
                        errors += 1
                        results.append({"filename": inner_filename, "status": "ERROR", "detail": str(dup_err)})
                except Exception as exc:
                    errors += 1
                    results.append({"filename": inner_filename, "status": "ERROR", "detail": str(exc)})

        return JSONResponse(content=IngestZipResponse(
            total=len(cv_files),
            stored=stored,
            duplicates=duplicates,
            errors=errors,
            results=results,
        ).model_dump())

    # â”€â”€â”€ CAS 2 : Fichier unique â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Format non supportÃ© : '{ext}'. AcceptÃ©s : {', '.join(sorted(ALLOWED_EXTENSIONS))} ou .zip",
        )

    try:
        record = _store_one_cv(
            file_bytes=file_bytes,
            filename=filename,
            job_id=job_id,
            source=source,
            sender_email=sender_email,
            sender_name=sender_name,
            email_subject=email_subject,
            received_at=received_at,
            external_application_id=external_application_id,
            linkedin_profile_url=linkedin_profile_url,
            job_title=job_title,
        )
    except ValueError as dup_err:
        if "DUPLICATE" in str(dup_err):
            existing_id = str(dup_err).split(":")[-1]
            return JSONResponse(
                status_code=200,
                content={
                    "status": "DUPLICATE",
                    "existing_candidate_id": existing_id,
                    "message": "Ce CV existe dÃ©jÃ . Le recruteur a Ã©tÃ© notifiÃ©.",
                }
            )
        raise HTTPException(status_code=400, detail=str(dup_err))
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    # Lancer le parsing IA en arriÃ¨re-plan (non bloquant)
    background_tasks.add_task(_background_parse_cv, str(record.candidate_id), record.storage_key)

    return IngestCVResponse(
        status="STORED",
        candidate_id=str(record.candidate_id),
        source=source or "",
        storage_key=record.storage_key,
        message="CV stockÃ© avec succÃ¨s. Analyse IA en cours en arriÃ¨re-plan.",
        bucket=minio_service.MINIO_BUCKET,
        external_application_id=external_application_id,
    )


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# ENDPOINT 2 : /v1/webhook-cv â€” Formulaire web (site carriÃ¨re)
# ReÃ§oit une requÃªte POST multipart depuis le formulaire de candidature
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

class WebhookCVResponse(BaseModel):
    candidate_id: str
    storage_key: str
    status: str
    message: str


@app.post(
    "/v1/webhook-cv",
    response_model=WebhookCVResponse,
    summary="Webhook â€” Formulaire de candidature du site carriÃ¨re",
    description=(
        "Endpoint dÃ©clenchÃ© automatiquement par le site carriÃ¨re lorsqu'un candidat "
        "soumet sa candidature via le formulaire web. "
        "ReÃ§oit le CV (multipart/form-data) + les mÃ©tadonnÃ©es du candidat et les stocke immÃ©diatement."
    ),
    tags=["Webhook"],
)
async def webhook_cv(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(..., description="CV du candidat (pdf/doc/docx)"),
    candidate_name: str = Form(..., description="PrÃ©nom et nom du candidat"),
    candidate_email: str = Form(..., description="Email du candidat"),
    job_id: Optional[str] = Form(None, description="ID du poste visÃ©"),
    job_title: Optional[str] = Form(None, description="IntitulÃ© du poste visÃ©"),
    phone: Optional[str] = Form(None, description="TÃ©lÃ©phone du candidat"),
    cover_letter: Optional[str] = Form(None, description="Lettre de motivation"),
):
    """
    Comment Ã§a fonctionne :
    1. Le site carriÃ¨re envoie une requÃªte POST Ã  cette URL dÃ¨s qu'un candidat postule.
    2. L'API valide le format du fichier.
    3. Le CV est stockÃ© dans MinIO sous la clÃ© : {job_id}/{uuid}/{filename}
    4. Une fiche est crÃ©Ã©e dans PostgreSQL avec le statut STORED.
    5. L'analyse IA est lancÃ©e en arriÃ¨re-plan (non bloquant).
    6. Une rÃ©ponse 200 est retournÃ©e immÃ©diatement au site carriÃ¨re.
    """
    filename = file.filename or ""
    ext = os.path.splitext(filename)[-1].lower()

    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Format non supportÃ© : '{ext}'. Formats acceptÃ©s : {', '.join(sorted(ALLOWED_EXTENSIONS))}"
        )

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Le fichier CV est vide.")

    try:
        record = _store_one_cv(
            file_bytes=file_bytes,
            filename=filename,
            job_id=job_id,
            source="web_form",
            sender_email=candidate_email,
            sender_name=candidate_name,
            email_subject=f"Candidature â€” {job_title or job_id or 'Poste non prÃ©cisÃ©'}",
            received_at=dt.now(timezone.utc).isoformat(),
            external_application_id=None,
            linkedin_profile_url=None,
            job_title=job_title,
        )
    except ValueError as dup_err:
        if "DUPLICATE" in str(dup_err):
            existing_id = str(dup_err).split(":")[-1]
            return JSONResponse(
                status_code=200,
                content={
                    "status": "DUPLICATE",
                    "existing_candidate_id": existing_id,
                    "message": "Votre candidature a dÃ©jÃ  Ã©tÃ© reÃ§ue. Le recruteur a Ã©tÃ© informÃ©.",
                }
            )
        raise HTTPException(status_code=400, detail=str(dup_err))
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    # Lancer l'analyse IA en arriÃ¨re-plan
    background_tasks.add_task(_background_parse_cv, str(record.candidate_id), record.storage_key)

    return WebhookCVResponse(
        candidate_id=str(record.candidate_id),
        storage_key=record.storage_key,
        status="STORED",
        message=f"Merci {candidate_name}, votre candidature a bien Ã©tÃ© reÃ§ue et est en cours d'analyse.",
    )


@app.get(
    "/v1/candidates",
    summary="List, view, or download ingested candidates",
    response_class=HTMLResponse,
    tags=["Storage"],
)
async def get_candidates(
    candidate_id: Optional[str] = None,
    download: Optional[str] = None,
    format: Optional[str] = None,
):
    db = SessionLocal()
    try:
        # 1. If candidate_id is provided, return the PDF file
        if candidate_id:
            try:
                record = db.query(CandidateRecord).filter(CandidateRecord.candidate_id == uuid.UUID(candidate_id)).first()
                if not record:
                    raise HTTPException(status_code=404, detail="Candidate not found")
                
                client = minio_service.get_client()
                try:
                    response = client.get_object(minio_service.MINIO_BUCKET, record.storage_key)
                    is_download = (download == "true" or download == "1")
                    disposition = "attachment" if is_download else "inline"
                    return StreamingResponse(
                        response, 
                        media_type="application/pdf", 
                        headers={"Content-Disposition": f'{disposition}; filename="{record.filename}"'}
                    )
                except Exception as s3_err:
                    raise HTTPException(status_code=404, detail=f"File not found in storage: {s3_err}")
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid candidate UUID")

        # 2. If format == "json", return the JSON data
        if format == "json":
            records = db.query(CandidateRecord).all()
            return JSONResponse(content=[
                {
                    "candidate_id": str(r.candidate_id),
                    "filename": r.filename,
                    "bucket": r.bucket,
                    "storage_key": r.storage_key,
                    "status": r.status,
                    "source": r.source,
                    "external_application_id": r.external_application_id,
                    "linkedin_profile_url": r.linkedin_profile_url,
                    "job_id": r.job_id,
                    "job_title": r.job_title,
                    "sender_name": r.sender_name,
                    "sender_email": r.sender_email,
                    "email_subject": r.email_subject,
                    "received_at": r.received_at.isoformat() if r.received_at else None,
                    "ats_score": r.ats_score,
                    "ai_score": r.ai_score,
                    "ai_report": r.ai_report,
                    "created_at": r.created_at.isoformat(),
                }
                for r in records
            ])

        # 3. Otherwise, return the HTML dashboard
        html_content = """
        <!DOCTYPE html>
        <html lang="fr">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Tableau de bord - CV Ingestion & Planification</title>
            <!-- Google Fonts -->
            <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&display=swap" rel="stylesheet">
            <!-- FontAwesome for Premium Icons -->
            <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
            <style>
                :root {
                    --bg-primary: #0b0f19;
                    --bg-card: rgba(17, 24, 39, 0.7);
                    --border-color: rgba(255, 255, 255, 0.08);
                    --text-primary: #f3f4f6;
                    --text-secondary: #9ca3af;
                    --accent-color: #6366f1;
                    --accent-hover: #4f46e5;
                    --success-bg: rgba(16, 185, 129, 0.15);
                    --success-text: #34d399;
                    --shadow-premium: 0 10px 30px -10px rgba(0, 0, 0, 0.5);
                }

                * {
                    box-sizing: border-box;
                    margin: 0;
                    padding: 0;
                }

                body {
                    font-family: 'Outfit', sans-serif;
                    background-color: var(--bg-primary);
                    background-image: 
                        radial-gradient(at 0% 0%, rgba(99, 102, 241, 0.1) 0px, transparent 50%),
                        radial-gradient(at 100% 0%, rgba(16, 185, 129, 0.05) 0px, transparent 50%);
                    background-attachment: fixed;
                    color: var(--text-primary);
                    min-height: 100vh;
                    display: flex;
                    flex-direction: column;
                    align-items: center;
                    padding: 3rem 1.5rem;
                }

                .container {
                    width: 100%;
                    max-width: 1200px;
                    display: flex;
                    flex-direction: column;
                    gap: 2rem;
                }

                header {
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                    border-bottom: 1px solid var(--border-color);
                    padding-bottom: 1.5rem;
                }

                h1 {
                    font-size: 2rem;
                    font-weight: 700;
                    background: linear-gradient(135deg, #a5b4fc 0%, #6366f1 100%);
                    -webkit-background-clip: text;
                    -webkit-text-fill-color: transparent;
                    display: flex;
                    align-items: center;
                    gap: 0.75rem;
                }

                .tabs {
                    display: flex;
                    gap: 1rem;
                    margin-bottom: 0.5rem;
                }

                .tab-btn {
                    background: transparent;
                    color: var(--text-secondary);
                    border: none;
                    padding: 0.75rem 1.5rem;
                    font-family: inherit;
                    font-weight: 600;
                    font-size: 1rem;
                    cursor: pointer;
                    border-radius: 10px;
                    transition: all 0.2s ease;
                    display: flex;
                    align-items: center;
                    gap: 0.5rem;
                }

                .tab-btn:hover {
                    color: var(--text-primary);
                    background: rgba(255, 255, 255, 0.03);
                }

                .tab-btn.active {
                    color: white;
                    background: var(--accent-color);
                    box-shadow: 0 4px 12px rgba(99, 102, 241, 0.25);
                }

                .tab-content {
                    display: none;
                }

                .tab-content.active {
                    display: block;
                }

                .refresh-btn {
                    background: var(--accent-color);
                    color: white;
                    border: none;
                    padding: 0.6rem 1.2rem;
                    font-family: inherit;
                    font-weight: 500;
                    border-radius: 10px;
                    cursor: pointer;
                    display: flex;
                    align-items: center;
                    gap: 0.5rem;
                    transition: all 0.2s ease;
                    box-shadow: 0 4px 12px rgba(99, 102, 241, 0.3);
                }

                .refresh-btn:hover {
                    background: var(--accent-hover);
                    transform: translateY(-1px);
                }

                .refresh-btn i.spin {
                    animation: spin 1s linear infinite;
                }

                @keyframes spin {
                    100% { transform: rotate(360deg); }
                }

                .dashboard-card {
                    background: var(--bg-card);
                    backdrop-filter: blur(12px);
                    border: 1px solid var(--border-color);
                    border-radius: 16px;
                    padding: 1.5rem;
                    box-shadow: var(--shadow-premium);
                    overflow-x: auto;
                }

                table {
                    width: 100%;
                    border-collapse: collapse;
                    text-align: left;
                }

                th, td {
                    padding: 1rem 1.25rem;
                    border-bottom: 1px solid rgba(255, 255, 255, 0.04);
                }

                th {
                    color: var(--text-secondary);
                    font-weight: 600;
                    font-size: 0.9rem;
                    text-transform: uppercase;
                    letter-spacing: 0.05em;
                }

                tr:last-child td {
                    border-bottom: none;
                }

                tr:hover td {
                    background: rgba(255, 255, 255, 0.02);
                }

                .candidate-name {
                    font-weight: 600;
                    color: var(--text-primary);
                }

                .candidate-email {
                    color: var(--text-secondary);
                    font-size: 0.95rem;
                }

                .status-badge {
                    display: inline-flex;
                    align-items: center;
                    padding: 0.25rem 0.75rem;
                    border-radius: 20px;
                    font-size: 0.85rem;
                    font-weight: 600;
                    background: var(--success-bg);
                    color: var(--success-text);
                    gap: 0.35rem;
                }

                .status-badge::before {
                    content: '';
                    display: block;
                    width: 6px;
                    height: 6px;
                    background-color: var(--success-text);
                    border-radius: 50%;
                }

                .actions {
                    display: flex;
                    gap: 0.75rem;
                    align-items: center;
                }

                .action-btn {
                    display: inline-flex;
                    align-items: center;
                    justify-content: center;
                    width: 38px;
                    height: 38px;
                    border-radius: 10px;
                    cursor: pointer;
                    transition: all 0.2s ease;
                    text-decoration: none;
                }

                .view-btn {
                    background: rgba(99, 102, 241, 0.15);
                    color: #818cf8;
                    border: 1px solid rgba(99, 102, 241, 0.3);
                }

                .view-btn:hover {
                    background: var(--accent-color);
                    color: white;
                    box-shadow: 0 4px 12px rgba(99, 102, 241, 0.2);
                }

                .download-btn {
                    background: rgba(16, 185, 129, 0.15);
                    color: #34d399;
                    border: 1px solid rgba(16, 185, 129, 0.3);
                }

                .download-btn:hover {
                    background: #10b981;
                    color: white;
                    box-shadow: 0 4px 12px rgba(16, 185, 129, 0.2);
                }

                .empty-state {
                    display: flex;
                    flex-direction: column;
                    align-items: center;
                    justify-content: center;
                    padding: 4rem 2rem;
                    color: var(--text-secondary);
                    gap: 1rem;
                }

                .empty-state i {
                    font-size: 3rem;
                    color: rgba(255, 255, 255, 0.1);
                }

                /* Tab - Planification styles */
                .planning-header-card {
                    background: var(--bg-card);
                    backdrop-filter: blur(12px);
                    border: 1px solid var(--border-color);
                    border-radius: 16px;
                    padding: 1.5rem;
                    box-shadow: var(--shadow-premium);
                    display: flex;
                    flex-wrap: wrap;
                    gap: 1.5rem;
                    align-items: flex-end;
                    margin-bottom: 2rem;
                }

                .form-group {
                    display: flex;
                    flex-direction: column;
                    gap: 0.5rem;
                    flex: 2;
                    min-width: 250px;
                }

                .form-group-small {
                    flex: 1;
                    min-width: 120px;
                }

                .form-group label {
                    font-size: 0.9rem;
                    font-weight: 500;
                    color: var(--text-secondary);
                }

                .form-group select, .form-group input {
                    background: rgba(31, 41, 55, 0.5);
                    border: 1px solid var(--border-color);
                    color: var(--text-primary);
                    padding: 0.65rem 1rem;
                    border-radius: 8px;
                    font-family: inherit;
                    font-size: 0.95rem;
                    outline: none;
                    transition: border-color 0.2s;
                }

                .form-group select:focus, .form-group input:focus {
                    border-color: var(--accent-color);
                }

                .plan-btn {
                    background: var(--accent-color);
                    color: white;
                    border: none;
                    padding: 0.65rem 1.5rem;
                    font-family: inherit;
                    font-weight: 600;
                    border-radius: 8px;
                    cursor: pointer;
                    display: flex;
                    align-items: center;
                    gap: 0.5rem;
                    transition: all 0.2s ease;
                    box-shadow: 0 4px 12px rgba(99, 102, 241, 0.3);
                    height: 42px;
                }

                .plan-btn:hover {
                    background: var(--accent-hover);
                    transform: translateY(-1px);
                }

                .planning-columns {
                    display: grid;
                    grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
                    gap: 1.5rem;
                    width: 100%;
                }

                .column-card {
                    background: var(--bg-card);
                    backdrop-filter: blur(12px);
                    border: 1px solid var(--border-color);
                    border-radius: 16px;
                    padding: 1.5rem;
                    box-shadow: var(--shadow-premium);
                    display: flex;
                    flex-direction: column;
                    gap: 1.25rem;
                    min-height: 450px;
                }

                .column-title {
                    font-size: 1.15rem;
                    font-weight: 600;
                    padding-bottom: 0.75rem;
                    border-bottom: 2px solid rgba(255, 255, 255, 0.05);
                    display: flex;
                    align-items: center;
                    gap: 0.5rem;
                }

                .junior-col .column-title {
                    color: #60a5fa;
                    border-bottom-color: rgba(96, 165, 250, 0.3);
                }

                .mid-col .column-title {
                    color: #fb923c;
                    border-bottom-color: rgba(251, 146, 60, 0.3);
                }

                .senior-col .column-title {
                    color: #34d399;
                    border-bottom-color: rgba(52, 211, 153, 0.3);
                }

                .candidate-list {
                    display: flex;
                    flex-direction: column;
                    gap: 1rem;
                    flex: 1;
                }

                .candidate-plan-card {
                    background: rgba(31, 41, 55, 0.4);
                    border: 1px solid rgba(255, 255, 255, 0.05);
                    border-radius: 12px;
                    padding: 1.15rem;
                    display: flex;
                    flex-direction: column;
                    gap: 0.75rem;
                    transition: all 0.2s ease;
                }

                .candidate-plan-card:hover {
                    border-color: rgba(255, 255, 255, 0.1);
                    transform: translateY(-2px);
                    box-shadow: 0 4px 15px rgba(0,0,0,0.3);
                }

                .card-header {
                    display: flex;
                    justify-content: space-between;
                    align-items: flex-start;
                }

                .card-name {
                    font-weight: 600;
                    font-size: 1.05rem;
                }

                .card-score {
                    font-size: 0.85rem;
                    font-weight: 700;
                    padding: 0.15rem 0.5rem;
                    border-radius: 6px;
                    background: rgba(99, 102, 241, 0.15);
                    color: #818cf8;
                }

                .card-details {
                    display: flex;
                    flex-direction: column;
                    gap: 0.4rem;
                    font-size: 0.9rem;
                    color: var(--text-secondary);
                }

                .card-detail-item {
                    display: flex;
                    align-items: center;
                    gap: 0.5rem;
                }

                .card-detail-item i {
                    width: 16px;
                    text-align: center;
                    color: var(--accent-color);
                }

                .slots-list {
                    margin-top: 0.25rem;
                    font-size: 0.85rem;
                    background: rgba(0, 0, 0, 0.25);
                    border-radius: 6px;
                    padding: 0.5rem;
                    display: flex;
                    flex-direction: column;
                    gap: 0.35rem;
                }

                .slot-item {
                    display: flex;
                    align-items: center;
                    gap: 0.35rem;
                    color: #cbd5e1;
                }

                .slot-item i {
                    font-size: 0.75rem;
                    color: var(--success-text);
                }

                .card-actions {
                    display: flex;
                    gap: 0.5rem;
                    margin-top: 0.5rem;
                }

                .invitation-btn {
                    flex: 1;
                    background: rgba(255, 255, 255, 0.04);
                    color: var(--text-primary);
                    border: 1px solid var(--border-color);
                    padding: 0.5rem;
                    border-radius: 6px;
                    font-family: inherit;
                    font-size: 0.85rem;
                    font-weight: 500;
                    cursor: pointer;
                    transition: all 0.2s;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    gap: 0.35rem;
                }

                .invitation-btn:hover {
                    background: rgba(255, 255, 255, 0.08);
                }

                .invitation-area {
                    display: none;
                    flex-direction: column;
                    gap: 0.75rem;
                    background: rgba(0, 0, 0, 0.35);
                    border-radius: 8px;
                    padding: 0.75rem;
                    margin-top: 0.5rem;
                    border: 1px solid rgba(255, 255, 255, 0.04);
                }

                .invitation-box {
                    display: flex;
                    flex-direction: column;
                    gap: 0.35rem;
                }

                .invitation-box-title {
                    font-size: 0.75rem;
                    text-transform: uppercase;
                    font-weight: 700;
                    color: var(--text-secondary);
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                }

                .copy-link {
                    cursor: pointer;
                    color: var(--accent-color);
                    text-transform: none;
                    font-weight: 600;
                }

                .copy-link:hover {
                    text-decoration: underline;
                }

                .invitation-text {
                    width: 100%;
                    height: 100px;
                    background: rgba(17, 24, 39, 0.8);
                    border: 1px solid rgba(255, 255, 255, 0.05);
                    border-radius: 6px;
                    color: #cbd5e1;
                    font-family: monospace;
                    font-size: 0.8rem;
                    padding: 0.5rem;
                    resize: none;
                    outline: none;
                }

                .loader {
                    display: flex;
                    flex-direction: column;
                    align-items: center;
                    justify-content: center;
                    padding: 4rem;
                    gap: 1rem;
                    color: var(--text-secondary);
                }

                .loader i {
                    font-size: 2.5rem;
                    color: var(--accent-color);
                    animation: spin 1s linear infinite;
                }

                .no-candidates-msg {
                    color: var(--text-secondary);
                    font-size: 0.9rem;
                    font-style: italic;
                    text-align: center;
                    padding: 3rem 0;
                }

                /* Responsive design */
                @media (max-width: 768px) {
                    body {
                        padding: 1.5rem 1rem;
                    }
                    h1 {
                        font-size: 1.6rem;
                    }
                    th, td {
                        padding: 0.75rem;
                    }
                }
            </style>
        </head>
        <body>
            <div class="container">
                <header>
                    <h1><i class="fa-solid fa-graduation-cap"></i> Recrutement IA Dashboard</h1>
                    <div class="tabs">
                        <button class="tab-btn active" onclick="switchTab('candidates-tab')"><i class="fa-solid fa-users"></i> Candidatures</button>
                        <button class="tab-btn" onclick="switchTab('interviews-tab')"><i class="fa-solid fa-calendar-check"></i> Planification</button>
                    </div>
                </header>

                <!-- TAB 1: Candidates list -->
                <div id="candidates-tab" class="tab-content active">
                    <div style="display: flex; justify-content: flex-end; margin-bottom: 1rem;">
                        <button class="refresh-btn" onclick="fetchCandidates()"><i id="refresh-icon" class="fa-solid fa-rotate"></i> Actualiser</button>
                    </div>
                    <div class="dashboard-card">
                        <table id="candidates-table">
                            <thead>
                                <tr>
                                    <th>Nom</th>
                                    <th>Email</th>
                                    <th>Source</th>
                                    <th>Objet / Titre</th>
                                    <th>ReÃ§u le</th>
                                    <th>Statut</th>
                                    <th>Actions</th>
                                </tr>
                            </thead>
                            <tbody id="candidates-body">
                                <!-- Data injected dynamically -->
                            </tbody>
                        </table>
                        <div id="empty-state" class="empty-state" style="display: none;">
                            <i class="fa-solid fa-inbox"></i>
                            <p>Aucun CV n'a Ã©tÃ© reÃ§u pour le moment.</p>
                        </div>
                    </div>
                </div>

                <!-- TAB 2: Interview Planner -->
                <div id="interviews-tab" class="tab-content">
                    <div class="planning-header-card">
                        <div class="form-group">
                            <label for="job-select">SÃ©lectionner un poste :</label>
                            <select id="job-select">
                                <option value="">Chargement des postes...</option>
                            </select>
                        </div>
                        <div class="form-group form-group-small">
                            <label for="min-score-input">Score minimum (%) :</label>
                            <input type="number" id="min-score-input" value="65" min="0" max="100">
                        </div>
                        <button class="plan-btn" onclick="planInterviews()"><i class="fa-solid fa-wand-magic-sparkles"></i> Planifier les Entretiens</button>
                    </div>

                    <!-- Loader -->
                    <div id="planning-loader" class="loader" style="display: none;">
                        <i class="fa-solid fa-circle-notch"></i>
                        <p>Calcul des plans d'entretiens et application des rÃ¨gles...</p>
                    </div>

                    <!-- 3 Columns Layout -->
                    <div class="planning-columns" id="planning-results" style="display: none;">
                        <!-- JUNIORS -->
                        <div class="column-card junior-col">
                            <h3 class="column-title"><i class="fa-solid fa-seedling"></i> Juniors</h3>
                            <div class="candidate-list" id="junior-candidates"></div>
                        </div>

                        <!-- MID-LEVELS -->
                        <div class="column-card mid-col">
                            <h3 class="column-title"><i class="fa-solid fa-user-tie"></i> Mid-levels</h3>
                            <div class="candidate-list" id="mid-candidates"></div>
                        </div>

                        <!-- SENIORS / COMPLEXES -->
                        <div class="column-card senior-col">
                            <h3 class="column-title"><i class="fa-solid fa-crown"></i> Seniors / Complexes</h3>
                            <div class="candidate-list" id="senior-candidates"></div>
                        </div>
                    </div>
                </div>
            </div>

            <script>
                async function fetchCandidates() {
                    const icon = document.getElementById('refresh-icon');
                    if (icon) icon.classList.add('spin');
                    
                    try {
                        const response = await fetch('/v1/candidates?format=json');
                        const data = await response.json();
                        
                        const tbody = document.getElementById('candidates-body');
                        const emptyState = document.getElementById('empty-state');
                        const table = document.getElementById('candidates-table');
                        
                        tbody.innerHTML = '';
                        
                        if (!data || data.length === 0) {
                            table.style.display = 'none';
                            emptyState.style.display = 'flex';
                        } else {
                            table.style.display = 'table';
                            emptyState.style.display = 'none';
                            
                            // Sort by created_at descending (newest first)
                            data.sort((a, b) => new Date(b.created_at) - new Date(a.created_at));
                            
                            data.forEach(c => {
                                const dateStr = new Date(c.created_at).toLocaleString('fr-FR', {
                                    day: '2-digit',
                                    month: '2-digit',
                                    year: 'numeric',
                                    hour: '2-digit',
                                    minute: '2-digit'
                                });
                                
                                const sourceLabel = c.source ? c.source : 'gmail';
                                const sourceIcon = sourceLabel.toLowerCase() === 'linkedin' ? '<i class="fa-brands fa-linkedin" style="color: #0a66c2;"></i>' : '<i class="fa-solid fa-envelope" style="color: #ea4335;"></i>';
                                
                                const tr = document.createElement('tr');
                                tr.innerHTML = `
                                    <td class="candidate-name">${c.sender_name || 'Inconnu'}</td>
                                    <td class="candidate-email">${c.sender_email || 'Inconnu'}</td>
                                    <td>${sourceIcon} <span style="text-transform: capitalize; font-size: 0.9em; color: var(--text-secondary);">${sourceLabel}</span></td>
                                    <td>${c.job_title || c.email_subject || 'Aucun objet'}</td>
                                    <td>${dateStr}</td>
                                    <td><span class="status-badge">${c.status}</span></td>
                                    <td class="actions">
                                        <a href="/v1/candidates?candidate_id=${c.candidate_id}" target="_blank" class="action-btn view-btn" title="Visualiser le CV"><i class="fa-solid fa-eye"></i></a>
                                        <a href="/v1/candidates?candidate_id=${c.candidate_id}&download=true" class="action-btn download-btn" title="TÃ©lÃ©charger le CV"><i class="fa-solid fa-download"></i></a>
                                    </td>
                                `;
                                tbody.appendChild(tr);
                            });
                        }
                    } catch (error) {
                        console.error('Error fetching candidates:', error);
                    } finally {
                        if (icon) {
                            setTimeout(() => {
                                icon.classList.remove('spin');
                            }, 500);
                        }
                    }
                }

                async function fetchJobs() {
                    try {
                        const response = await fetch('/v1/jobs');
                        const data = await response.json();
                        
                        const select = document.getElementById('job-select');
                        select.innerHTML = '';
                        
                        if (!data || data.length === 0) {
                            select.innerHTML = '<option value="">Aucun poste trouvÃ©</option>';
                            return;
                        }
                        
                        data.forEach(j => {
                            const opt = document.createElement('option');
                            opt.value = j.job_id;
                            opt.textContent = `${j.title} (${j.location || 'Casablanca'})`;
                            select.appendChild(opt);
                        });
                    } catch (err) {
                        console.error('Error fetching jobs:', err);
                    }
                }

                async function planInterviews() {
                    const jobId = document.getElementById('job-select').value;
                    const minScore = parseFloat(document.getElementById('min-score-input').value) || 65.0;
                    
                    if (!jobId) {
                        alert('Veuillez sÃ©lectionner un poste.');
                        return;
                    }
                    
                    const resultsContainer = document.getElementById('planning-results');
                    const loader = document.getElementById('planning-loader');
                    
                    resultsContainer.style.display = 'none';
                    loader.style.display = 'flex';
                    
                    try {
                        const response = await fetch('http://localhost:8001/v1/plan-interviews', {
                            method: 'POST',
                            headers: {
                                'Content-Type': 'application/json'
                            },
                            body: JSON.stringify({
                                job_id: jobId,
                                min_score: minScore,
                                recruiter_calendar: []
                            })
                        });
                        
                        const data = await response.json();
                        
                        const juniorList = document.getElementById('junior-candidates');
                        const midList = document.getElementById('mid-candidates');
                        const seniorList = document.getElementById('senior-candidates');
                        
                        juniorList.innerHTML = '';
                        midList.innerHTML = '';
                        seniorList.innerHTML = '';
                        
                        const plan = data.plan || [];
                        
                        let juniorCount = 0;
                        let midCount = 0;
                        let seniorCount = 0;
                        
                        plan.forEach(item => {
                            const card = document.createElement('div');
                            card.className = 'candidate-plan-card';
                            
                            // Format proposed slots
                            let slotsHtml = '';
                            if (item.slots && item.slots.length > 0) {
                                slotsHtml = '<div class="slots-list">';
                                item.slots.forEach(slot => {
                                    const d = new Date(slot).toLocaleString('fr-FR', {
                                        day: '2-digit', month: '2-digit', year: 'numeric',
                                        hour: '2-digit', minute: '2-digit'
                                    });
                                    slotsHtml += `<div class="slot-item"><i class="fa-solid fa-clock"></i> ${d}</div>`;
                                });
                                slotsHtml += '</div>';
                            }
                            
                            // Format type icon
                            let formatIcon = 'fa-video';
                            const fmt = item.format.toLowerCase();
                            if (fmt.includes('prÃ©sentiel') || fmt.includes('presentiel')) {
                                formatIcon = 'fa-building';
                            } else if (fmt.includes('tÃ©lÃ©phone') || fmt.includes('telephone')) {
                                formatIcon = 'fa-phone';
                            }
                            
                            const cardId = `inv-card-${item.candidate_id}`;
                            card.innerHTML = `
                                <div class="card-header">
                                    <div class="card-name">${item.name || 'Candidat'}</div>
                                    <div class="card-score">${item.score}%</div>
                                </div>
                                <div class="card-details">
                                    <div class="card-detail-item"><i class="fa-solid fa-hashtag"></i> Rang : #${item.rank}</div>
                                    <div class="card-detail-item"><i class="fa-solid fa-comments"></i> ${item.nb_interviews} entretien(s)</div>
                                    <div class="card-detail-item"><i class="fa-solid ${formatIcon}"></i> Format : ${item.format}</div>
                                    <div class="card-detail-item"><i class="fa-solid fa-map-location-dot"></i> ${item.location_details}</div>
                                </div>
                                ${slotsHtml}
                                <div class="card-actions">
                                    <button class="invitation-btn" onclick="toggleInvitation('${cardId}')"><i class="fa-solid fa-envelope-open-text"></i> Voir les invitations</button>
                                </div>
                                <div class="invitation-area" id="${cardId}">
                                    <div class="invitation-box">
                                        <div class="invitation-box-title">Invitation Candidat <span class="copy-link" onclick="copyText('${cardId}-cand')">Copier</span></div>
                                        <textarea class="invitation-text" id="${cardId}-cand" readonly>${item.invitation_candidat}</textarea>
                                    </div>
                                    <div class="invitation-box">
                                        <div class="invitation-box-title">Invitation Recruteur <span class="copy-link" onclick="copyText('${cardId}-recr')">Copier</span></div>
                                        <textarea class="invitation-text" id="${cardId}-recr" readonly>${item.invitation_recruteur}</textarea>
                                    </div>
                                </div>
                            `;
                            
                            const lvl = (item.level || 'MID-LEVEL').toUpperCase();
                            if (lvl === 'JUNIOR') {
                                juniorList.appendChild(card);
                                juniorCount++;
                            } else if (lvl === 'SENIOR') {
                                seniorList.appendChild(card);
                                seniorCount++;
                            } else {
                                midList.appendChild(card);
                                midCount++;
                            }
                        });
                        
                        if (juniorCount === 0) juniorList.innerHTML = '<div class="no-candidates-msg">Aucun junior qualifiÃ©</div>';
                        if (midCount === 0) midList.innerHTML = '<div class="no-candidates-msg">Aucun mid-level qualifiÃ©</div>';
                        if (seniorCount === 0) seniorList.innerHTML = '<div class="no-candidates-msg">Aucun senior qualifiÃ©</div>';
                        
                        resultsContainer.style.display = 'grid';
                    } catch (err) {
                        alert("Erreur lors du calcul du plan d'entretiens : " + err.message);
                    } finally {
                        loader.style.display = 'none';
                    }
                }

                function toggleInvitation(id) {
                    const el = document.getElementById(id);
                    if (el.style.display === 'flex') {
                        el.style.display = 'none';
                    } else {
                        el.style.display = 'flex';
                    }
                }

                function copyText(id) {
                    const txt = document.getElementById(id);
                    txt.select();
                    document.execCommand('copy');
                    alert('Texte copiÃ© !');
                }

                function switchTab(tabId) {
                    document.querySelectorAll('.tab-content').forEach(el => el.classList.remove('active'));
                    document.querySelectorAll('.tab-btn').forEach(el => el.classList.remove('active'));
                    
                    document.getElementById(tabId).classList.add('active');
                    
                    if (tabId === 'candidates-tab') {
                        document.querySelector('button[onclick*="candidates-tab"]').classList.add('active');
                    } else {
                        document.querySelector('button[onclick*="interviews-tab"]').classList.add('active');
                        fetchJobs();
                    }
                }

                // Load data on page load
                window.onload = fetchCandidates;
            </script>
        </body>
        </html>
        """
        return HTMLResponse(content=html_content)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    finally:
        db.close()


@app.get(
    "/v1/jobs",
    summary="Get all job needs",
    tags=["Recrutement & Offres"],
)
async def get_jobs():
    db = SessionLocal()
    try:
        jobs = db.query(JobNeedRecord).all()
        return [
            {
                "job_id": j.job_id,
                "title": j.title,
                "location": j.location,
            }
            for j in jobs
        ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()


# Load the Sentence Transformer model globally to avoid reloading on each request
ats_model = SentenceTransformer('sentence-transformers/all-mpnet-base-v2')

def extract_pdf_text(file_bytes: bytes) -> str:
    try:
        # pdfminer expects a file-like object
        extracted_text = extract_text(io.BytesIO(file_bytes))
        return extracted_text
    except Exception as e:
        raise Exception(f"Could not extract text from the PDF file: {str(e)}")

def calculate_similarity_bert(text1: str, text2: str) -> float:
    # Encode the texts directly to embeddings
    embeddings1 = ats_model.encode([text1])
    embeddings2 = ats_model.encode([text2])
    
    # Calculate cosine similarity
    similarity = cosine_similarity(embeddings1, embeddings2)[0][0]
    return float(similarity)

def get_report(resume: str, job_desc: str, ats_score: float) -> tuple[str, list[str], dict]:
    client = Groq(api_key=api_key)

    ats_score_percentage = f"{ats_score * 100:.2f}%"

    # HR Recruiter-focused prompt
    prompt = f"""You are a Senior HR Recruitment Analyst working for an AI-powered recruitment platform.

Your role is to assist recruiters in evaluating candidates against a job description.

You will receive:

1. Candidate Resume
2. Job Description
3. ATS Similarity Score

Your task is to perform a recruitment assessment.

IMPORTANT RULES:

* Speak ONLY to the recruiter.
* Do NOT provide advice to improve the resume.
* Do NOT tell the candidate what to add or modify.
* Do NOT suggest certifications or resume improvements.
* Focus only on hiring suitability.
* Be objective and factual.
* Ignore age, gender, nationality, ethnicity, religion and other protected attributes.
* Do not invent experience that is not explicitly mentioned in the CV.

For each criterion below, assign a score from 1 to 5:

1. Technical Skills Match
2. Professional Experience Match
3. Education Match
4. Language Match
5. Seniority Match

Use:
✅ = Strong Match
⚠️ = Partial Match
❌ = Weak Match

Return your response EXACTLY as a JSON object with THREE keys:
1. "report": A string containing the FULL markdown report exactly in the format below.
2. "suggested_questions": A JSON array of strings, containing ONLY the interview questions generated.
3. "parsed_data": A JSON object extracting basic metadata exactly as described below.

FORMAT FOR THE "parsed_data" OBJECT:
Must contain these EXACT keys based ONLY on the CV (do not invent):
- "name": string or null
- "email": string or null
- "phone": string or null
- "current_position": string (Dernier poste occupé) or null
- "current_company": string (Entreprise du dernier poste) or null
- "education": string (Diplôme le plus élevé obtenu) or null
- "experience_years": integer (Nombre total d'années d'expérience calculé depuis le CV, 0 si non specifié)
- "languages": array of strings or []
- "skills": array of strings (only explicitly mentioned technical skills) or []
- "niveau": string (JUNIOR (0-2 ans) / MID-LEVEL (3-6 ans) / SENIOR (7+ ans))
- "domaine": string (IT / Finance / RH / Marketing / Juridique / Commercial / Logistique / Sante / Industrie / Education / Autre)

FORMAT FOR THE "report" STRING:

### Evaluation Criteria

1. Technical Skills Match: X/5 [ICON]
   Brief explanation.

2. Professional Experience Match: X/5 [ICON]
   Brief explanation.

3. Education Match: X/5 [ICON]
   Brief explanation.

4. Language Match: X/5 [ICON]
   Brief explanation.

5. Seniority Match: X/5 [ICON]
   Brief explanation.

### Candidate Strengths

* Strength 1
* Strength 2
* Strength 3

### Candidate Gaps

* Gap 1
* Gap 2
* Gap 3

### Interview Questions

* Question 1
* Question 2
* Question 3

### Recruiter Recommendation

Choose one:

ðŸŸ¢ Strongly Recommend
ðŸŸ¡ Recommend with Reservations
ðŸ”´ Not Recommended

Provide a concise recruiter-focused justification (3-5 sentences) explaining explicitly and objectively:
- If recommended: Why they are recommended (highlighting key achievements or perfect alignment with core requirements).
- If not recommended or recommended with reservations: Why they are not recommended or have reservations (highlighting critical missing skills, experience gaps, or mismatch with core expectations).

IMPORTANT:
Never provide resume improvement suggestions.
Never speak directly to the candidate.
Never say "you should improve your CV".
Only help the recruiter make a hiring decision.

---

### Inputs:
1. Candidate Resume:
{resume}

2. Job Description:
{job_desc}

3. ATS Similarity Score:
{ats_score_percentage}

---

FINAL INSTRUCTION â€” MANDATORY:

At the very end of your response, always add a section titled exactly:

### Scoring Justification

This section must contain a maximum of 3 sentences. Write it in the same language as the job description.

This section must explain the REASONING behind the scores, not only list matched or missing criteria.

Your 3 sentences must answer these questions:
- Sentence 1: Why is the ATS score of {ats_score_percentage} high, medium or low? Explain the semantic alignment or mismatch between the candidate's overall profile and the job's domain. Mention what in the CV pulled the score up or down.
- Sentence 2: Why is the AI score high, medium or low? Explain which candidate elements (skills, experience, education) increased the score and which critical job requirements were absent or weak in the CV, reducing the score.
- Sentence 3: Why is the final recommendation (Recommended / Manual Review / Not Recommended) logically consistent with both scores? Connect the candidate's actual strengths and gaps to the core needs of the position.

âŒ BAD (do not do this):
"The profile does not match because SAP FICO skills are missing."

âœ… GOOD (do this):
"The ATS score is low because the CV is mainly oriented toward software development and AI projects, while the job description is centered on SAP FICO finance consulting. The AI score is also low because the candidate does not show evidence of SAP FI/CO, S/4HANA, accounting processes or senior consulting experience, which are core requirements for the role. Therefore, the non-recommendation is logical because the candidate's strengths are technical development skills, but they do not address the business and functional expertise required by this position."

Strict rules:
- Do NOT simply say "the profile matches" or "the profile does not match" â€” explain WHY.
- Do NOT list criteria without explaining their impact on the score.
- Do NOT invent skills or experience not explicitly present in the CV.
- Do NOT recalculate or modify the ATS score ({ats_score_percentage}).
- Do NOT use discriminatory criteria (age, gender, nationality, religion, family situation, appearance, personal address).
- Base the justification only on the CV, the job description, the ATS score, the AI score, and the evaluation already produced above.
- Keep the tone professional and clear for an HR recruiter.
"""

    try:
        chat_completion = client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model="openai/gpt-oss-20b",
            max_tokens=4000
        )
    except Exception as e:
        if "429" in str(e) or "rate_limit" in str(e).lower():
            print(f"[WARN] Groq 429 Rate Limit hit. Falling back.")
            chat_completion = client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model="openai/gpt-oss-20b",
                max_tokens=4000
            )
        else:
            raise e
    import json
    raw_response = chat_completion.choices[0].message.content or "{}"
    # Clean potential markdown JSON formatting
    raw_response = raw_response.strip()
    if raw_response.startswith("```json"):
        raw_response = raw_response[7:]
    if raw_response.startswith("```"):
        raw_response = raw_response[3:]
    if raw_response.endswith("```"):
        raw_response = raw_response[:-3]
    raw_response = raw_response.strip()
    
    try:
        parsed_response = json.loads(raw_response)
        return (
            parsed_response.get("report", raw_response), 
            parsed_response.get("suggested_questions", []),
            parsed_response.get("parsed_data", {})
        )
    except Exception as e:
        print(f"Failed to parse JSON from AI report: {e}")
        return raw_response, [], {}

def extract_scores(text: str) -> list[float]:
    # Regular expression pattern to find scores in the format x/5
    pattern = r'(\d+(?:\.\d+)?)/5'
    matches = re.findall(pattern, text)
    scores = [float(match) for match in matches]
    return scores

class ScoreResponse(BaseModel):
    ats_similarity_score_percentage: float
    ai_average_score_percentage: float
    ai_analysis_report: str
    candidate_id: Optional[str] = None
    job_id: Optional[str] = None
    parsed_data: Optional[dict] = None
    suggested_questions: Optional[list[str]] = None

@app.post("/v1/parse-cv", response_model=CandidateSchema, summary="Extract and parse a candidate's resume into structured JSON")
async def parse_cv_endpoint(
    resume_file: UploadFile = File(..., description="The candidate's CV (PDF, DOCX, or Image)")
):
    try:
        file_bytes = await resume_file.read()
        filename = resume_file.filename
        content_type = resume_file.content_type
        
        parsed_data = process_cv(file_bytes, filename, content_type)
        return parsed_data
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/v1/score_candidate", response_model=ScoreResponse, summary="Score a candidate's resume")
async def score_candidate(
    resume_file: UploadFile = File(..., description="The candidate's CV in PDF format"),
    job_description: str = Form(..., description="The textual job description"),
    job_title: Optional[str] = Form(None, description="Titre du poste (optionnel)"),
    sender_name: Optional[str] = Form(None, description="Nom du candidat (optionnel)"),
    sender_email: Optional[str] = Form(None, description="Email du candidat (optionnel)"),
    job_id: Optional[str] = Form(None, description="ID du poste (optionnel, pour lier le candidat Ã  ce poste)"),
):
    # 1. Validate file type
    if not resume_file.filename.endswith(".pdf") and resume_file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="Uploaded file must be a PDF")
    
    # Read the file contents
    file_bytes = await resume_file.read()
    
    # 2. Extract text from PDF
    try:
        resume_text = extract_pdf_text(file_bytes)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    if not resume_text.strip():
        raise HTTPException(status_code=400, detail="The uploaded PDF appears to be empty or unreadable.")
    
    # 3. Calculate Similarity Score
    try:
        ats_score_raw = calculate_similarity_bert(resume_text, job_description)
        ats_score_percentage = round(ats_score_raw * 100, 2)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to calculate similarity score: {str(e)}")

    # 4. Generate AI Report
    try:
        report, suggested_questions, parsed_data_raw = get_report(resume_text, job_description, ats_score_raw)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate AI analysis report: {str(e)}")
    
    # 5. Extract average score from AI report
    report_scores = extract_scores(report)
    ai_avg_score = sum(report_scores) / (5 * len(report_scores)) if report_scores else 0
    ai_avg_score_percentage = round(ai_avg_score * 100, 2)

    # 6. âœ… STOCKER EN BDD pour que le CV apparaisse dans la planification
    candidate_id_saved = None
    try:
        if job_id:
            job_id_auto = job_id
        else:
            import secrets as _sec
            job_id_auto = f"job-score-{_sec.token_hex(4)}"
        db_save = SessionLocal()
        try:
            # CrÃ©er le job si pas existant
            existing_job = db_save.query(JobNeedRecord).filter(JobNeedRecord.job_id == job_id_auto).first()
            if not existing_job:
                db_save.add(JobNeedRecord(
                    job_id=job_id_auto,
                    title=job_title or "Poste scorÃ©",
                    raw_description=job_description,
                    status="ACTIVE",
                ))
                db_save.flush()

            # Stocker le CV dans MinIO
            filename = resume_file.filename or "cv.pdf"
            cand_uuid = uuid.uuid4()
            storage_key = minio_service.upload_cv(
                file_bytes=file_bytes,
                job_id=job_id_auto,
                candidate_id=str(cand_uuid),
                filename=filename,
                sender_name=sender_name or "",
                sender_email=sender_email or "",
                source="score_candidate",
            )

            # CrÃ©er le record candidat avec score dÃ©jÃ  calculÃ©
            import hashlib
            file_hash = hashlib.md5(file_bytes).hexdigest()
            record = CandidateRecord(
                candidate_id=cand_uuid,
                job_id=job_id_auto,
                filename=filename,
                bucket=minio_service.MINIO_BUCKET,
                storage_key=storage_key,
                source="score_candidate",
                sender_name=sender_name or "",
                sender_email=sender_email or "",
                status="PARSED",
                ats_score=ats_score_percentage,
                ai_score=ai_avg_score_percentage,
                ai_report=report,
            )

            # Recuperer les informations extraites depuis le rapport generé
            parsed_data = parsed_data_raw if isinstance(parsed_data_raw, dict) else {}
            record.parsed_json = parsed_data

            parsed_data_response = {
                "name": parsed_data.get("name") or None,
                "email": parsed_data.get("email") or None,
                "phone": parsed_data.get("phone") or None,
                "current_position": parsed_data.get("current_position") or None,
                "current_company": parsed_data.get("current_company") or None,
                "education": parsed_data.get("education") or None,
                "experience_years": parsed_data.get("experience_years") or 0,
                "languages": parsed_data.get("languages") or [],
                "skills": parsed_data.get("skills") or []
            }

            # Extraire domaine et niveau pour la BDD
            niveau_v = str(parsed_data.get("niveau", "")).strip().upper()
            if "JUNIOR" in niveau_v:
                record.niveau_detecte = "JUNIOR"
            elif "SENIOR" in niveau_v:
                record.niveau_detecte = "SENIOR"
            elif "MID" in niveau_v:
                record.niveau_detecte = "MID-LEVEL"

            domaine_v = str(parsed_data.get("domaine", "")).strip().upper()
            if domaine_v:
                record.domaine = normalize_domain(domaine_v)

            # Nom depuis le JSON si pas fourni
            if not record.sender_name:
                record.sender_name = parsed_data.get("name") or ""
            if not record.sender_email:
                record.sender_email = parsed_data.get("email") or ""

            db_save.add(record)
            db_save.commit()
            candidate_id_saved = str(record.candidate_id)
            print(f"[SCORE] CV sauvegarde en BDD : {candidate_id_saved} | score={ai_avg_score_percentage}% | domaine={record.domaine} | niveau={record.niveau_detecte}")
        except Exception as db_err:
            db_save.rollback()
            print(f"[SCORE] Erreur sauvegarde BDD : {db_err}")
            raise HTTPException(status_code=500, detail=f"Sauvegarde en base de donnÃ©es Ã©chouÃ©e : {db_err}")
        finally:
            db_save.close()
    except Exception as store_err:
        print(f"[SCORE] Erreur stockage : {store_err}")
        if isinstance(store_err, HTTPException):
            raise
        raise HTTPException(status_code=500, detail=f"Stockage ou exÃ©cution de base de donnÃ©es Ã©chouÃ©e : {store_err}")

    return ScoreResponse(
        ats_similarity_score_percentage=ats_score_percentage,
        ai_average_score_percentage=ai_avg_score_percentage,
        ai_analysis_report=report,
        candidate_id=candidate_id_saved,
        job_id=job_id_auto,
        parsed_data=parsed_data_response,
        suggested_questions=suggested_questions
    )



