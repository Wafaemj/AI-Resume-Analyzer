import json

def fix_null_pointers():
    workflow_path = "n8n_cv_workflow.json"
    with open(workflow_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    for node in data.get("nodes", []):
        if node.get("name") == "Check Duplicate in Supabase":
            params = node["parameters"].get("queryParameters", {}).get("parameters", [])
            for p in params:
                if p.get("name") == "filename" and p.get("value") == "=eq.{{ $json.primary_attachment.name }}":
                    p["value"] = "=eq.{{ $json.primary_attachment ? $json.primary_attachment.name : '' }}"
                    print("Fixed Check Duplicate in Supabase null safety for filename!")

        elif node.get("name") == "POST to FastAPI /v1/ingest-cv":
            params = node["parameters"].get("bodyParameters", {}).get("parameters", [])
            for p in params:
                if p.get("name") == "file" and p.get("inputDataFieldName") == "={{ $json.primary_attachment.binary_key || 'attachment_0' }}":
                    p["inputDataFieldName"] = "={{ $json.primary_attachment ? $json.primary_attachment.binary_key : 'attachment_0' }}"
                    print("Fixed POST to FastAPI null safety for inputDataFieldName!")

    with open(workflow_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print("Workflow expressions are now fully null-safe!")

if __name__ == "__main__":
    fix_null_pointers()
