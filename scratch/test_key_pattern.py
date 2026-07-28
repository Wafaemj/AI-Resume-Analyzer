"""Test the new MinIO key pattern without actually uploading."""
from app.services.storage import minio_service

tests = [
    {"job_id": "gmail", "sender_name": "Wafae Majdoub",     "sender_email": "wafaemajdoub678@gmail.com", "received_at": "2026-07-03T10:00:00Z", "filename": "1.pdf"},
    {"job_id": "gmail", "sender_name": "Imad El Moktadir",  "sender_email": "elmoktadirimad@gmail.com",  "received_at": "2026-07-03T09:30:00Z", "filename": "CV_Imad.pdf"},
    {"job_id": "",      "sender_name": "",                  "sender_email": "jean@example.com",           "received_at": "",                     "filename": "mon_cv.docx"},
    {"job_id": "gmail", "sender_name": "Hajar Khaya",       "sender_email": "",                           "received_at": "2026-07-03T08:00:00Z", "filename": "Hajar_CV.pdf"},
    {"job_id": "gmail", "sender_name": "Ay Man",            "sender_email": "ayman.1967napo@gmail.com",  "received_at": "2026-07-01T14:49:00Z", "filename": "5 (1).pdf"},
]

print("\nExemples de cles MinIO avec le NOUVEAU format :\n")
print("  AVANT (illisible):")
print("  default/d9199ca1-fb1b-445e-be1f-c1d3ef23a566/1.pdf")
print()
print("  APRES (lisible):")
for t in tests:
    from datetime import datetime, timezone
    prefix = minio_service._sanitize(t["job_id"]) if t["job_id"] else "default"
    if t["received_at"]:
        try:
            dt = datetime.fromisoformat(t["received_at"].replace("Z", "+00:00"))
            date_str = dt.strftime("%Y-%m-%d")
        except Exception:
            date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    else:
        date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    if t["sender_name"] and t["sender_name"] not in ("", "Unknown"):
        person = minio_service._sanitize(t["sender_name"])
    elif t["sender_email"]:
        person = minio_service._sanitize(t["sender_email"].split("@")[0])
    else:
        person = "unknown"

    key = f"{prefix}/{date_str}_{person}/{t['filename']}"
    print(f"  {key}")
