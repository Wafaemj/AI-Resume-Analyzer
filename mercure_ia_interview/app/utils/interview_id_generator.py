import threading

class InterviewIdGenerator:
    """
    Utilitaire pour générer des IDs d'entretien uniques.
    Exemple de format généré : INT-2026-000001
    """
    _counter = 0
    _lock = threading.Lock()

    @classmethod
    def generate_id(cls, year: int = 2026) -> str:
        """
        Génère un identifiant unique thread-safe.
        Note: Dans un vrai système de production, on utiliserait une séquence en base de données ou un UUID court.
        """
        with cls._lock:
            cls._counter += 1
            # Format avec 6 chiffres, ex: 000001
            return f"INT-{year}-{cls._counter:06d}"
