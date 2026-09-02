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
        import datetime
        now = datetime.datetime.now()
        
        # Générer des dates futures dynamiques pour éviter l'erreur de validation Pydantic "date dans le passé"
        d1 = (now + datetime.timedelta(days=1)).strftime("%Y-%m-%dT09:00:00")
        d2 = (now + datetime.timedelta(days=2)).strftime("%Y-%m-%dT14:00:00")
        d3 = (now + datetime.timedelta(days=3)).strftime("%Y-%m-%dT10:00:00")
        d4 = (now + datetime.timedelta(days=4)).strftime("%Y-%m-%dT09:00:00")
        d5 = (now + datetime.timedelta(days=4)).strftime("%Y-%m-%dT14:00:00")
        d6 = (now + datetime.timedelta(days=5)).strftime("%Y-%m-%dT10:00:00")

        # Base de données simulée des recruteurs
        self._recruiters_db = {
            "rec-001": {
                "recruiter_city": "Casablanca",
                "available_slots": [d1, d2, d3, d4, d5, d6],
            }
        }

    def get_recruiter(self, recruiter_id: str) -> dict[str, Any]:
        """Récupère le recruteur en mémoire ou lève une exception."""
        if recruiter_id not in self._recruiters_db:
            raise ValueError(f"Recruteur {recruiter_id} introuvable dans la base de données.")
        return self._recruiters_db[recruiter_id]
