import re

filepath = r"c:\Users\HP EliteBook 640 G9\Desktop\AI-Resume-Analyzer\mercure_ia_interview\tests\test_planner.py"

with open(filepath, "r", encoding="utf-8") as f:
    content = f.read()

# 1. Import repository
import_repo_str = """
from app.services.planner import InterviewPlanner
from app.repositories.scoring_repository import AbstractScoringRepository
from typing import Any
"""
content = content.replace("from app.services.planner import InterviewPlanner", import_repo_str)

# 2. Add TestScoringRepository and update planner fixture
repo_fixture = """
class TestScoringRepository(AbstractScoringRepository):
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

test_repo = TestScoringRepository()

@pytest.fixture
def repository() -> TestScoringRepository:
    global test_repo
    test_repo = TestScoringRepository()
    return test_repo

@pytest.fixture
def planner(repository) -> InterviewPlanner:
    return InterviewPlanner(repository=repository, settings=_make_settings())
"""

content = re.sub(
    r"@pytest\.fixture\ndef planner\(\) -> InterviewPlanner:.*?(?=\n\n# ──)",
    repo_fixture.strip(),
    content,
    flags=re.DOTALL
)

# 3. Update _make_request
make_req = """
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
"""
content = re.sub(
    r"    def _make_request\(.*?\) -> PlanInterviewRequest:.*?return PlanInterviewRequest\(.*?\)",
    make_req.strip(),
    content,
    flags=re.DOTALL
)

# 4. Update TestPydanticValidation
pydantic_test = """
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
"""
content = re.sub(
    r"    def test_duplicate_candidate_id_raises_value_error\(self\) -> None:.*?def test_empty_shortlist_raises_validation_error\(self\) -> None:.*?recruiter_city=\"Lyon\",\n            \)",
    pydantic_test.strip(),
    content,
    flags=re.DOTALL
)

# 5. TestShortlistEmptyError
empty_test = """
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
"""
content = re.sub(
    r"    def test_build_plan_with_valid_single_candidate\(.*?\n        assert response\.meta\.total_candidates == 1",
    empty_test.strip(),
    content,
    flags=re.DOTALL
)

with open(filepath, "w", encoding="utf-8") as f:
    f.write(content)
print("Updated test_planner.py")
