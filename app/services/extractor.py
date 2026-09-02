import io
import mimetypes
from pdfminer.high_level import extract_text
import docx

from app.services.ocr import extract_text_from_image, extract_text_from_scanned_pdf

def extract_cv_text(file_bytes: bytes, filename: str, content_type: str = None) -> str:
    """
    Extracts text from a CV file, dispatching to the appropriate parser based on file type.
    Falls back to OCR if a PDF appears to be an image/scanned.
    """
    if not content_type:
        content_type, _ = mimetypes.guess_type(filename)
    
    # Force lower case for comparison
    filename_lower = filename.lower()
    
    if filename_lower.endswith('.pdf') or content_type == 'application/pdf':
        try:
            # 1. Try standard text extraction
            text = extract_text(io.BytesIO(file_bytes))
            
            # If the extracted text is suspiciously short, it might be a scanned PDF (image-based)
            if len(text.strip()) < 50:
                print(f"[EXTRACTOR] PDF text very short ({len(text.strip())} chars). Attempting OCR fallback for {filename}...")
                ocr_text = extract_text_from_scanned_pdf(file_bytes)
                if len(ocr_text.strip()) > len(text.strip()):
                    return ocr_text
            
            return text
        except Exception as e:
            print(f"[EXTRACTOR] pdfminer failed for {filename}: {e}. Attempting OCR fallback...")
            # Fallback to OCR if pdfminer completely fails
            return extract_text_from_scanned_pdf(file_bytes)
            
    elif filename_lower.endswith('.docx') or content_type == 'application/vnd.openxmlformats-officedocument.wordprocessingml.document':
        try:
            doc = docx.Document(io.BytesIO(file_bytes))
            text = "\n".join([para.text for para in doc.paragraphs])
            return text
        except Exception as e:
            raise Exception(f"Failed to extract text from DOCX: {str(e)}")
            
    elif filename_lower.endswith(('.png', '.jpg', '.jpeg')) or (content_type and content_type.startswith('image/')):
        try:
            return extract_text_from_image(file_bytes)
        except Exception as e:
            raise Exception(f"Failed to extract text from image: {str(e)}")
            
    else:
        raise ValueError(f"Unsupported file format: {filename} ({content_type})")
