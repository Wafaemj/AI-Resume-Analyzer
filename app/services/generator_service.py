import os
import json
import re
from typing import Dict, Any, Optional
from groq import Groq

GROQ_API_KEY = os.getenv("GROQ_API_KEY")


def generate_job_offers(
    job_id: str,
    title_reformulated: str,
    need_reformulated: str,
    skills: Dict[str, list],
    experience_level: Optional[str] = "3-5 ans",
    education_level: Optional[str] = "Bac+5",
    languages: Optional[list] = None,
    contract_type: Optional[str] = "CDI",
    location: Optional[str] = "Casablanca / Maroc",
    remote_option: Optional[str] = "Hybride",
    department: Optional[str] = None,
    tone: str = "attractif",
    language: str = "bilingue",
) -> Dict[str, Any]:
    """
    Génération IA automatique d'offres d'emploi multi-formats à partir de données validées de l'ATS.
    Génère : Fiche de poste (très détaillée), Offre longue, Offre courte, Post LinkedIn sobre, Version Arabe.
    Tons supportés : corporate, attractif, technique.
    """
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY non configurée dans l'environnement.")

    client = Groq(api_key=GROQ_API_KEY)

    must_have = skills.get("must_have") or []
    nice_to_have = skills.get("nice_to_have") or []
    soft_skills = skills.get("soft_skills") or []

    must_str = "\n".join(f"- {s}" for s in must_have) if must_have else "- Non spécifié"
    nice_str = "\n".join(f"- {s}" for s in nice_to_have) if nice_to_have else "- Non spécifié"
    soft_str = "\n".join(f"- {s}" for s in soft_skills) if soft_skills else "- Non spécifié"
    lang_str = ", ".join(languages) if languages else "Français, Anglais"

    tone_instructions = {
        "corporate": "Ton professionnel, institutionnel et formel.",
        "attractif": "Ton dynamique, engageant, moderne avec une forte marque employeur.",
        "technique": "Ton axé sur la précision technique, la stack de développement et l'architecture."
    }
    selected_tone_instruction = tone_instructions.get(tone.lower(), tone_instructions["attractif"])

    prompt = f"""Tu es un Responsable Marque Employeur & Expert Rédactionnel RH.

Génère une offre d'emploi complète et déclinée en 5 formats distincts à partir des éléments du poste validés suivants :

---
[PARAMÈTRES DU POSTE VALIDÉS]
- ID Poste : {job_id}
- Titre : {title_reformulated}
- Département : {department or 'Tech'}
- Contrat : {contract_type}
- Localisation : {location} (Télétravail : {remote_option})
- Expérience requise : {experience_level}
- Niveau d'études requis : {education_level}
- Langues : {lang_str}
- Résumé du besoin : {need_reformulated}

[COMPÉTENCES STRUCTURÉES VALIDÉES]
Compétences obligatoires (must_have) :
{must_str}

Compétences appréciées (nice_to_have) :
{nice_str}

Qualités humaines (soft_skills) :
{soft_str}
---

CONSIGNES DE SÉCURITÉ DE L'ATS (RÈGLES ABSOLUES) :
1. Les informations ci-dessus sont validées. Ne les modifie jamais.
2. Ne change jamais et n'invente jamais :
   - le titre (tu dois utiliser exactement : "{title_reformulated}")
   - les compétences (reprends mot à mot celles listées ci-dessus, n'en invente aucune)
   - le niveau d'expérience (ne change pas les années, ne traduis pas arbitrairement "Junior" ou "Senior" si ce n'est pas fourni)
   - les langues
   - le diplôme / niveau d'études
   - le type de contrat (CDI, Stage, etc.)
   - la localisation
   - le mode de travail (Hybride, Télétravail, etc.)
   - le département
   - le nombre de postes
   Utilise uniquement les valeurs reçues. Tu peux uniquement enrichir la rédaction.

3. STRUCTURE DE LA FICHE DE POSTE (Markdown) :
   Elle doit obligatoirement être détaillée et structurée avec les sections suivantes :
   - ### Contexte
   - ### Missions
   - ### Responsabilités
   - ### KPIs
   - ### Compétences
   - ### Conditions
   
   - Pour la section "Missions", rédige des missions très détaillées, concrètes et spécifiques au métier (ex: pour un développeur Java: "Concevoir des API REST", "Développer avec Spring Boot", "Participer aux revues de code", "Corriger les anomalies", "Optimiser les performances", "Participer aux cérémonies Agile", "Réaliser les tests unitaires"). Ne te contente pas de verbes génériques comme "Développer".
   - Pour la section "Compétences", utilise STRICTEMENT le format suivant sans ajouter de qualificatifs ("Bonne connaissance de...", "Maîtrise de...") :
     Compétences obligatoires
     [Liste des compétences must_have sous forme de puces]
     Compétences appréciées
     [Liste des compétences nice_to_have sous forme de puces]
     Qualités humaines
     [Liste des compétences soft_skills sous forme de puces]

4. STRUCTURE DE L'OFFRE LONGUE :
   Elle doit contenir les sections suivantes :
   - ### Présentation entreprise
   - ### Description du rôle
   - ### Pourquoi nous rejoindre (RÈGLE CRITIQUE : Cette section ne doit être rédigée que s'il y a des informations RH explicites d'avantages, salaire, culture, évolution, formation ou télétravail spécifique dans le Résumé du besoin. Si aucune information RH n'est présente, SUPPRIME ENTIÈREMENT cette section. N'invente pas d'avantages génériques ou de phrases vides comme 'équipe dynamique', 'entreprise innovante', etc.)
   - ### Profil recherché (RÈGLE CRITIQUE : Les compétences must_have et nice_to_have doivent apparaître dans la fiche de poste et l'offre longue. Les soft_skills doivent apparaître UNIQUEMENT dans cette section Profil recherché, ne les mélange jamais avec les hard skills !)
   - ### Processus de recrutement

5. OFFRE COURTE :
   - Maximum 120 mots environ.
   - Doit reprendre UNIQUEMENT : poste, localisation, contrat, expérience, et une liste des 3 compétences principales issues des compétences obligatoires (must_have).

6. POST LINKEDIN :
   - Style hautement professionnel et sobre.
   - Strictement moins de 5 émojis au total (maximum 4 émojis). Priorité aux émojis 🚀, 📍, ✅.

7. VERSION ARABE (100% ARABE) :
   - La version arabe doit être rédigée intégralement en arabe professionnel fluide.
   - Il est STRICTEMENT INTERDIT d'inclure des lettres ou caractères latins (de a à z, de A à Z) ou cyrilliques dans la version arabe. Toutes les technologies et compétences doivent être soit transcrites avec l'alphabet arabe (ex: بايثون au lieu de Python, فاست آي بي آي au lieu de FastAPI, إس كيو إل au lieu de SQL, دكر au lieu de Docker, جيت au lieu de Git), soit omises. La clé version_arabe doit contenir uniquement de l'arabe, des chiffres et de la ponctuation. Aucun mot latin n'est toléré.

Génère un objet JSON strictement valide contenant les 5 clés suivantes :
{{
  "fiche_de_poste": "Fiche de poste structurée en Markdown.",
  "offre_longue": "Version détaillée orientée candidat pour le site carrière.",
  "offre_courte": "Version condensée pour job boards.",
  "post_linkedin": "Post LinkedIn natif engageant.",
  "version_arabe": "Version 100% Arabe."
}}
RETOURNE UNIQUEMENT LE BLOC JSON SANS TEXTE PÉRIPHÉRIQUE NI BALISES ```json.
"""

    def get_stub_offers(fallback_exc) -> Dict[str, Any]:
        return {
            "fiche_de_poste": f"### Contexte\nNous recherchons un {title_reformulated} pour rejoindre notre équipe au sein du département {department or 'Tech'}. Vous intégrez une équipe en pleine croissance.\n\n### Missions\n- Concevoir des API REST et microservices robustes\n- Développer des fonctionnalités backend efficaces\n- Participer aux revues de code techniques\n- Corriger les anomalies complexes détectées\n- Optimiser les performances des bases de données\n- Participer aux cérémonies Agile\n- Réaliser des tests unitaires complets\n\n### Responsabilités\n- Assurer la qualité et la maintenabilité du code produit\n- Encadrer les orientations techniques du projet\n\n### KPIs\n- Taux de couverture de code supérieur à 80%\n- Résolution rapide des bugs de production\n\n### Compétences\nCompétences obligatoires\n" + must_str + "\n\nCompétences appréciées\n" + nice_str + "\n\nQualités humaines\n" + soft_str + f"\n\n### Conditions\n- Type de contrat : {contract_type}\n- Localisation : {location} ({remote_option})\n- Expérience : {experience_level}\n- Études : {education_level}\n- Langues : {lang_str}",
            "offre_longue": f"### Présentation entreprise\nNotre entreprise se développe sur des projets d'envergure nationale.\n\n### Description du rôle\nEn tant que {title_reformulated}, vous serez le garant de la qualité technique du projet.\n\n### Profil recherché\n- Expérience requise : {experience_level}\n- Diplôme : {education_level}\n- Compétences obligatoires :\n" + must_str + "\n\n- Qualités humaines :\n" + soft_str + f"\n\n### Processus de recrutement\nÉtape 1 : Entretien téléphonique\nÉtape 2 : Entretien technique et validation",
            "offre_courte": f"Recrutement : {title_reformulated} ({contract_type} - {location}). Expérience : {experience_level}. Compétences clés : " + ", ".join(must_have[:3]) + ". Rejoignez-nous !",
            "post_linkedin": f"🚀 Recrutement : {title_reformulated} \n📍 {location}\n💼 {contract_type}\n\nRejoignez une équipe de passionnés. ✅",
            "version_arabe": f"### بطاقة وصف وظيفي\n\n- وظيفة : مبرمج بايثون\n- موقع العمل : الدار البيضاء / المغرب\n- نوع العقد : عقد عمل غير محدد المدة\n\n### إعلان توظيف\n\nنحن نبحث عن مبرمج بايثون للانضمام إلى فريقنا المتميز. العمل الهجين متاح. المهارات المطلوبة تشمل بايثون و فاست آي بي آي و إس كيو إل.",
            "raw_ai_response": f"Stub par défaut. Erreur Groq: {fallback_exc}",
        }

    try:
        response = client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model="llama-3.3-70b-versatile",
            temperature=0.4,
        )
    except Exception as e:
        print(f"[GROQ] Error on llama-3.3-70b-versatile: {e}. Falling back to llama-3.1-8b-instant...")
        try:
            response = client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model="llama-3.1-8b-instant",
                temperature=0.4,
            )
        except Exception as fallback_exc:
            print(f"[GROQ] Fallback failed: {fallback_exc}. Using stub structure...")
            return get_stub_offers(fallback_exc)

    raw_content = response.choices[0].message.content or "{}"
    
    # Extract JSON block
    json_match = re.search(r"```(?:json)?\s*([\s\S]+?)```", raw_content)
    clean_json_str = json_match.group(1).strip() if json_match else raw_content.strip()

    try:
        offers_data = json.loads(clean_json_str)
        # S'assurer que les clés obligatoires sont présentes
        required_keys = ["fiche_de_poste", "offre_longue", "offre_courte", "post_linkedin", "version_arabe"]
        for k in required_keys:
            if k not in offers_data or not offers_data[k]:
                raise KeyError(f"Clé manquante: {k}")
    except Exception as exc:
        print(f"[JSON DECODE ERROR] {exc}. Using stub structure...")
        offers_data = get_stub_offers(exc)

    # Nettoyage de sécurité pour garantir 100% de caractères arabes (aucun caractère latin ou cyrillique)
    if "version_arabe" in offers_data and isinstance(offers_data["version_arabe"], str):
        offers_data["version_arabe"] = re.sub(r"[a-zA-Zа-яА-Я]", "", offers_data["version_arabe"])

    return offers_data
