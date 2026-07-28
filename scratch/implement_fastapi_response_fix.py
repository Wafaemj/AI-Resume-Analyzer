import json

def implement_fix():
    workflow_path = "n8n_cv_workflow.json"
    with open(workflow_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # 1. Add "Normalize FastAPI Response" Node
    new_node = {
        "parameters": {
            "jsCode": (
                "const item = $input.first();\n"
                "const json = item.json || {};\n"
                "\n"
                "const body = json.body || json;\n"
                "\n"
                "const status = String(\n"
                "  body.status ||\n"
                "  body.result ||\n"
                "  body.state ||\n"
                "  \"\"\n"
                ").toUpperCase();\n"
                "\n"
                "const message = String(\n"
                "  body.message ||\n"
                "  body.detail ||\n"
                "  \"\"\n"
                ").toLowerCase();\n"
                "\n"
                "const fastapiOk =\n"
                "  status === \"SUCCESS\" ||\n"
                "  status === \"OK\" ||\n"
                "  status === \"STORED\" ||\n"
                "  status === \"COMPLETED\" ||\n"
                "  Boolean(body.candidate_id) ||\n"
                "  Boolean(body.storage_key) ||\n"
                "  message.includes(\"success\") ||\n"
                "  message.includes(\"stored\") ||\n"
                "  message.includes(\"ingested successfully\");\n"
                "\n"
                "console.log('--- DEBUG NORMALIZE FASTAPI RESPONSE ---');\n"
                "console.log('fastapi_ok:', fastapiOk);\n"
                "console.log('fastapi_status:', body.status || body.result || body.state || null);\n"
                "console.log('candidate_id:', body.candidate_id || json.candidate_id || null);\n"
                "console.log('storage_key:', body.storage_key || json.storage_key || null);\n"
                "console.log('fastapi_response:', body);\n"
                "\n"
                "return [\n"
                "  {\n"
                "    json: {\n"
                "      ...json,\n"
                "      fastapi_ok: fastapiOk,\n"
                "      fastapi_status: body.status || body.result || body.state || null,\n"
                "      candidate_id: body.candidate_id || json.candidate_id || null,\n"
                "      storage_key: body.storage_key || json.storage_key || null,\n"
                "      fastapi_response: body,\n"
                "      error_message: fastapiOk\n"
                "        ? null\n"
                "        : (body.error || body.detail || body.message || \"FastAPI response not recognized as success\")\n"
                "    },\n"
                "    binary: item.binary\n"
                "  }\n"
                "];"
            )
        },
        "id": "node-normalize-fastapi-response",
        "name": "Normalize FastAPI Response",
        "type": "n8n-nodes-base.code",
        "typeVersion": 2,
        "position": [
            2440,
            100
        ]
    }

    # Remove duplicate nodes if any
    data["nodes"] = [n for n in data["nodes"] if n.get("name") != "Normalize FastAPI Response"]
    data["nodes"].append(new_node)

    # 2. Shift and Update Node Settings & Positions
    for node in data.get("nodes", []):
        name = node.get("name")
        if name == "FastAPI Response OK?":
            node["position"] = [2660, 100]
            # Update conditions to check fastapi_ok
            node["parameters"]["conditions"] = {
                "options": {
                    "caseSensitive": False,
                    "leftValue": "",
                    "typeValidation": "strict",
                    "version": 2
                },
                "conditions": [
                    {
                        "id": "cond-api-ok",
                        "leftValue": "={{ $json.fastapi_ok }}",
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
        elif name == "Prepare Success Update":
            node["position"] = [2880, 0]
        elif name == "UPDATE Supabase (STORED)":
            node["position"] = [3100, 0]
        elif name == "Prepare Failure Update":
            node["position"] = [2880, 200]
            # Update jsCode to retrieve error_message from Normalize FastAPI Response
            node["parameters"]["jsCode"] = (
                "// Prepare failure update\n"
                "const apiResponse = $input.first().json;\n"
                "const prepareData = $('Prepare FastAPI Call').first().json;\n"
                "\n"
                "return [{\n"
                "  json: {\n"
                "    supabase_id: prepareData.supabase_id,\n"
                "    error_message: apiResponse.error_message || JSON.stringify(apiResponse).substring(0, 500).replace(/\\\"/g, \"'\")\n"
                "  }\n"
                "}];"
            )
        elif name == "UPDATE Supabase (FAILED)":
            node["position"] = [3100, 200]

    # 3. Rewire Connections
    connections = data.get("connections", {})
    
    # Update POST to FastAPI output connection
    connections["POST to FastAPI /v1/ingest-cv"] = {
        "main": [
            [
                {
                    "node": "Normalize FastAPI Response",
                    "type": "main",
                    "index": 0
                }
            ]
        ]
    }
    
    # Set Normalize FastAPI Response output connection
    connections["Normalize FastAPI Response"] = {
        "main": [
            [
                {
                    "node": "FastAPI Response OK?",
                    "type": "main",
                    "index": 0
                }
            ]
        ]
    }

    with open(workflow_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print("Workflow updated successfully with Normalize FastAPI Response and updated connections!")

if __name__ == "__main__":
    implement_fix()
