# ──────────────────────────────────────────────────────────────────────────────
# Dockerfile — mercure_ia_interview
# Multi-stage build pour une image de production optimisée.
# ──────────────────────────────────────────────────────────────────────────────

# ── Stage 1 : Builder ─────────────────────────────────────────────────────────
FROM python:3.11-slim AS builder

WORKDIR /build

# Installer les outils de build
RUN pip install --upgrade pip --no-cache-dir

# Copier et installer les dépendances dans un répertoire isolé
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ── Stage 2 : Runtime ─────────────────────────────────────────────────────────
FROM python:3.11-slim AS runtime

# Métadonnées
LABEL maintainer="tech@mercurepulsehr.com"
LABEL service="mercure_ia_interview"
LABEL version="1.0.0"
LABEL phase="1-planning"

# Variables d'environnement système
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    MERCURE_INTERVIEW_ENVIRONMENT=production \
    MERCURE_INTERVIEW_LOG_LEVEL=INFO

WORKDIR /app

# Copier les dépendances installées depuis le builder
COPY --from=builder /install /usr/local

# Copier le code source
COPY app/ ./app/

# Utilisateur non-root pour la sécurité
RUN groupadd --gid 1001 mercure && \
    useradd --uid 1001 --gid 1001 --shell /bin/bash --create-home mercure

USER mercure

# Port exposé
EXPOSE 8001

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD python -c "import httpx; httpx.get('http://localhost:8001/health').raise_for_status()"

# Commande de démarrage
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001", "--workers", "2"]
