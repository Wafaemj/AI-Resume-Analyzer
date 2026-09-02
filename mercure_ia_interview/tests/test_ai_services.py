"""
Tests Unitaires pour les services d'intelligence artificielle (M3.4).

Vérifie le bon fonctionnement du TranscriptionService (Whisper) et 
du ScoringService (Llama-3), ainsi que la gestion des erreurs.
"""

import pytest
from unittest.mock import MagicMock, patch
from pydantic import ValidationError

from app.schemas.interview_analysis import TranscriptionData, InterviewScore
from app.services.ai.transcription_service import TranscriptionService, TranscriptionError
from app.services.ai.scoring_service import ScoringService, ScoringError


# ── Fixtures Groq Mock ────────────────────────────────────────────────────────

@pytest.fixture
def mock_groq_client():
    """Mock du client Groq."""
    return MagicMock()


@pytest.fixture
def transcription_service(mock_groq_client):
    """TranscriptionService injecté avec le mock Groq."""
    return TranscriptionService(groq_client=mock_groq_client)


@pytest.fixture
def scoring_service(mock_groq_client):
    """ScoringService injecté avec le mock Groq."""
    return ScoringService(groq_client=mock_groq_client)


# ── Tests : TranscriptionService ───────────────────────────────────────────────

class TestTranscriptionService:
    
    @patch("os.path.exists")
    @patch("builtins.open")
    def test_transcribe_audio_success(self, mock_open, mock_exists, transcription_service, mock_groq_client):
        """Vérifie que la transcription retourne bien un TranscriptionData valide."""
        mock_exists.return_value = True
        
        # Mock de la réponse Groq
        mock_response = MagicMock()
        mock_response.text = "Ceci est un test de transcription audio."
        mock_groq_client.audio.transcriptions.create.return_value = mock_response
        
        result = transcription_service.transcribe_audio("fake_path.mp3")
        
        assert isinstance(result, TranscriptionData)
        assert result.text == "Ceci est un test de transcription audio."
        assert result.language == "fr"
        
        # Vérifie que groq a bien été appelé avec le bon modèle
        mock_groq_client.audio.transcriptions.create.assert_called_once()
        kwargs = mock_groq_client.audio.transcriptions.create.call_args[1]
        assert kwargs["model"] == "whisper-large-v3"
        assert kwargs["language"] == "fr"

    @patch("os.path.exists")
    def test_transcribe_audio_file_not_found(self, mock_exists, transcription_service):
        """Vérifie que FileNotFoundError est levée si le fichier n'existe pas."""
        mock_exists.return_value = False
        with pytest.raises(FileNotFoundError):
            transcription_service.transcribe_audio("missing.mp3")

    @patch("os.path.exists")
    @patch("builtins.open")
    def test_transcribe_audio_api_error(self, mock_open, mock_exists, transcription_service, mock_groq_client):
        """Vérifie que TranscriptionError est levée si Groq échoue."""
        mock_exists.return_value = True
        mock_groq_client.audio.transcriptions.create.side_effect = Exception("API Down")
        
        with pytest.raises(TranscriptionError, match="Échec de la transcription Whisper"):
            transcription_service.transcribe_audio("fake_path.mp3")


# ── Tests : ScoringService ─────────────────────────────────────────────────────

class TestScoringService:

    def test_evaluate_interview_success(self, scoring_service, mock_groq_client):
        """Vérifie que le score est correctement instancié depuis un JSON valide."""
        # JSON valide simulant la réponse du LLM
        valid_json_response = '''
        {
            "score": 8.5,
            "strengths": ["Bonne communication", "Maitrise de Python"],
            "weaknesses": ["Manque d'expérience en CI/CD"],
            "recommendation": "Embaucher",
            "reasoning": "Le candidat a montré de solides bases."
        }
        '''
        mock_message = MagicMock()
        mock_message.content = valid_json_response
        mock_choice = MagicMock()
        mock_choice.message = mock_message
        mock_groq_client.chat.completions.create.return_value = MagicMock(choices=[mock_choice])
        
        result = scoring_service.evaluate_interview("Bonjour, je sais coder.", "Dev Python", "Alice")
        
        assert isinstance(result, InterviewScore)
        assert result.score == 8.5
        assert len(result.strengths) == 2
        assert result.recommendation == "Embaucher"
        
        # Vérifie que response_format json_object a bien été utilisé
        kwargs = mock_groq_client.chat.completions.create.call_args[1]
        assert kwargs["response_format"] == {"type": "json_object"}

    def test_evaluate_interview_invalid_json(self, scoring_service, mock_groq_client):
        """Vérifie qu'un JSON mal formé lève une ScoringError."""
        invalid_json = "Ceci n'est pas un JSON"
        mock_message = MagicMock()
        mock_message.content = invalid_json
        mock_groq_client.chat.completions.create.return_value = MagicMock(choices=[MagicMock(message=mock_message)])
        
        with pytest.raises(ScoringError, match="format JSON valide"):
            scoring_service.evaluate_interview("texte", "job", "name")

    def test_evaluate_interview_schema_validation_error(self, scoring_service, mock_groq_client):
        """Vérifie qu'un JSON valide mais ne respectant pas le schéma lève une ScoringError."""
        # Score manquant
        bad_schema_json = '{"strengths": [], "weaknesses": [], "recommendation": "Oui", "reasoning": "Rien"}'
        mock_message = MagicMock()
        mock_message.content = bad_schema_json
        mock_groq_client.chat.completions.create.return_value = MagicMock(choices=[MagicMock(message=mock_message)])
        
        with pytest.raises(ScoringError, match="structure de la réponse IA est incorrecte"):
            scoring_service.evaluate_interview("texte", "job", "name")
