from fastapi.testclient import TestClient
from app.main import app
import json
from datetime import datetime, timezone, timedelta

client = TestClient(app)

def run_test():
    print("Testing /v1/create-interview endpoint...")
    
    now = datetime.now(timezone.utc)
    future_date = now + timedelta(days=2)
    
    payload = {
        "candidate": {
            "candidate_id": "accfa62c-67e3-4a96-9d14-34f161bb2f0d",
            "candidate_name": "Candidat Test"
        },
        "job": {
            "job_id": "JOB-123",
            "job_title": "Développeur"
        },
        "recruiter": {
            "recruiter_id": "rec-001",
            "recruiter_name": "Alice Recruteur",
            "recruiter_email": "alice@example.com"
        },
        "planning": {
            "session_id": "sess-test-01",
            "scheduled_at": future_date.isoformat(),
            "duration_minutes": 45,
            "interview_format": "video",
            "provider": "google_meet"
        },
        "recording": {
            "recording_enabled": False,
            "candidate_consent": False
        },
        "guide": {
            "guide_id": "guide-123",
            "total_questions": 10
        }
    }
    
    response = client.post("/v1/create-interview", json=payload)
    
    print(f"Status Code: {response.status_code}")
    print("Response JSON:")
    
    try:
        print(json.dumps(response.json(), indent=2))
    except Exception as e:
        print(response.text)

if __name__ == "__main__":
    run_test()
