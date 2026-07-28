"""
check_full_pipeline.py
----------------------
Verifie que le pipeline complet fonctionne :
  1. FastAPI /v1/candidates (PostgreSQL local)
  2. MinIO S3 (fichiers stockes)
  3. Correspondance entre les deux
"""
import requests
from minio import Minio

# ── FastAPI / PostgreSQL ──────────────────────────────────────────────────────
print("=" * 58)
print("  1. FastAPI /v1/candidates (PostgreSQL local)")
print("=" * 58)

r = requests.get("http://localhost:8000/v1/candidates?format=json", timeout=10)
print(f"Status HTTP : {r.status_code}")

if r.status_code == 200:
    data = r.json()
    print(f"Candidats en base : {len(data)}\n")
    for c in sorted(data, key=lambda x: x.get("created_at", ""), reverse=True):
        status = c.get("status", "?")
        print(f"  Status       : {status}")
        print(f"  Email        : {c.get('sender_email', '?')}")
        print(f"  Nom          : {c.get('sender_name', '?')}")
        print(f"  Sujet        : {c.get('email_subject', '?')}")
        print(f"  Fichier      : {c.get('filename', '?')}")
        print(f"  Storage key  : {c.get('storage_key', '?')}")
        print(f"  Cree le      : {c.get('created_at', '?')}")
        print(f"  Candidate ID : {c.get('candidate_id', '?')}")
        print()
else:
    print(f"Erreur : {r.text[:300]}")
    data = []

# ── MinIO S3 ──────────────────────────────────────────────────────────────────
print("=" * 58)
print("  2. MinIO S3 (fichiers stockes dans le bucket cvs)")
print("=" * 58)

client = Minio("localhost:9000", access_key="admin", secret_key="admin123", secure=False)
objects = list(client.list_objects("cvs", recursive=True))
print(f"Fichiers dans MinIO : {len(objects)}")
total_size = sum(o.size for o in objects)
print(f"Taille totale       : {total_size/1024/1024:.2f} MB\n")

for obj in sorted(objects, key=lambda x: x.last_modified, reverse=True):
    print(f"  {obj.object_name}")
    print(f"    Taille : {obj.size/1024:.1f} KB  |  Date : {obj.last_modified}")

# ── Correspondance DB <-> MinIO ───────────────────────────────────────────────
print()
print("=" * 58)
print("  3. Verification correspondance DB <-> MinIO")
print("=" * 58)

minio_keys = {obj.object_name for obj in objects}
db_keys = {c.get("storage_key") for c in data if c.get("storage_key")}

matched = db_keys & minio_keys
missing_in_minio = db_keys - minio_keys
missing_in_db = minio_keys - db_keys

print(f"  Enregistrements DB avec storage_key   : {len(db_keys)}")
print(f"  Fichiers MinIO                         : {len(minio_keys)}")
print(f"  Correspondances DB <-> MinIO           : {len(matched)}")
if missing_in_minio:
    print(f"\n  ALERTE - Dans DB mais absents MinIO :")
    for k in missing_in_minio:
        print(f"    {k}")
if missing_in_db:
    print(f"\n  INFO - Dans MinIO mais absents DB :")
    for k in missing_in_db:
        print(f"    {k}")

print()
print("=" * 58)
print("  Liens d'acces")
print("=" * 58)
print("  Dashboard candidats : http://localhost:8000/v1/candidates")
print("  Console MinIO       : http://localhost:9001")
print("  Login MinIO         : admin / admin123")
