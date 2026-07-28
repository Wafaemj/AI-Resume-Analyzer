import json

def update_normalization():
    workflow_path = "n8n_cv_workflow.json"
    with open(workflow_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # 1. Update Normalize FastAPI Response node code
    js_code = (
        "const item = $input.first();\n"
        "const json = item.json || {};\n"
        "const binary = item.binary || {};\n"
        "\n"
        "const body = json.body || json;\n"
        "\n"
        "const statusText = String(\n"
        "  body.status ||\n"
        "  body.result ||\n"
        "  body.state ||\n"
        "  body.message ||\n"
        "  \"\"\n"
        ").toUpperCase();\n"
        "\n"
        "const detailText = String(\n"
        "  body.detail ||\n"
        "  body.error ||\n"
        "  body.message ||\n"
        "  \"\"\n"
        ").toLowerCase();\n"
        "\n"
        "const hasExplicitError =\n"
        "  Boolean(body.error) ||\n"
        "  statusText.includes(\"FAILED\") ||\n"
        "  statusText.includes(\"ERROR\") ||\n"
        "  detailText.includes(\"error\") ||\n"
        "  detailText.includes(\"failed\");\n"
        "\n"
        "const hasSuccessSignal =\n"
        "  statusText.includes(\"SUCCESS\") ||\n"
        "  statusText.includes(\"OK\") ||\n"
        "  statusText.includes(\"STORED\") ||\n"
        "  statusText.includes(\"INGESTED\") ||\n"
        "  detailText.includes(\"success\") ||\n"
        "  detailText.includes(\"stored\") ||\n"
        "  detailText.includes(\"ingested\") ||\n"
        "  Boolean(body.candidate_id) ||\n"
        "  Boolean(body.storage_key) ||\n"
        "  Boolean(body.filename) ||\n"
        "  Boolean(body.file_url) ||\n"
        "  Boolean(body.id);\n"
        "\n"
        "const fastapiOk = !hasExplicitError && hasSuccessSignal;\n"
        "\n"
        "return [\n"
        "  {\n"
        "    json: {\n"
        "      ...json,\n"
        "      fastapi_ok: fastapiOk,\n"
        "      fastapi_status: body.status || body.result || body.state || null,\n"
        "      candidate_id: body.candidate_id || json.candidate_id || body.id || json.id || null,\n"
        "      storage_key: body.storage_key || body.file_path || body.file_url || json.storage_key || null,\n"
        "      fastapi_response: body,\n"
        "      error_message: fastapiOk\n"
        "        ? null\n"
        "        : (\n"
        "          body.error ||\n"
        "          body.detail ||\n"
        "          body.message ||\n"
        "          \"FastAPI response not recognized as success\"\n"
        "        ),\n"
        "      debug_normalize: {\n"
        "        json_keys: Object.keys(json),\n"
        "        body_keys: Object.keys(body),\n"
        "        status_text: statusText,\n"
        "        detail_text: detailText,\n"
        "        has_explicit_error: hasExplicitError,\n"
        "        has_success_signal: hasSuccessSignal,\n"
        "        fastapi_ok: fastapiOk\n"
        "      }\n"
        "    },\n"
        "    binary\n"
        "  }\n"
        "];"
    )

    for node in data.get("nodes", []):
        if node.get("name") == "Normalize FastAPI Response":
            node["parameters"]["jsCode"] = js_code
            print("Updated Normalize FastAPI Response JS code!")
        elif node.get("name") == "FastAPI Response OK?":
            # Update leftValue condition
            conds = node["parameters"]["conditions"]["conditions"]
            for cond in conds:
                if cond.get("id") == "cond-api-ok":
                    cond["leftValue"] = "={{ $json.fastapi_ok === true }}"
                    print("Updated FastAPI Response OK? condition leftValue to check fastapi_ok === true!")

    with open(workflow_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print("n8n workflow updated successfully!")

if __name__ == "__main__":
    update_normalization()
