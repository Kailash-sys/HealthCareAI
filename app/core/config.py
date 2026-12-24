import os
from dotenv import load_dotenv

load_dotenv()

APP_NAME = "Healthcare AI Platform"
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./healthcare.db"
)
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
OPENFDA_API_KEY = os.getenv("OPENFDA_API_KEY")