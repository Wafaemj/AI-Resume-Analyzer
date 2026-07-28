import json
import os

def check():
    log_file = r"C:\Users\HP EliteBook 640 G9\.gemini\antigravity-ide\brain\179a1cfc-65f5-443f-abf0-028c691a0eb6\.system_generated\logs\transcript.jsonl"
    if not os.path.exists(log_file):
        print("Log file not found.")
        return
        
    with open(log_file, "r", encoding="utf-8") as f:
        lines = f.readlines()
        
    for idx in [2, 3, 4, 5]:
        if idx < len(lines):
            try:
                step = json.loads(lines[idx])
                print(f"Index {idx}: type={step.get('type')}, step_index={step.get('step_index')}, content_len={len(str(step.get('content')))}")
                # Print first 200 chars of content
                content = str(step.get('content', ''))
                if content:
                    print(f"  Content: {content[:300]}")
                # Print tool_calls
                if step.get('tool_calls'):
                    print(f"  Tool calls: {step.get('tool_calls')}")
            except Exception as e:
                print(f"Error on index {idx}: {e}")

if __name__ == "__main__":
    check()
