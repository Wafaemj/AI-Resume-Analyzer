import sys
import os
import sqlalchemy

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from api import detect_candidate_domain, normalize_domain, CandidateRecord, SessionLocal

db = SessionLocal()
try:
    records = db.query(CandidateRecord).filter(
        CandidateRecord.status == "PARSED",
        CandidateRecord.parsed_json.isnot(None),
        CandidateRecord.ai_score.isnot(None),
    ).all()
    print(f"Loaded {len(records)} records.")
    for r in records:
        dom = detect_candidate_domain(r.parsed_json, r.job_title)
        print(f"Candidat: {r.sender_name} | Score: {r.ai_score} | Domaine déduit: {dom}")
finally:
    db.close()
