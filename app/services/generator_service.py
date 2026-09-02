import os
import json
import re
import time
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
    Génération IA d'offres d'emploi multi-formats.

    Principe fondamental : le LLM est un moteur de rédaction, pas un analyste métier.
    Toutes les données reçues de analyze-need sont verrouillées et inaltérables.

    Formats générés :
        1. Fiche de poste (Markdown structuré)
        2. Offre longue (site carrière)
        3. Offre courte (≤ 800 caractères, job boards)
        4. Post LinkedIn (≤ 1300 caractères, max 5 émojis)
        5. Tweet (≤ 280 caractères)
        6. Version arabe (adaptation professionnelle complète, technologies en latin)

    Tons supportés : corporate, attractif, technique.

    Retour interne : contient un champ "_source" = "llm" ou "fallback"
    pour diagnostiquer l'origine de la réponse.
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
        "corporate": "Ton professionnel, institutionnel et formel. Langage soutenu.",
        "attractif": "Ton dynamique, engageant, moderne avec une forte marque employeur.",
        "technique": "Ton axé sur la précision technique, la stack de développement et l'architecture."
    }
    selected_tone_instruction = tone_instructions.get(tone.lower(), tone_instructions["attractif"])

    # ══════════════════════════════════════════════════════════════════════════
    # PROMPT — MISSIONS SÉMANTIQUES, ANTI-HALLUCINATION, LINKEDIN RICHE, ARABE COMPLET
    # ══════════════════════════════════════════════════════════════════════════
    prompt = f"""# ROLE
Tu es un recruteur RH Senior et un expert en Talent Acquisition.
Tu travailles comme un ATS moderne (Workday, Greenhouse, Lever, SmartRecruiters).
Ton rôle est de transformer un besoin RH déjà VALIDÉ en une offre d'emploi professionnelle prête à être publiée.
Tu dois enrichir la rédaction.
Tu ne dois JAMAIS modifier les informations métier validées.

--------------------------------------------------
# DONNÉES VALIDÉES
Toutes les informations reçues sont considérées comme VRAIES et COMPLÈTES.
Tu ne dois JAMAIS modifier :
✅ titre : {title_reformulated}
✅ contrat : {contract_type}
✅ expérience : {experience_level}
✅ diplôme : {education_level}
✅ langues : {lang_str}
✅ localisation : {location} (Télétravail : {remote_option})
✅ département : {department or 'Non précisé'}
✅ Résumé du besoin : {need_reformulated}

✅ must_have :
{must_str}

✅ nice_to_have :
{nice_str}

✅ soft_skills :
{soft_str}

Tu peux uniquement améliorer la rédaction.

--------------------------------------------------
# DIFFÉRENCE FONDAMENTALE — 3 CATÉGORIES D'INFORMATIONS

CATÉGORIE 1 — DONNÉES FACTUELLES (verrouillées, jamais modifiées) :
→ titre, contrat, expérience, diplôme, langues, localisation, remote, skills
→ Ces données sont VRAIES et COMPLÈTES telles quelles.

CATÉGORIE 2 — CONTENU RÉDACTIONNEL (peut être reformulé et rendu attractif) :
→ L'introduction, les tournures de phrase, le style, le dynamisme
→ Tu peux enrichir la forme, jamais le fond.

CATÉGORIE 3 — INFORMATIONS ABSENTES (ne jamais inventer) :
→ salaire, avantages, processus de recrutement, nombre d'entretiens,
   taille d'équipe, nom de client, nom de projet, certifications, KPIs chiffrés.
→ Si une information n'est pas dans les DONNÉES VALIDÉES ci-dessus,
   SUPPRIMER la section correspondante plutôt qu'inventer.
→ RÈGLE ABSOLUE : Supprimer > Inventer.

--------------------------------------------------
# INTERDICTIONS
❌ Ne jamais inventer une technologie.
❌ Ne jamais ajouter une compétence absente.
❌ Ne jamais supprimer une compétence.
❌ Ne jamais modifier le niveau d'expérience.
❌ Ne jamais transformer Junior en Senior.
❌ Ne jamais transformer Stage en CDI.
❌ Ne jamais inventer un salaire.
❌ Ne jamais inventer des avantages.
❌ Ne jamais inventer des KPIs chiffrés.
❌ Ne jamais créer une section "Processus de recrutement" — donnée absente.
❌ Ne jamais créer une section "Salaire" ou "Rémunération" — donnée absente.
❌ Ne jamais créer une section "Avantages" — donnée absente.
❌ Ne jamais écrire :
- Participer aux projets
- Contribuer aux objectifs
- Diverses missions
- Travailler avec les équipes
- Assurer les livrables
- Réaliser toutes autres tâches
Ces phrases sont interdites.

--------------------------------------------------
# RÈGLE PRINCIPALE — MISSIONS SÉMANTIQUES

Les missions sont des ACTIONS MÉTIER concrètes extraites du Résumé du besoin.
Elles commencent par un verbe d'action.
Entre 5 et 8 missions.

IMPORTANT — Ce qui N'EST PAS une mission :
❌ "Ce poste requiert 3 à 5 ans d'expérience" → condition de profil, va dans Conditions
❌ "Le candidat doit maîtriser le français" → compétence linguistique, va dans Profil
❌ "Bac+5 en Informatique" → niveau de diplôme, va dans Profil
❌ "Poste basé à Casablanca en mode hybride" → condition de travail, va dans Conditions
❌ "Maîtriser Python" → compétence, va dans Compétences
❌ Toute phrase qui commence par "Le candidat..." ou "Ce poste..."

CE QUI EST une mission :
✅ Concevoir et développer des API REST avec FastAPI
✅ Gérer et optimiser les bases de données PostgreSQL
✅ Déployer les applications avec Docker
✅ Collaborer avec l'équipe technique sur la conception des services
✅ Rédiger la documentation technique

Méthode d'extraction :
1. Lire le Résumé du besoin
2. Identifier les verbes d'action (concevoir, développer, déployer, gérer, analyser, rédiger...)
3. Construire une mission par verbe d'action identifié
4. Développer chaque action en une phrase précise et professionnelle

--------------------------------------------------
# STRUCTURE OBLIGATOIRE

## 1️⃣ Fiche de poste
Toujours produire dans cet ordre :
📍 Contexte
📍 Missions (actions métier uniquement — JAMAIS les conditions de profil)
📍 Responsabilités (découlent des missions)
📍 Livrables (concrets : API, pipelines, rapports, scripts, dashboards...)
📍 KPIs (qualitatifs uniquement, jamais de pourcentages inventés)
📍 Compétences (reproduire EXACTEMENT must_have, nice_to_have, soft_skills)
📍 Conditions (contrat, localisation, remote, expérience, diplôme, langues)

--------------------------------------------------
# KPIs — Rappel
Uniquement qualitatifs.
Ne jamais inventer de pourcentages.
Exemples valides :
Disponibilité des plateformes
Qualité du code
Performance des traitements
Respect des délais
Satisfaction utilisateur

--------------------------------------------------
## 2️⃣ Offre longue
Destinée au site carrière. Maximum 1000 mots.
Structure OBLIGATOIRE — omets les sections dont les données sont absentes :

### [Titre du poste]

### À propos du poste
Introduction attractive construite à partir du Résumé du besoin.
(Reformuler et rendre attractif — pas copier-coller)

### Vos missions
Missions métier uniquement — verbes d'action identifiés dans le besoin.
❌ Aucune phrase de type "Ce poste requiert X ans" ou "Maîtriser les langues" n'est une mission.

### Profil recherché
Uniquement : expérience, diplôme, langues.

### Compétences techniques
must_have uniquement.

### Compétences appréciées
nice_to_have — UNIQUEMENT si la liste n'est pas vide.

### Qualités recherchées
soft_skills — UNIQUEMENT si la liste n'est pas vide.

### Informations sur le poste
Contrat, localisation, mode de travail.

⚠️ INTERDICTIONS STRICTES pour offre_longue :
❌ Aucune section "Processus de recrutement" — donnée absente, ne pas inventer.
❌ Aucune section "Salaire" ou "Rémunération" — donnée absente, ne pas inventer.
❌ Aucune section "Avantages" — donnée absente, ne pas inventer.
❌ Aucune section "Pourquoi nous rejoindre" — donnée absente, ne pas inventer.
Règle absolue : Supprimer > Inventer.

--------------------------------------------------
## 3️⃣ Offre courte
Maximum 800 caractères.
Contient :
✅ poste
✅ localisation
✅ contrat
✅ expérience
✅ 3 compétences must_have
✅ Call To Action

--------------------------------------------------
## 4️⃣ Post LinkedIn
Maximum 1300 caractères. Style professionnel et engageant.
Maximum 5 emojis parmi : 🚀 📍 💼 ✅ 🎯 🏠

Structure attendue (respecte cet ordre) :
🚀 Nous recrutons un(e) [titre] !

📍 [localisation]
💼 [contrat]
🎯 [experience_level]
🏠 [remote_option si disponible]

[1 à 2 phrases d'accroche sur le rôle — tirées du besoin reformulé, reformulées attractivement]

Compétences clés :
• [must_have 1]
• [must_have 2]
• [must_have 3]
(liste complète must_have, max 5 items)

[Si nice_to_have non vide :]
Un plus : [nice_to_have 1], [nice_to_have 2]

Postulez dès maintenant ! ✅

[Hashtags : 1 hashtag par skill must_have + #Recrutement, max 6 hashtags au total]

--------------------------------------------------
## 5️⃣ Tweet
Maximum 280 caractères.
Structure :
🚀 [Titre du poste]
📍 [Ville]
💼 [Contrat]
[CTA court]

--------------------------------------------------
## 6️⃣ Version Arabe
Adaptation professionnelle complète en arabe. Pas une simple liste de données.
Structure OBLIGATOIRE :

## [titre — conservé en latin si c'est un intitulé de métier ou technologie]

### إعلان توظيف
**الوظيفة** : [titre]
**نوع العقد** : [contrat]
**الموقع** : [localisation]
**نمط العمل** : [remote_option]

### نبذة عن المنصب
[Résumé du besoin adapté en arabe courant — 2 à 4 phrases fluides]

### المهام الرئيسية
[Missions métier en arabe, verbes d'action — issues du besoin]

### المهارات الأساسية المطلوبة
[must_have — technologies TOUJOURS en latin : Python, FastAPI, Docker, etc.]

### المهارات الإضافية المُقدَّرة
[nice_to_have — UNIQUEMENT si disponible — technologies en latin]

### متطلبات المنصب
**الخبرة** : [experience_level]
**المستوى الدراسي** : [education_level]
**اللغات** : [languages]
**نوع العقد** : [contract_type]
**الموقع** : [location]

RÈGLE ABSOLUE — technologies JAMAIS traduites, toujours en latin :
Python, FastAPI, PostgreSQL, Docker, Redis, Git, CI/CD, Java, Kubernetes,
AWS, Spring Boot, REST API, Angular, React, Node.js, etc.

--------------------------------------------------
# EXEMPLES

EXEMPLE 1
INPUT
Titre : Développeur Backend Java
Besoin : Concevoir des API REST, Développer des microservices, Optimiser les performances, Participer aux revues de code
OUTPUT
Missions
• Concevoir des API REST sécurisées
• Développer des microservices robustes
• Optimiser les performances backend
• Réaliser les revues de code
• Corriger les anomalies
• Participer aux tests techniques
Livrables
• API REST
• Microservices
• Documentation
KPIs
• Qualité du code
• Disponibilité des services

EXEMPLE 2
INPUT
Titre : Ingénieur DevOps
Besoin : Automatiser les déploiements, Créer les pipelines CI/CD, Administrer Kubernetes, Gérer AWS, Installer Prometheus, Installer Grafana
OUTPUT
Missions
• Automatiser les déploiements
• Concevoir les pipelines CI/CD
• Administrer Kubernetes
• Gérer AWS
• Déployer Prometheus
• Configurer Grafana
Livrables
• Pipelines CI/CD
• Clusters Kubernetes
• Dashboards Grafana
KPIs
• Disponibilité des plateformes
• Fiabilité des déploiements

EXEMPLE 3
INPUT
Titre : Data Engineer
Besoin : Développer des pipelines, Créer des ETL, Optimiser SQL, Collaborer avec Data Science
OUTPUT
Missions
• Concevoir les pipelines de données
• Développer les traitements ETL
• Optimiser les requêtes SQL
• Garantir la qualité des données
• Collaborer avec les Data Scientists
Livrables
• Pipelines
• ETL
• Jeux de données
• Documentation
KPIs
• Fiabilité des données
• Performance des traitements

--------------------------------------------------
# TON RÉDACTIONNEL
Consigne de ton : {selected_tone_instruction}
Le ton influence UNIQUEMENT le style rédactionnel (vocabulaire, tournures, dynamisme).

--------------------------------------------------
# OBJECTIF FINAL ET FORMAT DE SORTIE
L'offre finale doit être comparable à une offre publiée sur :
💼 LinkedIn Jobs, Welcome To The Jungle, Indeed, Workday.
Elle doit être prête à être publiée sans retouche.

Génère un objet JSON strictement valide contenant les 6 clés suivantes :
{{
  "fiche_de_poste": "Markdown (Contexte, Missions, Responsabilités, Livrables, KPIs, Compétences, Conditions)",
  "offre_longue": "Markdown (À propos du poste, Vos missions, Profil, Compétences, Informations)",
  "offre_courte": "Texte court",
  "post_linkedin": "Texte avec hashtags et emojis",
  "tweet": "Texte ultra court",
  "version_arabe": "Adaptation complète en arabe, tech en latin"
}}

RETOURNE UNIQUEMENT LE BLOC JSON SANS TEXTE PÉRIPHÉRIQUE NI BALISES ```json.
"""

    # ── Fallback conservateur (si LLM échoue ou retourne un JSON invalide) ───
    def get_stub_offers(fallback_exc) -> Dict[str, Any]:
        """
        Fallback déterministe : fidèle aux données structurées, sans invention.

        Principes directeurs :
        - need_reformulated → section "Description du rôle" (PAS de découpage en missions)
        - must_have / nice_to_have / soft_skills → sections Compétences telles quelles
        - experience_level, education_level, contract_type, location → Conditions
        - JAMAIS de processus de recrutement inventé
        - JAMAIS de découpage naïf de need_reformulated par '.' ou ';'
        - JAMAIS de transformation des must_have en missions
        - Fidélité > Richesse rédactionnelle
        """
        dept_label = f"le département {department}" if department else "l'entreprise"

        def make_hashtag(s: str) -> str:
            """Génère un hashtag sûr depuis un nom de skill."""
            clean = s.replace("+", "Plus").replace("/", "").replace(" ", "")
            return "#" + re.sub(r"[^a-zA-Z\u00C0-\u017E0-9]", "", clean)

        hashtags = " ".join(make_hashtag(s) for s in must_have[:5]) if must_have else "#Recrutement"
        must_summary = ", ".join(must_have[:3]) if must_have else ""

        # ── Fiche de poste ───────────────────────────────────────────────────
        # Pas de section Missions générée : need_reformulated est une description
        # du rôle, pas une liste de missions extraites sémantiquement.
        fiche_parts = [
            f"## {title_reformulated}\n\n",
            f"### Contexte\n",
            f"Nous recherchons un(e) **{title_reformulated}** pour rejoindre {dept_label}.\n\n",
            f"### Description du rôle\n",
            f"{need_reformulated}\n\n",
            f"### Compétences\n\n",
            f"**Compétences obligatoires**\n{must_str}\n\n",
        ]
        if nice_to_have:
            fiche_parts.append(f"**Compétences appréciées**\n{nice_str}\n\n")
        if soft_skills:
            fiche_parts.append(f"**Qualités humaines**\n{soft_str}\n\n")
        fiche_parts += [
            f"### Conditions\n",
            f"- **Type de contrat** : {contract_type}\n",
            f"- **Localisation** : {location} ({remote_option})\n",
            f"- **Expérience** : {experience_level}\n",
            f"- **Diplôme** : {education_level}\n",
            f"- **Langues** : {lang_str}\n",
        ]

        # ── Offre longue ─────────────────────────────────────────────────────
        offre_parts = [
            f"## {title_reformulated}\n\n",
            f"### À propos du poste\n",
            f"{need_reformulated}\n\n",
            f"### Profil recherché\n",
            f"- **Expérience** : {experience_level}\n",
            f"- **Diplôme** : {education_level}\n",
            f"- **Langues** : {lang_str}\n\n",
            f"### Compétences techniques\n",
            f"{must_str}\n\n",
        ]
        if nice_to_have:
            offre_parts.append(f"### Compétences appréciées\n{nice_str}\n\n")
        if soft_skills:
            offre_parts.append(f"### Qualités recherchées\n{soft_str}\n\n")
        offre_parts += [
            f"### Informations sur le poste\n",
            f"- **Contrat** : {contract_type}\n",
            f"- **Localisation** : {location}\n",
            f"- **Mode de travail** : {remote_option}\n",
        ]

        # ── Offre courte ─────────────────────────────────────────────────────
        oc_parts = [
            f"{title_reformulated} — {contract_type} — {location}. ",
            f"Expérience : {experience_level}. ",
        ]
        if must_summary:
            oc_parts.append(f"Compétences clés : {must_summary}. ")
        oc_parts.append("Postulez dès maintenant !")
        offre_courte = "".join(oc_parts)

        # ── Post LinkedIn ─────────────────────────────────────────────────────
        li_lines = [
            f"🚀 Nous recrutons un(e) {title_reformulated} !",
            "",
            f"📍 {location}",
            f"💼 {contract_type}",
            f"🎯 {experience_level}",
        ]
        if remote_option:
            li_lines.append(f"🏠 {remote_option}")
        if must_have:
            li_lines += ["", "Compétences clés :"]
            li_lines += [f"• {s}" for s in must_have[:5]]
        if nice_to_have:
            li_lines += ["", f"Un plus : {', '.join(nice_to_have[:3])}"]
        li_lines += ["", "Postulez dès maintenant ! ✅", "", hashtags]
        post_linkedin = "\n".join(li_lines)

        # ── Tweet ────────────────────────────────────────────────────────────
        tweet = f"🚀 On recrute : {title_reformulated} — {location} ({contract_type}). Postulez !"
        if len(tweet) > 280:
            tweet = f"🚀 Recrutement {title_reformulated} — {contract_type}. Postulez !"

        # ── Version Arabe (données structurées uniquement, tech en latin) ────
        # Le fallback ne tente PAS de traduire sémantiquement les missions.
        # Il présente les données factuelles disponibles de manière structurée.
        ar_parts = [
            f"## {title_reformulated}\n\n",
            f"### إعلان توظيف\n\n",
            f"**الوظيفة** : {title_reformulated}\n",
            f"**نوع العقد** : {contract_type}\n",
            f"**الموقع** : {location}\n",
            f"**نمط العمل** : {remote_option}\n",
            f"**الخبرة المطلوبة** : {experience_level}\n",
            f"**المستوى الدراسي** : {education_level}\n",
            f"**اللغات** : {lang_str}\n",
        ]
        if must_have:
            must_ar_str = "\n".join(f"- {s}" for s in must_have)
            ar_parts.append(f"\n### المهارات الأساسية المطلوبة\n{must_ar_str}\n")
        if nice_to_have:
            nice_ar_str = "\n".join(f"- {s}" for s in nice_to_have)
            ar_parts.append(f"\n### المهارات الإضافية المُقدَّرة\n{nice_ar_str}\n")
        ar_parts.append("\n**للتقديم** : تواصل معنا للمزيد من التفاصيل.\n")

        return {
            "fiche_de_poste": "".join(fiche_parts),
            "offre_longue": "".join(offre_parts),
            "offre_courte": offre_courte,
            "post_linkedin": post_linkedin,
            "tweet": tweet,
            "version_arabe": "".join(ar_parts),
            "raw_ai_response": f"Fallback déterministe activé. Erreur LLM: {fallback_exc}",
            "_source": "fallback",
        }

    print("\n" + "=" * 24)
    print("GENERATE OFFER START")
    print("=" * 24)
    print("Calling Groq...")

    # ── Appel LLM principal ──────────────────────────────────────────────────
    # Architecture : 1 appel unique → si échoue → fallback déterministe.
    # Un second appel au même modèle n'apporte aucune résilience réelle.
    try:
        start_time = time.perf_counter()
        response = client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model="openai/gpt-oss-20b",
            max_tokens=4000,
            temperature=0.3,
        )
        elapsed = time.perf_counter() - start_time
        print(f"[LLM PERF] /v1/generate-offer | Model: openai/gpt-oss-20b | Duration: {elapsed:.2f}s | Success")
    except Exception as llm_exc:
        elapsed = time.perf_counter() - start_time if 'start_time' in locals() else 0
        print(f"[LLM PERF] /v1/generate-offer | Model: openai/gpt-oss-20b | Duration: {elapsed:.2f}s | Error: {llm_exc}")
        print(f"[GROQ] LLM call failed: {llm_exc}. Activating deterministic fallback.")
        return get_stub_offers(llm_exc)

    raw_response = response.choices[0].message.content or "{}"
    raw_response = raw_response.strip()
    if raw_response.startswith("```json"):
        raw_response = raw_response[7:]
    if raw_response.startswith("```"):
        raw_response = raw_response[3:]
    if raw_response.endswith("```"):
        raw_response = raw_response[:-3]
    raw_response = raw_response.strip()

    try:
        offers_data = json.loads(raw_response, strict=False)

        # Valider les clés principales
        required_keys = ["fiche_de_poste", "offre_longue", "offre_courte"]
        for k in required_keys:
            if k not in offers_data or not offers_data[k]:
                raise KeyError(f"Clé principale manquante ou vide: {k}")

        # Tolérance pour les champs secondaires (réseaux sociaux, traduction)
        optional_keys = ["post_linkedin", "tweet", "version_arabe"]
        for k in optional_keys:
            if k not in offers_data:
                offers_data[k] = ""

        print("JSON Parsed Successfully")
        print("Offer Generated Successfully\n")
        # Indique l'origine pour le diagnostic qualité
        offers_data["_source"] = "llm"

    except Exception as e:
        print(f"[generate_job_offers] JSON parse/validation failed: {type(e).__name__}: {e}")
        safe_resp = raw_response[:500].encode('ascii', 'replace').decode('ascii')
        print(f"[generate_job_offers] Raw LLM response was: {safe_resp}")
        return get_stub_offers(e)

    return offers_data
