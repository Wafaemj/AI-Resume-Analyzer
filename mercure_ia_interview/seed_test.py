import uuid
import sys
import os
from datetime import datetime

# Add the current directory to sys.path so 'app' can be found
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app.core.database import SessionLocal, engine, Base
from sqlalchemy import text

def seed():
    db = SessionLocal()
    
    # Insert job
    db.execute(text("""
        INSERT INTO job_need_records (job_id, title, experience_level, num_positions, status, created_at, updated_at)
        VALUES ('JOB-TEST', 'Backend Dev', 'junior', 1, 'open', NOW(), NOW())
        ON CONFLICT (job_id) DO NOTHING;
    """))
    
    # Insert candidate
    db.execute(text("""
        INSERT INTO candidate_records (
            candidate_id, job_id, filename, bucket, storage_key, status, 
            sender_name, ats_score, ai_score, niveau_detecte, parsed_json, created_at, updated_at
        )
        VALUES (
            '11111111-1111-1111-1111-111111111111', 
            'JOB-TEST', 
            'cv_test.pdf', 
            'test-bucket', 
            'test-key', 
            'processed',
            'Stagiaire Test', 
            70.0, 
            85.0, 
            'junior', 
            '{"city": "Lyon", "remote_possible": true}',
            NOW(),
            NOW()
        )
        ON CONFLICT (candidate_id) DO NOTHING;
    """))
    
    db.commit()
    db.close()
    print("✅ Candidat injecté avec succès avec l'ID : 11111111-1111-1111-1111-111111111111")

if __name__ == "__main__":
    seed()
