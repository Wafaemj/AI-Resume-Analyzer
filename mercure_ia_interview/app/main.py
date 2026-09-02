"""
Point d'entrée principal du microservice Mercure Pulse HR — Interview Planner.

Ce module configure et démarre l'application FastAPI avec :
- Middleware CORS
- Handlers d'exceptions centralisés
- Routeur API versionné
- Lifespan (startup / shutdown)
- Swagger enrichi (OpenAPI 3.1)

Usage:
    uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload

Example:
    from app.main import app  # pour les tests d'intégration
"""

from __future__ import annotations

import logging
import logging.config
import sys
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes_interview import router as interview_router
from app.api.routes_interview_guide import router as interview_guide_router
from app.api.routes_create_interview import router as create_interview_router
from app.api.routes_twilio import router as twilio_router
from app.core.config import settings
from app.core.exceptions import MercureInterviewBaseException

# ── Configuration du logging ───────────────────────────────────────────────────

LOGGING_CONFIG: dict = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": (
                "%(asctime)s | %(levelname)-8s | %(name)s:%(funcName)s:%(lineno)d | %(message)s"
            ),
            "datefmt": "%Y-%m-%dT%H:%M:%S",
        },
        "json_like": {
            "format": (
                '{"time":"%(asctime)s","level":"%(levelname)s",'
                '"logger":"%(name)s","msg":"%(message)s"}'
            ),
            "datefmt": "%Y-%m-%dT%H:%M:%S",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "stream": "ext://sys.stdout",
            "formatter": "standard",
        },
    },
    "root": {
        "level": settings.log_level,
        "handlers": ["console"],
    },
    "loggers": {
        "app": {
            "level": settings.log_level,
            "handlers": ["console"],
            "propagate": False,
        },
        "uvicorn": {
            "level": "INFO",
            "handlers": ["console"],
            "propagate": False,
        },
    },
}

logging.config.dictConfig(LOGGING_CONFIG)
logger = logging.getLogger(__name__)


# ── Lifespan ────────────────────────────────────────────────────────────────────


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Gestionnaire du cycle de vie de l'application FastAPI.

    Exécuté au démarrage et à l'arrêt de l'application.
    Phase 2 : initialisation des connexions (DB, Redis, Zoom, Calendar…).

    Args:
        app: Instance de l'application FastAPI.

    Yields:
        Rien — délègue le contrôle à FastAPI.
    """
    # ── Startup ────────────────────────────────────────────────────────────────
    logger.info("=" * 60)
    logger.info("🚀  %s v%s démarré", settings.app_name, settings.app_version)
    logger.info("Environnement : %s", settings.environment)
    logger.info("Log level     : %s", settings.log_level)
    logger.info("API prefix    : %s", settings.api_prefix)
    logger.info("Max slots     : %d", settings.max_slots)
    logger.info("Python        : %s", sys.version.split()[0])
    logger.info("=" * 60)

    # Phase 2 : await db.connect(), await redis.connect()…

    yield

    # ── Shutdown ───────────────────────────────────────────────────────────────
    logger.info("🛑  %s arrêté proprement.", settings.app_name)
    # Phase 2 : await db.disconnect(), await redis.disconnect()…


# ── Création de l'application FastAPI ─────────────────────────────────────────


def create_application() -> FastAPI:
    """Factory de l'application FastAPI.

    Centralise la création, la configuration des middlewares, l'enregistrement
    des routers et des handlers d'exceptions.

    Returns:
        Instance configurée de l'application FastAPI.

    Example:
        >>> app = create_application()
    """
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=settings.app_description,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        contact={
            "name": "Mercure Pulse HR — Équipe Tech",
            "email": settings.contact_email,
        },
        license_info={
            "name": "Proprietary",
            "url": "https://mercurepulsehr.com/license",
        },
        openapi_tags=[
            {
                "name": "Interview Planning",
                "description": (
                    "Endpoints de planification intelligente des entretiens RH. "
                    "Phase 1 — Planification automatique à partir des candidats shortlistés."
                ),
            },
            {
                "name": "Health",
                "description": "Endpoints de surveillance de l'état du service.",
            },
        ],
        lifespan=lifespan,
        debug=settings.debug,
    )

    # ── Middlewares ────────────────────────────────────────────────────────────

    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Phase 2 : restreindre aux origines Odoo autorisées.
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Handlers d'exceptions ──────────────────────────────────────────────────

    @application.exception_handler(MercureInterviewBaseException)
    async def mercure_exception_handler(
        request: Request,
        exc: MercureInterviewBaseException,
    ) -> JSONResponse:
        """Handler centralisé pour toutes les exceptions métier du microservice.

        Args:
            request: La requête HTTP ayant provoqué l'exception.
            exc: L'exception levée héritant de ``MercureInterviewBaseException``.

        Returns:
            Réponse JSON structurée avec le code HTTP approprié.
        """
        logger.warning(
            "Exception métier — type=%s status=%d message=%s path=%s",
            exc.__class__.__name__,
            exc.status_code,
            exc.message,
            request.url.path,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.to_dict(),
        )

    @application.exception_handler(Exception)
    async def generic_exception_handler(
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        """Handler de dernier recours pour les exceptions non gérées.

        Args:
            request: La requête HTTP ayant provoqué l'exception.
            exc: L'exception non typée.

        Returns:
            Réponse JSON 500 générique.
        """
        logger.exception(
            "Exception non gérée — type=%s path=%s",
            type(exc).__name__,
            request.url.path,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": "InternalServerError",
                "message": "Une erreur interne inattendue est survenue.",
                "detail": None,
            },
        )

    # ── Routers ────────────────────────────────────────────────────────────────

    application.include_router(interview_router, prefix=settings.api_prefix)
    application.include_router(interview_guide_router, prefix=settings.api_prefix)
    application.include_router(create_interview_router, prefix=settings.api_prefix)
    application.include_router(twilio_router, prefix=settings.api_prefix)

    # ── Endpoints système ──────────────────────────────────────────────────────

    @application.get(
        "/health",
        tags=["Health"],
        summary="Vérification de l'état du service",
        description="Retourne l'état courant du microservice. Utilisé par les health checks Kubernetes / Docker.",
        response_description="Statut du service.",
        status_code=status.HTTP_200_OK,
    )
    async def health_check() -> dict:
        """Endpoint de health check.

        Returns:
            Dictionnaire contenant le statut, le nom et la version du service.
        """
        return {
            "status": "healthy",
            "service": settings.app_name,
            "version": settings.app_version,
            "environment": settings.environment,
        }

    @application.get(
        "/",
        tags=["Health"],
        summary="Informations du service",
        description="Retourne les métadonnées de base du microservice.",
        status_code=status.HTTP_200_OK,
        include_in_schema=False,
    )
    async def root() -> dict:
        """Endpoint racine retournant les informations du service.

        Returns:
            Dictionnaire de présentation du service.
        """
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "docs": "/docs",
            "health": "/health",
            "api": f"{settings.api_prefix}/plan-interviews",
        }

    return application


# ── Instance principale ────────────────────────────────────────────────────────

app: FastAPI = create_application()
