import json

def fix_json_bodies():
    workflow_path = "n8n_cv_workflow.json"
    with open(workflow_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    for node in data.get("nodes", []):
        if node.get("name") == "UPDATE Supabase (FAILED)":
            node["parameters"]["jsonBody"] = '={\"status\": \"FAILED\", \"error_message\": {{ JSON.stringify($json.error_message) }}}'
            print("Fixed jsonBody for UPDATE Supabase (FAILED)!")

        if node.get("name") == "UPDATE Supabase (STORED)":
            node["parameters"]["jsonBody"] = '={\"status\": \"STORED\", \"candidate_id\": {{ JSON.stringify($json.candidate_id) }}, \"storage_key\": {{ JSON.stringify($json.storage_key) }}}'
            print("Fixed jsonBody for UPDATE Supabase (STORED)!")

    with open(workflow_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    fix_json_bodies()
