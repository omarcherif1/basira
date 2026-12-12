"""Configuration lue dans backend/.env (voir .env.example)."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

VLM_BASE_URL = os.getenv("VLM_BASE_URL", "")
VLM_API_KEY = os.getenv("VLM_API_KEY", "")
VLM_MODEL = os.getenv("VLM_MODEL", "qwen3-vl")

STT_BASE_URL = os.getenv("STT_BASE_URL", "")
STT_API_KEY = os.getenv("STT_API_KEY", "")
STT_MODEL = os.getenv("STT_MODEL", "whisper-large-v3-turbo")

# Sans clé du modèle vision-langage, le backend renvoie des réponses factices.
MOCK_MODE = not VLM_API_KEY
