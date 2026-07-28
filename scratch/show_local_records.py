import sqlalchemy

def show_records():
    db_url = "postgresql+psycopg2://mercure:mercure123@localhost:5434/mercure_cv"
    try:
        engine = sqlalchemy.create_engine(db_url)
        with engine.connect() as conn:
            result = conn.execute(sqlalchemy.text("SELECT candidate_id, filename, bucket, storage_key, status, sender_email, created_at FROM candidate_records;"))
            rows = result.fetchall()
            print(f"Total records in local database: {len(rows)}")
            for row in rows:
                print("--------------------------------------------------")
                print(f"Candidate ID: {row[0]}")
                print(f"Filename:     {row[1]}")
                print(f"Bucket:       {row[2]}")
                print(f"Storage Key:  {row[3]}")
                print(f"Status:       {row[4]}")
                print(f"Sender Email: {row[5]}")
                print(f"Created At:   {row[6]}")
                print("--------------------------------------------------")
    except Exception as e:
        print(f"Error querying DB: {e}")

if __name__ == "__main__":
    show_records()
