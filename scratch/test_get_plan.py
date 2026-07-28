import requests, json, sys
sys.stdout.reconfigure(encoding='utf-8')

r = requests.get('http://localhost:8000/v1/plan-interviews-auto?job_id=job-real-complex-6141bb', timeout=30)
print('STATUS:', r.status_code)
data = r.json()

for c in data.get('plan', []):
    print(f"Rang {c['rank']} | Score: {c['score']} | {c['nb_interviews']} entretien(s) | Format: {c['format']}")
    print(f"  Slots: {c['slots']}")
    print(f"  Invitation: {c['invitation_candidat'][:120]}...")
    print()

if data.get('warnings'):
    print("WARNINGS:", data['warnings'])
