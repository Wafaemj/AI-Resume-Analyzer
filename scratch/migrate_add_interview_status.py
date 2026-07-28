"""
Migration M3.1 — Ajout de la colonne `status` à la table `interview_records`.

SQLAlchemy's create_all() ne modifie pas les tables existantes.
Ce script exécute directement le ALTER TABLE sur PostgreSQL.

Usage :
    python scratch/migrate_add_interview_status.py
"""
import os
import sys
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

# ── Charger les variables d'environnement ────────────────────────────────────
load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    print("[ERREUR] Variable DATABASE_URL manquante dans .env")
    sys.exit(1)

print(f"[MIGRATION] Connexion à : {DATABASE_URL[:40]}...")

engine = create_engine(DATABASE_URL)

MIGRATION_SQL = """
ALTER TABLE interview_records
ADD COLUMN IF NOT EXISTS status VARCHAR(50) DEFAULT 'PLANNED';
"""

try:
    with engine.connect() as conn:
        conn.execute(text(MIGRATION_SQL))
        conn.commit()
    print("[MIGRATION] OK - Colonne 'status' ajoutee (ou deja presente) dans 'interview_records'.")

    # Vérification
    with engine.connect() as conn:
        result = conn.execute(text("""
            SELECT column_name, data_type, column_default
            FROM information_schema.columns
            WHERE table_name = 'interview_records'
            ORDER BY ordinal_position;
        """))
        rows = result.fetchall()
        print("\n[MIGRATION] Colonnes actuelles de interview_records :")
        for row in rows:
            print(f"  - {row[0]} ({row[1]}) default={row[2]}")

except Exception as e:
    print(f"[MIGRATION] ERREUR : {e}")
    sys.exit(1)

print("\n[MIGRATION] Migration terminee avec succes.")
