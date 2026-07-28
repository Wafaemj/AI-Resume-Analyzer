import sys, os
sys.stdout.reconfigure(encoding="utf-8")
sys.path.append('.')
from dotenv import load_dotenv
load_dotenv()
from app.db.session import SessionLocal
from app.db.models import CandidateRecord

db = SessionLocal()
try:
    records = db.query(CandidateRecord).all()
    print(f"Total candidats en base : {len(records)}")
    print("")
    # Grouper par job_id
    job_ids = {}
    for r in records:
        jid = r.job_id or "(sans job_id)"
        if jid not in job_ids:
            job_ids[jid] = []
        job_ids[jid].append(r)

    for jid, cands in job_ids.items():
        print(f"job_id = '{jid}' → {len(cands)} candidat(s)")
        for r in cands:
            print(f"    candidate_id = {r.candidate_id}")
            print(f"    nom          = {r.sender_name}")
            print(f"    ats_score    = {r.ats_score}")
            print(f"    ai_score     = {r.ai_score}")
            print(f"    status       = {r.status}")
            print(f"    parsed_json  = {'Oui' if r.parsed_json else 'Non'}")
            print()
finally:
    db.close()
