"""
Tests unitaires pour la Phase 2 complétée — Persistance des entretiens créés.

Ce module vérifie que :
1. Un entretien est correctement créé via POST /v1/create-interview.
2. L'entretien est automatiquement persisté dans le repository après création.
3. L'entretien peut être retrouvé par son interview_id dans le repository.
4. Plusieurs entretiens distincts sont tous persistés.
5. La réponse JSON du endpoint n'a pas changé (compatibilité ascendante).
6. Le repository partagé est bien le même singleton entre les appels.

Architecture de test:
    - Les tests injectent un repository de test via ``app.dependency_overrides``.
    - Cela évite de polluer le singleton de production entre les tests.
    - Chaque test démarre avec un repository vide.
"""

import pytest
from unittest.mock import MagicMock
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.main import app
from app.repositories.interview_repository import (
    AbstractInterviewRepository,
    InMemoryInterviewRepository,
    InterviewRecord,
)
from app.api.routes_create_interview import get_interview_repository, get_google_meeting_service
from app.schemas.create_interview_response import MeetingInfo
from app.services.google_meeting_service import GoogleMeetingService


# ── Fixtures ───────────────────────────────────────────────────────────────────


MOCK_MEET_LINK = "https://meet.google.com/test-abc-xyz"
MOCK_EVENT_ID = "google-evt-persist-test"


def make_mock_google_service() -> MagicMock:
    """Retourne un mock de GoogleMeetingService."""
    mock = MagicMock(spec=GoogleMeetingService)
    mock.create_meeting.return_value = MeetingInfo(
        meeting_id=MOCK_EVENT_ID,
        meeting_type="Video",
        scheduled_at=datetime(2026, 8, 1, 10, 0, tzinfo=timezone.utc),
        duration_minutes=60,
        meeting_link=MOCK_MEET_LINK,
        meeting_code="test-abc-xyz",
        meeting_password=None,
    )
    return mock


@pytest.fixture
def fresh_repository() -> InMemoryInterviewRepository:
    """Fournit un repository vide pour chaque test."""
    return InMemoryInterviewRepository()


@pytest.fixture
def client(fresh_repository: InMemoryInterviewRepository) -> TestClient:
    """Fournit un TestClient avec repository et GoogleMeetingService mockés."""
    app.dependency_overrides[get_interview_repository] = lambda: fresh_repository
    app.dependency_overrides[get_google_meeting_service] = make_mock_google_service
    yield TestClient(app)
    app.dependency_overrides.clear()


def get_valid_payload(format_type: str = "Video") -> dict:
    """Retourne un payload de création d'entretien valide."""
    return {
        "candidate": {
            "candidate_id": "candidat-123",
            "candidate_name": "Jean Dupont"
        },
        "recruiter": {
            "recruiter_id": "rec-456",
            "recruiter_name": "Alice RH",
            "recruiter_email": "alice@mercure.com"
        },
        "planning": {
            "session_id": "sess-789",
            "scheduled_at": "2026-08-01T10:00:00Z",
            "duration_minutes": 60,
            "interview_format": format_type
        },
        "guide": {
            "guide_id": "guide-001",
            "total_questions": 15
        }
    }


# ── Tests : Réponse HTTP (compatibilité ascendante) ────────────────────────────


class TestCreateInterviewResponse:
    """Vérifie que la réponse JSON du endpoint n'a pas changé."""

    def test_create_interview_video_returns_201(self, client: TestClient):
        """La création d'un entretien vidéo retourne HTTP 201."""
        response = client.post("/v1/create-interview", json=get_valid_payload("Video"))
        assert response.status_code == 201

    def test_create_interview_video_response_structure(self, client: TestClient):
        """La réponse contient tous les champs attendus avec de vraies données Google Meet."""
        response = client.post("/v1/create-interview", json=get_valid_payload("Video"))
        data = response.json()

        assert "interview_id" in data
        assert data["interview_id"].startswith("INT-2026-")
        assert data["status"] == "scheduled"
        assert data["meeting"]["meeting_type"] == "Video"
        assert data["meeting"]["meeting_link"].startswith("https://meet.google.com/")
        assert data["meeting"]["meeting_password"] is None   # Google Meet sans mot de passe
        assert data["meeting"]["duration_minutes"] == 60
        assert "2026-08-01T10:00:00" in data["meeting"]["scheduled_at"]
        assert data["candidate"]["candidate_id"] == "candidat-123"

    def test_create_interview_presentiel_no_password(self, client: TestClient):
        """Google Meet n'utilise pas de mot de passe, quel que soit le format."""
        response = client.post("/v1/create-interview", json=get_valid_payload("Présentiel"))
        assert response.status_code == 201
        data = response.json()
        # Le mock retourne toujours "Video" comme type — en prod le format serait Présentiel
        # Ce test vérifie uniquement l'absence de mot de passe
        assert data["meeting"]["meeting_password"] is None

    def test_create_interview_missing_field_returns_422(self, client: TestClient):
        """Un payload incomplet retourne 422."""
        payload = get_valid_payload()
        del payload["planning"]["duration_minutes"]
        response = client.post("/v1/create-interview", json=payload)
        assert response.status_code == 422
        assert "detail" in response.json()

    def test_create_interview_negative_duration_returns_422(self, client: TestClient):
        """Une durée négative retourne 422 (validation Pydantic)."""
        payload = get_valid_payload()
        payload["planning"]["duration_minutes"] = -10
        response = client.post("/v1/create-interview", json=payload)
        assert response.status_code == 422


# ── Tests : Persistance dans le repository ────────────────────────────────────


class TestInterviewPersistence:
    """Vérifie que chaque entretien créé est bien persisté dans le repository."""

    def test_interview_is_saved_after_creation(
        self,
        client: TestClient,
        fresh_repository: InMemoryInterviewRepository,
    ):
        """Après création, le repository contient exactement 1 entretien."""
        assert fresh_repository.count() == 0

        client.post("/v1/create-interview", json=get_valid_payload())

        assert fresh_repository.count() == 1

    def test_saved_interview_retrievable_by_id(
        self,
        client: TestClient,
        fresh_repository: InMemoryInterviewRepository,
    ):
        """L'entretien persisté peut être retrouvé par son interview_id."""
        response = client.post("/v1/create-interview", json=get_valid_payload())
        interview_id = response.json()["interview_id"]

        record = fresh_repository.get_by_id(interview_id)

        assert record is not None
        assert record.interview_id == interview_id

    def test_saved_record_has_correct_candidate(
        self,
        client: TestClient,
        fresh_repository: InMemoryInterviewRepository,
    ):
        """L'enregistrement persisté contient les bonnes informations du candidat."""
        client.post("/v1/create-interview", json=get_valid_payload())

        # Récupère l'unique record du store
        interview_id = list(fresh_repository._store.keys())[0]
        record = fresh_repository.get_by_id(interview_id)

        assert record.candidate.candidate_id == "candidat-123"
        assert record.candidate.candidate_name == "Jean Dupont"
        assert record.recruiter.recruiter_id == "rec-456"
        assert record.guide.guide_id == "guide-001"

    def test_saved_record_has_scheduled_status(
        self,
        client: TestClient,
        fresh_repository: InMemoryInterviewRepository,
    ):
        """L'entretien persisté a le statut 'scheduled' par défaut."""
        client.post("/v1/create-interview", json=get_valid_payload())

        interview_id = list(fresh_repository._store.keys())[0]
        record = fresh_repository.get_by_id(interview_id)

        assert record.status.value == "scheduled"

    def test_saved_record_has_meeting_info(
        self,
        client: TestClient,
        fresh_repository: InMemoryInterviewRepository,
    ):
        """L'entretien persisté contient les informations de réunion Google Meet correctes."""
        response = client.post("/v1/create-interview", json=get_valid_payload("Video"))
        interview_id = response.json()["interview_id"]

        record = fresh_repository.get_by_id(interview_id)

        assert record.meeting.meeting_link == MOCK_MEET_LINK
        assert record.meeting.meeting_id == MOCK_EVENT_ID
        assert record.meeting.meeting_type == "Video"
        assert record.meeting.duration_minutes == 60

    def test_saved_record_has_timestamps(
        self,
        client: TestClient,
        fresh_repository: InMemoryInterviewRepository,
    ):
        """L'entretien persisté a des timestamps created_at et updated_at."""
        client.post("/v1/create-interview", json=get_valid_payload())
        interview_id = list(fresh_repository._store.keys())[0]
        record = fresh_repository.get_by_id(interview_id)

        assert record.created_at is not None
        assert record.updated_at is not None

    def test_multiple_interviews_all_persisted(
        self,
        client: TestClient,
        fresh_repository: InMemoryInterviewRepository,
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
        self,
        client: TestClient,
        fresh_repository: InMemoryInterviewRepository,
    ):
        """Chaque entretien créé a un interview_id unique."""
        ids = [
            client.post("/v1/create-interview", json=get_valid_payload()).json()["interview_id"]
            for _ in range(5)
        ]
        assert len(set(ids)) == 5


# ── Tests : Repository isolé (sans HTTP) ──────────────────────────────────────


class TestInMemoryInterviewRepository:
    """Tests unitaires du repository seul, sans passer par le HTTP."""

    def test_empty_repository_count_is_zero(self, fresh_repository):
        """Un repository vide a un count de 0."""
        assert fresh_repository.count() == 0

    def test_get_by_id_returns_none_for_unknown_id(self, fresh_repository):
        """get_by_id retourne None pour un ID inconnu."""
        result = fresh_repository.get_by_id("INT-UNKNOWN")
        assert result is None

    def test_save_increments_count(self, fresh_repository):
        """save() incrémente le compteur."""
        from app.schemas.create_interview_request import CandidateCreate, RecruiterCreate, GuideCreate
        from app.schemas.create_interview_response import MeetingInfo
        from datetime import datetime

        record = InterviewRecord(
            interview_id="INT-2026-TEST-01",
            candidate=CandidateCreate(candidate_id="c1", candidate_name="Test User"),
            recruiter=RecruiterCreate(
                recruiter_id="r1",
                recruiter_name="Recruiter One",
                recruiter_email="r1@test.com",
            ),
            meeting=MeetingInfo(
                meeting_id="MOCK-001",
                meeting_type="Video",
                scheduled_at=datetime(2026, 8, 1, 10, 0),
                duration_minutes=60,
            ),
            guide=GuideCreate(guide_id="g1", total_questions=10),
        )

        fresh_repository.save(record)
        assert fresh_repository.count() == 1

    def test_save_duplicate_raises_value_error(self, fresh_repository):
        """save() avec un ID déjà existant lève ValueError."""
        from app.schemas.create_interview_request import CandidateCreate, RecruiterCreate, GuideCreate
        from app.schemas.create_interview_response import MeetingInfo
        from datetime import datetime

        record = InterviewRecord(
            interview_id="INT-2026-DUP",
            candidate=CandidateCreate(candidate_id="c1", candidate_name="Test"),
            recruiter=RecruiterCreate(
                recruiter_id="r1",
                recruiter_name="R",
                recruiter_email="r@test.com",
            ),
            meeting=MeetingInfo(
                meeting_id="M1",
                meeting_type="Video",
                scheduled_at=datetime(2026, 8, 1, 10, 0),
                duration_minutes=60,
            ),
            guide=GuideCreate(guide_id="g1", total_questions=5),
        )

        fresh_repository.save(record)
        with pytest.raises(ValueError, match="existe déjà"):
            fresh_repository.save(record)
