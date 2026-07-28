"""
add_message_id_column.py
------------------------
Ajoute la colonne `message_id` (TEXT) à la table candidate_ingestions
dans Supabase via l'API SQL (Management API).

Usage :
    python scratch/add_message_id_column.py
"""

import requests
import json
import os

# ─── Config Supabase ─────────────────────────────────────────────────────────
SUPABASE_URL        = "https://wluegarcldtnsxiqlaqd.supabase.co"

# La service_role key (clé secrète) — remplace-la avec ta vraie clé
# Tu la trouves dans : Supabase Dashboard → Settings → API → service_role key
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY", "sb_secret_PLACEHOLDER")

# ─── SQL à exécuter ──────────────────────────────────────────────────────────
SQL = """
ALTER TABLE candidate_ingestions
ADD COLUMN IF NOT EXISTS message_id TEXT;
"""

# ─── Exécution via l'API SQL de Supabase ─────────────────────────────────────
def run():
    endpoint = f"{SUPABASE_URL}/rest/v1/rpc/exec_sql"

    # Supabase expose l'API SQL via la fonction RPC exec_sql (si activée)
    # Sinon on utilise le endpoint direct /sql du Management API
    
    # Méthode 1 : Management API Supabase (nécessite service_role key)
    headers = {
        "apikey":        SUPABASE_SERVICE_KEY,
        "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
        "Content-Type":  "application/json",
    }

    # Le bon endpoint pour exécuter du SQL brut via PostgREST
    # On passe par la fonction RPC si elle existe
    payload = {"query": SQL}

    print("=" * 60)
    print("Tentative d'ajout de la colonne message_id...")
    print(f"Table  : candidate_ingestions")
    print(f"Colonne: message_id TEXT")
    print("=" * 60)

    # ── Méthode A : Supabase Management REST API (/sql) ────────────────
    # Extrait le project_ref depuis l'URL
    project_ref = SUPABASE_URL.replace("https://", "").split(".")[0]
    mgmt_url = f"https://api.supabase.com/v1/projects/{project_ref}/database/query"

    print(f"\n[1/2] Tentative via Management API : {mgmt_url}")
    try:
        r = requests.post(
            mgmt_url,
            headers={
                "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
                "Content-Type":  "application/json",
            },
            json={"query": SQL},
            timeout=15,
        )
        print(f"    Status : {r.status_code}")
        print(f"    Body   : {r.text[:300]}")
        if r.status_code in (200, 201):
            print("\n✅ Colonne message_id ajoutée avec succès via Management API !")
            verify_column()
            return
    except Exception as e:
        print(f"    Erreur : {e}")

    # ── Méthode B : RPC exec_sql ────────────────────────────────────────
    rpc_url = f"{SUPABASE_URL}/rest/v1/rpc/exec_sql"
    print(f"\n[2/2] Tentative via RPC exec_sql : {rpc_url}")
    try:
        r = requests.post(
            rpc_url,
            headers=headers,
            json={"sql": SQL},
            timeout=15,
        )
        print(f"    Status : {r.status_code}")
        print(f"    Body   : {r.text[:300]}")
        if r.status_code in (200, 201):
            print("\n✅ Colonne message_id ajoutée avec succès via RPC !")
            verify_column()
            return
    except Exception as e:
        print(f"    Erreur : {e}")

    # ── Si les deux échouent : instructions manuelles ───────────────────
    print("\n" + "=" * 60)
    print("⚠️  Les appels API automatiques ont échoué.")
    print("   → Suis les instructions manuelles ci-dessous :")
    print_manual_instructions()


def verify_column():
    """Vérifie que la colonne message_id est bien présente dans la table."""
    url = f"{SUPABASE_URL}/rest/v1/candidate_ingestions?limit=1"
    headers = {
        "apikey":        SUPABASE_SERVICE_KEY,
        "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
    }
    try:
        r = requests.get(url, headers=headers, timeout=10)
        if r.status_code == 200:
            data = r.json()
            if data:
                cols = list(data[0].keys())
                if "message_id" in cols:
                    print(f"\n✅ Vérification OK — colonne 'message_id' présente dans la table.")
                    print(f"   Colonnes : {cols}")
                else:
                    print(f"\n⚠️  'message_id' non trouvée dans les colonnes : {cols}")
            else:
                print("\n   Table vide — impossible de vérifier les colonnes via les données.")
                print("   Fais un test manuel dans le SQL Editor de Supabase.")
    except Exception as e:
        print(f"   Erreur lors de la vérification : {e}")


def print_manual_instructions():
    """Affiche les instructions pour le SQL Editor manuel."""
    print("""
╔══════════════════════════════════════════════════════════════╗
║          INSTRUCTIONS MANUELLES — SUPABASE SQL EDITOR        ║
╠══════════════════════════════════════════════════════════════╣
║                                                              ║
║  1. Ouvre : https://supabase.com/dashboard                   ║
║  2. Sélectionne ton projet : wluegarcldtnsxiqlaqd            ║
║  3. Menu gauche → "SQL Editor"                               ║
║  4. Clique "+ New Query"                                      ║
║  5. Colle et exécute ce SQL :                                ║
║                                                              ║
║     ALTER TABLE candidate_ingestions                         ║
║     ADD COLUMN IF NOT EXISTS message_id TEXT;                ║
║                                                              ║
║  6. Clique "Run" (ou Ctrl+Enter)                              ║
║  7. Tu dois voir : "Success. No rows returned"               ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
""")


if __name__ == "__main__":
    run()
    print("\n" + "─" * 60)
    print("Si le script a échoué, exécute le SQL manuellement.")
    print_manual_instructions()
