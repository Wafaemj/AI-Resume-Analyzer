"""
Service de planification intelligente des entretiens — Phase 1.

Ce module contient la classe ``InterviewPlanner`` qui encapsule toute la
logique métier de planification. Aucune logique métier n'est présente dans
les routes API.

Architecture:
    Route → InterviewPlanner.build_plan() → PlanInterviewResponse

Méthodes publiques:
    build_plan(): Point d'entrée principal — construit le plan complet.

Méthodes privées (appelées par build_plan):
    sort_candidates(): Trie les candidats par score décroissant.
    determine_interview_count(): Calcule le nombre d'entretiens recommandés.
    recommend_format(): Recommande le format (onsite / video).
    assign_slots(): Assigne les créneaux disponibles.

Phase 2 (non implémenté ici):
    - Intégration Google Calendar / Outlook / Zoom
    - Analyse IA des entretiens (Whisper + LLM)
    - Notifications Twilio
    - Analytics avancés

Example:
    >>> from app.services.planner import InterviewPlanner
    >>> planner = InterviewPlanner(settings=get_settings())
    >>> response = planner.build_plan(request)
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from app.core.config import Settings, get_settings
from app.core.exceptions import NoAvailableSlotsError, PlanningError, ShortlistEmptyError
from app.schemas.interview_response import (
    InterviewPlan,
    InterviewSlot,
    PlanInterviewResponse,
    PlanningMeta,
)
from app.services.interview_rules import (
    MAX_SLOTS,
    SCORE_THRESHOLD_HIGH,
    SCORE_THRESHOLD_MID_HIGH,
    SCORE_THRESHOLD_MID_LOW,
    ExperienceLevel,
    InterviewFormat,
    InterviewStatus,
)

from app.schemas.interview_request import CandidateShortlist, JobCriteria, RecruiterCalendar

if TYPE_CHECKING:
    from app.schemas.interview_request import PlanInterviewRequest
    from app.repositories.scoring_repository import AbstractScoringRepository
    from app.repositories.recruiter_repository import AbstractRecruiterRepository

logger = logging.getLogger(__name__)


class InterviewPlanner:
    """Planificateur intelligent d'entretiens — Phase 1.

    Cette classe encapsule toute la logique métier de planification des
    entretiens à partir d'une shortlist de candidats fournie par Odoo.

    Elle est instanciée par les routes FastAPI via injection de dépendances.
    Toutes les règles métier sont documentées dans ``interview_rules.py``.

    Attributes:
        settings: Configuration de l'application injectée à la construction.
        _max_slots: Nombre maximum de créneaux par entretien (depuis settings).
        _score_high: Seuil haut pour la règle des 1 entretien (depuis settings).
        _score_mid_low: Borne basse de la plage intermédiaire (depuis settings).
        _score_mid_high: Borne haute de la plage intermédiaire (depuis settings).

    Example:
        >>> planner = InterviewPlanner()
        >>> response = planner.build_plan(request)
    """

    def __init__(
        self,
        scoring_repository: "AbstractScoringRepository",
        recruiter_repository: "AbstractRecruiterRepository",
        settings: Settings | None = None,
    ) -> None:
        """Initialise le planificateur avec la configuration applicative.

        Args:
            scoring_repository: Le repository permettant d'accéder aux données de scoring.
            recruiter_repository: Le repository pour accéder aux données des recruteurs.
            settings: Instance de Settings. Si None, utilise ``get_settings()``
                (singleton). L'injection explicite facilite les tests unitaires.
        """
        self.scoring_repository = scoring_repository
        self.recruiter_repository = recruiter_repository
        self.settings: Settings = settings or get_settings()
        self._max_slots: int = self.settings.max_slots
        self._score_high: float = self.settings.score_threshold_high
        self._score_mid_low: float = self.settings.score_threshold_mid_low
        self._score_mid_high: float = self.settings.score_threshold_mid_high

        logger.info(
            "InterviewPlanner initialisé — max_slots=%d, score_high=%.1f, "
            "score_mid=[%.1f, %.1f]",
            self._max_slots,
            self._score_high,
            self._score_mid_low,
            self._score_mid_high,
        )

    # ── Méthodes publiques ─────────────────────────────────────────────────────

    def build_plan(self, request: "PlanInterviewRequest") -> PlanInterviewResponse:
        """Construit le plan de planification complet pour tous les candidats.

        C'est le point d'entrée principal appelé par la route. Il orchestre
        l'ensemble des étapes de planification dans l'ordre correct.

        Steps:
            1. Valide que la shortlist n'est pas vide.
            2. Trie les candidats par score décroissant.
            3. Pour chaque candidat :
               a. Détermine le nombre d'entretiens recommandés.
               b. Recommande le format (onsite / video).
               c. Assigne les créneaux disponibles.
               d. Construit l'objet ``InterviewPlan``.
            4. Construit les métadonnées globales.
            5. Retourne la ``PlanInterviewResponse`` complète.

        Args:
            request: Requête de planification contenant la shortlist et la
                ville du recruteur.

        Returns:
            ``PlanInterviewResponse`` contenant tous les plans d'entretien
            triés par rang (meilleur score en premier).

        Raises:
            ShortlistEmptyError: Si la shortlist est vide (ne devrait pas arriver
                car Pydantic la valide, mais défense en profondeur).
            PlanningError: Si une erreur inattendue survient durant la planification.
        """
        logger.info(
            "Début de planification — session_id=%s, nb_candidats=%d, recruiter_id=%s",
            request.session_id,
            len(request.candidate_ids),
            request.recruiter_id,
        )

        # 1. Récupération des données du recruteur
        try:
            recruiter_data = self.recruiter_repository.get_recruiter(request.recruiter_id)
            recruiter_city = recruiter_data["recruiter_city"]
            recruiter_calendar = RecruiterCalendar(
                available_slots=recruiter_data["available_slots"]
            )
        except Exception as e:
            logger.error("Erreur lors de la récupération du recruteur: %s", e)
            raise PlanningError(f"Erreur recruteur: {e}") from e

        # 2. Récupération et reconstitution des candidats
        shortlist: list[CandidateShortlist] = []
        for cid in request.candidate_ids:
            try:
                cand_data = self.scoring_repository.get_candidate(cid)
                candidate = CandidateShortlist(
                    candidate_id=cid,
                    candidate_name=cand_data["candidate_name"],
                    score_global=cand_data["score_global"],
                    experience_level=cand_data["experience_level"],
                    city=cand_data["city"],
                    job_title=cand_data["job_title"],
                    remote_possible=cand_data["remote_possible"],
                    job_criteria=JobCriteria(**cand_data["job_criteria"]),
                    recruiter_calendar=recruiter_calendar,
                )
                shortlist.append(candidate)
            except Exception as e:
                logger.error("Erreur récupération candidat %s: %s", cid, e)
                raise PlanningError(f"Candidat {cid} introuvable ou erreur: {e}") from e

        if not shortlist:
            logger.error("La shortlist finale est vide.")
            raise ShortlistEmptyError()

        try:
            sorted_candidates = self.sort_candidates(shortlist)
            plans: list[InterviewPlan] = []

            for rank, candidate in enumerate(sorted_candidates, start=1):
                logger.debug(
                    "Traitement du candidat rank=%d id=%s score=%.1f",
                    rank,
                    candidate.candidate_id,
                    candidate.score_global,
                )

                interview_count = self.determine_interview_count(candidate)
                recommended_format = self.recommend_format(
                    candidate=candidate,
                    recruiter_city=recruiter_city,
                )
                assigned_slots, status, notes = self.assign_slots(
                    candidate=candidate,
                    interview_count=interview_count,
                    recommended_format=recommended_format,
                    rank=rank,
                )

                plan = InterviewPlan(
                    interview_id=f"INT-{rank:06d}",
                    candidate_id=candidate.candidate_id,
                    candidate_name=candidate.candidate_name,
                    score_global=candidate.score_global,
                    experience_level=ExperienceLevel(candidate.experience_level),
                    rank=rank,
                    recommended_format=recommended_format,
                    interview_count=interview_count,
                    assigned_slots=assigned_slots,
                    status=status,
                    planning_notes=notes,
                )
                plans.append(plan)
                logger.info(
                    "Plan créé — candidate_id=%s rank=%d format=%s count=%d status=%s",
                    candidate.candidate_id,
                    rank,
                    recommended_format.value,
                    interview_count,
                    status.value,
                )

            meta = self._build_meta(
                request=request,
                plans=plans,
                recruiter_city=recruiter_city,
            )

            total_scheduled = meta.total_scheduled
            total_pending = meta.total_pending
            message = self._build_summary_message(
                total=len(plans),
                scheduled=total_scheduled,
                pending=total_pending,
            )

            logger.info(
                "Planification terminée — %s", message
            )

            return PlanInterviewResponse(
                success=True,
                message=message,
                meta=meta,
                plans=plans,
            )

        except (ShortlistEmptyError, NoAvailableSlotsError):
            raise
        except Exception as exc:
            logger.exception("Erreur inattendue durant la planification : %s", exc)
            raise PlanningError(
                message="Erreur inattendue durant la planification des entretiens.",
                detail=str(exc),
            ) from exc

    # ── Méthodes métier ────────────────────────────────────────────────────────

    def sort_candidates(
        self, candidates: list["CandidateShortlist"]
    ) -> list["CandidateShortlist"]:
        """Trie les candidats par score global décroissant.

        En cas d'égalité de score, l'ordre alphabétique du ``candidate_name``
        est utilisé comme critère secondaire déterministe.

        Args:
            candidates: Liste non triée de candidats shortlistés.

        Returns:
            Nouvelle liste triée par score décroissant (le plus élevé en premier).

        Example:
            >>> sorted_list = planner.sort_candidates(shortlist)
            >>> assert sorted_list[0].score_global >= sorted_list[1].score_global
        """
        sorted_list = sorted(
            candidates,
            key=lambda c: (-c.score_global, c.candidate_name.lower()),
        )
        logger.debug(
            "Tri des candidats effectué : %s",
            [f"{c.candidate_id}({c.score_global})" for c in sorted_list],
        )
        return sorted_list

    def determine_interview_count(self, candidate: "CandidateShortlist") -> int:
        """Détermine le nombre d'entretiens recommandés selon les règles métier.

        Règles appliquées dans l'ordre de priorité :
            1. score > SCORE_THRESHOLD_HIGH (80) ET niveau == junior → 1 entretien
            2. SCORE_THRESHOLD_MID_LOW (65) <= score <= SCORE_THRESHOLD_MID_HIGH (80) → 2 entretiens
            3. Sinon (score < 65) → 3 entretiens

        Args:
            candidate: Le candidat pour lequel calculer le nombre d'entretiens.

        Returns:
            Entier entre 1 et 3 représentant le nombre d'entretiens recommandés.

        Example:
            >>> planner.determine_interview_count(candidate_score_85_junior)
            1
            >>> planner.determine_interview_count(candidate_score_72_mid)
            2
            >>> planner.determine_interview_count(candidate_score_40_senior)
            3
        """
        score = candidate.score_global
        level = ExperienceLevel(candidate.experience_level)

        # Règle 1 : score élevé + junior → 1 entretien
        if score > self._score_high and level == ExperienceLevel.JUNIOR:
            logger.debug(
                "Règle 1 appliquée — candidate_id=%s score=%.1f level=%s → 1 entretien",
                candidate.candidate_id,
                score,
                level.value,
            )
            return 1

        # Règle 2 : plage intermédiaire → 2 entretiens
        if self._score_mid_low <= score <= self._score_mid_high:
            logger.debug(
                "Règle 2 appliquée — candidate_id=%s score=%.1f → 2 entretiens",
                candidate.candidate_id,
                score,
            )
            return 2

        # Règle 3 : score faible → 3 entretiens
        logger.debug(
            "Règle 3 appliquée — candidate_id=%s score=%.1f → 3 entretiens",
            candidate.candidate_id,
            score,
        )
        return 3

    def recommend_format(self, candidate: "CandidateShortlist", recruiter_city: str) -> InterviewFormat:
        """Recommande le format d'entretien selon la géolocalisation.

        Règle appliquée :
        Si la ville du candidat (candidate.city) est différente de la ville du recruteur, alors VIDEO.
        Sinon, ONSITE.

        Args:
            candidate: Objet Candidat contenant ses informations (notamment city).
            recruiter_city: Ville du recruteur.

        Returns:
            InterviewFormat: VIDEO si villes différentes, sinon ONSITE.
            
        Examples:
            >>> planner.recommend_format(candidate_lyon, "Paris")
            <InterviewFormat.VIDEO: 'video'>
            >>> planner.recommend_format(candidate_lyon, "Lyon")
            <InterviewFormat.ONSITE: 'onsite'>
        """
        candidate_city_normalized = candidate.city.strip().lower()
        recruiter_city_normalized = recruiter_city.strip().lower()

        if candidate_city_normalized != recruiter_city_normalized:
            logger.debug(
                "Format VIDEO — candidate_id=%s candidate_city=%s recruiter_city=%s",
                candidate.candidate_id,
                candidate.city,
                recruiter_city,
            )
            return InterviewFormat.VIDEO

        logger.debug(
            "Format ONSITE — candidate_id=%s city=%s",
            candidate.candidate_id,
            candidate.city,
        )
        return InterviewFormat.ONSITE

    def assign_slots(
        self,
        candidate: "CandidateShortlist",
        interview_count: int,
        recommended_format: InterviewFormat,
        rank: int,
    ) -> tuple[list[InterviewSlot], InterviewStatus, str]:
        """Assigne les créneaux disponibles du recruteur à un candidat.

        Phase 1 : prend le nombre requis d'entretiens (interview_count)
        parmi les créneaux de la liste ``candidate.recruiter_calendar.available_slots``.
        Le nombre de créneaux assignés doit être exactement égal à ``interview_count``.

        Si le nombre de créneaux disponibles est insuffisant, retourne les créneaux
        disponibles et définit le statut sur ``PENDING``.

        Args:
            candidate: Le candidat pour lequel assigner les créneaux.
            interview_count: Nombre d'entretiens recommandés (1, 2 ou 3).
            recommended_format: Format recommandé (utilisé dans les notes).
            rank: Rang du candidat dans le classement (pour les notes).

        Returns:
            Tuple de trois éléments :
                - Liste de ``InterviewSlot`` assignés.
                - ``InterviewStatus`` du plan (scheduled | pending).
                - Chaîne de notes explicatives générées automatiquement.
        """
        available = candidate.recruiter_calendar.available_slots
        available_count = len(available)

        # Règle : assigned_slots doit contenir exactement interview_count éléments.
        # Si insuffisant, on prend le maximum disponible.
        slots_to_take = min(interview_count, available_count)

        status = InterviewStatus.SCHEDULED
        if available_count < interview_count:
            status = InterviewStatus.PENDING

        selected_slots_dt: list[datetime] = list(available[:slots_to_take])

        interview_slots: list[InterviewSlot] = [
            InterviewSlot(
                slot_index=idx,
                scheduled_at=slot_dt,
                duration_minutes=60,  # Phase 1 : durée fixe. Extensible Phase 2.
            )
            for idx, slot_dt in enumerate(selected_slots_dt, start=1)
        ]

        logger.debug(
            "Créneaux assignés — candidate_id=%s nb=%d requis=%d status=%s",
            candidate.candidate_id,
            len(interview_slots),
            interview_count,
            status.value,
        )

        notes = self._build_notes(
            candidate=candidate,
            interview_count=interview_count,
            recommended_format=recommended_format,
            rank=rank,
            slots_assigned=len(interview_slots),
            status=status,
        )

        return interview_slots, status, notes

    # ── Méthodes privées ────────────────────────────────────────────────────────

    def _build_notes(
        self,
        candidate: "CandidateShortlist",
        interview_count: int,
        recommended_format: InterviewFormat,
        rank: int,
        slots_assigned: int,
        status: InterviewStatus,
    ) -> str:
        """Génère les notes explicatives pour un plan d'entretien.

        Args:
            candidate: Le candidat concerné.
            interview_count: Nombre d'entretiens recommandés.
            recommended_format: Format recommandé.
            rank: Rang du candidat.
            slots_assigned: Nombre de créneaux effectivement assignés.
            status: Statut final du plan.

        Returns:
            Chaîne de notes human-readable destinée à Odoo.
        """
        score = candidate.score_global
        level = ExperienceLevel(candidate.experience_level)
        fmt_label = "vidéo" if recommended_format == InterviewFormat.VIDEO else "présentiel"

        # Explication de la règle appliquée
        if interview_count == 1:
            rule_note = (
                f"Score {score:.1f} > {self._score_high:.0f} et niveau {level.value} : "
                f"1 entretien recommandé."
            )
        elif interview_count == 2:
            rule_note = (
                f"Score {score:.1f} entre {self._score_mid_low:.0f} et "
                f"{self._score_mid_high:.0f} : 2 entretiens recommandés."
            )
        else:
            rule_note = (
                f"Score {score:.1f} < {self._score_mid_low:.0f} : "
                f"3 entretiens recommandés."
            )

        format_note = f"Format : {fmt_label}."

        if status == InterviewStatus.PENDING:
            slot_note = f"Seulement {slots_assigned} créneau disponible sur {interview_count} entretiens requis."
        else:
            slot_note = f"{slots_assigned} créneau(x) assigné(s) sur {interview_count} requis."

        rank_note = f"Rang dans le classement : #{rank}."

        return " | ".join([rule_note, format_note, slot_note, rank_note])

    def _build_meta(
        self,
        request: "PlanInterviewRequest",
        plans: list[InterviewPlan],
        recruiter_city: str,
    ) -> PlanningMeta:
        """Construit les métadonnées globales de la session de planification.

        Args:
            request: La requête originale.
            plans: Liste complète des plans générés.

        Returns:
            Instance de ``PlanningMeta`` avec toutes les statistiques.
        """
        total_scheduled = sum(
            1 for p in plans if p.status == InterviewStatus.SCHEDULED.value
        )
        total_pending = sum(
            1 for p in plans if p.status == InterviewStatus.PENDING.value
        )

        return PlanningMeta(
            session_id=request.session_id,
            total_candidates=len(plans),
            total_scheduled=total_scheduled,
            total_pending=total_pending,
            recruiter_city=recruiter_city,
            planned_at=datetime.now(tz=timezone.utc).replace(tzinfo=None),
            planner_version=self.settings.app_version,
        )

    @staticmethod
    def _build_summary_message(
        total: int,
        scheduled: int,
        pending: int,
    ) -> str:
        """Génère le message de résumé global retourné dans la réponse.

        Args:
            total: Nombre total de candidats traités.
            scheduled: Nombre de candidats planifiés avec succès.
            pending: Nombre de candidats en attente de créneaux.

        Returns:
            Message human-readable pour le champ ``message`` de la réponse.
        """
        if pending == 0:
            return f"{total} candidat(s) planifié(s) avec succès."
        return (
            f"{total} candidat(s) traité(s) : "
            f"{scheduled} planifié(s), "
            f"{pending} en attente de créneaux."
        )
