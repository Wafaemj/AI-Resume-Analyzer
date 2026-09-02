"""
Factory pour instancier le bon fournisseur de réunion — M3.3.

Supporte :
- google_meet : intégration réelle Google Calendar + Meet (implémenté)
- zoom : stub — lève ProviderNotImplementedError
- teams : stub — lève ProviderNotImplementedError
- twilio : stub — PhoneProvider (pas d'appel Twilio réel)
- none : InPersonProvider (entretien en présentiel)
"""

import logging

from app.core.exceptions import ProviderNotImplementedError
from app.services.interview_format.base_provider import BaseMeetingProvider

logger = logging.getLogger(__name__)


class ProviderFactory:
    """Factory pour instancier le bon fournisseur de visioconférence/réunion.

    Utilise le pattern Strategy : chaque provider implémente BaseMeetingProvider.
    """

    @staticmethod
    def get_provider(provider_name: str = "none") -> BaseMeetingProvider:
        """Retourne l'instance du fournisseur demandé.

        Args:
            provider_name: Le nom du fournisseur. Valeurs supportées :
                - 'google_meet' : Google Calendar + Meet (implémenté)
                - 'zoom' : Zoom Video (non implémenté — stub)
                - 'teams' : Microsoft Teams (non implémenté — stub)
                - 'twilio' : Twilio téléphone (stub — PhoneProvider)
                - 'none' : Présentiel (InPersonProvider)

        Returns:
            Une instance de BaseMeetingProvider.

        Raises:
            ProviderNotImplementedError: Si le fournisseur n'est pas encore intégré (zoom, teams).
            ValueError: Si le fournisseur est totalement inconnu.
        """
        provider_name = provider_name.lower().strip()

        if provider_name == "google_meet":
            from app.services.interview_format.google_meet_provider import GoogleMeetProvider
            logger.info("Provider instancié : GoogleMeetProvider")
            return GoogleMeetProvider()

        elif provider_name == "none":
            from app.services.interview_format.in_person_provider import InPersonProvider
            logger.info("Provider instancié : InPersonProvider (présentiel)")
            return InPersonProvider()

        elif provider_name == "twilio":
            from app.services.interview_format.phone_provider import PhoneProvider
            logger.info("Provider instancié : PhoneProvider (stub — Twilio non connecté)")
            return PhoneProvider()

        elif provider_name == "zoom":
            logger.warning("Provider Zoom demandé mais non implémenté.")
            raise ProviderNotImplementedError(provider="zoom")

        elif provider_name == "teams":
            logger.warning("Provider Teams demandé mais non implémenté.")
            raise ProviderNotImplementedError(provider="teams")

        else:
            raise ValueError(
                f"Fournisseur '{provider_name}' inconnu. "
                "Valeurs acceptées : google_meet, zoom, teams, twilio, none."
            )
