import sys
import os

# Add parent directory to path so we can import app if needed
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy import create_engine, text

def run_migration():
    db_url = "postgresql+psycopg2://mercure:mercure123@localhost:5434/mercure_cv"
    try:
        engine = create_engine(db_url)
        print("Connecting to database to execute CandidateRecord migration...")
        
        with engine.begin() as conn:
            print("Adding ats_score column...")
            conn.execute(text("ALTER TABLE candidate_records ADD COLUMN IF NOT EXISTS ats_score FLOAT;"))
            
            print("Adding ai_score column...")
            conn.execute(text("ALTER TABLE candidate_records ADD COLUMN IF NOT EXISTS ai_score FLOAT;"))
            
            print("Adding ai_report column...")
            conn.execute(text("ALTER TABLE candidate_records ADD COLUMN IF NOT EXISTS ai_report TEXT;"))
            
            print("Successfully migrated candidate_records table in PostgreSQL!")
    except Exception as e:
        print(f"Error during migration: {e}")

if __name__ == "__main__":
    run_migration()
