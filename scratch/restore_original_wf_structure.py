import json

def restore_workflow_to_original():
    workflow_path = "n8n_cv_workflow.json"
    with open(workflow_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    for node in data.get("nodes", []):
        if node.get("name") == "INSERT to Supabase (RECEIVED)":
            node["parameters"]["jsonBody"] = (
                "={\n"
                "  \"source\": \"{{ $json.source }}\",\n"
                "  \"sender_name\": \"{{ $json.sender_name }}\",\n"
                "  \"sender_email\": \"{{ $json.sender_email }}\",\n"
                "  \"email_subject\": \"{{ $json.email_subject }}\",\n"
                "  \"filename\": \"{{ $json.primary_attachment.name }}\",\n"
                "  \"file_type\": \"{{ $json.file_type }}\",\n"
                "  \"status\": \"RECEIVED\",\n"
                "  \"received_at\": \"{{ $json.received_at }}\"\n"
                "}"
            )
            print("Restored INSERT to Supabase (RECEIVED) jsonBody!")

        elif node.get("name") == "Is Valid CV Email?":
            node["parameters"]["conditions"] = {
                "options": {
                    "caseSensitive": False,
                    "leftValue": "",
                    "typeValidation": "strict",
                    "version": 2
                },
                "conditions": [
                    {
                        "id": "cond-is-application",
                        "leftValue": '={{ $json.is_application === true || $json.is_application === "true" }}',
                        "rightValue": "",
                        "operator": {
                            "type": "boolean",
                            "operation": "true",
                            "singleValue": True
                        }
                    }
                ],
                "combinator": "and"
            }
            print("Restored Is Valid CV Email? conditions!")

        elif node.get("name") == "Is Duplicate?":
            node["parameters"]["conditions"] = {
                "options": {
                    "caseSensitive": False,
                    "leftValue": "",
                    "typeValidation": "strict",
                    "version": 2
                },
                "conditions": [
                    {
                        "id": "cond-is-duplicate",
                        "leftValue": "={{ $json.duplicate_found }}",
                        "rightValue": "",
                        "operator": {
                            "type": "boolean",
                            "operation": "true",
                            "singleValue": True
                        }
                    }
                ],
                "combinator": "and"
            }
            print("Restored Is Duplicate? conditions!")

    with open(workflow_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print("Workflow reverted to pre-13:30 state successfully!")

if __name__ == "__main__":
    restore_workflow_to_original()
