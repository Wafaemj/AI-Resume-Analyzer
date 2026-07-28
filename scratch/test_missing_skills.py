import sys
import os
import json
from dotenv import load_dotenv

# Ensure project root is in path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# Load env variables
load_dotenv()

from app.services.need_service import analyze_job_need

def run_test():
    print("Testing missing/empty fields and structured skills (ATS format)...")
    
    try:
        result = analyze_job_need(
            job_id="test-job-missing-skills",
            title="Développeur Python",
            contract_type="CDI",
            experience_level=None,
            education_level=None,
            must_have_skills=[],
            nice_to_have_skills=[],
            raw_description="Nous cherchons un développeur pour notre équipe produit."
        )
        
        print("\n--- RESULTS ---")
        print(f"Status: {result.get('status')}")
        print(f"Titre reformulé: {result.get('titre_reformule')}")
        print(f"Incohérences: {json.dumps(result.get('incoherences'), indent=2, ensure_ascii=False)}")
        print(f"Skills: {json.dumps(result.get('skills'), indent=2, ensure_ascii=False)}")
        print("---------------\n")
        
        # 1. Vérification de l'existence des trois catégories
        skills = result.get("skills", {})
        assert isinstance(skills, dict), "skills doit être un dictionnaire"
        assert "must_have" in skills, "must_have doit être présent dans skills"
        assert "nice_to_have" in skills, "nice_to_have doit être présent dans skills"
        assert "soft_skills" in skills, "soft_skills doit être présent dans skills"
        
        must_have = skills.get("must_have", [])
        nice_to_have = skills.get("nice_to_have", [])
        soft_skills = skills.get("soft_skills", [])
        
        # 2. Vérification des limites de taille
        assert len(must_have) <= 8, f"must_have dépasse la limite de 8 éléments ({len(must_have)})"
        assert len(nice_to_have) <= 5, f"nice_to_have dépasse la limite de 5 éléments ({len(nice_to_have)})"
        assert len(soft_skills) <= 6, f"soft_skills dépasse la limite de 6 éléments ({len(soft_skills)})"
        
        # 3. Vérification de l'absence de doublons entre les catégories (insensible à la casse)
        set_must = set(s.lower() for s in must_have)
        set_nice = set(s.lower() for s in nice_to_have)
        set_soft = set(s.lower() for s in soft_skills)
        
        dup_must_nice = set_must.intersection(set_nice)
        dup_must_soft = set_must.intersection(set_soft)
        dup_nice_soft = set_nice.intersection(set_soft)
        
        assert not dup_must_nice, f"Doublons détectés entre must_have et nice_to_have : {dup_must_nice}"
        assert not dup_must_soft, f"Doublons détectés entre must_have et soft_skills : {dup_must_soft}"
        assert not dup_nice_soft, f"Doublons détectés entre nice_to_have et soft_skills : {dup_nice_soft}"
        
        # 4. Vérification de la non-présence de compétences techniques dans soft_skills
        tech_keywords = ["python", "django", "fastapi", "git", "sql", "docker", "kubernetes", "aws", "gcp"]
        for s in soft_skills:
            s_lower = s.lower()
            for kw in tech_keywords:
                assert kw not in s_lower, f"Compétence technique '{s}' trouvée dans soft_skills!"
                
        # 5. Vérification de la non-présence de soft skills dans must_have ou nice_to_have
        soft_keywords = ["communication", "équipe", "autonomie", "relationnel", "esprit", "rigueur"]
        for s in must_have + nice_to_have:
            s_lower = s.lower()
            for kw in soft_keywords:
                # Éviter de rejeter des termes comme "travail en équipe" s'il s'agit d'une compétence technique, mais ici on teste la règle stricte
                assert kw not in s_lower, f"Soft skill '{s}' trouvée dans une catégorie technique!"
                
        # 6. Vérification du statut
        assert result.get("status") == "ANALYZED", f"Le statut devrait être ANALYZED mais est {result.get('status')}"
        
        print("[SUCCESS] Test passed successfully!")
    except Exception as exc:
        print(f"[FAIL] Test failed: {exc}")

if __name__ == "__main__":
    run_test()
