import os
import json
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

# Scopes requis pour l'API Google Calendar
SCOPES = ['https://www.googleapis.com/auth/calendar']

def generate_token():
    creds = None
    # Vérifie si le token.json existe déjà
    if os.path.exists('token.json'):
        try:
            with open('token.json', 'r', encoding='utf-8') as f:
                token_data = json.load(f)
            creds = Credentials(
                token=token_data.get('token'),
                refresh_token=token_data.get('refresh_token'),
                token_uri=token_data.get('token_uri'),
                client_id=token_data.get('client_id'),
                client_secret=token_data.get('client_secret'),
                scopes=token_data.get('scopes')
            )
        except Exception as e:
            print(f"Erreur de lecture de token.json : {e}")

    # S'il n'y a pas de credentials valides, demande à l'utilisateur de se connecter
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            print("Rafraîchissement du token existant...")
            creds.refresh(Request())
        else:
            if not os.path.exists('credentials.json'):
                print("❌ ERREUR: Le fichier 'credentials.json' est introuvable.")
                print("Veuillez télécharger vos identifiants OAuth depuis la Google Cloud Console et les placer dans ce dossier.")
                return

            print("Démarrage du flux d'authentification OAuth...")
            flow = InstalledAppFlow.from_client_secrets_file(
                'credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)

        # Sauvegarder les credentials pour la prochaine exécution
        print("Enregistrement du nouveau token.json...")
        token_data = {
            'token': creds.token,
            'refresh_token': creds.refresh_token,
            'token_uri': creds.token_uri,
            'client_id': creds.client_id,
            'client_secret': creds.client_secret,
            'scopes': creds.scopes
        }
        with open('token.json', 'w', encoding='utf-8') as f:
            json.dump(token_data, f, indent=2)
        
        print("✅ Succès ! Le fichier token.json a été généré.")

if __name__ == '__main__':
    generate_token()
