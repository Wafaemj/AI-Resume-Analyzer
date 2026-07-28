import os
import json
import re
from typing import List, Optional, Dict, Any
from groq import Groq

GROQ_API_KEY = os.getenv("GROQ_API_KEY")

def create_chat_completion(client, **kwargs):
    model = kwargs.get("model", "llama-3.3-70b-versatile")
    try:
        return client.chat.completions.create(**kwargs)
    except Exception as e:
        if "rate_limit_exceeded" in str(e) or "429" in str(e):
            fallback_model = "llama-3.1-8b-instant"
            if model != fallback_model:
                print(f"[GROQ] Rate limit on {model}. Falling back to {fallback_model}...")
                kwargs["model"] = fallback_model
                return client.chat.completions.create(**kwargs)
        raise e


def get_default_analysis(title: str, raw_description: Optional[str], raw_content: str = "") -> dict:
    return {
        "incoherences": [],
        "skills": {
            "must_have": [title] if title else [],
            "nice_to_have": [],
            "soft_skills": ["Travail en équipe"]
        },
        "tension_marche": {
            "niveau": "Compétitif",
            "explication": "Analyse de tension temporairement indisponible."
        },
        "titre_reformule": title,
        "besoin_reformule": raw_description or f"Recherche pour le poste de {title}.",
        "raw_ai_response": raw_content,
    }


def analyze_job_need(
    job_id: str,
    title: str,
    department: Optional[str] = None,
    manager: Optional[str] = None,
    contract_type: Optional[str] = None,
    start_date: Optional[str] = None,
    num_positions: int = 1,
    location: Optional[str] = None,
    remote_option: Optional[str] = None,
    experience_level: Optional[str] = None,
    education_level: Optional[str] = None,
    must_have_skills: Optional[List[str]] = None,
    nice_to_have_skills: Optional[List[str]] = None,
    languages: Optional[List[str]] = None,
    raw_description: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Analyse intelligente du besoin de recrutement via LLM (Groq Llama-3.3-70b).
    Détecte les incohérences, enrichit les compétences, évalue la tension marché marocain/IT,
    et propose une version reformulée du besoin.
    """
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY non configurée dans l'environnement.")

    client = Groq(api_key=GROQ_API_KEY)

    must_have_str = ", ".join(must_have_skills) if must_have_skills else "Non spécifié"
    nice_have_str = ", ".join(nice_to_have_skills) if nice_to_have_skills else "Non spécifié"
    lang_str = ", ".join(languages) if languages else "Non spécifié"

    prompt = f"""Tu es un Expert Senior en Recrutement et Talent Acquisition spécialisé dans le marché IT et RH (au Maroc et à l'international).

Analyse la saisie suivante d'un besoin de recrutement effectuée par un recruteur :

---
[DONNÉES DU POSTE SAISIES]
- Identifiant du poste : {job_id}
- Titre du poste : {title}
- Département / Service : {department or 'Non précisé'}
- Manager / Responsable : {manager or 'Non précisé'}
- Type de contrat : {contract_type or 'CDI'}
- Date de démarrage souhaitée : {start_date or 'Dès que possible'}
- Nombre de postes à pourvoir : {num_positions}
- Localisation : {location or 'Casablanca / Maroc'}
- Télétravail : {remote_option or 'Hybride'}
- Niveau d'expérience requis : {experience_level or 'Non précisé'}
- Niveau d'études requis : {education_level or 'Non précisé'}
- Compétences obligatoires (Must-have) : {must_have_str}
- Compétences souhaitées (Nice-to-have) : {nice_have_str}
- Langues requises : {lang_str}
- Description brute / remarques du recruteur : {raw_description or 'Aucune description complémentaire'}
---

Ton rôle est d'analyser ce besoin et de produire un objet JSON strictement valide au format suivant :

{{
  "incoherences": [
    "Liste des contradictions réelles et incompatibilités majeures détectées entre le titre, l'expérience, le diplôme et les compétences (ex: titre Senior avec 0 an d'exp, stage exigeant un Master + 5 ans, diplôme ou titre incompatible avec le contrat). Si aucune contradiction, cette liste doit être strictement vide []."
  ],
  "skills": {{
    "must_have": [
      "Liste des compétences techniques/fonctionnelles obligatoires indispensables au poste (ex: Python, FastAPI, SQL) qui n'ont pas été mentionnées."
    ],
    "nice_to_have": [
      "Liste des compétences techniques/outils secondaires et appréciés (ex: Docker, Kubernetes, AWS) qui n'ont pas été mentionnées."
    ],
    "soft_skills": [
      "Liste des compétences comportementales/humaines clés (ex: Communication, Autonomie, Travail d'équipe)."
    ]
  }},
  "tension_marche": {{
    "niveau": "Rare" | "Compétitif" | "Abondant",
    "explication": "Brève explication de la difficulté d'embauche de ce profil sur le marché (2-3 phrases)."
  }},
  "titre_reformule": "Version normalisée, attractive et cohérente du titre du poste (corrigée s'il y a des incohérences)",
  "besoin_reformule": "Reformulation professionnelle, claire et structurée du besoin du poste (corrigée s'il y a des incohérences, 3-5 phrases décrivant les enjeux et le rôle)."
}}

RÈGLES CRITIQUES D'ANALYSE ET DE RÉSOLUTION DES INCOHÉRENCES :
1. Quand une incohérence est détectée, NE REFORMULE PAS le besoin ou le titre en gardant l’incohérence. Propose une version réaliste et cohérente du besoin.
2. Résolution des contradictions et priorité des informations :
   - Ordre de priorité des informations :
     1. Description brute / remarques du recruteur (Priorité absolue)
     2. Titre du poste
     3. Niveau d'expérience
     4. Niveau d'études
     5. Type de contrat
     6. Compétences
   - En cas de contradiction entre les champs, la décision doit être basée en priorité sur la description du poste.
   - Si la description confirme le titre et le niveau d'expérience (ex: la description dit clairement "Nous recherchons un Directeur Financier Senior..." mais le contrat indique "Stage"), conserve ces informations dans `titre_reformule` et `besoin_reformule`. Signale uniquement le champ contradictoire (ex: type de contrat "Stage") dans la liste des `incoherences` sans modifier le besoin ou le titre pour correspondre au contrat erroné.
   - Si la description ou les remarques confirment le contrat (ex: la description dit "Nous recherchons un stagiaire..." mais le titre contient "Senior"), alors reformule le titre de manière cohérente avec un stage (ex: "Stagiaire PFE" ou "Stage de fin d'études") sans garder la mention "Senior" ou "Expert" dans `titre_reformule` et `besoin_reformule`, et ajoute l'incohérence dans `incoherences`.
   - Ne modifie jamais automatiquement le titre ou le besoin pour les faire correspondre au contrat si la description indique clairement un autre besoin.
   - Ne reformule le titre ou le besoin que lorsqu'une correction est certaine. Si plusieurs interprétations sont possibles, conserve l'intention exprimée dans la description et demande une validation humaine via la liste des `incoherences`.
3. L'absence d'informations (comme des compétences obligatoires ou souhaitées manquantes/vides, absence d'années d'expérience précises, absence de diplôme spécifique) N'EST PAS une incohérence. C'est une opportunité d'enrichissement automatique. Ne mets JAMAIS ces éléments dans la liste `incoherences`. Cette liste doit être strictement vide s'il n'y a pas de contradiction logique majeure.

RÈGLES STRICTES DE REFORMULATION DU TITRE ET DU BESOIN :
1. Conservation des niveaux du titre original : Si aucune incohérence majeure n'est détectée, conserve le niveau d'expérience du titre original. Ne transforme JAMAIS automatiquement un titre en "Junior", "Mid-Level", "Senior", "Lead", "Expert", "Confirmé" ou tout autre niveau qui n'était pas explicitement fourni par le recruteur. Le titre reformulé doit rester fidèle au titre d'origine, sauf lorsqu'une incohérence réelle doit être corrigée.
2. Rôle et limites du champ 'titre_reformule' : C'est une normalisation du titre d'origine, pas une réécriture créative. Tu peux uniquement : corriger une faute d'orthographe/grammaire, uniformiser la casse, développer une abréviation (ex : RH → Ressources Humaines), ajouter "(H/F)" si pertinent, ou corriger une incohérence logique majeure. Tu ne dois jamais modifier le niveau du poste sans justification d'une incohérence.
3. Rôle et limites du champ 'besoin_reformule' : Son but est uniquement de réécrire les informations fournies par le recruteur dans un français professionnel, plus clair et mieux structuré. Il ne doit JAMAIS enrichir le besoin avec des informations inventées ou supposées.
4. Interdiction d'inventer des détails : N'invente jamais de compétences techniques, frameworks, technologies, outils, localisation, mode de travail, type de contrat, salaire, avantages, responsabilités, niveau d'expérience ou niveau d'études s'ils ne sont pas explicitement présents dans les données d'entrée.
5. Isolation des compétences suggérées : Les compétences détectées à partir du métier ne doivent apparaître QUE dans l'objet "skills". Ne les ajoute PAS dans "besoin_reformule", sauf si elles étaient déjà mentionnées par le recruteur.
6. Respect des informations absentes : Lorsque certaines informations sont absentes (compétences, diplôme, expérience précise, langues, localisation, etc.), laisse-les absentes dans "besoin_reformule". Leur absence n'est pas une erreur et ne doit pas être compensée par des suppositions.
7. Règles de structuration de 'skills' : Les compétences de l'objet 'skills' doivent être classées dans la bonne catégorie (techniques vs comportementales), ne comporter aucun doublon, être de simples expressions courtes de 1 à 4 mots (jamais de phrases descriptives). Respecte strictement les limites de taille par catégorie : 5 à 8 éléments pour must_have, 3 à 5 pour nice_to_have, et 4 à 6 pour soft_skills. Complète automatiquement les compétences pertinentes manquantes en fonction du titre, de la description et du métier.

REGLES STRICTES :
1. Réponds UNIQUEMENT avec l'objet JSON valide, sans balises ni texte avant ou après.
2. Sois pertinent et constructif pour aider le recruteur.
"""

    try:
        response = create_chat_completion(
            client,
            messages=[{"role": "user", "content": prompt}],
            model="llama-3.3-70b-versatile",
            temperature=0.3,
        )
        raw_content = response.choices[0].message.content or "{}"
        
        # Extract JSON if contained inside code blocks
        json_match = re.search(r"```(?:json)?\s*([\s\S]+?)```", raw_content)
        clean_json_str = json_match.group(1).strip() if json_match else raw_content.strip()

        try:
            analysis_data = json.loads(clean_json_str)
        except json.JSONDecodeError as exc:
            analysis_data = get_default_analysis(title, raw_description, raw_content)
            
    except Exception as exc:
        print(f"[GROQ ERROR] Exception during analyze_job_need: {exc}")
        analysis_data = get_default_analysis(title, raw_description, f"Exception: {exc}")
        analysis_data["incoherences"] = [
            "Attention : Le service d'analyse par intelligence artificielle est actuellement surchargé (Rate limit 429). "
            "Les données affichées ci-dessous sont des suggestions génériques par défaut."
        ]

    # ── NORMALISATION ET VALIDATION DES COMPÉTENCES (Format ATS) ──────────────
    skills_obj = analysis_data.get("skills")
    if not isinstance(skills_obj, dict):
        skills_obj = {}
        
    must_have_raw = skills_obj.get("must_have") or []
    nice_to_have_raw = skills_obj.get("nice_to_have") or []
    soft_skills_raw = skills_obj.get("soft_skills") or []
    
    # Helpers classification
    def is_soft_skill(s: str) -> bool:
        s_lower = s.lower()
        soft_keywords = [
            "communication", "équipe", "team", "autonomie", "autonom", "problème", "probleme",
            "leadership", "organisation", "rigueur", "flexibilité", "flexibilite", "adaptabilité", "adaptabilite",
            "analyse", "critique", "créativité", "creativite", "négociation", "negociation", "empathie",
            "stress", "temps", "proactivité", "proactivite", "curiosité", "curiosite", "dynamisme",
            "écoute", "ecoute", "relationnel", "interpersonnel", "synthèse", "synthese", "pédagogie", "pedagogie",
            "initiative", "conflit", "esprit", "force de", "travail en", "gestion de projet", "rigueur",
            "méthodique", "methodique", "aisance"
        ]
        return any(k in s_lower for k in soft_keywords)
        
    def is_tech_skill(s: str) -> bool:
        s_lower = s.lower()
        tech_keywords = [
            "python", "java", "sql", "git", "docker", "kubernetes", "aws", "gcp", "azure", "ci/cd",
            "devops", "cloud", "api", "fastapi", "django", "spring", "angular", "react", "vue",
            "javascript", "typescript", "c++", "c#", "php", "laravel", "symfony", "html", "css",
            "linux", "windows", "unix", "database", "mongodb", "postgres", "mysql", "oracle",
            "redis", "elasticsearch", "terraform", "ansible", "jenkins", "gitlab", "github",
            "jira", "scrum", "agile", "test", "qa", "selenium", "pytest", "cypress", "postman",
            "graphql", "machine learning", "deep learning", "tensorflow", "pytorch", "pandas",
            "numpy", "spark", "hadoop", "power bi", "tableau", "etl", "sap", "salesforce", "odoo",
            "comptabilité", "compta", "audit", "recrutement", "rh", "ventes", "sales", "marketing",
            "juridique", "droit", "médical", "infirmier", "anesthésie", "soins"
        ]
        return any(k in s_lower for k in tech_keywords)

    def clean_and_validate_skill(s: str) -> Optional[str]:
        if not isinstance(s, str):
            return None
        cleaned = s.strip()
        if not cleaned:
            return None
        # Expression courte : 1 à 4 mots. Pas de phrases.
        words = cleaned.split()
        if len(words) < 1 or len(words) > 4:
            return None
        # Ne doit pas ressembler à une phrase descriptive
        if cleaned.endswith(".") or cleaned.endswith("!") or "," in cleaned or ";" in cleaned:
            return None
        return cleaned

    # Dispatch initial des compétences dans leurs pools théoriques
    must_pool = []
    nice_pool = []
    soft_pool = []
    
    def process_raw_list(lst):
        if not isinstance(lst, list):
            return [str(lst)] if lst else []
        return [str(item) for item in lst if item]

    for item in process_raw_list(must_have_raw):
        val = clean_and_validate_skill(item)
        if val:
            if is_soft_skill(val) and not is_tech_skill(val):
                soft_pool.append(val)
            else:
                must_pool.append(val)

    for item in process_raw_list(nice_to_have_raw):
        val = clean_and_validate_skill(item)
        if val:
            if is_soft_skill(val) and not is_tech_skill(val):
                soft_pool.append(val)
            else:
                nice_pool.append(val)

    for item in process_raw_list(soft_skills_raw):
        val = clean_and_validate_skill(item)
        if val:
            if is_tech_skill(val):
                nice_pool.append(val)
            else:
                soft_pool.append(val)

    # Déduplication et Priorité : must_have > nice_to_have > soft_skills
    seen_skills = set()
    final_must = []
    final_nice = []
    final_soft = []
    
    for item in must_pool:
        item_lower = item.lower()
        if item_lower not in seen_skills:
            seen_skills.add(item_lower)
            final_must.append(item)
            
    for item in nice_pool:
        item_lower = item.lower()
        if item_lower not in seen_skills:
            seen_skills.add(item_lower)
            final_nice.append(item)
            
    for item in soft_pool:
        item_lower = item.lower()
        if item_lower not in seen_skills:
            seen_skills.add(item_lower)
            final_soft.append(item)

    # Limitation du nombre de compétences par catégorie
    analysis_data["skills"] = {
        "must_have": final_must[:8],        # 5 à 8 recommandé
        "nice_to_have": final_nice[:5],    # 3 à 5 recommandé
        "soft_skills": final_soft[:6]      # 4 à 6 recommandé
    }

    # ── PROGRAMMATIC SAFETY CHECK (Stage vs Senior/Expert/Years Exp) ──────────
    contract_val = (contract_type or "").lower()
    exp_val = (experience_level or "").lower()
    
    is_blocking_stage_conflict = False
    if "stage" in contract_val:
        has_senior_expert = "senior" in exp_val or "expert" in exp_val
        numbers = [int(s) for s in re.findall(r'\d+', exp_val)]
        has_high_experience = any(n >= 5 for n in numbers)
        if has_senior_expert or has_high_experience:
            is_blocking_stage_conflict = True

    # ── NETTOYAGE DES FAUX POSITIFS D'INCOHÉRENCES (Informations manquantes) ──
    incoherences = analysis_data.get("incoherences", [])
    if not isinstance(incoherences, list):
        incoherences = [str(incoherences)]
    
    clean_incoherences = []
    for inc in incoherences:
        inc_lower = str(inc).lower()
        # Les expressions indiquant un manque/absence d'information, description, remarques, contrats standards (CDI/CDD) ou de simples descriptifs requis
        is_false_positive = any(
            x in inc_lower for x in [
                "manque", "absence", "non spécifié", "non precise", "non précisé", 
                "non renseigné", "vide", "pas spécifié", "pas précisé", "pas renseigné",
                "aucune compétence", "aucun niveau", "non fournie", "non fourni", "aucun diplôme",
                "description", "remarque", "cdi", "cdd", "pas clair",
                "requis", "obligatoire", "souhaité", "exigé", "recommandé", "suggéré",
                "niveau d'études", "niveau d'experience", "niveau d'expérience", "diplôme", "diplome"
            ]
        )
        if not is_false_positive and inc.strip():
            clean_incoherences.append(inc.strip())
            
    analysis_data["incoherences"] = clean_incoherences

    # Les avertissements de Rate Limit ne doivent pas forcer le statut MANUAL_REVIEW_REQUIRED
    real_incoherences = [
        inc for inc in clean_incoherences
        if "surcharg" not in str(inc).lower() and "rate limit" not in str(inc).lower() and "429" not in str(inc).lower()
    ]

    if is_blocking_stage_conflict:
        analysis_data["status"] = "MANUAL_REVIEW_REQUIRED"
        
        stage_incoherency_msg = f"Incohérence critique bloquante : le type de contrat est 'Stage' mais le niveau d'expérience requis est '{experience_level}'."
        
        # Check if already added to avoid duplicates
        has_duplicate = any(
            "stage" in str(inc).lower() and 
            ("expérience" in str(inc).lower() or "experience" in str(inc).lower() or "senior" in str(inc).lower() or "expert" in str(inc).lower()) 
            for inc in clean_incoherences
        )
        if not has_duplicate:
            clean_incoherences.append(stage_incoherency_msg)
        analysis_data["incoherences"] = clean_incoherences
    else:
        # If no programmatic block, check if there are other real incoherences
        if real_incoherences:
            analysis_data["status"] = "MANUAL_REVIEW_REQUIRED"
        else:
            analysis_data["status"] = "ANALYZED"

    return analysis_data
