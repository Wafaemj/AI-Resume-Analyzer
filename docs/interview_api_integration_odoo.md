# Intégration Odoo - Module Entretiens IA (Mercure Pulse HR)

Ce document est destiné à l'intégration des 3 endpoints de gestion d'entretiens dans Odoo. 
L'API est responsable de la logique métier complexe (planification intelligente, génération de questions via IA, et intégration avec les fournisseurs de réunions comme Google Meet).

## 1. Configuration Générale Odoo

*   **BASE_URL** : `http://localhost:8001` (à configurer dans les paramètres système d'Odoo selon l'environnement).
*   **Headers** : 
    *   `Content-Type: application/json`
*   **Authentification** : Aucune clé d'API requise pour ces endpoints dans la configuration actuelle.
*   **Timeout** : Prévoir un timeout de **30 à 60 secondes** côté Odoo. L'endpoint de génération de guide (IA) et la création du lien Google Meet peuvent prendre plusieurs secondes.

---

## 2. Workflow Global et Circulation des Données

Le processus nominal s'articule autour de l'appel séquentiel de 3 endpoints :

1.  **Planification (`POST /v1/plan-interviews`)** : Odoo transmet les `candidate_ids` et `recruiter_id`. L'API IA attribue un statut (`scheduled`, `pending`, `skipped`) et recommande un format (`video`, `onsite`) ainsi que des créneaux (`assigned_slots` : date/heure). Odoo récupère et valide ces données.
2.  **Génération du Guide (`POST /v1/generate-interview-guide`)** : Pour chaque candidat planifié, Odoo envoie le CV/profil du candidat et du poste. L'API retourne un guide d'entretien structuré (questions techniques, comportementales). Odoo stocke ces questions et génère en interne un `guide_id`.
3.  **Création (`POST /v1/create-interview`)** : Odoo confirme la création de l'entretien. Il fournit le `candidate_id`, `job_id`, `recruiter_id`, `scheduled_at`, `duration_minutes` et le fournisseur (`google_meet`). L'API contacte Google Calendar, crée l'événement et retourne un `interview_id` et un `meeting_link`. Odoo stocke ces identifiants pour afficher le lien de la réunion et met le statut de l'entretien à `planned`.

---

## 3. Endpoints Détaillés

### 3.1. Planification d'entretiens

*   **Objectif** : Obtenir des recommandations de créneaux et de formats d'entretien pour une liste de candidats.
*   **Quand l'appeler** : Lorsqu'un recruteur Odoo clique sur "Planifier" pour une shortlist de candidats.
*   **Endpoint** : `POST /v1/plan-interviews`

#### Paramètres de la Requête (JSON)
*   `session_id` (string, requis) : Identifiant de la session de planification généré par Odoo.
*   `candidate_ids` (list[string], requis) : Liste des IDs des candidats à planifier.
*   `recruiter_id` (string, requis) : ID du recruteur.

#### Requête Exemple
```json
{
  "session_id": "SESSION-001",
  "candidate_ids": [
    "accfa62c-67e3-4a96-9d14-34f161bb2f0d",
    "d5baebb5-401f-486a-be74-619518e9737e"
  ],
  "recruiter_id": "rec-001"
}
```

#### Réponse Exemple (Code HTTP 200)
```json
{
  "success": true,
  "message": "3 candidats planifiés avec succès.",
  "meta": {
    "session_id": "SESSION-001",
    "total_candidates": 3,
    "total_scheduled": 3,
    "total_pending": 0,
    "recruiter_city": "Casablanca",
    "planned_at": "2026-07-20T14:00:00",
    "planner_version": "1.0.0"
  },
  "plans": [
    {
      "candidate_id": "accfa62c-67e3-4a96-9d14-34f161bb2f0d",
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
      "planning_notes": "Score 85.0 > 80 et niveau junior : 1 entretien recommandé."
    }
  ]
}
```

*   **Erreurs possibles** : `422 Unprocessable Entity` (paramètres manquants ou mal formés, ex: doublons dans `candidate_ids`).
*   **À stocker dans Odoo** : Mettre à jour les statuts des candidats, enregistrer le `recommended_format` et la date (`scheduled_at`).

#### Exemple Python (Odoo)
```python
import requests

payload = {
    "session_id": "SESSION-001",
    "candidate_ids": ["accfa62c-67e3-4a96-9d14-34f161bb2f0d"],
    "recruiter_id": "rec-001"
}
response = requests.post("http://localhost:8001/v1/plan-interviews", json=payload, timeout=30)
response.raise_for_status()
data = response.json()
# Traitement des data["plans"] dans Odoo
```

#### Exemple cURL
```bash
curl -X POST http://localhost:8001/v1/plan-interviews \
     -H "Content-Type: application/json" \
     -d '{"session_id": "SESSION-001", "candidate_ids": ["accfa62c-67e3-4a96-9d14-34f161bb2f0d"], "recruiter_id": "rec-001"}'
```

---

### 3.2. Génération du Guide d'Entretien

*   **Objectif** : Générer via l'IA un questionnaire sur mesure adapté au CV du candidat et aux exigences du poste.
*   **Quand l'appeler** : Après la planification, ou au moment où le recruteur consulte la fiche de l'entretien prévu.
*   **Endpoint** : `POST /v1/generate-interview-guide`

#### Paramètres de la Requête (JSON)
*   `candidate_id` (string/UUID, requis) : L'identifiant unique Odoo du candidat (pour lequel le CV/poste est déjà stocké en base).
*   `duration` (int, requis) : Durée de l'entretien en minutes (`30`, `45`, ou `60`).

#### Requête Exemple
```json
{
  "candidate_id": "accfa62c-67e3-4a96-9d14-34f161bb2f0d",
  "duration": 45
}
```

#### Réponse Exemple (Code HTTP 200)
```json
{
  "candidate_id": "accfa62c-67e3-4a96-9d14-34f161bb2f0d",
  "estimated_duration": "60 minutes",
  "total_questions": 5,
  "sections": {
    "technical": [
      {
        "question": "Comment gérez-vous la validation des données avec FastAPI ?",
        "evaluation_criteria": ["Connaissance de Pydantic", "Gestion des erreurs 422"],
        "score": 0,
        "objective": "Évaluer la maîtrise du framework",
        "level": "Intermédiaire"
      }
    ],
    "behavioral": [],
    "case_study": [],
    "cv_validation": []
  }
}
```

*   **À stocker dans Odoo** : Les questions (`sections`) pour permettre au recruteur de noter le candidat (le `score` est par défaut à 0). Odoo doit générer un ID de guide (`guide_id`) pour lier ces questions à l'entretien, car l'API retourne uniquement le contenu.

#### Exemple Python (Odoo)
```python
import requests

response = requests.post("http://localhost:8001/v1/generate-interview-guide", json=payload, timeout=60)
response.raise_for_status()
guide_data = response.json()
# Odoo génère un guide_id et lie les questions (guide_data["sections"]) à l'entretien.
```

---

### 3.3. Création Officielle de l'Entretien

*   **Objectif** : Confirmer la tenue de l'entretien, créer la conférence (Google Meet, etc.) et envoyer les invitations de calendrier.
*   **Quand l'appeler** : Quand le recruteur valide définitivement la date, l'heure et le format de l'entretien dans Odoo.
*   **Endpoint** : `POST /v1/create-interview`

#### Paramètres de la Requête (JSON)
*   `candidate` : ID et nom du candidat.
*   `job` : ID et titre du poste.
*   `recruiter` : ID, nom et email (obligatoire pour l'invitation Calendar).
*   `planning` : `session_id`, `scheduled_at` (ISO 8601), `duration_minutes`, `interview_format` (`video`, `phone`, `in_person`), `provider` (`google_meet`, `none`).
*   `recording` : Statut du consentement d'enregistrement (`recording_enabled`, `candidate_consent`).
*   `guide` : `guide_id` (généré par Odoo) et `total_questions` (issu de l'étape 2).

#### Requête Exemple
```json
{
  "candidate": {
    "candidate_id": "cand-95",
    "candidate_name": "Jean Dupont"
  },
  "job": {
    "job_id": "JOB-123",
    "job_title": "Développeur Backend"
  },
  "recruiter": {
    "recruiter_id": "rec-001",
    "recruiter_name": "Alice RH",
    "recruiter_email": "alice@mercure.com"
  },
  "planning": {
    "session_id": "SESSION-001",
    "scheduled_at": "2026-09-02T10:00:00Z",
    "duration_minutes": 60,
    "interview_format": "video",
    "provider": "google_meet"
  },
  "recording": {
    "recording_enabled": false,
    "candidate_consent": false
  },
  "guide": {
    "guide_id": "guide-001",
    "total_questions": 5
  }
}
```

#### Réponse Exemple (Code HTTP 201)
```json
{
  "interview_id": "INT-2026-000001",
  "candidate": {
    "candidate_id": "cand-95",
    "candidate_name": "Jean Dupont"
  },
  "job": {
    "job_id": "JOB-123",
    "job_title": "Développeur Backend"
  },
  "recruiter": {
    "recruiter_id": "rec-001",
    "recruiter_name": "Alice RH",
    "recruiter_email": "alice@mercure.com"
  },
  "interview_format": "video",
  "provider": "google_meet",
  "meeting": {
    "meeting_id": "7c0lgvbhq79fbfh",
    "meeting_link": "https://meet.google.com/wyk-fjsa-bgm",
    "meeting_provider": "google_meet",
    "google_event_id": "7c0lgvbhq79fbfh",
    "scheduled_at": "2026-09-02T10:00:00Z",
    "duration_minutes": 60,
    "meeting_code": "wyk-fjsa-bgm",
    "location": null,
    "phone_number": null
  },
  "recording": {
    "recording_enabled": false,
    "candidate_consent": false,
    "consent_status": "not_required"
  },
  "guide": {
    "guide_id": "guide-001",
    "total_questions": 5
  },
  "status": "planned",
  "created_at": "2026-08-31T11:20:00Z",
  "version": "2.0"
}
```

*   **Codes HTTP** : 
    *   `201 Created` : Succès.
    *   `500 Internal Server Error` : Problème avec Google API, quota dépassé, ou identifiants Google expirés.
*   **À stocker dans Odoo** : 
    *   `interview_id` (généré par l'API)
    *   `meeting.meeting_link` (Lien à afficher au candidat et au recruteur)
    *   `status` (doit passer à "planned")

#### Exemple Python (Odoo)
```python
import requests

response = requests.post("http://localhost:8001/v1/create-interview", json=payload, timeout=30)
if response.status_code == 201:
    data = response.json()
    meeting_link = data["meeting"]["meeting_link"]
    # Mise à jour de l'événement Odoo avec le lien Google Meet
else:
    # Gérer l'erreur (ex: problème connexion Google)
    error_msg = response.json().get("detail")
```
