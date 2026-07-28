import os
from typing import Optional

try:
    from twilio.rest import Client
    HAS_TWILIO = True
except ImportError:
    class Client:
        pass
    HAS_TWILIO = False

# ── Configuration from environment ──────────────────────────────────────────
TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "").strip()
TWILIO_AUTH_TOKEN  = os.getenv("TWILIO_AUTH_TOKEN", "").strip()
TWILIO_PHONE_NUMBER = os.getenv("TWILIO_PHONE_NUMBER", "").strip()

def get_twilio_client() -> Optional[Client]:
    """
    Initialise et retourne le client Twilio si les identifiants sont présents.
    """
    if not HAS_TWILIO:
        return None
    if TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN:
        try:
            return Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
        except Exception as exc:
            print(f"[TWILIO] Échec d'initialisation du client : {exc}")
    return None

def send_sms(to_number: str, message: str) -> bool:
    """
    Envoie un SMS à un destinataire via Twilio.
    """
    client = get_twilio_client()
    if not client or not TWILIO_PHONE_NUMBER:
        print(f"[TWILIO MOCK SMS] (Clés absentes) Envoyé à {to_number} : {message}")
        return True

    try:
        # Assurer le format E.164 du numéro
        formatted_to = to_number.strip()
        if not formatted_to.startswith("+"):
            # Supposer un numéro marocain par défaut s'il commence par 0
            if formatted_to.startswith("0"):
                formatted_to = "+212" + formatted_to[1:]
            else:
                formatted_to = "+" + formatted_to

        client.messages.create(
            to=formatted_to,
            from_=TWILIO_PHONE_NUMBER,
            body=message
        )
        print(f"[TWILIO] SMS envoyé avec succès à {formatted_to}")
        return True
    except Exception as exc:
        print(f"[TWILIO] Erreur d'envoi du SMS à {to_number} : {exc}")
        return False

def make_call(to_number: str, record: bool = False, twiml_url: Optional[str] = None) -> Optional[str]:
    """
    Déclenche un appel sortant réel vers un numéro.
    Si 'record' est True, active l'enregistrement de l'appel.
    Retourne le Call SID si l'appel a été déclenché.
    """
    client = get_twilio_client()
    if not client or not TWILIO_PHONE_NUMBER:
        print(f"[TWILIO MOCK CALL] (Clés absentes) Appel vers {to_number} (Enregistrement={record})")
        return "mock-call-sid-12345"

    try:
        formatted_to = to_number.strip()
        if not formatted_to.startswith("+"):
            if formatted_to.startswith("0"):
                formatted_to = "+212" + formatted_to[1:]
            else:
                formatted_to = "+" + formatted_to

        # Par défaut, utiliser un TwiML simple de démonstration Twilio
        url_twiml = twiml_url or "http://demo.twilio.com/docs/voice.xml"

        call = client.calls.create(
            to=formatted_to,
            from_=TWILIO_PHONE_NUMBER,
            url=url_twiml,
            record=record
        )
        print(f"[TWILIO] Appel sortant initié vers {formatted_to} (Call SID: {call.sid})")
        return call.sid
    except Exception as exc:
        print(f"[TWILIO] Erreur d'appel vers {to_number} : {exc}")
        return None
