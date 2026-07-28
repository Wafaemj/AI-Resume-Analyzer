import requests
import json
import uuid

BASE_URL = "http://127.0.0.1:8000"

def test_interview_flow():
    print("Starting integration test for Interview Flow...")
    
    # 1. Create a job need using /v1/analyze-need
    job_id = f"test-job-{uuid.uuid4().hex[:6]}"
    print(f"\n1. Registering job need '{job_id}'...")
    need_payload = {
        "job_id": job_id,
        "title": "Ingénieur DevOps Senior",
        "department": "Tech",
        "contract_type": "CDI",
        "location": "Casablanca",
        "experience_level": "Senior (5 ans et plus)",
        "education_level": "Bac+5",
        "must_have_skills": ["Docker", "Kubernetes", "CI/CD"],
        "raw_description": "Nous cherchons un ingénieur DevOps senior pour structurer nos pipelines de déploiement."
    }
    
    try:
        res_need = requests.post(f"{BASE_URL}/v1/analyze-need", json=need_payload)
        res_need.raise_for_status()
        print("Job need registered successfully.")
    except Exception as e:
        print(f"Failed to register job need: {e}")
        return

    # 2. Plan interviews using /v1/plan-interviews
    print("\n2. Planning interviews for shortlist...")
    plan_payload = {
        "job_id": job_id,
        "shortlist": [
            {
                "candidate_id": str(uuid.uuid4()),
                "score": 85.5,
                "location": "Rabat"  # Remote candidate -> Visioconférence
            },
            {
                "candidate_id": str(uuid.uuid4()),
                "score": 68.0,
                "location": "Casablanca"  # Local candidate, moderate score -> Téléphone
            },
            {
                "candidate_id": str(uuid.uuid4()),
                "score": 75.0,
                "location": "Casablanca"  # Local candidate, high score -> Présentiel (because senior post + mid score)
            }
        ],
        "recruiter_calendar": [
            {"start_time": "2026-07-09T09:00:00Z", "end_time": "2026-07-09T10:00:00Z"},
            {"start_time": "2026-07-09T10:00:00Z", "end_time": "2026-07-09T11:00:00Z"},
            {"start_time": "2026-07-09T14:00:00Z", "end_time": "2026-07-09T15:00:00Z"},
            {"start_time": "2026-07-10T09:00:00Z", "end_time": "2026-07-10T10:00:00Z"},
            {"start_time": "2026-07-10T10:00:00Z", "end_time": "2026-07-10T11:00:00Z"},
            {"start_time": "2026-07-10T11:00:00Z", "end_time": "2026-07-10T12:00:00Z"}
        ]
    }
    
    try:
        res_plan = requests.post(f"{BASE_URL}/v1/plan-interviews", json=plan_payload)
        res_plan.raise_for_status()
        plan_data = res_plan.json()
        print("Proposed Plan:")
        print(json.dumps(plan_data, indent=2, ensure_ascii=False))
        
        # Verify sorting (first should be candidate with highest score)
        plan_items = plan_data.get("plan", [])
        assert len(plan_items) == 3, "Plan should contain exactly 3 candidates."
        
        # Candidate 1: score 85.5 (Rabat) -> should be sorted first
        c1 = plan_items[0]
        assert c1["format"] == "Visioconférence", f"Expected Visioconférence for remote candidate, got {c1['format']}"
        # Since job is DevOps Senior, all candidates should be recommended 3 interviews (as senior/complex job)
        assert c1["nb_interviews"] == 3, f"Expected 3 interviews for senior job, got {c1['nb_interviews']}"
        assert len(c1["slots"]) == 3, "Expected 3 slots options per candidate."
        
        # Candidate 2 (moderate score) -> Téléphone
        c2 = plan_items[2] # sorted last because score 68.0 is lowest of the three (85.5, 75.0, 68.0)
        assert c2["format"] == "Téléphone", f"Expected Téléphone for local candidate with score 68.0, got {c2['format']}"
        
        print("Plan validation passed successfully!")
    except Exception as e:
        print(f"Failed to plan interviews: {e}")
        return

    # 3. Create an interview using /v1/create-interview
    print("\n3. Creating scheduled interview...")
    chosen_candidate = plan_items[0]
    chosen_slot = chosen_candidate["slots"][0]
    
    create_payload = {
        "candidate_id": chosen_candidate["candidate_id"],
        "job_id": job_id,
        "format": chosen_candidate["format"],
        "slot": chosen_slot,
        "platform": "Teams"
    }
    
    try:
        res_create = requests.post(f"{BASE_URL}/v1/create-interview", json=create_payload)
        res_create.raise_for_status()
        create_data = res_create.json()
        print("Created Interview Response:")
        print(json.dumps(create_data, indent=2, ensure_ascii=False))
        
        assert "event_id" in create_data, "Expected event_id in response."
        assert create_data["invite_sent"] is True, "Expected invite_sent to be True."
        assert "teams.microsoft.com" in create_data["link"].lower(), f"Expected Teams link, got {create_data['link']}"
        
        print("Interview creation validation passed successfully!")
        print("\n[SUCCESS] Integration test for Interview Flow finished successfully!")
    except Exception as e:
        print(f"Failed to create interview: {e}")
        return

if __name__ == "__main__":
    test_interview_flow()
