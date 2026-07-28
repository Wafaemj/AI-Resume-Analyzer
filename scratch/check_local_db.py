import sqlalchemy

def check_local_db():
    db_url = "postgresql+psycopg2://mercure:mercure123@localhost:5434/mercure_cv"
    try:
        engine = sqlalchemy.create_engine(db_url)
        with engine.connect() as conn:
            res = conn.execute(sqlalchemy.text("SELECT candidate_id, filename, status, created_at FROM candidate_records ORDER BY created_at DESC LIMIT 5;"))
            rows = res.fetchall()
            print(f"Found {len(rows)} records in local Postgres:")
            for r in rows:
                print(r)
    except Exception as e:
        print(f"Error checking local DB: {e}")

if __name__ == "__main__":
    check_local_db()
