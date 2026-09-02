import os
import json
import re
import time
from typing import List, Optional, Dict, Any
from groq import Groq

GROQ_API_KEY = os.getenv("GROQ_API_KEY")

def create_chat_completion(client, **kwargs):
    model = kwargs.get("model", "openai/gpt-oss-20b")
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

    prompt = f"""Tu es un Expert Senior en Recrutement et Talent Acquisition spécialisé dans le recrutement multi-secteurs (IT, RH, Finance, Commerce, Marketing, Logistique, Santé, Industrie, etc.).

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
- Compétences obligatoires (Must-have) fournies par le recruteur : {must_have_str}
- Compétences souhaitées (Nice-to-have) fournies par le recruteur : {nice_have_str}
- Langues requises : {lang_str}
- Description brute / remarques du recruteur : {raw_description or 'Aucune description complémentaire'}
---

Ton rôle est de réaliser une VÉRITABLE VALIDATION MÉTIER de ce besoin (et non une simple reformulation) et de produire un objet JSON strictement valide au format suivant :

{{
  "incoherences": [
    "Liste des contradictions réelles et incompatibilités majeures détectées. Si aucune contradiction, cette liste doit être strictement vide []."
  ],
  "skills": {{
    "must_have": [
      "Liste des compétences techniques/fonctionnelles obligatoires indispensables et PARFAITEMENT COHÉRENTES avec le métier."
    ],
    "nice_to_have": [
      "Liste des compétences techniques/outils secondaires et appréciés, mais non bloquants, cohérents avec le métier."
    ],
    "soft_skills": [
      "Liste des compétences comportementales/humaines clés (ex: Communication, Autonomie, Travail d'équipe)."
    ]
  }},
  "tension_marche": {{
    "niveau": "Rare" | "Compétitif" | "Abondant",
    "explication": "Brève explication de la difficulté d'embauche de ce profil sur le marché (2-3 phrases)."
  }},
  "titre_reformule": "Version normalisée et professionnelle du titre du poste, FIDÈLE à l'intention dominante du recruteur.",
  "besoin_reformule": "Reformulation professionnelle, claire et structurée du besoin du poste, FIDÈLE au positionnement et à la séniorité exprimés par le recruteur (3-5 phrases décrivant les enjeux et le rôle)."
}}

=== RÈGLE FONDAMENTALE : CORRECTION vs INCOHÉRENCE MÉTIER ===

Tu DOIS distinguer deux situations très différentes :

A) CORRECTION / NORMALISATION (à appliquer silencieusement, SANS ajouter d'incohérence) :
   - Faute d'orthographe ou de grammaire
   - Casse incorrecte
   - Formulation peu professionnelle
   - Abréviation à développer
   - Amélioration rédactionnelle SANS modification du sens ni du niveau de séniorité

B) INCOHÉRENCE MÉTIER (à signaler OBLIGATOIREMENT dans `incoherences`, JAMAIS à corriger silencieusement) :
   - Poste Senior/Expert/Directeur avec niveau d'expérience débutant ou 0-1 an
   - Stage avec 5+ ans d'expérience requis
   - Directeur avec contrat de stage alors que la description confirme un poste de direction
   - Titre et description RH mais compétences obligatoires exclusivement techniques (Kubernetes, FastAPI, Docker)
   - Poste comptable avec compétences obligatoires totalement étrangères à la comptabilité
   - Toute contradiction majeure entre titre, description, expérience, contrat ou compétences

RÈGLE ABSOLUE : Une incohérence métier ne doit JAMAIS être masquée en modifiant silencieusement `titre_reformule` ou `besoin_reformule`. Par exemple, si le titre est "Responsable RH Senior" et l'expérience est "0-1 an", tu ne dois PAS supprimer "Senior" du titre pour rendre le besoin artificiellement cohérent. Tu dois conserver "Senior" et SIGNALER la contradiction dans `incoherences`.

=== RÈGLE DE PRIORITÉ CONCORDANTE ===

Quand plusieurs champs sont cohérents entre eux et qu'un seul champ les contredit, l'intention dominante est déterminée par les champs concordants.

Exemple 1 :
  titre = "Responsable RH Senior"
  description = "Nous recherchons un Responsable RH Senior..."
  experience_level = "0 à 1 an"
→ Le titre ET la description confirment "Senior". Conserve "Senior" dans titre_reformule et besoin_reformule. Signale experience_level comme contradictoire dans incoherences.

Exemple 2 :
  titre = "Responsable RH Senior"
  description = "Nous recherchons un stagiaire PFE RH qui assistera l'équipe..."
  contract_type = "Stage"
  experience_level = "Débutant"
→ La description, le contrat et l'expérience indiquent clairement un stage. Reformule le titre vers "Stagiaire RH" ou "Stagiaire PFE RH" et signale le titre original comme incohérent.

RÈGLES MÉTIER OBLIGATOIRES POUR LA VALIDATION DES COMPÉTENCES (SKILLS) :
1. NE FAIS PLUS AVEUGLÉMENT CONFIANCE aux compétences fournies par le recruteur dans Must Have et Nice To Have. Elles doivent être VALIDÉES.
2. Raisonne comme un recruteur senior : analyse simultanément le titre, la description, le département, l'expérience et les technologies citées. Détermine si chaque compétence saisie est pertinente, secondaire ou totalement incompatible.
3. INCOMPATIBILITÉ DE COMPÉTENCES : Si une compétence saisie est MANIFESTEMENT INCOMPATIBLE avec le métier visé (ex: Kubernetes pour un poste RH, Django pour un Contrôleur de Gestion, Photoshop pour un Backend Python) ET que la description ne justifie pas sa présence, alors :
   - RETIRE-la des listes must_have et nice_to_have.
   - SIGNALE cette incompatibilité dans `incoherences` (ex: "Les compétences Kubernetes, FastAPI et Docker sont incompatibles avec un poste de Responsable RH et ne sont justifiées par aucun élément de la description.").
   Ne déplace PAS simplement une compétence incompatible vers nice_to_have pour éviter de la mettre dans must_have. Une compétence incompatible reste une incohérence.
4. RECLASSIFICATION : Si une compétence saisie est cohérente avec le métier mais secondaire (ex: Kubernetes pour un développeur Python), tu es libre de la déclasser dans nice_to_have. Ceci n'est PAS une incohérence.
5. ENRICHISSEMENT AUTOMATIQUE : Si des compétences évidentes pour le poste manquent, ENRICHIS automatiquement la liste avec les vraies compétences attendues sur le marché pour ce poste (ex: si le titre est "Digital Marketing Manager", ajoute SEO, SEA, Google Ads, Google Analytics même s'ils n'étaient pas fournis). Les compétences ajoutées doivent provenir des standards du métier, du titre, et de la description.
6. CATÉGORISATION STRICTE : 
   - Une compétence technique/métier indispensable va dans must_have.
   - Une compétence utile mais non obligatoire va dans nice_to_have.
   - Les qualités humaines vont UNIQUEMENT dans soft_skills.
   - Aucune compétence ne doit apparaître dans plusieurs catégories.
   - Limite les listes : 5 à 8 éléments pour must_have, 3 à 5 pour nice_to_have, et 4 à 6 pour soft_skills.

RÈGLES CRITIQUES D'ANALYSE ET DE RÉSOLUTION DES INCOHÉRENCES (Hors Compétences) :
1. En cas de contradiction entre les champs, détermine l'intention dominante en analysant quels champs sont concordants entre eux (règle de priorité concordante ci-dessus).
2. Si la description confirme le titre/expérience mais un autre champ les contredit (ex: experience_level), conserve le titre/expérience dans titre_reformule et besoin_reformule et signale le champ contradictoire dans `incoherences`.
3. Si la description confirme le contrat (ex: Stage) mais le titre est erroné (ex: Senior), reformule le titre de manière cohérente avec un stage (ex: Stagiaire PFE) et signale l'erreur de titre dans `incoherences`.
4. L'absence d'informations (compétences manquantes, diplôme absent) N'EST PAS une incohérence. N'ajoute rien dans `incoherences` pour cela, contente-toi d'enrichir le profil intelligemment.

RÈGLES STRICTES DE REFORMULATION DU TITRE ET DU BESOIN :
1. `titre_reformule` doit conserver le niveau de séniorité (Junior, Senior, Expert, Directeur) exprimé par l'intention dominante. Ne supprime JAMAIS un qualificatif de séniorité pour rendre le besoin artificiellement cohérent.
2. `besoin_reformule` doit réécrire les informations fournies par le recruteur de manière professionnelle, plus claire et structurée, en conservant fidèlement le positionnement et la séniorité de l'intention dominante. Il ne doit JAMAIS inventer de salaire, d'avantages, ou de localisation s'ils ne sont pas précisés en entrée.

REGLES STRICTES :
1. Réponds UNIQUEMENT avec l'objet JSON valide, sans balises ni texte avant ou après.
2. Sois pertinent et constructif pour agir comme un véritable filtre de qualité.
"""

    try:
        start_time = time.perf_counter()
        response = create_chat_completion(
            client,
            messages=[{"role": "user", "content": prompt}],
            model="openai/gpt-oss-20b",
            temperature=0.3,
            max_tokens=1500
        )
        elapsed = time.perf_counter() - start_time
        print(f"[LLM PERF] /v1/analyze-need | Model: openai/gpt-oss-20b | Duration: {elapsed:.2f}s | Success")
        raw_content = response.choices[0].message.content or "{}"
        
        # Extract JSON if contained inside code blocks
        json_match = re.search(r"```(?:json)?\s*([\s\S]+?)```", raw_content)
        clean_json_str = json_match.group(1).strip() if json_match else raw_content.strip()

        try:
            analysis_data = json.loads(clean_json_str)
        except json.JSONDecodeError as exc:
            analysis_data = get_default_analysis(title, raw_description, raw_content)
            
    except Exception as exc:
        elapsed = time.perf_counter() - start_time if 'start_time' in locals() else 0
        print(f"[LLM PERF] /v1/analyze-need | Model: openai/gpt-oss-20b | Duration: {elapsed:.2f}s | Error: {exc}")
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

    # ── PROGRAMMATIC SAFETY CHECKS ─────────────────────────────────────────────
    contract_val = (contract_type or "").lower()
    exp_val = (experience_level or "").lower()
    title_val = (title or "").lower()
    
    is_blocking_stage_conflict = False
    if "stage" in contract_val:
        has_senior_expert = "senior" in exp_val or "expert" in exp_val
        numbers = [int(s) for s in re.findall(r'\d+', exp_val)]
        has_high_experience = any(n >= 5 for n in numbers)
        if has_senior_expert or has_high_experience:
            is_blocking_stage_conflict = True

    # Safety check: Titre Senior/Expert/Directeur + Expérience Débutant/0-1 an
    is_seniority_exp_conflict = False
    seniority_keywords = ["senior", "expert", "directeur", "directrice", "head of", "chef de"]
    junior_keywords = ["débutant", "debutant", "junior", "0 à 1", "0-1", "moins d'un an", "moins de 1 an"]
    title_has_seniority = any(kw in title_val for kw in seniority_keywords)
    exp_has_junior = any(kw in exp_val for kw in junior_keywords)
    if title_has_seniority and exp_has_junior and "stage" not in contract_val:
        is_seniority_exp_conflict = True

    # ── NETTOYAGE DES FAUX POSITIFS D'INCOHÉRENCES (Informations manquantes) ──
    # On filtre UNIQUEMENT les phrases qui signalent une ABSENCE d'information,
    # PAS les contradictions légitimes entre champs.
    incoherences = analysis_data.get("incoherences", [])
    if not isinstance(incoherences, list):
        incoherences = [str(incoherences)]
    
    # Patterns spécifiques indiquant une absence d'info (pas une contradiction)
    _ABSENCE_PATTERNS = [
        "manque de", "absence de", "absence d'",
        "non spécifié", "non precise", "non précisé", "non précisée",
        "non renseigné", "non renseignée",
        "pas spécifié", "pas précisé", "pas renseigné",
        "non fourni", "non fournie",
        "n'a pas été", "n'est pas spécifié", "n'est pas précisé", "n'est pas renseigné",
        "aucune compétence fourni", "aucun niveau fourni", "aucun diplôme fourni",
        "champ vide", "donnée manquante", "information manquante",
    ]
    
    clean_incoherences = []
    for inc in incoherences:
        inc_str = str(inc).strip()
        if not inc_str:
            continue
        inc_lower = inc_str.lower()
        # Vérifier si la phrase signale uniquement une absence d'information
        is_absence_only = any(pattern in inc_lower for pattern in _ABSENCE_PATTERNS)
        if not is_absence_only:
            clean_incoherences.append(inc_str)
            
    analysis_data["incoherences"] = clean_incoherences

    if is_blocking_stage_conflict:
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

    if is_seniority_exp_conflict:
        seniority_incoherency_msg = f"Le niveau d'expérience indiqué ('{experience_level}') est incompatible avec le positionnement Senior/Expert du poste '{title}'."
        
        # Check if already added to avoid duplicates
        has_duplicate = any(
            ("expérience" in str(inc).lower() or "experience" in str(inc).lower()) and 
            ("senior" in str(inc).lower() or "expert" in str(inc).lower() or "incompatible" in str(inc).lower() or "incohéren" in str(inc).lower())
            for inc in clean_incoherences
        )
        if not has_duplicate:
            clean_incoherences.append(seniority_incoherency_msg)
        analysis_data["incoherences"] = clean_incoherences

    # Les avertissements de Rate Limit ne doivent pas forcer le statut MANUAL_REVIEW_REQUIRED
    real_incoherences = [
        inc for inc in clean_incoherences
        if "surcharg" not in str(inc).lower() and "rate limit" not in str(inc).lower() and "429" not in str(inc).lower()
    ]

    # Règle déterministe pour le statut
    if is_blocking_stage_conflict or is_seniority_exp_conflict or real_incoherences:
        analysis_data["status"] = "MANUAL_REVIEW_REQUIRED"
    else:
        analysis_data["status"] = "ANALYZED"

    return analysis_data
