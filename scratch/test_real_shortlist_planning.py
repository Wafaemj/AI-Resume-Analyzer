import requests
import json
import time
import sys
import os

# Force output encoding to UTF-8
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE_URL = "http://localhost:8000"
RESULTS = []

def check(name, passed, detail=""):
    icon = "OK" if passed else "FAILED"
    RESULTS.append((icon, name, detail))
    print(f"  [{icon}] {name}" + (f" -> {detail}" if detail else ""))

def separator(title):
    print(f"\n{'='*70}")
    print(f"  {title}")
    print(f"{'='*70}")

def test_real_flow():
    separator("TEST : PLANIFICATION D'ENTRETIENS SUR DONNÉES RÉELLES")
    
    # 1. Enregistrer un besoin complexe
    job_id = f"job-real-complex-{uuid_hex()}"
    need_payload = {
        "job_id": job_id,
        "title": "Directeur Technique Architecte Cloud Expert", # Mots-clés de complexité
        "department": "Direction Technique",
        "contract_type": "CDI",
        "location": "Casablanca",
        "experience_level": "Senior (8+ ans)",
        "education_level": "Bac+5 / Ingénieur",
        "must_have_skills": ["AWS", "Architecture", "Management"],
        "raw_description": "Nous cherchons un directeur technique capable de concevoir des architectures cloud complexes."
    }
    
    try:
        r = requests.post(f"{BASE_URL}/v1/analyze-need", json=need_payload, timeout=20)
        r.raise_for_status()
        check("Création du besoin complexe", True, f"job_id: {job_id}")
    except Exception as e:
        check("Création du besoin complexe", False, str(e))
        return

    # 2. Ingestions de 2 candidats réels
    # Lire le fichier PDF d'exemple
    pdf_path = "scratch/downloaded_2_3bf1e974-3513-464b-8338-dc556b523eab_CV_Houda_JABRI.pdf"
    if not os.path.exists(pdf_path):
        check("Fichier PDF d'exemple manquant", False, pdf_path)
        return

    with open(pdf_path, "rb") as f:
        pdf_bytes = f.read()

    # Candidat 1 : Houda (Rabat - Hors ville)
    print("\nUpload Candidat 1 (Houda)...")
    files1 = {"file": (f"CV_Houda_Jabri_{job_id}.pdf", pdf_bytes, "application/pdf")}
    data1 = {
        "job_id": job_id,
        "source": "manual",
        "sender_email": f"houda.jabri.{job_id}@email.com",
        "sender_name": "Houda Jabri",
        "received_at": "2026-07-10T09:00:00Z"
    }
    
    try:
        r = requests.post(f"{BASE_URL}/v1/ingest-cv", files=files1, data=data1, timeout=30)
        r.raise_for_status()
        cand1_id = r.json().get("candidate_id")
        check("Candidat 1 ingesté", True, f"ID: {cand1_id}")
    except Exception as e:
        check("Candidat 1 ingesté", False, str(e))
        return

    # Candidat 2 : Imad (Casablanca)
    print("\nUpload Candidat 2 (Imad)...")
    files2 = {"file": (f"CV_Imad_{job_id}.pdf", pdf_bytes, "application/pdf")}
    data2 = {
        "job_id": job_id,
        "source": "web_form",
        "sender_email": f"imad.dev.{job_id}@email.com",
        "sender_name": "Imad El Moktadir",
        "received_at": "2026-07-10T09:30:00Z"
    }
    
    try:
        r = requests.post(f"{BASE_URL}/v1/ingest-cv", files=files2, data=data2, timeout=30)
        r.raise_for_status()
        cand2_id = r.json().get("candidate_id")
        check("Candidat 2 ingesté", True, f"ID: {cand2_id}")
    except Exception as e:
        check("Candidat 2 ingesté", False, str(e))
        return

    # 3. Attendre le parsing et scoring asynchrone (Groq + BERT)
    print("\nAttente du parsing et du scoring asynchrone (maximum 60 secondes)...")
    max_retries = 15
    candidates_scored = False
    
    for i in range(max_retries):
        time.sleep(4)
        r = requests.get(f"{BASE_URL}/v1/candidates?format=json", timeout=10)
        if r.status_code == 200:
            data = r.json()
            # Filtrer pour notre job_id
            job_cands = [c for c in data if c.get("job_id") == job_id]
            
            # Vérifier si tous ont le statut PARSED et ont leurs scores calculés
            scored_count = sum(1 for c in job_cands if c.get("status") == "PARSED" and c.get("ai_score") is not None)
            print(f"  [Attente] Candidats traités et scorés: {scored_count}/{len(job_cands)}")
            
            if scored_count == len(job_cands) and len(job_cands) >= 2:
                candidates_scored = True
                break
        else:
            print(f"  [Attente] Erreur HTTP: {r.status_code}")
            
    if not candidates_scored:
        check("Traitement asynchrone terminé", False, "Timeout dépassé ou erreur de parsing/scoring.")
        return
    else:
        check("Traitement asynchrone terminé avec succès", True)

    # 4. Appeler /v1/plan-interviews sur les données réelles (SANS Shortlist !)
    print("\nPlanification automatique des entretiens...")
    plan_payload = {
        "job_id": job_id,
        "recruiter_calendar": [
            {"start_time": "2026-07-15T09:00:00Z", "end_time": "2026-07-15T10:00:00Z"},
            {"start_time": "2026-07-15T10:00:00Z", "end_time": "2026-07-15T11:00:00Z"},
            {"start_time": "2026-07-15T14:00:00Z", "end_time": "2026-07-15T15:00:00Z"}
        ],
        "min_score": 60.0 # Seuil pour récupérer les candidats
    }

    try:
        r = requests.post(f"{BASE_URL}/v1/plan-interviews", json=plan_payload, timeout=60)
        r.raise_for_status()
        plan_data = r.json()
        plan_items = plan_data.get("plan", [])
        
        check("Génération du plan d'entretiens dynamique", len(plan_items) >= 2)
        
        # Vérification du nombre de rounds (doit être 3 pour Directeur Technique/Architecte)
        check("Nombre de rounds = 3 (poste Directeur/Architecte complexe)", 
              all(p.get("nb_interviews") == 3 for p in plan_items), 
              f"Rounds planifiés: {[p.get('nb_interviews') for p in plan_items]}")
        
        # Vérification des créneaux
        check("Chaque candidat a 3 propositions de créneaux",
              all(len(p.get("slots", [])) == 3 for p in plan_items))
              
        print("\nPlan généré avec succès :")
        print(json.dumps(plan_data, indent=2, ensure_ascii=False))
        
    except Exception as e:
        check("Génération du plan d'entretiens dynamique", False, str(e))
        return

    # ─── RAPPORT FINAL ────────────────────────────────────────────
    separator("RAPPORT FINAL DE VALIDATION DU SCORING RÉEL")
    ok = sum(1 for r in RESULTS if r[0] == "OK")
    total = len(RESULTS)
    echecs = [r for r in RESULTS if r[0] == "FAILED"]
    
    print(f"\n  Score : {ok}/{total} tests passés\n")
    if echecs:
        for _, name, detail in echecs:
            print(f"    - {name} : {detail}")
        sys.exit(1)
    else:
        print("  🎉 Succès total ! Planification 100% connectée aux données de BDD réelle.")
        sys.exit(0)

def uuid_hex():
    import uuid
    return uuid.uuid4().hex[:6]

if __name__ == "__main__":
    test_real_flow()
