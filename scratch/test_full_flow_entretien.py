"""
Test complet du flux end-to-end :
  Port 8000 : analyze-need -> generate-offer -> ingest-cv -> scoring
  Port 8001 : plan-interviews -> create-interview (Google Meet)
"""
import sys
import os
import json
import time
import uuid
import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

API_8000 = "http://localhost:8000"
API_8001 = "http://localhost:8001"

RESULTS = []


def check(name, passed, detail=""):
    icon = "OK" if passed else "FAIL"
    RESULTS.append((icon, name, detail))
    print(f"  [{icon}] {name}" + (f" -> {detail}" if detail else ""))
    return passed


def sep(title):
    print(f"\n{'='*65}")
    print(f"  {title}")
    print(f"{'='*65}")


# --- ETAPE 1 : Analyze Need (port 8000) ---
sep("ETAPE 1 : POST /v1/analyze-need  [port 8000]")

JOB_ID = f"job-test-{uuid.uuid4().hex[:6]}"
need_payload = {
    "job_id": JOB_ID,
    "title": "Developpeur Full Stack",
    "department": "IT",
    "contract_type": "CDI",
    "location": "Casablanca",
    "remote_option": "Hybride",
    "experience_level": "3-5 ans",
    "education_level": "Bac+5",
    "must_have_skills": ["React", "Python", "PostgreSQL"],
    "nice_to_have_skills": ["Docker", "FastAPI"],
    "languages": ["Francais", "Anglais"],
    "raw_description": "Nous cherchons un developpeur Full Stack pour rejoindre notre equipe produit."
}

try:
    r = requests.post(f"{API_8000}/v1/analyze-need", json=need_payload, timeout=30)
    ok = check("analyze-need", r.status_code == 200, f"HTTP {r.status_code}")
    if ok:
        data = r.json()
        check("job_id retourne", data.get("job_id") == JOB_ID)
        check("status == ANALYZED", data.get("status") == "ANALYZED", data.get("status"))
        check("title_reformulated present", bool(data.get("title_reformulated")))
        check("tension_marche present", bool(data.get("tension_marche")))
        print(f"\n  job_id utilise : {JOB_ID}")
        print(f"  Titre reformule : {data.get('title_reformulated')}")
except Exception as e:
    check("analyze-need", False, str(e))
    print("ARRET : analyze-need a echoue.")
    sys.exit(1)


# --- ETAPE 2 : Generate Offer (port 8000) ---
sep("ETAPE 2 : POST /v1/generate-offer  [port 8000]")

offer_payload = {
    "job_id": JOB_ID,
    "tone": "attractif",
    "language": "fr"
}

OFFER_ID = None
try:
    r = requests.post(f"{API_8000}/v1/generate-offer", json=offer_payload, timeout=60)
    ok = check("generate-offer", r.status_code == 200, f"HTTP {r.status_code}")
    if ok:
        data = r.json()
        OFFER_ID = data.get("offer_id")
        check("offer_id retourne", bool(OFFER_ID))
        check("fiche_de_poste presente", bool(data.get("fiche_de_poste")))
        check("offre_courte presente", bool(data.get("offre_courte")))
        check("post_linkedin present", bool(data.get("post_linkedin")))
        print(f"\n  offer_id : {OFFER_ID}")
except Exception as e:
    check("generate-offer", False, str(e))


# --- ETAPE 3 : Ingest CV + Scoring (port 8000) ---
sep("ETAPE 3 : POST /v1/ingest-cv  [port 8000]")

pdf_path = None
scratch_dir = "scratch"
if os.path.exists(scratch_dir):
    for f in os.listdir(scratch_dir):
        if f.endswith(".pdf"):
            pdf_path = os.path.join(scratch_dir, f)
            break

CANDIDATE_ID = None
CANDIDATE_NAME = "Candidat Test"

if not pdf_path:
    check("Fichier PDF trouve dans scratch/", False, "Aucun PDF - ingest-cv saute")
    CANDIDATE_ID = f"cand-simule-{uuid.uuid4().hex[:6]}"
    print(f"  candidate_id simule : {CANDIDATE_ID}")
else:
    print(f"  PDF utilise : {pdf_path}")
    with open(pdf_path, "rb") as f:
        pdf_bytes = f.read()

    files = {"file": (os.path.basename(pdf_path), pdf_bytes, "application/pdf")}
    data_form = {
        "job_id": JOB_ID,
        "source": "manual",
        "sender_email": f"candidat.test.{JOB_ID}@email.com",
        "sender_name": CANDIDATE_NAME,
        "received_at": "2026-07-27T09:00:00Z"
    }

    try:
        r = requests.post(f"{API_8000}/v1/ingest-cv", files=files, data=data_form, timeout=60)
        ok = check("ingest-cv", r.status_code in (200, 201), f"HTTP {r.status_code}")
        if ok:
            d = r.json()
            CANDIDATE_ID = d.get("candidate_id")
            check("candidate_id retourne", bool(CANDIDATE_ID), CANDIDATE_ID)

            print("\n  Attente du scoring asynchrone (max 60s)...")
            for i in range(15):
                time.sleep(4)
                r2 = requests.get(f"{API_8000}/v1/candidates?format=json", timeout=10)
                if r2.status_code == 200:
                    cands = [c for c in r2.json() if c.get("candidate_id") == CANDIDATE_ID]
                    if cands and cands[0].get("ai_score") is not None:
                        score = cands[0].get("ai_score")
                        check("Scoring asynchrone termine", True, f"score={score}")
                        break
                    print(f"  [Attente {(i+1)*4}s] scoring en cours...")
            else:
                check("Scoring asynchrone termine", False, "Timeout 60s")
    except Exception as e:
        check("ingest-cv", False, str(e))
        CANDIDATE_ID = f"cand-fallback-{uuid.uuid4().hex[:6]}"


# --- ETAPE 4 : Plan Interviews (port 8001) ---
sep("ETAPE 4 : POST /v1/plan-interviews  [port 8001]")

plan_payload = {
    "job_criteria": {
        "title": "Developpeur Full Stack",
        "seniority": "mid",
        "complexity": 3
    },
    "recruiter_calendar": {
        "recruiter_id": "rec-001",
        "recruiter_city": "Casablanca",
        "available_slots": [
            "2026-08-05T09:00:00Z",
            "2026-08-05T10:00:00Z",
            "2026-08-06T14:00:00Z"
        ]
    },
    "shortlist": [
        {
            "candidate_id": CANDIDATE_ID,
            "score": 75.0,
            "city": "Casablanca",
            "experience_level": "mid"
        }
    ]
}

PLANNED_SESSION_ID = None
try:
    r = requests.post(f"{API_8001}/v1/plan-interviews", json=plan_payload, timeout=30)
    ok = check("plan-interviews", r.status_code == 200, f"HTTP {r.status_code}")
    if ok:
        data = r.json()
        plans = data.get("plan", [])
        check("Plan non vide", len(plans) > 0, f"{len(plans)} candidat(s) planifie(s)")
        if plans:
            p = plans[0]
            check("nb_interviews present", p.get("nb_interviews") is not None)
            check("slots proposes", len(p.get("slots", [])) > 0)
            check("format determine", bool(p.get("interview_format")))
            PLANNED_SESSION_ID = p.get("session_id")
            print(f"\n  session_id : {PLANNED_SESSION_ID}")
            print(f"  nb entretiens : {p.get('nb_interviews')}")
            print(f"  format : {p.get('interview_format')}")
            print(f"  1er creneau : {p.get('slots', [None])[0]}")
    else:
        print(f"  Reponse : {r.text[:300]}")
except Exception as e:
    check("plan-interviews", False, str(e))


# --- ETAPE 5 : Create Interview / Google Meet (port 8001) ---
sep("ETAPE 5 : POST /v1/create-interview  [port 8001]")

create_payload = {
    "candidate": {
        "candidate_id": CANDIDATE_ID,
        "candidate_name": CANDIDATE_NAME
    },
    "recruiter": {
        "recruiter_id": "rec-001",
        "recruiter_name": "Alice RH",
        "recruiter_email": "alice@mercure.com"
    },
    "planning": {
        "session_id": PLANNED_SESSION_ID or f"sess-{uuid.uuid4().hex[:6]}",
        "scheduled_at": "2026-08-05T09:00:00Z",
        "duration_minutes": 60,
        "interview_format": "Video"
    },
    "guide": {
        "guide_id": f"guide-{uuid.uuid4().hex[:6]}",
        "total_questions": 10
    }
}

try:
    r = requests.post(f"{API_8001}/v1/create-interview", json=create_payload, timeout=30)
    ok = check("create-interview", r.status_code in (200, 201), f"HTTP {r.status_code}")
    if ok:
        data = r.json()
        check("interview_id retourne", bool(data.get("interview_id")))
        meeting = data.get("meeting", {})
        check("meeting_link Google Meet", bool(meeting.get("meeting_link")))
        check("meeting_provider == google_meet", meeting.get("meeting_provider") == "google_meet")
        print(f"\n  interview_id : {data.get('interview_id')}")
        print(f"  lien Meet    : {meeting.get('meeting_link')}")
    else:
        resp_body = r.text[:500]
        print(f"  Reponse : {resp_body}")
        if "GoogleAuth" in resp_body or "token" in resp_body.lower():
            print("\n  => CAUSE : token Google OAuth2 manquant ou expire.")
            print("     Executez le flux OAuth2 pour generer token.json.")
except Exception as e:
    check("create-interview", False, str(e))


# --- RAPPORT FINAL ---
sep("RAPPORT FINAL")
ok_count = sum(1 for r in RESULTS if r[0] == "OK")
total = len(RESULTS)
fails = [r for r in RESULTS if r[0] == "FAIL"]

print(f"\n  Score : {ok_count}/{total} tests passes\n")

if fails:
    print("  Tests echoues :")
    for _, name, detail in fails:
        print(f"    - {name}" + (f" : {detail}" if detail else ""))
else:
    print("  Flux complet valide ! Tous les endpoints fonctionnent.")
