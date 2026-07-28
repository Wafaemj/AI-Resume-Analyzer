"""
Configuration centrale du microservice mercure_ia_interview.

Ce module expose les paramètres de configuration lus depuis les variables
d'environnement (ou fichier .env) via pydantic-settings.

Example:
    from app.core.config import settings

    print(settings.app_name)
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Résolution robuste des chemins pour credentials et token.json
# On cherche d'abord dans mercure_ia_interview, puis dans AI-Resume-Analyzer
_CURRENT_DIR = Path(__file__).resolve().parent
_APP_DIR = _CURRENT_DIR.parent
_MERCURE_DIR = _APP_DIR.parent
_PROJECT_ROOT = _MERCURE_DIR.parent

# Chemins possibles
_LOCAL_CREDS = _MERCURE_DIR / "credentials.json"
_GLOBAL_CREDS = _PROJECT_ROOT / "credentials.json"
_LOCAL_TOKEN = _MERCURE_DIR / "token.json"
_GLOBAL_TOKEN = _PROJECT_ROOT / "token.json"

# Sélection du bon chemin (s'il existe localement, on le prend, sinon on pointe sur le global)
_GOOGLE_CREDENTIALS_PATH: str = str(_LOCAL_CREDS if _LOCAL_CREDS.exists() else _GLOBAL_CREDS)
_GOOGLE_TOKEN_PATH: str = str(_LOCAL_TOKEN if _LOCAL_TOKEN.exists() else _GLOBAL_TOKEN)


class Settings(BaseSettings):
    """Paramètres de configuration de l'application.

    Attributes:
        app_name: Nom de l'application affiché dans le Swagger.
        app_version: Version sémantique du microservice.
        app_description: Description Swagger du microservice.
        environment: Environnement d'exécution (development | staging | production).
        debug: Active le mode debug de FastAPI.
        log_level: Niveau de log (DEBUG | INFO | WARNING | ERROR | CRITICAL).
        api_prefix: Préfixe de version pour toutes les routes.
        max_slots: Nombre maximum de créneaux à assigner par entretien.
        score_threshold_high: Seuil haut pour réduire le nombre d'entretiens (> seuil => 1 entretien si junior).
        score_threshold_mid_low: Seuil bas de la plage intermédiaire.
        score_threshold_mid_high: Seuil haut de la plage intermédiaire.
        contact_email: Email de contact exposé dans le Swagger.
    """

    model_config = SettingsConfigDict(
        env_file=str(_PROJECT_ROOT / ".env"),
        env_prefix="MERCURE_INTERVIEW_",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ────────────────────────────────────────────────────────────
    app_name: str = Field(
        default="Mercure Pulse HR — Interview Planner",
        description="Nom de l'application.",
    )
    app_version: str = Field(default="1.0.0", description="Version sémantique.")
    app_description: str = Field(
        default=(
            "Microservice FastAPI de planification intelligente d'entretiens RH. "
            "Phase 1 — Planification automatique. "
            "Phase 2 — Création d'entretien avec Google Meet intégré."
        ),
        description="Description Swagger.",
    )
    environment: Literal["development", "staging", "production"] = Field(
        default="development",
        description="Environnement d'exécution.",
    )
    debug: bool = Field(default=False, description="Mode debug FastAPI.")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO",
        description="Niveau de log.",
    )

    # ── API ────────────────────────────────────────────────────────────────────
    api_prefix: str = Field(
        default="/v1",
        description="Préfixe de version pour toutes les routes API.",
    )

    # ── Base de données ────────────────────────────────────────────────────────
    database_url: str = Field(
        default="postgresql+psycopg2://mercure:mercure123@localhost:5434/mercure_cv",
        description="URL de connexion à la base de données PostgreSQL.",
    )

    # ── Règles métier ──────────────────────────────────────────────────────────
    max_slots: int = Field(
        default=3,
        ge=1,
        description=(
            "Nombre maximum de créneaux à assigner par entretien. "
            "Correspond à MAX_SLOTS dans les règles métier."
        ),
    )
    score_threshold_high: float = Field(
        default=80.0,
        ge=0.0,
        le=100.0,
        description="Score au-delà duquel un junior passe à 1 entretien.",
    )
    score_threshold_mid_low: float = Field(
        default=65.0,
        ge=0.0,
        le=100.0,
        description="Borne basse de la plage intermédiaire (65–80 => 2 entretiens).",
    )
    score_threshold_mid_high: float = Field(
        default=80.0,
        ge=0.0,
        le=100.0,
        description="Borne haute de la plage intermédiaire (65–80 => 2 entretiens).",
    )

    # ── Contact ────────────────────────────────────────────────────────────────
    contact_email: str = Field(
        default="tech@mercurepulsehr.com",
        description="Email de contact exposé dans le Swagger.",
    )

    # ── LLM (Groq) ────────────────────────────────────────────────────────────
    groq_api_key: str = Field(
        default="",
        validation_alias="GROQ_API_KEY",
        description="Clé d'API Groq pour la génération de texte (LLM).",
    )

    # ── Google Calendar / Meet ────────────────────────────────────────────
    google_credentials_path: str = Field(
        default=_GOOGLE_CREDENTIALS_PATH,
        description="Chemin absolu vers le fichier credentials.json OAuth2 Google.",
    )
    google_token_path: str = Field(
        default=_GOOGLE_TOKEN_PATH,
        description="Chemin absolu vers le fichier token.json OAuth2 Google (access + refresh token).",
    )
    google_calendar_id: str = Field(
        default="primary",
        description="ID du calendrier Google dans lequel créer les événements (primary = agenda principal).",
    )
    google_api_timeout: int = Field(
        default=15,
        ge=5,
        le=60,
        description="Timeout en secondes pour les appels à l'API Google Calendar.",
    )
    google_organizer_email: str = Field(
        default="",
        description="Email de l'organisateur des événements Calendar (optionnel).",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Retourne les paramètres en singleton mis en cache.

    Returns:
        L'instance unique de Settings.

    Example:
        >>> from app.core.config import get_settings
        >>> settings = get_settings()
        >>> print(settings.app_name)
    """
    return Settings()


# Instance exportée pour un accès direct sans appel de fonction.
settings: Settings = get_settings()
