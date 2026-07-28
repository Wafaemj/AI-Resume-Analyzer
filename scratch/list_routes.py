import re

with open("api.py", "r", encoding="utf-8") as f:
    content = f.read()

# find all decorators like @app.get(...) or @app.post(...)
matches = re.findall(r'@app\.(get|post|put|delete|patch)\(\s*["\']([^"\']+)["\']', content)
for method, route in matches:
    print(f"{method.upper()}: {route}")
