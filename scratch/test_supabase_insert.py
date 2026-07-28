import requests
import os

def test_insert():
    url = "https://wluegarcldtnsxiqlaqd.supabase.co/rest/v1/candidate_ingestions"
    headers = {
        "apikey": os.getenv("SUPABASE_SERVICE_KEY", "sb_secret_PLACEHOLDER"),
        "Content-Type": "application/json",
        "Prefer": "return=representation"
    }
    
    # Test payload mimicking n8n
    payload = {
        "source": "gmail",
        "sender_name": "Wafae Majdoub",
        "sender_email": "wafaemajdoub678@gmail.com",
        "email_subject": "cvcvcv",
        "filename": "Wafae-Majdoub-Cv (1).pdf",
        "file_type": "pdf",
        "status": "RECEIVED",
        "received_at": "2026-06-29T12:00:48+00:00"
    }
    
    try:
        r = requests.post(url, json=payload, headers=headers)
        print(f"Status Code: {r.status_code}")
        print(f"Response Body: {r.text}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_insert()
