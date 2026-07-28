import json
import os

def extract_full_error():
    log_path = r"C:\Users\HP EliteBook 640 G9\.gemini\antigravity-ide\brain\179a1cfc-65f5-443f-abf0-028c691a0eb6\.system_generated\logs\transcript.jsonl"
    if not os.path.exists(log_path):
        print("Log path not found")
        return
        
    print("Searching for FAILED status and error messages...")
    with open(log_path, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                data = json.loads(line)
                content = str(data.get('content', ''))
                if "status" in content and "FAILED" in content and "error_message" in content:
                    # Let's extract where error_message is mentioned
                    idx = content.find("error_message")
                    if idx != -1:
                        print(content[idx:idx+1500])
                        print("-" * 50)
            except Exception as e:
                pass

if __name__ == "__main__":
    extract_full_error()
