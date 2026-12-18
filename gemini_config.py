import google.generativeai as genai
import os
from dotenv import load_dotenv

# 1. Force Python to read the .env file
load_dotenv()

# 2. Safely load the key
api_key = os.getenv("AIzaSyCaY-GuMRFTxWJk0SgCBnqStcczQv-EvSE")

if api_key:
    genai.configure(api_key=api_key)
else:
    print("❌ WARNING: No GEMINI_API_KEY found in .env file!")

# 3. Shared Gemini model instance (not currently imported elsewhere — chatbot.py configures its own).
model = genai.GenerativeModel("gemini-2.5-flash")