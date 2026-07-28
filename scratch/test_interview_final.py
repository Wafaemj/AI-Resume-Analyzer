import sys
import os
import uuid
import json

# Force output encoding to UTF-8 for Windows PowerShell output formatting
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# Ensure project root is in path so we can import api and app
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from dotenv import load_dotenv
load_dotenv()

from fastapi.testclient import TestClient
from api import app

client = TestClient(app)

RESULTS = []

def check(name, passed, detail=""):
    icon = "[OK]" if passed else "[FAILED]"
    RESULTS.append((icon, name, detail))
    print(f"  {icon} {name}" + (f" -> {detail}" if detail else ""))

def separator(title):
    print(f"\n{'='*70}")
    print(f"  {title}")
    print(f"{'='*70}")

def run_tests():
    separator("LANCEMENT DES TESTS DU MODULE DE PLANIFICATION FINALISÉ")

    # Calendrier de base avec 3 créneaux
    recruiter_calendar = [
        {"start_time": "2026-07-15T09:00:00Z", "end_time": "2026-07-15T10:00:00Z"},
        {"start_time": "2026-07-15T10:00:00Z", "end_time": "2026-07-15T11:00:00Z"},
        {"start_time": "2026-07-15T14:00:00Z", "end_time": "2026-07-15T15:00:00Z"}
    ]

    # --- TEST 1, 2, 3: Nombre d'entretiens selon profil et score ---
    # Junior + score > 80 -> 1 round
    # Junior + score 65-80 -> 2 rounds
    # Mid-level (sans mot-clé) -> 2 rounds
    # Senior/Complexe -> 3 rounds
    payload_nb_rounds = {
        "job_criteria": {
            "title": "Ingénieur DevOps",
            "experience_level": "Débutant / Junior (0-2 ans)",
            "location": "Casablanca",
            "raw_description": "Poste de développeur débutant."
        },
        "shortlist": [
            {"candidate_id": str(uuid.uuid4()), "score": 85.0, "location": "Casablanca"}, # Junior + >80 -> 1
            {"candidate_id": str(uuid.uuid4()), "score": 70.0, "location": "Casablanca"}  # Junior + 65-80 -> 2
        ],
        "recruiter_calendar": recruiter_calendar
    }

    try:
        response = client.post("/v1/plan-interviews", json=payload_nb_rounds)
        if response.status_code != 200:
            print(f"ERROR: status_code={response.status_code}, content={response.text}")
        assert response.status_code == 200
        data = response.json()
        plan = data["plan"]
        
        # Test 1: Junior + score > 80 -> 1
        check("1. Candidat junior avec score > 80 reçoit 1 entretien", plan[0]["nb_interviews"] == 1, f"Recommandé : {plan[0]['nb_interviews']}")
        
        # Test 2: Junior avec score 65-80 reçoit 2 entretiens
        check("2. Candidat junior avec score 65-80 reçoit 2 entretiens", plan[1]["nb_interviews"] == 2, f"Recommandé : {plan[1]['nb_interviews']}")
    except Exception as e:
        check("1 & 2. Validation rounds junior", False, str(e))

    # Test 3: Senior ou complexe -> 3 rounds
    payload_complex = {
        "job_criteria": {
            "title": "Architecte Infrastructure Cloud Senior", # Senior + Architecte -> Complex
            "experience_level": "Expert (5 ans et plus)",
            "location": "Casablanca",
            "raw_description": "Recherche d'un architecte principal."
        },
        "shortlist": [
            {"candidate_id": str(uuid.uuid4()), "score": 90.0, "location": "Casablanca"}
        ],
        "recruiter_calendar": recruiter_calendar
    }

    try:
        response = client.post("/v1/plan-interviews", json=payload_complex)
        if response.status_code != 200:
            print(f"ERROR: status_code={response.status_code}, content={response.text}")
        assert response.status_code == 200
        data = response.json()
        plan = data["plan"]
        check("3. Poste senior ou complexe reçoit 3 entretiens", plan[0]["nb_interviews"] == 3, f"Recommandé : {plan[0]['nb_interviews']}")
    except Exception as e:
        check("3. Validation rounds senior/complexe", False, str(e))

    # --- TEST 4: Tri des candidats par score décroissant ---
    payload_sorting = {
        "job_criteria": {
            "title": "Développeur Python",
            "experience_level": "Intermédiaire (3-5 ans)",
            "location": "Casablanca"
        },
        "shortlist": [
            {"candidate_id": "cand-low", "score": 68.0, "location": "Casablanca"},
            {"candidate_id": "cand-high", "score": 88.0, "location": "Casablanca"},
            {"candidate_id": "cand-mid", "score": 75.0, "location": "Casablanca"}
        ],
        "recruiter_calendar": recruiter_calendar
    }

    try:
        response = client.post("/v1/plan-interviews", json=payload_sorting)
        if response.status_code != 200:
            print(f"ERROR: status_code={response.status_code}, content={response.text}")
        assert response.status_code == 200
        data = response.json()
        plan = data["plan"]
        
        # Vérifier l'ordre de passage trié
        sorted_correctly = (
            plan[0]["candidate_id"] == "cand-high" and 
            plan[1]["candidate_id"] == "cand-mid" and 
            plan[2]["candidate_id"] == "cand-low"
        )
        check("4. Les candidats sont triés du meilleur score au moins bon score", sorted_correctly, f"Ordre obtenu : {[p['candidate_id'] for p in plan]}")
        check("   Le candidat avec le score le plus élevé passe au rang 1", plan[0]["rank"] == 1, f"Rang de cand-high : {plan[0]['rank']}")
    except Exception as e:
        check("4. Tri et classement des candidats", False, str(e))

    # --- TEST 5: Exactement 3 créneaux retournés en mode standard ---
    try:
        response = client.post("/v1/plan-interviews", json=payload_sorting)
        assert response.status_code == 200
        data = response.json()
        plan = data["plan"]
        all_have_3_slots = all(len(p["slots"]) == 3 for p in plan)
        check("5. Chaque candidat reçoit exactement 3 créneaux (quand disponibles)", all_have_3_slots, f"Créneaux par candidat : {[len(p['slots']) for p in plan]}")
    except Exception as e:
        check("5. Nombre de créneaux", False, str(e))

    # --- TEST 6 & 7: Formats d'entretien (Hors ville -> Visio, Local + Elevé -> Présentiel) ---
    payload_formats = {
        "job_criteria": {
            "title": "Développeur React",
            "experience_level": "Confirmé (3 ans et plus)",
            "location": "Casablanca"
        },
        "shortlist": [
            {"candidate_id": "cand-remote", "score": 78.0, "location": "Rabat"}, # Hors-ville (Rabat vs Casablanca) -> Visio
            {"candidate_id": "cand-local-high", "score": 78.0, "location": "Casablanca"}, # Local + score >=70 -> Présentiel
            {"candidate_id": "cand-local-low", "score": 62.0, "location": "Casablanca"} # Local + score <70 -> Téléphone
        ],
        "recruiter_calendar": recruiter_calendar
    }

    try:
        response = client.post("/v1/plan-interviews", json=payload_formats)
        if response.status_code != 200:
            print(f"ERROR: status_code={response.status_code}, content={response.text}")
        assert response.status_code == 200
        data = response.json()
        plan = data["plan"]
        
        # Trouver les candidats dans le plan
        c_remote = next(p for p in plan if p["candidate_id"] == "cand-remote")
        c_local_high = next(p for p in plan if p["candidate_id"] == "cand-local-high")
        c_local_low = next(p for p in plan if p["candidate_id"] == "cand-local-low")
        
        check("6. Un candidat hors ville reçoit un format visioconférence", c_remote["format"] == "Visioconférence", f"Format : {c_remote['format']}")
        check("7. Un entretien final local (score >= 70) reçoit un format présentiel", c_local_high["format"] == "Présentiel", f"Format : {c_local_high['format']}")
        check("   Un premier filtre rapide local (score < 70) reçoit un format téléphone", c_local_low["format"] == "Téléphone", f"Format : {c_local_low['format']}")
    except Exception as e:
        check("6 & 7. Formats d'entretien", False, str(e))

    # --- TEST 8 & 9 & 10: Invitations candidat + recruteur + liens visio ou adresses ---
    try:
        response = client.post("/v1/plan-interviews", json=payload_formats)
        assert response.status_code == 200
        data = response.json()
        plan = data["plan"]
        
        c_remote = next(p for p in plan if p["candidate_id"] == "cand-remote")
        c_local_high = next(p for p in plan if p["candidate_id"] == "cand-local-high")
        
        # Vérifier invitation candidat
        check("8. L'invitation candidat est générée", bool(c_remote["invitation_candidat"]), "Présente")
        
        # Vérifier invitation recruteur
        check("9. L'invitation recruteur est générée", bool(c_remote["invitation_recruteur"]), "Présente")
        
        # Vérifier présence de détails logistiques conformes
        has_visio_link = "meet.google.com" in c_remote["location_details"] or "zoom" in c_remote["location_details"] or "teams" in c_remote["location_details"]
        check("10. Le lien visio est présent pour le format visioconférence", has_visio_link, c_remote["location_details"])
        
        has_address = "Bureaux de" in c_local_high["location_details"]
        check("    L'adresse physique est présente pour le format présentiel", has_address, c_local_high["location_details"])
    except Exception as e:
        check("8 & 9 & 10. Invitations et détails logistiques", False, str(e))

    # --- TEST ADJUSTMENT 1: Moins de 3 créneaux dans l'agenda ---
    payload_few_slots = {
        "job_criteria": {"title": "Développeur Python", "location": "Casablanca"},
        "shortlist": [{"candidate_id": "cand-test", "score": 80.0, "location": "Casablanca"}],
        "recruiter_calendar": recruiter_calendar[:2] # Seulement 2 créneaux
    }

    try:
        response = client.post("/v1/plan-interviews", json=payload_few_slots)
        if response.status_code != 200:
            print(f"ERROR: status_code={response.status_code}, content={response.text}")
        assert response.status_code == 200
        data = response.json()
        plan = data["plan"]
        
        check("Adj 1. Si < 3 créneaux réels disponibles, retourner uniquement ceux-ci sans fallback", 
              len(plan[0]["slots"]) == 2, f"Créneaux retournés: {plan[0]['slots']}")
        
        has_warning = len(data.get("warnings", [])) > 0
        check("      Un warning clair est inclus dans la réponse", has_warning, data.get("warnings"))
    except Exception as e:
        check("Adj 1. Gestion du warning et blocage fallback", False, str(e))

    # --- TEST ADJUSTMENT 2: Score de tri par priorité (final_score -> ai_score -> score -> ats_score) ---
    payload_score_priorities = {
        "job_criteria": {"title": "Développeur Python", "location": "Casablanca"},
        "shortlist": [
            # cand-a: final_score = 90
            {"candidate_id": "cand-a", "score": 75.0, "final_score": 90.0, "location": "Casablanca"},
            # cand-b: score = 85 (sans final_score)
            {"candidate_id": "cand-b", "score": 85.0, "location": "Casablanca"},
            # cand-c: score = 65 (sans final_score)
            {"candidate_id": "cand-c", "score": 65.0, "location": "Casablanca"}
        ],
        "recruiter_calendar": recruiter_calendar
    }

    try:
        response = client.post("/v1/plan-interviews", json=payload_score_priorities)
        if response.status_code != 200:
            print(f"ERROR: status_code={response.status_code}, content={response.text}")
        assert response.status_code == 200
        data = response.json()
        plan = data["plan"]
        
        correct_sorting = (
            plan[0]["candidate_id"] == "cand-a" and # Score utilisé: final_score (90.0)
            plan[1]["candidate_id"] == "cand-b" and # Score utilisé: score (85.0)
            plan[2]["candidate_id"] == "cand-c"    # Score utilisé: score (65.0)
        )
        check("Adj 2. Le tri utilise final_score en priorité sur score", correct_sorting, f"Ordre obtenu : {[p['candidate_id'] for p in plan]}")
        
        # Output final de /v1/plan-interviews pour démonstration
        print("\n--- OUTPUT FINAL DU MODULE DE PLANIFICATION (/v1/plan-interviews) ---")
        print(json.dumps(data, indent=2, ensure_ascii=False))
        print("----------------------------------------------------------------------")
        
    except Exception as e:
        check("Adj 2. Priorité des scores", False, str(e))

    # --- RAPPORT FINAL ---
    separator("RAPPORT FINAL DE VALIDATION DES TESTS DE PLANIFICATION")
    passed_count = sum(1 for r in RESULTS if "OK" in r[0])
    total_count = len(RESULTS)
    print(f"Bilan : {passed_count}/{total_count} assertions validées.")
    
    failures = [r for r in RESULTS if "FAILED" in r[0]]
    if failures:
        print("\nAssertions en ÉCHEC :")
        for f in failures:
            print(f"  - {f[1]} : {f[2]}")
        sys.exit(1)
    else:
        print("\n🎉 Félicitations ! Toutes les spécifications métier et les ajustements de planification sont 100% validés et opérationnels !")
        sys.exit(0)

if __name__ == "__main__":
    run_tests()
