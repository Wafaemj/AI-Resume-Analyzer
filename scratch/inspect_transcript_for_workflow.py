import json
import os

def inspect():
    log_file = r"C:\Users\HP EliteBook 640 G9\.gemini\antigravity-ide\brain\179a1cfc-65f5-443f-abf0-028c691a0eb6\.system_generated\logs\transcript.jsonl"
    if not os.path.exists(log_file):
        print("Log file not found.")
        return
        
    keywords = ["update_workflow.py", "fix_node_references.py", "fix_api_url_to_internal.py"]
    
    with open(log_file, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            try:
                step = json.loads(line)
                content = str(step.get("content", ""))
                tool_calls = str(step.get("tool_calls", ""))
                
                found_kws = [kw for kw in keywords if kw in content or kw in tool_calls]
                if found_kws:
                    print(f"Step {step.get('step_index')} (Line {idx}) - Type: {step.get('type')} - Keywords: {found_kws}")
                    # If it's a command execution or prompt, print a brief description
                    if step.get("type") == "RUN_COMMAND" or step.get("type") == "USER_INPUT":
                        print(f"  Content: {content.strip().replace('\n', ' ')[:150]}...")
            except Exception as e:
                pass

if __name__ == "__main__":
    inspect()
