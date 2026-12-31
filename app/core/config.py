import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent.parent

APP_NAME = "Healthcare AI Platform"
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./healthcare.db"
)
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
GROQ_TIMEOUT = float(os.getenv("GROQ_TIMEOUT", "30"))

OPENFDA_API_KEY = os.getenv("OPENFDA_API_KEY")
OPENFDA_URL = os.getenv("OPENFDA_URL", "https://api.fda.gov/drug/label.json")
RXNORM_URL = os.getenv("RXNORM_URL", "https://rxnav.nlm.nih.gov/REST")
MEDICINE_API_TIMEOUT = float(os.getenv("MEDICINE_API_TIMEOUT", "15"))
INDIAN_MEDICINE_DATA_FILE = Path(
    os.getenv("INDIAN_MEDICINE_DATA_FILE", str(BASE_DIR / "data" / "indian_medicine_data.csv"))
)
FIXED_MEDICINE_DATABASE_FILE = Path(
    os.getenv("FIXED_MEDICINE_DATABASE_FILE", str(BASE_DIR / "data" / "medicine_database.csv"))
)

EMA_CLIENT_ID = os.getenv("EMA_CLIENT_ID", "")
EMA_CLIENT_SECRET = os.getenv("EMA_CLIENT_SECRET", "")
EMA_TOKEN_URL = os.getenv("EMA_TOKEN_URL", "")
EMA_SCOPE = os.getenv("EMA_SCOPE", "")

# BHASHINI Speech & Translation Configuration (optional until credentials are provided)
BHASHINI_USER_ID = os.getenv("BHASHINI_USER_ID", "")
BHASHINI_API_KEY = os.getenv("BHASHINI_API_KEY", "")
BHASHINI_AUTHORIZATION_TOKEN = os.getenv("BHASHINI_AUTHORIZATION_TOKEN", "")
BHASHINI_INFERENCE_URL = os.getenv("BHASHINI_INFERENCE_URL", "")
BHASHINI_ASR_SERVICE_ID_EN = os.getenv("BHASHINI_ASR_SERVICE_ID_EN", "")
BHASHINI_ASR_SERVICE_ID_HI = os.getenv("BHASHINI_ASR_SERVICE_ID_HI", "")
BHASHINI_ASR_SERVICE_ID_GU = os.getenv("BHASHINI_ASR_SERVICE_ID_GU", "")
BHASHINI_TTS_SERVICE_ID_EN = os.getenv("BHASHINI_TTS_SERVICE_ID_EN", "")
BHASHINI_TTS_SERVICE_ID_HI = os.getenv("BHASHINI_TTS_SERVICE_ID_HI", "")
BHASHINI_TTS_SERVICE_ID_GU = os.getenv("BHASHINI_TTS_SERVICE_ID_GU", "")
BHASHINI_NMT_SERVICE_ID_EN_HI = os.getenv("BHASHINI_NMT_SERVICE_ID_EN_HI", "")
BHASHINI_NMT_SERVICE_ID_EN_GU = os.getenv("BHASHINI_NMT_SERVICE_ID_EN_GU", "")
BHASHINI_NMT_SERVICE_ID_HI_EN = os.getenv("BHASHINI_NMT_SERVICE_ID_HI_EN", "")
BHASHINI_NMT_SERVICE_ID_GU_EN = os.getenv("BHASHINI_NMT_SERVICE_ID_GU_EN", "")
BHASHINI_TIMEOUT = float(os.getenv("BHASHINI_TIMEOUT", "25"))

QWEN_API_URL = os.getenv("QWEN_API_URL")
QWEN_API_TIMEOUT = float(os.getenv("QWEN_API_TIMEOUT", "60"))

# Phase 3: Web Push (VAPID) & Background Scheduler Configuration
VAPID_PUBLIC_KEY = os.getenv("VAPID_PUBLIC_KEY", "")
VAPID_PRIVATE_KEY = os.getenv("VAPID_PRIVATE_KEY", "")
VAPID_CLAIMS_SUB = os.getenv("VAPID_CLAIMS_SUB", "mailto:support@arogyasetu.local")
MISSED_DOSE_GRACE_MINUTES = int(os.getenv("MISSED_DOSE_GRACE_MINUTES", "30"))
SCHEDULER_INTERVAL_SECONDS = int(os.getenv("SCHEDULER_INTERVAL_SECONDS", "60"))
SCHEDULER_SECRET = os.getenv("SCHEDULER_SECRET", "")
ENABLE_EMBEDDED_SCHEDULER = os.getenv("ENABLE_EMBEDDED_SCHEDULER", "false").lower() == "true"