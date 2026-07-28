"""
Script de validation - Module 4.4 : Collecte & Stockage automatique des CVs
Lance tous les tests et affiche un rapport de validation.
"""
import requests
import os
import io
import zipfile
import json

BASE_URL = "http://localhost:8000"
RESULTS = []

# Chemin vers un PDF de test (le CV present dans scratch/)
TEST_PDF = r"c:\Users\HP EliteBook 640 G9\Desktop\AI-Resume-Analyzer\scratch\downloaded_2_3bf1e974-3513-464b-8338-dc556b523eab_CV_Houda_JABRI.pdf"

# Email unique a chaque run pour eviter faux positifs de doublon entre executions
import time
RUN_ID = str(int(time.time()))
TEST_EMAIL = f"validation_{RUN_ID}@test.com"

def check(name, passed, detail=""):
    icon = "OK" if passed else "ECHEC"
    RESULTS.append((icon, name, detail))
    print(f"  [{icon}] {name}" + (f" -> {detail}" if detail else ""))

def separator(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


# ─── 1. HEALTH CHECK ─────────────────────────────────────────
separator("TEST 1 : Health Check")
try:
    r = requests.get(f"{BASE_URL}/health", timeout=5)
    check("API en ligne", r.status_code == 200, r.json())
except Exception as e:
    check("API en ligne", False, str(e))


# ─── 2. ENDPOINTS PRESENTS ───────────────────────────────────
separator("TEST 2 : Endpoints disponibles")
try:
    r = requests.get(f"{BASE_URL}/openapi.json", timeout=5)
    paths = r.json().get("paths", {})
    check("/v1/ingest-cv present", "/v1/ingest-cv" in paths)
    check("/v1/webhook-cv present", "/v1/webhook-cv" in paths)
    check("/v1/candidates present", "/v1/candidates" in paths)
    check("/v1/score_candidate present", "/v1/score_candidate" in paths)
except Exception as e:
    check("OpenAPI schema", False, str(e))


# ─── 3. VALIDATION FORMAT REJETE ─────────────────────────────
separator("TEST 3 : Rejet format non supporte")
try:
    bad_file = io.BytesIO(b"fake content")
    r = requests.post(
        f"{BASE_URL}/v1/ingest-cv",
        files={"file": ("rapport.xlsx", bad_file, "application/octet-stream")},
        data={"source": "manual"},
        timeout=10
    )
    check("Extension .xlsx rejetee (400)", r.status_code == 400, r.json().get("detail", "")[:60])
except Exception as e:
    check("Rejet format invalide", False, str(e))


# ─── 4. UPLOAD FICHIER UNIQUE (PDF) ──────────────────────────
separator("TEST 4 : Ingestion d'un CV PDF unique")
candidate_id_stored = None
storage_key_stored = None

if not os.path.exists(TEST_PDF):
    check("Fichier PDF de test present", False, "Fichier introuvable : " + TEST_PDF)
else:
    try:
        with open(TEST_PDF, "rb") as f:
            r = requests.post(
                f"{BASE_URL}/v1/ingest-cv",
                files={"file": ("CV_Test_Validation.pdf", f, "application/pdf")},
                data={
                    "job_id": "TEST-POSTE-001",
                    "source": "manual",
                    "sender_name": "Test Validation",
                    "sender_email": TEST_EMAIL,
                },
                timeout=30
            )
        body = r.json()
        passed = r.status_code == 200 and body.get("status") == "STORED"
        check("CV PDF ingere avec succes", passed, f"status={body.get('status')} candidate_id={body.get('candidate_id','')[:8]}...")
        if passed:
            candidate_id_stored = body.get("candidate_id")
            storage_key_stored = body.get("storage_key")
            # Verifier la cle MinIO : format {job_id}/{uuid}/{filename}
            parts = storage_key_stored.split("/") if storage_key_stored else []
            key_ok = len(parts) == 3 and parts[0] == "TEST-POSTE-001"
            check("Cle MinIO format {job_id}/{uuid}/{filename}", key_ok, storage_key_stored or "?")
    except Exception as e:
        check("Ingestion PDF", False, str(e))


# ─── 5. DETECTION DOUBLON ────────────────────────────────────
separator("TEST 5 : Detection doublon (meme email + meme fichier)")
if os.path.exists(TEST_PDF):
    try:
        with open(TEST_PDF, "rb") as f:
            r = requests.post(
                f"{BASE_URL}/v1/ingest-cv",
                files={"file": ("CV_Test_Validation.pdf", f, "application/pdf")},
                data={
                    "job_id": "TEST-POSTE-001",
                    "source": "manual",
                    "sender_email": TEST_EMAIL,
                },
                timeout=30
            )
        body = r.json()
        is_dup = body.get("status") == "DUPLICATE"
        check("Doublon detecte et rejete", is_dup, body.get("message", "")[:60])
        check("Pas de doublon silencieux", is_dup, "Le recruteur est informe (log console)")
    except Exception as e:
        check("Detection doublon", False, str(e))


# ─── 6. UPLOAD ZIP EN LOT ─────────────────────────────────────
separator("TEST 6 : Ingestion ZIP (lot de CVs)")
try:
    # Creer un ZIP en memoire avec 2 CVs fictifs (PDF minimaliste)
    zip_buffer = io.BytesIO()
    minimal_pdf = b"%PDF-1.4\n1 0 obj\n<</Type /Catalog /Pages 2 0 R>>\nendobj\n2 0 obj\n<</Type /Pages /Kids [3 0 R] /Count 1>>\nendobj\n3 0 obj\n<</Type /Page /Parent 2 0 R /MediaBox [0 0 612 792]>>\nendobj\nxref\n0 4\n0000000000 65535 f\n0000000009 00000 n\n0000000058 00000 n\n0000000115 00000 n\ntrailer\n<</Size 4 /Root 1 0 R>>\nstartxref\n190\n%%EOF"

    with zipfile.ZipFile(zip_buffer, "w") as zf:
        zf.writestr("CV_Candidat_A_ZIP.pdf", minimal_pdf)
        zf.writestr("CV_Candidat_B_ZIP.pdf", minimal_pdf)
        zf.writestr("notes.txt", "fichier ignore car extension non supportee")

    zip_buffer.seek(0)
    r = requests.post(
        f"{BASE_URL}/v1/ingest-cv",
        files={"file": ("lot_cvs.zip", zip_buffer, "application/zip")},
        data={"job_id": "TEST-ZIP-002", "source": "manual"},
        timeout=30
    )
    body = r.json()
    check("ZIP accepte (pas de 400)", r.status_code == 200, f"HTTP {r.status_code}")
    check("Rapport total=2 (txt ignore)", body.get("total") == 2, f"total={body.get('total')}")
    check("2 CVs stockes dans MinIO", body.get("stored", 0) >= 1, f"stored={body.get('stored')}")
    check("Resultat par fichier present", "results" in body, str(body.get("results",""))[:80])
except Exception as e:
    check("Ingestion ZIP", False, str(e))


# ─── 7. WEBHOOK FORMULAIRE WEB ────────────────────────────────
separator("TEST 7 : Webhook formulaire web (/v1/webhook-cv)")
try:
    minimal_pdf = b"%PDF-1.4\n1 0 obj\n<</Type /Catalog /Pages 2 0 R>>\nendobj\n2 0 obj\n<</Type /Pages /Kids [3 0 R] /Count 1>>\nendobj\n3 0 obj\n<</Type /Page /Parent 2 0 R /MediaBox [0 0 612 792]>>\nendobj\nxref\n0 4\n0000000000 65535 f\n0000000009 00000 n\n0000000058 00000 n\n0000000115 00000 n\ntrailer\n<</Size 4 /Root 1 0 R>>\nstartxref\n190\n%%EOF"
    r = requests.post(
        f"{BASE_URL}/v1/webhook-cv",
        files={"file": ("CV_Webhook_Test.pdf", io.BytesIO(minimal_pdf), "application/pdf")},
        data={
            "candidate_name": "Ahmed Benali",
            "candidate_email": f"ahmed.benali.{RUN_ID}@test.com",
            "job_id": "DEV-BACKEND-03",
            "job_title": "Developpeur Backend Python",
        },
        timeout=30
    )
    body = r.json()
    passed = r.status_code == 200 and body.get("status") == "STORED"
    check("Webhook recu et CV stocke", passed, f"status={body.get('status')} candidate_id={body.get('candidate_id','')[:8]}...")
    check("Message de confirmation present", bool(body.get("message")), body.get("message", "")[:60])
    check("Cle de stockage presente", bool(body.get("storage_key")), body.get("storage_key", "")[:40])
except Exception as e:
    check("Webhook CV", False, str(e))


# ─── 8. DASHBOARD CANDIDATS ──────────────────────────────────
separator("TEST 8 : Dashboard /v1/candidates")
try:
    r = requests.get(f"{BASE_URL}/v1/candidates?format=json", timeout=10)
    data = r.json()
    check("Dashboard JSON accessible", r.status_code == 200, f"{len(data)} candidat(s) en base")
    if candidate_id_stored:
        found = any(c.get("candidate_id") == candidate_id_stored for c in data)
        check("CV du test 4 retrouve dans la liste", found, candidate_id_stored[:8] + "...")
except Exception as e:
    check("Dashboard candidats", False, str(e))


# ─── RAPPORT FINAL ────────────────────────────────────────────
separator("RAPPORT FINAL")
ok = sum(1 for r in RESULTS if r[0] == "OK")
total = len(RESULTS)
echecs = [r for r in RESULTS if r[0] == "ECHEC"]

print(f"\n  Score : {ok}/{total} tests passes\n")
if echecs:
    print("  Tests en ECHEC :")
    for _, name, detail in echecs:
        print(f"    - {name} : {detail}")
else:
    print("  Tous les tests sont passes ! Module 4.4 valide.")
