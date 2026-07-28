import requests
import uuid
import sys

# Ensure UTF-8 output on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE_URL = "http://localhost:8000"

def separator(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")

def check(name, passed, detail=""):
    icon = "[OK]" if passed else "[FAIL]"
    print(f"  {icon} {name}" + (f" -> {detail}" if detail else ""))
    if not passed:
        raise AssertionError(f"Test failed: {name} -> {detail}")

def run_tests():
    # Génération d'identifiants uniques pour cette session de test
    job_id_invalid = f"JOB-TEST-INVALID-{uuid.uuid4().hex[:6]}"
    job_id_valid = f"JOB-TEST-VALID-{uuid.uuid4().hex[:6]}"

    # ──────────────────────────────────────────────────────────────────────────
    # TEST 1 : Besoin inexistant (Attendu : HTTP 404)
    # ──────────────────────────────────────────────────────────────────────────
    separator("TEST 1 : Besoin inexistant (HTTP 404)")
    try:
        r = requests.post(f"{BASE_URL}/v1/generate-offer", json={
            "job_id": f"NON-EXISTENT-{uuid.uuid4().hex[:6]}",
            "tone": "attractif"
        }, timeout=15)
        
        check("Status code is 404", r.status_code == 404, f"Got: {r.status_code}")
        body = r.json()
        check("Code is NEED_NOT_FOUND", body.get("code") == "NEED_NOT_FOUND", f"Got code: {body.get('code')}")
    except Exception as e:
        check("Test 1 execution", False, str(e))

    # ──────────────────────────────────────────────────────────────────────────
    # TEST 2 : Besoin incohérent (Attendu : HTTP 409 - NEED_NOT_VALIDATED)
    # ──────────────────────────────────────────────────────────────────────────
    separator("TEST 2 : Besoin incohérent (HTTP 409)")
    try:
        # Création du besoin incohérent (Stage + Senior + 8 ans d'expérience)
        payload_need_invalid = {
            "job_id": job_id_invalid,
            "title": "Directeur Financier",
            "contract_type": "Stage",
            "experience_level": "Senior avec plus de 8 ans d'expérience",
            "raw_description": "Nous cherchons un Directeur Financier Senior."
        }
        
        # Analyser le besoin (obtient le statut MANUAL_REVIEW_REQUIRED)
        r_analyze = requests.post(f"{BASE_URL}/v1/analyze-need", json=payload_need_invalid, timeout=15)
        check("Analyse besoin incohérent (HTTP 200)", r_analyze.status_code == 200, f"Status: {r_analyze.status_code}")
        check("Le statut retourné est MANUAL_REVIEW_REQUIRED", r_analyze.json().get("status") == "MANUAL_REVIEW_REQUIRED")
        
        # Tenter de générer une offre
        r_gen = requests.post(f"{BASE_URL}/v1/generate-offer", json={
            "job_id": job_id_invalid,
            "tone": "attractif"
        }, timeout=15)
        
        check("Génération refusée avec HTTP 409", r_gen.status_code == 409, f"Got: {r_gen.status_code}")
        body_gen = r_gen.json()
        check("Code is NEED_NOT_VALIDATED", body_gen.get("code") == "NEED_NOT_VALIDATED", f"Got code: {body_gen.get('code')}")
        check("Status is MANUAL_REVIEW_REQUIRED", body_gen.get("status") == "MANUAL_REVIEW_REQUIRED", f"Got status: {body_gen.get('status')}")
    except Exception as e:
        check("Test 2 execution", False, str(e))

    # ──────────────────────────────────────────────────────────────────────────
    # TEST 3 : Besoin valide et pas d'offre (Attendu : HTTP 200 - Génération OK)
    # ──────────────────────────────────────────────────────────────────────────
    separator("TEST 3 : Besoin valide et pas d'offre (HTTP 200)")
    try:
        # Création du besoin valide (CDI + Mid-level)
        payload_need_valid = {
            "job_id": job_id_valid,
            "title": "Développeur Python Mid-Level",
            "contract_type": "CDI",
            "experience_level": "Confirmé (3 à 5 ans)",
            "raw_description": "Recherche d'un développeur Python pour intégrer l'équipe backend."
        }
        
        # Analyser le besoin (obtient le statut ANALYZED)
        r_analyze = requests.post(f"{BASE_URL}/v1/analyze-need", json=payload_need_valid, timeout=30)
        check("Analyse besoin valide (HTTP 200)", r_analyze.status_code == 200, f"Status: {r_analyze.status_code}")
        check("Le statut retourné est ANALYZED", r_analyze.json().get("status") == "ANALYZED")
        
        # Tenter de générer l'offre
        r_gen = requests.post(f"{BASE_URL}/v1/generate-offer", json={
            "job_id": job_id_valid,
            "tone": "attractif"
        }, timeout=45)
        
        check("Génération acceptée avec HTTP 200", r_gen.status_code == 200, f"Got: {r_gen.status_code}")
        body_gen = r_gen.json()
        check("offer_id est présent", "offer_id" in body_gen)
        check("fiche_de_poste est présente", len(body_gen.get("fiche_de_poste", "")) > 100)
    except Exception as e:
        check("Test 3 execution", False, str(e))

    # ──────────────────────────────────────────────────────────────────────────
    # TEST 4 : Offre déjà existante (Attendu : HTTP 409 - OFFER_ALREADY_EXISTS)
    # ──────────────────────────────────────────────────────────────────────────
    separator("TEST 4 : Offre déjà existante (HTTP 409)")
    try:
        # Tenter de générer une offre à nouveau pour le même besoin validé
        r_gen = requests.post(f"{BASE_URL}/v1/generate-offer", json={
            "job_id": job_id_valid,
            "tone": "attractif"
        }, timeout=15)
        
        check("Deuxième génération refusée avec HTTP 409", r_gen.status_code == 409, f"Got: {r_gen.status_code}")
        body_gen = r_gen.json()
        check("Code is OFFER_ALREADY_EXISTS", body_gen.get("code") == "OFFER_ALREADY_EXISTS", f"Got code: {body_gen.get('code')}")
        check("job_id correspond", body_gen.get("job_id") == job_id_valid, f"Got job_id: {body_gen.get('job_id')}")
    except Exception as e:
        check("Test 4 execution", False, str(e))

    separator("TOUS LES TESTS SONT PASSÉS AVEC SUCCÈS")

if __name__ == "__main__":
    run_tests()
