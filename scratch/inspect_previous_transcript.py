import json
import os
import sys

# Set standard output encoding to utf-8 if possible
if sys.platform.startswith('win'):
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')

def inspect():
    log_file = r"C:\Users\HP EliteBook 640 G9\.gemini\antigravity-ide\brain\179a1cfc-65f5-443f-abf0-028c691a0eb6\.system_generated\logs\transcript.jsonl"
    if not os.path.exists(log_file):
        print("Log file not found.")
        return
        
    with open(log_file, "r", encoding="utf-8") as f:
        lines = f.readlines()
        
    print(f"Total steps: {len(lines)}")
    print("\n--- LAST 15 STEPS ---")
    for idx, line in enumerate(lines[-15:]):
        try:
            step = json.loads(line)
            source = step.get("source")
            stype = step.get("type")
            status = step.get("status")
            step_idx = step.get("step_index")
            print(f"Index {len(lines) - 15 + idx} | Step {step_idx} | Source: {source} | Type: {stype} | Status: {status}")
            
            # Print content snippet
            content = step.get("content", "")
            if content:
                print(f"  Content: {content[:300]}")
            
            # Print tool calls
            tool_calls = step.get("tool_calls", [])
            if tool_calls:
                print(f"  Tool Calls: {tool_calls}")
        except Exception as e:
            print(f"Error parsing line: {e}")

if __name__ == "__main__":
    inspect()
