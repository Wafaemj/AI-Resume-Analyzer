"""
Repository de stockage des analyses d'entretiens — M3.4.

Ce module définit l'interface abstraite et l'implémentation en mémoire pour
stocker les résultats de l'analyse IA (transcription + scoring LLM).
"""

import abc
import threading
from typing import List

from app.schemas.interview_analysis import InterviewAnalysisRecord


class AbstractAnalysisRepository(abc.ABC):
    """Interface abstraite pour la persistance des analyses d'entretiens."""

    @abc.abstractmethod
    def save(self, record: InterviewAnalysisRecord) -> InterviewAnalysisRecord:
        """Persiste une nouvelle analyse dans le store.

        Args:
            record: L'enregistrement de l'analyse.

        Returns:
            L'enregistrement sauvegardé.
        """
        pass

    @abc.abstractmethod
    def get_by_interview_id(self, interview_id: str) -> InterviewAnalysisRecord | None:
        """Récupère l'analyse associée à un entretien.

        Args:
            interview_id: L'identifiant de l'entretien.

        Returns:
            L'analyse, ou None si elle n'existe pas.
        """
        pass

    @abc.abstractmethod
    def list_all(self) -> List[InterviewAnalysisRecord]:
        """Retourne toutes les analyses sauvegardées."""
        pass


class InMemoryAnalysisRepository(AbstractAnalysisRepository):
    """Implémentation thread-safe en mémoire du repository d'analyses."""

    def __init__(self):
        self._store: dict[str, InterviewAnalysisRecord] = {}
        self._lock: threading.Lock = threading.Lock()

    def save(self, record: InterviewAnalysisRecord) -> InterviewAnalysisRecord:
        """Sauvegarde une analyse (écrase si elle existe déjà pour cet entretien)."""
        with self._lock:
            self._store[record.interview_id] = record
        return record

    def get_by_interview_id(self, interview_id: str) -> InterviewAnalysisRecord | None:
        """Récupère l'analyse d'un entretien."""
        with self._lock:
            return self._store.get(interview_id)

    def list_all(self) -> List[InterviewAnalysisRecord]:
        """Liste toutes les analyses."""
        with self._lock:
            return list(self._store.values())
