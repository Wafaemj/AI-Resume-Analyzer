import sqlalchemy, json

engine = sqlalchemy.create_engine('postgresql+psycopg2://mercure:mercure123@localhost:5434/mercure_cv')
conn = engine.connect()

res = conn.execute(sqlalchemy.text(
    "SELECT sender_name, parsed_json, ai_score, job_id FROM candidate_records "
    "WHERE sender_name ILIKE '%imad%' AND ai_score IS NOT NULL ORDER BY created_at DESC LIMIT 3"
))

for r in res:
    print(f"\n=== {r[0]} | score={r[2]} | job={r[3]} ===")
    data = r[1]
    print(f"  nom dans parsed_json : {data.get('nom')}")
    print(f"  titre/poste_actuel   : {data.get('titre') or data.get('poste_actuel') or data.get('poste') or 'ABSENT'}")
    exp = data.get('experience') or data.get('experiences') or []
    print(f"  Nombre experiences   : {len(exp)}")
    for i, e in enumerate(exp[:3]):
        print(f"    [{i}] poste={e.get('poste')} | duree={e.get('duree')}")

conn.close()
