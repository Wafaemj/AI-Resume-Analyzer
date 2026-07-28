import json

def fix_all():
    workflow_path = "n8n_cv_workflow.json"
    with open(workflow_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # 1. Update URL to the new tunnel URL
    new_url = "https://ae04fd35a0964f.lhr.life/v1/ingest-cv"
    for node in data.get("nodes", []):
        if node.get("name") == "POST to FastAPI /v1/ingest-cv":
            node["parameters"]["url"] = new_url
            print(f"Updated API URL to {new_url}!")

        # 2. Fix the error message double-quotes in Prepare Failure Update
        if node.get("name") == "Prepare Failure Update":
            js_code = node["parameters"]["jsCode"]
            
            old_line = "error_message: JSON.stringify(apiResponse).substring(0, 500)"
            new_line = "error_message: JSON.stringify(apiResponse).substring(0, 500).replace(/\"/g, \"'\")"
            
            if old_line in js_code:
                node["parameters"]["jsCode"] = js_code.replace(old_line, new_line)
                print("Successfully updated Prepare Failure Update to escape double quotes!")
            else:
                # Direct overwrite if it differs slightly
                node["parameters"]["jsCode"] = """// Prepare failure update
const apiResponse = $input.first().json;
const prepareData = $('Prepare FastAPI Call').first().json;

return [{
  json: {
    supabase_id: prepareData.supabase_id,
    error_message: JSON.stringify(apiResponse).substring(0, 500).replace(/\"/g, \"'\")
  }
}];"""
                print("Directly replaced Prepare Failure Update JS code.")

    with open(workflow_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    fix_all()
