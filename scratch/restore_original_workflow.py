import json
import os

def restore_original():
    log_file = r"C:\Users\HP EliteBook 640 G9\.gemini\antigravity-ide\brain\179a1cfc-65f5-443f-abf0-028c691a0eb6\.system_generated\logs\transcript.jsonl"
    if not os.path.exists(log_file):
        print("Log file not found.")
        return
        
    original_content = None
    with open(log_file, "r", encoding="utf-8") as f:
        for line in f:
            try:
                step = json.loads(line)
                if step.get("step_index") == 3:
                    # Extract tool call response or content
                    # Let's inspect step fields
                    tool_calls = step.get("tool_calls", [])
                    # Wait, in jsonl logs, the response of a tool call is typically a separate line, or in the step itself.
                    # Let's search for lines containing step_index=3 or search for the tool output line.
                    print("Found step 3 info:")
                    print(step.keys())
                    # Let's look for output in tool_calls
                    # Or let's print the entire step 3 content.
                    # Wait, let's write the step 3 to a file to inspect.
                    with open("scratch/step3_raw.json", "w", encoding="utf-8") as out:
                        json.dump(step, out, indent=2)
                    print("Saved step3_raw.json")
                    break
            except Exception as e:
                print(f"Error in parsing: {e}")

if __name__ == "__main__":
    restore_original()
