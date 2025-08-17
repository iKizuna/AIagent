from google import genai
from dotenv import load_dotenv
import os

# The function to list all available gemini models
load_dotenv()
api_key = os.environ.get("GEMINI_API_KEY")
client = genai.Client(api_key=api_key)

models = client.models.list()
for model in models:
    print(model.name)