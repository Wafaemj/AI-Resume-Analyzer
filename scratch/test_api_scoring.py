import requests
from minio import Minio
import io

def test_scoring_api():
    print("1. Connexion à MinIO pour récupérer un CV de test...")
    client = Minio("localhost:9000", access_key="admin", secret_key="admin123", secure=False)
    
    # Trouver le premier objet PDF
    objects = list(client.list_objects("cvs", recursive=True))
    pdf_obj = next((obj for obj in objects if obj.object_name.endswith('.pdf')), None)
    
    if not pdf_obj:
        print("Erreur : Aucun fichier PDF trouvé dans MinIO (bucket 'cvs').")
        return
        
    print(f"   CV trouvé : {pdf_obj.object_name}")
    
    # Télécharger le fichier en mémoire
    response = client.get_object("cvs", pdf_obj.object_name)
    file_bytes = response.read()
    response.close()
    response.release_conn()
    
    print("2. Préparation de la requête pour /v1/score_candidate...")
    url = "http://localhost:8000/v1/score_candidate"
    
    # Une description de poste bidon pour tester le matching
    job_description = """
    Nous recherchons un développeur backend avec de l'expérience en Python, FastAPI et Docker.
    Le candidat idéal devrait être capable de créer des APIs REST performantes et avoir une 
    bonne connaissance des bases de données comme PostgreSQL.
    """
    
    # On envoie un format multipart/form-data
    files = {
        'resume_file': ('test_cv.pdf', file_bytes, 'application/pdf')
    }
    data = {
        'job_description': job_description,
        'job_title': 'Développeur Backend Python',
        'sender_name': 'Candidat Test',
        'sender_email': 'test@candidat.com'
    }
    
    print("3. Envoi de la requête à l'API de scoring (cela peut prendre quelques secondes pour l'IA)...")
    res = requests.post(url, files=files, data=data)
    
    print(f"\nStatus Code : {res.status_code}")
    if res.status_code == 200:
        result = res.json()
        print("\n=== RÉSULTAT DU SCORING ===")
        print(f"Candidat ID sauvegardé : {result.get('candidate_id')}")
        print(f"Score ATS (BERT)       : {result.get('ats_similarity_score_percentage')}%")
        print(f"Score IA (Groq)        : {result.get('ai_average_score_percentage')}%")
        print("\n=== RAPPORT IA ===")
        print(result.get('ai_analysis_report'))
    else:
        print("\nErreur de l'API:")
        print(res.text)

if __name__ == "__main__":
    test_scoring_api()
