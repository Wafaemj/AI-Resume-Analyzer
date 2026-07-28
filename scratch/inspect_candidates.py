import sqlalchemy
import json

db_url = "postgresql+psycopg2://mercure:mercure123@localhost:5434/mercure_cv"
engine = sqlalchemy.create_engine(db_url)
with engine.connect() as conn:
    res = conn.execute(sqlalchemy.text("SELECT candidate_id, sender_name, job_id, ai_score, status, domaine, niveau_detecte, parsed_json FROM candidate_records WHERE sender_name = 'Houda Rabat Candidate';"))
    rows = res.fetchall()
    print(f"Found {len(rows)} matching candidates in DB:")
    for r in rows:
        print("ID:", r[0])
        print("Name:", r[1])
        print("Job ID:", r[2])
        print("Score:", r[3])
        print("Status:", r[4])
        print("Domaine:", r[5])
        print("Niveau:", r[6])
        print("Parsed JSON:")
        print(json.dumps(r[7], indent=2, ensure_ascii=False))
