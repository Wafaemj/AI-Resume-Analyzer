import requests
import os

pdf_path = "scratch/cv_rabat.pdf"
with open(pdf_path, "rb") as f:
    pdf_bytes = f.read()

files = {"resume_file": ("cv_rabat.pdf", pdf_bytes, "application/pdf")}
data = {
    "job_description": "Nous cherchons un expert en architecture Cloud AWS et Kubernetes complexes.",
    "job_title": "Directeur AWS Cloud Architect",
    "sender_name": "Houda Rabat Candidate",
    "sender_email": "houda.rabat@example.com",
    "job_id": "job-real-complex-88f3d0" # Target job ID
}

r = requests.post("http://localhost:8000/v1/score_candidate", files=files, data=data)
print("Status Code:", r.status_code)
print("Response JSON:")
try:
    print(r.json())
except Exception:
    print(r.text)
