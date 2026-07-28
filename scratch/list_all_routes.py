import sys
import os
import re

# Resolve absolute path to api.py
api_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "../api.py"))

print(f"Reading routes from: {api_path}")
with open(api_path, "r", encoding="utf-8") as f:
    content = f.read()

# Find decorators like @app.post, @app.get, etc.
pattern = r"@app\.(post|get|put|delete)\(\s*[\"']([^\"']+)[\"']"
matches = re.findall(pattern, content)

print("\n--- DECLARED ROUTES IN api.py ---")
for method, path in matches:
    print(f"{method.upper():6} {path}")
print("---------------------------------\n")
