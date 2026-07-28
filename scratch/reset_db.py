import sqlalchemy

def reset_db():
    db_url = "postgresql+psycopg2://mercure:mercure123@localhost:5434/mercure_cv"
    try:
        engine = sqlalchemy.create_engine(db_url)
        with engine.connect() as conn:
            # Drop table
            conn.execute(sqlalchemy.text("DROP TABLE IF EXISTS candidate_records CASCADE;"))
            # Commit transaction if using legacy SQLAlchemy or standard autocommit
            conn.commit()
            print("Successfully dropped table candidate_records!")
    except Exception as e:
        print(f"Error resetting DB: {e}")

if __name__ == "__main__":
    reset_db()
