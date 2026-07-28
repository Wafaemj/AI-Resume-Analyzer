from app.db.session import SessionLocal
from app.db.models import JobNeedRecord

print("Connexion au DB...")
db = SessionLocal()
try:
    print("Execution query...")
    count = db.query(JobNeedRecord).count()
    print(f"Succès ! Nombre de besoins: {count}")
except Exception as e:
    print(f"Erreur: {e}")
finally:
    db.close()
