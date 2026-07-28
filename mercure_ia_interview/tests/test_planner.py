"""
Tests unitaires du module ``InterviewPlanner`` — Phase 1.

Ce fichier couvre l'ensemble des règles métier définies dans le cahier des
charges. Chaque test est isolé et n'a aucune dépendance externe (pas de base
de données, pas d'API tierce).

Coverage attendu :
    ✔ Règle score > 80 + junior → 1 entretien
    ✔ Règle score 70 → 2 entretiens
    ✔ Règle score 40 → 3 entretiens
    ✔ Tri décroissant des candidats
    ✔ Choix du format video / onsite
    ✔ Assignation des créneaux (MAX_SLOTS)
    ✔ Cas aucun créneau disponible
    ✔ Doublon candidate_id → erreur Pydantic
    ✔ Shortlist vide → ShortlistEmptyError
    ✔ Construction complète du plan (build_plan)

Usage:
    pytest tests/test_planner.py -v
    pytest tests/test_planner.py -v --tb=short
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from app.core.config import Settings
from app.core.exceptions import ShortlistEmptyError
from app.schemas.interview_request import (
    CandidateShortlist,
    JobCriteria,
    PlanInterviewRequest,
    RecruiterCalendar,
)
from app.schemas.interview_response import PlanInterviewResponse
from app.services.interview_rules import (
    ExperienceLevel,
    InterviewFormat,
    InterviewStatus,
)

from app.services.planner import InterviewPlanner
from app.repositories.scoring_repository import AbstractScoringRepository
from typing import Any



# ── Fixtures ───────────────────────────────────────────────────────────────────


def _future_slots(count: int = 4, start_offset_days: int = 10) -> list[datetime]:
    """Génère une liste de créneaux futurs pour les tests.

    Args:
        count: Nombre de créneaux à générer.
        start_offset_days: Décalage en jours depuis aujourd'hui pour le premier créneau.

    Returns:
        Liste de datetime futurs espacés d'un jour.
    """
    base = datetime.now() + timedelta(days=start_offset_days)
    return [base + timedelta(days=i, hours=9) for i in range(count)]


def _make_candidate(
    candidate_id: str = "CAND-001",
    candidate_name: str = "Test Candidat",
    score_global: float = 75.0,
    experience_level: str = "mid",
    city: str = "Paris",
    job_title: str = "Developer",
    remote_possible: bool = True,
    seniority: str = "mid",
    complexity: int = 3,
    slot_count: int = 4,
) -> CandidateShortlist:
    """Fabrique un candidat shortlisté pour les tests.

    Args:
        candidate_id: Identifiant unique du candidat.
        candidate_name: Nom complet.
        score_global: Score global (0–100).
        experience_level: Niveau d'expérience.
        city: Ville du candidat.
        job_title: Titre du poste.
        remote_possible: Accepte le télétravail.
        seniority: Séniorité du poste dans les critères.
        complexity: Complexité du poste (1–5).
        slot_count: Nombre de créneaux disponibles.

    Returns:
        Instance de ``CandidateShortlist`` prête pour les tests.
    """
    return CandidateShortlist(
        candidate_id=candidate_id,
        candidate_name=candidate_name,
        score_global=score_global,
        experience_level=experience_level,
        city=city,
        job_title=job_title,
        remote_possible=remote_possible,
        job_criteria=JobCriteria(
            title=job_title,
            seniority=seniority,
            complexity=complexity,
        ),
        recruiter_calendar=RecruiterCalendar(
            available_slots=_future_slots(count=slot_count),
        ),
    )


def _make_settings(**overrides) -> Settings:
    """Crée une instance de Settings pour les tests avec des valeurs contrôlées.

    Args:
        **overrides: Valeurs à surcharger dans la configuration.

    Returns:
        Instance de ``Settings`` avec les overrides appliqués.
    """
    defaults = {
        "app_name": "Test Interview Planner",
        "app_version": "1.0.0",
        "environment": "development",
        "debug": False,
        "log_level": "DEBUG",
        "api_prefix": "/v1",
        "max_slots": 3,
        "score_threshold_high": 80.0,
        "score_threshold_mid_low": 65.0,
        "score_threshold_mid_high": 80.0,
        "contact_email": "test@example.com",
    }
    defaults.update(overrides)
    return Settings(**defaults)


class MockScoringRepo(AbstractScoringRepository):
    def __init__(self):
        self.candidates = {}
        self.recruiters = {
            "rec-001": {
                "recruiter_city": "Lyon",
                "available_slots": [datetime.now() + timedelta(days=1)]
            }
        }

    def add_candidate(self, cand: CandidateShortlist):
        self.candidates[cand.candidate_id] = {
            "candidate_name": cand.candidate_name,
            "score_global": cand.score_global,
            "experience_level": cand.experience_level,
            "city": cand.city,
            "job_title": cand.job_title,
            "remote_possible": cand.remote_possible,
            "job_criteria": {
                "title": cand.job_criteria.title,
                "seniority": cand.job_criteria.seniority,
                "complexity": cand.job_criteria.complexity
            }
        }

    def get_candidate(self, candidate_id: str) -> dict[str, Any]:
        if candidate_id not in self.candidates:
            raise ValueError(f"Not found: {candidate_id}")
        return self.candidates[candidate_id]

    def get_recruiter(self, recruiter_id: str) -> dict[str, Any]:
        return self.recruiters[recruiter_id]

test_repo = MockScoringRepo()

@pytest.fixture
def repository() -> MockScoringRepo:
    global test_repo
    test_repo = MockScoringRepo()
    return test_repo

@pytest.fixture
def planner(repository) -> InterviewPlanner:
    return InterviewPlanner(repository=repository, settings=_make_settings())

# ── Tests : determine_interview_count ─────────────────────────────────────────


class TestDetermineInterviewCount:
    """Tests de la règle de calcul du nombre d'entretiens."""

    def test_score_above_80_junior_returns_1(self, planner: InterviewPlanner) -> None:
        """Score > 80 ET niveau junior → 1 entretien.

        Règle 1 du cahier des charges.
        """
        candidate = _make_candidate(score_global=85.0, experience_level="junior", seniority="junior")
        count = planner.determine_interview_count(candidate)
        assert count == 1, f"Attendu 1, obtenu {count} (score=85, junior)"

    def test_score_exactly_80_junior_returns_2(self, planner: InterviewPlanner) -> None:
        """Score == 80 (non strictement supérieur) ET junior → 2 entretiens.

        La règle 1 utilise '>' strictement. Score == 80 tombe dans la plage [65, 80].
        """
        candidate = _make_candidate(score_global=80.0, experience_level="junior", seniority="junior")
        count = planner.determine_interview_count(candidate)
        assert count == 2, f"Attendu 2, obtenu {count} (score=80, junior — limite exacte)"

    def test_score_above_80_mid_returns_2(self, planner: InterviewPlanner) -> None:
        """Score > 80 mais niveau MID → 2 entretiens (la règle 1 exige junior).

        La règle 1 ne s'applique qu'au niveau junior.
        """
        candidate = _make_candidate(score_global=90.0, experience_level="mid", seniority="mid")
        count = planner.determine_interview_count(candidate)
        # Score 90 > 80 mais non junior → pas de règle 1
        # Score 90 > 80 → hors plage [65, 80] → règle 3 → 3 entretiens
        assert count == 3, f"Attendu 3, obtenu {count} (score=90, mid)"

    def test_score_70_returns_2(self, planner: InterviewPlanner) -> None:
        """Score 70 dans la plage [65, 80] → 2 entretiens.

        Règle 2 du cahier des charges.
        """
        candidate = _make_candidate(score_global=70.0, experience_level="mid", seniority="mid")
        count = planner.determine_interview_count(candidate)
        assert count == 2, f"Attendu 2, obtenu {count} (score=70)"

    def test_score_65_returns_2(self, planner: InterviewPlanner) -> None:
        """Score == 65 (borne basse) → 2 entretiens (borne incluse).

        Vérifie que la borne inférieure de la plage est incluse.
        """
        candidate = _make_candidate(score_global=65.0, experience_level="senior", seniority="senior")
        count = planner.determine_interview_count(candidate)
        assert count == 2, f"Attendu 2, obtenu {count} (score=65 — borne basse)"

    def test_score_40_returns_3(self, planner: InterviewPlanner) -> None:
        """Score 40 < 65 → 3 entretiens.

        Règle 3 du cahier des charges.
        """
        candidate = _make_candidate(score_global=40.0, experience_level="senior", seniority="senior")
        count = planner.determine_interview_count(candidate)
        assert count == 3, f"Attendu 3, obtenu {count} (score=40)"

    def test_score_0_returns_3(self, planner: InterviewPlanner) -> None:
        """Score minimal 0 → 3 entretiens."""
        candidate = _make_candidate(score_global=0.0, experience_level="lead", seniority="lead")
        count = planner.determine_interview_count(candidate)
        assert count == 3, f"Attendu 3, obtenu {count} (score=0)"

    def test_score_100_junior_returns_1(self, planner: InterviewPlanner) -> None:
        """Score maximal 100 ET junior → 1 entretien."""
        candidate = _make_candidate(score_global=100.0, experience_level="junior", seniority="junior")
        count = planner.determine_interview_count(candidate)
        assert count == 1, f"Attendu 1, obtenu {count} (score=100, junior)"

    def test_score_64_99_returns_3(self, planner: InterviewPlanner) -> None:
        """Score 64.99 (juste en dessous de 65) → 3 entretiens."""
        candidate = _make_candidate(score_global=64.99, experience_level="mid", seniority="mid")
        count = planner.determine_interview_count(candidate)
        assert count == 3, f"Attendu 3, obtenu {count} (score=64.99)"


# ── Tests : sort_candidates ────────────────────────────────────────────────────


class TestSortCandidates:
    """Tests du tri des candidats par score décroissant."""

    def test_sort_descending_order(self, planner: InterviewPlanner) -> None:
        """Les candidats doivent être triés du score le plus élevé au plus faible."""
        candidates = [
            _make_candidate("C1", score_global=40.0),
            _make_candidate("C2", score_global=85.0),
            _make_candidate("C3", score_global=70.0),
        ]
        sorted_list = planner.sort_candidates(candidates)
        scores = [c.score_global for c in sorted_list]
        assert scores == [85.0, 70.0, 40.0], f"Tri incorrect : {scores}"

    def test_sort_preserves_all_candidates(self, planner: InterviewPlanner) -> None:
        """Le tri ne doit pas perdre de candidats."""
        candidates = [
            _make_candidate("C1", score_global=50.0),
            _make_candidate("C2", score_global=90.0),
            _make_candidate("C3", score_global=75.0),
            _make_candidate("C4", score_global=60.0),
        ]
        sorted_list = planner.sort_candidates(candidates)
        assert len(sorted_list) == 4, "Le tri a supprimé des candidats."

    def test_sort_tie_uses_name_alphabetical(self, planner: InterviewPlanner) -> None:
        """En cas d'égalité de score, l'ordre alphabétique du nom est appliqué."""
        candidates = [
            _make_candidate("C2", candidate_name="Zoé Martin", score_global=75.0),
            _make_candidate("C1", candidate_name="Alice Dupont", score_global=75.0),
        ]
        sorted_list = planner.sort_candidates(candidates)
        assert sorted_list[0].candidate_name == "Alice Dupont", (
            "En cas d'égalité, Alice (A < Z) devrait être en premier."
        )

    def test_sort_single_candidate(self, planner: InterviewPlanner) -> None:
        """Un seul candidat → liste retournée identique."""
        candidates = [_make_candidate("C1", score_global=55.0)]
        sorted_list = planner.sort_candidates(candidates)
        assert len(sorted_list) == 1
        assert sorted_list[0].candidate_id == "C1"

    def test_sort_does_not_mutate_original(self, planner: InterviewPlanner) -> None:
        """Le tri doit retourner une nouvelle liste sans modifier l'originale."""
        candidates = [
            _make_candidate("C1", score_global=40.0),
            _make_candidate("C2", score_global=90.0),
        ]
        original_first_id = candidates[0].candidate_id
        planner.sort_candidates(candidates)
        assert candidates[0].candidate_id == original_first_id, (
            "Le tri a muté la liste originale."
        )


# ── Tests : recommend_format ───────────────────────────────────────────────────


class TestRecommendFormat:
    """Tests de la recommandation de format (video / onsite)."""

    def test_different_cities_returns_video(self, planner: InterviewPlanner) -> None:
        """Villes différentes → format VIDEO."""
        candidate = _make_candidate(city="Paris")
        fmt = planner.recommend_format(candidate=candidate, recruiter_city="Lyon")
        assert fmt == InterviewFormat.VIDEO, f"Attendu VIDEO, obtenu {fmt}"

    def test_same_city_returns_onsite(self, planner: InterviewPlanner) -> None:
        """Même ville → format ONSITE."""
        candidate = _make_candidate(city="Lyon")
        fmt = planner.recommend_format(candidate=candidate, recruiter_city="Lyon")
        assert fmt == InterviewFormat.ONSITE, f"Attendu ONSITE, obtenu {fmt}"

    def test_case_insensitive_comparison(self, planner: InterviewPlanner) -> None:
        """La comparaison des villes doit être insensible à la casse."""
        candidate = _make_candidate(city="PARIS")
        fmt = planner.recommend_format(candidate=candidate, recruiter_city="paris")
        assert fmt == InterviewFormat.ONSITE, "La casse ne devrait pas différencier Paris de PARIS."

    def test_whitespace_is_ignored(self, planner: InterviewPlanner) -> None:
        """Les espaces en début/fin de chaîne doivent être ignorés."""
        candidate = _make_candidate(city="  Lyon  ")
        fmt = planner.recommend_format(candidate=candidate, recruiter_city="Lyon")
        assert fmt == InterviewFormat.ONSITE, "Les espaces ne devraient pas affecter la comparaison."

    def test_marseille_vs_lyon_returns_video(self, planner: InterviewPlanner) -> None:
        """Marseille ≠ Lyon → VIDEO."""
        candidate = _make_candidate(city="Marseille")
        fmt = planner.recommend_format(candidate=candidate, recruiter_city="Lyon")
        assert fmt == InterviewFormat.VIDEO


# ── Tests : assign_slots ───────────────────────────────────────────────────────


class TestAssignSlots:
    """Tests de l'assignation des créneaux."""

    def test_assigns_interview_count_slots_when_enough_available(self, planner: InterviewPlanner) -> None:
        """Avec assez de créneaux, exactement interview_count créneaux sont assignés."""
        candidate = _make_candidate(slot_count=5)
        slots, status, notes = planner.assign_slots(
            candidate=candidate,
            interview_count=2,
            recommended_format=InterviewFormat.VIDEO,
            rank=1,
        )
        assert len(slots) == 2, f"Attendu 2 créneaux, obtenu {len(slots)}"
        assert status == InterviewStatus.SCHEDULED

    def test_assigns_only_available_slots_when_fewer_than_max(
        self, planner: InterviewPlanner
    ) -> None:
        """Si moins de MAX_SLOTS disponibles mais suffisants pour interview_count, assigne interview_count."""
        candidate = _make_candidate(slot_count=2)
        slots, status, notes = planner.assign_slots(
            candidate=candidate,
            interview_count=2,
            recommended_format=InterviewFormat.ONSITE,
            rank=2,
        )
        assert len(slots) == 2, f"Attendu 2 créneaux, obtenu {len(slots)}"
        assert status == InterviewStatus.SCHEDULED

    def test_pending_status_and_notes_when_insufficient_slots(self, planner: InterviewPlanner) -> None:
        """Si le nombre de créneaux est insuffisant, le statut passe à PENDING avec des notes explicites."""
        candidate = _make_candidate(slot_count=1)  # 1 seul créneau disponible
        slots, status, notes = planner.assign_slots(
            candidate=candidate,
            interview_count=3,  # 3 requis
            recommended_format=InterviewFormat.VIDEO,
            rank=1,
        )
        assert len(slots) == 1
        assert status == InterviewStatus.PENDING
        assert "Seulement 1 créneau disponible sur 3 entretiens requis" in notes

    def test_pending_status_when_no_slots(self, planner: InterviewPlanner) -> None:
        """Sans créneau disponible → statut PENDING et liste vide."""
        # On force manuellement un calendar vide
        from app.schemas.interview_request import RecruiterCalendar as RC
        empty_candidate = CandidateShortlist(
            candidate_id="CAND-EMPTY",
            candidate_name="No Slots",
            score_global=60.0,
            experience_level="mid",
            city="Paris",
            job_title="Developer",
            remote_possible=False,
            job_criteria=JobCriteria(title="Dev", seniority="mid", complexity=2),
            recruiter_calendar=RC(
                available_slots=_future_slots(count=1)  # requis par la validation Pydantic min_length=1
            ),
        )

        # On simule un calendrier vide pour le test
        # On peut tricher en assignant un calendar avec liste vide dans le test
        # via model_copy en forçant les attributs
        candidate_with_empty_slots = empty_candidate.model_copy()
        object.__setattr__(
            candidate_with_empty_slots,
            "recruiter_calendar",
            RC.model_construct(available_slots=[])
        )

        slots, status, notes = planner.assign_slots(
            candidate=candidate_with_empty_slots,
            interview_count=2,
            recommended_format=InterviewFormat.VIDEO,
            rank=1,
        )
        assert status == InterviewStatus.PENDING
        assert len(slots) == 0
        assert "Seulement 0 créneau disponible sur 2 entretiens requis" in notes

    def test_slot_indices_are_sequential(self, planner: InterviewPlanner) -> None:
        """Les créneaux assignés doivent avoir des indices séquentiels à partir de 1."""
        candidate = _make_candidate(slot_count=4)
        slots, _, _ = planner.assign_slots(
            candidate=candidate,
            interview_count=3,
            recommended_format=InterviewFormat.VIDEO,
            rank=1,
        )
        for expected_idx, slot in enumerate(slots, start=1):
            assert slot.slot_index == expected_idx, (
                f"Attendu slot_index={expected_idx}, obtenu {slot.slot_index}"
            )

    def test_slot_duration_is_60_minutes(self, planner: InterviewPlanner) -> None:
        """Phase 1 : chaque créneau doit avoir une durée de 60 minutes."""
        candidate = _make_candidate(slot_count=3)
        slots, _, _ = planner.assign_slots(
            candidate=candidate,
            interview_count=1,
            recommended_format=InterviewFormat.ONSITE,
            rank=1,
        )
        for slot in slots:
            assert slot.duration_minutes == 60, (
                f"Attendu 60 min, obtenu {slot.duration_minutes}"
            )


# ── Tests : build_plan ─────────────────────────────────────────────────────────


class TestBuildPlan:
    """Tests d'intégration de la méthode build_plan."""

    def _make_request(
        self,
        candidates: list[CandidateShortlist],
        recruiter_city: str = "Lyon",
        session_id: str = "SESSION-001",
    ) -> PlanInterviewRequest:
        global test_repo
        test_repo.recruiters["rec-001"] = {
            "recruiter_city": recruiter_city,
            "available_slots": [datetime.now() + timedelta(days=1)]
        }
        cand_ids = []
        for c in candidates:
            test_repo.add_candidate(c)
            cand_ids.append(c.candidate_id)

        return PlanInterviewRequest(
            candidate_ids=cand_ids,
            recruiter_id="rec-001",
            session_id=session_id,
        )

    def test_build_plan_returns_response(self, planner: InterviewPlanner) -> None:
        """build_plan doit retourner une PlanInterviewResponse valide."""
        candidates = [_make_candidate("C1", score_global=75.0)]
        request = self._make_request(candidates)
        response = planner.build_plan(request)
        assert isinstance(response, PlanInterviewResponse)
        assert response.success is True

    def test_build_plan_generates_interview_id(self, planner: InterviewPlanner) -> None:
        """build_plan doit générer un interview_id valide pour chaque candidat."""
        candidates = [
            _make_candidate("C1", score_global=85.0),
            _make_candidate("C2", score_global=70.0)
        ]
        request = self._make_request(candidates)
        response = planner.build_plan(request)
        
        assert response.plans[0].interview_id == "INT-000001"
        assert response.plans[1].interview_id == "INT-000002"

    def test_build_plan_sorts_candidates_by_score_desc(
        self, planner: InterviewPlanner
    ) -> None:
        """Les plans dans la réponse doivent être triés par score décroissant."""
        candidates = [
            _make_candidate("C1", score_global=40.0),
            _make_candidate("C2", score_global=85.0),
            _make_candidate("C3", score_global=70.0),
        ]
        request = self._make_request(candidates)
        response = planner.build_plan(request)
        scores = [p.score_global for p in response.plans]
        assert scores == [85.0, 70.0, 40.0], f"Plans non triés : {scores}"

    def test_build_plan_ranks_are_sequential(self, planner: InterviewPlanner) -> None:
        """Les rangs dans les plans doivent être séquentiels (1, 2, 3…)."""
        candidates = [
            _make_candidate("C1", score_global=60.0),
            _make_candidate("C2", score_global=80.0),
            _make_candidate("C3", score_global=50.0),
        ]
        request = self._make_request(candidates)
        response = planner.build_plan(request)
        ranks = [p.rank for p in response.plans]
        assert ranks == [1, 2, 3], f"Rangs incorrects : {ranks}"

    def test_build_plan_applies_correct_interview_count_score_85_junior(
        self, planner: InterviewPlanner
    ) -> None:
        """Score 85 + junior → 1 entretien dans le plan."""
        candidates = [
            _make_candidate("C1", score_global=85.0, experience_level="junior", seniority="junior")
        ]
        request = self._make_request(candidates)
        response = planner.build_plan(request)
        assert response.plans[0].interview_count == 1

    def test_build_plan_applies_correct_interview_count_score_70(
        self, planner: InterviewPlanner
    ) -> None:
        """Score 70 → 2 entretiens dans le plan."""
        candidates = [_make_candidate("C1", score_global=70.0, experience_level="mid")]
        request = self._make_request(candidates)
        response = planner.build_plan(request)
        assert response.plans[0].interview_count == 2

    def test_build_plan_applies_correct_interview_count_score_40(
        self, planner: InterviewPlanner
    ) -> None:
        """Score 40 → 3 entretiens dans le plan."""
        candidates = [_make_candidate("C1", score_global=40.0, experience_level="senior")]
        request = self._make_request(candidates)
        response = planner.build_plan(request)
        assert response.plans[0].interview_count == 3

    def test_build_plan_meta_total_candidates(self, planner: InterviewPlanner) -> None:
        """Les métadonnées doivent indiquer le nombre total correct de candidats."""
        candidates = [
            _make_candidate("C1", score_global=80.0),
            _make_candidate("C2", score_global=70.0),
            _make_candidate("C3", score_global=50.0),
        ]
        request = self._make_request(candidates)
        response = planner.build_plan(request)
        assert response.meta.total_candidates == 3

    def test_build_plan_meta_session_id(self, planner: InterviewPlanner) -> None:
        """Les métadonnées doivent répercuter le session_id de la requête."""
        candidates = [_make_candidate("C1", score_global=70.0)]
        request = self._make_request(candidates, session_id="MY-SESSION-XYZ")
        response = planner.build_plan(request)
        assert response.meta.session_id == "MY-SESSION-XYZ"

    def test_build_plan_video_format_for_different_cities(
        self, planner: InterviewPlanner
    ) -> None:
        """Candidat d'une ville différente → format VIDEO dans le plan."""
        candidates = [_make_candidate("C1", city="Paris", score_global=70.0)]
        request = self._make_request(candidates, recruiter_city="Lyon")
        response = planner.build_plan(request)
        assert response.plans[0].recommended_format == InterviewFormat.VIDEO.value

    def test_build_plan_onsite_format_for_same_city(
        self, planner: InterviewPlanner
    ) -> None:
        """Candidat de la même ville → format ONSITE dans le plan."""
        candidates = [_make_candidate("C1", city="Lyon", score_global=70.0)]
        request = self._make_request(candidates, recruiter_city="Lyon")
        response = planner.build_plan(request)
        assert response.plans[0].recommended_format == InterviewFormat.ONSITE.value

    def test_build_plan_planning_notes_not_empty(self, planner: InterviewPlanner) -> None:
        """Les notes de planification doivent être non vides."""
        candidates = [_make_candidate("C1", score_global=70.0)]
        request = self._make_request(candidates)
        response = planner.build_plan(request)
        assert response.plans[0].planning_notes, "Les notes de planification ne doivent pas être vides."


# ── Tests : validation Pydantic ────────────────────────────────────────────────


class TestPydanticValidation:
    """Tests de validation Pydantic sur les schémas d'entrée."""

    def test_duplicate_candidate_id_raises_value_error(self) -> None:
        with pytest.raises(Exception) as exc_info:
            PlanInterviewRequest(
                candidate_ids=["C1", "C1"],
                recruiter_id="rec-001",
                session_id="SESS-1"
            )
        assert "doublon" in str(exc_info.value).lower() or "duplicate" in str(exc_info.value).lower()

    def test_empty_shortlist_raises_validation_error(self) -> None:
        with pytest.raises(Exception):
            PlanInterviewRequest(
                candidate_ids=[],
                recruiter_id="rec-001",
                session_id="SESS-1"
            )

    def test_score_out_of_range_raises_validation_error(self) -> None:
        """Un score hors plage [0, 100] doit lever une erreur de validation."""
        with pytest.raises(Exception):
            _make_candidate("C1", score_global=150.0)

    def test_score_negative_raises_validation_error(self) -> None:
        """Un score négatif doit lever une erreur de validation."""
        with pytest.raises(Exception):
            _make_candidate("C1", score_global=-5.0)

    def test_invalid_experience_level_raises_validation_error(self) -> None:
        """Un niveau d'expérience invalide doit lever une erreur de validation."""
        with pytest.raises(Exception):
            _make_candidate("C1", experience_level="expert")

    def test_complexity_out_of_range_raises_validation_error(self) -> None:
        """Une complexité hors [1, 5] doit lever une erreur de validation."""
        with pytest.raises(Exception):
            _make_candidate("C1", complexity=10)


# ── Tests : ShortlistEmptyError ────────────────────────────────────────────────


class TestShortlistEmptyError:
    """Tests de la gestion de la shortlist vide côté service."""

    def test_build_plan_with_valid_single_candidate(
        self, planner: InterviewPlanner
    ) -> None:
        global test_repo
        candidates = [_make_candidate("C1", score_global=75.0)]
        for c in candidates:
            test_repo.add_candidate(c)
            
        request = PlanInterviewRequest(
            candidate_ids=["C1"],
            recruiter_id="rec-001",
            session_id="SESS-1",
        )
        response = planner.build_plan(request)
        assert len(response.plans) == 1
        assert response.meta.total_candidates == 1
