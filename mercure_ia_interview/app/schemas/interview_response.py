"""
Schémas Pydantic V2 pour la réponse de planification d'entretiens.

Ce module définit l'ensemble des modèles de sortie retournés par l'endpoint
``POST /v1/plan-interviews``. Les modèles sont conçus pour être directement
consommés par Odoo et exposent un Swagger complet avec des exemples.

Models:
    InterviewSlot: Un créneau d'entretien assigné.
    InterviewPlan: Plan d'entretien complet pour un candidat donné.
    PlanningMeta: Métadonnées globales de la session de planification.
    PlanInterviewResponse: Réponse complète retournée par le service.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.services.interview_rules import ExperienceLevel, InterviewFormat, InterviewStatus


# ── Sous-modèles ───────────────────────────────────────────────────────────────


class InterviewSlot(BaseModel):
    """Représentation d'un créneau d'entretien assigné.

    Attributes:
        slot_index: Numéro d'ordre du créneau dans la séquence (1-indexé).
        scheduled_at: Date et heure du créneau au format ISO 8601.
        duration_minutes: Durée prévue de l'entretien en minutes.
            Phase 1 : valeur fixe à 60 min. Extensible en Phase 2.

    Example:
        >>> slot = InterviewSlot(
        ...     slot_index=1,
        ...     scheduled_at=datetime(2026, 8, 1, 9, 0),
        ...     duration_minutes=60,
        ... )
    """

    model_config = ConfigDict(frozen=True)

    slot_index: int = Field(
        ge=1,
        description="Numéro d'ordre du créneau (1-indexé).",
        examples=[1],
    )
    scheduled_at: datetime = Field(
        description="Date et heure du créneau au format ISO 8601.",
        examples=["2026-08-01T09:00:00"],
    )
    duration_minutes: int = Field(
        default=60,
        ge=15,
        le=480,
        description=(
            "Durée prévue de l'entretien en minutes. "
            "Phase 1 : valeur fixe de 60 min. Extensible en Phase 2."
        ),
        examples=[60],
    )


class InterviewPlan(BaseModel):
    """Plan d'entretien complet pour un candidat donné.

    Attributes:
        candidate_id: Identifiant unique Odoo du candidat.
        candidate_name: Nom complet du candidat.
        score_global: Score global du candidat (0–100).
        experience_level: Niveau d'expérience du candidat.
        rank: Position du candidat dans le classement (1 = meilleur score).
        recommended_format: Format d'entretien recommandé par le planificateur.
        interview_count: Nombre d'entretiens recommandés selon les règles métier.
        assigned_slots: Liste des créneaux assignés (max MAX_SLOTS).
        status: Statut de planification (scheduled | pending_slots | skipped).
        planning_notes: Notes explicatives générées par le planificateur.

    Example:
        >>> plan = InterviewPlan(
        ...     candidate_id="CAND-001",
        ...     candidate_name="Alice Dupont",
        ...     score_global=85.0,
        ...     experience_level=ExperienceLevel.JUNIOR,
        ...     rank=1,
        ...     recommended_format=InterviewFormat.VIDEO,
        ...     interview_count=1,
        ...     assigned_slots=[
        ...         InterviewSlot(slot_index=1, scheduled_at=datetime(2026, 8, 1, 9, 0))
        ...     ],
        ...     status=InterviewStatus.SCHEDULED,
        ...     planning_notes="Score > 80 et niveau junior : 1 entretien recommandé.",
        ... )
    """

    model_config = ConfigDict(frozen=True, use_enum_values=True)

    interview_id: str = Field(
        description="Identifiant unique de l'entretien (format INT-000001 ou UUID).",
        examples=["INT-000001"],
    )
    candidate_id: str = Field(
        description="Identifiant unique Odoo du candidat.",
        examples=["CAND-001"],
    )
    candidate_name: str = Field(
        description="Nom complet du candidat.",
        examples=["Alice Dupont"],
    )
    score_global: float = Field(
        ge=0.0,
        le=100.0,
        description="Score global du candidat (0–100).",
        examples=[85.0],
    )
    experience_level: ExperienceLevel = Field(
        description="Niveau d'expérience du candidat.",
        examples=["junior"],
    )
    rank: int = Field(
        ge=1,
        description=(
            "Position du candidat dans le classement trié par score décroissant. "
            "1 = meilleur score."
        ),
        examples=[1],
    )
    recommended_format: InterviewFormat = Field(
        description=(
            "Format d'entretien recommandé par le planificateur. "
            "Basé sur la comparaison des villes candidat / recruteur."
        ),
        examples=["video"],
    )
    interview_count: int = Field(
        ge=1,
        le=5,
        description="Nombre d'entretiens recommandés selon les règles métier.",
        examples=[1],
    )
    assigned_slots: list[InterviewSlot] = Field(
        description=(
            "Liste des créneaux assignés pour ce candidat. "
            "Doit correspondre à interview_count créneaux maximum."
        ),
        examples=[
            [
                {"slot_index": 1, "scheduled_at": "2026-08-01T09:00:00", "duration_minutes": 60}
            ]
        ],
    )
    status: InterviewStatus = Field(
        description=(
            "Statut de la planification : "
            "scheduled (créneaux assignés) | "
            "pending (pas assez de créneaux) | "
            "skipped (candidat ignoré)."
        ),
        examples=["scheduled"],
    )
    planning_notes: str = Field(
        description="Notes explicatives générées automatiquement par le planificateur.",
        examples=["Score > 80 et niveau junior : 1 entretien recommandé. Format : vidéo."],
    )


# ── Métadonnées globales ───────────────────────────────────────────────────────


class PlanningMeta(BaseModel):
    """Métadonnées globales de la session de planification.

    Attributes:
        session_id: Identifiant de session Odoo transmis dans la requête.
        total_candidates: Nombre total de candidats traités.
        total_scheduled: Nombre de candidats avec au moins un créneau assigné.
        total_pending: Nombre de candidats sans créneau suffisant.
        recruiter_city: Ville du recruteur utilisée pour les recommandations de format.
        planned_at: Date et heure de génération du plan (UTC).
        planner_version: Version du moteur de planification.

    Example:
        >>> meta = PlanningMeta(
        ...     session_id="SESSION-2026-07-20-001",
        ...     total_candidates=3,
        ...     total_scheduled=2,
        ...     total_pending=1,
        ...     recruiter_city="Lyon",
        ...     planned_at=datetime.utcnow(),
        ...     planner_version="1.0.0",
        ... )
    """

    model_config = ConfigDict(frozen=True)

    session_id: str | None = Field(
        default=None,
        description="Identifiant de session Odoo transmis dans la requête.",
        examples=["SESSION-2026-07-20-001"],
    )
    total_candidates: int = Field(
        ge=0,
        description="Nombre total de candidats traités dans cette session.",
        examples=[3],
    )
    total_scheduled: int = Field(
        ge=0,
        description="Nombre de candidats avec au moins un créneau assigné (status=scheduled).",
        examples=[2],
    )
    total_pending: int = Field(
        ge=0,
        description="Nombre de candidats sans créneau suffisant (status=pending_slots).",
        examples=[1],
    )
    recruiter_city: str = Field(
        description="Ville du recruteur utilisée pour les recommandations de format.",
        examples=["Lyon"],
    )
    planned_at: datetime = Field(
        description="Date et heure UTC de génération du plan.",
        examples=["2026-07-20T14:00:00"],
    )
    planner_version: str = Field(
        default="1.0.0",
        description="Version du moteur de planification.",
        examples=["1.0.0"],
    )


# ── Réponse principale ─────────────────────────────────────────────────────────


class PlanInterviewResponse(BaseModel):
    """Réponse complète retournée par le service de planification.

    Ce modèle est le point de sortie unique du microservice vers Odoo.
    Il encapsule la liste ordonnée des plans d'entretien et les métadonnées
    de la session.

    Attributes:
        success: True si la planification s'est déroulée sans erreur critique.
        message: Message humainement lisible résumant le résultat.
        meta: Métadonnées globales de la session de planification.
        plans: Liste ordonnée des plans d'entretien (du meilleur score au plus faible).

    Example:
        >>> response = PlanInterviewResponse(
        ...     success=True,
        ...     message="3 candidats planifiés avec succès.",
        ...     meta=PlanningMeta(...),
        ...     plans=[InterviewPlan(...)],
        ... )
    """

    model_config = ConfigDict(frozen=True)

    success: bool = Field(
        description="True si la planification s'est déroulée sans erreur critique.",
        examples=[True],
    )
    message: str = Field(
        description="Message résumant le résultat de la planification.",
        examples=["3 candidats planifiés avec succès."],
    )
    meta: PlanningMeta = Field(
        description="Métadonnées globales de la session de planification.",
    )
    plans: list[InterviewPlan] = Field(
        description=(
            "Liste ordonnée des plans d'entretien, du meilleur score au plus faible. "
            "Chaque élément correspond à un candidat de la shortlist."
        ),
    )


# ── Exemple Swagger complet ────────────────────────────────────────────────────

PLAN_INTERVIEW_RESPONSE_EXAMPLE: dict = {
    "success": True,
    "message": "3 candidats planifiés avec succès.",
    "meta": {
        "session_id": "SESSION-2026-07-20-001",
        "total_candidates": 3,
        "total_scheduled": 3,
        "total_pending": 0,
        "recruiter_city": "Lyon",
        "planned_at": "2026-07-20T14:00:00",
        "planner_version": "1.0.0",
    },
    "plans": [
        {
            "candidate_id": "CAND-001",
            "candidate_name": "Alice Dupont",
            "score_global": 85.0,
            "experience_level": "junior",
            "rank": 1,
            "recommended_format": "video",
            "interview_count": 1,
            "assigned_slots": [
                {
                    "slot_index": 1,
                    "scheduled_at": "2026-08-01T09:00:00",
                    "duration_minutes": 60,
                }
            ],
            "status": "scheduled",
            "planning_notes": (
                "Score 85.0 > 80 et niveau junior : 1 entretien recommandé. "
                "Format : vidéo (Paris ≠ Lyon)."
            ),
        },
        {
            "candidate_id": "CAND-002",
            "candidate_name": "Bruno Martin",
            "score_global": 72.0,
            "experience_level": "mid",
            "rank": 2,
            "recommended_format": "onsite",
            "interview_count": 2,
            "assigned_slots": [
                {
                    "slot_index": 1,
                    "scheduled_at": "2026-08-01T10:00:00",
                    "duration_minutes": 60,
                },
                {
                    "slot_index": 2,
                    "scheduled_at": "2026-08-02T09:00:00",
                    "duration_minutes": 60,
                },
                {
                    "slot_index": 3,
                    "scheduled_at": "2026-08-04T14:00:00",
                    "duration_minutes": 60,
                },
            ],
            "status": "scheduled",
            "planning_notes": (
                "Score 72.0 entre 65 et 80 : 2 entretiens recommandés. "
                "Format : présentiel (Lyon = Lyon)."
            ),
        },
        {
            "candidate_id": "CAND-003",
            "candidate_name": "Clara Lefebvre",
            "score_global": 40.0,
            "experience_level": "senior",
            "rank": 3,
            "recommended_format": "video",
            "interview_count": 3,
            "assigned_slots": [
                {
                    "slot_index": 1,
                    "scheduled_at": "2026-08-01T11:00:00",
                    "duration_minutes": 60,
                },
                {
                    "slot_index": 2,
                    "scheduled_at": "2026-08-03T09:00:00",
                    "duration_minutes": 60,
                },
                {
                    "slot_index": 3,
                    "scheduled_at": "2026-08-06T14:00:00",
                    "duration_minutes": 60,
                },
            ],
            "status": "scheduled",
            "planning_notes": (
                "Score 40.0 < 65 : 3 entretiens recommandés. "
                "Format : vidéo (Marseille ≠ Lyon)."
            ),
        },
    ],
}
