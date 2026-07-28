import requests
import json

def show_records():
    url = "https://wluegarcldtnsxiqlaqd.supabase.co/rest/v1/candidate_ingestions?order=created_at.desc&limit=10"
    headers = {
        "apikey": "PLACEHOLDER_KEY",
        "Content-Type": "application/json"
    }
    
    try:
        r = requests.get(url, headers=headers)
        print(f"Status Code: {r.status_code}")
        if r.status_code == 200:
            records = r.json()
            print(f"Latest {len(records)} records:")
            for rec in records:
                print(json.dumps(rec, indent=2))
                print("-" * 40)
        else:
            print(f"Error: {r.text}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    show_records()
