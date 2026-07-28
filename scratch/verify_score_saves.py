"""
Test complet : score un CV ET verifie qu'il apparait dans la planification.
"""
import requests, time, sqlalchemy

BASE = "http://localhost:8000"
PDF_PATH = r"C:\Users\HP EliteBook 640 G9\Desktop\AI-Resume-Analyzer\scratch\test_cv_houda.pdf"

# Utiliser un PDF existant en BDD (telecharger depuis MinIO n'est pas simple ici)
# On va juste verifier l'etat APRES que l'utilisateur score un CV

engine = sqlalchemy.create_engine('postgresql+psycopg2://mercure:mercure123@localhost:5434/mercure_cv')

print("Etat AVANT scoring :")
conn = engine.connect()
total_avant = conn.execute(sqlalchemy.text("SELECT COUNT(*) FROM candidate_records WHERE source='score_candidate'")).scalar()
print(f"  CVs avec source='score_candidate' : {total_avant}")
conn.close()

print("\nLe serveur a les nouveaux champs :")
r = requests.get(f"{BASE}/openapi.json")
model = r.json()['paths']['/v1/score_candidate']['post']['requestBody']['content']['multipart/form-data']['schema']['$ref'].split('/')[-1]
fields = list(r.json()['components']['schemas'][model]['properties'].keys())
print(f"  Champs: {fields}")

print("\nVa dans Swagger -> POST /v1/score_candidate -> Try it out")
print("Remplis : resume_file + job_description + sender_name")
print("Puis reviens ici et relance ce script pour verifier la sauvegarde.")

print("\nEtat actuel des CVs scores :")
conn = engine.connect()
res = conn.execute(sqlalchemy.text(
    "SELECT sender_name, ai_score, domaine, niveau_detecte, source, updated_at "
    "FROM candidate_records WHERE ai_score IS NOT NULL ORDER BY updated_at DESC LIMIT 5"
))
for row in res:
    print(f"  {row[0]} | score={row[1]} | domaine={row[2]} | niveau={row[3]} | source={row[4]} | at={str(row[5])[:16]}")
conn.close()
