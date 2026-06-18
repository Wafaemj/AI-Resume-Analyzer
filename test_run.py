import time

print("Importing streamlit...")
start = time.time()
import streamlit as st
print(f"Done in {time.time()-start:.2f}s")

print("Importing pdfminer...")
start = time.time()
from pdfminer.high_level import extract_text
print(f"Done in {time.time()-start:.2f}s")

print("Importing sentence_transformers...")
start = time.time()
from sentence_transformers import SentenceTransformer
print(f"Done in {time.time()-start:.2f}s")

print("Importing sklearn...")
start = time.time()
from sklearn.metrics.pairwise import cosine_similarity
print(f"Done in {time.time()-start:.2f}s")

print("Importing groq...")
start = time.time()
from groq import Groq
print(f"Done in {time.time()-start:.2f}s")

print("Importing others...")
start = time.time()
import re
from dotenv import load_dotenv
import os
print(f"Done in {time.time()-start:.2f}s")

print("Running top-level code...")
load_dotenv()
api_key = os.getenv("GROQ_API_KEY")
print("Top-level code executed successfully.")
