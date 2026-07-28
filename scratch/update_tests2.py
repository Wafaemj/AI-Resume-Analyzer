import re

filepath = r"c:\Users\HP EliteBook 640 G9\Desktop\AI-Resume-Analyzer\mercure_ia_interview\tests\test_planner.py"

with open(filepath, "r", encoding="utf-8") as f:
    content = f.read()

content = content.replace("class TestScoringRepository", "class MockScoringRepo")
content = content.replace("TestScoringRepository()", "MockScoringRepo()")
content = content.replace("-> TestScoringRepository", "-> MockScoringRepo")
content = content.replace("recommend_format(candidate=candidate, recruiter_city=", "recommend_format(candidate_city=candidate.city, recruiter_city=")

with open(filepath, "w", encoding="utf-8") as f:
    f.write(content)
print("Updated test_planner.py")
