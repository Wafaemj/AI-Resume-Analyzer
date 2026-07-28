import json
import os

def find_history():
    log_file = r"C:\Users\HP EliteBook 640 G9\.gemini\antigravity-ide\brain\179a1cfc-65f5-443f-abf0-028c691a0eb6\.system_generated\logs\transcript.jsonl"
    if not os.path.exists(log_file):
        print("Log file not found.")
        return
        
    print("Parsing logs...")
    versions = []
    with open(log_file, "r", encoding="utf-8") as f:
        for line in f:
            try:
                step = json.loads(line)
                # Look for tool calls to view_file or write_to_file or replace_file_content involving n8n_cv_workflow.json
                tool_calls = step.get("tool_calls", [])
                for tc in tool_calls:
                    args = tc.get("args", {})
                    # If it's a view_file of n8n_cv_workflow.json
                    if "n8n_cv_workflow.json" in str(args.get("AbsolutePath", "")) or "n8n_cv_workflow.json" in str(args.get("TargetFile", "")):
                        versions.append({
                            "step": step.get("step_index"),
                            "tool": tc.get("name"),
                            "args": args,
                            "content": step.get("content", "")
                        })
            except Exception as e:
                pass
                
    print(f"Found {len(versions)} references to n8n_cv_workflow.json.")
    # Show details of early references
    for v in versions[:10]:
        print(f"Step {v['step']} - Tool: {v['tool']}")
        if v['tool'] == "view_file":
            print(f"  Viewed range: {v['args'].get('StartLine')} to {v['args'].get('EndLine')}")
        else:
            print(f"  Args: {list(v['args'].keys())}")

if __name__ == "__main__":
    find_history()
