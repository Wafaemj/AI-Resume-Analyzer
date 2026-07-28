import os

def find_ngrok():
    paths_to_search = [
        "c:\\Users\\HP EliteBook 640 G9\\Downloads",
        "c:\\Users\\HP EliteBook 640 G9\\Desktop",
        "c:\\Users\\HP EliteBook 640 G9\\Desktop\\AI-Resume-Analyzer"
    ]
    
    found = []
    for path in paths_to_search:
        if os.path.exists(path):
            for root, dirs, files in os.walk(path):
                if "ngrok.exe" in files:
                    found.append(os.path.join(root, "ngrok.exe"))
    
    if found:
        print("Found ngrok.exe at:")
        for f in found:
            print(f"- {f}")
    else:
        print("ngrok.exe not found in standard paths.")

if __name__ == "__main__":
    find_ngrok()
