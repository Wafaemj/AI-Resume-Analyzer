"""
Repository de stockage des entretiens créés — M3.3.

Ce module définit :
- ``InterviewRecord`` : entité de domaine représentant un entretien persisté.
- ``AbstractInterviewRepository`` : interface abstraite (SOLID — Dependency Inversion).
- ``InMemoryInterviewRepository`` : implémentation thread-safe en mémoire.

Le repository est conçu pour être instancié **une seule fois** (singleton) et
partagé entre ``InterviewCreationService`` (écriture) et les futurs services
de gestion (lecture / modification).

Architecture:
    InterviewCreationService → AbstractInterviewRepository
                               └── InMemoryInterviewRepository (dict + Lock)
                               └── PostgresInterviewRepository (future)

Les champs sont alignés avec le modèle SQLAlchemy ``InterviewRecord`` de
``app/db/models.py`` pour permettre une migration triviale vers PostgreSQL.
"""

from __future__ import annotations

import abc
import threading
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.create_interview_request import (
    CandidateCreate,
    JobCreate,
    RecruiterCreate,
    GuideCreate,
)
from app.schemas.create_interview_response import (
    InterviewStatus,
    MeetingInfo,
    RecordingInfo,
)


# ── Entité de domaine ──────────────────────────────────────────────────────────


class InterviewRecord(BaseModel):
    """Entité représentant un entretien officiel enregistré.

    Les champs sont alignés avec le modèle SQL ``InterviewRecord`` pour
    faciliter la migration future vers PostgreSQL.

    Attributes:
        interview_id: Identifiant unique généré (format INT-YYYY-NNNNNN).
        candidate: Informations du candidat associé à l'entretien.
        job: Informations du poste lié (obligatoire).
        recruiter: Informations du recruteur responsable de l'entretien.
        interview_format: Format de l'entretien (video, phone, in_person).
        provider: Fournisseur de la réunion (google_meet, zoom, teams, twilio, none).
        meeting: Détails de la réunion (lien, lieu, numéro, horaire).
        recording: Informations d'enregistrement et consentement.
        guide: Référence au guide d'entretien associé.
        status: Statut courant de l'entretien (planned par défaut).
        created_at: Horodatage UTC de création de l'entretien.
        updated_at: Horodatage UTC de la dernière modification.
        version: Version du schéma de l'entité.
    """

    interview_id: str = Field(
        description="Identifiant unique de l'entretien (format INT-YYYY-NNNNNN).",
        examples=["INT-2026-000001"],
    )
    candidate: CandidateCreate = Field(
        description="Informations du candidat associé à l'entretien.",
    )
    job: JobCreate = Field(
        description="Informations du poste lié à l'entretien.",
    )
    recruiter: RecruiterCreate = Field(
        description="Informations du recruteur responsable de l'entretien.",
    )
    interview_format: str = Field(
        description="Format : video, phone, in_person.",
        examples=["video"],
    )
    provider: str = Field(
        description="Fournisseur : google_meet, zoom, teams, twilio, none.",
        examples=["google_meet"],
    )
    meeting: MeetingInfo = Field(
        description="Détails de la réunion (lien, lieu, numéro, horaire).",
    )
    recording: RecordingInfo = Field(
        default_factory=RecordingInfo,
        description="Informations d'enregistrement et consentement.",
    )
    guide: GuideCreate = Field(
        description="Référence au guide d'entretien associé.",
    )
    status: InterviewStatus = Field(
        default=InterviewStatus.PLANNED,
        description="Statut courant de l'entretien.",
        examples=["planned"],
    )
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Horodatage UTC de création de l'entretien.",
    )
    updated_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Horodatage UTC de la dernière modification.",
    )
    version: str = Field(
        default="2.0",
        description="Version du schéma de l'entité.",
    )


# ── Interface abstraite ────────────────────────────────────────────────────────


class AbstractInterviewRepository(abc.ABC):
    """Interface abstraite définissant le contrat du repository d'entretiens.

    Toute implémentation concrète (mémoire, PostgreSQL, Redis…) doit respecter
    ce contrat.
    """

    @abc.abstractmethod
    def save(self, record: InterviewRecord) -> InterviewRecord:
        """Persiste un nouvel entretien dans le store.

        Args:
            record: L'entité ``InterviewRecord`` à sauvegarder.

        Returns:
            L'entité sauvegardée.

        Raises:
            ValueError: Si un entretien avec le même ``interview_id`` existe déjà.
        """

    @abc.abstractmethod
    def get_by_id(self, interview_id: str) -> InterviewRecord | None:
        """Récupère un entretien par son identifiant unique.

        Args:
            interview_id: L'identifiant unique de l'entretien.

        Returns:
            L'entité ``InterviewRecord`` correspondante, ou ``None`` si absente.
        """

    @abc.abstractmethod
    def list_all(self) -> list[InterviewRecord]:
        """Retourne tous les entretiens enregistrés.

        Returns:
            Liste de tous les ``InterviewRecord`` dans le store.
        """

    @abc.abstractmethod
    def update_status(self, interview_id: str, new_status: InterviewStatus) -> InterviewRecord | None:
        """Met à jour le statut d'un entretien.

        Args:
            interview_id: L'identifiant unique de l'entretien.
            new_status: Le nouveau statut à appliquer.

        Returns:
            L'entité mise à jour, ou ``None`` si l'entretien n'existe pas.
        """

    @abc.abstractmethod
    def count(self) -> int:
        """Retourne le nombre total d'entretiens enregistrés.

        Returns:
            Entier >= 0 représentant le nombre d'entretiens dans le store.
        """


# ── Implémentation en mémoire ──────────────────────────────────────────────────


class InMemoryInterviewRepository(AbstractInterviewRepository):
    """Implémentation thread-safe du repository d'entretiens en mémoire.

    Les données sont perdues au redémarrage du service. C'est intentionnel —
    la migration vers PostgreSQL se fera en implémentant la même interface.
    """

    def __init__(self) -> None:
        """Initialise le store avec un dict vide et un lock thread-safe."""
        self._store: dict[str, InterviewRecord] = {}
        self._lock: threading.Lock = threading.Lock()

    def save(self, record: InterviewRecord) -> InterviewRecord:
        """Sauvegarde un entretien dans le store thread-safe.

        Raises:
            ValueError: Si un entretien avec le même ``interview_id`` existe déjà.
        """
        with self._lock:
            if record.interview_id in self._store:
                raise ValueError(
                    f"Un entretien avec l'ID '{record.interview_id}' existe déjà."
                )
            self._store[record.interview_id] = record
        return record

    def get_by_id(self, interview_id: str) -> InterviewRecord | None:
        """Récupère un entretien par son identifiant."""
        with self._lock:
            return self._store.get(interview_id)

    def list_all(self) -> list[InterviewRecord]:
        """Retourne tous les entretiens enregistrés."""
        with self._lock:
            return list(self._store.values())

    def update_status(self, interview_id: str, new_status: InterviewStatus) -> InterviewRecord | None:
        """Met à jour le statut d'un entretien.

        Returns:
            L'entité mise à jour, ou None si l'entretien n'existe pas.
        """
        with self._lock:
            record = self._store.get(interview_id)
            if record is None:
                return None
            # Pydantic V2 : créer une copie avec le champ mis à jour
            updated = record.model_copy(update={
                "status": new_status,
                "updated_at": datetime.utcnow(),
            })
            self._store[interview_id] = updated
            return updated

    def count(self) -> int:
        """Retourne le nombre d'entretiens enregistrés."""
        with self._lock:
            return len(self._store)
