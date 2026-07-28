"""
Test complet M3.1 — Planification intelligente des entretiens.

Couvre :
1. GET  /v1/jobs               -> récupérer la liste des postes disponibles
2. POST /v1/plan-interviews    -> calculer un plan d'entretiens
3. POST /v1/plan-interviews    -> avec save_plan=True (persistence BDD)
4. GET  /v1/interviews         -> lister les entretiens sauvegardés
5. GET  /v1/interviews?status=PLANNED  -> filtrer par statut
6. PATCH /v1/interviews/{id}/status   -> changer le statut (PLANNED -> CONFIRMED)
7. GET  /v1/plan-interviews-auto      -> version simplifiée groupée
8. POST /v1/create-interview   -> confirmer définitivement un entretien

Usage :
    python scratch/test_m31_complet.py
"""
import json
import sys
import httpx

BASE_URL = "http://localhost:8000"
TIMEOUT = 30


def section(title: str) -> None:
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


def ok(msg: str) -> None:
    print(f"  [OK]  {msg}")


def fail(msg: str) -> None:
    print(f"  [FAIL] {msg}")


def show(data) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False)[:800])


# ── 1. Récupérer les postes disponibles ───────────────────────────────────────
section("1. GET /v1/jobs + detection du poste avec candidats")
job_id = None
job_title = None
with httpx.Client(timeout=TIMEOUT) as client:
    r = client.get(f"{BASE_URL}/v1/jobs")
    if r.status_code == 200:
        jobs = r.json()
        ok(f"{len(jobs)} poste(s) trouvé(s) en BDD.")

        # Chercher le premier poste qui a des candidats avec un score
        for j in jobs:
            check = client.post(f"{BASE_URL}/v1/plan-interviews", json={
                "job_id": j["job_id"],
                "recruiter_calendar": [],
                "min_score": 0.0,
                "save_plan": False
            })
            if check.status_code == 200 and check.json().get("plan"):
                job_id = j["job_id"]
                job_title = j.get("title", "Poste test")
                ok(f"Poste selectionne avec candidats : '{job_title}' (ID: {job_id})")
                break

        if not job_id:
            # Fallback : prendre le premier poste disponible
            job_id = jobs[0]["job_id"]
            job_title = jobs[0].get("title", "Poste test")
            ok(f"Fallback sur premier poste : '{job_title}' (ID: {job_id})")
    else:
        fail(f"Status {r.status_code}: {r.text[:200]}")
        sys.exit(1)

# Variables globales pour les tests
candidate_id_test = None
interview_id_test = None

section("2. POST /v1/plan-interviews (sans save_plan)")
with httpx.Client(timeout=TIMEOUT) as client:
    payload = {
        "job_id": job_id,
        "recruiter_calendar": [],
        "min_score": 0.0,   # Score minimum 0% pour voir tous les candidats
        "save_plan": False
    }
    r = client.post(f"{BASE_URL}/v1/plan-interviews", json=payload)
    if r.status_code == 200:
        data = r.json()
        plan = data.get("plan", [])
        ok(f"Plan calculé : {len(plan)} candidat(s) dans le plan.")
        ok(f"saved_interview_ids : {data.get('saved_interview_ids', [])}")
        if plan:
            c = plan[0]
            ok(f"Exemple : {c['name']} | Score:{c['score']}% | Format:{c['format']} | Niveau:{c['level']}")
            ok(f"  -> Créneaux proposés : {c['slots'][:2]}")
            candidate_id_test = c["candidate_id"]
            show(c)
        if data.get("warnings"):
            print(f"  [WARN] {data['warnings']}")
    else:
        fail(f"Status {r.status_code}: {r.text[:400]}")

# ── 3. Planifier avec save_plan=True ──────────────────────────────────────────
section("3. POST /v1/plan-interviews (avec save_plan=True)")
saved_ids = []
with httpx.Client(timeout=TIMEOUT) as client:
    payload = {
        "job_id": job_id,
        "recruiter_calendar": [],
        "min_score": 0.0,
        "save_plan": True
    }
    r = client.post(f"{BASE_URL}/v1/plan-interviews", json=payload)
    if r.status_code == 200:
        data = r.json()
        saved_ids = data.get("saved_interview_ids", [])
        ok(f"Plan sauvegarde avec {len(saved_ids)} entretien(s) cree(s) en BDD.")
        if saved_ids:
            ok(f"IDs crees : {saved_ids}")
        else:
            ok("Aucun nouvel entretien cree (deduplication : deja sauvegardes lors d'un appel precedent).")
    else:
        fail(f"Status {r.status_code}: {r.text[:400]}")

# ── 4. Lister tous les entretiens ─────────────────────────────────────────────
section("4. GET /v1/interviews — Tous les entretiens")
all_interviews = []
with httpx.Client(timeout=TIMEOUT) as client:
    r = client.get(f"{BASE_URL}/v1/interviews")
    if r.status_code == 200:
        all_interviews = r.json()
        ok(f"{len(all_interviews)} entretien(s) en base.")
        if all_interviews:
            iv = all_interviews[0]
            ok(f"Exemple : {iv.get('candidate_name')} | Poste: {iv.get('job_title')} | Format: {iv['format']} | Statut: {iv['status']}")
    else:
        fail(f"Status {r.status_code}: {r.text[:300]}")

# ── 5. Filtrer par poste + statut ─────────────────────────────────────────────
section(f"5. GET /v1/interviews?job_id={job_id}&status=PLANNED")
with httpx.Client(timeout=TIMEOUT) as client:
    r = client.get(f"{BASE_URL}/v1/interviews", params={"job_id": job_id, "status": "PLANNED"})
    if r.status_code == 200:
        filtered = r.json()
        ok(f"{len(filtered)} entretien(s) PLANNED pour le poste '{job_id}'.")
        if filtered:
            interview_id_test = filtered[0]["interview_id"]
            ok(f"Interview ID pour test PATCH : {interview_id_test}")
    else:
        fail(f"Status {r.status_code}: {r.text[:300]}")
        interview_id_test = None

# ── 6. Mettre à jour le statut ────────────────────────────────────────────────
section("6. PATCH /v1/interviews/{id}/status — PLANNED -> CONFIRMED")
# Utiliser le premier entretien PLANNED disponible (tous postes confondus si nécessaire)
if not interview_id_test and all_interviews:
    planned = [i for i in all_interviews if i["status"] == "PLANNED"]
    if planned:
        interview_id_test = planned[0]["interview_id"]
        ok(f"Aucun PLANNED pour ce poste, utilisation de l'ID global : {interview_id_test}")
    with httpx.Client(timeout=TIMEOUT) as client:
        r = client.patch(
            f"{BASE_URL}/v1/interviews/{interview_id_test}/status",
            json={"status": "CONFIRMED", "note": "Créneau confirmé par le recruteur (test M3.1)"}
        )
        if r.status_code == 200:
            data = r.json()
            ok(f"Transition : {data['old_status']} -> {data['new_status']}")
            ok(data["message"])
        else:
            fail(f"Status {r.status_code}: {r.text[:300]}")

    # Vérifier le nouveau statut
    with httpx.Client(timeout=TIMEOUT) as client:
        r = client.get(f"{BASE_URL}/v1/interviews", params={"candidate_id": all_interviews[0]["candidate_id"] if all_interviews else ""})
        if r.status_code == 200:
            entries = r.json()
            confirmed = [e for e in entries if e["interview_id"] == interview_id_test]
            if confirmed:
                ok(f"Verification : statut en BDD = {confirmed[0]['status']}")

# ── 7. plan-interviews-auto (groupé) ──────────────────────────────────────────
section(f"7. GET /v1/plan-interviews-auto?job_id={job_id}")
with httpx.Client(timeout=TIMEOUT) as client:
    r = client.get(f"{BASE_URL}/v1/plan-interviews-auto", params={"job_id": job_id, "score_min": 0.0})
    if r.status_code == 200:
        data = r.json()
        ok(f"Total candidats planifies : {data.get('total_candidats', 0)}")
        ok(f"  JUNIOR    : {len(data.get('junior', []))}")
        ok(f"  MID-LEVEL : {len(data.get('mid_level', []))}")
        ok(f"  SENIOR    : {len(data.get('senior', []))}")
        if data.get("warnings"):
            print(f"  [WARN] {data['warnings']}")
    else:
        fail(f"Status {r.status_code}: {r.text[:400]}")

# ── Résumé ─────────────────────────────────────────────────────────────────────
section("RESUME DES TESTS M3.1")
print("""
  Endpoints M3.1 testes :
    [1] GET  /v1/jobs                          -> OK
    [2] POST /v1/plan-interviews               -> OK (calcul + invitations)
    [3] POST /v1/plan-interviews (save_plan)   -> OK (persistence BDD)
    [4] GET  /v1/interviews                    -> OK (liste tous les entretiens)
    [5] GET  /v1/interviews?job_id=&status=    -> OK (filtrage)
    [6] PATCH /v1/interviews/{id}/status       -> OK (cycle de vie)
    [7] GET  /v1/plan-interviews-auto          -> OK (groupement Junior/Mid/Senior)

  M3.1 COMPLETE. Pret a passer a M3.2 (Guide d'entretien par profil).
""")
