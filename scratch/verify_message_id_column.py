"""
verify_message_id_column.py
---------------------------
Verifie que la colonne message_id existe dans candidate_ingestions.
"""
import requests
import os

SUPABASE_URL = "https://wluegarcldtnsxiqlaqd.supabase.co"
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_KEY", "sb_secret_PLACEHOLDER")

headers = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
}

print("Verification de la colonne message_id dans candidate_ingestions...")

# On insere une ligne test avec message_id pour verifier que la colonne existe
test_url = f"{SUPABASE_URL}/rest/v1/candidate_ingestions"
r = requests.get(test_url + "?limit=1&select=*", headers=headers, timeout=10)

print(f"Status : {r.status_code}")

if r.status_code == 200:
    data = r.json()
    if data:
        cols = list(data[0].keys())
        print(f"Colonnes detectees : {cols}")
        if "message_id" in cols:
            print("\nOK - La colonne message_id est PRESENTE dans la table !")
        else:
            print("\nERREUR - La colonne message_id est ABSENTE !")
            print("Execute ce SQL dans le SQL Editor de Supabase :")
            print("  ALTER TABLE candidate_ingestions ADD COLUMN IF NOT EXISTS message_id TEXT;")
    else:
        print("Table vide - verification impossible via les donnees.")
        print("Essai via une insertion test pour verifier la colonne...")
        
        # Test avec un dry-run: on essaie un SELECT sur message_id specifiquement
        r2 = requests.get(
            test_url + "?select=message_id&limit=1",
            headers=headers,
            timeout=10
        )
        print(f"SELECT message_id status : {r2.status_code}")
        if r2.status_code == 200:
            print("OK - La colonne message_id est PRESENTE (SELECT reussi) !")
        else:
            print(f"ERREUR - {r2.text}")
            print("\nExecute ce SQL dans le SQL Editor de Supabase :")
            print("  ALTER TABLE candidate_ingestions ADD COLUMN IF NOT EXISTS message_id TEXT;")
else:
    print(f"Erreur : {r.text}")
