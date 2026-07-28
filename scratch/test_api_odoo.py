"""
Script de test API — AI Resume Analyzer
À utiliser par le binôme Odoo pour valider l'intégration avant développement.

Usage :
    python test_api_odoo.py chemin/vers/cv.pdf
"""

import sys
import requests
import json

# ─── Configuration ────────────────────────────────────────────────────────────
BASE_URL  = "https://flint-criteria-smog.ngrok-free.dev"
HEALTH_EP = f"{BASE_URL}/health"
SCORE_EP  = f"{BASE_URL}/v1/score_candidate"

JOB_DESCRIPTION = """
Nous recherchons un Développeur Full Stack confirmé maîtrisant Python, React, SQL et les APIs REST.
Le candidat doit avoir au minimum 3 ans d'expérience en développement logiciel.
Une expérience en Intelligence Artificielle et Machine Learning est un plus significatif.
Formation Bac+5 en informatique ou école d'ingénieur exigée.
Maîtrise du français et de l'anglais technique indispensable.
"""

# ─── Interprétation des scores ────────────────────────────────────────────────
def interpret_scores(ats: float, ai: float) -> tuple[str, str]:
    if ats >= 60 and ai >= 65:
        return "🟢 Recommandé", "green"
    elif ats >= 40 and ai >= 50:
        return "🟡 Revue manuelle", "orange"
    else:
        return "🔴 Non recommandé", "red"

# ─── Étape 1 : Health Check ───────────────────────────────────────────────────
def check_health():
    print("\n" + "="*60)
    print("ÉTAPE 1 — Health Check")
    print("="*60)
    try:
        r = requests.get(HEALTH_EP, timeout=10)
        if r.status_code == 200:
            print(f"✅ API en ligne : {r.json()}")
            return True
        else:
            print(f"❌ Health check échoué : {r.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("❌ Impossible de joindre l'API. Vérifier que le tunnel ngrok est actif.")
        return False

# ─── Étape 2 : Appel scoring ──────────────────────────────────────────────────
def score_candidate(pdf_path: str):
    print("\n" + "="*60)
    print("ÉTAPE 2 — Scoring du candidat")
    print("="*60)
    print(f"📄 CV utilisé     : {pdf_path}")
    print(f"🌐 Endpoint       : {SCORE_EP}")
    print(f"⏳ Appel en cours (peut prendre 15-60s)...")

    try:
        with open(pdf_path, "rb") as f:
            response = requests.post(
                SCORE_EP,
                files={"resume_file": ("cv.pdf", f, "application/pdf")},
                data={"job_description": JOB_DESCRIPTION},
                timeout=120
            )
    except FileNotFoundError:
        print(f"❌ Fichier introuvable : {pdf_path}")
        return
    except requests.exceptions.Timeout:
        print("❌ Timeout — l'API a mis trop de temps à répondre (>120s)")
        return

    print(f"\n📡 Status HTTP    : {response.status_code}")

    if response.status_code != 200:
        print(f"❌ Erreur API     : {response.text}")
        return

    result = response.json()

    # ─── Extraction des champs ────────────────────────────────────────────────
    ats_score = result.get("ats_similarity_score_percentage", 0)
    ai_score  = result.get("ai_average_score_percentage", 0)
    report    = result.get("ai_analysis_report", "")

    decision, color = interpret_scores(ats_score, ai_score)

    print("\n" + "="*60)
    print("RÉSULTATS")
    print("="*60)
    print(f"🔵 ATS Score      : {ats_score}%")
    print(f"🟢 AI Score       : {ai_score}%")
    print(f"🎯 Décision       : {decision}")
    print("\n📋 Rapport IA :")
    print("-"*60)
    print(report[:2000] + ("..." if len(report) > 2000 else ""))

    # ─── Export JSON (pour vérification) ─────────────────────────────────────
    output_file = "scoring_result.json"
    with open(output_file, "w", encoding="utf-8") as out:
        json.dump(result, out, ensure_ascii=False, indent=2)
    print(f"\n✅ Résultat complet sauvegardé dans : {output_file}")

    # ─── Structure prête pour Odoo ────────────────────────────────────────────
    print("\n" + "="*60)
    print("DONNÉES PRÊTES POUR ODOO")
    print("="*60)
    odoo_data = {
        "x_ats_score":   ats_score,
        "x_ai_score":    ai_score,
        "x_decision":    decision,
        "x_ai_report":   report,
    }
    print(json.dumps(odoo_data, ensure_ascii=False, indent=2))


# ─── Main ─────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage : python test_api_odoo.py chemin/vers/cv.pdf")
        sys.exit(1)

    pdf_path = sys.argv[1]

    if not check_health():
        sys.exit(1)

    score_candidate(pdf_path)
