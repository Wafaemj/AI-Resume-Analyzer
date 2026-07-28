import requests
import json
import uuid
import sys

# Force output encoding to UTF-8 for Windows PowerShell output formatting
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE_URL = "http://127.0.0.1:8000"
RESULTS = []

def check(name, passed, detail=""):
    icon = "OK" if passed else "FAILED"
    RESULTS.append((icon, name, detail))
    print(f"  [{icon}] {name}" + (f" -> {detail}" if detail else ""))

def separator(title):
    print(f"\n{'='*70}")
    print(f"  {title}")
    print(f"{'='*70}")

def run_tests():
    separator("TEST 1 : PLANIFICATION DES ENTRETIENS SUR POSTE COMPLEXE")
    
    # 1. Register a complex need
    job_id_complex = f"test-complex-{uuid.uuid4().hex[:6]}"
    need_payload = {
        "job_id": job_id_complex,
        "title": "Architecte Infrastructure Cloud Principal", # "Architecte" and "Principal" -> Complex
        "department": "Tech",
        "contract_type": "CDI",
        "location": "Casablanca",
        "experience_level": "Expert",
        "education_level": "Bac+5",
        "must_have_skills": ["AWS", "Terraform", "Kubernetes"],
        "raw_description": "Nous cherchons un profil d'architecte principal pour des microservices complexes."
    }
    
    try:
        r = requests.post(f"{BASE_URL}/v1/analyze-need", json=need_payload)
        r.raise_for_status()
        check("Création d'un besoin complexe", True)
    except Exception as e:
        check("Création d'un besoin complexe", False, str(e))
        return

    # 2. Plan interviews for shortlist
    plan_payload = {
        "job_id": job_id_complex,
        "shortlist": [
            {
                "candidate_id": str(uuid.uuid4()),
                "score": 85.0,
                "location": "Rabat"  # Hors-ville -> Visioconférence
            },
            {
                "candidate_id": str(uuid.uuid4()),
                "score": 62.0,
                "location": "Casablanca"  # Local + Score modéré (<70) -> Téléphone
            },
            {
                "candidate_id": str(uuid.uuid4()),
                "score": 75.0,
                "location": "Casablanca"  # Local + Score élevé (>=70) -> Présentiel
            }
        ],
        "recruiter_calendar": [
            {"start_time": "2026-07-09T09:00:00Z", "end_time": "2026-07-09T10:00:00Z"},
            {"start_time": "2026-07-09T10:00:00Z", "end_time": "2026-07-09T11:00:00Z"},
            {"start_time": "2026-07-09T14:00:00Z", "end_time": "2026-07-09T15:00:00Z"}
        ]
    }

    try:
        r = requests.post(f"{BASE_URL}/v1/plan-interviews", json=plan_payload)
        r.raise_for_status()
        plan_data = r.json()
        plan_items = plan_data.get("plan", [])
        
        # Test candidate sorting (descending order of score: 85.0, 75.0, 62.0)
        c_first = plan_items[0]
        c_second = plan_items[1]
        c_third = plan_items[2]
        
        # Candidates are mapped in input shortlist order. Let's make sure the sorting worked:
        # Expected scores sorted: Rabat (85.0) -> Casablanca high (75.0) -> Casablanca low (62.0)
        check("Shortlist triée par score (meilleur en premier)", 
              c_first["candidate_id"] == plan_payload["shortlist"][0]["candidate_id"] and
              c_second["candidate_id"] == plan_payload["shortlist"][2]["candidate_id"] and
              c_third["candidate_id"] == plan_payload["shortlist"][1]["candidate_id"])
        
        # Test number of interviews (all should be 3 since it is a complex job)
        check("Nombre d'entretiens = 3 pour poste complexe (Architecte)",
              all(c["nb_interviews"] == 3 for c in plan_items),
              f"Recommandés: {[c['nb_interviews'] for c in plan_items]}")
        
        # Test recommended formats
        check("Format Visioconférence pour candidat hors-ville (Rabat)", c_first["format"] == "Visioconférence")
        check("Format Présentiel pour candidat local avec bon score (75.0)", c_second["format"] == "Présentiel")
        check("Format Téléphone pour filtre rapide si score < 70 (62.0)", c_third["format"] == "Téléphone")
        
    except Exception as e:
        check("Planification des entretiens", False, str(e))
        return

    separator("TEST 2 : VALIDATIONS LÉGALES DE CONSENTEMENT ET D'ENREGISTREMENT")
    
    cand_id = plan_payload["shortlist"][0]["candidate_id"] # Visioconférence
    
    # 2.1 Visioconférence - Enregistrement demandé SANS consentement -> Doit échouer (HTTP 400)
    try:
        payload_fail = {
            "candidate_id": cand_id,
            "job_id": job_id_complex,
            "format": "Visioconférence",
            "slot": "2026-07-09T09:00:00Z",
            "platform": "Google Meet",
            "recording_enabled": True,
            "candidate_consent": False
        }
        r = requests.post(f"{BASE_URL}/v1/create-interview", json=payload_fail)
        check("Visioconférence : rejet si enregistrement demandé sans consentement (HTTP 400)", 
              r.status_code == 400, f"Status: {r.status_code}, Message: {r.text}")
    except Exception as e:
        check("Visioconférence : rejet sans consentement", False, str(e))

    # 2.2 Visioconférence - Enregistrement demandé AVEC consentement -> Doit réussir
    try:
        payload_ok = {
            "candidate_id": cand_id,
            "job_id": job_id_complex,
            "format": "Visioconférence",
            "slot": "2026-07-09T09:00:00Z",
            "platform": "Google Meet",
            "recording_enabled": True,
            "candidate_consent": True
        }
        r = requests.post(f"{BASE_URL}/v1/create-interview", json=payload_ok)
        r.raise_for_status()
        data = r.json()
        check("Visioconférence : succès si enregistrement demandé avec consentement (HTTP 200)", r.status_code == 200)
        check("Visioconférence : URL d'enregistrement présente", "recording_url" in data and data["recording_url"] is not None, data.get("recording_url"))
    except Exception as e:
        check("Visioconférence : succès avec consentement", False, str(e))

    # 2.3 Téléphone - Enregistrement Twilio sans consentement -> Doit échouer (HTTP 400)
    cand_id_tel = plan_payload["shortlist"][1]["candidate_id"] # Téléphone
    try:
        payload_tel_fail = {
            "candidate_id": cand_id_tel,
            "job_id": job_id_complex,
            "format": "Téléphone",
            "slot": "2026-07-09T10:00:00Z",
            "platform": "Twilio",
            "recording_enabled": True,
            "candidate_consent": False
        }
        r = requests.post(f"{BASE_URL}/v1/create-interview", json=payload_tel_fail)
        check("Téléphone : rejet si enregistrement Twilio sans consentement (HTTP 400)", 
              r.status_code == 400, f"Status: {r.status_code}, Message: {r.text}")
    except Exception as e:
        check("Téléphone : rejet sans consentement", False, str(e))

    # 2.4 Téléphone - Enregistrement Twilio avec consentement -> Doit réussir avec transcription et URL
    try:
        payload_tel_ok = {
            "candidate_id": cand_id_tel,
            "job_id": job_id_complex,
            "format": "Téléphone",
            "slot": "2026-07-09T10:00:00Z",
            "platform": "Twilio",
            "recording_enabled": True,
            "candidate_consent": True
        }
        r = requests.post(f"{BASE_URL}/v1/create-interview", json=payload_tel_ok)
        r.raise_for_status()
        data = r.json()
        check("Téléphone : succès si enregistrement Twilio avec consentement (HTTP 200)", r.status_code == 200)
        check("Téléphone : URL d'enregistrement Twilio générée", "recording_url" in data and "twilio" in data["recording_url"], data.get("recording_url"))
        check("Téléphone : Transcription post-appel générée", "transcription" in data and data["transcription"] is not None, data.get("transcription")[:60] + "...")
    except Exception as e:
        check("Téléphone : succès avec consentement", False, str(e))

    # 2.5 Présentiel - Enregistrement demandé -> Doit être interdit (HTTP 400)
    cand_id_pres = plan_payload["shortlist"][2]["candidate_id"] # Présentiel
    try:
        payload_pres_fail = {
            "candidate_id": cand_id_pres,
            "job_id": job_id_complex,
            "format": "Présentiel",
            "slot": "2026-07-09T14:00:00Z",
            "platform": None,
            "recording_enabled": True,
            "candidate_consent": True
        }
        r = requests.post(f"{BASE_URL}/v1/create-interview", json=payload_pres_fail)
        check("Présentiel : rejet si enregistrement automatique demandé (HTTP 400)", 
              r.status_code == 400, f"Status: {r.status_code}, Message: {r.text}")
    except Exception as e:
        check("Présentiel : rejet si enregistrement demandé", False, str(e))

    # 2.6 Présentiel - Pas d'enregistrement demandé -> Doit réussir
    try:
        payload_pres_ok = {
            "candidate_id": cand_id_pres,
            "job_id": job_id_complex,
            "format": "Présentiel",
            "slot": "2026-07-09T14:00:00Z",
            "platform": None,
            "recording_enabled": False,
            "candidate_consent": False
        }
        r = requests.post(f"{BASE_URL}/v1/create-interview", json=payload_pres_ok)
        r.raise_for_status()
        check("Présentiel : succès sans demande d'enregistrement (HTTP 200)", r.status_code == 200)
    except Exception as e:
        check("Présentiel : succès sans demande d'enregistrement", False, str(e))

    # ─── RAPPORT FINAL ────────────────────────────────────────────
    separator("RAPPORT DE VALIDATION FINALE - MODULE 4.6")
    ok = sum(1 for r in RESULTS if r[0] == "OK")
    total = len(RESULTS)
    echecs = [r for r in RESULTS if r[0] == "FAILED"]
    
    print(f"\n  Score : {ok}/{total} tests passés\n")
    if echecs:
        print("  Tests en ÉCHEC :")
        for _, name, detail in echecs:
            print(f"    - {name} : {detail}")
        sys.exit(1)
    else:
        print("  🎉 Tous les critères du Module 4.6 ont été validés avec succès !")
        sys.exit(0)

if __name__ == "__main__":
    run_tests()
