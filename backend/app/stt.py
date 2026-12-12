"""Reconnaissance vocale (Whisper) via une API compatible OpenAI (Groq par défaut).

Modèle : whisper-large-v3-turbo, le plus rapide des deux disponibles sur la clé Groq
(mesuré le 12/12 sur le même extrait de 3 s : 256 ms contre 297 ms pour whisper-large-v3).
"""
import logging
import re

from openai import OpenAI

from app import config
from app.clients import make_client, with_rate_limit_retry

log = logging.getLogger("basira")

# Mots fréquents de la derja (paramètre `prompt` de Whisper) : une simple liste de mots, pas des
# phrases d'exemple (avec des phrases, Whisper les recopiait à la place de ce qui était dit).
VOCABULARY = ("fama, barcha, 9oddemi, wasfli, chnowa, win, flous, dinar, korsi, beb, 3awed, zid, kamelt, "
              "blasa, lafta, a9ra")

# En dessous, l'enregistrement est vide ou trop court pour contenir une question (m4a ~64 kb/s).
MIN_AUDIO_BYTES = 3000

# Ce que Whisper « entend » dans le silence ou le bruit (artefacts connus du modèle, vérifiés sur
# Groq le 12/12) : traité comme « rien entendu ». Groq ne renvoie pas de no_speech_prob utilisable.
_ARTIFACTS = {"", "you", "thank you", "thanks for watching", "ترجمة نانسي قنقر", "شكرا للمشاهدة",
              "اشتركوا في القناة"}

_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = make_client(config.STT_BASE_URL, config.STT_API_KEY, config.STT_TIMEOUT)
    return _client


def _normalize(text: str) -> str:
    return re.sub(r"[^\w\s]", "", text.lower()).strip()


def transcribe(audio: bytes, filename: str, prompt: str | None = VOCABULARY) -> str:
    """Audio (m4a, wav, mp3…) -> texte. La langue n'est pas imposée : derja, arabe et français mélangés.

    Renvoie "" si l'enregistrement est vide, trop court ou ne contient qu'un artefact du silence :
    l'appelant demande alors de répéter.
    """
    if len(audio) < MIN_AUDIO_BYTES:
        log.info("Audio trop court (%d octets) : non envoyé à Whisper", len(audio))
        return ""
    extra = {"prompt": prompt} if prompt else {}
    result = with_rate_limit_retry(
        _get_client().audio.transcriptions.create,
        "stt",
        model=config.STT_MODEL,
        file=(filename or "question.m4a", audio),
        temperature=0,
        **extra,
    )
    text = result.text.strip()
    if _normalize(text) in _ARTIFACTS:
        log.info("Transcription ignorée : artefact du silence ou du bruit")
        return ""
    return text
