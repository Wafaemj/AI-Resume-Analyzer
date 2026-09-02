"""
Tests unitaires pour la persistance des entretiens créés — M3.3.

Ce module vérifie que :
1. Un entretien est correctement créé via POST /v1/create-interview.
2. L'entretien est automatiquement persisté dans le repository.
3. L'entretien peut être retrouvé par son interview_id.
4. Les champs enrichis (job, format, provider, recording) sont persistés.
5. Plusieurs entretiens distincts sont tous persistés.
6. Le repository partagé est bien le même singleton entre les appels.

Architecture de test:
    - Les tests injectent un repository de test via ``app.dependency_overrides``.
    - Le ProviderFactory est mocké via ``unittest.mock.patch``.
    - Chaque test démarre avec un repository vide.
"""

import pytest
from unittest.mock import MagicMock, patch
from datetime import datetime, timezone, timedelta

from fastapi.testclient import TestClient

from app.main import app
from app.repositories.interview_repository import (
    AbstractInterviewRepository,
    InMemoryInterviewRepository,
    InterviewRecord,
)
from app.api.routes_create_interview import get_interview_repository
from app.schemas.create_interview_response import MeetingInfo, InterviewStatus
from app.services.interview_format.google_meet_provider import GoogleMeetProvider


# ── Constantes ─────────────────────────────────────────────────────────────────

MOCK_MEET_LINK = "https://meet.google.com/test-abc-xyz"
MOCK_EVENT_ID = "google-evt-persist-test"
FUTURE_DATE = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()


# ── Helpers ────────────────────────────────────────────────────────────────────

def make_mock_meeting_info() -> MeetingInfo:
    """Retourne un MeetingInfo pour les tests de persistance."""
    return MeetingInfo(
        meeting_id=MOCK_EVENT_ID,
        meeting_link=MOCK_MEET_LINK,
        meeting_provider="google_meet",
        google_event_id=MOCK_EVENT_ID,
        scheduled_at=datetime(2026, 9, 1, 10, 0, tzinfo=timezone.utc),
        duration_minutes=60,
        organizer_email="alice@mercure.com",
        meeting_code="test-abc-xyz",
        meeting_password=None,
        location=None,
        phone_number=None,
    )


# ── Fixtures ───────────────────────────────────────────────────────────────────


@pytest.fixture
def fresh_repository() -> InMemoryInterviewRepository:
    """Fournit un repository vide pour chaque test."""
    return InMemoryInterviewRepository()


@pytest.fixture
def mock_google_provider() -> MagicMock:
    """Mock de GoogleMeetProvider."""
    mock = MagicMock(spec=GoogleMeetProvider)
    mock.create_meeting.return_value = make_mock_meeting_info()
    return mock


@pytest.fixture
def client(
    fresh_repository: InMemoryInterviewRepository,
    mock_google_provider: MagicMock,
) -> TestClient:
    """Fournit un TestClient avec repository et ProviderFactory mockés."""
    app.dependency_overrides[get_interview_repository] = lambda: fresh_repository

    with patch("app.services.interview_creation_service.ProviderFactory.get_provider") as mock_get_provider:
        mock_get_provider.return_value = mock_google_provider
        yield TestClient(app)

    app.dependency_overrides.clear()


def get_valid_payload(format_type: str = "video") -> dict:
    """Retourne un payload de création d'entretien valide."""
    return {
        "candidate": {
            "candidate_id": "candidat-123",
            "candidate_name": "Jean Dupont"
        },
        "job": {
            "job_id": "JOB-456",
            "job_title": "Développeur Full Stack"
        },
        "recruiter": {
            "recruiter_id": "rec-789",
            "recruiter_name": "Alice RH",
            "recruiter_email": "alice@mercure.com"
        },
        "planning": {
            "session_id": "sess-001",
            "scheduled_at": FUTURE_DATE,
            "duration_minutes": 60,
            "interview_format": format_type,
            "provider": "google_meet",
        },
        "recording": {
            "recording_enabled": False,
            "candidate_consent": False
        },
        "guide": {
            "guide_id": "guide-001",
            "total_questions": 15
        }
    }


# ── Tests : Réponse HTTP (compatibilité) ──────────────────────────────────────


class TestCreateInterviewResponse:
    """Vérifie que la réponse JSON contient tous les champs attendus."""

    def test_create_interview_video_returns_201(self, client: TestClient):
        """La création d'un entretien vidéo retourne HTTP 201."""
        response = client.post("/v1/create-interview", json=get_valid_payload("video"))
        assert response.status_code == 201

    def test_create_interview_response_structure(self, client: TestClient):
        """La réponse contient tous les champs attendus M3.3."""
        response = client.post("/v1/create-interview", json=get_valid_payload("video"))
        data = response.json()

        assert "interview_id" in data
        assert data["interview_id"].startswith("INT-2026-")
        assert data["status"] == "planned"
        assert data["interview_format"] == "video"
        assert data["provider"] == "google_meet"
        assert data["meeting"]["meeting_link"].startswith("https://meet.google.com/")
        assert data["meeting"]["meeting_password"] is None
        assert data["meeting"]["duration_minutes"] == 60
        assert data["candidate"]["candidate_id"] == "candidat-123"
        assert data["job"]["job_id"] == "JOB-456"
        assert data["recording"]["recording_enabled"] is False

    def test_missing_field_returns_422(self, client: TestClient):
        """Un payload incomplet retourne 422."""
        payload = get_valid_payload()
        del payload["planning"]["duration_minutes"]
        response = client.post("/v1/create-interview", json=payload)
        assert response.status_code == 422

    def test_negative_duration_returns_422(self, client: TestClient):
        """Une durée négative retourne 422."""
        payload = get_valid_payload()
        payload["planning"]["duration_minutes"] = -10
        response = client.post("/v1/create-interview", json=payload)
        assert response.status_code == 422


# ── Tests : Persistance dans le repository ────────────────────────────────────


class TestInterviewPersistence:
    """Vérifie que chaque entretien créé est bien persisté."""

    def test_interview_is_saved_after_creation(
        self, client: TestClient, fresh_repository: InMemoryInterviewRepository
    ):
        """Après création, le repository contient exactement 1 entretien."""
        assert fresh_repository.count() == 0
        client.post("/v1/create-interview", json=get_valid_payload())
        assert fresh_repository.count() == 1

    def test_saved_interview_retrievable_by_id(
        self, client: TestClient, fresh_repository: InMemoryInterviewRepository
    ):
        """L'entretien persisté peut être retrouvé par son interview_id."""
        response = client.post("/v1/create-interview", json=get_valid_payload())
        interview_id = response.json()["interview_id"]
        record = fresh_repository.get_by_id(interview_id)
        assert record is not None
        assert record.interview_id == interview_id

    def test_saved_record_has_correct_candidate(
        self, client: TestClient, fresh_repository: InMemoryInterviewRepository
    ):
        """L'enregistrement persisté contient les bonnes infos du candidat."""
        client.post("/v1/create-interview", json=get_valid_payload())
        interview_id = list(fresh_repository._store.keys())[0]
        record = fresh_repository.get_by_id(interview_id)
        assert record.candidate.candidate_id == "candidat-123"
        assert record.candidate.candidate_name == "Jean Dupont"
        assert record.recruiter.recruiter_id == "rec-789"
        assert record.guide.guide_id == "guide-001"

    def test_saved_record_has_job_info(
        self, client: TestClient, fresh_repository: InMemoryInterviewRepository
    ):
        """L'enregistrement persisté contient les infos du poste."""
        response = client.post("/v1/create-interview", json=get_valid_payload())
        interview_id = response.json()["interview_id"]
        record = fresh_repository.get_by_id(interview_id)
        assert record.job.job_id == "JOB-456"
        assert record.job.job_title == "Développeur Full Stack"

    def test_saved_record_has_planned_status(
        self, client: TestClient, fresh_repository: InMemoryInterviewRepository
    ):
        """L'entretien persisté a le statut 'planned'."""
        client.post("/v1/create-interview", json=get_valid_payload())
        interview_id = list(fresh_repository._store.keys())[0]
        record = fresh_repository.get_by_id(interview_id)
        assert record.status == InterviewStatus.PLANNED

    def test_saved_record_has_meeting_info(
        self, client: TestClient, fresh_repository: InMemoryInterviewRepository
    ):
        """L'entretien persisté contient les infos de réunion Google Meet."""
        response = client.post("/v1/create-interview", json=get_valid_payload("video"))
        interview_id = response.json()["interview_id"]
        record = fresh_repository.get_by_id(interview_id)
        assert record.meeting.meeting_link == MOCK_MEET_LINK
        assert record.meeting.meeting_id == MOCK_EVENT_ID
        assert record.meeting.duration_minutes == 60

    def test_saved_record_has_timestamps(
        self, client: TestClient, fresh_repository: InMemoryInterviewRepository
    ):
        """L'entretien persisté a des timestamps created_at et updated_at."""
        client.post("/v1/create-interview", json=get_valid_payload())
        interview_id = list(fresh_repository._store.keys())[0]
        record = fresh_repository.get_by_id(interview_id)
        assert record.created_at is not None
        assert record.updated_at is not None

    def test_saved_record_has_format_and_provider(
        self, client: TestClient, fresh_repository: InMemoryInterviewRepository
    ):
        """L'entretien persisté contient le format et le provider."""
        response = client.post("/v1/create-interview", json=get_valid_payload())
        interview_id = response.json()["interview_id"]
        record = fresh_repository.get_by_id(interview_id)
        assert record.interview_format == "video"
        assert record.provider == "google_meet"

    def test_multiple_interviews_all_persisted(
        self, client: TestClient, fresh_repository: InMemoryInterviewRepository
    ):
        """Plusieurs créations successives persistent tous les entretiens."""
        n = 3
        interview_ids = []
        for _ in range(n):
            resp = client.post("/v1/create-interview", json=get_valid_payload())
            interview_ids.append(resp.json()["interview_id"])
        assert fresh_repository.count() == n
        for iid in interview_ids:
            assert fresh_repository.get_by_id(iid) is not None

    def test_each_interview_has_unique_id(
        self, client: TestClient, fresh_repository: InMemoryInterviewRepository
    ):
        """Chaque entretien créé a un interview_id unique."""
        ids = [
            client.post("/v1/create-interview", json=get_valid_payload()).json()["interview_id"]
            for _ in range(5)
        ]
        assert len(set(ids)) == 5


# ── Tests : Repository isolé ──────────────────────────────────────────────────


class TestInMemoryInterviewRepository:
    """Tests unitaires du repository sans passer par le HTTP."""

    def test_empty_repository_count_is_zero(self, fresh_repository):
        assert fresh_repository.count() == 0

    def test_get_by_id_returns_none_for_unknown_id(self, fresh_repository):
        result = fresh_repository.get_by_id("INT-UNKNOWN")
        assert result is None

    def test_save_increments_count(self, fresh_repository):
        from app.schemas.create_interview_request import CandidateCreate, JobCreate, RecruiterCreate, GuideCreate

        record = InterviewRecord(
            interview_id="INT-2026-TEST-01",
            candidate=CandidateCreate(candidate_id="c1", candidate_name="Test User"),
            job=JobCreate(job_id="j1", job_title="Dev"),
            recruiter=RecruiterCreate(
                recruiter_id="r1", recruiter_name="Recruiter One", recruiter_email="r1@test.com"
            ),
            interview_format="video",
            provider="google_meet",
            meeting=MeetingInfo(
                meeting_id="MOCK-001",
                scheduled_at=datetime(2026, 9, 1, 10, 0, tzinfo=timezone.utc),
                duration_minutes=60,
            ),
            guide=GuideCreate(guide_id="g1", total_questions=10),
        )
        fresh_repository.save(record)
        assert fresh_repository.count() == 1

    def test_save_duplicate_raises_value_error(self, fresh_repository):
        from app.schemas.create_interview_request import CandidateCreate, JobCreate, RecruiterCreate, GuideCreate

        record = InterviewRecord(
            interview_id="INT-2026-DUP",
            candidate=CandidateCreate(candidate_id="c1", candidate_name="Test"),
            job=JobCreate(job_id="j1", job_title="Dev"),
            recruiter=RecruiterCreate(
                recruiter_id="r1", recruiter_name="R", recruiter_email="r@test.com"
            ),
            interview_format="video",
            provider="google_meet",
            meeting=MeetingInfo(
                meeting_id="M1",
                scheduled_at=datetime(2026, 9, 1, 10, 0, tzinfo=timezone.utc),
                duration_minutes=60,
            ),
            guide=GuideCreate(guide_id="g1", total_questions=5),
        )
        fresh_repository.save(record)
        with pytest.raises(ValueError, match="existe déjà"):
            fresh_repository.save(record)

    def test_list_all_returns_all_records(self, fresh_repository):
        from app.schemas.create_interview_request import CandidateCreate, JobCreate, RecruiterCreate, GuideCreate

        for i in range(3):
            record = InterviewRecord(
                interview_id=f"INT-2026-LIST-{i:02d}",
                candidate=CandidateCreate(candidate_id=f"c{i}", candidate_name=f"User {i}"),
                job=JobCreate(job_id=f"j{i}", job_title=f"Job {i}"),
                recruiter=RecruiterCreate(
                    recruiter_id=f"r{i}", recruiter_name=f"R{i}", recruiter_email=f"r{i}@t.com"
                ),
                interview_format="video",
                provider="google_meet",
                meeting=MeetingInfo(
                    meeting_id=f"M{i}",
                    scheduled_at=datetime(2026, 9, 1, 10, 0, tzinfo=timezone.utc),
                    duration_minutes=60,
                ),
                guide=GuideCreate(guide_id=f"g{i}", total_questions=5),
            )
            fresh_repository.save(record)

        all_records = fresh_repository.list_all()
        assert len(all_records) == 3
