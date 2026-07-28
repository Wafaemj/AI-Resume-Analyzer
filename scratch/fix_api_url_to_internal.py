import json

def fix_url_to_internal():
    workflow_path = "n8n_cv_workflow.json"
    with open(workflow_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Use Docker internal DNS
    new_url = "http://api:8000/v1/ingest-cv"
    
    for node in data.get("nodes", []):
        if node.get("name") == "POST to FastAPI /v1/ingest-cv":
            old_url = node["parameters"].get("url", "")
            node["parameters"]["url"] = new_url
            print(f"Updated API URL from {old_url} to {new_url}!")

    with open(workflow_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print("Workflow API URL successfully set to internal Docker network!")

if __name__ == "__main__":
    fix_url_to_internal()
