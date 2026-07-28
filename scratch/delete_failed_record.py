import requests

def delete_failed_records():
    # Delete failed records for this sender and filename
    url = "https://wluegarcldtnsxiqlaqd.supabase.co/rest/v1/candidate_ingestions?sender_email=eq.wafaemajdoub678@gmail.com&filename=eq.3.pdf"
    headers = {
        "apikey": "PLACEHOLDER_KEY",
        "Content-Type": "application/json"
    }
    
    try:
        r = requests.delete(url, headers=headers)
        print(f"Status Code: {r.status_code}")
        print(f"Response: {r.text}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    delete_failed_records()
