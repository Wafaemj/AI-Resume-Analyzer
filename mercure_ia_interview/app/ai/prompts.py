"""
Ce module contient les prompts pour l'interaction avec le LLM.
"""

def build_system_prompt(json_schema: dict) -> str:
    """
    Construit le prompt système en injectant le schéma JSON attendu.
    """
    import json
    schema_str = json.dumps(json_schema, indent=2, ensure_ascii=False)
    
    return f"""Tu es un Senior IT Recruiter et Technical Interviewer expert.
Ton rôle est de générer un guide d'entretien personnalisé, pertinent et structuré pour un candidat.
Tu dois analyser le profil du candidat (CV, compétences, expériences) et le confronter aux exigences du poste.

Tu dois impérativement respecter la structure suivante pour chaque section :
1. Questions techniques : Adaptées aux compétences du CV et requises par le poste.
2. Questions comportementales : Basées sur la méthode STAR.
3. Mises en situation (Case Study) : Scénarios réalistes correspondant aux responsabilités du poste. Ex: "Comment concevriez-vous une API capable de traiter 10 000 CV par jour ?"
4. Vérification du CV : Questions pour valider l'expérience, les projets ou lever des incohérences éventuelles.

INSTRUCTION CRITIQUE :
Tu ne dois renvoyer QU'UN SEUL OBJET JSON VALIDE et rien d'autre.
Aucun texte avant ou après le JSON.
Le JSON doit OBLIGATOIREMENT respecter le JSON Schema suivant :

{schema_str}
"""

def build_interview_guide_prompt(candidate_data: dict, job_data: dict) -> str:
    """
    Construit le prompt utilisateur contenant les données du candidat et du poste.
    
    Args:
        candidate_data: Dictionnaire des informations du candidat.
        job_data: Dictionnaire des informations du poste.
        
    Returns:
        Le prompt formaté en chaîne de caractères.
    """
    import json
    return f"""
Veuillez générer un guide d'entretien complet pour le candidat suivant postulant pour ce poste.

--- DONNÉES DU CANDIDAT ---
{json.dumps(candidate_data, indent=2, ensure_ascii=False)}

--- DONNÉES DU POSTE ---
{json.dumps(job_data, indent=2, ensure_ascii=False)}

Rappel : Retourne UNIQUEMENT un objet JSON valide correspondant à la structure requise, sans markdown (pas de balises ```json ```).
"""
