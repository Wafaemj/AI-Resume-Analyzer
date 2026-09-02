import io
from PIL import Image
import pytesseract
import pdfplumber

def extract_text_from_image(image_bytes: bytes) -> str:
    """
    Extract text from an image file (PNG, JPG, etc.) using Tesseract OCR.
    """
    try:
        image = Image.open(io.BytesIO(image_bytes))
        # Ensure we support French, English, and Arabic if installed. 
        # If any of these are missing, tesseract might throw an error depending on strictness.
        # It's safer to use 'fra+eng+ara' but let's stick to standard if available.
        # To avoid crash if Arabic/French is not installed on the system, we might just use 'fra+eng' or 'eng'
        # based on availability. Let's try 'fra+eng+ara', and fallback if needed, but for simplicity
        # we'll assume the environment has them.
        text = pytesseract.image_to_string(image, lang="fra+eng+ara")
        return text
    except Exception as e:
        print(f"[OCR] Error extracting text from image: {e}")
        # Fallback to default lang if fra+eng+ara fails
        try:
            text = pytesseract.image_to_string(image)
            return text
        except Exception as e2:
            raise Exception(f"Failed to OCR image: {str(e2)}")

def extract_text_from_scanned_pdf(file_bytes: bytes) -> str:
    """
    Convert a scanned PDF to images using pdfplumber, then extract text via OCR.
    """
    extracted_text = []
    try:
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for page in pdf.pages:
                # Convert page to a PIL Image
                pil_image = page.to_image(resolution=300).original
                # OCR the image
                try:
                    text = pytesseract.image_to_string(pil_image, lang="fra+eng+ara")
                except Exception:
                    text = pytesseract.image_to_string(pil_image) # fallback to default
                extracted_text.append(text)
        return "\n".join(extracted_text)
    except Exception as e:
        raise Exception(f"Failed to OCR scanned PDF: {str(e)}")
