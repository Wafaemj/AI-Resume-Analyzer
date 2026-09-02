"""
Exceptions métier du microservice mercure_ia_interview.

Toutes les exceptions levées par la couche service héritent de
``MercureInterviewBaseException`` afin de permettre une gestion centralisée
dans les handlers FastAPI déclarés dans ``main.py``.

Hierarchy:
    MercureInterviewBaseException
    ├── ShortlistEmptyError
    ├── NoAvailableSlotsError
    ├── InvalidScoreError
    └── CandidateNotFoundError

Example:
    from app.core.exceptions import NoAvailableSlotsError

    raise NoAvailableSlotsError(candidate_id="CAND-001")
"""

from __future__ import annotations

from typing import Any


# ── Base ───────────────────────────────────────────────────────────────────────


class MercureInterviewBaseException(Exception):
    """Exception de base pour le microservice Interview Planner.

    Attributes:
        message: Message humainement lisible décrivant l'erreur.
        detail: Informations complémentaires facultatives (dict ou str).
        status_code: Code HTTP conseillé pour la réponse API.
    """

    status_code: int = 500
    default_message: str = "Une erreur interne est survenue."

    def __init__(
        self,
        message: str | None = None,
        detail: Any | None = None,
    ) -> None:
        """Initialise l'exception avec un message et un détail optionnel.

        Args:
            message: Message décrivant l'erreur. Si None, utilise ``default_message``.
            detail: Données complémentaires libres (dict, str, list…).
        """
        self.message: str = message or self.default_message
        self.detail: Any = detail
        super().__init__(self.message)

    def to_dict(self) -> dict[str, Any]:
        """Sérialise l'exception en dictionnaire JSON-serializable.

        Returns:
            Dictionnaire contenant ``error``, ``message`` et ``detail``.
        """
        return {
            "error": self.__class__.__name__,
            "message": self.message,
            "detail": self.detail,
        }


# ── Exceptions métier ──────────────────────────────────────────────────────────


class ShortlistEmptyError(MercureInterviewBaseException):
    """Levée lorsque la shortlist fournie ne contient aucun candidat.

    Attributes:
        status_code: 422 — Entité non processable.

    Example:
        raise ShortlistEmptyError()
    """

    status_code: int = 422
    default_message: str = "La shortlist ne contient aucun candidat."

    def __init__(self, message: str | None = None) -> None:
        """Initialise l'exception avec un message optionnel.

        Args:
            message: Message personnalisé. Si None, utilise le message par défaut.
        """
        super().__init__(message=message)


class NoAvailableSlotsError(MercureInterviewBaseException):
    """Levée lorsqu'aucun créneau n'est disponible pour un candidat.

    Attributes:
        status_code: 409 — Conflit de ressource.

    Example:
        raise NoAvailableSlotsError(candidate_id="CAND-001")
    """

    status_code: int = 409
    default_message: str = "Aucun créneau disponible pour ce candidat."

    def __init__(
        self,
        candidate_id: str,
        message: str | None = None,
    ) -> None:
        """Initialise l'exception avec l'identifiant du candidat concerné.

        Args:
            candidate_id: Identifiant unique du candidat sans créneau.
            message: Message personnalisé optionnel.
        """
        super().__init__(
            message=message
            or f"Aucun créneau disponible pour le candidat '{candidate_id}'.",
            detail={"candidate_id": candidate_id},
        )


class InvalidScoreError(MercureInterviewBaseException):
    """Levée lorsqu'un score de candidat est en dehors de la plage [0, 100].

    Attributes:
        status_code: 422 — Entité non processable.

    Example:
        raise InvalidScoreError(candidate_id="CAND-001", score=150.0)
    """

    status_code: int = 422
    default_message: str = "Le score du candidat est invalide."

    def __init__(
        self,
        candidate_id: str,
        score: float,
        message: str | None = None,
    ) -> None:
        """Initialise l'exception avec l'identifiant et le score invalide.

        Args:
            candidate_id: Identifiant du candidat avec un score invalide.
            score: Valeur du score hors plage.
            message: Message personnalisé optionnel.
        """
        super().__init__(
            message=message
            or (
                f"Le score '{score}' du candidat '{candidate_id}' "
                "est hors de la plage autorisée [0, 100]."
            ),
            detail={"candidate_id": candidate_id, "score": score},
        )


class CandidateNotFoundError(MercureInterviewBaseException):
    """Levée lorsqu'un candidat référencé est introuvable dans la shortlist.

    Attributes:
        status_code: 404 — Ressource non trouvée.

    Example:
        raise CandidateNotFoundError(candidate_id="CAND-999")
    """

    status_code: int = 404
    default_message: str = "Candidat introuvable."

    def __init__(
        self,
        candidate_id: str,
        message: str | None = None,
    ) -> None:
        """Initialise l'exception avec l'identifiant manquant.

        Args:
            candidate_id: Identifiant du candidat introuvable.
            message: Message personnalisé optionnel.
        """
        super().__init__(
            message=message
            or f"Le candidat '{candidate_id}' est introuvable dans la shortlist.",
            detail={"candidate_id": candidate_id},
        )


class JobNotFoundError(MercureInterviewBaseException):
    """Levée lorsqu'un poste référencé est introuvable.

    Attributes:
        status_code: 404 — Ressource non trouvée.

    Example:
        raise JobNotFoundError(job_id="JOB-123")
    """

    status_code: int = 404
    default_message: str = "Poste introuvable."

    def __init__(
        self,
        job_id: str,
        message: str | None = None,
    ) -> None:
        """Initialise l'exception avec l'identifiant du poste manquant.

        Args:
            job_id: Identifiant du poste introuvable.
            message: Message personnalisé optionnel.
        """
        super().__init__(
            message=message
            or f"Le poste '{job_id}' est introuvable.",
            detail={"job_id": job_id},
        )


class DatabaseConnectionError(MercureInterviewBaseException):
    """Levée lorsqu'une erreur de connexion à la base de données survient.

    Attributes:
        status_code: 500 — Erreur interne du serveur.
    """

    status_code: int = 500
    default_message: str = "Erreur de connexion à la base de données."

    def __init__(
        self,
        message: str | None = None,
        detail: Any | None = None,
    ) -> None:
        super().__init__(message=message or self.default_message, detail=detail)


class PlanningError(MercureInterviewBaseException):
    """Levée lorsqu'une erreur générique survient durant la planification.

    Attributes:
        status_code: 500 — Erreur interne.

    Example:
        raise PlanningError(detail="Erreur inattendue lors du tri des candidats.")
    """

    status_code: int = 500
    default_message: str = "Une erreur est survenue durant la planification des entretiens."

    def __init__(
        self,
        message: str | None = None,
        detail: Any | None = None,
    ) -> None:
        """Initialise l'exception avec un message et un détail optionnel.

        Args:
            message: Message décrivant l'erreur.
            detail: Informations complémentaires.
        """
        super().__init__(message=message, detail=detail)


# ── Exceptions Google API ──────────────────────────────────────────────────────


class GoogleCalendarError(MercureInterviewBaseException):
    """Exception de base pour les erreurs liées à l'API Google Calendar / Meet.

    Attributes:
        status_code: 502 — Bad Gateway (erreur d'un service externe).

    Example:
        raise GoogleCalendarError(message="Erreur lors de la création de l'événement.")
    """

    status_code: int = 502
    default_message: str = "Erreur lors de la communication avec Google Calendar API."

    def __init__(
        self,
        message: str | None = None,
        detail: Any | None = None,
    ) -> None:
        super().__init__(message=message, detail=detail)


class GoogleAuthError(GoogleCalendarError):
    """Levée lorsque les credentials OAuth2 Google sont invalides ou expirés
    et que le refresh automatique a échoué.

    Attributes:
        status_code: 401 — Non autorisé.

    Example:
        raise GoogleAuthError()
    """

    status_code: int = 401
    default_message: str = (
        "Authentification Google échouée : credentials invalides ou refresh_token expiré."
    )

    def __init__(self, message: str | None = None, detail: Any | None = None) -> None:
        super().__init__(message=message, detail=detail)


class GoogleQuotaError(GoogleCalendarError):
    """Levée lorsque le quota de l'API Google Calendar est dépassé.

    Attributes:
        status_code: 429 — Too Many Requests.

    Example:
        raise GoogleQuotaError()
    """

    status_code: int = 429
    default_message: str = "Quota Google Calendar API dépassé. Réessayez ultérieurement."

    def __init__(self, message: str | None = None, detail: Any | None = None) -> None:
        super().__init__(message=message, detail=detail)


class GoogleMeetCreationError(GoogleCalendarError):
    """Levée lorsque la création de la conférence Google Meet échoue
    (conférence non générée dans l'événement Calendar).

    Attributes:
        status_code: 502 — Bad Gateway.

    Example:
        raise GoogleMeetCreationError(event_id="abc123")
    """

    status_code: int = 502
    default_message: str = "La conférence Google Meet n'a pas pu être créée."

    def __init__(
        self,
        event_id: str | None = None,
        message: str | None = None,
    ) -> None:
        super().__init__(
            message=message or self.default_message,
            detail={"event_id": event_id} if event_id else None,
        )


class GoogleTimeoutError(GoogleCalendarError):
    """Levée lorsque l'appel à Google Calendar API dépasse le timeout configuré.

    Attributes:
        status_code: 504 — Gateway Timeout.

    Example:
        raise GoogleTimeoutError(timeout_seconds=10)
    """

    status_code: int = 504
    default_message: str = "Timeout lors de la communication avec Google Calendar API."

    def __init__(
        self,
        timeout_seconds: int | None = None,
        message: str | None = None,
    ) -> None:
        super().__init__(
            message=message or self.default_message,
            detail={"timeout_seconds": timeout_seconds} if timeout_seconds else None,
        )


# ── Exceptions de validation entretien ─────────────────────────────────────────


class ConsentRequiredError(MercureInterviewBaseException):
    """Levée lorsqu'un enregistrement est activé sans consentement du candidat.

    Le consentement ne doit jamais être considéré comme implicite.
    L'API doit empêcher toute tentative d'enregistrement sans consentement explicite.

    Attributes:
        status_code: 422 — Entité non processable.

    Example:
        raise ConsentRequiredError()
    """

    status_code: int = 422
    default_message: str = (
        "L'enregistrement de l'entretien est activé mais le consentement "
        "du candidat n'a pas été obtenu. Le consentement explicite est obligatoire."
    )

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message=message)


class InvalidInterviewFormatError(MercureInterviewBaseException):
    """Levée lorsque le format et le fournisseur d'entretien sont incompatibles.

    Exemples d'incompatibilité :
    - format=in_person avec provider=zoom
    - format=phone avec provider=google_meet

    Attributes:
        status_code: 422 — Entité non processable.

    Example:
        raise InvalidInterviewFormatError(
            interview_format="in_person", provider="zoom"
        )
    """

    status_code: int = 422
    default_message: str = "Le format d'entretien et le fournisseur sont incompatibles."

    def __init__(
        self,
        interview_format: str | None = None,
        provider: str | None = None,
        message: str | None = None,
    ) -> None:
        super().__init__(
            message=message
            or (
                f"Le format '{interview_format}' est incompatible avec "
                f"le fournisseur '{provider}'."
            ),
            detail={
                "interview_format": interview_format,
                "provider": provider,
            },
        )


class InterviewDateInPastError(MercureInterviewBaseException):
    """Levée lorsque la date d'un entretien est dans le passé.

    Attributes:
        status_code: 422 — Entité non processable.

    Example:
        raise InterviewDateInPastError(scheduled_at="2020-01-01T10:00:00Z")
    """

    status_code: int = 422
    default_message: str = "La date de l'entretien ne peut pas être dans le passé."

    def __init__(
        self,
        scheduled_at: str | None = None,
        message: str | None = None,
    ) -> None:
        super().__init__(
            message=message or self.default_message,
            detail={"scheduled_at": scheduled_at} if scheduled_at else None,
        )


class ProviderNotImplementedError(MercureInterviewBaseException):
    """Levée lorsqu'un fournisseur de réunion n'est pas encore intégré.

    Attributes:
        status_code: 501 — Not Implemented.

    Example:
        raise ProviderNotImplementedError(provider="zoom")
    """

    status_code: int = 501
    default_message: str = "Ce fournisseur de réunion n'est pas encore implémenté."

    def __init__(
        self,
        provider: str | None = None,
        message: str | None = None,
    ) -> None:
        super().__init__(
            message=message
            or f"Le fournisseur '{provider}' n'est pas encore implémenté. "
            "Intégration prévue dans une version ultérieure.",
            detail={"provider": provider, "status": "non implémenté"},
        )

