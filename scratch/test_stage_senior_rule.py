import sys
import os
import json
from dotenv import load_dotenv

# Ensure project root is in path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# Load env variables
load_dotenv()

from app.services.need_service import analyze_job_need

def run_test():
    print("Testing Stage vs Senior/Expert rule based on Description priority...")
    
    # ── TEST CASE A: Description confirms Senior (should keep Senior, flag Stage as anomaly)
    print("\n--- Test Case A: Description confirms Senior ---")
    try:
        result_a = analyze_job_need(
            job_id="test-job-priority-senior",
            title="Développeur Python Senior",
            contract_type="Stage",
            experience_level="Senior / Expert avec 5 ans d'expérience ou plus",
            must_have_skills=["Python", "SQL"],
            raw_description="Nous cherchons un ingénieur senior expérimenté pour concevoir l'architecture de notre API complexe."
        )
        
        print(f"Status: {result_a.get('status')}")
        print(f"Titre reformulé: {result_a.get('titre_reformule')}")
        print(f"Incohérences: {json.dumps(result_a.get('incoherences'), indent=2, ensure_ascii=False)}")
        
        assert result_a.get("status") == "MANUAL_REVIEW_REQUIRED", "Status should be MANUAL_REVIEW_REQUIRED!"
        assert len(result_a.get("incoherences", [])) > 0, "Should have detected inconsistencies!"
        # Title should NOT be downgraded to Stage because description confirms Senior
        assert "senior" in result_a.get("titre_reformule", "").lower() or "confirmé" in result_a.get("titre_reformule", "").lower() or "senior" in result_a.get("besoin_reformule", "").lower(), "Title or description should retain senior/confirmé intent"
        print("[SUCCESS] Test Case A passed!")
    except Exception as exc:
        print(f"[FAIL] Test Case A failed: {exc}")

    # ── TEST CASE B: Description confirms Stage (should downgrade Title to Stage, flag Senior as anomaly)
    print("\n--- Test Case B: Description confirms Stage ---")
    try:
        result_b = analyze_job_need(
            job_id="test-job-priority-stage",
            title="Développeur Python Senior",
            contract_type="Stage",
            experience_level="Senior / Expert avec 5 ans d'expérience ou plus",
            must_have_skills=["Python", "SQL"],
            raw_description="Nous cherchons un stagiaire de fin d'études PFE pour nous accompagner sur le développement de notre API."
        )
        
        print(f"Status: {result_b.get('status')}")
        print(f"Titre reformulé: {result_b.get('titre_reformule')}")
        print(f"Incohérences: {json.dumps(result_b.get('incoherences'), indent=2, ensure_ascii=False)}")
        
        assert result_b.get("status") == "MANUAL_REVIEW_REQUIRED", "Status should be MANUAL_REVIEW_REQUIRED!"
        assert len(result_b.get("incoherences", [])) > 0, "Should have detected inconsistencies!"
        # Title should be downgraded to Stage because description confirms Stage
        assert "senior" not in result_b.get("titre_reformule", "").lower(), "Title should not contain senior"
        assert "expert" not in result_b.get("titre_reformule", "").lower(), "Title should not contain expert"
        assert "stage" in result_b.get("titre_reformule", "").lower() or "stagiaire" in result_b.get("titre_reformule", "").lower(), "Title should be stage-coherent"
        print("[SUCCESS] Test Case B passed!")
    except Exception as exc:
        print(f"[FAIL] Test Case B failed: {exc}")

if __name__ == "__main__":
    run_test()
