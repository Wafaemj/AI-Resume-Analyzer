import os
from dotenv import load_dotenv
load_dotenv()

from app.services.interview_service import generate_meeting_link

print("Testing Zoom API Meeting Creation...")
link = generate_meeting_link("zoom", "Test Interview AI-Resume-Analyzer")
print(f"Generated Link: {link}")
