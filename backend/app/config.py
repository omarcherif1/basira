"""Configuration lue dans backend/.env (voir .env.example)."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

VLM_BASE_URL = os.getenv("VLM_BASE_URL", "")
VLM_API_KEY = os.getenv("VLM_API_KEY", "")
VLM_MODEL = os.getenv("VLM_MODEL", "qwen3-vl")
# Délai max d'une réponse du VLM (en streaming : entre deux morceaux), en secondes.
VLM_TIMEOUT = float(os.getenv("VLM_TIMEOUT", "10"))
# Toute la sortie JSON (spoken ~80 tokens + display + objets…) ; au-delà, la réponse est coupée.
VLM_MAX_TOKENS = int(os.getenv("VLM_MAX_TOKENS", "400"))
# Modèles « hybrides » (réflexion activable) : "none" coupe la réflexion, plus rapide. Vide = non envoyé.
VLM_REASONING_EFFORT = os.getenv("VLM_REASONING_EFFORT", "")
# Côté le plus long de l'image envoyée au modèle : plus petit = moins de tokens (quota gratuit).
VLM_IMAGE_SIZE = int(os.getenv("VLM_IMAGE_SIZE", "1024"))

# Secours quand Groq est saturé (429) ou injoignable : Google Gemini, offre gratuite, même format d'appel.
# Sans GEMINI_API_KEY : pas de secours, comportement inchangé (« استنى شوية وعاود »).
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
BACKUP_VLM_BASE_URL = os.getenv("BACKUP_VLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")
BACKUP_VLM_MODEL = os.getenv("BACKUP_VLM_MODEL", "gemini-3.5-flash-lite")
# Réflexion du modèle de secours : vide = non envoyé (valeur par défaut du modèle).
BACKUP_REASONING_EFFORT = os.getenv("BACKUP_REASONING_EFFORT", "")

STT_BASE_URL = os.getenv("STT_BASE_URL", "")
STT_API_KEY = os.getenv("STT_API_KEY", "")
STT_MODEL = os.getenv("STT_MODEL", "whisper-large-v3-turbo")
STT_TIMEOUT = float(os.getenv("STT_TIMEOUT", "6"))

# Sans clé du modèle vision-langage, le backend renvoie des réponses factices.
MOCK_MODE = not VLM_API_KEY
