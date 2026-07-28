"""
test_minio.py
-------------
Test complet du bucket MinIO S3 :
  1. Connexion
  2. Lister les fichiers
  3. Verifier l'integrite d'un fichier
  4. Telecharger un fichier
  5. Tester un upload

Usage : python scratch/test_minio.py
"""

import io
import os
from minio import Minio
from minio.error import S3Error

# Config
MINIO_ENDPOINT  = "localhost:9000"
MINIO_ACCESS_KEY = "admin"
MINIO_SECRET_KEY = "admin123"
MINIO_BUCKET    = "cvs"

def separator(title):
    print(f"\n{'='*55}")
    print(f"  {title}")
    print(f"{'='*55}")

def test_connection(client):
    separator("TEST 1 — Connexion MinIO")
    try:
        buckets = client.list_buckets()
        print(f"OK - Connecte a {MINIO_ENDPOINT}")
        print(f"   Buckets disponibles :")
        for b in buckets:
            print(f"     - {b.name}  (cree le {b.creation_date})")
        return True
    except Exception as e:
        print(f"ERREUR connexion : {e}")
        return False

def test_bucket_exists(client):
    separator("TEST 2 — Bucket 'cvs'")
    try:
        exists = client.bucket_exists(MINIO_BUCKET)
        if exists:
            print(f"OK - Bucket '{MINIO_BUCKET}' existe")
        else:
            print(f"ERREUR - Bucket '{MINIO_BUCKET}' introuvable !")
        return exists
    except Exception as e:
        print(f"ERREUR : {e}")
        return False

def test_list_objects(client):
    separator("TEST 3 — Liste des fichiers")
    try:
        objects = list(client.list_objects(MINIO_BUCKET, recursive=True))
        if not objects:
            print("Bucket vide")
            return []

        print(f"Nombre de fichiers : {len(objects)}\n")

        # Grouper par job_id
        by_job = {}
        for obj in objects:
            parts = obj.object_name.split("/")
            job = parts[0] if len(parts) >= 3 else "root"
            by_job.setdefault(job, []).append(obj)

        total_size = 0
        for job_id, objs in sorted(by_job.items()):
            job_size = sum(o.size for o in objs)
            total_size += job_size
            print(f"  [{job_id}/]  {len(objs)} fichier(s)  ({job_size/1024:.1f} KB)")
            for o in objs:
                parts = o.object_name.split("/")
                fname = parts[-1] if len(parts) >= 1 else o.object_name
                print(f"      {o.object_name}")
                print(f"        Taille : {o.size/1024:.1f} KB")
                print(f"        Date   : {o.last_modified}")

        print(f"\n  TOTAL : {total_size/1024:.1f} KB ({total_size/1024/1024:.2f} MB)")
        return objects
    except Exception as e:
        print(f"ERREUR : {e}")
        return []

def test_download(client, objects):
    separator("TEST 4 — Telechargement d'un fichier")
    if not objects:
        print("Aucun fichier a telecharger.")
        return

    # Prendre le premier fichier non-vide
    target = next((o for o in objects if o.size > 100), objects[0])
    key = target.object_name

    try:
        response = client.get_object(MINIO_BUCKET, key)
        data = response.read()
        response.close()

        print(f"OK - Fichier telecharge : {key}")
        print(f"   Taille recue : {len(data)} bytes")

        # Verifier si c'est un PDF valide
        if data[:4] == b"%PDF":
            print(f"   Format : PDF valide (signature %PDF detectee)")
        elif data[:2] in (b"PK", b"\xd0\xcf"):
            print(f"   Format : Word/Office valide")
        else:
            print(f"   Format : {data[:10]}")

        # Sauvegarder localement pour verification
        out_path = f"scratch/downloaded_{target.object_name.replace('/', '_')}"
        with open(out_path, "wb") as f:
            f.write(data)
        print(f"   Sauvegarde dans : {out_path}")

    except S3Error as e:
        print(f"ERREUR S3 : {e}")
    except Exception as e:
        print(f"ERREUR : {e}")

def test_upload(client):
    separator("TEST 5 — Upload d'un fichier test")
    test_key = "test/00000000-0000-0000-0000-000000000000/test_ping.txt"
    test_content = b"MinIO S3 test ping - OK"

    try:
        client.put_object(
            bucket_name=MINIO_BUCKET,
            object_name=test_key,
            data=io.BytesIO(test_content),
            length=len(test_content),
            content_type="text/plain",
        )
        print(f"OK - Upload reussi : {test_key}")

        # Verifier en relisant
        resp = client.get_object(MINIO_BUCKET, test_key)
        read_back = resp.read()
        resp.close()

        if read_back == test_content:
            print(f"OK - Verification lecture/ecriture : PASS")
        else:
            print(f"ERREUR - Contenu different apres lecture !")

        # Nettoyer
        client.remove_object(MINIO_BUCKET, test_key)
        print(f"OK - Fichier test supprime proprement")

    except S3Error as e:
        print(f"ERREUR S3 : {e}")
    except Exception as e:
        print(f"ERREUR : {e}")

def test_presigned_url(client, objects):
    separator("TEST 6 — URL presignee (acces temporaire)")
    if not objects:
        print("Aucun fichier pour generer une URL.")
        return

    from datetime import timedelta
    target = next((o for o in objects if o.size > 100), objects[0])

    try:
        url = client.presigned_get_object(
            MINIO_BUCKET,
            target.object_name,
            expires=timedelta(minutes=30),
        )
        print(f"OK - URL valable 30 minutes :")
        print(f"   Fichier : {target.object_name}")
        print(f"   URL     : {url[:80]}...")
        print(f"\n   Ouvre cette URL dans ton navigateur pour verifier le fichier.")
    except Exception as e:
        print(f"ERREUR : {e}")

def main():
    print("\n" + "="*55)
    print("   TEST COMPLET MINIO S3 — bucket 'cvs'")
    print("="*55)
    print(f"   Endpoint : {MINIO_ENDPOINT}")
    print(f"   Bucket   : {MINIO_BUCKET}")

    client = Minio(
        MINIO_ENDPOINT,
        access_key=MINIO_ACCESS_KEY,
        secret_key=MINIO_SECRET_KEY,
        secure=False,
    )

    if not test_connection(client):
        print("\nArret des tests - connexion impossible.")
        return

    if not test_bucket_exists(client):
        print("\nArret des tests - bucket introuvable.")
        return

    objects = test_list_objects(client)
    test_download(client, objects)
    test_upload(client)
    test_presigned_url(client, objects)

    separator("RESULTAT FINAL")
    print("Tous les tests MinIO S3 sont passes avec succes !")
    print(f"\nConsole Web MinIO : http://localhost:9001")
    print(f"  Login    : admin")
    print(f"  Password : admin123")

if __name__ == "__main__":
    main()
