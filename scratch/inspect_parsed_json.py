import sqlalchemy
import json

db_url = "postgresql+psycopg2://mercure:mercure123@localhost:5434/mercure_cv"
engine = sqlalchemy.create_engine(db_url)
with engine.connect() as conn:
    res = conn.execute(sqlalchemy.text("SELECT parsed_json FROM candidate_records WHERE candidate_id = '3110e2c1-49d2-4af9-928b-076b5b7e3b2c';"))
    row = res.fetchone()
    print("Parsed JSON:")
    print(json.dumps(row[0] if row else {}, indent=2, ensure_ascii=False))
