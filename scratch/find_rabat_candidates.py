import sqlalchemy
import json

db_url = "postgresql+psycopg2://mercure:mercure123@localhost:5434/mercure_cv"
engine = sqlalchemy.create_engine(db_url)
with engine.connect() as conn:
    res = conn.execute(sqlalchemy.text("SELECT candidate_id, sender_name, parsed_json FROM candidate_records;"))
    rows = res.fetchall()
    print("Candidates with their addresses:")
    for r in rows:
        parsed = r[2] or {}
        addr = parsed.get("adresse") or parsed.get("ville") or "Not found"
        hors = parsed.get("hors_casablanca", "Not found")
        print(f"- {r[1]} (ID: {r[0]}) | Address: {addr} | Hors Casa: {hors}")
