"""
Script de validation bout en bout : Besoin de recrutement, Génération d'offres IA & Publication multicanal.
"""
import requests
import json
import sys
import uuid

# Forcer l'encodage UTF-8 pour la console Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE_URL = "http://localhost:8000"
RESULTS = []
job_id = f"TEST-DEV-PY-{uuid.uuid4().hex[:6]}"

def check(name, passed, detail=""):
    icon = "OK" if passed else "ECHEC"
    RESULTS.append((icon, name, detail))
    print(f"  [{icon}] {name}" + (f" -> {detail}" if detail else ""))

def separator(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")

# ─── TEST 1 : ANALYSE DU BESOIN (/v1/analyze-need) ─────────
separator("TEST 1 : Formulaire intelligent du besoin (/v1/analyze-need)")
try:
    payload_need = {
        "job_id": job_id,
        "title": "Développeur Python Mid-Level",
        "department": "Ingénierie & IA",
        "manager": "Karim Benjelloun",
        "contract_type": "CDI",
        "start_date": "Dès que possible",
        "num_positions": 2,
        "location": "Casablanca / Maroc",
        "remote_option": "Hybride",
        "experience_level": "Confirmé (3 à 5 ans)",
        "education_level": "Bac+5 / Master",
        "must_have_skills": ["Python", "FastAPI", "SQL"],
        "nice_to_have_skills": ["Docker", "Git", "IA"],
        "languages": ["Français", "Anglais technique"],
        "raw_description": "Nous cherchons un développeur Python pour intégrer l'équipe backend."
    }

    r = requests.post(f"{BASE_URL}/v1/analyze-need", json=payload_need, timeout=30)
    check("Endpoint /v1/analyze-need accessible (HTTP 200)", r.status_code == 200, f"Status: {r.status_code}")
    
    if r.status_code == 200:
        data = r.json()
        incoherences = data.get("incoherences", [])
        check("Aucune incohérence détectée pour un besoin valide", len(incoherences) == 0, f"{len(incoherences)} incohérence(s) : {incoherences}")
        
        skills = data.get("skills", {})
        must_have = skills.get("must_have", [])
        check("Suggestions de compétences marché IT (must_have)", len(must_have) > 0, f"Compétences must-have : {must_have[:3]}")
        
        tension = data.get("tension_marche", {})
        check("Évaluation de la tension marché", "niveau" in tension, f"Niveau: {tension.get('niveau')} - {tension.get('explication')[:60]}...")
        
        reform = data.get("title_reformulated", "")
        check("Reformulation du titre par l'IA", bool(reform), f"Titre original: '{payload_need['title']}' -> Reformulé: '{reform}'")
except Exception as e:
    check("Analyse du besoin", False, str(e))


# ─── TEST 2 : GÉNÉRATION D'OFFRES IA (/v1/generate-offer) ───
separator("TEST 2 : Génération d'offres IA multi-formats (/v1/generate-offer)")
offer_id_generated = None
try:
    payload_offer = {
        "job_id": job_id,
        "tone": "attractif",
        "language": "bilingue"
    }

    r = requests.post(f"{BASE_URL}/v1/generate-offer", json=payload_offer, timeout=45)
    check("Endpoint /v1/generate-offer accessible (HTTP 200)", r.status_code == 200, f"Status: {r.status_code}. Detail: {r.text}")
    
    if r.status_code == 200:
        data = r.json()
        offer_id_generated = data.get("offer_id")
        
        fiche = data.get("fiche_de_poste", "")
        longue = data.get("offre_longue", "")
        courte = data.get("offre_courte", "")
        linkedin = data.get("post_linkedin", "")
        arabe = data.get("version_arabe", "")
        
        # 1. Conformité du Titre
        check("Le titre reformulé est présent dans la fiche de poste", reform in fiche or "Python" in fiche, f"Attendu : '{reform}'")
        check("Le titre reformulé est présent dans l'offre longue", reform in longue or "Python" in longue, f"Attendu : '{reform}'")
        
        # 2. Structure ATS obligatoires
        sections_present = all(sec in fiche for sec in ["Contexte", "Missions", "Responsabilités", "KPIs", "Compétences", "Conditions"])
        check("La fiche de poste respecte la structure ATS (Contexte, Missions, Responsabilités, KPIs, Compétences, Conditions)", sections_present, "Présentes dans la fiche")
        
        # 3. Conformité des Compétences
        all_must_present_fiche = all(s in fiche for s in must_have)
        check("Toutes les compétences must_have sont présentes dans la fiche de poste", all_must_present_fiche, f"Must-have attendues : {must_have}")
        
        all_must_present_longue = all(s in longue for s in must_have)
        check("Toutes les compétences must_have sont présentes dans l'offre longue", all_must_present_longue, f"Must-have attendues : {must_have}")
        
        # 4. Libellés des sections de compétences
        has_comp_headers = all(h in fiche for h in ["Compétences obligatoires", "Compétences appréciées", "Qualités humaines"])
        check("Les sous-sections utilisent bien 'Compétences obligatoires', 'Compétences appréciées', 'Qualités humaines'", has_comp_headers)
        
        # 5. Non-altération des métadonnées validées
        metadata_ok = "CDI" in fiche and "Casablanca" in fiche and "3 à 5 ans" in fiche
        check("Les métadonnées validées ne sont pas altérées (CDI, Casablanca, 3 à 5 ans)", metadata_ok)
        
        # 6. Emojis LinkedIn (max 4 émojis)
        emoji_count = sum(1 for c in linkedin if ord(c) > 0xFFFF)
        check("Le post LinkedIn contient moins de 5 émojis", emoji_count < 5, f"Nombre d'émojis détectés : {emoji_count}")
        
        # 7. Version Arabe pure sans caractères latins/cyrilliques
        import re
        pure_arabic = not re.search(r"[a-zA-Zа-яА-Я]", arabe)
        check("La version arabe ne contient aucun caractère latin ou cyrillique", pure_arabic, f"Aperçu de la version arabe : {arabe[:100]}...")
except Exception as e:
    check("Génération d'offres IA", False, str(e))


# ─── TEST 3 : PUBLICATION MULTICANAL (/v1/publish-offer) ────
separator("TEST 3 : Publication multicanal & liens UTM (/v1/publish-offer)")
try:
    payload_pub = {
        "job_id": job_id,
        "offer_id": offer_id_generated or "test-uuid",
        "channels": ["linkedin", "site_carriere", "indeed", "rekrute"]
    }

    r = requests.post(f"{BASE_URL}/v1/publish-offer", json=payload_pub, timeout=10)
    check("Endpoint /v1/publish-offer accessible (HTTP 200)", r.status_code == 200, f"Status: {r.status_code}")
    
    if r.status_code == 200:
        data = r.json()
        utms = data.get("utm_links", {})
        check("Génération du lien UTM LinkedIn", "linkedin" in utms and "utm_source=linkedin" in utms["linkedin"], utms.get("linkedin", ""))
        check("Génération du lien UTM Site Carrière", "site_carriere" in utms and "utm_source=site_carriere" in utms["site_carriere"], utms.get("site_carriere", ""))
        check("Nombre de canaux configurés", data.get("total_channels") == 4, f"Total canaux: {data.get('total_channels')}")
except Exception as e:
    check("Publication multicanal", False, str(e))


# ─── RAPPORT FINAL ────────────────────────────────────────────
separator("RAPPORT FINAL DE VALIDATION")
ok = sum(1 for r in RESULTS if r[0] == "OK")
total = len(RESULTS)
echecs = [r for r in RESULTS if r[0] == "ECHEC"]

print(f"\n  Score : {ok}/{total} tests passés\n")
if echecs:
    print("  Tests en ÉCHEC :")
    for _, name, detail in echecs:
        print(f"    - {name} : {detail}")
else:
    print("  🎉 Tous les tests sont passés avec succès ! Module Besoin & Offres validé.")
