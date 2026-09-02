import logging
import os
import requests
from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse, Gather, Dial, Record

logger = logging.getLogger(__name__)

class TwilioService:
    def __init__(self):
        self.account_sid = os.getenv("TWILIO_ACCOUNT_SID")
        self.auth_token = os.getenv("TWILIO_AUTH_TOKEN")
        self.phone_number = os.getenv("TWILIO_PHONE_NUMBER")
        
        if self.account_sid and self.auth_token:
            self.client = Client(self.account_sid, self.auth_token)
        else:
            self.client = None
            logger.warning("TWILIO_ACCOUNT_SID ou TWILIO_AUTH_TOKEN manquant. Le client Twilio n'est pas initialisé.")

    def generate_welcome_twiml(self, handle_consent_url: str) -> str:
        """
        Génère le TwiML pour accueillir l'appelant et demander le consentement
        pour l'enregistrement.
        """
        response = VoiceResponse()
        
        gather = Gather(num_digits=1, action=handle_consent_url, method="POST", timeout=10)
        gather.say("Bonjour. Cet entretien téléphonique sera enregistré pour être analysé par notre intelligence artificielle. Pour accepter l'enregistrement, tapez 1. Pour refuser, tapez 2.", language="fr-FR")
        
        response.append(gather)
        
        # Si la personne ne tape rien
        response.say("Nous n'avons pas reçu de réponse. L'entretien ne sera pas enregistré. Un instant s'il vous plaît.", language="fr-FR")
        response.redirect(handle_consent_url + "?Digits=2", method="POST")
        
        return str(response)

    def generate_consent_twiml(self, digits: str, recording_done_url: str, recruiter_phone: str = None) -> str:
        """
        Génère le TwiML suite au choix de l'utilisateur (1 = enregistrer, 2 = ne pas enregistrer).
        Si recruiter_phone est fourni, l'appel sera routé vers ce numéro.
        """
        response = VoiceResponse()
        
        if digits == '1':
            response.say("Merci. L'enregistrement commence maintenant.", language="fr-FR")
            # Commencer l'enregistrement
            # max_length en secondes (ex: 3600 = 1h), playBeep pour prévenir
            # On utilise <Record> si on voulait juste qu'il laisse un message vocal.
            # Mais si c'est un appel à deux, il faut utiliser <Dial record="record-from-answer-dual">.
            # Comme c'est un entretien, on va transférer l'appel au recruteur.
            if recruiter_phone:
                dial = Dial(record="record-from-answer-dual", recording_status_callback=recording_done_url, recording_status_callback_method="POST")
                dial.number(recruiter_phone)
                response.append(dial)
            else:
                # Fallback : si pas de numéro de recruteur (bot IA vocal par ex)
                # On utilise Record pour enregistrer ses réponses
                response.record(action=recording_done_url, method="POST", max_length=3600, play_beep=True)
        else:
            response.say("D'accord. L'entretien ne sera pas enregistré.", language="fr-FR")
            if recruiter_phone:
                dial = Dial()
                dial.number(recruiter_phone)
                response.append(dial)
                
        return str(response)

    def download_recording(self, recording_url: str, output_path: str) -> bool:
        """
        Télécharge le fichier audio MP3 ou WAV depuis l'URL de Twilio.
        Nécessite l'authentification HTTP Basic avec l'Account SID et le Auth Token.
        """
        if not self.account_sid or not self.auth_token:
            logger.error("Impossible de télécharger l'enregistrement : identifiants Twilio manquants.")
            return False
            
        try:
            # Twilio retourne souvent du WAV par défaut si on n'ajoute pas .mp3
            # L'URL fournie par le webhook pointe souvent sur l'API Twilio
            # Utilisation de .mp3 à la fin de l'URL permet parfois d'avoir un fichier plus petit
            if not recording_url.endswith(".mp3") and not recording_url.endswith(".wav"):
                recording_url += ".mp3"
                
            response = requests.get(recording_url, auth=(self.account_sid, self.auth_token), stream=True)
            response.raise_for_status()
            
            with open(output_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            logger.info(f"Enregistrement téléchargé avec succès : {output_path}")
            return True
        except Exception as e:
            logger.error(f"Erreur lors du téléchargement de l'enregistrement Twilio : {e}")
            return False
