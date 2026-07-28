"""
Migration script to add LinkedIn fields to candidate_records table.
"""
from sqlalchemy import text, create_engine

def apply_migration():
    print("Applying migration to add LinkedIn columns...")
    db_url = "postgresql+psycopg2://mercure:mercure123@localhost:5434/mercure_cv"
    engine = create_engine(db_url)
    try:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE candidate_records ADD COLUMN IF NOT EXISTS external_application_id VARCHAR(255);"))
            conn.execute(text("ALTER TABLE candidate_records ADD COLUMN IF NOT EXISTS linkedin_profile_url VARCHAR(1024);"))
            conn.execute(text("ALTER TABLE candidate_records ADD COLUMN IF NOT EXISTS job_title VARCHAR(255);"))
        print("Migration successful! LinkedIn columns added to candidate_records.")
    except Exception as e:
        print(f"Error during migration: {e}")

if __name__ == "__main__":
    apply_migration()
