import os
import json
import time
from groq import Groq
from pydantic import ValidationError

from app.schemas.candidate import CandidateSchema

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    # It might be loaded later, so let's instantiate the client lazily or inside the function
    pass

def parse_resume_with_llm(resume_text: str) -> CandidateSchema:
    """
    Calls the Groq LLM to parse raw resume text into a structured CandidateSchema.
    """
    client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    
    # Get the JSON schema of our Pydantic model to guide the LLM
    schema_definition = CandidateSchema.model_json_schema()
    
    # Truncate resume text to ensure we don't blow up the TPM rate limit or confuse the model
    # 10000 chars is roughly 2500 tokens.
    max_chars = 10000
    if len(resume_text) > max_chars:
        resume_text = resume_text[:max_chars] + "\n...[TRUNCATED DUE TO LENGTH]"

    prompt = f"""You are an expert HR Data Extraction AI.
Your task is to parse the following resume text and extract all relevant information exactly according to the provided JSON Schema.

IMPORTANT RULES:
- Output ONLY a valid JSON object matching the schema below.
- Do not invent any information. If a field is completely missing in the resume, leave it as null (or empty list for lists).
- BE CONCISE. Summarize the description of experiences and projects to be extremely brief (max 1-2 short sentences). If the candidate has many experiences, limit to the 4 most recent ones to ensure the JSON is not too long.
- Extract ALL skills mentioned.
- CRITICAL: Functional, business, and tool-specific skills such as "Odoo", "ERP", "Paramétrage fonctionnel", "RH", "Comptabilité", "CRM", "Agile", "Scrum", "Gestion de projet", "Git", "Jira", and "SQL" MUST be extracted. If they do not perfectly fit into standard IT categories (languages, frameworks, databases, etc.), you MUST place them into the `tech_skills.other` list. Do NOT discard any of these skills.
- Calculate `years_of_experience` based on the dates provided in the resume (use 0 if none is found).
- Determine `education_level` (e.g., "Bac+5", "Licence", "Master", "Ingénieur") based on the highest degree.
- Determine `domain` (e.g., "IT", "Finance", "RH", "Marketing", "Commercial") based on the overall profile.
- ABSOLUTELY NO MARKDOWN FORMATTING. Do NOT wrap the JSON in ```json or ``` blocks.
- Output MUST start directly with {{ and end directly with }}.

JSON SCHEMA TO FOLLOW:
{json.dumps(schema_definition, indent=2, ensure_ascii=False)}

---
RESUME TEXT:
{resume_text}
"""

    try:
        start_time = time.perf_counter()
        
        # --- AUDIT DEBUG LOGS ---
        print("\n" + "="*50)
        print("[AUDIT DEBUG] DÉBUT DE L'ANALYSE DU CV")
        print(f"[AUDIT DEBUG] 1. Longueur du texte extrait : {len(resume_text)} caractères")
        print(f"[AUDIT DEBUG] 2. Extrait (500 premiers caractères) :\n{resume_text[:500]}\n...")
        
        # Use a highly capable model with strict JSON format enforcement
        model_name = "openai/gpt-oss-120b"
        max_t = 3500
        print(f"[AUDIT DEBUG] 3. Modèle configuré : {model_name}, max_tokens : {max_t}")
        
        chat_completion = client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model=model_name,
            temperature=0,
            max_tokens=max_t
        )
        elapsed = time.perf_counter() - start_time
        
        finish_reason = chat_completion.choices[0].finish_reason
        raw_response = chat_completion.choices[0].message.content or "{}"
        
        print(f"[AUDIT DEBUG] 4. finish_reason Groq : {finish_reason}")
        print(f"[AUDIT DEBUG] 5. Longueur de raw_response : {len(raw_response)} caractères")
        print(f"[AUDIT DEBUG] 6. Durée appel LLM : {elapsed:.2f}s")
        # ------------------------

        try:
            import re
            # Extract JSON block if surrounded by markdown
            match = re.search(r"```(?:json)?\s*([\s\S]+?)```", raw_response)
            clean_json = match.group(1) if match else raw_response
            
            # Clean up trailing commas (a very common LLM hallucination that breaks json.loads)
            clean_json = re.sub(r',\s*([\]}])', r'\1', clean_json)
            
            parsed_data = json.loads(clean_json)
            print("[AUDIT DEBUG] 7. json.loads : SUCCÈS")
        except Exception as e:
            print(f"[AUDIT DEBUG] 7. json.loads : ÉCHEC -> {str(e)}")
            raise ValueError(f"LLM returned invalid JSON (decode error): {e}")
        
        # Heuristic check for empty/hallucinated JSON output
        if not parsed_data.get("personal_info") and not parsed_data.get("experiences") and not parsed_data.get("education"):
            if len(resume_text.strip()) > 50:
                raise ValueError("LLM generated an empty or completely unpopulated schema despite valid resume text input.")
        
        # Validate against our Pydantic model
        try:
            candidate = CandidateSchema(**parsed_data)
            print("[AUDIT DEBUG] 8. Validation Pydantic : SUCCÈS")
            print("="*50 + "\n")
            return candidate
        except ValidationError as ve:
            print(f"[AUDIT DEBUG] 8. Validation Pydantic : ÉCHEC -> {str(ve)}")
            print("="*50 + "\n")
            raise ValueError(f"Failed to validate LLM output against CandidateSchema: {str(ve)}")
            
    except Exception as e:
        elapsed = time.perf_counter() - start_time if 'start_time' in locals() else 0
        print(f"[LLM PERF] /v1/parse-cv | Model: {model_name} | Duration: {elapsed:.2f}s | Error: {e}")
        raise Exception(f"Failed to parse resume with LLM: {str(e)}")
