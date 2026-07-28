import requests

def clean_supabase():
    url = "https://wluegarcldtnsxiqlaqd.supabase.co/rest/v1/candidate_ingestions"
    headers = {
        "apikey": "PLACEHOLDER_KEY",
        "Content-Type": "application/json"
    }
    
    try:
        # Delete all rows (using a wildcard filter or a condition that matches all, e.g. status in FAILED, RECEIVED, STORED)
        r = requests.delete(url + "?status=in.(FAILED,RECEIVED,STORED)", headers=headers)
        print(f"Clean status: {r.status_code}")
    except Exception as e:
        print(f"Error cleaning DB: {e}")

if __name__ == "__main__":
    clean_supabase()
