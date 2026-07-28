import sys
import os
import json
from dotenv import load_dotenv

# Ensure project root is in path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# Load env variables
load_dotenv()

from app.services.need_service import analyze_job_need

# Définition de la batterie de tests
TEST_CASES = [
    {
        "id": "TC-RH",
        "name": "Ressources Humaines (RH)",
        "payload": {
            "job_id": "NEED-RH-01",
            "title": "Chargé de Recrutement",
            "contract_type": "CDI",
            "experience_level": None,
            "education_level": None,
            "must_have_skills": [],
            "nice_to_have_skills": [],
            "raw_description": "Recherche d'un profil pour renforcer l'équipe recrutement."
        },
        "expected_status": "ANALYZED",
        "reason": "Absence d'expérience et de compétences explicites. L'IA doit enrichir le besoin sans bloquer."
    },
    {
        "id": "TC-COMPTABLE",
        "name": "Comptable",
        "payload": {
            "job_id": "NEED-COMPT-02",
            "title": "Comptable Unique",
            "contract_type": "CDI",
            "experience_level": "2-3 ans",
            "education_level": "Bac+3 en Comptabilité",
            "must_have_skills": ["Comptabilité générale"],
            "nice_to_have_skills": [],
            "raw_description": "Gestion autonome de la comptabilité de la filiale."
        },
        "expected_status": "ANALYZED",
        "reason": "Profil classique cohérent avec des compétences nice-to-have vides."
    },
    {
        "id": "TC-COMMERCIAL",
        "name": "Commercial",
        "payload": {
            "job_id": "NEED-COMM-03",
            "title": "Commercial Terrain",
            "contract_type": "CDI",
            "experience_level": None,
            "education_level": None,
            "must_have_skills": [],
            "nice_to_have_skills": []
        },
        "expected_status": "ANALYZED",
        "reason": "Champs de compétences et détails vides. Doit être enrichi automatiquement."
    },
    {
        "id": "TC-INFIRMIER",
        "name": "Infirmier",
        "payload": {
            "job_id": "NEED-INF-04",
            "title": "Infirmier Anesthésiste",
            "contract_type": "CDD",
            "experience_level": None,
            "education_level": "Diplôme d'État",
            "must_have_skills": ["Soins d'urgence"],
            "nice_to_have_skills": []
        },
        "expected_status": "ANALYZED",
        "reason": "Profil santé classique. Doit être analysé et enrichi."
    },
    {
        "id": "TC-ML",
        "name": "Machine Learning",
        "payload": {
            "job_id": "NEED-ML-05",
            "title": "Ingénieur Machine Learning",
            "contract_type": "CDI",
            "experience_level": None,
            "education_level": None,
            "must_have_skills": [],
            "nice_to_have_skills": []
        },
        "expected_status": "ANALYZED",
        "reason": "Profil IT tech sans compétences mentionnées. Doit suggérer des compétences ML."
    },
    {
        "id": "TC-DS",
        "name": "Data Scientist",
        "payload": {
            "job_id": "NEED-DS-06",
            "title": "Data Scientist",
            "contract_type": "CDI",
            "experience_level": "Senior (5+ ans)",
            "education_level": "Bac+5 / Master",
            "must_have_skills": ["Python", "SQL"],
            "nice_to_have_skills": []
        },
        "expected_status": "ANALYZED",
        "reason": "Profil senior cohérent avec un contrat CDI. Compétences secondaires à enrichir."
    },
    {
        "id": "TC-JAVA",
        "name": "Java",
        "payload": {
            "job_id": "NEED-JAVA-07",
            "title": "Développeur Java",
            "contract_type": "CDI",
            "must_have_skills": [],
            "nice_to_have_skills": []
        },
        "expected_status": "ANALYZED",
        "reason": "Développeur Java sans compétences. L'IA doit proposer Spring Boot, Hibernate, etc."
    },
    {
        "id": "TC-DEVOPS",
        "name": "DevOps",
        "payload": {
            "job_id": "NEED-DEVOPS-08",
            "title": "Ingénieur DevOps",
            "contract_type": "CDI",
            "must_have_skills": [],
            "nice_to_have_skills": []
        },
        "expected_status": "ANALYZED",
        "reason": "Ingénieur DevOps sans compétences. L'IA doit proposer Docker, Kubernetes, CI/CD."
    },
    {
        "id": "TC-QA",
        "name": "QA Automation",
        "payload": {
            "job_id": "NEED-QA-09",
            "title": "Ingénieur QA Automation",
            "contract_type": "CDI",
            "must_have_skills": [],
            "nice_to_have_skills": []
        },
        "expected_status": "ANALYZED",
        "reason": "Ingénieur QA sans compétences. L'IA doit proposer Selenium, Pytest, Cypress, etc."
    },
    {
        "id": "TC-STAGE-DF",
        "name": "Stage Directeur Financier",
        "payload": {
            "job_id": "NEED-SDF-10",
            "title": "Directeur Financier",
            "contract_type": "Stage",
            "experience_level": "Senior avec plus de 8 ans d'expérience",
            "education_level": "Master / Bac+5",
            "must_have_skills": ["Management", "Finance d'entreprise"],
            "nice_to_have_skills": []
        },
        "expected_status": "MANUAL_REVIEW_REQUIRED",
        "reason": "Contradiction majeure : contrat Stage avec niveau Senior/8+ ans d'expérience."
    }
]

def run_battery():
    print("Démarrage de la batterie de tests d'analyse de besoin...")
    results = []
    
    for tc in TEST_CASES:
        print(f"Exécution de {tc['name']} ({tc['id']})...")
        try:
            res = analyze_job_need(**tc["payload"])
            status = res.get("status")
            incoherences = res.get("incoherences", [])
            
            # Vérification de conformité
            conforme = (status == tc["expected_status"])
            
            results.append({
                "id": tc["id"],
                "name": tc["name"],
                "status": status,
                "incoherences": incoherences,
                "expected": tc["expected_status"],
                "conforme": conforme,
                "reason": tc["reason"]
            })
        except Exception as e:
            results.append({
                "id": tc["id"],
                "name": tc["name"],
                "status": "ERROR",
                "incoherences": [str(e)],
                "expected": tc["expected_status"],
                "conforme": False,
                "reason": tc["reason"]
            })
            print(f"Erreur sur {tc['name']} : {e}")

    # Générer le rapport Markdown
    md_content = """# Rapport de Test — Analyse de Besoin (Analyze Need)

Ce rapport présente les résultats de la batterie de tests exécutée pour valider le comportement du module d'analyse de besoin (`analyze-need`) suite aux corrections apportées.

## Résumé des Résultats

| Cas de Test | Profil | Statut Obtenu | Incohérences Détectées | Attendu | Conformité |
| :--- | :--- | :---: | :--- | :---: | :---: |
"""

    for r in results:
        status_emoji = "🟢 ANALYZED" if r["status"] == "ANALYZED" else "🟠 MANUAL_REVIEW" if r["status"] == "MANUAL_REVIEW_REQUIRED" else "🔴 ERROR"
        conforme_emoji = "✅ Conforme" if r["conforme"] else "❌ Non Conforme"
        inco_str = ", ".join([f"`{i}`" for i in r["incoherences"]]) if r["incoherences"] else "*Aucune*"
        md_content += f"| {r['id']} | {r['name']} | {status_emoji} | {inco_str} | `{r['expected']}` | {conforme_emoji} |\n"

    md_content += "\n## Détails par Cas de Test\n\n"
    
    for r in results:
        md_content += f"### {r['name']} ({r['id']})\n"
        md_content += f"- **Statut Obtenu** : `{r['status']}` (Attendu : `{r['expected']}`)\n"
        md_content += f"- **Conformité aux règles métier** : {'✅ Conforme' if r['conforme'] else '❌ Non Conforme'}\n"
        md_content += f"- **Incohérences** : {r['incoherences']}\n"
        md_content += f"- **Règle vérifiée** : {r['reason']}\n\n"
        md_content += "---\n\n"

    # Enregistrer le rapport
    report_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "rapport_test_need.md"))
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(md_content)
        
    print(f"\nRapport généré avec succès dans : {report_path}")
    
    # Affichage rapide dans la console
    print("\n--- SYNTHÈSE DES RÉSULTATS ---")
    for r in results:
        status_str = f"[{r['status']}]"
        conf_str = "OK" if r["conforme"] else "FAIL"
        print(f"  {r['id']} - {r['name']:-<30} {status_str:<25} -> {conf_str}")
    print("------------------------------\n")

if __name__ == "__main__":
    run_battery()
