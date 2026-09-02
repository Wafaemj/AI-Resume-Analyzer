import os
import json
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/calendar"]

def main():
    creds_path = "credentials.json"
    token_path = "token.json"
    
    if not os.path.exists(creds_path):
        print(f"Erreur: Le fichier {creds_path} est introuvable. Veuillez le télécharger depuis Google Cloud Console.")
        return

    print("Démarrage du flux d'authentification Google...")
    print("Une fenêtre de navigateur va s'ouvrir pour vous demander d'autoriser l'application.")
    flow = InstalledAppFlow.from_client_secrets_file(creds_path, SCOPES)
    creds = flow.run_local_server(port=8080)
    
    # Save the credentials for the next run
    with open(token_path, "w") as token:
        token.write(creds.to_json())
        print(f"\nSuccès ! Le fichier {token_path} a été généré avec succès.")

if __name__ == "__main__":
    main()
