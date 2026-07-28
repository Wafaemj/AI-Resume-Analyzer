import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

import requests
import sqlalchemy

BASE = "http://localhost:8000"

print("=" * 60)
print("DIAGNOSTIC - MODULE PLANIFICATION ENTRETIENS")
print("=" * 60)

# 1. Endpoints
print("\n[1] ENDPOINTS PLANIFICATION DISPONIBLES")
r = requests.get(f"{BASE}/openapi.json")
paths = r.json()["paths"]
for ep in sorted(paths.keys()):
    if any(k in ep for k in ["plan", "interview", "score", "candidate", "domain"]):
        m = list(paths[ep].keys())[0].upper()
        summary = paths[ep][list(paths[ep].keys())[0]].get("summary","")[:60]
        print(f"  {m} {ep}")
        print(f"       => {summary}")

# 2. BDD
print("\n[2] ETAT CVS EN BASE")
engine = sqlalchemy.create_engine('postgresql+psycopg2://mercure:mercure123@localhost:5434/mercure_cv')
conn = engine.connect()

total = conn.execute(sqlalchemy.text("SELECT COUNT(*) FROM candidate_records")).scalar()
scored = conn.execute(sqlalchemy.text("SELECT COUNT(*) FROM candidate_records WHERE ai_score IS NOT NULL")).scalar()
parsed_scored = conn.execute(sqlalchemy.text("SELECT COUNT(*) FROM candidate_records WHERE status='PARSED' AND ai_score IS NOT NULL")).scalar()

print(f"  Total CVs            : {total}")
print(f"  Avec score (ai_score): {scored}")
print(f"  PARSED + score       : {parsed_scored}  <-- disponibles pour planification")

# 3. Detail des scorés
print("\n[3] CVS SCORES (max 10)")
res = conn.execute(sqlalchemy.text(
    "SELECT sender_name, ai_score, job_id, domaine, niveau_detecte "
    "FROM candidate_records WHERE ai_score IS NOT NULL ORDER BY ai_score DESC LIMIT 10"
))
for row in res:
    print(f"  {row[0]} | score={row[1]} | job={row[2]} | domaine={row[3]} | niveau={row[4]}")

# 4. Test plan-interviews-auto
print("\n[4] TEST /v1/plan-interviews-auto")
r2 = requests.get(f"{BASE}/v1/plan-interviews-auto?job_id=job-real-complex-6141bb")
print(f"  Status: {r2.status_code}")
if r2.status_code == 200:
    d = r2.json()
    print(f"  Junior   : {len(d.get('junior', []))}")
    print(f"  Mid-level: {len(d.get('mid_level', []))}")
    print(f"  Senior   : {len(d.get('senior', []))}")
    print(f"  Total    : {d.get('total_candidats')}")
else:
    print(f"  ERREUR: {r2.text[:300]}")

# 5. Test candidates-by-domain
print("\n[5] TEST /v1/candidates-by-domain")
r3 = requests.get(f"{BASE}/v1/candidates-by-domain")
print(f"  Status: {r3.status_code}")
if r3.status_code == 200:
    d2 = r3.json()
    print(f"  Total candidats scores : {d2['total_candidats']}")
    print(f"  Domaines               : {d2['total_domaines']}")
    for g in d2['groupes']:
        print(f"  [{g['domaine']}] Junior={len(g['junior'])} Mid={len(g['mid_level'])} Senior={len(g['senior'])}")

# 6. Info score_candidate
print("\n[6] ENDPOINT /v1/score_candidate")
spec = r.json()
ep_info = spec["paths"].get("/v1/score_candidate", {})
if ep_info:
    m = list(ep_info.keys())[0]
    print(f"  Methode: {m.upper()}")
    print(f"  Summary: {ep_info[m].get('summary','')}")
    params = ep_info[m].get("parameters", [])
    print(f"  Params query: {[p['name'] for p in params]}")
    body = ep_info[m].get("requestBody")
    print(f"  Body requis: {'OUI' if body else 'NON'}")

print("\n" + "=" * 60)
print("FIN DIAGNOSTIC")
conn.close()
