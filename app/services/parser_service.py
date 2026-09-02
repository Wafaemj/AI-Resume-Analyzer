from app.schemas.candidate import CandidateSchema
from app.services.extractor import extract_cv_text
from app.services.normalizer import clean_text
from app.services.llm_parser import parse_resume_with_llm

def process_cv(file_bytes: bytes, filename: str, content_type: str = None) -> CandidateSchema:
    """
    Main orchestrator for the CV parsing pipeline.
    1. Extract text from the file (handles PDF, DOCX, Images).
    2. Normalize the extracted text.
    3. Parse the clean text using an LLM into a structured Pydantic schema.
    """
    
    # 1. Extraction
    print(f"[PARSER SERVICE] Extracting text from {filename}...")
    raw_text = extract_cv_text(file_bytes, filename, content_type)
    
    if not raw_text or not raw_text.strip():
        raise ValueError("Could not extract any text from the provided file.")
        
    # 2. Normalization
    print(f"[PARSER SERVICE] Normalizing text...")
    cleaned_text = clean_text(raw_text)
    
    # 3. LLM Parsing
    print(f"[PARSER SERVICE] Parsing text with LLM...")
    candidate_schema = parse_resume_with_llm(cleaned_text)
    
    print(f"[PARSER SERVICE] Successfully parsed CV for {candidate_schema.personal_info.name}")
    
    return candidate_schema
