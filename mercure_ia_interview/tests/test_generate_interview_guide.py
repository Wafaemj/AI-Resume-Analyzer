import uuid
import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import patch, MagicMock

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi import FastAPI

from app.core.database import Base, get_db
from app.repositories.postgres_models import CandidateRecord, JobNeedRecord
from app.api.routes_interview_guide import router as guide_router, get_guide_generator
from app.services.guide_generator import InterviewGuideGenerator

# --- Setup In-Memory DB ---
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

from app.main import app

# Override dependencies
app.dependency_overrides[get_db] = override_get_db

CANDIDATE_ID = "eca9f0d9-7086-4c4e-b3f9-1568c177fc3d"

@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    
    # Populate DB
    job_id = "JOB-123"
    job = JobNeedRecord(
        job_id=job_id,
        title="Python Developer",
        experience_level="junior"
    )
    db.add(job)
    
    candidate = CandidateRecord(
        candidate_id=uuid.UUID(CANDIDATE_ID),
        job_id=job_id,
        sender_name="Jean Dupont",
        ai_score=85.0,
        niveau_detecte="junior",
        parsed_json={
            "competences": ["Python", "FastAPI"],
            "experience": ["Stage"],
            "formation": ["Master"]
        }
    )
    db.add(candidate)
    db.commit()
    
    yield
    
    db.query(CandidateRecord).delete()
    db.query(JobNeedRecord).delete()
    db.commit()
    db.close()


@pytest.fixture
def valid_llm_response():
    return {
        "technical_questions": [
            {
                "question": "Comment fonctionne FastAPI ?",
                "objective": "Évaluer FastAPI",
                "difficulty_level": 3,
                "estimated_minutes": 10
            }
        ],
        "behavioral_questions": [],
        "situational_questions": [],
        "cv_control_questions": [],
        "scoring_grid": [
            {
                "skill_name": "Python",
                "criteria_0": "Mauvais",
                "criteria_3": "Moyen",
                "criteria_5": "Excellent"
            }
        ],
        "total_estimated_minutes": 30
    }


@pytest.fixture
def mock_generator(valid_llm_response):
    generator = InterviewGuideGenerator(api_key="fake-key")
    mock_client = MagicMock()
    generator.client = mock_client
    
    mock_completion = MagicMock()
    import json
    mock_completion.choices = [MagicMock(message=MagicMock(content=json.dumps(valid_llm_response)))]
    mock_client.chat.completions.create.return_value = mock_completion
    return generator

def override_get_guide_generator():
    # Provide a default valid mock generator
    # We will override the client behavior dynamically in tests if needed
    pass # Not used directly like this because we want to modify it per test

# --- Tests ---

@pytest.mark.asyncio
async def test_generate_interview_guide_success_30(mock_generator):
    """Test successful generation for 30 minutes."""
    app.dependency_overrides[get_guide_generator] = lambda: mock_generator
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post("/v1/generate-interview-guide", json={
            "candidate_id": CANDIDATE_ID,
            "duration": 30
        })
        
    assert response.status_code == 200
    data = response.json()
    assert data["total_estimated_minutes"] == 30
    assert len(data["technical_questions"]) == 1

@pytest.mark.asyncio
async def test_generate_interview_guide_candidate_not_found():
    """Test candidate not found (404)."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post("/v1/generate-interview-guide", json={
            "candidate_id": "00000000-0000-0000-0000-000000000000",
            "duration": 45
        })
    assert response.status_code == 404

@pytest.mark.asyncio
async def test_generate_interview_guide_invalid_duration():
    """Test Pydantic validation (422) for invalid duration."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post("/v1/generate-interview-guide", json={
            "candidate_id": CANDIDATE_ID,
            "duration": 15 # Invalid, must be 30, 45, 60
        })
    assert response.status_code == 422

@pytest.mark.asyncio
async def test_generate_interview_guide_llm_invalid_json(mock_generator):
    """Test LLM returns invalid JSON (400)."""
    mock_generator.client.chat.completions.create.return_value.choices[0].message.content = "Ceci n'est pas du JSON"
    app.dependency_overrides[get_guide_generator] = lambda: mock_generator
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post("/v1/generate-interview-guide", json={
            "candidate_id": CANDIDATE_ID,
            "duration": 45
        })
    
    assert response.status_code == 400
    assert "JSON malformé" in response.json()["detail"]

@pytest.mark.asyncio
async def test_generate_interview_guide_llm_invalid_structure(mock_generator, valid_llm_response):
    """Test LLM returns JSON missing required fields (400)."""
    import json
    invalid_structure = valid_llm_response.copy()
    del invalid_structure["technical_questions"] # Miss required field
    
    mock_generator.client.chat.completions.create.return_value.choices[0].message.content = json.dumps(invalid_structure)
    app.dependency_overrides[get_guide_generator] = lambda: mock_generator
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post("/v1/generate-interview-guide", json={
            "candidate_id": CANDIDATE_ID,
            "duration": 60
        })
    
    assert response.status_code == 400
    assert "invalide" in response.json()["detail"]

@pytest.mark.asyncio
@patch("app.services.guide_generator.InterviewGuideGenerator.generate_guide")
async def test_generate_interview_guide_timeout(mock_generate, mock_generator):
    """Test LLM timeout (408)."""
    mock_generate.side_effect = TimeoutError("Timeout Groq")
    app.dependency_overrides[get_guide_generator] = lambda: mock_generator
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post("/v1/generate-interview-guide", json={
            "candidate_id": CANDIDATE_ID,
            "duration": 30
        })
    
    assert response.status_code == 408
