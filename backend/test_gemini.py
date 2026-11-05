from google import genai
from dotenv import load_dotenv
import os

load_dotenv("backend/.env")

api_key = os.getenv("GOOGLE_API_KEY")

print("KEY:", "FOUND" if api_key else "NOT FOUND")

client = genai.Client(api_key=api_key)

response = client.models.generate_content(
    model="gemini-3.8-flash",
    contents="Trả lời đúng một câu: Xin chào"
)

print(response.text)