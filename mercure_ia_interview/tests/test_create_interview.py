"""
Tests de la Phase M3.3 — Création d'entretien multi-format.

Ce module teste :
1. La création vidéo (Google Meet) avec réponse structurée pour Odoo.
2. La création présentiel (InPersonProvider) avec lieu obligatoire.
3. La création téléphonique (PhoneProvider) avec numéro obligatoire.
4. La validation du consentement (recording_enabled sans consent → 422).
5. La validation format↔provider (in_person + zoom → 422).
6. La gestion des erreurs Google (auth, quota, timeout, meet).
7. La persistance avec tous les champs enrichis.
8. Le provider non implémenté (zoom → 501).

Architecture de mock :
    - Les providers sont mockés via ``unittest.mock.patch`` sur ProviderFactory.
    - Le repository est injecté via ``dependency_overrides`` (vide par test).
"""

import pytest
from unittest.mock import MagicMock, patch
from datetime import datetime, timezone, timedelta

from fastapi.testclient import TestClient

from app.main import app
from app.repositories.interview_repository import InMemoryInterviewRepository
from app.api.routes_create_interview import get_interview_repository
from app.schemas.create_interview_response import MeetingInfo, InterviewStatus
from app.services.interview_format.google_meet_provider import GoogleMeetProvider
from app.core.exceptions import (
    GoogleAuthError,
    GoogleQuotaError,
    GoogleMeetCreationError,
    GoogleTimeoutError,
    GoogleCalendarError,
    ProviderNotImplementedError,
)


# ── Constantes ─────────────────────────────────────────────────────────────────

MOCK_MEET_LINK = "https://meet.google.com/abc-defg-hij"
MOCK_MEET_CODE = "abc-defg-hij"
MOCK_EVENT_ID = "google-event-id-123456"

# Date future dynamique pour les validations
FUTURE_DATE = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()


# ── Helpers ────────────────────────────────────────────────────────────────────

def make_mock_meeting_info(
    interview_format: str = "video",
    meet_link: str = MOCK_MEET_LINK,
    event_id: str = MOCK_EVENT_ID,
) -> MeetingInfo:
    """Retourne un MeetingInfo simulant une vraie réponse Google Meet."""
    return MeetingInfo(
        meeting_id=event_id,
        meeting_link=meet_link,
        meeting_provider="google_meet",
        google_event_id=event_id,
        scheduled_at=datetime(2026, 9, 1, 10, 0, 0, tzinfo=timezone.utc),
        duration_minutes=60,
        organizer_email="alice@mercure.com",
        meeting_code=MOCK_MEET_CODE,
        meeting_password=None,
        location=None,
        phone_number=None,
    )


def make_mock_in_person_info(location: str = "Bureaux Mercure IT, Casablanca") -> MeetingInfo:
    """Retourne un MeetingInfo pour un entretien présentiel."""
    return MeetingInfo(
        meeting_id="local-INT-2026-000001",
        meeting_link=None,
        meeting_provider="none",
        google_event_id="",
        scheduled_at=datetime(2026, 9, 1, 10, 0, 0, tzinfo=timezone.utc),
        duration_minutes=60,
        organizer_email="alice@mercure.com",
        meeting_code=None,
        meeting_password=None,
        location=location,
        phone_number=None,
    )


def make_mock_phone_info(phone_number: str = "+212600000000") -> MeetingInfo:
    """Retourne un MeetingInfo pour un entretien téléphonique."""
    return MeetingInfo(
        meeting_id="phone-INT-2026-000001",
        meeting_link=None,
        meeting_provider="twilio",
        google_event_id="",
        scheduled_at=datetime(2026, 9, 1, 10, 0, 0, tzinfo=timezone.utc),
        duration_minutes=30,
        organizer_email="alice@mercure.com",
        meeting_code=None,
        meeting_password=None,
        location=None,
        phone_number=phone_number,
    )


# ── Fixtures ───────────────────────────────────────────────────────────────────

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
    """TestClient avec repository vide et ProviderFactory mocké dynamique."""
    app.dependency_overrides[get_interview_repository] = lambda: fresh_repository

    def mock_get_provider_side_effect(provider_name: str):
        if provider_name == "google_meet":
            return mock_google_provider
        elif provider_name == "none":
            from app.services.interview_format.in_person_provider import InPersonProvider
            mock_in_person = MagicMock(spec=InPersonProvider)
            mock_in_person.create_meeting.side_effect = lambda **kwargs: make_mock_in_person_info(kwargs.get("location", "Bureaux Mercure IT, Casablanca"))
            return mock_in_person
        elif provider_name == "twilio":
            from app.services.interview_format.phone_provider import PhoneProvider
            mock_phone = MagicMock(spec=PhoneProvider)
            mock_phone.create_meeting.side_effect = lambda **kwargs: make_mock_phone_info(kwargs.get("phone_number", "+212600000000"))
            return mock_phone
        else:
            raise ProviderNotImplementedError(provider=provider_name)

    with patch("app.services.interview_creation_service.ProviderFactory.get_provider") as mock_get_provider:
        mock_get_provider.side_effect = mock_get_provider_side_effect
        yield TestClient(app)

    app.dependency_overrides.clear()


def get_valid_payload(format_type: str = "video", provider: str = "google_meet") -> dict:
    """Payload de création d'entretien valide."""
    payload = {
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
            "provider": provider,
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

    # Ajouter les champs obligatoires selon le format
    if format_type == "in_person":
        payload["planning"]["location"] = "Bureaux Mercure IT, Casablanca"
        payload["planning"]["provider"] = "none"
    elif format_type == "phone":
        payload["planning"]["phone_number"] = "+212600000000"
        payload["planning"]["provider"] = "twilio"

    return payload


# ── Tests : Création vidéo avec Google Meet ────────────────────────────────────


class TestCreateInterviewVideo:
    """Vérifie la création d'entretien vidéo avec Google Meet."""

    def test_create_interview_returns_201(self, client: TestClient):
        """La création retourne HTTP 201."""
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        assert resp.status_code == 201

    def test_response_contains_meet_link(self, client: TestClient):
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

    def test_response_interview_id_format(self, client: TestClient):
        """L'interview_id respecte le format INT-YYYY-NNNNNN."""
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        data = resp.json()
        assert data["interview_id"].startswith("INT-2026-")

    def test_response_status_is_planned(self, client: TestClient):
        """Le statut initial de l'entretien est 'planned'."""
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        assert resp.json()["status"] == "planned"

    def test_response_contains_job_info(self, client: TestClient):
        """La réponse contient les informations du poste."""
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        data = resp.json()
        assert data["job"]["job_id"] == "JOB-456"
        assert data["job"]["job_title"] == "Développeur Full Stack"

    def test_response_contains_interview_format(self, client: TestClient):
        """La réponse contient le format de l'entretien."""
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        data = resp.json()
        assert data["interview_format"] == "video"

    def test_response_contains_provider(self, client: TestClient):
        """La réponse contient le fournisseur utilisé."""
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        data = resp.json()
        assert data["provider"] == "google_meet"


# ── Tests : Création présentiel ────────────────────────────────────────────────


class TestCreateInterviewInPerson:
    """Vérifie la création d'entretien en présentiel."""

    def test_in_person_returns_201(self, client: TestClient):
        """Un entretien présentiel avec lieu retourne 201."""
        resp = client.post("/v1/create-interview", json=get_valid_payload("in_person"))
        assert resp.status_code == 201

    def test_in_person_has_location(self, client: TestClient):
        """La réponse contient le lieu de l'entretien présentiel."""
        resp = client.post("/v1/create-interview", json=get_valid_payload("in_person"))
        data = resp.json()
        assert data["meeting"]["location"] == "Bureaux Mercure IT, Casablanca"

    def test_in_person_no_meeting_link(self, client: TestClient):
        """Un entretien présentiel n'a pas de lien de réunion."""
        resp = client.post("/v1/create-interview", json=get_valid_payload("in_person"))
        data = resp.json()
        assert data["meeting"]["meeting_link"] is None

    def test_in_person_without_location_returns_422(self, client: TestClient):
        """Un entretien présentiel sans lieu retourne 422."""
        payload = get_valid_payload("in_person")
        del payload["planning"]["location"]
        resp = client.post("/v1/create-interview", json=payload)
        assert resp.status_code == 422


# ── Tests : Création téléphonique ──────────────────────────────────────────────


class TestCreateInterviewPhone:
    """Vérifie la création d'entretien téléphonique."""

    def test_phone_returns_201(self, client: TestClient):
        """Un entretien téléphonique avec numéro retourne 201."""
        resp = client.post("/v1/create-interview", json=get_valid_payload("phone"))
        assert resp.status_code == 201

    def test_phone_has_phone_number(self, client: TestClient):
        """La réponse contient le numéro de téléphone."""
        resp = client.post("/v1/create-interview", json=get_valid_payload("phone"))
        data = resp.json()
        assert data["meeting"]["phone_number"] == "+212600000000"

    def test_phone_no_meeting_link(self, client: TestClient):
        """Un entretien téléphonique n'a pas de lien de réunion."""
        resp = client.post("/v1/create-interview", json=get_valid_payload("phone"))
        data = resp.json()
        assert data["meeting"]["meeting_link"] is None

    def test_phone_without_number_returns_422(self, client: TestClient):
        """Un entretien téléphonique sans numéro retourne 422."""
        payload = get_valid_payload("phone")
        del payload["planning"]["phone_number"]
        resp = client.post("/v1/create-interview", json=payload)
        assert resp.status_code == 422


# ── Tests : Consentement enregistrement ────────────────────────────────────────


class TestRecordingConsent:
    """Vérifie la gestion du consentement pour l'enregistrement."""

    def test_recording_without_consent_returns_422(self, client: TestClient):
        """recording_enabled=True + candidate_consent=False → 422."""
        payload = get_valid_payload()
        payload["recording"] = {
            "recording_enabled": True,
            "candidate_consent": False,
        }
        resp = client.post("/v1/create-interview", json=payload)
        assert resp.status_code == 422

    def test_recording_with_consent_returns_201(self, client: TestClient):
        """recording_enabled=True + candidate_consent=True → 201."""
        payload = get_valid_payload()
        payload["recording"] = {
            "recording_enabled": True,
            "candidate_consent": True,
        }
        resp = client.post("/v1/create-interview", json=payload)
        assert resp.status_code == 201

    def test_no_recording_no_consent_returns_201(self, client: TestClient):
        """recording_enabled=False + candidate_consent=False → 201."""
        payload = get_valid_payload()
        payload["recording"] = {
            "recording_enabled": False,
            "candidate_consent": False,
        }
        resp = client.post("/v1/create-interview", json=payload)
        assert resp.status_code == 201

    def test_consent_status_obtained(self, client: TestClient):
        """Quand le consentement est obtenu, consent_status='obtained'."""
        payload = get_valid_payload()
        payload["recording"] = {
            "recording_enabled": True,
            "candidate_consent": True,
        }
        resp = client.post("/v1/create-interview", json=payload)
        data = resp.json()
        assert data["recording"]["consent_status"] == "obtained"

    def test_consent_status_not_required(self, client: TestClient):
        """Quand l'enregistrement est désactivé, consent_status='not_required'."""
        payload = get_valid_payload()
        resp = client.post("/v1/create-interview", json=payload)
        data = resp.json()
        assert data["recording"]["consent_status"] == "not_required"


# ── Tests : Validations format/provider ────────────────────────────────────────


class TestFormatProviderValidation:
    """Vérifie la validation de compatibilité format ↔ provider."""

    def test_in_person_with_zoom_returns_422(self, client: TestClient):
        """Format 'in_person' avec provider 'zoom' → 422."""
        payload = get_valid_payload("in_person")
        payload["planning"]["provider"] = "zoom"
        resp = client.post("/v1/create-interview", json=payload)
        assert resp.status_code == 422

    def test_unknown_format_returns_422(self, client: TestClient):
        """Un format d'entretien inconnu retourne 422."""
        payload = get_valid_payload()
        payload["planning"]["interview_format"] = "hologram"
        resp = client.post("/v1/create-interview", json=payload)
        assert resp.status_code == 422

    def test_negative_duration_returns_422(self, client: TestClient):
        """Une durée négative retourne 422."""
        payload = get_valid_payload()
        payload["planning"]["duration_minutes"] = -10
        resp = client.post("/v1/create-interview", json=payload)
        assert resp.status_code == 422

    def test_missing_field_returns_422(self, client: TestClient):
        """Un payload incomplet retourne 422."""
        payload = get_valid_payload()
        del payload["planning"]["duration_minutes"]
        resp = client.post("/v1/create-interview", json=payload)
        assert resp.status_code == 422

    def test_missing_job_returns_422(self, client: TestClient):
        """Un payload sans 'job' retourne 422."""
        payload = get_valid_payload()
        del payload["job"]
        resp = client.post("/v1/create-interview", json=payload)
        assert resp.status_code == 422


# ── Tests : Date dans le passé ─────────────────────────────────────────────────


class TestDateValidation:
    """Vérifie que les dates dans le passé sont rejetées."""

    def test_past_date_returns_422(self, client: TestClient):
        """Une date dans le passé retourne 422."""
        payload = get_valid_payload()
        payload["planning"]["scheduled_at"] = "2020-01-01T10:00:00Z"
        resp = client.post("/v1/create-interview", json=payload)
        assert resp.status_code == 422


# ── Tests : Provider non implémenté ────────────────────────────────────────────


class TestProviderNotImplemented:
    """Vérifie que les providers non implémentés retournent 501."""

    def test_zoom_returns_501(self, fresh_repository: InMemoryInterviewRepository):
        """Provider 'zoom' → 501 Not Implemented."""
        app.dependency_overrides[get_interview_repository] = lambda: fresh_repository

        with patch(
            "app.services.interview_creation_service.ProviderFactory.get_provider",
            side_effect=ProviderNotImplementedError(provider="zoom"),
        ):
            client = TestClient(app, raise_server_exceptions=False)
            payload = get_valid_payload("video", "zoom")
            resp = client.post("/v1/create-interview", json=payload)

        app.dependency_overrides.clear()
        assert resp.status_code == 501
        assert resp.json()["error"] == "ProviderNotImplementedError"

    def test_teams_returns_501(self, fresh_repository: InMemoryInterviewRepository):
        """Provider 'teams' → 501 Not Implemented."""
        app.dependency_overrides[get_interview_repository] = lambda: fresh_repository

        with patch(
            "app.services.interview_creation_service.ProviderFactory.get_provider",
            side_effect=ProviderNotImplementedError(provider="teams"),
        ):
            client = TestClient(app, raise_server_exceptions=False)
            payload = get_valid_payload("video", "teams")
            resp = client.post("/v1/create-interview", json=payload)

        app.dependency_overrides.clear()
        assert resp.status_code == 501
        assert resp.json()["error"] == "ProviderNotImplementedError"


# ── Tests : Persistance enrichie ───────────────────────────────────────────────


class TestPersistenceEnriched:
    """Vérifie que tous les nouveaux champs sont persistés."""

    def test_interview_is_saved(
        self, client: TestClient, fresh_repository: InMemoryInterviewRepository
    ):
        """Après création, le repository contient 1 entretien."""
        assert fresh_repository.count() == 0
        client.post("/v1/create-interview", json=get_valid_payload())
        assert fresh_repository.count() == 1

    def test_saved_record_has_job(
        self, client: TestClient, fresh_repository: InMemoryInterviewRepository
    ):
        """L'enregistrement persisté contient le job_id et job_title."""
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        iid = resp.json()["interview_id"]
        record = fresh_repository.get_by_id(iid)
        assert record is not None
        assert record.job.job_id == "JOB-456"
        assert record.job.job_title == "Développeur Full Stack"

    def test_saved_record_has_format_and_provider(
        self, client: TestClient, fresh_repository: InMemoryInterviewRepository
    ):
        """L'enregistrement persisté contient le format et le provider."""
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        iid = resp.json()["interview_id"]
        record = fresh_repository.get_by_id(iid)
        assert record.interview_format == "video"
        assert record.provider == "google_meet"

    def test_saved_record_has_recording_info(
        self, client: TestClient, fresh_repository: InMemoryInterviewRepository
    ):
        """L'enregistrement persisté contient les infos d'enregistrement."""
        payload = get_valid_payload()
        payload["recording"] = {"recording_enabled": True, "candidate_consent": True}
        resp = client.post("/v1/create-interview", json=payload)
        iid = resp.json()["interview_id"]
        record = fresh_repository.get_by_id(iid)
        assert record.recording.recording_enabled is True
        assert record.recording.candidate_consent is True

    def test_saved_record_status_planned(
        self, client: TestClient, fresh_repository: InMemoryInterviewRepository
    ):
        """L'entretien persisté a le statut 'planned'."""
        resp = client.post("/v1/create-interview", json=get_valid_payload())
        iid = resp.json()["interview_id"]
        record = fresh_repository.get_by_id(iid)
        assert record.status == InterviewStatus.PLANNED

    def test_multiple_interviews_all_persisted(
        self, client: TestClient, fresh_repository: InMemoryInterviewRepository
    ):
        """Plusieurs créations successives persistent tous les entretiens."""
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
        """Helper : TestClient avec provider levant une exception."""
        mock = MagicMock(spec=GoogleMeetProvider)
        mock.create_meeting.side_effect = error
        app.dependency_overrides[get_interview_repository] = lambda: fresh_repository

        patcher = patch("app.services.interview_creation_service.ProviderFactory.get_provider")
        mock_get_provider = patcher.start()
        mock_get_provider.return_value = mock

        client = TestClient(app, raise_server_exceptions=False)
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
        """GoogleCalendarError → 502 Bad Gateway."""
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


# ── Tests : Repository isolé ──────────────────────────────────────────────────


class TestInMemoryInterviewRepository:
    """Tests unitaires du repository enrichi."""

    def test_empty_repository_count_is_zero(self, fresh_repository):
        assert fresh_repository.count() == 0

    def test_get_by_id_returns_none_for_unknown_id(self, fresh_repository):
        result = fresh_repository.get_by_id("INT-UNKNOWN")
        assert result is None

    def test_list_all_empty(self, fresh_repository):
        assert fresh_repository.list_all() == []

    def test_update_status(self, fresh_repository):
        """update_status change le statut et retourne le record mis à jour."""
        from app.repositories.interview_repository import InterviewRecord
        from app.schemas.create_interview_request import CandidateCreate, JobCreate, RecruiterCreate, GuideCreate

        record = InterviewRecord(
            interview_id="INT-2026-TEST-01",
            candidate=CandidateCreate(candidate_id="c1", candidate_name="Test"),
            job=JobCreate(job_id="j1", job_title="Dev"),
            recruiter=RecruiterCreate(recruiter_id="r1", recruiter_name="R", recruiter_email="r@t.com"),
            interview_format="video",
            provider="google_meet",
            meeting=MeetingInfo(
                meeting_id="M1",
                scheduled_at=datetime(2026, 9, 1, 10, 0, tzinfo=timezone.utc),
                duration_minutes=60,
            ),
            guide=GuideCreate(guide_id="g1", total_questions=10),
        )
        fresh_repository.save(record)
        updated = fresh_repository.update_status("INT-2026-TEST-01", InterviewStatus.CONFIRMED)
        assert updated is not None
        assert updated.status == InterviewStatus.CONFIRMED

    def test_update_status_unknown_returns_none(self, fresh_repository):
        result = fresh_repository.update_status("NOPE", InterviewStatus.CONFIRMED)
        assert result is None
