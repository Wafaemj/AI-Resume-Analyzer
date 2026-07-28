import json

def add_logs():
    workflow_path = "n8n_cv_workflow.json"
    with open(workflow_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    for node in data.get("nodes", []):
        if node.get("name") == "Prepare Duplicate Decision":
            node["parameters"]["jsCode"] = (
                "const originalItem = $('Filter & Extract CV').first();\n"
                "const duplicateItems = $input.all();\n"
                "console.log('[DEBUG Prepare Duplicate Decision] Original Item JSON:', JSON.stringify(originalItem.json));\n"
                "console.log('[DEBUG Prepare Duplicate Decision] Original Item Binary Keys:', Object.keys(originalItem.binary || {}));\n"
                "\n"
                "const realDuplicates = duplicateItems.filter(item => {\n"
                "  const json = item.json || {};\n"
                "  return json.id || json.message_id || json.filename || json.candidate_id;\n"
                "});\n"
                "\n"
                "const duplicateFound = realDuplicates.length > 0;\n"
                "\n"
                "return [\n"
                "  {\n"
                "    json: {\n"
                "      ...originalItem.json,\n"
                "      duplicate_found: duplicateFound,\n"
                "      duplicate_count: realDuplicates.length,\n"
                "      duplicate_rows: realDuplicates.map(i => i.json),\n"
                "      duplicate_reason: duplicateFound\n"
                "        ? \"Duplicate found in Supabase\"\n"
                "        : \"No duplicate found, continue workflow\"\n"
                "    },\n"
                "    binary: originalItem.binary\n"
                "  }\n"
                "];"
            )
            print("Added logs to Prepare Duplicate Decision!")

        elif node.get("name") == "Prepare FastAPI Call":
            node["parameters"]["jsCode"] = (
                "// Prepare data for FastAPI call\n"
                "const supabaseResponse = $input.first().json;\n"
                "const cvNode = $('Prepare Duplicate Decision').first();\n"
                "const cvData = cvNode.json || {};\n"
                "const cvBinary = cvNode.binary || {};\n"
                "console.log('[DEBUG Prepare FastAPI Call] cvNode JSON:', JSON.stringify(cvNode.json));\n"
                "console.log('[DEBUG Prepare FastAPI Call] cvNode Binary Keys:', Object.keys(cvNode.binary || {}));\n"
                "\n"
                "// Get the Supabase row ID from insert response\n"
                "const supabaseRecord = Array.isArray(supabaseResponse) ? supabaseResponse[0] : supabaseResponse;\n"
                "const supabaseId = supabaseRecord ? supabaseRecord.id : null;\n"
                "\n"
                "return [{\n"
                "  json: {\n"
                "    ...cvData,\n"
                "    supabase_id: supabaseId\n"
                "  },\n"
                "  binary: cvBinary\n"
                "}];"
            )
            print("Added logs to Prepare FastAPI Call!")

    with open(workflow_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    add_logs()
