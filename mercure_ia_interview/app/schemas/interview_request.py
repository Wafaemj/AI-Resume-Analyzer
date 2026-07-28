"""
Schémas Pydantic V2 pour la requête de planification d'entretiens.

Ce module définit l'ensemble des modèles d'entrée utilisés par l'endpoint
``POST /v1/plan-interviews``. Tous les modèles sont immutables (frozen)
et documentés avec des exemples Swagger inline.

Models:
    JobCriteria: Critères du poste à pourvoir.
    RecruiterCalendar: Disponibilités du recruteur avec créneaux libres.
    CandidateShortlist: Représentation d'un candidat shortlisté.
    PlanInterviewRequest: Requête complète envoyée par Odoo.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.services.interview_rules import ExperienceLevel


# ── Sous-modèles ───────────────────────────────────────────────────────────────


class JobCriteria(BaseModel):
    """Critères du poste à pourvoir.

    Attributes:
        title: Intitulé du poste.
        seniority: Niveau de séniorité attendu pour le poste.
        complexity: Complexité du poste sur une échelle de 1 à 5.

    Example:
        >>> criteria = JobCriteria(
        ...     title="Data Engineer",
        ...     seniority=ExperienceLevel.MID,
        ...     complexity=3,
        ... )
    """

    model_config = ConfigDict(frozen=True, use_enum_values=True)

    title: Annotated[
        str,
        Field(
            min_length=1,
            max_length=150,
            description="Intitulé du poste à pourvoir.",
            examples=["Data Engineer"],
        ),
    ]
    seniority: Annotated[
        ExperienceLevel,
        Field(
            description=(
                "Niveau de séniorité attendu pour le poste : "
                "junior | mid | senior | lead."
            ),
            examples=["junior"],
        ),
    ]
    complexity: Annotated[
        int,
        Field(
            ge=1,
            le=5,
            description="Complexité du poste sur une échelle de 1 (simple) à 5 (très complexe).",
            examples=[3],
        ),
    ]


class RecruiterCalendar(BaseModel):
    """Disponibilités du recruteur avec ses créneaux libres.

    Attributes:
        available_slots: Liste ordonnée de créneaux disponibles (ISO 8601).
            Doit contenir au moins un créneau.

    Example:
        >>> calendar = RecruiterCalendar(
        ...     available_slots=[
        ...         datetime(2026, 8, 1, 9, 0),
        ...         datetime(2026, 8, 1, 14, 0),
        ...         datetime(2026, 8, 2, 10, 0),
        ...     ]
        ... )
    """

    model_config = ConfigDict(frozen=True)

    available_slots: Annotated[
        list[datetime],
        Field(
            min_length=1,
            description=(
                "Liste ordonnée des créneaux disponibles du recruteur au format ISO 8601. "
                "Au moins un créneau doit être fourni."
            ),
            examples=[
                [
                    "2026-08-01T09:00:00",
                    "2026-08-01T14:00:00",
                    "2026-08-02T10:00:00",
                    "2026-08-03T11:00:00",
                ]
            ],
        ),
    ]

    @field_validator("available_slots", mode="before")
    @classmethod
    def validate_slots_not_in_past(
        cls, value: list[datetime | str],
    ) -> list[datetime | str]:
        """Vérifie qu'aucun créneau n'est dans le passé.

        Args:
            value: Liste brute de créneaux avant conversion.

        Returns:
            La liste inchangée si tous les créneaux sont valides.

        Raises:
            ValueError: Si un créneau est antérieur à la date/heure actuelle.
        """
        now = datetime.now()
        for slot in value:
            # Pydantic effectue la conversion datetime après ce validator (mode=before),
            # on accepte donc str ou datetime ici.
            dt = slot if isinstance(slot, datetime) else datetime.fromisoformat(str(slot))
            if dt < now:
                raise ValueError(
                    f"Le créneau '{dt.isoformat()}' est dans le passé et ne peut pas "
                    "être assigné."
                )
        return value


class CandidateShortlist(BaseModel):
    """Représentation d'un candidat shortlisté.

    Attributes:
        candidate_id: Identifiant unique Odoo du candidat.
        candidate_name: Nom complet du candidat.
        score_global: Score global du candidat issu du module de scoring (0–100).
        experience_level: Niveau d'expérience déclaré du candidat.
        city: Ville de résidence du candidat.
        job_title: Poste actuel ou visé par le candidat.
        remote_possible: Indique si le candidat accepte le travail à distance.
        job_criteria: Critères du poste pour lequel le candidat est shortlisté.
        recruiter_calendar: Disponibilités du recruteur assigné à ce candidat.

    Example:
        >>> candidate = CandidateShortlist(
        ...     candidate_id="CAND-001",
        ...     candidate_name="Alice Dupont",
        ...     score_global=85.0,
        ...     experience_level=ExperienceLevel.JUNIOR,
        ...     city="Paris",
        ...     job_title="Data Engineer",
        ...     remote_possible=True,
        ...     job_criteria=JobCriteria(
        ...         title="Data Engineer", seniority=ExperienceLevel.JUNIOR, complexity=2
        ...     ),
        ...     recruiter_calendar=RecruiterCalendar(
        ...         available_slots=[datetime(2026, 8, 1, 9, 0)]
        ...     ),
        ... )
    """

    model_config = ConfigDict(frozen=True, use_enum_values=True)

    candidate_id: Annotated[
        str,
        Field(
            min_length=1,
            max_length=100,
            description="Identifiant unique Odoo du candidat.",
            examples=["CAND-001"],
        ),
    ]
    candidate_name: Annotated[
        str,
        Field(
            min_length=1,
            max_length=200,
            description="Nom complet du candidat.",
            examples=["Alice Dupont"],
        ),
    ]
    score_global: Annotated[
        float,
        Field(
            ge=0.0,
            le=100.0,
            description="Score global du candidat issu du module de scoring (0–100).",
            examples=[85.0],
        ),
    ]
    experience_level: Annotated[
        ExperienceLevel,
        Field(
            description="Niveau d'expérience déclaré du candidat : junior | mid | senior | lead.",
            examples=["junior"],
        ),
    ]
    city: Annotated[
        str,
        Field(
            min_length=1,
            max_length=100,
            description="Ville de résidence principale du candidat.",
            examples=["Paris"],
        ),
    ]
    job_title: Annotated[
        str,
        Field(
            min_length=1,
            max_length=150,
            description="Poste actuel ou visé par le candidat.",
            examples=["Data Engineer"],
        ),
    ]
    remote_possible: Annotated[
        bool,
        Field(
            description="True si le candidat accepte le travail à distance.",
            examples=[True],
        ),
    ]
    job_criteria: Annotated[
        JobCriteria,
        Field(description="Critères du poste pour lequel le candidat est shortlisté."),
    ]
    recruiter_calendar: Annotated[
        RecruiterCalendar,
        Field(description="Disponibilités du recruteur assigné à ce candidat."),
    ]


# ── Requête principale ─────────────────────────────────────────────────────────


class PlanInterviewRequest(BaseModel):
    """Requête de planification d'entretiens envoyée par Odoo.

    Ce modèle est le point d'entrée unique du microservice. Il encapsule
    les identifiants des candidats à planifier, le recruteur assigné et
    l'identifiant de la session.

    Example:
        >>> request = PlanInterviewRequest(
        ...     session_id="SESSION-001",
        ...     candidate_ids=["cand-95", "cand-72", "cand-45"],
        ...     recruiter_id="rec-001"
        ... )
    """

    model_config = ConfigDict(frozen=True)

    session_id: Annotated[
        str,
        Field(
            min_length=1,
            description="Identifiant unique de la session de planification.",
            examples=["SESSION-001"],
        ),
    ]
    candidate_ids: Annotated[
        list[str],
        Field(
            min_length=1,
            description="Liste non vide des identifiants des candidats à planifier.",
            examples=[["cand-95", "cand-72", "cand-45"]],
        ),
    ]
    recruiter_id: Annotated[
        str,
        Field(
            min_length=1,
            description="Identifiant unique du recruteur en charge des entretiens.",
            examples=["rec-001"],
        ),
    ]

    @model_validator(mode="after")
    def validate_unique_candidate_ids(self) -> "PlanInterviewRequest":
        """Vérifie que tous les candidate_ids sont uniques.

        Returns:
            L'instance validée.

        Raises:
            ValueError: Si des doublons d'identifiants de candidats sont détectés.
        """
        if len(self.candidate_ids) != len(set(self.candidate_ids)):
            raise ValueError("Des identifiants de candidats en doublon ont été détectés.")
        return self


# ── Exemple Swagger complet ────────────────────────────────────────────────────

PLAN_INTERVIEW_REQUEST_EXAMPLE: dict = {
    "session_id": "SESSION-001",
    "candidate_ids": [
        "cand-95",
        "cand-72",
        "cand-45"
    ],
    "recruiter_id": "rec-001"
}
