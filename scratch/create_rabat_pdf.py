import os
try:
    from reportlab.pdfgen import canvas
    c = canvas.Canvas("scratch/cv_rabat.pdf")
    c.drawString(100, 750, "Candidat Hors Casa")
    c.drawString(100, 730, "Adresse: 12 Rue de la Gendarmerie, Rabat, Maroc")
    c.drawString(100, 710, "Email: rabat.test@email.com")
    c.drawString(100, 690, "Chef de Projet IT Cloud avec 8 ans d'experience.")
    c.drawString(100, 670, "Competences: Kubernetes, AWS, Terraform, Agile, Python, Docker.")
    c.save()
    print("PDF created successfully using reportlab.")
except ImportError:
    # If reportlab is not installed, let's write a simple script that creates a plain PDF using another way, or install reportlab
    print("reportlab not installed, let's install it")
    import subprocess
    subprocess.check_call(["pip", "install", "reportlab"])
    from reportlab.pdfgen import canvas
    c = canvas.Canvas("scratch/cv_rabat.pdf")
    c.drawString(100, 750, "Candidat Hors Casa")
    c.drawString(100, 730, "Adresse: 12 Rue de la Gendarmerie, Rabat, Maroc")
    c.drawString(100, 710, "Email: rabat.test@email.com")
    c.drawString(100, 690, "Chef de Projet IT Cloud avec 8 ans d'experience.")
    c.drawString(100, 670, "Competences: Kubernetes, AWS, Terraform, Agile, Python, Docker.")
    c.save()
    print("PDF created successfully after reportlab installation.")
