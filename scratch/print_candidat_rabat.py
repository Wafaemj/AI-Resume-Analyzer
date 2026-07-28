import requests
import json

r = requests.get('http://localhost:8000/v1/candidates-by-domain?score_min=50.0')
data = r.json()

found = False
for group in data.get("groupes", []):
    for candidate in group.get("senior", []) + group.get("junior", []) + group.get("mid_level", []):
        if candidate["candidate_id"] == "a02eba15-7a58-41ac-82b4-ddbfcdd4b8e5":
            print(json.dumps(candidate, indent=2, ensure_ascii=False))
            found = True

if not found:
    print("Candidate not found in GET endpoint with score_min=50.0")
