import os
import zipfile

def create_zip():
    source_dir = r"c:\Users\HP EliteBook 640 G9\Desktop\AI-Resume-Analyzer"
    dest_zip = r"c:\Users\HP EliteBook 640 G9\Desktop\AI-Resume-Analyzer-Transfer.zip"
    
    # Folders and files to exclude to make the zip lightweight
    exclude_dirs = {'.git', 'myenv', '__pycache__', 'scratch'}
    exclude_files = {'ngrok.exe', 'api.py.backup'}
    
    with zipfile.ZipFile(dest_zip, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk(source_dir):
            # Modify dirs in-place to skip excluded directories
            dirs[:] = [d for d in dirs if d not in exclude_dirs]
            
            for file in files:
                if file in exclude_files:
                    continue
                
                file_path = os.path.join(root, file)
                # Calculate the relative path for the zip file
                arcname = os.path.relpath(file_path, os.path.dirname(source_dir))
                zipf.write(file_path, arcname)
                
    print(f"Zip created successfully at: {dest_zip}")

if __name__ == "__main__":
    create_zip()
