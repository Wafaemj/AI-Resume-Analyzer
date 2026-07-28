# 🎯 mercure_ia_interview — Phase 1 : Planification intelligente des entretiens

Microservice FastAPI du projet **Mercure Pulse HR** dédié à la planification automatique des entretiens RH à partir des candidats shortlistés.

---

## 🏗️ Architecture

```
mercure_ia_interview/
├── app/
│   ├── main.py                    # Point d'entrée FastAPI (factory pattern)
│   ├── api/
│   │   └── routes_interview.py    # Routes HTTP — aucune logique métier
│   ├── schemas/
│   │   ├── interview_request.py   # Modèles Pydantic V2 — entrée
│   │   └── interview_response.py  # Modèles Pydantic V2 — sortie
│   ├── services/
│   │   ├── planner.py             # InterviewPlanner — toute la logique métier
│   │   └── interview_rules.py     # Enums, constantes, règles documentées
│   ├── core/
│   │   ├── config.py              # Configuration centralisée (pydantic-settings)
│   │   └── exceptions.py          # Hiérarchie d'exceptions métier
│   └── utils/
│       └── __init__.py            # Utilitaires (extensible Phase 2)
├── tests/
│   └── test_planner.py            # Tests unitaires pytest (couverture complète)
├── .env.example                   # Template variables d'environnement
├── Dockerfile                     # Multi-stage build production
├── docker-compose.yml             # Composition locale
├── requirements.txt               # Dépendances pinned
├── pyproject.toml                 # Ruff + mypy
└── setup.cfg                      # pytest
```

---

## ⚡ Démarrage rapide

### 1. Installation locale

```bash
cd mercure_ia_interview
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux / macOS

pip install -r requirements.txt
```

### 2. Configuration

```bash
cp .env.example .env
# Éditer .env selon votre environnement
```

### 3. Lancement

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

### 4. Swagger UI

```
http://localhost:8001/docs
```

---

## 🐳 Docker

```bash
# Build et démarrage
docker-compose up --build

# Vérifier le health check
curl http://localhost:8001/health
```

---

## 📋 API

### `POST /v1/plan-interviews`

Planifie automatiquement les entretiens pour une shortlist de candidats.

#### Règles métier — Nombre d'entretiens

| Condition | Entretiens |
|-----------|-----------|
| `score > 80` **ET** `niveau == junior` | 1 |
| `65 ≤ score ≤ 80` | 2 |
| `score < 65` | 3 |

#### Règles métier — Format

| Condition | Format |
|-----------|--------|
| `candidate.city ≠ recruiter_city` | Vidéo |
| `candidate.city == recruiter_city` | Présentiel |
| *(Phase 2 — Twilio)* | Téléphone |

#### Tri des candidats

Toujours du **meilleur score au plus faible** (décroissant).

#### Créneaux

Les **3 premiers créneaux disponibles** du recruteur sont assignés.
*(Google Calendar → Phase 2)*

---

## 🧪 Tests

```bash
# Tous les tests
pytest tests/ -v

# Avec couverture
pytest tests/ -v --cov=app --cov-report=term-missing

# Un test spécifique
pytest tests/test_planner.py::TestDetermineInterviewCount::test_score_above_80_junior_returns_1 -v
```

---

## 🗂️ Modèles de données

### Requête — `PlanInterviewRequest`

```json
{
  "recruiter_city": "Lyon",
  "session_id": "SESSION-2026-07-20-001",
  "shortlist": [
    {
      "candidate_id": "CAND-001",
      "candidate_name": "Alice Dupont",
      "score_global": 85.0,
      "experience_level": "junior",
      "city": "Paris",
      "job_title": "Data Engineer",
      "remote_possible": true,
      "job_criteria": {
        "title": "Data Engineer",
        "seniority": "junior",
        "complexity": 2
      },
      "recruiter_calendar": {
        "available_slots": [
          "2026-08-01T09:00:00",
          "2026-08-01T14:00:00",
          "2026-08-02T10:00:00"
        ]
      }
    }
  ]
}
```

### Réponse — `PlanInterviewResponse`

```json
{
  "success": true,
  "message": "1 candidat(s) planifié(s) avec succès.",
  "meta": {
    "session_id": "SESSION-2026-07-20-001",
    "total_candidates": 1,
    "total_scheduled": 1,
    "total_pending": 0,
    "recruiter_city": "Lyon",
    "planned_at": "2026-07-20T14:00:00",
    "planner_version": "1.0.0"
  },
  "plans": [
    {
      "candidate_id": "CAND-001",
      "candidate_name": "Alice Dupont",
      "score_global": 85.0,
      "experience_level": "junior",
      "rank": 1,
      "recommended_format": "video",
      "interview_count": 1,
      "assigned_slots": [
        {
          "slot_index": 1,
          "scheduled_at": "2026-08-01T09:00:00",
          "duration_minutes": 60
        }
      ],
      "status": "scheduled",
      "planning_notes": "Score 85.0 > 80 et niveau junior : 1 entretien recommandé. | Format : vidéo. | 1 créneau(x) assigné(s) sur 3 maximum. | Rang dans le classement : #1."
    }
  ]
}
```

---

## 🔧 Configuration

| Variable d'environnement | Valeur par défaut | Description |
|--------------------------|-------------------|-------------|
| `MERCURE_INTERVIEW_ENVIRONMENT` | `development` | Environnement d'exécution |
| `MERCURE_INTERVIEW_LOG_LEVEL` | `INFO` | Niveau de log |
| `MERCURE_INTERVIEW_MAX_SLOTS` | `3` | Nombre max de créneaux |
| `MERCURE_INTERVIEW_SCORE_THRESHOLD_HIGH` | `80.0` | Seuil score élevé |
| `MERCURE_INTERVIEW_SCORE_THRESHOLD_MID_LOW` | `65.0` | Borne basse plage intermédiaire |
| `MERCURE_INTERVIEW_SCORE_THRESHOLD_MID_HIGH` | `80.0` | Borne haute plage intermédiaire |

---

## 🚀 Roadmap

### ✅ Phase 1 — Planification intelligente (implémentée)
- Architecture Clean Architecture / DDD
- Règles métier (nombre d'entretiens, format, tri, créneaux)
- Swagger complet avec exemples
- Tests unitaires pytest
- Docker multi-stage

### 🔜 Phase 2 — Calendriers & Notifications
- Intégration Google Calendar API
- Intégration Microsoft Teams / Zoom API
- Notifications Twilio (SMS / appels)
- Format téléphonique

### 🔜 Phase 3 — IA & Analytics
- Transcription Whisper
- Analyse LLM des entretiens
- Scoring comportemental
- Dashboard analytics

---

## 👥 Équipe

**Mercure Pulse HR** — tech@mercurepulsehr.com
