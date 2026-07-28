import requests

def test_api_ingest():
    url = "http://localhost:8000/v1/ingest-cv"
    
    # Create a dummy PDF content
    dummy_pdf_content = b"%PDF-1.4 ... dummy pdf content ..."
    
    files = {
        "file": ("test_cv.pdf", dummy_pdf_content, "application/pdf")
    }
    
    data = {
        "source": "gmail",
        "sender_email": "test@candidate.com",
        "sender_name": "Test Candidate",
        "email_subject": "Application for job",
        "received_at": "2026-07-01T10:00:00+00:00",
        "file_type": "pdf"
    }
    
    try:
        r = requests.post(url, files=files, data=data)
        print(f"Status Code: {r.status_code}")
        print(f"Response: {r.text}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_api_ingest()
