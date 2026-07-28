import json

def fix_binary_pass():
    workflow_path = "n8n_cv_workflow.json"
    with open(workflow_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    for node in data.get("nodes", []):
        if node.get("name") == "Prepare FastAPI Call":
            js_code = node["parameters"]["jsCode"]
            
            # Target old code
            target = """// Prepare data for FastAPI call
const supabaseResponse = $input.first().json;
const cvData = $('Prepare Duplicate Decision').first().json;

// Get the Supabase row ID from insert response
const supabaseRecord = Array.isArray(supabaseResponse) ? supabaseResponse[0] : supabaseResponse;
const supabaseId = supabaseRecord ? supabaseRecord.id : null;

return [{
  json: {
    ...cvData,
    supabase_id: supabaseId
  }
}];"""

            # New code that preserves binary attachments
            replacement = """// Prepare data for FastAPI call
const supabaseResponse = $input.first().json;
const cvNode = $('Prepare Duplicate Decision').first();
const cvData = cvNode.json || {};
const cvBinary = cvNode.binary || {};

// Get the Supabase row ID from insert response
const supabaseRecord = Array.isArray(supabaseResponse) ? supabaseResponse[0] : supabaseResponse;
const supabaseId = supabaseRecord ? supabaseRecord.id : null;

return [{
  json: {
    ...cvData,
    supabase_id: supabaseId
  },
  binary: cvBinary
}];"""
            
            if target in js_code:
                node["parameters"]["jsCode"] = js_code.replace(target, replacement)
                print("Successfully updated Prepare FastAPI Call to forward binary data!")
            else:
                # Direct replacement if whitespace differs slightly
                node["parameters"]["jsCode"] = replacement
                print("Directly replaced Prepare FastAPI Call JS code.")

    with open(workflow_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    fix_binary_pass()
