"""
Repository de stockage des entretiens créés — Phase 2.

Ce module définit :
- ``InterviewRecord`` : entité de domaine représentant un entretien persisté.
- ``AbstractInterviewRepository`` : interface abstraite (SOLID — Dependency Inversion).
- ``InMemoryInterviewRepository`` : implémentation thread-safe en mémoire.

Le repository est conçu pour être instancié **une seule fois** (singleton) et
partagé entre ``InterviewCreationService`` (écriture) et les futurs services
de gestion de Phase 3 (lecture / modification).

Architecture:
    InterviewCreationService → AbstractInterviewRepository
                               └── InMemoryInterviewRepository (dict + Lock)

Phase 3 (non implémenté ici):
    InterviewManagementService → AbstractInterviewRepository (même singleton)
"""

from __future__ import annotations

import abc
import threading
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.create_interview_request import CandidateCreate, RecruiterCreate, GuideCreate
from app.schemas.create_interview_response import InterviewStatus, MeetingInfo


# ── Entité de domaine ──────────────────────────────────────────────────────────


class InterviewRecord(BaseModel):
    """Entité représentant un entretien officiel enregistré en mémoire.

    Cette entité est créée par ``InterviewCreationService`` immédiatement après
    la génération de l'entretien et stockée dans ``AbstractInterviewRepository``.
    Elle est distincte de ``CreateInterviewResponse`` (DTO HTTP) : elle porte
    les métadonnées de persistance (``created_at``, ``updated_at``) nécessaires
    à la Phase 3.

    Attributes:
        interview_id: Identifiant unique généré (format INT-YYYY-NNNNNN).
        candidate: Informations du candidat associé à l'entretien.
        recruiter: Informations du recruteur responsable de l'entretien.
        meeting: Détails de la réunion (lien, code, type, horaire).
        guide: Référence au guide d'entretien associé.
        status: Statut courant de l'entretien (scheduled par défaut).
        created_at: Horodatage UTC de création de l'entretien.
        updated_at: Horodatage UTC de la dernière modification.
        version: Version du schéma de l'entité.

    Example:
        >>> record = InterviewRecord(
        ...     interview_id="INT-2026-000001",
        ...     candidate=CandidateCreate(...),
        ...     recruiter=RecruiterCreate(...),
        ...     meeting=MeetingInfo(...),
        ...     guide=GuideCreate(...),
        ... )
    """

    interview_id: str = Field(
        description="Identifiant unique de l'entretien (format INT-YYYY-NNNNNN).",
        examples=["INT-2026-000001"],
    )
    candidate: CandidateCreate = Field(
        description="Informations du candidat associé à l'entretien.",
    )
    recruiter: RecruiterCreate = Field(
        description="Informations du recruteur responsable de l'entretien.",
    )
    meeting: MeetingInfo = Field(
        description="Détails de la réunion (lien, code, type, horaire).",
    )
    guide: GuideCreate = Field(
        description="Référence au guide d'entretien associé.",
    )
    status: InterviewStatus = Field(
        default=InterviewStatus.SCHEDULED,
        description="Statut courant de l'entretien.",
        examples=["scheduled"],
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
        default="1.0",
        description="Version du schéma de l'entité.",
    )


# ── Interface abstraite ────────────────────────────────────────────────────────


class AbstractInterviewRepository(abc.ABC):
    """Interface abstraite définissant le contrat du repository d'entretiens.

    Toute implémentation concrète (mémoire, PostgreSQL, Redis…) doit respecter
    ce contrat. Cela permet d'inverser la dépendance : les services dépendent
    de cette abstraction, jamais de l'implémentation concrète.

    Phase 3 étend ce contrat avec des méthodes ``get_by_id``, ``list_all``
    et ``update`` sans modifier les services existants.
    """

    @abc.abstractmethod
    def save(self, record: InterviewRecord) -> InterviewRecord:
        """Persiste un nouvel entretien dans le store.

        Args:
            record: L'entité ``InterviewRecord`` à sauvegarder.

        Returns:
            L'entité sauvegardée (identique à l'entrée pour la Phase 2).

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
    def count(self) -> int:
        """Retourne le nombre total d'entretiens enregistrés.

        Returns:
            Entier >= 0 représentant le nombre d'entretiens dans le store.
        """


# ── Implémentation en mémoire ──────────────────────────────────────────────────


class InMemoryInterviewRepository(AbstractInterviewRepository):
    """Implémentation thread-safe du repository d'entretiens en mémoire.

    Stocke les entretiens dans un dictionnaire Python ``dict[str, InterviewRecord]``
    protégé par un ``threading.Lock`` pour la sécurité en contexte multi-thread
    (notamment avec les workers uvicorn).

    Note:
        Les données sont perdues au redémarrage du service. C'est intentionnel
        pour la Phase 2 — la Phase 3 pourra remplacer cette implémentation par
        une version PostgreSQL sans modifier les services.

    Example:
        >>> repo = InMemoryInterviewRepository()
        >>> repo.save(record)
        >>> found = repo.get_by_id("INT-2026-000001")
        >>> assert found is not None
    """

    def __init__(self) -> None:
        """Initialise le store avec un dict vide et un lock thread-safe."""
        self._store: dict[str, InterviewRecord] = {}
        self._lock: threading.Lock = threading.Lock()

    def save(self, record: InterviewRecord) -> InterviewRecord:
        """Sauvegarde un entretien dans le store thread-safe.

        Args:
            record: L'entité ``InterviewRecord`` à persister.

        Returns:
            L'entité persistée.

        Raises:
            ValueError: Si un entretien avec le même ``interview_id`` existe déjà.

        Example:
            >>> repo.save(record)
            InterviewRecord(interview_id='INT-2026-000001', ...)
        """
        with self._lock:
            if record.interview_id in self._store:
                raise ValueError(
                    f"Un entretien avec l'ID '{record.interview_id}' existe déjà."
                )
            self._store[record.interview_id] = record
        return record

    def get_by_id(self, interview_id: str) -> InterviewRecord | None:
        """Récupère un entretien par son identifiant.

        Args:
            interview_id: L'identifiant unique de l'entretien.

        Returns:
            L'entité ``InterviewRecord`` ou ``None`` si absente.

        Example:
            >>> record = repo.get_by_id("INT-2026-000001")
            >>> assert record is not None
        """
        with self._lock:
            return self._store.get(interview_id)

    def count(self) -> int:
        """Retourne le nombre d'entretiens enregistrés.

        Returns:
            Nombre total d'entretiens dans le store.

        Example:
            >>> assert repo.count() == 0
            >>> repo.save(record)
            >>> assert repo.count() == 1
        """
        with self._lock:
            return len(self._store)
