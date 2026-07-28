from pdfminer.high_level import extract_text
import os

pdf_path = "../docs/Brief Sourcing, Intelligence Artificielle & Gestion des Entretiens V1.pdf"
output_path = "brief_text.txt"

# Resolve absolute paths
abs_pdf = os.path.abspath(os.path.join(os.path.dirname(__file__), pdf_path))
abs_output = os.path.abspath(os.path.join(os.path.dirname(__file__), output_path))

print(f"Reading PDF from: {abs_pdf}")
try:
    text = extract_text(abs_pdf)
    with open(abs_output, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"Successfully extracted text to: {abs_output}")
except Exception as e:
    print(f"Error: {e}")
