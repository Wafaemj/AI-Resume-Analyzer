# Documentation API pour l'intégration Odoo

Les APIs sont actuellement en cours d'exécution et accessibles en local sur le port `8000` (via Docker et Uvicorn) ainsi que via le tunnel Ngrok.

Voici les 3 endpoints disponibles pour l'intégration avec Odoo, ainsi que des exemples de requêtes que l'autre stagiaire peut utiliser pour tester.

---

## 1. Analyse du besoin (`/v1/analyze-need`)
Permet d'analyser, structurer et enrichir un besoin de recrutement saisi dans Odoo.

**Endpoint :** `POST http://localhost:8000/v1/analyze-need`
**Content-Type :** `application/json`

**Exemple de requête (cURL) :**
```bash
curl -X POST "http://localhost:8000/v1/analyze-need" \
     -H "Content-Type: application/json" \
     -d '{
           "job_id": "JOB-12345",
           "title": "Développeur Full Stack",
           "department": "R&D",
           "manager": "Amine",
           "contract_type": "CDI",
           "start_date": "Dès que possible",
           "num_positions": 1,
           "location": "Casablanca",
           "remote_option": "Hybride",
           "experience_level": "3 à 5 ans",
           "education_level": "Bac+5",
           "must_have_skills": ["Python", "FastAPI", "React"],
           "nice_to_have_skills": ["Docker", "Odoo"],
           "languages": ["Français", "Anglais"],
           "raw_description": "Nous cherchons un dev très motivé pour rejoindre notre équipe."
         }'
```

---

## 2. Génération de l'offre (`/v1/generate-offer`)
Génère les déclinaisons de l'offre d'emploi (fiche de poste, offre courte, offre longue, post LinkedIn, version arabe).

**Endpoint :** `POST http://localhost:8000/v1/generate-offer`
**Content-Type :** `application/json`

**Exemple de requête (cURL) :**
```bash
curl -X POST "http://localhost:8000/v1/generate-offer" \
     -H "Content-Type: application/json" \
     -d '{
           "job_id": "JOB-12345",
           "tone": "attractif",
           "language": "bilingue"
         }'
```

---

## 3. Scoring du candidat (`/v1/score_candidate`)
Analyse un CV (PDF) et le compare à la description du poste pour fournir un score ATS et IA, ainsi qu'un rapport complet.

**Endpoint :** `POST http://localhost:8000/v1/score_candidate`
**Content-Type :** `multipart/form-data`

**Exemple de requête (cURL) :**
```bash
curl -X POST "http://localhost:8000/v1/score_candidate" \
     -H "accept: application/json" \
     -H "Content-Type: multipart/form-data" \
     -F "resume_file=@chemin/vers/le/cv.pdf" \
     -F "job_description=Nous recherchons un développeur Full Stack Python/React avec 3 ans d'expérience."
```

---

### Remarques pour les tests :
- Si l'URL Ngrok est préférée pour les tests à distance, il suffit de remplacer `http://localhost:8000` par l'URL publique Ngrok (le tunnel Ngrok est déjà lancé sur votre machine).
- Un script de test en Python a été généré sur votre machine sous `scratch/test_3_apis_odoo.py` au cas où le stagiaire Odoo préfère tester via Python plutôt que cURL.
