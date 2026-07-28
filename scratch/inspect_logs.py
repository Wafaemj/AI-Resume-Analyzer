import json
import os

def inspect():
    log_file = r"C:\Users\HP EliteBook 640 G9\.gemini\antigravity-ide\brain\179a1cfc-65f5-443f-abf0-028c691a0eb6\.system_generated\logs\transcript.jsonl"
    if not os.path.exists(log_file):
        print("Log file not found.")
        return
        
    with open(log_file, "r", encoding="utf-8") as f:
        for i, line in enumerate(f):
            try:
                step = json.loads(line)
                content = str(step.get("content", ""))
                tool_calls = str(step.get("tool_calls", ""))
                if "n8n_cv_workflow.json" in content or "n8n_cv_workflow.json" in tool_calls:
                    print(f"Line {i} - Step {step.get('step_index')} - Type: {step.get('type')} - Status: {step.get('status')}")
                    # Print first 200 chars of content if present
                    if step.get("content"):
                        print(f"  Content snippet: {step.get('content')[:150]}...")
            except Exception as e:
                pass

if __name__ == "__main__":
    inspect()
