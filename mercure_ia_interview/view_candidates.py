import sys
import os
from sqlalchemy import text

# Ajout du dossier courant pour pouvoir importer l'application
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app.core.database import SessionLocal

def view_candidates():
    print("=" * 80)
    print(f"{'ID Candidat':<40} | {'Nom':<15} | {'ATS Score':<10} | {'AI Score'}")
    print("=" * 80)
    
    db = SessionLocal()
    try:
        # Requête SQL pour récupérer les CV avec leurs scores
        query = text("""
            SELECT candidate_id, sender_name, ats_score, ai_score 
            FROM candidate_records 
            ORDER BY created_at DESC 
            LIMIT 10
        """)
        
        results = db.execute(query).fetchall()
        
        for row in results:
            # Traitement des valeurs nulles éventuelles
            nom = row.sender_name if row.sender_name else "Inconnu"
            ats = f"{row.ats_score}%" if row.ats_score is not None else "N/A"
            ai = f"{row.ai_score}%" if row.ai_score is not None else "N/A"
            
            print(f"{str(row.candidate_id):<40} | {nom:<15} | {ats:<10} | {ai}")
            
    except Exception as e:
        print(f"Erreur lors de la lecture : {e}")
    finally:
        db.close()
    print("=" * 80)

if __name__ == "__main__":
    view_candidates()
