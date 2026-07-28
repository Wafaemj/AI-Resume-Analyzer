import requests
import json

r = requests.get('http://localhost:8000/v1/candidates-by-domain')
print(json.dumps(r.json(), indent=2, ensure_ascii=False))
