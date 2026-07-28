import uuid
import pytest
from datetime import datetime
from typing import List

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.repositories.postgres_models import CandidateRecord, JobNeedRecord
from app.api.routes_interview import router
from app.services.planner import InterviewPlanner
from app.repositories.postgres_scoring_repository import PostgresScoringRepository
from app.repositories.recruiter_repository import MockRecruiterRepository
from app.core.config import Settings
from fastapi import FastAPI

# Setup in-memory sqlite for integration test
engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base.metadata.create_all(bind=engine)

def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

app = FastAPI()
app.include_router(router)
app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    
    # Populate the mock DB
    job_id = "JOB-INT-1"
    job = JobNeedRecord(
        job_id=job_id,
        title="Backend Developer",
        experience_level="junior"
    )
    db.add(job)

    candidate_id = uuid.uuid4()
    candidate = CandidateRecord(
        candidate_id=candidate_id,
        job_id=job_id,
        sender_name="Integration Test Cand",
        ai_score=85.0,
        niveau_detecte="junior",
        parsed_json={
            "city": "Marseille",
            "remote_possible": True
        }
    )
    db.add(candidate)
    db.commit()
    
    # Store string representation for use in test
    global CANDIDATE_ID_STR
    CANDIDATE_ID_STR = str(candidate_id)
    
    db.close()
    
    yield
    
    Base.metadata.drop_all(bind=engine)


def test_plan_interviews_postgres_integration():
    client = TestClient(app)
    
    request_data = {
        "session_id": "TEST-SESSION",
        "recruiter_id": "rec-001",
        "candidate_ids": [CANDIDATE_ID_STR]
    }
    
    response = client.post("/plan-interviews", json=request_data)
    assert response.status_code == 200
    
    data = response.json()
    assert data["success"] is True
    assert len(data["plans"]) == 1
    
    plan = data["plans"][0]
    assert plan["candidate_id"] == CANDIDATE_ID_STR
    assert plan["candidate_name"] == "Integration Test Cand"
    assert plan["score_global"] == 85.0
    # Junior with score > 80 -> 1 interview
    assert plan["interview_count"] == 1
    
    # City Marseille vs Recruiter Paris -> Video
    assert plan["recommended_format"] == "video"
