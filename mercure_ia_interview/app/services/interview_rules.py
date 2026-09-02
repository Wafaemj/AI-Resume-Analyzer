"""
Règles métier, Enums et constantes du planificateur d'entretiens.

Ce module centralise toutes les définitions de types énumérés et constantes
utilisées par la couche service. Il est importé en premier pour éviter les
imports circulaires avec les schemas.

Enums:
    InterviewFormat: Formats possibles pour un entretien.
    ExperienceLevel: Niveaux d'expérience / séniorité reconnus.
    InterviewStatus: Statuts de planification d'un entretien.

Constants:
    MAX_SLOTS: Nombre maximum de créneaux assignés par entretien.
    SCORE_THRESHOLD_HIGH: Seuil haut pour la règle 1 entretien.
    SCORE_THRESHOLD_MID_LOW: Borne basse de la plage intermédiaire.
    SCORE_THRESHOLD_MID_HIGH: Borne haute de la plage intermédiaire.
"""

from __future__ import annotations

from enum import Enum


# ── Enums ──────────────────────────────────────────────────────────────────────


class InterviewFormat(str, Enum):
    """Formats possibles pour la conduite d'un entretien.

    Ce format est recommandé automatiquement par le planificateur selon la
    géolocalisation du candidat et du recruteur.

    Values:
        IN_PERSON: Entretien en présentiel. Recommandé si même ville.
        VIDEO: Entretien en visioconférence. Recommandé si villes différentes.
        PHONE: Entretien téléphonique.

    Example:
        >>> fmt = InterviewFormat.VIDEO
        >>> print(fmt.value)
        'video'
    """

    IN_PERSON = "in_person"
    VIDEO = "video"
    PHONE = "phone"

    # Alias de compatibilité ascendante (planificateur Phase 1 utilise "onsite")
    ONSITE = "onsite"


class InterviewProvider(str, Enum):
    """Fournisseurs de réunion supportés par le système.

    Values:
        GOOGLE_MEET: Google Calendar + Meet intégré (implémenté).
        ZOOM: Zoom Video (stub — à intégrer).
        TEAMS: Microsoft Teams via MS Graph (stub — à intégrer).
        TWILIO: Twilio pour entretiens téléphoniques (stub — à intégrer).
        NONE: Aucun fournisseur externe (présentiel).

    Example:
        >>> p = InterviewProvider.GOOGLE_MEET
        >>> print(p.value)
        'google_meet'
    """

    GOOGLE_MEET = "google_meet"
    ZOOM = "zoom"
    TEAMS = "teams"
    TWILIO = "twilio"
    NONE = "none"


# Mapping format → providers autorisés.
# Un entretien présentiel ne peut pas utiliser Zoom, etc.
VALID_FORMAT_PROVIDERS: dict[str, list[str]] = {
    InterviewFormat.VIDEO.value: [
        InterviewProvider.GOOGLE_MEET.value,
        InterviewProvider.ZOOM.value,
        InterviewProvider.TEAMS.value,
    ],
    InterviewFormat.PHONE.value: [
        InterviewProvider.TWILIO.value,
    ],
    InterviewFormat.IN_PERSON.value: [
        InterviewProvider.NONE.value,
    ],
    # Compatibilité ascendante pour "onsite"
    InterviewFormat.ONSITE.value: [
        InterviewProvider.NONE.value,
    ],
}


class ExperienceLevel(str, Enum):
    """Niveaux d'expérience reconnus pour les candidats et les postes.

    Ces valeurs sont utilisées aussi bien dans les critères du poste que dans
    le profil du candidat pour déterminer le nombre d'entretiens recommandés.

    Values:
        JUNIOR: 0 à 2 ans d'expérience.
        MID: 2 à 5 ans d'expérience.
        SENIOR: 5 à 10 ans d'expérience.
        LEAD: Plus de 10 ans d'expérience ou rôle de management.

    Example:
        >>> level = ExperienceLevel.JUNIOR
        >>> print(level.value)
        'junior'
    """

    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"
    LEAD = "lead"


class InterviewStatus(str, Enum):
    """Statut de planification d'un entretien dans le plan retourné.

    Values:
        SCHEDULED: L'entretien a des créneaux assignés.
        PENDING: Pas assez de créneaux — nécessite une action manuelle.
        SKIPPED: Le candidat a été ignoré pour une raison explicite.

    Example:
        >>> status = InterviewStatus.SCHEDULED
        >>> print(status.value)
        'scheduled'
    """

    SCHEDULED = "scheduled"
    PENDING = "pending"
    SKIPPED = "skipped"


# ── Constantes métier ──────────────────────────────────────────────────────────

# Nombre maximum de créneaux assignés par entretien individuel.
# Phase 2 : pourra être surchargé par configuration dynamique.
MAX_SLOTS: int = 3

# Seuil au-delà duquel un candidat JUNIOR passe à 1 seul entretien.
SCORE_THRESHOLD_HIGH: float = 80.0

# Borne basse de la plage intermédiaire (2 entretiens).
SCORE_THRESHOLD_MID_LOW: float = 65.0

# Borne haute de la plage intermédiaire (2 entretiens).
SCORE_THRESHOLD_MID_HIGH: float = 80.0


# ── Règle documentée ───────────────────────────────────────────────────────────
#
#  Nombre d'entretiens recommandés
#  ───────────────────────────────
#  Condition 1 : score > 80 ET niveau == junior   → 1 entretien
#  Condition 2 : 65 <= score <= 80                → 2 entretiens
#  Condition 3 : score < 65                       → 3 entretiens
#
#  Format recommandé
#  ─────────────────
#  candidate.city != recruiter_city               → video
#  candidate.city == recruiter_city               → onsite
#  (téléphone : Phase 2 — non implémenté)
#
#  Tri des candidats
#  ─────────────────
#  Toujours du score le plus élevé au plus faible (décroissant).
#
#  Créneaux
#  ────────
#  Prendre les MAX_SLOTS (3) premiers créneaux disponibles du recruteur.
#  (Google Calendar : Phase 2 — non implémenté)
