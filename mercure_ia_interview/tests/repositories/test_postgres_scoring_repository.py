import uuid
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.repositories.postgres_models import CandidateRecord, JobNeedRecord
from app.repositories.postgres_scoring_repository import PostgresScoringRepository
from app.core.exceptions import CandidateNotFoundError, JobNotFoundError

@pytest.fixture(scope="module")
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()

def test_get_candidate_success(db_session):
    # Prepare data
    candidate_id = uuid.uuid4()
    job_id = "JOB-123"

    job = JobNeedRecord(
        job_id=job_id,
        title="Data Engineer",
        experience_level="mid"
    )
    db_session.add(job)

    candidate = CandidateRecord(
        candidate_id=candidate_id,
        job_id=job_id,
        sender_name="Alice Dupont",
        ai_score=85.5,
        niveau_detecte="mid",
        parsed_json={
            "city": "Lyon",
            "remote_possible": True,
            "skills": ["Python", "SQL"]
        }
    )
    db_session.add(candidate)
    db_session.commit()

    # Test
    repo = PostgresScoringRepository(db_session)
    result = repo.get_candidate(str(candidate_id))

    # Assert
    assert result["candidate_name"] == "Alice Dupont"
    assert result["score_global"] == 85.5
    assert result["experience_level"] == "mid"
    assert result["city"] == "Lyon"
    assert result["job_title"] == "Data Engineer"
    assert result["remote_possible"] is True
    
    assert result["job_criteria"]["title"] == "Data Engineer"
    assert result["job_criteria"]["seniority"] == "mid"
    assert result["job_criteria"]["complexity"] == 3

def test_get_candidate_not_found(db_session):
    repo = PostgresScoringRepository(db_session)
    with pytest.raises(CandidateNotFoundError):
        repo.get_candidate(str(uuid.uuid4()))

def test_get_candidate_job_not_found(db_session):
    candidate_id = uuid.uuid4()
    
    candidate = CandidateRecord(
        candidate_id=candidate_id,
        job_id="MISSING-JOB",
        sender_name="Bob",
        ai_score=70.0,
        niveau_detecte="junior",
        parsed_json={}
    )
    db_session.add(candidate)
    db_session.commit()

    repo = PostgresScoringRepository(db_session)
    with pytest.raises(JobNotFoundError):
        repo.get_candidate(str(candidate_id))
