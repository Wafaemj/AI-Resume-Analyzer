import json
import os

def apply_keys():
    workflow_path = "n8n_cv_workflow.json"
    with open(workflow_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    api_key = os.getenv("SUPABASE_SERVICE_KEY", "sb_secret_PLACEHOLDER")
    count = 0

    for node in data.get("nodes", []):
        if node.get("type") == "n8n-nodes-base.httpRequest":
            url = node.get("parameters", {}).get("url", "")
            if "supabase.co" in url:
                header_params = node.get("parameters", {}).get("headerParameters", {}).get("parameters", [])
                
                # Filter out Authorization header and update apikey value
                new_headers = []
                for h in header_params:
                    if h.get("name") == "Authorization":
                        continue
                    if h.get("name") == "apikey":
                        h["value"] = api_key
                    new_headers.append(h)
                
                node["parameters"]["headerParameters"]["parameters"] = new_headers
                count += 1

    with open(workflow_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        
    print(f"Successfully updated keys in {count} Supabase nodes!")

if __name__ == "__main__":
    apply_keys()
