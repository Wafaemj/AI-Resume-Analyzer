import json

def fix_references():
    workflow_path = "n8n_cv_workflow.json"
    with open(workflow_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    for node in data.get("nodes", []):
        if node.get("name") == "Prepare Duplicate Decision":
            js_code = node["parameters"]["jsCode"]
            node["parameters"]["jsCode"] = js_code.replace(
                "$('Detect Application & Filter CV')", 
                "$('Filter & Extract CV')"
            )
            print("Fixed Prepare Duplicate Decision reference!")

        if node.get("name") == "Prepare FastAPI Call":
            js_code = node["parameters"]["jsCode"]
            node["parameters"]["jsCode"] = js_code.replace(
                "$('Not a Duplicate?')", 
                "$('Prepare Duplicate Decision')"
            )
            print("Fixed Prepare FastAPI Call reference!")

    with open(workflow_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    fix_references()
