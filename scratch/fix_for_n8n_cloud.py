import json

def fix_for_n8n_cloud():
    workflow_path = "n8n_cv_workflow.json"
    with open(workflow_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    public_url = "https://flint-criteria-smog.ngrok-free.dev/v1/ingest-cv"

    for node in data.get("nodes", []):
        if node.get("name") == "POST to FastAPI /v1/ingest-cv":
            # Set public URL
            node["parameters"]["url"] = public_url
            
            # Add X-API-Key header
            node["parameters"]["sendHeaders"] = True
            node["parameters"]["headerParameters"] = {
                "parameters": [
                    {
                        "name": "X-API-Key",
                        "value": "dev-key-1"
                    }
                ]
            }
            print(f"Updated POST to FastAPI node with URL={public_url} and X-API-Key header!")

        elif node.get("name") == "Prepare FastAPI Call":
            # Update JS Code with requested debug logs and binary safety
            node["parameters"]["jsCode"] = (
                "// Prepare data for FastAPI call\n"
                "const supabaseResponse = $input.first().json;\n"
                "const cvNode = $('Prepare Duplicate Decision').first();\n"
                "const cvData = cvNode.json || {};\n"
                "const cvBinary = cvNode.binary || {};\n"
                "\n"
                "// Get the Supabase row ID from insert response\n"
                "const supabaseRecord = Array.isArray(supabaseResponse) ? supabaseResponse[0] : supabaseResponse;\n"
                "const supabaseId = supabaseRecord ? supabaseRecord.id : null;\n"
                "\n"
                "// Debug logs\n"
                "console.log('--- DEBUG INFO FOR FASTAPI CALL ---');\n"
                "console.log('binary_keys:', Object.keys(cvBinary));\n"
                "console.log('filename:', cvData.primary_attachment ? cvData.primary_attachment.name : 'No file');\n"
                "console.log('endpoint_url:', '" + public_url + "');\n"
                "console.log('candidate_id / supabase_id:', supabaseId);\n"
                "console.log('sender_email:', cvData.sender_email);\n"
                "\n"
                "return [{\n"
                "  json: {\n"
                "    ...cvData,\n"
                "    supabase_id: supabaseId\n"
                "  },\n"
                "  binary: cvBinary\n"
                "}];"
            )
            print("Updated Prepare FastAPI Call node with debug logging!")

    with open(workflow_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print("Workflow successfully configured for n8n Cloud!")

if __name__ == "__main__":
    fix_for_n8n_cloud()
