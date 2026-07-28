"""
Repository d'accès aux données des recruteurs (Phase 1).

Ce module définit l'abstraction `AbstractRecruiterRepository` et son implémentation
temporaire `MockRecruiterRepository`.
"""

import abc
from typing import Dict, Any


class AbstractRecruiterRepository(abc.ABC):
    """Interface abstraite pour l'accès aux données des recruteurs."""

    @abc.abstractmethod
    def get_recruiter(self, recruiter_id: str) -> dict[str, Any]:
        """Récupère les informations du recruteur (ville, agenda).

        Args:
            recruiter_id: L'identifiant unique du recruteur.

        Returns:
            Un dictionnaire contenant les données du recruteur.
        """
        pass


class MockRecruiterRepository(AbstractRecruiterRepository):
    """Implémentation en mémoire du RecruiterRepository.

    Simule une base de données contenant les agendas des recruteurs.
    À remplacer plus tard par une implémentation Odoo.
    """

    def __init__(self):
        # Base de données simulée des recruteurs
        self._recruiters_db = {
            "rec-001": {
                "recruiter_city": "Casablanca",
                "available_slots": [
                    "2026-08-01T09:00:00",
                    "2026-08-02T14:00:00",
                    "2026-08-03T10:00:00",
                    "2026-08-04T09:00:00",
                    "2026-08-04T14:00:00",
                    "2026-08-05T10:00:00",
                ],
            }
        }

    def get_recruiter(self, recruiter_id: str) -> dict[str, Any]:
        """Récupère le recruteur en mémoire ou lève une exception."""
        if recruiter_id not in self._recruiters_db:
            raise ValueError(f"Recruteur {recruiter_id} introuvable dans la base de données.")
        return self._recruiters_db[recruiter_id]
