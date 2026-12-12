"""Reconnaissance vocale (Whisper) via une API compatible OpenAI (Groq par défaut)."""
from openai import OpenAI

from app import config
from app.clients import make_client, with_rate_limit_retry

# Pas de paramètre `prompt` : testé avec des phrases de derja en exemple, Whisper
# recopiait ces phrases à la place de ce qui était réellement dit (hallucination).

_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = make_client(config.STT_BASE_URL, config.STT_API_KEY, config.STT_TIMEOUT)
    return _client


def transcribe(audio: bytes, filename: str) -> str:
    """Audio (m4a, wav, mp3…) -> texte. La langue n'est pas imposée : derja, arabe et français mélangés."""
    result = with_rate_limit_retry(
        _get_client().audio.transcriptions.create,
        model=config.STT_MODEL,
        file=(filename or "question.m4a", audio),
    )
    return result.text.strip()
