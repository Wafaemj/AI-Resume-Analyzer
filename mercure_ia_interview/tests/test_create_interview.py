"""
Tests de la Phase 2 Production — Création d'entretien avec Google Meet.

Ce module teste :
1. La réponse HTTP (contrat JSON) avec un vrai lien Meet mocké.
2. La persistance de l'entretien dans le repository après création.
3. La gestion des erreurs Google (auth, quota, timeout, meet, generic).
4. L'isolation totale des tests via dependency_overrides.

Architecture de mock :
    - Google Calendar API est entièrement mockée via ``unittest.mock.patch``.
    - Le repository est injecté via ``dependency_overrides`` (repository vide par test).
    - Le GoogleMeetingService est remplacé par un mock qui retourne
      un vrai MeetingInfo avec https://meet.google.com/...
"""

import pytest
from unittest.mock import MagicMock, patch
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.main import app
from app.repositories.interview_repository import InMemoryInterviewRepository
from app.api.routes_create_interview import (
    get_interview_repository,
)
from app.schemas.create_interview_response import MeetingInfo, InterviewStatus
from app.services.interview_format.provider_factory import ProviderFactory
from app.services.interview_format.google_meet_provider import GoogleMeetProvider
from app.core.exceptions import (
    GoogleAuthError,
    GoogleQuotaError,
    GoogleMeetCreationError,
    GoogleTimeoutError,
    GoogleCalendarError,
)


# ── Fixtures ───────────────────────────────────────────────────────────────────

MOCK_MEET_LINK = "https://meet.google.com/abc-defg-hij"
MOCK_MEET_CODE = "abc-defg-hij"
MOCK_EVENT_ID = "google-event-id-123456"
MOCK_SCHEDULED_AT = datetime(2026, 8, 1, 10, 0, 0, tzinfo=timezone.utc)


def make_mock_meeting_info(
    interview_format: str = "Video",
    meet_link: str = MOCK_MEET_LINK,
    event_id: str = MOCK_EVENT_ID,
) -> MeetingInfo:
    """Retourne un MeetingInfo simulant une vraie réponse Google Meet."""
    return MeetingInfo(
        meeting_id=event_id,
        meeting_link=meet_link,
        meeting_provider="google_meet",
        google_event_id=event_id,
        scheduled_at=MOCK_SCHEDULED_AT,
        duration_minutes=60,
        organizer_email="alice@mercure.com",
        meeting_code=MOCK_MEET_CODE,
        meeting_password=None,
    )


@pytest.fixture
def fresh_repository() -> InMemoryInterviewRepository:
    """Repository vide isolé par test."""
    return InMemoryInterviewRepository()


@pytest.fixture
def mock_google_provider() -> MagicMock:
    """Mock de GoogleMeetProvider retournant un vrai lien Meet."""
    mock = MagicMock(spec=GoogleMeetProvider)
    mock.create_meeting.return_value = make_mock_meeting_info()
    return mock


@pytest.fixture
def client(
    fresh_repository: InMemoryInterviewRepository,
    mock_google_provider: MagicMock,
) -> TestClient:
    """TestClient avec repository vide et ProviderFactory mocké."""
    app.dependency_overrides[get_interview_repository] = lambda: fresh_repository
    
    with patch("app.services.interview_creation_service.ProviderFactory.get_provider") as mock_get_provider:
        mock_get_provider.return_value = mock_google_provider
        yield TestClient(app)
        
    app.dependency_overrides.clear()


def get_valid_payload(format_type: str = "Video") -> dict:
    """Payload de création d'entretien valide."""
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


# ── Tests : Réponse HTTP avec Google Meet ─────────────────────────────────────


class TestCreateInterviewWithGoogleMeet:
    """Vérifie que la réponse contient les vraies informations Google Meet."""

    def test_create_interview_returns_201(self, client: TestClient):
        """La création retourne HTTP 201."""
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        assert resp.status_code == 201

    def test_response_contains_real_meet_link(self, client: TestClient):
        """Le lien Meet dans la réponse est un vrai lien Google Meet."""
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        data = resp.json()
        assert data["meeting"]["meeting_link"] == MOCK_MEET_LINK
        assert data["meeting"]["meeting_link"].startswith("https://meet.google.com/")

    def test_response_contains_event_id(self, client: TestClient):
        """Le meeting_id est l'event_id Google Calendar."""
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        data = resp.json()
        assert data["meeting"]["meeting_id"] == MOCK_EVENT_ID

    def test_response_contains_meet_code(self, client: TestClient):
        """Le meeting_code correspond au code Meet extrait du lien."""
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        data = resp.json()
        assert data["meeting"]["meeting_code"] == MOCK_MEET_CODE

    def test_response_no_mock_password(self, client: TestClient):
        """Google Meet ne nécessite pas de mot de passe — champ None."""
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        data = resp.json()
        assert data["meeting"]["meeting_password"] is None

    def test_response_interview_id_format(self, client: TestClient):
        """L'interview_id respecte le format INT-YYYY-NNNNNN."""
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        data = resp.json()
        assert data["interview_id"].startswith("INT-2026-")

    def test_response_status_is_scheduled(self, client: TestClient):
        """Le statut initial de l'entretien est 'scheduled'."""
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        assert resp.json()["status"] == "scheduled"

    def test_response_no_mock_link(self, client: TestClient):
        """Le lien de réunion ne contient plus de données mock."""
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        data = resp.json()
        assert "mock://" not in data["meeting"]["meeting_link"]

    def test_google_service_called_with_correct_args(
        self,
        client: TestClient,
        mock_google_provider: MagicMock,
    ):
        """GoogleMeetProvider.create_meeting est appelé avec les bons arguments."""
        client.post("/v1/create-interview", json=get_valid_payload("Présentiel"))
        call_kwargs = mock_google_provider.create_meeting.call_args.kwargs
        assert call_kwargs["candidate_name"] == "Jean Dupont"
        assert call_kwargs["recruiter_email"] == "alice@mercure.com"
        assert call_kwargs["duration_minutes"] == 60
        assert call_kwargs["interview_format"] == "Présentiel"

    def test_validation_error_422_missing_field(self, client: TestClient):
        """Un payload incomplet retourne 422."""
        payload = get_valid_payload()
        del payload["planning"]["duration_minutes"]
        resp = client.post("/v1/create-interview", json=payload)
        assert resp.status_code == 422

    def test_validation_error_422_negative_duration(self, client: TestClient):
        """Une durée négative retourne 422."""
        payload = get_valid_payload()
        payload["planning"]["duration_minutes"] = -10
        resp = client.post("/v1/create-interview", json=payload)
        assert resp.status_code == 422


# ── Tests : Persistance avec données Google ───────────────────────────────────


class TestPersistenceWithGoogleMeet:
    """Vérifie que l'entretien persisté contient les vraies données Google Meet."""

    def test_interview_is_saved_after_creation(
        self, client: TestClient, fresh_repository: InMemoryInterviewRepository
    ):
        """Après création, le repository contient exactement 1 entretien."""
        assert fresh_repository.count() == 0
        client.post("/v1/create-interview", json=get_valid_payload())
        assert fresh_repository.count() == 1

    def test_saved_record_has_real_meet_link(
        self, client: TestClient, fresh_repository: InMemoryInterviewRepository
    ):
        """L'enregistrement persisté contient le vrai lien Google Meet."""
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        interview_id = resp.json()["interview_id"]
        record = fresh_repository.get_by_id(interview_id)
        assert record is not None
        assert record.meeting.meeting_link == MOCK_MEET_LINK

    def test_saved_record_has_event_id(
        self, client: TestClient, fresh_repository: InMemoryInterviewRepository
    ):
        """L'enregistrement persisté contient l'event_id Google Calendar."""
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        interview_id = resp.json()["interview_id"]
        record = fresh_repository.get_by_id(interview_id)
        assert record.meeting.meeting_id == MOCK_EVENT_ID

    def test_saved_record_has_scheduled_status(
        self, client: TestClient, fresh_repository: InMemoryInterviewRepository
    ):
        """L'entretien persisté a le statut 'scheduled'."""
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        interview_id = resp.json()["interview_id"]
        record = fresh_repository.get_by_id(interview_id)
        assert record.status == InterviewStatus.SCHEDULED

    def test_saved_record_has_correct_candidate(
        self, client: TestClient, fresh_repository: InMemoryInterviewRepository
    ):
        """L'entretien persisté contient les bonnes informations du candidat."""
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        interview_id = resp.json()["interview_id"]
        record = fresh_repository.get_by_id(interview_id)
        assert record.candidate.candidate_id == "candidat-123"
        assert record.recruiter.recruiter_email == "alice@mercure.com"

    def test_multiple_interviews_all_persisted(
        self, client: TestClient, fresh_repository: InMemoryInterviewRepository
    ):
        """Plusieurs créations successives persistient tous les entretiens."""
        ids = [
            client.post("/v1/create-interview", json=get_valid_payload()).json()["interview_id"]
            for _ in range(3)
        ]
        assert fresh_repository.count() == 3
        for iid in ids:
            assert fresh_repository.get_by_id(iid) is not None


# ── Tests : Gestion des erreurs Google ────────────────────────────────────────


class TestGoogleErrorHandling:
    """Vérifie que les erreurs Google sont correctement propagées."""

    def _client_with_error(
        self,
        fresh_repository: InMemoryInterviewRepository,
        error: Exception,
    ) -> TestClient:
        """Helper : TestClient avec GoogleMeetProvider levant une exception."""
        mock = MagicMock(spec=GoogleMeetProvider)
        mock.create_meeting.side_effect = error
        app.dependency_overrides[get_interview_repository] = lambda: fresh_repository
        
        patcher = patch("app.services.interview_creation_service.ProviderFactory.get_provider")
        mock_get_provider = patcher.start()
        mock_get_provider.return_value = mock
        
        client = TestClient(app, raise_server_exceptions=False)
        # Monkey patch client to stop the patcher on teardown?
        # A better way is to yield, but we can just register the patcher on the test instance, but this is a helper.
        # So we can just add the patcher to the client object temporarily
        client._patcher = patcher
        return client


    def test_google_auth_error_returns_401(self, fresh_repository):
        """GoogleAuthError → 401 Unauthorized."""
        client = self._client_with_error(fresh_repository, GoogleAuthError())
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        client._patcher.stop()
        app.dependency_overrides.clear()
        assert resp.status_code == 401
        assert resp.json()["error"] == "GoogleAuthError"

    def test_google_quota_error_returns_429(self, fresh_repository):
        """GoogleQuotaError → 429 Too Many Requests."""
        client = self._client_with_error(fresh_repository, GoogleQuotaError())
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        client._patcher.stop()
        app.dependency_overrides.clear()
        assert resp.status_code == 429
        assert resp.json()["error"] == "GoogleQuotaError"

    def test_google_meet_creation_error_returns_502(self, fresh_repository):
        """GoogleMeetCreationError → 502 Bad Gateway."""
        client = self._client_with_error(
            fresh_repository, GoogleMeetCreationError(event_id="evt-123")
        )
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        client._patcher.stop()
        app.dependency_overrides.clear()
        assert resp.status_code == 502
        assert resp.json()["error"] == "GoogleMeetCreationError"

    def test_google_timeout_error_returns_504(self, fresh_repository):
        """GoogleTimeoutError → 504 Gateway Timeout."""
        client = self._client_with_error(
            fresh_repository, GoogleTimeoutError(timeout_seconds=15)
        )
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        client._patcher.stop()
        app.dependency_overrides.clear()
        assert resp.status_code == 504
        assert resp.json()["error"] == "GoogleTimeoutError"

    def test_google_calendar_error_returns_502(self, fresh_repository):
        """GoogleCalendarError générique → 502 Bad Gateway."""
        client = self._client_with_error(
            fresh_repository, GoogleCalendarError(message="Erreur inattendue.")
        )
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        client._patcher.stop()
        app.dependency_overrides.clear()
        assert resp.status_code == 502
        assert resp.json()["error"] == "GoogleCalendarError"

    def test_no_interview_saved_on_google_error(self, fresh_repository):
        """Si Google échoue, aucun entretien n'est persisté."""
        client = self._client_with_error(fresh_repository, GoogleAuthError())
        client.post("/v1/create-interview", json=get_valid_payload())
        client._patcher.stop()
        app.dependency_overrides.clear()
        assert fresh_repository.count() == 0


# ── Tests : GoogleMeetingService (unitaires sans HTTP) ─────────────────────────


class TestGoogleMeetProviderUnit:
    """Tests unitaires du GoogleMeetProvider avec mock de l'API Google."""

    @patch("app.services.interview_format.google_meet_provider.build")
    @patch("app.services.interview_format.google_meet_provider.GoogleMeetProvider._get_credentials")
    def test_create_meeting_returns_meeting_info(
        self, mock_creds, mock_build
    ):
        """create_meeting retourne un MeetingInfo avec le vrai lien Meet."""
        # Mock de la réponse Google Calendar API
        mock_event = {
            "id": "google-evt-001",
            "conferenceData": {
                "entryPoints": [
                    {
                        "entryPointType": "video",
                        "uri": "https://meet.google.com/xyz-abcd-efg",
                    }
                ]
            },
        }
        mock_service = MagicMock()
        mock_service.events().insert().execute.return_value = mock_event
        mock_build.return_value = mock_service
        mock_creds.return_value = MagicMock(valid=True)

        from app.services.interview_format.google_meet_provider import GoogleMeetProvider
        from app.core.config import get_settings
        svc = GoogleMeetProvider(settings=get_settings())

        result = svc.create_meeting(
            interview_id="INT-2026-000001",
            candidate_name="Jean Dupont",
            recruiter_email="alice@mercure.com",
            scheduled_at=datetime(2026, 8, 1, 10, 0, tzinfo=timezone.utc),
            duration_minutes=60,
            interview_format="Video",
        )

        assert result.meeting_link == "https://meet.google.com/xyz-abcd-efg"
        assert result.meeting_id == "google-evt-001"
        assert result.meeting_code == "xyz-abcd-efg"
        assert result.meeting_password is None

    @patch("app.services.interview_format.google_meet_provider.build")
    @patch("app.services.interview_format.google_meet_provider.GoogleMeetProvider._get_credentials")
    def test_create_meeting_raises_error_if_no_meet_link(
        self, mock_creds, mock_build
    ):
        """Si l'événement n'a pas de conférence Meet, lève GoogleMeetCreationError."""
        mock_event = {"id": "evt-no-meet", "conferenceData": {"entryPoints": []}}
        mock_service = MagicMock()
        mock_service.events().insert().execute.return_value = mock_event
        mock_build.return_value = mock_service
        mock_creds.return_value = MagicMock(valid=True)

        from app.services.interview_format.google_meet_provider import GoogleMeetProvider
        from app.core.config import get_settings
        svc = GoogleMeetProvider(settings=get_settings())

        with pytest.raises(GoogleMeetCreationError):
            svc.create_meeting(
                interview_id="INT-2026-000002",
                candidate_name="Test User",
                recruiter_email="rec@test.com",
                scheduled_at=datetime(2026, 8, 1, 10, 0, tzinfo=timezone.utc),
                duration_minutes=60,
                interview_format="Video",
            )

    @patch("app.services.interview_format.google_meet_provider.build")
    @patch("app.services.interview_format.google_meet_provider.GoogleMeetProvider._get_credentials")
    def test_create_meeting_uses_hangout_link_fallback(
        self, mock_creds, mock_build
    ):
        """Si entryPoints est vide mais hangoutLink présent, l'utilise comme fallback."""
        mock_event = {
            "id": "evt-hangout",
            "conferenceData": {"entryPoints": []},
            "hangoutLink": "https://meet.google.com/fallback-link",
        }
        mock_service = MagicMock()
        mock_service.events().insert().execute.return_value = mock_event
        mock_build.return_value = mock_service
        mock_creds.return_value = MagicMock(valid=True)

        from app.services.interview_format.google_meet_provider import GoogleMeetProvider
        from app.core.config import get_settings
        svc = GoogleMeetProvider(settings=get_settings())

        result = svc.create_meeting(
            interview_id="INT-2026-000003",
            candidate_name="Test",
            recruiter_email="r@r.com",
            scheduled_at=datetime(2026, 8, 1, 10, 0, tzinfo=timezone.utc),
            duration_minutes=30,
            interview_format="Video",
        )

        assert result.meeting_link == "https://meet.google.com/fallback-link"
