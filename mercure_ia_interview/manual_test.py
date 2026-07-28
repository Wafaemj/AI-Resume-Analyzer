from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def run_test():
    print("Testing /v1/plan-interviews endpoint...")
    
    # Payload as defined in PLAN_INTERVIEW_REQUEST_EXAMPLE
    payload = {
        "job_id": "JOB-TEST",
        "candidates": [
            {
                "candidate_id": "11111111-1111-1111-1111-111111111111",
                "availability": [
                    "2023-11-01T09:00:00Z",
                    "2023-11-01T14:00:00Z"
                ]
            }
        ]
    }
    
    response = client.post("/v1/plan-interviews", json=payload)
    
    print(f"Status Code: {response.status_code}")
    print("Response JSON:")
    
    import json
    print(json.dumps(response.json(), indent=2))

if __name__ == "__main__":
    run_test()
