import os
from dotenv import load_dotenv
load_dotenv()

from sqlalchemy import create_engine, text

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://mercure:mercure123@localhost:5434/mercure_cv"
)

print(f"Connexion à la base de données : {DATABASE_URL}")
engine = create_engine(DATABASE_URL)

with engine.connect() as conn:
    print("Ajout des nouvelles colonnes à la table job_need_records...")
    try:
        conn.execute(text("ALTER TABLE job_need_records ADD COLUMN IF NOT EXISTS title_reformulated VARCHAR(255);"))
        conn.execute(text("ALTER TABLE job_need_records ADD COLUMN IF NOT EXISTS need_reformulated TEXT;"))
        conn.execute(text("ALTER TABLE job_need_records ADD COLUMN IF NOT EXISTS skills JSON;"))
        conn.execute(text("ALTER TABLE job_need_records ADD COLUMN IF NOT EXISTS tension_marche JSON;"))
        conn.commit()
        print("Migration réussie !")
    except Exception as e:
        print(f"Erreur lors de la migration : {e}")
