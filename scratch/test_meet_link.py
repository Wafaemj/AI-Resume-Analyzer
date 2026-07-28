import requests, json, sys
sys.stdout.reconfigure(encoding='utf-8')

# Test avec un candidat de Rabat (hors-ville) -> doit générer un lien Meet
payload = {
    "job_id": "job-real-complex-6141bb",
    "shortlist": [
        {
            "candidate_id": "3110e2c1-49d2-4af9-928b-076b5b7e3b2c",
            "score": 88.0,
            "location": "Rabat"   # <- hors-ville = Visioconférence + Meet
        },
        {
            "candidate_id": "a688418a-7492-458d-b8ad-f1aae47eac6a",
            "score": 84.0,
            "location": "Casablanca"  # <- local = Présentiel, pas de Meet
        }
    ],
    "recruiter_calendar": [
        {"start_time": "2026-07-20T09:00:00Z", "end_time": "2026-07-20T10:00:00Z"},
        {"start_time": "2026-07-20T11:00:00Z", "end_time": "2026-07-20T12:00:00Z"},
        {"start_time": "2026-07-21T14:00:00Z", "end_time": "2026-07-21T15:00:00Z"}
    ]
}

r = requests.post('http://localhost:8000/v1/plan-interviews', json=payload, timeout=30)
print('STATUS:', r.status_code)
data = r.json()

for c in data.get('plan', []):
    print(f"\nRang {c['rank']} | Score: {c['score']} | Format: {c['format']}")
    print(f"  location_details : {c['location_details']}")
    print(f"  Invitation (extrait) : {c['invitation_candidat'][:200]}")
