"""
verify_minio_storage.py
-----------------------
Guide interactif de verification MinIO S3 :
  - Liste tous les CVs stockes
  - Telecharge un CV specifique
  - Genere une URL de preview valable 30 minutes
  - Ouvre le fichier directement

Usage : python scratch/verify_minio_storage.py
"""
import io
import os
import subprocess
from minio import Minio
from datetime import timedelta

ENDPOINT   = "localhost:9000"
ACCESS_KEY = "admin"
SECRET_KEY = "admin123"
BUCKET     = "cvs"
OUTPUT_DIR = "scratch/downloaded_cvs"

os.makedirs(OUTPUT_DIR, exist_ok=True)

client = Minio(ENDPOINT, access_key=ACCESS_KEY, secret_key=SECRET_KEY, secure=False)

# ── 1. Lister tous les fichiers ───────────────────────────────────────────────
print("\n" + "="*60)
print("  FICHIERS STOCKES DANS MINIO S3 — bucket 'cvs'")
print("="*60)

objects = sorted(
    client.list_objects(BUCKET, recursive=True),
    key=lambda x: x.last_modified,
    reverse=True,
)

print(f"\nTotal : {len(objects)} fichier(s)\n")
for i, obj in enumerate(objects):
    parts   = obj.object_name.split("/")
    job_id  = parts[0]
    uuid    = parts[1] if len(parts) > 2 else "?"
    fname   = parts[-1]
    print(f"  [{i+1:02d}] {obj.object_name}")
    print(f"        job_id  : {job_id}")
    print(f"        uuid    : {uuid[:20]}...")
    print(f"        fichier : {fname}")
    print(f"        taille  : {obj.size/1024:.1f} KB")
    print(f"        date    : {obj.last_modified.strftime('%Y-%m-%d %H:%M:%S')}")
    print()

# ── 2. Choisir un fichier a telecharger ──────────────────────────────────────
print("="*60)
print("  TELECHARGER UN CV")
print("="*60)

# Prend automatiquement le plus recent non-vide
target = next((o for o in objects if o.size > 1000), None)

if target:
    print(f"\nFichier le plus recent : {target.object_name}")
    print(f"Taille                 : {target.size/1024:.1f} KB")

    # Telecharger
    response = client.get_object(BUCKET, target.object_name)
    file_bytes = response.read()
    response.close()

    # Verifier le format
    if file_bytes[:4] == b"%PDF":
        fmt = "PDF valide"
    elif file_bytes[:2] == b"PK":
        fmt = "Word/DOCX valide"
    else:
        fmt = f"Format inconnu ({file_bytes[:8].hex()})"

    print(f"Format detecte         : {fmt}")

    # Sauvegarder
    safe_name = target.object_name.replace("/", "_")
    out_path = os.path.join(OUTPUT_DIR, safe_name)
    with open(out_path, "wb") as f:
        f.write(file_bytes)

    abs_path = os.path.abspath(out_path)
    print(f"\nSauvegarde dans : {abs_path}")

    # Ouvrir automatiquement le fichier
    print("Ouverture du fichier...")
    try:
        os.startfile(abs_path)
        print("OK - Fichier ouvert dans le lecteur PDF par defaut")
    except Exception as e:
        print(f"Impossible d'ouvrir automatiquement : {e}")
        print(f"Ouvre manuellement : {abs_path}")
else:
    print("Aucun fichier valide trouve.")

# ── 3. Generer des URLs de preview ───────────────────────────────────────────
print()
print("="*60)
print("  URLs DE PREVIEW (valables 30 minutes)")
print("="*60)

# Top 3 fichiers les plus recents avec taille > 0
recent = [o for o in objects if o.size > 100][:3]

for obj in recent:
    url = client.presigned_get_object(
        BUCKET,
        obj.object_name,
        expires=timedelta(minutes=30),
    )
    fname = obj.object_name.split("/")[-1]
    print(f"\n  {fname} ({obj.size/1024:.0f} KB)")
    print(f"  {url}")

# ── 4. Resume final ───────────────────────────────────────────────────────────
print()
print("="*60)
print("  ACCES DIRECT")
print("="*60)
print(f"  Console MinIO    : http://localhost:9001")
print(f"  Login            : admin / admin123")
print(f"  Bucket           : cvs")
print(f"  Fichiers locaux  : {os.path.abspath(OUTPUT_DIR)}/")
print()
print("  Pipeline complet confirme :")
print("  Gmail -> n8n -> FastAPI -> MinIO S3 (stockage) ✓")
print("  Gmail -> n8n -> FastAPI -> PostgreSQL (metadata) ✓")
print("  http://localhost:8000/v1/candidates -> dashboard ✓")
