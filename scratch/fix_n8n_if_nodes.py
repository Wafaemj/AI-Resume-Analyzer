import json

def fix_if_nodes():
    workflow_path = "n8n_cv_workflow.json"
    with open(workflow_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    for node in data.get("nodes", []):
        if node.get("name") == "Is Valid CV Email?":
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
                        "leftValue": "={{ String($json.is_application) }}",
                        "rightValue": "true",
                        "operator": {
                            "type": "string",
                            "operation": "equals"
                        }
                    }
                ],
                "combinator": "and"
            }
            print("Fixed Is Valid CV Email? node!")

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
                        "leftValue": "={{ String($json.duplicate_found) }}",
                        "rightValue": "true",
                        "operator": {
                            "type": "string",
                            "operation": "equals"
                        }
                    }
                ],
                "combinator": "and"
            }
            print("Fixed Is Duplicate? node!")

    with open(workflow_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    fix_if_nodes()
