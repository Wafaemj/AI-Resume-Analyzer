import json

def fix_insert_null():
    workflow_path = "n8n_cv_workflow.json"
    with open(workflow_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    for node in data.get("nodes", []):
        if node.get("name") == "INSERT to Supabase (RECEIVED)":
            node["parameters"]["jsonBody"] = (
                "={\n"
                "  \"source\": {{ JSON.stringify($json.source) }},\n"
                "  \"sender_name\": {{ JSON.stringify($json.sender_name) }},\n"
                "  \"sender_email\": {{ JSON.stringify($json.sender_email) }},\n"
                "  \"email_subject\": {{ JSON.stringify($json.email_subject) }},\n"
                "  \"filename\": {{ JSON.stringify($json.primary_attachment ? $json.primary_attachment.name : '') }},\n"
                "  \"file_type\": {{ JSON.stringify($json.file_type || '') }},\n"
                "  \"status\": \"RECEIVED\",\n"
                "  \"received_at\": {{ JSON.stringify($json.received_at) }}\n"
                "}"
            )
            print("Fixed jsonBody for INSERT to Supabase (RECEIVED) with null safety!")

    with open(workflow_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    fix_insert_null()
