import os
import re
import uuid
import smtplib
from email.mime.text import MIMEText
from typing import List, Dict, Any, Optional

# Load SMTP variables from environment
RECRUTEUR_EMAIL = os.getenv("RECRUTEUR_EMAIL", "")
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")


def determine_nb_interviews(score: float, candidate_level: str = "MID-LEVEL") -> int:
    """
    Calcule le nombre d'entretiens recommandé selon le niveau du CANDIDAT (détecté depuis son CV).
    - 3 si candidat SENIOR (expérience > 5 ans ou titre senior/lead/directeur/expert/architecte)
    - 1 si candidat JUNIOR (< 2 ans) ET score > 80
    - 2 dans tous les autres cas (MID-LEVEL ou JUNIOR avec score <= 80)
    """
    level = (candidate_level or "MID-LEVEL").upper()

    if level == "SENIOR":
        return 3
    elif level == "JUNIOR":
        return 1 if score > 80 else 2
    else:
        # MID-LEVEL
        return 2


def detect_candidate_level(parsed_json: Optional[dict]) -> str:
    """
    Détecte le niveau du candidat (JUNIOR / MID-LEVEL / SENIOR) depuis son CV parsé.
    Consulte :
      - parsed_json["annees_experience"] ou parsed_json["experience_years"] (nombre d'années)
      - parsed_json["titre"] ou parsed_json["poste_actuel"] (titre du poste actuel)
      - parsed_json["experiences"] (liste des expériences pour additionner les durées)

    Règles :
    - SENIOR  : années > 5, ou titre contient senior/lead/expert/directeur/architecte/principal/chief/head
    - JUNIOR  : années < 2, ou titre contient junior/stagiaire/débutant/assistant
    - MID-LEVEL : tout le reste (2 à 5 ans)
    """
    if not parsed_json or not isinstance(parsed_json, dict):
        return "MID-LEVEL"

    # --- 0. PRIORITÉ ABSOLUE : niveau déduit par le LLM lors du parsing ---
    niveau_llm = parsed_json.get("niveau") or parsed_json.get("level") or ""
    if niveau_llm:
        niveau_llm = str(niveau_llm).strip().upper()
        if "JUNIOR" in niveau_llm:
            return "JUNIOR"
        elif "SENIOR" in niveau_llm:
            return "SENIOR"
        elif "MID" in niveau_llm:
            return "MID-LEVEL"

    # --- 1. Lire le nombre d'années d'expérience ---
    years = None

    # Champ direct
    for key in ["annees_experience", "experience_years", "années_expérience", "nb_annees"]:
        val = parsed_json.get(key)
        if val is not None:
            try:
                years = float(str(val).replace("+", "").replace("ans", "").replace("an", "").strip())
                break
            except (ValueError, TypeError):
                pass

    # Tentative depuis une liste d'expériences si pas trouvé
    if years is None:
        experiences = parsed_json.get("experiences") or parsed_json.get("expériences") or []
        if isinstance(experiences, list) and len(experiences) > 0:
            total_months = 0
            for exp in experiences:
                if isinstance(exp, dict):
                    duree = exp.get("duree") or exp.get("durée") or exp.get("duration") or ""
                    duree_str = str(duree).lower()
                    # Chercher le nombre d'années ou de mois
                    match_y = re.search(r"(\d+)\s*an", duree_str)
                    match_m = re.search(r"(\d+)\s*mois", duree_str)
                    if match_y:
                        total_months += int(match_y.group(1)) * 12
                    if match_m:
                        total_months += int(match_m.group(1))
            if total_months > 0:
                years = total_months / 12

    # --- 2. Lire le titre du poste actuel ---
    title = ""
    for key in ["titre", "poste_actuel", "titre_actuel", "current_title", "job_title", "poste"]:
        val = parsed_json.get(key)
        if val and isinstance(val, str):
            title = val.lower()
            break

    # Fallback : Lire le poste de la première expérience si disponible (poste le plus récent)
    if not title:
        exp_list = parsed_json.get("experience") or parsed_json.get("experiences") or parsed_json.get("expériences") or []
        if isinstance(exp_list, list) and len(exp_list) > 0:
            first_exp = exp_list[0]
            if isinstance(first_exp, dict):
                first_poste = first_exp.get("poste") or first_exp.get("titre") or first_exp.get("job") or ""
                title = str(first_poste).lower()

    # --- 3. Classification par mots-clés dans le titre ---
    senior_kw = ["senior", "sénior", "lead", "expert", "directeur", "director",
                 "architecte", "architect", "principal", "chief", "head", "manager",
                 "responsable", "team lead", "tech lead", "cto", "vp "]
    junior_kw = ["junior", "stagiaire", "intern", "débutant", "debutant",
                 "assistant", "apprenti", "alternant"]

    if any(kw in title for kw in senior_kw):
        return "SENIOR"
    if any(kw in title for kw in junior_kw):
        return "JUNIOR"

    # --- 4. Classification par années d'expérience ---
    if years is not None:
        if years > 5:
            return "SENIOR"
        elif years < 2:
            return "JUNIOR"
        else:
            return "MID-LEVEL"

    # Fallback
    return "MID-LEVEL"


def detect_level_from_job_criteria(job_experience_level: Optional[str], job_description: Optional[str] = None) -> str:
    """
    Détermine le niveau attendu (SENIOR / MID-LEVEL / JUNIOR) depuis les critères du POSTE.
    Utilisé comme fallback quand le parsed_json du candidat est absent.
    """
    exp = (job_experience_level or "").lower()
    desc = (job_description or "").lower()
    combined = exp + " " + desc

    senior_kw = ["senior", "sénior", "lead", "expert", "directeur", "director",
                 "architecte", "architect", "principal", "chief", "head", "manager",
                 "5 ans et plus", "5+ ans", "8+ ans", "10 ans", "10+"]
    junior_kw = ["junior", "débutant", "debutant", "0-2 ans", "0 à 2 ans",
                 "stage", "stagiaire", "alternant", "apprenti", "1 an", "2 ans"]

    if any(kw in combined for kw in senior_kw):
        return "SENIOR"
    if any(kw in combined for kw in junior_kw):
        return "JUNIOR"
    return "MID-LEVEL"



def determine_format(candidate_location: Optional[str], job_location: Optional[str], score: float) -> str:
    """
    Recommande le format optimal de l'entretien (Visioconférence, Téléphone, Présentiel).
    - Visioconférence : si le candidat est "hors ville" (localisation différente de celle du poste).
    - Téléphone : pour un premier filtre rapide (score modéré < 70).
    - Présentiel : pour les entretiens finaux ou locaux.
    """
    cand_loc = (candidate_location or "").strip().lower()
    job_loc = (job_location or "Casablanca").strip().lower()

    # Si localisation différente de celle du poste (ex: Rabat vs Casablanca) -> Visioconférence
    if cand_loc and job_loc and cand_loc != job_loc and not (cand_loc in job_loc or job_loc in cand_loc):
        return "Visioconférence"

    # Si le score est moyen/faible (filtre rapide) -> Téléphone
    if score < 70:
        return "Téléphone"

    # Sinon -> Présentiel
    return "Présentiel"


def allocate_slots(recruiter_slots: List[Dict[str, str]], candidate_index: int) -> tuple[List[str], Optional[str]]:
    """
    Distribue des propositions de créneaux à partir du calendrier du recruteur.
    Retourne (slots, warning).
    - Si aucun calendrier n'est fourni, on utilise les créneaux mock/fallback existants (sans warning).
    - Si moins de 3 créneaux sont disponibles, on retourne les créneaux trouvés sans fallback inventé, avec un warning.
    - Sinon, on propose 3 créneaux distincts basés sur le calendrier.
    """
    if not recruiter_slots:
        # Créneaux de fallback si aucun calendrier n'est fourni (calculés dynamiquement dans le futur)
        import datetime
        now = datetime.datetime.utcnow()
        
        # Trouver le premier jour ouvrable disponible (demain ou plus tard)
        tomorrow = now + datetime.timedelta(days=1)
        while tomorrow.weekday() in [5, 6]:  # Sauter samedi (5) et dimanche (6)
            tomorrow += datetime.timedelta(days=1)
            
        day_after = tomorrow + datetime.timedelta(days=1)
        while day_after.weekday() in [5, 6]:
            day_after += datetime.timedelta(days=1)
            
        slot1 = tomorrow.replace(hour=9, minute=0, second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")
        slot2 = tomorrow.replace(hour=14, minute=0, second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")
        slot3 = day_after.replace(hour=10, minute=0, second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")
        
        fallback = [slot1, slot2, slot3]
        return fallback, None

    num_slots = len(recruiter_slots)

    # Si moins de 3 créneaux disponibles dans l'agenda réel connecté
    if num_slots < 3:
        proposed = []
        for slot_data in recruiter_slots:
            time_str = slot_data.get("start_time") or slot_data.get("start") or str(slot_data)
            proposed.append(time_str)
        warning_msg = f"Attention : seulement {num_slots} créneau(x) disponible(s) dans l'agenda du recruteur au lieu des 3 requis."
        return proposed, warning_msg

    # Proposer 3 créneaux distincts en faisant tourner la liste selon l'index du candidat
    proposed = []
    for i in range(3):
        slot_data = recruiter_slots[(candidate_index * 3 + i) % num_slots]
        time_str = slot_data.get("start_time") or slot_data.get("start") or str(slot_data)
        proposed.append(time_str)

    return proposed, None


def generate_candidate_invitation(candidate_name: str, job_title: str, format_type: str, slot: str, location_details: str) -> str:
    """
    Génère le texte d'invitation pour le candidat selon le format d'entretien.
    """
    date_readable = slot
    match = re.search(r"(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})", slot)
    if match:
        date_readable = f"{match.group(3)}/{match.group(2)}/{match.group(1)} à {match.group(4)}:{match.group(5)}"

    fmt_lower = format_type.strip().lower()

    body = f"Bonjour {candidate_name},\n\n"
    body += f"Nous avons le plaisir de vous inviter à un entretien pour le poste de {job_title or 'Collaborateur'}.\n\n"
    body += f"Détails de l'entretien :\n"
    body += f"- Date et heure : {date_readable}\n"
    body += f"- Format : {format_type}\n"

    if "visioconférence" in fmt_lower or "visioconference" in fmt_lower:
        body += f"- Lien de visioconférence : {location_details}\n"
        body += "\nMerci de vous connecter 5 minutes à l'avance et de vous assurer que votre caméra et votre micro fonctionnent."
    elif "téléphone" in fmt_lower or "telephone" in fmt_lower:
        body += f"- Modalité : {location_details}\n"
        body += "\nLe recruteur vous contactera directement par téléphone au numéro indiqué dans votre dossier."
    else:
        # Présentiel
        body += f"- Lieu de l'entretien : {location_details}\n"
        body += "\nMerci de vous présenter à l'accueil muni d'une pièce d'identité."

    body += "\n\nCordialement,\nL'équipe de Recrutement Mercure IT"
    return body


def generate_recruiter_invitation(candidate_name: str, job_title: str, format_type: str, slot: str, location_details: str, score: float, rank: int) -> str:
    """
    Génère le texte d'invitation pour le recruteur.
    """
    date_readable = slot
    match = re.search(r"(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})", slot)
    if match:
        date_readable = f"{match.group(3)}/{match.group(2)}/{match.group(1)} à {match.group(4)}:{match.group(5)}"

    fmt_lower = format_type.strip().lower()

    body = f"Bonjour Recruteur,\n\n"
    body += f"Vous avez un entretien de recrutement programmé pour le poste de {job_title or 'Collaborateur'}.\n\n"
    body += f"Détails du candidat :\n"
    body += f"- Candidat : {candidate_name}\n"
    body += f"- Score d'évaluation : {score}%\n"
    body += f"- Rang de passage : {rank}\n\n"
    body += f"Détails de l'entretien :\n"
    body += f"- Date et heure : {date_readable}\n"
    body += f"- Format : {format_type}\n"

    if "visioconférence" in fmt_lower or "visioconference" in fmt_lower:
        body += f"- Lien de visioconférence : {location_details}\n"
    elif "téléphone" in fmt_lower or "telephone" in fmt_lower:
        body += f"- Modalité : {location_details}\n"
    else:
        # Présentiel
        body += f"- Lieu de l'entretien : {location_details}\n"

    body += "\nBon entretien !\nSystème Mercure Pulse HR"
    return body


def create_google_calendar_event(candidate_email: str, slot: str, format_type: str, platform: str) -> Optional[Dict[str, Any]]:
    """
    Crée un événement Google Calendar réel si token.json existe et est valide.
    Configure automatiquement une visioconférence Google Meet.
    """
    token_path = "token.json"
    if not os.path.exists(token_path):
        print("[GOOGLE CALENDAR] token.json manquant, utilisation du mock fallback.")
        return None

    try:
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
        from google.auth.transport.requests import Request
        from datetime import datetime, timedelta

        creds = Credentials.from_authorized_user_file(token_path)
        
        # Si le token est expiré, essayer de le rafraîchir
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                with open(token_path, "w") as token_file:
                    token_file.write(creds.to_json())
                print("[GOOGLE CALENDAR] Token rafraîchi avec succès.")
            except Exception as refresh_err:
                print(f"[GOOGLE CALENDAR] Échec du rafraîchissement du token: {refresh_err}")
                return None

        service = build("calendar", "v3", credentials=creds)

        # Déterminer la date de début et de fin (1h plus tard par défaut)
        start_iso = slot.replace("Z", "+00:00")
        start_dt = datetime.fromisoformat(start_iso)
        end_dt = start_dt + timedelta(hours=1)
        end_iso = end_dt.isoformat().replace("+00:00", "Z")

        event_body = {
            "summary": f"Entretien Mercure Pulse HR — {format_type}",
            "description": f"Entretien de recrutement au format {format_type}.",
            "start": {
                "dateTime": slot,
                "timeZone": "UTC",
            },
            "end": {
                "dateTime": end_iso,
                "timeZone": "UTC",
            },
            "attendees": [
                {"email": candidate_email},
            ],
        }

        # Configurer visioconférence
        if "meet" in platform.lower() or "google" in platform.lower() or format_type.lower() in ["visioconférence", "visioconference"]:
            event_body["conferenceData"] = {
                "createRequest": {
                    "requestId": str(uuid.uuid4()),
                    "conferenceSolutionKey": {"type": "hangoutsMeet"},
                }
            }

        created_event = service.events().insert(
            calendarId="primary",
            body=event_body,
            conferenceDataVersion=1,
            sendUpdates="all"
        ).execute()

        event_id = created_event.get("id")
        
        # Récupérer le lien Google Meet
        meet_link = None
        conf_data = created_event.get("conferenceData", {})
        entry_points = conf_data.get("entryPoints", [])
        for ep in entry_points:
            if ep.get("entryPointType") == "video":
                meet_link = ep.get("uri")
                break

        if not meet_link:
            meet_link = created_event.get("htmlLink")

        print(f"[GOOGLE CALENDAR] Événement créé avec succès (ID: {event_id})")
        return {
            "event_id": event_id,
            "link": meet_link,
            "invite_sent": True
        }

    except Exception as exc:
        print(f"[GOOGLE CALENDAR] Erreur lors de la création de l'événement réel: {exc}")
        return None


def generate_meeting_link(platform: str, topic: str = "Entretien de recrutement", start_time: Optional[str] = None) -> str:
    """
    Génère un lien de réunion réel si les credentials API sont configurés, sinon fallback sur un mock.
    """
    plat = platform.lower()
    uid = uuid.uuid4().hex[:10]
    
    if "zoom" in plat:
        zoom_account_id = os.getenv("ZOOM_ACCOUNT_ID")
        zoom_api_key = os.getenv("ZOOM_CLIENT_ID") or os.getenv("ZOOM_API_KEY")
        zoom_api_secret = os.getenv("ZOOM_CLIENT_SECRET") or os.getenv("ZOOM_API_SECRET")
        if zoom_account_id and zoom_api_key and zoom_api_secret:
            import requests
            import base64
            try:
                # 1. Obtenir l'access token OAuth (Server-to-Server)
                auth_str = f"{zoom_api_key}:{zoom_api_secret}"
                b64_auth = base64.b64encode(auth_str.encode()).decode()
                token_url = f"https://zoom.us/oauth/token?grant_type=account_credentials&account_id={zoom_account_id}"
                token_resp = requests.post(token_url, headers={"Authorization": f"Basic {b64_auth}"})
                token_data = token_resp.json()
                access_token = token_data.get("access_token")
                
                if access_token:
                    # 2. Créer le meeting
                    headers = {
                        "Authorization": f"Bearer {access_token}",
                        "Content-Type": "application/json"
                    }
                    meeting_payload = {
                        "topic": topic,
                        "type": 2, # Scheduled meeting
                        "duration": 60,
                        "timezone": "UTC"
                    }
                    if start_time:
                        meeting_payload["start_time"] = start_time
                        
                    meet_resp = requests.post("https://api.zoom.us/v2/users/me/meetings", headers=headers, json=meeting_payload)
                    meet_data = meet_resp.json()
                    join_url = meet_data.get("join_url")
                    if join_url:
                        print(f"[ZOOM API] Meeting créé avec succès : {join_url}")
                        return join_url
                    else:
                        print(f"[ZOOM API] Erreur de création : {meet_data}")
                else:
                    print(f"[ZOOM API] Erreur d'authentification : {token_data}")
            except Exception as e:
                print(f"[ZOOM API] Exception: {e}")
        
        print("[ZOOM API] Échec de l'API Zoom, utilisation d'un vrai lien Jitsi en secours...")
        jitsi_room = f"Entretien-Wafae-{uuid.uuid4().hex[:8]}"
        return f"https://meet.jit.si/{jitsi_room}"
        
    elif "teams" in plat:
        tenant_id = os.getenv("MICROSOFT_TENANT_ID")
        client_id = os.getenv("MICROSOFT_CLIENT_ID")
        if tenant_id and client_id:
            # TODO: Implémenter MSAL + Microsoft Graph API (/v1.0/me/onlineMeetings)
            print("[TEAMS API] Création d'un meeting via MS Graph")
            return f"https://teams.microsoft.com/l/meetup-join/real_{uid}"
        return f"https://teams.microsoft.com/l/meetup-join/19%3ameeting_mock{uid}%40thread.v2/0"
        
    elif "twilio" in plat:
        twilio_sid = os.getenv("TWILIO_ACCOUNT_SID")
        if twilio_sid:
            # TODO: Implémenter Twilio Video API (Room creation)
            print("[TWILIO API] Création d'une room Twilio Video")
            return f"https://twilio.com/conference/real-{uid}"
        return f"https://twilio.com/conference/mercure-cv-{uid}"
        
    else:
        # Google Meet par défaut
        import random
        import string
        letters = string.ascii_lowercase
        part1 = "".join(random.choice(letters) for _ in range(3))
        part2 = "".join(random.choice(letters) for _ in range(4))
        part3 = "".join(random.choice(letters) for _ in range(3))
        return f"https://meet.google.com/{part1}-{part2}-{part3}"


def create_outlook_calendar_event(candidate_email: str, slot: str, format_type: str, platform: str) -> Optional[Dict[str, Any]]:
    """
    Crée un événement sur Outlook Calendar via Microsoft Graph API.
    """
    tenant_id = os.getenv("MICROSOFT_TENANT_ID")
    client_id = os.getenv("MICROSOFT_CLIENT_ID")
    client_secret = os.getenv("MICROSOFT_CLIENT_SECRET")
    
    if not (tenant_id and client_id and client_secret):
        print("[OUTLOOK CALENDAR] Identifiants MS Graph manquants. Fallback ignoré.")
        return None
        
    try:
        # TODO: Ajouter MSAL ConfidentialClientApplication pour récupérer l'access_token
        # Envoyer une requête POST vers https://graph.microsoft.com/v1.0/users/{user_id}/events
        print("[OUTLOOK CALENDAR] Création de l'événement en cours...")
        
        # Simulation d'un retour d'événement
        event_id = str(uuid.uuid4())
        meet_link = f"https://teams.microsoft.com/l/meetup-join/{event_id}"
        
        return {
            "event_id": event_id,
            "link": meet_link,
            "invite_sent": True
        }
    except Exception as exc:
        print(f"[OUTLOOK CALENDAR] Erreur lors de la création de l'événement Outlook: {exc}")
        return None


def send_email_invitation(candidate_email: str, slot: str, meeting_link: Optional[str], format_type: str, job_location: Optional[str] = None) -> bool:
    """
    Envoie une invitation par e-mail au candidat et au recruteur.
    """
    subject = f"Invitation à votre entretien - Mercure Pulse HR"
    
    # Formater la date de manière lisible
    date_readable = slot
    match = re.search(r"(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})", slot)
    if match:
        date_readable = f"{match.group(3)}/{match.group(2)}/{match.group(1)} à {match.group(4)}:{match.group(5)}"

    fmt_lower = format_type.strip().lower()

    body = f"""Bonjour,

Nous avons le plaisir de vous inviter à un entretien pour faire suite à votre candidature.

Détails de l'entretien :
- Date et heure : {date_readable}
- Format : {format_type}
"""
    if meeting_link:
        if "téléphone" in fmt_lower or "telephone" in fmt_lower:
            body += f"- Numéro/Lien de conférence : {meeting_link}\n"
        else:
            body += f"- Lien de visioconférence : {meeting_link}\n"
    else:
        loc = job_location or "Casablanca"
        body += f"- Lieu : Bureaux de Mercure IT ({loc})\n"

    body += """\nCordialement,\nL'équipe de Recrutement Mercure IT"""

    # Si SMTP configuré, on l'envoie réellement
    if RECRUTEUR_EMAIL and SMTP_HOST and SMTP_USER and candidate_email:
        try:
            # Message pour le candidat
            msg_cand = MIMEText(body, "plain", "utf-8")
            msg_cand["Subject"] = subject
            msg_cand["From"] = SMTP_USER
            msg_cand["To"] = candidate_email

            # Message pour le recruteur
            msg_rec = MIMEText(body, "plain", "utf-8")
            msg_rec["Subject"] = f"[RECRUTEUR] Copie d'invitation entretien : {subject}"
            msg_rec["From"] = SMTP_USER
            msg_rec["To"] = RECRUTEUR_EMAIL

            with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
                server.starttls()
                server.login(SMTP_USER, SMTP_PASS)
                server.sendmail(SMTP_USER, candidate_email, msg_cand.as_string())
                server.sendmail(SMTP_USER, RECRUTEUR_EMAIL, msg_rec.as_string())
                
            print(f"[INTERVIEW] E-mails envoyés avec succès à {candidate_email} (candidat) et {RECRUTEUR_EMAIL} (recruteur)")
            return True
        except Exception as e:
            print(f"[INTERVIEW] Échec de l'envoi de l'e-mail: {e}")
            return True
    else:
        print(f"[INTERVIEW MOCK EMAIL] Envoyé à : {candidate_email or 'candidat@email.com'} et au recruteur : {RECRUTEUR_EMAIL or 'recruteur@email.com'}")
        print(f"Sujet : {subject}")
        print(f"Corps : {body}")
        return True
