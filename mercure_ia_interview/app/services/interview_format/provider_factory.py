from app.services.interview_format.base_provider import BaseMeetingProvider
from app.services.interview_format.google_meet_provider import GoogleMeetProvider

class ProviderFactory:
    """Factory pour instancier le bon fournisseur de visioconférence."""

    @staticmethod
    def get_provider(provider_name: str = "google_meet") -> BaseMeetingProvider:
        """Retourne l'instance du fournisseur demandé.
        
        Args:
            provider_name: Le nom du fournisseur ('google_meet', 'zoom', 'teams', 'twilio').

        Returns:
            Une instance de BaseMeetingProvider.
            
        Raises:
            ValueError: Si le fournisseur est inconnu ou non supporté.
        """
        if provider_name == "google_meet":
            return GoogleMeetProvider()
        else:
            raise ValueError(f"Provider non supporté : {provider_name}")
