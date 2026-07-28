"""
watch_supabase.py
-----------------
Surveille la table candidate_ingestions en temps reel.
Affiche les nouvelles lignes au fur et a mesure.

Usage : python scratch/watch_supabase.py
        Ctrl+C pour arreter
"""
import requests
import time
from datetime import datetime

SUPABASE_URL = "https://wluegarcldtnsxiqlaqd.supabase.co"
SUPABASE_KEY = "PLACEHOLDER_KEY"

HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
}

def fetch_rows():
    r = requests.get(
        f"{SUPABASE_URL}/rest/v1/candidate_ingestions"
        "?select=id,sender_email,email_subject,filename,status,message_id,created_at"
        "&order=created_at.desc&limit=10",
        headers=HEADERS,
        timeout=10,
    )
    if r.status_code == 200:
        return r.json()
    return []

def display_row(row):
    status = row.get("status", "?")
    icon = {"RECEIVED": "📥", "STORED": "✅", "FAILED": "❌"}.get(status, "🔄")
    print(f"\n{icon}  NOUVEAU CV DETECTE !")
    print(f"   De       : {row.get('sender_email', '?')}")
    print(f"   Sujet    : {row.get('email_subject', '?')}")
    print(f"   Fichier  : {row.get('filename', '?')}")
    print(f"   Status   : {status}")
    print(f"   MsgID    : {row.get('message_id', '?')[:30]}...")
    print(f"   Cree le  : {row.get('created_at', '?')}")
    print(f"   ID row   : {row.get('id', '?')}")

def main():
    print("=" * 55)
    print("   SURVEILLANCE SUPABASE — candidate_ingestions")
    print("=" * 55)
    print("Verification toutes les 10 secondes... (Ctrl+C pour arreter)\n")

    known_ids = set()

    # Charger les IDs existants au demarrage (ne pas les afficher)
    initial = fetch_rows()
    for row in initial:
        known_ids.add(row.get("id"))

    print(f"[{datetime.now().strftime('%H:%M:%S')}] {len(known_ids)} ligne(s) existante(s) en base.")
    print(f"[{datetime.now().strftime('%H:%M:%S')}] En attente d'un nouveau CV...\n")

    while True:
        try:
            time.sleep(10)
            rows = fetch_rows()
            now = datetime.now().strftime("%H:%M:%S")

            new_rows = [r for r in rows if r.get("id") not in known_ids]

            if new_rows:
                for row in new_rows:
                    known_ids.add(row.get("id"))
                    display_row(row)
            else:
                print(f"[{now}] Aucun nouveau CV... (attente du prochain poll n8n)", end="\r")

        except KeyboardInterrupt:
            print("\n\nSurveillance arretee.")
            break
        except Exception as e:
            print(f"\n[ERREUR] {e}")

if __name__ == "__main__":
    main()
