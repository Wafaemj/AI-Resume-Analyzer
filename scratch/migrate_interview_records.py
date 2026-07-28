import sys
import os

# Add parent directory to path so we can import app if needed
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy import create_engine, text

def run_migration():
    db_url = "postgresql+psycopg2://mercure:mercure123@localhost:5434/mercure_cv"
    try:
        engine = create_engine(db_url)
        print("Connecting to database to execute migration...")
        
        # Use engine.begin() to automatically commit the transaction on success
        with engine.begin() as conn:
            print("Adding recording_enabled column...")
            conn.execute(text("ALTER TABLE interview_records ADD COLUMN IF NOT EXISTS recording_enabled BOOLEAN DEFAULT FALSE;"))
            
            print("Adding candidate_consent column...")
            conn.execute(text("ALTER TABLE interview_records ADD COLUMN IF NOT EXISTS candidate_consent BOOLEAN DEFAULT FALSE;"))
            
            print("Adding transcription column...")
            conn.execute(text("ALTER TABLE interview_records ADD COLUMN IF NOT EXISTS transcription TEXT;"))
            
            print("Adding recording_url column...")
            conn.execute(text("ALTER TABLE interview_records ADD COLUMN IF NOT EXISTS recording_url TEXT;"))
            
            print("Successfully migrated interview_records table in PostgreSQL!")
    except Exception as e:
        print(f"Error during migration: {e}")

if __name__ == "__main__":
    run_migration()
