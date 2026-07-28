import json

def fix_api_url():
    workflow_path = "n8n_cv_workflow.json"
    with open(workflow_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    tunnel_url = "https://8d9b6f2c71568a.lhr.life/v1/ingest-cv"

    for node in data.get("nodes", []):
        if node.get("name") == "POST to FastAPI /v1/ingest-cv":
            old_url = node["parameters"].get("url", "")
            node["parameters"]["url"] = tunnel_url
            print(f"Updated API URL from {old_url} to {tunnel_url}!")

    with open(workflow_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    fix_api_url()
