import requests
import os

SUPABASE_URL = "https://wluegarcldtnsxiqlaqd.supabase.co"
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_KEY", "sb_secret_PLACEHOLDER")
headers = {"apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}"}

r = requests.get(
    SUPABASE_URL + "/rest/v1/candidate_ingestions"
    "?select=id,sender_email,email_subject,filename,status,message_id,created_at"
    "&order=created_at.desc&limit=5",
    headers=headers,
    timeout=10,
)
data = r.json()

if not data:
    print("TABLE VIDE — aucune ligne en base.")
    print("Le workflow n8n n'a pas encore traite l'email.")
    print("Attends encore 2-3 minutes (polling max 5 min).")
else:
    print(f"{len(data)} ligne(s) en base :\n")
    for row in data:
        status = row.get("status", "?")
        icon = {"RECEIVED": "[RECEIVED]", "STORED": "[STORED OK]", "FAILED": "[FAILED]"}.get(status, "[?]")
        print(f"  {icon} Status   : {status}")
        print(f"     De      : {row.get('sender_email')}")
        print(f"     Sujet   : {row.get('email_subject')}")
        print(f"     Fichier : {row.get('filename')}")
        print(f"     MsgID   : {str(row.get('message_id', ''))[:40]}")
        print(f"     Cree    : {row.get('created_at')}")
        print()
