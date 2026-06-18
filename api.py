import os
import re
import io
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from pydantic import BaseModel
from dotenv import load_dotenv

# Extract PDF
from pdfminer.high_level import extract_text

# Similarity
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

# LLM
from groq import Groq

# Load environment variables
load_dotenv()
api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise RuntimeError("GROQ_API_KEY environment variable is not set. Please check your .env file.")

# Initialize FastAPI app
app = FastAPI(
    title="AI Resume Analyzer API",
    description="API to score a candidate's resume against a job description.",
    version="1.0.0"
)

# Load the Sentence Transformer model globally to avoid reloading on each request
ats_model = SentenceTransformer('sentence-transformers/all-mpnet-base-v2')

def extract_pdf_text(file_bytes: bytes) -> str:
    try:
        # pdfminer expects a file-like object
        extracted_text = extract_text(io.BytesIO(file_bytes))
        return extracted_text
    except Exception as e:
        raise Exception(f"Could not extract text from the PDF file: {str(e)}")

def calculate_similarity_bert(text1: str, text2: str) -> float:
    # Encode the texts directly to embeddings
    embeddings1 = ats_model.encode([text1])
    embeddings2 = ats_model.encode([text2])
    
    # Calculate cosine similarity
    similarity = cosine_similarity(embeddings1, embeddings2)[0][0]
    return float(similarity)

def get_report(resume: str, job_desc: str) -> str:
    client = Groq(api_key=api_key)

    prompt = f"""
    # Context:
    - You are an AI Resume Analyzer, you will be given Candidate's resume and Job Description of the role he is applying for.

    # Instruction:
    - Analyze candidate's resume based on the possible points that can be extracted from job description,and give your evaluation on each point with the criteria below:  
    - Consider all points like required skills, experience,etc that are needed for the job role.
    - Calculate the score to be given (out of 5) for every point based on evaluation at the beginning of each point with a detailed explanation.  
    - If the resume aligns with the job description point, mark it with ✅ and provide a detailed explanation.  
    - If the resume doesn't align with the job description point, mark it with ❌ and provide a reason for it.  
    - If a clear conclusion cannot be made, use a ⚠️ sign with a reason.  
    - The Final Heading should be "Suggestions to improve your resume:" and give where and what the candidate can improve to be selected for that job role.

    # Inputs:
    Candidate Resume: {resume}
    ---
    Job Description: {job_desc}

    # Output:
    - Each any every point should be given a score (example: 3/5 ). 
    - Mention the scores and relevant emoji at the beginning of each point and then explain the reason.
    """

    chat_completion = client.chat.completions.create(
        messages=[{"role": "user", "content": prompt}],
        model="llama-3.3-70b-versatile",
    )
    return chat_completion.choices[0].message.content

def extract_scores(text: str) -> list[float]:
    # Regular expression pattern to find scores in the format x/5
    pattern = r'(\d+(?:\.\d+)?)/5'
    matches = re.findall(pattern, text)
    scores = [float(match) for match in matches]
    return scores

class ScoreResponse(BaseModel):
    ats_similarity_score_percentage: float
    ai_average_score_percentage: float
    ai_analysis_report: str

@app.post("/v1/score_candidate", response_model=ScoreResponse, summary="Score a candidate's resume")
async def score_candidate(
    resume_file: UploadFile = File(..., description="The candidate's CV in PDF format"),
    job_description: str = Form(..., description="The textual job description")
):
    # 1. Validate file type
    if not resume_file.filename.endswith(".pdf") and resume_file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="Uploaded file must be a PDF")
    
    # Read the file contents
    file_bytes = await resume_file.read()
    
    # 2. Extract text from PDF
    try:
        resume_text = extract_pdf_text(file_bytes)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    # Ensure there is enough text to evaluate
    if not resume_text.strip():
        raise HTTPException(status_code=400, detail="The uploaded PDF appears to be empty or unreadable.")
    
    # 3. Calculate Similarity Score
    try:
        ats_score_raw = calculate_similarity_bert(resume_text, job_description)
        ats_score_percentage = round(ats_score_raw * 100, 2)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to calculate similarity score: {str(e)}")

    # 4. Generate AI Report
    try:
        report = get_report(resume_text, job_description)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate AI analysis report: {str(e)}")
    
    # 5. Extract average score from AI report
    report_scores = extract_scores(report)
    ai_avg_score = sum(report_scores) / (5 * len(report_scores)) if report_scores else 0
    ai_avg_score_percentage = round(ai_avg_score * 100, 2)

    return ScoreResponse(
        ats_similarity_score_percentage=ats_score_percentage,
        ai_average_score_percentage=ai_avg_score_percentage,
        ai_analysis_report=report
    )
