import json
import os

def find_file_content():
    log_file = r"C:\Users\HP EliteBook 640 G9\.gemini\antigravity-ide\brain\179a1cfc-65f5-443f-abf0-028c691a0eb6\.system_generated\logs\transcript.jsonl"
    if not os.path.exists(log_file):
        print("Log file not found.")
        return
        
    with open(log_file, "r", encoding="utf-8") as f:
        for line in f:
            try:
                step = json.loads(line)
                if step.get("step_index") == 4:
                    content = step.get("content", "")
                    with open("scratch/original_wf_extracted.txt", "w", encoding="utf-8") as out:
                        out.write(content)
                    print("Saved step 4 content to scratch/original_wf_extracted.txt")
                    break
            except Exception as e:
                pass

if __name__ == "__main__":
    find_file_content()
