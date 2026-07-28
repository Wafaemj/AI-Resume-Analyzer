import requests
import json
import io

URL = "http://localhost:8000/v1/ingest-cv"

# Dummy PDF file
dummy_pdf = io.BytesIO(b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF")

data = {
    "source": "linkedin",
    "external_application_id": "li_app_001",
    "linkedin_profile_url": "https://www.linkedin.com/in/candidate-test",
    "job_id": "job_ia_001",
    "job_title": "Stagiaire PFE IA & Full Stack",
    "sender_name": "Candidate Test",
    "sender_email": "candidate@email.com",
    "email_subject": "LinkedIn Easy Apply - Stagiaire PFE IA",
}

files = {
    "file": ("cv.pdf", dummy_pdf, "application/pdf")
}

print("=== FIRST REQUEST (Should Store) ===")
res1 = requests.post(URL, data=data, files=files)
print("Status Code:", res1.status_code)
print(json.dumps(res1.json(), indent=2))

# Reset file pointer for second request
dummy_pdf.seek(0)

print("\n=== SECOND REQUEST (Should be DUPLICATE) ===")
res2 = requests.post(URL, data=data, files=files)
print("Status Code:", res2.status_code)
print(json.dumps(res2.json(), indent=2))
