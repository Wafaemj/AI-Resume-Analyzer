import json
import os

def find_diffs():
    log_file = r"C:\Users\HP EliteBook 640 G9\.gemini\antigravity-ide\brain\179a1cfc-65f5-443f-abf0-028c691a0eb6\.system_generated\logs\transcript.jsonl"
    if not os.path.exists(log_file):
        print("Log file not found.")
        return
        
    with open(log_file, "r", encoding="utf-8") as f:
        for line in f:
            try:
                step = json.loads(line)
                tool_calls = step.get("tool_calls", [])
                for tc in tool_calls:
                    args = tc.get("args", {})
                    # Check if it is a replace_file_content tool call on n8n_cv_workflow.json
                    if tc.get("name") in ["replace_file_content", "multi_replace_file_content"] and "n8n_cv_workflow.json" in str(args.get("TargetFile", "")):
                        print(f"Step {step.get('step_index')} - Tool: {tc.get('name')}")
                        print(f"  TargetContent: {repr(args.get('TargetContent'))}")
                        print(f"  ReplacementContent: {repr(args.get('ReplacementContent'))}")
                        print("-" * 50)
            except Exception as e:
                pass

if __name__ == "__main__":
    find_diffs()
