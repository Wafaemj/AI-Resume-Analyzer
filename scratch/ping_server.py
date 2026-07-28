import requests
try:
    print("Ping http://localhost:8000/docs...")
    r = requests.get("http://localhost:8000/docs", timeout=5)
    print(f"Status: {r.status_code}")
except Exception as e:
    print(f"Erreur: {e}")
